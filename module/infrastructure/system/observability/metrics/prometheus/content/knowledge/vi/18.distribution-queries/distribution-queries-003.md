# histogram_quantile để tính p50, p95 hoặc p99 từ bucket

## 1. Từ một chuỗi thời gian đến câu hỏi về phân phối độ trễ

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics theo cơ chế scrape, discovery và relabeling, ghi vào TSDB, rồi cung cấp PromQL cho recording/alerting rules và Grafana. Một nhóm truy vấn quan trọng không hỏi **“trung bình mất bao lâu?”**, mà hỏi **“phần lớn các request nhanh tới mức nào, và đuôi phân phối chậm đến đâu?”**. Ví dụ:

- **p50 (median):** 50% request có độ trễ **không lớn hơn** giá trị phân vị 50%.
- **p95:** 95% request có độ trễ **không lớn hơn** ngưỡng phân vị 95%; 5% nằm phía trên.
- **p99:** 99% request có độ trễ **không lớn hơn** ngưỡng phân vị 99%; 1% nằm phía trên.

Giả sử hai dịch vụ cùng có độ trễ trung bình 120 ms. Một dịch vụ có hầu hết request ở 100–150 ms; dịch vụ kia rất nhanh ở phần lớn request nhưng có nhiều request mất hàng giây. **Mean** có thể gần giống nhau, trong khi **p95/p99** rất khác. Các phân vị có ích để phân tích tail latency, trải nghiệm người dùng và những SLO có ý nghĩa theo phân phối.

Bài thuộc chương **Truy vấn phân phối** và tập trung vào hàm:

```promql
histogram_quantile(0.95, ...)
```

Hàm này **ước lượng phân vị từ histogram**. Nó không lấy danh sách thời gian thực của từng request; nó làm việc với các giá trị histogram được thu thập và tổng hợp tại **thời điểm đánh giá PromQL**.

Sau bài học, bạn có thể:

1. Giải thích ý nghĩa của **classic histogram bucket cộng dồn**, các series `_bucket`, `_count`, `_sum` và nhãn `le`.
2. Tính bằng tay p50, p95, p99 **ước lượng** từ số đếm bucket có dữ liệu đối chứng.
3. Viết truy vấn đúng theo thứ tự **`rate()` → `sum by (le, ...)` → `histogram_quantile()`**.
4. Phân biệt tính phân vị theo instance, service, URI template và toàn hệ thống.
5. Nhận diện lỗi do mất `le`, bucket khác nhau giữa replica, sample quá ít, histogram không đơn điệu, hoặc trộn classic với native histogram.
6. Thiết kế dashboard, recording/alerting rules và kiểm tra chi phí cardinality mà không đánh đồng **ước lượng percentile** với **đếm trực tiếp tỷ lệ đạt SLO**.

## 2. Hiểu classic histogram trước khi truy vấn

Một **classic histogram** ở Prometheus được công bố thành nhiều series counter, mỗi series bucket có nhãn `le` (*less than or equal*) là **ranh giới trên** của bucket. Với metric đo thời gian request tính bằng **giây**:

```text
# Các mẫu chỉ mang tính minh họa; đã lược nhãn instance/job để dễ đọc.
http_server_requests_seconds_bucket{uri="/checkout",le="0.1"} 400
http_server_requests_seconds_bucket{uri="/checkout",le="0.3"} 800
http_server_requests_seconds_bucket{uri="/checkout",le="0.5"} 960
http_server_requests_seconds_bucket{uri="/checkout",le="1.0"} 990
http_server_requests_seconds_bucket{uri="/checkout",le="+Inf"} 1000
http_server_requests_seconds_count{uri="/checkout"} 1000
http_server_requests_seconds_sum{uri="/checkout"} 195.0
```

Đây là dữ liệu **minh họa theo một snapshot**: counter bucket là số tích lũy từ lúc bắt đầu đo, không mặc nhiên là số request của **5 phút gần nhất**. Khi muốn biết phân vị trong 5 phút, PromQL phải dùng `rate(...[5m])` hoặc một cách xác định số tăng tương ứng cửa sổ.

| Series / nhãn | Ý nghĩa |
| --- | --- |
| `_bucket{le="0.1"}` | Số quan sát có độ trễ **≤ 0,1 giây**, tức ≤ 100 ms |
| `_bucket{le="0.3"}` | Số quan sát có độ trễ **≤ 300 ms**, **bao gồm** cả quan sát ≤ 100 ms |
| `_bucket{le="+Inf"}` | Số quan sát ở tất cả ranh giới, kể cả cực chậm |
| `_count` | Tổng số quan sát; thường bằng bucket `+Inf` cho cùng bộ nhãn khác `le` |
| `_sum` | Tổng độ trễ của các quan sát, đơn vị **giây**; dùng với `_count` để tính mean |
| `le` | Nhãn mô tả ranh giới bucket; **phải giữ** khi tính phân vị classic histogram |

Điểm quan trọng nhất là **bucket cộng dồn**. Bucket `le="0.3"` không ghi “400 request trong khoảng 100–300 ms”; nó ghi “800 request ≤ 300 ms”. Số request riêng trong khoảng `(100,300] ms` mới là `800 - 400 = 400`.

### 2.1. Chuyển bucket cộng dồn thành các khoảng không chồng lấn

Từ snapshot:

| Khoảng độ trễ | Phép tính | Số request trong khoảng |
| --- | --- | ---: |
| ≤ 100 ms | 400 | **400** |
| (100, 300] ms | 800 − 400 | **400** |
| (300, 500] ms | 960 − 800 | **160** |
| (500 ms, 1 s] | 990 − 960 | **30** |
| > 1 s | 1000 − 990 | **10** |
| **Tổng** | 400 + 400 + 160 + 30 + 10 | **1000** |

Không cộng thẳng `400 + 800 + 960 + 990 + 1000` vì một request nhanh có thể được tính ở **nhiều bucket cộng dồn**. Hãy trừ hai mức cộng dồn liên tiếp để tìm số trong một khoảng.

### 2.2. Mô hình dữ liệu của một histogram

```mermaid
flowchart LR
    R["Ứng dụng đo<br/>thời lượng từng request"] --> M["Micrometer / exporter<br/>histogram buckets"]
    M --> A["le=0.1<br/>counter cộng dồn"]
    M --> B["le=0.3<br/>counter cộng dồn"]
    M --> C["le=0.5<br/>counter cộng dồn"]
    M --> D["le=1.0<br/>counter cộng dồn"]
    M --> E["le=+Inf<br/>tổng quan sát"]
    A --> P[Prometheus scrape và TSDB]
    B --> P
    C --> P
    D --> P
    E --> P
    P --> Q["rate + sum by le<br/>histogram_quantile"]
```

Exporter có thể cung cấp tên metric khác, chẳng hạn `http_request_duration_seconds_bucket`, `request_latency_seconds_bucket`, hoặc `checkout_payment_duration_seconds_bucket`. Với Spring Boot/Micrometer, `http.server.requests` thường xuất dưới tên `http_server_requests_seconds` sau khi chuẩn hóa. **Luôn kiểm tra tên thực tế trong `/actuator/prometheus` hoặc `/metrics` trước khi sao chép PromQL.**

## 3. Phân vị là vị trí trong phân phối, không phải trung bình

Ký hiệu `φ` (*phi*) là mức phân vị nằm trong đoạn [0, 1]:

| Mức phân vị | Giá trị đối số `φ` | Câu hỏi |
| --- | ---: | --- |
| p50 | `0.50` | Giá trị ước lượng mà 50% quan sát không vượt quá |
| p90 | `0.90` | Giá trị ước lượng mà 90% quan sát không vượt quá |
| p95 | `0.95` | Giá trị ước lượng mà 95% quan sát không vượt quá |
| p99 | `0.99` | Giá trị ước lượng mà 99% quan sát không vượt quá |

Cấu trúc hàm:

```promql
histogram_quantile(phi, histogram_vector)
```

Khi đầu vào là **classic histogram**, `histogram_vector` là instant vector chứa các series bucket có nhãn `le` và mỗi nhóm nhãn còn lại xác định **một histogram độc lập**.

