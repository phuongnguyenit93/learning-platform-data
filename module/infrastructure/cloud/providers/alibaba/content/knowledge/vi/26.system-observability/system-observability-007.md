# Dashboard Grafana và theo dõi chỉ số dịch vụ

## 1. Bối cảnh và mục tiêu

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM/VPC, ECS, OSS, cơ sở dữ liệu, container đến AI và xử lý sự kiện. Ở chương **Quan sát hệ thống**, dashboard cần giúp người vận hành biết dịch vụ có khỏe không, khách hàng có bị ảnh hưởng không, vấn đề nằm ở đâu và thay đổi nào làm tình hình tốt lên hoặc xấu đi.

Giả sử hệ thống thương mại điện tử có `orders-api` viết bằng Spring Boot, chạy 3 Pod trên **Container Service for Kubernetes (ACK)**, được truy cập qua **Application Load Balancer (ALB)**. API gọi **RDS/PolarDB** và xuất thông điệp sang **ApsaraMQ**. Lúc 10:00, người dùng phản ánh tạo đơn chậm; CPU của một Pod chỉ khoảng 45%. Nếu chỉ có dashboard CPU/RAM, đội vận hành khó biết p99 có tăng, HikariCP có cạn connection, ALB có lỗi hay database đang chờ lock.

Bài này hướng dẫn triển khai và sử dụng **Grafana dashboard với Managed Service for Prometheus** trong hệ sinh thái Alibaba Cloud. Sau bài học, bạn có thể:

- Phân biệt Grafana, nguồn dữ liệu Prometheus/ARMS, metric, label, panel, dashboard và alert.
- Thu thập metric Java/Spring Boot và các chỉ số hạ tầng ACK/ECS qua Prometheus-compatible endpoints.
- Thiết kế dashboard theo **RED** (Rate, Errors, Duration), **USE** (Utilization, Saturation, Errors) và bốn tín hiệu vàng của SRE.
- Viết và diễn giải các truy vấn **PromQL** cho request rate, error rate, p95/p99, JVM, HikariCP và CPU throttling.
- Tạo biến lọc môi trường, service, namespace; dùng annotation để đối chiếu thời điểm deploy và liên kết từ dashboard tới traces/logs.
- Cấu hình cảnh báo gắn với SLO, phân biệt cảnh báo với thay đổi data source, xử lý tình huống mất metric và giảm alert noise.
- Kiểm soát quyền truy cập, cardinatity của time series, retention và chi phí observability.
- Thực hành điều tra một sự cố dịch vụ bằng dashboard kết hợp logs và traces.

Phạm vi ví dụ: **Spring Boot 3.x, Micrometer, Java 17/21, ACK và Managed Service for Prometheus/Managed Service for Grafana**. Tên menu/edition và metric có thể khác theo phiên bản dịch vụ, exporter, region hoặc hệ thống quan sát đã chọn; hãy xác minh bằng metric có thật trước khi sao chép câu truy vấn.

## 2. Kiến trúc metrics, Grafana và Alibaba Cloud

**Metric** là phép đo dạng chuỗi thời gian, ví dụ số request HTTP, thời gian chạy GC hoặc số connection đang dùng. Mỗi chuỗi có tên metric và tập labels như `service=orders-api`, `namespace=prod`. **Prometheus** thu thập/lưu/query metric; **Grafana** đọc một hoặc nhiều data source và hiển thị dashboard. Grafana không tự trở thành database metric chỉ vì ta tạo dashboard.

**Managed Service for Prometheus** là dịch vụ Prometheus-compatible được Alibaba Cloud quản lý, có thể thu thập dữ liệu từ ACK, ECS, ứng dụng và dịch vụ cloud. **Managed Service for Grafana** cho phép dùng Grafana workspace/dashboards và đồng bộ một số Alibaba Cloud data source. **ARMS Application Monitoring** cung cấp application metrics, tracing và chẩn đoán giao dịch; **Simple Log Service (SLS)** cung cấp logs; **CloudMonitor** cung cấp các chỉ số của tài nguyên cloud. Mỗi loại dữ liệu có phạm vi, thời gian lưu, phí và quyền truy cập riêng.

```mermaid
flowchart LR
    A["Spring Boot / Micrometer<br/>/actuator/prometheus"] -->|"Scrape"| P["Managed Service<br/>for Prometheus"]
    K["ACK kubelet / cAdvisor<br/>kube-state-metrics"] --> P
    E["ECS / ALB / RDS / Redis<br/>cloud metrics integration"] --> P
    R["ARMS Application Monitoring<br/>metrics"] --> P
    P -->|"PromQL"| G["Managed Service for Grafana<br/>workspace + dashboards"]
    G --> U["SRE / developers<br/>dashboards"]
    P --> Q["Prometheus alert rules"]
    Q --> N["Notification policies<br/>on-call"]
    R -. "Trace Explorer" .-> U
    L["SLS logs"] -. "Log correlation" .-> U
```

Sơ đồ mô tả một **kiến trúc khả thi**, không ngụ ý tất cả dữ liệu đều tự đồng bộ vào cùng một Prometheus instance. Ví dụ metric RDS thường cần integration/extension tương ứng; app metric muốn thu qua `/actuator/prometheus` cần cấu hình discovery/scrape; ARMS metric và Spring Boot metric có thể có tên khác nhau dù cùng đo HTTP requests.

### 2.1. Chọn nơi đặt hệ thống quan sát

| Phương án | Phù hợp khi | Lưu ý |
| --- | --- | --- |
| Managed Service for Prometheus + Managed Service for Grafana | Muốn giảm công vận hành Prometheus/Grafana, đã triển khai workload trên Alibaba Cloud | Kiểm tra edition, vùng, quota, retention, phí thu thập/chỉ số và quyền truy cập. |
| Managed Service for Prometheus + Grafana tự quản lý | Đã có Grafana riêng, muốn đọc data source của Alibaba Cloud | Cấu hình datasource URL/auth, TLS, firewall/VPC, RBAC; tự vận hành Grafana. |
| Prometheus + Grafana tự quản lý trên ACK/ECS | Cần chủ động control plane, storage và version hoặc có yêu cầu triển khai đặc thù | Tự chịu trách nhiệm HA, storage, retention, upgrade, backup và bảo mật. |
| ARMS Application Monitoring dashboards | Muốn xem sẵn giao dịch, dependency, JVM và slow traces theo agent hỗ trợ | Phạm vi metric phụ thuộc cách ingestion và agent; vẫn có thể tích hợp dashboard tùy biến. |

