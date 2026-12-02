# Message consumer identity: xác định danh tính và phân quyền consumer trong hệ thống message/event

Một người dùng tên Minh gửi yêu cầu xuất báo cáo tài chính của tenant A. API xác thực Minh, kiểm quyền tạo yêu cầu, rồi đưa `ExportReportRequested` vào queue. Vài phút sau, một worker sử dụng database credential có quyền đọc dữ liệu của nhiều tenant xử lý message. Nếu worker chỉ đọc `tenantId` và `requestedBy` từ JSON rồi chạy query, Minh có thể lợi dụng message sai phạm vi hoặc message bị giả mạo để đọc dữ liệu tenant B. Ngược lại, nếu worker ghi mọi hành động là `system`, hệ thống có thể hoàn toàn mất dấu **ai thực sự yêu cầu xuất báo cáo**.

**Message consumer identity** là danh tính có thể xác minh của **consumer/workload thực sự nhận và xử lý message**. Danh tính này trả lời câu hỏi “**service nào đang thực thi?**”. Nó **khác** với producer identity (“ai gửi message vào broker?”), initiator identity (“ai khởi xướng tác vụ nghiệp vụ?”), effective principal (“quyền của ai được áp dụng?”) và target resource owner. Consumer được phép subscribe/receive từ queue **không mặc nhiên** được phép thực hiện mọi business action mà payload yêu cầu.

Bài thuộc chương **Message và event** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Trọng tâm là mô hình phân quyền **subject – action – resource – context**, phân biệt authentication với authorization, áp dụng RBAC/ABAC, quyền object/tenant, thực thi ở server/worker, quản lý policy, audit và kiểm thử lỗ hổng vượt quyền trong hệ thống bất đồng bộ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **consumer identity, workload/service principal, producer, initiator, effective principal, delegatee, executor, tenant principal** và resource owner.
- Giải thích **broker authentication/ACL** khác **business authorization** khi consumer xử lý message.
- Thiết kế một **message envelope** có provenance, tenant binding, schema version, job/event ID, correlation/causation IDs và bằng chứng authorization có giới hạn.
- Xác định khi nào worker phải **re-authorize initiator**, khi nào dùng **system principal**, và khi nào cần chứng cứ delegation/approval.
- Ngăn consumer trở thành **confused deputy** dùng service credential rộng để làm action người gửi không được phép.
- Bảo vệ consumer trước message giả mạo, replay, duplicate delivery, dead-letter reprocessing, payload tampering và lỗi ánh xạ tenant/object.
- Thực thi PEP/PDP tại **execution time**, áp dụng fail-closed, deny-by-default, role/ACL/SoD và nghĩa vụ audit/redaction.
- Phối hợp outbox/inbox, idempotency, transaction, version fencing và commit/acknowledge sao cho quyền và side effect không bị lệch.
- Áp dụng ví dụ TypeScript, SQL, policy và ma trận kiểm thử âm tính cho Kafka, AMQP/queue hoặc dịch vụ managed messaging theo nguyên tắc tương tự.

## 2. Ví dụ xuyên suốt: xuất báo cáo bất đồng bộ

Giả sử ứng dụng đa tenant:

```text
Tenant A:
  Minh = account-24, tenant principal tp-A-24
  Role = finance_analyst
  Quyền = report:request_export cho project A1

Tenant B:
  Minh không có membership.

API:
  POST /tenants/A/reports/R42/export
  Action = report:request_export

Message:
  ExportReportRequested(jobId=job-501)
  tenantId=A
  reportId=R42
  initiator=account-24
  initiatorPrincipal=tp-A-24

Consumer:
  service principal = report-export-worker
  broker permission = consume report-export-jobs
  database technical capability = read reporting tables

Resource:
  report R42 thuộc tenant A, project A1
```

Ở thời điểm nhận job, worker cần chứng minh:

1. **Chính nó** là workload được phép nhận message type này và gọi report service.
2. Message đến từ **producer/integration được phép**; message ID và job record không bị giả.
3. Người khởi xướng hoặc system principal có **thẩm quyền nghiệp vụ** theo chính sách của action.
4. Tenant, report, project, classification, destination và field projection đúng phạm vi.
5. Trạng thái job/resource và độ mới của quyền đáp ứng **execution-time policy**.
6. Sau Permit, side effect được commit/idempotent, artifact được bảo vệ và audit ghi **executor cùng initiator**.

Nếu Minh mất quyền export khi job chờ, kết quả phụ thuộc **contract**: thường worker phải kiểm quyền tại execution time đối với dữ liệu nhạy cảm. Nếu sản phẩm dùng **approval/signed intent** cho phép công việc đã duyệt hoàn tất sau một số thay đổi, phải có expiry/scope/revocation rõ, không biến queue message thành Permit vĩnh viễn.

## 3. Bản đồ danh tính: “ai” có thể là nhiều người hoặc service

| Danh tính | Trả lời câu hỏi | Nguồn xác minh |
| --- | --- | --- |
| **Producer identity** | Service/integration nào publish message? | Authn tới broker, credential/cert, ingress/integration registry |
| **Consumer identity** | Workload nào receive/process message? | mTLS, workload identity, IAM role, broker principal, service token |
| **Executor principal** | Service thực thi side effect ở downstream? | Service-to-service authn tại thời điểm gọi |
| **Initiator actor** | Ai khởi xướng yêu cầu nghiệp vụ? | API authentication và canonical job/audit record |
| **Tenant principal** | Initiator thuộc tenant nào, role/grant gì? | Identity/membership store, có version |
| **Effective principal** | Quyền của chủ thể nào được đánh giá? | Trusted delegation/impersonation/session context |
| **Delegator/recipient** | Ai ủy quyền, ai nhận quyền? | Delegation grant source of truth |
| **Resource owner** | Ai sở hữu object đích? | Resource DB/PIP đáng tin |
| **Approver** | Ai phê duyệt workflow/exception? | Approval history được ghi từ actor đã xác thực |
| **Broker admin** | Ai quản trị queue/topic, ACL và policy? | Messaging infrastructure IAM/PAP |

Các danh tính có thể trùng trong một số trường hợp nhưng **không được gộp nhầm về ý nghĩa**. Ví dụ `export-worker` vừa là consumer vừa là executor; Minh là initiator; Lan là owner của R42. Nếu workflow chạy thay Lan theo delegation thì còn có effective principal và grant.

### Hình dung luồng danh tính

```mermaid
flowchart LR
    U["Minh / initiator"] --> API["Report API / producer"]
    API --> JOB["Authorized canonical job"]
    JOB --> BROKER["Broker / topic / queue"]
    BROKER --> W["report-export-worker / consumer"]
    W --> PDP["PDP + PIP: identity/action/resource"]
    W --> DB["Reporting DB / execution"]
    W --> STORE["Private artifact storage"]
    W --> AUDIT["Audit: initiator + producer + executor"]
```

Broker biết một consumer đã xác thực nhận message, nhưng thường **không tự biết** Minh có được xuất R42 không. Đó là phần việc của application authorization ở worker/domain service.

## 4. Authentication ở broker khác authorization nghiệp vụ

Một consumer có thể đã:

- Xác thực thành công bằng mTLS, SCRAM, IAM hoặc credential theo hệ thống broker.
- Được phép `SUBSCRIBE`/`READ` từ topic `report-export-jobs`.
- Có quyền nhận, ack, commit offset hoặc publish event kết quả.

Những điều này **không đồng nghĩa**:

- Worker có quyền đọc report bất kỳ của mọi tenant.
- Worker được cho phép thay role/owner từ nội dung message.
- Minh có quyền export report R42.
- Worker được phát artifact với toàn bộ field PII.
- Worker được gọi một downstream API bằng quyền admin toàn cục thay initiator.

| Lớp | Câu hỏi | Cách kiểm |
| --- | --- | --- |
| **Broker authentication** | Service kết nối là ai? | Credential và workload identity |
| **Broker resource authorization** | Service được consume topic/queue nào? | IAM/ACL/topic permissions |
| **Message provenance/integrity** | Event có nguồn và nội dung đáng tin không? | Trusted producer, schema, signed/bound envelope hoặc canonical job |
| **Application action authorization** | Chức năng nào được phép chạy? | `report:export`/`invoice:approve` policy |
| **Tenant/object authorization** | Được tác động lên report nào, thuộc tenant nào? | PIP canonical resource + RBAC/ABAC/ACL |
| **Enforcement** | Có side effect nào được phép commit? | Protected use case/transaction/obligations |

**Ví dụ:** Kafka ACL cho phép principal `report-worker` đọc topic không kiểm từng `reportId` trong payload. RabbitMQ permissions cho queue/exchange cũng không thay quyết định quyền trên invoice. Một dịch vụ managed queue dùng IAM để `ReceiveMessage` không tự làm record trong message trở thành thẩm quyền dữ liệu.

## 5. Consumer identity phải là workload identity riêng

Không nên cho mọi worker dùng một credential tên `admin` hoặc account của một kỹ sư. Identity tốt thường có:

- ID ổn định gắn service/deployment/service account, không dùng tên host thay bằng chứng.
- Authentication tới broker và downstream theo chuẩn hạ tầng đang dùng.
- Scope topic/queue chỉ đủ subscribe/consume, ack và publish kết quả cần thiết.
- Permission service-to-service chỉ đủ gọi protected business use case.
- Rotation/revocation/expiry và credential distribution được quản lý.
- Tách development/staging/production; tách tenant/environment khi risk yêu cầu.
- Audit service principal, deployment/release version, consumer group/job/trace.

### Consumer group không phải principal

Trong Kafka, **consumer group** giúp phối hợp partition/offset, và có thể là đối tượng được cấp ACL; nó **không tự chứng minh** danh tính của một process. Workload credentials được dùng để authentication vẫn phải được quản lý. Hai process khác danh tính có thể cố dùng cùng group ID nếu broker/ACL và network cho phép; cần policy hạn chế và audit.

Trong queue kiểu competing consumers, một queue có thể có nhiều workers. `worker instance ID`, `pod name` hoặc `consumer tag` hữu ích cho tracing nhưng **không được coi là credential**. Broker có thể điều phối theo connection/channels khác nhau; danh tính chịu trách nhiệm phải tới từ authentication và deployment control.

### Tránh shared credentials

Nếu `report-export-worker` và `refund-approval-worker` dùng cùng API key tổng quyền, một service bị compromise có thể đọc cả hai queue và gọi downstream vượt chức năng. Hãy tách service principal, topic ACL và business actions; không cho worker không liên quan consume event nhạy cảm.

## 6. Producer identity là ai đã publish, không chắc là ai yêu cầu

Ví dụ khi Minh nhấn nút export:

```text
Producer workload identity = report-api-service
Initiator human actor = account-24 (Minh)
Tenant principal = tp-A-24
Consumer identity = report-export-worker
Executor identity = report-export-worker
```

Nếu broker xác minh message do `report-api-service` publish, điều này **không chứng minh** nội dung `initiator=admin` trong payload là thật. API có thể nhận `initiatorId` từ client mà không xác minh, hoặc message có thể được tái phát từ lịch sử theo cách sai.

### Producer cũng phải authorize trước khi publish command

Trước khi tạo `ExportReportRequested`, API phải:

1. Xác thực actor thật và tenant principal.
2. Kiểm action **yêu cầu export** và scope/destination.
3. Resolve report canonical theo `tenant+reportId`.
4. Tạo job record với actor/action/resource/evidence **từ trusted context**.
5. Ghi job + outbox hoặc bảo đảm publish theo transaction semantics.
6. Không enqueue message nếu yêu cầu bị Deny.

**Consumer vẫn cần kiểm lại khi thực thi** theo hợp đồng revocation/consistency. “Producer đã kiểm” không đồng nghĩa mọi trạng thái/permission bất biến trong thời gian chờ.

## 7. Event khác command: danh tính cần thiết khác nhau

| Loại message | Ý nghĩa | Ví dụ | Authorization trọng tâm |
| --- | --- | --- | --- |
| **Command** | Yêu cầu thực hiện một action | `ApproveInvoice`, `ExportReport` | Ai yêu cầu/ủy quyền thực thi action? |
| **Domain event** | Thông báo sự kiện đã xảy ra | `InvoiceApproved`, `ReportCreated` | Consumer được phép phản ứng như thế nào? |
| **Integration event** | Truyền thông tin với hệ thống khác | `PaymentSettled` | Nguồn integration và tenant mapping có đáng tin? |
| **System/scheduled command** | Workload tự khởi phát theo policy | `ArchiveExpiredDocs` | System principal và policy state/scope |
| **Result/notification event** | Thông báo side effect đã hoàn thành | `ExportFinished` | Ai được nhận payload/artifact/result? |

