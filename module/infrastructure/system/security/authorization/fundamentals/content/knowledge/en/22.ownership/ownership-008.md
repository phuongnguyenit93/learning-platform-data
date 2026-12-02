# Owner change audit

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích tại sao **thay đổi chủ sở hữu (owner change)** là một thao tác phân quyền nhạy cảm và tại sao phải có **audit** đáng tin cậy, không chỉ một dòng log HTTP.
2. Phân biệt **owner của đối tượng**, **tenant owner**, người tạo, người quản lý và **actor thực hiện thao tác**; xác định đúng chủ thể và phạm vi cho mỗi sự kiện.
3. Thiết kế bản ghi audit chứa **trước/sau**, actor, action, tenant, resource, nguồn yêu cầu, quyết định chính sách, phiên bản và kết quả thực thi, không tin dữ kiện client tự khai.
4. Triển khai **PEP/PDP phía server**, transaction/conditional update và **audit + outbox cùng commit** để ngăn thay owner không được phép, BOLA/IDOR, cross-tenant, leo thang quyền và lỗi TOCTOU.
5. Kiểm tra **tính đầy đủ, khả năng truy nguyên, tính toàn vẹn và quyền xem audit**, xử lý retry, đồng thời, workflow phê duyệt/thu hồi và thiết kế ma trận kiểm thử bảo mật.

## 1. Vì sao owner change cần audit riêng?

Trong hệ thống nhiều tenant, **ownership** thường ảnh hưởng trực tiếp đến quyền: chủ sở hữu có thể xem, sửa, chia sẻ, chuyển giao hoặc xóa một tài nguyên tùy chính sách. Chuyển owner từ Lan sang Minh có thể khiến **quyền của cả hai thay đổi** ngay cả khi role và ACL khác chưa sửa.

Ví dụ:

```text
Tài liệu D42, tenant North
  ownerId: user:lan
  status: active
  version: 7

Yêu cầu: chuyển owner sang user:minh

Sau khi thành công:
  ownerId: user:minh
  version: 8
  audit: owner_changed(D42, North, Lan -> Minh, ai thực hiện, vì sao...)
```

**Không đủ** nếu server chỉ cập nhật `ownerId` rồi ghi: “D42 updated”. Người điều tra cần biết **ai** đã yêu cầu, **quyền nào** cho phép, owner **trước/sau** là ai, ở **tenant nào**, vào **lúc nào**, request/job nào, giao dịch **có commit thật không**, và bản ghi có bị sửa hoặc thiếu không.

Owner change là một thao tác đặc biệt nguy hiểm:

- **Privilege transfer:** owner mới có thể có quyền mạnh hơn; owner cũ có thể mất quyền.
- **Self-escalation:** attacker tự gửi `newOwnerId` của mình để chiếm tài nguyên người khác.
- **Cross-tenant:** chuyển quyền/đối tượng sang người ở tenant khác mà policy không cho phép.
- **BOLA/IDOR:** thay `documentId` để thao tác trên tài liệu không thuộc phạm vi actor.
- **Repudiation:** sau sự cố không thể chứng minh ai đã thực hiện nếu audit thiếu/được ghi không đúng.
- **TOCTOU:** kiểm tra owner ở T1 nhưng owner hoặc membership thay đổi trước khi commit ở T2.

Audit là **bằng chứng phục vụ truy vết và kiểm toán**; nó **không thay thế** việc PEP/PDP từ chối thao tác không được phép.

## 2. Những ý nghĩa khác nhau của “owner”

| Khái niệm | Ví dụ | Cần phân biệt |
| --- | --- | --- |
| **Resource owner** | `document.ownerId=user:lan` | Principal sở hữu **tài liệu cụ thể** theo chính sách |
| **Tenant owner** | Ngọc sở hữu tenant North | Quyền quản trị/chuyển giao **tenant** theo workflow đặc biệt |
| **Creator** | `createdBy=user:hoa` | Ai tạo tài nguyên ban đầu, thường **không đổi** khi owner đổi |
| **Manager/custodian** | Người chịu trách nhiệm vận hành | Không mặc nhiên là owner theo authorization |
| **Requester/actor** | User Lan gọi API chuyển owner | Ai đã được xác thực và đang **yêu cầu** thay đổi |
| **Approver** | Admin hoặc owner đích chấp thuận | Người chấp thuận theo **quy trình** riêng |
| **Executor/service** | `service:ownership-worker` | Workload thực thi job, **không đồng nhất** với requester |
| **Beneficiary/new owner** | Minh nhận D42 | Người được chuyển quyền; cần đủ điều kiện nhận |

Một record có thể có cả `ownerId`, `createdBy` và `tenantId`. Chỉ thay `ownerId` **không** được tự ý ghi đè `createdBy` hay `tenantId`.

**Tenant ownership transfer** thường có hậu quả lớn hơn chuyển owner tài liệu (billing, danh tính, SSO, quản trị). Nó cần action và workflow riêng, có thể yêu cầu MFA mới, chấp thuận hai bên, phê duyệt hỗ trợ và kiểm soát “owner cuối cùng”. Ví dụ mã trong bài tập trung vào **document owner change trong cùng tenant**, không cấp quyền chuyển tenant owner.

## 3. Hành động và quyền tối thiểu

Không dùng một action chung `document:update` làm phép chuyển owner nếu sản phẩm muốn quản trị ownership chặt chẽ. Nên có action chuyên biệt:

| Action | Mục đích | Điều kiện minh họa |
| --- | --- | --- |
| `document:read` | Đọc tài liệu | Role + tenant + owner/ACL + classification |
| `document:update` | Đổi nội dung metadata thông thường | Role editor + object grant |
| `document:owner:transfer` | **Đổi owner** tài liệu | Current owner + role hợp lệ + MFA + target cùng tenant |
| `document:owner:request` | Đề xuất chuyển owner | Current owner và target hợp lệ |
| `document:owner:accept` | Người nhận chấp thuận | Đúng recipient và request còn hạn |
| `document:owner:override` | Quản trị chuyển owner khẩn cấp | Permission đặc biệt + phê duyệt/JIT + audit |
| `tenant:ownership:transfer` | Thay chủ sở hữu tenant | Workflow tenant riêng, không dùng rule document |
| `audit:owner-change:read` | Xem lịch sử đổi owner | Cấp quyền đọc audit theo tenant/object/field |

Trong **chính sách minh họa** của bài:

1. Actor đã xác thực, account active, có membership `editor` active tại **tenant của D42**.
2. Actor chính là **owner hiện tại** của D42; không dùng `oldOwnerId` trong body làm bằng chứng.
3. D42 `active`, không `legalHold`, tenant active.
4. Người nhận là **user khác**, có membership active cùng tenant và đủ điều kiện nhận.
5. MFA của actor được IdP/session xác minh trong **5 phút**.
6. Transfer thành công phải được ghi **cùng transaction** với sự kiện audit và outbox.

Đây là policy để luyện kỹ thuật. Một sản phẩm có thể yêu cầu người nhận **accept** trước khi đổi, hoặc cho role khác chuyển owner theo workflow; điều đó cần rule và audit **tường minh**, không nên thêm ngoại lệ vô danh.

## 4. Trước tiên phải có đúng tài nguyên, đúng tenant

Giả sử client gửi:

```http
POST /tenants/North/documents/D42/transfer-owner
Authorization: Bearer <token>
Content-Type: application/json

{"newOwnerId":"user:minh"}
```

Các trường cần được hiểu đúng:

- `tenantId=North` trong path là **tenant đích được yêu cầu**, không phải bằng chứng caller thuộc North.
- `D42` là **Object ID được client chọn**; phải nạp từ DB với điều kiện `id + tenantId`.
- `newOwnerId=user:minh` là **đề xuất người nhận**, không chứng minh Minh tồn tại hay đủ điều kiện.
- `oldOwnerId` phải được lấy từ **bản ghi DB thực tế ngay tại thời điểm kiểm tra/commit**; không chép từ body.
- Actor ID phải lấy từ **session/token đã xác minh**, không từ header `X-Actor` hoặc body `requestedBy`.
- `action=document:owner:transfer` phải được handler xác định, không để client đổi thành `document:update` cho dễ qua quyền.

