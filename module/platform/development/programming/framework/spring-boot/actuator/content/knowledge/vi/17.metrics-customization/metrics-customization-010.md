# Phân biệt cấu hình quan sát chung với cấu hình riêng của một meter

Một ứng dụng Spring Boot thường phát sinh metrics từ nhiều nguồn: HTTP, JVM, connection pool, client gọi downstream và mã nghiệp vụ. Các phép đo này cùng đi qua Micrometer nhưng không nhất thiết cần cùng chính sách phân phối, cùng nhãn nghiệp vụ hay cùng mức độ chi tiết.

Khi tùy biến Spring Boot Actuator, cần phân biệt ba câu hỏi: ứng dụng được quan sát theo quy ước chung nào, từng nhóm meter cần được đo ra sao, và dữ liệu được công bố cho hệ thống giám sát bằng cách nào. Chọn đúng phạm vi giúp cấu hình dễ hiểu, tránh tăng cardinality và tránh làm thay đổi những phép đo không liên quan.

## 1. Bắt đầu từ hai mức cấu hình

**Cấu hình chung** mô tả những điều có ý nghĩa trên phần lớn dữ liệu quan sát của ứng dụng. Ví dụ: tên ứng dụng, môi trường triển khai, region, chính sách đăng ký meter hoặc nơi xuất dữ liệu.

**Cấu hình riêng của meter** mô tả nhu cầu của một phép đo hoặc một nhóm phép đo có cùng ý nghĩa. Ví dụ: histogram của thời gian xử lý checkout, bucket SLO tại `200 ms`, nhãn loại hàng đợi hoặc đơn vị byte cho kích thước payload.

Có thể hình dung:

```mermaid
flowchart TD
    A[HTTP, JVM và mã nghiệp vụ] --> B[Quy ước instrumentation]
    B --> C[Đăng ký meter vào MeterRegistry]
    D[Chính sách chung: tags, filter] --> C
    E[Chính sách riêng: tên meter, SLO, histogram] --> C
    C --> F[Registry và định dạng xuất]
    F --> G[Actuator Prometheus endpoint]
    G --> H[Backend giám sát và truy vấn]
```

Sơ đồ mô tả luồng metrics. Nếu ứng dụng còn dùng Observation và tracing, một hoạt động có thể đồng thời sinh metric và span qua các handler tương ứng; hai loại tín hiệu không có toàn bộ cấu hình giống nhau.

| Nội dung | Phạm vi phù hợp | Ví dụ |
|---|---|---|
| Danh tính ứng dụng và môi trường | Chung | `application=checkout-service`, `environment=production` |
| Vị trí triển khai | Chung nếu thật sự ổn định và hữu ích | `region=ap-southeast-1` |
| Bucket thời gian xử lý checkout | Meter hoặc nhóm meter | `50 ms`, `200 ms`, `1 s` |
| Ngưỡng kích thước payload | Meter đo dung lượng | `64 KiB`, `1 MiB` |
| Loại hàng đợi | Riêng meter có nghĩa nghiệp vụ đó | `queue=priority` |
| Endpoint công bố metrics | Lớp quản trị và xuất dữ liệu | `/actuator/prometheus` |
| Quyền truy cập endpoint | Lớp bảo mật | Chỉ hệ thống giám sát được đọc |

Một cấu hình chung không đồng nghĩa với việc mọi tùy chọn trong đó phải áp cho mọi meter. Ngược lại, một bean đăng ký toàn cục vẫn có thể chứa điều kiện chỉ tác động tới một nhóm meter.

## 2. Phân biệt các lớp thường bị gộp chung

### 2.1. Instrumentation và Observation

Instrumentation xác định hoạt động nào được đo, lúc nào bắt đầu/kết thúc và thông tin ngữ cảnh nào đi kèm. Spring có thể cung cấp sẵn instrumentation cho các hoạt động framework; ứng dụng bổ sung instrumentation cho nghiệp vụ.

