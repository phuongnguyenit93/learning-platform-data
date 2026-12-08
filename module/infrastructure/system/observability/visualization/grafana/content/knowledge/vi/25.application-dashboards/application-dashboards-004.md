# Hiển thị metric Spring Boot và Micrometer theo tên thực tế

## 1. Mục tiêu: dashboard phải truy vấn đúng metric mà ứng dụng thực sự xuất ra

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Trong chương **Dashboard ứng dụng**, bài này tập trung vào việc **nhận diện metric Spring Boot/Micrometer theo tên thực tế trong Prometheus**, sau đó dùng đúng tên và labels trong PromQL để xây dashboard.

Một dashboard có thể hiển thị No data dù ứng dụng đang chạy bình thường. Nguyên nhân thường gặp là query dùng tên metric theo tài liệu hoặc theo phiên bản khác, trong khi Prometheus lưu tên đã được registry chuẩn hóa; hoặc query filter một label mà ứng dụng chưa xuất ra. Ví dụ, tên meter Micrometer có thể là **http.server.requests**, nhưng series Prometheus thường có tên **http_server_requests_seconds_count**, **http_server_requests_seconds_sum** và, khi histogram được bật, **http_server_requests_seconds_bucket**.

Bài học giúp bạn:
1. Phân biệt **meter name của Micrometer**, **Prometheus metric name**, **series** và **labels/tags**.
2. Dùng Actuator để kiểm tra metric mà ứng dụng đang đăng ký và dữ liệu Prometheus exposition.
3. Xác minh Prometheus scrape đúng endpoint và gắn labels cần thiết.
4. Nhận diện các metric phổ biến của Spring Boot: HTTP requests, JVM memory, CPU, uptime, GC, threads và connection pool.
5. Viết PromQL cho request rate, error ratio, p95/p99 latency, heap utilization, CPU và pool saturation.
6. Hiểu histogram, counter, gauge, timer và giới hạn khi metric không có bucket.
7. Tạo variables, units, legends và panel trong Grafana dựa trên schema thật.
8. Điều tra No data, label mismatch, counter reset, cardinality và dashboard sai đơn vị.

> **Lưu ý phiên bản:** Tên và labels bên dưới là những tên phổ biến của Spring Boot Actuator + Micrometer Prometheus registry. Kết quả thực tế phụ thuộc Spring Boot/Micrometer version, registry, dependencies, application server, cấu hình histogram và instrumentation. Luôn kiểm tra endpoint của chính ứng dụng trước khi sao chép query vào dashboard.

## 2. Bốn lớp cần phân biệt: meter, metric name, series và label

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Micrometer meter name** | Tên logic được ứng dụng đăng ký | **http.server.requests** |
| **Prometheus metric name** | Tên được registry xuất ra theo quy ước Prometheus | **http_server_requests_seconds_count** |
| **Time series** | Một metric name kết hợp với một bộ labels cụ thể | Metric trên với method="GET", status="200" |
| **Label/tag** | Thuộc tính phân loại một series | application="checkout", uri="/orders/{id}" |

Một meter có thể tạo nhiều Prometheus series:
- Timer thường tạo count, sum, max; có thể có bucket khi histogram được cấu hình.
- Counter thường được xuất với hậu tố **_total** theo quy ước registry.
- Một gauge thường tạo một series cho mỗi bộ labels.
- Mỗi giá trị label khác nhau tạo một time series khác nhau.

Ví dụ, meter HTTP server có thể được export thành:

```text
http_server_requests_seconds_count{method="GET",status="200",uri="/orders"} 1240
http_server_requests_seconds_sum{method="GET",status="200",uri="/orders"} 18.42
http_server_requests_seconds_max{method="GET",status="200",uri="/orders"} 0.82
```

Nếu percentile histogram được bật, có thêm các bucket:

```text
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="0.1"} 810
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="0.25"} 1100
http_server_requests_seconds_bucket{method="GET",status="200",uri="/orders",le="+Inf"} 1240
```

Đây là ví dụ minh họa về hình dạng dữ liệu; số đo, labels và bucket boundaries phải lấy từ endpoint thật.

## 3. Tên Micrometer được chuẩn hóa khi xuất sang Prometheus

Micrometer dùng tên meter logic có thể chứa dấu chấm, ví dụ **jvm.memory.used**. Prometheus registry chuyển đổi tên theo naming convention của backend và thêm suffix biểu thị đơn vị/loại thống kê khi phù hợp.

| Micrometer meter name | Tên Prometheus thường gặp | Ý nghĩa |
| --- | --- | --- |
| **http.server.requests** | **http_server_requests_seconds_count**, **_sum**, **_max** và có thể **_bucket** | HTTP server request duration/count |
| **jvm.memory.used** | **jvm_memory_used_bytes** | Bộ nhớ JVM đang dùng |
| **jvm.memory.max** | **jvm_memory_max_bytes** | Giới hạn bộ nhớ của memory pool |
| **jvm.threads.live** | **jvm_threads_live_threads** | Số JVM threads đang sống |
| **jvm.gc.pause** | **jvm_gc_pause_seconds_count**, **_sum**, **_max** và có thể **_bucket** | Thời gian pause GC |
| **process.cpu.usage** | **process_cpu_usage** | Tỷ lệ CPU của process |
| **system.cpu.usage** | **system_cpu_usage** | Tỷ lệ CPU hệ thống |
| **process.uptime** | **process_uptime_seconds** | Thời gian process đã chạy |
| **application.started.time** | **application_started_time_seconds** | Thời gian khởi động ứng dụng |
| **jdbc.connections.active** | **jdbc_connections_active** | Số JDBC connections đang active |
| **hikaricp.connections.active** | **hikaricp_connections_active** | Hikari connections active |
| **hikaricp.connections.pending** | **hikaricp_connections_pending** | Threads đang chờ connection |
| **tomcat.threads.busy** | **tomcat_threads_busy_threads** | Tomcat threads đang bận, nếu Tomcat metrics được bật |

