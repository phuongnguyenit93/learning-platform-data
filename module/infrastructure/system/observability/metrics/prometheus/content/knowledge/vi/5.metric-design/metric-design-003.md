# Ước tính số chuỗi từ các tổ hợp nhãn thực tế

## 1. Vì sao phép nhân tất cả nhãn thường làm sai dự báo?

Trong Prometheus, **một chuỗi thời gian (time series) được định danh bởi tên metric và toàn bộ tập nhãn (labels)**. Mỗi nhãn mới hoặc mỗi giá trị nhãn khác có thể tạo thêm một series. Prometheus lấy mẫu các series này theo chu kỳ scrape, lưu vào TSDB, rồi phục vụ truy vấn PromQL, recording/alerting rules và Grafana.

Khi thiết kế metric, cách tính nhanh thường thấy là:

```text
Số series tối đa ≈ số giá trị nhãn A × B × C × ... × số instance
```

Phép nhân đó chỉ cho **giới hạn trên khi tất cả tổ hợp đều có thể xảy ra và đều được xuất**. Thực tế, nhiều chiều nhãn **phụ thuộc** hoặc **loại trừ** nhau. Ví dụ route `/orders` chỉ chấp nhận `POST`, còn `/health` chỉ chấp nhận `GET`; trạng thái HTTP `201` không xuất hiện trên mọi route. Nhân toàn bộ số lượng `method × route × status` thường đếm cả những tổ hợp vô nghĩa.

Ngược lại, phép nhân sơ sài cũng có thể **đánh giá thiếu** nếu quên nhãn gắn bởi Prometheus (`job`, `instance`, `cluster`), số replica, số bucket của classic histogram, các metric được instrumentation tạo thêm, hoặc nhãn thay đổi liên tục theo request.

Bài học thuộc phần **Thiết kế metric** của module `OBSERVABILITY_METRICS_PROMETHEUS`: mục tiêu là dự báo số series **từ những tổ hợp có thể tồn tại thực sự**, đo lại bằng PromQL, và sử dụng dự báo để chọn nhãn, khoảng scrape, loại metric, retention cùng các ngưỡng vận hành phù hợp.

### Phân biệt bốn đại lượng

| Đại lượng | Đơn vị | Ý nghĩa khi vận hành |
| --- | --- | --- |
| **Series duy nhất** | series | Một tên metric + toàn bộ cặp nhãn; xuất hiện thêm tổ hợp mới sẽ phát sinh series |
| **Series hiện có thể truy vấn** | series tại thời điểm đánh giá | Tập series được selector PromQL trả về, có thể không bao gồm series đã stale |
| **Mẫu thu thập** | samples/s, samples/ngày | Mỗi series có thể được lấy mẫu lặp lại; phụ thuộc `scrape_interval` |
| **Series churn** | series mới/s, mới/ngày | Tốc độ sinh danh tính mới; cao ngay cả khi số series đang hoạt động nhỏ |

**100 series được scrape 1.000 lần vẫn là 100 danh tính, nhưng có thể tạo khoảng 100.000 samples.** Cần ước tính cả số series và lượng mẫu, vì chúng gây áp lực khác nhau lên RAM, WAL, index, block TSDB, remote write và chi phí truy vấn.

## 2. Công thức đúng: đếm tập tổ hợp hợp lệ

Với một metric `m` trên một target `t`, gọi:

- `L(m,t)` là **tập các tổ hợp giá trị nhãn thực tế có thể được xuất** trên target đó.
- `|L(m,t)|` là số phần tử khác nhau trong tập.
- `T` là tập các target được Prometheus scrape.

Nếu nhãn target giúp phân biệt các nguồn và không xảy ra va chạm danh tính, số series dự kiến của metric đó là:

\[
N_m = \sum_{t \in T} |L(m,t)|
\]

Nếu các target cùng xuất **đúng một tập** gồm `K_m` tổ hợp và tất cả được gắn nhãn phân biệt, công thức rút gọn:

\[
N_m = |T| \times K_m
\]

Chỉ khi các nhãn thật sự độc lập và mọi kết hợp đều được tạo, ta mới có:

\[
K_m \leq \prod_{i=1}^{n} |V_i|
\]

Trong đó `V_i` là tập giá trị có thể có của nhãn thứ `i`. Dấu **≤** nhắc rằng **tích Đề-các là giới hạn trên**, không tự động là số series tồn tại.

Hai điều kiện rất quan trọng:

1. **Tính nhãn thực sự được lưu sau scrape và relabeling.** Nhãn không còn tồn tại trong TSDB không nằm trong danh tính; nhãn được Prometheus bổ sung cũng phải được tính.
2. **Tính từng metric rồi cộng.** Counter, gauge, histogram, info metric hoặc recording rule tạo những series riêng; đừng lấy một phép nhân của tất cả nhãn cho toàn bộ job.

