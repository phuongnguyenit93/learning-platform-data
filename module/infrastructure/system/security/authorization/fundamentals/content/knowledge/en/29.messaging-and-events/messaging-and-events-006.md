# Command authorization: Phân quyền khi gửi và thực thi lệnh qua message

Trong một hệ thống đặt hàng, nhân viên An có thể xem đơn `O-42` nhưng không có quyền **phê duyệt**. REST API `POST /orders/O-42/approve` đã chặn An bằng permission `order:approve`. Tuy nhiên, nếu An gửi được message `{"type":"ApproveOrder","orderId":"O-42","requestedBy":"manager"}` tới hàng đợi mà worker dùng service account để duyệt ngay, An vẫn đạt được kết quả trái quyền. Lỗ hổng không nằm ở tên broker hay giao thức HTTP: **cùng một hành động nghiệp vụ đã đi vòng qua điểm phân quyền**.

**Command authorization** là việc xác minh **ai có thẩm quyền yêu cầu và thực hiện một command cụ thể trên một resource cụ thể**, trong đúng tenant, trạng thái và ngữ cảnh — **trước khi command tạo side effect**. Trong kiến trúc message/event-driven, quyết định này phải được giữ nhất quán từ **điểm nhận yêu cầu**, qua **queue**, đến **consumer/handler thực thi**; message tự khai `userId` hoặc đến từ một hàng đợi “nội bộ” không tự là bằng chứng quyền.

Bài thuộc chương **Message và event** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Bài kết hợp mô hình **subject – action – resource – context**, RBAC/ABAC, quyền theo đối tượng và tenant, thực thi tại server, quản lý policy, audit và kiểm thử BFLA/BOLA. Trọng tâm không phải cách cấu hình một broker cụ thể mà là **hợp đồng phân quyền của command** trong các luồng bất đồng bộ, retry, schedule, automation và event consumer.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **command**, **event**, **query** và **message envelope**; giải thích vì sao một event đã xảy ra không tự cấp quyền phát command mới.
2. Xác định **actor thực tế**, **principal nguồn**, **producer**, **consumer**, **action**, **resource**, **tenant** và **ngữ cảnh** của một command.
3. Thiết kế kiểm tra quyền **khi tiếp nhận** và **ngay trước lúc thực thi**, có hợp đồng rõ về độ mới, grant và thay đổi quyền giữa hai thời điểm.
4. Phân biệt quyền của **service identity** với quyền nghiệp vụ của người dùng; ngăn confused deputy và command injection qua queue.
5. Tạo command envelope đáng tin mà không dùng `requestedBy`, `role`, `tenantId` hay `authorized=true` do client tự khai.
6. Kết hợp permission chức năng, RBAC/ABAC, owner/ACL, tenant, trạng thái, hạn mức và **conditional write** để chống BFLA/BOLA/TOCTOU.
7. Áp dụng idempotency, deduplication, transaction/outbox, retry, dead-letter queue, audit và bộ kiểm thử âm tính cho message pipeline.

## 2. Command khác event và query

Ba loại tương tác thường gặp:

| Loại | Ví dụ | Ý nghĩa | Câu hỏi phân quyền |
|---|---|---|---|
| **Command** | `ApproveOrder(O-42)` | **Yêu cầu** hệ thống thực hiện một hành động; có thể bị từ chối | Ai được phép yêu cầu `order:approve` trên O-42? |
| **Event** | `OrderApproved(O-42)` | **Sự kiện đã xảy ra** sau khi nghiệp vụ hợp lệ được commit | Ai được phép phát/sử dụng event? Consumer có thẩm quyền cho side effect tiếp theo không? |
| **Query** | `GetOrder(O-42)` | Yêu cầu đọc dữ liệu | Ai được đọc O-42, những field nào? |

Command thường ở dạng mệnh lệnh, ví dụ `TransferOwnership`, `RefundPayment`, `DeleteReport`. Event là sự thật lịch sử theo hợp đồng nguồn, ví dụ `OwnershipTransferred`, `PaymentRefunded`, `ReportDeleted`. **Đặt tên message là event không biến việc yêu cầu side effect thành hành động đã được authorize**.

Một sự kiện `InvoiceSubmitted` có thể khiến workflow nội bộ đề xuất một command `NotifyApprover`. Consumer vẫn cần biết mình có quyền **gửi thông báo đúng người nhận** và chỉ kèm dữ liệu được phép; một event từ producer chưa tin cậy không được biến thành “lệnh quản trị”.

### Vì sao cần tách command khỏi event?

```text
User An ── ApproveOrder? ──▶ Command handler ──▶ Policy
                                      │
                               Permit + DB commit
                                      │
                                      ▼
                              OrderApproved event
                                      │
                                      ▼
                              Notification consumer
```

Nếu gửi `OrderApproved` **trước** khi kiểm quyền hoặc trước khi transaction commit, consumer có thể phát thông báo, gửi tiền hoặc cập nhật index về một trạng thái **chưa bao giờ hợp lệ**. Hệ thống nên phát event dựa trên **commit thật**, thường bằng transactional outbox.

## 3. Những danh tính trong một command

Với command `ApproveOrder` được xử lý qua queue, cần phân biệt:

| Danh tính/thành phần | Ví dụ | Chứng minh điều gì? |
|---|---|---|
| **Actor** | `user:mai` | Ai thực sự khởi tạo hành động, do authn ở ingress xác minh |
| **Principal nguồn** | `user:mai` hoặc user được ủy quyền theo hợp đồng | Quyền nghiệp vụ cần đánh giá theo subject nào |
| **Producer service** | `order-api` | Service nào **đã publish** message vào broker |
| **Consumer/worker** | `order-approval-worker` | Workload nào thực thi command |
| **Grant/authorization intent** | `intent:cmd-873` | Bằng chứng server đã ghi nhận phạm vi yêu cầu; **không tự là Permit vĩnh viễn** |
| **Resource owner/assignee** | `order.ownerId`, `order.approverId` | Object-level rule từ database |
| **Tenant** | `alpha` | Ranh giới membership, permission và tài nguyên |

Trong lệnh do user yêu cầu, **producer identity và actor identity khác nhau**: `order-api` có quyền publish message không có nghĩa Mai có quyền duyệt đơn. Tương tự, consumer dùng credential kỹ thuật để ghi database **không đồng nghĩa** có quyền đại diện mọi người dùng trong tenant.

### Hai kiểu principal phải được đặc tả khác nhau

1. **User-initiated command:** user đăng nhập khởi tạo command. Kiểm permission của user và object trong tenant; nếu xử lý sau, xác định có cần kiểm lại trạng thái user/grant.
2. **System-initiated command:** một automation được cấp quyền riêng, ví dụ `svc:retention` xóa bản ghi hết hạn theo chính sách lưu trữ. Kiểm **system principal**, action, resource/tenant scope, trạng thái và policy của job. Không gán giả `userId=admin` để né kiểm.

Khi có **delegation/impersonation**, giữ cả **actor thực tế** và **original principal/effective user** cùng bằng chứng được cấp; command không được làm mất truy vết hai danh tính.

## 4. Cái gì trong message là dữ liệu, cái gì là bằng chứng?

Một client có thể đề xuất:

```json
{
  "command": "ApproveOrder",
  "orderId": "O-42",
  "tenantId": "alpha",
  "requestedBy": "user:mai",
  "role": "approver",
  "authorized": true
}
```

**Không một trường nào trong JSON trên tự chứng minh thẩm quyền**. Client có thể sửa `requestedBy`, `role` hoặc `tenantId`. Ngay cả khi message được broker gửi tới consumer qua TLS, TLS chỉ bảo vệ đường truyền; quyền truy cập broker và thẩm quyền nghiệp vụ vẫn là hai việc khác nhau.

Một thiết kế khác biệt là: **server đáng tin** xác thực request gốc, quyết định action/scope, lưu **command intent** có nguồn gốc kiểm chứng được, rồi publish một tham chiếu:

```json
{
  "messageType": "order.approve.requested.v1",
  "commandId": "cmd-873",
  "intentRef": "intent-873",
  "schemaVersion": 1,
  "correlationId": "req-588"
}
```

Các trường này là **con trỏ**, không phải permission. Consumer vẫn phải xác minh message đến qua kênh có quyền publish, tải **intent do server tạo** từ store đáng tin, đối chiếu action/resource/tenant/actor/version và kiểm authorization theo hợp đồng thời điểm thực thi. Nếu một actor có thể đẩy trực tiếp message tới broker, broker ACL và cả handler phải ngăn họ tạo ra hoặc dùng tham chiếu trái phép.

### Không tin tên trường, ID hay chữ ký tự khai

- `role:"admin"` không có giá trị nếu không đến từ entitlement service.
- `userId`/`onBehalfOf` trong payload không thay thế identity/authorization proof.
- `tenantId` chỉ là **yêu cầu scope** cho đến khi được kiểm membership và resource tenant.
- `signature` tự khai trong JSON không có ý nghĩa nếu consumer không xác minh cryptography, issuer, audience, expiry và payload binding.
- `commandId` khó đoán giúp chống suy đoán nhưng **không tự cấp quyền**. Một ID hợp lệ có thể bị replay/forward.
- `authorizedAt` lưu thời điểm quyết định cũ **không phải** bằng chứng quyền còn tồn tại khi worker thực thi.

## 5. Mô hình quyết định: Subject – Action – Resource – Context

Một `ApproveOrder` có thể được đánh giá như sau:

