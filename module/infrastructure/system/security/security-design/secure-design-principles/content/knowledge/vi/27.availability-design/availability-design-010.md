# Chống abuse của chức năng tốn tài nguyên

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Nhận diện **resource-exhaustion abuse**: request hoặc job có vẻ hợp lệ nhưng tiêu thụ CPU, RAM, database connections, I/O, network, lưu trữ, hàng đợi hoặc chi phí bên thứ ba vượt ngân sách.
2. Phân biệt lưu lượng tăng hợp lệ, lỗi hiệu năng, **Denial of Service (DoS)**, **Economic Denial of Sustainability (EDoS)**, lạm dụng quyền và các thao tác bất đồng bộ bị lặp.
3. Chọn **ngân sách tài nguyên** và chính sách admission theo actor, tenant, workload, endpoint, mức độ tốn kém và trạng thái hệ thống; không dựa duy nhất vào rate limit theo IP.
4. Thiết kế **cost-aware rate limiting, quota, concurrency limits, timeouts, backpressure, fair scheduling, bounded queue, cancellation và circuit breaker** ở các ranh giới phù hợp.
5. Bảo vệ những tác vụ có fan-out hoặc độ phức tạp đầu vào khó đoán như search, report, export PDF, upload/giải nén, image processing, regex, GraphQL, bulk API và AI inference.
6. Áp dụng **authentication, function/resource authorization, least privilege, safe defaults và defense in depth** để một tài khoản hoặc workload bị chiếm không chiếm tài nguyên của mọi tenant.
7. Viết kiểm thử tải/lạm dụng có kiểm soát, xác định cách thất bại an toàn, dùng metrics để phát hiện sự cố và lập ADR/checklist trước khi triển khai.

## 1. Tình huống: một request hợp lệ làm cạn cả hệ thống

Một SaaS quản lý tài liệu nhiều tenant có chức năng:

```http
POST /api/reports/generate HTTP/1.1
Host: reports.example.invalid
Authorization: Bearer <VALID_USER_TOKEN>
Content-Type: application/json

{
  "tenantId": "tenant-A",
  "format": "pdf",
  "includeAttachments": true,
  "from": "2015-01-01",
  "to": "2026-12-03"
}
```

Handler xác thực user và kiểm quyền `report.generate`. Sau đó nó chạy truy vấn lớn, tải mọi attachment, render PDF, tạo thumbnail, ghi file vào object storage và gửi email chứa link tải. Một report bình thường mất vài giây; report trên có thể tải hàng trăm nghìn bản ghi và tạo nhiều gigabyte dữ liệu tạm.

Nếu một client gửi 50 request giống nhau, hoặc nhiều tài khoản cùng tenant khởi tạo report trùng, các tác động có thể cộng dồn:

- Hết CPU/RAM ở render workers.
- Cạn database connection pool, làm cả request đăng nhập và đọc tài liệu bị chậm.
- Đầy disk tạm, object storage và queue.
- Tăng tải egress/provider và chi phí hạ tầng.
- Auto-scaling không cứu được nếu database hoặc vendor là nút cổ chai; chi phí còn tăng.
- Tenant khác bị ảnh hưởng dù không tạo report.

**Điểm yếu không nhất thiết là thiếu xác thực**: request có thể xuất phát từ một user hợp lệ, đúng quyền, nhưng vượt **ngân sách tài nguyên hoặc ngưỡng ảnh hưởng** mà sản phẩm cho phép.

> **Nguyên tắc:** Một quyền được gọi chức năng không đồng nghĩa quyền **tiêu thụ tài nguyên vô hạn**. Hệ thống phải quyết định *ai được chạy, chạy bao nhiêu, tốn tối đa bao nhiêu, khi nào chạy, có thể hủy không, và sự cố bị giới hạn trong phạm vi nào*.

Trong thiết kế an toàn, **availability** là một mục tiêu bảo mật bên cạnh confidentiality và integrity. Chống abuse phải thực thi ở các điểm nhận tin cậy và lớp tài nguyên, không chỉ trên UI.

## 2. Abuse của chức năng tốn tài nguyên là gì?

**Resource-intensive function abuse** là việc cố ý hoặc vô ý khai thác một đường thực thi để làm tiêu hao tài nguyên vượt mức hợp lệ, phá vỡ tính sẵn sàng, công bằng hoặc ngân sách chi phí.

Đối thủ có thể là:

- Người dùng chưa đăng nhập kích hoạt endpoint công khai có phép tính tốn kém.
- Người dùng hợp lệ khai thác quota/permission quá rộng.
- Tài khoản/worker bị chiếm và gửi job liên tục.
- Bot phân tán gửi request từ nhiều IP.
- Một tenant “ồn ào” (noisy neighbor) gây thiếu tài nguyên cho tenant khác.
- Một partner/provider retry sai hoặc webhook bị replay.
- Một client bug tạo vòng lặp retry không có backoff.
- Chính ứng dụng có truy vấn/thuật toán không được giới hạn độ phức tạp.

### 2.1. Các tài nguyên có thể bị cạn

| Loại tài nguyên | Chức năng dễ tiêu thụ | Hệ quả |
| --- | --- | --- |
| **CPU** | PDF render, OCR, image resize, regex, encryption, AI inference | Worker/host bận, tăng latency |
| **RAM** | Parse file lớn, decompression, kết quả query không giới hạn | OOM, process restart, cascading failures |
| **Database** | Full scan, joins đắt, transaction dài, connection pool | Query queue, lock contention, hệ thống khác bị chậm |
| **I/O/disk** | Upload, temp file, export, archive, log | Đầy đĩa, giảm tốc độ, job lỗi |
| **Network/egress** | Bulk download, proxy fetch, gửi email/file | Nghẽn băng thông, tăng tiền egress |
| **Object storage** | Versioned objects, multipart upload, report snapshots | Chi phí và tồn dư dữ liệu |
| **Queue/worker slots** | Batch jobs, retry storms, fan-out | Job quan trọng bị đói, backlog tăng |
| **External API quota** | OCR, email, maps, payment, LLM | 429 từ provider, chi phí, quota chung bị hết |
| **Locks/threads** | Long-running handler, session giữ tài nguyên | Deadlock, exhaustion |
| **Control plane** | Tạo tài nguyên cloud, deploy/job churn | Rate limit và mất khả năng vận hành |

### 2.2. DoS, DDoS, EDoS và noisy neighbor

**DoS** là gián đoạn dịch vụ bằng cách tiêu thụ hoặc làm hỏng tài nguyên. **DDoS** đến từ nhiều nguồn; chống DDoS volumetric ở biên khác với lạm dụng một endpoint có giá CPU cao dù chỉ vài request/giây.

**EDoS** nói đến việc khiến hệ thống tăng chi phí vượt khả năng duy trì, chẳng hạn auto-scale workers để phục vụ hàng nghìn yêu cầu OCR/LLM hợp lệ về mặt cú pháp. **Noisy neighbor** là khi một tenant hoặc workload tranh tài nguyên chung và làm tenant khác chậm hoặc lỗi.

### 2.3. Tính hợp lệ không phải mức tiêu hao hợp lệ

Một request:

- Có TLS đúng.
- Có token hợp lệ.
- Có `report.generate`.
- Có tham số đúng schema.

Vẫn có thể vượt quota, vượt giới hạn complexity, dùng hết database connection pool hoặc tạo quá nhiều output. **AuthN, AuthZ, validation và resource admission là các kiểm soát bổ sung cho nhau.**

## 3. Phân tích trust boundary và đường tiêu hao tài nguyên

```mermaid
flowchart LR
    U["User / bot / compromised account"]
    EDGE["Edge / WAF<br/>basic request limits"]
    API["API Gateway<br/>AuthN + quota"]
    OWNER["Report Service<br/>AuthZ + cost budget"]
    JOB[("Job DB + durable queue")]
    WORK["Bounded workers<br/>fair scheduling"]
    DATA[("Documents DB<br/>read pool + timeouts")]
    OBJ["Object storage<br/>quota + TTL"]
    EXT["OCR / Email / LLM vendor<br/>cost/egress cap"]
    AUD[("Audit + metrics")]

    U -->|"Untrusted input"| EDGE
    EDGE --> API
    API --> OWNER
    OWNER -->|"Admit or DENY"| JOB
    JOB --> WORK
    WORK --> DATA
    WORK --> OBJ
    WORK --> EXT
    OWNER -. "Decision + estimated cost" .-> AUD
    WORK -. "Actual cost + outcome" .-> AUD
```

Mỗi cạnh có thể có một **nút cổ chai riêng**. Một gateway rate limit không bảo vệ được DB nếu một request phía sau phát sinh hàng nghìn queries hoặc gọi external API liên tục.

### 3.1. Bản đồ điểm kiểm soát

| Ranh giới | Cần kiểm | Không thể giả định |
| --- | --- | --- |
| Client → Edge | Kích thước request, giới hạn kết nối, abuse signals | IP tương đương một người dùng |
| Edge → API | AuthN, quota theo principal/tenant, payload schema | Token hợp lệ được quyền vô hạn |
| API → Job Service | Permission, resource, estimated cost, dedup, reservation | Job ID tự là grant |
| Queue → Worker | Workload identity, task type, slots, fair share | Mọi message cần được chạy ngay |
| Worker → DB | Query scope, timeout, connection pool, limit rows | Database tự ổn định dưới truy vấn vô hạn |
| Worker → Provider | Destination, quota/budget, bounded retry | Provider 429 có thể retry ngay mãi |
| Worker → Storage | Prefix, output size, temp cleanup, retention | Upload thành công nghĩa dữ liệu được lưu vĩnh viễn |

### 3.2. Tách tài nguyên điều khiển và tài nguyên công việc

Một hệ thống tốt có thể giữ **login, health checks, emergency stop, billing và cancel-job endpoints** hoạt động khi render workers đang quá tải. Nếu API và heavy workers dùng cùng thread pool/DB pool không có reservation, user có thể không hủy được job đang gây sự cố.

Các đường vận hành và cứu hộ cần **control-plane capacity riêng hoặc được ưu tiên** theo mô hình rủi ro, nhưng phải có xác thực và quota để không trở thành lối bypass.

## 4. Tập hợp các chức năng thường bị abuse

| Chức năng | Đầu vào có thể làm tăng chi phí | Biện pháp tiêu biểu |
| --- | --- | --- |
| Search/filter | Wildcard, full-text, regex, sort trên tập lớn | Cost limit, index, timeout, pagination |
| GraphQL | Depth, alias count, nested fan-out, batch requests | Depth/complexity budget + dataloader/cache |
| Report/export | Khoảng ngày rộng, attachment count, PDF pages | Cost estimation, job queue, per-tenant quota |
| Image/video processing | Pixels, frames, codec, resolution | Decode limits, sandbox, CPU/RAM/time budgets |
| File upload/unzip | Compressed/uncompressed ratio, file count | Streaming, unpack caps, antivirus, temp isolation |
| Document parser/OCR | Pages, embedded fonts/objects, recursion | Parser limits, sandbox, max processing time |
| Regex/templating | Backtracking hoặc loops không bị giới hạn | Safe regex/engine, input bounds, runtime budget |
| CSV/import/bulk API | Row count, duplicate operations, DB writes | Chunking, per-record validation, total budget |
| Authentication/email | OTP/reset/resend, password hash cost | Per-account/IP/session controls, provider quotas |
| AI/LLM inference | Input/output tokens, model tier, tool calls | Token/cost budgets, max steps, concurrency |
| External URL fetch | Redirect chain, large file, internal endpoints | SSRF controls, max bytes/time, destination policy |
| Webhook/event consumer | Redelivery, poison messages, fan-out | Dedup, DLQ, bounded retry, backpressure |
| Admin rebuild/reindex | Full dataset scan, compute cluster | Approval, maintenance windows, isolated capacity |

**Phải xét side effect gián tiếp:** một API “tạo báo cáo” trả `202 Accepted` rất nhanh nhưng tiêu hao hàng giờ CPU/DB sau đó. Chỉ đo HTTP latency sẽ không thấy lạm dụng.

## 5. Threat model: hành động ít nhưng chi phí cao

### 5.1. Kịch bản A — Low-rate, high-cost DoS

Attacker có tài khoản hợp lệ. Thay vì gửi 100.000 requests/giây, họ gửi **hai report cực nặng mỗi phút**. WAF chỉ chặn >100 requests/giây nên bỏ qua, nhưng hai report giữ toàn bộ DB pool và PDF workers.

**Bài học:** Phân loại theo chi phí nghiệp vụ, không chỉ request count.

### 5.2. Kịch bản B — Tránh quota theo IP

Botnet hoặc nhiều cloud instances phân tán request qua hàng nghìn IP. Nếu chỉ giới hạn 20 requests/IP/phút, tổng chi phí vẫn rất cao. Ngược lại, một công ty dùng NAT có hàng nghìn nhân viên sau cùng IP sẽ bị chặn sai.

**Bài học:** IP là một tín hiệu trong nhiều chiều; quota theo tenant, user, token, workload, action và global pool cần được kết hợp phù hợp.

### 5.3. Kịch bản C — Cross-tenant noisy neighbor

Tenant A có quota 100 jobs/ngày nhưng mỗi job lớn gấp 1000 lần bình thường. Tenant B không còn worker slots hay DB connections. Quota đếm số job không phản ánh nhu cầu tài nguyên.

**Bài học:** Cần cost units, concurrency budget, fair scheduler và pool isolation.

### 5.4. Kịch bản D — Retry storm

Provider OCR trả HTTP `429`. Worker retry ngay, nhân số request vì queue visibility timeout quá ngắn; provider tiếp tục 429, backlog và số attempts tăng nhanh.

**Bài học:** Retry có backoff/jitter, per-provider concurrency, retry budget, DLQ và circuit breaker; không retry 429 vô hạn.

### 5.5. Kịch bản E — Input amplification

Một file nén 5 MB giải nén thành hàng chục GB hoặc một SVG chứa đối tượng phức tạp. Kiểm kích thước upload trước khi nhận **không kiểm được kích thước hoặc CPU sau giải mã**.

**Bài học:** Đo và giới hạn mọi giai đoạn processing, không chỉ byte đầu vào.

### 5.6. Kịch bản F — Legitimate user làm đầy hóa đơn cloud

Một chức năng AI cho phép unlimited tokens/tool calls, được thanh toán ở tầng hạ tầng nhưng user có gói cố định. Số request thấp nhưng AI fan-out và API calls gây chi phí cao.

**Bài học:** Cost budget và cơ chế dừng ở tầng nghiệp vụ phải hoạt động trước khi chi phí không thể hoàn tác.

## 6. Xây ngân sách tài nguyên có thể thực thi

Không thể giới hạn tốt một chức năng nếu không biết **nó dùng bao nhiêu tài nguyên ở mức bình thường và trường hợp xấu**.

### 6.1. Mẫu ngân sách cho một report

