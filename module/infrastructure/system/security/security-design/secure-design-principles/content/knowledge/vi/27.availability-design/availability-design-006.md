# Bulkhead isolation

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **bulkhead isolation (cô lập khoang chịu lỗi)**, cơ chế ngăn lỗi và quá tải ở một nhóm công việc lan sang các nhóm khác, khác với rate limiting, circuit breaker, timeout, retry và autoscaling.
2. Xác định **ranh giới tài nguyên** theo tenant, độ tin cậy, mức ưu tiên và dependency: CPU, bộ nhớ, thread, connection, worker, queue, socket, DB pool và quota của dịch vụ bên ngoài.
3. Xây mô hình **admission control**, giới hạn số tác vụ đang chạy và số tác vụ chờ; nhận biết rủi ro unbounded queue, noisy neighbor, connection starvation, head-of-line blocking và retry storm.
4. Chọn chính sách cô lập theo **mức rủi ro và tính thiết yếu của hành động**, không tạo đường fail-open khi hệ thống xác thực, phân quyền, kiểm toán hay quản lý khóa bị quá tải.
5. Thiết kế bulkhead có **capacity, concurrency, wait deadline, execution deadline, backpressure, load shedding, fairness** và giám sát SLO phù hợp; không xem một con số semaphore là cấu hình tối ưu vĩnh viễn.
6. Vận dụng một ví dụ Python `asyncio` có **bounded admission + semaphore**, và phân biệt concurrency limit thật với cơ chế chỉ giới hạn số HTTP requests nhưng không chặn fan-out/background work.
7. Áp dụng bulkhead cho API, queue, worker, cơ sở dữ liệu, control plane, admin path và hệ thống nhiều tenant; mô tả khả năng phục hồi khi dependency chậm hoặc một region lỗi.
8. Lập ma trận kiểm thử, bài tập tình huống, ADR và checklist để đo **blast radius, latency của luồng quan trọng, số tác vụ bị từ chối và side effects** khi một bulkhead thất bại.

## 1. Vì sao một request chậm có thể làm sập toàn bộ hệ thống?

Giả sử một nền tảng SaaS có ba chức năng:

- **Thanh toán:** xác nhận đơn và ghi nhận khoản thu.
- **Xuất báo cáo:** tổng hợp dữ liệu lớn, có thể chạy nhiều phút.
- **Đăng nhập/quản trị:** xác thực, xem chính sách và xử lý sự cố.

Cả ba cùng sử dụng một nhóm 100 worker và chung một database connection pool 80 kết nối. Một tenant bắt đầu 5.000 job xuất báo cáo. Những job ấy giữ CPU, memory, DB connections và thread trong thời gian dài. Kết quả: các request thanh toán chỉ mất vài chục mili giây khi bình thường cũng phải đợi hàng chục giây hoặc timeout; nhân viên vận hành không thể vào admin console để giảm tải.

Ứng dụng có thể không có lỗi logic trong hàm thanh toán. Sự cố xảy ra vì **một workload có quyền chiếm gần hết tài nguyên dùng chung**.

**Bulkhead isolation** là nguyên tắc chia một tập tài nguyên thành các **khoang giới hạn độc lập**. Khi một khoang bị quá tải hoặc lỗi, các khoang còn lại vẫn có phần tài nguyên dành riêng và có cơ hội tiếp tục hoạt động.

Ẩn dụ từ tàu biển: nếu một khoang bị thủng, vách ngăn giúp nước không tràn toàn bộ tàu. Với phần mềm, các "vách ngăn" có thể là:

- Pool thread hoặc task riêng.
- Semaphore giới hạn concurrency của một loại công việc.
- Queue có độ sâu và worker riêng.
- Database connection pool hoặc credential/role riêng.
- Quota theo tenant hoặc tính năng.
- Resource limits/container/node pool riêng.
- Network admission/bandwidth và timeout riêng.
- Dịch vụ/cluster/region tách theo trust hoặc fault domain.

> **Bất biến thiết kế:** Lỗi, tải hoặc dữ liệu không tin cậy từ một miền không được có khả năng **tiêu thụ không giới hạn** tài nguyên cần cho miền khác. Khi quá tải, hệ thống phải **giảm hoặc từ chối công việc có kiểm soát**, không bỏ xác thực/phân quyền, không chạy với credential quyền cao và không tạo side effect ngoài policy.

Trong chương **Availability design** của module *Secure Design Principles*, bulkhead là sự kết hợp của **availability design**, **least privilege**, **secure defaults**, **defense in depth**, **trust boundary** và **fail secure**.

## 2. Bulkhead bảo vệ điều gì?

### 2.1. Availability, integrity và confidentiality liên quan nhau

Bulkhead trước hết bảo vệ **availability**: một miền bị nghẽn không khiến toàn bộ chức năng mất khả dụng. Tuy nhiên, thiết kế sai có thể phá hai thuộc tính còn lại:

- Chuyển từ có quota sang "unlimited admin fallback" có thể làm mất **authorization integrity**.
- Log raw secret để debug pool starvation có thể làm lộ **confidentiality**.
- Khi queue đầy, ứng dụng lặp lại chuyển tiền vì không lưu được outcome có thể phá **business integrity**.
- Khi Identity/PDP timeout, mặc định PERMIT để giữ throughput là **fail open**, không phải graceful degradation.

Bulkhead an toàn phải duy trì **hợp đồng bảo mật và nghiệp vụ** trong cả tình huống bị từ chối hoặc bị timeout.

### 2.2. Những điều bulkhead không tự giải quyết

| Vấn đề | Bulkhead giúp gì? | Cần bổ sung gì? |
|---|---|---|
| Tenant A gửi quá nhiều request | Giới hạn ảnh hưởng lên các tenant khác | Authentication, per-tenant quota, rate limits |
| Report worker giữ hết DB connections | Pool/concurrency riêng cho report | Query timeout, DB budget, query optimization |
| Payment partner chậm | Cô lập concurrency outbound của partner | Deadline, circuit breaker, retry budget, idempotency |
| Một Pod bị crash | Giảm ảnh hưởng qua replicas/pools | Health checks, rollout, rescheduling, resilience |
| Cache quyền/PDP lỗi | Dành năng lực cho luồng authz trọng yếu | **Không fail open**, policy failure semantics |
| Một tenant có quyền đọc nhầm tenant khác | Bulkhead không giải quyết trực tiếp | Object/tenant authorization, DB scope, RLS nếu phù hợp |
| Dữ liệu bị sửa trái phép | Cô lập writer có thể giảm blast radius | Transaction, constraints, audit, scoped DB roles |
| Cạn CPU toàn node | Workload isolation/limits có ích | Node/pod placement, autoscaling, admission, capacity |
| DDoS tại ingress trước khi xác thực | Pre-auth resource budget | WAF/edge protection, connection limits, upstream controls |
| DB toàn cụm hết tài nguyên | Giới hạn callers | DB-side workload management, quotas, capacity planning |

**Bulkhead không phải bảo đảm tuyệt đối**: nếu mọi khoang dùng chung một DB với giới hạn CPU/IOPS không đủ, một khoang vẫn có thể ảnh hưởng khoang khác dù thread pools đã tách.

## 3. Khái niệm cơ bản cần phân biệt

| Cơ chế | Câu hỏi được giải quyết | Giới hạn |
|---|---|---|
| **Bulkhead** | Bao nhiêu công việc của một miền được phép chiếm bao nhiêu tài nguyên? | Không tự xác định request có quyền hay không |
| **Rate limiting** | Có bao nhiêu request/đơn vị thời gian được nhận? | Một request chậm vẫn có thể giữ tài nguyên lâu |
| **Concurrency limiting** | Có bao nhiêu tác vụ được chạy cùng lúc? | Nếu wait queue vô hạn, hệ thống vẫn OOM |
| **Queue limit** | Có bao nhiêu tác vụ được chờ? | Task đang chạy có thể kẹt vô hạn nếu không có timeout |
| **Circuit breaker** | Có nên ngừng gọi dependency đang lỗi? | Không tự cô lập CPU/memory/worker từ các call đang chạy |
| **Timeout/deadline** | Công việc được phép mất bao lâu? | Task không hợp tác hủy có thể vẫn chiếm tài nguyên |
| **Retry budget** | Có được thử lại, bao nhiêu lần và khi nào? | Retry sai có thể tạo bão tải hoặc side effect trùng |
| **Load shedding** | Khi quá tải, loại công việc nào bị từ chối? | Từ chối sai có thể làm mất nghiệp vụ/vi phạm SLO |
| **Backpressure** | Làm sao báo producer giảm tốc? | Producer có thể không tuân thủ; cần hard limits |
| **Autoscaling** | Có thêm capacity khi tải tăng không? | Không giúp ngay và không thay resource isolation |
| **Priority / fairness** | Ai được phục vụ trước và theo tỷ trọng nào? | Priority tuyệt đối có thể làm starvation nhóm thấp |
| **Isolation theo security domain** | Ai có thể ảnh hưởng quyền/tài nguyên của ai? | Không tự chặn BOLA/IDOR hoặc credential bị dùng sai |

### 3.1. Tại sao chỉ thêm timeout vẫn chưa đủ?

Một endpoint gọi service phân tích chậm có timeout 3 giây nhưng nhận 10.000 RPS. Ngay cả nếu mọi call đều dừng sau 3 giây, khoảng **30.000 tác vụ đồng thời** có thể tồn tại ở trạng thái ổn định trước khi có đủ circuit breaker/admission.

Timeout giới hạn **thời gian**; bulkhead giới hạn **số lượng tài nguyên bị giữ**. Hai cơ chế bổ sung nhau.

### 3.2. Tại sao rate limit 100 RPS chưa chắc đủ?

