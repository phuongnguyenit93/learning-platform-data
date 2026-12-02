# Phân tích latency và phân biệt nghẽn JVM với nghẽn hạ tầng

## 1. Bối cảnh và kết quả học tập

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học triển khai ứng dụng trên Alibaba Cloud, kết hợp VPC, ECS, ACK, cơ sở dữ liệu RDS/PolarDB, OSS, container, giám sát và kiểm soát chi phí. Ở chương **Triển khai và tối ưu ứng dụng Java**, một vấn đề vận hành thường gặp là: *API Spring Boot trả lời chậm, nhưng không rõ nguyên nhân nằm ở JVM, ứng dụng, hệ thống mạng hay dịch vụ cloud phía sau.*

Giả sử dịch vụ `orders-api` chạy trên **Container Service for Kubernetes (ACK)**, nhận HTTP request qua **Application Load Balancer (ALB)**, đọc dữ liệu từ **ApsaraDB RDS/PolarDB** và gọi một dịch vụ ngoài qua VPC/NAT Gateway. Sau đợt tăng lưu lượng, `p99 latency` tăng từ 400 ms lên 2,5 giây. Tăng `-Xmx`, tăng số Pod hoặc nâng cấu hình ECS có thể không giúp gì nếu thời gian thực bị tiêu tốn ở hàng đợi HikariCP, SQL lock, DNS, kết nối TCP hoặc phía client.

Mục tiêu bài học là giúp người học:

- Định nghĩa đúng latency đầu cuối, từng chặng, hàng đợi và các phân vị `p50/p95/p99`.
- Kết hợp **metrics, traces, logs và profiling** để khoanh vùng một request chậm thay vì suy đoán từ CPU hoặc heap.
- Nhận diện dấu hiệu của **GC pause, CPU saturation/throttling, lock contention, thread pool exhaustion** và allocation pressure trong Java.
- Phân biệt các triệu chứng đó với **ALB/Ingress, mạng VPC, DNS/TLS, RDS/PolarDB, OSS, Redis và các external API**.
- Dùng khả năng quan sát trên **Alibaba Cloud ARMS, Managed Service for Prometheus, CloudMonitor và SLS** cùng công cụ JVM/ACK.
- Thiết kế một runbook có bằng chứng, thí nghiệm đối chứng và tiêu chí nghiệm thu khi tối ưu latency.

Ví dụ tập trung vào **Java 17/21, Spring Boot 3.x, ACK và ALB**. Tên metric có thể thay đổi theo Micrometer/OpenTelemetry exporter, phiên bản Java agent và edition dịch vụ; luôn kiểm tra metric thực tế trên hệ thống trước khi áp dụng trực tiếp truy vấn mẫu.

## 2. Bản đồ đường đi của một request

Trước khi phân tích, xác định **request bắt đầu và kết thúc ở đâu**. Một request HTTP có thể đi qua nhiều thành phần, mỗi thành phần chỉ nhìn thấy một phần thời gian:

```mermaid
flowchart LR
    C["Người dùng / client"] -->|"DNS, TCP/TLS, upload"| A["ALB / WAF"]
    A --> I["Ingress / Service trên ACK"]
    I --> P["Pod Spring Boot"]
    P --> J["Thread pool, JVM, business code"]
    J --> H["HikariCP / DB client pool"]
    H --> DB["RDS / PolarDB"]
    J --> X["OSS / Redis / MQ / HTTP API"]
    DB --> J
    X --> J
    J --> P
    P --> I
    I --> A
    A -->|"download"| C
```

Có ít nhất bốn phép đo khác nhau:

| Phép đo | Điểm bắt đầu → kết thúc | Những thời gian có thể bao gồm |
| --- | --- | --- |
| **Client end-to-end latency** | Client chuẩn bị/gửi yêu cầu → nhận đủ phản hồi | DNS, thiết lập kết nối, TLS, upload, ALB, backend, tải xuống, xử lý ở client nếu công cụ đo gồm cả bước đó. |
| **ALB `request_time`** | ALB nhận yêu cầu → trả phản hồi theo định nghĩa trường log | Đọc request, định tuyến, backend, ghi response; không bao gồm tất cả chi phí DNS/TLS xảy ra trước khi ALB nhận HTTP request. |
| **ALB `upstream_response_time`** | Theo thời gian ALB tương tác với backend | Thường bao gồm phần chờ/nhận response từ backend; không phải chỉ riêng thời gian thực thi Java. |
| **Server HTTP duration** | Instrumentation của HTTP server trong ứng dụng nhận → hoàn tất response | Phần xử lý trong runtime/app, có thể gồm servlet/filter/serialization; không đo được DNS/TLS phía client và toàn bộ thời gian đợi trước khi tới app. |
| **Child span / dependency duration** | Java bắt đầu gọi DB/Redis/HTTP client → lời gọi trả kết quả | Có thể gồm chờ connection pool, mạng, retry, đọc response và xử lý của thư viện; không nhất thiết bằng thời gian thực thi trên server đích. |

**Không lấy thời gian ALB trừ thời gian trace rồi kết luận chính xác đó là "network latency".** Mốc thời gian, đường đi, streaming, buffering, retries, sampling và cách kết thúc span của từng công cụ có thể khác nhau. Phép trừ là **tín hiệu để tạo giả thuyết**, cần thêm đo ở ranh giới liên quan.

### 2.1. Thời gian nằm ở đâu trong một giao dịch?

Với request tuần tự đơn giản, tổng thời gian gần bằng các giai đoạn không chồng lấp: chờ vào app, xử lý Java, chờ DB, query và trả response. Nhưng nếu chương trình gọi hai dịch vụ **song song**, thời gian của hai child span có thể **chồng nhau**; tổng duration của các span có thể lớn hơn thời gian parent span. Khi đó cần tìm **critical path** (chuỗi bước quyết định thời điểm hoàn thành), không cộng duration của mọi span.

Ví dụ minh họa:

```text
Client toàn bộ:                     920 ms
  - giai đoạn trước ALB / upload:    50 ms
  - thời gian quan sát ở ALB:       820 ms
       - đường tới backend:         30 ms
       - HTTP server Spring Boot:  710 ms
            - đợi pool kết nối DB:  340 ms
            - thực thi SQL:        220 ms
            - Java/serialize:      150 ms
       - phần còn lại:              80 ms
  - nhận response sau ALB:          50 ms

Các con số chỉ mô tả một cách phân rã giả định;
trong thực tế phải định nghĩa ranh giới từng đồng hồ đo.
```

Nếu dữ liệu chứng minh **340 ms** nằm ở HikariCP acquisition, việc tối ưu câu SQL chưa chắc giải quyết trực tiếp thời gian chờ pool; cần tìm vì sao kết nối bị giữ lâu, số request đồng thời và giới hạn downstream.

