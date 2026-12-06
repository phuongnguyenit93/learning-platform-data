# Công bố endpoint /actuator/prometheus và kiểm soát khả năng truy cập

## 1. Mục tiêu: cho Prometheus đọc metric mà không mở rộng bề mặt tấn công

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, ứng dụng Java/Spring Boot không chỉ cần ghi log mà còn cần công bố các phép đo phục vụ theo dõi lưu lượng, độ trễ, lỗi, JVM và tài nguyên tiến trình. **Spring Boot Actuator** kết hợp **Micrometer Prometheus registry** để cung cấp endpoint scrape theo mô hình *pull*, thông thường tại:

```text
GET http://<host>:<port>/actuator/prometheus
```

Endpoint trả dữ liệu theo định dạng Prometheus/OpenMetrics phù hợp với registry và giao thức thương lượng nội dung. Prometheus gọi HTTP GET theo `scrape_interval`, ghi mẫu vào TSDB; từ đó PromQL, recording/alerting rules và Grafana đọc được metrics.

**Công bố endpoint không đồng nghĩa phải cho mọi người trên Internet truy cập.** Đường metrics có thể làm lộ tên service, phiên bản runtime, JVM memory pools, nhãn tuyến HTTP, trạng thái kết nối và thông tin hạ tầng. Cách triển khai đúng phải cân bằng hai mục tiêu:

- **Tính sẵn sàng quan sát:** Prometheus hoặc collector được phép scrape endpoint ổn định, có nhãn và tần suất phù hợp.
- **Bảo mật:** người ngoài vùng quản trị không thể tùy ý đọc Actuator; các endpoint nhạy cảm như `env`, `beans`, `heapdump` hoặc `loggers` không bị expose vì cấu hình quá rộng.

```mermaid
flowchart LR
    U["Request nghiệp vụ"] --> A["Spring Boot app :8080"]
    A --> M["Micrometer MeterRegistry<br/>JVM / HTTP / custom"]
    M --> E["Actuator /actuator/prometheus<br/>management port"]
    P["Prometheus"] -->|"GET + xác thực/TLS"| E
    E -->|"scrape response"| P
    P --> T[("Local TSDB")]
    T --> Q["PromQL / rules / Grafana"]
    FW["Private network / firewall / auth"] -. "Kiểm soát truy cập" .-> E
```

Đường dữ liệu trong sơ đồ là **Prometheus chủ động scrape**; ứng dụng không mặc định đẩy dữ liệu vào server Prometheus qua endpoint `/actuator/prometheus`.

Sau bài học, người đọc có thể tự cài dependencies, cấu hình exposure, kiểm soát mạng và Spring Security, thiết lập scrape job, kiểm tra mã HTTP 200/401/403/404, theo dõi `up` và kiểm soát cardinality của các metrics được công bố.

## 2. Ba lớp khác nhau: có endpoint, expose endpoint và cho phép truy cập

Không phải cứ cài Actuator là URL `/actuator/prometheus` trả HTTP 200.

| Lớp | Câu hỏi | Cấu hình/điều kiện |
| --- | --- | --- |
| **Tạo endpoint** | Ứng dụng có khả năng xuất Prometheus metrics không? | Có `spring-boot-starter-actuator` và `micrometer-registry-prometheus`, auto-configuration hoạt động |
| **Quyền truy cập cấp Actuator** | Endpoint được cho phép về mặt quản trị không? | `management.endpoint.prometheus.access` hoặc chính sách endpoint access ở các bản Boot có hỗ trợ |
| **HTTP exposure** | Endpoint có ánh xạ ra web không? | `management.endpoints.web.exposure.include` chứa `prometheus`, không bị exclude |
| **HTTP security** | Caller có được đọc URL không? | Spring Security, reverse proxy, API gateway, HTTP Basic hoặc cơ chế xác thực phù hợp |
| **Network reachability** | Prometheus có kết nối được host/port không? | Firewall, ACL, Kubernetes NetworkPolicy, DNS, TLS, route và port |

**Chỉ một lớp sai cũng đủ làm scrape thất bại.** Ví dụ endpoint có trong application context nhưng không được expose sẽ không có URL HTTP; ngược lại, expose đúng nhưng Spring Security chặn sẽ trả 401/403.

Spring Boot 3.5 và 4.x có cấu hình **endpoint access** riêng với các mức như `none`, `read-only` và `unrestricted`. Các bản Boot 3.x cũ hơn có thể khác về cấu hình này; phải đối chiếu tài liệu **đúng phiên bản** trước khi copy thiết lập access. HTTP exposure và authentication luôn là **hai vấn đề riêng**.

## 3. Dependencies: Actuator và Micrometer Prometheus registry

Giả sử dự án Spring Boot dạng **Spring MVC**, đã có ứng dụng chạy trên cổng 8080 và sử dụng dependency management của Spring Boot BOM/parent hoặc plugin tương ứng.

### Maven (phần `pom.xml`)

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
    </dependency>
