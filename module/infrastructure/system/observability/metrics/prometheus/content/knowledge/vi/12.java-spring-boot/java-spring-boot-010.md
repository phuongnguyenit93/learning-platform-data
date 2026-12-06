# Công bố bucket độ trễ và kiểm tra dữ liệu histogram thực tế

## 1. Tại sao cần histogram thay vì chỉ một con số độ trễ?

Trong hệ thống **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập số liệu thời gian từ nhiều instance, lưu vào TSDB và cung cấp dữ liệu cho PromQL, recording/alerting rules và Grafana. Với ứng dụng Java và Spring Boot, Micrometer là lớp instrumentation phổ biến, còn Prometheus registry và Spring Boot Actuator giúp công bố số liệu qua HTTP. Một trường hợp quan trọng là **độ trễ xử lý request**: chỉ biết trung bình 120 ms không đủ để kết luận phần lớn người dùng có trải nghiệm tốt.

Hai dịch vụ có thể cùng trung bình 120 ms nhưng phân bố rất khác nhau: một dịch vụ xử lý hầu hết request quanh 120 ms; dịch vụ khác có nhiều request rất nhanh và một nhóm request mất vài giây. Histogram cho phép trả lời những câu hỏi như:

- Bao nhiêu request hoàn tất **không quá 300 ms**?
- Tỷ lệ request vượt mục tiêu độ trễ 300 ms trong 5 phút là bao nhiêu?
- **p95** hoặc **p99** của độ trễ toàn bộ replica ước lượng ở mức nào?
- Khi mở rộng từ 2 lên 20 instance, có thể tổng hợp phân bố độ trễ mà không làm sai ý nghĩa thống kê không?
- Có đang công bố bucket thực sự, hay chỉ có bộ đếm, tổng thời gian và percentile tính trong ứng dụng?

Bài thuộc chương **Java và Spring Boot**, tập trung vào quy trình **instrument → bật bucket → tạo traffic → kiểm tra exposition thực tế → query PromQL → đánh giá độ đúng và chi phí series**. Kiến thức áp dụng cho dịch vụ chạy Spring Boot với Micrometer Prometheus registry; các chi tiết auto-configuration và cách đặt tên metric cần kiểm tra theo phiên bản Spring Boot, Micrometer và client Prometheus thực tế.

## 2. Phân biệt Timer, histogram, bucket, quantile và SLO

**Micrometer `Timer`** ghi nhận số lần sự kiện diễn ra và thời lượng của các sự kiện đó. Với Prometheus, tên metric sau chuẩn hóa thường có hậu tố đơn vị `_seconds`. Ví dụ meter trong code có tên `http.server.requests`, khi xuất thành classic histogram có thể có:

```text
http_server_requests_seconds_bucket{method="GET",uri="/orders/{id}",status="200",le="0.1"} 180
http_server_requests_seconds_bucket{method="GET",uri="/orders/{id}",status="200",le="0.3"} 240
http_server_requests_seconds_bucket{method="GET",uri="/orders/{id}",status="200",le="1.0"} 248
http_server_requests_seconds_bucket{method="GET",uri="/orders/{id}",status="200",le="+Inf"} 250
http_server_requests_seconds_count{method="GET",uri="/orders/{id}",status="200"} 250
http_server_requests_seconds_sum{method="GET",uri="/orders/{id}",status="200"} 32.6
```

Các dòng trên là **số liệu minh họa đã giản lược nhãn khác**, không phải output cố định của mọi phiên bản. Một bản exporter thực tế có thể công bố thêm nhãn như `exception`, `outcome` và `instance` do Prometheus gắn khi scrape; dạng biểu diễn giá trị ranh giới như `1.0`/`1` cũng cần xem trực tiếp ở endpoint.

| Thành phần | Ý nghĩa | Điều cần nhớ |
| --- | --- | --- |
| `_bucket{le="0.3"}` | Tổng số quan sát có thời lượng **≤ 0,3 giây** từ khi counter khởi tạo | Classic bucket có tính **cộng dồn**, không phải số request nằm riêng trong khoảng 0,1–0,3 s |
| `_bucket{le="+Inf"}` | Tổng số quan sát trong tất cả bucket | Với cùng tập nhãn, thường bằng `_count` |
| `_count` | Tổng số lần ghi nhận thời lượng | Có thể có dù **chưa bật** bucket histogram |
| `_sum` | Tổng thời lượng đã ghi nhận, đơn vị giây | Dùng cùng `_count` để tính **mean**, không đủ để xác định p95 |
| `le` | Nhãn upper bound của bucket: “less or equal” | **Bắt buộc giữ** khi dùng `histogram_quantile()` trên classic histogram |
| p95 / 95th percentile | Ngưỡng xấp xỉ sao cho 95% quan sát không vượt mức đó | Tính từ bucket bằng `histogram_quantile()` là **ước lượng**, sai số tùy ranh giới |
| SLO latency | Mục tiêu như “≥ 99% request hoàn tất trong 300 ms” | Nên có bucket chính xác tại 300 ms để đếm tỷ lệ thỏa mục tiêu |

Bucket histogram không tự sinh ra chỉ vì code có `Timer`. Tùy loại meter và backend, `Timer` có thể luôn công bố `_count`, `_sum` hoặc thống kê khác, trong khi chuỗi `_bucket` cần được bật qua cấu hình phân bố (percentile histogram hoặc SLO buckets).

### 2.1. Cách đọc bảng số liệu minh họa

