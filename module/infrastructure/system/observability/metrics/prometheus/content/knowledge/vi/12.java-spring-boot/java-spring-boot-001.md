# Vai trò của thư viện Prometheus Java, Micrometer và Spring Boot Actuator

## 1. Bức tranh tổng thể: ba thành phần ở ba tầng khác nhau

Khi một nhóm phát triển muốn đưa metrics của dịch vụ Java/Spring Boot vào Prometheus, họ thường thấy nhiều tên thư viện:

- **Prometheus Java client**: công cụ instrumentation và exposition metrics cho ứng dụng Java, có API riêng để tạo Counter, Gauge, Histogram và các collector.
- **Micrometer**: lớp API đo lường (*metrics facade*) trung lập với backend. Ứng dụng ghi nhận `Counter`, `Timer`, `Gauge` và các loại meter khác thông qua `MeterRegistry`.
- **Spring Boot Actuator**: tập tính năng vận hành của Spring Boot, giúp tự động cấu hình Micrometer, đăng ký các chỉ số hạ tầng/JVM/web và cung cấp endpoint HTTP để người vận hành xem hoặc để Prometheus scrape.

Ba tên gọi này **không phải ba Prometheus server** và không nhất thiết là ba dependency phải thêm trực tiếp vào ứng dụng. Trong một ứng dụng Spring Boot phổ biến, luồng mặc định thường là:

```mermaid
flowchart LR
    A["HTTP request / business logic"] --> B["Spring Observations và Micrometer meters"]
    B --> C["MeterRegistry"]
    C --> D["micrometer-registry-prometheus"]
    D --> E["Prometheus Java client bên dưới registry"]
    E --> F["Actuator /actuator/prometheus"]
    F -->|"HTTP scrape"| G["Prometheus server"]
    G --> H["TSDB + PromQL + rules"]
    H --> I["Grafana / Alertmanager"]
```

Sơ đồ trên nhấn mạnh một mô hình tích hợp thông dụng, không phải khẳng định mọi metric từ ứng dụng đều đi qua tất cả các lớp này. Có thể sử dụng **Prometheus Java client trực tiếp** mà không dùng Micrometer; cũng có thể dùng Micrometer với nhiều monitoring backend khác ngoài Prometheus.

**Câu hỏi quan trọng nhất của bài học:** *Mỗi lớp chịu trách nhiệm gì, nên dùng lớp nào để tạo metric, lớp nào để công bố endpoint, và lớp nào thực sự thu thập/lưu trữ/truy vấn?*

Bài này thuộc chương **Java và Spring Boot** của module vận hành Prometheus. Trọng tâm là hiểu đúng ranh giới giữa instrumentation, registry, HTTP exposition, scrape, nhãn, PromQL và hệ thống lưu trữ TSDB.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt vai trò của Prometheus Java client, Micrometer, Spring Boot Actuator và Prometheus server.
2. Giải thích luồng từ hành vi ứng dụng đến `/actuator/prometheus` rồi thành time series trong Prometheus.
3. Xác định dependency nào cần cho ứng dụng Spring Boot và vì sao Actuator chưa đủ nếu thiếu registry Prometheus.
4. So sánh `/actuator/metrics` với `/actuator/prometheus`.
5. Dùng `MeterRegistry` để tạo metric nghiệp vụ và hiểu cách tên/tag chuyển sang Prometheus.
6. Biết khi nào nên cân nhắc Prometheus Java client trực tiếp và tránh đăng ký trùng metric giữa hai đường instrumentation.
7. Cấu hình một job scrape, kiểm tra `up` và phân tích metric HTTP latency bằng PromQL.
8. Nhận biết rủi ro cardinality, bảo mật endpoint và các vấn đề phiên bản thư viện.

## 2. Phân định trách nhiệm: ai tạo số liệu, ai thu thập, ai lưu?

Một metric thường trải qua năm giai đoạn:

1. **Đo sự kiện**: mã ứng dụng ghi nhận số đơn hàng, thời gian xử lý hoặc kích thước hàng đợi.
2. **Quản lý phép đo**: các thư viện instrumentation/registry giữ counter, timer, gauge và bộ nhãn.
3. **Xuất metrics qua HTTP**: một endpoint trả dữ liệu ở định dạng Prometheus/OpenMetrics phù hợp.
4. **Scrape**: Prometheus server chủ động kết nối endpoint theo lịch.
5. **Lưu và sử dụng**: Prometheus TSDB lưu series để PromQL, recording/alerting rules và Grafana truy vấn.

| Thành phần | Trách nhiệm chính | Không phải trách nhiệm chính |
| --- | --- | --- |
| **Prometheus Java client** | Tạo và quản lý metrics trong JVM; cung cấp thành phần exposition/collector | Không phải Prometheus TSDB server; không tự tổ chức scrape tất cả service |
| **Micrometer Core** | API meter và `MeterRegistry` trung lập backend; instrumentation ứng dụng/framework | Không tự cung cấp HTTP endpoint Prometheus nếu không có tích hợp phù hợp |
| **Micrometer Prometheus Registry** | Chuyển meters của Micrometer sang dạng Prometheus để scrape; tích hợp Java client bên dưới | Không thay thế Prometheus server |
| **Spring Boot Actuator** | Auto-configuration, tích hợp metrics có sẵn, endpoint quản trị như `health`, `metrics`, `prometheus` | Không phải backend lưu trữ và chạy PromQL |
| **Prometheus server** | Service discovery, scrape, relabeling, TSDB, PromQL, rules | Không thay ứng dụng tự biết ý nghĩa nghiệp vụ của một metric |
| **Grafana** | Dashboard và truy vấn nguồn dữ liệu, trực quan hóa | Không phải thư viện instrumentation gắn vào Spring Boot |
| **Alertmanager** | Nhận, nhóm, định tuyến và chuyển tiếp alert từ Prometheus | Không tự tạo metric trong JVM |

Một hiểu nhầm phổ biến là “đã thêm `spring-boot-starter-actuator` tức là dữ liệu đã nằm trong Prometheus”. Thực tế, cần **đường xuất metrics** ở ứng dụng, **cấu hình scrape** ở Prometheus và **kết nối mạng** giữa hai phía.

### 2.1. Mô hình pull

```text
Spring Boot instance
  GET /actuator/prometheus  ← Prometheus server hỏi mỗi 15s/30s
        |
        └─ Trả nội dung metrics của chính instance

Prometheus server
  scrape_configs → target instance
  TSDB → series theo job, instance, method, uri, status, ...
  PromQL → rate(), sum(), histogram_quantile()
```

Ứng dụng thường **không chủ động gửi metrics tới Prometheus server**. Prometheus gọi endpoint của từng instance. Điều đó ảnh hưởng cách cấu hình firewall, Kubernetes Service Discovery, HTTP path và nhãn `job`/`instance`.

Với workload batch rất ngắn, có thể cân nhắc Pushgateway hoặc các kiến trúc telemetry khác khi thật sự cần, nhưng đó là ngoại lệ cần thiết kế riêng; không biến mọi Spring Boot service thành một push client chỉ vì endpoint scrape chưa được cấu hình.

## 3. Prometheus Java client: instrumentation Java ở mức trực tiếp

**Prometheus Java client** là các thư viện Java do hệ sinh thái Prometheus cung cấp, dùng để tạo và đăng ký metrics, quản lý các series và phục vụ dữ liệu theo định dạng mà Prometheus scrape được.

Các khả năng thường gặp:

- **Counter:** giá trị tích lũy, thường tăng theo sự kiện.
- **Gauge:** giá trị có thể tăng/giảm như số tác vụ đang chờ.
- **Histogram:** thống kê phân phối độ trễ, kích thước payload, v.v.
- **JVM instrumentation:** thu thập các thông số runtime phổ biến với module tích hợp phù hợp.
- **Exposition:** đưa dữ liệu từ registry ra endpoint HTTP hoặc servlet, tùy module sử dụng.

Điểm mạnh của cách này là kiểm soát trực tiếp mô hình metrics theo API của Prometheus. Khi xây dựng **ứng dụng Java thuần**, exporter tùy chỉnh hoặc cần tính năng client đặc thù, đây có thể là lựa chọn phù hợp.

### 3.1. Phân biệt thế hệ client mới và simpleclient cũ

Trong tài liệu/libraries, bạn có thể gặp hai thế hệ API:

| Họ client | Ví dụ API | Ghi chú |
| --- | --- | --- |
| **Prometheus Java client 1.x** | `io.prometheus.metrics.core.metrics.Counter` | Thế hệ client mới, sử dụng bộ module `prometheus-metrics-*` |
| **Prometheus simpleclient 0.x** | `io.prometheus.client.Counter` | Họ API cũ; không nên mặc định kết hợp với client mới mà không kiểm tra tương thích |

Hai API trên trông gần giống tên class nhưng **không tương đương hoàn toàn**. Khi đọc một ví dụ trên Internet, phải xác định thế hệ dependency trước khi sao chép import, cách đăng ký collector và cách mở HTTP endpoint.

Các hướng dẫn Micrometer hiện đại cũng phân biệt:

- `micrometer-registry-prometheus`: tích hợp với **Prometheus Java client mới 1.x**.
- `micrometer-registry-prometheus-simpleclient`: tích hợp với **legacy simpleclient 0.x**.

Đây là **hai lựa chọn registry**, không phải hai dependency cần cài đồng thời cho cùng một ứng dụng. Lựa chọn theo BOM, phiên bản Spring Boot và nhu cầu tương thích.

### 3.2. Ví dụ minh họa client Java trực tiếp

Trong một ứng dụng Java thuần, với bộ dependency client mới và HTTP exporter tương ứng, API điển hình có dạng:

```java
import io.prometheus.metrics.core.metrics.Counter;
import io.prometheus.metrics.exporter.httpserver.HTTPServer;

public class StandaloneMetricsDemo {
    public static void main(String[] args) throws Exception {
        Counter jobs = Counter.builder()
                .name("batch_jobs_processed_total")
                .help("Number of processed batch jobs")
                .register();

        jobs.inc();

        HTTPServer server = HTTPServer.builder()
                .port(9400)
                .buildAndStart();

        System.out.println("Metrics exporter started");
        Thread.currentThread().join();
    }
}
```

Ví dụ biểu diễn **ý tưởng dùng client Java trực tiếp**: tự đăng ký counter và mở một HTTP exporter. Khi dùng thực tế, phiên bản API và dependency exporter cần khớp hướng dẫn của bộ client đang sử dụng. Phải xác minh endpoint, cổng và định dạng bằng `curl`. Không thêm ví dụ này nguyên xi vào một ứng dụng Spring Boot đã tự có `/actuator/prometheus` nếu không có lý do rõ ràng, vì dễ tạo hai đường xuất metrics và nhiều registry khác nhau.

**Thư viện client Java không tự cài Prometheus server.** Nó chỉ tạo và xuất dữ liệu từ tiến trình Java.

## 4. Micrometer: lớp facade để ứng dụng không bị khóa vào một backend

Micrometer cung cấp bộ khái niệm metrics chung:

- `MeterRegistry`: nơi đăng ký và quản lý meters.
- `Counter`: bộ đếm tích lũy.
- `Gauge`: đọc một giá trị tại thời điểm quan sát.
- `Timer`: đo thời gian và số lần của hoạt động.
- `DistributionSummary`: đo phân phối giá trị không nhất thiết là thời gian.
- `LongTaskTimer`: theo dõi các tác vụ còn đang chạy trong thời gian dài.
- `MeterFilter`: chấp nhận, từ chối, đổi tên/tag hoặc giới hạn meter ngay ở lớp registry.

Thay vì gọi API của một backend cụ thể:

```text
Business code → Micrometer Counter/Timer/Gauge
                        ↓
                  MeterRegistry
                     /      \
        Prometheus Registry  Registry backend khác
```

Nhờ đó, phần lớn mã nghiệp vụ **không phải thay đổi API instrumentation** khi nhóm vận hành thêm hoặc đổi monitoring backend. Tuy nhiên, các backend có khả năng dữ liệu khác nhau (histogram, histogram native, bước xuất, naming convention, tag handling), nên tính trung lập API **không đồng nghĩa đầu ra ở mọi backend giống hệt nhau**.

### 4.1. MeterRegistry là điểm tích hợp chính

Trong Spring Boot, cách dùng thông dụng là inject `MeterRegistry` do Spring quản lý:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class PaymentMetrics {
    private final MeterRegistry registry;

    public PaymentMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void accepted() {
        registry.counter("payments.accepted",
                "channel", "api").increment();
    }
}
```

Tên meter ở API Micrometer là `payments.accepted`; khi xuất sang Prometheus, nó thường được chuẩn hóa thành tên phù hợp như `payments_accepted_total` cho counter. Tên xuất thực tế phụ thuộc meter type, naming convention và phiên bản registry; không nên suy tên hoàn toàn từ cách thay mọi dấu chấm bằng gạch dưới.

Trong Spring Boot, nên inject registry do container quản lý thay vì tự khởi tạo một registry rời rạc trong nhiều bean. Như vậy auto-configuration, common tags, filters và endpoint Actuator cùng quan sát được các meters mong muốn.

### 4.2. Counter khác Timer và Gauge như thế nào?

| Loại meter | Câu hỏi thường gặp | Gợi ý PromQL |
| --- | --- | --- |
| Counter | Bao nhiêu sự kiện đã xảy ra, tốc độ bao nhiêu? | `rate(counter_total[5m])` |
| Timer | Bao nhiêu lần, tổng thời gian, phân phối độ trễ? | `rate(timer_seconds_count[5m])` và `_sum`/`_bucket` khi có |
| Gauge | Tại thời điểm quan sát còn bao nhiêu? | Instant query hoặc `max_over_time` |
| DistributionSummary | Phân phối kích thước, số byte mỗi request... | `_count`, `_sum`, `_bucket` tùy cấu hình |
| LongTaskTimer | Có bao nhiêu tác vụ lâu đang chạy và tổng thời gian hiện tại? | Phụ thuộc series exporter sinh ra |

**Không sử dụng Gauge để đếm request tích lũy** nếu cần tính `rate` có xử lý counter reset. Và không dùng Counter để biểu diễn queue depth vốn có thể giảm.

### 4.3. Timer và chuyện histogram

`Timer` thường ghi nhận count và tổng thời gian. Một biểu thức như:

```promql
sum(rate(checkout_operation_duration_seconds_sum[5m]))
/
sum(rate(checkout_operation_duration_seconds_count[5m]))
```

có thể tính **thời gian trung bình**, nếu registry xuất đúng các tên mẫu như ví dụ. Nhưng **p95 không suy ra từ count/sum**.

Để tính p95 theo PromQL với classic histogram, cần các `_bucket` và nhãn `le`. Micrometer có cấu hình phân phối như `publishPercentileHistogram()` hoặc service-level objective (SLO) buckets. Bật histogram làm tăng số series, nên chỉ bật cho timer thật sự cần latency distribution/SLO.

### 4.4. MeterFilter và quản trị cardinality

Micrometer có `MeterFilter` để giảm rủi ro tạo meters với nhãn vô hạn. Ví dụ:

```java
import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricsPolicy {
    @Bean
    MeterFilter limitUriTagValues() {
        return MeterFilter.maximumAllowableTags(
                "http.server.requests",
                "uri",
                100,
                MeterFilter.deny()
        );
    }
}
```

Đây là **hàng rào bảo vệ minh họa**, không thay cho thiết kế route template. Khi ngưỡng giá trị tag bị vượt, meter mới có thể bị từ chối; nếu filter quá chặt, sẽ mất dữ liệu cần thiết. Với HTTP instrumentation, ưu tiên lấy `uri`/route ở dạng **mẫu đã định tuyến** như `/api/orders/{id}`, không dùng raw path hoặc query string.

## 5. Spring Boot Actuator: tự động cấu hình và bề mặt vận hành HTTP

Spring Boot Actuator cung cấp các endpoint và tích hợp hỗ trợ vận hành ứng dụng. Khi các dependency phù hợp xuất hiện, Spring Boot:

1. Phát hiện Micrometer và cấu hình `MeterRegistry` phù hợp.
2. Đăng ký nhiều nhóm metrics cơ bản như JVM memory, GC, threads, CPU/process và một số thành phần framework.
3. Tích hợp observation/instrumentation cho HTTP server, HTTP clients và thư viện được hỗ trợ.
4. Cung cấp endpoint để xem metrics trong ứng dụng và endpoint để Prometheus scrape.
5. Hỗ trợ cấu hình exposure, common tags, distribution settings và các filter qua cấu hình/beans.

**Actuator không tự thay thế Prometheus server**: nó không thu thập từ hàng trăm Pod, không quản lý TSDB tập trung, không chạy PromQL recording/alerting rules như Prometheus.

### 5.1. Hai endpoint dễ bị nhầm lẫn

| Endpoint Spring Boot | Đầu ra | Dùng cho |
| --- | --- | --- |
| `/actuator/metrics` | JSON chẩn đoán danh sách/từng meter dưới tên Micrometer | Con người, công cụ kiểm tra meter nào có trong ứng dụng |
| `/actuator/prometheus` | Prometheus/OpenMetrics exposition tương thích registry | **Prometheus server scrape** |
| `/actuator/health` | Trạng thái health tùy cấu hình | Kiểm tra sức khỏe/readiness, không phải kho metrics |

Ví dụ:

```text
GET http://127.0.0.1:8080/actuator/metrics
→ JSON danh sách các meter như jvm.memory.used, http.server.requests

