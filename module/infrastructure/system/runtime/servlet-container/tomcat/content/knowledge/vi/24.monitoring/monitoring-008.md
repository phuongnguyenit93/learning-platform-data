# Micrometer và tích hợp chỉ số trong ứng dụng Spring Boot

Trong hệ thống web Java chạy trên **Apache Tomcat**, việc một ứng dụng trả HTTP 200 không đủ để kết luận dịch vụ khỏe mạnh. Tomcat có thể đang gần hết worker threads, pool JDBC phải chờ quá lâu, JVM liên tục garbage collection hoặc tỷ lệ lỗi 5xx tăng trong khi health check vẫn báo `UP`. Để nhìn thấy những tín hiệu đó theo thời gian, ứng dụng Spring Boot có thể dùng **Micrometer** để đo lường và **Spring Boot Actuator** để công bố các chỉ số cho hệ thống giám sát như Prometheus.

Chủ đề quan trọng nhất là **xác định chỉ số thuộc phạm vi nào**. Một Spring Boot application chạy với **embedded Tomcat** có thể theo dõi HTTP requests, JVM và một phần trạng thái Connector/Tomcat trong cùng tiến trình. Nhưng khi đóng gói Spring Boot thành **WAR trên một Tomcat độc lập**, Actuator trong WAR và các MBean của Tomcat ở mức container không đương nhiên là cùng một hệ đo lường; cấu hình của ứng dụng cũng không tự thay thế `server.xml` của container bên ngoài.

Bài học này cung cấp mô hình đo lường từ HTTP request đến pool/threads/JVM, các cấu hình Gradle/Spring Boot, ví dụ Java tự khai báo Counter/Timer/Gauge, cách xuất dữ liệu Prometheus, truy vấn PromQL, xây dựng dashboard, cảnh báo, bảo vệ endpoint, phân tích cardinality, xử lý lỗi instrumentation và quy trình kiểm thử production.

Các ví dụ sử dụng cách tổ chức phổ biến của **Spring Boot 3.x và Micrometer** với Tomcat 10.1 (Jakarta Servlet). Các tên metric, thuộc tính cấu hình, mặc định của Actuator và khả năng tích hợp Tomcat phụ thuộc **Spring Boot, Micrometer, registry, JDK và phiên bản Tomcat** đang chạy; cần đọc lại endpoint thực tế thay vì giả định mọi hệ thống đều tạo cùng một tập metric.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khác biệt giữa metric, log, trace và health check.
2. Mô tả vai trò `MeterRegistry`, Micrometer binder, Spring Boot Actuator, Prometheus và Grafana.
3. Bật metrics cho một Spring Boot application dùng embedded Tomcat.
4. Phân biệt `/actuator/metrics` với `/actuator/prometheus`.
5. Xác định các metric HTTP, JVM, Tomcat Connector, thread, session và connection pool cần quan sát.
6. Tạo metric nghiệp vụ bằng Counter, Timer, Gauge và DistributionSummary.
7. Tránh nhãn có cardinality cao, gây nổ chuỗi thời gian và chi phí giám sát.
8. Cấu hình histogram, tính throughput, error ratio và p95 latency bằng PromQL.
9. Hiểu ranh giới WAR external Tomcat so với ứng dụng Spring Boot sở hữu embedded server.
10. Thiết kế dashboard, alert, kiểm soát truy cập và bài kiểm thử xác minh metrics end-to-end.

## 2. Monitoring khác observability như thế nào?

**Monitoring** thường tập trung vào những trạng thái và điều kiện đã biết, như CPU quá cao, tỷ lệ HTTP 5xx tăng, JVM memory gần đầy. **Observability** mở rộng khả năng suy luận trạng thái nội bộ của hệ thống từ tín hiệu thu thập được, nhất là khi nguyên nhân chưa biết trước.

Ba loại tín hiệu thường được phối hợp:

| Tín hiệu | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Metrics** | Tần suất, mức độ, xu hướng có bất thường không? | 5xx rate, p95 latency, active connections |
| **Logs** | Sự kiện cụ thể nào đã xảy ra? | Stack trace, timeout tới DB, deploy error |
| **Traces** | Request đi qua những thành phần nào và tốn thời gian ở đâu? | Proxy → Tomcat → service → PostgreSQL |

Health check trả `UP` chỉ là một tín hiệu, không có nghĩa mọi chức năng nghiệp vụ đều đáp ứng SLO. Ví dụ một node trả `UP` vì JVM đang chạy, nhưng truy vấn database mất 10 giây và 20% người dùng gặp lỗi.

```mermaid
flowchart LR
    USER["Client request"]
    PROXY["Load balancer / proxy"]
    TOMCAT["Tomcat + Spring Boot"]
    DB["Database"]
    METRICS["Micrometer metrics"]
    LOGS["Application / container logs"]
    TRACES["Distributed tracing"]
    DASH["Prometheus / dashboards / alerts"]
    USER --> PROXY --> TOMCAT --> DB
    TOMCAT --> METRICS --> DASH
    TOMCAT --> LOGS
    PROXY --> TRACES
    TOMCAT --> TRACES
    DB --> TRACES
```

Với Tomcat, metrics đặc biệt hữu ích để phát hiện **resource saturation** trước khi xuất hiện lỗi rõ rệt.

## 3. Những thành phần trong stack Micrometer + Spring Boot

| Thành phần | Vai trò |
|---|---|
| **Micrometer Core** | API/abstraction khai báo Meter và ghi đo lường |
| **MeterRegistry** | Quản lý và xuất dữ liệu đo tới một hoặc nhiều backend |
| **MeterBinder** | Tự động đăng ký nhóm metric cho JVM, Tomcat, datasource hoặc thư viện |
| **Spring Boot Actuator** | Cung cấp các endpoint vận hành và auto-configuration cho nhiều metric |
| **Micrometer Observation** | Mô hình quan sát hoạt động; có thể nối metric và trace |
| **Micrometer Prometheus registry** | Chuyển meters thành định dạng Prometheus để scrape |
| **Prometheus** | Định kỳ scrape endpoint, lưu chuỗi thời gian và thực thi PromQL |
| **Grafana** | Dashboard/visualization và alert theo nguồn dữ liệu |
| **Alertmanager** | Điều phối, gom nhóm và gửi thông báo từ hệ cảnh báo Prometheus |
| **JMX** | Giao diện quản lý JVM/Tomcat MBeans, có thể cần khi đo external Tomcat |

Luồng thường gặp:

```mermaid
flowchart LR
    REQUEST["HTTP request"]
    APP["Spring Boot application"]
    TIMER["Observation / HTTP Timer"]
    BINDER["JVM / Tomcat / pool binders"]
    REGISTRY["Micrometer MeterRegistry"]
    ACT["Actuator /prometheus"]
    PROM["Prometheus scrape"]
    GRAF["Grafana dashboard / alert"]
    REQUEST --> APP --> TIMER --> REGISTRY
    BINDER --> REGISTRY
    REGISTRY --> ACT --> PROM --> GRAF
```

Micrometer **không phải kho lưu trữ lịch sử metric**. Một registry trong JVM giữ thông tin đo hiện tại; Prometheus hoặc backend tương ứng thu thập và lưu chuỗi thời gian theo thời gian.

## 4. Khác biệt giữa pull và push metrics

Một cách sử dụng phổ biến của Prometheus là **pull**:

1. Spring Boot cập nhật các meters trong tiến trình.
2. Actuator công bố trang `/actuator/prometheus`.
3. Prometheus theo lịch gửi HTTP GET để lấy snapshot.
4. Prometheus lưu các sample gắn nhãn cùng timestamp và target identity.
5. Grafana/alert query dữ liệu từ Prometheus.

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant B as Spring Boot trên Tomcat
    participant P as Prometheus
    participant G as Grafana
    U->>B: GET /orders
    B->>B: Cập nhật http.server.requests
    P->>B: GET /actuator/prometheus
    B-->>P: Metrics samples
    P->>P: Lưu chuỗi thời gian
    G->>P: PromQL query
    P-->>G: Dữ liệu theo thời gian
