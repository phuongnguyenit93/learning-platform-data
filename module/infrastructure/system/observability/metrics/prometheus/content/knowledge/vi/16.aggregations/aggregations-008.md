# Tỷ lệ từ tổng tử số và mẫu số thay vì trung bình các tỷ lệ riêng

## 1. Một dashboard có thể lệch hơn 20 lần dù mọi metric đều đúng

Hãy tưởng tượng một dịch vụ thanh toán chạy trên hai instances. Trong cùng một khoảng quan sát:

| Instance | Tổng requests | Requests HTTP 5xx | Tỷ lệ lỗi riêng |
| --- | ---: | ---: | ---: |
| `api-a`, ít traffic | 10 | 9 | 90% |
| `api-b`, nhiều traffic | 1.000 | 10 | 1% |
| **Toàn dịch vụ** | **1.010** | **19** | **?** |

Nếu lấy trung bình số học của hai tỷ lệ:

\[
\frac{90\%+1\%}{2} = 45{,}5\%.
\]

Nhưng người dùng thật đã gửi **1.010 requests**, trong đó có **19 requests lỗi**. Tỷ lệ đúng của toàn dịch vụ là:

\[
\frac{9+10}{10+1.000}\times100\%
=\frac{19}{1.010}\times100\%\approx1{,}881\%.
\]

**45,5% và 1,881% không đại diện cho cùng một câu hỏi.** Trung bình 45,5% coi **mỗi instance có trọng số như nhau**, dù một instance xử lý 100 lần traffic của instance kia. Tỷ lệ 1,881% trả lời câu hỏi vận hành: **“Trong toàn bộ request của dịch vụ, bao nhiêu phần trăm bị lỗi?”**

Trong Prometheus, khác biệt này thường chỉ là **vị trí đặt `sum()`, `avg()` và toán tử chia**. Khi thiết kế service-level indicators (SLI), error budget, dashboard Grafana hoặc alerting rules, đặt sai thứ tự có thể khiến hệ thống báo động giả hoặc che giấu lỗi thật.

Bài thuộc chương **Phép tổng hợp** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Phạm vi module kết nối mô hình chuỗi thời gian, scrape, discovery/relabeling, thiết kế nhãn và PromQL với recording/alerting rules, TSDB, Grafana, cardinality và hiệu năng. Bài này tập trung vào cách **tổng hợp tử số và mẫu số đúng theo đơn vị quan sát**.

Sau bài, bạn có thể:

- Chứng minh công thức **ratio of sums** và điều kiện để dùng nó.
- Phân biệt trung bình theo instance với tỷ lệ theo request/event/connection capacity.
- Viết PromQL cho HTTP error ratio, success ratio, HikariCP pool occupancy và histogram mean.
- Đặt `rate()` trước `sum()` khi các số đo đến từ Counter nhiều replicas.
- Giữ labels `by (...)` nhất quán giữa tử số/mẫu số để phép chia vector matching đúng.
- Xử lý tử số chưa tồn tại, mẫu số rỗng, traffic bằng 0, reset và dữ liệu thiếu mà không tô đẹp dashboard.
- Viết recording rules, alerts và lab xác minh với hai instances có traffic rất khác nhau.

## 2. Chứng minh: “tỷ lệ của tổng” chính là trung bình có trọng số

Gọi:

- `n_i` là **số sự kiện đạt điều kiện ở instance i** (tử số, ví dụ requests lỗi).
- `d_i` là **tổng số sự kiện hợp lệ ở instance i** (mẫu số, ví dụ tất cả requests).
- `r_i = n_i/d_i` là tỷ lệ riêng, khi `d_i > 0`.

Với nhiều instances, tỷ lệ trên toàn bộ các sự kiện là:

\[
R_{\text{global}}=\frac{\sum_i n_i}{\sum_i d_i}.
\]

Do `n_i=d_i r_i`, ta viết lại được:

\[
R_{\text{global}}
=\frac{\sum_i d_i r_i}{\sum_i d_i}
=\sum_i w_i r_i,
\qquad
w_i=\frac{d_i}{\sum_j d_j}.
\]

Đây là **trung bình có trọng số**, với trọng số là lượng quan sát tại mỗi instance. Trong ví dụ trên:

\[
w_a=\frac{10}{1.010}, \qquad
w_b=\frac{1.000}{1.010}.
\]

Vì vậy:

\[
R_{\text{global}}
=\frac{10}{1.010}\times90\%
 + \frac{1.000}{1.010}\times1\%
\approx1{,}881\%.
\]

Ngược lại, biểu thức:

\[
R_{\text{unweighted}}=\frac{1}{k}\sum_i r_i
\]

chỉ cho mỗi instance **cùng một trọng số `1/k`**. Nó có thể hữu ích nếu câu hỏi thật sự là **“tỷ lệ lỗi của một instance điển hình là bao nhiêu?”**, nhưng không phải tỷ lệ trên toàn bộ requests.

### 2.1. Khi nào hai công thức giống nhau?

Hai công thức cho cùng kết quả trong một số trường hợp, chẳng hạn:

1. Tất cả `d_i` bằng nhau và khác 0: mọi instance có cùng số sự kiện, nên trọng số đều nhau.
2. Tất cả `r_i` bằng nhau: dù các `d_i` khác nhau, tỷ lệ riêng vẫn giống nhau.
3. Một sự cân bằng đặc biệt khiến kết quả trùng tình cờ; không nên dựa vào điều này.

Khi traffic bị phân phối **không đều** giữa replicas, zones, routes hoặc clusters, sự chênh lệch có thể rất lớn.

### 2.2. Điều kiện để phép chia có nghĩa

Ratio of sums chỉ đúng khi:

- Tử số là **một phần của** mẫu số, cùng quần thể quan sát (cùng khoảng thời gian, filters, labels/ngữ nghĩa).
- Tử số và mẫu số cùng đơn vị (ví dụ requests/requests, errors/requests, active connections/max connections).
- Các phần tử được tổng hợp **không đếm trùng** cùng một sự kiện nếu mục tiêu là tỷ lệ trên các sự kiện duy nhất.
- Mẫu số tổng **lớn hơn 0** tại thời điểm muốn công bố tỷ lệ.
- Chọn đúng trọng số theo câu hỏi (lưu lượng request, số giao dịch, dung lượng pool, v.v.).

Nếu mục tiêu là “một request bất kỳ có xác suất lỗi bao nhiêu”, trọng số thích hợp là request count. Nếu mục tiêu là “một instance bất kỳ có tỷ lệ lỗi bao nhiêu”, trung bình theo instance có thể đúng nhưng cần **đặt tên rõ** để không nhầm thành service error rate.

## 3. Thứ tự PromQL: rate từng Counter trước, tổng hợp sau, chia cuối

Counter được scrape thành các series riêng cho mỗi `instance`, `status`, `route` hoặc `code`. Để tính tỷ lệ lỗi trên toàn service trong một cửa sổ 5 phút, dùng:

~~~promql
sum by (service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

**Ba tầng theo đúng thứ tự:**

1. `rate(...[5m])`: chuyển từng **Counter series** thành tốc độ/giây, xử lý Counter reset của **từng instance/label set**.
2. `sum by (service) (...)`: cộng các request rates của các series cùng service, **bỏ chiều instance/status/route** nhưng giữ service.
3. `/`: chia **tổng tốc độ lỗi** cho **tổng tốc độ requests** cùng service, tạo tỷ lệ không đơn vị.

~~~mermaid
flowchart TD
    A["Các Counter series theo instance và status"] --> R["rate từng series trong W=5m"]
    R --> E["Lọc errors 5xx → sum by(service)"]
    R --> T["Tất cả statuses → sum by(service)"]
    E --> DIV["error rate = errors_per_sec / requests_per_sec"]
    T --> DIV
    DIV --> OUT["Một ratio cho mỗi service"]
~~~

Không làm ngược thứ tự chỉ vì biểu thức có vẻ ngắn hơn.

### 3.1. Biểu thức thường sai: trung bình tỷ lệ từng instance

~~~promql
# Dễ sai nếu bạn muốn tỷ lệ lỗi của TOÀN DỊCH VỤ.
avg by (service) (
  (
    sum by (service, instance) (
      rate(http_requests_total{job="api",status=~"5.."}[5m])
    )
  )
  /
  (
    sum by (service, instance) (
      rate(http_requests_total{job="api"}[5m])
    )
  )
)
~~~

Biểu thức này tính một ratio cho mỗi `(service, instance)`, sau đó **lấy trung bình các ratios của những instance có mặt**. Trong ví dụ đầu bài, nó gần 45,5%, không phải 1,881%.

Không phải `avg()` sai về cú pháp. Nó trả lời một **câu hỏi khác**, nơi mỗi instance được coi như một phiếu biểu quyết ngang nhau.

### 3.2. Biểu thức sai thứ tự với Counter reset

~~~promql
# Không nên tổng Counter nhiều replicas trước rồi mới rate.
rate(
  (sum by (service) (http_requests_total))[5m:]
)
~~~

Trong subquery trên, Counter của các replicas đã bị gộp trước khi `rate()` xem từng chuỗi. Nếu một instance restart và reset Counter, mức tăng ở instance khác có thể che đợt reset, làm `rate()` nhận diện không đúng.

**Nguyên tắc:** `sum(rate(counter[5m]))`, không phải `rate(sum(counter))`. Cửa sổ `[5m]` cần đủ samples; không dùng `rate(counter[15s])` chỉ vì scrape interval 15 giây.

### 3.3. Rate của tổng hay tổng của rate?

Về mặt giải tích với các series trơn, đạo hàm của tổng bằng tổng đạo hàm. Nhưng Prometheus xử lý **Counter reset và các lần scrape không đồng bộ**, nên việc gộp Counter trước có thể phá nhận diện reset. Dùng `rate()` per-series rồi `sum()` là cách đúng cho counters của nhiều instances.

Với Gauge, tổng có thể dùng trực tiếp:

~~~promql
sum by (service) (hikaricp_connections_active)
~~~

Không áp `rate()` lên Gauge chỉ để công thức giống HTTP Counter.

## 4. Ví dụ số theo nhiều chiều và giữ labels chính xác

Giả sử metrics có labels:

~~~text
http_requests_total{service="checkout",environment="prod",instance="a",status="200"}
http_requests_total{service="checkout",environment="prod",instance="a",status="500"}
http_requests_total{service="checkout",environment="prod",instance="b",status="200"}
http_requests_total{service="checkout",environment="prod",instance="b",status="500"}
http_requests_total{service="inventory",environment="prod",instance="c",status="200"}
~~~

Tỷ lệ lỗi theo **service + environment**:

~~~promql
sum by (service, environment) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service, environment) (
  rate(http_requests_total[5m])
)
~~~

Kết quả có tối đa một phần tử cho mỗi bộ nhãn `(service, environment)` hiện diện ở **cả hai vế** của phép chia.

### 4.1. Nếu bỏ environment, chuyện gì xảy ra?

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Khi cả production và staging được chọn, chúng sẽ bị gộp cùng một service. Điều này có thể **làm tỷ lệ production trông nhỏ đi** vì staging có nhiều requests sạch, hoặc ngược lại. Chỉ gộp môi trường khi đó thực sự là mẫu số mong muốn.

### 4.2. Nếu tử số và mẫu số giữ labels khác nhau?

~~~promql
# Không nên: tử có nhãn service + instance, mẫu chỉ có service.
sum by (service, instance) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Phép arithmetic giữa hai instant vectors **match theo labels**. Với một vế có `instance` còn vế kia không, các phần tử thường không khớp, nên kết quả **rỗng**, không phải ratio bằng 0. Không chữa bằng `group_left` khi mục tiêu là tỷ lệ theo service: chỉ cần aggregate **cả hai vế về cùng bộ labels**.

### 4.3. Dùng without() hay by()?

Hai kiểu aggregation:

~~~promql
# Giữ rõ các chiều báo cáo mong muốn.
sum by (service, environment) (
  rate(http_requests_total[5m])
)

# Bỏ một số chiều, giữ các chiều còn lại.
sum without (instance, status, uri) (
  rate(http_requests_total[5m])
)
~~~

Chúng **chỉ tương đương khi** tập labels còn lại giống nhau. Nếu metrics có thêm `pod`, `cluster`, `namespace` hoặc `method`, `without(instance,status,uri)` vẫn giữ những chiều đó, có thể làm phân mảnh kết quả. Với SLI theo service, `by(service,environment)` thường rõ và dễ review hơn.

### 4.4. Tránh cộng nhầm cùng một request nhiều lần

Nếu exporter tạo hai series diễn tả cùng một request theo hai cách khác nhau (ví dụ metric từ ứng dụng và metric từ ingress), việc gộp không phân biệt nguồn có thể **đếm hai lần**. Ratio of sums chỉ chính xác nếu events ở các phần tử thật sự tạo thành một quần thể đo có ý nghĩa.

Ghi rõ nguồn, `job`, `service` và phạm vi observations trước khi tổng hợp. Không tin rằng `sum()` tự loại duplicates.

## 5. HTTP error rate, success rate và SLO

### 5.1. Error ratio theo service

~~~promql
# Tử số: số HTTP requests 5xx mỗi giây.
sum by (service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)

# Mẫu số: tổng HTTP requests mỗi giây.
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Chia hai kết quả:

~~~promql
sum by (service) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Kết quả 0.02 nghĩa là **2%** nếu tử số là phần của mẫu số và cả hai cùng phạm vi/time window. Grafana có thể dùng unit **Percent (0.0–1.0)**; không nhân `*100` rồi chọn loại percent đã tự nhân 100, sẽ hiển thị 200%.

### 5.2. Success ratio theo service