</dependencies>
```

### Gradle (Groovy DSL, phần `dependencies`)

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Không tự gắn các số phiên bản Micrometer khác với BOM nếu không có lý do kiểm thử. Dependency `spring-boot-starter-actuator` cung cấp hệ thống endpoint và auto-configuration; `micrometer-registry-prometheus` cung cấp khả năng chuyển các meter thành định dạng Prometheus scrape. Chỉ cài Actuator mà quên registry là nguyên nhân phổ biến khiến `prometheus` endpoint không xuất hiện.

**Spring Boot 4.x:** thành phần và package của một số starter/autoconfigure API có thể thay đổi so với ví dụ mã Java 3.x. Cần kiểm tra dependency tree và tài liệu của nhánh đang sử dụng; không sao chép import nội bộ từ một major version khác.

### Metric nào được tạo sẵn?

Tùy các auto-configuration, thư viện và workload, Actuator/Micrometer có thể xuất:

- JVM memory/GC/threads, ví dụ `jvm_memory_used_bytes`.
- CPU và thông tin tiến trình, ví dụ `process_cpu_usage`.
- HTTP server request count/duration, thường dựa trên meter `http.server.requests`.
- Các meter bổ sung nếu có datasource, cache, executor, HTTP client hoặc instrumentation tùy chọn.

**Tên trong Java và tên Prometheus có thể khác** do chuẩn hóa dấu chấm thành dấu gạch dưới, thêm đơn vị hoặc hậu tố. Ví dụ meter `http.server.requests` thường tạo các series bắt đầu bằng `http_server_requests_seconds_...`; hãy kiểm tra thực tế ở `/actuator/prometheus` thay vì giả định chính xác mọi tên/label trên mọi phiên bản.

## 4. Cấu hình `application.yml` tối thiểu

Để giữ phạm vi nhỏ, chỉ mở HTTP endpoints `health` và `prometheus`:

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  endpoint:
    health:
      show-details: never
```

Khi không cấu hình cổng quản trị riêng, cả request nghiệp vụ và Actuator dùng cổng 8080; endpoint thường có dạng `http://localhost:8080/actuator/prometheus`.

**Vì sao không dùng `include: "*"`?** Theo mặc định, chỉ một số endpoint như `health` được expose qua HTTP. Cú pháp `"*"` có thể làm lộ cả các endpoint rất nhạy cảm nếu không có lớp bảo vệ phù hợp. Dù Actuator có cơ chế access, nên áp dụng **tối thiểu hóa bề mặt HTTP** ngay từ cấu hình.

### Cấu hình “opt-in” endpoint access trên Boot có hỗ trợ

Với nhánh Spring Boot hỗ trợ `management.endpoints.access.default`:

```yaml
management:
  endpoints:
    access:
      default: none
    web:
      exposure:
        include: "health,prometheus"
  endpoint:
    health:
      access: read-only
      show-details: never
    prometheus:
      access: read-only
```

Thiết lập này có hai tầng: chỉ cho phép truy cập cấp Actuator với hai endpoint đọc; đồng thời chỉ expose chúng qua HTTP. Nếu endpoint bị đặt `access: none`, nó có thể bị loại khỏi application context và **không thể được “mở lại” chỉ bằng web exposure**.

Hãy dùng **một trong hai mẫu cấu hình** theo phiên bản/chính sách: mẫu tối thiểu phù hợp rộng hơn; mẫu access mặc định `none` dành cho các bản hỗ trợ. Không copy nguyên hai khối `management` vào cùng một YAML rồi kỳ vọng chúng tự hợp nhất.

### Đổi base path có làm URL thay đổi?

```yaml
management:
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: "health,prometheus"
```

Với cấu hình này, URL thường là `/manage/prometheus`, **không còn `/actuator/prometheus`**. Nếu đồng thời có servlet context path hoặc management server base path, phải xét cách Spring Boot kết hợp chúng theo phiên bản. Một URL 404 chưa chắc là endpoint không tồn tại: có thể đã được **remap path**.

## 5. Chạy và xác minh endpoint khi chưa thêm Spring Security

Giả sử ứng dụng demo đã khởi động với dependencies và `application.yml` tối thiểu. Trên máy có thể truy cập app:

```bash
curl -i http://127.0.0.1:8080/actuator/health
curl -i http://127.0.0.1:8080/actuator/prometheus
```

Quan sát:

1. `/actuator/health` thường trả JSON với trạng thái `UP` nếu ứng dụng healthy.
2. `/actuator/prometheus` trả một **văn bản metrics**, có các dòng `# HELP`, `# TYPE` và samples dạng `jvm_*`, `process_*`... tùy registry, phiên bản và phép đo đã được đăng ký.
3. Header `Content-Type` phải thể hiện định dạng exposition phù hợp; không tự viết controller trả một chuỗi bất kỳ dưới đường dẫn giống Prometheus.

Kết quả HTTP 200 trên máy phát triển **chưa chứng minh Prometheus từ mạng khác truy cập được**. Cần xác minh từ chính môi trường mà Prometheus chạy.

### Một đoạn exposition minh họa

```text
# HELP demo_orders_created_total Total number of created orders
# TYPE demo_orders_created_total counter
demo_orders_created_total{result="success"} 12.0

# HELP jvm_memory_used_bytes The amount of used memory
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{area="heap",id="G1 Eden Space"} 10485760.0
```

Tên help, dấu thập phân và bộ nhãn có thể khác theo Micrometer registry/client/phiên bản. Ví dụ chỉ nhằm chỉ ra cấu trúc, không thay thế việc đọc `/actuator/prometheus` thật.

### Spring Security có sẵn thì sao?

Nếu dependency Spring Security đang trên classpath, **trạng thái HTTP mặc định khác**. Khi **không** có `SecurityFilterChain` tùy chỉnh, Spring Boot thường bảo vệ các Actuator endpoints ngoài health. Nếu ứng dụng **đã** khai báo bất kỳ `SecurityFilterChain` nào, Spring Boot thường **nhường quyền kiểm soát bảo mật Actuator cho cấu hình người phát triển**.

Do đó, không viết tài liệu vận hành kiểu “cài Actuator là metrics công khai” hoặc “có Spring Security thì metrics tự động luôn được khóa”. Phải kiểm tra toàn bộ cấu hình security thực tế.

## 6. Tách cổng quản trị khỏi cổng ứng dụng

Với hệ thống nhiều API hoặc Kubernetes, dùng **management port riêng** giúp hạn chế đường truy cập Actuator, phân biệt routing, firewall và chính sách mạng.

Ví dụ:

```yaml
server:
  port: 8080

management:
  server:
    port: 9091
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
```

Khi cấu hình như vậy:

| Endpoint | Địa chỉ giả định |
| --- | --- |
| API nghiệp vụ | `http://orders-api:8080/orders` |
| Actuator health | `http://orders-api:9091/actuator/health` |
| Prometheus scrape | `http://orders-api:9091/actuator/prometheus` |

Đây là **hai HTTP listener khác nhau**. Phải cấu hình Docker publish/service ports, reverse proxy, firewall hoặc Kubernetes Service/NetworkPolicy phù hợp; chỉ thêm `management.server.port` không có nghĩa Prometheus ở cluster khác tự kết nối được.

### Binding địa chỉ quản trị

Khi port quản trị khác port chính, Spring Boot cho phép giới hạn địa chỉ lắng nghe bằng `management.server.address`:

```yaml
management:
  server:
    port: 9091
    address: 127.0.0.1
```

**Trên máy Linux chạy Prometheus cùng host/network namespace**, binding loopback có thể phù hợp. **Trong container Docker/Kubernetes**, `127.0.0.1` là loopback của **chính container/pod tương ứng**; Prometheus từ container/pod khác có thể **không thể scrape**. Trong trường hợp đó, bind tới địa chỉ nội bộ phù hợp và dùng NetworkPolicy/firewall để giới hạn **nguồn truy cập**.

Nếu dùng management port riêng, đường đi của `management.endpoints.web.base-path` tương đối với `management.server.base-path`; khi cùng port, nó thường tương đối với `server.servlet.context-path`. **Đừng đoán URL** khi ứng dụng đã có servlet context path, reverse proxy prefix hoặc actuator path mapping.

### Tách cổng không đồng nghĩa tự bảo mật

Một listener ở cổng 9091 vẫn có thể bị truy cập ngoài ý muốn nếu Service/Ingress/firewall công bố nó. Bảo mật tốt gồm **mạng riêng + authorization + TLS**, thay vì chỉ “chuyển sang một cổng khó đoán”.

## 7. Bảo vệ endpoint bằng Spring Security

Một cách tiếp cận phù hợp là cấp cho Prometheus **tài khoản/máy nhận dạng chỉ có quyền đọc metrics**, không dùng tài khoản quản trị ứng dụng. HTTP GET `/actuator/prometheus` không cần quyền ghi hay quyền gọi các Actuator endpoints khác.

Ví dụ sau minh họa **Spring Boot 3.5 / Spring Security 6, ứng dụng Servlet (Spring MVC)**. Với Spring Boot 4.x hoặc WebFlux, kiểm tra package/import và cách cấu hình SecurityFilterChain tương ứng trước khi sử dụng.

### Hai filter chains với chính sách rõ ràng

```java
package com.example.orders;

import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration(proxyBeanMethods = false)
public class ManagementSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
        http.securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .requestMatchers(EndpointRequest.to("prometheus"))
                    .hasRole("METRICS")
                .anyRequest().denyAll())
            .httpBasic(withDefaults())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS));
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        // Ví dụ an toàn: API nghiệp vụ đòi role khác với tài khoản scrape.
        // Thực tế thay bằng JWT, OAuth2 hoặc auth chính thức của hệ thống.
        http.authorizeHttpRequests(auth -> auth
                .anyRequest().hasRole("APP_USER"))
            .httpBasic(withDefaults());
        return http.build();
    }
}
```

Giải thích:

- `EndpointRequest.toAnyEndpoint()` khớp các Actuator endpoints, nên chain ưu tiên chỉ phụ trách vùng Actuator.
- `health` có thể được đọc không cần tài khoản trong ví dụ, nhưng nội dung nên ít thông tin (ví dụ `show-details: never`); nếu chính sách yêu cầu, bảo vệ nó cũng được.
- `prometheus` cần role `METRICS`. `hasRole("METRICS")` tương ứng với authority `ROLE_METRICS` trong Spring Security.
- Các Actuator endpoints khác bị `denyAll`; đồng thời nên **không expose** chúng ngay từ đầu.
- Chain thứ hai dành cho API thường, không tự cho phép tài khoản scrape có role METRICS truy cập nghiệp vụ.

**Điểm quan trọng:** khi khai báo filter chain tùy chỉnh, không thể chỉ viết chain cho Actuator rồi để API còn lại **không có chính sách bảo vệ**. Hai chain trong ví dụ giúp minh họa ranh giới; trong ứng dụng thật, phải tích hợp với cơ chế đăng nhập/authorization sẵn có, tránh đè chính sách đang chạy.

### Tài khoản scrape lấy từ đâu?

Trong lab, nếu Spring Security đang dùng cơ chế tài khoản mặc định được cấu hình bằng Spring Boot:

```yaml
spring:
  security:
    user:
      name: ${METRICS_SCRAPE_USER}
      password: ${METRICS_SCRAPE_PASSWORD}
      roles: METRICS
```

Hai biến môi trường cần được cấp từ **secret manager/Kubernetes Secret/cơ chế triển khai bảo mật**, không commit mật khẩu vào `application.yml`. Mẫu `spring.security.user.*` chỉ thích hợp khi ứng dụng vẫn dùng auto-configured in-memory user; nếu đã có `UserDetailsService`, OAuth2, LDAP hoặc hệ thống định danh khác, cấu hình tài khoản và role theo cơ chế đang sử dụng.

**Lưu ý bảo mật:** HTTP Basic gửi credentials trên mỗi request. Chỉ dùng trên đường **TLS** hoặc trong mạng được bảo vệ theo chính sách của tổ chức; không lưu password trong query string, log, ticket hoặc command history.

### Không cần tắt CSRF toàn ứng dụng để Prometheus scrape