Micrometer Observation biểu diễn một hoạt động được quan sát. Tùy các handler đã cài đặt, hoạt động đó có thể được chuyển thành metrics, tracing hoặc những cách xử lý khác. Bật Observation không có nghĩa mọi ứng dụng đều tự có cùng một tập metric và span.

Quy ước Observation có thể ảnh hưởng đến tên và các key-value của hoạt động. Với handler metrics thông thường, low-cardinality key-values có thể trở thành nhãn của meter. High-cardinality key-values được dành cho những tình huống cần chi tiết hơn, thường gắn với tracing, và không nên bị chuyển tùy tiện thành nhãn metrics.

### 2.2. MeterRegistry và meter

`MeterRegistry` quản lý các meter như `Counter`, `Timer`, `Gauge` và `DistributionSummary`. Một meter được nhận diện chủ yếu bằng **tên và bộ tags** trong registry.

Ví dụ hai meter sau là hai định danh khác nhau:

```text
checkout.processing{operation="place_order"}
checkout.processing{operation="cancel_order"}
```

Cùng tên nhưng khác nhãn dẫn tới các series khác nhau. Việc đặt chung một tên không làm mất chi phí của các tổ hợp nhãn.

Các đặc tính như loại meter, đơn vị và mô tả cũng cần nhất quán với ý nghĩa của tên. Không đăng ký một `Counter` và một `Timer` với cùng định danh rồi trông chờ registry tự hòa giải ý nghĩa.

### 2.3. Xuất và truy cập dữ liệu

Registry Prometheus quyết định cách chuyển tên, đơn vị và cấu trúc metric sang định dạng Prometheus. Actuator cung cấp endpoint để hệ thống thu thập đọc dữ liệu.

Mở endpoint không tự bật histogram cho từng timer. Bật histogram cũng không tự cấp quyền truy cập endpoint. Cấu hình common tags không tự cấu hình sampling của tracing.

Các lớp này phối hợp với nhau nhưng cần được kiểm tra riêng khi chẩn đoán sự cố.

## 3. Dùng cấu hình chung cho danh tính và ngữ cảnh ổn định

Một cấu hình cơ bản:

```yaml
spring:
  application:
    name: checkout-service

management:
  metrics:
    tags:
      application: ${spring.application.name}
      environment: production
```

`management.metrics.tags` khai báo common tags cho các meter được quản lý qua cơ chế tự cấu hình của Spring Boot. Hai nhãn trên giúp dashboard lọc và tổng hợp dữ liệu theo ứng dụng và môi trường.

Common tags nên có các đặc điểm:

- Giá trị hữu hạn, được quản lý và ổn định trong vòng đời instance.
- Ý nghĩa giống nhau giữa các meter.
- Có nhu cầu truy vấn cụ thể.
- Không chứa dữ liệu cá nhân hoặc bí mật.

Không dùng mã người dùng, mã giao dịch, request ID hay toàn bộ URL làm common tag. Chúng không chỉ tăng cardinality cho một metric nghiệp vụ mà có thể làm tăng trên nhiều meter cùng lúc.

Cũng cần thống nhất danh tính với nhãn do hệ thống scrape thêm vào. Prometheus có thể đã gắn `job`, `instance`, `cluster` hoặc `namespace`. Thêm một nhãn trùng tên ở ứng dụng có thể gây xung đột và tạo hành vi phụ thuộc cấu hình scrape. Chọn nơi chịu trách nhiệm cho từng nhãn.