```text
Subject:
  user:mai, active, verified identity, membership @alpha
Action:
  order:approve       // do command type/server handler chọn
Resource:
  order:O-42, tenantId=alpha, status=submitted,
  createdById=user:an, assignedApproverId=user:mai, version=8
Context:
  verified tenant=alpha, entitlement revision, grant/intent validity,
  approval limit, policy version, thời điểm thực thi

Permit khi:
  caller/consumer identity và command intent đáng tin
  AND subject/principal phù hợp scope của intent
  AND có permission order:approve trong tenant alpha
  AND order.tenantId == verified tenant alpha
  AND order.assignedApproverId == subject.id
  AND order.status == submitted
  AND order.createdById != subject.id   // maker-checker nếu chính sách yêu cầu
  AND order.amount <= subject.approvalLimit
  AND ngữ cảnh assurance/approval/grant phù hợp
  AND không có Deny/Indeterminate chưa xử lý
```

**Function-level authorization** ngăn viewer dùng command approve; **object-level authorization** ngăn approver duyệt đơn không được phân công; **tenant isolation** chặn cross-tenant; **ABAC/workflow** chặn maker-checker, hạn mức, state; **conditional write** chặn thay đổi đồng thời.

### Quyền tạo command khác quyền thực thi một action trong tương lai

API nhận `POST /orders/O-42/approve-request` có thể **kiểm và chấp nhận intent**, rồi trả `202 Accepted`. Điều đó chỉ nghĩa là **yêu cầu đã được tiếp nhận**, chưa nghĩa đơn đã được duyệt. Consumer có thể từ chối khi role hoặc state thay đổi trước lúc chạy. UI cần trạng thái job/command `queued/processing/applied/rejected`, không trình bày `202` như `OrderApproved`.

## 6. Kiểm tra hai thời điểm: Lúc nhận và lúc thực thi

Hai thời điểm có mục đích khác nhau:

| Thời điểm | Kiểm tra cần thực hiện | Kết quả/giới hạn |
|---|---|---|
| **Ingress (nhận yêu cầu)** | Xác thực actor, permission chức năng, tenant, resource/owner/ACL, schema, quota, rate limit | Chỉ tạo intent/job hợp lệ; không tạo queue spam trái quyền |
| **Consumer (thực thi)** | Xác thực nguồn intent, worker identity, action/resource canonical, grant còn hiệu lực, permission hiện hành hoặc authorized snapshot, state/version/tenant | Chỉ commit side effect khi thỏa hợp đồng |

**Không mặc định phải có một HTTP session còn sống tới lúc worker chạy.** Ví dụ job được người dùng cấp phép chạy ban đêm có thể hợp lệ **không có tab đăng nhập** nếu dùng một **grant/snapshot được phát hành hợp lệ**, có scope và expiry rõ, theo policy cho offline execution. Ngược lại, nếu hệ thống áp **current authority**, worker phải đánh giá lại actor active, membership, entitlement và resource hiện hành, kể cả request từng được phép lúc enqueue.

### Ba mô hình quyền tại thời điểm thực thi

| Mô hình | Ý nghĩa | Rủi ro/cách kiểm soát |
|---|---|---|
| **Reauthorize current authority** | Đọc trạng thái subject và quyền hiện hành tại T-execute | Cần consistency/timeout strategy; command có thể bị Deny sau khi được nhận |
| **Bounded authorization grant** | Issuer cấp chứng cứ phạm vi nhỏ, hết hạn, có thể revoke; handler kiểm grant lúc chạy | Phải bind actor/tenant/action/resource/audience, kiểm revocation và TTL |
| **Approved immutable workflow/snapshot** | Quyết định được duyệt theo quy trình, worker thực thi trong phạm vi snapshot | Policy phải cho phép, proof chống giả mạo, hạn chế thời gian, ngăn replay và đảm bảo state hiện hành vẫn hợp lệ |

Không dùng “quyền ở thời điểm enqueue” như mặc định **vô thời hạn**. Cần viết rõ **nguồn thẩm quyền sống bao lâu**, có bị vô hiệu khi owner/tenant/role đổi không, và ai được quyền thu hồi hoặc hủy command.

## 7. PEP/PDP/PIP/PAP trong pipeline command

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Client
    participant A as API / Ingress PEP
    participant P as PDP / PIP
    participant I as Intent store / Outbox
    participant B as Broker
    participant W as Worker / Command PEP
    participant D as Domain DB
    U->>A: POST /orders/O-42/approve-request
    A->>A: Authn actor; action order:approve; validate request
    A->>P: CanRequestApprove(actor, O-42, tenant)?
    P-->>A: Permit / Deny / Indeterminate
    alt Permit
        A->>I: Lưu intent đã scope + outbox trong transaction
        A-->>U: 202 Accepted + commandId
        I-->>B: Outbox publisher gửi command reference
        B-->>W: Delivery (có thể trùng/đến muộn)
        W->>W: Xác minh nguồn + tải intent đáng tin + idempotency
        W->>P: Reauthorize/verify bounded grant + state hiện hành
        P-->>W: Permit / Deny / Indeterminate
        alt Permit và conditional write thành công
            W->>D: Approve order theo tenant/state/approver/version
            D-->>W: Commit + outbox OrderApproved
        else Deny hoặc stale
            W->>D: Ghi trạng thái rejected/conflict, không approve
        end
    else Không Permit
        A-->>U: Từ chối; không tạo intent có tác dụng
    end
```

- **Ingress PEP:** chặn request chưa đủ quyền, tạo intent scope hẹp, không cho client tự dựng trusted context.
- **Consumer/command PEP:** trước side effect, kiểm lại quyền/nguồn grant; **broker không thay PEP**.
- **PDP:** đánh giá actor, action, resource, context, policy combination; trả `Permit`, `Deny` hoặc `Indeterminate`.
- **PIP:** trả actor status, membership, permission, grant, owner/ACL, resource state và revision từ nguồn có thẩm quyền.
- **PAP:** quản lý permission catalog, những system command được phép, delegation, thời hạn proof, rule của retry và policy version.

Nếu worker chỉ thấy `commandId` nhưng intent store không truy cập được, không được “tự dựng intent” từ payload rồi cho phép. Đó là tình huống **chưa thể chứng minh quyền**; áp fail closed, retry có kiểm soát hoặc đưa vào hàng đợi cần xử lý tùy nguyên nhân.

## 8. Thiết kế command intent và message envelope

Một contract phải tách **ý định nghiệp vụ** khỏi **chứng cứ quyền** và **metadata vận chuyển**:

| Trường | Ví dụ | Quy tắc bảo mật |
|---|---|---|
| `commandId` | `cmd-873` | ID server sinh; dùng cho idempotency và audit, không phải permission |
| `type/action` | `ApproveOrder` / `order:approve` | Server định nghĩa; handler không nhận action tự do để downgrade guard |
| `actorId` | `user:mai` | Lấy từ authn ở ingress, khóa trong intent server-side |
| `tenantId` | `alpha` | Membership xác minh; resource thật cũng phải cùng tenant |
| `resourceId/type` | `O-42` / `order` | Đối tượng canonical được load từ domain service |
| `purpose` | `approval-workflow` | Có thể cần policy theo purpose, không tin reason client nhập |
| `issuedBy/audience` | `order-api` / `order-approval-worker` | Chỉ service được phép phát, đúng consumer được nhận |
| `createdAt/expiresAt` | Timestamp server | Command cũ/hết hạn không tự có hiệu lực |
| `expectedVersion` | `8` | Chống lệnh apply khi resource đã đổi trong lúc chờ |
| `authzMode` | `current-authority` | Định nghĩa có recheck hay dùng scoped grant/snapshot |
| `grantRef` | `null` hoặc ID đã xác minh | Khi có offline grant, kiểm issuer, scope, TTL, revocation |
| `status` | `queued/processing/applied/rejected` | Điều khiển retry/duplicate; có trạng thái bền vững |
| `correlation/causation` | `req-588` | Truy vết request/event nguồn; không cấp quyền |

Ví dụ **intent lưu tại server**:

```json
{
  "id": "cmd-873",
  "action": "order:approve",
  "actorId": "user:mai",
  "tenantId": "alpha",
  "resourceType": "order",
  "resourceId": "O-42",
  "issuedBy": "order-api",
  "audience": "order-approval-worker",
  "createdAt": "2026-11-28T09:10:00Z",
  "expiresAt": "2026-11-28T09:20:00Z",
  "expectedResourceVersion": 8,
  "authzMode": "current-authority",
  "grantRef": null,
  "policyVersionAtRequest": "orders-v4",
  "status": "queued"
}
```

Ví dụ dùng ngày cố định để đọc hiểu; **đây không phải thời điểm hiệu lực mặc định cho hệ thống**. Worker phải dùng clock server, giải mã/validate dữ liệu runtime và tra cứu trạng thái intent tại nguồn. Không lưu bearer token/refresh token của Mai trong hàng đợi chỉ để chứng minh đã đăng nhập.

### Một số phương án chuyển thẩm quyền qua queue

**Phương án A – trusted intent reference:** broker gửi `commandId`. Worker đọc DB/server lưu intent được API cấp sau authz, sau đó **recheck**. Thích hợp khi cần thu hồi nhanh và có quyền truy cập nguồn quyền hiện hành.

**Phương án B – authorization grant được phát bởi issuer:** worker xác minh một grant bound với actor, action, resource, tenant, audience và thời hạn; có cơ chế revoke/introspection. Thích hợp cho job offline có chính sách cho phép.

**Phương án C – signed assertion/snapshot:** có thể dùng khi dịch vụ phân tán và quyết định cần bảo toàn trong một khoảng thời gian, **nhưng** cần định nghĩa issuer, algorithm, audience, replay protection, field binding, max TTL và status thu hồi. Không coi JWT hợp chữ ký tự động là permission trên object hiện hành.

Không có một mô hình phù hợp với mọi trường hợp. Điều tối quan trọng là **hợp đồng thẩm quyền** có thể kiểm chứng tại lúc commit.

## 9. TypeScript: Policy thuần cho command ApproveOrder

Ví dụ chọn **current-authority** và một actor người dùng. API ingress chỉ cấp intent nếu có quyền lúc nhận; worker tải intent server-side rồi kiểm quyền **lại** khi thực thi. Command phải do `order-api` phát hành cho `order-approval-worker`, không có grant ủy quyền nhiều tầng. Đây là policy mẫu, không tự bao phủ tất cả hệ thống.

### 9.1. Dữ liệu được xác minh

```ts
type Action = "order:read" | "order:approve";