Ví dụ:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{job="checkout"}[5m])
  )
)
```

Kết quả là **ước lượng p95 tính bằng giây** cho nhóm request mà selector chọn, dựa trên các quan sát trong 5 phút gần thời điểm query. Nếu cần hiển thị mili giây, có thể **nhân 1000** ở bên ngoài.

### 3.1. Tại sao giá trị chỉ là ước lượng?

Mỗi bucket chỉ cho biết có **bao nhiêu quan sát nằm dưới ranh giới**, không lưu chính xác từng thời gian thực. Nếu biết 400 request nằm trong khoảng (100, 300] ms, Prometheus **không biết** chúng tập trung ở 110 ms, 295 ms hay phân bố đều. Hàm phải **nội suy** giữa hai ranh giới của bucket chứa phân vị.

Vì vậy:

- Cùng một bộ bucket có thể tương ứng với **nhiều phân phối gốc khác nhau**.
- p95/p99 chỉ có độ chính xác tương xứng với **độ rộng bucket quanh phân vị**.
- Nếu bucket p95 quá rộng, số p95 hiển thị có thể trông chính xác tới vài chữ số thập phân nhưng sai số thực tế lớn.
- Bucket tại ngưỡng SLO giúp đo chính xác **tỷ lệ ≤ ngưỡng**, còn phân vị được nội suy giữa các ranh giới gần đó.

## 4. Tính p50, p95 và p99 bằng tay từ dữ liệu đối chứng

Để minh họa cách hàm tính, giả sử trong **một cửa sổ quan sát cụ thể**, độ tăng của những counter bucket đã được xác định như sau:

| Ranh giới `le` (giây) | Số quan sát ≤ ranh giới trong cửa sổ |
| --- | ---: |
| 0.1 | 400 |
| 0.3 | 800 |
| 0.5 | 960 |
| 1.0 | 990 |
| +Inf | 1000 |

Đây là **bộ dữ liệu đối chứng theo cửa sổ**, không đơn thuần là raw counter snapshot của phần 2. Ta giả định tập bucket có tính cộng dồn, nhất quán và đã được gộp đúng các replica.

Với `N = 1000` quan sát, vị trí phân vị mục tiêu là:

\[
r = \varphi \times N
\]

Trong **bucket hữu hạn** chứa vị trí `r`, phép nội suy tuyến tính minh họa:

\[
\widehat{q}_{\varphi} =
L+\frac{r-C_L}{C_U-C_L}(U-L)
\]

Trong đó:

- `L` và `U`: ranh giới **dưới** và **trên** của bucket chứa phân vị.
- `C_L`: số đếm cộng dồn ở ranh giới dưới.
- `C_U`: số đếm cộng dồn ở ranh giới trên.
- `r`: số quan sát cần đạt theo `φ`.

Đây là mô hình nội suy để hiểu **classic histogram bucket có ranh giới hữu hạn**, không phải công thức chung cho mọi kiểu native histogram. Với bucket đầu tiên có ranh giới trên dương, Prometheus thường giả định ranh giới dưới là 0; với bucket cuối `+Inf` có cách xử lý riêng ở phần sau.

### 4.1. p50 — trung vị ước lượng

`φ = 0.50`, nên `r = 0.50 × 1000 = 500`. Bucket `le="0.1"` có 400 quan sát, còn bucket `le="0.3"` có 800: vị trí 500 nằm **trong khoảng (0.1, 0.3] giây**.

```text
L = 0.1, U = 0.3
C_L = 400, C_U = 800, r = 500

p50 ≈ 0.1 + (500 - 400)/(800 - 400) × (0.3 - 0.1)
    ≈ 0.1 + (100/400) × 0.2
    ≈ 0.15 giây = 150 ms
```

Nghĩa là **p50 được ước lượng khoảng 150 ms**, không khẳng định có đúng một request thời gian 150 ms hay trung vị quan sát thô thực tế chính xác bằng 150 ms.

### 4.2. p95 — tail latency của 5% request chậm nhất

`φ = 0.95`, nên `r = 950`. Bucket `le="0.3"` đạt 800 quan sát, bucket `le="0.5"` đạt 960: vị trí 950 nằm **trong khoảng (0.3, 0.5] giây**.

```text
L = 0.3, U = 0.5
C_L = 800, C_U = 960, r = 950

p95 ≈ 0.3 + (950 - 800)/(960 - 800) × (0.5 - 0.3)
    ≈ 0.3 + (150/160) × 0.2
    ≈ 0.4875 giây = 487.5 ms
```

Kết quả **p95 ≈ 487,5 ms**; đây là nội suy gần mép trên của bucket 300–500 ms. Nếu bucket được chia nhỏ quanh 400–500 ms, độ chính xác ước lượng có thể cải thiện (đổi lại chi phí series tăng).

### 4.3. p99 — ở gần ranh giới cao hơn

`φ = 0.99`, nên `r = 990`. Cumulative count tại `le="1.0"` là **990**, nên trong phép tính từ bộ dữ liệu này:

```text
L = 0.5, U = 1.0
C_L = 960, C_U = 990, r = 990

p99 ≈ 0.5 + (990 - 960)/(990 - 960) × (1.0 - 0.5)
    ≈ 1.0 giây = 1000 ms
```

Ta biết **990/1000 = 99% quan sát ≤ 1 giây** theo dữ liệu bucket. p99 được ước lượng đúng bằng ranh giới 1 giây. Tuy nhiên, vẫn có **10 request > 1 giây**; chưa biết những request đó chậm 1,1 giây hay 20 giây.

### 4.4. Bảng đáp án

| Phân vị | Vị trí trên 1000 quan sát | Bucket chứa phân vị | Giá trị ước lượng |
| --- | ---: | --- | ---: |
| **p50** | 500 | (0.1, 0.3] s | **0.150 s = 150 ms** |
| **p95** | 950 | (0.3, 0.5] s | **0.4875 s = 487.5 ms** |
| **p99** | 990 | (0.5, 1.0] s | **1.000 s = 1000 ms** |

**Đừng coi ba giá trị này là thời gian trung bình, giá trị lớn nhất, hoặc giá trị chính xác của từng quan sát**. Chúng chỉ là các **phân vị ước lượng** của phân phối đã bị nén vào bucket.

## 5. Từ histogram ở exporter đến dữ liệu Prometheus thực tế

Để `histogram_quantile()` chạy được trên **classic histogram**, exporter phải thật sự công bố các series `_bucket{le="..."}` cho meter cần đo. Đừng mặc định rằng có `Timer` hay `_count` đồng nghĩa đã bật bucket.

Trong Spring Boot/Micrometer hiện đại, với HTTP server metric `http.server.requests`, một cấu hình tham khảo ở `application.properties`:

```properties
# Bật histogram có bucket để tính phân vị có thể tổng hợp.
management.metrics.distribution.percentiles-histogram.http.server.requests=true

# Bổ sung bucket tại những ngưỡng SLO quan trọng.
management.metrics.distribution.slo.http.server.requests=100ms,300ms,500ms,1s

# Giới hạn phạm vi bucket sinh ra cho percentile histogram.
management.metrics.distribution.minimum-expected-value.http.server.requests=5ms
management.metrics.distribution.maximum-expected-value.http.server.requests=3s

# Cho phép Prometheus đọc endpoint qua Actuator.
management.endpoints.web.exposure.include=health,info,prometheus
```

Ứng dụng phải có các dependency Actuator và Prometheus registry phù hợp với **BOM Spring Boot** đang dùng, ví dụ `spring-boot-starter-actuator` và `micrometer-registry-prometheus`. Tùy phiên bản Micrometer, cách tự động instrumentation và tên metric có thể khác. **Kiểm tra phiên bản trong dependency tree** thay vì tự ghép các Prometheus client không tương thích.

Gọi một endpoint nghiệp vụ có thật, sau đó xem body metrics:

```bash
curl -fsS http://localhost:8080/actuator/prometheus \
  | grep -E '^http_server_requests_seconds_(bucket|count|sum)'
```

Đây là lệnh cho shell Unix; trên Windows có thể tìm nội dung bằng công cụ tương đương. Đường dẫn có thể thay đổi nếu ứng dụng đặt management port hoặc Actuator base path riêng.

**Checklist ở phía exporter:**

- Có **ít nhất một** series `http_server_requests_seconds_bucket{...,le="..."}` cho nhãn request đã ghi nhận.
- Có bucket `le="+Inf"` và các bucket hữu hạn phù hợp.
- Có `_count` và `_sum` tương ứng cho cùng tập nhãn **ngoại trừ `le`**.
- Với cùng các nhãn còn lại, bucket có giá trị **không giảm** theo thứ tự upper bound.
- Nhãn URI đại diện cho **template** như `/orders/{id}`, không gắn trực tiếp order ID/user ID gây cardinality bùng nổ.
- Endpoint được bảo vệ qua mạng và chính sách thích hợp, không mở toàn bộ Actuator công khai.

Nếu `_count` có dữ liệu nhưng không có `_bucket`, bạn chưa có bằng chứng classic histogram đã được xuất đúng. Nếu endpoint có bucket nhưng Prometheus không query thấy, cần kiểm tra **scrape target, metric relabeling, lỗi ingest, nhãn và thời gian query**.

### 5.1. Cấu hình scrape từng instance

```yaml
scrape_configs:
  - job_name: checkout-spring
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    scrape_timeout: 5s
    static_configs:
      - targets:
          - 'checkout-1.internal:8080'
          - 'checkout-2.internal:8080'
        labels:
          service: checkout
          environment: staging
