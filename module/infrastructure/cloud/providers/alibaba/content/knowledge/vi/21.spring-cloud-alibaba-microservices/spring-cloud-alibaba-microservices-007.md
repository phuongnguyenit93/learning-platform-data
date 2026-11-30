# Sentinel và thiết kế flow control hoặc circuit breaking với Spring Cloud Alibaba

## 1. Bối cảnh: flash sale làm chậm Inventory, kéo sập cả Orders

Nền tảng thương mại điện tử triển khai Spring Boot microservices trên **Alibaba Cloud ACK/ECS**. Ứng dụng `orders-service` nhận requests qua API Gateway/ALB, gọi `inventory-service` để giữ hàng, `pricing-service` để báo giá, `payment-service` để thanh toán và ghi giao dịch trong RDS/PolarDB. Một chiến dịch giảm giá đột ngột làm lượng truy cập tăng gấp 20; Inventory bắt đầu trả lời chậm, số kết nối và threads chờ downstream tăng, rồi Orders cũng trả HTTP 5xx. Đây là **cascading failure**: lỗi của một dependency lan ra nhiều dịch vụ.

Một cách xử lý thô là tăng số Pod Orders. Nhưng thêm Pod khi **Inventory DB đã quá tải** có thể làm tăng đồng thời số requests đang chờ, khiến cả hệ thống suy giảm nhanh hơn. Một cách khác là luôn trả giá trị fallback `stockAvailable=true`; nó giảm lỗi kỹ thuật trên dashboard nhưng có thể tạo đơn hàng vượt tồn kho.

**Sentinel**, tích hợp trong **Spring Cloud Alibaba (SCA)**, cung cấp các cơ chế **flow control (giới hạn tốc độ/đồng thời), circuit breaking (ngắt tạm thời đường gọi không ổn định), system protection và một số dạng traffic shaping**. Nó giúp áp dụng ranh giới bảo vệ ở đúng resource, nhưng **không thay thế** business validation, transactional idempotency, retry policy hay cơ sở dữ liệu nguồn sự thật.

Trong chương **Microservices với Spring Cloud Alibaba** của module **CLOUD_PROVIDERS_ALIBABA**, bài học kết hợp các khái niệm Spring Boot/SCA với hạ tầng Alibaba Cloud: Nacos cho rule config, ACK/ECI/ECS cho replicas, API Gateway/ALB cho edge traffic, RDS/PolarDB làm downstream, RocketMQ/SMQ cho async buffering, RAM/VPC bảo vệ cấu hình và CloudMonitor/SLS/ARMS để quan sát. Tập trung vào cách **chọn flow control hay circuit breaking**, xác định ngưỡng và hành vi fail-safe, kiểm thử và vận hành thực tế.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao **QPS limit**, **concurrent-thread isolation** và **circuit breaker** không thể dùng thay nhau.
2. Xác định resource boundaries cho HTTP endpoints, Feign calls, nghiệp vụ và downstream DB/HTTP/RocketMQ.
3. Thiết kế `FlowRule` theo QPS hoặc concurrent threads; hiểu **direct/relate/chain**, **fast reject/warm-up/uniform queue**.
4. Thiết kế `DegradeRule` theo **slow request ratio, error ratio, error count** với `minRequestAmount`, `statIntervalMs`, `timeWindow` và trạng thái **CLOSED/OPEN/HALF_OPEN**.
5. Tích hợp SCA Sentinel với `@SentinelResource`, `blockHandler`, `fallback`, OpenFeign và Spring Cloud Gateway theo phiên bản phù hợp.
6. Phân biệt **in-memory rules**, **Sentinel Dashboard** và **persistent rule datasource trên Nacos**; tránh rule biến mất khi Pod khởi động lại.
7. Hiểu giới hạn **per-instance** khi chạy nhiều ACK Pods và khi nào cần token server cluster flow control hoặc rate limiting ở API Gateway.
8. Chọn HTTP response/fallback an toàn: 429/503, Retry-After, stale read có gắn cờ, không báo giao dịch thanh toán thành công khi dependency lỗi.
9. Định nghĩa metrics, SLO, load/chaos tests, rollout, cảnh báo, security và chi phí.
10. Hoàn thành lab flash sale, lỗi Inventory, half-open probe, dynamic Nacos rules và phân tích p95/p99, block rate.

**Thông điệp cốt lõi:** *Flow control bảo vệ capacity khi có quá nhiều yêu cầu; circuit breaking bảo vệ khi dependency không còn khỏe.* Cả hai phải đi kèm **timeout, concurrency budget, idempotency và business correctness**.

## 2. Bản đồ kiến trúc và các vị trí đặt hàng rào bảo vệ

```mermaid
flowchart TB
    U["Client / Mobile"] --> APIG["Alibaba Cloud APIG / ALB"]
    APIG --> ORD["Orders Pods trên ACK"]
    ORD -->|"sync HTTP"| INV["Inventory Pods + RDS"]
    ORD -->|"sync HTTP"| PAY["Payment service / provider"]
    ORD -->|"sync HTTP"| PRICE["Pricing service / cache"]
    ORD -->|"async event"| MQ["RocketMQ / SMQ"]
    MQ --> NOTIFY["Email / Analytics workers"]
    N["Nacos config: flow/degrade rules"] -.-> ORD
    S["Sentinel engine trong mỗi app instance"] -.-> ORD
    S -.-> INV
    M["SLS/ARMS/CloudMonitor + metrics"] -.-> S
```

Trên sơ đồ có **nhiều tầng chống quá tải**:

| Tầng | Công cụ | Vấn đề chính được xử lý | Không thay thế |
| --- | --- | --- | --- |
| Internet/edge | APIG, WAF, ALB, authentication/rate limit | Abuse, burst đầu vào, per-client quotas | Business resource isolation |
| Service runtime | Sentinel `FlowRule` | Per-resource QPS hoặc concurrent calls | Global quota giữa tất cả Pods nếu chỉ dùng local rules |
| Dependency health | Sentinel `DegradeRule` | Downstream chậm/lỗi nhiều, tự ngắt tạm | HTTP timeout hoặc xác thực payment outcome |
| Thread/connection pools | Bounded executors, DB pool, Feign/HTTP clients | Ngăn một dependency chiếm hết threads/connections | Cross-instance limit |
| Async buffering | ApsaraMQ/SMQ, outbox | Tách thời gian, đệm burst cho background work | Instant feedback của bước bắt buộc |
| Elastic compute | ACK HPA/Cluster Autoscaler, ECS scaling | Thêm capacity khi thực sự cần | Ngăn overload ngay lập tức trước khi scale |
| Observability | SLS/ARMS/CloudMonitor, Sentinel metrics | Phát hiện rule overblocking và lỗi thật | Rule correctness / incident response |

### 2.1. Sentinel chạy ở đâu?

Với Spring Boot/Java, **Sentinel Core chạy trong process ứng dụng**. Mỗi Orders Pod có rule manager và traffic statistics của chính nó, trừ khi bật cơ chế cluster flow control chuyên biệt. Nacos là **nguồn cấu hình**; Dashboard là **control plane/observability**; bản thân Nacos hoặc Dashboard **không thực hiện quyết định chặn từng request** của ứng dụng.

### 2.2. Tại sao chỉ thêm replicas không đủ?

Giả sử một Orders Pod chỉ nên gửi tối đa **30 request/s** tới inventory. Với **5 Pod**, đặt local 30 QPS có thể cho tổng gần **150 request/s**, tùy cách load balance. Nếu Inventory chỉ chịu 60 request/s thì ngưỡng này vẫn quá cao. Cần điều tiết trên gateway, global token budget hoặc local threshold đã tính theo số replicas, đồng thời bảo vệ Inventory từ chính phía nhận.

### 2.3. Nguồn sự thật và fallback

Sentinel là thành phần **điều khiển lưu lượng**; RDS/PolarDB vẫn là nguồn sự thật cho stock/payment/order. Khi Inventory không khả dụng, có thể trả `UNKNOWN` hoặc `503` và yêu cầu thử lại, **không** tự chuyển `stock=UNKNOWN` thành `stock=AVAILABLE`. Với dashboard giá/catelog có thể chọn cache cũ **nếu người dùng thấy rõ độ tươi dữ liệu** và nghiệp vụ cho phép.

## 3. Phân biệt flow control, circuit breaking, timeout, retry và fallback

| Cơ chế | Câu hỏi quyết định | Tín hiệu | Tác dụng | Rủi ro nếu lạm dụng |
| --- | --- | --- | --- | --- |
| **Flow control** | Quá nhiều requests so với capacity? | QPS, concurrent threads, caller/route | Chặn/trễ có kiểm soát để bảo vệ tài nguyên | Threshold quá thấp → mất traffic hợp lệ |
| **Circuit breaking** | Dependency chậm hoặc lỗi quá nhiều? | Slow ratio, error ratio/count trong cửa sổ | Mở mạch, fail-fast, thử half-open | Open quá dễ hoặc không phục hồi đúng |
| **Timeout** | Một attempt được chờ tối đa bao lâu? | Duration/deadline | Dừng chờ, giải phóng tài nguyên | Timeout ngắn → false failure; dài → saturation |
| **Retry** | Có thể thử lại lỗi transient không? | Error classification + remaining deadline | Tăng xác suất hoàn tất | Retry storm, double business side effect |
| **Fallback** | Có câu trả lời giảm cấp hợp lệ không? | BlockException hoặc business exception | Trả cached/limited/error response phù hợp | Che dữ liệu sai bằng `200 OK` giả |
| **Bulkhead** | Một dependency có thể dùng bao nhiêu threads/connections? | Pool/semaphore | Ngăn lan truyền lỗi giữa chức năng | Pool nhỏ hơn demand → quá nhiều reject |
| **Queue buffering** | Có cần xử lý ngay không? | Business async contract/backlog | Hấp thụ burst và xử lý sau | Backlog/retention, không biết trạng thái ngay |
| **Autoscaling** | Tải ổn định cao có cần thêm capacity? | CPU, RPS, lag, custom metrics | Tăng worker resources | Scale chậm hoặc mở quá nhiều connection tới DB |

### 3.1. Một tình huống, ba quyết định khác nhau

Inventory service bình thường xử lý 100 requests/s với p99 = 80 ms:

- Nếu Orders bất ngờ gửi **500 requests/s** dù Inventory vẫn khỏe: **FlowRule QPS** hoặc gateway rate limit bảo vệ capacity.
- Nếu Inventory chỉ còn 30 requests/s nhưng **80% requests mất 2 giây**: **DegradeRule slow-request ratio** có thể ngắt sớm để Orders không giữ threads chờ.
- Nếu payment call đang chạy 10 giây dù client chỉ còn 800 ms deadline: cần **timeout/deadline propagation**; circuit breaker không thay được timeout của lần gọi đang thực hiện.

### 3.2. Cơ chế có thể cùng kích hoạt

Một request có thể chạm QPS threshold trước khi đi tới downstream; khi đó `FlowException` và `blockHandler` chạy. Nếu qua QPS nhưng circuit đang `OPEN`, request có thể bị chặn bởi `DegradeException` thay vì gọi dependency. Nếu qua cả hai và dependency ném exception, `fallback` (nếu có) được chọn. **Không gom tất cả thành một counter `error`**.

## 4. Tương thích phiên bản Spring Cloud Alibaba và Sentinel năm 2026

Theo tài liệu phát hành chính thức SCA tại thời điểm biên soạn:

| SCA version line | Spring Boot | Spring Cloud | Sentinel core theo BOM | Ghi chú |
| --- | --- | --- | --- | --- |
| **2025.0.0.0** | 3.5.0 | 2025.0.0 | 1.8.9 | Nhánh Boot 3.5/Spring Cloud 2025.0 |
| **2025.1.0.0** | 4.0.0 | 2025.1.0 | 1.8.9 | Nhánh Boot 4 / Jackson 3 compatibility |

**Không tự ghép** SCA `2025.1.0.0` với Boot 3.2 hoặc Sentinel `1.6.x` chỉ vì Maven vẫn resolve được dependency. Chọn một **Spring Boot–Spring Cloud–SCA BOM** được công bố tương thích, rồi kiểm tra Spring Cloud Gateway/OpenFeign/Nacos/Sentinel adapters trên cùng nhánh. Một số tài liệu cũ dùng `spring-cloud-starter-alibaba-sentinel` nhưng API/transport/tên cấu hình vẫn tương tự; phải đối chiếu version chính xác.

### 4.1. Sentinel 1.8.x khác những ví dụ legacy

Từ **1.8.0**, circuit breaking được thiết kế theo **slow request ratio**, **error ratio** và **error count**, với state `CLOSED/OPEN/HALF_OPEN`. Tài liệu 1.6/1.7 có các ví dụ `DEGRADE_GRADE_RT` theo average response time kiểu cũ; **không copy trực tiếp** để thiết kế threshold trong dự án 1.8.9.

### 4.2. API của Alibaba Cloud không cùng version với OSS library

**Spring Cloud Alibaba** là tập tích hợp Java, còn **Alibaba Cloud APIG/ALB/Nacos managed** là dịch vụ cloud vận hành riêng. Thêm starter không tự bật APIG rate limit hoặc cấp quyền Nacos. Kiểm tra Region, edition, network/ACL, console và khả năng managed service khi deploy.

## 5. Sentinel Core: resource → entry → statistics → rule → quyết định

Sentinel bảo vệ một **resource** — đơn vị được quan sát và giới hạn, ví dụ tên logic `inventoryQuery`, endpoint `GET:/inventory/{sku}` hoặc một Feign call. App đi vào resource qua **Sentinel entry** (explicit API, annotation proxy, servlet filter hoặc framework adapter), Sentinel kiểm tra một **slot chain** với thống kê và rules, rồi cho request đi tiếp hoặc ném `BlockException`.

```mermaid
flowchart LR
    R["HTTP / @SentinelResource / Feign entry"] --> CTX["Context and resource name"]
    CTX --> SLOT["Sentinel slot chain"]
    SLOT --> SYS["System / Authority checks"]
    SYS --> FLOW["FlowSlot and QPS/thread/param rules"]
    FLOW --> DEG["DegradeSlot circuit breaker"]
    DEG -->|Pass| BIZ["Business code / downstream"]
    DEG -->|Block| HAND["BlockException → blockHandler"]
    BIZ --> STAT["RT, success/error, QPS stats"]
    STAT -.-> SLOT
```

Sơ đồ mô tả **logic**, không cam kết thứ tự class slots chính xác giữa mọi Sentinel versions/adapters; thuật toán thực dùng SPI/slot chain. Điều quan trọng: `@SentinelResource(value="inventoryQuery")` định danh tài nguyên, **không đặt limit**. Limit phát sinh khi có `FlowRule`, `DegradeRule`, `ParamFlowRule` hoặc rule tương ứng **trùng resource name**.

### 5.1. Những tên resource thường dùng

| Resource | Owner | Vì sao |
| --- | --- | --- |
| `GET:/v1/catalog/search` | Edge/API | QPS cao, read-only, có fallback cached |
| `inventoryQuery` | Orders | Giới hạn lookup tới Inventory API |
| `reserveStock` | Inventory | Hạn chế đồng thời writes/locks RDS |
| `paymentAuthorization` | Payments | Fail-fast khi provider chậm, không fabricate success |
| `orderReportExport` | Reporting | Chống export song song chiếm CPU/OSS |
| `inventoryFeign:getAvailability` | Feign adapter | Theo dõi dependency health độc lập HTTP route |

### 5.2. Tránh resource cardinality explosion

**Không** dùng `resource="GET:/orders/1001"`, `resource="GET:/orders/1002"` cho mỗi ID, hoặc `resource="tenant:actual-user-ID"` với hàng triệu values. Rule/metrics sẽ phình và tăng CPU/memory. Dùng tên template `GET:/orders/{id}`; nếu muốn hot-key protection dùng **parameter flow control** với giá trị index có cardinality budget và tránh đưa PII vào labels.