```

Một số monitoring backends sử dụng push/agent/remote write. Nhưng **không nên dùng một vòng lặp trong Servlet để đẩy mọi request như một metric riêng**; điều đó vừa tốn tài nguyên vừa làm metrics mất ý nghĩa thống kê.

Mỗi scrape là **một ảnh chụp theo thời điểm**. Một metric chưa xuất hiện không nhất thiết có giá trị 0; có thể binder chưa đăng ký, endpoint chưa tạo, chưa có request đi qua, target không scrape được hoặc bộ lọc đã loại series.

## 5. Embedded Tomcat và external Tomcat: điểm khác biệt quyết định

Spring Boot có hai mô hình triển khai dễ gây nhầm:

| Tiêu chí | Boot JAR với embedded Tomcat | Boot WAR trên Tomcat độc lập |
|---|---|---|
| Ai tạo/kiểm soát Tomcat Connector? | Spring Boot auto-configuration | Container ngoài, chủ yếu qua `server.xml` |
| `server.port` | Thường đặt cổng HTTP của embedded server | Không tự đổi cổng Connector của external Tomcat |
| `server.tomcat.*` | Áp dụng cho những thuộc tính được Boot hỗ trợ trong embedded Tomcat | Không mặc định điều khiển external Tomcat |
| JVM metrics | Registry của ứng dụng trong JVM | Registry của ứng dụng vẫn đo JVM dùng chung |
| HTTP request metrics | Boot instrumentation của ứng dụng | Có thể đo các request đi vào ứng dụng khi Actuator/instrumentation được nạp đúng |
| Tomcat connector/MBeans | Boot có thể cấu hình và bind các MBeans tương ứng | Cần kiểm tra container MBeans/registry và cơ chế xuất riêng |
| Nơi cấu hình TLS/threads | Boot/config embedded server | Admin Tomcat ở mức service/container |
| Context path | Boot config và deployment | WAR/Context mapping do external Tomcat quyết định |

**Đây là ranh giới quan trọng nhất của bài học:** thêm `spring-boot-starter-actuator` vào WAR không tự giám sát đầy đủ mọi Host, Connector và web application khác trong external Tomcat. Có thể cần JMX exporter/agent/monitoring container và quy trình cấu hình riêng.

Nếu nhiều WAR cùng chạy trong một JVM, các JVM meters được mỗi ứng dụng xuất ra có thể quan sát **cùng một JVM**, không phải bộ nhớ riêng của từng WAR. Không cộng `jvm.memory.used` của các WAR như những tiến trình độc lập.

## 6. Chuẩn bị một Spring Boot web application với embedded Tomcat

Với Spring Boot Gradle build có BOM/dependency management phù hợp, thêm các dependencies:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Trong mô hình này:

- `spring-boot-starter-web` thường kéo theo embedded Tomcat nếu không thay đổi starter.
- `spring-boot-starter-actuator` cung cấp Actuator endpoints và auto-configuration.
- `micrometer-registry-prometheus` cung cấp registry và scrape format của Prometheus.
- Không cần copy Prometheus registry JAR vào Tomcat `CATALINA_HOME/lib` khi chạy embedded JAR; dependencies thuộc application classpath.
- Dependency versions cần được quản lý bằng Spring Boot BOM tương thích, không tự phối ngẫu version không được kiểm chứng.

Sau khi khởi động thành công, cần kiểm tra cả **Actuator exposure** và **registry**. Có Actuator mà không có Prometheus registry thì endpoint Prometheus có thể không tồn tại hoặc không hoạt động như mong đợi.

## 7. Cấu hình Actuator trong application.properties

Ví dụ cấu hình **cho môi trường staging có kiểm soát mạng**:

```properties
spring.application.name=orders-web

management.endpoints.web.exposure.include=health,info,metrics,prometheus
management.endpoint.health.probes.enabled=true
management.metrics.tags.application=${spring.application.name}

# Bật histogram cho HTTP Timer để tính percentiles ở Prometheus.
management.metrics.distribution.percentiles-histogram.http.server.requests=true

# Với embedded Tomcat ở các Boot version hỗ trợ:
server.tomcat.mbeanregistry.enabled=true
```

Giải thích:

| Thuộc tính | Ý nghĩa |
|---|---|
| `spring.application.name` | Tên logical service giúp nhóm chỉ số |
| `management.endpoints.web.exposure.include` | Chọn Actuator endpoints cho HTTP |
| `management.endpoint.health.probes.enabled` | Hỗ trợ nhóm health probes khi version/hạ tầng phù hợp |
| `management.metrics.tags.application` | Thêm common tag có cardinality thấp |
| `management.metrics.distribution.percentiles-histogram.http.server.requests` | Yêu cầu histogram cho HTTP server requests để dùng truy vấn quantile |
| `server.tomcat.mbeanregistry.enabled` | Cho embedded Tomcat đăng ký MBean registry khi tính năng được hỗ trợ |

**Cảnh báo:** việc expose `metrics` và `prometheus` lên HTTP **không có nghĩa nên đưa chúng ra Internet**. Phải kiểm soát đường mạng, authentication/authorization và cách Prometheus scrape. Ngay cả khi response không chứa password, metrics có thể tiết lộ endpoint, tên service, trạng thái hệ thống và tải.

Không bảo đảm mọi Spring Boot version có chính xác tất cả thuộc tính trên. Khi không thấy Tomcat meters, kiểm tra **actual MBeans, registry binder và Boot configuration properties** trước khi thay ngẫu nhiên các cài đặt.

## 8. /actuator/health, /actuator/metrics và /actuator/prometheus

Ba endpoint có vai trò khác nhau:

| Endpoint mặc định | Mục đích |
|---|---|
| `/actuator/health` | Đánh giá tình trạng health theo indicators được cấu hình |
| `/actuator/metrics` | Liệt kê tên meter đã đăng ký trong Micrometer registry |
| `/actuator/metrics/{name}` | Xem số đo/tag cụ thể theo định dạng Actuator JSON |
| `/actuator/prometheus` | Xuất registry sang Prometheus exposition format |

Ví dụ từ host quản trị được phép:

```bash
curl -fsS http://127.0.0.1:8080/actuator/health

curl -fsS http://127.0.0.1:8080/actuator/metrics

curl -fsS \
  http://127.0.0.1:8080/actuator/metrics/http.server.requests

curl -fsS \
  http://127.0.0.1:8080/actuator/prometheus