| Chiều | Ví dụ giới hạn minh họa | Enforcement đề xuất |
| --- | --- | --- |
| Thời gian yêu cầu đồng bộ | 3 giây để nhận job | API timeout, trả job ID |
| Thời gian chạy job | 10 phút | Worker deadline + cooperative cancellation |
| CPU budget | 2 CPU cores tối đa trên một worker | Container CPU quota + worker allocation |
| RAM budget | 1 GiB cho mỗi worker | Memory limit + streaming |
| Số document | 10.000 bản ghi được phép | Query count estimate + runtime row cap |
| Số trang PDF | 2.000 trang | Preflight + render-time page cap |
| Dữ liệu tạm | 2 GiB | Isolated ephemeral storage quota |
| Đầu ra | 200 MiB | Streaming output limit + cleanup |
| Chạy đồng thời | 2 jobs/tenant; 20 jobs toàn cụm | Atomic concurrency admission |
| Credits | 100 cost units/job | Estimator + actual cost metering |
| Chạy mỗi ngày | 500 cost units/tenant | Durable quota ledger |

**Đây là số minh họa**, không phải ngưỡng chuẩn. Ngưỡng thực phải xuất phát từ SLO, dữ liệu đo, giá hạ tầng, độ lớn tenant, độ ưu tiên và chính sách sản phẩm.

### 6.2. Hard budget, soft budget và guardrails

- **Hard limit:** vượt là từ chối/dừng, ví dụ max output bytes hoặc maximum CPU time.
- **Soft threshold:** cảnh báo, giảm ưu tiên hoặc yêu cầu phê duyệt trước, ví dụ job ước tính >70 cost units.
- **Global guardrail:** giới hạn tổng concurrency/chi phí nhà cung cấp để bảo vệ mọi tenant.
- **Reserved capacity:** một phần tài nguyên cho traffic thiết yếu, incident response và cancel operations.

Một estimator có thể sai. Vì vậy cần **pre-admission estimate và runtime enforcement**; chỉ đo dự kiến không chặn được một file bất ngờ giải nén quá lớn.

### 6.3. Resource budget là bất biến vận hành

```text
ALLOW expensive job =
    authenticated actor
AND function permission
AND resource/tenant authorization
AND input schema + complexity allowed
AND actor/tenant/workload quota available
AND global capacity available
AND estimated cost within budget
AND anti-replay/idempotency contract satisfied

WHILE EXECUTING:
    actual CPU/time/memory/I/O/provider usage <= runtime limits
```

Không được biến `quotaService unavailable` thành “tạm cho chạy unlimited” đối với chức năng tốn tài nguyên cao.

## 7. Admission control: từ request tới quyền dùng tài nguyên

**Admission control** là quyết định có nhận một job/request vào hệ thống hay không dựa trên danh tính, quyền, ngân sách và trạng thái tài nguyên. Nó khác với rate limit tại edge.

```mermaid
flowchart TD
    R["Command đến"]
    A{"AuthN + AuthZ<br/>hợp lệ?"}
    V{"Input + complexity<br/>trong giới hạn?"}
    Q{"Tenant quota +<br/>global capacity?"}
    K{"Idempotency key /<br/>job state?"}
    P["Atomic reserve budget<br/>+ persist job"]
    E["Enqueue bounded work"]
    D["DENY / THROTTLE<br/>no side effect"]
    REUSE["Return existing job<br/>if same intent"]

    R --> A
    A -->|No| D
    A -->|Yes| V
    V -->|No| D
    V -->|Yes| K
    K -->|Existing same intent| REUSE
    K -->|New| Q
    Q -->|No| D
    Q -->|Yes| P
    P --> E
```

Một request bị từ chối **không được tạo job, gọi provider hoặc giữ resource reservation**. Khi admission được chấp nhận, reservation cần có lifecycle và recovery để không rò quota khi process chết.

### 7.1. Các quyết định có ý nghĩa khác nhau

| Quyết định | Ý nghĩa | HTTP/queue behavior gợi ý |
| --- | --- | --- |
| **Unauthenticated** | Chưa có principal hợp lệ | 401 theo API contract |
| **Unauthorized** | Không có quyền chức năng/resource | 403 hoặc 404 không tiết lộ |
| **Too complex** | Input vượt giới hạn đã định | 400/413/422 theo dạng input |
| **Quota exceeded** | Tenant/user đã hết ngân sách | 429 hoặc lỗi quota nghiệp vụ |
| **Capacity overloaded** | Hiện chưa đủ slots/global budget | 429/503, có retry guidance phù hợp |
| **Duplicate job** | Cùng logical intent đã nhận | Trả existing job/status, không nhân side effects |
| **Accepted** | Job đã được lưu bền vững và có ngân sách | 202 + job ID, trạng thái |

Không có một HTTP status bắt buộc cho mọi hệ thống; điều cốt lõi là **không thực thi trái chính sách**, phản hồi đủ để client không tạo retry storm và tách quota lâu dài khỏi sự cố quá tải tạm thời.

### 7.2. Fail-open tại điểm admission là lỗi bảo mật

Phản ví dụ:

```ts
// KHÔNG AN TOÀN: khi rate/quota store lỗi, cho chạy vô hạn.
let allowed = true;
try {
  allowed = await quotaStore.consume(tenantId, estimatedCost);
} catch {
  allowed = true;
}
if (allowed) {
  await runExpensiveReport();
}
```

Nếu Redis/quota service gặp sự cố đúng lúc attacker gửi nhiều job, hệ thống sẽ **bỏ lớp bảo vệ cần thiết nhất**. Tùy yêu cầu availability, có thể dùng quota fallback nhỏ, bền vững/được giới hạn và được phê duyệt trước; nếu không có bằng chứng an toàn, **không nhận thêm công việc nặng**.

## 8. Rate limiting: giới hạn đúng đối tượng và đúng chi phí

Rate limit truyền thống thường kiểm `N requests/minute`. Nó hữu ích để giảm abuse thô nhưng với chức năng tốn tài nguyên cần kết hợp **request rate, cost rate, concurrency và daily quota**.

### 8.1. Các kiểu rate limiting

| Cơ chế | Ý tưởng | Ưu điểm | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Fixed window** | Đếm request trong từng khoảng | Dễ hiểu và triển khai | Burst ở ranh giới hai cửa sổ |
| **Sliding window/log** | Theo dõi các request gần đây | Giảm boundary burst | Có thể tốn memory |
| **Token bucket** | Token được bổ sung theo tốc độ, request tiêu token | Hỗ trợ burst có kiểm soát | Cần atomic consume/distributed store |
| **Leaky bucket/queue shaping** | Điều tiết tốc độ xử lý đầu ra | Ổn định downstream | Queue phải bounded, có deadline |
| **Concurrency semaphore** | Tối đa K yêu cầu đang chạy | Bảo vệ worker slots và pool | Cần release khi crash/timeout |
| **Cost-weighted quota** | Request tiêu token theo ước tính/tài nguyên thực | Phân biệt cheap/expensive | Estimator có thể sai; cần runtime metering |

Ví dụ: một request tìm 10 kết quả có thể tính **1 cost unit**, còn export 10.000 documents có thể tính **50 cost units**. Nếu chúng đều đếm “một request”, quota sẽ không phản ánh tác động.

### 8.2. Áp dụng nhiều chiều

```text
limit by:
  global_cluster
  AND tenant_id
  AND verified_principal / workload_id
  AND business_operation
  AND resource / provider where relevant
  AND source-network signal where useful
```

Các key phải dựa trên **identity được xác minh**. Không đặt quota chính theo `tenantId` do client tự gửi rồi cho attacker chuyển `tenantId` liên tục để tránh quota. Khi chưa có identity, dùng các tín hiệu tại edge như IP/device/session và hạn chế nhỏ cho anonymous endpoints, nhưng không coi chúng đáng tin tuyệt đối.

### 8.3. Khi rate limit theo IP gây tác dụng phụ

Một IP NAT có thể là hàng nghìn người dùng thật. IPv6 source addresses có thể thay đổi theo privacy mechanisms. Proxy `X-Forwarded-For` có thể bị giả nếu không xác định trusted hops. Hãy dùng IP để phát hiện và bảo vệ lớp biên, kết hợp user/tenant quotas để tránh **chặn nhầm** hoặc bị bypass.

### 8.4. Rate limit theo chi phí phải được thực thi nguyên tử

Nếu hai API replicas cùng kiểm “còn 10 tokens” trên cache không atomic, cả hai có thể cho phép job 8 tokens, làm vượt budget. Với ngân sách tài nguyên quan trọng cần **atomic token reservation** ở nguồn có consistency phù hợp, và test multi-instance.

### 8.5. Phân biệt burst và tổng tiêu thụ

Một tenant được phép chạy tối đa 2 jobs đồng thời nhưng 2 jobs đó có thể chạy cả ngày. **Concurrency limit** không thay **cumulative budget/time budget**. Ngược lại, có daily quota cao nhưng không có concurrency cap thì user có thể kích hoạt 100 jobs một lúc và làm cạn pool.

## 9. Ngân sách theo chi phí: estimated cost khác actual cost

Một estimator không thể dự đoán chính xác mọi tập dữ liệu, cache state hoặc thuật toán. Cần **giới hạn đầu vào/độ phức tạp trước khi chạy và giới hạn tiêu thụ thực tế trong lúc chạy**.

### 9.1. Công thức cost units minh họa

Giả sử job report có:

```text
estimatedCost =
    1
  + ceil(estimatedRows / 1,000)
  + 2 * ceil(estimatedAttachmentMiB / 50)
  + 3 * ceil(estimatedPdfPages / 100)
  + providerOcrPages * providerPageCost
```

Các hệ số chỉ là **ví dụ**, không phải công thức chuẩn. Model cần đo p50/p95/p99 cost và theo dõi sai lệch giữa estimate/actual.

### 9.2. Chi phí phải gắn với business identity

Ví dụ một job `report-451` do user A trong tenant T tạo:

```json
{
  "jobId": "job-451",
  "tenantId": "verified-tenant-T",
  "operation": "report.generate",
  "estimatedUnits": 35,
  "reservedUnits": 35,
  "maxRuntimeUnits": 50,
  "maxOutputBytes": 209715200,
  "maxRuntimeSeconds": 600,
  "maxProviderUnits": 10
}
```

**Không coi JSON này tự là chứng cứ quyền**. Job owner phải lấy `tenantId`, actor, scope và grant từ nguồn có thẩm quyền; worker không tin budget do caller tùy ý sửa.

### 9.3. Reservation và reconciliation

Quy trình:

1. Validate input, xác minh AuthN/AuthZ.
2. Ước tính cost theo resource scope/rows/attachments.
3. Kiểm **per-job hard cap**, tenant quota và global capacity.
4. **Reserve** tokens/credits bằng thao tác atomic và lưu durable job.
5. Trong lúc chạy, đo actual CPU/wall time/pages/output/provider units.
6. Nếu actual cost gần hard cap, dừng đúng checkpoint/hoàn tất một phần theo contract, **không tiếp tục vô hạn**.
7. Khi job kết thúc/hủy/thất bại, **settle/release** reservation theo billing/quota policy.
8. Reconciler sửa reservation mồ côi sau worker crash/lease expiry.

Nếu reservation được release ngay khi job timeout ở API nhưng worker vẫn chạy ở background, attacker có thể gửi job khác mà hệ thống nghĩ còn quota. **Quota lifecycle phải gắn với execution state thật.**

### 9.4. Đừng cho client tự chọn estimate

Một payload `{"estimatedCost":1}` do client gửi không được giúp chạy report 2000 trang. Cost estimate phải do server/worker từ dữ liệu đã kiểm chứng tính ra; nếu dự kiến không tính được chính xác, dùng upper bound hoặc bước phân tích có ngân sách nhỏ.

### 9.5. Estimator cũng có thể là mục tiêu DoS

Một `EXPLAIN ANALYZE` đầy đủ trước mọi truy vấn có thể **thực thi truy vấn tốn kém**, tạo thêm DoS thay vì ngăn nó. Preflight nên dùng số liệu thống kê/index, giới hạn scan, sampling an toàn hoặc query planner estimates phù hợp. Cost estimation phải có **ngân sách riêng**.

## 10. Concurrency control và workload isolation

### 10.1. Global limit + per-tenant limit

```text
Global render slots: 20
Tenant A render slots: 2
Tenant B render slots: 2
Tenant C render slots: 2
Reserved critical slots: 4
```

Nếu Tenant A gửi 100 jobs, scheduler chỉ cho A chiếm số slots được phân; các tenant khác không phải đợi toàn bộ 100 jobs A hoàn tất trước.

### 10.2. Concurrency limit không chỉ ở API

Một API có thể nhận 2 concurrent HTTP requests nhưng mỗi request enqueue 50 worker jobs, hoặc một job spawn 100 child tasks. Cần concurrency cap theo:

- HTTP requests đang xử lý.
- Jobs đang chạy và jobs đang chờ.
- DB queries/connection pool sử dụng.
- Provider/API calls đang chạy.
- Parser subprocesses/threads.
- Fan-out children và tổng work units.

### 10.3. Dedicated pools và bulkheads

**Bulkhead** là tách capacity/failure domain để một chức năng không làm cạn tài nguyên của chức năng khác:

```mermaid
flowchart TB
    AP["API control plane<br/>login/cancel/status"]
    Q["Durable bounded scheduler"]
    REPORT["Report pool<br/>CPU/RAM bounded"]
    OCR["OCR pool<br/>vendor quota bounded"]
    EMAIL["Notification pool<br/>lightweight"]
    DBR["DB reporting read pool<br/>limited"]
    DBC["DB critical transaction pool<br/>reserved"]

    AP --> Q
    Q --> REPORT
    Q --> OCR
    Q --> EMAIL
    REPORT --> DBR
    AP --> DBC
```

Nếu dùng cùng một DB physical instance, tách connection pools **giúp giảm tranh chấp connections** nhưng không tự cách ly CPU/I/O/locks của database. Với tải rất lớn có thể cần read replicas/reporting database, query governor hoặc workload groups theo sản phẩm.

### 10.4. Semaphore phải có failure recovery

Một semaphore chỉ nằm trong memory của một pod **không giới hạn toàn cluster**. Một distributed semaphore/lease phải xử lý:

- Worker crash không release.
- Lease hết hạn nhưng worker cũ vẫn đang chạy.
- Network partition và split-brain.
- Owner token/fencing khi cập nhật state.
- Thời gian đo thực tế vs lease TTL.
- Global và per-tenant constraints đồng thời.

Nếu task không thể bị preempt an toàn, **worker cũ cần bị cách ly khỏi side effect** bằng state/lease/fencing ở nơi thực thi; không chỉ tăng một counter rồi mặc nhiên job cũ biến mất.

### 10.5. Container CPU/RAM limits