Bảng này giúp định hướng tìm kiếm, không phải cam kết mọi ứng dụng đều có mọi series. Ví dụ:
- HikariCP metrics chỉ xuất hiện khi ứng dụng dùng HikariCP và binder tương ứng được đăng ký.
- Tomcat metrics phụ thuộc ứng dụng chạy trên Tomcat và binder/container integration.
- HTTP bucket series chỉ có khi histogram buckets được export.
- Một ứng dụng WebFlux/Netty hoặc server khác có thể có metric container khác.
- Một số version/registry có thể khác hậu tố hoặc tên; endpoint exposition là nguồn xác minh cuối cùng.

## 4. Bật Spring Boot Actuator và Prometheus registry

Để Prometheus scrape metrics từ Spring Boot, thường cần Actuator và Micrometer Prometheus registry.

Ví dụ Gradle:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Với Maven, thêm dependency tương ứng cho Spring Boot Actuator và Micrometer Prometheus registry theo dependency management của Spring Boot project.

Cấu hình ứng dụng ví dụ:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus
  metrics:
    tags:
      application: checkout
      environment: prod
```

Trong cấu hình này:
- Endpoint Prometheus được expose qua Actuator.
- Hai common tags application/environment được thêm vào các metrics mà registry hỗ trợ.
- Endpoint vẫn phải được bảo vệ theo chính sách bảo mật nội bộ.

Nếu Actuator dùng base path khác, management port riêng hoặc Spring Security, URL và quyền scrape phải khớp cấu hình thực tế. Không expose endpoint metrics công khai trên Internet chỉ để Grafana truy cập; thông thường Prometheus scrape qua mạng nội bộ với authentication/TLS hoặc cơ chế bảo vệ phù hợp.

## 5. Phân biệt hai endpoint kiểm tra: /actuator/metrics và /actuator/prometheus

Hai endpoint này phục vụ hai mục đích khác nhau.

| Endpoint | Mục đích | Dạng tên |
| --- | --- | --- |
| **/actuator/metrics** | Liệt kê meter name logic mà Micrometer đang đăng ký | **http.server.requests** |
| **/actuator/metrics/{name}** | Xem measurements và available tags của một meter | Tên meter logic |
| **/actuator/prometheus** | Exposition format để Prometheus scrape | **http_server_requests_seconds_count** |

Ví dụ kiểm tra meter HTTP:

```bash
curl -s http://localhost:8080/actuator/metrics/http.server.requests
```

Một response có thể chứa measurements và available tags. Hình dạng response phụ thuộc version và các tags thực tế.

Kiểm tra exposition:

```bash
curl -s http://localhost:8080/actuator/prometheus
```

Tìm trực tiếp các dòng bắt đầu bằng http_server_requests, jvm_memory, process_cpu hoặc hikaricp_connections. Dòng HELP mô tả metric; dòng TYPE cho biết kiểu Prometheus; dòng sample cho thấy labels và giá trị.

**Nguyên tắc:** dùng /actuator/metrics để hiểu meter logic và tags; dùng /actuator/prometheus để lấy chính xác tên series mà Prometheus/Grafana cần query.

## 6. Cấu hình Prometheus scrape đúng endpoint

Một scrape job tối giản:

```yaml
scrape_configs:
  - job_name: spring-boot
    metrics_path: /actuator/prometheus
    scrape_interval: 15s
    static_configs:
      - targets:
          - checkout:8080
