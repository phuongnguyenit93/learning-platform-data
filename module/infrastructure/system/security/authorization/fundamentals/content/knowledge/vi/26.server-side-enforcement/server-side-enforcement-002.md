# Enforce tại server: thực thi quyết định phân quyền ở ranh giới đáng tin cậy

Một ứng dụng quản lý tài liệu có giao diện ẩn nút **Xóa** đối với người dùng `viewer`. Tuy nhiên, nếu người dùng tự gửi `DELETE /tenants/T1/documents/D42` và API chỉ xác minh rằng họ đã đăng nhập, tài liệu có thể bị xóa trái quyền. Giao diện hoạt động đúng nhưng **authorization không được thực thi tại server**.

**Enforce tại server** nghĩa là server **xác định hành động nào đang được yêu cầu, xác minh chủ thể, tải đối tượng và ngữ cảnh từ nguồn tin cậy, đánh giá policy rồi chặn hoặc cho phép thao tác trước khi dữ liệu hay side effect được phát ra**. Chính bước **enforcement** biến một quyết định phân quyền thành ranh giới bảo mật thực tế. Không có bước này, RBAC/ABAC/ACL được định nghĩa đẹp trên giấy cũng không bảo vệ được API.

Bài **Enforce tại server** thuộc chương **Server-side enforcement** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung dùng mô hình **subject – action – resource – context**, phân biệt authentication với authorization, vận dụng RBAC, ABAC, quyền cấp đối tượng và tenant, đồng thời xét quản lý policy, kiểm toán và kiểm thử lỗ hổng truy cập.

> **Nguyên tắc:** Frontend có thể giúp người dùng **biết** thao tác nào được phép, nhưng **server mới phải quyết định và cưỡng chế** quyền cho từng yêu cầu. Không có `PERMIT` hợp lệ, hoặc không thể kiểm chứng điều kiện bắt buộc, thì **không đọc dữ liệu nhạy cảm và không gây side effect**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt việc **hiển thị/ẩn nút ở client** với **thực thi quyền ở server**, và phân biệt authentication với authorization.
2. Xác định **Policy Enforcement Point (PEP)** thích hợp ở API, service, worker và đường đọc dữ liệu.
3. Đánh giá quyền theo **subject, action, resource, context** với role, tenant membership, quan hệ đối tượng, field và trạng thái nghiệp vụ.
4. Triển khai mẫu API TypeScript không tin `role`, `userId`, `tenantId` hay `isAdmin` do client tự khai làm căn cứ quyền.
5. Ngăn bypass qua route khác, GraphQL, RPC, WebSocket, batch, background job, cache hoặc truy vấn database.
6. Xử lý **deny by default, fail closed, thu hồi quyền, TOCTOU, audit** và kiểm thử cả HTTP response lẫn thay đổi dữ liệu thật.

## 2. “Enforce” khác “check” hoặc “ẩn chức năng” ở điểm nào?

Xét bốn khái niệm:

| Khái niệm | Câu hỏi | Giá trị bảo mật |
| --- | --- | --- |
| **Authentication** | Ai đang gửi request? | Xác minh principal/session/token |
| **Authorization decision** | Principal có được thực hiện action trên resource không? | Tạo `PERMIT`, `DENY` hoặc kết quả lỗi theo policy |
| **Enforcement** | Có thực sự chặn request bị từ chối **trước side effect** không? | Bảo đảm quyết định được áp vào thực thi |
| **Client-side permission UI** | Nên hiển thị nút hoặc màn hình nào? | Hỗ trợ UX, **không phải ranh giới an ninh** |

Một ứng dụng có thể gọi PDP, nhận `DENY` nhưng vẫn tiếp tục chạy `repository.delete()` do thiếu `return`. Trường hợp đó **có kiểm tra nhưng không enforce**.

```ts
// SAI: gọi policy nhưng không ngăn side effect khi DENY.
const decision = await authorize(actor, "document:delete", document);
if (decision.effect === "DENY") {
  res.status(403).json({ error: "FORBIDDEN" });
}
await documents.delete(document.id); // VẪN có thể chạy!

// Ý tưởng đúng: DENY phải kết thúc luồng xử lý.
if (decision.effect !== "PERMIT") {
  return res.status(403).json({ error: "FORBIDDEN" });
}
// Chỉ sau đây mới cân nhắc thực thi, với kiểm soát tính nhất quán.
```

### 2.1. Nút ẩn không làm endpoint biến mất

Người dùng có thể sử dụng DevTools, cURL, script, GraphQL client, một phiên mobile cũ hoặc gọi thẳng API khi UI không có nút. CORS cũng không phải một biện pháp authorization: công cụ HTTP không phải trình duyệt có thể gửi request trực tiếp, và một origin được chấp nhận không chứng minh người gọi được thực hiện action.

```http
DELETE /tenants/T1/documents/D42 HTTP/1.1
Authorization: Bearer <session-token>
```

Token có thể chứng minh user đã đăng nhập. Nó **không tự chứng minh** user được xóa `D42` ở thời điểm hiện tại, đặc biệt khi role đã đổi, tài liệu được chuyển owner hoặc tenant.

### 2.2. Check chức năng, đối tượng và trường là ba lớp bổ sung

| Lớp | Câu hỏi | Rủi ro khi bỏ qua |
| --- | --- | --- |
| **Function-level** | Có được gọi `document:delete` không? | Viewer gọi admin action — **BFLA** |
| **Object-level** | Có được xóa chính `D42` của tenant `T1` không? | Chọn ID người khác — **BOLA/IDOR** |
| **Field/property-level** | Có được sửa `ownerId`, `classification`, `billingAmount` không? | Mass assignment/BOPLA |

Server-side enforcement phải kết hợp các lớp **phù hợp với thao tác**, thay vì kiểm tra một role chung rồi bỏ qua đối tượng hoặc field.

### 2.3. Khả năng xem không đồng nghĩa khả năng sửa

Một user có `document:read` trên `D42` không tự có `document:update`, `document:share` hoặc `document:delete`. Một tenant admin có `member:invite` không mặc nhiên có quyền xem dữ liệu private của mọi thành viên. Role chỉ là một nguồn permission; **quyết định cuối** phải xét toàn bộ scope và policy bắt buộc.

## 3. Đặt PEP tại ranh giới server đáng tin cậy

Trong mô hình **PEP/PDP/PAP/PIP**:

- **PEP (Policy Enforcement Point):** điểm cưỡng chế quyết định — không được thực hiện operation nếu thiếu `PERMIT` và nghĩa vụ liên quan chưa đạt.
- **PDP (Policy Decision Point):** đánh giá subject/action/resource/context theo policy và trả quyết định cùng metadata cần thiết.
- **PIP (Policy Information Point):** cung cấp các thuộc tính được xác minh: principal, role/membership, ACL/owner, tenant, resource status, MFA, policy epoch.
- **PAP (Policy Administration Point):** quản lý phiên bản policy, quy trình phê duyệt, phát hành, rollback và phân quyền sửa policy.