```text
Không đủ:
  authenticated(actor)
  AND syntacticallyValid(documentId)
  AND clientBody.oldOwnerId == actor.id

Cần:
  authenticatedActor == currentDbOwner
  AND actorMembership.tenantId == document.tenantId == requestedTenant
  AND newOwnerMembership.tenantId == requestedTenant
  AND actionPermission AND contextPolicy
  AND commit time guards
```

**UUID khó đoán hoặc chỉ kiểm tra role editor không thay object-level authorization.** Nếu D43 cùng tenant nhưng owner là người khác, Lan không được chuyển owner D43 chỉ vì Lan biết ID D43.

## 5. Hai loại audit khác nhau: quyết định và thay đổi đã commit

Để tránh kết luận sai, nên tách:

| Event | Khi nào? | Nói lên điều gì? |
| --- | --- | --- |
| **Authorization decision** | PDP đã đánh giá | `PERMIT`/`DENY` cho action với facts và policy version |
| **Owner change committed** | Transaction ghi owner đã commit | Owner thực sự đổi từ A sang B ở version xác định |
| **Attempt denied** | Caller bị từ chối, dù không có DB write | Có một lần cố chuyển owner không được phép |
| **Attempt failed/conflict** | Check có thể PERMIT nhưng commit lỗi | Không được báo thành công, không tạo event “changed” |
| **Approval/acceptance** | Quy trình chuyển quyền có bước phê duyệt | Một bước được chấp thuận, **chưa chắc owner đã đổi** |
| **Outbox delivery** | Relay phát thông báo sau commit | Event được giao cho consumer; có thể bị phát lại |

**`PERMIT` không đồng nghĩa “owner đã đổi”**; status `200` chỉ được trả khi thao tác đã commit thành công theo hợp đồng API. `202 Accepted` với workflow bất đồng bộ chỉ nghĩa request/job được tiếp nhận, không phải ownership đã thay.

Nếu audit ghi “owner_changed” trước database update, hoặc event được gửi ra ngoài rồi transaction rollback, hệ thống sẽ có **bằng chứng sai**. Ngược lại, database đổi owner nhưng audit không được ghi là **lỗ hổng khả năng truy nguyên**.

## 6. Các trường tối thiểu của một bản ghi owner change audit

Một audit event thường cần:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `eventId` | `evt-9c...` | Định danh duy nhất của event, hỗ trợ deduplication |
| `eventType` | `document.owner.changed` | Tên sự kiện rõ ngữ nghĩa |
| `occurredAt` | Timestamp DB/server | Thời điểm thay đổi đã commit |
| `tenantId` | `North` | Scope bảo mật của resource |
| `resourceType`, `resourceId` | `document`, `D42` | Đúng đối tượng |
| `oldOwnerId` | `user:lan` | Owner **trước**, lấy từ DB đã khóa |
| `newOwnerId` | `user:minh` | Owner **sau**, xác minh membership đúng tenant |
| `actorId`, `actorType` | `user:lan`, `user` | Principal đã xác thực gửi yêu cầu |
| `executorId` (nếu có) | `service:ownership-worker` | Workload thực thi thao tác |
| `action` | `document:owner:transfer` | Action thực mà policy kiểm tra |
| `decision`, `policyVersion` | `PERMIT`, `ownership-transfer-v1` | Policy cho phép tại lúc quyết định |
| `resourceVersionBefore/After` | `7 → 8` | Chỉ ra transition cụ thể |
| `requestId`, `traceId` | ID tương quan từ hệ thống | Nối API, PDP, DB, worker, support |
| `approvalId`, `transferRequestId` | Ref đã xác minh hoặc `null` | Liên kết workflow, không chứa token ký |
| `reasonCode` | `OWNER_INITIATED` | Lý do có cấu trúc, không tin free text |
| `outcome` | `COMMITTED` | Phân biệt với attempted/denied |

**Không nên ghi:** raw JWT, password, session cookie, invitation token, MFA recovery code, toàn bộ body, nội dung tài liệu, thông tin ngân hàng hoặc PII không cần. Nếu `actorId` hoặc `ownerId` là PII trong tổ chức, cần kiểm soát truy cập, thời hạn lưu và cơ chế đáp ứng yêu cầu riêng tư thích hợp.

### Ví dụ audit event sau khi commit

```json
{
  "eventId": "evt-0942",
  "eventType": "document.owner.changed",
  "occurredAt": "2026-11-28T10:15:00Z",
  "tenantId": "North",
  "resourceType": "document",
  "resourceId": "D42",
  "oldOwnerId": "user:lan",
  "newOwnerId": "user:minh",
  "actorId": "user:lan",
  "actorType": "user",
  "action": "document:owner:transfer",
  "decision": "PERMIT",
  "policyVersion": "document-ownership-transfer-v1",
  "resourceVersionBefore": 7,
  "resourceVersionAfter": 8,
  "requestId": "req-7e",
  "reasonCode": "OWNER_INITIATED",
  "approvalId": null,
  "outcome": "COMMITTED"
}
```

Mốc thời gian, ID và số version trên là **giả lập để học**, không phải thông tin của người thật. Nếu có yêu cầu phê duyệt, `approvalId` phải trỏ đến một record đã được hệ thống xác thực, không chép một chuỗi client tự nhập để đánh dấu như đã duyệt.

## 7. Bằng chứng owner trước/sau phải đến từ trạng thái đáng tin

Anti-pattern:

```ts
// SAI: client tự khai oldOwnerId; audit có thể bị giả.
audit.insert({
  oldOwnerId: request.body.oldOwnerId,
  newOwnerId: request.body.newOwnerId,
  actorId: request.body.actorId,
});
await db.documents.update({
  where: { id: request.params.documentId },
  data: { ownerId: request.body.newOwnerId },
});
```

Với code này, log có thể ghi “Lan → Minh” dù owner thực tế trước đó là Hòa; kẻ tấn công có thể mạo danh actor; record D42 có thể thuộc tenant khác; audit có thể tồn tại ngay cả khi update thất bại.

Thay vào đó:

1. Nạp **document theo ID + tenant** dưới cơ chế khóa/phiên bản thích hợp.
2. Ghi nhận `oldOwnerId`, `versionBefore` từ **bản ghi hiện tại**.
3. Kiểm tra target user/membership và policy theo đúng resource.
4. UPDATE với điều kiện `tenantId, id, oldOwnerId, version, status`; yêu cầu đúng **một hàng** đổi.
5. Ghi **owner-change event** và **outbox** trong **cùng transaction** với thay đổi; chỉ trả thành công sau commit.
6. Khi kiểm tra hậu kiểm, `newOwnerId` phải bằng owner thực sự đã commit; ID của transaction/row version phải tương ứng.

Khi phát hiện owner cũ và owner mới **giống nhau**, không nên phát event `owner_changed` khẳng định có transition nếu thực tế không đổi. Có thể trả idempotent no-op và ghi một event `owner.transfer.noop` nếu business cần theo dõi ý định, nhưng phải khác `COMMITTED change`.

## 8. Workflow chuyển ownership có approval và acceptance

Không phải hệ thống nào cũng cho đổi owner ngay trong một request. Với đối tượng quan trọng:

```mermaid
flowchart TD
    A[Old owner đề nghị transfer] --> B[PEP xác minh actor + tenant + object]
    B --> C[PDP check document:owner:request]
    C --> D{PERMIT?}
    D -->|Không| X[DENY + attempt audit]
    D -->|Có| E[Create pending transfer + audit requested]
    E --> F[New owner xác thực và chấp nhận]
    F --> G[Kiểm tra acceptance + expiry + tenant]
    G --> H[Revalidate old owner / role / document]
    H --> I{Policy final PERMIT?}
    I -->|Không| Y[Expired / revoked / denied, không đổi owner]
    I -->|Có| J[Transaction: update owner + committed audit + outbox]
```

**Mỗi trạng thái phải được gọi đúng tên**:

```text
requested -> pending_acceptance -> accepted -> committed
                |                  |
                +-> rejected       +-> expired/conflicted
                +-> cancelled
```

Event `owner_transfer_requested` hoặc `owner_transfer_accepted` **chưa phải** `owner_changed`. Một acceptance cũ không tự hợp lệ nếu document đã đổi owner/tenant hoặc role requester đã bị thu hồi. Các bước cuối phải revalidate theo hợp đồng hiệu lực.

