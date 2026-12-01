# Một tích hợp chậm làm nghẽn toàn bộ hàng đợi công việc

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một workflow self-service thường phải gọi nhiều hệ thống: source control, CI/CD, cloud API, Kubernetes, secrets, ticketing, identity và service catalog. Để developer không phải chờ một request đồng bộ kéo dài, IDP thường đưa các tác vụ vào queue và xử lý bằng worker bất đồng bộ.

Queue giúp tách thời điểm tiếp nhận yêu cầu khỏi thời điểm hoàn tất, nhưng không tự động cách ly sự cố. Nếu tất cả job dùng chung một hàng đợi và một nhóm worker, một integration chậm có thể giữ worker quá lâu, làm backlog tăng, khiến job của những integration khỏe mạnh cũng phải chờ. Khi đó, một dependency có vấn đề biến thành sự cố diện rộng của IDP.

Tình huống này thường được gọi là **head-of-line blocking** hoặc queue contention. Bài học chính là thiết kế queue, worker pool và dependency boundary để sự chậm trễ của một integration không lan truyền tới mọi workflow. Cần kết hợp timeout, concurrency limit, backpressure, circuit breaker, retry budget, queue isolation và khả năng quan sát theo dependency.

## 1. Bối cảnh sự cố trong IDP

Giả sử IDP có một queue chung tên `provisioning-jobs`. Worker lấy job từ queue và thực hiện các bước tạo repository, gọi cloud API, cấp secret, tạo namespace, cấu hình DNS và đăng ký service catalog.

Một ngày, hệ thống ITSM hoặc CMDB bên ngoài bắt đầu phản hồi rất chậm. Mỗi request mất 90 giây thay vì 2 giây. Worker phải chờ response trước khi tiếp tục workflow. Trong khi đó, các request mới vẫn được nhận vào queue.

Ban đầu, developer chỉ thấy tạo environment lâu hơn. Sau đó, backlog tăng, worker pool bị chiếm hết bởi các job đang chờ ITSM, và cả workflow không liên quan cũng không được xử lý. Một request tạo preview environment vốn chỉ cần Kubernetes và catalog vẫn bị kẹt phía sau job đang gọi ITSM.

### Dấu hiệu thường gặp

- Queue depth tăng liên tục dù số lượng request mới không tăng đáng kể.
- Tuổi của job cũ nhất (oldest message age) tăng nhanh.
- Worker utilization đạt gần 100%, nhưng throughput hoàn tất giảm.
- Thời gian chờ trong queue tăng mạnh hơn thời gian xử lý thực tế.
- Nhiều workflow ở trạng thái `RUNNING` hoặc `WAITING_EXTERNAL` lâu bất thường.
- Các integration khỏe mạnh có latency bình thường khi gọi trực tiếp nhưng job của chúng vẫn chờ.
- Retry count và timeout count tăng ở nhiều workflow.
- Developer tạo request mới nhưng không nhận được kết quả trong SLO.

### Tác động

| Nhóm | Tác động |
|---|---|
| Developer | Provisioning, preview environment và deploy bị chậm hoặc timeout |
| Platform team | Backlog tăng, khó phân biệt lỗi từng dependency với lỗi toàn platform |
| Service team | Không tạo được môi trường phục vụ review hoặc kiểm thử |
| Operations | Alert tăng, manual intervention và retry nhiều hơn |
| Cost | Worker chạy lâu, request trùng và resource chờ dở dang có thể tăng chi phí |
| Reliability | Một integration yếu làm giảm availability của nhiều capability |

## 2. Cách một integration chậm làm nghẽn queue

Một queue chung thường được thiết kế với giả định mỗi job có thời gian xử lý tương đối đồng đều. Khi một loại job có thời gian chờ dependency lớn hơn nhiều, nó chiếm worker lâu hơn và giảm số job mà pool có thể hoàn tất.

### Luồng lan truyền

~~~mermaid
flowchart TD
    REQ["Developer requests"] --> Q["Shared work queue"]
    Q --> W["Shared worker pool"]
    W --> A["Fast integration jobs"]
    W --> S["Slow integration jobs"]
    S --> EXT["Slow external API"]
    EXT -->|"Long wait / timeout"| W
    W -->|"Workers occupied"| BACKLOG["Queue backlog grows"]
    BACKLOG --> FASTWAIT["Fast jobs wait behind slow jobs"]
    FASTWAIT --> SLO["IDP workflow SLO breached"]
~~~

### Head-of-line blocking

Head-of-line blocking xảy ra khi job ở đầu hàng hoặc các job chiếm worker làm các job khác phải chờ, dù chúng không phụ thuộc vào cùng integration chậm.

Ví dụ:

1. Queue nhận 100 job, trong đó 70 job cần gọi ITSM.
2. ITSM tăng latency từ 2 giây lên 90 giây.
3. 20 worker cùng lấy các job ITSM và bị giữ trong thời gian chờ.
4. 30 job preview environment không cần ITSM không còn worker để chạy.
5. Queue depth tăng và tuổi job cũ nhất vượt SLO.

