# Event handler authorization — Phân quyền cho bộ xử lý message và event

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyết định truy cập dựa trên **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Bài **Event handler authorization** thuộc chương **Message và event** giải thích cách bảo vệ hệ thống khi công việc được thực thi bất đồng bộ qua message broker, queue, event stream, webhook nội bộ và background worker.

Trong ứng dụng đồng bộ, một HTTP request thường đi qua middleware/controller trước khi cập nhật dữ liệu. Với kiến trúc event-driven, producer có thể phát message rồi kết thúc request; consumer xử lý sau đó bằng một service account hoặc workload identity. Nếu consumer tin mọi trường trong payload như `actorId`, `tenantId`, `isAdmin` hoặc `authorized=true`, một producer bị xâm phạm hay message giả có thể khiến worker thực hiện hành động ngoài quyền.

Ví dụ: Bob gửi yêu cầu duyệt hóa đơn `invoice_a7` trong `org_a`. API đưa một command vào queue; worker nhận command vài giây sau. Trong thời gian đó, role của Bob có thể bị thu hồi, hóa đơn có thể đã bị hủy hoặc command có thể được phát lại. Worker cần xác minh **ai yêu cầu, service nào đang thực thi, action nào được phép, tài nguyên/tenant thật, trạng thái hiện tại và bằng chứng nguồn gốc message** trước khi gây side effect.

> **Nguyên tắc cốt lõi:** Message broker giao nhận dữ liệu; nó không tự cấp quyền nghiệp vụ. Consumer phải xác thực workload/producer, xác minh provenance và schema, ràng buộc tenant/resource, rồi áp dụng policy phù hợp **trước side effect**. Với command yêu cầu một hành động mới, kiểm tra quyền tại thời điểm thực thi. Với domain event ghi nhận một hành động đã commit, xác minh bằng chứng của quyết định tại thời điểm phát sinh và kiểm tra quyền của consumer đối với việc phản ứng tiếp theo.

Bài này dùng SaaS nhiều tenant với workflow hóa đơn, queue và domain events. Mã TypeScript/SQL là ví dụ kiến trúc để học; interface và hạ tầng cần được hiện thực theo hệ thống thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **command**, **domain event**, notification và message nội bộ.
2. Phân biệt identity của producer, workload/consumer, principal gốc và actor được đại diện.
3. Thiết kế quyền riêng cho publish, subscribe/consume, đọc resource và thực thi business action.
4. Xác minh event envelope, issuer, tenant, aggregate, correlation, causation, schema và trạng thái commit.
5. Không tin các claim do producer hoặc client tự điền nếu chưa được xác thực và ràng buộc với nguồn đáng tin.
6. Quyết định khi nào phải **reauthorize theo policy hiện hành**, khi nào dùng bằng chứng authorization tại thời điểm event được commit.
7. Áp dụng RBAC/ABAC/object-level/tenant policy, service capability, outbox/inbox, idempotency, replay protection và transactional guard.
8. Bảo vệ retry, dead-letter queue, event replay, saga, worker và cache invalidation.
9. Viết kiểm thử cho message giả, sai tenant, quyền bị thu hồi, duplicate, out-of-order và side effect trái quyền.

## 2. Command và domain event không giống nhau

Phân biệt hai dạng message là bước đầu để chọn đúng thời điểm authorization.

| Loại | Ý nghĩa | Ví dụ | Điều consumer cần kiểm tra |
| --- | --- | --- | --- |
| **Command** | Yêu cầu một hành động chưa thực hiện | `ApproveInvoiceCommand` | Caller/authority, action, resource, tenant, context và trạng thái hiện tại |
| **Domain event** | Sự kiện mô tả điều đã xảy ra/đã commit | `InvoiceApproved` | Provenance, commit evidence, event-time authorization và quyền của consumer để xử lý |
| **Notification** | Thông báo hoặc tín hiệu hướng tới người nhận | `InvoiceReadyForReview` | Nguồn gửi, audience/recipient và quyền xem nội dung được gửi |
| **Integration event** | Sự kiện công bố cho hệ thống khác | `InvoiceApprovedV1` | Contract, data minimization, publisher identity, consumer scope và version |

### Command: consumer đang thực hiện một hành động

```text
Bob -> API: "Hãy duyệt invoice_a7"
API -> Queue: ApproveInvoiceCommand
Worker -> DB: chuyển invoice từ submitted sang approved
```

Command có thể được phát khi Bob còn role, nhưng đến lúc worker xử lý thì Bob đã mất role hoặc invoice đã đổi trạng thái. Nếu chính sách yêu cầu quyền phải còn hiệu lực **lúc hành động được thực hiện**, worker cần đánh giá lại authority và business state trước commit. Việc API từng trả `202 Accepted` không tự chứng minh command sẽ được phép thực thi về sau.

### Domain event: consumer đang phản ứng với một sự thật đã commit

```text
Bob -> API: request approve
API/PEP -> PDP: kiểm invoice:approve
Transaction: invoice APPROVED + outbox InvoiceApproved
Outbox publisher -> Broker: InvoiceApproved
Consumer -> Email service: gửi thông báo theo policy
```

`InvoiceApproved` là bằng chứng một giao dịch đã được commit theo quy trình nguồn. Consumer email **không nên tự quyết định lại rằng Bob có thể approve hay không vào thời điểm gửi email**, vì role của Bob có thể bị thu hồi sau khi giao dịch hợp lệ đã commit. Thay vào đó, consumer xác minh event là thật, đã commit, có authority evidence phù hợp, rồi kiểm tra **service có được phép gửi loại thông báo này và người nhận có được biết nội dung hay không**.

Nếu consumer định tạo một side effect nghiệp vụ mới, ví dụ cấp quyền truy cập tài liệu cho người nhận hoặc xuất toàn bộ hóa đơn, đó là **action mới** và phải có authorization tương ứng. Không suy quyền mới từ việc event cũ đã hợp lệ.

### Quy tắc chọn thời điểm

| Câu hỏi | Command | Domain event đã commit |
| --- | --- | --- |
| Có yêu cầu action mới không? | Có | Không; event mô tả action đã xảy ra |
| Kiểm quyền gốc khi nào? | Tại consumer/commit theo policy | Producer/PEP tại thời điểm business commit |
| Consumer cần authority riêng? | Có, cho workload và action thực thi | Có, cho việc đọc/ghi/gửi/side effect mà consumer thực hiện |
| Revoke sau khi enqueue có thể chặn không? | Có, nếu policy yêu cầu current authorization | Không tự đảo ngược event đã commit; nhưng có thể chặn hành động tiếp theo |
| Payload là nguồn sự thật duy nhất? | Không | Không; cần provenance/commit evidence đáng tin |

## 3. Những identity khác nhau trong event flow

Không gom mọi danh tính thành một trường `userId`:

| Identity | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Producer workload** | Service nào publish message? | `invoice-api` |
| **Authenticated principal** | Ai đã đăng nhập/gửi yêu cầu gốc? | `user_bob` |
| **Effective actor** | Hành động được thực hiện thay ai? | `human_bob` hoặc delegate hợp lệ |
| **Consumer workload** | Service nào đang nhận và xử lý? | `invoice-worker` |
| **Service principal** | Consumer được cấp những capability nào? | `invoice.approval-worker` |
| **Tenant** | Dữ liệu nghiệp vụ thuộc tổ chức nào? | `org_a` |
| **Resource/aggregate** | Đối tượng nào đang được tác động? | `invoice_a7` |

Ví dụ một worker có credential kỹ thuật để ghi bảng invoice. Credential đó **không có nghĩa worker được phép duyệt mọi invoice trong mọi tenant**. Nó chỉ cho phép kết nối DB ở mức hạ tầng; business authorization vẫn phải giới hạn action, tenant, resource và actor.

### Workload identity phải được xác minh

Consumer nên xác thực bằng cơ chế workload identity phù hợp như mTLS/service certificate, SPIFFE identity, cloud workload identity hoặc credential ngắn hạn do nền tảng cấp. Không tin `producerName` trong JSON để quyết định service nào đã gửi.

Tương tự, principal gốc phải đến từ context xác thực/authorization được producer ghi nhận và bảo vệ. Trường `actorId` tự khai trong message không phải bằng chứng danh tính. Nếu có on-behalf-of hoặc delegation, cần giữ **cả workload thực thi lẫn principal được đại diện** và chain chứng minh delegation.

