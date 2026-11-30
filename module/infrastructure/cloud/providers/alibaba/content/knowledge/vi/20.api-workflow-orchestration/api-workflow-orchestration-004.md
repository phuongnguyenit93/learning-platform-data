# Version API, rate limit và bảo vệ backend quá tải trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ quản trị tài khoản/RAM, VPC, ECS, OSS, RDS, ACK, serverless đến tích hợp sự kiện, bảo mật, giám sát và kiểm soát chi phí. Bài thuộc chương **API và điều phối ứng dụng** này tập trung vào ba việc gắn chặt với nhau: **quản lý phiên bản API**, **giới hạn lưu lượng hợp lý (rate limiting)** và **bảo vệ backend khi vượt khả năng phục vụ**.

Tình huống xuyên suốt: nền tảng học trực tuyến dùng **Spring Boot** triển khai trên **Alibaba Cloud Container Service for Kubernetes (ACK)**, lưu đơn hàng vào **ApsaraDB RDS**, dùng **Tair/Redis** cho cache và **ApsaraMQ** để xử lý tác vụ bất đồng bộ. Web/mobile gọi `GET /api/v1/courses`, `POST /api/v1/enrollments`, `POST /api/v1/orders`. Ứng dụng cần đưa API v2 vào vận hành, đảm bảo client v1 không hỏng, ngăn một tenant độc chiếm QPS, chống bot gửi hàng nghìn request/giây và giảm thiểu cascade failure khi RDS chậm.

Ba câu hỏi phải trả lời trước khi khai báo ngưỡng:

1. **Phiên bản nào** và contract nào được client gọi? Có breaking change hay phải giữ tương thích?
2. **Ai/loại request nào** được phép dùng bao nhiêu tài nguyên trong một cửa sổ thời gian hoặc tại cùng thời điểm?
3. Khi **downstream sắp quá tải**, hệ thống trả `429`, `503` hay chuyển sang hàng đợi ở đâu, người dùng retry ra sao, và làm thế nào để không nhân đôi thanh toán/đăng ký?

> **Giới hạn và cập nhật:** Alibaba Cloud có **Cloud-native API Gateway**, **Traditional API Gateway**, **Microservices Engine (MSE) Cloud-native Gateway/Microservices Governance**, **Application Load Balancer (ALB)** và **Web Application Firewall (WAF 3.0)**. **Chúng không phải một giao diện/feature set duy nhất**: version management, throttling scope, response codes và kiểu triển khai thay đổi theo sản phẩm, version, Region, edition và thời điểm. Các ví dụ dựa trên tài liệu được kiểm tra đến **29/11/2026**; các thông số QPS/SLO trong bài là **lab giả định**, không phải quota/SLA Alibaba Cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **API contract version**, **gateway release version**, **backend deployment revision** và **TEST/PRE/RELEASE environments**.
2. Quyết định khi nào API cần v2, khi nào chỉ nên nâng cấp triển khai vẫn giữ v1, và xây **backward-compatibility policy**.
3. Mô tả version trong **path/query/header**, OpenAPI contract, deprecation/sunset và multi-version routing.
4. Giải thích khác nhau giữa **Cloud-native API Gateway** và **Traditional API Gateway** trong version/history/traffic management.
5. Phân biệt **QPS/RPS, quota, burst, concurrency, in-flight requests, queues, latency, throughput** và các thuật toán rate limit.
6. Thiết kế giới hạn theo **API/route, authenticated tenant, application, user, IP**; tránh tin headers do người dùng tự khai.
7. Tạo policy **Traffic Control, Concurrency Control, Circuit Breaking** trong Cloud-native API Gateway và hiểu giá trị `429` mặc định.
8. Phân biệt **gateway-local throttling** với **global/distributed rate limiting** khi số gateway replicas tăng.
9. Sử dụng `429 Too Many Requests`, `Retry-After`, error body nhất quán và client exponential backoff + jitter.
10. Bảo vệ Spring Boot/RDS bằng **bounded concurrency, connection pools, timeouts, bulkheads, circuit breakers, queue/outbox, caching**.
11. Tránh **retry amplification** và **duplicate side effects** ở `POST /orders` bằng idempotency key và transactional outbox.
12. Kết hợp **WAF/ALB/ACK/HPA/CloudMonitor/SLS** theo đúng tầng chức năng mà không chồng policy mù quáng.
13. Đo và điều chỉnh ngưỡng từ **p95 latency, error budget, backend capacity, RDS pool saturation và load test**, không chọn số ngẫu nhiên.
14. Thực hành công bố v1/v2, đặt route-level rate/concurrency limits, kiểm tra HTTP statuses, canary và rollback trong môi trường lab.
15. Lập runbook khi đột biến traffic, traffic bot, backend chậm, gateway circuit open hoặc API v2 gây regression.
16. Lập ma trận **an toàn–hiệu năng–chi phí** cho từng lớp kiểm soát và báo cáo kết quả có thể kiểm chứng.

## 2. Bức tranh kiến trúc: API Gateway không thay thế ứng dụng

### 2.1. Luồng request điển hình

~~~mermaid
flowchart LR
  C["Web / Mobile / Partner"] --> DNS["Domain + TLS"]
  DNS --> WAF["WAF 3.0 nếu cần chống bot/HTTP flood"]
  WAF --> GW["Cloud-native API Gateway"]
  GW --> AUTH["Authenticate + identify tenant"]
  AUTH --> LIMIT["Rate / concurrency / circuit policies"]
  LIMIT --> ROUTE["Route v1 / v2 + canary"]
  ROUTE --> ACK["Spring Boot on ACK / ECS / SAE"]
  ACK --> RDS["ApsaraDB RDS"]
  ACK --> CACHE["Tair / Redis"]
  ACK --> MQ["ApsaraMQ / EventBridge"]
  GW -.-> OBS["CloudMonitor + SLS + tracing"]
  ACK -.-> OBS
~~~

Đây là **kiến trúc tham chiếu**, không phải yêu cầu phải dùng WAF và mọi lớp gateway cùng lúc. Có hệ thống dùng **ALB Ingress**, có hệ thống dùng MSE gateway và service governance; **tránh xếp nhiều gateway trên cùng đường đi khi không có lợi ích cụ thể**, vì tăng độ trễ/điểm lỗi/chi phí.

### 2.2. Sản phẩm nào bảo vệ vấn đề gì?

| Dịch vụ/lớp | Bảo vệ/điều phối phù hợp | Không mặc định làm thay |
| --- | --- | --- |
| **Cloud-native API Gateway** | API lifecycle/version, routes, auth, per-route traffic/concurrency/circuit policies, plugins, observability | Business idempotency và RDS transactions |
| **Traditional API Gateway** | API groups/stages, release history, throttling theo API/App/User/custom parameters | Runtime Spring Boot bulkhead và schema compatibility |
| **MSE Microservices Governance** | Service-level Sentinel throttling, isolation, circuit breaking cho HTTP/RPC dependencies | Public edge WAF, tenant auth gốc |
| **ALB** | Load balancing/health checks, một số request-rate limits | Content/bot detection bằng WAF, full API governance |
| **WAF 3.0** | HTTP flood, bot abuse, custom rate/security rules | Fair-share business quotas sau authentication |
| **ACK HPA** | Scale pods theo observed/custom metrics | Admission control tức thời, DB capacity guarantees |
| **RDS/Redis/SMQ** | Database/cache/queue phù hợp | Thay gateway authentication hoặc client contract |
| **Application code** | Business auth, idempotency, limits theo cost/order, graceful degradation | Chặn DDoS trước khi request vào VPC |

### 2.3. Những điều cần thiết kế ở cả gateway và backend

- **Gateway** chặn traffic thừa từ đầu, giảm QPS cho RDS/ACK.
- **Backend** vẫn cần validate tokens/tenant, chống duplicate và giới hạn dependency concurrency vì traffic nội bộ/consumer có thể **bypass public gateway**.
- **Database** có số connections, CPU, IOPS và transactions hữu hạn; tăng số pods không tự làm RDS xử lý vô hạn.
- **Client** phải hiểu 429/503/Retry-After, retry có backoff và idempotency; nếu client retry ngay tức thì, gateway có thể rơi vào vòng quá tải.
- **Observability** phải tách lỗi do gateway chủ động reject với lỗi backend vì downstream sập.

## 3. API version: contract không giống deployment revision

### 3.1. Bốn loại “version” thường bị nhầm

| Loại | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Client-visible API contract version** | `/api/v1/orders`, `/api/v2/orders` | Request/response/schema/semantics nào client được phép dùng |
| **Gateway configuration release** | `release-2026-11-29-01` | Bản route/policy/backend mapping đã publish, có release history |
| **Backend build revision** | `orders-service:2.7.3`, Git SHA | Bản code triển khai, có thể vẫn phục vụ v1 và v2 |
| **Environment/stage** | `TEST`, `PRE`, `RELEASE` hoặc gateway instances | Traffic và credentials/backend URLs ở từng môi trường |

**Khi API v1 chưa đổi hợp đồng nhưng triển khai service 2.7.3**, không cần bắt client chuyển sang `/v2`. Ngược lại, backend có thể cùng lúc phục vụ hai contract versions **v1/v2** trên một service deployment hoặc hai deployments. **Version API không đồng nghĩa Kubernetes image tag.**

### 3.2. Khi nào là breaking change?

| Thay đổi | Thường tương thích? | Lưu ý |
| --- | --- | --- |
| Thêm trường JSON response tùy chọn | Thường có, nếu client bỏ qua unknown fields | Client generated strict decoder có thể hỏng; cần contract test |
| Thêm endpoint mới | Thường có | Access policy/version discovery cần cập nhật |
| Thêm optional query parameter với default cũ | Thường có | Phải giữ semantics của request cũ |
| Xóa/đổi tên trường response | **Không** | Client đang parse trường cũ sẽ hỏng |
| Đổi `amountMinor` từ number sang string | **Không** | Schema/type contract thay đổi |
| Đổi pagination từ offset sang cursor bắt buộc | **Không** | Cần migration/dual support |
| Đổi `POST /orders` tạo đơn sang submit background `202` | Có thể breaking | HTTP status và workflow contract đổi |
| Tăng yêu cầu auth/scope | Có thể breaking | Security change cần rollout và thông báo |
| Thêm giá trị enum mới | Có thể | Client exhaustive switch không biết giá trị |
| Đổi sort mặc định/ý nghĩa trạng thái | Có thể breaking | Semantics quan trọng hơn JSON shape |
| Giảm rate quota 1000→100 RPS | **Thay đổi hành vi client-visible** | Dù OpenAPI schema không đổi, clients có thể bị 429 |
| Sửa bug làm dữ liệu khớp spec | Cần đánh giá | Client có thể phụ thuộc behavior cũ ngoài spec |

**Quy tắc an toàn:** version khi cần **hai hành vi không thể cùng duy trì tương thích**; viết **migration guide**, không chỉ thêm `v2` vào URL cho đẹp. Với API công khai/đối tác, giữ v1 trong khoảng sunset có đo usage và owners.

### 3.3. Định vị phiên bản: path, header hoặc query

~~~http
# (1) Path versioning, rõ với client/debug:
GET /api/v1/courses?limit=20 HTTP/1.1
Host: api.example.test

# (2) Header versioning:
GET /api/courses?limit=20 HTTP/1.1
Host: api.example.test
X-API-Version: v2

# (3) Query versioning:
GET /api/courses?api-version=v2&limit=20 HTTP/1.1
Host: api.example.test
~~~

| Phương án | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| **Path** | Hiển thị rõ ở logs/CDN/cache, dễ routing và tài liệu | URL thay, cần duy trì nhiều routes |
| **Header** | Resource URL ổn định, dễ phân tách version trong headers | Phải cấu hình cache `Vary` và proxy đúng, khó thử trên browser |
| **Query** | Dễ debug, rõ phiên bản | Cache key/query normalization có thể khác nhau, query dài |
| **Media type/content negotiation** | Biểu diễn version của representation | Phức tạp hơn, không mặc định có UI tương ứng |

Với một API học tập trên nhiều clients, **path `/api/v1` và `/api/v2`** thường dễ vận hành, nhưng chọn **một chuẩn nhất quán**. Không hỗn hợp tùy hứng và không để default version tự đổi khi client không chỉ định.

### 3.4. Một contract v1 và v2 minh họa

**v1**:

~~~json
{
  "courseId": "course-1001",
  "price": 1299000,
  "available": true
}
~~~

**v2**:

~~~json
{
  "id": "course-1001",
  "price": {
    "currency": "VND",
    "minorUnits": 1299000
  },
  "enrollmentStatus": "OPEN"
}
~~~

Đổi `courseId` thành `id`, đổi `price` number thành object và đổi `available` boolean thành enum là **breaking change**; phục vụ cả hai contracts qua routes/versioning trong cửa sổ di trú. Nếu source-of-truth trong RDS là `price_minor_units`, v1 và v2 có thể dùng **hai DTO projection khác nhau**, không nhân đôi business transaction.

### 3.5. Version policy và compatibility testing

Đặt chính sách ví dụ:

- Public API dùng major `v1/v2` cho breaking contract changes.
- Nonbreaking changes cập nhật trong cùng major kèm OpenAPI spec và contract tests.
- Tối thiểu hỗ trợ **v1 trong 90 ngày sau khi v2 sẵn sàng** nếu đã thông báo đối tác; số 90 ngày chỉ **mẫu nội bộ**, không phải chuẩn Alibaba Cloud.
- Mọi thay đổi quota/auth có release note và impact analysis dù không đổi major version.
- Client phải gửi `User-Agent`/client version hoặc app identity đủ để đo v1 adoption, không dùng PII raw trong logs.
- Quy định **deprecation**, ngày sunset và cách nhận cảnh báo. Cân nhắc `Deprecation`/`Sunset` headers theo HTTP standards khi phù hợp, không dựa vào headers như kênh thông báo duy nhất.
- Đặt **OpenAPI diff gate** ở CI và kiểm thử v1/v2 song song bằng contract + integration tests trên staging.

## 4. Alibaba Cloud API Gateway: version và release có giới hạn riêng

### 4.1. Cloud-native API Gateway: Shared API khác Instance-scoped API

Tài liệu **Manage REST APIs** cập nhật **10/08/2026** mô tả hai loại API:

- **Shared API**: định nghĩa API có thể publish vào gateway instance/domain được chọn; hỗ trợ quản lý API versions, canary release theo weight/content/tag theo product UI.
- **Instance-scoped API**: định nghĩa/điều phối trong một gateway instance; hỗ trợ publish scope/operations và routing theo cấu hình.
- **Quan trọng:** tính năng **Add Version** trong Cloud-native API Gateway ở tài liệu hiện tại **chỉ dành cho Shared APIs**. Không lấy một đường dẫn Console của Shared API rồi khẳng định Instance-scoped cũng có.
- Version identifier của Shared API hỗ trợ `Path`, `Query` hoặc `Header`, với path kiểu `/{base_path}/{version}/{operation_path}`; version nằm sau API base path, không tự gắn cứng vào mọi loại route.
- Khi publish, **đúng domain, gateway instance và backend service association** mới quyết định traffic đi đến service nào.

### 4.2. Traditional API Gateway: TEST/PRE/RELEASE và history switch

Trong **Traditional API Gateway**, có **TEST, PRE, RELEASE** (và custom environment theo hỗ trợ). Cùng một API definition có thể trỏ tới backend URL khác theo environment; client chọn stage bằng **domain binding** hoặc header `X-Ca-Stage` nếu phù hợp cấu hình.

Tài liệu **Version management** cập nhật **26/08/2026**:

1. Edit API definition rồi **Save**, bản thay đổi **chưa tự áp vào production**.
2. So **Compare differences** với cấu hình publish trước.
3. Publish vào environment được chọn, trước hết TEST/PRE.
4. **Release History** giữ bản ghi version, environment, publish time, remarks.
5. Có thể **Switch to this version** để thay release hiện hành trong environment tương ứng.

**Chú ý:** “version” ở **Release History** nói tới **lịch sử cấu hình/release**; không nhất thiết là v1/v2 client-visible business contract. Gateway rollback route **không** rollback RDS migration, message schema hoặc side effects đã phát sinh.

### 4.3. Canary rollout không phải API major version

~~~mermaid
flowchart LR
  API["/api/v2/courses"] --> G["Gateway publish"]
  G -->|"95% requests"| V2A["Backend revision v2.1 stable"]
  G -->|"5% requests"| V2B["Backend revision v2.2 canary"]
  V2A --> RDS["RDS schema compatible"]
  V2B --> RDS
  OBS["p95 / 5xx / 429 / business metrics"] -.-> G
~~~

**Canary** giúp chia traffic giữa hai **deployment revisions trong cùng contract**, ví dụ 5% rồi 25% rồi 100%. Cloud-native API Gateway docs mô tả các mode **By Percentage (Multi-service), By Content (Multi-service), By Tag**, tổng weights theo percentage phải là 100. Đừng gọi canary 5% là “v2 API” nếu cả hai backend cùng implement `/api/v1`.

**Không dùng canary ngẫu nhiên cho POST có side effect** nếu traffic replication/mirroring (khác traffic split) có thể **gửi cùng request ghi tới hai backends**. Traffic replication an toàn hơn cho **read-only** hoặc khi mirror bị cô lập side effects.

### 4.4. Chiến lược backward-compatible database

Khi API v2 đổi dữ liệu price/enrollment:

1. **Expand** schema RDS trước: thêm cột/bảng mới dạng tương thích; không drop cột v1 đang dùng.
2. Triển khai backend có thể đọc/ghi tương thích và mapping response DTO v1/v2.
3. Canary một nhóm nhỏ, kiểm RDS/Redis/ApsaraMQ payload compatibility.
4. Migrate dữ liệu và chuyển client usage có đo lường.
5. **Contract**: chỉ bỏ cột/endpoint v1 sau sunset và khi không còn consumers cần.
6. Rollback gateway/backend không được gây lỗi khi DB đã được nâng schema; tránh migration không thể đảo ngược trong giai đoạn canary.

### 4.5. Checklist release và rollback

| Bước | Bằng chứng cần có |
| --- | --- |
| API contract được version hóa | OpenAPI `v1`, `v2` và change log |
| Threat/abuse model | Auth, tenant identity, rate policy, request complexity |
| TEST/PRE hoặc gateway staging | Backend và test data riêng, không gọi production RDS |
| Compare diff | Path/method/host, policies, upstream, timeout/retry khác gì |
| Canary 1–5% | Mẫu client/tenant phù hợp, không làm sai payment workflow |
| Quan sát | Gateway vs backend status distribution, latency, QPS, business errors |
| Rollout | Điều kiện tiến 5→25→100% rõ |
| Rollback | Version release + previous backend revision + DB compatibility |
| Sunset | Client adoption, announcement, deadline, fallback |
| Audit | Owner, approver, thay đổi RAM/route/policy, time và evidence |

## 5. Rate limit, quota, concurrency: ba phép đo khác nhau

### 5.1. Định nghĩa có đơn vị

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **QPS/RPS** | Số requests được nhận hoặc xử lý mỗi giây | `GET /courses` 200 RPS |
| **Rate limit** | Quy tắc tối đa requests theo thời gian, thường cho client/key/route | 10 req/s/user, burst 20 |
| **Quota** | Tổng lượt/thể tích sử dụng trên chu kỳ dài | 10.000 req/day/app |
| **Burst capacity** | Lượng request dồn cục bộ có thể đi qua | 20 tokens được dự trữ |
| **Concurrency** | Số requests **đang xử lý đồng thời**, không phải mỗi giây | Tối đa 50 in-flight POST |
| **Backend throughput** | Số requests hoàn thành/giây tại SLA latency | 150 successful orders/s |
| **Latency p95/p99** | 95%/99% requests hoàn thành trước ngưỡng | 95% requests dưới 300ms |
| **Queue depth/wait** | Requests/tasks đang đợi xử lý | 40 đang chờ DB connection |
| **Load shedding** | Từ chối sớm khi thiếu tài nguyên | Trả 429/503 trước khi RDS chết |

Một service nhận **100 RPS** nhưng mỗi request giữ resource **2 giây** có thể có xấp xỉ **200 in-flight requests**, trong khi cùng 100 RPS ở 100 ms chỉ khoảng 10 in-flight nếu ổn định. Vì vậy **chỉ có rate limit không bảo vệ backend khỏi request chậm kéo dài**.

### 5.2. Little's Law để dự trù concurrency

Trong trạng thái ổn định, có thể ước lượng:

\[
L=\lambda W,
\]

với `L` là số requests trung bình trong hệ thống, `λ` là throughput requests/s, `W` là thời gian trung bình từ khi vào đến khi ra (giây). Ví dụ **120 RPS × 0,25s = 30 in-flight requests**. Nếu RDS chậm và `W` tăng lên 2s, cùng rate 120 RPS có thể tạo **240 in-flight**, khiến thread pools/DB connections đầy.

**Là công thức trung bình**, không thay p95/p99, burst distribution hoặc load test. Concurrency cap phải có headroom, tránh chỉnh bằng công thức một cách máy móc.

### 5.3. Vì sao giới hạn theo IP không đủ?

Nhiều học viên cùng mạng trường học/công ty dùng **một public NAT IP**; throttle 10 req/s/IP có thể chặn sai cả lớp. Ngược lại, botnet có hàng nghìn IP sẽ vượt IP-only quotas. Ưu tiên:

- **Authenticated consumer/application ID** để hạn mức theo khách hàng/partner.
- **Tenant ID** tin cậy lấy từ token đã verify (không tin raw `X-Tenant-Id`).
- **User ID** nếu cần fairness sâu trong một tenant.
- **Source IP** chỉ làm lớp bổ sung, phát hiện abuse hoặc bảo vệ anonymous endpoints.
- **Global route/backstop cap** để giữ an toàn nếu key-level policy không match.
- **Concurrent requests/cost units** riêng cho endpoints nặng, không chỉ một giá trị QPS cho tất cả.

Nếu upstream là CDN/WAF/ALB, **X-Forwarded-For** có thể chứa các địa chỉ từ nhiều proxies; xác định **trusted proxy chain** và lấy real client IP theo cấu hình được hỗ trợ, không tin giá trị header tự khai từ Internet.

## 6. Thuật toán rate limiting và đánh đổi công bằng/đột biến

### 6.1. Token bucket

**Token bucket** có tốc độ bổ sung `r` tokens/giây và dung lượng tối đa `B`. Mỗi request tốn 1 token (hoặc nhiều tokens nếu đo theo cost); request được nhận nếu còn token, nếu hết thì **reject hoặc đợi trong queue có giới hạn**.

~~~mermaid
flowchart LR
  R["Refill: r tokens/s"] --> B["Bucket: tối đa B tokens"]
  REQ["Incoming request"] --> CH{"Token available?"}
  B --> CH
  CH -->|"Có"| OK["Consume token, forward"]
  CH -->|"Không"| STOP["Reject 429 hoặc bounded wait"]
~~~

Ví dụ: `r=20 req/s` và `B=40`, sau một khoảng idle có thể chấp nhận burst tối đa 40 requests rồi refill dần. **Không phải 20 requests chính xác trong mọi giây**: bucket cho phép dùng credit đã tích lũy, tốt cho traffic người dùng có tính burst.

**Lưu ý tài liệu Traditional API Gateway (08/2026):** cơ chế throttling plugin mặc định cho **second-level** dùng token bucket, có thể đưa request vào hàng chờ; `blockingMode: QUICK_RETURN` cho phép **fail fast 429** thay vì đợi token. Minute/hour/day dùng **fixed window** theo tài liệu. Không suy toàn bộ gateway/plugin thực thi cùng một thuật toán.

### 6.2. Fixed window, sliding window và leaky bucket

| Thuật toán | Nguyên lý | Điểm mạnh | Điểm yếu |
| --- | --- | --- | --- |
| **Fixed window** | Đếm số request trong cửa sổ lịch, reset tại ranh giới | Đơn giản, rẻ | Có thể nhận gấp gần 2 lần limit quanh ranh giới 2 windows |
| **Sliding window log** | Lưu timestamps trong khoảng trượt thực | Công bằng/chính xác | Tốn memory/state theo request |
| **Sliding window counter** | Xấp xỉ 2 cửa sổ và nội suy | State gọn hơn | Có sai số xấp xỉ |
| **Token bucket** | Refill tokens, chấp nhận burst B | Hợp user traffic ngắt quãng | Cần xác định burst và concurrent pressure |
| **Leaky bucket** | Thoát queue đều tốc độ | Làm mượt traffic | Tăng latency hoặc memory nếu queue không giới hạn |
| **Concurrency semaphore** | Chỉ có N slots đang xử lý | Chặn request chậm giữ quá nhiều tài nguyên | Không tự giới hạn requests/minute |
| **Cost-weighted tokens** | Endpoint nặng tiêu thụ nhiều tokens | Fair-share theo CPU/IO hoặc tokens AI | Cần đo cost, giảm độ đơn giản |

**Không coi sliding-window/local limiter tự nhiên thành global limit**: nếu có 10 gateway instances mỗi instance giữ token riêng, aggregate cap có thể cao hơn nhiều.

### 6.3. Cần nhiều tầng thay vì một QPS toàn site

Giả sử lab dự kiến:

| Tầng | Policy minh họa | Tại sao |
| --- | --- | --- |
| Global gateway `/api/v2/**` | 500 RPS | Bảo vệ gateway & backend tổng |
| Route `GET /courses` | 300 RPS, burst hợp lý | Đọc tương đối nhẹ, cacheable |
| Route `POST /orders` | 60 RPS toàn route | Ghi RDS + payment workflow có side effects |
| Authenticated tenant | 30 RPS/tenant, tùy plan | Fairness giữa tenants |
| Anonymous IP | 5 RPS/IP | Giảm scraping/brute force, phải cân nhắc NAT |
| Heavy export | 3 concurrent exports/tenant | Chặn request dài và RAM/IO pressure |
| RDS write dependency | Max 40 concurrent SQL write flows | Không vượt connection/lock budget |
| Async enrollment queue | Bounded capacity, DLQ và retry | Tránh giữ HTTP connection khi workflow lâu |

Các số là **ví dụ sizing**, không phải policy được gateway tự suy hay giới hạn do Alibaba Cloud công bố. Một request có thể bị từ chối bởi nhiều policy; phải biết **policy nào chặn** để hỗ trợ client. Đừng cấu hình quota theo tenant từ `X-Tenant-ID` do client tùy ý gửi mà chưa có auth.

### 6.4. Rate limit không thay authorization và billing quota

