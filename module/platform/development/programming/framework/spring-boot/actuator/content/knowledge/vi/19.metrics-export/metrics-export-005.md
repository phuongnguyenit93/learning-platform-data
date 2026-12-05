# Tích hợp registry cho Datadog, InfluxDB hoặc StatsD theo nhu cầu

Spring Boot Actuator tích hợp Micrometer để ứng dụng ghi metrics mà không cần gắn mã nghiệp vụ với API của một nhà cung cấp giám sát. Registry là phần chuyển những phép đo đó thành dữ liệu cho hệ thống đích. Chọn registry cần dựa trên đường nhận dữ liệu thực tế: gửi HTTP trực tiếp tới Datadog, ghi vào InfluxDB hay gửi line protocol tới một agent StatsD.

Tên của backend chưa đủ để chọn dependency. Chẳng hạn, Datadog có thể nhận dữ liệu từ registry Datadog trực tiếp hoặc qua DogStatsD bằng registry StatsD. InfluxDB có thể nhận từ registry Influx hoặc từ Telegraf đứng ở giữa. Hai đường tới cùng một backend có cấu hình, điểm lỗi và cách tổng hợp khác nhau.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Chọn registry theo nơi nhận metrics và mô hình vận hành.
- Thiết lập dependency, cấu hình kết nối và thông tin định danh chung.
- Phân biệt Datadog API với DogStatsD; phân biệt InfluxDB trực tiếp với Telegraf.
- Xác nhận một phép đo từ mã ứng dụng tới backend cuối cùng.
- Nhận diện lỗi namespace cấu hình, sai flavor, sai địa chỉ agent và dữ liệu bị đếm trùng.

Các mẫu thuộc tính bên dưới lấy Spring Boot 3.5 làm mốc. Cần dùng dependency management của dự án và đối chiếu tài liệu đúng phiên bản trước khi áp dụng cho một dòng Spring Boot khác. Không trộn namespace cũ `management.metrics.export.<system>` vào mẫu đang dùng `management.<system>.metrics.export`.

## 2. Chọn đường đi trước khi chọn dependency

Ba tuyến cơ bản:

```text
Ứng dụng -- Datadog registry / HTTP --> Datadog API

Ứng dụng -- Influx registry / HTTP --> InfluxDB

Ứng dụng -- StatsD registry --------> Agent nhận StatsD
                                             |
                                             v
                                      Backend lưu trữ
```