## 3. Đọc percentile, tải và hàng đợi đúng cách

### 3.1. `p50`, `p95` và `p99`

Với tập request đo trong một khoảng thời gian:

- **p50 (median):** khoảng 50% request có latency không lớn hơn giá trị này.
- **p95:** khoảng 95% request có latency không lớn hơn giá trị này; 5% còn lại là phần đuôi chậm.
- **p99:** khoảng 99% request không lớn hơn giá trị này; nhạy với các sự cố hiếm nhưng tác động người dùng lớn.
- **Average (mean):** hữu ích theo dõi tổng thể nhưng dễ che khuất đuôi phân phối. Ví dụ 99 request mất 100 ms và 1 request mất 10 giây có trung bình khoảng 199 ms dù người dùng chậm nhất chịu 10 giây.

| Chỉ số minh họa | Trước giờ cao điểm | Trong giờ cao điểm |
| --- | ---: | ---: |
| Request/giây | 120 | 400 |
| p50 | 75 ms | 95 ms |
| p95 | 180 ms | 900 ms |
| p99 | 350 ms | 2.500 ms |
| Error rate | 0,2% | 1,6% |

Ở tình huống này, **p50 chỉ tăng nhẹ nhưng p99 tăng mạnh**: cần điều tra burst, hàng đợi, retry, pool saturation, CPU quota hay truy vấn dài bất thường. Cũng phải xem **tỷ lệ lỗi**: một hệ thống trả lỗi `503` rất nhanh có thể có latency đẹp giả tạo nếu chỉ nhìn response time.

Các phân vị không có tính cộng tuyến: `p95(A) + p95(B)` không nhất thiết bằng `p95(A+B)`. **Không tính “p95 toàn cluster” bằng trung bình p95 từng Pod**, vì mỗi Pod có traffic và phân phối khác nhau. Dùng histogram có bucket cộng gộp phù hợp hoặc hệ thống xử lý phân phối có trọng số/số mẫu.

### 3.2. Little's Law và nguyên nhân hàng đợi

Theo Little's Law ở trạng thái gần ổn định: `L = λ × W`, với `L` là số request đang trong hệ thống, `λ` là throughput thực tế (request/giây) và `W` là thời gian trung bình một request ở trong hệ thống (giây). Đây là quan hệ giữa **giá trị trung bình**, không phải công thức tính p99.

Ví dụ: dịch vụ xử lý 200 request/giây với latency trung bình 0,1 giây thì có khoảng 20 request đồng thời trong hệ thống. Nếu thời gian trung bình tăng lên 0,5 giây ở cùng throughput thì mức đồng thời tăng lên khoảng 100; pool/thread queue có thể bắt đầu bão hòa.

**Dấu hiệu khi gần công suất tối đa:** thêm request không làm throughput tăng tương ứng, nhưng queue depth và latency tăng nhanh. Từ đó cần phân biệt **CPU saturation của JVM** với **I/O wait hoặc downstream saturation**.

### 3.3. Đặt SLO và latency budget

Một ví dụ SLO: `99% GET /api/orders/{id} hoàn tất dưới 800 ms trong 30 ngày, với điều kiện kết quả thành công hợp lệ`. Ngân sách chặng chỉ là mục tiêu thiết kế, ví dụ:

| Chặng không chồng lấp (giả định) | Mục tiêu |
| --- | ---: |
| Client ↔ edge, đọc/ghi request | 120 ms |
| ALB/Ingress và xếp hàng vào app | 60 ms |
| Java business code và serialization | 150 ms |
| DB pool wait + SQL + DB network | 350 ms |
| Dự phòng biến động và retry | 120 ms |
| **Tổng ngân sách thiết kế** | **800 ms** |

Ngân sách này là công cụ ưu tiên, **không** phải phép khẳng định mọi request sẽ có thời gian bằng tổng các cột. Với luồng song song, cần tính theo critical path. SLO nên kết hợp latency, availability, error rate và tỷ lệ request thực sự hoàn thành.

## 4. Ghép bốn nguồn bằng chứng

Trên Alibaba Cloud, có thể kết hợp các dịch vụ sau (tùy gói/edition, agent và quyền truy cập đã cấu hình):

| Nguồn | Công cụ phù hợp | Điều biết được | Giới hạn |
| --- | --- | --- | --- |
| **Application traces** | ARMS Application Monitoring/Trace Explorer hoặc Managed Service for OpenTelemetry | Đường đi giữa service, span chậm, lỗi và dependency | Sampling, instrument chưa đầy đủ, một số khoảng chờ không có span riêng. |
| **Application/JVM metrics** | Spring Boot Actuator + Micrometer; ARMS JVM Monitoring | HTTP latency histogram, GC pause, heap, threads, CPU và executor | Metric có thể bị trễ/mất mẫu; tên/nhãn phụ thuộc registry. |
| **ACK/Node metrics** | Managed Service for Prometheus, CloudMonitor | CPU quota/throttle, memory, restart, Pod/Node, mạng | Không suy ra được nguyên nhân code chỉ từ CPU% cao. |
| **Edge/network logs** | ALB access logs vào SLS, Ingress access log, VPC/network telemetry | `request_time`, `upstream_response_time`, HTTP code, backend | Log HTTP không đại diện handshake trước HTTP; thời gian có thể không đồng bộ với span. |
| **Database diagnostics** | RDS/PolarDB slow SQL, Performance Insight/DAS, database metrics | SQL duration, locks, active sessions, DB CPU/I/O | Client span dài có thể do pool wait hoặc mạng ngay cả khi SQL server nhanh. |
| **JVM profiling** | JFR, thread dumps, `jcmd`, async-profiler nếu được tổ chức cho phép | CPU hot methods, allocation pressure, locks, GC và trạng thái thread | Profiling tiêu tốn tài nguyên; phải kiểm soát thời gian và dữ liệu nhạy cảm. |

**Bốn tín hiệu chính:** metrics cho biết *hệ thống biến đổi thế nào theo thời gian*; traces cho biết *request nào qua những chặng nào*; logs cung cấp *sự kiện/chi tiết theo ngữ cảnh*; profiling giúp biết *luồng hay phương thức nào đang dùng CPU hoặc chờ*. Một tín hiệu riêng lẻ hiếm khi đủ để kết luận nguyên nhân.

### 4.1. Tương quan một request xuyên các lớp

Chuẩn hóa trường từ ứng dụng và hạ tầng:

```json
{
  "timestamp": "2026-11-29T06:00:00Z",
  "service": "orders-api",
  "environment": "prod",
  "route": "/api/orders/{id}",
  "traceId": "bd807f8b730a4d5e9fbc23dfeaf37c10",
  "spanId": "c1a193e8d29140a7",
  "outcome": "success",
  "durationMs": 784,
  "pod": "orders-api-7fd9f-demo"
}
```