Nếu queue FIFO, job phía sau chờ do thứ tự. Nếu worker pool chung, ngay cả khi queue có scheduler tốt, worker vẫn có thể bị chiếm bởi dependency chậm. Hai vấn đề này liên quan nhưng không giống nhau: queue ordering quyết định job nào được lấy trước; worker isolation quyết định loại job nào có thể chiếm tài nguyên xử lý.

### Queue stability và throughput

Một queue ổn định khi tốc độ xử lý trung bình đủ lớn so với tốc độ job đến. Với một worker pool có `c` worker, mỗi worker có service rate trung bình `μ`, tổng năng lực lý thuyết xấp xỉ `c × μ` nếu workload độc lập và không bị giới hạn bởi dependency.

Gọi:

- `λ`: tốc độ job đến (jobs/second).
- `c`: số worker đồng thời.
- `μ`: tốc độ xử lý trung bình của một worker (jobs/second).
- `ρ`: mức sử dụng worker pool.

Có thể mô tả gần đúng:

\[
\rho = \frac{\lambda}{c\mu}
\]

Khi `ρ` tiến gần 1, thời gian chờ thường tăng rất nhanh. Nếu `ρ ≥ 1` trong một khoảng thời gian đủ dài, backlog không thể tự giảm vì job đến nhanh hơn khả năng xử lý.

Integration chậm làm giảm `μ` hiệu dụng. Một pool từng có khả năng xử lý 20 job/giây có thể tụt xuống dưới 1 job/giây nếu worker dành phần lớn thời gian chờ API bên ngoài.

### Little's Law

Little's Law liên hệ số lượng công việc trung bình trong hệ thống với throughput và thời gian lưu lại:

\[
L = \lambda W
\]

Trong đó `L` là số job trung bình trong hệ thống, `λ` là throughput ổn định và `W` là thời gian trung bình một job ở trong hệ thống. Khi thời gian chờ tăng, số job đang nằm trong queue hoặc đang chạy cũng tăng. Vì vậy, chỉ nhìn queue depth mà không xem throughput và latency sẽ khó hiểu được nguyên nhân.

## 3. Phân biệt queue wait, execution time và dependency latency

Một workflow có tổng thời gian dài không nhất thiết worker xử lý chậm. Cần tách các khoảng thời gian:

- **Queue wait:** từ lúc job được enqueue tới lúc worker bắt đầu xử lý.
- **Execution time:** thời gian worker thực hiện logic và gọi dependency.
- **Dependency latency:** thời gian chờ từng hệ thống ngoài.
- **Retry delay:** thời gian chờ giữa các lần thử lại.
- **Approval wait:** thời gian chờ con người phê duyệt.
- **Post-processing:** thời gian ghi kết quả, cập nhật catalog và gửi notification.

Ví dụ một workflow mất 6 phút:

| Thành phần | Thời gian |
|---|---:|
| Queue wait | 240 giây |
| Provisioning logic | 15 giây |
| ITSM API | 90 giây |
| Retry/backoff | 10 giây |
| Catalog update và notification | 5 giây |
| **Tổng** | **360 giây** |

Trong ví dụ này, phần lớn thời gian là queue wait, nhưng nguyên nhân gốc là worker pool bị giữ bởi dependency chậm. Chỉ tối ưu code provisioning sẽ không giải quyết được tình trạng.

### Instrumentation cần có

Mỗi job nên ghi timestamp và duration cho các mốc:

- Accepted/created.
- Enqueued.
- Dequeued/started.
- Mỗi dependency call start/end.
- Retry scheduled/retried.
- Waiting for approval/event.
- Completed/failed/cancelled.

Dùng `jobId`, `workflowId`, `correlationId`, `integrationName` và `attempt` để nối log, metric và trace. Không dùng identifier có cardinality không giới hạn làm metric label; giữ chi tiết đó trong trace hoặc log có kiểm soát.

## 4. Nguyên nhân thiết kế thường gặp

### Một queue cho mọi loại workload

Provisioning, metadata sync, notification, audit export và periodic reconciliation có profile latency khác nhau. Đặt chung một queue khiến workload nền có thể cạnh tranh với tác vụ developer đang chờ.

### Một worker pool cho mọi integration

Worker dùng chung concurrency budget. Một API chậm có thể chiếm toàn bộ worker, dù các dependency khác vẫn khỏe.

### Không có timeout hoặc timeout quá dài

HTTP client không đặt timeout có thể giữ connection và worker rất lâu. Timeout 5 phút cho một API thường không phù hợp với request synchronous hoặc workflow có SLO vài phút.

### Retry không giới hạn

Khi integration chậm, job timeout rồi retry ngay. Lưu lượng mới cộng với retry làm dependency càng quá tải, đồng thời tăng queue backlog.

### Không có concurrency limit theo dependency

Một worker pool lớn có thể gửi hàng trăm request cùng lúc tới hệ thống ngoài. Nếu provider có rate limit hoặc capacity thấp, IDP tự khuếch đại sự cố.

### Workflow giữ worker trong lúc chờ