### 5.3. Phải thực sự đi qua Sentinel entry

Annotation được AOP/proxy intercept; gọi method từ chính class đó qua `this.method()` có thể **bypass proxy**. Tương tự, đặt `@SentinelResource` lên một utility không được Spring quản lý hoặc tự new object có thể không được instrumentation. Luôn test **response under pressure** chứ không chỉ kiểm tra annotation có trong source code.

## 6. FlowRule: giới hạn QPS hoặc số request đồng thời

**FlowRule** có các trường quan trọng:

| Field | Ý nghĩa | Giá trị ví dụ |
| --- | --- | --- |
| `resource` | Tên resource chính xác | `inventoryQuery` |
| `grade` | `FLOW_GRADE_QPS` hoặc `FLOW_GRADE_THREAD` | QPS |
| `count` | Ngưỡng theo `grade` | 80 QPS hoặc 20 concurrent calls |
| `limitApp` | Caller/origin được rule áp dụng; mặc định `default` | `default` |
| `strategy` | `DIRECT`, `RELATE`, `CHAIN` | `DIRECT` |
| `refResource` | Resource liên quan/entrance cho relate/chain | `createOrder` |
| `controlBehavior` | Fast reject, warm-up, uniform rate limiter | Reject |
| `warmUpPeriodSec` | Giai đoạn tăng dần cho warm-up | 30 giây |
| `maxQueueingTimeMs` | Giới hạn chờ trong uniform queue | 200 ms |
| `clusterMode` | Bật kiểm soát theo token server nếu có config | `false` |

### 6.1. QPS limit

QPS rule đo **số lần đi vào resource trên giây**, không đo tổng body bytes hoặc chi phí SQL. Với 1 Orders Pod `FlowRule(resource=inventoryQuery,grade=QPS,count=80)`, nếu request inflow vượt threshold, Sentinel có thể `FlowException` những requests đến tiếp.

**Không suy** rằng toàn ACK cluster giới hạn 80 QPS. Nếu chạy 5 Pods thì tổng có thể gần **5 × 80 = 400 QPS** khi tải đều và local rule trên mỗi Pod. Nếu traffic không đều, một Pod có thể block ở 80 dù Pod khác còn rảnh.

### 6.2. Concurrent-thread count

Concurrent rule đếm các **entries đang thực thi** trong một resource, thích hợp để bảo vệ pool/đường gọi chậm. Ví dụ nếu mỗi Inventory call mất 200 ms và Orders phục vụ 50 QPS, trung bình có khoảng:

```text
Concurrency ≈ arrival_rate × response_time
            ≈ 50 requests/s × 0.2 s
            ≈ 10 in-flight calls.
```

Nếu latency tăng lên 1.2 s, cùng 50 QPS có thể tạo **60 in-flight calls**, làm cạn thread/connection pool. Đặt `FLOW_GRADE_THREAD,count=25` có thể cô lập tài nguyên trước khi pool bị exhausted. Đây là **ước lượng Little's law**, không phải số thread cố định Sentinel sẽ cấp cho bất kỳ app. Với async/reactive pipelines, phải hiểu adapter count entry lifetime và thread semantics, không gán máy móc servlet thread model.

### 6.3. Ưu tiên nào?

| Dữ liệu quan sát | Rule nên xem trước | Lý do |
| --- | --- | --- |
| Flash sale requests rất lớn, dependency khỏe | QPS limit tại edge và per resource | Cắt burst ngay |
| Latency dependency tăng, threads chờ | Concurrent rule + circuit breaker | Cô lập tài nguyên và fail-fast |
| Nhiều requests lặp vào một SKU nóng | ParamFlowRule | Hạn chế hot key thay vì toàn API |
| Tenant/caller lạm dụng một route | Authenticated caller quota ở gateway; `limitApp` nếu trusted origin | Không để mọi tenant dùng chung một budget |
| Mỗi instance tải không đều hoặc quota toàn hệ rất nghiêm | Cluster token limit / APIG rate limit | Local threshold không cộng chính xác thành global |

## 7. Traffic shaping: fast reject, warm-up và uniform rate limiting

Sentinel không chỉ có `count`; `controlBehavior` quyết định **hành vi khi tốc độ vào vượt ngưỡng**.

| Behavior | Tên hằng trong Sentinel Java | Cách hành xử | Khi nên dùng |
| --- | --- | --- | --- |
| **Fast reject** | `CONTROL_BEHAVIOR_DEFAULT` | Từ chối ngay bằng `FlowException` khi không đủ budget | API latency-sensitive, payment/inventory cần fail-fast |
| **Warm-up** | `CONTROL_BEHAVIOR_WARM_UP` | Sau khi ít tải, cho QPS tăng dần tới mức ổn định | Pod mới tạo, cache/DB connection pools cần thời gian nóng |
| **Uniform rate limiter** | `CONTROL_BEHAVIOR_RATE_LIMITER` | Điều tiết đều, có thể cho một phần requests chờ trong giới hạn | Background jobs, outbound API quota, không yêu cầu latency thấp |
| **Warm-up + rate limiter** | `CONTROL_BEHAVIOR_WARM_UP_RATE_LIMITER` nếu adapter/version hỗ trợ | Kết hợp khởi động chậm và ra đều | Cần kiểm thử theo build Sentinel thực |

### 7.1. Fast reject giúp giữ latency tail

Giả sử Inventory mỗi instance chỉ chịu 60 QPS mà upstream gửi 180 QPS. Fast reject khoảng phần vượt ngưỡng sớm, giúp **60 requests hợp lệ** có cơ hội đạt latency SLO thay vì 180 requests đều rơi vào queue phía DB và timeout. **Đừng retry trực tiếp mọi 429 ngay lập tức**: client/backoff/rate limit cần hợp tác; 429 có thể làm tổng lượt thử tăng nếu không có chính sách.

### 7.2. Warm-up cho Pod mới

Pod trên ACK vừa khởi động có thể đang nạp caches/JIT, kết nối RDS và load credentials. Nếu nhận 200 QPS ngay, p99 có thể cao dù pod đủ capacity sau 30 giây. Warm-up nâng ngưỡng cho phép dần trong `warmUpPeriodSec`, **không** phải startup readiness probe và không tự bảo đảm database đã healthy.

Với HPA rolling scale, nên kết hợp readiness/startup probes, connection pool readiness và warm-up. Nếu cấu hình Warm-up quá thấp, Pod mới có thể block phần lớn traffic dù toàn cluster còn headroom; đo cả error/blocked rate khi rollout.

### 7.3. Uniform queue có thể tăng độ trễ

Uniform rate limiter cho requests **chờ có giới hạn** trước khi được thực thi. Không nhầm nó với **durable message queue**: nếu Pod chết, requests đang chờ trong process có thể bị mất; nếu queueing time vượt HTTP deadline, client timeout trước khi được xử lý. Ví dụ API tổng deadline 500 ms, chỉ cho phép `maxQueueingTimeMs=100` nếu còn margin cho downstream và return path.

```text
HTTP total deadline          500 ms
Sentinel queueing allowance  100 ms
Inventory p99                200 ms
Network + app overhead       100 ms
Safety margin                100 ms
```

Các số trên là **budget minh họa**, không phải cấu hình được Sentinel tự đồng bộ với API Gateway. Nếu cần chờ vài phút/giờ, trả `202` và dùng RocketMQ/SMQ/CloudFlow; đừng giữ HTTP threads chờ trong Sentinel.

### 7.4. Chọn behavior theo SLO

- **Checkout payment authorization:** fast reject và trạng thái có thể retry/unknown rõ ràng; không xếp hàng vô hạn.
- **Inventory read-only:** fast reject hoặc degrade tới cached read **được đánh dấu stale**, không dùng giá trị cũ cho bước commit.
- **Batch export:** queueing/rate limiting ngắn hoặc async job queue nếu thời gian dài; giới hạn RDS concurrent queries.
- **Pod cold start:** warm-up với readiness; đánh giá kỹ khi cluster scale xuống rồi tăng lại.

## 8. Flow strategy: DIRECT, RELATE, CHAIN và caller origin

Ngoài ngưỡng, Sentinel hỗ trợ flow control theo **invocation relationship**.

| Strategy | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **DIRECT** | Giới hạn resource dựa trên thống kê/caller origin của chính resource | `inventoryQuery` tối đa 60 QPS trên instance |
| **RELATE** | Giới hạn một resource theo lượng gọi của resource liên quan | Bảo vệ `readStock` khi `reserveStock` đang quá tải |
| **CHAIN** | Giới hạn resource theo entrance context hoặc call chain xác định | Chỉ áp limit `dbRead` khi được gọi từ `reportExport` |

### 8.1. Direct là mặc định hợp lý

Khi chưa có nhu cầu phức tạp, dùng `DIRECT` trên một resource có tên ổn định. Dễ hiểu trên Dashboard, dễ load test và giảm rủi ro sai `refResource`/context. `limitApp=default` không phải tenant-level quota; muốn phân nguồn gọi, cần **trusted `origin`** do `RequestOriginParser`/trusted gateway gắn, không tin header do client tự gửi.

### 8.2. Relate để ưu tiên nghiệp vụ quan trọng

Giả sử `reserveStock` là luồng **ghi** trong flash sale và `searchStock` là luồng **đọc**. Khi ghi đang cao, hệ thống có thể muốn giảm tốc độ đọc để ưu tiên transactions có giá trị. `RELATE` cho phép ràng buộc rule của resource A vào thống kê resource B. Nhưng **sai chiều** có thể chặn payment/stock write thay vì report read; phải vẽ trước quan hệ và diễn tập.

### 8.3. Chain cần context được propagate đúng

Một method `dbRead` có thể được gọi từ `checkout` và `reportExport`. Nếu chỉ muốn throttle export, có thể theo chain/entrance. Tuy nhiên Spring AOP, Reactor, thread pool/async context và call chain phải được instrument phù hợp; nếu context mất giữa threads, rule có thể không kích hoạt như dự định. **Không dựa vào CHAIN để thực thi security policy**; nó là traffic rule không phải authorization.

### 8.4. Bảo vệ theo caller

Trong Sentinel, origin có thể được thiết lập bằng `RequestOriginParser` cho HTTP/web integration hoặc `ContextUtil.enter` trong programmatic entry. Không lấy IP/người dùng chưa xác thực làm trusted origin. Với per-tenant quota ở Internet edge, **API Gateway rate limiting + authenticated identity** thường là lớp thích hợp hơn, phối hợp với Sentinel per-service resource protection.

## 9. Hotspot parameter flow control và system protection

### 9.1. Một SKU nóng không nên làm cả API bị chặn

Flash sale cho SKU `A100` tạo 90% requests ở endpoint `/inventory/{sku}`. Giới hạn toàn endpoint 100 QPS sẽ chặn cả SKU khác ít tải. **ParamFlowRule** có thể áp riêng lên tham số có chỉ số được chọn, ví dụ `skuId` ở index 0, với threshold theo key và exception item cho một số giá trị.

```java
// Ví dụ cấu hình ParamFlowRule trong lab; cần dependency param-flow của Sentinel.
ParamFlowRule skuRule = new ParamFlowRule("inventoryBySku")
    .setParamIdx(0)
    .setCount(5);
ParamFlowRuleManager.loadRules(java.util.List.of(skuRule));

// Ở entry dùng arguments để Sentinel đọc paramIdx=0:
Entry entry = null;
try {
    entry = SphU.entry("inventoryBySku", EntryType.IN, 1, skuId);
    // Đọc tồn kho của skuId trong service lab.
} catch (BlockException ex) {
    // Trả RATE_LIMITED / 429 theo HTTP contract của lab.
} finally {
    if (entry != null) {
        entry.exit(1, skuId); // Quan trọng: exit cùng args đã truyền vào entry.
    }
}
```

`skuId` ở code là placeholder phải được lấy từ method input đã validate; cần import `Entry`, `EntryType`, `SphU`, `BlockException` và các classes ParamFlow tương ứng. Với `SphU.entry(..., args)`, **phải gọi `entry.exit(count, args)` tương ứng** để thống kê tham số và context chính xác. **Không** gắn raw customer email/phone/PII làm parameter labels; thống kê hot parameters có thể nhiều key, hãy giới hạn cardinality và kiểm tra hiệu năng nếu keys thay đổi liên tục. Hotspot rule **không ngăn** bot xoay hàng triệu SKU để bypass quota; cần WAF/auth/quota ở edge.

### 9.2. SystemRule bảo vệ máy/instance

Ngoài FlowRule, Sentinel có **system adaptive protection rules** dựa trên một số chỉ số như load, CPU usage, average RT, inbound QPS hoặc thread count theo phiên bản và chế độ. Đây là lớp **local instance stability**, không thay cho ACK HPA/cluster capacity hoặc giới hạn DB connection pools. Tránh set system CPU/load threshold rất thấp chỉ vì một máy benchmark nhỏ, vì tài nguyên giữa ECS/containers khác nhau.

### 9.3. AuthorityRule là traffic origin control, không là IAM

`AuthorityRule` có thể allow/deny dựa trên origin **được ứng dụng nhận diện**. Nó không thay **RAM, RBAC, JWT claims, API Gateway auth, database GRANT hoặc VPC SG**. Nếu request origin đến từ header giả mạo, dùng AuthorityRule như cơ chế bảo mật duy nhất là không an toàn.

## 10. Circuit breaking với DegradeRule: ba chiến lược từ Sentinel 1.8

**Circuit breaker** không chặn vì có quá nhiều requests, mà chặn khi resource/downstream có dấu hiệu **không khỏe** dựa trên kết quả calls trong một khoảng thống kê. Sentinel 1.8.x có ba cơ chế:

| `grade` / strategy | `count` là gì? | Điều kiện bật | Phù hợp |
| --- | --- | --- | --- |
| **Slow request ratio** | Ngưỡng **maximum allowed response time**, đơn vị **milliseconds** | Tỷ lệ calls có RT lớn hơn `count` vượt `slowRatioThreshold`, đủ min requests | Dependency chậm dần, sắp cạn threads |
| **Error ratio** | Ngưỡng tỷ lệ exception, trong khoảng **0–1** | Exception ratio > `count`, đủ min requests | Lỗi HTTP/client/backend tăng cao và được phân loại đúng |
| **Error count** | Số lượng exceptions trong statistics window | Error count > `count`, đủ min requests | Lỗi tuyệt đối trong cửa sổ dài hơn |

### 10.1. Các thuộc tính bắt buộc hiểu

| Field | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `resource` | Tên resource logic đang có entries | `inventoryFeignCall` |
| `grade` | Một trong ba breaker strategies | `DEGRADE_GRADE_EXCEPTION_RATIO` |
| `count` | Threshold có ý nghĩa **khác nhau theo grade** | 0.5 ratio hoặc 500 ms |
| `timeWindow` | Thời gian circuit giữ **OPEN**, đơn vị **giây** | 10s |
| `minRequestAmount` | Số calls tối thiểu trong statistics window trước khi đánh giá | 20 |
| `statIntervalMs` | Độ dài thống kê, đơn vị **milliseconds** | 10.000 ms |
| `slowRatioThreshold` | Tỷ lệ slow calls khiến slow-ratio breaker mở | 0.6 |

**Không nhầm `timeWindow` là thống kê, hoặc `statIntervalMs` là thời gian OPEN.** Ví dụ `timeWindow=10` nghĩa là 10 **giây**; `statIntervalMs=10000` là 10 **nghìn mili-giây**. Với slow request ratio, `count=500` nghĩa là **RT tối đa 500 ms**, **không** phải 500 calls hay ratio 500.

### 10.2. Slow request ratio