```

Prometheus sẽ gắn các labels scrape như job và instance. Ví dụ:
- job="spring-boot" đến từ job_name.
- instance="checkout:8080" thường đến từ target address.
- application và environment có thể đến từ Micrometer common tags nếu đã cấu hình.
- Labels khác có thể được thêm bằng scrape relabeling hoặc service discovery.

Nếu ứng dụng dùng HTTPS, basic auth, bearer token, Kubernetes service discovery hoặc management port riêng, scrape config phải phản ánh đúng cách kết nối và xác thực đó. Không copy cấu hình demo vào production mà bỏ qua TLS/authentication.

### 6.1. Kiểm tra trạng thái scrape

Trong Prometheus UI:
1. Mở **Status → Targets**.
2. Tìm job Spring Boot.
3. Kiểm tra target là UP.
4. Xem scrape error, last scrape và scrape duration.
5. Mở Graph/Expression browser, chạy:

```promql
up{job="spring-boot"}
```

up=1 chỉ chứng minh scrape endpoint thành công tại lần scrape đó; nó không chứng minh mọi metric business đã được đăng ký hoặc có sample khác rỗng.

## 7. Labels mặc định và common tags: không tự giả định application tồn tại

Metric HTTP thường có tags như method, status, uri, outcome và exception. Các tags cụ thể phụ thuộc instrumentation/version. Scrape labels thường có job và instance. Common tags do ứng dụng cấu hình có thể bổ sung application, environment, region và team.

Ví dụ query có application="checkout" chỉ chạy khi label đó thực sự có trên series. Nếu chưa cấu hình common tag, query sau có thể trả rỗng:

```promql
http_server_requests_seconds_count{application="checkout"}
```

Trong khi series thực tế chỉ có job và instance, query phù hợp có thể là:

```promql
http_server_requests_seconds_count{job="spring-boot"}
```

Hãy kiểm tra labels trong Explore hoặc Prometheus table view. Một label không xuất hiện trong series không thể được tạo ra chỉ bằng cách gõ tên vào query.

### 7.1. URI phải có cardinality kiểm soát

HTTP instrumentation thường cố gắng dùng route template như /orders/{id} thay vì raw path /orders/12345. Nếu custom instrumentation đưa user ID hoặc order ID vào uri, số series có thể tăng nhanh.

Kiểm tra các giá trị URI thực tế. Không dùng raw path, email, token hoặc request ID làm labels có cardinality cao.

## 8. HTTP request metrics: count, sum, max và histogram buckets

Meter Micrometer phổ biến cho server request là http.server.requests. Trong Prometheus, các series thường có prefix http_server_requests_seconds.

| Series | Ý nghĩa | Dùng cho |
| --- | --- | --- |
| **http_server_requests_seconds_count** | Số observations/request được ghi nhận | Request count/rate |
| **http_server_requests_seconds_sum** | Tổng thời gian request, đơn vị seconds | Mean latency trên cửa sổ |
| **http_server_requests_seconds_max** | Giá trị max gần nhất theo cửa sổ/behavior của timer | Quan sát outlier, không thay histogram |
| **http_server_requests_seconds_bucket** | Số observations nhỏ hơn hoặc bằng mỗi bucket boundary | Quantile và SLO bucket calculation |

Các series count/sum thường có trong timer. Bucket series cần cấu hình histogram phù hợp; không thấy hậu tố _bucket thì không thể chạy histogram quantile từ metric đó.

Labels thường thấy có thể gồm method, status, outcome, uri và exception; hãy xem output thật trước khi filter.

## 9. Panel request rate: số request mỗi giây

Counter count là giá trị tích lũy. Dùng rate() để tính tốc độ tăng theo giây, có xử lý counter reset:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="spring-boot"
  }[5m])
)
```

Nếu muốn dùng khoảng tự điều chỉnh của Grafana:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job=~"$job"
  }[$__rate_interval])
)
```

Đơn vị panel nên là **requests/second** hoặc req/s. Có thể group theo method, uri, status nếu mục tiêu cần phân tích. Đừng group theo mọi labels cùng lúc nếu điều đó tạo quá nhiều series.

Dùng increase(counter[5m]) khi câu hỏi là số events trong cửa sổ 5 phút; dùng rate(counter[5m]) khi cần tốc độ trung bình mỗi giây trong cửa sổ.

## 10. Panel error ratio: tỷ lệ HTTP 5xx

Nếu series có label status, query tỷ lệ response 5xx trên tổng responses:

```promql
100 *
sum(
  rate(http_server_requests_seconds_count{
    job="spring-boot",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_server_requests_seconds_count{
      job="spring-boot"
    }[5m])
  ),
  1e-9
)
```

Đơn vị là **percent (0–100)**. Nếu metric dùng label khác, ví dụ chỉ có outcome, thay matcher theo schema thật. Matcher status=~"5.." chỉ hợp lý khi label status chứa mã HTTP dạng chuỗi như 500, 503.

Có thể hiển thị error ratio theo URI:

```promql
100 *
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job="spring-boot",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (uri) (
    rate(http_server_requests_seconds_count{
      job="spring-boot"
    }[5m])
  ),
  1e-9
)
```

Nếu traffic bằng 0, denominator gần 0; clamp_min tránh phép chia không xác định nhưng không biến absence thành bằng chứng service khỏe. Panel nên phân biệt No data/No traffic với 0% errors.

Khi muốn hiển thị 0% nếu có traffic nhưng chưa có series 5xx, có thể dùng **or vector(0)** cho numerator tổng hợp. Không áp dụng mẹo này cho từng URI một cách máy móc: vector(0) không tạo ra một series zero cho mọi URI đang có traffic. Với breakdown theo route, cần giữ tập route từ query tổng request rồi ghép/đối chiếu có chủ đích.

## 11. P50, p95 và p99: chỉ dùng histogram khi có buckets

Để tính p95 HTTP server latency theo route:

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{
      job="spring-boot"
    }[5m])
  )
)
```

Để tính p99, đổi quantile thành 0.99; p50 dùng 0.50.