Worker có thể giữ slot trong lúc đợi approval, webhook hoặc thời gian chờ dài. Những khoảng chờ này nên được biểu diễn bằng trạng thái workflow bền vững, để worker giải phóng slot và tiếp tục khi có event.

### Không phân loại lỗi

Timeout, HTTP 429, HTTP 5xx, permission denied và invalid request có hành vi phục hồi khác nhau. Retry mọi lỗi như nhau sẽ làm tình hình tệ hơn.

## 5. Tách queue và worker pool theo dependency/capability

Biện pháp quan trọng nhất là tạo bulkhead để sự cố của một integration không chiếm toàn bộ năng lực xử lý.

### Queue isolation

Có thể tách queue theo:

- Integration: `itsm-jobs`, `scm-jobs`, `cloud-provisioning-jobs`.
- Capability: `environment-create`, `catalog-sync`, `notification`.
- Priority: interactive, standard, background.
- Tenant/team: khi cần bảo đảm fairness và isolation.
- Workload class: latency-sensitive và batch.

Không nhất thiết tạo queue riêng cho từng tenant nếu số lượng quá lớn. Có thể dùng partition, routing key hoặc scheduler có quota theo tenant.

### Worker pool isolation

Mỗi queue hoặc nhóm dependency quan trọng có worker pool và concurrency budget riêng. Nếu ITSM chậm, worker của ITSM bị giới hạn và không thể lấy hết slot của Kubernetes provisioning hoặc catalog.

~~~mermaid
flowchart TD
    IN["IDP workflow requests"] --> ROUTER["Job router"]
    ROUTER --> Q1["SCM queue"]
    ROUTER --> Q2["Cloud / Kubernetes queue"]
    ROUTER --> Q3["ITSM queue"]
    ROUTER --> Q4["Catalog / notification queue"]
    Q1 --> W1["SCM worker pool"]
    Q2 --> W2["Provisioning worker pool"]
    Q3 --> W3["ITSM worker pool (bounded)"]
    Q4 --> W4["Background worker pool"]
    W1 --> SCM["Source control"]
    W2 --> CLOUD["Cloud / Kubernetes"]
    W3 --> ITSM["ITSM API"]
    W4 --> CAT["Catalog / notification"]
~~~

### Giới hạn số queue

Quá nhiều queue cũng làm tăng độ phức tạp: routing, dashboards, deployment, capacity planning và recovery. Nên tách theo failure domain và đặc điểm latency, không tạo queue chỉ vì mỗi team muốn một tên riêng.

### Bulkhead sizing

Concurrency limit nên dựa trên:

- Rate limit và capacity được provider công bố.
- Latency percentile của dependency.
- Số worker/CPU/memory khả dụng.
- SLO của workflow.
- Tỷ lệ request thực tế theo capability.
- Mức độ quan trọng và blast radius.

Không đặt concurrency quá cao chỉ để giảm queue wait; điều đó có thể làm dependency quá tải và tăng latency cho tất cả consumer.

## 6. Đặt timeout theo budget của workflow

Timeout cần được đặt ở nhiều lớp và phải nhất quán với deadline tổng của workflow.

Ví dụ workflow có deadline 120 giây:

- Queue wait budget: 20 giây.
- Identity/policy check: 5 giây.
- Cloud API: 30 giây.
- ITSM call: 10 giây.
- Catalog update: 5 giây.
- Retry/recovery reserve: 20 giây.
- Response/notification reserve: 5 giây.
- Phần còn lại làm buffer.

Không nên để mỗi adapter tự đặt timeout dài hơn deadline của workflow. Một child call không thể được phép chạy vô hạn khi parent workflow đã hết hạn.

### Timeout phải truyền theo deadline

Khi workflow bắt đầu, tạo deadline tuyệt đối hoặc remaining time budget. Mỗi bước nhận phần thời gian còn lại, thay vì khởi tạo timeout mới độc lập. Nếu còn 3 giây trong deadline, adapter không nên bắt đầu một request có timeout 30 giây.

### Phân biệt timeout theo thao tác

- Read-only query có thể retry nếu lỗi tạm thời.
- Create/update cần idempotency hoặc query state trước retry.
- Delete cần kiểm tra resource generation và kết quả trước khi gửi lại.
- Long-running operation nên trả operation ID và theo dõi bất đồng bộ.
- Human approval không nên giữ worker; workflow chuyển sang trạng thái chờ.

## 7. Retry có kiểm soát và retry budget

Retry giúp vượt qua lỗi tạm thời, nhưng retry không phải cách xử lý mặc định cho mọi failure.

### Phân loại lỗi

| Lỗi | Hành vi gợi ý |
|---|---|
| Connection reset/transient network | Retry có backoff và giới hạn |
| HTTP 429 | Tôn trọng `Retry-After`, giảm concurrency |
| HTTP 500/502/503/504 | Retry có budget nếu operation an toàn |
| HTTP 400/422 | Không retry; sửa input hoặc contract |
| HTTP 401 | Refresh credential theo flow; giới hạn lần thử |
| HTTP 403 | Không retry mù; kiểm tra permission/policy |
| HTTP 404 | Tùy operation; có thể là trạng thái hợp lệ hoặc resource sai |
| Timeout sau side effect | Query trạng thái trước khi retry |
| Provider overload | Backoff, circuit breaker và load shedding |

