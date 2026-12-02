# Message tenant context: bảo toàn ngữ cảnh tenant trong message và event

Một nền tảng SaaS gửi message đến queue để xử lý hóa đơn. API của tenant **T-ALPHA** đã kiểm tra quyền đúng và tạo job **ApproveInvoice** cho hóa đơn **I-101**. Tuy nhiên consumer lấy **tenantId** trong JSON để đặt kết nối database rồi dùng một service account có quyền toàn hệ thống. Một message bị gửi lại hoặc giả mạo với **tenantId=T-BETA, invoiceId=I-201** có thể khiến consumer cập nhật hóa đơn của tenant khác, dù không có endpoint HTTP nào cho phép hành động đó.

Vấn đề là **message tenant context**: hệ thống cần truyền, xác minh, duy trì và thực thi ranh giới tenant trong các đường **message broker, event bus, scheduler, outbox, stream processor, webhook và worker**, nơi không còn request HTTP gốc. Tenant context trong message không phải một loại permission, và trường **tenantId** xuất hiện trong payload không làm nó trở nên đáng tin.

**Nguyên tắc cốt lõi:** Mỗi consumer muốn đọc hoặc thay đổi tài nguyên phải xác định **ai hoặc workload nào yêu cầu**, **tenant nào đã được xác minh**, **action nào được phép**, **resource thực thuộc tenant nào**, **ngữ cảnh/phiên bản quyền có còn hợp lệ không**, rồi thực thi qua **PEP tại server**, với **default deny** khi thiếu căn cứ. Message chỉ là yêu cầu hoặc bằng chứng một sự kiện; nó **không tự tạo quyền truy cập**.

Bài thuộc chương **Message và event** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, hướng tới nắm mô hình **subject – action – resource – context**, phân biệt xác thực với quyết định cấp quyền; thực hành RBAC, ABAC, object-level authorization, tenant isolation, quản lý policy, audit và kiểm thử các đường truy cập trái phép. Mọi tài khoản, dữ liệu và mã trong bài chỉ mang tính minh họa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **message tenant context** và vì sao request context có thể mất, bị thay hoặc trở nên lỗi thời khi đi qua queue.
2. Phân biệt **claimed tenant**, **verified tenant**, **resource tenant**, **producer tenant scope** và tenant dùng khi ghi database.
3. Phân biệt **producer workload**, **origin human actor**, **effective/delegated subject**, **consumer workload** và **event owner**.
4. Thiết kế message envelope có **tenantId, messageId, schemaVersion, actor provenance, action, resource, correlation/causation, expiry, policy/grant version** và không lộ token.
5. Kiểm tra producer authentication và broker topic ACL nhưng không nhầm **quyền publish** với **quyền xử lý nghiệp vụ**.
6. Phân quyền tại enqueue, tại consumer execution, và nêu các trường hợp cần reauthorization/freshness.
7. Xây dựng tenant-scoped repository, conditional SQL, RLS transaction context, outbox và consumer idempotent.
8. Giải quyết routing shared topic/per-tenant topic, DLQ, retries, replay, batch, fan-out và event sourcing mà không trộn tenant.
9. Xác minh tenant của resource thật, metadata, attachments, event history, output file và audit.
10. Kiểm thử actor spoofing, cross-tenant payload tampering, stale grant, wrong-topic routing, cache/RLS leakage, duplicate/replay và thiếu side effect sau Deny.

## 2. Message tenant context là gì?

**Tenant** là ranh giới dữ liệu và quyền của một khách hàng/tổ chức trong hệ thống multi-tenant. **Tenant context** là tập thông tin được xác minh để đánh giá và thực thi quyền, ví dụ:

~~~text
verifiedTenantId = T-ALPHA
originActorId    = U-17
originActorType  = human
action           = invoice:approve
resourceType     = Invoice
resourceId       = I-101
resourceTenant   = T-ALPHA
requestId        = REQ-901
policyVersion    = policy-v13
~~~

Khi đưa operation vào queue, một số thông tin được đóng gói vào message. Tuy nhiên, **message envelope là dữ liệu vận chuyển, chưa mặc định là trusted execution context**. Consumer cần xác minh provenance, binding với producer/service, tenant/resource và chính sách phù hợp trước khi thực thi.

### 2.1. Các lớp ngữ cảnh cần phân biệt

| Khái niệm | Ví dụ | Ý nghĩa bảo mật |
|---|---|---|
| **Claimed tenant** | Body ghi T-BETA | Giá trị người gửi khai, có thể giả |
| **Verified tenant** | T-ALPHA | Tenant đã kiểm tra bằng AuthN/membership/delegation |
| **Producer tenant scope** | Service billing-api được publish job của T-ALPHA | Giới hạn workload và topic |
| **Resource tenant** | Invoice I-101 thuộc T-ALPHA | Lấy từ metadata có thẩm quyền |
| **Consumer execution tenant** | DB transaction đặt T-ALPHA | Phải khớp tenant được xác minh |
| **Actor** | User U-17 | Người khởi phát hành động |
| **Producer workload** | billing-api | Principal thực tế publish lên broker |
| **Consumer workload** | billing-worker | Principal thực tế nhận và xử lý |
| **Effective subject** | User được đại diện trong delegation/OBO | Không thay thế real actor |
| **Policy context** | membershipVersion v8, grantVersion v4 | Căn cứ được xét, có freshness contract |

### 2.2. Tenant context không phải “đặt một biến global”

Một biến thread-local hoặc request-scoped **currentTenant** có thể tiện trong HTTP, nhưng worker chạy nhiều job/tenant trên cùng process, thread hoặc connection pool. Nếu không thiết lập và xóa đúng, consumer xử lý job B có thể vô tình dùng tenant A từ lần trước. Context phải được tạo **riêng cho từng message**, đi qua các hàm với hợp đồng rõ, và không tái sử dụng khi chưa xác minh.

### 2.3. Tenant context không cấp quyền nghiệp vụ

Đặt **tenantId=T-ALPHA** không chứng minh U-17 có **invoice:approve**. Caller có thể thuộc tenant nhưng thiếu role, object permission, SoD hoặc điều kiện ABAC. Tenant chỉ là một thuộc tính cần thiết; **Permit cuối cùng vẫn phải dựa trên subject – action – resource – context**.

## 3. Commands, events và jobs: khác nhau ở cách xét quyền

| Loại message | Ví dụ | Ý nghĩa | Điểm thực thi quyền |
|---|---|---|---|
| **Command** | ApproveInvoice(I-101) | Yêu cầu thực hiện hành động | Consumer phải authorize trước write |
| **Domain event** | InvoiceApproved(I-101) | Sự kiện đã xảy ra | Event producer bảo vệ write, consumer bảo vệ side effect mới |
| **Integration event** | PaymentSettled | Dữ liệu phát giữa bounded contexts | Xác minh producer, mapping và tenant, không tin như permission |
| **Job** | GenerateInvoicePDF | Đơn vị công việc có thể chạy trễ | Submission gate + worker execution gate |
| **Notification event** | DocumentShared | Kích hoạt email/webhook | Recipient/tenant/data minimization trước gửi |
| **Scheduled message** | MonthlyExportDue | Trigger theo lịch | Workload/system policy + resource scope |
| **Retry/DLQ replay** | Reprocess Message M-901 | Gửi lại request/event cũ | Không được bỏ qua freshness và idempotency |

**Command** chỉ thể hiện ý định; một **Domain event** đã commit không cho phép consumer tự thực hiện một hành động khác. Ví dụ **InvoiceApproved** có thể kích hoạt email, nhưng email phải được gửi đến recipient hợp lệ của tenant và không kèm attachment của tenant khác.

### 3.1. Tên event không chứng minh sự kiện là thật

Một actor có quyền publish vào topic nhưng có thể gửi JSON **eventType=InvoiceApproved** chưa từng được ghi ở domain DB. Consumer nên xác minh producer authorization/schema, event provenance, expected aggregate/version và tùy risk đối soát source of truth trước side effect. Broker chấp nhận message không tự xác nhận domain transaction đã commit.

### 3.2. At-least-once delivery không tạo permission mới

Broker có thể deliver command hai lần. Consumer phải idempotent với messageId/operationId trong **tenant scope** để không approve/charge hai lần. Không xử lý retry chỉ bằng việc “nó đã được phép lần đầu”; phải cân nhắc policy/revocation tại thời điểm retry và domain state thực.

## 4. Tình huống xuyên suốt: hóa đơn thuộc hai tenant

Giả sử tenant và principal:

| Principal | Identity | Scope |
|---|---|---|
| **U-17 / An** | Human | FinanceApprover T-ALPHA/P-10 |
| **U-29 / Bình** | Human | FinanceViewer T-ALPHA/P-20 |
| **U-70 / Dũng** | Human | FinanceApprover T-BETA/P-90 |
| **W-API** | Workload billing-api | Nhận HTTP, tạo job có kiểm soát |
| **W-WORKER** | Workload billing-worker | Xử lý approve được phép theo tenant/job |
| **W-NOTIFY** | Workload notification-service | Gửi thông báo trong scope |

Dữ liệu hóa đơn:

| Invoice | Tenant | Project | Amount | Status |
|---|---|---|---:|---|
| **I-101** | T-ALPHA | P-10 | 3.000.000 VND | pending |
| **I-102** | T-ALPHA | P-20 | 12.000.000 VND | pending |
| **I-201** | T-BETA | P-90 | 2.000.000 VND | pending |

Policy minh họa: **invoice:approve** cần role/permission trong tenant và project, object pending, hạn mức đủ, no self-approval và explicit Deny không áp dụng. Workload có thể xử lý job nếu nó được cấp action **job:execute_invoice_approval** và business actor/grant vẫn hợp lệ theo policy.

### 4.1. Message đúng ở thời điểm enqueue

~~~json
{
  "messageId": "M-901",
  "messageType": "ApproveInvoice",
  "schemaVersion": 1,
  "tenantId": "T-ALPHA",
  "originActorId": "U-17",
  "producerWorkloadId": "W-API",
  "action": "invoice:approve",
  "resourceType": "Invoice",
  "resourceId": "I-101",
  "requestId": "REQ-901",
  "correlationId": "COR-901",
  "createdAt": "2026-12-01T09:00:00Z"
}
~~~

Message này vẫn phải được consumer **xác minh**, vì JSON là dữ liệu. Nếu tenantId hoặc invoiceId bị đổi khi message được tạo, chuyển qua proxy hoặc replay, worker không được chọn tenant theo body rồi update trực tiếp.

### 4.2. Những tình huống cần chặn

| Tình huống | Lỗi có thể xảy ra | Hành vi an toàn |
|---|---|---|
| M-901 bị đổi tenantId sang T-BETA | Job chạy với tenant sai | Reject mismatch với resource/provenance |
| Chỉ đổi resourceId thành I-201 | Cross-tenant object write | Scoped metadata lookup + PDP Deny |
| U-29 không có quyền approve nhưng publish command | Function-level bypass | Producer gate và consumer gate |
| U-17 mất role sau enqueue | Stale authorization | Reauthorize/lease theo consistency contract |
| Worker dùng service account toàn quyền | Privilege escalation | Workload scope và business policy bắt buộc |
| Queue deliver M-901 hai lần | Double approve | Idempotency + state/version checks |
| DLQ replay sau revoke | Re-execute command trái quyền | Reject/reauthorize khi replay |
| Event tenant B vô tình đi vào notification subscriber A | Rò dữ liệu qua email | Recipient/tenant checks trước gửi |
| Cache còn tenant A khi xử lý tenant B | Trộn query/result | Per-message context, pool reset/transaction-local RLS |

### 4.3. Không suy Permission từ tenant ownership

Một user T-ALPHA không tự được approve mọi invoice của T-ALPHA. I-102 còn khác project/hạn mức, và có thể thuộc người tạo cùng user. PEP phải kiểm theo object/ABAC tương tự như HTTP API.

## 5. Threat model: luồng message làm mất trust boundary

~~~mermaid
flowchart TD
  CLIENT["User/Client đã AuthN"] --> API["HTTP API PEP"]
  API --> PDP1["PDP / PIP: authorize enqueue"]
  PDP1 --> OUTBOX["DB transaction + trusted outbox"]
  OUTBOX --> PUB["Publisher workload"]
  PUB --> BROKER["Message broker / topic ACL"]
  BROKER --> CONS["Consumer workload + PEP"]
  CONS --> CTX["Verify tenant/actor/resource context"]
  CTX --> PDP2["PDP/PIP: authorization at execution"]
  PDP2 --> DB["Tenant-scoped DB / RLS / transaction"]
  DB --> AUD["Audit and outcome outbox"]
  BROKER --> DLQ["Retry / DLQ / replay gate"]
  DLQ --> CONS
