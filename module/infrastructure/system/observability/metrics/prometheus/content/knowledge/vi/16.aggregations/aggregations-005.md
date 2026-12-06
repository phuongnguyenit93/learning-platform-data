# quantile trên các mẫu hiện thời và khác biệt với phân vị độ trễ

## 1. Tại sao cùng là p95 nhưng có thể đo hai thứ hoàn toàn khác?

Trong Prometheus, một truy vấn chứa số `0.95` chưa chắc đo **p95 latency**. Xét một service Java/Spring Boot có 10 Pod. Bạn muốn biết 95% HTTP request hoàn thành trong bao lâu và thấy câu lệnh:

~~~promql
quantile(0.95, http_server_requests_seconds_count)
~~~

Truy vấn có thể chạy được, nhưng nó đang lấy phân vị **giữa các giá trị counter đếm request của nhiều time series hiện thời**. Kết quả có đơn vị *request tích lũy*, không phải giây và không thể là p95 thời gian xử lý.

Ngay cả khi mỗi Pod đã xuất một metric chứa p95 riêng, phép tính `quantile(0.95, per_pod_latency_p95)` vẫn chỉ lấy **phân vị của tập p95 giữa các Pod**, không phải p95 của **tất cả request**: các Pod có lưu lượng khác nhau nhưng mỗi Pod chỉ đóng góp một giá trị.

Bài thuộc chương **Phép tổng hợp** của module `OBSERVABILITY_METRICS_PROMETHEUS`, trong lộ trình vận hành Prometheus từ scrape, discovery, relabeling, PromQL, thiết kế nhãn đến recording/alerting rules, lưu trữ TSDB, Grafana và tối ưu cardinality.

Ba phép toán cần tách bạch:

| Phép tính | Tập giá trị được xếp hạng | Câu hỏi điển hình |
| --- | --- | --- |
| `quantile(φ, v)` | Những **float samples trong instant vector** ở một thời điểm đánh giá | P95 số request đang xử lý **giữa các Pod** hiện giờ? |
| `quantile_over_time(φ, range-vector)` | Các sample theo thời gian **trong từng series** | P95 giá trị load của mỗi node trong một giờ? |
| `histogram_quantile(φ, ...)` | Các **quan sát** được histogram ghi theo bucket/phân phối | P95 độ trễ **của tất cả HTTP request** trong 5 phút? |

### Mục tiêu học tập

1. Giải thích toán tử aggregation `quantile` và kiểu đầu vào instant vector.
2. Tính median, p90, p95 trên một tập float bằng cách sắp xếp và nội suy.
3. Sử dụng `by(...)` và `without(...)` để chọn đúng các nhãn nhóm.
4. Phân biệt trục **nhiều series tại một mốc** và trục **nhiều mẫu của một series trong khoảng thời gian**.
5. Viết đúng p95 latency HTTP từ classic/native histogram.
6. Hiểu tại sao không lấy trung bình hoặc phân vị lại các p95 Summary theo Pod.
7. Xử lý dữ liệu thiếu, số mẫu nhỏ, `NaN` và native histogram sample.
8. Thiết kế dashboard, recording rules, alerting rules và kiểm tra cardinality theo đúng đơn vị.

## 2. Instant vector: mỗi chuỗi đóng góp một sample

Giả sử lúc 10:00 có các gauge:

~~~text
http_inflight_requests{service="checkout",instance="pod-a"} 10
http_inflight_requests{service="checkout",instance="pod-b"} 20
http_inflight_requests{service="checkout",instance="pod-c"} 30
http_inflight_requests{service="checkout",instance="pod-d"} 40
http_inflight_requests{service="checkout",instance="pod-e"} 200
~~~

Đây là năm **float samples** của năm series khác nhau tại một *evaluation time*. Metric `http_inflight_requests` có ý nghĩa là số request đang xử lý ở mỗi Pod.

Khi PromQL đánh giá:

~~~promql
quantile(0.95, http_inflight_requests{service="checkout"})
~~~

nó lấy **năm giá trị 10, 20, 30, 40, 200**, không đọc tất cả request đã diễn ra trong ngày và không đọc nhiều lần scrape trước.

Sơ đồ tư duy:

~~~mermaid
flowchart TB
    A["Instant vector tại T: 5 Pod<br/>mỗi Pod một float sample"] --> B["quantile(0.95, v)"]
    B --> C["P95 giữa 5 số in-flight hiện tại"]
    D["Hàng nghìn duration của từng request<br/>trong cửa sổ 5 phút"] --> E["Classic / native histogram"]
    E --> F["rate rồi sum theo service"]
    F --> G["histogram_quantile(0.95, ...)"]
    G --> H["P95 request latency của toàn service"]
~~~

**Đơn vị của đầu vào quyết định đơn vị đầu ra:** nếu các samples là request in-flight, kết quả có đơn vị số request đang xử lý/Pod, không phải giây latency.

## 3. Cú pháp toán tử tổng hợp `quantile`

### 3.1. Cách viết

~~~promql
# P95 qua tất cả mẫu float hiện diện của metric.
quantile(0.95, http_inflight_requests)

