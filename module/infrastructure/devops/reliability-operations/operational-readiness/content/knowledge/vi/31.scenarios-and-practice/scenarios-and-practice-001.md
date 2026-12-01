# Xây dựng hồ sơ sẵn sàng vận hành cho một dịch vụ mới

Một dịch vụ mới có thể chạy tốt trong môi trường kiểm thử nhưng vẫn chưa đủ điều kiện đưa vào production. Đội phát triển có thể đã hoàn thành feature, pipeline deploy đã xanh và dashboard đã được tạo, trong khi chưa có owner trực, chưa kiểm tra restore, alert chưa route tới đúng người hoặc chưa biết phải dừng rollout khi dữ liệu không nhất quán. Operational Readiness Review (ORR) giúp các nhóm đánh giá những điều kiện này dựa trên bằng chứng trước khi nhận trách nhiệm vận hành và phát hành.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, hồ sơ readiness kết nối ownership, SLI/SLO, capacity, dependency, security, data protection, monitoring, runbook, incident response, release và handover. Bài thực hành này sử dụng một dịch vụ giả định xuyên suốt để xây dựng hồ sơ từ yêu cầu ban đầu đến quyết định ORR. Người học sẽ xác định phạm vi, thiết kế operational control, lập evidence register, phát hiện gap, phân loại blocker và improvement, rồi trình bày quyết định có điều kiện rõ ràng. Các con số trong case là dữ liệu mô phỏng để luyện tập; khi áp dụng cho dịch vụ thật, phải thay bằng business requirement, policy và kết quả kiểm thử thực tế.

## 1. Mục tiêu thực hành và sản phẩm cần hoàn thành

Sau bài tập, người học có thể:

- Chuyển yêu cầu kinh doanh và kiến trúc thành phạm vi readiness có thể kiểm tra.
- Xác định service owner, technical owner, operator, approver và escalation path.
- Viết SLI/SLO, capacity objective và recovery objective phù hợp critical journey.
- Lập dependency map và xác định failure mode quan trọng.
- Xây dựng kế hoạch security, backup/restore, monitoring, alert và runbook.
- Thiết kế incident response, on-call, release/rollback và handover.
- Liên kết từng criterion với verification method, evidence và owner.
- Phân loại finding thành blocker, accepted exception hoặc post-release improvement.
- Tổ chức ORR và ghi quyết định go/no-go/conditional go có thể truy vết.

### 1.1. Hồ sơ cuối cùng

Hồ sơ hoàn chỉnh của case cần có:

1. Service charter và scope.
2. Architecture/dependency overview.
3. Ownership và support model.
4. Critical user journey, SLI/SLO và error budget policy.
5. Capacity/performance assessment.
6. Data lifecycle, backup/restore và continuity plan.
7. Security/access assessment.
8. Monitoring, alert routing và runbook catalog.
9. Incident response và on-call readiness.
10. Release, rollback và stop-condition plan.
11. Vendor/integration inventory.
12. Evidence register, finding/action register và ORR decision record.
13. Handover acceptance và hypercare plan.

### 1.2. Cách làm

Làm theo thứ tự từ hiểu service đến chứng minh khả năng vận hành. Không đánh dấu criterion đạt chỉ vì đã viết tài liệu. Với mỗi mục, ghi rõ đây là requirement, design, test plan, test result hay quyết định. Nếu chưa có kết quả kiểm chứng, để trạng thái pending và ghi owner/due date.

## 2. Tình huống: Inventory Reservation API

Một công ty thương mại điện tử chuẩn bị đưa **Inventory Reservation API** vào production. Dịch vụ giữ một lượng hàng tồn kho trong thời gian checkout để tránh nhiều đơn hàng cùng tiêu thụ một đơn vị hàng cuối cùng.

### 2.1. Bối cảnh kinh doanh

- Khách hàng có thể đặt giữ hàng khi bắt đầu checkout.
- Reservation có thời hạn; nếu checkout không hoàn tất, reservation được giải phóng.
- Khi đơn hàng được xác nhận, reservation chuyển sang committed.
- Các hệ thống khác nhận event để cập nhật trạng thái đơn hàng và tồn kho.
- Nếu API không khả dụng, checkout có thể thất bại hoặc hiển thị tình trạng tồn kho sai.

### 2.2. Chức năng chính

| API/operation | Mục đích | Tác động vận hành |
|---|---|---|
| `POST /reservations` | Tạo reservation theo SKU, quantity và cart reference. | Có side effect lên inventory và cần idempotency. |
| `GET /reservations/{id}` | Đọc trạng thái reservation. | Critical cho checkout và support. |
| `POST /reservations/{id}/commit` | Xác nhận reservation thành committed. | Phải tránh commit trùng hoặc sai trạng thái. |
| `POST /reservations/{id}/release` | Giải phóng reservation. | Cần bảo đảm không giải phóng reservation đã commit. |
| Expiry worker | Tự giải phóng reservation hết hạn. | Có thể tạo backlog hoặc xử lý sai nếu clock/state lệch. |
| Event publisher | Phát event reservation-created/committed/released. | Cần retry, deduplication và reconciliation. |

### 2.3. Ranh giới dịch vụ

Inventory Reservation API chịu trách nhiệm về reservation state và việc giữ số lượng tồn kho trong phạm vi đã phân công. Dịch vụ không chịu trách nhiệm tính giá, xử lý thanh toán hoặc quản lý catalog. Các hệ thống này là dependency hoặc upstream/downstream owner.

### 2.4. Giả định cho bài tập

Các giả định sau chỉ dùng cho case mô phỏng:

| Thuộc tính | Giá trị giả định |
|---|---|
| Environment | Production, staging và recovery test environment. |
| Region | Một primary region và một recovery region. |
| Peak normal traffic | 400 request/giây. |
| Short burst | 600 request/giây trong thời gian ngắn. |
| Availability objective | 99.9% theo tháng cho critical API journey. |
| Reserve API latency | p95 không quá 250 ms trong profile tải đã duyệt. |
| Recovery Time Objective (RTO) | 60 phút. |
| Recovery Point Objective (RPO) | 5 phút. |
| Reservation TTL | 15 phút, được cấu hình theo business policy. |
| Initial rollout | Canary 5%, sau đó mở rộng theo wave. |

Các giá trị này không phải khuyến nghị mặc định cho mọi dịch vụ. Người làm bài cần nêu assumption, nguồn yêu cầu và cách xác nhận chúng trước khi dùng trong production.