## 4. Bốn lớp quyền trong kiến trúc message

Một message flow có ít nhất bốn câu hỏi độc lập:

1. **Publish authorization:** Producer có quyền phát event/command type này vào topic/stream này không?
2. **Consume authorization:** Workload này có được subscribe/consume topic hoặc consumer group này không?
3. **Business authorization:** Actor/command có được phép thực hiện action trên resource/tenant cụ thể không?
4. **Downstream authorization:** Consumer có được đọc field, gửi notification, ghi DB, gọi API hoặc tạo artifact tiếp theo không?

| Lớp | Ví dụ kiểm soát | Không chứng minh điều gì? |
| --- | --- | --- |
| Broker/topic ACL | `invoice-api` được publish `invoice.commands` | Bob có quyền approve invoice_a7 không |
| Consumer group ACL | `invoice-worker` được consume command topic | Worker được phép mọi action trên payload không |
| Domain PEP/PDP | Bob được `invoice:approve` tại `org_a` | Consumer email được gửi privateNotes cho ai |
| Downstream PEP | Notification service được gửi template và field được phép | Recipient có quyền tải file hoặc đọc toàn bộ invoice |

**Broker ACL là cần thiết nhưng không đủ.** Broker thường biết workload/topic/group; nó không tự hiểu owner, role tenant, SoD, hạn mức, classification hay relationship giữa user và invoice.

## 5. Ví dụ xuyên suốt: duyệt hóa đơn bất đồng bộ

SaaS có:

```text
Tenant org_a:
  Bob: finance_approver, hạn mức 50 triệu VND
  Alice: invoice creator
  Invoice invoice_a7:
    status = submitted
    amountVnd = 12_000_000
    creatorId = Alice

Tenant org_b:
  Lan: finance_approver@org_b
  Invoice invoice_b9:
    status = submitted
```

Chính sách minh họa:

- `invoice:approve` chỉ dành cho approver trong đúng tenant của invoice.
- Người duyệt không được là creator (maker–checker).
- Hạn mức và MFA phải hợp lệ.
- Invoice phải đang `submitted` và chưa bị hủy/duyệt.
- Worker được phép xử lý `ApproveInvoiceCommand` trong scope đã cấu hình; service capability không tự mở tenant khác.
- Sau khi commit, event `InvoiceApproved` chỉ mang dữ liệu cần cho consumer.
- Consumer email được gửi thông báo tới recipient đã xác minh, nhưng không tự cấp quyền đọc content.

Nếu Lan@org_b gửi command cho `invoice_a7`, worker không được lấy role approver của tenant B để cho phép. Nếu Bob gửi command hợp lệ nhưng sau đó bị revoke, quyết định xử lý phụ thuộc policy command đã công bố: ví dụ bài chọn **reauthorize tại lúc commit**.

## 6. Message envelope: provenance, scope và correlation

Một envelope chuẩn hóa có thể chứa:

```json
{
  "eventId": "evt_8d71",
  "messageType": "InvoiceApproved",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T08:30:00Z",
  "publishedAt": "2026-11-28T08:30:01Z",
  "producer": {
    "workloadId": "invoice-api",
    "environment": "production"
  },
  "tenantId": "org_a",
  "aggregate": {
    "type": "invoice",
    "id": "invoice_a7",
    "version": 18
  },
  "actor": {
    "principalId": "user_bob",
    "effectiveHumanId": "human_bob",
    "principalType": "user"
  },
  "action": "invoice:approve",
  "authorization": {
    "decisionId": "dec_441",
    "effect": "Permit",
    "policyVersion": "invoice-policy-v8",
    "authorityRevision": "membership-219",
    "evaluatedAt": "2026-11-28T08:30:00Z"
  },
  "correlationId": "corr_901",
  "causationId": "cmd_120",
  "data": {
    "invoiceId": "invoice_a7",
    "status": "approved",
    "amountVnd": 12000000
  }
}
```

Đây là **envelope minh họa**, không phải chuẩn chung. Trường `authorization` chỉ là bằng chứng nếu được phát hành trong một boundary tin cậy và được bảo vệ toàn vẹn; một producer không đáng tin có thể tự ghi `effect=Permit`. Consumer phải xác minh provenance/attestation hoặc tra cứu decision record/outbox đáng tin, đồng thời kiểm business state theo semantics event.

### Các trường quan trọng

| Field | Mục đích | Kiểm tra |
| --- | --- | --- |
| `eventId` | Định danh duy nhất, dedupe | Unique trong phạm vi hệ thống phát hành |
| `messageType/schemaVersion` | Chọn contract/handler | Allowlist type/version, runtime validation |
| `producer.workloadId` | Attribution service | Lấy từ transport identity hoặc attestation |
| `tenantId` | Scope nghiệp vụ | Đối chiếu aggregate/resource thật |
| `aggregate.id/version` | Đối tượng và thứ tự thay đổi | Kiểm tenant, version, duplicate/stale |
| `actor` | Người yêu cầu/được đại diện | Xác minh từ auth context/decision record |
| `action` | Action gốc hoặc action được yêu cầu | Map tới policy action rõ ràng |
| `authorization` | Decision/policy tại thời điểm gốc | Xác minh nguồn, version, resource, tenant, outcome |
| `correlationId/causationId` | Truy vết request/chain | Không dùng thay authorization |
| `occurredAt/publishedAt` | Thời điểm nghiệp vụ và publish | Không tin clock client; bảo toàn provenance |

**Không đưa access token, cookie, mật khẩu, CSRF token, private key hoặc credential vào message.** Token sống lâu trong queue, log, retry và DLQ dễ bị lộ; truyền danh tính/decision reference tối thiểu và để consumer xác minh qua cơ chế tin cậy.

## 7. Payload không tự trở thành dữ liệu đáng tin

Ngay cả khi broker chỉ nhận workload đã xác thực, các field nghiệp vụ vẫn cần validate:

- `tenantId` phải khớp tenant của aggregate/resource trong DB hoặc event store.
- `aggregate.id` phải tồn tại trong tenant được xác minh và đúng loại resource.
- `actorId` phải khớp actor trong decision/command provenance.
- `amountVnd` không được dùng để thay amount authoritative trong DB khi policy yêu cầu giá trị hiện tại.
- `status` trong command không được caller dùng để buộc server chuyển trạng thái.
- `schemaVersion` phải được validate; field lạ hoặc type không hỗ trợ không được silently diễn giải theo quyền cao hơn.
- Text, URL, HTML, filename và metadata vẫn là input không đáng tin cho SQL, template, log và notification.

**Message đã ký không có nghĩa mọi nội dung đều hợp lệ về nghiệp vụ.** Chữ ký/provenance chứng minh nguồn và tính toàn vẹn theo mô hình khóa; schema validation, resource lookup và policy vẫn cần thiết.

## 8. Xác minh producer, broker và consumer

Một luồng bảo vệ có thể chia:

```mermaid
flowchart TD
  A["Producer workload"] --> B["Broker authentication"]
  B --> C{"Producer được publish type/topic?"}
  C -->|Không| X["Reject publish + audit"]
  C -->|Có| D["Broker ACL / topic"]
  D --> E["Consumer workload authentication"]
  E --> F{"Được consume topic/group?"}
  F -->|Không| Y["Không giao/không xử lý"]
  F -->|Có| G["Verify envelope + schema + provenance"]
  G --> H{"Message hợp lệ và đúng tenant/resource?"}
  H -->|Không| Z["Reject/quarantine/DLQ theo policy"]
  H -->|Có| I["Business PEP/PDP theo command/event semantics"]
  I --> J{"Permit/valid event?"}
  J -->|Không| K["Không side effect; audit"]
  J -->|Có| L["Transaction/inbox/idempotency"]
  L --> M["Business outcome + outbox"]
```

### Cần kiểm soát ở broker

- Authentication của producer và consumer bằng workload identity.
- ACL publish theo topic/namespace và message type khi broker hỗ trợ.
- ACL subscribe/consume theo consumer group.
- Phân quyền quản trị topic, retention, replay, purge và DLQ riêng.
- TLS/mTLS, mã hóa khi lưu nếu yêu cầu, secret rotation và network boundary.
- Rate/size quota, schema registry permissions và audit thay đổi ACL.

