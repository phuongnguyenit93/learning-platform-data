# Tính tỷ lệ yêu cầu nằm trong ngưỡng phục vụ từ histogram

Một SLO latency thường được diễn đạt dưới dạng: **“Ít nhất 95% yêu cầu hoàn tất trong không quá 300 mili-giây”**. Khi ứng dụng đo duration bằng Histogram của Prometheus, nhiệm vụ của truy vấn không chỉ là tìm p95, mà phải **đếm tỷ lệ các observations thuộc khoảng thời gian được chấp nhận** so với toàn bộ observations trong cùng phạm vi và cửa sổ.

Với **classic histogram** có ranh giới bucket đúng tại **0,3 giây**, cách tính thường là:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
~~~

Biểu thức ngắn nhưng có nhiều điều kiện ngầm: bucket phải thật sự tồn tại, tử số và mẫu số phải đo cùng request population, Counter có thể reset, các nhãn phải được tổng hợp nhất quán, mẫu số phải hợp lệ và kết quả phải được diễn giải là **tỷ lệ từ dữ liệu quan sát**, không phải từ mọi yêu cầu từng đi qua hệ thống.

Bài học thuộc chương **Truy vấn phân phối** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nội dung kết nối hệ thống scrape, metric design, TSDB, PromQL, recording/alerting rules và Grafana. Trọng tâm là **tính tỷ lệ yêu cầu nằm trong ngưỡng phục vụ từ Histogram**, kèm cách dùng **native histogram**, những sai lầm thường gặp và bài thực hành kiểm chứng.

**Mục tiêu học tập:**

1. Hiểu ý nghĩa cumulative buckets, nhãn **le**, **_count** và bucket **+Inf** trong classic histogram.
2. Viết đúng công thức **good requests / total requests** bằng **rate** hoặc **increase**, theo service/route/cluster.
3. Phân biệt tỷ lệ trong ngưỡng với **p95**, Apdex và error ratio; tránh trung bình tỷ lệ theo instance khi traffic không đều.
4. Tính tỷ lệ với **histogram_fraction()** cho native histogram và hiểu việc nội suy làm kết quả mang tính ước lượng.
5. Phát hiện lỗi khi thiếu bucket, rollout đổi ranh giới, mẫu số rỗng, mất scrape, reset Counter hoặc HA double-count.
6. Tạo dashboard, recording/alerting rules và kiểm tra một bài toán SLO có đáp án.

## 1. Định nghĩa “yêu cầu nằm trong ngưỡng phục vụ”

### 1.1. Từ phát biểu SLO đến đại lượng có thể truy vấn

Giả sử đội checkout đặt mục tiêu:

> Trong một khoảng đánh giá, ít nhất **95%** HTTP requests được xử lý không quá **300 ms**.

Đặt:

- **T = 0,3 giây**: ngưỡng thời gian được chấp nhận.
- **G**: số requests có duration **≤ T** trong tập request đang xét.
- **N**: tổng số requests có một observation duration tương ứng trong **cùng tập** và **cùng khoảng thời gian**.
- **S = G/N**: tỷ lệ yêu cầu đáp ứng latency threshold, với điều kiện N > 0.

\[
S=\frac{\text{số yêu cầu có duration }\leq 0{,}3\text{ giây}}
{\text{tổng số yêu cầu có duration được quan sát}}.
\]

Nếu **G = 9.600** và **N = 10.000**, tỷ lệ thành công latency là:

\[
S=9600/10000=0{,}96=96\%.
\]

Khi SLO là **95%**, tập đó đạt mục tiêu về **tỷ lệ yêu cầu trong ngưỡng**. Nhưng điều này **không chứng minh tất cả requests đều đúng nghiệp vụ**: một HTTP 500 trả trong 20 ms vẫn có duration ngắn. Nếu SLO chỉ bao gồm requests trả thành công, cần lọc tập observations phù hợp hoặc instrument riêng. Phải xác định **population** trước khi viết PromQL.

### 1.2. Các câu hỏi cần thống nhất với sản phẩm

| Câu hỏi | Lựa chọn cần xác định | Tác động tới kết quả |
|---|---|---|
| Duration đo từ đâu đến đâu? | Ingress → response, handler nội bộ, end-to-end? | Chỉ số có/không gồm queue, network, retry |
| Ngưỡng phục vụ là gì? | 300 ms, 500 ms, 1 giây? | Quyết định ranh giới bucket |
| Request nào được tính? | Tất cả, chỉ GET, chỉ request hợp lệ, chỉ successful? | Quyết định selector/filter |
| Phạm vi dịch vụ? | production, service, route, region, tenant? | Quyết định labels phải giữ |
| Cửa sổ tính? | 5 phút, 1 giờ, 30 ngày? | Độ nhạy, nhiễu và loại báo cáo |
| Khi không có request? | No data, not applicable, hay 0%? | Tránh phép chia 0/0 và cảnh báo sai |
| Khi không scrape được? | Cảnh báo telemetry riêng | Không nhầm thiếu dữ liệu là đạt SLO |

Đừng chọn một công thức rồi mới quyết định ngữ nghĩa của request population. Một tỷ lệ tính toán chính xác trên dữ liệu không đúng phạm vi vẫn là chỉ số sai về mặt vận hành.

### 1.3. “Trong 300 ms” và “p95 latency dưới 300 ms” khác nhau

Hai câu thường gần nhau nhưng không giống về dạng phép tính:

- **Tỷ lệ ≤ 300 ms**: hỏi **bao nhiêu phần trăm** observations nằm ở phía dưới một mốc latency cố định.
- **p95**: hỏi **mốc latency nào** mà khoảng 95% observations nằm không quá mốc đó.

Histogram còn là phép biểu diễn theo bucket nên p95 có thể được **nội suy**. Với classic histogram có bucket đúng **0,3**, tỷ lệ **≤ 0,3** có thể tính trực tiếp từ số đếm trong bucket đó, tránh ước lượng vị trí p95 bên trong bucket.

Một SLO dùng mốc cố định nên ưu tiên query **fraction đạt ngưỡng**, không thay bằng một p95 để suy ngược phần trăm nếu cần tỷ lệ chính xác tại bucket boundary.

## 2. Classic histogram: bucket le là số đếm tích lũy

### 2.1. Một classic histogram xuất các metric series nào?

Giả sử ứng dụng instrument metric family:

~~~text
# HELP http_request_duration_seconds HTTP request duration in seconds
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{service="checkout",route="/cart",le="0.1"}  40
http_request_duration_seconds_bucket{service="checkout",route="/cart",le="0.3"}  90
http_request_duration_seconds_bucket{service="checkout",route="/cart",le="0.5"}  95
http_request_duration_seconds_bucket{service="checkout",route="/cart",le="1"}    99
http_request_duration_seconds_bucket{service="checkout",route="/cart",le="+Inf"} 100
http_request_duration_seconds_sum{service="checkout",route="/cart"}             21.4
http_request_duration_seconds_count{service="checkout",route="/cart"}          100
~~~

Đây là một snapshot **giả định**. Những series **_bucket** và **_count** là Counter (đối với classic histogram thông thường), **_sum** là tổng duration các observations, đơn vị giây, phù hợp tính mean latency khi durations không âm.

Mỗi giá trị **le** là **ranh giới trên có tính bao gồm** (less than or equal). Các bucket là **cumulative**:

| le | Ý nghĩa | Số observations đến ranh giới |
|---|---|---:|
| 0.1 | Duration ≤ 100 ms | 40 |
| 0.3 | Duration ≤ 300 ms | 90 |
| 0.5 | Duration ≤ 500 ms | 95 |
| 1 | Duration ≤ 1 giây | 99 |
| +Inf | Mọi duration được ghi nhận | 100 |

**Không cộng toàn bộ bucket counts với nhau** để tìm tổng requests: một observation 80 ms nằm trong các bucket 0.1, 0.3, 0.5, 1 và +Inf. Cộng năm giá trị sẽ đếm cùng request nhiều lần.

### 2.2. Bucket +Inf và _count

Trong classic histogram hợp lệ, bucket **le="+Inf"** chứa tổng observations và về mặt ý nghĩa bằng metric **_count** của cùng bộ nhãn không kể **le**:

~~~text
http_request_duration_seconds_bucket{le="+Inf",...} = 100
http_request_duration_seconds_count{...}             = 100
~~~

Khi muốn tổng số requests, bạn có thể dùng:

~~~promql
http_request_duration_seconds_count
~~~

hoặc chọn bucket:

~~~promql
http_request_duration_seconds_bucket{le="+Inf"}
~~~

Nhưng chúng **khác bộ nhãn**: series _bucket còn nhãn **le**. Khi thực hiện phép chia với tử số le="0.3", cần tổng hợp hoặc xử lý vector matching đúng. Biểu thức dùng **sum by(service)** ở cả tử/mẫu là cách ít lỗi hơn.

### 2.3. Histogram không phải Summary quantile

Một Summary có thể xuất:

~~~text
request_duration_seconds{quantile="0.95"} 0.27
request_duration_seconds_sum 500
request_duration_seconds_count 2000
~~~

Series quantile được tính ở phía client, không chứa cumulative buckets để truy vấn **số requests ≤ 300 ms** trên toàn hệ thống. Nếu chỉ có Summary p95, bạn không thể khôi phục chính xác tỷ lệ tại 300 ms, vì phân vị không chứa toàn bộ phân phối.

Nếu cần SLO cố định theo tỷ lệ trong ngưỡng, hãy instrument Histogram hoặc một Counter chuyên biệt đếm số requests đạt điều kiện, với định nghĩa thống nhất.