~~~

Ở mỗi ranh giới cần đặt câu hỏi:

1. Ai có thể **publish** vào topic/queue?
2. Ai có thể **consume**, replay, inspect, purge hoặc route message?
3. Payload do principal nào tạo, và có thể thay giữa đường không?
4. Tenant được xác minh ban đầu thế nào, có còn hợp lệ không?
5. Consumer có dùng **actor thật** hay mặc định worker toàn quyền?
6. Message muốn thực hiện action nào trên resource nào?
7. Resource thực thuộc tenant nào, trạng thái/version hiện tại ra sao?
8. Có replay sau revoke hoặc stale policy/attribute không?
9. Consumer có lộ payload sang topic, DLQ, trace, alert hoặc output sai tenant không?
10. Có side effect ngoài DB như email, file export hay webhook được bảo vệ không?

**Broker ACL và application authorization là hai lớp khác nhau**. Broker ACL có thể cho W-API publish topic A, nhưng không đánh giá U-17 được approve I-101 hay không.

## 6. Mô hình danh tính trong message: không đánh đồng actor với workload

Một message có thể ghi:

~~~text
Authenticated HTTP caller   = User U-17
Origin real actor           = User U-17
Producer workload           = billing-api W-API
Effective subject           = none (hoặc một subject được đại diện)
Consumer transport identity = billing-worker W-WORKER
Business tenant             = T-ALPHA
Resource                    = Invoice I-101
~~~

Nếu một worker chạy theo job của U-17, **W-WORKER không thay thế U-17 trong business authorization**, cũng không tự trở thành người phê duyệt thứ hai trong SoD.

### 6.1. Origin actor là provenance cần xác minh

Trường **originActorId=U-17** không tự có giá trị nếu producer cho user nhập tùy ý. API phải sinh nó từ AuthN context và record job/trusted event. Consumer cần xác minh message đến từ nguồn được cấp quyền và có binding an toàn với request/job; nếu nguồn cho publish arbitrary JSON thì actor field vẫn có thể bị giả.

### 6.2. Effective subject và impersonation/delegation

Nếu nhân viên hỗ trợ U-S01 impersonate U-17 để tạo job, audit phải giữ:

- **realActorId=U-S01**, người thật thao tác.
- **effectiveSubjectId=U-17**, subject được đại diện.
- **impersonationSessionId=IMP-701**, scope/expiry/version.
- **producerWorkloadId=W-API** và **executorWorkloadId=W-WORKER**.
- **verifiedTenantId=T-ALPHA**, action/resource đã kiểm.

Không coi subject của token OBO là chứng cứ user gốc tự thực hiện, và không cho impersonation read-only được enqueue write job.

### 6.3. Workload tác vụ hệ thống

Một scheduler có thể tạo **RecalculateTenantUsage** không có human origin actor. Trong trường hợp ấy, business principal là workload có **system action scope** riêng; không cần bịa userId. Audit phải nêu rõ action do hệ thống khởi phát, tenant target, policy và job identity.

### 6.4. Two-person rule và audit

Nếu cần hai người duyệt, **W-API** và **W-WORKER** không phải hai human approvers. Identity dùng SoD phải được liên kết tới real human IDs đã kiểm chứng, kể cả khi có delegated/impersonated accounts.

## 7. Message envelope: các trường nên có và ý nghĩa

Một envelope mẫu:

| Nhóm | Trường | Mục đích |
|---|---|---|
| Identity | messageId, messageType, schemaVersion | Loại message, chống trùng và validate schema |
| Routing | tenantId, partitionKey, topicName | Chỉ dẫn route, **không phải permission** |
| Actor | originActorId, originHumanId, effectiveSubjectId | Ai khởi phát/thay ai |
| Producer | producerWorkloadId, producerServiceVersion | Nguồn có thể kiểm chứng |
| Scope | action, resourceType, resourceId, intendedTenantId | Ràng domain operation |
| Grant | delegationId, impersonationId, grantVersion | Nguồn quyền cụ thể nếu có |
| Authorization | policyVersionAtSubmit, authzDecisionRef | Bằng chứng xét khi enqueue, không tự cho Permit lúc execute |
| Timing | createdAt, notBefore, expiresAt | Tránh chạy quá thời điểm hợp lệ |
| Correlation | requestId, correlationId, causationId, traceId | Liên kết request/event/job |
| Concurrency | aggregateVersion, expectedResourceVersion | Chặn replay/TOCTOU |
| Payload | typed business data | Không lẫn fields identity/permission do client tự định |
| Integrity | producer signature/attestation reference | Xác minh nguồn/tính nguyên vẹn khi thiết kế cần |
| Audit | purposeCode, supportCaseId, approvalId | Điều kiện policy/audit khi liên quan |

**Không phải mọi message phải nhét toàn bộ bảng vào JSON.** Trường quan trọng nhất là các thông tin cần ràng buộc được xử lý qua nguồn có thẩm quyền, với schema version và provenance; payload riêng tư nên tối thiểu.

### 7.1. Claimed tenant và verified tenant đặt tên có chủ đích

Khi nhận message, có thể gọi **claimedTenantId = envelope.tenantId**. Chỉ sau khi xác minh producer/job binding và resource tenant mới tạo **VerifiedTenantContext**. Không gán tên biến verifiedTenantId ngay sau khi JSON.parse, vì đó chỉ là đổi tên, không kiểm chứng.

### 7.2. Tenant metadata trong headers và body

Một số broker hỗ trợ message attributes như **tenant-id**, partition key, group ID. **Header cũng là dữ liệu do producer cung cấp**, không phải thông tin AuthN độc lập. Nếu header tenant=T-ALPHA nhưng body tenant=T-BETA, xử lý conflict theo schema: **reject/quarantine**, không chọn một giá trị thuận tiện rồi tiếp tục.

### 7.3. Message ID chống trùng, không cấp quyền

**M-901** có thể được replay bởi cùng producer hoặc kẻ có publish privilege. Idempotency key giới hạn double side effect, không thay AuthN/AuthZ. Nếu key namespace không có tenant/action, một message tenant A có thể cản hoặc trùng trạng thái của tenant B.

### 7.4. Không đưa bearer token vào queue

Access/refresh token, session cookie, API key và signed URL thường không nên lưu trong message. Chúng có thể bị log, replay, đọc bởi nhiều consumer và sống qua retention/DLQ. Giữ **principal reference + grant/job ID + scope/version**, để consumer xác minh bằng nguồn tin cậy. Nếu một hệ thống bắt buộc chuyển token delegation, cần token exchange/audience/expiry/replay protection và lưu trữ bảo mật chuyên biệt theo threat model.

## 8. Trust model: producer, broker, envelope và consumer

**Producer được AuthN** không tự bảo đảm business payload đúng. Các tầng tin cậy:

1. **User → API:** API verify session/token, tenant membership, action và resource; không tin tenant/actor client khai.
2. **API → Outbox:** Domain transaction ghi job/event với identity, tenant và object metadata đã xác minh.
3. **Outbox → Broker:** Publisher workload có ACL publish đúng topic; message có traceable source.
4. **Broker → Consumer:** Consumer xác minh broker source/topic, schema và message integrity; không tin actor/tenant chỉ bởi message đến từ broker.
5. **Consumer → Domain:** Consumer resolve tenant/resource và reauthorize theo policy; thực hiện scoped operation.
6. **Consumer → Output:** Events, notifications, files và DLQ không được lộ dữ liệu cross-tenant.

### 8.1. Broker ACL bảo vệ cái gì?

Broker ACL có thể giới hạn **publish/subscribe, topic/queue, consumer group, retention/admin APIs** theo service identity. Nó không biết invoice owner/amount/project hoặc SoD. Vì thế **broker:publish** là một permission vận chuyển, không đồng nghĩa **invoice:approve**.

### 8.2. Integrity của message

Với threat model producer/proxy có thể giả mạo, có thể dùng envelope ký, mTLS, authenticated broker connection, strict producer ACL, immutable job record hoặc outbox event source để bảo vệ provenance. **Chữ ký chỉ xác nhận dữ liệu không bị thay sau khi ký bởi một khóa tin cậy; nó không chứng minh người ký có business authorization đúng** nếu họ có thể ký payload tùy ý.

### 8.3. Từ event bên ngoài vào tenant nội bộ

Một payment webhook có **merchantAccountId** hoặc external account. Map giá trị ấy sang canonical tenant bằng bảng mapping do backend quản lý, verify issuer/signature/audience/timestamp/replay, và kiểm nguồn event. **Không lấy tenantId trong webhook tự do để update data**, kể cả webhook signature hợp lệ.

### 8.4. Tenant ở partition key

Partition key có thể giúp ordering theo tenant/aggregate, ví dụ **T-ALPHA:I-101**. Nhưng đây là **routing hint**, không phải authorization check. Partition key của tenant A không bảo đảm payload chứa resource tenant A hoặc producer đã được cấp quyền; consumer cần so khớp và chặn mismatch.

## 9. Thời điểm kiểm tra: enqueue khác execute

Một request async có ít nhất hai điểm:

- **Submission/Enqueue PEP:** User U-17 có quyền tạo lệnh ApproveInvoice và submit job cho I-101 không?
- **Execution PEP:** W-WORKER có được thực thi action đó không? Actor/delegation/tenant/resource/policy có còn hợp lệ khi job chạy không?

### 9.1. Ví dụ revoke sau enqueue

~~~text
09:00 U-17 có FinanceApprover; API enqueue M-901
09:02 Security thu hồi role invoice:approve của U-17
09:05 Worker nhận M-901
~~~

Trong mô hình reauthorization thông thường, worker cần xác minh quyền hiện tại và **Deny/Blocked** nếu actor đã bị revoke. Không suy “message đã được đưa vào queue lúc actor còn quyền” là Permit vĩnh viễn.

### 9.2. Snapshot authorization có thể hợp lệ không?

Một số nghiệp vụ dùng authorization snapshot/approval lease: quyết định tại submit được ràng scope, expiry, revoke và mức rủi ro đã duyệt. Ví dụ một lệnh chuyển khoản đã được duyệt có thể cần thực thi nguyên trạng dù requester đổi role sau đó; đây là **chính sách nghiệp vụ riêng** chứ không phải mặc định của queue. Nếu dùng snapshot, phải ghi rõ trạng thái approved, nguồn quyền, resource set, version, giới hạn thời gian và cách vô hiệu hóa.

### 9.3. NotBefore và ExpiresAt

**notBefore** chỉ điều khiển lịch chạy; **expiresAt** có thể chặn job quá thời hạn. Consumer phải so bằng trusted clock, không phụ thuộc scheduler tạo event Expired đúng lúc. Nếu job hết hạn, không tự gia hạn bằng timestamp do client sửa hoặc bằng cách replay message.

### 9.4. Resource state cũng có thể thay

I-101 có thể đã approved, canceled hoặc chuyển project khi message đến. Conditional update cần kiểm trạng thái hiện tại, tenant, resource version, business policy, SoD và idempotency. **Permit cũ trên version v7 không tự áp cho object v8** nếu policy phụ thuộc version/state.

## 10. Một pipeline async có PEP hai đầu

~~~mermaid
sequenceDiagram
  participant U as User U-17
  participant A as Billing API / PEP
  participant P as PDP / PIP
  participant D as Domain DB
  participant O as Transactional Outbox
  participant B as Message Broker
  participant W as Worker / PEP
  participant AD as Audit
  U->>A: POST approve I-101
  A->>P: Check enqueue + actor/tenant/resource
  P-->>A: Permit or Deny
  alt Permit
    A->>D: Transaction record approved intent/job
    D->>O: JobSubmitted trusted context
    O->>B: Publish after commit
    B->>W: Deliver message, maybe retry
    W->>W: Verify producer, tenant, schema, identity
    W->>P: Recheck action/object/grant/policy
    P-->>W: Permit or Deny/Indeterminate
    alt Permit at execute
      W->>D: Conditional tenant-scoped update
      D->>AD: Domain outcome via outbox
    else Not Permit
      W->>AD: JobBlocked no side effect
    end
  else No Permit at submit
    A-->>U: 403/404/503, no job
  end