### Cần kiểm soát ở ứng dụng

- Kiểm message type/schema/version và provenance.
- Kiểm tenant/resource/action và nguồn authorization.
- Kiểm idempotency, state transition, version và side effect.
- Áp field-level/data minimization khi consumer đọc hoặc phát dữ liệu tiếp.
- Audit business decision/outcome và xử lý poison message an toàn.

## 9. PEP/PDP/PIP trong consumer

Consumer handler là một **điểm thực thi chính sách**. Tùy kiến trúc:

- **PEP:** handler/service command, nơi dừng xử lý khi không đủ quyền.
- **PDP:** authorization service hoặc policy module đánh giá action.
- **PIP:** identity, membership, resource, tenant, owner, ACL, trạng thái và context.
- **PAP:** policy và version được quản lý tập trung.
- **Broker ACL:** lớp bảo vệ transport độc lập với business PDP.

Không để code consumer làm kiểu:

```ts
// PHẢN MẪU: tin payload tự nhận đã được phép.
async function handleMessage(message: any) {
  if (message.authorized === true) {
    await invoices.approve(message.invoiceId);
  }
}
```

Một boolean do producer/client gửi không chứng minh actor, tenant, resource, policy version hoặc commit outcome. Thay vào đó, handler phải dùng verified workload context, provenance và nguồn dữ liệu có thẩm quyền.

## 10. Quyết định cho command tại thời điểm thực thi

Với command, consumer cần xác minh:

1. Message đến từ producer được phép gửi command type.
2. Principal gốc đã xác thực và có thể truy vết.
3. Actor/delegation chain hợp lệ, chưa bị revoke theo policy.
4. Tenant/resource thật khớp command.
5. Action mapping chính xác, không lấy từ một chuỗi tùy ý trong payload.
6. Permission hiện hành, role/ACL/ABAC, SoD và explicit deny.
7. Business state/version cho phép transition.
8. Consumer workload có capability thực hiện operation trong scope.
9. Mọi guard còn đúng tại commit.

### Policy-time semantics cần được công bố

Một số command có thể được chấp nhận theo **authority snapshot tại lúc enqueue** nếu nghiệp vụ cần bảo toàn quyết định ban đầu. Nhưng đó phải là thiết kế rõ:

- Producer phát hành attestation bất biến gắn với command ID, actor, action, resource, tenant, policy version, expiry và decision.
- Consumer xác minh attestation, issuer và scope; không tin JSON tự khai.
- Chính sách nêu rõ revoke sau enqueue có chặn command hay không.
- Các điều kiện bắt buộc tại commit (ví dụ state, tenant, SoD hoặc fraud hold) vẫn được kiểm.
- Capability không được mở rộng sang resource/action khác và có thời hạn/khả năng thu hồi phù hợp.

Bài này chọn **reauthorize current authority tại lúc commit** cho command duyệt hóa đơn. Vì vậy role bị thu hồi trước khi worker commit thì command không được thực hiện. Một hệ thống chọn snapshot semantics phải giải thích và test chính sách khác; không để hành vi tùy ý theo từng worker.

## 11. Domain event: kiểm chứng quyết định đã xảy ra

Với domain event, producer thường phát event **sau business commit**. Consumer cần:

- Xác thực producer/event stream được phép phát event type đó.
- Xác minh event được tạo từ transaction đã commit (ví dụ outbox cùng transaction hoặc event store authoritative).
- Kiểm tra tenant, aggregate ID/version, event ID và provenance.
- Xác minh authorization attestation/decision record tại thời điểm action gốc nếu policy yêu cầu audit.
- Không diễn giải event thành command mới vượt quá semantics của nó.
- Kiểm tra consumer có được phép đọc field và thực hiện side effect của riêng nó hay không.

### Không reauthorize quá khứ một cách máy móc

Giả sử Bob đã duyệt invoice hợp lệ lúc 08:30; role của Bob bị thu hồi lúc 08:35; event được giao cho reporting consumer lúc 08:36. Consumer không nên từ chối ghi nhận **sự kiện đã commit** chỉ vì Bob không còn role ở 08:36. Nếu làm vậy, hệ thống sẽ làm sai lịch sử nghiệp vụ.

Tuy nhiên, nếu consumer định gửi toàn bộ invoice và private notes cho một email recipient, phải kiểm tra quyền/consent/audience **hiện hành** đối với thông tin gửi ra. Bằng chứng Bob được phép approve không cấp cho recipient quyền đọc dữ liệu.

### Ba trạng thái phải tách

| Trạng thái | Ý nghĩa | Hành vi |
| --- | --- | --- |
| `COMMAND_AUTHORIZED_AND_COMMITTED` | Command đã được phép và business transaction commit | Phát domain event/outbox |
| `EVENT_PROVENANCE_VALID` | Event hợp lệ, có bằng chứng commit | Consumer có thể xử lý theo quyền riêng của mình |
| `CONSUMER_ACTION_DENIED` | Consumer không có quyền thực hiện downstream action | Không gửi/ghi/xuất; giữ event theo policy retry/DLQ |

Một event provenance hợp lệ không tự biến mọi downstream operation thành được phép.

## 12. Ví dụ command handler bằng TypeScript

Mô hình rút gọn:

```ts
type ApproveInvoiceCommand = {
  commandId: string;
  tenantId: string;
  invoiceId: string;
  requestedAction: "invoice:approve";
  actorPrincipalId: string;
  causationId: string;
  issuedAt: string;
};

type WorkloadIdentity = {
  serviceId: "invoice-worker";
  active: boolean;
};

type InvoiceFacts = {
  id: string;
  tenantId: string;
  creatorId: string;
  status: "draft" | "submitted" | "approved" | "cancelled";
  amountVnd: bigint;
  version: number;
};

type CommandDecision =
  | { effect: "Permit"; policyVersion: string; authzRevision: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

const MAX_APPROVAL_VND = 50000000n;
```

Các kiểu trên mô tả contract đã parse; broker message đầu vào vẫn là `unknown` và phải validate runtime trước khi ép kiểu. `actorPrincipalId` trong command phải được đối chiếu với provenance/decision record đã xác minh, không tự tin vì có trong JSON.

### Handler minh họa

```ts
// Pseudocode: dependencies là interface ứng dụng, không phải thư viện sẵn có.
async function handleApproveInvoiceCommand(
  rawMessage: unknown,
  workload: WorkloadIdentity
) {
  const message = parseApproveInvoiceCommand(rawMessage);
  if (!message) throw new InvalidMessage("INVALID_COMMAND");

  if (!workload.active || workload.serviceId !== "invoice-worker") {
    throw new ConsumerNotAuthorized("INVALID_WORKLOAD");
  }
  await brokerPolicy.requireConsume(
    workload.serviceId, "invoice.commands"
  );

  const provenance = await commandProvenance.verify({
    commandId: message.commandId,
    producerType: "invoice-api",
    actorPrincipalId: message.actorPrincipalId,
    tenantId: message.tenantId,
    resourceType: "invoice",
    resourceId: message.invoiceId,
    action: "invoice:approve"
  });
  if (!provenance.valid) {
    throw new InvalidMessage("UNVERIFIED_PROVENANCE");
  }

  const invoice = await invoices.loadTrusted(
    message.tenantId, message.invoiceId
  );
  if (!invoice || invoice.tenantId !== message.tenantId) {
    throw new InvalidMessage("RESOURCE_SCOPE_MISMATCH");
  }

  const decision: CommandDecision = await authorization.evaluate({
    subjectId: message.actorPrincipalId,
    action: "invoice:approve",
    resource: invoice,
    context: {
      tenantId: invoice.tenantId,
      workloadId: workload.serviceId,
      authorizationTime: "commit-time"
    }
  });
  if (decision.effect !== "Permit") {
    await auditCommandDecision({
      commandId: message.commandId,
      actorId: message.actorPrincipalId,
      tenantId: invoice.tenantId,
      invoiceId: invoice.id,
      effect: decision.effect,
      reason: decision.reason,
      outcome: "NOT_EXECUTED"
    });
    throw new CommandRejected(decision.effect);
  }

  return db.transaction(async tx => {
    // Recheck mutable facts/versions at commit. The service must
    // include membership/role/SoD guards under its consistency model.
    const result = await tx.approveInvoiceWithGuards({
      tenantId: invoice.tenantId,
      invoiceId: invoice.id,
      actorId: message.actorPrincipalId,
      expectedInvoiceVersion: invoice.version,
      expectedAuthzRevision: decision.authzRevision,
      policyVersion: decision.policyVersion,
      commandId: message.commandId
    });
    if (!result.committed) {
      throw new StateOrAuthorizationChanged();
    }

    await tx.insertOutbox({
      eventId: newEventId(),
      eventType: "InvoiceApproved",
      tenantId: invoice.tenantId,
      aggregateId: invoice.id,
      aggregateVersion: result.newVersion,
      causationId: message.commandId,
      actorId: message.actorPrincipalId,
      policyVersion: decision.policyVersion
    });
    return result;
  });
}
```