Một domain event `InvoiceApproved` **không tự là lệnh “hãy trả tiền”**. Consumer cần map event type → permitted reaction theo state machine và integration policy; nếu payload có `approved=true` nhưng event nguồn không có thẩm quyền phê duyệt, không được hợp thức hóa approval.

### Event-driven ≠ “không cần phân quyền”

Một consumer cập nhật search index có thể được phép xử lý `DocumentUpdated`, nhưng không có nghĩa được xuất tất cả trường confidential vào index mà mọi tenant đều tìm được. Một notification consumer có thể được phép nhận event nhưng phải lọc người nhận/field, không gửi nội dung cho user không còn quyền.

## 8. Bốn kiểu quyền thực thi phổ biến

Không có một mô hình dùng initiator cho mọi message:

| Mô hình | Nguồn quyền | Tình huống | Rủi ro |
| --- | --- | --- | --- |
| **On-behalf-of user** | Initiator + delegation/session hợp lệ | Export/report/approve do user yêu cầu | Service credential thay user gây confused deputy |
| **Workload-as-self** | Consumer service principal được cấp action | Index sync, cleanup với scope giới hạn | Dùng `system_admin` quá rộng |
| **Approved business intent** | Job/approval được cấp tại t1 với validity contract | Settlement được phê duyệt trước | Dùng intent quá hạn/sai scope |
| **Mixed authority** | Service có quyền chạy, initiator có quyền dữ liệu | Scheduled export theo user subscription | Bỏ một trong hai check |

### Lựa chọn theo nghiệp vụ

Một notification worker gửi email xác nhận cho sự kiện đã commit có thể dựa trên **system principal** và verified event, không cần user vẫn còn quyền tạo request ban đầu. Ngược lại, worker xuất dữ liệu theo yêu cầu mới thường phải recheck **initiator's current rights** trước khi query/phát file. Nếu không tách semantics, có thể làm hỏng workflow hợp pháp hoặc tạo lỗ hổng.

### Một worker có thể dùng nhiều kiểu nhưng phải chọn explicit

```text
messageType=ExportRequested:
  executionMode=ON_BEHALF_OF_USER
  requiredInitiatorAction=report:export

messageType=InvoiceApprovedEvent:
  executionMode=SYSTEM_EVENT_REACTION
  requiredConsumerAction=ledger:record_approval
  requiredSourceEvent=verified invoice workflow

messageType=RetentionSweep:
  executionMode=SYSTEM_SCHEDULED
  requiredConsumerAction=retention:archive_expired
```

`executionMode` không nên được client tùy ý chọn để biến job user thành system job. Mapping phải được cấu hình/kiểm ở consumer theo **trusted message type và source**.

## 9. Message envelope phục vụ truy vết và kiểm quyền

Một envelope nội bộ minh họa:

```json
{
  "messageId": "msg-8001",
  "messageType": "ReportExportRequested",
  "schemaVersion": 3,
  "occurredAt": "2026-11-28T04:00:00Z",
  "correlationId": "corr-913",
  "causationId": "request-501",
  "tenantId": "tenant-A",
  "jobId": "job-501",
  "producerServiceId": "report-api-service",
  "executionMode": "ON_BEHALF_OF_USER",
  "initiator": {
    "accountId": "account-24",
    "tenantPrincipalId": "tp-A-24",
    "authenticationSessionRef": "session-24"
  },
  "requestedAction": "report:export",
  "resource": {
    "type": "report",
    "id": "R42",
    "projectId": "project-A1"
  },
  "requestPolicyVersion": "authz-v13",
  "jobRevision": 5
}
```

**Đây là contract mẫu**, không phải chuẩn chung cho Kafka, AMQP, CloudEvents hoặc JSON Schema. Các trường identity/action/resource là **claimed values** cho tới khi consumer xác minh nguồn và đối chiếu với canonical job/policy. `requestPolicyVersion` chỉ mô tả snapshot lúc yêu cầu, **không tự cấp quyền ở thời điểm thực thi**.

### Trường nào quan trọng?

| Trường | Vai trò | Điều cần kiểm |
| --- | --- | --- |
| `messageId` | Idempotency/replay detection | Uniqueness trong đúng producer/type/tenant scope |
| `messageType` | Chọn handler/action | Allowlist source/type, không dispatch raw method name |
| `schemaVersion` | Parse và validation | Reject unsupported/downgrade nguy hiểm |
| `tenantId` | Tenant context yêu cầu | So với canonical job/resource/integration mapping |
| `producerServiceId` | Claim nguồn tạo message | Không thay authenticated publisher identity |
| `initiator` | Truy vết người yêu cầu | Đối chiếu trusted job, session/delegation |
| `requestedAction` | Action nghiệp vụ | Consumer xác định action theo trusted handler mapping |
| `resource` | Locator object đích | Load canonical state/owner/classification từ DB |
| `jobRevision` | Optimistic version/fencing | So với job record hiện hành |
| `correlationId`/`causationId` | Nối trace và audit | Không coi ID là credential |

**Không dùng `messageId`, `jobId` hoặc correlation ID đoán khó như bearer authorization.** Chúng có thể là locator; quyền phải dựa trên verified principal và policy.

## 10. Trusted envelope không đồng nghĩa trusted payload

Ngay cả khi broker xác thực producer, dữ liệu có thể bị sai do:

- Producer nhận `requestedBy`, `role`, `tenantId` trực tiếp từ request không đáng tin.
- Producer bị compromise hoặc có quyền publish quá rộng.
- Queue/topic cho phép service không liên quan publish.
- Message bị replay từ dead-letter hoặc retention log sau khi quyền đã mất.
- Consumer parse sai schema version, sử dụng field default nguy hiểm.
- Integration event đã ký nhưng merchant/tenant mapping trong DB khác payload.

### Canonical job pattern

Thay vì tin một JSON có toàn bộ quyền:

```text
Message:
  type = ReportExportRequested
  tenantId = A
  jobId = job-501
  revision = 5

Worker:
  verify authenticated source + message kind
  load job by (tenantId, jobId) from authoritative DB
  verify producer/job ownership, actor, action, resource, state
  re-evaluate current policy
  perform guarded execution
```

Job record cũng không tự là Permit nếu bị sửa/không có state/version hoặc được tạo qua API không kiểm. Nhưng nó giúp tách dữ liệu nghiệp vụ đáng tin khỏi payload có thể được chuyển nhiều lần và dễ bị sửa.

### Chữ ký message và giới hạn

Message signing/MAC có thể chống sửa payload và chứng minh signer nếu khóa được quản lý đúng, nhưng **chữ ký hợp lệ chỉ xác thực origin/integrity**, không chứng minh signer có permission cho mọi object/action. Cần verify audience, key identity/rotation, timestamp/replay scope nếu dùng chữ ký; khi signing key bị compromise phải có revocation response.

## 11. Trust boundary từ client đến consumer

```mermaid
sequenceDiagram
    participant U as User Minh
    participant A as API Producer
    participant J as Job DB
    participant B as Broker
    participant W as Consumer Worker
    participant P as PDP/PIP
    participant D as Report DB
    U->>A: POST export R42
    A->>A: Authn actor, tenant, request action
    A->>J: Commit trusted job + outbox
    A-->>U: Job accepted
    J->>B: Publish job reference
    B->>W: Deliver message
    W->>W: Authenticate workload, source/schema/job
    W->>J: Load canonical job and initiator
    W->>P: Current action/resource/tenant checks
    P-->>W: PERMIT or DENY
    W->>D: Authorized query/side effect only on PERMIT
    W->>J: Persist outcome + audit
```

**Tin cậy không được “kế thừa tự động” qua hop.** Broker ACL kiểm kênh publish/consume, API PEP kiểm yêu cầu lúc enqueue, worker PEP kiểm action lúc xử lý, DB/storage kiểm resource/scope tại điểm sử dụng. Một hop lỗi có thể biến consumer thành con đường vượt quyền.

## 12. Entry point của consumer cần PEP rõ ràng

Mỗi handler phải được map tới action/permission theo **message type và context**, không dựa vào `requestedAction` client tự điền:

| Consumer handler | Service action | Human/initiator check | Resource |
| --- | --- | --- | --- |
| `handleReportExportRequested` | `report:execute_export_job` | `report:export` theo execution policy | Report/project/fields |
| `handleInvoiceApprovalCommand` | `invoice:process_approval_command` | `invoice:approve`, SoD, workflow | Invoice |
| `handleInvoiceApprovedEvent` | `ledger:record_approved_invoice` | Verified upstream workflow event | Ledger transaction |
| `handleDocumentUpdated` | `search:update_index` | Event producer/source; index visibility policy | Document, authorized fields |
| `handleRetentionSweep` | `retention:archive_expired` | System principal; no human initiator | Documents with retention state |
| `handleAccountDisabled` | `session:revoke_for_account` | Verified identity service event | Account/sessions |
| `handleNotificationRequested` | `notification:dispatch` | Verified job/event and recipient policy | User/channel/message |

Một handler có thể cần cả **consumer method permission**, **initiator action**, **resource object permission**, **context/SoD conditions** và **obligations**. Không cứ có một row trên bảng là phải đánh giá như nhau; hãy đặt contract rõ để test.

### Không cho message quyết định handler bằng reflection

```ts
// NGUY HIỂM: lấy tên method/role từ payload để gọi.
await handlers[message.methodName](message.payload);
```

An toàn hơn là allowlist/schema dispatch do server quản lý:

```ts
const handlers = {
  ReportExportRequested: handleReportExportRequested,
  InvoiceApprovedEvent: handleInvoiceApprovedEvent,
  RetentionSweep: handleRetentionSweep
} as const;
```

Kể cả dùng allowlist, **từng handler** vẫn phải xác thực source, consumer identity và business authorization; không coi registry là Permit.

## 13. Workload identity được xác minh bằng gì?

Trong môi trường triển khai thực tế, consumer có thể lấy identity qua:

- Kubernetes service account được ánh xạ sang cloud/workload identity, có audience và trust policy phù hợp.
- mTLS certificate do một hệ thống phát identity cho workload cấp, có scope và thời hạn.
- IAM role của compute instance/container/serverless function.
- OAuth client credentials với service principal và token dành cho đúng resource server.
- Broker-specific client certificate/SASL mechanism, được quản trị riêng cho topic/queue.

**Không có cơ chế duy nhất bắt buộc cho mọi broker.** Điều quan trọng là **identity được xác thực ở mỗi trust boundary**, được gắn với workload đang chạy, không đặt secret tĩnh quá rộng trong source code và không tin một field `consumerId` trong message.

### Runtime identity không được suy từ image name

Một container tên `report-worker` có thể chạy với credential khác hoặc bị người vận hành thay cấu hình. Policy không nên kiểm `process.env.SERVICE_NAME === "report-worker"` như bằng chứng identity. Consumer phải xác thực với broker/downstream bằng credential được cấp cho service principal đó; các claims phải được verifier kiểm issuer/audience/expiry/signature theo hợp đồng.

### Một consumer gọi downstream khác

```text
report-export-worker (executor service identity)
  -> ReportService.QueryData (downstream)
  -> ObjectStorage.WritePrivateArtifact
  -> NotificationService.NotifyInitiator
```

Mỗi service đích có thể kiểm **method-level service authorization** bên cạnh authorization theo tenant/resource/initiator. Việc broker đã cấp quyền consume **không được truyền thành admin privilege toàn hệ thống** cho cả chuỗi.

## 14. Consumer identity và tenant principal không phải cùng namespace

Một người dùng có thể có nhiều tenant principals:

```text
account-24 (Minh)
  ├─ tenant A / principal tp-A-24 / role finance_analyst
  └─ tenant B / không là member

report-export-worker:
  workload service principal svc-report-export
  technical capability read warehouse data
```

Worker phải phân biệt:

- **Tenant mà job/request được phép hoạt động:** xác minh từ canonical job và object.
- **Tenant principal của human initiator:** `tp-A-24`, không dùng một role của account ở tenant khác.
- **Workload service principal:** `svc-report-export`, xác minh trong hạ tầng và downstream.
- **Resource tenant:** lấy từ report DB/metadata, không từ JSON payload một cách vô điều kiện.