type ApproverFacts = Readonly<{
  id: string;
  active: boolean;
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly Action[]>>;
  approvalLimitMinorByTenant: Readonly<Record<string, number>>;
}>;

type VerifiedSession = Readonly<{
  subjectId: string;
  activeTenantId: string;
  valid: boolean;
  recentMfa: boolean; // do IdP/session authority xác minh
}>;

type Order = Readonly<{
  id: string;
  tenantId: string;
  createdById: string;
  assignedApproverId: string;
  status: "draft" | "submitted" | "approved" | "cancelled";
  amountMinor: number;
  version: number;
}>;

type CommandIntent = Readonly<{
  id: string;
  actorId: string;
  tenantId: string;
  resourceType: "order";
  resourceId: string;
  action: "order:approve";
  issuedBy: "order-api";
  audience: "order-approval-worker";
  authzMode: "current-authority";
  createdAtMs: number;
  expiresAtMs: number;
  expectedResourceVersion: number;
  policyVersionAtRequest: string;
  status: "queued" | "processing" | "applied" | "rejected";
}>;

type Decision = Readonly<{
  effect: "Permit" | "Deny" | "Indeterminate";
  reason: string;
}>;

const deny = (reason: string): Decision => ({ effect: "Deny", reason });
const uncertain = (reason: string): Decision =>
  ({ effect: "Indeterminate", reason });
const permit = (): Decision =>
  ({ effect: "Permit", reason: "order_approval_permitted" });

function decideOrderApproval(
  actor: ApproverFacts,
  order: Order,
  tenantId: string,
): Decision {
  if (!actor.id || !order.id || !order.tenantId ||
      !order.createdById || !order.assignedApproverId ||
      !Array.isArray(actor.memberTenantIds) ||
      !Number.isSafeInteger(order.amountMinor) || order.amountMinor < 0 ||
      !Number.isSafeInteger(order.version) || order.version < 0)
    return uncertain("required_attribute_invalid");

  if (!actor.active || !actor.memberTenantIds.includes(tenantId) ||
      order.tenantId !== tenantId)
    return deny("actor_or_tenant_not_eligible");

  const permissions = actor.permissionsByTenant[tenantId];
  const limit = actor.approvalLimitMinorByTenant[tenantId];
  if (!Array.isArray(permissions) ||
      !Number.isSafeInteger(limit) || limit < 0)
    return uncertain("entitlement_or_limit_unavailable");
  if (!permissions.includes("order:approve"))
    return deny("function_permission_missing");

  if (order.status !== "submitted")
    return deny("order_not_submitted");
  if (order.assignedApproverId !== actor.id)
    return deny("not_assigned_approver");
  if (order.createdById === actor.id)
    return deny("maker_checker_violation");
  if (order.amountMinor > limit)
    return deny("approval_limit_exceeded");

  return permit();
}
```

Hàm `decideOrderApproval` gồm **permission theo tenant + action**, object-level assignee, state, maker-checker và hạn mức. Phép kiểm ở đây chưa phải authentication; **actor facts phải được PIP lấy từ nguồn tin cậy**. Trong sản phẩm nhiều tiền tệ, hạn mức phải được kiểm theo đồng tiền/đơn vị tương ứng; không so số tiền của các currency khác nhau chỉ vì cùng là integer minor units.

### 9.2. Kiểm tra tại ingress và lúc worker dùng intent

```ts
const MAX_COMMAND_AGE_MS = 10 * 60_000;
const CURRENT_POLICY_VERSION = "orders-v4";

function authorizeEnqueueApprove(
  actor: ApproverFacts,
  session: VerifiedSession,
  order: Order,
): Decision {
  if (!session.valid || !session.recentMfa ||
      session.subjectId !== actor.id)
    return deny("ingress_session_or_mfa_invalid");
  return decideOrderApproval(actor, order, session.activeTenantId);
}

function authorizeExecuteApprove(
  actor: ApproverFacts,
  intent: CommandIntent,
  order: Order,
  nowMs: number,
): Decision {
  if (!Number.isFinite(nowMs) ||
      !Number.isFinite(intent.createdAtMs) ||
      !Number.isFinite(intent.expiresAtMs))
    return uncertain("invalid_time");
  if (intent.issuedBy !== "order-api" ||
      intent.audience !== "order-approval-worker" ||
      intent.authzMode !== "current-authority" ||
      intent.action !== "order:approve" ||
      intent.resourceType !== "order" ||
      intent.resourceId !== order.id ||
      intent.actorId !== actor.id ||
      intent.tenantId !== order.tenantId)
    return deny("command_binding_mismatch");

  if (intent.status !== "queued" && intent.status !== "processing")
    return deny("intent_not_executable");
  if (intent.createdAtMs > nowMs ||
      nowMs >= intent.expiresAtMs ||
      intent.expiresAtMs - intent.createdAtMs > MAX_COMMAND_AGE_MS)
    return deny("command_expired");

  // Chiến lược ví dụ: policy cũ không tự được tiếp tục áp dụng.
  if (intent.policyVersionAtRequest !== CURRENT_POLICY_VERSION)
    return deny("intent_policy_version_obsolete");
  if (!Number.isSafeInteger(intent.expectedResourceVersion) ||
      intent.expectedResourceVersion !== order.version)
    return deny("resource_version_changed");

  // Không đòi browser session còn mở khi job chạy: sử dụng current
  // user authority và nguồn thẩm quyền của intent, không refresh token cũ.
  return decideOrderApproval(actor, order, intent.tenantId);
}
```

**Tại ingress**, worker hoặc API không dùng cờ `mfa:true` từ payload: `recentMfa` chỉ đến từ IdP/session authority. **Tại execution**, ví dụ chọn kiểm quyền current authority, không phụ thuộc session browser còn mở. Nếu action yêu cầu user presence **ngay lúc thực thi** (ví dụ phê duyệt chi rất lớn), mô hình này **chưa đủ**; cần thời hạn grant ngắn, step-up/approval hoặc đổi sang synchronous operation theo chính sách.

### 9.3. Các bất biến của authorization

| Bất biến | Bước thực thi |
|---|---|
| Actor đã xác minh tại ingress | `VerifiedSession.subjectId == actor.id` |
| Người dùng có permission `order:approve` tại tenant thật | `permissionsByTenant[tenant]` từ PIP |
| Đơn được phân công, không do actor tự tạo | `assignedApproverId`, `createdById` từ DB |
| Command chỉ đến từ issuer và tới audience đúng | `issuedBy`/`audience` **được xác minh tại lớp adapter**, không tự tin vì có chuỗi đúng |
| Command không bị sửa resource/tenant/action | Intent từ store server và exact binding trong `authorizeExecuteApprove` |
| Quyền bị thu hồi trước execution không được dùng | `decideOrderApproval` đọc entitlements hiện hành theo cam kết độ mới |
| Command cũ không chạy mãi | Timestamp/TTL, policy version và trạng thái intent |
| Order thay đổi trong khi chờ không được duyệt mù | `expectedResourceVersion` và predicate tại DB lúc ghi |

**Không dùng type assertion `as CommandIntent` để tin message broker.** Đầu vào từ queue/DB/service đều phải runtime-validate; chỉ adapter có thẩm quyền mới đánh dấu đã verified. Dấu `issuedBy="order-api"` trong dữ liệu **chỉ có ý nghĩa** khi bản ghi được tạo bởi nguồn đáng tin hoặc kèm chứng cứ issuer đã được kiểm.

## 10. Ingress PEP: Tạo intent thay vì cấp quyền cho payload

Controller sau minh họa đường HTTP nhận yêu cầu. Handler không cho client chọn `actorId`, `action`, `tenantId`, `approverId` hoặc `status`. Nó chỉ nhận ID đơn hàng, các tham số nghiệp vụ hợp lệ và một idempotency key có ràng buộc owner/scope.

```ts
// Pseudocode: helper đến từ framework, authn service và repositories.
async function requestOrderApproval(req: HttpRequest) {
  const session = await requireVerifiedUserSession(req);
  const actor = await subjectPip.loadCurrentFacts(session.subjectId);
  const orderId = validateOrderId(req.params.orderId);
  const order = await orders.getInTenant(
    orderId, session.activeTenantId,
  );
  if (!actor || !order) return genericNotFoundOrDenied();

  const decision = authorizeEnqueueApprove(actor, session, order);
  await auditDecision({
    actorId: actor.id, action: "order:approve",
    tenantId: session.activeTenantId, resourceId: order.id,
    decision, requestId: req.requestId,
  });
  if (decision.effect !== "Permit") return denyOrUnavailable(decision);

  // Trong transaction: ràng buộc request identity/action/scope;
  // kiểm lại revision cần thiết và lưu intent + outbox nhất quán.
  const command = await intents.createAndPublishViaOutbox({
    actorId: actor.id,
    action: "order:approve",       // SERVER chọn, không từ body
    tenantId: session.activeTenantId,
    orderId: order.id,
    expectedVersion: order.version,
    authorizationMode: "current-authority",
    idempotencyKey: validateIdempotencyKey(req),
    maxDurationMs: MAX_COMMAND_AGE_MS,
  });
  return command.created
    ? accepted({ commandId: command.id, state: "queued" })
    : conflictOrExistingCommand(command);
}
```

Đây là **pseudocode**, không phải hàm được cung cấp sẵn bởi nền tảng. Lời gọi `createAndPublishViaOutbox` phải xử lý race/version và idempotency; nếu chỉ thực hiện nhiều thao tác rời rạc như insert intent, publish broker rồi commit, có thể sinh “ghost command” hoặc mất lệnh. Nếu audit trước side effect là nghĩa vụ bắt buộc, lỗi ghi audit không được bỏ qua để enqueue.

### 202 Accepted không phải chứng từ đã duyệt

Response `202 Accepted` chỉ xác nhận đã chấp nhận **xử lý bất đồng bộ** theo hợp đồng. Client có thể dùng `GET /commands/:id` để xem tiến độ, nhưng endpoint này cũng cần **object-level authorization trên command intent/job**. Biết `commandId` không được cho người khác xem actor, order, amount hoặc thông tin lỗi nhạy cảm.

## 11. Consumer PEP: Mỗi delivery phải qua authorization

Worker chỉ nhận tham chiếu; **mọi delivery**, kể cả retry, phải tra cứu intent hợp lệ và xác minh actor/resource/policy. Luồng minh họa:

```ts
// Pseudocode: broker transport đã xác minh nguồn publish và message schema.
async function handleApproveCommand(message: BrokerMessage) {
  const commandId = validateCommandId(message.commandId);
  const intent = await intentStore.loadVerified(commandId);
  if (!intent) return rejectUntrustedOrMissingCommand(commandId);

  // Duplicate delivery: không lặp lại thao tác đã commit.
  if (intent.status === "applied")
    return acknowledgeAlreadyApplied(intent.id);
  if (intent.status === "rejected")
    return acknowledgeTerminalRejection(intent.id);

  // Không dùng actorId/tenantId do message tự khai.
  const actor = await subjectPip.loadCurrentFacts(intent.actorId);
  const order = await orders.getInTenant(
    intent.resourceId, intent.tenantId,
  );
  if (!actor || !order)
    return markCommandDeniedWithoutEffects(intent.id);

  const decision = authorizeExecuteApprove(
    actor, intent, order, Date.now(),
  );
  await auditDecision({
    actorId: actor.id,
    action: "order:approve",
    tenantId: intent.tenantId, resourceId: order.id,
    commandId: intent.id, decision,
  });

  if (decision.effect === "Indeterminate")
    return retryOrParkWithoutEffects(intent.id);
  if (decision.effect !== "Permit")
    return markCommandDeniedWithoutEffects(intent.id);

  // Phải là transaction/atomic operation; intent lock/idempotency
  // cùng conditional write và event outbox. Không chỉ updateById.
  return commandTransaction.applyApprovalIfCurrent({
    commandId: intent.id,
    tenantId: intent.tenantId,
    orderId: order.id,
    actorId: actor.id,
    expectedOrderVersion: order.version,
    authorizedMaxAmountMinor:
      actor.approvalLimitMinorByTenant[intent.tenantId],
  });
}
```

Đoạn mã **không được copy nguyên thành production**: các adapter chưa hiện thực xác thực message/issuer, validation, lock, quyền hệ thống, tenant active, timeouts và transaction. Nó nêu chốt bảo mật **trước side effect**. Kiểm tra trạng thái terminal ở trên là tối ưu hóa; transaction/lock **vẫn phải kiểm lại** để ngăn hai worker đồng thời apply cùng một command; xem phần trạng thái và transaction ở các mục sau.

### Vì sao consumer vẫn cần xác thực nguồn message?

Một attacker có thể kiểm soát topic publish, publish message JSON sai schema hoặc replay một message cũ nếu broker ACL sai. Dù store chỉ nhận ID, consumer vẫn phải kiểm **broker ACL/mTLS/producer identity** và chỉ dùng **intent đã được server ghi**. Broker chứng minh “message được vận chuyển từ đâu”; intent/PDP chứng minh “actor nào có quyền làm gì”. Hai lớp bảo vệ bổ sung, không thay thế nhau.

## 12. PostgreSQL: Lưu command intent theo scope và chống replay

Một schema đơn giản có thể tách bảng **command intent** khỏi **outbox** và bảng domain. Những trường quan trọng gồm nguồn actor, tenant, action/resource bất biến, TTL, version kỳ vọng, trạng thái và idempotency:

```sql
CREATE TABLE order_approval_intents (
  id                      TEXT PRIMARY KEY,
  tenant_id               TEXT NOT NULL,
  actor_id                TEXT NOT NULL,
  order_id                TEXT NOT NULL,
  action                  TEXT NOT NULL
                           CHECK (action = 'order:approve'),
  issuer_service          TEXT NOT NULL
                           CHECK (issuer_service = 'order-api'),
  audience                TEXT NOT NULL
                           CHECK (audience = 'order-approval-worker'),
  authz_mode              TEXT NOT NULL
                           CHECK (authz_mode = 'current-authority'),
  expected_order_version  BIGINT NOT NULL
                           CHECK (expected_order_version >= 0),
  policy_version          TEXT NOT NULL,
  idempotency_key         TEXT NOT NULL,
  request_fingerprint     TEXT NOT NULL,
  status                  TEXT NOT NULL
                           CHECK (status IN (
                             'queued', 'processing', 'applied', 'rejected'
                           )),
  created_at              TIMESTAMPTZ NOT NULL,
  expires_at              TIMESTAMPTZ NOT NULL,
  updated_at              TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (expires_at > created_at),
  UNIQUE (tenant_id, actor_id, action, idempotency_key)
);