## 3. Dữ liệu mẫu: tính tay tỷ lệ trước khi viết PromQL

Giả sử trong một cửa sổ **5 phút** hệ thống ghi các **mức tăng Counter đã được xử lý reset và ngoại suy hợp lệ**, được lý tưởng hóa như tổng số observations tăng thực. Chúng **không phải các giá trị Counter snapshot**; ta dùng chúng để đối chiếu phép tính của truy vấn.

| Nhóm | service | instance | route | ≤0,1 s | ≤0,3 s | ≤0,5 s | ≤1 s | Tổng (+Inf/_count) |
|---|---|---|---|---:|---:|---:|---:|---:|
| A | checkout | checkout-a | /cart | 40 | **90** | 95 | 99 | **100** |
| B | checkout | checkout-b | /cart | 5 | **12** | 16 | 19 | **20** |
| C | payments | payments-a | /pay | 30 | **48** | 49 | 50 | **50** |

Mỗi hàng thuộc **environment="production"**. Các ranh giới bucket được chọn giống nhau giữa các instance.

### 3.1. Tỷ lệ từng instance

~~~text
Checkout A: 90 / 100 = 0,90 = 90%
Checkout B: 12 /  20 = 0,60 = 60%
Payments C: 48 / 50 = 0,96 = 96%
~~~

Trong một SLO **95% requests ≤300ms**, checkout A và B chưa đạt, payments C đạt trên cửa sổ mô phỏng.

### 3.2. Tỷ lệ toàn service checkout: dùng tổng số đếm

~~~text
Checkout good requests: 90 + 12 = 102
Checkout total requests: 100 + 20 = 120
Checkout tỷ lệ:         102/120 = 0,85 = 85%
~~~

**Sai lầm thường gặp:** lấy trung bình hai tỷ lệ 90% và 60%:

~~~text
(90% + 60%) / 2 = 75%
~~~

Con số 75% là **trung bình tỷ lệ của hai instances**, mỗi instance trọng số như nhau, **không phải tỷ lệ của mọi requests**. Instance A xử lý 100 requests, B xử lý 20 nên phải dùng trọng số theo số observations. Tỷ lệ hệ thống đúng là **85%**.

### 3.3. Tỷ lệ toàn bộ hai services

Nếu ghép checkout và payments thành cùng một phạm vi giám sát:

~~~text
Good requests: 90 + 12 + 48 = 150
Total requests: 100 + 20 + 50 = 170
Tỷ lệ: 150/170 = 0,8823529... ≈ 88,24%
~~~

Con số **88,24%** trả lời câu hỏi khác với tỷ lệ checkout 85% và payments 96%. Không nên đặt một dashboard “Checkout latency SLO” nhưng quên lọc service để lấy cả payments.

### 3.4. Cùng một ngưỡng trên mọi nhóm

Để kết quả **sum(bucket ≤ 0,3)** / **sum(count)** có ý nghĩa, mọi nhóm trong tử số và mẫu số phải có cùng **định nghĩa duration**, cùng đơn vị **seconds**, cùng ngưỡng và cùng tập requests.

Nếu A có bucket 0.3 còn B chỉ có 0.25 và 0.5, query **le="0.3"** chỉ lấy A trong tử số nhưng vẫn lấy B trong mẫu số nếu không kiểm tra. Kết quả khi đó **bị đánh tụt giả** và có thể không có cảnh báo từ PromQL rằng bucket thiếu, dù phép chia vẫn trả số.

Đây là một trong những rủi ro lớn nhất khi thiết kế SLO trên classic histogram trong đợt rollout đổi bucket boundaries.

## 4. Công thức PromQL cơ bản cho classic histogram

### 4.1. Chọn đúng bucket SLO

~~~promql
http_request_duration_seconds_bucket{
  service="checkout",
  environment="production",
  le="0.3"
}
~~~

Selector chọn các Counter series đo số observations có duration **≤0,3 giây** trên mỗi bộ nhãn còn lại. Giá trị Counter thô là **tổng từ khi tiến trình khởi chạy hoặc reset**, không phải số good requests trong 5 phút.

### 4.2. rate để chuyển Counter thành tốc độ/giây

~~~promql
rate(
  http_request_duration_seconds_bucket{
    service="checkout",
    environment="production",
    le="0.3"
  }[5m]
)
~~~

Hàm **rate()** ước lượng tốc độ tăng trung bình trên giây từ các samples Counter trong 5 phút, có điều chỉnh reset và ngoại suy khi scrape không khớp hoàn toàn biên cửa sổ.

Nếu nhóm A tăng 90 events và nhóm B tăng 12 events trong 300 giây theo ví dụ lý tưởng:

~~~text
Good rate A = 90/300 = 0,300 requests/giây
Good rate B = 12/300 = 0,040 requests/giây
Tổng good rate = 0,340 requests/giây
~~~

Giá trị thực từ Prometheus có thể khác phép chia tay do thời điểm scrape, missed samples, extrapolation và reset; con số chỉ minh họa ý nghĩa của rate.

### 4.3. Tốc độ tổng requests cùng tập

~~~promql
rate(
  http_request_duration_seconds_count{
    service="checkout",
    environment="production"
  }[5m]
)
~~~

A tăng 100 và B tăng 20:

~~~text
Total rate A = 100/300 ≈ 0,3333 requests/giây
Total rate B =  20/300 ≈ 0,0667 requests/giây
Tổng total rate = 0,4000 requests/giây
~~~

### 4.4. Chia tổng tốc độ: tỷ lệ trong ngưỡng

~~~promql
sum(
  rate(
    http_request_duration_seconds_bucket{
      service="checkout",
      environment="production",
      le="0.3"
    }[5m]
  )
)
/
sum(
  rate(
    http_request_duration_seconds_count{
      service="checkout",
      environment="production"
    }[5m]
  )
)
~~~

Trên dữ liệu lý tưởng:

~~~text
SLO fraction = 0,34 / 0,40 = 0,85
SLO percent  = 0,85 × 100 = 85%
~~~

**Tỷ lệ là số không đơn vị** trong khoảng 0–1 khi observations và pipeline nhất quán. Nếu muốn hiển thị phần trăm:

~~~promql
100 *
(
  sum(rate(http_request_duration_seconds_bucket{
    service="checkout", environment="production", le="0.3"
  }[5m]))
  /
  sum(rate(http_request_duration_seconds_count{
    service="checkout", environment="production"
  }[5m]))
)
~~~

PromQL không tự biểu diễn 0,85 thành 85% chỉ vì tên metric có chữ latency/SLO. Trong Grafana có thể giữ kết quả **0–1** và đặt unit **Percent (0.0–1.0)**, hoặc nhân 100 và chọn **Percent (0–100)** tương ứng.

### 4.5. Có thể dùng bucket +Inf làm mẫu số

~~~promql
sum(rate(http_request_duration_seconds_bucket{
  service="checkout", environment="production", le="0.3"
}[5m]))
/
sum(rate(http_request_duration_seconds_bucket{
  service="checkout", environment="production", le="+Inf"
}[5m]))
~~~

Đây là cách thay thế _count khi dùng cùng classic histogram. Vì tử số và mẫu số được **sum** thành các vector không còn nhãn **le**, có thể chia trực tiếp.

**Cảnh báo:** nếu bạn bỏ **le** khỏi denominator selector, chẳng hạn chọn mọi bucket bằng **http_request_duration_seconds_bucket[5m]** rồi sum, bạn sẽ **đếm nhiều lần cùng một request**, khiến tỷ lệ bị thấp giả.

### 4.6. Vì sao rate trước sum?

Phải dùng:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
~~~

Không nên cộng raw Counters trước rồi mới tính rate qua subquery:

~~~promql
rate(
  (sum(http_request_duration_seconds_bucket{le="0.3"}))[5m:]
)
~~~

Cách thứ hai làm mất danh tính Counter reset riêng theo mỗi instance. Khi A restart còn B tiếp tục, Counter tổng có thể giảm hoặc bù reset sai, tạo spike/giá trị sai. **rate riêng từng series Counter rồi sum** là trình tự an toàn hơn.

Đặt **cùng cửa sổ [5m]** cho good Counter và total Counter để tử/mẫu phản ánh cùng khoảng quan sát.

## 5. Tính tỷ lệ theo service, route, environment và cluster

Trong hệ thống thực tế, SLO thường có **một kết quả cho mỗi dịch vụ hoặc endpoint**, không chỉ một số tổng cho cả Prometheus. Muốn vậy, tử số và mẫu số phải được tổng hợp về **cùng bộ nhãn đầu ra** rồi ghép từng nhóm để chia.

### 5.1. Tỷ lệ mỗi service