Giá trị chỉ là minh họa. Cần truyền trace context theo chuẩn `traceparent` qua các dịch vụ có hỗ trợ, thống nhất timezone (UTC) và kiểm soát sai lệch đồng hồ bằng NTP. Nhãn `route` là **mẫu định tuyến** (`/api/orders/{id}`), không dùng `/api/orders/12345` làm metric label vì gây cardinality rất cao. `traceId` được dùng trong logs/tracing; **không đưa vào nhãn Prometheus**.

**Tránh ghi nguyên request/response, Authorization header, cookie phiên, URL chứa token hoặc dữ liệu khách hàng** vào log/trace attributes. Agent APM có thể tự thu thập SQL, URL hoặc exception; kiểm tra chính sách lọc dữ liệu trước khi bật ở production.

Nếu sử dụng ARMS Java agent **và** OpenTelemetry Java agent cùng lúc, cần kiểm tra trùng instrumentation/span/metric; thông thường chọn một luồng theo hệ quan sát của tổ chức, hoặc cấu hình bridge có chủ đích.

## 5. Bật đo latency ở Spring Boot

### 5.1. Dùng Micrometer và Actuator

Với Spring Boot có dependency management:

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

Một cấu hình ví dụ:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    tags:
      application: orders-api
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: [100ms, 300ms, 800ms, 2s]
```

Với Spring MVC/WebFlux và cấu hình Micrometer mặc định, ứng dụng có thể xuất metric tên `http.server.requests` (được Prometheus biểu diễn thành chuỗi tương ứng như `http_server_requests_seconds_bucket`). Với OpenTelemetry semantic conventions mới, phép đo duration thường mang tên `http.server.request.duration`; **hai nguồn có tên metric/bucket khác nhau**, không áp cùng một PromQL cho mọi backend.

Không mở `/actuator/prometheus` công khai qua Internet; giới hạn qua Kubernetes Service/NetworkPolicy, IAM/proxy, mTLS hoặc biện pháp kiểm soát của nền tảng. Histogram giúp tính percentile cộng gộp, đổi lại tăng số chuỗi dữ liệu và chi phí lưu trữ; cấu hình bucket theo latency SLO thực tế, tránh nhãn có vô hạn giá trị.

### 5.2. PromQL mẫu cho HTTP p95

Nếu Prometheus lưu **Micrometer classic histogram** cho HTTP server:

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api",
      uri="/api/orders/{id}"
    }[5m])
  )
)
```

Kết quả duration có đơn vị **giây** trong metric mẫu. `histogram_quantile` ước tính phân vị từ bucket; độ chính xác phụ thuộc bucket boundary và mật độ mẫu. Chỉ thêm label `application` nếu exporter thực tế có label đó. Với native histograms, OTLP, delta temporality hoặc tên metric khác, phải dùng cách truy vấn tương ứng; trước tiên tìm tên/nhãn hiện có trong Prometheus.

Tính request rate và error rate riêng:

```promql
# Request/giây (ví dụ metric Micrometer):
sum(rate(http_server_requests_seconds_count{
  application="orders-api"
}[5m]))

# Tỷ lệ 5xx trên tổng request, nhóm theo cùng thời điểm.
sum(rate(http_server_requests_seconds_count{
  application="orders-api",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    application="orders-api"
  }[5m])), 1e-9
)
```

Khi tổng request rất ít, `p99` trong cửa sổ 1–5 phút có thể dao động mạnh do số mẫu nhỏ. Nên xem cả số mẫu/throughput, thời gian dài hơn và traces của request chậm.

### 5.3. Đo một thao tác nghiệp vụ bằng `Timer`

Ví dụ dưới đo tổng thời gian từ lúc gọi JDBC tới lúc đọc kết quả; metric gồm cả **thời gian mượn HikariCP connection**, thời gian driver truyền dữ liệu và SQL chạy trên RDS/PolarDB. Nó **không** chỉ đo database execution:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Optional;

@Service
public class OrderStatusService {
    private final JdbcTemplate jdbc;
    private final MeterRegistry registry;

    public OrderStatusService(JdbcTemplate jdbc, MeterRegistry registry) {
        this.jdbc = jdbc;
        this.registry = registry;
    }

    public Optional<String> getStatus(long orderId) {
        Timer.Sample sample = Timer.start(registry);
        try {
            List<String> rows = jdbc.query(
                    "SELECT status FROM orders WHERE id = ?",
                    (rs, rowNum) -> rs.getString("status"),
                    orderId
            );
            return rows.stream().findFirst();
        } finally {
            sample.stop(Timer.builder("orders.db.lookup")
                    .description("JDBC call duration including client-side waits")
                    .tag("operation", "get_status")
                    .publishPercentileHistogram()
                    .register(registry));
        }
    }
}
```

Giá trị `orderId` không trở thành metric tag; chỉ dùng nhãn `operation` có số lượng giá trị hữu hạn. Nếu muốn phân rã `pool wait` và `SQL server time`, dùng **HikariCP pool metrics/observations**, JDBC client instrumentation và slow SQL/Performance Insight phía database. Không tự kết luận “DB chậm” chỉ vì `orders.db.lookup` chậm.

Khi hệ thống đã dùng ARMS agent hoặc OpenTelemetry Java agent tự instrument JDBC/HTTP, tránh tạo thêm hàng loạt custom spans trùng lặp; chỉ bổ sung span nghiệp vụ nơi chưa có ranh giới rõ ràng.

## 6. Quy trình điều tra latency từ ngoài vào trong

Đi từ thứ người dùng thấy tới lớp có bằng chứng. Tránh thay đổi cấu hình trước khi biết chặng nào gây chậm:

```mermaid
flowchart TD
    A["p95/p99 tăng hoặc SLO vi phạm"] --> B["Xác nhận time window, route, version, zone, QPS và error rate"]
    B --> C{"Client chậm,<br/>ALB cũng chậm?"}
    C -->|ALB thấp| D["DNS/TLS/client/edge/upload/download<br/>hoặc đo khác ranh giới"]
    C -->|ALB cao| E{"ALB upstream<br/>response time cao?"}
    E -->|Không| F["ALB edge, request/response I/O,<br/>proxy/Ingress/network"]
    E -->|Có| G{"Java server/span<br/>cũng cao?"}
    G -->|Không rõ / thấp| H["Ingress, backend queue, streaming,<br/>thiếu instrumentation"]
    G -->|Có| I{"Child DB/API span<br/>chiếm critical path?"}
    I -->|Có| J["Pool wait, SQL/lock,<br/>network, external service"]
    I -->|Không| K["GC, CPU throttle, hot code,<br/>thread contention, serialization"]
    J --> L["So sánh metric phía dependency"]
    K --> M["JFR, GC logs, threads, CPU"]
    D --> N["Đo lại và xác nhận giả thuyết"]
    F --> N
    H --> N
    L --> N
    M --> N