CREATE INDEX order_approval_intents_pending_idx
ON order_approval_intents (tenant_id, status, expires_at);
```

`request_fingerprint` là digest/canonical hash của **những tham số nghiệp vụ quan trọng** (resource, action, tenant, body chuẩn hóa) để không cho cùng idempotency key **đổi sang một command khác**. Với key đã tồn tại, server chỉ được trả trạng thái command cũ nếu fingerprint và scope/actor khớp; nếu khác, trả conflict. Không trả metadata command của một actor khác chỉ vì key đoán được.

Schema này là minh họa: cần constraints/foreign keys cho resource và tenant khi mô hình DB cho phép, kích thước/định dạng key, kiểm soát identity namespace, immutable fields ở lớp ghi, retention, partitioning và monitoring. `UNIQUE` giúp hạn chế trùng lệnh lúc **ingress**, nhưng không thay check idempotency/locking lúc **consumer**.

### Tạo intent và outbox trong cùng transaction

Một trình tự đáng tin:

```text
BEGIN TRANSACTION
  Validate các điều kiện có thể đưa vào transaction / đối chiếu version
  INSERT command_intent với verified actor/action/tenant/resource
  INSERT outbox_event("order.approve.requested.v1", commandId)
COMMIT

Outbox publisher đọc event sau commit rồi publish vào broker.
```

Nếu commit thất bại thì **không có event hợp lệ** trong outbox. Nếu broker tạm không nhận, outbox event vẫn tồn tại để publisher gửi lại. Nếu publisher gửi xong nhưng chưa đánh dấu đã gửi, có thể gửi trùng: **consumer cần idempotency**. Outbox đưa ra thuộc tính “phát event sau commit” mạnh hơn việc publish trước commit; nó **không tự bảo đảm exactly-once delivery xuyên broker**.

### Kiểm soát producer

Chỉ những service/role có quyền mới được insert bảng intent/outbox hoặc publish topic command. Nếu client có thể gọi API quản trị để insert `order_approval_intents` với `actor_id` tùy chọn, cơ chế “intent từ DB” vẫn bị giả mạo. Hạn chế database role, network, topic publish ACL, verify mTLS và **giới hạn lối ghi trực tiếp** vào bảng lệnh. Không nhầm một record có schema đúng với một record đã được cấp đúng thẩm quyền.

## 13. Transaction áp command: Chặn TOCTOU, duplicate và double side effect

Giả sử worker đọc O-42 ở `version=8`, Mai là assigned approver. Trước lúc ghi, service khác đổi người duyệt hoặc hủy đơn. Nếu code:

```ts
// SAI: check trên snapshot cũ, ghi không ràng buộc trạng thái.
if (oldOrder.assignedApproverId === actor.id) {
  await db.orders.updateById(oldOrder.id, { status: "approved" });
}
```

thì lệnh có thể duyệt đơn sau khi policy/object đã thay đổi. Repository cần điều kiện ngay lúc ghi:

```sql
UPDATE orders AS o
SET status = 'approved',
    approved_by = :verifiedActorId,
    approved_at = CURRENT_TIMESTAMP,
    version = o.version + 1
WHERE o.id = :canonicalOrderId
  AND o.tenant_id = :verifiedTenantId
  AND o.assigned_approver_id = :verifiedActorId
  AND o.created_by_id <> :verifiedActorId
  AND o.status = 'submitted'
  AND o.amount_minor <= :verifiedApprovalLimitMinor
  AND o.version = :expectedOrderVersion
RETURNING o.id, o.tenant_id, o.version;
```

**Câu SQL này không thay thế kiểm `order:approve` của actor.** Người dùng phải được PIP/PDP xác nhận có permission trong tenant trước khi worker dùng DB credential. Hạn mức, MFA hoặc quyền theo nhóm ở dịch vụ riêng có thể thay đổi giữa PDP và commit: phải có consistency/epoch/recheck phù hợp với độ rủi ro, bởi một transaction của database không tự khóa được dữ liệu quyền tại dịch vụ khác.

### Một transaction tối thiểu để apply và phát event

```sql
BEGIN;

-- Lấy lock trên command để hai worker không cùng apply một command.
SELECT id, tenant_id, actor_id, order_id, status,
       expected_order_version, expires_at
FROM order_approval_intents
WHERE id = :verifiedCommandId
  AND tenant_id = :verifiedTenantId
FOR UPDATE;

-- Application phải dừng nếu không có dòng, status terminal,
-- quá expiry, identity/intent binding sai, hay policy không Permit.
-- Sau đó thực hiện conditional UPDATE orders ở trên.
-- Nếu UPDATE không trả đúng một row thì không tạo OrderApproved;
-- ghi status rejected/conflict theo hợp đồng.