Các điểm quan trọng:
- Giữ label le trong phép sum by, vì nó chứa bucket boundary.
- rate() áp dụng cho bucket counters trước khi aggregate.
- Có thể group thêm application hoặc method nếu label tồn tại và số series vẫn kiểm soát được.
- Kết quả histogram quantile là ước lượng dựa trên bucket boundaries.
- Unit của timer trên Prometheus thường là seconds; chọn unit seconds hoặc milliseconds trong Grafana một cách nhất quán.

### 11.1. Bật percentile histogram

Micrometer có thể cấu hình histogram cho timer theo metric cụ thể. Ví dụ Spring Boot properties:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
```

Tùy version, cấu hình distribution/SLO buckets có thể khác. Sau khi bật:
1. Restart/deploy theo quy trình.
2. Gọi endpoint ứng dụng để tạo request observations.
3. Kiểm tra /actuator/prometheus có hậu tố _bucket không.
4. Kiểm tra Prometheus đã scrape sample.
5. Chạy query p95 trong Explore.

Không mặc định chỉ vì meter là Timer thì luôn có buckets. Nếu không có _bucket, query histogram_quantile không có dữ liệu đúng.

### 11.2. Summary quantiles và histogram khác nhau

Một Summary có thể xuất quantile đã tính ở client/process. Quantile từ nhiều instances **không thể cộng hoặc lấy trung bình để ra quantile toàn service**. Histogram buckets có thể được cộng theo dimensions phù hợp rồi tính quantile ở Prometheus. Vì vậy, với dashboard service-level phân tán nhiều replicas, histogram thường là lựa chọn phù hợp hơn để tổng hợp p95/p99.

## 12. Mean latency: dùng sum/count, không dùng average of averages

Mean latency trong cửa sổ:

```promql
sum(rate(http_server_requests_seconds_sum{job="spring-boot"}[5m]))
/
sum(rate(http_server_requests_seconds_count{job="spring-boot"}[5m]))
```

Đây là tổng thời gian request chia tổng request trong cửa sổ. Nếu có nhiều instances, aggregate tổng sum và tổng count trước khi chia.

Không lấy trung bình các mean latency theo instance vì instance có lượng request khác nhau. Instance 10 requests và instance 10.000 requests không nên có trọng số bằng nhau.

Mean giúp hiểu mức trung bình; p95/p99 giúp thấy tail latency. Không dùng một chỉ số thay cho chỉ số còn lại.

## 13. JVM heap: bytes used so với max

Các metric thường gặp:
- jvm_memory_used_bytes
- jvm_memory_committed_bytes
- jvm_memory_max_bytes

Label area thường phân biệt heap và nonheap; label id có thể phân biệt memory pools.

Heap used:

```promql
sum by (application) (
  jvm_memory_used_bytes{area="heap"}
)
```

Heap utilization theo max:

```promql
100 *
sum by (application) (
  jvm_memory_used_bytes{area="heap"}
)
/
sum by (application) (
  jvm_memory_max_bytes{area="heap", application=~".+"} > 0
)
```

Query trên giả định label application tồn tại. Nếu không có, bỏ label khỏi selector và by. Một số memory pool có max không xác định; không coi giá trị âm hoặc không có max là dung lượng khả dụng. Kiểm tra raw samples và tránh chia cho 0.

Trong Grafana:
- Unit: bytes cho used/committed/max.
- Unit: percent (0–100) cho utilization query đã nhân 100.
- Dùng Time series để xem xu hướng, Stat/Gauge để hiển thị giá trị hiện tại.
- Có thể tách heap và non-heap thành hai panel để tránh trộn ý nghĩa.

## 14. CPU: process usage và system usage

Micrometer thường cung cấp:
- process_cpu_usage: CPU utilization của process, thường ở khoảng 0–1.
- system_cpu_usage: CPU utilization của hệ thống, thường ở khoảng 0–1.

Hiển thị process CPU theo phần trăm:

```promql
100 * process_cpu_usage{job="spring-boot"}
```

System CPU:

```promql
100 * system_cpu_usage{job="spring-boot"}
```

Nếu Grafana unit đã chọn dạng percent (0–1), có thể giữ query gốc và cấu hình unit phù hợp. Nếu query nhân 100, dùng percent (0–100). Không nhân 100 đồng thời chọn unit tự scale thêm một lần.

CPU usage có thể không có ở một số nền tảng/runtime hoặc có sample thiếu. Đây là gauge, không dùng rate() như counter. Kiểm tra target và metric presence trước khi kết luận CPU bằng 0.

## 15. Uptime, startup, threads và GC

Một số metric JVM/process phổ biến:

| Prometheus metric | Ý nghĩa | Cách hiển thị |
| --- | --- | --- |
| process_uptime_seconds | Process đã chạy bao lâu | Stat hoặc Time series |
| application_started_time_seconds | Thời gian startup được ghi nhận | Stat theo seconds |
| jvm_threads_live_threads | Số threads hiện đang sống | Time series |
| jvm_threads_daemon_threads | Số daemon threads | Time series |
| jvm_threads_peak_threads | Peak threads | Stat/Time series |
| jvm_gc_pause_seconds_count | Số GC pause observations | Rate |
| jvm_gc_pause_seconds_sum | Tổng thời gian GC pause | Rate/seconds per second |

Ví dụ GC pause events mỗi giây:

```promql
rate(jvm_gc_pause_seconds_count{job="spring-boot"}[5m])
```

Thời gian GC pause tích lũy tăng mỗi giây:

```promql
rate(jvm_gc_pause_seconds_sum{job="spring-boot"}[5m])
```

Kết quả rate(sum) có đơn vị seconds of pause per second. Đây không phải phần trăm CPU. Nếu muốn p95 GC pause, cần histogram bucket tương ứng được export; count/sum không đủ để tái tạo quantile.

## 16. Connection pool: HikariCP và JDBC

Nếu ứng dụng dùng HikariCP, các series thường gặp:
- hikaricp_connections_active
- hikaricp_connections_idle
- hikaricp_connections_pending
- hikaricp_connections_max
- hikaricp_connections_min

Active connections:

```promql
hikaricp_connections_active{job="spring-boot"}
```

Pool utilization:

```promql
100 *
hikaricp_connections_active{job="spring-boot"}
/
hikaricp_connections_max{job="spring-boot"}
```

Threads chờ connection:

```promql
hikaricp_connections_pending{job="spring-boot"}
```

Các metric active/max phải được ghép theo cùng labels như pool, instance, application. Nếu có nhiều pools, group/filter theo label pool khi label đó tồn tại. Không aggregate active của mọi pools rồi chia cho max của một pool.

Một số ứng dụng có metric JDBC generic như jdbc_connections_active, jdbc_connections_idle, jdbc_connections_max, nhưng tên và binder phụ thuộc cấu hình. HikariCP metrics chỉ có nếu datasource thực sự dùng Hikari và registry đã bind pool.

## 17. Custom metrics: tên do ứng dụng đặt vẫn phải kiểm tra sau khi export

Ứng dụng có thể đăng ký Counter, Timer, Gauge hoặc DistributionSummary qua Micrometer.

Ví dụ Timer:

```java
Timer.builder("payment.processing")
    .description("Time spent processing a payment")
    .tag("provider", provider)
    .register(meterRegistry)
    .record(() -> paymentService.process(request));
