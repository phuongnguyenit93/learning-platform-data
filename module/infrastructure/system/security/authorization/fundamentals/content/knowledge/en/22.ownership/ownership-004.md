# Ownership approval — Phê duyệt thay đổi quyền sở hữu an toàn

> **Chương:** Ownership  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Chủ đề:** Thiết kế quy trình **yêu cầu, phê duyệt, chấp nhận và hoàn tất chuyển quyền sở hữu** với kiểm soát theo chủ thể, hành động, tài nguyên và ngữ cảnh.

Một chủ tài liệu `u17` sắp rời dự án và muốn chuyển `doc42` cho `u18`. Nếu server cho phép bất kỳ user có quyền `document.update` gửi `{"ownerId":"u18"}`, thì việc thay tên tài liệu có thể trở thành con đường chuyển thẩm quyền quản lý, thậm chí tự cấp owner cho người gọi. Khi owner có quyền chia sẻ hoặc phân công người khác, hậu quả có thể vượt xa việc chỉnh một thuộc tính thông thường.

**Ownership approval** là kiểm soát việc **ai được đề xuất, ai được phê duyệt, ai được chấp nhận và khi nào quan hệ owner thực sự được thay**. Quy trình này thuộc authorization, không đơn thuần là kiểm tra người gọi đã đăng nhập. Trong hệ thống đa tenant, nó phải đi cùng RBAC/ABAC, object-level authorization, chính sách thay đổi quan hệ ReBAC, kiểm toán và enforcement ở server.

Bài học dùng một chính sách minh họa: **chủ hiện tại khởi tạo yêu cầu, reviewer độc lập phê duyệt, chủ mới chấp nhận**, rồi backend chuyển owner khi mọi điều kiện vẫn hợp lệ. Một sản phẩm khác có thể dùng quy trình hai bước hoặc nhiều reviewer; sự khác biệt phải được định nghĩa **tường minh** trong policy, không phát sinh do tình cờ viết code.

Sau bài học, người học có thể:

- Phân biệt owner, admin, reviewer, requester, recipient và service executor.
- Phân biệt **approval decision** với **ownership transfer đã commit**.
- Đặt permission và kiểm soát Separation of Duties cho từng action.
- Thiết kế state machine, expiration, cancellation, acceptance và ownership revision.
- Thực thi qua PEP/PDP/PIP/PAP, TypeScript và transaction SQL có guard.
- Xử lý consistency, cache, ReBAC relation store, race condition và break-glass.
- Kiểm thử tự phê duyệt, giả approval, vượt tenant, sai đối tượng và rollback.

## 1. Tại sao thay đổi owner là thao tác nhạy cảm?

Ownership có thể là một thuộc tính như `document.ownerId` hoặc một relation kiểu `document:doc42#owner@user:u17`. Tùy policy, owner có thể quản lý chia sẻ, yêu cầu chuyển chủ, sửa bản nháp hoặc nhận trách nhiệm pháp lý/nghiệp vụ.

**Không mặc định owner có mọi quyền.** Một owner có thể không được duyệt tài liệu của chính mình, export dữ liệu restricted, xóa thông tin thuộc diện retention hoặc đổi owner mà không có quy trình phê duyệt.

| Tác động khi đổi owner | Rủi ro | Biện pháp |
|---|---|---|
| Đổi quyền truy cập theo owner | Tự nâng đặc quyền | Permission transfer riêng và reviewer |
| Thay người chịu trách nhiệm | Chuyển cho người không đồng ý | Target acceptance |
| Ảnh hưởng ACL/ReBAC | Owner cũ/mới có quyền quản lý khác | Revision, consistency, invalidation |
| Ghi đè một owner hiện hành khác | Lost update/race | Transaction và optimistic concurrency |
| Bỏ tài nguyên không có owner | Orphan resource | Invariant và atomic replacement |
| Thay owner giữa các tenant | Cross-tenant escalation | Kiểm scope resource và target |
| Bỏ dấu vết quy trình | Không biết ai đã duyệt | Audit provenance và outcome |

**Dấu hiệu sai:** `ownerId` được cập nhật như `title`, `description` hoặc `timezone` bằng PATCH chung.

## 2. Phân biệt owner, requester, reviewer, recipient và executor

| Vai trò | Trách nhiệm | Không tự suy ra |
|---|---|---|
| **Current owner** | Chủ hiện tại của resource | Không tự được duyệt mọi transfer |
| **Requester / maker** | Người gửi đề nghị chuyển | Không tự có quyền approve |
| **Ownership reviewer / checker** | Đánh giá đề nghị theo policy | Không tự được đọc mọi dữ liệu của resource |
| **Recipient / target** | Chủ sở hữu dự kiến | Chưa là owner trước commit |
| **Tenant admin** | Quản lý thành viên tenant | Không mặc nhiên là ownership reviewer |
| **Executor service** | Thực thi transfer sau khi đủ điều kiện | Không tự có quyền tạo request hoặc thay policy |
| **Auditor** | Kiểm tra chuỗi phê duyệt | Không tự được thay owner |

Ví dụ reviewer chỉ cần xem metadata: tenant, loại tài nguyên, owner cũ, owner mới, classification, trạng thái, lý do và hiệu lực. Nếu không cần đọc nội dung tài liệu thì **không cấp permission đọc nội dung** chỉ để xét transfer.

## 3. Permission riêng cho từng action

Một registry hành động có thể chứa:

~~~text
document.ownership.requestTransfer
document.ownership.approveTransfer
document.ownership.rejectTransfer
document.ownership.acceptTransfer
document.ownership.cancelTransfer
document.ownership.executeTransfer
document.ownership.recover
document.ownership.viewAudit
~~~

Phân quyền theo hành động nghiệp vụ:

| Action | Chủ thể có thể được cấp | Kiểm tra bắt buộc |
|---|---|---|
| `requestTransfer` | Owner hiện hành | Đúng object/tenant, target đủ điều kiện |
| `approveTransfer` | Reviewer độc lập | Role, scope, SoD, MFA, trạng thái request |
| `rejectTransfer` | Reviewer đủ quyền | Đúng request chưa kết thúc |
| `acceptTransfer` | Chính target | Danh tính trùng target, request còn hiệu lực |
| `cancelTransfer` | Requester/current owner hoặc quản trị được cấp | Chưa hoàn tất |
| `executeTransfer` | Backend/worker | Có approval và acceptance hợp lệ, recheck trạng thái |
| `recover` | Break-glass actor riêng | Bằng chứng ngoại lệ, kiểm soát độc lập |

**Có permission `document.updateContent` không đồng nghĩa có `requestTransfer`.** Có quyền approve không đồng nghĩa có quyền execute hoặc thay requester/target.

Action mới phải **DENY mặc định**; tránh wildcard `document.manage` tự cấp thêm thao tác ownership rủi ro cao khi phần mềm phát triển.