~~~promql
sum by (service) (
  rate(
    http_request_duration_seconds_bucket{
      environment="production",
      le="0.3"
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_request_duration_seconds_count{
      environment="production"
    }[5m]
  )
)
~~~

Kết quả dự kiến trên bảng mô phỏng:

| service | Good requests | Total requests | Tỷ lệ ≤300ms |
|---|---:|---:|---:|
| checkout | 102 | 120 | **0,85 = 85%** |
| payments | 48 | 50 | **0,96 = 96%** |

Biểu thức **sum by(service)** bỏ nhãn instance, route, le và những nhãn khác khỏi vector kết quả. Vì cả tử số và mẫu số chỉ giữ cùng nhãn **service**, phép chia vector-vector mặc định có thể ghép mỗi service với chính nó.

**Điều kiện:** giữa các service, tên nhãn **service** phải có cùng ý nghĩa, các requests phải được đếm không trùng, và **environment="production"** phải tồn tại trên cả _bucket lẫn _count. Nếu backend tập trung chứa nhiều clusters với service trùng tên, cần giữ cả nhãn **cluster** thay vì cộng lẫn.

### 5.2. Định nghĩa khóa phép chia tường minh với on

~~~promql
sum by (service, environment) (
  rate(http_request_duration_seconds_bucket{
    environment="production", le="0.3"
  }[5m])
)
/
on(service, environment)
sum by (service, environment) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
~~~

**on(service, environment)** yêu cầu chỉ những labels này tham gia ghép giữa hai vector đã tổng hợp. Nó **không tự biến một series thiếu environment thành production**: selector trước đó phải chọn đúng dữ liệu. Cũng không dùng on(service) để ghép lẫn các clusters có tên service giống nhau.

Nếu cùng backend chứa nhiều clusters và metadata cluster thực sự có trên cả hai sides:

~~~promql
sum by (cluster, environment, service) (
  rate(http_request_duration_seconds_bucket{
    environment="production", le="0.3"
  }[5m])
)
/
on(cluster, environment, service)
sum by (cluster, environment, service) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
~~~

Không chỉ định **cluster** nếu label không tồn tại và không có contract phân biệt cụm. Cần instrument/relabel nguồn dữ liệu đúng trước khi viết query đa cụm.

### 5.3. Theo route để phát hiện endpoint chậm

~~~promql
sum by (service, route) (
  rate(
    http_request_duration_seconds_bucket{
      environment="production",
      le="0.3"
    }[5m]
  )
)
/
on(service, route)
sum by (service, route) (
  rate(
    http_request_duration_seconds_count{
      environment="production"
    }[5m]
  )
)
~~~

Khi route có nhãn dạng template như **/orders/{id}** hoặc **/cart**, kết quả giúp trả lời “endpoint nào có ít nhất 95% requests dưới 300 ms?”. Không lưu **URL thô với order ID, user ID hoặc token** làm route label: cardinality TSDB sẽ tăng theo mỗi giá trị mới.

Nếu service vừa có các route ghi duration, vừa có những requests **không được quan sát duration**, tỷ lệ tính được chỉ đại diện cho **tập requests có observation**. Không thể suy ra latency SLO của mọi requests nếu instrumentation bỏ sót các đường lỗi hoặc timeout.

### 5.4. Theo method và status: bộ lọc hai phía phải nhất quán

Có thể muốn tính **latency threshold của những requests trả 2xx**:

~~~promql
sum by (service, method) (
  rate(http_request_duration_seconds_bucket{
    environment="production",
    status_class="2xx",
    le="0.3"
  }[5m])
)
/
on(service, method)
sum by (service, method) (
  rate(http_request_duration_seconds_count{
    environment="production",
    status_class="2xx"
  }[5m])
)
~~~

**Cả hai phía đều phải lọc status_class="2xx"**. Nếu tử số chỉ đếm 2xx hoàn thành nhanh nhưng mẫu số đếm **tất cả status classes**, kết quả là “tỷ lệ toàn bộ requests vừa 2xx vừa nhanh”, **không phải** “tỷ lệ các requests 2xx hoàn thành nhanh”. Hai chỉ số đều có thể hữu ích nhưng trả lời hai câu hỏi khác nhau.

Nếu hệ thống đặt SLO end-to-end và coi **HTTP 5xx** là requests không tốt dù hoàn thành nhanh, có thể xác định tập good là **successful AND fast**, mẫu số all requests. Tuy nhiên cần rõ ràng status_class có được gắn nhất quán lên histogram hay không; nếu không, cần instrumentation bổ sung, không dùng regex tưởng tượng để suy ra chất lượng nghiệp vụ.

### 5.5. Không lấy trung bình các tỷ lệ per-instance

Câu dễ bị nhầm là:

~~~promql
avg by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
  /
  ignoring(le)
  rate(http_request_duration_seconds_count[5m])
)
~~~

Nếu đầu vào có từng bucket series tương ứng từng instance và việc matching hợp lệ, biểu thức này tính **trung bình các tỷ lệ giữa các series** với trọng số như nhau. Nó không bằng **tỷ lệ của mọi requests** nếu instance A xử lý 100 request còn B chỉ xử lý 20.

Trên số liệu bảng:

~~~text
Trung bình hai ratios checkout: (90% + 60%)/2 = 75%
Tổng good / tổng total:      (90 + 12)/(100 + 20) = 85%
~~~

**Luôn tổng hợp tổng số observations đạt ngưỡng và tổng observations trước khi chia**, nếu mục tiêu là tỷ lệ theo requests toàn service.

### 5.6. Tác động của HA và federation

Khi hai Prometheus replicas cùng scrape một target, backend tập trung có thể có hai bản Histogram giống nhau với nhãn replica khác nhau:

- Nếu **chưa HA dedup**, sum trên cả hai bản có thể nhân đôi cả tử và mẫu. Nếu các bản **hoàn toàn trùng và cùng thời gian**, tỷ lệ có thể tình cờ không đổi nhưng **thống kê total requests, recording rules và ý nghĩa số lượng sai**.
- Nếu chỉ một phía bị mất dữ liệu, scrape intervals khác nhau hoặc một replica chậm, tỷ lệ **không đảm bảo** bất biến.
- Nếu hai vùng mạng đo những requests khác nhau, cần quyết định có tổng hợp chúng hay giữ nhãn region.

**sum without(replica)** không tự chọn một bản HA; nó chỉ cộng các samples sau khi bỏ nhãn replica khỏi khóa nhóm. HA dedup là trách nhiệm của hệ thống truy vấn/remote backend được cấu hình phù hợp.

## 6. rate, increase và cửa sổ truy vấn

### 6.1. Rate và increase cho cùng một tỷ lệ

Có thể viết:

~~~promql
sum(increase(http_request_duration_seconds_bucket{
  service="checkout", environment="production", le="0.3"
}[5m]))
/
sum(increase(http_request_duration_seconds_count{
  service="checkout", environment="production"
}[5m]))
~~~

Về lý thuyết PromQL, **increase(v[5m])** tương đương **rate(v[5m]) × 300 giây** với cùng window 5 phút và Counter series. Khi lấy tỷ lệ của tử/mẫu có cùng cửa sổ, hệ số thời gian được triệt tiêu. Vì vậy công thức dùng increase thường cho kết quả tương đương công thức dùng rate khi nguồn ổn định và dữ liệu hợp lệ.

Tuy nhiên recording rules nên ưu tiên **rate** vì biểu thị tốc độ chuẩn theo giây và dễ tái sử dụng. Increase có thể trả số thập phân do extrapolation, dù số observations tăng thật là số nguyên.

### 6.2. Cửa sổ quá ngắn

~~~promql
rate(http_request_duration_seconds_bucket{le="0.3"}[15s])
~~~

Nếu Prometheus scrape mỗi 15 giây, một cửa sổ 15 giây thường không chứa đủ **hai sample** để rate của float Counter trả kết quả. Biểu đồ tỷ lệ có thể rỗng, không phải 0%.

Một cửa sổ thường dùng là:

~~~promql
rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
~~~

5 phút với scrape interval 15 giây có khoảng 20 cơ hội scrape, cho phép chịu một số jitter/missed scrapes, nhưng vẫn phụ thuộc lưu lượng và SLO.

Không có một cửa sổ tốt nhất cho mọi hệ thống: 5 phút phản ứng nhanh hơn 1 giờ nhưng nhiễu hơn; cửa sổ dài mượt hơn và có thể che những spike latency ngắn.

### 6.3. Cửa sổ và thời điểm query phải giống nhau

Tử số:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
~~~

Mẫu số:

~~~promql
sum(rate(http_request_duration_seconds_count[1h]))
~~~

không tạo ra một tỷ lệ SLO chuẩn vì đang so observations trong **hai khoảng thời gian khác nhau**. Phải dùng cùng cửa sổ và cùng query evaluation time. Với range query API/Grafana, mỗi timestamp đánh giá sẽ lặp công thức trên một cửa sổ trượt tương ứng.

### 6.4. Counter reset khi Pod hoặc exporter restart

Histogram classic có nhiều Counter series khác nhau: một cho mỗi bucket le và một cho count. Khi tiến trình khởi động lại, các Counter có thể giảm về số nhỏ và tăng lại. **rate()** điều chỉnh reset của từng series theo samples quan sát được.

Đúng:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
~~~

Không nên dùng:

~~~promql
rate((sum(http_request_duration_seconds_bucket{le="0.3"}))[5m:])
~~~

vì cộng raw Counters từ nhiều instances trước có thể che reset của một instance và làm tốc độ giả.

Reset detection không phục hồi được observations hoàn toàn không có sample giữa hai scrapes. Nếu rollout/restart khiến missing series hoặc lịch scrape khác nhau giữa các buckets, ratio có thể dao động, cần kiểm tra **up**, **resets()**, scrape duration và samples thực.

### 6.5. Cửa sổ SLO ngắn và SLO dài là hai câu hỏi khác nhau

Ví dụ:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
~~~

là tỷ lệ **ước tính của 5 phút gần đây**.

~~~promql
sum(increase(http_request_duration_seconds_bucket{le="0.3"}[30d]))
/
sum(increase(http_request_duration_seconds_count[30d]))
~~~

là tỷ lệ **ước tính trên 30 ngày** nếu Prometheus/backend có dữ liệu liên tục 30 ngày và hỗ trợ hiệu năng query phù hợp.

Không mặc định 30 ngày dữ liệu được giữ trong local TSDB; retention và remote storage có thể khác nhau. Cũng không lấy trung bình các tỷ lệ của 30 ngày bằng cách cộng **avg_over_time** trên điểm ratio 5 phút rồi gọi đó là tỷ lệ requests 30 ngày nếu traffic giữa các cửa sổ biến động: phải tính **sum good / sum total** theo số observations.