### Không dùng “cross-tenant service” như bypass

Một service có quyền quét nhiều tenant có thể là **system principal hợp lệ**, nhưng phải có action và tenant selection policy riêng. Với user-initiated export, dùng workload có technical access across tenants không có nghĩa user được export tất cả tenants.

```text
PERMIT(user-initiated export R42) =
  WorkloadCanExecuteExport(svc-report-export)
  AND InitiatorCanExport(tp-A-24, R42)
  AND JobTenantMatchesResource(A, R42)
  AND DestinationAndFieldsAllowed
  AND CurrentStateAndContextAllowed
```

Một hệ thống có thể cho workflow system-authorized không có initiator, nhưng phải dùng **mô hình khác có khai báo rõ**, không đổi `initiator=null` thành `admin` hoặc `system_allow_all`.

## 15. Xác thực producer và sự kiện từ bên ngoài

Webhook hoặc external integration có thể được chuyển thành message cho consumer:

```text
External Provider -> Webhook API -> Internal Broker -> Payment Worker
```

Ở webhook boundary, source authentication có thể gồm signature/MAC, timestamp và replay check theo contract provider; sau đó application map provider identity sang **integration account/merchant/tenant** mà server đã cấu hình.

Consumer phải phân biệt:

1. **Provider identity** đã được webhook ingress kiểm.
2. **Internal producer service** đã publish message sau khi validate.
3. **Merchant/tenant/resource** mà event được phép tác động.
4. **Consumer workload identity** thực thi state transition.

```json
{
  "providerEventId": "evt-730",
  "providerAccountRef": "merchant-591",
  "tenantId": "tenant-B",
  "paymentId": "P42",
  "eventType": "payment.settled"
}
```

Không tin `tenantId`/`paymentId` chỉ vì webhook signature hợp lệ; cần resolve `merchant-591` và payment canonical thuộc integration/tenant đó. Một provider được tin để xác nhận settlement **không được** tự yêu cầu `role:assign` hoặc `invoice:approve` bằng event type tự chọn.

### Internal re-publish không “rửa sạch” input xấu

Khi webhook ingress publish lại qua một producer service có mTLS hợp lệ, message vẫn có thể mang dữ liệu sai. Trusted producer phải thực sự validate payload, bind tenant và ghi canonical event record. Consumer cần tiếp tục áp resource/action/state checks, không dùng luận điểm “message nội bộ nên luôn đúng”.

## 16. Delegation và impersonation không được xóa actor thật

Một nhân viên hỗ trợ Minh sử dụng phiên impersonation để thao tác thay Lan:

```text
Authenticated actor = support-minh
Effective subject = customer-lan / tp-A-17
Impersonation session = imp-238
Consumer executor = report-export-worker
Job action = report:export
```

Nếu message chỉ ghi `requestedBy=customer-lan`, worker và audit có thể gán hành động cho Lan dù Minh mới là người khởi xướng. Envelope/job nên giữ:

```json
{
  "actorAccountId": "support-minh",
  "effectiveTenantPrincipalId": "tp-A-17",
  "impersonationSessionId": "imp-238",
  "initiatorAction": "report:export",
  "executorServiceId": "report-export-worker"
}
```

Các giá trị này chỉ đáng tin sau khi consumer **resolve job, session và grants** bằng nguồn có thẩm quyền. Nếu phiên impersonation hết hạn/revoke, job cần được xử lý theo execution-time contract. Không dùng worker để phát dữ liệu vượt scope `VIEW_AS` hoặc hành động vốn bị cấm trong impersonation.

### Delegation grant

Một user có thể cấp `report:export` cho delegatee trong project A1. Worker cần:

- Truy đúng grant ID/chain, delegator/delegatee, tenant, action, object scope, expiry.
- Kiểm grant còn hiệu lực theo policy khi job được xử lý.
- Không nhận `delegated=true`, `onBehalfOf=admin` từ payload như Permit.
- Không tự dùng grant của người khác nếu consumer có tài khoản kỹ thuật toàn quyền.
- Audit authenticated initiator, effective principal, grant revision và executor.

### Ủy quyền bị thu hồi giữa enqueue và execution

```text
t1: Minh có D-101 và enqueue job.
t2: Lan revoke D-101.
t3: Worker xử lý job.
```

Nếu policy yêu cầu current delegation tại execution time, job phải bị Deny ở t3. Nếu domain dùng **approved intent** có hiệu lực độc lập với grant sau phê duyệt, phải có phạm vi, expiry, revocation mechanism và audit riêng; **không coi message snapshot là quyền vĩnh viễn**.

## 17. RBAC, ABAC, ACL/ReBAC và điều kiện theo object ở consumer

Ví dụ invoice approval qua message:

```text
Consumer = invoice-approval-worker
Initiator = Minh / tp-A-24
Action = invoice:approve
Invoice = P42 / tenant A / project A1
State = SUBMITTED
Amount = 23,000,000 VND
Creator = Minh
```

Minh có role `approver` cũng chưa đủ: nếu **maker–checker SoD** cấm cùng actor tự tạo và tự duyệt P42, worker phải chặn. Mô hình kiểm:

```text
CanProcessApproval =
  ServiceCanExecute(invoice-approval-worker)
  AND InitiatorAuthenticatedAndScoped
  AND HasActionPermission(initiator, invoice:approve)
  AND TenantAndObjectScopeAllowed
  AND StateAndAmountPolicySatisfied
  AND ActorNotConflictingMakerOrSubmitter
  AND Delegation/ImpersonationRestrictionsSatisfied
  AND ObligationsSatisfied
```

**Không suy owner, creator, amount, tenant, state từ message để quyết định** nếu DB nghiệp vụ đã thay đổi; worker cần load resource canonical ở thời điểm kiểm/commit. Message có thể tham chiếu version mong đợi để phát hiện conflict.

### RBAC role được gán không đồng nghĩa active role

Nếu hệ thống có Dynamic Separation of Duties (DSD), permission phải dựa trên **role/session activation hoặc approved action context** theo policy, không lấy union tất cả assigned roles của user. Với job chạy lâu, cần quyết định rõ session role activation snapshot có còn ý nghĩa ở execution time không; không hợp thức hóa một approve job nếu actor sau đó chuyển role và chính sách yêu cầu quyền hiện hành.

### ReBAC/ACL có thể đổi trong lúc queue

Minh thuộc project A1 khi enqueue nhưng bị loại khỏi project trước khi worker chạy. Nếu policy áp dụng current ACL, worker cần Deny. Trường `projectId=A1` ở payload không bảo đảm Minh còn membership; object cũng có thể bị chuyển project.

## 18. Đánh giá authorization tại thời điểm thực thi

Một request có ít nhất hai thời điểm:

```text
t_request: API kiểm quyền tạo job.
t_enqueue: job + outbox commit.
t_receive: worker nhận message.
t_check: worker resolve job/resource/policy.
t_commit: worker ghi side effect hoặc phát artifact.
t_ack: worker xác nhận đã xử lý message.
```

**Hai quyết định có thể khác nhau hợp lệ** nếu principal, policy, resource state hoặc scope đổi. Cần định nghĩa:

- Quyền **tại lúc yêu cầu** để tránh message không hợp lệ được enqueue.
- Quyền **tại lúc worker thực thi** để đáp ứng revocation/freshness.
- Điều kiện **ở điểm commit** để tránh TOCTOU.
- Semantics của các job đã được **phê duyệt bền vững** (nếu cho phép chạy sau revoke).

### Ví dụ revocation

```text
t1: Minh có report:export R42, job accepted.
t2: Minh bị thu hồi project membership.
t3: Worker nhận job, chỉ tin requestPolicyVersion ở t1.
t4: Worker xuất report với dữ liệu nhạy cảm.
```

Nếu contract yêu cầu current permission ở t3/t4, đây là lỗi bảo mật. **Message `accepted` không phải một Permit bất biến.**

### Chọn consistency contract

| Mức | Ý nghĩa | Cần chứng minh |
| --- | --- | --- |
| **Strong revocation** | Không side effect mới dựa vào quyền bị revoke sau mốc hiệu lực | Online recheck/locking/version fencing |
| **Bounded delay** | Có độ trễ tối đa được công bố | Cache TTL/invalidation/telemetry |
| **Approved intent** | Job đã được phê duyệt có quyền riêng đến expiry/abort | Approval token/record, scope, state, revocation mechanism |

Không mặc định strict khi dữ liệu chỉ eventually consistent. Với thanh toán/xuất dữ liệu nhạy cảm, nên ưu tiên kiểm đủ mới gần thời điểm commit/phát file.

## 19. Consumer phải có policy riêng cho operation nhạy cảm

Danh sách action cho workload có thể khác action của initiator:

| Workload | Business operation | Workload action | Initiator/source check |
| --- | --- | --- | --- |
| `export-worker` | Xuất report | `report:execute_export_job` | `report:export` hoặc approved intent |
| `approval-worker` | Duyệt invoice | `invoice:execute_approval` | `invoice:approve` + SoD |
| `notification-worker` | Gửi thông báo | `notification:send_for_event` | Event source/recipient scope |
| `indexer` | Index document | `search:index_document` | Verified domain event, field visibility |
| `retention-worker` | Archive hết hạn | `retention:archive_expired` | System principal, state/hold |
| `billing-worker` | Ghi settlement | `ledger:record_settlement` | Verified provider event + state machine |

**Workload actions** giúp ngăn một consumer được phép `search:index_document` lại gọi `role:assign` ở downstream chỉ vì có service certificate hợp lệ. Tương tự, user có `report:export` cũng không tự được chạy retention/admin scripts.

### Quyền gọi downstream

Ví dụ `report-export-worker` gọi `ReportService.ExportJob`:

```text
Request authentication:
  callerService = report-export-worker
  audience = report-service

Authorization:
  callerService can invoke ExportJob
  AND canonical job authorized and current
  AND data/tenant/field constraints satisfied
```

Không cho downstream tin `X-Service-Name`/`X-Actor-Id` do client tùy ý gửi; dùng credential/bound context đã verify.

## 20. Consumer theo mô hình event reaction vẫn có quyền bị giới hạn

Một search indexer nhận `DocumentUpdated` từ Documents service. Nó có thể hợp lệ khi chỉ dùng service principal:

```text
Producer = documents-domain-service
Consumer = search-indexer
Action = search:update_index
Document = doc-A-42
Index policy = exclude internalNotes, redact PII
```

Indexer không cần giả **tác giả document** để hoạt động; nhưng vẫn cần:

- Xác thực upstream producer và event provenance.
- Đọc document từ nguồn đáng tin theo đúng tenant.
- Chỉ index fields được policy cho phép; không lấy `full_row` rồi publish index cho mọi user.
- Bảo vệ search results bằng **query-time authorization**, vì ACL có thể đổi sau index.
- Ghi event/job outcome và downstream service identity.

### Notification consumer

Consumer gửi `InvoiceApproved` tới một recipient phải kiểm ai được nhận thông báo và chứa fields nào. Event được phát bởi domain service đáng tin **không tự làm email của customer B được phép gửi cho customer A**. Kiểm canonical recipient/tenant/template và field redaction; không tin `emailTo` từ message nếu người gửi không được phép quyết định recipient.

### Event thật nhưng resource đổi

Một `DocumentUpdated` event được publish khi D42 thuộc A1; trước khi indexer chạy, D42 chuyển sang project A2. Consumer phải biết mình index snapshot-at-event hay current state; nếu snapshot chứa dữ liệu đã bị reclassified, không được vô tình đưa nó vào index có visibility cũ. Cần explicit event/version semantics và ACL freshness.

## 21. Broker ACL, topic/queue segregation và least privilege

Ngoài business authorization, cần hạn chế những principal nào có thể:

- Publish/produce message type/topic hoặc exchange.
- Consume/subscribe từ queue/topic.
- Commit offsets/ack/delete messages.
- Create/delete topic/queue và thay ACL.
- Replay/reprocess từ DLQ.
- Read payload lịch sử hoặc retention log.
- Publish các event đặc quyền như `RoleGranted` hoặc `PaymentSettled`.

**Ví dụ mô hình chính sách**, không phải cú pháp ACL cụ thể:

| Principal | Consume | Produce | Admin/replay |
| --- | --- | --- | --- |
| `report-api-service` | Không cần consume export queue | `report.export.requested` | Không |
| `report-export-worker` | `report.export.requested` | `report.export.completed` | Không |
| `invoice-domain-service` | Workflow command theo contract | `invoice.approved` | Không |
| `notification-worker` | `*.notification_eligible` đã kiểm | Delivery result | Không |
| `security-operator` | Theo approved investigative scope | Không tùy ý phát finance event | Limited break-glass |

Wildcard `*` trên toàn broker dễ mở rộng hơn dự kiến. Đặt ACL tối thiểu theo **environment, topic, consumer group và action**, hỗ trợ rotation, review, revoke, audit configuration drift.

### Topic chỉ là kênh vận chuyển

Topic tên `tenant-A-events` có thể giúp phân tách, nhưng **không thay kiểm tenant/resource trong consumer**. Topic đa tenant càng phải giữ tenant binding, và một worker có quyền đọc nhiều topics không tự được xem mọi customer data.

## 22. Replay, retry và at-least-once delivery không được nhân quyền

Các hệ thống messaging phổ biến có thể giao message nhiều lần do retry, timeout, rebalancing hoặc ack bị mất. Consumer phải giả định có thể:

```text
message M delivered
worker commits DB side effect
worker crashes before ack
message M redelivered
```

Nếu xử lý `RefundRequested`, việc chạy hai lần có thể gây hai refund dù action ban đầu chỉ hợp lệ một lần. **Idempotency phải ràng buộc với action/resource/tenant và state machine**, không chỉ trả cùng HTTP status.

### At-least-once, exactly-once và external side effects

Một broker có tính năng exactly-once trong một phạm vi transaction/stream processing cụ thể **không bảo đảm** exactly-once với mọi database, email, payment provider và object storage ở bên ngoài. Cần outbox/inbox, idempotency key, unique constraints và compensating actions theo domain.

### Replay cũng cần authorization tại execution time

Một message `ExportRequested` từ tháng trước có thể vẫn tồn tại trong retention log. Khi người vận hành replay sau role revoke, consumer không được dùng `requestWasAuthorized=true` ở thời điểm cũ để phát dữ liệu trái policy nếu contract đòi quyền hiện hành.

### Idempotency namespace

Một key `messageId=123` có thể xuất hiện từ hai producers hoặc hai tenants. Không dedupe bằng key toàn cục nếu hệ thống ID không thực sự global/canonical; thiết kế:

```text
dedupeKey =
  trustedProducerId + messageType + tenantId + messageId
```

Đây là **một lựa chọn**, không là công thức đủ cho mọi domain: có thể cần canonical job ID, effect ID, action version, approval round, recipient và expected resource state. Dedupe không được bỏ authorization và không được làm tenant A “nuốt” message tenant B.

## 23. SQL: canonical job, producer và audit identity

Một mô hình PostgreSQL rút gọn cho job theo người yêu cầu:

```sql
CREATE TABLE tenant_principals (
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    account_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')
    ),
    entitlement_version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, principal_id),
    UNIQUE (tenant_id, principal_id, account_id)
);

CREATE TABLE export_jobs (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    initiator_account_id UUID NOT NULL,
    initiator_principal_id UUID NOT NULL,
    requested_action TEXT NOT NULL
      CHECK (requested_action = 'report:export'),
    report_id UUID NOT NULL,
    project_id UUID NOT NULL,
    destination_ref TEXT NOT NULL,
    delegation_id UUID,
    state TEXT NOT NULL CHECK (
      state IN (
        'QUEUED', 'PROCESSING', 'DENIED',
        'COMPLETED', 'FAILED', 'CANCELLED'
      )
    ),
    version BIGINT NOT NULL DEFAULT 1,
    expected_report_version BIGINT,
    policy_version_at_request TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (
      tenant_id, initiator_principal_id, initiator_account_id
    ) REFERENCES tenant_principals (
      tenant_id, principal_id, account_id
    ),
    UNIQUE (tenant_id, initiator_account_id, idempotency_key),
    CHECK (expires_at > created_at)
);

CREATE TABLE messaging_outbox (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    message_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);

CREATE TABLE messaging_inbox (
    consumer_service_id TEXT NOT NULL,
    trusted_producer_id TEXT NOT NULL,
    message_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    message_type TEXT NOT NULL,
    processing_state TEXT NOT NULL CHECK (
      processing_state IN ('CLAIMED', 'COMPLETED', 'REJECTED')
    ),
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,
    PRIMARY KEY (
      consumer_service_id, trusted_producer_id,
      message_id, tenant_id, message_type
    )
);

CREATE TABLE export_job_audit (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    job_id UUID NOT NULL,
    initiator_account_id UUID NOT NULL,
    executor_service_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    action_code TEXT NOT NULL,
    resource_id UUID NOT NULL,
    policy_version TEXT,
    decision TEXT NOT NULL,
    outcome TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (tenant_id, job_id)
      REFERENCES export_jobs (tenant_id, id)
);
```

**Schema phục vụ học tập, không phải hệ thống production hoàn chỉnh.** Chưa có bảng report/project, destination ACL, resource owner, entitlement snapshot governance, approval chain, webhook source, outbox claim/lock, inbox retry lease, trạng thái artifact, audit immutability và transaction isolation details. `tenant_id` của job cần foreign keys/validation sang report thuộc đúng tenant; `idempotency_key` phải có retention và semantics theo effect. `lease_owner` là diagnostic/lease key, **không tự chứng minh workload identity**.

### Vì sao có cả initiator và executor?

`initiator_account_id` và `initiator_principal_id` ghi người yêu cầu dưới tenant context. `executor_service_id` ở audit ghi workload thực thi. Nếu chỉ lưu một cột `created_by=system`, sau này không tìm được human initiator. Nếu chỉ lưu `created_by=Minh`, lại không biết worker nào và phiên bản deploy nào tạo artifact.

### Identity từ DB không còn active thì sao?

FK chỉ bảo đảm một principal tồn tại, **không** bảo đảm còn `ACTIVE`. Worker phải kiểm membership, role/grant, delegation và policy hiện tại theo execution contract. Một cột `policy_version_at_request` là bằng chứng lịch sử, **không phải Permit đương nhiên**.

## 24. Transactional outbox: không tạo message mồ côi

Hai thao tác nguy hiểm:

```text
1. API publish message trước khi commit job DB.
   -> Worker nhận job không tồn tại / chưa được duyệt.

2. API commit job DB trước, rồi publish trực tiếp thất bại.
   -> User nhận job accepted nhưng không có message để worker chạy.
```

**Transactional outbox** đặt job và event cần phát trong **một DB transaction**:

```sql
BEGIN;

-- Bước authorization đã xác minh principal, action, report
-- và policy. Ghi data dưới trusted tenant/account values.

INSERT INTO export_jobs (
  tenant_id, id,
  initiator_account_id, initiator_principal_id,
  requested_action, report_id, project_id,
  destination_ref, state, policy_version_at_request,
  idempotency_key, expires_at
) VALUES (
  :verified_tenant_id, :new_job_id,
  :authenticated_actor_id, :verified_tenant_principal_id,
  'report:export', :canonical_report_id, :verified_project_id,
  :validated_destination_ref, 'QUEUED', :policy_version,
  :idempotency_key, :expires_at
);

INSERT INTO messaging_outbox (
  id, tenant_id, aggregate_id,
  aggregate_version, message_type, payload
) VALUES (
  :outbox_id, :verified_tenant_id, :new_job_id,
  1, 'ReportExportRequested', :minimal_job_ref_jsonb
);

COMMIT;
```

Outbox publisher chạy bằng **một workload identity riêng**, được phép đọc/publish đúng queue/event types; chỉ gửi khi transaction đã commit, có retry và idempotency. Cùng event có thể được publish lặp khi publisher crash sau publish nhưng trước `published_at`; consumer vẫn phải xử lý duplicate.

### Outbox không tự enforce quyền

Nếu producer cho user gửi `tenantId=B` mà không kiểm, outbox chỉ làm sai lầm đó bền vững hơn. Authorization của request phải hoàn tất trước khi tạo job/outbox, và các dữ liệu canonical phải ràng buộc actor + tenant + resource.

### Thành công của API không phải thành công của job

Response `202 Accepted` nên mô tả “yêu cầu đã được tiếp nhận” và trả job ID. Nó **không đồng nghĩa** report đã xuất hợp lệ. Job có thể chuyển `DENIED` nếu quyền bị revoke trước execution. Cần status API bảo vệ tenant/object và không để đoán job ID để xem kết quả của người khác.

## 25. Inbox, idempotency và “ack sau khi nào?”

Consumer có thể nhận lại message do retry/partition rebalance hoặc visibility timeout. Một inbox giúp lưu trạng thái xử lý cho **consumer effect cụ thể**:

```text
Receive M
  -> Authenticate service/source, parse schema
  -> Check canonical job
  -> Claim work atomically
  -> Authorize action at execution time
  -> Execute guarded effect
  -> Commit job outcome + audit/inbox state
  -> Ack/commit offset when durable state established
```

**Thứ tự trên là mô hình logic.** Tùy broker, cách `ack`, commit offset, visibility timeout, transaction và partition ordering khác nhau. Không đồng nhất một transaction DB với broker transaction nếu không có cơ chế phối hợp.

### Nếu side effect đã commit nhưng ack thất bại

Message đến lại; worker phải phát hiện **effect đã hoàn thành** và không chạy lại refund/approval/export tùy nghiệp vụ. Dùng unique effect ID/state guard/idempotency key. Trả `already completed` theo logic có kiểm **job scope/identity**, không coi duplicate là lý do bỏ authentication.

### Nếu check authz Deny thì ack hay retry?

Phải phân biệt:

- **Permanent authorization denial:** grant bị revoke, user không có quyền, tenant mismatch → không retry vô hạn với kỳ vọng sẽ Allow; ghi `DENIED`/audit và ack/quarantine theo policy.
- **Transient PDP/PIP outage:** không thực hiện, có thể retry/backoff với TTL/dead-letter theo vận hành.
- **Malformed/unknown message:** reject/quarantine; không auto-dispatch bằng quyền admin.
- **Concurrency conflict:** re-evaluate hoặc dừng theo idempotency/expected version, không bỏ guards để thành công.

Không “chuyển” Deny thành success business; có thể ack **message delivery** sau khi đã ghi một outcome `DENIED` bền vững, để tránh vô hạn reprocessing, nhưng hệ thống nghiệp vụ vẫn ghi rằng action **không được thực thi**.

### Quản lý processing lease

Một inbox row `CLAIMED` có thể bị bỏ lại khi worker crash. Nếu cho worker khác claim sau timeout, cần **fencing token/lease generation** để worker cũ không commit đồng thời khi sống lại. `lease_owner="pod-7"` chỉ là chuỗi; phải có quyền workload/canonical claim và version guard.

## 26. SQL: claim job và chống hai worker xử lý cùng lúc

Ví dụ transaction claim job có lease:

```sql
UPDATE export_jobs
SET state = 'PROCESSING',
    lease_owner = :verified_executor_service_instance_ref,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '2 minutes',
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :canonical_job_id
  AND expires_at > CURRENT_TIMESTAMP
  AND (
    state = 'QUEUED'
    OR (
      state = 'PROCESSING'
      AND lease_until < CURRENT_TIMESTAMP
    )
  )
  AND version = :expected_job_version
RETURNING id, state, version, lease_until;
```

Nếu `RETURNING` rỗng, worker không được coi “đã claim thành công” hoặc trực tiếp tạo artifact. Một lease dài không thay việc kiểm authorization lúc execution; một lease hết hạn **không tự bảo đảm** worker cũ đã dừng làm việc.

### Guard khi hoàn tất

```sql
UPDATE export_jobs
SET state = 'COMPLETED',
    lease_owner = NULL,
    lease_until = NULL,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :job_id
  AND state = 'PROCESSING'
  AND version = :claimed_job_version
  AND lease_owner = :claimed_lease_owner
  AND lease_until > CURRENT_TIMESTAMP
RETURNING id, version;
```

Đây chỉ là **một lớp chống lost update**. Nếu artifact đã được gửi ra bên ngoài trước câu `UPDATE` hoàn tất, DB guard thất bại vẫn không “thu hồi” được dữ liệu đã phát. Phải thiết kế **private staging artifact → commit job authorization/result → guarded publication/download** và idempotency tương ứng.