**Owner tenant:** quy trình có thể cần phê duyệt hai bên, MFA mới và bảo vệ “last owner”. Không nên tái sử dụng thẳng endpoint `document:owner:transfer` để thay `tenant.ownerId`.

## 9. PEP, PDP, PIP, PAP và nguồn sự thật

```mermaid
sequenceDiagram
    actor U as Lan / Client
    participant PEP as Ownership API / PEP
    participant PIP as Membership + Identity PIP
    participant DB as Document DB
    participant PDP as Policy / PDP
    participant OUT as Audit + Outbox
    U->>PEP: POST /North/D42/transfer-owner -> Minh
    PEP->>PIP: Xác minh actor, membership và MFA
    PEP->>DB: Load D42 trong North, lock/version
    PEP->>PIP: Load Minh active tại North
    PEP->>PDP: actor, action, resource, target, context
    PDP-->>PEP: PERMIT / DENY + policyVersion
    alt PERMIT và guards còn đúng
        PEP->>DB: Update owner Lan -> Minh, version 7 -> 8
        PEP->>OUT: Insert owner_changed + outbox CÙNG transaction
        DB-->>PEP: Commit thành công
        PEP-->>U: 200 + safe result
    else DENY / conflict / dependency error
        PEP-->>U: 403/404/409/503, không đổi owner
        PEP->>OUT: Audit attempt tách biệt, không có owner_changed
    end
```

**PEP** bảo vệ mọi đường thực hiện owner change; **PDP** ra quyết định trên facts; **PIP** cung cấp account, membership, ownership và quyền có thẩm quyền; **PAP** quản lý policy, role và quy trình phê duyệt.

Với cùng tài liệu, người có `document:update` không tự có `document:owner:transfer`. Audit có thể hỗ trợ phát hiện sai phạm **sau khi xảy ra**, nhưng PEP phải ngăn sai phạm **trước khi ghi**.

## 10. TypeScript: facts và PDP cho owner transfer

Ví dụ TypeScript sau minh họa **một workflow direct transfer**: chủ tài liệu hiện tại có role editor trong tenant, đủ MFA và muốn chuyển owner cho user active khác ở cùng tenant. Các helper bên ngoài sẽ cần triển khai, runtime validation và transaction thực tế.

### 10.1. Hợp đồng dữ liệu

```ts
type Effect = "PERMIT" | "DENY";
type MemberRole = "viewer" | "editor" | "tenant_admin";

type Subject = {
  id: string;                  // Session/IdP đã xác minh.
  active: boolean;
};

type Tenant = {
  id: string;
  status: "active" | "suspended";
};

type Membership = {
  subjectId: string;
  tenantId: string;
  role: MemberRole;
  active: boolean;
  expiresAtMs: number;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "active" | "archived";
  legalHold: boolean;
  version: number;
};

type VerifiedContext = {
  verifiedSubjectId: string;
  requestedTenantId: string;
  action: string;
  nowMs: number;                // Đồng hồ server.
  verifiedMfaAtMs: number | null; // Từ IdP/session.
};

type OwnershipFacts = {
  subject: Subject | null;
  tenant: Tenant | null;
  actorMembership: Membership | null;
  targetMembership: Membership | null;
  document: Document | null;
  context: VerifiedContext | null;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "document-ownership-transfer-v1";
const MFA_MAX_AGE_MS = 5 * 60_000;

function decision(effect: Effect, reason: string): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}

function recentVerifiedMfa(
  timestamp: number | null, nowMs: number
): boolean {
  return typeof timestamp === "number" &&
    Number.isSafeInteger(timestamp) &&
    timestamp >= 0 &&
    timestamp <= nowMs &&
    nowMs - timestamp <= MFA_MAX_AGE_MS;
}
```

### 10.2. PDP tính quyền, không tự cập nhật DB

```ts
function authorizeOwnerTransfer(f: OwnershipFacts): Decision {
  const { subject, tenant, actorMembership: actor,
    targetMembership: target, document: doc, context: c } = f;

  if (!c || c.action !== "document:owner:transfer" ||
      typeof c.requestedTenantId !== "string" ||
      !c.requestedTenantId ||
      !Number.isSafeInteger(c.nowMs) || c.nowMs < 0) {
    return decision("DENY", "INVALID_ACTION_OR_CONTEXT");
  }
  if (!subject || subject.active !== true ||
      typeof subject.id !== "string" || !subject.id ||
      subject.id !== c.verifiedSubjectId) {
    return decision("DENY", "UNVERIFIED_OR_INACTIVE_ACTOR");
  }
  if (!tenant || tenant.id !== c.requestedTenantId ||
      tenant.status !== "active") {
    return decision("DENY", "TENANT_NOT_ACTIVE_OR_MISMATCHED");
  }
  if (!doc || typeof doc.id !== "string" || !doc.id ||
      doc.tenantId !== tenant.id ||
      typeof doc.ownerId !== "string" || !doc.ownerId ||
      doc.status !== "active" ||
      doc.legalHold !== false ||
      !Number.isSafeInteger(doc.version) || doc.version < 0) {
    return decision("DENY", "INVALID_OR_RESTRICTED_DOCUMENT");
  }
  if (doc.ownerId !== subject.id) {
    return decision("DENY", "ACTOR_NOT_CURRENT_OWNER");
  }
  if (!actor || actor.active !== true ||
      actor.subjectId !== subject.id ||
      actor.tenantId !== tenant.id ||
      actor.role !== "editor" ||
      !Number.isSafeInteger(actor.expiresAtMs) ||
      actor.expiresAtMs <= c.nowMs) {
    return decision("DENY", "NO_TRANSFER_PERMISSION_AT_TENANT");
  }
  if (!target || target.active !== true ||
      typeof target.subjectId !== "string" ||
      !target.subjectId ||
      target.subjectId === subject.id ||
      target.tenantId !== tenant.id ||
      (target.role !== "viewer" &&
       target.role !== "editor" &&
       target.role !== "tenant_admin") ||
      !Number.isSafeInteger(target.expiresAtMs) ||
      target.expiresAtMs <= c.nowMs) {
    return decision("DENY", "INVALID_NEW_OWNER_OR_TENANT");
  }
  if (!recentVerifiedMfa(c.verifiedMfaAtMs, c.nowMs)) {
    return decision("DENY", "RECENT_MFA_REQUIRED");
  }
  return decision("PERMIT", "OWNER_TRANSFER_ALLOWED");
}
```

**Giải thích:** Policy kiểm tra **actor là owner thực tế**, role editor active ở **đúng tenant**, người nhận có membership hợp lệ **cùng tenant**, document active không bị legal hold, và MFA mới. Nó không cấp `PERMIT` cho `tenant_admin` chỉ vì tên admin, và không tự cho người nhận ngoài tenant.

**Giới hạn quan trọng:** Đây là **policy minh họa**, không phải yêu cầu mọi chủ sở hữu luôn phải có role editor hoặc lúc nào cũng cần MFA 5 phút. Trong sản phẩm thật, cần thêm ownership acceptance/approval, sensitivity, data residency, legal hold workflow, role activation, SoD, quyền của admin override và semantics của tài nguyên.

PDP chỉ nhận facts từ **PEP/PIP/DB đáng tin**. Client không được gửi object `Membership`, `Document`, `verifiedMfaAtMs` hoặc `subject.active` rồi yêu cầu hệ thống tin. TypeScript types không thay thế runtime schema validation.

## 11. PEP TypeScript: đổi owner và ghi audit cùng transaction

Ví dụ tiếp theo xây dựng endpoint **direct transfer**. Mục tiêu là ràng buộc **chính xác một document, tenant, old owner, new owner, version** và không tạo owner-change event nếu không có thay đổi thành công.

