# Quan sát phụ thuộc và xử lý lỗi dây chuyền trong microservices với Spring Cloud Alibaba

Một khách hàng mở trang thanh toán của ứng dụng Spring Boot trên Alibaba Cloud. Yêu cầu đi qua API Gateway hoặc ALB, tới **order-service**, sau đó gọi **inventory-service**, **pricing-service**, **payment-service** và RDS. Khi một instance payment-service phản hồi chậm, các request đang chờ của order-service chiếm hết thread/connection pool; gateway cũng bắt đầu timeout; client retry liên tục làm RDS, payment-service và các service vốn khỏe mạnh chịu thêm tải. Một sự cố ban đầu chỉ ở một dependency đã biến thành **cascading failure**.

Để xử lý hiệu quả, nhóm phải trả lời đồng thời hai câu hỏi: **Phụ thuộc nào thật sự gây lỗi hoặc tăng độ trễ?** Và **bảo vệ đâu để hệ thống còn phục vụ được phần nghiệp vụ không bị ảnh hưởng?** Spring Cloud Alibaba cung cấp Nacos và Sentinel; Alibaba Cloud cung cấp **ARMS Application Monitoring / Managed Service for OpenTelemetry**, **Microservices Engine (MSE) Microservices Governance**, CloudMonitor, Simple Log Service (SLS) và quan sát RDS/ACK/ALB. Những thành phần này hỗ trợ nhau nhưng **không thay thế lẫn nhau**.

Bài thuộc chương **Microservices với Spring Cloud Alibaba** của mô-đun **CLOUD_PROVIDERS_ALIBABA**: xây dựng và vận hành ứng dụng trên Alibaba Cloud từ RAM/VPC/ECS/ACK, RDS tới container, serverless và tích hợp sự kiện, có chú trọng an toàn, độ sẵn sàng, monitoring và chi phí. Nội dung sử dụng ví dụ **orders-api chạy trên ACK hoặc ECS, Nacos đăng ký/khám phá dịch vụ, OpenFeign gọi HTTP, RDS cho giao dịch và RocketMQ cho hậu xử lý bất đồng bộ**.

> **Mốc tham khảo 29/11/2026.** Bảng tương thích, cấu hình SDK, tên sản phẩm và phí cần kiểm tra theo release, JDK, region, edition và account thực tế. Cấu hình/lệnh dưới đây là **mẫu lab** có placeholder, không được xem là manifest/policy production dùng nguyên xi. Chỉ kiểm thử lỗi mạng, throttling và fault injection trên môi trường được phép. Không thực hiện thử nghiệm phá hoại trên production.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Vẽ **đồ thị phụ thuộc runtime** của đường đi từ request đầu vào qua OpenFeign, RDS, cache, MQ và API bên ngoài.
2. Dùng **ARMS topology, trace explorer, spans, p95/p99, error rate, SLS logs và CloudMonitor metrics** để tìm critical path, bottleneck và sự cố gốc.
3. Phân biệt **dependency inventory tĩnh** với dependencies quan sát từ traffic, nhận biết các cạnh thiếu do sampling, async context, service naming hoặc agent chưa triển khai.
4. Phân tích mô hình **thread/connection exhaustion, retry amplification, fan-out, queue saturation và partial outage**.
5. Thiết lập **end-to-end deadline, per-hop timeout, bounded retry, circuit breaker, rate limiting, bulkhead/isolation, fallback** theo chính sách nghiệp vụ.
6. Sử dụng **Sentinel 1.8.x** và/hoặc **MSE Microservices Governance** với phạm vi phù hợp; hiểu rule Flow, Degrade, ParamFlow, isolation và cách persist rule vào Nacos.
7. Triển khai **Spring Cloud Alibaba 2025.x** bằng BOM nhất quán; không trộn Spring Boot 3/4 hoặc Nacos Config bootstrap đời cũ.
8. Xây **observability contracts** cho HTTP, RDS transaction, RocketMQ producer/consumer, Nacos registry và deployment trên ACK/ECS.
9. Chọn **fallback trung thực**, idempotency, transactional outbox, Saga compensation để chống lỗi dây chuyền nhưng không che lỗi tiền, tồn kho hoặc dữ liệu.
10. Thực hiện fault-injection lab, đo **SLO, error budget, p99, retry rate, breaker transitions, queue lag**, viết runbook và rollback.

## 2. Microservices thất bại như một đồ thị phụ thuộc

### 2.1 Đường đi điển hình

~~~mermaid
flowchart TD
  USER["Web / Mobile Client"] --> GW["ALB / API Gateway"]
  GW --> ORDER["orders-api / Spring Boot"]
  ORDER --> NACOS["Nacos service discovery"]
  ORDER --> INV["inventory-service"]
  ORDER --> PRICE["pricing-service"]
  ORDER --> PAY["payment-service"]
  ORDER --> REDIS["Tair / Redis cache"]
  ORDER --> RDS["RDS canonical order database"]
  INV --> STOCKDB["RDS stock database"]
  PAY --> PSP["External payment provider"]
  ORDER --> MQ["RocketMQ order events"]
  MQ --> NOTI["notification-service"]
  MQ --> ANALYTICS["Analytics / OSS"]
  ORDER -. "ARMS agent spans" .-> ARMS["ARMS / OTel topology"]
  PAY -. "ARMS agent spans" .-> ARMS
~~~

Nacos **giải quyết nơi có instances của một service**, không tự làm inventory-service khỏe hoặc tự tạo fallback khi RDS hết connection. Tương tự, **ARMS quan sát lỗi** nhưng không tự chặn request; **Sentinel/MSE bảo vệ lưu lượng** nhưng không tự bảo đảm một đơn hàng đã thu tiền đúng một lần.

### 2.2 Các dạng cạnh phụ thuộc

| Loại cạnh | Ví dụ | Failure mode | Cách quan sát |
| --- | --- | --- | --- |
| **HTTP/RPC đồng bộ** | order → inventory OpenFeign | Timeout, HTTP 5xx, pool exhaustion | Client/server spans, endpoint p99/error |
| **Database** | order → RDS MySQL | Lock wait, deadlock, too many connections | JDBC spans, RDS metrics, slow SQL |
| **Cache** | order → Tair | Latency, miss storm, stale cache | Redis/Tair client metrics, hit rate |
| **Registry/config** | order → Nacos | Discovery stale, config refresh fail | Nacos health/status, registry events |
| **Message broker** | order → RocketMQ → notification | Lag, backlog, duplicate, DLQ | Producer receipt, consumer lag, trace links |
| **External API** | payment → PSP | Network/TLS errors, 429, ambiguous charge | HTTP spans, provider idempotency status |
| **Infrastructure** | ACK node, vSwitch, NAT | Pod restart, packet drop, DNS failure | ACK events, VPC/NAT, host/JVM metrics |
| **Control plane** | MSE/Nacos config rule updates | Stale policy, transient control loss | Config versions, agent status, reconciliation |

**Mối quan hệ mạnh/yếu là tính chất nghiệp vụ**, không phải độ dày của đường trên topology: tồn kho xác nhận và thanh toán có thể là dependency mạnh của đặt hàng, còn gửi email hoặc analytics thường là dependency yếu.

### 2.3 Mô hình critical path

Giả sử một request phải gọi inventory, pricing rồi payment theo thứ tự:

~~~text
Gateway          15 ms
inventory         65 ms
pricing           40 ms
payment          280 ms
RDS commit        45 ms
framework/serialization 25 ms
--------------------------------
Approximate latency: 470 ms
~~~

Nếu inventory và pricing chạy **song song đúng cách**, latency phần này gần **max(65, 40)** thay vì 105 ms, nhưng fan-out đồng thời tăng mức sử dụng connections ở downstream. Không tính bằng cách cộng p99 của từng service rồi tuyên bố đó chính xác là p99 đầu-cuối; **phân phối và tương quan** quyết định tail latency. Dùng distributed traces để xác định critical path thật.

### 2.4 Đồ thị tĩnh và runtime khác nhau

- **Tĩnh:** đọc module/manifest/Feign interfaces, config Nacos, client SDK, Helm/K8s services, service mesh routes; tìm những dependency có thể được gọi.
- **Runtime:** ARMS/OTel quan sát những cạnh thực sự được gọi trong khoảng thời gian đo và có trace context.
- **Business dependency:** xác định cạnh nào làm giao dịch thất bại và cạnh nào có thể fallback.
- **Deployment dependency:** một API có thể không gọi Nacos mỗi request, nhưng việc discovery lỗi lúc rollout vẫn chặn ứng dụng.

**Không thấy một cạnh trên topology không có nghĩa cạnh đó không tồn tại.** Có thể nhánh chưa có traffic, sampled traces bỏ sót, HTTP client không được instrument, MQ chưa propagate context hoặc agent đặt sai service.name.

## 3. Cơ chế lan truyền lỗi từ một dependency

### 3.1 Chuỗi lỗi dây chuyền

~~~mermaid
flowchart LR
  A["Payment latency tăng 100 ms → 3 s"] --> B["Orders API threads chờ"]
  B --> C["Thread pool + connection pool cạn"]
  C --> D["Gateway timeout + HTTP 5xx"]
  D --> E["Clients / services retry"]
  E --> F["Tải lên payment/RDS tăng"]
  F --> A
  C --> G["Healthy endpoints cũng bị ảnh hưởng"]
~~~

Vòng lặp feedback **latency → concurrency → retries → load** biến một dependency suy giảm thành sự cố lan rộng. Auto scaling sau đó có thể **làm tăng số requests** vào cùng downstream và không cứu được hệ nếu mọi replica mới đều kết nối tới RDS đã cạn connection.

### 3.2 Little's Law để hiểu số request đang chờ

Với arrival rate **λ** và thời gian trung bình trong hệ **W**, số request đồng thời trung bình xấp xỉ **L = λ × W** ở trạng thái ổn định.

~~~text
Normal:
  200 requests/second × 0.08 second = ~16 in-flight

When payment becomes slow:
  200 requests/second × 2.5 seconds = ~500 in-flight

If order-service max processing slots = 150:
  Requests pile up, queue grows, timeouts and 5xx follow.
~~~

Đây là **mô hình minh họa**, không phải capacity benchmark. Trong outage, hệ không ổn định nên λ/W có thể biến thiên mạnh; theo dõi **active threads, pending requests, in-flight connections, request queue và p99**.

### 3.3 Retry amplification

~~~text
Client: 1 request, tối đa 3 lần thử
Gateway: 1 request, tối đa 2 lần thử
Order → Payment: 1 request, tối đa 3 lần thử

Worst-case attempts reaching payment:
  3 × 2 × 3 = 18 attempts per one business operation.
~~~

Mỗi tầng retry độc lập có thể nhân số lần gọi theo cấp số nhân. Chỉ cấp **một retry budget end-to-end** và biết rõ layer nào được phép retry. Retry non-idempotent operation như **capture payment** còn có nguy cơ nhân đôi side effects.

### 3.4 Sự cố từng phần khó hơn sự cố toàn phần

Một instance payment-service ở AZ-A chậm 15 giây nhưng instance khác vẫn khỏe có thể tạo **p99 spike** và circuit breaker không mở nếu error ratio tổng chưa vượt ngưỡng. Cần quan sát **theo endpoint, instance, zone, version và deployment**; không chỉ trung bình cả cụm. Nếu một RDS replica trả dữ liệu cũ, mọi HTTP response có thể là 200 nhưng **business correctness** vẫn sai.

## 4. Hệ công nghệ và phiên bản Spring Cloud Alibaba

Theo trang chính thức **Spring Cloud Alibaba Release Notes 2025.x**:

| Dòng SCA | Spring Cloud | Spring Boot | Nacos client | Sentinel | Khuyến nghị |
| --- | --- | --- | --- | --- | --- |
| **2025.0.0.0** | 2025.0.0 | 3.5.0 | 3.0.3 | 1.8.9 | Lab chọn Java/Spring Boot 3.5 nếu dependency phù hợp |
| **2025.1.0.0** | 2025.1.0 | 4.0.0 | 3.1.1 | 1.8.9 | Lab chọn Java/Spring Boot 4 khi đã xác nhận starters/plugins |

Các bản patch có thể thay đổi sau thời điểm tài liệu; **BOM mới nhất thực tế phải được đối chiếu** với [Spring Cloud Alibaba Release Notes](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/). Tài liệu này dùng **dòng 2025.0.x cho ví dụ**, không khẳng định mọi code copy từ Boot 2.x/2022.x còn biên dịch với Boot 3.5.

### 4.1 Các lớp thành phần

| Thành phần | Vai trò | Lỗi phổ biến nếu hiểu sai |
| --- | --- | --- |
| Spring Boot / Actuator | Endpoint HTTP, metrics, health | Expose mọi actuator endpoint công khai |
| Spring Cloud OpenFeign | Declarative HTTP client | Không cấu hình timeout/connection pool |
| Nacos Discovery | Service registry và instance selection | Liveness phụ thuộc Nacos khiến Pods restart hàng loạt |
| Nacos Config | Central configuration | Lấy config qua bootstrap.yml trên SCA 2025.1.x |
| Sentinel | Resource-level flow control, circuit breaker | Rule trong Dashboard tạm, không persist/reconcile |
| MSE Microservices Governance | Managed traffic governance, isolation, circuit breaker | Bật chồng agent/rule với OSS Sentinel không kiểm thử |
| ARMS Application Monitoring | Traces, topology, JVM/SQL diagnostics | Xem topology như danh sách phụ thuộc đầy đủ tuyệt đối |
| Managed Service for OpenTelemetry | OTel instrumentation/collector và trace analysis | Trace mất khi MQ context chưa propagate |
| CloudMonitor/ARMS Prometheus | Infrastructure/application metrics | Không có histogram p99 và per-dependency labels |
| SLS | Logs, correlation, search, retention | In PII/token/SQL params nhạy cảm vào log |

### 4.2 Không bật mọi thành phần cùng lúc

**Hai cách governance cần phân biệt:**

1. **OSS Spring Cloud Alibaba + Sentinel**: ứng dụng tự tích hợp starter và quản lý rule/data source; hợp lab và hệ cần code-level control.
2. **Alibaba Cloud MSE Microservices Governance**: kết nối agent/app để cấu hình quản trị traffic qua MSE; phù hợp đội vận hành muốn điều khiển tập trung và có edition/billing tương ứng.

