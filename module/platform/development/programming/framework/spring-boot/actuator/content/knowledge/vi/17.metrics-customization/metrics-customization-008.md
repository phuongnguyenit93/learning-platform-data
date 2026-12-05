# Giới hạn miền giá trị để kiểm soát số bucket và chi phí lưu trữ

Khi xuất metrics của Spring Boot Actuator qua Micrometer sang Prometheus, một histogram có thể tạo ra nhiều chuỗi thời gian hơn dự kiến. Chi phí tăng theo số ranh giới bucket, số tổ hợp nhãn thực tế và số instance của ứng dụng. Nếu miền giá trị được thiết kế quá rộng, hệ thống phải duy trì và thu thập nhiều bucket ít mang lại thông tin hữu ích.

Bài học này hướng dẫn xác định miền giá trị kỳ vọng, cấu hình histogram cho `Timer` và `DistributionSummary`, ước lượng chi phí, rồi kiểm chứng bằng dữ liệu được xuất. Trọng tâm là giữ đủ độ chi tiết để phát hiện sự cố và đánh giá SLO trong khi kiểm soát tài nguyên quan sát hệ thống.

## 1. Hiểu đúng miền giá trị kỳ vọng

Một metric thời gian xử lý có thể nhận giá trị từ vài mili giây đến hàng chục giây. Tuy nhiên, khoảng cần quan sát chi tiết trong điều kiện vận hành thông thường có thể chỉ là từ `5 ms` đến `5 s`.

Micrometer cung cấp hai khái niệm:

- `minimumExpectedValue`: cận dưới kỳ vọng dùng khi cấu hình phân phối.
- `maximumExpectedValue`: cận trên kỳ vọng dùng khi cấu hình phân phối.

Với histogram percentile được tạo tự động, các cận này giới hạn miền của tập ranh giới bucket sinh sẵn. Thu hẹp miền có thể giảm số bucket hữu hạn được xuất và giảm tài nguyên dành cho việc theo dõi phân phối. Số bucket cụ thể phụ thuộc loại meter, registry, phiên bản Micrometer và các ranh giới được bổ sung.

**Miền kỳ vọng không phải quy tắc kiểm tra đầu vào.** Đặt cận trên `5 s` không có nghĩa một lần xử lý `8 s` bị đổi thành `5 s`, bị loại bỏ hoặc khiến request bị hủy. Giá trị đó vẫn được ghi vào count và tổng thời gian của timer. Với classic histogram của Prometheus, bucket `+Inf` vẫn bao phủ các quan sát ngoài cận trên hữu hạn.

Muốn từ chối payload quá lớn hoặc dừng một request quá lâu, cần cơ chế kiểm tra nghiệp vụ, giới hạn request hoặc timeout riêng. Cấu hình histogram chỉ quyết định cách đo và biểu diễn dữ liệu.

| Khái niệm | Điều nó kiểm soát | Điều không thể suy ra |
|---|---|---|
| Miền giá trị kỳ vọng | Miền bucket sinh sẵn và cấu hình phân phối | Mọi quan sát đều nằm trong miền |
| Bucket SLO | Các ranh giới phục vụ câu hỏi nghiệp vụ cụ thể | Đã có đủ độ chi tiết để ước lượng mọi percentile |
| Timeout | Thời gian chờ hoặc thực thi theo cơ chế tương ứng | Histogram tự có bucket tại timeout |
| Giới hạn đầu vào | Giá trị được chấp nhận theo nghiệp vụ | Số series của một metric đã được kiểm soát |
| Nhãn của meter | Cách chia dữ liệu thành các tập đo | Miền giá trị hẹp sẽ làm giảm số giá trị nhãn |

## 2. Vì sao bucket tạo ra chi phí đáng kể?

Với classic histogram, Prometheus thường nhận các series dạng:

```text
checkout_processing_seconds_bucket{operation="place_order",le="0.05"} 320
checkout_processing_seconds_bucket{operation="place_order",le="0.2"} 470
checkout_processing_seconds_bucket{operation="place_order",le="1.0"} 496
checkout_processing_seconds_bucket{operation="place_order",le="5.0"} 499
checkout_processing_seconds_bucket{operation="place_order",le="+Inf"} 500
checkout_processing_seconds_count{operation="place_order"} 500
checkout_processing_seconds_sum{operation="place_order"} 66.8
```