```ts
// PSEUDOCODE: các helper cần hiện thực trên hạ tầng thật.
async function transferDocumentOwnerHandler(request) {
  const session = await verifyUserSession(request);
  if (!session) return http(401);

  const path = parseDocumentTransferPathStrict(request.params);
  const body = parseOwnerTransferBodyStrict(request.body);
  // Body chỉ được có newOwnerId, không nhận actorId/oldOwnerId/tenantId.
  if (!path.ok || !body.ok) return http(422);

  const { tenantId, documentId } = path.value;
  const requestedNewOwnerId = body.value.newOwnerId;
  const requestId = verifiedRequestCorrelationId(request);
  const action = "document:owner:transfer";

  let committed: {
    documentId: string;
    tenantId: string;
    ownerId: string;
    version: number;
  };
  try {
    // Tất cả ghi nghiệp vụ + committed audit + outbox là một unit.
    committed = await db.transaction(async tx => {
      const nowMs = tx.trustedNowMs();
      const tenant = await tx.lockTenant(tenantId);
      const doc = await tx.lockDocument({
        id: documentId, tenantId,
      });
      if (!doc) throw new NotFoundError();

      const actorMembership = await tx.loadMembership({
        subjectId: session.subjectId, tenantId,
      });
      const targetMembership = await tx.loadMembership({
        subjectId: requestedNewOwnerId, tenantId,
      });
      const actorActive = await tx.loadAccountActive(session.subjectId);

      // Nguồn MFA là session/IdP đã xác minh, không phải body.
      const mfaAtMs = await verifiedMfaTimestamp(session);
      const facts: OwnershipFacts = {
        subject: {
          id: session.subjectId,
          active: actorActive === true,
        },
        tenant,
        actorMembership,
        targetMembership,
        document: doc,
        context: {
          verifiedSubjectId: session.subjectId,
          requestedTenantId: tenantId,
          action, nowMs,
          verifiedMfaAtMs: mfaAtMs,
        },
      };

      const pdp = authorizeOwnerTransfer(facts);
      if (pdp.effect !== "PERMIT") {
        throw new AuthorizationDeniedError(pdp.reason);
      }

      // TypeScript không tự narrow nullable facts sau một PDP PERMIT.
      if (!targetMembership ||
          targetMembership.subjectId !== requestedNewOwnerId) {
        throw new AuthorizationDeniedError("TARGET_BINDING_MISMATCH");
      }

      // oldOwnerId luôn từ bản ghi DB đã khóa, không từ request body.
      const oldOwnerId = doc.ownerId;
      const newOwnerId = targetMembership.subjectId;
      const before = doc.version;
      const after = before + 1;

      // UPDATE chỉ thành công nếu chính document và trạng thái đã check
      // vẫn đúng. Đường revoke/ACL phải cùng consistency protocol.
      const changed = await tx.updateDocumentOwnerScoped({
        documentId,
        tenantId,
        expectedOldOwnerId: oldOwnerId,
        expectedVersion: before,
        expectedStatus: "active",
        requireLegalHoldFalse: true,
        newOwnerId,
        nextVersion: after,
      });
      if (changed !== 1) throw new ConcurrentChangeError();

      const eventId = tx.newOwnerChangeEventId();
      const audit = {
        eventId,
        eventType: "document.owner.changed",
        occurredAt: tx.trustedTimestamp(),
        actorId: session.subjectId,
        tenantId,
        resourceType: "document",
        resourceId: documentId,
        action,
        oldOwnerId,
        newOwnerId,
        resourceVersionBefore: before,
        resourceVersionAfter: after,
        policyVersion: pdp.policyVersion,
        decision: "PERMIT",
        reasonCode: "OWNER_INITIATED",
        requestId,
        outcome: "COMMITTED",
      };

      // Audit thất bại -> rollback cả owner update.
      await tx.insertOwnerChangeAudit(audit);
      // Outbox cùng commit; relay có thể phát lại, consumer phải dedupe.
      await tx.insertOutbox({
        id: eventId,
        eventType: audit.eventType,
        eventPayload: safeOwnerChangeEventPayload(audit),
      });
      return { documentId, tenantId, ownerId: newOwnerId, version: after };
    });

  } catch (error) {
    try {
      await auditOwnerTransferAttemptSeparately({
        actorId: session.subjectId,
        tenantId, documentId, requestId, action,
        outcome: classifyOwnerTransferFailure(error),
      });
    } catch {
      // Không làm lỗi audit thứ cấp biến giao dịch đã rollback
      // thành response thành công. Phải cảnh báo sự cố audit riêng.
      reportSecurityAuditSinkFailureSafely({ requestId, action });
    }
    return safeTransferError(error); // 403/404/409/503 phù hợp.
  }
  // Phản hồi thành công chỉ được tạo SAU KHI transaction commit.
  return http(200, committed);
}
```

**Đây là pseudocode, không phải endpoint chạy độc lập.** Tùy framework/DB, các helper có thể dùng cú pháp khác. Những điều bắt buộc khi hiện thực:

- `verifyUserSession` phải xác minh issuer/audience, expiry và principal; `verifiedMfaTimestamp` chỉ trả dữ kiện từ session/IdP đã được kiểm chứng.
- `parseOwnerTransferBodyStrict` reject `actorId`, `oldOwnerId`, `tenantId`, `status`, `version` và trường lạ; kiểm tra kiểu/format `newOwnerId`.
- `tx.loadMembership` phải gắn **subjectId + tenantId**, kiểm tra trạng thái và role qua policy. Nó không được nhận object role do client tự gửi.
- `tx.lockDocument` phải nạp từ **đúng tenant**, không có đường bypass chỉ theo `documentId`; áp dụng version/lock phù hợp.
- `tx.updateDocumentOwnerScoped` phải kiểm tra các điều kiện trên **chính hàng được cập nhật**; trả đúng số dòng, không thành công nếu `0`.
- `insertOwnerChangeAudit` và `insertOutbox` phải chạy **trong cùng transaction** với owner update, không qua call ngoài database trước commit.
- `auditOwnerTransferAttemptSeparately` ghi yêu cầu thất bại ở kênh audit phù hợp; không tạo `owner.changed` khi chưa commit và không ghi giá trị nhạy cảm.

Nếu kênh ghi audit cho **attempt bị từ chối** lỗi, cần phát cảnh báo và theo dõi mất tính đầy đủ của attempt log. Một audit attempt phụ không thành công **không được** đổi kết quả authorization thành `PERMIT`; chính sách có thể yêu cầu tạm ngừng các thao tác nhạy cảm khi hệ thống audit không khả dụng.

**Một ngoại lệ quan trọng:** Mã mẫu chỉ kiểm tra target membership, chưa chứng minh `newOwnerId` là một account chưa bị disable nếu membership active vẫn chưa đồng bộ với account store. Nếu policy yêu cầu, PEP/PIP cần nạp thêm trạng thái target account đã xác minh và đưa vào PDP. Tương tự, một tổ chức có thể yêu cầu target consent, approval và legal-hold exception qua workflow riêng.

### Vấn đề khi hệ thống có nhiều nguồn dữ liệu quyền

Không nên hiểu `db.transaction` là khóa mọi thứ trên toàn hệ thống. Nếu role, account, approval hay MFA nằm ở **dịch vụ khác**, transaction của document DB không thể tự khóa các thay đổi ngoài đó. Hãy quy định **điểm hiệu lực** của revoke, authoritative reads, version/epoch và bước revalidation hoặc giao thức đồng bộ phù hợp. Không tuyên bố “chuyển owner an toàn tức thời” chỉ dựa trên một lần PDP `PERMIT`.

## 12. SQL: điều kiện cập nhật, version và audit event

Một skeleton theo phong cách PostgreSQL (các tham số đã qua schema/policy):

```sql
BEGIN;

-- Lock tài liệu trong tenant được chọn.
SELECT id, tenant_id, owner_id, status, legal_hold, version
FROM documents
WHERE id = :document_id
  AND tenant_id = :tenant_id
FOR UPDATE;

-- Sau khi PEP/PDP xác minh actor, target membership, MFA và action:
UPDATE documents
SET owner_id = :verified_new_owner_id,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND owner_id = :db_old_owner_id
  AND status = 'active'
  AND legal_hold = FALSE
  AND version = :expected_version
  AND owner_id <> :verified_new_owner_id
RETURNING id, owner_id, version;

-- Chỉ tiếp tục nếu UPDATE trả ĐÚNG MỘT hàng.
-- old_owner_id phải lấy từ SELECT bị khóa; new_owner_id từ update.
INSERT INTO owner_change_audit (
  event_id, tenant_id, resource_type, resource_id,
  old_owner_id, new_owner_id,
  actor_id, action, policy_version, request_id,
  version_before, version_after, outcome
) VALUES (
  :event_id, :tenant_id, 'document', :document_id,
  :db_old_owner_id, :verified_new_owner_id,
  :verified_actor_id, 'document:owner:transfer',
  :policy_version, :request_id,
  :expected_version, :expected_version_plus_one, 'COMMITTED'
);

INSERT INTO outbox_events (event_id, event_type, safe_payload)
VALUES (:event_id, 'document.owner.changed', :safe_event_payload);

COMMIT;
```

