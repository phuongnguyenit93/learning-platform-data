# Tổng hợp nhiều chuỗi thành kết quả bằng sum, avg, min và max

Prometheus thu thập metrics theo **time series**: một metric có thể xuất hiện hàng trăm, hàng nghìn hoặc hàng triệu lần với các bộ nhãn khác nhau như **instance**, **service**, **zone**, **route**, **method** và **status_class**. Khi vận hành, người dùng thường cần một bức tranh cô đọng hơn: **tổng số kết nối đang mở**, **giá trị trung bình của các replica**, **instance đang có mức sử dụng thấp nhất** hoặc **đỉnh tài nguyên theo từng zone**. Bốn phép tổng hợp của PromQL — **sum**, **avg**, **min**, **max** — biến một tập series thành các giá trị tổng hợp theo nhóm nhãn.

Bài thuộc chương **Phép tổng hợp** của module **OBSERVABILITY_METRICS_PROMETHEUS**, nơi người học vận hành Prometheus từ scrape, discovery/relabeling và nhãn cho tới truy vấn PromQL, recording/alerting rules, TSDB và Grafana. Chủ đề này tập trung vào **tổng hợp theo chiều nhãn tại một thời điểm đánh giá**, không nhầm với các hàm tổng hợp **qua thời gian** như sum_over_time/avg_over_time.

**Sau bài học, bạn có thể:**

1. Tính đúng **sum**, **avg**, **min**, **max** trên một instant vector.
2. Dùng **by(...)** và **without(...)** để quyết định nhãn nào tồn tại trên kết quả.
3. Phân biệt tổng hợp Gauge, Counter và tốc độ Counter; luôn **rate trước sum** khi tính throughput.
4. Tránh bẫy **trung bình của trung bình**, dữ liệu vắng, HA double-count, histogram và nhãn không đồng nhất.
5. Viết PromQL, recording/alerting rules và dashboard có thể kiểm chứng bằng dữ liệu đầu vào.

## 1. Tổng hợp theo chiều nhãn là gì?

### 1.1. Một metric, nhiều chuỗi

Giả sử checkout xuất Gauge **checkout_inflight_requests**: số request đang được xử lý tại từng instance và route. Đây là các mẫu ở **cùng một thời điểm đánh giá** trong môi trường giả định:

| ID | job | environment | service | instance | zone | route | Giá trị |
|---|---|---|---|---|---|---|---:|
| A | checkout | production | checkout | checkout-1 | vn-a | /cart | 10 |
| B | checkout | production | checkout | checkout-1 | vn-a | /pay | 4 |
| C | checkout | production | checkout | checkout-2 | vn-b | /cart | 6 |
| D | checkout | production | checkout | checkout-2 | vn-b | /pay | 8 |
| E | checkout | production | checkout | checkout-3 | vn-b | /cart | 0 |
| F | checkout | production | checkout | checkout-3 | vn-b | /pay | 12 |
| G | checkout | staging | checkout | checkout-staging-1 | vn-a | /cart | 3 |
| H | payments | production | payments | payments-1 | vn-a | /pay | 7 |

Mỗi dòng có **một tập nhãn khác** nên là một time series khác. Một instant-vector selector:

~~~promql
checkout_inflight_requests
~~~

trả tám series A–H nếu tại thời điểm query cả tám đều có mẫu hợp lệ.

Chọn checkout production:

~~~promql
checkout_inflight_requests{
  job="checkout",
  environment="production"
}
~~~

trả đúng **A–F** với các giá trị **10, 4, 6, 8, 0, 12**.

Để bài toán hợp lý về mặt nghiệp vụ, giả định mỗi request đang xử lý được tính **đúng một lần** ở một instance và một route. Nếu exporter đếm một request ở nhiều nhóm đồng thời, việc cộng nhóm sẽ gây double-count; aggregation không thể tự khắc phục lỗi ngữ nghĩa instrumentation.

### 1.2. Tổng hợp biến các sample thành giá trị theo nhóm

~~~mermaid
flowchart LR
  A["A: 10 /cart"] --> G["Nhóm checkout production"]
  B["B: 4 /pay"] --> G
  C["C: 6 /cart"] --> G
  D["D: 8 /pay"] --> G
  E["E: 0 /cart"] --> G
  F["F: 12 /pay"] --> G
  G --> S["sum = 40"]
  G --> V["avg = 6,667"]
  G --> N["min = 0"]
  G --> X["max = 12"]
~~~

Bốn phép toán trả lời các câu hỏi khác nhau:

| Phép tổng hợp | Ý nghĩa trên A–F | Kết quả |
|---|---|---:|
| **sum** | Cộng sáu giá trị | **40** |
| **avg** | Trung bình số học của sáu giá trị | **40/6 ≈ 6,667** |
| **min** | Giá trị nhỏ nhất | **0** |
| **max** | Giá trị lớn nhất | **12** |

Chúng không phải bốn kiểu lấy trung bình hoặc bốn cách vẽ một metric. **sum** có thể biểu diễn tổng tải nếu các series là các phần không trùng nhau; **avg** biểu diễn trung bình **trên các series đang có**; **min/max** biểu diễn cực trị trong tập đó.

### 1.3. PromQL aggregation vận hành trên instant vector

Cú pháp cơ bản:

~~~promql
sum(checkout_inflight_requests{job="checkout",environment="production"})
~~~

~~~promql
avg(checkout_inflight_requests{job="checkout",environment="production"})
~~~

~~~promql
min(checkout_inflight_requests{job="checkout",environment="production"})
~~~

~~~promql
max(checkout_inflight_requests{job="checkout",environment="production"})
~~~

Từng biểu thức nhận **instant vector**, tức tập các sample hiện diện tại thời điểm đánh giá. Không thể đưa trực tiếp một range vector vào phép tổng hợp trên:

~~~promql
sum(checkout_inflight_requests[5m])
~~~

**Không hợp lệ về kiểu đầu vào**: **[5m]** tạo range vector, còn **sum** đang xét một instant vector. Để tổng hợp qua thời gian, xem **sum_over_time(...)** rồi nếu cần mới tổng hợp theo labels; hai chiều tổng hợp khác nhau.

### 1.4. Không có nhóm thì kết quả được gộp thành một nhóm

Với selector A–F:

~~~promql
sum(checkout_inflight_requests{job="checkout",environment="production"})
~~~

sẽ trả **một** sample với giá trị **40**, thông thường **không giữ tên metric hay các nhãn đầu vào**. Với các phép avg/min/max cũng chỉ còn một sample với các giá trị tương ứng **~6,667 / 0 / 12**.

**Không ghi “sum trả scalar”**: PromQL **sum(v)** trả **instant vector**, kể cả khi chỉ có một phần tử không nhãn. Scalar như số **40** thuần túy là loại dữ liệu khác trong PromQL; điều này quan trọng khi ghép biểu thức và gọi HTTP API.

Nếu selector không trả phần tử nào, aggregation không tạo ra giá trị tổng mặc định **0**; xem phần dữ liệu vắng ở mục 9.

## 2. sum: cộng các series mang cùng đại lượng

### 2.1. Cộng Gauge không trùng ý nghĩa

Đầu vào:

~~~text
checkout_inflight_requests{instance="checkout-1",route="/cart"} 10
checkout_inflight_requests{instance="checkout-1",route="/pay"} 4
checkout_inflight_requests{instance="checkout-2",route="/cart"} 6
checkout_inflight_requests{instance="checkout-2",route="/pay"} 8
checkout_inflight_requests{instance="checkout-3",route="/cart"} 0
checkout_inflight_requests{instance="checkout-3",route="/pay"} 12
~~~

Trong bảng bài tập, tất cả đều có **job="checkout"** và **environment="production"**. Chạy:

~~~promql
sum(
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

Kết quả giả định là **40 requests đang xử lý** nếu mỗi request được đếm một lần. Đây là một phép cộng **Gauge tức thời**, không phải tốc độ request mỗi giây.

### 2.2. Quên lọc environment/job sẽ cộng sai phạm vi

Nếu chạy:

~~~promql
sum(checkout_inflight_requests)
~~~

theo tám series A–H sẽ trả:

~~~text
A–F checkout production = 40
G checkout staging       =  3
H payments production    =  7
Tổng tất cả               = 50
~~~

Giá trị **50** không sai về phép cộng, nhưng **sai câu hỏi** nếu bạn muốn riêng checkout production.

Một biểu thức ít mơ hồ hơn:

~~~promql
sum(
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Nếu dùng backend tập trung với nhiều clusters, cần xác định thêm **cluster/tenant/region** hoặc cơ chế HA dedup để không vô tình trộn nhiều môi trường có cùng nhãn job.

### 2.3. sum by(route): nhóm theo route

~~~promql
sum by (route) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Kết quả:

| route | Những series được cộng | Tổng |
|---|---|---:|
| /cart | A=10, C=6, E=0 | **16** |
| /pay | B=4, D=8, F=12 | **24** |

Output mang **nhãn route**; nhãn **instance, zone, job, environment, service** không còn do chúng không nằm trong danh sách by.

Lưu ý: phép này phù hợp khi chỉ chọn **một service/environment** như ví dụ. Nếu bỏ filter mà vẫn **by(route)**, các series payments có route /pay và staging có route /cart có thể bị cộng vào kết quả cùng route. Khi dùng trên toàn bộ hạ tầng, cần giữ thêm nhãn phân biệt:

~~~promql
sum by (job, environment, service, route) (
  checkout_inflight_requests
)
~~~

### 2.4. sum by(instance): tổng tải trên từng instance

~~~promql
sum by (instance) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Kết quả:

| instance | Các route | Tổng |
|---|---|---:|
| checkout-1 | /cart + /pay | **14** |
| checkout-2 | /cart + /pay | **14** |
| checkout-3 | /cart + /pay | **12** |

Đây là kết quả rất hữu ích khi tạo bảng “In-flight requests by instance” trên Grafana. Nhưng nếu cùng tên instance tồn tại ở hai clusters khác nhau, **by(instance)** không đủ để phân biệt; cần **by(cluster, instance)** hoặc một định danh ổn định tương đương.

### 2.5. sum của Counter thô không phải throughput

~~~promql
sum(http_requests_total{job="checkout"})
~~~

cộng các giá trị Counter tích lũy **tại một thời điểm**. Nó **không** cho request rate/giây; một instance restart làm Counter giảm và tổng thô biến động dù lưu lượng thật ổn định.

Để tính tổng requests/giây:

~~~promql
sum(
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Đây là nguyên tắc **rate trước, sum sau**. Xem mục 7 để hiểu vì sao tổng Counter trước khi rate làm sai reset detection.

### 2.6. sum không tự loại dữ liệu trùng do HA

Hai Prometheus A/B có thể cùng scrape cùng một workload; backend remote lưu hai bản series với nhãn replica khác nhau. Nếu chưa bật HA dedup, **sum(...)** sẽ cộng **cả hai**, khiến số kết nối/request rate có thể gần gấp đôi.

Không dùng **without(replica)** để kỳ vọng PromQL sẽ nhận biết và bỏ một replica trùng; **sum without(replica)** chỉ **cộng những series sau khi bỏ nhãn replica khỏi khóa nhóm**, nên vẫn double-count. Cần cơ chế HA dedup ở query/backend hoặc lọc nguồn có chủ đích trước khi cộng.

## 3. avg: trung bình số học của các sample hiện diện

### 3.1. avg không phải trung bình theo thời gian

~~~promql
avg(
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Trên sáu series A–F:

\[
\frac{10+4+6+8+0+12}{6}=\frac{40}{6}\approx 6{,}667
\]

Đây là **trung bình giá trị của sáu series tại một thời điểm**. Nó không nói “trong 5 phút gần đây mỗi request kéo dài 6,667 giây”, cũng không tự cho trung bình latency của mọi request.

Nếu muốn trung bình theo thời gian của **một Gauge**:

~~~promql
avg_over_time(
  checkout_inflight_requests{job="checkout",environment="production"}[5m]
)
~~~

thì hàm trên tính theo **các samples được quan sát trong 5 phút của mỗi series**. Đó là phép toán khác trục so với **avg(...)**.

### 3.2. avg by(route)

~~~promql
avg by (route) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Kết quả:

| route | Các giá trị | Trung bình |
|---|---|---:|
| /cart | 10, 6, 0 | **16/3 ≈ 5,333** |
| /pay | 4, 8, 12 | **24/3 = 8** |

Ý nghĩa: **giá trị trung bình của mỗi series instance-route** đang hiện diện. Với bảng này mỗi route có một series trên mỗi instance, nên cũng tương ứng trung bình trên ba instances. Nếu một instance không instrument route /pay, avg(/pay) sẽ chia cho **hai** thay vì ba; giá trị trung bình không tự xem series vắng là 0.

### 3.3. avg by(instance)

~~~promql
avg by (instance) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Kết quả:

| instance | Các route | Trung bình |
|---|---|---:|
| checkout-1 | 10 và 4 | **7** |
| checkout-2 | 6 và 8 | **7** |
| checkout-3 | 0 và 12 | **6** |

Đây là **trung bình tải theo route trong từng instance**, **không phải tổng request đang xử lý ở instance**. Nếu mục tiêu là capacity/saturation của instance, **sum by(instance)** thường phù hợp hơn trong ví dụ này.

### 3.4. Không lấy trung bình của trung bình khi nhóm khác trọng số

Ví dụ hai instances xử lý request durations:

| Instance | Tổng duration (giây) | Số request | Mean latency |
|---|---:|---:|---:|
| checkout-1 | 20 | 100 | **0,2 s** |
| checkout-2 | 90 | 10 | **9 s** |

Lấy trung bình hai mean:

\[
\frac{0{,}2+9}{2}=4{,}6\,\text{s}
\]

**Sai nếu mục tiêu là mean latency của mọi request**, vì checkout-1 xử lý **100 requests**, checkout-2 chỉ **10**.

Mean latency toàn cụm phải có trọng số theo số observations:

\[
\frac{20+90}{100+10}=\frac{110}{110}=1\,\text{s/request}
\]

Với classic Histogram/Summary có Counter **_sum** và **_count**, dùng:

~~~promql
sum(
  rate(http_request_duration_seconds_sum{job="checkout"}[5m])
)
/
sum(
  rate(http_request_duration_seconds_count{job="checkout"}[5m])
)
~~~

Ở đây **sum** thực hiện trên tốc độ của **tổng duration** và **số quan sát**, rồi mới chia. **Không dùng avg(mean_latency_per_instance)** để báo cáo latency trung bình toàn dịch vụ khi lượng request giữa các instances khác nhau.

### 3.5. avg của tỷ lệ lỗi theo instance không phải tỷ lệ lỗi chung

Giả sử:

| Instance | Lỗi 5xx | Tổng requests | Error ratio |
|---|---:|---:|---:|
| checkout-1 | 1 | 1000 | **0,1%** |
| checkout-2 | 5 | 10 | **50%** |

~~~text
Trung bình hai tỷ lệ = (0,1% + 50%) / 2 = 25,05%
Tỷ lệ lỗi toàn cụm    = (1 + 5) / (1000 + 10)
                      ≈ 0,594%
~~~

Một panel ghi **"cluster error ratio"** dùng **avg(instance_error_ratio)** có thể sai lệch hơn 40 lần. Hãy tổng hợp **tử số và mẫu số riêng**, rồi chia:

~~~promql
sum(rate(http_requests_total{job="checkout",status_class="5xx"}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m]))
~~~

Các metrics phải có labels, status-class và tập requests đồng nhất. Nếu tử số series 5xx vắng hoàn toàn, phép chia có thể cho kết quả rỗng; không tự coi đó là 0% khi chưa xem xét chính sách khởi tạo metrics và data absence.

## 4. min và max: tìm giá trị cực trị của nhóm

### 4.1. min và max trả *giá trị*, không giữ tên instance thắng cuộc

~~~promql
min(
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Trên A–F, kết quả **0** (series E).

~~~promql
max(
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Kết quả **12** (series F).

Nhưng output **không mang nhãn instance="checkout-3"** chỉ vì series F đạt cực đại. Bốn aggregator thông thường **loại nhãn không nằm trong khóa nhóm**; muốn biết instance nào đứng đầu theo giá trị, xem **topk(1, ...)** hoặc so sánh với giá trị cực đại theo nhóm bằng vector matching được thiết kế phù hợp.

### 4.2. min/max by(route)

~~~promql
min by (route) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

~~~promql
max by (route) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Kết quả:

| route | Giá trị nhỏ nhất | Giá trị lớn nhất |
|---|---:|---:|
| /cart | **0** (E) | **10** (A) |
| /pay | **4** (B) | **12** (F) |

Kết quả chính thức của PromQL theo mỗi route chỉ chứa **route** và giá trị min/max; các chữ **(E), (A)** trong bảng là diễn giải từ bộ dữ liệu ví dụ, **không phải labels do min/max giữ lại**.

### 4.3. min/max by(instance)

~~~promql
max by (instance) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Kết quả:

| instance | max giữa các route |
|---|---:|
| checkout-1 | **10** |
| checkout-2 | **8** |
| checkout-3 | **12** |

Câu này trả lời “Route có tải cao nhất bên trong **mỗi instance** đạt bao nhiêu?”, không phải “Tổng tải mỗi instance là bao nhiêu?”. Nếu cần tìm instance có tổng tải cao nhất, trước hết **sum by(instance)**, sau đó:

~~~promql
max(
  sum by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
)
~~~

Kết quả **14**, tương ứng hai instances checkout-1 và checkout-2 cùng tổng bằng 14; vì dùng **max** ở ngoài, **không thể biết từ kết quả này hai instance nào đồng hạng**.

### 4.4. max không đồng nghĩa giá trị cao nhất trong năm phút

~~~promql
max(checkout_inflight_requests{job="checkout"})
~~~

tìm cực đại **giữa các series đang hiện diện tại một thời điểm đánh giá**.

~~~promql
max_over_time(checkout_inflight_requests{job="checkout"}[5m])
~~~

tìm cực đại **qua thời gian trong từng series**, kết quả vẫn phân biệt labelset của từng series (trừ quy tắc của hàm liên quan).

Nếu cần “giá trị lớn nhất từng quan sát trong 5 phút trên mọi instances”, kết hợp:

~~~promql
max(
  max_over_time(
    checkout_inflight_requests{job="checkout",environment="production"}[5m]
  )
)
~~~

Không hoán đổi ý nghĩa **max giữa các series** với **max trên một khoảng thời gian** khi đọc dashboard hoặc viết alert.

### 4.5. Những nhóm giá trị không nên dùng min/max trực tiếp

Với Counter **http_requests_total**, một **max** giá trị tích lũy có thể chỉ chọn instance sống lâu chưa restart chứ không phải instance đang có nhiều requests/giây nhất.

Để tìm **request rate cao nhất theo instance**:

~~~promql
max(
  sum by (instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
~~~

Công thức dùng rate trước, cộng các Counter dimensions theo instance, rồi tìm cực đại **giữa các instance**. Khi muốn biết instance đạt cực đại, dùng topk hoặc một bảng gồm giá trị theo instance thay vì bỏ nhãn bằng max cuối.

## 5. by và without: quyết định những nhãn nào được giữ

Cú pháp tổng quát của các phép tổng hợp:

~~~promql
<aggr-op> [by (<label list>) | without (<label list>)] (<instant-vector>)
~~~

Trong một số biểu thức, cú pháp đặt clause **sau** vector expression cũng hợp lệ:

~~~promql
sum(checkout_inflight_requests) by (service)
~~~

Ví dụ thông dụng:

~~~promql
sum by (service, zone) (
  checkout_inflight_requests{environment="production"}
)
~~~

~~~promql
sum without (instance) (
  checkout_inflight_requests{environment="production"}
)
~~~

**by** và **without** là hai cách định nghĩa **khóa gom nhóm**. Điều này quyết định không chỉ số kết quả mà còn **bộ nhãn còn tồn tại** trong biểu đồ hoặc alert.

### 5.1. by chỉ giữ các nhãn được nêu

~~~promql
sum by (zone) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Với A–F, kết quả là:

| zone | Các series | Tổng |
|---|---|---:|
| vn-a | A, B | **14** |
| vn-b | C, D, E, F | **26** |

Output chỉ giữ **zone**. Các nhãn **job, environment, service, instance, route** không được giữ mặc dù một số có cùng giá trị trong toàn bộ selector.

Nếu muốn giữ cả service:

~~~promql
sum by (service, zone) (
  checkout_inflight_requests{environment="production"}
)
~~~

Lúc này các nhóm có nhãn **service** và **zone**. Việc service khác nhau có chung zone sẽ **không** bị cộng chung.

### 5.2. without xóa các nhãn đã liệt kê, giữ nhãn khác

~~~promql
sum without (instance) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Với A–F, khóa nhóm vẫn chứa **job, environment, service, zone, route**. Vì vậy kết quả là:

| zone | route | Các series | Tổng |
|---|---|---|---:|
| vn-a | /cart | A | **10** |
| vn-a | /pay | B | **4** |
| vn-b | /cart | C, E | **6** |
| vn-b | /pay | D, F | **20** |

Đây **không tương đương với**:

~~~promql
sum by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

vì **without(instance)** còn giữ **zone**, chia /cart thành vn-a và vn-b. Khi cần tổng theo route bất kể zone, có thể viết:

~~~promql
sum without (instance, zone) (
  checkout_inflight_requests{
    job="checkout",
    environment="production"
  }
)
~~~

Trong bộ dữ liệu A–F, kết quả lúc này có các nhãn **job, environment, service, route** và giá trị **/cart=16**, **/pay=24**.

**Cùng số nhưng nhãn có thể khác:** **sum by(route)** cho hai series chỉ có nhãn route; **sum without(instance,zone)** cho hai series có thêm job/environment/service. Điều đó ảnh hưởng dashboard legends, alert routing và binary vector matching sau này.

### 5.3. Đặt clause ở trước hoặc sau biểu thức

Hai cách viết sau có cùng ý nghĩa:

~~~promql
sum by (job, route) (
  checkout_inflight_requests
)
~~~

~~~promql
sum(
  checkout_inflight_requests
) by (job, route)
~~~

Tương tự với **avg**, **min**, **max**:

~~~promql
avg without (instance) (checkout_inflight_requests)
~~~

~~~promql
max by (service, zone) (checkout_inflight_requests)
~~~

Trong tài liệu này ưu tiên viết **by/without ngay sau tên aggregator** để dễ nhìn ở các biểu thức lồng nhau.

### 5.4. by không tự duy trì labels không được chỉ định

Một nhầm lẫn:

~~~promql
sum by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

Bởi selector chỉ lấy checkout production, người dùng dễ nghĩ output vẫn giữ **job="checkout"** hoặc **environment="production"**. **Không đúng**: **by(route)** chỉ giữ **route**. Nếu recording rule này được đưa lên backend tổng hợp từ nhiều clusters, việc mất job/environment có thể khiến series output khó phân biệt.

Trong recording rules/alerts dùng thực tế, nên giữ những nhãn cần cho phân loại và định tuyến:

~~~promql
sum by (job, environment, service, route) (
  checkout_inflight_requests
)
~~~

Không thêm mọi nhãn chỉ vì “giữ cho chắc”; **giữ instance/pod/request_id** có thể làm mất tác dụng rút gọn cardinality của aggregation.

### 5.5. by và without khác nhau khi schema có nhãn mới

Giả sử sau rollout exporter thêm nhãn **deployment**:

- Với **sum by(service, route)**, nhãn **deployment** bị loại khỏi khóa nhóm và không tồn tại trên output.
- Với **sum without(instance)**, nhãn **deployment** vẫn được giữ nên có thể tạo thêm các nhóm kết quả.

Vì vậy **by** thích hợp khi cần một **schema kết quả rõ ràng, ổn định** cho dashboard và API; **without** tiện khi bạn chủ động loại một vài dimension nhưng muốn giữ những dimensions khác (ví dụ trong các quy ước recording rules). Việc lựa chọn phụ thuộc hợp đồng labels, không phải một kiểu luôn tốt hơn kiểu kia.

### 5.6. Nếu nhãn gom nhóm không tồn tại

Giả sử có series A và B không có **zone** còn C có **zone="vn-b"**. Khi dùng:

~~~promql
sum by (zone) (
  checkout_inflight_requests
)
~~~

những series thiếu zone được gom vào cùng một nhóm **không có nhãn zone**, còn C vào nhóm zone="vn-b". Không tự suy luận giá trị mặc định là zone="unknown" hay "": phải kiểm tra nhãn hiện hữu và các quy tắc relabeling.

Nếu muốn các nhóm missing zone được hiển thị rõ, chuẩn hóa nhãn ngay ở target discovery/instrumentation hoặc theo quy ước metric, thay vì thêm giả định trong dashboard.

## 6. So sánh bốn phép tổng hợp trên cùng bộ nhãn

Để không nhầm nghĩa toán học, chạy bốn biểu thức sau trên A–F:

~~~promql
sum by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

~~~promql
avg by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

~~~promql
min by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

~~~promql
max by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

Kết quả đối chiếu:

| route | Các values | sum | avg | min | max |
|---|---|---:|---:|---:|---:|
| /cart | 10, 6, 0 | **16** | **5,333** | **0** | **10** |
| /pay | 4, 8, 12 | **24** | **8** | **4** | **12** |

### 6.1. Chọn aggregator theo câu hỏi

| Câu hỏi thực tế | Dùng | Lưu ý |
|---|---|---|
| Tổng kết nối đang mở của toàn checkout | **sum** | Các series phải đo phần không trùng nhau |
| Trung bình số request đang xử lý trên từng replica | **avg** trên giá trị **sum by(instance)** | Nếu mỗi replica có nhiều routes, không avg trực tiếp các route-series |
| Giá trị nhỏ nhất của một Gauge giữa các replicas | **min** | Không tự trả nhãn instance đạt min |
| Giá trị lớn nhất của một Gauge giữa các replicas | **max** | Không đồng nghĩa max trong cả ngày |
| Tổng requests/giây | **sum(rate(counter[5m]))** | Bắt buộc rate trước khi gộp Counter có reset |
| Mean latency của mọi requests | **sum(rate(_sum))/sum(rate(_count))** | Không avg(mean latency per instance) |
| Cực đại request rate của một instance | **max(sum by(instance)(rate(...)))** | Nếu cần tên instance, giữ intermediate vector hoặc topk |
| Giá trị đỉnh trên 24 giờ | **max_over_time(metric[24h])** | Đây là chiều thời gian, không phải max theo nhãn |

### 6.2. Tính trung bình *tổng tải của mỗi instance*

Với bảng A–F, tổng từng instance lần lượt là **14, 14, 12**. Câu hỏi “trung bình mỗi instance đang phục vụ bao nhiêu requests?” phải làm:

~~~promql
avg(
  sum by (instance) (
    checkout_inflight_requests{
      job="checkout",
      environment="production"
    }
  )
)
~~~

Kết quả:

\[
\frac{14+14+12}{3}=\frac{40}{3}\approx 13{,}333
\]

Khác rõ với:

~~~promql
avg(
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

có giá trị **40/6 ≈ 6,667**, vì biểu thức thứ hai chia theo **sáu series instance-route**, không phải **ba instances**.

**Lựa chọn nhóm trong phép tổng hợp đầu tiên quyết định đơn vị của phép avg thứ hai.** Đây là lý do nên viết rõ biểu thức trung gian và giải thích từng bước, nhất là khi dashboard đặt tên “average per node”.

### 6.3. Tính mức chênh giữa max và min theo route

~~~promql
max by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
-
min by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

Giả sử cả hai vế trả cùng nhãn **route**, phép trừ vector matching 1–1 cho kết quả:

| route | max - min |
|---|---:|
| /cart | 10 - 0 = **10** |
| /pay | 12 - 4 = **8** |

Đây là biên độ khác biệt **giữa các series tại thời điểm hiện tại**, không phải mức thay đổi trong thời gian. Nếu nhãn hai vế khác nhau, PromQL binary matching có thể không ghép được; cần hiểu **on/ignoring/group_left** ở các bài vector matching khác.

### 6.4. max của tổng theo instance không chỉ ra danh tính instance

~~~promql
max(
  sum by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
)
~~~

Kết quả là **14**. Có hai instances đạt 14, nhưng chúng đã mất nhãn khỏi kết quả.

Nếu cần xem các instances có tải cao nhất:

~~~promql
topk(
  2,
  sum by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
)
~~~

Kết quả trên bộ dữ liệu mẫu gồm **checkout-1=14** và **checkout-2=14**, vẫn giữ nhãn instance vì **topk** chọn các phần tử input thay vì rút gọn chúng thành một giá trị max không nhãn. **topk(1)** chỉ trả một trong các kết quả đứng đầu khi có đồng hạng; không nên dùng nó để chứng minh chỉ tồn tại một instance đạt max.

## 7. Counter: rate trước rồi mới sum, avg, min, max

### 7.1. Tại sao không cộng Counter thô trước khi tính rate?

Một Counter như **http_requests_total** tăng theo các request đã xử lý và có thể **reset** khi tiến trình restart. Nếu cộng Counter A/B trước rồi lấy rate từ tổng đó, lần reset riêng của A có thể bị che bởi Counter B đang tăng, hoặc ngược lại làm phép phát hiện reset hiểu sai toàn bộ tổng.

**Đúng:**

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

**Sai về ngữ nghĩa:**

~~~promql
rate(
  (
    sum by (service) (
      http_requests_total{environment="production"}
    )
  )[5m:]
)
~~~

Đây là subquery để diễn tả **sum trước rate**, nhưng không giúp Prometheus tách reset cho từng source Counter. Do đó dù cú pháp subquery có thể đánh giá được, kết quả có thể tạo spike giả hoặc sai thấp khi một số Counter reset.

### 7.2. Ví dụ hai Counter, một nguồn reset

| Thời điểm | Counter A | Counter B | A+B thô |
|---|---:|---:|---:|
| t0 | 100 | 200 | 300 |
| t1 | 110 | 220 | 330 |
| t2 | 0 *(A reset)* | 240 | 240 |
| t3 | 10 | 260 | 270 |

Mức tăng quan sát đã điều chỉnh reset:

~~~text
A: 100 -> 110: +10; reset về 0; 0 -> 10: +10   => 20
B: 200 -> 220 -> 240 -> 260                   => 60
Tổng hợp lý từ các đoạn quan sát                => 80
~~~

Dãy A+B thô **300,330,240,270** giảm ở t1→t2. Nếu coi đó là **reset của cả tổng**, một thuật toán bù reset có thể tạo mức tăng giả rất lớn (theo phép minh họa đơn giản: **270 - 300 + 330 = 300**). Kết quả rate thực tế còn có extrapolation tùy thời điểm; vấn đề cốt lõi là **phải biết danh tính Counter nào reset** trước khi aggregate.

### 7.3. Sum và avg của request rate

Tổng HTTP requests/giây theo service:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Mean request rate của **mỗi instance**, sau khi gộp route/method/status của instance:

~~~promql
avg(
  sum by (instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
~~~

Không dùng trực tiếp:

~~~promql
avg(rate(http_requests_total{job="checkout"}[5m]))
~~~

để gọi là “tốc độ trung bình trên mỗi instance” nếu metric còn nhiều tổ hợp nhãn **route/method/status**. Biểu thức cuối đang tính trung bình theo **mỗi series Counter đầu vào**, không phải theo instance.

### 7.4. Min/max của request rate

Tìm tốc độ lớn nhất **giữa các instance**:

~~~promql
max(
  sum by (instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
~~~

Tìm tốc độ nhỏ nhất:

~~~promql
min(
  sum by (instance) (
    rate(http_requests_total{job="checkout"}[5m])
  )
)
~~~

Các biểu thức này không trả danh tính instance. **min rate=0** có thể xảy ra khi một instance vẫn scrape thành công nhưng không có traffic trong cửa sổ, và **không đồng nghĩa** đã phát hiện toàn bộ instances hỏng hay biến mất khỏi discovery.

### 7.5. Lỗi thiếu labels và tỷ lệ lỗi

Tổng error throughput 5xx:

~~~promql
sum by (service) (
  rate(http_requests_total{status_class="5xx",environment="production"}[5m])
)
~~~

Tổng throughput:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

Để tính error ratio theo service, phải chia **tổng tử số** cho **tổng mẫu số**:

~~~promql
sum by (service) (
  rate(http_requests_total{status_class="5xx",environment="production"}[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

**Không dùng avg của error ratios per-instance** nếu các instance có số lượng requests khác nhau. Cũng không dùng **max(error_ratio)** làm “error ratio của toàn service”; max chỉ biểu diễn tỷ lệ cao nhất của một nhóm, một câu hỏi khác.

Khi series 5xx không tồn tại vì instrumentation chưa khởi tạo, tử số có thể vắng: không tự cho tỷ lệ lỗi=0, vì thiếu dữ liệu còn có thể do scrape failure/target biến mất.

## 8. Histogram, Summary và native histogram khi tổng hợp

### 8.1. Classic histogram: phải giữ le khi cộng buckets

Ví dụ classic histogram latency:

~~~text
http_request_duration_seconds_bucket{instance="a",le="0.1"} 100
http_request_duration_seconds_bucket{instance="a",le="0.3"} 180
http_request_duration_seconds_bucket{instance="a",le="+Inf"} 200
http_request_duration_seconds_bucket{instance="b",le="0.1"} 120
http_request_duration_seconds_bucket{instance="b",le="0.3"} 170
http_request_duration_seconds_bucket{instance="b",le="+Inf"} 190
~~~

Nếu muốn p95 latency của toàn checkout, tổng hợp **tốc độ tăng buckets tương ứng**:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
~~~

**le** là nhãn ranh giới bucket; không được bỏ nhãn này trước **histogram_quantile** khi dùng classic histogram.

Khi muốn p95 theo route:

~~~promql
histogram_quantile(
  0.95,
  sum by (route, le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
~~~

Lưu ý histogram quantile ước lượng theo bucket boundaries, không trả p95 chính xác từng request. Các nhãn bucket **le** không phải một tổ hợp nhãn nên được cộng bừa với mọi le.

### 8.2. Mean latency phải tính từ tổng duration và số observations

~~~promql
sum(
  rate(http_request_duration_seconds_sum{job="checkout"}[5m])
)
/
sum(
  rate(http_request_duration_seconds_count{job="checkout"}[5m])
)
~~~

Đây là **mean latency của tất cả observations** nếu số liệu nhất quán và duration không âm. **_sum** và **_count** của classic Histogram/Summary là các Counter-like series; áp dụng rate trước khi sum.

Tránh:

~~~promql
avg(
  rate(http_request_duration_seconds_sum[5m])
  /
  rate(http_request_duration_seconds_count[5m])
)
~~~

Câu cuối bình quân mean của các series, không cân theo số observations. Một instance ít request với duration rất lớn có thể làm kết quả sai lệch nghiêm trọng.

Nếu các observations có thể âm, **_sum** của classic histogram/summary có thể giảm mà không phải reset; lúc đó dùng rate(_sum) có thể sai. Cần thiết kế metric theo semantics phù hợp.

### 8.3. Native histogram và phép sum/avg

Với native histogram Counter:

~~~promql
rate(http_request_duration_seconds{job="checkout"}[5m])
~~~

có thể trả **histogram samples**, không phải các float bucket series.

Tổng native histograms từ nhiều instances:

~~~promql
sum by (route) (
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
~~~

Tính p95 theo route:

~~~promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
~~~

**avg** trên tập histogram samples thực hiện trung bình của các histogram theo số input series; **nó không đồng nghĩa với latency trung bình của mọi request**. Nếu muốn mean observed latency từ native histograms:

~~~promql
histogram_sum(
  sum(rate(http_request_duration_seconds{job="checkout"}[5m]))
)
/
histogram_count(
  sum(rate(http_request_duration_seconds{job="checkout"}[5m]))
)
~~~

Hoặc:

~~~promql
histogram_avg(
  sum(rate(http_request_duration_seconds{job="checkout"}[5m]))
)
~~~

Những ví dụ này yêu cầu client, Prometheus và backend/query engine hỗ trợ native histograms có schema tương thích.

### 8.4. Hành vi float/histogram cần nhớ

Theo semantics của các phiên bản Prometheus hiện hành:

| Phép tổng hợp | Float samples | Native histogram samples | Nhóm trộn float + histogram |
|---|---|---|---|
| **sum** | Cộng floats | Cộng histograms có thể reconcile bucket layout | Nhóm không hợp lệ, bị bỏ khỏi output kèm **warn annotation** |
| **avg** | Trung bình số học | Trung bình histogram samples theo nhóm | Nhóm không hợp lệ, bị bỏ khỏi output kèm **warn annotation** |
| **min** | Chọn float nhỏ nhất | Histogram samples bị **bỏ qua** | Chỉ xét float, có thể có **info annotation** |
| **max** | Chọn float lớn nhất | Histogram samples bị **bỏ qua** | Chỉ xét float, có thể có **info annotation** |

Nếu các native histogram layouts **không thể chuyển đổi tương thích**, việc cộng/trung bình cũng có thể không tạo được output group và có warning. Không giả định mọi backend/phiên bản luôn triển khai chính xác cùng khả năng.

**Điểm quan trọng:** **min/max(native histogram)** không có nghĩa “histogram nào có latency thấp/cao nhất”, vì min/max bỏ qua histogram samples. Muốn so sánh mean/p95 giữa các instances, hãy **chuyển histograms thành các float chỉ số cần so sánh**, ví dụ histogram_avg(rate(...)) hoặc histogram_quantile(...), rồi mới dùng min/max nếu thích hợp.

### 8.5. NaN và các giá trị không hữu hạn

Đối với các **float samples**, min/max tuân theo ngữ nghĩa số thực dấu phẩy động IEEE 754. Giá trị **NaN** thường không được chọn làm min/max nếu nhóm còn giá trị float hợp lệ; chỉ khi tất cả floats là NaN thì kết quả mới là NaN. Phép avg/sum có thể bị ảnh hưởng bởi NaN/Inf theo phép toán tương ứng.

Một lỗi chia cho mẫu số bằng 0 có thể làm các tỷ lệ trở thành **NaN** hoặc **+Inf**. Không dùng min/max như công cụ “tự làm sạch” dữ liệu bất thường; hãy điều tra mẫu số, metric nguồn và tính sẵn có của dữ liệu.

## 9. Dữ liệu vắng, mẫu bằng 0, staleness và mẫu số thay đổi

Aggregation chỉ tính trên **các phần tử thực sự có trong instant vector** tại thời điểm đánh giá. Prometheus không giả định các targets dự kiến phải có mặt, không tự tạo series mới có giá trị 0 cho nhãn bị thiếu, và không tự phân biệt “không có request” với “không thu thập được”.

### 9.1. Sample bằng 0 vẫn được tính

Trong bảng A–F, series **E** có giá trị **0** và vẫn được tính vào:

~~~promql
avg(
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

Vì có sáu series, kết quả là **40/6 ≈ 6,667**.

Nếu series E **biến mất hẳn** (target scrape lỗi hoặc metric bị loại, giả sử các series còn lại vẫn hiện diện), bộ dữ liệu hiện chỉ có **năm** giá trị: 10, 4, 6, 8, 12. Lúc đó:

~~~text
sum = 40    (tình cờ không đổi vì series bị mất có giá trị 0)
avg = 40/5 = 8
min = 4     (không còn giá trị 0)
max = 12
~~~

Từ cùng một tải thực tế, **avg tăng** và **min tăng** dù không có request mới, chỉ vì **một series bằng 0 đã biến mất khỏi tập đầu vào**. Điều này minh họa rõ vì sao data availability ảnh hưởng phép tổng hợp.

### 9.2. Nếu selector rỗng, không có “tổng bằng 0” tự động

Nếu query:

~~~promql
sum(
  checkout_inflight_requests{environment="does-not-exist"}
)
~~~

không chọn được series nào, kết quả là **empty vector**, không phải một sample có giá trị 0.

Tương tự:

~~~promql
avg(
  checkout_inflight_requests{environment="does-not-exist"}
)
~~~

không tự trả NaN hoặc 0 chỉ vì “chia cho 0 phần tử”. Không có nhóm nào để tính toán.

Việc Prometheus API trả **result: []** khác với **result chứa một sample có value "0"**. Dashboard Grafana có thể tùy cấu hình hiển thị một đường trống, nối điểm cũ hoặc chuyển null thành 0, nhưng đó không biến việc thiếu dữ liệu thành quan sát thật.

### 9.3. avg không theo dõi số nhóm mong đợi

Giả sử checkout phải có 3 instances. Khi một instance biến mất khỏi discovery, **avg by(service)** của các Gauge từ hai instances còn lại vẫn có thể trả số hợp lệ. Nó không gửi cảnh báo rằng instance thứ ba đang mất.

Có thể kiểm tra số các targets đang được scrape trong Prometheus:

~~~promql
count by (job) (
  up{job="checkout"}
)
~~~

Nếu job có một target cho mỗi instance, kết quả là số series **up hiện diện**, không phải số target lẽ ra phải tồn tại. Để đếm những target scrape thành công:

~~~promql
sum by (job) (
  up{job="checkout"}
)
~~~

vì **up=1** khi thành công và **up=0** khi thất bại. Nếu một target biến mất khỏi discovery hoàn toàn, nó **không còn góp 0** trong tổng và có thể khiến các thống kê vẫn nhìn đẹp.

Một phép tính thường dùng để xem tỷ lệ target scrape thành công trong số targets đang hiện diện:

~~~promql
avg by (job) (
  up{job="checkout"}
)
~~~

Nhưng đây **không phải một SLA uptime**: nó chỉ đánh giá các target có series ở thời điểm query và phụ thuộc cấu hình discovery.

### 9.4. Counter rate cũng chịu ảnh hưởng khi target mất

~~~promql
sum(
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

có thể giảm khi một instance ngừng được scrape, ngay cả khi traffic thật vẫn tồn tại mà chỉ dữ liệu từ instance đó bị mất. Không tự diễn giải throughput giảm là người dùng giảm truy cập.

Luôn đối chiếu:

~~~promql
up{job="checkout"}
~~~

~~~promql
count(
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

và inventory số targets mong đợi. Số Counter series được rate không nhất thiết bằng số instances, vì metric thường còn các nhãn method/route/status; dùng các nhãn phù hợp để đánh giá coverage.

### 9.5. “or vector(0)” không phải phép chữa mọi dữ liệu thiếu

Một số dashboard dùng:

~~~promql
sum(checkout_inflight_requests{job="checkout"}) or vector(0)
~~~

để hiển thị 0 nếu toàn bộ selector vắng. Điều này có thể phù hợp cho **một phép đếm mà trạng thái vắng được định nghĩa rõ là 0**, nhưng rất nguy hiểm khi mất dữ liệu do exporter lỗi.

Nếu dùng nó trong SLO hay alerting, người xem có thể nhầm “không đo được request” thành “không có request, hệ thống ổn”. Nên ưu tiên instrument các Counter/Gauge bắt buộc một cách nhất quán, kiểm tra scrape health và mô hình hóa absence có chủ đích trước khi zero-fill.

### 9.6. Nhãn mới hoặc giá trị rỗng có thể làm nhóm thay đổi

Một metrics pipeline có thể tạo nhãn **team**, **zone**, **pod** thông qua relabeling. Sau một lần rollout:

- **sum by(team)** có thể tách một nhóm thành hai nếu team đổi.
- **sum without(instance)** có thể đột ngột tạo nhiều nhóm mới nếu source thêm nhãn deployment.
- **avg by(zone)** có thể thay đổi mẫu số vì các replicas thay đổi zone hoặc không còn nhãn zone.
- Series thay đổi danh tính khi nhãn đổi, làm các biểu thức rate thiếu mẫu cho series mới.

Aggregation không tự chuẩn hóa các nhãn không nhất quán. Cần thiết kế nhãn ở instrumentation/service discovery và chú ý đợt thay đổi schema khi diễn giải biểu đồ.

## 10. Khác biệt giữa tổng hợp *theo chiều nhãn* và *theo thời gian*

Bốn phép **sum/avg/min/max** làm việc với **instant vector** gồm các sample của **nhiều series tại cùng một thời điểm đánh giá**.

Bốn hàm **sum_over_time/avg_over_time/min_over_time/max_over_time** nhận **range vector** và tính trên **nhiều sample theo thời gian của từng series**.

### 10.1. Sơ đồ hai chiều

~~~mermaid
flowchart TB
  A["Series A: t1, t2, t3"] --> TW["avg_over_time(A[5m])"]
  B["Series B: t1, t2, t3"] --> TU["avg_over_time(B[5m])"]
  C["Series C: t1, t2, t3"] --> TV["avg_over_time(C[5m])"]
  TW --> X["avg giữa các series"]
  TU --> X
  TV --> X
  X --> R["Một giá trị tại thời điểm query"]
~~~

Khi cần một average trên nhiều series trong 5 phút, phải xác định thứ tự đúng với ý nghĩa dữ liệu. **avg(avg_over_time(...[5m]))** là trung bình **của các trung bình từng series**, không nhất thiết tương đương trung bình của mọi samples hoặc trung bình có trọng số theo thời gian.

### 10.2. Đối chiếu truy vấn

**Giữa các instances tại một thời điểm:**

~~~promql
max(
  checkout_inflight_requests{job="checkout"}
)
~~~

**Đỉnh từng series trong 5 phút:**

~~~promql
max_over_time(
  checkout_inflight_requests{job="checkout"}[5m]
)
~~~

**Đỉnh trong 5 phút trên mọi instances:**

~~~promql
max(
  max_over_time(
    checkout_inflight_requests{job="checkout"}[5m]
  )
)
~~~

**Trung bình từng series trong 5 phút:**

~~~promql
avg_over_time(
  checkout_inflight_requests{job="checkout"}[5m]
)
~~~

**Trung bình của các trung bình series:**

~~~promql
avg(
  avg_over_time(
    checkout_inflight_requests{job="checkout"}[5m]
  )
)
~~~

Cách cuối xem các series có trọng số bằng nhau trong phép avg ngoài, dù số mẫu trong mỗi series khác nhau. Nó không tự là trung bình “cân bằng theo thời lượng” nếu scrape có khoảng cách không đều, cũng không là mean latency của tất cả requests.

### 10.3. Không nhầm sum của Counter với sum_over_time của Counter

~~~promql
sum(http_requests_total{job="checkout"})
~~~

cộng các **giá trị Counter thô tại thời điểm query**.

~~~promql
sum_over_time(http_requests_total{job="checkout"}[5m])
~~~

cộng **các giá trị Counter tích lũy tại nhiều lần scrape** trong cửa sổ, một phép tính thường **không có ý nghĩa nghiệp vụ để đo số requests**. Ví dụ cùng Counter tăng từ 1000→1100→1200, cộng thành 3300 không có nghĩa đã xử lý 3300 requests trong khoảng ấy.

Để tính **tổng số requests tăng ước tính trong cửa sổ**:

~~~promql
sum(
  increase(http_requests_total{job="checkout"}[5m])
)
~~~

Để tính **requests/giây**:

~~~promql
sum(
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

Cả **increase** và **rate** xử lý Counter reset và ngoại suy cửa sổ theo semantics của Prometheus; đó mới là hướng phù hợp cho Counter.

### 10.4. min/max theo thời gian và NaN

Hàm min_over_time/max_over_time không đồng nhất với **min/max** trên instant vector. Khi có float và histogram samples, hành vi của các hàm time range cũng có quy tắc riêng phụ thuộc kiểu mẫu và annotations. Đừng giả định hỗ trợ histogram của **sum/avg** được sao chép nguyên sang **min/max** hay các hàm _over_time.

Đối với dashboard Gauge nhiều nguồn, nên kiểm tra mức dữ liệu/kiểu mẫu được Prometheus trả trước khi dùng cả hai tầng tổng hợp; nếu metric cần giá trị tài nguyên cao nhất tại thời điểm hiện tại, **max by(...)** trên Gauge float thường đơn giản và dễ hiểu hơn.

## 11. Dùng sum/avg/min/max trong Grafana, recording và alerting rules

### 11.1. Dashboard tổng tải và tải trung bình

Một dashboard Grafana cho checkout có thể có:

| Panel | PromQL | Ý nghĩa |
|---|---|---|
| Tổng in-flight | **sum(checkout_inflight_requests{environment="production"})** | Tổng Gauge của các series đã chọn |
| Tải theo service | **sum by(service)(checkout_inflight_requests{environment="production"})** | Nhóm theo service |
| Tải theo zone | **sum by(service,zone)(checkout_inflight_requests{environment="production"})** | Tổng tải từng zone |
| Trung bình mỗi instance | **avg(sum by(instance)(checkout_inflight_requests{job="checkout",environment="production"}))** | Trung bình tổng tải mỗi instance |
| Giá trị cực đại theo route | **max by(route)(checkout_inflight_requests{job="checkout",environment="production"})** | Series lớn nhất ở mỗi route |
| Request throughput | **sum by(service)(rate(http_requests_total{environment="production"}[$__rate_interval]))** | Requests/giây theo service |

**$__rate_interval** là biến nội suy của Grafana, không phải PromQL thuần để copy nguyên sang Prometheus UI. Các giá trị bảng ví dụ A–H có thể được dùng làm số đối chiếu nếu hệ thống lab instrument đúng schema.

### 11.2. Recording rules: đặt tên rõ và giữ các nhãn cần thiết

Một rule định kỳ:

~~~yaml
groups:
  - name: checkout-aggregates
    interval: 30s
    rules:
      - record: service:checkout_inflight_requests:sum
        expr: |
          sum by (service, environment) (
            checkout_inflight_requests{job="checkout"}
          )

      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="checkout"}[5m])
          )
~~~

**recording rules tạo ra series mới**, giúp dashboard truy vấn một metric đã tính sẵn; nó **không đổi dữ liệu thô** và không tự loại samples cũ khỏi TSDB. Chúng có chi phí evaluation và lưu trữ bổ sung nên không tạo quá nhiều permutations nhãn/khung thời gian nếu không có nhu cầu thực.

Không đặt tên hậu tố **_total** cho recording rule đã chứa **rate**. Cũng không gọi kết quả **avg per-instance** là tổng dịch vụ; tên phải phản ánh phép toán và chiều nhóm.

### 11.3. Alert cho tổng tải vượt ngưỡng

~~~yaml
groups:
  - name: checkout-capacity
    interval: 30s
    rules:
      - alert: CheckoutInflightHigh
        expr: |
          sum by (service, environment) (
            checkout_inflight_requests{
              job="checkout",
              environment="production"
            }
          ) > 1000
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Tổng in-flight requests cao: {{ $labels.service }}"
          description: "Kiểm tra request queue, số replica và sức khỏe scrape."
~~~

Ngưỡng **1000** chỉ là ví dụ. **for: 5m** yêu cầu điều kiện biểu thức đúng liên tục theo lần đánh giá, không có nghĩa aggregator tự nhìn lại mọi samples trong năm phút.

Alert này giữ **service/environment**, vì vậy Alertmanager có thể route theo nhãn đó. Nếu query chỉ dùng **sum(...)** không có **by**, thông tin service/environment sẽ không được giữ, trừ nhãn được gắn lại trong rule labels.

### 11.4. Alert khi một instance có tổng tải cao

~~~yaml
groups:
  - name: checkout-hot-instance
    rules:
      - alert: CheckoutInstanceOverloaded
        expr: |
          sum by (job, environment, instance) (
            checkout_inflight_requests{
              job="checkout",
              environment="production"
            }
          ) > 300
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "Instance có tổng tải cao: {{ $labels.instance }}"
~~~

Nếu thay bằng:

~~~promql
max(
  sum by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
) > 300
~~~

sẽ chỉ có **một phần tử không nhãn** khi vượt ngưỡng, nên không còn **instance** để hiện trong notification. Nếu muốn alert **từng instance**, để phép **sum by(instance)** làm output rồi so sánh với ngưỡng là cấu trúc đúng.

### 11.5. Một alert dùng avg nhưng cần cảnh báo coverage

~~~promql
avg by (job) (up{job="checkout"}) < 0.9
~~~

có thể báo khi dưới 90% những target **có series up hiện diện** scrape thành công. Nhưng nếu một số targets bị xóa khỏi discovery hoàn toàn, mẫu số giảm và avg vẫn có thể bằng 1. Cần giám sát số lượng targets mong đợi từ inventory riêng, hoặc cơ chế discovery/availability riêng; không dùng avg(up) như lời đảm bảo mọi endpoint bắt buộc đều còn tồn tại.

### 11.6. HA và recording rules

Nếu hai Prometheus HA chạy cùng recording rule và đều remote write output lên cùng backend, các series đã tổng hợp vẫn có thể được nhân đôi bởi **replica labels**, tùy dedup của backend.

Không cho rằng “đã sum by(service)” thì dữ liệu HA tự được khử trùng. Tính đúng phụ thuộc **nơi aggregation thực hiện**, **tập source series được lấy** và **cấu hình backend HA**.

### 11.7. Grafana legend và thay đổi labels

Grafana thường dùng labels của kết quả để đặt tên series. Nếu một panel dùng **sum by(route)**, legend có thể chỉ còn route; nếu dùng **sum without(instance)**, legend có thể có nhiều nhãn như service, environment, zone và route.

Khi thay đổi **by/without**, phải đánh giá không chỉ giá trị mà cả:

- Dashboard variables và legend format.
- Alert routing và Alertmanager grouping.
- Recording rule output names/labels.
- Query được dùng trong vector matching phía sau.
- Dữ liệu remote/historical series identity khi rule output labels đổi.

Các nhãn output được xem là một phần của **hợp đồng dữ liệu** trong hệ thống quan sát.

## 12. Hiệu năng và kiểm soát cardinality của aggregation

### 12.1. Aggregation giảm số output, không nhất thiết giảm chi phí đọc input

Ví dụ Prometheus có 500 instances, mỗi instance xuất 40 route-series:

~~~text
500 instances × 40 routes = 20.000 input series
~~~

Một query:

~~~promql
sum by (service) (
  checkout_inflight_requests{environment="production"}
)
~~~

có thể trả một hoặc vài output series, nhưng Prometheus vẫn cần **tìm/đọc/xử lý nhiều input series** để tính tổng. Output ít hơn **không có nghĩa query luôn rẻ**.

Các regex rộng, time ranges dài, nhiều nhãn động và sample count lớn có thể gây tải CPU/RAM cao. Nếu biểu thức được dùng trong nhiều dashboards tự refresh, cân nhắc recording rule sau khi đánh giá tính đúng của label groups.

### 12.2. Số lượng nhóm quyết định số series output

Giả sử 20.000 input series:

- **sum(...)**: tối đa một nhóm kết quả cho tập float phù hợp.
- **sum by(service)**: theo số services.
- **sum by(service, route)**: theo số tổ hợp service-route.
- **sum by(instance, route)**: có thể vẫn gần 20.000 nhóm, **không giảm đáng kể cardinality**.

Những con số trên giả định các samples đủ điều kiện và không có lỗi kiểu histogram. Thêm nhóm nhãn có cardinality cao như **request_id** vào **by(...)** có thể khiến aggregation gần như không mang lại lợi ích thu gọn.

### 12.3. Sửa cardinality ở nguồn vẫn quan trọng

Nếu instrumentation gắn nhãn **user_id**, **session_id**, **request_id** hoặc raw URL, TSDB đã phải thu và quản lý rất nhiều series trước khi query sum/avg.

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

giảm số output, **không xóa hàng triệu series đầu vào** khỏi TSDB. Cần loại các nhãn không giới hạn ngay ở ứng dụng/exporter hoặc trước ingest một cách có kiểm soát, và đánh giá chi phí scrape/body/TSDB.

### 12.4. Không aggregate các đơn vị không tương thích

Một câu:

~~~promql
sum({__name__=~"http_.*"})
~~~

có thể vô tình cộng HTTP requests, duration seconds, body bytes và những metrics khác chỉ vì cùng tiền tố. Kết quả có thể hợp lệ về cú pháp nhưng **vô nghĩa về đơn vị**.

Nguyên tắc:

- Cộng **bytes với bytes**, requests với requests, Gauge count với các phần không trùng.
- Không cộng **CPU seconds Counter** với **CPU usage ratio Gauge**.
- Không cộng metric nhiều replicas nếu chúng chỉ là **bản sao HA của cùng một workload**.
- Không dùng avg của các tỷ lệ/mean khác trọng số khi mục tiêu là tỷ lệ/mean toàn thể.
- Khi dùng classic histogram, cần bảo toàn cấu trúc buckets/counter semantics.

### 12.5. Ước lượng chi phí và lựa chọn tần suất rule

Recording rule mỗi 30 giây xử lý vài trăm nghìn input series có thể làm Prometheus chậm nếu hạ tầng không đủ capacity. Đo:

- Evaluation duration của recording/alerting rules.
- Query timeouts và memory pressure.
- TSDB head series, churn và ingestion rate.
- Cardinality theo metric/job/labelset.
- Số series output mới của recording rules.
- Grafana refresh intervals và lượng truy vấn song song.

Không chọn một giá trị “an toàn” tuyệt đối cho số nhóm hoặc khoảng evaluation; mức hợp lý phụ thuộc quy mô Prometheus, retention, workload, remote backend và SLO của hệ thống.

## 13. Runbook: khi kết quả sum/avg/min/max không đúng kỳ vọng

### 13.1. Bảng triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Tổng số requests/giây quá lớn | Hai nguồn HA cùng được cộng; không dedup | Kiểm tra cluster/replica labels, backend HA query |
| Tổng có cả staging | Thiếu **environment="production"** | Đọc toàn bộ labelsets của selector đầu vào |
| **avg** tăng sau khi một instance mất | Mẫu số là số series hiện diện, không phải số replicas kỳ vọng | So **count(...)**, **up**, target inventory |
| **avg(mean latency)** khác mean hệ thống | Trung bình của các trung bình, không cân observations | Dùng **sum(rate(_sum))/sum(rate(_count))** |
| **min/max** không trả nhãn instance | Aggregator không giữ nhãn ngoài **by(...)** | Dùng **topk(1, ...)** hoặc giữ series trung gian |
| **max** không bằng đỉnh của cả ngày | max chỉ xét các series tại thời điểm query | Dùng **max_over_time(...[1d])** theo use case |
| **sum by(route)** thiếu job/environment | **by** chỉ giữ nhãn được liệt kê | Dùng **by(job,environment,route)** |
| **without(instance)** có nhiều nhóm ngoài dự kiến | Các nhãn khác như zone/deployment vẫn được giữ | Kiểm tra output labels; dùng by hoặc without rõ ràng |
| Sau rollout số nhóm đột ngột tăng | Nhãn mới/dynamic labels đổi khóa nhóm | Rà soát schema instrumentation, relabeling |
| Query aggregation trả rỗng | Selector đầu vào không có series, metric bị drop/stale | Chạy selector không aggregate, Targets UI, lookback |
| min/max trên native histogram không có giá trị | Chỉ hoạt động trên float samples | Tính histogram_avg/quantile rồi min/max trên float |
| sum/avg của nhóm trộn float và histogram bị mất | Kiểu samples không tương thích trong nhóm | Xem query annotations/warnings |
| Histogram p95 trả rỗng | Bỏ nhãn le hoặc histogram schema không phù hợp | Giữ le với classic, không dùng le cho native |
| Rule aggregate làm mất nhãn alert routing | Nhãn team/service bị loại qua by | Chỉnh grouping và annotations, kiểm tra Alertmanager |
| Dashboard chậm dù output chỉ một series | Phải đọc/xử lý quá nhiều input series | Kiểm tra cardinality, query cost, recording rules |

### 13.2. Bước 1 — chạy selector thô

Nếu thấy:

~~~promql
sum by (service) (
  checkout_inflight_requests{environment="production"}
)
~~~

trả giá trị lạ, chạy:

~~~promql
checkout_inflight_requests{environment="production"}
~~~

và đọc nhãn **job**, **service**, **instance**, **zone**, **route** cùng từng giá trị. Nếu selector đã trộn nhiều jobs hoặc clusters thì aggregation sẽ cộng đúng **một tập đầu vào sai**.

### 13.3. Bước 2 — đo số series và nhóm

~~~promql
count(
  checkout_inflight_requests{environment="production"}
)
~~~

~~~promql
count by (service, zone) (
  checkout_inflight_requests{environment="production"}
)
~~~

**count** chỉ đếm số phần tử instant vector, không cộng sample values. Nó cho biết mỗi nhóm hiện có bao nhiêu series; khi dùng avg, mẫu số thực chất chính là số samples đầu vào mỗi nhóm.

Nếu cần biết có bao nhiêu instances thay vì bao nhiêu instance-route series, có thể rút gọn:

~~~promql
count(
  count by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
)
~~~

Biểu thức trong cùng đếm **các giá trị instance đang có ít nhất một series phù hợp**; không tự phát hiện instances đã biến mất khỏi dữ liệu, cũng không đo tổng số targets mong đợi của cả cụm.

### 13.4. Bước 3 — kiểm tra nhãn trên output

So sánh:

~~~promql
sum by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

và:

~~~promql
sum without (instance) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

Xem **labels của result** trong Prometheus UI/API, không chỉ nhìn số. Nếu output unexpectedly tách theo zone/deployment, rất có thể dùng without mà quên rằng các labels đó được giữ. Nếu output mất service/environment, có thể by chưa bao gồm các labels cần thiết.

### 13.5. Bước 4 — xác minh type và đơn vị metric

Trước khi aggregate:

- Gauge đếm kết nối in-flight có thể cộng nếu mỗi kết nối chỉ được đếm ở một nguồn.
- Counter requests muốn throughput phải **rate rồi sum**.
- Mean latency muốn weighted mean phải tổng duration/count, không avg mean per-instance.
- Classic histogram muốn p95 phải giữ các buckets theo **le**.
- Native histogram muốn mean/p95 phải dùng histogram functions phù hợp.
- Không cộng các metrics có đơn vị khác nhau chỉ vì giống prefix.

Đọc **HELP/TYPE** ở exporter và xác nhận schema labels. Một metric bị đặt tên sai hoặc gắn labels trùng nguồn có thể tạo kết quả hợp lệ cú pháp nhưng sai ngữ nghĩa.

### 13.6. Bước 5 — kiểm tra sự vắng mặt và sức khỏe scrape

~~~promql
up{job="checkout"}
~~~

~~~promql
count by (job) (
  up{job="checkout"}
)
~~~

Nếu target không còn trong discovery, **up có thể biến mất** thay vì có giá trị 0. Khi đó aggregation trên metrics của target có thể giảm hoặc avg tăng do mẫu số đổi; không tự kết luận đây là biến động business traffic.

Nếu job bị giới hạn bởi **sample_limit**, **label_limit** hoặc **body_size_limit**, lần scrape có thể thất bại và metrics ứng dụng không được nhập. Kiểm tra **Status → Targets**, last scrape error và thông số scrape trước khi sửa biểu thức PromQL.

### 13.7. Bước 6 — kiểm tra nơi aggregation chạy

Kết quả khác nhau nếu:

- Truy vấn Prometheus local (một nguồn scrape).
- Truy vấn federation từ nhiều Prometheus.
- Truy vấn remote backend có/không có HA dedup.
- Một recording rule được đánh giá ở upstream Prometheus rồi lại aggregate thêm lần nữa ở downstream.
- Grafana sử dụng datasource hoặc biến cluster/environment khác.

Đừng tăng/giảm số kết quả bằng hệ số 2 để “sửa” HA khi chưa biết nguồn trùng; phải xác định từng replica và dedup đúng kiến trúc.

### 13.8. Bước 7 — chạy lại sau khi sửa

Một quy trình xác minh:

1. Selector thô trả đúng tập series.
2. **count** và số groups phù hợp dự kiến.
3. **by/without** giữ đúng labels.
4. **sum/avg/min/max** phù hợp phép tính tay trên một vài groups mẫu.
5. Với Counter, **rate trước aggregation** và không có spike giả do reset.
6. Với ratios/means, có weighted aggregation nếu use case yêu cầu.
7. Recording rules/alerts/Grafana vẫn hoạt động và nhãn routing còn đủ.
8. Query performance, series output cardinality và HA dedup không có vấn đề mới.

## 14. Bài thực hành: từ tám series thành bảng giám sát

### 14.1. Bối cảnh

Dùng lại dữ liệu A–H từ mục 1:

~~~text
A  checkout production checkout-1 vn-a /cart = 10
B  checkout production checkout-1 vn-a /pay  =  4
C  checkout production checkout-2 vn-b /cart =  6
D  checkout production checkout-2 vn-b /pay  =  8
E  checkout production checkout-3 vn-b /cart =  0
F  checkout production checkout-3 vn-b /pay  = 12
G  checkout staging    checkout-staging-1 vn-a /cart = 3
H  payments production payments-1 vn-a /pay =  7
~~~

Tất cả dùng tên metric **checkout_inflight_requests** và các label **job, environment, service, instance, zone, route**. Mục tiêu: viết query đúng, tính tay kết quả và giải thích nhãn nào tồn tại trên output.

### 14.2. Bài tập 1 — tổng checkout production

**Yêu cầu:** tính tổng số in-flight requests ở checkout production.

~~~promql
sum(
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Đáp án:** **40**. Nhóm tổng hợp không giữ labels ngoài. Không cộng G=3 staging hay H=7 payments.

### 14.3. Bài tập 2 — tổng theo route

~~~promql
sum by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Đáp án:** **/cart=16**, **/pay=24**; output giữ duy nhất nhãn **route**.

Nếu thêm nhãn **job** vào grouping:

~~~promql
sum by (job, route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

giá trị vẫn là 16/24 nhưng output cũng giữ **job="checkout"**, quan trọng cho dashboard/alert routing.

### 14.4. Bài tập 3 — tổng theo zone

~~~promql
sum by (zone) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Đáp án:** **vn-a=14**, **vn-b=26**.

Không nhầm **vn-a=14** với tổng mọi services ở vn-a (trong A–H còn staging G và payments H). Selector đã lọc checkout production trước khi nhóm.

### 14.5. Bài tập 4 — avg, min và max theo route

~~~promql
avg by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Đáp án:** **/cart≈5,333**, **/pay=8**.

~~~promql
min by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Đáp án:** **/cart=0**, **/pay=4**.

~~~promql
max by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Đáp án:** **/cart=10**, **/pay=12**.

Cả ba output đều giữ nhãn **route**, không giữ instance.

### 14.6. Bài tập 5 — trung bình *tổng mỗi instance*

Một yêu cầu khác: “Mỗi instance checkout production có bao nhiêu in-flight requests trung bình, nếu gom mọi route của nó lại?”.

~~~promql
avg(
  sum by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
)
~~~

**Đáp án:** tổng từng instance 14,14,12; **avg=40/3≈13,333**.

Giải thích vì sao **avg(checkout_inflight_requests{...})≈6,667** không phải đáp án: phép thứ hai lấy trung bình **theo sáu series instance-route**, không phải theo ba instances.

### 14.7. Bài tập 6 — biết giá trị và danh tính instance có tải lớn

Yêu cầu: liệt kê **hai** instances có tổng in-flight requests cao nhất.

~~~promql
topk(
  2,
  sum by (instance) (
    checkout_inflight_requests{job="checkout",environment="production"}
  )
)
~~~

**Đáp án:** checkout-1 và checkout-2 có tổng **14**. Phép **max(sum by(instance)(...))** cũng trả 14 nhưng không có nhãn instance, nên không đủ để liệt kê hai tên.

### 14.8. Bài tập 7 — kiểm tra by và without có bằng nhau không

So sánh:

~~~promql
sum by (route) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

và:

~~~promql
sum without (instance) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

**Đáp án:** **Không tương đương**. Câu đầu ra hai groups /cart=16, /pay=24. Câu sau còn giữ zone, chia thành bốn groups theo **zone+route** với tổng lần lượt 10,4,6,20; đồng thời giữ nhãn job/environment/service.

Tạo output có giá trị theo route giống nhau bằng:

~~~promql
sum without (instance, zone) (
  checkout_inflight_requests{job="checkout",environment="production"}
)
~~~

Nhưng nhãn output vẫn có thể nhiều hơn so với **by(route)**.

### 14.9. Bài tập 8 — thay một sample 0 bằng missing series

Nếu series E với giá trị 0 biến mất trong khi các series khác A–F vẫn có mặt, dự đoán bốn phép aggregate không nhóm.

**Đáp án:**

~~~text
Trước: sum=40; avg=40/6 ≈ 6,667; min=0; max=12
Sau:   sum=40; avg=40/5 = 8;      min=4; max=12
~~~

Bài học: **thiếu dữ liệu có thể thay đổi avg/min dù tổng không đổi**. Nếu target có sự cố scrape, phải có alert/coverage để phát hiện nguyên nhân.

### 14.10. Bài tập 9 — lựa chọn đúng cho Counter

Một hệ thống có hai Counter series theo instance, cùng metric **http_requests_total**. Viết query tổng requests/giây theo job mà vẫn xử lý reset từng instance.

~~~promql
sum by (job) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

**Đáp án:** đây là cấu trúc đúng. Không lấy rate của **sum Counter thô**. Nếu Counter còn các nhãn route/status, rate chạy trên từng labelset trước rồi sum nhóm theo job.

### 14.11. Bài tập 10 — tính mean latency toàn cụm

Có hai instances:

~~~text
A: total duration = 20 giây trên 100 requests => mean 0,2s
B: total duration = 90 giây trên 10 requests => mean 9s
~~~

**Hỏi:** mean latency toàn cụm là 4,6 giây hay 1 giây?

**Đáp án:** **1 giây**:

~~~text
(20 + 90) / (100 + 10) = 110 / 110 = 1s
~~~

Tính từ Counter/histogram phù hợp:

~~~promql
sum(rate(http_request_duration_seconds_sum{job="checkout"}[5m]))
/
sum(rate(http_request_duration_seconds_count{job="checkout"}[5m]))
~~~

**Không** dùng avg(mean của từng instance) khi request counts khác nhau.

### 14.12. Bài tập 11 — min/max với native histogram

Giả sử metric **http_request_duration_seconds** chứa native histogram samples. Dùng:

~~~promql
max(http_request_duration_seconds)
~~~

có giúp tìm histogram có latency p95 cao nhất không?

**Đáp án:** Không. Theo semantics PromQL, min/max chỉ xử lý **float samples** và bỏ qua histogram samples. Trước tiên phải chuyển histogram thành float đo p95 hoặc mean phù hợp:

~~~promql
max(
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
~~~

Ví dụ lấy **p95 cao nhất trong các series histogram hiện diện**; nếu muốn p95 toàn cụm, phải **sum native histograms sau rate trước khi gọi histogram_quantile** chứ không lấy max các p95 per-instance.

### 14.13. Lab tự kiểm tra bằng Prometheus UI/API

Trong một hệ thống Prometheus được cấp quyền, chọn metric Gauge có nhiều instances, ví dụ **process_resident_memory_bytes** nếu exporter có phát metric này:

1. Chạy selector thô và đọc nhãn **job**, **instance**.
2. Chạy **sum by(job)** và **avg by(job)**; ghi giá trị cho ít nhất hai jobs.
3. Dùng **count by(job)** để xác minh mẫu số của avg.
4. Chạy **min by(job)** và **max by(job)**; xác định giá trị cực trị nhưng không tự suy ra instance.
5. Dùng **topk(1, process_resident_memory_bytes)** để xem series có giá trị float lớn nhất trên tập đã chọn.
6. So sánh **sum without(instance)** với **sum by(job)** để xem còn nhãn nào tạo groups khác.
7. Chạy query có metric/label cố tình không tồn tại trong lab và xác minh output là **empty vector**.
8. Với Counter thực, thử **sum by(job)(rate(...[5m]))** và đối chiếu với phiên bản sum raw Counter để thấy khác đơn vị.
9. Đánh giá một recording rule trên môi trường thử nghiệm, kiểm tra tên/nhãn output.
10. Khôi phục cấu hình nếu có thay đổi trong lab, không sửa production chỉ để minh họa.

API instant query cho một biểu thức aggregation:

~~~bash
curl -G \
  --data-urlencode 'query=sum by (job) (process_resident_memory_bytes)' \
  http://localhost:9090/api/v1/query
~~~

Kết quả thường là **vector** gồm một sample cho mỗi job đang hiện diện; không phải một scalar mặc dù một job có thể chỉ tạo một output series.

Nếu thử recording rules:

~~~bash
promtool check rules /etc/prometheus/rules/aggregations.yml
~~~

Lệnh kiểm tra cấu hình không xác nhận tổng tải có đúng ngữ nghĩa; vẫn phải đối chiếu labels và số liệu thực ở Prometheus.

### 14.14. Tiêu chí hoàn thành

Người học hoàn thành khi có thể:

- Giải thích tại sao bốn phép aggregation nhận **instant vector** và rút gọn theo nhóm labels.
- Tính tay sum/avg/min/max và đối chiếu đúng với PromQL.
- Phân biệt **by** giữ những labels nào với **without** bỏ những labels nào.
- Không nhầm average trên các series với average per-instance/per-request hoặc average theo thời gian.
- Tính throughput bằng **sum(rate(...))** và nhận biết Counter reset/HA double-count.
- Tránh dùng **min/max trực tiếp lên native histogram samples** hoặc bỏ nhãn **le** của classic histogram.
- Phân biệt **0 với missing** và biết sự thiếu dữ liệu tác động thế nào lên avg/min/max.
- Tạo query/dashboard/rule có labels output phù hợp, giảm cardinality có ý thức và có quy trình xác minh.

## 15. Checklist nhanh và tài liệu tham khảo

### 15.1. Checklist trước khi đưa aggregation vào dashboard/alert

- [ ] Metric đầu vào có đúng **tên, kiểu, đơn vị và phạm vi**?
- [ ] Có trộn staging, production hoặc nhiều clusters/tenants không?
- [ ] Các sample có biểu diễn **những phần có thể cộng** mà không double-count?
- [ ] Nếu là Counter, đã thực hiện **rate/increase trước sum** chưa?
- [ ] Nếu cần mean/tỷ lệ toàn thể, đã cộng **tử số và mẫu số riêng** trước khi chia?
- [ ] **avg** đang chia theo số series đầu vào hay số instances/requests như mong muốn?
- [ ] **by(...)** giữ đủ labels cho dashboard, alert routing và vector matching?
- [ ] **without(...)** có vô tình giữ label mới làm tăng số groups?
- [ ] Min/max có cần **giá trị** hay cần cả **instance đạt cực trị**?
- [ ] Đã phân biệt aggregation theo labels với các hàm **_over_time**?
- [ ] Khi không có dữ liệu, kết quả có vắng thay vì 0 không?
- [ ] Có kiểm tra target inventory, **up**, staleness và số series hiện diện?
- [ ] Backend tập trung đã dedup HA phù hợp chưa?
- [ ] Nếu dùng Histogram, có giữ **le** cho classic và xử lý native/mixed types đúng?
- [ ] Đã đo tải query, cardinality và số series recording rules mới tạo?
- [ ] Đã kiểm thử trên một nhóm nhỏ và ghi lại dự kiến values/labels?

### 15.2. Ghi nhớ

- **sum(v):** cộng các sample values đang hiện diện trong mỗi nhóm.
- **avg(v):** trung bình số học của các phần tử trong mỗi nhóm, không tự cân theo số requests hay thời gian.
- **min(v)** và **max(v):** chọn giá trị nhỏ nhất/lớn nhất của float samples mỗi nhóm, không tự giữ danh tính series đạt cực trị.
- **by(...)** chỉ giữ các nhãn được liệt kê; **without(...)** bỏ các nhãn được liệt kê và giữ các nhãn còn lại.
- **Aggregation theo labels khác aggregation theo thời gian**: sum không thay sum_over_time, avg không thay avg_over_time.
- **Counter phải rate trước sum**; tổng Counter thô không phải requests/giây và có thể phá reset detection.
- **Tỷ lệ/mean toàn cụm cần weighted aggregation**: tổng tử số chia tổng mẫu số, không trung bình các tỷ lệ/mean per-instance không cùng trọng số.
- **Một series có giá trị 0 được tính; series biến mất thì không.** Thiếu dữ liệu có thể làm avg/min thay đổi mà ứng dụng không đổi.
- **sum/avg hỗ trợ native histogram samples theo điều kiện tương thích, min/max bỏ qua histogram samples.** Không coi histogram như float Gauge.
- **Giảm số kết quả không làm giảm cardinality TSDB đã ingest**; cần thiết kế metric/labels từ nguồn và kiểm soát HA dedup.

### 15.3. Tài liệu tham khảo chính thức

1. [Prometheus – Querying operators: Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): định nghĩa sum, avg, min, max, by/without, các nhãn kết quả và cách xử lý histogram samples.
2. [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, selector, lookback, staleness và kiểu float/histogram.
3. [Prometheus – Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, histogram_avg, histogram_sum/count và các hàm _over_time.
4. [Prometheus – Recording rules best practices](https://prometheus.io/docs/practices/rules/): conventions tên recording rules, cách aggregate numerator/denominator trước khi tính ratio.
5. [Prometheus – Recording rules configuration](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule files, evaluation và labels.
6. [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expr, for, labels và annotations cho Alertmanager.
7. [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic/native histograms, mean, quantile và caveats khi quan sát âm.
8. [Prometheus – Native histogram specification](https://prometheus.io/docs/specs/native_histograms/): histogram sample structure, bucket layout compatibility và reset semantics.
9. [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/): metric name, labels và danh tính time series.
10. [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): job, instance, up và scrape metrics.
11. [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): /api/v1/query và dữ liệu labels/sample trong result.
12. [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): đặt tên metric, labels và cardinality.
13. [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, retention và chi phí lưu trữ.

**Phạm vi bài học:** trọng tâm là dùng **sum, avg, min, max** để tổng hợp nhiều series, quản lý nhóm nhãn và diễn giải đúng đại lượng. Các phần rate, histogram, recording/alerting và query optimization là ứng dụng cần thiết của bốn phép tổng hợp, không thay thế những bài chuyên sâu về PromQL vector matching hoặc thiết kế hệ thống lưu trữ.