```

Các request chỉ minh họa khi staging cho phép loopback truy cập và endpoints đã được expose. Đừng mặc định remote client production được phép dùng các URL này.

Nếu WAR được triển khai dưới Context `/orders` của external Tomcat, đường dẫn có thể là `/orders/actuator/prometheus` thay vì `/actuator/prometheus`, trừ khi cấu hình path/management riêng. Luôn xác minh URL thực tế từ routing và logs.

## 9. Phân loại Meter: Counter, Timer, Gauge, DistributionSummary

Micrometer không tạo một loại dữ liệu cho mọi số đo.

| Meter | Dùng khi | Không nên dùng để |
|---|---|---|
| **Counter** | Đếm sự kiện tăng dần: đơn hàng tạo thành công, job failed | Lưu giá trị hiện tại có thể tăng/giảm |
| **Timer** | Đếm và đo duration: HTTP requests, xử lý đơn hàng | Đo đại lượng không phải thời gian |
| **Gauge** | Đo giá trị tại một thời điểm: queue size, active connections | Đếm số sự kiện xảy ra giữa hai scrape |
| **DistributionSummary** | Đo phân phối lượng không phải thời gian: payload bytes, batch size | Đo duration khi Timer phù hợp hơn |
| **LongTaskTimer** | Theo dõi tác vụ dài đang chạy và thời gian của tác vụ | Thay toàn bộ Timer của request ngắn |

Ví dụ:

- `orders.created`: Counter tăng khi một đơn hàng được tạo.
- `orders.processing`: Timer đo thời gian xử lý.
- `orders.queue.depth`: Gauge theo dõi số việc còn chờ.
- `orders.payload.size`: DistributionSummary cho byte payload.
- `orders.import.active`: LongTaskTimer nếu muốn thấy tác vụ nhập đang chạy rất lâu.

Chọn đúng meter giúp Prometheus hiểu các chuỗi count/sum/bucket và tránh sai phép toán dashboard.

## 10. Counter: đếm sự kiện nghiệp vụ có ý nghĩa

Ví dụ một service ghi số lần tạo đơn hàng theo kết quả với các nhãn có tập giá trị nhỏ:

```java
package com.example.orders;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Service;

@Service
public class OrderCounters {

    private final Counter createdSuccess;
    private final Counter createdFailure;

    public OrderCounters(MeterRegistry registry) {
        createdSuccess = Counter.builder("orders.created")
            .description("Completed order creation attempts")
            .tag("result", "success")
            .register(registry);

        createdFailure = Counter.builder("orders.created")
            .description("Completed order creation attempts")
            .tag("result", "failure")
            .register(registry);
    }

    public void recordSuccess() {
        createdSuccess.increment();
    }

    public void recordFailure() {
        createdFailure.increment();
    }
}
```

Trong nghiệp vụ, chỉ gọi `recordSuccess()` sau khi điều kiện “đơn hàng đã được tạo thành công” thực sự xảy ra (ví dụ transaction commit hoàn tất). Nếu một request retry nhiều lần, cần xác định một lần thất bại/một lần thành công được tính theo request hay theo business transaction.

**Counter là đơn điệu tăng trong vòng đời tiến trình**; sau restart, metric có thể reset về 0. Prometheus thường dùng `rate()` hoặc `increase()` thay vì cộng trực tiếp giá trị Counter cuối cùng giữa các thời điểm.

## 11. Timer: đo latency của xử lý nghiệp vụ

`Timer` phù hợp cho thời lượng thao tác Java, không chỉ cho Servlet request.

Ví dụ:

```java
package com.example.orders;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class OrderProcessingMetrics {

    private final MeterRegistry registry;

    public OrderProcessingMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void process(Runnable businessOperation) {
        Timer.Sample sample = Timer.start(registry);
        String result = "failure";

        try {
            businessOperation.run();
            result = "success";
        } finally {
            sample.stop(Timer.builder("orders.processing")
                .description("Order processing duration")
                .tag("result", result)
                .register(registry));
        }
    }
}
```

Ví dụ cố ý giới hạn `result` vào `success/failure`. Không dùng exception message làm tag: mỗi nội dung message khác nhau có thể tạo một time series mới.

Timer thường bao gồm số lần đo và tổng thời gian; histogram/percentile phụ thuộc cách cấu hình registry và distribution statistics. Khi Prometheus xuất Timer, tên chuỗi và đơn vị có thể được chuyển đổi, ví dụ `orders_processing_seconds_count` và `orders_processing_seconds_sum`.

## 12. Gauge: trạng thái hiện tại không phải tổng sự kiện

Giả sử ứng dụng có hàng đợi tác vụ in-memory và muốn quan sát độ dài hàng đợi:

```java
package com.example.orders;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

@Component
public class OrderQueue {

    private final BlockingQueue<String> queue =
        new LinkedBlockingQueue<>(1000);

    public OrderQueue(MeterRegistry registry) {
        Gauge.builder("orders.queue.depth", queue, BlockingQueue::size)
            .description("Pending order work in the local queue")
            .register(registry);
    }

    public boolean offer(String workId) {
        return queue.offer(workId);
    }

    public String poll() {
        return queue.poll();
    }
}
```

Điều cần hiểu:

- Gauge đọc một giá trị **tại thời điểm scrape**; nó không nhớ từng lần queue tăng/giảm.
- Trong ví dụ, `queue` được giữ bởi bean sống cùng ứng dụng, tránh bị garbage collector loại bỏ object chỉ còn weak reference từ Gauge.
- `LinkedBlockingQueue` có giới hạn để minh họa bounded queue; nếu queue đầy, `offer()` trả false và phải có chính sách nghiệp vụ xử lý.
- Gauge `orders.queue.depth` ở node A không đại diện tổng backlog của cluster nếu mỗi node có queue riêng.
- Nếu cần biết số job được nhận/từ chối, dùng thêm Counter, không suy hoàn toàn từ Gauge.

## 13. DistributionSummary và độ lớn payload

Khi muốn biết độ lớn batch hoặc payload, dùng `DistributionSummary` thay vì Timer:

```java
package com.example.orders;

import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class PayloadMetrics {

    private final DistributionSummary payloadSize;

    public PayloadMetrics(MeterRegistry registry) {
        payloadSize = DistributionSummary.builder("orders.payload")
            .baseUnit("bytes")
            .description("Incoming order payload size")
            .register(registry);
    }

    public void recordBytes(long bytes) {
        if (bytes >= 0) {
            payloadSize.record(bytes);
        }
    }
}
```

Không ghi nguyên nội dung payload vào metric. Hệ metric lưu số đo tổng hợp; nội dung request có thể chứa PII/token và không phù hợp làm label hay metric value.

Nếu muốn percentile kích thước payload, cần bật cấu hình distribution/histogram phù hợp với registry đang dùng. Khi thiết kế bucket cho payload, nên dựa trên kích thước hợp lệ của API thay vì tạo hàng nghìn bucket.

## 14. HTTP server requests: chỉ số nền tảng của Spring Boot

Trong cấu hình Spring Boot phù hợp, hệ thống có thể đo request HTTP qua meter thường mang tên Micrometer:

```text
http.server.requests
```

Meter này thường là **Timer**. Các tags phổ biến có thể gồm:

| Tag | Ví dụ | Ý nghĩa |
|---|---|---|
| `method` | GET, POST | Phương thức HTTP |
| `uri` | `/orders/{id}` | Route template, không phải ID cụ thể |
| `status` | 200, 404, 500 | HTTP status |
| `outcome` | SUCCESS, CLIENT_ERROR, SERVER_ERROR | Nhóm kết quả |
| `exception` | Exception class hoặc none theo instrumentation | Phân loại lỗi |
| `application` | orders-web | Common tag do cấu hình thêm |

Các tag và cách đặt tên chính xác phụ thuộc Spring Boot/Micrometer/Observation version. Không được suy từ bảng này rằng mọi server đều có tất cả tags.

Ở Prometheus, Timer thường được chuyển thành những series dạng:

```text
http_server_requests_seconds_count
http_server_requests_seconds_sum
http_server_requests_seconds_bucket   # chỉ khi histogram được xuất
```

Không nên xem số đo `_sum` là “thời gian xử lý gần nhất”; nó là tổng qua các lần đo theo semantics của Timer/registry.

## 15. Vì sao route template quan trọng hơn raw URL?

Giả sử API có đường dẫn:

```text
GET /orders/10001
GET /orders/10002
GET /orders/10003
...
```

Nếu mỗi đường dẫn nguyên gốc trở thành tag `uri`, hệ thống có thể tạo hàng triệu time series khi có nhiều order ID. Hệ quả là memory, CPU và storage của Micrometer/Prometheus tăng nhanh.

Thay vào đó, request instrumentation nên sử dụng route template:

```text
uri="/orders/{id}"
```

Điều này tạo số tổ hợp hữu hạn hơn, ví dụ `method=GET`, `status=200`, `uri=/orders/{id}`.

Không thêm các tags sau vào mọi request:

- User ID, email, session ID.
- Order ID, transaction ID, request ID.
- Raw URL có query string.
- JWT, IP client hoặc User-Agent nguyên văn.
- Exception message chứa text động.
- Tên file upload hoặc SQL statement có tham số.

Các giá trị có cardinality cao phù hợp hơn với **logs/traces đã kiểm soát**, không phải metric tags.

## 16. Cardinality được tính ra sao?

Số time series xấp xỉ tích của số khả năng của các tags, nhân với số loại series mà một meter tạo ra.

Ví dụ một HTTP Timer có:

```text
10 route templates
× 5 HTTP methods
× 6 status groups/codes được quan sát
× 3 application instances
= 900 tổ hợp tag trước khi tính histogram buckets
```

Nếu mỗi tổ hợp còn có 20 histogram buckets, số series của một nhóm metric có thể tăng lên hàng chục nghìn vì `_bucket`, `_sum`, `_count`.

Không lấy phép nhân đơn giản làm số đo thực tế; một số tổ hợp không bao giờ xảy ra và histogram tạo series theo cấu hình cụ thể. Nhưng **cardinality tăng theo tích số chiều tag** là một nguyên tắc thiết kế quan trọng.

Một policy tốt:

1. Chỉ thêm tag khi nó phục vụ dashboard, SLO hoặc alert.
2. Xác định tập giá trị tối đa cho từng tag trước khi triển khai.
3. Đặt giới hạn tags ở ingress/instrumentation khi hỗ trợ.
4. Dùng template/enum thay giá trị tự do.
5. Theo dõi số active series, scrape payload size, Prometheus memory và query latency.
6. Kiểm thử endpoint với traffic thật để phát hiện tag tăng vô hạn.

## 17. Sử dụng MeterFilter để giới hạn nhãn động

Micrometer hỗ trợ `MeterFilter` để chấp nhận, đổi tên, bổ sung hoặc từ chối meters theo điều kiện. Ví dụ giới hạn số giá trị tag `uri` mà registry chấp nhận:

```java
package com.example.orders;