Giả sử ở thời điểm khảo sát có 250 request hoàn tất:

- 180 request có độ trễ **≤ 100 ms**.
- 240 request có độ trễ **≤ 300 ms**; do đó **60 request nằm trong (100 ms, 300 ms]**.
- 248 request có độ trễ **≤ 1 giây**; tức **8 request nằm trong (300 ms, 1 giây]**.
- 250 request thuộc `+Inf`; tức **2 request kéo dài hơn 1 giây**.
- Tổng thời gian 32,6 giây; độ trễ trung bình theo mẫu: `32,6 / 250 = 0,1304 s` ≈ **130,4 ms**.

**Không cộng trực tiếp các giá trị bucket:** `180 + 240 + 248 + 250` sẽ đếm trùng request. Mỗi bucket đã bao gồm tất cả quan sát ở những bucket nhỏ hơn.

## 3. Luồng công bố histogram trong Spring Boot

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant A as Spring MVC / WebFlux
    participant M as Micrometer Timer
    participant E as Actuator /actuator/prometheus
    participant P as Prometheus
    participant T as TSDB / PromQL
    U->>A: GET /orders/123
    A->>M: Ghi thời lượng request hoàn tất
    Note over M: Timer + histogram/SLO config
    P->>E: HTTP GET theo scrape_interval
    E->>M: Đọc snapshot meter
    M-->>E: _bucket{le=...}, _sum, _count
    E-->>P: Prometheus exposition
    P->>T: Ingest series theo instance + nhãn
    T-->>P: Trả kết quả PromQL/rules
```

Với Spring Boot, việc instrument các request Spring MVC/WebFlux thường được tích hợp qua Micrometer Observation và Actuator. Tên meter mặc định thường là `http.server.requests`, nhưng có thể đổi khi ứng dụng cấu hình convention riêng hoặc dùng phiên bản/thư viện instrumentation khác.

Không phải mọi request đến `/actuator/prometheus` đều tự ghi một quan sát vào `http.server.requests` theo cách người dùng mong đợi; nhiều endpoint quản trị có thể được loại khỏi bộ metric HTTP nghiệp vụ. Để kiểm thử nên **gọi endpoint nghiệp vụ có thật**, chẳng hạn `/orders/123`, rồi kiểm tra bộ metric đó.

## 4. Chuẩn bị dependencies và endpoint scrape

Trong một ứng dụng dùng Spring Boot BOM tương thích, cần dependency Actuator và Prometheus registry. Ví dụ Maven **đoạn dependencies**, giả định dự án đã kế thừa `spring-boot-starter-parent` hoặc import `spring-boot-dependencies`:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
```

Với Gradle Groovy DSL, khi Spring Boot BOM đã được import bằng Gradle native `platform()` hoặc plugin dependency management phù hợp:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

**Không tự ghép các version của `micrometer-core`, registry và Prometheus Java Client.** Hãy dùng bộ phiên bản do Spring Boot BOM quản lý. Khi nâng cấp Spring Boot, đặc biệt quanh các thế hệ Prometheus Java Client 0.x và 1.x, kiểm tra dependency tree cùng output thực tế của registry. Bài này tập trung vào **classic histogram**; native histogram có đường xuất và truy vấn khác.

Expose endpoint trong `application.properties`:

```properties
management.endpoints.web.exposure.include=health,info,prometheus
```

Khi ứng dụng chạy trên HTTP port 8080, mặc định endpoint là:

```bash
curl -i http://localhost:8080/actuator/prometheus
```

Nếu dùng `management.server.port` hoặc thay `management.endpoints.web.base-path`, URL sẽ khác. Trong production, chỉ mở endpoint metrics qua network và chính sách xác thực được thiết kế cho Prometheus; không expose toàn bộ Actuator ra Internet.

### 4.1. Bật histogram cho timer HTTP có sẵn

Đây là cấu hình **tham chiếu cho Spring Boot/Micrometer có tên meter mặc định `http.server.requests`**:

```properties
# Công bố tập bucket histogram có thể tổng hợp và ước lượng percentile.
management.metrics.distribution.percentiles-histogram.http.server.requests=true

# Bổ sung các ranh giới có ý nghĩa nghiệp vụ, ví dụ 100/300/1000 ms.
management.metrics.distribution.slo.http.server.requests=100ms,300ms,1s

# Giới hạn phạm vi tạo bucket của percentile histogram để giảm số series.
management.metrics.distribution.minimum-expected-value.http.server.requests=5ms
management.metrics.distribution.maximum-expected-value.http.server.requests=3s
```

Giải thích:

1. `percentiles-histogram` khiến Micrometer công bố các bucket phục vụ percentile aggregatable, thay vì chỉ số `_count`/`_sum`.
2. `slo` bổ sung những upper bound cần theo dõi. Bucket `le="0.3"` phù hợp kiểm tra “≤ 300 ms” và không cần nội suy.
3. `minimum-expected-value` và `maximum-expected-value` dùng để giới hạn khoảng bucket **được công bố bởi bộ sinh percentile histogram**, giảm chi phí. Đây không phải cấu hình xóa các quan sát ngoài vùng đo; các quan sát vẫn thuộc bucket phù hợp, kể cả `+Inf`.
4. Một cấu hình chỉ có `slo` có thể đủ để tạo **các bucket SLO tường minh**. Nếu cần truy vấn p95 linh hoạt trên nhiều ranh giới, bật `percentiles-histogram` với phạm vi phù hợp.