## 4. Tình huống xuyên suốt: hai tenant

Dữ liệu giả định:

~~~text
Tenant t1:
  u17: owner doc42, active
  u18: member được đề xuất nhận doc42, active
  u19: ownership_reviewer, active
  u20: editor, active
  u21: tenant_admin, active

Tenant t2:
  u19: viewer
  u30: owner doc44

Documents:
  doc42: tenant=t1, owner=u17, active, unlocked,
         ownershipVersion=8
  doc43: tenant=t1, owner=u20, archived, locked,
         ownershipVersion=4
  doc44: tenant=t2, owner=u30, active, unlocked,
         ownershipVersion=2

Transfer tr42:
  documentId=doc42, tenantId=t1
  fromOwnerId=u17, toOwnerId=u18, requesterId=u17
  state=PENDING, targetAcceptedBy=null
  expectedOwnershipVersion=8
  expiresAt=2026-12-05T00:00:00Z
~~~

Chính sách học tập:

1. Owner hiện hành được tạo transfer nếu tài liệu active, unlocked.
2. Target phải có membership active **cùng tenant**.
3. Reviewer có role `ownership_reviewer` ở tenant đó, độc lập với requester, old owner và target.
4. Reviewer phải đạt MFA freshness theo policy; không dùng timestamp client.
5. Target tự chấp nhận bằng danh tính đã xác thực.
6. Chỉ khi approval + acceptance còn hiệu lực và resource chưa đổi mới finalize.
7. `tenant_admin` không tự là reviewer; cross-tenant transfer dùng action riêng.
8. Request chờ xử lý không tạo owner hoặc permission mới.

### Ma trận quyết định

| Yêu cầu | Kết quả | Vì sao |
|---|---|---|
| u17 tạo tr42 chuyển doc42 cho u18 | PENDING hợp lệ | Chủ hiện tại, target t1 |
| u18 tạo transfer doc42 thay u17 | DENY | Chưa phải owner |
| u17 duyệt chính tr42 | DENY | Không độc lập |
| u19 t1 duyệt tr42, MFA mới | Có thể PERMIT | Reviewer đúng scope |
| u20 duyệt tr42 | DENY | Editor không là reviewer |
| u21 tenant admin duyệt tr42 | DENY | Không có permission reviewer |
| u19 reviewer t1 duyệt transfer doc44 t2 | DENY | Tại t2 chỉ là viewer |
| u18 chấp nhận tr42 | Có thể PERMIT | Đúng recipient |
| u20 chấp nhận thay u18 | DENY | Không phải target |
| Reviewer approve nhưng recipient chưa accept | Chưa đổi owner | Thiếu acceptance |
| Recipient accept nhưng reviewer chưa approve | Chưa đổi owner | Thiếu approval |
| tr42 đã approved nhưng doc42 đổi owner/version | Không finalize | Dữ kiện stale |
| tr42 đã hết hạn | Không finalize | Hết thời hạn |
| u17 chuyển doc42 sang u30 thuộc t2 | DENY | Target không thuộc tenant t1 |
| Tạo transfer trên doc43 archived/locked | DENY theo policy thường | Resource không đủ điều kiện |

## 5. Ownership state khác approval state

Không được dùng `state=APPROVED` làm bằng chứng owner đã đổi.

~~~mermaid
flowchart TD
    A[Request PENDING] --> B[Reviewer approval]
    A --> C[Target acceptance]
    B --> D[APPROVED]
    C --> E[Đã ghi nhận acceptance]
    D --> F{Đã accept và hiện trạng còn hợp lệ?}
    E --> F
    F -- Chưa --> G[Giữ owner cũ]
    F -- Có --> H[Transaction đổi owner]
    H --> I[COMPLETED]
    A --> J[REJECTED CANCELLED EXPIRED]
    D --> J
~~~

Target có thể accept trước hoặc sau approval; acceptance là **thông tin tách biệt**, không phải state owner. Những transition cần tuân hợp đồng:

| Transfer state | Owner thật | Được làm gì? |
|---|---|---|
| `PENDING` | Old owner | Review, accept, cancel theo quyền |
| `APPROVED` | Old owner | Chờ điều kiện finalize |
| `REJECTED` | Old owner | Không execute |
| `CANCELLED` | Old owner | Không execute |
| `EXPIRED` | Old owner | Không execute |
| `COMPLETED` | New owner | Quan hệ owner đã đổi |

**Invariant:** Chỉ state `COMPLETED` sau commit mới đại diện cho việc thay quyền sở hữu. Không viết logic kiểu “nếu có transfer pending thì toOwner là owner”.

## 6. Approval phải gắn với đúng đề nghị

Một approval hợp lệ cần gắn với **request cụ thể**, không phải một chữ ký chung “cho phép chuyển owner”.

~~~text
transferRequestId
resourceType, resourceId, tenantId
fromOwnerId, toOwnerId
requesterId
reviewerId
policyVersion
ownershipVersionAtRequest
approvalTimestamp
approvalExpiry
reason hoặc evidence
~~~

Nếu sau khi reviewer duyệt mà target đổi từ `u18` thành `u20`, approval trước đó **không được tái dùng**. Với thay đổi những trường trọng yếu, thường nên hủy request cũ và yêu cầu tạo lại, không cho PATCH làm thay target trên một request approved.

**Transfer ID cũng là một object cần kiểm quyền.** Reviewer có role đúng tenant nhưng không có quyền với một request ở project khác có thể vẫn phải DENY nếu policy giới hạn reviewer theo project hoặc classification.

## 7. Separation of Duties: maker–checker

Với chính sách ba bên minh họa:

~~~text
reviewerId != requesterId
reviewerId != fromOwnerId
reviewerId != toOwnerId
~~~

Chính sách có thể kiểm:

- Reviewer không được là người tạo đề nghị.
- Reviewer không được là current owner hoặc proposed owner.
- Reviewer có quyền duyệt trong đúng tenant/project.
- Nếu quy định cần hai reviewers, các approval phải đến từ **hai danh tính độc lập**.
- Reviewer role phải còn hiệu lực tại thời điểm áp policy yêu cầu.
- Không được tự cấp role reviewer để tự duyệt qua một API changeRole thiếu bảo vệ.

**Static SoD** cấm role xung đột ngay khi gán. **Dynamic SoD** cho phép user có nhiều vai trò nhưng không được tự duyệt **request cụ thể** liên quan đến mình. Chỉ so user ID không tự bảo đảm hai tài khoản thuộc hai người thực; yêu cầu đó cần quản trị danh tính bổ sung nếu có.

## 8. Target acceptance là bằng chứng từ chủ mới

Đề nghị chuyển quyền không nên ghi:

~~~json
{
  "targetAcceptedBy": "u18",
  "targetAccepted": true,
  "approvedBy": "u19"
}
~~~

chỉ vì client gửi. Backend phải tự xác minh target:

~~~text
actor.id từ authentication = transfer.toOwnerId
AND target có membership active tại transfer.tenantId
AND transfer chưa cancelled/rejected/expired/completed
AND resource và target không bị thay
=> ghi targetAcceptedBy = actor.id
~~~

Nếu có email invitation, link chấp nhận phải gắn đúng identity/resource/expiry; một link bị chuyển tiếp **không tự chứng minh** người bấm là recipient được chỉ định.

Acceptance giúp tránh đẩy trách nhiệm sang tài khoản không biết hoặc không thể nhận quyền. Nhưng **target accept chưa phải reviewer approve** và cũng chưa tự làm owner đổi.

## 9. Tenant isolation và target eligibility

Một document thuộc `t1` chỉ có thể được chuyển cho người trong t1 theo policy mẫu. Server phải kiểm:

- Tenant thực của document, không tin tenant string ở URL.
- Membership của old owner, requester, reviewer, target theo policy.
- Target đang active/không bị đình chỉ, đủ điều kiện sở hữu.
- Giới hạn project/classification/SoD/quota nếu có.
- Permission reviewer đúng scope.
- Không lấy permission `reviewer@t1` để duyệt object `t2`.

**Không giải quyết cross-tenant bằng cách sửa `document.tenantId` cho khớp target.** Chuyển dữ liệu qua tenant là một thao tác khác, cần chính sách migration/approval và bảo vệ các ACL, dữ liệu, audit tương ứng.

Nếu target còn ở trạng thái lời mời `pending`, hệ thống cần quy định rõ khi nào đủ điều kiện nhận owner; không mặc định một địa chỉ email có thật là membership active.

## 10. RBAC, ABAC, ReBAC và object-level cùng tham gia

| Cơ chế | Ví dụ |
|---|---|
| RBAC | `ownership_reviewer@t1` được phép approve |
| ABAC | Document active/unlocked, request còn hạn |
| ReBAC | `document:doc42#owner@user:u17` |
| Object-level | Transfer `tr42` đúng doc42 và reviewer scope |
| Tenant | Reviewer/target nằm trong tenant tài liệu |
| Context | MFA còn mới, policy version, ownership revision |
| SoD | Reviewer khác maker/oldOwner/target |
| Deny by default | Không đủ bằng chứng -> không thực thi |

Owner có thể được tính từ graph, nhưng **quyền thay owner relation** vẫn là permission riêng. Không cho gửi tuple `document#owner@user:u18` qua một endpoint chia sẻ viewer thông thường.

## 11. Kiến trúc PEP – PDP – PIP – PAP

~~~mermaid
flowchart TD
    A[Requester gửi đề nghị] --> B[PEP xác thực actor và action]
    B --> C[PIP tải current owner tenant target]
    D[PAP cung cấp policy/version] --> E[PDP kiểm requestTransfer]
    C --> E
    E --> F{PERMIT?}
    F -- Không --> G[Chặn]
    F -- Có --> H[Tạo PENDING transfer]
    H --> I[Reviewer và target dùng API riêng]
    I --> J[PDP kiểm approve/accept]
    J --> K{Đủ điều kiện finalize?}
    K -- Không --> L[Chờ hoặc từ chối]
    K -- Có --> M[Transaction đổi owner]
    M --> N[Audit revision cache/outbox]
    G --> N
    L --> N
~~~

- **PEP:** Chặn trước side effect ở API/service/worker.
- **PDP:** Quyết định quyền cho từng action riêng.
- **PIP:** Lấy owner, membership, resource state, transfer, MFA, approval.
- **PAP:** Quản lý policy, MFA freshness, reviewer scopes, thời hạn và version.
- **Data layer:** Kiểm lại điều kiện tại commit, transaction và constraints.
- **Audit/consistency:** Theo dõi quyết định và phân phối quyền mới.

Phân tách các trách nhiệm không bắt buộc phải thành microservices, nhưng không được có endpoint phụ có khả năng đổi owner mà bỏ qua policy.

## 12. TypeScript: mô hình dữ kiện đáng tin

~~~ts
type TenantRole =
  | "member" | "editor" | "ownership_reviewer" | "tenant_admin";

type Subject = {
  id: string;
  suspended: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: TenantRole;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "active" | "archived";
  locked: boolean;
  ownershipVersion: number;
};

type TransferState =
  | "PENDING" | "APPROVED" | "REJECTED"
  | "CANCELLED" | "EXPIRED" | "COMPLETED";

type Transfer = {
  id: string;
  documentId: string;
  tenantId: string;
  fromOwnerId: string;
  toOwnerId: string;
  requesterId: string;
  state: TransferState;
  targetAcceptedBy: string | null;
  reviewerId: string | null;
  expiresAtMs: number;
  expectedOwnershipVersion: number;
  policyVersion: string;
};

type ReviewContext = {
  requestedTenantId: string;
  reviewerMembership: Membership | null;
  targetMembership: Membership | null;
  nowMs: number;
  mfaVerifiedAtMs: number | null;
};

type Decision = {
  effect: "PERMIT" | "DENY" | "STEP_UP_REQUIRED";
  reasonCode: string;
};

const permit = (code: string): Decision =>
  ({ effect: "PERMIT", reasonCode: code });
const deny = (code: string): Decision =>
  ({ effect: "DENY", reasonCode: code });
const stepUp = (code: string): Decision =>
  ({ effect: "STEP_UP_REQUIRED", reasonCode: code });
~~~

**Nguồn thẩm quyền:** Subject từ hệ thống xác thực; role, document và transfer từ DB/PIP; MFA timestamp từ authentication service; now từ server; policyVersion từ PAP. Không nhận các field này làm bằng chứng từ body.

## 13. TypeScript: chính sách approve transfer

~~~ts
const MFA_MAX_AGE_MS = 5 * 60_000;

function recentMfa(
  verifiedAt: number | null,
  nowMs: number
): boolean {
  return verifiedAt !== null &&
    Number.isFinite(verifiedAt) &&
    Number.isFinite(nowMs) &&
    verifiedAt <= nowMs &&
    nowMs - verifiedAt <= MFA_MAX_AGE_MS;
}

