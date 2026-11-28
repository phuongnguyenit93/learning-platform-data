# Replay authorization: kiểm soát quyền khi phát lại message và event

Một hệ thống SaaS xử lý hóa đơn theo tenant. Lúc 09:00, Lan có quyền duyệt hóa đơn `INV-42` ở tenant `T1`, thực hiện thao tác duyệt thành công và hệ thống phát event `invoice.approved`. Một tuần sau, đội vận hành cần phát lại các event để xây dựng lại bảng báo cáo. Trong tuần đó, role của Lan đã bị thu hồi, quy tắc phân quyền thay đổi và hóa đơn có thể đã được hoàn tiền. **Phát lại event cũ có cần Lan còn quyền duyệt ở thời điểm hiện tại không?** Có thể cho replay gửi lại email, tạo lệnh chuyển tiền hoặc cập nhật trạng thái nghiệp vụ lần thứ hai không?

Đây là bài toán **Replay authorization**: xác định **ai được yêu cầu**, **ai được thực thi**, **event/tenant/tài nguyên nào được đọc và phát lại**, **đích xử lý nào được phép nhận dữ liệu**, và **consumer được tạo loại side effect nào**. Replay không được dùng làm đường vòng để vượt quyền truy cập hiện tại, hồi sinh một grant đã thu hồi hoặc thực hiện lại hành động nhạy cảm từ một sự kiện lịch sử.

Trong bài, **replay** nghĩa là chủ động xử lý lại một hoặc nhiều message/event đã tồn tại: từ event store, retained topic, dead-letter queue (DLQ), archive hoặc một bản ghi trước đây. Điều này khác với **retry tự động** một delivery thất bại, dù hai luồng có chung rủi ro trùng lặp và mất ranh giới quyền.

Bài **Replay authorization** thuộc chương **Message và event** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta sử dụng mô hình **subject – action – resource – context**, kết hợp RBAC, ABAC, quyền theo đối tượng và tenant, thực thi ở server, quản lý policy, audit và kiểm thử truy cập để hiểu replay an toàn từ góc nhìn authorization.

> **Nguyên tắc:** Event quá khứ có thể là **bằng chứng của điều đã xảy ra**; nó không phải **access token** hoặc permission vĩnh viễn. Mọi thao tác đọc archive, lên lịch replay, publish lại, xử lý tại consumer và gây side effect cần một **quyết định phân quyền ở ranh giới thích hợp**. Với việc tái dựng projection, không được nhầm lẫn việc **xác nhận hành vi lịch sử từng hợp lệ** với việc **cấp quyền mới để thực hiện lại lệnh nghiệp vụ**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **event replay**, **message retry**, **DLQ redrive**, **projection rebuild** và **business command re-execution**.
2. Nhận diện các chủ thể trong luồng replay: **original actor**, producer service, replay requester, reviewer, replay executor, consumer service và represented principal.
3. Thiết kế permission cho `events:replay-request`, `events:replay-approve`, `events:read-history`, `events:publish-to-target` và các operation thực tế của consumer.
4. Xác định ranh giới theo tenant, event type, stream, resource, sequence/time range, destination, purpose và data classification.
5. Phân biệt **bằng chứng authorization của sự kiện gốc** với **quyền hiện hành của người replay/consumer**, xử lý policy đổi, grant revoked, retention và điều kiện dữ liệu hiện tại.
6. Áp dụng PEP/PDP/PIP, integrity, idempotency, transaction, authorization fence, audit và kiểm thử để chống replay trái quyền và side effect lặp.

## 2. Event, message, retry và replay không giống nhau

Một message có thể mang **lệnh** muốn thực hiện một hành động hoặc **sự kiện** mô tả một việc đã xảy ra. Sự khác biệt ngữ nghĩa này ảnh hưởng trực tiếp đến authorization khi phát lại.

| Loại | Ý nghĩa | Ví dụ | Hệ quả khi xử lý lại |
| --- | --- | --- | --- |
| **Command** | Yêu cầu thực hiện thao tác | `ApproveInvoice(INV-42)` | Phải đánh giá quyền/điều kiện tại lần **thực thi**; không mặc định được chạy lại |
| **Domain event** | Sự kiện nghiệp vụ đã commit | `InvoiceApproved(INV-42)` | Có thể dựng lại trạng thái đọc/lịch sử; không tự phát sinh approve lần nữa |
| **Integration event** | Thông tin gửi hệ thống khác | `InvoiceApprovedForAccounting` | Consumer phải biết side effect nào có thể lặp |
| **Delivery retry** | Broker/consumer nhận lại message do lỗi tạm thời | Retry cùng event ID | Có thể lặp nhiều lần; phải idempotent và giữ authorization context |
| **Manual replay** | Operator phát lại một khoảng lịch sử | Replay 100 event của T1 | Cần quyền **yêu cầu và thực thi replay** riêng |
| **DLQ redrive** | Đưa message thất bại từ DLQ về consumer | Redrive các lỗi parser | Cần kiểm tra nguồn, đích, policy và nguy cơ message độc hại |
| **Projection rebuild** | Đọc các event lịch sử để tạo lại read model | Dựng bảng tổng hợp invoice | Không được gửi lại email/chuyển tiền nếu không có lý do và quyền riêng |

### 2.1. Vì sao retry tự động cũng liên quan authorization?

Broker thường hỗ trợ **at-least-once delivery**: một message có thể được gửi nhiều lần sau timeout, consumer crash hoặc retry. Một số hệ thống cung cấp các đảm bảo về xử lý giao dịch trong phạm vi nhất định, nhưng **không nên suy ra “exactly once mọi side effect bên ngoài”**. Nếu handler gửi email rồi crash trước khi ghi trạng thái đã xử lý, email có thể bị gửi lần thứ hai.

Retry không phải cớ để bỏ qua policy. Nếu một command được enqueue khi user có quyền rồi xử lý sau khi role đã bị thu hồi, consumer cần áp **hợp đồng thời điểm authorization** đã định: đánh giá lại lúc xử lý, hoặc dùng execution grant/lease có scope, expiry và revocation rõ.

### 2.2. Event là fact, không phải instruction mở quyền

```json
{
  "eventId": "evt_00042",
  "eventType": "invoice.approved.v1",
  "tenantId": "T1",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "occurredAt": "2026-11-20T02:00:00Z",
  "originalActorId": "usr_lan",
  "payload": {
    "invoiceId": "INV-42",
    "approvedAt": "2026-11-20T02:00:00Z"
  }
}
```

Trường `originalActorId` có thể giúp truy vết Lan đã thực hiện thao tác gì; nó **không chứng minh** consumer đang chạy hôm nay được mang quyền của Lan. `tenantId` do event mang theo cũng **không phải bằng chứng** event thật sự thuộc T1 nếu nguồn không có tính toàn vẹn hoặc hệ thống không xác minh event envelope.

### 2.3. Replay lịch sử để dựng projection khác chạy lại command

```text
Lịch sử hợp lệ:
  t0: InvoiceApproved(INV-42) được ghi như một fact.
  t1: Lan bị thu hồi role; invoice đổi trạng thái.
  t2: Accounting projection bị mất và cần rebuild.

Đúng với projection rebuild:
  Xác minh event gốc và quyền đọc lịch sử của replay executor.
  Áp fact lên một read model có tenant scope.
  Không gọi API approve invoice lần nữa.

Sai:
  Chuyển InvoiceApproved thành ApproveInvoice hiện tại,
  gắn actorId=Lan và coi như Lan vẫn có quyền,
  rồi thực hiện lại thanh toán/email/đổi trạng thái.
```

**Fact lịch sử vẫn có thể được dùng để tái tạo projection** dù Lan không còn role hôm nay, nếu nguồn sự kiện được tin cậy, retention cho phép và replay operation được cấp quyền. Việc thu hồi role ở `t1` không tự làm sự kiện hợp lệ ở `t0` biến mất. Nhưng nếu consumer định tạo **side effect mới**, bắt buộc có policy hiện hành dành cho side effect đó.

## 3. Những chủ thể và ranh giới tin cậy trong một replay

Một luồng đầy đủ thường có ít nhất năm vai trò phân biệt:

| Chủ thể | Ví dụ | Quyền cần kiểm tra |
| --- | --- | --- |
| **Original actor** | Lan đã duyệt invoice ở t0 | Bằng chứng authorization lịch sử của action gốc |
| **Producer** | Invoice service phát event có integrity | Có quyền phát event type này cho tenant/resource tương ứng |
| **Replay requester** | Bình (on-call) xin rebuild | Có `events:replay-request` trong phạm vi tenant/type/range |
| **Replay approver** | An phê duyệt công việc nhạy cảm | Có `events:replay-approve`, SoD với requester theo policy |
| **Replay executor** | Worker với service identity `replay-worker` | Có quyền đọc nguồn và ghi **đúng destination** được duyệt |
| **Consumer** | Analytics projection builder | Có permission xử lý event type/tenant và chỉ ghi projection |

Không gộp các vai trò vào một biến `userId`. Worker có credential đọc nhiều event store không được tự biến thành quyền nghiệp vụ của khách hàng. Đội hỗ trợ có quyền mở replay dashboard cũng không tự được xem payload chứa dữ liệu nhạy cảm của mọi tenant.

### 3.1. Authenticated subject và represented subject

Nếu Bình bấm “Replay từ sequence 100 đến 200” trên admin UI, **actor của yêu cầu** là Bình. Nếu replay service chạy bằng service account `replay-worker`, **actor thực thi** là worker. Event có thể mang `originalActorId=Lan` — đây là **chủ thể của sự kiện gốc**, không phải actor đang request hoặc execute.

Audit nên có đủ các trường như:

```text
replayRequestedBy = usr_binh
replayApprovedBy  = usr_an
replayExecutedBy  = svc_replay_worker
originalActorId   = usr_lan
tenantId          = T1
eventId           = evt_00042
```

Ghi `updatedBy=Lan` cho side effect mới ở t2 là sai về attribution nếu Lan không hề thao tác ở t2. Với projection chỉ tái dựng trạng thái lịch sử, metadata có thể ghi original actor trong dữ liệu projection và **ghi rõ replay origin** ở audit vận hành.

### 3.2. PEP, PDP, PIP và PAP ở đâu?

```mermaid
flowchart TD
    A[Operator yêu cầu replay] --> B[PEP: kiểm tra requester/action/scope]
    B --> C[PDP: policy replay, approval, SoD]
    D[PAP: policy version, action/type/destination allowlist] --> C
    E[PIP: actor, tenant, ticket, resource, grants] --> C
    C -->|DENY/lỗi| X[Chặn, audit không enqueue]
    C -->|PERMIT| J[Replay job có scope/expiry/version]
    J --> W[Executor xác thực service identity]
    W --> Q[PEP: kiểm tra job và quyền đọc event]
    Q -->|DENY/lỗi| X
    Q -->|PERMIT| V[Verify event integrity/tenant/type/range]
    V --> K[Consumer PEP: authorize destination/effect]
    K -->|DENY| X
    K -->|PERMIT| P[Projection/side effect có kiểm soát và idempotency]
    P --> L[Audit kết quả thực]
```