~~~promql
sum by (service) (
  rate(http_requests_total{job="api",status!~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

Biểu thức này coi mọi status **không phải 5xx** là thành công. Đó chỉ là định nghĩa đơn giản: với hệ thống thật, 4xx có thể là kết quả nghiệp vụ bình thường hoặc lỗi đáng tính, các 499/timeout có thể được ghi bằng metric/label khác, và ingress có thể trả lỗi trước khi request đến ứng dụng.

SLI **không được quyết định bởi phép toán tổng hợp**; nó phải định nghĩa rõ **sự kiện nào là good, bad và valid**, chọn nguồn thống nhất và đảm bảo good + bad phủ hết valid requests.

### 5.3. Tổng good và bad có chắc bằng tổng requests?

Để tỷ lệ có nghĩa:

~~~text
valid requests = good requests + bad requests
~~~

với điều kiện hai nhóm không trùng và không bỏ sót. Có thể kiểm chứng PromQL:

~~~promql
# Chênh lệch giữa tổng mọi status và tổng 2xx + 5xx
# (chỉ có ý nghĩa nếu định nghĩa valid chỉ gồm hai nhóm ấy).
sum by (service) (rate(http_requests_total[5m]))
-
(
  sum by (service) (
    rate(http_requests_total{status=~"2.."}[5m])
  )
  +
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
)
~~~

Nếu có 3xx/4xx hoặc missing label combinations, biểu thức có thể trả chênh lệch hoặc rỗng do vector matching. Đừng dùng kiểm tra minh họa này như một bất biến của mọi HTTP ứng dụng; hãy **thiết kế tập good/bad/valid thật** trước.

### 5.4. Error budget qua một khoảng thời gian

Trong một cửa sổ 1 giờ:

~~~promql
sum by (service) (
  increase(http_requests_total{status=~"5.."}[1h])
)
/
sum by (service) (
  increase(http_requests_total[1h])
)
~~~

`increase()` ước lượng mức tăng Counter trong giờ, xử lý resets và ngoại suy, có thể trả số lẻ. Khi tử/mẫu dùng **cùng cửa sổ**, tỷ lệ này có ý nghĩa gần với tỷ lệ số requests trong giờ. Tránh “lấy trung bình 60 tỷ lệ lỗi từng phút” nếu số requests mỗi phút chênh nhau; muốn tỷ lệ toàn giờ phải **tổng số lỗi / tổng số requests** trong giờ.

## 6. Vì sao trung bình các tỷ lệ theo thời gian cũng có thể sai?

Vấn đề không chỉ xuất hiện giữa instances. Các khoảng thời gian có lưu lượng khác nhau cũng cần trọng số khác nhau.

| Khoảng | Requests | Errors | Error ratio |
| --- | ---: | ---: | ---: |
| Phút A | 10 | 5 | 50% |
| Phút B | 1.000 | 10 | 1% |
| **Hai phút** | **1.010** | **15** | **1,485%** |

Trung bình hai tỷ lệ theo phút:

\[
\frac{50\%+1\%}{2}=25{,}5\%.
\]

Nhưng tỷ lệ trên **mọi requests của cả hai phút**:

\[
\frac{5+10}{10+1.000}\approx1{,}485\%.
\]

Do đó, với mục tiêu SLI theo request:

- Không `avg_over_time(error_ratio[1h:1m])` rồi coi đó là tỷ lệ requests lỗi trong giờ, trừ khi mỗi phút có cùng traffic hoặc định nghĩa của bạn là “phút điển hình”.
- Hãy dùng **cùng cửa sổ một giờ** trên Counters gốc rồi lấy `sum(increase(errors[1h])) / sum(increase(requests[1h]))`.
- Nếu dùng recording rules tạo numerator/denominator rates, giữ **cả hai** để có thể tổng hợp lại theo trọng số; chỉ lưu ratio không đủ để tái dựng ratio toàn kỳ chính xác.

### 6.1. Tính burn rate từ tỷ lệ đúng

Nếu SLO cho phép 0,1% lỗi (error budget fraction `0.001`), burn rate của toàn service là:

\[
\text{burn rate}
=\frac{R_{\text{error}}}{0.001}.
\]

Với `R_error=0.01` (1%), burn rate = **10**. Dùng ratio toàn service từ tổng error counts / total request counts. Không lấy trung bình burn rates của các instances mà bỏ qua request volumes.

Một PromQL minh họa:

~~~promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total[5m])
  )
)
/
0.001
~~~

Đây chỉ là **một cửa sổ**; multiwindow SLO burn-rate alert cần thêm các cửa sổ nhanh/chậm, ngưỡng traffic và chính sách alerting phù hợp.

## 7. Không phải mọi trường hợp đều cần trọng số request

### 7.1. HikariCP connection pool: trọng số là dung lượng

Giả sử hai JDBC pools:

| Pool | Active connections | Max connections | Mức sử dụng riêng |
| --- | ---: | ---: | ---: |
| Pool nhỏ | 9 | 10 | 90% |
| Pool lớn | 10 | 100 | 10% |
| **Tổng** | **19** | **110** | **17,273%** |

Trung bình `(90% + 10%)/2 = 50%` mang nghĩa mức sử dụng của **một pool được chọn ngẫu nhiên**. Nhưng mức sử dụng **tổng capacity kết nối** là:

\[
\frac{9+10}{10+100} \times 100\%
\approx17{,}273\%.
\]

PromQL:

~~~promql
# Tỷ lệ tổng số kết nối được mượn trên tổng sức chứa pools.
sum by (service) (
  hikaricp_connections_active{job="spring-boot"}
)
/
sum by (service) (
  hikaricp_connections_max{job="spring-boot"}
)
~~~

Đây là **Gauge/Gauge ratio**, không dùng `rate()` vì active/max là số lượng tại thời điểm đo.

**Cảnh báo quan trọng:** tỷ lệ tổng có thể thấp dù một pool nhỏ đang **bị bão hòa**. Với alert chẩn đoán, cần panel/alert riêng `active/max` theo `instance,pool` và `pending`. Tỷ lệ tổng là thông tin capacity toàn hệ thống, **không thay thế giám sát từng nút cổ chai**.

### 7.2. Kubernetes resource utilization

Ví dụ tổng CPU usage trên tổng CPU quota/limit chỉ có nghĩa khi bạn định nghĩa rõ các đối tượng thuộc tử và mẫu (containers có limit và không có limit, CPU cores vs seconds/second). Khi một số workloads không có CPU limit, mẫu số có thể **khuyết** so với tử số; phép chia đơn thuần sẽ sai.

Trước khi viết `sum(CPU used) / sum(CPU allowed)`, hãy chọn một quần thể có **cùng inventory** và đơn vị. Với CPU usage Counter, lấy `rate(container_cpu_usage_seconds_total[5m])` trước khi aggregate; với configured resource limit là Gauge thì cộng trực tiếp.

### 7.3. Có lúc cần trung bình theo instance thật

Nếu câu hỏi là “mức sử dụng CPU trung bình **của một instance**” hoặc “một người dùng thuộc khu vực nào có trải nghiệm tệ hơn”, trọng số theo request không luôn là đúng. Mỗi phép tính phải nêu **đơn vị lấy mẫu**: request, user, instance, pool, core, cluster hay thời điểm.

**Chỉ kết luận `sum(n)/sum(d)` đúng khi numerator/denominator thực sự định nghĩa tỷ lệ cần đo.** Nó không phải mẹo để thay mọi `avg()`.

## 8. Histogram: trung bình từ tổng sum/count, không trung bình mean từng instance

### 8.1. Classic histogram

Micrometer, Prometheus client hoặc exporter có thể công bố:

~~~text
http_request_duration_seconds_sum{service="checkout",instance="a"} 120.0
http_request_duration_seconds_count{service="checkout",instance="a"} 100
http_request_duration_seconds_sum{service="checkout",instance="b"} 300.0
http_request_duration_seconds_count{service="checkout",instance="b"} 1000
~~~

Các giá trị là Counter tích lũy ví dụ. Mean riêng:

~~~text
a: 120/100 = 1.2 giây/request
b: 300/1000 = 0.3 giây/request
avg(mean a, mean b) = 0.75 giây/request   ← trung bình theo instance
~~~

Mean cho **toàn bộ observations**:

\[
\frac{120+300}{100+1.000}
=\frac{420}{1.100}
\approx0{,}382\ \text{giây/request}.
\]

Trong PromQL, cần tính từ **tốc độ của Counter**:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Thứ tự **rate → sum → divide** cho mean latency trên quần thể requests trong cửa sổ, xử lý Counter resets. Không `avg by(service)(rate(_sum)/rate(_count))` nếu mỗi instance có lưu lượng khác nhau.

### 8.2. Native histogram

Native histogram lưu phân bố trong sample `http_request_duration_seconds`. Tính mean toàn service:

~~~promql
histogram_avg(
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Hoặc thể hiện rõ tỷ lệ của tổng:

~~~promql
histogram_sum(
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
/
histogram_count(
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Các hàm `histogram_sum` và `histogram_count` chuyển native histogram thành float đại lượng. Không dùng `sum by(service)(histogram_avg(rate(...)))`: đó là **tổng các mean riêng**, không phải mean chung. Không `avg` mean từng instance nếu các histogram có counts khác nhau.

### 8.3. Phần trăm requests dưới ngưỡng latency từ classic buckets

Với classic histogram, `http_request_duration_seconds_bucket{le="0.3"}` là Counter **tích lũy số quan sát nhỏ hơn hoặc bằng 0,3 giây**; `le="+Inf"` chứa toàn bộ observations:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
~~~

Đây là tỷ lệ toàn service theo **tổng số requests dưới ngưỡng / tổng requests**, không phải trung bình các tỷ lệ ở mỗi instance.

**Điều kiện:** bucket `le="0.3"` phải tồn tại đúng trong histogram schema. Nếu chỉ có `le="0.25"` và `le="0.5"`, đừng tự giả định bucket `0.3` đã được ghi; cần thay ngưỡng, thiết kế lại bucket boundaries hoặc chấp nhận cách ước lượng phù hợp.

### 8.4. Native histogram latency fraction

Một phép tính tương đương về mục đích:

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

Kết quả là **ước lượng** phần quan sát trong khoảng từ 0 đến 0,3 giây, phụ thuộc độ phân giải bucket của native histogram; không đảm bảo trùng chính xác với classic bucket ratio khi bucket layouts khác nhau.

### 8.5. Không trung bình p95 của từng instance

Đối với classic histogram:

~~~promql
# ĐÚNG: cộng bucket rates trước, sau đó tính p95.
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Không tính:

~~~promql
# KHÔNG THỂ coi trung bình các p95 riêng là p95 toàn dịch vụ.
avg by (service) (
  histogram_quantile(
    0.95,
    sum by (service, instance, le) (
      rate(http_request_duration_seconds_bucket[5m])
    )
  )
)
~~~

**Phân vị (quantile) không cộng tuyến tính.** Ngay cả nếu lấy trung bình p95 theo request counts, kết quả thường **không phải p95 của phân bố hợp nhất**. Muốn p95 toàn service phải **hợp nhất phân bố trước rồi tính quantile**, chấp nhận sai số bucket, hoặc dùng dữ liệu gốc thích hợp.

## 9. Các bẫy với mẫu số bằng 0, mất series và labels không khớp

### 9.1. Mẫu số bằng 0 không phải mẫu số vắng mặt

| Tử số | Mẫu số | Kết quả PromQL khi labels khớp | Diễn giải |
| ---: | ---: | --- | --- |
| 19 | 1.010 | `0.01881` | Tỷ lệ có nghĩa |
| 0 | 1.010 | `0` | Có traffic, không có sự kiện thỏa điều kiện |
| 0 | 0 | `NaN` | Không có quần thể quan sát để tính tỷ lệ |
| 5 | 0 | `+Inf` | Đầu vào không nhất quán hoặc chia cho 0 |
| Có phần tử | Không có series mẫu số cùng nhãn | **Vector rỗng** | Không có cặp vector matching |
| Không có tử số | Có mẫu số | **Vector rỗng** | Không thể chia một phần tử chưa tồn tại |

Một ratio `0/0` không có ý nghĩa “0% lỗi”: nó không có request nào để quan sát. Ngược lại, nếu mẫu số tổng có traffic dương và tử số được biết chắc bằng 0, tỷ lệ có thể là 0 hợp lệ.

### 9.2. Tử số chưa khởi tạo thành Counter series

Nhiều ứng dụng chỉ tạo Counter label combination `status="500"` khi có lỗi 500 đầu tiên. Khi traffic vẫn hoạt động nhưng **chưa từng xảy ra 5xx**, truy vấn:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
~~~

có thể **rỗng** (không có error series) thay vì một số 0. Trong khi đó tổng:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

có thể có dữ liệu. Nếu chia trực tiếp, service không có tử số sẽ biến mất khỏi kết quả.

Một cách bù 0 **có điều kiện theo mẫu số hiện diện**:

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
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Vế `or on(service)` chỉ tạo numerator 0 **cho service đã có series tổng requests**; không tự tạo service từ hư không. Nhưng ngay cả khi scrape thất bại hoặc traffic bị gián đoạn, những samples cũ trong cửa sổ có thể ảnh hưởng `rate()`, nên **phải có kiểm tra `up` và data freshness riêng**.

### 9.3. Xử lý mẫu số thật sự bằng 0

Nếu traffic rate bằng 0 thì ratio là chưa xác định; với dashboard có thể chọn **ẩn điểm**, hiện “không đủ traffic” hoặc dùng biểu diễn riêng thay vì ép 0%. Ví dụ chỉ giữ dịch vụ có traffic trên ngưỡng:

~~~promql
(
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
  sum by (service) (
    rate(http_requests_total[5m])
  )
)
and on (service)
(
  sum by (service) (
    rate(http_requests_total[5m])
  ) > 0
)
~~~

Phép `and` lọc giữ nhóm service chỉ khi mẫu số dương. Với alerting, chọn **ngưỡng traffic tối thiểu có ý nghĩa** như 1 RPS thay vì chỉ >0 nếu cần tránh báo động dựa trên một vài requests.

### 9.4. clamp_min không biến thiếu dữ liệu thành dữ liệu

~~~promql
sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))
/
clamp_min(
  sum by (service) (rate(http_requests_total[5m])),
  1e-9
)
~~~

`clamp_min` tránh chia cho đúng 0 **khi có float sample ở mẫu số**. Nó **không tạo mẫu số nếu vector rỗng**, không khớp lại labels, và không đảm bảo kết quả tỷ lệ có ý nghĩa khi traffic quá ít. Cẩn trọng vì chia cho một số cực nhỏ có thể cho ratio rất lớn nếu tử số chưa đồng bộ.

### 9.5. Đừng dùng or vector(0) cho mọi service

~~~promql
# Dễ gây hiểu nhầm: tạo thêm sample 0 không nhãn.
http_requests_total{status=~"5.."} or vector(0)
~~~

`vector(0)` có bộ labels rỗng, nên `or` với nhiều series có `service/instance` không tự điền zero cho đúng từng series. Có thể sinh thêm dòng 0 vô danh trong Grafana hoặc thay đổi semantics khi tổng hợp.

Dùng baseline từ **denominator đã có và cùng nhãn tổng hợp** như `0 * sum by(service)(rate(total[5m]))` khi nghiệp vụ cho phép, và luôn hiển thị data freshness/`up`.

## 10. Bias do lọc dữ liệu hoặc bỏ instances không có traffic

### 10.1. Instance có mẫu số 0

Giả sử ba instances:

| Instance | Errors | Requests | Ratio riêng |
| --- | ---: | ---: | --- |
| A | 1 | 10 | 10% |
| B | 2 | 100 | 2% |
| C | 0 | 0 | Không xác định |

Tỷ lệ toàn service là:

\[
\frac{1+2+0}{10+100+0}\approx2{,}727\%.
\]

Không đưa instance C vào `avg(r_i)` như “0%” hoặc “100%”, vì nó **không có mẫu quan sát**. Cũng không dùng `count(instances)` thay cho request counts để làm trọng số nếu mục tiêu là request-level ratio.

### 10.2. Instance có traffic nhỏ có thể có tỷ lệ cực đoan

Một instance chỉ có 1 request bị lỗi thì ratio riêng là 100%, nhưng nó không chứng minh 100% của toàn service lỗi. Đây là lý do các biểu đồ per-instance có thể rất nhiễu khi traffic thấp, và cũng là lý do **nên xem cả tỷ lệ và lượng requests tuyệt đối**.

### 10.3. Nhầm service-level với “trung bình của các nhóm”

Một phép tính tương tự thường xuất hiện giữa zones:

~~~promql
# Sai khi cần request-weighted ratio toàn vùng:
avg by (service) (
  sum by (service, zone) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  /
  sum by (service, zone) (
    rate(http_requests_total[5m])
  )
)
~~~

Nếu một zone xử lý 99% traffic, trung bình đơn giản của zone ratios sẽ không phản ánh trải nghiệm của request bất kỳ. Cách đúng cho **toàn service**:

~~~promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

**Một chiều khác:** có những SLO mà mỗi **người dùng** phải được bảo vệ ngang nhau, không phải mỗi request. Khi đó cần thiết kế telemetry và định nghĩa SLI riêng theo users/transactions, thay vì mặc định request-weighted ratio.

### 10.4. Simpson's paradox và việc chia nhóm

Khi tỷ trọng traffic giữa các nhóm đổi, tỷ lệ tổng có thể tăng/giảm dù tỷ lệ từng nhóm cải thiện. Đây là dạng **nghịch lý Simpson**: thành phần mẫu số thay đổi gây hiệu ứng tổng hợp.

Ví dụ nếu requests chuyển từ route nhanh/ít lỗi sang route phức tạp/nhiều lỗi, tỷ lệ tổng có thể xấu đi dù mỗi route đều được tối ưu. Vì thế:

- SLI tổng phục vụ trải nghiệm chung và SLO.
- Panel theo `route`, `region`, `status_class` giúp giải thích thay đổi thành phần traffic.
- Không thay thế SLI tổng bằng trung bình các tỷ lệ riêng; hiển thị **cả hai góc nhìn** khi điều tra.

## 11. Recording rules: lưu tử số và mẫu số trước khi lưu tỷ lệ

Một thiết kế có thể tái sử dụng:

~~~yaml
groups:
  - name: service-http-sli
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_5xx:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total{job="api",status=~"5.."}[5m])
          )

      - record: service:http_error_ratio:rate5m
        expr: |
          (
            service:http_5xx:rate5m
            or on (service, environment)
            (
              0 * service:http_requests:rate5m
            )
          )
          /
          service:http_requests:rate5m