Theo tài liệu ACK cập nhật năm 2026, Managed Service for Prometheus có **Basic Edition** và **Pro Edition** với khác biệt về collector management, retention và khả năng đáp ứng; ví dụ tài liệu nêu Basic retention 7 ngày và Pro 90 ngày ở cấu hình/edition tương ứng. Đây là **đặc điểm sản phẩm theo phiên bản**, không mặc định mọi instance/account đều có cùng retention. Cần kiểm tra console và bảng giá trước khi chọn thời gian lưu, vì tăng cardinality có thể khiến chi phí tăng nhanh.

## 3. Thiết kế dashboard dựa trên câu hỏi vận hành

Một dashboard có giá trị trả lời câu hỏi nhanh, từ tổng quan tới tầng chi tiết:

1. **Khách hàng có bị ảnh hưởng?** SLO/availability, success rate, p95/p99, request/giây, 4xx/5xx, latency ở ALB và ứng dụng.
2. **Dịch vụ có quá tải?** CPU/RAM/GC/threads, HikariCP, connection pool, worker queue, số Pod ready và replica.
3. **Phụ thuộc nào gây trễ?** RDS slow SQL, số connection, Redis, ALB target errors, external HTTP, MQ lag/backlog.
4. **Thay đổi nào có liên quan?** Deploy version, HPA scaling, cấu hình, restart/OOMKilled, alert và incident annotations.
5. **Quan sát còn hoạt động?** Scrape health, missing series, exporter errors, độ trễ pipeline và tình trạng alert evaluation.

### 3.1. RED, USE và Golden Signals

| Khung tư duy | Chỉ số cần xem | Phù hợp |
| --- | --- | --- |
| **RED** | Rate (request/giây), Errors (tỷ lệ lỗi), Duration (latency histogram) | Service nhận request HTTP/gRPC, RPC client, message handlers. |
| **USE** | Utilization (CPU/RAM/connection usage), Saturation (throttling/queue/pending), Errors (OOM/restarts/I/O failures) | CPU/container, pool, network, storage và downstream. |
| **Golden Signals** | Latency, Traffic, Errors, Saturation | Dashboard tổng quan sức khỏe dịch vụ và SLO. |

**Lưu ý:** CPU utilization 45% không chứng minh dịch vụ không nghẽn. Một thread pool có 100/100 worker bận chờ RDS vẫn có thể dùng CPU thấp; `p99` vẫn tăng vì chờ I/O/pool. Nên ghép **service health** với **resource saturation**.

### 3.2. Bố cục dashboard cho `orders-api`

| Hàng/panel | Visualization | Đơn vị | Câu hỏi |
| --- | --- | --- | --- |
| SLO status, request rate, error rate, p95/p99 | Stat + time series | req/s, %, ms hoặc s | Người dùng có đang bị ảnh hưởng? |
| Request duration theo route và HTTP status | Time series/heatmap | seconds | Route nào chậm, ảnh hưởng bao nhiêu request? |
| Pod ready, restart count, CPU, throttling, memory | Stat + time series | count, cores, %, bytes | Ứng dụng còn capacity không? |
| JVM heap, GC pauses, thread count | Time series | bytes, seconds, threads | Có áp lực heap/GC/thread không? |
| Hikari active/idle/pending/max và acquisition time | Time series | connections, seconds | Có request phải chờ kết nối DB? |
| Database CPU, session, slow SQL và lock wait | Time series + link chi tiết | %, count, ms | RDS/PolarDB đang chậm hay client pool chờ? |
| ALB request/upstream duration, 502/503/504 | Time series | seconds, count | Độ trễ nằm ở edge hay backend? |
| Deploy annotations, alert state và log/trace links | Annotation/table/link | UTC timestamp | Sự cố trùng thay đổi nào? |

Đối với dịch vụ xử lý message, thay request rate bằng **message receive/processed rate**, errors, processing duration, queue depth/age. Với batch, theo dõi số job thành công, thời gian hoàn tất, backlog và failure retry; không rập khuôn dashboard HTTP cho mọi loại service.

## 4. Chuẩn bị dữ liệu từ Spring Boot

### 4.1. Thêm Micrometer/Prometheus registry

Với Maven đang dùng Spring Boot parent/BOM:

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

Spring Boot Actuator tự cấu hình nhiều metrics: JVM, system/process, HTTP server, datasource/HikariCP (khi bean/driver được hỗ trợ). Với Spring MVC và Micrometer conventions thường thấy tên **`http.server.requests`** trong `/actuator/metrics`, tương ứng Prometheus dạng `http_server_requests_seconds_*`. Nếu dùng OpenTelemetry conventions/exporter khác, HTTP duration có thể là **`http.server.request.duration`** và tên Prometheus có thể khác; không ép mọi data source dùng một query duy nhất.

### 4.2. `application.yml`

```yaml
spring:
  application:
    name: orders-api

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    tags:
      application: orders-api
      environment: production
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: [100ms, 300ms, 800ms, 2s]
```

Giải thích:

- `/actuator/prometheus` xuất metric cho hệ thống scrape; endpoint này **không mặc định công khai** khi chưa cấu hình expose.
- `percentiles-histogram` bật bucket phục vụ `histogram_quantile`; `slo` thêm các bucket có ích quanh ngưỡng mục tiêu.
- Nhãn `application`/`environment` cố định giúp lọc, nhưng triển khai nhiều service nên chuẩn hóa cùng một quy ước trong toàn hệ thống.
- `health`/`info`/`prometheus` không nên đi qua public ALB. Trong production nên đặt management port riêng hoặc định tuyến nội bộ với NetworkPolicy/mTLS/authorization.
- Tăng số bucket và số label làm tăng time series. Chỉ đo histogram ở những phép đo có giá trị SLO; tránh bật vô số bucket không dùng.

**Thử cục bộ:**

```bash
curl --fail --silent http://127.0.0.1:8080/actuator/prometheus | head -n 40
```

Nếu chỉ thấy JVM metrics mà chưa có HTTP metrics, hãy thực hiện một HTTP request trước: một số meter chỉ xuất hiện sau khi có quan sát đầu tiên. Dùng `curl` trong mạng nội bộ với endpoint được bảo vệ; không mở port quản trị ra Internet để kiểm tra.

### 4.3. Tạo metric nghiệp vụ có cardinality thấp