import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsCardinalityConfig {

    @Bean
    MeterFilter uriTagCardinalityLimit() {
        return MeterFilter.maximumAllowableTags(
            "http.server.requests",
            "uri",
            100,
            MeterFilter.deny()
        );
    }
}
```

Đây là **biện pháp giới hạn hậu quả**, không thay thế việc khắc phục nguồn sinh raw URL. Khi vượt ngưỡng, các meter có tag mới có thể bị từ chối đăng ký; việc đó làm mất visibility của các route mới. Cần theo dõi dấu hiệu meter bị deny và kiểm thử giới hạn khi thêm endpoint trong ứng dụng.

Một giải pháp tốt hơn là chuẩn hóa route template ngay ở nguồn (Servlet/Spring MVC) và tránh tạo custom metric name/tag trực tiếp từ dữ liệu người dùng.

## 18. Tomcat metrics: thread, connection, session và request

Ngoài HTTP Timer của ứng dụng, Tomcat còn có dữ liệu vận hành ở mức container/Connector.

Các nhóm metric thường đáng quan sát:

| Nhóm | Ý nghĩa | Tên Micrometer thường gặp, cần xác minh |
|---|---|---|
| Worker threads | Số thread đang bận và hiện có | `tomcat.threads.busy`, `tomcat.threads.current` |
| Connections | Số socket/connections tại Connector | `tomcat.connections.current` hoặc meter tương ứng |
| Sessions | Số HTTP sessions active | `tomcat.sessions.active.current` và nhóm session khác |
| Global request processing | Request count, bytes, errors, processing time của Connector | Nhóm `tomcat.global.*` |
| Servlet/request instrumentation | Latency/status của request theo endpoint | `http.server.requests` từ Boot instrumentation |

**Không khẳng định tất cả tên trên luôn tồn tại trong mọi bản Boot hoặc Tomcat.** Tomcat MBeans được tổ chức theo Engine/Host/Connector và có thể đổi object names; một số meters cần được bật thông qua MBean registry hay binder.

Quan sát “Tomcat threads busy” giúp thấy container đang xử lý tải lớn; nhưng không đồng nhất với số HTTP requests in-flight của **một** ứng dụng nếu Tomcat host nhiều WAR.

## 19. MBean registry của embedded Tomcat có vai trò gì?

Tomcat có JMX MBeans mô tả các thành phần như `ThreadPool`, `GlobalRequestProcessor` và session manager. Micrometer có thể dùng những dữ liệu này qua binder phù hợp.

Với Spring Boot embedded Tomcat, một cấu hình thường cần kiểm tra là:

```properties
server.tomcat.mbeanregistry.enabled=true
```

Khi được hỗ trợ bởi Boot/Tomcat version tương ứng, thuộc tính này giúp bật đăng ký Tomcat MBeans cần cho một số binder. Tuy nhiên:

- Nó **không tự bảo đảm** tất cả chỉ số `tomcat.*` đều được xuất.
- Nếu registry/exporter thiếu hoặc binder không được kích hoạt, endpoint vẫn có thể không có Tomcat metrics.
- Một số MBeans phụ thuộc trạng thái thực tế: Connector đã khởi động, Context đã deploy, session manager đang hoạt động.
- Không cần mở cổng JMX remote công khai chỉ để dùng MBeans trong cùng JVM.

Sau khi bật, gửi request tải thử và kiểm tra thực tế:

```bash
curl -fsS \
  http://127.0.0.1:8080/actuator/metrics | grep tomcat
```

Nếu không có, tiếp tục kiểm tra classpath/auto-configuration, MBean registration và Tomcat version thay vì chỉ tăng verbosity log.

## 20. External Tomcat: metrics của WAR khác metrics của container

Khi build Spring Boot thành WAR và triển khai lên Tomcat độc lập:

```mermaid
flowchart TB
    JVM["Một Tomcat JVM"]
    SERVER["Tomcat Server / Connectors / ThreadPools"]
    WAR1["orders.war<br/>Spring Boot Actuator + MeterRegistry"]
    WAR2["billing.war<br/>Spring Boot Actuator + MeterRegistry"]
    JMX["Tomcat JMX MBeans / exporter"]
    PROM["Prometheus"]
    JVM --> SERVER
    JVM --> WAR1
    JVM --> WAR2
    SERVER --> JMX --> PROM
    WAR1 -->|"Metrics ứng dụng"| PROM
    WAR2 -->|"Metrics ứng dụng"| PROM