Tùy dòng Spring Boot, cấu hình theo meter và khả năng auto instrumentation có thể thay đổi. Hãy kiểm tra tên meter thật bằng Actuator `/actuator/metrics` (nếu đã expose an toàn) và xem output `/actuator/prometheus`; **không kết luận chỉ từ việc application start thành công**.

### 4.2. Khi nào cần cấu hình riêng cho một API?

Spring Boot auto instrumentation tạo meter theo những dimension được framework hỗ trợ, ví dụ method, status, outcome và URI template. Cấu hình `percentiles-histogram.http.server.requests=true` áp dụng cho **meter HTTP này**, không chỉ riêng `/orders`. Nếu API có nhiều endpoint với chi phí/cardinality cao, hãy đánh giá phạm vi metrics, filter/ObservationConvention hoặc custom timer chuyên biệt và chọn ngân sách bucket phù hợp. Đừng để URI có tham số động như `/orders/123`, `/orders/456` thành các nhãn khác nhau; dùng template `/orders/{id}`.

## 5. Tạo histogram bằng một custom Micrometer Timer

Khi muốn theo dõi **thời gian nghiệp vụ xử lý thanh toán** khác với tổng thời gian HTTP, có thể instrument timer riêng thay vì phụ thuộc vào request timer mặc định. Ví dụ Java sử dụng Micrometer `Timer.Sample`, lưu mẫu đúng một lần dù thao tác thành công hoặc lỗi:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.concurrent.Callable;

@Component
public class PaymentLatencyMetrics {

    private final MeterRegistry registry;
    private final Timer successTimer;
    private final Timer errorTimer;

    public PaymentLatencyMetrics(MeterRegistry registry) {
        this.registry = registry;
        this.successTimer = buildTimer(registry, "success");
        this.errorTimer = buildTimer(registry, "error");
    }

    private static Timer buildTimer(MeterRegistry registry, String outcome) {
        return Timer.builder("checkout.payment.duration")
                .description("Time to process a payment")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(1))
                .minimumExpectedValue(Duration.ofMillis(5))
                .maximumExpectedValue(Duration.ofSeconds(3))
                .register(registry);
    }

    public <T> T record(Callable<T> action) throws Exception {
        Timer.Sample sample = Timer.start(registry);
        boolean successful = false;
        try {
            T result = action.call();
            successful = true;
            return result;
        } finally {
            sample.stop(successful ? successTimer : errorTimer);
        }
    }
}
```

Trong service xử lý nghiệp vụ có thể gọi:

```java
// Ví dụ gọi tại lớp service, giả sử paymentGateway đã được inject:
PaymentReceipt receipt = paymentLatencyMetrics.record(
        () -> paymentGateway.charge(command)
);
```

Hai timer có cùng tên nhưng khác nhãn `outcome`. Mỗi lần gọi `record(...)` sẽ ghi một quan sát vào một trong hai timer, kể cả khi `action.call()` ném exception. Cấu hình hai timer được tạo **một lần trong constructor**, không tạo meter mới với nhãn request ID ở mỗi lần gọi. Nếu cần phân biệt các loại lỗi, nên gắn nhãn **số lượng giá trị hữu hạn** (chẳng hạn `outcome=success/error`), không gắn exception message hoặc mã giao dịch cá nhân vào tag.

Tên trong code `checkout.payment.duration` thường được registry Prometheus chuẩn hóa thành:

```text
checkout_payment_duration_seconds_bucket{outcome="success",le="0.3"} ...
checkout_payment_duration_seconds_bucket{outcome="success",le="+Inf"} ...
checkout_payment_duration_seconds_count{outcome="success"} ...
checkout_payment_duration_seconds_sum{outcome="success"} ...
```

Các dòng này chỉ minh họa tên metric và mẫu label. Với Prometheus Java Client, thứ tự nhãn và cách định dạng `le` có thể khác; hãy xem dữ liệu thật. `_sum` và `_count` phản ánh các quan sát từ khi timer khởi tạo/được reset, không phải số lượng chỉ trong một cửa sổ 5 phút. Cửa sổ 5 phút được tính **ở Prometheus bằng `rate()` hoặc `increase()`**.

**Không đo trùng một đại lượng mà không giải thích:** auto timer HTTP và custom timer nghiệp vụ có thể cùng ghi nhận một request nhưng đo những phạm vi thời gian khác nhau. Chúng là hai bộ số liệu độc lập, không nên cộng cả hai vào một phép tính SLI.

## 6. Kiểm tra histogram ngay trên endpoint, không phỏng đoán

### 6.1. Xác minh registry và tên meter

Thử truy cập:

```bash
curl -fsS http://localhost:8080/actuator/prometheus
```

Một số dấu hiệu:

- Trả **404**: Actuator/registry chưa đủ, endpoint chưa được expose hoặc URL/management port sai.
- Trả **401/403**: bị bảo vệ bởi Spring Security/proxy, cần cấp quyền scrape phù hợp; không nên tắt bảo mật bừa.
- Trả **200** với các metric khác nhưng không thấy `http_server_requests_seconds_bucket`: có thể chưa có request hoàn tất, tên meter khác, cấu hình histogram không khớp tên hoặc registry không xuất dạng classic bucket đang tìm.
- Có `http_server_requests_seconds_count` và `_sum` nhưng **không có `_bucket`**: đây là bằng chứng **chưa nhìn thấy classic histogram bucket**; Timer vẫn có thể đang hoạt động.

Đối với phần lớn shell kiểu Unix:

```bash
curl -fsS http://localhost:8080/actuator/prometheus \
  | grep -E '^http_server_requests_seconds_(bucket|count|sum)'