**Tối thiểu có hai thời điểm kiểm tra:** khi **lên lịch replay** và khi **worker thực sự thực thi**. Nếu một replay job tồn tại trong hàng đợi nhiều giờ, token của Bình, ticket, quyền của worker hoặc policy có thể đã đổi. Không để một dấu `approved=true` chưa được xác minh lưu trong payload queue trở thành giấy phép vĩnh viễn.

## 4. Mô hình authorization cho việc yêu cầu replay

Một replay job cần được xem như **một resource đặc quyền** có scope rõ:

```text
ReplayJob {
  id:                 "rpl_001"
  tenantId:           "T1"
  sourceStream:       "invoice-events"
  allowedEventTypes:  ["invoice.approved.v1"]
  fromSequence:       1000
  toSequenceExclusive: 1200
  destination:        "analytics-invoice-projection"
  mode:               "REBUILD_PROJECTION"
  requestedBy:        "usr_binh"
  approvedBy:         "usr_an"
  notBefore:          2026-11-28T02:00:00Z
  expiresAt:          2026-11-28T03:00:00Z
  maxEvents:          200
  policyVersion:      "replay-v4"
}
```

**Thiết kế an toàn:** lựa chọn tenant, nguồn, loại event, khoảng sequence/time, destination và mode phải được **xác minh ở server**. Client có thể gửi yêu cầu, nhưng không được tự tuyên bố `approvedBy`, `policyVersion`, `isPlatformAdmin` hoặc `forceReplay=true`.

### 4.1. Các permission cần tách riêng

| Permission | Ý nghĩa | Không tự cấp quyền |
| --- | --- | --- |
| `events:replay-request` | Tạo yêu cầu replay có giới hạn | Tự phê duyệt hoặc chạy mọi job |
| `events:replay-approve` | Phê duyệt replay theo policy | Tự động có quyền đọc tất cả payload |
| `events:read-history` | Đọc lịch sử event đúng tenant/type/range | Tạo business side effect |
| `events:replay-execute` | Worker có quyền chạy job đang active | Nới tenant/range/destination |
| `events:publish-to-target` | Phát bản dữ liệu tới destination được phép | Publish tùy ý sang topic khác |
| `projection:rebuild` | Ghi lại projection trong scope | Gọi `payment:transfer` hoặc `invoice:approve` |
| `events:replay-cancel` | Dừng/revoke replay job | Xóa log audit hoặc event gốc |

Đừng dùng một role `event_admin` hay `replay:any` làm phép bypass toàn hệ thống. RBAC cho phép xác định người có thể xin/duyệt; ABAC và object/tenant constraints hạn chế từng job.

### 4.2. Scope theo tenant, loại, khoảng, đích và mode

Một người có `events:replay-request` ở `T1` không tự được replay event của `T2`. Quyền đọc event type `invoice.approved` không đồng nghĩa quyền đọc `user.password-reset` hoặc `billing.payout-changed`. Và destination `analytics-invoice-projection` không đồng nghĩa được publish tới `payment-command-topic`.

Với kho dữ liệu dùng chung, **source offset/sequence không phải tenant scope**. Một khoảng [1000,1200) có thể chứa cả T1 và T2; executor phải áp **per-event tenant filter** từ metadata có integrity, không chỉ chọn range mà tin mọi message trong đó thuộc T1.

### 4.3. Cấp quyền cho replay không phải cấp quyền xem payload

Một nhân viên vận hành có thể được phép **khởi chạy replay theo template đã được duyệt** mà không được mở nội dung PII của event. Dashboard nên hiển thị metadata tối thiểu: tenant alias, event count, status, policy/ticket, phạm vi thời gian. Quyền xem payload thô cần `events:read-history` cộng chính sách field/data classification, không nên được suy ra từ `events:replay-request`.

### 4.4. Mode replay phải tường minh

| Mode | Mục tiêu | Quy tắc side effect |
| --- | --- | --- |
| `REBUILD_PROJECTION` | Xây lại read model từ event đã commit | **Không** gửi email/chuyển tiền/gọi command |
| `REDELIVER_INTEGRATION` | Phát lại event cho downstream đã đăng ký | Chỉ đích/consumer allowlist; side effect phải được policy cho phép |
| `RETRY_FAILED_COMMAND` | Xử lý lại một lệnh từng thất bại | **Đánh giá authorization lúc xử lý** hoặc lease hợp lệ; không coi là replay fact |
| `DRY_RUN` | Mô phỏng và ước tính tác động | Không có side effect; hạn chế payload và logging |

Đổi từ `DRY_RUN` sang `REDELIVER_INTEGRATION` hoặc thay destination phải được xem như **thay đổi phạm vi quyền**, không phải sửa một option không liên quan bảo mật.

## 5. Lịch sử quyền gốc và quyền hiện hành khi replay

Đây là chỗ dễ nhầm nhất:

**Câu hỏi A:** Event `InvoiceApproved` thực sự phản ánh một hành động hợp lệ tại `occurredAt`?  
**Câu hỏi B:** Request replay hiện tại có quyền đọc, chuyển dữ liệu và tạo side effect nào?

Hai câu hỏi **không nhất thiết có cùng câu trả lời và không thể dùng một kết quả thay thế nhau**.

### 5.1. Bằng chứng lịch sử được bảo toàn

Khi invoice service duyệt một giao dịch ở t0, **PEP tại thời điểm duyệt** phải kiểm tra quyền Lan, tenant, invoice status, SoD, limit/MFA… rồi commit state và event theo cơ chế transaction/outbox. Lịch sử có thể chứa **policy version/decision ID** để audit.

```text
t0: PEP kiểm tra original action -> PERMIT.
    Transaction commit invoice.approved; event outbox được ghi bền vững.

t1: Role approver của Lan bị thu hồi.

t2: Replay job rebuild projection đọc InvoiceApproved.
    Không cần giả vờ Lan vẫn được quyền approve ở t2.
    Phải xác minh event là fact lịch sử có integrity
    và replay worker được phép đọc/ghi projection hôm nay.
```

Nếu audit lịch sử cho thấy event gốc không được phép hoặc không xác thực được nguồn, không nên âm thầm coi nó hợp lệ. Cần **quarantine/incident review**, không sửa lịch sử bằng việc tự gắn lại `PERMIT` hôm nay.

### 5.2. Không dùng event quá khứ như một access token

Các trường `originalActorId`, `originalRoles`, `authorizationDecision=PERMIT`, `approved=true` có thể là **metadata lịch sử** nếu được tạo bởi nguồn đáng tin cậy. Chúng **không cấp quyền tương lai** cho worker, consumer hay original actor.

```ts
// SAI: gắn quyền hiện hành theo actor lịch sử để gọi lại command.
await approveInvoice({
  actorId: event.originalActorId,
  invoiceId: event.resourceId,
  isAuthorized: event.metadata.originalDecision === "PERMIT",
});

// Ý tưởng đúng với projection rebuild:
await projectionReducer.applyVerifiedHistoricalFact({
  event,
  replayJobId: verifiedJob.id,
  destination: verifiedJob.destination,
});
```

Với reducer, cần kiểm soát việc ghi **đúng projection** và idempotency. Với command/side effect mới, cần authorization độc lập tại điểm thực thi.

### 5.3. Nếu chính sách đổi giữa t0 và t2?

| Tình huống | Cách hiểu đúng |
| --- | --- |
| Role Lan ở t0 hợp lệ, t2 bị revoke | **Không** xóa sự thật lịch sử; replay projection vẫn có thể hợp lệ |
| T2 worker không còn `events:replay-execute` | **DENY** replay tại t2 dù job được lên lịch ở t1 |
| Policy mới cấm phát lại PII vào analytics | **DENY** hoặc mask/filter theo policy hiện hành |
| T2 invoice đã refunded | Không gửi lại `ApproveInvoice`; reducer đọc fact theo thứ tự và semantics của event stream |
| Event gốc là payload giả/không có integrity | Quarantine, không tin `originalActorId`/`approved` |
| T2 muốn phát lại email xác nhận | Phải có permission/mode/dedup và kiểm soát thông báo riêng |
| Dữ liệu thuộc diện xóa/hạn chế lưu giữ | Tuân thủ retention/redaction/erasure policy; replay không hồi sinh dữ liệu đã xóa |

**Không có quy tắc đơn giản “luôn dùng policy ở thời điểm event” hoặc “luôn dùng policy mới” cho mọi mục đích.** Tái dựng sự thật đã commit, cấp quyền truy cập lịch sử, chuyển dữ liệu giữa hệ thống và tạo side effect mới là các thao tác khác nhau, với chính sách và tính nhất quán khác nhau.

### 5.4. Original authorization evidence khác replay authorization decision

```text
Original event provenance:
  originalActorId, originalAction, sourceService
  occurredAt, eventId, originalAuthzDecisionRef
  originalPolicyVersion, signature/integrity/provenance

Replay decision hôm nay:
  requester, approver, executor, consumer
  requestedTenant/stream/type/range/destination/mode
  currentPolicyVersion, currentGrant/approval/expiry
  currentDataHandlingRules, sideEffectPolicy
```

Một request replay được cấp quyền có thể **không tiết lộ được toàn bộ event payload** vì chính sách field/retention hiện hành. Ngược lại, một event được lưu hợp lệ trong quá khứ không cho phép một operator bất kỳ tạo replay job.

## 6. Threat model: replay có thể vượt quyền bằng những đường nào?

| Đường tấn công/lỗi | Hệ quả | Phòng vệ |
| --- | --- | --- |
| Operator T1 xin replay topic chứa cả T2 | Rò dữ liệu cross-tenant | Scope tenant khi chọn event và khi consume |
| Sửa `tenantId` trong envelope không có integrity | Consumer ghi nhầm tenant | Provenance và tenant/resource lookup đáng tin |
| Client gửi `approved=true` trong job payload | Bỏ qua phê duyệt | Tải grant/job từ store server có thẩm quyền |
| Replay `InvoiceApproved` tới payment command handler | Chi trả/duyệt lần hai | Mode/destination allowlist và không map fact thành command |
| Re-enqueue từ DLQ tới bất kỳ topic | Vượt giới hạn topic ACL | Source/destination PEP + service identity |
| Replay event thuộc người đã rời tenant | Dùng lại role lịch sử như role hiện tại | Tách original actor khỏi current executor |
| Event chứa PII cũ đã bị redact ở projection | Khôi phục dữ liệu nhạy cảm | Retention/redaction/erasure và field policy hiện hành |
| Replay với actor/service credential quá mạnh | Confused deputy | Scope-specific IAM, PEP tại consumer và service |
| Consumer không idempotent | Gửi email, tính phí, gọi webhook lặp | Dedupe, transactional side-effect guard, audit |
| Tạo job trước revoke rồi worker chạy sau revoke | Dùng approval cũ | Revalidate/epoch/expiry tại execution |
| Replay vô hạn/không giới hạn số event | DoS, chi phí, data exfiltration | Max events/time/rate/quota, approval và monitoring |
| Dùng lại `eventId` qua hai tenant | Dedupe nhầm, mất sự kiện hoặc rò state | Identity key theo event namespace/tenant/consumer/effect |