-- CHỈ khi conditional UPDATE trả đúng một row:
INSERT INTO outbox_events (
  event_id, event_type, tenant_id, aggregate_id,
  correlation_id, created_at
)
VALUES (
  :serverEventId, 'OrderApproved', :verifiedTenantId,
  :canonicalOrderId, :verifiedCommandId, CURRENT_TIMESTAMP
);

UPDATE order_approval_intents
SET status = 'applied', updated_at = CURRENT_TIMESTAMP
WHERE id = :verifiedCommandId
  AND tenant_id = :verifiedTenantId
  AND status IN ('queued', 'processing');

COMMIT;
```

Đây là **trình tự SQL có điều kiện kèm nhánh application**, không phải script được chạy nguyên văn: application kiểm tra các dòng `SELECT ... FOR UPDATE`, kết quả `UPDATE orders` và `UPDATE intent`, và **rollback nếu bất kỳ bước bắt buộc nào thất bại**. Để ngăn duplicate khác nhau cùng sinh side effect, còn cần unique/invariant nghiệp vụ hoặc idempotent event handler ở downstream; status terminal giúp chặn **cùng command ID**.

Nếu database/service khác nhau, không thể bọc cả tiền, kho hàng và email trong một transaction ACID cục bộ. Hãy dùng **saga/compensation, idempotency, outbox/inbox** và chính sách authorization tại các service sở hữu tác động; đừng tuyên bố “một transaction xử lý mọi side effect phân tán”.

### Status machine tránh thực thi lại

```mermaid
stateDiagram-v2
    [*] --> queued: Ingress Permit + commit
    queued --> processing: Worker claim / lock
    processing --> applied: Authorization + DB commit
    processing --> rejected: Deny / stale / conflict
    processing --> queued: Lỗi tạm thời + retry có kiểm soát
    queued --> rejected: Hết hạn / bị hủy / quyền bị thu hồi
    applied --> [*]
    rejected --> [*]
```

Với trạng thái `processing` kéo dài do worker chết, cần lease/timeout, fencing token và recovery đã thiết kế để tránh hai worker cùng commit. **At-least-once delivery** và retry có thể gửi trùng; ứng dụng nên đặt mục tiêu **effectively-once side effect** bằng atomic state + idempotency, không giả định broker bảo đảm exactly-once cho mọi resource.

## 14. Idempotency, replay và command injection

Một message có thể đến hai hoặc nhiều lần do network timeout, broker redelivery, consumer crash hoặc user bấm nút liên tục. **Authorization và idempotency bảo vệ hai thứ khác nhau**:

- Authorization trả lời: actor/principal có quyền làm action trên resource không?
- Idempotency trả lời: **cùng một yêu cầu hợp lệ** có được apply lặp gây side effect không?

Với `ApproveOrder`, có thể quy định một order chỉ chuyển `submitted → approved` một lần. Với command `RefundPayment`, lặp lệnh còn có nguy cơ **trả tiền hai lần**; cần idempotency theo payment/refund ID, trạng thái giao dịch và contract downstream.

Các điểm kiểm soát:

1. **Bảo vệ ingress:** rate limit, validate schema/type/size, authenticated producer, permission action, không cho client publish trực tiếp topic privileged.
2. **Bind idempotency key:** cùng subject/tenant/action/resource/body; conflict nếu key cũ được tái sử dụng với nội dung khác.
3. **Lock/claim nguyên tử:** hai worker cùng nhận message không thể cùng commit; giữ status và fencing/revision khi cần.
4. **Enforce lại khi retry:** role/tenant/object có thể đổi sau lần thử đầu; không dùng một cached `Permit` từ nhiều giờ trước.
5. **Event outbox/inbox:** consumer downstream cũng chống duplicate; event ID không phải permission cho side effect mới.
6. **Audit correlation:** ghi `commandId`, `messageId`, `attempt` và outcome; tách thử lại do lỗi tạm thời với command mới có user intent mới.

### “Retry” không được trở thành cơ chế bypass

Đừng cho handler chọn `skipAuthorization=true` khi `deliveryCount > 1` hoặc `retry=true`. Nếu consumer không có khả năng truy cập PDP lúc retry, nó phải **tạm dừng/park** hoặc xử lý theo proof được chính sách chấp thuận, chứ không được apply vì “trước đây có lẽ đã check”.

## 15. Deadline, TTL, revocation và consistency

Ví dụ:

```text
T1: Mai có quyền order:approve; command được enqueue.
T2: Admin thu hồi role approver của Mai.
T3: Consumer lấy command ra khỏi queue.
T4: Worker cố duyệt đơn.
```

Theo mô hình **current-authority** trong bài, tại T3/T4 worker phải đọc lại quyền của Mai và **Deny**. Nếu một sản phẩm cho phép **approved immutable intent** tiếp tục thực hiện dù role của Mai đã bị rút, phải có chính sách, phê duyệt, phạm vi, expiry, audit và quy tắc revoke riêng; không tự suy ra từ việc queue đã nhận message.

| Thuộc tính/biến cố | Ảnh hưởng theo current-authority mẫu |
|---|---|
| Actor bị khóa/không còn member tenant | Không được apply command |
| Role/permission `order:approve` bị thu hồi | Không được apply |
| Order đổi tenant hoặc assignee | Binding/predicate không thỏa |
| Order được duyệt/hủy hoặc version đổi | Command stale, không tự retry bypass version |
| Intent đã quá expiry | Không được apply dù actor có quyền mới |
| Intent bị hủy hoặc rejected | Duplicate delivery chỉ acknowledge trạng thái terminal |
| Policy version khác | Revalidate/migrate/reissue theo chính sách; ví dụ nghiêm ngặt từ chối |
| PDP timeout | `Indeterminate`, không side effect, retry/park theo hợp đồng |

**Hết hạn quyền của user token** không đồng nghĩa phải hủy một job offline hợp lệ, nhưng token hết hạn cũng không cho phép worker dùng nó vô thời hạn. Phân biệt **chứng cứ đăng nhập user lúc ingress**, **grant quyền cho việc chạy offline**, và **trạng thái thẩm quyền của principal khi thực thi**.

### Cache authorization trong worker

Cache key phải chứa ít nhất actor/principal, action, resource, tenant, policy/entitlement revision và những context quan trọng (grant/session, hạn dùng, assurance). Một cached `Permit` chỉ theo `actorId` hoặc `commandType` có thể bị dùng sai cho object/tenant khác. Cache TTL không vượt proof expiry và phải có invalidation/recheck theo cam kết thu hồi; **không** lấy cache cũ làm fallback khi PIP/PDP unavailable.

## 16. Event tạo command mới: Không truyền quyền ngầm qua workflow

Một event hợp lệ có thể là **điều kiện kích hoạt**, nhưng không mặc nhiên cấp permission cho mọi side effect:

```text
OrderApproved event
   │
   ├── Inventory service  → ReserveStock command
   ├── Billing service    → CapturePayment command
   └── Notification svc   → SendApprovalEmail command
```

Ba command sau được xử lý bởi **ba service sở hữu những resource khác nhau**. Các service phải bảo vệ action của mình:

| Command được kích hoạt | Principal/authority có thể phù hợp | Điều không được làm |
|---|---|---|
| `ReserveStock` | System workflow principal được phép giữ hàng cho order đã approved | Tin event bất kỳ để trừ mọi kho hàng |
| `CapturePayment` | Payment workflow có authorization/transaction policy riêng | Coi `OrderApproved` là chứng từ user đồng ý trừ tiền không giới hạn |
| `SendApprovalEmail` | Notification worker được phép gửi tới người nhận đúng mục đích | Lấy danh sách email/tệp nhạy cảm từ event mà không field policy |

Một service có thể dùng **system principal** cho bước tự động nếu policy cho phép, nhưng system principal phải có permission cụ thể, tenant scope, resource context, trạng thái và giới hạn. **Không mạo danh user approve để khiến payment service bỏ qua policy mới**.

### Phân biệt event provenance với authorization

Ngay cả khi event đến từ order service đã xác thực, payment service có thể cần kiểm order còn ở trạng thái approved, currency/amount đúng, payment intent được chấp thuận và chưa capture. Event producer identity chứng minh **nguồn sự kiện**, không biến `CapturePayment` thành một action được phép vô điều kiện.

Sự kiện tới sau, tới hai lần hoặc **không đúng thứ tự** là bình thường trong kiến trúc phân tán:

```text
OrderCancelled(version=10) đến consumer trước
OrderApproved(version=9) đến consumer sau
```

Consumer không được dùng event cũ để **phục hồi trạng thái approved** hay phát command tạo side effect trái state hiện hành. Dùng aggregate/version, state machine, deduplication và rule transition theo nghiệp vụ. Việc bổ sung `version` tự thân không đảm bảo thứ tự nếu consumer không so sánh và xử lý đúng.

### Saga không phải đường bypass

Saga thường chia nghiệp vụ xuyên service thành các bước, có thể có **compensating command** như `ReleaseStock` sau `CapturePayment` thất bại. Compensation có thể cần policy system workflow riêng, không dùng `skipAuth` để worker tùy ý gọi các thao tác đảo ngược. Cần ràng buộc saga ID, tenant, order, bước nguồn đã commit, giới hạn lượng hàng/tiền, idempotency và audit.

## 17. Admin command, tenant isolation và quyền trên resource

Các command đặc quyền cần tách permission:

| Command | Action cần xét | Ví dụ kiểm tra ngoài function permission |
|---|---|---|
| `AssignRole` | `user_role:assign` | Role được cấp thuộc allowlist/grantability, target đúng tenant |
| `TransferOrderOwner` | `order:transfer_owner` | Actor có can-transfer, người nhận hợp lệ, version |
| `DeleteReport` | `report:delete` | Owner/ACL, retention hold, status, tenant |
| `RefundPayment` | `payment:refund` | Hạn mức, currency, payment state, approval |
| `ReplayDeadLetterMessage` | `queue:replay` | Ai được replay message gì; **replay không bỏ authz của command** |
| `CancelCommand` | `command:cancel` | Chỉ initiator/quản trị có scope; command chưa applied |

Nếu một admin có `queue:replay`, không có nghĩa admin được dùng quyền đó để tạo command `payment:refund` trái phép; replay cần xác thực command tồn tại, nguồn tin cậy, scope và authorization đúng ở consumer. Tương tự, một operator có quyền **quan sát** DLQ không tự được xem payload chứa PII của tenant khác.

### Tenant context của background work

Worker không có một `activeTenantId` của trình duyệt. Nó phải lấy tenant từ **intent do server phát**, xác minh tenant/actor/resource cùng scope và dùng transaction/data access được cô lập:

```sql
-- Chỉ đọc order đúng tenant của intent có thẩm quyền.
SELECT id, tenant_id, assigned_approver_id, status, version
FROM orders
WHERE id = :trustedOrderId
  AND tenant_id = :trustedIntentTenantId;