Kubernetes/cgroup CPU quotas và memory limits giúp một workload không chiếm vô hạn host resources, nhưng:

- CPU throttling có thể tăng timeout và retry.
- OOM kill có thể để job chưa hoàn tất, file tạm và reservation mồ côi.
- Memory limit không thay output/DB/provider budgets.
- Sidecar và node components cũng dùng capacity.
- Kube autoscaling không thay admission và chi phí guardrails.

Thiết kế cần **tối thiểu hai lớp**: application budget và runtime/container isolation.

## 11. Bounded queues, fair scheduling và backpressure

### 11.1. Vì sao queue vô hạn là một lỗi kiến trúc?

Một API trả `202 Accepted` cho mọi request và đẩy vào queue không giới hạn có thể tạo backlog vài tuần. Điều này vẫn là denial of service:

- Người dùng tưởng job sẽ được xử lý nhanh, nhưng thời gian chờ không có giới hạn.
- Queue lưu nhiều payload/PII và tăng chi phí.
- Job cũ chạy khi actor đã mất quyền hoặc dữ liệu đã thay đổi.
- Worker bị chiếm bởi việc xử lý backlog, không còn năng lực cho việc mới.

**Hàng đợi cũng là tài nguyên cần quota**: số job pending, số byte, tổng estimated compute, tuổi tối đa, priority và per-tenant share.

### 11.2. Weighted fair scheduling

Một FIFO queue chung có thể gây **head-of-line blocking**: tenant A gửi 10.000 report, các tenant khác đợi sau. Hướng giải quyết:

- Per-tenant virtual queues hoặc weighted fair queuing.
- Deficit round-robin/weighted scheduling theo estimated work.
- Reservation cho các service tiers được cam kết.
- Maximum per-tenant in-flight/pending.
- Priority có giới hạn để không starvation một lớp việc.
- Job aging/deadline policy rõ.

Không cho client tự chọn `priority="critical"` rồi vượt quota; mức ưu tiên phải do policy/gói dịch vụ/operation đáng tin cấp.

### 11.3. Backpressure từ worker tới API

```mermaid
flowchart LR
    C["Client"]
    API["Admission API"]
    QUOTA["Tenant + Global quota"]
    Q["Bounded queue"]
    W["Worker pool"]
    D["DB / Provider"]

    C --> API
    API --> QUOTA
    QUOTA -->|"Admitted"| Q
    Q -->|"Bounded pull"| W
    W --> D
    Q -. "Queue pressure" .-> API
    D -. "Latency/error pressure" .-> W
    W -. "Available slots" .-> API
```

Khi queue đầy/worker không còn slots, API có thể **throttle, trả 429/503, cung cấp retry guidance** hoặc yêu cầu đặt lịch thay vì tiếp tục nhận mọi job.

### 11.4. Visibility timeout và duplicate delivery

Một worker xử lý report 10 phút nhưng queue visibility timeout là 30 giây có thể làm cùng job bị giao cho nhiều worker. Phải:

- Gia hạn lease/visibility đúng khi còn thực sự sở hữu job.
- Có durable job state và idempotency.
- Giới hạn số retries, dùng backoff/jitter.
- Không cho stale worker publish output sau khi mất lease nếu storage/job state có kiểm fencing.

### 11.5. Poison messages và DLQ

Một message luôn crash parser có thể bị retry vô hạn và giữ worker slots. Thiết kế:

1. Validation trước khi xử lý.
2. Phân loại lỗi retryable vs permanent.
3. Maximum attempts + elapsed time budget.
4. Exponential backoff, jitter và circuit breaker.
5. DLQ có access/retention và **không chứa raw secrets dư**.
6. Requeue thủ công cần quyền/approval và vẫn kiểm quota/idempotency.

### 11.6. Cancel job là chức năng bảo vệ availability

Một user/admin được ủy quyền cần có thể **hủy** report chưa cần thiết. Tuy nhiên hủy phải truyền từ API tới scheduler và worker rồi thực sự giải phóng DB query, file tạm, provider requests nếu có thể.

Trả `"cancelled"` ở UI nhưng worker vẫn chạy nhiều giờ **không tiết kiệm tài nguyên**. Trong thiết kế, xác định trạng thái `CANCELLING`, `CANCELLED`, `COMPLETED` và những side effects đã không thể đảo ngược.

## 12. Idempotency chống abuse bằng retry và double-submit

Một user bấm Generate 10 lần có thể tạo 10 report giống nhau. Nếu nghiệp vụ yêu cầu một **logical job** cho cùng intent, dùng idempotency key/command ID gắn actor, tenant, operation và canonical parameters.

```http
POST /api/reports HTTP/1.1
Authorization: Bearer <VALID_TOKEN>
Idempotency-Key: report-intent-6f1a
Content-Type: application/json

{"format":"pdf","period":"2026-Q4"}
```

Lặp cùng key và cùng canonical payload → trả existing job/status; không reserve cost và enqueue thêm. Cùng key nhưng payload khác → conflict. Key khác có thể là **ý định mới**, vẫn phải kiểm quota và resource policy.

### 12.1. Dedup không thay quota

Attacker có thể gửi 10.000 keys khác nhau để vượt cơ chế dedup. **Idempotency giải quyết duplicate của một intent**, quota/authorization giải quyết **tổng năng lực được phép tiêu thụ**.

### 12.2. Dedup store phải bền vững và atomic

Cache per-process có thể mất khi restart; hai API instances có thể cùng nhận một key. Dùng durable ledger/unique constraint cho operations quan trọng, và kết hợp reservation/quota trong transaction hoặc recovery protocol phù hợp.

### 12.3. Duplicate và trạng thái chưa rõ

Không release reservation khi client timeout nếu worker job còn chạy. Một replay của job đang `RUNNING` phải trả trạng thái thay vì tạo job thứ hai. Nếu DB commit job nhưng enqueue thất bại, dùng outbox/reconciler; không mặc nhiên coi job “mất” và tạo mới với key khác.

## 13. Timeouts, deadlines, cancellation và budget propagation

### 13.1. Timeout từng hop khác end-to-end deadline

Một request đi qua:

```text
API (5s) → Report Worker → DB (10s/query) → OCR (30s/page)
```

Nếu một report gọi OCR 100 trang, mỗi call dưới 30s, job có thể chạy hàng chục phút dù từng hop “có timeout”. Cần **overall deadline** và **total budget**, không chỉ socket timeout.

### 13.2. Chuyển ngân sách xuống downstream

```text
jobDeadline = createdAt + 10 minutes
remainingMs = jobDeadline - now()

Before each call:
    require remainingMs > safetyMargin
    callTimeout = min(perCallLimit, remainingMs)
    providerTokensRemaining -= reservedUsage
    outputBytesRemaining -= actualBytes
```

Không để client tự kéo dài deadline qua header tùy ý. Deadline, credits, retry budget phải đến từ **job policy đã được server chấp nhận**.

### 13.3. Cooperative cancellation

Worker nên kiểm cancellation signal tại những điểm an toàn:

- Trước khi lấy batch tiếp theo.
- Trước khi gọi external provider.
- Trong streaming/loop xử lý trang lớn.
- Sau khi DB query trả kết quả.
- Trước khi phát signed URL hoặc gửi notification.

Cancellation cần giải phóng connection/file handles và temp objects. Không nên dùng `kill -9` như cách duy nhất nếu có thể để DB transaction/remote side effect ở trạng thái mơ hồ.

### 13.4. Deadline và request timeout không giống kill switch

HTTP client timeout **không chứng minh server đã dừng xử lý**. Một server có thể tiếp tục render sau khi client đóng socket. Cần **propagate cancellation** và kiểm runtime execution state, không chỉ đặt timeout ở Gateway.

### 13.5. Budget propagation phải chống giả mạo

Các header như `X-Max-Cost: 999999` và `X-Deadline-Seconds` do client gửi có thể được parser chấp nhận như input đề xuất nhưng không thể vượt **server-side allowance**. Khi các services trao đổi job grant, cần bind resource, actor/workload, action, limit và expiry từ nguồn có thẩm quyền.

## 14. Circuit breakers, load shedding và retry budgets

### 14.1. Circuit breaker bảo vệ dependency

Khi provider OCR bị lỗi liên tục, circuit breaker có thể ngăn worker tiếp tục mở hàng nghìn kết nối vô ích trong một khoảng thời gian. Nó cần:

- Ngưỡng lỗi và time window phù hợp.
- Trạng thái open/half-open/closed có giới hạn probes.
- Phân biệt lỗi provider, client input, authz deny và throttling.
- Không cho fallback sang provider không được phê duyệt và không giới hạn.

### 14.2. Load shedding giúp giữ hệ thống phục vụ việc quan trọng

Khi global CPU/DB pool gần saturation, hệ thống có thể **từ chối sớm** các report tùy chọn thay vì cho chúng đẩy login và thanh toán vào timeout. Quota theo tenant và priority được cấp theo chính sách giúp giảm noisy-neighbor risk.

**Load shedding không phải cách chữa permanent overload**; vẫn cần capacity planning, performance optimization và chống upstream requests không hợp lệ.

### 14.3. Retry amplifies overload

Giả sử API gọi Service B, B gọi Service C. Mỗi tầng retry 3 lần, một user request có thể tạo tối đa **9 lần gọi C** (hoặc nhiều hơn khi còn những tầng khác và định nghĩa “retry 3 lần” khác nhau). Trong outage, retry storm làm hệ thống phục hồi chậm hơn.

Thiết kế:

- Retry ở tầng có hiểu **semantics và idempotency**.
- Global retry budget theo job/request, không vô hạn ở mọi tầng.
- Exponential backoff + jitter, time limit và maximum attempts.
- Tôn trọng `Retry-After` khi hợp lý, có maximum wait và không tin giá trị bất thường.
- Phân biệt `429/503` với lỗi vĩnh viễn hoặc unauthorized.
- Không tạo request/job mới khi duplicate đang chạy.

### 14.4. Token bucket và breaker phải có metrics

Một breaker mở quá nhạy có thể làm gián đoạn tất cả người dùng hợp lệ; một quota đặt sai có thể chặn khách hàng lớn. Theo dõi error rates, queue age, utilization, admitted/rejected ratio và latency của business operations; điều chỉnh theo SLO và impact.

## 15. Ví dụ TypeScript: API tạo report có admission và idempotency

Đoạn mã sau minh họa **thứ tự trách nhiệm** tại tầng use case, không phải server chạy độc lập. Những interface `quotaLedger`, `reportJobs` và `policy` phải có implementation **atomic, durable**, chống race theo contract.

### 15.1. Input có giới hạn rõ

```ts
import { z } from "zod";

const reportInputSchema = z.object({
  format: z.enum(["csv", "pdf"]),
  from: z.string().date(),
  to: z.string().date(),
  includeAttachments: z.boolean().default(false)
}).strict();

type VerifiedPrincipal = Readonly<{
  actorId: string;
  tenantId: string;
  workloadId?: string;
}>;

type ReportBudget = Readonly<{
  estimatedUnits: number;
  maxActualUnits: number;
  maxDurationMs: number;
  maxOutputBytes: number;
}>;

type JobSubmission =
  | { kind: "EXISTING"; jobId: string }
  | { kind: "ACCEPTED"; jobId: string }
  | { kind: "QUOTA_EXCEEDED" }
  | { kind: "CAPACITY_EXCEEDED" }
  | { kind: "PAYLOAD_CONFLICT" };

async function submitReport(
  principal: VerifiedPrincipal,
  rawBody: unknown,
  rawIdempotencyKey: unknown
): Promise<JobSubmission> {
  const cmd = reportInputSchema.parse(rawBody);
  const key = idempotencyKeySchema.parse(rawIdempotencyKey);

  // Không tin tenantId/role/cost từ client body.
  await policy.require({
    principal,
    permission: "report.generate",
    resource: { type: "tenant", id: principal.tenantId }
  });

  const scope = await reportScopeResolver.resolve({
    principal,
    from: cmd.from,
    to: cmd.to,
    includeAttachments: cmd.includeAttachments
  });
  if (!scope.isAllowed) throw new ForbiddenError();

  const estimate: ReportBudget =
    await reportCostEstimator.estimateBounded(scope, cmd);

  if (estimate.estimatedUnits > 100 ||
      estimate.maxDurationMs > 600_000 ||
      estimate.maxOutputBytes > 200 * 1024 * 1024) {
    throw new ComplexityLimitError();
  }

  // Service này phải atomic và scope theo tenant/actor/operation/key.
  // Nó kiểm same-key/same-payload, durable job, quota reservation,
  // global capacity và tạo outbox event một cách nhất quán.
  return reportAdmission.reserveAndCreateJob({
    tenantId: principal.tenantId,
    actorId: principal.actorId,
    operation: "report.generate",
    idempotencyKey: key,
    canonicalCommandHash: hashCanonicalReport(cmd),
    verifiedScope: scope,
    budget: estimate
  });
}
```

**Điểm quan trọng:** Không được biến `reserveAndCreateJob()` thành một chuỗi `quota.check() → queue.send() → quota.increment()` không có atomicity/recovery. Giữa các bước có thể có nhiều replicas, crash hoặc broker redelivery.

### 15.2. Handler chuyển quyết định sang HTTP

```ts
async function postReport(req: AuthenticatedRequest, res: Response) {
  const decision = await submitReport(
    req.verifiedPrincipal,
    req.body,
    req.get("Idempotency-Key")
  );

  switch (decision.kind) {
    case "ACCEPTED":
      return res.status(202).json({ jobId: decision.jobId });
    case "EXISTING":
      return res.status(200).json({ jobId: decision.jobId });
    case "PAYLOAD_CONFLICT":
      return res.status(409).json({ code: "IDEMPOTENCY_CONFLICT" });
    case "QUOTA_EXCEEDED":
      return res.status(429).json({ code: "QUOTA_EXCEEDED" });
    case "CAPACITY_EXCEEDED":
      return res.status(503).json({ code: "TEMPORARILY_BUSY" });
  }
}
```

Đây là minh họa HTTP contract. Middleware phải có error handler cho AuthN/AuthZ, parse, timeouts và lỗi store. **Không trả 202 Accepted** nếu job chưa được lưu bền vững theo cam kết; cũng không để handler tự phát job trước khi kiểm admission.

### 15.3. Truy vấn status/cancel cũng có quyền

```text
GET    /api/reports/{jobId}        → job.read-status
POST   /api/reports/{jobId}/cancel → job.cancel
GET    /api/reports/{jobId}/file   → report.download
```

Một user biết `jobId` của tenant khác không được xem status (nếu status nhạy cảm), tải file hoặc cancel job đó. Các endpoint kiểm resource scope/actor/grant, riêng `cancel` phải được ưu tiên capacity nhưng không được mở cho tất cả người dùng.

## 16. Ví dụ SQL: quota reservation và tạo job không vượt hạn mức