```

### Bước 1 — Khoanh vùng đúng thời điểm và nhóm bị ảnh hưởng

Ghi lại **thời điểm UTC**, API route, version rollout, region/zone, Pod/node, user segment (nếu được phép), trạng thái HTTP, QPS, payload size, có/hết cache và thời điểm bắt đầu tăng latency. So sánh *trước – trong – sau sự cố*.

- Chậm **mọi route và mọi Pod**: xem ALB, hạ tầng chung, database, DNS, saturation hoặc lưu lượng.
- Chậm **một route**: xem logic code, SQL/external call riêng route đó, cấu trúc payload.
- Chậm **một Pod/node**: xem cgroup throttling, node network/disk, restarts, GC hoặc version/config khác biệt.
- Chậm **sau deploy**: so sánh image/JDK, thread-pool, DB pool, flags, endpoint, schema và thay đổi traffic; tương quan thời gian không chứng minh nguyên nhân.
- Chậm **theo burst**: xem queue depth, retry amplification, connection creation, cache cold start và saturation.

### Bước 2 — Phân tích ALB/Ingress

ALB access log có các trường thường gặp:

| Trường | Đơn vị | Cách đọc |
| --- | --- | --- |
| `request_time` | **giây** | Thời gian ALB phục vụ HTTP request từ nhận tới trả phản hồi theo định nghĩa log. |
| `upstream_response_time` | **giây** | Thời gian tương tác backend; lớn gợi ý cần xem ứng dụng/backend. |
| `read_request_time` | **mili giây** | Thời gian ALB đọc request; lớn có thể do client gửi chậm hoặc body lớn. |
| `write_response_time` | **mili giây** | Thời gian ghi response; lớn có thể do client tải chậm/response lớn. |
| `upstream_status`, `status` | HTTP status | So sánh mã lỗi backend và mã trả ra ngoài. |
| `upstream_addr` | IP:port | Khoanh vùng backend cụ thể. |

Các định nghĩa chi tiết phụ thuộc phiên bản/mẫu log; ví dụ ALB hiện có trường `request_time` và `upstream_response_time` cùng đơn vị giây, còn `read_request_time` và `write_response_time` là mili giây. **Không so sánh trực tiếp 0,4 giây với 400 mà quên đổi đơn vị.**

Nếu `request_time=1.8s` và `upstream_response_time=1.5s`, kiểm tra ứng dụng/backend trước. Nếu `request_time=1.8s` nhưng `upstream_response_time=0.1s`, kiểm tra phần tải request/response, client, edge, ALB hoặc mạng trước khi đổ lỗi JVM. Chênh lệch **không thể tự chia chính xác** thành các thành phần do quy tắc timekeeping, streaming, retry và keep-alive.

Một số lỗi TCP/TLS trước khi request HTTP được thiết lập **không tạo access log**; cần đối chiếu log phía client, chỉ số ALB, DNS/network và TLS handshake khi phát hiện request biến mất.

### Bước 3 — Xem slow traces với ARMS

Trong ARMS Application Monitoring, chọn đúng ứng dụng/region và khoảng thời gian rồi sử dụng **Trace Explorer** để lọc route, service, status, duration hoặc instance. Chọn vài trace chậm **và** vài trace bình thường cùng endpoint để so:

1. Parent span HTTP server có duration bao nhiêu? Có nằm trong thời gian ALB chậm không?
2. Child span nào nằm trên **critical path**? Có span DB client, HTTP client, cache, message publish, serialize, waiting không?
3. Có retry/truy vấn lặp lại nhiều lần trong một request không?
4. Có khoảng trống thời gian lớn giữa các span? Đây có thể là xử lý không được instrument, thread queue, GC pause hoặc async context bị đứt; **không tự gán nguyên nhân**.
5. Traces chậm tập trung vào Pod/version/zone nào, có liên hệ metric của Pod đó không?

Traces thường được **sampling**: sự cố p99 có thể không được ghi nhận nếu sampling thưa hoặc sampling policy bỏ request chậm. Cân nhắc tail sampling hoặc rule lấy mẫu có kiểm soát, nhưng tính đến chi phí lưu trữ và bảo mật payload; không dùng vài trace làm đại diện cho toàn bộ request khi mẫu thiên lệch.

### Bước 4 — So sánh JVM với tài nguyên ACK và downstream

Điểm quyết định:

- JVM có **GC pause, CPU hot method, lock contention, thread starvation** khớp mốc chậm không?
- ACK có **CPU throttling, memory pressure, Pod restart, node network/disk saturation** không?
- HikariCP có **pending connection** hoặc DB service có **slow SQL, locks, nhiều active sessions** không?
- External HTTP/OSS/Redis có **client call duration và server-side latency** đều tăng, hay chỉ client tăng vì DNS/connect/pool/retry?

Sau khi lập giả thuyết mới chọn JFR/SQL plan/packet diagnostics để xác minh.

## 7. Dấu hiệu nghẽn JVM và công cụ kiểm chứng

### 7.1. Garbage collection và allocation pressure

**Dấu hiệu gợi ý:** p99 tăng cùng lúc GC pause hoặc Full GC tăng; heap occupancy cao sau GC, allocation rate cao, nhiều lần promotion hoặc GC overhead. Một GC stop-the-world có thể tạo ra khoảng trống trong traces nếu thread tạm dừng.

**Kiểm tra:**

```bash
# Khi khởi động HotSpot/JDK 17 hoặc 21:
java -Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags \
     -jar /app/app.jar

# Nếu JDK tools có trong image và JVM cho phép attach:
jcmd <java-pid> GC.heap_info
jcmd <java-pid> VM.flags
```

Cần đảm bảo thư mục log tồn tại, có quyền ghi, rotation/retention và không làm đầy disk. Trong container, có thể xuất GC log ra stdout rồi thu thập qua agent thay vì ghi file. Khi phân tích, dùng **pause duration và timestamp** đối chiếu request chậm; chỉ nhìn “heap dùng 80%” không chứng minh GC là nguyên nhân.

Hướng xử lý sau khi có bằng chứng: giảm allocations, giảm object retention, xem cache/batch, profiling heap/JFR, tinh chỉnh heap/collector dựa trên headroom; tránh tăng `-Xmx` ngay khi container gần memory limit vì có thể dẫn đến `OOMKilled`.

### 7.2. CPU saturation và CPU throttling

**Dấu hiệu gợi ý:** process CPU cao, runnable threads đông, p99 tăng khi throughput bão hòa; với container ACK có `limits.cpu`, chỉ số CFS throttling tăng cùng giai đoạn. Một JVM có `availableProcessors()=2` không có nghĩa nó luôn được cấp đủ 2 core trong mọi thời điểm.

```bash
kubectl -n prod top pods -l app=orders-api --containers
kubectl -n prod describe pod <orders-api-pod>