~~~

Đây là các recording rules minh họa. Nhịp `interval:30s` phải phù hợp với `scrape_interval`, cửa sổ `[5m]` và mức tải Prometheus. Nếu `service:http_requests:rate5m` vắng mặt do instrumentation/scrape, fallback zero **không bịa** một mẫu số; tỷ lệ vẫn rỗng. Khi mẫu số bằng 0, ratio vẫn có thể là NaN.

**Lý do nên lưu tử và mẫu riêng:**

1. Có thể hiển thị **requests/s và errors/s** bên cạnh ratio.
2. Có thể gộp từ `zone` lên `region` hoặc từ `service` lên `platform` bằng tổng tử/tổng mẫu — nhưng chỉ khi recording series còn giữ chiều cần gộp.
3. Có thể phát hiện tỷ lệ thiếu do input thiếu.
4. Có thể tính lại tỷ lệ theo cửa sổ hoặc đơn vị quan sát khác từ raw counters khi cần, thay vì chỉ còn các tỷ lệ đã mất trọng số.

**Lưu ý:** nếu recording rules chỉ giữ `service,environment`, không thể lấy từ chúng ratio **theo instance** vì nhãn `instance` đã bị loại. Thiết kế cấp aggregation phù hợp trước khi ghi.

### 11.1. Không lưu ratio rồi avg thêm lần nữa

~~~promql
# Không nên coi đây là error ratio toàn production khi env/zone có traffic khác.
avg by (service) (service:http_error_ratio:rate5m)
~~~

Để tổng hợp lại qua zones, cần recording metrics **numerator** và **denominator** theo zone, rồi:

~~~promql
sum by (service) (service_zone:http_5xx:rate5m)
/
sum by (service) (service_zone:http_requests:rate5m)
~~~

Ví dụ cuối giả định đã có hai recording series `service_zone:*` được tạo ở cấp `(service,zone)`; nó không tự tồn tại từ ba rules trước.

### 11.2. Alias và điều kiện label của recording rule

Khi có thêm labels như `cluster`, `environment`, `namespace`, phải chọn cùng bộ labels ở cả numerator/denominator. Khi recording metrics có cùng bộ labels, phép chia số học ghép một-một tự nhiên hơn. Không dùng phép `ignoring(instance) group_left` để “vá” những series đã aggregate sai; nó có thể lặp denominator cho nhiều numerators và thay đổi ngữ nghĩa ratio.

## 12. Alerting rules: tỷ lệ cao phải có traffic có ý nghĩa

### 12.1. Alert error ratio trên toàn service

~~~yaml
groups:
  - name: service-http-alerts
    rules:
      - alert: ServiceHTTPErrorRatioHigh
        expr: |
          (
            (
              sum by (service) (
                rate(http_requests_total{job="api",status=~"5.."}[5m])
              )
              /
              sum by (service) (
                rate(http_requests_total{job="api"}[5m])
              )
            ) > 0.05
          )
          and on (service)
          (
            sum by (service) (
              rate(http_requests_total{job="api"}[5m])
            ) > 1
          )
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ lỗi HTTP 5xx của {{ $labels.service }} vượt 5%"
          description: "Kiểm tra requests/s, errors/s, instances và các thay đổi traffic."
~~~

Ngưỡng 5% và tối thiểu >1 request/giây **chỉ là ví dụ**, không phải SLO mặc định. Tử số chưa có series sẽ không tạo alert — có thể phù hợp vì không có lỗi, nhưng cần alert riêng về **mất metrics/scrape**. Khi traffic cực thấp, một lỗi đơn lẻ có thể tạo tỷ lệ 100%; ngưỡng traffic giảm báo động nhiễu nhưng cũng có nguy cơ bỏ qua service quan trọng lưu lượng thấp. Thiết kế theo SLO thật.

### 12.2. Phân biệt ít lỗi với mất quan sát

~~~yaml
groups:
  - name: monitoring-presence
    rules:
      - alert: APIScrapeFailed
        expr: up{job="api"} == 0
        for: 2m
        labels:
          severity: warning

      - alert: APIJobMissing
        expr: absent(up{job="api"})
        for: 5m
        labels:
          severity: critical
~~~

`up == 0` chỉ phát hiện targets còn được quản lý nhưng scrape thất bại. `absent(up{job="api"})` chỉ phát hiện **toàn bộ job không còn series**, không phát hiện thiếu một replica trong năm. Nếu Prometheus chết, nó không tự chạy rules; cần external monitoring hoặc thiết kế HA.

Một alert ratio **không bao giờ được coi là thay thế** cho kiểm tra completeness/inventory. Đặt `No data` trong alert evaluator thành một trạng thái được xử lý có chủ đích, không tự coi là 0 lỗi.

### 12.3. Ngưỡng tính trên percent hay fraction?

PromQL trả ratio `0.05` cho 5%; Grafana có thể định dạng thành 5%. Nếu alert dùng `> 5` thì nghĩa là lớn hơn **500%**, phần lớn không bao giờ firing đối với tỷ lệ thông thường.

Chọn một quy ước:

- Lưu recording ratio ở dạng **0–1**.
- Dùng ngưỡng alert kiểu `0.05`.
- Ở Grafana đặt unit percent phù hợp với fraction.
- Chỉ nhân 100 khi bạn thật sự có nhu cầu xuất đại lượng 0–100, và ghi rõ tên/units.

## 13. Lab đầy đủ: hai synthetic exporters với traffic lệch nhau 100 lần

Lab tái hiện **đúng bài toán 90% + 1% không thể lấy trung bình**. Dùng Docker Compose, Python `prometheus-client` và Prometheus. Các Counter được tăng theo kịch bản tổng hợp; **không phải HTTP requests thực tế của người dùng**. Điều này giúp so sánh toán học mà không tạo load test lên dịch vụ thật.

Tạo các file sau **trong thư mục lab riêng**, không tạo file mới trong module tài liệu.

### 13.1. File `app.py`: counter synthetic theo instance profile

~~~python
import os
import time
from prometheus_client import Counter, start_http_server

PROFILE = os.environ.get("PROFILE", "a")
if PROFILE == "a":
    total_per_tick, errors_per_tick = 10, 9