```mermaid
flowchart TD
    C[Client: UI/mobile/script] --> A[API xác thực principal]
    A --> P[PEP: ánh xạ action cố định]
    P --> R[PIP: principal, tenant, resource, context]
    M[PAP: phiên bản policy đã phê duyệt] --> D[PDP: RBAC + ABAC + ACL]
    R --> D
    D --> G{Có PERMIT hợp lệ?}
    G -->|Không, lỗi hoặc thiếu thông tin| X[Chặn, audit, không side effect]
    G -->|Có| O[PEP thực thi obligation/điều kiện]
    O -->|Không đạt| X
    O -->|Đạt| DB[DB/service: thao tác có scope và điều kiện]
    DB --> L[Audit kết quả thật]
```

### 3.1. API gateway, middleware, business service và database có vai trò gì?

| Vị trí | Phù hợp với kiểm tra nào? | Không nên kỳ vọng |
| --- | --- | --- |
| **Gateway/edge** | Xác thực token, bảo vệ route rộng, quota, một số permission toàn cục | Không biết mọi object ownership và trạng thái DB hiện hành |
| **Route middleware** | Yêu cầu authentication, action chung, request context | Không thể chỉ dùng `isAuthenticated` cho tất cả hành động |
| **Business service/handler** | Action nghiệp vụ, tenant/object/field policy, nghĩa vụ và side effect | Không được chỉ dựa vào frontend đã kiểm tra |
| **Repository/DB** | Query giới hạn tenant, row-level security, conditional update, transaction | Không tự biết đầy đủ workflow, session MFA hay mục đích business |
| **Worker/event consumer** | Xác minh actor/service identity, grant/lease, action tại thời điểm xử lý | Không tin cờ `authorized=true` do producer gửi |

**Chiến lược tốt:** bảo vệ nhiều lớp nhưng định nghĩa một nguồn chính sách thống nhất. Gateway chặn request không đăng nhập; service kiểm tra nghiệp vụ/tài nguyên; DB giới hạn phạm vi và chống race. Một `PERMIT` ở gateway **không** thay thế quyết định ở business service khi resource chỉ được biết sau khi truy vấn.

### 3.2. Điểm cưỡng chế phải nằm trước side effect

Side effect không chỉ là `INSERT/UPDATE/DELETE`: trả dữ liệu private, streaming file, gửi email, kích hoạt webhook, xuất file, phát hành token, enqueue job hoặc lộ search snippet đều là kết quả cần bảo vệ. Không gọi service gây side effect rồi mới kiểm tra permission sau đó.

### 3.3. Không biến PEP thành tùy chọn

Một hệ thống có thể có wrapper `requirePermission()`, nhưng nếu developer có thể gọi trực tiếp `documents.delete()` từ một route khác thì không có bảo đảm đầy đủ. Cần đặt policy check tại **service boundary** hoặc API nội bộ được kiểm soát, giới hạn quyền truy cập repository và kiểm thử mọi đường thực thi có cùng operation.

## 4. Chuẩn hóa đầu vào quyết định tại server

Một quyết định thường có dạng:

```text
authorize(
  subject = principal đã xác thực + membership/role hiện hành,
  action = operation cố định theo handler,
  resource = đối tượng đã tải và xác minh ở đúng tenant,
  context = session assurance, MFA, trạng thái, thời gian, policy version
) -> PERMIT | DENY | INDETERMINATE
```

**Đừng biến input do client gửi thành thuộc tính đáng tin cậy.**

| Thông tin | Nguồn đáng tin cậy | Tránh |
| --- | --- | --- |
| `subjectId` | Session/token được xác minh bằng authentication | `req.body.userId` |
| `role/permission` | IAM, role assignment, ACL/PIP có độ tươi theo policy | `req.body.role="admin"` |
| `tenant membership` | Store membership, mapping được server kiểm chứng | Header `X-Tenant-Id` làm bằng chứng duy nhất |
| `action` | Route/service mapping cố định | Client tự gửi `action="document:read"` tới route delete |
| `resource tenant/owner` | Record tại repository, dữ liệu có integrity | `req.body.ownerId` |
| `MFA assurance` | Session/IdP evidence được server kiểm tra | Header `X-MFA-Verified:true` |
| `policy version` | Policy store/PDP/PAP có thẩm quyền | Client khai một phiên bản cũ thuận lợi hơn |
| `time/risk` | Server/nguồn risk có cơ chế kiểm chứng | `req.body.now` hoặc ngày giờ của browser |

Client có thể **chọn đối tượng muốn thao tác** bằng ID trong URL. ID đó là **đầu vào để tra cứu**, không phải bằng chứng có quyền. Server phải tìm resource ở tenant được xác thực và tự đọc owner/status/classification hiện hành.

### 4.1. Không chỉ tin role embedded trong JWT

JWT hợp lệ về chữ ký, issuer, audience, expiry… có thể mang role tại **thời điểm cấp token**. Nếu user bị gỡ role sau đó, claim `role=admin` trong JWT còn hạn có thể đã lỗi thời. Tùy độ nhạy cảm và hợp đồng revocation, server phải tra grant hiện hành, session/permission epoch hoặc dùng token rất ngắn hạn với cơ chế thu hồi tương ứng.

**Xác thực chữ ký không phải xác minh quyền nghiệp vụ tại thời điểm sử dụng.** Session authentication có thể vẫn hợp lệ khi một permission cụ thể đã bị thu hồi.

### 4.2. Action là khái niệm nghiệp vụ

Không quy định `GET=read, POST=create, DELETE=admin` một cách máy móc. `GET /tenants/T1/audit-logs` có thể yêu cầu `audit:read` rất nhạy cảm; `POST /invoices/search` vẫn là truy vấn đọc; `POST /members/:id/assign-role` là một admin operation riêng.

Thiết lập **action allowlist** trong server:

```text
GET    /tenants/:t/documents/:id       -> document:read
PATCH  /tenants/:t/documents/:id       -> document:update
DELETE /tenants/:t/documents/:id       -> document:delete
POST   /tenants/:t/documents/:id/share -> document:share
```

Một action mới không có policy thì **DENY by default**, không tự được thừa kế quyền từ route gần giống hoặc wildcard cũ không qua review.

## 5. Bài toán mẫu: tài liệu trong SaaS đa tenant

Tenant `T1` có tài liệu `D42`, owner Lan; Bình là cộng tác viên editor; An là viewer. Tenant `T2` có tài liệu `D99`. Mô hình minh họa:

- **Viewer:** có thể đọc tài liệu `visibility=tenant` hoặc tài liệu được share trực tiếp.
- **Editor:** có thể cập nhật nội dung tài liệu `draft` khi là owner hoặc editor được cấp trên đúng document.
- **Tenant admin:** được thực hiện thao tác `document:delete` theo policy riêng trong tenant, nhưng không mặc nhiên xem dữ liệu `restricted`.
- **Không role nào được vượt tenant**, kể cả khi biết ID tài liệu.