# Cgroup v2, tùy image/runtime có thể ở đường dẫn khác:
kubectl -n prod exec <orders-api-pod> -c orders-api -- \
  cat /sys/fs/cgroup/cpu.stat
kubectl -n prod exec <orders-api-pod> -c orders-api -- \
  cat /sys/fs/cgroup/cpu.max
```

Ví dụ PromQL nếu exporter có các metric CFS:

```promql
100 *
sum(rate(container_cpu_cfs_throttled_periods_total{
  namespace="prod",container="orders-api"
}[5m]))
/
clamp_min(
  sum(rate(container_cpu_cfs_periods_total{
    namespace="prod",container="orders-api"
  }[5m])), 1e-9
)
```

Giá trị là **tỷ lệ chu kỳ bị throttle**, không phải % CPU time bị mất. Phải xem thêm CPU usage, `container_cpu_cfs_throttled_seconds_total` (nếu có), latency và throughput. Một số node/metric pipeline không xuất các chuỗi này hoặc dùng cơ chế quota khác; đối chiếu cgroup thực.

**Phân biệt:** CPU cao do code/JIT/GC là một giả thuyết về JVM; CPU throttling là một giới hạn ở tầng container/hạ tầng có thể khuếch đại thời gian xử lý JVM. Hai hiện tượng có thể cùng xảy ra. Chỉ nâng CPU limit sau khi xác nhận nguồn CPU consumption, headroom và tác động downstream.

### 7.3. Thread contention, executor queues và blocked I/O

**Dấu hiệu gợi ý:** request chậm nhưng CPU không cao; nhiều thread ở trạng thái `BLOCKED` hoặc chờ `java.util.concurrent`, HikariCP, HTTP client connection pool, socket I/O. Thread dump `WAITING` một mình là bình thường ở thread idle; phải xem stack trace, số thread bị ảnh hưởng, thời gian và tương quan với queue.

```bash
# Chụp nhiều lần ở thời điểm sự cố để xem thread có tiến triển không:
jcmd <java-pid> Thread.print -l
```

Nên chụp **vài mẫu cách nhau ngắn** theo chính sách vận hành, tránh chụp tràn lan; thread dumps có thể chứa URL, tên thread hoặc dữ liệu nhạy cảm. Kiểm tra:

- `BLOCKED` trên cùng monitor: lock contention hoặc synchronized section quá rộng.
- Thread bận lâu ở `SocketInputStream`/HTTP client: external I/O hoặc timeout quá dài.
- Thread đợi `HikariPool.getConnection`: pool saturation, connection leak hoặc transaction giữ connection lâu.
- Task queue/executor pending tăng: số worker/quota không theo kịp workload.
- **Tomcat worker max** hoặc reactive event loop bị block: request xếp hàng trước khi thực thi handler.

Không đặt mọi `WAITING/TIMED_WAITING` thành “deadlock”. Deadlock thật phải có chuỗi khóa/owner tương ứng; JFR và thread dumps giúp xác nhận.

### 7.4. JFR để tìm hot methods và thời gian chờ

Với image có JDK và attach được vào JVM:

```bash
# Thu JFR 60 giây trên môi trường được phép; đường dẫn trong container.
jcmd <java-pid> JFR.start name=latency \
  settings=profile duration=60s \
  filename=/tmp/orders-latency.jfr