- **Rate limiting:** quản lý tốc độ/burst trong cửa sổ thời gian để bảo vệ hệ thống.
- **Quota:** giới hạn tổng mức tiêu thụ theo plan/quy định (daily calls, records, tokens).
- **Authentication:** chứng minh client là ai.
- **Authorization:** client được gọi resource/tenant nào.
- **Billing/accounting:** ghi nhận số lượt hợp lệ cho hợp đồng; retry/429 có tính quota hay không cần rõ.
- **WAF:** ngăn abusive behavior/HTTP attacks; có thể chặn request trước auth, không hiểu business tenant như app.

Đừng dùng quota limiter trong Redis có TTL ngắn làm **sổ cái thanh toán/credit**. Chi tiêu tiền, hạn mức trả phí và reservation phải dùng transactional authoritative store hoặc cơ chế atomic đủ tin cậy.

### 6.5. Burst và RDS connection pool

Một client có thể gửi 40 requests/100 ms rồi ngừng. Token bucket với burst 40 sẽ cho qua, nhưng mỗi request mở RDS connection 500ms; 40 concurrent DB calls có thể đầy pool. Giải pháp cần **concurrency cap** độc lập, bounded worker queue và timeout. Thường dùng rate limit để kiểm soát **arrival rate**, concurrency để kiểm soát **work in progress**.

## 7. Cloud-native API Gateway: cấu hình Throttling, Concurrency, Circuit Breaking

### 7.1. Các policy có trên gateway năm 2026

Theo tài liệu **Configure throttling policies** (23/06/2026), Cloud-native API Gateway hỗ trợ **route-level**:

1. **Traffic Control:** giới hạn overall QPS; khi vượt, trả response theo `Web Fallback Behavior`.
2. **Concurrency Control:** giới hạn **số requests đồng thời** đang xử lý; khi đạt threshold, chặn request mới.
3. **Circuit Breaking:** mở circuit khi **slow-call ratio hoặc exception ratio** vượt ngưỡng với minimum requests, giữ mở một khoảng và half-open thăm dò phục hồi.

Khi cấu hình **Return Specific Content**, HTTP status mặc định cho ba policy trên là **429** (có thể tùy chỉnh). Cũng có thể Redirect cho một số web use cases, nhưng **không redirect POST thanh toán sang URL khác** để thay cơ chế bảo vệ.

### 7.2. Điều đặc biệt: gateway-level QPS có thể được chia mỗi node

Tài liệu Cloud-native API Gateway nêu ngưỡng **gateway-level overall QPS** được chia cho số gateway nodes, **làm tròn lên** ngưỡng mỗi node.

Ví dụ được tài liệu nêu: đặt route QPS=**1001** trên **2 gateway nodes** ⇒ mỗi node áp ngưỡng **501 QPS**; tổng thực tế có thể đạt **1002** nếu cân bằng đều và không có giới hạn global riêng.

\[
q_{\text{node}}=\left\lceil \frac{q_{\text{gateway}}}{N_{\text{nodes}}}\right\rceil.
\]

Đây là **semantics của policy cụ thể trong docs**, không được coi mọi plugin/algorithm có fairness toàn cụm chính xác tuyệt đối. Các hệ quả:

- Traffic dồn lệch một node vẫn có thể bị chặn sớm mặc dù node khác còn slot.
- Scale 2→3 nodes làm threshold local tính lại; không khẳng định billing/business quota exactly 1001.
- Đặt alert ở **per-node và aggregate**; ghi số nodes tại thời điểm load test.
- Khi cần **global strict quota**, dùng central/distributed limiter phù hợp, không dựa vào tổng các bộ đếm local.
- **Circuit-breaking state cũng được duy trì độc lập theo gateway node** trong tài liệu API policy; một node có thể mở circuit trong khi node khác còn cho qua.

### 7.3. Cấu hình trong Console (Cloud-native)

1. Mở **Cloud-native API Gateway Console → API** và chọn Region/API. Với **External API**, chọn target gateway instance hoặc All Instances.
2. Vào **Routes** của API, chọn route như `POST /orders`.
3. Chọn **Configure Policy → Inbound Processing → Enable Policy/Plug-in**.
4. Thêm **Traffic Control**, đặt Overall QPS Threshold có căn cứ từ load test.
5. Thêm **Concurrency Control**, đặt Overall Concurrency Threshold dựa trên RDS/Hikari/thread budget.
6. Với dependency không ổn định, thêm **Circuit Breaking**: statistical window, minimum requests, slow-call RT hoặc exception ratio, breaker duration.
7. Chọn response JSON thống nhất, status `429` hoặc code phù hợp policy; ghi reason code cho client.
8. **Publish** đúng instance/environment theo mô hình Shared/Instance-scoped, kiểm route binding và propagation.
9. Gửi test traffic **chỉ qua staging gateway**, quan sát response `429` và metrics; với production dùng canary/approval.
10. Ghi change record và rollback/disable switch, không chỉnh ngưỡng production tùy hứng.

**Internal API** có đường Console từ **Instance → target instance → API → route → Configure Policy**; UI không nhất thiết giống External API. Không bịa API IDs/domain/instance của môi trường thật.

### 7.4. Ví dụ cấu hình dự kiến, không phải YAML import chính thức

~~~yaml
# Mô hình policy cho lab, KHÔNG phải payload CLI/API của Alibaba Cloud.
api: learning-orders
route: POST /api/v2/orders
gateway_policy:
  traffic_control:
    overall_qps: 60
    reject_status: 429
    reject_code: "RATE_LIMITED"
  concurrency_control:
    max_inflight: 40
    reject_status: 429
    reject_code: "CONCURRENCY_LIMITED"
  circuit_breaking:
    statistical_window_seconds: 30
    minimum_requests: 100
    slow_call_rt_ms: 500
    slow_call_ratio_percent: 60
    open_seconds: 20
  security:
    require_authentication: true
    tenant_key_source: "verified identity; never arbitrary client header"
observability:
  compare_gateway_and_backend_status_codes: true
  capture_latency_and_reject_reasons: true
~~~

**Vì sao không đưa đây là policy JSON thật?** Tham số API/Console thay đổi theo version/product. Bài học nên tách **giá trị thiết kế** khỏi **schema cấu hình** và dẫn đến tài liệu chính thức khi cần thực thi.

### 7.5. Circuit breaking: không phải cả gateway đều mở cùng lúc

~~~mermaid
stateDiagram-v2
  [*] --> Closed
  Closed --> Open: Slow-call/error ratio exceeds threshold
  Open --> HalfOpen: Break duration elapsed
  HalfOpen --> Closed: Probe healthy
  HalfOpen --> Open: Probe fails
~~~

MSE/Cloud-native API Gateway có những thuật toán/tham số theo sản phẩm khác nhau. Không mặc định circuit breaker là một khóa Redis chung cho toàn gateway. **Phải đo** tỉ lệ slow calls/error và minimum sample; tránh mở breaker chỉ vì 1 request lỗi khi lưu lượng thấp.

### 7.6. Vì sao 429 từ circuit breaker cần giải thích riêng?

Cloud-native gateway dùng **429 mặc định** cả cho traffic control, concurrency và breaker; nhưng **ngữ nghĩa ứng dụng khác**:

- `RATE_LIMITED`: client vượt tốc độ/quota, nên giảm nhịp.
- `CONCURRENCY_LIMITED`: tài nguyên đang bận, retry theo lịch sau.
- `CIRCUIT_OPEN`: downstream không khỏe; retry ngay không giúp.
- `BACKEND_UNAVAILABLE`: nếu upstream tự trả 503 hoặc gateway được cấu hình 503, client cũng cần backoff/circuit.

Nếu chỉ nhìn HTTP 429, người vận hành không biết đang bị quota hay downstream unhealthy; dùng **gateway response flags, reason code, logs/metrics**.

## 8. Traditional API Gateway và plug-ins: không lẫn cấu hình

### 8.1. Các chiều throttling chính thức

Tài liệu Traditional API Gateway **Throttling plug-in** (10/08/2026) hỗ trợ:

| Chiều | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **API** | Lượng calls trên một API đã bind plug-in | 5000 calls/min |
| **APP** | Mỗi application credential gọi các APIs trong policy | 50000 calls/hour/app |
| **User** | Tài khoản sở hữu apps, tổng traffic tất cả apps | 500000 calls/day/user |
| **Custom parameters** | Dựa trên field/request parameter được cấu hình | Tenant/customer tier nếu identity đáng tin |

Có thể đặt API/App/User thresholds cùng lúc, nhưng Traditional API Gateway có **quan hệ ngưỡng đặc thù**: user-level threshold không lớn hơn API-level, app-level không lớn hơn user-level (theo cùng logic/phạm vi cấu hình đã nêu). Nếu thiết kế riêng muốn tenant-plan quotas, dùng parameter-based plugin và kiểm schema/rules thay vì ép sai nghĩa App/User.

### 8.2. Token bucket vs fixed window và lỗi 429

Traditional API Gateway dùng token bucket mặc định khi rate window **SECOND**; MINUTE/HOUR/DAY dùng fixed-window theo docs. Token bucket có queue chờ token; `blockingMode: QUICK_RETURN` cho phép request **trả 429 ngay** khi hết token.

Điểm dễ mắc lỗi:

- Đã bind **throttling plug-in** vào API thì **throttling policy** cũ trong Console **không còn hiệu lực theo cách mong đợi**; cần biết precedence/plugin overrides.
- Tăng limit ở giao diện cũ không chắc áp dụng nếu plugin mới đang override.
- Không tự tính mỗi App quota = mỗi tenant quota khi nhiều tenants dùng chung App credential.
- Hạn mức của **API group/instance** cũng có thể chặn ngay cả khi API-level plugin chưa tới threshold.
- Default **test second-level domain** có quota riêng, không dùng để benchmark production; bind **custom domain** cho API được publish.

### 8.3. Error codes khi bị throttling

Traditional API Gateway có các lỗi **HTTP 429** như:

| Mã ví dụ | Ý nghĩa theo Alibaba Cloud |
| --- | --- |
| `T429IN` | Instance-level flow control |
| `T429GR` | API group flow control |
| `T429PA` | API-level throttling policy |
| `T429PR` | Throttling plugin rule |
| `T429ID` | Default test domain quota |
| `T429MR` | Custom throttle description |

Nếu trả 429 mà load test không đạt QPS dự kiến, đọc error code/logs và biết **policy nào chặn**, không tăng tất cả các thresholds cùng lúc.

## 9. Fine-grained rate limiting: key-rate-limit và global quota

### 9.1. `key-rate-limit` trong Cloud-native API Gateway

Plug-in **key-rate-limit** (09/09/2026) lấy key từ **HTTP header** hoặc **query parameter**, có rules `query_per_second/minute/hour/day` và áp trên routes/domains.

Ví dụ tài liệu có cấu trúc:

~~~yaml
# Cú pháp plug-in key-rate-limit được tài liệu minh họa.
# Chỉ dùng header này nếu một thành phần tin cậy đã xác minh và đặt giá trị.
limit_by_header: x-ca-key
limit_keys:
  - key: tenant-lab-42
    query_per_second: 10
  - key: tenant-lab-99
    query_per_minute: 100
~~~

**Cảnh báo bảo mật:** header `x-ca-key` **không tự đáng tin**. Một client có thể tự đặt `x-ca-key: tenant-vip` để né quota nếu gateway chưa xác minh token và **overwrite/remove** header từ bên ngoài. Trên sản phẩm thực, thứ tự **authentication → identity mapping → trusted limiter key** phải được xác nhận từ plugin/policy execution order; nếu không, dùng built-in authenticated consumer context hoặc backend limiter.

### 9.2. Global/distributed limiter khác key limiter tại một node

Nếu có 6 gateway replicas, đặt 10 RPS trên mỗi node có thể cho aggregate tới khoảng 60 RPS với cùng key (tùy routing). Một **cluster-consistent limiter** cần shared state/coordination:

- Redis/Tair token bucket hoặc atomic counter có key theo verified tenant.
- Centralized rate limit service (cần availability/timeout/circuit policy riêng).
- Gateway plugin hỗ trợ Redis-based distributed coordination theo tài liệu.

Trang **Throttling plug-ins** (09/2026) liệt kê **`cluster-key-rate-limit`**: dựa trên Redis, tạo cluster-level throttling across multiple **Higress Gateway instances**. Đây **không phải** lời hứa một plugin “cắm là chạy” trên mọi edition, hoặc hệ thống quota chính xác tuyệt đối nếu Redis/network partition đang lỗi. Kiểm version/plugin dependencies, Redis cluster, policy fail-open/fail-closed và HA.

### 9.3. Fail-open hay fail-closed khi limiter store chết?

| Loại endpoint | Khi Redis/global limiter unavailable | Vì sao |
| --- | --- | --- |
| Public course catalog | Có thể **fail-open có backstop QPS global/local** | Giữ read availability, chấp nhận một phần rủi ro |
| Login/password reset | **Fail-closed hoặc strict fallback** | Không mở cửa brute force khi limiter chết |
| Payment/order submission | Chọn theo policy + business idempotency, thường **bounded fail-closed** nếu không bảo vệ capacity | Tránh vượt DB/payment quotas và duplicate |
| Health/metrics endpoints private | Thường tách policy và mạng riêng | Không để public limiter làm hỏng liveness |
| Internal queue consumers | Concurrency/backpressure riêng | Không phụ thuộc IP throttling |

Không có lựa chọn fail-open/fail-closed đúng cho mọi API. Cần **document threat model, data integrity và availability SLO**. Nếu fail-closed, đo “limiter dependency outage” riêng với “client thực sự vượt quota”.