```

Với custom timer:

```bash
curl -fsS http://localhost:8080/actuator/prometheus \
  | grep -E '^checkout_payment_duration_seconds_(bucket|count|sum)'
```

**Điểm kiểm tra cần thiết:** có ít nhất một dòng `_bucket{...,le="..."}` cho đúng nhãn của request đã phát sinh, có bucket `+Inf` và có `_count`, `_sum` cho cùng tổ hợp nhãn **ngoại trừ `le`**. Không chỉ grep tên metric rồi suy ra rằng bucket đã đủ.

### 6.2. Tạo request có kiểm soát

Một timer thường không phát series cho tổ hợp nhãn chưa từng được sử dụng. Hãy gọi endpoint nghiệp vụ vài lần để chắc chắn timer đã ghi quan sát:

```bash
# Thay bằng endpoint thử nghiệm có thật của ứng dụng.
for i in 1 2 3 4 5; do
  curl -fsS -o /dev/null http://localhost:8080/orders/demo
done

# Xem exposition sau khi có dữ liệu.
curl -fsS http://localhost:8080/actuator/prometheus \
  | grep -E '^http_server_requests_seconds_(bucket|count|sum)'
```

Đường dẫn `/orders/demo` chỉ là ví dụ. Nếu ứng dụng không có endpoint đó hoặc endpoint yêu cầu xác thực, thay bằng một request thành công trong môi trường lab. Tránh sinh tải lớn lên production để “cho đủ mẫu”. Nếu cần mô phỏng các mức latency cụ thể, tạo endpoint kiểm thử có delay được kiểm soát **chỉ trong môi trường lab**, không expose chức năng tạo delay tùy ý cho người dùng bên ngoài.

### 6.3. Kiểm tra tính cộng dồn của bucket

Với một tổ hợp nhãn cụ thể, giả sử scrape thu được:

| Upper bound (giây) | Số request tích lũy |
| --- | ---: |
| `le="0.1"` | 180 |
| `le="0.3"` | 240 |
| `le="1.0"` | 248 |
| `le="+Inf"` | 250 |
| `_count` | 250 |

Các bucket phải **không giảm** khi upper bound tăng. Giá trị `+Inf` phải khớp tổng count tương ứng trong snapshot nhất quán. Chú ý metadata và label set: nếu so bucket `method=GET,status=200` với count `status=500` thì phép so không có ý nghĩa.

Những bucket chưa có request trong vùng cũng vẫn có thể được công bố với giá trị giống bucket trước. **Hai bucket cùng giá trị là bình thường**, không chứng minh exporter lỗi.

### 6.4. Kiểm tra `Content-Type` và kiểu histogram

Exposition có thể là Prometheus text hoặc OpenMetrics tùy phiên bản client, thương lượng HTTP và cấu hình. Kiểm tra header:

```bash
curl -i http://localhost:8080/actuator/prometheus
```

Bài này trình bày **classic histogram** với các chuỗi `_bucket`, `_sum`, `_count`. Nếu ứng dụng hoặc Prometheus đang dùng **native histogram** hay kiểu ingest chuyển đổi classic thành native histogram with custom buckets (NHCB), dữ liệu được lưu/truy vấn có thể không còn biểu diễn hoàn toàn như classic series riêng. Không chẩn đoán sai “bucket biến mất” chỉ vì đang xem output hoặc dữ liệu ở một định dạng khác; cần xác định loại histogram đang sử dụng từ chính endpoint và cấu hình ingest.

## 7. Cấu hình scrape Prometheus theo từng instance

Khi endpoint hoạt động, Prometheus cần thu thập **từng instance ứng dụng**. Ví dụ:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s

scrape_configs:
  - job_name: checkout-spring
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - 'checkout-1.internal:8080'
          - 'checkout-2.internal:8080'
        labels:
          service: checkout
          environment: staging
```

Mỗi địa chỉ phải trỏ tới **một instance ổn định**, không phải load balancer luân phiên nhiều backend. Nếu các bucket của những tiến trình khác nhau bị gắn vào cùng một series, counter bucket có thể nhảy giảm/tăng bất thường và `rate()` bị sai. Với hạ tầng động, dùng service discovery/target relabeling để khám phá từng Pod/instance và giữ nhãn `instance` khác nhau.

Kiểm tra trước và sau khi nạp cấu hình:

```bash
promtool check config prometheus.yml
```

Sau khi reload, mở **Status → Targets** để xem endpoint thực, lần scrape gần nhất và lỗi. Lưu ý `up=1` chứng minh lần scrape thành công theo đánh giá scraper, **không chứng minh đủ mọi bucket hay metric nghiệp vụ**.

## 8. Truy vấn PromQL để kiểm tra dữ liệu histogram đã ingest

Ví dụ dưới đây giả định exporter công bố **classic histogram** theo tên `http_server_requests_seconds` và nhãn `job="checkout-spring"`; phải thay nhãn/tên dựa trên output thật.

### 8.1. Xác nhận target và bucket tồn tại

```promql
up{job="checkout-spring"}
```

```promql
http_server_requests_seconds_bucket{job="checkout-spring"}
```

```promql
http_server_requests_seconds_count{job="checkout-spring"}
```