Đây là ví dụ minh họa một tập bucket, không phải cam kết về toàn bộ output của cấu hình ở phần sau.

Các bucket là **tích lũy**: giá trị tại `le="0.2"` đếm mọi quan sát nhỏ hơn hoặc bằng `0.2 s`, bao gồm cả các quan sát đã có trong bucket `0.05 s`. Một lần xử lý không chỉ được cộng vào đúng một series bucket độc lập.

Gọi:

- `B` là số series bucket cho mỗi tổ hợp nhãn, **đã tính `+Inf`**.
- `L` là số tổ hợp nhãn thực sự xuất hiện trên mỗi instance.
- `R` là số instance được thu thập.

Có thể ước lượng phần histogram chính như sau:

```text
Số series ≈ (B + 2) × L × R
                    └─ _count và _sum
```

Công thức chưa bao gồm các series phụ như `_max` hoặc các thành phần khác do registry/exporter cung cấp. Nếu `L` đã tính toàn bộ nhãn của tất cả target, không nhân `R` thêm lần nữa.

Ví dụ hệ thống có `200` tổ hợp nhãn trên mỗi instance và `10` instance:

| Phương án minh họa | Bucket mỗi tổ hợp | Series ước lượng |
|---|---:|---:|
| Miền rộng | 80 | `(80 + 2) × 200 × 10 = 164.000` |
| Miền hẹp | 24 | `(24 + 2) × 200 × 10 = 52.000` |

Hai con số bucket trong bảng chỉ dùng để tính chi phí; cần đếm output thật để biết cấu hình của ứng dụng tạo bao nhiêu bucket.

Nếu scrape mỗi `15 s`, mỗi series có khoảng `5.760` mẫu/ngày khi target hoạt động liên tục. Chênh lệch `112.000` series tương ứng khoảng `645 triệu` mẫu/ngày. Không thể chuyển trực tiếp số mẫu này thành số byte cố định: nén, churn của nhãn, WAL, index, retention, remote write và cách backend lưu dữ liệu đều ảnh hưởng đến chi phí thực tế.

Thu hẹp miền có thể giảm:

- Bộ nhớ theo dõi histogram trong ứng dụng.
- Kích thước phản hồi của endpoint Prometheus và thời gian scrape.
- Số series, mẫu và dữ liệu remote write.
- Khối lượng dữ liệu cần đọc khi tính toán phân phối.

Mức giảm không nhất thiết tỷ lệ tuyến tính giữa các thành phần. Nếu nhãn vẫn có cardinality cao, tối ưu miền giá trị chỉ giải quyết một phần vấn đề.

## 3. Chọn miền từ câu hỏi vận hành

Giả sử dịch vụ đặt hàng cần trả lời:

1. Bao nhiêu phần trăm request hoàn thành trong `200 ms`?
2. p95 và p99 có tăng trong khoảng từ vài chục mili giây đến vài giây không?
3. Có request vượt timeout dự kiến `5 s` không?

Một miền ban đầu có thể là `5 ms` đến `5 s`, kèm bucket SLO tại `50 ms`, `200 ms`, `1 s` và `5 s`.

Để chọn cận có cơ sở:

1. Xác định đơn vị và đại lượng đang đo. Thời gian chạy mã nội bộ, thời gian HTTP có chờ downstream và thời gian hoàn thành một job là các phân phối khác nhau.
2. Thu thập dữ liệu đại diện cho giờ cao điểm, tải thấp, khởi động, cache miss và sự cố đã biết.
3. Đặt ranh giới rõ ràng cho các ngưỡng SLO, timeout hoặc mức cần cảnh báo.
4. Chọn miền đủ rộng để phân tích phần đuôi quan trọng. Đừng lấy riêng p99 của một khoảng thời gian bình thường làm cận trên cứng nhắc.
5. Ước lượng số bucket và số series, sau đó kiểm tra lại bằng output thực tế.