Một điểm đặc biệt: **event replay có thể tạo rủi ro cả khi payload không bị sửa**. Ví dụ một fact cũ được gửi tới **consumer mới** có quyền tạo payout, hoặc event gốc bị xử lý dưới **policy mới rộng hơn**, đều có thể làm phát sinh tác động ngoài ý định của lần commit đầu.

## 7. Mô hình dữ liệu cho event store và replay job

Một thiết kế đáng tin cậy thường tách **event gốc**, **yêu cầu replay**, **authorization/approval**, **tiến độ thực thi** và **kết quả từng consumer**. Trộn tất cả vào một payload do client gửi làm tăng nguy cơ thay đổi scope mà không qua kiểm tra.

### 7.1. Schema PostgreSQL minh họa

```sql
-- Event history do producer/outbox đáng tin ghi, không nhận raw
-- event từ người dùng qua một API replay request.
CREATE TABLE event_history (
  event_id VARCHAR(96) PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  source_stream VARCHAR(96) NOT NULL,
  sequence_no BIGINT NOT NULL,
  event_type VARCHAR(96) NOT NULL,
  resource_type VARCHAR(48) NOT NULL,
  resource_id VARCHAR(96) NOT NULL,
  original_actor_id VARCHAR(96),
  occurred_at TIMESTAMPTZ NOT NULL,
  payload JSONB,
  payload_digest VARCHAR(128) NOT NULL,
  original_policy_version VARCHAR(96),
  retention_state VARCHAR(20) NOT NULL,
  UNIQUE (source_stream, sequence_no),
  CHECK (sequence_no >= 0),
  CHECK (retention_state IN ('AVAILABLE', 'REDACTED', 'PURGED')),
  CHECK ((retention_state = 'AVAILABLE' AND payload IS NOT NULL)
         OR retention_state = 'REDACTED'
         OR (retention_state = 'PURGED' AND payload IS NULL))
);

CREATE TABLE replay_jobs (
  job_id VARCHAR(96) PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  source_stream VARCHAR(96) NOT NULL,
  event_type VARCHAR(96) NOT NULL,
  from_sequence BIGINT NOT NULL,
  to_sequence_exclusive BIGINT NOT NULL,
  destination VARCHAR(96) NOT NULL,
  mode VARCHAR(32) NOT NULL,
  requested_by VARCHAR(96) NOT NULL,
  approved_by VARCHAR(96),
  reason_ref VARCHAR(96) NOT NULL,
  state VARCHAR(20) NOT NULL,
  not_before TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  max_events BIGINT NOT NULL,
  policy_version VARCHAR(96) NOT NULL,
  job_version BIGINT NOT NULL DEFAULT 1,
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (mode IN ('REBUILD_PROJECTION',
                  'REDELIVER_INTEGRATION', 'DRY_RUN')),
  CHECK (state IN ('PENDING', 'APPROVED',
                  'RUNNING', 'COMPLETED', 'REVOKED', 'FAILED')),
  CHECK (from_sequence >= 0 AND
         to_sequence_exclusive > from_sequence),
  CHECK (max_events > 0),
  CHECK (not_before < expires_at),
  CHECK (job_version > 0),
  CHECK (approved_by IS NULL OR approved_by <> requested_by)
);

CREATE TABLE replay_effect_ledger (
  consumer_id VARCHAR(96) NOT NULL,
  projection_generation VARCHAR(96) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  event_id VARCHAR(96) NOT NULL,
  effect_kind VARCHAR(64) NOT NULL,
  completed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (
    consumer_id, projection_generation, tenant_id, event_id, effect_kind
  )
);
```

**Schema chỉ minh họa.** `payload` có thể là `NULL` sau khi xóa dữ liệu; khi `REDACTED`, nó có thể chứa phiên bản đã lọc hoặc không còn payload. Việc giữ lại digest/metadata cũng phải tuân thủ retention policy. Một `CHECK` trên một row không chứng minh `approved_by` thật sự có quyền duyệt, approval còn hiệu lực, original event integrity đúng, event thuộc đúng tenant hoặc source/destination cho phép. Cũng không bảo đảm mọi sequence nằm trong `event_history`. Các điều này cần PDP/PIP và transaction/service có ranh giới rõ.

Trường `projection_generation` cho phép một rebuild mới cố ý tái áp từng fact vào **một projection generation mới**. Không nên dùng một `eventId` đơn lẻ làm dedupe key toàn hệ thống: cùng một event có thể được tiêu thụ hợp lệ bởi nhiều consumer khác nhau, trong khi một consumer không được thực thi trùng một side effect cùng generation.

### 7.2. Vì sao phải có retention state?

Event chứa dữ liệu cá nhân có thể bị redacted hoặc purged theo vòng đời dữ liệu và chính sách pháp lý. Replay phải tuân thủ trạng thái đó:

- `AVAILABLE`: có thể đọc nếu current authorization/data policy cho phép.
- `REDACTED`: chỉ dùng nội dung đã redacted hoặc projection-safe, không khôi phục payload gốc từ bản backup trái policy.
- `PURGED`: không còn được tiêu thụ payload; nếu cần audit, có thể giữ metadata được phép theo quy định.

Một event lịch sử hợp lệ ở t0 không tự cấp quyền **khôi phục PII đã bị xóa** ở t2. Đây là điểm khác giữa bảo toàn sự thật lịch sử và việc bảo vệ dữ liệu hiện hành.

### 7.3. Truy vấn event để replay phải giới hạn tenant ngay tại nguồn

```sql
SELECT event_id, tenant_id, source_stream, sequence_no,
       event_type, resource_type, resource_id,
       occurred_at, original_actor_id, payload,
       payload_digest, retention_state
FROM event_history
WHERE tenant_id = :verified_job_tenant_id
  AND source_stream = :verified_job_source_stream
  AND event_type = :verified_job_event_type
  AND sequence_no >= :verified_from_sequence
  AND sequence_no < :verified_to_sequence_exclusive
  AND retention_state = 'AVAILABLE'
ORDER BY sequence_no ASC;
```

Tất cả tham số có tiền tố `verified_` được lấy từ **replay job đã được server xác minh**, không phải body/header của worker hay message. Với kho lưu nhiều tenant trong một stream, bộ lọc tenant ở nguồn là cần thiết; khi consumer nhận từng event vẫn phải **xác minh lại envelope** để chống sai mapping, dữ liệu nhiễm bẩn hoặc lỗi query.

Lưu ý: `LIMIT 200` không tự chứng minh job chỉ xử lý 200 event nếu chạy nhiều trang hoặc retry. Phải theo dõi **tổng số event được xử lý theo job**, giới hạn sequence, kích thước payload, quota, thời gian và các hệ quả của phân trang.

### 7.4. Phê duyệt và chuyển trạng thái phải nguyên tử

Ví dụ chuyển một job từ `PENDING` sang `APPROVED` với optimistic concurrency:

```sql
UPDATE replay_jobs
SET state = 'APPROVED',
    approved_by = :verified_approver_id,
    job_version = job_version + 1
WHERE job_id = :job_id
  AND state = 'PENDING'
  AND job_version = :expected_job_version
  AND requested_by <> :verified_approver_id;
```

**Phải kiểm tra số hàng cập nhật** và ghi audit/outbox bền vững theo contract. Lệnh SQL chỉ bảo vệ một số điều kiện dữ liệu: quyền `events:replay-approve` của approver, ticket, SoD theo tổ chức và phạm vi job phải được kiểm tra bằng policy trong một biên nhất quán phù hợp.

Khi cancel/revoke job, tăng `job_version` và đảm bảo worker không tiếp tục tạo side effect trái quyết định thu hồi. Dùng state hoặc version **tại điểm thực thi**, không chỉ lúc job được enqueue.

## 8. TypeScript: PDP cho yêu cầu và phê duyệt replay

Ví dụ sau áp dụng một policy khá chặt: người dùng chỉ request replay **đúng tenant mình quản trị**, đúng stream/type, với giới hạn 200 event, trong 60 phút; mode là rebuild projection. Người duyệt phải khác người yêu cầu và có permission duyệt riêng. Đây là policy **minh họa**, không phải giới hạn chuẩn của mọi hệ thống.

### 8.1. Các kiểu dữ liệu tin cậy

```ts
type ReplayMode =
  | "REBUILD_PROJECTION"
  | "REDELIVER_INTEGRATION"
  | "DRY_RUN";

type StreamName = "invoice-events" | "identity-events";
type EventType = "invoice.approved.v1" | "member.role-changed.v1";
type Destination =
  | "analytics-invoice-projection"
  | "security-audit-projection"
  | "external-accounting";

type VerifiedPrincipal = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  activeTenantIds: readonly string[];
  mfaVerifiedAtMs: number | null;
  replayPermissions: readonly (
    "events:replay-request" | "events:replay-approve"
  )[];
}>;

type ReplayProposal = Readonly<{
  tenantId: string;
  sourceStream: StreamName;
  eventType: EventType;
  fromSequence: number;
  toSequenceExclusive: number;
  destination: Destination;
  mode: ReplayMode;
  notBeforeMs: number;
  expiresAtMs: number;
  reasonRef: string;
}>;

type ReplayPolicy = Readonly<{
  version: string;
  maxEventsPerJob: number;
  maxLifetimeMs: number;
  supportedInvoiceDestination: Destination;
  allowExternalRedelivery: boolean;
}>;

type Decision =
  | { effect: "PERMIT"; policyVersion: string }
  | { effect: "DENY"; reason: string };

function hasRecentMfa(
  principal: VerifiedPrincipal,
  nowMs: number,
): boolean {
  const at = principal.mfaVerifiedAtMs;
  return at !== null && Number.isFinite(at) &&
    Number.isFinite(nowMs) && at <= nowMs &&
    nowMs - at <= 5 * 60_000;
}
```

Các đối tượng `VerifiedPrincipal` và `ReplayPolicy` phải được tạo bởi IAM/PIP/PAP đã được xác minh. Request body **không được tự khai** `replayPermissions`, trạng thái MFA hoặc version policy; các TypeScript type không thay runtime validation.

### 8.2. Tách kiểm tra phạm vi khỏi kiểm tra quyền requester