```

Prometheus nên scrape **từng tiến trình/replica**, không scrape một load balancer thay backend ngẫu nhiên. Nếu bucket counter từ các replica độc lập bị trộn dưới cùng nhãn target, `rate()` có thể phát hiện reset giả hoặc tạo đường giá trị không nhất quán.

Khi sử dụng service discovery, bảo đảm nhãn `instance` và các nhãn nhận dạng cần thiết còn phân biệt từng nguồn. Một query có thể **tổng hợp các replica ở tầng PromQL** theo mục đích, nhưng không nên gộp danh tính bucket trước khi ingest.

## 6. Viết p50, p95, p99 bằng PromQL đúng cú pháp

Giả sử job `checkout-spring` đã công bố classic histogram `http_server_requests_seconds_bucket`. Để tính các phân vị của **toàn bộ traffic thuộc job** trong cửa sổ 5 phút:

**p50:**

```promql
histogram_quantile(
  0.50,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

**p95:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

**p99:**

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

Ba truy vấn chỉ khác đối số `φ`. Nếu các giá trị bucket được tính theo **giây**, kết quả cũng là **giây**, không phải mili giây. Có thể chuyển sang ms:

```promql
1000 * histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

Nếu query p95 ra `0.4875`, hãy hiển thị **487,5 ms** sau khi nhân 1000 hoặc để Grafana dùng đơn vị seconds và tự đổi ký hiệu phù hợp. **Không vừa nhân 1000 vừa cấu hình dashboard hiểu kết quả là giây**, vì như vậy sẽ hiển thị sai đơn vị.

### 6.1. Đọc từ trong ra ngoài

```mermaid
flowchart TD
    A["http_server_requests_seconds_bucket<br/>với job và các nhãn"] --> B["[5m]: mỗi series có nhiều mẫu"]
    B --> C["rate(): bucket counter mỗi giây<br/>theo từng series, xét counter reset"]
    C --> D["sum by (le): cộng qua các replica<br/>và các nhãn đã chọn bỏ"]
    D --> E["histogram_quantile(φ,...):<br/>ước lượng phân vị của phân phối đã gộp"]
    E --> F["Kết quả tính bằng giây<br/>có thể nhân 1000 thành ms"]
```

Thứ tự là **nguồn dữ liệu → range → tốc độ từng series → cộng theo bucket → ước lượng phân vị**. Đảo thứ tự có thể làm mất thông tin reset, cấu trúc bucket hoặc ý nghĩa thống kê.

### 6.2. Dùng `increase()` có được không?

`histogram_quantile()` đọc **độ lớn tương đối của các bucket**. Với classic histogram, một truy vấn dùng `increase()` trong cùng cửa sổ có thể cho phân vị tương đương về mặt ý nghĩa khi dữ liệu nhất quán:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    increase(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

Tuy vậy, **`rate()` là lựa chọn thông dụng và phù hợp recording rules**: nó trả tốc độ trên giây, xử lý các counter reset được nhận diện rồi mới tổng hợp. `increase()` phù hợp khi muốn diễn giải mức tăng trong cả cửa sổ nhưng có ngoại suy, nên kết quả từng bucket có thể không nguyên. **Không dùng raw bucket counter lifetime** nếu mục tiêu là p95 trong 5 phút vừa qua.

## 7. Chọn cấp độ tổng hợp: instance, service, route và status

Đối số thứ hai của `histogram_quantile()` có thể chứa nhiều histogram độc lập. Với classic histogram, mỗi nhóm nhãn **ngoại trừ `le`** được xem là một histogram riêng. Bạn quyết định nhóm theo những nhãn nào ở `sum by (...)`.

### 7.1. p95 của toàn bộ replica trong một service

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

Truy vấn này trả **một p95 cho mỗi service** còn có histogram dữ liệu. `instance` đã bị tổng hợp đi. Nếu hệ thống có nhiều cluster có cùng tên service, nên cân nhắc:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

Chỉ dùng các nhãn `cluster`, `namespace`, `service` khi exporter hoặc target labels **thực sự có** chúng. Với các metric không có nhãn đó, việc nhóm sẽ không tự tạo tên cluster/service đúng.

### 7.2. p95 của từng instance

```promql
histogram_quantile(
  0.95,
  sum by (job, instance, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

Truy vấn giữ `instance` để so độ trễ giữa các replica, tìm một replica chậm khác thường. Nhưng **p95 theo instance không đồng nghĩa p95 toàn service**. Khi đánh giá trải nghiệm tổng thể, phải tổng hợp bucket của các replica **trước khi** gọi hàm quantile.

### 7.3. p95 theo URI template

Spring Boot có thể gắn nhãn `uri` cho HTTP server meter. Ví dụ:

```promql
histogram_quantile(
  0.95,
  sum by (service, uri, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring",
      uri!="/actuator/prometheus"
    }[5m])
  )
)
```

Kết quả trả p95 theo **URI template**. Cần biết exporter thật có nhãn `uri` và cách nó gắn cho request 404 hoặc unmatched route. Chỉ lọc `uri!="/actuator/prometheus"` là ví dụ: nếu ứng dụng đã loại Actuator khỏi instrumentation hoặc có path khác, bộ lọc đó không làm gì thêm.

**Lỗi cardinality:** không dùng `/orders/123` và `/orders/124` làm hai giá trị nhãn riêng cho từng request. Gắn `uri="/orders/{id}"` giúp dữ liệu ổn định và tránh bùng nổ số series.

### 7.4. p99 theo HTTP method

```promql
histogram_quantile(
  0.99,
  sum by (service, method, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[10m])
  )
)
```

Cửa sổ 10 phút là ví dụ cho mức phân vị cao có thể cần nhiều dữ liệu hơn. Nếu request hiếm, ngay cả 10 phút vẫn có thể quá ít mẫu để p99 ổn định.

### 7.5. Có nên gộp HTTP 2xx và 5xx vào cùng histogram?

Tùy **định nghĩa SLI**. Một request trả 500 trong 20 ms có thể làm phân phối độ trễ “nhanh hơn” dù dịch vụ đang lỗi nặng. Nếu mục tiêu là latency của **request thành công**, nên lọc các nhãn kết quả phù hợp; nếu SLO quy định mọi request đều được tính, không được loại lỗi một cách tùy tiện.

Ví dụ nếu metric có nhãn `status`:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring",
      status=~"2.."
    }[5m])
  )
)
```

Ở đây p95 chỉ xét các request mã 2xx, không phải toàn bộ traffic. Cần ghi rõ bộ lọc trong tên dashboard và tài liệu alert; đừng so p95 của request thành công với SLO của **mọi request** rồi kết luận sai.

## 8. Không thể lấy trung bình các p95 của replica để có p95 toàn service

Một sai lầm thường gặp:

```promql
avg(
  histogram_quantile(
    0.95,
    sum by (instance, le) (
      rate(http_server_requests_seconds_bucket{
        job="checkout-spring"
      }[5m])
    )
  )
)
```

Truy vấn này lấy **trung bình số học của p95 từng instance**, không phải **phân vị 95% của tất cả request**. Quantile nói chung **không có tính cộng/tuyến tính** như sum hoặc count.

### 8.1. Phản ví dụ có số liệu rõ ràng

Giả sử hai replica trong cùng cửa sổ:

| Replica | Số request | Phân phối độ trễ thực tế (đơn giản hóa) |
| --- | ---: | --- |
| **A** | 100 | Cả 100 request mất 100 ms |
| **B** | 900 | Cả 900 request mất 2 giây |

p95 của A xấp xỉ 100 ms; p95 của B xấp xỉ 2 s. Nếu lấy trung bình **không trọng số** hai p95:

```text
(0.1 + 2.0) / 2 = 1.05 giây
```

Nhưng **90% số request** nằm ở replica B và có thời gian 2 giây; p95 **thực tế của toàn bộ 1000 request** là khoảng 2 giây, **không phải 1,05 giây**. Với classic histogram, con số tính từ bucket vẫn là **ước lượng phụ thuộc bucket**, nhưng ví dụ cho thấy việc trung bình các p95 cục bộ là sai về nguyên tắc.

Ngay cả việc lấy **trung bình có trọng số** của p95 từng replica cũng không tạo ra p95 toàn hệ thống. Muốn tổng hợp đúng, cần **cộng bucket đã chuẩn hóa cùng ranh giới** của mọi replica rồi tính phân vị trên histogram tổng.

### 8.2. Truy vấn đúng

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

Đây là một **histogram tổng của cùng quần thể request**. Các chuỗi bucket phải có ý nghĩa và ranh giới nhất quán giữa các replica; nếu một số replica không có một ranh giới mà replica khác có, phép cộng có thể tạo cấu trúc histogram không phản ánh đầy đủ toàn bộ lưu lượng.

**Không dùng một load balancer duy nhất làm target scrape** để “có sẵn dữ liệu tổng”. Điều đó có thể khiến scraper luân phiên thấy counter độc lập của các replica dưới cùng nhãn, làm hỏng `rate()`. Thu thập per-instance trước, tổng hợp có chủ đích bằng PromQL sau.

## 9. Phân biệt p95 với tỷ lệ request đạt SLO

Giả sử yêu cầu SLO của dịch vụ là:

> Ít nhất **99% request** phải hoàn tất trong **300 ms**.

Có hai câu hỏi gần nhau nhưng khác:

1. **Phân vị p99 hiện tại là bao nhiêu?** Dùng `histogram_quantile(0.99, ...)` để **ước lượng**.
2. **Có bao nhiêu phần trăm request ≤ 300 ms?** Dùng **bucket `le="0.3"`** nếu exporter đã công bố ranh giới này để **đếm trực tiếp tỷ lệ đạt mục tiêu**.

Với bộ dữ liệu đối chứng ở phần 4, `800/1000 = 0.8 = 80%` request không quá 300 ms. Vì vậy mục tiêu **99% ≤ 300 ms** chắc chắn **chưa đạt**, bất kể phép nội suy p99 có sai số thế nào.

### 9.1. Truy vấn tỷ lệ ≤ 300 ms

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    job="checkout-spring",le="0.3"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="checkout-spring"
  }[5m])
)
```