### 9.4. Cardinality và quota-key explosion

Nếu limiter tạo một key Redis cho mọi token/JWT, user-agent hoặc query parameter tùy ý, attacker có thể tạo hàng triệu keys và gây RAM/cache eviction. Giới hạn các dimensions bằng **verified identity, key normalization, TTL hợp lý và max-cardinality budget**, đồng thời tránh log raw tokens. Với anonymous clients, nên kết hợp IP reputation/WAF và coarse global rate cap.

## 10. HTTP response contract: 429, 503, Retry-After và client retry

### 10.1. Khi nào dùng mã nào?

| HTTP | Ý nghĩa phổ biến | Client nên làm gì |
| --- | --- | --- |
| **200/201** | Request thành công theo API contract | Không retry cùng action nếu side effect đã hoàn tất |
| **202 Accepted** | Ý định xử lý bất đồng bộ đã được nhận bền vững | Dùng job/status endpoint hoặc callback; không submit trùng |
| **400** | Payload malformed/validation | Sửa request, không retry mù |
| **401/403** | Chưa xác thực/không được phép | Sửa credentials/permissions, không retry vòng lặp |
| **409 Conflict** | Trùng idempotency key với payload khác hoặc state conflict | Đối chiếu state và key |
| **422** | Business validation không thể xử lý | Không retry trừ khi state thay đổi |
| **429 Too Many Requests** | Throttling/quota/concurrency bị vượt | Tôn trọng `Retry-After`/backoff, giảm concurrency |
| **502** | Proxy/gateway nhận upstream response không hợp lệ | Tùy lỗi và method, retry có kiểm soát |
| **503 Service Unavailable** | Backend/gateway quá tải, tạm không phục vụ | Giảm tải, retry có backoff khi idempotent |
| **504 Gateway Timeout** | Gateway chờ upstream quá lâu | Kết quả **có thể không xác định** đối với POST; query trạng thái trước retry |

**Không khẳng định mọi throttle Alibaba Cloud đều trả 429**: Cloud-native API Gateway policy mặc định 429, Traditional throttle thường 429, nhưng tài liệu WAF (10/2026) nêu **ALB rate limiting trả 503 mặc định**. WAF có hành động/codes riêng theo protection rule. Vì vậy SDK phải phân biệt **status, response body, source/gateway logs**.

### 10.2. Một response 429 thân thiện và có thể tự phục hồi

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3
Cache-Control: no-store
X-Request-Id: req-lab-86d2

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "detail": "Request rate for this route exceeded the allocated quota.",
  "code": "RATE_LIMITED",
  "requestId": "req-lab-86d2"
}
~~~

Đây là **hợp đồng response ứng dụng đề xuất**, không phải format JSON Alibaba Cloud tự trả mặc định. `Retry-After` nhận số giây hoặc HTTP-date theo chuẩn HTTP; đừng phát giá trị quá thấp nếu service không thực sự có khả năng phục hồi sau 3 giây. Với concurrency saturation, có thể không biết chính xác khi nào slot rảnh; đưa backoff khuyến nghị bảo thủ.

### 10.3. Retry-After, deadline và exponential backoff with jitter

Ví dụ pseudo-code của client:

~~~text
send(request, deadline, idempotencyKey):
  attempts = 0
  while attempts < maxAttempts AND now < deadline:
    response = callWithTimeout(request, idempotencyKey)
    if response is success:
       return result
    if response.status in [401, 403, 400, 422]:
       return permanent_failure
    if response is 409:
       query existing operation by idempotencyKey
    if response.status in [429, 503] or retryable_transport_error:
       wait = parseTrustedRetryAfterOrExponentialBackoff()
       wait += bounded_random_jitter
       if wait extends deadline: return RETRY_LATER
       attempts += 1
       continue
    if response is timeout/504 for state-changing POST:
       query operation status; do NOT invent new business key
    return classified_failure
  return RETRY_LATER_WITH_SAME_IDEMPOTENCY_KEY
~~~

**Yêu cầu quan trọng:** client retry một `POST /orders` chỉ khi server hỗ trợ idempotency key hoặc có cơ chế đọc trạng thái an toàn. Nếu timeout xảy ra sau khi RDS đã commit order, retry với key mới có thể tạo **đơn hàng hoặc thanh toán trùng**.

### 10.4. Retry amplification phá hệ thống như thế nào?

Giả sử 1.000 clients mỗi client thực hiện 1 request. Backend tạm lỗi, **3 tầng** (client, gateway, service) mỗi tầng cho phép **3 attempts tổng cộng (gồm lần thử đầu tiên)** ⇒ trong kịch bản xấu có thể tạo **3×3×3 = 27 attempts** downstream cho một yêu cầu logic. Nếu mỗi tầng cấu hình **3 retries sau lần đầu** (tức **4 attempts**), cận trên có thể là **4×4×4 = 64 attempts**. Retry lồng nhiều tầng làm service vốn đã quá tải càng sập.

Giải pháp: **một tầng làm chủ retries**, bounded attempts/deadline, backoff + jitter, retry budget và circuit breaker. Gateway **retry policy** phải xem đặc biệt với POST non-idempotent: Cloud-native API Gateway hỗ trợ retry theo `5xx/reset/connect-failure/refused-stream` nhưng nếu đã ghi RDS mà response mất, gateway replay có thể gây duplicate.

### 10.5. Response code là contract versioning

Nếu v1 luôn trả 200 nhưng v2 dùng 202 và trạng thái hoàn thành bất đồng bộ, đây có thể là **breaking behavioral change**, cần contract test/client migration. Tương tự, bắt đầu phát `429` khi trước đây client được gọi không giới hạn là **operational contract change**: phải document quota và retry behavior, không áp đột ngột trên đối tác lớn mà không thông báo.

## 11. Bảo vệ backend trong Spring Boot: rate limit không phải lớp cuối

### 11.1. Hệ thống quá tải thường bắt đầu từ dependency chậm

~~~mermaid
flowchart TD
  REQ["Client burst 300 RPS"] --> GW["Gateway caps: route + tenant + inflight"]
  GW --> APP["Spring Boot pods"]
  APP --> DBPOOL["HikariCP bounded connections"]
  DBPOOL --> RDS["RDS transactions / locks / IOPS"]
  APP --> CACHE["Tair cache"]
  APP --> MQQ["ApsaraMQ async jobs"]
  RDS -->|"Latency + errors"| CB["Circuit breaker opens"]
  CB --> FAIL["Fail fast / degrade / 429 or 503"]
  CB -.-> APP
~~~

Một ví dụ: gateway cho 200 RPS tới 4 Spring Boot pods; mỗi pod có 30 database connections, tổng **120 connections** có thể vượt phần connections hữu dụng của RDS (sau khi trừ admin/batch/replicas), nhất là khi thêm HPA pods. Nếu request SQL chậm, thread/executor và connection pool sẽ xếp hàng; cuối cùng **timeouts gây retries**, tạo vòng lặp tự khuếch đại.

Các lớp phòng thủ cần đồng thời:

1. **Rate limit** kiểm soát tốc độ đến.
2. **Concurrency/bulkhead** kiểm soát số công việc đang chạy.
3. **Bounded queue** không để pending requests vô hạn.
4. **Timeout/deadline** giải phóng tài nguyên khi mất khả năng hoàn tất.
5. **Circuit breaker** từ chối sớm khi dependency đang lỗi hoặc chậm.
6. **Backoff + retry budget** không tạo retry storm.
7. **Cache/async queue** chuyển tải workload có thể cache hoặc eventual.
8. **Idempotency** chống double-write khi client/gateway retry POST.

### 11.2. Ví dụ filter chặn đồng thời trong Spring Boot 3 — minh họa

Đoạn sau đặt **40 in-flight requests `POST /api/v2/orders` trên *mỗi JVM***. Nó không phải distributed limiter và chỉ phù hợp request **synchronous servlet**; với async/streaming cần giữ slot đến khi kết thúc async lifecycle hoặc dùng limiter trong service với release đúng thời điểm.

~~~java
import java.io.IOException;
import java.util.concurrent.Semaphore;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class OrderConcurrencyFilter extends OncePerRequestFilter {
    // Một JVM/pod, không phải toàn ACK cluster.
    private final Semaphore slots = new Semaphore(40, true);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain
    ) throws ServletException, IOException {
        boolean isOrderWrite = "POST".equals(request.getMethod())
            && "/api/v2/orders".equals(request.getRequestURI());

        if (!isOrderWrite) {
            chain.doFilter(request, response);
            return;
        }

        if (!slots.tryAcquire()) {
            response.setStatus(429);
            response.setCharacterEncoding("UTF-8");
            response.setContentType("application/problem+json");
            response.setHeader("Retry-After", "2"); // Lab hint, tune theo SLO.
            response.getWriter().write(
                "{\"title\":\"Concurrency limit exceeded\","
              + "\"status\":429,\"code\":\"CONCURRENCY_LIMITED\"}"
            );
            return;
        }

        try {
            chain.doFilter(request, response);
        } finally {
            slots.release();
        }
    }
}
~~~

**Cảnh báo quan trọng:**

- Giá trị 40 là ví dụ; pool database, số pods, transaction duration và gọi downstream quyết định giới hạn thực.
- Filter này **không chạy trong reactive WebFlux** theo cùng semantics; với Reactor dùng semaphore/bulkhead **nonblocking** ở publisher lifecycle.
- Servlet async dispatch có thể khiến filter trả slot trước khi xử lý hoàn tất; cần `AsyncListener`/service-level bulkhead khi hỗ trợ async.
- Per-pod limiter khiến global capacity tăng khi HPA scale từ 4→8 pods; nếu RDS vẫn có số connections hữu hạn, tổng load có thể vượt backend.
- Filter không thay gateway auth/tenant quotas hoặc bảo vệ login brute force.
- Thứ tự áp policy và Spring Security filter chain cần kiểm để endpoint auth không bị vô tình bypass.

### 11.3. Concurrency cho dependency nặng nên đặt ở đúng chỗ

Nếu `GET /courses` dùng Tair cache còn `POST /orders` dùng RDS, không nên dùng **một Semaphore global duy nhất** để một export report chiếm toàn bộ worker slots của login/order.

**Bulkhead theo dependency**:

| Resource | Bulkhead riêng | Metric |
| --- | --- | --- |
| RDS transaction write | Max active DB flows, connection pool capacity | Hikari active/pending/acquire time |
| External payment provider | Max concurrent HTTP calls và timeout | Provider p95/error rate |
| PDF/report generation | Dedicated executor/SMQ queue | Queue depth/oldest age |
| Course catalog cache | Redis concurrent ops/connection pool | Cache hit ratio, latency |
| Search service | Search request slots và query complexity caps | Search p95, rejected queries |

Tư duy giống khoang kín trên tàu: search backend lỗi không nên chặn toàn bộ giao dịch payment.

### 11.4. Deadline propagation và timeout budgets

~~~text
Client request deadline: 2000 ms
  Gateway handling:        ~100 ms
  Spring auth+validation:  ~100 ms
  RDS transaction:         ~500 ms budget
  Payment provider:        ~700 ms budget
  Response/overhead:       ~200 ms
  Reserve/variance:        ~400 ms
~~~

**Đây là budget minh họa**, không phải tổng latency thực của một sản phẩm. Khi một dependency đã dùng hết deadline, không nên tiếp tục gọi downstream rồi chờ client timeout từ trước. Truyền deadline/context qua gateway → service → database/HTTP client; cân nhắc cancel operations khi thực sự an toàn.

**Timeout ≠ hủy giao dịch thành công.** Nếu payment provider/RDS đã commit nhưng response không quay về, client có **unknown outcome**, phải query operation status hoặc retry với **stable idempotency key**, không tạo payment mới.

### 11.5. Bounded queue và async 202

Một thao tác report/export dài có thể chuyển sang workflow bất đồng bộ:

~~~mermaid
sequenceDiagram
  participant C as Client
  participant G as API Gateway
  participant A as Spring Boot API
  participant D as RDS
  participant Q as ApsaraMQ / workflow
  participant W as Worker
  C->>G: POST /api/v2/reports with Idempotency-Key
  G->>A: Auth + rate/concurrency admission
  A->>D: Insert job + outbox atomically
  D-->>A: Commit job ID
  A-->>C: 202 Accepted + Location /jobs/{id}
  A->>Q: Outbox publisher sends job
  Q->>W: Deliver with retries
  W->>D: Idempotent job state/result update
  C->>A: GET /api/v2/jobs/{id}
  A-->>C: RUNNING / COMPLETED / FAILED
~~~

**Chỉ trả 202 sau khi ý định đã được lưu bền vững** (DB job+outbox hoặc queue ACK theo thiết kế). Nếu API trả 202 ngay khi request còn trong in-memory queue, process chết có thể làm mất job. **Queue vẫn cần bounded capacity, DLQ, consumer lag alerts và idempotent worker**; nếu backlog vượt khả năng thì gateway/API cần trả 429/503 thay vì nhận công việc không thể đáp ứng.

## 12. Idempotency cho POST: chống nhân đôi khi gateway/client retry

### 12.1. Tại sao rate limit và retry liên quan trực tiếp tới dữ liệu?