100 RPS × thời gian giữ tài nguyên trung bình 5 giây ≈ **500 concurrent operations** (theo Little's Law ở trạng thái ổn định). Nếu DB pool chỉ có 40 connections, vẫn có thể tạo queue dài. Rate limit đo **tốc độ nhận**, bulkhead đo **mức tài nguyên đang bị chiếm**.

### 3.3. Vì sao circuit breaker không thay bulkhead?

Circuit breaker có thể mở sau khi nhận diện lỗi của một partner. Trước lúc mở, hàng trăm call có thể đã giữ socket/thread. Bulkhead chặn số concurrent call trước; circuit breaker tránh tiếp tục tiêu tốn tài nguyên cho dependency đang thất bại.

### 3.4. Retry sai có thể đánh thủng mọi vách ngăn

Một client retry 3 lần ngay khi gặp `503`; gateway retry thêm 3; service gọi partner retry tiếp 3. Một request ban đầu có thể tạo lượng work lớn theo các tầng, gây **retry amplification**.

Bulkhead cần kết hợp **deadline chung, bounded attempts, exponential backoff với jitter, idempotency** và giới hạn tổng chi phí retry. Không tự hạ quota khi lỗi chỉ để retry nhiều hơn.

## 4. Threat model và ranh giới tài nguyên

Một nền tảng nhiều tenant dùng public API, worker và DB.

```mermaid
flowchart LR
    C["Client/tenant chưa tin cậy"] --> E["Ingress: pre-auth quota"]
    E --> ID["Authn / identity verification"]
    ID --> T{"Verified tenant + action + cost class"}
    T -->|"Payment"| BP["Payment bulkhead"]
    T -->|"Reports"| BR["Report bulkhead"]
    T -->|"Support/admin"| BA["Support bulkhead có identity riêng"]
    BP --> DP[("Payment DB pool / budget")]
    BR --> DR[("Reporting DB/read replica / budget")]
    BA --> DA[("Control/IAM budget")]
    DP --> EV["Outbox / settlement worker"]
    DR --> RW["Report workers / bounded queue"]
    BA --> AUD[("Audit / authorization")]
    E -. "Rejected overload" .-> REJ["429 / 503 + retry policy"]
```

Sơ đồ minh họa **các miền tài nguyên logic**. Không mặc định read replica, IAM, audit hoặc DB nằm trên phần cứng riêng; điều đó phải được kiểm tra trong topology triển khai.

### 4.1. Assets có thể bị chiếm

- Thread/task slots, event-loop time, CPU time và memory.
- HTTP outbound sockets, file descriptors và ephemeral ports.
- DB connection pool, transaction slots, locks, IOPS và WAL bandwidth.
- Message queue length, consumer leases, retries và dead-letter storage.
- Cache connections, KMS requests, authorization service/QPS và audit sinks.
- GPU/CPU cho tác vụ nặng, object storage bandwidth, egress bandwidth.
- Admin/control-plane capacity để vận hành khi hệ thống sự cố.

### 4.2. Người gây tải có thể là ai?

- Attacker gửi request rất rẻ để tạo **work nặng hơn** ở backend.
- Tenant hợp pháp chạy batch export đồng thời quá lớn.
- Một partner chậm hoặc trả dữ liệu lớn bất thường.
- Worker có bug xử lý lặp, fan-out không giới hạn.
- Operator chạy migration, report, reindex hoặc truy vấn SQL tốn tài nguyên.
- Health/probe/metrics endpoint tạo query nặng khi áp lực tăng.
- Một request có auth hợp lệ nhưng dữ liệu khiến parser/regex/serialization sử dụng nhiều CPU.
- Một retry policy tự tạo ra traffic nhiều hơn nhu cầu người dùng.

**Đừng coi request đến từ network nội bộ, workload mTLS hay role admin là không thể gây quá tải.**

### 4.3. Ranh giới bảo mật và ranh giới hiệu năng không luôn trùng nhau

Tách hai thread pool có thể chặn head-of-line blocking, nhưng nếu chúng dùng chung một DB role owner và cùng DB transaction limit thì không bảo đảm tenant isolation.

Ngược lại, tách VPC/namespace có thể giảm một số network paths nhưng không ngăn một tenant sử dụng hết **quota API của partner** được chia sẻ cho toàn công ty.

Phải vẽ cả:

1. **Trust boundary:** principal nào có quyền gọi gì?
2. **Resource boundary:** các lời gọi đi vào pool/queue/dependency nào?
3. **Failure boundary:** lỗi ở đâu có thể lan sang đâu?
4. **Authority boundary:** ai có quyền thay quota, tăng concurrency, vô hiệu hóa admission hoặc mở emergency bypass?

## 5. Các kiểu bulkhead isolation

### 5.1. Isolation theo workload class

- **Latency-sensitive:** login, checkout, payment status, xác thực quyền.
- **Throughput/batch:** export report, đồng bộ dữ liệu, analytics, cleanup.
- **Admin/control:** rollback, scale, revoke token, cấu hình sự cố.
- **Security-critical:** policy evaluation, key/certificate service, audit có tính bắt buộc.
- **Background maintenance:** indexing, compaction, backup verification.

Có thể dành minimum capacity cho luồng quan trọng, giới hạn batch và cho phép capacity dư được chia sẻ **khi chính sách và hành vi hồi phục an toàn đã rõ**.

### 5.2. Isolation theo tenant

Tenant A không được chiếm tất cả worker để tenant B bị mất dịch vụ.

Các chính sách thường cần:

- Global cap cho toàn cụm.
- Per-tenant concurrent cap hoặc weighted fair scheduling.
- Per-tenant queue budget, request size và tổng work cost.
- Quota công việc tốn kém theo tháng/ngày khi phù hợp.
- Bảo vệ các tenant có business SLO riêng nếu hợp đồng yêu cầu.
- Hạn chế người dùng có thể khai tenant ID tùy ý để lấy quota mới.

**Tenant identity phải đến từ authentication/authorization authority**, không tin `X-Tenant-Id` do client tự đặt. Với request chưa xác thực, sử dụng **pre-auth/global/edge budgets**; đừng để người lạ tạo hàng triệu tenant keys để trốn quota.

### 5.3. Isolation theo dependency

Một service gọi ba dependency:

```text
Payment API
  ├── Fraud score service: pool F (slow/unreliable)
  ├── Ledger database: pool L (critical)
  └── Notification provider: pool N (best-effort)
```

Nếu notification provider chậm, nó không được giữ hết pool dành cho ledger. Có thể dùng riêng HTTP connection pools, semaphores, queues và retry budgets theo dependency.

### 5.4. Isolation theo execution context

- Thread pool riêng cho blocking SDK.
- Event loop không được bị chặn bởi CPU-heavy synchronous code.
- Process/container giới hạn CPU/memory cho tác vụ parser/ETL nặng.
- Node pool riêng khi workload có tác động tài nguyên khó chia sẻ.
- Job type/queue riêng cho tác vụ kéo dài.
- Database role/pool riêng để giới hạn số transaction đồng thời.

**Semaphore trong application không cô lập CPU thực tế** nếu một task chặn event loop hoặc process khác không dùng semaphore. Phải áp bulkhead tại **nơi thực sự tiêu thụ tài nguyên**.

### 5.5. Isolation vật lý và logic

| Mức cô lập | Ví dụ | Ưu điểm | Điểm cần xem |
|---|---|---|---|
| Logical semaphore | 16 `partner-X` calls | Dễ triển khai, ít overhead | Shared process/CPU/network vẫn chung |
| Dedicated connection pool | DB pool cho report | Chặn report lấy hết connections thanh toán | DB server CPU/IOPS vẫn có thể chung |
| Dedicated worker queue | Queue export riêng | Lịch xử lý rõ, bounded backlog | Broker storage/control plane có thể chung |
| Dedicated process/pod | Report pods riêng | CPU/memory cgroup rõ | Node/persistent storage chung |
| Dedicated node pool | Compute loại báo cáo | Giảm node contention | Cluster DNS/API/network vẫn chung |
| Dedicated service/cluster | Payment và analytics tách | Fault domain rõ | Cost/complexity và shared dependencies |
| Separate region/failover | Cô lập một số sự cố hạ tầng | Phạm vi phục hồi rộng hơn | Data consistency, traffic routing, disaster recovery |

Không có lựa chọn “tách càng nhiều càng tốt” cho mọi công ty. Isolation phải đi cùng **cost, operational load, SLO và threat model**.

## 6. Admission control: từ chối sớm và có lý do

Bulkhead hiệu quả không chỉ **chặn khi tất cả tài nguyên đã dùng hết**; nó quyết định sớm một yêu cầu có được đưa vào hàng chờ hay không.

### 6.1. Mô hình ba giới hạn

Với một khoang `reports`:

```text
MAX_ACTIVE = 12
MAX_WAITING = 24
WAIT_DEADLINE = 100 ms
EXECUTION_DEADLINE = 15 s
```

- Tối đa 12 tác vụ được thực thi đồng thời.
- Tối đa 24 tác vụ đã được nhận vào hàng chờ (bounded admission).
- Khi không có slot trong 100 ms, request bị từ chối theo contract; không chờ vô hạn.
- Khi chạy quá 15 giây, hệ thống yêu cầu hủy công việc và thực hiện cleanup theo protocol.

Các con số **chỉ là minh họa**. Số liệu production cần được xác định bằng đo đạc khả năng xử lý và giới hạn dependency.

### 6.2. Vì sao semaphore một mình chưa đủ?

```python
# PHẢN VÍ DỤ: số coroutine chờ có thể tăng vô hạn.
semaphore = asyncio.Semaphore(10)

async def export_report(job):
    async with semaphore:
        return await generate(job)
```

Nếu 100.000 requests được nhận và tạo 100.000 coroutine trước khi vào semaphore, chỉ 10 coroutine thực thi phần `generate`, nhưng **còn 99.990 coroutine chờ**, mỗi coroutine tiêu thụ memory, connection/request context và timeout resources.

Cần hạn mức **đã nhận vào hệ thống** (active + pending) ở upstream; bounded queue hoặc admission counter chặn trước khi tạo work đắt đỏ. Semaphore là một phần, không phải toàn bộ giải pháp.

### 6.3. Chặn đúng lúc và đúng chủ thể

Quy trình một API chịu tải:

1. Tại edge: giới hạn kết nối, size, request rate và CPU cho pre-auth để không bị DDoS trước identity.
2. Xác thực caller bằng nguồn đúng; authorization service cũng phải có quota/tài nguyên bảo vệ.
3. Xác định tenant/action/cost class từ dữ kiện đáng tin.
4. Kiểm tra per-tenant/global admission budget và workload bulkhead.
5. Chỉ tạo expensive work/queue job khi slot/admission phù hợp.
6. Áp execution deadline và scope nghiệp vụ.
7. Nếu quá tải: trả response được tài liệu hóa, **không tạo side effect chưa được phép**.
8. Giải phóng slot **kể cả khi exception/cancellation/timeout**, kiểm tra không rò rỉ permit.

### 6.4. Phân biệt reject và accept-deferred

Một API có thể:

- **Reject trước khi nhận job:** không enqueue, có thể trả HTTP 429/503 cùng retry guidance phù hợp.
- **Accept vào durable queue:** chỉ trả `202 Accepted` sau khi job đã được ghi bền vững đúng contract và có cách theo dõi outcome.
- **Đang xử lý / timeout:** không được khẳng định job đã thất bại nếu side effect có thể đã commit; trả operation ID và cho phép query status/reconcile.

Đây là vấn đề **business integrity**. Overload handler trả `503` sau khi đã gửi lệnh chuyển tiền là lỗi thiết kế nếu client retry làm phát lệnh thêm.

## 7. Backpressure, load shedding và phản hồi lỗi

### 7.1. Backpressure

Backpressure làm upstream giảm tốc hoặc chờ trong một giới hạn hữu hạn. Ví dụ:

- Consumer tạm giảm tốc pull từ broker khi DB pool đầy.
- Gateway trả `429` cho caller vượt quota tenant.
- Service trả `503` cho tình trạng năng lực dùng chung bị cạn, có `Retry-After` phù hợp.
- gRPC service trả mã lỗi overload/retryable theo contract của API; không giả định mọi mã lỗi đều được retry an toàn.
- Batch scheduler trì hoãn report khi payment latency SLO có nguy cơ.

### 7.2. HTTP 429 và 503

| Tình huống | Response thường cân nhắc | Cần chú ý |
|---|---|---|
| Caller/tenant vượt quota được xác định | `429 Too Many Requests` | Không để spoof tenant để lấy quota khác |
| Server capacity hết / dependency overload | `503 Service Unavailable` | Retry-After, backoff, global retry budget |
| Hệ thống đã nhận job bền vững | `202 Accepted` nếu API định nghĩa như vậy | Cần job ID/outcome/status, không nói job đã thành công |
| Idempotent duplicate job đã hoàn tất | Trả prior outcome/ACK theo contract | Không thực hiện lại side effect |
| Timeout sau external operation | `unknown/pending` theo hợp đồng | Reconcile, không retry mù |
| Authentication/authorization bị lỗi | Lỗi xác thực/quyền hoặc service unavailable theo trường hợp | **Không** chuyển thành PERMIT vì quá tải |

Không nên dùng phản hồi để tiết lộ **resource/tenant tồn tại** hay chi tiết cấu trúc hạ tầng cho caller không có quyền. Retry advice phải có giới hạn; gửi mọi client "retry ngay" chỉ tạo thác lũ.

### 7.3. Load shedding theo ưu tiên

Khi sắp quá tải:

1. Ngừng nhận batch không khẩn cấp trước, hoặc giảm concurrency của nó.
2. Duy trì **năng lực tối thiểu** cho luồng khách hàng và tác vụ vận hành an toàn.
3. Từ chối công việc mới trước khi dùng hết heap, file descriptors hoặc DB connections.
4. Không để mọi tính năng low-priority bị starvation **vô hạn**; nếu có bảo đảm về xử lý phải đặt quota hoặc fair scheduling.
5. Không làm mất các job đã nhận, nhất là job có giao dịch/dữ liệu nhạy cảm.

**Ưu tiên cao không đồng nghĩa có thể dùng toàn bộ tài nguyên:** một lỗi trong payment path cũng cần hard cap để không làm cạn toàn bộ authn/control-plane capacity.

## 8. Isolation theo security domain và least privilege

Bulkhead thường được xem là kỹ thuật reliability nhưng **authority boundary** rất quan trọng.

### 8.1. Không tin nhãn do client gửi

Phản ví dụ:

```http
POST /export
X-Tenant-Id: premium-tenant
X-Priority: critical
X-Admin-Task: true
```

Nếu scheduler dùng trực tiếp các header này để chọn high-priority pool, attacker có thể được phục vụ bằng tài nguyên dành cho thanh toán hoặc quản trị.

**Đúng hướng:** quyết định tenant, plan, role, action và độ ưu tiên từ session/workload identity đã xác thực và policy. Cost class có thể dựa trên endpoint/khối lượng dự kiến, nhưng không để client tự nâng hạng.

### 8.2. Tách tài nguyên của control plane

Trong sự cố, operator cần khả năng:

- Đọc metrics/log đã được bảo vệ.
- Thay quota hoặc mở circuit breaker có kiểm soát.
- Rollback release và sửa dependency.
- Revoke credential bị chiếm.
- Điều phối phục hồi/backlog.

Nếu control plane chia chung toàn bộ worker và DB pool với report batch, nó có thể **mất khả năng can thiệp đúng lúc**. Dành một quota/phân vùng nhỏ nhưng đủ, đồng thời bảo vệ bằng identity, JIT/approval và audit. Không tạo một **admin backdoor không quota và không authorization**.

### 8.3. Authentication/authorization là dependency cần bảo vệ

Khi IdP/PDP/cache quyền bị quá tải:

- Pre-auth traffic cần được giới hạn trước khi làm cạn verifier.
- Có pool/capacity phù hợp cho authentication và policy decisions.
- Một luồng report chậm không được cướp hết kết nối tới policy service.
- **Không có verdict PERMIT hoặc dữ kiện đủ mới → không thực hiện action nhạy cảm.**
- Cache quyền chỉ có thể dùng theo **hợp đồng validity/revoke rõ**, không tự kéo TTL vì IdP/PDP outage.
- Audit bắt buộc phải có đường bền vững; nếu không ghi được, không báo kết quả thành công sai.

### 8.4. Bulkhead cũng giới hạn blast radius khi service bị chiếm

Nếu một report worker bị RCE, resource limits và network policies có thể giảm CPU/memory/connection và quyền truy cập của nó. Nhưng bulkhead **không thay** sandbox, seccomp, IAM, DB grants, filesystem isolation, egress policy và secret isolation.

Một worker bị chiếm mà có root credential DB vẫn có thể sửa dữ liệu của mọi tenant dù chỉ chạy một process.

## 9. Kích thước bulkhead: từ tải thực tế tới budget

### 9.1. Little's Law ở trạng thái ổn định

Với hệ thống tương đối ổn định:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số request/job trung bình đang ở trong hệ thống/phạm vi được đo.
- \(\lambda\): throughput trung bình hoàn thành (operations/second).
- \(W\): thời gian trung bình request/job nằm trong hệ thống đó (seconds).

Ví dụ `payments` phục vụ 120 RPS, thời gian xử lý trung bình 80 ms:

\[
L \approx 120 \times 0.08 = 9.6
\]

Số gần 10 chỉ là **ước lượng concurrency trung bình**, không phải đề xuất hard limit 10. Cần thêm headroom cho burst, p95/p99, lỗi dependency, queueing và giới hạn downstream. Nếu W tăng đột biến từ 0,08 lên 2 giây mà arrival rate không giảm, L lý thuyết tăng lên khoảng 240 — đó là lúc **bulkhead chặn sự phình to** thay vì để hệ thống tự tích nợ.

### 9.2. Không dùng average để bỏ qua tail latency

Capacity selection cần đo:

- Arrival rate theo từng lớp tác vụ và tenant.
- Latency distribution: p50, p95, p99, max khi load tăng.
- Số connection DB/sockets/worker đang được giữ.
- CPU/memory/GC, queue wait và backlog.
- Dependency QPS/concurrency quotas; error rate và retry pattern.
- Throughput khi degraded, khả năng autoscale và thời gian scale-out.
- SLO latency/availability của luồng quan trọng và burn rate.

Một bulkhead nhỏ quá dẫn tới false rejects; lớn quá khiến downstream/host cạn tài nguyên. **Điểm làm việc an toàn phải đo bằng load tests**, không chọn từ một bảng cấu hình chung.

### 9.3. Công thức budget minh họa

Giả sử một pod có 24 connection DB mà mọi request cần đúng một connection trong phần critical section. Có thể phân chia:

```text
DB pool available = 24
Payment reservations = 12
Customer reads       = 6
Reports              = 3
Maintenance/recovery = 2
Safety headroom      = 1
TOTAL                = 24
```

Các con số chỉ để thảo luận. Nếu service giữ **nhiều hơn một connection cùng lúc**, ước tính trên sai. Nếu nhiều pods cùng có pool 24 vào DB server chỉ hỗ trợ 80, tổng connection số pod × pool có thể vượt ngân sách DB. Cần tính **từ downstream quota trở lên**.

### 9.4. Global + tenant budget

Một tenant quota 5 concurrent jobs có thể phù hợp, nhưng với 1.000 tenants thì tổng theoretical concurrency là 5.000. Nếu backend chỉ chịu được 100 jobs, bắt buộc có **global budget** và cách chia fair.

Một mô hình:

```text
global_active <= 60
tenant_active[verified_tenant] <= 4
batch_active <= 12
payment_active <= 24
global_waiting <= 100
each_tenant_waiting <= 10
```

Đây là bất biến **đồng thời**, không phải chọn một trong các điều kiện. Thiết kế hierarchical admission phải chú ý **thứ tự acquire**, tránh giữ global slot trong khi chờ tenant slot và gây head-of-line blocking. Có thể dùng scheduler trung tâm hoặc atomic admission theo tenant/category; không chỉ xếp nhiều semaphore tùy ý rồi tin là công bằng.

### 9.5. Capacity reservation và work stealing

Một số hệ thống cho phép batch mượn capacity payment khi rảnh. Chính sách phải trả lời:

- Mượn có thể bị **thu hồi** khi payment traffic tăng không?
- Nếu batch đã giữ DB lock hoặc CPU non-preemptible, capacity có trả kịp không?
- Có starvation hoặc retry storm khi giành lại tài nguyên không?
- Khi failover, capacity/priority policy có nhất quán giữa các pods/region không?

Một **minimum dedicated capacity** an toàn cho luồng quan trọng thường dễ chứng minh hơn "mọi resource đều chia sẻ, chỉ ưu tiên payment khi khẩn cấp".

## 10. Queue và worker: giới hạn cả active lẫn waiting

Một queue dài có thể làm hệ thống trông vẫn sẵn sàng vì API trả `202`, nhưng thời gian hoàn thành job kéo dài hàng giờ, retention tăng và tốn broker/storage.

```mermaid
flowchart LR
    P["Producer có authn và scope"] --> A{"Admission: quota + size + TTL?"}
    A -- "Quá tải" --> R["Reject / delay, không ghi job"]
    A -- "Được nhận" --> Q[("Durable queue: bounded budget")]
    Q --> S["Per-tenant/job scheduler"]
    S --> WA["Worker pool A: payments"]
    S --> WB["Worker pool B: reports"]
    WA --> DA[("Payment authority / DB")]
    WB --> DB[("Read/report store")]
    WA --> I[("Inbox/idempotency")]
    WB --> O[("Job outcome/status")]
```

### 10.1. Giới hạn queue

- **Count limit**: số message/job chờ tối đa.
- **Byte limit**: tránh 1 message cực lớn chiếm bằng hàng nghìn message nhỏ.
- **Age limit**: job quá hạn không âm thầm được xử lý sau khi grant hết hiệu lực.
- **Per-tenant limit**: noisy tenant không chiếm toàn bộ broker.
- **Inflight/lease limit**: bao nhiêu consumer đang sở hữu job.
- **Retry/DLQ budget**: lỗi lặp không làm DLQ và storage tăng không giới hạn.

Hành vi khi đầy có thể là từ chối, lên lịch lại hoặc đưa job vào một trạng thái **durable deferred** đã thiết kế. Không lặng lẽ drop job đã được ACK là nhận.

### 10.2. Một queue chung nhiều loại job gây head-of-line blocking

Nếu queue FIFO chứa 10.000 report jobs phía trước 3 payment settlement jobs, dù payment worker có slot, nó có thể không nhận được event cần thiết. Tách queue/partition/consumer group theo **class hoặc fairness** phù hợp, nhưng phải tính fault domain của broker chung.

### 10.3. Poison message

Một message lỗi liên tục có thể chiếm mọi worker bằng retry:

- Xác minh schema/sender/action và giới hạn size.
- Phân loại lỗi transient với lỗi permanent.
- Retry bounded, exponential backoff và jitter.
- DLQ/quarantine có quyền riêng, không có "replay without policy" endpoint.
- Không giảm yêu cầu chữ ký/authorization khi message đã vào DLQ.
- Có visibility/lease timeout đủ phù hợp với thời gian thực thi, tránh duplicate processing.

### 10.4. Idempotency bảo vệ integrity khi quá tải

Một API trả timeout trong khi job đã enqueue có thể khiến client gửi lại. Cần **idempotency key theo actor/tenant/operation**, durable inbox/unique constraint và kết quả cũ. Không dùng request trace ID mới của mỗi lần retry để chống duplicate business effect.

## 11. Connection pool và dependency isolation

### 11.1. Không để "report chậm" chiếm mọi DB connection

Một thiết kế:

- Payment API có pool/role riêng với hard max và query/transaction timeout phù hợp.
- Report API có pool/role read-only, concurrency thấp; cân nhắc read replica nếu hợp threat model.
- Admin/maintenance có budget riêng và quyền JIT.
- DB server có mức giới hạn tổng; capacity per node/pod/region được cộng dồn.
- Không giữ DB connection trong khi chờ một external HTTP call nếu không cần.

**Tách client pools chưa chắc tách DB CPU/locks/IO**. Một report query vẫn có thể lock contention hoặc dùng hết IOPS. Cần query governance, statement timeout, index và dữ liệu/replica partition khi phù hợp.

### 11.2. HTTP outbound clients

Một partner chậm có thể làm cạn outbound connections:

- Dedicated client pool hoặc concurrency cap per partner.
- Connection timeout, response/read timeout và tổng deadline.
- Circuit breaker và bounded retries theo partner.
- Giới hạn response body/streaming để chống memory exhaustion.
- Bảo vệ TLS certificate/hostname verification; **không dùng `verify=False` khi timeout**.
- Credential partner riêng, không dùng admin fallback.

### 11.3. KMS/identity/audit cũng có quota

Một endpoint có thể cần Verify JWT, đọc policy, ký token, ghi audit. Nếu batch export gọi KMS hàng triệu lần và cùng quota với authn cho checkout, luồng bảo mật có thể mất khả dụng. Cần **tài nguyên kiểm soát rõ cho các security-critical dependencies**, quan sát rate limits và cơ chế fallback được phê duyệt, không bỏ xác minh.

### 11.4. Chặn fan-out không giới hạn

Một request `export_all` fan-out tới 1.000 downstream RPC có thể chiếm hàng nghìn socket dù inbound concurrency = 1. Bulkhead phải đếm **chi phí ở từng tầng**:

```text
inbound requests -> N workflows -> N*M RPC -> N*M*K DB tasks
```

Dùng fan-out budgets và async scheduling có cap, phối hợp deadline chung, hoặc một scheduler biết work-cost thay vì chỉ đếm request đầu vào.

## 12. Fail-secure và graceful degradation

Availability không có nghĩa luôn trả kết quả thành công. Khi tài nguyên thiếu, hệ thống có thể **cắt giảm phần không thiết yếu** trong khi bảo toàn tính đúng đắn.

| Tình huống | Nên cân nhắc | Không được làm |
|---|---|---|
| Report pool đầy | 429/503, defer job theo contract | Dùng payment worker/admin pool vô hạn |
| Notifications chậm | Trì hoãn gửi từ outbox, giám sát backlog | Làm chậm payment commit khi không có yêu cầu |
| PDP/IdP quá tải | Dành capacity, từ chối thao tác thiếu quyền | `try/except: allow()` |
| Audit bắt buộc lỗi | Durable audit outbox hoặc từ chối commit | Ghi dữ liệu nhạy cảm không có audit rồi báo success |
| Payment partner timeout | Trạng thái UNKNOWN, reconciliation/idempotency | Gửi lại chuyển tiền không có business key |
| DB pool không đủ | Bounded wait và fail/defer | Mở DB owner connection không giới hạn |
| Redis/cache lỗi | Fallback có scope nếu authority còn tin | Chấp nhận PERMIT stale vô hạn |
| Service mesh mTLS lỗi | Từ chối kênh không xác minh | Hạ cấp sang plaintext |
| Control plane outage | Last-known-good hợp lệ trong hạn theo policy | Tự mở quyền/port để "cứu" traffic |
| Region outage | Failover đã đánh giá consistency/data scope | Đưa dữ liệu nhạy cảm qua region bất kỳ ngoài chính sách |

### 12.1. Chú ý side effect sau reject

Giả sử API có deadline 1 giây, nhưng backend vẫn chạy 2 giây rồi ghi DB. Client nhận timeout và retry, dẫn tới hai bản ghi.

Bulkhead chỉ quản lý **quyền dùng tài nguyên**, không tự bảo đảm operation đã bị hủy **trước commit**. Cần idempotency, transaction conditions, cancellation/cooperative cleanup và cơ chế query status khi outcome chưa rõ.

### 12.2. Không có "emergency unlimited" thường trực

Operator có thể cần tăng capacity khi incident, nhưng thay đổi quota phải qua **quy trình có quyền, TTL, audit, rate/capacity bounds và rollback**. Một flag `DISABLE_LIMITS=true` có thể biến một nguồn tấn công thành quyền dùng toàn bộ hệ thống nếu bị lộ.

### 12.3. Ưu tiên không phải quyền

Request có authenticated user và role `premium` có thể được nhận vào queue ưu tiên nếu hợp đồng cho phép, nhưng không được **bỏ object-level authorization** để đẩy nhanh xử lý. Nhãn `critical` do client tự gửi không tạo quyền truy cập control-plane bulkhead.

## 13. Thiết kế theo SLO và blast radius

Một bulkhead được xem là đạt mục tiêu khi:

- Tải tăng trong **report** không đẩy p99 latency của **payment** vượt SLO đã định ở mức tải đã kiểm thử.
- Tải xấu của tenant A không lấy hết capacity đã bảo vệ cho tenant B.
- Request bị overload được từ chối sớm, có error semantics rõ; hệ thống không OOM/queue tăng vô hạn.
- Admin/control-plane còn đủ tài nguyên để quan sát, revoke và phục hồi.
- Cache/PDP/audit có capacity tương ứng với các request thực được phép.
- Không có unauthorized side effects sau reject/timeout.
- Metrics chỉ ra rõ khoang nào bị giới hạn và khoang nào vẫn khỏe.

### 13.1. Định nghĩa tiêu chí định lượng

Ví dụ minh họa cho load test:

```text
Given:
  payment baseline = 150 RPS
  report load rises from 5 to 500 RPS
  one report dependency slows from 100 ms to 10 seconds
Expect:
  report rejected/deferred rate increases according to its quota
  payment p99 latency remains within tested payment SLO
  payment error rate does not spike because of report saturation
  report queue count/bytes stay bounded
  payment DB connection headroom remains above a tested safety floor
  audit/authorization calls are never silently skipped
  rejected and expired requests create no unauthorized business side effects
```

**Đây là mục tiêu test, không phải số liệu đã đo.** SLO, traffic và headroom thực phải lấy từ workload và hệ thống mục tiêu.

### 13.2. Đừng chỉ đo trung bình

Hãy theo dõi p95/p99 latency, queue wait p99, active/waiting/available slots, utilization, reject rate, deadline exceeded, cancellation cleanup time, worker leak, DB pool wait, CPU/GC, per-tenant fairness và recovery time.

Một hệ thống có average latency đẹp nhưng p99 của payment tăng 100 lần khi report chạy không đạt mục tiêu bulkhead.

### 13.3. Bảo vệ hệ thống giám sát

Metrics, tracing, audit và health-check cũng dùng tài nguyên. Đừng làm metrics endpoint chạy full DB aggregation mỗi 2 giây khi DB đang quá tải. Phân biệt **liveness** (process còn sống) và **readiness** (được phép nhận traffic hiện tại), không để probe tự tạo feedback loop làm Pod restart liên tục.

## 14. Mô hình triển khai theo lớp: không có một vách ngăn duy nhất

```mermaid
flowchart TD
    EDGE["Edge rate / connection / request-size limit"] --> AUTH["Authenticated identity + authorization"]
    AUTH --> GLOB["Global ingress admission"]
    GLOB --> CLASS{"Verified work class"}
    CLASS --> PAY["Payment: active/wait caps"]
    CLASS --> REP["Reports: active/wait caps"]
    CLASS --> CTRL["Admin/control: bounded reserve"]
    PAY --> PDB[("Payment DB budget + scoped role")]
    REP --> RDB[("Read/report budget + scoped role")]
    CTRL --> CP[("Policy/ops budget + JIT IAM")]
    PAY --> PEXT["Partner calls: own cap + timeout"]
    REP --> Q[("Bounded report queue")]
    Q --> RW["Report worker pool"]
    PEXT --> AUD["Audit/outbox/reconciliation"]
    RW --> AUD
```

### 14.1. Tầng edge

Giới hạn connection, request size, CPU cho parser, per-IP/account budget và các nguồn đã biết. **Không phải mọi rate limit đều nên đếm IP**: NAT có thể gộp nhiều user hợp pháp, attacker có thể đổi IP. Pre-auth protections cần được kết hợp với identity-based quotas sau xác minh.

### 14.2. Tầng service

Dùng bulkhead theo workload class với active+pending cap, wait/execution timeout, bounded retry. Không giữ slot quá lâu nếu chờ resource không thuộc critical section, nhưng cũng không giải phóng sớm trước khi work thật đã hoàn thành.

### 14.3. Tầng database/dependency

Separate client pools và quotas cho DB, KMS, payment partner. DB-side monitoring và budget cần chứng minh một report query không thể dùng hết CPU/IO/locks của payment.

### 14.4. Tầng worker/queue

Dùng bounded durable queues, consumer groups, lease, idempotency và DLQ có quota. Một job có thể chạy qua hàng phút; các deadlines và cancellation semantics khác HTTP request ngắn.

### 14.5. Tầng hạ tầng

CPU/memory requests/limits, resource quotas, deployment/node placement, PodDisruptionBudget khi phù hợp, autoscaling, topology và failure domain. **Những cơ chế này bổ sung nhau**; có giới hạn Pod không thay admission/DB budget hoặc policy ở API.

**Cần nhớ:** Một request chấp nhận ở ingress có thể fan-out sang nhiều tầng. Mỗi tầng phải có admission và budget thích hợp; tổng công việc **không được tăng không giới hạn** do retries/fan-out.

## 15. Python `asyncio`: bounded bulkhead có active và waiting cap

Ví dụ sau diễn tả **một bulkhead trong một process**. Mục tiêu học thuật là chứng minh:

- Tối đa `active_limit` coroutine đang dùng resource trong khoang.
- Tối đa `active_limit + waiting_limit` caller đã **được nhận vào bulkhead**.
- Caller ngoài capacity bị từ chối ngay; caller đang chờ có deadline riêng.
- Nếu operation chậm quá, coroutine nhận yêu cầu hủy theo hợp đồng `asyncio`.
- Exception hoặc cancellation không làm **rò permit**.
- Không coi lỗi bulkhead là một PERMIT về authentication/authorization.

Đây không phải một reverse proxy hoàn chỉnh. Ngoài đời, cần giới hạn connections/request creation ở **ingress trước bulkhead**, bởi coroutine Python chỉ bắt đầu được kiểm soát **sau khi request đã vào process**.

### 15.1. Cài đặt bằng thư viện chuẩn

```python
import asyncio
from dataclasses import dataclass
from typing import Awaitable, Callable, TypeVar


T = TypeVar("T")


class BulkheadRejected(Exception):
    """Admission bị từ chối: không được tạo business side effect."""


class BulkheadWaitTimeout(BulkheadRejected):
    """Đã được nhận vào hàng chờ nhưng không lấy được slot đúng hạn."""


class BulkheadExecutionTimeout(Exception):
    """Tác vụ vượt execution deadline, outcome cần phân loại rõ."""


@dataclass(frozen=True)
class BulkheadSettings:
    name: str
    active_limit: int
    waiting_limit: int
    wait_timeout_seconds: float
    execution_timeout_seconds: float


class AsyncBulkhead:
    def __init__(self, settings: BulkheadSettings):
        if (
            not settings.name
            or settings.active_limit < 1
            or settings.waiting_limit < 0
            or settings.wait_timeout_seconds <= 0
            or settings.execution_timeout_seconds <= 0
        ):
            raise ValueError("Invalid bulkhead settings")
        self.settings = settings
        self._semaphore = asyncio.BoundedSemaphore(
            settings.active_limit
        )
        self._state_lock = asyncio.Lock()
        self._admitted = 0  # active + waiting, protected by lock
        self._active = 0

    async def snapshot(self) -> tuple[int, int, int]:
        async with self._state_lock:
            pending = self._admitted - self._active
            return self._active, pending, self._admitted

    async def run(
        self, operation: Callable[[], Awaitable[T]]
    ) -> T:
        # Không gọi operation() trước khi nhận được slot.
        # Bước này chỉ cap work admitted vào bulkhead này.
        async with self._state_lock:
            maximum = (
                self.settings.active_limit
                + self.settings.waiting_limit
            )
            if self._admitted >= maximum:
                raise BulkheadRejected(
                    f"{self.settings.name}: admission full"
                )
            self._admitted += 1

        acquired = False
        try:
            try:
                await asyncio.wait_for(
                    self._semaphore.acquire(),
                    timeout=self.settings.wait_timeout_seconds,
                )
                acquired = True
            except TimeoutError as exc:
                raise BulkheadWaitTimeout(
                    f"{self.settings.name}: wait deadline"
                ) from exc

            async with self._state_lock:
                self._active += 1

            try:
                # wait_for yêu cầu hủy coroutine khi timeout;
                # một operation không hợp tác hủy có thể trả muộn.
                return await asyncio.wait_for(
                    operation(),
                    timeout=self.settings.execution_timeout_seconds,
                )
            except TimeoutError as exc:
                raise BulkheadExecutionTimeout(
                    f"{self.settings.name}: execution deadline"
                ) from exc
            finally:
                async with self._state_lock:
                    self._active -= 1
        finally:
            if acquired:
                self._semaphore.release()
            async with self._state_lock:
                self._admitted -= 1
```

**Yêu cầu nền tảng:** Ví dụ sử dụng API `asyncio` và kiểu Python hiện đại, thích hợp khi chạy trên Python 3.11+ theo giả định của ví dụ. Nó chưa có policy priority, rate limiting, job durability, distributed capacity hay quyền truy cập đa tenant. Ở production, sử dụng implementation/library được kiểm chứng phù hợp framework và concurrency model.

### 15.2. Cách sử dụng tại một service

```python
report_bulkhead = AsyncBulkhead(
    BulkheadSettings(
        name="report-generation",
        active_limit=4,
        waiting_limit=8,
        wait_timeout_seconds=0.1,
        execution_timeout_seconds=8.0,
    )
)

payment_bulkhead = AsyncBulkhead(
    BulkheadSettings(
        name="payment-read",
        active_limit=12,
        waiting_limit=8,
        wait_timeout_seconds=0.05,
        execution_timeout_seconds=1.0,
    )
)


async def get_report(
    verified_actor,
    report_id: str,
    *,
    authorize_report_read,
    generate_report,
):
    # Authentication đã ở adapter; authorization theo object.
    await authorize_report_read(verified_actor, report_id)

    async def work():
        # Chỉ phần thực sự đắt đỏ nằm trong bulkhead.
        # Khi cần bảo vệ TOCTOU, quyền/resource phải được
        # kiểm tra tại data boundary và thời điểm thực thi.
        return await generate_report(
            tenant_id=verified_actor.tenant_id,
            report_id=report_id,
        )

    return await report_bulkhead.run(work)


# Adapter web sẽ ánh xạ BulkheadRejected/BulkheadWaitTimeout
# sang overload response phù hợp, không tự báo job đã thành công.
```

Ví dụ này không tự chứng minh authorization luôn còn hiệu lực giữa lúc kiểm tra và lúc work bắt đầu. Một API có yêu cầu revoke chặt cần **recheck quyền bên trong operation**, hoặc thiết kế cấp một capability ngắn hạn có policy rõ và điều kiện ở data service.

### 15.3. Chú ý thứ tự tài nguyên

Nếu `authorize_report_read()` đắt hoặc phải gọi PDP qua network, một attacker có thể gây overload **trước khi vào report bulkhead**. Cần thêm **pre-auth/authn/authz budgets** ở những lớp đó. Không đặt toàn bộ quota sau một bước có CPU/IO không giới hạn.

Ngược lại, nếu giữ slot report khi chờ PDP nhiều giây, có thể lãng phí capacity cần cho work. Tùy topology, dùng **bulkhead riêng cho policy dependency** và **report generation dependency**, kèm deadline chung. Mỗi hop phải được xác minh đúng quyền.

### 15.4. Invariants của ví dụ

| Invariant | Cơ chế |
|---|---|
| Active không vượt `active_limit` | `BoundedSemaphore` |
| Active + pending không vượt tổng limit | `_admitted` dưới `asyncio.Lock` |
| Không enqueue/chạy work trước admission | `operation()` chỉ gọi sau `acquire()` |
| Đợi slot có thời hạn | `wait_for` quanh semaphore |
| Thực thi có deadline | `wait_for` quanh coroutine |
| Exception/cancellation không rò slot | `finally` release và giảm counters |
| Các khoang không tranh cùng một semaphore | Tạo `AsyncBulkhead` riêng từng class |
| Không có nhánh overload → admin privilege | Overload ném exception rõ |
| Không có permission ngầm | Authorization vẫn ngoài bulkhead và tại resource |

### 15.5. Giới hạn không được bỏ qua

1. **Giới hạn chỉ trong một process.** Có 20 replicas, mỗi replica max 4 có thể tạo tới 80 active jobs. Nếu DB chỉ chịu 30, cần quota tổng hoặc downstream controls.
2. **Không cap số TCP connections đến app.** Cần ingress/server accept/backlog/request body caps.
3. **Không cap CPU-blocking code** chạy trực tiếp trong event loop. Cần process/thread isolation hoặc nonblocking SDK thật.
4. **Cancellation là hợp tác.** Coroutine có thể bỏ qua `CancelledError`, thread/process blocking có thể tiếp tục. Slot không được coi là đã giải phóng tài nguyên thật nếu work vẫn chạy.
5. **Không phải FIFO/fair scheduler.** Semaphore không cho per-tenant fairness hay ưu tiên được chứng minh.
6. **Không bảo vệ bên ngoài critical section.** Nếu `generate_report` tạo background tasks rồi trả ngay, bulkhead sẽ release slot trong khi work vẫn chiếm tài nguyên.
7. **Một slot không đồng nghĩa một DB connection.** Nếu work fan-out sang 10 RPC và giữ 5 DB connections, phải có downstream budgets.
8. **Timeout không đồng nghĩa rollback.** External side effect có thể đã commit trước khi bị hủy.
9. **Không có metric emission/audit trong ví dụ.** Cần instruments theo runtime và scope.
10. **Không có graceful shutdown/draining.** Production phải có cách chờ in-flight, hủy có kiểm soát và không làm mất durable work.

## 16. Unit test cho bulkhead: overload, timeout, cancellation

Ví dụ test sau dùng `asyncio.run` và các `asyncio.Event` từ thư viện chuẩn. Các hàm `test_...` có thể chuyển vào test runner của dự án; không giả định đã chạy trong môi trường người học.

### 16.1. Khi full phải từ chối, không chạy operation mới

```python
async def scenario_rejects_when_active_full():
    bulkhead = AsyncBulkhead(
        BulkheadSettings("test", 1, 0, 0.1, 5.0)
    )
    entered = asyncio.Event()
    release = asyncio.Event()
    started_unauthorized = False

    async def long_work():
        entered.set()
        await release.wait()
        return "done"

    async def should_not_start():
        nonlocal started_unauthorized
        started_unauthorized = True
        return "not allowed to run"

    first = asyncio.create_task(bulkhead.run(long_work))
    await entered.wait()
    try:
        await bulkhead.run(should_not_start)
        assert False, "Over capacity but accepted"
    except BulkheadRejected:
        pass
    assert started_unauthorized is False
    release.set()
    assert await first == "done"
    assert await bulkhead.snapshot() == (0, 0, 0)


def test_rejects_without_side_effect():
    asyncio.run(scenario_rejects_when_active_full())
```

### 16.2. Bounded waiting và deadline chờ

```python
async def scenario_waiter_times_out_without_leaking_slot():
    bulkhead = AsyncBulkhead(
        BulkheadSettings("test", 1, 1, 0.01, 5.0)
    )
    entered = asyncio.Event()
    release = asyncio.Event()
    started_waiter = False

    async def long_work():
        entered.set()
        await release.wait()

    async def waiting_work():
        nonlocal started_waiter
        started_waiter = True

    first = asyncio.create_task(bulkhead.run(long_work))
    await entered.wait()
    try:
        await bulkhead.run(waiting_work)
        assert False, "Waiter unexpectedly got a slot"
    except BulkheadWaitTimeout:
        pass
    assert started_waiter is False
    active, pending, admitted = await bulkhead.snapshot()
    assert (active, pending, admitted) == (1, 0, 1)
    release.set()
    await first
    assert await bulkhead.snapshot() == (0, 0, 0)


def test_wait_deadline_and_cleanup():
    asyncio.run(scenario_waiter_times_out_without_leaking_slot())
```

### 16.3. Timeout execution và hủy coroutine

```python
async def scenario_execution_timeout_cleans_up():
    bulkhead = AsyncBulkhead(
        BulkheadSettings("test", 1, 0, 0.1, 0.01)
    )

    async def never_complete():
        await asyncio.Event().wait()

    try:
        await bulkhead.run(never_complete)
        assert False, "Execution timeout did not trigger"
    except BulkheadExecutionTimeout:
        pass
    assert await bulkhead.snapshot() == (0, 0, 0)


def test_execution_deadline_cleanup():
    asyncio.run(scenario_execution_timeout_cleans_up())
```

**Cảnh báo:** Test này chứng minh một coroutine **hợp tác hủy** giải phóng slot. Nó không chứng minh một HTTP request gửi tới partner đã rollback, hoặc một database thread blocking đã dừng thật. Các trường hợp đó cần integration test kèm idempotency/reconciliation và đo tài nguyên OS/DB.

### 16.4. Một khoang bị nghẽn không chặn khoang khác

```python
async def scenario_reports_cannot_block_payments():
    reports = AsyncBulkhead(
        BulkheadSettings("reports", 1, 0, 0.1, 5.0)
    )
    payments = AsyncBulkhead(
        BulkheadSettings("payments", 1, 0, 0.1, 1.0)
    )
    started = asyncio.Event()
    release = asyncio.Event()

    async def busy_report():
        started.set()
        await release.wait()
        return "report done"

    async def payment_read():
        return "payment ok"

    report_task = asyncio.create_task(reports.run(busy_report))
    await started.wait()
    assert await payments.run(payment_read) == "payment ok"
    try:
        await reports.run(busy_report)
        assert False, "Reports should be full"
    except BulkheadRejected:
        pass

    release.set()
    assert await report_task == "report done"
    assert await reports.snapshot() == (0, 0, 0)
    assert await payments.snapshot() == (0, 0, 0)


def test_workload_bulkheads_are_separate():
    asyncio.run(scenario_reports_cannot_block_payments())
```

### 16.5. Cancellation không làm rò permit

```python
async def scenario_cancelled_holder_releases_slot():
    bulkhead = AsyncBulkhead(
        BulkheadSettings("test", 1, 0, 0.1, 5.0)
    )
    started = asyncio.Event()

    async def waiting_operation():
        started.set()
        await asyncio.Event().wait()

    task = asyncio.create_task(bulkhead.run(waiting_operation))
    await started.wait()
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    assert await bulkhead.snapshot() == (0, 0, 0)

    async def next_operation():
        return "ok"

    assert await bulkhead.run(next_operation) == "ok"


def test_cancellation_does_not_leak_slot():
    asyncio.run(scenario_cancelled_holder_releases_slot())
```

### 16.6. Test concurrent peak không vượt giới hạn

```python
async def scenario_parallel_tasks_respect_limit():
    bulkhead = AsyncBulkhead(
        BulkheadSettings("test", 2, 20, 1.0, 1.0)
    )
    active = 0
    peak = 0

    async def work():
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0.001)
            return "ok"
        finally:
            active -= 1

    results = await asyncio.gather(
        *(bulkhead.run(work) for _ in range(12))
    )
    assert results == ["ok"] * 12
    assert 1 <= peak <= 2
    assert await bulkhead.snapshot() == (0, 0, 0)


def test_concurrency_limit_and_cleanup():
    asyncio.run(scenario_parallel_tasks_respect_limit())
```

### 16.7. Kiểm thử sau khi ghép API thật

Unit tests không đủ nếu:

- Framework đã tạo hàng nghìn request tasks trước entrypoint.
- Một blocking SDK/CPU loop không hợp tác cancellation.
- Per-Pod limits cộng lại vượt downstream quota.
- Một tenant dùng nhiều identities để vượt quota.
- Work được tạo ngầm dưới dạng tasks/threads ngoài `run()`.
- Một request quá tải bị trả lỗi **sau** khi enqueue một lệnh tài chính.
- Audit/PDP/KMS có cùng pool và bị nghẽn dưới một lớp khác.
- Retry từ client/gateway làm arrival rate tăng nhiều lần.

Cần **integration/load/fault injection tests** tại các điểm tiêu thụ tài nguyên thật.

## 17. Kubernetes: resource isolation bổ sung cho application bulkhead

**Lưu ý:** Kubernetes cung cấp cơ chế giới hạn resource và scheduling; **không tự thay** per-tenant concurrency, object authorization hoặc HTTP admission.

### 17.1. ResourceQuota cho namespace xử lý report

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: report-resource-budget
  namespace: reports
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    limits.cpu: "16"
    limits.memory: 32Gi
    pods: "20"
```

Quy tắc trên minh họa quota tổng tài nguyên được khai báo trong namespace `reports`, không có nghĩa một tenant bị cap ở 20 requests hoặc một report query không thể cạn DB CPU. Để quota có hiệu lực, workload phải cấu hình resource requests/limits phù hợp, quota policy/namespace boundary được kiểm soát và các component controller hoạt động đúng.

### 17.2. Một Deployment có requests/limits

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-api
  namespace: reports
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-api
  template:
    metadata:
      labels:
        app: report-api
    spec:
      containers:
        - name: report-api
          image: registry.example.test/report-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
```

Đây là **manifest minh họa**, digest là placeholder, không phải artifact có thật. Khi triển khai cần image đã ký/xác minh, service account/IAM, probes, Pod security, NetworkPolicy, HPA/VPA, PodDisruptionBudget và quota hệ thống phù hợp. Một limit CPU có thể gây **throttling** và làm tăng latency; memory limit có thể dẫn tới **OOMKill**. Không đặt chúng mà không load test.

### 17.3. Tách node pool có đủ không?

Dedicated node pool có thể giảm cạnh tranh CPU/memory giữa report và payment. Nhưng vẫn cần:

- Broker, database, DNS, cache, control plane và network là shared dependencies?
- Pod scheduling có thực sự giữ report trên node pool đã định không?
- Autoscaling có tạo ra tổng DB connections vượt quota không?
- Report Pod có IAM/DB role/secret riêng hay dùng chung credential payment?
- Khi node outage, workloads có bị dồn về node pool payment, phá resource boundary không?
- Ingress/gateway có vẫn nhận unbounded report requests dù report nodes chết không?

### 17.4. Autoscaling có thể khuếch đại tải downstream

Nếu mỗi replica có pool 20 DB connections, từ 4 lên 20 replicas có thể tăng nhu cầu lên 400 connections dù DB capacity không đổi. Autoscaling cần **global downstream budget**, load shedding và control loop ổn định để tránh **đẩy sự cố sang tầng dưới**.

### 17.5. Trường hợp task cần nhiều CPU

Việc tách queue + worker process với CPU/memory limit có thể phù hợp hơn một asyncio semaphore trong process web server. Chọn **vách ngăn theo loại tài nguyên gây nghẽn**, không theo công nghệ đang dùng.

## 18. Bulkhead nhiều tenant: fairness, quota và chống giả mạo identity

### 18.1. Thiết kế quota hai tầng

Một ví dụ logic:

```text
Global paid-work capacity:
  active <= 100
  pending <= 200

Per-verified-tenant:
  active <= 5
  pending <= 10

Within a tenant:
  payments active <= 3
  exports active <= 2
  support operations have separate protected allocation
```

Mọi giới hạn phải được thực thi bởi **một scheduler/admission authority có đủ thông tin**, hoặc nhiều tầng được thiết kế không gây deadlock/head-of-line blocking. Không cứ xếp bốn semaphore rồi xem như atomic global fairness.

### 18.2. Weighted fair scheduling

Nếu tenant premium được phân bổ trọng số cao hơn, policy có thể chia tài nguyên theo các **weight đã được xác minh**, nhưng cần minimum service bảo vệ tenant khác. Một tenant có 1.000 requests không được dùng 1.000 weights chỉ bằng cách tạo 1.000 user accounts.

### 18.3. Unauthenticated traffic không được chiếm quota của tenant khác

- Tiền xác thực: giới hạn global/edge IP/connection/size, không dùng tenant ID tự khai làm namespace quyền.
- Sau xác thực: áp quota theo tenant/workload identity đã xác minh.
- Khi tạo work: kiểm tra action/resource tenant, không chỉ tên tenant.
- Với delegation/support: tenant và priority dựa trên grant/policy thật, không dựa vào `X-Act-As`.

### 18.4. Tài nguyên “khó định lượng”

Một report tải 1000 bảng phức tạp khác một report nhỏ. Nếu cùng tính 1 slot thì fairness giả. Có thể dùng **cost-based admission** theo bytes/query plan/estimated compute, bounded fan-out và điều chỉnh dựa trên telemetry. Cost estimate do client gửi phải được chuẩn hóa và kiểm tra, tránh attacker tự khai `cost=1`.

### 18.5. Tránh unbounded per-tenant state

Nếu ứng dụng tự tạo `Semaphore` trong dictionary cho **mỗi tenant ID do request gửi**, attacker có thể tạo vô số entries dù không chạy công việc. Cần identity đã xác minh, hard cap số tenant states active, cleanup/TTL, quota global và admission trước khi cấp phát tài nguyên theo tenant.

## 19. Failure cascade và cách bulkhead chặn lan truyền

Một chuỗi thường gặp:

```mermaid
flowchart LR
    S["Partner chậm"] --> H["RPC giữ connection lâu"]
    H --> C["Payment workers bị chiếm"]
    C --> Q["Queue + upstream retries tăng"]
    Q --> CPU["CPU/memory/socket/DB cạn"]
    CPU --> AUTH["Login/admin/health bị chậm"]
    AUTH --> O["Khó phục hồi, blast radius tăng"]
    B["Dedicated dependency cap + timeout + circuit breaker"] -. "Chặn" .-> H
    L["Admission + bounded queue + retry budget"] -. "Chặn" .-> Q
    R["Reserved control plane / security capacity"] -. "Bảo vệ" .-> AUTH
```

Bulkhead có thể chặn một số cạnh, nhưng mỗi điểm vẫn cần tính toán độ sâu queue và side effects khi timeout.

### 19.1. Failure của dependency chung

Một khoang `reports` chỉ có 8 concurrent RPC nhưng giữ mỗi RPC 100 MB heap trong 30 giây; khi server chỉ có 512 MB, 8 slots vẫn có thể gây OOM. Concurrency count phải được xác định bằng **resource footprint** của work. Một job có memory cost thay đổi cần budget theo bytes/cost hoặc process-level limit.

### 19.2. Priority inversion

Một high-priority request có thể phải đợi một low-priority task đang giữ DB lock. Tách thread pool chưa đủ; xem transaction length, lock ordering, query budgets và các lock/resource dùng chung. Không giải quyết bằng cách cấp superuser database cho high-priority service.

### 19.3. Starvation và fairness

Nếu luôn ưu tiên payment tuyệt đối, report/export có thể **không bao giờ được xử lý** khi hệ thống bận. Nếu báo cáo có SLA, cần minimum capacity, work scheduling theo tuổi job, giới hạn priority và policy thỏa hiệp có kiểm thử.

### 19.4. Region failover

Khi region A lỗi, chuyển traffic sang B có thể **gấp đôi tải của B**. B phải có admission limits, quota global/region và failover plan. Nếu không đủ capacity, ưu tiên bảo toàn công việc quan trọng, defer/từ chối có kiểm soát. Không tự mở RLS/authorization hoặc chuyển dữ liệu nhạy cảm qua region chưa được cấp phép để "cứu" throughput.

## 20. Operational controls: cấu hình và quyền thay đổi vách ngăn

### 20.1. Ai được sửa quota?

Một quota có thể là control plane policy. Nếu mọi workload tự sửa `max_active` hoặc caller gửi `X-Set-Limit: 100000`, vách ngăn có thể bị phá.

- Quota config có source of truth và approval phù hợp.
- Runtime đọc policy theo version/expiry, không tin header client.
- IAM phân biệt xem metrics, đề xuất quota và duyệt/áp quota.
- Thay quota có audit, mục đích, TTL, rollback và change limits.
- Khôi phục sự cố không dùng một default `unlimited` khi config mất.
- Tránh rollback về bản quota yếu đã bị thu hồi.

### 20.2. Kích thước pool có thể là security-sensitive

Một thay đổi `report_worker_count: 2 -> 200` không chỉ là performance tuning; nó có thể làm payment DB bị chiếm, tăng mức truy cập dữ liệu hoặc giúp một tenant đẩy workload nặng. Đưa các thay đổi **vượt một ngưỡng rủi ro** vào review/security architecture decision.

### 20.3. Phiên bản cấu hình và fail-secure

Nếu không tải được quota:

- Giữ last-known-good chỉ trong giới hạn thời hạn, issuer và scope được phép.
- Hoặc dùng **fallback cứng bảo thủ** đã xác minh, không phải `None=unbounded`.
- Nếu không xác minh được identity của workload hoặc config authority, không tự nhận admin privilege.
- Ghi metrics/cảnh báo configuration drift và policy mismatch.
- Không chấp nhận bundle quota cũ có revision bị rollback nếu có policy chống rollback.

### 20.4. Audit capacity phải phù hợp

Một hệ thống tạo 10.000 overload rejects/giây có thể spam audit sink. Không nên log raw payload cho mọi reject hoặc làm nghẽn toàn bộ audit của giao dịch thành công. Có thể aggregate metrics rejects nhưng giữ audit bắt buộc cho hành động nhạy cảm theo policy; tách **operational telemetry** khỏi **security audit obligations**.

## 21. Ma trận kiểm thử bulkhead BI01–BI40

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| BI01 | Request bình thường trong limit của payment | Được thực thi và giữ policy/authz |
| BI02 | Report active đạt max | Request report tiếp theo không chiếm payment slot |
| BI03 | Report waiting đạt max | Admission từ chối ngay, không tạo work tốn kém |
| BI04 | Wait quá deadline | Request bị từ chối/timeout theo contract, không rò slot |
| BI05 | Operation thực thi quá deadline | Cancellation/cleanup theo policy, resource tracking đúng |
| BI06 | Coroutine bị cancel ở giữa work | Permit/counter được giải phóng |
| BI07 | Handler ném exception | Permit/counter được giải phóng |
| BI08 | Task không hợp tác cancel | Giới hạn tài nguyên thực không bị giải phóng sớm giả tạo |
| BI09 | 100 request đồng thời vào active_limit=2 | Peak active không vượt 2 trong một process |
| BI10 | Hai Pod cùng cấu hình active=10 | Tổng downstream connections được kiểm soát |
| BI11 | Scaling replicas 2→20 | Global DB/partner quota vẫn đúng |
| BI12 | Tenant A gây burst báo cáo | Tenant B/payment p99 vẫn trong mục tiêu kiểm thử |
| BI13 | Client tự khai `X-Tenant-Id` premium | Không nâng quota theo header chưa xác thực |
| BI14 | Client tự khai `X-Priority: admin` | Không đi vào protected admin bulkhead |
| BI15 | Anonymous flood vào authn trước phân loại | Pre-auth limits bảo vệ IdP/PDP |
| BI16 | Verified tenant đổi user IDs liên tục | Không vượt tenant-level budget |
| BI17 | Hàng triệu tenant IDs giả | Không tạo unbounded per-tenant semaphore state |
| BI18 | Một report fan-out 1.000 RPC | Downstream per-hop fan-out budget ngăn quá tải |
| BI19 | Outbound partner chậm 10 s | Partner bulkhead giới hạn, unrelated dependencies vẫn khỏe |
| BI20 | Circuit breaker mở khi lỗi partner | Không retry bão; có trạng thái lỗi nghiệp vụ đúng |
| BI21 | Client+gateway+service cùng retry | Tổng attempt không tăng không kiểm soát |
| BI22 | DB pool cho report hết slot | Payment DB reserved budget không bị cướp |
| BI23 | Report dùng lock/IOPS trên DB chung | Phát hiện shared-failure point, kiểm soát query budget |
| BI24 | Report queue đủ count nhưng full bytes | Không vượt byte budget/retention |
| BI25 | Worker gặp poison message | Bounded retry + DLQ, không chiếm mọi worker |
| BI26 | Broker redelivery sau mất ACK | Idempotency/inbox ngăn duplicate side effect |
| BI27 | API timeout sau khi job đã commit | Không nói job thất bại chắc chắn; retry an toàn |
| BI28 | Payment partner timeout sau chuyển tiền | Status unknown/reconcile, không gọi lại mù |
| BI29 | PDP/IdP quá tải | Không có `allow-on-error`, authz vẫn bảo vệ |
| BI30 | Audit sink mandatory không khả dụng | Không công bố success sai/không bỏ audit obligation |
| BI31 | KMS/certificate dependency chậm | Không tắt TLS verification hoặc dùng shared admin key |
| BI32 | Application cache/bulkhead config mất | Conservative fallback; không chọn unlimited |
| BI33 | Quota policy revision rollback | Không hồi sinh unlimited configuration trái policy |
| BI34 | Admin path cần revoke khi report overload | Còn capacity điều khiển đã bảo vệ và có authn/SoD |
| BI35 | High-priority request phải chờ DB lock dài | Phát hiện priority inversion, giới hạn critical section |
| BI36 | Workload priority thấp bị đói kéo dài | Fair/minimum budget theo SLO, không starvation vô hạn |
| BI37 | Region A down, failover sang B | Global/region admission, data residency và integrity đúng |
| BI38 | K8s report Pod bị OOMKill | Payment/service khác trong fault domain phù hợp tiếp tục |
| BI39 | HTTP trả 503/429 cho request bị reject | Không có DB/queue/external side effect trái phép |
| BI40 | Rollback/rolling deploy thay pool/quota | Không mở lối bypass, không leak permit hoặc stale policy |

### 21.1. Cách kiểm tra fault containment thực tế

Một bài load test bulkhead nên đo **hai nhóm song song**:

- **Nguồn lỗi:** mức độ report overload, dependency slowdown, reject rate, queue depth, retry count và sử dụng tài nguyên.
- **Chức năng được bảo vệ:** p95/p99 payment, error rate, available DB connections, authn/PDP latency, khả năng admin revoke, integrity của các transactions.

Nếu report trả 503 nhưng payment cũng bị timeout, bulkhead **chưa chặn được sự cố ở tầng shared dependency**.

### 21.2. Bằng chứng side effect

Đối với rejected, timed-out hoặc cancelled request, kiểm tra:

1. DB có ghi record mới không, version/counter có đổi không?
2. Outbox có phát event nhạy cảm trước khi admission thành công không?
3. Queue đã ACK durable job chưa? Nếu có, response phải phù hợp.
4. Partner sandbox có nhận lệnh thanh toán không?
5. Policy/grant có bị bỏ qua dưới overload không?
6. Audit có giữ actor, tenant, action, outcome không?
7. Slot/connection/threads có được trả sau cleanup không?
8. Ở các Pod/region khác, backlog hoặc quota có bị vượt do retry/failover không?

### 21.3. Mẫu kết quả kiểm thử

```text
TEST_ID: BI12
ENVIRONMENT: staging isolation test, dữ liệu tổng hợp
FAULT: tenant-A phát 500 RPS report, downstream latency 10 s
BASELINE: payment 120 RPS, payment p99 < 400 ms (mục tiêu test)
BULKHEAD: reports active=8, pending=16, wait=100 ms
EXPECTED:
  - report active không vượt 8 trên instance được đo
  - report pending không vượt 16 trên instance được đo
  - payment p99 và error rate đáp ứng SLO giả định
  - payment DB/IdP/Audit có reserve capacity
  - rejected report không enqueue side effect trái phép
OBSERVED: <điền sau khi chạy>
EVIDENCE: <metrics, trace, DB/outbox diff, policy/audit log>
RESULT: <PASS/FAIL>
OWNER: <người thực hiện>
```

Các ngưỡng trong mẫu là **giả định**, không phải chứng cứ test đã chạy. Không ghi `PASS` trước khi có kết quả, không chạy fault injection gây gián đoạn production ngoài phạm vi được ủy quyền.

## 22. Case study: báo cáo gây nghẽn hệ thống thanh toán

### 22.1. Bối cảnh

Một SaaS multi-tenant có:

- API thanh toán `POST /payments` và `GET /payments/{id}`.
- API báo cáo `POST /reports/export`, hỗ trợ CSV lớn.
- Support/admin console để revoke account, điều chỉnh quota và xử lý incident.
- PostgreSQL primary, một read replica, Redis, message broker và payment provider.
- 10 replicas của API monolith; mỗi replica dùng thread pool 100, DB pool 50.
- Worker report và settlement chung consumer group, queue FIFO.
- Retry ở gateway, application và partner adapter.
- Tenant ID lấy từ request header `X-Tenant`, request priority lấy từ `X-Priority`.
- Khi PDP chậm, helper authorization tạm `allow` để "giữ checkout".
- Không có hạn queue bytes, retry budgets và dedicated admin capacity.

### 22.2. Sự cố giả định

1. Tenant A khởi chạy 2.000 report exports, mỗi job cần truy vấn khoảng 60 giây.
2. Reports chiếm tất cả DB connections và thread slots của monolith.
3. Payment requests bắt đầu timeout; clients retry đồng loạt.
4. Gateway retry làm số request thực tăng nhiều lần.
5. Broker queue đầy report jobs; settlement events nằm phía sau.
6. Admin console không thể đăng nhập để giảm quota.
7. PDP timeout khiến một nhánh logic bỏ authorization.
8. Khi payment provider trả timeout không rõ trạng thái, service retry và tạo nguy cơ gửi trùng.

Đây là **tình huống mô phỏng**, không phải báo cáo sự cố từ hệ thống thật. Các số liệu chỉ dùng để minh họa tác động lan truyền khi thiếu giới hạn tài nguyên.

### 22.3. Root-cause analysis

| Thành phần | Thiết kế cũ | Tác động | Phương án |
|---|---|---|---|
| Ingress | Không có global/pre-auth budget | Request flood cạn tài nguyên trước authn | Pre-auth caps, identity-based quotas |
| Tenant quota | Lấy tenant từ header | Có thể đổi quota namespace | Verified tenant identity, global + tenant budgets |
| Workload worker | Reports/payment chung pool | Head-of-line blocking, starvation | Separate pools/queues |
| DB connections | Mỗi replica pool 50 không tính tổng | Tổng request quá DB capacity | Per-class/cluster DB budget |
| Report queries | Không có query/row/byte budget | CPU/IOPS và lock contention | Resource limits, index, replica hoặc isolation |
| Partner retries | Nhiều tầng retry ngay | Retry storm và duplicate risk | Retry budget, backoff/jitter, idempotency |
| PDP outage | Allow-on-timeout | Security fail-open | Reserved policy capacity, fail-secure |
| Admin | Chia toàn bộ năng lực với batch | Không thể revoke/khắc phục | Protected control-plane capacity |
| Broker FIFO | Report jobs đi trước settlement | Payment event chậm | Separate queue/fair scheduler |
| No bounded backlog | Hàng đợi tăng vô hạn | Memory/storage và latency tăng | Bounded count/bytes/age |
| Side effect | Timeout bị coi là failed | Retry có thể nhân đôi transfer | Durable operation status, outbox/reconciliation |
| Monitoring | Chỉ đo average latency | Không thấy tail của payment | p99, queue wait, DB reserve, rejection |

### 22.4. Kiến trúc sau cải tiến

```mermaid
flowchart LR
    EXT["Clients / tenants"] --> EDGE["Edge: connection/rate/size caps"]
    EDGE --> ID["Authn + PDP có protected budget"]
    ID --> ADM{"Verified tenant/action/cost class"}
    ADM --> PAY["Payment bulkhead: dedicated capacity"]
    ADM --> REP["Report bulkhead: bounded admission"]
    ADM --> OPS["Support/admin: JIT protected reserve"]
    PAY --> PDB[("Payment DB/transaction budget")]
    REP --> RDB[("Report read pool / query budget")]
    REP --> RQ[("Bounded export queue")]
    RQ --> RW["Report worker node pool"]
    PAY --> OUT[("Transactional outbox / settlement queue")]
    OUT --> SW["Settlement worker + partner quota"]
    SW --> PARTNER["Payment provider, idempotency key"]
    OPS --> CTRL[("Secure control plane / audit")]
    PDB --> AUD[("Mandatory audit")]
    RDB --> MET["Metrics / queue / latency"]
    CTRL --> MET
```

### 22.5. Kế hoạch cải tiến có thể triển khai

1. **Inventory** tất cả nguồn tài nguyên chung: thread, CPU, DB connections, locks, KMS/PDP, broker, provider quotas, memory và network.
2. **Đặt security invariants:** overload không tạo unauthorized PERMIT; không ghi payment trước durable authority; không retry double payment.
3. **Classify workloads:** payment, report, support/control, authn/security, maintenance; kiểm tra queue/fan-out.
4. **Bảo vệ edge/pre-auth:** connection, size, request-rate và expensive parser budgets.
5. **Bỏ tenant/priority do header tự khai:** dùng authenticated identity, grants và policy.
6. **Tạo bounded admission** theo global + tenant + class; định nghĩa overload responses.
7. **Tách report work** thành queue/consumer/node/DB budget riêng, hạn chế SQL/query cost.
8. **Tách settlement flow** với durable outbox, inbox/idempotency và external partner retry budget.
9. **Giới hạn per-replica và toàn cụm**, tính downstream capacity khi autoscale/failover.
10. **Thêm timeout/circuit breaker/retries** cho từng dependency, tránh retry amplification.
11. **Dành control-plane/security capacity**, nhưng giữ authz/approval/audit/JIT không bị bypass.
12. **Fault injection** theo BI01–BI40, đo p99 payment, rejected report, DB pool usage và side effects.
13. **Canary + progressive rollout** với SLO alerts và rollback config có version.
14. **Runbook** cho bulkhead saturation, DB overload, queue backlog, region failover, incident audit.

### 22.6. Đánh đổi chính

- **Isolation cứng** giảm blast radius nhưng một pool có thể rảnh khi pool khác đầy, gây underutilization.
- **Shared capacity mượn linh hoạt** cải thiện utilization nhưng cần có cách reclaim/đảm bảo headroom.
- **Quota quá thấp** làm tăng rejects và giảm throughput hợp pháp; quota quá cao gây saturation.
- **Tách cluster/nodes** tăng chi phí vận hành và complexity, vẫn có dependency chung.
- **Strong consistency quota global** có chi phí network/availability; eventual counters dễ vượt tạm thời dưới multi-region.
- **Strict fail secure** có thể làm một số tính năng tạm không dùng được khi policy backend lỗi, nhưng tránh biến outage thành quyền truy cập trái phép.

## 23. Architecture Decision Record (ADR) mẫu

> **ADR-SEC-AVAIL-006 — Bulkhead isolation cho API, jobs và dependencies**
>
> **Bối cảnh:** SaaS nhiều tenant dùng chung API workers, DB pool, message broker, outbound partner connections và control-plane capacity. Report jobs dài có thể chiếm tài nguyên thanh toán, gây retry storm và admin outage.
>
> **Mục tiêu:** Một tenant/workload/dependency chậm không được làm mất SLO các luồng quan trọng ngoài fault budget đã định; overload phải bị chặn **trước work đắt đỏ**, không gây unauthorized side effects hoặc bỏ xác thực/phân quyền.
>
> **Phương án:** (A) Shared pools + autoscaling, không có hard cap; (B) Per-workload semaphore đơn lẻ; (C) Layered global/tenant/class admission, bounded active+pending, dedicated downstream budgets và failure-aware retries; (D) Tách hạ tầng hoàn toàn cho tất cả workload.
>
> **Quyết định:** Chọn C làm nền; dùng D chọn lọc cho fault domains quan trọng khi cost/SLO chứng minh cần. Report/export và settlement có queues, worker/DB budgets riêng. Security/ops control plane có capacity tối thiểu bảo vệ và IAM/JIT policy.
>
> **Trust boundaries:** Edge cap pre-auth, sau đó dựa trên verified tenant/action/priority; workload identities và DB/partner credentials riêng. Không tin quota claims do client gửi, không có emergency unlimited hoặc admin fallback vô điều kiện.
>
> **Admission:** Định nghĩa concurrency, waiting count/bytes, wait deadline, execution deadline, total retry budget, downstream fan-out và cách phản hồi quá tải. HTTP/async jobs có idempotency/outcome contract.
>
> **Failure:** Report saturation → reject/defer reports, không chiếm payment budget; dependency chậm → bounded concurrency + timeout/circuit breaker; PDP/KMS/audit lỗi → fail secure theo policy; timeout của external side effect → unknown/reconciliation, không retry mù.
>
> **Capacity:** Sizing theo throughput, latency distribution, connection/resource footprint, downstream global quota và traffic khi region failover. Không chỉ dùng per-replica limit và không giả định autoscale giải quyết mọi vấn đề.
>
> **Đánh đổi:** Thêm quản lý quota, phân loại tải, queue fairness, partitioning, metrics và operational complexity; có nguy cơ underutilization của pool dành riêng nhưng đổi lấy fault containment.
>
> **Bằng chứng:** Test BI01–BI40, tải report gây saturation, p99 payment, reject/side-effect behavior, cancellation cleanup, queue/backlog, DB locks, partner failure, authz dependencies, multi-region và rollback.
>
> **Rủi ro còn lại:** Shared database CPU/locks, broker/control plane failure, unbounded client/network fan-out, quota misconfiguration, priority inversion, high-cardinality per-tenant state, slow cancellation, global budget drift. Có owner và lịch review.

## 24. Checklist trước khi triển khai

- [ ] Đã vẽ sơ đồ **trust boundary, resource boundary, failure boundary và authority boundary** cho tất cả luồng quan trọng.
- [ ] Đã inventory CPU, memory, threads, tasks, sockets, DB connections/locks, queues, KMS/PDP, audit và partner quotas.
- [ ] Đã phân loại latency-sensitive, batch, background, support/admin, security-critical và maintenance workloads.
- [ ] Có **global budget** và per-tenant/per-class quotas; không chỉ per-pod semaphore.
- [ ] Tenant/priority/workload identity được xác minh, không tin header `X-Tenant`, `X-Priority` tự khai.
- [ ] Edge/pre-auth có giới hạn request rate, size, connection và parsing cost trước dependency đắt đỏ.
- [ ] Mỗi bulkhead có giới hạn active **và** pending; queue count/bytes/age được chặn.
- [ ] Wait timeout và execution timeout có contract rõ, không chờ hoặc chạy vô hạn.
- [ ] Exception, cancellation và shutdown giải phóng permit/connection đúng thời điểm.
- [ ] Không giải phóng slot trước khi background/native thread/external work thực sự được quản lý an toàn.
- [ ] Có kiểm tra fan-out và retry amplification trên mọi hop, không chỉ inbound request.
- [ ] Có bounded retry attempts, exponential backoff với jitter và deadline chung theo từng business operation.
- [ ] Circuit breakers và timeout theo dependency, không dùng một breaker tổng làm mọi feature fail theo nhau.
- [ ] DB client pool theo workload phù hợp và tổng số connection mọi replica không vượt global DB budget.
- [ ] DB server có kiểm soát query CPU/IO/locks, không chỉ giới hạn số connection ở application.
- [ ] Queue report/settlement và consumer groups có separation/fairness; DLQ không là đường bypass.
- [ ] Work đã được ACK durable không bị drop im lặng khi saturation.
- [ ] Idempotency/inbox/outbox/reconciliation bảo vệ side effect khi timeout, retry hoặc broker redelivery.
- [ ] Protected control-plane/security capacity có identity/IAM/JIT, không là admin backdoor.
- [ ] Khi PDP/IdP/KMS/audit lỗi, không bỏ signature/TLS/authorization hay cấp PERMIT mặc định.
- [ ] Bulkhead configuration có authority, version, approval, audit và conservative fallback.
- [ ] Kubernetes requests/limits, namespace quotas, placement, readiness và scaling đã đánh giá theo fault domain.
- [ ] Autoscaling và failover không làm vượt quota của DB, partner, KMS hoặc broker.
- [ ] Có per-tenant fairness, protected headroom cho luồng quan trọng và không starvation vô hạn.
- [ ] Theo dõi p95/p99 latency, active/pending, reject rate, wait time, cleanup, dependency quotas và error budget.
- [ ] Test quá tải được quan sát **ở cả khoang lỗi và các khoang được bảo vệ**.
- [ ] Negative tests BI01–BI40 có fake headers, policy outages, cancellation, retry, queue overflow, multi-region và shared-resource contention.
- [ ] Test kiểm tra **side effects thật** ở DB, outbox, partner sandbox và audit sau 429/503/timeout.
- [ ] Có runbook để điều chỉnh/revoke quota, điều phối traffic, canary/rollback và phục hồi backlog.
- [ ] Có ADR, owner cho mỗi bulkhead, SLO/SLI, review định kỳ sau workload/architecture changes.

## 25. Bài tập thực hành

### 25.1. Bài tập 1 — Chọn vách ngăn

Một API nhận đơn hàng, xuất PDF và quét virus file. Cả ba dùng cùng 100 threads, một DB pool 40 connections. Quét virus đôi khi kéo dài 60 giây.

Hãy đề xuất:

- Pool nào cần riêng?
- Tại sao chỉ tăng threads từ 100 lên 300 chưa chắc giúp?
- Có cần process isolation cho virus scanner không?
- Đường thanh toán và authentication cần minimum reserve nào?
- Kết quả đo nào chứng minh isolation đạt mục tiêu?

### 25.2. Bài tập 2 — Sizing theo tải

Một service có 90 RPS request nhẹ với latency trung bình 120 ms và 4 RPS report jobs trung bình 8 giây. Hãy tính concurrency **trung bình lý thuyết** theo Little's Law:

```text
light average concurrency ≈ 90 * 0.12 = 10.8
report average concurrency ≈ 4 * 8 = 32
```

Giải thích vì sao 32 không phải hard limit chuẩn, và cách chọn headroom dựa trên p99, DB connections, CPU, burst, backlog và SLO. Phân tích sự khác nhau nếu report jobs bị chậm 10 lần.

### 25.3. Bài tập 3 — Bound waiting

Một service có `active_limit=8`, `waiting_limit=20`, `wait_timeout=80 ms` nhưng ingress nhận không giới hạn 100.000 HTTP connections. Giải thích vì sao vẫn có rủi ro OOM và bổ sung cơ chế pre-admission ở edge/runtime.

### 25.4. Bài tập 4 — Side effect sau timeout

Payment provider nhận lệnh, xử lý thành công, nhưng response mất. Ứng dụng trả `503` sau timeout. Hãy thiết kế một API có **operation ID, trạng thái UNKNOWN/PENDING, idempotency key và reconciliation** để client có thể retry mà không tạo chuyển tiền lần hai.

### 25.5. Bài tập 5 — Quota giả mạo

Attacker gửi `X-Tenant-Id=enterprise` và `X-Priority=emergency`. Hãy xác định nơi identity/plan/priority được xác minh và cách chặn request **trước** khi cấp tài nguyên cao cho nó.

### 25.6. Bài tập 6 — Đa region

Region A có 80% traffic, region B có 20%. Khi A lỗi, B nhận toàn bộ traffic nhưng DB/partner có quota không đổi. Đề xuất admission/failover/load shedding policy bảo vệ checkout, admin và nghĩa vụ data residency.

### 25.7. Bài tập 7 — Test outage của control plane

Khi report queue bùng nổ, admin console phải vẫn revoke được credential đã bị lộ. Xây test theo actor, endpoint, latency SLO, protected budget, PDP/audit, side effects và cách chứng minh JIT admin không trở thành backdoor.

## 26. Câu hỏi tự kiểm tra

**1. Bulkhead khác circuit breaker ở đâu?** Bulkhead giới hạn tài nguyên mà một nhóm tác vụ chiếm; circuit breaker hạn chế gọi tiếp dependency đang lỗi. Dùng cùng nhau, không thay thế nhau.

**2. Semaphore 10 có nghĩa hệ thống không bao giờ có hơn 10 request chờ?** Không. Nếu không có admission/waiting bound, số coroutine chờ semaphore có thể tăng vô hạn.

**3. Có per-tenant concurrency cap mà không có global cap được không?** Có thể nhưng thường nguy hiểm khi nhiều tenant; tổng per-tenant allocations có thể vượt global downstream capacity.

**4. Tenant ID và priority do client gửi có được dùng trực tiếp để chọn khoang không?** Không. Phải lấy từ identity và policy đã xác minh.

**5. Khi PDP timeout vì quá tải, có thể cho phép request bằng cách bỏ authorization?** Không. Lỗi dependency không tạo quyền mới; cần capacity bảo vệ hoặc fail secure theo policy.

**6. 503 có nghĩa job chắc chắn chưa được thực hiện?** Không nếu response được tạo sau khi công việc đã enqueue hoặc external side effect có thể commit. Cần contract trạng thái/idempotency.

**7. Kubernetes ResourceQuota có bảo đảm một tenant không chiếm hết DB không?** Không. Nó giới hạn một số tài nguyên Kubernetes của namespace, không tự kiểm soát request/query/DB CPU và IAM.

**8. Autoscaling đủ để xử lý overload chưa?** Không. Scale-out có độ trễ, quota downstream và shared dependencies; có thể khuếch đại tải lên DB/partner.

**9. Tách report và payment worker đã bảo vệ payment hoàn toàn chưa?** Chưa nếu vẫn dùng chung DB locks/IOPS, broker, IdP hoặc node resources; phải kiểm tra các fault boundaries thật.

**10. Vì sao không nên retry ngay sau 429/503?** Nhiều client retry đồng loạt tạo retry storm; cần backoff/jitter, retry budget và đảm bảo operation idempotent.

**11. Bulkhead có giảm blast radius của một workload bị chiếm không?** Có thể giảm tiêu thụ tài nguyên, nhưng không thay IAM, process sandbox, DB grants, secret isolation hay authorization.

**12. Đo gì để chứng minh bulkhead hiệu quả?** Không chỉ rejects của khoang bị lỗi; phải chứng minh latency/error rate và resource headroom của khoang **cần bảo vệ**, cùng side-effect integrity khi fail.

## 27. Tổng kết

Bulkhead isolation biến một hệ thống "ai đến trước thì dùng hết tài nguyên" thành hệ thống có **ngân sách tài nguyên tường minh và ranh giới ảnh hưởng có thể kiểm thử**. Một vách ngăn tốt phải có:

1. **Phạm vi đúng:** tenant, workload, dependency, control plane, trust/failure domain.
2. **Giới hạn đúng tài nguyên:** active, pending, queue bytes/age, DB/CPU/IO, fan-out và retry.
3. **Điểm admission phù hợp:** trước expensive work và dựa trên identity đã xác minh.
4. **Fail-secure behavior:** thiếu quyền, chữ ký, audit hoặc policy không trở thành PERMIT khi quá tải.
5. **Hợp đồng side effect:** reject, timeout, cancellation, durable ACK và idempotency được phân biệt.
6. **Bằng chứng:** load/fault tests chứng minh blast radius, p99 của luồng quan trọng và recovery capacity.

**Ghi nhớ:** Bulkhead không phải một semaphore đơn lẻ hay lệnh scale-out. Đó là quyết định kiến trúc để **một tenant, một tác vụ nặng, một dependency chậm hoặc một lỗi cục bộ không cướp hết tài nguyên và quyền điều khiển của toàn hệ thống**. Khi kết hợp admission có giới hạn, queue/DB budgets, isolation theo workload, backpressure, retry có kiểm soát, quyền runtime tối thiểu và fail secure, hệ thống giữ được khả năng phục vụ những thao tác quan trọng mà không đánh đổi an toàn để che giấu tình trạng quá tải.