### Exponential backoff và jitter

Một chiến lược minh họa:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^n) + jitter
\]

Jitter giúp các worker không retry cùng một lúc sau khi dependency hồi phục. Có thể dùng full jitter, ví dụ random delay trong khoảng từ 0 tới exponential cap.

### Retry budget

Đặt giới hạn số lần retry theo job và tổng retry traffic theo dependency. Ví dụ:

- Tối đa 3 lần retry cho lỗi transient.
- Không retry lỗi validation hoặc authorization.
- Tôn trọng `Retry-After` của provider.
- Khi retry budget cạn, chuyển job sang failed/review hoặc DLQ theo policy.
- Giới hạn tỷ lệ retry so với request mới trong một cửa sổ.

Retry phải được quan sát riêng để nhận ra khi throughput thực tế đang bị tiêu hao bởi request lặp.

## 8. Circuit breaker để ngừng gọi dependency đang lỗi

Circuit breaker theo dõi kết quả gọi dependency và tạm ngừng request khi tỷ lệ lỗi hoặc latency vượt ngưỡng.

### Các trạng thái

- **Closed:** request được gửi bình thường; breaker theo dõi lỗi.
- **Open:** request bị chặn nhanh để tránh tiếp tục làm quá tải dependency.
- **Half-open:** cho phép một số request thử nghiệm để xác định dependency đã hồi phục chưa.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Error/latency threshold exceeded
    Open --> HalfOpen: Cooldown elapsed
    HalfOpen --> Closed: Probe succeeds
    HalfOpen --> Open: Probe fails
~~~

### Circuit breaker cần được scope đúng

Breaker nên gắn với dependency endpoint hoặc operation phù hợp. Nếu một operation của ITSM bị lỗi nhưng endpoint read-only vẫn khỏe, breaker toàn bộ ITSM có thể chặn quá rộng. Ngược lại, breaker chỉ theo từng URL quá chi tiết có thể không bảo vệ được shared capacity.

### Fallback

Fallback phải có semantics rõ:

- Có thể dùng cached metadata nếu độ mới phù hợp.
- Có thể tiếp nhận request và đánh dấu `WAITING_EXTERNAL`.
- Có thể bỏ qua notification phụ trợ nếu không ảnh hưởng core workflow.
- Không được bỏ qua approval hoặc security policy bắt buộc.
- Không được báo provisioning thành công khi dependency quan trọng chưa xác nhận.

## 9. Backpressure, admission control và load shedding

Backpressure ngăn hệ thống nhận công việc nhanh hơn năng lực xử lý. Nếu không có backpressure, queue có thể tăng không giới hạn và gây cạn bộ nhớ, storage hoặc worker capacity.

### Admission control

Trước khi nhận job, kiểm tra:

- Queue depth và oldest message age.
- Concurrency đang dùng ở dependency liên quan.
- Rate limit và circuit breaker state.
- Tenant/team quota.
- Workflow deadline và priority.
- Khả năng lưu job bền vững.

Nếu hệ thống quá tải, có thể:

- Trả `429 Too Many Requests` hoặc `503 Service Unavailable` kèm retry guidance.
- Giữ request ở trạng thái accepted nhưng xếp lịch sau nếu API contract hỗ trợ.
- Từ chối workload nền trước workload interactive.
- Giới hạn request mới theo tenant.
- Giảm batch size hoặc tạm dừng periodic sync.

### Không enqueue vô hạn

Queue cần giới hạn dung lượng hoặc có policy lưu trữ. Khi chạm ngưỡng, phải có hành vi rõ: reject, defer, shed low-priority hoặc yêu cầu client retry. Không để queue storage đầy rồi gây lỗi dây chuyền cho mọi workflow.

### Load shedding

Khi overload, bỏ hoặc trì hoãn công việc ít quan trọng có thể bảo vệ tác vụ cốt lõi. Ví dụ, tạm dừng catalog enrichment hoặc analytics export để ưu tiên provisioning request của developer. Cần xác định trước workload nào có thể defer và workload nào bắt buộc.

## 10. Fairness và priority scheduling

Một team gửi lượng lớn job có thể chiếm capacity của các team khác. Ngoài queue isolation, IDP cần chính sách fairness.

### Các chiến lược

- **FIFO:** đơn giản, nhưng job chậm hoặc tenant lớn có thể ảnh hưởng job khác.
- **Priority queue:** xử lý job quan trọng trước, nhưng có nguy cơ starvation cho low priority.
- **Weighted fair queuing:** chia capacity theo weight giữa tenant/team hoặc workload class.
- **Per-tenant concurrency:** giới hạn số job đồng thời của mỗi team.
- **Aging:** tăng priority của job chờ quá lâu để tránh starvation.
- **Round-robin:** luân phiên giữa các queue hoặc tenant.