## 7. Native histogram và histogram_fraction()

### 7.1. Native histogram không cần float series _bucket

Với native histogram, sample histogram có thể lưu thông tin buckets và tổng observations dưới tên metric ví dụ:

~~~promql
http_request_duration_seconds{service="checkout",environment="production"}
~~~

Đây là **histogram sample**, không phải các float series **_bucket** tách rời. Vì thế câu query classic:

~~~promql
http_request_duration_seconds_bucket{le="0.3"}
~~~

không thể dùng mặc định nếu chỉ có native histogram.

Prometheus hiện hành cung cấp **histogram_fraction(lower, upper, histogram)** để tính tỷ lệ observations nằm giữa hai ngưỡng trong histogram, thường là **ước lượng** khi các ngưỡng không trùng bucket boundaries.

### 7.2. Cú pháp đơn giản cho mỗi series

~~~promql
histogram_fraction(
  0,
  0.3,
  rate(http_request_duration_seconds{
    service="checkout",
    environment="production"
  }[5m])
)
~~~

- **0**: cận dưới ở 0 giây.
- **0.3**: cận trên 300 ms.
- **rate(histogram[5m])**: tạo histogram của tốc độ quan sát trong cửa sổ, xử lý Counter histogram reset khi dữ liệu phù hợp.
- **histogram_fraction**: trả tỷ lệ quan sát trong dải đã cho trên từng histogram sample.

Latency HTTP không âm, nên **0..0,3 giây** là phạm vi thông thường. Nếu muốn tính mọi observations **≤0,3** bất kể dấu (dù latency bình thường không thể âm), có thể dùng cận dưới **-Inf**:

~~~promql
histogram_fraction(
  -Inf,
  0.3,
  rate(http_request_duration_seconds[5m])
)
~~~

**-Inf và +Inf** là những giá trị ranh giới hợp lệ trong biểu thức PromQL tương ứng.

### 7.3. Tính tỷ lệ của cả service: sum histogram rồi mới lấy fraction

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds{
      environment="production"
    }[5m])
  )
)
~~~

Prometheus tổng hợp các native histograms theo service (reconcile bucket layouts khi tương thích), rồi lấy tỷ lệ trên **phân phối tổng hợp**.

**Không nên thay bằng:**

~~~promql
avg by (service) (
  histogram_fraction(
    0, 0.3,
    rate(http_request_duration_seconds{environment="production"}[5m])
  )
)
~~~

Biểu thức thứ hai là trung bình **fractions mỗi series** với trọng số bằng nhau, không phải fraction có trọng số theo request counts. Trên checkout A/B của ví dụ, cách trung bình series cho 75% nhưng tỷ lệ chung là 85%.

### 7.4. Vì sao native histogram thường phải ước lượng?

Histogram lưu **số observations theo bucket** chứ không lưu mọi giá trị request latency nguyên thủy. Nếu ngưỡng SLO **0,3 giây** không nằm đúng ranh giới bucket, Prometheus phải **nội suy** số observations trong phần bucket từ ranh giới dưới đến 0,3.

Với native histogram loại **standard exponential schema**, quá trình nội suy trên các buckets dương sử dụng giả định phân phối phù hợp với bucket schema, không đơn giản luôn chia tuyến tính theo thời gian. Với **custom boundaries**, cách nội suy có thể khác và phụ thuộc độ phân giải.

Kết quả là **estimated fraction**; độ chính xác cao hơn khi các bucket đủ hẹp gần SLO threshold. Không nói **histogram_fraction()** trả chính xác tuyệt đối mọi request dưới 300 ms nếu ngưỡng không khớp bucket.

### 7.5. Nếu có bucket boundary đúng ngưỡng

Theo tài liệu Prometheus, với native histogram có bucket boundary chính xác tại 0,3 giây, kết quả fraction có thể chính xác hơn/tại ranh giới đối với observations hợp lệ; khái niệm bao gồm cận phụ thuộc quy định bucket schema. Trong standard exponential histogram với giá trị dương, cận trên của bucket thường bao gồm giá trị chính bằng boundary.

Với **classic histogram**, bucket **le="0.3"** được định nghĩa rõ là **≤0,3 giây**, nên khi cần kết quả chính xác theo ranh giới cố định, query bucket tại đúng mốc thường là lựa chọn minh bạch và ổn định.

### 7.6. histogram_fraction và NaN observations

Với native histogram standard exponential, các **NaN observations** được xem là nằm ngoài mọi dải fraction. Do vậy:

~~~promql
histogram_fraction(-Inf, +Inf, rate(http_request_duration_seconds[5m]))
~~~

không nhất thiết bằng 1 nếu histogram chứa observations NaN. Không dùng công thức “mọi observations chắc chắn =1” làm kiểm tra luôn đúng cho toàn bộ native histograms.

**Với duration HTTP hợp lệ**, nên không ghi nhận NaN; nếu xuất hiện, đây là một vấn đề instrumentation/data quality cần xử lý.

### 7.7. Phiên bản và tương thích

Hành vi/hỗ trợ native histograms và **histogram_fraction** đã phát triển theo phiên bản Prometheus. Tài liệu **latest** hiện mô tả histogram_fraction trên cả classic và native histogram inputs, trong khi các bản cũ có thể hỗ trợ chỉ native histogram hoặc xem tính năng là experimental.

Nếu dùng **Prometheus cũ, Grafana remote datasource hay backend tương thích PromQL**, cần xác minh chức năng thật sự được hỗ trợ. Không copy cú pháp mới rồi cho rằng mọi Prometheus 2.x đều hiểu giống nhau.

Trong sản xuất, nếu dùng classic histogram với bucket SLO chính xác, công thức **rate(bucket le="T") / rate(_count)** vẫn dễ kiểm tra hơn so với yêu cầu engine nội suy classic histogram.

## 8. Classic histogram với ngưỡng không trùng bucket

### 8.1. Không thể lấy bucket gần nhất và gọi là chính xác

Giả sử bucket boundaries chỉ có **0,2 s** và **0,4 s**, còn SLO là **0,3 s**. Trong 100 requests:

~~~text
≤ 0,2 giây: 60 requests
≤ 0,4 giây: 90 requests
Tổng:       100 requests
~~~

Ta biết có **30 requests** trong khoảng **(0,2, 0,4]**, nhưng **không biết** bao nhiêu request trong đó có duration ≤0,3. Số good thực ở ngưỡng 0,3 có thể nằm trong khoảng:

~~~text
60 ≤ Good_300ms ≤ 90
60% ≤ SLO_fraction_300ms ≤ 90%
~~~

Dùng **le="0.2"** sẽ **đếm thiếu** so với ngưỡng 0,3; dùng **le="0.4"** sẽ **đếm thừa**. Không được hiển thị 90% như tỷ lệ đáp ứng 300ms chỉ vì 0,4 là bucket gần nhất.

### 8.2. Nội suy có thể tạo tỷ lệ ước lượng

Nếu lấy giả định các observations phân bố đều trong bucket (0,2,0,4], 0,3 ở chính giữa bucket nên có thể ước tính:

~~~text
Ước tính trong (0,2,0,3] = 30 × 1/2 = 15
Good_300ms ước tính = 60 + 15 = 75
Fraction ước tính = 75%
~~~

Nhưng dữ liệu gốc **không chứng minh tỷ lệ thật bằng 75%**. Nếu tất cả 30 observations đều gần 0,39 giây, fraction thật là 60%; nếu đều gần 0,21 giây, fraction thật là 90%.

Trong Prometheus hiện hành, **histogram_fraction** có thể thực hiện nội suy với dữ liệu classic histogram, khi truyền đầy đủ buckets để dựng histogram:

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

**Lưu ý quan trọng:** với classic histogram cần giữ **le** và **đầy đủ buckets** để nội suy; không chỉ lấy một bucket le="0.2". Kết quả là **ước lượng** và có thể không được hỗ trợ trên Prometheus/remote backend cũ.

### 8.3. Tối ưu thiết kế bucket ngay khi biết SLO

Nếu ngưỡng SLO 300ms ổn định, khi instrument classic histogram nên có bucket boundary:

~~~python
Histogram(
    "http_request_duration_seconds",
    "Duration of completed HTTP requests",
    ["service", "route"],
    buckets=(0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0, 5.0)
)
~~~

Đây là đoạn minh họa Python prometheus_client; tùy client library, API sẽ khác. Thêm bucket chính xác **0.3** cho phép đếm số requests **≤300 ms** mà không nội suy.

Đừng thêm hàng nghìn bucket chỉ để có ranh giới thật mịn ở mọi mốc: classic histogram tạo **một float Counter series trên mỗi bucket mỗi labelset**, tăng cardinality, ingest bandwidth và storage.

### 8.4. Khi rollout thay bucket schema

Nếu replica A dùng buckets **0.1,0.3,0.5,+Inf** nhưng replica B dùng **0.1,0.25,0.5,+Inf**, query:

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
~~~

**đếm B ở mẫu số nhưng không đếm B ở tử số**, vì B không có bucket 0,3. PromQL có thể trả một số hoàn toàn hợp lệ nhưng sai về SLO.

Cách xử lý gồm thống nhất bucket schema trước rollout, dùng canary/so sánh coverage, giám sát số series bucket theo target, hoặc chuyển sang histogram dạng phù hợp để hỗ trợ chuyển đổi layout. Không thay le bằng 0,5 để “giữ đủ instances” vì như vậy đã đổi SLO từ 300ms thành 500ms.

