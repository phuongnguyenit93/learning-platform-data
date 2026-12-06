# Giữ nhãn le khi tổng hợp histogram cổ điển giữa các instance trong PromQL

## 1. Bài toán: p95 toàn dịch vụ khi có nhiều replica

Một dịch vụ checkout chạy ba instance và mỗi instance xuất classic histogram đo thời gian xử lý request. Grafana cần hiển thị **p95 latency của toàn dịch vụ**, không phải p95 riêng từng máy.

Có hai cách làm thường bị nhầm:

1. Tính p95 của từng instance, sau đó lấy trung bình các p95.
2. Gộp các bucket tương ứng của những instance trước, rồi dùng `histogram_quantile()` một lần trên histogram đã gộp.

**Cách 2 mới là mô hình đúng để ước lượng phân vị của toàn bộ observations bằng classic histogram.** Khi tổng hợp các bucket, bắt buộc **giữ nhãn `le`** — nhãn biểu thị ranh giới trên của từng bucket.

Câu lệnh cốt lõi:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Nếu cần giữ phạm vi từng service, cluster hoặc namespace, thêm các nhãn định danh đó vào `by(...)`:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, namespace, service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Bài học thuộc chương **Truy vấn phân phối**, module vận hành Prometheus: từ scrape, thiết kế labels, cardinality, TSDB đến PromQL, recording/alerting rules và Grafana. Nội dung tập trung vào **vì sao `le` không được đánh rơi**, cách gộp đúng giữa instances, kiểm tra dữ liệu và những sai lầm khiến dashboard/SLO lệch.

### Mục tiêu học tập

Sau bài, bạn sẽ có khả năng:

1. Giải thích cấu trúc `_bucket`/`_sum`/`_count` và ý nghĩa bucket **tích lũy** của classic histogram.
2. Phân biệt “gộp những bucket có cùng `le`” với “cộng tất cả bucket vào một số”.
3. Viết đúng thứ tự `rate()` → `sum by (..., le)` → `histogram_quantile()`.
4. Tính p95 tổng từ nhiều instance và chứng minh vì sao trung bình các p95 instance là sai.
5. Chọn bộ nhãn nhóm hợp lý cho service, route, cluster, namespace và HTTP status.
6. Kiểm tra sự nhất quán bucket boundaries và sự hiện diện của bucket `+Inf`.
7. Phân biệt p95 histogram với mean latency và tỷ lệ đạt ngưỡng SLO.
8. Chẩn đoán query rỗng, `NaN`, số liệu quá cao, thiếu replica hoặc sai đơn vị.
9. Đánh giá tác động của bucket count × labels × instances đến cardinality và chi phí.
10. Thực hành với hai exporters giả lập có thể scrape, tổng hợp và tính quantile.

## 2. Classic histogram thực chất là những counter nào?

Một classic histogram `http_request_duration_seconds` thường tạo ra:

- `http_request_duration_seconds_bucket{le="..."}`: các counter cho số observations có giá trị **nhỏ hơn hoặc bằng** ranh giới bucket.
- `http_request_duration_seconds_count`: tổng số observations đã được ghi.
- `http_request_duration_seconds_sum`: tổng giá trị các observations; với duration, đơn vị thường là giây.

Ví dụ một instance vừa xử lý 100 requests:

```text
# HELP http_request_duration_seconds Request duration
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{instance="a",le="0.1"}   50
http_request_duration_seconds_bucket{instance="a",le="0.3"}   90
http_request_duration_seconds_bucket{instance="a",le="0.6"}   98
http_request_duration_seconds_bucket{instance="a",le="+Inf"} 100
http_request_duration_seconds_sum{instance="a"}                16.5
http_request_duration_seconds_count{instance="a"}             100
```

Số liệu chỉ là ví dụ minh họa. Một phản hồi exporter thật sẽ có thêm nhãn và các mẫu xuất theo chuẩn exposition thích hợp.

### 2.1. `le` là gì?

`le` viết tắt của *less than or equal*. Với `le="0.3"`, counter bucket đếm **tất cả** requests có duration **≤ 0,3 giây**.

| Series bucket | Giá trị | Ý nghĩa |
| --- | ---: | --- |
| `le="0.1"` | 50 | 50 requests ≤ 100 ms |
| `le="0.3"` | 90 | 90 requests ≤ 300 ms, **bao gồm** 50 requests ≤ 100 ms |
| `le="0.6"` | 98 | 98 requests ≤ 600 ms |
| `le="+Inf"` | 100 | Tất cả 100 requests, không phụ thuộc duration |

Các bucket **tích lũy**, không phải những khoảng rời nhau:

```text
Duration ≤ 0.1s         : 50
0.1s < Duration ≤ 0.3s  : 90 - 50 = 40
0.3s < Duration ≤ 0.6s  : 98 - 90 = 8
Duration > 0.6s         : 100 - 98 = 2
```

Vì cùng một request ≤100ms được đếm ở **mọi bucket có ranh giới ≥100ms**, phép cộng 50+90+98+100 **không** phải 338 requests. Đó là cộng lặp dữ liệu tích lũy.

### 2.2. Bucket +Inf có vai trò đặc biệt

Trong classic histogram hợp lệ, bucket cao nhất là `le="+Inf"`. Đây là bucket chứa tổng observations; ở trạng thái nhất quán giá trị của nó tương ứng `_count` cho cùng labelset.

`histogram_quantile()` cần bucket `+Inf` để xác định biên trên của phân phối classic. Nếu thiếu `+Inf`, kết quả cho nhóm bucket đó là `NaN` theo quy tắc của hàm.

Một số lỗi làm mất bucket này:

- `metric_relabel_configs` loại những series có `le="+Inf"`.
- Exporter tự viết histogram nhưng không xuất đầy đủ các bucket.
- Query lọc nhầm `le` bằng matcher loại bỏ `+Inf`.
- Một số instances xuất bộ bucket khác và aggregation không được kiểm soát.

**Không tự xóa `+Inf` để giảm series**; đó là một thành phần bắt buộc của mô hình classic histogram.

### 2.3. Phân biệt `le` với nhãn bình thường

`service`, `route`, `method`, `status`, `instance` là các chiều phân tích hay định danh workload. `le` có vai trò **cấu trúc dữ liệu phân phối**: nó định nghĩa ranh giới của bucket.

Một bộ labelset ví dụ:

```text
http_request_duration_seconds_bucket{
  cluster="prod-east",
  namespace="shop",
  service="checkout",
  instance="10.0.1.10:8080",
  route="/api/orders/{id}",
  method="POST",
  status="200",
  le="0.3"
} 900
```

Ở đây `le="0.3"` không phải một phân khúc nghiệp vụ; nó là phần không thể thiếu để Prometheus dựng hình dạng histogram khi tính quantile.

## 3. Tại sao phải giữ `le` khi gộp nhiều instance?

Giả sử cùng service có hai instance:

```text
instance=a, le=0.1 : 50
instance=a, le=0.3 : 90
instance=a, le=0.6 : 98
instance=a, le=+Inf: 100

instance=b, le=0.1 : 40
instance=b, le=0.3 : 95
instance=b, le=0.6 : 99
instance=b, le=+Inf: 100
```

Để tạo phân phối chung, phải **cộng từng ranh giới bucket tương ứng**:

| `le` | Instance a | Instance b | Bucket chung |
| --- | ---: | ---: | ---: |
| 0.1 | 50 | 40 | **90** |
| 0.3 | 90 | 95 | **185** |
| 0.6 | 98 | 99 | **197** |
| +Inf | 100 | 100 | **200** |

Bucket chung cũng tích lũy và hợp lệ: 90 ≤ 185 ≤ 197 ≤ 200.

### 3.1. Dùng sum by(le), không dùng sum trần

Truy vấn tổng hợp **đúng** sau khi có counter rates:

```promql
sum by (le) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

Đầu ra còn **một series cho mỗi ranh giới**. Nhãn `instance` đã bị gộp, nhưng `le` vẫn còn.

Sai:

```promql
sum(
  rate(http_request_duration_seconds_bucket[5m])
)
```

Truy vấn này tính **một tổng duy nhất**, không giữ nhãn `le`. Nó cộng tất cả bucket tích lũy giữa mọi instance — một con số không có ý nghĩa như số request hoặc phân phối latency.

Nếu đưa giá trị đó vào:

```promql
histogram_quantile(
  0.95,
  sum(rate(http_request_duration_seconds_bucket[5m]))
)
```

`histogram_quantile` không có chuỗi float nào mang `le` để dựng classic histogram; kết quả không tạo quantile hợp lệ. Theo tài liệu Prometheus, float samples thiếu `le` được hàm **bỏ qua**.

### 3.2. Cách ghi nhớ trực quan

```mermaid
flowchart TD
    A["Instance A: 4 buckets<br/>le=0.1,0.3,0.6,+Inf"] --> S["rate() trên từng counter"]
    B["Instance B: 4 buckets<br/>le=0.1,0.3,0.6,+Inf"] --> S
    S --> G["sum by (le)<br/>4 buckets đã gộp"]
    G --> Q["histogram_quantile(0.95, ...)<br/>1 số p95 cho cả nhóm"]
    S --> W["sum() bỏ toàn bộ nhãn<br/>chỉ 1 số tổng sai nghĩa"]
    W --> E["Không đủ le để tính quantile"]
```

**Nguyên tắc:** đối với classic histogram, giữ `le` qua mọi bước tổng hợp mà kết quả vẫn được đưa trực tiếp vào `histogram_quantile()`.

## 4. Công thức chuẩn: rate → sum by (..., le) → histogram_quantile

Với classic histogram, cách gộp p95 giữa instances:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Đọc từ trong ra ngoài:

1. `http_request_duration_seconds_bucket[5m]`: lấy 5 phút mẫu bucket counter của từng series.
2. `rate(...[5m])`: tính tốc độ observations/s của **từng bucket counter**, xử lý reset theo series.
3. `sum by (le)(...)`: gộp các instance nhưng **giữ từng ranh giới bucket**.
4. `histogram_quantile(0.95, ...)`: ước lượng p95 từ histogram tổng hợp.

### 4.1. Tại sao tính rate() trước khi sum()?

Mỗi instance có thể restart độc lập, làm bucket counters reset về 0. Nếu cộng raw bucket counters từ nhiều instances rồi mới tính tốc độ, reset của một instance có thể bị che bởi counter tiếp tục tăng ở instance khác.

Mẫu đúng:

```promql
sum by (service, le) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

Không nên viết một phép `rate` trực tiếp trên kết quả `sum` counter raw như giải pháp mặc định. Ngoài những vướng mắc cú pháp PromQL khi dùng subquery, việc tổng hợp trước khiến xử lý reset kém chính xác.

### 4.2. Thứ tự phép toán khác nhau cho kết quả khác nhau

| Biểu thức | Ý nghĩa | Phù hợp p95 gộp? |
| --- | --- | --- |
| `rate(bucket[5m])` | Rate mỗi bucket của mỗi series | Chỉ là bước đầu |
| `sum by(le)(rate(bucket[5m]))` | Histogram rate đã gộp mọi instance | **Đúng đầu vào** cho p95 toàn nhóm |
| `sum by(service,le)(rate(bucket[5m]))` | Histogram rate đã gộp theo từng service | **Đúng** cho p95/service |
| `sum(rate(bucket[5m]))` | Cộng toàn bộ bucket, mất `le` | **Sai** |
| `avg(rate(bucket[5m]))` | Trung bình bucket rates, mất `le` | **Sai** |
| `avg by(le)(rate(bucket[5m]))` | Trung bình từng bucket, không phải tổng observations | Không đại diện đúng lượng traffic khi các nhóm có quy mô khác |
| `avg(histogram_quantile(...))` | Trung bình các p95 instance | **Sai** cho p95 toàn dịch vụ |
| `sum without(instance)(rate(bucket[5m]))` | Giữ mọi nhãn trừ instance, thường giữ `le` | Có thể đúng nếu các nhãn còn lại phù hợp; cần kiểm tra |

Trong báo cáo vận hành, ưu tiên `sum by(<nhóm nghiệp vụ>, le)` vì quy tắc gộp rõ ràng, không vô tình giữ những nhãn mới được instrumentation bổ sung.

## 5. Ví dụ toán học: vì sao trung bình p95 của hai instance là sai?

Cho hai instance, mỗi instance có **100 observations trong cùng một khoảng thời gian**. Các bảng dưới đây dùng **số observations tăng thêm** trong khoảng (như `increase()`), không phải counter tuyệt đối tại một scrape.

| Bucket `le` (giây) | Instance a | Instance b | Cộng hai instance |
| --- | ---: | ---: | ---: |
| 0.1 | 50 | 40 | 90 |
| 0.3 | 90 | 95 | 185 |
| 0.6 | 98 | 99 | 197 |
| +Inf | 100 | 100 | 200 |

### 5.1. Ước lượng p95 riêng instance a

Vị trí phân vị là 95% × 100 = 95 observations. Bucket `le=0.3` có 90; bucket `le=0.6` có 98. P95 nằm trong khoảng 0.3–0.6 giây. Với nội suy tuyến tính của classic histogram:

```text
p95(a) ≈ 0.3 + ((95 - 90) / (98 - 90)) × (0.6 - 0.3)
       = 0.3 + (5/8) × 0.3
       = 0.4875 giây
```

### 5.2. Ước lượng p95 riêng instance b

95% × 100 = 95; bucket `le=0.3` đã có 95 observations. Vì vị trí phân vị nằm đúng ranh giới, phép nội suy cho:

```text
p95(b) ≈ 0.3000 giây
```

### 5.3. Trung bình hai p95 có ra p95 chung không?

Nếu lấy trung bình đơn giản:

```text
(0.4875 + 0.3000) / 2 = 0.39375 giây
```

Nhưng đây chỉ là **trung bình của hai số p95**, không có ý nghĩa như p95 của toàn bộ 200 requests.

### 5.4. Gộp bucket rồi tính lại p95

Tổng 200 observations; 95% × 200 = 190. Bucket `le=0.3` có 185, `le=0.6` có 197:

```text
p95(chung) ≈ 0.3 + ((190 - 185) / (197 - 185)) × (0.6 - 0.3)
           = 0.3 + (5/12) × 0.3
           = 0.425 giây
```

**Kết luận:** 0.425 giây **khác** 0.39375 giây. Để ước lượng p95 của tập observations gộp, phải tổng hợp **bucket counts/rates theo `le`** trước khi gọi `histogram_quantile()`.

Đây vẫn là **ước lượng**, vì classic histogram không lưu chính xác từng giá trị duration bên trong bucket. Nó giả định phân bố đều trong khoảng bucket được nội suy. Với buckets quá rộng, p95 ước lượng có thể sai đáng kể so với phân vị tính từ dữ liệu request-level thực.

### 5.5. Ví dụ với hai instance có traffic không bằng nhau

Giả sử instance a xử lý 10.000 requests, instance b chỉ xử lý 100. Lấy trung bình p95 của hai instance cho trọng số 50–50, hoàn toàn không phản ánh **khối lượng observations** thực tế. Gộp bucket counts/rates bảo toàn trọng số do lưu lượng từng instance đóng góp.

Không thay thế việc này bằng “weighted average of p95” theo số requests: ngay cả trung bình có trọng số giữa các quantiles cũng không khôi phục được quantile của phân phối tổng hợp.

## 6. Mỗi mức tổng hợp cần giữ nhãn nào?

Với các labels:

```text
cluster="prod-east"
namespace="commerce"
service="checkout"
instance="10.0.1.12:8080"
route="/api/orders/{id}"
method="POST"
status="200"
le="0.3"
```

tùy câu hỏi mà bạn chọn chiều gộp:

| Câu hỏi | Các labels cần giữ trong `sum by` |
| --- | --- |
| P95 của tất cả instances, mọi service và route trong tập đã chọn | `le` |
| P95 riêng mỗi service | `service, le` |
| P95 riêng mỗi cluster/service | `cluster, service, le` |
| P95 theo namespace/service | `namespace, service, le` |
| P95 riêng mỗi service và route | `service, route, le` |
| P95 theo service/route/method | `service, route, method, le` |
| P95 riêng mỗi instance | `instance, le` (và cluster/service nếu cần nhận diện) |
| P95 riêng mỗi HTTP status | `service, status, le` |
| P95 toàn dịch vụ qua nhiều replicas nhưng không gộp các cluster khác nhau | `cluster, namespace, service, le` |

**`le` luôn cần thiết ở giai đoạn tổng hợp bucket classic.** Những nhãn khác được giữ tùy danh tính và nhu cầu nhóm.

### 6.1. Một số truy vấn thường dùng

P95 toàn bộ các instances đã chọn:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api"
    }[5m])
  )
)
```

P95 theo service:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api"
    }[5m])
  )
)
```

P95 theo service/route:

```promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api",
      route!="/health"
    }[5m])
  )
)
```

P99 theo cluster và service:

```promql
histogram_quantile(
  0.99,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api",
      cluster=~"prod-east|prod-west"
    }[10m])
  )
)
```

Các biểu thức minh họa tên `http_request_duration_seconds_bucket` và nhãn `service`/`route`. Với Spring Boot/Micrometer, tên có thể là `http_server_requests_seconds_bucket` và route label có thể là `uri`. **Phải kiểm tra đầu ra exporter và labels thực tế**, không copy query theo tên giả định.

### 6.2. Không gộp nhầm các namespace/cluster

Hai clusters có thể cùng service `checkout`, cùng `instance` theo IP hoặc cùng route. Nếu chỉ `sum by(service,le)`, p95 của hai clusters bị trộn.

Nếu dashboard cần p95 của production ở **mỗi** cluster:

```promql
histogram_quantile(
  0.95,
  sum by (cluster, service, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
```

Chỉ gộp toàn clusters khi đó chính là câu hỏi nghiệp vụ mong muốn và các histogram có định nghĩa/bucket/đơn vị tương thích.

### 6.3. `sum without(instance,pod)` có được không?

Ví dụ:

```promql
sum without(instance, pod) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

Cú pháp này thường giữ `le` vì không loại `le`. Tuy nhiên nó **giữ mọi nhãn khác**, kể cả các nhãn mới xuất hiện sau này như `version` hoặc `build_sha`. Điều đó có thể làm dữ liệu bị chia thành nhiều nhóm và không gộp đúng service.

Khi thiết kế recording rules và dashboards ổn định, `sum by(cluster, service, route, le)` thường minh bạch và ít bất ngờ hơn.

## 7. Điều gì xảy ra khi đánh rơi `le`?

### 7.1. Dùng sum() không by(le)

Sai:

```promql
histogram_quantile(
  0.95,
  sum(rate(http_request_duration_seconds_bucket[5m]))
)
```

Hàm chỉ nhận một float sample không có nhãn `le`. Nó không thể phân biệt bucket 100ms, 300ms hoặc `+Inf`.

### 7.2. Gộp theo service nhưng quên le

Sai:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Nó còn `service` nhưng **không có `le`**, nên cũng không dựng được classic histogram. Cần:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

### 7.3. Lọc metric theo le quá chặt

Một cấu hình hoặc query vô tình chỉ giữ một bucket:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      le="0.3"
    }[5m])
  )
)
```

Classic histogram không còn đủ ít nhất hai buckets và thiếu `+Inf`. Kết quả có thể là `NaN`. Đừng dùng matcher `le="0.3"` cho đầu vào `histogram_quantile`; matcher này chỉ hợp lý cho **truy vấn tỷ lệ dưới ngưỡng** khi có bucket đúng ngưỡng.

### 7.4. Metric relabeling xóa nhãn le

Ví dụ cấu hình **không được áp dụng**:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: le
```

Với classic histogram, thao tác này làm mất ranh giới bucket trước khi ghi TSDB. Nhiều series bucket của cùng metric/labels khác nhau trước đó có thể trở thành **labelset trùng nhau**, gây lỗi ingest hoặc dữ liệu không còn dùng được.

Nếu muốn giảm số buckets vì chi phí, hãy cấu hình ranh giới ở **instrumentation** với những ngưỡng có ý nghĩa, không xóa `le`.

## 8. Cấu trúc chuẩn từ exporter đến PromQL

Một classic histogram cho mỗi target tạo nhiều bucket counters. Prometheus scrape chúng như các time series riêng:

```mermaid
flowchart TD
    A["Pod A<br/>le=0.1,0.3,0.6,+Inf"] --> P["Prometheus scrape → TSDB"]
    B["Pod B<br/>le=0.1,0.3,0.6,+Inf"] --> P
    C["Pod C<br/>le=0.1,0.3,0.6,+Inf"] --> P
    P --> R["rate(bucket[5m]) cho từng series"]
    R --> S["sum by (service, le)"]
    S --> H["histogram_quantile(0.95)"]
    H --> G["Grafana p95 hoặc recording rule"]
```

**Target relabeling** có thể chọn Pods production cần scrape; **metric relabeling** có thể loại những metric không cần thiết. Nhưng nếu cần tính p95 classic, phải giữ đủ bộ `_bucket` và cấu trúc `le` của histogram.

### 8.1. Histogram bucket là counter, không phải gauge đo latency hiện tại

Một bucket counter tăng theo số lượng observations. Vì vậy, muốn p95 **trong 5 phút vừa qua**, dùng `rate(..._bucket[5m])` để tính số observations/giây trong cửa sổ.

Không truyền trực tiếp raw cumulative bucket counters vào `histogram_quantile()` nếu mục tiêu là p95 gần đây. Làm vậy có thể phản ánh toàn bộ lịch sử từ lúc process khởi động, bị ảnh hưởng bởi các giai đoạn tải trước đó.

### 8.2. Có thể dùng increase() thay rate() không?

Ví dụ:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    increase(http_request_duration_seconds_bucket[5m])
  )
)
```

Về mặt tỷ lệ giữa buckets của một khoảng thời gian, phép tính này có thể cho quantile tương tự với `rate()` khi các điều kiện tương ứng, vì `increase` là tốc độ tăng được quy đổi về tổng trong khoảng.

Tuy nhiên, `rate` thường được ưu tiên cho dashboard và recording rules vì thể hiện rõ đơn vị observations/giây và được Prometheus khuyến nghị trong những query kiểu này.

Cả `rate` và `increase` đều có thể nội suy/extrapolate ở ranh giới cửa sổ, không phải số observations nguyên chính xác của mọi request trong khoảng.

## 9. Counter resets: tại sao giữ thứ tự rate trước sum?

Hai instance đang chạy:

```text
Time      A/le=0.3     B/le=0.3
12:00     900          1000
12:01    1000          1100
12:02      20          1200  ← A restart, counter reset
12:03     120          1300
```

Nếu tổng raw counters trước:

```text
12:00 = 1900
12:01 = 2100
12:02 = 1220  ← tổng giảm vì A restart
12:03 = 1420
```

Prometheus có thể biết tổng giảm, nhưng một reset trên A đôi khi bị che nếu B tăng nhanh hơn, khiến tổng không giảm. Khi đó rate trên tổng không xác định được reset chính xác theo instance.

Đúng:

```promql
sum by (le) (
  rate(http_request_duration_seconds_bucket[5m])
)
```