Nếu region được xác định trong mã cấu hình, có thể dùng `MeterRegistryCustomizer`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class CommonMetricsConfiguration {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonRegionTag() {
        return registry -> registry.config()
                .commonTags("region", "ap-southeast-1");
    }
}
```

Ở đây YAML quản lý `application` và `environment`; customizer chỉ bổ sung `region`. Không khai báo cùng một key ở nhiều nơi rồi dựa vào một giả định ngầm về thứ tự ghi đè.

Common tags phải được thiết lập trước khi các meter liên quan được đăng ký. Cơ chế customizer của Spring Boot giúp đặt chính sách vào giai đoạn khởi tạo registry. Tạo một registry riêng bằng `new` rồi đăng ký meter vào đó có thể khiến meter không nhận các chính sách mà ứng dụng đang kỳ vọng từ tự cấu hình.

## 4. Dùng cấu hình theo tên meter cho phân phối

Một timer HTTP và một timer xử lý job hàng phút đều đo thời gian nhưng cần những miền giá trị khác nhau. Vì vậy histogram và SLO thường phù hợp với cấu hình riêng hơn là một quy tắc áp đại trà.

Ví dụ chỉ bật histogram cho thời gian xử lý checkout:

```yaml
management:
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

Các mục cấu hình có ý nghĩa khác nhau:

| Tùy chọn | Mục đích |
|---|---|
| `percentiles-histogram` | Xuất histogram phù hợp để backend tính percentile |
| `minimum-expected-value` | Giới hạn miền dưới kỳ vọng của phân phối |
| `maximum-expected-value` | Giới hạn miền trên kỳ vọng của phân phối |
| `slo` | Thêm các ranh giới phục vụ đánh giá ngưỡng cụ thể |

Các key như `checkout.processing` dùng tên meter trong Micrometer. Không thay chúng bằng tên đã chuẩn hóa cho Prometheus như `checkout_processing_seconds`.

Spring Boot có các cấu hình metrics được áp dụng theo tiền tố tên. Khi chọn một tiền tố rộng, cần hiểu nó có thể ảnh hưởng tới nhiều meter bắt đầu bằng tiền tố đó. Dùng tên cụ thể khi chỉ muốn tùy biến một phép đo; kiểm tra cấu hình hiệu lực nếu vừa có quy tắc rộng vừa có quy tắc hẹp.

Miền kỳ vọng không lọc bỏ các giá trị ngoài miền. Timer ghi được một lần xử lý `8 s` dù cận trên kỳ vọng là `5 s`; cấu hình này không thay thế timeout nghiệp vụ. Nó chủ yếu ảnh hưởng cách biểu diễn phân phối và tập bucket sinh sẵn.

Ví dụ YAML ở phần này là phần mở rộng cho cấu hình trước. Khi ghép vào cùng file, hợp nhất dưới một cây `management`; không tạo nhiều key `management` cùng cấp trong một tài liệu YAML rồi kỳ vọng mọi trình đọc đều hợp nhất đúng.

## 5. Tách chính sách khỏi nơi ghi dữ liệu

Với chính sách phân phối đặt trong YAML, mã nghiệp vụ có thể chỉ tạo meter đúng tên và ghi số đo:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final Timer processing;
    private final Counter completed;

    public CheckoutMetrics(MeterRegistry registry) {
        this.processing = Timer.builder("checkout.processing")
                .description("Time spent processing checkout")
                .tag("operation", "place_order")
                .register(registry);

        this.completed = Counter.builder("checkout.completed")
                .description("Successfully completed checkouts")
                .tag("channel", "api")
                .register(registry);
    }

    public void observeCheckout(Runnable action) {
        processing.record(action);
        completed.increment();
    }
}
```

Trong ví dụ này, timer đo thời gian của `action`; counter tăng sau khi `action` trả về bình thường. Nếu `action` ném exception, timer vẫn đo thời gian thực thi nhưng dòng tăng counter không được chạy. Đây chỉ là cách minh họa vị trí ghi số đo; định nghĩa “hoàn thành” trong ứng dụng thực tế cần gắn với kết quả nghiệp vụ và ranh giới transaction phù hợp.

Sau khi phối hợp các cấu hình, meter checkout có thể mang:

```text
Tên Micrometer: checkout.processing
Tags chung: application, environment, region
Tag riêng: operation
Chính sách riêng: histogram, miền 5ms–5s, các bucket SLO
```

Counter `checkout.completed` cũng có tags chung, nhưng không nhận một histogram thời gian chỉ vì nó cùng thuộc nghiệp vụ checkout. Chọn đúng loại meter và tên cấu hình giúp tránh điều này.

Đăng ký và tái sử dụng meter là một lựa chọn rõ ràng cho các tags cố định. Nếu cần các giá trị tag khác nhau, giữ tập giá trị hữu hạn và quản lý số tổ hợp phát sinh; đừng tạo tags động theo mỗi đơn hàng.

## 6. Khi nào đặt chính sách trực tiếp trong builder?

Một meter chuyên biệt có thể tự khai báo chính sách phân phối:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;

public class PartnerLatencyMeter {
    public static Timer create(MeterRegistry registry) {
        return Timer.builder("partner.call.duration")
                .description("Duration of calls to the payment partner")
                .tag("partner", "payment")
                .minimumExpectedValue(Duration.ofMillis(10))
                .maximumExpectedValue(Duration.ofSeconds(3))
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(500),
                        Duration.ofSeconds(3))
                .publishPercentileHistogram()
                .register(registry);
    }
}
```