Nếu `up=1` nhưng truy vấn `_bucket` rỗng, kiểm tra ba nơi: **HTTP exposition**, `metric_relabel_configs` và tên/nhãn dùng trong PromQL. Khi không có sample sau instrument, meter tương ứng cũng có thể chưa được tạo.

### 8.2. Tốc độ request từ histogram

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{job="checkout-spring"}[5m])
)
```

`_count` hoạt động như counter: tốc độ request/giây được tính bằng `rate()`, hàm này xét các mẫu trong cửa sổ và nhận diện những counter reset quan sát được. Chọn cửa sổ đủ mẫu so với `scrape_interval`; thường bắt đầu với cửa sổ ít nhất khoảng **bốn lần interval**, rồi điều chỉnh cho độ ổn định của dashboard.

### 8.3. Tỷ lệ request **≤ 300 ms**

Nếu exporter thực sự có bucket đúng `le="0.3"`:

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

Giải thích: tử số là tốc độ request có thời lượng ≤ 0,3 giây, mẫu số là tốc độ **mọi** request trong cùng tập nhãn được chọn. Tỷ lệ là một số từ 0 đến 1 trong điều kiện dữ liệu nhất quán, không phải phần trăm tự động (nhân 100 để hiển thị % nếu cần). Nếu không tồn tại bucket `le="0.3"`, truy vấn có thể không trả dữ liệu hoặc chỉ tính một phần các instance có bucket đó; **không có nội suy** trong phép đếm này.

**Quan trọng với SLO:** nếu mục tiêu là “99% request trong 300 ms” nhưng metric bao gồm cả request `status=500`, cần quyết định thất bại HTTP có tính vào phép đo hay được đo riêng. Một SLO thực tế cần định nghĩa đối tượng hợp lệ (ví dụ loại traffic synthetic, health-check hoặc request hủy) nhất quán cho cả tử và mẫu, tránh sửa nhãn một bên mà quên bên còn lại.

### 8.4. Ước lượng p95 toàn dịch vụ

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

Nếu cần p95 theo API URI template:

```promql
histogram_quantile(
  0.95,
  sum by (uri, le) (
    rate(http_server_requests_seconds_bucket{
      job="checkout-spring"
    }[5m])
  )
)
```

Ba điểm không được nhầm:

1. Dùng **`rate()` trước `sum()`** để tính đúng tốc độ trên từng counter bucket và xử lý reset của từng instance.
2. Khi tính `histogram_quantile()` trên **classic histogram**, tập nhóm phải **giữ nhãn `le`**. Nếu bỏ `le`, mất thông tin ranh giới bucket cần cho tính quantile.
3. p95 tính từ classic bucket là **ước lượng dựa trên phép nội suy** trong bucket chứa phân vị; độ chính xác phụ thuộc độ rộng bucket và phân bố quan sát.

Với bảng ở phần 2, 95% × 250 = 237,5, nằm giữa bucket 100 ms (180) và 300 ms (240). Nội suy tuyến tính minh họa:

```text
p95 ≈ 0.1 + (237.5 - 180) / (240 - 180) × (0.3 - 0.1)
    ≈ 0.292 s