Nếu thao tác thường mất từ `20 ms` đến `800 ms`, cận trên hàng giờ thường không có ích cho cùng histogram. Ngược lại, một job chạy nền có thể kéo dài vài phút nên không nên dùng chung miền với HTTP request.

Cận dưới cũng cần hợp lý. Chọn `1 ns` cho một thao tác mạng chỉ đo ở mức mili giây có thể dành tài nguyên cho vùng không phục vụ quyết định nào. Chọn cận dưới quá cao lại làm mất độ phân giải ở các thao tác nhanh.

## 4. Cấu hình timer bằng Spring Boot

Ví dụ sau sử dụng Spring Boot Actuator và registry Prometheus của Micrometer. Dự án cần các dependency tương ứng, chẳng hạn với Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-actuator'
runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
```

Để Spring Boot quản lý phiên bản dependency theo bộ dependency của dự án. Ví dụ tập trung vào classic histogram; nếu hệ thống đang dùng native histogram, cần đánh giá định dạng và chi phí theo cấu hình native thực tế.

Đặt chính sách phân phối trong `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  metrics:
    distribution:
      percentiles-histogram:
        checkout.processing: true
      minimum-expected-value:
        checkout.processing: 5ms
      maximum-expected-value:
        checkout.processing: 5s
      slo:
        checkout.processing: 50ms,200ms,1s,5s
```

Các key `checkout.processing` sử dụng **tên meter trong Micrometer**, không phải tên đã chuyển đổi khi xuất sang Prometheus. Ví dụ meter `http.server.requests` thường được xuất với tên bắt đầu bằng `http_server_requests_seconds`, nhưng cấu hình phân phối vẫn dùng `http.server.requests`.

Tạo và tái sử dụng timer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Timer processingTimer;

    public CheckoutMetrics(MeterRegistry registry) {
        this.processingTimer = Timer.builder("checkout.processing")
                .description("Time spent processing an order")
                .tag("operation", "place_order")
                .register(registry);
    }

    public void observe(Runnable action) {
        processingTimer.record(action);
    }
}
```

Phương thức `observe` đo thời gian thực thi `action`. Việc gắn `operation="place_order"` tạo một giá trị nhãn hữu hạn; không đưa mã đơn hàng, địa chỉ email hay nội dung URL động vào nhãn.

Cấu hình exposure làm endpoint có thể được công bố qua web; quyền truy cập vẫn phụ thuộc cấu hình bảo mật và mạng. Trong môi trường vận hành, chỉ cho phép hệ thống thu thập metrics truy cập endpoint quản trị cần thiết, đồng thời giữ cấu hình bảo vệ endpoint của ứng dụng.

Thay đổi chính sách nên được áp dụng khi khởi tạo meter. Cập nhật file cấu hình không bảo đảm một meter đã đăng ký tự được dựng lại; triển khai hoặc khởi động lại instance theo quy trình cấu hình của hệ thống.

## 5. Cấu hình trực tiếp trên builder khi cần

Nếu chỉ một timer có chính sách riêng, có thể mô tả chính sách ngay khi đăng ký:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