Đặt trong builder phù hợp khi chính sách gắn chặt với một thư viện instrumentation hoặc một phép đo nhỏ, ổn định và được mã nguồn sở hữu rõ ràng. Đặt trong cấu hình ứng dụng phù hợp khi đội vận hành cần quản lý tập trung theo môi trường hoặc theo nhóm meter.

Cần chọn nơi chịu trách nhiệm cho từng tùy chọn. Nếu builder, cấu hình Spring Boot và nhiều `MeterFilter` cùng đặt histogram hoặc SLO, cấu hình cuối có thể là kết quả của việc ghép các `DistributionStatisticConfig` và thứ tự áp dụng filter. Không có quy tắc tổng quát rằng “YAML luôn thắng” hoặc “builder luôn thắng” trong mọi tổ hợp.

Một quy ước dễ duy trì là:

- Mã instrumentation sở hữu tên, ý nghĩa, đơn vị và tags nghiệp vụ hữu hạn.
- Cấu hình ứng dụng sở hữu lựa chọn histogram, miền kỳ vọng và ngưỡng SLO của môi trường vận hành.
- Chính sách registry sở hữu common tags và các quy tắc bảo vệ hoặc chuẩn hóa đã được thống nhất.

Nếu một tùy chọn đã được một lớp sở hữu, tránh lặp lại ở lớp khác trừ khi có mục đích và kiểm chứng rõ ràng.

## 7. Bean toàn cục vẫn có thể chỉ tác động tới một nhóm meter

`MeterFilter` được cài trên registry nhưng phạm vi tác động phụ thuộc vào điều kiện của nó.

Ví dụ chặn một nhóm meter thử nghiệm có tên bắt đầu bằng `demo.`:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MeterRegistrationPolicy {
    @Bean
    MeterFilter denyDemoMeters() {
        return MeterFilter.denyNameStartsWith("demo.");
    }
}
```

Filter này là chính sách chung ở điểm đăng ký registry, nhưng chỉ từ chối những meter khớp tiền tố. Nó không có nghĩa mọi metric của ứng dụng đều bị tắt.

Spring Boot cũng hỗ trợ cấu hình bật/tắt metrics theo tên hoặc tiền tố, chẳng hạn:

```yaml
management:
  metrics:
    enable:
      demo: false