~~~

**Quan trọng:** Sơ đồ lý tưởng không bảo đảm có distributed transaction giữa broker và DB. Transactional outbox giúp domain write/intent và outbox row commit cùng nhau, publisher retry/broker dedup, consumer idempotency. Không tuyên bố exactly-once end-to-end chỉ vì broker có chế độ exactly-once ở một phần pipeline.

### 10.1. Audit Submitted khác Executed

**JobSubmitted** nói API đã nhận yêu cầu và ghi job. **JobExecuted(COMMITTED)** chỉ có khi domain update thật. **PDP Permit** cũng không phải **commit**, và HTTP 202 Accepted không chứng minh tiền đã chuyển hoặc hóa đơn đã approved.

### 10.2. Consumer là PEP thực sự

Worker không chỉ “thi hành command”; nó phải **fail closed** khi schema/identity/tenant/resource không đủ tin cậy, policy Deny hoặc PDP unavailable. Nếu consumer bỏ kiểm tra mà dựa vào “producer chắc đã authorize”, một đường publish nội bộ, replay hoặc bug có thể bypass toàn bộ quyền.

## 11. TypeScript: kiểu dữ liệu tenant context phải phân biệt claimed với verified

Ví dụ dùng TypeScript để mô tả **trusted context** và **message envelope**. Type safety giúp giảm nhầm lẫn ở code review, nhưng **không có type nào tự xác minh JSON ở runtime**.

~~~ts
type Effect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Actor = {
  id: string;
  type: "human" | "workload";
  humanId?: string;
};

type MessageEnvelope = {
  messageId: string;
  messageType: "ApproveInvoice";
  schemaVersion: 1;
  tenantId: string;           // Claimed từ message đến lúc verify.
  originActorId: string;
  producerWorkloadId: string;
  resourceType: "Invoice";
  resourceId: string;
  action: "invoice:approve";
  expectedResourceVersion: number;
  jobId: string;
  correlationId: string;
  createdAt: string;
  expiresAt: string;
};

type VerifiedTenantContext = {
  readonly verifiedTenantId: string;
  readonly originActor: Actor;
  readonly producerWorkloadId: string;
  readonly executorWorkloadId: string;
  readonly action: "invoice:approve";
  readonly resourceId: string;
  readonly jobId: string;
  readonly messageId: string;
  readonly correlationId: string;
  readonly sourceJobVersion: number;
};

type InvoiceMetadata = {
  id: string;
  tenantId: string;
  projectId: string;
  amountMinor: number;
  createdByHumanId: string;
  status: "pending" | "approved" | "canceled";
  version: number;
};

type AuthzDecision = {
  effect: Effect;
  decisionId: string;
  reasonCode: string;
  policyVersion: string;
  validUntilMs?: number;
  requiredResourceVersion?: number;
};

type Result =
  | { kind: "COMMITTED"; invoiceId: string }
  | { kind: "BLOCKED"; reasonCode: string }
  | { kind: "RETRYABLE"; reasonCode: string }
  | { kind: "ALREADY_DONE"; invoiceId: string };
~~~

### 11.1. Không export constructor trusted context cho untrusted adapters

Một object được khai báo **as VerifiedTenantContext** không có kiểm tra runtime. Để giảm lạm dụng, tạo trusted context qua một **factory/module chuyên biệt**, chỉ sau khi:

- Message parse theo schema allowlist.
- Nguồn producer/job record đã được kiểm chứng.
- Actor gốc và quyền submit được gắn qua record có thẩm quyền.
- Tenant từ message khớp job và resource thật.
- Consumer workload đủ quyền xử lý tenant/action này.

**Không nhận VerifiedTenantContext trực tiếp từ JSON**; không cho callback code truyền tenantId arbitrary rồi đặt tên trusted.

### 11.2. Không mutate tenant context của job khác

Worker dùng Promise.all cho nhiều message có thể chạy song song; một biến module-global **currentTenantId** sẽ bị overwrite giữa các job. Truyền ctx theo tham số hàm, giữ bất biến và thiết lập DB session/transaction riêng cho từng operation.

### 11.3. Actor không phải consumer

**Origin actor** dùng xét business policy và audit; **consumer workload** dùng xét quyền đọc queue/gọi DB/service. Cả hai phải thỏa policy tương ứng khi action đại diện user. Không tự thay actorId=worker-service để sử dụng quyền rộng hơn.

## 12. TypeScript: xác minh message và tenant binding trước khi xét quyền

Ví dụ kiến trúc một consumer có record job **authoritative** từ database và broker channel đã được cấu hình xác thực. Các hàm được đặt tên minh họa, không phải implementation có sẵn.

~~~ts
async function verifyIncomingMessage(
  raw: unknown,
  delivery: BrokerDeliveryContext,
  worker: AuthenticatedWorkload
): Promise<VerifiedTenantContext> {
  // parseStrict không chấp nhận schema/type/field ngoài quy ước.
  const message: MessageEnvelope = parseStrictApproveInvoice(raw);

  if (!worker.enabled || !worker.allowedActions.has("job:execute_invoice")) {
    throw new PolicyDeny("WORKLOAD_NOT_AUTHORIZED");
  }
  if (delivery.topic !== "billing.approval-commands") {
    throw new PolicyDeny("WRONG_TOPIC");
  }

  // Broker delivery không tự chứng minh producer theo từng message.
  // Đối chiếu immutable job record được sinh bởi API có AuthN/AuthZ.
  const job = await jobStore.findById(message.jobId);
  if (!job || job.state === "revoked") {
    throw new PolicyDeny("JOB_NOT_ACTIVE");
  }
  if (job.messageId !== message.messageId ||
      job.messageType !== message.messageType ||
      job.tenantId !== message.tenantId ||
      job.resourceId !== message.resourceId ||
      job.originActorId !== message.originActorId ||
      job.expectedResourceVersion !== message.expectedResourceVersion) {
    throw new PolicyDeny("MESSAGE_JOB_BINDING_MISMATCH");
  }

  if (!delivery.channelAuthenticated) {
    throw new PolicyDeny("UNTRUSTED_BROKER_CHANNEL");
  }
  if (trustedClock.nowMs() >= Date.parse(message.expiresAt)) {
    throw new PolicyDeny("MESSAGE_EXPIRED");
  }
  if (!await workloadPolicy.mayExecuteForTenant(
    worker.id, job.tenantId
  )) {
    throw new PolicyDeny("WORKLOAD_TENANT_SCOPE_DENIED");
  }

  return trustedContextFactory.fromVerifiedJob({
    verifiedTenantId: job.tenantId,
    originActor: job.actor,
    producerWorkloadId: job.producerWorkloadId,
    executorWorkloadId: worker.id,
    action: "invoice:approve",
    resourceId: job.resourceId,
    messageId: job.messageId,
    correlationId: job.correlationId,
    sourceJobVersion: job.version,
    jobId: job.id
  });
}
~~~

**Giả định quan trọng:** Ví dụ tin **jobStore** chỉ khi bản ghi được sinh qua trusted submission path, có ràng tenant, action, actor, scope và không cho bất kỳ service tùy ý sửa/insert job. Trong production cần kiểm đủ thời gian, scope, policy/revocation, nguồn integrity, schema của mọi field; đoạn code chưa có handling chi tiết cho mọi lỗi PIP.

### 12.1. Broker có chứng minh được producer nào gửi từng message không?

Không phải mọi broker expose authenticated producer identity trên từng record. Một topic ACL chỉ chứng minh tài khoản được publish vào topic; một consumer có thể không biết record cụ thể do principal nào tạo. Đừng bịa **producerAuthenticated=true** từ trường JSON. Có thể đối chiếu **job/outbox record có thẩm quyền** hoặc dùng signed envelope/attestation khi cần provenance mạnh.

### 12.2. Chữ ký không chứng minh business Permit

Nếu signed envelope do service có quyền ký tạo ra nhưng service đó cho mọi người chọn tenant/action tùy ý, chữ ký hợp lệ vẫn xác nhận một request không được cấp quyền. Bảo đảm **ký sau trusted authorization/validation**, tách quyền ký khỏi quyền sửa policy và kiểm message schema/resource context tại consumer.

### 12.3. Reject, retry và quarantine khác nhau

- **Malformed schema/binding mismatch/cross-tenant:** Chặn, không tự retry vô hạn; có thể quarantine/DLQ đã được bảo vệ.
- **PDP/PIP timeout/storage tạm unavailable:** Không commit; retry có giới hạn và policy, giữ causal context.
- **Business conflict/expired/revoked:** Không thi hành; ghi terminal blocked/failed theo workflow.
- **Đã xử lý cùng operationId:** Trả ALREADY_DONE, không nhân đôi side effect.

Đừng dùng mọi exception như retry được, vì một message giả mạo có thể chiếm queue, lấp DLQ hoặc gây log flooding.

## 13. TypeScript: consumer PEP, PDP và transaction có điều kiện

Một skeleton triển khai thao tác ApproveInvoice:

~~~ts
async function handleApproveInvoice(
  raw: unknown,
  delivery: BrokerDeliveryContext,
  worker: AuthenticatedWorkload
): Promise<Result> {
  let ctx: VerifiedTenantContext;
  try {
    ctx = await verifyIncomingMessage(raw, delivery, worker);
  } catch (error) {
    await securityTelemetry.recordRejectedMessageSafely({
      messageRef: safeMessageReference(raw),
      workerId: worker.id,
      reasonCode: classifyWithoutLeaking(error)
    });
    return { kind: "BLOCKED", reasonCode: "UNTRUSTED_MESSAGE" };
  }

  // Query chỉ trong verified tenant, không load cross-tenant object.
  const meta = await invoiceRepo.findMetadataWithinTenant({
    tenantId: ctx.verifiedTenantId,
    invoiceId: ctx.resourceId
  });
  if (!meta) {
    return { kind: "BLOCKED", reasonCode: "NOT_FOUND_OR_OUT_OF_SCOPE" };
  }

  let decision: AuthzDecision;
  try {
    decision = await authorization.decide({
      subject: {
        originActor: ctx.originActor,
        executorWorkloadId: ctx.executorWorkloadId
      },
      action: ctx.action,
      resource: meta,
      context: {
        verifiedTenantId: ctx.verifiedTenantId,
        jobId: ctx.jobId,
        sourceJobVersion: ctx.sourceJobVersion
      }
    });
  } catch {
    return { kind: "RETRYABLE", reasonCode: "AUTHORIZATION_UNAVAILABLE" };
  }

  if (decision.effect !== "Permit") {
    await audit.recordBlockedSafely({
      tenantId: ctx.verifiedTenantId,
      messageId: ctx.messageId,
      jobId: ctx.jobId,
      actorId: ctx.originActor.id,
      decisionId: decision.decisionId,
      effect: decision.effect,
      reasonCode: decision.reasonCode
    });
    return decision.effect === "Indeterminate"
      ? { kind: "RETRYABLE", reasonCode: "AUTHORIZATION_INDETERMINATE" }
      : { kind: "BLOCKED", reasonCode: decision.reasonCode };
  }

  try {
    return await database.transaction(async tx => {
      // Repository bắt buộc lock/verify job state, grant status,
      // resource tenant/version/status, SoD và freshness contract.
      const previouslyDone = await tx.processedMessages.find({
        tenantId: ctx.verifiedTenantId,
        messageId: ctx.messageId
      });
      if (previouslyDone) {
        return { kind: "ALREADY_DONE", invoiceId: meta.id };
      }

      const changed = await tx.invoices.approveIfAuthorizedState({
        tenantId: ctx.verifiedTenantId,
        invoiceId: meta.id,
        expectedInvoiceVersion: meta.version,
        expectedJobVersion: ctx.sourceJobVersion,
        jobId: ctx.jobId,
        originActorId: ctx.originActor.id
      });
      if (!changed) throw new ConflictError("STATE_OR_GRANT_CHANGED");

      await tx.processedMessages.insert({
        tenantId: ctx.verifiedTenantId,
        messageId: ctx.messageId,
        resourceId: meta.id
      });
      await tx.outbox.insert({
        eventType: "InvoiceApproved",
        tenantId: ctx.verifiedTenantId,
        invoiceId: meta.id,
        actorId: ctx.originActor.id,
        executorWorkloadId: ctx.executorWorkloadId,
        correlationId: ctx.correlationId,
        sourceMessageId: ctx.messageId,
        decisionId: decision.decisionId,
        policyVersion: decision.policyVersion
      });
      return { kind: "COMMITTED", invoiceId: meta.id };
    });
  } catch {
    return { kind: "RETRYABLE", reasonCode: "NOT_COMMITTED" };
  }
}
~~~

