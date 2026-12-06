# Tích hợp micrometer-registry-prometheus và công bố endpoint prometheus

Spring Boot Actuator kết hợp với Micrometer cho phép ứng dụng công bố metrics theo định dạng mà Prometheus có thể thu thập. Việc tích hợp cần hoàn thành cả hai phía: ứng dụng có registry và endpoint đúng định dạng; Prometheus có cấu hình truy cập đúng endpoint đó.

Trong chương **Prometheus**, bài học này xây dựng luồng tích hợp cơ bản cho module Spring Boot Actuator: thêm dependency, công bố endpoint, kiểm tra dữ liệu, cấu hình scrape và xác định nguyên nhân khi chưa thấy metrics. Các ví dụ lấy một ứng dụng web dùng Spring Boot 3.5 làm mốc tham chiếu; với phiên bản khác, đối chiếu tài liệu tương ứng của dự án.

## 1. Hiểu luồng dữ liệu trước khi cấu hình

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm |
|---|---|
| Instrumentation | Ghi nhận số lượt, thời gian, trạng thái JVM hoặc giá trị nghiệp vụ |
| Micrometer `MeterRegistry` | Quản lý các meter trong ứng dụng |
| `micrometer-registry-prometheus` | Chuyển dữ liệu meter sang mô hình xuất cho Prometheus |
| Actuator endpoint `prometheus` | Cung cấp dữ liệu registry qua HTTP |
| Prometheus server | Chủ động lấy dữ liệu, lưu chuỗi thời gian và thực thi truy vấn |

```mermaid
sequenceDiagram
    participant User as Người dùng
    participant App as Ứng dụng Spring Boot
    participant Registry as Micrometer registry
    participant Prom as Prometheus
    User->>App: Gọi API nghiệp vụ
    App->>Registry: Ghi counter/timer và các meter
    Prom->>App: GET /actuator/prometheus
    App->>Registry: Đọc dữ liệu scrape
    Registry-->>App: Metrics theo định dạng Prometheus
    App-->>Prom: HTTP response
    Prom->>Prom: Lưu mẫu cùng thời điểm scrape
```

Đây là mô hình **pull**: Prometheus gửi yêu cầu đến ứng dụng. Trong tích hợp cơ bản, ứng dụng không cần biết địa chỉ Prometheus để đẩy dữ liệu tới đó. Thêm dependency cũng không tự cài đặt hoặc khởi động Prometheus server. Xem [Micrometer Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html).

Không dùng Pushgateway chỉ để thay thế cấu hình scrape cho một dịch vụ web hoạt động lâu dài. Các tác vụ ngắn hạn có vòng đời đặc biệt cần một thiết kế thu thập riêng.

## 2. Điều kiện của ví dụ

Ví dụ giả định:

- Dự án là ứng dụng web Spring MVC hoặc Spring WebFlux đang chạy được.
- Phiên bản Spring Boot được quản lý thống nhất bằng parent/BOM hoặc plugin tương ứng.
- Cổng HTTP ứng dụng là 8080.
- Không đặt context path hoặc đổi base path của Actuator.
- Khi thực hành cục bộ, có thể truy cập ứng dụng từ máy chạy Prometheus.

Nếu dự án chưa có web stack thì Actuator và registry không tự biến nó thành một HTTP server. Với dự án đã có Spring Web, không cần thêm lại dependency web chỉ để có endpoint metrics.

Luồng kiểm chứng gồm ba mốc độc lập:

1. Ứng dụng trả dữ liệu tại endpoint.
2. Prometheus scrape thành công.
3. Truy vấn thấy metric cần dùng.

Đi qua cả ba mốc giúp tránh nhầm “endpoint mở được trên máy cá nhân” với “hệ thống giám sát đã thu thập dữ liệu”.

## 3. Thêm dependency đúng cách

### 3.1. Maven

Trong dự án đã dùng dependency management của Spring Boot:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-prometheus</artifactId>
    </dependency>