public class CheckoutTimerFactory {
    public static Timer create(MeterRegistry registry) {
        return Timer.builder("checkout.processing")
                .description("Time spent processing an order")
                .tag("operation", "place_order")
                .minimumExpectedValue(Duration.ofMillis(5))
                .maximumExpectedValue(Duration.ofSeconds(5))
                .serviceLevelObjectives(
                        Duration.ofMillis(50),
                        Duration.ofMillis(200),
                        Duration.ofSeconds(1),
                        Duration.ofSeconds(5))
                .publishPercentileHistogram()
                .register(registry);
    }
}
```

Đây là phương án thay thế cho việc đặt cùng chính sách trong YAML. Nên chọn một nơi quản lý chính sách để dễ kiểm tra cấu hình hiệu lực. Tránh đăng ký nhiều lần cùng tên và cùng bộ nhãn rồi kỳ vọng mỗi lần đăng ký tạo ra một timer có miền khác nhau: registry nhận diện meter bằng tên và tags, và có thể trả về meter đã tồn tại.

Trong ví dụ trên:

- `publishPercentileHistogram()` yêu cầu tạo histogram phục vụ tính percentile ở backend phù hợp.
- `minimumExpectedValue` và `maximumExpectedValue` giới hạn miền của các bucket sinh sẵn.
- `serviceLevelObjectives` bổ sung các ranh giới cần đo chính xác theo yêu cầu SLO.

Các bucket SLO là lựa chọn riêng với tập bucket sinh sẵn. Không coi cận trên kỳ vọng là công cụ tự loại mọi bucket SLO nằm ngoài miền. Đặt SLO trong miền dự kiến và kiểm tra output để tránh vô tình mở rộng lại tập bucket.

Nếu tổ chức muốn áp dụng một chính sách cho nhiều meter, có thể quản lý bằng cấu hình theo tiền tố hoặc `MeterFilter` có điều kiện. Cần giới hạn điều kiện theo đúng nhóm meter để không áp miền vài giây của HTTP cho một timer xử lý batch kéo dài hàng phút.

## 6. Khi chỉ cần SLO, có thể giảm thêm bucket

Nếu dashboard chỉ cần tỷ lệ hoàn thành trong `200 ms` và số thao tác vượt `5 s`, một histogram có nhiều ranh giới tự động có thể không cần thiết.

Một lựa chọn là chỉ cấu hình các bucket SLO cần dùng:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        checkout.processing: false
      slo:
        checkout.processing: 200ms,5s
```

Với registry Prometheus hỗ trợ cách xuất này, các ranh giới SLO vẫn có thể tạo histogram bucket dù không bật tập bucket percentile sinh sẵn. Hãy xác nhận bằng endpoint vì hành vi xuất phụ thuộc registry và cấu hình của dự án.

Đổi lại, hai bucket hữu hạn không cung cấp đủ độ phân giải để phân tích linh hoạt p95 hoặc p99. `histogram_quantile` có thể vẫn trả kết quả từ histogram thưa, nhưng độ chính xác và ý nghĩa vận hành có thể kém. Lựa chọn cần xuất phát từ câu hỏi cần trả lời:

| Nhu cầu | Phương án phù hợp |
|---|---|
| Chỉ cần tỷ lệ dưới vài ngưỡng cố định | Bucket SLO được chọn rõ ràng |
| Cần percentile tổng hợp giữa các instance | Histogram có miền và độ phân giải phù hợp |
| Cần kiểm tra mọi lần chậm cụ thể | Kết hợp metrics với tracing hoặc log có kiểm soát |
| Cần giảm chi phí vì nhãn động tăng mạnh | Sửa cách gắn nhãn trước, rồi tối ưu bucket |

Không thay histogram bằng percentile tính ở từng instance nếu dashboard cần percentile chung của cả cụm. Trung bình các giá trị p99 của từng instance không tạo ra p99 của toàn bộ request.

## 7. Áp dụng cho DistributionSummary

`Timer` đo thời gian; `DistributionSummary` phù hợp với các đại lượng như kích thước payload hoặc số phần tử trong một lô. Hai loại meter có ý nghĩa đơn vị khác nhau.

Ví dụ theo dõi kích thước payload từ `1 KiB` đến `10 MiB`:

```java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;

public class PayloadMetrics {
    private final DistributionSummary payloadSize;

    public PayloadMetrics(MeterRegistry registry) {
        this.payloadSize = DistributionSummary.builder("upload.payload.size")
                .description("Size of uploaded payloads")
                .baseUnit("bytes")
                .minimumExpectedValue(1_024)
                .maximumExpectedValue(10 * 1_024 * 1_024)
                .serviceLevelObjectives(
                        64 * 1_024,
                        1_024 * 1_024,
                        10 * 1_024 * 1_024)
                .publishPercentileHistogram()
                .register(registry);
    }

    public void recordPayload(long byteCount) {
        payloadSize.record(byteCount);
    }
}
```

Các cận của summary là giá trị số trong đơn vị được ghi. `baseUnit("bytes")` mô tả đơn vị; nó không tự chuyển số kilobyte truyền vào thành byte. Ứng dụng phải ghi `byteCount` nhất quán.