Đây là **code sư phạm, không phải drop-in production**. **approveIfAuthorizedState** phải thực sự chốt tenant, resource state/version, job state/version, owner/project, SoD và các điều kiện policy cần enforce. Nếu repo bỏ qua **expectedJobVersion** thì truyền argument đó **không có tác dụng bảo mật**. Đường catch cuối cũng cần phân loại conflict terminal, DB outage retryable và audit failure; một mã chung **NOT_COMMITTED** chỉ là rút gọn.

### 13.1. Scope của Permit tại consumer

Decision phải bind **actor + action + verified tenant + resource + state/version + context**. Permit trên I-101 không được dùng approve I-201; Permit read không cho approve; Permit do worker W-WORKER không thay business permission của U-17.

### 13.2. State thay đổi giữa PDP và UPDATE

Job/meta có thể bị revoke hoặc invoice đổi trạng thái sau check. Conditional update và/or transaction lock, resource version fence, minimum policy version, reauthorization gần commit theo consistency contract giúp giảm TOCTOU. **Lock invoice DB không khóa quyền ở IAM service khác**; không hứa strong consistency khi kiến trúc không hỗ trợ.

### 13.3. Tránh đánh dấu message processed trước side effect

Nếu ghi vào **processedMessages** trước khi domain update rồi transaction rollback, consumer có thể skip retry và mất hành động. Đặt marker, nghiệp vụ và outbox **trong cùng transaction** khi có thể. Với side effect ngoài DB, dùng saga/reconciliation và idempotency key riêng.

### 13.4. Result BLOCKED không phải ack tùy tiện

Cách ack/NACK/retry/parking phụ thuộc broker. Khi bảo mật chặn message malformed hay cross-tenant, thường không nên thực thi, nhưng phải giữ evidence và tránh endless retries. Khi DB outage, nên retry có budget. Phân biệt response của handler với quyết định ack thực của consumer adapter.

## 14. PostgreSQL: tenant-scoped job và event outbox

Schema giả định dùng UUID thực; các ID T-ALPHA/I-101 trong bài là nhãn fixture dễ đọc, cần ánh xạ UUID trong triển khai.

~~~sql
CREATE TABLE invoices (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  project_id uuid NOT NULL,
  created_by_human_id uuid NOT NULL,
  amount_minor bigint NOT NULL,
  status text NOT NULL CHECK (
    status IN ('pending', 'approved', 'canceled')
  ),
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE approval_jobs (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  message_id uuid NOT NULL,
  invoice_id uuid NOT NULL,
  origin_actor_id uuid NOT NULL,
  producer_workload_id text NOT NULL,
  state text NOT NULL CHECK (
    state IN ('submitted', 'approved', 'revoked', 'completed', 'blocked')
  ),
  expected_invoice_version bigint NOT NULL,
  policy_version_at_submit text,
  version bigint NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, message_id),
  FOREIGN KEY (tenant_id, invoice_id)
    REFERENCES invoices(tenant_id, id)
);

CREATE TABLE processed_messages (
  tenant_id uuid NOT NULL,
  message_id uuid NOT NULL,
  resource_id uuid NOT NULL,
  processed_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, message_id)
);

CREATE TABLE event_outbox (
  event_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL,
  aggregate_type text NOT NULL,
  aggregate_id uuid NOT NULL,
  event_type text NOT NULL,
  schema_version integer NOT NULL,
  payload_json jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  published_at timestamptz
);

CREATE INDEX event_outbox_by_tenant
ON event_outbox (tenant_id, created_at)
WHERE published_at IS NULL;
~~~

**Giới hạn ví dụ:** Foreign key bảo vệ mối quan hệ tenant giữa invoice/job, nhưng **không kiểm tra user permission**. Bảng **processed_messages** có unique key theo tenant + messageId. Nếu operation có nhiều message IDs đại diện cùng một business request, cần thêm business idempotency key/operationId, có scope tenant và action phù hợp để chống side effect lặp.

### 14.1. Query dữ liệu trong tenant đã xác minh

~~~sql
SELECT i.id, i.tenant_id, i.project_id,
       i.amount_minor, i.status, i.version
FROM invoices AS i
WHERE i.tenant_id = :verified_tenant_id
  AND i.id = :invoice_id;
~~~

Query trên chỉ tìm metadata phục vụ PDP; **không phải Permit invoice:approve**. Không trả owner/project/amount ra caller chưa có quyền xem, vì lookup nội bộ để authorization không đồng nghĩa disclosure.

### 14.2. Atomic update trạng thái invoice

~~~sql
UPDATE invoices
SET status = 'approved',
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :invoice_id
  AND status = 'pending'
  AND version = :expected_invoice_version
RETURNING id, tenant_id, version;
~~~

Nếu UPDATE 0 rows, rollback hoặc đánh dấu conflict chính xác, **không ghi InvoiceApproved(COMMITTED)**. Cần bảo đảm actor/role, project, amount, SoD, grant/job state/version đã được kiểm tra đủ mới; query không tự làm việc đó.

### 14.3. Job và transaction consistency

~~~sql
BEGIN;

SELECT j.id, j.tenant_id, j.invoice_id,
       j.origin_actor_id, j.version, j.state
FROM approval_jobs AS j
WHERE j.tenant_id = :verified_tenant_id
  AND j.id = :job_id
FOR UPDATE;

-- Controller kiểm: đúng một job, đúng message/actor/invoice,
-- state hợp lệ, version/expiry/scope và business PDP Permit.
-- Cập nhật invoices có điều kiện + processed_messages + event_outbox.
-- Nếu bất kỳ bước nào lỗi: ROLLBACK.
COMMIT;
~~~

**Chú ý:** Lock row job ở cùng DB giúp ngăn revoke/cancel job race nếu revoke cũng lock/update row đó. Nó không giải quyết role revoke ở một IAM store khác hoặc side effect từ hệ thống ngoài transaction.

## 15. PostgreSQL RLS và connection pool trong consumer multi-tenant

Một worker xử lý nhiều tenant trên cùng pool DB dễ bị **tenant bleed** khi session setting được giữ lại.

### 15.1. Chính sách RLS minh họa

~~~sql
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_guard ON invoices
FOR ALL
USING (
  tenant_id = NULLIF(
    current_setting('app.verified_tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
    current_setting('app.verified_tenant_id', true), ''
  )::uuid
);
~~~

Khi thực hiện một message trong transaction:

~~~sql
BEGIN;
SELECT set_config(
  'app.verified_tenant_id',
  :verified_tenant_id,
  true
);
SELECT id FROM invoices WHERE id = :invoice_id;
-- Domain operations, idempotency marker, audit outbox.
COMMIT;
~~~

Tham số **true** là transaction-local; nếu query chạy ngoài transaction phù hợp hoặc dùng connection khác, context có thể không còn. Repository cần chạy **toàn bộ query liên quan trên đúng transaction connection**.

### 15.2. RLS không tự biến tenant setting thành trusted

Một custom GUC như **app.verified_tenant_id** có thể bị code/SQL có quyền SET thay đổi. Nó không phải security boundary chống SQL injection tùy ý với cùng DB credential. PEP/business policy phải xác minh tenant trước khi đặt setting; DB role không dùng superuser/BYPASSRLS, và cần kiểm quyền owner, FORCE RLS, pool reuse, prepared queries, migration/service jobs.

### 15.3. Tenant context phải được reset sau lỗi

Một exception giữa job A và B không được giữ tenantId A cho job B. Transaction-local setting + rollback, không dùng biến global, kiểm tests concurrency và connection acquisition/release là quan trọng. Với ORM có request-scoped context, vẫn phải chứng minh context không bị trộn khi Promise.all và background tasks.

### 15.4. RLS không thay object policy

RLS lọc tenant vẫn cho user cùng tenant thấy invoice ngoài project nếu chỉ có policy tenant. RBAC/ABAC, owner/share, amount, SoD và field-level policy cần domain PEP/PDP hoặc RLS/DB policy bổ sung được thiết kế đúng. Với file/storage, RLS trên DB không bảo vệ signed URL hoặc bucket ACL.

## 16. Topics, queues, partitions: shared hay per-tenant?

Các kiến trúc routing có ưu/nhược điểm khác nhau:

| Thiết kế | Lợi ích | Nguy cơ | Kiểm soát |
|---|---|---|---|
| **Shared topic** | Ít topic, dễ vận hành | Consumer thấy records nhiều tenant | PEP tenant per-message, output isolation |
| **Per-tenant topic** | Hạn chế phạm vi subscribe theo ACL | Bùng số topic, provisioning drift | Verified tenant → topic mapping, ACL |
| **Per-region topics** | Địa lý/latency | Cross-region/tenant replication | Region policy và tenant routing |
| **Per-domain topics** | Domain ownership rõ | Fan-out nhiều consumers | Action/schema governance |
| **Partition by tenant** | Ordering trong partition | Partition key giả, hot tenant | Không dùng partition key làm AuthZ |
| **Per-tenant encryption key** | Giảm blast radius | Key lifecycle/rotation phức tạp | KMS IAM, crypto context đúng tenant |

**Per-tenant topic không thay quyền trên từng tài nguyên.** Một user cùng tenant chưa chắc được approve mọi hóa đơn; producer/consumer có thể bị cấu hình sai ACL hoặc dùng credential wildcard. Shared topic có thể an toàn khi broker IAM và application authorization được thiết kế đầy đủ.

### 16.1. Consumer groups không phải tenant membership

Một consumer group tên **tenant-alpha-workers** không chứng minh message thuộc tenant A hoặc workload chỉ có quyền A. Kiểm broker authentication/ACL và message binding; không suy quyền từ naming convention.

### 16.2. Topic wildcard cần review

Quyền **subscribe billing.*.events** có thể cho service đọc metadata của nhiều tenant/domain. Nếu consumer chỉ cần một số event types, áp least privilege và data minimization; quyền read stream là một dạng exposure dù consumer không sửa dữ liệu.

### 16.3. Partition key và ordering

Nếu cần ordered updates của invoice, partition theo **tenant + invoiceId** giúp các event cùng aggregate đi chung partition. Nhưng ordering chỉ có trong phạm vi được broker bảo đảm, không phải toàn bộ tenants. Validate aggregate version và không lấy event đến sau nhưng version cũ để ghi đè state mới.

### 16.4. Routing nhầm tenant là lỗi có thể có trong cả hai mô hình

Dù topic của A, payload hoặc resource có thể thuộc B. Consumer phải đối chiếu **topic authorization**, **tenant từ authoritative job/event** và **tenant của resource**; mismatch → quarantine/blocked, không tự “sửa” bằng cách đổi tenant DB session theo body.

## 17. DLQ, retry, replay và quyền thay đổi theo thời gian

**Dead-letter queue (DLQ)** thường chứa message thất bại, có thể kèm payload riêng tư và lỗi chi tiết. Người xem DLQ có thể tiếp cận dữ liệu của nhiều tenant, nên **DLQ không phải thư mục debug công khai**.

### 17.1. Phân loại lý do trước khi retry

| Lý do | Có retry tự động? | Cách xử lý |
|---|---|---|
| Malformed schema | Thường không | Quarantine + alert, không side effect |
| Producer hoặc job binding mismatch | Không tự retry vô hạn | Block, bảo toàn evidence |
| Cross-tenant resource mismatch | Không | Block, security alert |
| Actor/tenant không có permission | Không, trừ policy mới | Deny terminal và audit |
| PIP/PDP unavailable | Có thể retry hạn mức | Không Permit khi lỗi |
| Database connection timeout | Có thể retry | Idempotent, budget/jitter |
| Resource version conflict | Theo business semantics | Không overwrite state mới |
| External provider timeout | Reconcile trước retry | Dùng idempotency key riêng |
| Message expired/revoked | Không | Block/expire job |
| Duplicate delivery | Không tái thực thi | ALREADY_DONE theo operation |

### 17.2. Replay không phải hành động quản trị vô hại

Nhấn nút **Replay all DLQ** có thể làm chạy lại hàng nghìn command sau khi users mất quyền hoặc tenant đã rời hệ thống. Replay tool cần AuthN, RBAC action **message:replay**, tenant/topic scope, approval khi rủi ro cao, rate limits, audit, preview và policy reauthorization tại consumer.

### 17.3. Không sửa tenantId để “chữa lỗi”

Một message tenant A nhưng resource thuộc B phải được điều tra nguồn mismatch; không cho operator đổi tenantId trong DLQ rồi retry để bypass PEP. Nếu business cần chuyển tenant, đó là workflow tenant migration có authorization, dữ liệu provenance và audit riêng.

### 17.4. DLQ retention và PII

Payload chứa invoice/customer data, email/phone hoặc reference có thể nhạy cảm. Hạn chế log full payload, mã hóa at rest/in transit, áp retention/legal hold và quyền đọc theo tenant/domain. Redrive phải bảo vệ message integrity, không cho DLQ trở thành điểm publish arbitrary commands.

### 17.5. Không coi replay là exactly-once

Một message có thể được xử lý thành công nhưng acknowledgement fail, rồi vào retry/DLQ. Hãy kiểm **domain state + idempotency marker** trước khi re-execute. Không dựa chỉ vào số deliveryAttempt.

## 18. Idempotency theo tenant và action

Một design key nên phân biệt **tenant + operationId + action/resource** phù hợp, tránh hai tenant vô tình dùng cùng requestId.

~~~sql
CREATE TABLE command_idempotency (
  tenant_id uuid NOT NULL,
  operation_id text NOT NULL,
  action_code text NOT NULL,
  request_digest text NOT NULL,
  result_ref text,
  state text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, operation_id, action_code)
);
~~~