elif PROFILE == "b":
    total_per_tick, errors_per_tick = 1000, 10
else:
    raise ValueError("PROFILE must be a or b")

requests = Counter(
    "demo_http_requests",
    "Synthetic HTTP request counter for aggregation lessons.",
    ["status"],
)
success = requests.labels(status="200")
failed = requests.labels(status="500")

start_http_server(8000, addr="0.0.0.0")
while True:
    success.inc(total_per_tick - errors_per_tick)
    failed.inc(errors_per_tick)
    time.sleep(5)
~~~

Prometheus client Python tự đặt tên Counter exposition thành `demo_http_requests_total`. Nhờ `requests.labels(...)` được tạo trước, cả 200 và 500 series tồn tại từ đầu, dù có thể mới ở giá trị 0 trong thời gian cực ngắn.

Hai profiles cùng tăng mỗi 5 giây:

~~~text
api-a: 10 requests/tick, 9 errors/tick
api-b: 1000 requests/tick, 10 errors/tick
~~~

Ứng dụng synthetic **không có HTTP business route** và không gửi 1.010 HTTP requests thật ở mỗi vòng; Counter được tăng bằng `inc()` để mô phỏng. Chỉ dùng cho bài học, không dùng như workload generator.

### 13.2. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: aggregation-demo
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          service: checkout
          environment: lab
~~~

Nhãn `instance` sẽ mặc định lấy từ `__address__`, nên hai targets phân biệt được. Nhãn `service="checkout"` giúp chúng được gộp khi chạy `sum by(service)`.

### 13.3. File `compose.yaml`

~~~yaml
services:
  api-a:
    image: python:3.12-slim
    environment:
      PROFILE: a
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  api-b:
    image: python:3.12-slim
    environment:
      PROFILE: b
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - api-a
      - api-b

volumes:
  prometheus-data:
~~~

Các service exporters không publish port ra host; Prometheus scrape chúng trong Docker network. Chỉ API/UI Prometheus được bind vào `127.0.0.1` trên host để hạn chế truy cập trong lab. Production cần pin image versions/digests, build dependencies vào image thay vì tải lúc runtime và áp dụng TLS/auth/network policies thích hợp.

### 13.4. Khởi chạy và kiểm tra

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 api-a
docker compose logs --tail=40 api-b
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Truy cập:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/
~~~

Kiểm tra:

~~~promql
up{job="aggregation-demo"}

demo_http_requests_total{job="aggregation-demo"}

sum by (instance) (
  rate(demo_http_requests_total{job="aggregation-demo"}[1m])
)
~~~

Sau vài chu kỳ scrape, nên thấy hai targets `UP` và rates theo instance xấp xỉ:

~~~text
api-a: 2 requests/s
api-b: 200 requests/s
~~~

Do exporter tăng counters theo tick 5 giây còn scrape 10 giây với lịch không hoàn toàn đồng bộ, các rates có thể dao động nhẹ; dùng cửa sổ 1–5 phút và chờ ít nhất hai scrapes.

### 13.5. Query A — Tỷ lệ lỗi thật toàn service

~~~promql
sum by (service) (
  rate(demo_http_requests_total{
    job="aggregation-demo",status="500"
  }[1m])
)
/
sum by (service) (
  rate(demo_http_requests_total{job="aggregation-demo"}[1m])
)
~~~

Kỳ vọng gần:

~~~text
Errors/s: (9 + 10)/5 = 3.8/s
All requests/s: (10 + 1000)/5 = 202/s
Ratio: 3.8 / 202 ≈ 0.01881188 = 1.881188%
~~~

### 13.6. Query B — Trung bình hai tỷ lệ riêng (để đối chiếu sai lầm)

~~~promql
avg by (service) (
  (
    sum by (service, instance) (
      rate(demo_http_requests_total{
        job="aggregation-demo",status="500"
      }[1m])
    )
  )
  /
  (
    sum by (service, instance) (
      rate(demo_http_requests_total{job="aggregation-demo"}[1m])
    )
  )
)
~~~

Kỳ vọng gần:

~~~text
api-a: 9 / 10 = 90%
api-b: 10 / 1000 = 1%
avg: (90% + 1%) / 2 = 45.5%
~~~

Kết quả A và B rất khác. **Cả hai đều đúng toán học cho hai định nghĩa trọng số khác nhau**, nhưng **A** mới là tỷ lệ requests lỗi trên toàn dịch vụ.

### 13.7. Query C — Nhìn riêng tử số, mẫu số và mỗi instance

~~~promql
# Tổng 5xx RPS theo instance.
sum by (instance) (
  rate(demo_http_requests_total{job="aggregation-demo",status="500"}[1m])
)

# Tổng request RPS theo instance.
sum by (instance) (
  rate(demo_http_requests_total{job="aggregation-demo"}[1m])
)

# Tổng request RPS trên service.
sum by (service) (
  rate(demo_http_requests_total{job="aggregation-demo"}[1m])
)
~~~

Xác minh rằng query A dùng **các tổng thật**, không tự đổi mẫu số của api-b thành bằng api-a.

### 13.8. Query D — So sánh hai cửa sổ và một instance DOWN

~~~promql
sum by (service) (
  rate(demo_http_requests_total{job="aggregation-demo",status="500"}[5m])
)
/
sum by (service) (
  rate(demo_http_requests_total{job="aggregation-demo"}[5m])
)
~~~

Cửa sổ 5 phút thường cho đường tỷ lệ ổn định hơn cửa sổ 1 phút, nhưng ít nhạy với thay đổi vừa xảy ra. Nếu tắt riêng một exporter để thử tình huống thiếu instance trong **lab**, ví dụ:

~~~bash
docker compose stop api-b
~~~

Prometheus có thể ghi `up{instance="api-b:8000"}=0`, còn `demo_http_requests_total` của target ấy trở nên stale. Sau khi samples cũ ra khỏi cửa sổ `[5m]`, ratio toàn service sẽ chủ yếu phản ánh api-a (khoảng 90%). Đây là thay đổi **quần thể đang được quan sát**, không phải phép toán sai. Cần giám sát target count/expected inventory để biết vì sao tỷ lệ tăng.

Khởi động lại:

~~~bash
docker compose start api-b
~~~

Exporter khởi động lại cũng làm Counter reset; `rate()` tính riêng từng series giúp xử lý reset thông thường. Nếu thiếu samples ngay sau restart, query có thể tạm thời rỗng cho instance đó.

### 13.9. Kết thúc lab

~~~bash
docker compose down
~~~

Lệnh này không xóa named volumes theo mặc định; dữ liệu Prometheus cũ còn giữ khi chạy lại. Nếu tái sử dụng volume, bạn có thể quan sát lịch sử và các giai đoạn stale/restart; không xóa volumes của môi trường có dữ liệu cần bảo toàn.

## 14. Dashboard Grafana: hiển thị tỷ lệ và trọng số cùng lúc

Một dashboard tốt không chỉ vẽ một đường error ratio. Nên có các panels bổ trợ:

| Panel | PromQL / đại lượng | Câu hỏi |
| --- | --- | --- |
| Service error ratio | `sum by(service)(rate(errors[5m])) / sum by(service)(rate(total[5m]))` | Tỷ lệ request lỗi trên toàn service |
| Service 5xx RPS | `sum by(service)(rate(errors[5m]))` | Tử số đang tăng do lỗi thực không? |
| Service total RPS | `sum by(service)(rate(total[5m]))` | Mẫu số có đủ traffic không? |
| Error ratio per instance | `sum by(service,instance)(rate(errors[5m])) / sum by(service,instance)(rate(total[5m]))` | Instance nào có tỷ lệ bất thường? |
| Request RPS per instance | `sum by(instance)(rate(total[5m]))` | Những instances gánh bao nhiêu traffic? |
| Scrape health | `up{job="api"}` | Có target không scrape được không? |
| Hikari pool saturation | `active/max` theo pool và toàn service | Có pool nhỏ bị kẹt dù toàn dịch vụ còn capacity? |
| HTTP p95 từ histogram | `histogram_quantile(0.95,sum by(le,service)(rate(bucket[5m])))` | Độ trễ toàn service, không phải avg p95 |