Một payload `12 MiB` vẫn là quan sát `12 MiB`; cấu hình `10 MiB` không giới hạn kích thước upload. Nếu cần kiểm soát payload ở lớp HTTP hoặc nghiệp vụ, cấu hình giới hạn tương ứng riêng.

Với số đo có miền rất nhỏ như tỷ lệ từ `0` đến `1`, cần cân nhắc cách scale và bucket tường minh phù hợp. Không sao chép các giá trị thời gian `5ms` và `5s` sang một summary đo byte hoặc tỷ lệ.

## 8. Đọc đúng dữ liệu ngoài miền

Giả sử hệ thống ghi `1.000` lần xử lý, trong đó `995` lần không quá `5 s` và `5` lần mất `8 s`.

Khi có bucket hữu hạn `5 s`, phần output tương ứng có thể là:

```text
checkout_processing_seconds_bucket{operation="place_order",le="5.0"} 995
checkout_processing_seconds_bucket{operation="place_order",le="+Inf"} 1000
checkout_processing_seconds_count{operation="place_order"} 1000
```

Năm quan sát chậm vẫn hiện diện trong count, sum và `+Inf`. Tuy nhiên, histogram không có các bucket hữu hạn lớn hơn `5 s` sẽ không cho biết năm quan sát đó tập trung ở `6 s`, `8 s` hay `30 s`.

Đây là giới hạn độ phân giải. Khi quantile cần tính rơi vào bucket `+Inf`, `histogram_quantile` của classic histogram có thể trả ranh giới hữu hạn cao nhất theo quy tắc xử lý của nó. Vì vậy một biểu đồ p99 nằm sát cận trên không chứng minh mọi request đều không vượt cận đó.

Để theo dõi phần vượt ngưỡng, sử dụng cả tỷ lệ dựa trên bucket cụ thể. Ví dụ, với bucket `200 ms` được xuất dưới nhãn `le="0.2"`:

```promql
sum(rate(checkout_processing_seconds_bucket{le="0.2"}[5m]))
/
sum(rate(checkout_processing_seconds_count[5m]))
```

Truy vấn cho tỷ lệ quan sát không quá `200 ms` trong cửa sổ gần đây. Khi không có lưu lượng, mẫu số bằng `0` và cần được dashboard hoặc alert xử lý theo chính sách riêng.

Nếu bucket `5 s` được xuất dưới nhãn `le="5.0"`, tỷ lệ vượt ngưỡng có thể tính như sau:

```promql
1 - (
  sum(rate(checkout_processing_seconds_bucket{le="5.0"}[5m]))
  /
  sum(rate(checkout_processing_seconds_count[5m]))
)
```

Kiểm tra chuỗi `le` thực tế trên endpoint hoặc trong Prometheus trước khi dùng selector; cách biểu diễn số có thể khác giữa các định dạng xuất. Đồng thời thêm bộ lọc `job`, `service` hoặc các nhãn môi trường phù hợp để không gộp nhầm những ứng dụng khác nhau có cùng tên metric.