```

Hai ví dụ là hai cách thể hiện cùng một ý định rộng; không cần dùng đồng thời để chặn cùng một nhóm. Tiền tố YAML `demo` rộng hơn chuỗi `demo.` trong ví dụ filter Java, vì vậy cần chọn ranh giới tên phù hợp với hệ thống thực tế.

Các quy tắc đăng ký meter và cấu hình phân phối nên sẵn sàng trước khi meter được tạo. Thêm filter sau khi ứng dụng đã đăng ký các meter không phải là cơ chế đáng tin cậy để sửa hồi tố mọi meter cũ. Khi đổi chính sách, thực hiện triển khai hoặc khởi tạo lại theo quy trình của ứng dụng rồi kiểm tra output.

Cũng cần thận trọng với filter đổi tên hoặc loại tag. Nếu hai meter trước đây khác nhau bị ánh xạ về cùng tên và tags, chúng có thể va chạm định danh. Chẳng hạn loại bỏ `queue` khỏi hai gauge đang theo dõi hai đối tượng hàng đợi không đồng nghĩa hệ thống tự cộng hai giá trị gauge thành một tổng đúng nghĩa.

## 8. Cấu hình Observation chung không thay thế cấu hình meter

Giả sử một hoạt động gọi đối tác được biểu diễn bằng Observation và được handler chuyển thành timer cùng span. Các yêu cầu có thể là:

- Hoạt động được đặt tên theo quy ước chung của tổ chức.
- Loại đối tác có tập giá trị nhỏ để tổng hợp metrics.
- Mã yêu cầu có thể cần xuất hiện trong trace để điều tra.
- Timer của hoạt động cần SLO `500 ms`.

Những yêu cầu này thuộc các vị trí khác nhau:

| Yêu cầu | Nơi xử lý chủ yếu |
|---|---|
| Chuẩn hóa ngữ nghĩa của hoạt động | Instrumentation hoặc Observation convention phù hợp |
| Chọn low-cardinality key-values | Quy ước Observation hoặc instrumentation |
| Gắn thông tin chi tiết phục vụ trace | Ngữ cảnh tracing/Observation theo chính sách dữ liệu |
| Chọn histogram và SLO của timer | Cấu hình meter hoặc filter phân phối |
| Chọn sampling của trace | Cấu hình tracing |
| Gắn common tags cho metrics | Cấu hình metrics/registry |

Common tags của `MeterRegistry` không mặc nhiên trở thành thuộc tính của mọi span. Sampling tracing cũng không nên được diễn giải là tỷ lệ request được tính vào metrics: hai tín hiệu có cơ chế thu thập khác nhau và phụ thuộc handler được cài.

Nếu chỉ tạo `Timer` thủ công như ví dụ `CheckoutMetrics`, ứng dụng không tự tạo thêm span cho timer đó. Nếu framework đã instrument cùng hoạt động, thêm một timer hoặc một Observation khác cần có mục đích rõ ràng để tránh đo lặp và làm dashboard hiểu nhầm phạm vi số liệu.

Điểm cần xác định trước khi tùy biến là: đang thay đổi **hoạt động được quan sát**, **meter nhận dữ liệu**, hay **cách dữ liệu được xuất**? Trả lời câu này giúp chọn đúng cơ chế thay vì đặt mọi cấu hình vào một customizer.

## 9. Phạm vi cấu hình ảnh hưởng trực tiếp đến chi phí

Một histogram classic thường tạo nhiều series bucket cho mỗi tổ hợp tags, ngoài `_count` và `_sum`. Nếu bật histogram rất rộng và thêm tags ở mức toàn cục, tác động có thể nhân lên trên hàng loạt meter.

Ví dụ một timer có:

```text
4 loại operation
× 3 outcome
× 8 instance
= tối đa 96 tổ hợp trong phạm vi giả định
```

Nếu mỗi tổ hợp xuất `40` bucket, đã có khoảng `3.840` series bucket cho riêng timer đó. Thêm `_count`, `_sum` và các series phụ còn làm tổng tăng thêm. Đây là ước lượng; chỉ những tổ hợp thực tế xuất hiện mới tạo dữ liệu tương ứng.

Một tag chung có giá trị cố định trên mỗi instance không nhất thiết nhân số series đang có lên theo số giá trị lý thuyết ở mọi nơi. Tuy nhiên, nếu tag đổi thường xuyên theo lần triển khai, nhiều giá trị lịch sử có thể tồn tại trong retention, làm tăng churn và chi phí lưu trữ. Cần xét cả số tổ hợp hiện tại và sự thay đổi theo thời gian.

Thay vì bật histogram trên tất cả meter để “có thể cần sau này”, chọn các timer hoặc summary phục vụ một truy vấn cụ thể. Thay vì thêm một tag chung vì nó có sẵn, xác định dashboard hoặc alert nào cần nó.

## 10. Kiểm tra cấu hình hiệu lực qua hai góc nhìn

### 10.1. Góc nhìn Actuator metrics

Nếu endpoint metrics được công bố và người dùng có quyền phù hợp, có thể xem tên meter và các tags:

```text
GET /actuator/metrics
GET /actuator/metrics/checkout.processing
GET /actuator/metrics/checkout.processing?tag=operation:place_order
```

Endpoint này hữu ích để xác nhận meter tồn tại, tên Micrometer đúng và bộ tags thực tế. Dữ liệu có thể được tổng hợp theo các tags chưa được lọc, vì vậy cần chú ý phạm vi của truy vấn.

Nếu không thấy meter, kiểm tra trước xem mã đăng ký đã chạy chưa, filter có chặn không và meter có được đăng ký vào registry mà Actuator quản lý không. Không kết luận ngay rằng Prometheus bị lỗi.

### 10.2. Góc nhìn Prometheus

Với dependency registry Prometheus và endpoint đã được công bố, đọc:

```text
GET /actuator/prometheus
```

Một phần output có thể có dạng:

```text
checkout_processing_seconds_count{application="checkout-service",environment="production",region="ap-southeast-1",operation="place_order"} 120
checkout_processing_seconds_sum{application="checkout-service",environment="production",region="ap-southeast-1",operation="place_order"} 18.4
```

Đây là minh họa; thứ tự nhãn và cách định dạng số có thể khác. Nếu histogram được bật và registry xuất classic histogram, tìm thêm các series `_bucket` và các nhãn `le` tương ứng.

Endpoint metrics không thay thế việc kiểm tra định dạng export. Nó không phải nơi đầy đủ nhất để kết luận mọi bucket Prometheus đang được xuất chính xác như mong đợi.

Ví dụ cấu hình công bố các endpoint phục vụ thử nghiệm:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus"
```