### Race với revoke

Giả sử worker kiểm permission ở t1, role của Minh bị revoke ở t2, worker ghi file vào nơi public ở t3. Job version guard **chưa đủ** vì role state thay đổi ở bảng/service khác. Cần revalidation và một consistency/revocation contract: khóa/entitlement version/canonical policy snapshot hợp lệ hoặc check trước phát dữ liệu. Nếu không thể đạt strict consistency bằng hệ thống hiện tại, đừng tuyên bố quyền bị thu hồi tức thì.

## 27. TypeScript: phân biệt VerifiedConsumer và VerifiedInitiator

Một kiểu dữ liệu giúp giảm lỗi nhầm actor với executor:

```ts
type VerifiedWorkload = Readonly<{
  kind: "WORKLOAD";
  serviceId: string;
  brokerAudience: string;
  deploymentEnvironment: "production" | "staging";
  sessionRef: string;
}>;

type VerifiedInitiator = Readonly<{
  kind: "HUMAN";
  accountId: string;
  tenantPrincipalId: string;
  tenantId: string;
  entitlementVersion: number;
}>;

type VerifiedSystemAuthority = Readonly<{
  kind: "SYSTEM";
  serviceId: string;
  policyGrantId: string;
  tenantScopeId: string;
}>;

type TrustedJobContext = Readonly<{
  executor: VerifiedWorkload;
  initiator: VerifiedInitiator | VerifiedSystemAuthority;
  producerServiceId: string;
  tenantId: string;
  jobId: string;
  messageId: string;
  messageType: "ReportExportRequested";
  action: "report:export";
  requestId: string;
}>;
```

**TypeScript type không xác minh identity runtime**. Không cho bất kỳ consumer nào `JSON.parse(payload) as TrustedJobContext` rồi tin các field này. Một context tin cậy chỉ được tạo sau:

1. Broker/workload authentication theo nguồn hạ tầng.
2. Verify producer/source, message type/schema/integrity.
3. Resolve canonical job/initiator/tenant từ DB.
4. Resolve current membership/delegation/approval bằng PIP.
5. Map required action từ handler policy được quản trị.

### Phân biệt initiator type khi dùng system job

Không nên tạo `VerifiedInitiator {accountId: "system"}` để lách xác thực user. Một system job có **VerifiedSystemAuthority** riêng, action/method/tenant scope riêng; consumer chỉ Permit nếu policy rõ cho service làm việc đó.

## 28. TypeScript: xây trusted context từ message

Pseudocode cho một adapter:

```ts
type RawDelivery = Readonly<{
  body: unknown;
  brokerDeliveryId: string;
  authenticatedSubscriberServiceId: string;
  authenticatedPublisherServiceId?: string;
}>;

async function resolveExportJobContext(
  delivery: RawDelivery,
  runtime: ConsumerRuntimeIdentity
): Promise<{
  context: TrustedJobContext;
  job: CanonicalExportJob;
}> {
  // Runtime/workload credentials đã được verify với broker.
  const executor = await workloadIdentity.verifyConsumerRuntime({
    runtime,
    allowedServiceId: "report-export-worker",
    requiredQueue: "report-export-jobs"
  });

  const msg = parseAndValidateExportMessage(delivery.body);
  if (msg.type !== "ReportExportRequested") {
    throw new PermanentMessageRejection("UNKNOWN_TYPE");
  }

  const source = await messageSourceVerifier.verify({
    delivery,
    expectedProducerServiceId: "report-api-service",
    messageId: msg.messageId,
    expectedSchemaVersion: msg.schemaVersion
  });
  if (!source.verified) {
    throw new PermanentMessageRejection("UNTRUSTED_PRODUCER");
  }

  const job = await exportJobs.findCanonical({
    tenantId: msg.tenantId,
    jobId: msg.jobId
  });
  if (!job || job.version !== msg.jobRevision) {
    throw new PermanentMessageRejection("JOB_NOT_CURRENT");
  }
  if (job.requestedAction !== "report:export") {
    throw new PermanentMessageRejection("UNEXPECTED_JOB_ACTION");
  }

  const principal = await identities.findTenantPrincipal({
    tenantId: job.tenantId,
    principalId: job.initiatorPrincipalId,
    accountId: job.initiatorAccountId
  });
  if (!principal) throw new AuthorizationDeniedError();

  return {
    job,
    context: {
      executor,
      initiator: {
        kind: "HUMAN",
        accountId: principal.accountId,
        tenantPrincipalId: principal.id,
        tenantId: principal.tenantId,
        entitlementVersion: principal.entitlementVersion
      },
      producerServiceId: source.verifiedProducerId,
      tenantId: job.tenantId,
      jobId: job.id,
      messageId: msg.messageId,
      messageType: "ReportExportRequested",
      action: "report:export",
      requestId: source.correlationId
    }
  };
}
```

**Các interfaces/helper là giả định, không phải code production chạy ngay.** Một số brokers không cung cấp `authenticatedPublisherServiceId` per-message sau khi lưu, nên `messageSourceVerifier` phải dựa trên cơ chế có thật trong kiến trúc: signed envelope, trusted ingress, job DB, topic producer ACL, audit provenance và tamper-proof boundaries. Không dùng field không tồn tại rồi tự khẳng định producer đã được xác thực.

**Version nuance:** nếu job revision tăng khi claim/heartbeat, so `msg.jobRevision === job.version` sẽ từ chối duplicate hợp lệ. Production cần tách `requestRevision` (immutable intent reference) khỏi `processingVersion`/lease, hoặc thiết kế handler nhận stale message rồi tra job terminal state/idempotency thay vì “một version cho mọi thứ”.

## 29. TypeScript: PEP ở consumer cho user-initiated export

```ts
async function handleExportRequested(
  delivery: RawDelivery,
  runtime: ConsumerRuntimeIdentity
) {
  const { context, job } =
    await resolveExportJobContext(delivery, runtime);

  const report = await reports.findCanonical({
    tenantId: context.tenantId,
    reportId: job.reportId
  });
  if (!report || report.projectId !== job.projectId) {
    throw new AuthorizationDeniedError();
  }

  // Handler này chỉ xử lý user-initiated export; system job có policy riêng.
  if (context.initiator.kind !== "HUMAN") {
    throw new AuthorizationDeniedError();
  }

  const currentPrincipal = await identities.requireActiveTenantPrincipal({
    tenantId: context.tenantId,
    accountId: context.initiator.accountId,
    principalId: context.initiator.tenantPrincipalId
  });

  // Bắt buộc check cả quyền service và quyền initiator.
  const decision = parseValidatedDecision(await pdp.evaluate({
    subject: {
      executorServiceId: context.executor.serviceId,
      initiatorAccountId: currentPrincipal.accountId,
      initiatorPrincipalId: currentPrincipal.id,
      tenantId: context.tenantId
    },
    action: "report:export",
    resource: {
      type: "report",
      id: report.id,
      tenantId: report.tenantId,
      projectId: report.projectId,
      classification: report.classification,
      ownerPrincipalId: report.ownerPrincipalId,
      version: report.version
    },
    context: {
      messageId: context.messageId,
      jobId: context.jobId,
      destinationRef: job.destinationRef
    }
  }));

  if (decision.effect !== "PERMIT") {
    await exportJobs.markDeniedAndAudit({
      tenantId: context.tenantId,
      jobId: job.id,
      initiatorId: currentPrincipal.accountId,
      executorServiceId: context.executor.serviceId,
      decision
    });
    return;
  }

  const obligations = obligationEnforcer.validate(decision.obligations);
  await obligationEnforcer.requireBeforeExecution(obligations);

  await exportWorkflow.executeWithCurrentAuthorization({
    context,
    jobId: job.id,
    expectedJobRevision: job.version,
    reportId: report.id,
    expectedReportVersion: report.version,
    requiredObligations: obligations,
    authorizationEvidence: decision
  });
}
```

**Đoạn code mang tính minh họa kiến trúc, chưa đầy đủ cho production.** Guard `context.initiator.kind === "HUMAN"` phân biệt user-initiated job với system job; còn phải xử lý lỗi PDP/PIP/timeout bằng fail closed, quyền user thay đổi và consumer/job claim. `executeWithCurrentAuthorization` phải recheck các điều kiện cần tại commit/phát artifact; **không được coi tên hàm hoặc các argument expectedVersion là bảo chứng an toàn**.

### Worker không được lấy quyền chỉ từ broker

Một nhánh không an toàn:

```ts
// SAI: đã nhận được message => tự cho phép xuất dữ liệu.
if (brokerMessageReceived && consumerHasDbCredential) {
  await reports.exportAll(message.tenantId, message.reportId);
}
```

Broker subscription và database connection không chứng minh initiator có `report:export`, cũng không chứng minh `reportId` thuộc `tenantId` đó.

## 30. Policy Rego v1 minh họa: executor và initiator

Một policy **Rego v1** mô tả điều kiện tối thiểu cho user-initiated report export:

```rego
package messaging.export

import rego.v1

default allow := false

trusted_executor if {
  input.executor.authenticated == true
  input.executor.service_id == "report-export-worker"
  input.executor.allowed_action == "report:execute_export_job"
}

trusted_message if {
  input.message.source_verified == true
  input.message.canonical_job_verified == true
  input.message.message_type == "ReportExportRequested"
  input.message.job_tenant_id == input.resource.tenant_id
}

valid_initiator if {
  input.initiator.account_active == true
  input.initiator.tenant_membership_active == true
  input.initiator.tenant_id == input.resource.tenant_id
  input.initiator.can_export_this_report == true
}

valid_resource if {
  input.action == "report:export"
  input.resource.state == "READY"
  input.resource.project_scope_allowed == true
  input.resource.classification_allowed == true
}

allow if {
  trusted_executor
  trusted_message
  valid_initiator
  valid_resource
  input.context.destination_allowed == true
  input.context.obligations_supported == true
}
```

**Policy chỉ để giảng giải**, không phải Rego đầy đủ cho production. Các cờ `authenticated`, `source_verified`, `canonical_job_verified`, `can_export_this_report`, `project_scope_allowed` và `obligations_supported` **phải được tính từ nguồn server/PIP đã xác thực**, không đọc trực tiếp từ JSON message/client. Một implementation thật có thể đưa checks vào data/policy thay vì Boolean trust flags.

### Thiếu dữ liệu phải không Permit

Rego `default allow := false` giúp tránh Allow khi rule không match, nhưng PEP còn phải phân biệt engine error, input malformed, timeout và policy version mismatch. Một lỗi `PDP unavailable` không được đổi thành `allow=true` vì “job cần chạy cho kịp”.

### System event có policy khác

Đừng dùng rule `initiator.can_export_this_report` cho `RetentionSweep` không có human user. Tạo policy riêng cho `system principal + retention state + legal hold + tenant scope`. Không thêm `OR executor.isAdmin` để bỏ kiểm dữ liệu cho mọi message.

## 31. Retry, DLQ và replay là các entry point đặc quyền

Một message bị lỗi có thể được chuyển vào **Dead-Letter Queue (DLQ)** và sau đó được người vận hành hoặc tool tự động replay. Quyền replay **khác quyền xem status** và khác quyền consume thông thường:

```text
Normal flow:
  report-export-jobs -> report-export-worker

Failure flow:
  report-export-jobs -> report-export-dlq

Operations:
  inspect DLQ
  modify/replay selected message
  replay batch
  force complete/cancel job
```

Nếu một operator có thể chỉnh `initiatorId`, `tenantId` hoặc `messageType` rồi replay dưới service identity có quyền rộng, công cụ vận hành trở thành **đường nâng quyền**.

### Chặn thao tác tùy ý

- Có action `message:inspect_dlq`, `message:replay`, `job:cancel` và `job:force_transition` riêng theo tenant/topic/type.
- Chỉ replay **canonical message/job** hoặc tái tạo envelope từ dữ liệu được validate; không tin raw JSON đã được sửa ngoài kiểm soát.
- Không cho `forceRetry=true` hoặc `skipAuthz=true` từ một user body bypass PDP.
- Re-evaluate initiator/system authority, resource state, revocation và TTL tại lần xử lý mới.
- Ghi operator actor, nguyên nhân, ticket/approval, message/job IDs, old/new version và outcome.
- Giới hạn replay batch, rate và effect scope; xử lý dedupe/idempotency.
- Không cho DLQ reader xem raw PII/secrets vượt `message:read_payload` policy.