```

Các hệ quả:

1. Mỗi WAR có thể có một MeterRegistry và `/actuator/prometheus` riêng.
2. JVM/process metrics từ hai WAR có thể phản ánh **cùng tiến trình** và cần tránh cộng đôi.
3. `server.tomcat.*` trong WAR **không thay thế** cấu hình Connector của external Tomcat.
4. Tomcat-level MBeans có thể được quan sát bằng JMX exporter/agent được cấu hình bởi vận hành container.
5. Các WAR có thể dùng logger, metrics tags, registry và phiên bản dependency khác nhau.
6. Nếu một WAR không có Actuator, nó không tự xuất metrics riêng chỉ vì WAR khác trong cùng Tomcat dùng Micrometer.

Lý tưởng nên có chiến lược ownership rõ: **metrics ứng dụng do WAR sở hữu; metrics Tomcat/JVM ở mức node/container do hạ tầng sở hữu**. Nếu vẫn scrape process metrics từ từng WAR, dashboard phải lọc/khử trùng theo identity trước khi tổng hợp.

## 21. WAR deployment và phạm vi endpoint Actuator

Với một Spring Boot WAR, ví dụ application có initializer:

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder builder) {
        return builder.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

Với external Tomcat, Gradle WAR packaging thường cần khai báo Tomcat starter ở `providedRuntime` theo hướng dẫn version Boot cụ thể; không đóng gói trùng các Servlet/Tomcat API container đang cung cấp. Ví dụ khái niệm:

```kotlin
plugins {
    war
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")

    providedRuntime("org.springframework.boot:spring-boot-starter-tomcat")
}
```

Đoạn Gradle này **chỉ minh họa dependency scopes**; project vẫn phải cấu hình Spring Boot Gradle plugin, BOM và build conventions thích hợp. Với một WAR được triển khai ở context `/orders`, endpoint có thể là:

```text
http://tomcat.internal:8080/orders/actuator/prometheus
```

Không suy rằng `management.server.port=9090` trong WAR sẽ mở một Connector riêng trên external Tomcat giống embedded Boot. Port, Host, TLS và giới hạn mạng thực tế vẫn do external Tomcat/proxy quản lý.

## 22. HTTP request metrics và Tomcat connector metrics khác gì nhau?

Một route `GET /orders/42` có thể tạo hai kiểu quan sát:

- **Application HTTP metrics:** thời lượng xử lý theo method, URI template, status; phù hợp tính error rate và p95 latency của API.
- **Tomcat Connector metrics:** tổng connection, thread, bytes và request của Connector hoặc Host; phù hợp phát hiện saturation và tải hạ tầng.

Ví dụ:

```text
http.server.requests:
    method=GET, uri=/orders/{id}, status=200
    → số request và tổng thời gian

Tomcat ThreadPool MBean:
    connector=http-nio-8080
    → busy threads / current threads / max configured
```

Không nên lấy `tomcat.threads.busy` chia cho `http.server.requests` để tạo “CPU percentage”; hai đại lượng khác đơn vị và phạm vi.

Nếu một Connector phục vụ nhiều WAR, metric ThreadPool có thể cao do một WAR khác; cần correlation với HTTP metrics theo application, thread dumps và logs để xác định nguyên nhân.

## 23. JVM metrics và dấu hiệu áp lực bộ nhớ

Micrometer/Spring Boot thường có các binder cho JVM:

| Nhóm | Điều nên xem | Diễn giải |
|---|---|---|
| Heap memory | Used, committed, max | Bộ nhớ heap đang dùng và hạn |
| Non-heap memory | Metaspace/code cache | Rủi ro classloader leak, nhiều redeploy |
| Garbage collection | Pause count/time, heap churn | Pause dài ảnh hưởng tail latency |
| Threads | Live, daemon, peak | Số Java threads và biến động |
| CPU/process | CPU usage, process uptime | Dấu hiệu saturation |
| Class loading | Loaded/unloaded classes | Có thể liên quan redeploy/classloader |
| File descriptors | Open/max trên nền tảng hỗ trợ | Số socket/file handles còn khả dụng |

Ví dụ các tên Micrometer thường gặp:

```text
jvm.memory.used
jvm.memory.max
jvm.gc.pause
jvm.threads.live
process.cpu.usage
system.cpu.usage
process.uptime
```

Nhãn cụ thể của từng metric (như `area`, `id`, `action`) cần đọc từ output. Không kết luận JVM bị memory leak chỉ vì heap used tăng: JVM có thể giữ heap và GC thu hồi theo chu kỳ. Cần xem xu hướng sau full/major GC, workload, metaspace, allocation rate và heap dump theo quy trình bảo mật.

## 24. Datasource pool metrics và nghẽn JDBC

Một HTTP request chậm có thể do Tomcat thread bận chờ connection từ JDBC pool. Với Spring Boot dùng HikariCP, các meter thường gặp là:

```text
hikaricp.connections.active
hikaricp.connections.idle
hikaricp.connections.pending
hikaricp.connections.max
hikaricp.connections.timeout
```

Tên và tính khả dụng phụ thuộc version HikariCP/Micrometer và auto-configuration. Nếu ứng dụng dùng **Tomcat-managed JNDI DataSource/DBCP 2** trên external Tomcat, các `hikaricp.*` không tự xuất hiện; cần kiểm tra binder, JMX MBeans hoặc exporter của pool thực tế.

Dấu hiệu nên quan sát kết hợp:

1. `http.server.requests` p95/p99 tăng.
2. Pool active gần max.
3. Pool pending/waiters tăng.
4. DB query latency, locks hoặc CPU cao.
5. Tomcat busy threads cũng tăng.
6. Lỗi timeout mượn connection xuất hiện trong application logs.

Không sửa nghẽn bằng cách tăng pool từ 20 lên 200 theo cảm tính: tổng connections trên nhiều node có thể vượt giới hạn DB và làm hệ thống chậm hơn.

## 25. Histogram, percentile và yêu cầu SLO

**Average latency** thường che giấu tail latency. Một API có 99 request hoàn thành dưới 100 ms nhưng 1 request mất 15 giây vẫn có trung bình tương đối thấp so với trải nghiệm người dùng tệ nhất.

Để tính p95/p99 từ Prometheus theo nhiều instance, cần **histogram buckets** phù hợp:

```properties
management.metrics.distribution.percentiles-histogram.http.server.requests=true
```

Có thể đặt ranh giới SLO buckets tùy yêu cầu và hỗ trợ của Spring Boot:

```properties
management.metrics.distribution.slo.http.server.requests=100ms,300ms,1s
```

Khi bật histogram, số series có thể tăng nhiều lần. Chọn buckets theo ngưỡng kinh doanh thay vì bật bừa trên mọi Timer.

Phân biệt:

- **Client-side percentile:** đo trong từng JVM/window rồi xuất percentile; không thể tổng hợp đơn giản thành percentile toàn cluster.
- **Histogram buckets:** cho phép Prometheus cộng lượng mẫu theo bucket qua nhiều instance rồi tính `histogram_quantile()`, trong giới hạn độ chính xác của bucket boundaries.
- **SLO compliance:** tỷ lệ requests đáp ứng ngưỡng, thường được tính từ histogram hoặc counter thích hợp.

Không có bucket series thì truy vấn `histogram_quantile` không thể tạo p95 từ không khí.

## 26. PromQL: throughput, tỷ lệ lỗi và latency

Ví dụ job Prometheus là `orders-web`; tên metric xuất phụ thuộc registry. Trước tiên xác minh thật có các series `http_server_requests_seconds_*` trên endpoint.

**Throughput trung bình trong 5 phút (requests/second):**

```promql
sum(
  rate(http_server_requests_seconds_count{job="orders-web"}[5m])
)
```

**Số requests bị 5xx mỗi giây:**

```promql
sum(
  rate(http_server_requests_seconds_count{
    job="orders-web",status=~"5.."
  }[5m])
)
```

**5xx error ratio (0 đến 1 khi có traffic):**

```promql
sum(rate(http_server_requests_seconds_count{
  job="orders-web",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    job="orders-web"
  }[5m])),
  0.001
)
```

`clamp_min` ở ví dụ giúp tránh chia cho 0 trong một số tình huống nhưng **không làm mất bài toán no traffic**: khi không có traffic, ratio không nên được xem là bằng chứng dịch vụ khỏe mạnh. Cần alert riêng cho target down/traffic bất thường.

**p95 HTTP duration từ histogram (giây):**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      job="orders-web"
    }[5m])
  )
)
```