# P95 riêng cho từng dịch vụ.
quantile by (service) (
  0.95,
  http_inflight_requests
)

# P95 riêng theo cluster và service.
quantile by (cluster, service) (
  0.95,
  http_inflight_requests
)

# Bỏ instance và pod khỏi khóa nhóm, giữ các nhãn còn lại.
quantile without (instance, pod) (
  0.95,
  http_inflight_requests
)
~~~

Trong đó `φ` (phi) là tỷ lệ phân vị thường từ 0 tới 1; `v` là instant vector. Mỗi nhóm được xác định bởi `by`/`without` tạo ra một mẫu kết quả.

| φ | Cách gọi | Ý nghĩa đối với các giá trị của nhóm |
| ---: | --- | --- |
| 0 | `quantile(0, v)` | Giá trị nhỏ nhất |
| 0.5 | `quantile(0.5, v)` | Trung vị |
| 0.9 | `quantile(0.9, v)` | P90 |
| 0.95 | `quantile(0.95, v)` | P95 |
| 0.99 | `quantile(0.99, v)` | P99 |
| 1 | `quantile(1, v)` | Giá trị lớn nhất |

### 3.2. Tính tay median và p95

Với năm số đã sắp xếp:

~~~text
10, 20, 30, 40, 200
~~~

Cách Prometheus nội suy trên các float samples dùng vị trí:

~~~text
rank = φ × (N - 1)
N = số sample float trong nhóm
~~~

Với `N=5` và `φ=0.5`, rank bằng 2 (đếm từ 0), nên trung vị là **30**.

Với `φ=0.95`, rank bằng 3,8, nằm giữa phần tử vị trí 3 là **40** và vị trí 4 là **200**:

~~~text
p95 = 40 + 0,8 × (200 - 40) = 168
~~~

Vậy:

~~~promql
quantile(0.5, http_inflight_requests{service="checkout"})
# => 30

quantile(0.95, http_inflight_requests{service="checkout"})
# => 168
~~~

Các giá trị sau dấu `# =>` là **kết quả giả định theo bộ dữ liệu trên**, không phải kết quả thực tế lấy từ cluster.

**Diễn giải đúng:** p95 số request đang xử lý **giữa các Pod** trong bộ dữ liệu là 168. Không được viết “95% request hoàn thành dưới 168ms” vì đây không phải phép đo latency.

### 3.3. Đối chiếu `sum`, `avg`, `max` và `quantile`

| Phép tổng hợp | Kết quả trên 10,20,30,40,200 | Câu hỏi |
| --- | ---: | --- |
| `sum(v)` | 300 | Tổng bao nhiêu request đang xử lý? |
| `avg(v)` | 60 | Trung bình in-flight/Pod bao nhiêu? |
| `max(v)` | 200 | Pod cao nhất đang xử lý bao nhiêu? |
| `quantile(0.5,v)` | 30 | Trung vị tải giữa các Pod? |
| `quantile(0.95,v)` | 168 | P95 tải giữa các Pod? |

Mỗi phép toán có mục đích. Dùng `quantile` để mô tả mức tải của nhiều instance, `max`/`topk` để tìm instance nổi bật, và `sum` khi mục tiêu là tổng tải.

## 4. `by` và `without` thay đổi ý nghĩa của phân vị

### 4.1. Nhóm theo service

Giả sử dữ liệu có hai dịch vụ:

~~~text
http_inflight_requests{cluster="prod",service="checkout",instance="a"} 10
http_inflight_requests{cluster="prod",service="checkout",instance="b"} 20
http_inflight_requests{cluster="prod",service="checkout",instance="c"} 30
http_inflight_requests{cluster="prod",service="payment",instance="p1"} 3
http_inflight_requests{cluster="prod",service="payment",instance="p2"} 7
http_inflight_requests{cluster="prod",service="payment",instance="p3"} 11
~~~

Truy vấn:

~~~promql
quantile(0.95, http_inflight_requests{cluster="prod"})
~~~

gộp cả checkout và payment vào **một nhóm**, tạo một phân vị qua cả sáu sample.

Nếu muốn hai kết quả:

~~~promql
quantile by (service) (
  0.95,
  http_inflight_requests{cluster="prod"}
)
~~~

Nếu có nhiều cluster:

~~~promql
quantile by (cluster, service) (
  0.95,
  http_inflight_requests
)
~~~

Dùng `cluster` tránh trộn hai hệ thống khác nhau có cùng tên service.

### 4.2. `without(instance)` không phải luôn tương đương `by(service)`

`without(instance)` bỏ một nhãn khỏi khóa nhóm, **giữ tất cả các nhãn khác** như `cluster`, `namespace`, `version`, `uri` hay `pod` nếu chúng tồn tại.

Một nhãn `version` khác nhau có thể tạo p95 riêng theo phiên bản; một nhãn `uri` chứa ID có thể tạo vô số nhóm. Nếu cần chính xác một p95 cho mỗi service/cluster, ưu tiên:

~~~promql
quantile by (cluster, service) (
  0.95,
  http_inflight_requests
)
~~~