**Chú ý:** SQL trên là **skeleton trình tự trong một transaction**, không phải một script độc lập đã có kiểm tra `rowCount`. Ứng dụng phải kiểm tra đúng **một hàng cập nhật** và `ROLLBACK` khi không đạt hoặc khi insert audit/outbox lỗi; transaction không tự biết một update 0 dòng là bất hợp lệ.

Để tăng bảo vệ:

- Dùng **unique constraint** trên `(tenant_id, resource_id, version_after)` trong audit committed nếu mỗi phiên bản sở hữu chỉ có một lần đổi hợp lệ. Tùy model, ràng buộc này phải xét loại event và version không phải owner-change.
- Dùng **foreign key/composite tenant key** để người nhận thuộc tenant hợp lệ; vẫn cần policy role/MFA ở server.
- Nếu dùng **row-level security (RLS)**, DB context phải được thiết lập từ server tin cậy, đúng transaction, không tái sử dụng nhầm từ connection pool.
- Kiểm tra trạng thái/legal hold ở cả PDP và SQL để chặn những thay đổi đến giữa kiểm tra và cập nhật.
- Audit schema có thể đặt cùng database để có transaction atomic; hạn chế quyền `UPDATE/DELETE` trên log bằng DB roles thích hợp.

**Không** dùng SQL `UPDATE documents SET owner_id=:new WHERE id=:id` rồi tạo audit ở một request ngoài transaction: sẽ mở lỗi cross-tenant, stale owner và audit thiếu khi service crash.

## 13. Audit có cần bất biến, append-only và chống giả mạo không?

Một bản ghi có thể tồn tại nhưng **không đáng tin** nếu actor có thể sửa/xóa nó. Thiết kế audit cần cân đối giữa yêu cầu vận hành, pháp lý và rủi ro.

### 13.1. Append-only theo logic

Khi event owner change đã commit:

- Không cập nhật `oldOwnerId`, `newOwnerId`, `actorId` hoặc `occurredAt` của event cũ để “sửa lịch sử”.
- Nếu bản ghi có lỗi dữ liệu, tạo **sự kiện đính chính (correction)** liên kết `originalEventId`; vẫn giữ lịch sử và lý do sửa, theo chính sách quản trị phù hợp.
- Tách quyền **ghi sự kiện mới** khỏi quyền **đọc audit** và **quản trị retention**. Tenant admin thường không được quyền xóa audit về chính thao tác của mình.
- Dùng storage/DB grants, WORM/immutable retention ở môi trường yêu cầu, backup và monitoring để hạn chế sửa/xóa trái phép.

**Append-only ở tầng ứng dụng không đồng nghĩa tamper-proof.** DBA đặc quyền cao hoặc service bị xâm nhập vẫn có thể thay log nếu không có lớp bảo vệ độc lập.

### 13.2. Tamper-evident nếu cần

Hệ thống có thể tạo chuỗi hash/signature cho event theo phạm vi, ví dụ:

```text
canonicalEvent = canonicalSerialize(
  eventId, tenantId, resourceId, oldOwnerId, newOwnerId,
  actorId, versionBefore, versionAfter, occurredAt
)

eventHash = SHA256(previousEventHash || canonicalEvent)
```

Ý tưởng này giúp **phát hiện** một số thay đổi hoặc đứt chuỗi nếu hash được kiểm tra từ **một mốc tin cậy bên ngoài** (ví dụ ký/anchor định kỳ ở storage riêng). Hash được lưu ngay cạnh event và bị sửa cùng lúc **không đủ** để chống người có toàn quyền DB. Với nhiều luồng ghi song song, phải thiết kế thứ tự, phạm vi hash chain, cách nhận biết lỗ hổng, rotate key và schema canonicalization.

Chữ ký số, encryption và immutable storage **không thay thế** authorization, tenant scoping hoặc việc ghi đúng old/new owner từ transaction.

### 13.3. Giới hạn dữ liệu cá nhân

Audit có thể cần lưu user ID lịch sử nhưng không cần email, họ tên, địa chỉ IP chi tiết hay thông tin ngân hàng. Dùng **ID ổn định** và áp policy đọc; retention/archival/erasure theo yêu cầu pháp luật, hợp đồng và quy định tổ chức. Khi user bị xóa, một **tombstone/pseudonym** có thể cần để audit vẫn truy nguyên được mà không giữ thông tin định danh không cần thiết.

## 14. Atomic audit, transactional outbox và eventual delivery

Cần phân biệt ba vấn đề:

1. **Atomic owner + audit:** Không bao giờ có **owner change committed** nếu không có audit committed tương ứng.
2. **Atomic intent + outbox:** Trong cùng transaction, ghi sự kiện cho relay về sau; nếu DB commit, event có trong outbox.
3. **Delivery tới consumer/SIEM:** Relay có thể chạy chậm hoặc phát lại message; consumer phải **idempotent** theo `eventId`.

```mermaid
flowchart LR
    PEP[PEP transaction] --> DOC[(Document owner version+1)]
    PEP --> AUD[(Committed audit)]
    PEP --> OUT[(Outbox event)]
    OUT --> RELAY[Outbox relay]
    RELAY --> BUS[Event bus]
    BUS --> IDX[History/Search index]
    BUS --> SIEM[Security monitoring]
    BUS --> NOTIFY[Owner notification]
```

**Outbox không tạo exactly-once delivery**; nó giải quyết tính nguyên tử giữa DB thay đổi và **ý định phát event**. Consumer phải dedupe, xác minh schema/source/tenant, không dùng message chưa được kiểm chứng để tự đổi owner lần nữa.

Nếu outbox relay tạm lỗi sau commit, record audit trong DB vẫn tồn tại và có thể truy vấn; cần monitoring backlog và retry. Nếu DB audit insert lỗi, với hệ thống yêu cầu audit bắt buộc thì **rollback owner change**. Nếu một tổ chức chọn khả năng sẵn sàng cao hơn audit completeness cho một loại thao tác ít nhạy cảm, đó phải là quyết định rủi ro **tường minh**, không phải fallback âm thầm.

## 15. Retry, idempotency, no-op và thao tác đồng thời

Một client có thể gửi lại request do timeout sau khi transaction đã commit. Worker có thể nhận cùng queue message nhiều lần. Cần phân biệt:

| Tình huống | Hành vi an toàn |
| --- | --- |
| Cùng requestId/idempotency key được gửi lại cùng payload | Tra cứu outcome đã commit theo actor/tenant/action/resource và trả kết quả hợp lệ, không tạo owner-change thứ hai |
| Cùng key nhưng payload khác/new owner khác | Reject conflict, không sử dụng kết quả request khác |
| Client yêu cầu owner mới bằng owner hiện tại | No-op/reject theo hợp đồng; **không** phát `owner_changed` giả |
| Hai người đồng thời cố đổi D42 từ Lan sang hai owner khác | Lock/CAS cho **một** transition; request còn lại conflict/recheck |
| Request đã PERMIT nhưng owner đổi trước commit | Conditional update không thành công; không tạo committed audit |
| Worker crash sau DB commit trước ack | Relay/worker dedupe theo `eventId`, không đổi owner thêm |
| Job transfer bị cancel/expired | Không thực thi; audit attempt/state transition phù hợp |
| Approval bị thu hồi | Không dùng approval stale làm bằng chứng, từ chối finalization |

**Idempotency key không phải permission.** Endpoint tra cứu lại outcome phải xác minh caller đang được phép xem kết quả; không dùng `idempotencyKey` như bearer token để tải lịch sử chuyển quyền của user khác.

Một cơ chế phù hợp dùng unique constraint với `(actorId, tenantId, action, idempotencyKey)` và fingerprint của payload; thời gian lưu key cần tương xứng với retry window. Không để một request retry **bỏ qua bước authorization mới** nếu chính sách yêu cầu quyền tại thời điểm hiện tại và caller đang xin thực hiện thay đổi khác.