```

Tên Prometheus thường bắt đầu theo dạng payment_processing_seconds_*, ví dụ _count, _sum, _max, và _bucket nếu histogram được bật. Tên cuối cùng phụ thuộc registry convention và meter type.

Ví dụ Counter:

```java
Counter.builder("checkout.completed")
    .tag("channel", channel)
    .register(meterRegistry)
    .increment();
```

Series Prometheus thường có dạng checkout_completed_total cùng labels channel.

Với custom metrics:
- Dùng tên mô tả **đại lượng đo**, không gắn giá trị động vào tên.
- Dùng unit rõ ràng, ví dụ seconds, bytes, items.
- Tags phải có tập giá trị giới hạn.
- Không thêm user ID, email, order ID, raw URL hoặc trace ID thành tag.
- Kiểm tra /actuator/metrics và /actuator/prometheus sau khi đăng ký meter.
- Không giả định @Timed tự bật histogram; cấu hình distribution phù hợp nếu cần bucket.

## 18. Dashboard variables: chọn job, application và instance

Dashboard thường cần variables:
- job: scrape job Prometheus.
- application: common tag nếu ứng dụng đã xuất tag này.
- instance: target instance.
- environment: common tag hoặc external label nếu đã cấu hình.

Ví dụ variable query trong Grafana:
- Job: label_values(up, job)
- Instance theo job: label_values(up{job=~"$job"}, instance)
- Application: label_values(http_server_requests_seconds_count, application) — chỉ dùng nếu label application tồn tại.

Trong panel PromQL, dùng biến:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    job=~"$job",
    instance=~"$instance"
  }[$__rate_interval])
)
```

Kiểm tra Query preview sau khi chọn single value, multi-value và All. Nếu variable application không có values, quay lại kiểm tra common tags và labels thực tế; đừng thêm filter giả để che schema mismatch.

Với multi-value, dùng matcher regex như **job=~"$job"**; kiểm tra All value (thường là regex .* ) và query preview để bảo đảm không mở rộng truy vấn ngoài phạm vi dashboard.

## 19. Bố cục dashboard Spring Boot theo câu hỏi vận hành

Một dashboard ứng dụng nên trả lời nhanh: ứng dụng có scrape được không, traffic thế nào, lỗi tăng không, latency ra sao, runtime có cạn tài nguyên không, dependency pool có nghẽn không?

| Khu vực | Panel đề xuất | Metric/query |
| --- | --- | --- |
| **Availability** | Scrape status | up{job="spring-boot"} |
| **Traffic** | Request rate theo route | rate(http_server_requests_seconds_count[...]) |
| **Errors** | 5xx ratio | 5xx count / total count |
| **Latency** | p50/p95/p99 | Histogram buckets |
| **JVM memory** | Heap used/max/utilization | jvm_memory_*_bytes |
| **CPU** | Process/system CPU | process_cpu_usage, system_cpu_usage |
| **GC/threads** | Pause rate, live threads | jvm_gc_pause_seconds_*, jvm_threads_live_threads |
| **Database** | Active/pending/max pool | hikaricp_connections_* hoặc JDBC metrics |

Gợi ý bố cục:
1. Hàng đầu: availability, request rate, error ratio, p95 latency.
2. Hàng hai: request breakdown theo method/URI/status và p99 latency.
3. Hàng ba: heap, CPU, GC pause và thread count.
4. Hàng bốn: Hikari/JDBC pool, dependency latency và custom business metrics.