Tử số là tốc độ quan sát nằm trong bucket **≤ 0.3 s**; mẫu số là tốc độ **mọi quan sát** trong cùng quần thể request. Với dữ liệu cửa sổ giả lập 800/1000, kết quả là **0.8**. Trong thực tế `rate()` xử lý reset và ngoại suy ở mép cửa sổ, nên số liệu dạng tốc độ có thể khác tỷ lệ đọc từ **một snapshot counter lifetime**.

**Kiểm tra cẩn thận:**

- Bucket `le="0.3"` phải **thực sự tồn tại** trên **mọi replica** thuộc mẫu số. Nếu một replica không công bố bucket này, tử sẽ thiếu lưu lượng còn mẫu số vẫn cộng replica đó, khiến tỷ lệ bị sai.
- Bộ lọc `job`, `service`, `uri`, `method`, `status` phải cùng phạm vi trên tử và mẫu.
- Với **zero traffic**, mẫu số có thể bằng 0: phép chia có thể tạo `NaN` hoặc không có phần tử. Phải định nghĩa chính sách “không đủ lưu lượng để đánh giá” riêng.
- Nếu dùng `metric_relabel_configs` để loại một số bucket, exporter có thể vẫn trả đầy đủ nhưng TSDB **không có** bucket mong muốn.

### 9.2. Tỷ lệ request chậm hơn 300 ms

```promql
1 -
(
  sum(
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring",le="0.3"
    }[5m])
  )
  /
  sum(
    rate(http_server_requests_seconds_count{
      job="checkout-spring"
    }[5m])
  )
)
```

Kết quả lý thuyết của bộ dữ liệu đối chứng là `1 - 0.8 = 0.2`, tức **20% request chậm hơn 300 ms**. Nếu cần phần trăm, nhân 100 ở ngoài.

Đối với một mục tiêu ở **ngưỡng cụ thể**, đếm bằng bucket tại ranh giới SLO thường diễn giải rõ và chính xác hơn một phép nội suy percentile rồi so ngưỡng. Histogram quantile vẫn rất hữu ích để xem **tail đang ở đâu**, nhận diện xu hướng và quyết định ranh giới bucket tiếp theo.

## 10. Quy tắc quan trọng: `rate()` trước `sum()`

Classic histogram bucket là **counter**. Khi một instance restart, giá trị bucket có thể quay về 0 và tăng trở lại; `rate()` có cơ chế điều chỉnh các reset **được quan sát** trên mỗi series.

**Đúng:**

```promql
sum by (le) (
  rate(http_server_requests_seconds_bucket{
    job="checkout-spring"
  }[5m])
)
```

**Không lấy tổng raw counter trước rồi mới tìm tốc độ:**

```text
rate(sum by (le) (http_server_requests_seconds_bucket)[5m])
```

Dòng trên là **minh họa hướng làm sai**, không phải cú pháp range selector thông thường hợp lệ sau aggregation. Ngay cả khi dùng **subquery** để làm một cú pháp tương tự hợp lệ, việc cộng counter raw của các replica trước khi tính `rate()` vẫn có thể **che reset của một replica** bằng mức tăng của replica khác.

Ví dụ hai replica có counter tại hai mốc:

```text
              Replica A     Replica B      Tổng
12:00            100           200         300
12:01              5           310         315
```

Counter của A giảm từ 100 xuống 5 (reset), B tăng 110. Tổng lại tăng từ 300 lên 315 nên nếu xem chỉ tổng raw, reset đã bị che mất. Với histogram, từng bucket cũng có đặc tính counter, do đó cần `rate` trên **từng series gốc** rồi mới `sum by(le)`.

### 10.1. Đặt cửa sổ `[5m]` bao nhiêu là phù hợp?

- `scrape_interval=15s`: range 5 phút thường có đủ nhiều mẫu để tính rate mượt hơn so với range chỉ 30 giây.
- `scrape_interval=60s`: range 1 phút thường không có đủ hai mẫu cho rate counter; cần cửa sổ dài hơn.
- Dịch vụ có vài request/phút: p99 trên 5 phút có thể dao động lớn vì số quan sát ít, dù Prometheus scrape đúng.
- Range 1 giờ sẽ làm kết quả mượt hơn nhưng cũng **che biến động ngắn hạn** và phản ứng chậm hơn với sự cố.

Quy tắc vận hành là chọn range phù hợp **ít nhất vài kỳ scrape** và có **đủ số request** để phân vị cao có ý nghĩa. Một cách khởi đầu thường dùng là tối thiểu khoảng **bốn lần scrape interval**, sau đó kiểm chứng bằng lượng mẫu, biến động và nhu cầu phản ứng của alert.

### 10.2. Rate và lượng mẫu ít

`rate()` dùng các **mẫu counter theo thời gian**, trong khi phân vị dựa trên **các quan sát latency** mà histogram tích lũy. Hai kiểu “số mẫu” khác nhau:

1. **Số lần scrape** trong range: cần đủ để ước lượng tốc độ bucket từ counter.
2. **Số request thực sự** trong cùng range: cần đủ để ước lượng p95/p99 ổn định về mặt thống kê.

Một histogram có 20 lần scrape nhưng chỉ nhận **3 request** có thể tính được rate, song p99 gần như chỉ phản ánh những quan sát ít ỏi. Ngược lại, một service nhiều request nhưng mới khởi động và chỉ có một mẫu scrape có thể chưa tính được rate 5 phút.

## 11. Những trường hợp biên của `histogram_quantile()`

### 11.1. Bucket `+Inf` là bắt buộc

Với classic histogram, nhóm histogram cần có bucket cuối `le="+Inf"`. Hàm cần biết tổng số quan sát và các ranh giới để xác định vị trí phân vị. Nếu bucket cuối thiếu hoặc histogram có quá ít bucket, kết quả có thể là **NaN** chứ không phải một phân vị hữu ích.

**Đừng loại `+Inf` chỉ vì giá trị của nó giống `_count`.** Nó là thành phần cấu trúc của classic histogram, không phải một series dư thừa tùy ý.

### 11.2. Nếu phân vị rơi vào bucket trên cùng `+Inf`

Bucket `+Inf` không có upper bound hữu hạn để nội suy. Khi vị trí phân vị rơi vào bucket **trên cùng này**, Prometheus trả về **upper bound hữu hạn của bucket ngay trước `+Inf`**, không thể biết tail thực sự dài tới đâu.

Trong bảng đối chứng, nếu hỏi p99.9 (vị trí 999/1000), nó nằm giữa bucket `le="1.0"` (990) và `+Inf` (1000). Hàm không thể nội suy từ 1 giây tới vô hạn, nên kết quả classic histogram **bị giới hạn ở ranh giới hữu hạn trước đó, tức 1 giây**, dù 10 request chậm nhất thực tế có thể chậm hơn rất nhiều.

**Hệ quả:** thấy p99.9 là 1 giây không có nghĩa chắc chắn 99,9% request ≤ 1 giây, nếu histogram đã cắt mất phần tail trên 1 giây. Cần mở rộng ranh giới bucket ở vùng tail hoặc có công cụ bổ trợ như trace/log nếu mục tiêu là điều tra những request cực chậm.

### 11.3. Nếu phân vị rơi vào bucket đầu tiên

Nếu ranh giới trên của bucket hữu hạn thấp nhất là **dương**, Prometheus giả định giới hạn dưới là **0** khi nội suy classic histogram. Do đó ước lượng p50 có thể nằm **dưới ranh giới bucket đầu tiên** mà không có bucket riêng tại 0.

Điều này không chứng minh từng quan sát thật được phân bố đều từ 0 tới ranh giới đầu; chỉ là cách nội suy khi thiếu thông tin chi tiết hơn. Nếu các quan sát thường tập trung rất sát ranh giới thấp, có thể cần thêm bucket nhỏ hơn để tăng độ phân giải.

### 11.4. Histogram không đơn điệu

Classic histogram cộng dồn phải thỏa:

```text
bucket(le=0.1) <= bucket(le=0.3) <= ... <= bucket(le=+Inf)
```

Sau khi dùng `rate()` và tổng hợp float samples, đôi khi có sai số số học cực nhỏ; hoặc dữ liệu đầu vào thực sự bất nhất vì các ranh giới không tương thích, thiếu series hay nhãn bị trộn. Prometheus có cơ chế **nắn lại tính đơn điệu** khi tính `histogram_quantile()` trên classic histogram, và với những điều chỉnh đáng kể có thể phát sinh **thông tin chú thích** (*annotation*) trong kết quả query.