Tài liệu MSE 2026 cảnh báo một số cấu hình ứng dụng chứa **SentinelFeignAutoConfiguration** của Sentinel OSS có thể gây lỗi khi onboard MSE. **Không bật hai phương thức trên cùng app một cách mù quáng**. Chọn một ownership rõ cho circuit rules, test trên staging và xem [MSE ACK onboarding](https://www.alibabacloud.com/help/en/mse/getting-started/enable-microservices-governance-for-microservice-applications-in-an-ack-cluster).

## 5. Bản đồ khả năng quan sát trên Alibaba Cloud

### 5.1 Từ infrastructure đến business

| Lớp | Công cụ Alibaba Cloud | Câu hỏi trả lời |
| --- | --- | --- |
| Edge | ALB/API Gateway logs/metrics | 5xx và latency ở cửa vào tăng ở đâu? |
| App | ARMS Application Monitoring | Service nào lỗi/chậm; call chain nào dài? |
| OTel | ARMS Managed Service for OpenTelemetry | Trace xuyên ngôn ngữ/agent/collector ra sao? |
| Metrics | ARMS Prometheus/CloudMonitor/Grafana | RPS, errors, p99, JVM, saturation thay đổi thế nào? |
| Logs | SLS + structured traceId | Exception nào gắn với failed execution? |
| JVM | ARMS profiling, GC, thread analysis | Thread nào chờ DB/HTTP/lock, heap có full GC không? |
| Database | RDS metrics, slow SQL | SQL, locks, pool và IOPS gây nghẽn? |
| Container | ACK events, kube-state metrics | Pod OOM, rollout, readiness, node pressure? |
| Discovery/Governance | MSE/Nacos/Sentinel | Route, instance registry, breaker/flow rules thế nào? |
| Business | Custom business metrics/RDS reconciliation | Có mất đơn, charge trùng, inventory oversell không? |

ARMS Application Monitoring 2026 có **Application Topology, Dependencies, Trace Explorer, Exception Analysis, SQL Analysis, Java profiling**. Nó có thể auto-instrument HTTP/Spring Cloud/Dubbo/JDBC; đội ứng dụng vẫn phải kiểm tra coverage và thêm custom spans cho business logic. Xem [ARMS overview](https://www.alibabacloud.com/help/en/arms/application-monitoring/product-overview/overview-9) và [Application Monitoring features](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/).

### 5.2 Observability không phải chỉ APM

**Metrics** cho biết có vấn đề khi nào, **traces** cho biết request đã đi qua đâu và đoạn nào chậm, **logs** cho biết sự kiện lỗi cụ thể, còn **business reconciliation** xác nhận data outcome có đúng không. Một trace màu xanh không chứng minh đơn hàng đã thanh toán nếu downstream trả HTTP 200 nhưng payload báo PAYMENT_PENDING.

### 5.3 Cách đọc topology

~~~text
UI Request POST /orders      p99=2.8s, error 14%
  └─ orders-api               p99=2.7s
       ├─ inventory-service   p99=70ms, error 0.2%
       ├─ pricing-service     p99=35ms, error 0.1%
       └─ payment-service     p99=2.5s, error 28%
            └─ partner PSP    p99=2.4s, error 33%
~~~

Đây là **số liệu giả định**. Điểm nghi ngờ chính nằm ở PSP; không tăng tài nguyên inventory-service chỉ vì toàn hệ thống đang có 5xx. Điều tra **p99 payment HTTP client, pool wait, status codes, retry attempts**, sau đó mới xem PSP hoặc route/network liên quan.

## 6. Dựng dependency topology bằng ARMS

### 6.1 Onboard Java app trên ACK bằng ack-onepilot

Tài liệu ARMS tháng 09/2026 khuyến nghị **ack-onepilot** thay cho thành phần legacy arms-pilot. Quy trình thực hiện:

1. Bật ARMS Application Monitoring phù hợp chính sách billing.
2. Trong ACK Console, cài **ack-onepilot** ở Add-ons và cấp quyền ARMS theo loại cluster.
3. Với ACK managed, xác minh cơ chế **ARMS Addon Token** nếu được cung cấp; không tạo AccessKey dài hạn nếu có phương thức gắn role/token an toàn hơn.
4. Thêm **ba labels vào spec.template.metadata.labels của Deployment**, không chỉ metadata.labels ở Deployment.
5. Triển khai rollout từng service, kiểm tra Pod healthy và agent tải được.
6. Phát traffic test qua Gateway/order/inventory/payment; mở **ARMS → Application Monitoring → Application Topology**.
7. Kiểm tra mọi service có **display name nhất quán** và dependency spans đủ coverage.

~~~yaml
# CHỈ phần pod template trong Deployment ACK lab.
# Để nguyên labels app/selector có sẵn trong manifest thực tế.
spec:
  template:
    metadata:
      labels:
        app: orders-api
        armsPilotAutoEnable: "on"
        armsPilotCreateAppName: "orders-api-staging"
        aliyun.com/app-language: java
~~~

**Labels trên phải được áp vào từng Java Deployment cần quan sát**, không tự áp dụng cho mọi app cùng namespace. Agent cần JVM/JDK tương thích, heap đủ và network đến ARMS. Khi agent không báo data, kiểm tra **ack-onepilot logs, JVM startup, ARMS enrollment, region, permissions, egress**; không mở toàn Internet nếu chỉ thiếu đường truyền private. [ARMS ack-onepilot 2026](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/install-arms-agent-for-java-applications-deployed-in-ack-and-acs).

### 6.2 Onboard ECS và ứng dụng ngoài ACK

Với ECS tự chạy JAR, có thể dùng ARMS Integration Center hoặc **Java agent**:

~~~text
java -javaagent:<APPROVED_ARMS_AGENT_JAR_PATH> \
     -jar orders-api.jar
~~~

**Tham số bổ sung để định danh app/region/token** phải lấy từ ARMS Console theo phiên bản agent; không dùng một bộ endpoint/access token tự nghĩ ra. Agent injection/manual install phụ thuộc startup script và JDK version; bảo vệ token và xem [Manual ARMS Java agent installation](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/manually-install-arms-agent-for-java-applications).

### 6.3 Xem topology theo thời gian

Không chỉ xem snapshot topo khi hệ thống khỏe. Khi có incident, lọc theo **thời gian chính xác, region, application, deployment version, namespace và error/latency**:

- **Provided Services:** các HTTP/RPC endpoints mà app đang phục vụ.
- **Dependencies:** backend HTTP, Redis/RDS, MQ và external services mà agent nhận diện.
- **Traces/Trace Explorer:** từng request path, critical spans, status/error, service.name.
- **Instance details:** JVM CPU/memory, thread count, GC, profiling và SQL analysis.
- **Application state:** Normal/Slow/Failed/No Data là tín hiệu quan sát, không thay business SLO.

**Topology động được suy từ telemetry**. Nếu health checks, test traffic hoặc không đủ samples làm graph thiếu một nhánh, hãy so với dependency inventory tĩnh.

## 7. Distributed tracing: lần theo một request qua nhiều service

### 7.1 Một trace có nhiều spans

~~~mermaid
flowchart TD
  TRACE["traceId: abc123 (minh họa)"] --> EDGE["server span: POST /orders"]
  EDGE --> VALID["internal span: validateOrder"]
  EDGE --> INV["client span: GET inventory-service"]
  INV --> INVSERVER["server span: GET /inventory/check"]
  EDGE --> PAY["client span: POST payment-service"]
  PAY --> PSP["external HTTP span: PSP charge"]
  EDGE --> JDBC["DB span: INSERT orders"]
~~~

**Trace ID** liên kết các spans của một request. **Span ID** định danh một đoạn công việc; parent-child hoặc span links mô tả quan hệ. Dùng standard **W3C traceparent/tracestate** khi stack hỗ trợ, tránh tạo một trace ID mới mỗi hop bằng custom header không được propagate.

### 7.2 Metrics có thể tốt nhưng trace sai ngữ cảnh

| Tình huống | Trace symptom | Cách kiểm chứng |
| --- | --- | --- |
| HTTP client instrumented, server không | Có client span nhưng thiếu downstream server span | Agent/SDK phía server, network, sampling |
| Tạo CompletableFuture không propagate context | Span con thành root mới | Context propagation vào Executor |
| Gửi RocketMQ nhưng consumer không nhận traceparent | Producer span và consumer span tách | Headers/properties mapping, span links |
| Gateway strip trace headers | Trace chỉ bắt đầu ở orders-api | Gateway header policy/propagator |
| Sampling quá thấp | Missing rare errors, graph thưa | Tail/error sampling nếu supported |
| Tag service.name trùng nhau | Nhiều apps dồn thành một node | Resource attributes và namespace |
| Không gắn db.system/db.operation | RDS span thiếu mô tả | JDBC instrumentation version/semantic conventions |

Với **asynchronous MQ**, quan hệ thời gian không giống HTTP parent-child: producer gửi lúc T0, consumer xử lý tại T1; message có thể retry nhiều lần. Nên propagate **trace context qua message properties** nếu SDK hỗ trợ, dùng **span links** khi hợp lý và giữ **eventId/correlationId** để đối soát chính xác, không giả định một trace liên tục mãi qua retention.

### 7.3 Custom instrumentation cho bước nghiệp vụ

ARMS Java agent auto-instrument Spring MVC, Feign và JDBC phổ biến nhưng không biết mọi logic riêng như **validate fraud rule** hoặc **reconcile payment**. Có thể bổ sung OpenTelemetry Java SDK/custom spans theo hướng dẫn ARMS:

~~~java
// Snippet minh họa: OTel API đã nằm trong dependency tree.
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderValidationService {
    private static final Tracer tracer =
        GlobalOpenTelemetry.getTracer("orders-api");

    public void validate(String orderId) {
        Span span = tracer.spanBuilder("order.validate").startSpan();
        try (Scope ignored = span.makeCurrent()) {
            // Không gắn raw card number hoặc thông tin cá nhân vào spans.
            span.setAttribute("order.validation.rule", "allowed-transitions");
            validateBusinessRules(orderId);
        } catch (RuntimeException ex) {
            span.recordException(ex);
            throw ex;
        } finally {
            span.end();
        }
    }

    private void validateBusinessRules(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
    }
}
~~~

Mẫu trên cần **OTel API/sdk/agent tương thích**; **không khởi tạo thêm exporter trùng với ARMS agent** nếu agent đã gửi traces. Theo hướng dẫn ARMS 09/2026, custom instrumentation phải được kết nối đúng vào trace context của agent. [ARMS OTel custom instrumentation](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/use-opentelemetry-sdk-for-java-to-manually-instrument-applications).

### 7.4 Trace sampling, cardinality và PII

- **Head sampling:** chọn trace từ đầu request, đơn giản nhưng có thể bỏ sót rare errors.
- **Tail/error-aware sampling:** dựa trên outcome/latency khi hệ thống pipeline và edition hỗ trợ, có chi phí và latency thu thập riêng.
- **Attributes:** service.name, deployment.environment, http.route, net.peer.name, exception.type; giới hạn values.
- **Không gắn orderId/userId/sessionId làm metric labels cardinality cực cao**; nếu cần tìm một giao dịch, dùng trace/log field có access control.
- **Không ghi token, password, số thẻ, query parameter nhạy cảm, full SQL literals** vào traces.
- **Trace retention** không bảo đảm đủ thời gian audit tài chính; business ledger/ActionTrail/SLS retention do chính sách khác quản lý.

## 8. Metrics: từ RED/USE đến dependency SLO

### 8.1 RED cho mỗi service và dependency

| RED | Ý nghĩa | Ví dụ đơn vị |
| --- | --- | --- |
| **Rate** | Requests mỗi giây, theo route/service | requests/s |
| **Errors** | Failed operations chia cho total attempted | tỉ lệ 5xx hoặc business failures |
| **Duration** | Latency distribution, p50/p95/p99 | milliseconds |

**Rate/Errors/Duration phải phân biệt server và client metrics**. Ví dụ orders-api trả HTTP 200 có thể chứa một trạng thái PAYMENT_PENDING; business failure ratio khác HTTP 5xx. Cũng cần theo dõi **attempts vs unique business operations** để phát hiện retry amplification.

### 8.2 USE cho tài nguyên

| USE | Ví dụ |
| --- | --- |
| **Utilization** | CPU, JVM heap, RDS connections dùng trên maximum |
| **Saturation** | Thread queue length, waiting requests, Hikari pending, MQ backlog |
| **Errors** | OOM, pool timeout, JDBC deadlock, dropped packets |

Một service có CPU 25% vẫn có thể **ngưng xử lý** vì tất cả threads chờ remote I/O. Do đó chỉ alert CPU là không đủ; xem **active threads, pending HTTP connections và downstream response latency**.

### 8.3 SLO minh họa

~~~yaml
# Ví dụ thiết kế nội bộ, không phải CloudMonitor API.
service: orders-api
slo:
  availability_30d: 99.9
  request_p99_ms: 1000
  business_success_rate: 99.95
signals:
  - http_server_error_rate
  - http_server_p99_latency
  - payment_dependency_p99_latency
  - payment_dependency_timeout_rate
  - feign_client_inflight_requests
  - hikari_pending_connections
  - outbox_oldest_pending_age_seconds
  - rocketmq_consumer_lag_seconds
  - unexpected_payment_compensations
~~~

Đây là **SLO giả định**, không phải SLA Alibaba Cloud. Định nghĩa rõ **good event, total eligible events, rolling window và excluded planned maintenance**. Không dùng một giao dịch thành công sau 8 retries làm bằng chứng hệ thống bình thường; chi phí và tail latency vẫn tăng.

### 8.4 Error budget

Nếu availability SLO 99,9% trên 30 ngày, **0,1%** thời gian hoặc yêu cầu đủ điều kiện có thể không đạt mục tiêu, tùy cách định nghĩa SLI. **Không tự đổi request-based SLI thành số phút downtime**; trong traffic-heavy system, số request lỗi quan trọng hơn tổng số phút. Dùng **multi-window burn-rate alerts**, một alert nhanh cho lỗi nghiêm trọng và một alert chậm cho suy giảm kéo dài.

### 8.5 Histogram và p99

**Histogram buckets phải phù hợp SLO**, ví dụ mục tiêu 500 ms thì cần buckets quanh 0,1/0,25/0,5/1/2,5s. Nếu chỉ giữ average latency, **1% requests kéo dài 10 giây** có thể bị che khuất bởi 99% nhanh; p99/p99.9 và tail traces giúp phân tích.

## 9. Log correlation và Simple Log Service (SLS)

### 9.1 JSON structured logs tối thiểu

~~~json
{
  "timestamp": "2026-11-29T05:30:00Z",
  "service": "orders-api",
  "environment": "staging",
  "traceId": "trace-demo-001",
  "spanId": "span-demo-001",
  "requestId": "req-demo-001",
  "httpRoute": "POST /orders",
  "dependency": "payment-service",
  "retryAttempt": 2,
  "latencyMs": 870,
  "result": "TIMEOUT",
  "errorCode": "PAYMENT_TIMEOUT"
}
~~~

**Các IDs chỉ minh họa, không phải format chuẩn W3C đúng độ dài**; trong hệ thật lấy traceId/spanId từ MDC/OTel instrumentation. Dùng đồng nhất tên service/environment/route và **đồng bộ thời gian NTP** để đối chiếu traces và logs.

### 9.2 Tìm theo traceId thay vì text exception

1. Trong ARMS mở request lỗi tại **Trace Explorer**, ghi traceId và tên dependency span.
2. Trong SLS query logs của orders-api theo traceId và time range.
3. Tìm logs của payment-service có cùng traceId; nếu thiếu, kiểm tra propagation và sampling.
4. Mở RDS/PSP metrics và lỗi tương ứng timestamp/operationId.
5. Ghi **causal hypothesis** có chứng cứ: payment timeout trước, retries tăng sau, thread pool cạn kế tiếp.

Nếu chỉ search “TimeoutException” toàn hệ, rất dễ nhầm các symptoms gateway/client với **root cause** ban đầu ở downstream.

### 9.3 Logging cần chống gây tải thêm

- Tránh ghi debug payload trên mọi request production khi traffic burst; logs có thể làm tăng CPU, disk IO, SLS ingestion bill.
- Dùng async logging có bounded queue và policy drop/flush phù hợp mức độ quan trọng.
- Không xuất headers Authorization, session cookies, payment token, secrets hoặc SQL bind values nhạy cảm.
- Có retention theo loại logs, access control, indexed fields tối thiểu và audit truy cập dữ liệu.
- Không tắt toàn bộ tracing/metrics ngay khi dịch vụ chậm nếu cần dữ liệu điều tra; tune sampling và log verbosity có kiểm soát.

## 10. Dependency inventory và risk register

**Đồ thị topological không phải một danh sách action items đầy đủ.** Để quản lý lỗi dây chuyền, thêm thông tin nghiệp vụ cho từng cạnh.

| Dependency edge | Độ quan trọng | Timeout budget | Khi lỗi thì sao? | Owner |
| --- | --- | --- | --- | --- |
| orders → inventory | Mạnh | 150 ms | Không xác nhận đơn, trả lỗi có lý do | Inventory team |
| orders → pricing | Mạnh nếu giá chưa khóa | 120 ms | Không tự đoán giá/discount | Pricing team |
| orders → payment | Mạnh | 350 ms | PAYMENT_RECONCILING, không double charge | Payments team |
| orders → recommendation | Yếu | 60 ms | Trả trang không có gợi ý, ghi degraded | Personalization team |
| orders → notifications MQ | Yếu với đặt hàng | Async | Ghi outbox, retry sau | Messaging team |
| orders → RDS | Mạnh | 180 ms | Fail fast/bảo vệ ledger | Data platform |

Đây là **timeouts giả định**, không thể áp thẳng lên production. Chỉ gọi weak dependency với fallback **nếu business thật sự cho phép**: recommendation có thể bỏ, nhưng **không thể giả rằng “payment succeeded”** khi không liên lạc được payment provider.

### 10.1 Phân loại critical dependency

- **Hard dependency:** nếu lỗi, phải từ chối hoặc chuyển giao dịch sang trạng thái chờ xác minh; ví dụ payment capture, unique order constraint.
- **Soft dependency:** có thể bỏ qua/chạy chậm mà người dùng vẫn đạt mục tiêu chính; ví dụ recommendations hoặc email marketing.
- **Conditional dependency:** chỉ mạnh ở một luồng, chẳng hạn fraud check cho orders có giá trị cao.
- **Shared-fate dependency:** nhiều services cùng dựa vào một RDS cluster, Redis, Nacos hoặc NAT; lỗi ở đây có blast radius lớn hơn một edge duy nhất.

**Một service có thể khỏe ở endpoint health nhưng phụ thuộc hard dependency đã chết**; thiết kế readiness/availability endpoint phải thể hiện khả năng phục vụ business cốt lõi mà không biến network jitter của discovery service thành restart storm.

## 11. Cấu hình Spring Cloud Alibaba có kiểm soát

### 11.1 Maven BOM: tránh dependency drift

Ví dụ một service dùng **Spring Boot 3.5.0 + Spring Cloud 2025.0.0 + SCA 2025.0.0.0** theo bảng phát hành (chỉ là baseline học tập; các bản vá security phải được đánh giá riêng).

~~~xml
<!-- Đoạn cấu hình trong pom.xml, không phải pom hoàn chỉnh. -->
<properties>
  <java.version>17</java.version>
  <spring-cloud.version>2025.0.0</spring-cloud.version>
  <spring-cloud-alibaba.version>2025.0.0.0</spring-cloud-alibaba.version>
</properties>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-dependencies</artifactId>
      <version>2025.0.0</version>
      <type>pom</type><scope>import</scope>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-alibaba-dependencies</artifactId>
      <version>2025.0.0.0</version>
      <type>pom</type><scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-openfeign</artifactId>
  </dependency>
  <dependency>
    <groupId>com.alibaba.cloud</groupId>
    <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
  </dependency>
  <dependency>
    <groupId>com.alibaba.cloud</groupId>
    <artifactId>spring-cloud-starter-alibaba-sentinel</artifactId>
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
~~~

**Maven project còn phải có Spring Boot parent/pluginManagement, repositories và security/test dependencies phù hợp.** Không nâng riêng Nacos client hoặc Sentinel vượt BOM khi chưa chạy integration tests. [SCA release compatibility](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/).

### 11.2 application.yml với Nacos, Feign và Actuator

~~~yaml
# Những tên PLACEHOLDER phải thay bằng cấu hình lab thực.
spring:
  application:
    name: orders-api
  cloud:
    nacos:
      discovery:
        server-addr: NACOS_SERVER_ADDR_PLACEHOLDER
        namespace: NACOS_NAMESPACE_ID_PLACEHOLDER
    sentinel:
      transport:
        dashboard: SENTINEL_DASHBOARD_HOST_PLACEHOLDER
        port: 8719
  lifecycle:
    timeout-per-shutdown-phase: 30s

feign:
  sentinel:
    enabled: true

management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,prometheus

server:
  shutdown: graceful
~~~

Đây là cấu hình cho **OSS Sentinel**. Nếu chọn MSE governance, đánh giá/gỡ Feign-Sentinel autoconfiguration theo tài liệu MSE, không bật hai kiểu cùng lúc. Bảo vệ **/actuator/prometheus** chỉ cho collector trong mạng giám sát; không public Actuator endpoints.

### 11.3 Nacos Config dùng spring.config.import

Spring Cloud Alibaba 2025.1.x **bỏ bootstrap.yml/bootstrap.properties** đối với Nacos Config; nhánh 2025.0.x cũng khuyến nghị **spring.config.import**. Khi cần Nacos Config starter, cấu hình:

~~~yaml
spring:
  application:
    name: orders-api
  cloud:
    nacos:
      config:
        server-addr: NACOS_SERVER_ADDR_PLACEHOLDER
        namespace: NACOS_NAMESPACE_ID_PLACEHOLDER
        group: ORDERS_GROUP
  config:
    import:
      - nacos:orders-api-prod.yml?group=ORDERS_GROUP
~~~

**Không chọn optional:nacos nếu thiếu config sẽ khiến payment sai**. Với configs lành tính có thể dùng optional, còn config/phân quyền bắt buộc nên fail-fast. Với dynamic refresh, kiểm tra những cấu hình nào an toàn cập nhật nóng; không thay payment timeout/rate limits trên toàn cụm mà không canary và rollback. [Nacos Config 2025.x advanced guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/).

### 11.4 Nacos failure và Kubernetes probes

Theo tài liệu Nacos 2025.x, **Nacos Config/Discovery health indicators mặc định bị tắt** và nếu bật sẽ ảnh hưởng **/actuator/health**. Nếu dùng endpoint đó làm **Kubernetes liveness probe**, Nacos mất kết nối tạm có thể đánh dấu hàng loạt Pods DOWN, ACK khởi động lại đồng loạt và biến outage nhỏ thành outage lớn.

~~~text
Recommended conceptual probes:
  /actuator/health/liveness
    - kiểm tra process có thể tiếp tục phục vụ
    - KHÔNG phụ thuộc Nacos/RDS network reachability

  /actuator/health/readiness
    - kiểm tra khả năng tiếp nhận traffic
    - thiết kế phụ thuộc phù hợp business và tránh restart loops

  separate dependency dashboard:
    - Nacos registry/client status
    - RDS connection pool health
    - HTTP downstream availability
~~~

**Readiness có thể phụ thuộc RDS nếu service hoàn toàn không thể phục vụ khi RDS mất**, nhưng phải kiểm tra tác động lên rolling updates và failure recovery. Liveness chỉ kiểm tra **sức sống process nội tại**, không mạng Nacos. [Nacos health-indicator caveat](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/).

## 12. Thiết kế deadline và timeout budgets

### 12.1 End-to-end deadline trước per-hop timeout

Nếu mục tiêu p99 user-facing là **1.000 ms**, phải để lại thời gian cho gateway, serialization, RDS commit và biến động mạng:

~~~text
Budget example:
  Ingress + auth                           80 ms
  Inventory + pricing (parallel)          160 ms
  Payment                                 350 ms
  RDS commit                              180 ms
  Safety buffer                           230 ms
  ---------------------------------------------
  Total                                  1000 ms
~~~

**Không đặt mỗi Feign call timeout 3 giây** trong khi outer API chỉ có 1 giây. Hãy dùng remaining deadline để hạn chế từng call và retries khi client/library hỗ trợ, tránh một retry bắt đầu khi đã hết thời hạn.

### 12.2 Các loại timeout

| Timeout | Ý nghĩa | Hậu quả khi thiếu |
| --- | --- | --- |
| **Connect timeout** | Thời hạn thiết lập TCP | Treo khi network/endpoint không phản hồi |
| **Read/response timeout** | Chờ downstream trả dữ liệu | HTTP threads chiếm lâu khi service chậm |
| **Connection acquisition timeout** | Chờ socket có sẵn trong pool | Pool backlog trước khi bắt đầu gọi |
| **Total request deadline** | Toàn business operation kể cả retries | Các hop kéo dài quá SLO |

OpenFeign config minh họa:

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventory-service:
            connectTimeout: 100
            readTimeout: 180
          payment-service:
            connectTimeout: 100
            readTimeout: 350
~~~

**Connect/readTimeout được nêu theo milliseconds** trong cấu hình OpenFeign điển hình, nhưng connection-pool wait và transport-specific timeout có thuộc tính riêng. Kiểm tra Spring Cloud OpenFeign version/client Apache HC5/OkHttp. [Spring Cloud OpenFeign docs](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html).

### 12.3 Ví dụ timeout không tương thích

~~~text
Gateway timeout:     1.0 second
Order Feign timeout: 3.0 seconds
Payment work time:   2.5 seconds

At 1.0s client receives 504.
Order continues waiting until 2.5s, payment may still commit.
Client retries, possibly creating a second charge attempt.
~~~

**Cancellation của HTTP client/gateway không đồng nghĩa huỷ remote payment transaction**. Luôn đối soát trạng thái ambiguous trước retry.

### 12.4 Metrics liên quan timeout

- Remaining deadline khi bắt đầu downstream call.
- Pool acquisition wait, DNS/connect/TLS/read duration.
- Server completion sau khi client đã timeout.
- Per-attempt duration, retries và cancellation.
- Số operations ở trạng thái **PAYMENT_RECONCILING** sau timeout.

## 13. Retry budgets, backoff, jitter và idempotency

### 13.1 Quy tắc retry

| Trường hợp | Retry tự động? | Lý do |
| --- | --- | --- |
| GET inventory và kết nối tạm bị reset | Có thể, rất ít lần | Idempotent read và transient error |
| HTTP 429 có Retry-After | Có thể trong deadline | Để downstream phục hồi |
| HTTP 503 do rollout ngắn | Có thể nếu budget còn | Failover/endpoint tạm lỗi |
| HTTP 400 validation | Không | Lỗi client/validation không tự biến mất |
| HTTP 401/403 | Không blind retry | Vấn đề auth/permission |
| POST capture payment timeout | **Không nếu không có idempotency key/status lookup** | Charge có thể đã commit |
| DB deadlock trên transaction idempotent | Có thể retry toàn transaction | Phải rollback và đảm bảo operationId không đổi |
| MQ consumer failure | Theo redelivery policy | Cần dedup, DLQ, version guard |

**Toàn bộ hệ thống chỉ nên có một retry budget rõ** cho một logical request, không để client, gateway và Feign mỗi nơi retry 3 lần tạo 27 attempts. Mỗi retry phải có **remaining deadline**, exponential backoff có jitter và bảo vệ downstream khỏi retry storm.

### 13.2 Backoff minh họa

~~~text
Attempt 1: immediately
Attempt 2: ~100 ms + jitter
Attempt 3: ~200 ms + jitter

Overall: maximum 2 retries (3 attempts)
Stop if remaining request deadline < minimum useful call timeout.
~~~

**Không retry mọi RuntimeException**; phân loại remote errors, business error và ambiguous outcome. Nếu Sentinel circuit đang OPEN, tiếp tục retry ngay cùng endpoint thường chỉ tăng reject counts và chi phí.

### 13.3 Feign retries không phải chức năng Sentinel

Sentinel kiểm soát **có cho một invocation đi qua hay không**, không tự cung cấp business retry policy. Spring Cloud OpenFeign có retry behavior khác Feign core và có thể thay đổi theo release/client. **Chọn một owner của retry** (HTTP client hoặc orchestration layer), ghi attempt trong ARMS spans và kiểm thử số calls thực tế.

### 13.4 Idempotency trong RDS

~~~sql
-- Schema lab: một logical payment operation chỉ ghi nhận một lần.
CREATE TABLE payment_operations_demo (
  operation_id VARCHAR(128) PRIMARY KEY,
  order_id VARCHAR(64) NOT NULL,
  status VARCHAR(32) NOT NULL,
  provider_transaction_id VARCHAR(128) NULL,
  updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
);

-- Một request retry giữ nguyên operation_id.
-- Trước khi gọi charge lại, kiểm tra status/transaction ID hiện có.
~~~

Nếu payment provider hỗ trợ idempotency key, dùng **cùng một key qua tất cả attempts**. Một HTTP timeout không chứng minh charge thất bại; đặt **PAYMENT_RECONCILING**, gọi status API hoặc thực hiện reconciliation.

### 13.5 Transactional Outbox

~~~mermaid
flowchart LR
  API["orders-api"] --> TX["RDS local transaction"]
  TX --> ORD["INSERT orders"]
  TX --> OUTBOX["INSERT outbox event"]
  OUTBOX --> RELAY["Outbox relay / CDC"]
  RELAY --> MQ["RocketMQ"]
  MQ --> NOTIF["notification worker"]
  MQ --> ANALYT["analytics worker"]
~~~

Nếu order đã commit mà RocketMQ tạm lỗi, relay có thể publish sau. **Outbox vẫn có thể publish duplicate** khi broker ACK bị mất; downstream consumer phải dùng eventId/unique constraint để bỏ qua lần xử lý trùng. Không thay RDS transaction bằng một lời hứa “Message successfully sent”.

## 14. Bulkhead: cách ly tài nguyên khi downstream chậm

Bulkhead giống khoang chống nước trên tàu: một dependency ngập requests không được chiếm toàn bộ resources của các chức năng khác.

### 14.1 Các mức cách ly

| Lớp | Ví dụ | Vì sao |
| --- | --- | --- |
| **Semaphore/concurrency limit** | 20 in-flight calls vào recommendations | Bảo vệ request threads/remote capacity |
| **Thread pool bulkhead** | Pool riêng cho partner API | Tách blocking I/O và queues |
| **HTTP connection pool** | Per-target max connections | Một host không dùng hết sockets |
| **Hikari pool** | MaxPoolSize + pending acquisition timeout | Bảo vệ RDS session quotas |
| **ACK resource isolation** | Deployments/node pools/quotas | Tách online API và offline jobs |
| **MQ queue/consumer cap** | Worker concurrency + DLQ | Hấp thụ spikes mà không fan-out vô hạn |

**Unbounded thread pool hoặc unbounded queue không phải bulkhead**: chúng dẫn tới memory pressure, GC, queue waiting và OOM. Bulkhead cần **bounded queue, rejection signal, metrics và fallback**.

### 14.2 Java semaphore cho dependency yếu

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class RecommendationGuard {
    private final Semaphore permits = new Semaphore(20, true);
    private final RecommendationClient client;

    public RecommendationGuard(RecommendationClient client) {
        this.client = client;
    }

    public String recommend(String sku) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(20, TimeUnit.MILLISECONDS);
            if (!acquired) return "RECOMMENDATION_UNAVAILABLE";
            return client.lookup(sku); // Must have HTTP timeouts.
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return "RECOMMENDATION_UNAVAILABLE";
        } finally {
            if (acquired) permits.release();
        }
    }

    interface RecommendationClient {
        String lookup(String sku);
    }
}
~~~