Với nhiều routes/SLO khác nhau, nên nhóm theo `uri` hoặc dịch vụ thay vì trộn request nặng nhẹ vào một percentile toàn ứng dụng. Đồng thời cần loại các endpoint health/scrape ra khỏi SLO nếu policy yêu cầu, vì traffic giám sát có thể làm méo phân phối.

## 27. Cấu hình Prometheus scrape target

Một scrape config minh họa cho endpoint monitoring nội bộ có TLS hợp lệ:

```yaml
scrape_configs:
  - job_name: orders-web
    scrape_interval: 30s
    metrics_path: /actuator/prometheus
    scheme: https
    static_configs:
      - targets:
          - orders-web-metrics.internal.example.test:9443
        labels:
          environment: production
          team: checkout
```

Cấu hình chỉ minh họa cấu trúc scrape. Nó giả định endpoint metrics đã được bảo vệ trong mạng nội bộ, có TLS certificate đúng hostname và Prometheus được phép kết nối. Nếu backend đòi bearer token, basic auth hoặc mTLS thì phải cấu hình cơ chế xác thực/secret thích hợp, không ghi password thật vào file công khai.

Với external Tomcat WAR ở context `/orders`, cần điều chỉnh `metrics_path` (ví dụ `/orders/actuator/prometheus`) hoặc dùng reverse proxy có route metrics chuyên biệt.

Không đặt Prometheus `scrape_interval` quá dày khi endpoint có nhiều series/cardinality và hạ tầng yếu. Cần đo scrape duration, response bytes, sample count và hệ quả với JVM.

## 28. Xem và kiểm chứng dữ liệu xuất thực tế

Một workflow thực tế:

```bash
# Từ máy có quyền truy cập endpoint monitoring của staging.
curl -fsS http://127.0.0.1:8080/actuator/metrics

curl -fsS \
  http://127.0.0.1:8080/actuator/metrics/http.server.requests

curl -fsS \
  http://127.0.0.1:8080/actuator/prometheus
```

Tại Prometheus, kiểm tra target bằng các metric và truy vấn:

```promql
up{job="orders-web"}
```

Giá trị `up=1` nghĩa là **Prometheus scrape target thành công trong kỳ gần đây**, không có nghĩa ứng dụng hoàn thành yêu cầu nghiệp vụ hoặc database luôn khỏe. `up=0` có thể do service down, network/firewall, TLS/certificate, authentication, URL sai, scrape timeout hoặc endpoint trả lỗi.

Một counter chỉ xuất hiện sau khi có sự kiện tương ứng. Hãy gửi vài request hợp lệ ở staging để tạo `http.server.requests` hoặc business counter, rồi quan sát sự thay đổi qua nhiều scrape.

## 29. Dashboard RED và USE cho Tomcat

Hai khung tư duy hữu ích:

**RED** cho dịch vụ hướng request:

- **Rate:** số HTTP requests/giây.
- **Errors:** số/tỷ lệ requests bị lỗi, cần định nghĩa rõ 4xx hay 5xx.
- **Duration:** phân phối thời gian xử lý, p50/p95/p99.

**USE** cho tài nguyên:

- **Utilization:** mức dùng tài nguyên, ví dụ busy threads so với max threads hoặc heap used ratio.
- **Saturation:** mức xếp hàng/chờ, ví dụ JDBC pending hoặc connector queue.
- **Errors:** lỗi cấp tài nguyên như exhausted pool, failed connections.

Dashboard nên có hai tầng:

| Tầng | Panel đề xuất |
|---|---|
| Tổng quan dịch vụ | Request rate, 5xx ratio, p95/p99, availability và deploy markers |
| Tomcat/JVM | Busy/current threads, connections, heap/non-heap, GC pause, CPU, FD |
| Database | Pool active/idle/pending, borrow timeout, DB query duration |
| Business | Orders created/failed, processing duration, queue depth |
| Hạ tầng | Proxy 502/504, target `up`, scrape errors, node health |

Không hiển thị hàng trăm đường biểu diễn khó đọc trên dashboard on-call. Ưu tiên panel trả lời “dịch vụ có đang gây hại cho người dùng không, và cần điều tra lớp nào đầu tiên?”.

## 30. Thiết kế alert: dựa vào tác động, tránh nhiễu

Không phải cứ metric vượt ngưỡng tức thời là cần page người trực. Nên xác định alert theo tác động và thời gian duy trì.

Ví dụ Prometheus rule **minh họa** cho 5xx ratio, kết hợp điều kiện có traffic:

```yaml
groups:
  - name: orders-web.rules
    rules:
      - alert: OrdersHigh5xxRatio
        expr: |
          (
            sum(rate(http_server_requests_seconds_count{
              job="orders-web",status=~"5.."
            }[5m]))
            /
            clamp_min(
              sum(rate(http_server_requests_seconds_count{
                job="orders-web"
              }[5m])),
              0.001
            )
          ) > 0.05
          and
          sum(rate(http_server_requests_seconds_count{
            job="orders-web"
          }[5m])) > 1
        for: 10m
        labels:
          severity: warning
          service: orders-web
        annotations:
          summary: "HTTP 5xx ratio above 5% for 10 minutes"
```

Ý nghĩa: cảnh báo nếu error ratio cao hơn 5% trong khoảng thời gian yêu cầu và dịch vụ có tốc độ request đáng kể. **5%/10m/1 rps chỉ là ngưỡng ví dụ**, không phải SLO bắt buộc.

Những alert khác có thể cần:

- Scrape target `up=0` liên tục, nhưng phân biệt một target và toàn bộ replica.
- p95 latency vượt SLO.
- Tomcat busy threads duy trì gần max hoặc connection count bất thường.
- JDBC pending/timeout tăng.
- JVM GC pause kéo dài và heap occupancy bất thường.
- Cardinality/ingest size tăng đột biến.
- Business success rate sụt dù HTTP vẫn 200.

Tổ chức nên áp dụng `for` duration, grouping, silencing và runbook links để giảm alert fatigue. Không page chỉ dựa vào một sample CPU cao trong vài giây.

## 31. Tracing và Micrometer Observation: bổ sung cho metrics

Spring Boot hiện đại có thể dùng Micrometer Observation để tạo ngữ cảnh quan sát một thao tác; với các bridge/tracing exporter phù hợp, nó có thể liên kết metrics và traces.

Ví dụ mô hình:

```text
HTTP GET /orders/{id}
  ├── Observation: http.server.requests
  ├── Trace span: incoming HTTP request
  ├── JDBC span: SQL query (nếu được instrument)
  └── Logs: trace_id/request_id
```

Micrometer metrics **không tự biến thành tracing** chỉ vì thêm Actuator. Muốn trace cần chọn tracing implementation/exporter và kiểm soát sampling, context propagation, network và dữ liệu nhạy cảm.

Có thể dùng annotation như `@Observed` hoặc `@Timed` trong một số cấu hình, nhưng **không phải annotation nào cũng tự hoạt động trên mọi method**: có thể cần AOP/aspect, auto-configuration hoặc framework instrumentation tương ứng. Với thao tác quan trọng, đo bằng MeterRegistry/Observation API tường minh thường dễ xác minh hơn là chỉ thêm annotation mà không kiểm tra số liệu đầu ra.

Không dùng request ID làm metric tag để “nối” metrics và trace. Traces/logs mới là nơi mang các định danh có cardinality cao; metrics tổng hợp theo route, status và service.

## 32. Bảo vệ Actuator và metrics endpoint

Các endpoints vận hành có thể tiết lộ thông tin hạ tầng, cấu trúc route, runtime state và nội dung cấu hình nếu expose quá rộng. Bảo vệ theo nhiều lớp:

1. Chỉ expose **những endpoint thật sự cần**.
2. Giới hạn ingress metrics ở mạng monitoring hoặc kênh nội bộ đã kiểm soát.
3. Dùng authentication/authorization hoặc mTLS theo chính sách.
4. Với Spring Security, kiểm tra chính sách `SecurityFilterChain` thực tế của ứng dụng.
5. Không mặc định `management.server.port` riêng là firewall hoặc isolation.
6. Không đưa Actuator `env`, `configprops`, `heapdump` hoặc `threaddump` ra public khi không có nhu cầu và kiểm soát nghiêm ngặt.
7. Không dùng một endpoint metrics unauthenticated để phục vụ Internet chỉ nhằm giảm công cấu hình Prometheus.
8. Giới hạn rate và chi phí scrape, tránh endpoint trả payload quá lớn.
9. Bảo vệ credentials scrape trong secret manager hoặc cơ chế cấu hình được quản trị.
10. Theo dõi access logs của metrics endpoint và hoạt động bất thường.

Khi sử dụng Spring Security, một security chain tự định nghĩa có thể thay đổi auto-config security mặc định của Actuator. **Phải tự kiểm tra rằng metrics/actuator không vô tình public sau khi thêm custom SecurityFilterChain**.

Nếu external Tomcat host nhiều WAR, còn phải bảo vệ **Tomcat Manager/Host Manager/JMX remote** riêng; Actuator security của một WAR không bảo vệ các ứng dụng quản trị đó.

## 33. Dùng JMX để bổ sung chỉ số container external Tomcat

External Tomcat thường có JMX MBeans cho ThreadPool, GlobalRequestProcessor, Manager sessions và các thành phần container. Khi Micrometer trong WAR không bao phủ toàn bộ, có thể dùng exporter phù hợp để thu thập chúng.

Kiến trúc:

```mermaid
flowchart LR
    JVM["External Tomcat JVM"]
    MBEANS["Tomcat / JVM JMX MBeans"]
    EXPORT["JMX exporter / secured agent"]
    PROM["Prometheus"]
    WAR["WAR Micrometer endpoint"]
    JVM --> MBEANS --> EXPORT --> PROM
    JVM --> WAR --> PROM
```

Cần phân biệt:

- JMX MBeans chứa dữ liệu quản lý trong JVM; việc có MBean không đồng nghĩa tự có HTTP endpoint Prometheus.
- Exporter/agent phải có quyền đọc MBeans và cấu hình lọc tên/labels hợp lý.
- Không mở JMX remote port unauthenticated hoặc không mã hóa trên mạng công khai.
- Tránh scrape lặp JVM/process metrics từ nhiều ứng dụng và exporter nếu dashboard tổng hợp sai.
- Kiểm tra mapping tên MBean sang Prometheus metric names thực tế; không tự giả định chúng giống tên `tomcat.*` của Micrometer.

Nếu JVM chứa nhiều webapps, nên gắn `instance`, `host`, `connector` và `jvm_id` theo namespace có quản trị, không gắn nhãn user ID hoặc session ID.

## 34. Chi phí instrumentation và cardinality budget

Metrics có overhead:

- Mỗi meter/tổ hợp tags chiếm bộ nhớ trong registry.
- Histogram sinh nhiều bucket series.
- Scrape tạo CPU và network traffic.
- Prometheus lưu samples, index và chuỗi thời gian.
- Alert/query phức tạp có thể tiêu thụ CPU đáng kể ở backend.

Một budget thực tế nên đặt giới hạn cho:

| Hạng mục | Cần giới hạn/cảnh báo |
|---|---|
| Số metric names | Không để mỗi feature sinh hàng nghìn tên động |
| Số tag values | Không dùng IDs, URLs hoặc exception messages động |
| Histograms | Bật cho Timer có SLO rõ ràng, không bật toàn cục |
| Scrape interval | Chọn theo nhu cầu cảnh báo và chi phí |
| Payload size | Theo dõi kích thước response `/prometheus` |
| Active time series | Theo dõi tăng trưởng ở registry/Prometheus |
| Remote write/export buffer | Giới hạn dung lượng khi backend chậm |
| Retention | Xác định rõ hot data và archival policy |

Chẳng hạn một timer với 100 routes × 6 status × 5 methods × 20 buckets × 10 instances có thể tạo số series rất lớn, dù không phải mọi tổ hợp đều hiện hữu. Đây là lý do **route template và tag policy** phải được review như một phần của performance engineering.

## 35. Metrics bị thiếu: kiểm tra theo từng lớp

Nếu `/actuator/metrics` không có `http.server.requests` hoặc `tomcat.*`, đừng sửa cùng lúc quá nhiều cấu hình.

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
|---|---|---|
| `/actuator/prometheus` trả 404 | Registry Prometheus thiếu hoặc endpoint không expose | Dependencies, exposure, context path |
| `/actuator/metrics` trả 404 | Actuator/endpoint không expose hoặc URL sai | Spring Boot starter, management path |
| Request trả 401/403 | Endpoint được security chain bảo vệ | Credentials/roles/network policy |
| `http.server.requests` chưa có | Chưa có request được ghi nhận hoặc instrumentation khác biệt | Gửi traffic staging, inspect registry |
| Không có `tomcat.*` | MBean registry/binder không bật, version khác | Embedded/external, MBeans, Boot config |
| HikariCP metrics không có | App không dùng Hikari hoặc datasource không được instrument | DataSource implementation, binder |
| Prometheus `up=0` | Scrape lỗi, endpoint down, TLS/auth/path/timeout | Targets page, curl từ Prometheus |
| Metrics có nhưng không thấy bucket | Chưa bật histogram cho meter | Distribution config, inspect exposition |
| Nhiều series với URI động | Raw path bị dùng làm tag | Route template/MeterFilter |
| Số liệu nhiều lần sau deploy | Scrape lặp target hoặc nhiều WAR cùng JVM | Target labels, exporter topology |
| JVM process chỉ số bị cộng đôi | Metrics cùng JVM qua nhiều WAR | Scope và unique process identity |
| Timer count tăng, p95 trống | Không có histogram bucket phù hợp | `_bucket` existence và PromQL |
| Có traffic nhưng counter reset | Process restart/redeploy | `rate()`, process uptime/deploy markers |

Tập trung chẩn đoán theo thứ tự: **classpath/registry → Actuator exposure → HTTP routing/auth → metrics registration → scrape → PromQL/dashboard**.

## 36. Kiểm chứng sự chính xác của metrics

Một metric có thể tồn tại nhưng **sai ý nghĩa**. Những ví dụ cần test:

1. Gửi 10 request thành công, quan sát Counter/TIMER count tăng theo số request tương ứng sau scrape.
2. Gửi request lỗi có chủ đích ở staging, xem `status=500` hay status thực tế được đo.
3. Nếu một controller trả exception nhưng framework chuyển thành HTTP 200, error ratio dựa trên HTTP 5xx **không phát hiện lỗi nghiệp vụ**; cần business error metric.
4. Tạo tải chậm có kiểm soát và quan sát Timer duration/histogram.
5. Thử pool JDBC hết connection trong staging, xem pending/timeout và HTTP duration.
6. Restart ứng dụng, xác nhận Counter reset nhưng truy vấn `rate()` tiếp tục hợp lý sau đủ samples.
7. Đổi Context path và đảm bảo metrics/Prometheus scrape path được cập nhật.
8. Với external Tomcat, thử khi có hai WAR; xác minh container JVM metrics không bị dashboard cộng đôi.
9. Kiểm tra tags không chứa IDs, PII, raw SQL, request tokens.
10. Kiểm tra đo lường không gây latency đáng kể dưới tải thử.

**Không cần tạo payload gây hại** để test. Dùng endpoints staging, feature flags và dữ liệu mô phỏng.

## 37. Runbook điều tra Tomcat chậm bằng Micrometer