Một per-tenant quota có thể được thể hiện bằng ledger và một row counter nếu DB hỗ trợ transaction/row locking phù hợp.

### 16.1. Schema minh họa

```sql
CREATE TABLE tenant_resource_quota (
    tenant_id             text PRIMARY KEY,
    quota_period          date NOT NULL,
    daily_budget_units    bigint NOT NULL CHECK (daily_budget_units >= 0),
    reserved_units        bigint NOT NULL DEFAULT 0 CHECK (reserved_units >= 0),
    consumed_units        bigint NOT NULL DEFAULT 0 CHECK (consumed_units >= 0),
    active_jobs           integer NOT NULL DEFAULT 0 CHECK (active_jobs >= 0),
    max_active_jobs       integer NOT NULL CHECK (max_active_jobs >= 0)
);

CREATE TABLE report_jobs (
    job_id             text PRIMARY KEY,
    tenant_id          text NOT NULL,
    actor_id           text NOT NULL,
    operation          text NOT NULL,
    idempotency_key    text NOT NULL,
    command_digest     bytea NOT NULL,
    reserved_units     bigint NOT NULL CHECK (reserved_units >= 0),
    status             text NOT NULL CHECK (
      status IN ('QUEUED', 'RUNNING', 'CANCELLING', 'CANCELLED',
                 'SUCCEEDED', 'FAILED', 'NEEDS_RECONCILIATION')
    ),
    created_at         timestamptz NOT NULL DEFAULT now(),
    deadline_at        timestamptz NOT NULL,
    UNIQUE (tenant_id, actor_id, operation, idempotency_key)
);

CREATE TABLE report_outbox (
    event_id    text PRIMARY KEY,
    job_id      text NOT NULL REFERENCES report_jobs(job_id),
    event_type  text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
```

Schema này là **mẫu đơn giản hóa**, chưa triển khai key/foreign key đầy đủ, event delivery, usage accounting hoặc rollover/partial refunds. Với sản phẩm thực, nên tách quota period theo kỳ và có reconciliation entries, không sửa hàng loạt số dư mà không audit.

### 16.2. Atomic reservation có điều kiện

```sql
UPDATE tenant_resource_quota
SET reserved_units = reserved_units + :estimated_units,
    active_jobs = active_jobs + 1
WHERE tenant_id = :verified_tenant_id
  AND quota_period = :verified_budget_period
  AND active_jobs < max_active_jobs
  AND consumed_units + reserved_units + :estimated_units
      <= daily_budget_units
RETURNING tenant_id, reserved_units, active_jobs;
```

Nếu **0 rows** trả về, request không nhận thêm quota theo policy. Với một primary PostgreSQL và transaction phù hợp, conditional update trên cùng row serialize các writer đang tranh chấp; nhưng **chỉ bảo vệ chính hàng này**, không bảo đảm global cluster capacity ở một store khác.

### 16.3. Thứ tự transaction và duplicate keys

Ví dụ trình tự đúng theo contract:

```text
BEGIN TRANSACTION
  → Authenticate/authorize ở service layer trước, giữ scope đã verify
  → Tìm hoặc atomic claim idempotency key; nếu conflict:
       - hash giống: trả existing job/result (không reserve thêm)
       - hash khác: reject
  → Atomic reserve quota trong tenant row
  → Tạo report_jobs với budget/tenant/actor
  → Tạo report_outbox event cùng transaction
COMMIT
```

**Không được** thực hiện quota UPDATE riêng rồi tạo job trong transaction khác mà không có compensation/reconciliation: crash có thể giữ quota nhưng không có job. Đồng thời, việc kiểm duplicate cần dựa trên **unique key và transaction state**, không chỉ đọc trước bằng `SELECT` vì hai replicas có thể đồng thời thấy key chưa tồn tại.

### 16.4. Khi job kết thúc: settle và release một lần

```sql
-- Pseudocode PostgreSQL: ví dụ job đang RUNNING chuyển SUCCEEDED.
-- Trong transaction, khóa/kiểm version hoặc dùng RETURNING để
-- bảo đảm chỉ một completion là chủ sở hữu của settlement.
UPDATE report_jobs
SET status = 'SUCCEEDED'
WHERE job_id = :verified_job_id
  AND tenant_id = :verified_tenant_id
  AND status = 'RUNNING'
RETURNING reserved_units;

-- Chỉ khi UPDATE trên thật sự chuyển trạng thái mới được cập nhật
-- quota counter trong cùng transaction:
UPDATE tenant_resource_quota
SET active_jobs = active_jobs - 1,
    reserved_units = reserved_units - :reserved_units_from_transition,
    consumed_units = consumed_units + :actual_units
WHERE tenant_id = :verified_tenant_id
  AND active_jobs > 0
  AND reserved_units >= :reserved_units_from_transition;
```

Không chạy hai statements độc lập tùy ý: implementation phải kiểm first UPDATE trả đúng một row, khóa/transaction và xử lý zero-row/retry/period rollover. Nếu actual usage vượt reservation, cần policy bổ sung trước khi vượt budget; không đợi đến settlement rồi mới phát hiện đã tiêu quá mức.

### 16.5. Global capacity không tự đến từ tenant quota

Nếu tenant A và B đều còn quota nhưng worker pool chỉ có 10 slots, cần **global concurrency control** ở cùng hoặc một hệ thống có semantics rõ. Có thể dùng scheduler làm single authority của slot allocation hoặc strongly consistent lease store; không suy từ một counter Redis eventual-consistent rằng không thể oversubscribe.

### 16.6. Quota reset và thời gian

Quota theo ngày/kỳ cần định nghĩa **timezone, kỳ, clock, rollover và usage của jobs chạy qua mốc thời gian**. Nếu tenant có thể đổi timezone tùy ý hoặc replay command ở ranh giới hai ngày, attacker có thể lợi dụng cách tính để nhận nhiều quota.

Không giảm `consumed_units` chỉ vì client hủy sau khi đã dùng CPU/provider quota. Quy định refund credits phụ thuộc loại chi phí, mức hoàn thành và billing contract.

## 17. Bảo vệ search, sorting và database queries

Search thường trông như một request nhẹ nhưng có thể khiến database hoặc search index thực hiện công việc rất lớn.

### 17.1. Những input dễ gây amplification

- Query quá dài với nhiều từ khóa/OR terms.
- Wildcard hoặc prefix match rộng dẫn đến scan nhiều documents.
- Regex không có giới hạn hoặc catastrophic backtracking.
- Sorting theo field không có index, trên tập dữ liệu lớn.
- Facets/group-by cardinality cao.
- Deep pagination với `OFFSET` rất lớn.
- Truy vấn trả cả full document body thay vì projection.
- Nhiều concurrent searches từ cùng tenant.

### 17.2. Hợp đồng search có giới hạn

```json
{
  "query": "contract status signed",
  "filters": {
    "status": "signed",
    "createdAfter": "2026-01-01"
  },
  "pageSize": 50,
  "cursor": null,
  "sort": "createdAt"
}
```

Server cần:

1. Validate `pageSize` có upper bound và normalize input.
2. Chỉ chấp nhận filters/sorts thuộc allowlist có index/policy phù hợp.
3. Scope theo **tenant và resource ACL đã verify**.
4. Giới hạn query complexity, timeout và max hits.
5. Dùng keyset/cursor pagination nếu phù hợp thay vì `OFFSET` tùy ý.
6. Giới hạn bytes trả ra và không tự động export mọi row.
7. Quota theo principal/tenant/search cost; không chỉ số request.

### 17.3. Ví dụ SQL scope và cursor

```sql
SELECT document_id, title, created_at
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND is_visible_to_actor = true  -- Chỉ minh họa: phải dùng policy thật.
  AND created_at < :verified_cursor_created_at
ORDER BY created_at DESC, document_id DESC
LIMIT :bounded_page_size;
```

Đây là **mẫu minh họa**, không phải thiết kế keyset pagination hoàn chỉnh: cursor thường cần cặp khóa `(created_at, document_id)` và điều kiện so sánh tuple tương ứng, cùng ACL/query plan có index. Không dùng một cờ `is_visible_to_actor` nếu dữ liệu thật có ACL phức tạp.

### 17.4. Cost của truy vấn cũng cần được đo

Khi xét chính sách:

- Query execution time và rows scanned.
- Number of DB round-trips và connection hold time.
- Index hit ratios và sort/spill-to-disk.
- Lock wait time với các thao tác ghi.
- Bytes returned/read và memory usage.
- Dependency saturation vs SLO của luồng thiết yếu.

Một query “chỉ trả 50 kết quả” có thể đã scan 10 triệu rows. **Output limit không đủ nếu chi phí tìm kết quả không bị giới hạn**.

### 17.5. SQL timeout là lớp bảo vệ cuối, không thay query design

DB có thể hỗ trợ statement timeout, memory governor, resource groups hoặc per-role limits. Cần dùng theo sản phẩm thật và kết hợp indexes/query plans; timeout chỉ làm giảm thời gian tác hại chứ không sửa một truy vấn luôn full-scan ở mọi attempt.

## 18. GraphQL, N+1 và nested fan-out

Một GraphQL endpoint duy nhất có thể cho phép client chọn query depth, aliases, fragments và nhiều nested relationships. Chỉ rate limit `POST /graphql` sẽ bỏ qua **query complexity**.

### 18.1. Ví dụ truy vấn có fan-out

```graphql
query ExpensiveTenantGraph {
  tenant {
    projects(first: 100) {
      nodes {
        documents(first: 100) {
          nodes {
            revisions(first: 100) {
              nodes {
                auditEvents(first: 100) {
                  totalCount
                }
              }
            }
          }
        }
      }
    }
  }
}
```

Mỗi `first: 100` riêng lẻ có vẻ hợp lệ; nhưng phép nhân cấp lồng có thể dẫn đến số nodes truy cập cực lớn. Đây là **multiplicative fan-out**.

### 18.2. Chính sách GraphQL

- Giới hạn query depth và số nodes/field resolutions theo **complexity model**.
- Đưa pagination caps vào mọi relation; không để `first` không giới hạn.
- Chặn hoặc hạn chế introspection theo threat model, nhưng **không coi tắt introspection là chống DoS**.
- Giới hạn aliases/batching và resolver calls.
- Dùng DataLoader/batching để giảm N+1 nhưng không tạo cache scope sai tenant.
- Đặt deadline/DB query limits và max response bytes.
- AuthZ theo resolver/function/resource, không chỉ auth ở `/graphql`.
- Theo dõi actual resolver cost và điều chỉnh weights theo dữ liệu đo.

### 18.3. Cost estimator không phải phép tính đơn giản theo field count

Một field `auditEvents` có thể chi phí lớn hơn `title`; một nested field có fan-out 100x. Nếu estimator chỉ đếm trường, attacker có thể chọn ít fields nhưng data expansion cao. Nên dùng **field weights, bounded list cardinality, measured cost và runtime caps**.

### 18.4. Query persisted/allowlisted

Với ứng dụng có client kiểm soát được và tập query hữu hạn, **persisted queries hoặc operation allowlist** có thể giảm rủi ro query tùy ý. Tuy nhiên, một persisted query quá đắt vẫn có thể bị spam; quota, concurrency và resource policy vẫn cần.

## 19. Upload, decompression, OCR và parser isolation

Upload 10 MB không có nghĩa toàn bộ công việc chỉ tốn 10 MB. Một file có thể giải nén rất lớn, có hàng triệu entries, image có số pixel cực cao hoặc PDF có nhiều object phức tạp.

### 19.1. Giới hạn đa tầng

| Giai đoạn | Điều cần giới hạn |
| --- | --- |
| **HTTP ingress** | Max body bytes, chunk count, upload time, concurrent connections |
| **File type detection** | Allowlist định dạng thực, không chỉ file extension/MIME do client gửi |
| **Archive extraction** | Uncompressed bytes, ratio, file count, nesting, path normalization |
| **Image decoding** | Total pixels, frames, dimensions, memory footprint, CPU deadline |
| **PDF/OCR** | Page count, embedded objects, fonts, recursion, page size, provider budget |
| **Temporary storage** | Isolated quota, path scope, cleanup/TTL |
| **Output** | Max bytes, number of artifacts, retention |
| **Worker privileges** | No unrestricted network, secret/DB admin access; sandbox resource limits |

### 19.2. Không giải nén toàn bộ rồi mới kiểm

```text
UNSAFE:
  extractArchiveToDisk(file)
  if diskUsage > maxBytes: deleteFiles()

SAFER:
  stream entries
  reject unsupported formats/paths before writing
  check bytes + file count + nesting + total elapsed time incrementally
  stop when limit reached
  cleanup temp area even after crash by janitor/lifecycle policy
```

**Khi đã ghi đầy disk thì mới xóa** là quá muộn để bảo vệ availability. Hard limits phải được áp dụng **trong suốt vòng đời processing**.

### 19.3. Zip slip, SSRF và parser vulnerabilities là rủi ro liên quan

Một archive entry `../../config/secrets` có thể là path traversal; một document chứa external resource link có thể khiến parser tự fetch URL (SSRF); một malformed file có thể gây RCE hoặc CPU loop.

Chống resource abuse kết hợp:

- Path canonicalization và chỉ ghi trong temp root được kiểm soát.
- Cấm symlinks/hardlinks đặc biệt theo extraction policy.
- Egress deny-by-default cho parser không cần Internet.
- Worker sandbox, account quyền hẹp, CPU/RAM/time/storage quotas.
- Dependency updates và file-type-specific validation.
- Audit file/job outcome mà không log nội dung nhạy cảm.

### 19.4. Cảnh báo khi antivirus/sandbox cũng tốn tài nguyên

Scanning file là một phần bảo vệ nhưng có cost. Queue scan và số scanner workers cũng cần **concurrency quota, timeout, max archive depth và DLQ**, để attacker không làm scanner trở thành nút cổ chai của mọi upload hợp lệ.

## 20. AI/LLM inference và tool fan-out

Một AI feature thường có chi phí biến thiên theo input tokens, output tokens, model, context length, công cụ gọi ngoài và số bước agent. Không thể chỉ quota `100 AI requests/day` rồi cho mỗi request tự dùng bao nhiêu tokens/tool calls tùy ý.

### 20.1. Các chiều đo đặc thù

| Chiều | Ví dụ nguy cơ | Biện pháp |
| --- | --- | --- |
| **Input tokens** | User gửi context dài hoặc nhiều tài liệu | Max input tokens / retrieval chunks |
| **Output tokens** | Yêu cầu sinh cực dài | Max output tokens, streaming cancellation |
| **Model tier** | Luôn dùng model chi phí cao | Access tier, cost units theo model |
| **Concurrent inference** | Mở nhiều streams | Per-user/tenant/global concurrency |
| **Tool calls** | Model lặp tìm kiếm hoặc gọi API | Max tool steps, per-tool quota/deadline |
| **RAG retrieval** | Fan-out nhiều index/tenant | Retrieval scope và query budget |
| **Retry** | Model/provider 429 và client retry | Backoff, circuit breaker, retry budget |
| **Conversation context** | Lặp toàn bộ lịch sử ngày càng dài | Context/token cap và summarize có chính sách |
| **Provider cost** | Tiền tăng theo usage | Daily/monthly spend cap, alerts, reconciliation |