```ts
function validateReplayScope(
  proposed: ReplayProposal,
  policy: ReplayPolicy,
  nowMs: number,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!Number.isFinite(nowMs)) return deny("INVALID_SERVER_TIME");
  if (!policy.version ||
      !Number.isSafeInteger(policy.maxEventsPerJob) ||
      policy.maxEventsPerJob < 1 ||
      !Number.isFinite(policy.maxLifetimeMs) ||
      policy.maxLifetimeMs <= 0) {
    return deny("INVALID_REPLAY_POLICY");
  }
  if (!Number.isSafeInteger(proposed.fromSequence) ||
      !Number.isSafeInteger(proposed.toSequenceExclusive) ||
      proposed.fromSequence < 0 ||
      proposed.toSequenceExclusive <= proposed.fromSequence) {
    return deny("INVALID_EVENT_RANGE");
  }
  const count = proposed.toSequenceExclusive - proposed.fromSequence;
  if (count > policy.maxEventsPerJob) {
    return deny("REPLAY_RANGE_TOO_LARGE");
  }
  if (!Number.isFinite(proposed.notBeforeMs) ||
      !Number.isFinite(proposed.expiresAtMs) ||
      proposed.expiresAtMs <= nowMs ||
      proposed.notBeforeMs >= proposed.expiresAtMs ||
      proposed.expiresAtMs - proposed.notBeforeMs >
        policy.maxLifetimeMs) {
    return deny("INVALID_REPLAY_DURATION");
  }
  if (!proposed.reasonRef.trim()) {
    return deny("REPLAY_REASON_REQUIRED");
  }

  // Allowlist cố định; không để client tự chọn một arbitrary topic.
  if (proposed.sourceStream !== "invoice-events" ||
      proposed.eventType !== "invoice.approved.v1" ||
      proposed.destination !== policy.supportedInvoiceDestination) {
    return deny("EVENT_TYPE_OR_DESTINATION_FORBIDDEN");
  }
  if (proposed.mode !== "REBUILD_PROJECTION") {
    return deny("MODE_REQUIRES_DIFFERENT_POLICY");
  }
  return { effect: "PERMIT", policyVersion: policy.version };
}

function authorizeReplayRequest(
  actor: VerifiedPrincipal | null,
  proposed: ReplayProposal,
  policy: ReplayPolicy,
  nowMs: number,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!actor?.authenticated || !actor.active) {
    return deny("INVALID_REQUESTER");
  }
  if (!actor.replayPermissions.includes("events:replay-request")) {
    return deny("REPLAY_REQUEST_PERMISSION_MISSING");
  }
  if (!actor.activeTenantIds.includes(proposed.tenantId)) {
    return deny("TENANT_NOT_AUTHORIZED");
  }
  if (!hasRecentMfa(actor, nowMs)) return deny("FRESH_MFA_REQUIRED");
  return validateReplayScope(proposed, policy, nowMs);
}
```

**Giới hạn quan trọng:** Phép trừ sequence dùng để **giới hạn khoảng tối đa**; nó không chứng minh số event thật bằng khoảng sequence vì stream có thể thưa. Production cần kiểm soát tổng số event/quota và chi phí bằng cách khác. `reasonRef` không tự chứng minh ticket còn mở hay được duyệt; PIP phải xác minh ticket và approver trước khi phát hành job. Ví dụ chấp nhận `notBeforeMs` đã qua nếu `expiresAtMs` chưa qua; **job chỉ được chạy sau khi đã phê duyệt**, và executor kiểm tra `notBefore <= now < expiresAt` lần nữa.

### 8.3. Phê duyệt khác việc request

```ts
type ReplayJobReview = Readonly<{
  jobId: string;
  tenantId: string;
  requestedBy: string;
  state: "PENDING" | "APPROVED" | "RUNNING" |
         "COMPLETED" | "REVOKED" | "FAILED";
  proposal: ReplayProposal;
  expectedJobVersion: number;
}>;

function authorizeReplayApproval(
  reviewer: VerifiedPrincipal | null,
  job: ReplayJobReview,
  policy: ReplayPolicy,
  nowMs: number,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!reviewer?.authenticated || !reviewer.active ||
      !reviewer.replayPermissions.includes("events:replay-approve")) {
    return deny("APPROVER_PERMISSION_MISSING");
  }
  if (reviewer.id === job.requestedBy) {
    return deny("SELF_APPROVAL_FORBIDDEN");
  }
  if (!reviewer.activeTenantIds.includes(job.tenantId) ||
      job.proposal.tenantId !== job.tenantId) {
    return deny("APPROVER_TENANT_MISMATCH");
  }
  if (!hasRecentMfa(reviewer, nowMs) ||
      job.state !== "PENDING" ||
      !Number.isSafeInteger(job.expectedJobVersion) ||
      job.expectedJobVersion < 1) {
    return deny("STALE_OR_INVALID_APPROVAL");
  }
  // Tái kiểm tra phạm vi hiện hành bằng validator thuần.
  // Không gán giả quyền replay-request cho người phê duyệt.
  const scope = validateReplayScope(job.proposal, policy, nowMs);
  if (scope.effect !== "PERMIT") {
    return deny("REPLAY_SCOPE_NO_LONGER_ALLOWED");
  }
  return { effect: "PERMIT", policyVersion: policy.version };
}
```

**Chú ý về mô hình:** `validateReplayScope()` là kiểm tra **phạm vi thuần**, không cấp quyền cho người gọi. `authorizeReplayRequest()` kiểm tra quyền requester, còn `authorizeReplayApproval()` kiểm tra quyền reviewer và SoD độc lập. Ngay cả khi reviewer được duyệt, service vẫn phải đối chiếu ticket, policy/current membership, quota và version trong transaction.

### 8.4. Kiểm thử nhanh request/approval

```ts
const nowMs = Date.parse("2026-11-28T02:00:00Z");
const operator: VerifiedPrincipal = {
  id: "usr_binh", authenticated: true, active: true,
  activeTenantIds: ["T1"],
  mfaVerifiedAtMs: nowMs - 30_000,
  replayPermissions: ["events:replay-request"],
};
const replayPolicy: ReplayPolicy = {
  version: "replay-v4",
  maxEventsPerJob: 200,
  maxLifetimeMs: 60 * 60_000,
  supportedInvoiceDestination: "analytics-invoice-projection",
  allowExternalRedelivery: false,
};
const proposal: ReplayProposal = {
  tenantId: "T1",
  sourceStream: "invoice-events",
  eventType: "invoice.approved.v1",
  fromSequence: 1000,
  toSequenceExclusive: 1100,
  destination: "analytics-invoice-projection",
  mode: "REBUILD_PROJECTION",
  notBeforeMs: nowMs,
  expiresAtMs: nowMs + 30 * 60_000,
  reasonRef: "OPS-204",
};

authorizeReplayRequest(operator, proposal, replayPolicy, nowMs);
// PERMIT: có quyền request, tenant đúng, range/mode/duration hợp lệ.

authorizeReplayRequest(
  operator, { ...proposal, tenantId: "T2" }, replayPolicy, nowMs
);
// DENY: TENANT_NOT_AUTHORIZED.

authorizeReplayRequest(
  operator, { ...proposal, toSequenceExclusive: 1400 },
  replayPolicy, nowMs
);
// DENY: REPLAY_RANGE_TOO_LARGE.

authorizeReplayRequest(
  operator, { ...proposal, mode: "REDELIVER_INTEGRATION" },
  replayPolicy, nowMs
);
// DENY: MODE_REQUIRES_DIFFERENT_POLICY.
```

**Không hiểu `PERMIT` ở đây là job đã chạy.** Nó chỉ cho phép tạo **yêu cầu**; approval, execution và consumer effect đều cần kiểm tra và audit ở các điểm tiếp theo.

## 9. PEP tại replay worker: revalidate từng job và từng event

Sau khi job được phê duyệt, broker có thể gửi message mang `jobId` tới worker. **Không tin** một object `ReplayJob` được nhúng nguyên trong queue nếu nó có thể bị chỉnh sửa, lỗi thời hoặc dùng lại sau revoke. Worker phải tải phiên bản authoritative, xác minh actor/service identity và **lấy lại permission trước khi đọc hay publish event**.

### 9.1. Định nghĩa execution context

```ts
type ReplayExecutor = Readonly<{
  serviceId: string;
  authenticated: boolean;
  active: boolean;
  permittedTenants: readonly string[];
  permittedDestinations: readonly Destination[];
  permissions: readonly (
    "events:replay-execute" |
    "events:read-history" |
    "projection:rebuild"
  )[];
}>;

type CurrentReplayJob = Readonly<{
  id: string;
  proposal: ReplayProposal;
  requestedBy: string;
  approvedBy: string | null;
  state: "PENDING" | "APPROVED" | "RUNNING" |
         "COMPLETED" | "REVOKED" | "FAILED";
  version: number;
  currentPolicyVersion: string;
  maxEvents: number;
}>;

type VerifiedEventEnvelope = Readonly<{
  eventId: string;
  tenantId: string;
  sourceStream: StreamName;
  sequenceNo: number;
  eventType: EventType;
  resourceId: string;
  retentionState: "AVAILABLE" | "REDACTED" | "PURGED";
  integrityVerified: boolean;
  // Hệ thống xác minh event payload theo schema/version riêng,
  // không tin đây là một command hoặc token do original actor phát.
}>;

type ReplayExecutionContext = Readonly<{
  nowMs: number;
  policyVersion: string;
  approvalValidNow: boolean;
  dataAccessAllowedNow: boolean;
  consumerCanBuildProjectionNow: boolean;
  jobExecutionFenceValid: boolean;
}>;
```

### 9.2. Quyết định trước khi consumer nhận payload