Lưu ý: kết quả aggregation không giữ các nhãn Pod riêng biệt khi đã gộp theo service. Nếu muốn biết **Pod nào** có tải cao nhất, dùng `topk(5,http_inflight_requests)` hoặc xem từng series trước aggregation.

## 5. Tính trên mẫu hiện thời, không tự nhìn lại 5 phút

### 5.1. Instant query và range query

Ở một instant query tại T=10:00:

~~~promql
quantile by (service) (
  0.95,
  node_load1
)
~~~

mỗi node đóng góp **một sample hiện thời**. Trong một range query, ví dụ Grafana “Last 6 hours”, Prometheus đánh giá lại cùng biểu thức tại từng bước:

~~~text
09:00: quantile giữa các node tại bước 09:00
09:01: quantile giữa các node tại bước 09:01
09:02: quantile giữa các node tại bước 09:02
...
10:00: quantile giữa các node tại bước 10:00
~~~

Một đường graph p95 across-nodes theo thời gian **không phải** p95 của tất cả giá trị node_load1 trong sáu giờ.

Instant selector dùng sample gần nhất đủ hợp lệ theo lookback/staleness; các Pod không có sample tại bước T bị loại. Điều này có thể làm p95 giảm giả khi chính Pod tải cao mất telemetry.

### 5.2. Counter tích lũy phải qua `rate()`

Sai về **ý nghĩa** nếu muốn throughput:

~~~promql
quantile(0.95, http_requests_total)
~~~

Counter tích lũy khác nhau theo tuổi tiến trình, reset và tổng traffic lâu dài; p95 của counter không phải p95 tốc độ request hay p95 latency.

Muốn p95 **throughput của các instance** trong một service:

~~~promql
quantile by (service) (
  0.95,
  sum by (service, instance) (
    rate(http_requests_total[5m])
  )
)
~~~

Tại sao có `sum by(service,instance)`? Nếu `http_requests_total` còn các nhãn `status`, `method`, `uri`, thì `rate(...)` có thể tạo nhiều sample cho cùng instance. Cần gộp chúng thành **một giá trị request/s trên mỗi instance** trước khi lấy phân vị giữa các instance.

Sau query, kết quả có đơn vị **request/s của các instance**, không phải giây latency.

## 6. `quantile_over_time()`: trục thời gian của từng series

### 6.1. Cú pháp và ngữ nghĩa

~~~promql
quantile_over_time(
  0.95,
  node_load1{job="node"}[1h]
)
~~~

Hàm nhận một **range vector** chứa các mẫu theo thời gian. Mỗi node có chuỗi riêng và kết quả thường là **một sample cho mỗi node**: phân vị 95 của các mẫu load trong một giờ.

| Câu hỏi | Query |
| --- | --- |
| P95 load **giữa tất cả node hiện tại**? | `quantile(0.95,node_load1)` |
| P95 load **giữa node trong từng cluster hiện tại**? | `quantile by(cluster)(0.95,node_load1)` |
| P95 load **theo thời gian trên từng node** trong 1h? | `quantile_over_time(0.95,node_load1[1h])` |
| P95 của **những p95 theo thời gian** qua các node? | `quantile(0.95,quantile_over_time(0.95,node_load1[1h]))` |

Biểu thức cuối là **phân vị của các kết quả phân vị**, không phải phân vị gộp của tất cả mẫu.

### 6.2. Ví dụ tính tay

Cho năm mẫu gauge của node A:

~~~text
09:10  node_load1=0.1
09:20  node_load1=0.2
09:30  node_load1=0.3
09:40  node_load1=0.4
09:50  node_load1=2.0
~~~

Tại 10:00:

~~~promql
quantile_over_time(0.5, node_load1{instance="node-a"}[1h])
# => 0.3
~~~

Và:

~~~promql
quantile_over_time(0.95, node_load1{instance="node-a"}[1h])
# => 0.4 + 0.8 × (2.0 - 0.4) = 1.68
~~~

Đây là phân vị các **giá trị load đã scrape**, không phải p95 thời gian xử lý request trên node A.

### 6.3. Scrape không đều và subquery

`quantile_over_time` lấy phân vị **theo mẫu**, không tự cân trọng số theo thời lượng giữa hai mẫu. Nếu nửa giờ đầu có 120 lần scrape, nửa giờ sau có 30 lần, phần đầu góp số sample gấp bốn. Vì vậy không nên mặc định kết quả là “95% thời gian” nếu tần suất lấy mẫu thay đổi.

Muốn phân vị theo thời gian của các giá trị `rate(...)`:

~~~promql
quantile_over_time(
  0.95,
  (rate(http_requests_total[5m]))[1h:1m]
)
~~~

Subquery `[1h:1m]` đánh giá rate mỗi phút trong một giờ, sau đó lấy phân vị các giá trị **throughput theo bước**. Không đồng nghĩa p95 latency của request.

## 7. P95 **độ trễ request** phải dựa trên phân phối quan sát

Giả sử 5 phút gần đây ứng dụng xử lý 10.000 request. P95 latency có nghĩa là khoảng **95% request hoàn thành trong một khoảng thời gian không vượt quá ngưỡng p95**.