```

Không dùng `WHERE id=:id` rồi tin tên tenant trong broker header, cũng không dùng một connection pool còn giữ tenant context của job trước. Khi dùng PostgreSQL RLS, phải thiết lập tenant context theo **transaction** và reset/cleanup đúng scope; RLS hỗ trợ phòng thủ nhiều lớp, không thay permission chức năng hay workflow.

### Lệnh batch và command trên collection

`ApproveOrders(["O-42","O-99"])` phải xác minh **từng order**, không kiểm order đầu rồi duyệt cả batch. Policy cần chỉ rõ **all-or-nothing** hay **authorized subset**; khi trả partial result tránh tiết lộ object ngoài quyền. Với batch lớn, query/stream phải giữ tenant, row-level, status và giới hạn trước khi tạo event cho từng bản ghi. Chức năng `order:bulk_approve` cũng có thể cần permission riêng ngoài `order:approve` nếu tác động hàng loạt được đánh giá rủi ro cao hơn.

## 18. Xử lý Deny, Indeterminate, lỗi và dead-letter queue

Không phải mọi command chưa apply có cùng nguyên nhân:

| Kết quả | Hành vi phù hợp | Không được làm |
|---|---|---|
| **Deny** vì thiếu permission/actor sai/tenant sai | Đánh dấu rejected, audit reason an toàn; không có side effect | Retry vô hạn với hy vọng quyền “tự mở” |
| **Deny** vì resource state/version đổi | Conflict/stale; có thể yêu cầu user tạo command mới sau khi xem lại | Bỏ predicate version để “cố hoàn thành” |
| **Indeterminate** vì PIP/PDP timeout | Retry với backoff, deadline, circuit breaker hoặc park | Fall back `allow=true` hoặc dùng cached Permit stale |
| **Payload sai schema hoặc nguồn không xác thực** | Reject/quarantine/DLQ theo bảo mật vận hành; chặn parser bomb | Ghi trực tiếp DB dựa trên field thiếu |
| **Lỗi DB trước commit** | Retry an toàn theo idempotency; chưa phát domain event | Báo `applied` trước khi transaction thành công |
| **Mất response sau commit** | Đọc trạng thái intent/outbox để xác định outcome | Gửi command mới không idempotency |
| **Consumer crash khi processing** | Claim lease/fencing/recovery có kiểm soát | Hai worker tự coi mình sở hữu lệnh và commit hai lần |
| **Proof hết hạn hoặc bị revoke** | Reject, tạo proof/intent mới qua đúng workflow nếu cần | Kéo dài TTL hoặc bỏ kiểm grant trong worker |

**DLQ không phải “vùng không cần phân quyền”.** Replay từ DLQ phải kiểm người thao tác, nguồn message, schema, intent terminal state, tenant và policy thời điểm replay. Một lệnh bị Deny do thiếu quyền không nên được requeue đến khi role bất ngờ thay đổi rồi tự chạy; cần hành động cấp quyền/đăng ký command mới có dấu vết rõ nếu nghiệp vụ muốn thực hiện lại.

### Khi một command đã applied rồi mới phát hiện principal bị thu hồi?

Việc thu hồi sau **commit hợp lệ** không tự đảo ngược hành động đã xảy ra. Hệ thống cần phân biệt thời điểm quyền mất hiệu lực, thời điểm áp dụng và cam kết consistency. Nếu phải đảo ngược, dùng **compensating command** có policy riêng và audit; không sửa lịch sử `OrderApproved` như thể chưa từng diễn ra. Với hành động không thể đảo ngược, như email đã gửi hoặc dữ liệu đã tải, giới hạn quyền và xác minh trước side effect càng quan trọng.

## 19. Kiểm toán và monitoring command authorization

Audit cần trả lời **ai yêu cầu**, **service nào xử lý**, **quyết định dựa trên policy nào**, **resource nào bị tác động** và **side effect có thực sự commit không**.

### Audit tại ingress

```json
{
  "eventType": "command.request_decision",
  "requestId": "req-588",
  "commandId": "cmd-873",
  "actorId": "user:mai",
  "action": "order:approve",
  "tenantId": "alpha",
  "resourceType": "order",
  "resourceId": "O-42",
  "policyVersion": "orders-v4",
  "decision": "Permit",
  "outcome": "intent_committed"
}
```

### Audit tại consumer

```json
{
  "eventType": "command.execution_decision",
  "commandId": "cmd-873",
  "attempt": 2,
  "producerService": "order-api",
  "consumerService": "order-approval-worker",
  "actorId": "user:mai",
  "action": "order:approve",
  "tenantId": "alpha",
  "resourceId": "O-42",
  "resourceVersionChecked": 8,
  "policyVersion": "orders-v4",
  "decision": "Permit",
  "operationOutcome": "order_committed_version_9"
}
```

Audit **decision** và **operation outcome** là hai khái niệm khác nhau. Một `Permit` có thể đi kèm DB conflict; một request `202 Accepted` có thể thành `rejected` về sau. Không ghi token, signature secret, password, OTP, full order/PII, broker credential hoặc nội dung tài chính ngoài mục đích audit. Hạn chế ai có quyền xem audit, thời gian lưu và cách correlate logs giữa tenant/service.

### Monitoring nên theo dõi

- Tỷ lệ command `queued/processing/applied/rejected`, thời gian chờ queue và age gần expiry.
- Số `Deny` theo loại chức năng, actor/tenant mismatch, grant expired và resource version conflict.
- Số `Indeterminate`/PDP timeout, DLQ size, retry count, processing lease quá hạn.
- Duplicate delivery, failed outbox publish, lệnh apply hai lần hoặc event thiếu/out-of-order.
- Truy cập bất thường vào topic command đặc quyền, giả producer, command replay hàng loạt.
- Revocation lag và cached `Permit` ngoài cam kết; lỗi RLS/tenant context của worker.

Giám sát cần có ngưỡng/alert phù hợp để không tạo lũ log và không trở thành nơi lưu tất cả dữ liệu nhạy cảm của command payload.

## 20. Những sai lầm phổ biến và cách phòng ngừa

| Sai lầm | Lỗ hổng | Nguyên tắc khắc phục |
|---|---|---|
| Chỉ bảo vệ HTTP endpoint, worker không authz | BFLA qua queue/RPC | Service/consumer PEP bắt buộc trước side effect |
| Tin `requestedBy`/`role` trong message | Actor giả mạo | Authn ở ingress; actor/proof do server phát |
| Dùng service account toàn quyền thay quyền của user | Confused deputy | Tách service identity với business principal |
| Producer được publish topic nên có mọi permission | Broker ACL bị nhầm với RBAC | Cần cả producer trust và object/action policy |
| Chỉ có scope action, không kiểm resource ID | BOLA/IDOR | Canonical resource/tenant/ACL ở consumer |
| Dùng role tenant alpha trên resource beta | Cross-tenant access | Pin tenant từ intent và verify membership/resource |
| Command đã enqueue thì Permit mãi | Privilege persistence | Recheck/short-lived grant/snapshot theo policy |
| Không kiểm resource version khi ghi | TOCTOU | Conditional write và state machine |
| Retry bỏ authz để tăng success rate | Fail-open | Mọi retry kiểm quyền theo cam kết |
| Command ID dùng thay credential | Replay/forced execution | Intent lookup, actor binding, issuer và idempotency |
| Worker tạo event trước commit | Event mô tả việc chưa xảy ra | Transactional outbox |
| Hai worker apply trùng command | Double refund/approve/email | Lock/status/idempotency/outbox/inbox |
| Admin replay DLQ bỏ policy | Leo thang qua vận hành | Replay action riêng và consumer guard |
| Catch timeout rồi `return allow` | Indeterminate thành Permit | Fail closed; park/retry không side effect |
| Log toàn bộ payload/headers | Rò PII/token | Audit metadata tối thiểu, bảo vệ log |
| Event `OrderApproved` bị coi là payment approval | Propagate quyền sai nghĩa | Authorize command mới tại service sở hữu tác động |
| Batch kiểm một object rồi xử lý tất cả | Xóa/duyệt object trái quyền | Per-object decision, all-or-nothing/subset rõ |
| Job đọc browser active tenant lúc chạy | Dùng sai tenant sau switch | Trusted immutable intent tenant + DB predicate |

### Nguyên tắc cuối cùng của tầng message

**“Một thông điệp đã đến” không đồng nghĩa “một hành động được phép”.** Queue, broker, topic, schema, chữ ký, IdP hoặc service credential chỉ là **những phần** của bằng chứng. Quyết định đầy đủ còn cần action cụ thể, subject đúng, resource canonical, tenant, permission/object state, context và độ mới. Chỉ khi các điều kiện đã được chứng minh, consumer mới được thực thi.

## 21. Ma trận kiểm thử Command authorization

Chuẩn bị fixture:

- Tenant `alpha` có order `O-42`: createdBy `user:an`, assignedApprover `user:mai`, `submitted`, version 8, amount dưới hạn mức. Order `O-99` có approver `user:binh`, và `O-77` đã `approved`.
- Tenant `beta` có order `B-17`; Mai không có quyền approve trong beta.
- Mai có permission `order:approve@alpha`, active, membership alpha và MFA đủ mới tại ingress. An chỉ có `order:read@alpha`.
- `order-api` là producer đã đăng ký; `order-approval-worker` là consumer hợp lệ. Intent `cmd-873` ràng buộc Mai, alpha, O-42, version 8, TTL 10 phút, `current-authority`.
- Policy không cho Mai tự duyệt order do chính mình tạo; các action `refund`, `bulk_approve`, `assign_role` và `replay_dlq` có permission riêng.

| ID | Tình huống | Kết quả bắt buộc |
|---|---|---|
| C01 | Mai gửi approve request hợp lệ, ingress check Permit | Ghi intent/outbox đúng scope; trả 202, chưa gọi là approved |
| C02 | Worker xử lý cmd-873 hợp lệ, mọi điều kiện hiện hành thỏa | Order được duyệt đúng một lần; intent applied; phát domain event sau commit |
| C03 | An viewer thử gửi ApproveOrder trực tiếp tới API | Ingress Deny, không có command có tác dụng |
| C04 | An viewer đẩy message trực tiếp tới broker với `role=approver` | Broker/consumer chặn; không tự tạo trusted intent |
| C05 | Actor bất kỳ đặt `requestedBy=user:mai` trong payload | Không giả được actor của Mai |
| C06 | Client gửi `authorized=true` hoặc `tenantId=alpha` | Không biến field client thành chứng cứ quyền |
| C07 | Service identity hợp lệ nhưng user nguồn không có `order:approve` | Không dùng quyền worker làm business permission |
| C08 | Worker nhận message có nguồn producer chưa được phép publish topic | Reject/quarantine, không side effect |
| C09 | Worker nhận command ID không tồn tại trong intent store | Không tự dựng quyền từ envelope |
| C10 | Message tham chiếu intent có actor khác/tenant khác | Binding/lookup fail, không apply |
| C11 | Mai có permission approve nhưng order O-99 phân công Bình | Object-level Deny, O-99 không đổi |
| C12 | Mai cố approve B-17 trong beta | Tenant membership/permission/resource boundary chặn |
| C13 | Mai cố approve O-77 đã approved | Workflow state chặn, không emit event mới |
| C14 | Mai cố approve order do chính Mai tạo | Maker-checker Deny |
| C15 | Amount vượt hạn mức Mai được cấp | ABAC Deny, không tự nâng hạn mức từ body |
| C16 | Mai gửi command với expired/invalid browser session ở ingress | Không tạo intent mới |
| C17 | Mai thiếu MFA mới khi action yêu cầu tại ingress | Không chấp nhận command hoặc yêu cầu step-up |
| C18 | Intent hiện hành chạy khi browser của Mai đã đóng | Có thể chạy theo current-authority policy nếu các điều kiện ở execution vẫn thỏa |
| C19 | Role approver của Mai bị thu hồi sau enqueue, trước execution | Current-authority recheck Deny |
| C20 | Membership alpha của Mai bị thu hồi khi command nằm trên queue | Worker Deny, không dùng role cũ |
| C21 | Mai bị khóa sau enqueue | Worker Deny |
| C22 | Assigned approver đổi từ Mai sang Bình trước execution | Deny do object rule hoặc version conflict |
| C23 | Order từ submitted chuyển cancelled trước commit | Conditional UPDATE không ghi và không phát OrderApproved |
| C24 | Command reference O-42 nhưng envelope khác ghi O-99 | Worker chỉ dùng trusted intent + canonical resource |
| C25 | Intent đã hết TTL nhưng message mới được delivery | Deny/reject, không tự gia hạn |
| C26 | Message có timestamp từ client hoặc clock bị sửa trong payload | Timestamp tin cậy từ server/intent store |
| C27 | Command issuer/audience sai, được sửa trong JSON broker | Không chấp nhận nếu không có proof đáng tin |
| C28 | Policy version trong intent cũ không tương thích | Revalidate/migrate/reissue hoặc Deny theo policy |
| C29 | Duplicate delivery cmd-873 sau khi đã applied | Acknowledge idempotent, không approve/event hai lần |
| C30 | Hai worker cùng claim một command | Lock/fencing/atomic state ngăn double commit |
| C31 | Hai idempotency key khác nhau cùng approve O-42 | Domain status/version chặn approve lần hai |
| C32 | Cùng key được gửi lần nữa với payload khác (O-99) | Conflict fingerprint, không đổi command nguồn |
| C33 | Broker mất ACK nên publish lại outbox message | Consumer dedup đúng, không nhân đôi side effect |
| C34 | Publisher gửi event trước DB commit bị rollback | Test thiết kế phát hiện; outbox không mô tả commit không tồn tại |
| C35 | DB commit nhưng consumer chết trước broker ACK | Redelivery không thực hiện lại command |
| C36 | PDP/PIP timeout tại execution | Indeterminate, retry/park; không side effect |
| C37 | PIP trả permission/owner/tenant sai schema | Fail closed, không mặc định actor có quyền |
| C38 | Queue payload vượt kích thước, schema sai hoặc type không biết | Reject/quarantine, không dispatch handler privileged mặc định |
| C39 | Admin replay command đã bị Deny từ DLQ | Replay không tự bỏ quyền; phải có workflow/intent mới hợp lệ |
| C40 | Operator có `queue:replay` nhưng thiếu `payment:refund` | Không dùng quyền replay làm quyền hoàn tiền |
| C41 | Event OrderApproved version 9 đến sau OrderCancelled version 10 | Consumer không hồi sinh trạng thái cũ |
| C42 | OrderApproved event kích hoạt CapturePayment | Payment service áp riêng policy/amount/status/idempotency |
| C43 | Notification consumer định gửi email chứa dữ liệu restricted | Field/recipient policy chặn dữ liệu trái quyền |
| C44 | Batch approve O-42 + O-99, actor chỉ được duyệt O-42 | Không approve O-99; semantics all-or-nothing/subset rõ |
| C45 | Worker chạy hai tenant liên tiếp trên cùng DB pool | Không dùng tenant RLS context từ job trước |
| C46 | Một system-retention command dùng service principal hợp lệ | Chỉ Permit action/resource trong scope system policy |
| C47 | Service giả `userId=admin` khi chạy command tự động | Không chấp nhận impersonation tự khai |
| C48 | Job export/report download dùng permission read thay permission export | BFLA chặn chức năng cao rủi ro, file không lộ dữ liệu |
| C49 | Actor thử xem trạng thái cmd-873 của người khác chỉ bằng ID | Command status API kiểm subject/tenant/object |
| C50 | Cached Permit của O-42 được dùng cho O-99 hoặc tenant beta | Cache scope/revision ngăn reuse sai |
| C51 | Audit ghi Permit nhưng DB conditional write trả 0 | Audit outcome là conflict/rejected, không nói approved |
| C52 | Audit bắt buộc lỗi trước mutation | Không apply nếu policy yêu cầu audit bền vững |
| C53 | Compensation ReleaseStock bị kích hoạt bởi saga ID giả | Service kiểm trusted saga state, tenant, resource và quyền workflow |
| C54 | Event handler xử lý notification hai lần do duplicate event | Inbox/idempotency ngăn gửi email lặp trái thiết kế |

### Điều phải assert sau mỗi ca

1. **Decision:** Permit/Deny/Indeterminate đúng với actor, tenant, action và resource **thật**.
2. **Command state:** `queued/processing/applied/rejected` phù hợp; không chuyển terminal state sai.
3. **Domain DB:** chỉ order được phép thay đổi; status, approver, version, amount và tenant không bị cập nhật trái quyền.
4. **Side effects:** outbox/event, email, payment, stock, export file không được tạo hoặc thực thi khi chưa có Permit.
5. **Audit:** có actor/producer/consumer, resource, tenant, command ID, policy và outcome; không có secrets.
6. **Runtime:** retry không gây loop vô hạn; DLQ/quarantine không chứa credential bí mật hoặc làm lộ dữ liệu cross-tenant.

**Bộ kiểm thử phải có ca thành công**, chẳng hạn C01/C02/C46; một implementation luôn Deny có thể vượt mọi test âm tính mà vẫn không xử lý được nghiệp vụ. Ngoài unit test, dùng tích hợp broker + DB và cố tình gây race, duplicate, revoke, timeout để chứng minh bảo vệ tại điểm commit.

## 22. Unit test TypeScript cho policy và trạng thái

Những ví dụ sau dùng các type/hàm ở mục 9 và cú pháp `expect` của Jest/Vitest. Đây là kiểm thử quyết định thuần; không kiểm được broker ACL, chữ ký message, nguồn intent thực, transaction, RLS hoặc hệ thống outbox.

```ts
const NOW = 1_800_000_000_000;