## 3. Bắt đầu bằng service charter

Service charter tạo một mô tả chung để development, platform, security và operations hiểu cùng một phạm vi.

### 3.1. Charter mẫu

| Trường | Nội dung case |
|---|---|
| Service name | Inventory Reservation API |
| Business capability | Giữ và quản lý số lượng hàng tồn kho trong checkout. |
| Service owner | Commerce Service Owner. |
| Technical owner | Inventory Platform Team. |
| Operational owner dự kiến | Commerce Operations. |
| Criticality | High; ảnh hưởng trực tiếp tới checkout và độ chính xác tồn kho. |
| Data classification | Reservation/customer reference và inventory state theo policy dữ liệu. |
| Primary users | Checkout API và order workflow. |
| Support model | On-call theo rota, specialist escalation tới Inventory Platform và Database Operations. |
| Release model | Progressive delivery với canary và wave-based rollout. |

### 3.2. In-scope và out-of-scope

**In-scope:** API availability, reservation state, concurrency control, expiry processing, event publication, inventory consistency, operational telemetry, recovery và on-call response.

**Out-of-scope:** payment authorization, pricing calculation, product catalog correctness và delivery fulfillment. Tuy nhiên, các hệ thống này vẫn cần xuất hiện trong dependency map và incident escalation.

### 3.3. Câu hỏi để xác minh charter

- Business owner nào chịu trách nhiệm về tác động tới checkout?
- Ai quyết định business behavior khi inventory state không xác định?
- Team nào sở hữu database, event broker và deployment platform?
- Ai trực ngoài giờ và ai là backup?
- Có operation nào cần dual control hoặc approval đặc biệt không?
- Dịch vụ có phụ thuộc contract, vendor hoặc shared platform nào không?

**Bài tập 1:** Viết lại charter cho một service bạn đang biết. Chỉ rõ ít nhất ba nội dung in-scope, ba nội dung out-of-scope và owner cho từng dependency critical.

## 4. Lập architecture và dependency map

Một sơ đồ kiến trúc readiness phải thể hiện luồng request, nơi lưu state, event boundary, monitoring và đường vận hành. Mục đích là giúp người trực hiểu nơi nào có thể lỗi và ai sở hữu phần đó.

```mermaid
flowchart LR
    C[Checkout API] --> G[API Gateway]
    G --> R[Inventory Reservation API]
    R --> DB[(Reservation / Inventory DB)]
    R --> Q[(Event Broker)]
    Q --> O[Order Workflow]
    Q --> I[Inventory Projection]
    W[Expiry Worker] --> DB
    W --> Q
    R --> M[Metrics / Logs / Traces]
    W --> M
    M --> A[Alerting / On-call]
    S[Identity Provider] --> G
    V[Vendor / Cloud Platform] --> DB
```

### 4.1. Dependency inventory

| Dependency | Vai trò | Failure mode | Owner/escalation |
|---|---|---|---|
| API Gateway | Routing, authentication policy và rate limit. | Route lỗi, 401/429 tăng hoặc latency gateway. | API Platform. |
| Reservation DB | Lưu reservation và inventory state. | Connection saturation, lock contention, replication lag. | Database Operations. |
| Event Broker | Phát event tới downstream. | Queue backlog, publish timeout, duplicate delivery. | Messaging Platform. |
| Identity Provider | Xác thực service/user identity. | Token issue/validation failure. | Identity Team. |
| Checkout API | Upstream consumer. | Retry storm hoặc request contract mismatch. | Checkout Team. |
| Order Workflow | Downstream consumer. | Event không được consume hoặc xử lý trùng. | Order Platform. |
| Cloud/hosting provider | Compute, storage, network. | Region/zone degradation hoặc quota limit. | Cloud Platform/Vendor Support. |

### 4.2. Failure mode và operational implication

Không chỉ liệt kê dependency. Với mỗi dependency, trả lời:

- Có timeout, retry và circuit breaker không?
- Request có idempotent không?
- Có fallback hoặc degraded mode không?
- Failure có làm reservation state ambiguous không?
- Có queue hoặc backlog cần drain/replay không?
- Ai có quyền quyết định failover hoặc disable integration?
- Có vendor escalation path và support entitlement không?

### 4.3. Data flow và trust boundary

Ghi dữ liệu đi từ đâu đến đâu, identity nào được dùng, điểm nào có thể ghi dữ liệu và nơi lưu audit. Xác định boundary giữa checkout, reservation service, database, broker và downstream consumers. Đây là đầu vào cho threat assessment, access review và incident response.

**Bài tập 2:** Chọn một dependency và viết failure scenario: symptom, impact, detection, containment, owner, recovery và evidence cần lưu.

## 5. Xác định ownership và support model

Một service có nhiều nhóm cùng tham gia nhưng phải có trách nhiệm cuối cùng rõ ràng. Không dùng tên team chung chung nếu không biết ai nhận alert, ai phê duyệt và ai có quyền thay đổi.

### 5.1. Ownership mẫu

| Hoạt động | Responsible | Accountable | Consulted |
|---|---|---|---|
| Service roadmap và business behavior | Inventory Platform | Commerce Service Owner | Checkout/Product |
| Application deployment | Release Operations | Inventory Technical Owner | Platform |
| Database backup/restore | Database Operations | Data Platform Owner | Service Owner |
| Alert triage | Commerce Operations | Operations Lead | Inventory Platform |
| Security incident | Security Response | Security Incident Authority | Service Owner |
| Vendor escalation | Cloud Platform | Platform Service Owner | Operations |
| ORR decision | ORR Coordinator chuẩn bị hồ sơ | Readiness Decision Authority | Các domain owner |

Ma trận cần được điều chỉnh theo governance thật. Người chịu trách nhiệm thực hiện không mặc nhiên là người có quyền chấp nhận risk.

### 5.2. On-call coverage

Ghi primary/backup rotation, timezone, response expectation theo severity, paging route, escalation timeout và specialist contact. Kiểm tra page thực tế hoặc test notification; một danh sách số điện thoại chưa chứng minh coverage hoạt động.

### 5.3. Decision rights

Xác định ai có quyền:

- Pause rollout hoặc dừng traffic expansion.
- Disable expiry worker hoặc event publisher.
- Chuyển service sang degraded/read-only mode.
- Phê duyệt restore/failover.
- Chấp nhận data reconciliation exception.
- Rollback application/configuration.
- Mở lại traffic sau recovery.
- Chấp nhận residual risk.