Giả sử rule:

```text
resource=inventoryFeignCall
grade=SLOW_REQUEST_RATIO
count=500 ms (RT threshold)
slowRatioThreshold=0.60
minRequestAmount=20
statIntervalMs=10000 ms
timeWindow=10 seconds
```

Trong 10 giây gần nhất có 50 calls đủ điều kiện, 35 calls mất hơn 500 ms → slow ratio **70%** > 60% → mở mạch. Sentinel ngừng gọi thực tế trong thời gian OPEN, trả `DegradeException`/blockHandler sớm. Nó **không** tự cancel 35 HTTP calls đã hoàn tất chậm; timeout/concurrency budgets vẫn cần.

### 10.3. Error ratio

```text
resource=paymentPartnerQuery
grade=EXCEPTION_RATIO
count=0.50
minRequestAmount=20
statIntervalMs=10000 ms
timeWindow=15 seconds
```

Nếu 30 calls hoàn tất, 18 có exceptions được ghi nhận → error ratio 60% > 50% → breaker mở (sau khi đạt điều kiện thống kê thực tế). **HTTP 500 response không phải lúc nào cũng là Java exception**: một client method trả `ResponseEntity(status=500)` nhưng không throw có thể không được thống kê là exception. Cần adapter/decoder/trace error đúng, đồng thời không tính các business rejections hợp lệ (`OUT_OF_STOCK`, invalid payment card) như hạ tầng lỗi cần ngắt mạch.

### 10.4. Error count

```text
resource=notificationProviderCall
grade=EXCEPTION_COUNT
count=10 errors
minRequestAmount=10
statIntervalMs=60000 ms
timeWindow=30 seconds
```

Nếu có 11 lỗi trong 60 giây, breaker mở. Threshold **đếm tuyệt đối** nhạy với traffic volume: 11 lỗi/10.000 requests có thể vẫn khá khỏe, trong khi 5 lỗi/6 requests đã là lỗi nghiêm trọng nhưng không vượt count 10. Dùng **error ratio** khi cần chuẩn hóa theo volume; dùng **error count** khi số lỗi tuyệt đối có ý nghĩa rõ.

### 10.5. Error accounting: lỗi nào phải tính?

| Outcome | Tính là lỗi breaker? | Giải thích |
| --- | --- | --- |
| Network timeout/HTTP 5xx do dependency | Thường **có** | Cần client adapter throw/trace error |
| Connection refused/TLS failure | Có, nếu bảo vệ đúng resource | Đây là availability failure |
| `InventoryOutOfStock` hợp lệ | Thường **không** | Business result, không có nghĩa dependency unhealthy |
| `PaymentDeclined` hợp lệ | Thường **không** | Không ngắt cổng thanh toán vì card bị từ chối |
| `FlowException`/other `BlockException` | **Không** tính là downstream business exception theo breaker metrics | Flow rule đang bảo vệ capacity |
| `DegradeException` do breaker OPEN | Không phải thêm lỗi thực của dependency | Không tự nhân tỷ lệ lỗi khi đã mở |

Sentinel API cho phép `Tracer.trace(ex)` cho **programmatic entry** và annotation xử lý exceptions theo `exceptionsToIgnore` khi cấu hình. Kiểm tra `@SentinelResource` được proxy đúng và test metrics; fallback có thể **che exception khỏi caller**, nhưng breaker vẫn phải thấy failure ở đúng boundary để không nhận dạng dependency là healthy giả.

## 11. Trạng thái CLOSED → OPEN → HALF_OPEN và cơ chế hồi phục

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Slow/error threshold breached
    OPEN --> HALF_OPEN: timeWindow elapsed
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails / remains unhealthy
```

### 11.1. CLOSED

Requests đi qua, circuit breaker thống kê kết quả. Nếu đáp ứng **minRequestAmount** trong cửa sổ và threshold bị vượt, chuyển **OPEN**. MinRequestAmount hạn chế mở mạch vì vài calls đầu ít đại diện; nhưng đặt quá cao có thể khiến hệ thống quá tải trước khi đủ samples.

### 11.2. OPEN

Những request mới **không chạy downstream code** trong thời gian `timeWindow`. Trả một kết quả fail-fast có contract rõ: `503 Service Unavailable` hoặc degraded response hợp lệ với marker; nếu là edge QPS thì `429 Too Many Requests` thường phù hợp hơn. **Circuit OPEN không có nghĩa Inventory thực sự chết**; nó có nghĩa policy đang bảo vệ vì thống kê/health của resource cho thấy rủi ro.

### 11.3. HALF_OPEN

Sau timeWindow, Sentinel cho một số **probe calls** qua để thử khả năng phục hồi (hành vi cụ thể phụ thuộc 1.8.x). Probe thành công → CLOSED; probe thất bại → OPEN lại. **Không** cho hàng nghìn callers đồng thời probe sau timeout; nếu mọi instance mở/đóng cùng lúc có thể xảy ra thundering herd. Jitter, retries budget và deployment rollout góp phần giảm nguy cơ.

### 11.4. Thời gian OPEN không đồng nghĩa lỗi đã được sửa

`timeWindow=10` **không** “đợi 10 giây rồi tự cho tất cả requests qua”, mà là cửa sổ trước probe. Nếu downstream vẫn lỗi, mạch mở lại. Nếu downstream đã khỏe nhưng probe thất bại do network một lần, thời gian recovery kéo dài thêm; chọn `timeWindow` và minRequestAmount dựa vào kết quả load/chaos tests.

### 11.5. Local circuit vs toàn cụm

Mỗi Orders Pod theo dõi resource và mở/đóng circuit theo thống kê riêng. Một Pod nhận toàn requests thất bại có thể OPEN, Pod khác chưa OPEN. **Không nhầm** điều này với circuit breaker shared state toàn cluster. Đặt thêm protection ở dependency để đảm bảo nó được bảo vệ bất kể callers có cấu hình thế nào.

## 12. Thiết kế ngưỡng từ capacity/SLO thay vì đặt một con số may rủi

Để chọn threshold, đo **đường cong throughput–latency–errors** khi tăng tải trong Staging. Khi concurrency vượt capacity, queueing time tăng nhanh; một threshold QPS thấp hơn **knee point** cho phép giảm p99 và giữ downstream khỏe. Tránh lấy **QPS cao nhất thấy trong production** rồi áp thành limit: QPS đó có thể đã đi kèm mất SLO và retries.

### 12.1. Quy trình hiệu chỉnh từng bước

1. Xác định **business criticality**: inventory reserve write, stock read, payment authorize, analytics read.
2. Lấy **baseline**: throughput, CPU, RDS active connections, HTTP p50/p95/p99, error ratio, queue depth theo instance/route.
3. Chạy load test từ thấp lên cao, có ramp-up và steady state, xác định **capacity đáp ứng p99 SLO**.
4. Đặt **per-instance flow rule** dưới ngưỡng gây saturation, giữ headroom cho GC, retries và HA failover.
5. Bảo vệ downstream riêng bằng **concurrent-entry rule** nếu thời gian chờ biến động lớn.
6. Chỉ bật breaker khi có đủ **minRequestAmount** và nguyên nhân error/slow chính xác; lựa chọn `timeWindow` theo thời gian phục hồi thực.
7. Thử lỗi dependency với controlled fault injection, xem p99 của **upstream** có giảm và downstream có hồi phục không.
8. Quan sát tỷ lệ **blocked hợp lệ vs false blocks**, business conversion và số thao tác bắt buộc bị từ chối.
9. Triển khai canary 5–10% traffic, giám sát và rollback rule khi cần.

### 12.2. Ví dụ tính per-instance limit

Giả sử Inventory DB chấp nhận khoảng **240 read queries/s** ở p99 dưới 150 ms, trong đó **80 QPS** dành riêng cho internal/background và các ứng dụng khác. Budget còn **160 QPS** cho Orders. Nếu Orders có **4 Pods** phân phối đều, điểm khởi đầu có thể là:

```text
Total budget for Orders           = 160 QPS
4 Pods × 30 QPS local max         = 120 QPS
Headroom vs budget                = 40 QPS (~25%)
Background/other consumers        = 80 QPS
Max theoretical all consumers     = 200 QPS (< 240 QPS)
```

**Chỉ minh họa**: QPS đến một backend có thể không phân phối đều và không phải request nào cũng tiêu tốn đúng một SQL query. Có cache, retries, N+1 SQL và network overhead; vì vậy cần đo **actual downstream QPS**. Nếu HPA scale từ 4 lên 8 Pods với local 30 QPS, potential caller budget thành 240 QPS và có thể phá ngân sách ban đầu. Phải có global limiting hoặc policy điều chỉnh khi số replicas thay đổi.

### 12.3. Little's law cho concurrency

Với downstream response time bình quân 0.25s và 80 QPS:

```text
L = λ × W = 80 requests/s × 0.25s = 20 concurrent requests.
```

Nếu DB connection pool chỉ 25 và mỗi request giữ một connection, cho phép 80 concurrent entries là **quá cao**. Ngược lại, nếu phần lớn entry dùng cache và chỉ một phần gọi DB, cần đo concurrency thật theo dependency, không cứ `maxPoolSize=25` là `count=25`. `FLOW_GRADE_THREAD` là lightweight isolation, không thay bulkhead/pool sizing và timeout.

### 12.4. Quy tắc false positives

Breaker error ratio 50% với `minRequestAmount=5` có thể mở vì **3 lỗi trong 5 calls** lúc startup, gây mất availability không cần thiết. Đặt min requests đủ để thống kê ổn định theo traffic; với resource ít traffic, có thể dùng fallback và health checks thay vì breaker nhạy. Không cho **business 4xx** (user nhập sai) bị tính thành dependency errors khiến circuit mở.

## 13. Thiết lập Spring Boot/Spring Cloud Alibaba Sentinel bằng BOM

Ví dụ chọn một bộ version tương thích **Spring Boot 3.5.0 / Spring Cloud 2025.0.0 / Spring Cloud Alibaba 2025.0.0.0**, Sentinel 1.8.9 (theo release notes). **Không phải cam kết đây là bản vá mới nhất**; kiểm tra security fixes và bản phát hành trước khi build Production.

### 13.1. Maven BOM (rút gọn, có thể chạy khi cấu hình đủ project)

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>example.cloud.alibaba</groupId>
  <artifactId>orders-sentinel-lab</artifactId>
  <version>0.0.1-SNAPSHOT</version>
  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.5.0</version>
    <relativePath/>
  </parent>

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
        <version>${spring-cloud.version}</version>
        <type>pom</type><scope>import</scope>
      </dependency>
      <dependency>
        <groupId>com.alibaba.cloud</groupId>
        <artifactId>spring-cloud-alibaba-dependencies</artifactId>
        <version>${spring-cloud-alibaba.version}</version>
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
      <groupId>org.springframework.boot</groupId>
      <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
      <groupId>com.alibaba.cloud</groupId>
      <artifactId>spring-cloud-starter-alibaba-sentinel</artifactId>
    </dependency>
  </dependencies>
</project>
```

**Không ghim riêng** `com.alibaba.csp:sentinel-core` về một version cũ nếu đã import SCA BOM. Khi cần `sentinel-datasource-nacos`, dùng version phù hợp được BOM/compatibility xác nhận, không tự chọn thư viện khác major. Nếu xây Gateway/WebFlux, thay `spring-boot-starter-web` bằng WebFlux ở project riêng và dùng adapter phù hợp; không mix Servlet + Reactor gateway một cách ngẫu nhiên.

### 13.2. `application.yml` cơ bản

```yaml
server:
  port: 8081

spring:
  application:
    name: orders-sentinel-lab
  cloud:
    sentinel:
      enabled: true
      eager: true
      transport:
        dashboard: ${SENTINEL_DASHBOARD_ADDR:127.0.0.1:8080}
        port: 8719

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics
```

`dashboard` trong ví dụ chỉ là **địa chỉ lab placeholder**; trong ACK dùng service DNS và network policy đúng. Port `8719` là **Sentinel client command/transport port**, không phải API business port; bảo vệ khỏi Internet. Bật `eager` để khởi tạo sớm trong bài lab; nếu app không connect Dashboard thì engine local vẫn có thể hoạt động với rules đã load. Đừng kết luận `Dashboard offline` nghĩa là Sentinel **không enforce**.

### 13.3. Tạo resource và gọi đúng qua proxy

Spring Cloud Alibaba starter có thể tích hợp Servlet routes, `@SentinelResource` và framework clients, nhưng **resource name không nhất thiết giống tên controller endpoint**. Ví dụ:

```text
HTTP adapter resource: GET:/v1/inventory/A100 or normalized route
Business resource:     inventoryQuery
Feign resource:        inventory-client:getAvailability
```

Nếu cả ba cùng instrument, một HTTP request có thể bị nhiều rules bảo vệ (không phải ba bản sao traffic). Cần đặt rule đúng tên và quan sát `Resources` trong Dashboard sau khi đã có traffic. Nếu muốn tránh cardinality explosion, cấu hình URL normalization/cleaner để động `/v1/orders/{id}` không tạo hàng nghìn resource names.

## 14. Mẫu `@SentinelResource`, `blockHandler` và `fallback` an toàn

### 14.1. Ba kết quả khác nhau

- **Business success:** Inventory thực sự trả về số lượng còn lại.
- **Blocked by Sentinel:** `FlowException` hoặc `DegradeException`; nếu không thực hiện downstream, trả mã `RATE_LIMITED`/ `CIRCUIT_OPEN` để caller biết **chưa có kết quả tồn kho xác thực**.
- **Unexpected service exception:** timeout/network/database lỗi mà method đã chạy; `fallback` có thể trả `DEPENDENCY_FAILED`, nhưng **không** tự giả định còn hàng.

Ví dụ dưới đây trình bày **các lớp liên quan**, phải có implementation `InventoryClient` và error mapping thực khi tích hợp. Sử dụng Java 17+/Spring Boot 3.x.

```java
import com.alibaba.csp.sentinel.annotation.SentinelResource;
import com.alibaba.csp.sentinel.slots.block.BlockException;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeException;
import org.springframework.stereotype.Service;

public record StockResult(
        String sku,
        Integer availableQuantity, // null = unknown, NOT zero
        String status,
        boolean stale) {
    public static StockResult unavailable(String sku, String reason) {
        return new StockResult(sku, null, reason, false);
    }
}

@Service
public class InventoryQueryService {
    private final InventoryClient client;

    public InventoryQueryService(InventoryClient client) {
        this.client = client;
    }

    @SentinelResource(
        value = "inventoryQuery",
        blockHandler = "whenBlocked",
        fallback = "whenDependencyFails",
        exceptionsToIgnore = {UnknownSkuException.class}
    )
    public StockResult findStock(String sku) {
        int quantity = client.readAvailable(sku); // trusted client; timeout configured
        return new StockResult(sku, quantity, "OK", false);
    }

    // Same method args + final BlockException; same return type.
    public StockResult whenBlocked(String sku, BlockException ex) {
        String status = (ex instanceof DegradeException)
                ? "CIRCUIT_OPEN" : "RATE_LIMITED";
        return StockResult.unavailable(sku, status);
    }

    // Same args + optional Throwable; same return type.
    public StockResult whenDependencyFails(String sku, Throwable ex) {
        // Log sanitized correlationId/error type, not raw PII.
        return StockResult.unavailable(sku, "DEPENDENCY_FAILED");
    }
}
```

**Lưu ý:** Trong Java, mỗi `public` top-level type thường phải ở file riêng; code block ghép các class nhằm dễ học, hãy tách thành `StockResult.java`, `InventoryQueryService.java`, `InventoryClient.java`, `UnknownSkuException.java` trong project lab. `InventoryClient` và `UnknownSkuException` **chưa được cài đặt trong snippet**, vì thế không tuyên bố đoạn ghép này compile độc lập.