Prometheus sử dụng **HTTP GET**. CSRF protection chủ yếu ảnh hưởng các thao tác có khả năng thay đổi trạng thái như POST/PUT/DELETE; không cần gọi `csrf.disable()` toàn cục chỉ để làm GET `/actuator/prometheus` hoạt động. Nếu gặp HTTP 403, kiểm tra role, matcher, network policy và cơ chế auth thật thay vì lập tức vô hiệu hóa CSRF cho ứng dụng.

## 8. Defense in depth: đường mạng và quyền truy cập tối thiểu

Spring Security kiểm tra ở tầng ứng dụng; vẫn nên giới hạn kết nối ở tầng triển khai.

| Biện pháp | Lợi ích | Giới hạn |
| --- | --- | --- |
| Chỉ expose `prometheus` và `health` | Giảm endpoint có thể bị lộ | Không tự chặn người chưa xác thực ở các endpoint được expose |
| Management port riêng | Dễ phân tách network/firewall | Không tự an toàn nếu port được public |
| Ingress/firewall allowlist | Chỉ cho collector/Prometheus được truy cập | Cần duy trì khi Prometheus scale, IP thay đổi |
| NetworkPolicy (Kubernetes) | Chặn nguồn pod/namespace không được phép | Phụ thuộc CNI có triển khai policy đúng |
| HTTP Basic/mTLS/service identity | Xác thực client scrape | Cần quản lý rotation/certificate/secret |
| TLS | Mã hóa credentials và payload | Cần xác minh CA/SNI/chứng chỉ, không `insecure_skip_verify` lâu dài |
| Monitoring/audit | Phát hiện truy cập/scrape bất thường | Không thay thế lớp chặn truy cập |

**Không cần mở `/actuator/prometheus` ra Internet** chỉ vì Prometheus chạy tập trung. Có thể dùng private network, VPN, peering hoặc giải pháp collector/agent được quản trị. Nếu dùng reverse proxy làm lớp auth, kiểm tra nó không cho bypass qua cổng quản trị trực tiếp.

### Tránh lộ Actuator khác

Cấu hình sau **không nên áp dụng nguyên xi trong production**:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
```

Chỉ một lỗi firewall hoặc filter chain có thể làm nhiều endpoint nhạy cảm bị lộ. Với Spring Boot, `exposure.exclude` có thể chặn một số endpoint dù `include` chứa chúng, nhưng thiết kế **allowlist cụ thể** vẫn dễ review hơn.

## 9. Cấu hình Prometheus scrape endpoint đúng đường dẫn và xác thực

### Lab: ứng dụng và Prometheus cùng mạng tin cậy

Giả sử ứng dụng chạy ở tên DNS nội bộ `orders-api:8080` và endpoint chưa yêu cầu auth (chỉ dành cho lab đã cô lập):

```yaml
scrape_configs:
  - job_name: spring-orders-lab
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /actuator/prometheus
    static_configs:
      - targets: ["orders-api:8080"]
        labels:
          environment: lab
```

**Địa chỉ target được nhìn từ nơi Prometheus chạy**. Nếu cả hai cùng Docker Compose bridge, dùng service name `orders-api`; `localhost:8080` trong container Prometheus không trỏ sang container ứng dụng. Nếu Actuator chuyển sang cổng 9091 thì đổi target thành `orders-api:9091`.

### Production: TLS và HTTP Basic qua private endpoint

Ví dụ Prometheus thu thập qua HTTPS với password file:

```yaml
scrape_configs:
  - job_name: spring-orders
    scrape_interval: 15s
    scrape_timeout: 10s
    metrics_path: /actuator/prometheus
    scheme: https
    basic_auth:
      username: metrics_reader
      password_file: /etc/prometheus/secrets/orders_scrape_password
    static_configs:
      - targets:
          - "orders-01.metrics.internal:9091"
          - "orders-02.metrics.internal:9091"
        labels:
          service: orders
          environment: production
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
```

Điều kiện để cấu hình ví dụ hoạt động:

1. HTTPS listener/reverse proxy của Actuator tồn tại ở port 9091; tên hostname khớp chứng chỉ.
2. User `metrics_reader` có quyền `METRICS` trong ứng dụng hoặc lớp proxy tương ứng.
3. File password và CA có thật **bên trong môi trường Prometheus**, được mount với quyền đọc tối thiểu.
4. Mạng cho Prometheus kết nối tới hai host; firewall không expose endpoint ra Internet.
5. Các replicas có metrics riêng; không scrape qua load balancer trả ngẫu nhiên dữ liệu của backend nếu cần series identity ổn định.

**Không được kết hợp các khối lab và production** rồi kỳ vọng chúng tự đồng bộ cổng/giao thức. Nếu app chỉ chạy HTTP port 8080 thì cấu hình `scheme: https` port 9091 sẽ không scrape được. Cấu hình này là mẫu cho triển khai **đã bật TLS và authentication**.

### Kiểm tra cấu hình Prometheus và chạy truy vấn

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Sau khi nạp cấu hình vào Prometheus, xem **Status → Targets** hoặc chạy:

```promql
up{job="spring-orders"}
scrape_duration_seconds{job="spring-orders"}
scrape_samples_scraped{job="spring-orders"}
```

`up=1` cho biết Prometheus **scrape thành công**. `up=0` nghĩa là việc scrape không thành công (có thể lỗi xác thực, TLS, endpoint hoặc timeout). Nếu một target bị **drop khỏi service discovery**, series `up` của nó có thể không còn hiện diện; không được coi “vắng mặt” tương đương “0”.

## 10. Thực hành Java: tạo metric có nhãn an toàn

Endpoint Prometheus có thể xuất metrics tự động của JVM/HTTP. Khi cần theo dõi nghiệp vụ như số đơn hàng được tạo, dùng Micrometer thay vì tự xây một controller khác để trả dữ liệu dạng text.

Ví dụ dùng một Controller đơn giản với Counter, giả sử ứng dụng **không dùng** cấu hình bảo vệ role `APP_USER` của mục 7 khi test trực tiếp, hoặc đã xác thực người gọi API thành công:

```java
package com.example.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
public class OrdersController {
    private final Counter listedOrders;