Đây là **pseudocode kiến trúc**. Những interface `parseApproveInvoiceCommand`, `commandProvenance`, `authorization`, `tx.approveInvoiceWithGuards`, `brokerPolicy` và audit cần được hiện thực. Các điểm bắt buộc:

- Không lấy `tenantId` từ command làm bằng chứng; phải đối chiếu invoice/aggregate thật.
- Không cho payload đổi action thành một action worker có đặc quyền cao hơn.
- Worker workload cần capability riêng cho đúng command topic và business operation.
- Authorization current-time được đánh giá theo policy của bài; commit guard phải bảo vệ role/revision/state/SoD thay đổi đồng thời.
- DB state và outbox phải commit nguyên tử; nếu rollback thì không phát `InvoiceApproved`.
- Command bị từ chối không được ghi side effect nghiệp vụ, nhưng cần audit/quarantine phù hợp.
- Lỗi PIP/PDP không được chuyển thành `Permit`; retry chỉ theo error classification, không retry vô hạn hoặc bỏ qua policy.

## 13. Ví dụ domain event consumer

Consumer thông báo có nhiệm vụ gửi **một thông báo tối thiểu** khi invoice đã được duyệt. Nó không thực hiện lại việc approve.

```ts
type InvoiceApprovedEvent = {
  eventId: string;
  eventType: "InvoiceApproved";
  schemaVersion: 1;
  tenantId: string;
  aggregateId: string;
  aggregateVersion: number;
  actorId: string;
  action: "invoice:approve";
  policyDecisionId: string;
  occurredAt: string;
  causationId: string;
};

async function handleInvoiceApprovedNotification(
  raw: unknown,
  workload: { serviceId: string; active: boolean }
) {
  const event = parseInvoiceApprovedEvent(raw);
  if (!event) throw new InvalidMessage("INVALID_EVENT");
  if (!workload.active || workload.serviceId !== "invoice-notifier") {
    throw new ConsumerNotAuthorized("INVALID_WORKLOAD");
  }

  const verified = await eventVerifier.verifyCommittedEvent({
    eventId: event.eventId,
    eventType: event.eventType,
    producerWorkload: "invoice-api",
    tenantId: event.tenantId,
    aggregateId: event.aggregateId,
    aggregateVersion: event.aggregateVersion,
    actorId: event.actorId,
    action: event.action,
    decisionId: event.policyDecisionId
  });
  if (!verified.valid || !verified.committed) {
    throw new InvalidMessage("EVENT_NOT_COMMITTED_OR_UNTRUSTED");
  }

  await brokerPolicy.requireConsume(
    workload.serviceId, "invoice.domain-events"
  );
  await notificationPolicy.requirePermit({
    serviceId: workload.serviceId,
    action: "notification:send-invoice-approved",
    tenantId: event.tenantId,
    resourceId: event.aggregateId
  });

  const recipients = await recipientsForInvoice.loadAuthorizedRecipients({
    tenantId: event.tenantId,
    invoiceId: event.aggregateId,
    notificationType: "approval-complete"
  });

  // Chỉ gửi nội dung tối thiểu; không đính kèm invoice/private notes.
  for (const recipient of recipients) {
    await recipientPolicy.requirePermit({
      recipientId: recipient.id,
      tenantId: event.tenantId,
      action: "notification:receive-approval-status",
      resourceId: event.aggregateId
    });
    await notifications.send({
      recipientId: recipient.id,
      template: "invoice-approved",
      data: { invoiceReference: recipient.safeReference }
    });
  }
}
```

Đây là pseudocode. `eventVerifier` cần xác minh outbox/event-store record có thẩm quyền, đối chiếu **actor, action, tenant, aggregate, version và decision ID** với bản ghi gốc, không chỉ đọc một field `committed=true` do message tự khai. `producerWorkload: "invoice-api"` là allowlist cấu hình; implementation phải ràng buộc nó với provenance của outbox hoặc publisher identity/attestation đã xác minh, không coi literal trong code là bằng chứng từ broker. `recipientPolicy` phải lấy audience từ nguồn tin cậy; không nhận danh sách email bất kỳ từ payload. Nếu notification chứa amount, vendor, line items hoặc link download, từng field/recipient cần policy tương ứng.

**Không re-check Bob có còn role approve ở thời điểm consumer gửi email** chỉ để quyết định event lịch sử có hợp lệ không. Nhưng service notifier và recipient vẫn phải có quyền hiện hành đối với downstream action/data. Đây là ranh giới quan trọng giữa event-time authorization và consumer-time authorization.

## 14. Tenant isolation trong topic, partition và handler

Một topic `invoice.events` có thể chứa event từ nhiều tenant. Partition key `tenantId` hỗ trợ ordering/scale nhưng **không phải authorization**.

### Những điều cần bảo đảm

- Producer chỉ phát event cho tenant/resource mà nó có authority.
- Envelope tenant khớp aggregate tenant được xác minh; không lấy tenant header tùy ý.
- Consumer query dữ liệu bằng cặp `(tenantId, aggregateId)` hoặc khóa duy nhất đã xác minh.
- Broker/topic ACL giới hạn workload được publish/consume; business PEP vẫn kiểm tenant/action.
- Event filter theo tenant ở broker chỉ là tối ưu, không thay consumer-side verification.
- Không ghi dữ liệu tenant B vào cache/key/index dùng chung cho tenant A.
- Nếu dùng topic riêng theo tenant, việc đoán tên topic không được cấp quyền; ACL và workload scope vẫn bắt buộc.
- DLQ, replay tool, schema registry và console quản trị cũng cần phân quyền tenant/role phù hợp.

### Anti-pattern: tenant từ message body

```ts
// SAI: message tự nhận org_a nên worker query theo org_a.
const invoice = await db.invoices.findById(
  message.tenantId, message.invoiceId
);
```

Đây vẫn sai nếu message không được xác thực và ràng buộc với command/event hợp lệ. **Verified tenant** cần đến từ authenticated producer/attestation và được đối chiếu với resource store. Nếu mismatch, reject/quarantine và audit; không tự chuyển sang tenant khác để “tìm cho được”.

## 15. Event type và action mapping phải allowlist

Không cho producer chỉ định handler hay method tùy ý:

```json
{
  "handler": "runAdminCleanup",
  "action": "tenant:delete",
  "resourceId": "org_b"
}
```

Consumer phải map **message type đã đăng ký** tới handler cố định:

```ts
const handlers = {
  ApproveInvoiceCommand: handleApproveInvoiceCommand,
  InvoiceApproved: handleInvoiceApprovedNotification,
  InvoiceRejected: handleInvoiceRejectedNotification
} as const;
```

Runtime parser phải reject type không hỗ trợ, version không hỗ trợ và payload sai schema. Không dùng `eval`, dynamic import từ payload, tên class tự do hoặc reflection để gọi một service method theo chuỗi không được allowlist.

### Event type permission

Một workload được consume `InvoiceApproved` không có nghĩa nó được consume `PayrollChanged`. Định nghĩa quyền theo:

```text
service identity
  + topic/stream
  + event type
  + tenant scope
  + permitted consumer operation
```

Nếu một topic chứa nhiều loại event, consumer phải kiểm message type **trước** deserialize sâu hoặc dispatch. Broker schema registry ACL có thể giới hạn schema publication; handler vẫn phải kiểm type/version.

## 16. Data minimization: message không phải bản sao database