### 14.2. Map sang HTTP status đúng nghĩa

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/inventory")
public class InventoryController {
    private final InventoryQueryService service;

    public InventoryController(InventoryQueryService service) {
        this.service = service;
    }

    @GetMapping("/{sku}")
    public ResponseEntity<StockResult> getStock(@PathVariable String sku) {
        StockResult result = service.findStock(sku); // crosses Spring proxy
        return switch (result.status()) {
            case "OK" -> ResponseEntity.ok(result);
            case "RATE_LIMITED" ->
                ResponseEntity.status(429)
                    .header("Retry-After", "1")
                    .body(result);
            default -> ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE).body(result);
        };
    }
}
```

`429` phản ánh quota/flow limit, `503` thường hợp lý khi circuit mở hoặc upstream không sẵn sàng. Với internal synchronous microservices có thể chọn gRPC status tương đương. **Không trả `HTTP 200 availableQuantity=0` khi không kết nối được Inventory**, vì số 0 là kết quả nghiệp vụ xác thực còn `null`/UNKNOWN là trạng thái không biết.

### 14.3. Chữ ký handler đúng và precedence

`blockHandler` phải có cùng tham số đầu vào với method gốc và thêm **`BlockException` ở cuối**, trả cùng kiểu. `fallback` có cùng tham số và có thể thêm **`Throwable`**. Nếu handler đặt ở class khác thì phải `static` với `blockHandlerClass/fallbackClass` theo cơ chế annotation. Nếu có cả `blockHandler` và `fallback`, khi bị Sentinel block, **blockHandler có ưu tiên**. `exceptionsToIgnore` dùng cho business errors không nên trigger fallback/breaker theo ngữ nghĩa đã xác định.

### 14.4. AOP self-invocation và exception filtering

Gọi `this.findStock(sku)` từ method cùng object thường **không qua Spring AOP proxy**. Controller ở ví dụ gọi bean `InventoryQueryService` từ bean khác, giúp proxy intercept. Nếu dùng `@Transactional` + `@SentinelResource` trên cùng method, kiểm tra thứ tự advice và boundary thực, đặc biệt khi exception bị fallback thành `StockResult` bình thường: một transaction có thể không rollback nếu lỗi đã bị nuốt trước transaction interceptor.

**Không bật fallback chung bắt mọi `Throwable` để biến lỗi lập trình/vi phạm business invariant thành success**. Dùng exception hierarchy rõ, log sanitized errors và test rollback behavior.

## 15. Programmatic entry và rule manager: học Core trước khi nối Dashboard

### 15.1. Tạo `FlowRule` và `DegradeRule` qua API

```java
import com.alibaba.csp.sentinel.slots.block.RuleConstant;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRule;
import com.alibaba.csp.sentinel.slots.block.flow.FlowRuleManager;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRule;
import com.alibaba.csp.sentinel.slots.block.degrade.DegradeRuleManager;
import java.util.List;

public final class LabSentinelRules {
    private LabSentinelRules() {}

    public static void init() {
        FlowRule flow = new FlowRule();
        flow.setResource("inventoryQuery");
        flow.setGrade(RuleConstant.FLOW_GRADE_QPS);
        flow.setCount(60);
        flow.setLimitApp("default");
        FlowRuleManager.loadRules(List.of(flow));

        DegradeRule breaker = new DegradeRule();
        breaker.setResource("inventoryQuery");
        breaker.setGrade(RuleConstant.DEGRADE_GRADE_EXCEPTION_RATIO);
        breaker.setCount(0.5);        // Error ratio 50%
        breaker.setMinRequestAmount(20);
        breaker.setStatIntervalMs(10000); // 10 seconds, stats
        breaker.setTimeWindow(15);        // 15 seconds, OPEN
        DegradeRuleManager.loadRules(List.of(breaker));
    }
}
```

Trong lab, có thể gọi `LabSentinelRules.init()` một lần sau khi Spring context khởi tạo để thấy tác dụng; **không áp cách này song song với dynamic Nacos datasource cho cùng resource/type trong Production** vì `loadRules` có thể ghi đè tập rules đến từ nguồn khác. `FlowRuleManager.loadRules` cập nhật **in-memory rule list**, không phải ghi vào Nacos hoặc bền qua restart.

### 15.2. Khi không dùng annotation, tự tạo entry

```java
import com.alibaba.csp.sentinel.Entry;
import com.alibaba.csp.sentinel.SphU;
import com.alibaba.csp.sentinel.Tracer;
import com.alibaba.csp.sentinel.slots.block.BlockException;

public PaymentStatus authorizePayment(String orderId, String stableKey) {
    Entry entry = null;
    try {
        entry = SphU.entry("paymentAuthorization");
        return paymentProvider.authorize(orderId, stableKey);
    } catch (BlockException blocked) {
        throw new DependencyUnavailableException("Payment guarded by Sentinel");
    } catch (PaymentDeclinedException businessRejection) {
        // Legitimate business outcome; do not count as dependency outage.
        throw businessRejection;
    } catch (RuntimeException infrastructureError) {
        Tracer.trace(infrastructureError); // recorded in current Sentinel context
        throw infrastructureError;
    } finally {
        if (entry != null) {
            entry.exit();
        }
    }
}
```

Đây là **method minh họa**, các classes `PaymentStatus`, `paymentProvider`, `DependencyUnavailableException` là các thành phần domain cần cài đặt; **không compile độc lập**. `Tracer.trace` phải nằm trong phạm vi entry còn active. Không gọi `entry.exit()` hai lần, không làm `return success` trong catch `BlockException`. Với async/Reactive execution, context propagation và exit cần adapter phù hợp, không dùng synchronous try/finally nếu entry kết thúc trước khi publisher thực sự xử lý.

### 15.3. Khi nào dùng annotation và khi nào programmatic?

| Cách | Ưu điểm | Cần lưu ý |
| --- | --- | --- |
| Servlet filter/framework auto instrumentation | Bảo vệ URLs mà không sửa nhiều code | Resource names/URL cardinality, HTTP response mapping |
| `@SentinelResource` | Tên resource logic gắn business boundary, dễ maintain | Spring proxy, handler signatures, self-invocation |
| `SphU.entry` | Kiểm soát chính xác boundary, parameter args và error tracing | Phải exit đúng, tránh leak context |
| Feign/RestTemplate/Gateway adapter | Bảo vệ RPC/gateway routes có sẵn | SDK/Boot compatibility, double instrumentation, fallback semantics |

## 16. Cấu hình rules động và lưu bền trên Nacos

Trong môi trường ACK/ECS, Pod có thể bị recreate, rolling deploy hoặc autoscale. Nếu rules chỉ tồn tại trong bộ nhớ của từng process, chúng có thể mất hoặc không đồng nhất. Sentinel hỗ trợ **ReadableDataSource** lấy rules từ **Nacos** và theo dõi thay đổi theo cấu hình thích hợp. SCA Sentinel starter có thể tự cấu hình datasource dựa trên `spring.cloud.sentinel.datasource`.

### 16.1. Nacos làm source of truth cho rule sets

```mermaid
flowchart LR
    OPS["SRE / approved config change"] --> NACOS["Nacos namespace/group/dataId"]
    NACOS --> WATCH1["Orders Pod A: Sentinel datasource"]
    NACOS --> WATCH2["Orders Pod B: Sentinel datasource"]
    NACOS --> WATCH3["Orders Pod C: Sentinel datasource"]
    WATCH1 --> R1["Local rules in-memory"]
    WATCH2 --> R2["Local rules in-memory"]
    WATCH3 --> R3["Local rules in-memory"]
    DASH["Sentinel Dashboard"] -.-> WATCH1
    DASH -.-> WATCH2
    DASH -.-> WATCH3
```

**Nacos không trực tiếp kiểm tra QPS của mỗi request.** Các Pods theo dõi config và local Sentinel engine thực thi rules. Phân tán cấu hình có độ trễ và có thể lỗi kết nối; không khẳng định mọi Pod áp rule mới cùng một nanosecond. Cần quan sát **effective rules per instance** và khả năng rollback.

### 16.2. Spring Boot `application.yml` có hai datasource

```yaml
spring:
  application:
    name: orders-sentinel-lab
  cloud:
    sentinel:
      enabled: true
      datasource:
        orders-flow:
          nacos:
            server-addr: ${NACOS_SERVER_ADDR:127.0.0.1:8848}
            namespace: ${NACOS_NAMESPACE:}
            group-id: SENTINEL_RULES
            data-id: orders-flow.json
            data-type: json
            rule-type: flow
        orders-degrade:
          nacos:
            server-addr: ${NACOS_SERVER_ADDR:127.0.0.1:8848}
            namespace: ${NACOS_NAMESPACE:}
            group-id: SENTINEL_RULES
            data-id: orders-degrade.json
            data-type: json
            rule-type: degrade
```

Đây là ví dụ với property style của **Spring Cloud Alibaba 2025.x**. Nếu sử dụng MSE Nacos managed có authentication/RAM integration, client credentials và private endpoint phải theo deployment policy; **không hardcode username/password**. Tên `orders-flow`/`orders-degrade` là định danh datasource tự chọn, `data-id` là Nacos configuration key; `rule-type=flow/degrade` quyết định parser rule class.

### 16.3. Nacos `orders-flow.json`

```json
[
  {
    "resource": "inventoryQuery",
    "limitApp": "default",
    "grade": 1,
    "count": 60,
    "strategy": 0,
    "controlBehavior": 0
  },
  {
    "resource": "orderReportExport",
    "limitApp": "default",
    "grade": 0,
    "count": 4,
    "strategy": 0,
    "controlBehavior": 0
  }
]
```

Với **Sentinel Java 1.8.x**: `FlowRule.grade=1` tương ứng QPS, `grade=0` tương ứng thread count; `strategy=0` là direct và `controlBehavior=0` fast reject trong cấu hình minh họa. **Dùng hằng trong Java** để tránh magic numbers, và chỉ dùng JSON numbers sau khi kiểm `FlowRule` serialization/SDK versions thật. `count=4` của `orderReportExport` là **4 concurrent entries mỗi Pod**, không phải 4 exports toàn cluster.

### 16.4. Nacos `orders-degrade.json`

```json
[
  {
    "resource": "inventoryQuery",
    "grade": 1,
    "count": 0.5,
    "timeWindow": 15,
    "minRequestAmount": 20,
    "statIntervalMs": 10000
  }
]
```

Trong Sentinel 1.8.x, `grade=1` trong **DegradeRule** là **exception ratio**, khác với `grade=1` của FlowRule (QPS). Đừng copy numeric grade mà không xét loại rule. `count=0.5` là tỷ lệ exception trên interval, `timeWindow=15` giữ OPEN khoảng 15 giây. Nếu môi trường dùng một SDK/adapter khác, kiểm tra JSON binding và enum constants trước khi publish config.

### 16.5. Rule source management

- **Một rule type, một nguồn chính thức** cho mỗi service/environment. Đừng để Dashboard memory override Nacos nhưng không được persist, gây chênh lệch khi Pod restart.
- Config Nacos nên có **namespace theo environment**, group/DataId theo service và rule type, phân quyền edit/approve rõ.
- Áp dụng canary: thay bản rule của staging trước, sau đó cho một nhóm Pods/prod config theo policy; kiểm tra metrics, rồi mở rộng.
- Nếu Nacos datasource **load thất bại**, tài liệu SCA nêu app có thể vẫn **startup bình thường và log lỗi**; phải có monitor phát hiện rule missing. Đừng biến “pod ready” thành bằng chứng rule đã load.
- Lập **last-known-good** rule policy/failsafe cho dependency critical; nếu config unavailable từ startup, cần quyết định fail-safe/fail-open phù hợp nghiệp vụ và khả năng phục hồi.
- Thay đổi ở Nacos phải có review, rollback version/history, audit operator và liên kết change ticket.

### 16.6. Cẩn thận với stale rule trong cluster

Khi Nacos mạng chập chờn, Pods mới có thể nhận rule khác Pods cũ. Cần metrics `config_last_success_timestamp`, hash/version rule set và alert drift (nếu chưa có sẵn phải tự instrument). Với quota mang tính pháp lý/financial/global, không đặt trách nhiệm chỉ vào eventual Nacos config + local counters; sử dụng **centralized enforcement** ở boundary thích hợp.

## 17. Sentinel Dashboard: quan sát và chỉnh rules nhưng không tự là cấu hình bền

Sentinel Dashboard cung cấp **machine discovery, resources/metrics, rule management và cluster token server/client view** (tùy version). Theo tài liệu OSS Dashboard, rules được push từ Dashboard tới client và **mặc định lưu in memory**, nên có thể mất sau restart.

### 17.1. Luồng kết nối

```text
Orders Pod (Sentinel client)
  -> gửi heartbeat tới Dashboard:8080
  <- Dashboard gọi HTTP command port 8719 trên Pod
  -> client apply rules in-memory

External Nacos config:
  -> client datasource subscribe changes
  -> update local rules
```

Nếu Dashboard không tìm thấy app, kiểm `spring.application.name`, `spring.cloud.sentinel.transport.dashboard`, client IP, port 8719, ACK Service/Pod reachability, network policy và việc **app đã thực sự nhận traffic**. Không dùng `localhost:8080` trong nhiều Pods để trỏ tới Dashboard ngoài Pod; `localhost` là chính container.

### 17.2. Các bước lab trên Dashboard

1. Khởi chạy Dashboard **trong private lab** với credentials phù hợp; không public Internet không kiểm soát.
2. Khởi chạy Orders app, gửi traffic vào resource `inventoryQuery`.
3. Quan sát Machines/Resources, QPS, blocked requests, RT và exception count.
4. Tạo `FlowRule` `inventoryQuery` với ngưỡng thấp trên môi trường lab; gửi traffic > QPS để thấy `FlowException`.
5. Tạo breaker rule và lỗi downstream kiểm soát để thấy `OPEN`, rồi `HALF_OPEN`, `CLOSED`.
6. Restart Pod nếu dùng **chỉ memory rule**; quan sát rule có thể mất, giải thích vì sao Production cần datasource Nacos.
7. Publish rule Nacos (cùng resource) qua đường được duyệt và xác nhận Pods load đồng nhất; không chạy cả hai nguồn rule conflict cùng lúc.

### 17.3. Dashboard không phải đủ monitoring lịch sử

Tài liệu Sentinel Dashboard nói có dữ liệu **real-time ngắn hạn**, mặc định nhiều metrics không lưu bền để phân tích các tuần. Với Production, dùng SLS/ARMS/Prometheus/CloudMonitor theo khả năng tích hợp, ghi business events và alert. Nếu SRE chỉ nhìn Dashboard 5 phút sau incident, có thể mất bối cảnh trước khi breaker mở.

### 17.4. An toàn khi quản trị

Sentinel command port cho phép đọc/thay rules, là bề mặt quản trị quan trọng. Chặn public access, chỉ cho Dashboard/monitoring theo VPC/NetworkPolicy; bật audit/VPN/bastion nếu operator cần truy cập. Không cấp quyền Nacos edit cho public workload hoặc runtime Pods không cần sửa rules.

## 18. OpenFeign, RestTemplate và Spring Cloud Gateway

### 18.1. OpenFeign + Sentinel

Spring Cloud Alibaba Sentinel tích hợp **Spring Cloud OpenFeign** khi bật:

```yaml
feign:
  sentinel:
    enabled: true