Trong bảng, `errors` và `total` là tên viết tắt về mặt giải thích; trong dashboard thực dùng các metric names chính xác như `http_requests_total{status=~"5.."}` và `http_requests_total`.

**Grafana transform “mean” giữa hai series tỷ lệ không thay thế PromQL weighted ratio.** Cách an toàn là xây numerator và denominator ở Prometheus, cùng nhãn `service`, rồi chia. Đơn vị của ratio thường là fraction 0–1; Grafana có chế độ hiển thị percent tương ứng.

### 14.1. Gợi ý legend

Tách tên hiển thị:

- `Service HTTP 5xx ratio (request-weighted)`.
- `Per-instance 5xx ratio (diagnostic)`.
- `Requests/s by instance`.
- `5xx requests/s by instance`.

Tránh tên chung chung “Average error rate” nếu không nói rõ **trung bình theo request hay theo instance**.

### 14.2. Nếu dùng panel SLO theo region

Trước khi gộp service trên nhiều regions, cân nhắc SLO có cam kết riêng từng vùng không. Một global ratio tốt có thể che region ít traffic nhưng gặp sự cố nghiêm trọng. **Hiển thị toàn cục và phân nhóm** phù hợp định nghĩa dịch vụ; không chọn một phép aggregation duy nhất cho mọi quyết định.

## 15. Cardinality, hiệu năng và bảo mật của phép tổng hợp

### 15.1. `sum()` giảm số series ở đầu ra, không xóa series gốc

Giả sử 40 instances × 30 routes × 5 status classes có tối đa:

\[
40\times30\times5=6.000\ \text{series}
\]

cho một Counter. Nếu scrape mỗi 15 giây và mọi series xuất liên tục, đó là gần **24.000 samples/phút** chỉ cho metric này. Query:

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

có thể trả chỉ **một hoặc vài output series**, nhưng Prometheus vẫn phải đọc các series đầu vào cần thiết. `sum()` **không làm giảm cardinality đã ingest vào TSDB**. Muốn giảm chi phí nguồn, cần thiết kế labels/metric_relabel/collectors từ trước, không chỉ thay cách hiển thị.

### 15.2. Chọn chiều group-by có chủ đích

Nếu dùng:

~~~promql
sum by (service, route, status, instance, pod_uid) (
  rate(http_requests_total[5m])
)
~~~

thì gần như giữ nguyên nhiều chiều cardinality cao, không thật sự tạo service SLI. Với ratio toàn service:

~~~promql
sum by (service, environment) (rate(http_requests_total[5m]))
~~~

Chỉ giữ các chiều cần thiết. Không gắn raw URL, user_id, request_id, email, token hoặc transaction ID vào labels làm mẫu số/tử số; đó là rủi ro cardinality và rò rỉ thông tin. Điều tra chi tiết request nên dùng logs/traces với quyền và retention riêng.

### 15.3. Histogram aggregation có chi phí riêng

Classic histogram có nhiều `le` buckets; khi tính p95 cần giữ `le` trong aggregate. Native histogram chứa bucket distribution trong sample và có các giới hạn tương thích schema khi gộp; không coi một native histogram là scalar để chia với request rate.

Nếu chuyển từ classic sang native, phải kiểm tra query/rules, sample-type mixing warnings, remote write và dashboards. Trong giai đoạn chuyển đổi, những series bị loại khỏi aggregation có thể khiến ratio/latency bị thiếu contributors mà không thành query error. Kiểm tra API warnings và expected series counts, không chỉ nhìn đồ thị.

### 15.4. Query budget

Một ratio có hai vế `sum(rate(...[5m]))` có thể quét nhiều series. Khi dùng hàng chục panels và time range 30 ngày, tổng chi phí có thể lớn. Dùng recording rules với cadence hợp lý cho service-level numerator/denominator, nhưng nhớ chúng cũng tốn CPU và storage.

Không đặt `step` quá nhỏ chỉ để vẽ nhiều pixels; step ảnh hưởng số lần đánh giá đồ thị, không tạo thêm raw scrape samples. Cửa sổ `[W]` cần đủ sample (thường bắt đầu từ ít nhất 4× scrape interval cho rate) và phù hợp với mức phát hiện SLO.

## 16. Runbook khi tỷ lệ toàn service bất thường

