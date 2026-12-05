# Cấu hình histogram, percentile và ranh giới mục tiêu mức dịch vụ

Trong chương **Tùy biến metrics** của Spring Boot Actuator, việc chọn cách biểu diễn phân bố quan trọng không kém việc ghi nhận thời gian xử lý. Giá trị trung bình có thể thấp trong khi một nhóm người dùng phải chờ rất lâu. Histogram giữ thông tin về phân bố, percentile mô tả phần đuôi, còn ranh giới mục tiêu mức dịch vụ giúp đếm trực tiếp số yêu cầu đáp ứng một ngưỡng đã cam kết.

Bài học sử dụng Micrometer để xuất timer sang Prometheus. Ví dụ truy vấn áp dụng cho **classic histogram**, có chuỗi thời gian hậu tố `_bucket`. Native histogram và registry khác cần định dạng, truy vấn tương ứng. Cấu hình phân bố không tự tạo dashboard, cảnh báo hay thay đổi trạng thái health/readiness.

## 1. Chuyển yêu cầu vận hành thành phép đo

Giả sử dịch vụ có mục tiêu:

> Ít nhất 99% yêu cầu POST đến tuyến /orders, tính cả yêu cầu thành công và thất bại, phải hoàn thành trong 250 ms trên cửa sổ đánh giá 30 ngày.

Đây là mục tiêu **độ trễ**. Một phản hồi lỗi được trả trong 20 ms vẫn đạt điều kiện thời gian theo định nghĩa trên. Nếu cần đo “thành công và nhanh”, phải thêm điều kiện thành công vào định nghĩa và xác định mẫu số gồm những yêu cầu nào.

Ba câu hỏi cần ba phép đo khác nhau:

| Câu hỏi | Dữ liệu sử dụng | Ví dụ |
|---|---|---|
| Mỗi lượt mất trung bình bao lâu? | Tổng thời gian và số lượt | Trung bình trong 5 phút |
| Nhóm lượt chậm có độ trễ bao nhiêu? | Phân bố quan sát | p95 hoặc p99 |
| Bao nhiêu lượt đáp ứng cam kết? | Số lượt tại đúng ngưỡng và tổng số lượt | Tỷ lệ hoàn thành trong 250 ms |

**SLI** là chỉ số thực đo, chẳng hạn tỷ lệ dưới 250 ms. **SLO** là mục tiêu đặt lên chỉ số đó, chẳng hạn ít nhất 99% trong 30 ngày. **Ranh giới histogram** 250 ms chỉ tạo dữ liệu để đo; nó chưa chứa mục tiêu 99% hoặc cửa sổ 30 ngày.

Không dùng p95 để thay thế mọi câu hỏi. Đạt p95 dưới 250 ms chưa đủ chứng minh 99% lượt xử lý dưới 250 ms.

## 2. Histogram lưu gì?