Dùng:
- **Time series** cho xu hướng/rate/latency.
- **Stat** cho một giá trị tổng hợp trong time range.
- **Gauge** cho utilization có thresholds rõ.
- **Table** cho route/status breakdown.
- **Logs/trace links** để drill down từ metric spike tới sự kiện cụ thể.

Không tạo panel chỉ để hiển thị mọi metric có thể có. Mỗi panel nên trả lời một câu hỏi vận hành và có title, unit, legend, scope rõ.

## 20. Units, legends và transformations trong Grafana

Một query đúng vẫn có thể gây hiểu lầm nếu panel format sai.

| Dữ liệu | Unit nên dùng | Lưu ý |
| --- | --- | --- |
| Request rate | req/s | Query dùng rate(counter[...]) |
| Error ratio | percent (0–100) | Query đã nhân 100 |
| Latency | seconds hoặc milliseconds | Chọn đúng scale, không đổi đơn vị hai lần |
| Heap used/max | bytes (IEC/SI theo chuẩn dashboard) | Không ghi MB nếu query trả bytes mà không format |
| CPU usage | percent | Xác định query là 0–1 hay 0–100 |
| Threads/connections | short/integer | Không hiển thị dạng seconds |
| GC pause rate | seconds/second hoặc events/s | Ghi rõ semantics |

Legend nên chứa các label hữu ích như {{uri}}, {{method}}, {{instance}}; không nhồi quá nhiều dimensions. Transformations như Organize fields, Rename, Join hoặc Reduce chỉ thay cách trình bày kết quả trong panel; chúng không tạo metric/label còn thiếu ở Prometheus.

Khi join nhiều query:
- Dùng field/key có ý nghĩa và cùng grain.
- Không join request-level data với instance-level data chỉ vì tên field giống nhau.
- Kiểm tra null/missing series.
- Tránh transform làm mất labels quan trọng cần drilldown.

## 21. Cardinality, labels và dữ liệu nhạy cảm

Mỗi tổ hợp labels tạo một series. Nếu gắn giá trị gần như duy nhất vào labels, số series có thể tăng rất nhanh, gây áp lực cho Prometheus và làm dashboard chậm.

Labels thường phù hợp:
- application/service
- environment
- region/cluster
- method
- status/outcome
- route template có tập giá trị giới hạn
- pool name có số lượng nhỏ

Tránh labels:
- user ID, email, session ID
- trace ID, request ID
- raw URL chứa path parameter/query string
- SQL text động
- exception message chứa dữ liệu đầu vào

Nếu cần liên kết request cụ thể, dùng logs/traces và trace ID; đừng biến trace ID thành metric label. Metrics phù hợp để tổng hợp theo dimensions có cardinality kiểm soát.

## 22. Case study: dashboard hiện No data dù Actuator đang có metrics

Một dashboard Spring Boot production không hiển thị request rate. Ứng dụng đang chạy và endpoint health báo UP.

### 22.1. Các giả thuyết

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Target DOWN | Sai host/path/port, auth/TLS hoặc endpoint không expose | Prometheus Targets |
| Target UP nhưng HTTP series vắng | Chưa có request observations hoặc meter không được bind | Gọi endpoint ứng dụng, kiểm tra Actuator |
| Query dùng http.server.requests | Đang dùng tên Micrometer logic thay vì tên Prometheus | Kiểm tra exposition |
| Query filter application="checkout" nhưng label không có | Chưa cấu hình common tag | Xem labels của sample |
| Query p95 không có data | Chưa export histogram buckets | Tìm _bucket |
| Metric có data trong Prometheus nhưng Grafana No data | Datasource, time range hoặc query variables sai | Explore và Query Inspector |
| Chỉ một số routes có data | URI tag hoặc instrumentation khác nhau | Xem uri, method, status |
| Heap utilization bất thường | Max memory không xác định hoặc query chia sai | Kiểm tra jvm_memory_max_bytes |
| CPU luôn 0/No data | Metric không được hỗ trợ hoặc query sai label | Xem raw exposition |
| Hikari panel trống | App dùng pool khác hoặc binder chưa có | Xem /actuator/metrics |

### 22.2. Quy trình điều tra

1. Mở Prometheus **Status → Targets**, xác nhận target UP và scrape path.
2. Gọi /actuator/metrics để xem meter logic.
3. Gọi /actuator/metrics/http.server.requests để kiểm tra measurements/tags nếu meter tồn tại.
4. Gọi /actuator/prometheus, tìm tên export thực tế.
5. Trong Prometheus Explore, chạy query không filter trước, ví dụ http_server_requests_seconds_count.
6. Mở labels của sample và xác định job, instance, application, environment, uri, status.
7. Chạy query với matcher tối thiểu, rồi thêm từng filter.
8. Với p95, kiểm tra _bucket; nếu không có, cấu hình histogram và xác minh lại.
9. Trong Grafana, kiểm tra datasource, dashboard time range, variables và Query Inspector.
10. Đặt unit đúng và reload panel.