Các request đều là đối tượng quan sát; một Pod xử lý 9.990 request phải có trọng số áp đảo một Pod chỉ xử lý 10 request. Việc sử dụng `quantile(...)` trên một giá trị mỗi Pod khiến hai Pod có trọng số ngang nhau, bất kể lưu lượng.

### 7.1. Classic histogram lưu gì?

Một classic histogram `http_request_duration_seconds` có dạng:

~~~text
http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.1"} ...
http_request_duration_seconds_bucket{service="checkout",instance="a",le="0.3"} ...
http_request_duration_seconds_bucket{service="checkout",instance="a",le="1"} ...
http_request_duration_seconds_bucket{service="checkout",instance="a",le="+Inf"} ...

http_request_duration_seconds_sum{service="checkout",instance="a"} ...
http_request_duration_seconds_count{service="checkout",instance="a"} ...
~~~

Các dấu `...` là **ký hiệu rút gọn**, không phải nội dung exposition có thể dán trực tiếp vào endpoint.

- `_bucket{le="0.1"}`: counter đếm số request có duration **≤0,1 giây**.
- `_bucket{le="0.3"}`: counter đếm số request có duration **≤0,3 giây**.
- `_bucket{le="+Inf"}`: counter đếm **tất cả request** đã quan sát.
- `_sum`: tổng duration tích lũy.
- `_count`: tổng số quan sát tích lũy.

Bucket **cumulative**, không phải các sample duration gốc. Không dùng `quantile(0.95, ..._bucket)` để tính p95 latency.

### 7.2. Truy vấn đúng: classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Các bước:

1. `rate(..._bucket[5m])` tính tốc độ tăng **counter bucket** theo từng series/instance, xử lý reset sau restart.
2. `sum by(service,le)` cộng các bucket tương ứng trên mọi instance, giữ `le` để biết ranh giới bucket.
3. `histogram_quantile(0.95,...)` ước lượng p95 **trên phân phối đã gộp** của các request trong cửa sổ.

Kết quả có **đơn vị giây**. Với Spring Boot/Micrometer, metric có thể mang tên `http_server_requests_seconds_bucket`; cần xem `/actuator/prometheus` trước khi thay vào query.

### 7.3. P95 theo route HTTP

Khi có nhãn `uri` đã chuẩn hóa theo route template:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, uri, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout",
      uri!=""
    }[5m])
  )
)
~~~

Kết quả là một p95 duration cho mỗi `service,uri`. Không dùng `uri="/orders/12345"` làm nhãn nếu mỗi request có ID khác nhau: số buckets × số route sẽ gây cardinality rất lớn. Ưu tiên `uri="/orders/{orderId}"`.

### 7.4. `rate` phải đứng trước `sum`, và phải giữ `le`

Sai nếu lấy phân vị của **counter tích lũy từ lúc process chạy**:

~~~promql
# Sai mục đích khi muốn p95 trong 5 phút:
histogram_quantile(
  0.95,
  sum by (service, le) (
    http_request_duration_seconds_bucket
  )
)
~~~

Cũng sai cấu trúc cho classic histogram nếu bỏ `le`:

~~~promql
# Sai: mất ranh giới bucket.
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Đối với counter, **rate trước rồi sum** giúp Prometheus phát hiện reset riêng của mỗi instance. Nếu cộng counter trước khi tính rate, reset có thể bị che khuất bởi các instance khác.

## 8. Native histogram: cùng mục tiêu, cách gộp khác

Native histogram lưu phân phối các quan sát trong **histogram samples**, thay vì nhiều float series `_bucket`.

Với native histogram tên `http_request_duration_seconds`:

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

| Đặc điểm | Classic histogram | Native histogram |
| --- | --- | --- |
| Dữ liệu đầu vào `histogram_quantile` | Float samples của `_bucket` | Histogram samples |
| Ví dụ metric | `http_request_duration_seconds_bucket` | `http_request_duration_seconds` |
| Giữ `le` khi aggregate? | **Có**: `sum by(service,le)` | **Không**: `sum by(service)` |
| Kết quả | Ước lượng phân vị request duration | Ước lượng phân vị request duration |
| Chi phí/độ chính xác | Tùy bucket boundaries và số series | Tùy bucket schema, hỗ trợ ingest/transport |

Không dùng:

~~~promql
quantile(0.95, http_request_duration_seconds)
~~~

để tính trực tiếp từ native histogram samples. Toán tử `quantile` chỉ xử lý **float samples**, bỏ qua histogram samples và có thể kèm info-level annotation. Cần dùng `histogram_quantile()` với dữ liệu phân phối đúng kiểu.

Native histogram schemas khác nhau có thể được Prometheus chuyển về bố cục tương thích; khi không thể ghép, kết quả có thể bị loại kèm annotation. Kiểm tra thông báo query thay vì âm thầm chấp nhận No data.

## 9. Tại sao p95 per-Pod không gộp được thành p95 toàn dịch vụ?

### 9.1. Ví dụ hai Pod với trọng số rất khác