### 5.4. Support boundary

Commerce Operations có thể triage, chạy read-only check và các routine đã được phê duyệt. Database restore do Database Operations thực hiện. Security containment do Security Response điều phối. Handover phải chỉ rõ khi nào operator chuyển việc cho specialist và thông tin nào phải cung cấp khi escalation.

## 6. Xây dựng critical journey và SLI/SLO

SLI/SLO nên gắn với hành vi mà người dùng hoặc business quan tâm. Đo riêng health của pod không đủ để chứng minh reserve operation thành công.

### 6.1. Critical user journey

1. Checkout gửi yêu cầu reserve cho SKU và quantity.
2. API xác thực request và idempotency key.
3. Service kiểm tra available quantity và tạo reservation atomically.
4. Service trả reservation ID và expiry time.
5. Event được phát để downstream cập nhật trạng thái.
6. Order workflow commit hoặc release reservation.
7. Expiry worker giải phóng reservation quá hạn.

### 6.2. SLI đề xuất

| SLI | Định nghĩa | Lưu ý |
|---|---|---|
| Successful reservation rate | Tỷ lệ request hợp lệ hoàn tất đúng business outcome. | Loại trừ request bị từ chối hợp lệ do hết hàng. |
| Reserve latency | Thời gian từ API nhận request đến response hợp lệ. | Theo endpoint và percentile. |
| Reservation correctness | Tỷ lệ reservation giữ đúng quantity/state theo invariant. | Cần reconciliation hoặc invariant check. |
| Commit/release completion | Tỷ lệ transition hoàn tất trong thời gian mục tiêu. | Phân loại timeout và duplicate. |
| Event delivery lag | Thời gian từ event publish tới consumer processing. | Theo consumer group và event type. |
| Expiry processing lag | Tuổi của reservation hết hạn chưa được xử lý. | Liên hệ TTL và inventory accuracy. |

### 6.3. SLO mẫu cho case

| SLO | Target giả định | Window | Owner |
|---|---|---|---|
| Reserve API availability | 99.9% | Rolling 30 days | Service Owner/SRE |
| Reserve API latency | p95 ≤ 250 ms | 5-minute window, đủ sample | Inventory Platform |
| Correct reservation state | Không có unexplained inventory invariant violation | Continuous detection | Data Owner |
| Event processing lag | p95 ≤ 30 giây | 5-minute window | Messaging/Service Owner |
| Expiry backlog | Oldest eligible item ≤ 2 phút | Continuous | Operations/Platform |

Target là assumption mô phỏng. SLO thật cần được thống nhất với business, đo được từ instrumentation và có error budget policy.

### 6.4. Error budget và rollout guardrail

Định nghĩa cách tính good/bad event, maintenance exclusion nếu policy cho phép, window và burn-rate alert. Khi rollout, dùng guardrail nhạy hơn để phát hiện regression sớm. Nếu SLI critical mất telemetry, không coi đó là zero error; giữ rollout ở trạng thái pause cho đến khi khôi phục được phép đo hoặc có phương pháp thay thế được duyệt.

### 6.5. Alert không phải là SLO

SLO mô tả mục tiêu service; alert là cơ chế thông báo cần hành động. Không tạo page cho mọi metric. Page khi cần phản ứng khẩn cấp; ticket/report cho xu hướng cần xử lý trong giờ làm việc. Mỗi page cần owner, severity, runbook và route được test.

**Bài tập 3:** Viết hai SLI cho critical journey, định nghĩa good/bad event và giải thích cách xử lý request hợp lệ bị từ chối vì hết hàng.

## 7. Đánh giá capacity và performance

Capacity readiness phải chứng minh hệ thống đáp ứng workload dự kiến trong điều kiện có headroom và failure behavior phù hợp.

### 7.1. Workload profile

Với case mô phỏng:

- Normal peak: 400 RPS.
- Short burst: 600 RPS.
- Request mix: reserve 55%, get 25%, commit 12%, release 8%.
- SKU hot-spot có thể tạo lock contention.
- Expiry worker chạy song song với request traffic.
- Event broker có giới hạn throughput và consumer lag.

### 7.2. Test cần có

- Baseline/load test theo request mix.
- Peak test và burst test.
- Soak test để phát hiện leak/queue growth.
- Hot-key/concurrency test để xác minh inventory invariant.
- Dependency degradation test.
- Worker backlog/catch-up test.
- Scale-out/scale-in và quota test.
- Failover test nếu nằm trong recovery design.

### 7.3. Đọc kết quả test

Không chỉ xem throughput. Kiểm tra latency percentile, error, saturation, database lock, connection pool, queue age, retry, duplicate và business invariant. Một test đạt RPS nhưng tạo duplicate reservation vẫn là fail.

### 7.4. Capacity headroom

Ghi capacity target, measured utilization, saturation threshold và giả định tăng trưởng. Headroom cần đủ cho burst, background job, recovery workload và node/zone failure theo design. Không chọn một phần trăm headroom chung nếu chưa có workload model.

### 7.5. Kết quả giả định để luyện triage

| Test | Kết quả mô phỏng | Diễn giải |
|---|---|---|
| 400 RPS, 30 phút | p95 190 ms, error 0.2%, invariant pass. | Baseline đạt. |
| 600 RPS, 10 phút | p95 235 ms, DB connection 78%, invariant pass. | Trong guardrail giả định. |
| 650 RPS, 10 phút | p95 310 ms, connection 94%, timeout tăng. | Vượt profile đã duyệt; cần xem lại admission control/headroom. |
| Worker catch-up | Backlog drain chậm hơn expiry arrival rate. | Có nguy cơ expiry lag tăng liên tục. |

Kết quả này là dữ liệu mô phỏng của bài tập, không phải bằng chứng cho service thật.

## 8. Data readiness và consistency

Inventory Reservation API quản lý trạng thái có ảnh hưởng trực tiếp tới tồn kho. Hệ thống phải định nghĩa invariant và cách phát hiện sai lệch.

### 8.1. Invariant cần bảo vệ