### 8.5. Nếu không thể sửa instrumentation ngay

Đưa ra lựa chọn minh bạch:

1. **Đổi SLO threshold** sang ranh giới bucket thực sự có, nhưng cần quyết định sản phẩm/khách hàng — không tự ý đổi trong query.
2. **Dùng histogram_fraction** trên full histogram và báo cáo đây là ước lượng, kèm sai số/phụ thuộc bucket resolution.
3. **Bổ sung Counter riêng cho requests đạt ngưỡng**, cùng tập labels và population, rồi so với total Counter, nếu instrumentation hỗ trợ.
4. **Thay schema histogram** có bucket đúng ngưỡng, lên kế hoạch rollout/migration và kiểm chứng series trước khi dùng cho SLO production.

Không thể lấy lại phân phối chính xác của từng request từ dữ liệu classic histogram đã được gộp trong những bucket rộng.

## 9. Fraction, p95 và Apdex: ba cách hỏi khác nhau

Histogram có thể hỗ trợ nhiều chỉ số phân phối, nhưng mỗi chỉ số trả lời một câu hỏi riêng. Không thay thế chúng cho nhau chỉ vì cùng xuất phát từ một metric latency.

### 9.1. Tỷ lệ trong ngưỡng cố định

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Kết quả **0,85** nghĩa là **85%** observations của nhóm tương ứng có duration ≤300ms trong cửa sổ được đo. Nếu classic histogram có bucket đúng **le="0.3"**, đây là tỉ số các Counter bucket/count, không phải giá trị quantile được nội suy.

### 9.2. p95 là một giá trị duration, không phải phần trăm

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Kết quả ví dụ **0,42** là latency p95 ước lượng **420ms**, không phải 42% hay 95% requests dưới 300ms. Phải giữ **le** trong phép tổng hợp classic buckets.

**Fraction ≤300ms** trả tỷ lệ ở một mốc latency cố định; **p95** trả mốc latency tại phân vị 95. Dù hai câu hỏi có quan hệ toán học, quantile thường phải nội suy bên trong bucket và có sai số, nên không thay một SLI fraction được đo bằng bucket có đúng ngưỡng bằng biểu thức p95 chỉ để câu PromQL ngắn hơn.

Summary client-side có thể xuất quantile 0.95, nhưng không giữ toàn bộ phân phối để truy vấn lại chính xác tỷ lệ ở mốc 0,3 giây. Nếu cần fraction tại ngưỡng, nên instrument Histogram có schema phù hợp.

### 9.3. Apdex không phải fraction đạt ngưỡng

Apdex chia request thành:

- **Satisfied:** duration ≤T.
- **Tolerating:** T < duration ≤4T.
- **Frustrated:** duration >4T.

Điểm Apdex:

\[
\mathrm{Apdex}=\frac{S+0{,}5\times Tolerating}{Total}.
\]

Do classic buckets là cumulative, **bucket(4T)** đã bao gồm những requests Satisfied. Vì thế:

\[
\mathrm{Apdex}=\frac{bucket(T)+bucket(4T)}{2\times count}.
\]

Với **T=0,3 giây**, cần có buckets **le="0.3"** và **le="1.2"**:

~~~promql
(
  sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
  +
  sum(rate(http_request_duration_seconds_bucket{le="1.2"}[5m]))
)
/
(2 * sum(rate(http_request_duration_seconds_count[5m])))
~~~

Một request 700ms **không nằm trong tỷ lệ ≤300ms** nhưng có thể đóng góp 0,5 vào Apdex; vì vậy Apdex 0,95 không có nghĩa 95% requests ≤300ms. Nếu không có bucket 1,2, không dùng le=1 để giả vờ đó là 4T.

### 9.4. Không cộng bucket counts tùy ý

Mỗi request có thể nằm trong nhiều cumulative buckets. Việc cộng bucket(T) và bucket(4T) ở công thức Apdex có lý do toán học cụ thể, không có nghĩa cộng tất cả buckets sẽ cho tổng requests. Tổng observations được biểu diễn bởi **_count** hoặc bucket **+Inf**, không phải sum mọi ranh giới le.

## 10. Từ tỷ lệ trong ngưỡng đến SLI, SLO và error budget

### 10.1. Xác định SLI một cách có thể kiểm chứng

Ví dụ:

~~~text
SLI latency trong ngưỡng 300ms
= số HTTP requests hợp lệ có duration ≤300ms
  / tổng HTTP requests hợp lệ có duration observation
~~~

Phải xác định ngưỡng **T**, vị trí đo duration, tập requests được tính, nhãn service/environment/route, cửa sổ quan sát và cách xử lý những requests không có observation.

Nếu duration được đo ở ứng dụng, các request bị timeout ở proxy trước khi vào ứng dụng có thể không được histogram ghi nhận. Khi đó SLI đo **tập request quan sát được**, không chứng minh latency của tất cả traffic end-to-end.

### 10.2. SLO mục tiêu và phần ngân sách lỗi

Một SLO 95% requests hoàn thành ≤300ms cho phép **bad fraction=5%** trong cửa sổ SLO tương ứng.

Đặt:

\[
S=\frac{good}{total},\quad B=1-S,\quad Budget=1-0{,}95=0{,}05.
\]

Với checkout S=0,85:

~~~text
Good fraction = 0,85
Bad fraction  = 0,15
Burn rate     = 0,15 / 0,05 = 3
~~~

Diễn giải: phần vi phạm ngưỡng đang tiêu tốn error budget theo tốc độ tương đối khoảng **3 lần** mức cho phép, khi mô hình tỷ lệ request này là phù hợp với SLO được đặt ra.

### 10.3. PromQL tính burn rate latency

~~~promql
(
  1 -
  (
    sum by (service) (
      rate(http_request_duration_seconds_bucket{
        environment="production", le="0.3"
      }[5m])
    )
    /
    sum by (service) (
      rate(http_request_duration_seconds_count{
        environment="production"
      }[5m])
    )
  )
)
/
(1 - 0.95)
~~~

Biểu thức chỉ minh họa cho những services có cùng ngưỡng 300ms và SLO objective 95%. Nếu các services có objectives hoặc request populations khác nhau, không đặt một rule chung rồi gọi tất cả là cùng SLO.

### 10.4. Tỷ lệ toàn kỳ không phải trung bình các tỷ lệ cửa sổ

Giả sử cửa sổ A có 9/10 requests nhanh (90%), cửa sổ B có 990/1000 nhanh (99%):

~~~text
Trung bình hai tỷ lệ: (90%+99%)/2 = 94,5%
Tỷ lệ của mọi request: (9+990)/(10+1000)
                     = 999/1010 ≈ 98,91%
~~~

Nếu muốn đánh giá SLO 30 ngày, phải dùng **good counts / total counts trên 30 ngày**, không trung bình các tỷ lệ 5 phút không cùng lượng traffic:

~~~promql
sum(increase(http_request_duration_seconds_bucket{
  environment="production", le="0.3"
}[30d]))
/
sum(increase(http_request_duration_seconds_count{
  environment="production"
}[30d]))
~~~

Yêu cầu retention/backend có đủ 30 ngày data. Không coi một query 30 ngày là chính xác khi dữ liệu thiếu ngày hoặc thay schema histogram giữa kỳ.

### 10.5. Chất lượng nghiệp vụ và latency-only SLI

Có hai cách định nghĩa khác nhau:

- **Latency-only:** mọi request có duration tham gia mẫu số; good khi hoàn thành ≤300ms, kể cả một HTTP 500 trả nhanh.
- **Combined quality:** mọi request hợp lệ tham gia mẫu số; good chỉ khi **duration ≤300ms và status thành công**.

Nếu histogram có nhãn status_class đầy đủ, combined quality có thể dùng:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    environment="production",
    status_class="2xx",
    le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
~~~

**Không gọi công thức này là tỷ lệ nhanh trong số các request 2xx**; để đo tỷ lệ trong riêng tập 2xx, mẫu số cũng phải lọc status_class="2xx". Việc lựa chọn phụ thuộc định nghĩa SLI của chủ dịch vụ, không nên bị quyết định vô tình bởi selector.

### 10.6. Traffic thấp và tín hiệu 5 phút

Một service có đúng một request trong cửa sổ có thể từ 100% rơi xuống 0% khi một request chậm. Điều này có thể là sự kiện cần quan tâm hoặc chỉ là nhiễu với alert ngắn hạn, tùy SLO.

Có thể kiểm tra throughput:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
) > 1
~~~

Ngưỡng **1 request/giây** chỉ minh họa, không phải cấu hình an toàn cho mọi hệ thống. Đừng dùng traffic guard để lờ đi một endpoint ít request nhưng có độ quan trọng cao. Đối với cảnh báo SLO dài hạn, cần thiết kế nhiều cửa sổ/burn rates và đối chiếu availability của telemetry.

## 11. Recording rules, cảnh báo và Grafana

Một dashboard SLO latency tốt nên biểu diễn ít nhất **good throughput**, **total throughput**, **fraction trong ngưỡng** và **sức khỏe scrape**. Một ratio riêng lẻ không thể phân biệt việc tất cả requests đều chậm với tình huống không còn thu thập được dữ liệu.

### 11.1. Recording rule cho numerator, denominator và ratio

~~~yaml
groups:
  - name: checkout-latency-sli
    interval: 30s
    rules:
      - record: service:http_requests_within_300ms:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds_bucket{
              service="checkout",
              environment="production",
              le="0.3"
            }[5m])
          )

      - record: service:http_requests_observed:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_request_duration_seconds_count{
              service="checkout",
              environment="production"
            }[5m])
          )

      - record: service:http_requests_within_300ms:ratio5m
        expr: |
          service:http_requests_within_300ms:rate5m
          /
          on(service, environment)
          service:http_requests_observed:rate5m