Classic histogram của Prometheus dùng các bucket có nhãn `le` biểu diễn **cận trên bao gồm chính giá trị đó**. Số đếm lũy kế qua các cận: quan sát 80 ms góp vào bucket 100 ms, 250 ms, 500 ms và `+Inf`. Không hiểu các bucket là những khoảng rời nhau. Xem [kiểu dữ liệu histogram của Prometheus](https://prometheus.io/docs/concepts/metric_types/).

Giả sử có sáu quan sát:

```text
40 ms, 80 ms, 120 ms, 200 ms, 300 ms, 900 ms
```

| Cận trên | Số lượt lũy kế |
|---|---:|
| 100 ms | 2 |
| 250 ms | 4 |
| 500 ms | 5 |
| 1 s | 6 |
| +Inf | 6 |

Tỷ lệ đạt ngưỡng 250 ms là `4 / 6 ≈ 66,67%`. Cộng mọi bucket sẽ đếm lặp một quan sát nhiều lần.

Histogram còn có tổng số lượt và tổng thời gian. Với timer xuất sang Prometheus, thời gian được biểu diễn bằng giây. Một phần dữ liệu minh họa:

```text
http_server_requests_seconds_bucket{uri="/orders",method="POST",le="0.25"} 4
http_server_requests_seconds_count{uri="/orders",method="POST"} 6
http_server_requests_seconds_sum{uri="/orders",method="POST"} 1.64
```

Ví dụ đã lược bỏ các tag khác thường có ở HTTP timer để dễ đọc. Tổng 1,64 giây đúng bằng tổng sáu quan sát trên. Các hậu tố timer được mô tả trong [Micrometer Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html).

## 3. Hai cách tạo percentile

Percentile thứ 95, thường viết p95, là giá trị mô tả vị trí khoảng 95% quan sát ở phía dưới nó. Các triển khai thường dùng phép xấp xỉ; giá trị này không phải bảo đảm tuyệt đối cho từng người dùng.

| Cách thu thập | Nơi tính percentile | Khả năng tổng hợp |
|---|---|---|
| Client-side percentile | Ứng dụng tính p50, p95, p99 cho từng meter và bộ tag | Không thể gộp các percentile riêng để suy ra percentile toàn dịch vụ |
| Percentile histogram | Ứng dụng xuất bucket, backend tính percentile | Có thể cộng bucket tương thích rồi tính percentile chung |

Client-side percentile hữu ích khi backend không tính percentile từ histogram hoặc khi cần giá trị riêng cho từng meter. Với Prometheus và nhiều replica, histogram phù hợp cho nhu cầu tổng hợp. Không mặc định bật cả hai: ngoài chi phí bổ sung, Prometheus Java Client 1.x không hỗ trợ đồng thời hai cách dưới cùng tên metric. Xem [Histograms and Percentiles của Micrometer](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).

### Không lấy trung bình p95 của các instance

Giả sử A xử lý 10.000 lượt nhanh, B xử lý 20 lượt chậm. Trung bình hai p95 trao trọng số bằng nhau cho hai instance, dù lượng yêu cầu khác nhau. Trung bình có trọng số cũng không khôi phục được phần phân bố đã mất.

Cách tổng hợp classic histogram là tính tốc độ tăng của từng bucket, cộng các bucket tương ứng, rồi tính quantile. Các chuỗi được cộng phải đo cùng ý nghĩa và có ranh giới tương thích. Nếu các replica dùng bộ ranh giới khác nhau trong thời gian triển khai, kết quả tổng hợp có thể sai lệch.

## 4. Cấu hình theo tên meter trong Spring Boot

Spring Boot cung cấp các thuộc tính `management.metrics.distribution.*` để tùy biến phân bố. Khóa cấu hình dùng tên Micrometer như `http.server.requests`, trong khi tên xuất Prometheus có thể là `http_server_requests_seconds_*`. Không dùng tên đã đổi cho Prometheus làm khóa cấu hình Boot.

| Thuộc tính | Mục đích |
|---|---|
| `percentiles-histogram` | Bật bộ bucket để backend ước lượng percentile |
| `percentiles` | Chọn percentile được tính trong ứng dụng |
| `slo` | Thêm ranh giới cụ thể phục vụ đo mục tiêu dịch vụ |
| `minimum-expected-value` | Giới hạn dưới của miền bucket sinh tự động |
| `maximum-expected-value` | Giới hạn trên của miền bucket sinh tự động |
| `expiry`, `buffer-length` | Điều chỉnh các thống kê cục bộ có cơ chế hết hạn |

Xem [Spring Boot: Per-meter customizations](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html). Không giả định số bucket mặc định giống nhau giữa mọi phiên bản Micrometer.

### 4.1. Histogram để xem p95/p99 và đo SLO

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        "http.server.requests": true
      slo:
        "http.server.requests": 100ms,250ms,500ms,1s
      minimum-expected-value:
        "http.server.requests": 1ms
      maximum-expected-value:
        "http.server.requests": 5s
```

Ứng dụng cần Actuator, registry Prometheus và HTTP instrumentation thực sự ghi timer này. Endpoint Prometheus phải được cho phép truy cập từ hệ thống giám sát theo chính sách bảo mật của ứng dụng.

Trong dự án Maven dùng dependency management của Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Để Boot quản lý phiên bản tương thích của Micrometer và registry. Tạo một số yêu cầu trước khi kiểm tra vì meter hoặc chuỗi dữ liệu có thể chưa xuất hiện khi chưa được ghi.

Cấu hình trên xuất bộ bucket phục vụ percentile và bổ sung các cận SLO. Nó không có nghĩa là chỉ xuất bốn bucket ghi trong YAML. Các ranh giới trùng nhau không làm một quan sát được tính thêm lần nữa trong cùng bucket.

### 4.2. Chỉ đo vài ngưỡng cố định

Nếu chỉ cần tỷ lệ dưới 250 ms và 1 s:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        "http.server.requests": false
      slo:
        "http.server.requests": 250ms,1s
```

Với classic histogram xuất sang Prometheus, cách này giữ các cận cần đo mà không bật cả bộ ranh giới tự động. Có ít bucket giúp giảm chi phí, nhưng percentile nội suy từ một bộ cận rất thưa có thể thiếu chính xác. Nếu chỉ cần biết “bao nhiêu lượt đạt 250 ms”, tính tỷ lệ trực tiếp tại cận đó.

### 4.3. Chỉ xuất percentile do ứng dụng tính

Đây là lựa chọn thay thế, không phải phần cần cộng thêm vào cấu hình histogram:

```yaml
management:
  metrics:
    distribution:
      percentiles:
        "checkout.payment": 0.5,0.95,0.99
```

`0.95` biểu diễn p95; `95` không phải cách viết tương đương. Không đồng thời bật `slo` hoặc `percentiles-histogram` cho cùng metric nếu registry yêu cầu chọn một kiểu xuất.

Mỗi giá trị gắn với một meter và bộ tag riêng. Đổi cửa sổ truy vấn Prometheus không khiến percentile cục bộ được tính lại từ các quan sát gốc trên toàn bộ cửa sổ đó.

### 4.4. Tiền tố và đơn vị

Các khóa phân bố có cơ chế khớp theo tiền tố tên meter; giá trị khớp dài hơn được ưu tiên. Khóa `all` có thể áp dụng diện rộng. Một khóa quá ngắn có thể ảnh hưởng nhiều meter hơn dự kiến. Xem [phụ lục thuộc tính Spring Boot](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

Với timer, ghi rõ `250ms`, `1s` để tránh phụ thuộc đơn vị mặc định của số không có đơn vị. Với `DistributionSummary` đo kích thước payload hoặc giá trị nghiệp vụ, ranh giới là giá trị số theo đơn vị của summary; `250ms` không phải cấu hình chung cho mọi loại meter.

## 5. Miền dự kiến không phải timeout

`minimum-expected-value` và `maximum-expected-value` phục vụ thiết kế cấu trúc phân bố. Chúng không hủy yêu cầu, không ép thời gian thực tế về giá trị tối đa và không thay thế timeout của HTTP client, gateway hoặc cơ sở dữ liệu.

Miền dự kiến kết thúc ở 5 s không khiến một lượt 12 s trở thành 5 s. Với timer classic histogram của Prometheus, lượt đó vẫn đóng góp vào count, sum và bucket `+Inf`. Thiếu các cận hữu hạn đủ xa làm mất độ phân giải của phần đuôi.

Chọn miền theo dữ liệu và câu hỏi vận hành. Nếu có timeout 30 s nhưng bucket hữu hạn chỉ đến 1 s, sẽ khó phân biệt độ trễ 2 s và 20 s. Mở miền rất rộng cho hàng nghìn bộ tag cũng làm tăng chi phí. Không dùng giá trị tối đa dự kiến như bằng chứng rằng không có yêu cầu vượt giá trị đó.

## 6. Timer nghiệp vụ với cấu hình bằng Java

HTTP timer cho biết thời gian xử lý tại ranh giới HTTP. Giai đoạn gọi cổng thanh toán có thể cần timer riêng để xác định phần nào gây chậm.

```java
package com.example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PaymentMetricsConfiguration {

    @Bean
    Timer paymentAuthorizationTimer(MeterRegistry registry) {
        return Timer.builder("checkout.payment.authorization")
                .description("Time spent authorizing a payment")
                .tag("provider", "primary")
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(250),
                        Duration.ofSeconds(1))
                .minimumExpectedValue(Duration.ofMillis(1))
                .maximumExpectedValue(Duration.ofSeconds(5))
                .register(registry);
    }
}
```

Trong phương thức nghiệp vụ đồng bộ đã được inject timer:

```java
Timer.Sample sample = Timer.start();
try {
    paymentGateway.authorize(command);
} finally {
    sample.stop(paymentAuthorizationTimer);
}
```

`finally` ghi cả thời gian lời gọi thất bại. Ví dụ chưa phân tách kết quả bằng tag. Nếu cần, chọn tập giá trị hữu hạn như `success`, `timeout`, `error`; không dùng nội dung exception hoặc mã giao dịch làm tag.

Với xử lý bất đồng bộ, dừng timer khi kết quả thực sự hoàn tất. Dừng ngay khi trả về `CompletableFuture` hoặc publisher sẽ đo thời gian tạo tác vụ thay vì thời gian hoàn thành.

Chọn một nơi làm chủ chính sách phân bố: cấu hình Boot hoặc builder. Nếu cùng meter chịu nhiều cấu hình, cần hiểu thứ tự filter và cách merge. Không giả định đăng ký lại timer cùng tên và bộ tag sẽ thay thế cấu hình đã có. Cách ghi thời gian và thống kê cửa sổ được mô tả tại [Micrometer: Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

## 7. Truy vấn trên Prometheus

Các truy vấn dưới đây giả định:

- Tên metric xuất là `http_server_requests_seconds`.
- Có nhãn `application="orders-service"`, `uri="/orders"` và `method="POST"`.
- Nhãn application đã được thêm bằng common tag hoặc pipeline giám sát.
- Các replica dùng cùng bộ ranh giới.
- Cửa sổ 5 phút có đủ scrape và lưu lượng để diễn giải.

Nhãn URI có thể là mẫu `/orders/{id}`, không phải URL thực tế chứa ID. Dùng đúng giá trị được xuất trong ứng dụng.

### 7.1. p95 chung cho tất cả replica

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      application="orders-service",
      uri="/orders",
      method="POST"
    }[5m])
  )
)
```

Giữ `le` khi tổng hợp classic histogram. Muốn một kết quả cho từng tuyến, dùng `sum by (uri, le)` và điều chỉnh bộ lọc URI.

Thứ tự có ý nghĩa: `rate` xử lý bộ đếm của từng chuỗi, `sum` gom các replica, cuối cùng mới tính quantile. Không lấy trung bình p95 riêng của từng pod. Xem [hướng dẫn histogram và summary của Prometheus](https://prometheus.io/docs/practices/histograms/).

### 7.2. Tỷ lệ hoàn thành trong 250 ms

```promql
sum(
  rate(http_server_requests_seconds_bucket{
    application="orders-service",
    uri="/orders",
    method="POST",
    le="0.25"
  }[5m])
)
/
sum(
  rate(http_server_requests_seconds_count{
    application="orders-service",
    uri="/orders",
    method="POST"
  }[5m])
)
```

Kết quả `0.997` nghĩa là khoảng 99,7% lượt được đo trong cửa sổ đáp ứng ngưỡng. Nhân 100 nếu dashboard hiển thị phần trăm.

Đây là tỷ lệ chỉ xét thời gian theo định nghĩa ban đầu. Nếu SLI yêu cầu “thành công và nhanh”, thêm điều kiện thành công vào tử số và giữ đúng tập yêu cầu đủ điều kiện ở mẫu số. Không lọc lỗi ra khỏi cả mẫu số chỉ để tỷ lệ đẹp hơn.

Với SLO 99%, phần không đạt cho phép là `1 - 0.99 = 0.01`. Có thể quan sát tỷ lệ không đạt ngưỡng trong 5 phút bằng `1 - SLI_5m`. Chia tỷ lệ đó cho `0.01` cho biết mức tiêu hao ngân sách lỗi tương đối; thiết kế cảnh báo còn cần cửa sổ, thời gian duy trì và điều kiện đủ lưu lượng.

Cửa sổ 5 phút là tín hiệu ngắn hạn, chưa kết luận SLO 30 ngày. Để tính tỷ lệ 30 ngày, có thể dùng tỷ số `sum(increase(bucket[30d])) / sum(increase(count[30d]))` với cùng bộ lọc, hoặc recording rule lưu lượng đếm theo một thiết kế phù hợp. Không lấy trung bình không trọng số của các tỷ lệ 5 phút vì mỗi khoảng có lượng yêu cầu khác nhau.

### 7.3. Thời gian trung bình

```promql
sum(rate(http_server_requests_seconds_sum{
  application="orders-service",uri="/orders",method="POST"
}[5m]))
/
sum(rate(http_server_requests_seconds_count{
  application="orders-service",uri="/orders",method="POST"
}[5m]))
```

Trung bình và p95 trả lời hai câu hỏi khác nhau. Đặt chúng cạnh lưu lượng và tỷ lệ đạt ngưỡng để tránh kết luận từ một đường biểu diễn đơn lẻ.

### 7.4. Không có lưu lượng

Mẫu số bằng 0 có thể làm tỷ lệ thành `NaN`. Quantile cũng không có ý nghĩa khi không có quan sát. Không đổi trạng thái “không có dữ liệu” thành 100% đạt SLO một cách tùy tiện.

Cảnh báo có thể kết hợp tỷ lệ với điều kiện số lượt tối thiểu hoặc tốc độ yêu cầu tối thiểu. Giá trị cần dựa vào sản phẩm: 10 yêu cầu/ngày và 10.000 yêu cầu/giây cần cách diễn giải khác nhau.

## 8. Độ chính xác phụ thuộc ranh giới

Nếu p95 rơi vào khoảng 100 ms đến 1 s, backend phải ước lượng vị trí bên trong một khoảng rộng. Bucket hẹp hơn quanh vùng quan tâm giúp giảm sai số theo giá trị, đồng thời tạo thêm series.

Cần tách hai tình huống:

1. **Đo tỷ lệ tại đúng 250 ms:** có bucket cận 250 ms thì tử số được đếm trực tiếp tại cận đó.
2. **Ước lượng p99:** backend suy ra giá trị từ bucket nên vẫn có sai số nội suy.

Đổi truy vấn p95 thành p99 không đòi hỏi khai báo thêm `percentiles: 0.99` nếu đã có histogram phù hợp. Nếu chỉ xuất client-side p95, backend không có phân bố để tự tính p99.

Giữ đúng cận hợp đồng đo lường. Đổi SLO từ 250 ms sang 300 ms cần kiểm tra dữ liệu: hai bucket 250 ms và 500 ms không cho biết chính xác số lượt dưới 300 ms. Có thể ước lượng từ phân bố, nhưng phải gọi đó là ước lượng.

Chi tiết xử lý bucket, cận vô hạn và nội suy được mô tả tại [Prometheus: histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile).

## 9. Phân biệt các cửa sổ thời gian

| Khoảng thời gian | Thuộc về | Ví dụ |
|---|---|---|
| Scrape interval | Tần suất Prometheus lấy dữ liệu | 15 giây/lần |
| Cửa sổ thống kê có expiry | Micrometer trong ứng dụng | `expiry` và `buffer-length` |
| Range selector | Truy vấn PromQL | `rate(...[5m])` |

Các thống kê như max hoặc percentile cục bộ có cơ chế hết hạn. Với các cấu trúc ring buffer, thời gian mẫu hết hạn hoàn toàn liên quan đến tích `expiry × buffer-length`; chi tiết phụ thuộc registry.

Classic histogram Prometheus sử dụng bộ đếm bucket lũy kế từ khi tiến trình bắt đầu, không tự xóa sau mỗi `expiry`. Đặt `expiry: 5m` không thay thế `rate(bucket[5m])` và không khiến dữ liệu xuất chỉ chứa năm phút gần nhất. Xem [cơ chế thống kê cửa sổ của Timer](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

Khởi động lại ứng dụng khiến bộ đếm cục bộ về đầu. Dùng `rate` hoặc `increase` trên từng chuỗi để xử lý reset; so sánh thủ công hai scrape cần tính đến tình huống này.

## 10. Chi phí: số bucket nhân với số bộ tag

Một histogram tạo nhiều chuỗi thời gian:

```text
Số series xấp xỉ =
    số bộ tag × (số bucket được xuất + số series phụ)