Một payload quá rộng:

```json
{
  "invoice": {
    "id": "invoice_a7",
    "tenantId": "org_a",
    "vendorBankAccount": "...",
    "privateNotes": "...",
    "allLineItems": ["..."],
    "ownerEmail": "...",
    "accessToken": "...",
    "sessionCookie": "..."
  }
}
```

Queue có retention, replication, replay, consumer logs và DLQ. Payload càng rộng thì phạm vi rò rỉ càng lớn.

### Nên gửi gì?

- ID event và aggregate/resource.
- Tenant đã được xác minh và version.
- Action/event type cùng schema version.
- Actor reference và decision reference nếu cần audit.
- Correlation/causation ID.
- Các snapshot field **tối thiểu** mà consumer thực sự cần và được phép sử dụng.

### Khi nào dùng snapshot, khi nào load lại resource?

| Nhu cầu | Cách phù hợp | Rủi ro cần quản lý |
| --- | --- | --- |
| Gửi thông báo “invoice đã duyệt” | ID + status/event facts tối thiểu | Recipient authorization và nội dung email |
| Báo cáo tại thời điểm event | Snapshot field đã được phê duyệt | Integrity, data classification, retention |
| Thực hiện command approve | Load current resource/state và reauthorize | TOCTOU, consistency |
| Rebuild projection | Trusted event history có schema/provenance | Replay, tenant scope, version |
| Tạo export | Load authorized fields tại thời điểm export hoặc capability được giới hạn | Current permission, output/download policy |

**Không load lại dữ liệu bằng quyền service account rộng rồi serialize tất cả.** Consumer phải có field projection và action scope riêng.

## 17. Outbox pattern: phát event sau commit

Một lỗi phổ biến là publish event trước khi DB commit:

```text
1. Worker publish InvoiceApproved.
2. DB transaction rollback.
3. Consumer gửi email "Invoice đã duyệt".
4. DB vẫn submitted.
```

Đây là event sai về business outcome. **Transactional outbox** giải quyết bằng cách ghi trạng thái nghiệp vụ và event record trong cùng transaction:

```mermaid
flowchart TD
  A["Command handler + authorization Permit"] --> B["DB transaction"]
  B --> C["UPDATE invoice APPROVED"]
  B --> D["INSERT outbox InvoiceApproved"]
  C --> E["COMMIT"]
  D --> E
  E --> F["Outbox publisher"]
  F --> G["Broker"]
  G --> H["Authorized consumers"]
```

Nếu transaction rollback, cả business update và outbox record đều rollback. Publisher đọc outbox và gửi lại khi lỗi; vì broker có thể nhận duplicate, consumer vẫn phải idempotent.

### Outbox không tự bảo vệ quyền

- PEP/PDP vẫn phải kiểm trước command commit.
- Outbox publisher workload chỉ được publish đúng event/topic scope.
- Outbox record phải được tạo bởi trusted domain transaction, không cho client ghi trực tiếp.
- Event envelope phải gắn tenant/resource/version/decision evidence.
- Publisher không được biến một row do tenant khác tạo thành event có issuer tùy ý.
- Quyền đọc/retention/purge của bảng outbox cũng cần giới hạn.

## 18. Inbox, idempotency và chống xử lý lặp

Message broker thường cung cấp delivery semantics như at-least-once; cùng một event có thể tới nhiều lần. Không giả định handler chỉ chạy một lần.

Một inbox:

```sql
CREATE TABLE consumer_inbox (
  consumer_name TEXT NOT NULL,
  event_id UUID NOT NULL,
  tenant_id UUID NOT NULL,
  processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  outcome TEXT NOT NULL,
  PRIMARY KEY (consumer_name, event_id)
);
```

Ví dụ xử lý:

```ts
async function processOnce(
  tx: Transaction,
  consumerName: string,
  eventId: string,
  tenantId: string
) {
  const inserted = await tx.inbox.insertIfAbsent({
    consumerName,
    eventId,
    tenantId
  });
  if (!inserted) return { duplicate: true };
  return { duplicate: false };
}
```

`processOnce` phải chạy trong transaction thích hợp **cùng với business side effect**. Nếu đánh dấu processed trước khi gửi/ghi nhưng side effect thất bại, event có thể bị mất. Nếu side effect commit mà inbox không commit, event có thể bị xử lý lặp. Với side effect external (email/payment/API), cần idempotency key phía đích hoặc transactional workflow/reconciliation; inbox đơn lẻ không tạo exactly-once end-to-end.

### Idempotency không thay authorization

Một event đã xử lý thành công cho Bob không có nghĩa event tương tự từ Alice hoặc tenant khác được phép. Inbox key phải gắn consumer/event identity; business authorization vẫn được kiểm ở đúng boundary.

## 19. Replay, ordering và stale event

Replay hữu ích để phục hồi projection, nhưng cũng có thể:

- Tạo lại payment/email/export.
- Dùng policy cũ hoặc actor đã bị revoke.
- Đưa dữ liệu tenant khác vào projection.
- Ghi đè trạng thái mới bằng event cũ.
- Tái kích hoạt một command nguy hiểm.

### Phân biệt replay domain event và replay command

| Loại replay | Cách xử lý |
| --- | --- |
| Rebuild projection từ event đã commit | Xác minh nguồn event, tenant, sequence/version; side effect nên thuần/idempotent |
| Gửi lại notification | Idempotency theo event/recipient; kiểm recipient và policy nội dung |
| Replay command chưa thực hiện | Xác minh command provenance, expiry, current authority và current resource state |
| Re-run admin action | Cần authorization mới cho operator, scope và reason; không replay như service thường |
| Redrive DLQ | Kiểm loại message, tenant, age, consumer version và policy trước khi chạy lại |

### Ordering

Dùng `aggregateVersion` hoặc sequence có thẩm quyền để phát hiện event cũ/nhảy version. Partition key có thể hỗ trợ ordering trong một partition nhưng không bảo đảm thứ tự toàn hệ thống hay quyền tenant. Handler phải định nghĩa:

- Event version nhỏ hơn trạng thái đã xử lý: ignore/audit theo contract.
- Version kế tiếp: xử lý nếu hợp lệ.
- Version bị nhảy: buffer/retry/reconcile thay vì tự suy state.
- Cùng version nhưng event ID khác: phát hiện conflict hoặc producer bug.

## 20. Retry và dead-letter queue (DLQ)

Không phải lỗi nào cũng được retry như nhau:

| Lỗi | Xử lý gợi ý |
| --- | --- |
| Temporary broker/DB outage | Retry có backoff, giới hạn và jitter |
| PIP/PDP unavailable | Không side effect; retry theo SLA và policy |
| Permanent authorization Deny | Không retry vô hạn; audit/quarantine theo quy trình |
| Invalid signature/provenance | Reject/quarantine, điều tra nguồn gửi |
| Schema không hỗ trợ | DLQ/version migration; không bỏ validate |
| Resource đã đổi state | Conflict/business outcome; không tự lặp hành động cũ |
| Duplicate event | Idempotent no-op |
| Stale/out-of-order event | Buffer, ignore hoặc reconcile theo aggregate version |

### DLQ là nơi chứa dữ liệu nhạy cảm

- Chỉ workload/operator được ủy quyền mới đọc/redrive DLQ.
- Giới hạn tenant và event type; không cấp quyền xem mọi payload cho mọi support operator.
- Retention, encryption, masking và audit cho truy cập DLQ.
- Redrive phải giữ nguyên event ID/provenance, hoặc có metadata redrive mới được liên kết rõ.
- Không sửa payload bằng tay để biến Deny thành Permit.
- Khi redrive command, reauthorize theo policy; khi redrive domain event, xác minh commit provenance và consumer action.

**Không chuyển mọi authorization Deny vào retry vô hạn.** Nó có thể gây queue storm và lặp lại một hành động vốn không được phép.

## 21. Delegation và on-behalf-of trong event

Một service có thể thực hiện thay principal gốc. Khi đó cần mô tả chain:

```text
Human Alice
  -> API workload invoice-api
  -> approved command/decision reference
  -> worker invoice-worker
  -> downstream payment-service
```

Mỗi hop cần chứng minh:

- Workload caller đã xác thực.
- Principal gốc và effective actor được bind đúng.
- Action/resource/tenant/audience nằm trong scope delegation.
- Token/capability không bị dùng lại cho action khác hoặc tenant khác.
- Expiry/revocation và policy semantics được áp dụng theo loại message.
- Consumer không lấy quyền kỹ thuật rộng của mình để làm việc ngoài scope actor/delegation.

### Không gán mọi event cho system account

Nếu mọi event chỉ ghi `actor=system`, audit không thể truy vết ai đã yêu cầu hành động. Nếu mọi event chỉ ghi `actor=Alice`, lại không thấy workload nào đã thực sự xử lý. Nên giữ cả **principal/effective actor**, **producer workload** và **consumer workload**, cùng decision/correlation references cần thiết.

### Nested delegation

Nếu principal gốc ủy quyền qua nhiều cấp, event nên tham chiếu grant chain hoặc attestation đã được xác minh. Không chỉ ghi `delegatedBy` một tên người rồi coi đó là bằng chứng. Consumer phải xác minh grant chain còn hiệu lực khi policy yêu cầu; không ghép action/resource từ các grant khác đường.

## 22. Confused deputy trong worker

Một report worker có credential kỹ thuật đọc mọi tenant. Carol@org_a gửi event yêu cầu xuất invoice ở `org_b`. Worker chỉ kiểm workload credential và chạy query bằng quyền service account.

```text
Carol -> command queue: export invoice_b9@org_b
Worker identity: report-service (technical access across tenants)
Handler: trust workload only
Result: export data org_b for unauthorized caller
```

Đây là **confused deputy**: service dùng đặc quyền của mình để thực hiện yêu cầu không nằm trong quyền nghiệp vụ của caller.

Cách xử lý:

1. Xác thực workload, đồng thời xác minh actor gốc/command provenance.
2. Map action cố định như `invoice:export`.
3. Xác minh tenant/resource thật và current permission/capability.
4. Giới hạn query/DTO theo tenant/field.
5. Kiểm quyền của recipient/download consumer.
6. Audit cả caller, workload và resource; không dùng service admin làm actor duy nhất.

## 23. Consumer có quyền đọc event không đồng nghĩa được đọc database tùy ý

Một consumer `invoice-reporting` được consume event `InvoiceApproved` với các field `invoiceId` và `status`. Nó không tự được đọc:

- Vendor bank account.
- Private notes.
- Employee personal data.
- ACL/grant history.
- Attachment bytes.
- Các invoice khác cùng tenant.

Consumer cần capability riêng, ví dụ:

```text
service:invoice-reporting
  consume event: InvoiceApproved
  read fields: invoiceId, status, amountVnd
  tenant scope: assigned reporting tenants
  write target: reporting_projection
  forbidden: privateNotes, bankAccount, cross-tenant scan
```

Đây là minh họa least privilege. Nếu projection cần field khác, phải có approval/policy rõ, không mở toàn bộ DB role vì tiện code.

### Subscription filtering không phải authorization cuối

Broker filter theo tenant/type giúp giảm message không cần thiết, nhưng handler vẫn phải kiểm:

- Message thực sự thuộc topic/type được phép.
- Tenant/resource hợp lệ.
- Consumer có quyền dùng từng field/side effect.
- Message không bị forged/replayed theo đường không hợp lệ.

Không cho payload có `tenantId` tùy ý điều khiển partition/subscription để truy cập dữ liệu tenant khác.

## 24. Webhook và message từ hệ thống ngoài

Webhook bên ngoài có cùng bài toán nhưng boundary khác:

- Xác minh chữ ký theo secret/key của đúng sender và rotation policy.
- Kiểm timestamp/nonce hoặc delivery ID để chống replay theo contract.
- Allowlist event type và schema/version.
- Không tin `X-User-Id`, `tenantId`, `role` hoặc `authorized` trong payload.
- Ràng buộc sender tới integration/tenant/resource đã đăng ký.
- Tách authentication webhook khỏi business authorization.
- Xác minh callback URL/SSRF và không tự gọi URL trong payload nếu không có policy.
- Giới hạn retry/idempotency và audit.

Một webhook chữ ký hợp lệ chỉ chứng minh payload đến từ integration giữ khóa phù hợp; nó không tự cấp cho integration quyền thực hiện mọi action trên tenant.

## 25. Saga và compensation cũng cần authorization

Một saga có thể gồm:

```text
InvoiceApproved
  -> ReserveBudget
  -> SchedulePayment
  -> PaymentSettled
```

Nếu bước sau thất bại, saga có thể phát compensation:

```text
PaymentFailed
  -> ReleaseBudget
  -> MarkInvoicePaymentFailed
```

Compensation là một action mới, cần:

- Saga/workflow identity và event causation đáng tin.
- Service capability đúng action/tenant/resource.
- State transition hợp lệ, idempotency và version guard.
- Không cho một message giả mạo yêu cầu hoàn tiền hoặc xóa dữ liệu chỉ vì tên event giống compensation.
- Audit original action, failure, compensation decision và outcome.

**“Compensate” không phải bypass authorization.** Chỉ workflow/service được cấp quyền mới thực hiện compensation đã định nghĩa; operator can thiệp thủ công cần quy trình và authority riêng.

## 26. Cache invalidation và event-driven permission changes

Một hệ thống có thể phát:

```text
MembershipRevoked
DocumentGrantRevoked
TenantSuspended
PolicyVersionChanged
```

Consumer dùng event để invalidation cache/index:

- Xác minh event nguồn gốc và tenant/resource.
- Chỉ invalidation cache/projection mà workload được phép quản lý.
- Không dùng event revoke giả để xóa dữ liệu tenant khác hoặc làm gián đoạn dịch vụ.
- Nếu event đến trễ/mất, có reconciliation/version check; đừng xem event stream là nguồn hoàn hảo duy nhất.
- Cache authorization cần revision/expiry; event invalidation là hỗ trợ, không thay thế kiểm tra hiện hành ở PEP.

Nếu quyền bị revoke nhưng invalidation consumer lag, API nhạy cảm vẫn phải kiểm quyền theo consistency contract; không được dựa duy nhất vào cache đã stale.

## 27. Audit: decision, message delivery và business outcome

Một event-driven audit cần tách các giai đoạn:

| Giai đoạn | Ví dụ audit |
| --- | --- |
| Publish attempt | Producer/workload, topic, message type, tenant scope |
| Publish accepted/rejected | Broker result và ACL |
| Consume/delivery | Consumer group/workload, event ID, attempt |
| Provenance validation | Issuer, signature/attestation, schema, tenant, aggregate |
| Authorization decision | Subject, action, resource, context, policy version, Permit/Deny/Indeterminate |
| Business execution | Transaction ID, state before/after, version, outcome |
| Downstream action | Consumer capability, recipient/resource, data category, result |
| Retry/DLQ/replay | Operator/workload, reason, original event ID, redrive identity |

### Ví dụ audit decision

```json
{
  "eventType": "COMMAND_AUTHORIZATION",
  "commandId": "cmd_120",
  "requestId": "req_901",
  "producerWorkload": "invoice-api",
  "consumerWorkload": "invoice-worker",
  "actorPrincipalId": "user_bob",
  "tenantId": "org_a",
  "resourceType": "invoice",
  "resourceId": "invoice_a7",
  "action": "invoice:approve",
  "decision": "Permit",
  "policyVersion": "invoice-policy-v8",
  "enforcementOutcome": "COMMITTED",
  "aggregateVersion": 18
}
```

Đây là dữ liệu minh họa. Không ghi credential/token/private key hoặc toàn bộ payload nhạy cảm. `COMMITTED` chỉ được ghi sau khi transaction thật sự commit; PDP `Permit` nhưng transaction rollback phải có outcome khác.

### Bằng chứng không được để actor vi phạm tự sửa

Audit store, inbox, outbox và DLQ cần quyền đọc/ghi riêng. Worker xử lý nghiệp vụ không nên có quyền sửa/xóa lịch sử quyết định của chính nó. Có thể dùng append-only/WORM, tamper-evident digest hoặc lưu độc lập tùy yêu cầu; hash trong cùng DB mà cùng admin sửa được không tự bảo đảm bất biến.

## 28. Bảo vệ secret, PII và payload trong log

Không log nguyên message khi:

- Payload chứa email, phone, bank account, access token, session, private notes.
- Message có attachment/base64 hoặc nội dung document.
- DLQ chứa dữ liệu cá nhân/tài chính.
- Error serializer in toàn bộ object khi schema invalid.

Nên ghi event ID, schema, producer/consumer identity, tenant/resource reference tối thiểu, policy/decision reference và mã lỗi. Nếu điều tra cần nội dung, lưu payload ở kho có phân quyền, encryption, retention và audit riêng.

**Thông báo lỗi cho producer/consumer** không nên lộ ACL hoặc thông tin tenant khác. Lý do chi tiết thuộc audit nội bộ.

## 29. Ma trận lỗi và phản ứng

| Trường hợp | Phản ứng gợi ý | Side effect |
| --- | --- | --- |
| Workload không xác thực | Reject, security audit | Không |
| Producer không có publish ACL | Broker từ chối | Không |
| Consumer không có subscribe/consume ACL | Không giao hoặc reject | Không |
| Signature/provenance sai | Quarantine/DLQ và alert | Không |
| Schema/type/version không hỗ trợ | Reject/DLQ theo migration policy | Không |
| Tenant/resource mismatch | Reject/quarantine | Không |
| Command bị Deny | Permanent reject/audit | Không |
| PDP/PIP unavailable | Retry có giới hạn hoặc hold | Không |
| Domain event không có commit evidence | Không xử lý side effect | Không |
| Consumer thiếu capability downstream | Deny/quarantine theo contract | Không |
| Duplicate event | Idempotent no-op | Không lặp |
| Stale/out-of-order event | Buffer/ignore/reconcile | Không áp state sai |
| DB conflict | Retry có điều kiện hoặc dead-letter | Không commit một phần |
| Email/provider outage | Retry idempotent | Không gửi trùng |
| DLQ redrive không được phép | Reject và audit | Không |

Không dùng một catch-all:

```ts
// PHẢN MẪU: lỗi authorization cũng bị bỏ qua để tiếp tục.
try {
  await authorize(message);
} catch {
  // continue anyway
}
await performSideEffect(message);
```

**Fail closed:** lỗi khi xác minh authority/provenance không được biến thành cho phép. Tuy nhiên, cần phân biệt lỗi tạm thời để retry với Deny vĩnh viễn để tránh retry storm.

## 30. TypeScript: inbox và business commit cùng transaction

Một mẫu khái niệm:

```ts
async function handleDomainEvent(raw: unknown, workload: Workload) {
  const event = parseInvoiceApprovedEvent(raw);
  if (!event) throw new InvalidMessage("SCHEMA_INVALID");

  const verified = await eventVerifier.verifyCommittedEvent(event);
  if (!verified.valid) throw new InvalidMessage("PROVENANCE_INVALID");

  await db.transaction(async tx => {
    const claimed = await tx.inbox.insertIfAbsent({
      consumerName: "invoice-reporting",
      eventId: event.eventId,
      tenantId: verified.tenantId
    });
    if (!claimed) return;

    await brokerPolicy.requireConsume(
      workload.serviceId, "invoice.domain-events"
    );
    await servicePolicy.requirePermit({
      serviceId: workload.serviceId,
      action: "reporting:append-approved-invoice",
      tenantId: verified.tenantId,
      resourceId: verified.aggregateId
    });

    await reportingProjection.applyApprovedEvent(tx, {
      tenantId: verified.tenantId,
      invoiceId: verified.aggregateId,
      aggregateVersion: verified.aggregateVersion,
      eventId: event.eventId
    });
    await tx.auditOutcome({
      eventId: event.eventId,
      consumer: workload.serviceId,
      outcome: "COMMITTED"
    });
  });
}
```

Đây là pseudocode. Nếu broker ACL hoặc service policy gọi mạng ngoài transaction, không giữ DB transaction quá lâu; có thể thực hiện check trước, rồi recheck revision/guard trong transaction. Quan trọng là không ghi inbox thành processed khi side effect chưa commit. Với side effect external, cần outbox/idempotency/reconciliation phù hợp.

## 31. Ma trận kiểm thử Event handler authorization

Kiểm thử trên broker/test environment và dữ liệu giả lập được phép. Mỗi test cần xác minh cả **ack/retry/DLQ**, database, outbox/inbox, side effect và audit.

| # | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| 1 | Producer hợp lệ publish command type được phép | Broker accept |
| 2 | Producer không có publish ACL | Reject, không có event xử lý |
| 3 | Workload giả mạo tên producer trong payload | Không qua identity verification |
| 4 | Consumer không có consume ACL | Không được consume topic/group |
| 5 | Consumer có broker ACL nhưng thiếu business capability | Không side effect |
| 6 | Command actor Bob có quyền lúc xử lý | Có thể commit nếu state/context đủ |
| 7 | Bob bị revoke sau enqueue, trước commit | Deny theo current-time policy của bài |
| 8 | Actor ID trong payload khác provenance | Reject/quarantine |
| 9 | Tenant trong message khác tenant aggregate | Reject, không query/ghi tenant sai |
| 10 | Resource ID tồn tại ở tenant khác | Không chuyển scope để tìm resource |
| 11 | Command action bị sửa từ approve sang delete | Reject/schema/action mapping fail |
| 12 | Payload gửi `authorized=true` | Bỏ qua claim, vẫn đánh giá policy |
| 13 | Amount trong payload khác DB | Dùng nguồn authoritative theo policy |
| 14 | Invoice đã cancelled | Không commit approve |
| 15 | Creator tự approve | SoD Deny |
| 16 | Hạn mức reviewer không đủ | ABAC Deny |
| 17 | MFA/assurance không còn hợp lệ | Deny theo policy |
| 18 | PDP/PIP timeout | Indeterminate; không side effect |
| 19 | Domain event có outbox commit hợp lệ | Consumer xử lý theo capability riêng |
| 20 | Domain event giả khai `committed=true` | Không tin, provenance fail |
| 21 | Role actor bị revoke sau event commit | Không viết lại lịch sử; consumer vẫn check downstream authority |
| 22 | Consumer gửi private notes cho recipient không được xem | Deny/không gửi |
| 23 | Consumer workload không được gửi notification type | Deny |
| 24 | Recipient list do payload tự gửi | Không tin; load audience từ nguồn tin cậy |
| 25 | Event chứa access token/session cookie | Schema reject/redact; không log secret |
| 26 | Event schema version không hỗ trợ | Reject/DLQ theo migration policy |
| 27 | Event thiếu eventId/correlation/aggregate version bắt buộc | Invalid message |
| 28 | Tenant B event lọt vào consumer A | Không ghi projection/cache A |
| 29 | Duplicate eventId | Inbox dedupe; side effect không lặp |
| 30 | Same event delivered đồng thời hai consumer instance | Một commit theo idempotency guard |
| 31 | Event cũ có aggregateVersion thấp hơn | Không ghi đè state mới |
| 32 | Aggregate version nhảy | Buffer/reconcile, không tự đoán |
| 33 | Outbox transaction rollback | Không publish domain event |
| 34 | Publish thành công nhưng publisher chưa đánh dấu sent | Retry không gây business duplicate |
| 35 | Consumer crash sau side effect trước ack | Idempotency/outbox bảo vệ duplicate |
| 36 | Consumer crash sau inbox insert trước projection commit | Inbox và projection rollback cùng transaction |
| 37 | External email timeout | Retry có idempotency/provider key |
| 38 | Authorization Deny bị retry vô hạn | Không retry storm; permanent handling |
| 39 | DLQ operator không có scope tenant | Không đọc/redrive payload |
| 40 | DLQ redrive command sau revoke | Reauthorize, không dùng decision cũ |
| 41 | Replay domain event để rebuild projection | Verify provenance/version; side effect idempotent |
| 42 | Replay command cũ | Check expiry/current authority/resource state |
| 43 | Saga compensation event giả | Không gọi compensation |
| 44 | Service account rộng xử lý request tenant khác | Confused deputy test phải fail |
| 45 | Webhook signature sai hoặc replay | Reject/quarantine |
| 46 | Consumer dùng payload URL để gọi outbound | SSRF/allowlist protection |
| 47 | Permission-revoked event giả làm flush cache tenant khác | Reject theo producer/tenant scope |
| 48 | Event hợp lệ nhưng consumer thiếu field permission | Chỉ dùng field được phép |
| 49 | Audit ghi Permit nhưng DB rollback | Outcome không được là COMMITTED |
| 50 | Audit/outbox lỗi ở action bắt buộc | Theo policy fail closed/reconcile |
| 51 | Handler nhận message type lạ để dynamic dispatch | Reject, không gọi method tùy ý |
| 52 | Event payload có HTML/script độc hại trong notification | Output encode/sanitize đúng context |
| 53 | Consumer group dùng chung giữa tenant | Business tenant isolation vẫn enforce |
| 54 | Broker topic filter bỏ sót tenant | Consumer tự kiểm scope |
| 55 | DLQ chứa PII/secret | Encryption, masking, retention, access audit |
| 56 | Notification event hợp lệ nhưng recipient đã mất quyền xem nội dung | Không gửi nội dung/đường link ngoài quyền |