function decideApproveTransfer(
  reviewer: Subject,
  document: Document,
  transfer: Transfer,
  context: ReviewContext
): Decision {
  if (reviewer.suspended) return deny("ACCOUNT_SUSPENDED");

  const reviewerRole = context.reviewerMembership;
  if (!reviewerRole?.active ||
      reviewerRole.userId !== reviewer.id ||
      reviewerRole.role !== "ownership_reviewer") {
    return deny("REVIEWER_PERMISSION_REQUIRED");
  }
  if (
    reviewerRole.tenantId !== context.requestedTenantId ||
    document.tenantId !== context.requestedTenantId ||
    transfer.tenantId !== context.requestedTenantId ||
    transfer.documentId !== document.id
  ) return deny("TENANT_OR_RESOURCE_MISMATCH");

  if (transfer.state !== "PENDING") {
    return deny("NOT_PENDING");
  }
  if (!Number.isFinite(context.nowMs) ||
      !Number.isFinite(transfer.expiresAtMs) ||
      context.nowMs >= transfer.expiresAtMs) {
    return deny("TRANSFER_EXPIRED");
  }
  if (
    document.status !== "active" || document.locked ||
    document.ownerId !== transfer.fromOwnerId ||
    document.ownershipVersion !==
      transfer.expectedOwnershipVersion
  ) return deny("OWNER_OR_STATE_CHANGED");

  if (transfer.fromOwnerId === transfer.toOwnerId) {
    return deny("NO_OP_TRANSFER");
  }
  if (
    reviewer.id === transfer.requesterId ||
    reviewer.id === transfer.fromOwnerId ||
    reviewer.id === transfer.toOwnerId
  ) return deny("REVIEWER_NOT_INDEPENDENT");

  const target = context.targetMembership;
  if (!target?.active ||
      target.userId !== transfer.toOwnerId ||
      target.tenantId !== document.tenantId) {
    return deny("TARGET_NOT_ELIGIBLE");
  }
  if (!recentMfa(
    context.mfaVerifiedAtMs, context.nowMs
  )) return stepUp("RECENT_MFA_REQUIRED");

  return permit("INDEPENDENT_APPROVAL_ALLOWED");
}
~~~

Các lớp bảo vệ:

1. Reviewer có role đúng tenant, không lấy role tại tenant khác.
2. Transfer gắn **đúng document thực**.
3. Không approve request đã bị hủy, từ chối, hoàn tất hoặc hết hạn.
4. Owner/status/ownershipVersion chưa thay đổi từ lúc request.
5. Reviewer không trùng requester, from owner hoặc target.
6. Target vẫn đủ điều kiện nhận quyền.
7. MFA phải đủ mới; `STEP_UP_REQUIRED` không cho thay trạng thái.
8. Không có nhánh mặc định cấp quyền.

**Giới hạn ví dụ:** Chưa có reviewer assignment theo project hoặc nhiều cấp approval; nếu sản phẩm có các yêu cầu này, thêm vào policy. Hàm chỉ đánh giá; DB cần guard tại lúc ghi.

## 14. Unit test cho reviewer policy

~~~ts
const now = 1_800_000_000_000;
const reviewer: Subject = {
  id: "u19", suspended: false
};
const doc: Document = {
  id: "doc42", tenantId: "t1", ownerId: "u17",
  status: "active", locked: false, ownershipVersion: 8
};
const transfer: Transfer = {
  id: "tr42", documentId: "doc42", tenantId: "t1",
  fromOwnerId: "u17", toOwnerId: "u18",
  requesterId: "u17", state: "PENDING",
  targetAcceptedBy: null, reviewerId: null,
  expectedOwnershipVersion: 8,
  expiresAtMs: now + 3_600_000,
  policyVersion: "ownership-v3"
};
const ctx: ReviewContext = {
  requestedTenantId: "t1",
  reviewerMembership: {
    userId: "u19", tenantId: "t1",
    role: "ownership_reviewer", active: true
  },
  targetMembership: {
    userId: "u18", tenantId: "t1",
    role: "member", active: true
  },
  nowMs: now,
  mfaVerifiedAtMs: now - 60_000
};

expect(decideApproveTransfer(
  reviewer, doc, transfer, ctx
).effect).toBe("PERMIT");

expect(decideApproveTransfer(
  reviewer, { ...doc, ownershipVersion: 9 },
  transfer, ctx
).effect).toBe("DENY");

expect(decideApproveTransfer(
  reviewer, doc,
  { ...transfer, requesterId: "u19" }, ctx
).effect).toBe("DENY");

expect(decideApproveTransfer(
  reviewer, doc, transfer,
  { ...ctx, mfaVerifiedAtMs: now - 10 * 60_000 }
).effect).toBe("STEP_UP_REQUIRED");

expect(decideApproveTransfer(
  reviewer, doc, transfer,
  { ...ctx, requestedTenantId: "t2" }
).effect).toBe("DENY");
~~~

Unit test **không chứng minh API thật gọi PDP**, hoặc DB không ghi trước lúc check. Phải có integration tests và concurrency tests.

## 15. Chính sách hoàn tất transfer sau approval

Owner chỉ được cập nhật khi **đủ approval, acceptance và các dữ kiện hiện hành**.

~~~ts
function decideFinalizeTransfer(
  document: Document,
  transfer: Transfer,
  targetMembership: Membership | null,
  nowMs: number
): Decision {
  if (transfer.state !== "APPROVED") {
    return deny("NOT_APPROVED");
  }
  if (transfer.targetAcceptedBy !== transfer.toOwnerId) {
    return deny("TARGET_ACCEPTANCE_REQUIRED");
  }
  if (!Number.isFinite(nowMs) ||
      nowMs >= transfer.expiresAtMs) {
    return deny("TRANSFER_EXPIRED");
  }
  if (
    document.id !== transfer.documentId ||
    document.tenantId !== transfer.tenantId ||
    document.ownerId !== transfer.fromOwnerId ||
    document.ownershipVersion !==
      transfer.expectedOwnershipVersion ||
    document.status !== "active" ||
    document.locked
  ) return deny("DOCUMENT_CHANGED");
  if (!targetMembership?.active ||
      targetMembership.userId !== transfer.toOwnerId ||
      targetMembership.tenantId !== document.tenantId) {
    return deny("TARGET_NOT_ELIGIBLE");
  }

  return permit("READY_TO_COMMIT");
}
~~~

**Hạn chế:** Đây mới là kiểm tra điều kiện nghiệp vụ. Backend cần xác minh **approval provenance** (reviewer nào, quyền có hợp lệ, policy version, việc approval đã bị hủy hay không), nguồn acceptance, service executor và tất cả điều kiện khác ngay khi thực thi.

Một object JSON có `state="APPROVED"` do client tạo **không phải approval hợp lệ**.

## 16. API workflow phải tách hành động

| Endpoint minh họa | Action | Trường body có thể nhận |
|---|---|---|
| `POST /documents/:id/ownership-transfers` | requestTransfer | targetUserId, reason |
| `POST /ownership-transfers/:id/approve` | approveTransfer | reviewNote |
| `POST /ownership-transfers/:id/reject` | rejectTransfer | reason |
| `POST /ownership-transfers/:id/accept` | acceptTransfer | confirmation |
| `POST /ownership-transfers/:id/cancel` | cancelTransfer | reason |
| Internal finalize service | executeTransfer | Transfer ID có provenance |