Không nên xem việc có một số p95 xuất hiện là bằng chứng mọi bucket đều hợp lệ. Nếu thấy cảnh báo kiểu **input to histogram_quantile needed to be fixed for monotonicity**, hãy kiểm tra:

- Cùng một nhóm histogram có đầy đủ ranh giới `le` và `+Inf` không?
- Các replica có cùng cấu hình bucket hoặc bị rollout lệch phiên bản không?
- Có nhãn định danh bị loại trước ingest khiến các bucket của nhiều nguồn trộn sai không?
- Có exporter tự sản xuất bucket không cộng dồn, hoặc một quy tắc metric relabeling làm mất dữ liệu không?

**Không “chữa” bằng cách xóa nhãn `le`**: làm vậy phá danh tính các bucket và khiến histogram không còn cấu trúc để nội suy.

### 11.5. Không có quan sát và các giá trị không xác định

Nếu histogram không có quan sát trong cửa sổ, số tăng của bucket có thể đều bằng 0, và quantile có thể là **NaN**. Nếu selector không khớp series nào, biểu thức có thể trả **vector rỗng**. Hai tình trạng này khác nhau:

- **NaN:** có một phép tính nhưng không xác định được phân vị có nghĩa từ dữ liệu.
- **Vector rỗng:** không có histogram phù hợp hoặc không đủ cấu trúc/mẫu để tạo phần tử kết quả.

Không nên tự chuyển mọi trường hợp NaN hoặc no-data thành **0 giây**: 0 là một latency có ý nghĩa khác hoàn toàn với “không đo được”. Với alert, cần quy định riêng về traffic thấp, mất target và thiếu series.

### 11.6. Các giới hạn của đối số `φ`

`histogram_quantile(φ, ...)` cần một mức phân vị hợp lệ trong đoạn [0,1]. Các trường hợp `φ < 0` hay `φ > 1` có quy tắc đầu ra đặc biệt trong PromQL (có thể là vô cực âm/dương), không phải percentile cần dùng để vận hành. Đối với p50/p95/p99, nên viết rõ `0.50`, `0.95`, `0.99` và không nhầm với `50`, `95`, `99`.

**Lưu ý:** `histogram_quantile(95, ...)` không phải p95. Dùng `0.95`.

## 12. Classic histogram và native histogram khác nhau thế nào khi tính phân vị?

Prometheus còn hỗ trợ **native histogram**, trong đó một mẫu histogram có thể mang cấu trúc bucket/count bên trong thay vì nhiều series float `_bucket{le="..."}`. Hàm `histogram_quantile()` hỗ trợ hai dạng, nhưng cách xây vector đầu vào khác nhau.

| Chủ đề | Classic histogram | Native histogram |
| --- | --- | --- |
| Dữ liệu đầu vào | Các series `_bucket{le=...}`, `_count`, `_sum` | Histogram sample có cấu trúc bucket/count |
| Khi `sum by(...)` | **Phải giữ `le`** cho từng histogram | **Không cần `le`**; `sum` gộp histogram samples |
| Truy vấn p95 | `histogram_quantile(0.95, sum by(le)(rate(foo_bucket[5m])))` | `histogram_quantile(0.95, sum(rate(foo[5m])))` |
| Nội suy | Tuyến tính trong classic bucket hữu hạn | Phụ thuộc schema native; bucket tiêu chuẩn có thể dùng nội suy dạng exponential |
| Chi phí series | Mỗi `le` là một series riêng | Có thể giảm số series, nhưng chi phí lưu/đọc một sample histogram khác float |

**Classic:**

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

**Native (chỉ khi metric thực sự là native histogram):**

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_server_requests_seconds{
      job="checkout-spring"
    }[5m])
  )
)
```

Không dùng biểu thức native với tên metric không tồn tại hoặc chỉ xuất classic `_bucket`. Cũng không được tự loại `le` của classic để mô phỏng native. Hãy xem metric type trong exposition, phiên bản Prometheus và cấu hình ingest. Khi nâng cấp từ client hoặc pipeline classic sang native/NHCB, cần kiểm tra lại query, quy tắc histogram, label sets và cách ước lượng.

### 12.1. Vì sao cách nội suy của native không luôn giống classic?

Classic histogram lưu bucket rời rạc với các upper bounds, nên khi phân vị nằm trong bucket hữu hạn, Prometheus giả định nội suy tuyến tính. Native histogram có thể lưu bucket theo **sơ đồ chia độ rộng mũ** (*standard exponential bucket schema*) và sử dụng nội suy phù hợp với cấu trúc đó, hoặc nội suy tuyến tính với custom buckets. Vì vậy không thể kỳ vọng cùng một số p95 chính xác khi chuyển giữa hai biểu diễn dù dữ liệu gốc giống nhau.

Một tiêu chí kiểm thử khi migration không nên là **“p95 phải giống hệt đến 4 chữ số”**. Hãy kiểm tra xu hướng, sai số phù hợp bucket layout và SLO nghiệp vụ, đồng thời hiểu thay đổi estimator.

## 13. Thiết kế bucket dựa trên SLO và quản lý cardinality

Tính p95/p99 chính xác tới mức hữu ích phụ thuộc trước hết vào **cách đặt ranh giới bucket ở exporter**.

Giả sử dịch vụ checkout có mục tiêu:

- 99% request hoàn tất trong **300 ms**.
- Cần điều tra nhóm request **trên 1 giây**.
- Thời gian bình thường nằm trong khoảng **30–250 ms**, nhưng vẫn có tail vài giây.

Một bộ ranh giới hữu hạn gợi ý:

```text
0.05, 0.10, 0.20, 0.25, 0.30, 0.40, 0.50, 1.0, 2.0, 3.0 (giây)
+Inf (bắt buộc cho classic histogram)
```

Không có bộ bucket “chuẩn” cho mọi dịch vụ. Nếu hệ thống xử lý batch kéo dài hàng chục giây, các ranh giới trên quá ngắn; nếu API yêu cầu latency dưới 20 ms, bucket thấp nhất 50 ms quá thô. **Chọn bucket sát vùng cần quyết định**: SLO threshold và những dải tail bạn thực sự muốn phân biệt.

### 13.1. Sai số bị chi phối bởi độ rộng bucket

Với bộ dữ liệu ở phần 4, p95 nằm trong `(0.3, 0.5]`. Ta chỉ biết p95 thực tế nằm đâu đó trong dải **200 ms** rộng này, chứ không biết chính xác request thứ 950 mất bao lâu.

Nếu muốn đo được p95 tinh hơn quanh 450–500 ms, có thể thêm ranh giới 0.4, 0.45, 0.5 s. Nhưng mỗi ranh giới bổ sung làm tăng số series bucket trên **mỗi tổ hợp nhãn**.

Nếu SLO là 300 ms, một bucket đúng **`le="0.3"`** rất hữu ích vì nó cho phép đo tỷ lệ đạt ngưỡng **không cần nội suy**.

### 13.2. Ước lượng số series classic histogram

Giả sử instrumentation tạo:

- 12 URI template.
- 4 HTTP method.
- 5 status code đang xuất hiện.
- 20 instance.
- 15 ranh giới bucket **tính cả `+Inf`**.

Số tổ hợp nhãn tối đa theo giả định mọi tổ hợp đều xuất hiện:

```text
12 × 4 × 5 × 20 = 4.800 tổ hợp nhãn
4.800 × (15 bucket + 1 _sum + 1 _count)
      = 81.600 series