Truy vấn p95 tổng hợp các instance, khi đã có đủ bucket, có dạng:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(checkout_processing_seconds_bucket[5m])
  )
)
```

Giữ nhãn `le` khi cộng các bucket. Nếu cần kết quả riêng cho từng operation, dùng `sum by (le, operation)` và lọc đúng phạm vi dịch vụ.

## 9. Kiểm chứng miền và số bucket sau khi triển khai

Một quy trình kiểm chứng hiệu quả gồm các bước sau.

### 9.1. Đo trước khi thay đổi

Ghi nhận số bucket thực tế, số series, kích thước scrape và các truy vấn đang sử dụng. Đặc biệt tìm selector `le` hoặc recording rule đang phụ thuộc vào các ranh giới có thể biến mất.

### 9.2. Áp dụng cấu hình và sinh lưu lượng đại diện

Triển khai cấu hình, tạo một ít lưu lượng cho meter được đăng ký, rồi đọc endpoint Prometheus qua đường truy cập quản trị được phép. Meter hoặc tổ hợp nhãn chưa từng được tạo có thể chưa xuất hiện trong output.

Với thử nghiệm local dùng cấu hình bảo mật phù hợp:

```text
GET http://localhost:8080/actuator/prometheus
```

Tìm các dòng bắt đầu bằng `checkout_processing_seconds_bucket`. Đếm ranh giới `le` cho **một tổ hợp nhãn và một instance** trước khi suy rộng ra toàn hệ thống. Đếm tất cả dòng bucket trên nhiều tags rồi coi đó là số bucket của một histogram sẽ cho kết quả sai.

### 9.3. Thử các điểm ở biên và ngoài miền

Trong môi trường thử nghiệm, ghi các thời lượng như `2 ms`, `50 ms`, `200 ms`, `1 s`, `5 s` và `8 s`. Có thể ghi trực tiếp các giá trị `Duration` vào một timer thử nghiệm; không cần bắt một HTTP request thật ngủ nhiều giây chỉ để kiểm tra bucket.

Xác nhận:

- Count tăng theo toàn bộ quan sát hợp lệ đã ghi, kể cả giá trị ngoài miền kỳ vọng.
- Tổng thời gian phản ánh các giá trị gốc.
- Bucket tích lũy tăng tại các ranh giới đúng.
- Bucket `+Inf` bao phủ cả quan sát vượt cận trên hữu hạn.
- Bucket SLO quan trọng vẫn xuất hiện.

### 9.4. Đối chiếu số series trong Prometheus

Ví dụ đếm series bucket đang có trong phạm vi một job:

```promql
count(checkout_processing_seconds_bucket{job="checkout-service"})
```

Ví dụ xem số bucket theo tổ hợp `instance` và `operation`:

```promql
count by (instance, operation) (
  checkout_processing_seconds_bucket{job="checkout-service"}
)
```

Nếu meter còn các nhãn thay đổi khác, phải bổ sung chúng vào nhóm hoặc chọn một bộ nhãn cố định. Nếu không, kết quả sẽ gộp nhiều tổ hợp và không còn là số bucket của một histogram.

### 9.5. Theo dõi chi phí và độ hữu ích

So sánh số series, scrape payload, thời gian scrape, bộ nhớ ứng dụng và chi phí backend trước/sau. Đồng thời xem việc thu hẹp miền có khiến nhiều quantile dồn về cận trên hoặc làm mất bucket mà alert cần dùng hay không.

Không kỳ vọng dung lượng lịch sử trên đĩa giảm ngay. Các series cũ và dữ liệu đã ghi còn chịu ảnh hưởng của retention và cơ chế lưu trữ; việc bỏ bucket chủ yếu giảm lượng dữ liệu mới phát sinh.

## 10. Lưu ý khi thay đổi miền trong một cụm nhiều instance

Trong rolling deployment, một số instance có thể vẫn xuất tập bucket cũ trong khi các instance mới xuất tập bucket khác. Khi cộng bucket của các instance này, một ranh giới chỉ có trên một phần instance có thể bị hiểu nhầm là đã đại diện cho toàn bộ lưu lượng.

Ví dụ bucket `200 ms` có trên mọi phiên bản, còn `300 ms` chỉ có trên phiên bản cũ. Tổng bucket `300 ms` khi ấy thiếu request từ instance mới, trong khi tổng bucket lớn hơn có thể chứa đủ request của cả hai phiên bản. Phân phối gộp không còn nhất quán và kết quả percentile có thể sai lệch.

Để giảm ảnh hưởng:

- Giữ các bucket SLO quan trọng nhất quán giữa các instance.
- Triển khai cấu hình đồng bộ trong phạm vi có thể kiểm soát.
- Khi điều tra giai đoạn chuyển đổi, nhóm hoặc lọc theo nhãn phiên bản triển khai nếu hệ thống đã có nhãn này.
- Chờ các instance và cửa sổ `rate` ổn định rồi mới kết luận về thay đổi percentile của cả cụm.

Không thêm phiên bản build chi tiết vào mọi meter chỉ để giải quyết một lần chuyển đổi nếu điều đó gây thêm cardinality không cần thiết. Ưu tiên nhãn target hoặc metadata triển khai đã được quản lý.

## 11. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Thu hẹp miền nhưng số bucket gần như không giảm | Còn nhiều bucket SLO, cấu hình không khớp meter hoặc meter chưa được tạo lại | Kiểm tra tên Micrometer, cấu hình hiệu lực và output sau khởi động |
| Cấu hình bằng tên `checkout_processing_seconds` không có tác dụng | Dùng tên export thay vì tên meter | Dùng `checkout.processing` trong cấu hình Micrometer |
| Count vẫn tăng với request vượt `5 s` | Hiểu miền kỳ vọng là bộ lọc quan sát | Giữ số đo; cấu hình timeout riêng nếu cần |
| p99 thường nằm sát cận trên | Miền quá hẹp hoặc đuôi phân phối vượt bucket hữu hạn cuối | Xem tỷ lệ vượt ngưỡng và mở rộng miền có chủ đích |
| Số series vẫn quá lớn sau khi giảm bucket | Nhãn như user ID hoặc đường dẫn động tạo quá nhiều tổ hợp | Chuẩn hóa route, loại nhãn động và giữ tập giá trị hữu hạn |
| Truy vấn SLO không có dữ liệu | Bucket cần dùng không còn tồn tại hoặc `le` không khớp | Khai báo SLO rõ ràng, kiểm tra output và selector |
| Chi phí lưu trữ chưa giảm ngay | Dữ liệu cũ vẫn nằm trong thời gian lưu giữ | So sánh tốc độ phát sinh dữ liệu mới và theo dõi qua thời gian |
| Percentile thay đổi mạnh khi rolling deploy | Các instance xuất tập bucket khác nhau | Kiểm tra tính đồng nhất của bucket và phạm vi truy vấn |

## 12. Bài thực hành

Áp dụng cho timer `checkout.processing` trong một môi trường thử nghiệm:

1. Bật histogram với một miền tương đối rộng, chẳng hạn `1 ms` đến `60 s`, và ghi lại các ranh giới thực tế.
2. Sinh cùng một tập thời lượng đại diện, bao gồm giá trị nhỏ hơn `5 ms` và lớn hơn `5 s`.
3. Đổi miền sang `5 ms` đến `5 s`, giữ bucket SLO `200 ms` và `5 s`, sau đó khởi tạo lại ứng dụng.
4. Ghi lại tập thời lượng giống bước trước vào một lần chạy sạch. So sánh count, sum và các bucket có cùng ranh giới.
5. Đếm số series theo một tổ hợp nhãn, rồi tính tác động với `20` tổ hợp nhãn và `8` instance của hệ thống giả định.
6. Tính tỷ lệ không quá `200 ms`, tỷ lệ vượt `5 s` và p95. Giải thích vì sao một giá trị percentile có thể mất độ phân giải dù count vẫn chính xác.
7. Thử phương án chỉ giữ bucket SLO và đánh giá liệu nó còn trả lời đủ câu hỏi của dashboard hay không.

Kết quả cần ghi rõ cận, đơn vị, số bucket quan sát được, các tags đã sử dụng và câu hỏi vận hành mà từng bucket phục vụ. Không lấy một số bucket cố định trong tài liệu làm tiêu chí đúng cho mọi phiên bản registry.

## 13. Tiêu chí hoàn thành

Một cấu hình miền giá trị hợp lý đáp ứng đồng thời các điều kiện:

- Cận dưới và cận trên phù hợp với đại lượng, đơn vị và hành vi thực tế của dịch vụ.
- Các ngưỡng SLO cần truy vấn có bucket rõ ràng.
- Quan sát ngoài miền vẫn được nhận biết qua count, sum, `+Inf` và tỷ lệ vượt ngưỡng phù hợp.
- Số bucket và số series được đo từ output thực tế, có tính đến tags và instance.
- Dashboard, alert và truy vấn percentile còn đủ độ phân giải cho các quyết định vận hành.
- Endpoint metrics được công bố và bảo vệ theo phạm vi truy cập quản trị của ứng dụng.

Mục tiêu là dành độ chi tiết cho vùng dữ liệu giúp phát hiện và chẩn đoán sự cố. Miền hẹp chỉ có giá trị khi vẫn giữ được thông tin cần thiết để vận hành dịch vụ an toàn và hiểu đúng hành vi của nó.