Exposure chỉ quyết định endpoint nào được công bố qua web. Quyền truy cập, authentication, management port và giới hạn mạng cần được thiết lập theo môi trường. Dùng đường truy cập quản trị được cho phép khi kiểm tra; không mở thêm toàn bộ endpoint chỉ để xử lý một vấn đề metrics.

## 11. Quy trình thay đổi cấu hình có thể kiểm chứng

Giả sử cần thêm nhãn region cho mọi metrics và bật histogram riêng cho checkout:

1. Xác định registry đang nhận dữ liệu và tên meter Micrometer thật sự.
2. Ghi nhận tags, số series và bucket hiện tại trong một môi trường đại diện.
3. Thêm `region` ở một nơi quản lý chung, tránh trùng với nhãn của scraper.
4. Đặt histogram và SLO theo tên `checkout.processing`, không dùng tiền tố rộng hơn nhu cầu.
5. Giữ mã ghi số đo nhất quán; không tạo registry riêng ngoài cấu hình ứng dụng.
6. Triển khai lại để chính sách có mặt trước khi đăng ký meter.
7. Sinh một số hoạt động checkout và một số hoạt động không liên quan.
8. Kiểm tra cả tags chung lẫn bucket riêng trên output.
9. Xác nhận meter không liên quan không bị bật histogram ngoài dự kiến.
10. Đánh giá số series và truy vấn dashboard sau khi các instance ổn định.