Ví dụ PEP:

~~~ts
async function approveTransferEndpoint(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const transferId = parseTransferId(request.params.transferId);
  if (!transferId) return http(400);

  const { transfer, document, reviewerMembership,
    targetMembership } = await loadTrustedTransferContext({
    transferId, actorId: actor.id
  });
  if (!transfer || !document) return http(404);

  const context = await trustedReviewContext(
    request, transfer.tenantId,
    reviewerMembership, targetMembership
  );
  const result = decideApproveTransfer(
    actor, document, transfer, context
  );
  await auditDecision(actor, transfer, result);

  if (result.effect === "STEP_UP_REQUIRED") {
    return startMfaChallenge(actor, transferId);
  }
  if (result.effect !== "PERMIT") return http(403);

  const outcome = await ownershipTransfers.approveWithGuard({
    reviewerId: actor.id,
    transferId,
    expectedOwnershipVersion:
      transfer.expectedOwnershipVersion
  });

  return outcome.applied ? http(204) : http(409);
}
~~~

Đây là **pseudocode**, không phải API thư viện sẵn có. `approveWithGuard` phải kiểm lại những điều kiện liên quan ở database/transaction. Không nên dùng quyết định PERMIT đã tính trước như giấy phép vĩnh viễn.

Đối với `acceptTransfer`, actor xác thực **bắt buộc trùng `toOwnerId`**. Đối với finalize, service identity phải được cấp quyền đúng action và scope, không dùng queue message của client như bằng chứng.

## 17. Field-level authorization: không cho body tự đặt trạng thái

Một endpoint không an toàn:

~~~ts
// SAI: client chọn state, reviewer, owner tùy ý.
await transferRepository.update(transferId, request.body);
~~~

Một payload tấn công:

~~~json
{
  "state": "COMPLETED",
  "reviewerId": "u19",
  "targetAcceptedBy": "u18",
  "toOwnerId": "attacker",
  "expectedOwnershipVersion": 99
}
~~~

Server phải quản lý:

- `requesterId` từ chủ thể tạo request.
- `fromOwnerId` từ document thật.
- `reviewerId` từ reviewer xác thực đủ quyền.
- `targetAcceptedBy` từ recipient xác thực.
- `approvedAt` và `completedAt` từ server clock.
- `state` từ state machine.
- `expectedOwnershipVersion` từ tài nguyên.
- `policyVersion` từ PAP/registry.

Action yêu cầu transfer có thể chỉ nhận `targetUserId` và `reason`. Không được dùng PATCH tài liệu để thay `ownerId` hoặc JSON Patch tới `/ownership/ownerId`, kể cả khi actor có permission cập nhật tiêu đề.

## 18. SQL: bảng transfer và ràng buộc cơ sở

Ví dụ PostgreSQL:

~~~sql
CREATE TABLE ownership_transfer_requests (
  id                         text PRIMARY KEY,
  tenant_id                  text NOT NULL,
  document_id                text NOT NULL,
  from_owner_id              text NOT NULL,
  to_owner_id                text NOT NULL,
  requester_id               text NOT NULL,
  state                      text NOT NULL
    CHECK (state IN (
      'PENDING', 'APPROVED', 'REJECTED',
      'CANCELLED', 'EXPIRED', 'COMPLETED'
    )),
  reviewer_id                text NULL,
  target_accepted_by         text NULL,
  expected_ownership_version bigint NOT NULL,
  policy_version             text NOT NULL,
  expires_at                 timestamptz NOT NULL,
  approved_at                timestamptz NULL,
  completed_at               timestamptz NULL,
  created_at                 timestamptz NOT NULL DEFAULT now(),
  CHECK (from_owner_id <> to_owner_id),
  CHECK (
    target_accepted_by IS NULL OR
    target_accepted_by = to_owner_id
  ),
  CHECK (
    reviewer_id IS NULL OR (
      reviewer_id <> requester_id AND
      reviewer_id <> from_owner_id AND
      reviewer_id <> to_owner_id
    )
  )
);

-- Chính sách ví dụ: một transfer đang mở trên một document.
CREATE UNIQUE INDEX ux_active_ownership_transfer
ON ownership_transfer_requests(tenant_id, document_id)
WHERE state IN ('PENDING', 'APPROVED');
~~~

**Lược đồ minh họa**, chưa có đầy đủ FK/composite keys, constraint về resource tenant, index, audit append-only và policy multi-approval. Kiểm `reviewer_id <> requester_id` trong DB hữu ích nhưng **không thay** việc xác thực reviewer và MFA.

Lưu ý: request quá hạn có `state=PENDING` vẫn nằm trong unique index. Workflow phải đánh dấu `EXPIRED` có thẩm quyền để cho phép tạo request mới; không dựa vào predicate thời gian biến động trong partial index.

## 19. SQL: guarded approval

Một statement minh họa kiểm state, old owner, reviewer và target ngay khi ghi:

~~~sql
-- $1 = transferId
-- $2 = reviewerId từ authentication
-- $3 = tenantId từ trusted context
UPDATE ownership_transfer_requests AS tr
SET state = 'APPROVED',
    reviewer_id = $2,
    approved_at = CURRENT_TIMESTAMP
FROM documents AS d
WHERE tr.id = $1
  AND tr.tenant_id = $3
  AND tr.state = 'PENDING'
  AND tr.expires_at > CURRENT_TIMESTAMP
  AND tr.requester_id <> $2
  AND tr.from_owner_id <> $2
  AND tr.to_owner_id <> $2
  AND d.id = tr.document_id
  AND d.tenant_id = tr.tenant_id
  AND d.owner_id = tr.from_owner_id
  AND d.ownership_version =
    tr.expected_ownership_version
  AND d.status = 'active'
  AND d.locked = FALSE
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.user_id = $2
      AND m.tenant_id = tr.tenant_id
      AND m.role = 'ownership_reviewer'
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS target
    WHERE target.user_id = tr.to_owner_id
      AND target.tenant_id = tr.tenant_id
      AND target.active = TRUE
  )
RETURNING tr.id, tr.state;
~~~

Nếu `RETURNING` không trả hàng, **không được thông báo approval đã thành công**.

Query chưa tự kiểm MFA hoặc policy reviewer-scope theo project, và một `EXISTS` trong isolation không phù hợp chưa bảo đảm chống mọi race khi membership bị thay đồng thời. Cần **transaction/locking và kiểm chính sách** đáp ứng mức bảo đảm của sản phẩm.

## 20. SQL: đổi owner nguyên tử khi finalize

Thao tác hoàn tất phải đổi owner **cùng transaction** với đánh dấu transfer completed:

~~~sql
BEGIN;