### Thiết kế priority

Priority nên dựa trên mục đích và SLO, không dựa vào người gọi có quyền tùy ý tự nâng. Có thể phân lớp:

| Priority | Ví dụ | Quy tắc |
|---|---|---|
| Critical | Security revocation, emergency recovery | Capacity reserved, audit nghiêm ngặt |
| Interactive | Developer đang chờ provision hoặc deploy | Ưu tiên latency |
| Standard | Service lifecycle request | Fair scheduling |
| Background | Metadata sync, enrichment, analytics | Có thể defer khi overload |

Không nên cho mọi request production tự động thành Critical. Quy tắc phân loại cần được policy kiểm soát và audit.

## 11. Tách workflow chờ external event khỏi worker execution

Một lỗi phổ biến là worker giữ slot trong lúc đợi hệ thống ngoài hoàn tất tác vụ. Ví dụ, worker gọi CI để chạy build 15 phút và chờ response; hoặc chờ ITSM approval trong vài giờ.

### Durable asynchronous workflow

Worker nên thực hiện bước khởi tạo, lưu operation state và giải phóng slot. Khi webhook hoặc polling event cho biết kết quả, workflow engine enqueue bước tiếp theo.

~~~mermaid
sequenceDiagram
    participant D as Developer
    participant API as IDP API
    participant Q as Queue
    participant W as Worker
    participant CI as CI system
    participant E as Event handler
    D->>API: Request environment
    API->>Q: Enqueue workflow step
    API-->>D: 202 Accepted + workflowId
    Q->>W: Start build
    W->>CI: Trigger build
    CI-->>W: Execution ID
    W->>Q: Save WAITING_EXTERNAL state
    Note over W: Worker slot is released
    CI->>E: Build completed webhook
    E->>Q: Enqueue continuation
    Q->>W: Resume workflow
    W-->>API: Update workflow status
~~~

### Lợi ích

- Worker không bị giữ trong thời gian chờ dài.
- Có thể scale riêng event handler và worker pool.
- Workflow có thể survive process restart.
- Developer nhận workflow ID và theo dõi trạng thái.
- Có thể timeout, cancel hoặc resume theo state machine.

### Contract API

API có thể trả:

~~~json
{
  "workflowId": "wf-9d31",
  "status": "ACCEPTED",
  "statusUrl": "/api/workflows/wf-9d31",
  "createdAt": "2026-12-01T10:00:00Z"
}
~~~

`202 Accepted` chỉ xác nhận request đã được nhận bền vững. Nó không có nghĩa environment đã sẵn sàng. Portal cần hiển thị trạng thái và thời gian cập nhật để tránh người dùng gửi request trùng.

## 12. Idempotency, ordering và duplicate delivery

Khi queue hoặc provider gặp lỗi, message có thể được giao nhiều lần. Workflow phải an toàn khi xử lý lại.

### Idempotency key

Một request có thể mang `idempotencyKey` ổn định. Backend lưu kết quả theo key và trả lại trạng thái cũ nếu client gửi lại cùng yêu cầu. Key cần gắn với principal/scope và payload hash để tránh dùng lại cho request khác.

### Idempotent step

Mỗi step nên:

- Kiểm tra resource đã tồn tại trước khi tạo.
- Dùng immutable resource ID thay vì chỉ dùng tên.
- Ghi operation state trước/sau side effect.
- Query provider khi response timeout.
- Không lặp side effect nếu kết quả trước đã xác minh.
- Có version/generation check khi update/delete.

### Event ordering

Webhook có thể đến trễ hoặc sai thứ tự. Dùng event ID, sequence/version và provider timestamp để từ chối update cũ. Nếu provider không cung cấp ordering, handler nên query observed state trước khi ghi trạng thái cuối.

### Outbox và inbox

Transactional outbox giúp ghi business state và event cần phát trong cùng transaction ở hệ thống kiểm soát được database. Inbox/deduplication store giúp consumer ghi nhận event đã xử lý. Các pattern này giảm rủi ro mất hoặc xử lý lặp event khi process crash.

## 13. Dead-letter queue và xử lý poison message

Một số job sẽ thất bại vĩnh viễn hoặc lặp lỗi vì payload sai. Nếu cứ retry, chúng chiếm worker và làm tăng backlog.

### Khi nào đưa vào DLQ?

- Hết retry budget.
- Payload không hợp lệ hoặc schema version không hỗ trợ.
- Dependency trả lỗi không retry được.
- Workflow cần người vận hành xem xét.
- Event không thể xử lý sau khi kiểm tra consistency.

DLQ record nên giữ job ID, workflow ID, failure class, attempt count, timestamps, dependency, schema version và reference tới log/trace. Không đưa secret hoặc payload nhạy cảm vào DLQ nếu không cần thiết.

### Replay an toàn

Trước khi replay:

1. Xác định nguyên nhân lỗi đã được khắc phục.
2. Kiểm tra side effect đã xảy ra hay chưa.
3. Kiểm tra resource generation và current state.
4. Xác nhận idempotency.
5. Chọn replay theo batch nhỏ.
6. Theo dõi duplicate, failure và queue age.