</dependencies>
```

Nếu Actuator đã có thì chỉ bổ sung registry còn thiếu. Không cần tự khai báo phiên bản cho hai dependency này khi BOM của Boot đang quản lý chúng.

### 3.2. Gradle

Với dự án Gradle đã áp dụng cơ chế quản lý dependency của Boot:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'io.micrometer:micrometer-registry-prometheus'
}
```

Không ghép tùy tiện Spring Boot, Micrometer core và registry thuộc các thế hệ khác nhau. Lỗi tương thích có thể xuất hiện khi khởi động hoặc khi scrape, dù mã nghiệp vụ vẫn biên dịch.

Spring Boot tự cấu hình registry tương ứng khi tìm thấy implementation trên runtime classpath. Thông thường không cần tự tạo `PrometheusMeterRegistry` hoặc viết một controller gọi `scrape()`. Xem [cơ chế auto-configuration metrics của Spring Boot](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html).

### 3.3. Phân biệt registry hiện tại và simpleclient

Các phiên bản Micrometer hiện đại có hai artifact liên quan:

| Artifact | Hướng tích hợp |
|---|---|
| `micrometer-registry-prometheus` | Dòng Prometheus Java Client hiện tại |
| `micrometer-registry-prometheus-simpleclient` | Tích hợp client cũ phục vụ nhu cầu tương thích |

Bài này dùng artifact thứ nhất. Không thêm cả hai chỉ vì có cùng từ Prometheus. Khi nâng cấp từ hệ thống cũ, đối chiếu dependency tree, package import và định dạng xuất trước khi thay artifact.

## 4. Công bố endpoint qua HTTP

Cấu hình tối thiểu trong `application.yml`:

```yaml
spring:
  application:
    name: orders-service

server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    tags:
      application: orders-service
      environment: local
```

Các ý nghĩa cần phân biệt:

- `health,prometheus` là danh sách **ID endpoint**, không phải đường dẫn URL.
- Base path mặc định của Actuator là `/actuator`, nên URL ví dụ là `http://localhost:8080/actuator/prometheus`.
- Hai common tag application và environment được gắn vào meter, giúp nhận diện dữ liệu.
- Bật exposure không cấp quyền vượt qua cơ chế xác thực hoặc firewall.