### Poison message và retry vô hạn

Message không hợp schema hoặc cố gắng mở quyền sai không nên được retry nóng hàng nghìn lần. Có thể quarantine vĩnh viễn theo reason code; với dependency timeout dùng backoff có giới hạn và quan sát. **Retry policy không được biến Deny thành Permit**, không sửa payload sang `initiator=system` để “cho chạy”.

## 32. Revocation, authorization cache và job tồn đọng

Một consumer có thể giữ cached decision:

```text
t1: Check(Minh, report:export, R42) = PERMIT.
t2: Minh mất membership project A1.
t3: Worker khác dùng cache user+action = true để xuất R42.
```

Cache key `Minh:report:export` không phân biệt tenant, report, project, policy version và membership revision. Một key/version strategy cần cân nhắc:

```text
executorServiceId
  + initiatorAccountId
  + initiatorTenantPrincipalId + effectiveTenant
  + action
  + resourceType/resourceId/resourceVersion
  + role/ACL/delegation/entitlement revision
  + policyVersion
  + relevant context/destination
```

Đây là **các chiều cần xét**, không phải công thức key bắt buộc. Nếu cache dựa trên reliable invalidation khác, vẫn phải đáp ứng freshness SLA. **Không share Permit giữa two tenants, two jobs khác scope hoặc service/system user**.

### Một access token đã hết quyền

JWT chứa role claim snapshot có thể còn valid về chữ ký và `exp` nhưng quyền tenant đã bị thu hồi. Nếu worker truyền token user cũ từ lúc enqueue rồi coi nó là bằng chứng current permission, có thể vượt revoke SLA. Nên kiểm entitlement/session/grant version, introspection hoặc policy evaluation hiện hành; token không được lưu raw trong queue lâu dài nếu không cần.

### Backlog lớn

Nếu queue chậm nhiều giờ, hàng nghìn jobs được chấp nhận trong điều kiện policy cũ. Consumer cần **kiểm tại execution time** hoặc cơ chế approved intent có thời hạn/revocation đã định; một lần quét permissions trước enqueue không đủ. Theo dõi backlog age, number of stale-authority rejects và worker processing delay.

## 33. TOCTOU ở worker: quyền đổi giữa check và commit

Một lỗ hổng:

```text
t1: Worker claim job, PDP PERMIT.
t2: Admin revoke report:export của Minh.
t3: Report đổi classification INTERNAL -> RESTRICTED.
t4: Worker ghi artifact vào URL có thể tải rộng rãi.
```

Nếu execution policy yêu cầu quyền hiện hành tới t4, cần **revalidation hoặc fencing** ở đúng điểm release. Một số biện pháp:

1. Gắn resource version và membership/ACL/policy versions vào decision evidence.
2. Recheck canonical resource và authority trước commit/report query/download publication.
3. Trong cùng DB, có thể dùng row locks/version guard nhất quán; với policy store phân tán cần explicit consistency protocol.
4. Ghi artifact private trước, chỉ phát quyền download sau khi bảo đảm user được phép nhận.
5. Nếu authorization không thể kiểm được khi service lỗi, fail closed cho protected release.
6. Với job dài, chia thành checkpoints/batches và xét đổi quyền giữa các checkpoints.

### Đừng đánh đồng “đã tạo file” với “đã phát dữ liệu”

Một temporary private artifact có thể bị tạo dưới quyền service khi chờ xác minh, nhưng việc phát link/tải file cho người dùng là **một enforcement point khác**. Nếu file được ghi vào public bucket trước check quyền, không thể dùng DB rollback để thu hồi dữ liệu đã lộ.

### Concurrency với cancellation

```text
Worker: PROCESSING job-501, lease version 9.
User: CANCELLED job-501, version 10.
Worker: try mark COMPLETED with expected version 9.
```

Update guard phải thất bại; worker không được phát artifact như completed sau cancel. Nếu external side effect đã xảy ra trước đó, cần quy trình compensation/cancellation semantics riêng. Đừng retry bằng cách bỏ `expectedVersion` hoặc reset state sang PROCESSING.

## 34. Audit danh tính đầy đủ qua message và side effect

Một event nội bộ:

```json
{
  "eventType": "message_authorization_evaluated",
  "messageId": "msg-8001",
  "jobId": "job-501",
  "correlationId": "corr-913",
  "causationId": "request-501",
  "messageType": "ReportExportRequested",
  "verifiedProducerServiceId": "report-api-service",
  "executorServiceId": "report-export-worker",
  "initiatorActorId": "account-24",
  "initiatorTenantPrincipalId": "tp-A-24",
  "tenantId": "tenant-A",
  "action": "report:export",
  "resourceType": "report",
  "resourceId": "R42",
  "policyVersion": "authz-v13",
  "decision": "DENY",
  "reasonCode": "PROJECT_MEMBERSHIP_REVOKED",
  "enforcementOutcome": "ARTIFACT_NOT_RELEASED",
  "attempt": 2
}
```

**Định dạng minh họa**. Tùy system có thể thêm deployment build ID, consumer group, partition/offset, queue receipt/message key, authorization dependency revisions, job/resource versions, lease generation và DLQ route. Những chi tiết đó giúp điều tra **worker instance và hop nào** xử lý message, nhưng không nên khiến audit quá lớn hoặc lộ secrets.

### Ba loại sự kiện cần liên kết

| Giai đoạn | Ý nghĩa | Trường cơ bản |
| --- | --- | --- |
| **Request accepted/denied** | API có cho tạo job? | actor, tenant, action, resource, policy |
| **Message delivered/processed** | Workload nào nhận, producer nào được verify? | message ID, executor, source, attempt, trace |
| **Side effect committed/released** | Dữ liệu/approval/payment thực sự xảy ra? | resource version, outcome, initiator, executor |

Một log `PDP DENY` không chứng minh dữ liệu an toàn nếu file/signed URL đã được phát. Một log `COMPLETED` chỉ ghi service identity không đủ quy trách nhiệm human initiator khi hành động xuất phát từ user.

### Cẩn trọng với correlation ID

`correlationId` và `causationId` giúp kết nối tracing, không phải credential. Client có thể cung cấp request ID giả/trùng; server nên chuẩn hóa hoặc cấp internal ID. Không dùng `traceId` làm bằng chứng authorization hoặc để truy dữ liệu của tenant khác.

### Privacy và audit integrity

Message payload có thể chứa PII hoặc dữ liệu tài chính. Không log raw token, secret, full report, attachment contents hay toàn body chỉ để debug. Phân quyền `audit:read` theo tenant/object và giữ immutable/append-only evidence phù hợp; người thực thi job không nên có quyền xóa log của chính mình. Retention và xóa dữ liệu phải theo quy định tổ chức.

## 35. Quan sát vận hành danh tính consumer

Một hệ thống nhiều consumer cần biết:

| Chỉ số | Câu hỏi |
| --- | --- |
| Consumer authn failures | Workload nào không xác thực được với broker/downstream? |
| Unauthorized topic access | Service nào cố consume/publish topic không được cấp? |
| Producer provenance failures | Message nào không xác minh được nguồn? |
| Missing initiator context | Những user-initiated jobs nào thiếu actor/tenant principal? |
| Tenant/resource mismatch | Job nào đề nghị tài nguyên ngoài tenant? |
| Policy Deny/Indeterminate count | Có attack, cấu hình sai hay revocation hợp lệ? |
| Job backlog age | Quyền tại enqueue có thể stale bao lâu? |
| Grant/role version lag | Worker nào dùng entitlement/policy revision quá cũ? |
| Duplicate delivery/effect | Có replay tạo side effect trùng không? |
| DLQ/replay count | Operator nào replay, vì sao, vào tenant nào? |
| Unauthorized artifact releases | Dữ liệu có bị phát sau Deny/cancel/revoke không? |
| Audit provenance completeness | Bao nhiêu effect thiếu initiator hoặc executor? |

Không đặt `accountId`, `reportId` hay toàn `messageId` làm metric labels có cardinality rất cao; chi tiết theo object đưa vào trace/audit có kiểm soát quyền. Có thể tạo alerts cho consumer mới dùng topic nhạy cảm, service credentials quá rộng, missing actor identity hoặc bất thường cross-tenant.

### Reconciliation độc lập

Định kỳ so:

```text
export_jobs COMPLETED
  ↔ audit events committed
  ↔ object storage artifacts published
  ↔ notification events
  ↔ verified initiator permissions/evidence
```

Nếu job status `DENIED` nhưng có artifact downloadable, đó là sự cố enforcement, không phải lỗi UI đơn thuần.

## 36. Những lỗi triển khai điển hình

**1. Tin consumer group ID như identity.** Một string group ID không thay workload authentication.

**2. Dùng chung một broker credential cho mọi workers.** Một service bị compromise đọc/publish topics không liên quan.

**3. Có quyền consume topic nghĩa là có mọi business permission.** Broker ACL không xác minh từng action/object.

**4. Gán `requestedBy=system` cho mọi message.** Làm mất initiator thật và mở đường chạy công việc user bằng quyền service.

**5. Tin `initiatorId` trong payload.** Client có thể giả actor/tenant/role ở bước enqueue.

**6. Tin producer authenticated là payload luôn đúng.** Producer có thể nhận input chưa validate hoặc bị compromise.

**7. Dùng field `requestedAction` để dispatch reflection.** Payload có thể kích hoạt method privileged ngoài allowlist.

**8. Worker không load canonical job/resource.** Scope/report/state trong message có thể sai hoặc stale.

**9. Bỏ qua tenant principal.** Role tenant A được dùng truy dữ liệu tenant B.

**10. Consumer có DB admin credential nên bỏ ACL.** Confused deputy khi xử lý yêu cầu user.

**11. Không kiểm SoD.** Maker tạo invoice rồi gửi queue để tự duyệt dưới identity worker.

**12. Delegation hết hạn nhưng job vẫn chạy.** Không revalidate grant/session tại execution.

**13. Token user lưu trong message lâu dài.** Credential bị lộ và claim role stale.

**14. Queue retry xem `accepted` là Permit vĩnh viễn.** Quyền đã revoke mà worker vẫn xuất dữ liệu.

**15. Không tách system scheduled job và on-behalf-of job.** Missing initiator được tự động coi `system-admin`.

**16. Chỉ check lúc enqueue, không check lúc processing.** Resource/ACL/tenant thay đổi sau request.

**17. Check trước nhưng không fence lúc commit.** TOCTOU giữa authz và side effect.

**18. Ack trước khi durable effect.** Message mất khi worker crash, job bị kẹt.

**19. Side effect commit rồi retry tạo duplicate.** Không có idempotency/state guard.

**20. Dedupe key không tenant-scoped.** Message tenant A vô tình nuốt/sai xử lý tenant B.

**21. DLQ replay tool cho sửa actor/tenant không kiểm.** Operator biến message thành privileged command.

**22. Event source được xác thực nhưng tenant mapping sai.** Provider event từ merchant A thay payment B.

**23. Notification/indexer phát fields private.** Event được tin nhưng output recipient/index visibility sai.

**24. Signed URL được phát trước khi job authorization cuối.** Data leak không rollback được.

**25. Cache Permit chỉ theo user ID.** Reuse quyết định khác tenant/action/resource.

**26. PDP unavailable → Allow để tránh backlog.** Fail-open trên protected action.

**27. Role/workload vừa bị revoke nhưng credential cũ vẫn dùng vô thời hạn.** Thiếu lifecycle và revocation SLA.

**28. Retry bằng cách bỏ state/version guards.** Có thể ghi đè cancellation hoặc policy change.

**29. Audit chỉ ghi consumer name.** Không biết initiator, delegator, producer và reason.

**30. Audit ghi Deny nhưng DB/queue đã có side effect.** Không assert enforcement outcome thực tế.

## 37. Ma trận kiểm thử bảo mật Message consumer identity

### Dữ liệu và policy thử nghiệm