Giả sử client gọi `POST /orders`, RDS commit thành công nhưng response bị mất do gateway timeout. Client nhận 504 rồi retry, tạo **hai đơn hàng/charges** nếu API không có dedupe. Thêm rate limit không loại bỏ rủi ro — nó có thể **làm timeout/retry xảy ra nhiều hơn** khi hệ thống bận.

**Thiết kế cần:**

- Client gửi **`Idempotency-Key`** duy nhất cho một **lần thực hiện nghiệp vụ logic**, giữ nguyên key khi retry.
- Backend scope key theo **tenant/user/endpoint**, không cho key của tenant A trả dữ liệu tenant B.
- Lưu **request fingerprint** để cùng key nhưng payload khác phải bị từ chối (409/422 theo contract), không trả kết quả cũ sai.
- Ghi **order + key state + outbox event** trong một transaction RDS hoặc triển khai protocol atomic tương đương.
- Request duplicate đang xử lý phải trả **IN_PROGRESS**/409/202 có status URL, **không chạy song song**.
- Request duplicate đã thành công trả kết quả/canonical order status, không tạo order mới.
- Retention của key phải đủ so với retry period/business correctness, không chỉ cache TTL 30 giây.

### 12.2. Schema SQL minh họa

~~~sql
-- CHỈ trên DB lab được phê duyệt, MySQL 8.x.
CREATE TABLE api_idempotency (
  tenant_id VARCHAR(64) NOT NULL,
  operation VARCHAR(80) NOT NULL,
  idempotency_key VARCHAR(128) NOT NULL,
  request_hash BINARY(32) NOT NULL,
  state VARCHAR(20) NOT NULL,
  resource_id VARCHAR(64) NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  PRIMARY KEY (tenant_id, operation, idempotency_key)
) ENGINE=InnoDB;

CREATE TABLE api_orders (
  order_id VARCHAR(64) NOT NULL PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  course_id VARCHAR(64) NOT NULL,
  status VARCHAR(16) NOT NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;
~~~

Ứng dụng dùng **unique constraint** để chặn hai requests cùng key cạnh tranh; tùy SQL driver thực thi `INSERT`/`SELECT ... FOR UPDATE` trong transaction, kiểm hash, và **commit order + idempotency DONE** atomically. Nếu có event, thêm outbox row trong chính transaction đó.

**Không** lấy `SELECT EXISTS` rồi `INSERT` mà không unique constraint và nghĩ sẽ chống race; hai requests có thể cùng thấy "chưa có key". **Không** giữ DB transaction mở trong lúc chờ API payment provider nếu không có cơ chế/compensation rõ, vì lock/connection pressure tăng.

### 12.3. Response khi retry cùng idempotency key

~~~http
POST /api/v2/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <lab-token>
Idempotency-Key: order-attempt-lab-7c9a
Content-Type: application/json

{"courseId":"course-1001"}
~~~

Nếu request đã hoàn tất trước đó:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"orderId":"order-lab-1001","status":"CREATED","duplicate":true}
~~~

**Đây là API contract do ứng dụng định nghĩa**, không phải gateway tự thêm `duplicate:true`. Nếu payment chưa xác định kết quả, chỉ trả trạng thái thật; không lấy một 200 giả để che lỗi duplicate. Backend phải bảo đảm authorization khi tra lại order.

### 12.4. Gateway retry policy phải phù hợp idempotency

Cloud-native API Gateway hỗ trợ retry một số lỗi `5xx/reset/connect-failure/refused-stream`. Với GET idempotent, có thể cân nhắc bounded retry. Với POST tạo order, chỉ bật retry nếu **API contract có idempotency key**, thời hạn request đủ và action không gây side effects khó đảo ngược. Nếu không, **đặt Retry Times = 0** cho route POST và để application/client theo dõi operation ID an toàn. **Không chỉ gạt Disable** rồi mặc định retries bằng 0: tài liệu Cloud-native API Gateway về retry policy nêu rằng khi vô hiệu hóa policy, gateway có thể dùng **default retry config (mặc định 2 retries)**; vì vậy phải kiểm tra hành vi thực trên phiên bản đang dùng.

## 13. WAF, ALB, MSE và ACK: chọn đúng tầng chống quá tải

### 13.1. WAF 3.0 và ALB: chống tấn công khác quota của tenant

Tài liệu **WAF HTTP flood protection** (12/10/2026) phân biệt:

- **ALB request-rate limiting:** thường dựa trên QPS global/per source IP; **trả HTTP 503 mặc định** khi vượt và không kiểm sâu nội dung request.
- **WAF:** kiểm request URL/path, headers, parameters, behavior/bot patterns; hỗ trợ rate limiting **custom rules** và actions theo edition/billing.
- **WAF không tự chặn mọi request tần suất cao** nếu bạn chưa cấu hình quy tắc phù hợp; cần biết HTTP flood template, custom rules và detector.
- Nếu WAF đứng sau một proxy/CDN, phải chỉ rõ **upstream proxy trusted** để giải real client IP đúng; không tin toàn bộ XFF.
- WAF có thể trả status khác 429 tùy action; log phải cho biết rule ID/reason.

**Không dùng WAF như business tenant quota engine**; quota người học trả phí gắn với identity/account ở gateway/backend, WAF bổ sung lớp security IP/bot.

### 13.2. MSE Microservices Governance: bảo vệ service-to-service

Tài liệu **MSE Traffic protection** (16/06/2026) mô tả:

- **Throttling rule** theo QPS cho application/service.
- **Isolation rule** giới hạn concurrent threads/interfaces để bảo vệ service.
- **Circuit breaking rule** cho dependency có slow/error rate.
- **Hot parameter throttling** cho những request keys tạo hotspot.
- Canary/gray routing và cơ chế traffic tagging theo hệ sinh thái MSE.

Ví dụ service `course-api` có route gateway global 300 QPS nhưng gọi `pricing-service` (RPC) đang lỗi. **Gateway route cap không tự giới hạn các internal retries RPC**. MSE/service-level isolation và circuit breaker có thể hạn chế tác động, kết hợp Spring Boot timeout/bulkhead.

### 13.3. ALB/ACK HPA scaling không thay admission control

Nếu HPA tăng số pods, năng lực CPU tăng, nhưng RDS vẫn giữ cùng max connections/IOPS. Cần:

- Autoscale trên metrics phản ánh bottleneck (CPU, concurrency, custom queues), không chỉ pods count.
- Scale-down có **connection draining** và graceful shutdown để tránh 502/504.
- Xác định **pod readiness** khi RDS dependency unavailable, không để liveness probe giết toàn bộ pods vì một DB hiccup.
- Giới hạn mỗi pod HikariCP pool phù hợp tổng pods.
- Có **load shedding** ngay khi queue full/pool wait vượt threshold.
- Kiểm overhead của mỗi gateway replica và route-local policy khi scale.

**Mục tiêu:** tăng capacity khi có điều kiện, nhưng reject request dư có kiểm soát trước khi backend mất ổn định.

### 13.4. Kiến trúc hợp lý theo quy mô

| Quy mô/mục đích | Kiến trúc gợi ý | Không nên làm |
| --- | --- | --- |
| Lab Spring Boot nhỏ | Cloud-native API Gateway → 1 backend lab | Dựng đủ WAF+ALB+3 gateways để thử 429 |
| API public có bot risk | WAF (rule) → gateway auth/limit → ACK services | Dùng IP limiter duy nhất chống abuse |
| Private microservices | MSE/service governance + app bulkheads | Public endpoint cho service nội bộ |
| B2B multi-tenant | Gateway app/consumer auth + verified tenant quotas + backend limits | Tin `X-Tenant-ID` do client tự đặt |
| Compute-heavy export | Gateway concurrency limit → ApsaraMQ/worker | Giữ HTTP request 10 phút và queue không giới hạn |
| Payment/order | Gateway QPS/concurrency → app idempotent TX + outbox | Gateway tự retry POST không có idempotency |
| AI inference API | Nếu có AI Gateway hỗ trợ token-based quotas | Chỉ đếm requests khi mỗi request có token cost rất khác nhau |

**AI Gateway** là nhánh chuyên dụng trong API Gateway: tài liệu 20/08/2026 mô tả quota **request count, concurrency, token consumption** theo consumer/header/IP/model. Đây là lựa chọn cho AI/LLM endpoints, không bắt mọi REST API khóa học dùng AI token quotas.

## 14. Monitoring và error budget: ngưỡng được chọn bằng dữ liệu

### 14.1. Dashboard liên kết gateway và backend

| Lớp | Metric cần đo | Câu hỏi |
| --- | --- | --- |
| **Gateway inbound** | RPS/QPS, PV/UV, request size, route/version | Traffic tăng do đâu? |
| **Gateway reject** | `429`, `RL` response flag, limiter reason, circuit-open | Từ chối chủ động hay cấu hình sai? |
| **Gateway/backend status** | Gateway status vs upstream status 4xx/5xx | Lỗi do WAF/gateway hay service? |
| **Latency** | Gateway RT p50/p95/p99, upstream p95 | Chậm ở proxy hay app/dependency? |
| **Circuit** | Open/half-open/closed count, slow call/error ratio | Có dependency đang lỗi kéo dài không? |
| **Gateway resources** | CPU/memory, nodes/instance, network bytes | Gateway tự saturation hay không? |
| **Backend app** | Pod CPU/memory, thread pool, executor queue, HPA | Có đủ CPU và request slots? |
| **RDS** | Hikari active/pending, DB connections, QPS, IOPS, lock wait | Có DB bottleneck? |
| **Redis/Tair** | Cache hit ratio, latency, evictions | Cache bị bypass hoặc thundering herd? |
| **MQ/outbox** | Queue depth, oldest age, DLQ, worker throughput | Async backlog có vượt SLA? |
| **Business** | Order created once, enrollments, payment success | Đạt outcome nghiệp vụ không? |
| **Version adoption** | Calls/clients theo v1/v2, error rate mỗi version | Có thể sunset v1 chưa? |
| **Security** | WAF rule hits, bot signals, auth failed, policy changes | Có attack hoặc false positives? |
| **Cost** | Gateway billed traffic, WAF rules, logs, RDS/ACK | Scale/protection có tạo chi phí bất thường? |

Tài liệu **Cloud-native API Gateway monitoring** (09/2026) có QPS, success rate, RT, CPU/memory và status code distributions. Khi muốn xem **REST API/operation monitoring**, cần gateway instance, API published và **log delivery đã bật** theo prerequisites; không thấy dashboard không đồng nghĩa “không có request”.

### 14.2. Phân biệt 429 tốt và 429 xấu

**429 “tốt”** là gateway reject một burst độc hại/không công bằng theo policy đã duyệt, trong khi **backend p95 và success rate của user hợp lệ ổn**. **429 “xấu”** là policy quá chặt, client hợp pháp bị chặn khi backend vẫn có headroom.

Đừng đặt SLO “429 phải luôn bằng 0”. Hãy tách:

- `429 rate-limited abusive traffic` khỏi `429 legitimate authenticated traffic`.
- `429 circuit open` khỏi `429 quota exceeded`.
- `502/503/504 from gateway` khỏi `5xx returned by backend`.
- App API `4xx business validation` khỏi service health errors.

**Có thể nên tăng 429 để giữ backend ổn**, nhưng việc tăng phải tập trung vào đúng traffic và có mặt bằng QoE/plan công bằng.

### 14.3. Observability gắn release version

Khi publish API v2, gắn **request_id, api_version, gateway_release_id, backend_revision, tenant_tier, route, limiter_reason, upstream_status** trong structured logs/traces. **Không log raw JWT, API key, access token, payment payload**. Ghi đủ để trả lời: khách hàng A bị 429 từ policy nào, tại release nào, khi gateway có mấy nodes?

### 14.4. Tính threshold theo load test

Giả sử baseline staging:

| Load scenario | RPS | Backend p95 | RDS pool pending | Kết luận |
| --- | ---: | ---: | ---: | --- |
| Idle/warm-up | 20 | 90ms | 0 | Bình thường |
| Expected peak | 100 | 180ms | 0–2 | Có headroom |
| Stress 1 | 150 | 400ms | 8 | Đã gần giới hạn |
| Stress 2 | 220 | 1800ms | 50 | Quá tải |
| With route cap 130 + concurrency 35 | 220 incoming | 230ms cho accepted | 0–5 | Load shedding chủ động |

**Đây là bảng dữ liệu giả định để dạy phương pháp**, không phải benchmark đã chạy hoặc thông số Alibaba Cloud. Người học phải tự đo trên lab, gồm **accepted RPS, rejected RPS, p95 riêng cho accepted, retry traffic và order correctness**. Không điền 230ms như một kết quả thực khi chưa test.

### 14.5. Alert có action

- **Gateway 429 rate** vượt baseline của legitimate clients trong 5 phút → kiểm policy/traffic identity.
- **Gateway/backend 5xx** tăng đồng thời → check circuit, RDS/Redis health, upstream connections.
- **RDS pool pending >0 kéo dài** → giảm concurrency, tối ưu SQL/cache, kiểm RDS headroom.
- **Outbox oldest pending age** vượt SLO → MQ/dispatcher incident, không xóa pending.
- **v2 error rate cao hơn v1** ở canary → rollback route/revision; kiểm schema compatibility.
- **WAF false positives**: nhiều học viên cùng NAT IP bị chặn → chỉnh rule scope.
- **Billing anomaly**: WAF advanced rules hoặc SLS logs tăng mạnh → rà soát retention và chọn lọc logs.

## 15. Security, quản trị thay đổi và chi phí

### 15.1. Identity là nguồn của rate-limit key