`rate()` chạy trên **từng time series bucket** để xử lý reset của từng instance, sau đó mới cộng các rates. Áp dụng quy tắc tương tự cho `_sum` và `_count` khi tính mean latency hoặc throughput.

### 9.1. Scrape interval và cửa sổ rate

Với `scrape_interval=15s`, cửa sổ `[5m]` thường chứa nhiều điểm hơn `[30s]` và cho rate ít nhiễu hơn. Cửa sổ quá ngắn có thể không đủ hai samples, khiến series không có rate.

Cửa sổ quá dài có thể làm p95 phản ứng chậm với sự cố mới. Chọn khoảng theo latency SLO, tốc độ traffic và mật độ samples; không có một cửa sổ tối ưu cho mọi job.

### 9.2. Có cần giữ nhãn instance ở đầu vào histogram_quantile không?

Nếu muốn p95 **mỗi instance**:

```promql
histogram_quantile(
  0.95,
  sum by (job, instance, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Nếu muốn p95 **toàn service**, bỏ `instance` khỏi nhóm nhưng giữ `service, le`:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Điểm quan trọng là biết chủ đích tổng hợp: **bỏ instance là đúng khi gộp replicas; bỏ le là sai nếu còn muốn tính quantile classic**.

## 10. Cùng ranh giới bucket giữa các instance: điều kiện nên kiểm chứng

Trong lý tưởng, mọi replica của một service xuất **cùng bộ `le`** và cùng đơn vị đo. Ví dụ A và B đều có:

```text
le="0.1"
le="0.3"
le="0.6"
le="+Inf"
```

Nhưng khi rolling deployment, hai phiên bản instrumentation có thể dùng buckets khác nhau:

```text
Pod A: le=0.1, 0.3, 0.6, +Inf
Pod B: le=0.1, 0.25, 0.5, +Inf
```

### 10.1. Vì sao gộp bucket khác schema nguy hiểm?

`sum by(le)` chỉ cộng những series có **cùng nhãn le**. Với ví dụ trên:

- Bucket `le=0.3` có thể chỉ có đóng góp của Pod A.
- Bucket `le=0.25` chỉ có Pod B.
- Bucket `+Inf` có cả hai Pods.

Tập bucket tổng hợp không còn là một histogram cumulative nhất quán của **cùng tập observations** ở mọi ngưỡng. Các bucket có thể giảm bất thường hoặc đưa ra p95 sai/khó diễn giải, dù query có thể vẫn chạy.

**Không nên coi `sum by(le)` tự chuẩn hóa các bucket boundaries khác nhau.** Thiết kế instrumentation nên giữ chung schema giữa replicas; khi đổi bucket config cần kế hoạch rollout, xác minh query và đánh giá ảnh hưởng lịch sử.

### 10.2. Kiểm tra số series theo từng le

```promql
count by (service, le) (
  http_request_duration_seconds_bucket{
    job="checkout-api"
  }
)
```

Nếu một service có ba replicas và mỗi replica có đầy đủ buckets, mỗi giá trị `le` có thể có ba series cho một tập label cố định. Nhưng nếu mỗi replica có nhiều method/route/status, phải **lọc hoặc nhóm những nhãn đó** trước khi so số replicas; nếu không count sẽ đếm nhiều bộ nhãn ứng dụng.

Ví dụ chỉ một route/method/status:

```promql
count by (le) (
  http_request_duration_seconds_bucket{
    job="checkout-api",
    service="checkout",
    route="/api/pay",
    method="POST",
    status="200"
  }
)
```

Các `le` có số series khác nhau là một tín hiệu cần điều tra: missing scrape, missing bucket, rolling config, hoặc metric series chưa được tạo tại một replica.

### 10.3. Có những trường hợp histogram không xuất ra khi chưa có observations

Một số client/registry khởi tạo series khi được quan sát hoặc khi tạo bộ nhãn tương ứng. Một tổ hợp `route,method,status` chưa từng có traffic có thể chưa có đầy đủ metric series trên một instance.

Do đó, thiếu một bucket không phải lúc nào cũng là lỗi config; đôi khi là **không có series của nhóm đó**. Cần đối chiếu `_count`, target health, traffic và cơ chế initialization của instrumentation.

## 11. Kiểm tra `+Inf` và `_count`

Với cùng bộ nhãn ngoài `le`, bucket `+Inf` thường tương ứng tổng count của histogram:

```text
http_request_duration_seconds_bucket{instance="a",le="+Inf"} 1000
http_request_duration_seconds_count{instance="a"} 1000
```

Trong một cửa sổ rate, tổng rate ở `le="+Inf"` gần tương đương rate của `_count` khi cùng dữ liệu, cùng scope và không có lỗi scrape.

### 11.1. Query theo bucket +Inf

```promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    le="+Inf"
  }[5m])
)
```

### 11.2. Query từ _count

```promql
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

Hai truy vấn trả lượng observations/giây đã gộp theo service. Nếu khác nhau rõ rệt, cần kiểm tra matcher, các nhãn điều kiện, bucket thiếu, target bị lọc hoặc dữ liệu trùng/không nhất quán.

**Nhớ:** `_count` không có nhãn `le`, nên khi so hai biểu thức phải tổng hợp/loại `le` đúng cách; không lấy hai labelsets khác nhau rồi so bằng một phép chia vector mà chưa hiểu vector matching.

### 11.3. Một phép đối chiếu gọn

```promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
)
-
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

Trong điều kiện dữ liệu đồng nhất, hiệu gần 0. Nếu label `service` không có trên một phía hoặc có nhãn môi trường khác nhau, phép trừ có thể không match, nên kiểm tra labelsets trước.

## 12. Chẩn đoán bucket không đơn điệu

Vì buckets tích lũy, với cùng histogram:

```text
rate(le="0.1") ≤ rate(le="0.3") ≤ rate(le="0.6") ≤ rate(le="+Inf")
```

Điều này cũng phải đúng sau khi gộp cùng một tập instances và cùng cửa sổ, ngoại trừ sai số floating-point rất nhỏ hoặc dữ liệu đầu vào bất thường.

Nếu bảng rate sau gộp như:

```text
le=0.1   40
le=0.3   35    ← nhỏ hơn bucket trước
le=0.6   60
le=+Inf  100
```

thì dữ liệu không phù hợp quy luật cumulative. Có thể do:

- Bộ buckets khác nhau giữa instances.
- Thiếu series ở một hoặc nhiều bucket.
- Mẫu có counter reset/ingestion bất thường hoặc query trên các khoảng không đồng nhất.
- Đoạn instrumentation/custom exporter phát dữ liệu sai.
- Sai số tính toán floating-point rất nhỏ trong phép tổng hợp.

### 12.1. histogram_quantile xử lý vi phạm thế nào?

Các phiên bản Prometheus hiện đại có cơ chế xử lý những sai số rất nhỏ về monotonicity, và khi cần có thể **điều chỉnh những bucket không đơn điệu để không giảm**, đồng thời báo annotation mức thông tin về việc phải sửa input histogram.

Một kết quả số vẫn xuất hiện **không có nghĩa đầu vào tốt**. Nếu thấy chú thích kiểu:

```text
input to histogram_quantile needed to be fixed for monotonicity
```

hãy kiểm tra nguồn và bộ bucket; không coi việc sửa tự động trong query là thay thế cho instrumentation đúng. Hành vi và thông điệp annotation có thể thay đổi theo phiên bản.

## 13. Khi histogram_quantile trả NaN hoặc không có kết quả

`histogram_quantile(φ, b)` có các trường hợp đáng chú ý đối với classic histogram:

| Trạng thái | Hành vi có thể gặp | Cách xử lý |
| --- | --- | --- |
| Không có bucket series trong input | Không có kết quả cho nhóm | Kiểm tra `up`, `_bucket` và matcher |
| Float samples không có nhãn `le` | Bị hàm bỏ qua | Giữ `le` qua `sum by(...)` |
| Chỉ còn một bucket | `NaN` | Cần ít nhất hai buckets |
| Thiếu bucket `+Inf` | `NaN` | Sửa exporter/filter hoặc query |
| Tổng observations trong cửa sổ bằng 0 | `NaN` cho phân phối không có observations | Kiểm tra traffic/scrape, không suy latency = 0 |
| Buckets không đơn điệu | Có thể được điều chỉnh, xuất annotation | Kiểm tra schema/ingest, không tin mù quáng |
| Quantile nằm trong bucket cao nhất `+Inf` | Dùng upper bound của bucket hữu hạn đứng ngay trước nó theo quy tắc hàm | Đừng diễn giải thành max latency thực |
| Query trên `_bucket` với regex `le` không phù hợp | Thiếu bucket cấu trúc | Bỏ filter `le` khi tính quantile |

### 13.1. Không có traffic khác với “latency thấp”

Nếu trong 5 phút không có request, sẽ không có phân phối quan sát mới để định nghĩa p95. Giá trị `NaN` hoặc series không xuất hiện **không có nghĩa p95 bằng 0ms**.

Khi dùng alert kiểu:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) > 0.3
```