Theo cấu hình mặc định, Prometheus endpoint phải được đưa vào danh sách expose trước khi truy cập qua HTTP. Registry và endpoint cũng phải thỏa điều kiện auto-configuration. Xem [Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

Không cần mở toàn bộ endpoint bằng `include: "*"` chỉ để lấy metrics. Các endpoint như env, configprops, loggers hoặc heapdump có mục đích và quyền truy cập riêng.

### Khi cấu hình nền đã tắt registry

Nếu dự án có cấu hình vô hiệu hóa các registry mặc định, cần kiểm tra cấu hình có hiệu lực và cho phép Prometheus theo chủ đích:

```yaml
management:
  prometheus:
    metrics:
      export:
        enabled: true
```

Thuộc tính này cho phép auto-configuration của registry; nó không thay thế `management.endpoints.web.exposure.include`. Ngược lại, exposure không thể tạo dữ liệu Prometheus nếu registry đã bị tắt hoặc dependency không có ở runtime.

Trong các phiên bản có cơ chế `management.endpoint.<id>.access`, endpoint còn có thể bị loại bởi chính sách access ở cấp riêng lẻ hoặc toàn cục. Khi điều tra lỗi, cần xem cả lớp này, không chỉ exposure.

## 5. Kiểm tra ứng dụng trước khi cấu hình Prometheus

Khởi động lại ứng dụng sau khi thay dependency và cấu hình. Dùng PowerShell:

```powershell
$response = Invoke-WebRequest -Uri 'http://localhost:8080/actuator/prometheus'
$response.StatusCode
$response.Headers['Content-Type']
$response.Content
```

Kết quả mong đợi:

- Mã HTTP thành công.
- Content-Type phù hợp với định dạng metrics được thương lượng.
- Body chứa các tên metric và giá trị số, không phải JSON nghiệp vụ hoặc trang đăng nhập.

Một phần dữ liệu có thể giống:

```text
# HELP jvm_memory_used_bytes The amount of used memory
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{application="orders-service",environment="local",area="heap",id="G1 Eden Space"} 3.145728E7
```

Đây là dữ liệu minh họa; tên memory pool, nhãn, giá trị và tập meter phụ thuộc JVM, registry và cấu hình ứng dụng.

Trong định dạng text:

- `HELP` mô tả metric.
- `TYPE` mô tả kiểu metric.
- Nội dung trong ngoặc nhọn là nhãn.
- Số phía cuối là giá trị quan sát của chuỗi đó.

Registry có thể cung cấp Prometheus text hoặc OpenMetrics qua cơ chế thương lượng nội dung. Không viết bộ phân tích dữ liệu bằng giả định rằng body luôn giống hệt một ảnh chụp mẫu. Xem [Exposition formats của Prometheus](https://prometheus.io/docs/instrumenting/exposition_formats/).

### Endpoint metrics khác endpoint prometheus

| Endpoint | Mục đích |
|---|---|
| `/actuator/metrics` | Chẩn đoán tên meter, measurements và tag trong ứng dụng |
| `/actuator/prometheus` | Xuất dữ liệu scrape cho Prometheus |

Prometheus server không scrape JSON của `/actuator/metrics` thay cho endpoint Prometheus. Cũng không bắt buộc expose endpoint metrics để endpoint Prometheus hoạt động.

Nếu muốn chẩn đoán bằng metrics endpoint trong môi trường được bảo vệ, bổ sung ID `metrics` vào exposure riêng cho nhu cầu đó.

## 6. Thêm một metric nghiệp vụ nhỏ để kiểm chứng

Metrics JVM thường có ngay khi ứng dụng chạy. Một counter nghiệp vụ giúp kiểm tra dữ liệu do chính luồng xử lý của ứng dụng tạo ra.

Đặt controller dưới package được component scan:

```java
package com.example.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PingController {

    private final Counter pingRequests;

    public PingController(MeterRegistry registry) {
        this.pingRequests = Counter.builder("demo.ping.requests")
                .description("Number of successful demo ping requests")
                .tag("result", "success")
                .register(registry);
    }

    @GetMapping("/api/ping")
    public Map<String, String> ping() {
        pingRequests.increment();
        return Map.of("message", "pong");
    }
}
```

Inject `MeterRegistry` do Spring quản lý giúp meter đi vào registry đã auto-configure. Nếu tự tạo một registry khác bằng `new` rồi chỉ ghi vào đó, dữ liệu có thể không xuất hiện ở endpoint đang kiểm tra.

Gọi API vài lần:

```powershell
1..10 | ForEach-Object {
    Invoke-RestMethod -Uri 'http://localhost:8080/api/ping'
}
```

Tìm metric trong body:

```powershell
$response = Invoke-WebRequest -Uri 'http://localhost:8080/actuator/prometheus'
$response.Content -split "\r?\n" |
    Select-String 'demo_ping_requests_total'
```

Ví dụ:

```text
demo_ping_requests_total{application="orders-service",environment="local",result="success"} 10.0
```

Nếu đã gọi trước đó hoặc có lưu lượng đồng thời, giá trị có thể lớn hơn 10. Counter thuộc tiến trình hiện tại và có thể trở về đầu sau khi khởi động lại.

Tên code `demo.ping.requests` được chuyển theo quy ước backend, ở ví dụ này là `demo_ping_requests_total`. Khi tìm cấu hình Micrometer, dùng tên gốc; khi truy vấn Prometheus, dùng tên thực sự được xuất.

Không đưa request ID, user ID hoặc nội dung thông báo vào tag. Mỗi tổ hợp giá trị nhãn có thể tạo một chuỗi thời gian mới.

## 7. Cấu hình Prometheus scrape endpoint

Giả sử Prometheus và ứng dụng đều chạy trực tiếp trên cùng máy, tạo `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: orders-service
    metrics_path: /actuator/prometheus
    scheme: http
    static_configs:
      - targets:
          - localhost:8080
```

Giải thích:

| Trường | Ý nghĩa |
|---|---|
| `scrape_interval` | Chu kỳ lấy dữ liệu |
| `scrape_timeout` | Thời gian tối đa cho một lần scrape, không lớn hơn interval |
| `job_name` | Nhóm target cùng mục đích giám sát |
| `metrics_path` | Đường dẫn endpoint |
| `scheme` | HTTP hay HTTPS |
| `targets` | Danh sách host:port mà Prometheus có thể truy cập |

Không đặt cả URL `http://localhost:8080/actuator/prometheus` vào trường targets. Scheme và đường dẫn được cấu hình ở các trường riêng. Xem [cấu hình scrape của Prometheus](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).

Nếu có công cụ Prometheus trên máy, có thể kiểm tra cú pháp trước khi sử dụng:

```powershell
.\promtool.exe check config .\prometheus.yml
```

Khởi động Prometheus bằng tệp cấu hình đã chọn, ví dụ trên Windows:

```powershell
.\prometheus.exe --config.file=.\prometheus.yml
```

Trong hệ thống đã vận hành, áp dụng thay đổi theo cơ chế reload hoặc triển khai của hệ thống đó. Chỉ sửa tệp trên ổ đĩa chưa chứng minh tiến trình đang chạy đã nạp cấu hình mới.

## 8. Chọn địa chỉ theo nơi Prometheus chạy

`localhost` được hiểu từ tiến trình gửi yêu cầu. Đây là nguồn lỗi phổ biến khi chuyển ví dụ cục bộ sang container.

| Vị trí Prometheus | Vị trí ứng dụng | Target cần xem xét |
|---|---|---|
| Chạy trực tiếp trên máy A | Cũng chạy trực tiếp trên A | `localhost:8080` |
| Container cùng Docker network | Container service tên `app` | `app:8080` |
| Máy B | Máy A | DNS/IP của A mà B truy cập được |
| Kubernetes | Pod ứng dụng | Service discovery hoặc cơ chế scrape được cluster quản lý |

Prometheus trong container sẽ gọi chính container đó nếu target là `localhost:8080`. Nó không tự hiểu đây là cổng của ứng dụng trên máy chủ.

Nếu ứng dụng chạy trên host còn Prometheus trong container, cần địa chỉ host theo môi trường Docker và cấu hình mạng thực tế; không giả định một tên đặc biệt có mặt trên mọi hệ điều hành.

Trong cùng Docker network, cấu hình có thể là:

```yaml
scrape_configs:
  - job_name: orders-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - app:8080
```

Từ máy phát triển mở được URL chưa đủ chứng minh container Prometheus mở được. Kiểm tra DNS, route, port và quyền truy cập từ đúng môi trường chạy Prometheus.

### Scrape từng instance

Prometheus nên nhận diện từng instance của ứng dụng. Một target trỏ vào load balancer có thể luân phiên trả metrics của các replica khác nhau, làm chuỗi counter thể hiện những bước nhảy hoặc reset khó hiểu.

Ví dụ hai instance tĩnh:

```yaml
scrape_configs:
  - job_name: orders-service
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - orders-1.internal:8080
          - orders-2.internal:8080
```

Trong môi trường động, dùng service discovery để quản lý target thay vì duy trì thủ công danh sách pod thay đổi liên tục.

## 9. Xác nhận Prometheus đã nhận dữ liệu

Sau khi Prometheus chạy và đã qua ít nhất một chu kỳ scrape, kiểm tra trang trạng thái target của giao diện Prometheus:

- Job đúng tên.
- Endpoint đúng scheme, host, port và đường dẫn.
- Trạng thái target thành công.
- Không có lỗi xác thực, timeout hoặc phân tích định dạng.

Sau đó truy vấn:

```promql
up{job="orders-service"}
```

`up = 1` nghĩa là lần scrape tương ứng thành công. Nó không bảo đảm nghiệp vụ thanh toán, cơ sở dữ liệu hoặc mọi dependency đang tốt. `up = 0` có thể do ứng dụng dừng, mạng lỗi, quyền truy cập sai hoặc dữ liệu scrape không hợp lệ.

Prometheus tự bổ sung các nhãn như job và instance cho dữ liệu được scrape. Vì vậy các nhãn này có thể xuất hiện trong truy vấn Prometheus dù không có trong body trả trực tiếp từ ứng dụng. Xem [Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/).

Truy vấn counter vừa tạo:

```promql
demo_ping_requests_total{job="orders-service"}
```

Quan sát tốc độ tăng:

```promql
rate(demo_ping_requests_total{job="orders-service"}[5m])
```

Nếu chỉ phát sinh mười lượt rồi ngừng, counter vẫn giữ tổng trong tiến trình nhưng tốc độ có thể giảm về 0 sau khi cửa sổ không còn lượt mới. Muốn xem tổng tốc độ của các replica:

```promql
sum(rate(demo_ping_requests_total{job="orders-service"}[5m]))
```

Cần đủ mẫu scrape để tính tốc độ. Truy vấn ngay sau khi khởi động có thể chưa cho kết quả có ý nghĩa. Dùng tốc độ theo cửa sổ cũng giúp xử lý reset của counter khi tiến trình khởi động lại.

## 10. Đổi cổng hoặc base path quản trị

Có thể tách cổng quản trị khỏi cổng nghiệp vụ:

```yaml
server:
  port: 8080

management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

Lúc này API nghiệp vụ ở 8080, endpoint metrics ví dụ ở:

```text
http://host:8081/actuator/prometheus
```

Target Prometheus phải đổi sang cổng 8081. Tách cổng tạo điều kiện áp dụng firewall hoặc policy riêng nhưng không tự tạo cơ chế xác thực.

Đổi base path:

```yaml
management:
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,prometheus
```

Khi không có context path khác, endpoint là `/manage/prometheus`; cần sửa `metrics_path` tương ứng. Với context path của servlet/reactive hoặc management server riêng, cách ghép đường dẫn còn phụ thuộc cấu hình đó. Xem [Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

Các đoạn YAML trong bài là những lựa chọn cấu hình cần hợp nhất vào một cây management, không phải các khối management trùng khóa được chép nối tiếp trong cùng tệp.

## 11. Bảo vệ endpoint mà vẫn scrape được

Metrics có thể chứa tên dịch vụ, tuyến API, tag nghiệp vụ và thông tin vận hành. Chọn rõ mô hình truy cập:

- Mạng giám sát nội bộ có firewall hoặc network policy.
- HTTPS và tài khoản máy hoặc cơ chế xác thực được tổ chức sử dụng.
- Cổng quản trị riêng với quy tắc ingress riêng.

Nếu Spring Security có mặt và ứng dụng không khai báo security chain riêng, Boot có cơ chế bảo vệ các Actuator endpoint ngoài health. Khi ứng dụng tự khai báo `SecurityFilterChain`, phải tự quản lý cả quy tắc Actuator và phần còn lại của ứng dụng; không giả định cấu hình mặc định vẫn che phủ phần chưa viết. Xem [Actuator Security](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.security).

Ví dụ cấu hình phía Prometheus khi hệ thống đã cung cấp endpoint HTTPS dùng Basic authentication:

```yaml
scrape_configs:
  - job_name: orders-service
    scheme: https
    metrics_path: /actuator/prometheus
    basic_auth:
      username: prometheus-reader
      password_file: /run/secrets/orders_metrics_password
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.crt
    static_configs:
      - targets:
          - orders.internal.example:8443
```

Đây là ví dụ thay cho cấu hình HTTP cục bộ. Các tệp được tham chiếu phải tồn tại trong môi trường Prometheus, có quyền đọc phù hợp, và chứng chỉ phải khớp hostname. Tài khoản cần quyền đọc metrics ở phía ứng dụng. Không ghi mật khẩu thật vào tài liệu hoặc commit.

Một phản hồi HTML đăng nhập với mã 200 vẫn không phải dữ liệu metrics hợp lệ. Prometheus cần phương thức xác thực phù hợp cho máy, không dựa vào phiên đăng nhập của trình duyệt.

GET endpoint Prometheus thông thường không đòi hỏi tắt CSRF toàn ứng dụng. Khi gặp 401 hoặc 403, trước hết kiểm tra danh tính và quyền được cấp.

## 12. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra tiếp theo |
|---|---|---|
| 404 tại endpoint | Thiếu dependency, chưa expose, sai path/cổng, access bị vô hiệu hóa | Xem classpath và cấu hình có hiệu lực |
| 401 | Prometheus chưa gửi thông tin xác thực hợp lệ | Đối chiếu tài khoản và cấu hình client |
| 403 | Danh tính không đủ quyền hoặc policy chặn | Xem rule security, proxy và network policy |
| Connection refused | Sai cổng, không có listener hoặc ứng dụng chưa chạy | Kiểm tra listener và target thực tế |
| Timeout | Không tới được mạng đích hoặc endpoint phản hồi chậm | Kiểm tra từ môi trường Prometheus |
| Trình duyệt được, Prometheus không được | Khác network namespace, DNS hoặc phiên xác thực | So sánh đường đi của hai client |
| Target thành công nhưng thiếu counter nghiệp vụ | Chưa có lượt gọi, ghi vào registry khác, bị filter | Tìm metric trực tiếp tại endpoint |
| Target lỗi định dạng | Proxy trả HTML/JSON hoặc Content-Type/body không phù hợp | Đọc response thô từ target |
| Truy vấn trống dù endpoint có metric | Bộ lọc nhãn sai, scrape chưa tới hoặc cấu hình chưa nạp | Bỏ bớt bộ lọc, xem target và thời gian mẫu |
| Chỉ có metrics một replica | Scrape một địa chỉ cân bằng tải hoặc discovery thiếu target | Kiểm tra danh sách instance |
| Tăng mạnh số series | Nhãn nhiều giá trị hoặc histogram quá rộng | Xem tag và cấu hình meter |

Không sửa bằng cách mở tất cả endpoint hoặc bỏ mọi lớp bảo mật. Khoanh vùng lỗi theo thứ tự dependency → registry → endpoint → đường mạng → scrape → truy vấn.

Nếu cần xem điều kiện auto-configuration, dùng cơ chế chẩn đoán được dự án cho phép. Không expose các endpoint cấu hình nhạy cảm công khai chỉ để tìm một lỗi metrics.

## 13. Tiêu chí hoàn thành và bài thực hành

Một tích hợp cơ bản hoàn thành khi:

1. Runtime có Actuator và đúng registry Prometheus.
2. Endpoint trả dữ liệu scrape tại URL đã xác định.
3. Một metric JVM hoặc hệ thống hiện diện.
4. Counter nghiệp vụ xuất hiện và tăng khi gọi API.
5. Prometheus nhận diện đúng từng target và scrape thành công.
6. Truy vấn theo job/instance tìm được metric nghiệp vụ.
7. Cấu hình mạng và quyền truy cập phù hợp môi trường triển khai.

Thực hành với ứng dụng ví dụ:

- Thêm dependency, expose health và prometheus.
- Gọi `/api/ping` mười lần rồi kiểm tra counter trực tiếp.
- Cấu hình một job Prometheus và tìm `up` cùng counter.
- Cố ý đổi sai metrics_path để quan sát lỗi target, sau đó sửa lại.
- Chuyển management port sang 8081 và cập nhật target.
- Nếu có hai instance, kiểm tra Prometheus tạo hai giá trị instance riêng trước khi tổng hợp.

Giải thích được các câu hỏi sau:

- Vì sao dependency có mặt nhưng URL vẫn có thể trả 404?
- Vì sao mở `/actuator/metrics` không thay thế cho Prometheus endpoint?
- Vì sao ứng dụng không cần biết địa chỉ Prometheus trong mô hình pull?
- Vì sao `localhost` trong container có thể trỏ sai nơi?
- Vì sao `up = 1` chưa chứng minh ứng dụng đáp ứng SLO nghiệp vụ?
- Vì sao không tự tạo registry riêng khi Boot đã quản lý registry?

Từ luồng tích hợp này, có thể tiếp tục xây dashboard, cảnh báo và phân bố độ trễ. Cơ sở của các bước đó là dữ liệu đi đúng từ meter trong ứng dụng tới từng chuỗi thời gian trên Prometheus, với danh tính instance và quyền truy cập rõ ràng.