- Available quantity không âm.
- Một idempotency key không tạo nhiều reservation ngoài contract.
- Reservation chỉ có một transition hợp lệ tại một thời điểm.
- Reservation committed không được expiry worker giải phóng.
- Release không được làm tăng available quantity hai lần.
- Event replay không tạo duplicate business effect.
- Tổng reserved/committed/available phải reconcile theo model dữ liệu đã duyệt.

### 8.2. Idempotency và concurrency

Thiết kế phải mô tả idempotency key scope, TTL, storage và behavior khi request timeout sau commit. Với transaction state không rõ, query reservation theo key trước khi retry. Dùng conditional update/version check hoặc locking phù hợp để tránh race giữa commit và expiry.

### 8.3. Event delivery

Ghi delivery semantics, event ID, deduplication, retry/backoff, dead-letter queue, replay authority và reconciliation. Không giả định event chỉ được giao một lần. Consumer phải xử lý duplicate theo contract.

### 8.4. Data retention và privacy

Xác định reservation retention, customer reference minimization, audit retention, deletion requirement và data access. Không đưa payload khách hàng vào log nếu không cần. Phân biệt dữ liệu vận hành với dữ liệu nghiệp vụ cần lưu.

## 9. Backup, restore và continuity

Backup readiness cần chứng minh có thể phục hồi trạng thái cần thiết trong mục tiêu đã duyệt. Backup job thành công không thay thế restore test.

### 9.1. Recovery objectives của case

- RTO giả định: 60 phút.
- RPO giả định: 5 phút.
- Recovery region cần capacity và quyền truy cập phù hợp.
- Event broker state và database recovery phải có thứ tự phối hợp.
- Sau restore cần reconcile event/transaction để không mất hoặc nhân đôi reservation.

### 9.2. Evidence cần thu thập

- Backup policy và retention configuration.
- Backup job/catalog record và recovery point timestamp.
- Encryption/key access và owner.
- Restore rehearsal report.
- Measured RTO/RPO.
- Data integrity/invariant check.
- Event replay/reconciliation result.
- Recovery owner và escalation contact.

### 9.3. Kết quả mô phỏng

Restore rehearsal lần đầu mất 74 phút, vượt RTO 60 phút. Integrity check đạt nhưng event reconciliation mất thêm thời gian và chưa có automation. Đây là finding cần đánh giá như blocker cho release theo recovery gate của case.

### 9.4. Recovery plan

Ghi rõ ai quyết định failover, ai thực hiện database restore, ai xử lý broker/consumer, ai xác nhận data consistency và ai quyết định mở lại traffic. Tạo checkpoint để tránh replay event hai lần. Diễn tập cả failure của recovery region nếu đó là một assumption quan trọng.

**Bài tập 4:** Viết recovery sequence gồm database, broker, consumer và traffic. Xác định bước nào có thể song song, bước nào phải tuần tự và bằng chứng nào cho phép mở lại traffic.

## 10. Security và access readiness

Security readiness phải bao phủ identity, authorization, secret, network, data handling, dependency và incident response.

### 10.1. Checklist security

- Service-to-service identity và token validation được xác minh.
- Authorization scope theo service/tenant/resource đúng.
- Workload identity dùng least privilege.
- Secret lấy từ secret manager và có rotation owner.
- TLS/certificate lifecycle và expiry monitoring.
- Network ingress/egress allowlist và segmentation.
- Dependency/container/library scan theo policy.
- Threat model cho reservation abuse, replay và race condition.
- Audit event cho privileged operation và data mutation.
- Security alert route và containment runbook.
- Log masking và data retention phù hợp.

### 10.2. Threat scenario

Ví dụ: attacker replay request hoặc chiếm credential của một downstream consumer để commit reservation trái phép. Cần xác định detection, rate limit, idempotency, authorization, revocation, incident escalation và reconciliation sau containment.

### 10.3. Access matrix

| Role/identity | Quyền | Giới hạn |
|---|---|---|
| Reservation API workload | Đọc/ghi reservation theo contract. | Không có quyền admin database. |
| Expiry worker identity | Đọc reservation eligible và release theo state rule. | Không release committed record. |
| Commerce on-call | Read-only diagnostics và operation được ủy quyền. | Privileged action cần approval/break-glass. |
| Database Operations | Backup/restore/admin theo change control. | Dual control/audit theo policy. |
| Security Response | Containment/access revoke theo incident authority. | Ghi decision và scope. |

### 10.4. Security finding

Nếu credential production xuất hiện trong log và chưa rotate/revoke, không coi đây là documentation improvement. Cần containment, rotation, verification và incident/security process trước khi release theo policy của case.

## 11. Monitoring, alert và runbook catalog

Monitoring cần bao phủ cả service health lẫn business correctness. Runbook phải dẫn người trực từ tín hiệu đến hành động an toàn.

### 11.1. Dashboard tối thiểu

- API availability, latency percentile và error theo endpoint.
- Reservation create/commit/release count và outcome.
- Idempotency duplicate/replay và invariant violation.
- Database connection, lock wait, replication lag và storage.
- Broker publish error, consumer lag, DLQ và oldest event age.
- Expiry backlog, oldest eligible reservation và worker throughput.
- Dependency latency/error và timeout.
- Resource saturation và capacity headroom.
- Deployment version, feature flag và canary cohort.

### 11.2. Alert catalog mẫu

| Alert | Severity giả định | Route | Runbook |
|---|---|---|---|
| Reserve critical journey failure | SEV-2 | Commerce On-call | RB-API-01 |
| Inventory invariant violation | SEV-1 | Incident Commander + Data Owner | RB-DATA-01 |
| DB connection saturation | SEV-2 | DB + Service On-call | RB-DB-02 |
| Event consumer lag over guardrail | SEV-2 | Messaging On-call | RB-EVENT-01 |
| Expiry backlog increasing | SEV-2 | Inventory Operations | RB-WORKER-01 |
| Certificate expiry warning | Ticket/SEV theo policy | Platform Owner | RB-SEC-03 |

Severity và threshold thực tế phải theo incident policy và impact model. Test end-to-end để xác nhận alert route tới đúng người.

### 11.3. Runbook catalog

| ID | Procedure | Safety boundary |
|---|---|---|
| RB-API-01 | Triage reserve API latency/error. | Bắt đầu read-only; không restart hàng loạt khi chưa hiểu dependency. |
| RB-DATA-01 | Inventory invariant violation. | Dừng mutation/replay liên quan; gọi data owner. |
| RB-DB-02 | DB connection saturation. | Không kill session tùy tiện; xác định owner/query trước. |
| RB-EVENT-01 | Consumer lag/DLQ. | Replay có deduplication và approval. |
| RB-WORKER-01 | Expiry worker backlog. | Không tăng concurrency vượt DB capacity. |
| RB-REC-01 | Database restore/reconciliation. | Chỉ data/recovery specialist thực thi theo change. |