một service không có observations có thể không tạo alert instance. Nếu cần phát hiện service **mất traffic bất thường**, phải bổ sung kiểm tra request rate/hiện diện target theo inventory kỳ vọng.

### 13.2. Ranh giới trên cao nhất và phép ước lượng p95

Classic histogram có bucket `+Inf`, nhưng không biết chính xác duration của các observations lớn nhất. Khi quantile rơi vào bucket `+Inf`, `histogram_quantile()` dùng ranh giới trên hữu hạn gần nhất theo quy tắc của hàm, thay vì giả định một con số vô hạn.

Điều này có nghĩa một histogram có bucket cuối hữu hạn 1s có thể **không phản ánh đúng mức nghiêm trọng của p95 thực cao hơn 1s**. Thiết kế buckets phải bao phủ những khoảng latency có ý nghĩa cho SLO/tail latency.

## 14. SLO theo ngưỡng và p95 là hai câu hỏi liên quan nhưng khác nhau

Giả sử service có SLO:

> Ít nhất 95% requests phải hoàn thành trong 300ms.

Nếu classic histogram có **bucket chính xác `le="0.3"`**, có thể đo trực tiếp tỷ lệ observations ≤300ms:

```promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

Trong biểu thức này, phía tử số đã **lọc một giá trị le cụ thể**, nên khi lấy tỷ lệ cuối **không cần** giữ nhãn `le`. Đây là trường hợp khác với tính `histogram_quantile()`.

### 14.1. Nếu muốn đếm số requests chậm hơn 300ms

```promql
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
-
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    le="0.3"
  }[5m])
)
```

Kết quả là số requests/s ước tính có duration >300ms trong cửa sổ, nếu những buckets và labels tương thích.

### 14.2. Vì sao phải đảm bảo mọi instance có bucket 0.3?

Nếu instance A có `le="0.3"` nhưng B chỉ có `le="0.25"`, tử số lấy từ A mà mẫu số lấy từ A+B. Tỷ lệ thấp bất thường và **không báo lỗi bắt buộc**; đó là một cách sai số liệu nguy hiểm.

Trong production, thống nhất bucket configuration của mọi replica trước khi dựa vào SLO threshold query.

### 14.3. Có thể thay bằng p95 ≤300ms không?

Nếu percentile ước lượng ≤300ms, điều đó gợi ý mục tiêu về quantile, nhưng classic histogram ước lượng dựa trên phân bố giả định trong bucket. Khi có bucket đúng ranh giới SLO, tỷ lệ `bucket{le="0.3"}/count` biểu đạt trực tiếp phần observations nằm dưới ngưỡng và thường dễ kiểm chứng hơn.

Cần định nghĩa rõ SLO tính:

- Toàn bộ requests hay chỉ HTTP 2xx?
- Bao gồm route health/probe không?
- Tính theo service, namespace hay cluster?
- Bắt đầu thời gian đo từ client, ingress hay backend framework?

Đừng gộp các nhóm có semantics khác nhau rồi coi SLO chung là đại diện chính xác.

## 15. Trung bình latency từ _sum/_count không cần le

Một histogram cũng cho phép tính **mean latency**:

```promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

Giá trị có đơn vị giây/request. Đây là tổng duration của mọi observations chia cho tổng số observations.

Không có `le` vì `_sum` và `_count` không phải bucket series. **Quy tắc “giữ le” áp dụng cho lúc bạn gộp classic `_bucket` để truyền vào `histogram_quantile()`**, không phải cho mọi phép toán histogram liên quan đến `_sum`/`_count`.

### 15.1. Mean không thay p95

Một service có 99 requests ở 10ms và một request ở 10 giây:

- Mean có thể tăng nhưng không mô tả đầy đủ tail distribution.
- P95 có thể nằm trong nhóm nhanh dù một outlier rất lớn tồn tại.
- P99 và max lại kể câu chuyện khác.

Chọn p95, p99, mean và ngưỡng SLO theo câu hỏi vận hành. Không dùng `_sum / _count` để “ước lượng” p95.

### 15.2. Không lấy trung bình mean theo instance khi traffic lệch

Nếu muốn mean toàn service, tính **tổng rate của `_sum` / tổng rate của `_count`** như trên. Lấy `avg()` của các mean theo instance sẽ trọng số như nhau cho các instance dù traffic khác nhau.

Cùng nguyên tắc trọng số observations được áp dụng cho histogram tổng hợp.

## 16. Classic histogram khác native histogram: tránh áp dụng nhầm công thức

Các bản Prometheus hiện đại hỗ trợ native histograms và các đường ingest có thể chuyển classic histograms thành dạng native trong những cấu hình được hỗ trợ.

Phân biệt:

| Vấn đề | Classic histogram | Native histogram |
| --- | --- | --- |
| Cách lưu | Nhiều time series float `_bucket` với nhãn `le`, cộng `_sum`/`_count` | Histogram sample chứa cấu trúc buckets ở một sample |
| Query p95 theo service | `histogram_quantile(0.95, sum by(service,le)(rate(name_bucket[5m])))` | `histogram_quantile(0.95, sum by(service)(rate(name[5m])))` |
| Cần `le` trong `sum by`? | **Có** | **Không**, native histogram không dùng nhãn `le` để biểu diễn bucket |
| Hạn chế | Buckets cố định khi instrument; nhiều series | Yêu cầu hỗ trợ và cấu hình tương thích trên client/server |
| Đổi bucket schema giữa replicas | Có nguy cơ gộp không nhất quán | Có cơ chế xử lý histogram sample riêng, vẫn cần xác minh khả năng tương thích |