    public OrdersController(MeterRegistry registry) {
        this.listedOrders = Counter.builder("demo.orders.list.requests")
            .description("Number of successful list orders requests")
            .tag("operation", "list")
            .register(registry);
    }

    @GetMapping("/orders")
    public Map<String, Object> listOrders() {
        listedOrders.increment();
        return Map.of("orders", 2);
    }
}
```

Mỗi request `GET /orders` tăng Counter. `operation="list"` là nhãn có tập giá trị hữu hạn, phù hợp cho báo cáo tổng hợp.

**Không viết**:

```java
// Sai về thiết kế metric: tạo label mới cho mỗi đơn hàng.
registry.counter("demo.orders.list.requests", "order_id", orderId).increment();
```

`orderId` ở đây chỉ là biến minh họa: mỗi ID khác nhau sẽ tạo series khác nhau, làm cardinality bùng nổ. Cần đưa order ID vào logs/traces, không đặt làm Prometheus label.

### Counter chưa được gọi vẫn có thể xuất 0

Trong ví dụ constructor, `Counter.builder(...).register(registry)` đăng ký Counter có nhãn cố định. Tùy registry/phiên bản, series có thể bắt đầu ở 0 khi ứng dụng đã khởi tạo bean. Nếu code chỉ tạo Counter **lần đầu bên trong một nhánh hiếm gặp**, series đó có thể **chưa xuất hiện** trước sự kiện đầu tiên.

Không coi selector PromQL trả tập rỗng là “đã đo được 0”. Với một tập trạng thái hữu hạn cần luôn có series, cân nhắc pre-initialize các Counter hợp lệ khi startup; với giá trị chưa có ý nghĩa như timestamp lần xử lý cuối, không tự đặt 0 chỉ để biểu đồ không trống.

### Nhãn HTTP server tự động

Micrometer có thể tạo các nhãn theo `method`, `status`, `uri`, `outcome` và `exception` tùy instrumentation. Đối với `uri`, nên dùng **route template** như `/orders/{id}`, không dùng URL thực chứa ID hoặc query string. Tránh thêm mọi header, user ID hoặc trace ID dưới dạng nhãn metric.

## 11. PromQL và Grafana: biết metrics đã được công bố đúng

Các truy vấn dưới đây giả sử target có nhãn `job="spring-orders"`; tên metric cần kiểm tra từ endpoint của phiên bản đang chạy.

### Tín hiệu availability và JVM

```promql
# App có scrape được không?
up{job="spring-orders"}

# JVM heap đang sử dụng theo instance
sum by (instance) (
  jvm_memory_used_bytes{job="spring-orders",area="heap"}
)

# JVM heap được sử dụng theo memory pool
sum by (instance, id) (
  jvm_memory_used_bytes{job="spring-orders",area="heap"}
)
```

`jvm_memory_used_bytes` là **Gauge**, không dùng `rate()` để đo “mức RAM hiện tại”. Giá trị heap của JVM cũng **không đồng nghĩa RAM host**; muốn quan sát CPU/RAM, disk và network của Linux host, dùng thêm **Node Exporter**.

### Request rate và error ratio

Nếu Micrometer xuất HTTP server Timer dưới dạng classic `http_server_requests_seconds_count`:

```promql
# Request/s theo instance
sum by (instance) (
  rate(http_server_requests_seconds_count{job="spring-orders"}[5m])
)

# Request lỗi HTTP 5xx mỗi giây
sum by (instance) (
  rate(http_server_requests_seconds_count{
    job="spring-orders",status=~"5.."
  }[5m])
)

# Tỷ lệ lỗi 5xx, chỉ có ý nghĩa khi có lưu lượng
sum(rate(http_server_requests_seconds_count{
  job="spring-orders",status=~"5.."
}[5m]))
/
sum(rate(http_server_requests_seconds_count{job="spring-orders"}[5m]))
```

Khi tổng request trong khoảng bằng 0, mẫu số có thể bằng 0 hoặc không có series, khiến tỷ lệ lỗi là `NaN`/không có dữ liệu. Dashboard không nên hiển thị “0% lỗi” khi thực chất hệ thống không có request hoặc mất scrape.

### Độ trễ p95: chỉ khi có bucket histogram

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{job="spring-orders"}[5m])
  )
)
```

Biểu thức chỉ phù hợp khi HTTP server timer **đã cấu hình xuất classic histogram buckets**. Không phải mọi cấu hình mặc định đều có `_bucket`; nếu chỉ có `_count`, `_sum` hoặc các time series khác, không thể suy p95 bằng công thức classic trên.