GET http://127.0.0.1:8080/actuator/metrics/http.server.requests
→ JSON thông tin measurements + availableTags

GET http://127.0.0.1:8080/actuator/prometheus
→ Dòng metric dạng jvm_..., process_..., http_server_requests_seconds_...
```

Prometheus scrape phải trỏ vào `/actuator/prometheus`, **không phải** `/actuator/metrics`. API `/actuator/metrics` không phải exposition format để Prometheus scrape trực tiếp.

Ngoài ra, nếu ứng dụng đổi `management.endpoints.web.base-path` hoặc dùng management context path/cổng riêng, URL thực tế phải được kiểm tra theo cấu hình đó.

### 5.2. Exposure là bước cần thiết

Actuator endpoint `prometheus` không được mở qua HTTP theo mặc định chỉ vì registry có trên classpath. Cần chủ động chọn endpoint nào được expose.

Ví dụ chỉ expose những endpoint cần cho bài học:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus,metrics"
```

Trong production, `metrics` là endpoint chẩn đoán thường không cần để Prometheus scrape; có thể chỉ expose `health,prometheus`. Không dùng `include: "*"` một cách tùy tiện, vì các Actuator endpoint khác có thể chứa thông tin nhạy cảm hoặc thao tác vận hành.

**Exposure không phải cơ chế xác thực/phân quyền**. Cần phân biệt “endpoint đã được bật HTTP” với “chỉ đối tượng được phép mới truy cập được”.

## 6. Chọn dependency cho ứng dụng Spring Boot

Trong mô hình Spring Boot + Micrometer + Prometheus phổ biến, có hai phần chức năng bắt buộc:

- **Actuator** để tích hợp quản trị/metrics trong Spring Boot.
- **Prometheus Micrometer registry** để tạo dữ liệu exposition Prometheus.

Với ứng dụng Spring Boot dùng dependency management/BOM của Spring Boot, thường không cần pin phiên bản Micrometer riêng lẻ. Ví dụ Maven dependencies (phần bên trong `<dependencies>` của `pom.xml`):

```xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-registry-prometheus</artifactId>
  <scope>runtime</scope>
</dependency>
```

Gradle Groovy DSL minh họa:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

Các ví dụ trên giả định project đã có Spring Boot plugin/parent hoặc BOM quản lý dependency, Java/Spring Web và cơ chế build phù hợp. Chúng **không phải toàn bộ `pom.xml`/`build.gradle` có thể chạy độc lập**.

### 6.1. Cần chú ý phiên bản Spring Boot và hệ client

Các bản Spring Boot/Micrometer khác nhau có thể thay đổi module, gói API, cấu hình export và auto-configuration. Điều cần phân biệt:

- **Spring Boot 3.x**: mô hình starter Actuator + registry Prometheus rất phổ biến.
- **Spring Boot 4.x**: hệ starter được module hóa thêm (ví dụ starter Micrometer metrics xuất hiện trong danh mục); khi tạo project hoặc nâng cấp, hãy theo đúng dependency và cấu hình của **minor/patch version đang dùng**.
- **Micrometer Prometheus registry mới**: `micrometer-registry-prometheus` đi với thế hệ Prometheus Java client 1.x.
- **Registry legacy**: `micrometer-registry-prometheus-simpleclient` đi với simpleclient 0.x; dùng khi có yêu cầu tương thích thật sự.

Không thêm đồng thời cả hai registry Prometheus mới và legacy chỉ để “cho chắc”. Một classpath chứa nhiều phiên bản/client exporter có thể tạo vấn đề tương thích, metric naming hoặc endpoint không mong muốn. Dùng BOM do Spring Boot quản lý và kiểm tra dependency tree khi có lỗi.

### 6.2. Nếu chỉ thêm Actuator thì sao?

Ứng dụng có thể xuất `/actuator/health` và có `/actuator/metrics` chẩn đoán tùy exposure. Nhưng `/actuator/prometheus` phụ thuộc registry Prometheus. Nếu thiếu `micrometer-registry-prometheus`, endpoint scrape có thể **không tồn tại** hoặc không sẵn sàng dù Actuator hoạt động.

Ngược lại, chỉ thêm Micrometer registry nhưng không có Actuator hoặc HTTP exposition tương ứng cũng **không đảm bảo** tồn tại URL `/actuator/prometheus`. Ở ứng dụng Java thuần, bạn phải dùng HTTP server/servlet/exporter phù hợp để công bố dữ liệu.

## 7. Lab tối thiểu: bật metrics cho ứng dụng Spring Boot

Giả sử đã có một ứng dụng Spring Boot Web đang chạy trên cổng `8080`. Không cần tạo thêm một Prometheus server bên trong cùng tiến trình.

### 7.1. Bước 1 — Thêm dependencies

Dùng Actuator và `micrometer-registry-prometheus` như ở phần trước, bảo đảm build theo phiên bản Spring Boot chính thức của project.

### 7.2. Bước 2 — Cấu hình application.yml

```yaml
server:
  port: 8080

spring:
  application:
    name: checkout-api

management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
  metrics:
    tags:
      application: checkout-api
      environment: lab
```

Ý nghĩa:

- `server.port`: cổng HTTP của ứng dụng trong lab.
- `spring.application.name`: tên logic ứng dụng; không tự đồng nghĩa với nhãn `job` trong Prometheus.
- `management.endpoints.web.exposure.include`: expose các endpoint được chọn.
- `management.metrics.tags`: thêm **common tags** vào các meters qua Micrometer.

Trong production, `environment`, `region`, `cluster` hoặc `application` nên có tập giá trị nhỏ và được quản trị. Tránh common tags chứa `request_id`/`user_id` hoặc tên Pod tự do cho mọi metrics.

### 7.3. Bước 3 — Khởi động ứng dụng và gọi endpoint

Khi ứng dụng đã chạy:

```bash
curl -i http://127.0.0.1:8080/actuator/health
curl -i http://127.0.0.1:8080/actuator/metrics
curl -i http://127.0.0.1:8080/actuator/prometheus
```

Kiểm tra:

- `/actuator/health` trả thông tin health theo cấu hình.
- `/actuator/metrics` liệt kê những meter đã được đăng ký.
- `/actuator/prometheus` trả nội dung metrics dạng text/OpenMetrics phù hợp và có các sample `jvm_...` hoặc `process_...` tùy phiên bản/runtime.

Ví dụ một phần exposition **chỉ minh họa**, không phải bản dump được bảo đảm trên mọi phiên bản:

```text
# HELP jvm_memory_used_bytes The amount of used memory
# TYPE jvm_memory_used_bytes gauge
jvm_memory_used_bytes{area="heap",application="checkout-api",environment="lab",id="G1 Eden Space"} 1234567
```

Tên metric, thứ tự nhãn, đơn vị, mô tả HELP và JVM memory pool thực tế phụ thuộc phiên bản JVM, framework, registry và dữ liệu hiện có. Đối chiếu endpoint thật thay vì copy biểu thức khớp cứng một tên runtime bất kỳ.

### 7.4. Nếu endpoint Prometheus trả 404

Rà soát lần lượt:

1. `spring-boot-starter-actuator` đã nằm trên runtime classpath chưa?
2. `micrometer-registry-prometheus` có được resolve đúng phiên bản qua BOM không?
3. `management.endpoints.web.exposure.include` có chứa `prometheus` không?
4. Endpoint có bị cấu hình `management.endpoint.prometheus.access`, exclude hay security rule chặn không?
5. `management.server.port` hoặc `management.endpoints.web.base-path` có thay đổi URL không?
6. Log startup có lỗi auto-configuration hoặc xung đột dependency không?

Nếu nhận **401/403** thay vì 404, ưu tiên kiểm tra authentication/authorization, không mặc định là thiếu dependency.

## 8. Kết nối Prometheus server với Spring Boot Actuator

Prometheus server cần một `scrape_config` biết nơi ứng dụng đang lắng nghe:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: spring-checkout
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - "127.0.0.1:8080"
        labels:
          environment: lab