- Dùng **JWT/API key signed/verified** hoặc auth plugin chính thức, kiểm audience/issuer/expiry/scope.
- Sau verify, lấy tenant/user identity từ **trusted claims** hoặc lookup backend, không từ raw `X-User-ID`.
- Nếu gateway hỗ trợ plugin limit_by_header, thành phần tin cậy phải **strip/overwrite** external header theo đúng plugin ordering.
- Cấu hình **RAM least privilege** để tách người publish API, chỉnh throttling, xem logs, vận hành WAF và người sửa RDS.
- Với partner APIs, có app credentials/certificates và quotas riêng; revoke credentials khi bị lộ.
- TLS ở edge và private upstream; tránh backend service public bypass gateway.
- WAF/bot protection khác auth: request có API key hợp lệ vẫn có thể lạm dụng tài nguyên.

### 15.2. Rate-limit fairness và các nhóm client

- **Shared-NAT fairness**: người dùng ở trường học có thể chung IP, cần per-user/tenant limits sau auth.
- **Burst theo tenant**: enterprise có thể có burst credits, nhưng không vượt global backend cap.
- **Priority traffic**: payment và login cần chính sách bảo vệ/bảo đảm slots; không để export/batch chiếm toàn hệ thống.
- **Anonymous access**: IP/coarse WAF rate limit + CAPTCHA/bot detection khi hỗ trợ, kết hợp global cap.
- **Retry abuse**: một client lỗi không được retry tạo load lớn hơn traffic ban đầu.
- **Cost quotas**: AI inference, report export nên dùng request cost hoặc token/compute budgets, không chỉ QPS.

### 15.3. Rủi ro chính của sai cấu hình

| Sai sót | Tác hại | Biện pháp |
| --- | --- | --- |
| Key quota từ header người dùng tự đặt | Bypass tenant plan | Auth rồi dùng verified key |
| Chỉ limit mỗi gateway node | Global QPS vượt dự kiến | Distributed quota/backstop và load test nhiều nodes |
| Không có concurrency cap | Request chậm chiếm hết DB pool | Bulkhead/semaphore, timeouts |
| Queue vô hạn | OOM/tail latency tăng dù 429 ít | Bounded queue, fast reject |
| Retry 5xx nhiều tầng | Amplification và duplicate POST | Retry budget, idempotency |
| Chỉ canary route, không canary DB compatibility | Rollback code lỗi data schema | Expand-contract rollout |
| WAF IP rule quá chặt | Nhiều học viên sau NAT bị chặn | Trusted real IP, identity-aware controls |
| Đổi gateway release không backup config | Rollback thất bại | Diff/history, IaC export |
| Không có observability per version | Không biết v2 có regression | api_version/release labels |
| Log raw token/PII | Lộ thông tin bí mật | Redaction, least privilege, retention |
| Quá nhiều rules/WAF advanced features | Chi phí khó kiểm soát | Billing alerts, rule inventory |

### 15.4. Phân tích chi phí tổng

\[
C_{\text{API stack}}=
C_{\text{gateway capacity/requests}}+
C_{\text{WAF/ALB}}+
C_{\text{ACK compute}}+
C_{\text{RDS/Redis/MQ}}+
C_{\text{monitoring/logs}}+
C_{\text{operations}}.
\]

Số hóa đơn phụ thuộc **Region, gateway edition, node count, traffic, bandwidth, TLS, WAF rule tiers, CloudMonitor/SLS retention**. Rate limiting đúng có thể **giảm RDS overload/overprovisioning**, nhưng gateway HA/Redis distributed limiter hoặc WAF advanced rules cũng tăng chi phí. Kiểm **Billing/Cost Center**, không hứa một mức tiết kiệm cố định.

**Đừng dùng môi trường lab pay-as-you-go rồi để API Gateway, ALB, WAF, ACK và RDS chạy qua đêm.** Cần checklist cleanup đúng tài nguyên, tránh xóa shared VPC, RAM roles hoặc production domains.

## 16. Lab: API v1/v2, throttling và chống quá tải trên Cloud-native API Gateway

### 16.1. Điều kiện và giới hạn an toàn

Thực hành trên **gateway/ACK backend/DB lab đã được phê duyệt**, không dùng production domain, production client credentials hoặc bảng payment thật.

| Thành phần | Cấu hình lab minh họa |
| --- | --- |
| Region | Chọn cùng Region phù hợp với instance/backend, ví dụ `ap-southeast-1` nếu SKU sẵn có |
| Gateway | **Cloud-native API Gateway**, Shared REST API nếu muốn Add Version qua Console |
| API | `learning-catalog-lab`, base path `/api`, các versions `v1` và `v2` |
| Backend | Spring Boot trên ACK/ECS lab, không truy cập DB production |
| v1 endpoint | `GET /api/v1/courses` trả `courseId, price, available` |
| v2 endpoint | `GET /api/v2/courses` trả `id, price:{currency,minorUnits}, enrollmentStatus` |
| Endpoint ghi lab | `POST /api/v2/orders` với idempotency key, dùng RDS lab |
| Route limit | `GET /courses`: 5 QPS **chỉ cho lab** |
| Concurrency | `POST /orders`: 2 in-flight **chỉ lab** |
| Circuit | Thiết lập trên route test có mô phỏng slow/5xx an toàn |
| Auth | Test credential có quyền hạn hẹp, tenant identity server-verified |
| Monitoring | Gateway access logs/operation QPS/status + backend p95 và RDS metrics |
| Cleanup | Xóa/chấm dứt **chỉ** API, routes, gateway, pods và credentials riêng của lab có approval |

**Chi phí:** Cloud-native API Gateway, ACK/ECS, ALB, RDS lab và SLS/CloudMonitor/log delivery có thể tính phí kể cả khi chỉ vài request. Đặt budget alert và kiểm resource ownership trước khi tạo.

### 16.2. Bước 1 — Thiết kế và kiểm OpenAPI contracts

Ví dụ hai OpenAPI documents rút gọn để minh họa **schema change**:

~~~yaml
# v1 — mẫu hợp đồng, không phải import payload đầy đủ.
openapi: 3.0.3
info:
  title: Learning Catalog
  version: "1.0"
paths:
  /api/v1/courses:
    get:
      operationId: listCoursesV1
      responses:
        "200":
          description: Course list in v1 shape
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
                  required: [courseId, price, available]
                  properties:
                    courseId: {type: string}
                    price: {type: integer}
                    available: {type: boolean}
~~~

~~~yaml
# v2 — phần minh họa schema mới (không có đủ components/security).
openapi: 3.0.3
info:
  title: Learning Catalog
  version: "2.0"
paths:
  /api/v2/courses:
    get:
      operationId: listCoursesV2
      responses:
        "200":
          description: Course list in v2 shape
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
                  required: [id, price, enrollmentStatus]
                  properties:
                    id: {type: string}
                    price:
                      type: object
                      required: [currency, minorUnits]
                      properties:
                        currency: {type: string, example: VND}
                        minorUnits: {type: integer}
                    enrollmentStatus: {type: string}
~~~

**Chú ý:** các tài liệu này là **phần mẫu**, không chứa đầy đủ `servers, securitySchemes, examples`; trước khi import thật, cần hoàn chỉnh OpenAPI theo constraints của gateway/version, kiểm endpoints và SDK generation. Không tự nâng major chỉ vì build Java mới.

### 16.3. Bước 2 — Tạo backend v1/v2 trên service lab

Backend có thể dùng **hai handlers** trả DTO khác nhau nhưng cùng business source:

~~~java
// Spring Boot 3 — code minh họa DTO/Controller.
record CourseV1(String courseId, long price, boolean available) {}
record PriceV2(String currency, long minorUnits) {}
record CourseV2(String id, PriceV2 price, String enrollmentStatus) {}

@RestController
@RequestMapping("/api")
class CourseLabController {
    @GetMapping("/v1/courses")
    List<CourseV1> v1() {
        return List.of(new CourseV1("course-lab-1001", 1299000L, true));
    }

    @GetMapping("/v2/courses")
    List<CourseV2> v2() {
        return List.of(new CourseV2(
            "course-lab-1001",
            new PriceV2("VND", 1299000L),
            "OPEN"
        ));
    }
}
~~~

**Chưa có authentication/business rules ở ví dụ**: controller lab chỉ diễn giải hai DTO contracts. Production phải có Spring Security, authorization theo tenant, validation, caching và data mapping từ RDS; không coi đây là API đầy đủ.

**Lab chạy trong VPC phù hợp**, backend service được tạo/routing qua gateway theo Console. Không public backend trực tiếp chỉ để thử route nếu cấu hình gateway VPC có thể dùng private.

### 16.4. Bước 3 — Tạo Shared API và phiên bản

Trong **Cloud-native API Gateway Console**:

1. Chọn Region, tạo/nhận gateway instance lab và custom lab domain theo tính năng.
2. **API → Create REST API**, đặt tên `learning-catalog-lab`, base path phù hợp, bật **Version Management** với **Usage: Path**.
3. Thêm operations `GET /courses` thuộc version v1/v2, map tới backend routes tương ứng.
4. Theo Console, **Add Version chỉ hỗ trợ Shared APIs** ở thời điểm tài liệu 2026; xác nhận loại API trước khi tìm menu.
5. Publish v1 và v2 vào **gateway lab instance**, không phải instance production.
6. Với version path, xác nhận URL thực theo `/{base_path}/{version}/{operation_path}`, ví dụ `/api/v1/courses`.
7. Nếu hệ thống dùng Instance-scoped API hoặc Traditional API Gateway, **không copy các bước Add Version**; dùng cách route/stage/release tương ứng product.
8. Ghi `api_id/route_ids/gateway instance ID` vào audit lab (không ghi credentials).

### 16.5. Bước 4 — Smoke test v1/v2 độc lập

Thay domain placeholder bằng **domain lab được phê duyệt**; không gửi Authorization token thật vào nơi công cộng:

~~~bash
# Dùng terminal có curl. Không chạy lệnh trên production domain.
curl -i "https://api-lab.example.test/api/v1/courses"
curl -i "https://api-lab.example.test/api/v2/courses"
~~~

**Kỳ vọng về JSON shape, không phải kết quả đo có sẵn:**

| Contract | URL | Fields |
| --- | --- | --- |
| v1 | `/api/v1/courses` | `courseId, price, available` |
| v2 | `/api/v2/courses` | `id, price.currency, price.minorUnits, enrollmentStatus` |

**PASS:** v1 vẫn trả fields cũ và v2 trả schema mới, không bị route fallback nhầm vào cùng handler. Nếu gateway trả 404/401/403, kiểm route publish, domain binding, auth/scope; không hạ auth policy cho production.

### 16.6. Bước 5 — Đặt route-level QPS 5 và concurrency 2

Ở **Cloud-native API Gateway → API → Routes → target route → Configure Policy → Inbound Processing**:

- `GET /courses`: bật **Traffic Control**, Overall QPS=**5** để dễ kiểm; Return Specific Content, status **429**, JSON reason `RATE_LIMITED`.
- `POST /orders` hoặc một **slow endpoint lab**: bật **Concurrency Control** ngưỡng **2**, status **429** reason `CONCURRENCY_LIMITED`.
- Lưu ý gateway có thể chia overall QPS cho số gateway nodes và làm tròn lên, nên đừng khẳng định tổng đúng 5 nếu có nhiều nodes.
- Nếu version v1/v2 dùng cùng route/scope hoặc policy inheritance, xác nhận policy gắn đúng operation/version sau publish.
- Không gắn circuit breaker vào endpoint production chỉ để gây chặn; thử riêng ở route trả slow/5xx giả trong lab.

**PASS:** khi dưới mức, route cho qua; khi vượt, gateway tự reject và backend **không tăng workload tương ứng với lượng rejected**.

### 16.7. Bước 6 — Kiểm thử 429 an toàn

Có thể dùng **k6, JMeter, hey** hoặc load generator đã phê duyệt. Chỉ chạy **tải nhỏ, có deadline và số request hữu hạn**, ví dụ 30 requests, concurrency 5 trong 10 giây vào gateway lab.

Ví dụ khung k6 (nếu đã có k6):

~~~javascript
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 5,
  iterations: 30
};

export default function () {
  const res = http.get("https://api-lab.example.test/api/v2/courses");
  check(res, {
    "responded 200 or 429": (r) => [200, 429].includes(r.status)
  });
  sleep(0.05);
}
~~~

**Kỳ vọng định tính:** có thể thấy 429 nếu tổng request rate vượt policy, nhưng k6 iterations/arrival timing/node count có thể khiến test **không chạm ngưỡng**; không tự điền số 429. Tách **user-level/tenant-level** nếu muốn thử fairness và tránh dùng IP chung gây nhiễu. **Không chạy k6 vào domain công khai thật** và không tiếp tục tăng tải vô hạn.

### 16.8. Bước 7 — Kiểm concurrency dưới slow endpoint

Tạo route lab có thời gian xử lý giả định 1–2 giây **không gọi RDS production**, rồi gửi 5 concurrent requests, cap=2. Kỳ vọng **chỉ một số in-flight được vào**, số dư bị trả 429 theo policy ở mức gateway; giá trị chính xác phụ thuộc số gateway nodes và arrival alignment.

Điểm cần quan sát:

- Concurrent admitted requests **thực tế theo gateway node**.
- Rejected requests có response code/reason đúng.
- Backend thread pool/DB connections **không tăng tuyến tính với toàn bộ incoming requests**.
- Khi slow endpoint phục hồi, requests được phép đi qua lại.
- Hệ thống không giữ queue chờ vô hạn ở gateway/backend.