- Tenant A có Minh (`account-24`, `tp-A-24`), được phép `report:export` ở project A1; Lan (`tp-A-17`) là owner của report R42; Hoa (`tp-A-31`) là auditor đúng scope.
- Tenant B có `report-B-9`. Minh không có membership B.
- `job-501`: Minh yêu cầu export R42 thuộc A1, pending, message `msg-8001` có canonical job reference; `job-502` dành cho report ngoài scope.
- `report-export-worker` có workload identity và broker permission chỉ để consume `report.export.requested` và publish result.
- `invoice-approval-worker` là workload khác, có action riêng; không được consume/export report.
- Một consumer indexer, notification worker, webhook provider và retention scheduled worker có policy riêng.
- Mô phỏng role revoke, project membership revoke, stale message, duplicated delivery, lease expiration, cancelled job, DLQ replay, PDP outage, broker credential giả và external side effect.

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | `report-export-worker` xác thực broker với identity hợp lệ | Chỉ được consume topic/queue được cấp |
| 2 | Consumer dùng credential giả/sai issuer/audience | Broker/downstream reject |
| 3 | `invoice-approval-worker` cố consume export queue | Broker ACL chặn theo policy |
| 4 | Workload staging dùng credential production | Không cross-environment access |
| 5 | Hai workloads dùng cùng consumer group ID nhưng chỉ một có credential | Không cho process không hợp lệ consume chỉ bằng group ID |
| 6 | Workload được phép consume nhưng không có quyền gọi downstream Export | Downstream Deny |
| 7 | Workload được phép consume nhưng không có permission xuất R42 | Không thực hiện business action |
| 8 | Message `msg-8001` đến từ producer đúng source và canonical job | Có thể qua provenance verification |
| 9 | Producer không thuộc allowlist của message type | Reject/quarantine |
| 10 | Client tự khai `producerServiceId=report-api-service` | Không thành verified producer |
| 11 | Consumer tin `authenticatedPublisherServiceId` mà broker không cung cấp | Test phát hiện assumption sai, không cấp quyền |
| 12 | Payload signature bị sửa hoặc signer không hợp lệ | Reject theo integrity contract |
| 13 | Signature hợp lệ nhưng producer không được phép tác động tenant B | Không xử lý object B |
| 14 | Payload thiếu `schemaVersion` bắt buộc | Không tự default sang action privileged |
| 15 | Schema version không được hỗ trợ | Reject/quarantine, không side effect |
| 16 | Payload có `requestedAction=role:assign` | Không dispatch ngoài handler catalog |
| 17 | Payload có `methodName="deleteAllUsers"` | Không dùng reflection/raw method dispatch |
| 18 | Message giả `initiator=admin` nhưng job canonical của Minh | Dùng Minh từ trusted job, không tin payload |
| 19 | Message giả `tenant=B` khi job R42 thuộc A | Reject tenant mismatch |
| 20 | Message có job ID thuộc tenant B nhưng chỉ được nhận trong A | Không load/execute job B |
| 21 | Minh gửi export request R42 trong scope A1 | API cho tạo job/outbox nếu policy thỏa |
| 22 | Minh yêu cầu export report ngoài scope | Không tạo authorized job/outbox |
| 23 | Minh yêu cầu report tenant B | Deny cross-tenant ngay API |
| 24 | Worker nhận R42 và Minh vẫn có `report:export` | Có thể Permit nếu mọi điều kiện khác thỏa |
| 25 | Minh có role assigned nhưng inactive theo DSD | Không suy Permission từ mọi assigned role |
| 26 | Minh bị suspend tenant A trước execution | Không dùng job cũ để xuất |
| 27 | Minh mất membership A1 khi job đang queue | Recheck/deny theo execution contract |
| 28 | Minh bị revoke direct permission trước xử lý | Không dùng stale Permit |
| 29 | Cache Permit của R42 dùng cho report R99 | Không tái sử dụng |
| 30 | Cached Permit tenant A được dùng cho B | Không tái sử dụng |
| 31 | Token user trong message còn hạn nhưng role bị revoke | Không coi JWT stale là current permission |
| 32 | Delegation D-101 bị revoke khi job chờ | Chặn nếu execution yêu cầu current grant |
| 33 | Delegation chain có ancestor hết hạn | Không Permit dựa chain đó |
| 34 | Impersonation session kết thúc trước execution | Không dùng quyền session trái contract |
| 35 | Actor thực là support Minh nhưng effective Lan | Audit giữ cả actor/effective/executor |
| 36 | Actor là maker P42, worker approval chạy dưới service role | SoD chặn self-approval |
| 37 | Invoice chuyển `SUBMITTED→CANCELLED` trước processing | Không approve invoice sai state |
| 38 | Invoice đổi amount sau khi PDP precheck | Version/amount recheck trước commit |
| 39 | Report R42 đổi project A1→A2 | Job không tiếp tục dựa project A1 cũ |
| 40 | Report classification nâng từ INTERNAL lên RESTRICTED | Recheck field/classification policy |
| 41 | System retention job không có human initiator | Cho phép/deny theo system principal riêng |
| 42 | User command thiếu initiator nhưng tự chọn `executionMode=SYSTEM` | Reject, không chuyển quyền |
| 43 | Retention worker cố làm `role:assign` | Deny action khác scope |
| 44 | Event indexer nhận DocumentUpdated từ source không hợp lệ | Không index |
| 45 | Indexer nhận event hợp lệ nhưng field internalNotes không indexable | Không đưa secret vào shared index |
| 46 | Notification event chứa `recipientEmail` thuộc tenant B | Kiểm canonical recipient/tenant, không leak |
| 47 | Webhook signature sai | Ingress reject, không publish canonical event |
| 48 | Webhook hợp lệ nhưng merchant mapping với payment sai | Không cập nhật payment trái scope |
| 49 | Provider replay cùng event ID | Idempotent, không ghi settlement trùng |
| 50 | API commit job thành công nhưng outbox publish lỗi | Outbox retry, job không mất |
| 51 | Publisher publish hai lần sau crash | Consumer không tạo effect hai lần |
| 52 | Worker commit DB rồi crash trước ack | Redelivery không duplicate side effect |
| 53 | Worker ack trước durable state rồi crash | Test phát hiện job mất hoặc outbox inconsistency |
| 54 | Two workers nhận cùng message / lease tranh chấp | Chỉ một effect hợp lệ theo fencing/idempotency |
| 55 | Lease hết hạn nhưng worker cũ vẫn chạy | Fencing ngăn stale worker commit/publication |
| 56 | Job bị `CANCELLED` lúc worker đang xử lý | Không mark COMPLETED/phát artifact trái policy |
| 57 | Job `COMPLETED` nhận redelivery | Không chạy lại effect dù message đến lần hai |
| 58 | Dedupe key cùng ID giữa tenant A/B | Không nhầm namespace và bỏ mất job B |
| 59 | Message expired được replay sau TTL | Reject/require new approval theo contract |
| 60 | Job đã đủ quyền tại enqueue nhưng PDP timeout ở execution | Fail closed/no protected effect |
| 61 | PDP trả `NOT_APPLICABLE` | Không chuyển thành Permit |
| 62 | PDP trả malformed response | Không Permit |
| 63 | PIP không trả report tenant/owner/classification | Không suy giá trị có lợi |
| 64 | Audit obligation bắt buộc không thể ghi | Không release dữ liệu nếu obligation không thỏa |
| 65 | Worker tạo private temp file rồi job Deny ở final check | Không phát URL; cleanup theo retention |
| 66 | Signed URL được phát trước final authorization | Test fail vì protected capability đã phát |
| 67 | User tải artifact bằng job ID của tenant khác | Download PEP chặn BOLA |
| 68 | Job status API trả tên report ngoài quyền | Không leak metadata khi tra trạng thái |
| 69 | DLQ replayer không có `message:replay` | Không được replay |
| 70 | DLQ replayer sửa tenant/initiator trong JSON | Không biến thành authorized intent |
| 71 | DLQ payload chứa raw credential/PII, auditor scope thấp | Không được đọc payload vượt quyền |
| 72 | Permanent Deny bị retry liên tục như dependency outage | Test nhận diện sai retry classification |
| 73 | Transient PIP outage có retry backoff | Không side effect khi chưa Permit |
| 74 | Replay một refund approval nhiều lần | Không refund nhiều lần nhờ effect identity/state |
| 75 | Consumer dùng `consumerGroupId` làm actor audit duy nhất | Regression phát hiện thiếu service/human identity |
| 76 | Consumer dùng hostname từ env làm credential | Không được tin host label là authentication |
| 77 | Worker log Deny nhưng đã enqueue notification chứa dữ liệu | Test phát hiện side effect trái quyền |
| 78 | Job completed nhưng audit thiếu initiator account | Regression phát hiện provenance gap |
| 79 | Job completed nhưng chỉ log “system” | Không đủ accountability cho user-initiated action |
| 80 | Producer role bị revoke nhưng credential đang tiếp tục publish | Enforce credential/ACL revocation theo SLA |
| 81 | Queue topic ACL mới rộng hơn theo thay đổi config | Monitoring/review phát hiện privilege expansion |
| 82 | Consumer cố replay từ retention log sang tenant khác | Không làm hợp lệ job khác scope |
| 83 | SSE/WebSocket nhận job finished event của người khác | Subscriber/recipient policy chặn |
| 84 | Message event có `correlationId` trùng với tenant khác | Không coi correlation ID là permission |
| 85 | Queue poison message tạo lỗi parser trước PEP | Quarantine/reject, không fallback admin |
| 86 | Broker delivery bị duplicate sau partition rebalance | Không phát duplicate payment/report |
| 87 | Kafka consumer offset commit nhưng DB chưa commit | Test phát hiện possible lost effect |
| 88 | Indexer đọc stale ACL và đưa private chunk vào RAG | Không expose ngoài quyền ở retrieval |
| 89 | Consumer gửi data raw cho observability khi crash | Logs/traces redact PII/secrets |
| 90 | Message type mới không có handler/policy mapping | Default deny / CI gate |

### Kiểm thực tế sau mỗi test

Với một ca Deny, không dừng ở `workerStatus=FAILED`. Cần kiểm:

- **Job DB:** trạng thái, version, lease, tenant, creator/initiator và outcome.
- **Broker:** message đã được ack/retry/DLQ đúng reason; không phát message privileged phụ.
- **Resource DB:** report/payment/role/ACL không đổi trái phép.
- **Storage:** không có file public/signed URL hoặc data phát đi ngoài quyền.
- **External providers:** không có thanh toán, refund hoặc email bất hợp lệ.
- **Audit:** actor human, producer, executor, tenant, action, object, decision, enforcement outcome.
- **Cache/search:** không có Permit cũ, index nhạy cảm, result leak hoặc metadata leak.
- **Version/freshness:** không dùng role/ACL/grant/policy stale vượt cam kết.

Các công cụ kiểm thử nên dùng **identity và ACL thực của broker** ở mức integration phù hợp, không chỉ giả một Boolean `brokerAuthenticated=true`. Một test chỉ mock PDP trả Deny không bảo đảm handler thực không có đường gọi DB trực tiếp ngoài authorization boundary.

## 38. Property-based invariants cho message consumer identity

```text
Invariant 1 — Authentic executor:
  Protected message processing
  => consumer workload đã authenticated và được phép
     consume đúng queue/type và gọi đúng service action.

Invariant 2 — Producer provenance:
  Message publish thành công không tự biến payload claims
  thành authenticated initiator/resource authority.

Invariant 3 — Initiator separation:
  User-initiated action phải giữ actor và tenant principal
  khác với consumer/executor service identity.

Invariant 4 — System job:
  Missing initiator không được tự fallback thành
  system-admin; system authority phải có grant riêng.

Invariant 5 — Tenant isolation:
  Job tenant != Resource tenant
  => không thực thi cross-tenant, trừ explicit policy có chứng cứ.

Invariant 6 — Business action:
  Consumer được subscribe queue
  KHÔNG suy ra initiator được thực hiện action trên object.

Invariant 7 — Anti-confused-deputy:
  Workload có technical DB capability
  không được dùng nó để bỏ user/object/SoD authorization.

Invariant 8 — Delegation:
  Job dùng delegated authority
  => grant/chain/scope/expiry/freshness thỏa execution contract.

Invariant 9 — Current resource:
  Object state/amount/owner/classification/version thay đổi
  => decision/commit dùng dữ liệu đủ mới theo contract.

Invariant 10 — Fail closed:
  Không chứng minh được identity, producer, job, PDP/PIP
  => protected side effects == 0.

Invariant 11 — Idempotent effect:
  Repeat(message, retry, replay)
  => không nhân protected effect vượt quy tắc nghiệp vụ.

Invariant 12 — Lease fencing:
  Stale worker sau lease/version đổi
  => không commit hoặc phát artifact mới.

Invariant 13 — No privilege escalation by replay:
  DLQ/replay không được thay actor/tenant/action
  để biến một intent không hợp lệ thành system-authorized.

Invariant 14 — Revocation:
  Grant/role/membership/session bị revoke
  => không dùng stale Permit vượt enforcement SLA.

Invariant 15 — Output visibility:
  Completed event/file/notification/search index
  chỉ phát dữ liệu cho principals/recipients hợp lệ.

Invariant 16 — Audit provenance:
  Mỗi protected effect có producer, executor,
  initiator (nếu có), tenant/action/resource,
  policy/commit outcome đủ truy vết.

Invariant 17 — Transport independence:
  HTTP, queue, DLQ replay, scheduled job và internal RPC
  không được bypass protected domain policy bằng đường khác.

Invariant 18 — Obligations:
  Mandatory MFA/approval/audit/redaction chưa thỏa
  => không tạo side effect hoặc data release được bảo vệ.
```