Giả sử ứng dụng muốn đo thời gian kiểm tra trạng thái đơn. Đặt metric riêng và **không** gắn `orderId`/`userId`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderStatusReader {
    private final JdbcTemplate jdbc;
    private final Timer timer;

    public OrderStatusReader(JdbcTemplate jdbc, MeterRegistry registry) {
        this.jdbc = jdbc;
        this.timer = Timer.builder("orders.status.lookup")
                .description("Elapsed time to look up an order status")
                .tag("dependency", "rds")
                .publishPercentileHistogram()
                .register(registry);
    }

    public String read(long orderId) {
        return timer.record(() -> jdbc.queryForObject(
                "SELECT status FROM orders WHERE id = ?",
                String.class, orderId));
    }
}
```

Timer đo **thời gian phía ứng dụng từ trước gọi JDBC tới khi nhận kết quả**, có thể gồm HikariCP pool wait, network và SQL execution. Nó không tự cho biết phần SQL chạy trên server RDS chiếm bao nhiêu. Dùng số liệu Hikari, traces JDBC và slow SQL để phân biệt. Với dữ liệu nghiệp vụ thực, tránh lộ giá trị `orderId` trong metrics/logs không kiểm soát; query phải được kiểm thử và đặt timeout phù hợp.

## 5. Thu thập `/actuator/prometheus` từ ACK

### 5.1. Đồng bộ metrics vào Managed Service for Prometheus

Trên ACK có tích hợp Managed Service for Prometheus, các bước cơ bản:

1. Bật/tích hợp Prometheus monitoring cho cluster trong Alibaba Cloud console, kiểm tra instance/region/edition và collector hoạt động.
2. Tạo ứng dụng có endpoint nội bộ `/actuator/prometheus`, xác nhận Service/Pod labels và NetworkPolicy cho phép collector truy cập.
3. Cấu hình scrape bằng **service discovery** hoặc một `ServiceMonitor`/`PodMonitor` nếu môi trường đã cài CRD và bật đồng bộ tương ứng; chọn **một** cơ chế thu thập tránh scrape trùng.
4. Mở Managed Service for Prometheus → instance tương ứng → **Service Discovery / Targets** và kiểm tra target ở trạng thái `UP`.
5. Dùng **Explore/Query** trong Grafana/Prometheus để kiểm tra các metric `up`, `jvm_memory_used_bytes`, `http_server_requests_seconds_count` trước khi xây dashboard.

Managed Service for Prometheus có hỗ trợ đồng bộ ServiceMonitor/PodMonitor tùy phiên bản addon. Với một số cluster, tài liệu Alibaba Cloud hướng dẫn annotation `arms.prometheus.io/discovery: "true"` trên resource để khám phá; **annotation này không tự thay thế việc bật tính năng đồng bộ và khớp selector trong instance**. Trước khi khai báo, kiểm tra có rule scrape nào đã thu thập cùng endpoint chưa; nhân đôi target sẽ khiến số liệu như request rate bị đếm đôi khi tổng hợp theo service.

### 5.2. Ví dụ Service và ServiceMonitor

Giả sử Pod có label `app=orders-api`, chạy Actuator ở port 8080, namespace `orders`; Service chỉ dùng cho mạng nội bộ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api-metrics
  namespace: orders
  labels:
    app: orders-api
spec:
  type: ClusterIP
  selector:
    app: orders-api
  ports:
    - name: metrics
      port: 8080
      targetPort: 8080
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: orders-api
  namespace: orders
  labels:
    app: orders-api
  annotations:
    arms.prometheus.io/discovery: "true"
spec:
  selector:
    matchLabels:
      app: orders-api
  namespaceSelector:
    matchNames: ["orders"]
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 30s
      scrapeTimeout: 10s
```

Ví dụ yêu cầu CRD `monitoring.coreos.com/v1` và cấu hình Managed Service for Prometheus **đã** nhận ServiceMonitor tương ứng. `namespaceSelector` chọn namespace chứa **Service**; `selector` chọn **labels của Service**, không phải labels của Pod. Nếu màn hình discovery/collector của cluster quy định khác, hãy dùng cấu hình được hỗ trợ tại môi trường đó. Không tạo ServiceMonitor khi đã dùng cơ chế discovery từ annotation/console cho cùng target.

Để phân quyền chặt hơn, ứng dụng thực tế thường dùng management port riêng hoặc Service dành riêng cho metrics và NetworkPolicy chỉ cho collector truy cập. Khi dùng một port HTTP chung, phải bảo đảm Ingress/public ALB không route vào `/actuator/*`.

### 5.3. Kiểm tra từ Kubernetes và data source

```bash
kubectl -n orders get svc orders-api-metrics -o wide
kubectl -n orders get servicemonitor orders-api -o yaml
kubectl -n orders get pods -l app=orders-api -o wide

# Khi có quyền phù hợp, kiểm tra metrics từ Service bằng Pod debug
# hoặc port-forward tạm vào máy quản trị an toàn:
kubectl -n orders port-forward svc/orders-api-metrics 18080:8080
curl -fsS http://127.0.0.1:18080/actuator/prometheus
```

Lệnh `port-forward` là thao tác tương tác trong phiên terminal, cần chạy `curl` ở terminal khác sau khi port-forward đang hoạt động. Khi thao tác thông qua các công cụ của máy cá nhân, giới hạn kết nối lắng nghe trên localhost và kết thúc port-forward sau kiểm tra.

Trong query editor của Prometheus, thử:

```promql
up{job=~".*orders-api.*"}
```

`job` và `instance` được tạo theo scrape config và có thể khác tên `orders-api`; hãy quan sát labels thực từ mục **Targets** rồi sửa filter. `up=1` nghĩa target scrape thành công theo cơ chế Prometheus, **không** chứng minh API nghiệp vụ đang đáp ứng SLO. `up=0` nghĩa scrape thất bại; **không thể kết luận ngay Java process đã chết** vì có thể do NetworkPolicy, auth, TLS, port hoặc collector.

## 6. Tạo Grafana workspace và gắn data source

Một quy trình phù hợp với Alibaba Cloud:

1. Trong **Managed Service for Grafana**, tạo/chọn workspace ở region, edition và quyền phù hợp. Với các hướng dẫn hiện hành, một số tính năng chỉnh dashboard/customization không có ở **Shared Edition**, cần Pro/Advanced hoặc edition hỗ trợ.
2. Ở workspace, mở **Cloud Service Integration**, chọn **Prometheus Monitoring** hoặc **ARMS Application Monitoring** tương ứng, đồng bộ data source và dashboard khi tính năng hiện diện. Dịch vụ cũng có thể hỗ trợ CloudMonitor/SLS làm data source tùy edition.
3. Trong Grafana → **Connections/Data sources**, kiểm tra đúng Prometheus instance, region, authentication, quyền query và status `Save & test`/cơ chế kiểm tra tương ứng.
4. Trong Grafana → **Explore**, chạy một query đơn giản như `up` để xác nhận dữ liệu và thời gian scrape.
5. Tạo folder `Production / Orders` và dashboard mới; đặt refresh/range phù hợp để tránh query quá dày hoặc quá dài.