**Dùng fallback chỉ khi business cho phép.** Với payment, “không lấy được permit” không thể trở thành PAID. Concurrency limit=20 là lab; nếu có 10 Pods thì toàn cụm có thể cho tới 200 calls, cần global downstream quota/capacity calculation.

### 14.3 MSE isolation và Sentinel thread limit

MSE Enterprise có **isolation rules** giới hạn concurrent threads cho dependency/interface. Sentinel **FlowRule với grade THREAD** cũng có thể bảo vệ in-flight requests. Không lấy CPU thấp làm bằng chứng không nghẽn: blocking HTTP requests có thể chặn toàn bộ threads khi CPU vẫn thấp. [MSE isolation rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-isolation-rules-1).

## 15. Sentinel: flow control, circuit breaker và fallback

### 15.1 Các cơ chế Sentinel

| Cơ chế | Trigger | Hành động | Dùng khi |
| --- | --- | --- | --- |
| **Flow control QPS** | QPS vượt ngưỡng | Reject/throttling/warm-up tùy rule | Tải đột biến |
| **Flow control THREAD** | Concurrent threads vượt ngưỡng | Reject requests mới | Dependency chậm/hung |
| **Circuit breaker slow request ratio** | Tỉ lệ requests chậm vượt ngưỡng | OPEN, sau timeout thử HALF_OPEN | Dependency latency cao |
| **Circuit breaker error ratio** | Tỉ lệ exceptions vượt ngưỡng | OPEN → HALF_OPEN → CLOSED nếu hồi phục | Dependency lỗi liên tục |
| **Circuit breaker error count** | Số errors trong window vượt ngưỡng | OPEN | Burst lỗi tuyệt đối |
| **Hot parameter flow** | Một key quá nóng | Throttle theo parameter | Hot SKU/tenant |
| **System protection** | System metric vượt threshold | Bảo vệ node | Khi app/jvm áp lực |