### 11.4. Runbook phải có

- Trigger, symptom và scope.
- Severity và impact assessment.
- Precondition, permission và approval.
- Read-only diagnostic.
- Action theo thứ tự và stop condition.
- Expected result/postcondition.
- Rollback/compensation nếu cần.
- Escalation và communication.
- Evidence/ticket fields.

**Bài tập 5:** Chọn một alert trong catalog và viết runbook outline. Thêm một tình huống ambiguous state để chỉ rõ khi nào operator phải dừng.

## 12. Incident response và on-call readiness

Incident process cần định nghĩa cách phát hiện, xác nhận, phân loại, điều phối, containment, recovery và communication.

### 12.1. Severity và escalation

Định nghĩa severity theo user/business impact, data/security impact, scope và duration. Ghi rõ người có quyền nâng/hạ severity, incident commander và specialist owner. Không để severity phụ thuộc riêng vào CPU hoặc số pod unhealthy.

### 12.2. On-call validation

- Primary/backup rota có coverage.
- Paging route và acknowledgement được test.
- Runbook link truy cập được.
- Operator có quyền read-only cần thiết.
- Specialist escalation hoạt động ngoài giờ.
- Vendor support case có thông tin contract/entitlement.
- Handover ca trực ghi open incident, risk và change đang chạy.

### 12.3. Tabletop scenario

Mô phỏng tình huống database connection saturation đồng thời event consumer lag tăng. Người trực phải xác định impact tới reserve/commit, phân công incident roles, containment, data safety, communication và recovery sequence.

### 12.4. Incident evidence

Ghi incident ID, timeline, alert, SLI, log/trace reference, decision, action, actor, approver, customer impact và recovery validation. Giữ secret/customer payload theo data handling policy.

## 13. Release, rollout và rollback readiness

Release plan cần chứng minh có thể triển khai theo scope đã duyệt và dừng an toàn khi guardrail bị vượt.

### 13.1. Deployment strategy

- Artifact và configuration có version/checksum.
- Change approval và release window hợp lệ.
- Canary scope và wave rõ.
- Smoke/synthetic test cho critical journey.
- SLI/SLO guardrail và observation window.
- Stop authority và decision owner.
- Feature flag/traffic control có thể thao tác độc lập nếu design hỗ trợ.

### 13.2. Rollback assessment

Kiểm tra application version cũ có tương thích schema đã migrate không. Tách rollback application, configuration, traffic, data và event replay. Nếu migration không đảo ngược, cần forward-fix/reconciliation plan đã được review.

### 13.3. Go-live stop conditions

- Reservation correctness/invariant violation.
- Critical SLI vượt guardrail.
- Database/broker saturation hoặc backlog không kiểm soát.
- Thiếu telemetry critical.
- Security incident hoặc credential exposure.
- On-call/decision authority không sẵn sàng.
- Recovery assumption không còn đúng.

### 13.4. Resume criteria

Chỉ resume sau khi trigger được giải thích/mitigate, SLI ổn định trong window đã duyệt, data state được xác minh, dependency đủ headroom, owner và decision authority đồng ý. Không mở rộng rollout chỉ vì alert đã tự clear.

## 14. Vendor và external support readiness

Inventory Reservation API có thể phụ thuộc cloud database, event broker hoặc managed identity provider. Với mỗi vendor/service provider, lưu:

- Product/service, plan/edition và region.
- Technical/business contact và support portal.
- Contract/SLA/support hours và escalation tier.
- Maintenance window và notice source.
- API/version support và EOL/EOS date.
- Data residency, security responsibility và shared responsibility boundary.
- Backup/export/exit strategy và lock-in risk.
- Incident case reference và communication procedure.

Đội trực cần biết ai mở case, thông tin nào được chia sẻ và khi nào escalate tới account/service owner. Không giả định vendor support thay thế trách nhiệm xử lý nội bộ.

## 15. Handover và operational acceptance

Handover chỉ hoàn tất khi đội nhận có năng lực và coverage phù hợp với trách nhiệm được giao.

### 15.1. Competency matrix

| Task | Required level giả định | Evidence |
|---|---:|---|
| Dashboard/alert triage | 3 - độc lập | Practical assessment. |
| Routine read-only checks | 3 - độc lập | Reverse-shadow. |
| Application rollback | 3 - độc lập theo rota | Controlled rehearsal. |
| Database restore | 2 - điều phối; specialist thực thi | Recovery coordination exercise. |
| Inventory reconciliation | 2 hoặc 3 theo role | Scenario exercise. |
| Incident communication | 3 - độc lập | Tabletop assessment. |

Mức yêu cầu phải được xác nhận theo role, risk và authority thực tế.

### 15.2. Acceptance criteria

- Critical task có owner và required competency level.
- Đủ primary/backup coverage theo rota.
- Runbook critical được reverse-shadow/rehearse.
- Dashboard, alert route, incident channel và access đã test.
- Gap có remediation, owner, due date và temporary control.
- Conditional responsibility có scope, expiry và specialist backup.
- Effective time đồng bộ với service catalog và rota.

### 15.3. Hypercare

Định nghĩa thời gian hỗ trợ tăng cường, primary operator, transition support, checkpoint review và exit criteria. Ghi lại những lần đội bàn giao phải can thiệp thay để cập nhật competency gap hoặc runbook.

## 16. Lập evidence register

Evidence register là trung tâm liên kết criterion, test, artifact, owner và reviewer. Một link file không đủ; metadata phải cho biết bằng chứng thuộc service/version/environment nào và còn hiệu lực không.

### 16.1. Evidence register mẫu