Giả sử người dùng báo API đặt hàng chậm, p95 tăng từ 200 ms lên 2 giây.

Quy trình gợi ý:

1. **Xác minh phạm vi:** dịch vụ nào, route nào, thời điểm nào, có deploy vừa diễn ra không.
2. **RED metrics:** throughput có tăng không, error ratio thay đổi thế nào, p95/p99 route nào bị ảnh hưởng.
3. **Tomcat threads:** busy threads, current threads và connector connections gần giới hạn chưa.
4. **JVM:** heap used, GC pause, CPU, file descriptors có bất thường không.
5. **JDBC:** pool active/pending và query latency có tăng không.
6. **Proxy/LB:** 502/504, upstream latency, retry, timeout.
7. **Application logs/traces:** tìm request ID hoặc trace ID cụ thể cùng thời điểm.
8. **So sánh node:** mọi replica cùng chậm hay chỉ một node.
9. **Giới hạn thay đổi:** giảm traffic, rollback release hoặc điều chỉnh resource sau khi xác định nguyên nhân.
10. **Đánh giá hậu sự cố:** bổ sung dashboard/alert, tránh chỉ tăng Tomcat maxThreads mà không giải quyết bottleneck DB.

Ví dụ: nếu `tomcat.threads.busy` cao, nhưng CPU thấp và JDBC pending tăng, bottleneck có thể là **chờ DB connection**, không phải Tomcat thiếu CPU. Tăng worker threads có thể khiến queue DB còn tắc hơn.

Ngược lại, nếu CPU và GC pause cao nhưng pool nhàn rỗi, cần xem allocation/GC/application CPU profile.

## 38. Bài thực hành: triển khai Actuator → Prometheus trên staging

**Mục tiêu:** xuất được metrics ứng dụng Spring Boot trên Tomcat, kiểm chứng một custom meter và phát hiện khác biệt khi dùng external Tomcat.

### Phần A: Embedded Tomcat

1. Tạo hoặc dùng một Spring Boot 3.x web application staging với embedded Tomcat.
2. Thêm `spring-boot-starter-actuator` và `micrometer-registry-prometheus` theo BOM.
3. Bật `health,metrics,prometheus` qua exposure config trên mạng nội bộ.
4. Thử `/actuator/metrics` và `/actuator/prometheus`.
5. Gửi 20–50 request hợp lệ vào một API được bảo vệ phù hợp.
6. Kiểm tra `http.server.requests` và các series Prometheus tương ứng.
7. Bật `server.tomcat.mbeanregistry.enabled=true`, xác minh Tomcat MBeans/metrics trên version đó.
8. Thêm `OrderCounters` và `OrderProcessingMetrics` theo các ví dụ trong bài.
9. Gửi sự kiện nghiệp vụ thành công/thất bại và kiểm tra count/timer thay đổi.
10. Bật histogram HTTP có chọn lọc và xác minh series bucket tồn tại.

### Phần B: Prometheus

11. Cấu hình Prometheus scrape endpoint staging với path, port và authentication đúng.
12. Truy vấn `up`, throughput, error ratio và p95 trên một quãng thời gian có traffic.
13. Tạo dashboard nhỏ gồm 5xx ratio, HTTP p95, Tomcat busy threads và JVM heap.
14. Thử tạm dừng endpoint metrics trên staging, quan sát `up=0` và cảnh báo.
15. Kiểm tra scrape response/series cardinality và chính sách bảo vệ endpoint.

### Phần C: External WAR

16. Build WAR có `SpringBootServletInitializer`, deploy trên external Tomcat staging.
17. Xác định Context path thật và đổi scrape path nếu cần.
18. So sánh ứng dụng metrics với MBeans/metrics ở mức Tomcat container.
19. Nếu deploy WAR thứ hai, xác minh không cộng hai bản copy process metrics của cùng JVM.
20. Ghi lại những meter tồn tại, binder thiếu, lý do và chiến lược exporter để giám sát container.
21. Dọn tài nguyên thử nghiệm, khôi phục config và ghi kết quả.

Không mở Actuator công khai, không dùng credentials production hay tạo tải quá mức trên môi trường chia sẻ khi thực hành.

## 39. Checklist production cho Micrometer và Spring Boot trên Tomcat

- [ ] Phân biệt Spring Boot embedded Tomcat với WAR external Tomcat trước khi cấu hình.
- [ ] Dependencies Actuator/Micrometer/Prometheus registry tương thích với Spring Boot BOM.
- [ ] Đã xác minh thật sự tồn tại `/actuator/metrics` và `/actuator/prometheus`.
- [ ] Management endpoint chỉ expose tối thiểu, có network restriction và authentication phù hợp.
- [ ] Không mặc định `management.server.port` bảo vệ endpoint trên external Tomcat.
- [ ] Nếu cần Tomcat MBeans, đã bật/kiểm tra registry và binder trên phiên bản thực tế.
- [ ] Tomcat/JVM metrics ở external container có chiến lược exporter/owner độc lập.
- [ ] Không cộng trùng JVM/process metrics khi một Tomcat chứa nhiều WAR.
- [ ] Có HTTP request count, error ratio và p95 latency theo route template.
- [ ] Histogram chỉ bật cho các Timer thực sự cần đo SLO.
- [ ] Có business metrics cho lỗi nghiệp vụ mà HTTP status không thể hiện.
- [ ] Các nhãn dùng tập giá trị có giới hạn; không dùng user ID, order ID, IP hoặc token.
- [ ] Có MeterFilter/tag policy và theo dõi series cardinality/scrape payload.
- [ ] Có theo dõi Tomcat threads/connections và JDBC pool active/pending khi khả dụng.
- [ ] Có JVM heap/non-heap, GC, CPU, thread và file descriptor metrics theo platform.
- [ ] Prometheus scrape job có path/port/TLS/auth/interval đúng, có monitoring `up`.
- [ ] Alert theo tác động người dùng và thời gian duy trì, không page vì một mẫu đơn lẻ.
- [ ] Dashboard RED/USE giúp phân biệt lỗi ứng dụng, Tomcat, JVM và DB.
- [ ] Có correlation giữa metric và log/trace bằng service, instance và thời gian, không gắn trace ID làm metric tag.
- [ ] Đã kiểm tra metrics sau restart, redeploy, rotation config và scale-out.
- [ ] Có budget cho cardinality, histogram, retention và chi phí truy vấn.
- [ ] Có runbook khi metrics thiếu, p95 tăng, busy threads cao hoặc pool cạn.
- [ ] Metrics và traces không chứa secrets/PII; truy cập backend observability có ACL.
- [ ] Có kiểm thử endpoint qua reverse proxy/TLS nhưng không để đường scrape bị Internet truy cập tùy ý.
- [ ] Đã xác định owner duy trì exporter, dashboards, alert rules và thay đổi version.
- [ ] Trước production đã chạy test tạo request/lỗi có kiểm soát và chứng minh số đo/alert phản ánh đúng hành vi.

**Micrometer là lớp đo lường trong ứng dụng Java; Actuator là cổng vận hành của Spring Boot; Prometheus/Grafana là hệ thu thập và quan sát dữ liệu theo thời gian.** Khi giám sát Tomcat, chìa khóa không phải bật càng nhiều metric càng tốt, mà là **đặt đúng ranh giới ứng dụng–container–JVM**, chọn tags ít cardinality, đo đủ HTTP latency/error và resource saturation, bảo vệ đường scrape, rồi dùng dashboard/alerts để nối số liệu với tác động thực tế của người dùng. Với WAR chạy trên Tomcat độc lập, luôn xác nhận riêng chỉ số của từng web application và chỉ số của container chung; đó là bước ngăn những kết luận sai phổ biến nhất trong giám sát Spring Boot/Tomcat production.