```

Con số này là **ước lượng lý thuyết cho các chiều đã giả định**, không phải số series đảm bảo có trong thực tế. Một số tổ hợp không xuất hiện hoặc exporter còn thêm nhãn khác; bản histogram khác cũng có thể xuất thêm series. Tuy nhiên nó cho thấy việc tăng số bucket và nhãn **nhân chi phí lẫn nhau**.

Rủi ro kéo theo:

- Thêm nhiều bucket làm tăng memory/cost của instrumentation phía ứng dụng.
- Prometheus phải scrape/parse/ingest nhiều samples hơn.
- TSDB, remote write và PromQL có thể dùng nhiều CPU, RAM và storage hơn.
- Nếu một route bị instrument bằng URI có ID động, cardinality có thể tăng cực nhanh, vượt xa dự đoán.

### 13.3. Khuyến nghị cân bằng

1. Tập trung histogram chi tiết vào **những meter thực sự phục vụ SLI/SLO**.
2. Dùng **nhãn có số giá trị hữu hạn**: method, status, URI template, service, namespace; không gắn request ID, session ID, user ID.
3. Cấu hình min/max expected value và các SLO buckets có ý nghĩa, tránh bật hàng trăm bucket không cần thiết.
4. Theo dõi `scrape_samples_scraped`, số series bucket và thời gian scrape trước–sau thay đổi.
5. Giữ cấu hình bucket nhất quán khi rollout nhiều replica; nếu đổi layout, canary và kiểm tra kỹ phép tổng hợp.

**Không xóa ngẫu nhiên một số bucket ở metric relabeling** rồi vẫn dùng truy vấn p95 cũ. Nếu thật sự cần ít bucket hơn, ưu tiên thay đổi cách exporter cấu hình phân phối ở nguồn, đồng thời kiểm tra lại các SLO/panel phụ thuộc ranh giới đã xóa.

## 14. Quy trình debug p95 rỗng, NaN hoặc bất thường

Khi `histogram_quantile()` trả không có dữ liệu, số âm/kỳ lạ hoặc nhảy vọt sau deployment, hãy kiểm tra **theo tầng**, không sửa trực tiếp ngưỡng alert trước.

```mermaid
flowchart TD
    A["p95/p99 bất thường hoặc không có dữ liệu"] --> B{"Target scrape thành công?"}
    B -->|Không| C["Xem up, Targets, HTTP, timeout, auth"]
    B -->|Có| D{"Exporter thực sự có _bucket và +Inf?"}
    D -->|Không| E["Kiểm tra Micrometer config và phiên bản registry"]
    D -->|Có| F{"Bucket vào TSDB đầy đủ?"}
    F -->|Không| G["Kiểm tra metric relabel, sample limits, lỗi ingest"]
    F -->|Có| H{"rate và sum by le hợp lệ?"}
    H -->|Không| I["Kiểm tra cửa sổ, counter reset, le, labels, số request"]
    H -->|Có| J{"Bucket nhất quán và đủ độ phân giải?"}
    J -->|Không| K["So layout giữa replicas, cardinality và monotonicity"]
    J -->|Có| L["Xem lỗi nội suy, traffic filter, SLO và đơn vị"]
```

### 14.1. Bộ truy vấn chẩn đoán theo thứ tự

**Bước 1 — Target có UP không?**

```promql
up{job="checkout-spring"}
```

**Bước 2 — Có series bucket được ingest không?**

```promql
http_server_requests_seconds_bucket{job="checkout-spring"}
```

**Bước 3 — Có bucket `+Inf` và bucket tại SLO không?**

```promql
http_server_requests_seconds_bucket{
  job="checkout-spring",le="+Inf"
}
```

```promql
http_server_requests_seconds_bucket{
  job="checkout-spring",le="0.3"
}
```

**Bước 4 — Đếm số bucket được công bố theo instance:**

```promql
count by (instance) (
  http_server_requests_seconds_bucket{
    job="checkout-spring"
  }
)
```

Số đếm ở đây còn phụ thuộc vào số tổ hợp `uri,method,status` trên mỗi instance. Các instance không nhất thiết có số series bucket y hệt nhau khi traffic khác nhau; so sánh cùng nhóm nhãn cụ thể nếu cần xác định chênh lệch cấu hình.

**Bước 5 — Tính tốc độ từng bucket trước tổng hợp:**

```promql
rate(http_server_requests_seconds_bucket{
  job="checkout-spring",uri="/checkout"
}[5m])
```

**Bước 6 — Cộng theo `le` và nhìn hình dạng phân phối:**

```promql
sum by (le) (
  rate(http_server_requests_seconds_bucket{
    job="checkout-spring",uri="/checkout"
  }[5m])
)
```

Các giá trị sau cộng vẫn phải có thứ tự cộng dồn **không giảm** theo `le`, trong sai số số học có thể xảy ra. Nếu bucket `le="0.5"` thấp hơn `le="0.3"` một lượng rõ ràng, hãy điều tra dữ liệu, nhãn, layout và relabeling.

**Bước 7 — Cuối cùng mới tính p95:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring",uri="/checkout"
    }[5m])
  )
)
```

Một kết quả rỗng ở **bước 2** không phải lỗi nội suy; đó là thiếu dữ liệu đầu vào. Một tập bucket không nhất quán ở **bước 6** không nên được “sửa” bằng cách đặt p95 về 0.

### 14.2. Kiểm tra mật độ request

Nếu lưu lượng quá thấp, p99 có thể dao động rất mạnh. Kiểm tra tốc độ tổng:

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="checkout-spring",uri="/checkout"
  }[5m])
)
```

Một phép ước lượng số request trong 5 phút:

```promql
sum(
  increase(http_server_requests_seconds_count{
    job="checkout-spring",uri="/checkout"
  }[5m])
)
```

`increase()` xử lý reset và có ngoại suy nên **không bắt buộc là số nguyên**, dù các quan sát request ngoài đời là số đếm nguyên. Không nhầm kết quả này với số samples được scraper thu thập: đó là số lần **request nghiệp vụ**, còn scrape là số lần lấy metric.

### 14.3. So sánh giữa exporter và Prometheus

Nếu exporter HTTP có bucket nhưng PromQL không thấy:

- Xem đúng `metrics_path`, `scheme`, target port và thông tin lỗi trong **Status → Targets**.
- Kiểm tra cấu hình `metric_relabel_configs` có `drop` các series `_bucket` hoặc nhãn `le`.
- Kiểm tra giới hạn như `sample_limit`, nhãn bị relabeling và thông báo ingest error.
- Đối chiếu timestamp: metric có đủ mẫu mới trong cửa sổ `[5m]` không?
- Nếu exporter cung cấp timestamp riêng cũ, `up=1` không chắc metric nghiệp vụ hiện hành.

**Lỗi phổ biến:** vô tình viết:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: le
```

Cấu hình như vậy làm mất định danh các bucket của cùng histogram, có nguy cơ tạo series trùng nhãn và mất mẫu. **Không dùng `labeldrop` cho `le`** để giảm cardinality.

## 15. Đưa phân vị vào recording và alerting rules

### 15.1. Recording rules cho p50/p95/p99 theo service

Một file rules minh họa:

```yaml
groups:
  - name: checkout-latency
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds:p50_rate5m
        expr: |
          histogram_quantile(
            0.50,
            sum by (service, le) (
              rate(http_server_requests_seconds_bucket{
                job="checkout-spring"
              }[5m])
            )
          )

      - record: service:http_request_duration_seconds:p95_rate5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, le) (
              rate(http_server_requests_seconds_bucket{
                job="checkout-spring"
              }[5m])
            )
          )

      - record: service:http_request_duration_seconds:p99_rate5m
        expr: |
          histogram_quantile(
            0.99,
            sum by (service, le) (
              rate(http_server_requests_seconds_bucket{
                job="checkout-spring"
              }[5m])
            )
          )
```

Đây là bộ recording rules giúp dashboard đọc phân vị đã được tính định kỳ, giảm việc lặp biểu thức dài. Chúng không tự làm phân vị chính xác hơn hay bù dữ liệu thiếu. Kiểm tra rằng nhãn `service` tồn tại và đủ phân biệt workload; nếu nhiều cluster trùng `service`, phải nhóm thêm `cluster`/`namespace` phù hợp.

### 15.2. Alert p95 cao với điều kiện đủ lưu lượng

Một ví dụ alert khi p95 vượt **500 ms** và service có ít nhất **1 request/giây** trong cùng cửa sổ:

```yaml
groups:
  - name: checkout-latency-alerts
    rules:
      - alert: CheckoutHighP95Latency
        expr: |
          (
            histogram_quantile(
              0.95,
              sum by (service, le) (
                rate(http_server_requests_seconds_bucket{
                  job="checkout-spring"
                }[5m])
              )
            ) > 0.5
          )
          and on(service)
          (
            sum by (service) (
              rate(http_server_requests_seconds_count{
                job="checkout-spring"
              }[5m])
            ) >= 1
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "p95 độ trễ của {{ $labels.service }} vượt 500 ms"
          description: "Kiểm tra bucket, lưu lượng, p99 và tỷ lệ đạt SLO."
```

Giải thích:

- `> 0.5` dùng đơn vị **giây**, nên ngưỡng tương đương **500 ms**.
- `and on(service)` yêu cầu service xuất hiện **ở cả hai nhánh**: p95 cao và lưu lượng đủ lớn.
- `[5m]` là cửa sổ tính histogram, còn `for: 10m` yêu cầu biểu thức tiếp tục thỏa qua các lần đánh giá đủ lâu; không hoán đổi ý nghĩa.
- Ngưỡng 1 request/giây chỉ là ví dụ; SLO thực có thể cần mức traffic, khoảng và quy tắc loại exception khác.
- Nếu một service mất toàn bộ histogram, biểu thức có thể **rỗng** thay vì firing. Cần alert riêng cho `up`, số target mong đợi và no-data.

### 15.3. Kiểm tra cấu hình rules

```bash
promtool check rules checkout-latency.rules.yml
```

Lệnh kiểm tra cú pháp/rule file, **không chứng minh dữ liệu bucket thực tế đầy đủ** hay phân vị đúng với SLO. Phải kiểm thử query trên dữ liệu staging/canary và xem nhãn/phạm vi traffic trước khi bật cảnh báo rộng.

### 15.4. Khi nào nên alert bằng tỷ lệ SLO thay vì p95?

