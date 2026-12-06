# Đọc metric HTTP, kết nối cơ sở dữ liệu và nhóm luồng ứng dụng

## 1. Bài toán: ứng dụng Spring Boot chậm do HTTP, database hay threads?

Một dịch vụ checkout viết bằng Java/Spring Boot có triệu chứng: HTTP p95 tăng, đôi lúc trả mã 5xx, nhưng CPU máy chủ chưa cao. Người vận hành cần trả lời: request đến nhiều hơn, kết nối trong JDBC pool đã cạn, hay các luồng xử lý HTTP/async task đang bận? Nếu chỉ nhìn một biểu đồ CPU sẽ khó định vị.

Spring Boot cung cấp **Actuator** và tích hợp **Micrometer** để xuất metrics theo các nhóm. Prometheus scrape endpoint `/actuator/prometheus` rồi lưu các time series; PromQL kết hợp các đại lượng để đặt giả thuyết, Grafana thể hiện tương quan và alerting rules cảnh báo khi quá ngưỡng.

~~~mermaid
flowchart LR
    U["HTTP client"] --> A["Spring Boot / Tomcat"]
    A --> H["HTTP request timing"]
    A --> J["HikariCP connection pool"]
    J --> PG[("PostgreSQL")]
    A --> TH["JVM threads / Tomcat worker pool / async executor"]
    H --> ACT["Actuator + Micrometer registry"]
    J --> ACT
    TH --> ACT
    P["Prometheus scraper"] -->|"GET /actuator/prometheus"| ACT
    ACT -->|"Exposition: samples + labels"| P
    P --> T[("TSDB")]
    T --> Q["PromQL / recording / alerting"]
    Q --> G["Grafana"]
~~~

Bài thuộc chương **Java và Spring Boot** của module `OBSERVABILITY_METRICS_PROMETHEUS`. Sau khi nắm mô hình scrape, discovery/relabeling và metric design, mục tiêu ở đây là **đọc đúng ngữ nghĩa metrics**, nhận ra mẫu quan hệ giữa HTTP, database connections và thread pools; tránh nhầm Counter với Gauge, nhầm lỗi scrape với lỗi ứng dụng hay lấy labels có cardinality không kiểm soát.

Sau bài học, bạn có thể:

1. Bật và xác minh Spring Boot Actuator + Micrometer Prometheus registry.
2. Truy vấn HTTP request rate, tỷ lệ lỗi 5xx và p95 bằng Counter/Histogram.
3. Đọc các Gauge của **HikariCP**: active, idle, pending, max, cùng timeout Counter.
4. Phân biệt **JVM thread state**, **Tomcat worker threads** và **application async executor**.
5. Ghép ba nhóm metrics để điều tra HTTP chậm, connection pool saturation và thread starvation.
6. Xây lab Spring Boot + PostgreSQL + Prometheus và dashboard/alerts mẫu, kiểm soát bảo mật và cardinality.

## 2. Những tên metric thực tế đến từ đâu?

Tên dùng trong code/Micrometer thường chứa dấu chấm; khi Prometheus export, chúng được chuyển sang dạng phù hợp với conventions của Prometheus, có thể thêm hậu tố đơn vị.

| Nhóm | Tên Micrometer/Spring thường gặp | Tên Prometheus thường gặp | Kiểu dữ liệu cần hiểu |
| --- | --- | --- | --- |
| HTTP server | `http.server.requests` | `http_server_requests_seconds_count`, `_sum` và `_bucket` khi bật histogram | Timer được biểu diễn qua số lần, tổng thời gian, buckets |
| HikariCP | `hikaricp.connections.active` | `hikaricp_connections_active` | Gauge: số kết nối đang được mượn |
| HikariCP | `hikaricp.connections.idle` | `hikaricp_connections_idle` | Gauge: số kết nối nhàn rỗi |
| HikariCP | `hikaricp.connections.pending` | `hikaricp_connections_pending` | Gauge: số luồng đang chờ lấy connection |
| HikariCP | `hikaricp.connections.max` | `hikaricp_connections_max` | Gauge: giới hạn pool |
| HikariCP | `hikaricp.connections.timeout` | `hikaricp_connections_timeout_total` | Counter: số lần timeout khi chờ connection |
| JVM | `jvm.threads.live` | `jvm_threads_live_threads` | Gauge: số Java threads đang sống |
| JVM | `jvm.threads.states` | `jvm_threads_states_threads` | Gauge theo trạng thái thread |
| Tomcat | `tomcat.threads.busy` | `tomcat_threads_busy_threads` | Gauge: worker threads đang bận |
| Tomcat | `tomcat.threads.config.max` | `tomcat_threads_config_max_threads` | Gauge: thread limit được cấu hình |
| Executor | `executor.active`, `executor.queued` | Thường có dạng `executor_active_threads`, `executor_queued_tasks` | Gauge theo executor bean/registry |

**Lưu ý quan trọng về phiên bản:** tập metrics, tên tags và exporter conventions khác nhau theo Spring Boot, Micrometer, HikariCP, servlet container và cấu hình. Không phải ứng dụng nào cũng có mọi series trên bảng. Chẳng hạn Tomcat metrics cần sử dụng Tomcat và bật/đăng ký các thành phần tương ứng; executor metrics chỉ có nếu executor được instrumentation/bind vào registry. Hãy dùng **`/actuator/prometheus` làm nguồn xác minh tên Prometheus thực tế** và `/actuator/metrics` để xem tên meter Micrometer nếu endpoint đã được cho phép.

### 2.1. Phân biệt Timer, Counter và Gauge

- **Timer** đo số sự kiện và thời gian xử lý. Trong Prometheus exposition thường có `_count` (tổng số quan sát), `_sum` (tổng thời gian, đơn vị seconds) và có `_bucket{le="..."}` khi histogram được bật.
- **Counter** chỉ tăng (ngoại trừ reset khi khởi động lại tiến trình); đọc tốc độ bằng `rate()` hoặc gia tăng trong cửa sổ bằng `increase()`.
- **Gauge** có thể tăng/giảm; dùng giá trị tức thời hoặc các hàm như `avg_over_time()`, `max_over_time()`. **Không áp `rate()` cho một Gauge chỉ để có biểu đồ trông như tốc độ**.

Ví dụ `http_server_requests_seconds_count` là count của timer, thích hợp dùng `rate()`; `hikaricp_connections_active` là Gauge số connection đang dùng, thích hợp theo dõi mức hiện tại hoặc tỷ lệ sử dụng so với `hikaricp_connections_max`.

## 3. Bật HTTP metrics với Actuator và Prometheus registry

### 3.1. Dependencies Maven cho Spring Boot 3.x

Một ứng dụng Spring Boot MVC điển hình cần:

~~~xml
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
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

Actuator định nghĩa các endpoints vận hành và Micrometer thu thập meters. Dependency `micrometer-registry-prometheus` cung cấp cách xuất metrics cho Prometheus. Các starters/driver JDBC cần thiết khi muốn quan sát datasource/HikariCP. Nếu ứng dụng dùng R2DBC hoặc connection pool khác, **không áp đặt ngữ nghĩa HikariCP** cho nó.