```

Con số 292 ms chỉ là **ước lượng**, không khẳng định request p95 thực sự chậm đúng 292 ms. Nếu mọi request trong bucket (100, 300] tập trung sát 300 ms hoặc sát 100 ms, sai số nội suy có thể đáng kể. Bucket càng gần ngưỡng quan tâm, phép tính thường càng hữu ích.

### 8.5. Độ trễ trung bình từ sum/count

```promql
sum(rate(http_server_requests_seconds_sum{job="checkout-spring"}[5m]))
/
sum(rate(http_server_requests_seconds_count{job="checkout-spring"}[5m]))
```

Đây là thời gian trung bình **theo giây**, không phải p95. Với thời lượng không âm, `_sum` thường tăng tương tự counter; nếu đối tượng có giá trị âm (không điển hình cho độ trễ), phải xem lại cách áp dụng `rate()`.

### 8.6. Nếu hệ thống thực sự dùng native histogram

Native histogram thường cung cấp một series histogram không cần các series classic `_bucket` riêng biệt. Biểu thức tổng hợp p95 có dạng:

```promql
histogram_quantile(
  0.95,
  sum by (uri) (
    rate(http_server_requests_seconds{job="checkout-spring"}[5m])
  )
)
```

Đây là **biểu thức cho metric native histogram có tên thực tế `http_server_requests_seconds`**, không thay thế tùy tiện cho truy vấn classic nếu hệ thống chỉ có `_bucket`. Native histogram và cơ chế chuyển đổi classic thành NHCB phụ thuộc hỗ trợ của phiên bản client, Prometheus và cấu hình ingest. Khi điều tra, cần xác minh loại mẫu thực tế thay vì kết luận từ tên metric một cách máy móc.

## 9. Kiểm chứng bằng dữ liệu đối chứng trước và sau bật histogram

Một thay đổi cấu hình chỉ đáng tin cậy khi có **baseline**. Tạo hai trạng thái trong lab/staging, giữ gần như cùng workload:

| Hạng mục kiểm tra | Trước bật histogram | Sau bật histogram | Kỳ vọng |
| --- | --- | --- | --- |
| Meter `http.server.requests` | Có thể tồn tại | Vẫn tồn tại | Không đổi tên bất ngờ |
| `_count` và `_sum` | Thường có khi đã có quan sát | Có | Các tổng số vẫn mang ý nghĩa cũ |
| `_bucket{le=...}` | Có thể **không có** | Có nhiều series tương ứng upper bound | Bằng chứng bucket đã công bố |
| Bucket `+Inf` | Không có nếu chưa có classic histogram | Có | Đồng nhất với `_count` cho cùng label set |
| Bucket 300 ms | Không nhất thiết có | Có nếu SLO 300 ms được áp dụng đúng | Hỗ trợ truy vấn mục tiêu “≤ 300 ms” |
| `up` và scrape duration | Endpoint hoạt động | Vẫn hoạt động | Có dữ liệu nhưng không làm scrape quá tải |
| Số series trong TSDB | Ít hơn | **Có thể tăng đáng kể** | Nằm trong ngân sách lưu trữ/cardinality |

Để tránh đo khác thời điểm:

1. Dùng một workload kiểm thử tạo số request đủ nhiều và phân bố thời gian gần tương tự.
2. Chụp lại output `/actuator/prometheus`, chú ý cả `_count` lẫn các ranh giới `le`.
3. So sánh series trước/sau bằng PromQL trong cửa sổ có đủ các kỳ scrape.
4. Tính lại SLI (tỷ lệ ≤ 300 ms, p95) và xác nhận đơn vị giây, nhãn và traffic chọn lọc nhất quán.
5. Quan sát lượng mẫu, thời gian scrape và dung lượng TSDB trước khi bật histogram rộng cho toàn bộ service.

### 9.1. Đếm số series bucket trong Prometheus

```promql
count(http_server_requests_seconds_bucket{job="checkout-spring"})
```

Đếm theo instance:

```promql
count by (instance) (
  http_server_requests_seconds_bucket{job="checkout-spring"}
)
```

Nếu khác biệt giữa các instance quá lớn, có thể có vấn đề cấu hình histogram không đồng nhất, nhiều tổ hợp nhãn phát sinh ở một instance hoặc traffic chưa đến một số endpoint. **Không suy ra mọi instance phải có số series giống hệt nhau**, vì các nhãn method/status/uri chỉ tạo series khi tổ hợp đó phát sinh.

### 9.2. Đọc số mẫu ở tầng scraper

```promql
scrape_samples_scraped{job="checkout-spring"}
```

```promql
scrape_samples_post_metric_relabeling{job="checkout-spring"}
```

Hai metric này giúp biết exporter đang trả bao nhiêu mẫu và còn bao nhiêu mẫu sau metric relabeling, nhưng **không trực tiếp xác nhận histogram hợp lệ**. Nếu `metric_relabel_configs` loại `_bucket`, exporter vẫn có thể công bố đúng trên HTTP còn TSDB không có bucket.

## 10. Chọn ranh giới bucket và ước tính cardinality

Histogram có giá trị khi bucket đặt sát những ngưỡng muốn phân tích. Chẳng hạn dịch vụ checkout có SLO 99% request xử lý trong 300 ms:

| Ranh giới gợi ý | Mục đích |
| --- | --- |
| 50 ms, 100 ms | Theo dõi luồng request nhanh và thay đổi phía network/cache |
| 200 ms, **300 ms** | Quan sát sát ngưỡng SLO |
| 500 ms, 1 giây | Nhận biết request chậm nhưng còn trong vùng chấp nhận nhất định |
| 3 giây, `+Inf` | Quan sát tail latency và các request vượt quá ngưỡng xa |

Các ngưỡng này chỉ là **gợi ý**. Nếu API thường mất vài giây để xử lý batch, bucket cỡ 50 ms không có nhiều ý nghĩa. Nếu API đặt mục tiêu 20 ms, bucket 100 ms lại quá thô. Đặt bucket dựa trên SLO và phân bố thực tế, không sao chép cấu hình của dịch vụ khác.

### 10.1. Ước lượng số chuỗi mới

Với classic histogram, mỗi tổ hợp nhãn có thể tạo **một series cho mỗi bucket**, cộng thêm `_sum` và `_count`. Ví dụ có:

- 20 URI template.
- 4 HTTP method.
- 5 status code quan sát được.
- 15 instance.
- 12 bucket (đã bao gồm `+Inf`).

Số tổ hợp nhãn tối đa theo phép nhân minh họa:

```text
20 × 4 × 5 × 15 = 6.000 tổ hợp label
6.000 × (12 bucket + _sum + _count) = 84.000 series
```

Đây là **cận lý thuyết theo các chiều đã liệt kê**, không phải cam kết sẽ có 84.000 series: nhiều tổ hợp có thể không bao giờ xuất hiện; một số metric, label hoặc bucket thực tế khác ví dụ. Tuy nhiên phép tính cho thấy một thay đổi nhỏ về bucket nhân lên theo số URI, status, method và replica.

Để tối ưu:

- Dùng **URI template** như `/orders/{id}`, không dùng URL thực có mã đơn hàng.
- Không thêm `user_id`, `session_id`, `request_id`, `trace_id` vào labels của histogram.
- Chỉ bật phân bố chi tiết cho meter quan trọng; áp dụng khoảng min/max hợp lý.
- Giảm những tag không cần thiết từ instrumentation nếu có thể chứng minh không làm mất danh tính/ý nghĩa metric.
- Theo dõi memory footprint của ứng dụng (histogram duy trì các bộ đếm) và ingest/storage của Prometheus.

## 11. Những lỗi dễ bị bỏ qua khi kiểm tra histogram

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| Có `_sum`, `_count` nhưng không có `_bucket` | Chưa bật histogram cho đúng meter hoặc tên meter không khớp | Kiểm tra `application.properties`, tên meter qua Actuator và exposition |
| Có bucket nhưng thiếu `le="0.3"` | Chưa cấu hình SLO 300 ms hoặc giá trị label khác cách viết kỳ vọng | Xem toàn bộ `le` ở endpoint, bảo đảm bucket đúng 300 ms thật sự có |
| Bucket xuất hiện trên exporter nhưng không có trên Prometheus | Job scrape sai endpoint, metric relabel đã lọc, lỗi scrape/ingest | So sánh HTTP body với Status → Targets và PromQL |
| `histogram_quantile()` không có kết quả | Thiếu `_bucket`, thiếu `le` trong aggregation, dữ liệu chưa đủ mẫu hoặc bộ lọc quá chặt | Kiểm tra series bucket và dùng cửa sổ rate đủ dài |
| p95 khác hẳn thời gian trung bình | Phân bố lệch, tail latency hoặc nội suy trong bucket rộng | So sánh `_sum/_count`, bucket và phân bố thực tế; đừng coi p95 là mean |
| p95 toàn dịch vụ sai sau khi scale | Scrape qua load balancer, bỏ `instance` trước ingest hoặc tổng hợp sai thứ tự | Scrape từng replica, dùng `rate` trước `sum by (le)` |
| 100 ms bucket không tăng dù có request | Không có request ở mức đó, label set không khớp hoặc chưa hoàn tất | Tạo traffic có kiểm soát, kiểm tra `_count` và mọi bucket của cùng series |
| Số series tăng đột biến | Quá nhiều bucket nhân với nhiều URI/status/instance, nhãn động | Đo `count(_bucket)`, cardinality theo nhãn; cắt giảm từ nguồn |
| Chỉ thấy metric `quantile="0.95"` | Đang xuất percentile phía client, không nhất thiết có classic histogram | Phân biệt `publishPercentiles` với `publishPercentileHistogram` |
| Histogram thay đổi tên sau nâng cấp client | Thay đổi Micrometer/Prometheus registry hoặc naming conventions | So sánh endpoint control/candidate, điều chỉnh query sau khi xác minh |

### 11.1. Client-side percentiles không thay thế histogram aggregatable

Micrometer hỗ trợ `publishPercentiles(0.5, 0.95)` hoặc cấu hình `management.metrics.distribution.percentiles...` để tính percentile trong ứng dụng. Những percentile **không thể được lấy trung bình giữa nhiều instance** để ra p95 của tổng lưu lượng.

**Sai về mặt thống kê:**

```promql
avg(http_server_requests_seconds{quantile="0.95"})
```

Kết quả sẽ là trung bình các p95 cục bộ (nếu tồn tại metric đó), **không** phải p95 toàn dịch vụ. Khi cần p95 tổng hợp, dùng histogram bucket rồi `histogram_quantile()` như phần 8. Cũng không nên bật đồng thời client-side percentiles và percentile histogram chỉ vì muốn “đủ thông tin”; có phiên bản Prometheus Java Client không hỗ trợ hai dạng đó dưới cùng tên metric, còn bản thân client-side percentile sẽ làm phát sinh thêm series và chi phí.

### 11.2. Bỏ nhãn `le` là phá hỏng classic histogram

Ví dụ cấu hình gây lỗi:

```yaml
metric_relabel_configs:
  - action: labeldrop
    regex: le