```

Trong bài lab, Prometheus và Spring Boot được chạy **trực tiếp trên cùng máy**, nên `127.0.0.1:8080` là địa chỉ phù hợp. Nếu Prometheus chạy trong Docker/Kubernetes/VM, `127.0.0.1` chỉ ngữ cảnh mạng của tiến trình Prometheus; phải thay bằng địa chỉ reachable thật và xác minh firewall, Service Discovery, TLS hoặc credentials.

### 8.1. Ý nghĩa các nhãn trong Prometheus

Sau một lần scrape thành công, bạn thường thấy:

```promql
up{job="spring-checkout"}
```

Kết quả có thể có nhãn:

```text
job="spring-checkout"
instance="127.0.0.1:8080"
environment="lab"
```

- `job` đến từ `job_name` của Prometheus.
- `instance` thường đến từ địa chỉ target sau target relabeling nếu chưa đặt khác.
- `environment` là nhãn target thêm trong `static_configs.labels`.
- `application` được thêm từ **Micrometer common tag** trong ứng dụng, nên xuất trên các metrics do registry tạo; không mặc nhiên có trên `up` do Prometheus tự sinh.

Vì vậy, biểu thức:

```promql
up{application="checkout-api"}
```

có thể không trả kết quả nếu `application` chỉ được gắn ở phía Micrometer, còn nhãn target `up` không mang nó. Khi cần `application` nhất quán cho cả `up`, có thể thiết kế **target label** tương ứng ở Prometheus.

### 8.2. Phân biệt UP với khỏe về nghiệp vụ

`up=1` chỉ cho biết Prometheus scrape endpoint thành công. Nó **không chứng minh** database khỏe, API không lỗi hoặc business SLO đạt. Endpoint `/actuator/health` có ý nghĩa khác, còn tỷ lệ lỗi/latency cần metrics nghiệp vụ/HTTP và PromQL riêng.

Ngược lại, `up=0` nghĩa là lần scrape của target active thất bại; nguyên nhân có thể là DNS, mạng, cổng, HTTP status, auth, timeout, parse hoặc chính sách limits.

## 9. Tạo metric nghiệp vụ bằng Micrometer trong một Controller

Ví dụ một API xử lý yêu cầu tạo đơn hàng. Ta cần:

- Counter đếm đơn hàng được hệ thống chấp nhận.
- Timer đo thời gian xử lý operation.
- Cả hai sử dụng nhãn **ổn định**, không chứa customer ID hay order ID.

```java
package example.checkout;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final MeterRegistry registry;
    private final Counter acceptedOrders;
    private final Timer processingTimer;

    public OrderController(MeterRegistry registry) {
        this.registry = registry;

        this.acceptedOrders = Counter.builder("checkout.orders.accepted")
                .description("Accepted order creation requests")
                .tag("channel", "api")
                .register(registry);

        this.processingTimer = Timer.builder("checkout.order.processing")
                .description("Duration of order processing")
                .tag("operation", "create")
                .serviceLevelObjectives(
                        Duration.ofMillis(100),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(1)
                )
                .register(registry);
    }

    @PostMapping
    public ResponseEntity<Map<String, String>> createOrder() {
        Timer.Sample sample = Timer.start(registry);
        try {
            // Trong ứng dụng thật: validate input, gọi service, ghi transaction...
            acceptedOrders.increment();
            return ResponseEntity.ok(Map.of("status", "accepted"));
        } finally {
            sample.stop(processingTimer);
        }
    }
}
```

Đây là ví dụ Java trong Spring MVC nhằm minh họa API và đường xuất metrics, **không phải implement nghiệp vụ hoàn chỉnh**. Ở hệ thống thực, increment counter **chỉ khi** thao tác thật sự thành công theo định nghĩa metric; ở đây chỉ là request luôn được chấp nhận trong skeleton.

### 9.1. Điều xảy ra sau khi gọi POST

Gửi một số request:

```bash
curl -X POST http://127.0.0.1:8080/api/orders
curl -X POST http://127.0.0.1:8080/api/orders
```

Sau đó truy cập:

```bash
curl -fsS http://127.0.0.1:8080/actuator/prometheus
```

Theo naming convention của registry, bạn sẽ thấy các metric liên quan đến:

- `checkout.orders.accepted` — Counter.
- `checkout.order.processing` — Timer.
- Những meter HTTP server tự động của Spring Boot, nếu instrumentation thích hợp đã được cấu hình.

Định dạng Prometheus thường chuẩn hóa tên thành kiểu snake_case và gắn đơn vị/hậu tố phù hợp, ví dụ `checkout_orders_accepted_total` và các series timer như `checkout_order_processing_seconds_count`, `_sum`, và `_bucket` nếu histogram tương ứng được xuất.

**Tên thực tế phải được kiểm tra tại `/actuator/prometheus`.** Không viết dashboard production chỉ dựa vào tên suy đoán, vì naming convention và cấu hình có thể thay đổi giữa các bản Micrometer.

### 9.2. Một Counter không nên bị tạo lại tùy tiện

Đoạn constructor trên đăng ký các meter một lần, dùng lại trong các request. Nếu mỗi request gọi:

```java
registry.counter("checkout.orders.accepted", "order_id", orderId).increment();
```

bạn có thể tạo rất nhiều meter/series theo từng đơn hàng. Đây là **anti-pattern** vì `order_id` thường có số giá trị rất lớn. Dùng Counter chung cho operation/channel hoặc phân khúc hữu hạn; muốn điều tra một đơn hàng cụ thể, chuyển sang logs/traces và kiểm soát thông tin nhạy cảm.

### 9.3. Timer và SLO buckets trong ví dụ

`serviceLevelObjectives(100ms, 300ms, 1s)` thể hiện các ngưỡng quan trọng cho latency. Khi cấu hình registry/buckets tương ứng xuất series `_bucket`, bạn có thể đo tỷ lệ request nằm dưới ngưỡng và ước lượng phân vị.

Không nhầm ngưỡng SLO với lời hứa “một histogram luôn có đúng ba bucket”. Exporter có thể cung cấp thêm bucket khác hoặc thay đổi theo kiểu registry và cấu hình. Cần quan sát những giá trị `le` thực tế.

### 9.4. Tương tác với metrics HTTP tự động

Spring Boot có thể tự đo HTTP server requests dưới meter `http.server.requests`. Timer custom `checkout.order.processing` đo **phạm vi operation** mà code bắt đầu/kết thúc trong Controller. Đây không nhất thiết giống thời gian end-to-end HTTP từ lúc kết nối đến khi response hoàn tất.

Khi thiết kế SLO, định nghĩa rõ:

- SLI đo **request latency end-to-end** hay thời gian xử lý operation?
- Có tính cả request lỗi, timeout và request chưa vào controller không?
- Nhãn `uri` do framework tạo có được chuẩn hóa theo route template không?
- Histogram buckets của loại timer nào mới phục vụ truy vấn percentile/SLO?

Không dùng hai timer khác phạm vi như thể chúng là một metric giống nhau.

## 10. HTTP server metrics tự động: tên và tag cần hiểu

Trong nhiều cấu hình Spring Boot có Micrometer/Observation thích hợp, metric cho HTTP server được định danh ở cấp Micrometer bằng:

```text
http.server.requests
```

Khi xuất qua Prometheus, tên series có thể xuất hiện dưới dạng:

```text
http_server_requests_seconds_count{method="POST",uri="/api/orders",status="200",...}
http_server_requests_seconds_sum{method="POST",uri="/api/orders",status="200",...}
```

Đây là ví dụ cho những phiên bản/thiết lập xuất timer ở định dạng kiểu classic. **Số meter, tên tag và nội dung chính xác phải kiểm tra trên runtime cụ thể.** Không mặc định mọi ứng dụng đã bật histogram buckets hoặc mọi loại HTTP framework có cùng behavior.

Những tag thường quan trọng:

| Tag | Câu hỏi trả lời | Cần chú ý |
| --- | --- | --- |
| `method` | GET, POST, PUT... | Tập giá trị tương đối nhỏ |
| `uri` hoặc `route` | Endpoint nào chậm/lỗi? | Phải là **route template**, không phải URL chứa ID |
| `status` | HTTP status nào? | Có thể tổng hợp thành status class |
| `exception` / outcome | Nhóm lỗi nào? | Phụ thuộc framework/observation convention |
| `application` | Dịch vụ logic nào? | Có thể là common tag được kiểm soát |
| `instance` | Replica nào? | Thường là target label Prometheus, không cần tự thêm theo mỗi request |

### 10.1. Không dùng raw URI làm tag

Hai URL:

```text
GET /api/orders/1001
GET /api/orders/1002
```

nên cùng gắn một giá trị route template:

```text
uri="/api/orders/{id}"
```

Nếu thay bằng `uri="/api/orders/1001"` và `uri="/api/orders/1002"`, cardinality tăng theo số đơn hàng. Nếu đưa `request_id`, `user_id`, IP hoặc query string vào tag, rủi ro còn lớn hơn.

Spring MVC/Framework thường có thông tin route pattern sau khi matching. Ưu tiên convention/framework instrumentation lấy pattern này, đồng thời kiểm tra hành vi của 404/unmatched routes vì middleware custom đôi khi rơi về raw path.

### 10.2. Counter và histogram là dữ liệu tổng hợp, không phải sự kiện

Một HTTP timer/counter không giữ đầy đủ lịch sử từng request. Muốn biết request cụ thể nào lỗi, dùng structured log và tracing có correlation ID.

Khi tích hợp Micrometer Tracing, metrics có thể liên kết với trace thông qua **exemplars** nếu phiên bản exporter, format, tracing context và Prometheus/Grafana hỗ trợ. Exemplar không phải là việc thêm `trace_id` vào mọi time series labelset.

## 11. PromQL từ metrics của Spring Boot

Sau khi xác nhận tên thật ở `/actuator/prometheus`, giả sử ứng dụng xuất các series classic tương tự:

```text
http_server_requests_seconds_count
http_server_requests_seconds_sum
http_server_requests_seconds_bucket
```

### 11.1. Request rate theo route

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{job="spring-checkout"}[5m])
)
```

Đây là số HTTP requests/giây trung bình trong cửa sổ 5 phút, nhóm theo giá trị `uri` đã được chuẩn hóa.

### 11.2. Tỷ lệ HTTP 5xx

Ví dụ cách nhóm theo job:

```promql
sum by (job) (
  rate(http_server_requests_seconds_count{
    job="spring-checkout",
    status=~"5.."
  }[5m])
)
/
sum by (job) (
  rate(http_server_requests_seconds_count{job="spring-checkout"}[5m])
)
```

Điều kiện regex `5..` minh họa HTTP status dạng ba chữ số bắt đầu bằng 5. Phải kiểm tra label `status` thực sự có định dạng đó. Tỷ lệ có thể không có kết quả khi chưa có request hoặc mẫu số không tồn tại/bằng 0; cần quy tắc ngưỡng lưu lượng và xử lý no-data rõ ràng khi đưa vào alert.

### 11.3. Latency trung bình

```promql
sum by (uri) (
  rate(http_server_requests_seconds_sum{job="spring-checkout"}[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count{job="spring-checkout"}[5m])
)
```

Giá trị là giây/request. Đây là **mean**, không phải p95. Nếu một số route không có traffic trong cửa sổ, biểu thức có thể không có kết quả có nghĩa.

### 11.4. P95 từ classic histogram

Chỉ dùng nếu timer thực sự xuất `_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (uri, le) (
    rate(http_server_requests_seconds_bucket{
      job="spring-checkout"
    }[5m])
  )
)
```

Nhãn `le` bắt buộc được giữ khi tổng hợp classic histogram. Nếu chưa bật histogram hoặc tên metric khác, query rỗng không có nghĩa Prometheus bị lỗi — có thể chỉ là ứng dụng chưa xuất series bucket.

### 11.5. Tỷ lệ dưới ngưỡng SLO

Giả sử thật sự có bucket `le="0.3"`:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_bucket{
    job="spring-checkout",
    le="0.3"
  }[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="spring-checkout"
  }[5m])
)
```

Kết quả là tỷ lệ requests trong histogram có thời gian không quá khoảng 0,3 giây cho từng route, nếu bucket được thiết kế phù hợp và các series nhãn được tổng hợp đúng.

Với timer custom `checkout.order.processing` có những tên bucket khác, query phải đổi theo metric thực tế. Không dùng nhầm histogram HTTP server để trả lời câu hỏi về operation-specific timing.

## 12. Observability, Observation API và tracing liên quan thế nào?

Trong các thế hệ Spring Boot hiện đại, nhiều chỗ instrumentation framework tích hợp **Micrometer Observation API**:

```text
HTTP request
    ↓