Không replay toàn bộ DLQ ngay khi provider vừa hồi phục. Replay lớn có thể tạo một đợt tải mới và tái diễn sự cố.

## 14. Rate limiting theo dependency và tenant

Rate limit bảo vệ cả IDP lẫn hệ thống tích hợp. Cần tách quota theo provider, operation, credential, tenant hoặc account tùy semantics của API.

### Provider-aware limiter

- Tôn trọng quota và `Retry-After`.
- Dùng token bucket hoặc leaky bucket nếu phù hợp.
- Giới hạn concurrency riêng với request rate.
- Chia budget giữa interactive và background traffic.
- Giảm tốc khi latency hoặc 429 tăng.
- Không để một tenant dùng hết quota của toàn platform.

### Phối hợp rate limit và worker pool

Worker concurrency giới hạn số request đang chạy; rate limiter giới hạn số request trong một cửa sổ. Hai cơ chế bổ sung nhau. Một dependency có latency cao cần concurrency thấp hơn ngay cả khi rate limit theo phút còn nhiều.

## 15. Quan sát queue và dependency

Dashboard cần cho biết job đang chờ ở đâu, dependency nào đang gây chậm và capacity nào đã bị chiếm.

### Queue metrics

| Metric | Ý nghĩa |
|---|---|
| Queue depth | Số job đang chờ |
| Oldest message age | Tuổi job chờ lâu nhất |
| Enqueue rate | Tốc độ job đến |
| Dequeue/start rate | Tốc độ worker nhận job |
| Completion throughput | Số job hoàn tất mỗi giây/phút |
| Queue wait p50/p95/p99 | Phân bố thời gian chờ |
| Execution duration | Thời gian thực thi |
| In-flight jobs | Số job đang chạy |
| Worker saturation | Mức sử dụng worker/concurrency |
| Retry rate | Tỷ lệ job phải retry |
| DLQ count | Số job cần xử lý thủ công |
| Rejection/load-shed rate | Số request bị defer hoặc từ chối |

### Dependency metrics

- Request rate và concurrency.
- Latency p50/p95/p99 theo operation.
- Timeout, 429, 5xx và connection error rate.
- Circuit breaker state.
- Retry budget consumption.
- Provider quota remaining nếu có.
- Connector/agent availability.

### Workflow metrics

- End-to-end completion time.
- Success/failure/cancelled/partial completion.
- Time spent per step.
- Số lần manual intervention.
- Workflow age theo trạng thái.
- SLO attainment theo capability và tenant.

### Tránh dashboard đánh lừa

Queue depth có thể thấp vì worker đang giữ nhiều job in-flight. Ngược lại, queue depth cao có thể bình thường trong batch window nếu oldest age và completion SLO vẫn đạt. Luôn xem queue depth cùng throughput, oldest age, in-flight và end-to-end latency.

## 16. Alerting và SLO cho queue-based workflow

Alert nên gắn với tác động tới developer và khả năng phục hồi, không chỉ cảnh báo một metric tăng ngắn hạn.

### Alert gợi ý

- Oldest message age vượt ngưỡng SLO trong nhiều cửa sổ liên tiếp.
- Completion throughput thấp hơn enqueue rate đủ lâu.
- Queue depth tăng nhanh và không có dấu hiệu giảm.
- Worker pool của một integration đạt concurrency cap liên tục.
- Dependency latency p95/p99 hoặc timeout vượt ngưỡng.
- Retry budget bị tiêu thụ nhanh.
- DLQ tăng bất thường.
- Workflow interactive vượt deadline.
- Provider quota 429 tăng.

### SLO theo capability

Ví dụ:

| Capability | SLI | SLO minh họa |
|---|---|---|
| Create preview environment | Tỷ lệ workflow hoàn tất trong deadline | 95% trong 5 phút |
| Create repository | Tỷ lệ request hoàn tất đúng hạn | 99% trong 2 phút |
| Metadata sync | Tuổi dữ liệu chưa đồng bộ | 95% cập nhật trong 10 phút |
| Production deployment request | Tỷ lệ request được tiếp nhận bền vững | 99.9% trong 30 giây |

Các con số chỉ minh họa. SLO cần dựa trên user expectation, dependency và criticality. Không nên đặt một SLO chung cho mọi workflow nếu semantics và thời gian chờ khác nhau.

## 17. Runbook xử lý sự cố integration chậm

Khi queue backlog tăng, operator cần nhanh chóng xác định dependency gây nghẽn, bảo vệ các workflow còn khỏe và tránh làm tình hình nặng hơn.

### Triage

1. Xác nhận symptom qua oldest message age, queue wait và completion throughput.
2. Phân nhóm job theo integration/capability/tenant.
3. Xác định worker pool nào đang saturated và các dependency call nào kéo dài.
4. Kiểm tra provider latency, 429, 5xx, timeout và quota.
5. Xác định có retry storm hoặc worker đang chờ external event không.
6. Đánh giá workflow nào bị ảnh hưởng và mức độ SLO breach.