Đối với Spring Boot sử dụng Micrometer và các thuộc tính distribution tương ứng:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
```

Cấu hình này bật histogram cho meter có tên `http.server.requests` **trong các phiên bản hỗ trợ thuộc tính đó**. Kiểm tra nội dung `/actuator/prometheus` sau khi bật; số series sẽ tăng theo số bucket × số tổ hợp nhãn. Nếu dùng native histograms, cấu trúc mẫu và truy vấn PromQL khác; cần xác minh registry/client/Prometheus hỗ trợ trước khi dùng.

### Dashboard Grafana đề xuất

| Panel | Nguồn dữ liệu | Ý nghĩa |
| --- | --- | --- |
| Target availability | `up{job="spring-orders"}` | Trạng thái scrape theo replica |
| JVM heap | `jvm_memory_used_bytes` | Heap được JVM ghi nhận |
| HTTP throughput | `sum by(instance)(rate(http_server_requests_seconds_count[5m]))` | Request/giây sau khi có đủ samples |
| HTTP error rate | `status=~"5.."` / tổng request | Tỷ lệ lỗi, phải xét mẫu số |
| HTTP p95 latency | `histogram_quantile(0.95, ...)` | Chỉ khi histogram thực sự được instrument |
| Scrape health | `scrape_duration_seconds`, `scrape_samples_scraped` | Thời gian và số mẫu của lần scrape |

Không mặc định thay mọi giá trị rỗng bằng 0 ở Grafana. Thiếu target và thiếu metric nghiệp vụ là sự cố cần giám sát, không phải chỉ là lỗi hiển thị.

## 12. Rủi ro khi công bố endpoint trong Kubernetes, Docker và qua proxy

### Docker Compose

Nếu ứng dụng chạy ở service `orders-api`, Prometheus trong **cùng bridge network** có thể scrape `orders-api:9091` khi management port 9091 lắng nghe trên interface phù hợp. Không cần publish port 9091 lên host chỉ để các container trong cùng network truy cập.

Nếu muốn kiểm tra thủ công từ máy host, có thể publish cổng quản trị **chỉ trên loopback** trong lab:

```yaml
services:
  orders-api:
    build: .
    ports:
      - "127.0.0.1:8080:8080"
      - "127.0.0.1:9091:9091"