Observation start/stop + context
    ↓
Metrics observation handler → MeterRegistry
Tracing observation handler → tracing system (nếu cấu hình)
    ↓
Metrics + traces liên kết khi có ngữ cảnh phù hợp
```

Điều này giúp một điểm instrumentation có thể tạo metrics và traces theo các handler tương ứng. Tuy nhiên:

- **Observation không đồng nghĩa mọi event tự động có trace**. Cần tracing implementation/exporter và chính sách sampling.
- **Micrometer Tracing không tự làm Prometheus server scrape thành công**. Prometheus vẫn cần cấu hình target và endpoint.
- **Metric tags không giống trace attributes**. Trace có thể mang nhiều dữ liệu cụ thể hơn; metrics cần các nhãn ít giá trị để tránh high cardinality.
- **Exemplars** cho phép tham chiếu từ histogram metric sang trace điển hình khi các thành phần hỗ trợ, không được kỳ vọng mặc định trên mọi cấu hình.

Nếu ứng dụng Spring Boot đã dùng Observation cho HTTP server, không nên thêm trùng một filter ghi Timer HTTP toàn phần giống hệt chỉ để “có metrics”; nó có thể tạo series lặp về ngữ nghĩa hoặc tăng chi phí. Thêm custom metric chỉ khi nó trả lời một câu hỏi mới.

## 13. Kịch bản nào nên dùng Prometheus Java client trực tiếp?

Hầu hết Spring Boot applications có thể bắt đầu bằng **Micrometer + Actuator + registry Prometheus**. Tuy nhiên, có những trường hợp chủ động chọn client Prometheus Java trực tiếp:

1. **Ứng dụng Java không dùng Spring Boot**: tự quản lý lifecycle, registry và HTTP endpoint.
2. **Custom exporter** dành cho hệ thống thứ ba: đọc thông tin bên ngoài rồi phát metrics theo mô hình Prometheus.
3. **Cần tính năng đặc thù của Prometheus Java client** chưa được facade/registry đang dùng hỗ trợ đầy đủ.
4. **Hệ thống legacy** đã có instrument với simpleclient và chưa có kế hoạch chuyển.
5. **Yêu cầu format hoặc metric type chuyên biệt** mà nhóm đã xác minh hỗ trợ của client và Prometheus server.

Bảng quyết định:

| Tiêu chí | Micrometer + Actuator | Prometheus Java client trực tiếp |
| --- | --- | --- |
| Spring Boot HTTP service thông thường | **Ưu tiên** | Có thể dùng nhưng thêm công sức tích hợp |
| Đo metric nghiệp vụ Counter/Timer/Gauge | Thuận tiện, vendor-neutral | Có thể làm với API client trực tiếp |
| Metrics JVM/framework tự động | Có qua Spring Boot/Micrometer binders | Có thể dùng module JVM instrumentation riêng |
| Endpoint HTTP trong Spring | `/actuator/prometheus` được auto-config khi đủ dependency và expose | Cần cấu hình endpoint/servlet/exporter riêng hoặc adapter phù hợp |
| Dùng nhiều monitoring backend | Thuận tiện qua nhiều registries | Tập trung hơn vào Prometheus |
| Tính năng chỉ có ở Java client | Có thể chưa hỗ trợ/khác mapping | Có thể kiểm soát trực tiếp hơn |
| Nguy cơ trùng khi thêm vào Boot đã dùng Micrometer | Ít nếu chỉ dùng một registry do Spring quản lý | Tăng nếu đồng thời tạo registry/endpoint riêng và ghi các metric trùng tên |

### 13.1. Tránh “hai nguồn sự thật” trong cùng một JVM

Một lỗi thiết kế:

```text
Business code ─→ Micrometer MeterRegistry ─→ /actuator/prometheus
           └─→ Prometheus Java client riêng ─→ /metrics