```

Tất cả bucket của cùng một tổ hợp nhãn khác bị biến thành **cùng danh tính chuỗi**, vì ranh giới bucket đã mất. Prometheus không tự cộng lại thành một histogram mới; tùy tình huống có thể bỏ mẫu hoặc lỗi ingest. Không xóa `le` để giảm cardinality. Nếu cần ít bucket hơn, hãy cấu hình phạm vi và ranh giới tại Micrometer, hoặc giảm các meter không cần thiết.

## 12. Bài thực hành: kiểm tra một histogram từ dữ liệu thô

### Tình huống

Dịch vụ `orders` có hai instance được scrape mỗi 15 giây. Sau khi bật histogram cho `http.server.requests`, bạn nhận được snapshot **đối chứng** sau cho một instance, một URI và một HTTP method/status (đã lược `job` và `instance`):

```text
http_server_requests_seconds_bucket{uri="/orders/{id}",method="GET",status="200",le="0.1"} 180
http_server_requests_seconds_bucket{uri="/orders/{id}",method="GET",status="200",le="0.3"} 240
http_server_requests_seconds_bucket{uri="/orders/{id}",method="GET",status="200",le="1.0"} 248
http_server_requests_seconds_bucket{uri="/orders/{id}",method="GET",status="200",le="+Inf"} 250
http_server_requests_seconds_count{uri="/orders/{id}",method="GET",status="200"} 250
http_server_requests_seconds_sum{uri="/orders/{id}",method="GET",status="200"} 32.6
```

**Câu hỏi:**

1. Snapshot có bao nhiêu request? Bao nhiêu request ≤ 300 ms? Bao nhiêu request > 1 giây?
2. Trung bình độ trễ tính bằng giây và mili giây là bao nhiêu?
3. Có thể khẳng định p95 đúng bằng 300 ms không? Nếu không, ước lượng thô nằm ở vùng nào?
4. Viết PromQL tính tỷ lệ request ≤ 300 ms trên **tất cả instance** trong 5 phút.
5. Viết PromQL ước lượng p95 của riêng URI `/orders/{id}` trên cả hai instance.
6. Nếu một instance không có bucket `le="0.3"` thì truy vấn tỷ lệ ≤ 300 ms có còn đầy đủ không?
7. Nếu `up=1` nhưng `_bucket` rỗng, hãy nêu ba bước điều tra đầu tiên.

### Đáp án và lập luận

1. Có **250** request; **240** request ≤ 300 ms; **250 − 248 = 2** request > 1 giây.
2. Trung bình = `32,6 / 250 = 0,1304 s = 130,4 ms`.
3. Không. Mốc 95% là quan sát thứ 237,5, nằm trong bucket `(100 ms, 300 ms]`. Nếu nội suy tuyến tính theo cách classic histogram, p95 khoảng **292 ms**, nhưng đây chỉ là ước lượng phụ thuộc bucket.

**Tỷ lệ ≤ 300 ms:**

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    job="orders",uri="/orders/{id}",le="0.3"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    job="orders",uri="/orders/{id}"
  }[5m])
)
```