### 16.9. Bước 8 — Canary một backend revision trong cùng API v2

Publish v2 route sang **95% backend stable và 5% canary** theo **By Percentage (Multi-service)** khi Gateway/route hỗ trợ; bảo đảm total=100. Sau đó:

1. Quan sát gateway/backend status và request distribution.
2. So v2 p95, 4xx/5xx/429 theo backend revision.
3. Chạy contract tests cả stable/canary.
4. Nếu regression, đưa weight canary về 0 hoặc dùng publish rollback theo product.
5. **Không gửi mirror POST** sang hai bản backend có cùng side effects.
6. Giữ DB schema backward-compatible trong cửa sổ rollback.

**Không coi 5% request tương đương 5% tenants**: khách hàng có traffic lớn có thể chi phối sample. Với B2B tenant validation, dùng content-based canary có allowlist và tính đại diện hợp lý.

### 16.10. Bước 9 — Đo trước/sau và ghi bằng chứng

| Metric | Không giới hạn | Có throttling | Đánh giá |
| --- | --- | --- | --- |
| Incoming RPS | Đo | Đo | Cùng workload |
| Accepted RPS | Đo | Đo | Không vượt capacity |
| Rejected 429 RPS | Đo | Đo | Không phải network errors |
| Backend p95/p99 | Đo | Đo | Độ trễ được bảo vệ |
| API success rate legitimate clients | Đo | Đo | Không chặn nhầm |
| RDS pool pending | Đo | Đo | Không gây pool saturation |
| Gateway CPU/memory | Đo | Đo | Gateway có headroom |
| Tenant fairness | Đo | Đo | Có bị 1 tenant chiếm hết? |
| Retries downstream | Đo | Đo | Retry amplification được kiểm soát |
| Cost per 1.000 successful calls | Đo | Đo | Không tăng vô lý |

**Không điền “giảm 90% latency” nếu chưa đo thật**. Cùng workload, cùng runtime/scenario, giữ lại request IDs và gateway release config để tái hiện.

### 16.11. Bước 10 — Cleanup đúng tài nguyên lab

- Unpublish/remove **chỉ Shared API, version, route, policy** của lab khi được phê duyệt; không xoá những routes dùng chung.
- Xóa hoặc release gateway instance/domain lab nếu **chỉ phục vụ lab**; kiểm tra có services dùng chung hay không.
- Dọn ACK/ECS demo service/namespace, RDS tables lab, Tair test keys và SLS logs theo retention/ownership.
- Tắt WAF custom rules, load generator và alert thử nghiệm liên quan đến lab; giữ audit reports không nhạy cảm.
- Rà soát Billing: gateway, ALB/WAF, ACK nodes, log delivery và Redis/RDS lab. **Không xoá VPC, RAM roles hay secrets dùng chung**.

## 17. Troubleshooting và runbook chống backend overload

### 17.1. Bảng triệu chứng nhanh

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| API v2 404 nhưng v1 OK | Version chưa publish, route/path sai | Shared API version usage, base path, operation path |
| Đổi config nhưng RELEASE chưa đổi | Chưa republish | Release history/Compare differences |
| X-Ca-Stage không có tác dụng | Traditional gateway environment config/domain khác | Kiểm đúng product, stage/domain mapping |
| Gateway chỉ thấy v1 | Client không truyền version đúng header/query/path | Kiểm binding/version selector |
| Canary response sai schema | Backend revisions không cùng contract | Contract tests, tắt canary, rollback |
| 429 dù backend còn dư CPU | Route/IP/App quota quá thấp | Reason `RL`/T429*, phân loại legitimate |
| 429 lúc scale gateway nodes | Per-node threshold rounding/traffic skew | Kiểm node count, local vs distributed policy |
| Tenant VIP bị chặn sai | Key dựa trên raw header hoặc sai auth order | Verified identity mapping, fix plugin chain |
| Cùng trường học đều 429 | IP-based quota và shared NAT | Thêm authenticated user/tenant limits, điều chỉnh WAF |
| 429 đúng hạn mức nhưng client retry liên tục | Không xử lý Retry-After, retry storm | Client backoff/jitter, server hint |
| 429 sau bật circuit breaker | Slow/error threshold quá thấp hoặc backend lỗi | Breaker metrics per-node, dependency health |
| 503 trên ALB limit | ALB default throttling response | Kiểm ALB rate policies, không kết luận gateway down |
| 403/405 từ WAF | Security/HTTP flood rule hit | WAF logs/rule ID, false positive investigation |
| 502 từ gateway | Upstream reset/invalid response | Gateway access log, backend endpoint/protocol |
| 504 khi POST đã ghi order | Timeout response nhưng DB có thể commit | Query by idempotency key, không POST lại key mới |
| RDS connections exhausted | HPA pods×Hikari pool quá lớn | Per-pod pool cap, bulkhead, RDS monitor |
| Backend slow khi gateway rate dưới threshold | SQL/caching/locks, request complexity | APM spans, RDS slow query, concurrency |
| Gateway CPU cao nhưng backend ổn | TLS/logging/plugins/route rules quá nặng | Gateway resource metrics, plugin overhead |
| Tair/global limiter outage | Rate limit state unavailable | Document fail-open/fail-closed fallback |
| WAF IP filtering sai | Trust proxy/XFF config | Configure real IP trusted chain |
| Rate limit không giới hạn burst | Token bucket capacity/queue/win algorithm | Chỉnh burst/QUICK_RETURN hoặc cap concurrency |
| Async queue/backlog tăng mãi | Consumers throughput thấp/throttle | Oldest age/DLQ, worker scaling, reject new |
| Retry 5xx làm tải backend tăng mạnh | Client+gateway+service cùng retry | Chọn một tầng, bounded budget |
| Version rollback xong vẫn lỗi | RDS schema/async event contracts không backward compatible | Expand-contract rollback plan |
| Không có operation monitoring | Chưa bật log delivery/API chưa publish | Gateway monitoring prerequisites |
| Billing tăng đột biến | WAF advanced rules/logs/instances HPA | Cost Center, logs/route inventory |

### 17.2. Runbook 15 bước khi API quá tải

1. Xác định Region, gateway product, instance, domain, route, **API contract version và release revision**.
2. Kiểm tác động kinh doanh: login, enrollment, payment có fail không; có duplicate POST không.
3. Phân biệt incoming QPS với accepted/rejected RPS; tìm 429/503/504 source gateway/ALB/WAF/backend.
4. So gateway status distribution với **upstream/backend status**, response flags và request IDs.
5. Kiểm có bot/HTTP flood, thay đổi traffic theo user/tenant/IP/route; không block cả NAT IP nếu chưa đánh giá.
6. Kiểm RDS Hikari active/pending, DB CPU/IOPS/locks; Redis latency và MQ backlog.
7. Nếu backend đang thiếu headroom, bảo vệ **critical routes** bằng QPS/concurrency caps và bounded queues; tránh nhận thêm work không thể xử lý.
8. Nếu dependency lỗi, giảm timeout/retry amplification, áp circuit breaker có ngưỡng/data phù hợp.
9. Không giảm protection hay tăng limits cùng lúc mà không có load-test evidence.
10. Nếu có deployment v2/canary mới, so metrics stable/canary và **rollback route/release** khi regression.
11. Nếu có client legitimate bị 429, phân loại per-IP/per-user/per-tenant key, điều chỉnh fairness.
12. Nếu Redis/global limiter unavailable, theo documented fail-open/fail-closed policy, không tự bypass auth.
13. Với POST payment/order timeout, tra **idempotency key/ledger/outbox** trước replay.
14. Xác nhận backend p95, error rate, pending queues và accepted throughput đã phục hồi; test client retry behavior.
15. Ghi postmortem: trigger, wrong thresholds, business impact, number of 429 legitimate, actions, RPO/duplicate effects, cost.

### 17.3. Điều tuyệt đối không làm

- Không tắt auth/ACL để “chữa 429”.
- Không mở backend public bypass gateway/WAF cho client thật.
- Không tăng gateway QPS lên vô hạn khi RDS pool đã đầy.
- Không gọi cùng một POST non-idempotent nhiều lần khi nhận 504.
- Không giả sử mỗi policy local node là exact global quota.
- Không tự chuyển tất cả 429 thành 200 để dashboard đẹp.
- Không enable WAF rules rộng chặn shared NAT mà không test legitimate clients.
- Không retry 5xx vô hạn ở cả client/gateway/service.
- Không drop database schema hoặc đổi API version khi chưa có rollback/contract tests.
- Không giữ credentials, JWT hay payload payment thô trong access logs.

## 18. Case study: API đăng ký học quá tải trong ngày mở bán

### 18.1. Bối cảnh doanh nghiệp

Một nền tảng đào tạo trực tuyến trên ACK có:

- `GET /api/v1/courses` đang phục vụ mobile app cũ; `GET /api/v2/courses` đổi giá sang `price.minorUnits` và bổ sung `enrollmentStatus`.
- `POST /api/v2/orders` tạo đơn giao dịch RDS, thanh toán qua đối tác và phát event ApsaraMQ.
- `POST /api/v2/reports` tạo báo cáo dài 15–30 giây; trước đây xử lý ngay trong HTTP request.
- Trung bình 200 RPS nhưng khi mở bán tăng lên **2.000 RPS trong 2 phút**; 30% là bot thử nhiều account/IP, phần còn lại là học viên thật.
- **6 Spring Boot pods**, mỗi pod Hikari pool tối đa **20** connections; RDS có headroom hữu dụng thấp hơn 120 connections do còn batch/replicas/maintenance.
- Endpoint `POST /orders` thường p95 **250 ms**, nhưng khi RDS bận có thể lên **2,5 giây**.
- Cloud-native API Gateway đang có **3 gateway nodes**. Route overall QPS threshold 901 được chia mỗi node theo policy **ceil(901/3)=301**.
- API v2 mới được canary 5%, xuất hiện 429 tăng mạnh; backend p95 và gateway CPU chưa được phân tích riêng.
- Clients gặp 504 thì retry `POST /orders` với **Idempotency-Key mới**, tạo rủi ro nhiều đơn.

Các số liệu là **đầu vào giả định để luyện thiết kế**, không phải công bố hiệu năng Alibaba Cloud.

### 18.2. Bài toán cần giải

1. Phân biệt **v2 client contract**, backend revision trong canary, gateway release và deployment trên ACK.
2. Xác định thay đổi `price` number sang object có phải breaking và lập kế hoạch giữ v1.
3. Vẽ request path nếu dùng WAF, Cloud-native API Gateway, Spring Boot, RDS, Tair và MQ.
4. Vì sao limit 901 QPS chia 3 nodes thành 301/node và tổng không phải exact global quota?
5. Nếu một gateway node nhận 500 RPS còn hai node 100 RPS mỗi node, điều gì xảy ra với fairness/limit?
6. Tính Little's Law cho `POST /orders` khi accepted RPS=100, request duration trung bình 0.25s so với 2.5s.
7. Đề xuất concurrency cap dựa trên RDS pool **có tính headroom**, không lấy 6×20 làm toàn bộ capacity có thể sử dụng.
8. Đặt ít nhất ba layers: global/route QPS, tenant fairness, DB-dependent concurrency.
9. Với 30% bot traffic, nên giải quyết ở WAF hay backend business tenant quota? Nêu cách phối hợp.
10. Nếu học viên chung Wi-Fi ký túc xá bị chặn theo IP, thiết kế lại rate limit như thế nào?
11. Thử nghiệm token bucket vs fixed window khi lượng request dồn ở ranh giới phút.
12. Giải thích vì sao chỉ tăng số ACK pods từ 6 lên 12 có thể làm connection storm ở RDS.
13. Đổi `POST /reports` sang `202 Accepted` + RDS outbox/SMQ worker; nêu breaking API contract nếu clients cũ mong response đồng bộ.
14. Đề xuất `Retry-After` và JSON body để phân biệt `RATE_LIMITED` và `CIRCUIT_OPEN`.
15. Tại sao 504 đối với `POST /orders` có **unknown outcome**, làm thế nào dùng stable idempotency key?
16. Nếu gateway và client mỗi tầng thực hiện tối đa **3 attempts (gồm lần đầu)**, downstream có thể nhận tối đa bao nhiêu requests cho một thao tác logic khi thiếu dedupe?
17. Lập kịch bản canary v2 theo tenant/test clients, chuẩn bị rollback route và backward-compatible RDS.
18. Lập dashboard có **legitimate 429 rate** và **gateway vs backend status** riêng.
19. Thiết kế fault test chỉ ở staging: RDS chậm, gateway throttle, limiter store unavailable, consumer queue backlog.
20. Đánh giá chi phí: gateway nodes, WAF advanced rules, HPA/RDS, Tair distributed limiter, SLS logs và ApsaraMQ.

### 18.3. Một cách tính năng lực ban đầu, không phải kết luận cuối

Little's Law:

\[
L=\lambda W.
\]

Với **100 RPS** và `W=0.25s` ⇒ **25 in-flight** trung bình. Khi `W=2.5s` mà vẫn cho nhận 100 RPS ⇒ **250 in-flight** trung bình; thread pools/DB connections dễ bão hòa nếu không có bounded concurrency và load shedding.