### Cách nhìn bằng sơ đồ

```mermaid
flowchart TD
    A["Đại lượng cần đo"] --> B["Tên metric và loại metric"]
    B --> C["Tổ hợp nhãn nghiệp vụ hợp lệ"]
    C --> D["Độ phủ theo target / replica"]
    D --> E["Nhãn sau scrape & relabeling"]
    E --> F["Số series cho metric"]
    F --> G["Cộng các metric trong job"]
    G --> H["Mẫu/giây theo scrape_interval"]
    G --> I["Series mới theo thời gian (churn)"]
    H --> J["Dung lượng & hiệu năng TSDB"]
    I --> J
```

## 3. Ví dụ thực tế: một API có các tuyến và trạng thái không độc lập

Giả sử hệ thống `checkout-api` triển khai trên **hai cluster**, mỗi cluster có **ba instance**. Tổng số target là `2 × 3 = 6`. Tất cả target thuộc một job scrape và có nhãn `cluster` và `instance` tương ứng.

Ứng dụng có bốn cặp `method/route` hợp lệ, với các trạng thái HTTP phát sinh như sau:

| Method | Route dạng template | Trạng thái thực tế được tạo | Số tổ hợp `(method,route,code)` |
| --- | --- | --- | ---: |
| GET | `/orders/:id` | 200, 404, 500 | 3 |
| GET | `/health` | 200 | 1 |
| POST | `/orders` | 201, 400, 500 | 3 |
| PATCH | `/orders/:id` | 200, 409, 500 | 3 |
| **Tổng** | **3 route khác nhau** | **6 mã trạng thái khác nhau** | **10 tổ hợp** |

Kết quả:

```text
Danh sách tổ hợp thực tế của 1 instance: 3 + 1 + 3 + 3 = 10
Số target: 2 cluster × 3 instance/cluster = 6

Ước tính Counter:
10 tổ hợp/target × 6 target = 60 series

Phép nhân Đề-các ngây thơ:
3 method × 3 route × 6 code × 6 target = 324 series

324 là trần lý thuyết từ các tập giá trị; 60 là dự báo
nếu cả 10 tổ hợp hợp lệ thật sự được xuất trên mỗi target.
```

Như vậy **phép nhân ngây thơ dự báo cao gấp 5,4 lần** trong kịch bản này. Tuy nhiên, `60` cũng chưa chắc là số series đang hiện diện tại thời điểm quan sát:

- Counter có labels thường chỉ sinh series sau khi tổ hợp đó **được khởi tạo** hoặc xảy ra ít nhất một request, tùy client library. Trước đó số thực tế có thể **nhỏ hơn 60**.
- Một số instance có thể không phục vụ request `PATCH`; khi đó chúng không tạo ba tổ hợp PATCH tương ứng.
- Ứng dụng có thể xuất thêm mã lỗi mới (502, 503), làm tập tổ hợp lớn hơn giả định ban đầu.
- Nếu có **nhãn target** mới như `version`, tên series thay đổi theo phiên bản deploy và tạo danh tính mới; dù số series đang hoạt động tương đương, churn có thể tăng.

### Vì sao không nhân tiếp với `cluster=2`?

Trong ví dụ, `instance` đã đại diện cho sáu endpoint nằm trong hai cluster; mỗi instance thuộc **duy nhất một cluster**. Tập cặp `(cluster,instance)` chỉ có sáu phần tử:

```text
(cluster-a, api-a1)  (cluster-a, api-a2)  (cluster-a, api-a3)
(cluster-b, api-b1)  (cluster-b, api-b2)  (cluster-b, api-b3)
```

Nhân `6 instance × 2 cluster = 12` sẽ đếm cả những cặp **không tồn tại**. Nếu hai cluster cùng dùng tên instance `api-1`, phải đếm **sáu cặp (cluster,instance) duy nhất**, không dựa trên số giá trị `instance` đơn lẻ. Đó là lý do cần liệt kê **khóa target thực tế** và các quan hệ phụ thuộc trước khi nhân.

## 4. Ước tính riêng từng loại metric

Hệ thống ví dụ cần giám sát ba câu hỏi: có bao nhiêu request đã xử lý, bao nhiêu request đang chạy và phân bố độ trễ là gì.

| Metric | Loại | Labels nghiệp vụ | Số tổ hợp/target |
| --- | --- | --- | ---: |
| `checkout_http_requests_total` | Counter | `method`, `route`, `code` | 10 |
| `checkout_requests_in_flight` | Gauge | `method`, `route` | 4 |
| `checkout_request_duration_seconds` | Classic Histogram | `method`, `route` | 4 trước khi tính các series thành phần |