### 3.2. Cấu hình Actuator trong `application.yml`

~~~yaml
server:
  port: 8080
  tomcat:
    mbeanregistry:
      enabled: true

spring:
  application:
    name: checkout-service

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
  metrics:
    tags:
      application: checkout-service
    distribution:
      percentiles-histogram:
        http.server.requests: true
  prometheus:
    metrics:
      export:
        enabled: true
~~~

**Tác dụng từng phần:**

- `management.endpoints.web.exposure.include` cho phép HTTP truy cập các endpoints chỉ định. Mặc định Spring Boot không công khai tất cả Actuator endpoints.
- `/actuator/health` là endpoint sức khỏe ứng dụng; nó không phải `/actuator/prometheus`.
- `/actuator/prometheus` xuất **tất cả meters được đăng ký và hỗ trợ exporter Prometheus** ở thời điểm truy cập.
- `management.metrics.tags.application` thêm common tag `application="checkout-service"` để phân nhóm và tránh dựa vào hostname động.
- `management.metrics.distribution.percentiles-histogram.http.server.requests=true` yêu cầu histogram cho meter HTTP; nhờ đó có buckets để truy vấn p95 bằng `histogram_quantile()`.
- `server.tomcat.mbeanregistry.enabled=true` giúp có thêm Tomcat MBeans/metrics ở những cấu hình Spring Boot/Tomcat phù hợp; không có tác dụng nếu ứng dụng đang dùng WebFlux/Netty hoặc server khác.

**An toàn:** không nên expose toàn bộ `/actuator/**` ra Internet. Chỉ cho Prometheus và người vận hành có quyền tới metrics, health và API; có thể dùng management port riêng, ingress/reverse proxy và Spring Security tùy kiến trúc. Metrics có thể tiết lộ tên service, route, thread counts, thông số pool và metadata triển khai.

### 3.3. Kiểm tra ngay trên ứng dụng

Sau khi khởi động Spring Boot:

~~~bash
curl -i http://127.0.0.1:8080/actuator/health
curl -fsS http://127.0.0.1:8080/actuator/prometheus
~~~

Giao diện `/actuator/prometheus` nên chứa những dòng dạng:

~~~text
# TYPE jvm_threads_live_threads gauge
jvm_threads_live_threads{application="checkout-service"} 23.0

# TYPE http_server_requests_seconds_count counter
http_server_requests_seconds_count{application="checkout-service",method="GET",status="200",uri="/api/orders/{id}",outcome="SUCCESS"} 42.0
~~~

Đây là **ví dụ minh họa** một số labels thường gặp; dữ liệu thật có thể chứa các labels khác và giá trị thay đổi. Để HTTP metric của một route xuất hiện, **phải thực hiện ít nhất một request khớp route đó**. Nếu histogram đã bật, exporter thường cung cấp thêm `http_server_requests_seconds_bucket`.

Đối chiếu meter name qua:

~~~bash
curl -fsS http://127.0.0.1:8080/actuator/metrics/http.server.requests
curl -fsS http://127.0.0.1:8080/actuator/metrics/hikaricp.connections.active
~~~

**Chỉ chạy hai câu lệnh sau nếu đã expose endpoint `metrics`** (nó chưa được bật HTTP exposure trong YAML trên). Khi cần điều tra tạm thời, hãy thêm `metrics` vào allowlist với network/auth giới hạn, không bật mọi endpoint chỉ để xem một meter. Nếu endpoint metrics không được phép qua HTTP, vẫn có thể dùng `/actuator/prometheus` để kiểm tra tên đã export.

## 4. Đọc HTTP request rate, lỗi và latency

### 4.1. Các labels HTTP thường gặp

Micrometer HTTP server observations thường gắn các chiều:

| Nhãn | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `method` | `GET`, `POST` | HTTP method |
| `uri` | `/api/orders/{id}`, `/api/checkout` | **Route template**, không phải URL từng request |
| `status` | `200`, `404`, `500` | HTTP response status |
| `outcome` | `SUCCESS`, `CLIENT_ERROR`, `SERVER_ERROR` | Phân nhóm kết quả |
| `exception` hoặc nhãn lỗi | Phụ thuộc framework/version | Mô tả lỗi ở mức nhóm, cần kiểm soát giá trị |
| `application`, `service`, `instance` | Từ common tags hoặc target labels | Ngữ cảnh ứng dụng/hạ tầng |

Không xây `uri` từ raw path `/api/orders/123456` hoặc full URL `?access_token=...`. Framework thường cung cấp matched-route template, giúp giảm cardinality và tránh tiết lộ order/user ID. Các 404 không khớp route có thể được quy về nhóm đặc biệt như `NOT_FOUND`, tùy phiên bản và bộ lọc.

### 4.2. Tốc độ request/giây

~~~promql
# Tổng request/giây theo instance.
sum by (instance) (
  rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
)

# RPS theo route và method.
sum by (uri, method) (
  rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
)
~~~

`http_server_requests_seconds_count` là số quan sát tích lũy theo bộ labels. Hàm `rate(...[5m])` xử lý reset Counter và ước lượng request/giây. Với nhiều replicas, **tính `rate()` cho từng series trước rồi mới `sum()`**.

### 4.3. Tỷ lệ 5xx

~~~promql
# RPS lỗi 5xx.
sum by (service) (
  rate(http_server_requests_seconds_count{
    job="spring-boot",
    status=~"5.."
  }[5m])
)

# RPS tổng của service.
sum by (service) (
  rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
)
~~~

Tỷ lệ lỗi 5xx là `RPS_5xx / RPS_tổng`, khi mẫu số lớn hơn 0. Một biểu thức theo service có thể viết:

~~~promql
(
  sum by (service) (
    rate(http_server_requests_seconds_count{job="spring-boot",status=~"5.."}[5m])
  )
  or on (service)
  (
    0 * sum by (service) (
      rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
    )
  )
)
/
clamp_min(
  sum by (service) (
    rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
  ),
  1e-9
)
~~~

Vế `or on(service) 0 * ...` giữ lại series có **0 lỗi** khi không có series 5xx, thay vì để truy vấn rỗng do không có sự kiện lỗi. `clamp_min` tránh chia cho 0; khi traffic quá thấp, tỷ lệ có thể kém ý nghĩa nên alert cần thêm **ngưỡng traffic tối thiểu**.

### 4.4. Latency trung bình và p95

Nếu Timer có count và sum:

~~~promql
# Độ trễ trung bình mỗi request, đơn vị giây.
sum by (service) (
  rate(http_server_requests_seconds_sum{job="spring-boot"}[5m])
)
/
clamp_min(
  sum by (service) (
    rate(http_server_requests_seconds_count{job="spring-boot"}[5m])
  ),
  1e-9
)
~~~

Nếu histogram buckets được bật như ở phần 3:

~~~promql
# P95 latency theo route template, đơn vị giây.
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{job="spring-boot"}[5m])
  )
)
~~~

`histogram_quantile()` trên classic histogram cần label `le` sau khi aggregate. Không viết `sum by (uri)` ở bước trong vì sẽ làm mất buckets. Khi bucket không tồn tại, có thể vì histogram chưa bật, chưa có mẫu, tên meter không đúng hoặc đường export thay đổi. **Không thể tính p95 đúng từ trung bình `_sum / _count`**.