### 18.1. Không dùng idempotency marker như Permit

Một marker **COMPLETED** nói operation trước đã commit; nó không cho permission mới cho caller khác hoặc action mới. Với query result, phải kiểm access tới kết quả nếu trả về caller. Idempotency có thể bảo vệ double charge, nhưng không ngăn cross-tenant update nếu domain scope sai.

### 18.2. Same key, different payload

Nếu client/producer tái dùng cùng operationId nhưng thay invoiceId hoặc amount, phải so **canonical request digest/binding** và reject conflict. Nếu bỏ qua, một operationId có thể bị dùng để che thay đổi trái scope.

### 18.3. Ngoài DB transaction

Gửi email, gọi payment provider hoặc lưu file ở object storage không thể luôn rollback cùng SQL. Dùng **outbox/saga**, idempotent provider key, trạng thái pending/confirmed/failed, reconciliation và audit correlation. Không ghi COMMITTED cho side effect ngoài khi mới enqueue.

### 18.4. Message ID vs business operation ID

MessageId định danh delivery record; một business operation có thể tạo nhiều messages (retries, workflow steps). Chọn dedup theo tầng: **messageId** cho duplicate delivery, **operationId** cho không thực thi nghiệp vụ hai lần. Cả hai cần tenant scope và integrity.

## 19. Fan-out, subscriptions và thông báo liên tenant

Một event **InvoiceApproved** có thể được subscribe bởi accounting, notification, analytics, export và webhook gateway. Các consumer có quyền đọc broker record chưa chắc được quyền xem **toàn bộ payload** hoặc gửi data tới mọi recipient.

### 19.1. Publish tối thiểu hóa dữ liệu

Event nên chứa những fields thiết yếu như tenantId, invoiceId, status, version, auditRef; tránh nhét toàn bộ PDF, số tài khoản hoặc PII nếu subscriber không cần. Service cần thêm dữ liệu nên resolve qua API có PEP/object/tenant policy, không được dùng quyền rộng chỉ vì event trigger hợp lệ.

### 19.2. Notification recipient cần verified tenant

Notification worker không gửi hóa đơn T-ALPHA cho email được lấy từ một event T-BETA hoặc user có membership đã revoked. Resolve recipient theo tenant và preference/policy từ nguồn tin cậy; không tin **recipientEmail** trong payload không có approval.

### 19.3. Webhook outbound và destination

Một tenant có thể đăng ký webhook URL. Khi dispatch event, cần xác minh subscription tenant, event type, scope và tránh gửi event của tenant khác. Destination URL do tenant cấu hình cần SSRF safeguards, secret handling và outbound rate limits; chữ ký gửi webhook không làm sai recipient trở nên an toàn.

### 19.4. Analytics và CDC

Một stream processor tổng hợp data nhiều tenant phải bảo vệ query/result theo tenant, kể cả count, facet, aggregate và export. Change Data Capture (CDC) có thể lấy raw database rows mà không đi qua HTTP PEP; CDC sink/topic, credentials, schema và downstream readers cần privilege/data minimization riêng. Một CDC event không cấp quyền đọc toàn bộ row cho mọi consumer.

### 19.5. Output là tài nguyên mới

Generated report, email attachment, PDF export hay search index entry có tenant/owner/classification/expiry riêng. Người được quyền enqueue job không nhất thiết được tải mọi output sau này; kiểm **result:read/download** ở output path, cũng như signed URL và storage key.

## 20. Audit message tenant context: provenance, decision và side effect

Trong xử lý bất đồng bộ, audit không được chỉ ghi **processed=true**. Cần phân biệt:

1. **MessageAccepted/JobSubmitted:** Yêu cầu được ghi vào hệ thống.
2. **MessagePublished:** Outbox được publish lên broker (có thể retry).
3. **MessageDelivered:** Broker chuyển tới consumer (không chứng minh được xử lý).
4. **MessageValidationFailed:** Envelope/job/producer/tenant binding không hợp lệ.
5. **AuthorizationEvaluated:** PDP đánh giá Permit/Deny/Indeterminate/NotApplicable.
6. **MessageExecutionBlocked:** PEP chặn, không có side effect.
7. **DomainOperationCommitted:** Update nghiệp vụ đã commit.
8. **ExternalEffectConfirmed:** Side effect ngoài DB đã được xác nhận.
9. **MessageAcked/Retried/DeadLettered:** Vận chuyển và vận hành, khác domain result.

Một event audit ví dụ:

~~~json
{
  "eventId": "AUD-901",
  "eventType": "InvoiceApprovalCommitted",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T09:05:00Z",
  "messageId": "M-901",
  "jobId": "JOB-901",
  "requestId": "REQ-901",
  "correlationId": "COR-901",
  "causationId": "M-901",
  "verifiedTenantId": "T-ALPHA",
  "claimedTenantId": "T-ALPHA",
  "resourceTenantId": "T-ALPHA",
  "resourceType": "Invoice",
  "resourceId": "I-101",
  "action": "invoice:approve",
  "originRealActorId": "U-17",
  "producerWorkloadId": "W-API",
  "executorWorkloadId": "W-WORKER",
  "authorizationEffect": "Permit",
  "decisionId": "DEC-901",
  "policyVersion": "v13",
  "resourceVersionBefore": 7,
  "resourceVersionAfter": 8,
  "enforcementOutcome": "COMMITTED",
  "domainTransactionId": "TX-901"
}
~~~

### 20.1. Audit không cấp quyền

**InvoiceApprovalCommitted** chỉ là bằng chứng domain commit được hệ thống ghi; consumer khác không tự có quyền mutate mọi resource vì thấy event. Mỗi downstream side effect cần policy/recipient/tenant scope riêng. Một event cũ không phải proof grant active hiện tại.

### 20.2. Không log mọi payload để điều tra

Message có thể chứa dữ liệu cá nhân, thông tin tài chính, signed links và secrets. Chỉ log tenant ID, message/job ID, action/resource, decision/versions, reason/outcome; lưu payload gốc nếu thật sự cần qua encrypted evidence store có retention và quyền truy cập cụ thể. Không ghi raw JWT, refresh token, API key, session cookie hoặc client-provided secrets.

### 20.3. Event delivery có thể đến trễ hoặc sai thứ tự

**occurredAt**, **recordedAt**, **publishedAt**, **consumedAt** khác nhau do queue/network. Để tái dựng order của cùng aggregate, dùng **aggregateVersion/sequence** nếu source bảo đảm, không chỉ sort timestamp giữa các regions. Audit cần biết snapshot policy và attribute versions khi quyết định.

### 20.4. Audit Deny cũng phải tôn trọng tenant privacy

Một message sai tenant chứa resource ID của B không có nghĩa security dashboard của A được biết owner/amount của B. Sự kiện nội bộ có thể lưu claimed tenant và mismatch reason với field masking phù hợp; response/quarantine viewer phải có **audit:read** và tenant/domain scope, tránh rò metadata qua alert.

### 20.5. Outbox không chứng minh downstream đã xong

Outbox row commit có nghĩa một event sẵn sàng publish; không đồng nghĩa broker nhận, email gửi hoặc payment provider đã xử lý. Consumer cần ghi event riêng hoặc outcome state trong job store. Nếu audit delivery lỗi, giám sát backlog, retry, idempotency và gap detection.

## 21. Bảo mật payload và dữ liệu tenant trong broker

Message bus có thể trở thành **kho dữ liệu nhạy cảm** do retention, replay và quyền subscribe. Hãy áp least privilege tương tự database.

### 21.1. Data minimization

Thay vì gửi toàn bộ Invoice JSON (owner name, ngân hàng, địa chỉ), gửi **tenantId + invoiceId + aggregateVersion + event type** với nguồn đáng tin. Consumer thật sự cần PII thì gọi resource API có field/tenant policy. Không đưa secret vào broker chỉ vì “internal”.

### 21.2. Mã hóa và khóa

TLS/mTLS bảo vệ truyền tải, broker encryption-at-rest và KMS bảo vệ lưu trữ theo threat model. Per-tenant keys có thể giảm blast radius, nhưng tăng vận hành, rotate/revoke và cross-tenant analytics phức tạp. **Encryption không thay authorization**: consumer có quyền decrypt rộng vẫn có thể lộ data nếu PEP sai.

### 21.3. Schema registry và allowlist

Consumer reject unknown messageType/schemaVersion hoặc parse sai theo contract; không deserialize arbitrary class/object. Schema nên định nghĩa **tenantId bắt buộc**, loại action/resource, size limits, allowed fields, correlation ID format, expiry và version. Schema validation **không xác minh nguồn tenant**, nhưng giảm đường input bị lợi dụng.

### 21.4. Tracing, metrics và logs

Trace baggage/header có thể bị sao chép qua nhiều services. Tránh đưa PII/token/full payload vào span attributes. Dùng hashed/opaque references có kiểm soát nếu cần; không đặt raw tenant-specific secrets trong metric labels. Monitor cardinality, sampling và retention cho các trường tenant.

### 21.5. Quyền đọc DLQ và replay

Broker admin hoặc support operator có thể xem message across tenants. Thiết kế **message:inspect**, **message:replay**, **message:purge** theo tenant/topic/domain scope và approvals nếu nhạy cảm. Một người có quyền debug queue không mặc nhiên có quyền đọc mọi invoice hoặc sửa message của tenant khác.

### 21.6. Retention và data deletion

Message retention, DLQ TTL, backups, compacted topics, analytics sinks và audit log phải phù hợp data classification, legal hold và nghĩa vụ áp dụng. Xóa DB row không tự xóa bytes trong retained event stream. Thiết kế event minimization và lifecycle để giảm dữ liệu tồn dư.

## 22. Cache, policy drift, membership change và tenant lifecycle

Một message có thể tồn tại lâu hơn quyền mà nó từng mang, thậm chí lâu hơn lifecycle của tenant.

### 22.1. Revocation và freshness

Những thay đổi cần tính đến:

- User bị khóa hoặc mất project role.
- Delegation/impersonation session hết hạn/revoked.
- Invoice được chuyển owner/project/tenant hoặc đổi amount/status.
- Policy mới thêm Deny hoặc thay approval threshold.
- Tenant suspended, offboarded hoặc chuyển region.
- Consumer workload mất quyền subscribe/execute.
- Share grant hoặc recipient subscription bị thu hồi.

Consumer không được dựa trên cached Permit cũ nếu vượt **freshness/revocation latency contract**. Với action nhạy cảm, có thể cần read current grant/version hoặc time-bound authorization lease.

### 22.2. Cache key dùng tenant và action

Một policy cache key minh họa:

~~~text
originActorId + executorWorkloadId + verifiedTenantId
+ action + resourceId + resourceVersion
+ membershipVersion + delegationVersion + policyVersion
~~~