Giả sử histogram có **5 bucket hữu hạn** với ngưỡng `0.1`, `0.3`, `0.5`, `1`, `2.5` giây. Classic histogram xuất:

- 5 series `_bucket` ứng với các ngưỡng hữu hạn.
- 1 series `_bucket{le="+Inf"}`.
- 1 series `_sum` và 1 series `_count`.

Vì vậy **mỗi tổ hợp `(method,route)` có `5 + 1 + 1 + 1 = 8` series**, nếu được khởi tạo/xuất đầy đủ.

```text
Counter    = 10 tổ hợp × 6 target             =  60 series
Gauge      =  4 tổ hợp × 6 target             =  24 series
Histogram  =  4 tổ hợp × 8 series × 6 target  = 192 series
                                                  ----------
Tổng các metric ứng dụng này                   = 276 series
```

**276 series** là dự báo trong điều kiện mọi tổ hợp cần thiết đã được xuất trên cả sáu target và không có nhãn bổ sung. Con số này **chưa bao gồm** `up`, các metric `scrape_*` tự sinh, process/runtime metrics, exporter khác hoặc recording rules.

### Nếu thêm nhãn `code` cho histogram?

Histogram ban đầu có 4 cặp `method/route`. Khi thêm nhãn `code`, thay vì nhân bừa với 6 mã trạng thái cho mọi cặp, hãy dùng **10 bộ ba hợp lệ**:

```text
Trước khi thêm code: 4 × 8 × 6  = 192 series
Sau khi thêm code:  10 × 8 × 6 = 480 series
Chênh lệch:                         +288 series
```

Có thể cần `code` để so sánh độ trễ request thành công và thất bại, nhưng phải quyết định rõ từ câu hỏi vận hành. Nếu chỉ cần độ trễ theo route, thêm nhãn `code` làm tăng lưu trữ và chi phí PromQL mà không thêm nhiều giá trị phân tích.

### Classic histogram, native histogram và summary không cùng hệ số

| Loại | Số series cho một tổ hợp labels đã xuất | Cần chú ý |
| --- | --- | --- |
| Counter | 1 | Có thể có nhãn phát sinh sau sự kiện đầu tiên |
| Gauge | 1 | Có thể được khởi tạo ngay khi worker bắt đầu |
| Classic histogram | `B + 3`, với `B` bucket hữu hạn và có `+Inf` | Một metric cơ sở sinh các series `_bucket`, `_sum`, `_count` |
| Native histogram | Thông thường **1 series native histogram** | Mỗi mẫu có cấu trúc bucket riêng; kích thước mẫu không giống float |
| Summary chỉ có `_sum`, `_count` | 2 | Một số client library không xuất quantile |
| Summary có `Q` quantile cấu hình | `Q + 2` | Mỗi giá trị label `quantile` tạo một series; không gộp quantile giữa instance |

Nếu client/exporter xuất **đồng thời native và classic histogram** để tương thích, phải cộng **cả hai nhánh** vào kế hoạch. Dù native histogram thường giảm số **series** so với classic, không thể suy ra tỉ lệ giảm **byte/giây** từ số series, vì mẫu native chứa dữ liệu bucket phức tạp hơn.

## 5. Từ series sang số mẫu theo chu kỳ scrape

Nếu tất cả **276 series** của ví dụ có một sample mỗi lần scrape thành công, chu kỳ 15 giây, vận hành 24 giờ liên tục:

```text
Scrape mỗi ngày          = 86.400 / 15 = 5.760 lần/target
Tổng sample/giây trung bình = 276 / 15  = 18,4 samples/s
Sample/ngày               = 276 × 5.760 = 1.589.760 samples
Sample/15 ngày            = 1.589.760 × 15 = 23.846.400 samples
```

Đây là **dự báo số mẫu của ba metric ứng dụng** theo giả định chúng luôn được xuất; nó không phải dung lượng ổ đĩa chính xác. Nếu một series chưa được tạo, bị loại bằng relabeling, bị stale hoặc target scrape lỗi, số mẫu thực tế thay đổi. Ngược lại, metrics tự sinh, process metrics, rules và nhiều job khác làm tổng ingestion cao hơn dự báo trên.

Đơn vị byte/sample **không cố định**: số nhãn, độ dài giá trị, độ nén chunk, WAL, index, churn, native histogram, retention, compaction và remote write đều ảnh hưởng. Muốn quy đổi thành RAM/đĩa hoặc chi phí backend, cần đo trực tiếp hệ thống với tải đại diện thay vì gán một hệ số cố định cho mọi workload.

### Thay đổi số series và mẫu khi scale-out

Nếu tăng từ sáu lên chín target, với cùng 46 series/target trong ví dụ:

```text
Series/target = 10 Counter + 4 Gauge + 4×8 Histogram = 46

6 target => 276 series
9 target => 414 series
Chênh lệch => +138 series

Mức tăng samples/ngày do 3 target thêm:
138 × 5.760 = 794.880 samples/ngày (scrape 15 giây)
```

Scale-out chỉ gần tuyến tính khi các target có độ phủ tổ hợp gần giống nhau. Nếu shard theo tenant hoặc route, mỗi target có thể chỉ xuất **một phần** tập labels, và công thức phải quay về **tổng các tập tổ hợp trên từng target**.

## 6. Ba loại phụ thuộc giữa các nhãn cần nhận diện

### A. Phụ thuộc chức năng

`route` có thể quyết định tập `method` hợp lệ; `method + route` quyết định tập `code`. Có thể viết điều kiện:

```text
Valid(method, route, code)
  = request với bộ ba này có thể xảy ra và được instrument

Số tổ hợp/target
  = count distinct (method, route, code) thỏa Valid
```

Không đếm cặp `POST /health` nếu route không hỗ trợ POST. Cũng không đếm tất cả status code cho mọi route.

### B. Phụ thuộc thứ bậc

`cluster → namespace → instance` hoặc `region → cluster → pod` có thể tạo một cây quan hệ. Một instance chỉ thuộc một cluster tại một thời điểm, nên không được nhân số cluster với **tổng instance đã đếm**. Nếu gộp dữ liệu từ nhiều môi trường, hãy đếm số **target có khóa đầy đủ phân biệt** như `(environment,cluster,instance)`.

### C. Độ phủ không đồng đều

Một số tổ hợp nhãn chỉ có trên một target. Ví dụ một instance chỉ phục vụ `GET /health`, còn instance khác có đầy đủ các route; số series:

```text
Instance A: 1 tổ hợp
Instance B: 10 tổ hợp
Instance C: 7 tổ hợp
...
Tổng = cộng số tổ hợp trên từng instance
```

Ở đây sử dụng `N_m = Σ |L(m,t)|` sẽ đúng hơn lấy “10 tổ hợp/target × số target”. Với hệ thống nhiều shard, mô hình đếm theo **tập tổ hợp của từng shard** là bước bắt buộc.

## 7. Đo các tổ hợp đang tồn tại bằng PromQL

Dự báo từ sơ đồ API phải được so với dữ liệu thực. Trên Prometheus đang scrape job `checkout-api`, có thể bắt đầu từ những biểu thức sau.

### Đếm series hiện có theo tên metric

```promql
# Đếm số series counter hiện được chọn tại thời điểm truy vấn
count(checkout_http_requests_total{job="checkout-api"})

# Đếm theo từng cặp (cluster, instance) để thấy target nào phát sinh nhiều nhãn
count by (cluster, instance) (
  checkout_http_requests_total{job="checkout-api"}
)

# Đếm theo route để phát hiện route có nhiều method/code
count by (route) (
  checkout_http_requests_total{job="checkout-api"}
)

# Đếm series theo tên metric của cả nhóm checkout
count by (__name__) (
  {job="checkout-api",__name__=~"checkout_.*"}
)
```

`count by (route)` trả về **số series**, không phải tổng số request. Ví dụ route `/orders/:id` có 2 method, nhiều code và sáu instance thì số series có thể lớn, dù hiện chỉ có ít request.

### Đếm số tổ hợp nghiệp vụ khác nhau

```promql
# Các bộ ba (method, route, code) nào đang xuất hiện?
count by (method, route, code) (
  checkout_http_requests_total{job="checkout-api"}
)

# Có bao nhiêu bộ ba nghiệp vụ khác nhau, sau khi bỏ chiều instance/cluster?
count(
  count by (method, route, code) (
    checkout_http_requests_total{job="checkout-api"}
  )
)
```

Biểu thức trong cùng đếm **tập bộ ba** có mặt ở ít nhất một target; biểu thức ngoài đếm số bộ ba đó. Trong giả định các target đã xuất đủ các tổ hợp, kết quả là `10`. Nó không chứng minh rằng **mọi target** đều có cả 10 bộ ba; cần đối chiếu thêm kết quả theo `cluster,instance` để thấy độ phủ.

### Đếm riêng classic histogram

```promql
# Bao nhiêu series bucket đang được nhìn thấy?
count(checkout_request_duration_seconds_bucket{job="checkout-api"})

# Mỗi giá trị le xuất hiện ở bao nhiêu tổ hợp?
count by (le) (
  checkout_request_duration_seconds_bucket{job="checkout-api"}
)

# Số series _sum và _count phải cộng riêng vào dự báo
count(checkout_request_duration_seconds_sum{job="checkout-api"})
count(checkout_request_duration_seconds_count{job="checkout-api"})
```