| Dấu hiệu | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| Ratio global rất cao nhưng đa số requests thành công | Có đang `avg` per-instance ratios không? | So sánh `sum(error)/sum(total)` và các weights |
| Global ratio thấp nhưng một instance lỗi gần 100% | Instance lỗi có ít traffic | Xem per-instance ratios **và** RPS tuyệt đối |
| Ratio biến mất | Tử/mẫu không có series hoặc labels không match | Query riêng hai vế, kiểm tra `by(...)` |
| Ratio là `NaN` | Mẫu số bằng 0, tử cũng 0 | Kiểm tra tổng requests/s và raw metrics |
| Ratio là `+Inf` | Mẫu số bằng 0, tử dương | Kiểm tra source coverage và phép tính |
| Ratio bằng 0 dù source đã DOWN | Fallback 0 hoặc dữ liệu cửa sổ không đủ | Kiểm tra `up`, staleness, baseline và freshness |
| Ratio không thay đổi sau rollout | Recording rule cadence/window, caching, long W | Xem evaluation interval và time range |
| Sau đổi Counter query bị spike | `rate(sum(counter))` che reset | Đổi thành `sum(rate(counter))` |
| Service bị gộp cả prod và staging | `by(service)` bỏ nhãn environment | Giữ `by(service,environment)` hoặc lọc env |
| Vừa bật histogram, mean/p95 khác dự kiến | Average of averages hoặc average of p95 | Sum `_sum`/`_count` và cộng buckets trước quantile |
| Capacity ratio tốt nhưng pool pending tăng | Một pool nhỏ bão hòa | Xem `instance,pool` và `pending` |
| Query trả ít series hơn kỳ vọng | Scrape/target drop, sample type mismatch hoặc relabel | Targets, raw series, API warnings |
| SLI giảm khi một zone tăng traffic | Traffic mix thay đổi (Simpson's paradox) | Phân nhóm zone/route và xem request weights |
| Grafana hiển thị 188% thay vì 1,88% | Nhân 100 hai lần hoặc sai unit format | Kiểm tra raw PromQL fraction và panel percent unit |

### 16.1. Quy trình tám bước

1. **Ghi rõ câu hỏi:** ratio của request bất kỳ, instance bất kỳ hay dung lượng tổng?
2. **Xác định quần thể:** numerator có thực sự là một phần của denominator, cùng time range, labels và source không?
3. **Kiểm tra raw metrics:** Counters/Gauges, target `up`, nhãn service/env/status và instrumentation.
4. **Tách tử và mẫu:** query `sum(rate(errors))`, `sum(rate(all))` độc lập, xem giá trị/labels.
5. **Đặt đúng thứ tự:** `rate` Counter từng series → `sum by(...)` hai vế → chia.
6. **Kiểm tra zero/missing:** denominator 0, absent numerator, vector matching, stale samples, fallback.
7. **Kiểm tra phân bố:** per-instance/zone/route ratio và request volume, potential Simpson's paradox.
8. **Kiểm tra presentation/alerts:** Grafana percent unit, recording rules, traffic guard, data completeness và SLO scope.

Nguyên tắc điều tra: **đừng sửa bằng `avg` hoặc `or vector(0)` trước khi biết tử số/mẫu số là gì**.

## 17. Bài tập và câu hỏi tự kiểm tra

1. Hai instances có 9 lỗi/10 requests và 10 lỗi/1.000 requests. Tính ratio toàn service và trung bình hai ratios riêng; giải thích vì sao khác nhau.
2. Chứng minh `sum(n_i)/sum(d_i) = sum(w_i*r_i)` với `w_i=d_i/sum(d_i)`.
3. Khi nào `avg(r_i)` thực sự là câu trả lời phù hợp và không phải lỗi?
4. Vì sao `rate(sum(counter))` có thể sai khi một replica restart?
5. Viết query HTTP 5xx ratio theo `service, environment` với `rate()` và `sum by(...)`.
6. Điều gì xảy ra nếu tử số `sum by(service,instance)` nhưng mẫu số `sum by(service)`?
7. Khi nào `without(instance,status)` khác `by(service)`?
8. Nếu HTTP status 500 Counter chưa từng được tạo, error ratio query có thể trả rỗng như thế nào?
9. Cách dùng `or on(service) (0 * denominator)` giúp được gì và không giúp được gì?
10. Phân biệt mẫu số bằng 0 và mẫu số không có series; kết quả phép chia khác nhau thế nào?
11. Vì sao không nên dùng `clamp_min` thay thế một điều kiện traffic có nghĩa?
12. Một pool có 9/10 active, pool còn lại 10/100 active. Tính capacity-weighted occupancy và average occupancy. Alert nào cần xem pool nhỏ bão hòa?
13. Có nên dùng `rate(hikaricp_connections_active[5m])` để tính utilization không? Vì sao?
14. Tính HTTP latency mean toàn service từ classic histogram `_sum`/`_count` với nhiều replicas.
15. Vì sao trung bình p95 của hai instances không phải p95 toàn service? Viết đúng công thức classic histogram.
16. Với native histogram, hàm nào đưa count, sum và avg của phân bố về float?
17. Một giờ có hai phút: 5 lỗi/10 requests và 10 lỗi/1.000 requests. Tính tỷ lệ lỗi hai phút, đối chiếu với avg tỷ lệ từng phút.
18. Vì sao một tỷ lệ lỗi toàn service vẫn có thể che sự cố nghiêm trọng của một zone ít traffic?
19. Đổi từ query trong lab A sang lab B, kết quả khác nhau như thế nào? Câu hỏi nào tương ứng với mỗi query?
20. Đặt một recording rule cho requests/s và errors/s, rồi ratio; giải thích vì sao giữ numerator/denominator hữu ích.
21. Nếu raw `up=1` nhưng một service biến mất khỏi `sum by(service)`, bạn cần kiểm tra gì ngoài scrape?
22. Tính số series lý thuyết cho 40 instances × 30 routes × 5 status classes và số samples/phút ở scrape 15 giây.

**Đáp án định hướng:**

- (1) `19/1.010≈1,881%`, trung bình đơn giản `45,5%`. (2) Thay `n_i=d_i*r_i` và rút gọn. (3) Khi unit of analysis là instance ngang nhau hoặc mẫu số bằng nhau.
- (4) Aggregation thô che Counter reset của từng replica. (5) Lấy rate riêng, sum cùng `by(service,environment)`, chia. (6) Vector matching thường không khớp nên trả rỗng. (7) Khi có thêm labels ngoài các chiều bị bỏ.
- (8) Tử số absent làm ratio rỗng. (9) Tạo numerator 0 cho denominator hiện diện, không chứng minh scrape khỏe. (10) 0/0 → NaN, mẫu số vắng → vector rỗng. (11) Tránh infinity chứ không bảo đảm ratio hợp lệ với traffic thấp.
- (12) `19/110≈17,273%` và `(90%+10%)/2=50%`, cần theo dõi riêng pool pending. (13) Không, active là Gauge. (14) `sum(rate(_sum)) / sum(rate(_count))`. (15) Quantile không cộng tuyến tính; aggregate bucket rates cùng `le` trước `histogram_quantile`.
- (16) `histogram_count`, `histogram_sum`, `histogram_avg`. (17) `15/1.010≈1,485%`, còn average ratios `25,5%`. (18) Traffic weight của zone nhỏ thấp; cần panel per-zone. (19) A≈1,881%, B≈45,5%; A là request-weighted, B là instance-weighted.
- (20) Cho phép recompute/group by/monitor completeness. (21) Nhãn, group-by, missing series, vector matching và API warning khi sample types trộn. (22) `6.000 series` và khoảng `24.000 samples/phút` khi mọi tổ hợp xuất đều.

## 18. Checklist trước khi đưa tỷ lệ vào production

- [ ] Đã định nghĩa rõ **đơn vị quan sát** và câu hỏi tỷ lệ trả lời: per request/event, per instance, per user, hay capacity.
- [ ] Tử số là phần hợp lệ của mẫu số, cùng source, thời gian, units và tập labels.
- [ ] Không đếm trùng cùng event từ nhiều instrumentation sources.
- [ ] Với Counter, luôn **`rate()/increase()` trước `sum()`** để xử lý resets.
- [ ] Dùng cùng bộ labels `by(...)` ở cả tử và mẫu trước khi chia.
- [ ] Không avg tỷ lệ của các instances/routes/zones khi mục tiêu là ratio trên **tất cả requests**.
- [ ] Có ngữ nghĩa rõ cho error Counter chưa tạo, denominator 0, vector rỗng và NaN.
- [ ] Không lấp dữ liệu thiếu bằng 0 nếu chưa kiểm tra `up`, freshness và expected targets.
- [ ] Alert ratio có traffic guard và kiểm tra completeness riêng, không coi empty vector là khỏe.
- [ ] Mean từ histogram là `sum(duration_sum)/sum(count)` theo rates; p95 phải hợp nhất buckets/histograms trước.
- [ ] Với Gauge capacity, tỷ lệ sum(active)/sum(max) không thay thế cảnh báo pool/instance bị bão hòa.
- [ ] Recording rules có numerator, denominator và ratio đủ labels cần thiết, không chỉ lưu ratio.
- [ ] Grafana dùng đúng percent unit cho ratio 0–1; có panels numerator/denominator và per-instance rates.
- [ ] Đã đánh giá ảnh hưởng traffic mix và nguy cơ che vùng ít traffic.
- [ ] Không dùng nhãn chứa PII/secret, dynamic user/request ID; kiểm soát cardinality và quyền truy vấn.
- [ ] Đã đối chiếu raw counters, PromQL results và metric/schema compatibility khi rollout.

## 19. Tài liệu tham khảo và kết luận

Tài liệu Prometheus để đối chiếu cú pháp và ngữ nghĩa theo phiên bản đang chạy:

- [Prometheus operators — aggregation và vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/).
- [Prometheus functions — rate, increase, histogram functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [Prometheus querying basics — selectors và nhãn](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Prometheus histogram and summaries practices](https://prometheus.io/docs/practices/histograms/).
- [Prometheus recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).
- [Prometheus alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).
- [Grafana Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).

**Kết luận:** Khi muốn tỷ lệ trên **tất cả các sự kiện**, hãy lấy **tổng tử số chia tổng mẫu số**. Với Counter trong Prometheus, thứ tự là **`rate/increase → sum cùng labels → chia`**; với Gauge capacity, cộng các đại lượng cùng đơn vị trước khi chia. Trung bình các tỷ lệ riêng chỉ đúng nếu bạn cố ý coi **mỗi nhóm có trọng số bằng nhau**. Luôn xác định quần thể quan sát, kiểm tra denominator và nhãn, hiển thị traffic tuyệt đối cùng ratio, đồng thời giữ giám sát từng instance để một tỷ lệ tổng trông đẹp không che đi nút lỗi nghiêm trọng.