## 16. Audit trong workflow system, migration và admin override

Không phải mọi đổi owner đều do old owner tự gửi:

| Nguồn thay đổi | Actor/executor | Cần audit thêm |
| --- | --- | --- |
| **Direct user transfer** | Current owner | MFA, tenant membership, old/new, action, decision |
| **Accepted transfer** | Current owner + recipient, có thể worker finalize | Transfer request ID, acceptance, expiry, final authorization |
| **Tenant admin override** | Admin được cấp quyền đặc biệt | Approval ID, ticket, reason, cấp quyền tạm thời và phân tách trách nhiệm |
| **Support break-glass** | Support principal dưới JIT | Ticket, approver, duration, tenant scope, lý do và giám sát tăng cường |
| **Scheduled reallocation** | Workload service | Service identity, policy/action allowlist, job record, owner mapping |
| **Data migration** | Migration principal | Change ticket, source/destination scope, batch ID, mỗi object/version, checkpoint |
| **Rollback/correction** | Principal được phép thực hiện rollback | **Owner transfer mới** với old/new thật, không sửa/xóa audit cũ |

**Quan trọng:** Không dùng `actorId=system` chung cho mọi thay đổi do script. Nếu service thực thi thay một user/admin, cần **requesterId + executorId** riêng, cùng nguyên nhân/ticket nguồn. Với migration hàng loạt, không chỉ ghi một dòng “migrated 1000 rows”: phải có log khả năng truy nguyên mỗi object đã đổi, ít nhất ID/scope/old/new/version và batch reference.

Nếu chuyển owner giữa tenant được hỗ trợ, đây có thể là **vừa chuyển owner vừa chuyển data tenancy** và yêu cầu workflow riêng cho data residency, ACL, billing, khóa mã hóa, child resources và quyền hai tenant. Policy direct transfer trong bài **cấm** cross-tenant, tránh vô ý dùng nó làm đường di chuyển dữ liệu.

## 17. Đọc owner-change history cũng là một permission

Một endpoint:

```http
GET /tenants/North/documents/D42/ownership-history
```

không nên trả lịch sử chỉ vì caller biết `D42` hoặc `eventId`. Cần:

1. Xác minh actor, tenant membership, quyền `audit:owner-change:read` hoặc permission xem lịch sử theo policy.
2. Nạp D42 trong **North**; xét object-level/tenant-level visibility.
3. Truy vấn `owner_change_audit` theo **tenantId + resourceType + resourceId`, không chỉ `eventId` toàn cục.
4. Projection field theo quyền: người dùng thường có thể thấy owner trước/sau, còn IP/ticket/approval details dành cho auditor nội bộ.
5. Kiểm soát search/filter/count/export audit để không suy ra thông tin tenant khác.
6. Audit cả việc **xem hoặc xuất lịch sử nhạy cảm** nếu policy yêu cầu.

```sql
SELECT event_id, occurred_at, old_owner_id, new_owner_id,
       actor_id, resource_id, version_before, version_after
FROM owner_change_audit
WHERE tenant_id = :authorized_tenant_id
  AND resource_type = 'document'
  AND resource_id = :authorized_document_id