Nếu thấy `count(_bucket)=144` và `count(_sum)=24`, `count(_count)=24` thì tổng histogram là `192`. Không được hiểu mỗi dòng trong `_bucket` là “một lần request”, bởi giá trị bucket là bộ đếm tích lũy; biểu thức `count()` chỉ đếm **danh tính series** đang được trả về.

### Đếm nhiều series được tạo trong một khoảng thời gian

```promql
# Số series counter có ít nhất một sample trong 24 giờ qua
count(
  count_over_time(checkout_http_requests_total{job="checkout-api"}[24h])
)
```

Kết quả có thể lớn hơn `count(checkout_http_requests_total{...})` ở cùng thời điểm, vì truy vấn range nhìn thấy cả những series **từng có sample nhưng hiện đã biến mất**. Đây là cách đơn giản phát hiện churn, nhưng truy vấn range rất rộng trên nhiều series có thể nặng; giới hạn phạm vi job/metric, giảm khoảng thời gian và ưu tiên thống kê TSDB khi hệ thống có cardinality lớn.

**Giới hạn phép đo:** PromQL instant chỉ đếm series hiện có thể chọn tại thời điểm đánh giá; nó không đếm các tổ hợp có thể xuất hiện trong tương lai. Không thấy series `code="500"` có thể chỉ là **chưa có lỗi** hoặc labelset chưa được khởi tạo, không có nghĩa tổ hợp ấy không thể tồn tại.

## 8. Đối chiếu số series với số mẫu scrape và số liệu TSDB

Prometheus tạo các chỉ số theo dõi quá trình thu thập và lưu trữ. Chúng giúp kiểm tra mô hình ước tính:

```promql
# Số mẫu Prometheus nhận từ mỗi target trước metric relabeling
scrape_samples_scraped{job="checkout-api"}

# Số mẫu sau metric relabeling từ mỗi target
scrape_samples_post_metric_relabeling{job="checkout-api"}

# Series mới trong lượt scrape, dùng để phát hiện target churn
scrape_series_added{job="checkout-api"}

# Số series hiện ở TSDB head của chính server Prometheus
prometheus_tsdb_head_series

# Tốc độ tạo series mới trong TSDB head, khi Prometheus tự được scrape
rate(prometheus_tsdb_head_series_created_total[5m])
```

| Nguồn | Đếm cái gì? | Vì sao có thể khác phép tính? |
| --- | --- | --- |
| `count(metric)` | Số series metric đang khớp selector tại thời điểm truy vấn | Không tính series cũ đã stale hoặc chưa từng được xuất |
| `scrape_samples_scraped` | Số sample từ endpoint trong một lần scrape | Bao gồm mọi metric exporter trả về trước metric relabeling |
| `scrape_samples_post_metric_relabeling` | Số sample còn lại sau metric relabeling | Có thể thấp hơn khi cấu hình `drop`; một số metric scrape tự sinh được xử lý riêng |
| `scrape_series_added` | Số series mới được thêm do một lần scrape | Cho tín hiệu series churn, không phải tổng số series của target |
| `prometheus_tsdb_head_series` | Số series trong TSDB head trên server | Có thể chứa series không còn hiện diện trong instant query |

Có thể xem thêm **Status → TSDB Status** trong giao diện Prometheus hoặc endpoint **`/api/v1/status/tsdb`**. Trang/API này giúp tìm metric có nhiều series, label có nhiều giá trị và các cặp label/value xuất hiện thường xuyên. Những thống kê này là ảnh chụp trạng thái TSDB; không phải bản đồ các tổ hợp *sẽ* phát sinh về sau.

Thực hành đối chiếu:

1. Dùng `count()` để biết **hiện có bao nhiêu series** của metric đang quan tâm.
2. Dùng `count by (cluster,instance)` để phát hiện sự khác biệt giữa các target.
3. Dùng `count by (method,route,code)` để tìm **các tổ hợp hợp lệ thực sự đã xuất hiện**.
4. Dùng `scrape_samples_*` để kiểm tra tổng sample mỗi lượt scrape, bao gồm những metric khác ngoài bài toán.
5. Dùng số liệu TSDB head, series created và dữ liệu theo thời gian để kiểm tra **churn và tăng trưởng**.

## 9. Series churn: số series hoạt động thấp vẫn có thể rất đắt

Xét thiết kế nguy hiểm:

```text
checkout_http_requests_total{route="/orders/:id",request_id="req-0001"} 1
checkout_http_requests_total{route="/orders/:id",request_id="req-0002"} 1
checkout_http_requests_total{route="/orders/:id",request_id="req-0003"} 1
```

Nếu mỗi request có `request_id` duy nhất, **mỗi request sẽ sinh một danh tính series khác**. Giả sử toàn hệ thống nhận trung bình 300 request/giây:

```text
Series mới/giây ≈ 300
Series mới/phút ≈ 300 × 60 = 18.000
Series mới/ngày ≈ 300 × 86.400 = 25.920.000
```

Đây là **số danh tính tiềm năng phát sinh** nếu mỗi request thực sự tạo và được giữ/xuất thành series; không phải bảo đảm Prometheus sẽ scrape được từng series. Nếu ứng dụng xóa nhãn nhanh trước lần scrape tiếp theo, nhiều series có thể **không bao giờ được lấy mẫu**, nhưng instrumentation vẫn gây tải tại nguồn. Nếu ứng dụng giữ chúng, khối lượng expose và scrape có thể bùng nổ.

Tương tự, dùng `user_id`, `order_id`, `session_id`, URL đầy đủ có query string hoặc chuỗi thông báo lỗi thô thường tạo cardinality rất cao. Ngay cả khi nhóm target thường xuyên restart và số series “đang hoạt động” không lớn, **tạo/xóa danh tính liên tục** vẫn tăng công việc cho head, WAL, index và remote write.

### Nhãn metadata từ discovery cũng có thể gây churn

Nhãn `pod_uid`, `container_id`, commit SHA hoặc tên pod có suffix động là hợp lý để tra cứu trong những trường hợp cần thiết, nhưng mỗi lần pod được tạo lại có thể làm **series thay danh tính**, dù `job` và chức năng không đổi.

Không phải tất cả các nhãn động đều cần loại bỏ: `instance` giúp phân biệt nguồn khi scrape nhiều replica. Thay vào đó, hãy quyết định **nhãn nào phải tồn tại để debug**, và **nhãn nào chỉ nên có trong logs/traces**, đồng thời theo dõi số series phát sinh mỗi lần rollout.

## 10. Tính cả relabeling, rules và hệ thống lưu trữ bên ngoài

Danh tính series lưu trong TSDB được quyết định sau những bước liên quan:

```mermaid
flowchart LR
    A["Instrumentation<br/>nhãn ứng dụng"] --> C["HTTP /metrics"]
    B["Discovery + relabel_configs<br/>nhãn target"] --> D["Scrape"]
    C --> D
    D --> E["metric_relabel_configs<br/>lọc hoặc đổi nhãn mẫu"]
    E --> F["Local TSDB"]
    F --> G["PromQL + recording rules"]
    G -->|series kết quả| F
    F --> H["remote_write tùy chọn"]
```

- **`relabel_configs`** xử lý target *trước scrape*: nếu bỏ cả target, các series của target đó không được scrape. Nhãn target thêm tại đây có thể tăng số danh tính phân biệt giữa các target.
- **`metric_relabel_configs`** xử lý samples sau scrape, trước khi ghi: có thể **drop series không cần thiết**, nhờ đó giảm số series được lưu, nhưng không giảm số mẫu đã được exporter tạo và gửi qua HTTP cho lượt scrape đó.
- **Không được xóa nhãn phân biệt rồi kỳ vọng Prometheus tự cộng giá trị.** Hai series với nhãn khác nhau bị ép thành cùng một danh tính có thể sinh **mẫu trùng tại cùng timestamp** hoặc lỗi ingest. Muốn gộp sử dụng `sum by (...)` trong PromQL hoặc thay đổi instrumentation tại nguồn.
- **Recording rules** tạo **series mới** từ kết quả biểu thức. Ví dụ rule `job:checkout_http_requests:rate5m` với nhãn `job` tạo thêm một series cho mỗi job hợp lệ, chứ không tự xóa những Counter gốc.
- **`external_labels`** chủ yếu bổ sung nhãn khi Prometheus giao tiếp với hệ thống bên ngoài (ví dụ remote write/Alertmanager) và không mặc định làm tăng số series trong TSDB cục bộ. Khi ước lượng **backend từ xa**, cần xét nhãn và khả năng trùng lặp/dedup của backend riêng.

Trong kiến trúc có federation, remote write hoặc nhiều Prometheus scrape cùng nguồn, phải phân biệt **“số series trong mỗi TSDB”** với **“số series mà kho lưu trữ tập trung nhìn thấy”**. Một backend nhận dữ liệu từ hai Prometheus có nhãn nguồn khác nhau có thể thấy hai danh tính dù cùng giám sát một target.

## 11. Chọn mức chi tiết nhãn để giảm cardinality mà vẫn trả lời được câu hỏi

Với API, hãy chọn label theo **các chiều thực sự cần lọc, tổng hợp hoặc cảnh báo**:

| Mong muốn | Thiết kế có thể dùng | Thiết kế cần tránh |
| --- | --- | --- |
| Tỷ lệ lỗi theo route | `route="/orders/:id"` và `code="500"` | `route="/orders/87123"` |
| Throughput theo method | `method="POST"` | Tạo một tên metric mới cho mỗi URL thực |
| Độ trễ p95 theo route | Histogram với `route` dạng template | Gắn `request_id` lên histogram |
| Theo dõi nhóm triển khai | `environment`, `cluster`, `service` | Nhãn commit SHA trên tất cả series khi không cần phân biệt mỗi build |
| Tra cứu request lỗi cụ thể | Dùng trace/log có request ID | Đưa request ID vào metric labels |
| SLO ≤ 300 ms | Classic histogram có bucket `le="0.3"` | Tạo quá nhiều bucket không phục vụ phân tích |

Một số biện pháp:

1. **Chuẩn hóa route** thành template ổn định; không đưa ID giao dịch hoặc giá trị truy vấn HTTP vào nhãn.
2. **Hạn chế số chiều ở histogram**; mỗi chiều bổ sung bị nhân với số bucket nếu dùng classic histogram.
3. **Đếm tổ hợp hợp lệ thay cho tích các giá trị đơn lẻ** để không ước tính sai khi các chiều phụ thuộc nhau.
4. **Kiểm soát nguồn metrics** và ranh giới nhãn; nếu nhiều nhãn có giá trị không giới hạn, phải thay đổi instrumentation hoặc thiết kế vận hành.
5. **Thử tải và quan sát TSDB thực** để điều chỉnh ngân sách số series, tốc độ sample và retention.

Prometheus có tham số `sample_limit` trong `scrape_configs` để giới hạn số mẫu sau metric relabeling của một scrape; vượt giới hạn có thể làm **toàn bộ scrape bị đánh dấu thất bại**, vì vậy đây là cơ chế bảo vệ, không phải phép giảm cardinality tự động:

```yaml
scrape_configs:
  - job_name: checkout-api
    scrape_interval: 15s
    sample_limit: 5000  # ví dụ giới hạn cần đánh giá theo tải thực
    static_configs:
      - targets: ["checkout-1:8080", "checkout-2:8080"]
```

Không đặt `sample_limit: 5000` ở mọi nơi theo thói quen. Nếu một target bình thường có 6.000 mẫu, giới hạn đó khiến việc giám sát target **thất bại**. Cần đo `scrape_samples_post_metric_relabeling`, tính cả tăng trưởng dự kiến và đặt cảnh báo/ngưỡng cho đúng.

## 12. Quy trình ước tính và theo dõi trước khi đưa metric vào production

### Bước 1 — Lập bảng danh tính metric

Với mỗi metric, ghi rõ:

| Thuộc tính | Ví dụ |
| --- | --- |
| Tên metric | `checkout_http_requests_total` |
| Loại metric | Counter |
| Đơn vị, ngữ nghĩa | Số request đã hoàn tất kể từ lần reset |
| Nhãn được khai báo | `method`, `route`, `code` |
| Nhãn từ target | `job`, `instance`, `cluster` |
| Tập tổ hợp hợp lệ | 10 bộ ba theo bảng route/method/code |
| Số target, độ phủ | 6 target; giả định đủ 10 bộ ba mỗi target |
| Dự báo series | 60 |
| Chu kỳ scrape | 15 giây |

### Bước 2 — Đếm các bộ giá trị hợp lệ theo nghiệp vụ

Đối với bộ nhãn `(method,route,code)`, liệt kê từng cặp method/route và mã phản hồi có thể phát sinh. Nếu cần tự động hóa, dùng log/test traffic hoặc schema của ứng dụng để lập danh sách **distinct tuples**; không coi tích `distinct(method) × distinct(route) × distinct(code)` là số series thực.

### Bước 3 — Nhân theo độ phủ từng target

Nếu có sharding, ghi số tổ hợp từng target. Nếu tất cả replica cùng export đầy đủ, nhân số target. Đảm bảo nhãn target phân biệt đủ để mỗi nguồn có danh tính riêng trong TSDB.

### Bước 4 — Cộng hệ số của từng loại metric

Với classic histogram, đếm số bucket hữu hạn + `+Inf` + `_sum` + `_count`. Với summary, đếm các quantile thực sự được client xuất. Với native histogram, xem cả trường hợp xuất song song classic.

### Bước 5 — Dự báo ingestion và tăng trưởng

Ước tính `samples/s ≈ tổng series được scrape / scrape_interval`, đồng thời tính các kịch bản scale-out, thêm route, thêm label và tăng tần suất scrape. Dự báo số mẫu chỉ là đầu vào cho việc **đo** RAM, WAL, disk, query latency và remote-write load.

### Bước 6 — Đo, so sánh, cập nhật dự báo

Khi chạy staging hoặc production, đối chiếu `count()`, `count by (...)`, `scrape_samples_*`, `scrape_series_added` và `prometheus_tsdb_head_series`. Nếu có chênh lệch lớn, kiểm tra các tổ hợp thực tế bị bỏ sót, labels do target thêm, rule tạo series mới và churn.