Tổng hợp p95 của nhiều replicas bằng cách cộng **bucket rates trước khi tính quantile** sẽ có ý nghĩa chung hơn việc lấy trung bình p95 từng replica. Nếu ứng dụng chuyển sang native histogram trong phiên bản tương thích, cú pháp PromQL khác; không giả định mọi triển khai đều dùng classic `_bucket`.

## 5. Đọc trạng thái JDBC/HikariCP connection pool

### 5.1. Vì sao một ứng dụng chậm dù database vẫn UP?

Một service có thể kết nối được PostgreSQL nhưng pool chỉ cho mượn tối đa 4 connections. Khi 20 HTTP requests đồng thời cần chạy SQL, chỉ 4 requests có thể mượn connection; các request còn lại phải đợi. Nếu thời gian đợi vượt `connectionTimeout`, ứng dụng có thể ném lỗi lấy connection và trả 5xx.

~~~mermaid
flowchart LR
    R["HTTP requests đồng thời"] --> T["Tomcat worker threads"]
    T --> W{"HikariCP: có connection rảnh?"}
    W -->|Có| DB[("PostgreSQL")]
    W -->|Không| P["Pending: đợi connection"]
    P -->|Có connection trả lại| DB
    P -->|Hết connectionTimeout| E["SQLException / 5xx"]
    DB --> RE["Connection về pool"]
    RE --> W
~~~

HikariCP là pool phổ biến được Spring Boot dùng với JDBC, nhưng nó **không phải** JDBC driver, cũng không phải cơ sở dữ liệu. Nó quản lý việc mượn/trả các physical connections và giới hạn số lượng. Các metrics đo **client-side connection pool**, không thay thế database-side metrics như số sessions, lock waits, slow queries hoặc replication lag.

### 5.2. Các Gauge quan trọng

| Metric Prometheus thường gặp | Ý nghĩa | Cách đọc |
| --- | --- | --- |
| `hikaricp_connections_active` | Số connections đang được ứng dụng mượn | Tăng khi request/transaction giữ connection |
| `hikaricp_connections_idle` | Số connections đã mở nhưng đang rảnh | Thấp liên tục khi active sát max có thể báo thiếu capacity |
| `hikaricp_connections_pending` | Số luồng đang **đợi mượn connection** | Lớn hơn 0 kéo dài có thể báo contention |
| `hikaricp_connections_max` | Giới hạn maximumPoolSize | Dùng làm mẫu số khi tính saturation |
| `hikaricp_connections_min` | Thiết lập mức connections tối thiểu được duy trì | Không đồng nghĩa số idle hiện tại |
| `hikaricp_connections` | Tổng số connections trong pool | Thường active + idle ở một thời điểm |
| `hikaricp_connections_timeout_total` | Số lần lấy connection timeout | Counter, nên dùng `rate()` hoặc `increase()` |

Các metrics có thể gắn `pool` (tên HikariCP pool), `application`, `instance` và các labels discovery. Tập metric, labels và tên phụ thuộc phiên bản. **Kiểm tra chính xác series trên `/actuator/prometheus`** trước khi lấy ví dụ áp dụng cho production.

### 5.3. Đọc riêng từng đại lượng

~~~promql
# Active connections từng pool/instance.
hikaricp_connections_active{job="spring-boot"}

# Đang chờ connection, không nhất thiết là số SQL queries chạy.
hikaricp_connections_pending{job="spring-boot"}

# Mức sử dụng pool, phần trăm.
100 *
hikaricp_connections_active{job="spring-boot"}
/
clamp_min(
  hikaricp_connections_max{job="spring-boot"},
  1
)

# Tốc độ connection timeouts/giây.
sum by (service, pool) (
  rate(hikaricp_connections_timeout_total{job="spring-boot"}[5m])
)
~~~

Phép chia vector active/max ở đây giả định hai metric có cùng bộ labels phù hợp cho phép ghép một-một. Nếu cấu hình registry tạo labels khác, phải thống nhất hoặc dùng vector matching có chủ đích; **không dùng `sum()` bừa bãi trên các pool khác nhau**.

### 5.4. Một trạng thái pool cho phép đặt giả thuyết gì?

| Quan sát | Giả thuyết | Kiểm chứng bổ sung |
| --- | --- | --- |
| `active ≈ max`, `idle ≈ 0`, `pending` tăng | Pool saturation, request đang giữ connection lâu hoặc pool quá nhỏ | Độ trễ SQL, transactions, DB locks, thread state |
| `pending` tăng và `timeouts_total` tăng | Có requests chờ quá hạn để mượn connection | Hikari logs, SQL latency, connectionTimeout, lỗi HTTP 5xx |
| `active` thấp, `idle` nhiều nhưng HTTP p95 cao | Bottleneck có thể nằm ngoài DB pool | Tomcat/async threads, downstream HTTP, GC, request logic |
| `active` cao nhưng DB CPU thấp | Có thể bị lock waits, network latency, transaction mở lâu | PostgreSQL activity/locks, tracing, SQL timings |
| `max` tăng nhưng DB errors tăng | Tăng pool có thể gây quá tải database | DB max_connections, CPU, memory, waits, connection churn |

**Không tự tăng `maximumPoolSize` khi thấy pending.** Tăng pool chỉ chuyển áp lực sang database nếu queries chậm hoặc bị khóa; đôi khi giải pháp đúng là tối ưu SQL, rút ngắn transaction, giảm concurrency, thêm timeout hợp lý hoặc phân tách workload.

### 5.5. HikariCP metrics khác database exporter

HikariCP đo phía ứng dụng Java: số connection **pool đang quản lý**, pending threads, timeout. PostgreSQL exporter đo phía server: số sessions, transaction rate, deadlocks, disk và hoạt động database. Số connection được Hikari ghi không nhất thiết bằng tổng `pg_stat_activity`, vì database còn nhiều client và các pools khác.

Khi điều tra, đối chiếu **hai chiều**: Hikari active/pending từ Spring Boot và database sessions/lock waits từ PostgreSQL (nếu có exporter phù hợp). Một metric đơn lẻ chưa đủ kết luận database chậm.

## 6. JVM threads, Tomcat worker threads và async executor

### 6.1. JVM thread metrics: nhìn trạng thái tổng quát

Micrometer JVM binder có thể cung cấp:

~~~promql
# Số thread JVM còn sống.
jvm_threads_live_threads{job="spring-boot"}

# Số daemon threads.
jvm_threads_daemon_threads{job="spring-boot"}

# Phân bố threads theo trạng thái.
jvm_threads_states_threads{job="spring-boot"}

# Số lượng blocked threads (nếu nhãn state được export như ví dụ).
jvm_threads_states_threads{job="spring-boot",state="blocked"}
~~~

Các giá trị trạng thái theo `java.lang.Thread.State` thường gồm:

| State | Ý nghĩa Java cơ bản | Diễn giải khi troubleshooting |
| --- | --- | --- |
| `RUNNABLE` | Đang hoặc sẵn sàng thực thi trong JVM | Không đồng nghĩa CPU của tất cả threads đang được dùng hết |
| `BLOCKED` | Chờ monitor lock để vào đoạn `synchronized` | Số lượng tăng có thể liên quan lock contention |
| `WAITING` | Đang chờ vô thời hạn một điều kiện | Thường thấy ở worker pools nhàn rỗi hoặc chờ signal |
| `TIMED_WAITING` | Chờ có thời hạn | Có thể do sleep, timeout, wait hoặc scheduler |
| `NEW`, `TERMINATED` | Chưa chạy/đã kết thúc | Không phải các luồng đang xử lý request tích cực |

Các giá trị label `state` khi export có thể được viết thường/chuẩn hóa. Hãy chạy raw query không lọc `state` trước khi chọn selector. **Nhiều threads ở WAITING không nhất thiết là deadlock**: các pool hoạt động bình thường thường có luồng nhàn rỗi chờ công việc.

Metrics cấp JVM mô tả tổng số threads của **toàn bộ JVM**, gồm GC, scheduler, web server, JDBC background tasks và thư viện khác. Chúng **không trực tiếp cho biết** Tomcat worker pool đã bão hòa hay queue của một `@Async` executor có bị đầy.

### 6.2. Tomcat worker threads: khả năng nhận/xử lý request

Với Spring Boot MVC chạy embedded Tomcat và MBeans/metrics được bật, có thể gặp:

~~~promql
# Số worker threads Tomcat đang bận.
tomcat_threads_busy_threads{job="spring-boot"}

# Tổng số worker threads hiện hành.
tomcat_threads_current_threads{job="spring-boot"}

# Giới hạn worker threads theo cấu hình.
tomcat_threads_config_max_threads{job="spring-boot"}
~~~

Nếu tên/labels này không có, xác minh ứng dụng **đúng là Tomcat**, `server.tomcat.mbeanregistry.enabled` được dùng bởi phiên bản triển khai và meters đã được đăng ký. Không suy đoán tất cả server dùng chung metric names: Jetty, Undertow và Netty/WebFlux có tập metric khác.

Một dấu hiệu Tomcat worker exhaustion:

- `tomcat_threads_busy_threads` tiến sát `tomcat_threads_config_max_threads` trong nhiều phút.
- HTTP latency tăng hoặc requests bị queue ở connector/proxy.
- Một số request đồng thời block chờ DB connections, locks hoặc downstream network.

Nhưng **số thread busy cao chưa chắc do CPU**. Worker có thể đang chờ IO; cần kết hợp metrics Hikari pending và thread dumps/traces, với chính sách truy cập phù hợp.

### 6.3. Executor dành cho `@Async`, scheduled jobs và background tasks

Một ứng dụng có thể dùng `ThreadPoolTaskExecutor` tách biệt để chạy tác vụ nền. Micrometer có thể ghi nhận `executor.active`, `executor.pool.size`, `executor.queued` và các meter khác khi executor được bind vào registry.

Ví dụ cấu hình một pool riêng (chỉ cho demo):

~~~java
@Configuration
@EnableAsync
public class AsyncPoolConfig {
    @Bean("batchExecutor")
    public ThreadPoolTaskExecutor batchExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(25);
        executor.setThreadNamePrefix("batch-");
        executor.initialize();
        return executor;
    }
}
~~~

Ví dụ này cần các imports tương ứng từ Spring Framework (`Configuration`, `Bean`, `EnableAsync`, `ThreadPoolTaskExecutor`). Khi dùng thực tế, cân nhắc shutdown policy, exception handling, bounded queue, backpressure và task cancellation; không cấu hình queue vô hạn một cách ngẫu nhiên.

Các meter có thể xuất thành series như `executor_active_threads`, `executor_queued_tasks` và `executor_pool_size_threads`, với label nhận diện executor, **nếu** Spring Boot/Micrometer thực sự bind bean đó. Với executor tùy biến không tự được bind, cần đăng ký binder hoặc instrumentation riêng. Không dùng `jvm_threads_live_threads` thay thế trực tiếp cho các gauge của executor.

| Nguồn thread metric | Nhìn thấy gì? | Không tự cho biết gì? |
| --- | --- | --- |
| JVM thread states | Tổng số threads và trạng thái | Task queue của từng executor |
| Tomcat worker pool | Threads phục vụ HTTP connector | Database lock waits hoặc batch executor |
| Async executor | Active workers, queued tasks, pool size | Số requests HTTP thực tế hoặc tất cả JVM threads |

### 6.4. Thread group không phải label cardinality vô hạn

Nếu muốn chia theo nhóm luồng, sử dụng **tên nhóm executor có tập hữu hạn** như `http-worker`, `batch`, `scheduler`, thay vì label động `thread_id` hoặc `thread_name` cho từng Java thread. Tên thread có thể thay đổi theo thời gian và tạo series churn; metrics ở cấp thread riêng thường phù hợp với profiling/thread dumps bảo mật hơn là time series vận hành dài hạn.

## 7. Kết hợp ba nhóm metrics để xác định nghẽn

### 7.1. Ma trận đọc dấu hiệu

| HTTP | HikariCP | Thread pool | Khả năng cần điều tra |
| --- | --- | --- | --- |
| p95 tăng, 5xx tăng | Active sát max, pending và timeout tăng | Tomcat busy tăng | Request bị kẹt chờ DB connection; kiểm tra SQL/locks/pool |
| p95 tăng nhưng DB metrics bình thường | Pending thấp, idle còn nhiều | Tomcat busy sát max | HTTP worker saturation, blocking code hoặc downstream khác |
| RPS tăng đột ngột | Pending tăng theo traffic | Busy tăng, queue tăng | Tải tăng vượt khả năng phục vụ, cần capacity/backpressure |
| RPS thấp nhưng p95 cao | Active thấp | Executor queue tăng | Background tasks cạnh tranh tài nguyên hoặc mất worker |
| 5xx tăng, p95 không tăng nhiều | Hikari timeout thấp | Threads bình thường | Có thể lỗi logic, validation, downstream lỗi nhanh |
| Scrape `up=0` | Các series Hikari không cập nhật | JVM threads không cập nhật | Lỗi mạng/Actuator/Prometheus; **chưa đủ bằng chứng** ứng dụng chết |

Các dòng trên là **giả thuyết**, không phải kết luận tự động. Có thể cần app logs, traces, database metrics, JVM GC/CPU, thread dump và khả năng truy cập thật của người dùng.

### 7.2. Ví dụ timeline

~~~text
12:00:00  RPS = 40/s; p95 = 120ms; Hikari active=2/8, pending=0
12:02:00  RPS = 70/s; p95 = 350ms; Hikari active=8/8, pending=5
12:04:00  RPS = 72/s; p95 = 1.5s; Hikari active=8/8, pending=18
12:05:00  5xx tăng; Hikari connection timeouts tăng
~~~

Các con số chỉ để minh họa phương pháp đọc biểu đồ. Điều tra tiếp: database locks, query latency, connection lifetime/usage, transaction giữ connection và concurrency. Không kết luận cần tăng `maximumPoolSize` trước khi đo database thật sự đang làm gì.