```ts
function authorizeReplayEventExecution(
  executor: ReplayExecutor | null,
  job: CurrentReplayJob | null,
  event: VerifiedEventEnvelope | null,
  context: ReplayExecutionContext,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!executor?.authenticated || !executor.active ||
      !executor.permissions.includes("events:replay-execute") ||
      !executor.permissions.includes("events:read-history")) {
    return deny("EXECUTOR_NOT_AUTHORIZED");
  }
  if (!job || !event ||
      job.state !== "RUNNING" ||
      !Number.isSafeInteger(job.version) ||
      job.version < 1) {
    return deny("JOB_OR_EVENT_NOT_CURRENT");
  }
  const req = job.proposal;
  if (!executor.permittedTenants.includes(req.tenantId) ||
      !executor.permittedDestinations.includes(req.destination)) {
    return deny("EXECUTOR_SCOPE_MISMATCH");
  }
  if (!job.approvedBy || job.approvedBy === job.requestedBy ||
      !context.approvalValidNow ||
      !context.jobExecutionFenceValid) {
    return deny("APPROVAL_OR_EXECUTION_FENCE_INVALID");
  }
  if (!Number.isFinite(context.nowMs) ||
      context.nowMs < req.notBeforeMs ||
      context.nowMs >= req.expiresAtMs) {
    return deny("REPLAY_JOB_EXPIRED_OR_NOT_STARTED");
  }
  if (!context.policyVersion ||
      job.currentPolicyVersion !== context.policyVersion) {
    return deny("POLICY_VERSION_NOT_CURRENT");
  }
  if (!event.integrityVerified ||
      event.retentionState !== "AVAILABLE" ||
      !event.eventId || !event.resourceId) {
    return deny("UNVERIFIED_OR_RESTRICTED_EVENT");
  }
  if (event.tenantId !== req.tenantId ||
      event.sourceStream !== req.sourceStream ||
      event.eventType !== req.eventType ||
      !Number.isSafeInteger(event.sequenceNo) ||
      event.sequenceNo < req.fromSequence ||
      event.sequenceNo >= req.toSequenceExclusive) {
    return deny("EVENT_OUTSIDE_REPLAY_SCOPE");
  }
  if (req.mode !== "REBUILD_PROJECTION" ||
      !executor.permissions.includes("projection:rebuild") ||
      !context.dataAccessAllowedNow ||
      !context.consumerCanBuildProjectionNow) {
    return deny("MODE_OR_CONSUMER_PERMISSION_MISSING");
  }
  if (!Number.isSafeInteger(job.maxEvents) || job.maxEvents < 1) {
    return deny("INVALID_EXECUTION_QUOTA");
  }
  return { effect: "PERMIT", policyVersion: context.policyVersion };
}
```

Hàm này **không** dùng `event.originalActorId` để xác minh quyền của executor. Nó kiểm tra replay job và event **đúng scope**, phê duyệt hiện hành, thời gian, permission của worker và consumer, tình trạng dữ liệu cùng policy version. Đầu vào `approvalValidNow`, `integrityVerified` hoặc `dataAccessAllowedNow` phải **được tính bởi hệ thống có thẩm quyền** từ store/metadata có bảo đảm; không nhận boolean đó từ message hoặc request body rồi coi là tin cậy.

**Giới hạn:** `maxEvents` mới được kiểm tra về định dạng. Bộ đếm tổng job/quota/rate phải được thực thi **ở tầng job scheduler/DB với concurrency control**, không chỉ kiểm tra từng event độc lập. Với event payload lớn hoặc gây tốn tài nguyên, cần hạn chế cả dung lượng, tốc độ, thời gian và fan-out.

### 9.3. Worker pseudocode: queue chỉ mang tham chiếu

```ts
// Pseudocode, không chạy độc lập: các repository/IAM/PDP cần triển khai.
async function consumeReplayQueueMessage(message: {
  jobId: string;
  expectedJobVersion: number;
}) {
  const executor = await workloadIdentity.currentVerifiedService();
  const job = await replayJobs.loadCurrent(message.jobId);
  if (!job) return rejectAndAudit("UNKNOWN_REPLAY_JOB");

  // Kiểm tra ngay cả trước khi đọc archive.
  await replayJobs.claimWithAuthorizationFence({
    jobId: job.id,
    expectedVersion: message.expectedJobVersion,
    serviceId: executor.serviceId,
  });
  const runningJob = await replayJobs.loadCurrent(job.id);

  const events = eventStore.iterateVerifiedRange({
    tenantId: runningJob.proposal.tenantId,
    sourceStream: runningJob.proposal.sourceStream,
    from: runningJob.proposal.fromSequence,
    toExclusive: runningJob.proposal.toSequenceExclusive,
  });

  for await (const event of events) {
    const currentJob = await replayJobs.loadCurrent(runningJob.id);
    const currentContext = await replayPolicy.currentFor({
      executor, job: currentJob, event, nowMs: Date.now(),
    });
    const decision = authorizeReplayEventExecution(
      executor, currentJob, event, currentContext
    );
    if (decision.effect !== "PERMIT") {
      await audit.recordReplayDenial(currentJob?.id, event.eventId, decision);
      throw new Error("REPLAY_AUTHORIZATION_DENIED");
    }

    await projectionConsumer.applyIdempotently({
      event,
      tenantId: currentJob!.proposal.tenantId,
      destination: currentJob!.proposal.destination,
      replayJobId: currentJob!.id,
      expectedJobVersion: currentJob!.version,
    });
    await replayJobs.countOneProcessedWithinQuota(currentJob!.id);
  }
}
```

**Điểm cần thực thi thực sự:** `claimWithAuthorizationFence()` phải xác thực quyền worker trước khi chuyển job sang `RUNNING`; việc `loadCurrent()`/`currentFor()` không được dùng bản cache lỗi thời khi policy yêu cầu thu hồi nhanh. `countOneProcessedWithinQuota()` **sau** apply chỉ mang tính minh họa luồng; production phải **reserve quota có điều kiện trước side effect hoặc gộp quota+effect trong transaction** để không vượt giới hạn khi worker chạy đồng thời/crash. Với outbox gửi ra bên ngoài, job version/revocation fence phải được áp theo consistency contract khi dispatch.

### 9.4. Không dùng service credential làm business permission

Worker thường có quyền kỹ thuật đọc log của nhiều tenant. Quyền ấy cần giới hạn bằng **service IAM**, nhưng **không** phải quyền nghiệp vụ cho replay mọi tenant và mọi event. PEP ở consumer vẫn kiểm tra:

- Destination của job có thực sự nhận loại event này không?
- Consumer identity có quyền ghi vào projection/topic đích không?
- Event có thuộc tenant và classification cho phép không?
- Consumer có đang ở chế độ replay-safe không?
- Có side effect cấm như email, payout, role assignment, reset MFA hoặc event mới gây vòng lặp không?

Với message relay sang service khác, giữ provenance và authz decision reference theo chuẩn nội bộ có integrity; không tin header `X-Tenant-Id` hay `isAdmin=true` tự khai trong message.

## 10. Idempotency và side effect: replay không được nhân đôi nghiệp vụ

**Replay authorization và idempotency liên quan chặt chẽ nhưng không thay thế nhau**. Một job được cấp quyền có thể vẫn gây hại nếu consumer lặp side effect, còn consumer idempotent không có nghĩa mọi người được phép phát event cho nó.

### 10.1. Tách side-effect class

| Hành động consumer | Ví dụ | Mặc định replay an toàn |
| --- | --- | --- |
| **Projection update** | Tính tổng invoice của T1 | Có thể thực hiện trong generation/scope được duyệt |
| **Audit projection** | Rebuild lịch sử hiển thị | Cần quyền đọc dữ liệu audit, không lộ PII trái policy |
| **Notification** | Gửi email “Invoice approved” | Không gửi lại mặc định; cần policy riêng và dedupe |
| **Payment/payout** | Tạo chuyển khoản | **DENY** trong projection replay; yêu cầu command và authorization mới |
| **Role/security change** | Gán role, reset MFA | **DENY** trong event replay; workflow quyền riêng |
| **Publish downstream** | Đẩy event tới hệ thống kế toán | Chỉ mode/destination allowlist, consumer effect idempotent |
| **External webhook** | Gọi hệ thống bên ngoài | Phải xét hợp đồng, idempotency key và authorization riêng |

Một event `invoice.approved.v1` **không được chuyển thành** `invoice:approve` mới chỉ vì có chữ `approved`. Rebuild projection chỉ áp **state transition lịch sử lên read model**, không tác động lại aggregate write model.

### 10.2. Deduplication key phải định nghĩa theo consumer/effect

```text
Event identity:  (sourceStream, eventId)   // hoặc định danh tin cậy tương đương
Consumer:        analytics-invoice-projection
Generation:      rebuild-20261128-001
Effect:          projection-write

Idempotency key =
    consumerId + generation + tenantId + eventId + effectKind
```

Nếu rebuild lại từ đầu, **generation mới** cho phép áp lại fact lên **bảng projection mới/cô lập**. Ngược lại, với gửi email hoặc chuyển tiền, thường phải dedupe theo **business operation/effect identity xuyên các lần replay**, không tạo generation mới để vô tình cho phép gửi/chi tiền lại.

### 10.3. Transactional apply cho projection

```sql
BEGIN;

-- Câu lệnh này là một phần của transaction đã xác minh:
--   job còn quyền, chưa revoke, quota còn và event đúng scope.
INSERT INTO replay_effect_ledger (
  consumer_id, projection_generation, tenant_id,
  event_id, effect_kind
)
VALUES (
  :verified_consumer_id, :verified_generation,
  :verified_event_tenant, :verified_event_id, 'projection-write'
)
ON CONFLICT DO NOTHING
RETURNING event_id;

-- Nếu INSERT trả 1 row: áp reducer có điều kiện vào
-- projection của đúng tenant/generation trong CÙNG transaction.
-- Nếu INSERT trả 0 row: hiệu ứng đã được ghi trước đó,
-- không áp lại reducer lần thứ hai.

-- UPDATE invoice_projection
-- SET ... WHERE tenant_id=:verified_event_tenant AND generation=:gen;

COMMIT;
```

**Đây là mô hình transaction**, không phải một batch SQL tự chạy đầy đủ: ứng dụng phải kiểm tra kết quả `INSERT RETURNING` và chỉ gọi reducer khi insert mới. Nếu reducer thất bại, transaction phải rollback cả ledger. Không được ghi ledger thành công rồi chạy reducer ở transaction khác mà vẫn giả định atomic.

### 10.4. External side effect cần outbox/idempotency riêng

Email, webhook hoặc API thanh toán nằm **ngoài** transaction của database. Ghi `processed_event=true` rồi gọi hệ thống ngoài có thể crash giữa hai bước. Dùng **transactional outbox** để tạo một operation có idempotency key ổn định, worker dispatch có retry và downstream thực thi idempotency nếu hỗ trợ. Khi không có khả năng dedupe ở hệ thống ngoài, phải thiết kế reconciliation/approval, không quảng cáo “exactly once” toàn hệ thống.

Với payout, đừng dùng replay projector để gọi thanh toán. Nếu cần bù trừ hay thực thi lại giao dịch thất bại, hãy tạo **command nghiệp vụ mới** với policy authorization, reason/approval, hạn mức, SoD, trạng thái resource hiện hành và idempotency key theo business operation.

### 10.5. Ordering và snapshot version

Một projection stateful có thể đòi xử lý event theo **thứ tự sequence của aggregate/partition**, nhất là khi `InvoiceCreated`, `InvoiceApproved` và `InvoiceRefunded` xuất hiện nối tiếp. Replay song song không kiểm soát thứ tự có thể dựng sai state dù mọi event đều đúng quyền.