Nếu dùng Grafana tự quản lý, kết nối qua Prometheus query endpoint do Alibaba Cloud cung cấp, giữ endpoint/token trong secret store hoặc cấu hình data source được quản lý bởi tổ chức; **không** thêm user/password vào dashboard JSON hay URL public.

ARMS Application Monitoring có thể được đồng bộ làm data source và cung cấp metric dạng `arms_http_requests_count`, trong khi Micrometer trên Spring Boot thường có `http_server_requests_seconds_count`. Chọn metric dựa trên **nguồn thực sự được ingest**; không trộn số liệu ARMS và Micrometer vào cùng phép cộng request rate nếu chúng đang đo cùng request. Theo tài liệu ARMS cập nhật 2026, ứng dụng chỉ ingest qua **Managed Service for OpenTelemetry** có thể chỉ có *business metrics*, không có sẵn JVM/system metrics; nếu thiếu những metric đó, thu riêng qua Micrometer hoặc agent phù hợp.

## 7. PromQL cơ bản cho dashboard dịch vụ

Các ví dụ giả định **Micrometer classic Prometheus histogram** từ Spring Boot, có nhãn:

```text
application="orders-api"
environment="production"
uri="/api/orders/{id}"      # template route, không chứa ID thật
status="200" hoặc "500"
```

Trước khi sử dụng, kiểm tra tên metric và nhãn thật trong **Explore** hoặc raw `/actuator/prometheus`. Nếu hệ thống dùng ARMS metrics hoặc OpenTelemetry conventions, thay biểu thức cho đúng loại metric/counter/histogram.

### 7.1. Request rate (req/s)

```promql
sum(
  rate(http_server_requests_seconds_count{
    application="orders-api",environment="production"
  }[5m])
)
```

`rate(counter[5m])` ước tính tăng/giây từ counter và xử lý counter reset tốt hơn phép trừ hai mẫu. Không dùng giá trị counter cộng dồn để hiển thị request/giây. Với traffic rất thưa có thể đổi cửa sổ sang 15m; với traffic nhiều và muốn phản ứng nhanh có thể thử 1–5m tùy scrape interval.

Để xem top route:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    application="orders-api",environment="production"
  }[5m])
)
```

Đừng dùng full URL có `orderId`, email, query string hoặc session ID làm `uri` label. Route phải là template như `/api/orders/{id}`; nếu exporter không chuẩn hóa, hãy lọc/giới hạn labels trong ứng dụng.

### 7.2. Error rate

```promql
100 *
sum(
  rate(http_server_requests_seconds_count{
    application="orders-api",
    environment="production",
    status=~"5.."
  }[5m])
)
/
clamp_min(
  sum(
    rate(http_server_requests_seconds_count{
      application="orders-api",
      environment="production"
    }[5m])
  ), 1e-9
)
```

Biểu thức ước tính **tỷ lệ response HTTP 5xx (%)**; không phải toàn bộ lỗi nghiệp vụ. Một số HTTP 4xx có thể là lỗi mong đợi do client, một số ứng dụng lại trả `200` cho lỗi nghiệp vụ. Phải định nghĩa `success`/`error` theo SLI của dịch vụ. `clamp_min` giúp tránh chia 0; khi **không có request**, dashboard có thể hiển thị 0 hoặc No data tùy sự hiện diện của series, và không được diễn giải thành “dịch vụ 100% khỏe”.

Đối với route cụ thể:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    application="orders-api",
    environment="production",
    status=~"5.."
  }[5m])
)
```

Giữ panel này cạnh request rate để tránh diễn giải sai khi một route chỉ có 1 request lỗi trong cả cửa sổ nhỏ.

### 7.3. p95/p99 latency

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api",
      environment="production"
    }[5m])
  )
)
```

Đổi `0.95` thành `0.99` để tính p99. Với Prometheus classic histogram, label `le` là **bắt buộc** để tính quantile từ bucket; không quên `sum by (le,uri)` khi tổng hợp qua Pod/instance.

**Không lấy `avg` của các p95/p99 riêng từng Pod** để tạo p95/p99 toàn service. Không cộng p95 của nhiều child span thành p95 endpoint. Histogram quantile là **ước lượng** dựa trên bucket, cần đủ mẫu và bucket quanh SLO; nếu dùng native histogram hoặc metric OpenTelemetry khác, cú pháp/metric name sẽ thay đổi.

### 7.4. Tỷ lệ request thỏa một ngưỡng SLO

Giả sử SLO: request HTTP thành công cần hoàn tất trong **300 ms**. Với bucket `le="0.3"`:

```promql
100 *
sum(rate(http_server_requests_seconds_bucket{
  application="orders-api",
  environment="production",
  le="0.3"
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    application="orders-api",
    environment="production"
  }[5m])), 1e-9
)
```

Đây là phần trăm **toàn bộ HTTP request** có duration ≤300 ms, bao gồm cả response lỗi nếu có. Để đo SLI “thành công trong 300 ms”, cần kết hợp status/outcome trên các bucket hoặc sử dụng metric chuyên biệt đã định nghĩa; dashboard phải mô tả mẫu số/nhóm request rõ ràng.

### 7.5. JVM heap, GC và thread

Tìm metric hiện có trước khi dùng; các tên dưới là **ví dụ phổ biến** với Micrometer Prometheus:

```promql
# Heap used theo instance (byte):
sum by (instance) (
  jvm_memory_used_bytes{
    application="orders-api",area="heap"
  }
)

# GC pause tổng số giây mỗi giây, theo instance:
sum by (instance) (
  rate(jvm_gc_pause_seconds_sum{
    application="orders-api"
  }[5m])
)

# Số Java threads đang sống:
sum by (instance) (
  jvm_threads_live_threads{
    application="orders-api"
  }
)
```

**Heap used** không phản ánh total container RSS; native buffers, metaspace, thread stacks, JVM overhead và page cache vẫn tiêu thụ RAM của cgroup. GC pause metric ở đây là **tổng thời gian pause/giây** theo mẫu, không phải p95 GC pause. Khi điều tra spike, xem GC log hoặc JFR cùng thời gian.

### 7.6. HikariCP: active, pending và max

```promql
hikaricp_connections_active{application="orders-api"}
hikaricp_connections_pending{application="orders-api"}
hikaricp_connections_max{application="orders-api"}
```

Khi `active≈max` và `pending>0` kéo dài, nghi ngờ bão hòa pool. Nhưng phải xác nhận nguyên nhân bằng query duration, số thread đang giữ connection, slow SQL ở RDS/PolarDB và cấu hình số Pod × `maximumPoolSize`. Một lệnh SQL chậm có thể giữ connection và tạo queue; chỉ tăng pool size có thể làm database quá tải hơn.

### 7.7. ACK: CPU usage và throttling

Nếu pipeline cAdvisor/Prometheus có các metrics tương ứng:

```promql
# CPU cores mà container đang sử dụng theo Pod:
sum by (pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="orders",container="orders-api",
    container!="",image!=""
  }[5m])
)