```

Thêm dependencies Feign theo **SCA/Spring Cloud BOM tương thích**; ví dụ interface:

```java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@FeignClient(name = "inventory-service", fallbackFactory = InventoryFallbackFactory.class)
public interface InventoryFeignClient {
    @GetMapping("/internal/inventory/{sku}")
    StockResult getAvailability(@PathVariable("sku") String sku);
}
```

`InventoryFallbackFactory` là bean cần viết riêng, có thể nhận cause và trả `StockResult(status="DEPENDENCY_UNAVAILABLE",quantity=null)`; **không trả stock 1** để “cho checkout chạy tiếp”. Với nhánh Spring Cloud/Feign mới, thuộc tính/config callback có thể khác theo phiên bản, nên tham khảo documentation cho exact starter/Boot branch. Đặc biệt nếu bật cả Feign Sentinel và `@SentinelResource`, có thể có **hai resource scopes**; chọn một boundary rõ cho thống kê breaker.

### 18.2. RestTemplate integration

SCA cung cấp `@SentinelRestTemplate` cho `RestTemplate` calls trong những branches được hỗ trợ, với `blockHandler`/ `fallback` có chữ ký interceptor-specific; **không copy handler signature của `@SentinelResource` sang RestTemplate**. Khi dùng WebClient/reactive HTTP, cần Reactor-compatible integration hoặc một explicit reactive guard phù hợp; không tự đặt Servlet filter và tin nó bảo vệ mọi reactive chain.

### 18.3. Spring Cloud Gateway adapter

Sentinel có adapter cho **Spring Cloud Gateway** với:

- `GatewayFlowRule` theo **route ID** hoặc `ApiDefinition` (nhóm URL patterns).
- Có thể phân luồng theo request header, URL param, client IP khi cấu hình adapter phù hợp.
- `SentinelGatewayFilter` và `SentinelGatewayBlockExceptionHandler` xử lý block tại gateway.
- `GatewayCallbackManager` custom block handler có thể tạo JSON 429 phù hợp API contract.

Gateway adapter version phải khớp Spring Cloud Gateway/Reactive stack; trong SCA 2025.x có những cải tiến adapter theo Spring Cloud version. **Không sao chép ví dụ Zuul cũ** vào Gateway WebFlux Boot 4 rồi kỳ vọng classes còn tương thích.

### 18.4. API Gateway cloud và Spring Cloud Gateway không trùng quyền hạn

**Alibaba Cloud APIG/ALB** là dịch vụ hạ tầng được quản lý; **Spring Cloud Gateway** là ứng dụng Java có thể deploy trên ACK/ECS. Sentinel Gateway adapter cài **trong Spring Cloud Gateway Java app**, không tự chỉnh APIG rate limit của cloud. Có thể phối hợp:

```text
Internet
  -> APIG: per-client auth/rate-limit/IP/WAF
  -> Spring Cloud Gateway (nếu kiến trúc có)
  -> Orders: per-business-resource Sentinel FlowRule
  -> Inventory: receiver local flow and breaker/dependency timeouts
```

Tránh duplicate retries/limits có quy tắc khác nhau khiến clients nhận 429/503 bất nhất. Xác định rõ **lớp nào là quota chung**, lớp nào là downstream health guard, tài liệu hóa status/headers và kiểm soát chi phí egress.

## 19. Cluster flow control: vì sao local 100 QPS không phải global 100 QPS

### 19.1. Giới hạn theo Pod

Một Orders Deployment có 10 Pods, mỗi Pod `FlowRule count=100 QPS`, cho tổng tiềm năng khoảng **1.000 QPS** (phân phối đều). Nếu business cần **tối đa 100 QPS toàn hệ** tới một vendor API, local rule này **không đáp ứng**. Hạ local mỗi Pod xuống 10 QPS khi scale=10 chỉ là xấp xỉ và vỡ khi HPA thay số Pod hoặc traffic skew.

### 19.2. Sentinel cluster token server

Sentinel có **cluster flow control**: **token clients** trong các ứng dụng xin token từ **token server**, áp **global/average threshold** theo rule. `ClusterFlowConfig` có các tham số như `flowId`, `thresholdType`, `fallbackToLocalWhenFail`. Đây là cơ chế khác **Nacos rule distribution**, vì Nacos chỉ cập nhật config chứ không cộng request counts từ tất cả Pods.

```mermaid
flowchart LR
    P1["Orders Pod A"] --> TC1["Token client A"]
    P2["Orders Pod B"] --> TC2["Token client B"]
    P3["Orders Pod C"] --> TC3["Token client C"]
    TC1 --> TS["Sentinel token server / cluster quota"]
    TC2 --> TS
    TC3 --> TS
    TS --> LIMIT["Global budget e.g. 120 QPS"]
```

### 19.3. Token server cũng có lỗi riêng

Khi token server unreachable, config `fallbackToLocalWhenFail` quyết định có chuyển về local enforcement hay không. **Nếu fallback local rule quá rộng**, outage của token server có thể làm global cap bị vượt; nếu fail-closed quá cứng, tạo availability incident. Tùy nghiệp vụ (vendor contractual quota/payment safety vs best-effort catalog) cần thiết kế failover, token server HA/latency và alert. Cluster flow control thêm một dependency mạng mỗi quyết định theo mode; không mặc định nó rẻ/đơn giản hơn quota ở APIG.

### 19.4. APIG rate limit hay Sentinel cluster token?

| Mục tiêu | Cách phù hợp hơn |
| --- | --- |
| Chặn public caller/tenant ở Internet edge | APIG rate limiting dựa trên identity/auth, WAF |
| Bảo vệ mỗi service process khỏi overload | Sentinel local QPS/thread |
| Shared quota toàn Orders Pods tới API đối tác | Sentinel cluster token flow control hoặc distributed limiter |
| Giới hạn tổng writes RDS từ nhiều sản phẩm khác nhau | Gateway/central quota và DB-side safeguards, không chỉ Orders Sentinel |
| Chặn khi downstream chậm/lỗi nhiều | Sentinel `DegradeRule` ở đúng caller resource |

**Không nhầm local circuit breaker với cluster flow control**: circuit breaker dựa vào health results của resource, còn global token server chủ yếu kiểm soát **tổng tốc độ/capacity**.

## 20. Thiết kế theo nghiệp vụ: Inventory, Payments, Catalog và background workers

### 20.1. Inventory read: được phép dùng cached stale data?

**Bài toán:** Client mở product details, thấy `stockQuantity`; khi Inventory API quá tải, có thể dùng cache gần đây để người dùng vẫn duyệt danh mục.

**Thiết kế:** `FlowRule` cho read route, `DegradeRule` nếu Inventory chậm/lỗi; `fallback` trả object có `stale=true`, `checkedAt`, `source=CACHE`, TTL giới hạn nếu business owner phê duyệt. **Không** dùng cached inventory như nguồn xác thực khi **reserve stock hoặc checkout**.

```json
{
  "sku": "A100",
  "availableQuantity": 12,
  "stale": true,
  "checkedAt": "2026-11-29T02:00:00Z",
  "source": "CACHE",
  "warning": "INVENTORY_TEMPORARILY_DELAYED"
}
```

Đây là **JSON contract minh họa**; nếu dữ liệu cũ có thể khiến user hiểu nhầm là đang có hàng, cần UI ghi rõ “ước tính, sẽ xác nhận lúc đặt hàng” hoặc trả trạng thái UNKNOWN thay vì đưa con số.

### 20.2. ReserveStock: không trả success giả

**Bài toán:** Cần giữ 2 sản phẩm trong RDS khi payment chưa hoàn tất. Cả hai RDS transactions và inventory constraints phải bảo đảm không oversell.

- Dùng `FlowRule` concurrent count để không mở quá nhiều DB writes/locks.
- Nếu resource bị blocked, trả `503/429` hoặc `PENDING_RETRY` theo API contract; **không** tạo reservation ID giả.
- Caller dùng **idempotency key** `orderId + reservationVersion`, DB unique constraint/conditional update.
- Nếu lỗi sau DB commit nhưng response mất, caller query reservation state trước retry.
- Nếu timeout/circuit open và business yêu cầu xử lý về sau, có thể enqueue **command có durable acceptance** vào RocketMQ/SMQ và để workflow quản lý `PENDING`; không chuyển logic một cách âm thầm mà vẫn trả `RESERVED`.

### 20.3. Payment authorization: breaker để fail-fast, không thay reconciliation

**Bài toán:** Payment partner p99 tăng từ 300 ms lên 5 giây và 65% HTTP responses là 5xx.

**Thiết kế:** HTTP client timeout/deadline hợp lý, `DegradeRule` error ratio/slow ratio trên resource `paymentAuthorization`, block response `DEPENDENCY_UNAVAILABLE`, circuit half-open probe. Khi request timeout, **outcome mơ hồ**: query provider bằng stable idempotency key rồi mới quyết định retry/compensate. Không gọi fallback `approved=true` hoặc tái khởi tạo charge khi provider có thể đã commit.

### 20.4. Catalog price/search: degrade hợp lệ có điều kiện

Catalog search nhiều khả năng chịu eventual consistency. Khi search backend chậm, `fallback` có thể trả danh sách đề xuất cache, chỉ rõ `partial=true` hoặc `source=CACHE`; user vẫn duyệt được. Tuy nhiên **giá checkout cuối cùng** phải kiểm lại authoritative pricing/tax rule, tránh giá stale bị dùng cho payment.

### 20.5. Background exporter: queue hiệu quả hơn giữ HTTP requests

Hệ thống báo cáo muốn export một triệu rows RDS ra OSS. Dù `FlowRule threadCount=2` giúp không chạy quá hai export cùng lúc trên mỗi Pod, một HTTP request có thể mất hàng phút và gateway timeout. Giải pháp tốt hơn: `POST /exports` trả `202` sau khi ghi job+outbox, enqueue command vào SMQ/RocketMQ, worker xử lý với rate limit, ghi OSS và cập nhật trạng thái. Sentinel vẫn có thể bảo vệ **từng bước worker** khỏi overload, nhưng **durable queue + job ledger** là boundary chờ dài.

### 20.6. Khi mọi request thất bại, circuit breaker có thể không đo đúng

Nếu adapter chỉ đo RT của HTTP request thành công và không trace exception của response `HTTP 500`, error-ratio breaker có thể không OPEN dù downstream thật sự lỗi. Review Feign `ErrorDecoder`, HTTP client exceptions và cách adapter đánh dấu failures, đồng thời không coi business `404 sku not found` là outage. **Test theo SDK thật**, không dựa vào dashboard label duy nhất.

## 21. Mã HTTP, fallback contract và tương tác với retry của client

### 21.1. Bảng mapping nhất quán

| Loại kết quả | HTTP code thường phù hợp | Body và hành vi |
| --- | --- | --- |
| Business read thành công | 200 | Kết quả authoritative, status rõ |
| Cached read theo policy | 200 kèm `stale=true` hoặc HTTP cache semantics thích hợp | Timestamp, source, TTL/notice |
| Per-caller/API quota bị giới hạn | 429 | `RATE_LIMITED`, `Retry-After` nếu có thể |
| Downstream unavailable/circuit OPEN | 503 | `DEPENDENCY_UNAVAILABLE`, không giả business success |
| Caller deadline exceeded | 504 nếu gateway quyết định; hoặc timeout-specific status theo layer | Không khẳng định downstream chưa commit |
| Invalid user request | 400/422 | Business validation error, không retry như infrastructure |
| Business conflict/out of stock | 409/422 theo contract | Không coi là lỗi service để mở circuit |
| Async request đã lưu bền | 202 | Operation/status URL, chưa xong business work |

**Mã 429/503 chỉ là gợi ý thiết kế API**, không phải `@SentinelResource` tự động map chuẩn; blockHandler hoặc web filter/gateway handler phải triển khai phù hợp. Với **service-to-service** nên trả error code machine-readable và propagating traceId.

### 21.2. Retry-After và jitter

Nếu client nhận 429, không để hàng trăm nghìn users retry ngay ở giây tiếp theo. Dùng exponential backoff, jitter và max attempts. Nếu `Retry-After: 1`, client vẫn cần overall request deadline và idempotency; với payment/stock mutation, retry chỉ được phép khi business operation có key bảo vệ.

### 21.3. Có nên fallback sang một dịch vụ dự phòng?

Chuyển sang **read replica/cache** chỉ an toàn nếu read model tương thích và đáp ứng data freshness. Chuyển sang **payment provider B** khi provider A timeout có nguy cơ **double-charge** nếu A đã commit. Mọi alternate path với side effects phải có **idempotency across providers, reconciliation và manual review**; tránh fallback tự gọi một service khác rồi ẩn mất lỗi gốc.

### 21.4. Sentinel FlowException không phải cảnh báo WAF

WAF/APIG có thể block do bot/security policy, Sentinel FlowRule block vì capacity/resource throughput. Cả hai có thể xuất hiện 429/403 tùy policy nhưng **owners khác nhau**: security team xử lý abuse, SRE xử lý resource load, product team điều chỉnh business SLO. Traces cần gắn layer `blockSource=APIG/SENTINEL/BUSINESS`.

## 22. Metrics, tracing và cảnh báo: phải tách block, downstream errors và business errors

### 22.1. Metrics tối thiểu theo resource/instance

| Metric/nhóm | Ý nghĩa | Khi bất thường |
| --- | --- | --- |
| `passQps` / pass count | Requests được Sentinel cho qua | So traffic baseline và downstream capacity |
| `blockQps` / block count | Requests bị rule chặn | Rule quá chặt hoặc burst vượt capacity |
| `rt` p50/p95/p99 | Latency của resource được instrument | Downstream slow / pool queueing |
| `successQps`, `exceptionQps` | Calls thành công/lỗi theo Sentinel stats | Breaker error classification |
| Circuit state changes | CLOSED/OPEN/HALF_OPEN transitions | Churn gây hồi phục chậm, false opens |
| `activeThread` / concurrent entries | Calls đang chạy | Resource isolation threshold |
| Dashboard rule version/hash | Rule effective trên từng Pod | Config drift/Nacos failure |
| HTTP 429/503/504 | Client-visible effects | SLO và retry behavior |
| RDS CPU/IO/locks/connections | Downstream health | Load shedding có thực sự cứu DB? |
| Feign/HTTP client timeout | Outbound dependency health | Timeout budget và breaker hiệu quả |
| HPA replicas/Pod restart/OOM | Capacity dynamics | Rules per instance có đổi khi scale? |
| Business orders/accepted/declined | Business conversion và correctness | Overblocking làm mất doanh thu/hỏng nghiệp vụ |

**Ghi chú tên:** Một số metrics trên là **khái niệm**, không nhất thiết có nguyên label Prometheus đó trong mọi plugin. Dùng tên thực từ Sentinel logs, ARMS/OpenTelemetry/CloudMonitor exporter và thống nhất mapping. `blockQps` cao không luôn là lỗi; trong flash sale, block có thể là kết quả bảo vệ mong muốn nhưng cần kiểm tác động business.

### 22.2. Circuit state observer

Sentinel có API đăng ký **state change observer** để log `CLOSED→OPEN→HALF_OPEN`:

```java
import com.alibaba.csp.sentinel.slots.block.degrade.circuitbreaker.EventObserverRegistry;