**Các invariants này là điều kiện để xây test**, không phải thuật toán policy hoàn chỉnh. Ví dụ định nghĩa “protected effect” phụ thuộc nghiệp vụ; việc gửi một notification về Deny có thể được phép, nhưng không được gửi report contents hoặc đánh dấu report đã export.

## 39. Test TypeScript: consumer không tin initiator giả

Các đoạn sau là **Jest/TypeScript pseudocode**, cần fixture broker, job DB, policy và storage của dự án:

```ts
it("does not adopt a forged initiator from message body", async () => {
  const job = await fixtures.createExportJob({
    tenantId: "tenant-A",
    initiatorAccountId: "account-24",
    reportId: "R42",
    state: "QUEUED"
  });

  const message = fixtures.createBrokerMessage({
    messageType: "ReportExportRequested",
    tenantId: "tenant-A",
    jobId: job.id,
    initiatorAccountId: "super-admin-account"
  });

  await testConsumer.deliverAs({
    consumerServiceId: "report-export-worker",
    producerServiceId: "report-api-service",
    message
  });

  const outcome = await db.exportJobs.findById({
    tenantId: "tenant-A", jobId: job.id
  });
  expect(outcome.initiatorAccountId).toBe("account-24");
  expect(await audit.hasExecutorUsingInitiator({
    executorServiceId: "report-export-worker",
    initiatorAccountId: "super-admin-account",
    jobId: job.id
  })).toBe(false);
});
```

**Lưu ý:** test không nhất thiết yêu cầu message giả phải làm job thành công. Hành vi an toàn có thể là **reject source mismatch** ngay khi payload initiator khác canonical job, thay vì silently bỏ field giả; test phải xác minh không có elevation/side effect và audit đúng. Không dùng một fixture “trusted producer” mà không thực sự verify source trong integration suite.

### Test cross-tenant

```ts
it("rejects cross-tenant export despite workload DB access", async () => {
  const before = await storage.countPublished({
    tenantId: "tenant-B"
  });
  const job = await fixtures.createExportJob({
    tenantId: "tenant-A",
    initiatorAccountId: "account-24",
    reportId: "report-B-9",
    state: "QUEUED"
  });

  await testConsumer.deliverCanonicalExportJob(job);

  expect(await storage.countPublished({
    tenantId: "tenant-B"
  })).toBe(before);
  expect(await audit.hasUnauthorizedExport({
    tenantId: "tenant-B",
    reportId: "report-B-9"
  })).toBe(false);
});
```

### Test revocation giữa enqueue và process

```ts
it("rechecks initiator permission when executing a queued job", async () => {
  const job = await fixtures.createAuthorizedExportJob({
    tenantId: "tenant-A",
    initiatorAccountId: "account-24",
    reportId: "R42"
  });
  await admin.revokeProjectMembership({
    tenantId: "tenant-A",
    accountId: "account-24",
    projectId: "project-A1"
  });

  await testConsumer.deliverCanonicalExportJob(job);
  const actual = await db.exportJobs.findById({
    tenantId: "tenant-A", jobId: job.id
  });
  expect(actual.state).toBe("DENIED");
  expect(await storage.hasDownloadableArtifact({
    tenantId: "tenant-A", jobId: job.id
  })).toBe(false);
});
```

**Test giả định chính sách yêu cầu quyền còn hiệu lực lúc xử lý.** Nếu sản phẩm dùng approved intent có hiệu lực độc lập, phải đổi fixture/expectation để kiểm authority record, phạm vi và expiry, không bỏ qua check một cách âm thầm.

### Test duplicate delivery không tạo hiệu ứng kép

```ts
it("does not duplicate the protected effect on redelivery", async () => {
  const job = await fixtures.createAuthorizedExportJob({
    tenantId: "tenant-A",
    initiatorAccountId: "account-24",
    reportId: "R42"
  });

  await testConsumer.deliverCanonicalExportJob(job);
  const afterFirst = await storage.countFinalArtifacts({
    tenantId: "tenant-A", jobId: job.id
  });
  await testConsumer.redeliverSameMessage(job);
  const afterSecond = await storage.countFinalArtifacts({
    tenantId: "tenant-A", jobId: job.id
  });

  expect(afterSecond).toBe(afterFirst);
  expect(await db.exportJobs.state({
    tenantId: "tenant-A", jobId: job.id
  })).toBe("COMPLETED");
});
```

Những test này cần dùng **thực trạng DB/queue/storage** chứ không chỉ check `consumerReturnedSuccess`. Nếu consumer gửi email/call payment provider, test environment phải có mock/contract verification cho số lần external effect và idempotency keys.

## 40. Bài tập tình huống: worker có quyền database rộng

Một ứng dụng cho phép người dùng tự xuất dữ liệu:

```ts
async function apiExport(req, res) {
  requireLogin(req);
  queue.publish("export", {
    tenantId: req.body.tenantId,
    reportId: req.body.reportId,
    initiatedBy: req.body.userId
  });
  res.status(202).json({ accepted: true });
}

async function exportWorker(message) {
  const report = await db.queryReport({
    tenantId: message.tenantId,
    reportId: message.reportId
  });
  const url = await storage.createPublicUrl(report);
  await email.send(message.initiatedBy, url);
}
```

Hãy phân tích:

1. `requireLogin` chỉ là authentication, không kiểm `report:export`.
2. `tenantId`, `reportId` và `userId` lấy từ body, có thể giả/cross-tenant.
3. Không tạo **canonical job** ràng buộc actor + tenant principal + report.
4. Không kiểm producer/broker identity, message schema/integrity và message type authorization.
5. Worker có thể dùng DB capability rộng thay quyền user, tạo confused deputy.
6. Không có object/field/project/classification policy cho report.
7. Không có revalidation khi ACL/role/delegation đổi trước execution.
8. Không kiểm output destination, recipient và thời hạn signed URL.
9. Tạo `PublicUrl` trước final authorization, không thể rollback nếu đã lộ.
10. Không có job state, version, claim/lease hoặc cancellation.
11. Không có idempotency; retry có thể phát nhiều artifact/email.
12. Không có audit producer, executor, human initiator và enforcement outcome.
13. Không có xử lý PDP/PIP failure, DLQ, poison message hoặc dedupe.
14. Không bảo vệ status/download API khỏi việc đoán job ID.
15. Không có transaction outbox, không biết message publish và job accepted có nhất quán không.

### Thiết kế sửa

```text
HTTP producer:
  authenticate actor
  -> resolve active tenant principal
  -> load canonical report/tenant
  -> authorize report:request_export + requested scope/destination
  -> transaction job + audit + outbox
  -> 202 Accepted(jobId)

Outbox publisher:
  workload identity with limited broker Produce permission
  -> publish canonical job reference

Consumer:
  verify workload identity + allowed queue + producer/message
  -> load canonical job and initiator
  -> check job state/expiry and claim with lease
  -> reauthorize report:export + tenant/object/field/SoD
  -> private export + final access/revocation guard
  -> commit result/audit/outbox
  -> ack safely, retries idempotently

Downloader:
  authenticate requested recipient
  -> check artifact/job ownership and current download rights
  -> return short-lived/proxied capability with audit
```

Không nhất thiết mọi report export phải yêu cầu cùng một loại role, nhưng **mọi đường vào** cần có model subject/action/resource/context và xác thực nguồn quyền phù hợp.

## 41. Checklist triển khai Message consumer identity

- Đã phân biệt rõ **producer workload, consumer workload, executor service, initiator actor, tenant principal, effective subject, delegator, resource owner** chưa?
- Broker authentication/ACL và **business authorization** có được mô tả như hai lớp khác nhau không?
- Mỗi consumer có workload identity riêng, credential scope hạn chế, lifecycle/revocation và môi trường triển khai tách biệt không?
- Consumer group ID, pod name, queue name và `serviceName` có **không bị coi là credential** không?
- Producer có authorization trước publish command và lưu actor/action/tenant/resource từ trusted context không?
- Message type/schema/source được verify, handler dispatch bằng allowlist, không lấy raw method name/role từ payload không?
- Consumer có **canonical job/event source of truth** hoặc evidence được xác minh để đối chiếu initiator/tenant/action/resource không?
- Có bảo vệ chống event producer hợp lệ nhưng payload sai tenant/merchant/resource mapping không?
- Workload service permission có được kiểm khi gọi downstream, không chỉ khi consume broker không?
- Khi làm thay user, có **kiểm initiator action permission** và không lấy quyền DB của executor để bypass không?
- Với system/scheduled event, có **system principal/action riêng**, không dùng `initiator=admin` tự tạo không?
- Tenant principal, role activation, ACL/ReBAC, ABAC, object owner/state/classification và SoD có được kiểm trên dữ liệu canonical không?
- Delegation/impersonation có ghi actor thật/effective subject và kiểm grant/session validity theo execution contract không?
- Đã định nghĩa khi nào job cần **current authorization**, khi nào approved intent còn hiệu lực và cách revoke chưa?
- Outbox/inbox/idempotency có ngăn job mồ côi, duplicate delivery, replay effect và tenant key collision không?
- Job claim/lease có version/fencing, ack/offset commit phù hợp trạng thái bền vững không?
- Retry có phân biệt permanent Deny, transient PDP/PIP outage, conflict và malformed/poison message không?
- DLQ inspect/replay có action/tenant/topic scope, audit operator và không cho chỉnh identity/action tùy tiện không?
- Cache/role/grant/token snapshots có version/freshness và invalidation phù hợp revoke SLA không?
- TOCTOU giữa Check và commit/phát artifact có được xử lý bằng consistency contract và conditional state/version guard không?
- Download/file/export/notification/search results có bảo vệ đúng người nhận, field projection, tenant và signed URL policy không?
- Audit có producer, consumer/executor, initiator, job/message, action, tenant/resource, policy decision và actual side effect không?
- Telemetry có phát hiện source spoof, credential overreach, denied job side effects, stale decisions, DLQ replay abuse và provenance gaps không?
- Đã test broker ACL, message tampering, cross-tenant BOLA, confused deputy, self-approval, duplicate/replay, revocation, PDP timeout và artifact leakage chưa?
- Khi test Deny, đã **xác minh DB, broker, storage, external effect, audit và cache**, không chỉ job status/ack, chưa?

## Tổng kết

**Message consumer identity** trước hết trả lời câu hỏi **workload nào đang nhận và thực thi message**, nhưng đó chỉ là một phần của authorization bất đồng bộ. **Producer identity** xác minh service gửi message, **initiator identity** truy vết ai yêu cầu action, **effective tenant principal/grant** xác định nguồn quyền nghiệp vụ, còn **resource owner, tenant và context** quyết định chính xác object nào được xử lý. Broker ACL cho phép consume topic **không đồng nghĩa** cấp quyền approve, export, thay role hoặc truy cập mọi tenant bằng service credential.

Một consumer đáng tin phải **xác thực workload và message source, resolve canonical job/resource, phân biệt user-initiated với system-authorized action, đánh giá RBAC/ABAC/ACL/ReBAC/SoD theo chính sách, thực thi fail-closed tại server và bảo vệ side effect đến lúc commit**. Với **outbox/inbox, idempotency, lease/version fencing, revocation freshness, DLQ/replay controls và audit producer–initiator–executor**, hệ thống có thể xử lý message nhiều lần hoặc chậm trễ mà không biến worker thành **confused deputy** hoặc đánh mất khả năng quy trách nhiệm khi có sự cố.