# Tỷ lệ CFS periods bị throttled, theo Pod:
100 *
sum by (pod) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="orders",container="orders-api"
  }[5m])
)
/
clamp_min(
  sum by (pod) (
    rate(container_cpu_cfs_periods_total{
      namespace="orders",container="orders-api"
    }[5m])
  ), 1e-9
)
```

Tỷ lệ throttled periods cao **không tự chứng minh latency tăng do quota**, nhưng nếu đồng thời p99 cao, CPU usage sát limit và JFR/CPU profile cho thấy CPU-bound tasks thì đáng điều tra. Một số collector hoặc phiên bản cgroup không xuất các metric CFS; có thể đọc `cpu.stat` bên trong container hoặc dùng metric tương đương đã xác minh.

### 7.8. Cảnh báo mất target thay vì lỗi ứng dụng

```promql
up{job=~".*orders-api.*"} == 0
```

Lệnh chỉ bắt những **series `up` còn tồn tại** với giá trị 0. Nếu target biến mất khỏi service discovery, series có thể **không còn hiện diện**, và rule này không báo. Đối với các target bắt buộc, cần alert về **độ đầy đủ của target** (ví dụ count số target so với desired replicas), `absent()` khi matcher là cố định hoặc Kubernetes availability metrics. Không biến `up=0` thành giả thuyết “toàn bộ dịch vụ chết” trước khi kiểm tra target discovery.

## 8. Tạo dashboard trong Grafana

### 8.1. Variables và bố cục

Tạo các biến dashboard phù hợp nhãn metric:

| Biến | Giá trị mẫu | Lợi ích |
| --- | --- | --- |
| `environment` | `development`, `staging`, `production` | Tách môi trường, tránh nhầm cảnh báo production với test. |
| `cluster` | cluster ID có nhãn đã chuẩn hóa | So các ACK clusters. |
| `namespace` | `orders`, `billing` | Thu hẹp workload. |
| `application` | `orders-api`, `payment-api` | Chuyển service. |
| `uri` | `/api/orders/{id}` | Chọn route template. |
| `instance` hoặc `pod` | Pod/target cụ thể | Đi sâu từ tổng quan vào replica lỗi. |

Ví dụ Grafana query template:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_count{
    application="$application",
    environment="$environment"
  }[5m])
)
```

Các biến phải được định nghĩa trước trong dashboard. Với multi-select/`All`, có thể cần matcher regex như `application=~"$application"` và cấu hình interpolation tương ứng trong Grafana; không mặc định thay `=` bằng `=~` trên mọi query. Kiểm tra query thực được gửi trong **Query Inspector** nếu không thấy dữ liệu.

### 8.2. Chọn panel đúng loại dữ liệu

- **Stat/Gauge:** một giá trị hiện tại như error rate, số Pod ready hoặc SLO trạng thái. Hiển thị threshold và đơn vị.
- **Time series:** xu hướng latency, QPS, pool, CPU; thiết lập trục thời gian, đơn vị rõ `ms/s`, `req/s`, `bytes`, `%`.
- **Heatmap:** phân phối histogram khi cần xem tail latency và sự dịch chuyển của bucket.
- **Table:** top routes theo p95, tình trạng Pod, danh sách alert; tránh bảng raw metric hàng chục nghìn chuỗi.
- **Annotations:** mốc deploy/config change/incidents, giúp so sánh thời điểm bắt đầu bất thường.
- **Data links:** từ panel sang ARMS Trace Explorer, SLS log query, RDS slow SQL hoặc dashboard khác; dùng liên kết được phân quyền, không nhúng token vào URL.

Đối với một service, nên đặt **RED/SLO ở trên**, sau đó **saturation** và **dependencies**. Một dashboard nhiều màu/đồng hồ nhưng không chỉ ra điều cần hành động sẽ khiến đội vận hành mất thời gian.

### 8.3. Đơn vị, thời gian và refresh

Nếu metric duration là `seconds`, đặt unit `seconds` trong Grafana; Grafana có thể tự biểu diễn `ms` khi giá trị thấp, nhưng không nhân thêm `1000` trong query **và** chỉnh unit lần nữa một cách thiếu nhất quán. Tỷ lệ lỗi nhân `100` thì panel unit là `percent (0–100)`; nếu giữ ratio 0–1, chọn unit phần trăm cho thang 0–1. Ghi rõ timezone/UTC khi đối chiếu SLS/ARMS/ALB.

Chọn query range và resolution hợp với cửa sổ `rate`/scrape interval. Refresh 5 giây cho mọi dashboard nhiều panel có thể gây tải query không cần thiết khi scrape interval là 30 giây; với bài lab có thể chọn refresh 30–60 giây, production tùy điều hành và năng lực datasource. Khi xem sự cố p99, kéo dài range đủ để thấy baseline và thời điểm tăng tải.

### 8.4. Chia quyền và dashboard-as-code

Tách folder theo team/môi trường, dùng workspace access control, RAM/RBAC phù hợp để phân quyền Viewer/Editor/Admin. Với dashboard quan trọng, xuất JSON để review trong Git/IaC hoặc dùng provisioning được hỗ trợ; backup định kỳ và kiểm tra query sau khi thay data source. Không commit credentials/data source token, URLs có thông tin xác thực hoặc snapshot chứa dữ liệu khách hàng.

Nếu dùng Managed Service for Grafana, lưu ý dashboard tự động đồng bộ của Alibaba Cloud có thể thay đổi qua nâng cấp; nên tạo dashboard tùy biến trong folder riêng và quản lý phiên bản thay đổi.

## 9. Thiết kế alert hữu ích

**Dashboard** giúp người vận hành điều tra; **alert** chủ động đánh thức người chịu trách nhiệm khi có nguy cơ vi phạm SLO hoặc mất khả năng phục vụ. Hai thứ liên quan nhưng khác nhau: một spike metric không nhất thiết là sự cố cần gọi người trực.

### 9.1. Ngưỡng minh họa và điều kiện đánh giá