### 7.3. Phân biệt target `up` và ứng dụng khỏe

`up{job="spring-boot"} = 1` chỉ nghĩa là Prometheus scrape được `/actuator/prometheus` lần gần nhất. Nó **không** chứng minh database hoạt động, business endpoints trả HTTP 2xx hay thread pool còn capacity.

Ngược lại, `up=0` có thể do scrape path sai, network policy, TLS/auth hoặc timeout. Khi Actuator health check báo `DOWN` vì datasource lỗi, metrics endpoint vẫn có thể hoạt động tùy ứng dụng/cấu hình. Nên theo dõi nhiều chỉ báo thay vì chỉ có một metric.

## 8. Lab tự chứa: Spring Boot MVC + PostgreSQL + Prometheus

Lab dùng Spring Boot 3.x, Java 17+, Maven, PostgreSQL và Docker Compose. Mục tiêu là tạo HTTP traffic, giữ một số JDBC connections trong thời gian ngắn để thấy Hikari pending, sau đó so sánh với JVM/Tomcat threads. **Dữ liệu và credentials chỉ dành cho lab cô lập**, không sử dụng trên production.

Các ví dụ dưới đây là file mà người học có thể tạo **trong thư mục lab riêng**. Bài học này không yêu cầu tạo các file phụ trong cây module tài liệu.

### 8.1. Cấu trúc dự án mẫu

~~~text
spring-metrics-lab/
├── pom.xml
├── Dockerfile
├── compose.yaml
├── prometheus.yml
└── src/main/
    ├── java/com/example/metrics/
    │   ├── MetricsDemoApplication.java
    │   └── DemoController.java
    └── resources/
        └── application.yml
~~~

### 8.2. File pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>

  <groupId>com.example</groupId>
  <artifactId>spring-metrics-lab</artifactId>
  <version>0.0.1-SNAPSHOT</version>

  <properties>
    <java.version>17</java.version>
  </properties>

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
    <dependency>
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
      <groupId>org.postgresql</groupId>
      <artifactId>postgresql</artifactId>
      <scope>runtime</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-maven-plugin</artifactId>
      </plugin>
    </plugins>
  </build>
</project>
~~~

Version `3.5.0` là **mốc minh họa có thật của Spring Boot 3**, không phải lời khẳng định phiên bản mới nhất. Khi vận hành thật, dùng bản vá được hỗ trợ và đã kiểm thử; đối chiếu Micrometer/exporter metric names theo phiên bản triển khai.

### 8.3. File MetricsDemoApplication.java

~~~java
package com.example.metrics;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class MetricsDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(MetricsDemoApplication.class, args);
    }
}
~~~

### 8.4. File DemoController.java

~~~java
package com.example.metrics;

import java.sql.Statement;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class DemoController {
    private final JdbcTemplate jdbc;

    public DemoController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/api/orders/{id}")
    public Map<String, Object> order(@PathVariable long id) {
        Integer probe = jdbc.queryForObject("select 1", Integer.class);
        return Map.of("id", id, "databaseProbe", probe);
    }

    @GetMapping("/api/slow")
    public Map<String, Object> slow(@RequestParam(defaultValue = "300") long ms)
            throws InterruptedException {
        long boundedMs = Math.max(0, Math.min(ms, 1000));
        Thread.sleep(boundedMs); // Chỉ để quan sát blocking worker trong lab.
        return Map.of("sleptMs", boundedMs);
    }

    @GetMapping("/api/error")
    public void error() {
        throw new ResponseStatusException(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Simulated service error for metrics lab"
        );
    }

    @GetMapping("/api/hold-db")
    public String holdDatabaseConnection() {
        return jdbc.execute((ConnectionCallback<String>) connection -> {
            try (Statement statement = connection.createStatement()) {
                statement.execute("select pg_sleep(2)");
            }
            return "ok";
        });
    }
}
~~~

**Giải thích các routes:**

- `/api/orders/{id}` truy vấn `SELECT 1` và trả kết quả; tạo metrics HTTP và Hikari.
- `/api/slow?ms=...` cố ý block một Tomcat worker tối đa 1 giây; không dùng kiểu `Thread.sleep` này trong code production để mô phỏng IO.
- `/api/error` trả lỗi HTTP 503 có chủ đích để quan sát error ratio.
- `/api/hold-db` giữ connection trong khoảng 2 giây bằng `pg_sleep` **chỉ trong lab**, tạo tình huống pool waiting khi có nhiều requests đồng thời. Không thực hiện query ngủ/block trên database thật.

Thông số `id` và `ms` **không trở thành metric labels** khi HTTP meter dùng route template. Việc gắn mã đơn hàng, user email hoặc query string thành nhãn sẽ gây rủi ro bảo mật và cardinality.

### 8.5. File application.yml

~~~yaml
server:
  port: 8080
  tomcat:
    mbeanregistry:
      enabled: true

spring:
  application:
    name: checkout-service
  datasource:
    url: jdbc:postgresql://db:5432/demo
    username: demo
    password: lab_only_password
    hikari:
      pool-name: checkout-pool
      maximum-pool-size: 4
      minimum-idle: 1
      connection-timeout: 8000

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
  metrics:
    tags:
      application: checkout-service
    distribution:
      percentiles-histogram:
        http.server.requests: true
  prometheus:
    metrics:
      export:
        enabled: true
~~~

Lưu ý `spring.datasource.password` là **mật khẩu giả chỉ cho lab**; không đưa bí mật thật vào `application.yml`, Git hoặc image. Trong production, dùng secret manager/workload identity, quyền DB tối thiểu, TLS và rotation. Mật khẩu có thể được override bằng environment `SPRING_DATASOURCE_PASSWORD` khi triển khai.

`maximum-pool-size: 4` và `connection-timeout: 8000` cố ý giúp tái hiện trạng thái pending mà không cần tạo tải lớn. Khi nhiều requests chờ lâu hơn 8 giây, các lệnh có thể timeout; đây là hành vi có thể quan sát trong lab, không phải cấu hình tối ưu cho production.

### 8.6. Dockerfile

~~~dockerfile
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /src
COPY pom.xml .
RUN mvn -q -DskipTests dependency:go-offline
COPY src ./src
RUN mvn -q -DskipTests package