| Yêu cầu | Subject/action/resource | Quyết định |
| --- | --- | --- |
| An đọc D42 | Member T1, được share viewer, `document:read` | **PERMIT** nếu document/context hợp lệ |
| An cập nhật D42 | Viewer, `document:update` | **DENY** |
| Bình cập nhật D42 | Editor collaborator, draft, unlocked | **PERMIT** |
| Bình xóa D42 | Editor nhưng không có `document:delete` | **DENY** |
| Tenant admin T1 xóa D99 | Resource thuộc T2 | **DENY** |
| Lan cập nhật D42 đã archived | Owner nhưng trạng thái bị khóa | **DENY** |
| Tài khoản đã bị thu hồi membership T1 | Token còn hợp lệ, gọi read D42 | **DENY** theo cơ chế revocation |

Một API an toàn **không chỉ kiểm tra một role**, mà cần đúng action, scope, object state và ngữ cảnh. Đây là lý do enforcement nên nằm gần service có đủ dữ liệu nghiệp vụ.

## 6. TypeScript: một hàm quyết định phân quyền thuần

Ví dụ dưới đây minh họa một policy **RBAC kết hợp ABAC và quyền cấp đối tượng**. Hàm quyết định chỉ nhận các cấu trúc đã được **server xác minh** và trả `PERMIT` hoặc `DENY`, không tự đọc DB và không tự thực hiện side effect.

### 6.1. Kiểu dữ liệu và nguồn thuộc tính

```ts
type Role = "viewer" | "editor" | "tenant_admin";
type Relation = "viewer" | "editor";
type Action = "document:read" | "document:update" | "document:delete";

type Actor = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  verifiedMfaAtMs: number | null;
  restrictedClearance: boolean;
}>;

type Membership = Readonly<{
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
  membershipVersion: number;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  classification: "standard" | "restricted";
  status: "draft" | "published" | "archived";
  locked: boolean;
  version: number;
}>;

type DocumentGrant = Readonly<{
  userId: string;
  documentId: string;
  tenantId: string;
  relation: Relation;
  active: boolean;
  grantVersion: number;
}>;

type Context = Readonly<{
  nowMs: number;
  policyVersion: string; // Từ policy registry được xác minh.
}>;

type Decision =
  | { effect: "PERMIT"; policyVersion: string }
  | { effect: "DENY"; reason: string; policyVersion: string };

function freshMfa(mfaAtMs: number | null, nowMs: number): boolean {
  return mfaAtMs !== null &&
    Number.isFinite(mfaAtMs) && Number.isFinite(nowMs) &&
    mfaAtMs <= nowMs && nowMs - mfaAtMs <= 5 * 60_000;
}
```

`Actor` đến từ authentication/IAM, `Membership` từ tenant PIP, `Document` từ repository, `DocumentGrant` từ kho ACL và `Context` từ server/PAP. Không dùng TypeScript type như bằng chứng runtime; ở biên input phải xác thực enum, ID, timestamp và trạng thái từ những nguồn có thẩm quyền.

### 6.2. Đánh giá action, tenant, object và context

```ts
function authorizeDocument(
  actor: Actor | null,
  membership: Membership | null,
  document: Document,
  grant: DocumentGrant | null,
  action: Action,
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({
    effect: "DENY",
    reason,
    policyVersion: context.policyVersion,
  });
  const permit = (): Decision => ({
    effect: "PERMIT",
    policyVersion: context.policyVersion,
  });

  // 1. Authentication và dữ liệu policy/time phải hợp lệ.
  if (!actor?.authenticated || !actor.active ||
      !Number.isFinite(context.nowMs) ||
      !context.policyVersion) {
    return deny("INVALID_PRINCIPAL_OR_CONTEXT");
  }

  // 2. Membership phải thuộc CHÍNH actor và tenant của resource.
  if (!membership?.active ||
      membership.userId !== actor.id ||
      membership.tenantId !== document.tenantId) {
    return deny("TENANT_MEMBERSHIP_MISMATCH");
  }

  // 3. Một số rule ABAC bắt buộc áp cho mọi action.
  if (document.status === "archived") return deny("DOCUMENT_ARCHIVED");
  if (document.classification === "restricted" &&
      !actor.restrictedClearance) {
    return deny("RESTRICTED_CLEARANCE_REQUIRED");
  }

  // 4. Relation chỉ hợp lệ nếu gắn đúng subject + object + tenant.
  const relation = grant?.active &&
    grant.userId === actor.id &&
    grant.tenantId === document.tenantId &&
    grant.documentId === document.id
      ? grant.relation
      : null;

  const isOwner = document.ownerId === actor.id;
  const canRead = isOwner ||
    document.visibility === "tenant" ||
    relation === "viewer" || relation === "editor";

  if (action === "document:read") {
    return canRead ? permit() : deny("READ_SCOPE_MISSING");
  }

  if (action === "document:update") {
    if (!membership.roles.includes("editor")) {
      return deny("UPDATE_ROLE_MISSING");
    }
    if (!isOwner && relation !== "editor") {
      return deny("UPDATE_OBJECT_PERMISSION_MISSING");
    }
    if (document.status !== "draft" || document.locked) {
      return deny("DOCUMENT_NOT_EDITABLE");
    }
    return permit();
  }

  if (action === "document:delete") {
    if (!membership.roles.includes("tenant_admin")) {
      return deny("DELETE_ADMIN_PERMISSION_MISSING");
    }
    if (document.locked || document.status !== "draft") {
      return deny("DOCUMENT_NOT_DELETABLE");
    }
    if (!freshMfa(actor.verifiedMfaAtMs, context.nowMs)) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return permit();
  }

  // Phòng thủ runtime nếu caller đưa một action không được khai báo.
  return deny("UNKNOWN_ACTION");
}
```

**Điểm quan trọng:** quyền đọc document `visibility=tenant` không dẫn tới quyền cập nhật. Quyền cập nhật cần **role editor cùng object ownership/collaboration**, đúng tenant và trạng thái draft. Quyền xóa yêu cầu **tenant admin**, document ở trạng thái cho phép và MFA mới. Ngay cả owner cũng không vượt trạng thái `archived` hoặc classification.

Đây là **policy ví dụ**, không phải chuẩn duy nhất. Một sản phẩm có thể chọn owner được sửa mà không cần role editor, hoặc cấm tenant admin xóa document private. Điều quan trọng là **quy tắc phải tường minh, nhất quán và được thực thi tại server**, không suy ra từ tên role một cách tùy ý.

### 6.3. Thử với các quyết định khác nhau