**Bài học:** Actuator health UP không đồng nghĩa metric HTTP đã có sample; metric có trong Actuator không đồng nghĩa Prometheus scrape thành công; scrape thành công không đồng nghĩa query Grafana dùng đúng tên/labels.

## 23. Bài thực hành: xây dashboard Spring Boot từ schema thật

Làm trên ứng dụng sandbox hoặc môi trường được cấp quyền. Không mở endpoint management production công khai để làm bài.

### Bước 1 — Chuẩn bị ứng dụng

Xác minh Actuator và Prometheus registry dependency. Expose endpoint prometheus qua management interface được bảo vệ. Nếu ứng dụng đã có cấu hình, ghi lại base path, port và authentication thay vì thay đổi tùy tiện.

### Bước 2 — Khám phá meter names

Gọi /actuator/metrics. Ghi các meter thực tế:
- http.server.requests
- jvm.memory.used
- process.cpu.usage
- jvm.gc.pause
- hikaricp.connections.active nếu dùng HikariCP.

Chọn ít nhất ba meter và kiểm tra available tags.

### Bước 3 — Khám phá Prometheus exposition

Gọi /actuator/prometheus. Tìm các series tương ứng. Lập bảng:
- Meter name.
- Prometheus series name.
- Type/HELP.
- Labels thực tế.
- Unit.
- Có bucket hay không.

Không đoán tên từ meter name; copy tên đã xác minh.

### Bước 4 — Kiểm tra scrape

Thêm/kiểm tra Prometheus job với metrics_path: /actuator/prometheus. Xác nhận target UP và up=1. Kiểm tra thời điểm scrape gần nhất.

### Bước 5 — Query request rate

