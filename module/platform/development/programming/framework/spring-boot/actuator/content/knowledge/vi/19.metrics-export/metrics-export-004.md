# Cấu hình xuất metrics qua OTLP

OTLP (OpenTelemetry Protocol) là giao thức trao đổi telemetry giữa ứng dụng, Collector và hệ thống quan sát. Với Spring Boot Actuator, có thể tiếp tục ghi metrics bằng Micrometer và dùng `micrometer-registry-otlp` để gửi dữ liệu tới một nơi nhận OTLP.

Trong chương **Xuất metrics**, bài học này thực hành luồng từ meter của ứng dụng tới OpenTelemetry Collector. Phạm vi là **metrics qua Micrometer OTLP registry**, dùng Spring Boot 3.5 làm mốc cấu hình. Xuất trace hoặc log qua OTLP là những luồng cấu hình riêng; bật metrics exporter không tự bật cả ba tín hiệu.

## 1. Chọn đúng luồng xuất dữ liệu

Luồng cơ bản:

```mermaid
flowchart LR
    A[HTTP và mã nghiệp vụ] --> M[Micrometer MeterRegistry]
    J[JVM và các binder] --> M
    M --> O[OtlpMeterRegistry]
    O -->|OTLP HTTP protobuf| C[OpenTelemetry Collector]
    C --> P[Processors]
    P --> B[Backend metrics]
```

Vai trò:

| Thành phần | Trách nhiệm |
|---|---|
| Actuator/Micrometer | Ghi và quản lý meter trong ứng dụng |
| OTLP registry | Chuyển dữ liệu meter sang OTLP và gửi theo chu kỳ |
| Collector receiver | Nhận dữ liệu qua giao thức đã cấu hình |
| Collector pipeline | Xử lý, bổ sung hoặc lọc dữ liệu rồi chuyển tiếp |
| Backend | Lưu trữ và cung cấp truy vấn, biểu đồ, cảnh báo |

Không bắt buộc luôn có Collector. Registry có thể gửi trực tiếp tới một backend tương thích, nhưng Collector thường hữu ích khi muốn tập trung chính sách mạng, xác thực, chuyển tiếp và xử lý telemetry.

Đây là một luồng **push** từ ứng dụng. Nó khác Prometheus scrape: hệ thống nhận không cần gọi vào endpoint Actuator để lấy từng lô dữ liệu. Công bố `/actuator/prometheus` cũng không tự cấu hình luồng OTLP.

## 2. Phân biệt Micrometer registry và OpenTelemetry SDK

Hai thiết kế đều có thể liên quan OTLP nhưng không dùng cùng một lớp cấu hình:

| Thiết kế | Nơi ghi metrics | Nơi xuất |
|---|---|---|
| Micrometer OTLP registry | Micrometer `Counter`, `Timer`, `Gauge` | `OtlpMeterRegistry` |
| OpenTelemetry metrics SDK/agent | OpenTelemetry instruments hoặc instrumentation của agent | Exporter của SDK/agent |

Bài học dùng thiết kế thứ nhất. Thông thường không cần tự tạo một OpenTelemetry SDK chỉ để Micrometer registry xuất metrics.

Nếu dự án đã có Java agent hoặc SDK xuất metrics, kiểm tra trước khi thêm registry. Cùng một tín hiệu được thu thập và gửi qua hai đường có thể tạo metric trùng, khác schema hoặc khác đơn vị. Sự có mặt của agent không chứng minh mọi thuộc tính `management.otlp.metrics.export.*` điều khiển agent đó.

## 3. Thêm dependency

Trong dự án Maven đã dùng dependency management của Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-otlp</artifactId>
</dependency>
```

Với Gradle đã được cấu hình quản lý dependency của Boot:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-registry-otlp'
}
```

Nếu Actuator đã có thì không thêm lại. Để Boot quản lý phiên bản Micrometer tương thích; không ghép tùy tiện core và registry thuộc các dòng khác nhau.