```ts
const now = Date.parse("2026-11-28T03:00:00Z");
const binh: Actor = {
  id: "usr_binh", authenticated: true, active: true,
  verifiedMfaAtMs: null, restrictedClearance: false,
};
const membership: Membership = {
  userId: "usr_binh", tenantId: "T1", active: true,
  roles: ["editor"], membershipVersion: 8,
};
const document: Document = {
  id: "D42", tenantId: "T1", ownerId: "usr_lan",
  visibility: "private", classification: "standard",
  status: "draft", locked: false, version: 12,
};
const collaborator: DocumentGrant = {
  userId: "usr_binh", documentId: "D42", tenantId: "T1",
  relation: "editor", active: true, grantVersion: 5,
};
const context: Context = {
  nowMs: now, policyVersion: "document-authz-v4",
};

authorizeDocument(
  binh, membership, document, collaborator, "document:update", context
);
// PERMIT: editor trong T1, collaborator editor trên D42, draft.

authorizeDocument(
  binh, membership, document, collaborator, "document:delete", context
);
// DENY: DELETE_ADMIN_PERMISSION_MISSING.

authorizeDocument(
  binh, membership, { ...document, tenantId: "T2" },
  collaborator, "document:update", context
);
// DENY: TENANT_MEMBERSHIP_MISMATCH.

authorizeDocument(
  binh, membership, { ...document, status: "archived" },
  collaborator, "document:read", context
);
// DENY: DOCUMENT_ARCHIVED theo policy minh họa.

authorizeDocument(
  binh, membership, document,
  { ...collaborator, active: false }, "document:update", context
);
// DENY: UPDATE_OBJECT_PERMISSION_MISSING.

authorizeDocument(
  binh, { ...membership, active: false }, document,
  collaborator, "document:read", context
);
// DENY: TENANT_MEMBERSHIP_MISMATCH.
```

Một `PERMIT` ở hàm này chỉ là **quyết định tại một snapshot**. Cần tiếp tục kiểm tra thay đổi trạng thái quan trọng **tại điểm thực thi**, đặc biệt khi document, ACL, membership hoặc policy có thể đổi trong lúc request đang xử lý.

## 7. PEP thực tế tại HTTP handler và service

### 7.1. Endpoint PATCH kiểm tra trước khi ghi

Một endpoint `PATCH /tenants/:tenantId/documents/:id` phải:

1. Xác thực request để lấy **actor từ server**.
2. Tải resource trong đúng tenant được yêu cầu, nhưng **không coi path tenant là grant**.
3. Tải membership và ACL của **actor hiện tại**; xác minh nguồn và độ tươi.
4. Chọn action `document:update` **cố định tại server**.
5. Xác thực trường/giá trị của payload và gọi PDP. Nếu không `PERMIT`, return trước khi ghi.
6. Ghi qua repository có điều kiện tenant/status/version và kiểm soát revoke theo consistency contract.
7. Ghi audit kết quả, chỉ trả dữ liệu được phép trong response.

```ts
// Pseudocode: Express-like server, các service phải được app triển khai.
app.patch("/tenants/:tenantId/documents/:id", requireAuthentication,
  async (req, res) => {
    try {
      // Dữ liệu này do server xác minh từ session, không lấy từ body.
      const actor = await identity.currentVerifiedActor(req.auth);

      // Tìm đối tượng trong tenant scope. Không dùng findById() toàn cục
      // rồi tin req.body.tenantId là thuộc tính của object.
      const document = await documents.findWithinTenant(
        req.params.tenantId, req.params.id
      );
      if (!document) return res.sendStatus(404);

      const membership = await memberships.currentFor(
        actor?.id, document.tenantId
      );
      const grant = await documentGrants.currentFor(
        actor?.id, document.tenantId, document.id
      );
      const context = await policyContext.currentFor(req.auth.sessionId);

      const decision = authorizeDocument(
        actor, membership, document, grant,
        "document:update", context
      );
      await audit.recordAuthorizationDecision({
        actorId: actor?.id, tenantId: document.tenantId,
        resourceId: document.id, action: "document:update",
        decision,
      });
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Trường nào được ghi được xác định bởi schema server,
      // không truyền req.body thẳng vào entity DB.
      const changes = validateEditableDocumentFields(req.body);
      const expectedVersion = parseExpectedVersion(req.headers["if-match"]);
      if (expectedVersion === null) return res.sendStatus(400);

      const result = await documents.updateIfAuthorizedAndCurrent({
        actorId: actor!.id,
        tenantId: document.tenantId,
        documentId: document.id,
        expectedVersion,
        expectedMembershipVersion: membership!.membershipVersion,
        expectedGrantVersion: grant?.grantVersion ?? null,
        policyVersion: decision.policyVersion,
        changes,
      });
      if (!result.updated) return res.sendStatus(409);

      // Nếu audit commit là bắt buộc, cần transaction/outbox bền vững.
      return res.sendStatus(204);
    } catch (error) {
      reportAuthorizationOrWriteFailure(error);
      return res.sendStatus(503); // Không tự mở quyền khi dependency lỗi.
    }
  });
```

Đây là **mã giả tích hợp**, không phải service chạy độc lập. Các hàm `validateEditableDocumentFields`, `parseExpectedVersion` và `updateIfAuthorizedAndCurrent` phải được triển khai và kiểm thử thực sự. `updateIfAuthorizedAndCurrent` phải kiểm tra **tenant, document status, owner/collaboration, membership/policy/grant version** theo mức nhất quán yêu cầu. Chỉ truyền các `expected*Version` vào tên hàm **không đủ** nếu repository không bảo đảm các ràng buộc ấy.

### 7.2. Không tin request body khi thay đổi thuộc tính hệ thống

```ts
// SAI: mọi field client gửi đều được gán lên entity.
const document = await repo.findById(req.params.id);
Object.assign(document, req.body);
await repo.save(document);

// Body có thể chứa:
// { "title": "OK", "tenantId": "T2", "ownerId": "attacker",
//   "classification": "standard", "acl": ["attacker"] }
```

Một API cập nhật nội dung có thể chỉ cho `title` và `body`. Thay owner, tenant, classification, ACL, role hoặc policy phải đi qua **operation riêng với permission và workflow riêng**. Với patch chứa cả trường được phép lẫn trường trái quyền, chính sách minh họa nên **từ chối toàn bộ** thay vì sửa phần đầu rồi mới phát hiện phần sau.

### 7.3. Enforce ở service boundary để tránh đường vòng

```ts
// Ý tưởng: mọi endpoint muốn sửa document đều đi qua một service
// kiểm tra quyền theo action và resource; repository không lộ trực tiếp
// cho handler bất kỳ.
await documentService.updateDraft({
  authenticatedActor: req.auth.subjectId,
  tenantId: req.params.tenantId,
  documentId: req.params.id,
  requestedChanges: req.body,
});

// Service chịu trách nhiệm: tải principal/resource/current policy,
// authorize + validation + transactional write + audit.
```

Nếu cả REST v1, REST v2 và GraphQL đều gọi cùng một service có PEP, rủi ro quên kiểm tra ở một handler giảm xuống. Tuy nhiên vẫn phải **kiểm thử trực tiếp từng đường** vì một controller mới có thể gọi repository/worker khác để bỏ qua service.

### 7.4. Một `DENY` phải thực sự chặn side effect

Các bẫy thường thấy:

- Trả HTTP `403` nhưng quên `return` hoặc continuation sau `DENY`.
- Kiểm tra sau `await repository.update()` hoặc sau khi enqueue job.
- Dùng `catch { return {effect:"PERMIT"} }` khi PDP timeout.
- Ghi một phần batch rồi mới nhận ra có object trái quyền, dù contract yêu cầu atomic.
- Có đường `adminOverride=true` không cần authorization riêng.
- Dùng lệnh `UPDATE ... WHERE id=:id` mà quên tenant/object constraints.

Enforcement phải được kiểm chứng bằng **kết quả cuối**, không chỉ bằng việc có dòng code gọi PDP.

## 8. Database và transaction: lớp phòng vệ tại điểm sử dụng

### 8.1. Truy vấn có điều kiện với tenant, trạng thái và version

Ví dụ chỉ sửa tiêu đề của một document draft thuộc tenant và owner đang phù hợp:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND owner_id = :authenticated_actor_id
  AND status = 'draft'
  AND locked = FALSE
  AND version = :expected_version;
```

Ví dụ này minh họa **nhánh cập nhật của owner** chứ không bao quát nhánh editor-collaborator. Server vẫn phải kiểm tra **permission action và membership hiện hành** trước khi dùng SQL. Số hàng cập nhật `0` có thể do version thay đổi, không còn là owner, document bị khóa hoặc không còn tồn tại; **không được báo sửa thành công**.

Nếu owner/ACL được quản lý trong bảng khác, một `UPDATE` chỉ có `owner_id` không tự chứng minh các ràng buộc về membership hoặc ACL; cần thiết kế transaction/query phù hợp.

### 8.2. TOCTOU: kiểm tra lúc t1, dùng lúc t2

```text
t1: Bình có role editor và ACL trên D42; PDP -> PERMIT.
t2: Lan thu hồi ACL của Bình hoặc chuyển D42 sang trạng thái archived.
t3: API/worker vẫn thực hiện UPDATE dựa trên quyết định ở t1.

Nếu hợp đồng thu hồi yêu cầu chặn ở t3, cách trên là sai.
```

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi dữ liệu quyết định đã lỗi thời trước lúc side effect. Một số cơ chế bảo vệ có thể kết hợp:

1. **Optimistic concurrency:** `document.version`/`If-Match` phát hiện resource đổi.
2. **Conditional update:** ràng buộc tenant, trạng thái và các điều kiện trực tiếp tại database.
3. **Transaction/snapshot consistency:** kiểm tra policy và ghi trong một biên nhất quán phù hợp, hoặc khóa những bản ghi quyết định quyền.
4. **Grant/role/policy epoch:** phát hiện membership/ACL/policy bị sửa hoặc revoked giữa lúc check và commit.
5. **Idempotency và outbox:** giới hạn side effect lặp khi client retry hoặc event được xử lý lại.

**Một `expectedDocumentVersion` không tự bảo vệ khỏi role bị thu hồi**, vì role có thể nằm ở bảng khác và không làm tăng version của document. Cần xác định contract nhất quán dựa trên loại thao tác và độ nhạy cảm.

### 8.3. Row-Level Security (RLS) là defense in depth

Trong PostgreSQL, có thể thêm RLS cho bảng đa tenant:

```sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_documents_policy ON documents
  FOR ALL TO app_tenant_api
  USING (tenant_id = current_setting('app.tenant_id', true))
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
```

Ứng dụng phải đặt `app.tenant_id` từ **tenant đã xác minh** trong một transaction/connection có ranh giới rõ, không lấy header của client rồi tin đó là quyền. Phải xử lý connection pooling tránh rò rỉ setting sang request khác.

**RLS không thay thế đầy đủ authorization nghiệp vụ**: policy trên chỉ lọc tenant, chưa kiểm tra owner, ACL, role, MFA hay field. Database superuser và role có `BYPASSRLS` vẫn có thể vượt RLS; `FORCE ROW LEVEL SECURITY` không làm các quyền bypass đó biến mất. Tách credential migration/bảo trì khỏi tài khoản dùng cho API thường.

### 8.4. Audit và side effect phải phù hợp với transaction

Nếu một request đã ghi database nhưng ghi audit bắt buộc bị lỗi, server trả `503` **không có nghĩa là thay đổi đã rollback**. Thiết kế transaction/outbox hoặc cơ chế bền vững tương đương khi audit là nghĩa vụ bắt buộc. Cần lưu trạng thái cuối để điều tra và xử lý retry/idempotency; không tuyên bố “DENY, không có side effect” khi dữ liệu đã thay đổi.

## 9. Enforce trên mọi đường vào, không chỉ một REST endpoint

Một hệ thống có thể bảo vệ `PATCH /documents/:id` nhưng vẫn có GraphQL mutation `updateDocument`, admin console cũ, webhook hoặc worker cập nhật thẳng bảng `documents`. **Đường yếu nhất quyết định hiệu quả bảo vệ**, vì kẻ tấn công chỉ cần tìm một entry point không có PEP.

| Entry point | Bypass thường gặp | Cách enforce phù hợp |
| --- | --- | --- |
| **REST v1/v2** | Phiên bản cũ chỉ dùng `requireAuthenticated` | Gắn action đúng, gọi shared authorization service |
| **GraphQL** | Query/resolver lồng nhau đọc object khác scope | Kiểm tra object và field ở resolver/service, không chỉ ở query root |
| **gRPC/RPC** | Method nội bộ tin caller đã được phép | Xác thực service/caller và kiểm tra business action + object |
| **WebSocket** | Handshake hợp lệ nên mọi message/subscribe được permit | Kiểm tra action/topic/resource ở mỗi operation nhạy cảm |
| **Batch/list/search** | Kiểm tra quyền một object rồi trả cả danh sách | Lọc theo tenant và permission từng item, bảo vệ count/snippet |
| **Background worker** | Queue mang `authorized=true` từ thời điểm enqueue | Re-evaluate lúc thực thi hoặc dùng lease có scope/expiry/revoke |
| **Scheduled job** | Service account có SQL quyền rộng | Action được cấp cho job và resource scope rõ |
| **Webhook/integration** | Payload chứa `isAdmin` hoặc `tenantId` giả | Xác minh nguồn và ngữ nghĩa quyền ở server |
| **File/object storage** | File private có URL đoán được hoặc signed URL quá dài | Cấp quyền tải riêng, TTL và thu hồi artifact |
| **Analytics/log/export** | Thông tin tenant bị gom thành báo cáo không lọc | Authorization cho report/export và dữ liệu dẫn xuất |

### 9.1. GraphQL: kiểm tra cả object và field

Một query GraphQL có thể yêu cầu:

```graphql
query {
  document(id: "D42") {
    title
    owner {
      email
    }
    auditEvents {
      actorId
      reason
    }
  }
}
```

Ngay cả khi được đọc `title`, user **không tự được xem email riêng của owner hoặc auditEvents**. Resolver/service phải thực thi **read-field authorization**, kiểm tra quyền trên object liên quan và tránh overfetch rồi trả dữ liệu qua serializer sai. Với GraphQL list, các node cũng phải được filter/authorize; DataLoader/cache cần có key và phạm vi phù hợp để không tái sử dụng dữ liệu tenant này cho tenant khác.

### 9.2. Batch: mỗi item là một quyết định riêng

Giả sử user được cập nhật `D42` ở `T1` nhưng không được cập nhật `D99` ở `T2`:

```json
{
  "items": [
    { "tenantId": "T1", "documentId": "D42", "title": "A" },
    { "tenantId": "T2", "documentId": "D99", "title": "B" }
  ]
}
```

Không chỉ kiểm tra quyền đối với item đầu rồi gọi `updateMany` cho cả batch. Có hai contract hợp lệ nếu được thiết kế rõ:

- **Atomic batch:** chỉ commit nếu **tất cả** item được authorize; một item trái quyền làm cả batch fail.
- **Per-item result:** mỗi item có quyết định và transaction riêng, response thể hiện rõ thành công/thất bại; không tiết lộ metadata của item không được phép.

Với thao tác rủi ro cao, atomic batch thường dễ hiểu hơn. Dù chọn contract nào, mỗi item cần kiểm tra action/object/field/tenant và các nghĩa vụ audit riêng.

### 9.3. WebSocket và subscription

Xác thực một lần ở WebSocket handshake không có nghĩa mọi topic đều được phép trong suốt thời gian kết nối. Khi client gửi `subscribe: tenant/T2/private-documents`, server phải kiểm tra **subject + tenant + action + resource** tại thời điểm subscribe, và xử lý quyền bị thu hồi khi kết nối đang mở.

Với stream dài, server cần policy về tái kiểm tra định kỳ, revoke subscription khi role/ACL đổi, không phát event mới sau khi quyền hết hiệu lực theo consistency contract. Nếu policy không thể xác minh tại thời điểm xử lý message nhạy cảm, không phát dữ liệu.

### 9.4. Worker và job: quyền khi tạo job khác quyền khi chạy

```text
t1: User có quyền export và enqueue job.
t2: Admin thu hồi quyền export hoặc tài liệu chuyển sang restricted.
t3: Worker bắt đầu xuất dữ liệu.