Micrometer mô tả hai đường tới Datadog: API HTTP và DogStatsD. Với InfluxDB, các đường tương ứng là xuất trực tiếp hoặc qua Telegraf bằng StatsD. Đây là lựa chọn đường vận chuyển, không phải yêu cầu phải bật cả hai. [Micrometer Datadog](https://docs.micrometer.io/micrometer/reference/implementations/datadog), [Micrometer Influx](https://docs.micrometer.io/micrometer/reference/implementations/influx).

| Nhu cầu triển khai | Registry cần xem xét | Thành phần phải có sẵn |
|---|---|---|
| Ứng dụng được phép gọi Datadog API | `micrometer-registry-datadog` | API key, site và đường HTTPS phù hợp. |
| Nền tảng đã vận hành Datadog Agent với DogStatsD | `micrometer-registry-statsd` | Agent lắng nghe đúng địa chỉ và flavor Datadog. |
| Ghi trực tiếp vào một InfluxDB tương thích | `micrometer-registry-influx` | API, cơ sở dữ liệu hoặc bucket, quyền ghi. |
| Nền tảng dùng Telegraf nhận StatsD | `micrometer-registry-statsd` | Input StatsD của Telegraf và output tới backend. |
| Có một daemon StatsD riêng | `micrometer-registry-statsd` | Hợp đồng line protocol, transport và nơi lưu cuối. |

StatsD ở đây là một giao thức và tuyến thu thập qua agent, không tự là một kho dữ liệu có dashboard. Việc gói tin tới được daemon chưa chứng minh dữ liệu đã được lưu ở backend phía sau.

## 3. Phần chung của ứng dụng Spring Boot

### 3.1. Dependency nền tảng

Ví dụ Maven giả định dự án đã dùng Spring Boot parent hoặc BOM tương thích:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Sau đó thêm registry của tuyến cần dùng, thay vì thêm cả ba chỉ để thử. Với một tuyến đơn, thường có thể bắt đầu bằng đúng một registry backend để dễ xác định nguồn dữ liệu.

Spring Boot có auto-configuration cho các registry được hỗ trợ khi dependency tương ứng có trên runtime classpath. Thuộc tính `enabled` cho phép kiểm soát từng exporter. Cấu hình expose endpoint HTTP là một vấn đề khác với bật registry push. [Spring Boot Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html).

### 3.2. Định danh chung và endpoint quản trị

```yaml
spring:
  application:
    name: orders-api

management:
  endpoints:
    web:
      exposure:
        include: health
  metrics:
    tags:
      service: ${spring.application.name}
      environment: ${DEPLOY_ENV:local}
```

Các tuyến xuất trong bài không yêu cầu công khai `/actuator/prometheus`. Không cần expose `env`, `configprops` hoặc các endpoint quản trị nhạy cảm để registry gửi metrics ra ngoài.

Tag `service` và `environment` giúp phân biệt các tập quan sát. Danh tính instance cũng cần được thiết kế khi có nhiều replica: có thể đến từ common tag có giá trị phù hợp hoặc từ cơ chế bổ sung metadata của agent/backend. Phải xác nhận kết quả cuối thay vì giả định backend sẽ tự biết nguồn phát.

Giữ tag ở tập giá trị có kiểm soát. Không đưa request ID, user ID, token, email hoặc URL thô chứa thông tin riêng tư vào tag. Một registry hoạt động đúng vẫn có thể gây chi phí cao và rò rỉ dữ liệu nếu schema tag sai.

### 3.3. Một phép đo nghiệp vụ dùng cho mọi phương án

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {

    private final Counter accepted;
    private final Timer processing;

    public OrderMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("orders.accepted")
                .description("Số đơn hàng được chấp nhận")
                .tag("channel", "web")
                .register(registry);

        this.processing = Timer.builder("orders.processing")
                .description("Thời gian xử lý đơn hàng đã kết thúc")
                .tag("operation", "submit")
                .register(registry);
    }

    public void measure(Runnable operation) {
        processing.record(operation);
    }

    public void accepted() {
        accepted.increment();
    }
}
```

Mã gọi `accepted()` tại điểm nghiệp vụ thực sự chấp nhận đơn. `measure(...)` đo phạm vi thao tác đồng bộ được truyền vào; nó không tự theo dõi một công việc bất đồng bộ sau khi `Runnable` đã trả về.

Khi đổi registry, không cần sửa lớp này thành nhiều lời gọi gửi dữ liệu. Registry hoặc composite registry chịu trách nhiệm chuyển cùng phép đo tới những tuyến được cấu hình. Tránh vừa ghi qua registry inject, vừa ghi lại cùng sự kiện bằng API static chỉ để tăng khả năng nhìn thấy dữ liệu.

## 4. Phương án A: gửi trực tiếp tới Datadog

### 4.1. Dependency và cấu hình

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-datadog</artifactId>
</dependency>
```

Ví dụ bổ sung vào cấu hình ứng dụng:

```yaml
management:
  datadog:
    metrics:
      export:
        enabled: true
        api-key: ${DATADOG_API_KEY}
        uri: ${DATADOG_API_URI:https://api.datadoghq.com}
        step: 30s
```