| ID | Criterion | Evidence | Owner | Reviewer | Status case |
|---|---|---|---|---|---|
| EV-OWN-01 | Owner và on-call coverage | Service catalog + paging test | Operations Lead | ORR Coordinator | Pass |
| EV-SLO-02 | SLI/SLO đo được | SLO spec + dashboard query | SRE Owner | Service Owner | Pass |
| EV-CAP-03 | Capacity theo profile | Load test report | Platform Owner | Performance Reviewer | Pass with observation |
| EV-DATA-04 | Inventory invariant | Concurrency test + reconciliation | Data Owner | Architecture Reviewer | Pass |
| EV-REC-05 | RTO/RPO restore | Restore report | Database Operations | Recovery Reviewer | Fail |
| EV-SEC-06 | Secret/access control | IAM review + secret scan | Security Owner | Security Reviewer | Pending |
| EV-OBS-07 | Alert route | Notification test | Observability Owner | On-call Lead | Pending |
| EV-REL-08 | Rollback safety | Rehearsal report | Release Owner | Change Authority | Pass |
| EV-HOV-09 | Receiving team competency | Reverse-shadow record | Operations Lead | Service Owner | Pending |

### 16.2. Metadata tối thiểu

- Evidence ID và criterion ID.
- Service, release/version, environment, region và component.
- Source system, query/test version hoặc run ID.
- Captured timestamp/timezone.
- Producer, owner và reviewer.
- Result, limitation, sample và assumption.
- Artifact reference, access classification dan retention.
- Freshness/expiry atau change trigger.

### 16.3. Status

Gunakan trạng thái như `not_started`, `in_progress`, `pending_review`, `pass`, `fail`, `partial`, `stale`, `not_applicable` hoặc `exception`. `not_applicable` cần căn cứ và reviewer; `exception` cần authority và expiry. Không biến `pending` thành `pass` vì lịch release sắp đến.

## 17. Phân loại findings của case

ORR rehearsal phát hiện các tình huống sau. Hãy phân loại theo policy và evidence, không theo mong muốn giữ lịch.

| Finding | Evidence/quan sát mô phỏng | Phân loại gợi ý | Lý do |
|---|---|---|---|
| F-01 Restore vượt RTO | Restore 74 phút so với RTO 60 phút. | Blocker | Recovery gate chưa đạt. |
| F-02 Secondary dashboard chưa có | Critical SLI/alert đã hoạt động, dashboard phụ hỗ trợ diagnosis. | Improvement | Không làm mất critical detection nếu evidence xác nhận. |
| F-03 Secret trong log | Credential production xuất hiện và chưa rotate. | Blocker | Security exposure chưa được containment. |
| F-04 Weekend backup on-call chưa xác nhận | Rota test thiếu backup acknowledgement. | Blocker hoặc hold | Coverage critical chưa được chứng minh. |
| F-05 Report automation thủ công | Báo cáo vẫn được tạo theo runbook có owner và review. | Improvement | Cải thiện toil, không phải hard gate trong case. |
| F-06 Expiry worker backlog | Catch-up throughput thấp hơn arrival rate ở burst. | High risk/possibly blocker | Có thể làm reservation expiry không đúng hạn và sai inventory. |

Phân loại gợi ý cần được xác nhận bởi owner/authority. F-06 cần kiểm tra business semantics và khả năng containment trước khi kết luận; không được hạ thành improvement nếu backlog có thể gây oversell hoặc giữ hàng sai.

### 17.1. Risk record

Với mỗi finding, ghi impact, likelihood, exposure, blast radius, detectability, recoverability, residual risk, mitigation, owner, due date và retest criteria. Nếu chưa đủ evidence, ghi uncertainty thay vì gán likelihood thấp.

### 17.2. Blocker và improvement

Hard gate fail không thể được bù bằng điểm tốt ở domain khác. Improvement sau release vẫn phải có owner, due date và acceptance criteria. Risk acceptance chỉ có hiệu lực nếu policy cho phép và đúng authority; không dùng nó để waiver nghĩa vụ không thể miễn trừ.

## 18. Tổ chức ORR

### 18.1. Chuẩn bị

- Chốt service/release/environment scope.
- Gửi criteria register và evidence register trước buổi họp.
- Xác nhận reviewer có quyền truy cập evidence.
- Tóm tắt blocker, stale/missing evidence, exception và action quá hạn.
- Mời service, operations, security, data, platform, release và business owner phù hợp.
- Chỉ định decision owner và người ghi biên bản.

### 18.2. Trong buổi review

1. Xác nhận scope, critical journey và thay đổi kể từ lần review trước.
2. Review hard gate trước.
3. Mở evidence đại diện, kiểm tra source/scope/freshness.
4. Đánh giá capacity, recovery, security, alerting và incident response.
5. Xem competency/on-call coverage và vendor support.
6. Phân loại finding, residual risk và exception.
7. Đưa ra go/no-go/conditional go/defer theo authority.
8. Ghi owner, condition, due date, stop trigger và next review.

### 18.3. Không dùng coverage percentage để che blocker

Ví dụ, 18/20 criterion đạt không đủ để go nếu hai criterion chưa đạt là secret exposure và restore readiness. Summary phải tách status theo criticality, không chỉ đưa một tỷ lệ hoàn thành.

## 19. Kết quả ORR mô phỏng: No-go ban đầu

Trong lần ORR đầu tiên, các domain review có kết quả:

| Domain | Kết quả | Nhận xét |
|---|---|---|
| Ownership | Pass | Owner và primary rota đã xác định. |
| SLI/SLO | Pass | Definition và dashboard có evidence. |
| Capacity | Pass with observation | 650 RPS vượt profile; rollout phải giữ trong approved capacity envelope. |
| Data correctness | Pass | Concurrency/invariant test đạt trong profile đã duyệt. |
| Backup/restore | Fail | RTO thực tế 74 phút, vượt 60 phút. |
| Security | Fail | Credential trong log chưa rotate/revoke. |
| Alerting | Pending | Weekend backup route chưa test. |
| Release/rollback | Pass | Application rollback tương thích schema expand. |
| Handover | Pending | Reverse-shadow và rota coverage chưa hoàn tất. |

**Quyết định:** No-go. Các hard gate về recovery và security chưa đạt; on-call coverage và handover còn thiếu evidence. Capacity có giới hạn đã biết nên rollout profile cần được ràng buộc, nhưng không thay thế việc xử lý blocker.

### 19.1. Action sau no-go

| Action | Owner | Điều kiện đóng |
|---|---|---|
| Tối ưu restore workflow và chạy lại rehearsal | Database Operations | Restore đạt RTO/RPO và integrity. |
| Revoke/rotate credential, kiểm tra log exposure | Security Owner | Secret không còn hiệu lực, access review và verification pass. |
| Test weekend primary/backup paging | Operations Lead | Page/acknowledgement/escalation được ghi nhận. |
| Hoàn tất reverse-shadow cho critical runbook | Receiving Operations | Competency evidence đạt required level. |
| Giữ rollout trong capacity envelope | Release/Platform Owner | Guardrail, canary và stop condition được cấu hình. |