Gateway overall 901 QPS trên 3 nodes ⇒ ngưỡng **301/node theo công thức tài liệu Cloud-native**, tổng lý thuyết lên đến **903 QPS** khi các nodes đều đạt threshold; trong thực tế còn phụ thuộc traffic distribution, sampling policy, backend health và nhiều limiter layers. Đây **không phải exact global token ledger**.

Giả sử RDS chỉ dành **50 concurrent transactions** cho `POST /orders` sau khi trừ batch/other workloads; 6 pods có thể bắt đầu với **per-pod 8** concurrency slots (48 tổng) hoặc dùng một distributed/centralized admission budget. Phải đo saturation trên staging để chọn chính xác, đồng thời điều chỉnh pool sizing nếu HPA scale. Không lấy con số **8** làm cấu hình bắt buộc của Alibaba Cloud.

### 18.4. Kết quả đề xuất

- **API v1/v2:** version hóa contract, giữ v1 cho mobile cũ, thông báo sunset có telemetry client adoption; nâng v2 rollout bằng canary 5→25→100 nếu đạt SLO.
- **Anonymous traffic:** WAF 3.0 và coarse IP/cookie/bot rules, chống IP spoof/false positives; giữ auth cho business.
- **Tenant fairness:** per-tenant verified identity rate limit, kết hợp overall route/global cap và Redis-based distributed limiter nếu có yêu cầu global.
- **Dependency isolation:** concurrency/bulkhead cho order writes, reports chuyển async, giảm retry amplification.
- **Safe API:** POST dùng stable `Idempotency-Key`, RDS transaction + outbox; 504 được xem là outcome chưa xác định.
- **Client behavior:** 429/503 tuân `Retry-After` + jitter/deadline; không retry payload thay đổi dưới cùng key.
- **Operations:** gateway logs có `api_version, release, limiter_reason`; CloudMonitor/SLS, RDS/Hikari/HPA và business metrics được nối qua trace ID.
- **Governance:** TEST/PRE/canary và rollback theo loại gateway; giữ DB schema backward-compatible, audit change.
- **Cost:** ghi headroom/budget và cleanup, không hy sinh an toàn giao dịch để đổi lấy CPU cost thấp hơn.

### 18.5. Ma trận đánh giá giải pháp

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| Versioning | v1/v2 contracts có OpenAPI và test tương thích |
| Gateway feature | Phân biệt Cloud-native Shared API/Add Version và Traditional release history |
| Throttling scope | QPS tổng/route/tenant/IP rõ key source và burst |
| Global vs local | Hiểu ceil-per-node, cluster coordination và failover Redis |
| Concurrency | Limit dựa trên RDS/pool/bulkhead, không chỉ QPS |
| Resilience | Timeout, circuit breaker, bounded queue, retry budget |
| HTTP | 429/503/504, Retry-After, JSON error code, idempotent POST |
| Security | WAF/bot protection, auth/tenant ID không spoof được |
| Performance | p95/p99 + accepted/rejected RPS và canary comparison |
| Business correctness | 0 duplicate orders/payments, outbox event consistency |
| Rollout | Canary, DB expand-contract, rollback và sunset kế hoạch |
| Operations | Dashboards, trace, alert, runbook, cost/cleanup |

## 19. Câu hỏi tự kiểm tra

1. Client-visible API v2 có giống release version của gateway không?
2. Khi deploy container image mới mà JSON contract không đổi, có phải tự động tạo `/v2` không?
3. Đổi response field từ `price` số sang object là breaking change vì sao?
4. Cloud-native API Gateway hiện hỗ trợ Add Version cho Shared APIs hay mọi API type?
5. Với Shared API, version selector hỗ trợ ba cơ chế nào?
6. Traditional API Gateway dùng TEST/PRE/RELEASE và Release History ra sao?
7. Compare differences/publish có gì khác so với sửa API definition?
8. Canary 5% deployment revision có nghĩa là API contract v2 không?
9. Vì sao rollback gateway route chưa rollback database migrations?
10. QPS khác concurrency ở đơn vị và hậu quả như thế nào?
11. Theo Little's Law, 80 RPS × 500ms trung bình có bao nhiêu in-flight?
12. Token bucket cho phép burst bằng cơ chế nào?
13. Fixed window có nguy cơ nhận burst ở ranh giới hai cửa sổ thế nào?
14. Cần phân biệt rate limit và quota dài hạn ở đâu?
15. IP-only throttling có thể gây false positive với mạng trường học vì sao?
16. Có thể tin `X-Tenant-ID` do client tự đặt làm limiter key không?
17. Cloud-native gateway chia Overall QPS=1001 cho 2 nodes thành bao nhiêu/node?
18. Thêm gateway nodes có tự mang lại exact global quota không?
19. `cluster-key-rate-limit` dựa trên tài nguyên gì và có trade-off nào?
20. Khi Redis limiter bị lỗi, fail-open và fail-closed khác nhau về rủi ro?
21. Cloud-native gateway có ba nhóm policy route-level nào?
22. Circuit breaker khi open khác rate limit quota hết ở đâu?
23. HTTP code mặc định của route-level Traffic Control là gì?
24. ALB rate limiting có thể trả code nào theo docs 2026, khác Cloud-native gateway?
25. Vì sao WAF không tự thay business tenant quota?
26. Backend đang có p95 2 giây, thêm QPS limit 100 có đủ chống 200 in-flight không?
27. Bounded queue và bulkhead giúp ngăn cascade failure thế nào?
28. HPA scale gấp đôi pods khi RDS max connections giữ nguyên có rủi ro gì?
29. `429` và `503` khác mục đích gì khi backend quá tải?
30. `Retry-After` có thể chứa loại giá trị nào?
31. Tại sao `504` sau `POST /orders` là unknown outcome?
32. Stable `Idempotency-Key` ngăn double order như thế nào?
33. API có unique idempotency key nhưng lưu order ở transaction khác có còn race không?
34. Client + gateway + service mỗi tầng có tối đa **3 attempts gồm lần đầu** có thể tạo tối đa bao nhiêu attempts?
35. Tại sao gateway retry GET có thể an toàn hơn POST không idempotent?
36. Khi Cloud-native gateway trả 429 vì circuit open, cần xem metric nào?
37. Vì sao không nên đặt SLO “429 luôn bằng 0”?
38. Monitoring API/operation ở Cloud-native gateway cần điều kiện log nào?
39. Muốn deprecate v1, cần đo usage theo client/partner và thông báo gì?
40. Những chi phí nào phát sinh thêm khi bật WAF advanced rules, SLS logs và distributed limiter?

**Gợi ý đáp án:** (1) không; (2) không; (3) type/schema/consumer parse đổi; (4) Shared; (5) path/query/header; (6) env khác và có lịch sử switch release; (7) edit chưa có hiệu lực cho tới publish; (8) không; (9) database/app events không nằm trong gateway config; (10) req/s vs in-flight count; (11) 40; (12) tích lũy tokens tới capacity; (13) số lượt lớn quanh ranh giới; (14) dài hạn vs rate; (15) NAT; (16) không; (17) 501; (18) không; (19) Redis, availability/consistency cost; (20) availability vs abuse/protection; (21) traffic, concurrency, circuit; (22) downstream unhealthy vs client rate; (23) 429; (24) 503 mặc định; (25) không có verified tenant/business context; (26) không, cần concurrency; (27) giới hạn work in progress; (28) pool connections bùng nổ; (29) client over quota vs service temporarily unavailable; (30) seconds hoặc HTTP-date; (31) DB có thể đã commit; (32) stable unique key + transaction; (33) vẫn có thể có; (34) 27; (35) GET thường idempotent; (36) slow/error ratio, breaker state per-node; (37) có thể là intentional protection; (38) log delivery; (39) telemetry/client communication/sunset; (40) gateway/WAF/Redis/log/operation bills.

## 20. Tổng kết và tài liệu tham khảo

### 20.1. Những nguyên tắc cốt lõi

**Một API bền vững phải vừa tương thích với khách hàng cũ, vừa tự bảo vệ khi lượng yêu cầu vượt tài nguyên có thể phục vụ.**

1. **API contract version** khác gateway release và backend deployment revision; đừng tạo v2 vô cớ hoặc lặng lẽ làm breaking changes trên v1.
2. **Cloud-native API Gateway** và **Traditional API Gateway** có cơ chế quản lý version/stage khác nhau; Add Version trên Cloud-native tài liệu 2026 giới hạn cho **Shared APIs**.
3. **Rate limit** kiểm soát arrival rate, **concurrency** kiểm soát work in progress, **circuit breaking** bảo vệ khi dependency chậm/lỗi.
4. Gateway **node-local policy** không nhất thiết cho global quota chính xác; cần tính tổng, traffic skew và chọn distributed limiter khi thật sự cần.
5. **Authentication/verified identity** phải đi trước quota theo tenant; không tin header do người dùng gửi, không dùng IP làm khóa duy nhất trong môi trường shared NAT.
6. **429/503/504** là tín hiệu vận hành có ý nghĩa khác nhau; client cần Retry-After/backoff/jitter và **idempotency** cho POST.
7. **WAF/ALB/MSE/ACK/RDS/Tair/MQ** mỗi lớp bảo vệ một loại rủi ro; thêm HPA pods hoặc gateway QPS không tự mở rộng RDS.
8. API v1/v2 rollout cần **contract tests, canary, DB expand-contract và rollback plan**; mirror/write traffic phải cẩn trọng.
9. Các ngưỡng phải xuất phát từ **load test, p95/p99, RDS pool headroom, accepted/rejected RPS, legitimate traffic và cost**, không chỉ sao chép ví dụ.
10. Một lần `429` chủ động để giữ backend khỏe có thể là **thiết kế đúng**; điều quan trọng là ai bị từ chối, vì sao, sau bao lâu có thể retry và business vẫn nhất quán hay không.

### 20.2. Nguồn chính thức Alibaba Cloud — Cloud-native API Gateway

- [Cloud-native API Gateway — Manage REST APIs, Add Version, Shared API scope (10/08/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/manage-rest-apis)
- [Cloud-native API Gateway — REST API lifecycle management](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/getting-started/api-lifecycle-management)
- [Cloud-native API Gateway — Create an API and add an operation](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/create-an-api-and-add-an-operation)
- [Cloud-native API Gateway — Configure throttling policies (23/06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-a-throttling-policy)
- [Cloud-native API Gateway — Configure an operation-level policy](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/add-policy)
- [Cloud-native API Gateway — Key-rate-limit plug-in (09/09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/key-rate-limit-plugin)
- [Cloud-native API Gateway — Throttling plug-ins and cluster-key-rate-limit (21/09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/flow-control/)
- [Cloud-native API Gateway — Routing policies and WAF integration](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/routing-policy/)
- [Cloud-native API Gateway — Configure retry policy, retry times và default behavior](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-retry-policy)
- [Cloud-native API Gateway — API/operation monitoring and log delivery](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/view-the-monitoring-data-of-apis-and-operations)
- [Cloud-native API Gateway — Gateway monitoring](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/view-gateway-monitoring-data)
- [Cloud-native API Gateway — 429/502/503/504 troubleshooting](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/support/faq)
- [Cloud-native API Gateway — Features and capabilities (03/06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/functions-and-features)

### 20.3. Nguồn chính thức Alibaba Cloud — Traditional API Gateway

- [Traditional API Gateway — Version management and Release History (26/08/2026)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/version-management)
- [Traditional API Gateway — TEST/PRE/RELEASE environments (19/08/2026)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/configure-different-environments-for-an-api-operation)
- [Traditional API Gateway — Throttling plug-in, API/App/User and algorithms (10/08/2026)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/throttling-2)
- [Traditional API Gateway — Error codes including T429*](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/support/api-gateway-error-code-table/)

### 20.4. Nguồn chính thức Alibaba Cloud — MSE, WAF, ALB, AI Gateway

- [MSE Microservices Governance — Traffic protection, isolation, circuit breaking (16/06/2026)](https://www.alibabacloud.com/help/en/mse/user-guide/traffic-protection/)
- [MSE — What is Cloud-native Gateway? (11/03/2026)](https://www.alibabacloud.com/help/en/mse/product-overview/what-is-cloud-native-gateway)
- [WAF 3.0 — Configure HTTP flood protection (12/10/2026), ALB vs WAF throttling](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/configure-http-flood-protection-rules-to-defend-against-http-flood-attacks)
- [WAF 3.0 — Configure custom rate limiting rules](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/configure-custom-rules-to-defend-against-specific-requests)
- [WAF 3.0 — Editions and features](https://www.alibabacloud.com/help/en/waf/web-application-firewall-3-0/editions)
- [API Gateway — AI Gateway throttling by tokens, requests, concurrency (20/08/2026)](https://www.alibabacloud.com/help/en/api-gateway/ai-gateway/user-guide/current-limiting)

### 20.5. Gợi ý nghiên cứu thêm

- [HTTP Semantics — 429/503 and Retry-After (HTTP RFC documentation)](https://www.rfc-editor.org/rfc/rfc9110.html)
- [Too Many Requests — RFC 6585](https://www.rfc-editor.org/rfc/rfc6585.html)
- [Problem Details for HTTP APIs — RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)

**Lưu ý khi áp dụng:** Cloud-native API Gateway, Traditional API Gateway, WAF, ALB và MSE tiếp tục được cập nhật. Trước khi triển khai production, hãy kiểm tra **Region/edition/Console hiện tại, service quotas, SDK, policy precedence và billing**, sau đó thực hiện canary/load tests trên môi trường được ủy quyền.