EventObserverRegistry.getInstance().addStateChangeObserver(
    "auditCircuit",
    (previous, current, rule, snapshot) -> {
        // Use structured logging and metrics in production.
        System.out.printf("resource=%s %s -> %s metric=%.3f%n",
            rule.getResource(), previous, current, snapshot);
    }
);
```

Đoạn code là **snippet đăng ký tại app startup**, không standalone Java class. Interface/argument types cần kiểm chính xác theo Sentinel 1.8.9; không đưa exception stack trace/secret/PII vào mỗi state change. Gắn service/instance/namespace/resource và `ruleVersion` để phân tích vì sao mở.

### 22.3. SLO mẫu và alert

| Điều kiện (minh họa) | Đánh giá | Hành động |
| --- | --- | --- |
| API checkout p99 > 800 ms trong 5 phút | SLO nguy cơ | Kiểm downstream RT, threads và circuit |
| `inventoryQuery` block rate > 10% trong 3 phút | Capacity hoặc rule quá chặt | Đo per-Pod QPS, HPA, DB health, thay rule có approval |
| Circuit OPEN > 3 lần/5 phút | Dependency flapping hoặc cấu hình quá nhạy | Điều tra error classification/min requests/window |
| Payment failures > 1% | Business-critical alert | Provider reconciliation, không fallback approved |
| Nacos rule datasource không load sau startup | Protection thiếu | Chặn rollout/có fallback last-known-good |
| Dashboard port 8719 exposed public | Security incident | Thu hồi public access/rotate auth và audit |
| Source RDS CPU > 90%, locks tăng | Downstream saturation | Bảo vệ concurrency/DB queries |
| API 429 tăng khi HPA scale xuống | Local threshold/capacity thiếu | Xem lịch HPA/warm-up/readiness và retry policy |

Các ngưỡng **chỉ để học**. Cần hiệu chỉnh theo SLO, cost, traffic thật; nên kết hợp **burn-rate alert** hơn là thông báo mỗi lần một request bị block. Nếu một resource có 3 calls/phút, breaker error ratio có thể không đủ sample để quyết định; đừng đặt `minRequestAmount=100` rồi ngạc nhiên vì circuit không bao giờ mở.

### 22.4. Correlation và business traces

Một trace minh họa:

```json
{
  "timestamp": "2026-11-29T05:10:00Z",
  "service": "orders-service",
  "instance": "pod-orders-a",
  "resource": "paymentAuthorization",
  "traceId": "trace-lab-0001",
  "ruleType": "DEGRADE",
  "circuitState": "OPEN",
  "httpStatus": 503,
  "businessOutcome": "NOT_CONFIRMED",
  "ruleVersion": "sentinel-orders-v8"
}
```

Đây là **schema log ứng dụng tự định nghĩa**, không phải JSON format mặc định của Sentinel. Nếu resource đã bị chặn, `businessOutcome=NOT_CONFIRMED` an toàn hơn `PAYMENT_FAILED` vì **không** đồng nghĩa provider đã từ chối giao dịch. Không ghi customer email/token/payment details vào log.

## 23. Quy tắc triển khai an toàn và load/chaos testing

### 23.1. Từ Staging sang Production

1. Định danh các **critical resources** và dependency owners; lập sơ đồ call graph.
2. Kiểm tra SCA BOM/Sentinel version, các adapter Feign/Gateway và AOP instrumentation.
3. Chạy smoke test có traffic, xem resource names đúng trong Dashboard/traces.
4. Xác minh rule JSON Nacos được parser load, effective rule đúng trên **tất cả Pods**, không chỉ một instance.
5. Load test ramp-up để thấy điểm p99 gãy; chọn QPS/thread thresholds và slow/error strategy.
6. Fault injection vào Inventory mock/timeout để mở breaker; quan sát 429/503 và không có business success giả.
7. Chạy canary với một nhóm Pods/namespace hoặc version rule riêng, theo dõi fail-fast rate, RDS health, conversion.
8. Mở rộng rollout có **rollback plan** cho code và Nacos config; không thay rule + app + gateway limit cùng lúc nếu không cần.
9. Xác nhận CloudMonitor/SLS/ARMS alert, Nacos edit audit, dashboard port network policies và runbook.
10. Diễn tập Pod restart/HPA scale và Nacos outage để kiểm protection vẫn đúng.

### 23.2. Một kế hoạch fault injection có trách nhiệm

```text
Healthy baseline:
  Inventory response = 50ms, error ratio ~0
  Orders limit = 60 QPS per instance

Test A — high input:
  Send 120 QPS to one instance for 30s
  Expect FlowException/429 for excess (with variance)
  Assert Inventory/RDS latency stays within lab budget

Test B — slow dependency:
  Mock 80% inventory calls = 800ms (threshold 500ms)
  minRequestAmount=20, stats=10s
  Expect circuit OPEN, fast-fail, then HALF_OPEN probes after timeWindow

Test C — downstream 5xx:
  Mock 60% HTTP 5xx translated to exceptions
  Error ratio count=0.5, minRequests=20
  Expect OPEN after enough samples, no false stock available

Test D — recovery:
  Restore healthy 50ms responses
  Observe HALF_OPEN probe succeeds and CLOSED resumes
  Assert no retry storm and business ledger consistent
```

Các expected outcomes chỉ đúng khi code/adapter, request distribution, mock timings và clock thống kê phù hợp. Bài **không** yêu cầu gây lỗi cho production hoặc tấn công public services. Với K6/JMeter/wrk, chỉ load **lab private endpoint** theo quota đã duyệt; không tự load test dịch vụ của người khác.

### 23.3. Load test phải so sánh trước/sau

| Chỉ tiêu | Không có protection | Có protection | Kỳ vọng hợp lý |
| --- | --- | --- | --- |
| Allowed requests | Có thể overload backend | Giới hạn theo budget | Ít hơn nhưng ổn định hơn |
| HTTP p99 | Tăng đột biến khi saturation | Giữ ở vùng ổn định cho accepted | Cần xem cả blocked rate |
| RDS connections/locks | Có thể tăng kịch trần | Giảm do concurrency limit | Không xuống 0 vì background workloads |
| Dependency 5xx | Lan sang callers | Circuit fast-fail sau threshold | 503 tăng một phần có chủ đích |
| Business correctness | Có nguy cơ oversell/double retry | Không thay invariants, vẫn cần DB checks | Không tự động guaranteed |
| Recovery | Phụ thuộc manual restart | Probe half-open + metrics | Không đảm bảo tự sửa bug |

### 23.4. Không dùng benchmark sai đơn vị

`load generator RPS` khác `Sentinel resource QPS` nếu một HTTP request gọi cùng resource 2 lần; `per-instance QPS` khác `cluster sum QPS`; `Feign error count` khác `HTTP 5xx` nếu adapter không throw. Thu thập đủ các điểm đo và labels trước khi so.

## 24. Bảo mật: Nacos rules, Dashboard command port và API authentication

### 24.1. Các bề mặt quyền cần bảo vệ

| Tài nguyên | Quyền/chính sách | Lỗ hổng thường gặp |
| --- | --- | --- |
| **Sentinel Dashboard** | Chỉ private network/bastion, authn/authz phù hợp | Dashboard public cho mọi người chỉnh limit |
| **Sentinel command port (mặc định 8719)** | Chỉ Dashboard/authorized control plane truy cập | Port mở Internet → người lạ thay rules local |
| **Nacos namespace/group/dataId** | Config edit có role và audit; runtime read-only nếu khả thi | Runtime app/admin credentials lộ hoặc sửa rules không review |
| **ACK Pods/Services** | NetworkPolicy/SG cho intra-VPC; health/admin endpoints riêng | App debug port bị expose qua public ingress |
| **APIG/ALB/WAF** | TLS, JWT, client identity, rate limits | Tin `X-User-ID` client tự gắn |
| **RDS/PolarDB/Redis** | Database credentials, VPC/SG, per-service role | Chặn ở caller nhưng DB mở quyền root |
| **SLS/ARMS** | Masked logs, retention và least privilege | Traces ghi full payment/PII khi circuit OPEN |
| **Cloud resource APIs** | RAM policies và audit changes | Một service có quyền `AdministratorAccess` không cần thiết |

**Lưu ý:** Sentinel OSS Dashboard không phải một hệ thống phân quyền doanh nghiệp hoàn chỉnh như RAM. Khi cần multi-team quản trị rules, đặt một **approval/config pipeline** ghi versioned Nacos config qua tài khoản dịch vụ có quyền hẹp. RAM bảo vệ tài nguyên Alibaba Cloud; **Nacos auth** và network policies vẫn cần tách biệt theo deployment.

### 24.2. Không dùng `limitApp` hoặc `RequestOriginParser` thay JWT

Sentinel `limitApp` giúp phân biệt lưu lượng theo caller identity **đã được tin cậy**. Nếu origin lấy trực tiếp từ `X-Tenant-Id` do client gửi mà không xác thực, kẻ xấu có thể đổi header để né quota. Nên để API Gateway xác thực token, ghi một identity đã kiểm tra vào trusted channel/context, rồi áp rate limiting; resource protection trong service là tuyến phòng thủ thứ hai.

### 24.3. Kiểm soát người được giảm/tăng limit

Một thay đổi rule từ `count=60` thành `count=0` có thể **tắt đường gọi**; từ 60 lên 100.000 có thể **mở cửa cho overload**. Cả hai là thay đổi production mang rủi ro cao. Cần:

1. Change request có resource, current/new threshold, thời gian áp dụng và lý do.
2. Kiểm tra **impact đến RDS/payments/tenant fairness**, không chỉ traffic từ một Pod.
3. Canary, metrics và rollback.
4. Audit người thực hiện, config version/hash, promotion từ staging.
5. Phân quyền tách **viewer**, **editor** và **approver**, không đưa quyền sửa tất cả Nacos rules cho developer service account.

### 24.4. Nhất quán với dữ liệu nhạy cảm

Một log `CircuitOpen paymentAuthorization for customer 123` có thể đủ để debug, nhưng **không** ghi card PAN, credential, signed URLs, email raw hoặc user token. Nếu cần phân tích theo user/tenant, dùng hash/opaque identifier có policy và retention phù hợp. Hạn chế trace labels có cardinality lớn và PII.

## 25. FinOps: guardrails giúp giảm chi phí nhưng cũng có thể làm mất doanh thu

### 25.1. Những nguồn chi phí của một hệ microservices

| Nhóm phí | Có liên quan thế nào đến Sentinel? |
| --- | --- |
| ACK/ECS/ECI compute | Flow control có thể giảm CPU/threads khi burst; vẫn trả compute đã cấp |
| RDS/PolarDB compute/IO/storage | Giảm calls/locks vào DB quá tải có thể giảm IO spike và lỗi |
| APIG/ALB/WAF | Edge rate limiting có phí request/traffic theo edition; Sentinel local không thay mức bill edge |
| Nacos managed/MSE | Config center cluster, watch/availability và resource quota |
| SLS/ARMS/CloudMonitor | Ghi metrics/traces/error logs, storage/retention; tránh log mỗi blocked request với full stack |
| RocketMQ/SMQ | Async overflow design có broker storage, requests, retries và DLQ |
| Network/egress | Cross-Region/VPC/public endpoint, failed/retried calls có thể tăng truyền |
| Third-party payment/API | Quota/rate limiting ngăn vượt cam kết và retry charges |
| Operational cost | Incident, investigation và test/rollout complexity |

**Sentinel OSS không thu tiền trên mỗi `FlowRule`**, nhưng Pod CPU/memory, Dashboard/Nacos/service networking và việc triển khai vận hành có chi phí. Đừng chọn rule sao cho chỉ giảm chi phí hạ tầng mà chặn **giao dịch hợp lệ** và làm giảm tỷ lệ chuyển đổi.

### 25.2. Ví dụ lượng requests đã bảo vệ

```text
Flash sale load                        4,000 incoming requests/s
Gateway admits                        2,000 requests/s
Orders local Sentinel sum admits       800 requests/s
Inventory DB sustainable budget        650 queries/s

Nếu 1 admitted HTTP call ≈ 1 inventory query:
  800 > 650: Sentinel rules vẫn quá rộng.
Nếu 30% requests hit cache:
  800 × 70% ≈ 560 inventory queries/s
  có thể dưới budget, nếu cache hit ratio giữ được.
```

Đây là **số giả lập**. Không thiết kế threshold chỉ dựa vào cache hit ở lab khi production hot keys/TTL khác. Sử dụng measurements thật và giữ headroom. `blockCount` có thể là **một chỉ số bảo vệ thành công**, nhưng cần đặt cạnh orders lost, retry loops và refund incidents.

### 25.3. Scale-out vs nâng limit

Khi traffic tăng, có ít nhất ba phương án:

1. **Thêm Pods** nếu Orders CPU là bottleneck và downstream còn capacity, HPA/Cluster Autoscaler đủ nhanh.
2. **Tối ưu code/cache/DB** nếu mỗi request tạo 20 queries hoặc long transactions; nâng Sentinel limit chỉ làm DB bận hơn.
3. **Chuyển background work sang queue** nếu nghiệp vụ không cần kết quả đồng bộ, dùng `202`/operation status thay vì giữ threads.

So sánh theo **total cost per successful business operation**, p95/p99 và error budget, không chỉ cost per request. Một request bị block tại edge vẫn có chi phí client/network nhưng tránh expensive downstream work.

### 25.4. Rule changes cần đo doanh thu và tỷ lệ thành công

Nếu tăng QPS limit từ 100 lên 200 làm 5xx tăng từ 0.1% lên 8%, total success có thể giảm và chi phí retries tăng. Nếu giảm limit từ 100 về 10 làm p99 khỏe nhưng chặn 90% orders, cũng không đạt business goal. Tối ưu một **Pareto frontier** giữa availability, latency, user experience, overload risk và cost.

## 26. Troubleshooting: Sentinel không chặn, chặn sai hoặc circuit không mở

### 26.1. Cây chẩn đoán

```mermaid
flowchart TD
    S["Rule chưa cho kết quả mong muốn"] --> A{"Resource name hiện trong metrics?"}
    A -->|Không| RES["Check instrumentation, proxy, URL normalization, traffic"]
    A -->|Có| B{"Effective rule đã load vào Pod?"}
    B -->|Không| CFG["Check Nacos DataId/namespace/parse/auth/network"]
    B -->|Có| C{"Test thật vượt threshold?"}
    C -->|Không| RATE["Check per-Pod QPS, sample window, HPA/traffic split"]
    C -->|Có| D{"Flow hoặc Degrade?"}
    D -->|Flow| FLOW["QPS vs thread count, behavior, context/origin"]
    D -->|Degrade| DEG["error tracing, minRequestAmount, statIntervalMs, timeWindow"]
    FLOW --> E["Check handler HTTP status, blocked metrics"]
    DEG --> E
    E --> F["Canary fix, re-test and business reconciliation"]