## 20. Retest và quyết định cuối cùng

Sau remediation, nhóm thu thập evidence mới và review lại các criterion bị ảnh hưởng. Không sửa kết quả cũ thành pass; liên kết retest với finding gốc.

### 20.1. Retest result giả định

| Finding | Kết quả retest mô phỏng | Status |
|---|---|---|
| F-01 Restore RTO | Restore hoàn tất trong 48 phút; RPO 3 phút; integrity pass. | Closed/pass |
| F-03 Secret exposure | Credential revoked/rotated; scan mới không tìm thấy secret active; access audit pass. | Closed/pass |
| F-04 Weekend coverage | Primary và backup page test/acknowledgement thành công. | Closed/pass |
| F-06 Expiry backlog | Worker concurrency/partition được điều chỉnh; catch-up test đạt trong approved burst profile. | Closed with monitoring |
| F-02 Dashboard phụ | Chưa hoàn thành, nhưng critical alert và runbook được test. | Post-release improvement |
| F-05 Report automation | Chưa tự động hóa, manual report có owner và review. | Post-release improvement |

### 20.2. Conditional go

Nếu policy cho phép và tất cả hard gate đã đạt, decision authority có thể phê duyệt conditional go với các điều kiện:

- Canary ban đầu giới hạn trong 5% traffic ở một region.
- Không mở wave tiếp theo cho đến khi critical SLI, invariant và queue lag đạt guardrail qua observation window đã duyệt.
- Giữ heightened monitoring và backup on-call coverage trong giai đoạn hypercare.
- Dừng rollout khi invariant violation, security alert hoặc critical telemetry loss xảy ra.
- Dashboard phụ có owner và due date; nếu thiếu dashboard làm giảm khả năng diagnosis thực tế, phải đánh giá lại risk.
- Re-review khi traffic vượt profile, dependency thay đổi hoặc incident liên quan xuất hiện.

Conditional go không có nghĩa là chấp nhận blocker. Nó chỉ áp dụng khi hard gate đã đạt và phần việc còn lại có risk nằm trong tolerance, guardrail và authority rõ ràng.

## 21. Handover và theo dõi sau go-live

Sau khi ORR quyết định go, đội tiếp nhận cần nhận service trong phạm vi đã kiểm chứng.

### 21.1. Handover checklist

- Service catalog có owner/contact mới.
- On-call rota và backup coverage có hiệu lực.
- Dashboard, alert route, incident channel và runbook truy cập được.
- Access được cấp theo least privilege.
- Competency matrix và practical assessment được lưu.
- Open finding/improvement có owner và deadline.
- Vendor contact/support entitlement có thể truy cập.
- Recovery procedure và specialist escalation rõ.
- Effective time và hypercare boundary được ghi.

### 21.2. Hypercare

Trong giai đoạn hypercare, theo dõi incident, alert acknowledgement, manual intervention, backlog, SLI/SLO và escalation tới đội bàn giao. Mỗi lần đội cũ phải thực hiện thay một task của đội mới cần được ghi nhận để xem xét competency gap.

### 21.3. Review sau go-live

Tại checkpoint đã định:

- So sánh actual traffic/latency/error với giả định readiness.
- Kiểm tra expiry backlog và event reconciliation.
- Review incident/near miss và alert noise.
- Kiểm tra các improvement và exception có tiến triển.
- Đánh giá hypercare exit criteria.
- Cập nhật service documentation và evidence register.

## 22. Mẫu hồ sơ readiness tổng hợp

Mẫu dưới đây minh họa cách liên kết các thành phần. Các reference là ID mô phỏng; khi triển khai thật phải trỏ tới artifact tồn tại trong repository được kiểm soát.

```yaml
service_readiness:
  service:
    name: inventory-reservation-api
    release: "1.0.0"
    environment: production
    criticality: high
    owner: commerce-service-owner
    technical_owner: inventory-platform-team
    operational_owner: commerce-operations
  scope:
    critical_journeys:
      - create-reservation
      - commit-reservation
      - release-expired-reservation
    regions: [primary, recovery]
  objectives:
    availability_slo: "99.9% monthly"
    reserve_latency_p95: "250ms"
    rto: "60m"
    rpo: "5m"
  controls:
    monitoring: verified
    alert_routing: verified
    incident_runbooks: verified
    backup_restore: verified
    security_access: verified
    release_rollback: verified
    oncall_coverage: verified
  evidence_register: ORR-EVIDENCE-001
  findings:
    blockers: []
    improvements:
      - id: F-02
        owner: observability-team
        due_date: "2026-12-15"
  decision:
    status: conditional_go
    authority: production-readiness-authority
    conditions:
      - canary_5_percent
      - heightened_monitoring
      - stop_on_inventory_invariant_violation
    review_checkpoint: after_initial_canary_window
```

Mẫu không phải hồ sơ thật và không khẳng định các control đã được xác minh. Người làm bài phải liên kết mỗi `verified` với evidence ID, reviewer và thời điểm kiểm tra. Nếu có blocker, không điền `conditional_go` chỉ để hoàn tất mẫu.

## 23. Bài thực hành tổng hợp

Hãy làm việc theo nhóm và chuẩn bị một ORR package ngắn cho Inventory Reservation API. Dùng các giả định của case hoặc thay bằng một service bạn hiểu rõ.

### Phần A — Service context

1. Viết service charter, business capability và criticality.
2. Xác định in-scope/out-of-scope.
3. Vẽ architecture/dependency map.
4. Lập ownership/RACI và on-call escalation.

### Phần B — Reliability objectives

1. Xác định ít nhất hai critical user journey.
2. Viết ít nhất ba SLI và hai SLO có measurement window.
3. Định nghĩa error budget/rollout guardrail.
4. Xây dựng workload profile và capacity test plan.
5. Viết RTO/RPO và restore validation plan.

### Phần C — Operational controls

1. Lập access/security checklist.
2. Viết alert catalog với owner, severity, route và runbook.
3. Chọn ba runbook critical và mô tả stop condition.
4. Viết incident response/tabletop scenario.
5. Viết release, pause, rollback/forward-fix và resume plan.