ORDER BY version_after ASC;
```

Đây là query mẫu **sau khi đã authorize read history**. Một filter đúng tenant không tự cho user xem mọi audit trong tenant. Pagination/cursor phải ràng buộc chính sách và tenant; cache history phải tránh cross-tenant leakage.

Nếu owner cũ đã rời tenant, policy có thể hạn chế quyền xem lịch sử theo quan hệ hiện hành; không tự coi “đã từng là owner” là quyền truy cập vô thời hạn.

## 18. Những sai lầm audit thường gặp

| Anti-pattern | Hậu quả | Biện pháp |
| --- | --- | --- |
| Ghi oldOwner theo body client | Lịch sử giả, không truy nguyên đúng trạng thái | Lấy từ DB đã khóa |
| Chỉ log `PATCH D42 200` | Không biết ai → ai, policy nào | Audit event owner-change chuyên biệt |
| Audit insert ngoài transaction | DB đổi owner nhưng audit mất hoặc log đổi khi DB rollback | Atomic update + audit + outbox |
| Event `changed` được phát trước commit | Consumer tin một thay đổi chưa tồn tại | Outbox và publish sau commit |
| Ghi `PERMIT` như `COMMITTED` | Nhầm authorization với execution | Tách decision/committed outcome |
| Actor ID từ header/body | Mạo danh chủ thể thực | Xác minh session/IdP; workload identity |
| Update chỉ theo document ID | Cross-tenant/BOLA | Tenant + resource ID + old owner + version + ACL |
| Role editor hoặc tenant admin được đổi mọi owner | Leo thang quyền | Action riêng, owner/approval và scope |
| Nhận newOwnerId thuộc tenant khác | Chuyển dữ liệu/quyền trái phép | Kiểm tra target membership cùng tenant |
| Admin tự xóa audit của mình | Che giấu lạm quyền | Append-only, quyền tách biệt, integrity monitoring |
| Audit chứa raw JWT, bank/card, notes | Lộ dữ liệu trong log | Minimize, masking, access controls |
| Rollback bằng cách sửa sự kiện cũ | Phá tính truy vết | Owner transfer mới + correction event riêng |
| Mỗi retry ghi thêm `owner_changed` | Lịch sử kép, notification lặp | Idempotency + version + eventId |
| Không audit đổi owner từ cron/migration | Đường bypass không có dấu vết | Shared PEP/DB event protocol |
| History API trả toàn bộ tenant | Rò actor/owner/tenancy | Phân quyền đọc audit theo tenant/object/field |
| Chỉ dùng hash chain trong cùng DB | Có thể sửa event và hash cùng lúc | Trusted external anchor, monitor và storage protections |

**Câu hỏi kiểm tra:** Nếu thay một URL từ D42 sang D43, một header thành `actor=admin` hoặc `tenant=South`, liệu vẫn không đổi owner và **không có event “changed” giả**? Nếu audit đã có “changed” dù row không đổi, hệ thống không đáp ứng tính chính xác của audit.

## 19. Audit completeness và reconciliation

Với ownership quan trọng, nên định kỳ so sánh:

- Mọi **committed owner transition** phải có đúng một event audit tương ứng cho `tenant, object, versionAfter`.
- Mỗi event `owner.changed` phải có `oldOwnerId != newOwnerId` và chuỗi version `before + 1 = after` theo model minh họa.
- Nếu object version có thể tăng vì sửa metadata khác, không được giả định **mọi version gap** là owner change; cần ownership-specific sequence hoặc event link thích hợp.
- Outbox có event nhưng consumer chưa xử lý quá lâu phải cảnh báo, không im lặng bỏ qua.
- Sự kiện audit hiển thị cho tenant A không được chứa object thực thuộc tenant B.
- Actor ID, policyVersion, requestId/approval reference phải đối chiếu được với các record/retention tương ứng trong khả năng hệ thống.

**Giới hạn của hậu kiểm:** Nếu owner ban đầu đã bị sửa trực tiếp mà không qua PEP/audit, chỉ nhìn trạng thái hiện tại có thể không đủ để khôi phục lịch sử đã mất. Cần DB permissions, trigger/CDC nếu phù hợp, quản lý migration, và giám sát đường ghi để giảm khả năng bypass. CDC cũng không tự chứng minh actor đã được authorize nếu không có identity và correlation đáng tin.

## 20. Ma trận kiểm thử Owner change audit

**Fixture:** Lan là actor đã xác thực, account active, role `editor@North` còn hạn và owner D42 thuộc North. D42 `active`, không legal hold, `version=7`. Minh là `viewer@North` active và có thể nhận owner; Hòa là owner D43 ở North; Bình là user `editor@South`. MFA của Lan được IdP xác minh 2 phút trước, trừ trường hợp test thay đổi. Chính sách demo cho phép **current owner có role editor chuyển D42 sang user khác có membership active cùng tenant**, không cho cross-tenant hoặc admin override trong endpoint thường.

| Ca | Đầu vào hoặc tình huống | Kỳ vọng bắt buộc |
| --- | --- | --- |
| 1 | Lan chuyển D42 sang Minh với facts hợp lệ | `PERMIT`; owner D42=Minh, version 7→8, audit `Lan→Minh` cùng transaction |
| 2 | Audit có `eventId`, `requestId`, `policyVersion`, actor/action/tenant | Record có đủ nguồn gốc, đúng giá trị từ server |
| 3 | Lan chuyển D42 sang Lan (same owner) | Từ chối hoặc no-op đúng hợp đồng; **không** sinh `owner.changed` giả |
| 4 | Lan đổi URL sang D43 do Hòa sở hữu | `DENY`/`404`, D43 không đổi; có thể ghi audit attempt |
| 5 | Lan request D42 North với `tenantId=South` | `DENY`/`404`, không lấy nhầm object |
| 6 | Lan gửi `newOwnerId=Bình`, membership chỉ ở South | `DENY`; không chuyển owner cross-tenant |
| 7 | Target user Minh bị disable hoặc không đủ điều kiện nhận | Không `PERMIT` nếu target account status là điều kiện policy |
| 8 | Target membership hết hạn/đã bị gỡ | `DENY`, không cập nhật |
| 9 | Lan role viewer North thay vì editor | `DENY` theo policy demo |
| 10 | Lan role editor South, không có role North | `DENY`, không mượn role khác tenant |
| 11 | Lan account bị khóa trước khi gửi | `DENY`, không đổi owner |
| 12 | D42 chuyển `archived` | `DENY`, không đổi |
| 13 | D42 vào legal hold | `DENY`, trừ workflow đặc quyền riêng được phép |
| 14 | MFA của Lan đã 20 phút | `DENY` do yêu cầu MFA trong 5 phút |
| 15 | Client gửi `mfaVerified=true` trong body | Không tạo MFA hợp lệ; xác minh session/IdP |
| 16 | Body thêm `oldOwnerId=Hòa` giả | Reject schema; audit không dùng owner client khai |
| 17 | Body thêm `actorId=tenant_admin` | Reject, actor vẫn là session Lan |
| 18 | Body thêm `tenantId=South` | Reject extra field/mismatch, không đổi tenant |
| 19 | Body tự đổi `action=document:update` | Handler vẫn check `document:owner:transfer` |
| 20 | Target ID không đúng schema/không tồn tại | Từ chối an toàn, không tạo committed audit |
| 21 | `documentId` là Object ID khác tenant nhưng đúng cú pháp | Không chạm object ngoài scope |
| 22 | PIP trả sai actor membership từ user khác | PDP `DENY` do subject binding |
| 23 | PIP/PDP/DB timeout hoặc exception | Không có `PERMIT` hợp lệ, transaction không commit |
| 24 | Transaction owner UPDATE 0 dòng | Conflict/deny, **không** insert `owner.changed` |
| 25 | D42 owner đổi từ Lan sang Hòa giữa PDP và UPDATE | CAS/lock chặn ghi và audit cũ sai |
| 26 | D42 version đổi 7→8 giữa check/commit | Request stale thất bại, không lost update |
| 27 | Membership/role Lan bị revoke trước commit | Không ghi sau mốc revoke theo consistency contract |
| 28 | Target membership Minh bị gỡ trước commit | Không cấp ownership khi điều kiện target đã vô hiệu |
| 29 | Hai request đồng thời chuyển D42 sang Minh/Hòa | Một transition có hiệu lực; event phản ánh winner, loser conflict |
| 30 | Audit insert lỗi sau khi UPDATE trong transaction | Rollback cả owner update, không có event/outbox nửa vời |
| 31 | Outbox insert lỗi | Rollback cả transaction, không chuyển owner |
| 32 | DB commit owner+audit rồi HTTP response mất | Retry idempotent, không sinh event owner-change thứ hai |
| 33 | Relay publish event rồi crash trước ack | Consumer dedupe theo eventId; không gửi thông báo/side effect trùng |
| 34 | Client phát lại request với cùng key nhưng newOwner khác | Reject conflict, không reuse kết quả cũ |
| 35 | Audit ghi `oldOwnerId` lấy từ body trong khi DB owner khác | Không đạt; phải lấy owner trước từ DB |
| 36 | Event `owner.changed` có `oldOwnerId=newOwnerId` | Không đạt; phải tách event no-op nếu cần |
| 37 | Actor được `document:update` nhưng không có quyền transfer | `DENY`; action riêng có permission riêng |
| 38 | Tenant admin North chuyển D43 do Hòa sở hữu không approval | `DENY` theo direct transfer policy |
| 39 | Support operator có ticket đã expired | Không dùng override; `DENY` |
| 40 | Pending transfer đã accept, nhưng D42 đổi owner trước finalization | Không commit từ snapshot cũ; revalidate |
| 41 | Transfer request bị cancel/expired | Không finalize và không phát committed audit |
| 42 | Worker nhận message `actorId=system`, `tenantId=South` tự khai | Không tin payload; nạp job record, verify workload/delegation |
| 43 | Data migration đổi owner 100 tài liệu | Audit từng object/version hoặc record truy nguyên tương đương + batch ID |
| 44 | User ít quyền gọi `ownership-history` D42 | Chỉ trả nếu được cấp quyền đọc lịch sử; tenant/object filter |
| 45 | User North đọc `owner-change` của South qua event ID | Không trả dữ liệu khác tenant, kể cả count/metadata |
| 46 | Tenant admin xóa/sửa audit của mình | Bị chặn, log/audit integrity được bảo vệ |
| 47 | Event payload chứa access token/invitation token | Không đạt; giảm tối đa dữ liệu nhạy cảm |
| 48 | Event được phát trước DB commit rồi transaction rollback | Không đạt; bắt buộc outbox sau commit |
| 49 | Đường GraphQL/gRPC đổi owner bỏ qua REST authorization | Không đạt; service-level PEP kiểm tra tương đương |
| 50 | Restore backup làm owner không khớp lịch sử | Reconciliation phát hiện bất nhất, lập quy trình điều tra/khôi phục |

**Chú ý về test 7 và 27–28:** Chính sách demo trong code xét `targetMembership.active` và thời hạn, nhưng để bắt **target account disabled** cần nạp thêm target account status khi yêu cầu nghiệp vụ. Khả năng chặn **revoke đúng lúc** phụ thuộc vào giao thức nhất quán và điểm hiệu lực quyền, không thể khẳng định từ test unit của PDP một mình.

### Kiểm thử theo từng tầng

1. **Unit PDP:** Kiểm tra owner, role, target, tenant, MFA, trạng thái, legal hold, action unknown, empty/null/invalid facts; không có `default allow`.
2. **Contract PIP/IdP:** Mismatch principal, role khác tenant, token hợp lệ nhưng grant stale, target membership đã revoke, MFA timestamp tương lai.
3. **Integration API/DB:** Thay `documentId`, `tenantId`, `oldOwnerId`, `actorId`, `newOwnerId`; assert **DB owner/version và audit/outbox**.
4. **Concurrency:** Hai transfer trên cùng object, CAS conflict, revoke giữa các bước, khóa owner, target disable, deadlock/retry và idempotency.
5. **Failure injection:** Audit storage lỗi, outbox lỗi, transaction rollback, network timeout sau commit, relay redelivery.
6. **Audit integrity/read:** Event gắn đúng tenant/object/version, không sửa/xóa, read-history phân quyền, privacy/retention, reconciliation.
7. **Đường đi thay thế:** REST, GraphQL, gRPC, worker, batch migration, scheduled job, support override và UI không được bypass policy chung.

**Đừng chỉ assert status code.** Một request trả `403` mà owner đã đổi là lỗi nghiêm trọng; request trả `200` nhưng audit thiếu cũng không đáp ứng yêu cầu. Cần khẳng định **before/after tại DB, committed audit, outbox, event visibility và các side effect**.

## 21. Kiểm thử tự động theo bất biến

Một bộ oracle độc lập với code authorization giúp tránh viết test dựa trên cùng logic lỗi của PDP:

```ts
// PSEUDOCODE unit test: fixtures/các hàm assert do test framework tạo.
const cases = [
  { actor: "lan", target: "minh", tenant: "North",
    expected: "PERMIT" },
  { actor: "hoa", target: "minh", tenant: "North",
    expected: "DENY" },   // Hoa không phải current owner D42.
  { actor: "lan", target: "binh", tenant: "North",
    expected: "DENY" },   // Bình chỉ ở South.
  { actor: "lan", target: "lan", tenant: "North",
    expected: "DENY" },   // Không phát owner_changed cho no-op.
] as const;