| Pod | Request trong 5 phút | Duration thực của các request | P95 trên Pod |
| --- | ---: | --- | ---: |
| A | 10.000 | Mọi request 0,1 giây | 0,1 giây |
| B | 10 | Mọi request 1,0 giây | 1,0 giây |

Giả sử ứng dụng đã xuất:

~~~text
request_latency_p95_seconds{service="checkout",instance="A"} 0.1
request_latency_p95_seconds{service="checkout",instance="B"} 1.0
~~~

Khi chạy:

~~~promql
quantile by (service) (
  0.95,
  request_latency_p95_seconds
)
~~~

Prometheus lấy p95 của **hai số 0,1 và 1,0**:

~~~text
0.1 + 0.95 × (1.0 - 0.1) = 0.955 giây
~~~

Đây là **p95 của hai giá trị p95 per-Pod**, không phải p95 của 10.010 request.

Ở phân phối request thật, **10.000/10.010 ≈99,9% request** có duration 0,1 giây. Vì thế p95 toàn dịch vụ trong ví dụ là **0,1 giây**, chứ không phải 0,955 giây.

### 9.2. Lấy trung bình p95 cũng sai

~~~promql
avg by (service) (request_latency_p95_seconds)
~~~

cho `(0.1+1.0)/2=0.55` giây — vẫn không phải p95 toàn dịch vụ.

Ngay cả khi hai Pod có cùng số request, **chỉ biết p95 mỗi Pod không đủ** để tái tạo p95 của hợp phân phối. Một vài phân vị tính trước không giữ đầy đủ cấu trúc phân phối.

### 9.3. Summary quantile

Summary có thể xuất:

~~~text
rpc_request_duration_seconds{quantile="0.5",instance="a"} 0.09
rpc_request_duration_seconds{quantile="0.95",instance="a"} 0.20
rpc_request_duration_seconds{quantile="0.95",instance="b"} 0.80
~~~

Các phân vị này được client tính trước, có thể có cửa sổ và thuật toán riêng. Hai truy vấn sau **không** cho p95 latency của toàn service:

~~~promql
avg by (service) (
  rpc_request_duration_seconds{quantile="0.95"}
)

quantile by (service) (
  0.95,
  rpc_request_duration_seconds{quantile="0.95"}
)
~~~

Tuy nhiên nếu Summary xuất `_sum` và `_count` thì hai counter có thể tính **mean duration** bằng:

~~~promql
sum by (service) (
  rate(rpc_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(rpc_request_duration_seconds_count[5m])
)
~~~

Mean không phải p95. Muốn p95 request toàn dịch vụ, ưu tiên histogram hoặc cơ chế lưu phân phối đủ để tổng hợp.

## 10. Tính p95 từ bucket với ví dụ số

Giả sử sau khi gộp mọi Pod của checkout, bucket counts trong một cửa sổ tương đương:

| Ranh giới `le` | Số request có duration ≤ le |
| --- | ---: |
| 0,1 giây | 800 |
| 0,3 giây | 950 |
| 1,0 giây | 990 |
| +Inf | 1.000 |

Tổng 1.000 request, vị trí p95 là quan sát thứ **950**. Bucket `le="0.3"` chứa 950 quan sát tính lũy, vì vậy phân vị 95 ước lượng nằm tại ranh giới khoảng **0,3 giây**.

Khi phân vị nằm giữa hai ranh giới, classic histogram **nội suy tuyến tính trong bucket**. Nó không biết duration chính xác của từng request, nên con số p95 là **ước lượng phụ thuộc cách chọn bucket**.

- Bucket quá rộng: p95 có thể kém chính xác.
- Bucket quá nhiều: tăng series và chi phí ingest/query.
- Nên chọn ranh giới quanh **ngưỡng SLO quan trọng**, ví dụ 0,1s, 0,3s, 0,5s hoặc 1s tùy hệ thống.
- Classic histogram cần bucket cao nhất `le="+Inf"`.

Nếu SLO yêu cầu ít nhất 95% request có duration ≤300ms và có đúng bucket `le="0.3"`, có thể đo **tỷ lệ thỏa ngưỡng** trực tiếp:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
~~~

Truy vấn này khác với p95: nó trả tỷ lệ quan sát ≤0,3 giây. Nếu không instrument bucket có ranh giới 0,3 giây, đừng dùng selector này rồi giả định kết quả chính xác.

## 11. NaN, dữ liệu thiếu và tập mẫu nhỏ

### 11.1. Histogram samples bị bỏ qua bởi `quantile`

Toán tử tổng hợp `quantile` làm việc với **float samples**. Native histogram samples trong input vector được bỏ qua, thường kèm info-level annotation. Nếu bạn thấy kết quả ít nhóm hơn dự kiến, kiểm tra **kiểu dữ liệu mẫu** bên cạnh nhãn và scrape.

Với phân phối latency histogram, dùng `histogram_quantile()` thay vì `quantile()`.

### 11.2. Hành vi của `NaN` và φ ngoài phạm vi

PromQL xem `NaN` như **giá trị nhỏ nhất** trong phép sắp xếp dùng cho aggregation `quantile`. Điều này có thể làm kết quả bất ngờ nếu có mẫu lỗi.

| φ | Hành vi |
| --- | --- |
| NaN | Kết quả NaN |
| Nhỏ hơn 0 | Kết quả `-Inf` |
| Lớn hơn 1 | Kết quả `+Inf` |
| Từ 0 đến 1 | Phân vị giữa các giá trị float |

Không nên coi các giá trị `-Inf/+Inf/NaN` là bình thường rồi âm thầm thay bằng 0. Chúng có thể phản ánh cấu hình hoặc dữ liệu đầu vào sai.

### 11.3. Một Pod tải cao biến mất làm p95 giảm giả

Bộ dữ liệu ban đầu có 10,20,30,40,200 → p95 **168**. Nếu Pod có giá trị 200 mất khỏi service discovery, các sample còn lại là 10,20,30,40.

Lúc này:

~~~text
rank = 0,95 × (4 - 1) = 2,85
p95 = 30 + 0,85 × (40 - 30) = 38,5
~~~

P95 giảm từ 168 xuống 38,5 dù Pod lỗi có thể **mất telemetry**, không phải hệ thống cải thiện.

Dashboard nên hiển thị song song:

~~~promql
quantile by (service) (0.95, http_inflight_requests)
~~~

~~~promql
count by (service) (http_inflight_requests)
~~~

và kiểm tra số Pod/targets kỳ vọng. Nếu metric có nhiều series trên mỗi instance, `count` trên metric đó **không trực tiếp bằng số Pod**; phải tính số danh tính instance riêng hoặc dùng một metric per-target phù hợp.

### 11.4. P95 trên hai hoặc ba samples rất nhạy với ngoại lệ

Với một Pod, `quantile(0.95, v)` trả đúng giá trị Pod đó. Với hai Pod, kết quả là nội suy giữa hai số. Cú pháp hợp lệ nhưng rất ít ý nghĩa thống kê nếu bạn đang tìm quy luật trên hàng trăm instance.

Một p95 latency từ histogram quan sát hàng nghìn request là phép đo **khác** vì số đối tượng quan sát là request, không phải số Pod.

## 12. Đưa vào dashboard Grafana và recording rules

### 12.1. Bốn panel có tên rõ ràng

| Panel | PromQL chính | Đơn vị |
| --- | --- | --- |
| “P95 in-flight **across Pods**” | `quantile by(service)(0.95,http_inflight_requests)` | Số request đang xử lý |
| “P95 throughput **per Pod**” | `quantile by(service)(0.95,sum by(service,instance)(rate(http_requests_total[5m])))` | req/s |
| “HTTP request latency **p95 / 5m**” | `histogram_quantile(0.95,sum by(service,le)(rate(http_server_requests_seconds_bucket[5m])))` | Giây, có thể hiển thị ms |
| “P95 node load **within 1h**” | `quantile_over_time(0.95,node_load1[1h])` | Load |

Trong Grafana, đặt unit nhất quán với metric. Nếu query trả giây nhưng panel chọn ms, hệ thống UI có thể hiển thị đổi đơn vị; không nhân 1000 hai lần. Chọn legend dựa trên nhãn còn lại sau aggregation.

**Quy trình kiểm tra:** chạy expression trong Prometheus ở dạng Table, đọc tên metric/nhãn/đơn vị, rồi mới thiết kế biểu đồ và tên panel. Một dashboard có chữ “p95” nhưng không nêu **p95 của điều gì** dễ gây hiểu nhầm.

### 12.2. Recording rules minh họa

~~~yaml
groups:
  - name: checkout-quantiles
    interval: 30s
    rules:
      - record: service:http_inflight_requests:quantile95
        expr: |
          quantile by (service) (
            0.95,
            http_inflight_requests{job="checkout"}
          )

      - record: service:http_request_duration_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(http_server_requests_seconds_bucket{
                job="checkout"
              }[5m])
            )
          )
~~~

Tên metric recording rule cần nói rõ **đơn vị và phép đo**. Cả hai đều là phân vị 95 nhưng cái đầu là số request in-flight across Pod, cái sau là request duration p95 của histogram.

Recording rules giúp giảm truy vấn lặp đắt đỏ nhưng tạo thêm series; chúng **không sửa cardinality** của những series raw vẫn bị scrape.

## 13. Alerting: ngưỡng latency và điều kiện đủ traffic

### 13.1. Cảnh báo p95 latency >500ms

~~~yaml
groups:
  - name: checkout-latency
    interval: 30s
    rules:
      - alert: CheckoutLatencyP95TooHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(http_server_requests_seconds_bucket{
                job="checkout"
              }[5m])
            )
          ) > 0.5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "P95 duration của {{ $labels.service }} vượt 500 ms"
          description: "P95 độ trễ ước lượng vượt 0,5 giây trong 10 phút."
~~~

Đây là **biểu thức lọc**: chỉ giữ các service có p95 vượt 0,5 giây. Tránh dùng `> bool 0.5` trực tiếp làm alert, vì sample có giá trị 0 vẫn hiện diện trong kết quả và có thể gây alert sai.

### 13.2. Chỉ xét khi traffic đủ lớn

Với service rất ít request, phân vị ước lượng có thể dao động mạnh. Có thể thêm một điều kiện minh họa:

~~~promql
(
  histogram_quantile(
    0.95,
    sum by (service, le) (
      rate(http_server_requests_seconds_bucket{job="checkout"}[5m])
    )
  ) > 0.5
)
and on(service)
(
  sum by (service) (
    rate(http_server_requests_seconds_count{job="checkout"}[5m])
  ) > 1
)
~~~

Vế phải yêu cầu traffic trung bình **hơn một request/s** trong 5 phút. Đây là ngưỡng minh họa; ngưỡng vận hành phải dựa trên SLO, lưu lượng thực và bucket design.

**Tín hiệu thiếu dữ liệu:** nếu histogram biến mất hẳn, biểu thức p95 không còn sample để so sánh. Cần alert scrape failure hoặc thiếu metric riêng, thay vì coi “không có p95 cao” là dịch vụ khỏe.

## 14. Histogram và chi phí cardinality

Với classic histogram, số series bucket xấp xỉ:

~~~text
số Pod × số route templates × số status × số method × số bucket
~~~

Ví dụ:

~~~text
12 Pods × 25 routes × 5 status × 4 methods × 12 bucket
= 72.000 bucket series
~~~

Chưa tính các series `_sum`, `_count` và các nhãn khác như region/cluster. Nếu `uri` chứa ID cụ thể của từng request thay vì route template, số route labels có thể tăng gần vô hạn, khiến chi phí TSDB, WAL, remote write và truy vấn tăng nhanh.

Nguyên tắc:

1. Chuẩn hóa `uri` thành route template, ví dụ `/orders/{orderId}`.
2. Chỉ bật histogram ở những meters/đường đo có giá trị SLI/SLO.
3. Chọn bucket boundaries tập trung quanh các ngưỡng cần báo cáo.
4. Không thêm nhãn `user_id`, `request_id`, giá trị URL hoặc UUID động.
5. Không kỳ vọng `quantile by(service)` làm biến mất chi phí ingest của source series.
6. Theo dõi `prometheus_tsdb_head_series`, query latency và remote write.
7. Giới hạn phạm vi truy vấn theo job/service/cluster và cân nhắc recording rules.

## 15. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| P95 latency đang dùng `quantile(..._count)` | Lấy phân vị các giá trị counter | Dùng histogram duration và `histogram_quantile` |
| P95 latency tính từ `avg(p95_by_pod)` | Phân vị riêng không gộp được | Gộp histogram trước khi tính phân vị |
| Dùng `quantile(0.95,p95_by_pod)` cho toàn service | Mỗi Pod có trọng số ngang nhau | Tính theo phân phối của mọi request |
| P95 throughput được gắn unit milliseconds | `rate(requests_total)` trả req/s | Sửa query hoặc tên/unit panel |
| `histogram_quantile` trả rỗng | Thiếu histogram, sai tên metric, sample/bucket lỗi | Xem `/metrics`/`/actuator/prometheus` |
| Classic histogram trả NaN | Thiếu bucket +Inf, không có quan sát hoặc ít bucket | Kiểm tra bucket schema và data |
| Bỏ nhãn `le` | `sum by(service)` đã gộp sai ranh giới | Dùng `sum by(service,le)` |
| P95 rất nhiễu | Traffic ít, cửa sổ ngắn, bucket thưa | Đặt traffic guard và hiệu chỉnh cửa sổ |
| P95 across Pod giảm đột ngột | Pod tải cao mất telemetry | Xem `up`, số nguồn và replicas expected |
| `quantile` không xử lý native histogram | Hàm chỉ dùng float samples | Dùng `histogram_quantile` trên native histogram |
| Phân vị lạ vì NaN | NaN được coi là nhỏ nhất trong quantile operator | Điều tra mẫu đầu vào và annotations |
| Hai cluster bị gộp | Thiếu `cluster` trong khóa `by` | Dùng `by(cluster,service)` |
| Quá nhiều đường panel | `uri`/instance/status vẫn còn trong output | Chọn lại grouping theo câu hỏi |
| Series histogram quá nhiều | Buckets × route × labels có cardinality lớn | Giới hạn buckets và nhãn từ ứng dụng |
| `quantile_over_time` được gọi là p95 latency | Nó tính theo scrape samples của mỗi series | Dùng histogram quan sát request |
| Alert không firing khi mất toàn bộ metric | Không có series để so sánh ngưỡng | Alert no-data/target missing riêng |
| Cộng counter trước khi rate | Không phát hiện reset từng instance | Dùng `rate()` rồi `sum()` |

## 16. Bài tập áp dụng có đáp án

### Bài 1 — Tính tay phân vị

Cho `work_queue_depth` trên năm instance có giá trị 10,20,30,40,200. Tính:

~~~promql
quantile(0.5, work_queue_depth)
quantile(0.95, work_queue_depth)
~~~

**Đáp án:** median=30, p95=168. Đơn vị vẫn là queue depth, không phải độ trễ.

### Bài 2 — Chọn trục thời gian

Muốn biết “phân vị 95 của các mẫu load trên node A trong một giờ”, nên chọn biểu thức nào?