```

Đây chỉ là đoạn Compose minh họa: ứng dụng phải thực sự listen trên 9091, Prometheus phải chạy trên network có thể kết nối, và quản trị endpoint bằng auth nếu cấu hình yêu cầu. Trong production, không nên publish management port tràn lan ra host/network.

### Kubernetes

Khi tách management port, khai báo **containerPort/service port có tên** phù hợp. Nếu triển khai Prometheus Operator, có thể dùng **ServiceMonitor** hoặc **PodMonitor** để định nghĩa path `/actuator/prometheus`, port, interval, TLS/auth. Core Prometheus không tự hiểu CRD này nếu không có Operator/cơ chế chuyển đổi cấu hình scrape tương ứng.

Trong cluster, ưu tiên NetworkPolicy cho phép Prometheus namespace/pod đi tới **management port**, chặn truy cập từ workload không cần thiết. Kiểm tra CNI có thực thi NetworkPolicy, vì file policy đúng không bảo đảm mạng thực tế bị chặn nếu nền tảng không hỗ trợ.

### Reverse proxy/Ingress

Nếu phía trước API có Nginx, gateway hoặc Ingress, không tự động forward mọi đường `/actuator/**` ra Internet. Nếu chỉ muốn công bố metrics nội bộ, tạo rule riêng dành cho monitoring network và yêu cầu auth. Nếu proxy rewrite path, phải chỉnh `metrics_path` để Prometheus gọi đúng path sau rewrite.

**Scrape qua load balancer chung** có thể làm metrics nhiều replica bị trộn dưới một `instance`: Counter tăng/giảm theo backend được chọn. Muốn giám sát JVM và request metrics từng replica, scrape **từng pod/instance** thay vì chỉ một VIP trả về dữ liệu ngẫu nhiên.

## 13. Xử lý lỗi 404, 401, 403, 5xx và `up=0`

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `404 Not Found` tại `/actuator/prometheus` | Thiếu registry, không expose `prometheus`, endpoint access bị deny, base path/cổng sai | Kiểm tra dependencies, properties, URL thực tế |
| `401 Unauthorized` | Chưa gửi credentials hoặc credentials sai | Xác minh phương thức auth và account scrape, không đưa password vào log |
| `403 Forbidden` | Có auth nhưng role không đủ, policy chặn, hoặc security matcher/CSRF đối với thao tác khác | Kiểm tra chain, role, method; GET scrape không cần tắt CSRF toàn cục |
| `Connection refused` | Management listener chưa mở, sai cổng, bind loopback không phù hợp | Kiểm tra `management.server.port/address`, container port, service |
| TLS handshake/`x509` error | Sai scheme HTTPS, CA, SNI, hostname cert | Kiểm tra chứng chỉ và `tls_config`, không bypass verify lâu dài |
| Timeout | DNS/network policy, proxy, exporter chậm, quá nhiều series | Kiểm tra routing, thời gian scrape, kích thước response |
| HTTP 5xx | App/Actuator lỗi hoặc registry/collector gặp vấn đề | Đọc application logs, exception và HTTP response |
| `up=0` | Prometheus không scrape thành công | Xem Targets `lastError`, HTTP status, TLS/auth |
| `up=1` nhưng thiếu metric mong đợi | Meter chưa đăng ký, nhãn chưa phát sinh, lọc metric relabeling, query sai tên | Xem `/actuator/prometheus`, `scrape_samples_*`, labels |
| `up` không tồn tại | Target không được discovery/relabeling giữ lại, hoặc selector sai | Service Discovery/Targets, đếm target kỳ vọng |

### Một quy trình debug ba phía

**Từ phía ứng dụng:** endpoint có trả dữ liệu và status HTTP đúng không?

```bash
# Nếu không có auth trong lab:
curl -i http://127.0.0.1:9091/actuator/prometheus

# Nếu dùng HTTP Basic qua HTTPS, curl sẽ hỏi mật khẩu:
curl -i -u metrics_reader https://orders-01.metrics.internal:9091/actuator/prometheus
```

**Từ môi trường Prometheus:** có tra DNS và mở kết nối tới port nội bộ được không? Nếu kiểm tra bằng `curl` trong container/pod tạm, đặt nó trên mạng tương đương với Prometheus; kết quả từ laptop không chứng minh mạng pod kết nối được.

**Từ Prometheus:** mở **Status → Targets**, đọc `lastError` rồi truy vấn:

```promql
up{job="spring-orders"}
scrape_samples_scraped{job="spring-orders"}
scrape_samples_post_metric_relabeling{job="spring-orders"}
scrape_duration_seconds{job="spring-orders"}
```

Khi `up=1` nhưng metrics doanh nghiệp chưa có, hãy so sánh samples trước và sau `metric_relabel_configs`. Việc loại metric sau scrape có thể làm nó mất khỏi local TSDB mặc dù ứng dụng đã xuất đúng response.

### Lưu ý Spring Boot 3.x/4.x

Trong quá trình nâng cấp major version, phải kiểm tra cùng lúc:

- Dependency name và khả năng tự tạo Prometheus MeterRegistry.
- Thuộc tính `management.endpoints.*` có còn đúng phiên bản không.
- Package `EndpointRequest` và API cấu hình SecurityFilterChain (Servlet khác Reactive).
- Tên, labels, histogram shape của metrics Micrometer và Prometheus exposition.
- Endpoint path sau cấu hình context path, base path và management port.

Không kết luận sự cố scrape chỉ vì **tên series Prometheus thay đổi** sau nâng cấp; kiểm tra trực tiếp response và giữ kế hoạch migration dashboard/recording rules.

## 14. Bảo vệ cardinality, latency và tài nguyên của endpoint

Actuator Prometheus endpoint tạo một response có thể chứa hàng trăm đến hàng nghìn series, tùy instrumentation. Những nhãn như `uri`, `status`, `method`, `exception`, `instance`, `application` có giá trị phân tích, nhưng phải giới hạn **tập giá trị**.

Ví dụ với 40 route template, 5 status và 4 method:

```text
Giới hạn trên ngây thơ:
40 routes × 5 status × 4 methods = 800 tổ hợp/instance

Nếu 12 instances cùng xuất đủ:
800 × 12 = 9.600 series cho MỘT metric cơ sở
```

Thực tế nhiều tổ hợp không hợp lệ, nên cần đếm **các bộ (uri,status,method) thực sự được xuất**. Khi bật histogram, mỗi tổ hợp có thêm bucket/counter/sum tương ứng; số series tăng đáng kể so với một Counter duy nhất.

### Không đưa nhãn không giới hạn vào Micrometer meters

Tránh:

- `user_id`, `order_id`, `session_id`, `trace_id`, `request_id`.
- URL thực của `/orders/123456` thay cho route template `/orders/{id}`.
- Header người dùng hoặc exception message chứa dữ liệu tùy ý.
- Tenant ID có hàng chục nghìn giá trị nếu không có chiến lược giám sát và ngân sách cardinality.

Đưa ngữ cảnh chi tiết từng request vào logs/traces; metrics nên dùng labels hữu hạn, ổn định, trả lời được câu hỏi tổng hợp.

### Bảo vệ bằng MeterFilter một cách có kiểm soát

Micrometer cho phép dùng `MeterFilter` để giới hạn hoặc từ chối một số meter/tags theo chính sách. Ví dụ cấu hình minh họa giới hạn số giá trị tag `uri` trên meter `http.server.requests`:

```java
package com.example.orders;

import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricsPolicy {

    @Bean
    MeterFilter httpUriLimit() {
        return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny()
        );
    }
}
```

Đây là **hàng rào phụ**, không thay thế việc chuẩn hóa route ở nguồn. Khi vượt giới hạn, một số meter mới có thể bị từ chối; nếu dùng nó mà không biết, dashboard có thể **thiếu dữ liệu**. Phải kiểm thử tác động và theo dõi cảnh báo từ thư viện về meter bị deny. Số 100 là **ví dụ học tập**, không phải giới hạn phù hợp cho mọi ứng dụng.

### Theo dõi thời gian và số mẫu scrape

```promql
scrape_duration_seconds{job="spring-orders"}
scrape_samples_scraped{job="spring-orders"}
scrape_samples_post_metric_relabeling{job="spring-orders"}
prometheus_tsdb_head_series
```

Nếu `scrape_duration_seconds` thường xuyên gần `scrape_timeout` hoặc response metrics quá lớn, xem lại các meter/labels và collectors; không chỉ tăng timeout mãi mà không giải quyết cardinality.

## 15. Recording/alerting rules cho khả năng thu thập

Endpoint đã mở đúng nhưng scrape gián đoạn vẫn có thể khiến SLO dashboard hiển thị dữ liệu cũ hoặc trống. Nên giám sát chính đường thu thập.

```yaml
groups:
  - name: spring-orders-monitoring
    interval: 30s
    rules:
      - alert: SpringOrdersMetricsScrapeFailed
        expr: up{job="spring-orders"} == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được Actuator của {{ $labels.instance }}"

      - alert: SpringOrdersScrapeSlow
        expr: |
          scrape_duration_seconds{job="spring-orders"} > 8
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Scrape Actuator chậm trên {{ $labels.instance }}"

      - record: job:spring_orders_http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_server_requests_seconds_count{job="spring-orders"}[5m])
          )
```

Ngưỡng `8` giây chỉ hợp lý cho ví dụ `scrape_timeout: 10s` và phải điều chỉnh theo workload. Alert này **không** phát hiện target đã biến mất hoàn toàn khỏi discovery; cần kiểm tra số target kỳ vọng theo Service Discovery hoặc nguồn orchestration.

Recording rule chỉ tạo series tổng hợp **sau khi đọc dữ liệu nguồn**, không sửa hay thay thế series gốc. Nếu application metrics bị mất vì auth/network, rule có thể không có đầu ra; không tự gán tốc độ bằng 0.

## 16. Thực hành theo kịch bản

### Kịch bản A — HTTP 404 ngay sau khi thêm Actuator

Bạn đã thêm `spring-boot-starter-actuator` và `management.endpoints.web.exposure.include=health,prometheus`, nhưng URL Prometheus vẫn 404.

**Kiểm tra:** đã thêm `micrometer-registry-prometheus` chưa? App đã restart sau khi đổi dependency chưa? Có `management.endpoints.access.default=none` nhưng quên `prometheus.access` không? Đang truy cập đúng port và base path không? Nếu registry không có hoặc endpoint bị loại khỏi context, thêm exposure không đủ.

### Kịch bản B — Scrape 401

Prometheus Target báo HTTP 401, trong khi admin dùng browser có thể đọc metrics.

**Giải thích:** Browser có thể có session hoặc credentials khác. Prometheus scrape như một client độc lập, cần account có quyền, TLS và cấu hình `basic_auth`/authorization tương ứng. Đừng giải quyết bằng cách chuyển `prometheus` thành `permitAll` trên Internet.

### Kịch bản C — Local GET được nhưng container Prometheus timeout

Laptop đọc `http://localhost:9091/actuator/prometheus` được, nhưng Prometheus container không truy cập `localhost:9091`.

**Giải thích:** `localhost` ở Prometheus container là chính container ấy. Dùng hostname service/IP phù hợp và đảm bảo management listener không chỉ bind loopback của app container; kiểm tra Compose network và firewall.

### Kịch bản D — Target UP nhưng không thấy p95

`up=1`, `http_server_requests_seconds_count` có dữ liệu nhưng `http_server_requests_seconds_bucket` không tồn tại.

**Giải thích:** HTTP timer chưa xuất histogram buckets. Bật cấu hình histogram theo phiên bản hoặc instrument timer theo bucket/SLO phù hợp, rồi kiểm tra exposition. Không tự dựng p95 bằng cách lấy trung bình các giá trị Max hoặc chia sum/count (đó chỉ là mean).

### Kịch bản E — Bật management port riêng trong Kubernetes

App port 8080, management port 9091 nhưng ServiceMonitor vẫn scrape 8080.

**Giải thích:** Port và path phải khớp với port được công bố bởi Service/Pod, còn ServiceMonitor/PodMonitor phải trỏ tới tên port đúng. NetworkPolicy cũng phải cho phép nguồn Prometheus đi tới port 9091. Đổi `management.server.port` không tự sửa tài nguyên Kubernetes.

### Kịch bản F — Sau deploy, số series tăng đột biến

Ứng dụng mới bắt đầu thêm `order_id` hoặc URL đầy đủ vào tags của HTTP metrics.

**Giải thích:** Mỗi giá trị duy nhất làm tăng time series. Xóa tags động tại nguồn, dùng route template hoặc tập nhãn hữu hạn, kiểm thử cardinality trước rollout. Có thể áp dụng MeterFilter như biện pháp bảo vệ bổ sung và quan sát số samples/TSDB series.

## 17. Checklist khi đưa `/actuator/prometheus` vào production

1. Đã xác minh dependency `spring-boot-starter-actuator` **và** `micrometer-registry-prometheus` đúng theo Spring Boot BOM?
2. Đã bật **HTTP exposure riêng `prometheus`**, không lạm dụng `include: "*"`?
3. Nếu phiên bản hỗ trợ endpoint access, đã đặt policy `prometheus: read-only` và không phủ định bởi global access?
4. Đã xác định URL cuối cùng sau `server.servlet.context-path`, `management.server.port`, `base-path` và reverse proxy?
5. Có management port riêng nếu cần tách traffic và kiểm soát firewall?
6. Management port có **truy cập được từ Prometheus** nhưng không bị công bố công khai ngoài ý muốn?
7. Có authentication/authorization **chỉ đọc metrics**, tài khoản hoặc identity độc lập, TLS và secret rotation?
8. Nếu dùng Spring Security, đã review **toàn bộ filter chains** cho cả Actuator và API?
9. Đã kiểm tra kết quả từ **môi trường Prometheus thật**, không chỉ từ laptop?
10. `scrape_configs.metrics_path`, scheme, port, TLS và auth khớp cấu hình listener thực tế?
11. `up=1`, `scrape_samples_scraped` và các JVM/HTTP/custom metrics có dữ liệu đúng?
12. Có alert `up=0` và phát hiện **thiếu target/replica** dựa trên số lượng kỳ vọng?
13. Đã phân biệt 404 (endpoint/path), 401/403 (auth), 5xx, timeout và thiếu series chưa?
14. Metrics HTTP dùng route template ổn định và không mang order ID, user ID, trace ID hoặc query string làm tags?
15. Nếu bật histogram, đã tính số bucket, cardinality, sample rate và độ phân giải SLO mong muốn?
16. Đã theo dõi thời lượng scrape, target health, số series và chi phí TSDB/remote write?
17. Đã đối chiếu chính xác tên metric/labels khi nâng cấp Boot/Micrometer, sửa dashboard Grafana/recording rules nếu cần?
18. Có thể kiểm tra khả năng thu thập khi restart, rollout, đổi port, rotation credentials và thay network policy?

**Kết luận:** Để xuất metrics của Spring Boot cho Prometheus, cần **Actuator + Prometheus registry + HTTP exposure**. Để vận hành an toàn, phải thêm **quyền truy cập, ranh giới mạng, TLS, cấu hình scrape chính xác và kiểm chứng từ Prometheus**. Một endpoint trả HTTP 200 không tự chứng minh hệ thống an toàn; một endpoint được bảo vệ tốt nhưng Prometheus không thể truy cập cũng không phục vụ observability. Thiết kế đúng cần cân bằng **khả năng thu thập** với **quyền tối thiểu và cardinality có kiểm soát**.

### Tài liệu chính thức tham khảo

- [Spring Boot – Metrics và Prometheus Actuator endpoint](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Spring Boot – Actuator endpoints, exposure và security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot – Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html)
- [Spring Boot 3.5 – Endpoint SecurityFilterChain patterns](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)
- [Micrometer – Prometheus Registry](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html)
- [Micrometer – Meter Filters](https://docs.micrometer.io/micrometer/reference/concepts/meter-filters.html)
- [Prometheus – Configuration: scrape_config và basic_auth](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