-- 1. Khóa request và document.
SELECT tr.id, tr.state, tr.from_owner_id,
       tr.to_owner_id, tr.target_accepted_by,
       tr.reviewer_id, tr.expires_at,
       tr.expected_ownership_version,
       d.owner_id, d.ownership_version
FROM ownership_transfer_requests AS tr
JOIN documents AS d
  ON d.id = tr.document_id
 AND d.tenant_id = tr.tenant_id
WHERE tr.id = $1
FOR UPDATE OF tr, d;

-- 2. Service kiểm đủ approval provenance, policy,
--    target eligibility và session/context; nếu sai ROLLBACK.

-- 3. Có guard trên state/acceptance/old owner/version.
UPDATE documents AS d
SET owner_id = tr.to_owner_id,
    ownership_version = d.ownership_version + 1
FROM ownership_transfer_requests AS tr
WHERE tr.id = $1
  AND tr.document_id = d.id
  AND tr.tenant_id = d.tenant_id
  AND tr.state = 'APPROVED'
  AND tr.target_accepted_by = tr.to_owner_id
  AND tr.reviewer_id IS NOT NULL
  AND tr.expires_at > CURRENT_TIMESTAMP
  AND d.owner_id = tr.from_owner_id
  AND d.ownership_version =
    tr.expected_ownership_version
  AND d.status = 'active'
  AND d.locked = FALSE
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS target
    WHERE target.user_id = tr.to_owner_id
      AND target.tenant_id = tr.tenant_id
      AND target.active = TRUE
  )
RETURNING d.id, d.owner_id, d.ownership_version;

-- Nếu lệnh trước không trả đúng 1 hàng -> ROLLBACK.

UPDATE ownership_transfer_requests
SET state = 'COMPLETED',
    completed_at = CURRENT_TIMESTAMP
WHERE id = $1 AND state = 'APPROVED'
RETURNING id;

-- Nếu lệnh thứ hai không trả đúng 1 hàng -> ROLLBACK.
-- Ghi audit/outbox trong cùng transaction rồi COMMIT.

COMMIT;
~~~

**Đây là quy trình minh họa**, không phải script chạy nguyên văn không cần service điều khiển transaction giữa các câu lệnh. `reviewer_id IS NOT NULL` không tự chứng minh reviewer đã được phê duyệt đúng; cần kiểm provenance và chính sách tại bước 2.

Invariants:

- Không có trạng thái document đổi owner nhưng transfer vẫn `APPROVED` sau commit thất bại.
- Không có `COMPLETED` nếu document chưa đổi owner.
- Không bỏ owner cũ trước khi owner mới được thiết lập.
- Có kiểm old owner và version, chống ghi đè transfer mới.
- Revision tăng đúng một lần khi đổi thành công.
- Retry cùng transfer không cập nhật lần hai.

Nếu sản phẩm hỗ trợ **nhiều owner**, bất biến cần điều chỉnh, không máy móc áp “đúng một owner”.

## 21. TOCTOU và transfer trở nên lỗi thời

Một race:

~~~text
09:00 tr42 tạo khi owner=u17, ownershipVersion=8
09:05 reviewer phê duyệt
09:06 một luồng khác chuyển doc42 sang u20, version=9
09:07 worker tr42 chạy, cố đặt owner=u18
~~~

Nếu không kiểm version và fromOwnerId, worker sẽ **ghi đè owner hiện tại** bằng approval cho trạng thái cũ. Cần:

- Gắn transfer với oldOwner và ownershipVersion.
- Recheck resource/tenant/membership ở approve và finalize.
- Lock hoặc optimistic concurrency ở DB.
- Invalid/stale request không được tự đổi fromOwner/target.
- Định nghĩa conflict outcome và quy trình tạo lại request.
- Không cache quyết định PERMIT cho phép chuyển owner quá lâu.

### Reviewer bị thu hồi quyền sau approval

Hai chính sách có thể hợp lệ tùy nghiệp vụ:

1. **Approval hợp lệ tại thời điểm commit:** Approval đã ký/ghi nhận giữ hiệu lực nếu chưa bị hủy, trong phạm vi/version/hạn đã định.
2. **Approval phải còn hiệu lực khi finalize:** Backend tái kiểm reviewer membership/role trước commit.

Hãy **chọn tường minh một trong hai**, có audit và test. Không để hành vi tình cờ phụ thuộc TTL cache.

## 22. ReBAC relation store và dual-write

Có hệ thống lưu owner bằng tuple:

~~~text
document:doc42#owner@user:u17
~~~

trong graph service, còn transfer workflow nằm ở PostgreSQL. Nếu đổi DB state rồi gọi graph API, **hai nơi có thể bất đồng**:

~~~text
1. PostgreSQL: transfer.state=COMPLETED
2. Graph: old owner u17 vẫn tồn tại
3. Graph: new owner u18 chưa được tạo
~~~

Một transaction PostgreSQL **không bao phủ graph service ngoài DB**.

Giải pháp có thể là:

- Một **authoritative owner store**; graph là dữ liệu dẫn xuất.
- Relation service làm nguồn owner với batch/conditional mutation/revision theo khả năng engine.
- Saga có trạng thái `FINALIZING`, retry/idempotency và reconciler.
- Transactional outbox để đồng bộ graph, trong khi PEP kiểm consistency trước action nhạy cảm.
- Chặn tạm thời các mutation khi ownership state bất nhất thay vì fail-open.

Với ReBAC dạng tuple, `remove(oldOwner)` và `add(newOwner)` phải theo cơ chế nguyên tử hoặc một workflow bảo vệ tương đương; không mặc định gọi hai API tuần tự là một giao dịch.

## 23. Cache, consistency và thu hồi quyền owner cũ

Sau transfer, owner cũ có thể vẫn giữ `ALLOW` cũ trong cache:

~~~text
cache(u17, document.share, doc42) = PERMIT
doc42.ownerId đổi thành u18
u17 gọi share qua quyết định cache cũ
~~~

Các biện pháp:

- Invalidate cached authorization decisions liên quan owner/resource.
- Dùng ownership revision và policyVersion trong consistency context.
- Với hành động quản lý quyền, kiểm lại owner ở backend ngay trước write.
- Không tin claim `isOwner=true` được nhúng vào token tồn tại lâu.
- Nếu graph/replica lag, buộc đọc snapshot đáp ứng yêu cầu bảo mật.
- Quản lý grant đã cấp, signed URL và job cũ riêng, không coi transfer tự thu hồi tất cả.

**Mất owner không đồng nghĩa mất mọi quyền:** u17 vẫn có thể là project viewer/editor theo đường cấp quyền khác. Nếu policy muốn thu hồi **toàn bộ** quyền cũ, phải kiểm mọi grant path có liên quan và thực hiện đúng các action được cấp.