**p95 toàn bộ instance cho đúng URI:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="orders",uri="/orders/{id}"
    }[5m])
  )
)
```

6. **Không đảm bảo đầy đủ.** Nếu một instance thiếu `le="0.3"` thì tử số bỏ qua instance đó nhưng mẫu số `_count` vẫn có thể tính cả hai. Kết quả sẽ đánh giá sai tỷ lệ. Cần chuẩn hóa cấu hình bucket trên toàn bộ replica trước khi coi chỉ số là SLI.
7. Kiểm tra (a) endpoint có trả `_bucket` không, (b) tên meter và `percentiles-histogram`/`slo` đã bật cho đúng meter chưa, (c) `metric_relabel_configs` có đang loại bucket trước ingest không. Sau đó kiểm tra nhãn trong PromQL và số lần request đã tạo quan sát.

**Lưu ý:** số liệu snapshot là counter tích lũy, còn truy vấn `rate(...[5m])` tính **tốc độ trên cửa sổ**, nên không nhất thiết trả đúng `240/250` nếu dữ liệu chỉ là snapshot một thời điểm. Không dùng một ảnh chụp duy nhất để khẳng định SLI của 5 phút vừa qua.

## 13. Quy trình vận hành trước khi công bố rộng

1. **Xác định SLI/SLO:** timer nào, endpoint nào, đơn vị giây, mục tiêu bao nhiêu ms và request nào tính vào mẫu.
2. **Kiểm tra tên meter:** Spring Boot auto HTTP timer hay custom timer? Xác minh với Actuator và code.
3. **Chọn bucket:** đặt bucket tại ranh giới SLO, chọn `minimumExpectedValue`/`maximumExpectedValue` theo phân bố, tránh bộ bucket quá rộng không cần thiết.
4. **Kiểm tra dependencies:** Actuator + Prometheus registry theo BOM Spring Boot; không lẫn client legacy/new không kiểm soát.
5. **Sinh traffic có kiểm soát:** ở lab/staging, bảo đảm đủ request cho meter và từng nhóm nhãn quan trọng.
6. **Đọc exposition thật:** kiểm tra `_bucket`, `le`, `+Inf`, `_sum`, `_count` trên cùng label set; đối chiếu thứ tự cumulative.
7. **Scrape từng instance:** xác nhận `up`, URL target, `scrape_samples_scraped`; so sánh dữ liệu exporter với PromQL.
8. **Xác minh truy vấn:** `rate`, tỷ lệ ≤ SLO, p95, average; giữ `le` cho classic histogram; đảm bảo tử/mẫu cùng scope.
9. **Đánh giá chi phí:** số series bucket, tải scrape, CPU/heap ứng dụng, TSDB và remote write nếu có.
10. **Triển khai canary và rollback:** so sánh dữ liệu và dashboard trước/sau, tránh thay đổi đồng loạt mọi ứng dụng khi chưa biết tác động cardinality.

## 14. Kết luận

**Timer không đồng nghĩa histogram đã được công bố.** Với Spring Boot/Micrometer, cần chủ động bật percentile histogram hoặc SLO buckets, tạo quan sát thực tế rồi xác minh các series `_bucket{le=...}` cùng `_count` và `_sum` ở **endpoint Prometheus thật**. Classic histogram là các counter tích lũy theo upper bound; muốn tính tỷ lệ dưới ngưỡng thì chọn đúng bucket, muốn tính p95 trên nhiều replica thì `rate()` từng series rồi `sum by (le)` trước `histogram_quantile()`.

Chất lượng dữ liệu không chỉ do cú pháp properties: thiết kế bucket phải phù hợp SLO, nhãn phải ổn định, scrape phải theo từng instance và chi phí cardinality phải được đo. Đó là nền tảng để dùng histogram trong dashboard Grafana và alerting rules mà không tạo cảm giác chính xác giả.

### Tham khảo chính thức

- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): `publishPercentileHistogram()`, `serviceLevelObjectives()`, `publishPercentiles()`, min/max và chi phí bucket.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): HTTP server metrics, Prometheus Actuator endpoint và cấu hình `management.metrics.distribution.*`.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): classic/native histogram, bucket cumulative, tính SLO và quantile, giới hạn nội suy.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `histogram_quantile()`, `rate()`, xử lý classic và native histogram.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, timeout, relabeling và metric filtering.