Ví dụ classic:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Ví dụ native (chỉ khi metric cơ sở là native histogram thực):

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
```

**Không xóa `le` trong query classic vì đã nhìn thấy cú pháp native trong tài liệu.** Đó là hai biểu diễn dữ liệu khác nhau. Kiểm tra Prometheus version, expo format, loại sample và đường ingest thật.

### 16.1. Summary quantile cũng không tổng hợp như classic buckets

Một Summary có thể xuất series `quantile="0.95"` tính phía client. Không thể lấy trung bình các quantiles đó để suy ra p95 của toàn dịch vụ.

Nếu yêu cầu là percentile gộp giữa nhiều replicas, classic histogram với `le` phù hợp hoặc native histogram được hỗ trợ là những công cụ thích hợp hơn so với phép trung bình Summary quantiles.

## 17. Thiết kế bucket boundaries và chi phí cardinality

Một classic histogram có `B` ranh giới buckets (bao gồm `+Inf`) tạo ít nhất:

- `B` series `_bucket` cho mỗi tổ hợp nhãn ứng dụng.
- Một series `_sum`.
- Một series `_count`.

Ví dụ:

- 3 instances.
- 5 route templates.
- 3 HTTP status classes.
- 8 bucket boundaries (bao gồm `+Inf`).

Số series lý thuyết chỉ cho histogram này:

```text
3 × 5 × 3 × (8 bucket series + 1 sum + 1 count)
= 3 × 5 × 3 × 10
= 450 time series
```

Nếu thêm 2 HTTP methods độc lập, số tổ hợp có thể thành 900. Nếu route được gắn raw URL hoặc user ID, số series còn có thể tăng cực lớn.

### 17.1. Giảm bucket count có ảnh hưởng gì đến p95?

- Ít buckets → giảm series và chi phí ingest/TSDB, nhưng độ phân giải quantile có thể thấp.
- Nhiều buckets → tăng khả năng xấp xỉ p95 gần các ngưỡng quan trọng, nhưng tăng cardinality.
- Bucket quá rộng quanh vùng p95 → sai số nội suy đáng kể.
- Bucket cuối hữu hạn quá thấp → không phân biệt những duration rất chậm.

Hãy đặt bucket boundaries theo **đơn vị và SLO thực tế**; ví dụ latency web có thể cần vùng 50ms, 100ms, 250ms, 300ms, 500ms, 1s; không chọn ngẫu nhiên rồi xem p95 như giá trị đo chính xác tới từng ms.

### 17.2. Không dùng nhãn động để tách histogram

Không gắn `request_id`, `user_id`, order ID hoặc URL không chuẩn hóa vào histogram labels. Histogram vốn đã nhân số series theo buckets; một nhãn có hàng triệu giá trị càng tăng rủi ro quá tải client library, scrape, TSDB và remote write.

Dùng route template, method/status class và nhãn có giá trị hữu hạn. Dữ liệu request chi tiết nên nằm trong logs/traces với kiểm soát phù hợp.

## 18. Kiểm tra dữ liệu thô trước khi viết dashboard

Trước khi tin một biểu đồ p95, nên chạy lần lượt:

### 18.1. Các bucket có thực sự tồn tại không?

```promql
http_request_duration_seconds_bucket{
  job="checkout-api"
}
```

Tìm xem series có các nhãn `le`, `instance` và nhãn nhóm mà bạn định giữ như `service` hoặc `cluster` hay không.

### 18.2. Mỗi instance có bao nhiêu bucket?

```promql
count by (job, instance) (
  http_request_duration_seconds_bucket{
    job="checkout-api"
  }
)
```

Nếu mỗi instance có nhiều route/status/method, giá trị là tổng số series bucket trên mọi tổ hợp. Để kiểm tra một histogram family cụ thể, thêm matcher chính xác cho route/method/status.

### 18.3. Xem rates theo instance và le

```promql
sum by (instance, le) (
  rate(http_request_duration_seconds_bucket{
    job="checkout-api",
    route="/api/pay",
    method="POST",
    status="200"
  }[5m])
)
```

Nó cho biết từng ranh giới bucket rate của từng instance. Kiểm tra có missing `le` hoặc bucket rate không đơn điệu.

### 18.4. Xem histogram rates sau khi gộp

```promql
sum by (le) (
  rate(http_request_duration_seconds_bucket{
    job="checkout-api",
    route="/api/pay",
    method="POST",
    status="200"
  }[5m])
)
```

Nếu đã có đủ `le` và bucket rates hợp lý, mới đưa vào:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout-api",
      route="/api/pay",
      method="POST",
      status="200"
    }[5m])
  )
)
```

### 18.5. Kiểm tra scrape và nhãn target

```promql
up{job="checkout-api"}
```

```promql
scrape_samples_scraped{job="checkout-api"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
```

`up=1` cho biết scrape thành công, **không** bảo đảm mọi bucket histogram còn trong TSDB nếu metric relabeling đã loại chúng. Với một service bị thiếu p95, cần xem cả endpoint exporter `/metrics`, cấu hình metric relabeling và query dữ liệu thô.

## 19. Bài lab: hai instance giả lập cùng histogram schema

Bài lab dưới đây dựng hai exporters HTTP cục bộ bằng Python standard library, mỗi exporter xuất một classic histogram cumulative. Nó giúp người học kiểm chứng hiệu quả của `sum by (le)` và hậu quả của việc quên `le`.

**Chỉ chạy trong môi trường lab.** Đoạn mã để người học thực hành; không cần thêm dependency Python nào ngoài standard library. Worker không chạy mã lab trong repository trong STEP 4.

### 19.1. Ý tưởng dữ liệu

Mỗi exporter giả lập một chuỗi requests tăng đều. Phân bố duration theo chu kỳ 100 requests:

- Instance a: 50 requests 50ms, 40 requests 200ms, 8 requests 450ms, 2 requests 1,2s.
- Instance b: 40 requests 50ms, 55 requests 200ms, 4 requests 450ms, 1 request 1,2s.

Khi đủ 100 requests mỗi instance, bộ bucket tương ứng:

```text
instance a: 50, 90, 98, 100
instance b: 40, 95, 99, 100
le          0.1 0.3 0.6 +Inf
```

Các quan sát ở mỗi exporter được giả lập dựa trên thời gian từ khi tiến trình khởi động, nên cumulative counters tăng theo các lần scrape; `rate()` có ý nghĩa hơn một endpoint chỉ trả số cố định.

### 19.2. Tạo file hist_lab_exporter.py

```python
from http.server import BaseHTTPRequestHandler, HTTPServer
import argparse
import random
import time

parser = argparse.ArgumentParser()
parser.add_argument("--name", choices=("a", "b"), required=True)
parser.add_argument("--port", type=int, required=True)
args = parser.parse_args()

# Mỗi chu kỳ có 100 observations, độ dài mỗi observation tính bằng giây.
DISTRIBUTIONS = {
    "a": [0.05] * 50 + [0.20] * 40 + [0.45] * 8 + [1.20] * 2,
    "b": [0.05] * 40 + [0.20] * 55 + [0.45] * 4 + [1.20] * 1,
}

pattern = DISTRIBUTIONS[args.name][:]
random.Random(42).shuffle(pattern)
start = time.monotonic()
BUCKETS = (0.1, 0.3, 0.6)

def render_metrics():
    # 8 synthetic observations mỗi giây, tăng dựa trên monotonic time.
    n = int((time.monotonic() - start) * 8)
    whole, tail = divmod(n, len(pattern))
    prefix = pattern[:tail]

    count_values = [
        whole * sum(x <= limit for x in pattern)
        + sum(x <= limit for x in prefix)
        for limit in BUCKETS
    ]
    total_sum = whole * sum(pattern) + sum(prefix)

    lines = [
        "# HELP demo_request_duration_seconds Synthetic HTTP duration",
        "# TYPE demo_request_duration_seconds histogram",
    ]

    for limit, value in zip(BUCKETS, count_values):
        lines.append(
            f'demo_request_duration_seconds_bucket'
            f'{{service="checkout",le="{limit}"}} {value}'
        )

    lines.append(
        f'demo_request_duration_seconds_bucket'
        f'{{service="checkout",le="+Inf"}} {n}'
    )
    lines.append(
        f'demo_request_duration_seconds_sum'
        f'{{service="checkout"}} {total_sum:.9f}'
    )
    lines.append(
        f'demo_request_duration_seconds_count'
        f'{{service="checkout"}} {n}'
    )
    return ("\n".join(lines) + "\n").encode("utf-8")

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_response(404)
            self.end_headers()
            return

        body = render_metrics()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

print(f"Exporter {args.name}: http://127.0.0.1:{args.port}/metrics")
HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
```

Chạy bằng **hai terminal khác nhau**:

```bash
python3 hist_lab_exporter.py --name a --port 9825
```

```bash
python3 hist_lab_exporter.py --name b --port 9826
```