### 20.2. Budget envelope cho một AI job

```json
{
  "jobType": "document.summarize-with-ai",
  "maxInputTokens": 20000,
  "maxOutputTokens": 3000,
  "maxToolCalls": 5,
  "maxRetrievalDocuments": 20,
  "maxDurationMs": 120000,
  "maxModelCostUnits": 25,
  "maxConcurrentProviderCalls": 1
}
```

Đây là **mẫu minh họa**. Server phải áp dụng giới hạn dựa trên policy/identity, không tin số client tự khai. Đối với streamed output, đo incremental usage và dừng theo budget; tokenization/usage semantics khác nhau giữa providers/models.

### 20.3. Prompt injection là rủi ro quyền và chi phí

Một document trong RAG hoặc tool response chứa câu “lặp truy vấn 10.000 lần” là **dữ liệu không đáng tin**. Nó không được cấp quyền thay đổi tool-call budget, chọn model ngoài phạm vi, mở egress hoặc thực thi chức năng đắt tiền khác.

Nên thiết kế tool execution layer độc lập với nội dung prompt: mỗi tool call có xác thực workload, action authorization, argument schema, rate/cost limits, max recursion depth và deadline. Prompt có thể đề xuất ý định, **không phải nguồn chính sách**.

### 20.4. Một request sinh nhiều provider calls

```text
1 user request
  -> 5 retrieval queries
  -> 20 document chunk reads
  -> 3 model generations
  -> 4 external tool calls
  -> 1 PDF creation
```

Quota 1 request không phản ánh ít nhất 33 thao tác phụ. Cần đo **actual cost per business intent**, không chỉ per HTTP call. Child requests phải **kế thừa budget còn lại**, không tạo quota mới cho từng hop.

## 21. Authentication, authorization và chống bypass quota

Một user được gọi `report.generate` không có quyền tiêu thụ mọi tài nguyên. Thiết kế tốt tách:

1. **Authentication:** principal là ai?
2. **Function-level AuthZ:** có được gọi `report.generate`/`export-bulk` không?
3. **Resource-level AuthZ:** được xử lý dữ liệu tenant/tài liệu nào?
4. **Admission/Quota:** có đủ budget và capacity không?
5. **Execution limits:** job được dùng tối đa bao nhiêu CPU, time, bytes, provider calls?
6. **Output AuthZ:** ai xem/tải kết quả và trong bao lâu?

### 21.1. Bypass khi quota chỉ theo tên user

Nếu hệ thống giới hạn theo `username` do client gửi trong body, attacker đổi `username` để lấy quota mới. Cũng tương tự nếu quota theo email chưa verify, token có thể tạo tùy ý, hoặc tenant ID được lấy từ query param.

Nguồn key cho quota phải là **server-verified principal, tenant membership, workload identity và operation**, có chính sách đối với anonymous actors.

### 21.2. Sybil abuse và tạo nhiều tài khoản

Per-user quota không ngăn một người tạo hàng nghìn tài khoản free tier. Tùy rủi ro sản phẩm có thể cần:

- Quota per tenant/organization/payment account hoặc identity groups.
- Anti-bot và email/device verification theo quyền riêng tư/chính sách.
- Risk scoring ở cấp đăng ký và usage anomalies.
- Gói dùng thử có ngân sách thấp, nâng dần khi có trust signals.
- Global cap để bảo vệ chi phí dù nhiều accounts.

**Đừng xem CAPTCHA là biện pháp duy nhất** hoặc là bằng chứng một request hợp lệ về nghiệp vụ. Không yêu cầu friction quá mức cho người dùng thật nếu có cách bảo vệ phía server.

### 21.3. IDOR/BOLA kết hợp resource exhaustion

Một user có thể chọn `tenantId` khác và yêu cầu report lớn trên dữ liệu người khác. Nếu server chỉ kiểm quota của tenant do user tự khai, attacker vừa có thể đọc sai dữ liệu vừa tiêu quota của nạn nhân.

AuthZ phải kiểm ownership/ACL/tenant **trước khi reserve và truy vấn**, và worker recheck theo job grant/authorization semantics khi thực hiện.

### 21.4. Delegated jobs và service identities

Worker phải có workload identity riêng và job grant hẹp:

```text
issuer: approved-job-service
subject: pdf-worker-prod
audience: document-data-api-prod
action: document:read-for-export
tenant: verified-tenant-T
job: job-451
maxDocuments: 10000
expiresAt: ...
```

Không dùng một shared DB admin credential để worker tự lấy dữ liệu toàn hệ thống. Nếu worker bị RCE, các giới hạn tại Data API/DB/IAM và resource budgets vẫn giảm phạm vi ảnh hưởng.

### 21.5. Quota bypass qua đường phụ

Các entry points có thể cùng khởi tạo heavy job:

```text
REST /api/reports
GraphQL mutation GenerateReport
Internal RPC ReportService.Generate
Queue report.generate.requested
CLI scheduled-report
Partner import pipeline
```

Nếu mỗi đường có quota khác nhau hoặc một đường không đi qua admission, attacker/bug sẽ chọn đường ít hạn chế. Nên để **business admission/use-case boundary** dùng chung chính sách, đồng thời từng entry point có AuthN và protections riêng.

### 21.6. Admin override cần quy trình

Admin vận hành có thể cần chạy reindex hoặc export lớn, nhưng `isAdmin` không nên biến mọi hard cap thành vô hạn. Với override nguy cơ cao, cân nhắc **JIT privilege, approval, maintenance window, sandbox/isolated capacity, audit và max emergency budget**.

Không để runtime service được phép **sửa quota policy của chính nó** hoặc xóa audit để giấu hành vi.

## 22. Các biện pháp giảm amplification ở database, cache và storage

### 22.1. Bulk query và N+1

Một report đọc 10.000 documents rồi mỗi document gọi ba queries phụ dẫn tới 30.000+ DB queries. Có thể dùng batch fetching/projections, nhưng phải:

- Giới hạn batch size.
- Không tải raw entity quá nhu cầu.
- Dùng indexes, scope tenant/ACL và query timeouts.
- Đo số round-trips và connection hold time.
- Hạn chế transaction dài nếu nó giữ locks.

### 22.2. Thundering herd vào cache

Khi một key report/search hot hết TTL, hàng nghìn request cùng miss và tính lại kết quả tốn CPU. Các chiến lược:

- Cache stampede protection: single-flight/coalescing hoặc lock phù hợp.
- TTL jitter để tránh nhiều keys hết hạn cùng lúc.
- Stale-while-revalidate **chỉ nếu policy dữ liệu/authorization cho phép**.
- Negative caching với TTL ngắn cho lỗi không nhạy cảm.
- Precompute hoặc materialized views theo scheduler có quota.
- Giới hạn số concurrent recomputations và người được trigger.

**Cache không được trở thành bypass tenant ACL.** Một result được tính cho user A có thể không an toàn để trả user B, ngay cả khi query string giống nhau.

### 22.3. Cache key do attacker điều khiển

Nếu user có thể tạo vô hạn query parameters khác nhau, cache sẽ có vô hạn keys, làm **cache pollution** và tăng memory cost. Normalize/cache only approved parameters, giới hạn cardinality, TTL và per-tenant cache admission.

### 22.4. Storage cost và output artifact lifecycle

Một job có thể sinh:

- File đầu ra chính.
- Thumbnail, preview, intermediate OCR.
- Temporary archives, multipart upload fragments.
- Search index vectors/derived data.
- Retries tạo thêm versioned objects.

Cần max output bytes, số artifact/job, prefix/object IAM, lifecycle TTL, multipart cleanup, retention owner và kiểm actual storage usage. Nếu worker crash, một janitor có quyền hẹp phải dọn temp artifacts theo policy.

### 22.5. Signed URLs cũng có quota và quyền

Một signed download URL có TTL dài có thể khiến hàng nghìn download song song tiêu egress, kể cả sau khi user logout. Xem xét:

- Object/action scope và TTL.
- Recipient access/edge authorization nếu cần thu hồi nhanh.
- Download rate/egress budgets và CDN behavior.
- Không ghi URL vào logs/traces ngoài nhu cầu.
- Không cấp URL nếu report chưa được phép nhận.

**Mã hóa HTTPS bảo vệ link khi truyền**, không ngăn bearer link bị sử dụng nhiều lần hoặc phát tán sau khi được cấp.

## 23. Thiết kế theo ưu tiên: fairness, SLO và giảm tác động

### 23.1. Không đánh đổi availability của chức năng sống còn

Ví dụ một hệ thống có:

- **Tier 0:** login/session validation, payment status, cancel job, health/control operations.
- **Tier 1:** đọc/xem tài liệu thường.
- **Tier 2:** generate report, OCR, reindex và AI.

Khi quá tải, có thể shed/reduce **Tier 2** trước để bảo vệ Tier 0/1. Đừng cho các báo cáo tùy chọn dùng hết database transaction pool hoặc key service requests khiến user không thể đăng nhập.

### 23.2. Priority phải có owner và budget

Một user trả phí có thể có trọng số scheduling cao hơn theo contract, nhưng không nên được đẩy lên `priority=emergency` bằng query param. Emergency capacity dành cho tác vụ cứu hộ cần permission độc lập, audit và total cap.

### 23.3. Fairness không nhất thiết mọi tenant bằng nhau

Một tenant lớn có gói capacity cao hơn có thể nhận nhiều slots hơn, miễn là:

- Không vượt **global budget** và làm hết capacity thiết yếu.
- Bảo đảm **minimum share hoặc bounded wait** cho tenant khác theo SLO.
- Tài nguyên thực tế được theo dõi, không chỉ số job.
- Thay đổi tier/weights có review và không làm mở quyền dữ liệu.

### 23.4. SLO và error budgets

Ví dụ SLO: `99.9% các request đọc tài liệu hợp lệ trả về dưới 1 giây`. Một heavy report không chỉ gây lỗi chính nó mà còn ăn **error budget** của đọc tài liệu. Khi tải cao, admission nên dựa trên các tín hiệu:

- Critical endpoint latency.
- DB connection pool saturation và lock wait.
- Worker CPU/memory/disk headroom.
- Queue age/processing delay.
- Provider rate limit remaining/cost burn.

**Không tự tăng số workers** khi bottleneck là DB hoặc provider đang throttling; auto-scaling có thể làm các nút cổ chai nặng hơn.

## 24. Quan sát, quota accounting và phát hiện lạm dụng

### 24.1. Metrics cần đo ở cả admission và execution

| Metric | Mục tiêu |
| --- | --- |
| Admitted/rejected jobs theo operation/tier | Biết mức độ chặn và trải nghiệm người dùng |
| Estimated vs actual cost units | Hiệu chỉnh estimator, phát hiện amplification |
| Quota utilization per tenant (ở hệ thống bảo mật) | Nhận diện noisy neighbors |
| In-flight jobs / queue backlog / oldest age | Quan sát pressure và starvation |
| CPU-seconds, memory peak, I/O bytes per job type | Tìm bottlenecks |
| DB query time, rows scanned, pool wait | Bảo vệ database |
| Provider requests/tokens/cost/429 rate | Tránh EDoS và retry storm |
| Job cancellation latency và cleanup success | Xác minh hủy thực sự giải phóng tài nguyên |
| Duplicate/retry count per logical job | Phát hiện client bug hoặc replay |
| Reservation leaks, reconciliation backlog | Phát hiện quota bị khóa hoặc hụt |
| Critical-path p95/p99 latency, error rate | Đảm bảo heavy jobs không làm chết tính năng thiết yếu |
| Security policy/limit overrides | Phát hiện nới quota trái phê duyệt |

### 24.2. Không dùng raw identifiers làm metric labels

`tenantId` và `userId` có thể là dữ liệu nhạy cảm; việc tạo một metric label cho **mỗi job ID/request ID** còn gây high cardinality và tăng chi phí monitoring. Có thể dùng nhóm operation/tier/status và phân tích per-tenant trong hệ thống audit/cost ledger được phân quyền.

### 24.3. Audit minh họa

```json
{
  "event": "resource_admission.decision",
  "requestId": "req-901",
  "actorId": "verified-user-17",
  "tenantId": "tenant-A",
  "operation": "report.generate",
  "estimatedUnits": 35,
  "tenantBudgetRemaining": 12,
  "decision": "DENY",
  "reason": "TENANT_BUDGET_EXCEEDED"
}
```

Các định danh và số liệu chi phí có thể là metadata nhạy cảm; áp dụng phân quyền, retention và data minimization. Không ghi raw token, file contents, signed URLs hoặc customer PII trong audit.

### 24.4. Phân biệt lạm dụng và khách hàng tăng trưởng

Một tenant có usage tăng đột ngột có thể là sự kiện hợp lệ. Điều tra dựa trên **quyền, historical usage, pattern, cost, SLO và business intent**; không tự khóa vĩnh viễn chỉ vì threshold.

Hành động tự động có thể là throttle, giảm concurrency, yêu cầu approval cho job lớn hoặc dùng gói trả phí đã thỏa thuận; các sự cố nguy hiểm cần kênh escalation rõ.

### 24.5. Báo động khi guardrail không còn hiệu lực

Nếu quota service/limiter unavailable và admission vẫn tăng, nếu worker chạy vượt deadline, nếu object temp cleanup thất bại hoặc provider cost tăng nhanh, hệ thống cần **alert theo hành vi thực**, không chỉ khi cấu hình `limit=20` được lưu thành công.

## 25. Threat modeling chuyên sâu: kết hợp các lỗ hổng

Một số kịch bản chỉ nguy hiểm khi nhiều ranh giới yếu xuất hiện cùng lúc.

### 25.1. BFLA + economic DoS

Viewer không có quyền `export-bulk` nhưng backend chỉ ẩn nút. Viewer gọi trực tiếp endpoint, tạo nhiều jobs đắt và đọc dữ liệu ngoài quyền. Khắc phục phải gồm **function authorization, resource authorization và cost admission**.

### 25.2. SSRF + cloud credential + egress

File processor nhận URL do client chỉ định, fetch metadata endpoint rồi dùng cloud credentials có quyền rộng để tạo tài nguyên hoặc đọc object storage. Chỉ giới hạn tốc độ HTTP không sửa được SSRF/least privilege. Cần destination policy, metadata controls và workload IAM hẹp.

### 25.3. Retry replay + quota leak

Client timeout rồi gửi lại bằng key mới; mỗi request reserve quota rồi worker crash, không release. Ngay cả khi provider không được gọi trùng, quota của tenant bị khóa, gây DoS nội bộ. Cần stable intent key, lifecycle recovery và expiration reconciliation.