```

### 26.2. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| `@SentinelResource` không có tác dụng | Gọi method bằng `this`, bean tự new, thiếu AOP integration | Gọi từ bean khác qua proxy, test explicit entry |
| Dashboard không thấy application | Không có traffic/heartbeat, sai Dashboard addr, Pod IP, port 8719 | Kiểm app logs, network, heartbeat, resource calls |
| Pod restart rồi mất limit | Dashboard rule chỉ in-memory | Nacos datasource hoặc last-known-good config |
| Nacos rule không load nhưng Pod Ready | DataId/group/namespace sai, JSON parse/auth error | Check datasource logs/effective rules, alert startup drift |
| Limit 60 QPS nhưng cluster nhận 300 | Rule local, có 5 Pods | Tính per-instance vs global, APIG/cluster tokens |
| Limit 60 QPS mà một Pod chỉ nhận 20 | Gateway/HPA load distribution, traffic không tới resource | Inspect instance QPS/route chain |
| `FlowException` tăng khi dependency khỏe | QPS cap quá chặt, warm-up/rate limiter | Load test threshold, adjust với approval |
| `DegradeRule` không mở khi HTTP 500 | ErrorDecoder không ném exception / Tracer không ghi | Đo exception stats, sửa instrumentation |
| Circuit không mở khi chỉ có 3 requests | `minRequestAmount=20`, window quá ngắn | Tăng test volume, không giảm min blindly |
| Circuit mở liên tục vì `400` | Business validation bị tính thành infra error | Exclude/handle business exceptions correctly |
| Circuit OPEN rồi không thấy hồi phục | Probe failed, downstream vẫn chậm, timeout mismatch | Check half-open probes + dependent service health |
| `Fallback` bị gọi thay blockHandler | Handler signature sai, rule không thuộc resource đó | Kiểm `blockHandler` params/return và annotation |
| Client nhận HTTP 200 dù DB lỗi | Fallback fabricate business data | Trả UNKNOWN/503, audit affected orders |
| Feign không được bảo vệ | `feign.sentinel.enabled` chưa bật, BOM mismatch | Verify adapter, resource names, client call |
| Gateway không có route limit | Sai routeId/adapter/WebFlux version | GatewayFlowRule và GatewayFilter wiring |
| Hot SKU vẫn làm nghẽn DB | Chỉ limit toàn route, không param-flow | ParamFlowRule/DB lock/cache, bảo vệ write path |
| HPA scale lên nhưng DB bị quá tải | Local limits nhân số replicas | Global quota/gateway/backpressure/downstream admission |
| Chaos test khiến nhiều 429/503 hơn nhưng p99 giảm | Load shedding đang có hiệu quả | So accepted success rate và business outcome |

### 26.3. Runbook: dependency lỗi làm circuit OPEN

1. Xác định **resource name, instance/Pod, DegradeRule version, strategy và threshold**.
2. Lấy sample `HTTP 5xx`, traceId, Feign/client error, source RDS/Inventory metrics trong interval.
3. Phân biệt **slow** do network/DB locks/GC với **error** do code/schema/credentials. Không nới breaker nếu downstream chưa khỏe.
4. Xác nhận `timeWindow`, Half-open probes, SLO của caller, HTTP return codes.
5. Nếu payment outcome ambiguous, **query provider/ledger theo idempotency key**, không tự retry charge với key mới.
6. Sửa upstream/downstream nguyên nhân (pool, query, failover, config); canary traffic an toàn và quan sát CLOSED.
7. Khi đã khỏe, điều chỉnh threshold/timeout/retry budget theo dữ liệu, publish Nacos config version được phê duyệt.
8. Lưu incident timeline, affected request count, business correctness reconciliation và follow-up tests.

### 26.4. Runbook: bị over-block sau rolling deploy

1. So sánh rules trước/sau, Pod count/HPA và warm-up settings.
2. Kiểm HPA scale xuống/CPU, cold start, Nacos effective rule trên từng Pod và resource names.
3. Xác nhận 429 từ APIG hay Sentinel, không nhầm WAF/security blocks.
4. Nếu threshold quá chặt, rollback rule Nacos về last-known-good theo approval; không xóa hết safeguards trong production.
5. Canary re-test throughput, RDS IO/connection pool, p99, valid business success.
6. Đánh giá có phải tăng capacity thật hoặc chuyển workloads async thay vì chỉ nâng limit.

## 27. Bài thực hành: bảo vệ Orders trước flash sale và Inventory outage

### 27.1. Phạm vi lab và tài nguyên

Sử dụng **sandbox Alibaba Cloud** có quyền và ngân sách được duyệt; nếu không có quyền tạo tài nguyên cloud, dùng Spring Boot chạy local với Nacos local/mock Inventory nhưng **không tuyên bố kết quả đã đo trên ACK/Alibaba Cloud**.

```text
Language/Framework:       Java 17+, Spring Boot 3.5.x (example)
Spring Cloud Alibaba:     2025.0.0.0, Sentinel 1.8.9 via BOM
Application A:            orders-sentinel-lab (port 8081)
Application B:            inventory-mock-lab (port 8082)
Rule datasource:          Nacos lab namespace, orders-flow/degrade.json
Observability:            Sentinel Dashboard private, SLS/metrics optional
Deployment:               1 Pod → 2 Pods (ACK lab) hoặc 1 → 2 local processes
Dependency:               RDS MySQL mock/safe dataset, no real payments
Optional:                 Cloud-native API Gateway/ALB private route
Traffic generator:        k6/JMeter/wrk/hey against lab endpoint only
Cost guard:               cap replicas, request rate, duration and cleanup
```

**Không load test** Internet endpoints, production RDS/PolarDB hoặc payment partner thật. Dữ liệu SKU/Order ID hoàn toàn giả lập; nếu mô phỏng slow dependency, dùng mock delay có bounded duration, không làm treo services do người khác đang sử dụng.

### 27.2. Chuẩn bị Orders app và resource protection

1. Tạo Spring Boot app từ BOM mục 13 và `spring-cloud-starter-alibaba-sentinel`.
2. Định nghĩa `InventoryQueryService.findStock(sku)` có `@SentinelResource("inventoryQuery")`, `blockHandler` và `fallback` đúng chữ ký như mục 14.
3. Controller `GET /v1/inventory/{sku}` gọi bean service qua Spring proxy, map `OK→200`, `RATE_LIMITED→429`, `CIRCUIT_OPEN/DEPENDENCY_FAILED→503`.
4. Implement mock Inventory `GET /internal/inventory/{sku}` có chế độ `healthy`, `slow`, `errors` bằng **một config lab có quyền**; không dùng route ẩn không bảo mật trong production.
5. Gán `InventoryClient` timeout cố định, connection pool nhỏ, exception decoder cho 5xx; không tự retry mọi errors.
6. Gửi request qua endpoint một lần và kiểm service/HTTP có thông tin status đúng, không có `null` bị hiểu là zero stock.

### 27.3. Nhiệm vụ A — QPS limit và HTTP 429

Trên **lab Nacos**, tạo `orders-flow.json`:

```json
[
  {
    "resource": "inventoryQuery",
    "grade": 1,
    "count": 5,
    "limitApp": "default",
    "strategy": 0,
    "controlBehavior": 0
  }
]
```

Bật traffic khoảng **15 requests/s** vào **một instance** trong 30 giây, với mock dependency luôn trả 200. Kỳ vọng:

- `passQps` quanh ngưỡng, một phần requests vượt ngưỡng bị `FlowException` và map thành **429**.
- Tỷ lệ chặn không chính xác 66,7% ở mọi second do timing/statistics, request distribution và load generator; đánh giá theo timeseries.
- Inventory mock và HTTP client pool không bị quá tải.
- `blockHandler` chạy mà `fallback` không thay thế với `FlowException`.

Ví dụ **k6 script minh họa**, chỉ chạy trong môi trường được phê duyệt:

```javascript
import http from 'k6/http';
import { sleep, check } from 'k6';

export const options = {
  vus: 5,
  duration: '30s',
  rps: 15,
  thresholds: {
    http_req_duration: ['p(99)<2000']
  }
};