Khi kiểm tra tính tách biệt, hãy chọn một đối chứng có ý nghĩa. Ví dụ so sánh timer checkout với một timer job nền. Việc so sánh timer với gauge không chứng minh đầy đủ rằng một chính sách histogram rộng đã được giới hạn đúng, vì gauge vốn không sử dụng phân phối histogram giống timer.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn hoặc triệu chứng | Cách hiểu và xử lý |
|---|---|
| Đặt mọi tags trong common tags để tiện dùng | Chỉ đưa thông tin có ý nghĩa chung và cardinality được kiểm soát; tags nghiệp vụ thuộc meter liên quan |
| Cấu hình theo tên Prometheus nhưng không có tác dụng | Dùng tên meter Micrometer ở cấu hình Spring Boot |
| Mở `/actuator/prometheus` nhưng không có bucket | Kiểm tra histogram của meter, registry, tên cấu hình và việc meter đã được tạo |
| Thêm `MeterRegistryCustomizer` nhưng meter tự tạo không đổi | Kiểm tra meter có đăng ký vào registry do Spring quản lý hay một registry khác |
| Có nhiều nơi cùng đặt SLO nên khó biết giá trị cuối | Chọn một nơi sở hữu chính sách và kiểm tra output sau khởi tạo |
| Một filter toàn cục bị hiểu là tác động lên mọi meter | Đọc điều kiện theo tên, tags hoặc loại meter trong filter |
| Thêm common tag nhưng kỳ vọng trace cũng có tag đó | Cấu hình attributes của tracing/Observation theo cơ chế tương ứng |
| Giảm sampling tracing rồi thấy metrics vẫn đầy đủ | Đối chiếu cơ chế thu thập từng tín hiệu; tracing sampling không mặc nhiên là metrics sampling |
| Xóa tag để giảm cardinality nhưng gauge bị sai | Kiểm tra va chạm định danh và ý nghĩa tổng hợp; loại tag không tự tạo phép cộng nghiệp vụ |
| Cấu hình mới chưa thể hiện trong meter cũ | Đặt chính sách trước đăng ký và triển khai lại theo vòng đời registry |

## 13. Bài thực hành

Tạo một ứng dụng Spring Boot có Actuator, registry Prometheus và hai timer: `checkout.processing` và `batch.processing`.

Yêu cầu:

1. Mọi meter có tags chung `application` và `environment`.
2. Checkout có tag hữu hạn `operation`, bật histogram và có bucket SLO `200 ms`.
3. Batch có tag hữu hạn `job_type`, dùng miền giá trị phù hợp với công việc chạy dài hơn checkout.
4. Một meter thử nghiệm có tiền tố `demo.` bị chặn bởi chính sách registry.
5. Không dùng request ID, tên file tùy ý hay mã khách hàng làm tag metrics.

Thực hiện các bước kiểm tra:

- Đọc `/actuator/metrics` để đối chiếu tên meter.
- Đọc meter cụ thể để xem tags chung và tags riêng.
- Đọc `/actuator/prometheus` để xác nhận bucket checkout và batch khác nhau theo chủ đích.
- Xác nhận meter `demo.` không xuất hiện dù mã tạo meter đã được chạy.
- Đổi riêng SLO checkout, triển khai lại và kiểm tra chính sách batch không đổi.

Sau thực hành, giải thích vì sao tag `environment` phù hợp ở mức chung nhưng `job_type` chỉ phù hợp cho meter batch. Nêu nơi chịu trách nhiệm cho tên meter, nhãn, SLO, xuất dữ liệu và quyền truy cập endpoint.

## 14. Tiêu chí hoàn thành

Thiết kế cấu hình đạt yêu cầu khi:

- Phân biệt được instrumentation/Observation, registry, meter, export và bảo mật endpoint.
- Các tags chung có ý nghĩa trên nhiều meter và không đưa dữ liệu động không giới hạn vào metrics.
- Histogram, miền giá trị và SLO được giới hạn đúng meter hoặc nhóm meter cần thiết.
- Có một nơi chịu trách nhiệm rõ ràng cho từng chính sách, tránh xung đột cấu hình.
- Meter được đăng ký vào registry dự kiến sau khi chính sách đã sẵn sàng.
- Kết quả được xác nhận từ output thực tế và phạm vi truy vấn dashboard phù hợp.

Giữ phần chung cho những quy ước thực sự dùng chung, rồi mô tả riêng những gì làm mỗi phép đo có ý nghĩa. Cách tổ chức này giúp thay đổi nhu cầu quan sát của một nghiệp vụ mà vẫn hiểu được tác động lên toàn bộ ứng dụng.