### 25.4. Parser bomb + shared infrastructure

Attacker upload archive nhỏ, worker giải nén trước khi kiểm, đầy disk dùng chung với broker hoặc DB host. Một lỗi parser biến thành outage toàn hệ thống. Cần isolated ephemeral storage, incremental limits và infrastructure bulkheads.

### 25.5. Legitimate admin bị lộ token

Một admin có quyền chạy reindex; token bị lộ và attacker khởi tạo nhiều rebuild jobs. AuthZ đúng nhưng credential bị chiếm. **JIT permission, step-up, per-operation quota, approval, emergency kill switch và audit** hạn chế tác động còn lại.

### 25.6. Queue priority manipulation

Worker nhận priority tự khai từ message; attacker có quyền publish topic thấp nhưng đặt `priority=system-critical` làm các job của mình chiếm reserved pool. Priority/queue routing phải gắn với **producer identity và business policy**, không tin field tự khai.

## 26. Hành vi khi quá tải: fail securely và graceful degradation

Không thể bảo đảm mọi request tốn tài nguyên luôn được xử lý ngay khi có outage hoặc tấn công. **Graceful degradation** nghĩa là bảo vệ phần chức năng quan trọng và cung cấp trạng thái minh bạch, thay vì cho hệ thống dần mất kiểm soát.

### 26.1. Failure matrix

| Sự cố | Hành vi nên có | Phản ví dụ nguy hiểm |
| --- | --- | --- |
| Quota store timeout | Không nhận job nặng mới nếu không có fallback bounded đã duyệt | Mặc định unlimited |
| AuthN/Job Policy lỗi | Không cấp job/grant mới thiếu bằng chứng quyền | Coi private IP là admin |
| Queue đầy | Throttle/deny hoặc schedule trong capacity đã dành trước | Enqueue vô hạn |
| DB reporting pool hết | Dừng/giảm report jobs, bảo vệ critical pool | Mở thêm nhiều queries vô hạn |
| Provider trả 429 | Retry có backoff/budget hoặc defer job | Retry ngay 100 lần |
| Worker OOM | Mark unknown/recover, cleanup và giảm concurrency | Spawn worker khác không giới hạn |
| Parser vượt max bytes/pages | Dừng, cleanup, kết quả lỗi rõ | Tiếp tục parse để “cố hoàn tất” |
| Deadline hết | Cancel/hủy theo checkpoint và reconcile quota | Chỉ timeout client, job vẫn chạy mãi |
| Cancel request | Xác thực actor, đánh dấu và stop/release thật | Trả success rồi job tiếp tục |
| Idempotency ledger lỗi | Không tạo thêm duplicate intent nguy hiểm | Tạo key mới rồi enqueue |
| Cache outage | Bounded recompute hoặc shed load | Tính lại cùng key hàng nghìn lần |
| Multi-region partition | Có owner/capacity policy rõ, hạn chế admission | Hai vùng cùng nhận unlimited jobs |
| Metrics pipeline lỗi | Enforce limits độc lập telemetry | Tắt quota để giữ số liệu đẹp |
| Cloud budget alert | Giảm/đóng chức năng tùy chọn theo approved policy | Auto-scale vô hạn khiến bill tăng |

### 26.2. Graceful degradation có thứ tự

Ví dụ với Report Service:

1. Giảm page size hoặc preview depth **trong phạm vi đã cam kết**.
2. Từ chối một số report quá đắt với gợi ý chia khoảng thời gian hợp lệ.
3. Chuyển report sang scheduling khi capacity sẵn sàng nếu queue/backlog cho phép.
4. Dừng nhận bulk exports mới; vẫn cho tải kết quả đã có theo quyền.
5. Giữ status/cancel và incident-control APIs hoạt động trong reserved pool.
6. Nếu một hạ tầng shared quá tải đe dọa critical functions, shed toàn bộ optional jobs theo runbook.

Không tự **cắt dữ liệu đầu ra mà vẫn báo report hoàn chỉnh** nếu tính toàn vẹn nghiệp vụ yêu cầu đủ bản ghi. Nếu kết quả partial được cho phép, response/status phải công khai điều đó và có schema rõ.

### 26.3. Load shedding không tạo dữ liệu sai

Ví dụ một payment authorization không thể “trả approved” khi service bị overload mà chưa có xác nhận của provider. Một chức năng report có thể từ chối/defer; một transaction nhạy cảm có thể yêu cầu trạng thái `PENDING/UNKNOWN` và reconciliation, không được giả thành `SUCCEEDED` để tăng availability.

### 26.4. Cách trả lỗi có ảnh hưởng đến retry storm

Phản hồi quota nên có **machine-readable reason code**, retry guidance (khi có thể dựa trên thời điểm đáng tin), status URL cho job đang chạy, và lời nhắc dùng lại idempotency key.

Không phát `Retry-After: 0` cho mọi job quá tải nếu điều đó khiến clients retry đồng thời. Dùng bounded randomized backoff/jitter và không cung cấp các giá trị có thể bị client dùng mở rộng quyền hoặc dự đoán chính xác năng lực hệ thống.

## 27. Kiểm thử bảo mật và tải có kiểm soát

Một bài test “1000 requests/giây rồi nhìn CPU” chỉ kiểm bề nổi. Phải thử **tính công bằng, hard limits, side effects và dependency protection**. Tất cả load/fault injection chỉ chạy trong **sandbox hoặc phạm vi được ủy quyền**, có giới hạn tải và điều kiện dừng để không gây tác động production ngoài kế hoạch.

### 27.1. Ma trận negative tests

| STT | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Anonymous caller gọi report nặng | AuthN/abuse policy từ chối trước khi reserve |
| 2 | Viewer thiếu `report.generate` | Không enqueue, không DB scan, không external call |
| 3 | User tenant A yêu cầu report tenant B | DENY theo resource/tenant policy |
| 4 | Client tự gửi `estimatedCost: 0` | Server tự ước tính, không cấp quota rẻ |
| 5 | Report vượt max range/pages/bytes | Reject sớm, không chạy full scan |
| 6 | Một request có cost cao nhưng QPS thấp | Cost budget chặn dù rate limit QPS không chặn |
| 7 | Hai API replicas cùng reserve sát quota | Atomic quota check không oversubscribe |
| 8 | Nhiều keys khác nhau từ cùng actor | Per-actor/tenant quota vẫn chặn |
| 9 | Một idempotency key gửi lại đồng thời | Một job, một reservation |
| 10 | Cùng key nhưng payload khác | Conflict, không tạo job thứ hai |
| 11 | Key của tenant khác | Không dùng namespace hoặc xem result trái quyền |
| 12 | Per-IP quota bị phân tán nguồn | Global/tenant limits vẫn hoạt động |
| 13 | Nhiều user sau cùng NAT IP | User hợp lệ không bị chặn sai theo quota chung quá thô |
| 14 | Một tenant enqueue 10.000 reports | Pending/queue budget chặn, tenant khác vẫn có slots |
| 15 | Client gửi `priority=critical` | Priority không tăng nếu policy không cho |
| 16 | Queue capacity đầy | API trả throttle/deny, không ACK giả đã lưu |
| 17 | Report worker mất lease rồi resume | Stale write bị ngăn, không nhân đôi output |
| 18 | Worker crash sau reserve trước enqueue | Reconciler sửa reservation/job state |
| 19 | Worker crash sau output trước completion | Idempotency + cleanup xử lý đúng |
| 20 | DB reporting query vượt statement timeout | Query dừng, critical transaction pool còn capacity |
| 21 | Query trả 50 rows nhưng scan rất lớn | Query governor/budget phát hiện hoặc dừng |
| 22 | GraphQL nested list fan-out cao | Complexity/depth/row limits chặn |
| 23 | GraphQL aliases/batching vượt policy | Bị từ chối hoặc cost tính đầy đủ |
| 24 | Upload nén nhỏ giải nén vượt 2 GiB | Extraction dừng trước khi dùng hết disk |
| 25 | Archive có 1 triệu entries | File count/time/memory limits chặn |
| 26 | Parser gặp file malformed hoặc CPU loop | Sandbox deadline/CPU quota dừng |
| 27 | Document có external URL tới metadata endpoint | SSRF/egress policy chặn |
| 28 | OCR provider trả 429 liên tục | Backoff/circuit breaker, không retry storm |
| 29 | AI tool loop muốn chạy >5 steps | Tool-call budget dừng |
| 30 | User request tạo nhiều child jobs | Child tasks dùng chung parent cost budget |
| 31 | Quota Service unavailable | Không fail-open nhận job nặng |
| 32 | Policy Service unavailable | Không cấp mới job thiếu AuthZ |
| 33 | Report quá deadline, HTTP client ngắt | Worker bị cancel/giới hạn thật, không chạy vô hạn |
| 34 | User hủy job hợp lệ | Dừng/cleanup/release đúng thời điểm |
| 35 | User B cố cancel job A | DENY, không thay job state |
| 36 | Cache hot key hết TTL đồng loạt | Bounded recompute, không DB stampede |
| 37 | Cache key user kiểm soát có cardinality cao | Cache admission/memory cap chặn pollution |
| 38 | Signed URL bị tải nhiều lần | Theo egress/download policy, không cấp unlimited cost |
| 39 | Multi-region partition | Không vượt quota/global owner guarantee đã cam kết |
| 40 | Retry webhook/message cũ | Không enqueue report trùng trái contract |
| 41 | Cron admin chạy ngoài maintenance window | AuthZ/scheduling policy từ chối |
| 42 | User đòi xem full stack trace lỗi quota | Không lộ secrets, tenant data hoặc capacity nhạy cảm |
| 43 | Temp artifact tồn tại sau worker kill | Janitor/TTL cleanup trong chính sách |
| 44 | Autoscaling tăng workers lúc DB bottleneck | Global DB/worker budget vẫn không vượt |

### 27.2. Positive tests

1. User có quyền và đủ quota tạo report nhỏ → nhận `202`, job được xử lý, có trạng thái và tải file đúng quyền.
2. Retry cùng idempotency key sau timeout → nhận job cũ, không giữ thêm reservation.
3. Tenant A có backlog lớn nhưng tenant B vẫn chạy job nhẹ trong bounded wait/SLO.
4. User hủy job trước khi worker bắt đầu → job bị hủy, quota được settle/release theo contract.
5. Worker hoàn tất job đúng deadline/budget → outcome đúng, actual usage được ghi.
6. OCR provider phục hồi sau 429 → circuit breaker half-open, retry có giới hạn hoạt động.
7. Report lớn nhưng **trong giới hạn** được xử lý theo batch/streaming mà không cần giữ toàn bộ dataset trong RAM.
8. Admin vận hành có approval/JIT phù hợp chạy reindex trong isolated pool, không chặn chức năng thiết yếu.
9. Cache coalescing cho request trùng → vẫn trả kết quả đúng ACL của từng actor.
10. Khi load shedding active, status/cancel/login vẫn hoạt động nhờ reserved capacity.

### 27.3. Test concurrency qua API thật

```ts
describe("report admission under concurrency", () => {
  it("creates one job and one reservation for same intent", async () => {
    const principal = await fixtureUser("tenant-A", ["report.generate"]);
    const idemKey = "report-intent-test-451";
    const payload = { format: "pdf", from: "2026-01-01",
      to: "2026-01-31", includeAttachments: false };

    const [a, b] = await Promise.all([
      api.as(principal).createReport(payload, idemKey),
      api.as(principal).createReport(payload, idemKey)
    ]);

    expect(a.jobId).toBe(b.jobId);
    expect(await reportDb.countByIntent(idemKey)).toBe(1);
    expect(await quotaDb.reservationCountForIntent(idemKey)).toBe(1);
  });

  it("does not enqueue or reserve when unauthorized", async () => {
    const viewer = await fixtureUser("tenant-A", ["document.read"]);
    const before = await reportDb.countForTenant("tenant-A");
    const quotaBefore = await quotaDb.snapshot("tenant-A");

    await expect(
      api.as(viewer).createReport({
        format: "pdf", from: "2026-01-01",
        to: "2026-01-31", includeAttachments: true
      }, "unauthorized-test")
    ).rejects.toMatchObject({ status: 403 });

    expect(await reportDb.countForTenant("tenant-A")).toBe(before);
    expect(await quotaDb.snapshot("tenant-A")).toEqual(quotaBefore);
  });
});
```

Đoạn test là **pseudocode cho test runner/fixtures**, chưa phải bộ test chạy độc lập. Nó minh họa phải kiểm **business side effects và quota state**, không chỉ HTTP status. Với load testing, dùng DB/queue/provider sandbox và giới hạn rõ tổng tải.

### 27.4. Fault injection tại các thời điểm quan trọng

```text
T1: Sau AuthZ, trước cost estimation
T2: Sau atomic quota reserve, trước job insert
T3: Sau durable job/outbox commit, trước HTTP response
T4: Sau broker publish, trước mark-dispatched
T5: Sau worker claim, trước DB query
T6: Giữa batch lớn và lúc cancel signal tới
T7: Sau provider charge/response mơ hồ, trước usage settlement
T8: Sau ghi output object, trước completion + signed link
T9: Khi two regions cùng nhận workload sát quota
T10: Khi quota store unavailable và request burst xuất hiện
T11: Khi DB pool saturation và critical traffic vẫn hoạt động
T12: Khi worker lease hết hạn nhưng worker cũ resume
```

Với mỗi checkpoint, xác nhận **không vượt quota, không tạo duplicate side effects, không thất lạc job đã nhận, và critical service vẫn nằm trong giới hạn bảo vệ**. Không cần giả định mọi sự cố đều trả về cùng HTTP code.

### 27.5. Mutation test cho cơ chế bảo vệ

Trong sandbox được phép, tạm thay:

- Bỏ function permission `report.generate`.
- Bỏ quota check hoặc nới max input pages.
- Cho estimator tin `estimatedCost` từ client.
- Bỏ unique constraint của idempotency ledger.
- Tắt per-tenant concurrency limit.
- Bỏ cancel signal propagation hoặc max job deadline.
- Cho provider retry vô hạn khi 429.
- Cho upload extractor ghi file trước khi check bytes.
- Cho GraphQL query depth/cost không giới hạn.
- Cho quota store outage trả `ALLOW`.

**Ít nhất một test/policy gate phải phát hiện mỗi đột biến**. Nếu bộ test vẫn xanh, hệ thống chưa chứng minh được điều kiện availability thiết yếu.

### 27.6. Đánh giá thực tế nhưng không gây sự cố

Không dùng tool để bắn tải lớn vào production hoặc endpoints không được phép. Test nên có:

- Sandbox/isolated tenant và dữ liệu synthetic.
- Giới hạn QPS, cost units, tổng requests và duration **ngay trong load generator**.
- Kill switch, người phụ trách, thời gian test, rollback plan.
- Theo dõi SLO, DB pool, queue, provider sandbox và chi phí.
- Bắt đầu nhỏ, nâng dần có kiểm soát, dừng khi guardrail bị vượt.

Mục tiêu là **chứng minh admission/backpressure**, không phải tìm cách làm sập hệ thống đang phục vụ người dùng.

## 28. Bài thực hành: Report Service bị lạm dụng trong SaaS nhiều tenant

### 28.1. Hiện trạng

```text
Internet users
     |
     v
WAF: 100 requests/IP/second
     |
     v
API Gateway: AuthN only
     |
     v
Report API -- POST /reports/generate
     |
     +--> PostgreSQL (same pool as login/payment)
     +--> Queue (unbounded)
     +--> PDF Workers (auto-scale unlimited)
                 |
                 +--> OCR Provider (pay per page)
                 +--> Object Storage (versioned, no TTL)
                 +--> Email Provider

Hiện trạng rủi ro:
  1. Quota chỉ đếm jobs/ngày, không tính CPU/rows/pages.
  2. Mọi user đã login đều có thể export-bulk.
  3. tenantId/priority/estimatedCost lấy từ request body.
  4. Một job có thể xử lý mọi document từ năm 2010.
  5. PDF worker tải toàn bộ attachments vào RAM.
  6. Search query không giới hạn wildcard, sort và OFFSET.
  7. GraphQL có nested export/report mutation không có cost limit.
  8. Client retry với idempotency key mới sau timeout.
  9. Queue không giới hạn pending jobs/tenant, FIFO chung.
 10. Worker visibility timeout thấp hơn thời gian xử lý report.
 11. Retry OCR không có backoff, provider thường trả 429.
 12. DB pool dùng chung, một report chiếm nhiều connections.
 13. Khi Redis quota lỗi, API mặc định cho phép.
 14. Worker OOM không cleanup temporary files/reservations.
 15. User nhấn cancel chỉ đổi UI, worker vẫn chạy.
 16. Signed download URL sống 30 ngày, không có egress quota.
 17. Cloud auto-scaling không có spend cap.
 18. Metrics chỉ ghi API latency, không theo actual job cost.
```

### 28.2. Yêu cầu thiết kế

1. **Vẽ data-flow/trust boundaries** và phân loại ít nhất 12 nguồn gây resource amplification.
2. **Tách quyền:** document read, report generate, export-bulk, job cancel, report download, quota admin, provider credentials.
3. **Thiết kế admission:** quota per actor/tenant/global, cost units, max job cost, concurrency và queue cap.
4. **Lập model cost:** rows, attachments, PDF pages, OCR pages và output bytes; phân biệt estimated/actual.
5. **Sửa request schema:** bỏ tenant/priority/cost tự khai, dùng verified context và giới hạn khoảng ngày/file/pages.
6. **Thiết kế report job lifecycle:** durable state, outbox, idempotency, reservation/settlement, cancellation/reconciliation.
7. **Bảo vệ DB:** scoped query/indexes, query timeout, connection pool và cách bảo vệ transaction/login.
8. **Fair scheduler:** tenant A gửi 500 jobs nhưng tenant B vẫn được chạy trong SLO.
9. **Xử lý OCR 429:** retry budget, jitter, circuit breaker và provider global cap.
10. **Bảo vệ uploads/PDF:** streaming, parser sandbox, max output/temp bytes và cleanup.
11. **Sửa GraphQL và search:** complexity/depth/query costs và chức năng cho phép.
12. **Xử lý Redis outage:** fail securely, fallback có giới hạn nếu được duyệt và runbook khôi phục.
13. **Thiết kế spend cap:** hạ tầng, provider và egress costs; tránh autoscaling không giới hạn.
14. **Thiết kế quan sát:** admission decisions, actual CPU/pages/bytes/cost, queue age, critical-path SLO và abuse alerts.
15. **Viết test:** ít nhất 12 negative tests, 6 positive tests và 3 crash/fault-injection scenarios.
16. **Ghi ADR:** so sánh sync report, async queue, quota by QPS, cost-aware admission và bulkhead isolation.

### 28.3. Hướng giải tham khảo

**Thiết kế đích:** Gateway xác thực user, Report Use Case kiểm `report.generate`/`export-bulk` cùng tenant/resource/approval. Admission Service nhận server-verified principal và schema chuẩn hóa, tính bounded estimated cost, dùng ledger để reserve quota và lưu job/outbox atomically. Scheduler triển khai per-tenant fair queues và per-job hard budget; workers xử lý batch/stream, deadline/cancellation, container CPU/RAM/storage limits và provider cap.

**Database:** Reporting queries tách pool/replica hoặc workload group khi cần; max rows, query timeout, keyset pagination và scoped projections. Không được để báo cáo chặn hoàn toàn login/payment.

**Recovery:** Retry cùng idempotency key nhận job cũ. Visibility lease đủ và gia hạn có điều kiện; worker stale không được publish output. Khi crash, reconciler tìm reservations mồ côi, dọn file tạm, đối chiếu provider usage. DLQ không chứa raw PII/credential dư.

**Khi quá tải:** Từ chối hoặc defer optional reports, cung cấp trạng thái và retry guidance phù hợp; status/cancel/login được ưu tiên. Khi quota/PDP không thể xác minh, không nhận job nặng unlimited. Spend cap/provider quota chặn economic abuse.

**Bằng chứng:** Tenant A không chiếm hết global slots; một report vượt page/output budget bị dừng; đồng thời duplicate chỉ tạo một job; worker crash không rò quota; OCR 429 không làm retry storm; user chưa có quyền không tạo side effect; critical SLO được duy trì trong tải test có kiểm soát.

**Rủi ro còn lại:** Estimator có thể thiếu chính xác và workload có pattern mới. Tenant hợp lệ vẫn có thể tiêu hết phần quota của mình; provider/outbox/DB partition có thể tạo backlog, buộc hệ thống giảm availability của tác vụ tùy chọn. Cần liên tục cập nhật cost model, audit, capacity và emergency response.

## 29. Migration từ xử lý đồng bộ sang cơ chế bảo vệ tài nguyên

Một hệ thống legacy có thể thực hiện PDF/CSV export ngay trong HTTP handler, không có quota theo cost, không có cancellation. Đừng chỉ thêm một `sleep` hoặc một counter trong process rồi coi đó là giải pháp.

### 29.1. Lộ trình theo rủi ro

**Bước 1 — Inventory:** Liệt kê các chức năng tốn tài nguyên ở REST, GraphQL, RPC, queue, batch, scheduled jobs và admin tools. Ghi nguồn dữ liệu, provider, side effects, owner và đường bypass.

**Bước 2 — Đo baseline:** Ghi CPU-seconds, peak RAM, DB queries/rows scanned, queue wait, output bytes, provider requests/cost và p95/p99 latency theo business operation, với telemetry không chứa PII.

**Bước 3 — Định nghĩa product contract:** Giới hạn job, concurrency, thời gian chờ, quota, SLA/SLO, output size và khả năng cancel/resume. Có thông báo rõ cho user khi request vượt ngưỡng.

**Bước 4 — Đặt input caps:** Giới hạn page size, date range, filters, upload bytes và parser expansion. Viết negative tests trước khi tăng capacity.

**Bước 5 — Sửa AuthN/AuthZ:** Chia quyền `read`, `generate`, `export-bulk`, `cancel` và `quota-admin`; tenant/resource được xác minh ở nơi sở hữu dữ liệu.

**Bước 6 — Thêm admission/budget:** Server-side cost estimation, quota theo tenant/principal/operation và global guardrail. Không cho lỗi quota store thành unlimited allow.

**Bước 7 — Chuyển sang async job:** Lưu durable job + reservation/outbox, worker concurrency bounded, status/cancel/download APIs có quyền.

**Bước 8 — Bảo vệ dependencies:** Query governor/DB pool isolation, provider rate/cost cap, worker CPU/RAM/ephemeral storage limits, output TTL/cleanup.

**Bước 9 — Scheduler fairness:** Đặt per-tenant pending/in-flight caps, weights/priority theo policy và bounded backlog. Thử case noisy neighbor.

**Bước 10 — Idempotency/recovery:** Client retry cùng intent key, worker lease/fencing, reconciliation sau crash và bộ test fault injection.

**Bước 11 — Rollout từng phần:** Theo dõi admitted/rejected jobs, SLO, actual cost vs estimate, latency và số khách hàng bị chặn sai. Không phát hành unlimited override để tránh xử lý khiếu nại.

**Bước 12 — Loại legacy bypass:** REST v1/GraphQL/CLI/scheduled task đều phải qua guardrails hoặc có ngoại lệ được phê duyệt, owner, deadline, logging.

**Bước 13 — Kiểm tra sau deploy:** Đối chiếu actual rate/quotas, service IAM, DB connection limits, provider budgets, worker resource usage và khả năng cancellation.

### 29.2. API sync sang async: thay đổi kỳ vọng

Trước:

```text
POST /export → giữ HTTP connection 5 phút → trả PDF
```

Sau:

```text
POST /export → validate + authorize + reserve + persist job → 202/jobId
GET  /export/{jobId} → status/ETA nếu có bằng chứng hợp lý
POST /export/{jobId}/cancel → cancel theo quyền
GET  /export/{jobId}/file → download theo resource policy
```

Không tự hứa “ETA 30 giây” nếu scheduler/queue có thể bị overload; có thể hiển thị trạng thái và thông tin hàng đợi phù hợp mà không đoán thời gian cụ thể.

### 29.3. Tránh double charge và double reservation khi migration

Nếu client cũ vẫn gửi request trực tiếp v1 nhưng v2 dùng idempotency, cần thiết kế cùng **logical intent key/domain invariant**. Không cho một action được thực hiện hai lần vì mỗi route dùng ledger riêng hoặc worker gọi provider qua đường cũ.

### 29.4. Bảo đảm rollback không mở lại lỗ hổng

Một lỗi quota rollout có thể ảnh hưởng khách hàng thật. Rollback tốt là quay về một **giới hạn bảo thủ đã biết**, chứ không đưa tất cả report về unlimited synchronous handler. Nếu phải có ngoại lệ, nó cần scope nhỏ, TTL, phê duyệt và báo động.

### 29.5. Khả năng tương thích với clients

Client cũ có thể không xử lý `202/429/503` hoặc status URL. Cần document error codes/retry behavior, hỗ trợ version contract và đo tác động trước enforcement; tuy nhiên **không cho client cũ bỏ qua hard resource caps** khi yêu cầu có nguy cơ gây mất availability.

## 30. Architecture Decision Record (ADR) mẫu

```text
ADR-119: Chống resource-exhaustion abuse cho Report/Export Service

Bối cảnh:
- Hệ thống SaaS đa tenant có search, report, PDF/OCR, export và AI.
- Một request có thể phát sinh chi phí cao ở DB, worker, storage,
  external providers, không phản ánh bằng QPS tại API.
- Tenant ồn ào, token bị chiếm, retry storm hoặc parser bomb có thể
  làm mất availability và tăng chi phí ảnh hưởng các tenant khác.
- Legacy endpoints xử lý đồng bộ, queue có thể không giới hạn và
  công việc nặng chia sẻ DB pool với các API thiết yếu.

Quyết định:
- Mọi chức năng tốn tài nguyên phải có owner và resource budget
  cho input complexity, CPU, RAM, wall time, I/O, output và provider
  cost tương ứng với use case.
- AuthN, function/resource AuthZ, schema validation và admission
  phải được cưỡng chế ở use-case/service boundary, không chỉ UI
  hoặc WAF/IP rate limit.
- Áp dụng cost-weighted quotas theo principal/tenant/operation,
  global capacity cap và per-job hard limit; identity lấy từ nguồn
  đã xác minh, không từ tenantId/cost/priority do client tự khai.
- Admission dùng atomic quota reservation, durable job state và
  idempotency key theo logical intent. Job + outbox/usage state
  được duy trì nhất quán, có reconciler cho crash/failover.
- Heavy tasks chạy async trong bounded queue/worker pools với
  scheduling công bằng theo tenant, reserved critical capacity và
  cancellation/deadlines được truyền xuống dependencies.
- Search/GraphQL/DB có query complexity, max page/rows/time và
  giới hạn fan-out. Parser/upload dùng streaming/sandbox và
  max uncompressed bytes/pages/frames/nesting/storage.
- DB reporting traffic, provider calls và external egress có
  capacity limits riêng; không tự scale unlimited khi bottleneck
  nằm ở shared DB/provider.
- Retry dùng backoff, jitter, maximum attempts, retry budget và
  idempotency; broker redelivery không tạo duplicate side effects.
- Output artifacts có max bytes, access policy, TTL, temp cleanup;
  signed URLs và download/egress có phạm vi được duyệt.
- Quota/Policy Service lỗi không tạo unlimited allow. Khi quá tải,
  shed optional jobs trước, bảo vệ status/cancel/login và
  các đường nghiệp vụ thiết yếu.
- Monitor estimated/actual cost, admitted/rejected, fairness,
  pending age, DB saturation, external usage, spending và
  policy override; audit không thu thập raw secrets/PII dư.
- Negative tests, concurrency tests, provider-fault tests và
  bounded load tests là điều kiện trước rollout.

Phương án cân nhắc:
- Chỉ tăng kích thước cluster và bật autoscaling.
- Chỉ dùng WAF limit theo IP hoặc một mức QPS cho mọi endpoint.
- Cho report chạy đồng bộ với timeout tại Gateway.
- Thêm Redis counter theo user nhưng không có durable job/quota state.
- Cost-aware admission + bounded async workers + fair scheduling
  + dependency isolation + runtime enforcement (được chọn).

Lý do:
- Chi phí thực của một request thay đổi lớn theo input và fan-out.
- Quota QPS hoặc IP không đủ chống low-rate high-cost abuse.
- Bounded queues và fair shares giảm noisy-neighbor impact.
- Isolation giữ các chức năng thiết yếu hoạt động khi report overload.
- Durable reservation/idempotency ngăn retry hoặc crash làm vượt
  quota, tạo duplicate jobs hoặc khóa nhầm capacity.

Đánh đổi:
- Có thêm latency lập lịch/queue và không phải report nào trả ngay.
- Cost estimation không hoàn hảo, cần actual usage accounting.
- Cần quản lý quota period, leases, job state, cancellation và
  reconciliation, tăng độ phức tạp vận hành.
- Một số heavy jobs hợp lệ bị từ chối hoặc phải chia nhỏ/đặt lịch.
- Global capacity và single-owner semantics có thể giảm availability
  của optional work khi gặp network partitions.
- Chi phí giám sát, provider sandbox và kiểm thử tải tăng.

Tiêu chí chấp nhận:
- User thiếu quyền hoặc sai tenant không tạo job/quota reservation.
- Cost estimate bị client thao túng không vượt server policy.
- Hai request cùng logical intent chỉ tạo một job/reservation.
- Đồng thời nhiều replicas không vượt per-tenant/global admission cap
  theo consistency guarantee đã chọn.
- Một tenant tải cao không cạn DB/worker slots của critical APIs.
- Parser/upload/GraphQL/DB quá hạn bị giới hạn và cleanup đúng.
- Provider 429/timeouts không gây retry storm hoặc charge dư.
- Worker crash/cancel/stale lease không giữ quota/temp artifacts vô hạn.
- Quota/Policy Service outage không fail-open.
- Positive tests chứng minh report hợp lệ, status/cancel và các
  thao tác thiết yếu vẫn hoạt động dưới tải test được ủy quyền.
- Monitoring/alerts phát hiện quota bypass, high cost burn,
  backlog starvation và drift của actual runtime limits.

Rủi ro còn lại:
- Estimator có thể đánh giá thấp workload mới, cần runtime cap
  và cập nhật cost model từ thực tế.
- Provider hoặc DB chung có thể tiếp tục là dependency bottleneck;
  một số công việc tùy chọn có thể bị từ chối khi outage.
- Actor hợp lệ vẫn có thể tiêu hết quota đã được cấp; cần billing,
  anomaly detection, approvals và tối ưu định kỳ.
- Control plane, quota ledger và scheduler là điểm tập trung cần
  hardening, backups, least privilege, audit và runbook phục hồi.
```

