# Phối hợp timeout, retry và bulkhead giữa các dịch vụ trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **connect timeout, read/response timeout, total request deadline, queue wait, server execution timeout và idle timeout**; giải thích vì sao chỉ đặt một con số timeout không đủ.
2. Phân bổ **latency budget** từ ALB/MSE Gateway qua các dịch vụ Spring Cloud Alibaba, Nacos discovery, database và HTTP bên ngoài; giữ tổng thời gian xử lý trong SLO đầu cuối.
3. Chọn **retry conditions** có giới hạn dựa vào tính idempotent và trạng thái giao dịch, sử dụng exponential backoff, jitter, Retry-After và deadline còn lại; tránh retry storms.
4. Hiểu **bulkhead (semaphore/thread pool), circuit breaker, rate limiter, load shedding, fallback và timeout** là các cơ chế bổ sung, không thể thay thế lẫn nhau.
5. Xây dựng **order-service** gọi các downstream **inventory-service, pricing-service, payment-service** trên ECS/ACK thông qua Nacos và Spring Cloud LoadBalancer/OpenFeign.
6. Sử dụng **Spring Cloud Alibaba Sentinel**, **Spring Cloud CircuitBreaker + Resilience4j** và **MSE Microservices Governance** có chủ đích, tránh lắp hai bộ bảo vệ trùng hoặc tạo policy mâu thuẫn.
7. Thiết kế **idempotency key, transactional outbox, request correlation ID** và xác minh kết quả khi timeout không biết giao dịch có thành công hay chưa.
8. Giám sát **end-to-end p95/p99, attempts per logical request, retries, bulkhead saturation/rejections, circuit state, 429/503/504** và capacity của RDS/HTTP downstream.
9. Thực hành mô phỏng downstream chậm, lỗi 503/429, mất kết nối, ACK rollout và retry bị nhân lên; đo sự cải thiện từ policy đúng.
10. Xây dựng **runbook, SLO, rollback, cost guardrails** cho microservices trên Alibaba Cloud.

## 1. Bối cảnh: một sự cố nhỏ có thể gây lỗi dây chuyền

Trong module **CLOUD_PROVIDERS_ALIBABA**, học viên thực hành thiết kế hạ tầng và ứng dụng trên Alibaba Cloud, bao gồm tài khoản/RAM, VPC, ECS/ACK, RDS/OSS, container, serverless và sự kiện. Một hệ thống shop triển khai theo microservices thường có:

- **ALB hoặc MSE Cloud-native Gateway** tiếp nhận requests từ bên ngoài.
- **order-service** chạy trên ACK/ECS, kết nối RDS MySQL.
- **inventory-service** kiểm tra tồn kho và giữ số lượng.
- **pricing-service** trả giá/khuyến mại.
- **payment-service** giao tiếp cổng thanh toán, không được phép thu tiền hai lần.
- **Nacos/MSE Registry** cho service discovery; Spring Cloud LoadBalancer chọn instance.
- **ARMS, SLS, CloudMonitor** ghi traces/logs/metrics, MSE Microservices Governance áp chính sách khi đã tích hợp.

~~~mermaid
flowchart LR
    USER["Client"] --> GW["ALB / MSE Gateway"]
    GW --> ORDER["order-service"]
    ORDER -->|"GET pricing"| PRICE["pricing-service"]
    ORDER -->|"POST reserve"| INV["inventory-service"]
    ORDER -->|"POST capture"| PAY["payment-service"]
    PRICE --> CACHE["Tair cache"]
    INV --> RDS["ApsaraDB RDS"]
    PAY --> EXT["Payment provider"]
    ORDER -. "Discover instances" .-> NACOS["MSE Nacos"]
    PRICE -. "Register" .-> NACOS
    INV -. "Register" .-> NACOS
    PAY -. "Register" .-> NACOS
~~~

Một kịch bản lỗi:

1. Payment provider phản hồi chậm từ **150 ms lên 8 giây**.
2. order-service chờ lâu hơn, các HTTP worker threads và Hikari connections có thể bị giữ bận.
3. Một retry đặt thiếu giới hạn phát **ba requests mới** tới payment-service.
4. Gateway cũng retry, nhân số attempts; payment-service bão hòa, lại càng timeout.
5. pricing-service và inventory-service vẫn khỏe nhưng order-service không còn threads phục vụ chúng.
6. Client thấy 503/504, một số lệnh thanh toán **có thể đã thành công** nhưng response bị mất.

Đây là **cascading failure**. Thêm replicas vô điều kiện có thể làm số kết nối và attempts tăng, khiến RDS/third-party API quá tải nhanh hơn.

**Mục tiêu đúng:** Giữ thời gian trả lời trong ngân sách, cô lập dependency bị chậm, retry rất chọn lọc và bảo toàn correctness nghiệp vụ. Không phải biến mọi lỗi thành HTTP 200, cũng không phải để tất cả requests đợi vô hạn.

### 1.1. Phân biệt control plane và data plane

Nacos chỉ cung cấp **danh sách service instances**. Nó không chuyển tiếp HTTP business calls trong mô hình client-side discovery. Retry/timeout thực tế có thể nằm ở:

- Client mobile/trình duyệt.
- ALB/API Gateway/MSE Cloud-native Gateway.
- Spring Cloud Gateway nếu có.
- HTTP client (OpenFeign, RestClient, WebClient).
- Resilience4j/Sentinel/MSE Microservices Governance.
- Sidecar/proxy/service mesh, nếu triển khai.
- HTTP server container, connection pool và database driver.
- Payment provider hoặc API bên ngoài.

Một timeout ở Nacos registry **không tự áp** cho các lời gọi HTTP từ order-service tới inventory-service. Và một rule MSE Gateway **không tự thay đổi** timeout của Feign ở bên trong order-service.

### 1.2. Bảng đối chiếu các cơ chế

| Cơ chế | Giới hạn điều gì? | Khi kích hoạt | Không bảo đảm |
| --- | --- | --- | --- |
| **Connect timeout** | Chờ TCP/TLS kết nối | Không nối được tới đích trong ngưỡng | Giới hạn toàn bộ request |
| **Read/response timeout** | Chờ dữ liệu/phản hồi của HTTP client | Downstream không trả kịp | Thời gian toàn request qua nhiều retries |
| **Total deadline** | Tổng thời gian còn được phép làm việc | Budget đầu-cuối hết | Tự dừng side effect đã được commit |
| **Retry** | Thử lại lỗi có khả năng phục hồi | Theo exception/status, budget và idempotency | Exactly-once side effect |
| **Bulkhead** | Số công việc concurrent/threads/queue | Vượt capacity dành cho dependency | Tự phát hiện dependency hỏng |
| **Circuit breaker** | Cho phép/từ chối requests theo sức khỏe dependency | Error/slow-call ratio vượt ngưỡng | Giới hạn concurrency nếu không có bulkhead |
| **Rate limiter** | Requests/giây trong window | Arrival rate vượt quota | Giữ p99 khi dependency chậm kéo dài |
| **Fallback** | Kết quả thay thế theo nghiệp vụ | Thử chính thất bại/bị từ chối | Đúng dữ liệu thực nếu fallback dùng cache stale |
| **Load shedding** | Chủ động từ chối tải không thể phục vụ | Queue/pool/CPU/latency vượt ngưỡng | Hoàn thành mọi request |

**Không dùng từ “bulkhead” để chỉ chung mọi cơ chế chống lỗi.** Semaphore bulkhead từ chối khi quá nhiều tác vụ đồng thời; circuit breaker nhìn lỗi theo cửa sổ thống kê; rate limiter đo nhịp arrival.

## 2. Thiết kế timeout: phân tầng và thống nhất ngân sách

### 2.1. Các loại timeout dễ bị nhầm

| Timeout | Bắt đầu tính khi nào? | Ví dụ lỗi | Lưu ý |
| --- | --- | --- | --- |
| **DNS lookup** | Khi client phân giải hostname | UnknownHost/DNS timeout | Không phải mọi client gộp vào connectTimeout |
| **Connect timeout** | Khi TCP connection được thiết lập | Connect timed out/refused | Có thể bao gồm phần TLS tùy HTTP client |
| **TLS handshake timeout** | Khi bắt tay TLS | SSL handshake timeout | Thường cần cấu hình ở client/network |
| **Connection pool acquisition timeout** | Khi xin slot từ connection pool | Pool pending/acquisition timeout | Không được nhầm với connect timeout |
| **Read/socket timeout** | Trong khi đợi/đọc response | Read timed out | Một số implementation reset timer mỗi lần đọc |
| **Response timeout** | Chờ HTTP response theo client | Response timeout | Ngữ nghĩa khác giữa HttpClient5/Reactor/Netty |
| **Total operation timeout** | Từ lúc bắt đầu tới outcome | Deadline exceeded | Phải gồm retries, backoff và queue wait |
| **Gateway route timeout** | Sau khi forward tới backend | HTTP 504 | Không mặc nhiên giết backend process |
| **Server request timeout** | Theo container/handler config | Request aborted/timed out | Không tự rollback giao dịch ngoài DB |
| **Idle timeout** | Connection không truyền dữ liệu | Connection closed | ALB/keep-alive khác operation deadline |

**Điều đặc biệt quan trọng:** Read timeout không phải lúc nào cũng là tổng thời gian request. Một stream gửi một byte định kỳ có thể tránh socket idle read timeout nhưng vẫn giữ kết nối lâu hơn business SLO.

### 2.2. Mô hình end-to-end deadline

Giả định API **GET /orders/{id}/quote** có SLO **p99 dưới 1.000 ms**. Sẽ đi:

~~~mermaid
flowchart LR
    GW["Gateway\n1000 ms external budget"] --> ORDER["order-service\n900 ms remaining"]
    ORDER --> PRICE["pricing\n250 ms cap"]
    ORDER --> INV["inventory\n300 ms cap"]
    INV --> RDS["RDS\n150 ms"]
    ORDER --> MAP["Assemble response\n80 ms"]
~~~

**Ví dụ tính toán khi các bước xảy ra tuần tự:**

| Thành phần | Ngân sách minh họa |
| --- | ---: |
| Ingress/gateway overhead và truyền mạng | 60 ms |
| Authentication/validation/order processing | 100 ms |
| Pricing call, kể cả một retry nếu được phép | 250 ms |
| Inventory call | 300 ms |
| Assemble/serialize response | 80 ms |
| Safety margin (GC/scheduling/network) | 210 ms |
| **Tổng** | **1.000 ms** |

Giá trị 250/300 ms **là tổng budget cho dependency**, không phải read timeout 300 ms nhân với ba attempts. Nếu pricing và inventory chạy song song an toàn thì wall-clock có thể gần bằng max của hai thời gian, nhưng phải xét shared CPU/thread pools, data dependencies và backpressure.

### 2.3. Tổng thời gian retry có thể lớn hơn timeout của mỗi lần

Với maximum attempts là \(N\), các attempt mất thời gian \(T_i\), backoff \(B_i\) và queue wait \(Q_i\):

\[
T_{\mathrm{operation}}
\approx
\sum_{i=1}^{N} (Q_i + T_i)
+ \sum_{i=1}^{N-1} B_i.
\]

Ví dụ **2 attempts** với read timeout 400 ms và một backoff 100 ms:

\[
T_{\mathrm{worst}} \approx 400 + 100 + 400 = 900\ \mathrm{ms},
\]

chưa gồm DNS, connect/pool acquisition, serialization và business logic. Nếu outer gateway route timeout là 800 ms, gateway **đã trả 504** trước khi client nội bộ xong attempt thứ hai.

Vì vậy **client per-attempt timeout phải nhỏ hơn total deadline**, và retry phải xét **remaining budget**. Một cách hợp lý là đặt operation cap 700 ms, attempt 250 ms, backoff tối đa 80 ms và chỉ một retry khi còn đủ headroom; mọi con số phải đo từ SLO thật.

### 2.4. Request deadline propagation

Ở mỗi hop, có thể truyền header có **absolute deadline UTC** hoặc **remaining budget**:

~~~text
Incoming client deadline:     2026-11-29T09:00:01.000Z
order-service now:            2026-11-29T09:00:00.250Z
Remaining =                  750ms
reserve safety margin =      100ms
Max downstream operation =   650ms
~~~

**Cảnh báo bảo mật:** Không tin bất kỳ deadline do client bên ngoài tự khai là vô hạn. Gateway phải **clamp** tới policy nội bộ; clock giữa services cần NTP, dùng monotonic clock cho elapsed time ở mỗi process. Absolute deadline qua nhiều host đòi thời gian đồng bộ/độ lệch được đánh giá.

**Cảnh báo cancellation:** Caller timeout không chứng minh callee đã dừng. SQL COMMIT, payment capture hoặc message publish có thể đã xong. Dùng **idempotency key**, query status và compensation/reconciliation.

### 2.5. Phân tầng ALB/Gateway → client → DB

~~~text
Browser/mobile request budget
  └── ALB/MSE Gateway route budget
      └── order-service internal deadline
          ├── pricing client + retry budget
          ├── inventory client + bulkhead
          └── payment client + idempotency
              └── payment provider/DB timeout
~~~

Một policy tham khảo cho **read-only quote**:

- Client UI chấp nhận tổng **1.500 ms**.
- Gateway route timeout khoảng **1.200 ms** theo cách sản phẩm tính.
- order-service internal deadline **1.000 ms**.
- pricing operation budget **250 ms**, có thể retry một lỗi kết nối trước khi request tới đích.
- inventory operation budget **350 ms**, retry GET idempotent nếu có thời gian.
- Để lại margin cho validation/serialization/observability.

**Không xem quy tắc “timeout ngoài phải lớn hơn timeout trong” là phép cộng máy móc.** Với các branches song song, per-hop deadline kế thừa từ total budget; với queue/backoff dài, outer deadline phải tính tất cả những thời gian đó.

### 2.6. ALB idle timeout không thay business deadline

ALB có cấu hình thời gian chờ kết nối hoặc request ở các lớp khác nhau tùy listener/protocol. Không lấy **ALB idle timeout** làm câu trả lời cho “order-service có được chờ payment 10 giây không?” vì:

- Idle timeout liên quan đến thời gian không truyền dữ liệu trên connection.
- Request-response deadline là mục tiêu business được áp ở client/gateway/application.
- ALB listener/server/target timeouts có thể khác MSE Cloud-native Gateway route timeout.
- Streaming/WebSocket cần policy riêng, không áp cùng budget với REST CRUD.

**Nếu dùng MSE Cloud-native Gateway**, tài liệu route timeout tháng 03/2026 nêu khi backend không trả trong thời gian cấu hình, gateway trả **HTTP 504**; **0 nghĩa là chờ không giới hạn ở policy này**. Không đặt 0 cho request-response thông thường.

## 3. Retry: khi nào giúp, khi nào làm hại?

### 3.1. Retry là quyết định nghiệp vụ chứ không chỉ là cấu hình thư viện

Một kết nối thất bại tạm có thể được thử lại và thành công. Nhưng retry sau khi một POST đã **gửi tới server** có thể thực hiện side effect **lần thứ hai**. Cần phân loại:

| Sự kiện | Retry tự động? | Điều kiện |
| --- | --- | --- |
| DNS/connection refused **trước khi request được server nhận** | Có thể | Chỉ với budget và tránh storm |
| HTTP 503/502 từ dependency read-only | Có thể | SLO còn đủ, backoff nhỏ |
| HTTP 429 kèm Retry-After | Có thể | Tôn trọng thời gian chờ và total deadline |
| HTTP 400 validation | Không | Sửa dữ liệu đầu vào |
| HTTP 401/403 auth | Không thông thường | Sửa credential/permission |
| HTTP 404 business not found | Không thông thường | Kết quả có chủ đích |
| HTTP 409 concurrency conflict | Tùy nghiệp vụ | Re-read state hoặc fail rõ |
| HTTP 500 do bug deterministic | Thường không | Sửa code, không nhân tải |
| HTTP timeout sau **POST payment/capture** | Không mù | Outcome ambiguous; idempotency/status query |
| HTTP GET idempotent bị reset network | Có thể | Max 1 retry, có timeout/retry budget |
| RDS deadlock transient | Có thể retry transaction | Chỉ khi rollback thật, giới hạn và giữ invariants |

**HTTP verb không phải bằng chứng duy nhất về idempotency**: GET có thể bị triển khai sai gây side effects, PUT/POST có thể được làm idempotent bằng transaction ID/unique constraint.

### 3.2. Retry amplification qua nhiều tầng