### Kiểm thử side effect sau Deny

Trước và sau message bị từ chối, kiểm tra:

- Invoice/status/version không đổi.
- Không có outbox domain event thành công.
- Không gửi payment, email, webhook hoặc file export trái quyền.
- Không tạo grant/ACL/job mới.
- Inbox không đánh dấu processed theo cách làm mất message nếu policy yêu cầu retry.
- Audit ghi decision/outcome đúng, không ghi nhầm `COMMITTED`.

## 32. Bài tập tình huống có lời giải

### Tình huống A — Broker ACL đúng nhưng user không có quyền

`invoice-api` được publish `invoice.commands` và `invoice-worker` được consume. Bob là viewer, gửi `ApproveInvoiceCommand`. Worker chỉ kiểm broker ACL rồi duyệt.

**Đáp án:** Sai. Broker ACL xác minh workload/topic, không chứng minh Bob có `invoice:approve`. Consumer phải xác minh command provenance, actor, tenant, resource, SoD, hạn mức, trạng thái và current authorization theo policy.

### Tình huống B — Role bị thu hồi sau enqueue

Bob được phép khi tạo command lúc 08:00, role bị thu hồi lúc 08:01, worker xử lý lúc 08:02. Bài này chọn semantics nào?

**Đáp án:** Reauthorize tại thời điểm commit. Worker từ chối command vì current authority không còn Permit. Nếu hệ thống chọn snapshot authorization tại enqueue, cần capability/attestation bất biến và policy revoke được công bố rõ; không dùng payload boolean.

### Tình huống C — Event hợp lệ nhưng actor đã rời công ty

Bob duyệt hợp lệ lúc 08:00; event được commit và outbox ghi cùng transaction. Bob bị disable lúc 08:05; reporting consumer nhận event lúc 08:06. Có nên bỏ event lịch sử không?

**Đáp án:** Không chỉ vì Bob hiện đã disable. Consumer xác minh event đã commit hợp lệ tại thời điểm gốc và thực hiện projection trong scope của mình. Nếu downstream action là gửi private content hoặc cấp quyền mới, kiểm current recipient/service policy riêng.

### Tình huống D — Payload khai tenant khác

Event ký bởi producer hợp lệ nhưng `tenantId=org_b` trong payload, còn aggregate thực tế thuộc org_a. Consumer nên làm gì?

**Đáp án:** Reject/quarantine và audit mismatch. Chữ ký xác minh nguồn/payload integrity không chứng minh producer có authority trên aggregate B hoặc A; cần ràng buộc tenant/resource theo nguồn dữ liệu có thẩm quyền.

### Tình huống E — Domain event giả committed

Producer gửi `InvoiceApproved` với field `committed=true` nhưng không có transaction/outbox/event-store record. Có được gửi email?

**Đáp án:** Không. Field do message khai không đủ. Event verifier phải xác minh bằng chứng commit từ outbox/event store hoặc attestation tin cậy; không có thì không side effect.

### Tình huống F — Duplicate delivery

Broker giao cùng event hai lần, notifier gửi hai email. Cần gì?

**Đáp án:** Inbox/idempotency key theo consumer + event ID + recipient hoặc provider idempotency. Ghi inbox và business outcome nhất quán; external provider cần hỗ trợ idempotency hoặc reconciliation.

### Tình huống G — Worker có quyền rộng

`report-worker` có DB credential đọc mọi tenant. Command của Carol@org_a yêu cầu xuất invoice B. Worker chỉ kiểm workload active.

**Đáp án:** Confused deputy. Cần xác minh actor/command, action `invoice:export`, tenant/resource thật, delegation/capability, field scope và download policy; workload credential không thay business authority.

### Tình huống H — DLQ redrive

Một command bị Deny được đưa vào DLQ. Operator admin muốn redrive sau một tuần, khi actor đã bị revoke. Có thể dùng decision lúc đầu?

**Đáp án:** Theo semantics của bài, command phải reauthorize current authority tại lúc thực thi. Operator cũng cần quyền redrive trong đúng tenant/scope và lý do audit. Không sửa payload để biến Deny thành Permit.

### Tình huống I — Saga compensation

Payment service nhận event giả `PaymentFailed` và tự phát lệnh hoàn tiền. Vì đây là compensation nên có được bỏ kiểm quyền không?

**Đáp án:** Không. Compensation là action mới, cần event provenance, saga causation, tenant/resource, state/version và service capability đúng. Event giả không được kích hoạt hoàn tiền.

## 33. Checklist triển khai Event handler authorization

- [ ] Phân biệt command, domain event, notification và integration event trong contract?
- [ ] Producer và consumer workload được authenticate bằng identity tin cậy?
- [ ] Broker ACL tách publish, subscribe/consume, admin, replay và DLQ?
- [ ] Business PEP vẫn kiểm action/resource/tenant/context ngoài broker ACL?
- [ ] Actor gốc/effective actor và workload identity được lưu riêng, provenance xác minh?
- [ ] Tenant/resource/aggregate/version được đối chiếu với nguồn dữ liệu có thẩm quyền?
- [ ] Event envelope có event ID, type/schema, producer, actor/decision reference, causation/correlation?
- [ ] Không tin `authorized`, `isAdmin`, `tenantId` hoặc `committed` tự khai trong payload?
- [ ] Command được reauthorize tại thời điểm commit hoặc dùng snapshot capability có semantics được định nghĩa rõ?
- [ ] Domain event đã commit được xác minh bằng outbox/event-store/attestation đáng tin?
- [ ] Consumer có quyền riêng cho downstream read/write/send/export; recipient được kiểm tra?
- [ ] Payload tối thiểu, không truyền token/cookie/secret hoặc toàn bộ raw entity?
- [ ] Outbox ghi cùng transaction với business state?
- [ ] Inbox/idempotency xử lý duplicate, crash và side effect external?
- [ ] Ordering/version/replay/stale event được định nghĩa?
- [ ] Retry phân biệt temporary failure, Deny, invalid provenance và conflict?
- [ ] DLQ/replay/redrive có scope tenant, operator identity, retention và audit?
- [ ] Saga compensation và cache invalidation có authorization riêng?
- [ ] Audit tách decision, delivery và committed outcome?
- [ ] Negative tests xác minh không DB mutation, outbox, email, payment, job hoặc export khi Deny?
- [ ] Consumer/producer/service account được cấp least privilege và không trở thành confused deputy?

## 34. Kết luận

**Event handler authorization** yêu cầu bảo vệ cả đường message lẫn hành động nghiệp vụ sau khi message được giao. Broker ACL xác định workload nào được publish/consume topic; **business authorization** vẫn phải xét principal/actor, action, resource, tenant và context. Với **command**, consumer đang thực hiện một action mới nên cần kiểm authority theo semantics tại thời điểm thực thi/commit. Với **domain event đã commit**, consumer xác minh provenance và quyết định tại thời điểm gốc, rồi kiểm quyền riêng cho downstream operation mà nó thực hiện.

Kết hợp **workload identity, verified event envelope, tenant binding, PEP/PDP/PIP, outbox/inbox, idempotency, replay/DLQ controls, transaction guard, data minimization, audit và test không-side-effect** sẽ giảm nguy cơ message giả, confused deputy, cross-tenant access và xử lý lặp. Đây là cách áp dụng **least privilege**, **deny by default** và **fail closed** cho hệ thống bất đồng bộ.