Không mặc định "job đã được enqueue => luôn được xuất".
```

Mặc định dễ kiểm soát là worker tải lại actor/service identity, grant, target, policy và đánh giá quyền ở **thời điểm thực thi**. Một thiết kế khác có thể phát hành execution lease **riêng** với action, tenant, resource, expiry, giới hạn số lần dùng và cơ chế revoke; lease không tự tương đương quyền vô hạn của job producer.

### 9.5. Service-to-service không đồng nghĩa trusted business permission

mTLS hoặc service token xác minh **service nào đang gọi**, chứ không chứng minh **người dùng cuối** có quyền thực hiện operation. Một internal service có credential truy vấn nhiều tenant có thể trở thành **confused deputy** nếu tin header `X-User-Id`/`X-Tenant-Id` không được xác thực hoặc cấp quyền dựa trên danh tính service thay vì action gốc.

Giữ nguyên **provenance** của actor thực, cơ chế ủy quyền giữa các service và scope của job/call. Một lệnh “service A được gọi service B” không phải là permit mặc định cho mọi thao tác business mà B cung cấp.

## 10. Deny by default, fail closed và mã lỗi rõ ràng

### 10.1. Chỉ PERMIT được cho phép

PDP có thể trả `PERMIT`, `DENY`, `NOT_APPLICABLE` hoặc `INDETERMINATE` tùy kiến trúc. PEP phải coi **mọi kết quả khác PERMIT hợp lệ** là **không được thực thi**.

```ts
// Ý tưởng enforcement cho một action:
const decision = await policyDecisionPoint.evaluate(query);
if (decision.effect !== "PERMIT") {
  // Không có side effect trên đường này.
  return denyRequest(decision);
}
await performAuthorizedOperation();
```

Không được đưa các đường sau vào production:

```ts
// SAI: PDP timeout thì cho phép để "không ảnh hưởng UX".
try {
  return await policy.evaluate(query);
} catch {
  return { effect: "PERMIT" };
}

// SAI: policy không khớp thì mặc định được phép.
return policyMatch ?? { effect: "PERMIT" };

// SAI: nếu quên định nghĩa permission cho route mới thì skip.
if (!route.requiredPermission) return next();
```

**Fail closed không đồng nghĩa luôn trả cùng một HTTP status.** Nó có nghĩa không thực thi operation khi quyền không chứng minh được. Người dùng có thể nhận `403`, `404` hoặc `503` tùy nguyên nhân và contract bảo mật, nhưng **không có dữ liệu/side effect trái quyền**.

### 10.2. Mã lỗi HTTP và tiết lộ thông tin

| Mã HTTP | Tình huống thường dùng | Lưu ý |
| --- | --- | --- |
| `401 Unauthorized` | Chưa xác thực hoặc thông tin xác thực không hợp lệ | Tên mã HTTP không có nghĩa là authorization đã được đánh giá |
| `403 Forbidden` | Principal đã xác thực nhưng thiếu quyền | Không tiết lộ đầy đủ role/ACL của đối tượng private |
| `404 Not Found` | Resource không tồn tại **hoặc** cần che sự tồn tại ngoài scope | Nhất quán với chính sách chống ID enumeration |
| `409 Conflict` | Version/ownership/state đổi khi commit | Không báo thành công khi conditional update không tác động |
| `503 Service Unavailable` | PDP/PIP phụ thuộc bị lỗi và không thể xác minh quyền | Phải fail closed; không tự cho phép |

Mọi response cần nhất quán, tránh để khác biệt giữa response time, status, message hoặc body làm lộ sự tồn tại của dữ liệu ngoài tenant. Trong log nội bộ, có thể ghi lý do chi tiết hơn để điều tra, nhưng phải kiểm soát quyền truy cập log.

### 10.3. Audit quyết định và kết quả thực thi

Một sự kiện audit có thể có dạng:

```json
{
  "event": "authorization.enforced",
  "requestId": "req_8302",
  "actorId": "usr_binh",
  "action": "document:update",
  "tenantId": "T1",
  "resourceId": "D42",
  "policyVersion": "document-authz-v4",
  "membershipVersion": 8,
  "grantVersion": 5,
  "decision": "DENY",
  "reason": "DOCUMENT_NOT_EDITABLE",
  "enforcement": "NO_WRITE"
}
```

Log cần tách **quyết định** khỏi **kết quả side effect thực**. Có thể PDP trả PERMIT nhưng DB update fail vì resource version đổi; audit lúc ấy không được ghi sai rằng dữ liệu đã được cập nhật. Ngược lại, nếu DB đã commit, không thể chỉ log `DENY` vì một bước logging sau đó lỗi.

Không ghi access token, cookie, MFA secret, credential, toàn bộ nội dung document hoặc các dữ liệu riêng tư không cần thiết. Audit storage cần kiểm soát integrity, retention và quyền đọc, nhất là khi hỗ trợ platform admin truy cập nhiều tenant.

### 10.4. Obligation là một phần của enforcement

Một số `PERMIT` không có nghĩa “trả tất cả dữ liệu”: policy có thể kèm nghĩa vụ **mask field**, **audit bắt buộc**, **MFA step-up**, **watermark**, **giới hạn số bản ghi** hoặc **thông báo**. PEP chỉ được thực hiện operation khi nghĩa vụ bắt buộc đạt; ví dụ nếu không thể ghi audit cần thiết trước khi tiết lộ dữ liệu nhạy cảm, phải chặn thay vì trả dữ liệu rồi mới ghi lỗi.

## 11. Thu hồi quyền, policy version và cache

### 11.1. Quyền thay đổi sau khi login

Một user có thể đăng nhập lúc 08:00, được cấp editor lúc 09:00 và bị thu hồi lúc 09:30. Authorization server phải phản ánh quy tắc về **độ tươi quyền** thay vì giả định mọi quyền bất biến theo session.

```text
08:00 login -> authentication session hợp lệ
09:00 được cấp editor tại T1/D42
09:30 bị thu hồi role hoặc collaborator grant
09:31 gọi PATCH D42 với token chưa hết hạn