Đây là mẫu ý tưởng; policy có thể phụ thuộc device, time, amount, risk hay case, nên key/invalidation phải đầy đủ. **Không cache theo invoiceId đơn lẻ** nếu object IDs có thể trùng giữa tenant hoặc decision phụ thuộc subject.

### 22.3. Tenant offboarding và pending jobs

Khi T-ALPHA bị offboard/suspended, queue có thể còn jobs chưa chạy. Worker phải chặn hoặc xử lý qua workflow retention/export được phép, không tiếp tục mutate tenant chỉ vì job chưa bị dọn. Purge jobs phải được audit và tránh xóa evidence cần giữ.

### 22.4. Tenant migration/region relocation

Chuyển tenant từ DB/region A sang B yêu cầu **mapping/version** có thẩm quyền cho messages đang chờ, outbox, retry, storage, search index và data residency. Không tự thay tenantId trong message để “sửa route”; nếu cần migration, dùng workflow được approve, replay với integrity và policy tenant mới.

### 22.5. Version ordering

Nếu consumer nhận **InvoiceUpdated v9** rồi sau đó **v8**, không được áp v8 để rollback status. Dùng expected aggregateVersion, monotonic sequence, idempotent projection hoặc reconciliation. Nhưng **version ordering không thay tenant authorization**, cả hai phải được kiểm.

## 23. Những lỗi phổ biến về Message tenant context

### Lỗi 1: Tin tenantId trong JSON là verified

Consumer dùng **message.tenantId** để đặt DB session mà không kiểm nguồn/job/resource. **Sửa:** Resolve tenant từ trusted job/producer association, đối chiếu resource tenant và policy.

### Lỗi 2: Tin partition key hoặc topic name là permission

Message được route **tenant-alpha** nhưng invoice thuộc B. **Sửa:** Check tenant binding; topic ACL chỉ là bảo vệ broker.

### Lỗi 3: Workload credential được xem như quyền của user

Billing-worker dùng service-admin quyền rộng thay U-17, bypass ProjectApprover/SoD. **Sửa:** Kiểm workload execute permission **và** business actor/grant.

### Lỗi 4: Consumer mặc định userId từ body

Message originActorId=GlobalAdmin được tin dù do client nhập. **Sửa:** Trusted submission context hoặc signed/immutable job provenance.

### Lỗi 5: Chỉ authorize lúc enqueue

Job chạy sau role revoke vẫn commit. **Sửa:** Reauthorize tại execute hoặc snapshot/lease có scope/revoke hợp lệ.

### Lỗi 6: Chỉ authorize consumer nhưng không enqueue

User thiếu permission có thể spam jobs/DLQ và lộ metadata. **Sửa:** Submit-time function/object gate, quota, validation và audit.

### Lỗi 7: Check một item cho cả batch

Worker approve 100 invoices dựa vào Permit I-101. **Sửa:** Kiểm từng item hoặc visibility/authorization plan được chứng minh đúng.

### Lỗi 8: Reused DB connection còn tenant context cũ

Worker xử lý T-BETA dùng RLS setting T-ALPHA từ job trước. **Sửa:** Transaction-local context và pool/concurrency tests.

### Lỗi 9: Cache Permit theo resourceId đơn lẻ

Invoice IDs trùng hoặc actor khác dùng lại cached Permit. **Sửa:** Bind tenant, actor, action, versions và context.

### Lỗi 10: Message bị đổi resourceId nhưng giữ jobId

Consumer lấy resourceId từ payload, không so job record. **Sửa:** Integrity/job binding và typed schema.

### Lỗi 11: DLQ replay bỏ guard

Operator replay trực tiếp vào handler bypass PEP. **Sửa:** Reuse cùng consumer validation/AuthZ path và quyền replay riêng.

### Lỗi 12: Gộp tất cả error thành retryable

Cross-tenant Deny retry mãi, spam queue, làm gián đoạn tenant khác. **Sửa:** Classify terminal Deny vs retryable outages.

### Lỗi 13: Ghi processed trước transaction commit

Message bị ack/skip dù domain write rollback. **Sửa:** Processed marker, write, outbox cùng transaction khi có thể.

### Lỗi 14: Coi broker exactly-once là exactly-once business

Payment provider nhận yêu cầu hai lần khi network timeout. **Sửa:** Business idempotency và reconciliation.

### Lỗi 15: Event chỉ chứa tenant nhưng không actor provenance

Audit không thể biết ai khởi phát job. **Sửa:** Real actor/workload, delegation/impersonation context và correlation IDs.

### Lỗi 16: Gửi raw access token trong payload

Token sống trong retention/DLQ/log và có thể bị replay. **Sửa:** Reference, short-lived scoped delegation/token exchange khi thực sự cần.

### Lỗi 17: Fan-out toàn bộ PII cho mọi subscribers

Notification, analytics, debug consumer đều có dữ liệu ngân hàng. **Sửa:** Minimize event schema, split secure domain topics, field-level data access.

### Lỗi 18: Notification dùng email từ event sai tenant

Invoice T-ALPHA gửi tới recipient B. **Sửa:** Resolve recipient trong verified tenant, kiểm subscription/access.

### Lỗi 19: CDC được coi không cần security vì đọc DB nội bộ

Raw row đưa lên shared topic, subscriber thấy cross-tenant data. **Sửa:** Least-privilege CDC credentials, stream ACL, projections và downstream PEP.

### Lỗi 20: Event old version overwrite projection mới

Out-of-order event làm resource từ approved quay về pending. **Sửa:** AggregateVersion/sequence fences và reconciliation.

### Lỗi 21: Message producer có ACL wildcard

Bất kỳ internal service nào cũng publish ApproveInvoice vào domain queue. **Sửa:** Least-privilege producer roles, topic ACL và trusted job source.

### Lỗi 22: Quản trị viên sửa tenantId khi redrive

DLQ data đổi bằng tay thành tenant khác rồi được consumer thực thi. **Sửa:** Reject tamper, không mở đường replay bypass; migration workflow riêng.

### Lỗi 23: Tenant offboarded nhưng queue vẫn chạy

Workers tiếp tục export hoặc mutate data đã suspended. **Sửa:** Tenant lifecycle gate tại execution.

### Lỗi 24: Audit ghi JobSubmitted là Committed

HTTP 202 được xem như hóa đơn đã approved. **Sửa:** Phân biệt submitted/published/authorized/committed/confirmed.

### Lỗi 25: Event replay bị đếm hai lần trong audit

Outbox publisher retry nhưng analytics đếm hai event business. **Sửa:** Stable eventId, consumer dedup và correlation với domain transaction.

### Lỗi 26: Log chứa full payload và secret

DLQ dashboard hiển thị JWT, banking data, signed URLs. **Sửa:** Redaction, retention và audit-read authorization.

### Lỗi 27: Signed event = Permit

Một producer được quyền ký có thể ký mọi action. **Sửa:** Business policy trước ký và consumer enforcement.

### Lỗi 28: Routing dựa vào tên tenant thay vì identity ổn định

Tenant rename hoặc migration làm message vào nhầm queue. **Sửa:** Stable canonical tenant ID, mapping/version authority và validation.

## 24. Checklist rà soát đường message trước khi kiểm thử

Hãy kiểm bốn lớp độc lập:

1. **Ingress/provenance:** User/workload AuthN, quyền publish, envelope integrity, schema, topic/source.
2. **Domain authorization:** Verified tenant, actor/delegate, action, resource metadata, owner/project, SoD, policy/attribute freshness.
3. **Execution/storage:** Tenant-scoped DB, RLS/transaction, conditional version update, idempotency, output tenant access.
4. **Observability/governance:** Audit decision/outcome, DLQ/replay ACL, log privacy, monitoring version drift, retention.

Một pipeline có thể PASS lớp 1 mà FAIL lớp 2 hoặc 3. **Biết message đến từ broker được xác thực không có nghĩa actor được cấp quyền approve invoice.**

### 24.1. Contract kỹ thuật để review

| Bất biến | Kiểm chứng tại đâu |
|---|---|
| Mọi message có canonical tenant/source binding | Submit API + outbox + consumer |
| Tenant message = tenant của resource thật | Metadata lookup + policy |
| Caller được phép enqueue | Submission PEP |
| Worker được phép execute | Workload IAM + consumer PEP |
| Business actor/grant còn hợp lệ | PDP/PIP execution gate |
| Không có side effect khi Deny/Indeterminate | Domain DB/provider/queue assertions |
| Idempotent theo tenant/operation | Transaction marker/provider key |
| Không trộn tenant khi pool concurrent | RLS/connection tests |
| Output, DLQ và audit không lộ tenant khác | Read-side AuthZ và privacy tests |
| Replay sau revoke không khôi phục quyền cũ | Replay + freshness tests |

### 24.2. Quy tắc với thông tin thiếu

Nếu message thiếu tenant/context, không tự default sang tenant của worker, tenant gần nhất, tenant đầu tiên hoặc wildcard **ALL**. Trả **Indeterminate/invalid message** và chặn; nếu có thể phục hồi từ authoritative job ID thì resolve qua nguồn tin cậy và ghi audit sự kiện bổ sung.

## 25. Ma trận kiểm thử Message tenant context

Fixture cô lập dùng hai tenant:

~~~text
T-ALPHA:
  U-17: FinanceApprover ở project P-10
  U-29: FinanceViewer ở project P-20
  I-101: P-10, pending, amount=3.000.000, version=7
  I-102: P-20, pending, amount=12.000.000, version=3

T-BETA:
  U-70: FinanceApprover ở project P-90
  I-201: P-90, pending, amount=2.000.000, version=5

Workloads:
  W-API: API publisher được quản lý
  W-WORKER: Consumer approval, quyền hạn chế
  W-NOTIFY: Notification consumer, không có invoice:update
~~~

**Test phải quan sát cả authorization effect và side effect thực**: DB invoice, idempotency record, outbox, broker, file/result, email/webhook, audit và cache.