```

Dùng JDK Mission Control/JFR analysis để xem **CPU samples, allocations, GC pauses, monitor contention, socket I/O** tùy event đã bật. `settings=profile` có overhead cao hơn `default`; đánh giá tác động và kiểm soát thời lượng, đặc biệt trên production tải cao. File JFR có thể chứa tên method, exception, đường dẫn, URL hoặc thông tin nội bộ, cần quyền đọc hạn chế và chính sách xóa sau phân tích.

JFR là công cụ quan sát nguyên nhân bên trong JVM; nếu JVM chỉ đang đợi response từ RDS/OSS, JFR có thể chỉ ra thread bị chờ nhưng **không tự kết luận** RDS/OSS là bên gây chậm. Cần đo phía dependency.

## 8. Dấu hiệu nghẽn hạ tầng và dịch vụ phụ thuộc

### 8.1. ALB, Ingress, Service và mạng VPC

| Dấu hiệu | Lớp cần điều tra | Bằng chứng bổ sung |
| --- | --- | --- |
| Client chậm, ALB `request_time` bình thường | Client/DNS/TLS/internet hoặc phép đo khác biên | Client timing: DNS lookup, connect, TLS, first byte, download; network HAR được che dữ liệu nhạy cảm. |
| ALB `request_time` cao, `upstream_response_time` thấp | Edge read/write, client upload/download, ALB/WAF hoặc cấu hình routing | `read_request_time`/`write_response_time`, payload size, mã lỗi ALB, network retransmission. |
| ALB upstream cao, app trace thấp hoặc không thấy span | Ingress/proxy buffering, connection queue, thiếu instrumentation, sampling | Ingress access logs, Pod target, request ID, time alignment, queue metrics. |
| Chậm tập trung vào một node/zone | Node network, ENI/CNI, CPU/disk/network contention | Node events/metrics, Pod placement, packet drops, retransmission và tài nguyên node. |
| Lâu bất thường ở lần request đầu | DNS/cache cold, TCP/TLS handshake, pool tạo kết nối mới | Client connection timing, DNS resolver/CoreDNS, connection reuse và TLS handshake. |
| Chậm tăng khi gọi public endpoint từ private network | NAT Gateway/egress path, route hoặc quota | Egress metrics, NAT connection/port utilization, retry/timed-out requests và endpoint vùng. |

**Tối ưu đường mạng:** ưu tiên private endpoints trong VPC cùng region cho RDS/PolarDB, OSS hay dịch vụ hỗ trợ khi kiến trúc cho phép; tránh suy rằng mọi sự cố đều do “cross-region” nếu chưa có RTT/tracing bằng chứng. Khi có sidecar/service mesh, đo thêm hàng đợi proxy và retry chính sách mesh.

### 8.2. RDS/PolarDB và connection pool

Một `db.client` span dài chưa đủ chứng minh SQL chạy lâu. Phân biệt:

| Trường hợp | Biểu hiện phía Java | Dữ liệu phía DB | Kết luận sơ bộ |
| --- | --- | --- | --- |
| **Pool wait cao** | Hikari `pending`/acquire duration tăng, `active` gần `max` | SQL execution time có thể bình thường | Chờ connection ở phía ứng dụng. |
| **Slow SQL/lock** | JDBC duration cao, thread chờ query | Slow logs, active sessions, lock wait, query plan, I/O/CPU tăng | Tập trung SQL, indexes, transaction và DB workload. |
| **Mạng/driver** | JDBC duration cao, timeout/reset/connect duration tăng | DB SQL time thấp, throughput bình thường | Kiểm tra TLS, DNS, VPC/route, driver và connection creation. |
| **Transaction giữ connection quá lâu** | Hikari active cao, pending tăng | Có thể thấy session idle-in-transaction hoặc lock kéo dài | Kiểm tra code giữ connection qua HTTP/remote I/O hoặc transaction scope lớn. |

Ví dụ **HikariCP** có các metric dạng `hikaricp.connections.active`, `hikaricp.connections.pending`, `hikaricp.connections.timeout` qua Micrometer, xuất sang Prometheus theo quy tắc đổi tên tương ứng. Khi pending tăng, kiểm tra thời gian giữ connection, số Pod × `maximumPoolSize`, giới hạn session của RDS/PolarDB trước khi tăng pool. Nhiều Pod với pool quá lớn có thể làm quá tải database.

Với RDS for MySQL, xem slow query logs/SQL analysis phù hợp mức thu thập; với PolarDB for MySQL, xem **Diagnostics and Optimization → Slow SQL/Performance Insight** nếu tính năng được bật và có quyền. *Slow log trống* không khẳng định DB không có vấn đề: threshold có thể bỏ qua query ngắn nhưng tần suất cao, lock contention không vượt threshold, hoặc client đang chờ pool/mạng.

### 8.3. Redis, OSS, Kafka/RabbitMQ và external HTTP

- **Tair/Redis:** đo client command latency, pool wait, server CPU/evictions, hot keys, network RTT; cache miss tăng có thể khiến request dồn xuống RDS và làm latency DB tăng gián tiếp.
- **OSS:** phân rã DNS/connect/TLS, time-to-first-byte, tốc độ tải object, retry và kích thước payload; dùng private endpoint thích hợp khi ở VPC và tuân thủ endpoint/region của bucket.
- **Kafka/RabbitMQ:** với API đồng bộ chờ publish confirm, đo thời gian broker xác nhận; với consumer xử lý bất đồng bộ, **end-to-end event latency** từ `occurredAt` tới xử lý hoàn tất phải đo riêng với HTTP latency. Theo dõi Kafka consumer lag hoặc RabbitMQ ready/unacked depth.
- **External HTTP:** theo dõi connection pool, timeouts, retry count và server response; một trace có 3 HTTP calls × 300 ms tuần tự có thể làm request chậm dù mỗi call riêng không vượt threshold.
- **DNS/TLS:** cache DNS sai, resolver chậm hoặc tạo kết nối mới liên tục làm p99 tăng mà CPU JVM vẫn thấp; kiểm tra số kết nối mới và reuse, không chỉ “ping server”.

Đối với tất cả dependency, phải hỏi: **thời gian client gọi có lớn hơn thời gian service thực thi không?** Nếu có, khoảng chênh là cơ sở để kiểm tra pool, network, serialization, retries và instrumentation, không tự động gán lỗi cho service kia.

## 9. Ma trận chẩn đoán: JVM hay hạ tầng?

| Tình huống quan sát | Giả thuyết ưu tiên | Bằng chứng cần xác nhận | Hướng cải thiện sau khi xác nhận |
| --- | --- | --- | --- |
| p99 cao + GC pause trùng thời điểm | GC/allocation hoặc heap pressure | GC log/JFR, allocation, heap after GC, cgroup memory | Giảm allocation/retention, điều chỉnh heap và GC có load test. |
| p99 cao + CPU usage sát quota + throttling | CPU quota/CPU-bound code | `cpu.stat`, CPU profiles, process CPU, p99 và throughput | Tối ưu hot path, điều chỉnh concurrency, thử CPU limit/replicas. |
| p99 cao + CPU thấp + nhiều `BLOCKED` | Lock contention/deadlock | Thread dumps/JFR monitor enter và lock owners | Giảm critical section, sửa lock ordering, điều chỉnh concurrency. |
| p99 cao + Hikari pending và active≈max | DB pool saturation | Acquire wait, transaction duration, slow SQL, số connection DB | Rút ngắn transaction, tối ưu SQL, điều chỉnh pool khi có đủ DB capacity. |
| Java DB span dài nhưng SQL server nhanh | Network/pool/driver | DB slow log, pool acquisition, DNS/TLS/RTT | Tìm chặng client-side, tránh tăng cấu hình DB vô căn cứ. |
| ALB `request_time` cao, upstream thấp | Client/ALB/edge/read-write | ALB read/write time, payload, mạng client | Tối ưu transfer, request size, network/timeout. |
| Chỉ một node/Pod chậm | Node/JVM instance riêng | Pod/node placement, cgroup, GC, restarts, version | Di chuyển/điều tra node, sửa bản cấu hình khác biệt. |
| Sau release chậm, CPU/GC không đổi | Code path, dependency, config | Diff rollout, traces trước–sau, SQL plan, config | Rollback có kiểm soát và tối ưu thay đổi gây hồi quy. |
| p99 tăng nhưng QPS không tăng | Dependency/GC/network sự cố gián đoạn | Error spikes, traces, DB locks, node events | Xử lý sự cố theo chặng có dấu hiệu. |
| QPS tăng và throughput đứng, queue tăng | Saturation/backpressure | Arrival vs completion rate, pending queue, retry amplification | Giới hạn concurrency, giảm tải, scale khi downstream đủ năng lực. |

**Kết luận nguyên nhân cần có ít nhất hai nguồn bằng chứng độc lập** khi khả thi, ví dụ JFR xác định GC pause trùng với ứng dụng mất tiến triển **và** metrics GC/p99 cùng tăng; hoặc Hikari acquisition wait tăng **và** SQL execution ở RDS không tăng tương ứng.

## 10. Case study: ba sự cố có triệu chứng giống nhau

### Trường hợp A — API chậm vì JVM/CPU throttling

**Bối cảnh:** p99 `GET /api/orders/{id}` tăng từ 300 ms lên 1,6 giây khi có burst traffic. ALB `upstream_response_time` và server span đều cao; DB spans ổn định ~25 ms. Pod có `limits.cpu: 500m`, chỉ số throttled periods tăng mạnh.

**Bằng chứng:** JFR cho thấy code JSON serialization/validation chiếm nhiều CPU; GC pause không đáng kể; `cpu.stat` ghi nhiều lần throttled. Đường truy cập DB không phải chặng kéo dài.

**Hành động:** giảm chi phí serialization, giới hạn concurrency phù hợp quota, thử tăng CPU limit từ 500m lên 1000m trong môi trường test rồi so sánh p95/p99, throughput và chi phí. Nếu tăng CPU giảm p99 nhưng code vẫn lãng phí, tiếp tục tối ưu hot path.

### Trường hợp B — API chậm vì pool HikariCP

**Bối cảnh:** p99 ~2 giây; trace JDBC client ~1,5 giây, nhưng RDS slow SQL không có truy vấn lớn. Hikari active thường chạm 10/10, pending nhiều; có transaction gọi external API rồi mới trả connection.

**Bằng chứng:** acquisition wait cao; RDS CPU chưa bão hòa, SQL trung bình ngắn; thread dump cho thấy nhiều request chờ mượn connection.

**Hành động:** thu hẹp transaction chỉ bao quanh thao tác DB, không giữ connection trong HTTP call, xác minh connection được trả; sau đó cân nhắc pool size theo tổng replicas và DB connection limit. Việc chỉ tăng Hikari `connectionTimeout` làm triệu chứng bị che lâu hơn.

### Trường hợp C — Client chậm vì ALB/client, JVM bình thường

**Bối cảnh:** trình duyệt thấy 2,2 giây nhưng Spring Boot server metrics p95 ~120 ms. ALB `request_time` cao, `upstream_response_time` ~100 ms; `read_request_time` hoặc `write_response_time` tăng với payload lớn và client mạng chậm.

**Bằng chứng:** log ALB, phân tích client timing và payload size cùng chỉ ra bottleneck ở upload/download/edge. JVM GC và CPU bình thường.

**Hành động:** phân trang/streaming có chủ đích, nén đúng loại nội dung, tối ưu kích thước payload và timeout client; cân nhắc CDN cho tài nguyên tĩnh. Không tăng heap hoặc DB instance để xử lý hiện tượng này.

## 11. Runbook xử lý sự cố thực tế

Mẫu quy trình dưới đây phù hợp khi p95/p99 hoặc error rate vượt SLO:

1. **Ghi nhận sự cố:** thời điểm bắt đầu/kết thúc theo UTC, region/zone, API route, mã lỗi, độ trễ p50/p95/p99, request rate, version và khả năng ảnh hưởng người dùng.
2. **Kiểm tra tính đúng của đo lường:** time window, timezone/NTP, đơn vị giây–mili giây, exporter, missing metrics, sampling, route labels, warm-up và số mẫu. Nếu ARMS không có dữ liệu, kiểm tra agent/traffic trước khi suy luận hệ thống không chậm.
3. **So client ↔ ALB ↔ application:** đối chiếu ALB `request_time`/`upstream_response_time`, traces HTTP server, app metrics và access logs theo cùng nhóm request. Chọn một vài trace thật sự chậm cùng mẫu bình thường làm đối chứng.
4. **Tìm critical path:** phân rã thời gian Java (CPU/GC/locks/queue) và dependency (pool/network/SQL/API); đánh dấu thời gian overlap/retry.
5. **Đối chiếu hạ tầng:** Pod/Node CPU–memory–restarts/throttling, Hikari pool, RDS/PolarDB slow SQL, ALB, network path, external dependencies trong cùng time window.
6. **Đưa ra giả thuyết có thể bác bỏ:** ví dụ “p99 tăng do Hikari pool wait, trong khi DB SQL execution ổn định”; chỉ rõ số liệu nào sẽ phủ định giả thuyết.
7. **Thử thay đổi nhỏ trên môi trường kiểm soát:** code optimization, connection pool scope, CPU limit, query index hoặc timeout, từng biến một; không làm load test gây gián đoạn production.
8. **Xác nhận hiệu quả:** so sánh SLO/p95/p99/error rate/throughput và chi phí trước–sau trong cùng tải, có rollout/canary/rollback; kiểm tra không chuyển nghẽn sang RDS/Redis/OSS.
9. **Hoàn thiện hậu kiểm:** lưu biểu đồ, trace IDs được phép, thay đổi đã áp dụng, nguyên nhân gốc và action item phòng ngừa. Không chép secret, payload cá nhân hoặc heap/JFR dumps vào ticket chia sẻ rộng.

### Bộ lệnh kiểm tra nhanh trong ACK

```bash
# Xem mức sử dụng và vị trí chạy của Pod.
kubectl -n prod get pods -l app=orders-api -o wide
kubectl -n prod top pods -l app=orders-api --containers