~~~

Các rules trong một group được đánh giá theo thứ tự khai báo, nên rule ratio có thể sử dụng kết quả của hai rules đầu khi Prometheus nạp và đánh giá chúng thành công.

**Lưu ý:** recording rule tạo series mới trong TSDB. Đặt tên phân biệt **rate5m** (đơn vị requests/giây) và **ratio5m** (số 0–1), không đặt hậu tố Counter **_total** cho tỷ lệ đã tính. Nếu production có nhiều clusters với service trùng nhau, phải giữ thêm nhãn cluster ở cả tử/mẫu và khóa matching.

### 11.2. Alert khi fraction thấp trong cửa sổ ngắn

~~~yaml
groups:
  - name: checkout-latency-alerts
    interval: 30s
    rules:
      - alert: CheckoutLatencyShortWindowDegraded
        expr: |
          (
            service:http_requests_within_300ms:ratio5m{
              service="checkout",
              environment="production"
            } < 0.95
          )
          and on(service, environment)
          (
            service:http_requests_observed:rate5m{
              service="checkout",
              environment="production"
            } > 1
          )
        for: 5m
        labels:
          severity: warning
          team: checkout
        annotations:
          summary: "Checkout có dưới 95% requests trong 300ms"
          description: "Kiểm tra histogram bucket, mẫu số, traffic và scrape."
~~~

- **<0.95** yêu cầu tỷ lệ good requests dưới 95%.
- **and on(service,environment)** giữ những groups có traffic vượt ngưỡng. Toán tử and xét sự hiện diện của RHS sau phép lọc, không nhân các giá trị.
- Ngưỡng **1 request/giây** chỉ minh họa. Chọn theo traffic/SLO thực tế; đừng bỏ qua endpoint ít requests nhưng có rủi ro lớn.
- **for: 5m** yêu cầu điều kiện tiếp tục đúng qua các lần rule evaluation, không đổi cửa sổ rate [5m].
- Nếu histogram bị mất hoàn toàn, ratio có thể không có series và alert này không tự firing. Cần health/data availability alert độc lập.

### 11.3. Theo dõi mất dữ liệu và bucket coverage

~~~promql
up{job="checkout"} == 0
~~~

Kiểm tra một metric bắt buộc hoàn toàn vắng trong cửa sổ:

~~~promql
absent_over_time(http_request_duration_seconds_count{
  job="checkout",
  service="checkout",
  environment="production"
}[10m])
~~~

Hàm **absent_over_time** không tự liệt kê mọi instance bị mất nếu các instances khác vẫn có samples. Cần một danh mục expected targets hoặc hệ thống kiểm tra coverage độc lập.

Để tìm nhóm có **_count** nhưng thiếu bucket **le="0.3"**, giả sử schema có các nhãn job/instance/service/environment/route:

~~~promql
count by (job, instance, service, environment, route) (
  http_request_duration_seconds_count{
    environment="production"
  }
)
unless on(job, instance, service, environment, route)
count by (job, instance, service, environment, route) (
  http_request_duration_seconds_bucket{
    environment="production",
    le="0.3"
  }
)
~~~

Đây là phép **anti-join theo sự hiện diện**, không phải phép trừ giá trị Counter. Nếu dữ liệu còn nhãn method/status_class/cluster, phải thêm các nhãn này vào khóa để không che lẫn nhóm bị mất bucket. Nếu cả bucket và count đều biến mất, phép kiểm tra trên cũng không có dữ liệu; cần giám sát scrape/discovery.

### 11.4. Dashboard Grafana gợi ý

| Panel | Query | Cách đọc |
|---|---|---|
| SLI ≤300ms | service:http_requests_within_300ms:ratio5m | Tỷ lệ 0–1 |
| Slow fraction | 1 - service:http_requests_within_300ms:ratio5m | Phần vượt ngưỡng |
| Good throughput | service:http_requests_within_300ms:rate5m | Requests/giây |
| Total throughput | service:http_requests_observed:rate5m | Observations/giây |
| p95 latency | histogram_quantile trên sum by(service,le) của rate(bucket) | Giây, ước lượng |
| Scrape health | up{job="checkout"} | 0/1 theo target |
| Burn rate 95% SLO | (1 - service:http_requests_within_300ms:ratio5m) / 0.05 | Lần budget |

Nếu query cho ratio **0,85**, chọn Grafana unit **Percent (0.0–1.0)** để hiển thị **85%**. Nếu query đã nhân 100, dùng **Percent (0–100)**; sai unit có thể làm số đúng hiển thị sai.

Biến Grafana **$__rate_interval** có thể dùng trong dashboard:

~~~promql
sum(rate(http_request_duration_seconds_bucket{
  service="checkout", le="0.3"
}[$__rate_interval]))
/
sum(rate(http_request_duration_seconds_count{
  service="checkout"
}[$__rate_interval]))
~~~

Đây là biến của Grafana được thay khi thực thi query, không phải cú pháp PromQL gốc trong Prometheus recording/alerting rules.

### 11.5. Ngưỡng thay đổi phải được quản lý như thay đổi schema

Nếu SLO từ 300ms chuyển thành 250ms, không chỉ sửa **le="0.3"** thành **le="0.25"** rồi coi như hoàn thành. Classic histogram phải có bucket 0,25 trên mọi targets, và dữ liệu lịch sử cũ có thể không chứa ranh giới này. Native histogram_fraction có thể thay upper threshold nhưng cần báo cáo sai số nội suy.

Recording rule names, Grafana legends, alert annotations, báo cáo và SLO contract phải đổi đồng bộ. Cần canary và kiểm tra bucket coverage trong giai đoạn old/new schemas cùng tồn tại.

## 12. Runbook: tỷ lệ rỗng, sai hoặc bất thường

Nếu SLO latency bất ngờ giảm, trước khi kết luận ứng dụng chậm cần đi theo chuỗi **instrumentation → bucket coverage → scrape → Counter rates → grouping → division → dashboard unit**.

### 12.1. Bảng triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
|---|---|---|
| Ratio không có kết quả | Không có bucket le="0.3", thiếu _count, chọn nhầm metric | Chạy numerator và denominator riêng |
| Ratio thấp sau rollout | Một số instances thiếu bucket threshold | So _bucket và _count theo instance/route |
| Ratio >1 | Tử/mẫu khác population, labels sai, samples thiếu | So +Inf, _count, reset và filters |
| Ratio trả 0 | Tất cả observations vượt ngưỡng hoặc tử thiếu dữ liệu | Đọc bucket per-instance và scrape |
| Ratio NaN hoặc Inf | Mẫu số 0/thiếu hoặc tính toán không hợp lệ | Kiểm tra total observed rate |
| Ratio khác giữa các regions | Khác latency thật hoặc mất metric từ một region | Giữ nhãn region, so scrape/traffic |
| p95 tốt nhưng fraction kém | p95 nội suy, phạm vi/threshold khác | Kiểm tra le, nguồn, time window |
| Ratio 100% quá đều | Timeout/error path không được instrument | Kiểm toán vị trí đo và request population |
| Query native histogram lỗi | Backend/Prometheus không hỗ trợ chức năng | Xem error, annotation, version |
| Grafana hiển thị 0,85% | Unit sai | Chọn Percent (0.0–1.0) |
| Dashboard im lặng khi service hỏng | Series stale hoặc missing, không phải giá trị 0 | Kiểm tra up và inventory |
| SLO biến động vì vài requests | Low traffic, cửa sổ quá ngắn | Chọn window và guard có căn cứ |

### 12.2. Bước 1 — xác nhận raw histogram và nhãn le

~~~promql
http_request_duration_seconds_bucket{
  service="checkout",
  environment="production"
}
~~~

Đọc các values **le**, **job**, **instance**, **route**, **method/status_class** nếu có. Bucket **le="0.3"** phải tồn tại cho **mọi nhóm** được tính vào mẫu số. Tên metric có thể khác tùy client library, nên phải dựa trên HELP/TYPE của exporter thay vì mặc định hệ thống nào cũng có tên này.

Kiểm tra:

~~~promql
http_request_duration_seconds_count{
  service="checkout",
  environment="production"
}
~~~

Nếu _count có nhiều instances hơn bucket 0,3, đây là dấu hiệu rollout/label schema chưa đồng nhất.

### 12.3. Bước 2 — kiểm tra tử và mẫu theo từng instance

~~~promql
sum by (service, instance) (
  rate(http_request_duration_seconds_bucket{
    environment="production",
    le="0.3"
  }[5m])
)
~~~

~~~promql
sum by (service, instance) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
~~~

So danh sách labels và sample values. Nếu một instance chỉ xuất hiện trong mẫu số, phép sum tỷ lệ theo service có thể trả thấp giả. Giữ thêm route/status_class/cluster khi cần phát hiện nhóm thiếu cụ thể.

### 12.4. Bước 3 — đối chiếu _count và bucket +Inf

~~~promql
sum by (service, instance) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