FROM eclipse-temurin:17-jre
WORKDIR /app
COPY --from=build /src/target/*.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Trong production, pin base image digest và scan các dependencies/bản vá bảo mật. Không copy source có secrets hoặc private keys vào build context. Lab sử dụng image Maven để dựng artifact, sau đó chạy bằng JRE riêng.

### 8.7. File compose.yaml

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: lab_only_password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 20

  app:
    build: .
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8080"

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - app

volumes:
  prometheus-data:
~~~

Trong lab, cổng host chỉ bind `127.0.0.1`. Prometheus sẽ truy cập Spring Boot qua tên service `app:8080` trong Compose network; **`localhost:8080` bên trong container Prometheus không phải địa chỉ Spring Boot**. Dùng image tag cụ thể thay cho `latest` ở production và không cấu hình HTTP management endpoint không có auth trên mạng công cộng.

### 8.8. File prometheus.yml

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: spring-boot
    metrics_path: /actuator/prometheus
    scrape_timeout: 5s
    static_configs:
      - targets: ["app:8080"]
        labels:
          service: checkout
          environment: lab
~~~

Job Spring Boot phải chỉ định `metrics_path: /actuator/prometheus`, thay vì mặc định `/metrics`. Labels `service="checkout"` và `environment="lab"` được thêm ở cấp target; chúng giúp tổng hợp theo hệ thống mà không phải gắn vào mọi meter trong code ứng dụng.

## 9. Chạy lab, tạo tải và quan sát metrics

### 9.1. Khởi động và xác minh endpoints

Tại thư mục lab:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=60 app
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Kiểm tra:

~~~bash
curl -i http://127.0.0.1:8080/actuator/health
curl -fsS http://127.0.0.1:8080/actuator/prometheus
curl -fsS http://127.0.0.1:8080/api/orders/123
curl -i http://127.0.0.1:8080/api/error
~~~

`/api/error` trả HTTP 503 có chủ đích; lệnh `curl -i` giúp xem status mà không coi đó là lỗi cú pháp. Endpoint `/actuator/prometheus` phải trả exposition có tên metric và labels. Nếu thấy `404`, kiểm tra dependencies/exposure/path. Nếu `/actuator/health` chưa UP, kiểm tra logs và DB trước.

Mở Prometheus UI:

~~~text
http://127.0.0.1:9090/targets
~~~

Job `spring-boot` cần hiển thị endpoint `http://app:8080/actuator/prometheus` trạng thái UP. Trong PromQL:

~~~promql
up{job="spring-boot"}

http_server_requests_seconds_count{job="spring-boot"}

hikaricp_connections_active{job="spring-boot"}

jvm_threads_live_threads{job="spring-boot"}
~~~

Một metric chỉ xuất hiện sau khi component đã được khởi tạo hoặc có quan sát phù hợp. Ví dụ HTTP requests theo route chỉ xuất hiện sau khi route được gọi, Hikari pool được tạo khi datasource được sử dụng và Tomcat thread metrics có thể cần MBeans đã bật.

### 9.2. Tạo traffic cho HTTP

Chạy một số requests mẫu bằng Bash:

~~~bash
for i in $(seq 1 30); do
  curl -fsS "http://127.0.0.1:8080/api/orders/$i" > /dev/null
done

for i in $(seq 1 10); do
  curl -s -o /dev/null "http://127.0.0.1:8080/api/slow?ms=300"
done

for i in $(seq 1 5); do
  curl -s -o /dev/null "http://127.0.0.1:8080/api/error"
done
~~~

Đây là số request nhỏ chỉ dành cho lab. Trên Windows PowerShell có thể dùng vòng lặp tương ứng với `Invoke-WebRequest`; không chạy load test đối với production nếu không có quyền/phương án giới hạn.

Thử:

~~~promql
sum by (uri, status) (
  rate(http_server_requests_seconds_count{job="spring-boot"}[1m])
)

histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{job="spring-boot"}[1m])
  )
)
~~~

Đợi ít nhất hai lần scrape trong cửa sổ; nếu kết quả ít dữ liệu, tăng thời gian quan sát hoặc đổi khoảng `[5m]`. Với ít request, p95 từ buckets có sai số lượng tử hóa và có thể nhạy với số mẫu; đừng dùng kết quả vài chục request để kết luận SLO.

### 9.3. Làm HikariCP pool pending trong lab

Mở một shell Bash khác, chạy đồng thời 12 requests giữ JDBC connection:

~~~bash
for i in $(seq 1 12); do
  curl -s -o /dev/null http://127.0.0.1:8080/api/hold-db &
done
wait
~~~

Do pool tối đa 4 connections, các request khác có thể phải **pending** trước khi được phục vụ. Lặp lại một vài vòng và quan sát ngay tại Prometheus:

~~~promql
hikaricp_connections_active{job="spring-boot"}
hikaricp_connections_pending{job="spring-boot"}
hikaricp_connections_idle{job="spring-boot"}
hikaricp_connections_max{job="spring-boot"}

increase(hikaricp_connections_timeout_total{job="spring-boot"}[5m])
~~~

**Cảnh báo về quan sát:** đợt tải 2–6 giây có thể **không trùng đúng thời điểm scrape 10 giây/lần**; Prometheus có thể không bắt được đỉnh pending. Để thấy rõ hơn, tạo các đợt tải lặp lại trong thời gian đủ dài trong lab hoặc giảm `scrape_interval` có kiểm soát. Không suy diễn `pending=0` tại vài mốc scrape nghĩa là không hề có queue ở giữa các mốc.

### 9.4. Quan sát JVM/Tomcat threads

Trong lúc gửi tải:

~~~promql
jvm_threads_live_threads{job="spring-boot"}
jvm_threads_states_threads{job="spring-boot"}

tomcat_threads_busy_threads{job="spring-boot"}
tomcat_threads_current_threads{job="spring-boot"}
tomcat_threads_config_max_threads{job="spring-boot"}
~~~

So sánh thời điểm Tomcat busy tăng và Hikari pending tăng. Nếu Tomcat busy tăng nhưng Hikari còn idle, cần tìm nguyên nhân khác như sleep, HTTP downstream, locks hoặc CPU. Nếu `jvm_threads_live_threads` tăng, kiểm tra xem đó là growth có chủ đích theo worker pool hay dấu hiệu thread leak; không suy luận chỉ từ một sample.

### 9.5. Kết thúc lab

~~~bash
docker compose down
~~~

`docker compose down` mặc định không xóa named volume `prometheus-data`; Prometheus có thể còn dữ liệu lịch sử khi bạn chạy lại lab. Nếu cần reset lab, phải nhận thức rõ thao tác xóa volume sẽ làm mất dữ liệu; không áp dụng lệnh xóa này cho môi trường cần bảo toàn TSDB.

## 10. Dashboard Grafana và alerting rules mẫu

### 10.1. Bố cục dashboard hợp lý

| Panel | Query/đại lượng | Mục đích |
| --- | --- | --- |
| HTTP RPS | `sum by (service)(rate(http_server_requests_seconds_count[5m]))` | Phát hiện tăng tải |
| HTTP 5xx RPS | `sum by (service)(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))` | Phân biệt lỗi 5xx với request rate |
| HTTP p95 | `histogram_quantile(0.95,sum by(le,uri)(rate(http_server_requests_seconds_bucket[5m])))` | Route nào chậm |
| Hikari active/max | `hikaricp_connections_active` và `hikaricp_connections_max` | Mức sử dụng connection pool |
| Hikari pending/timeouts | `hikaricp_connections_pending`, `rate(hikaricp_connections_timeout_total[5m])` | Chờ connection và thất bại |
| Tomcat busy/max | `tomcat_threads_busy_threads`, `tomcat_threads_config_max_threads` | Worker saturation |
| JVM thread states | `jvm_threads_states_threads` | Blocked/waiting/runnable |
| Scrape | `up{job="spring-boot"}` và `scrape_duration_seconds` | Tình trạng thu thập dữ liệu |

Gắn nhãn `service`, `environment` và `instance` từ Prometheus discovery/target labels, không gắn email, session ID hoặc dynamic URL để làm dashboard filters. Nếu Grafana và Prometheus là hai containers trong cùng Compose network, URL data source thông thường là `http://prometheus:9090`, không phải `localhost:9090` từ phía Grafana.

### 10.2. Alerting rules: pool saturation và target down

~~~yaml
groups:
  - name: spring-boot-health
    rules:
      - alert: SpringBootMetricsTargetDown
        expr: up{job="spring-boot"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được Spring Boot tại {{ $labels.instance }}"
          description: "Kiểm tra /actuator/prometheus, network, TLS/auth và target."

      - alert: HikariConnectionsSaturated
        expr: |
          (
            hikaricp_connections_active{job="spring-boot"}
            /
            clamp_min(hikaricp_connections_max{job="spring-boot"}, 1)
          ) > 0.9
          and
          hikaricp_connections_pending{job="spring-boot"} > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Hikari connection pool {{ $labels.pool }} có dấu hiệu bão hòa"
          description: "Active gần max và có requests đang chờ connection."

      - alert: HikariConnectionTimeouts
        expr: increase(hikaricp_connections_timeout_total{job="spring-boot"}[5m]) > 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Có timeout khi mượn connection từ pool {{ $labels.pool }}"
~~~

Các rules giả định gauges của cùng pool có labels trùng khớp để PromQL ghép vector. Nếu source metric labels khác, cần điều chỉnh vector matching có chủ đích. Các ngưỡng chỉ là **ví dụ để học**, không phải SLO chung mọi hệ thống. Alertmanager xử lý group/route/notification; nếu Prometheus dừng hoặc target bị xóa hoàn toàn khỏi discovery, chỉ `up=0` có thể không đủ.

### 10.3. Không trộn đơn vị và kiểu metric

Khi đặt Grafana units:

- `http_server_requests_seconds_*` → seconds cho latency; `rate(_count)` → requests/second.
- `hikaricp_connections_*` → số lượng connections; `connections_timeout_total` qua `rate()` → timeouts/second.
- `jvm_threads_*`, `tomcat_threads_*` → số threads.
- Tỷ lệ pool active/max → percent.

Đừng đặt `requests/second` cho raw Counter tích lũy, hoặc sử dụng `rate(jvm_threads_live_threads[5m])` để diễn giải số thread đang sống.

## 11. Troubleshooting: metric không có hoặc số liệu mâu thuẫn

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `/actuator/prometheus` trả 404 | Thiếu Actuator/Prometheus registry hoặc endpoint chưa expose | Dependencies, `management.endpoints.web.exposure.include`, base path |
| `/actuator/prometheus` trả 401/403 | Security filter/proxy yêu cầu auth | Xác minh chính sách; cấu hình auth riêng cho Prometheus, không mở mọi endpoint |
| Prometheus `up=0` | Sai target hostname/port/path, network/TLS/auth, timeout | Targets `lastError`, `scrapeUrl`, `app:8080` reachable từ container |
| `up=1` nhưng HTTP metric của route chưa có | Chưa có request thành công/khớp route, metric filter hoặc phiên bản khác | Gọi route, kiểm tra raw exposure, labels và `metric_relabel_configs` |
| Có `_count` và `_sum` nhưng không có `_bucket` | Histogram chưa bật cho `http.server.requests` hoặc config khác | Kiểm tra property và raw meter |
| P95 trống | Không có buckets, chưa đủ samples, nhầm tên/labels | Thử raw `_bucket`, cửa sổ thời gian và `le` |
| `hikaricp_connections_active` không có | Chưa dùng Hikari/DataSource chưa khởi tạo, pool khác, binder chưa hoạt động | Kiểm tra dependencies, datasource bean, registry và raw `/metrics` |
| Hikari pending tăng nhưng HTTP RPS thấp | Queries giữ connection lâu, lock waits, task nền dùng pool | Kiểm tra DB exporter/locks, transaction durations, threads |
| `hikaricp_connections_timeout_total` có rate tăng | Chờ pool quá lâu hoặc DB không trả connection | Xem Hikari logs, DB latency, pool size, connectionTimeout |
| Tomcat metrics không có | Dùng server khác hoặc Tomcat MBeans/metrics chưa bật | Kiểm tra servlet container, `server.tomcat.mbeanregistry.enabled` |
| Executor metrics không có | Executor không được Micrometer bind/instrument | Kiểm tra bean type, binder, meter registry, phiên bản |
| JVM threads tăng | Worker pool scale theo tải hoặc leak/thread churn | Xem states, thread dumps, executor/connector pool, CPU |
| HTTP latency tăng nhưng pool không bão hòa | Downstream HTTP, CPU/GC, locks, thread starvation | Kiểm tra GC, CPU, threads, tracing, client metrics |
| HTTP status 5xx xuất hiện nhưng error rate query rỗng | Không có 5xx series tại đúng selector/range hoặc nhãn status khác | Query raw `_count`, xem labels/status và timestamp |
| Grafana `No data` nhưng Prometheus có dữ liệu | Sai data source URL, label filters, time range hoặc permissions | Chạy query ở Prometheus UI trước, rồi kiểm tra Grafana |
| Tăng số series bất thường | URI dùng raw ID, quá nhiều labels động, histogram buckets nhiều | Kiểm tra `prometheus_tsdb_head_series`, route templates, buckets |

### 11.1. Runbook bảy bước

1. **Ứng dụng thực sự hoạt động?** Kiểm tra `/actuator/health` và route business, phân biệt health với metrics.
2. **Actuator có công bố metrics?** Kiểm tra `/actuator/prometheus`; xác minh tên đã export và labels.
3. **Prometheus scrape được không?** Kiểm tra `/targets`, `up{job="spring-boot"}` và `lastError`.
4. **HTTP đã có samples đủ để tính rate?** Truy vấn raw `http_server_requests_seconds_count`, rồi `rate()`.
5. **DB pool đang chờ?** So sánh active, idle, pending, max và timeout Counter.
6. **Worker hoặc executor có nghẽn?** So sánh JVM state, Tomcat busy/max và executor queue; xem thread dump/traces nếu cần.
7. **Query/Grafana/rules có đúng?** Kiểm tra đơn vị, label filters, time range, histogram buckets, data source và alert thresholds.

Đi theo **chặng đầu tiên bị lỗi**, không thay đại trà memory/threads/pool settings chỉ vì một panel đổi màu.

## 12. Các lỗi thiết kế metric thường gặp

### 12.1. Labels động gây cardinality

Không gắn:

- `user_id`, email, session ID hoặc access token.
- Raw request URI với mỗi order ID khác nhau.
- Exception message chứa SQL hoặc dữ liệu khách hàng.
- Thread name có số thứ tự thay đổi liên tục, connection ID, request ID.
- Dữ liệu query string hoặc payload vào HELP/metadata/alert annotation.

Nếu có 10 replicas × 40 route templates × 5 status classes × 4 HTTP methods, số tổ hợp lý thuyết cho một nhóm metric là **8.000 series** trước khi xét các labels khác. Khi bật classic histogram với nhiều bucket `le`, lượng series tăng thêm theo số buckets; cần thiết kế bucket boundaries dựa vào SLO, không bật mọi distribution cho mọi route một cách vô hạn.

### 12.2. Hiểu sai sampling

Một đợt Hikari pending kéo dài 2 giây có thể nằm **giữa hai lần scrape cách 15 giây** và không xuất hiện trong Gauge. Trong khi đó, Counter `hikaricp_connections_timeout_total` lưu tổng số timeout nên `increase()` có thể giúp nhận ra sự kiện xảy ra giữa các lần scrape, miễn là process không mất dữ liệu do reset/churn và có samples đủ để tính.

Với các vấn đề ngắn, có thể bổ sung tracing, logs hoặc metrics có distribution/counter thiết kế phù hợp. Tăng tần suất scrape có chi phí và không phải giải pháp duy nhất.

### 12.3. Bỏ qua môi trường và phiên bản

Các metrics có thể khác khi:

- Spring Boot 2.x so với 3.x/4.x; Micrometer/Prometheus client đổi naming.
- Embedded Tomcat so với Jetty/Netty.
- JDBC/HikariCP so với R2DBC hoặc connection pool khác.
- Classic histogram so với native histogram.
- Management endpoint có path/cổng riêng hoặc security policy khác.

Trước khi áp dashboard từ mẫu trên mạng, hãy đối chiếu **tên metric thật và labels thật** của instance đang chạy. Một query không có kết quả đôi khi do metric chưa tồn tại, không phải hệ thống đang có giá trị 0.

## 13. Câu hỏi và bài tập tự kiểm tra

1. Vì sao cần cả `spring-boot-starter-actuator` và `micrometer-registry-prometheus` để có `/actuator/prometheus`?
2. Phân biệt `/actuator/health`, `/actuator/prometheus` và `up{job="spring-boot"}`. Mỗi tín hiệu xác nhận điều gì?
3. Vì sao `http_server_requests_seconds_count` thích hợp với `rate()` nhưng `hikaricp_connections_active` không?
4. Khi histogram được bật, tại sao p95 phải tính từ `http_server_requests_seconds_bucket` cùng label `le`, thay vì trung bình `_sum/_count`?
5. Một ứng dụng có 10 HTTP requests/giây và 0 lỗi 5xx. Vì sao truy vấn lọc riêng `status=~"5.."` có thể trả kết quả rỗng? Cách biểu diễn tỷ lệ lỗi 0 trong PromQL?
6. Giải thích ý nghĩa `hikaricp_connections_active=4`, `max=4`, `pending=12` và `idle=0` trong một pool.
7. Nếu pool pending tăng nhưng PostgreSQL CPU còn thấp, nêu ba nguyên nhân không liên quan đến thiếu CPU.
8. `jvm_threads_live_threads`, `tomcat_threads_busy_threads` và `executor_queued_tasks` đại diện ba phạm vi giám sát khác nhau thế nào?
9. Vì sao số JVM threads ở trạng thái WAITING cao không đủ chứng minh thread deadlock?
10. Một lab cố ý giữ 12 JDBC connections trong 2–6 giây nhưng `hikaricp_connections_pending` luôn bằng 0 ở lần scrape. Có thể do đâu?
11. Nếu ứng dụng trả HTTP 503 cho `/api/error`, metric nào cần theo dõi để tính lỗi và metric nào chỉ cho biết Prometheus scrape thành công?
12. Tại sao tăng Hikari `maximumPoolSize` có thể khiến database kém ổn định hơn?
13. Trong Docker Compose, vì sao `targets: ["localhost:8080"]` sai nếu Prometheus và Spring Boot nằm ở hai containers khác nhau?
14. Đưa ra dashboard gồm ít nhất sáu panels liên kết HTTP rate/p95/5xx, Hikari, Tomcat/JVM và scrape.
15. Một hệ thống gắn `uri="/api/orders/12345"` thay vì route template. Rủi ro bảo mật và cardinality là gì? Sửa ở tầng nào?
16. Viết hai alert khác nhau: scrape target DOWN và connection pool có dấu hiệu saturation. Vì sao không nên dùng một alert thay thế cả hai?

**Gợi ý đối chiếu:**

- `/actuator/health` là sức khỏe ứng dụng; `/actuator/prometheus` là dữ liệu exposition; `up` là kết quả scrape của Prometheus.
- Counter/Timer count thích hợp `rate()`; Gauge nên đọc mức hiện tại hoặc aggregate theo thời gian.
- Hikari pending tăng cùng active≈max chỉ là dấu hiệu contention; phải kiểm tra SQL/locks/DB concurrency.
- JVM thread states không phải cùng khái niệm với Tomcat worker pool hoặc executor queue.
- Histogram p95 phải giữ buckets/`le` khi aggregate; trung bình không phải p95.
- `localhost` trong container Prometheus trỏ vào chính nó; route templates giúp tránh mỗi request sinh một series.

## 14. Checklist vận hành và nguồn tham khảo

Trước khi đưa dashboard/alerts vào production:

- [ ] Xác nhận Spring Boot/Actuator/Micrometer versions và Prometheus registry hoạt động.
- [ ] Chỉ expose những Actuator endpoints cần thiết; bảo vệ path, network, auth/TLS.
- [ ] Prometheus scrape đúng `metrics_path` và labels từ service discovery có owner rõ ràng.
- [ ] Đọc raw metrics để biết tên thật, units, labels và histogram có tồn tại.
- [ ] HTTP `uri` dùng route template; không chứa user ID, order ID hay token.
- [ ] Dùng `rate()` cho Counters và Timer counts/sums, không dùng cho pool/thread Gauges.
- [ ] Khi tính latency p95 từ classic histogram, giữ `le` trong aggregation.
- [ ] Phân biệt Hikari pending/active/timeout và dữ liệu database-side.
- [ ] Kiểm tra Tomcat vs Jetty/Netty và async executor có được instrument chưa.
- [ ] Theo dõi histogram bucket/cardinality và scrape duration; giới hạn nhãn động.
- [ ] Recording/alerting rules có ngưỡng phù hợp SLO, có đủ samples/traffic, và Alertmanager hoạt động.
- [ ] Có runbook liên kết HTTP → Hikari → threads → DB, không mặc định tăng pool/threads là giải pháp.

Tài liệu tham khảo để đối chiếu cấu hình theo phiên bản thực tế:

- [Spring Boot Actuator: metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
- [Spring Boot Actuator: endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).
- [Micrometer concepts: timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).
- [Micrometer concepts: histograms and percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html).
- [Prometheus querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).
- [HikariCP repository and configuration](https://github.com/brettwooldridge/HikariCP).

**Kết luận:** Đọc metrics Spring Boot đúng cách nghĩa là hiểu **mối quan hệ giữa tải HTTP, khả năng mượn JDBC connection và tài nguyên xử lý của JVM/Tomcat/executor**. Xác minh nguồn metrics và label schema trước, dùng `rate()`/`histogram_quantile()` đúng với kiểu dữ liệu, kết hợp Gauges Hikari và threads để đặt giả thuyết, rồi đối chiếu với SQL/GC/traces trước khi thay đổi cấu hình vận hành.