for (const c of cases) {
  const facts = buildTrustedOwnershipFixture({
    documentId: "D42",
    actorId: c.actor,
    newOwnerId: c.target,
    tenantId: c.tenant,
  });
  const result = authorizeOwnerTransfer(facts);
  assertEqual(result.effect, c.expected);
}
```

Mã trên là **minh họa test**, không chạy độc lập vì cần `buildTrustedOwnershipFixture` và `assertEqual`. Unit test tính `PERMIT/DENY` không thể chứng minh transaction thực hiện đúng; cần integration test đọc DB/audit.

### Property-based và metamorphic tests

- **Scope monotonicity:** Đổi `tenantId` của resource hoặc target thành tenant không khớp phải biến mọi `PERMIT` hợp lệ thành **không PERMIT**.
- **Owner dependency:** Nếu `doc.ownerId != subject.id` trong direct transfer, không `PERMIT`, bất kể role hoặc MFA.
- **No-op integrity:** Nếu `oldOwnerId == newOwnerId` thì không có committed `owner.changed`.
- **Atomicity:** Nếu audit/outbox insert bị lỗi, giá trị `doc.ownerId` sau transaction bằng giá trị trước.
- **Correct transition:** Khi commit thành công, audit `oldOwnerId` khớp owner trước, audit `newOwnerId` khớp owner sau, version sau tăng theo chính sách.
- **Uniqueness:** Với cùng document/version transition, không có hai committed audit owner-change hợp lệ khác nhau.
- **Fail closed:** Dữ kiện actor/membership/tenant/target/MFA không được xác minh hoặc PIP lỗi thì không tạo owner change.
- **Revocation:** Sau mốc thu hồi được hệ thống bảo đảm, không có committed transfer mới dựa vào grant đã bị thu hồi.

Fuzz ID parser, body extra fields, duplicate JSON keys, timestamp, role enum, request replay, concurrent owners, transaction failures và outbox redelivery. Không lấy requestId của client như bằng chứng quyền, dù nó hữu ích làm ID tương quan sau khi server xác minh/chuẩn hóa.

## 22. Bài tập vận dụng

Một nền tảng tài liệu quản lý tenant North và South. Tài liệu D42 thuộc North, do Lan sở hữu, `active`, `version=7`. Lan có role `editor@North`, MFA mới; Minh là member North active. Hòa sở hữu D43 thuộc North; Bình chỉ là member South. Hệ thống yêu cầu ghi audit khi owner đổi và cấm direct transfer xuyên tenant.

Hãy trả lời:

1. Lan gọi `POST /tenants/North/documents/D42/transfer-owner` với `newOwnerId=Minh`. Bản ghi audit tối thiểu cần ghi những gì? Lấy owner cũ từ đâu?
2. Lan gọi tương tự nhưng body chứa `oldOwnerId=Hòa`. Server có được dùng trường đó cho audit không?
3. Lan đổi `documentId=D43` nhưng vẫn có role editor North và MFA mới.
4. Lan chuyển owner sang Bình, người chỉ thuộc South.
5. DB update thành công, sau đó ghi audit thất bại. Có được trả 200 và ghi log bổ sung “khi tiện” không?
6. PDP `PERMIT`, nhưng trước commit D42 đã được chuyển sang Hòa ở phiên bản 8.
7. Client gửi lại request do mất response, hệ thống thấy D42 đã owner Minh.
8. Tenant admin muốn sửa audit cũ để xóa thông tin về lần chuyển sai.
9. Một worker migration thực hiện transfer 300 tài liệu bằng service account. Có thể chỉ log “300 rows updated” không?
10. User North có ID audit event của South, gọi API xem lịch sử; cần phản ứng gì?

**Đáp án tham khảo:**

| Câu | Cách xử lý | Lý do |
| --- | --- | --- |
| 1 | Kiểm tra `PERMIT`; ghi actor Lan, D42/North, owner Lan→Minh, action, policy version, requestId, version 7→8, outcome committed | Dùng old owner từ **DB đã khóa**, không từ body |
| 2 | Không; reject field thừa hoặc bỏ qua theo strict contract, tuyệt đối không tin làm bằng chứng | Client không được tự viết lịch sử |
| 3 | `DENY`, không đổi D43 hoặc tạo event changed | Role editor không thay quyền owner trên object |
| 4 | `DENY` | Membership target phải thuộc đúng tenant |
| 5 | **Không**; rollback owner và audit/outbox cùng transaction | Tránh thay owner không có audit bắt buộc |
| 6 | Conflict/recheck; không ghi event Lan→Minh cho snapshot cũ | Bảo vệ TOCTOU và version |
| 7 | Dùng idempotency record/fingerprint đã xác minh; không tạo owner_changed trùng | Retry sau commit khác với transfer mới |
| 8 | Không cho sửa/xóa event; nếu sai tạo correction event với thẩm quyền | Giữ append-only/integrity |
| 9 | Không đủ; cần audit truy nguyên mỗi object/version/owner change, liên kết batch ID | “300 rows” không cho biết ai→ai của từng tài nguyên |
| 10 | Từ chối truy cập trái tenant; không lộ actor/owner/metadata South | Audit history cũng cần tenant/object-level authorization |

## 23. Checklist thiết kế và bàn giao

- [ ] Có **action riêng** cho owner change, không dựa vào `document:update` hay role admin chung.
- [ ] Actor và MFA được **xác minh**; target và document nạp từ nguồn có thẩm quyền.
- [ ] Truy vấn và ghi đều ràng buộc `tenantId + resourceId`, đối chiếu owner hiện tại.
- [ ] Người nhận có membership/account phù hợp, đúng tenant, khác old owner.
- [ ] Workflow accepted/approved và override có rule, TTL, SoD nếu cần; không chép approval ID tự khai.
- [ ] PDP kiểm tra role/ACL, tenant, trạng thái, legal hold, action và context.
- [ ] Transaction có **row lock hoặc conditional update**, expected old owner và version.
- [ ] Event `owner_changed` có **old/new owner từ DB**, actor/action/policy, tenant, requestId, phiên bản và outcome.
- [ ] Audit committed và outbox ghi **cùng transaction**; insert lỗi thì rollback.
- [ ] Attempt DENY/FAILED được ghi riêng, không lẫn committed change.
- [ ] Retry/idempotency và worker redelivery không tạo event/side effect trùng.
- [ ] Query owner history có permission riêng, tenant/object filter và field projection.
- [ ] Audit append-only theo policy, quyền sửa/xóa tách biệt, có kiểm tra integrity và retention.
- [ ] Không log raw token, secret, nội dung tài liệu hoặc PII không cần.
- [ ] Có kiểm thử cross-tenant, BOLA/IDOR, self-escalation, revoke, TOCTOU, conflict, DB/audit/outbox failure.
- [ ] Có reconciliation giữa thay đổi thực tế, committed audit và outbox backlog.
- [ ] Tất cả entry points REST/GraphQL/gRPC/worker/migration dùng các ràng buộc tương đương.

## 24. Ghi nhớ

**Owner change audit phải phản ánh một thay đổi chủ sở hữu đã thực sự commit, không phải lời khai của client hoặc chỉ một quyết định `PERMIT`.** Để bảo vệ authorization, server phải xác thực **subject**, kiểm tra action chuyên biệt, tenant, đúng resource, **old owner hiện tại**, new owner hợp lệ và context. PEP/PDP áp RBAC, ABAC, quyền đối tượng và tenant; ghi theo điều kiện owner/version và tái xác minh theo hợp đồng quyền. **Old/new owner lấy từ dữ liệu có thẩm quyền**, event committed và outbox được lưu nguyên tử với owner update, còn attempt DENY/FAILED là các sự kiện khác. Bản ghi phải có khả năng truy nguyên, append-only theo chính sách, được bảo vệ khi đọc và kiểm chứng bằng **ma trận BOLA, cross-tenant, revoke, retry, TOCTOU, lỗi transaction và tamper detection**.