Trong Prometheus/Grafana Explore, chạy:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
)
```

Nếu tên metric hoặc label khác, thay bằng dữ liệu thực. Đặt unit req/s.

### Bước 6 — Query error ratio

Dùng status label nếu tồn tại. So 5xx rate với tổng request rate; thử khi có traffic và xác minh denominator không bằng 0.

### Bước 7 — Query p95

Kiểm tra _bucket trước. Nếu có, chạy histogram_quantile(0.95, ...); nếu không, bật percentile histogram cho HTTP timer theo cấu hình version và kiểm tra exposition sau khi ứng dụng tạo observations.

### Bước 8 — Thêm JVM và pool panels

Tạo panel heap used/max, process CPU, GC pause, live threads và Hikari active/pending/max nếu metrics tồn tại. Ghi rõ đơn vị và labels dùng để join/group.

### Bước 9 — Tạo variables

Tạo job và instance variables từ labels thật. Chỉ tạo application/environment variables khi các labels đã có. Thử single-select, multi-select và All; kiểm tra query preview.

### Bước 10 — Thiết kế và kiểm tra dashboard

Đặt panels theo availability → traffic/errors/latency → JVM → dependencies. Dùng units, legends và thresholds có căn cứ. Thử đổi time range và variable để xác nhận query vẫn trả đúng series.

### Bước 11 — Lưu và readback

Save dashboard theo quyền. Nếu provisioning/Git quản lý dashboard, cập nhật nguồn đúng quy trình. Reload, kiểm tra panel titles, queries, variables, units và links.

## 24. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân thường gặp | Hành động |
| --- | --- | --- |
| /actuator/metrics không có meter | Binder/dependency/instrumentation chưa đăng ký | Kiểm tra registry và module instrumentation |
| /actuator/metrics có meter nhưng Prometheus không có series | Registry/export endpoint chưa bật hoặc scrape sai | Kiểm tra /actuator/prometheus và Targets |
| Query dùng dấu chấm trả No data | Dùng Micrometer name trong PromQL | Dùng tên export từ exposition |
| Query _bucket rỗng | Histogram chưa bật hoặc metric không có buckets | Cấu hình histogram, xác minh sau scrape |
| application label không tồn tại | Chưa khai báo common tag hoặc relabel | Kiểm tra sample labels |
| uri tạo hàng nghìn series | Raw path chứa ID động | Dùng route template, kiểm soát tag |
| Request rate âm/nhảy bất thường | Counter reset hoặc scrape gap | Dùng rate, kiểm tra restart và scrape health |
| p95 khác giữa instance và service | Aggregate sai hoặc histogram bucket khác | Giữ le, sum buckets trước histogram_quantile |
| Mean latency không hợp lý | Average-of-averages | Tổng rate(sum) chia tổng rate(count) |
| CPU panel vượt 100% | Query/unit bị nhân 100 hai lần hoặc semantics khác | Kiểm tra raw 0–1 và unit |
| Heap utilization trên 100% | Max không xác định, pool aggregation sai | Kiểm tra area, id, max values |
| Hikari panel No data | Dùng datasource pool khác hoặc binder không có | Kiểm tra metric names thực tế |
| Hikari utilization sai | Ghép active/max khác pool/instance | Match cùng labels/pool |
| Grafana No data nhưng Prometheus có data | Datasource, time range, variables hoặc query syntax | Explore và Query Inspector |
| Dashboard chậm | Nhiều labels/cardinality và nhiều series | Giảm dimensions, dùng aggregation |
| Route breakdown không có route | Metric dùng label uri khác hoặc instrumentation custom | Kiểm tra label keys |
| up=1 nhưng request metric trống | Scrape được nhưng chưa có observations | Tạo traffic và kiểm tra meter |
| GC p95 không có data | Không có histogram buckets | Bật histogram nếu thực sự cần quantile |

## 25. Checklist trước khi phát hành dashboard Spring Boot

- [ ] Tôi đã phân biệt Micrometer meter name với Prometheus metric name.
- [ ] Tôi đã xác minh tên series trong /actuator/prometheus.
- [ ] Tôi đã kiểm tra meter và tags trong /actuator/metrics.
- [ ] Prometheus scrape đúng path, port, auth/TLS và target đang UP.
- [ ] Tôi biết labels nào đến từ Micrometer common tags và labels nào do Prometheus scrape thêm.
- [ ] Query không giả định application, environment hoặc uri nếu labels chưa tồn tại.
- [ ] HTTP request count/rate dùng series _count.
- [ ] Error ratio dùng status/outcome label đúng schema và có denominator hợp lệ.
- [ ] P95/p99 dùng _bucket có thật và giữ label le.
- [ ] Tôi không dùng Summary quantile để aggregate nhiều instances như histogram.
- [ ] Mean latency dùng tổng sum chia tổng count.
- [ ] JVM heap query dùng đúng area/id và max hợp lệ.
- [ ] CPU query và Grafana unit không nhân/scale hai lần.
- [ ] GC pause, threads và connection pool chỉ có panel khi metrics tương ứng tồn tại.
- [ ] Hikari active/max được ghép theo cùng pool/instance labels.
- [ ] Custom metric names và units được xác minh sau khi export.
- [ ] Labels có cardinality kiểm soát, không chứa ID/PII/trace ID.
- [ ] Variables lấy values từ labels thật và query preview đã được thử.
- [ ] Panels có title, legend, unit, time range và aggregation rõ.
- [ ] Dashboard đã Save/reload; Viewer permissions và provisioning được xác minh.

## 26. Câu hỏi tự đánh giá và đáp án định hướng

**Câu hỏi 1 — tên metric:** Vì sao meter http.server.requests trong Micrometer có thể xuất hiện thành http_server_requests_seconds_count trong Prometheus? Khi query Grafana, nên dùng tên nào?

**Câu hỏi 2 — endpoint:** Phân biệt /actuator/metrics và /actuator/prometheus. Endpoint nào cho meter logic, endpoint nào xác minh series name?

**Câu hỏi 3 — labels:** Vì sao query lọc application="checkout" có thể trả No data dù metric tồn tại? Bạn kiểm tra ở đâu?

**Câu hỏi 4 — rate:** Vì sao dùng rate(http_server_requests_seconds_count[5m]) để vẽ RPS? Counter reset được xử lý ra sao?

**Câu hỏi 5 — histogram:** Vì sao histogram_quantile(0.95, ...) cần _bucket và label le? Nếu chỉ có _count, _sum, _max thì sao?

**Câu hỏi 6 — mean:** Vì sao không lấy trung bình mean latency của từng instance? Viết công thức mean tổng hợp đúng.

**Câu hỏi 7 — JVM:** process_cpu_usage thường ở khoảng 0–1. Nếu query nhân 100 thì Grafana unit phải chọn thế nào để tránh scale hai lần?

**Câu hỏi 8 — cardinality:** Vì sao không thêm trace ID hoặc user ID vào labels của HTTP request metric? Cần dùng tín hiệu nào để drilldown từng request?

### 26.1. Đáp án định hướng

1. Micrometer dùng meter name logic và Prometheus registry chuẩn hóa dấu phân cách/thêm unit/statistic suffix. Query bằng tên series thật trong /actuator/prometheus.
2. /actuator/metrics liệt kê meter logic và measurements/tags; /actuator/prometheus xuất exposition cho Prometheus scrape với metric names/labels.
3. Common tag application có thể chưa cấu hình hoặc scrape/relabel không thêm label. Kiểm tra raw sample trong Prometheus và exposition endpoint.
4. Count là counter tích lũy; rate tính tốc độ tăng mỗi giây và xử lý counter reset trong range. Chọn window phù hợp scrape interval.
5. Bucket phân bố observations theo ngưỡng; le giữ boundary để aggregate. Nếu chỉ có count/sum/max thì không đủ dữ liệu để tính histogram p95.
6. Instances có traffic khác nhau. Dùng sum(rate(sum[5m])) / sum(rate(count[5m])), không average các averages.
7. Query đã nhân 100 thì chọn percent (0–100); nếu giữ 0–1 thì chọn unit percent fraction tương ứng. Không scale hai lần.
8. Trace ID/user ID tạo cardinality rất cao và có thể lộ dữ liệu. Dùng logs/traces và trace correlation để drilldown một request.

**Ghi nhớ:** **tên meter trong code không nhất thiết là tên series trong Prometheus**. Hãy xác minh qua /actuator/metrics và /actuator/prometheus, kiểm tra labels thật, rồi mới viết PromQL. Dashboard đáng tin cần đúng tên, đúng đơn vị, đúng aggregation và đúng semantics của từng metric; khi cần điều tra một request cụ thể, hãy chuyển từ metrics tổng hợp sang logs/traces bằng correlation phù hợp.