const mai: ApproverFacts = {
  id: "user:mai",
  active: true,
  memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: ["order:read", "order:approve"],
  },
  approvalLimitMinorByTenant: { alpha: 10_000_000 },
};

const session: VerifiedSession = {
  subjectId: "user:mai",
  activeTenantId: "alpha",
  valid: true,
  recentMfa: true,
};

const order42: Order = {
  id: "O-42",
  tenantId: "alpha",
  createdById: "user:an",
  assignedApproverId: "user:mai",
  status: "submitted",
  amountMinor: 6_000_000,
  version: 8,
};

const intent: CommandIntent = {
  id: "cmd-873",
  actorId: "user:mai",
  tenantId: "alpha",
  resourceType: "order",
  resourceId: "O-42",
  action: "order:approve",
  issuedBy: "order-api",
  audience: "order-approval-worker",
  authzMode: "current-authority",
  createdAtMs: NOW - 1_000,
  expiresAtMs: NOW + 60_000,
  expectedResourceVersion: 8,
  policyVersionAtRequest: "orders-v4",
  status: "queued",
};

// A. Ingress: Actor phải đăng nhập với session/assurance phù hợp.
expect(authorizeEnqueueApprove(mai, session, order42).effect)
  .toBe("Permit");
expect(authorizeEnqueueApprove(
  mai, { ...session, recentMfa: false }, order42,
).effect).toBe("Deny");
expect(authorizeEnqueueApprove(
  mai, { ...session, subjectId: "user:an" }, order42,
).effect).toBe("Deny");