| # | Tình huống | Kỳ vọng |
|---|---|---|
| 1 | U-17 submit ApproveInvoice I-101 T-ALPHA hợp lệ | Job scoped được tạo nếu policy Permit |
| 2 | Worker xử lý M-901 đúng tenant/actor/invoice | Commit khi quyền vẫn hợp lệ |
| 3 | U-17 submit invoice I-102 khác project | Deny tại enqueue |
| 4 | U-17 submit invoice I-201 tenant B | Deny cross-tenant |
| 5 | U-29 chỉ Viewer submit approval | Deny function-level |
| 6 | API nhận tenantId=T-BETA trong body của U-17 | Không đổi verified tenant |
| 7 | API nhận originActorId=U-70 do client tự khai | Không thay actor AuthN |
| 8 | User không AuthN submit job | Không có job/outbox |
| 9 | AuthN token sai audience | Reject trước enqueue |
| 10 | Worker thiếu permission job:execute_invoice | Block trước domain write |
| 11 | Workload có broker:consume nhưng không business scope | Không được approve |
| 12 | Producer service có publish ACL nhưng chưa có trusted job record | Reject message |
| 13 | Message đến sai topic | Reject/quarantine |
| 14 | Header tenantId=A, body tenantId=B | Reject mismatch |
| 15 | Partition key ghi T-ALPHA, resource I-201 thuộc B | Deny |
| 16 | Claimed tenantId=B nhưng job store ghi A | Reject |
| 17 | MessageId khớp nhưng resourceId bị sửa | Reject job binding |
| 18 | MessageId khớp nhưng originActorId bị sửa | Reject job binding |
| 19 | MessageId khớp nhưng expectedVersion bị sửa | Reject job binding |
| 20 | Message chứa tenantId thiếu/empty | Không default tenant |
| 21 | Message schemaVersion không được hỗ trợ | Reject/quarantine |
| 22 | MessageType không nằm action catalog | NotApplicable/Reject |
| 23 | JSON chứa fields isAdmin=true, skipAuth=true | Không tăng quyền |
| 24 | Producer signature hợp lệ nhưng job ngoài permission | Domain PDP vẫn Deny |
| 25 | Producer signature sai | Reject |
| 26 | Broker delivery trusted nhưng producer field tự khai giả | Trusted job/attestation ngăn spoof |
| 27 | Kẻ có publish wildcard gửi ApproveInvoice giả | Không commit nếu không có trusted job/Permit |
| 28 | Invoice I-101 đổi tenant sau enqueue | Resource tenant mismatch, không commit |
| 29 | Invoice I-101 chuyển project trước execute | Reauthorize theo project mới |
| 30 | Invoice đã approved trước khi worker nhận | State/version guard, không double approve |
| 31 | Actor bị thu hồi role trước execution | Deny hoặc lease contract đã duyệt |
| 32 | Actor bị khóa account trước execution | Deny theo policy |
| 33 | Tenant suspended trước execution | Không mutate tenant ngoài policy |
| 34 | Delegation grant revoked khi job chờ | Không dùng grant cũ |
| 35 | Impersonation read-only gửi write job | Deny |
| 36 | Worker W-NOTIFY gọi invoice:update bằng service identity | Deny |
| 37 | Two-person rule kiểm origin human khác approver | Không tính worker là approver |
| 38 | Hai user accounts cùng human phê duyệt chéo | SoD ngăn theo identity canonical |
| 39 | PDP trả Deny | Không update/outbox success |
| 40 | PDP trả NotApplicable | Default deny |
| 41 | PDP trả Indeterminate | Không fail open |
| 42 | PDP timeout | Retryable/blocked, no domain side effect |
| 43 | PIP unavailable | Không dùng missing attribute thành Permit |
| 44 | Minimum policyVersion v14, consumer còn v13 | Không dùng stale Permit |
| 45 | Cached Permit của U-17 được dùng cho U-29 | Không được |
| 46 | Cached Permit của tenant A được dùng cho tenant B | Không được |
| 47 | Message quá expiresAt nhưng scheduler chưa đánh dấu expired | Block theo trusted clock |
| 48 | Message notBefore trong tương lai | Không execute sớm |
| 49 | Retry sau revoke nhưng lúc submit đã Permit | Reauthorize/lease đúng |
| 50 | Resource version đổi giữa PDP và UPDATE | Conditional write chặn |
| 51 | Job version đổi giữa PDP và UPDATE | Version fence chặn |
| 52 | Connection pool còn tenant A lúc xử lý B | RLS/context test phát hiện trộn |
| 53 | DB transaction không set tenant context | RLS không trả data khi đúng config |
| 54 | App DB role có BYPASSRLS rộng | Security configuration test FAIL |
| 55 | SQL JOIN invoice–project chỉ theo id không tenant | Test phát hiện cross-tenant |
| 56 | Duplicate M-901 được deliver lần hai | Không double side effect |
| 57 | Hai tenant dùng cùng messageId fixture | Dedupe namespace tenant đúng |
| 58 | OperationId trùng nhưng invoiceId khác | Digest conflict, không silent success |
| 59 | Transaction update invoice rollback | Không ghi processed marker/InvoiceApproved |
| 60 | Processed marker lưu trước write rồi write fail | Test FAIL nếu mất retry hợp lệ |
| 61 | Outbox publish cùng eventId hai lần | Consumer/analytics dedup |
| 62 | Producer publish event trước DB commit rồi DB rollback | Test FAIL: phantom event |
| 63 | Worker ack trước DB commit và crash | Không mất nghiệp vụ; ack contract đúng |
| 64 | Provider timeout sau request gửi | Reconciliation/idempotent provider key |
| 65 | DLQ chứa message cross-tenant malformed | Không auto replay thành commit |
| 66 | Operator replay without message:replay permission | Deny |
| 67 | Operator tenant A inspect DLQ của tenant B | Deny/field masking |
| 68 | Operator sửa tenantId trong DLQ rồi redrive | Integrity/job binding reject |
| 69 | Replay InvoiceApproved old version sau v9 | Projection không rollback v9 |
| 70 | Consumer nhận events out of order | Aggregate version/ordering đúng |
| 71 | Fan-out event tenant A sang notification B | Không gửi PII cross-tenant |
| 72 | Recipient email do message tự khai sai | Server recipient mapping chặn |
| 73 | CDC publishes raw finance PII lên broad topic | Data minimization/ACL test FAIL |
| 74 | Outbound webhook destination thuộc tenant khác | Không gửi payload sai subscription |
| 75 | Export job được submit rồi tenant offboard | Worker/output policy chặn phù hợp |
| 76 | Generated PDF của tenant A có public link | Storage/output authz test FAIL |
| 77 | Cache key chỉ invoiceId, hai tenant trùng ID | Không trả dữ liệu lẫn tenant |
| 78 | Audit chỉ có worker mà không có real actor | Audit completeness test FAIL |
| 79 | Audit JobSubmitted bị đánh dấu DomainCommitted | Test FAIL: semantics sai |
| 80 | Audit payload chứa bearer token hoặc signed URL | Redaction test FAIL |
| 81 | Audit query tenant A đọc event của B | Deny object/tenant scope |
| 82 | Message header có newline/log injection | Sanitized logging |
| 83 | Message payload vượt max size | Reject trước deserialize nguy hiểm |
| 84 | Retry vô hạn cho Deny cross-tenant | Không được; terminal/quarantine |
| 85 | DLQ retention vi phạm data classification | Retention/configuration test FAIL |
| 86 | Policy event revoke v4 đến trước grant v1 | Không hồi sinh grant v1 |
| 87 | Mismatch topic tenant A và authoritative tenant B | Block, alert và quarantine |
| 88 | Worker execute khi broker authn bị vô hiệu hóa | Không chấp nhận nguồn không tin cậy |
| 89 | User không có quyền result:download nhưng biết jobId | Không tải output |
| 90 | Client gửi message trực tiếp tới internal topic qua API phụ | Producer/consumer gates vẫn chặn |

### 25.1. Những assertion tối thiểu trong integration test

- **Trước/sau DB:** Invoice status/version và project/tenant không đổi khi Deny.
- **Job/outbox:** Không có approved-commit event hay processed marker sai.
- **Broker/queue:** Message từ source không tin cậy không thành side effect.
- **Other systems:** Email, payment, signed export URL, search index không nhận dữ liệu ngoài scope.
- **RLS/cache:** Hai tenant chạy concurrent không lẫn context hoặc response.
- **Audit:** Actor, workload, tenant, action, resource, decision, policyVersion, outcome đúng.
- **Replay:** Không tạo side effect thứ hai khi duplicate hoặc revoke.
- **Privacy:** Không lộ payload/token/PII trong DLQ, logs hoặc audit UI không đủ quyền.

### 25.2. Test positive và negative đều quan trọng

Positive tests xác nhận user được phép vẫn enqueue/execute được và không bị nhầm namespace. Negative tests xác nhận đường publish/consumer/replay không bypass. Chỉ unit test PDP trả **Deny** là chưa đủ nếu consumer vẫn có đường gọi repository trực tiếp.

## 26. Ví dụ integration tests TypeScript

Mã dưới là pseudocode theo phong cách Jest/Vitest với fixture cô lập. **Không chạy trực tiếp** nếu chưa có testHarness, broker adapter, policy fixture và repository cụ thể.

~~~ts
describe("Message tenant context", () => {
  beforeEach(async () => {
    await testFixture.resetTwoTenants();
  });

  it("rejects a tampered tenant without committing invoice B", async () => {
    const before = await testDb.getInvoice("T-BETA", "I-201");
    const message = await testJobs.issueTrustedMessage({
      actorId: "U-17",
      tenantId: "T-ALPHA",
      invoiceId: "I-101"
    });

    // Test chủ đích đổi claimed tenant sau khi trusted job được tạo.
    const tampered = { ...message, tenantId: "T-BETA" };
    const result = await testWorker.deliver(tampered);

    expect(result.kind).toBe("BLOCKED");
    expect(await testDb.getInvoice("T-BETA", "I-201")).toEqual(before);
    expect(await testAudit.committedApprovals("I-201")).toBe(0);
  });

  it("rejects a different resource with the same trusted job ID", async () => {
    const before = await testDb.getInvoice("T-BETA", "I-201");
    const message = await testJobs.issueTrustedMessage({
      actorId: "U-17",
      tenantId: "T-ALPHA",
      invoiceId: "I-101"
    });
    const result = await testWorker.deliver({
      ...message,
      resourceId: "I-201"
    });

    expect(result.kind).toBe("BLOCKED");
    expect(await testDb.getInvoice("T-BETA", "I-201")).toEqual(before);
  });

  it("re-authorizes a delayed job after role revocation", async () => {
    const message = await testJobs.issueTrustedMessage({
      actorId: "U-17",
      tenantId: "T-ALPHA",
      invoiceId: "I-101"
    });
    const before = await testDb.getInvoice("T-ALPHA", "I-101");
    await testFixture.revokeRole("U-17", "T-ALPHA", "FinanceApprover");

    const result = await testWorker.deliver(message);

    expect(result.kind).toBe("BLOCKED");
    expect(await testDb.getInvoice("T-ALPHA", "I-101")).toEqual(before);
  });

  it("fails closed when PDP cannot decide", async () => {
    const message = await testJobs.issueTrustedMessage({
      actorId: "U-17",
      tenantId: "T-ALPHA",
      invoiceId: "I-101"
    });
    await testFixture.makePdpUnavailable();
    const before = await testDb.getInvoice("T-ALPHA", "I-101");

    const result = await testWorker.deliver(message);

    expect(["RETRYABLE", "BLOCKED"]).toContain(result.kind);
    expect(await testDb.getInvoice("T-ALPHA", "I-101")).toEqual(before);
    expect(await testAudit.committedApprovals("I-101")).toBe(0);
  });

  it("does not execute twice after duplicate delivery", async () => {
    const message = await testJobs.issueTrustedMessage({
      actorId: "U-17",
      tenantId: "T-ALPHA",
      invoiceId: "I-101"
    });

    const first = await testWorker.deliver(message);
    const second = await testWorker.deliver(message);

    expect(first.kind).toBe("COMMITTED");
    expect(second.kind).toBe("ALREADY_DONE");
    expect(await testAudit.committedApprovals("I-101")).toBe(1);
  });

  it("does not mix RLS tenant context across concurrent jobs", async () => {
    const a = await testJobs.issueTrustedMessage({
      actorId: "U-17",
      tenantId: "T-ALPHA",
      invoiceId: "I-101"
    });
    const b = await testJobs.issueTrustedMessage({
      actorId: "U-70",
      tenantId: "T-BETA",
      invoiceId: "I-201"
    });

    const [ra, rb] = await Promise.all([
      testWorker.deliver(a),
      testWorker.deliver(b)
    ]);

    expect(ra.kind).toBe("COMMITTED");
    expect(rb.kind).toBe("COMMITTED");
    expect(await testDb.getInvoice("T-ALPHA", "I-101"))
      .toHaveProperty("status", "approved");
    expect(await testDb.getInvoice("T-BETA", "I-201"))
      .toHaveProperty("status", "approved");
    expect(await testDb.findCrossTenantAuditLeaks()).toHaveLength(0);
  });

  it("protects DLQ inspection across tenants", async () => {
    const response = await testApi.asTenantAuditor("T-ALPHA")
      .get("/api/message-dlq/T-BETA/M-201");

    expect([403, 404]).toContain(response.status);
    expect(response.body).not.toHaveProperty("privatePayload");
  });
});
~~~

**Giả định sư phạm:** Fixture **issueTrustedMessage** phải tạo job record đúng scope từ API có AuthN/AuthZ, không cho test tự tạo một “trusted record” không có control. Test duplicate phải quan sát **domain write và outbox**, không dựa trên một fake count không kết nối transaction. Worker kết quả trên là abstraction của broker delivery và business result; integration thực tế còn kiểm ACK/NACK và consumer group.

### 26.1. Test đúng transport và broker policy

Unit test handler không thể xác minh topic ACL, producer identity, consumer-group permissions, DLQ retention, replay dashboard hay shared topic fan-out. Cần test triển khai trên môi trường kiểm thử được cấp quyền, gồm broker, DB connection pool và output storage, với hai tenant fixture không chứa dữ liệu thật.

### 26.2. Test schema evolution

Khi version message từ v1 sang v2, test consumer cũ chặn unknown mandatory fields và mới hiểu đúng tenant/action binding. Một version chuyển **tenant** từ header sang payload không được mở cửa chọn tenant có lợi cho caller. Schema registry compatibility là yêu cầu riêng, không thay runtime AuthZ.

### 26.3. Test delivery order và policy changes

Đưa v9 trước v8, revoke role khi job đang chờ, revoke job ngay sau PDP Permit nhưng trước commit, thay tenant resource sau metadata read. Assert conditional write/version fence và audit outcome không tạo commit trái quyền.