Không đồng nhất sequence theo từng stream với sequence toàn hệ thống hoặc theo từng tenant nếu kiến trúc không đảm bảo. Chọn partition/order key, snapshot boundary và cơ chế dedupe/reducer deterministic phù hợp. Khi thay đổi schema event, consumer phải biết version và migration rule, không bỏ qua authorization vì parser lỗi.

**Phạm vi event type phải khớp mục tiêu projection:** replay riêng `invoice.approved.v1` có thể phù hợp để thống kê các sự kiện duyệt, nhưng **không đủ** để dựng lại trạng thái hiện hành của một invoice nếu còn `invoice.created`, `invoice.refunded` hoặc các loại event khác. Khi rebuild state đầy đủ, cần một template được phê duyệt bao gồm mọi event type cần thiết và giữ thứ tự xử lý; không tự mở rộng allowlist bằng cách bỏ qua kiểm tra authorization.

## 11. Chứng thực nguồn event, bảo toàn tenant và chính sách dữ liệu

Một event broker nhận được **không mặc nhiên đáng tin**: nó có thể bị producer lỗi ghi sai tenant, được chuyển từ môi trường staging, bị sửa trên đường tích hợp, hoặc được publish bằng một service credential bị lộ. Replay làm các lỗi ấy lặp lại trên nhiều consumer.

### 11.1. Producer authorization

Khi ghi event lần đầu:

1. Producer cần một **service identity được xác thực** với broker/event store.
2. Service chỉ được publish **đúng event type/topic/tenant** theo policy. Không dùng một service key có quyền publish mọi event business nếu không cần.
3. Producer phải ghi event sau khi action nghiệp vụ đã **được authorize và commit** theo transaction/outbox hoặc cơ chế nhất quán tương ứng.
4. Event envelope cần có id/type/version/tenant/resource/occurredAt/trace/correlation và integrity/provenance phù hợp.
5. Payload phải tuân theo schema, data classification và nguyên tắc tối thiểu hóa dữ liệu; không nhúng access token, password hay credential gốc.

**Producer authn/authz và original user authorization là hai kiểm tra khác nhau**. Một invoice service có quyền phát `invoice.approved` không có nghĩa nó được phép duyệt hóa đơn thay cho bất kỳ user nào nếu không thực thi policy action nghiệp vụ.

### 11.2. Event provenance/integrity được kiểm tra thế nào?

Tùy kiến trúc, bằng chứng có thể đến từ **event store được bảo vệ theo quyền ghi**, transaction log/outbox bền vững, chữ ký/HMAC ở ranh giới tích hợp, schema registry và provenance metadata được gắn bởi server. Một `payload_digest` chỉ phát hiện thay đổi **khi digest kỳ vọng cũng được bảo vệ khỏi bị sửa**; hash cùng một payload tự khai không chứng minh ai là producer.

Các bước xác minh hợp lý:

- Event tồn tại ở **trusted source**, event ID/sequence không bị mạo danh hoặc xung đột.
- Producer/service identity được phép phát đúng type tại thời điểm gốc theo hợp đồng.
- Envelope tenant/resource được xác minh từ nguồn đáng tin, không chỉ từ nội dung JSON do một client gửi.
- Event type/version được schema validator hiểu, payload hợp lệ và không chứa bất thường vượt kích thước.
- Nếu sử dụng chữ ký, verifier tin issuer/key đã được cấu hình, bảo vệ rotation và không tự nhận khóa từ event.
- Dữ liệu redacted/purged không được đọc lại từ một archive không thuộc retention policy hiện hành.

Một event thiếu integrity không được đi thẳng tới consumer privileged. Có thể đưa nó vào vùng **quarantine**, ghi reason và yêu cầu điều tra; không tự cho phép vì bản ghi xuất hiện trong DLQ.

### 11.3. Cross-tenant isolation ở cả nguồn và đích

Một số hệ thống có topic dùng chung cho hàng nghìn tenant. Nếu job `T1` được duyệt, không được replay mọi event trong cùng partition. Cần:

```text
Job.tenantId = T1
Event.tenantId (verified) = T1
Destination.tenantId/partition = T1
Consumer authorization for T1 = PERMIT

Nếu bất kỳ thành phần nào không khớp:
  DENY, không publish và không ghi projection.
```

Đối với dữ liệu dẫn xuất, bảo đảm `projection_rows.tenant_id` hoặc partition key đến từ **verified job/event tenant**, không dùng `payload.tenantId` mà attacker có thể sửa. Với join giữa events và resources, phải kiểm soát đúng object/tenant và quan hệ hiện hành theo mục đích xử lý.

### 11.4. Field-level authorization và PII trong replay

Một người được phép replay event metadata không tự được xem mọi field:

| Trường | Ví dụ | Quy tắc |
| --- | --- | --- |
| Public-safe metadata | Event type, sequence, status | Có thể hiển thị theo scope dashboard |
| Tenant-confidential | Invoice amount, customer name | Chỉ reader/consumer được cấp data classification tương ứng |
| Sensitive field | Bank details, identification number | Mask/redact hoặc chặn theo data policy |
| Credential/secret | API key, password reset token | Không đưa vào event; nếu đã lộ phải xử lý sự cố |
| Audit-only | Original policy decision reference | Chỉ người có quyền audit phù hợp |

**Payload filtering** phải diễn ra trước khi xuất sang destination có phạm vi đọc rộng hơn. Không gửi raw event chứa PII tới analytics rồi dựa vào frontend analytics ẩn cột. Nếu consumer cần một field đã bị xóa, replay phải **thất bại có kiểm soát hoặc dùng thiết kế dữ liệu không còn cần field đó**, không tìm lại bản gốc trái retention.

### 11.5. Schema evolution và event type confusion

Event `invoice.approved.v1` và `invoice.approved.v2` có thể khác cấu trúc hoặc ý nghĩa. Consumer không nên đoán version bằng một property không tin cậy rồi gọi handler nguy hiểm. Một bộ chuyển đổi version phải:

- Được phép xử lý đúng type/version theo allowlist.
- Xác minh payload schema và kiểm soát field.
- Không biến event fact thành command.
- Không vô tình lấy field `tenantId` mới để override tenant đã xác minh.
- Có test với unknown version, missing field, duplicate event IDs và payload cỡ lớn.

Unknown type/schema → **không xử lý privileged side effect**; ghi lỗi/quarantine theo policy.

## 12. Vòng đời replay, thu hồi và kiểm soát tính nhất quán

### 12.1. Trạng thái job và sự khác biệt với authorization

```mermaid
stateDiagram-v2
  [*] --> PENDING: requester tạo
  PENDING --> APPROVED: reviewer độc lập chấp thuận
  PENDING --> REVOKED: hủy/từ chối
  APPROVED --> RUNNING: worker claim và tái xác minh
  APPROVED --> REVOKED: revoke hoặc hết hạn
  RUNNING --> COMPLETED: xử lý hết phạm vi
  RUNNING --> FAILED: lỗi/permission không còn
  RUNNING --> REVOKED: cancel/revoke
  FAILED --> PENDING: yêu cầu mới theo policy
  COMPLETED --> [*]
  REVOKED --> [*]
```

Đây là **mô hình trạng thái minh họa**, không có nghĩa một job `RUNNING` tự giữ quyền vô hạn. Mỗi batch/event/dispatch phải kiểm tra trạng thái và authorization ở độ tươi phù hợp; `expiresAt` vẫn áp cho job dù broker đang bận.

### 12.2. Ai được revoke và khi nào?

Một policy có thể cho người yêu cầu dừng job của mình, reviewer từ chối trước khi chạy, tenant admin thu hồi theo tenant và platform security khẩn cấp vô hiệu hóa một template. Tất cả thao tác `events:replay-cancel/revoke` cần kiểm tra quyền và audit:

- **Không tự đổi scope** khi một job đã được phê duyệt. Đổi tenant/type/range/destination/mode → cần yêu cầu mới hoặc reapproval.
- **Không hồi sinh job REVOKED** bằng cách sửa expiry hoặc đẩy lại queue message.
- **Không giả định cancel làm rollback side effect đã commit**. Với projection rebuild có thể xóa generation chưa publish; với email/webhook đã gửi thì không thể “unsend”.
- **Không xóa audit trail** chỉ để job trông như chưa từng chạy.

### 12.3. Revocation trong lúc worker xử lý: TOCTOU

```text
t1: Worker tải job ACTIVE/RUNNING và nhận PERMIT.
t2: Security admin revoke job, role worker hoặc permission destination.
t3: Worker còn giữ snapshot cũ và ghi projection/dispatch event.

Nếu hợp đồng nói revoke có hiệu lực trước t3,
commit ở t3 không được dựa trên PERMIT cũ.
```

Các lớp bảo vệ:

1. **Job version/authorization fence**: cập nhật trạng thái tăng version, worker kiểm tra trước commit.
2. **Transaction/lock hoặc compare-and-set**: chỉ ghi side effect khi điều kiện job/tenant/destination vẫn đúng tại điểm sử dụng.
3. **Grant/role/policy epoch**: bắt thay đổi quyền worker hoặc scope phụ thuộc.
4. **Lease ngắn và được quản lý**: worker có quyền thực thi đúng scope trong một khoảng ngắn; lease cần revocation contract rõ.
5. **Outbox dispatch gate**: nếu việc gửi ra ngoài chưa xảy ra, kiểm tra lại khi dispatcher lấy outbox.

Không có một biến `if (job.state==="RUNNING")` ở đầu function nào đủ bảo vệ toàn bộ quá trình nhiều phút. **Lựa chọn consistency** phụ thuộc rủi ro: rebuild projection nội bộ có thể chịu độ trễ ngắn hơn payout/email; không được tuyên bố “thu hồi ngay” khi kiến trúc chỉ polling mỗi giờ.

### 12.4. Quota và rate limiting là một phần của replay authorization

Một user có quyền replay một event không tự được replay **một triệu lần**. Policy có thể đặt:

| Giới hạn | Ví dụ minh họa | Tại sao |
| --- | --- | --- |
| Max range/event count | Tối đa 200 event/job | Ngăn đọc dữ liệu quá rộng/DoS |
| Time window | Job hết hạn sau 60 phút | Không giữ grant vô thời hạn |
| Concurrent jobs | Một job active/tenant/type | Giảm race và lỗi ordering |
| Destination quota | Chỉ một analytics projection | Ngăn fan-out/exfiltration |
| Max payload bytes | 1 MiB/event theo schema | Tránh message khổng lồ |
| Rate | 50 events/giây minh họa | Giới hạn tải downstream |
| Data classification | Cấm restricted vào analytics | Giới hạn rò dữ liệu |

Các số chỉ là ví dụ; mức thực phải dựa trên kiến trúc và rủi ro. Quota phải được enforce bằng transaction/atomic counter hoặc cơ chế đồng thời đáng tin, **không chỉ tăng biến cục bộ sau khi đã xử lý**. Với retry sau crash, cần phân biệt **attempt count**, **unique events processed** và **effects committed**.