~~~promql
sum by (service, instance) (
  rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
~~~

Trong classic histogram đúng schema, hai Counter families phản ánh cùng số observations và thông thường có rates tương ứng. Khác biệt cần được điều tra trước khi dùng chúng thay thế nhau trong SLI, vì có thể một vế đã bị metric relabeling/drop hoặc các samples ở thời điểm khác nhau.

### 12.5. Bước 4 — kiểm tra sample count và Counter reset

~~~promql
count_over_time(http_request_duration_seconds_count{
  service="checkout"
}[5m])
~~~

**count_over_time** đếm **samples thu thập**, không phải requests. Nếu chỉ có một mẫu trong window, rate Counter không đủ dữ liệu.

~~~promql
resets(http_request_duration_seconds_count{
  service="checkout"
}[1h])
~~~

**resets()** cho biết các lần giảm Counter đã được quan sát; một Pod restart có thể reset hàng loạt buckets và _count, nên không lấy tổng resets mọi bucket làm số Pod restart. Đối chiếu với process_start_time_seconds, logs và lịch rollout nếu có.

### 12.6. Bước 5 — kiểm tra scrape và target inventory

~~~promql
up{job="checkout"}
~~~

~~~promql
scrape_duration_seconds{job="checkout"}
~~~

Trong Prometheus UI, kiểm tra **Status → Targets**, Last Scrape, Last Error và discovered labels. **up=0** là lần scrape thất bại của target vẫn có trong job; khi target bị xóa khỏi discovery hoàn toàn, series up có thể biến mất. Cần đối chiếu expected inventory nếu SLA giám sát yêu cầu tất cả instances phải có mặt.

### 12.7. Bước 6 — không dùng clamp để che lỗi

Nếu ratio vượt 1, đó thường là dấu hiệu dữ liệu hoặc phép tính không còn phản ánh **good là tập con của total**. Đừng lập tức dùng **clamp_max(..., 1)** chỉ để biểu đồ nhìn đúng 100%.

Hãy kiểm tra cùng population, cùng window, cùng selectors/status filters, bucket schema, HA dedup và reset/missing samples. Nếu numerator/denominator đều dùng cùng Histogram nguồn có buckets hợp lệ, tỷ lệ quan sát lý tưởng nằm trong [0,1] với mẫu số >0.

### 12.8. Bước 7 — dùng API xác minh nhãn và lỗi

~~~bash
curl -G \
  --data-urlencode 'query=sum(rate(http_request_duration_seconds_bucket{service="checkout",le="0.3"}[5m]))/sum(rate(http_request_duration_seconds_count{service="checkout"}[5m]))' \
  http://localhost:9090/api/v1/query
~~~

Kết quả **result=[]** là không có phần tử output; khác với một sample có giá trị **0**. Nếu backend trả error/warning/info, đọc nội dung trước khi sửa query. Trong production cần dùng URL/auth/TLS theo chính sách tổ chức; ví dụ localhost chỉ minh họa môi trường lab.

### 12.9. Khi thay histogram schema

Một trình tự an toàn:

1. Kiểm kê ranh giới buckets, labels, ngưỡng SLO và các recording rules phụ thuộc.
2. Kiểm thử canary; xác nhận bucket threshold và _count cùng có mặt.
3. So số quan sát với Counter requests độc lập nếu chúng đo cùng population.
4. Triển khai theo nhóm, theo dõi old/new schema trong cửa sổ hỗn hợp.
5. Chạy query bucket coverage và so per-instance rates.
6. Đánh giá cardinality, scrape size, retention và remote backend compatibility.
7. Cập nhật Grafana/alerting rule names và SLO descriptions đồng bộ.
8. Nếu có bất nhất, rollback instrumentation hoặc giữ chỉ số ở trạng thái chưa được xác minh; không che data quality issue bằng zero-fill/clamp.

## 13. Lab: tạo Histogram có ngưỡng 300ms và tự kiểm chứng

### 13.1. Mục tiêu

Trong một **môi trường lab do người học quản lý**, tạo classic Histogram với ngưỡng 0,3 giây, mô phỏng **9 requests nhanh và 1 request chậm** mỗi vòng rồi kiểm tra tỷ lệ PromQL. Không chạy mã mẫu hoặc sửa cấu hình production trong quá trình học. Trong workflow soạn bài STEP_4 này, các ví dụ là **nội dung tài liệu**, không có chương trình Python/Prometheus nào được thực thi.

### 13.2. Mã Python prometheus_client tham khảo

~~~python
import time
from prometheus_client import Histogram, start_http_server

DURATION = Histogram(
    "lab_http_request_duration_seconds",
    "Synthetic request duration in seconds",
    ["service", "route", "environment"],
    buckets=(0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0),
)
checkout = DURATION.labels(
    service="checkout", route="/cart", environment="lab"
)

start_http_server(8000, addr="127.0.0.1")

while True:
    for _ in range(9):
        checkout.observe(0.2)
    checkout.observe(0.7)
    time.sleep(1)
~~~

Đây là **mô phỏng Histogram**, không xử lý 10 HTTP requests thật mỗi giây. Mỗi lần observe ghi một giá trị duration vào bộ đếm histogram. Việc bind loopback **127.0.0.1** giúp giới hạn endpoint trong lab; không mở exporter demo công khai.

### 13.3. Prometheus scrape config minh họa

~~~yaml
global:
  scrape_interval: 5s

scrape_configs:
  - job_name: histogram-lab
    static_configs:
      - targets: ["127.0.0.1:8000"]
~~~

Nếu Prometheus chạy trong Docker hoặc máy khác, **127.0.0.1** trỏ vào network namespace riêng; thay bằng địa chỉ được phép truy cập và áp dụng network policy phù hợp.

### 13.4. Kiểm chứng các series

~~~bash
curl -sS http://127.0.0.1:8000/metrics
~~~

Tìm các series **lab_http_request_duration_seconds_bucket**, **lab_http_request_duration_seconds_count** và **lab_http_request_duration_seconds_sum**. Bucket **le="0.3"** phải có mặt, cùng bucket **le="+Inf"**.

### 13.5. PromQL tỷ lệ trong ngưỡng

~~~promql
sum(rate(lab_http_request_duration_seconds_bucket{
  job="histogram-lab", service="checkout", le="0.3"
}[1m]))
/
sum(rate(lab_http_request_duration_seconds_count{
  job="histogram-lab", service="checkout"
}[1m]))
~~~

Kỳ vọng gần **9/10=0,9=90%** khi đã có đủ samples và tiến trình hoạt động ổn định. Tốc độ quan sát được kỳ vọng gần **10 observations/giây**:

~~~promql
sum(rate(lab_http_request_duration_seconds_count{
  job="histogram-lab"
}[1m]))
~~~

### 13.6. So sánh các ngưỡng trong lab

| Ngưỡng | Tỷ lệ lý tưởng |
|---|---:|
| ≤100ms | 0% |
| ≤200ms | 90% |
| ≤300ms | 90% |
| ≤500ms | 90% |
| ≤1 giây | 100% |

Với bucket classic **le="0.2"**, observation đúng bằng **0,2 giây** được tính vì ranh giới trên là **≤**.

### 13.7. Kiểm tra reset trong lab

Khi đã có nhiều lần scrape, có thể restart chương trình **chỉ trong lab riêng** rồi truy vấn:

~~~promql
resets(lab_http_request_duration_seconds_count{
  job="histogram-lab"
}[5m])
~~~

Nếu restart không tạo ra cặp samples quan sát Counter giảm, resets() có thể không nhận biết. Không dùng phép trừ Counter cuối trừ đầu để tính good fraction khi có restart; dùng rate/increase cho từng Counter series.

### 13.8. Chẩn đoán khi không đạt 90%

Kiểm tra **up**, target địa chỉ localhost, các labels job/service, bộ buckets le, số samples trong [1m], thời điểm query và việc có nguồn metric khác cùng tên bị gộp hay không. Số 90% là mục tiêu mô phỏng, không phải giá trị có thể ép bằng cách nhân tỷ lệ với hệ số hoặc bỏ bớt observations chậm.

## 14. Bài tập tính toán và PromQL có đáp án

Dùng lại dữ liệu minh họa ở mục 3. Các giá trị là mức tăng observations lý tưởng trong cùng cửa sổ:

| Nhóm | service | ≤0,1s | ≤0,3s | ≤0,5s | ≤1s | Tổng |
|---|---|---:|---:|---:|---:|---:|
| A | checkout | 40 | 90 | 95 | 99 | 100 |
| B | checkout | 5 | 12 | 16 | 19 | 20 |
| C | payments | 30 | 48 | 49 | 50 | 50 |

### 14.1. Bài 1 — từng instance có đạt 95% ≤300ms?

**Đáp án:** A=90/100=**90%**; B=12/20=**60%**; C=48/50=**96%**. Với mục tiêu 95%, chỉ C đạt trong cửa sổ minh họa.

### 14.2. Bài 2 — checkout toàn service

**Đáp án:** tổng good=(90+12)=102, tổng request=(100+20)=120, tỷ lệ **102/120=85%**.

Nếu lấy **avg(90%,60%)=75%**, bạn đang cho hai instances trọng số như nhau dù traffic của chúng khác nhau. Muốn tỷ lệ toàn service, phải tổng hợp Counter rates tốt và tổng rates toàn bộ trước khi chia.

### 14.3. Bài 3 — toàn bộ A/B/C

**Đáp án:** good=90+12+48=150, total=100+20+50=170, fraction **150/170≈88,24%**. Không trình bày nó như SLO riêng checkout.

### 14.4. Bài 4 — thay threshold thành 500ms

**Đáp án:** checkout good tại 500ms = 95+16 =111. Fraction **111/120=92,5%**. Câu PromQL phải chọn **le="0.5"** trên tất cả instances, không phải bucket le="0.3".

### 14.5. Bài 5 — B thiếu bucket le="0.3" sau rollout

Nếu chỉ A còn bucket 0,3 nhưng A/B đều còn _count, query sẽ có numerator=90, denominator=120, trả **75%** thay vì tỷ lệ thực mong muốn **85%**. Đây là lỗi **silent undercount ở tử số**, không nhất thiết là lỗi cú pháp PromQL. Cần kiểm tra bucket coverage trước khi tin kết quả.

### 14.6. Bài 6 — phân biệt 0%, no data và NaN

- Có 100 observations nhưng không request nào ≤300ms: **0/100=0%**.
- Cả numerator và denominator không có series/samples hợp lệ: biểu thức có thể **trả vector rỗng**, không phải một sample 0.
- Các Counter series hiện diện nhưng không tăng trong window: numerator rate và denominator rate đều 0; phép **0/0** có thể trả **NaN**, không phải SLI 100%.

Alerting phải xử lý riêng tính sẵn có của telemetry, không lấp mọi missing bằng số 0.

### 14.7. Bài 7 — PromQL theo service/route

~~~promql
sum by (service, route) (
  rate(http_request_duration_seconds_bucket{
    environment="production", le="0.3"
  }[5m])
)
/
on(service, route)
sum by (service, route) (
  rate(http_request_duration_seconds_count{
    environment="production"
  }[5m])
)
~~~

**Đáp án:** một fraction theo mỗi service/route có samples đầy đủ. Nếu truy vấn dữ liệu đa cluster, cần nhóm và match theo **cluster** nữa khi đó là dimension phân biệt nguồn.

### 14.8. Bài 8 — tỷ lệ latency chỉ trên HTTP 2xx

Nếu muốn tỷ lệ trong ngưỡng của **riêng tập requests 2xx**, lọc **cả tử và mẫu**:

~~~promql
sum(rate(http_request_duration_seconds_bucket{
  status_class="2xx", le="0.3"
}[5m]))
/
sum(rate(http_request_duration_seconds_count{
  status_class="2xx"
}[5m]))
~~~

Nếu numerator lọc fast 2xx nhưng denominator lấy toàn bộ status classes, chỉ số trở thành **combined-quality fraction**, không phải fraction latency của riêng các requests 2xx.

### 14.9. Bài 9 — native Histogram trên nhiều instances

~~~promql
histogram_fraction(
  0,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds{
      environment="production"
    }[5m])
  )
)
~~~