Giả sử gateway retry tối đa 2 lần **sau attempt đầu**, order-service retry 2 lần, pricing client retry 2 lần. Tổng số requests ở tầng sâu nhất nếu mọi tầng thử cùng lúc:

\[
N_{\mathrm{deepest}} = 3\times3\times3 = 27
\]

cho **một logical user action**. Đây là upper bound đơn giản khi các nhánh nối tiếp và mỗi retry khởi chạy lại tầng dưới; thực tế có timeouts, races và số attempts khác. Không dùng 27 như SLA hay thông số mặc định Alibaba Cloud.

~~~mermaid
flowchart LR
    U["1 logical request"] --> G["Gateway ×3 attempts"]
    G --> O["Order ×3 attempts"]
    O --> P["Pricing ×3 attempts"]
    P --> R["Up to 27 downstream attempts"]
~~~

**Mục tiêu:** Chọn **một tầng chủ sở hữu retry** cho mỗi loại lỗi và đường gọi, thường gần caller nào biết business outcome/idempotency nhất. Giới hạn tổng attempts end-to-end; khi API Gateway đã retry, application cần biết và tránh tăng thêm retry một cách vô ý.

### 3.3. Exponential backoff + full jitter

Tham khảo với attempt index \(k=0,1,2,\ldots\):

\[
B_k = \operatorname{Uniform}(0, \min(B_{\max}, B_{\mathrm{base}}\cdot 2^k)).
\]

Ví dụ base 40 ms, max 300 ms:

~~~text
After failed attempt #1: random 0–40 ms
After failed attempt #2: random 0–80 ms
After failed attempt #3: random 0–160 ms
...
~~~

**Đây là ví dụ application retry policy**, không phải retry mặc định Feign, Sentinel, Resilience4j hay MSE. Mỗi delay phải được trừ vào remaining budget; nếu không đủ thời gian cho attempt mới, **không retry**.

### 3.4. Retry-After và overload

Nếu provider trả **429 Too Many Requests** với Retry-After: 2 giây, nhưng order-service còn 300 ms để hoàn tất, **không có cách an toàn để chờ 2 giây trong synchronous request**. Hành vi đúng tùy business:

- Trả 429/503 có thông điệp rõ cho caller.
- Đưa công việc không tương tác tức thì vào durable queue/outbox và trả 202 nếu **đã nhận bền**.
- Dùng cache stale cho read-only endpoint nếu dữ liệu cho phép.
- Không coi việc bỏ qua Retry-After rồi retry 30 ms sau là “khắc phục”.

Với 503 overload không có Retry-After, cũng phải có backoff và retry budget; không đồng loạt retry ngay.

### 3.5. Retry budget cần giới hạn cả tỷ lệ thử lại

Ngoài maxAttempts=2, hệ thống còn nên quản lý:

- **Retry attempts per logical request**: số lần thử thực tế trên một request.
- **Retry ratio**: extra attempts/initial requests trong window.
- **Retry tokens/budget**: khi dependency đang lỗi rộng, không cho phép toàn bộ callers retry vô hạn.
- **Retry concurrency**: các retry cũng phải đi qua bulkhead, không có làn ưu tiên vượt quota.
- **Per-tenant fairness**: không để một tenant spam retry chiếm hết capacity.
- **Time budget**: các retry phải kết thúc trước operation deadline.

Một policy lab: GET inventory có **tối đa hai attempts**, chỉ retry connection reset/503 với backoff và khi còn **ít nhất 150 ms**. Nếu error rate vượt 25% trong window, circuit breaker có thể cắt các requests; retry attempts không được bypass breaker.

**Ngưỡng là ví dụ minh họa**, không phải default Spring Cloud Alibaba. Với payment mutations, áp một policy khác nhiều chặt hơn.

### 3.6. Idempotency key và trạng thái commit không rõ

~~~mermaid
sequenceDiagram
    participant O as order-service
    participant P as payment-service
    participant D as RDS/Payment provider
    O->>P: POST capture idempotency-key=pay-123
    P->>D: Capture / COMMIT transaction
    D-->>P: Success
    Note over P,O: Response lost / timeout
    O-->>O: Outcome UNKNOWN
    O->>P: GET payment status pay-123
    P-->>O: CAPTURED (authoritative result)
    Note over O,D: No blind second capture
~~~

Nếu không có status-query API, retry mutation **chỉ khi downstream có idempotency contract đáng tin**; ví dụ unique business operation key lưu trong durable transactional store cùng side effect, hoặc payment provider bảo đảm idempotent capture API.

Một thiết kế RDS lab:

~~~sql
CREATE TABLE payment_request_laboratory (
    operation_key VARCHAR(120) NOT NULL PRIMARY KEY,
    order_id BIGINT NOT NULL,
    state VARCHAR(20) NOT NULL,
    provider_txn_id VARCHAR(120) NULL,
    updated_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;
~~~

**Không dùng bảng này làm implementation thanh toán production hoàn chỉnh.** Cần xử lý concurrent requests, status transitions, transaction boundaries với provider, locking và reconciliation/compensation; unique key một mình không bảo đảm external side effect đã được thực hiện đúng một lần.

### 3.7. Tác động lên distributed transactions và event-driven workflows

Spring Cloud Alibaba/Seata có thể hỗ trợ distributed transaction trong kiến trúc tương thích, nhưng:

- **HTTP request timeout không tự rollback** một global transaction hoặc provider commit đã thực thi.
- Saga compensation có thể thất bại/được retry, nên mỗi bước/compensation phải idempotent.
- Tair locks hết lease trước khi retry có thể tạo race; không dựa vào distributed lock là cơ chế exactly-once duy nhất.
- Với RocketMQ/Kafka, retries/acks trong broker cần chính sách riêng; không áp timeout HTTP của OpenFeign lên message consumer mà không xét acknowledgement/redelivery.

**Synchronous retry** phù hợp công việc ngắn, idempotent. **Long-running compensation** hoặc gửi email/invoice thường nên thực hiện qua outbox/queue và job idempotent.

## 4. Bulkhead: cô lập tài nguyên để tránh cascade

### 4.1. Trực giác: không để payment chiếm hết thread của inventory

Giả sử order-service có 100 request threads:

~~~text
No isolation:
  100 threads blocked on payment-service 8-second timeout
  New GET /orders and GET /pricing requests cannot get a thread

With per-dependency bulkhead:
  payment-service allowed at most 12 in-flight calls
  excess payment calls rejected or queued within tiny bounded budget
  remaining request threads can still serve other endpoints
~~~

**Bulkhead không làm payment-service nhanh hơn**. Nó giữ lỗi cục bộ bằng cách từ chối bớt công việc thay vì để tất cả requests chờ cho tới khi pool cạn.

### 4.2. Semaphore bulkhead

Một **semaphore** giới hạn số concurrent calls được thực thi. Khi không còn permits:

- **Immediate reject** hoặc chờ **maxWaitDuration** ngắn theo policy.
- Không tạo thêm threads riêng theo mặc định.
- Phù hợp synchronous RestClient/Feign với thread model có giới hạn.
- Không bảo đảm dừng physical HTTP call khi caller cancel; client timeout vẫn cần thiết.

~~~mermaid
flowchart LR
    REQ["Requests"] --> GATE{"Semaphore permits = 12"}
    GATE -- "Available" --> PAY["Call payment-service"]
    GATE -- "Exhausted" --> REJECT["Reject fast / bounded wait"]
    PAY --> RELEASE["Release permit in finally"]
~~~

Một permit được giữ **trong thời gian operation**, có thể bao gồm retries nếu đặt bulkhead bên ngoài retry. Nếu đặt mỗi attempt qua bulkhead riêng thì permit nhả giữa các retries, nhưng tổng number of retry attempts vẫn cần giới hạn.

### 4.3. Fixed thread-pool bulkhead

**Thread-pool bulkhead** cung cấp một pool threads và queue hữu hạn cho dependency:

~~~text
payment executor:
  core/max threads: 8
  queue capacity: 16
  overflow: reject

inventory executor:
  core/max threads: 12
  queue capacity: 24
  overflow: reject
~~~

Ưu điểm: tách worker threads, tránh một dependency block mọi xử lý. Nhược điểm:

- Queue wait cộng vào **total deadline**.
- Thread context/security/tracing cần truyền đúng khi offload.
- Không được tạo unbounded executor queue.
- TimeLimiter cancellation/interruption không bảo đảm dừng blocking network call nếu client bỏ qua interrupt.
- Queue capacity 16 không có nghĩa hệ thống có 16 permits đồng thời; đó là phần **đang chờ**, có thể stale khi được lấy ra.

Trong Spring Cloud CircuitBreaker + Resilience4j, tài liệu cho biết nếu **resilience4j-bulkhead** trên classpath, wrapper có thể tự áp và **FixedThreadPoolBulkhead** là default cho synchronous; có thể chuyển sang **SemaphoreBulkhead** bằng:

~~~yaml
spring:
  cloud:
    circuitbreaker:
      resilience4j:
        enableSemaphoreDefaultBulkhead: true
~~~

**Đây là thuộc tính của Spring Cloud CircuitBreaker integration**, không phải global switch của mọi use case Resilience4j standalone. Với **reactive support**, provider bulkhead dùng semaphore. Cần kiểm tra version và tránh tưởng app chưa sử dụng bulkhead khi thực tế wrapper đã tự kích hoạt.

### 4.4. Cần bao nhiêu permits?

Trong hệ ổn định, theo Little's Law:

\[
\text{Concurrency} \approx \lambda \times W,
\]

với \(\lambda\) là successful calls/s và \(W\) là average call duration tính bằng giây.

Ví dụ provider trả **200 calls/s** với average latency **0,08 giây**:

\[
L \approx 200\times0.08=16\text{ concurrent calls}.
\]

Không máy móc lấy permits=16; cần xét p95/p99, headroom, shared capacity, retry attempts, per-Pod số replicas và mục tiêu load shedding. Với dependency có error/slow tail, **đo concurrency peak** rồi chọn threshold sao cho tránh bão hòa, không nhằm loại bỏ mọi rejection.

### 4.5. Từ một Pod tới toàn cluster

Nếu **10 order-service Pods**, mỗi Pod có payment bulkhead **12 permits**:

~~~text
Per-Pod bound = 12 calls
10 Pods × 12 = 120 maximum simultaneous calls cluster-wide
~~~

Nếu payment provider chỉ chịu **50 requests đồng thời** theo hợp đồng, config trên **vẫn có thể gây quá tải**. Cần:

- Global rate/concurrency budget tại gateway hoặc ứng dụng hỗ trợ.
- Quota theo tenant/service/operation khi có công cụ quản trị.
- Điều chỉnh per-Pod permits theo maxReplicas chứ không chỉ current replicas.
- Giới hạn Hikari connection pools tổng cộng khi downstream là RDS.
- Tính rolling-update overlap để không vượt budget khi có cả Pods cũ và mới.

Không dùng semaphore nội bộ để tuyên bố đã có một **distributed concurrency limiter**.

### 4.6. Connection pool bulkhead khác semaphore bulkhead

HTTP connection pool, HikariCP và executor đều có capacity:

| Nguồn lực | Khi cạn | Tác động |
| --- | --- | --- |
| HTTP maxConnectionsPerRoute | Chờ mượn kết nối | Connection acquisition latency |
| Semaphore permits | Từ chối/đợi call | Bulkhead rejection |
| Thread-pool executor | Queue đầy hoặc reject | Request chờ hoặc bị overload |
| Hikari maxPoolSize | Request xin DB connection chờ | DB acquisition timeout |
| RDS max connections | Database từ chối kết nối | SQL/connect errors |

Một service có **bulkhead=20** nhưng **HTTP connection pool=4** vẫn có thể chỉ thực hiện 4 outbound calls thực tế tại một thời điểm; 16 calls còn lại chờ và giữ permits. Do đó phải **điều chỉnh cấu hình đồng bộ**, không chỉ tăng một ngưỡng.

### 4.7. Bulkhead khác rate limiter và queue

Nếu rate=100 requests/s nhưng mỗi request mất 10 giây, concurrency theo Little's Law có thể tiến tới **1.000**. **Rate limiter 100/s không ngăn 1.000 in-flight** khi downstream chậm. Ngược lại bulkhead=20 có thể từ chối nhiều requests dù arrival rate chỉ 50/s nếu latency tăng.

Vì vậy có thể cần **cả rate limit + bulkhead + timeout + circuit breaker**, với một policy thống nhất và quan sát rejection/correctness riêng.

## 5. Circuit breaker, fallback và thứ tự lắp ghép

### 5.1. Circuit breaker có ba trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Error/slow ratio exceeds threshold
    OPEN --> HALF_OPEN: Wait duration elapsed
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
~~~

| Trạng thái | Hành vi | Điều cần giám sát |
| --- | --- | --- |
| **CLOSED** | Cho requests đi qua, ghi nhận failures/slow calls | Sliding window, minimum calls |
| **OPEN** | Từ chối nhanh, tránh gửi xuống dependency lỗi | NumberOfNotPermittedCalls |
| **HALF_OPEN** | Cho một số probe requests kiểm tra hồi phục | Probe success/failure |

Một circuit breaker không nên mở chỉ vì **một error** ở service traffic thấp; dùng **minimum number of calls** và cửa sổ thống kê phù hợp. Không ghi nhận business 404/validation 400 là failures làm breaker mở nếu đó là expected outcomes.

### 5.2. Circuit breaker không bảo đảm isolation

Nếu payment-service chậm từ từ nhưng chưa đủ calls/failures để trigger circuit, 100 threads vẫn có thể bị chiếm. **Bulkhead** bảo vệ capacity trước khi breaker mở. **Timeout** giới hạn thời gian mỗi call; **retry** chỉ dành cho lỗi phù hợp; **fallback** nói cho business phải làm gì.

~~~mermaid
flowchart LR
    CALL["Incoming logical call"] --> DEADLINE["Check remaining deadline"]
    DEADLINE --> CB["Circuit breaker"]
    CB --> BH["Bulkhead admission"]
    BH --> RETRY["Limited attempts + backoff"]
    RETRY --> HTTP["HTTP client per-attempt timeout"]
    HTTP --> DEST["Downstream provider"]
    CB -. "Open" .-> FALL["Fallback / explicit failure"]
    BH -. "Rejected" .-> FALL
~~~

**Sơ đồ là conceptual ordering, không phải thứ tự AOP mặc định của Resilience4j.** Khi dùng annotation/composition, thứ tự wrapper cụ thể phụ thuộc aspect order và framework. Nó ảnh hưởng counts: breaker ở ngoài retry có thể ghi một outcome sau nhiều attempts, breaker ở trong retry có thể ghi từng attempt. Phải kiểm tra bằng logs/traces/test, không đoán.

### 5.3. Fallback phải có ý nghĩa nghiệp vụ

| Operation | Fallback có thể an toàn | Fallback nguy hiểm |
| --- | --- | --- |
| GET product recommendations | Trả danh sách cache/empty với marker degraded | Gọi lại service đang lỗi vô hạn |
| GET pricing preview | Trả giá cache nếu TTL và policy cho phép | Dùng giá cũ để thu tiền thật mà không xác nhận |
| Inventory availability (view-only) | Trả UNKNOWN và yêu cầu xác minh khi đặt hàng | Tự báo còn 10 sản phẩm |
| Reserve inventory | Fail rõ, hoặc tạo PENDING theo durable workflow | Trả RESERVED khi chưa ghi RDS |
| Payment capture | Trả PENDING/UNKNOWN, tra trạng thái với idempotency key | Trả PAID khi chưa có bằng chứng |
| Email notification | Đưa durable outbox/queue và trả accepted khi đã lưu | Coi email đã gửi thành công nếu API timeout |

**Fallback không phải sửa mọi exception thành HTTP 200**. Nên có response contract thể hiện **degraded, stale, pending, unavailable** và tracing để người dùng/hệ thống không hiểu sai kết quả.

### 5.4. HTTP status và thông điệp cho caller

- **429**: rate limited; cung cấp Retry-After nếu thật sự có thể retry sau ngưỡng.
- **503**: service unavailable/overload hoặc bulkhead/circuit rejected; có thể thêm reason code đã được chuẩn hóa.
- **504**: gateway đã chờ backend quá thời gian; không suy là backend chưa commit.
- **502**: proxy/backend protocol hoặc connection error; cần logs để phân biệt.
- **202 Accepted**: chỉ khi công việc đã được **durably accepted** và có cách tra status.
- **200/201**: chỉ khi business success thật, không chuyển timeout thành success giả.

### 5.5. Khi nào không retry sau circuit breaker mở?

Circuit breaker **OPEN** là tín hiệu chủ động từ chối để bảo vệ hệ. Đừng cấu hình outer retry loop bắn 3 requests liên tiếp vào một breaker đã mở. Điều đó không thêm cơ hội thành công mà tăng CPU và logs. Với HALF_OPEN chỉ cho probe flow theo breaker policy; retry storm khi hồi phục có thể phá phase recovery.

### 5.6. Resilience4j và Sentinel không nhất thiết là hai lớp phải bật cùng lúc

| Công cụ | Kiểu tích hợp | Phù hợp khi |
| --- | --- | --- |
| **Resilience4j standalone** | Java decorators/annotations: Retry, Bulkhead, CircuitBreaker, TimeLimiter, RateLimiter | Muốn config per-client/operation và kiểm thử trực tiếp trong Spring Boot |
| **Spring Cloud CircuitBreaker Resilience4j** | Abstraction/factory và optional bulkhead | Ứng dụng dùng Spring Cloud CircuitBreaker hoặc Feign circuit breaker integration |
| **Spring Cloud Alibaba Sentinel** | Resource-based flow control, degrade, system protection, annotation, dynamic rules | Ứng dụng theo Spring Cloud Alibaba cần policy/rule Sentinel |
| **MSE Microservices Governance** | Managed console policy như concurrency isolation, circuit breaking, throttling | ACK/ECS apps đã onboard MSE Governance và edition hỗ trợ |
| **MSE Cloud-native Gateway** | Route timeout/retry/quota trước backend | Bảo vệ hop ingress tới service backend |

Nếu bật **Feign CircuitBreaker + Resilience4j**, **Sentinel** và **MSE Governance** cùng lúc nhưng không có ownership, một request có thể bị chặn/timeout ở nhiều nơi; metrics sẽ rất khó giải thích. Thiết kế bảng **chủ sở hữu mỗi policy** trước khi bật.

## 6. Stack Spring Cloud Alibaba và các dependency phù hợp

### 6.1. Ma trận phiên bản tham chiếu năm 2026

Theo Spring Cloud Alibaba release notes:

| SCA release train | Spring Cloud | Spring Boot | Sentinel trong BOM |
| --- | --- | --- | --- |
| **2025.0.0.0** | **2025.0.0** | **3.5.0/3.5.x** | **1.8.9** |
| **2025.1.0.0** | **2025.1.0** | **4.0.0/4.0.x** | **1.8.9** |

Trong lab chọn **Boot 3.5.0 + Spring Cloud 2025.0.0 + SCA 2025.0.0.0 + Java 21** để các đoạn cấu hình thuộc một release train. Với production, đối chiếu bản patch/security đã phê duyệt; bảng này minh họa release published, không ép phải dùng bản patch đầu tiên.

**Không copy Spring Boot 2.x + Hystrix/Ribbon defaults vào ứng dụng 2025.x.** Spring Cloud LoadBalancer, CircuitBreaker/Resilience4j và Sentinel có autoconfiguration và version behavior khác.

### 6.2. Maven BOM dùng chung cho services

~~~xml
<!-- Maven dependencies minh họa, import Boot parent ở project thực. -->
<properties>
  <java.version>21</java.version>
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
~~~

Cho **Nacos discovery + Feign**:

~~~xml
<dependency>
  <groupId>com.alibaba.cloud</groupId>
  <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-openfeign</artifactId>
</dependency>
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-loadbalancer</artifactId>
</dependency>
~~~

**Không nhất thiết phải bật cả Sentinel và Resilience4j**. Chọn một đường minh họa:

- Nhánh **A**: thêm **spring-cloud-starter-alibaba-sentinel** và cấu hình Sentinel rules.
- Nhánh **B**: thêm **spring-cloud-starter-circuitbreaker-resilience4j** (hoặc non-reactive module phù hợp release train) và Resilience4j Bulkhead/Retry artifacts theo dependency management, rồi test chúng đã thực sự được kích hoạt.
- Nhánh **C**: onboard MSE Microservices Governance với agent/edition phù hợp; không tự cho rằng Nacos discovery starter làm governance rules hoạt động.

Một service có thể dùng nhiều cơ chế khi có lý do rõ, nhưng **tránh xếp chồng mặc định từ ba framework**. Ghi đầy đủ dependency tree và owners khi review.

### 6.3. Điểm đặc biệt của OpenFeign 2025.x

Theo Spring Cloud OpenFeign:

- **spring.cloud.openfeign.client.config.<name>.connectTimeout** và **readTimeout** nhận **milliseconds**.
- **OpenFeign Spring Cloud tạo Retryer.NEVER_RETRY theo mặc định**, khác default retry behavior của core Feign. Không giả định Feign tự retry I/O errors ba lần.
- Khi **Spring Cloud CircuitBreaker** có trên classpath và **spring.cloud.openfeign.circuitbreaker.enabled=true**, Feign methods được wrap; có fallback/fallbackFactory và circuit breaker naming.
- **connectTimeout/readTimeout không phải total multi-attempt budget**.
- Spring Cloud OpenFeign là **feature-complete** (Spring hướng tới HTTP Service Clients cho các tính năng mới), nhưng vẫn có thể dùng trong stack được hỗ trợ; không cần migrate công cụ ngay để chỉ cấu hình timeout.

### 6.4. Dùng Nacos service name đúng cách

Ví dụ logical name **inventory-service**:

~~~java
@FeignClient(name = "inventory-service", contextId = "inventoryClient")
public interface InventoryClient {
    @GetMapping("/api/inventory/availability/{sku}")
    Availability getAvailability(@PathVariable("sku") String sku);
}
~~~

Ứng dụng bật **@EnableFeignClients** trong Spring Boot configuration theo module package. Tên **inventory-service** được Nacos/LoadBalancer resolve thành provider endpoint; Nacos không proxy HTTP request.

Nếu consumer thấy **No instances available** hoặc **UnknownHostException**, kiểm tra namespace/group/service, Nacos client, LoadBalancer và network trước khi tăng read timeout. **Timeout không sửa được sai service identity**.

## 7. Cấu hình OpenFeign timeout và đường gọi read-only

### 7.1. application.yml cho inventory và pricing

~~~yaml
server:
  port: 18090
spring:
  application:
    name: order-service
  cloud:
    nacos:
      discovery:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: ORDER_PLATFORM
    openfeign:
      client:
        config:
          inventory-service:
            connectTimeout: 150
            readTimeout: 300
            loggerLevel: basic
          pricing-service:
            connectTimeout: 100
            readTimeout: 200
            loggerLevel: basic
          payment-service:
            connectTimeout: 150
            readTimeout: 500
            loggerLevel: basic
~~~

**Đơn vị là milliseconds theo Spring Cloud OpenFeign**. Mỗi tên config phải khớp client name/context ID theo Feign client mà project sử dụng; xác minh thực tế qua tests/effective properties. Một số cấu hình theo contextId và feign name có thể khác khi nhiều clients cùng service name.

Không sao chép cùng readTimeout vào mọi API: payment mutation với status query, read-only pricing và inventory reservations có đặc tính khác. **Connect timeout 150 ms** có thể quá thấp ở network cross-region/TLS handshake; đây chỉ là lab để đo, phải benchmark p95/p99 trong VPC thật.

### 7.2. EnableFeignClients và clients

~~~java
package com.example.shop.order;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
~~~

~~~java
package com.example.shop.order;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(name = "pricing-service")
public interface PricingClient {
    @GetMapping("/api/prices/{sku}")
    PriceQuote quote(@PathVariable("sku") String sku);
}

// PriceQuote là DTO ứng dụng cần định nghĩa và tương thích JSON.
~~~

~~~java
@FeignClient(name = "inventory-service")
public interface InventoryClient {
    @GetMapping("/api/inventory/availability/{sku}")
    Availability availability(@PathVariable("sku") String sku);
}
~~~

**Các snippet là những mảnh của dự án**, không phải một file Java chứa nhiều public classes. Import DTO, kiểm tra API schema/security headers và Nacos group trước khi chạy.

### 7.3. OpenFeign retry mặc định và tránh retry hai nơi

Theo Spring Cloud OpenFeign chính thức, Bean **Retryer.NEVER_RETRY** được Spring Cloud tạo theo mặc định (khác core Feign). Do đó:

- Nếu **chưa cấu hình Retryer riêng**, OpenFeign không tự retry I/O theo core default.
- Nếu dùng một **Resilience4j Retry** bên ngoài, hiểu rằng nó là người quản lý retry.
- Nếu kích hoạt Feign Retryer và Resilience4j Retry đồng thời, phải tính tổng attempts.
- Nếu **MSE Gateway** cũng retry route, cần kiểm soát tổng attempts ở cả các tầng.

**Không bật circuit breaker và retry chỉ vì thư viện đã nằm trên classpath.** Phải có test xác minh behavior, tên instance và exception classes tương ứng.

### 7.4. Phân biệt HTTP client timeout và time budget

Trong ví dụ **inventory-service** có readTimeout 300 ms:

~~~text
Client attempt 1:
  connect + response <= client-specific timeout behavior

Retry if allowed:
  short backoff + attempt 2

Total operation:
  can exceed 300 ms unless explicitly bounded
~~~

OpenFeign connectTimeout/readTimeout có nghĩa riêng theo HTTP client được chọn; không có một property duy nhất bảo đảm total 300 ms qua hai retries. Khi dùng Spring Cloud CircuitBreaker TimeLimiter, xem cách wrapper thực thi và khả năng cancellation trên blocking HTTP client; không cho rằng TimeLimiter có thể tự rollback server-side work.

### 7.5. HTTP Service Client/RestClient là lựa chọn khác

Với Spring Framework, có thể dùng **RestClient.Builder** load-balanced:

~~~java
@Bean
@LoadBalanced
RestClient.Builder serviceRestClientBuilder() {
    return RestClient.builder();
}
~~~

Khi muốn set timeout cho RestClient, chọn đúng **ClientHttpRequestFactory** (JDK HttpClient, Apache HttpClient5 hoặc Reactor Netty) và cấu hình **connection/read/response timeout trên thư viện đó**. **RestClient không dùng các property spring.cloud.openfeign...** ở trên.

## 8. Resilience4j: cấu hình circuit breaker, retry và semaphore bulkhead

### 8.1. Chọn một kiểu tích hợp cho lab

Để tránh nhầm:

- **Resilience4j standalone/Spring Boot3 AOP** dùng annotations như **@Retry, @CircuitBreaker, @Bulkhead** nếu import **resilience4j-spring-boot3** và starter AOP.
- **Spring Cloud CircuitBreaker Resilience4j** dùng abstraction/factory và có khả năng auto-wrapping bulkhead theo classpath.
- Có thể dùng **Resilience4j Java decorators** để quy định rõ thứ tự, tránh phụ thuộc AOP.

Trong lab này, chọn **Resilience4j standalone decorators** cho một method đọc giá để dễ kiểm soát *một retry policy* và kiểm thử isolated. MSE Governance và Sentinel **không bật trên cùng route** lúc đo baseline này.

### 8.2. Mẫu properties cho Spring Boot 3

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      pricingRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 50
        minimumNumberOfCalls: 20
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 250ms
        waitDurationInOpenState: 5s
        permittedNumberOfCallsInHalfOpenState: 3
  retry:
    instances:
      pricingRead:
        maxAttempts: 2
        waitDuration: 50ms
      paymentCapture:
        maxAttempts: 1
  bulkhead:
    instances:
      pricingRead:
        maxConcurrentCalls: 12
        maxWaitDuration: 0ms
      paymentCapture:
        maxConcurrentCalls: 4
        maxWaitDuration: 0ms
  timelimiter:
    instances:
      pricingRead:
        timeoutDuration: 600ms
        cancelRunningFuture: true
~~~

**Cực kỳ quan trọng:** Các properties chỉ có tác dụng khi library/integration thật sự sử dụng **instance names** đó. Cấu hình tên instance trong YAML **không tự bọc mọi Feign call** chỉ vì YAML tồn tại. Đoạn programmatic ở dưới tạo config riêng; **không dùng song song cả hai rồi cho rằng cùng một instance** nếu chưa wire registries.

**TimeLimiter** trên asynchronous/future/reactive operation là một **logical timeout**: khi CompletableFuture bị cancel hoặc caller hết hạn, blocking HTTP/DB call vẫn có thể tiếp tục nếu không hỗ trợ interruption/cancellation. **Always set underlying transport timeouts** và business idempotency.

### 8.3. Ví dụ Java decorators với thứ tự tường minh

~~~java
import java.time.Duration;
import java.util.function.Supplier;
import feign.FeignException;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;

// Fragment trong service class, pricingClient được inject.
Bulkhead bulkhead = Bulkhead.of("pricingRead",
    BulkheadConfig.custom()
        .maxConcurrentCalls(12)
        .maxWaitDuration(Duration.ZERO)
        .build());

Retry retry = Retry.of("pricingRead",
    RetryConfig.custom()
        .maxAttempts(2)  // Gồm attempt đầu, tức chỉ tối đa 1 retry
        .waitDuration(Duration.ofMillis(50))
        .retryOnException(error ->
            error instanceof FeignException
            && ((FeignException) error).status() == 503)
        .build());

CircuitBreaker breaker = CircuitBreaker.of("pricingRead",
    CircuitBreakerConfig.custom()
        .slidingWindowSize(50)
        .minimumNumberOfCalls(20)
        .failureRateThreshold(50)
        .waitDurationInOpenState(Duration.ofSeconds(5))
        .build());

Supplier<PriceQuote> once = () -> pricingClient.quote("SKU-001");
Supplier<PriceQuote> guardedAttempt =
    Bulkhead.decorateSupplier(bulkhead, once);
Supplier<PriceQuote> boundedRetry =
    Retry.decorateSupplier(retry, guardedAttempt);
Supplier<PriceQuote> completeOperation =
    CircuitBreaker.decorateSupplier(breaker, boundedRetry);

PriceQuote quote = completeOperation.get();
~~~

Giải thích:

- Bulkhead bọc **mỗi attempt**, vì vậy permits được trả sau từng attempt; backoff 50 ms không giữ permits.
- Retry tối đa **2 attempts tổng cộng**, chỉ khi FeignException status=503; **không retry BulkheadFullException**, lỗi 400/401 hoặc payment mutations.
- Circuit breaker ở ngoài đếm **kết quả logical operation**, không phải từng HTTP attempt.
- Nếu cần **total deadline**, phải thêm outer deadline-aware guard và giảm attempt timeouts theo remaining budget. Code trên **chưa giới hạn tuyệt đối wall-clock**.
- Không dùng code này nguyên trạng cho production mà thiếu metrics, retry budget, circuit slow-call criteria, Nacos/auth config và exception mapping.

### 8.4. Resilience4j annotation aspects không nhất thiết theo thứ tự hình vẽ

Theo tài liệu Resilience4j Spring Boot3, aspect order mặc định được mô tả gần như:

~~~text
Retry (
  CircuitBreaker (
    RateLimiter (
      TimeLimiter (
        Bulkhead ( Function )
      )
    )
  )
)
~~~

Đây có nghĩa **outer Retry** có thể nhìn và retry các exceptions từ wrappers bên trong tùy predicate. Nếu muốn breaker đếm một operation gồm 2 attempts, có thể cần **programmatic decoration** hoặc cấu hình aspect order. **Không copy sơ đồ section 5.2 thành giả định tự động của @Retry + @CircuitBreaker**.

### 8.5. Thread-pool bulkhead và asynchronous futures

~~~yaml
resilience4j:
  thread-pool-bulkhead:
    instances:
      reportExport:
        coreThreadPoolSize: 2
        maxThreadPoolSize: 2
        queueCapacity: 4
~~~

Đối với tác vụ I/O lâu, sử dụng asynchronous API với bounded queue và deadline, chọn thread-pool isolation nếu cần. Với WebFlux/Reactive pipelines, việc block event-loop sẽ phá concurrency; reactive Resilience4j bulkhead thường dựa trên semaphore và cần tuân cancellation/backpressure semantics.

### 8.6. Có nên để circuit breaker health thành liveness?

Không. Circuit breaker OPEN có thể là **hoạt động bảo vệ bình thường** khi downstream lỗi, nhưng Pod order-service vẫn sống và có thể phục vụ endpoints khác. Nếu Kubernetes liveness báo DOWN dựa trên circuit state, ACK có thể restart toàn bộ Pods, gây connection/retry storms.

Nếu cần expose health của dependency, dùng **readiness/metrics/alerts theo policy** và không biến mọi trạng thái degraded thành restart trigger.

## 9. Spring Cloud Alibaba Sentinel: flow control, degrade và concurrency isolation

### 9.1. Sentinel điều khiển tài nguyên nào?

**Sentinel** bảo vệ resource như URL, method hoặc outbound client call. Spring Cloud Alibaba cung cấp starter và annotation **@SentinelResource**, flow rules, degradation/circuit breaking rules, system protection, parameter flow và integrations được tài liệu hỗ trợ.

| Sentinel capability | Cơ chế | Liên quan tới bài |
| --- | --- | --- |
| **Flow control** | Hạn chế QPS hoặc concurrency theo resource/rule | Tránh traffic tăng vượt capacity |
| **Degrade/circuit breaking** | Từ chối call khi slow/failure condition theo window | Fail-fast khi downstream unhealthy |
| **System protection** | Giới hạn dựa trên load/RT/threads/entry QPS theo server rule | Bảo vệ process khi resource pressure |
| **Hot parameter** | Điều tiết requests theo argument/key | Ngăn một SKU/tenant hot |
| **Block handler** | Kết quả khi Sentinel từ chối | Trả status phù hợp thay vì lỗi mặc định |
| **Fallback** | Kết quả khi method lỗi theo annotation semantics | Business response degraded |

**Sentinel resource QPS != payment provider concurrency**; nếu call mất 8 giây, flow QPS thấp vẫn có thể tồn nhiều calls in-flight. Dùng thread/concurrency isolation khi cần bảo vệ threads.

### 9.2. Maven starter và resource

~~~xml
<dependency>
  <groupId>com.alibaba.cloud</groupId>
  <artifactId>spring-cloud-starter-alibaba-sentinel</artifactId>
</dependency>
~~~

Ví dụ **resource định danh ổn định**, không chứa orderId:

~~~java
import com.alibaba.csp.sentinel.annotation.SentinelResource;
import com.alibaba.csp.sentinel.slots.block.BlockException;

@Service
public class PricingLookupService {
    private final PricingClient pricingClient;

    public PricingLookupService(PricingClient pricingClient) {
        this.pricingClient = pricingClient;
    }

    @SentinelResource(
        value = "pricing-lookup",
        blockHandler = "onBlock",
        fallback = "onFailure")
    public PriceQuote quote(String sku) {
        return pricingClient.quote(sku);
    }

    public PriceQuote onBlock(String sku, BlockException ex) {
        // PriceQuote.degraded(...) là DTO factory do ứng dụng định nghĩa.
        return PriceQuote.degraded(sku, "SERVICE_BUSY");
    }

    public PriceQuote onFailure(String sku, Throwable error) {
        return PriceQuote.degraded(sku, "UPSTREAM_UNAVAILABLE");
    }
}
~~~

**Ví dụ Java minh họa cơ chế**, cần định nghĩa PriceQuote, imports và module packages; không copy vào production khi chưa xem phép dùng cached price có hợp lệ. **blockHandler** cho các Sentinel **BlockException**, **fallback** cho method exception; chú ý các exceptions được Sentinel xử lý và quy tắc riêng với hai handlers. Đừng dùng fallback cho payment capture để trả trạng thái CAPTURED giả.

### 9.3. Rule flow control đơn giản

Ví dụ rule local:

~~~java
import java.util.List;
import com.alibaba.csp.sentinel.slots.block.RuleConstant;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;

FlowRule rule = new FlowRule("pricing-lookup");
rule.setGrade(RuleConstant.FLOW_GRADE_QPS);
rule.setCount(20); // 20 QPS ở phạm vi rule/caller theo Sentinel
FlowRuleManager.loadRules(List.of(rule));
~~~

**Không dùng FlowRuleManager.loadRules trong từng request.** Nó thay tập rules trong process; ví dụ là cách khởi tạo/test lab, không phải cơ chế distributed global quota bền. Trong production cần rule ownership, persistence/dynamic datasource và rollout; nếu có 10 Pods mỗi Pod limit 20 QPS, tổng traffic có thể đến **~200 QPS** nếu phân phối đều, không phải 20 QPS toàn cluster.

### 9.4. Sentinel degrade khác timeout HTTP

Sentinel có thể mở circuit/degrade dựa trên slow response/error ratio theo **cửa sổ quan sát và minimum request count**. Nó không đặt socket read timeout của Feign bằng cách tự động.

Ví dụ:

~~~text
Feign pricing readTimeout: 200 ms
Sentinel slow-response threshold: 250 ms
Sentinel degrade duration: 5 s
~~~

Nếu mọi call bị Feign timeout sau 200 ms, Sentinel rule dựa trên slow threshold 250 ms **có thể không đo theo ý định**; nhưng các timeouts vẫn có thể được ghi nhận thành errors tùy rule exception statistics. Cần phối hợp thresholds và chứng minh bằng metrics, không bật cả hai mà không test.

### 9.5. Dynamic rules và Nacos Config

Theo **Spring Cloud Alibaba Sentinel Advanced Guide 2025.x**, Sentinel có thể dùng **Nacos data source** để tải rules động:

~~~yaml
spring:
  cloud:
    sentinel:
      datasource:
        rules:
          nacos:
            server-addr: ${NACOS_SERVER_ADDR}
            data-id: order-service-sentinel-rules
            group-id: SENTINEL_RULES
            data-type: json
            rule-type: flow
~~~

**Chỉ minh họa cấu trúc property**, không phải file cấu hình hoàn chỉnh của mọi branch SCA. Cần bổ sung data source implementation dependency/phương thức xác thực theo version và đảm bảo JSON schema tương ứng rule-type. Nacos dùng **naming/discovery** không có nghĩa tự publish flow rules; đây là một tính năng Nacos Config/Sentinel datasource riêng.

Nếu datasource lỗi lúc startup, một số integrations **chỉ log lỗi** mà vẫn cho ứng dụng chạy: phải kiểm tra **effective rules/metrics**, không coi Spring Boot Running là bằng chứng flow rule đã được load.

### 9.6. Sentinel Dashboard không phải production governance tự động

Sentinel Dashboard giúp quan sát resources/rules trong các bản tương thích, nhưng:

- Cần bảo vệ dashboard endpoint, credentials, network.
- Rule tạo bằng dashboard có thể **không bền khi restart** nếu thiếu datasource/persistence.
- Tên resource có cardinality lớn (per order ID) tăng metadata/log load.
- Nếu đã dùng **MSE Microservices Governance**, ưu tiên chọn một nguồn quản lý rules được phê duyệt, tránh thay rule tại cả Dashboard và MSE console không kiểm soát.

### 9.7. So sánh Sentinel và Resilience4j trong một quyết định

| Điều kiện | Sentinel | Resilience4j |
| --- | --- | --- |
| Cần Nacos dynamic resource rules | Có tích hợp thích hợp | Tự tích hợp dynamic config nếu muốn |
| Per-method semaphore bulkhead | Sentinel thread/concurrency isolation theo resource/rule | SemaphoreBulkhead API rõ ràng |
| Thread-pool bulkhead tách threads | Không lấy flow rule làm thay thế executor isolation | FixedThreadPoolBulkhead/ThreadPoolBulkhead |
| Programmatic wrapper ordering | Resource entry/rule semantics | Decorator order có thể điều khiển tường minh |
| Circuit breaker | Degrade rules | CircuitBreaker with sliding window |
| Retry | Không tự thay thế application retry budget | Retry module |
| Managed console policy | MSE Governance riêng khi onboard | Application-driven/YAML/actuator/metrics |

**Bảo vệ tốt là chính sách thống nhất**, không phải đếm số framework. Có thể dùng Sentinel flow control và một HTTP client timeout nhưng không cần bật thêm toàn bộ Resilience4j retry/circuit stack cho cùng call.

## 10. Alibaba Cloud MSE: Gateway policy khác Microservices Governance

### 10.1. MSE Cloud-native Gateway timeout

Theo **Microservices Engine Configure a timeout policy** (11/03/2026):

1. Mở **MSE → Cloud-native Gateway → Gateways → gateway → Routes**.
2. Chọn route backend, mở **Policies → Timeout**.
3. Đặt timeout period phù hợp backend p99 và caller budget.
4. Nếu backend vượt timeout, Gateway trả **504**.
5. **Timeout=0 hoặc disable route timeout** tương đương đợi vô hạn theo policy này; không nên dùng cho REST thông thường.

**Lưu ý:** Giá trị trong Gateway là **route-level**. Feign connect/readTimeout trong order-service, outbound payment API, DB connection pool và business operation deadline vẫn phải được cấu hình riêng.

### 10.2. MSE Cloud-native Gateway retry

Theo **Configure a retry policy** (25/08/2026), MSE Gateway có thể retry theo:

- HTTP **5xx**: có thể bao gồm connection failure/reset/read timeout theo tài liệu.
- **reset**, **connect-failure**, **refused-stream**.
- **retriable-status-codes** do operator nhập.
- gRPC status như unavailable/resource-exhausted/deadline-exceeded trong loại route tương ứng.

Trong console:

~~~text
MSE → Cloud-native Gateway → Gateways → Routes
  → select route → Policies → Retry
  Retry Times: 0..10, recommendation <=2
  Retry Condition: selected known-safe conditions
  Retry Status Codes: only for retriable-status-codes
~~~

**Một chi tiết dễ bị bỏ qua:** Tài liệu tháng 08/2026 nói rằng khi **disable custom retry policy**, gateway có thể **quay về cấu hình retry mặc định nội bộ (2 retries)**. Vì vậy **tắt một custom rule không đồng nghĩa đã vô hiệu hóa mọi retry thực tế**. Phải dùng cấu hình cụ thể được sản phẩm hỗ trợ và test tổng attempts trên wire/trace. Giá trị **Retry Times=0** trong một rule enabled được tài liệu mô tả là tắt retries theo rule đó; cần xác nhận implementation của gateway đã chọn.

### 10.3. Không retry POST tiền/đặt hàng ở Gateway mà không hiểu outcome

Gateway chỉ biết HTTP response/reset, thường **không biết transaction trong payment-service đã COMMIT hay chưa**. Nếu route bao gồm POST /capture hoặc POST /reserve:

- Mặc định không cho gateway retry sau **read timeout** nếu idempotency không được chứng minh.
- Có thể retry request chưa tới backend một cách chọn lọc, nhưng xác định chắc **không được gửi tới server** không phải lúc nào cũng khả thi.
- Truyền và kiểm tra **Idempotency-Key** end-to-end, có RDS/provider-side uniqueness.
- Với state UNKNOWN, trả pending và tra status, không gửi charge mới mù.

**Không có luật chung “retry 5xx luôn an toàn”.** Quyết định phải theo resource method, business semantics và dạng kết nối failure.

### 10.4. MSE Microservices Governance concurrency isolation

Theo tài liệu **Configure isolation rules** (14/08/2025):

- Yêu cầu **MSE Enterprise Edition** và **Microservices Governance đã bật** cho ứng dụng.
- Có thể giới hạn số **concurrent threads/requests** trên interface/dependency.
- Khi dependency chậm làm concurrent calls tăng vượt threshold, rules **từ chối vượt ngưỡng** thay vì chồng lên stack.
- Console theo luồng **Microservices Governance → Application Governance → API Details/Traffic management → Concurrency Isolation**.

Ví dụ:

~~~text
inventory-service /api/inventory/availability
  allowed concurrent calls: 30
payment-service /api/payment/capture
  allowed concurrent calls: 6
~~~

**Thông số ví dụ không phải default MSE.** Isolation rule này chỉ có hiệu lực với workloads đã thực sự onboard agent/edition tương thích; chỉ đăng ký Nacos trong MSE **không tự bật governance**.

### 10.5. MSE Microservices Governance circuit breaking

Theo **Configure circuit breaking rules** (27/08/2026):

- Theo dõi **slow-call ratio hoặc error/abnormal ratio**, minimum requests và statistical window.
- **CLOSED → OPEN → HALF_OPEN**; sau cooldown cho probe, có khả năng progressive recovery theo cấu hình.
- Nhắm vào **weak dependencies** mà ứng dụng chấp nhận fallback/temporary unavailability.
- Với payment critical dependency không thể giả thành công, không biến breaker failure thành “PAID”; nên fail rõ hoặc xử lý state PENDING qua durable workflow.

**MSE governance breaker khác Gateway retry và khác Nacos discovery.** Tránh điều chỉnh cùng lúc threshold của MSE breaker, Sentinel degrade và Resilience4j breaker trên cùng resource khi chưa có owner/metrics mapping.

### 10.6. Application governance và Gateway đều là những hop khác nhau

~~~mermaid
flowchart LR
    GW["MSE Gateway: route timeout/retry"] --> ORDER["order-service"]
    ORDER --> GOV["MSE Governance: downstream isolation/breaker"]
    GOV --> FEIGN["Feign client timeout"]
    FEIGN --> INV["inventory-service"]
~~~

Một request ở Gateway có thể được retry lại **toàn bộ order-service processing**, ngay cả khi order-service bản thân đã retry pricing/inventory. Vì thế cần một **retry ownership matrix**:

| Operation | Gateway retry | Application retry | Bulkhead owner | Business fallback |
| --- | --- | --- | --- | --- |
| GET /products | Có thể 1 retry | 0 hoặc 1 (không đồng thời vô điều kiện) | Product/read pool | Cache/stale được gắn nhãn |
| GET /inventory/availability | Thường 0 tại Gateway | Tối đa 1 retry có budget | Inventory bulkhead | UNKNOWN |
| POST /inventory/reserve | 0 nếu chưa có idempotency contract | Chỉ khi có key/outcome check | Inventory writer pool | PENDING/fail rõ |
| POST /payment/capture | 0 | 0 blind retry | Payment bulkhead | PENDING/status lookup |
| GET /analytics/report | Có thể fail fast | Không cần synchronous retry | Analytics riêng | 202 async job nếu đã lưu |

Các chính sách là **gợi ý thiết kế học tập**, phải được owner phê duyệt dựa trên traffic, business semantics, data integrity và khả năng của route/API.

## 11. Phối hợp tài nguyên và timeout trên ECS/ACK

### 11.1. Mạng và discovery không phải ứng dụng resiliency

Trong Alibaba Cloud, một service call có thể đi qua:

~~~text
order-service Pod
  → Nacos/LoadBalancer resolves provider IP
  → VPC/CNI/Security Group
  → inventory-service Pod or ECS
  → HikariCP/RDS or Tair/OSS
~~~

Những yếu tố gây lỗi có thể khác nhau:

- **No instances available**: sai service name/namespace/group, instance unhealthy, discovery cache rỗng.
- **Connection refused**: IP/port không listen, Pod stop.
- **Connect timeout**: VPC/SG/route/CNI/DNS/network path.
- **Read timeout**: server quá tải, backend RDS slow query hoặc blocking dependency.
- **BulkheadFullException**: giới hạn concurrent calls tại caller.
- **CallNotPermittedException**: circuit breaker OPEN.
- **HTTP 429**: provider/gateway đã load shed theo quota.
- **HTTP 504**: gateway/proxy chờ backend hết timeout.

**Không tăng read timeout để sửa lỗi sai namespace Nacos hoặc Security Group.** Làm vậy chỉ khiến request giữ thread lâu hơn.

### 11.2. Timeout và connection pool tới RDS

Giả sử 20 order-service Pods, mỗi Pod:

~~~text
HTTP threads max:            100
Payment bulkhead permits:      6
Inventory bulkhead permits:   20
Hikari maximumPoolSize:       15
Rolling update overlap:      +25% Pods possible
~~~

Potential Hikari connections steady-state ≈ **20 × 15 = 300**, lúc rollout có thể ≈ **25 × 15 = 375**. Đó là upper bound, chưa cộng inventory-service, payment-service, monitoring hoặc DMS/DBA connections.

**Không để số bulkhead permits = tổng số DB connections** một cách máy móc; mỗi HTTP call có thể giữ không hoặc nhiều DB connections tùy transaction. Hãy kiểm tra Hikari **active, idle, pending**, RDS CPU/IOPS/locks và request context.

### 11.3. Retry có thể làm quá tải Tair, OSS và payment provider

| Downstream | Timeout thường cần tính | Retry nguy hiểm ở đâu? |
| --- | --- | --- |
| RDS MySQL | Connection acquire, transaction/statement, deadlock budget | Blind duplicate INSERT/reserve |
| Tair cache | Connect/read, cache fallback TTL | Cache stampede, stale data |
| OSS | Connect/read/write, multipart upload idempotency | Tải lại toàn object, phát sinh egress |
| HTTP payment | TLS/response, provider deadline | Double charge khi outcome unknown |
| RocketMQ/Kafka producer | Send acknowledgement, broker availability | Duplicate events không có event_id |
| Function Compute invocation | Function timeout, concurrency quota | 429 throttling, retry storm |
| External SaaS | Rate quota, Retry-After, outages | Bị khóa tài khoản hoặc tăng bill |

**Khi làm việc với OSS**, retry GET có thể chấp nhận hơn retry upload/create object, nhưng cần object key/version, etag/checksum và giới hạn bytes/network. **Một request timeout không đồng nghĩa dữ liệu chưa được ghi vào OSS**.

### 11.4. Application pods và graceful drain

Khi rolling update ACK:

1. Pod nhận **SIGTERM**, readiness giảm, ngừng nhận requests mới.
2. Nacos client/MSE governance giảm route tới instance theo cơ chế hỗ trợ.
3. Application drain các requests đang chạy trong grace period.
4. HTTP clients giữ timeouts và stop retries khi deadline hết.
5. Worker outbox/Kafka consumers hoàn thành hoặc nhường in-flight messages theo ACK/offset protocol.
6. Pod đóng resource pools/HTTP connections.

~~~yaml
# Fragment Kubernetes Deployment cho LAB, không apply nguyên trạng.
spec:
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: order-service
          image: registry.example.invalid/shop/order-service:lab-v1
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "2"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 18090
            periodSeconds: 5
~~~

**Grace period 90 giây không thay readTimeout của Feign và không tự hủy payment capture đang chạy**. Chọn theo transaction deadlines, Nacos propagation, traffic drain và HPA lifecycle; không kill mạnh trong lúc critical side effects không thể cancel.

### 11.5. ACK HPA và bulkhead tính theo maxReplicas

Nếu **maxReplicas=30**, per-Pod payment bulkhead=6, potential in-flight payment calls = **180**. Khi payment provider chỉ cho tối đa 100 concurrency, cần:

- Hạn chế per-Pod permits (ví dụ **3** với 30 Pods → 90).
- Hoặc dùng global admission/limit ở gateway hoặc dependency layer.
- Hoặc tách payment workload thành một service có scale policy/quota khác.
- Đặt overload behavior rõ: fail fast 503/PENDING, không queue vô hạn.

**HPA tăng Pod không giải quyết một dependency đang timeout** nếu bottleneck là RDS hoặc third-party service. Nó có thể nhân số retries và kết nối.

### 11.6. ALB/MSE Gateway và request buffering

Một số gateway/proxy có thể buffer hoặc retry requests theo route policy. Với large request bodies/uploads:

- Không retry POST có body lớn nếu backend đã nhận một phần dữ liệu mà không có idempotency.
- Không dùng synchronous 60-second API cho công việc có thể chạy 10 phút; trả 202 với **durable job ID** nếu business cho phép.
- Với streaming/WebSocket/gRPC, áp dụng deadline/cancel đúng protocol, không sao chép REST readTimeout máy móc.
- Tính **ingress queue wait** và **upstream retries** trong user-visible p99, không chỉ backend execution time.

### 11.7. Tách critical và non-critical dependencies

Không gộp tất cả external services vào một bulkhead:

~~~text
Critical:
  paymentCapture -> permits 4; no blind retry; PENDING/status lookup
  inventoryReserve -> permits 12; idempotency key; strict timeout

Optional:
  recommendation -> permits 20; cached fallback
  emailNotify -> durable outbox queue; async
  analytics -> Kafka/RocketMQ; backlog tolerated within retention
~~~

**Permits là con số giả định**, cần benchmark trên workload thực. Quan trọng là **mỗi failure domain có capacity và fallback riêng**, tránh email API chậm chiếm hết slots xử lý checkout.

## 12. Observability: từ user request đến từng attempt

### 12.1. Dashboard phải ghép nhiều loại thời gian và kết quả

| Metric | Đơn vị | Tại sao cần |
| --- | --- | --- |
| **End-to-end latency p95/p99** | ms | Từ Gateway/ingress tới response cho user |
| **Downstream attempt duration** | ms | Từng HTTP attempt tới service đích |
| **Backoff/queue wait duration** | ms | Thời gian không xử lý nhưng vẫn tiêu deadline |
| **Connection acquisition duration** | ms | Pool có bị cạn không |
| **Total attempts per logical request** | lần | Phát hiện retry amplification |
| **Retry rate per operation** | retries/s hoặc % | Đo workload ẩn tăng thêm |
| **Circuit breaker state/opens** | state/count | Phát hiện fail-fast và recovery |
| **Bulkhead available permits/rejected** | count, rate | Phát hiện isolation limit |
| **Rate limiter rejected** | count, rate | Quota/load shedding |
| **HTTP 429/502/503/504 by route** | rate/% | Phân biệt overload/gateway/timeouts |
| **RDS/Tair/OSS/downstream p95/CPU** | ms,% | Xác định bottleneck gốc |
| **Idempotency duplicate/conflict outcomes** | count | Business correctness |

**Metric “retry success” cao không nhất thiết tốt**. Nếu 70% requests phải retry để thành công, underlying service đang có lỗi nghiêm trọng và bill/capacity có thể tăng.

### 12.2. ARMS/SLS/CloudMonitor và MSE policy metrics

Khi dùng Alibaba Cloud:

- **ARMS** theo dõi service maps, distributed traces, dependency p95/p99, exceptions và thread profiles theo mức tích hợp.
- **SLS** thu structured logs với traceId, service/instance, operation, attempt number, error category và deadline remaining.
- **CloudMonitor** cho ALB/MSE Gateway/ECS/ACK/RDS resource metrics và alerting tương ứng.
- **MSE Governance console** có interface details: QPS, RT, concurrency, circuit/isolation rules khi đã onboard.
- **Sentinel Dashboard/Resilience4j Micrometer/Actuator** có metrics riêng; cần đối chiếu route/resource names và tags để hiểu ai từ chối.

Không giả định một dashboard tự kết nối tất cả nguồn. **Nacos service registry state** là membership, không chứng minh HTTP success. Cần điều tra cả network/data plane và business outcomes.

### 12.3. Trace mỗi attempt mà không log secrets

Ví dụ structured log minh họa:

~~~json
{
  "trace_id": "trace-001",
  "operation_id": "quote-1042",
  "caller": "order-service",
  "dependency": "pricing-service",
  "operation": "GET /api/prices/{sku}",
  "attempt": 2,
  "max_attempts": 2,
  "request_deadline_ms_remaining": 184,
  "attempt_timeout_ms": 150,
  "bulkhead": "pricingRead",
  "bulkhead_wait_ms": 0,
  "circuit_state": "CLOSED",
  "http_status": 200,
  "latency_ms": 102,
  "fallback_used": false
}
~~~

Đây là **log giả lập**, không phải output mặc định của ARMS/Resilience4j/MSE. Không log Authorization, Cookie, DB password, thông tin thẻ hoặc raw personal payload. Tags nên có **low cardinality**; dùng traceId/spanId cho correlation, không đưa từng orderId vào metric tag.

### 12.4. Phân biệt 504 từ Gateway và timeout từ client

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as MSE Gateway
    participant O as order-service
    participant P as pricing-service
    C->>G: GET /quote
    G->>O: Forward with route timeout 800 ms
    O->>P: Feign call, read timeout 1200 ms
    Note over G,P: 800 ms elapsed
    G-->>C: HTTP 504
    Note over O,P: O may still wait/call P
~~~

Đây là **policy mismatch**. Không có nghĩa caller đã hủy hoặc backend transaction rollback. Chỉnh internal total deadline **nhỏ hơn outer timeout có margin**, propagate cancellation nếu API hỗ trợ, và cấu hình transport timeouts.

### 12.5. Phân biệt bulkhead saturation với circuit open

| Quan sát | Nhiều khả năng | Ưu tiên |
| --- | --- | --- |
| Bulkhead rejected tăng, circuit CLOSED, CPU/DB cao | Capacity contention | Giảm concurrency, profile downstream |
| Circuit OPEN, network calls giảm | Dependency lỗi/slow ratio | Điều tra root cause, không bypass breaker |
| Retry attempts cao, success thấp | Retry storm | Giảm retries, backoff, restore target |
| Gateway 504 nhưng backend logs success | Outer timeout ngắn/ambiguous commit | Deadline alignment, idempotency |
| Feign connect timeout, Nacos list bình thường | SG/VPC/Pod IP/TLS/network | Kiểm tra direct connectivity |
| Feign read timeout, RDS locks cao | Backend processing/DB | SQL/index, lock contention, capacity |
| Payment capture duplicates | Retry unsafe/idempotency bug | Stop retries, reconcile ledger |
| HPA tăng Pods nhưng 503 tăng | Shared downstream bão hòa | Global limit/capacity, scale-in có kiểm soát |

### 12.6. SLO và alert matrix

Đặt SLO theo **business endpoint**:

~~~text
quote GET:
  99% responses within 800 ms
  99.9% within 1500 ms
  stale pricing response only when labeled and TTL approved

checkout POST:
  no duplicate successful payment captures per operation_key
  outcome UNKNOWN/PENDING must be queryable
  99% initial response within 1500 ms (success or explicit pending)
~~~

**Con số là lab targets, không phải Alibaba Cloud SLA.** Đo cả failure responses, phân tách latency và availability: trả 503 trong 2 ms không đồng nghĩa SLO thành công.

| Trigger ví dụ | Owner | Điều cần làm |
| --- | --- | --- |
| End-to-end p99 > 1,5 s trong 10 phút | App/SRE | Trace critical path + deadline |
| Retry ratio > 20% trong 5 phút | App | Tìm target lỗi, giảm amplification |
| Bulkhead rejection > 5% cho payment | Payment owner | Check capacity, queue/retry, PENDING |
| Circuit OPEN liên tục trên pricing | Pricing team | Root cause + recovery probe |
| HTTP 504 gateway tăng | Platform/app | Route timeout vs backend |
| Accepted payment nhưng status UNKNOWN lâu | Business/on-call | Reconcile external provider |
| Hikari pending tăng > baseline | DBA/app | SQL/connection budget |
| MSE governance rule bất ngờ active | Platform | Kiểm tra change/audit |

Các ngưỡng minh họa, phải điều chỉnh theo SLO production; alert cần window, owner, severity và runbook, tránh tạo page storm vì circuit OPEN vài giây khi downstream đang tự hồi phục.

## 13. Bảo mật, phân quyền và chi phí khi áp resiliency

### 13.1. Retry có thể nhân chi phí và bề mặt tấn công

Một request thường xuyên retry không chỉ tăng HTTP traffic mà còn:

- Tăng RDS QPS/IOPS, locks và Hikari acquisition time.
- Tăng Tair operations và cache misses/stampede.
- Tăng OSS GET/PUT và network egress.
- Tăng Function Compute invocations hoặc third-party SaaS calls.
- Tăng ARMS tracing spans, SLS log ingestion và retained bytes.
- Làm MSE Gateway/backend connections cao hơn, tốn CPU và network.
- Có thể làm cạn quota của payment/email provider, gây account throttling.

Mô hình chi phí tương đối:

\[
C_{\mathrm{effective}}
\approx C_{\mathrm{initial\ attempts}}
+ C_{\mathrm{extra\ retry\ attempts}}
+ C_{\mathrm{compute/monitoring}}
+ C_{\mathrm{incident/reconciliation}}.
\]

Nếu logical rate \(R=1{,}000\) req/s và average attempts **1,4**, downstream nhận khoảng **1.400 attempts/s** thay vì 1.000. **Đây là phép tính tải**, không phải bảng giá Alibaba Cloud. Billing thực phụ thuộc service/edition/Region và kích thước payload.

### 13.2. MSE Governance và Gateway là các sản phẩm có điều kiện

- **MSE Cloud-native Gateway** có route timeout/retry policies, billing riêng theo instance/edition và traffic.
- **MSE Microservices Governance** cần onboarding cho ACK/ECS/ACS apps và edition/tính năng đủ điều kiện; không tự có khi chỉ mua MSE Nacos.
- **Sentinel tự quản lý** có chi phí vận hành Dashboard/dynamic datasource, dù library không thu managed governance charge.
- **Resilience4j** là thư viện trong application, nhưng dùng threadpool lớn/retries/logs vẫn tăng cloud resource usage.

Khi làm lab, không tạo mới MSE Enterprise instance hay nâng edition chỉ để chứng minh một bulkhead; có thể dùng Resilience4j local với Spring Boot và mô phỏng settings MSE trên giấy.

### 13.3. Ram role, network access và secrets

| Thành phần | Phân quyền/cấu hình cần | Không nên làm |
| --- | --- | --- |
| ACK/ECS app | RAM role theo workload, VPC/SG least privilege | Dùng root AccessKey trong application.yml |
| MSE Nacos registry | Namespace/group auth, private endpoint | Public registry không bảo vệ |
| MSE Gateway config | Phân quyền operator đổi route/retry/timeout | Cho mọi dev sửa payment retry policy |
| MSE Governance | Operator quyền sửa flow/circuit/isolation rules | Trộn policies không audit |
| Payment provider | Short-lived secrets/approved KMS/Secrets Manager | Log token/card number |
| SLS/ARMS logs | Redaction, access control, retention | Log full request bodies chứa PII |
| RDS | Least-privileged DB user, unique constraints | Mở network 0.0.0.0/0 cho “test” |

**Retry không được bỏ qua authentication**. Không retry HTTP 401/403 bằng cách tắt TLS verification hoặc fallback sang public endpoint. Nếu một credential sắp hết hạn, sửa refresh/token flow đúng, không nhân attempts sang API bị từ chối.

### 13.4. Header deadline và idempotency: chống giả mạo

Một client bên ngoài có thể gửi:

~~~text
X-Request-Deadline-Ms: 999999999999
X-Idempotency-Key: attacker-controlled
~~~

Không tin rằng client header hợp lệ:

1. Gateway **clamp deadline** tới maximum server policy và sinh internal correlation ID.
2. Deadline header có thể truyền qua mạng nội bộ nhưng phải xử lý clock skew và validation.
3. Idempotency key cần **scope theo authenticated principal/tenant + operation** để không hai người dùng có thể chiếm cùng key.
4. Lưu key và business outcome bền trong RDS hoặc provider-supported idempotency store.
5. Đặt TTL/retention phù hợp payment settlement và audit; không xóa quá sớm làm replay sau nhiều ngày lại tạo charge mới.
6. Không log key kèm token/PII hoặc biến nó thành chứng chỉ ủy quyền.

### 13.5. Bulkhead không thay quota theo tenant

Semaphore 20 permits có thể bị một tenant chiếm hết, làm các tenant khác cùng bị từ chối. Với multi-tenant SaaS:

- Rate limit/quotas ở Gateway theo **authenticated identity**.
- Fair queueing/priority cho critical operations.
- Pool isolation theo downstream hoặc tenant tier nếu workload cho phép.
- Không tạo metric tags per tenant nếu hàng triệu tenants gây high cardinality; dùng log sampling và aggregate groups.
- Hạn chế burst và backoff clients có Retry-After.

### 13.6. Change management cho resiliency rules

Trước khi đổi timeout/retry/bulkhead trên production:

1. Ghi **owner**, affected routes/services, version/edition, current/pending rules.
2. Ghi business impact (403/429/503/504, payment idempotency).
3. Có **canary target**, baseline p95/p99, success/attempt rates và load model.
4. Đổi từng policy nhỏ; không đồng thời tăng timeout, retries và maxReplicas.
5. Quan sát ARMS traces, MSE rules và logs từ caller/callee.
6. Có rollback rule, deadline và tiêu chí No-Go.
7. Audit hoạt động control-plane bằng ActionTrail/MSE logs theo khả năng sản phẩm.
8. Sau rollout kiểm tra **effective rules** chứ không chỉ YAML trong Git.

**Sửa timeout là thay đổi capacity**, vì mỗi request có thể giữ thread/connection lâu hơn. Tăng readTimeout 500 ms → 5 giây trong 500 req/s workload có thể làm in-flight tăng lớn theo Little's Law.

## 14. Runbook: xử lý timeout và retry storm trong production

### 14.1. Ưu tiên trước tiên là tính đúng đắn

| Ưu tiên | Hành động | Vì sao |
| --- | --- | --- |
| P0 | Xác định có duplicate payment/reserve không | Financial/data integrity |
| P0 | Tắt unsafe retries nếu nghi gây side effects trùng | Giảm thiệt hại đang diễn ra |
| P1 | Giữ RDS/provider trong ngưỡng capacity | Ngăn cascade |
| P1 | Phân biệt Gateway/Feign timeout với target failure | Chọn đúng layer sửa |
| P1 | Đo accepted vs completed logical requests | Tránh báo false recovery |
| P2 | Cải thiện p99/throughput | Phục hồi SLO |
| P2 | Giảm chi phí/extra attempts sau incident | Dọn cấu hình tạm |

### 14.2. Quy trình 12 bước

1. **Khởi tạo incident:** thời điểm UTC, trace IDs, affected routes, error codes, deploy/change history.
2. **Kiểm tra business correctness:** payment ledger, accepted orders, duplicate operation keys, ambiguous outcomes.
3. **Đo request rate và attempts:** original requests/s, retry attempts/s, upstream retries, downstream requests/s.
4. **Quan sát latency:** end-to-end p95/p99, per-attempt, queue wait và backoff.
5. **Phân loại lỗi:** connect timeout, read timeout, Gateway 504, 429, BulkheadFullException, CallNotPermittedException.
6. **Kiểm tra Nacos discovery/network:** service instances, group/namespace, IP:port routable, SG/VPC/CNI.
7. **Kiểm tra downstream:** RDS locks/QPS, Tair errors, payment provider status/Retry-After.
8. **Kiểm tra policy effective:** MSE Gateway retry/timeout, MSE Governance, Sentinel, Resilience4j, Feign configuration.
9. **Mitigate có kiểm soát:** stop unsafe retries, throttle, tighten bulkheads, circuit open/fail-fast khi phù hợp; không tăng timeouts vội.
10. **Khôi phục root cause:** sửa SQL/API/network/credentials hoặc provider capacity, stagger recovery.
11. **Kiểm chứng:** p95/p99 và success rate cải thiện, attempts giảm, circuit HALF_OPEN→CLOSED, business ledger khớp.
12. **Postmortem:** timeline, before/after config, SLO impact, cost delta, follow-up automated tests.

### 14.3. Cây quyết định troubleshooting

~~~mermaid
flowchart TD
    A["Timeout / HTTP 5xx surge"] --> B{"Duplicate business side effects suspected?"}
    B -- "Yes" --> C["Stop unsafe retry; reconcile ledger"]
    B -- "No" --> D["Inspect request/attempt ratio"]
    C --> D
    D --> E{"Gateway retries or route timeout?"}
    E -- "Yes" --> F["Compare MSE route policy and internal deadline"]
    E -- "No" --> G["Inspect Feign/Sentinel/Resilience4j policy"]
    F --> H{"Downstream saturated?"}
    G --> H
    H -- "Yes" --> I["Throttle/limit concurrency; fix RDS/API"]
    H -- "No" --> J{"Nacos/network/connect errors?"}
    J -- "Yes" --> K["Check registry, VPC/SG, IP and TLS"]
    J -- "No" --> L["Inspect slow call, queue wait, GC, logs"]
    I --> M["Canary change + business verification"]
    K --> M
    L --> M
~~~

### 14.4. Bảng triệu chứng và hành động

| Triệu chứng | Nguyên nhân có thể | Phản ứng ưu tiên |
| --- | --- | --- |
| Gateway 504 sau 800 ms, Feign timeout 1.200 ms | Outer deadline < inner | Căn chỉnh budgets, giảm retries |
| Gateway 5xx tăng sau bật retry | Retry loop nhân requests | Count attempts, disable effective retries theo policy |
| Tắt custom Gateway retry vẫn thấy retries | Internal default policy | Xem docs Gateway, cấu hình retry times=0 nếu supported, test |
| HTTP 429/Retry-After | Provider rate limited | Respect backoff; fail fast khi deadline không đủ |
| BulkheadFullException tăng | Dependency pool quá ít hoặc downstream chậm | Check per-Pod permits, queue/latency, RDS |
| Circuit OPEN liên tục | Error/slow ratio cao, recovery fail | Profile target; chỉ probe có hạn |
| Sentinel block nhiều, Feign healthy | Flow rule quá thấp/đột ngột | Review effective rule, owner, traffic |
| Timeout sau call có payment CAPTURED | Ambiguous commit | Idempotency/status lookup, không retry mù |
| Nacos service list có nhưng connect timeout | Bad Pod IP/SG/network | Direct endpoint testing |
| OpenFeign UnknownHostException | Thiếu LB, logical host bị resolve DNS | LoadBalancer starter, config |
| Thread pool saturated, CPU thấp | Blocking IO/long timeouts | Short deadlines, bounded bulkheads |
| RDS max connections | Quá nhiều Pods×Hikari pools | Global budget, SQL/capacity |
| HPA tăng Pods và errors xấu hơn | Shared target bottleneck | Stop oscillation, quota/ramp |
| TimeLimiter fired nhưng backend vẫn ghi | Logical cancel không physical cancel | Transport timeout + status query |
| Fallback báo PAID giả | Incorrect business mapping | Stop fallback, reconcile accepted transactions |

### 14.5. Khôi phục sau khi một circuit breaker OPEN

- Xác minh target **đã khỏe thật** bằng direct endpoint/metrics, không chỉ chờ cooldown.
- HALF_OPEN cho số probe requests hữu hạn; không ép open→closed bằng cách bỏ metrics.
- Nếu target còn nóng, tăng load có thể khiến OPEN lại ngay; giữ ramp-up/gradual recovery.
- Chỉ tăng bulkhead permits/Pod khi downstream capacity và maxReplicas tính ra an toàn.
- Kiểm tra rate limiter hoặc gateway vẫn chặn requests dù breaker CLOSED.
- Chạy business reconciliation nếu trước đó có timeouts trên mutations.

### 14.6. Khi nào tắt retries hoàn toàn?

Tạm tắt retries khi:

- Provider đang bão hòa và attempts thêm chủ yếu làm tăng lỗi.
- Lỗi 401/403/400 deterministic, bug schema hoặc mã lỗi permanent.
- Payment outcome unknown và không có idempotency/status-query contract.
- Deadline không đủ cho attempt tiếp theo.
- Retry storm đã kích hoạt circuit/rate limits.

**Tắt retries ở đúng tầng**. Với MSE Gateway, disable custom policy có thể kích hoạt internal default retries; xác nhận via tracing và cấu hình được sản phẩm hỗ trợ.

### 14.7. Khi nào nên tách sang asynchronous workflow?

Chọn outbox/RocketMQ/Function Compute asynchronous workflow khi:

- Tác vụ cần vài phút, vượt HTTP request budget hợp lý.
- Có retry/backoff dài hoặc API provider thường trả 429.
- Business có thể trả trạng thái **PENDING** và cho user tra job/result sau.
- Cần replay có kiểm soát, DLQ và idempotency.

**Không trả 202 chỉ vì đã đặt job vào queue trong RAM của Pod.** Phải durable commit vào RDS/outbox hoặc broker có publish ACK bền trước khi xác nhận accepted.

## 15. Case study: payment-service chậm làm checkout bị lỗi hàng loạt

### 15.1. Tình huống giả định

Một shop dùng Spring Cloud Alibaba/Nacos trong VPC Alibaba Cloud:

~~~text
ALB → MSE Gateway → order-service (ACK, 12 Pods)
                       ├── pricing-service (ACK, 8 Pods)
                       ├── inventory-service (ACK, 6 Pods)
                       └── payment-service (ACK, 4 Pods)
                               └── external payment API

Peak arrivals:          600 checkout requests/s
Payment baseline:       p95 180 ms
Payment outage:         p95 5 s, 25% HTTP 503
Gateway route timeout:  2 s
Feign readTimeout:      3 s
Gateway retries:        2 extra attempts
Order retries:          2 extra attempts
Payment retries:        1 extra attempt
~~~

**Các số là tình huống học tập**, không phải benchmark hay cấu hình mặc định Alibaba Cloud. Case này cố ý dùng các timeout/retries sai để phân tích hậu quả.

### 15.2. Vì sao hệ thống bị sập dù ACK còn CPU?

Nếu các tầng đều retry tới giới hạn:

\[
N_{\mathrm{payment\ attempts,max}}
= 3\times3\times2=18
\]

cho một logical checkout, bỏ qua các điều kiện thực tế cắt sớm. Với arrival **600 req/s**, upper bound attempt load có thể lên tới **10.800 payment requests/s**, dù client chỉ tạo 600 intents/s. Payment provider quá tải và còn nhiều attempts hết timeout sau Gateway đã trả 504.

**CPU order-service thấp** không chứng minh khỏe: threads đang block trên HTTP, connection acquisition và retries. Với ~5 giây latency, số in-flight ở downstream có thể tiến tới vài nghìn ngay cả khi throughput không cao, gây connection storms.

### 15.3. Số liệu vận hành giả lập

| Chỉ số | Trước sự cố | Trong sự cố |
| --- | --- | --- |
| Logical checkout req/s | 600 | 600 |
| HTTP upstream attempts/logical | 1,0 | 5,4 |
| Payment provider latency p95 | 180 ms | 5.000 ms |
| Gateway 504 | 0,1% | 22% |
| order-service thread active | 30% | 98% |
| Hikari pool pending | 0 | Cao |
| Retry attempts/s | 30 | Hàng nghìn |
| Payment confirmed duplicate events | 0 | Chưa xác định |
| Nacos service provider count | Bình thường | Bình thường |
| Circuit breaker | Chưa bật | N/A |
| ARMS end-to-end p99 | 900 ms | >2 s/504 |

Nacos vẫn hiển thị mọi Pod healthy vì client heartbeat sống; **registry healthy không phải payment provider healthy**.

### 15.4. Một biện pháp khắc phục sai

Operator:

1. Tăng Feign readTimeout từ **3 lên 10 giây**.
2. Tăng order Pods từ **12 lên 60**.
3. Tăng Retryer attempts lên **5**.
4. Tăng Hikari maxPoolSize từ **20 lên 60**.

Hậu quả:

- Gateway route timeout vẫn **2 giây**, user vẫn thấy 504.
- Các backend attempts tiếp tục chạy sau 504.
- 60 Pods × 60 DB pool slots = **3.600 potential connections**, chưa kể services khác.
- Retry có thể tạo nhiều payment capture attempts không rõ outcome.
- Tăng CPU/compute/billing nhưng không nâng quota external payment provider.

**Không thể giải quyết lỗi upstream bằng cách tăng mọi ngưỡng vô điều kiện.**

### 15.5. Policy được sửa theo business semantics

| Operation | Timeout/budget gợi ý | Retry | Bulkhead | Failure behavior |
| --- | --- | --- | --- | --- |
| GET pricing preview | 250 ms total | Max 1 retry 503, có jitter | 20 per Pod | Cache/DEGRADED khi được duyệt |
| GET inventory availability | 300 ms total | Max 1 retry eligible GET | 15 per Pod | UNKNOWN |
| POST inventory reserve | 500 ms total | Không blind retry; operation key | 8 per Pod | PENDING/status query |
| POST payment capture | 650 ms total response | **0 blind retry** | 4 per Pod | UNKNOWN/PENDING, reconcile |
| Gateway checkout route | ~1.2 s (ví dụ) | **0 theo verified effective config** | Gateway quota | 503/504 đúng |

Các con số là **design sample**, không tự bảo đảm p99 dưới 1,2 giây. Phải đo overhead thực, payment provider có thể lâu hơn và business khi đó nên chuyển sang async PENDING workflow. Mọi flow phải có **durable accepted state** trước khi trả PENDING.

### 15.6. Sự kiện payment outcome unknown

Giả sử operation **pay-order-105** đã được provider capture nhưng response từ payment-service bị reset:

~~~text
Order API receives timeout.
Order API records state = PAYMENT_PENDING.
Payment request idempotency key = pay-order-105.
Reconciliation worker queries provider by operation key/transaction reference.
Provider returns CAPTURED.
Order transitions to PAID exactly once through RDS unique key/state checks.
No new blind capture is sent.
~~~

Nếu provider không có status query hoặc idempotency contract, cần quy trình đối soát theo giao dịch/statement và approval từ đội thanh toán. **Không xem timeout là rollback payment**.

### 15.7. Cách đánh giá phục hồi

Không kết luận incident đã hết chỉ vì Gateway 504 giảm. Cần:

1. End-to-end checkout p95/p99 giảm và success rate cải thiện.
2. Attempts per checkout gần **1**; retry storms không trở lại.
3. Payment bulkhead rejects ở ngưỡng chấp nhận, unrelated endpoints vẫn phục vụ.
4. External provider rate/latency ổn định.
5. Từng ambiguous operation đã được reconcile.
6. Không có confirmed duplicate successful captures.
7. RDS Hikari pending và max connections trở về baseline.
8. Circuit state ổn định; MSE/Sentinel effective rules khớp thiết kế.
9. ACK resources/cost sau incident được giảm về mức hợp lý.
10. Có follow-up load test và rollout guardrails.

### 15.8. Một cách tính retry budget thực tế

Với quote GET, user budget 900 ms, dự phòng gateway/logic 200 ms → còn 700 ms:

~~~text
Pricing attempt 1 timeout      250 ms
Possible jitter backoff         50 ms
Pricing attempt 2 timeout      250 ms
Total configured attempts      550 ms
Remaining operation margin     150 ms
~~~

Nếu attempt đầu mất 600 ms vì pool wait ngoài timeout tính toán, không còn budget cho retry thứ hai. Bởi vậy cần **operation deadline** và đo **queue acquisition time**, không chỉ cộng readTimeout theo giấy.

### 15.9. Bài học từ case study

- Đặt **deadline budget trước**, rồi mới chọn retry policy.
- Đặt **bulkhead per dependency** để payment chậm không chiếm hết request workers.
- Retry chỉ khi có **độ tin cậy về idempotency/outcome** và budget.
- **Gateway + application retries** phải có owner và tổng attempt cap.
- **Nacos healthy** chỉ nói về membership, không nói database/payment provider khỏe.
- **Metrics business** quyết định recovery thành công, không chỉ HTTP error giảm.

## 16. Bài thực hành: kiểm thử timeout, retry và bulkhead trên microservices lab

**Môi trường được phép:** ECS/ACK/Nacos/MSE lab riêng thuộc quyền quản lý hoặc hoàn toàn local Spring Boot applications. Nếu không có cloud account/permission/budget, có thể nộp **bảng cấu hình và kết quả mô phỏng được ghi rõ là simulated**, không cần tạo MSE Enterprise instance.

### 16.1. Kiến trúc và điều kiện đầu vào

~~~mermaid
flowchart LR
    GEN["curl / synthetic load generator"] --> GW["MSE Gateway optional"]
    GW --> ORD["order-service:18090"]
    ORD --> P["pricing-service:18091"]
    ORD --> I["inventory-service:18092"]
    ORD --> PAY["payment-service mock:18093"]
    ORD -. "Discovery" .-> NACOS["MSE Nacos / Nacos local"]
    P -. "Register" .-> NACOS
    I -. "Register" .-> NACOS
    PAY -. "Register" .-> NACOS
    ORD --> OBS["Actuator / ARMS / SLS metrics"]
~~~

**Không kết nối cổng thanh toán thật**. payment-service trong lab chỉ mô phỏng accepted/unknown/duplicate states trên dữ liệu giả.

| Thuộc tính | Giá trị ví dụ lab |
| --- | --- |
| Java / Spring Boot | Java 21 / Boot 3.5.0 |
| Spring Cloud / Spring Cloud Alibaba | 2025.0.0 / 2025.0.0.0 |
| Nacos server | Nacos 3.x tương thích |
| Registry namespace/group | shop-lab / ORDER_PLATFORM |
| Pricing mock | GET /api/prices/SKU-001 |
| Inventory mock | GET /api/inventory/availability/SKU-001 |
| Payment mock | POST /api/payment/capture với operation_key |
| Gateway quote budget | 1.200 ms |
| Pricing total budget | 450 ms |
| Inventory total budget | 350 ms |
| Duplicate successful capture | 0 |
| Lab permits per Pod | Pricing 12, payment 4 |

Mọi ngưỡng là **giả định học tập**, không phải Alibaba Cloud SLA. Không gửi synthetic load đến shared VPC/prod resources.

### 16.2. Nhiệm vụ A — Vẽ bảng deadline và retry ownership

| Hop | Outer deadline | Per-attempt timeout | Max attempts | Backoff | Ngữ nghĩa |
| --- | --- | --- | --- | --- | --- |
| Gateway → order | 1.200 ms | Gateway route 1.200 ms | 1 | 0 | Không retry mutation |
| order → pricing GET | 450 ms | 175 ms | 2 | 50 ms | Retry read-only 503 |
| order → inventory GET | 350 ms | 300 ms | 1 | 0 | Strict budget |
| order → payment POST | Do owner quyết định | 500 ms | 1 | 0 | Query outcome nếu timeout |

Pricing worst-case nominal: **175 + 50 + 175 = 400 ms**, còn 50 ms cho overhead. Điều này vẫn **không bao gồm đủ connection acquisition và DNS** nếu thư viện timeouts không tính chúng, nên cần đo wall-clock thực tế.

### 16.3. Nhiệm vụ B — Tạo mock downstream

~~~java
// Spring Boot LAB ONLY; cần imports, package và DTO tương ứng.
@RestController
public class PricingMockController {
    @GetMapping("/api/prices/{sku}")
    public ResponseEntity<?> quote(
        @PathVariable String sku,
        @RequestParam(defaultValue = "ok") String mode
    ) throws InterruptedException {
        if ("slow".equals(mode)) {
            Thread.sleep(600); // Chỉ mock, không dùng production.
        }
        if ("unavailable".equals(mode)) {
            return ResponseEntity.status(503)
                .body(Map.of("error", "SYNTHETIC_503"));
        }
        return ResponseEntity.ok(Map.of(
            "sku", sku, "amount", 250000, "currency", "VND"));
    }
}
~~~

Để Feign chọn mode, dùng headers/route test riêng hoặc test harness. Không expose **mode=slow** cho production users. Tạo mock inventory/payment tương tự nhưng không ghi vào DB hay provider thật.

### 16.4. Nhiệm vụ C — Baseline khi không lỗi

1. Start Nacos local/MSE lab được cấp quyền.
2. Start mock pricing/inventory/payment và xác minh registration.
3. Start order-service với Feign connect/readTimeout như mục 7.
4. Gửi **50 GET quote requests** với concurrency giới hạn.
5. Ghi p50/p95/p99 end-to-end và per-dependency attempt durations.
6. Ghi attempts/logical, retry count, bulkhead active/available.
7. Xác nhận không có 429/503/504 ngoài các test intentionally triggered.

| Metric | Healthy baseline |
| --- | --- |
| Logical GET requests | 50 |
| Total pricing attempts | Điền |
| Retry ratio | Điền |
| Success % | Điền |
| End-to-end p95/p99 | Điền |
| Bulkhead rejected | 0 kỳ vọng khi load nhỏ |
| Circuit state | CLOSED kỳ vọng |

### 16.5. Nhiệm vụ D — Slow pricing và timeout

1. Bật mock **slow=600 ms** ở pricing lab.
2. Feign pricing readTimeout hiện **200 ms** theo cấu hình mục 7.
3. Gọi 20 requests, đo số timeout và total wall-clock.
4. So **retry disabled** với **2 attempts có backoff 50 ms**.
5. Giải thích vì sao latency luôn 600 ms khiến retry chỉ nhân work.
6. Thêm total pricing deadline 450 ms và kiểm chứng không có calls vượt budget ngoài margin đã thống nhất.

**Không tăng readTimeout 10 giây** để chữa mock 600 ms trong khi user SLO 1,2 giây.

### 16.6. Nhiệm vụ E — Lỗi 503 tạm, retry có lợi

Kịch bản:

~~~text
First request for synthetic key test-503-001: HTTP 503
Second request for the same key: HTTP 200 with price
~~~

Test:

- Retry predicate chỉ nhận 503 đúng exception type.
- Max attempts = **2 tính cả attempt đầu**, observed physical attempts=2.
- Operation hoàn thành trước overall deadline.
- Khi mock luôn 503, trả explicit degraded/unavailable sau budget; không retry vô hạn.
- Với HTTP 400/401 không retry.

**Chỉ thử trên read-only GET**; không nhân bản cùng logic cho POST payment.

### 16.7. Nhiệm vụ F — Bulkhead saturation

Đặt pricing mock delay **500 ms**, pricing bulkhead permits=2, maxWaitDuration=0. Phát **10 concurrent requests**:

~~~text
At most 2 calls admitted concurrently
Others rejected quickly / mapped to 503 BULKHEAD_REJECTED
No unbounded queue
~~~

Kiểm tra unrelated inventory requests vẫn được phục vụ; đo rejected count, wait time và thread pressure. Số rejected thực tế phụ thuộc scheduling/retries; không khẳng định chính xác tám calls bị từ chối nếu chưa đo.

### 16.8. Nhiệm vụ G — Circuit breaker và recovery

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      pricingRead:
        slidingWindowSize: 10
        minimumNumberOfCalls: 5
        failureRateThreshold: 50
        waitDurationInOpenState: 3s
        permittedNumberOfCallsInHalfOpenState: 2
~~~

1. Tạo đủ traffic lỗi 503 để breaker mở theo policy.
2. Quan sát **CLOSED → OPEN** và actual downstream attempts giảm.
3. Sau cooldown, gửi probe theo **HALF_OPEN** quota.
4. Cho mock hồi phục, xác minh **CLOSED** và response success.
5. Không bypass breaker bằng retry loop ngoài; đo **not_permitted_calls**.

### 16.9. Nhiệm vụ H — Retry chồng tầng

Mô phỏng Gateway retry **2 extra attempts** và app retry **1 extra attempt**:

~~~text
1 original logical GET
Gateway attempts: 3
Application downstream attempts per Gateway try: 2
Potential pricing attempts: 3 × 2 = 6
~~~

Nộp: số attempts từ Gateway trace và order-service logs, end-to-end latency, điểm nào hết outer deadline, và thiết kế lại sao cho **tổng attempts hợp lý ≤2** trên đường GET. Nếu không có MSE Gateway lab, chỉ **mô phỏng trên giấy**, không thay policies của gateway dùng chung.

### 16.10. Nhiệm vụ I — Payment ambiguous commit

Dùng dữ liệu synthetic và payment mock:

1. Gửi POST với **Idempotency-Key=pay-lab-001**.
2. Mock ghi state **CAPTURED** trong store lab rồi cố tình chặn response.
3. order-service nhận timeout, tạo trạng thái **PENDING/UNKNOWN**, **không retry capture mù**.
4. Client gọi GET status theo operation key.
5. Mock trả CAPTURED; order-service chuyển state sang PAID một lần.
6. Gửi lại cùng idempotency key; xác minh không tạo payment thứ hai.

Đây là **mô phỏng**, không sử dụng thẻ thật và không kích hoạt external payment provider. Nếu store idempotency chỉ là in-memory map, ghi rõ **không đủ durable cho production**.

### 16.11. Nhiệm vụ J — Sentinel flow control

Trong **một profile lab riêng**, bật starter Sentinel và resource **pricing-lookup**:

1. Đặt flow rule 5 QPS cho một process.
2. Gửi 20 requests/s synthetic, quan sát BlockException/blockHandler.
3. Xác minh response không giả lập giá thanh toán thật.
4. Thử nhiều Pods, giải thích 5 QPS local × N Pods không phải global 5 QPS.
5. Nếu dùng Nacos datasource, xác minh effective rule, persistence và authorization.
6. Thử degrade rule riêng, xác nhận không nhầm với Feign socket timeout.

**Không bật Sentinel và Resilience4j full stack cùng lúc** trong phép đo này; so sánh hai đường theo profile riêng để hiểu cơ chế.

### 16.12. Nhiệm vụ K — MSE Gateway/Governance policy review

Nếu được cấp **MSE Cloud-native Gateway lab**:

1. Kiểm tra route timeout đang bật.
2. Xem retry policy, ghi rõ **custom vs default** và attempts thực tế.
3. Đặt retry Times theo chính sách cho GET lab, không chạm payment production.
4. Mô phỏng backend slow hơn route timeout, quan sát Gateway 504.
5. Nếu có **MSE Enterprise Microservices Governance lab**, tạo concurrency isolation rule cho pricing mock.
6. Kiểm tra MSE breaker recovery; phân biệt rule với Resilience4j/Sentinel của app.
7. Trả lại cấu hình lab sau thử.

**Không giả định mọi account đã có MSE Enterprise Governance**. Nếu không có quyền, nộp **policy matrix mô phỏng** và ghi rõ chưa bật live rules.

### 16.13. Nhiệm vụ L — ACK rollout, HPA và resource limits

Trong ACK lab:

- Ghi số Pods, maxReplicas, Hikari max pool và per-Pod permits.
- Tính cluster max concurrent calls khi maxReplicas.
- Mô phỏng scale 2→5 Pods, kiểm tra MSE/Nacos instance updates và total attempts.
- Xem readiness/graceful shutdown; không gửi requests mới tới instance đang terminate theo khả năng discovery.
- Không bật HPA vô giới hạn với mock payment đang slow.

Ví dụ **5 Pods × 4 payment permits = 20 potential in-flight**. Nếu provider quota=12, cần giảm permits/Pod hoặc dùng global admission.

### 16.14. Nhiệm vụ M — Dashboard và điều kiện PASS

| Metric / invariant | Trước policy | Sau policy | PASS khi |
| --- | --- | --- | --- |
| Logical req/s | Điền | Điền | Same comparable load |
| Physical attempts/logical | Điền | Điền | Trong retry budget |
| End-to-end p99 | Điền | Điền | Trong user SLO |
| Pricing success % | Điền | Điền | Khi healthy đạt baseline |
| Bulkhead rejected | Điền | Điền | Bảo vệ capacity, không silent drop |
| Circuit state | Điền | Điền | Đúng theo lỗi/recovery |
| Gateway 504 | Điền | Điền | Có nguyên nhân và mức chấp nhận |
| Payment duplicate capture | 0 | 0 | **0 confirmed duplicates** |
| Payment UNKNOWN reconciled | Điền | Điền | Accepted operations có outcome |
| RDS CPU/Hikari pending | Điền | Điền | Không vượt safe capacity |
| MSE effective rules | Điền | Điền | Khớp approved policy |
| Cost estimate | Điền | Điền | Extra attempts/logs được tính |

**Không kết luận PASS chỉ khi p99 thấp**: fail-fast toàn bộ requests trong 1 ms cũng làm latency đẹp nhưng không đạt availability. Business correctness là gate bắt buộc.

### 16.15. Nhiệm vụ N — Cleanup và báo cáo

- Dừng mock services và load generator lab.
- Khôi phục MSE Gateway/Enterprise Governance rules thuộc quyền riêng; không xóa rules người khác.
- Dừng ACK/ECS resource lab, kiểm tra MSE instance billing và owner.
- Không xóa Nacos namespace hay MSE instance dùng chung.
- Xóa secrets tạm, thu hồi SG rules tạm nếu không còn cần.
- Nộp **diagram, dependency/version matrix, timeout budget, retry ownership, bulkhead sizing, traces, test measurements, failure handling, cost và cleanup evidence**.

**Nếu số liệu chỉ là mô phỏng, phải ghi rõ simulated**, không gọi đó là load benchmark thực trên Alibaba Cloud.

## 17. Sai lầm thường gặp và cách tránh

| Sai lầm | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Tăng mọi timeout lên 30 giây | Threads/connection giữ lâu, user đã 504 | Phân bổ total deadline + margin |
| Coi readTimeout là total request timeout | Retries/backoff kéo request quá SLO | Tách per-attempt và operation deadline |
| Chỉ đặt Gateway timeout | Feign/DB vẫn có thể xử lý sau 504 | Đặt internal deadline/transport timeouts |
| Gateway retry 2 lần, app retry 2 lần | Attempts nhân lên 9+ | Chọn tầng sở hữu retries |
| Coi Feign mặc định retry giống core Feign | Đoán sai attempts | Spring Cloud OpenFeign mặc định NEVER_RETRY |
| Retry HTTP 401/403, 400 | Tăng tải vô ích | Phân loại permanent lỗi |
| Retry HTTP 429 ngay | Tăng overload | Respect Retry-After và deadline |
| Retry POST payment sau read timeout | Double capture | Idempotency key + status query |
| Coi timeout là DB transaction rollback | Sai business outcome | Durable state/reconciliation |
| Fallback trả PAID/RESERVED giả | Sai lệch tài chính/tồn kho | PENDING/UNKNOWN hoặc fail rõ |
| Trả HTTP 200 cho circuit OPEN | Che lỗi khỏi giám sát | Business-safe degraded contract |
| Dùng một bulkhead cho mọi dependencies | Payment lỗi chặn inventory/email | Bulkhead per failure domain |
| Unbounded thread pool/queue | OOM, latency cao, stale jobs | Fixed/bounded pools và load shedding |
| Bulkhead=20 nhưng HTTP pool=4 | Permit bị giữ trong lúc chờ socket | Đồng bộ resource limits |
| 10 Pods x 12 permits gọi đó là global=12 | Quá tải provider | Tính maxReplicas x permits |
| Bật breaker với minimumCalls=1 cho traffic thấp | OPEN giả sau 1 lỗi | Minimum requests + sliding window |
| Retry cả CallNotPermittedException | Spam breaker OPEN | Retry predicate đúng loại |
| TimeLimiter cancel là server side cancel | SQL/HTTP side effect vẫn chạy | Underlying timeout và idempotency |
| Dùng Resilience4j YAML mà không wire code | Không có protection thực tế | AOP/decorators/factory đã bật |
| Kết luận @Retry + @Bulkhead theo thứ tự mong muốn | Thống kê/permits khác dự kiến | Test aspect order hoặc decorators |
| Cho Sentinel flow rule là global quota tự nhiên | N Pod nhân capacity | MSE/global admission nếu cần |
| Sentinel Dashboard rules không persist | Rule biến mất sau restart | Dynamic datasource + audit |
| MSE Nacos discovery starter là MSE Governance | Rule console không tác dụng | Onboard governance agent/edition |
| MSE Gateway custom retry disabled = zero retry | Internal default vẫn có thể retry | Kiểm tra effective policy và traces |
| Bật MSE breaker, Sentinel degrade, Resilience4j breaker cùng route | Double protection khó debug | Ownership matrix, canary |
| Tăng ACK HPA Pods khi downstream RDS bão hòa | Connection/retry storm | Giới hạn concurrency, fix target |
| Dựa vào Nacos healthy để đánh giá business | RDS/payment vẫn lỗi | ARMS HTTP/RDS metrics |
| Không đo retries per logical request | Hidden workload không thấy | Trace attempt index, retry ratio |
| Đưa orderId vào metric labels | Cardinality quá cao | Trace/log correlation, labels aggregate |
| Expose Actuator metrics không auth | Lộ hạ tầng | RAM/network/Spring Security |
| Dùng Redis lock thay durable idempotency | Hết lease/crash gây duplicate | RDS unique key + state machine |
| Áp HTTP retry cho Kafka consumer mà không hiểu ACK | Duplicate hoặc mất events | Delivery/idempotency riêng |
| Dùng Developer MSE cho production governance HA | Outage/billing/feature mismatch | Kiểm tra edition/SLA/feature |
| Thay nhiều policy cùng lúc | Khó biết nguyên nhân | Canary từng thay đổi và rollback |

## 18. Câu hỏi tự kiểm tra

**1. Vì sao một read timeout 300 ms không đảm bảo response từ Gateway dưới 300 ms?**

Vì còn connect/DNS/pool acquisition, code processing, queue wait, retries/backoff, proxy/gateway overhead. Cần total end-to-end deadline.

**2. Connect timeout và read timeout khác nhau thế nào?**

Connect timeout giới hạn thời gian thiết lập connection; read/response timeout giới hạn chờ đọc/phản hồi theo HTTP client. Chúng không tự bao trọn toàn bộ operation.

**3. Tại sao ALB idle timeout khác business request deadline?**

Idle timeout liên quan inactivity của connection; business deadline là thời gian cho phép hoàn tất ý định người dùng, bao gồm mọi hops và retries.

**4. Có 2 attempts mỗi lần 300 ms và backoff 50 ms, tổng worst-case nominal là bao nhiêu?**

\(300 + 50 + 300 = 650\) ms, chưa tính DNS, queue và client-specific overhead.

**5. Nếu Gateway route timeout 800 ms còn Feign readTimeout 1.200 ms thì rủi ro nào?**

Gateway có thể trả 504 khi Feign/backend vẫn đang làm việc; tạo wasted work và ambiguous mutation outcomes.

**6. Vì sao deadline propagation cần có giới hạn ở Gateway?**

Client ngoài có thể truyền deadline vô hạn/giả. Gateway clamp deadline theo policy; dùng monotonic elapsed timer trong process và quản lý clock skew giữa hosts.

**7. Retry được phép khi nào?**

Khi lỗi có khả năng tạm thời, thao tác an toàn/idempotent, còn budget, không vượt rate/downstream capacity và số attempts được giới hạn.

**8. Có được retry HTTP 400 hoặc 401 vô hạn không?**

Không. Đó thường là input/auth lỗi cố định; cần sửa dữ liệu/credential thay vì lặp.

**9. HTTP 429 có Retry-After 2 giây nhưng deadline còn 300 ms phải làm gì?**

Không thể chờ 2 giây trong synchronous request mà đạt deadline; trả explicit failure/accepted async bền nếu nghiệp vụ cho phép.

**10. Gateway retry 2 extra và application retry 2 extra, tổng max attempts cho một nhánh đơn giản?**

\(3\times3=9\) downstream attempts cho một logical request nếu mọi tầng retry đến giới hạn.

**11. Vì sao retry POST payment sau timeout nguy hiểm?**

Server có thể đã COMMIT capture nhưng response mất; gửi lại có thể charge trùng nếu không có provider-side idempotency.

**12. Idempotency key có thể chỉ lưu trong memory Pod không?**

Không đủ cho production: Pod restart/scale có thể mất key. Cần durable transaction/state/outcome và uniqueness trong store phù hợp.

**13. Bulkhead semaphore bảo vệ cái gì?**

Số concurrent calls trong một process/resource; khi permits hết, từ chối hoặc đợi ngắn theo policy.

**14. FixedThreadPoolBulkhead khác SemaphoreBulkhead thế nào?**

Thread-pool bulkhead tạo một executor và bounded queue riêng; semaphore giới hạn concurrency mà không tự cấp thread pool mới.

**15. Bulkhead=4 trong mỗi Pod và 30 Pods đồng nghĩa global concurrency=4 không?**

Không. Potential concurrent calls có thể đạt **120**; phải có global admission/rate limit nếu dependency quota nhỏ hơn.

**16. Vì sao rate limit 100 QPS không ngăn 1.000 in-flight?**

Nếu mỗi request mất 10 giây thì số concurrent theo Little's Law có thể gần 1.000.

**17. Circuit breaker và bulkhead khác nhau ra sao?**

Breaker dùng thống kê errors/slow requests để OPEN/fail fast; bulkhead từ chối theo concurrent capacity, kể cả breaker còn CLOSED.

**18. Ba trạng thái của circuit breaker?**

CLOSED, OPEN, HALF_OPEN; HALF_OPEN thử một số probes để quyết định hồi phục.

**19. Vì sao không ghi validation 400 thành circuit failure mặc định?**

Validation 400 có thể là business outcome bình thường, không phản ánh service lỗi. Ghi thành failure có thể làm breaker mở nhầm.

**20. Fallback có được trả PAID khi payment-service timeout không?**

Không. Phải kiểm tra authoritative outcome/idempotency, trả PENDING/UNKNOWN hoặc explicit error.

**21. Thứ tự @Retry và @CircuitBreaker có ảnh hưởng điều gì?**

Ảnh hưởng số attempts được breaker đếm, exceptions nhìn thấy và việc retry có thể bypass circuit semantics; cần kiểm tra AOP aspect order.

**22. Spring Cloud OpenFeign mặc định dùng Retryer nào?**

Spring Cloud tạo **Retryer.NEVER_RETRY** theo docs, khác core Feign default; nếu cần retry phải cấu hình có chủ đích.

**23. OpenFeign connectTimeout/readTimeout theo property nào?**

spring.cloud.openfeign.client.config.<client>.connectTimeout/readTimeout, thường đơn vị milliseconds; không tự bảo đảm total deadline.

**24. Spring Cloud Alibaba 2025.0.0.0 đi với Boot/Cloud nào?**

Spring Boot 3.5.x / Spring Cloud 2025.0.x, Sentinel 1.8.9 theo SCA BOM được công bố.

**25. Resilience4j YAML tự bảo vệ mọi method có cùng tên không?**

Không. Phải wire qua annotation/AOP, decorator hoặc Spring Cloud CircuitBreaker factory đúng instance ID.

**26. TimeLimiter cancelRunningFuture=true có chắc chắn dừng remote SQL/payment không?**

Không. Cancellation ở caller chưa chắc dừng blocking HTTP/server-side transaction; cần transport timeout và business idempotency.

**27. Sentinel @SentinelResource dùng để làm gì?**

Định danh một resource để Sentinel áp flow/degrade rules, blockHandler và fallback theo annotation semantics.

**28. Sentinel FlowRule 20 QPS local với 10 Pods là global 20 QPS không?**

Không. Mỗi process có rule/counters riêng theo scope; tổng có thể gần 200 QPS nếu phân phối đều, cần global policy nếu cần global cap.

**29. Nacos Discovery đồng nghĩa Sentinel dynamic rule tự nạp chưa?**

Chưa. Sentinel Nacos datasource/Nacos Config cần cấu hình và quyền riêng, không tự xuất hiện chỉ từ Discovery starter.

**30. MSE Nacos registry và MSE Microservices Governance có giống nhau?**

Không. Registry cung cấp service list; Governance cần onboarding và edition hỗ trợ để áp circuit/isolation/traffic policy.

**31. MSE Gateway route timeout=0 có ý nghĩa gì?**

Theo docs route timeout của MSE Gateway, 0/tắt policy tương ứng chờ vô hạn tại policy đó; không phù hợp REST request-response thông thường.

**32. Tắt custom MSE Gateway retry rule có chắc tắt mọi retries?**

Không. Docs 2026 nêu có thể quay về internal default retries; phải kiểm chứng effective configuration và trace attempts.

**33. MSE concurrency isolation rules có điều kiện sử dụng nào?**

Cần MSE Enterprise Edition được kích hoạt và Microservices Governance đã onboard cho app, theo tài liệu.

**34. Vì sao không tăng ACK Pods khi payment provider chậm?**

Tăng Pods nhân số concurrent calls và retries, có thể vượt third-party quota, tăng bill và làm overload trầm trọng hơn.

**35. Liveness probe có nên fail chỉ vì circuit OPEN không?**

Không; Pod có thể còn khỏe và phục vụ endpoints khác. Restart hàng loạt có thể tạo storm, dùng metrics/alerts và readiness policy riêng.

**36. Vì sao cần đo attempts per logical request?**

Vì một user intent có thể tạo nhiều physical attempts do Gateway/Feign/Retry; metric này phát hiện retry amplification.

**37. Bulkhead rejected và circuit OPEN nên được giải quyết bằng tăng timeout không?**

Không mặc định. Tìm nguyên nhân capacity/target failures và điều chỉnh policy/SQL/network; tăng timeout có thể làm mọi thứ tệ hơn.

**38. Khi nào dùng 202 Accepted thay cho synchronous response?**

Khi công việc đã **được nhận bền** trong DB/outbox/queue và có job ID/status query, phù hợp với workflow async.

**39. Tại sao không dùng Redis lock làm bảo đảm thanh toán đúng một lần duy nhất?**

Lock có thể hết lease/failover trong lúc transaction tiếp tục; cần uniqueness/state machine/idempotency ở nguồn dữ liệu bền và provider contract.

**40. Điều kiện đóng incident timeout/retry storm là gì?**

End-to-end SLO hồi phục, physical attempts/logical về mức hợp lý, downstream ổn định, bulkhead/breaker hoạt động đúng, mọi ambiguous payments được đối soát, không có confirmed duplicates và chi phí/cấu hình tạm đã kiểm soát.

## 19. Thuật ngữ

| Thuật ngữ | Giải thích |
| --- | --- |
| **Distributed system** | Hệ thống các dịch vụ độc lập liên hệ qua network |
| **Upstream / downstream** | Dịch vụ gọi / dịch vụ được gọi |
| **Service discovery** | Tìm service instances từ Nacos/registry |
| **ALB** | Application Load Balancer |
| **MSE Gateway** | Gateway managed của Microservices Engine |
| **MSE Microservices Governance** | Quản trị traffic/circuit/isolation cho workloads được onboard |
| **Spring Cloud Alibaba** | Bộ integration cho Nacos, Sentinel và sản phẩm Alibaba ecosystem |
| **Nacos** | Naming/discovery và config service |
| **OpenFeign** | Declarative HTTP client trong Spring Cloud |
| **RestClient/WebClient** | Synchronous / reactive HTTP client trong Spring |
| **Spring Cloud LoadBalancer** | Client-side chọn service instance |
| **Connect Timeout** | Giới hạn thời gian thiết lập kết nối |
| **Read Timeout** | Giới hạn thời gian đợi/đọc response theo HTTP client |
| **Response Timeout** | Giới hạn chờ response theo client implementation |
| **Idle Timeout** | Giới hạn thời gian connection không có hoạt động |
| **Deadline / Time Budget** | Mốc/thời gian còn lại để hoàn thành operation |
| **Timeout Propagation** | Chuyển deadline qua các hops |
| **Retry / Max Attempts** | Thử lại sau lỗi và tổng số lần thử, gồm attempt đầu |
| **Retry Budget** | Giới hạn attempts/rate/time dành cho retry |
| **Exponential Backoff** | Khoảng cách retry tăng theo cấp số nhân |
| **Jitter** | Ngẫu nhiên hóa delay tránh đồng bộ retry |
| **Retry-After** | HTTP header gợi ý thời điểm nên thử lại |
| **Idempotency** | Nhiều lần thực hiện cùng ý định không tạo side effect trùng |
| **Idempotency Key** | Khóa nhận diện một business operation |
| **Ambiguous Commit** | Giao dịch có thể thành công nhưng response mất |
| **Transactional Outbox** | Business data và event record lưu cùng DB transaction |
| **Bulkhead** | Cô lập capacity/concurrency theo dependency/resource |
| **Semaphore Bulkhead** | Giới hạn concurrent executions bằng permits |
| **ThreadPool Bulkhead** | Cô lập với bounded worker pool và queue |
| **Circuit Breaker** | Ngắt cuộc gọi khi dependency lỗi/chậm theo policy |
| **CLOSED/OPEN/HALF_OPEN** | Trạng thái hoạt động, từ chối, thử hồi phục của breaker |
| **Rate Limiter** | Giới hạn số requests theo thời gian |
| **Load Shedding** | Chủ động từ chối tải vượt khả năng |
| **Fallback** | Kết quả hoặc hướng xử lý thay thế khi đường chính lỗi |
| **Degraded Response** | Kết quả hạn chế, thường stale/unknown/pending có gắn nhãn |
| **Sentinel** | Bộ flow control và degradation trong hệ Spring Cloud Alibaba |
| **SentinelResource** | Annotation định danh resource để áp Sentinel rules |
| **Resilience4j** | Java fault tolerance library gồm retry, circuit, bulkhead, time limiter |
| **TimeLimiter** | Giới hạn thời gian logical asynchronous operation |
| **AOP Aspect Order** | Thứ tự áp các wrapper annotations |
| **Feign Retryer.NEVER_RETRY** | Chính sách Spring Cloud OpenFeign mặc định không retry |
| **HikariCP** | JDBC connection pool phổ biến trong Spring Boot |
| **Nacos Metadata** | Thuộc tính gắn với service instance; không phải traffic encryption |
| **ACK** | Alibaba Cloud Container Service for Kubernetes |
| **ECS** | Elastic Compute Service |
| **RDS** | ApsaraDB RDS managed relational database |
| **Tair** | Managed cache/data service |
| **OSS** | Object Storage Service |
| **ARMS** | Application Real-Time Monitoring Service |
| **SLS** | Simple Log Service |
| **CloudMonitor** | Cloud metrics/alerting |
| **Trace ID / Span ID** | Định danh request xuyên các services/hops |
| **p95 / p99** | Phân vị latency: 95%/99% observations không vượt ngưỡng |
| **SLO** | Service Level Objective |
| **High Cardinality** | Quá nhiều giá trị metric labels khác nhau |
| **Canary Release** | Mở tính năng/policy cho một phần nhỏ traffic |
| **Rollback / Roll-forward** | Quay lại cấu hình cũ / sửa và tiếp tục tiến lên |
| **Graceful Drain** | Ngừng nhận requests mới và kết thúc in-flight trước shutdown |

## Tài liệu tham khảo chính thức

Các nguồn dưới đây là tài liệu từ **Alibaba Cloud**, **Spring Cloud/Spring Framework** và **Resilience4j**, dùng để định hướng nội dung cho môi trường năm **2026**. Các thông số và API có thể khác theo Spring Boot 3.5/4.0, Spring Cloud 2025.0/2025.1, SCA Sentinel 1.8.9, MSE edition/Region và HTTP client. Các số trong ví dụ (ms, QPS, permits, Pods) là **giả định lab**, không là cấu hình hoặc SLA chung.

### A. Spring Cloud Alibaba và Sentinel

1. [Spring Cloud Alibaba – 2025.x release notes, compatibility matrix](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/).
2. [Spring Cloud Alibaba – Sentinel overview, current limiting và downgrade](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/overview/).
3. [Spring Cloud Alibaba – Sentinel quick start, @SentinelResource](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/quick-start/).
4. [Spring Cloud Alibaba – Sentinel advanced guide, dynamic rules và RestTemplate](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/advanced-guide/).

### B. Spring Cloud, OpenFeign và CircuitBreaker

5. [Spring Cloud OpenFeign – timeout, default Retryer và circuit breaker](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html).
6. [Spring Cloud CircuitBreaker – Resilience4j configuration](https://docs.spring.io/spring-cloud-circuitbreaker/reference/spring-cloud-circuitbreaker-resilience4j/circuit-breaker-properties-configuration.html).
7. [Spring Cloud CircuitBreaker – Bulkhead pattern support](https://docs.spring.io/spring-cloud-circuitbreaker/reference/spring-cloud-circuitbreaker-resilience4j/bulkhead-pattern-supporting.html).
8. [Spring Cloud CircuitBreaker – Bulkhead properties](https://docs.spring.io/spring-cloud-circuitbreaker/reference/spring-cloud-circuitbreaker-resilience4j/bulkhead-properties-configuration.html).
9. [Spring Framework – REST clients and HTTP request factories](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html).

### C. Resilience4j

10. [Resilience4j – Getting Started, Java decorators và retry](https://resilience4j.readme.io/docs/getting-started).
11. [Resilience4j – Spring Boot 3 configuration/annotations/aspect order](https://resilience4j.readme.io/docs/getting-started-3).
12. [Resilience4j – Bulkhead design and implementations](https://resilience4j.readme.io/docs/bulkhead).

### D. Alibaba Cloud MSE

13. [MSE Cloud-native Gateway – Configure route timeout policy (2026)](https://www.alibabacloud.com/help/en/mse/user-guide/configure-timeout-policy).
14. [MSE Cloud-native Gateway – Configure retry policy (2026)](https://www.alibabacloud.com/help/en/mse/user-guide/configure-retry-policy).
15. [MSE – Configure route and backend policy](https://www.alibabacloud.com/help/en/mse/user-guide/create-route).
16. [MSE Microservices Governance – Capabilities and onboarding](https://www.alibabacloud.com/help/en/mse/user-guide/microservice-governance/).
17. [MSE Microservices Governance – Concurrency isolation rules](https://www.alibabacloud.com/help/en/mse/user-guide/configure-isolation-rules-1).
18. [MSE Microservices Governance – Circuit breaking rules (2026)](https://www.alibabacloud.com/help/en/mse/user-guide/configure-circuit-breaking-rules-1).

### E. Đọc thêm trước production

19. [Spring Cloud OpenFeign – Fallbacks, CircuitBreaker names, Retryer](https://docs.spring.io/spring-cloud-openfeign/docs/current/reference/html/).
20. [Spring Cloud CircuitBreaker – TimeLimiter và properties priority](https://docs.spring.io/spring-cloud-circuitbreaker/docs/current/reference/html/spring-cloud-circuitbreaker-resilience4j.html).

### Tổng kết

Thiết kế resiliency giữa microservices phải bắt đầu từ **business correctness và end-to-end deadline**. Hãy phân bổ timeout cho từng hop, chỉ retry khi có **idempotency/outcome xác định, budget và backoff**, sử dụng **bulkhead** để cô lập dependency chậm và **circuit breaker** để fail-fast khi lỗi kéo dài. Chọn rõ policy owner giữa **MSE Gateway, MSE Governance, Sentinel, Resilience4j và OpenFeign**; kiểm tra retry thực tế bằng trace vì defaults có thể khác với một nút bật/tắt trên console. Với **payment/inventory mutations**, timeout không có nghĩa transaction rollback: cần durable idempotency và reconciliation. Một hệ thống trả kết quả nhanh nhưng **mất đơn hàng hoặc thu tiền trùng** vẫn là hệ thống không đạt yêu cầu.