| Tín hiệu | Rule minh họa cho `orders-api` | Vì sao cần điều kiện |
| --- | --- | --- |
| Error rate | 5xx trên 2% trong 10 phút, với đủ lưu lượng | Tránh gọi người trực vì 1 lỗi trong giờ gần như không có traffic. |
| p95 latency | p95 trên 800ms trong 10 phút với lượng mẫu đủ | Theo dõi mục tiêu khách hàng, không bắt một burst ngắn không ảnh hưởng. |
| Availability | số ready Pod dưới mức tối thiểu theo deployment | Phát hiện mất capacity dù request chưa tới. |
| Hikari saturation | pending lớn kéo dài + active gần max | Đưa ra nguyên nhân có thể kiểm chứng, tránh chỉ alert khi CPU cao. |
| Container OOM/restart | số lần restart/OOMKilled tăng | Phát hiện gián đoạn và rủi ro vòng lặp restart. |
| Missing metrics | target/scrape thiếu so với desired endpoints | Tránh im lặng khi monitoring chính bị mất dữ liệu. |
| SLO burn rate | tốc độ tiêu thụ error budget cao trên cửa sổ ngắn và dài | Tập trung cảnh báo theo mức ảnh hưởng tới mục tiêu thay vì threshold cảm tính. |

Ví dụ truy vấn alert error rate (dùng khi metric có label `status` theo Micrometer):

```promql
(
  sum(rate(http_server_requests_seconds_count{
    application="orders-api",status=~"5.."
  }[10m]))
  /
  clamp_min(
    sum(rate(http_server_requests_seconds_count{
      application="orders-api"
    }[10m])), 1e-9
  )
) > 0.02
and
sum(rate(http_server_requests_seconds_count{
  application="orders-api"
}[10m])) > 5
```

Ngưỡng `5 request/giây` là **mẫu để minh họa điều kiện volume**, phải chọn theo traffic thật và nhu cầu cảnh báo. Nếu nhiều môi trường dùng một Prometheus instance, thêm selector environment/namespace/service để tránh lấy nhầm traffic. Trên Alibaba Cloud, rule có thể được tạo ở **Managed Service for Prometheus → Prometheus Alert Rules**, với duration/level/notification policy tương ứng. Kiểm tra cú pháp trong query editor trước khi đưa vào rule.

### 9.2. SLO và burn rate

Ví dụ SLO availability **99,9%** trong cửa sổ 30 ngày có error budget theo tỷ lệ request là **0,1%**. Nếu trong 1 giờ hệ thống có error ratio **1%** và traffic tương đối ổn định, tốc độ tiêu hao error budget so với mức bình quân cho phép là khoảng **10×**. Đây là **burn rate**, không phải `p99`.

Không cần chờ toàn bộ 30 ngày để phát hiện sự cố nghiêm trọng: có thể tạo **multi-window alerts** (ví dụ cửa sổ nhanh 5m/1h và cửa sổ chậm 1h/6h) với ngưỡng burn-rate được thiết kế theo SLO thực. Tính đúng mẫu số request, loại trừ lỗi không tính vào SLI theo hợp đồng và dùng cửa sổ đủ mẫu. Một alert nhanh giảm time-to-detect, alert chậm giảm nhiễu.

### 9.3. Route thông báo, silence và runbook

Trong **Prometheus Alert Rules** và **ARMS/Managed Service for Prometheus alert management**, một cấu hình vận hành thường gồm:

1. **Detection rule**: PromQL hoặc rule preset, threshold, duration, severity `P1–P4`, labels và annotations (service, environment, team, runbook link).
2. **Notification policy**: match labels, gom sự kiện trùng, lịch on-call, người liên hệ và kênh gửi (email/SMS/phone/DingTalk/webhook, tùy cấu hình).
3. **Silence policy**: tạm ẩn alert đúng phạm vi bảo trì; silence có thể được ưu tiên trước notification policy. Cần có người chịu trách nhiệm và ngày hết hạn.
4. **Escalation/repeat**: nhắc và nâng cấp khi chưa xử lý, có khả năng ghi nhận kết quả và recovery.

Mỗi alert quan trọng nên gắn **runbook URL**, dashboard link theo đúng service/region/time range, owner và hành động đầu tiên. Kiểm tra kênh nhận thật trong môi trường test, tránh gửi liên tục một sự cố đến nhiều policy không chủ ý. Dùng alert `No data` riêng để phát hiện mất giám sát; không tự mặc định No data là OK.

## 10. Mất dữ liệu và các lỗi dashboard thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra thực tế |
| --- | --- | --- |
| Panel **No data** nhưng app đang chạy | Prometheus target chưa được phát hiện, endpoint sai, metric chưa từng phát ra | Service Discovery/Targets, `up`, `/actuator/prometheus`, label matcher. |
| `up=0` | NetworkPolicy, sai port/path, TLS/auth, exporter bị timeout, Pod chưa ready | Target error message, Service/Endpoints, logs collector và kết nối từ collector. |
| Target biến mất hoàn toàn | Selector sai, ServiceMonitor không sync, namespace không khớp hoặc Pod đổi labels | Kiểm tra CRD/config, target count, namespace/service selector, annotation discovery. |
| Request rate cao gấp đôi sau thay đổi monitoring | Hai scrape jobs thu cùng một endpoint, hoặc trộn ARMS + Micrometer trong tổng | So labels `job`/`instance`, ServiceMonitor vs PodMonitor, cấu hình sync. |
| p95 rất cao dù sample thấp | Bucket histogram thưa, cửa sổ quá ngắn, ít request, thiếu mẫu | Xem `_count`, bucket edges, window và raw traces. |
| p99 toàn service thấp hơn một vài Pod đang lỗi | Query tổng hợp sai hoặc data missing | Kiểm tra `sum by (le)`, filter Pod, metric histogram và số lượng mẫu. |
| Query timeout / Grafana chậm | Query dải thời gian quá dài, nhiều series, regex quá rộng, high cardinality | Query Inspector, giảm labels, recording rules, interval và dashboard refresh. |
| Grafana hiện dữ liệu ứng dụng nhưng không có JVM metrics | ARMS ingestion source chỉ cung cấp business metrics hoặc chưa có Micrometer/agent JVM | Xác nhận nguồn data source, JVM exporter và loại agent. |
| Grafana metric có mà ARMS trace không có | Metrics và traces là pipeline khác, sampling/filter chưa bật | Kiểm tra tracing instrumentation, sampling và service.name; không kết luận request chưa xảy ra. |
| Alert không gửi thông báo | Rule chưa vào trạng thái firing, không match notification policy, silence đang áp dụng hoặc channel lỗi | Alert rule state, policy, event history, silence/recipient và test alert. |
| Tăng chi phí bất thường | Cardinality cao, scrape trùng, histogram quá nhiều bucket, retention/range queries lớn | Series count/top labels, scrape config, billing/edition và sample ingest. |

### Quy trình kiểm tra thiếu dữ liệu