`api-key` cấp quyền gửi; `uri` phải đúng site hoặc proxy được chọn; `step` là nhịp báo cáo. Spring Boot còn hỗ trợ `application-key` để gửi metadata bổ sung. Không cần mặc định đưa application key vào mọi ứng dụng nếu nhu cầu chỉ là xuất các phép đo. [Spring Boot: Datadog](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html#actuator.metrics.export.datadog).

Biến môi trường trong ví dụ là cách tham chiếu cấu hình bên ngoài. Giá trị thật cần do cơ chế secret của môi trường cung cấp. Không đặt key vào repository hoặc log nguyên cấu hình đã resolve.

### 4.2. Luồng vận hành

```text
Meter trong JVM
     |
     v
DatadogMeterRegistry
     |
     | HTTP publish theo lịch
     v
Datadog API của đúng site
     |
     v
Dữ liệu có thể được tìm và truy vấn
```

Đường này đưa trách nhiệm kết nối API và credentials vào ứng dụng. Nó phù hợp khi đội vận hành chấp nhận mô hình đó và có cách quản lý key, egress cùng hạn mức ingest.

Khi chưa thấy dữ liệu, kiểm tra lần lượt:

1. Registry có thật sự được tạo và bật không?
2. Key có được cấp vào đúng môi trường, đúng tài khoản và đúng quyền không?
3. URI có đúng site của tài khoản không?
4. Ứng dụng có giải quyết DNS và kết nối HTTPS qua proxy hoặc firewall được không?
5. Có lỗi từ chối payload, hạn mức hoặc xác thực ở lần publish không?
6. Giao diện Datadog có đang chọn đúng service, môi trường, host và khoảng thời gian không?

Không coi việc ứng dụng khởi động thành công là bằng chứng exporter đã gửi thành công. Cũng không coi không có HTTP endpoint Prometheus là lỗi của tuyến Datadog trực tiếp.

### 4.3. Khi cần DogStatsD

Nếu nền tảng yêu cầu mọi metrics đi qua Datadog Agent, dùng registry StatsD với flavor Datadog ở phần sau. Đây là đường khác với registry Datadog HTTP.

Không bật đồng thời hai tuyến cùng phát một metric tới cùng tài khoản chỉ vì cả hai đều có chữ Datadog. Nếu cần chạy song song để đánh giá, phải xác định cách phân biệt nguồn và tránh để dashboard cộng hai bản sao của cùng phép đo.

## 5. Phương án B: gửi trực tiếp tới InfluxDB

### 5.1. Dependency

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-influx</artifactId>
</dependency>
```

Micrometer Influx hỗ trợ API InfluxDB 1.x và v2. Registry có cơ chế tổng hợp và gửi theo khoảng, nên không được giả định mọi trường xuất đều giống counter tích lũy của Prometheus. [Micrometer Influx](https://docs.micrometer.io/micrometer/reference/implementations/influx).

### 5.2. Cấu hình minh họa cho API v2

```yaml
management:
  influx:
    metrics:
      export:
        enabled: true
        api-version: v2
        uri: ${INFLUX_URI}
        org: ${INFLUX_ORG}
        bucket: ${INFLUX_BUCKET}
        token: ${INFLUX_TOKEN}
        step: 30s
```

`org`, `bucket` và `token` xác định đích ghi v2. `uri` là địa chỉ server mà registry sẽ dùng, không phải một URL UI được sao chép từ trình duyệt. `api-version` được đặt rõ để hợp đồng dễ kiểm tra. Các thuộc tính InfluxDB v2 có trong danh mục cấu hình Spring Boot 3.5. [Spring Boot: Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

Cần chuẩn bị bucket và quyền ghi phù hợp trước khi dùng. Token chỉ nên có quyền cần thiết cho tập dữ liệu ứng dụng, và endpoint phải đáp ứng yêu cầu TLS của môi trường triển khai.

### 5.3. Phân biệt với API v1

Các khái niệm `db`, username/password và retention policy của tuyến v1 không được thay thế máy móc cho org/bucket/token của v2. Một token hợp lệ cho một API cũng không tự chứng minh URL đang gọi đúng API.

Đặc biệt, tên sản phẩm InfluxDB hoặc tên gói triển khai không đủ để suy ra tương thích giao thức. Nếu dùng một phiên bản, dịch vụ hoặc proxy khác với API mà registry hỗ trợ, phải xác nhận hợp đồng ghi metrics trước khi triển khai. Không mặc định mẫu v2 áp dụng cho mọi sản phẩm mang tên InfluxDB.

### 5.4. Luồng kiểm tra

```text
Ứng dụng
    |
    | batch HTTP theo step
    v
InfluxDB API
    |
    v
Đúng org và bucket
    |
    v
Truy vấn theo thời gian và tag
```

Khi dữ liệu không xuất hiện:

- Xác nhận server nhận đúng loại API và đường kết nối từ ứng dụng.
- Xác nhận org, bucket và token cùng thuộc phạm vi dự định.
- Kiểm tra lỗi quyền ghi, server từ chối dữ liệu hoặc lỗi timeout.
- Chờ đủ lịch xuất rồi xem đúng khoảng thời gian.
- Tìm meter theo schema mà registry xuất, thay vì dùng nguyên truy vấn PromQL.

Bucket retention trên InfluxDB là chính sách lưu trữ backend. Nó không phải `step` của registry và không phải thời gian hết hạn của phân phối trong JVM.

## 6. Phương án C: gửi tới agent StatsD

### 6.1. Dependency và cấu hình

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-statsd</artifactId>
</dependency>
```

Ví dụ cho một agent nhận DogStatsD qua UDP:

```yaml
management:
  statsd:
    metrics:
      export:
        enabled: true
        host: ${STATSD_HOST:127.0.0.1}
        port: ${STATSD_PORT:8125}
        protocol: udp
        flavor: datadog
```

Spring Boot cung cấp thuộc tính chọn host, port, protocol và flavor cho StatsD. Phải đối chiếu với listener thực sự của agent; cùng một port không đảm bảo cùng line protocol. [Spring Boot: StatsD](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html#actuator.metrics.export.statsd).

Ví dụ dùng `127.0.0.1` chỉ đúng nếu agent có thể được truy cập trong cùng network namespace. Agent ở một container khác, một host khác hoặc một topology không chia sẻ loopback cần địa chỉ riêng. Không đổi sang tên service chung trước khi hiểu tác động tới lưu lượng UDP và phân tải.

### 6.2. Chọn flavor theo nơi nhận

| Nơi nhận | Flavor cần đối chiếu |
|---|---|
| DogStatsD của Datadog Agent | `datadog`. |
| Telegraf với cấu hình tương ứng | `telegraf`, hoặc định dạng khác nếu input đã chủ động hỗ trợ. |
| Daemon theo giao thức StatsD gốc | `etsy`. |

Các flavor khác nhau về định dạng dòng và cách biểu diễn dimension. Không chỉ thay backend phía sau rồi giữ mọi giả định về tag. Micrometer mô tả Etsy, DogStatsD và Telegraf như các biến thể line protocol riêng. [Micrometer StatsD](https://docs.micrometer.io/micrometer/reference/implementations/statsD.html).

Nếu chọn Telegraf, cấu hình ứng dụng có thể giữ nguyên phần host/port/protocol phù hợp và đổi:

```yaml
management:
  statsd:
    metrics:
      export:
        flavor: telegraf
```

Phía Telegraf vẫn phải bật input và output mong muốn. Việc nhận được dòng StatsD không tự cấu hình bucket hoặc token của InfluxDB ở phía output.

### 6.3. Nhịp gửi không giống registry HTTP theo batch

Không áp dụng tư duy “mọi metric chờ tới step mới được gửi” cho StatsD. Với đường mặc định, các cập nhật sự kiện có thể được chuyển thành dòng gửi tới agent rất sớm; gauge có cơ chế đọc/poll giá trị riêng. Agent còn có khoảng tổng hợp hoặc flush của nó.

Vì vậy, có thể đồng thời tồn tại:

```text
Thời điểm ghi counter/timer trong ứng dụng
       |
       v
Thời điểm dòng StatsD được đưa vào đường gửi
       |
       v
Lịch tổng hợp hoặc flush ở agent
       |
       v
Lịch lưu và hiển thị ở backend
```

Giảm một khoảng ở ứng dụng không tự làm mọi chặng còn lại nhanh hơn. Cần xem ngữ nghĩa của từng meter và cấu hình agent trước khi điều chỉnh tần suất.

### 6.4. UDP và bằng chứng nhận dữ liệu

UDP không có xác nhận đầu cuối theo từng metric. Không có exception trong ứng dụng không chứng minh agent đã nhận, parse và chuyển tiếp thành công mọi dòng.

Cần quan sát agent: listener, số dòng nhận, lỗi parse, lượng drop hoặc queue nếu có, và trạng thái output. Việc khởi tạo `StatsdMeterRegistry` cũng không chờ backend kết nối xong theo một bảo đảm chặn đồng bộ; dữ liệu ban đầu có thể bị mất. [Micrometer StatsD](https://docs.micrometer.io/micrometer/reference/implementations/statsD.html).

Không xem StatsD như kênh vận chuyển có bảo đảm lưu bền cho từng giao dịch. Nếu cần dữ liệu nghiệp vụ dùng đối soát, dùng kho lưu và giao thức có cam kết phù hợp thay vì suy ra từ metric.

## 7. Chọn thông số theo câu hỏi quan sát

### Tần suất báo cáo

`step` của registry HTTP ảnh hưởng nhịp dữ liệu được xuất và cách tổng hợp. Khoảng ngắn có thể giúp thấy thay đổi sớm hơn nhưng làm tăng số lần gọi, payload và chi phí. Khoảng dài giảm tần suất gửi nhưng có thể làm chậm quan sát hoặc làm mượt một đợt tăng ngắn.

Không đặt `step` bằng timeout nghiệp vụ với kỳ vọng chúng điều khiển nhau. Một request 5 giây vẫn được đo là 5 giây dù registry gửi theo khoảng 30 giây.

### Phân phối độ trễ

Counter và trung bình không đủ để mô tả phần đuôi. Nếu cần percentile hoặc SLO, phải kiểm tra registry và backend hỗ trợ loại phân phối nào, tag nào còn được giữ và có tổng hợp được giữa instance không.

Không mặc định `.publishPercentileHistogram()` sẽ tạo cùng một loại `_bucket` như Prometheus ở mọi backend. Một registry có thể dùng distribution riêng hoặc một biểu diễn khác. Dashboard phải dựa trên dữ liệu thực sự được xuất.

Percentile cục bộ cũng không tự cộng được chỉ vì được gửi qua HTTP hoặc StatsD. Tính p95 service cần dữ liệu phân phối có thể gộp, cùng đơn vị và phạm vi tương thích.

### Cardinality và chi phí

Một counter với 10 giá trị channel và 3 giá trị result đã có nhiều tổ hợp. Timer có thêm phân phối có thể cần nhiều trạng thái hoặc series hơn. Khi nhân theo instance, môi trường và backend, chi phí có thể tăng nhanh.

Bắt đầu bằng những tag giúp trả lời câu hỏi vận hành cụ thể. Không thêm campaign, customer hoặc nội dung exception tự do chỉ để tiện lọc sau này. Thiết kế meter trước khi mở rộng số replica hoặc bật thêm registry.

## 8. Tách cấu hình theo môi trường

Một ứng dụng không nên cố gọi backend sản xuất từ mọi lần chạy local. Có thể đặt cờ bật exporter qua nguồn cấu hình của từng môi trường:

```yaml
management:
  datadog:
    metrics:
      export:
        enabled: ${DATADOG_EXPORT_ENABLED:false}
```

Đặt thông tin key, URI và những cấu hình bắt buộc trong profile hoặc nguồn cấu hình chỉ được dùng khi bật tuyến này. Tránh khai báo placeholder secret bắt buộc ở mọi môi trường rồi kỳ vọng `enabled: false` luôn loại bỏ mọi vấn đề resolve cấu hình.

Nguyên tắc tương tự áp dụng cho Influx và StatsD. Nếu một môi trường không có agent, tắt exporter thay vì gửi lặp tới một địa chỉ không tồn tại và xem đó là trạng thái bình thường.

Nếu nhiều dependency registry có trên classpath, rà soát từng exporter đang bật. Sự tồn tại của một dependency do thư viện trung gian mang vào có thể làm topology khác với dự định. Không dùng việc không thấy lỗi để suy ra chỉ có một đường gửi.

## 9. Xác minh từ một sự kiện có kiểm soát

Một lần xác minh nên đi theo cùng một phép đo từ đầu tới cuối:

1. Chọn môi trường phát triển hoặc staging, cùng service và instance dễ nhận diện.
2. Xác nhận registry mong muốn đang được tạo, bật và nhận `MeterRegistry` mà mã dùng.
3. Tạo một số sự kiện đã biết với tag hữu hạn, chẳng hạn gọi luồng chấp nhận đơn một số lần có kiểm soát.
4. Kiểm tra meter trong ứng dụng qua kênh quản trị được phép, nếu cần.
5. Với HTTP exporter, xem kết quả publish và phản hồi lỗi đã được xử lý mà không lộ secret.
6. Với StatsD, kiểm tra agent nhận đúng định dạng rồi kiểm tra output từ agent.
7. Tìm metric ở backend theo tên, tag, đơn vị và khoảng thời gian thực tế.
8. Kiểm tra một lần nữa khi không có lưu lượng mới để hiểu trạng thái không có dữ liệu, số 0 và giá trị được giữ lại.

Không yêu cầu số trên dashboard luôn bằng chính xác số sự kiện thử ở một ảnh chụp ngẫu nhiên. Backend có thể đang hiển thị rate, tổng theo khoảng, kết quả nội suy hoặc dữ liệu gộp nhiều instance. Trước hết phải xác định biểu đồ đang biểu diễn đại lượng nào.

Việc đọc được meter trong `/actuator/metrics` chỉ xác nhận một phần đường đi. Nó chưa chứng minh Datadog API đã chấp nhận, InfluxDB đã lưu vào đúng bucket hoặc StatsD agent đã chuyển tiếp thành công.

## 10. Bảng chẩn đoán các lỗi thường gặp

| Hiện tượng | Kiểm tra ưu tiên |
|---|---|
| Không có registry mong muốn | Runtime dependency, auto-configuration, cờ enabled và bean tùy biến. |
| Cấu hình trông đúng nhưng không có tác dụng | Namespace thuộc tính có phù hợp phiên bản Spring Boot không. |
| Datadog từ chối gửi | Key, site URI, quyền, hạn mức và phản hồi từ API. |
| InfluxDB trả lỗi xác thực hoặc đích ghi | API version, org/bucket/token hoặc hợp đồng v1 tương ứng. |
| StatsD không có exception nhưng backend trống | Network namespace, host/port, UDP listener, flavor, parse và output của agent. |
| Mất tag sau khi qua agent | Khả năng của flavor và chính sách ánh xạ hoặc lọc ở agent/backend. |
| Độ trễ sai theo bội số 1.000 | Đơn vị thời gian của nhánh registry và phép chuyển đổi trên dashboard. |
| Count gần gấp đôi mong đợi | Hai đường cùng phát tới một đích, hoặc một sự kiện được ghi hai lần. |
| Dữ liệu chỉ có ở máy local | Mã đang ghi vào registry tự tạo trong bộ nhớ hoặc cấu hình môi trường khác. |
| Metric không có ở vài phút đầu | Lịch xuất, việc khởi tạo meter, agent chưa sẵn sàng và bộ lọc truy vấn. |
| Không có dữ liệu sau shutdown ngắn hạn | Sự kiện chưa ra khỏi bộ nhớ, lịch gửi chưa tới hoặc pipeline chưa hoàn tất. |

Nếu một hệ thống quan sát bị lỗi, không tự động coi đó là thất bại readiness nghiệp vụ. Cần chính sách health phù hợp khả năng phục vụ, đồng thời quan sát sự cố exporter bằng kênh thích hợp để tránh làm lan rộng sự cố.

## 11. Một tình huống lựa chọn thực tế

Giả sử `orders-api` chạy nhiều replica trong Kubernetes. Đội nền tảng đã có Datadog Agent trên các node, chỉ cấp quyền agent gửi dữ liệu ra ngoài và không muốn phân phối API key cho từng ứng dụng.

Trong điều kiện đó, tuyến StatsD với flavor Datadog là một phương án cần đánh giá: ứng dụng gửi tới listener được nền tảng cung cấp, còn agent giữ credentials và chuyển tiếp. Việc triển khai vẫn phải xác nhận địa chỉ agent, đường mạng, tag định danh nguồn và khả năng quan sát drop.

Nếu một môi trường khác chưa có agent nhưng đã cho phép ứng dụng gọi API và quản lý secret theo quy trình, tuyến Datadog HTTP có thể phù hợp hơn. Cùng backend, lựa chọn khác vì điều kiện hạ tầng khác.

Với một hệ thống tự quản lý InfluxDB, đội vận hành có thể chọn ghi trực tiếp nếu muốn cấu hình ít thành phần. Nếu đã có Telegraf làm điểm nhận và chuẩn hóa metrics, dùng StatsD tới Telegraf có thể hợp với mô hình sẵn có. Cần tính cả chi phí vận hành agent và trách nhiệm xử lý lỗi, không chỉ số dòng YAML của ứng dụng.

## 12. Tự kiểm tra cách hiểu

**Đã dùng Datadog Agent thì có bắt buộc thêm `micrometer-registry-datadog` không?**

Không. Nếu chọn đường DogStatsD, registry phía ứng dụng là StatsD với flavor phù hợp. Registry Datadog trực tiếp là một tuyến API khác.

**Có token InfluxDB v2 thì có thể dùng nguyên cấu hình `db` và password của ví dụ v1 không?**

Không nên. Cần thống nhất API, URI, đích ghi và phương thức xác thực. Các khái niệm org/bucket/token không phải tên khác của mọi thuộc tính v1.

**StatsD gửi UDP không báo lỗi thì có chắc metric đã nằm trên dashboard không?**

Không. Phải xác nhận agent nhận và parse được, output hoạt động, backend lưu dữ liệu và truy vấn chọn đúng phạm vi.

**Có cần expose mọi endpoint Actuator để bật các registry trong bài không?**

Không. Đường push không phụ thuộc việc công khai các endpoint quản trị. Chỉ expose endpoint có nhu cầu và có kiểm soát truy cập.

**Đổi registry có giữ nguyên mọi tên, đơn vị và công thức dashboard không?**

Không tự bảo đảm. Registry và backend có thể thay đổi cách chuẩn hóa tên, phân phối và ngữ nghĩa thời gian. Cần đối chiếu dữ liệu xuất thực tế trước khi chuyển dashboard.

**Vì sao nên ghi phép đo một lần qua registry được inject?**

Để giữ một hợp đồng instrumentation rõ ràng. Hạ tầng registry có thể phân phối tới nhiều đích; mã nghiệp vụ không cần nhân đôi thao tác ghi cho mỗi backend.

Khi lựa chọn Datadog, InfluxDB hoặc StatsD, hãy mô tả rõ receiver, giao thức, credentials, danh tính instance và bằng chứng nhận dữ liệu. Một registry được cấu hình đúng cần tạo thành đường quan sát có thể giải thích và chẩn đoán từ ứng dụng tới nơi lưu cuối cùng.