Một consistency token/revision có thể hỗ trợ read-after-write, nhưng **không phải permission** và không bảo đảm an toàn nếu PEP không sử dụng đúng semantics của engine.

## 24. Expiration, cancellation, rejection và retry

Transfer có `expiresAt` là điều kiện của PDP/executor:

~~~text
tr42.state = PENDING
tr42.expiresAt = 2026-12-05T00:00:00Z
~~~

Nếu đã quá hạn nhưng cleanup chưa chuyển state thành `EXPIRED`, **không được finalize**. Không lấy việc background job dọn dữ liệu như lớp kiểm quyền duy nhất.

Các trạng thái cuối:

- **REJECTED:** Reviewer từ chối, không được dùng lại approval.
- **CANCELLED:** Requester/actor được phép hủy trước completion.
- **EXPIRED:** Hết hạn, không được tiếp tục approve/accept/finalize.
- **COMPLETED:** Owner đã đổi theo commit; retry không được đổi lần nữa.

Idempotency key có thể giúp tạo request không trùng và xử lý retry đúng operation, nhưng idempotency **không thay authorization**. Nếu một request đã hoàn tất, retry không được tăng version hoặc tái chuyển.

## 25. Break-glass khi owner không còn hoạt động

Owner có thể bị đình chỉ hoặc rời tổ chức trước khi đề xuất transfer. Cần luồng **ownership recovery** riêng, không mở một lỗ hổng cho admin tự sửa `ownerId`.

Chính sách break-glass có thể yêu cầu:

1. Permission `document.ownership.recover` rất hạn chế.
2. Ticket/incident ID và lý do khẩn cấp rõ ràng.
3. Hai reviewer độc lập hoặc phê duyệt bảo mật cấp cao.
4. MFA/reauth mạnh và hạn sử dụng ngắn.
5. Target đủ điều kiện và scope được giới hạn đúng resource/tenant.
6. Không cho người xử lý tự chuyển về chính mình nếu policy cấm.
7. Audit, cảnh báo và hậu kiểm.
8. Commit/consistency bảo vệ invariant tương đương transfer thường.

**Break-glass là policy có kiểm soát, không phải backdoor.**

## 26. Các đường bypass cần kiểm toán

| Đường | Rủi ro | Phòng vệ |
|---|---|---|
| PATCH `document.ownerId` | Vượt approval | Field-level allowlist, command riêng |
| Generic admin update | Tenant admin tự đổi chủ | Cùng policy/SoD |
| GraphQL mutation | Resolver ghi owner thẳng DB | PDP/PEP tại resolver/service |
| gRPC nội bộ | Service nhận owner tùy ý | Service identity và phạm vi |
| Worker/queue | Thực thi approval cũ | Recheck khi finalize |
| ReBAC tuple writer | Tự thêm owner relation | Mutation authorization |
| Role management | User tự cấp role reviewer | Chống self-grant |
| Parent/group changes | Đổi quyền thừa kế gián tiếp | Policy riêng và impact review |
| Bulk ownership update | Chỉ check object đầu | Authorize từng object |
| Cache PERMIT cũ | Owner cũ tiếp tục share | Invalidation/revision |
| DB migration script | Thay owner không audit | DB roles và change process |
| Transfer ID đoán được | Đọc/duyệt request tenant khác | BOLA check trên transfer |
| Response chứa token/PII | Rò thông tin audit | DTO và field-level read policy |

**Một API transfer an toàn không đủ nếu endpoint legacy vẫn có thể cập nhật owner.** Phải kiểm mọi entry point có side effect tương đương.

## 27. Audit và bằng chứng approval

Audit nên lưu decision và enforcement outcome:

~~~json
{
  "eventType": "authorization.ownership_approval",
  "transferId": "tr42",
  "tenantId": "t1",
  "resourceId": "doc42",
  "requesterId": "u17",
  "fromOwnerId": "u17",
  "toOwnerId": "u18",
  "reviewerId": "u19",
  "action": "document.ownership.approveTransfer",
  "decision": "PERMIT",
  "policyVersion": "ownership-v3",
  "ownershipVersion": 8,
  "approvedAt": "2026-11-28T10:00:00Z"
}
~~~

Sau commit:

~~~json
{
  "eventType": "authorization.ownership_transfer",
  "transferId": "tr42",
  "resourceId": "doc42",
  "tenantId": "t1",
  "oldOwnerId": "u17",
  "newOwnerId": "u18",
  "newOwnershipVersion": 9,
  "enforcementResult": "APPLIED",
  "completedAt": "2026-11-28T10:02:00Z"
}
~~~

Nếu PDP PERMIT nhưng SQL trả conflict, outcome phải là `CONFLICT` hoặc `NOT_APPLIED`, không ghi `APPLIED` giả.

Audit cần trả lời **ai đề xuất, ai duyệt, ai accept, chính sách nào được dùng, điều kiện nào được recheck, owner đã đổi thật chưa, và quyền cũ có còn hiệu lực sai không**. Không lưu MFA secret, access token, cookie hay nội dung tài liệu nhạy cảm. Quyền đọc audit cần giới hạn theo tenant và mục đích công việc.

## 28. Ma trận kiểm thử tổng hợp

| Test | Kết quả mong đợi |
|---|---|
| Owner tạo request hợp lệ tới target cùng tenant | PENDING |
| Không là owner tạo transfer | DENY |
| Tenant admin không có requestTransfer | DENY |
| Target ngoài tenant | DENY |
| Target inactive | DENY |
| Document locked/archived | DENY |
| Target trùng owner | Reject hoặc no-op đúng contract |
| Client gửi `reviewerId` giả | Không tăng quyền |
| Client gửi `state=COMPLETED` | Reject |
| Reviewer đúng role, tenant, MFA mới | PERMIT approval |
| Reviewer ở tenant khác | DENY |
| Requester tự duyệt | DENY |
| Target tự duyệt | DENY |
| Reviewer trùng current owner | DENY |
| Reviewer chưa MFA mới | STEP_UP_REQUIRED; chưa ghi |
| MFA thành công nhưng role vừa bị thu hồi | Recheck, DENY |
| Approval request ở tenant khác | DENY |
| Request đã REJECTED/CANCELLED | DENY |
| Request hết hạn | DENY |
| Resource ownershipVersion đã đổi | DENY/stale |
| Target accept đúng danh tính | Ghi acceptance, chưa đổi owner |
| Người khác accept thay target | DENY |
| Approved nhưng chưa accepted | Chưa finalize |
| Accepted nhưng chưa approved | Chưa finalize |
| Target rời tenant trước finalize | Không đổi owner |
| Hai transfer race | Tối đa một commit hợp lệ |
| SQL owner update thành công nhưng transfer update lỗi | Rollback cả transaction |
| Retry finalize sau completed | Không tăng version lần hai |
| PDP/PIP lỗi | Không thực thi |
| Worker không có quyền execute | DENY |
| GraphQL/admin PATCH thử thay owner trực tiếp | Không bypass |
| ReBAC/DB chưa đồng bộ | Xử lý theo consistency policy |
| Owner cũ dùng cache PERMIT cũ | Không cho ghi trái quyền |
| Audit PERMIT nhưng DB conflict | Outcome NOT_APPLIED |