### Mitigation

- Mở circuit breaker hoặc giảm concurrency với dependency lỗi.
- Tạm dừng enqueue background/batch job không khẩn cấp.
- Chuyển dependency chậm sang queue/worker pool riêng nếu đã có đường an toàn.
- Tăng worker chỉ khi bottleneck là worker capacity và dependency còn đủ capacity.
- Defer các bước không cốt lõi, giữ workflow ở trạng thái chờ có thể tiếp tục.
- Thông báo trạng thái và retry guidance cho developer.
- Tránh replay DLQ hoặc retry hàng loạt trong lúc provider còn quá tải.

### Recovery

1. Xác nhận dependency ổn định qua probe có giới hạn.
2. Mở circuit breaker theo half-open/canary.
3. Khôi phục concurrency từ từ.
4. Ưu tiên job interactive cũ theo fairness/aging.
5. Replay DLQ theo batch nhỏ sau khi kiểm tra idempotency.
6. Theo dõi queue age, throughput và duplicate side effect.
7. Đóng incident khi backlog giảm và SLO phục hồi.

### Sơ đồ xử lý

~~~mermaid
flowchart TD
    ALERT["Queue age / latency alert"] --> TRIAGE["Group by dependency and worker pool"]
    TRIAGE --> DEP{"One dependency saturated?"}
    DEP -->|Yes| LIMIT["Open breaker / lower concurrency"]
    DEP -->|No| CAP["Check worker capacity and enqueue rate"]
    LIMIT --> SHED["Defer low-priority work"]
    CAP --> SHED
    SHED --> RECOVER["Probe dependency and restore gradually"]
    RECOVER --> BACKLOG{"Backlog and SLO recovered?"}
    BACKLOG -->|No| TRIAGE
    BACKLOG -->|Yes| REVIEW["Review retries, DLQ and side effects"]
    REVIEW --> CLOSE["Close incident and record actions"]
~~~

## 18. Thiết kế capacity và kiểm thử tải

Queue architecture cần được kiểm thử với latency distribution và failure mode thực tế, không chỉ với happy path.

### Kịch bản load test

- Dependency latency tăng gấp 5, 20 và 50 lần.
- Provider trả 429/503 theo từng đợt.
- Connection timeout sau khi provider đã thực hiện side effect.
- Webhook bị mất, duplicate hoặc đến sai thứ tự.
- Một tenant gửi burst gấp nhiều lần bình thường.
- Worker process restart khi đang xử lý.
- Queue broker chậm hoặc unavailable.
- DLQ replay đồng thời với request mới.
- Một integration bị outage trong khi integration khác vẫn khỏe.

### Điều cần quan sát

- Queue wait và oldest message age theo workload.
- Throughput khi một dependency chậm.
- Worker saturation và isolation.
- Request rate tới provider.
- Retry amplification.
- Duplicate resource/operation.
- Recovery time sau khi provider hồi phục.
- Fairness giữa tenant/team.

### Capacity planning

Không nên chỉ tăng số worker theo backlog. Cần xác định bottleneck:

- Nếu CPU worker cao, có thể cần thêm worker hoặc tối ưu code.
- Nếu worker chủ yếu chờ HTTP, tăng worker có thể tăng load lên provider.
- Nếu provider rate-limited, cần giảm concurrency và phân bổ quota.
- Nếu queue broker bottleneck, cần xem partition, storage và consumer pattern.
- Nếu job chờ approval, cần durable workflow thay vì giữ worker.

## 19. Ví dụ cấu hình queue và dependency policy

Ví dụ minh họa:

~~~yaml
apiVersion: platform.example/v1
kind: QueuePolicy
metadata:
  name: idp-integration-isolation
spec:
  queues:
    - name: provisioning-interactive
      workerPool: provisioning-workers
      maxConcurrency: 20
      priority: interactive
      maxQueueAgeSeconds: 120
    - name: itsm-integration
      workerPool: itsm-workers
      maxConcurrency: 3
      priority: standard
      maxQueueAgeSeconds: 300
    - name: catalog-background
      workerPool: background-workers
      maxConcurrency: 5
      priority: low
      deferWhenPlatformBusy: true
  dependencies:
    itsm:
      timeoutSeconds: 8
      maxAttempts: 3
      retryableStatusCodes: [429, 500, 502, 503, 504]
      respectRetryAfter: true
      circuitBreaker:
        failureThreshold: 5
        openSeconds: 30
      rateLimit:
        requestsPerSecond: 4
        burst: 8
  admission:
    maxPendingJobs: 10000
    rejectWhenStorageFull: true
~~~

Đây là mô hình minh họa, không phải schema chuẩn của một queue product. Hệ thống thực tế cần định nghĩa semantics của priority, retry budget, maxQueueAge, per-tenant quota, breaker window và hành vi khi queue đầy. `maxConcurrency` phải được hiệu chỉnh với capacity của provider và worker.

### Ví dụ giới hạn worker theo dependency