### 12.5. Cache và quyết định lỗi thời

Một cached `PERMIT` cho `T1/invoice-events → analytics` không được tái sử dụng cho:

- Tenant T2, nguồn hoặc event type khác.
- Destination `external-accounting`.
- Mode `REDELIVER_INTEGRATION` thay cho `REBUILD_PROJECTION`.
- Job version cũ sau khi scope đổi hoặc revoke.
- Consumer/service identity mới chưa có permission.
- Event classification/policy version mới cần mask dữ liệu.

Decision cache nên phản ánh `executorId, jobId/version, tenant, type, mode, destination, event metadata/classification, policy/grant epochs, expiresAt` và có invalidation đáp ứng hợp đồng. Nếu PIP/PDP lỗi hoặc cache không chứng minh trạng thái hiện hành, **fail closed** đối với side effect nhạy cảm.

### 12.6. Dry-run và môi trường staging không tự an toàn

Một nút “Dry run” phải **thực sự không xuất side effect**. Không chỉ đặt `dryRun=true` ở UI rồi cho consumer production chạy bình thường. Nên dùng handler/pipeline dry-run tách biệt, không cấp credential ghi ra payment/notification, không publish tới destination production và kiểm tra mode tại PEP/consumer.

Event production chép sang staging có thể chứa dữ liệu thật; replay phục vụ test vẫn cần tenant/data access policy, redaction và môi trường cô lập. Một service token staging không nên được chấp nhận để publish vào broker production.

## 13. Audit replay: ai đã làm gì, với dữ liệu và hệ quả nào?

### 13.1. Audit không được làm mờ original actor và replay actor

Một event audit minh họa:

```json
{
  "event": "messaging.replay_event_decision",
  "requestId": "req_910",
  "replayJobId": "rpl_001",
  "requestedBy": "usr_binh",
  "approvedBy": "usr_an",
  "executedByService": "svc_replay_worker",
  "originalActorId": "usr_lan",
  "tenantId": "T1",
  "sourceStream": "invoice-events",
  "sourceEventId": "evt_00042",
  "sourceSequence": 1050,
  "eventType": "invoice.approved.v1",
  "destination": "analytics-invoice-projection",
  "mode": "REBUILD_PROJECTION",
  "originalEventOccurredAt": "2026-11-20T02:00:00Z",
  "replayEvaluatedAt": "2026-11-28T02:01:00Z",
  "policyVersion": "replay-v4",
  "decision": "PERMIT",
  "enforcement": "PROJECTION_WRITE_COMMITTED",
  "effectKey": "analytics:T1:rebuild-001:evt_00042"
}
```

**Không nên ghi raw event payload chứa PII/secret, session cookie, access token, signing key hay dữ liệu ngân hàng**. Nếu cần debug một event không hợp lệ, log metadata và checksum/reference an toàn; người có quyền riêng mới được xem payload theo policy.

### 13.2. Theo dõi cả decision và effect thực

Các bước nên có sự kiện riêng hoặc trường kết quả rõ:

- Job được request/approve/reject/revoke, bởi ai và khi nào.
- Worker claim, bắt đầu thực thi, đổi policy/version, pause/finish.
- Mỗi event được xác minh integrity/tenant/type/range/data policy và kết quả PERMIT/DENY.
- Event có được apply vào projection hay bị dedupe/quarantine.
- Side effect có được dispatch ra ngoài hay thất bại/retry.
- Job hoàn tất với tổng **unique processed**, **duplicates skipped**, **denied**, **quarantined**, **errors**.

Một event có `decision=PERMIT` nhưng DB transaction rollback không thể ghi `enforcement=COMMITTED`. Ngược lại, không được tuyên bố “replay DENY, không side effect” nếu email đã được gửi trước khi lỗi audit xuất hiện.

### 13.3. Audit và alert cho hành vi bất thường

Giám sát những tín hiệu như:

1. Replay nhiều lần cùng event/range ngay sau khi job thất bại.
2. Operator thường xuyên xin range rộng, chứa dữ liệu nhạy cảm hoặc nhiều tenant.
3. Destination đổi từ projection nội bộ sang external accounting.
4. Requester và approver trùng người hoặc approval bị bỏ qua.
5. Worker dùng service credential lạ, hoặc publish sang topic không nằm trong job.
6. Side effect tăng đột biến: email/webhook/payout bị gửi lặp.
7. Event có tenant/sequence/type sai, payload không qua schema, integrity fail.
8. Quyền job/replay grant bị revoke nhưng consumer còn xử lý.

Monitoring không thể thay thế PEP: sự cố phải được **ngăn từ decision/transaction**, không đợi alert sau khi đã xảy ra.

## 14. Ma trận kiểm thử Replay authorization

Test cần bao phủ **yêu cầu replay**, **phê duyệt**, **worker execution**, **per-event authorization**, **consumer effect** và **dữ liệu đã commit**. Một API trả `403` sau khi worker đã publish sự kiện ra topic không được phép **vẫn là lỗi bảo mật**.

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Request hợp lệ | Operator T1 xin replay invoice type/range nhỏ, destination analytics | **PERMIT để tạo yêu cầu**, chưa tự chạy |
| Operator chưa đăng nhập | Gửi replay request không credential | **DENY**, không tạo job |
| Operator inactive | Account bị khóa | **DENY** |
| Operator không có quyền request | Chỉ có quyền đọc dashboard | **DENY** |
| Operator sai tenant | Chỉ thuộc T1, xin replay T2 | **DENY** |
| Request source không cho phép | Xin stream `identity-events` thay invoice | **DENY** theo allowlist |
| Request event type sai | Xin `member.role-changed.v1` | **DENY** theo policy mẫu |
| Request range rỗng | `fromSequence == toSequenceExclusive` | Validation error |
| Request range đảo ngược | `fromSequence > toSequenceExclusive` | Validation error |
| Request range âm/không nguyên | Sequence âm, fractional, NaN | Validation error |
| Range quá rộng | 400 sequence khi max 200 | **DENY** |
| Request expiry quá dài | Job lifetime vượt policy | **DENY** |
| Job hết hạn | `now >= expiresAt` | **DENY**, không tiếp tục |
| MFA quá cũ | Replay action cần fresh MFA | **DENY/STEP-UP** |
| Reason/ticket thiếu | Không có căn cứ hợp lệ | **DENY** |
| Chỉ có ticket ID tự khai | Ticket đã đóng hoặc không thuộc tenant | **DENY** sau PIP verify |
| Requester tự duyệt | `requestedBy == approvedBy` | **DENY** theo SoD |
| Reviewer thiếu quyền | Có role đọc lịch sử nhưng không có approval | **DENY** |
| Reviewer thuộc tenant khác | Approver T2 duyệt job T1 | **DENY** |
| Approval bị thu hồi | Job còn APPROVED nhưng ticket/approval revoked | **DENY** khi worker chạy |
| Job bị sửa sau approval | Destination/mode/range thay đổi | Chặn, cần reapproval/new job |
| Job version stale | Hai reviewer/worker cùng cập nhật version cũ | Chỉ CAS hợp lệ commit |
| Job PENDING vào worker | Queue gửi job chưa duyệt | **DENY** |
| Worker chưa được xác thực | Service identity không hợp lệ | **DENY**, không đọc payload |
| Worker thiếu execute permission | Chỉ có `events:read-history` | **DENY** |
| Worker chỉ có permission T1 | Job/stream T2 | **DENY** |
| Destination ngoài allowlist | Đổi analytics thành `payment-command-topic` | **DENY** |
| Mode đổi sang integration | `REDELIVER_INTEGRATION` không được policy mẫu cấp | **DENY** |
| DRY_RUN tạo side effect | Consumer gửi email dù job dry run | Test phát hiện và chặn |
| Event ID giả/không tồn tại | Envelope không từ trusted event store | **DENY/quarantine** |
| Event integrity sai | Digest/signature/provenance không khớp | **DENY/quarantine** |
| Producer không có quyền | Producer không được publish event type | Chặn tại nguồn hoặc cách ly khi phát hiện |
| Event sai tenant trong range | Job T1, event thuộc T2 | **DENY**, không ghi projection |
| Event sai resource | Resource/tenant mapping không khớp | **DENY/quarantine** |
| Event ngoài sequence range | Job [1000,1100), event sequence 1100 | **DENY** |
| Event sai type/stream | Job invoice, nhận identity event | **DENY** |
| Event unknown schema | Version/type không được parser hỗ trợ | **DENY/quarantine** |
| Event payload quá lớn | Vượt giới hạn kích thước | Không xử lý/ghi side effect |
| Event REDACTED | Field PII đã bị loại | Không lấy bản gốc trái retention policy |
| Event PURGED | Dữ liệu bị xóa hợp lệ | Không hồi sinh từ backup |
| Original actor đã revoke role | Event lịch sử hợp lệ, t2 actor mất quyền | Projection rebuild có thể hợp lệ; **không chạy lại command** |
| Original actor không còn tồn tại | Event vẫn là fact có integrity | Không giả session của actor; audit giữ provenance |
| Original decision giả | Payload tự ghi `originalDecision=PERMIT` | Không tin như access token |
| Policy hiện hành cấm projection PII | Event chứa dữ liệu nhạy cảm | Filter/mask hoặc **DENY** |
| Worker permission bị revoke | Job đang RUNNING | Chặn effect tiếp theo theo revocation contract |
| Job bị revoke giữa check và commit | TOCTOU | Version/fence/transaction ngăn commit trái quyền |
| Policy version không khớp | Job theo policy cũ mở quyền hơn | **DENY/review lại** |
| Cache permit T1 dùng lại T2 | Cache key thiếu tenant | Không rò dữ liệu/chấp nhận sai |
| Cache permit cho mode khác | Rebuild cached permit dùng cho redelivery | **DENY** |
| Replay source bị tráo | Queue job ID trỏ tới source khác | Worker tải job hiện hành và chặn |
| Duplicate delivery | Broker gửi event cùng ID hai lần | Projection effect chỉ áp một lần/generation |
| Repeat rebuild generation mới | Rebuild mới được phép trên shadow projection | Dựng lại đúng, không gửi side effect ngoài |
| Duplicate email | Event replay vào notifier | Không gửi hai lần nếu không được cấp quyền/reissue riêng |
| Duplicate payment | Event replay có logic payout | Không tạo payout mới |
| Ledger ghi trước rồi reducer lỗi | Transaction rollback | Có thể retry; không đánh dấu đã áp thành công sai |
| Worker crash sau external request | Không biết response external | Idempotency/outbox/reconciliation, không double effect vô kiểm soát |
| Hai worker xử lý cùng event | Concurrent replay cùng generation | Atomic dedupe/lock giữ một effect |
| Event order đảo | Refund đến trước approval | Projection theo ordering/logic, không dựng sai state |
| Quota vượt do chạy đồng thời | Hai worker dùng chung maxEvents | Atomic reservation/limits ngăn xử lý quá mức |
| Queue `authorized=true` giả | Payload tự khai permit | Không dùng cờ làm authorization |
| Tài khoản platform admin bypass | Gọi replayer trực tiếp với role rộng | Vẫn cần action/scope/approval và audit |
| API replay cũ hoặc GraphQL | Entry point thiếu PDP | Integration test phát hiện/chặn |
| DLQ redrive sang đích mới | Đích chưa được duyệt | **DENY** |
| Worker replay xuyên environment | Credential staging ghi production | **DENY** theo môi trường/issuer/service IAM |
| Không tải được job/PIP | Dependency timeout | **Fail closed**, không chạy event |
| Audit bắt buộc không ghi được | Effect chưa commit | Chặn hoặc transaction/outbox bảo đảm audit |
| Audit gán nhầm actor | Log chỉ ghi original actor Lan | Test yêu cầu requester/reviewer/executor riêng |
| Dữ liệu trả cho dashboard | Operator chỉ có quyền request, không read payload | Mask payload/không lộ PII |