A. `quantile(0.95,node_load1)`

B. `quantile_over_time(0.95,node_load1{instance="node-a"}[1h])`

**Đáp án:** B. A đo across nodes ở một mốc, B đo các mẫu trong cửa sổ của một node.

### Bài 3 — P95 duration toàn service

Metric classic histogram có nhãn `service,instance,le`, tên `http_request_duration_seconds_bucket`. Viết truy vấn p95 5 phút.

**Đáp án:**

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

### Bài 4 — Sai số của p95 per-Pod

Pod A xử lý 10.000 request, tất cả 0,1s; Pod B xử lý 10 request, tất cả 1s. Hãy phân biệt:
- P95 của hai giá trị p95 Pod là bao nhiêu?
- P95 của 10.010 request là bao nhiêu?

**Đáp án:** với nội suy hai mẫu, p95 across Pod p95 là **0,955s**; còn p95 của toàn bộ request là **0,1s**.

### Bài 5 — Sửa query sai bucket

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

**Đáp án:** thiếu nhãn `le`. Sửa thành `sum by(service,le)`.

### Bài 6 — P95 throughput theo instance

Counter `http_requests_total` có `service,instance,method,status`. Viết truy vấn p95 request/s của các instance theo service.

**Đáp án:**

~~~promql
quantile by (service) (
  0.95,
  sum by (service, instance) (
    rate(http_requests_total[5m])
  )
)
~~~

### Bài 7 — Native histogram

Cho native histogram tên `http_request_duration_seconds`, nhãn `service,instance`. Hãy viết p95 toàn service.

**Đáp án:**

~~~promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

### Bài 8 — Kiểm tra SLO bằng bucket

SLO yêu cầu 95% request ≤300ms và classic histogram có bucket chính xác `le="0.3"`. Viết tỷ lệ request đáp ứng SLO.

**Đáp án:**

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="0.3"}[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
~~~

### Bài 9 — P95 giảm khi mất Pod

Một panel dùng `quantile by(service)(0.95,http_inflight_requests)`; p95 giảm mạnh sau khi một Pod tải cao không còn trong discovery. Có thể kết luận performance cải thiện?

**Đáp án:** Không. Tập float samples đầu vào đã đổi. Đối chiếu `up`, số target/replicas kỳ vọng và metrics trước khi đánh giá.

## 17. Checklist trước khi triển khai production

- [ ] Xác định **phân vị của đối tượng nào**: instance, các sample theo thời gian hay từng request.
- [ ] `quantile(φ,v)` lấy phân vị của **float samples trong instant vector**.
- [ ] Không gọi `quantile(0.95,..._count)` hoặc `quantile(0.95,..._total)` là latency p95.
- [ ] Dùng `by(cluster,service)` để không gộp nhầm service ở nhiều cluster.
- [ ] Cẩn thận khi dùng `without` vì các nhãn chưa loại bỏ vẫn chia nhóm.
- [ ] Với throughput per-instance, `rate()` rồi tổng hợp về instance trước `quantile`.
- [ ] `quantile_over_time` tính phân vị các mẫu trong cửa sổ **mỗi series**, không phải tất cả request.
- [ ] Classic histogram: tính `rate()` trước `sum()`, giữ nhãn `le`.
- [ ] Native histogram: dùng `histogram_quantile` trên histogram samples.
- [ ] Không lấy trung bình/tổng/quantile của client-side Summary quantiles để gọi là p95 toàn service.
- [ ] Kiểm tra đúng metric names, bucket boundaries và labels ở `/metrics`.
- [ ] Đánh giá số request trong cửa sổ, độ chính xác bucket và traffic guard.
- [ ] Theo dõi `NaN`, missing samples, scrape failure và số instance trong nhóm.
- [ ] Tránh gắn URI theo ID, user ID, request ID hoặc nhãn động vào histogram.
- [ ] Dashboard và recording rules phải diễn đạt rõ đơn vị và phương pháp đo.
- [ ] Có alerts riêng cho thiếu telemetry và target mất khỏi discovery.
- [ ] Theo dõi số active series, query cost, remote write và retention.
- [ ] Kiểm tra PromQL ở dạng Table trước khi đặt tên panel hay alert.
- [ ] Xác minh các phiên bản Prometheus/Micrometer/backend khi dùng native histograms.

**Ghi nhớ:** Cùng một tham số `0.95` có thể cho những con số rất khác. `quantile(0.95,v)` lấy phân vị của **các mẫu hiện thời giữa nhiều time series**; `quantile_over_time(0.95,v[W])` lấy phân vị của **những mẫu theo thời gian trong từng series**; `histogram_quantile(0.95,...)` lấy phân vị ước lượng từ **phân phối quan sát**. Muốn p95 **độ trễ request toàn dịch vụ**, hãy lấy dữ liệu histogram theo request, tính rate, gộp đúng chiều rồi mới lấy quantile.

## Tài liệu tham khảo

- [Prometheus — Aggregation operators: quantile, by và without](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators)
- [Prometheus — PromQL functions: quantile_over_time và histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Querying basics: instant và range vectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus — Native Histograms](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