```

Nếu cả hai cùng phát `http_requests_total` cho một tập requests, Prometheus có thể scrape hai endpoint và vô tình đếm trùng traffic. Nếu cùng metric name/labelset đi vào một target series, còn có khả năng va chạm hoặc xử lý ingest không như mong đợi.

Trong một hệ thống có cả hai API vì tương thích legacy:

- Xác định **owner** của từng nhóm metric.
- Quy định endpoint nào được Prometheus scrape.
- Tránh phát trùng tên metric và trùng ngữ nghĩa.
- Test count/sum/buckets và nhãn khi nâng cấp.
- Có lộ trình migration rõ ràng sang một API/registry phù hợp.

Không tự đăng ký Collector của client trực tiếp rồi mặc định nó sẽ xuất hiện trong Actuator registry; điều đó còn phụ thuộc registry và cơ chế bridge tương ứng.

## 14. Phân biệt metric name trong Micrometer và tên Prometheus

Micrometer thường dùng tên meter theo dạng có dấu chấm:

```text
jvm.memory.used
http.server.requests
checkout.order.processing
```

Trong Prometheus exposition, tên được normalize theo naming convention của registry, ví dụ:

```text
jvm_memory_used_bytes
http_server_requests_seconds_count
checkout_order_processing_seconds_sum
```

Những tên trên là minh họa thường gặp. Tùy meter type, đơn vị, client, registry và version, hậu tố `_seconds`, `_bytes`, `_total`, `_count`, `_sum` và `_bucket` được sinh theo quy tắc riêng.

### 14.1. Vì sao /actuator/metrics dùng tên khác?

`/actuator/metrics` là endpoint **diagnostics cho Micrometer meters**. Để tìm thông tin meter JVM, tên thường dùng ở đây có dạng:

```text
GET /actuator/metrics/jvm.memory.used
```

Trong khi PromQL có thể truy vấn:

```promql
jvm_memory_used_bytes{job="spring-checkout"}
```

Dùng `/actuator/metrics/jvm_memory_used_bytes` có thể không tìm ra meter, vì endpoint này mong đợi **tên Micrometer ban đầu**, không phải tên Prometheus sau khi normalize.

### 14.2. Giữ nhất quán tên và đơn vị

Nguyên tắc thiết kế:

- Không tạo hai metric khác nghĩa nhưng cùng tên Prometheus sau normalization.
- Đặt `Timer` cho duration và đơn vị rõ ràng, tránh tự xuất milliseconds dưới tên `*_seconds`.
- Dùng Counter cho sự kiện tăng, không dùng Gauge giả counter.
- Chọn ít nhãn có ý nghĩa; một metric phải diễn đạt được trong một câu.
- Khi thay đổi schema, đánh giá impact lên dashboard, alerts, recording rules và chuỗi lịch sử.

Không dựa vào việc chỉnh tên bằng regex ở Prometheus như phương án chính để sửa instrumentation sai. Sửa tên/đơn vị tại nguồn luôn dễ bảo trì hơn.

## 15. Bảo mật endpoint và phân quyền mạng

`/actuator/prometheus` có thể tiết lộ:

- JVM/process memory và resource usage.
- Tên ứng dụng, phiên bản hoặc vùng triển khai nếu được gắn tag.
- Tên route, status, exception groups.
- Một số metric tùy chỉnh có thông tin nội bộ hoặc nhãn không phù hợp.

Do đó **không mặc định expose endpoint trên Internet công khai**.

Một số phương án vận hành:

| Môi trường | Cách bảo vệ thường phù hợp |
| --- | --- |
| Chạy binary/localhost để học | Chỉ lắng nghe interface cục bộ hoặc giới hạn firewall |
| Kubernetes | Service/Pod metrics chỉ truy cập trong cluster, NetworkPolicy và RBAC phù hợp |
| VM/bare metal | Mạng quản trị, firewall, TLS và xác thực nếu đường truyền không được tin cậy |
| Spring Security hiện diện | Quy tắc truy cập dành riêng cho Actuator, có kiểm thử 401/403/200 |

Có thể tách cổng quản trị qua `management.server.port`, nhưng tách cổng **không tự bảo vệ** endpoint; vẫn cần chính sách mạng và xác thực. Nếu Prometheus và ứng dụng ở các network namespace khác nhau, phải bảo đảm endpoint reachable từ phía Prometheus.

Ví dụ định nghĩa cổng quản trị **chỉ để minh họa cấu hình**:

```yaml
management:
  server:
    port: 9091
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
```

Khi dùng cấu hình này, Prometheus cần scrape `HOST:9091/actuator/prometheus`, không còn mặc định là `HOST:8080/actuator/prometheus`. Trước khi áp dụng, xác minh host/interface bind và chính sách auth.

### 15.1. Exposure không đồng nghĩa discovery

Bật `/actuator/prometheus` chưa có nghĩa Prometheus biết có target. Trong Kubernetes, cần cơ chế Service Discovery hoặc cấu hình `static_configs`/`file_sd_configs`; có thể dùng relabeling để lọc đúng namespace, service, port và môi trường.

Tương tự, Prometheus discovery tìm thấy Pod chưa bảo đảm endpoint có quyền truy cập hoặc registry đã được cấu hình. Cần kiểm tra từng lớp.

## 16. Cardinality và chi phí của metrics Java

Micrometer có thể tạo nhiều meters nếu được gọi cùng tên nhưng bộ tag khác nhau. Prometheus tiếp tục xem mỗi tổ hợp nhãn là một time series riêng.

Ví dụ tốt:

```text
checkout_orders_accepted_total{channel="api",application="checkout-api"} 1254
checkout_orders_accepted_total{channel="web",application="checkout-api"} 731
```

Ví dụ xấu:

```text
checkout_orders_accepted_total{
  user_id="u-428193",
  order_id="o-918273",
  request_id="r-857392"
} 1
```

Mỗi người dùng/đơn hàng/request có thể tạo một labelset mới. Nhìn từ ứng dụng Java:

- Micrometer/registry có thể quản lý ngày càng nhiều meter IDs.
- Exporter phải tạo response `/actuator/prometheus` ngày càng lớn.
- Prometheus phải parse/ingest nhiều series.
- TSDB, query, remote write và Grafana có chi phí tăng.
- Các thông tin nhận diện có thể xuất hiện trong endpoint và hệ thống lưu trữ.

**Không dùng hash của user ID làm giải pháp mặc định**: hash khác nhau cho mỗi user vẫn có cardinality cao và có thể rủi ro về tính liên kết dữ liệu.

### 16.1. Ba nguyên tắc thiết kế tag

1. **Có câu hỏi vận hành rõ ràng.** Ví dụ: “Tỷ lệ lỗi theo HTTP route là bao nhiêu?”
2. **Có tập giá trị hữu hạn/kiểm soát được.** Ví dụ: `method`, `status_class`, route template.
3. **Không chứa định danh request hoặc thông tin nhạy cảm.** Đưa dữ liệu chi tiết sang logs/traces khi phù hợp.

### 16.2. Histogram làm tăng số series

Khi bật classic histogram, mỗi tổ hợp tag có thêm nhiều `_bucket`, cộng `_sum` và `_count`. Vì vậy cần cân nhắc:

- Số route/method/status khác nhau.
- Số replica và môi trường.
- Số buckets thật sự cần cho SLO.
- Cửa sổ truy vấn PromQL và nhu cầu percentile.
- Dung lượng TSDB/remote storage.

Không bật `percentiles-histogram` cho tất cả timers với mọi tag nếu chưa đo tác động. Và không trung bình hóa trực tiếp các p95 theo replica để tính “p95 toàn dịch vụ”; muốn gộp nhiều replica, dùng histogram buckets phù hợp và `histogram_quantile`.

## 17. Các lỗi tích hợp thường gặp và cách khoanh vùng

| Hiện tượng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| `/actuator/health` chạy nhưng `/actuator/prometheus` trả 404 | Thiếu registry Prometheus, endpoint chưa expose hoặc bị hạn chế access | Kiểm tra dependencies, exposure, access, base path |
| `/actuator/prometheus` trả 401/403 | Security policy yêu cầu auth | Kiểm tra Spring Security và credentials của Prometheus |
| `/actuator/metrics` có meter nhưng `/actuator/prometheus` không có | Registry/exporter chưa cấu hình hoặc meter chưa phù hợp | Xem registry beans, runtime classpath và response thật |
| Prometheus `up=0` | Sai target/port/path, timeout, auth, network, TLS hoặc parse | Xem Targets `lastError` và thử curl từ máy Prometheus |
| Prometheus `up=1` nhưng custom metric chưa thấy | Meter chưa được đăng ký hoặc code path chưa chạy; query sai tên | Gọi endpoint nghiệp vụ, xem Actuator metrics và exposition |
| Tìm `http.server.requests` bằng PromQL không có kết quả | Chưa dùng tên đã normalize | Kiểm tra `/actuator/prometheus` và tên `http_server_requests_*` tương ứng |
| Query p95 rỗng | Chưa xuất `_bucket`, sai tên metric hoặc cửa sổ không đủ samples | Xem histogram config, buckets, scrape interval và `rate` |
| Nhiều series cùng chức năng | Dùng hai registry/collector hoặc double instrumentation | Rà soát nguồn instrumentation, dependency tree, endpoints |
| JVM metric không đúng như tutorial | JVM/runtime/framework hoặc Micrometer version khác | Đọc endpoint thật và tài liệu phiên bản đang dùng |
| Bộ nhớ ứng dụng tăng sau khi thêm tags | Tag động như user/order/request ID tạo quá nhiều meter | Bỏ tag động, dùng template và giới hạn cardinality |
| Target scrape chậm | Exposition quá nhiều metrics hoặc app quá tải | Xem `scrape_duration_seconds`, response size và JVM CPU |
| Dashboard/alert đổi tên metric sau nâng cấp | Thay naming convention hoặc registry/client | Kiểm tra diff exposition trước/sau rollout, cập nhật rules |
| Prometheus container không kết nối được `127.0.0.1:8080` | Loopback container không trỏ về host chạy Spring Boot | Dùng DNS/Service/IP trong mạng phù hợp |
| Dữ liệu HTTP có route mang ID thực | Custom convention lấy raw path | Sửa instrumentation dùng route template, kiểm tra unmatched routes |
| Counter HTTP trông reset liên tục | Scrape qua load balancer đổi Pod mỗi lần | Scrape từng instance/Pod và tổng hợp bằng PromQL |

### 17.1. Chuỗi kiểm tra từ gần ứng dụng đến Prometheus

1. **Dependency:** có đúng Actuator và registry Prometheus? Có đang trộn client mới/legacy không?
2. **Auto-configuration:** `MeterRegistry` được Spring quản lý có đăng ký meter không?
3. **Application behavior:** code có thực hiện operation tạo Counter/Timer không?
4. **HTTP exposition:** `/actuator/prometheus` thực sự trả metrics với tên, tag mong đợi không?
5. **Network và security:** Prometheus có kết nối được endpoint từ ngữ cảnh mạng của nó không?
6. **Discovery và scrape config:** job/instance/path/port có đúng không?
7. **Targets:** `up` là 1 hay 0, `lastError` báo gì?
8. **TSDB/PromQL:** metric có được ingest và query theo đúng tên/labelset không?
9. **Dashboard/rules:** biểu thức có đúng metric family, bucket và phạm vi thời gian không?

Chạy `promtool check config` chỉ xác minh phần cấu hình Prometheus, **không thể thay thế** việc kiểm tra endpoint Spring Boot và dependency runtime.

## 18. Bài thực hành tổng hợp: từ API Java đến Grafana

Bài thực hành này dành cho môi trường lab. Giả sử có Spring Boot Web application với endpoint `POST /api/orders` và có thể chạy Prometheus server cục bộ.

### 18.1. Thực hiện

1. Thêm dependency Actuator và `micrometer-registry-prometheus` theo BOM Spring Boot đang dùng.
2. Cấu hình exposure `health,metrics,prometheus` trong `application.yml`.
3. Inject `MeterRegistry`, tạo một `Counter` và một `Timer` với tags hữu hạn trong API.
4. Khởi động app và gọi API nhiều lần.
5. Kiểm tra `/actuator/metrics` để thấy tên meter Micrometer.
6. Kiểm tra `/actuator/prometheus` để thấy metric exposition và tên sau normalization.
7. Cấu hình Prometheus scrape `/actuator/prometheus`.
8. Xác minh `up{job="spring-checkout"} == 1` sau các lần scrape thành công.
9. Truy vấn request rate và latency trung bình, rồi p95 nếu timer có histogram buckets.
10. Kiểm tra Grafana dashboard đọc cùng datasource Prometheus, không lấy `/actuator/metrics` làm Prometheus datasource.

### 18.2. Kỳ vọng và phép kiểm tra

| Thử nghiệm | Dấu hiệu đạt |
| --- | --- |
| Actuator được cấu hình | `GET /actuator/health` trả HTTP thích hợp |
| Registry Prometheus có trên runtime | `GET /actuator/prometheus` có metrics exposition |
| Counter custom hoạt động | Giá trị tăng khi gọi endpoint nghiệp vụ, không phát sinh order_id tags |
| Timer custom hoạt động | Có các series hoặc meter về số lần/tổng thời gian |
| Prometheus scrape thành công | Job/target xuất hiện trong Targets, `up=1` |
| PromQL dùng đúng tên | Query có series phù hợp sau một số lần scrape |
| Histogram p95 | Chỉ truy vấn khi có `_bucket`/`le` hoặc loại histogram khác có cú pháp tương ứng |
| Bảo mật hợp lý | Endpoint metrics không mở công khai không kiểm soát |

### 18.3. Câu hỏi tự đánh giá

**Câu 1.** Tại sao chỉ thêm `micrometer-registry-prometheus` không chắc có `/actuator/prometheus`?

*Gợi ý:* Registry quản lý cách xuất metrics nhưng endpoint HTTP Actuator cần auto-configuration và exposure phù hợp.

**Câu 2.** Vì sao Spring Boot Actuator không phải Prometheus server?

*Gợi ý:* Actuator chạy trong ứng dụng và xuất endpoint; Prometheus server mới tổ chức scrape, TSDB và PromQL/rules.

**Câu 3.** Khi nào nên chọn Prometheus Java client trực tiếp thay vì Micrometer?

*Gợi ý:* Java thuần/custom exporter, tính năng client đặc thù, hoặc legacy đã được kiểm soát; Spring Boot thông thường ưu tiên tích hợp Micrometer/Actuator.

**Câu 4.** `http.server.requests` có trong `/actuator/metrics`, nhưng query `http.server.requests` trên Prometheus trống. Bạn kiểm tra gì?

*Gợi ý:* Tên sau normalize, thường dạng `http_server_requests_seconds_*`; kiểm tra exposition thực tế trước khi viết PromQL.

**Câu 5.** Muốn xem p95 HTTP latency nhưng chỉ có `_count` và `_sum`, có thể tính p95 chính xác không?

*Gợi ý:* Không. Hai giá trị chỉ hỗ trợ số lần, tổng thời gian và trung bình; cần histogram buckets hoặc giải pháp phân phối phù hợp.

**Câu 6.** Khi gắn `order_id` làm tag Counter, vấn đề lớn nhất là gì?

*Gợi ý:* Cardinality tăng theo đơn hàng, tăng tải memory/exporter/scrape/TSDB; còn rủi ro dữ liệu.

**Câu 7.** Có nên đồng thời dùng `micrometer-registry-prometheus` và `micrometer-registry-prometheus-simpleclient` để chắc chắn tương thích không?

*Gợi ý:* Không. Chúng tích hợp hai thế hệ Prometheus client khác nhau; chọn một theo BOM và kế hoạch migration.

**Câu 8.** Job `spring-checkout` có `up=1` nhưng tỷ lệ lỗi HTTP cao. Điều này có mâu thuẫn không?

*Gợi ý:* Không. `up` chỉ chứng minh lần scrape thành công, không phải sức khỏe toàn bộ nghiệp vụ.

## 19. Những điều cần ghi nhớ

- **Prometheus Java client** là thư viện tạo và xuất metric trực tiếp cho Java; thế hệ mới 1.x khác với legacy simpleclient 0.x.
- **Micrometer** cung cấp API `MeterRegistry`, `Counter`, `Timer`, `Gauge`... giúp ứng dụng đo lường với ít phụ thuộc backend.
- **Spring Boot Actuator** tự động cấu hình phần lớn metrics JVM/framework và công bố endpoint quản trị. Khi có registry Prometheus và được expose, `/actuator/prometheus` là endpoint Prometheus scrape.
- `/actuator/metrics` là endpoint JSON chẩn đoán meter Micrometer; **không thay thế** `/actuator/prometheus`.
- Prometheus server vẫn phải discovery/scrape từng instance, gắn nhãn `job`/`instance`, ghi TSDB và thực thi PromQL/rules. Grafana dùng Prometheus datasource để hiển thị.
- Với Spring Boot thông dụng, **Micrometer + Actuator + registry Prometheus** là điểm xuất phát hợp lý; client Java trực tiếp dành cho nhu cầu có lý do cụ thể.
- Không trộn thư viện client mới/legacy hoặc đăng ký metrics trùng tên/ngữ nghĩa mà không có thiết kế migration.
- Để có percentile bằng histogram, cần bật các buckets phù hợp; `_count`/`_sum` không đủ để suy p95.
- Giữ tags/labels có **tập giá trị hữu hạn**; tránh `request_id`, `user_id`, `order_id` và URL thô. Kiểm soát cả chi phí exporter lẫn TSDB.
- Expose endpoint không đồng nghĩa an toàn: cần mạng quản trị, TLS/xác thực khi phù hợp và cấu hình quyền truy cập có kiểm soát.

### Tài liệu tham khảo chính thức

- [Prometheus Java client — Quickstart](https://prometheus.github.io/client_java/getting-started/quickstart/) — các module client mới và cách instrument/export metrics trong Java.
- [Prometheus Java client — Spring integration](https://prometheus.github.io/client_java/exporters/spring/) — lựa chọn giữa Micrometer tích hợp sẵn trong Spring và client Prometheus trực tiếp.
- [Micrometer — Prometheus implementation](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html) — `micrometer-registry-prometheus` và `micrometer-registry-prometheus-simpleclient`.
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html) — MeterRegistry, Counter, Timer, Gauge và các meter types.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — auto-configuration, common tags, MeterRegistry, HTTP metrics và Prometheus endpoint.
- [Spring Boot — Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — endpoint exposure và kiểm soát truy cập.
- [Spring Boot 4 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide) — thay đổi cấu trúc starter và lưu ý khi nâng cấp.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_configs` và cấu hình target.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — ý nghĩa bucket, count, sum và truy vấn quantile.