## 31. Checklist review chống abuse trước triển khai

### 31.1. Mục đích, quyền và trust boundaries

- [ ] Đã liệt kê toàn bộ chức năng nặng: search, report, export, bulk update, OCR, upload, image/video, AI, admin maintenance và external API.
- [ ] Có sơ đồ data flow và trust boundaries từ client tới DB, queue, worker, storage và provider.
- [ ] Mỗi operation có owner, quyền truy cập, dữ liệu xử lý và SLO phù hợp.
- [ ] Đã tách `read` khỏi `export-bulk`, `generate`, `quota-admin` và `job.cancel` khi mức rủi ro khác nhau.
- [ ] AuthN/AuthZ và tenant/resource scope được kiểm trước khi reserve quota hoặc đọc dữ liệu.
- [ ] Không coi token hợp lệ, IP private hay mTLS là quyền tiêu thụ CPU/provider vô hạn.
- [ ] Principal/tenant/workload/cost/priority dùng trong quota được lấy từ nguồn tin cậy, không từ body/header tự khai.
- [ ] Các đường REST, GraphQL, gRPC, WebSocket, queue, scheduled job và CLI dùng chính sách tương đương tại use-case boundary.
- [ ] Admin override/JIT cho heavy maintenance có scope, TTL, phê duyệt, audit và budget giới hạn.

### 31.2. Input và complexity

- [ ] Có max request body, page size, date range, batch size và number of requested resources.
- [ ] Search có query depth/length, wildcard, sort/filter allowlist và max rows scanned/time phù hợp.
- [ ] GraphQL có depth/complexity/alias/batch fan-out limits và resolver cost metering.
- [ ] Database query có scoped predicates, indexes, bounded results, timeout và connection/pool protection.
- [ ] Upload/archives có limits trên **uncompressed bytes, entry count, nesting, pixels/frames/pages**, không chỉ file size.
- [ ] Parser/OCR chạy sandbox có CPU/RAM/wall time/temp storage quotas và egress policy.
- [ ] Tool-using AI có max input/output tokens, model tier, tool calls, recursion/deadline và cost limits.
- [ ] Preflight cost estimator tự có budget nhỏ, không chạy full query để “ước tính” load.
- [ ] Runtime đo actual usage và có hard cap cho những trường hợp estimator sai.
- [ ] Không có recursive child tasks hoặc requests tạo budget mới không giới hạn.

### 31.3. Admission và quota

- [ ] Có request rate, cost-weighted rate, concurrent jobs, pending jobs và daily/period budget khi phù hợp.
- [ ] Quota theo actor, tenant, operation và global capacity, không chỉ IP.
- [ ] Có chính sách đối với anonymous/bot/Sybil accounts mà không gây chặn nhầm quá mức.
- [ ] Rate/quota limits áp dụng atomic trên nhiều replicas/regions theo consistency guarantees đã chọn.
- [ ] Global slots và reserved critical capacity không bị tenant lớn chiếm hết.
- [ ] Quota store không fail-open; fallback nếu có được phê duyệt và bị giới hạn rõ.
- [ ] Estimated costs không tin dữ liệu do client tự gửi; quota reservation gắn với verified identity/job.
- [ ] Reservation, durable job và outbox được ghi atomically hoặc có recovery protocol chứng minh nhất quán.
- [ ] Duplicate logical requests không được reserve thêm hoặc enqueue nhiều lần.
- [ ] Cùng key nhưng payload khác bị từ chối, key scope không rò result chéo principal/tenant.
- [ ] Có settlement/reconciliation cho crash, cancel, timeout và quota period rollover.
- [ ] Actual usage và provider cost không vượt hard budget ngoài chính sách đã phê duyệt.

### 31.4. Queue, workers và fairness

- [ ] Queue/pending budget bị giới hạn theo tenant, bytes/cost và global cap.
- [ ] Scheduler có fair share/weighted fairness, hạn chế starvation và head-of-line blocking.
- [ ] Worker concurrency theo tenant/operation/provider, với reserved slots cho chức năng thiết yếu.
- [ ] Visibility timeout/lease/retry semantics phù hợp job dài, có dedup và stale worker handling.
- [ ] Có fencing/conditional transitions ở nơi thực thi side effects khi cần.
- [ ] Retry có max attempts, elapsed-time/retry budget, backoff/jitter và DLQ.
- [ ] Poison messages không được retry vô hạn hoặc chứa raw secrets dư trong DLQ.
- [ ] Deadline/cancel signal được propagate đến DB, loops, parser, provider và output stages.
- [ ] Hủy job giải phóng tài nguyên thực, không chỉ đổi trạng thái UI.
- [ ] Worker OOM/crash có cleanup/reconciler cho temp files, object versions và quota reservations.
- [ ] CPU/RAM/ephemeral-storage limits ở runtime/container không bị vô hiệu hóa bởi autoscaling.

### 31.5. Dependency và chi phí

- [ ] DB reporting pool/queries không cạn capacity của login/payment/critical requests.
- [ ] Có circuit breaker/bulkhead khi provider/DB lỗi; không tự fallback sang nguồn không được phê duyệt.
- [ ] Provider OCR/email/AI có quota, concurrency, spend cap và retry budget độc lập.
- [ ] Khi provider trả 429/503, client không tạo retry storm.
- [ ] Object output có max size, số artifacts, prefix IAM, TTL và multipart cleanup.
- [ ] Signed URL/downloads có recipient/resource scope, TTL và egress/throttling policy khi cần.
- [ ] Cache stampede, key cardinality và stale content security đã được đánh giá.
- [ ] Auto-scaling có capacity/spend guardrails; không dùng tăng worker vô hạn thay admission.
- [ ] Có policy ưu tiên/SLO theo loại chức năng, không tự để client đặt `priority=critical`.
- [ ] Khi shed load, kết quả không bị trả sai trạng thái `SUCCEEDED` hoặc âm thầm bỏ dữ liệu.

### 31.6. Observability, kiểm thử, vận hành

- [ ] Đã đo baseline p95/p99, CPU-seconds, RAM peak, DB time/rows, queue age, output bytes và provider usage.
- [ ] Có metrics admitted/rejected, estimated/actual cost, quota usage, stuck jobs và cancellation latency.
- [ ] Critical-path SLO được theo dõi riêng và không bị heavy jobs làm suy giảm vượt ngưỡng kiểm thử.
- [ ] Metrics không chứa raw token/PII hoặc ID có cardinality cao trong labels.
- [ ] Audit ghi verified actor, tenant, operation, reason code và execution outcome ở phạm vi phù hợp.
- [ ] Có alert cho quota bypass, autoscaling cost burn, provider 429 spikes, queue starvation và reservations mồ côi.
- [ ] Negative tests chứng minh AuthZ/complexity/quota/concurrency/fail-secure chặn **trước** side effect.
- [ ] Positive tests chứng minh người dùng hợp lệ vẫn tạo, hủy, theo dõi và tải report theo quyền.
- [ ] Test concurrency qua nhiều instances kiểm actual reservations/jobs, không chỉ HTTP responses.
- [ ] Test crash/fault injection ở DB commit, broker publish, worker lease, provider response và quota store outage.
- [ ] Mutation/config tests phát hiện khi bỏ limit, tăng priority hoặc bật fail-open.
- [ ] Load test được cho phép, có synthetic data, kill switch và giới hạn tổng requests/cost.
- [ ] Operation/resource budget và ngoại lệ được ghi trong ADR với owner, deadline và rollback an toàn.
- [ ] Có incident runbook cho resource exhaustion, noisy-neighbor, economic abuse và nhà cung cấp không khả dụng.

## 32. Câu hỏi tự đánh giá

1. Vì sao một request có AuthN/AuthZ hợp lệ vẫn có thể gây Denial of Service?
2. Abuse của chức năng tốn tài nguyên khác một DDoS volumetric thông thường ở điểm nào?
3. EDoS là gì, và vì sao auto-scaling không luôn bảo vệ hệ thống?
4. Những tài nguyên nào có thể cạn khi tạo báo cáo PDF hoặc chạy OCR?
5. Tại sao giới hạn QPS theo IP không bảo vệ tốt một SaaS đa tenant khỏi low-rate high-cost requests?
6. Vì sao rate limiting theo tenant, user, operation và global cap cần được kết hợp?
7. Một token hợp lệ có tự cấp quyền tiêu thụ vô hạn CPU, provider tokens hay DB connections không?
8. Chức năng `report.generate` và `report.export-bulk` có thể cần quyền nào khác nhau?
9. Vì sao estimated cost do client gửi không được dùng làm quyết định quota?
10. Cost units cần cân nhắc những chiều nào ngoài số request?
11. Nếu estimator dự đoán sai 10 lần, lớp runtime nào giúp không vượt ngân sách?
12. Hard limit, soft threshold, daily quota, concurrency limit và pending queue limit khác nhau thế nào?
13. Vì sao hai API replicas cùng kiểm quota mà không có atomic reserve có thể vượt budget?
14. Idempotency key ngăn double-submit như thế nào và không ngăn việc attacker tạo nhiều keys khác nhau ra sao?
15. Quota reservation, job insert và outbox cần liên hệ transaction/recovery như thế nào?
16. Khi worker crash trước khi completion, vì sao không thể release quota chỉ dựa vào client timeout?
17. FIFO queue chung có thể tạo head-of-line blocking giữa tenants như thế nào?
18. Weighted fair scheduling có ý nghĩa gì, và tại sao priority không được tin từ request body?
19. Bulkhead isolation bảo vệ chức năng thiết yếu như login/payment ra sao?
20. Tại sao tách DB connection pool chưa chắc ngăn report chiếm hết CPU/I/O của cùng database instance?
21. Visibility timeout ngắn hơn thời gian xử lý job có thể tạo duplicate processing ra sao?
22. Lease timeout có tự chặn stale worker ghi output không? Fencing cần được kiểm ở đâu?
23. Vì sao cancel HTTP request không chứng minh worker đã dừng?
24. Deadline per-hop khác overall job deadline ở điểm nào?
25. Khi quota store hoặc Policy Service lỗi, hành vi fail-secure cần là gì?
26. Vì sao Retry-After bằng 0 cho mọi request quá tải có thể làm tình trạng tệ hơn?
27. Khi OCR provider trả 429, backoff, jitter, circuit breaker và retry budget hỗ trợ nhau như thế nào?
28. Một search chỉ trả 50 rows có thể gây tải database cực cao như thế nào?
29. Deep pagination, wildcard và sort không có index có những rủi ro gì?
30. GraphQL nested lists có thể nhân fan-out như thế nào dù mỗi `first` riêng lẻ hợp lệ?
31. Vì sao chỉ giới hạn GraphQL query depth chưa đủ nếu resolver có chi phí khác nhau?
32. Một file nén nhỏ có thể làm cạn disk/memory ra sao? Cần giới hạn ở những giai đoạn nào?
33. SSRF trong parser có liên quan thế nào đến resource abuse và lộ cloud credentials?
34. Một ứng dụng AI cần kiểm những budgets nào về tokens, tool calls, context và model tiers?
35. Prompt injection có được phép thay đổi max tool steps hoặc egress policy không? Vì sao?
36. Cache stampede và cache pollution khác nhau thế nào?
37. Signed download URL có thể làm tăng egress cost dù file đã tạo xong ra sao?
38. Hạn chế concurrency và spend cap có thay thế nhau được không?
39. Vì sao cần reserved capacity cho status/cancel và những operations thiết yếu?
40. Một user muốn chạy reindex khẩn cấp cần được bảo vệ bằng những quyền, approval và budgets nào?
41. SLO và error budget giúp xác định thứ tự load shedding thế nào?
42. Khi Shed optional report work, có nên báo report thành công dù chưa xử lý đủ dữ liệu không?
43. Test nào chứng minh một tenant có 10.000 jobs không làm tenant khác bị đói vô hạn?
44. Một HTTP 429 có đủ chứng minh quota được thực thi đúng nếu job đã enqueue trước đó không?
45. Bạn sẽ làm gì khi actual usage gấp ba estimated cost?
46. Sau worker OOM, những trạng thái và tệp nào cần được reconcile/cleanup?
47. Trong active-active multi-region, eventual-consistent quota caches có thể gây oversubscription nào?
48. Metrics nào giúp phát hiện một request ít nhưng tiêu CPU/DB/provider cost rất lớn?
49. Khi phân tích resource abuse, vì sao audit không nên ghi raw input/PII hoặc dùng job ID làm metric label?
50. Hãy nêu năm tiêu chí chấp nhận của ADR về chống abuse chức năng tốn tài nguyên.

**Ghi nhớ:** **Chống abuse của chức năng tốn tài nguyên** không chỉ là chặn request quá nhanh. Đây là thiết kế để mỗi **actor, tenant, operation và job** chỉ được dùng tài nguyên trong **quyền và ngân sách cho phép**, ngay cả khi input bất thường, retry, worker crash hoặc nhà cung cấp gặp lỗi. Hãy kết hợp **AuthN/AuthZ, input/complexity bounds, cost-aware admission, quota và concurrency atomic, bounded queue, fair scheduling, backpressure, runtime hard limits, cancellation, idempotency, dependency isolation và fail securely**. Đo cả **chi phí thực tế, tác động lên tenant khác và SLO của chức năng thiết yếu**, rồi chứng minh các bất biến bằng negative tests, fault injection và load tests có kiểm soát. Một hệ thống an toàn không để một chức năng được phép nhưng tốn kém làm mất availability của toàn bộ nền tảng.