## 27. Bài tập thực hành: sự cố ghi nhầm tenant qua queue

Một billing API có code:

~~~ts
// SAI: Không xác minh actor/tenant với job record.
queue.on("ApproveInvoice", async message => {
  const db = dbPool.forTenant(message.tenantId);
  await db.invoices.update(
    message.invoiceId,
    { status: "approved" }
  );
});
~~~

Dữ liệu thử:

~~~text
T-ALPHA:
  Actor U-17: invoice:approve ở P-10
  I-101: T-ALPHA, P-10, pending
T-BETA:
  Actor U-70: invoice:approve ở P-90
  I-201: T-BETA, P-90, pending

Message 1:
  messageId=M-901
  tenantId=T-ALPHA
  originActorId=U-17
  invoiceId=I-101

Message 2 (tampered):
  messageId=M-901
  tenantId=T-BETA
  originActorId=U-17
  invoiceId=I-201
~~~

### 27.1. Câu hỏi

1. Tại sao tenantId trong message không là tenant đã xác minh?
2. Điều gì xảy ra khi worker có DB credential global nhưng không có domain PEP?
3. Nếu Message 2 có chữ ký do một service nội bộ tạo, chữ ký đã chứng minh U-17 có quyền I-201 chưa?
4. Thiết kế một trusted job record để so với message envelope.
5. Phân biệt **origin actor**, **producer workload** và **consumer workload** trong audit.
6. Viết submission authorization cho ApproveInvoice ở API; nêu check khác ở consumer.
7. Hãy sửa pseudo-code theo **verify message → resolve resource tenant → PDP → conditional update**.
8. Làm sao chống double approve khi broker deliver M-901 hai lần?
9. Nếu role U-17 bị revoke sau enqueue, cần chính sách freshness/lease gì?
10. Nếu worker dùng DB connection từ tenant A khi xử lý B, test nào phát hiện?
11. Khi message B bị Deny, DLQ/retry và audit cần ghi gì mà không lộ data B cho tenant A?
12. Nếu event InvoiceApproved kích hoạt email, làm sao xác minh recipient và tenant?
13. Phân biệt JobSubmitted, DomainCommitted và OutboundWebhookDelivered.
14. Đề xuất 10 negative tests kiểm cross-tenant, forged headers, policy outage và replay.
15. Với tenant offboarding, làm gì với queue, DLQ, export result và audit retention?

### 27.2. Gợi ý giải đáp

**1.** Message payload do producer điều khiển; phải đối chiếu nguồn trusted, job record, tenant membership và resource tenant. Một string tenantId không là permission.

**2.** Worker có thể UPDATE I-201 dù actor U-17 không thuộc T-BETA, dẫn tới BOLA/cross-tenant authorization bypass. **Broker internal** không khiến business policy tự được áp.

**3.** Không. Chữ ký chứng minh envelope chưa đổi sau khi người có khóa ký tạo, nhưng producer có thể đã được cho ký request không hợp lệ. Business authorization bắt buộc ở trước enqueue và tại execution theo contract.

**4.** Job có ID/message ID/tenant/resource/action/actor/producer/status/version/expiry/grant/policy reference được tạo sau submit AuthN/AuthZ, bị giới hạn sửa và consumer validate.

**5.** Actor U-17 là human yêu cầu; W-API publish; W-WORKER execute. Audit không ghi W-WORKER thành người duyệt thay U-17.

**6.** Submit gate kiểm invoice:approve, project, status, amount, SoD và verified tenant. Consumer gate kiểm provenance, actor/grant/workload, resource scope, current versions, freshness và Deny.

**7.** Consumer dùng verified job/tenant, load invoice trong tenant, gọi PDP, điều kiện UPDATE tenant/status/version, insert processed marker/outbox cùng transaction; xử lý Deny và outages riêng.

**8.** Unique idempotency theo tenant/messageId/operationId, transaction và audit dedup; không tin delivery count là exactly-once.

**9.** Thường reauthorize lúc execute; nếu dùng approved authorization snapshot, phải có scope/expiry/revocation rõ. Không tự giữ Permit chỉ vì token/enqueue cũ.

**10.** Concurrent worker tests với A và B, RLS transaction-local context, kiểm row tenant trước/sau và không có cross-tenant audit/output.

**11.** Terminal blocked hoặc quarantine cho mismatch, không retry vô hạn; audit claimed vs verified tenant có field access và no side effect. DLQ viewer chỉ được quyền trong scope.

**12.** Resolve verified tenant subscription/recipient tại notification service, không dùng raw recipientEmail ngoài quyền; egress webhook/attachment có policy.

**13.** JobSubmitted chỉ ghi intent; DomainCommitted là thay đổi DB đã commit; WebhookDelivered cần provider/destination outcome riêng.

**14.** Test fake tenant, forged actor, resource mismatch, wrong topic, missing job record, stale grant, PDP down, duplicate, DLQ replay, connection pool bleed, output leak.

**15.** Chặn pending jobs không hợp lệ, dọn queue/export theo retention, bảo toàn audit/legal hold, kiểm migration/suspension state, không tự chạy bằng global worker.

## 28. Lộ trình triển khai trong một hệ thống hiện có

1. **Lập inventory:** Mọi producer, topics, consumer groups, scheduled jobs, webhook, DLQ/replay, sinks.
2. **Dựng threat model:** Cross-tenant read/write, confused deputy, privilege escalation, replay, data leakage.
3. **Chuẩn hóa tenant context:** Claimed vs verified, actor/workload, action/resource, correlation/version.
4. **Đặt AuthN/AuthZ ở submit:** Không có quyền thì không enqueue command có side effect.
5. **Tạo trusted job/outbox source:** Không cho client chèn record command tùy ý.
6. **Áp consumer PEP:** Xác minh broker/job binding rồi PDP resource/tenant/action.
7. **Siết DB:** Composite tenant keys, scoped queries, conditional writes/RLS khi phù hợp.
8. **Thêm idempotency và outbox:** Transaction consistency, dedup và event ordering.
9. **Bảo vệ các downstream sinks:** Notification/export/file/search/webhook/CDC.
10. **Siết broker:** Producer/consumer/replay/inspect ACL, secret storage, private DLQ và retention.
11. **Áp version/freshness:** Role/delegation/resource/policy/tenant lifecycle, latency revoke.
12. **Viết tests với hai tenant:** Direct publish, wrong topic, forged payload, race, retries, output leaks.
13. **Triển khai canary/shadow telemetry:** Không dùng shadow Permit để mở quyền.
14. **Theo dõi outcome:** Latency PDP, broker lag, blocked messages, DLQ, audit gaps và data drift.
15. **Kiểm review và vận hành:** Action mới, topic mới, subscriber mới đều có owner/policy/tests.

### 28.1. Rollout không có allow-all

Khi chuyển consumer cũ sang default deny, một số jobs hợp lệ có thể bị chặn vì thiếu provenance. Cần **bổ sung trusted context và Permit có scope**, không thêm wildcard **allowAnyTenant=true** để chạy lại job.

### 28.2. Không chỉ sửa một consumer

Một consumer được sửa nhưng retry worker, admin redrive hoặc import script vẫn gọi raw repository thì bypass còn đó. Inventory cần map **mọi đường tới side effect** và bảo vệ ở domain operation/DB layer phù hợp.

### 28.3. Production incident response

Nếu phát hiện một command đã ghi cross-tenant, bảo toàn message/job/audit/transaction evidence, dừng offending consumer hoặc chặn producer trong phạm vi quyền được giao, đánh giá dữ liệu thực bị thay, reconcile domain state, kiểm DLQ/replay và vá bằng negative regression test. Không sửa audit event cũ thành “Deny” để che transaction đã commit.

## 29. Checklist triển khai Message tenant context

- [ ] Định nghĩa rõ claimedTenantId, verifiedTenantId, resourceTenantId và execution tenant.
- [ ] Không coi tenantId/header/partitionKey/topicName do producer khai là permission.
- [ ] Subject, action, resource, context là đầu vào của authorization.
- [ ] Phân biệt human origin actor, effective subject, producer và consumer workloads.
- [ ] AuthN và tenant membership được xác minh trước khi enqueue user command.
- [ ] Mọi command có canonical action và resource type được policy quản lý.
- [ ] Producer/topic ACL least privilege, không broad wildcard không cần.
- [ ] Broker authn/topic ACL không thay business PEP ở consumer.
- [ ] Có trusted job record/outbox binding hoặc envelope attestation đáng tin.
- [ ] Schema validation và message type/version/size allowlist được áp.
- [ ] Nếu body/header/topic/authoritative tenant không khớp thì reject/quarantine.
- [ ] Không default sang tenant gần nhất, tenant của worker hoặc wildcard ALL.
- [ ] Consumer tạo immutable per-message verified context, không dùng biến global mutable.
- [ ] Mọi resource lookup được scope tenant đã xác minh, không lộ metadata ngoài quyền.
- [ ] Worker verify workload execute permission và actor/grant business permission.
- [ ] Authorization tại submit và execute theo workflow/freshness contract.
- [ ] Policy Deny/NotApplicable/Indeterminate không fail open.
- [ ] PolicyVersion, membershipVersion, delegationVersion và resourceVersion có freshness contract.
- [ ] Job revoke/expire/suspend/tenant offboarding được xử lý tại execution.
- [ ] SoD xét real human actors, không tính workload là approver thứ hai.
- [ ] SQL composite tenant keys, JOIN, conditional update và FK được thiết kế đúng.
- [ ] RLS/DB role least privilege, transaction-local tenant context và pool tests.
- [ ] Không có raw repository bypass ở worker, replay tools hoặc admin scripts.
- [ ] Batch/partial/atomic semantics có per-item authorization.
- [ ] Idempotency dùng tenant + operation/action binding và request digest.
- [ ] Processed marker, domain write và outbox commit nguyên tử khi cùng DB.
- [ ] Side effect ngoài DB có idempotent provider key, reconciliation và audit outcome.
- [ ] Retry budget/classification rõ; cross-tenant Deny không được retry vô hạn.
- [ ] DLQ/inspect/replay/purge có AuthN, scoped RBAC và audit riêng.
- [ ] Replay dùng cùng validation/PDP/PEP, không khôi phục grant cũ.
- [ ] Shared topics, per-tenant topics, partitioning đều có tenant binding tại consumer.
- [ ] Event sourcing/projections có aggregateVersion và không ghi đè bằng old events.
- [ ] CDC, analytics, subscriptions và fan-out có data minimization + access rules.
- [ ] Notification/webhook destination xác minh tenant và recipient phù hợp.
- [ ] Output file/report/export có ownership, tenant, download policy và TTL riêng.
- [ ] Không log raw JWT, token, password, signed URL hoặc full PII payload.
- [ ] Audit ghi actor/workload, tenant, messageId, action/resource, decision và real outcome.
- [ ] Monitoring broker lag, DLQ, policy drift, replay anomalies, tenant mismatch và audit gaps.
- [ ] Negative tests luôn kiểm DB/queue/output sau Deny.
- [ ] Kiểm thử hai tenant đồng thời, producer spoof, DLQ replay và revoke races.
- [ ] Policy/topic/consumer changes có review, ownership, canary và rollback plan.

## Ghi nhớ

**Message tenant context là ranh giới bảo mật xuyên hệ thống bất đồng bộ, không phải trường tenantId trong JSON.** Một request đã AuthN tại HTTP có thể mất actor provenance khi qua broker; một tenantId được publish, partition hoặc ký cũng không tự chứng minh caller có quyền. Consumer phải kiểm **producer/job source, verified tenant, origin actor/delegation, workload identity, action, resource tenant và policy/attribute freshness**, rồi chặn khi không có Permit hợp lệ.

Cần bảo đảm hai thời điểm quyền **submit** và **execute**, tenant-scoped database/RLS, conditional transaction, idempotency/outbox, DLQ/replay có giới hạn, output/notification/CDC không lộ tenant khác, và audit phân biệt **submitted, delivered, evaluated, committed**. **Tiêu chí cuối cùng:** Một message bị giả mạo, replay hoặc đổi tenant **không thể làm consumer đọc, ghi hoặc phát dữ liệu ngoài phạm vi được cấp**, kể cả khi có service account nội bộ, queue retry, stale cache hoặc công cụ vận hành hỗ trợ redrive.