```mermaid
flowchart TD
    A["Grafana: No data"] --> B{"PromQL tại data source<br/>có trả metric?"}
    B -->|Có| C["Kiểm tra panel time range,<br/>label variables, unit và transform"]
    B -->|Không| D{"Target xuất hiện trong<br/>Service Discovery?"}
    D -->|Không| E["ServiceMonitor/PodMonitor, selector,<br/>namespace, sync, duplicate discovery"]
    D -->|Có| F{"Target UP?"}
    F -->|Không| G["NetworkPolicy, path/port,<br/>auth, TLS, readiness"]
    F -->|Có| H["App có phát metric chưa?<br/>Sai tên/label? Rate window đủ mẫu?"]
```

Đi từ điểm dữ liệu mất đến nguồn thu thập, không đổi đồng thời Grafana, exporter và backend. Khi cần hỗ trợ, thu ảnh/chỉ số cấu hình **đã che bí mật**, không sao chép bearer tokens, credentials hoặc customer identifiers vào ticket công khai.

## 11. Cost và high cardinality

Mỗi tổ hợp nhãn là một **time series** riêng. Giả sử metric `http_server_requests_seconds_bucket` có:

```text
10 route templates × 5 status × 4 methods × 8 instances × 15 buckets
    = 24.000 bucket series
```

Đây mới chỉ tính các bucket; `_sum`, `_count` và những metrics khác còn tạo thêm series. Nếu thêm `userId` với 100.000 giá trị, số tổ hợp có thể tăng rất lớn, gây tốn bộ nhớ, thời gian query và phí ingest/retention. Vì vậy:

- Dùng **route template** thay raw path; không dùng `traceId`, `requestId`, `orderId`, email, session token, timestamp chính xác làm metric labels.
- Giới hạn tập labels theo nhu cầu dashboard/alert; thay labels động bằng logs/traces đã phân quyền.
- Chọn số histogram buckets quanh SLO hợp lý; đừng bật percentile/histogram cho mọi timer vô điều kiện.
- Dùng recording rules cho query phức tạp được truy vấn liên tục, nhưng kiểm tra dữ liệu gốc/retention để tránh nhân bản ngoài ý muốn.
- Xác định scrape interval theo giá trị quan sát; 15s–60s có thể phù hợp từng loại service, nhưng phải kiểm tra yêu cầu SLO và khả năng thu thập.
- Rà soát duplicate scrape và metrics không còn dùng; theo dõi series count, sample rate, data retention và hóa đơn dịch vụ.

### 11.1. Bảo mật dữ liệu quan sát

Metrics cũng có thể lộ topology, hostnames, bucket names, account IDs hay số liệu kinh doanh. Đặt Grafana workspace theo RBAC/RAM, tách data source production/staging, cấu hình audit, MFA/SSO khi có. Bảo vệ API keys của Prometheus datasource trong secret manager. Nếu export dashboard JSON, không xuất credentials.

Tránh đưa giá trị SQL, email, access token, IP người dùng hoặc nội dung request vào labels/annotations. Khi liên kết tới SLS/ARMS, phân quyền theo nguyên tắc ít đặc quyền và không đặt token trong URL có thể chia sẻ.

## 12. Điều tra sự cố bằng dashboard: một ví dụ

**Sự cố giả định:** từ 09:40 đến 10:05 UTC, người dùng tạo đơn chậm; `orders-api` p99 tăng từ 400 ms lên 2,3 s, 5xx tăng từ 0,2% lên 1,4%; QPS tăng nhẹ. Dựa trên dashboard, đội vận hành ghi nhận:

| Chỉ số | Quan sát | Ý nghĩa |
| --- | --- | --- |
| HTTP p99 và error rate | Cùng tăng ở endpoint tạo đơn | Có ảnh hưởng người dùng, cần ưu tiên route này. |
| CPU của Pod | 35–55%, không gần CPU quota | CPU-bound ít có khả năng là nguyên nhân chính, nhưng chưa loại trừ thread/lock. |
| JVM GC pause | Không có đột biến đáng kể | GC không có bằng chứng là nguồn nghẽn chính. |
| Hikari active/pending | Active chạm max=10, pending tăng | Nhiều request đang chờ connection. |
| RDS slow SQL/locks | Một transaction tăng từ 40 ms lên ~1 s | DB lock/query có thể giữ connection lâu. |
| ARMS traces | Child JDBC span chiếm critical path | Phù hợp với giả thuyết DB/pool wait. |
| Pod restarts | Không có | Không cần ưu tiên OOM/restart. |

**Cách xử lý:** đối chiếu Hikari acquisition duration với query execution/lock wait của RDS, kiểm tra transaction đang giữ connection lâu và truy vấn gây lock. Tối ưu transaction/SQL/lock scope, đo lại trong cùng tải; chỉ cân nhắc tăng pool nếu database còn đủ capacity, vì nhiều Pod × pool size có thể làm tăng connection load.

**Không kết luận từ một đường biểu đồ:** Hikari pending cao có thể là hậu quả của SQL chậm, DB/network timeout hoặc connection leak. Traces và SQL diagnostics giúp xác định thứ tự nguyên nhân–hệ quả.

## 13. Bài thực hành

Thực hiện ở môi trường thử nghiệm, dùng `orders-api` hoặc service Java tương đương trên ACK, quyền truy cập Managed Service for Prometheus/Grafana và metric được phép. Không tạo tải gây lỗi trên production.

### Bài A — Kết nối và kiểm tra dữ liệu

1. Thêm `spring-boot-starter-actuator` và `micrometer-registry-prometheus`; bật `/actuator/prometheus` trong mạng nội bộ.
2. Tạo Service và chọn **một** cách discovery/scrape, kiểm tra `ServiceMonitor` nếu cluster hỗ trợ; xem target ở `UP`.
3. Trong Grafana Explore, truy vấn `up`, `jvm_memory_used_bytes`, `http_server_requests_seconds_count`; nếu không có HTTP metric, tạo vài request test.
4. Ghi lại scrape interval, nhãn thực tế và nguồn data source; phân biệt target health với application health.

### Bài B — Dashboard RED và SLO

1. Tạo dashboard `Orders API — Production Overview` với biến `environment`, `application`, `uri`.
2. Tạo panel request/giây, 5xx%, p95 và p99 từ classic histogram; đặt đơn vị rõ ràng.
3. Gửi các mức tải thấp, vừa, cao trên test, quan sát sample count và phân phối histogram.
4. Thử một route có latency cố ý ~600 ms; xác nhận p95 thay đổi với thời gian và route đúng.
5. Giải thích vì sao `avg(p95_by_pod)` là sai và vì sao p99 ở tải quá thấp dễ biến động.

### Bài C — Dashboard USE và JVM