**Unit tests** đánh giá PDP request/approval/execution, event scope, time boundary, schema và dedupe key. **Integration tests** đi qua broker/event store, worker identity, job store, PIP/PDP, repository, transaction/outbox, consumer và audit. Đặc biệt cần test **sau khi DENY**: projection không đổi, không có email/webhook/payout phát ra, không có dữ liệu tenant khác bị đọc hoặc gửi.

### 14.1. Test với dữ liệu nhiều tenant

Tạo bộ event:

```text
sequence 1000: T1 invoice.approved INV-42 (verified)
sequence 1001: T2 invoice.approved INV-99 (verified)
sequence 1002: T1 invoice.refunded INV-42 (verified)
sequence 1003: T1 invoice.approved INV-43 (REDACTED / restricted)
```

Với job T1 chỉ được replay `invoice.approved.v1` trong [1000,1004), không được tự xử lý event của T2, event refunded khác type hoặc event đã bị redacted mà policy hiện tại không cho đọc raw payload. **Chú ý:** `REDACTED` trong dữ liệu bài tập chỉ trạng thái lưu trữ, không phải event type thật.

### 14.2. Kiểm tra kết quả bằng database và external spy

Một test tốt cần kiểm chứng:

```ts
// Pseudocode test runner; các helper phải được triển khai bởi dự án.
const beforeT2 = await readProjectionRows("T2");
const paymentCallsBefore = paymentGatewaySpy.callCount();
const emailCallsBefore = emailSenderSpy.callCount();

await executeApprovedReplayJob({
  jobId: "rpl_T1_projection",
  requestedTenantId: "T1",
});
await executeApprovedReplayJob({
  jobId: "rpl_T1_projection",
  requestedTenantId: "T1",
}); // Retry cùng generation.

expect(await readProjectionRows("T2")).toEqual(beforeT2);
expect(paymentGatewaySpy.callCount()).toBe(paymentCallsBefore);
expect(emailSenderSpy.callCount()).toBe(emailCallsBefore);
expect(await countEffectsForEvent(
  "analytics-invoice-projection", "T1", "evt_00042",
  "projection-write", "rebuild-001"
)).toBe(1);
```

**Không chỉ so HTTP status.** Một worker có thể trả lỗi sau khi đã phát email; chỉ quan sát DB, queue, outbox và external spy mới phát hiện side effect sai. Với broker, nên test duplicate delivery, reorder, cancel/revoke giữa batch và consumer crash ở các ranh giới transaction.

### 14.3. Ranh giới thời gian

Nếu replay job có `notBefore=09:00`, `expiresAt=10:00`:

| Thời điểm quyết định | Điều kiện thời gian |
| --- | --- |
| 08:59:59.999 | **DENY** |
| 09:00:00.000 | Có thể đạt điều kiện thời gian |
| 09:59:59.999 | Có thể đạt, nhưng phải bảo vệ commit |
| 10:00:00.000 | **DENY** |
| 10:00:00.001 | **DENY** |

Sử dụng instant UTC và clock server; không tin `now` từ job payload. Với thao tác có side effect dài, xác định điểm thời gian có hiệu lực và cơ chế commit/lease phù hợp. Không tự cho phép job hoàn tất sau expiry chỉ vì đã bắt đầu trước đó, trừ khi policy có một execution grant riêng đã được phê duyệt.

## 15. Bài tập tình huống

Hệ thống có:

- Tenant `T1` của công ty A và tenant `T2` của công ty B.
- Ở t0, Lan là `invoice_approver` trong T1, duyệt `INV-42` và event `evt_42 / invoice.approved.v1` được ghi hợp lệ vào event store.
- Ở t1, Lan mất role approver. T1 còn các event `invoice.refunded.v1` sau đó.
- Ở t2, Bình có quyền yêu cầu rebuild projection T1, An có quyền duyệt replay và là người khác Bình.
- Job đề xuất đọc `invoice-events` sequence [1000,1100), chỉ event `invoice.approved.v1` thuộc T1, ghi vào `analytics-invoice-projection`, tối đa 100 event, hết hạn sau 30 phút.
- Worker `svc_replay_worker` có permission đọc event archive T1 và ghi đúng projection; không có permission tạo payout.

**Câu hỏi:**

1. Bình xin replay như trên, có được chạy ngay chỉ vì đã có quyền `events:replay-request` không?
2. Việc Lan mất role approver ở t1 có khiến `evt_42` phải bị bỏ qua khi rebuild projection không?
3. Job chọn [1000,1100) nhưng stream xen kẽ event T2; có được xử lý tất cả trong range không?
4. Nếu Bình đổi destination thành `payment-command-topic` nhưng vẫn có approval cũ thì sao?
5. Worker được phép xây lại projection có được gọi `ApproveInvoice` hoặc gửi email xác nhận nữa không?
6. Broker giao lại `evt_42` ba lần trong cùng generation; nên có bao nhiêu effect projection?
7. Security admin revoke job ở giữa batch nhưng worker còn cached `PERMIT`, có được xử lý tiếp không?
8. Một event lịch sử bị đánh dấu `REDACTED` vì dữ liệu cá nhân; có được truy cập bản raw trong backup để dựng projection không?

**Lời giải:**

1. **Không.** `events:replay-request` chỉ cho tạo yêu cầu. Job cần được phê duyệt theo SoD/policy, worker phải tái xác minh tại execution.
2. **Không tự động bỏ.** `evt_42` là fact lịch sử nếu provenance/integrity và retention hợp lệ. Rebuild projection không yêu cầu Lan còn role approver hôm nay; nhưng **không được chạy lại command approve** bằng vai Lan.
3. **Không.** Per-event PEP phải đối chiếu `tenantId=T1` và type/range nguồn đã xác minh; event T2 phải bị bỏ qua/chặn và không lộ payload.
4. **DENY** hoặc yêu cầu phê duyệt mới. Destination/mode là một phần scope được duyệt; không được đổi rồi dùng approval cũ.
5. **Không.** Rebuild mode chỉ có quyền projection; email/payout/command là các side effect riêng, mặc định bị chặn và nếu cần phải có workflow, permission, dedupe riêng.
6. **Một effect trong cùng generation**. Sử dụng ledger/idempotency gắn consumer + tenant + event + effect + generation, transaction đồng bộ với reducer.
7. **Không được tiếp tục trái revocation contract.** Worker phải xác minh lại job/version/permission tại điểm thích hợp, chặn effect kế tiếp hoặc dispatch nếu grant không còn.
8. **Không.** Retention/redaction policy hiện hành phải được tôn trọng. Nếu projection không thể dựng đúng do thiếu field, xử lý thiếu dữ liệu/quarantine theo policy; không phục hồi PII từ backup trái quyền.

### Thực hành thiết kế

Hãy vẽ hai luồng riêng: **(A) rebuild read model từ event đã commit** và **(B) retry command chưa thành công**. Với mỗi luồng, ghi rõ:

- Actor/requester/approver/executor, service identity và owner của policy.
- Điểm PEP trước khi đọc event, trước consumer và trước side effect.
- Nguồn dữ liệu tin cậy: event provenance, tenant, resource, policy/approval, event schema, retention.
- Idempotency key, transaction/outbox và cách xử lý duplicate/reorder.
- Hành vi khi revoke giữa chừng, policy đổi, PIP timeout hoặc job hết hạn.

Nếu hai luồng cho phép cùng một đường xử lý `invoice.approved` tự động gọi `ApproveInvoice` mà không có quyết định mới, thiết kế đang có rủi ro nghiêm trọng.

## 16. Ghi nhớ

- **Replay không giống retry command.** Event lịch sử là **fact**; quyền dùng nó để dựng projection không phải quyền **thực hiện lại action nghiệp vụ**.
- **Tách original actor, producer, requester, reviewer, executor và consumer.** Mỗi actor có identity, action, tenant, scope và policy khác nhau; event `originalActorId` không phải access credential.
- **Authorize ở nhiều điểm:** khi tạo/phê duyệt job, khi worker đọc nguồn, khi từng event được xử lý và trước consumer tạo side effect. Không dùng cờ `authorized=true` từ queue để bỏ qua PEP.
- **Scope là một bất biến:** tenant, stream, event type, sequence/time range, destination, mode, TTL, quota và data classification đều phải được kiểm tra từ nguồn có integrity.
- **Quyền lịch sử và quyền hiện hành khác nhau.** Role gốc bị revoke không tự xóa một fact hợp lệ, nhưng job/worker/consumer hôm nay phải có quyền hiện hành; dữ liệu redacted/purged không được khôi phục trái policy.
- **Idempotency là điều kiện vận hành quan trọng nhưng không thay authorization.** Một event có thể được giao nhiều lần; kiểm soát dedupe theo consumer/effect/generation, dùng transaction/outbox cho side effect.
- **Revocation, TOCTOU, cache, policy version và concurrency** quyết định quyền thực thi có còn hiệu lực tại lúc commit; khi không xác minh được điều kiện, **deny by default/fail closed**.
- **Audit phải tách quyết định và side effect thật**, truy vết được requester, approver, executor, original actor, tenant/event/destination và kết quả xử lý; kiểm thử cả dữ liệu ngoài quyền lẫn email/tiền/webhook không mong muốn.

**Kết luận:** Một replay an toàn không chỉ hỏi “event này có tồn tại không?” mà phải chứng minh **ai đang yêu cầu**, **dữ liệu nào được phép đọc lại**, **hệ thống nào được nhận**, **side effect nào được phép xảy ra** và **quyền còn hiệu lực ở thời điểm sử dụng hay không**. Chỉ khi mọi ranh giới được kiểm chứng, replay mới thực sự phục vụ khôi phục và vận hành mà không trở thành đường vòng vượt authorization.