**Đáp án:** sum các histogram đã rate để có phân phối tổng mỗi service, rồi histogram_fraction. Nếu ngưỡng không trùng bucket boundary, đây là **ước lượng**. Không avg các fractions per-instance để tạo fraction toàn requests.

### 14.10. Bài 10 — burn rate của checkout

Với SLO 95%, fraction thực 85%:

~~~text
Bad fraction = 1 - 0,85 = 0,15
Allowed bad fraction = 1 - 0,95 = 0,05
Burn rate = 0,15 / 0,05 = 3
~~~

Đây là mức tiêu hao budget tương đối trên khoảng đang quan sát, không tự chứng minh SLO 30 ngày đã vi phạm.

### 14.11. Bài 11 — có thể tính Apdex T=300ms không?

Với Apdex T=0,3 giây, ngưỡng tolerated phải là **4T=1,2 giây**. Bảng A/B/C chỉ có 0,1;0,3;0,5;1;+Inf, **không có le="1.2"**, nên **không tính chính xác Apdex chuẩn** được. Không lấy bucket 1 giây thay thế rồi gọi đó là 4T.

### 14.12. Bài 12 — fraction và p95 khác đơn vị

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Kết quả là **duration p95 ước lượng**, đơn vị giây.

~~~promql
sum(rate(http_request_duration_seconds_bucket{le="0.3"}[5m]))
/
sum(rate(http_request_duration_seconds_count[5m]))
~~~

Kết quả là **fraction 0–1**, không có đơn vị. Không hiển thị hai phép tính với cùng unit phần trăm.

### 14.13. Bài 13 — có thể cộng tất cả buckets để làm denominator?

Một classic histogram có cumulative bucket counts **40, 90, 95, 99, 100**. Cộng chúng thành **424** không đại diện cho 424 requests vì một observation xuất hiện trong nhiều buckets. Denominator đúng là **_count=100** hoặc **bucket +Inf=100**.

### 14.14. Bài 14 — SLO 30 ngày cần những gì?

**Đáp án:** đầy đủ data trong 30 ngày, retention/backend phù hợp, cùng request population, buckets/labels nhất quán, xử lý Counter resets, target coverage và HA dedup đúng. Tính **tổng good / tổng total** của cả 30 ngày, không trung bình các fractions 5 phút có traffic khác nhau.

### 14.15. Tiêu chí hoàn thành

Người học hoàn thành khi có thể dự đoán chính xác tỷ lệ từ cumulative bucket, viết query classic/native, chọn by(service/route), nhận biết việc thiếu bucket âm thầm làm sai tỷ lệ, phân biệt fraction với p95/Apdex, xử lý low traffic/no data và kiểm thử một recording/alerting rule theo số liệu nguồn.

## 15. Checklist và tài liệu tham khảo

### 15.1. Checklist production

- [ ] Định nghĩa latency SLO gồm **ngưỡng, vị trí đo, request population và time window**?
- [ ] Dùng đơn vị giây, ví dụ 300ms được biểu diễn là **0.3**?
- [ ] Classic histogram có bucket **le="0.3"** ở tất cả series được tính?
- [ ] Numerator là **bucket threshold** và denominator là **_count** hoặc **+Inf**?
- [ ] Không cộng mọi cumulative buckets làm total requests?
- [ ] Hai phía có cùng service, environment, cluster, route, status filters và window?
- [ ] Counter đã được **rate trước sum** để xử lý reset từng series?
- [ ] Tỷ lệ toàn requests tính bằng **sum good / sum total**, không avg per-instance ratios?
- [ ] Khi denominator bằng 0 hoặc metric vắng, có hành vi rõ ràng thay vì tự giả 100%?
- [ ] Có monitor bucket coverage, scrape health và expected targets?
- [ ] Với native histogram_fraction, đã kiểm tra version và sai số interpolation?
- [ ] Có phân biệt **fraction**, **p95** và **Apdex** về đơn vị/ngữ nghĩa?
- [ ] HA dedup đã được xử lý đúng tầng, không dựa vào sum bỏ nhãn replica?
- [ ] Khi SLO đổi ngưỡng, bucket schema, historical data, recording rules và dashboard có được cập nhật đồng bộ?
- [ ] Grafana Percent unit đúng dạng 0–1 hay 0–100?
- [ ] TSDB cardinality và query performance có được đánh giá khi thêm buckets/labels?
- [ ] Đã so kết quả PromQL với phép tính tay trên một tập quan sát nhỏ?
- [ ] Alert low fraction được bổ sung alert mất dữ liệu/target inventory?

### 15.2. Ghi nhớ cốt lõi

- **Classic Histogram** lưu cumulative bucket Counters; **le="0.3"** là mọi observations **≤0,3s**.
- **Fraction trong ngưỡng** = tổng **rate(bucket đúng threshold)** / tổng **rate(_count)** trên cùng population.
- **+Inf** tương đương total observations của classic histogram hợp lệ, không cộng tất cả buckets.
- **Tỷ lệ toàn service phải có trọng số theo số requests**: cộng good và total rồi mới chia.
- **Counter reset** cần được xử lý bằng rate/increase trước phép tổng hợp nhiều instances.
- **Thiếu một bucket** có thể làm numerator thiếu mà denominator vẫn đủ, tạo fraction sai không có error.
- **Native histogram_fraction** linh hoạt hơn về threshold nhưng có sai số nội suy nếu không khớp bucket boundaries.
- **p95**, **fraction** và **Apdex** trả lời các câu hỏi khác nhau.
- **No data khác 0%**; cần kiểm soát telemetry coverage và low-traffic behavior.
- **SLO dài hạn** đòi hỏi dữ liệu lịch sử đầy đủ và request population nhất quán, không trung bình các tỷ lệ từ các cửa sổ lưu lượng không đều.

### 15.3. Tài liệu tham khảo

1. [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/): công thức fraction trong ngưỡng, Apdex, khác biệt classic và native Histogram.
2. [Prometheus – Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): rate, increase, histogram_fraction, histogram_count, histogram_quantile.
3. [Prometheus – Native histogram specification](https://prometheus.io/docs/specs/native_histograms/): bucket interpolation, reset detection, schema layout compatibility và NaN.
4. [Prometheus – Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, instant/range vectors và staleness.
5. [Prometheus – Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): sum by, vector matching, phép chia và toán tử unless/and.
6. [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/): units, label names và cardinality.
7. [Prometheus – Instrumentation](https://prometheus.io/docs/practices/instrumentation/): thực hành đo metrics, loại metric và quản lý nhãn.
8. [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cấu hình và đánh giá recording rules.
9. [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expr, for, labels và annotations.
10. [Prometheus – Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): ngữ nghĩa up và sức khỏe scrape.
11. [Prometheus – HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): query result, lỗi và annotations.
12. [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, retention, WAL và dữ liệu lịch sử.
13. [Grafana – Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): $__rate_interval cho biểu đồ Prometheus.

**Kết luận:** tính đúng tỷ lệ yêu cầu trong ngưỡng đòi hỏi **một ngưỡng rõ ràng, histogram bucket phù hợp và hai tập Counter đại diện cho cùng request population**. Với classic histogram, chọn bucket đúng ngưỡng rồi chia cho _count sau rate và tổng hợp. Với native histogram, dùng histogram_fraction trên phân phối đã rate/tổng hợp và chấp nhận sai số nội suy khi cần. Một tỷ lệ đẹp trên dashboard không đủ nếu bucket coverage, scrape availability, HA dedup hoặc thời gian quan sát chưa được xác minh.