~~~text
on job received:
    if deadline_expired(job):
        mark_expired(job)
        stop

    if circuit_breaker_open(job.integration):
        reschedule_with_jitter(job)
        release_worker
        stop

    acquire_dependency_permit(job.integration)
    call_dependency(timeout = remaining_deadline(job))
    release_dependency_permit

    if transient_failure and retry_budget_available(job):
        schedule_retry_with_backoff_and_jitter(job)
    else:
        persist_step_result(job)
~~~

Pseudo-code nhấn mạnh rằng worker phải giải phóng permit và slot khi reschedule hoặc chờ external event. Code production cần xử lý cancellation, lease expiry, worker crash và idempotency.

## 20. Những quyết định kiến trúc cần ghi lại

Với mỗi integration quan trọng, nên có decision record:

- Queue/partition nào xử lý job?
- Worker pool và concurrency limit là bao nhiêu?
- Timeout budget và workflow deadline?
- Rate limit theo provider, tenant và operation?
- Retryable error class, max attempts và retry budget?
- Circuit breaker scope, threshold và recovery probe?
- Fallback nào được phép, bước nào không được bỏ qua?
- Idempotency key và duplicate handling?
- DLQ owner, retention và replay procedure?
- SLO, dashboard, alert và runbook?
- Cách defer/cancel và xử lý request khi overload?

Các giá trị phải có owner, lý do, bằng chứng từ load test và lịch review. Không nên để timeout hoặc concurrency chỉ là default ngầm trong thư viện HTTP.

## 21. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Một queue và worker pool cho mọi integration | Dependency chậm làm nghẽn toàn platform | Queue/worker isolation theo failure domain |
| Timeout quá dài hoặc không có timeout | Worker bị giữ, in-flight tăng | Deadline và timeout budget theo workflow |
| Retry ngay, không giới hạn | Retry storm và provider overload | Exponential backoff, jitter và retry budget |
| Tăng worker khi provider đã quá tải | Tăng concurrency và làm dependency chậm hơn | Rate limit và dependency-aware concurrency |
| Worker chờ approval hoặc webhook | Slot bị chiếm dù không có công việc CPU | Durable workflow và event continuation |
| Không phân loại lỗi | Retry cả 4xx hoặc permission failure | Error taxonomy và retry policy |
| Không có idempotency | Duplicate resource hoặc side effect | Idempotency key và provider state check |
| DLQ replay toàn bộ cùng lúc | Tạo burst mới và tái diễn outage | Replay theo batch, rate và canary |
| Chỉ đo queue depth | Không biết throughput hay queue age | Kết hợp oldest age, latency, in-flight và completion |
| Priority không có aging/fairness | Low-priority job bị starvation | Weighted fairness và priority aging |
| Circuit breaker toàn cục quá rộng | Chặn cả operation còn khỏe | Scope theo dependency operation |
| Queue không giới hạn | Storage exhaustion và failure dây chuyền | Admission control, capacity cap và load shedding |
| Không có runbook | Operator tăng worker hoặc retry sai cách | Triage theo dependency, mitigation và recovery |

## Câu hỏi tự kiểm tra

1. Head-of-line blocking trong queue của IDP là gì?
2. Vì sao một integration chậm có thể làm các job không liên quan cũng phải chờ?
3. Queue wait, execution time và dependency latency khác nhau như thế nào?
4. Queue stability liên quan ra sao tới arrival rate, service rate và worker concurrency?
5. Little's Law giúp giải thích backlog và thời gian chờ thế nào?
6. Queue isolation và worker pool isolation giải quyết hai vấn đề khác nhau nào?
7. Timeout budget cần được truyền qua các bước workflow ra sao?
8. Vì sao retry không giới hạn có thể làm sự cố nghiêm trọng hơn?
9. Circuit breaker có những trạng thái nào và nên được scope thế nào?
10. Backpressure, admission control và load shedding bảo vệ platform ra sao?
11. Fairness, priority và aging giúp tránh starvation giữa các team như thế nào?
12. Làm thế nào để worker giải phóng slot khi chờ webhook hoặc approval?
13. Idempotency, outbox/inbox và event ordering giảm duplicate side effect ra sao?
14. Khi nào job nên được đưa vào DLQ và replay cần kiểm tra gì?
15. Những metric nào giúp phân biệt queue congestion với dependency latency?
16. Runbook nên thực hiện mitigation và recovery theo thứ tự nào?
17. Vì sao tăng worker không phải lúc nào cũng tăng throughput?

Một tích hợp chậm chỉ nên ảnh hưởng tới phần công việc phụ thuộc vào nó. Khi IDP phân tách queue và worker pool theo failure domain, áp dụng deadline, concurrency limit, retry budget, circuit breaker và backpressure, đồng thời chuyển các khoảng chờ dài thành durable workflow, nền tảng có thể bảo vệ throughput của các capability còn khỏe. Observability theo queue, dependency và workflow giúp operator nhận ra điểm nghẽn sớm, xử lý có kiểm soát và tránh biến một dependency chậm thành sự cố toàn hệ thống.