```

Series phụ thường có count, sum và tùy registry có thêm max hoặc metadata. Đây là ước lượng, không phải công thức chính xác cho mọi phiên bản.

Ví dụ có 1.200 bộ tag, mỗi bộ xuất 40 bucket và 3 series phụ: riêng metric đó khoảng `1.200 × 43 = 51.600` series. Thêm tag customer ID với hàng nghìn giá trị có thể làm chi phí tăng mạnh.

Các lựa chọn thực tế:

- Chỉ bật histogram cho timer liên quan tới quyết định vận hành.
- Giữ tag hữu hạn như HTTP method, tuyến chuẩn hóa, nhóm trạng thái.
- Tránh URL thô, request ID, session ID và user ID trong tag.
- Dùng SLO-only khi chỉ cần một vài ngưỡng.
- Thu hẹp miền sau khi hiểu phần đuôi, đồng thời theo dõi lượt vượt miền.
- Đo số series thực tế trên endpoint và backend sau triển khai.

Bộ nhớ ứng dụng còn phụ thuộc histogram nội bộ, độ chính xác percentile và registry. Không suy ra chi phí chỉ từ số đường trên dashboard. Với dữ liệu không phải thời gian, miền giá trị và scale cũng ảnh hưởng số bucket; xem [Micrometer: Distribution Summaries](https://docs.micrometer.io/micrometer/reference/concepts/distribution-summaries.html).

## 11. Thực hành kiểm tra theo dòng dữ liệu

1. **Xác nhận meter được ghi.** Tạo lưu lượng đúng tuyến. Nếu expose endpoint metrics trong môi trường được bảo vệ, tra tên gốc qua `/actuator/metrics` và `/actuator/metrics/http.server.requests`.
2. **Xem dữ liệu registry.** Đọc `/actuator/prometheus`, tìm `http_server_requests_seconds_bucket` và cận `le="0.25"`.
3. **Kiểm tra đơn vị.** `250ms` trong YAML tương ứng 0,25 giây trong ví dụ Prometheus, không phải `le="250"`.
4. **Kiểm tra scrape.** Target phải hoạt động và backend phải nhận đúng các chuỗi đã thấy.
5. **Thêm bộ lọc dần dần.** Khi truy vấn thô có dữ liệu mới thêm application, URI và method để phát hiện nhãn không khớp.
6. **Dùng tập quan sát kiểm soát được.** Với timer thực hành riêng, ghi sáu thời lượng ở mục 2 và đối chiếu từng bucket. Timer HTTP thực tế còn gồm phần xử lý khác nên không bằng đúng thời gian sleep đã chèn.
7. **Kiểm tra đồng nhất replica.** Khi đổi bucket, không dùng giai đoạn pha trộn cấu hình để kết luận độ chính xác của phân bố chung.

Ví dụ xem dữ liệu cục bộ bằng PowerShell:

```powershell
$response = Invoke-WebRequest -Uri 'http://localhost:8080/actuator/prometheus'
$response.Content -split "\r?\n" |
    Select-String 'http_server_requests_seconds_(bucket|count|sum)'