## 13. Bài tập tính toán

### Bài tập A — Nhãn có phụ thuộc

Một worker có hai job type:

- `email` chỉ có trạng thái `success`, `retry`.
- `payment` có trạng thái `success`, `retry`, `failed`.

Mỗi job type có metric `worker_jobs_total{type,status}` trên **4 instance**, và mỗi tổ hợp đã được xuất.

**Hỏi:** Có bao nhiêu series? Nếu nhân 2 type × 3 status × 4 instance có đúng không?

**Đáp án:** `2 + 3 = 5` tổ hợp hợp lệ mỗi instance; `5 × 4 = 20` series. Phép nhân ngây thơ trả `24` vì đếm tổ hợp `email,failed` không tồn tại.

### Bài tập B — Histogram và mẫu mỗi ngày

Một API có **6 tổ hợp (method,route)** hợp lệ, **3 instance**, classic histogram với **7 bucket hữu hạn**, scrape mỗi 30 giây. Giả định tất cả series được xuất liên tục.

**Hỏi:** Có bao nhiêu series histogram? Bao nhiêu mẫu/ngày cho metric histogram này?

**Đáp án:**

```text
Mỗi tổ hợp: 7 bucket hữu hạn + 1 +Inf + 1 sum + 1 count = 10 series
Số series: 6 × 3 × 10 = 180
Scrape/ngày/target: 86.400 / 30 = 2.880
Số mẫu/ngày: 180 × 2.880 = 518.400
```

### Bài tập C — Cardinality khi thêm nhãn tenant

Metric hiện có 60 series ở cả fleet. Nhóm định thêm `tenant_id`, có 2.000 tenant; giả sử **mọi tenant đều xuất hiện trên mỗi tổ hợp cũ**.

**Hỏi:** Trần số series mới là bao nhiêu và có nên thêm nhãn này?

**Đáp án:** `60 × 2.000 = 120.000 series` cho riêng metric này trong giả định độ phủ đầy đủ; trên thực tế số tổ hợp có thể ít hơn. Mức tăng vẫn rất lớn so với 60 series, nên chỉ xem xét khi có yêu cầu rõ ràng cần tổng hợp/alert theo tenant, đã đo độ phủ và có khả năng chịu tải. Thông tin chi tiết từng tenant có thể phù hợp với hệ thống phân tích dữ liệu nghiệp vụ hơn.

### Bài tập D — Chênh lệch giữa series và samples

Một dịch vụ có 2.000 series ổn định, scrape 10 giây. Không sinh series mới trong một giờ.

**Hỏi:** Sau một giờ có bao nhiêu danh tính series, và ước tính bao nhiêu sample?

**Đáp án:** Vẫn **2.000 danh tính series**. Số mẫu khoảng `2.000 × (3.600/10) = 720.000` nếu tất cả series được xuất ở mọi lần scrape thành công. Series count không phải tổng sample.

## 14. Checklist khi review thiết kế metric

1. Đã biết **tập nhãn cuối cùng trong TSDB** gồm cả nhãn ứng dụng và nhãn target chưa?
2. Đã liệt kê các tổ hợp **hợp lệ** theo route/method/status thay vì nhân vô điều kiện chưa?
3. Có nhãn **phụ thuộc thứ bậc** (cluster/instance/namespace) hoặc sharding không đồng đều không?
4. Đã nhân đúng **số series thành phần** của classic histogram hoặc summary chưa?
5. Đã tính cả **Counter/Gauge/info metrics**, scrape metadata và recording rules chưa?
6. Đã ước tính **samples/s** theo scrape interval và kịch bản scale-out chưa?
7. Có nhãn biến thiên cao, sinh theo mỗi request/tenant/pod và gây **series churn** không?
8. Đã phân biệt **series chưa từng tồn tại, series stale, series head** và series hiện được PromQL trả về chưa?
9. Đã đo bằng `count by(...)`, `scrape_samples_*` và thống kê TSDB trước khi chốt ngân sách chưa?
10. Đã thử thay đổi nhãn, thêm route, đổi instance và retention để xem **biên tăng trưởng** chưa?

Điểm quan trọng nhất: **số series là số danh tính thực sự được xuất/lưu**, chứ không phải số giá trị nhãn riêng lẻ. Hãy tính theo **tổ hợp hợp lệ trên từng target**, cộng số series mà loại metric sinh ra, rồi đo lại trên Prometheus. Cách làm này giúp thiết kế nhãn phục vụ đúng truy vấn PromQL và Grafana, đồng thời dự báo hiệu năng, cardinality và chi phí TSDB có cơ sở.

### Tài liệu chính thức tham khảo

- [Prometheus – Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus – Instrumentation](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus – PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/)