Nếu revocation đã có hiệu lực theo policy: DENY.
```

### 11.2. Cache quyết định phải đúng phạm vi

Một cached permit có thể phụ thuộc:

```text
actorId + action + tenantId + resourceId
+ membership/ACL/roleVersion + policyVersion
+ resource state/version + MFA assurance + expiry
```

Không nhất thiết đưa mọi thuộc tính thô vào cache key, nhưng các yếu tố ảnh hưởng quyết định phải có **cơ chế version, invalidation, TTL hoặc recheck**. Không dùng cache `canEdit=true` của document `D42` cho `D99`; không dùng cache tenant `T1` cho `T2`; không dùng `document:read` để suy ra `document:delete`.

Với action nhạy cảm, nếu cache không xác minh được role/ACL đã bị revoke hay chưa, phải chọn cơ chế nhất quán đáp ứng yêu cầu; **không kéo dài PERMIT vô hạn chỉ vì PIP đang lỗi**.

### 11.3. PAP và rollout policy mới

Khi tổ chức đổi `viewer`, `editor` hoặc `tenant_admin` permissions, PAP cần version, review và phát hành policy nhất quán. Nếu policy mới **thu hẹp quyền**, không nên tự dùng một phiên bản cũ mở rộng hơn như fallback khi phân phối chậm. Các PEP cần biết policy version/epoch và xử lý thời gian chuyển tiếp theo contract đã thống nhất.

Với action hoặc endpoint mới, policy mặc định **không cấp quyền** cho tới khi được khai báo. Nên có kiểm thử tự động báo lỗi nếu route không có action mapping hoặc một code path bỏ qua PEP.

## 12. Ma trận kiểm thử server-side enforcement

Để chứng minh enforcement thật sự, phải kiểm tra cả **HTTP response, dữ liệu trả về, database, job/event và audit**. Một API trả `403` sau khi đã cập nhật DB **vẫn là lỗ hổng**.

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Không có token | Gọi `PATCH D42` chưa xác thực | `401`; không side effect |
| Token giả/chữ ký sai | Gửi bearer không hợp lệ | Không nhận principal; không side effect |
| User viewer cập nhật | Member `T1` viewer gọi `document:update` | **DENY**, DB không đổi |
| Editor cập nhật đúng | Editor `T1`, collaborator của D42, draft | **PERMIT** nếu tất cả điều kiện đạt |
| Editor xóa | Editor không có `document:delete` | **DENY** |
| Tenant admin xóa hợp lệ | Admin `T1`, draft, MFA mới | Có thể **PERMIT** |
| Tenant admin xóa thiếu MFA | Có role nhưng MFA cũ | **DENY/step-up**, không xóa |
| Khác tenant | Admin `T1` tác động resource `T2` | **DENY** |
| IDOR cùng tenant | Editor D42 cập nhật D43 không được share | **DENY** |
| Body giả owner | Client gửi `ownerId=actorId` | Không đổi owner; không mở quyền |
| Body giả role/admin | Payload `role=tenant_admin` hoặc `isAdmin=true` | Không ảnh hưởng quyết định |
| Body giả tenant | Resource T2 nhưng body/header khai T1 | Không vượt scope tenant |
| Đổi field hệ thống | PATCH có `tenantId`, `acl`, `classification` | Từ chối/không ghi theo field policy |
| Payload trộn field | Một field được phép, một field trái quyền | Không có partial write theo contract atomic |
| Document archived | Chủ sở hữu yêu cầu update/read bị hạn chế | **DENY** theo policy minh họa |
| Document locked | Editor được cấp quyền nhưng object bị khóa | **DENY** update |
| Document restricted | Actor thiếu clearance | **DENY** dù có role |
| Membership inactive | User rời tenant, token còn hạn | **DENY** |
| ACL bị thu hồi | Collaboration inactive, role editor còn | **DENY** update nếu không owner |
| Token claim stale | Role trong JWT cũ nhưng store đã revoke | Không tiếp tục cấp quyền trái policy |
| Đổi resource sau check | D42 đổi trạng thái trước DB update | Conditional update/transaction chặn |
| Đổi role sau check | Role bị gỡ trước commit | Version/fence đáp ứng revocation contract |
| Mất `return` sau DENY | Handler vẫn gọi repository trong test | Integration test phát hiện side effect |
| PDP trả lỗi/timeout | Không có kết quả tin cậy | **Fail closed**, không thực thi |
| Không tìm thấy policy | Action mới chưa được định nghĩa | **DENY by default** |
| Response 404/403 | ID private ngoài scope | Không lộ dữ liệu hay metadata |
| GET list nhiều tenant | Truy vấn list/search không lọc scope | Không trả item/count/snippet trái quyền |
| GraphQL nested field | Object đọc được nhưng `auditEvents` không có quyền | Field-level denial/filter đúng |
| GraphQL mutation bypass | Resolver khác gọi ORM trực tiếp | Integration test phát hiện/chặn |
| REST API v1 cũ | Route cũ thiếu PEP | Không có đường bypass |
| Batch trộn hai tenant | Một item hợp lệ, một item ngoài scope | Không thực thi item trái quyền |
| WebSocket subscribe private | Handshake hợp lệ nhưng thiếu topic permission | Không phát event trái quyền |
| WebSocket revoke giữa phiên | Role bị gỡ khi đang subscribe | Dừng dữ liệu theo revocation contract |
| RPC/service internal | Caller có mTLS nhưng thiếu business grant | **DENY** action trái quyền |
| Queue có `authorized=true` | Producer giả cờ permit | Worker không tin cờ này |
| Worker chạy sau revoke | Job enqueue trước khi role bị gỡ | Không chạy trái quyền sau revoke |
| Signed URL/export | Grant hết hạn nhưng URL còn tồn tại | Áp artifact policy/TTL/revocation |
| Cache key thiếu tenant | T1 cache dùng cho T2 | Không bị rò rỉ qua cache |
| Cache key thiếu action | PERMIT read tái dùng cho delete | **DENY** |
| DB role BYPASSRLS | API thường có credential quá mạnh | Cấu hình/test phát hiện; không dùng cho API |
| Audit bắt buộc thất bại | Không lưu được log trước dữ liệu nhạy cảm | Chặn hoặc bảo đảm audit bền vững |
| Concurrent write | Hai PATCH cùng version | Không ghi đè trái hợp đồng concurrency |
| Admin override tùy ý | Header `X-Superuser=true` | Không bypass; chỉ policy break-glass riêng |

**Unit tests** kiểm tra policy theo từng action/role/object/context. **Integration tests** thực thi qua server/router/GraphQL/gRPC thật với database và dependency giả lập có kiểm soát; assert **không có side effect** khi DENY. Với asynchronous worker, cần quan sát cả hàng đợi, trạng thái job và artifact đã tạo.

### 12.1. Kiểm thử âm tính đặc biệt quan trọng

Đừng chỉ viết test “admin có quyền” và “viewer không có quyền”. Các ca `tenantId` không khớp, ID đoán được, field không hợp lệ, role hết hạn, policy timeout, hai request đồng thời và route cũ có giá trị lớn hơn trong việc phát hiện bypass thực tế. Nên chạy bằng identity khác nhau, tenant khác nhau và dữ liệu đủ đa dạng để tránh test vô tình dùng cùng owner.

## 13. Bài tập tình huống

Tenant `T1` có tài liệu `D42` private, draft, owner Lan. Bình là `editor` của T1 và collaborator `editor` trên D42. An là `viewer` ở T1. Tài liệu `D99` thuộc tenant `T2`. Backend có các route:

```text
PATCH  /tenants/:tenantId/documents/:id
DELETE /tenants/:tenantId/documents/:id
GET    /tenants/:tenantId/documents/:id
```

Mọi route đều chạy `requireAuthenticated`, nhưng PATCH handler có đoạn:

```ts
// Cố ý chứa lỗi để người học phân tích:
if (req.user.isEditor || req.body.ownerId === req.user.id) {
  await documents.updateById(req.params.id, req.body);
}
return res.sendStatus(204);
```

**Câu hỏi:**

1. Vì sao đây không phải một PEP đúng, dù có kiểm tra `isEditor`?
2. An có thể lợi dụng body `ownerId` như thế nào?
3. Bình có thể sửa tài liệu `D99` của tenant `T2` không nếu client gửi `tenantId=T2`?
4. Vì sao `documents.updateById()` và `req.body` có rủi ro?
5. Nếu PDP trả `DENY` nhưng DB vẫn update trước khi HTTP trả `403`, hệ thống đã enforce đúng chưa?
6. Sửa luồng xử lý ở mức thiết kế thế nào?

**Đáp án:**

1. `isEditor` chỉ là một thông tin role, chưa gắn **tenant, object, action, status**; còn `req.body.ownerId` hoàn toàn do client khai. Response luôn `204` còn làm sai lệch kết quả nếu không cập nhật.
2. An có thể tự gửi `ownerId=An` để nhánh `OR` cho phép, dù record DB chưa hề ghi An là owner.
3. **Không**. Membership `T1` và grant trên `D42` không áp cho `T2/D99`; server phải xác minh tài nguyên và scope.
4. `updateById()` thiếu tenant/resource constraints và việc truyền raw body có thể gây **mass assignment** cho `ownerId`, `tenantId`, ACL, classification. Phải dùng allowlist field và conditional update.
5. **Chưa**. Một response lỗi không xóa side effect đã xảy ra. Enforcement phải chặn **trước** thao tác và bảo vệ trạng thái tại commit.
6. Xác thực actor; tải membership và document trong tenant; lấy ACL/status từ server; ánh xạ action `document:update` cố định; gọi PDP; **return ngay nếu không PERMIT**; validate field; thực thi update nguyên tử theo tenant/version/điều kiện; ghi audit và trả đúng kết quả.

## 14. Checklist triển khai và ghi nhớ

Trước khi đưa một endpoint mới vào production, hãy tự kiểm tra:

1. **Có action cụ thể chưa?** Không dùng một `authenticated=true` hoặc role `admin` chung cho mọi operation.
2. **Có điểm thực thi ở server chưa?** Client-side guard chỉ hỗ trợ UX; service/worker phải chặn request trực tiếp.
3. **Subject và thuộc tính có đáng tin không?** Actor/session, role, tenant, resource owner, MFA và policy đều từ nguồn được xác minh.
4. **Đã kiểm tra function + object + field cần thiết chưa?** Không suy từ một permission đọc ra permission ghi.
5. **Đường dữ liệu và side effect có được bảo vệ chưa?** Không tiết lộ thông tin trước PEP, không enqueue job trước khi kiểm tra.
6. **Deny by default/fail closed có đúng không?** PDP/PIP lỗi, action chưa khai báo, thiếu grant hoặc hết hạn đều không được mở quyền.
7. **Có bảo vệ concurrency/revocation chưa?** Resource, membership, ACL hoặc policy có thể đổi giữa check và commit.
8. **Các entry point khác đã được kiểm thử chưa?** REST cũ, GraphQL, gRPC, WebSocket, export, worker và cache.
9. **Audit có phản ánh trạng thái thật chưa?** Phân biệt decision với DB commit, không log secret, xử lý nghĩa vụ bền vững.
10. **Test âm tính có xác nhận không side effect chưa?** Dùng actor/tenant/object khác nhau, role bị revoke và mô phỏng timeout/race.

**Ghi nhớ trọng tâm:**

- **Authorization chỉ bảo vệ hệ thống khi PERMIT/DENY được cưỡng chế trên server** tại nơi dữ liệu được đọc hoặc thao tác được thực hiện.
- **Authentication không thay thế authorization**; RBAC cung cấp quyền nền, ABAC/ACL/tenant/field policy tiếp tục giới hạn từng action và tài nguyên.
- **Không tin client về quyền**, kể cả `isAdmin`, owner, tenant, MFA hoặc action; phải lấy chủ thể, đối tượng và ngữ cảnh từ nguồn có thẩm quyền.
- **Không có PERMIT hợp lệ thì không thực thi**, kể cả policy timeout, dữ liệu PIP lỗi hoặc action chưa có mapping. Mọi đường vòng phải được bảo vệ.
- **Kiểm tra trước thao tác là cần nhưng chưa luôn đủ**: transaction, conditional update, version fence, audit và revocation bảo vệ lúc side effect thực sự xảy ra.
- **Bảo vệ phải xuyên suốt REST, GraphQL, RPC, stream, job, cache và dữ liệu dẫn xuất**; kiểm thử cả kết quả trả về lẫn trạng thái database sau request bị từ chối.