```

Nếu endpoint có xác thực, dùng cơ chế truy cập được hệ thống cấp. Expose Prometheus không yêu cầu mở endpoint nhạy cảm như env hoặc configprops.

`/actuator/metrics` phục vụ chẩn đoán meter; `/actuator/prometheus` cho biết dữ liệu scrape của registry Prometheus. Không dùng việc thiếu bucket trong JSON của metrics endpoint làm bằng chứng duy nhất rằng histogram chưa hoạt động.

## 12. Lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra | Hướng xử lý |
|---|---|---|
| Có count/sum nhưng không có bucket | Tên meter, cấu hình phân bố, registry | Bật phân bố cho đúng tên gốc rồi kiểm tra endpoint |
| Không có cận 250 ms | Chỉ bật bucket tự động | Thêm cận SLO cụ thể |
| p95 chung khác trung bình p95 các pod | Cách tổng hợp đang đo đại lượng khác | Cộng bucket rồi tính quantile |
| Truy vấn trống | Sai nhãn, URI hoặc tên xuất | Xem series thô trước khi lọc |
| p99 gần cận hữu hạn cao nhất | Miền chưa phủ đủ phần đuôi | Mở miền phù hợp và điều tra các lượt chậm |
| Tỷ lệ thành NaN | Không có lưu lượng | Hiển thị trạng thái không có dữ liệu |
| Series tăng mạnh | Histogram diện rộng, tag nhiều giá trị | Thu hẹp meter, bucket và bộ tag |
| Đổi YAML nhưng meter không đổi ngay | Meter đã đăng ký, cơ chế tải cấu hình | Áp dụng qua vòng triển khai và xác minh lại |
| Bucket tổng hợp không nhất quán | Replica có ranh giới khác nhau | Đồng bộ cấu hình |
| Health vẫn UP khi SLO giảm | Health và SLI có mục đích khác nhau | Cảnh báo bằng metrics; thiết kế readiness riêng |

## 13. Bài thực hành

Tạo timer `demo.delivery.duration` trong môi trường thực hành với cận 100 ms, 250 ms, 500 ms và 1 s.

1. Ghi các quan sát 40, 80, 120, 200, 300 và 900 ms.
2. Tìm count và số đếm tại từng bucket.
3. Tính tay tỷ lệ đạt 250 ms trước khi viết truy vấn.
4. Bật thêm percentile histogram và xem số series thay đổi.
5. Ghi thêm một lượt 8 s khi miền dự kiến kết thúc ở 5 s; kiểm tra count, sum, `+Inf` và khả năng phân giải phần đuôi.
6. Chạy hai instance dùng cùng ranh giới, phân phối lưu lượng khác nhau rồi so sánh cách cộng histogram với trung bình p95 từng instance.

Giải thích được những câu hỏi sau:

- Vì sao tổng mọi bucket lớn hơn tổng số lượt?
- Vì sao cần cả ranh giới 250 ms, tỷ lệ đích 99% và cửa sổ 30 ngày để định nghĩa SLO?
- Vì sao đổi p95 thành p99 trong truy vấn histogram có thể không cần sửa ứng dụng?
- Vì sao `maximum-expected-value: 5s` không phải timeout?
- Vì sao không có lưu lượng khác với đạt 100% SLO?

Một cấu hình có ý nghĩa phải nối được yêu cầu sản phẩm, dữ liệu phân bố, truy vấn và chi phí. Với Spring Boot Actuator, hãy chọn đúng timer, thêm đúng ranh giới SLO, dùng histogram khi cần tổng hợp percentile và xác minh dữ liệu xuất trước khi xây dashboard hoặc cảnh báo.