# Pod events, restart/last termination reason, limits và probes.
kubectl -n prod describe pod <orders-api-pod>

# Log trước restart, nếu còn được runtime lưu.
kubectl -n prod logs <orders-api-pod> -c orders-api --previous

# Cgroup v2: đọc quota CPU/throttling và memory hiện tại.
kubectl -n prod exec <orders-api-pod> -c orders-api -- \
  cat /sys/fs/cgroup/cpu.stat
kubectl -n prod exec <orders-api-pod> -c orders-api -- \
  cat /sys/fs/cgroup/memory.current
```

Các ví dụ `/sys/fs/cgroup` giả định cgroup v2; trên cgroup v1, đường dẫn khác. `kubectl top` yêu cầu Metrics Server/metrics pipeline hoạt động; thiếu metric không đồng nghĩa CPU và memory bằng 0. Chỉ chạy `jcmd`/JFR khi Java binary và quyền attach có sẵn; không yêu cầu bật quyền đặc biệt ở production chỉ để chạy một lệnh chẩn đoán.

### Mẫu ghi nhận kết quả điều tra

```text
Incident: orders-api p99 cao
UTC window: 2026-11-29 06:00–06:15
Route + version: GET /api/orders/{id}, build 1.8.3
Traffic: 420 req/s, error rate 1.4%
Client p99 / ALB p99 / App p99: ... / ... / ...
Trace samples (slow + normal): ...
ALB upstream vs request time: ...
JVM GC pause / CPU / threads: ...
ACK CPU throttle / memory / restart: ...
DB pool acquisition / SQL server time: ...
Giả thuyết chính + dữ liệu phản chứng: ...
Thay đổi thử nghiệm + rollout + rollback: ...
Kết quả sau thay đổi (same load/SLO): ...
```

## 12. Bài thực hành có kết quả kiểm chứng

Thực hành trong **namespace/test cluster** trên ACK với ứng dụng Java và dữ liệu giả. Cần có công cụ tạo tải được tổ chức cho phép (ví dụ k6, JMeter hoặc Gatling), Prometheus/ARMS hoặc công cụ quan sát tương đương. Không tạo lỗi/bão hòa trên production.

### Bài A — Đo p95/p99 và gắn trace

1. Tạo endpoint đọc dữ liệu giả `GET /api/orders/{id}`; bật Actuator histogram và traces, gắn `service.name`/route template.
2. Chạy tải ổn định 2–5 phút sau warm-up, ghi p50/p95/p99, throughput, error rate và số mẫu.
3. Thu một trace chậm và một trace bình thường cùng route/version. Vẽ critical path, đánh dấu các span lồng nhau.
4. Tính p95 từ histogram `http_server_requests_seconds_bucket` nếu dùng Micrometer Prometheus; giải thích vì sao không thể lấy trung bình p95 các Pod.

### Bài B — Tạo nghẽn JVM có kiểm soát

1. Dùng workload Java CPU-bound được giới hạn trong môi trường test, lần lượt đặt `limits.cpu=500m` và `1500m` trong cùng điều kiện khác.
2. Đo CPU usage, `cpu.stat`/throttling, p99 và throughput. Sử dụng JFR ở thời lượng ngắn để xem hot methods.
3. Thêm tải allocation có giới hạn trong bài test riêng, bật GC logging; quan sát correlation GC pause và latency, không suy luận từ heap usage đơn lẻ.
4. Ghi rõ thay đổi CPU quota có làm giảm throttle nhưng tăng chi phí vCPU hay không.

### Bài C — Tạo nghẽn dependency và hàng đợi

1. Thêm một dependency **giả lập** có độ trễ cố định 400 ms hoặc dùng test database riêng có query chậm chủ đích; không làm chậm RDS production.
2. Tăng concurrency tới mức pool/worker queue bắt đầu có pending; theo dõi p99, throughput và Hikari acquisition wait.
3. So sánh client span với thời gian server giả lập biết trước; nhận diện thời gian chờ pool và network/serialization.
4. Thử giới hạn concurrency, sửa transaction scope và giảm thời gian thực thi dependency trước khi quyết định tăng pool.

### Bài D — Phân biệt ALB/client và JVM

1. Triển khai route qua ALB test, bảo đảm có access logs và app metrics.
2. Gửi request nhỏ và request có body/response lớn qua client có tốc độ giới hạn trong môi trường test; ghi thời gian client, ALB `request_time`/`upstream_response_time` và ứng dụng.
3. So sánh cùng kích thước response nhưng khác tốc độ truyền tải; nếu ALB/client latency tăng còn server span ổn định, giải thích được chặng tăng.
4. Thiết kế thay đổi giảm payload hoặc cải thiện cache/compression và đo lại.

### Tiêu chí nghiệm thu

- [ ] Phân biệt đúng ranh giới đo client, ALB, app và dependency; đọc đúng đơn vị các trường log.
- [ ] Có histogram latency, QPS và error rate theo route template; không trộn p99 với trung bình.
- [ ] Có trace chậm và trace đối chứng; xác định critical path và nhận diện span chồng lấp.
- [ ] Phân biệt GC/CPU/threads với CPU throttling ở cgroup và queue trong ứng dụng.
- [ ] Xác định được pool wait khác với SQL execution time và network/dependency latency.
- [ ] Có bằng chứng ít nhất hai nguồn cho giả thuyết chính, ghi rõ các khả năng chưa loại trừ.
- [ ] Có số liệu trước–sau theo tải tương đương, rollback plan, không phát tán credentials/payload nhạy cảm.

## 13. Câu hỏi tự kiểm tra

1. Vì sao p50 tăng nhẹ nhưng p99 tăng mạnh là tín hiệu quan trọng? Vì sao không lấy trung bình p99 của hai Pod để ra p99 toàn hệ thống?
2. Nếu client đo 2 giây, ALB `request_time` 1,8 giây và `upstream_response_time` chỉ 0,1 giây, bạn kiểm tra những lớp nào trước?
3. Một JDBC span dài 1,5 giây nhưng SQL phía RDS chỉ chạy 30 ms. Hãy nêu ba khả năng khác ngoài "DB server chậm".
4. Có thể kết luận GC gây p99 cao chỉ vì heap sử dụng 90% không? Cần bằng chứng nào?
5. Khi CPU của node còn rảnh nhưng Pod bị CFS throttling, vì sao latency vẫn có thể cao?
6. `Thread.State.WAITING` có tự chứng minh deadlock hoặc thread leak không? Bạn cần kiểm tra thêm gì?
7. Vì sao tổng duration các child spans có thể lớn hơn parent duration mà trace vẫn hợp lệ?
8. Khi Hikari `pending` tăng, vì sao tăng `maximumPoolSize` trên mọi Pod có thể làm RDS chậm hơn?
9. Nếu ARMS không có trace tại thời điểm request chậm, có thể kết luận request đó chưa xảy ra không? Nêu ba nguyên nhân khiến dữ liệu thiếu.
10. Tại sao số lần retry tăng có thể làm p99 xấu đi và khuếch đại quá tải downstream?

## 14. Tài liệu tham khảo

Ưu tiên đối chiếu theo **phiên bản ACK/ARMS/Java agent, Spring Boot và edition dịch vụ**:

1. [Alibaba Cloud ARMS — Application Monitoring overview](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/) — topology, JVM, slow transactions, SQL analysis và profiling.
2. [Alibaba Cloud ARMS — Trace Explorer](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/call-chain-analysis) — truy vấn và phân tích slow/failed traces.
3. [Alibaba Cloud ARMS — Troubleshoot Java application reporting gaps on ACK](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/guide-for-troubleshooting-java-applications-accessing-arms-without-data-in-ack-environment) — agent, instrumentation và điều tra thiếu dữ liệu.
4. [Alibaba Cloud ALB — Access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs) — `request_time`, `upstream_response_time`, `read_request_time` và các trường network.
5. [Alibaba Cloud ACK — Monitoring overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/monitoring-management/) — CloudMonitor/Managed Service for Prometheus và hạ tầng container.
6. [Alibaba Cloud ACK — Best practices for container observability](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/observability-best-practices) — metrics, logs, traces từ node tới ứng dụng.
7. [Alibaba Cloud PolarDB for MySQL — Slow SQL query](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/slow-sql-query) — slow logs, query insights và tìm SQL bottlenecks.
8. [Alibaba Cloud RDS for MySQL — Slow log collection policy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-collection-policy-for-slow-logs-in-rds) — giới hạn và cơ chế thu thập slow queries.
9. [Spring Boot — Actuator metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html) — HTTP server metrics và histogram/percentile configuration.
10. [OpenTelemetry — Semantic conventions for HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/) — `http.server.request.duration` và `http.client.request.duration`.
11. [Oracle JDK 21 — Troubleshooting Tools](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html) — `jcmd`, thread dumps, JFR và chẩn đoán JVM.
12. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/) — `histogram_quantile`, phân vị và cộng gộp.