1. Tạo panel Pod CPU usage, CPU throttling (nếu metrics hiện diện), container memory và restart count.
2. Tạo panel JVM heap/GC/threads, Hikari active/pending/max và một metric nghiệp vụ tự định nghĩa.
3. Tạo tải truy vấn DB giả hoặc stub gây chờ (không dùng RDS production); so p99 HTTP với pending Hikari và DB response duration.
4. Ghi nhận những tình huống CPU thấp mà request vẫn chậm; vẽ sơ đồ đường xử lý và hàng đợi.

### Bài D — Cảnh báo và điều tra

1. Tạo rule thử nghiệm error rate hoặc p95 vượt ngưỡng trong vài phút; gắn severity, service, owner và runbook link.
2. Tạo notification policy tới nhóm nhận thử nghiệm được phép, kiểm tra sự kiện firing/recovered và silence có thời hạn.
3. Thử tắt endpoint metrics ở môi trường test; ghi nhận `up=0` hoặc target biến mất và cách phân biệt.
4. Thêm annotation deploy hoặc ghi mốc thay đổi, điều tra một trace chậm ở ARMS/SLS và tổng hợp chứng cứ trên dashboard.
5. Xuất JSON dashboard không chứa credentials; ghi lại số series/chi phí ước tính và rule scrape đang dùng.

### Tiêu chí nghiệm thu

- [ ] Có nguồn dữ liệu được xác nhận, target scrape hoạt động, không nhân đôi job/endpoint.
- [ ] Dashboard thể hiện request rate, error rate, p95/p99 đúng metric và nhãn; chú thích rõ đơn vị/cửa sổ thời gian.
- [ ] Có panel JVM, ACK Pod, HikariCP và ít nhất một dependency khi hệ thống có dữ liệu tương ứng.
- [ ] Sử dụng route template và labels ít cardinality; không chứa thông tin nhạy cảm.
- [ ] Đọc được một bất thường bằng ít nhất hai nguồn quan sát độc lập (ví dụ Prometheus + ARMS/SQL logs).
- [ ] Có alert được thử trên môi trường test, đúng notification policy và link runbook.
- [ ] Đã kiểm tra security, quyền data source, chi phí sample ingest/retention và khả năng backup dashboard.

## 14. Câu hỏi tự kiểm tra

1. Grafana khác Prometheus ở vai trò nào? Nếu chỉ tạo dashboard nhưng không có scrape job thì xảy ra điều gì?
2. RED và USE phù hợp với những lớp nào? Vì sao CPU 45% chưa đủ kết luận API không nghẽn?
3. Trong classic histogram, vì sao `histogram_quantile(0.95, sum by (le) (...))` cần nhãn `le`?
4. Tại sao lấy trung bình p95 của từng Pod không phải p95 toàn service?
5. `rate(counter[5m])` khác tổng giá trị counter ở chỗ nào? Khi Pod restart thì `rate` xử lý được điều gì?
6. `up=1` có đồng nghĩa API đặt hàng đang đạt SLO không? Vì sao?
7. Nếu target hoàn toàn biến mất khỏi service discovery, `up == 0` có luôn báo không? Cần kiểm tra thêm gì?
8. Đã có `http_server_requests_seconds_count` từ Micrometer mà còn dùng `arms_http_requests_count`; điều gì xảy ra nếu cộng cả hai như hai nguồn request khác nhau?
9. Tại sao `orderId` không nên là metric label, dù hữu ích khi truy vấn một đơn cụ thể?
10. Khi Hikari pending và p99 cùng tăng, cần lấy nguồn dữ liệu nào để biết nghẽn ở pool hay SQL?
11. Nêu ba nguyên nhân `No data` xuất hiện dù Java service đang chạy tốt.
12. Một alert rule đã firing nhưng không gửi cảnh báo: cần kiểm tra những lớp nào?

## 15. Tài liệu tham khảo

Tài liệu chính thức để đối chiếu theo **region, edition, phiên bản Spring Boot/Micrometer, Grafana và collector**:

1. Alibaba Cloud, [What is Managed Service for Prometheus?](https://www.alibabacloud.com/help/en/prometheus/product-overview/what-is-managed-service-for-prometheus) — kiến trúc metric, collector, data storage và query.
2. Alibaba Cloud ACK, [Configure Managed Service for Prometheus](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/use-managed-service-for-prometheus-to-monitor-an-ack-cluster) — tích hợp ACK, edition, retention, dashboards và alerts.
3. Alibaba Cloud, [Cloud service integration in Managed Service for Grafana](https://www.alibabacloud.com/help/en/grafana/manage-cloud-services) — đồng bộ nguồn ARMS/Prometheus/CloudMonitor/SLS.
4. Alibaba Cloud, [Use Application Monitoring metrics to create a custom Grafana dashboard](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-application-monitoring-metrics-to-generate-custom-grafana-dashboards) — workspace, datasource và edition.
5. Alibaba Cloud, [Application Monitoring metrics](https://www.alibabacloud.com/help/en/arms/application-monitoring/developer-reference/application-monitoring-metrics) — tên metrics ARMS và phạm vi ingestion.
6. Alibaba Cloud, [Enable ServiceMonitor and PodMonitor synchronization](https://www.alibabacloud.com/help/en/arms/prometheus-monitoring/synchronize-the-servicemonitor-and-podmonitor-in-a-cluster) — discovery, annotation và tránh duplicate collection.
7. Alibaba Cloud, [Troubleshoot ServiceMonitor or PodMonitor](https://www.alibabacloud.com/help/en/arms/prometheus-monitoring/why-does-the-servicemonitor-or-podmonitor-not-take-effect) — kiểm tra Targets và discovery.
8. Alibaba Cloud, [View Grafana dashboards for Prometheus](https://www.alibabacloud.com/help/en/arms/prometheus-monitoring/view-grafana-dashboards-1) — xem dashboards theo instance.
9. Alibaba Cloud, [Create and manage Prometheus alert rules](https://www.alibabacloud.com/help/en/prometheus/user-guide/create-an-alert-rule-for-a-prometheus-instance) — PromQL rules, durations, notification behavior.
10. Alibaba Cloud, [Notification policies](https://www.alibabacloud.com/help/en/prometheus/user-guide/create-a-notification-policy) — routing, silence, escalation và recovery.
11. Spring Boot, [Actuator metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — Micrometer, Prometheus, JVM, HikariCP và histograms.
12. Prometheus, [Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — `histogram_quantile`, classic/native histograms và aggregation.
13. Prometheus, [PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `histogram_quantile`, `absent`.
14. Grafana, [Configure dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/) — template variables, selectors và multi-select.
15. Grafana, [Dashboard best practices](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/) — panel, layout, units và maintainability.