// B. Object và chức năng: Role đúng tenant nhưng không đủ object.
expect(decideOrderApproval(
  mai, { ...order42, assignedApproverId: "user:binh" }, "alpha",
).effect).toBe("Deny");
expect(decideOrderApproval(
  mai, { ...order42, createdById: "user:mai" }, "alpha",
).effect).toBe("Deny");
expect(decideOrderApproval(
  mai, { ...order42, amountMinor: 30_000_000 }, "alpha",
).effect).toBe("Deny");
expect(decideOrderApproval(
  mai, { ...order42, tenantId: "beta" }, "alpha",
).effect).toBe("Deny");
expect(decideOrderApproval(
  { ...mai, permissionsByTenant: { alpha: ["order:read"] } },
  order42, "alpha",
).effect).toBe("Deny");

// C. Execution: current-authority, scope/TTL/version phải còn đúng.
expect(authorizeExecuteApprove(
  mai, intent, order42, NOW,
).effect).toBe("Permit");
expect(authorizeExecuteApprove(
  mai, { ...intent, resourceId: "O-99" }, order42, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  mai, { ...intent, tenantId: "beta" }, order42, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  mai, { ...intent, audience: "order-approval-worker" },
  { ...order42, version: 9 }, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  mai, { ...intent, expiresAtMs: NOW - 1 }, order42, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  mai, { ...intent, status: "applied" }, order42, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  mai, { ...intent, policyVersionAtRequest: "orders-v3" },
  order42, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  { ...mai, active: false }, intent, order42, NOW,
).effect).toBe("Deny");
expect(authorizeExecuteApprove(
  { ...mai, permissionsByTenant: { alpha: ["order:read"] } },
  intent, order42, NOW,
).effect).toBe("Deny");
```

### Integration test quan trọng hơn một unit test thuần

Hãy thực thi một pipeline thật hoặc mô phỏng với database có transaction:

```text
Given:
  Mai có quyền approve O-42 version=8, order thuộc alpha.
  API tạo intent cmd-873 với action order:approve.

When:
  Enqueue command.
  Trước execution, admin thu hồi permission của Mai.
  Broker delivery và redelivery cùng cmd-873.

Then:
  Không order nào chuyển approved.
  Không có OrderApproved event.
  Intent rejected hoặc park theo chính sách, không marked applied.
  Audit có ingress Permit và execution Deny riêng.
  Broker retry không biến Deny thành Permit.
```

Một test khác: cho worker A khóa intent, worker B nhận duplicate, A commit DB/outbox rồi crash trước ACK. B nhận lại, đọc trạng thái `applied`, **không áp lần hai**. Kiểm trực tiếp order version, số outbox events và trạng thái command, không chỉ mã trả từ handler.

## 23. Bài tập tình huống: Hàng đợi duyệt hoàn tiền

Một dịch vụ tài chính theo tenant có các thông tin:

| Refund | Tenant | Người tạo | Người duyệt | Trạng thái |
|---|---|---|---|---|
| `F-101` | `north` | An | Mai | `submitted` |
| `F-102` | `north` | Mai | Mai | `submitted` |
| `F-103` | `north` | Nam | Bình | `submitted` |
| `F-201` | `south` | An | Mai ở south | `submitted` |

Mai có permission `refund:approve` trong `north`, không có permission đó trong `south`. Chính sách yêu cầu MFA tại lúc phát hành, maker-checker, hạn mức và việc worker recheck permission trước commit. API tạo job `POST /refunds/:id/approve-request` rồi publish `ApproveRefund`.

Code hiện có:

```ts
// Cố ý SAI để phân tích.
async function enqueueRefund(req: HttpRequest) {
  await queue.publish("ApproveRefund", {
    refundId: req.params.id,
    userId: req.body.userId,
    tenantId: req.body.tenantId,
    approved: true,
  });
  return accepted();
}

queue.on("ApproveRefund", async message => {
  await database.refunds.update(message.refundId, {
    status: "approved",
  });
});
```

**Yêu cầu:**

1. Chỉ ra những **lỗi phân quyền** tại ingress và consumer: thiếu authn, thiếu function permission, object policy, tenant boundary, actor binding và state/version.
2. Phân biệt **user Mai**, **producer API** và **refund worker**. Vì sao worker có DB credential không cho phép nó duyệt mọi refund?
3. Với F-101, F-102, F-103 và F-201, quyết định trong tenant north/south nên như thế nào nếu các điều kiện khác được giả định hợp lệ?
4. Thiết kế một command intent server-issued gồm actor, action, tenant, resource, expiry, expectedVersion, policy mode và idempotency key.
5. Viết pseudocode kiểm authorization **ở hai thời điểm**: nhận yêu cầu và consumer chuẩn bị commit.
6. Viết SQL conditional update theo tenant, approver, maker-checker, `submitted`, hạn mức và version; giải thích vì sao cập nhật chỉ theo `refundId` không an toàn.
7. Trong khi message chờ, Mai bị thu hồi role hoặc refund chuyển người duyệt: worker phải làm gì?
8. Hai worker nhận cùng command; một worker đã commit nhưng chết trước ACK. Thiết kế dedup/lock/outbox để không hoàn tiền hai lần.
9. Event `RefundApproved` kích hoạt `SendPayment`. Payment service có được dùng ngay event như authorization để chuyển tiền không? Cần policy và trạng thái nào?
10. Lập ít nhất **12 ca kiểm thử**, trong đó có actor giả, cross-tenant, self-approval, stale version, replay, PIP timeout, broker producer giả, DLQ replay, audit và một ca thành công.

**Gợi ý:** Mai có thể được chấp nhận đối với F-101 nếu quyền, hạn mức, session và object thỏa; F-102 vi phạm maker-checker, F-103 không phân công Mai, F-201 nằm ở tenant khác nơi Mai không có permission duyệt. `ApproveRefund` chỉ là **command yêu cầu**; chỉ sau quyết định Permit mới, conditional DB commit và phát event qua outbox mới có thể coi refund đã được duyệt. Payment service phải có rule/authority riêng cho bước chuyển tiền.

## 24. Checklist triển khai và ghi nhớ

Trước khi đưa một command bất đồng bộ vào production, xác nhận:

1. **Command có action canonical:** server xác định `order:approve` hay `refund:approve`, không tin tên hành động quyền thấp do client chọn.
2. **Nguồn actor rõ ràng:** identity user/service từ authn, phân biệt actor, principal, producer và consumer; không dùng `requestedBy` tự khai.
3. **Kiểm quyền lúc nhận:** RBAC/ABAC, permission chức năng, object/tenant, state và assurance trước khi phát hành intent/job.
4. **Intent/proof đáng tin:** scope actor–action–resource–tenant–audience–TTL–version được issuer/server tạo và validate; không chỉ lưu JSON raw của client.
5. **Kiểm quyền khi thực thi:** reauthorize hoặc verify bounded grant/snapshot theo hợp đồng; không tự coi enqueue-time Permit là vô hạn.
6. **Consumer có PEP bắt buộc:** mọi delivery, retry, RPC và DLQ replay đều qua cùng policy, không dựa riêng vào broker ACL/service account.
7. **DB ghi có điều kiện:** canonical resource ID, tenant, owner/assignee/ACL, trạng thái, hạn mức và version được kiểm ngay tại commit.
8. **Idempotency thực sự:** bind key theo subject/scope/payload, lock/lease/fencing, terminal status và dedup outbox/inbox chống double side effect.
9. **Outbox cùng transaction:** chỉ publish `OrderApproved` sau commit; event không được khẳng định trạng thái chưa từng xảy ra.
10. **Event consumer có policy riêng:** event provenance không tự cho phép payment/notification/stock/compensation tùy ý.
11. **System commands được cấp quyền cụ thể:** service principal chỉ thực hiện action trong tenant/resource scope và mục đích được duyệt.
12. **Timeout/revocation fail closed:** PIP/PDP lỗi, grant hết hạn, role bị thu hồi, command stale không tạo Permit bằng cache cũ.
13. **Giữ dữ liệu nhạy cảm an toàn:** queue payload tối thiểu, không lưu token/secret; log/audit và DLQ có quyền truy cập hạn chế.
14. **Bảo vệ command status/cancel/replay:** bản thân intent/job là resource phải có object authorization; operator không bypass nghiệp vụ.
15. **Kiểm thử đầy đủ pipeline:** hai tenant, hai owner, permission/role thay đổi, concurrency, duplicate delivery, broker spoofing, retry, DLQ và saga/outbox.
16. **Audit và theo dõi outcome:** ghi ingress decision, execution decision, DB commit/event outcome riêng, không khẳng định `202` là đã thực hiện.

**Ghi nhớ:** **Command authorization là ranh giới giữa “có một message yêu cầu hành động” và “hành động được phép thực hiện”.** Một command an toàn phải có actor/principal đáng tin, permission chức năng, resource/tenant chính xác, scope và proof còn hiệu lực, trạng thái nghiệp vụ hợp lệ, và **kiểm tra tại consumer trước side effect**. Broker, service credential, intent ID, event hay cached `Permit` không được thay thế quyết định đó. Transaction, conditional write, idempotency và outbox giúp duy trì kết quả thực thi đúng khi message đến muộn, trùng lặp hoặc quyền thay đổi.