### Unit test bổ sung

~~~ts
expect(decideApproveTransfer(
  reviewer, doc, transfer, ctx
).effect).toBe("PERMIT");

expect(decideApproveTransfer(
  reviewer,
  { ...doc, ownerId: "u20" },
  transfer, ctx
).effect).toBe("DENY");

expect(decideApproveTransfer(
  reviewer,
  { ...doc, ownershipVersion: 9 },
  transfer, ctx
).effect).toBe("DENY");

expect(decideApproveTransfer(
  reviewer, doc,
  { ...transfer, requesterId: "u19" }, ctx
).effect).toBe("DENY");

expect(decideApproveTransfer(
  reviewer, doc, transfer,
  { ...ctx, mfaVerifiedAtMs: null }
).effect).toBe("STEP_UP_REQUIRED");
~~~

**Integration test** phải xác minh request/approval/acceptance trong DB, transaction outcome, event/outbox, quyền owner cũ/mới ở các API thật, và không có side effect khi DENY hoặc step-up.

## 29. Bài tập tình huống

Giả sử doc42 thuộc tenant t1, owner=u17, ownershipVersion=8; u18 là target, u19 là reviewer t1. Transfer tr42 PENDING, target chưa accept, expires sau bảy ngày.

**Câu hỏi:**

1. Có được đổi `ownerId` trực tiếp qua permission `document.updateTitle` không?
2. Vì sao permission request, approve, accept và execute phải tách?
3. u19 approve tr42 thì u18 đã thành owner chưa?
4. u18 accept trước reviewer thì owner đã đổi chưa?
5. Reviewer là u17 hoặc u18 thì vi phạm điều gì?
6. Reviewer có role tại tenant t2 nhưng không có tại t1 thì sao?
7. Target không còn membership trước finalize thì sao?
8. Doc42 owner đổi sang u20 sau khi request được tạo thì approval cũ có còn áp dụng?
9. Owner version giúp chống lỗi gì?
10. Vì sao không nhận `approvedBy` từ body?
11. Nếu DB cập nhật owner nhưng không thể complete transfer thì phải làm gì?
12. Nếu owner ở ReBAC graph ngoài database, hai lần gọi remove/add có nguyên tử không?
13. Nếu owner cũ vẫn là group viewer, có phải lỗi transfer không?
14. Cache quyền owner cũ gây rủi ro gì?
15. Expiration đã qua nhưng cleanup chưa chạy, có execute không?
16. Idempotent retry có được tăng ownershipVersion tiếp không?
17. Tenant admin có mặc nhiên quyền reviewer không?
18. Break-glass khi owner mất quyền cần kiểm soát nào?
19. Reviewer bị thu hồi role sau approve cần xử lý ra sao?
20. Audit phải phân biệt decision và outcome như thế nào?

**Đáp án gợi ý:**

1. **Không**, phải qua command transfer và policy riêng.
2. Mỗi bước có actor, điều kiện và hậu quả khác nhau.
3. **Chưa**, approval không tự chuyển quyền.
4. **Chưa**, vẫn cần approval và commit.
5. **Separation of Duties**: reviewer không độc lập.
6. **DENY**, quyền theo scope tenant.
7. Không finalize; target không đủ điều kiện.
8. Không; request gắn owner/version cũ đã stale.
9. Ngăn race và ghi đè owner hợp lệ khác.
10. Reviewer phải lấy từ authentication và record có thẩm quyền.
11. Rollback toàn bộ transaction.
12. Không, trừ khi relation engine hỗ trợ mutation nguyên tử/cơ chế tương đương.
13. Không nhất thiết; mất owner không có nghĩa mất mọi quyền.
14. Owner cũ có thể share/update trái permission hiện hành.
15. **Không**, PDP/executor phải kiểm expiresAt.
16. **Không**, completed request phải không có hiệu ứng lại.
17. Không, role quản trị và approval riêng.
18. Permission recovery riêng, MFA, approval độc lập, audit, scope chặt.
19. Chọn rõ quy tắc hiệu lực approval tại thời điểm ký hay khi execute.
20. PERMIT là quyết định; APPLIED/CONFLICT là kết quả DB thực.

## 30. Checklist triển khai Ownership approval

- [ ] Ownership được xác định từ một nguồn thẩm quyền rõ ràng.
- [ ] Quyền owner không được hiểu là mọi quyền admin/approval.
- [ ] Có action riêng request, approve, accept, reject, cancel, execute và recover.
- [ ] Actor từ authentication; current owner, tenant, membership từ dữ liệu tin cậy.
- [ ] Reviewer đủ quyền theo tenant/resource và độc lập với requester/from/to.
- [ ] Target được xác thực, thuộc scope và chấp nhận khi policy yêu cầu.
- [ ] Transfer gắn from/to, resource, tenant, policyVersion, expiration, ownershipVersion.
- [ ] Pending/Approved không tạo owner relation trước commit.
- [ ] State machine cấm chuyển trực tiếp từ cancelled/rejected/expired sang completed.
- [ ] Field ownerId, reviewerId, approvedAt, completedAt và state chỉ do server ghi.
- [ ] MFA/step-up và multi-review được thực thi khi policy yêu cầu.
- [ ] PEP/PDP bảo vệ REST, GraphQL, gRPC, admin API, batch và worker.
- [ ] Guarded transaction recheck owner, target, state, expiry và version.
- [ ] Owner transfer, request state, revision và audit/outbox commit nhất quán.
- [ ] ReBAC graph/DB dual-write có chiến lược consistency và partial failure.
- [ ] Cache, role/token và quyền owner cũ được làm mới theo yêu cầu thu hồi.
- [ ] Break-glass có policy recovery, SoD và audit riêng.
- [ ] Audit decision tách enforcement outcome, không log bí mật.
- [ ] Test self-approval, target giả, cross-tenant, stale owner, concurrency, expiry và bypass.
- [ ] Mỗi thay đổi policy/role cho phép transfer phải được review tác động.

**Điểm ghi nhớ:** **Ownership approval không phải cờ `approved=true` hoặc thao tác sửa `ownerId` thông thường.** Đó là **quy trình phân quyền nhiều bước**, trong đó requester, reviewer và recipient được kiểm theo **subject – action – resource – context**; chỉ **transaction hoàn tất hợp lệ** mới đổi ownership, với tenant isolation, SoD, state/version, consistency và audit.