Kiểm tra:

```bash
curl -fsS http://127.0.0.1:9825/metrics
curl -fsS http://127.0.0.1:9826/metrics
```

Nếu dùng Windows, có thể dùng `python` hoặc `py -3` theo cách Python được cài. Hai cổng loopback chỉ phục vụ lab. Đừng expose chúng qua Internet.

### 19.3. Prometheus scrape hai exporters

Ví dụ cấu hình cho một Prometheus chạy cùng host:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: histogram-lab
    static_configs:
      - targets:
          - "127.0.0.1:9825"
          - "127.0.0.1:9826"
```

Kiểm tra:

```bash
promtool check config ./prometheus.yml
```

Sau khi khởi động/reload Prometheus, xác minh:

```promql
up{job="histogram-lab"}
```

Kỳ vọng hai series có `up=1`, phân biệt qua nhãn `instance` theo cổng.

### 19.4. Quan sát rates của buckets trên từng instance

```promql
sum by (instance, le) (
  rate(demo_request_duration_seconds_bucket{
    job="histogram-lab"
  }[5m])
)
```

Đợi đủ vài lần scrape trước khi truy vấn. Với distribution hai exporter, rates theo buckets tăng không giảm khi `le` tăng. Vì các observation patterns lặp và có shuffle cố định, trong cửa sổ đủ dài ta sẽ thấy phân bố tiến gần các tỷ lệ được mô tả.

### 19.5. Gộp chính xác theo le

```promql
sum by (le) (
  rate(demo_request_duration_seconds_bucket{
    job="histogram-lab"
  }[5m])
)
```

Kỳ vọng bốn series, mỗi series là tổng rate của instance a và b tại cùng `le`.

### 19.6. Tính p95 chung

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(demo_request_duration_seconds_bucket{
      job="histogram-lab"
    }[5m])
  )
)
```

Trong cửa sổ quan sát đủ dài và tốc độ tạo mẫu ổn định, ước lượng p95 chung sẽ tiệm cận **0.425 giây** theo phép tính ở phần 5. Các giá trị tức thời có thể dao động vì cửa sổ 5 phút, số điểm scrape, sample boundaries và pattern đang chạy.

### 19.7. So với p95 từng instance

```promql
histogram_quantile(
  0.95,
  sum by (instance, le) (
    rate(demo_request_duration_seconds_bucket{
      job="histogram-lab"
    }[5m])
  )
)
```

Hai giá trị dự kiến tiệm cận:

- Instance a: 0.4875s.
- Instance b: 0.3000s.

Trung bình số học của chúng là 0.39375s, khác p95 chung 0.425s. Điều này xác nhận lý do phải gộp buckets trước khi tính quantile.

### 19.8. Cố tình quên le

```promql
histogram_quantile(
  0.95,
  sum(
    rate(demo_request_duration_seconds_bucket{
      job="histogram-lab"
    }[5m])
  )
)
```

Đây là query sai. `sum` đã làm mất `le`, nên classic histogram không còn cấu trúc bucket cho `histogram_quantile`.

### 19.9. Kiểm tra bucket +Inf với count

```promql
sum(
  rate(demo_request_duration_seconds_bucket{
    job="histogram-lab",
    le="+Inf"
  }[5m])
)
-
sum(
  rate(demo_request_duration_seconds_count{
    job="histogram-lab"
  }[5m])
)
```

Kỳ vọng gần 0 khi hai nguồn có counters nhất quán và cùng cửa sổ.

### 19.10. Dọn dẹp

Dừng cả hai exporters bằng Ctrl+C, khôi phục cấu hình Prometheus lab hoặc loại job `histogram-lab`, chạy `promtool check config` và reload/restart đúng quy trình.

Không để các job fake metrics trong production, đặc biệt khi tên `service="checkout"` có thể trùng service thật trên dashboard.

## 20. Lỗi thường gặp khi tổng hợp histogram giữa nhiều instance

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| `histogram_quantile` trả rỗng | `le` đã mất trong `sum`, không có series hoặc query sai tên | Xem `sum by(le)(rate(..._bucket[5m]))` |
| Trả `NaN` | Không có observations, thiếu `+Inf`, chỉ có một bucket | Kiểm tra bucket set, traffic và các values |
| P95 có vẻ quá thấp khi nhiều instances | Bucket schema thiếu/mismatch hoặc chỉ scrape vài instances | Xem số series theo `le`, target count, labels |
| P95 thay đổi mạnh sau rollout | Version mới đổi bucket boundaries, thêm/bớt route labels | So endpoint `/metrics` giữa replicas |
| P95 tổng bằng trung bình p95 instance? | Tình cờ trong một workload cụ thể | Không dùng average p95 làm công thức tổng quát |
| P95 của hai clusters bị trộn | `sum by(service,le)` bỏ `cluster` | Giữ `cluster` trong nhóm khi cần |
| P95 theo route không gộp | `sum without(instance)` vẫn giữ các nhãn khác như `pod`/`version` | Dùng `sum by(service,route,le)` |
| Lỗi counter reset tác động kết quả | Tính rate sau khi aggregate counter | Tính `rate` trên từng series trước `sum` |
| Rate bucket không đơn điệu | Missing bucket, schema khác, lỗi exporter hoặc sai số | Kiểm tra histogram raw và PromQL annotations |
| Thiếu dữ liệu với một HTTP status | Một số replica chưa xuất series cho status đó | So `_count`, traffic và labels |
| Bucket SLO `le="0.3"` không có | Client chỉ có 0.25 và 0.5 | Cấu hình cùng bucket 0.3 trên mọi instance |
| `up=1` nhưng không có bucket | Metric relabeling drop bucket hoặc instrumentation chưa bật | Xem exporter payload, scrape post-relabeling |
| Sai đơn vị p95 | Metric seconds nhưng dashboard hiển thị ms | Chọn unit phù hợp hoặc nhân 1000 |
| Cardinality tăng mạnh | Bật nhiều buckets cho tags động hoặc route raw | Chuẩn hóa route, giảm buckets hợp lý |
| Query p95 quá chậm | Quá nhiều labelsets/buckets, range quá dài | Thu hẹp matcher, tối ưu nhãn, recording rules |

### 20.1. Quy trình tìm lỗi từ gần nguồn tới query

1. Xác minh target mong muốn đang active và `up=1`.
2. Mở endpoint `/metrics` hoặc `/actuator/prometheus` và xác định tên `_bucket` thật.
3. Kiểm tra labels đầu vào: `le`, `service`, `instance`, `route`, `cluster`.
4. Kiểm tra từng instance có cùng bucket schema và có `+Inf` không.
5. Dùng `rate(bucket[5m])` để xác minh bucket rates.
6. Dùng `sum by(service,le)` để xem histogram sau gộp.
7. Kiểm tra monotonicity của buckets và đối chiếu `+Inf` với `_count`.
8. Chỉ sau khi bước 6 hợp lệ mới tính `histogram_quantile`.
9. Rà soát dashboard time range, step, đơn vị và quy tắc lọc instance.
10. Kiểm tra alert/recording rules để biết dữ liệu missing/`NaN` có thể bị hiểu sai không.

**Không chữa dữ liệu bucket thiếu bằng cách chỉ tăng cửa sổ `[5m]` thành `[1h]`**. Điều đó có thể làm loãng lỗi, nhưng không tái tạo nhãn `le` hay bucket chưa được xuất.

## 21. Tối ưu dashboard và recording rules

Nếu nhiều dashboard cùng cần p95 theo service, có thể ghi sẵn **bucket rates đã tổng hợp nhưng giữ le**. Điều này giảm lặp lại một phần query đắt.

Ví dụ:

```yaml
groups:
  - name: service-latency-buckets
    interval: 30s
    rules:
      - record: service:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (cluster, namespace, service, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )
```

Sau đó truy vấn:

```promql
histogram_quantile(
  0.95,
  service:http_request_duration_seconds_bucket:rate5m
)
```

Các recording-rule series đã chứa rate gộp và nhãn `le`; không gọi `rate()` thêm lần nữa trên chính series đã được ghi là rate gauge.

### 21.1. Khi nào giữ route/method/status trong rule?

Nếu dashboard cần p95 từng route:

```yaml
groups:
  - name: route-latency-buckets
    interval: 30s
    rules:
      - record: service_route:http_request_duration_seconds_bucket:rate5m
        expr: |
          sum by (cluster, service, route, le) (
            rate(http_request_duration_seconds_bucket[5m])
          )
```

Kết quả cho phép tính p95 theo route. Nhưng số series recording rule tăng theo số routes × buckets × service × cluster. Không ghi tất cả chiều chi tiết nếu không dùng.

### 21.2. Một recording rule chứa p95 có đủ không?

Có thể ghi trực tiếp p95:

```yaml
- record: service:http_request_duration_seconds:p95_5m
  expr: |
    histogram_quantile(
      0.95,
      sum by (cluster, service, le) (
        rate(http_request_duration_seconds_bucket[5m])
      )
    )
```

Nhưng series p95 đã tính sẵn **không thể gộp lại** giữa services/regions bằng cách `avg()` để tạo p95 toàn tổ chức. Nếu cần các kiểu tổng hợp linh hoạt, giữ bucket rates theo những chiều tối thiểu có ích để tính quantile tại cấp mong muốn.

### 21.3. Alert SLO và trường hợp không có traffic

Ví dụ cảnh báo p95 vượt 300ms trong một cửa sổ:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) > 0.3
```

Trong production, nên bổ sung điều kiện **lưu lượng đủ lớn**, tách SLO theo scope, xử lý no-data và đánh giá với `for` thích hợp. Một service không có observations có thể không tạo alert p95; đó không phải bằng chứng service đang khỏe.

Có thể theo dõi riêng throughput:

```promql
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
```

Ngưỡng traffic và logic cảnh báo phụ thuộc mục tiêu dịch vụ; đừng dùng một ngưỡng mặc định cho mọi service.

## 22. Bài tập và câu hỏi tự đánh giá

**Câu 1.** Vì sao `le` phải nằm trong `sum by(le)` khi tính p95 classic histogram?

*Gợi ý:* Mỗi `le` biểu diễn một bucket cumulative riêng. Mất `le` là mất ranh giới phân phối mà `histogram_quantile` cần.

**Câu 2.** Với 100 requests, bucket values 50/90/98/100 ở `le=0.1/0.3/0.6/+Inf`, số requests có duration trong khoảng (0.1,0.3] là bao nhiêu?

*Đáp án:* 90 − 50 = **40**, vì bucket tích lũy.

**Câu 3.** Hai instances có p95 0.49s và 0.30s. Trung bình p95 có phải p95 toàn service không?

*Đáp án:* Không. Cần gộp bucket counts/rates theo cùng `le` trước khi tính quantile.

**Câu 4.** Truy vấn dưới đây sai ở đâu?

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

*Đáp án:* `sum by(service)` đã bỏ nhãn `le`. Sửa thành `sum by(service,le)`.

**Câu 5.** Nếu muốn p95 theo từng cluster và service nhưng gộp toàn bộ instances, cần `sum by` những nhãn nào?

*Đáp án:* `cluster,service,le`, và thêm `namespace` khi nó là thành phần định danh cần giữ.

**Câu 6.** Vì sao phải `rate()` trước `sum()` với histogram buckets?

*Đáp án:* Bucket series là counter và mỗi instance có thể reset độc lập. Rate trên từng series giúp xử lý reset trước khi gộp.

**Câu 7.** Nếu client exporter thiếu `le="+Inf"` thì sao?

*Đáp án:* Classic histogram thiếu bucket cao nhất bắt buộc; `histogram_quantile` có thể trả `NaN` cho nhóm. Cần sửa exporter hoặc filter.

**Câu 8.** Pod A có `le=0.3`, Pod B không có. Có thể tính tỷ lệ requests ≤300ms toàn service bằng tổng bucket 0.3 chia tổng `_count` không?

*Đáp án:* Không đáng tin. Tử số thiếu Pod B, mẫu số vẫn gồm Pod B. Phải thống nhất bucket schema hoặc thay đổi phương pháp đo.

**Câu 9.** Vì sao `_sum/_count` không cần `le`?

*Đáp án:* Đó là tổng giá trị và số observations, không phải chuỗi bucket. Chúng tính mean, không khôi phục p95.

**Câu 10.** Nếu Prometheus dùng native histogram, truy vấn p95 có cần `sum by(le)` không?

*Đáp án:* Không. Native histogram không biểu diễn từng bucket bằng nhãn `le`. Nhưng phải xác minh metric nguồn thực sự chứa native histogram samples.

**Câu 11.** Vì sao tăng số buckets có thể làm TSDB tăng nhanh?

*Đáp án:* Mỗi ranh giới bucket tạo một series cho mỗi tổ hợp nhãn; số series nhân theo buckets × routes × statuses × replicas.

**Câu 12.** Query p95 rỗng nhưng `up=1`. Có thể kết luận không có request lỗi không?

*Đáp án:* Không. `up=1` chỉ xác nhận scrape. Cần xem metric buckets, matcher, histogram config, metric relabeling và traffic.

## 23. Những điều cần ghi nhớ

- Classic histogram biểu diễn phân phối bằng nhiều counter `_bucket{le="..."}`, cùng `_sum` và `_count`.
- Bucket classic **tích lũy**. `le="0.3"` chứa mọi observations ≤300ms; `le="+Inf"` chứa toàn bộ observations.
- Để tính p95 toàn service từ nhiều replicas, thứ tự đúng là **`rate()` trên từng counter → `sum by(<phạm vi>, le)` → `histogram_quantile()`**.
- **Không được làm mất nhãn `le` trước `histogram_quantile()`** khi đầu vào là classic bucket floats.
- Không cộng mọi bucket bằng `sum()` trần: điều đó đếm lặp cumulative observations và phá hủy cấu trúc histogram.
- Không lấy trung bình p95 riêng các instances: phân vị không có tính cộng hoặc trung bình; phải gộp phân phối trước.
- Chọn đúng các nhãn nghiệp vụ giữ lại như `cluster`, `namespace`, `service`, `route`; loại `instance` khi cần p95 gộp nhưng giữ `le`.
- Mỗi instance nên có bucket boundaries tương thích. Bucket `+Inf` là bắt buộc; thiếu hoặc không đơn điệu có thể gây `NaN`/annotation hoặc kết quả sai.
- `_sum/_count` dùng tính mean latency, khác p95; một bucket SLO đúng ngưỡng có thể dùng tính tỷ lệ requests dưới ngưỡng.
- Native histogram có cú pháp tổng hợp khác và **không dùng le**; đừng áp công thức native vào classic.
- Histogram buckets nhân số series theo nhãn; giảm cardinality tại instrumentation, không dùng request ID hoặc raw URLs làm labels.
- Xác minh bucket raws, rates, counts và target health trước khi tin dashboard, SLO hoặc alert.

### Tài liệu tham khảo chính thức

- [Prometheus — Query functions: histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile): yêu cầu `le` và `+Inf` cho classic, `rate`/`sum by`, nội suy và xử lý monotonicity.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): cách gộp histograms giữa instances, cảnh báo không trung bình quantiles và SLO buckets.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): classic histogram `_bucket`/`_sum`/`_count` và bucket cumulative.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): `sum by` và `without`.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, sample types và labels.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): ghi lại kết quả PromQL và chi phí số series mới.
- [Prometheus — Writing client libraries](https://prometheus.io/docs/instrumenting/writing_clientlibs/): bucket boundaries, `le` và bucket `+Inf`.