### Phần D — Evidence và decision

1. Tạo evidence register với ít nhất 10 criterion.
2. Ghi producer, owner, reviewer và freshness.
3. Phân loại sáu finding trong case.
4. Tạo remediation/retest plan.
5. Viết ORR decision record và handover acceptance.

### Phần E — Trình bày

Trình bày trong 10–15 phút:

- Service làm gì và điều gì có thể gây impact lớn nhất?
- Các hard gate nào đã được chứng minh?
- Evidence nào còn thiếu hoặc chưa đủ mới?
- Finding nào là blocker và tại sao?
- Ai có authority đưa ra quyết định?
- Nếu go/conditional go, điều kiện dừng và recovery là gì?
- Đội nào nhận trách nhiệm từ thời điểm nào?

## 24. Rubric đánh giá bài thực hành

| Tiêu chí | Chưa đạt | Đạt cơ bản | Đạt tốt |
|---|---|---|---|
| Service scope | Mơ hồ, thiếu owner/dependency. | Scope và owner chính rõ. | Bao phủ boundary, critical journey và support interface. |
| Reliability objectives | Metric không gắn user journey. | Có SLI/SLO và window. | Có good/bad event, guardrail, error budget và limitation. |
| Capacity/recovery | Chỉ nêu cấu hình hoặc backup job. | Có test plan và RTO/RPO. | Có workload evidence, restore/reconciliation và failure scenario. |
| Security/operations | Thiếu access, alert hoặc runbook. | Có control và owner. | Có verification, stop condition và escalation evidence. |
| Evidence traceability | Link rời rạc, thiếu reviewer. | Criterion liên kết evidence/owner. | Có source, scope, freshness, result, reviewer và decision. |
| Risk decision | Phân loại theo cảm tính. | Có blocker/improvement và rationale. | Dựa trên residual risk, authority, expiry và mitigation. |
| Handover | Chỉ có tài liệu/training attendance. | Có competency và rota. | Có practical evidence, coverage, acceptance condition và hypercare. |
| ORR presentation | Không có quyết định rõ. | Có go/no-go và action. | Quyết định truy vết được, có scope, stop/exit condition và owner. |

### 24.1. Critical fail

Bài thực hành không đạt nếu:

- Đánh dấu go dù còn hard gate fail mà không có authority/policy hợp lệ.
- Dùng backup job success thay cho restore evidence.
- Không xác định owner/on-call cho service critical.
- Bỏ qua security exposure hoặc data integrity risk.
- Không có cách dừng rollout hoặc xác minh recovery.
- Evidence sai scope nhưng vẫn đánh dấu pass.
- Chuyển trách nhiệm cho đội chưa đủ competency/coverage mà không có guardrail hợp lệ.

## 25. Những lỗi thường gặp khi lập hồ sơ readiness

**Bắt đầu từ checklist thay vì hiểu service.** Checklist có thể thiếu critical journey. Hãy bắt đầu từ business capability, architecture và failure mode.

**Dùng tài liệu thiết kế làm bằng chứng vận hành.** Design mô tả ý định, không chứng minh behavior. Bổ sung test/rehearsal/operational record.

**Đo infrastructure thay cho user journey.** Pod healthy không chứng minh reservation thành công. Đo business outcome và invariant.

**Không đưa dependency vào phạm vi review.** Service có thể fail do provider hoặc consumer. Lập dependency map và escalation.

**Xem backup là recovery readiness.** Không có restore test thì chưa biết RTO/RPO thực tế. Rehearse restore và reconciliation.

**Alert không có người nhận.** Rule tồn tại nhưng page không tới on-call. Test end-to-end và backup rotation.

**Runbook không có stop condition.** Operator có thể tiếp tục mutation khi state không rõ. Ghi precondition, guardrail và escalation.

**Evidence không có freshness/scope.** Artifact cũ hoặc sai environment tạo cảm giác an toàn giả. Ghi version, timestamp và trigger revalidation.

**Tổng hợp tỷ lệ pass để che blocker.** Hard gate phải được review riêng theo criticality.

**Handover dựa vào attendance.** Đội nhận chưa chứng minh có thể làm việc. Dùng reverse-shadow và practical assessment.

**Conditional go không có stop/expiry.** Điều kiện bị quên sau release. Gắn owner, metric, deadline và review trigger.

## 26. Checklist hoàn thiện hồ sơ ORR

- [ ] Service charter, business capability, criticality và scope được xác nhận.
- [ ] Architecture, data flow, trust boundary và dependency map có owner.
- [ ] Responsibility/RACI, decision authority và support model rõ.
- [ ] Critical journey và failure mode được xác định.
- [ ] SLI/SLO có definition, source, window, target và owner.
- [ ] Alert có severity, route, runbook và test evidence.
- [ ] Capacity profile, load/soak/burst test và headroom được review.
- [ ] Data invariant, idempotency, event replay và reconciliation được kiểm tra.
- [ ] Backup/restore có measured RTO/RPO và integrity evidence.
- [ ] Security, IAM, secret, certificate và vulnerability finding được review.
- [ ] Vendor/support lifecycle và escalation path được xác nhận.
- [ ] Runbook critical có precondition, stop condition và postcondition.
- [ ] Incident response, on-call và communication được diễn tập.
- [ ] Release/canary/pause/rollback/forward-fix/resume plan được kiểm chứng.
- [ ] Evidence register liên kết criterion, artifact, owner và reviewer.
- [ ] Finding/risk/exception có classification, mitigation, authority và expiry.
- [ ] Handover competency, rota, access và hypercare được xác nhận.
- [ ] ORR decision có scope, approver, điều kiện và next review.
- [ ] Post-release improvement có owner, deadline và acceptance criteria.

Hồ sơ readiness tốt không phải là tập hợp tài liệu dày mà là một chuỗi bằng chứng nối từ yêu cầu kinh doanh đến khả năng vận hành thực tế. Với mỗi critical journey, nhóm phải biết điều gì cần được bảo vệ, ai chịu trách nhiệm, tín hiệu nào phát hiện lỗi, cách xử lý an toàn và bằng chứng nào chứng minh control hoạt động. Khi evidence, owner, risk và decision được liên kết, ORR có thể đưa ra kết luận rõ ràng; đội nhận có thể tiếp quản với năng lực đã kiểm chứng; và service có cơ sở để theo dõi, cải tiến sau go-live.