export default function () {
  const base = __ENV.LAB_URL || 'http://127.0.0.1:8081';
  const r = http.get(base + '/v1/inventory/A100');
  check(r, {
    'response is 200, 429 or expected service-degraded 503':
      (res) => [200, 429, 503].includes(res.status)
  });
  sleep(0.1);
}
```

Lưu ý với k6 versions mới, các options về VUs/RPS/scenarios thay đổi theo executor; khi cần **đúng 15 RPS** nên dùng `constant-arrival-rate` executor và cấu hình `rate/timeUnit/preAllocatedVUs` phù hợp. Trường hợp mục tiêu của lab là kiểm rule đơn giản, lệnh trên đủ minh họa **traffic cap**, không phải phép đo khoa học chính xác throughput. Trong production không đặt SLO p99 bao gồm cả intentional 429 mà không phân lớp results.

### 27.4. Nhiệm vụ B — Concurrent calls

1. Thay flow JSON trên lab thành `grade=0, count=3`, nghĩa là tối đa **3 entries đồng thời trên instance**.
2. Chuyển mock Inventory sang `slow=500ms`, tạo 10 requests gần cùng lúc.
3. Kỳ vọng chỉ một số entries đang thực thi, phần vượt concurrent threshold bị block, ngay cả khi QPS trung bình không quá cao.
4. Đo `activeThread`/inflight và HTTP status 429, xác nhận không có nhiều hơn 3 downstream calls đồng thời **trong phạm vi resource đã instrument**.
5. Sau thí nghiệm trả lại grade QPS trước khi bật thử circuit.

**Lưu ý:** `FLOW_GRADE_THREAD` là một dạng semaphore limit Sentinel, không có nghĩa ứng dụng chỉ tạo 3 JVM threads; HTTP request có thể dùng các threads cho logic khác ngoài resource.

### 27.5. Nhiệm vụ C — Circuit breaker theo slow request ratio

Cập nhật `orders-flow.json` thành rule thông thoáng/không bị chặn trong lab, và `orders-degrade.json`:

```json
[
  {
    "resource": "inventoryQuery",
    "grade": 0,
    "count": 300,
    "slowRatioThreshold": 0.6,
    "minRequestAmount": 20,
    "statIntervalMs": 10000,
    "timeWindow": 10
  }
]
```

Với DegradeRule 1.8.x: `grade=0` là **slow request ratio**, `count=300` là RT threshold **300 ms**, `slowRatioThreshold=0.6` là 60%. Đặt Inventory mock trả lời **700–900 ms** cho 80% requests trong 10 giây với số calls đủ mẫu. Quan sát:

1. Trước đủ `minRequestAmount`, breaker chưa đủ điều kiện thống kê.
2. Khi ratio vượt threshold, circuit **OPEN** và calls mới bị `DegradeException`/503 mà không gọi mock.
3. Đợi **timeWindow** rồi kiểm **HALF_OPEN probe**; nếu mock vẫn slow, circuit có thể OPEN lại.
4. Trả mock về healthy 30–50 ms, đợi probe thành công và circuit **CLOSED**.
5. Log trạng thái từ `EventObserverRegistry` hoặc Dashboard/metrics. Ghi P99 trước/giữa/sau failure.

**Không** khẳng định mọi request lập tức OPEN ở request thứ 20; sampling windows, concurrency, completed requests và SDK implementation quyết định thời điểm.

### 27.6. Nhiệm vụ D — Error ratio và `exceptionsToIgnore`

1. Đổi Nacos DegradeRule sang `grade=1,count=0.5,minRequestAmount=20,statIntervalMs=10000,timeWindow=10`.
2. Mock Inventory trả **HTTP 503** cho khoảng 70% requests, bảo đảm Feign/HTTP client **chuyển 503 thành exception** mà Sentinel đang thống kê.
3. Kỳ vọng circuit OPEN sau khi đủ samples và error ratio, `fallback` cho lỗi dependency, `blockHandler` cho `DegradeException`.
4. Khôi phục mock về 200; quan sát HALF_OPEN → CLOSED.
5. Cho mock trả **business `SKU_NOT_FOUND`** (thường 404 domain error) và đánh dấu `UnknownSkuException` trong `exceptionsToIgnore`; nó **không** nên mở circuit nếu theo business contract đã xác nhận.
6. Nếu circuit không mở, kiểm HTTP decoder/Tracer và effective rule, **không vội hạ threshold** khi lỗi không được instrument.

### 27.7. Nhiệm vụ E — Warm-up, uniform rate limiter

- **Warm-up:** cấu hình `controlBehavior=1` (đối với `FlowRule` phiên bản Java minh họa), `warmUpPeriodSec=10`; sau khi nguồn traffic lâu idle, bắt đầu một burst nhỏ và đo passQps tăng dần. So với fast reject baseline.
- **Uniform queue:** cấu hình `controlBehavior=2`, `maxQueueingTimeMs=100` và QPS count phù hợp; đo waiting time và blocked requests khi request không thể chờ kịp.
- **Nghiệm thu:** không có HTTP requests bị giữ lâu hơn overall gateway/app deadline mà không được ghi nhận, không dùng memory queue thay thế durable job queues.
- **Cleanup:** trả behavior về fast reject trước các thử nghiệm khác để không nhầm kết quả.

Các giá trị `controlBehavior` số là **constant mapping của FlowRule Java**, không phải HTTP/API config; kiểm version thực tế.

### 27.8. Nhiệm vụ F — Hot parameter `skuId`

1. Chọn resource `inventoryBySku`, nhận `skuId` từ endpoint, tạo `ParamFlowRule(paramIdx=0,count=5)`.
2. Gọi cùng SKU `A100` trên 1 instance nhiều hơn 5 lần/s và xen kẽ các SKU khác.
3. Xác nhận hotspot `A100` bị block theo threshold, trong khi những SKU ít traffic không bị block chỉ vì `A100`.
4. Kiểm `EntryType.IN` và `entry.exit(1,skuId)` dùng cùng arguments.
5. Đánh giá cardinality, memory overhead; không dùng PII làm parameter.

### 27.9. Nhiệm vụ G — Từ một instance sang nhiều ACK Pods

1. Với **1 Pod** và `FlowRule QPS=5`, đo passQps/blockQps trên chính Pod.
2. Scale **2 Pods** trên ACK hoặc chạy 2 processes local, giữ cùng rule Nacos.
3. Gửi traffic qua load balancer và đo **per-Pod** vs **aggregate** QPS. Kỳ vọng tổng accepted có thể gần gấp đôi nếu load distribution phù hợp.
4. Nếu yêu cầu toàn hệ tối đa **5 QPS**, giải thích tại sao local rule không đủ; thiết kế APIG/global token limiter.
5. Tạo network partition giả lập tới Nacos ở **lab** (không production), quan sát Pods còn giữ last known rule hay startup load thất bại; khôi phục network và kiểm rule versions.
6. Kiểm Pod readiness/transport port 8719 không bị expose Internet.

### 27.10. Nhiệm vụ H — Fallback đúng, không làm sai nghiệp vụ

Thử ba đường:

| Test | Mock outcome | Kết quả yêu cầu |
| --- | --- | --- |
| H1 | Inventory trả 10 available | 200 và `availableQuantity=10` từ source |
| H2 | Sentinel flow block | 429, `RATE_LIMITED`, quantity null/UNKNOWN |
| H3 | Circuit OPEN/dependency timeout | 503, `CIRCUIT_OPEN` hoặc `DEPENDENCY_FAILED`, không fabricate stock |

Với payment giả lập, nếu client timeout sau mock commit, kiểm **idempotency ledger** trước retry; không cho fallback trả `approved=true`. Bài kiểm thử này đánh giá **business correctness**, không chỉ xem request đã được xử lý bằng blockHandler.

### 27.11. Nhiệm vụ I — Monitoring/FinOps và rollback rules

1. Thu thập QPS/blockQPS/RT/errors/circuit state ở Sentinel cùng HTTP 429/503, RDS pool/CPU và HPA replicas.
2. Ghi **Nacos ruleVersion** trước/sau thay đổi, đánh giá diff và effective rule per Pod.
3. So p99 và valid business success **trước/sau** khi bật protection; không gọi tăng 503 là “thành công” nếu có false block lớn.
4. Kiểm SLS log sanitization, Sentinel command port network, Nacos write permission.
5. Thử rollback Nacos về bản last-known-good trong lab; xác nhận các Pods nhận rule và metrics phục hồi.
6. Ghi các khoản chi phí phát sinh: ACK/ECS, Nacos/MSE, Dashboard, SLS/ARMS, RDS, APIG, load generator; xóa resources khi được phê duyệt.

### 27.12. Biểu mẫu báo cáo thực hành

```text
Lab environment/Region/SCA Boot Cloud Sentinel versions:
Resources and expected per-instance/global limits:
Nacos namespace/group/DataId and effective rule hashes:
Pod count / traffic generator configuration / test duration:
Before: QPS, blockQps, p95/p99, exception ratio, RDS usage:
Flow: grade/count/controlBehavior, observed 429, blocked ratio:
Thread: concurrent entry max, mock delay, queueing behavior:
Degrade: grade/count/slowRatioThreshold/minRequestAmount/statIntervalMs/timeWindow:
Circuit event timeline CLOSED -> OPEN -> HALF_OPEN -> CLOSED:
Feign/client exception mapping and business exception exclusions:
HTTP status, fallback payload and payment/stock consistency:
Hot SKU param flow test and cardinality check:
1 vs 2 Pods, aggregate accepted QPS and global quota assessment:
Nacos outage/drift findings, rule rollback evidence:
Cost estimates, security checks, incident notes and cleanup:
```

**Không khẳng định đã chạy k6, Maven/Gradle, Java hoặc một tài nguyên Alibaba Cloud thật** nếu mới chỉ đọc/viết tài liệu. Các config và kết quả trong bài là **mẫu để học viên tự thực hiện**, cần điều chỉnh theo quota và SDK thực tế.

## 28. Ma trận nghiệm thu và những anti-pattern cần tránh

### 28.1. Tiêu chí nghiệm thu

| Mã | Chủ đề | Điều kiện PASS |
| --- | --- | --- |
| T01 | Version compatibility | SCA 2025.x, Spring Cloud/Boot, Sentinel core và adapter khớp BOM |
| T02 | Resource instrumentation | `inventoryQuery` xuất hiện sau calls thật, tên ổn định |
| T03 | QPS flow | Requests vượt count trên **một instance** bị giới hạn |
| T04 | Thread flow | Concurrent entries bị cap mà không cần count QPS cao |
| T05 | Fast reject | Block nhanh, không giữ thêm requests trong memory queue |
| T06 | Warm-up | Throughput admitted tăng dần sau cold/idle theo policy |
| T07 | Uniform queue | Waiting time bounded, không vượt HTTP deadline |
| T08 | Flow strategies | Phân biệt DIRECT/RELATE/CHAIN và đúng refResource/context |
| T09 | Origin | Trusted caller identity, không tin raw client header |
| T10 | Hot parameter | SKU hot bị giới hạn mà SKU ít traffic không bị chặn toàn bộ |
| T11 | Param entry lifecycle | `entry(...,args)` có `exit(count,args)` tương ứng |
| T12 | Circuit slow ratio | RT threshold (ms) và `slowRatioThreshold` được hiểu đúng |
| T13 | Circuit error ratio | `count=0.5` là 50%, đủ min requests/interval |
| T14 | Circuit error count | `count` đếm lỗi tuyệt đối, không nhầm tỷ lệ |
| T15 | Time units | `statIntervalMs` tính ms, `timeWindow` tính giây |
| T16 | CLOSED→OPEN | Circuit mở sau threshold với lỗi/slow thực |
| T17 | OPEN fail-fast | Requests bị block, không tiếp tục gọi dependency |
| T18 | HALF_OPEN probe | Probe đánh giá hồi phục, CLOSED sau healthy |
| T19 | Exception accounting | HTTP 5xx được trace như dependency failure khi phù hợp |
| T20 | Business error exclusion | `OUT_OF_STOCK`/`PaymentDeclined` không làm circuit mở |
| T21 | Annotation handler | `blockHandler` nhận `BlockException` đúng signature |
| T22 | Fallback | `fallback` không biến unknown stock thành stock available |
| T23 | AOP proxy | Calls qua bean proxy được bảo vệ, self-invocation được nhận biết |
| T24 | Programmatic entry | Mỗi `SphU.entry` có `exit`, exception trace đúng |
| T25 | Nacos datasource | FLOW/DEGRADE dataIds và JSON parser load đúng |
| T26 | Rule persistence | Restart Pod vẫn lấy lại rule bền vững từ Nacos |
| T27 | Rule consistency | Effective rules/version được xác nhận trên tất cả Pods |
| T28 | Dashboard | Máy/resource/metrics hiện đúng; hiểu memory-only rule |
| T29 | OpenFeign | Adapter bật đúng, fallback không mask business state |
| T30 | Spring Cloud Gateway | GatewayFlowRule áp theo route/ApiDefinition khi có adapter |
| T31 | Local vs global | Hai Pods local 5 QPS không được báo là cluster max 5 QPS |
| T32 | Cluster token flow | Hiểu token server/client và fail-to-local behavior |
| T33 | HTTP status | QPS 429, circuit/dependency 503, timeout không giả business failure |
| T34 | Downstream safety | RDS/Inventory p99/connections giữ trong budget khi chặn |
| T35 | Monitoring | Có pass/block/exception/RT/circuit events và business SLO |
| T36 | Alert/runbook | Xác định nguyên nhân lỗi và rollback rule có approval |
| T37 | Security | 8719/Dashboard/Nacos edit không expose public, least privilege |
| T38 | Capacity | HPA replicas được đưa vào tính toán tổng QPS |
| T39 | FinOps | Đo compute/DB/broker/observability và impact success rate |
| T40 | Cleanup | Lab resources đã cleanup có kiểm soát, không có thêm phí |

### 28.2. Anti-pattern và hậu quả

| Anti-pattern | Hậu quả | Cách đúng hơn |
| --- | --- | --- |
| Đặt `@SentinelResource` rồi tưởng đã có QPS rule | Không có rule nên không chặn | Định danh resource và nạp FlowRule riêng |
| Cùng class gọi `this.findStock()` | AOP proxy có thể bị bypass | Gọi qua Spring bean hoặc explicit entry |
| `FlowRule count=100` trên 10 Pods và gọi đó là global 100 QPS | Có thể cho tới ~1.000 QPS | APIG/cluster token flow/central quota |
| Dùng `DegradeRule` thay `timeout` | HTTP calls vẫn có thể treo tới timeout client | Deadline/timeout + circuit |
| Dùng `count=500` cho error ratio | Sai đơn vị; rule không còn đúng | Dùng 0–1 cho error ratio |
| Dùng `statIntervalMs=10` vì muốn 10 giây | Cửa sổ chỉ 10 ms, dễ sai thống kê | Đặt 10000 ms cho 10 giây |
| Hạ `minRequestAmount` về 1 để “circuit chắc chắn mở” | Flapping/false positives khi ít calls | Cân bằng sample size và traffic thật |
| Tính tất cả business `4xx` vào error ratio | Circuit OPEN vì user nhập sai | Error classification và exclusions |
| `fallback` trả stock=100 khi Inventory down | Oversell và dữ liệu sai | UNKNOWN/503 hoặc cached stale có marker |
| Payment timeout rồi fallback `approved=true` | Double charge/đơn hàng sai | Query provider ledger bằng idempotency key |
| Retry mọi 429/503 lập tức | Retry storm, vô hiệu load shedding | Capped backoff + jitter và retry budget |
| Chỉ cấu hình rules trên Dashboard | Pod restart mất rules | Persistent Nacos datasource |
| Dashboard và Nacos cùng là nguồn rules, không rõ precedence | Rule drift hoặc overwrite | Một source of truth, change pipeline |
| Nacos rule không load nhưng readiness vẫn xanh | Không có protection trên Pod mới | Validate effective rules/config health |
| Public command port 8719 | Người ngoài có thể thay rules/đọc trạng thái | Private network + auth/ACL |
| `limitApp` dựa vào header client tự ghi | Caller né quota, bypass policy | Identity đáng tin từ APIG/token |
| Tăng Pod vô hạn để giảm 429 | Gây bão kết nối tới RDS | Rate limit theo downstream budget |
| Giữ HTTP request trong rate limiter vài phút | Gateway timeout, memory queue mất khi restart | Durable queue + `202` |
| Coi giảm p99 sau block là đủ thành công | Có thể block 90% customers | So accepted success, conversion và SLO |
| Load test Production payment provider | Tác động người dùng, phí và giao dịch thật | Mock/staging with clear rate/cost caps |

## 29. Checklist Production: từ capacity planning đến rule governance

### 29.1. Kiến trúc, tài nguyên và ngưỡng

- [ ] Xác định rõ **flow control** (capacity) hay **circuit breaker** (health) cho từng resource.
- [ ] Có call graph Orders/Inventory/Payments/Pricing, latency budgets và source-of-truth DB.
- [ ] Dùng SCA/Boot/Cloud/Sentinel/Feign/Gateway versions cùng compatibility matrix, không trộn legacy.
- [ ] Resource names ổn định, đã normalized URLs, không có per-user resource explosion.
- [ ] Có QPS budget và concurrent budget **theo một Pod**, kèm số replicas và global downstream limit.
- [ ] Đã xác minh threshold từ load tests chứ không chỉ sao chép mặc định.
- [ ] FlowRule dùng đúng QPS/thread, strategy DIRECT/RELATE/CHAIN và controlBehavior.
- [ ] Circuit DegradeRule có đúng grade, count, min requests, stats window, OPEN time.
- [ ] Có timeout/deadline/connection pool/bulkhead/retry budget độc lập với Sentinel.
- [ ] Không tính business errors vào downstream error ratio.
- [ ] Có xử lý hot SKU/caller origin nếu thực sự cần, không dùng raw PII/origin untrusted.
- [ ] Global quotas ở APIG/cluster token server nếu phải áp toàn cluster.
- [ ] HPA scaling không khiến tổng allowed requests phá capacity RDS/partner.

### 29.2. Tính đúng nghiệp vụ

- [ ] `blockHandler` nhận BlockException đúng chữ ký và trả status machine-readable.
- [ ] `fallback` không fabricate payment/stock/order success.
- [ ] HTTP 429 vs 503 vs 504 được mô tả rõ, không nhập nhằng retryable business state.
- [ ] Payment/stock mutation có stable idempotency key và transaction/ledger.
- [ ] Timeout của external provider được coi là **unknown outcome** nếu chưa reconcile.
- [ ] Stale cached read có `stale/checkedAt/source`, không được dùng cho checkout commit khi policy cấm.
- [ ] Background work dài sử dụng durable queue/`202` nếu thích hợp, không đợi trong HTTP thread.
- [ ] Không cho lỗi Sentinel/rule update nuốt exception làm transaction commit sai.

### 29.3. Rule persistence, security và vận hành

- [ ] Có Nacos persistent datasource, mỗi service+env+rule type có một nguồn chính thức.
- [ ] Nacos dataId/group/namespace/credential/versioned config được review; không hardcode secret.
- [ ] Dashboard chỉ truy cập qua mạng tin cậy; port client 8719 không public.
- [ ] Có kiểm tra effective rules sau startup/restart/rollout và alert datasource load failure.
- [ ] Có runbook rollback Nacos rule, audit operator, change approval và canary.
- [ ] Có monitoring Sentinel pass/block/RT/exception/circuit state và logs correlation ID.
- [ ] Đo SLO tại HTTP/business layer, RDS/PolarDB CPU/IO/locks, HPA replicas và consumer health.
- [ ] Có chaos tests dependency slow/error, half-open probe, HPA scale và Nacos outage.
- [ ] SLS/ARMS metrics/logs có policy masking PII, retention và cost budgets.
- [ ] Khi server token cluster unavailable, fallback-to-local được thiết kế theo rủi ro quota thật.
- [ ] Nhóm vận hành hiểu `Dashboard online` không đồng nghĩa `rules persisted`.
- [ ] Có cost/performance review trước khi nâng limit hoặc tăng replicas.

## 30. Tài liệu chính thức và nguồn tham khảo

Các nguồn dưới đây thuộc **Spring Cloud Alibaba/Sentinel** hoặc tài liệu chính thức của dự án OSS được đối chiếu vào **tháng 11/2026**. Khi triển khai hãy xem chính xác **bản Spring Boot/Cloud/SCA/Sentinel**, các tính năng đã bật trong Region/instance và tài liệu có thể thay đổi. Đừng copy ví dụ từ Sentinel 1.5/1.6 sang 1.8.9 mà không kiểm tra semantic khác biệt của circuit breaking.

### 30.1. Spring Cloud Alibaba

- [Version compatibility — SCA 2025.x](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/) — Boot/Cloud/Sentinel BOM matrix, 2025.0 và 2025.1 branch.
- [Sentinel overview](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/overview/) — vị trí Sentinel trong SCA, stability features.
- [Sentinel quick start](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/quick-start/) — starter `spring-cloud-starter-alibaba-sentinel`, annotation resource.
- [Sentinel advanced guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/sentinel/advanced-guide/) — Dashboard/port 8719, Feign/RestTemplate/Gateway, datasource Nacos và properties.
- [Spring Cloud Alibaba GitHub releases](https://github.com/alibaba/spring-cloud-alibaba/releases) — changelog, compatibility và adapter fixes.
- [SCA 2025.1.x Sentinel sample](https://github.com/alibaba/spring-cloud-alibaba/blob/2025.1.x/spring-cloud-alibaba-examples/sentinel-example/README.md) — cấu hình dynamic datasource và rule names.

### 30.2. Sentinel core, flow control và circuit breaking

- [Sentinel: How to Use](https://github.com/alibaba/Sentinel/wiki/How-to-Use) — `SphU.entry`, `@SentinelResource`, FlowRule/DegradeRule và try/finally.
- [Flow Control](https://github.com/alibaba/Sentinel/wiki/Flow-Control) — QPS/thread counts, DIRECT/RELATE/CHAIN, warm-up và uniform queue.
- [Flow Control: Warm Up](https://github.com/alibaba/Sentinel/wiki/Flow-Control%3A-Warm-Up) — cold start traffic shaping.
- [Circuit Breaking (Sentinel 1.8+)](https://github.com/alibaba/Sentinel/wiki/Circuit-Breaking) — slow request ratio, exception ratio/count và state transitions.
- [Circuit Breaking documentation](https://sentinelguard.io/en-us/docs/circuit-breaking.html) — bản tiếng Anh của tài liệu 1.8+.
- [Sentinel `@SentinelResource` annotation support](https://github.com/alibaba/Sentinel/wiki/%E6%B3%A8%E8%A7%A3%E6%94%AF%E6%8C%81) — blockHandler/fallback signatures, exceptionsToIgnore.
- [Hotspot parameter flow control](https://sentinelguard.io/en-us/docs/parameter-flow-control.html) — `ParamFlowRule`, entry args và áp lực hot key.
- [FlowRule Java source (1.8 branch)](https://github.com/alibaba/Sentinel/blob/1.8/sentinel-core/src/main/java/com/alibaba/csp/sentinel/slots/block/flow/FlowRule.java) — grade, strategy, controlBehavior, queue params.

### 30.3. Rule governance, Dashboard và Gateway/Cluster

- [Dynamic Rule Configuration](https://github.com/alibaba/Sentinel/wiki/Dynamic-Rule-Configuration) — in-memory vs persistent dynamic datasource Nacos.
- [Sentinel Dashboard](https://github.com/alibaba/Sentinel/wiki/Dashboard) — discovery, metrics, rules in-memory mặc định, ngắn hạn.
- [API Gateway Flow Control](https://github.com/alibaba/Sentinel/wiki/API-Gateway-Flow-Control) — GatewayFlowRule/ApiDefinition và adapters.
- [Cluster Flow Control](https://sentinelguard.io/en-us/docs/cluster-flow-control.html) — token server/client, global thresholds, fail-to-local.
- [Sentinel FAQ](https://github.com/alibaba/Sentinel/wiki/FAQ) — lỗi thường gặp, nhiều rules cùng resource, BlockException.
- [Sentinel project releases](https://github.com/alibaba/Sentinel/releases) — cập nhật engine, adapters, security/dependencies.

**Kết luận:** Với Spring Cloud Alibaba trên Alibaba Cloud, hãy chọn **FlowRule** khi cần bảo vệ tài nguyên khỏi **tốc độ hoặc concurrency quá lớn**, và chọn **DegradeRule** khi một downstream **chậm/lỗi đến mức cần fail-fast**. Thiết kế threshold dựa vào đo tải và SLO, chứ không dùng giá trị chung cho mọi resource. Giữ **rules bền vững qua Nacos**, bảo vệ Dashboard/port quản trị, nhớ rằng **limit local không phải limit toàn ACK cluster**, và đặc biệt **không biến fallback thành kết quả tồn kho/thanh toán giả**. Kết hợp với timeouts, idempotency, kiểm chứng business ledger, observability và FinOps để bảo vệ cả hệ thống lẫn tính đúng đắn của giao dịch.