Sentinel circuit breaking từ 1.8.0 có các chiến lược **slow request ratio, error ratio và error count**. Tài liệu [Sentinel Circuit Breaking](https://sentinelguard.io/en-us/docs/circuit-breaking.html) mô tả **CLOSED** theo dõi traffic, **OPEN** từ chối nhanh và **HALF_OPEN** thử vài requests để xác minh hồi phục. **Một request bị Sentinel BlockException không cùng ý nghĩa với business exception**; metrics cần tách reject do flow control với downstream failures.

### 15.2 FlowRule QPS lab

~~~java
import com.alibaba.csp.sentinel.RuleConstant;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;
import java.util.List;

public final class SentinelLabRules {
    public static void installFlowRule() {
        FlowRule rule = new FlowRule();
        rule.setResource("recommendations.lookup");
        rule.setGrade(RuleConstant.FLOW_GRADE_QPS);
        rule.setCount(30);
        FlowRuleManager.loadRules(List.of(rule));
    }
}
~~~

**QPS=30 áp trên resource tại process/instance theo runtime rule scope**, không tự là global quota cho cả cụm. Với 10 replicas, tổng QPS có thể cao hơn. Hãy chọn đúng chiều tác động **inbound endpoint vs outbound dependency**, chứ không chỉ đặt rule ở controller do tên giống nhau.

### 15.3 DegradeRule cho error ratio

~~~java
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRule;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRuleManager;
import com.alibaba.csp.sentinel.slots.block.degrade.circuitbreaker.CircuitBreakerStrategy;
import java.util.List;

public final class DependencyCircuitRules {
    public static void installLabRule() {
        DegradeRule rule = new DegradeRule("recommendations.lookup");
        rule.setGrade(CircuitBreakerStrategy.ERROR_RATIO.getType());
        rule.setCount(0.50);         // 50% exceptions threshold.
        rule.setMinRequestAmount(10); // Avoid breaker on too few samples.
        rule.setStatIntervalMs(10000);// 10-second sliding statistic window.
        rule.setTimeWindow(15);       // Open circuit for ~15 seconds.
        DegradeRuleManager.loadRules(List.of(rule));
    }
}
~~~

**Code là rule lab cho Sentinel 1.8.x**. 50% ratio/10 requests/15s không phải best-practice threshold toàn cục; chọn theo baseline, traffic volume và error budget. Khi có lỗi 429 do chính Sentinel block, cách metric/error classification sẽ ảnh hưởng open/close logic và dashboards; phải theo dõi rule counters và upstream outcome.

### 15.4 @SentinelResource với BlockHandler và Fallback

~~~java
import com.alibaba.csp.sentinel.annotation.SentinelResource;
import com.alibaba.csp.sentinel.slots.block.BlockException;
import org.springframework.stereotype.Service;

@Service
public class RecommendationService {
    private final RecommendationHttpClient client;

    public RecommendationService(RecommendationHttpClient client) {
        this.client = client;
    }

    @SentinelResource(
        value = "recommendations.lookup",
        blockHandler = "blocked",
        fallback = "failed")
    public String lookup(String sku) {
        return client.lookup(sku);
    }

    public String blocked(String sku, BlockException e) {
        return "RECOMMENDATION_UNAVAILABLE";
    }

    public String failed(String sku, Throwable e) {
        // Log dependency failure as degraded; do not silently call it success.
        return "RECOMMENDATION_UNAVAILABLE";
    }

    public interface RecommendationHttpClient {
        String lookup(String sku);
    }
}
~~~

**blockHandler** xử lý Sentinel rejection, **fallback** xử lý exceptions theo Sentinel annotation behavior; không gắn fallback lên controller với mọi lỗi business validation. Bảo đảm **Sentinel annotation AOP/aspect đã được kích hoạt qua starter/config phù hợp**, và **self-invocation** trong cùng Spring bean có thể bypass proxy. Phải test thực tế xem resource rule có được áp dụng.

### 15.5 Fallback không phải business success

Nếu recommendation-service lỗi, trả **danh sách trống hoặc recommendations unavailable** có thể chấp nhận khi giao dịch vẫn thành công. Nhưng nếu inventory-service không xác nhận stock, **không trả available=true**; nếu payment-provider timeout, **không trả CAPTURED**. Trên HTTP response/metrics, ghi **degraded=true, dependency_unavailable** để dashboard không báo success giả.

## 16. Rule persistence, Nacos và rollout policies

### 16.1 Dashboard rule tạm không đủ

Một rule Flow/Degrade do Sentinel Dashboard push local có thể **không tồn tại qua restart/redeploy** nếu không có durable rule store. Với nhiều replicas, mỗi instance còn có thể nhận rule ở thời điểm khác nhau. Đưa rules vào **Nacos datasource hoặc hệ thống policy được duyệt**, quản lý version, môi trường, review và rollback.

### 16.2 Ví dụ Nacos Sentinel datasource

~~~yaml
# Cần sentinel-datasource-nacos tương thích starter/BOM.
# Những endpoint/namespace/data-id là lab placeholders.
spring:
  cloud:
    sentinel:
      datasource:
        recommendation-flow:
          nacos:
            server-addr: NACOS_SERVER_ADDR_PLACEHOLDER
            namespace: NACOS_NAMESPACE_ID_PLACEHOLDER
            data-id: orders-sentinel-flow.json
            group-id: ORDERS_GOVERNANCE
            data-type: json
            rule-type: flow
        recommendation-degrade:
          nacos:
            server-addr: NACOS_SERVER_ADDR_PLACEHOLDER
            namespace: NACOS_NAMESPACE_ID_PLACEHOLDER
            data-id: orders-sentinel-degrade.json
            group-id: ORDERS_GOVERNANCE
            data-type: json
            rule-type: degrade
~~~

File rule JSON ví dụ:

~~~json
[
  {
    "resource": "recommendations.lookup",
    "grade": 1,
    "count": 30,
    "limitApp": "default"
  }
]
~~~

**Grade=1 ở rule Flow tương ứng QPS** cho Sentinel version theo BOM; không dùng grade giá trị này cho DegradeRule, vì enums khác. Source-of-truth nên là **Nacos config/data ID đã được CI kiểm soát**, không vừa sửa trực tiếp Dashboard vừa sửa Nacos mà không rõ cái nào thắng. Theo [SCA Sentinel advanced guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/advanced-guide/), datasources hỗ trợ flow, degrade, authority, system, param-flow và nhiều loại khác theo starter.

### 16.3 Rules cần canary

1. Định nghĩa policy trong Git/CI có environment và owner.
2. Mở metrics baseline p95/p99, error ratio và rejection rate.
3. Canopy/staging test ở 1–5% traffic, không push global ngay.
4. Theo dõi ảnh hưởng lên HTTP status codes, business success, retry counts và downstream load.
5. Kiểm tra các Pod có tải được cùng rule revision sau restart.
6. Nếu rejection/circuit open gây lỗi ngoài dự tính, rollback về data ID/version trước.
7. Audit ai thay rule và giờ thay, giữ change ticket.

### 16.4 Nguy cơ khi Sentinel datasource không tải được

Theo hướng dẫn SCA, **datasource load lỗi có thể không làm application startup fail**, chỉ ghi log. Điều này tạo rủi ro các Pod chạy **không có rule bảo vệ**. Trước production:

- Đo/publish **effective rule count/version** khi startup.
- Alert nếu effective policy missing hoặc khác policy expected.
- Đặt fallback safety rule/feature flag phù hợp; tránh tạo outage giả do rule config backend tạm mất.
- Test Nacos unavailable lúc Pod restart và lúc đang phục vụ traffic.
- Không đưa bí mật/credentials vào Nacos rule JSON không bảo vệ.

### 16.5 Khi dùng MSE thay Sentinel OSS

MSE Microservices Governance có **throttling, isolation, circuit breaker, hot parameter, tag routing, graceful start/shutdown và zone affinity** theo edition. Phải:

- Onboard app từ ECS/ACK theo [MSE governance instructions](https://www.alibabacloud.com/help/en/mse/user-guide/microservice-governance/).
- Xác nhận MSE application namespace (độc lập với Kubernetes namespace), region và governance instance.
- Cấu hình circuit breaker trên **weak dependency** mà business có thể chịu unavailable; với hard dependency, fail fast hoặc có business fallback rõ.
- Không để MSE agent và OSS Sentinel Feign integration **cùng tranh quyền can thiệp** vào OpenFeign khi tài liệu cảnh báo không tương thích.
- Test graceful shutdown, retries, rules và memory overhead trước khi bật toàn production.

## 17. OpenFeign fallback: giữ hợp đồng nghiệp vụ trung thực

### 17.1 Fallback chỉ áp dụng với dependency yếu

Ví dụ recommendations-service dùng để gợi ý sản phẩm. Khi service này lỗi, orders-api vẫn có thể hiển thị giỏ hàng và thanh toán; response nên có **degraded flag** để client không hiểu là “không có sản phẩm phù hợp” do thuật toán.

~~~java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@FeignClient(
    name = "recommendations-service",
    fallback = RecommendationsFallback.class)
public interface RecommendationsClient {
    @GetMapping("/internal/recommendations")
    RecommendationResponse lookup(@RequestParam("sku") String sku);
}

record RecommendationResponse(
    java.util.List<String> productIds,
    boolean degraded,
    String reason) {}
~~~

~~~java
import java.util.List;
import org.springframework.stereotype.Component;

@Component
public class RecommendationsFallback implements RecommendationsClient {
    @Override
    public RecommendationResponse lookup(String sku) {
        return new RecommendationResponse(
            List.of(), true, "RECOMMENDATIONS_UNAVAILABLE");
    }
}
~~~

**Điều kiện:** cần starter OpenFeign/Sentinel tương thích và cấu hình **feign.sentinel.enabled=true** trên nhánh OSS Sentinel. Không phải mọi lỗi Feign đều kích hoạt fallback như mong muốn trong mọi SDK/version; kiểm thử thực tế bằng failed connection, 5xx, 429 và latency. Nếu dùng MSE, xem cơ chế graceful degradation do MSE quản lý thay vì chỉ copy annotation Feign. [SCA Sentinel Feign integration](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/advanced-guide/).

### 17.2 Fallback Factory để biết nguyên nhân

Trong ứng dụng thực cần phân biệt **throttled, breaker open, network timeout, 404 và server 500**. Feign FallbackFactory có thể quan sát Throwable:

~~~java
// Pseudocode interface/implementation: package và registration
// phải kiểm tra theo SCA + Feign version đang sử dụng.
class RecommendationsFallbackFactory
    implements org.springframework.cloud.openfeign.FallbackFactory<RecommendationsClient> {

    @Override
    public RecommendationsClient create(Throwable cause) {
        String reason = classify(cause);
        return sku -> new RecommendationResponse(
            java.util.List.of(), true, reason);
    }

    private String classify(Throwable cause) {
        // Map BlockException, RetryableException, timeout, HTTP 5xx...
        // Không đưa stack trace thô vào HTTP response.
        return "RECOMMENDATIONS_DEGRADED";
    }
}
~~~

**Điểm cần sửa khi áp dụng:** đăng ký factory như Spring Bean, cập nhật @FeignClient dùng fallbackFactory thay vì fallback, và kiểm tra class/interface đúng với thư viện thực tế. Đây không phải đoạn có thể biên dịch độc lập vì phần method/class API có thể khác ở Feign adapter. Metric phải phân biệt **fallback invocation rate** khỏi success rate; nếu 90% response là degraded, API có HTTP 200 cũng vẫn bị ảnh hưởng chất lượng.

### 17.3 Hard dependency phải fail closed

| Dependency | Fallback được chấp nhận | Fallback nguy hiểm |
| --- | --- | --- |
| Recommendations | Trả danh sách trống với degraded marker | Tự động lấy catalog lỗi thời không TTL |
| Tax calculation | Chỉ cache nếu hợp đồng/pháp lý cho phép | Tự gán thuế = 0 |
| Inventory | Có thể trả PENDING_STOCK_CHECK | Trả stockAvailable=true khi chưa xác minh |
| Pricing | Có thể hiển thị “không tính được giá” | Trả giá cũ mà không có xác nhận |
| Payment | PAYMENT_RECONCILING | Trả PAID khi PSP không phản hồi |
| Email notification | Ghi outbox, gửi lại sau | Block thanh toán vô hạn vì SMTP |

**Fallback là một business policy**, không phải cách chỉ để giảm 5xx trên dashboard.

## 18. Circuit breaker và ranh giới recovery

### 18.1 Ba trạng thái

~~~mermaid
stateDiagram-v2
  [*] --> CLOSED
  CLOSED --> OPEN: error/slow ratio exceeds threshold
  OPEN --> HALF_OPEN: cooldown elapsed
  HALF_OPEN --> CLOSED: probe succeeds
  HALF_OPEN --> OPEN: probe fails
~~~

**CLOSED:** calls được phép, thống kê latency/errors. **OPEN:** từ chối nhanh, giảm áp lực dependency. **HALF_OPEN:** thử một lượng probe để xác minh hồi phục. Nếu sử dụng MSE, nhìn thêm các rule revisions, số requests bị chặn và nguyên nhân mở breaker trong governance console.

### 18.2 Có nên mở circuit cho mọi dependency?

Không. MSE docs khuyến nghị circuit-breaking cho **weak dependencies** mà app có thể chấp nhận tạm unavailable. Với hard dependency, có thể vẫn dùng fail-fast/limited concurrency nhưng cần **trả tình trạng lỗi nghiệp vụ rõ**; một breaker OPEN không được thay câu trả lời “payment chưa được xác minh” thành “đã thanh toán”.

### 18.3 Breaker phạm vi nào?

| Scope | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Toàn dependency payment-service | Bảo vệ sớm khi toàn service gặp sự cố | Một instance xấu làm tất cả bị block |
| Theo instance/AZ | Cô lập instance hoặc zone lỗi | Nhiều rules/metrics, cardinality cao |
| Theo API method | Giữ endpoints khỏe vẫn hoạt động | Nhiều resource names/ownership |
| Theo tenant/parameter | Bảo vệ khỏi hot users | Quota fairness, high cardinality |

Thực tế MSE/Sentinel rules chỉ có các kiểu granularity được sản phẩm và edition hỗ trợ; **không suy rằng mọi bảng scope đều là một dropdown có sẵn**. Thiết kế theo resource mapping thật, API tagging và topology.

### 18.4 Recovery tránh stampede

Sau khi cooldown hết, không cho tất cả 10.000 waiting requests tràn xuống dependency ngay. Dùng **half-open probes có giới hạn**, admission control, exponential backoff và warm-up. Nếu PSP phản hồi một probe OK nhưng RDS connection pool vẫn 100%, circuit có thể flap OPEN/CLOSED; thêm **hysteresis, minimum request count và monitoring**.

### 18.5 Breaker và timeouts có thứ tự

~~~text
Request arrives
  → authentication and route validation
  → rate limit
  → bulkhead admission
  → circuit state check
  → send HTTP with deadline/connect/read timeout
  → classify result and update breaker statistics
  → business fallback or explicit failure
~~~

Thứ tự thực thi bên trong framework có thể khác; phải dùng traces và rule events kiểm thử, không coi sơ đồ khái niệm là chính xác thứ tự interceptors ở mọi SCA/Sentinel/MSE version.

## 19. Bảo vệ ở Gateway và ở phía client

### 19.1 Vì sao cần hai lớp

**Ingress rate limiting** tại API Gateway/MSE/Gateway bảo vệ order-service trước traffic từ client; **egress/concurrency protection** tại orders-api bảo vệ payment-service và RDS khỏi quá nhiều calls. Chỉ có rate limit ở Gateway vẫn không hạn chế một request có thể tạo **10 downstream calls** do fan-out/retries.

~~~mermaid
flowchart LR
  USERS["Public clients"] --> GWL["API Gateway / MSE ingress limit"]
  GWL --> APP["orders-api"]
  APP --> BHEAD["Per-dependency bulkhead"]
  BHEAD --> CB["Circuit breaker"]
  CB --> PAY["payment-service"]
  APP --> RDS["RDS"]
~~~

### 19.2 Chọn HTTP status đúng

| Tình huống | Status gợi ý | Điều kiện |
| --- | --- | --- |
| User vượt public API quota | **429 Too Many Requests** | Có retry guidance nếu phù hợp |
| Service không sẵn sàng tạm thời | **503 Service Unavailable** | Không tuyên bố business completed |
| Upstream timeout từ gateway | **504 Gateway Timeout** | Response từ gateway; status thực tùy gateway |
| Business validation thất bại | **400/422** tùy API contract | Không retry như lỗi infrastructure |
| Inventory thiếu hàng | **409/422** theo contract | Business rejection, không trả 503 |
| Payment result chưa rõ | **202 + status=PENDING/RECONCILING** nếu API thiết kế async | Không báo PAID giả |

**Một Sentinel BlockException có thể được map 429 hoặc custom response** theo Servlet/Gateway adapter config. Phải thống nhất với API Gateway và SDK clients để không tạo retry tự động sai trên 429/503.

### 19.3 Rate limit theo user hay theo instance

Inbound API có thể cần per-user/per-tenant fairness; Sentinel QPS rule mặc định là **per resource và theo process/instance**, không tự giải quyết distributed global quotas. Nếu bảo vệ payment provider có **global 300 TPS** thì 10 Pods mỗi Pod 300 TPS là sai. Dùng **distributed quota enforcement** được hỗ trợ ở gateway/MSE hoặc shared limiter có outage behavior và consistency policy được thiết kế.

### 19.4 Graceful start/shutdown

Trong rollout ACK:

1. Instance mới chưa warm cache/JIT/DB pool có thể chậm, nên **graceful start** giới hạn traffic sớm.
2. Khi SIGTERM, mark **readiness false** trước khi Pod bị dừng; route mới không đổ vào instance đang drain.
3. Đợi xử lý các requests đang chạy, đóng MQ consumers và hoàn tất ACK khi business commit.
4. Tránh double registration trong Nacos dẫn traffic tới Pod cũ/new không đúng phase.
5. Monitor time-to-ready, in-flight count, 5xx và stale Nacos endpoints.

MSE có các tính năng **graceful start/shutdown và zone affinity** cho Spring Cloud/Dubbo theo edition. Test khi Nacos không liên lạc được để tránh cả cụm restart/re-register cùng lúc. [MSE traffic governance](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-governance/).

## 20. RDS, cache và các shared-fate dependencies

### 20.1 RDS không hiện đỏ trong topology vẫn có thể là bottleneck

Một đơn hàng bị chậm vì **Hikari pending connections** trước khi truy vấn JDBC. Database spans có thể ngắn khi đã lấy connection, nhưng thời gian **pool wait** nằm ở client application. Cần đo:

- Hikari **active/idle/pending**, connection acquisition timeout.
- RDS **CPU, connections/max, IOPS, lock waits, slow SQL, transaction duration**.
- Java blocked threads, GC pause, stalled futures.
- Pool size tổng của tất cả Pods, không chỉ một Pod.

~~~text
10 Pods × max Hikari pool size 40 = 400 possible DB sessions.
RDS max allowed for application = 300.
Already oversized even before batch jobs, failover or admin sessions.
~~~

Số trên là **ví dụ**, không phải cấu hình RDS mặc định. Đặt pool per replica dựa trên capacity DB, peak requests, query latency và safety reserve. **Thêm Pods có thể làm cạn DB pool nhanh hơn**.

### 20.2 Cache failure và cache stampede

Nếu Tair/Redis hết kết nối, tất cả requests có thể fallback **đọc RDS trực tiếp**, làm RDS sập dù cache outage ban đầu nhỏ:

~~~mermaid
flowchart LR
  CACHE["Tair cache unavailable"] --> MISS["All requests miss cache"]
  MISS --> DB["RDS overload"]
  DB --> API["API 5xx / timeout"]
  API --> RETRY["Clients retry"]
  RETRY --> DB
~~~

Giải pháp có kiểm soát:

- **Bounded DB fallback** và per-key request coalescing.
- Stale-while-revalidate cho dữ liệu **không nhạy về correctness**, có TTL và labeling.
- Không dùng stale inventory stock hoặc payment status làm final truth.
- Rate limit cache misses và monitor RDS failover readiness.
- TTL jitter tránh hàng nghìn keys hết hạn cùng lúc.

### 20.3 Nacos cũng là shared dependency

Nacos registry/config nên được đặt HA theo edition, có endpoint/VPC đúng, bảo vệ credential và config namespaces. Nhưng application nên có **local cached service registry** hoặc startup policy phù hợp theo SDK, không tự hứa “Nacos mất thì mọi request vẫn thành công” vì điều đó phụ thuộc cache, TTL và long-lived connections. **Không làm Nacos liveness check thành trigger restart mọi Pod**.

### 20.4 Seata không thay chiến lược resilience

Seata phân phối transaction coordination cho những modes/scenarios được hỗ trợ, nhưng **không làm remote HTTP API hoặc email thành một RDS ACID transaction**. Với Seata:

- Giám sát coordinator/TM/RM connectivity và distributed transaction timeout.
- Tránh global transaction bao quanh HTTP calls chậm làm lock kéo dài.
- Tính failure/rollback compensation và RDS connection impact.
- Không retry một distributed transaction non-idempotent không giới hạn.

Với payment/provider ngoài, **Saga + idempotency/reconciliation** thường là cách giải thích đúng hơn “rollback toàn bộ” khi callback/mạng thất bại.

## 21. Chuyển dependency yếu sang bất đồng bộ qua RocketMQ

### 21.1 Đồng bộ để quyết định, bất đồng bộ để thông báo

~~~text
User submits order
  → Validate business rules
  → Reserve inventory
  → Verify/capture payment
  → Commit RDS order + outbox
  → Return business outcome

Outbox relay → RocketMQ
  → Email notification consumer
  → Search index consumer
  → Analytics consumer
~~~

**Không block POST /orders chờ email gửi xong.** Nhưng cũng không đẩy bước payment correctness sang async rồi trả PAID ngay. Những bước nghiệp vụ cần hoàn thành trước khi xác nhận order vẫn là hard dependencies.

### 21.2 MQ giảm coupling nhưng đổi failure mode

| HTTP đồng bộ | RocketMQ bất đồng bộ |
| --- | --- |
| Downstream chậm → caller chờ | Downstream chậm → consumer lag/backlog tăng |
| Timeout trực tiếp | Retry, DLQ, message retention |
| Error xảy ra ngay tại request | Error có thể xuất hiện sau khi API đã trả 202/200 |
| Transaction boundary rõ trong caller | Cần outbox, idempotent consumer, replay |
| Dễ trace parent-child | Cần propagate trace context/eventId qua message |

MQ không làm mất lỗi; nó **đổi thời điểm và nơi lỗi được xử lý**. Phải đo **oldest pending outbox, producer failures, queue lag, retry attempts, DLQ, business eventual-consistency delay**.

### 21.3 Idempotent consumer

~~~sql
-- MySQL lab, unique key chống duplicate.
CREATE TABLE consumed_events_demo (
  consumer_name VARCHAR(64) NOT NULL,
  event_id VARCHAR(128) NOT NULL,
  processed_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (consumer_name, event_id)
);
~~~

Transaction consumer cần **check/insert unique eventId cùng với side effect**. Nếu commit DB thành công nhưng ACK RocketMQ mất, broker redeliver; duplicate phải được ACK an toàn mà không gửi lại SMS hoặc cập nhật tiền lần hai.

### 21.4 Ordering và DLQ

Các sự kiện cùng order cần một **MessageGroup** (RocketMQ 5.x) hoặc routing key/partition phù hợp. **Poison message** làm một group kẹt hoặc khi hết retries đi DLQ; event phiên bản sau không được ghi đè state khi thiếu predecessor. Kết hợp **aggregateVersion**, gap detection và runbook replay có kiểm soát.

### 21.5 MQ producer backpressure

Nếu downstream consumers chậm, không tăng producer QPS vô hạn để đẩy thông báo càng nhanh; outbox backlog có thể tăng nhưng phải có **retention, batch size, producer rate control và priority**. Khi queue/topic đầy hoặc message retention gần hết, cần alert, không trả business state COMPLETED cho bước hậu xử lý bắt buộc mà chưa có durable handoff.

## 22. Nacos outage, rollout và readiness trên ACK

### 22.1 Sự cố registry gây lan rộng như thế nào?

~~~mermaid
flowchart TD
  N["Nacos connectivity jitter"] --> H["Nacos health indicator DOWN"]
  H --> L["Kubernetes liveness mistakenly tied to /actuator/health"]
  L --> RESTART["Hundreds of Pods restart"]
  RESTART --> REG["Re-register + cold JVM/DB pool"]
  REG --> LOAD["Nacos/RDS traffic spike"]
  LOAD --> N
~~~

**Root cause** ban đầu có thể chỉ là jitter 3 giây giữa ACK và Nacos, nhưng cấu hình liveness sai làm số Pods restart tăng đột biến. Đây là ví dụ mạnh về **control-plane dependency làm lỗi lan sang data plane** do policy sai, không phải vì Nacos luôn là dịch vụ yếu.

### 22.2 Readiness và liveness khác nhau

| Probe | Mục đích | Điều không nên làm |
| --- | --- | --- |
| **startupProbe** | Cho app khởi động chậm/JIT/cache warm-up có thời gian | Restart Pod vì startup bình thường mất lâu |
| **livenessProbe** | Xác minh process chưa deadlock/hỏng nội tại | Gọi Nacos/RDS/PSP để quyết định restart |
| **readinessProbe** | Xác minh Pod đủ sẵn sàng nhận traffic | Dùng trạng thái một soft dependency để xóa mọi Pod khỏi LB |

Mặc định Boot Actuator có thể cung cấp **/actuator/health/liveness** và **/actuator/health/readiness** khi bật probes. Điểm mấu chốt là **các HealthIndicators thực sự được đưa vào probe nào**. Không gắn mọi health contributor vào liveness chỉ vì tiện.

### 22.3 Deployment probe fragment

~~~yaml
# Một phần manifest ACK lab, không phải Deployment hoàn chỉnh.
spec:
  template:
    spec:
      containers:
        - name: orders-api
          image: YOUR_PRIVATE_REGISTRY/orders-api:LAB_VERSION
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 5
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
~~~

Các thresholds là **lab placeholders**, phải cân với thời gian startup, GC, CPU throttling, termination grace và SLO. Nếu app chạy port quản trị riêng, cấu hình probe port đúng. **Health endpoints không được public qua ALB** chỉ vì Kubelet cần truy cập từ node.

### 22.4 Lỗi update config Nacos

- Rule Nacos thiếu/JSON sai: Sentinel datasource có thể log error nhưng app vẫn chạy với rule cũ/trống.
- Đổi namespace/group/data ID nhầm khiến app không thấy config.
- Config refresh làm số retries/connection timeout đổi đồng loạt.
- Authentication/permissions Nacos bị rotate khiến registrations bị stale.

Runbook: xác minh **Data ID, group, namespace, revision, credentials, client logs, effective config**, rồi rollout/rollback từng service. Không restart hàng loạt trước khi hiểu Nacos outage scope.

## 23. VPC, AZ và service discovery khi lỗi mạng

### 23.1 Phân biệt lỗi tầng mạng và tầng ứng dụng

| Dấu hiệu | Nghi ngờ | Evidence |
| --- | --- | --- |
| UnknownHostException | DNS/CoreDNS, domain/registry | DNS metrics, client logs |
| ConnectException refused | Không có listener/Pod terminating | Endpoints, target port, registry stale |
| Connect timeout | SG/ACL/route/NAT/SYN dropped | VPC routing, connection metrics |
| Read timeout | Service xử lý chậm, pool wait, GC | Server traces/JVM/RDS |
| TLS handshake failed | Cert/CA/SNI mismatch | TLS error logs, certificate validity |
| 502/503 từ LB | Healthy backend thiếu/target lỗi | ALB target health, ACK readiness |
| Errors chỉ tại AZ-A | AZ-local networking/node/provider issue | Zone labels, network metrics, replica placement |
| Errors sau rollout | Image version/config change | Deployment revision, canary metrics |

**Không mở 0.0.0.0/0 security group** hoặc cấp AdministratorAccess chỉ để “test network”. Dùng destination/port/path chính xác, read-only observability và change approval.

### 23.2 Zone affinity và fault domain

MSE có zone-aware routing để ưu tiên provider cùng AZ khi có thể. Điều này giảm cross-AZ latency/cost nhưng có nguy cơ **AZ-A được ưu tiên dù chỉ còn một unhealthy instance**, nếu health/routing không đúng. Kết hợp **readiness, health data, outlier ejection/failed-zone failover** theo support của load balancer/MSE, và thử một AZ không khả dụng trong lab.

### 23.3 Dấu hiệu shared NAT exhaustion

Nhiều microservices truy cập payment PSP qua một NAT Gateway/EIP chung, có thể xuất hiện **SNAT port exhaustion** hoặc external route throttling. Đây là shared-fate dependency không phải cạnh trực tiếp trong Java topology. Cần xem NAT metrics, connections, failed SYN và network paths; **không tăng retries** khi NAT không thể thiết lập socket.

### 23.4 Deployment version và canary

Trước khi rollout resilience rule:

1. Tag application deployment version và zone trong traces/metrics.
2. Chạy staging load/fault tests, kiểm tra rule dynamic updates.
3. Canary 1–5% traffic theo policy/edition, theo dõi business correctness.
4. Nếu p99/rejection rate tăng hoặc new version phá trace propagation, rollback cả code và config revision.
5. Không đồng thời thay Nacos config, Sentinel rules và deployment image nếu cần xác định nguyên nhân.

## 24. Runbook điều tra cascading failures

### 24.1 Quy trình tám bước

~~~text
1. Xác định symptom đầu-cuối:
   API route, 5xx %, business failure %, p99, start time
               ↓
2. Mở ARMS topology + error/slow traces cùng time range
               ↓
3. Tìm dependency span tăng latency/errors đầu tiên
               ↓
4. Đối chiếu server-side metrics (JVM/RDS/MQ/network)
               ↓
5. Kiểm tra retry amplification, pool wait, breaker/rule events
               ↓
6. Contain: rate-limit / bulkhead / safe fallback / rollback release
               ↓
7. Confirm business correctness + recovery (RDS/outbox/DLQ)
               ↓
8. Close incident: timeline, root cause, prevention, cost, owners
~~~

**Không coi gateway 504 là root cause chỉ vì nó là lỗi user nhìn thấy.** Nó có thể là symptom cuối của payment timeouts, RDS locks hoặc retries trùng nhau.

### 24.2 Triệu chứng và điều tra

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Order p99 tăng đột ngột | Payment/DB span chậm | Trace critical path + downstream metrics |
| 503 hàng loạt sau Nacos jitter | Liveness gắn Nacos | Tách liveness, dừng restart storm, xem health indicators |
| 429 tăng sau thêm Sentinel | FlowRule quá chặt hoặc QPS tăng | Effective policy, per-instance vs global QPS |
| Circuit OPEN liên tục | Downstream errors, threshold sai, probe fail | Rule stats, recovery timeline, business fallback |
| RDS connections maxed | Too many Pods × Hikari pool, slow SQL | Connection math, lock/pool telemetry |
| Feign RequestTimeout | Pool wait/read timeout, network | Client/server traces, connection settings |
| MQ consumer lag tăng | Downstream capacity thấp, poison message | Queue lag/retry/DLQ, worker saturation |
| ARMS topology thiếu service | No traffic, no agent, sampling | Agent startup/labels, network, instrumented clients |
| ARMS app No Data sau deploy | Agent error, renamed app, egress | ack-onepilot/javaagent logs, app identity |
| App OOM sau bật debug logs | Log queue/memory overhead | Heap, SLS ingest, reduce log payload |
| Readiness tất cả Pods false | Hard dependency/health config | Probe endpoints, rollout, downstream availability |
| HPA scale-out không giúp | DB/NAT/shared bottleneck | Resource saturation, retry amplification |
| Payment duplicate | Retry after ambiguous outcome | Operation ledger, PSP query/status, compensate |

### 24.3 Lệnh kiểm tra read-only trong ACK lab

~~~bash
# Chỉ trên namespace lab và người có quyền quan sát.
kubectl -n orders-lab get deploy,pods,services,endpointslices
kubectl -n orders-lab describe deployment orders-api
kubectl -n orders-lab get events --sort-by=.metadata.creationTimestamp
kubectl -n orders-lab top pods
kubectl -n orders-lab logs deployment/orders-api --tail=100

# Nếu có pod name cụ thể, xem logs của pod lab.
kubectl -n orders-lab describe pod YOUR_ORDERS_POD
~~~

**Lệnh chỉ để xem**, không scale/delete/patch production. Các log có thể chứa token hoặc PII nếu ứng dụng log sai; không gửi nguyên bản qua ticket. Dùng RBAC read-only thay cho cluster-admin.

### 24.4 Tách root cause khỏi hậu quả

~~~text
Incident timeline illustration:
  09:00:01 PSP latency climbs to 2.5 seconds
  09:00:03 Order Feign in-flight increases
  09:00:05 Gateway starts returning 504
  09:00:06 Mobile clients retry 3x
  09:00:08 RDS pool wait begins
  09:00:10 Healthy inventory requests see 5xx

Likely root: PSP latency incident.
Amplifiers: no deadline, unbounded retries, shared pool.
Symptoms: gateway 504, inventory 5xx, RDS wait.
~~~

Giải pháp không chỉ là tăng Gateway timeout. Cần **per-hop deadlines, bounded retries, concurrency isolation, payment idempotency, breaker/circuit rules và PSP incident handling**.

## 25. Lab A — Quan sát dependency và critical path

**Mục tiêu:** nối ba Spring Boot services trên ACK/ECS lab, tạo một request có 2–3 downstream calls và thấy topology/traces trong ARMS. Dữ liệu order là giả, không gọi payment provider thật.

### 25.1 Kiến trúc lab

~~~mermaid
flowchart TD
  G["ALB or localhost ingress"] --> O["orders-api"]
  O --> I["inventory-service"]
  O --> P["payment-simulator"]
  O --> R["RDS MySQL lab"]
  O -. "ARMS spans" .-> A["ARMS Trace Explorer"]
  I -. "ARMS spans" .-> A
  P -. "ARMS spans" .-> A
~~~

**Chuẩn bị:** cùng VPC, security groups least privilege, Nacos discovery đã hoạt động, các services có unique spring.application.name, versions tương thích, ARMS agents trên cả ba, monitoring RAM và budget được duyệt.

### 25.2 Tiến trình thực hành

1. Deploy inventory-service và payment-simulator trong namespace lab.
2. Deploy orders-api với OpenFeign clients và các timeout ban đầu an toàn.
3. Tạo 10–100 synthetic requests tới POST /orders-lab, trả fake orderId và không dùng production data.
4. Trong ARMS mở Application Topology, xác nhận **orders → inventory → payment-simulator** (các cạnh thực theo call implementation).
5. Chọn trace slowest hoặc trace cụ thể từ response header/log.
6. Phân tích các client/server spans, xem tổng duration và critical path.
7. Trong SLS tìm traceId, đối chiếu logs một request qua ba services.
8. Ghi baseline p50/p95/p99, HTTP 5xx, JVM threads, RDS pool và retry attempts.

### 25.3 Bảng chấm PASS

| Kiểm tra | PASS khi |
| --- | --- |
| Topology | Mọi dependency thực được trace thấy hoặc ghi rõ vì sao thiếu |
| Trace propagation | Cùng traceId qua Gateway/Feign/HTTP server |
| Duration | Identified slowest span và critical path có bằng chứng |
| Metrics | Rate/errors/p95/p99 cùng time range |
| Logs | SLS tìm được event theo traceId, không có credentials |
| Business | Fake order status đúng, không duplicate |

### 25.4 Tình huống topology không thấy payment-simulator

Hãy xem service đã nhận traffic chưa, agent đã chạy đúng deployment chưa, application name có bị gộp với inventory không, client HTTP có hỗ trợ instrumentation không, SDK có propagate traceparent không và sampling có bỏ sót trace không. **Đừng thêm một cạnh thủ công vào sơ đồ để coi lab PASS**.

## 26. Lab B — Gây chậm downstream và chặn lỗi dây chuyền

**Mục tiêu:** đo số requests in-flight và p99 khi một dependency chậm, rồi bổ sung **timeout, concurrency isolation, rate limit và circuit breaker** để thấy sự khác biệt. Chỉ dùng **payment-simulator**; tuyệt đối không inject lỗi vào nhà cung cấp thanh toán hoặc RDS production.

### 26.1 Endpoint mô phỏng độ trễ, chỉ bật ở môi trường lab

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/_lab")
public class SimulatedPaymentController {
    private final boolean enabled;

    public SimulatedPaymentController(
            @Value("#{environment.acceptsProfiles('lab')}") boolean enabled) {
        this.enabled = enabled;
    }

    @GetMapping("/payment")
    public String charge(@RequestParam(defaultValue = "0") long delayMs,
                         @RequestParam(defaultValue = "false") boolean fail)
            throws InterruptedException {
        if (!enabled) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        if (delayMs < 0 || delayMs > 3000) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        Thread.sleep(delayMs);
        if (fail) {
            throw new ResponseStatusException(
                HttpStatus.SERVICE_UNAVAILABLE, "simulated failure");
        }
        return "LAB_PAYMENT_ONLY";
    }
}
~~~

**Không triển khai endpoint này ở public production.** Bảo vệ bằng Spring profile, private routing, IAM/auth và network policy; có thể dùng một test stub bên ngoài thay vì code injection. Endpoint trả string giả **không xác nhận tiền thật đã được trừ**.

### 26.2 Bốn vòng thử nghiệm

| Vòng | Chế độ | Quan sát |
| --- | --- | --- |
| **Baseline** | delay=40ms, fail=false | p99/throughput bình thường |
| **Suy giảm** | delay=1500ms, fail=false | In-flight/pool wait và gateway timeout tăng |
| **Có timeout + bulkhead** | Feign readTimeout nhỏ hơn SLO, concurrency cap | Tail latency được chặn, có 503/degraded signal rõ |
| **Có circuit breaker** | Thêm lỗi 5xx có kiểm soát đủ minimum samples | OPEN giảm calls vào dependency, sau cooldown HALF_OPEN probe |

Chạy tải tăng dần **5 → 20 → 50 requests/giây** hoặc mức nhỏ hơn nếu lab resource hạn chế; tuyệt đối không chạy load test từ tài khoản công khai tới production ALB. Ghi chính xác load duration, vùng và num replicas để so sánh.

### 26.3 Metrics trước/sau

~~~text
Expected qualitative evidence:
  Without controls:
    payment latency ↑
    orders in-flight ↑
    requests waiting ↑
    gateway 504 ↑
    retries ↑

  With controlled fail-fast:
    payment outbound attempts ↓
    orders thread saturation ↓
    latency tail bounded
    explicit degraded / 503 responses may ↑
    healthy unrelated API routes stay available
~~~

**Số 503 có thể tăng sau fail-fast nhưng đây không phải regression nếu trước đó client phải chờ 10 giây rồi nhận timeout**, miễn là business response chính xác và recovery đạt SLO. Không dùng số lượng HTTP 200 như metric duy nhất.

### 26.4 Negative test

- Cùng lúc truy cập một endpoint **không dùng payment**; nó phải tiếp tục hoạt động trong bounded latency.
- Đưa vào error code business invalid payment; circuit/retry policy không được tự biến thành 3 calls.
- Khi breaker HALF_OPEN, chỉ probes cần thiết được thử, không stampede.
- Nếu fallback recommendations, response có **degraded=true** và metric fallback.
- Nếu payment call timeout, response phải ở trạng thái **RECONCILING/PENDING** theo hợp đồng, không PAID giả.

### 26.5 Kiểm soát rollback

Kết thúc lab, tắt fault mode, kiểm tra breakers trở về CLOSED và service p99/error trở lại baseline. Thu hồi rule quá chặt trong Nacos/MSE, không chỉ restart Pods để “xóa sự cố”. Ghi before/after với trace IDs, rule revisions và config.

## 27. Lab C — Nacos outage và Kubernetes health probes

**Mục tiêu:** minh họa cách probes có thể nhân rộng outage, không thực sự tắt managed Nacos dùng chung.

### 27.1 Chuẩn bị

- Dùng namespace **orders-lab** và Nacos test endpoint/mock adapter do đội lab sở hữu.
- Bật **Nacos Config/Discovery health indicators** trên một deployment lab nếu điều kiện cho phép.
- Xác nhận liveness/readiness hiện tại, replica count, Nacos client reconnect policies.
- Kết nối ARMS/ACK events để xem restart counts và customer-facing latency.

### 27.2 Kịch bản A: probe sai

~~~text
Bad:
  Kubernetes liveness path = /actuator/health
  /actuator/health includes Nacos network check
  Nacos test endpoint temporarily fails
  Probe returns DOWN
  Kubernetes restarts healthy Java process
~~~

**Không làm lỗi thật mạng Nacos production**. Có thể tạo một fake test health indicator chỉ cho namespace lab hoặc dùng network fault injection được phê duyệt trong vSwitch lab.

### 27.3 Kịch bản B: probe đúng

~~~text
Better:
  liveness path = /actuator/health/liveness
  readiness path = /actuator/health/readiness
  Nacos remote health monitored separately
  service discovery failure alerts owner
  healthy Java processes do not restart for short registry jitter
~~~

### 27.4 Điều kiện PASS

| Kiểm tra | PASS khi |
| --- | --- |
| Liveness | Không fail chỉ do Nacos test endpoint mất kết nối |
| Pod restarts | Không có restart storm khi discovery test outage |
| Registry | Cảnh báo Nacos client disconnected/stale registration |
| Request behavior | Services sử dụng cached registry theo khả năng SDK được xác minh |
| Recovery | Khi Nacos trở lại, registrations và traffic tự hồi phục hoặc có runbook |
| Security | Health test không mở anonymous access ra Internet |

### 27.5 Bài học chính

**Các probes không thay dependency monitoring.** Liveness phục vụ process health, readiness phục vụ traffic readiness, ARMS/MSE/Nacos diagnostics phục vụ phát hiện downstream/control plane availability. Đừng đặt một flag “Nacos connected?” duy nhất để điều khiển cả ba mục tiêu.

## 28. Lab D — RDS saturation, cache outage và MQ backlog

**Mục tiêu:** minh họa ba shared dependencies có failure propagation khác nhau.

### 28.1 RDS connection budget

1. Xem RDS max connections và peak sessions của database lab.
2. Ghi số ACK replicas và Hikari maxPoolSize của orders/inventory/payments.
3. Tính **sum of potential max sessions**; để reserve cho admin, replication, monitoring.
4. Tạo synthetic requests có SQL latency nhẹ trên bảng giả; tăng concurrency có kiểm soát.
5. Đo Hikari active/pending/acquisition timeout, RDS CPU/IOPS/locks và p99.
6. Giảm concurrency/pool size hợp lý, thử circuit/bulkhead để giữ DB trong capacity.

**Không tạo row locks dài hoặc chạy SQL tốn tài nguyên trên DB production** để kiểm thử. Dùng RDS lab/cơ sở dữ liệu giả và giới hạn workload.

### 28.2 Cache miss storm

1. Tạo một key set giả ở Tair/Redis lab và một RDS read fallback có giới hạn.
2. Mô phỏng miss hàng loạt qua TTL expiration trong lab, không tắt Tair managed dùng chung.
3. Đo cache hit rate, RDS reads, latency và fallback concurrency.
4. Thêm TTL jitter, per-key request coalescing và bounded DB fallback.
5. Kiểm tra **stale data policy** không áp cho inventory/payment correctness.

### 28.3 RocketMQ consumer lag

1. Publish 100–1.000 events giả từ outbox/producer lab với eventId ổn định.
2. Giới hạn consumer concurrency thấp để backlog tăng từ từ.
3. Xem producer receipts, queue ready/inflight/lag, consumer retries và DLQ.
4. Bật lại worker capacity trong budget, xem backlog drain và duplicate handling.
5. Thử một poison event có schema sai; không cho subsequent event version ghi sai vào RDS.
6. Kiểm tra eventId unique constraint và event timestamp, quan sát retention window.

### 28.4 Rubric cuối

| Nghiệp vụ | Kết quả phải đạt |
| --- | --- |
| Đơn hàng | Không ghi trùng order/payment dù retry |
| RDS | Tổng connection budget được tính, không overload trong lab |
| Cache | Fallback không tạo RDS stampede |
| MQ | Backlog được giám sát/khôi phục, DLQ không bị bỏ quên |
| Observability | Tất cả kịch bản có metrics/traces/logs và owner |
| Cleanup | Tài nguyên lab/fault toggles/rules được thu hồi an toàn |

## 29. Alerting: phát hiện lỗi trước khi lan thành sự cố

### 29.1 Đặt alert theo triệu chứng và nguyên nhân

| Alert | Trigger minh họa | Owner đầu tiên |
| --- | --- | --- |
| API availability | Error budget burn nhanh trong 5–15 phút | Orders on-call |
| API latency | p99 > 1s trong cửa sổ có traffic đủ | Orders on-call |
| Critical dependency latency | payment client p99 vượt budget | Payments team |
| Circuit breaker opened | Số OPEN transitions tăng hoặc open kéo dài | Dependency owner |
| Bulkhead rejection | Resource rejected requests tăng | App/SRE |
| Nacos config/registry | Clients disconnect, config failed to load | Platform/MSE |
| RDS saturation | Active connections gần max/pool pending tăng | DBA/data platform |
| MQ backlog | Oldest pending message age vượt SLO | Messaging owner |
| Consumer DLQ | DLQ growth > 0 với order critical events | Consumer owner |
| Payment reconciliation | PAYMENT_RECONCILING quá SLA | Payments/business |
| Observability pipeline | ARMS agent no-data/trace ingest drops | Observability owner |

**Threshold trên không phải default của Alibaba Cloud**. Thiết kế alert dựa vào baseline và SLO; tránh một metric CPU đơn lẻ gây page khi không có user impact, nhưng với **payment duplicate** thì alert ngay cả khi số lượng nhỏ.

### 29.2 Alert grouping và correlation

Khi PSP ngừng 5 phút, 15 services có thể cùng báo 5xx. Nếu mỗi service gửi 30 alerts/phút, on-call bị ngập. Dùng **dependency/trace-based root-cause grouping**, alert dedup, severity và event timelines; các symptoms vẫn giữ lại làm chứng cứ nhưng không page trùng nhau.

### 29.3 SLO dashboard

~~~yaml
# Requirements policy, không phải CloudMonitor API payload.
service: orders-api
region: ap-southeast-1
window: 30d
objectives:
  user_success_rate: 99.9
  p99_ms: 1000
  duplicate_payment_events: 0
dependency_budgets:
  inventory_p99_ms: 150
  payment_p99_ms: 350
alerts:
  - api_error_budget_burn
  - critical_dependency_timeout_rate
  - feign_retry_amplification
  - circuit_open_duration
  - hikari_connection_pending
  - rocketmq_oldest_pending_age
  - payment_reconciliation_age
~~~

Các metric names mô tả **signals cần instrument**, không nhất thiết là tên CloudMonitor built-in. Phải kiểm tra gói ARMS/Prometheus/SLS hiện có, log retention và billing trước khi bật high-cardinality metrics.

### 29.4 Kiểm tra alert cuối

Một lab chỉ PASS khi alert có **owner, severity, runbook, evidence links, escalation và clear recovery condition**. Dashboard đẹp nhưng không ai nhận thông báo trong ca trực thì chưa phải hệ observability vận hành được.

## 30. Tính chi phí observability và resilience trên Alibaba Cloud

### 30.1 Các khoản phí liên quan

| Thành phần | Động lực chi phí | Cách giảm phí an toàn |
| --- | --- | --- |
| **ARMS Application Monitoring** | Traces/APM data ingest, data retention, profiling | Sampling phù hợp SLO, loại sensitive payload, retention có chủ đích |
| **ARMS Managed Service for OpenTelemetry** | Trace ingestion/storage và processing | Filter unneeded spans, route đúng collector |
| **ARMS Prometheus/Grafana** | Metrics volume, samples, high-cardinality labels | Metric naming/labels chuẩn, retention và recording rules |
| **SLS** | Log ingest, index, storage, query | JSON fields cần thiết, log level, retention, remove PII |
| **MSE governance** | Service/instance/edition/capacity theo billing model | Chỉ enable apps cần governance, kiểm tra edition |
| **ACK/ECS** | Replicas, CPU/memory, network | Sizing theo load, HPA có downstream budget |
| **RDS/Tair** | Connections, IOPS, storage, instance class | Query tuning, pool budgets, TTL strategy |
| **RocketMQ** | Messages, storage, delivery/retry/DLQ | Outbox batching, stable event IDs, không retry storm |
| **Traffic/network** | Cross-AZ/cross-region egress, NAT/EIP, ALB | VPC routing, avoid unnecessary cross-region calls |
| **Fault tests và DR** | Lab instances, storage, replay | Giới hạn thời gian chạy, tags và cleanup |

Theo [ARMS product overview](https://www.alibabacloud.com/help/en/arms/product-overview/what-is-arms) và [MSE Microservices Governance](https://www.alibabacloud.com/help/en/mse/user-guide/microservice-governance/), các thành phần quan sát/governance có cách tính phí khác nhau theo version/edition. **Không trộn ARMS Application Monitoring, Managed OTel và MSE thành một giá cố định**. Kiểm tra Billing Center/Pricing Calculator theo region và ngày áp dụng, kể cả quota miễn phí nếu có.

### 30.2 Chi phí của retry amplification

Giả sử mỗi business request bình thường gọi payment một lần. Khi lỗi mạng, client retry 3 lần, gateway 2 và Feign 3:

~~~text
Without coordinated retry:
  1 logical order → up to 18 payment attempts

At 5,000 logical orders/hour:
  Up to 90,000 payment API attempts/hour
  instead of 5,000 attempts/hour.

Potential extra:
  ARMS spans/logs, FC/ECS CPU, RDS reads,
  outbound network, partner API charges,
  exception/reconciliation work.
~~~

**Đây là worst-case minh họa**, không phải sản phẩm luôn retry theo cấu hình đó. Một retry budget=2 tổng thể có thể giảm attempts nhiều nhưng phải được thiết kế cùng idempotency và timeout. Một câu “retry tăng availability” không đủ khi downstream đang quá tải.

### 30.3 Tracing coverage vs cost

- **100% tracing** có thể hữu ích tạm thời với lab traffic thấp hoặc incident ngắn được duyệt, nhưng data ingest/billing tăng khi traffic lớn.
- **Head sampling quá ít** có thể bỏ sót rare payment failures.
- **Tail/error sampling** giúp giữ traces cần phân tích khi được collector/edition hỗ trợ, nhưng cần hạ tầng xử lý/retention.
- **Logs cho mọi SQL parameter** tạo rủi ro privacy/security và ingest chi phí lớn.
- **Không tiết kiệm bằng cách tắt mọi alert/telemetry** trên production; giảm cardinality và retention trước.

### 30.4 Unit economics

~~~text
Cost per verified successful order =
  (Compute + RDS + RocketMQ + ARMS + SLS + MSE + network
   + retries + incident recovery + compensation)
  / Number of correctly finalized and reconciled orders
~~~

Tỉ lệ **verified successful orders** mới phản ánh output nghiệp vụ; số HTTP 200 có fallback “DEGRADED” hoặc payment ambiguous không nên được tính như đơn hàng đã hoàn tất.

## 31. Tình huống thiết kế và đáp án định hướng

### A. Payment-service chậm nhưng inventory-service không lỗi

orders-api gọi inventory rồi payment. Khi payment p99 tăng lên 4 giây, Gateway trả 504; inventory thấy RPS tăng bất thường.

1. Vì sao inventory RPS tăng dù inventory vẫn khỏe?
2. Tìm root cause qua ARMS thế nào?
3. Thiết kế gateway timeout, Feign timeout và total deadline ra sao?
4. Nếu client retry POST /orders, cần bảo vệ gì?
5. Circuit breaker/fallback phải trả business state gì?

**Gợi ý:** payment chậm gây thread pile-up và client retry nhân tải lên cả inventory; dùng tracing, bounded retry, payment idempotency và trạng thái RECONCILING, không tạo PAID giả.

### B. Nacos chập chờn, ACK restart toàn bộ Pods

Nacos bị network jitter 5 giây; Spring Boot Actuator health phản ánh Nacos DOWN. Liveness probe dùng /actuator/health, nên 200 Pods restart.

1. Liveness có nên chạm remote Nacos không?
2. Sự khác biệt giữa liveness và readiness?
3. Khi nào dùng một health indicator cho readiness?
4. Cần kiểm tra logs/config Nacos và ACK events gì?
5. Chống feedback loop trong lần triển khai sau?

**Gợi ý:** /actuator/health/liveness chỉ test process, không chứa Nacos remote check; dependency health theo dõi riêng, tách readiness tùy business và có restart budgets.

### C. Tăng số ACK replicas nhưng RDS bị cạn connections

Trước rollout có 5 Pods với Hikari maxPoolSize=40, RDS chịu 250 application sessions. HPA mở rộng thành 12 Pods, API 5xx tăng.

1. Tính khả năng DB sessions trước/sau.
2. Có phải HPA thất bại không?
3. Cần tách Hikari active/pending và RDS max connections ra sao?
4. Đề xuất budget pools + query optimization + request admission.
5. Làm sao điều chỉnh HPA mà không tạo connection storm?

**Gợi ý:** từ **200 tới 480 potential sessions**, vượt 250; HPA đã tăng capacity app nhưng làm downstream shared dependency nghẽn. Dùng aggregate connection budgets, pooling và backpressure.

### D. Sentinel circuit breaker OPEN ngay sau deploy

Đội vận hành đặt error ratio 5%, minRequestAmount=1 với cold traffic 2 requests/giây. Một timeout làm breaker OPEN và mọi request bị reject.

1. Vai trò của minRequestAmount/statIntervalMs?
2. Circuit có đang đo đúng resource không?
3. Cần canary/rollback policy như thế nào?
4. Có nên retry mọi rejected request liên tục?
5. MSE vs OSS Sentinel config ownership?

**Gợi ý:** min samples quá thấp khiến false-positive trong low traffic, phải calibrate theo baseline/error budget và metrics. Không retry ồ ạt khi circuit OPEN.

### E. Feign fallback giúp dashboard xanh nhưng thanh toán sai

Một fallback cho payment-service trả PaymentResult(status=CAPTURED) khi timeout. HTTP 200 đạt 99,99%, nhưng PSP không nhận giao dịch.

1. Vì sao đây là vấn đề correctness nghiêm trọng?
2. Hard vs soft dependency khác nhau ra sao?
3. Nên trả HTTP/API status gì?
4. Reconciliation và idempotency triển khai thế nào?
5. Có nên đếm fallback là request thành công?

**Gợi ý:** không bao giờ giả CAPTURED; giữ PAYMENT_RECONCILING/202 hoặc lỗi explicit theo contract, tra cứu provider status và metrics degraded.

### F. RocketMQ subscriber lỗi làm email gửi trùng

Email consumer commit email send nhưng crash trước ACK, broker redeliver. Trong khi đó order endpoint vẫn khỏe.

1. MQ có tự bảo đảm exactly-once business effect không?
2. Cần eventId unique ở đâu?
3. Nếu email provider không hỗ trợ idempotency thì xử lý thế nào?
4. Cảnh báo DLQ/consumer lag cần ngưỡng gì?
5. Trace context và correlation ID truyền qua message ra sao?

**Gợi ý:** outbox/eventId durable dedup, email request status/outbound idempotency khi supported, reconcile ambiguous sends. Thấy order API 200 không nghĩa notification đã hoàn tất.

### G. Traces thiếu dependency đến PSP

ARMS topology thấy orders → payment-service nhưng không có PSP. HTTP call từ payment-service dùng một custom client chưa instrumented.

1. Có thể kết luận PSP không được gọi không?
2. Cần kiểm tra service instrumentation và trace propagation thế nào?
3. Custom spans nên có attributes gì?
4. Sampling và no-data làm sai graph thế nào?
5. PII/privacy trong traces cần lưu ý gì?

**Gợi ý:** bổ sung OTel client instrumentation/custom spans, giữ W3C context, đo per-PSP latency và status mà không log raw payment token.

### H. Cache failure làm RDS chậm, các service khác kéo theo

Tair đang mất 30 giây, mọi cache miss đọc thẳng RDS; order-service và profile-service đều dùng cùng RDS.

1. Vì sao fallback từ cache sang DB cần bounded?
2. Dữ liệu nào có thể dùng stale-while-revalidate?
3. Những metric nào phải tăng trước RDS 5xx?
4. Dùng bulkhead và load shedding tại đâu?
5. Làm sao tránh TTL đồng loạt?

**Gợi ý:** TTL jitter, request coalescing, bounded database fallback, không sử dụng stale balance/inventory làm canonical truth.

### I. Sentinel Dashboard rule biến mất sau restart

Một operator chỉnh flow QPS trong Sentinel Dashboard, hệ ổn một ngày. Sáng hôm sau ACK rollout 50 Pods; phần lớn Pods không còn rule và downstream quá tải.

1. Tại sao rule có thể không được persist?
2. Nacos datasource cần data ID/group/version gì?
3. Tại sao datasource load fail nhưng app có thể vẫn start?
4. Cần kiểm tra effective rule revision trên toàn Pods thế nào?
5. Quy trình canary rule/rollback phải thế nào?

**Gợi ý:** chính sách trong Nacos/CI có revision, audit, effective policy checks, staging test; không dựa vào ephemeral dashboard state.

### J. MSE governance và OSS Sentinel Feign cùng bật

Ứng dụng đã dùng Feign + Sentinel OSS; đội muốn onboard MSE bằng agent để thêm circuit-breaking trực tiếp. Một số Pods không kết nối được governance center.

1. Điều gì trong tài liệu MSE cảnh báo về SentinelFeignAutoConfiguration?
2. Có nên chỉ thêm MSE agent mà không xem dependency tree không?
3. Quy tắc governing owner nên chọn ra sao?
4. Nếu cần di chuyển chính sách từ OSS Sentinel sang MSE, đo những metric gì?
5. Cách rollback an toàn?

**Gợi ý:** kiểm tra compatibility matrix, chọn một ownership policy, stage/canary, compare effective rules và tránh dual interception.

## 32. Những ngộ nhận cần tránh

| Ngộ nhận | Phân biệt đúng |
| --- | --- |
| “Nacos biết service ở đâu nên tự giữ service khỏe.” | Discovery khác monitoring/resilience |
| “ARMS có topology là đủ mọi dependency.” | Runtime graph phụ thuộc traffic, agent, context và sampling |
| “CPU thấp nghĩa application không nghẽn.” | Có thể tất cả threads đang chờ HTTP/RDS |
| “Gateway 504 là lỗi gốc của gateway.” | Thường là symptom downstream latency |
| “Feign timeout 3s phù hợp mọi API.” | Timeout phải nằm trong end-to-end deadline |
| “Thêm retry luôn tăng availability.” | Retry nhiều tầng có thể khuếch đại tải và side effects |
| “POST payment timeout nghĩa chưa charge.” | Charge có thể đã commit; cần idempotency/status lookup |
| “Sentinel QPS=100 là global QPS 100 cho toàn ACK.” | Default rule có scope theo app/resource/instance, xem data source |
| “Sentinel BlockException là business validation error.” | Là traffic governance rejection, tách metrics |
| “Breaker OPEN có nghĩa dependency bị xóa khỏi Nacos.” | Breaker chặn calls, discovery vẫn có thể thấy service |
| “Circuit breaker nên bật cho mọi hard dependency với fallback success.” | Hard dependency phải fail closed hoặc pending/reconcile |
| “Fallback không cần hiển thị degraded.” | Che lỗi sẽ làm sai business success metrics |
| “Bulkhead là thêm thread pool vô hạn.” | Phải bounded concurrency/queue, rejection và monitoring |
| “Tăng ACK replicas giải quyết mọi HTTP 5xx.” | Có thể vượt RDS/NAT/MQ quotas |
| “Tair outage thì cứ đọc thẳng RDS không giới hạn.” | Có thể tạo cache stampede và DB collapse |
| “Nacos health DOWN nên kill Java process ngay.” | Liveness không phụ thuộc remote Nacos |
| “Liveness và readiness cùng dùng tất cả HealthIndicators.” | Hai probes có chức năng khác nhau |
| “Feign fallback làm HTTP 200 nghĩa thanh toán hoàn tất.” | Fallback có thể chỉ trả degraded/pending |
| “RocketMQ giúp email đúng một lần tự nhiên.” | Có duplicate/redelivery, cần idempotency |
| “TraceId luôn xuyên được MQ/async threads.” | Cần propagate context/links và eventId |
| “Sampled topology không thấy PSP nghĩa app không gọi PSP.” | Thiếu instrumentation/traffic/sampling |
| “Rule Sentinel Dashboard tự persist sau rollout.” | Cần durable datasource/rule store |
| “Có thể cùng bật MSE governance và OSS Sentinel mà không cần test.” | Có thể conflict, đặc biệt Sentinel Feign auto-config |
| “Metrics labels càng chi tiết càng tốt.” | High cardinality tăng phí và áp lực collector |
| “ARMS/SLS tự bảo vệ PII.” | Phải redact, access control, retention |
| “Seata rollback tất cả HTTP và payment provider effects.” | Distributed DB coordination không bao phủ mọi external action |
| “Không thấy 5xx là không có incident.” | Business correctness/payment duplicate có thể sai với HTTP 200 |

## 33. Checklist production cho observability và resilience

**Kiến trúc và dependency contracts**

- [ ] Có dependency graph tĩnh và runtime, được cập nhật theo deployment/version.
- [ ] Mỗi edge có owner, criticality, timeout, retry policy, fallback contract và cost.
- [ ] Đã xác định hard/soft/conditional dependencies và shared-fate RDS, Nacos, NAT, Redis, MQ.
- [ ] Có business SLO và error budget; không dùng average latency thay p99.
- [ ] Các synchronous fan-out có capacity plan và per-hop deadlines.
- [ ] Đã xác định layer sở hữu retries; không retry nhiều tầng độc lập.
- [ ] Side-effectful actions có operationId/idempotency key/ledger và reconciliation.
- [ ] Mỗi fallback có degraded indicator, không tự báo success cho money/stock.

**Spring Cloud Alibaba, Sentinel và MSE**

- [ ] Spring Boot/Spring Cloud/SCA/Nacos/Sentinel versions khớp official BOM.
- [ ] Nacos Config dùng spring.config.import theo dòng 2025.x, không lạm dụng bootstrap đời cũ.
- [ ] Liveness không phụ thuộc trực tiếp vào remote Nacos/RDS, readiness được review theo business.
- [ ] Sentinel Flow/Degrade/Param rules có source-of-truth, version và rollback.
- [ ] Effective rules được kiểm tra sau restart và khi Nacos datasource lỗi.
- [ ] Circuit breaker thresholds có minimum samples, rolling window, cooldown/half-open test.
- [ ] Bulkhead giới hạn concurrency/queue, rejection có metrics và fallback hợp lệ.
- [ ] Nếu onboard MSE, đã xử lý xung đột với OSS Sentinel Feign auto-configuration.
- [ ] Traffic policies được canary với error/latency/correctness metrics và owner phê duyệt.

**Telemetry và bảo mật**

- [ ] ARMS agent/OTel SDK được cài và các Java deployments được định danh riêng.
- [ ] Trace context truyền qua gateway/HTTP/async/MQ, có span links khi cần.
- [ ] ARMS topology/dependencies được so với danh sách tĩnh để phát hiện missing instrumentation.
- [ ] RED metrics có RPS/error/p95/p99 theo route/dependency/version/zone phù hợp.
- [ ] USE metrics bao gồm JVM threads/GC, connection pools, ACK CPU/memory, RDS saturation.
- [ ] Business metrics gồm payment duplicate, pending reconciliation, outbox backlog, DLQ.
- [ ] SLS logs dùng traceId/spanId/requestId, không log secrets/PII/payment token.
- [ ] Không tạo high-cardinality metric labels như raw orderId/userId.
- [ ] Trace/log retention, sampling và billing đã được review; có Alert Management on-call routing.
- [ ] RAM least privilege cho ARMS/MSE/SLS, private network/TLS và audit truy cập.

**Khả năng phục hồi và vận hành**

- [ ] Feign connect/read timeout nhỏ hơn request deadline tổng, có budget cho RDS commit.
- [ ] Đã test HTTP 429/503, network timeout, RDS slow SQL, cache outage, Nacos jitter.
- [ ] ACK liveness/readiness/startup probes không tạo restart storms.
- [ ] Graceful shutdown drain requests/MQ in-flight và remove stale Nacos registration.
- [ ] RocketMQ consumer idempotency, ordering, retries, DLQ, lag và replay runbook đã kiểm tra.
- [ ] Khi PSP/payment ambiguous, có status lookup và MANUAL_REVIEW thay vì charge lại.
- [ ] RDS connection budget tính qua tất cả Pods và services, không tăng HPA mù quáng.
- [ ] Có read-only incident commands, ARMS trace/metrics/log correlation và RCA timeline.
- [ ] Alerts phát hiện SLO burn, dependency lag, breaker OPEN, pool pending và business invariants.
- [ ] Đã diễn tập rollback code, Nacos config và governance rules trên staging.
- [ ] Có budget/tags/cleanup cho lab, không để fault injection hoặc debug logs trên production.

## 34. Tài liệu chính thức và nguồn tham khảo

Các liên kết được đối chiếu đến **tháng 11/2026**. Khi áp dụng thực tế cần kiểm tra lại **JDK, Spring Cloud Alibaba BOM, edition, region, agent version, OpenFeign/Sentinel client integration và billing**.

### Spring Cloud Alibaba, Nacos và Sentinel

- [Spring Cloud Alibaba 2025.x Release Notes](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/) — compatibility matrix Boot 3.5/4.0, Nacos, Sentinel, RocketMQ, Seata.
- [SCA 2025.x Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/) — discovery/config, import behavior.
- [SCA 2025.x Nacos Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/) — spring.config.import, health indicators và liveness warning.
- [SCA 2025.x Sentinel Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/quick-start/) — starter, @SentinelResource, blockHandler/fallback.
- [SCA 2025.x Sentinel Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/advanced-guide/) — OpenFeign integration, dashboard, Nacos rule datasource.
- [Sentinel Flow Control](https://sentinelguard.io/en-us/docs/flow-control.html) — QPS/thread rules, control behaviors.
- [Sentinel Circuit Breaking](https://sentinelguard.io/en-us/docs/circuit-breaking.html) — slow request/error ratio/count, breaker recovery.
- [Sentinel How to Use (GitHub Wiki)](https://github.com/alibaba/Sentinel/wiki/How-to-Use) — Java rules, exception/resource semantics.
- [Spring Cloud OpenFeign Reference](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html) — client config, timeout, Feign capabilities.

### Alibaba Cloud ARMS, OpenTelemetry và monitoring

- [ARMS Application Monitoring overview](https://www.alibabacloud.com/help/en/arms/application-monitoring/product-overview/overview-9) — automatic instrumentation và service topology.
- [ARMS Application Monitoring applications/features](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/) — provided services, dependencies, traces, JVM/SQL.
- [ARMS Application Topology](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application-topology) — runtime graph và application metrics.
- [Install ARMS Java agent in ACK/ACS with ack-onepilot](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/install-arms-agent-for-java-applications-deployed-in-ack-and-acs) — labels, token/RAM, agent injection (09/2026).
- [Manually install ARMS Java agent](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/manually-install-arms-agent-for-java-applications) — ECS/manual agent onboarding.
- [ARMS custom OpenTelemetry instrumentation](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/use-opentelemetry-sdk-for-java-to-manually-instrument-applications) — OTel spans và context (09/2026).
- [Import Java OTel traces into ARMS](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/use-opentelemetry-to-import-trace-data-from-java-applications) — Java agent/SDK/collector routing (10/2026).
- [ARMS end-to-end tracing best practices](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/alibaba-cloud-end-to-end-link-tracing-best-practices) — gateway/Java/DB/MQ trace propagation.
- [ARMS product overview and billing](https://www.alibabacloud.com/help/en/arms/product-overview/what-is-arms) — Application Monitoring, OTel, Prometheus, SLS/Alert Management.

### Microservices Engine và traffic governance

- [MSE Microservices Governance](https://www.alibabacloud.com/help/en/mse/user-guide/microservice-governance/) — applications, microservices namespaces, central governance.
- [MSE Traffic Protection](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-protection/) — flow control, isolation, circuit breaker.
- [MSE Circuit Breaking Rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-circuit-breaking-rules-1) — weak dependency, OPEN/HALF_OPEN/CLOSED (08/2026).
- [MSE Isolation Rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-isolation-rules-1) — concurrent thread limit and edition prerequisites.
- [MSE Traffic Governance](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-governance/) — graceful start/shutdown, zone affinity, canary.
- [MSE onboard Java applications in ACK/ACS](https://www.alibabacloud.com/help/en/mse/getting-started/enable-microservices-governance-for-microservice-applications-in-an-ack-cluster) — agent onboarding và SentinelFeignAutoConfiguration conflict.
- [MSE Microservices Namespace Management](https://www.alibabacloud.com/help/en/mse/user-guide/how-to-organize-microservices-on-mse) — tách governance rules theo environments.