Nếu định nghĩa SLO là “99% request ≤ 300 ms”, có thể alert trực tiếp khi **tỷ lệ đạt SLO thấp hơn 0.99**, trên lưu lượng đủ:

```promql
(
  sum by (service) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring",le="0.3"
    }[5m])
  )
  /
  sum by (service) (
    rate(http_server_requests_seconds_count{
      job="checkout-spring"
    }[5m])
  )
) < 0.99
```

Biểu thức này đo **đúng tỷ lệ ở ranh giới 300 ms**, không cần nội suy p99. Tuy nhiên cần thêm điều kiện traffic tối thiểu, kiểm tra rằng **mọi instance** có bucket `le="0.3"`, và thống nhất cách loại request không hợp lệ trước khi dùng trong production. Với cảnh báo SLO chuyên nghiệp, còn cần cân nhắc burn rate theo các cửa sổ phù hợp, không chỉ một ngưỡng 5 phút.

## 16. Bài lab từ exporter tới kết quả p95

Mục tiêu lab: **tạo và kiểm tra một histogram độ trễ có ít nhất bốn ranh giới hữu hạn, đọc kết quả ở Prometheus rồi so với tính toán bằng tay**.

### Bước 1 — Bật metric

Ở môi trường lab/staging Spring Boot, thêm Actuator, registry Prometheus và cấu hình histogram cho `http.server.requests` theo phần 5. Nếu ứng dụng đã có histogram, chỉ kiểm tra cấu hình chứ không cần khai báo lần hai.

Tạo một endpoint nghiệp vụ thử nghiệm có độ trễ và traffic kiểm soát. **Không tạo endpoint sleep tùy ý trên production** chỉ để sinh dữ liệu; thời gian chờ do client nhập có thể biến nó thành điểm gây DoS.

### Bước 2 — Phát sinh request

Một ví dụ shell Unix (chỉ chạy khi endpoint đã tồn tại và được phép thử nghiệm):

```bash
for i in 1 2 3 4 5 6 7 8 9 10; do
  curl -fsS -o /dev/null http://localhost:8080/checkout
done
```

Đây chỉ là vài request ban đầu để kích hoạt meter; p99 từ 10 request **không nên coi ổn định về mặt thống kê**. Muốn đối chiếu phân vị, dùng workload đủ lớn trong môi trường riêng và quan sát kết quả trên nhiều kỳ scrape.

### Bước 3 — Đọc endpoint metrics

```bash
curl -fsS http://localhost:8080/actuator/prometheus \
  | grep -E '^http_server_requests_seconds_(bucket|count|sum)'
```

Ghi lại ranh giới `le` thật, nhất là `0.1`, `0.3`, `0.5`, `1.0` và `+Inf` nếu đã cấu hình. Không giả định mọi registry phiên bản đều xuất **đúng** bộ ranh giới đó nếu chưa kiểm tra.

### Bước 4 — Kiểm tra target Prometheus

Mở **Status → Targets** và kiểm tra:

- Target có `up=1` không?
- `metrics_path` có trỏ đúng `/actuator/prometheus` không?
- Scrape interval/timeout có đủ cho exporter không?
- Có một target cho **mỗi replica** cần giám sát không?

### Bước 5 — Truy vấn bucket raw, tốc độ và p95

Chạy lần lượt:

```promql
http_server_requests_seconds_bucket{job="checkout-spring"}
```

```promql
sum by (le) (
  rate(http_server_requests_seconds_bucket{
    job="checkout-spring"
  }[5m])
)
```

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

Ở bước này, nếu bucket raw đã có nhưng rate rỗng, hãy kiểm tra **số mẫu scrape trong 5 phút**, không vội kết luận `histogram_quantile` hỏng.

### Bước 6 — Đọc p50/p95/p99 cạnh nhau

Trong Grafana, dùng ba panel có cùng:

- Query range và cửa sổ `[5m]`.
- Bộ lọc `job/service/uri/status`.
- Đơn vị hiển thị **seconds** hoặc chuyển có kiểm soát sang ms.
- Aggregation tương ứng cùng tập replica.

Nếu p99 tăng còn p50 giữ nguyên, có thể tail latency đang xấu đi với một nhóm request ít hơn. Nhưng kiểm tra cả **traffic volume và histogram layout** trước khi kết luận từ đồ thị.

### Bước 7 — So với dữ liệu đối chứng

Sử dụng bảng 1.000 request ở phần 4 để tính bằng tay. Có thể lập một **bộ dữ liệu mô phỏng** với chính các bucket tăng thêm và so kết quả `histogram_quantile` theo phép nội suy, nhưng phải phân biệt bộ số liệu mô phỏng với counter lifetime thật từ ứng dụng.

**Tiêu chí đạt:** giải thích được vì sao p50 khoảng 150 ms, p95 khoảng 487,5 ms, p99 khoảng 1 giây trên bộ dữ liệu đối chứng; chứng minh được histogram trên endpoint thật chứa đủ `+Inf` và các ranh giới; truy vấn production-like dùng đúng `rate → sum by le → histogram_quantile`.

## 17. Bài tập vận dụng có đáp án

### Bài 1 — Tính p50 và p95 bằng tay

Một histogram giả lập có **100 request** trong cửa sổ, bucket cumulative:

| `le` (giây) | Tổng request ≤ `le` |
| --- | ---: |
| 0.1 | 20 |
| 0.2 | 60 |
| 0.5 | 90 |
| 1.0 | 100 |
| +Inf | 100 |

**Câu hỏi:** Tính p50 và p95 theo nội suy tuyến tính classic histogram; ghi kết quả bằng giây và mili giây.

**Đáp án p50:** vị trí `0.5 × 100 = 50` nằm trong (0.1,0.2] vì count tăng 20 → 60:

```text
p50 ≈ 0.1 + (50 - 20)/(60 - 20) × (0.2 - 0.1)
    ≈ 0.175 s = 175 ms
```

**Đáp án p95:** vị trí `95` nằm trong (0.5,1.0] vì count tăng 90 → 100:

```text
p95 ≈ 0.5 + (95 - 90)/(100 - 90) × (1.0 - 0.5)
    ≈ 0.75 s = 750 ms
```

Hai kết quả là **ước lượng**; dữ liệu bucket không cho biết chính xác thời lượng từng request nằm trong các khoảng đó.

### Bài 2 — So với SLO 300 ms

Dùng lại dữ liệu đối chứng phần 4: trong 1000 request, 800 request ≤ 300 ms.

**Câu hỏi:** Mục tiêu “99% request ≤ 300 ms” đã đạt chưa? Trong 1000 request, có bao nhiêu request chậm hơn 300 ms?

**Đáp án:** Tỷ lệ đạt ngưỡng là `800/1000 = 0.80`, tức **80%**, thấp hơn 99%. Có **200** request chậm hơn 300 ms. Đo tỷ lệ này bằng bucket `le="0.3"` chia `_count`; **không** cần nội suy p99 mới biết SLO chưa đạt.

### Bài 3 — Vì sao không lấy trung bình p95 giữa các instance?

Replica A phục vụ 100 request, tất cả 100 ms. Replica B phục vụ 900 request, tất cả 2 giây.

**Câu hỏi:** p95 thực của toàn dịch vụ có gần trung bình `(0.1+2)/2 = 1.05s` không?

**Đáp án:** **Không**. Khoảng 90% request nằm ở B, có latency 2 giây, nên p95 **thực** của tổng 1000 quan sát là 2 giây. Classic histogram sẽ ước lượng gần mức đó tùy layout bucket, nhưng không thể tìm bằng cách lấy trung bình các p95 riêng. Công thức đúng là **cộng các bucket chuẩn hóa từ mọi instance rồi chạy `histogram_quantile()`**.

### Bài 4 — Viết PromQL p95 theo service

Bạn có classic histogram `http_server_requests_seconds_bucket` mang các nhãn `cluster`, `service`, `instance`, `uri`, `method`, `status`, `le`.

**Yêu cầu:** tính p95 mỗi service trong từng cluster qua 5 phút; **không** để replica hoặc HTTP method tạo phân vị riêng.

**Đáp án:**

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

Vì `instance,uri,method,status` không còn ở phần `by(...)`, query gộp chúng vào cùng phân phối. Nếu mục tiêu là p95 request thành công riêng cho từng URI, cần giữ `uri` và lọc `status` phù hợp; không được áp dụng truy vấn trên cho mọi SLI mà không định nghĩa quần thể quan sát.

### Bài 5 — Nhận diện truy vấn sai vì mất nhãn `le`

Đồng nghiệp viết:

```promql
histogram_quantile(
  0.99,
  sum by (service) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

**Câu hỏi:** Sai ở đâu?

**Đáp án:** `sum by(service)` **đã loại nhãn `le`**; dữ liệu classic histogram mất các ranh giới bucket. Sửa bằng `sum by(service,le)`. Điều này khác với native histogram, nơi bucket nằm trong sample nên cách nhóm **không cần `le`**.

### Bài 6 — Phân biệt thiếu bucket và không có traffic

Giả sử `up{job="checkout-spring"}=1`, nhưng p99 trả NaN. Hãy đưa ra ít nhất ba cách kiểm tra.

**Đáp án:**

1. Query raw `http_server_requests_seconds_bucket` xem histogram có tồn tại, có `+Inf` và ít nhất các ranh giới cần thiết không.
2. Query `sum by(le)(rate(...[5m]))` xem tốc độ bucket có dữ liệu, có nhiều mẫu scrape, có tính cộng dồn không.
3. Query `sum(rate(http_server_requests_seconds_count[5m]))` xem có request mới trong cửa sổ không; nếu count-rate bằng 0, phân vị có thể không xác định.
4. Đối chiếu exporter HTTP với Prometheus để tìm bucket bị drop bởi `metric_relabel_configs` hoặc lỗi ingest.
5. Kiểm tra liệu pipeline có đang ingest **native histogram** thay vì classic series `_bucket`.

Không sửa bằng cách tự thay NaN thành 0 ms rồi coi kết quả là dịch vụ nhanh.

### Bài 7 — Tại sao p99.9 bị giới hạn ở 1 giây?

Histogram có bucket cao nhất hữu hạn `le="1.0"` với count 990, bucket `+Inf` với count 1000.

**Câu hỏi:** Nếu 10 request trên 1 giây thật sự kéo dài tới 10 giây, classic `histogram_quantile(0.999,...)` có khẳng định được p99.9 thực tế bằng 1 giây không?

**Đáp án:** **Không.** Vị trí p99.9 là 999, rơi vào bucket `+Inf`. Hàm không có upper bound hữu hạn để nội suy nên trả ranh giới hữu hạn ngay trước đó (1 giây). Đây là **giới hạn thông tin của layout bucket**, không phải bằng chứng tail đã bị giới hạn ở 1 giây. Cần thêm bucket hữu hạn ở các mốc như 2, 5 hoặc 10 giây nếu muốn phân biệt tail xa hơn.

### Bài 8 — Tính tốc độ trước hay cộng bucket trước?

Hai instance có histogram counter, một instance vừa restart. Đồng nghiệp đề xuất tổng các bucket raw ở hai instance trước rồi mới áp dụng phép tính tốc độ.

**Đáp án:** Cách đó có thể làm mất dấu hiệu counter reset của một instance vì instance còn lại đang tăng. Dùng:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

Theo đúng thứ tự **rate trên từng series** → **sum theo `le`** → **quantile**. Không trộn backend qua load balancer trước tầng scrape.

### Bài 9 — Nhận diện cardinality

Ứng dụng có 10 URI, 3 method, 4 status code, 8 instance và 20 bucket tính cả `+Inf`. Giả sử mọi tổ hợp xuất hiện, có `_sum` và `_count`.

**Đáp án:** `10 × 3 × 4 × 8 = 960` tổ hợp nhãn. Mỗi tổ hợp có `20 + 2 = 22` series, tức **21.120 series**. Đây là phép tính giả lập; khi gắn thêm `user_id` có hàng triệu giá trị, cardinality còn tăng đáng kể và gây chi phí ingest/TSDB lớn.

## 18. Ma trận lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Có `_count` nhưng không có `_bucket` | Chưa bật percentile histogram/SLO buckets hoặc tên meter khác | Kiểm tra cấu hình Micrometer và exposition thật |
| p95 rỗng dù `up=1` | Thiếu metric, range quá ngắn, relabel drop, sai nhãn | Đọc raw series, rate, sample count, Targets |
| p95 NaN | Histogram không có quan sát, không đủ bucket hoặc cấu trúc sai | Xem `+Inf`, count-rate, monotonicity |
| p95/p99 giống nhau đáng ngờ | Quantile cùng rơi trong bucket rộng hoặc `+Inf` | Mở rộng bucket ở vùng tail, kiểm tra lưu lượng |
| p99 bằng upper bound hữu hạn lớn nhất | Phân vị rơi vào bucket `+Inf` | Thêm bucket hữu hạn ở vùng latency cao hơn |
| p95 thay đổi sau scale | Nhóm sai, chỉ query một instance hoặc scrape qua LB | Gộp bucket của từng instance theo `le` |
| p95 toàn dịch vụ khác trung bình p95 replica | Quantile không có tính tuyến tính | Không lấy `avg(p95)`; gộp histogram trước |
| Cảnh báo sai vì một replica thiếu bucket 300 ms | Tử số SLO không đủ mọi instance, mẫu số vẫn có | Chuẩn hóa layout bucket trên tất cả replica |
| Sai đơn vị giữa giây và ms | Nhân 1000 sai tầng hoặc hiển thị sai unit | Kiểm tra đơn vị raw metric, chọn một nơi chuyển |
| Series bucket bùng nổ | Nhiều bucket × labels động × replicas | Giảm nhãn động, tối ưu bucket, đo cardinality |
| Monotonicity warning | Bucket không nhất quán hoặc sai số float | So raw/rate/sum, xem cấu hình từng instance |
| Native histogram không có `_bucket` | Pipeline đang xuất/ingest native thay classic | Dùng truy vấn native phù hợp, không tự xóa `le` |

## 19. Checklist triển khai và vận hành

| Điểm kiểm tra | Tiêu chí hoàn thành |
| --- | --- |
| Metric đúng kiểu? | Biết rõ classic `_bucket` hay native histogram sample |
| Đúng đơn vị? | Prometheus metric duration thường bằng **giây**; panel hiển thị nhất quán |
| Bucket đầy đủ? | Có `+Inf`, các ranh giới quan trọng và cấu trúc cộng dồn |
| Ranh giới SLO tồn tại? | Có bucket đúng `le` của ngưỡng nghiệp vụ |
| Scrape đúng nguồn? | Từng instance/Pod có target riêng, không trộn qua LB |
| `rate` trước `sum`? | Reset counter được xử lý trên từng series gốc |
| `le` được giữ? | `sum by(le,...)` với classic histogram |
| Phạm vi traffic rõ? | Đúng `service,uri,method,status,cluster` theo SLI |
| Không trung bình các p95? | Tổng hợp bucket trước rồi mới tính quantile |
| Số request đủ? | Cửa sổ đủ scrape và đủ quan sát cho p99 hữu ích |
| Zero traffic/no-data rõ? | Có cách xử lý riêng cho NaN, thiếu mẫu và mất target |
| Bucket layout nhất quán? | Các replica có ranh giới tương thích khi gộp |
| Chi phí cardinality hợp lý? | Đã đo series, sample rate và tải TSDB |
| Rules có được thử nghiệm? | Đã kiểm tra cú pháp, dữ liệu staging/canary và ngưỡng |
| Có kênh điều tra tail? | Trace/log hoặc ranh giới bucket bổ trợ cho request cực chậm |

## 20. Kết luận

**`histogram_quantile()` trả lời “phân vị ước lượng của phân phối quan sát là bao nhiêu?”, không trả lời “trung bình là bao nhiêu?” hay “có chính xác bao nhiêu phần trăm đạt SLO?”.** Với classic histogram, dữ liệu đầu vào là các bucket counter **cộng dồn** được phân biệt bằng nhãn `le`; thứ tự tính quan trọng:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

**Ba nguyên tắc then chốt:**

1. **`rate` từng series trước `sum by(le)`**, để xử lý reset rồi mới cộng phân phối từ các replica.
2. **Giữ ranh giới bucket và tổng hợp đúng quần thể request**, không trung bình các p95 riêng.
3. **Hiểu giới hạn nội suy và chi phí bucket**: nếu bucket rộng hoặc thiếu ranh giới tail, p99 không thể tự suy ra chi tiết mà exporter chưa đo.

Trong vận hành Prometheus, dùng p50/p95/p99 cùng số request, tỷ lệ đạt bucket SLO, trạng thái scrape, Grafana và dữ liệu trace/log để đưa ra kết luận có căn cứ. Khi một chỉ số phân vị bất thường, kiểm tra từ **endpoint exporter → series bucket TSDB → rate → sum → histogram_quantile** trước khi thay đổi alert hoặc cấu hình.

### Tài liệu tham khảo chính thức

- [Prometheus — Query functions: histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile): cú pháp, nội suy, cấu trúc classic/native histogram và các tình huống đặc biệt.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): bucket cộng dồn, quantile, SLO và vì sao không trung bình quantile.
- [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): schema, mẫu native histogram và các vấn đề độ phân giải.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range vector, selector, kiểu dữ liệu và thời điểm đánh giá.
- [Prometheus — Query functions: rate và increase](https://prometheus.io/docs/prometheus/latest/querying/functions/): counter reset, ngoại suy và thứ tự trước aggregation.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): lưu kết quả truy vấn phân phối và tái sử dụng theo nhãn.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): điều kiện alert, `for` và đánh giá theo chu kỳ.
- [Micrometer — Histograms and percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): công bố bucket, `publishPercentileHistogram()` và `serviceLevelObjectives()`.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): tự động đo HTTP, cấu hình distribution và endpoint Prometheus Actuator.