Boot có auto-configuration cho registry trên classpath. Cách tích hợp phổ biến là inject `MeterRegistry` do Spring quản lý, không tự tạo một registry độc lập rồi ghi metrics vào đó. Dependency và các lựa chọn của registry được mô tả trong [Micrometer OTLP](https://docs.micrometer.io/micrometer/reference/1.15/implementations/otlp.html).

## 4. Cấu hình Spring Boot tối thiểu

Một ứng dụng và Collector cùng chạy trực tiếp trên máy thực hành:

```yaml
spring:
  application:
    name: orders-service

management:
  otlp:
    metrics:
      export:
        enabled: true
        url: http://localhost:4318/v1/metrics
        step: 10s
        aggregation-temporality: cumulative
  opentelemetry:
    resource-attributes:
      "[service.name]": orders-service
      "[service.namespace]": learning
      "[service.instance.id]": orders-local-1
      "[deployment.environment.name]": local
```

Giải thích những quyết định của ví dụ:

- URL chỉ rõ nơi nhận **metrics**, có đường dẫn /v1/metrics.
- Step 10 giây giúp dễ quan sát trong phòng thực hành.
- Temporality được khai báo rõ để hai phía thống nhất cách hiểu giá trị cộng dồn.
- Resource mô tả nguồn phát dữ liệu và phân biệt instance.

Trong Spring Boot 3.5, exporter metrics nằm dưới `management.otlp.metrics.export`; resource attributes dùng `management.opentelemetry.resource-attributes`. Không chép nguyên một cấu hình OtlpConfig thuần Java sang YAML rồi giả định Boot có mọi thuộc tính cùng đường dẫn. Có thể đối chiếu [bộ chuyển cấu hình OTLP của Boot 3.5](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot-actuator-autoconfigure/src/main/java/org/springframework/boot/actuate/autoconfigure/metrics/export/otlp/OtlpMetricsPropertiesConfigAdapter.java).

Các đoạn YAML bổ sung trong bài cần hợp nhất vào cùng cây management. Không khai báo nhiều khóa management trùng cấp trong một tệp.

### Không cần expose một endpoint OTLP của Actuator

Ứng dụng gửi HTTP request đi tới Collector. Vì thế không cần thêm otlp vào exposure và không có yêu cầu tạo endpoint `/actuator/otlp` cho luồng này.

Có thể expose endpoint metrics để chẩn đoán meter trong môi trường được bảo vệ, nhưng nó không phải công tắc xuất OTLP. Phần metrics exporter của Boot hỗ trợ URL, headers và tùy biến sender; xem [Spring Boot: OTLP metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html#actuator.metrics.export.otlp).

## 5. Chọn đúng giao thức, cổng và đường dẫn

Sender mặc định của Micrometer OTLP gửi protobuf qua HTTP. Một Collector thường cấu hình OTLP/HTTP trên 4318 và OTLP/gRPC trên 4317. Hai transport không hoán đổi chỉ bằng cách đổi cổng.

| Đích | URL/cổng thường gặp | Điều cần thống nhất |
|---|---|---|
| OTLP/HTTP metrics | `http://collector:4318/v1/metrics` | HTTP POST, payload OTLP protobuf |
| OTLP/gRPC | `collector:4317` | Client phải thực sự hỗ trợ gRPC |
| Backend trực tiếp | URL do nhà cung cấp cấp | Path, auth, TLS và transport |

Không cấu hình URL HTTP tới cổng chỉ nhận gRPC rồi cho rằng lỗi nằm ở mật khẩu. Registry mặc định không tự chuyển sang gRPC từ tên cổng hoặc một thuộc tính protocol của OpenTelemetry SDK.

Micrometer có abstraction `OtlpMetricsSender` để tùy biến gửi; tự triển khai transport là công việc riêng, thường không cần cho tích hợp cơ bản. Xem [sender của Micrometer OTLP](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html#_customize_metrics_sender).

OTLP/HTTP dùng request theo quy ước của giao thức. Mở URL /v1/metrics bằng GET trong trình duyệt rồi nhận 404 hoặc 405 chưa đủ kết luận receiver không hoạt động; một request GET không phải phép thử xuất metrics hợp lệ. Xem [OTLP/HTTP specification](https://opentelemetry.io/docs/specs/otlp/#otlphttp).

### Localhost theo phía gửi

Nếu ứng dụng chạy trong container, localhost là container ứng dụng. Collector chạy trong container khác cùng network cần địa chỉ như:

```yaml
management:
  otlp:
    metrics:
      export:
        url: http://otel-collector:4318/v1/metrics
```

Tên otel-collector phải phân giải được từ ứng dụng. Việc máy phát triển gọi được cổng 4318 không chứng minh ứng dụng trong container cũng gọi được.

## 6. Collector thực hành để nhìn dữ liệu nhận được

Một cấu hình tối thiểu, chỉ dùng cục bộ:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 127.0.0.1:4318

processors:
  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Điểm quan trọng là component đã định nghĩa phải được nối vào `service.pipelines.metrics`. Receiver tồn tại trong tệp nhưng không nằm trong pipeline chưa tạo thành luồng xử lý dữ liệu.

Collector distribution phải có các component sử dụng trong cấu hình. Kiểm tra và khởi động bằng binary tương ứng, ví dụ:

```powershell
.\otelcol.exe validate --config=.\otel-collector.yml
.\otelcol.exe --config=.\otel-collector.yml
```

Đây là các lệnh minh họa chạy tuần tự; binary có thể mang tên otelcol-contrib hoặc tên khác tùy bản phân phối. Cấu trúc receiver/processor/exporter/pipeline được giải thích tại [Collector configuration](https://opentelemetry.io/docs/collector/configuration/).

Receiver đang bind loopback nên chỉ nhận client trong cùng network namespace. Nếu ứng dụng ở container hoặc máy khác, cần bind địa chỉ phù hợp, cấu hình route và giới hạn nguồn truy cập. Không sao chép cấu hình bind mọi interface vào môi trường công khai mà bỏ qua bảo vệ mạng.

Debug exporter hữu ích để xem tên metric, resource và datapoint trong phòng thực hành. Verbosity detailed có thể tạo nhiều log và lộ thuộc tính dữ liệu; giảm hoặc bỏ nó khi chuyển sang luồng vận hành. Xem [Debug Exporter](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/debugexporter/README.md).

## 7. Tạo một meter để xác minh end-to-end

Một meter riêng giúp xác định dữ liệu của bài thực hành giữa nhiều metrics JVM.

Đặt component trong package được Spring scan:

```java
package com.example.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {

    private final Counter accepted;

    public OrderMetrics(MeterRegistry registry) {
        this.accepted = Counter.builder("demo.orders.accepted")
                .description("Number of accepted demo orders")
                .tag("channel", "web")
                .register(registry);
    }

    public void recordAccepted() {
        accepted.increment();
    }
}
```

Gọi recordAccepted từ luồng nghiệp vụ mỗi khi một sự kiện phù hợp thực sự hoàn tất. Không đếm ngay khi bắt đầu nếu tên metric muốn nói “đã được chấp nhận” nhưng thao tác có thể thất bại sau đó.

Ví dụ controller dành cho thực hành:

```java
package com.example.orders;

import java.util.Map;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DemoOrderController {

    private final OrderMetrics metrics;

    public DemoOrderController(OrderMetrics metrics) {
        this.metrics = metrics;
    }

    @PostMapping("/demo/orders")
    public Map<String, String> accept() {
        metrics.recordAccepted();
        return Map.of("status", "accepted");
    }
}
```

Nếu ứng dụng có Spring Security, dùng quyền và cơ chế request phù hợp của môi trường. Không tắt CSRF toàn ứng dụng chỉ để chép một ví dụ POST.

Sau một số lượt gọi, chờ qua ít nhất một chu kỳ export và thời gian batch của Collector. Trong log debug, tìm:

- Resource service.name là orders-service.
- Instance là orders-local-1.
- Metric tương ứng demo.orders.accepted.
- Thuộc tính channel=web.
- Loại datapoint, temporality, timestamp và giá trị.

Không tìm theo tên Prometheus demo_orders_accepted_total một cách máy móc. Tên xuất, hậu tố và đơn vị có thể khác theo backend hoặc các bước chuyển đổi.

## 8. Resource attributes và tag của meter

Resource mô tả **nguồn tạo telemetry**. Tag của meter mô tả **chiều phân loại của phép đo**.

| Dữ liệu | Ví dụ | Vị trí hợp lý |
|---|---|---|
| Tên dịch vụ | orders-service | Resource service.name |
| Instance | orders-2 | Resource service.instance.id |
| Môi trường | staging | Resource môi trường hoặc chính sách chung |
| Kết quả nghiệp vụ | accepted/rejected | Tag outcome |
| Phương thức xử lý | web/batch | Tag channel |
| Request ID | Giá trị mới mỗi yêu cầu | Log/trace, tránh dùng làm chiều metrics |

Resource không làm cardinality biến mất. Nếu instance ID thay đổi với mỗi lần export, nguồn dữ liệu vẫn trở nên không ổn định. Danh tính instance nên ổn định trong vòng đời tiến trình và đủ phân biệt những tiến trình đồng thời.

Không gắn user ID, token hoặc nội dung payload làm resource hoặc tag. Ngoài chi phí, các thuộc tính này được gửi ra ngoài ứng dụng.

Collector có thể thêm metadata của môi trường. Cần thống nhất nguồn nào sở hữu từng thuộc tính, tránh ứng dụng nói environment=local trong khi backend đang nhận ở production. Ý nghĩa resource được mô tả tại [OpenTelemetry Resources](https://opentelemetry.io/docs/concepts/resources/).

## 9. Chu kỳ export, timeout và batch

Các thuộc tính thường dùng ở Boot 3.5:

```yaml
management:
  otlp:
    metrics:
      export:
        enabled: true
        url: http://otel-collector:4318/v1/metrics
        step: 30s
        connect-timeout: 2s
        read-timeout: 5s
        batch-size: 1000
        aggregation-temporality: cumulative
```

| Thuộc tính | Quyết định |
|---|---|
| step | Tần suất xuất; cân bằng độ mới với tải gửi/nhận |
| connect-timeout | Giới hạn chờ thiết lập kết nối |
| read-timeout | Giới hạn chờ đọc phản hồi |
| batch-size | Giới hạn số lượng theo đơn vị batching mà registry hỗ trợ |
| aggregation-temporality | Cách hiểu giá trị cộng dồn hoặc theo khoảng |

Đối chiếu ý nghĩa chính xác của batch-size trong registry đang dùng; nó không phải kích thước byte cố định của một HTTP request. Histogram nhiều bucket hoặc meter nhiều tag có thể tạo payload lớn dù số meter không quá cao.

Cấu hình export 30 giây không có nghĩa dashboard chắc chắn cập nhật sau đúng 30 giây. Còn có lịch publish, batch ở Collector, chuyển tiếp, lập chỉ mục và độ trễ truy vấn.

Thuộc tính hỗ trợ phụ thuộc phiên bản Boot/Micrometer. Không sao chép các tùy chọn mới như compression từ tài liệu Micrometer mới nhất nếu bản Boot đang dùng chưa bind tùy chọn đó. Xem [phụ lục thuộc tính OTLP của Spring Boot 3.5](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

## 10. Cumulative và delta phải thống nhất với backend

Temporality cho biết một giá trị tổng đại diện cho khoảng thời gian nào.

Ví dụ có các tổng lũy kế 10, 25, 40 ở ba mốc:

| Cách biểu diễn | Các giá trị minh họa |
|---|---|
| Cumulative | 10, 25, 40 kể từ một điểm bắt đầu phù hợp |
| Delta | 10, 15, 15 theo từng khoảng kế tiếp |

Đây là mô hình minh họa, không phải số bảo đảm cho mọi thời điểm xuất của registry.

Nếu backend đọc cumulative như delta, phép cộng lại có thể đếm trùng. Nếu đọc delta như cumulative, có thể tính tốc độ hoặc reset sai. Pipeline có thể chuyển đổi temporality, nhưng việc chuyển đổi cần cấu hình và trạng thái thích hợp; không giả định mọi Collector tự làm việc đó.

Với delta, mất một khoảng dữ liệu có thể làm mất lượng tăng của khoảng ấy nếu không có cơ chế truyền lại phù hợp. Với cumulative, một bản sau có thể giữ tổng qua khoảng gián đoạn khi tiến trình vẫn sống, nhưng không khôi phục chi tiết thời gian và không giải quyết mọi trường hợp reset.

Phải kiểm tra yêu cầu của backend và xác nhận temporality trong datapoint nhận được. OpenTelemetry định nghĩa các mô hình thời gian và reset trong [Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/#temporality).

## 11. Xuất phân bố thời gian

Có thể tiếp tục cấu hình Timer qua các thuộc tính phân bố của Boot:

```yaml
management:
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

Với luồng OTLP, kiểm tra backend hỗ trợ loại histogram mà registry xuất. Các thế hệ Micrometer có thể hỗ trợ explicit bucket histogram và exponential histogram theo cấu hình. Chỉ bật một tùy chọn exporter không bảo đảm dashboard hiện tại đã truy vấn đúng mô hình dữ liệu mới.

Client-side percentile không phải cách tổng hợp percentile toàn dịch vụ. Nếu cần p95 chung nhiều instance, backend phải có dữ liệu phân bố phù hợp để tổng hợp.

Cũng kiểm tra đơn vị datapoint. Không lấy ngưỡng 0,25 của PromQL tính bằng giây rồi áp vào một trường OTLP đang mang đơn vị ms mà không chuyển đổi.

Histogram làm tăng dữ liệu và chi phí theo số bucket và tổ hợp tag. Các cận slo biểu diễn mục tiêu đo lường, không phải timeout và không tự điều chỉnh health/readiness của ứng dụng.

## 12. Thêm xác thực và TLS

Trong môi trường nhận có Bearer token:

```yaml
management:
  otlp:
    metrics:
      export:
        url: https://telemetry.internal.example/v1/metrics
        headers:
          Authorization: "Bearer __OTLP_TOKEN_FROM_SECRET_STORE__"
```

Chuỗi __OTLP_TOKEN_FROM_SECRET_STORE__ là vị trí minh họa, phải được cơ chế secret của môi trường cung cấp trước khi chạy. Không commit token thật. Chỉ thêm header khi phía nhận đã cấu hình chấp nhận danh tính và quyền tương ứng.

TLS và authentication là hai việc riêng:

- HTTPS cần server certificate hợp lệ và được client tin cậy.
- Header cần đúng định dạng mà Collector/proxy/backend yêu cầu.
- Danh tính hợp lệ còn cần quyền gửi metrics.
- Endpoint trong container hoặc cluster phải có đường mạng tới được.

Micrometer gửi đi bằng HTTP client của sender đang dùng. Cấu hình trust, proxy hoặc mTLS cần theo cơ chế client đó hỗ trợ; không giả định một thuộc tính TLS dành cho tracing exporter tự áp dụng cho metrics registry.

Boot cho phép cung cấp bean OtlpMetricsSender để tùy biến sender khi cần. Chỉ dùng khi yêu cầu vượt cấu hình sẵn có, và xác minh hành vi gửi sau khi thay sender. Cơ chế lựa chọn sender có trong [OTLP auto-configuration của Boot](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot-actuator-autoconfigure/src/main/java/org/springframework/boot/actuate/autoconfigure/metrics/export/otlp/OtlpMetricsExportAutoConfiguration.java).

Không dùng bỏ xác minh chứng chỉ làm giải pháp vận hành cho lỗi CA hoặc hostname. Sửa trust và danh tính đúng ở cả hai phía.

## 13. Đưa dữ liệu từ Collector sang backend

Debug exporter chỉ chứng minh dữ liệu đã đi tới pipeline thực hành; nó không lưu metrics thành một hệ thống truy vấn dài hạn.

Khi chuyển sang backend:

1. Chọn exporter có mặt trong Collector distribution.
2. Đọc endpoint và phương thức authentication backend yêu cầu.
3. Nối exporter vào metrics pipeline.
4. Xác nhận Collector gửi thành công.
5. Truy vấn bằng resource, tên metric, thời gian và đơn vị đúng.

Cấu hình exporter Collector có schema riêng. Không sao chép trực tiếp management.otlp.metrics.export.url thành một trường cùng tên trong Collector. Một exporter có thể nhận endpoint gốc rồi ghép path, exporter khác có tùy chọn signal-specific; đối chiếu component đúng phiên bản.

Cũng không gửi lặp cùng metric vào cùng kho qua hai đường rồi cộng cả hai. Nếu muốn dual export để so sánh, gắn danh tính pipeline có chủ đích và chọn bộ lọc truy vấn rõ ràng.

Collector nhận thành công chưa đảm bảo backend đã chấp nhận mọi datapoint. Cần theo dõi cả đoạn ứng dụng → Collector và Collector → backend.

## 14. Kiểm chứng theo bốn lớp

### Lớp 1: meter có được ghi không?

Tạo sự kiện kiểm soát được và xem count/timer trong ứng dụng. Nếu cần endpoint metrics, expose có giới hạn trong môi trường được bảo vệ. Meter chưa được ghi hoặc ghi vào registry khác không thể được sửa bằng cách đổi endpoint Collector.

### Lớp 2: ứng dụng có gửi không?

Đợi quá một chu kỳ step. Xem log registry với phạm vi logger phù hợp, tránh bật debug toàn ứng dụng kéo dài. Tìm lỗi kết nối, timeout, mã HTTP hoặc lỗi serialize.

Không suy ra export thành công chỉ từ việc ứng dụng khởi động. Scheduler có thể chỉ gửi sau đó, và lần gửi đầu có thể thất bại.

### Lớp 3: Collector có nhận và xử lý không?

Dùng debug exporter tạm thời và telemetry nội bộ Collector để xác nhận metric thực hành. Đối chiếu resource và timestamp để tránh nhìn nhầm dữ liệu cũ hoặc nguồn khác.

### Lớp 4: backend có dữ liệu truy vấn không?

Tìm metric theo tên thực tế, khoảng thời gian đủ dài, service/instance đúng và tài khoản đúng tenant. Nếu Collector đã nhận nhưng backend chưa thấy, tập trung điều tra exporter sau Collector, policy, transform và indexing.

Quy trình khoanh vùng có thể tham khảo [Collector troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/).

## 15. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân cần xem xét | Cách khoanh vùng |
|---|---|---|
| Connection refused | Receiver chưa chạy, sai cổng hoặc bind loopback | Kiểm tra listener từ môi trường ứng dụng |
| Timeout | Mạng, proxy hoặc phía nhận chậm | Xem route, timeout và tải hai phía |
| 404 | Sai URL/path hoặc proxy rewrite | Đối chiếu endpoint metrics đầy đủ |
| 405 khi thử trình duyệt | Dùng GET tới nơi nhận POST | Thử bằng exporter và đọc log nhận |
| Lỗi giao thức | HTTP gửi vào cổng gRPC hoặc ngược lại | Xác nhận transport thực tế |
| 401/403 | Header, token hoặc quyền không phù hợp | Đối chiếu policy receiver/proxy/backend |
| Lỗi certificate | CA, hostname hoặc trust của sender | Kiểm tra chuỗi chứng chỉ và client |
| Collector không log metric | Receiver chưa nối metrics pipeline | Xem cấu hình service.pipelines |
| Debug thấy nhưng backend không thấy | Lỗi đoạn chuyển tiếp | Xem exporter Collector và tenant backend |
| Chưa có dữ liệu ngay khi start | Chưa qua step, batch hoặc indexing | Đợi đủ chu kỳ và tạo sự kiện rõ ràng |
| Dịch vụ bị gộp thành unknown_service | Thiếu hoặc sai resource | Xem resource thực nhận |
| Giá trị tăng bất thường | Trùng pipeline, temporality hoặc đơn vị sai | Kiểm tra danh tính, loại datapoint và đường xuất |
| Đổi thuộc tính nhưng không có tác dụng | Dùng sai phiên bản hoặc sai exporter | Đối chiếu cấu hình Boot/Micrometer/agent |
| Ứng dụng tắt trước khi xuất | Vòng đời ngắn, shutdown cưỡng bức | Kiểm tra lịch publish và cơ chế shutdown |

Metrics exporter không nên được xem là hàng đợi bền vững bảo đảm không mất sự kiện. Hành vi retry, buffering và flush phụ thuộc sender, registry, Collector và cách tiến trình kết thúc. Cần thử nghiệm tình huống đích ngừng nhận và phục hồi thay vì giả định tự động gửi bù mọi dữ liệu.

## 16. Tác động tới vận hành ứng dụng

Đường telemetry hỏng không nhất thiết khiến nghiệp vụ hỏng. Không tự đưa lỗi gửi metrics vào readiness rồi loại toàn bộ replica khi Collector gặp sự cố, trừ khi có lý do nghiệp vụ cụ thể và đã thiết kế tránh lỗi lan truyền.

Ngược lại, bỏ qua lỗi exporter hoàn toàn sẽ làm mất khả năng quan sát đúng lúc cần nhất. Cần có theo dõi đường thu thập, log giới hạn tần suất và cảnh báo ở nền tảng giám sát.

Các lựa chọn nên được đánh giá:

- Step có đủ mới cho cảnh báo không?
- Payload và số tổ hợp tag có trong ngân sách không?
- Mất Collector 5 phút gây tác động gì?
- Khởi động lại hoặc shutdown cưỡng bức làm mất khoảng nào?
- Dữ liệu có chứa thuộc tính cần loại bỏ trước khi ra ngoài ứng dụng không?
- Các replica có resource riêng nhưng vẫn tổng hợp được theo service không?

Không dùng metrics thay sổ giao dịch hoặc audit trail khi cần số đếm nghiệp vụ chính xác, bền vững.

## 17. Bài thực hành và tiêu chí hoàn thành

Thực hiện trong môi trường kiểm thử:

1. Thêm Actuator và micrometer-registry-otlp.
2. Cấu hình URL OTLP/HTTP, step và resource rõ ràng.
3. Khởi động Collector với metrics pipeline và debug exporter.
4. Ghi mười sự kiện demo.orders.accepted.
5. Xác nhận metric, resource, tag và temporality trong dữ liệu nhận.
6. Đổi URL sang một cổng không lắng nghe, quan sát lỗi gửi.
7. Phục hồi URL, xem thời điểm dữ liệu xuất hiện lại và giới hạn của việc gửi bù.
8. Nếu có backend, thay debug bằng exporter phù hợp và truy vấn metric.
9. Với hai instance, xác nhận resource phân biệt được nguồn và bộ lọc service gom đúng tập.

Tích hợp hoàn thành khi chứng minh được cả meter đã ghi, registry đã gửi, Collector đã nhận và backend đã lưu/truy vấn được nếu backend thuộc phạm vi thực hành.

Cần trả lời được:

- Vì sao OTLP metrics không yêu cầu expose /actuator/otlp?
- Vì sao đổi cổng 4318 sang 4317 chưa tạo một client gRPC?
- Vì sao resource khác với tag của từng meter?
- Vì sao cấu hình metrics không tự bật tracing?
- Vì sao backend phải hiểu đúng cumulative hoặc delta?
- Vì sao debug exporter thấy dữ liệu chưa đủ kết luận backend đã nhận?
- Khi Collector ngừng hoạt động, ứng dụng còn phục vụ nghiệp vụ thế nào và dữ liệu nào có thể bị mất?

Một luồng OTLP đáng tin cậy cần đồng bộ dependency, transport, resource, temporality, quyền truy cập và pipeline nhận. Kiểm chứng từng đoạn giúp metrics từ Spring Boot Actuator trở thành dữ liệu vận hành có thể giải thích được, thay vì chỉ là một cấu hình exporter đã được bật.
