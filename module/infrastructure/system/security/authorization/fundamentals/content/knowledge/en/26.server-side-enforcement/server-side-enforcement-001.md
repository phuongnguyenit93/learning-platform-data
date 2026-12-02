# Không tin client-side check — Phân quyền phải được thực thi tại server

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **ẩn nút, vô hiệu hóa form, chặn navigation hoặc kiểm role bằng JavaScript ở client không phải là authorization đáng tin**.
2. Xác định **trust boundary** giữa browser/mobile client, mạng, API, service, database và worker; phân biệt **authentication** (ai đang gọi) với **authorization** (được làm gì trên đối tượng nào).
3. Thiết kế **PEP server-side** để kiểm **subject – action – resource – context**, bao gồm RBAC, ABAC, ownership, tenant, field và trạng thái nghiệp vụ.
4. Ngăn **Broken Function Level Authorization (BFLA)**, **Broken Object Level Authorization (BOLA/IDOR)**, mass assignment, request giả mạo, bypass qua GraphQL/bulk/worker và lỗi TOCTOU.
5. Viết policy, handler, SQL conditional update và kiểm thử bảo mật với nguyên tắc **deny by default / fail closed**, không coi UI hoặc một response HTTP là bằng chứng đủ về tính đúng đắn.

## 1. Câu cốt lõi: client có thể bị điều khiển bởi người gọi

Trong hệ thống web/mobile, giao diện chạy trên thiết bị của người dùng. Người dùng có thể xem, sửa hoặc tự tạo request gửi tới server mà **không cần bấm đúng nút trên giao diện**.

Vì vậy:

> **Client-side authorization check chỉ có giá trị hỗ trợ trải nghiệm người dùng; quyền thực thi action phải được server quyết định và enforce.**

Một trình duyệt có thể không hiển thị nút **Xóa tài liệu**, nhưng nếu endpoint `DELETE /documents/D-101` chấp nhận request của người không có quyền thì hệ thống vẫn có lỗ hổng.

### Ví dụ dễ hình dung

Giả sử:

- Minh là `viewer` tại tenant `T-A`, có quyền xem tài liệu `D-A1`.
- Lan là `editor` và là owner của `D-A1`.
- Tài liệu `D-B9` thuộc tenant `T-B`.
- UI chỉ hiện nút **Chỉnh sửa** cho Lan.

Nếu Minh gửi trực tiếp request:

~~~http
PATCH /api/documents/D-A1 HTTP/1.1
Content-Type: application/json
Cookie: session=<valid-session-cookie>

{"title":"Đã sửa trái quyền"}
~~~

Server phải kiểm role, resource, tenant, owner và trạng thái, rồi **không thực hiện PATCH** khi Minh không có Permit. Ẩn nút trong UI không can thiệp được vào request tự tạo này.

Tương tự, nếu Minh biết ID `D-B9` và thử:

~~~http
GET /api/documents/D-B9 HTTP/1.1
Cookie: session=<valid-session-cookie>
~~~

server phải giới hạn truy xuất theo **tenant và object-level policy**, không chỉ xác nhận session hợp lệ.

## 2. Authentication không đồng nghĩa authorization

| Kiểm soát | Trả lời câu hỏi | Ví dụ | Vì sao chưa đủ? |
| --- | --- | --- | --- |
| **Authentication** | Ai gọi? | Session chứng minh actor là Minh | Minh chưa chắc được sửa tài liệu |
| **Function-level authorization** | Có thể yêu cầu action này? | Role `editor` có `document.update` | Editor không nhất thiết được sửa mọi document |
| **Object-level authorization** | Có quyền với đúng object không? | Owner hoặc project grant hợp lệ | Không tự cho sửa mọi field/status |
| **Tenant isolation** | Resource thuộc tổ chức nào? | Document thuộc `T-A` | Role ở `T-B` không chuyển sang `T-A` |
| **Field-level authorization** | Đọc/sửa field nào? | `title` được đọc, `riskNote` bị giới hạn | Permit đọc document không mở mọi cột |
| **Context/ABAC** | Điều kiện hiện tại có đạt? | Draft, step-up, purpose, case | Một Permit trước đó có thể đã hết hạn |
| **Enforcement** | Server thực sự làm gì? | Không chạy UPDATE nếu không Permit | UI không có khả năng bảo vệ database |

Mã định danh user trong token hợp lệ không có nghĩa user là chủ sở hữu mọi tài nguyên có ID được đưa vào URL.

### Một phép kiểm đầy đủ hơn

~~~text
PERMIT document.update IF
  authenticated(subject)
  AND activeMembership(subject, document.tenantId)
  AND verifiedTenantContext == document.tenantId
  AND roleGrants(subject, document.tenantId, document.update)
  AND document.ownerId == subject.id
  AND document.status == draft
  AND mandatoryObligationsSatisfied

ELSE: không thực thi.
~~~

Đây là **policy minh họa** để học. Một sản phẩm khác có thể cho phép editor sửa theo project relation thay vì owner, hoặc yêu cầu phê duyệt riêng; điều bắt buộc là server phải thực hiện **policy thực tế**, không dùng quyết định do client cung cấp.

## 3. Trust boundary: dữ liệu nào không đáng tin?

**Client → network → edge/API → service → database/queue** là chuỗi xử lý có nhiều ranh giới tin cậy. Client có thể là:

- Browser SPA hoặc server-rendered UI có JavaScript.
- Ứng dụng mobile, desktop, extension hoặc command-line client.
- Tích hợp đối tác gọi HTTP/gRPC.
- Script phát request trực tiếp bằng công cụ HTTP.
- Thiết bị bị mất, máy bị nhiễm mã độc hoặc phiên làm việc bị chiếm đoạt.

**Mọi giá trị điều khiển được từ client là dữ liệu đầu vào để xác minh, không tự là chứng cứ cấp quyền.**

| Giá trị | Có thể đến từ đâu? | Cách server nên xử lý |
| --- | --- | --- |
| `userId` | JSON body, query, header | Lấy actor thật từ session/token đã xác minh |
| `role` / `isAdmin` | UI state, localStorage, form | Nạp effective role/permission từ nguồn IAM đáng tin |
| `tenantId` | Path, subdomain, header | Coi là candidate; xác minh membership và tenant resource thật |
| `resourceId` | URL, GraphQL argument | Resolve resource đã scope và đánh giá object-level |
| `ownerId` | Hidden form field | Lấy từ bản ghi resource đáng tin |
| `status` | Body/điều khiển trạng thái | Kiểm workflow hiện hành; chặn đổi trạng thái trái permission |
| `allowedFields` | UI schema, body | Server tự xây dựng allowlist theo policy |
| `purpose` / `caseId` | Browser gửi | Kiểm case/purpose thực, đúng actor, resource, tenant và TTL |
| `approved` / `stepUpVerified` | Toggle hoặc header tùy ý | Chỉ tin workflow/identity service đã xác thực |
| `permissionDecision` | Claim từ request body | Server/PDP đánh giá; không tin `{"allow":true}` |

**Ngoại lệ có kiểm soát:** Một token/claim đã được xác thực chữ ký và audience có thể là **đầu vào đáng tin theo hợp đồng** ở mức nhất định. Tuy vậy, một claim `role=editor` cũ vẫn có thể không phản ánh membership hiện tại hoặc quyền object; phải thiết kế freshness/revocation và không cho claim tự mở mọi tài nguyên.

### Đừng tự tin sai vào “client nội bộ”

Frontend do đội kỹ thuật công ty xây dựng không có nghĩa request luôn đi qua đúng flow UI. Kể cả mobile app đã ký, source code có thể bị phân tích; người dùng có thể dùng proxy, script riêng hoặc thiết bị đã được sửa đổi. **App attestation, TLS, CORS hoặc checksum JavaScript không thay thế kiểm quyền đối tượng tại server.**

## 4. Những client-side check hữu ích nhưng không đủ

### 4.1. Ẩn nút theo role

~~~tsx
// Hữu ích cho UX, KHÔNG phải enforcement.
function DocumentToolbar({ canUpdate }: { canUpdate: boolean }) {
  return (
    <div>
      {canUpdate && <button>Edit document</button>}
    </div>
  );
}
~~~

Nếu user tự gửi `PATCH /documents/:id`, component không chạy. Backend vẫn phải kiểm `document.update`.

### 4.2. Route guard trong SPA

~~~ts
// UX guard: chặn điều hướng giao diện, không chặn API.
if (!uiState.permissions.includes("admin.settings.update")) {
  navigate("/forbidden");
}
~~~

User vẫn có thể gọi endpoint quản trị qua request khác. Route guard hữu ích để tổ chức navigation và giảm lỗi sử dụng, nhưng **không bảo vệ command handler hoặc database**.

### 4.3. Disabled input và hidden field

~~~html
<input name="ownerId" value="user-minh" disabled>
<input type="hidden" name="tenantId" value="T-A">
~~~

Một request HTTP có thể chứa `ownerId` và `tenantId` tùy ý, dù form không cho sửa. Server phải dùng **schema allowlist** và từ chối field điều khiển quyền nếu không đúng action. `disabled` và `hidden` chỉ quyết định cách trình duyệt hiển thị/gửi form thông thường.

### 4.4. Kiểm validation trên browser

~~~ts
// Hữu ích để báo lỗi sớm cho người dùng.
if (amount <= 1_000_000) {
  enableSubmitButton();
}
~~~

Giới hạn tiền, permission phê duyệt và separation of duties phải được tính tại server từ **amount, currency, approver và resource thật**. Không chấp nhận một số tiền hay một cờ “đã kiểm giới hạn” do client cung cấp làm quyết định.

### 4.5. Lấy quyền từ `localStorage`

~~~ts
const isAdmin = localStorage.getItem("role") === "admin";
~~~

Người dùng có thể chỉnh localStorage. Giá trị này có thể giúp quyết định UI được trình bày thế nào **sau khi dữ liệu quyền đã được fetch từ server**, nhưng không được gửi lên như authority cấp quyền.

## 5. Các dạng bypass điển hình

| Lỗ hổng | Kịch bản | Server phải kiểm |
| --- | --- | --- |
| **BFLA** | Viewer gọi trực tiếp endpoint admin bị ẩn | Permission cho action/function |
| **BOLA/IDOR** | User thay `D-A1` bằng `D-B1` | Object ownership/relation + tenant |
| **Mass assignment** | Body thêm `ownerId`, `role`, `status` | Allowlist field và action riêng |
| **Horizontal privilege escalation** | Editor đọc tài liệu cùng tenant nhưng ngoài project/owner | Object-level scope |
| **Vertical privilege escalation** | Viewer gọi chức năng admin | Role/permission + SoD |
| **Cross-tenant access** | Token `T-A` gọi resource `T-B` | Tenant của resource và membership thật |
| **Field exposure** | API trả toàn bộ ORM entity dù UI ẩn salary | Field projection server-side |
| **Workflow bypass** | Gọi `approve` không qua màn hình review | Status/approval/SoD tại server |
| **Bulk bypass** | Một item hợp lệ khiến cả batch được xử lý | Policy từng item |
| **Worker bypass** | Export job chạy với service account toàn quyền | Propagate actor scope và revalidate |
| **Cache bypass** | Dùng lại response admin cho viewer | Cache theo authz context, invalidation |
| **CSRF** | Browser tự gửi request có cookie trong ngữ cảnh xấu | CSRF protections và authorization cùng tồn tại |

Đặc biệt, **CORS không phải authorization**. CORS quy định trình duyệt nào được JavaScript đọc phản hồi xuyên origin trong điều kiện nhất định; nó không chặn mọi client hoặc tự xác minh role, owner, tenant. **CSRF protection** bảo vệ một lớp giả mạo request dựa trên cookie/session, nhưng không cho phép bỏ kiểm quyền với request đã vượt qua CSRF.

## 6. Sơ đồ kiến trúc server-side enforcement

~~~mermaid
flowchart TD
    C["Browser / Mobile / Script"] -->|"Request: id, action, payload"| G["Gateway / API"]
    G --> A["Authentication: verify caller"]
    A --> E["PEP: xác định canonical action"]
    E --> R["Resolve resource từ DB"]
    E --> I["PIP: roles/membership/relations/context"]
    R --> D["PDP: evaluate policy"]
    I --> D
    D --> Q{"Final Permit đúng scope?"}
    Q -->|"Không"| X["Deny; không side effect"]
    Q -->|"Có"| O["Enforce obligations + payload allowlist"]
    O --> W["Business service / conditional transaction"]
    W --> S["Authorized response DTO + audit"]
~~~

**PEP (Policy Enforcement Point)** phải có trên các đường thực thi action; PDP (Policy Decision Point) tính quyết định; PIP (Policy Information Point) cung cấp dữ liệu cần để tính quyền; PAP (Policy Administration Point) quản lý policy và version.

Không nên chỉ đặt PEP ở một route giao diện, vì một method service có thể được gọi trực tiếp từ worker, GraphQL, cron hoặc endpoint khác.

### Các vị trí PEP thường gặp

| Vị trí | Có ích | Giới hạn |
| --- | --- | --- |
| API gateway | Authentication, rate limit, permission thô theo route | Thường không biết owner/resource/status chi tiết |
| HTTP route middleware | Xác thực, tenant context, action mapping | Dễ bỏ qua khi có handler khác hoặc gọi service trực tiếp |
| Business service | Hiểu domain command và object constraints | Phải có cách nhận principal/context đáng tin |
| Database conditional DML/RLS | Phòng vệ theo row/tenant/state tại điểm lưu | Không tự hiểu tất cả rule nghiệp vụ, step-up, case |
| Worker/job handler | Bảo vệ action không qua HTTP | Phải nạp/revalidate subject và policy, không mượn service privilege |
| Frontend UI | UX, navigation, che nút không phù hợp | **Không phải ranh giới bảo mật** |

Khuyến nghị kiến trúc: **kiểm permission ở ranh giới API lẫn business operation nhạy cảm**, bảo vệ điều kiện có thể thay đổi ở điểm ghi và dùng tầng DB để giảm thiểu lỗi. Không biến việc lặp check vô tổ chức thành nguồn bất nhất; cần một policy/canonical action mapping dùng chung.

## 7. Chọn canonical action ở server

Client nên yêu cầu một endpoint/command cụ thể; server quyết định action tương ứng.

~~~text
GET    /documents/:id             -> document.read
PATCH  /documents/:id/content     -> document.updateContent
POST   /documents/:id/approve     -> document.approve
POST   /documents/:id/export      -> document.export
POST   /documents/:id/transfer    -> document.transferOwnership
~~~

Đừng cho client gửi `{"action":"document.read"}` vào endpoint có hiệu ứng approve và để PDP đánh giá theo action tự khai. Action phải được ánh xạ **từ route/operation/domain command tại server**.

### Function và object không thay thế nhau

Ví dụ role `approver` có permission `document.approve`. Nhưng một tài liệu có thể:

- Không cùng tenant.
- Do chính approver tạo, vi phạm SoD.
- Chưa ở trạng thái `pending`.
- Thuộc project ngoài phạm vi approver.
- Có approval case hết hạn hoặc policy mới.

**Permit cho chức năng không phải Permit cho mọi đối tượng.** Khi PEP kiểm action, phải xác định **resource cụ thể** và context, không dùng `if (isApprover) approve(id)`.

## 8. Server phải lấy dữ kiện quyền từ nguồn tin cậy

Ví dụ một handler nhận:

~~~json
{
  "documentId": "D-A1",
  "tenantId": "T-A",
  "ownerId": "user-minh",
  "role": "editor",
  "approved": true,
  "title": "Bản cập nhật"
}
~~~

Thay vì tin mọi field:

1. Actor ID lấy từ session/token đã kiểm chữ ký, audience, issuer, expiry và bảo vệ CSRF/session phù hợp.
2. Document được nạp từ database bằng ID cùng tenant scope đã xác minh.
3. `ownerId`, `createdBy`, `status`, `tenantId` và version lấy từ record thật.
4. Membership và role/permission lấy từ IAM/DB/PIP đúng tenant.
5. Approval/case/step-up lấy từ workflow/identity service, không lấy `approved=true`.
6. `title` là input nội dung **cần validate**, không phải authority.
7. PDP đánh giá chính sách dựa trên các facts đã được xác minh.
8. PEP chỉ ghi những field đã allowlist và được Permit.

### Selected tenant có thể do client yêu cầu — nhưng phải xác minh

User có thể là thành viên của nhiều tenant. UI cho phép chọn `T-A` hay `T-B`, nhưng lựa chọn tenant là **candidate**. Server phải xác minh user có membership active trong tenant được chọn và **tenant của target resource** cũng khớp, trừ khi có policy cross-tenant grant riêng.

### Dữ liệu từ token là snapshot

Token có thể chứa role đã được ký tại T1 nhưng bị thu hồi lúc T2. Chính sách độ mới phải quy định cách kiểm phiên bản, TTL, introspection hay session revocation. Với action nguy hiểm (role grant, fund transfer, approval), thường cần kiểm current authority sát thời điểm thực thi.

## 9. Thiết kế một policy quyết định thuần bằng TypeScript

Sau đây là **ví dụ học tập không phụ thuộc framework**. Giả định đối tượng đầu vào đã được nạp/validate bởi thành phần server đáng tin.

### Model actor, membership, document và context

~~~ts
type Action =
  | "document.read"
  | "document.updateContent"
  | "document.approve"
  | "document.export";

type Role = "viewer" | "editor" | "approver";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  title: string;
  status: "draft" | "pending" | "approved";
  classification: "normal" | "restricted";
  version: number;
  // Field nội bộ không xuất trực tiếp ra view.
  riskNote: string | null;
};

type VerifiedContext = {
  tenantId: string;
  stepUpVerified: boolean;
  mandatoryAuditAvailable: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const ROLE_PERMISSIONS: Readonly<Record<Role, readonly Action[]>> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.updateContent"],
  approver: ["document.read", "document.approve"]
};
~~~

### Policy deny-by-default

~~~ts
function decideDocumentAccess(input: {
  actor: Actor;
  action: string;
  membership: Membership | null;
  document: DocumentRecord;
  context: VerifiedContext;
}): Decision {
  const { actor, action, membership, document, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny",
    reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active" ||
      context.tenantId !== document.tenantId) {
    return deny("TENANT_OR_MEMBERSHIP_MISMATCH");
  }

  if (action !== "document.read" &&
      action !== "document.updateContent" &&
      action !== "document.approve") {
    // Export và mọi action chưa có explicit Allow đều bị chặn.
    return deny("NO_EXPLICIT_ALLOW_FOR_ACTION");
  }

  const hasFunctionPermission = membership.roles.some(role =>
    ROLE_PERMISSIONS[role]?.includes(action) === true
  );
  if (!hasFunctionPermission) return deny("MISSING_FUNCTION_PERMISSION");

  if (action === "document.read") {
    if (document.classification === "restricted" &&
        (document.ownerId !== actor.id || !context.stepUpVerified)) {
      return deny("RESTRICTED_READ_NOT_ALLOWED");
    }
    return { effect: "Permit", ruleId: "document-read.v1" };
  }

  if (action === "document.updateContent") {
    if (document.ownerId !== actor.id) return deny("NOT_OWNER");
    if (document.status !== "draft") return deny("NOT_DRAFT");
    return { effect: "Permit", ruleId: "update-owned-draft.v1" };
  }

  if (action === "document.approve") {
    if (document.status !== "pending") return deny("NOT_PENDING");
    if (document.createdBy === actor.id) return deny("SELF_APPROVAL");
    if (!context.stepUpVerified) return deny("STEP_UP_REQUIRED");
    if (!context.mandatoryAuditAvailable) {
      return deny("MANDATORY_AUDIT_UNAVAILABLE");
    }
    return { effect: "Permit", ruleId: "approve-independent.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Giới hạn của code mẫu:**

- `context.tenantId` phải là **tenant context đã xác minh ở server**, không phải header client chưa kiểm.
- `membership.roles` phải là role active có scope và version đáng tin, không phải localStorage.
- `document` phải được nạp từ repository, không dựng từ body.
- Role permission ở đây là mapping tĩnh để giải thích; hệ thống thực có thể dùng catalog/PAP với version.
- Rule đọc restricted của ví dụ đơn giản chỉ xét owner + step-up; sản phẩm thực phải bổ sung purpose/case/field policy phù hợp.
- `mandatoryAuditAvailable` chỉ thể hiện một điều kiện quyết định; **PEP còn phải thực hiện nghĩa vụ audit**, không đủ khi flag là true nhưng audit không ghi được.
- Một Permit tại thời điểm kiểm **không thay thế điều kiện tại transaction/commit** nếu resource hoặc quyền có thể đổi.

### Policy là một hàm điều kiện, không phải một boolean client có thể sửa

Đừng thiết kế backend như sau:

~~~ts
// KHÔNG AN TOÀN: caller tự khai kết quả kiểm quyền.
if (request.body.canEdit === true) {
  await repository.updateDocument(request.params.id, request.body);
}
~~~

Thay vào đó, lấy actor và resource từ nguồn tin cậy, gọi `decideDocumentAccess` hoặc PDP đáng tin, rồi thực thi **chỉ những thay đổi được phép**.

## 10. PEP tại HTTP handler

Một handler nên:

1. Xác thực actor.
2. Resolve tenant context đã xác minh.
3. Tìm resource đúng tenant/ID từ repository.
4. Nạp membership, role, quan hệ/owner và context đáng tin.
5. Gọi PDP/policy với **canonical action**.
6. Nếu Permit, validate payload và enforce obligations.
7. Ghi bằng transaction/conditional update; trả DTO được phép.
8. Audit quyết định và kết quả thực thi, xử lý lỗi không fail-open.

### Ví dụ đọc document

~~~ts
async function getDocument(request: Request, documentId: string) {
  // Các thành phần auth/db/pip/response ở đây là API minh họa.
  const actor = await requireAuthenticatedActor(request);
  const tenantId = await resolveVerifiedTenantContext(actor, request);

  let document: DocumentRecord | null;
  let membership: Membership | null;
  try {
    document = await db.findDocumentInTenant(documentId, tenantId);
    if (!document) return notFound();
    membership = await pip.loadMembership(actor.id, tenantId);
  } catch {
    return serviceUnavailable(); // Không có Permit nếu thiếu dữ kiện.
  }

  const decision = decideDocumentAccess({
    actor: { id: actor.id, authenticated: true },
    action: "document.read",
    membership,
    document,
    context: {
      tenantId,
      stepUpVerified: actor.verifiedFreshStepUp,
      mandatoryAuditAvailable: true
    }
  });

  if (decision.effect !== "Permit") {
    await auditDeniedAttemptBestEffort({
      actorId: actor.id,
      action: "document.read",
      tenantId,
      resourceId: documentId,
      reasonCode: decision.reasonCode
    });
    return notFoundOrForbidden();
  }

  return ok(toAuthorizedDocumentView(document));
}

function toAuthorizedDocumentView(document: DocumentRecord) {
  return {
    id: document.id,
    title: document.title,
    status: document.status
  };
}
~~~

Với danh sách field nhạy cảm, cần projection/DTO theo field-level policy chứ không mặc định chỉ một DTO chung là đủ. `riskNote` được cố ý **không đưa vào response** để minh họa allowlist. Trong sản phẩm thật, policy có thể trả thêm obligation mask/audit cho từng field.

### Vì sao nên tìm document theo tenant?

`db.findDocumentInTenant(id, tenantId)` phải thực sự query **cả ID và tenant** (không chỉ lấy ID rồi serialize object trước khi xét quyền). Điều này giảm rủi ro xem nhầm dữ liệu tenant khác và giúp hạn chế lộ sự tồn tại object.

**Không trả raw exception hoặc metadata bí mật** cho caller khi object không tồn tại/không được phép. Có thể chọn `403` hoặc `404` theo hợp đồng API, miễn không tiết lộ ngoài quyền.

## 11. Payload validation và chống mass assignment

Ngay cả khi actor có permission `document.updateContent`, họ **không tự có quyền** thay `ownerId`, `tenantId`, `status` hoặc `riskNote`.

### Input độc hại minh họa

~~~json
{
  "title": "Tiêu đề mới",
  "ownerId": "user-attacker",
  "tenantId": "T-B",
  "status": "approved",
  "riskNote": "xóa cảnh báo nội bộ"
}
~~~

**Không an toàn:**

~~~ts
// ORM update bằng mọi key trong body tạo lỗ hổng mass assignment.
await db.document.update({
  where: { id: params.id },
  data: request.body
});
~~~

### Cho phép chỉ trường nội dung được sửa

~~~ts
type EditableDocumentPatch = {
  title: string;
};

function parseEditableDocumentPatch(body: unknown): EditableDocumentPatch {
  if (typeof body !== "object" || body === null ||
      Array.isArray(body)) {
    throw new Error("INVALID_BODY");
  }

  const record = body as Record<string, unknown>;
  const keys = Object.keys(record);
  if (keys.length !== 1 || keys[0] !== "title") {
    throw new Error("UNSUPPORTED_FIELDS");
  }
  if (typeof record.title !== "string" ||
      record.title.trim().length === 0 ||
      record.title.length > 200) {
    throw new Error("INVALID_TITLE");
  }
  return { title: record.title.trim() };
}
~~~

**Validation kiểu và permission là hai việc khác nhau.** Hàm này loại bỏ field không hỗ trợ, nhưng **không chứng minh** actor được sửa title. Chỉ gọi repository sau khi server đánh giá policy cho actor và resource thật.

Một endpoint `document.approve` nên nhận payload riêng (ví dụ reason có giới hạn) và thực hiện state transition có SoD; không dùng PATCH nội dung chung để nhận `{"status":"approved"}`.

## 12. SQL: ràng buộc tenant và role tại điểm ghi

Một mẫu lược đồ PostgreSQL tối giản:

~~~sql
CREATE TABLE tenant_memberships (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    created_by TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft','pending','approved')),
    classification TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE tenant_role_assignments (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    role_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'revoked')),
    PRIMARY KEY (tenant_id, user_id, role_id),
    FOREIGN KEY (tenant_id, user_id)
      REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL,
    permission_id TEXT NOT NULL,
    PRIMARY KEY (role_id, permission_id)
);
~~~

### Không dùng ID-only update

~~~sql
-- SAI: không giới hạn tenant, owner, role, status, version.
UPDATE documents SET title = :title
WHERE id = :document_id;
~~~

Một conditional update tốt hơn:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS a
      ON a.tenant_id = m.tenant_id
     AND a.user_id = m.user_id
    JOIN role_permissions AS rp
      ON rp.role_id = a.role_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
      AND a.status = 'active'
      AND rp.permission_id = 'document.updateContent'
  )
RETURNING d.tenant_id, d.id, d.version;
~~~

Tất cả tham số phải được truyền bằng **parameterized query**, không nối chuỗi SQL từ body. `:verified_tenant_id` đến từ context đã xác minh, `:authenticated_actor_id` từ principal đã xác thực, `:validated_title` từ schema validation.

**Nếu UPDATE trả 0 row, không được báo thành công.** Có thể resource không tồn tại, không thuộc tenant, quyền đã bị thu hồi, owner/status/version không còn khớp; cách biểu diễn `403`/`404`/`409` phải theo chính sách tránh lộ thông tin.

### Không phải mọi race đều được giải quyết bởi một WHERE

Conditional DML hạn chế TOCTOU, nhưng khi membership hoặc role thay đổi trong **transaction đồng thời**, mức cô lập, locking hoặc version policy vẫn quyết định quyền có thể bị stale bao lâu. Nếu yêu cầu revoke quyền có hiệu lực trước commit, cần thiết kế cách serialize thay đổi quyền với action tương ứng.

Đặc biệt, điều kiện role trong SQL **không tự thực thi** các ràng buộc ngoài database như step-up, case, device trust hoặc external approval; chúng phải được kiểm bằng transaction/protocol đủ nhất quán theo rủi ro.

## 13. Approval là action riêng, không phải update field tự do

Giả sử role `approver` được phép duyệt document `pending` nhưng không phải người tạo.

~~~sql
UPDATE documents AS d
SET status = 'approved',
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.status = 'pending'
  AND d.created_by <> :authenticated_actor_id
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS a
      ON a.tenant_id = m.tenant_id
     AND a.user_id = m.user_id
    JOIN role_permissions AS rp
      ON rp.role_id = a.role_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = :authenticated_actor_id
      AND m.status = 'active'
      AND a.status = 'active'
      AND rp.permission_id = 'document.approve'
  )
RETURNING d.id, d.status, d.version;
~~~

Câu lệnh cho thấy **SoD, trạng thái, role và tenant** cần ràng buộc ở điểm ghi. Nó **chưa thay thế** kiểm step-up, project relationship, document classification, approval case hoặc nghĩa vụ audit của chính sách thực tế.

Không dùng `document.updateContent` để sửa trực tiếp trạng thái `approved`; đó là **Broken Function Level Authorization** nếu action yêu cầu permission riêng.

## 14. PEP cho command ghi: decision và execution phải gắn nhau

~~~ts
async function patchDocumentTitle(request: Request, documentId: string) {
  const actor = await requireAuthenticatedActor(request);
  const tenantId = await resolveVerifiedTenantContext(actor, request);

  let doc: DocumentRecord | null;
  let membership: Membership | null;
  try {
    doc = await db.findDocumentInTenant(documentId, tenantId);
    if (!doc) return notFound();
    membership = await pip.loadMembership(actor.id, tenantId);
  } catch {
    return serviceUnavailable();
  }

  const decision = decideDocumentAccess({
    actor: { id: actor.id, authenticated: true },
    action: "document.updateContent",
    membership,
    document: doc,
    context: {
      tenantId,
      stepUpVerified: false,
      mandatoryAuditAvailable: true
    }
  });
  if (decision.effect !== "Permit") return forbidden();

  const patch = parseEditableDocumentPatch(await request.json());
  const updated = await db.updateDocumentTitleConditionally({
    tenantId,
    documentId: doc.id,
    actorId: actor.id,
    expectedVersion: doc.version,
    title: patch.title
  });
  if (!updated) return conflictOrNotFound();

  return ok(toAuthorizedDocumentView(updated));
}
~~~

Đây là **pseudocode minh họa**, không phải mã có thể chạy độc lập: các hàm auth, DB, PIP, response phải được cài đặt trong project. `updateDocumentTitleConditionally` phải enforce đúng các điều kiện trong SQL hoặc tương đương và bảo đảm không có đường code khác viết vượt quyền.

**Điều quan trọng:** Một `Permit` là kết quả quyền tại một thời điểm; `updated` là kết quả commit. Audit không được ghi “đã sửa thành công” nếu conditional update trả 0 row hoặc transaction rollback.

## 15. Trả response theo allowlist, không serialize ORM entity

Ngay cả khi PEP đã cho đọc document, response vẫn phải tuân thủ **field-level authorization**.

~~~ts
// KHÔNG AN TOÀN nếu entity có dữ liệu nhạy cảm.
return res.json({ ...documentFromDatabase });

// TỐT HƠN: DTO server xây theo policy.
return res.json({
  id: documentFromDatabase.id,
  title: documentFromDatabase.title,
  status: documentFromDatabase.status
});
~~~

Ví dụ database có trường `riskNote`, `bankAccount` hoặc `privateMetadata`. Một UI không hiển thị chúng **không có nghĩa** các trường ấy an toàn khi được gửi xuống browser. Người dùng có thể mở Network tab, đọc JSON, bộ nhớ client hoặc cache.

### Khi thêm field mới

Nếu developer thêm `secretKeyReference` vào entity, một handler trả `{...entity}` có thể vô tình làm lộ field đó ngay ngày deploy. **Default-deny projection** tránh lộ field mới: DTO phải được sửa và policy phải được review trước khi field mới xuất hiện.

### Mask không phải read toàn bộ

Nếu UI chỉ hiển thị bốn ký tự cuối của tài khoản, server phải tạo projection/masking trước khi trả. Không gửi full account cho client và dùng CSS/JavaScript đặt dấu `*`. Mọi masking và field selection có thể là **obligations** cần thực hiện ở PEP.

## 16. Không được “fail open” khi kiểm quyền lỗi

Một anti-pattern:

~~~ts
// KHÔNG AN TOÀN: PDP lỗi thì cho qua.
let allowed = true;
try {
  allowed = await authorizationService.canUpdate(actor, document);
} catch (err) {
  log.warn(err);
}
if (allowed) await updateDocument();
~~~

Khi PDP timeout, biến `allowed` vẫn là `true`. Đây là **fail-open**.

### Dùng kết quả Permit tường minh

~~~ts
type RemoteDecision =
  | { effect: "Permit"; policyVersion: string }
  | { effect: "Deny"; reasonCode: string }
  | { effect: "NotApplicable" }
  | { effect: "Indeterminate" };

async function requirePermitForOperation(
  requestContext: TrustedRequestContext,
  action: string,
  resourceId: string
): Promise<void> {
  let decision: RemoteDecision;
  try {
    decision = await pdp.evaluate({
      principal: requestContext.principal,
      action,
      resourceId,
      tenantId: requestContext.verifiedTenantId
    });
  } catch {
    throw new AuthorizationUnavailableError();
  }

  if (decision.effect !== "Permit") {
    throw new AccessDeniedError();
  }
}
~~~

`TrustedRequestContext` và các exception ở đây là interface minh họa, không phải SDK thực có sẵn. Trong hệ thống thực, PEP còn phải xác minh **binding của quyết định**: Permit được ký/xác thực hoặc nhận qua kênh tin cậy, đúng actor, action, resource, tenant, context, policy version và thời hạn, không phải một object `{"effect":"Permit"}` do client tự gửi.

### Ma trận lỗi và hành vi

| Trường hợp | Quyết định an toàn | Lưu ý |
| --- | --- | --- |
| Không đăng nhập | Không thực thi, thường `401` | Không suy actor từ body |
| Role thiếu permission | Không thực thi, thường `403` | Có thể dùng `404` để hạn chế lộ object |
| Object ngoài tenant | Không thực thi | Không tiết lộ owner/tenant khác |
| PDP trả `Deny` | Không thực thi | Có thể audit reasonCode nội bộ |
| PDP trả `NotApplicable` | Không thực thi | Không có rule Allow |
| PDP trả `Indeterminate` | Không thực thi | Không có quyết định đáng tin |
| PDP/PIP timeout | Không thực thi, có thể `503` | Không dùng default Permit |
| Audit/masking obligation thất bại | Không thực thi phần phụ thuộc obligation | Permit chưa đủ điều kiện |
| Permit nhưng UPDATE 0 row | Không báo thành công | Có thể conflict/không còn quyền |
| Commit xong nhưng response bị mất | Cần idempotency/reconciliation | Không suy từ HTTP timeout rằng DB rollback |

**Fail closed không đồng nghĩa cứ trả HTTP 403 cho mọi lỗi.** Mã phản hồi có thể phân biệt sự cố hệ thống và việc không có quyền, nhưng tuyệt đối **không được thực thi action khi chưa có Permit đáng tin**.

## 17. CORS, CSRF, TLS và token: hỗ trợ, không thay thế authorization

### CORS

**Cross-Origin Resource Sharing** chủ yếu là cơ chế của browser để kiểm soát việc JavaScript trên một origin truy cập response từ origin khác. Một script CLI, service hay client tùy biến không bắt buộc cư xử như browser. CORS được cấu hình đúng **không chặn** viewer gọi API chính chủ bằng credential hợp lệ nhưng thiếu permission.

### CSRF

Khi API dựa vào cookie/session tự động được browser gửi, CSRF có thể khiến một trang không đáng tin kích hoạt request thay mặt user. Các kiểm soát như `SameSite`, CSRF token, kiểm tra `Origin`, thiết kế method và session phù hợp có thể quan trọng. **Một request vượt qua CSRF check vẫn cần object/function authorization**; ngược lại, kiểm role không giải quyết tất cả nguy cơ CSRF.

### TLS/mTLS

TLS bảo vệ tính bí mật và toàn vẹn trên đường truyền khi được cấu hình đúng. mTLS có thể xác thực service gọi service khác. Nhưng **xác thực service A không tự cho service A sửa mọi resource**; phải xét quyền nghiệp vụ hoặc delegation scope của actor mà service đại diện.

### JWT hoặc access token

Một token được ký hợp lệ có thể mang:

~~~json
{
  "sub": "user-minh",
  "aud": "document-api",
  "tenantId": "T-A",
  "roles": ["viewer"]
}
~~~

Server phải xác minh chữ ký, issuer, audience, thuật toán, hạn dùng và các ràng buộc theo thiết kế. Sau đó vẫn cần policy:

~~~text
Token authenticated("user-minh") = true
       KHÔNG SUY RA
Permit(document.update, D-A1) = true
~~~

Token role có thể là snapshot. Việc cấp role ở tenant khác, membership bị suspended hoặc status tài liệu thay đổi phải được phản ánh qua cơ chế policy freshness/revocation phù hợp.

### Rate limiting

Rate limit làm giảm lạm dụng, brute force và chi phí, nhưng không phải authorization. **Một request trái quyền duy nhất** vẫn có thể gây lộ dữ liệu nghiêm trọng nếu endpoint thiếu PEP.

## 18. Frontend và server phối hợp như thế nào?

Không phải vì client-side check không đáng tin mà cần bỏ hết kiểm tra ở UI. **Hai lớp có mục đích khác nhau**:

| Client/UI | Server/API |
| --- | --- |
| Ẩn nút, giải thích vì sao user không thể thao tác | Quyết định cuối cùng cho chính request |
| Disable form khi thiếu dữ liệu | Validate request body độc lập |
| Tính preview quyền để hiển thị | Nạp role/membership/resource từ nguồn tin cậy |
| Hiển thị thông báo khi role thay đổi | Tái đánh giá quyền ở mỗi operation cần thiết |
| Điều hướng đến trang phù hợp | Bảo vệ mọi endpoint và service action |
| Báo lỗi trước khi gửi request | Không ghi DB hoặc side effect khi Deny |

### Endpoint “capabilities” dành cho UI

Một server có thể trả:

~~~json
{
  "documentId": "D-A1",
  "capabilities": {
    "canRead": true,
    "canUpdate": false,
    "canApprove": false
  }
}
~~~

UI dùng dữ liệu này để quyết định nút nào nên hiển thị. Nhưng response **có thể cũ ngay sau khi được fetch**: role bị thu hồi, document đổi owner hoặc status thay đổi. Khi user thực sự bấm action, server **phải đánh giá lại quyền**.

### UX khi role thay đổi

Không nên hứa rằng UI sẽ luôn đồng bộ tức thì với policy. Hãy xử lý response Deny/Conflict:

- Hiển thị lý do an toàn, không lộ dữ liệu tenant khác.
- Làm mới capabilities/resource nếu cần.
- Không tự retry vô hạn một action bị Deny.
- Không giả định hidden button chứng minh không còn endpoint.

## 19. API Gateway đủ để bảo vệ đến mức nào?

Gateway thường biết:

- Caller đã xác thực chưa.
- Token/scope nào được trình.
- Route/method nào được yêu cầu.
- Tenant/path ở mức định tuyến, đôi khi từ verified token context.

Nhưng gateway có thể **không biết**:

- `D-A1.ownerId` thực sự là ai.
- Document đã chuyển tenant hoặc trạng thái chưa.
- Case phê duyệt còn hợp lệ không.
- Folder cha có break inheritance không.
- Field `salary` có bị hạn chế theo purpose không.

Vì vậy, gateway có thể là **PEP lớp đầu**, nhưng domain service hoặc data-access layer vẫn cần enforcement phù hợp với object/context.

### Quy tắc chống bypass gateway

Không chỉ bảo vệ route công khai nếu service vẫn có endpoint nội bộ gọi trực tiếp:

~~~text
Client -> API Gateway (authn + coarse authz) -> Document Service
Internal Worker ------------------------------> Document Service
Admin Job -------------------------------------> Document Service
~~~

Nếu worker và admin job bỏ qua gateway, document service phải có **trusted service identity + effective actor/context + domain authorization** tương ứng. Đừng dựa vào danh xưng “internal” để biến service thành superuser cho mọi tenant.

## 20. GraphQL và nested field resolver

GraphQL giúp client chọn trường cần lấy. Một root resolver có thể Permit cho object nhưng nested field vẫn cần kiểm riêng:

~~~graphql
query {
  document(id: "D-A1") {
    id
    title
    riskNote
    owner {
      personalEmail
    }
  }
}
~~~

Nếu `document` resolver chỉ kiểm `document.read` rồi trả entity ORM, `riskNote` hoặc `owner.personalEmail` có thể lộ dù UI mặc định không chọn field đó.

### Kiểm ở đúng resolver/domain layer

~~~ts
const resolvers = {
  Document: {
    riskNote: async (document: DocumentRecord, _: unknown, ctx: ApiContext) => {
      const decision = await ctx.authz.evaluate({
        actor: ctx.actor,
        action: "document.riskNote.read",
        resourceId: document.id,
        tenantId: document.tenantId
      });
      if (decision.effect !== "Permit") return null;
      return ctx.db.loadAuthorizedRiskNote(document.id, document.tenantId);
    }
  }
};
~~~

`ApiContext` là kiểu minh họa và cần được tạo ở **server** sau authentication. Trả `null` cho field bị Deny chỉ phù hợp khi GraphQL schema và chính sách rò rỉ thông tin cho phép; một hệ thống có thể chọn lỗi field-level hoặc không expose field nhạy cảm trong query chung. Không coi `null` luôn tương đương “bị Deny”.

### Những đường GraphQL thường bị bỏ sót

- Aliases và fragments có thể yêu cầu cùng field theo nhiều tên.
- Nested resolver có thể trả dữ liệu từ tenant khác.
- Batching/DataLoader có thể cache object của actor quyền cao và dùng lại cho quyền thấp.
- Mutation gọi command tương tự REST vẫn cần `document.approve`.
- Introspection/schema visibility không thay thế kiểm giá trị.
- GraphQL subscription cũng có luồng delivery dài hạn, phải xét revoke.

**Đừng chỉ kiểm role ở root query hoặc chỉ chặn tên operation trên UI.** Phải kiểm domain action và field trên đối tượng thực.

## 21. REST, gRPC, WebSocket và các entry point khác

| Kênh | Đường bypass có thể gặp | Cách enforce |
| --- | --- | --- |
| REST | Gọi route admin trực tiếp, đổi ID, thay method | Authn + canonical action + object/tenant |
| GraphQL | Mutation, nested resolver, fragments | Policy tại resolver/domain |
| gRPC | Method được gọi bởi service khác | Service principal + effective actor + action |
| WebSocket | Handshake thành công rồi gửi command trái quyền | Kiểm từng message/command có side effect |
| Server-Sent Events | Subscribe ban đầu hợp lệ, role bị revoke | Scope và tái kiểm permission/freshness |
| Background job | Worker dùng service credential mạnh | Scope actor/resource từ nguồn tin cậy, revalidate |
| CLI/batch import | Không qua browser UI | Dùng cùng canonical policy |
| Admin console | UI admin ẩn cho viewer nhưng API hở | Admin action PEP + tenant/SoD |
| Object storage | URL file được đoán/được phát rộng | File authorization trước khi cấp URL, TTL |
| Internal event consumer | Nhận event “approve” giả hoặc lỗi integrity | Authenticate producer, validate event, enforce command |

### WebSocket không chỉ kiểm tại handshake

Một user kết nối khi còn quyền `chat.room.write`, sau đó bị thu hồi role. Nếu server cho socket tồn tại mãi và tin cờ `authorized=true` từ handshake, user có thể tiếp tục gửi message. Với side-effect command hoặc dữ liệu nhạy cảm, cần chính sách revalidation/expiry/subscription invalidation, nhất là khi membership và tenant đổi.

~~~text
WebSocket connection authenticated -> đủ để biết actor ban đầu.
Message: updateDocument(D-A1)      -> cần document.updateContent authorization.
Message: approveDocument(D-A1)     -> cần document.approve + SoD.
Message: joinTenant(T-B)           -> cần tenant membership/scope.
~~~

### Server-rendered UI và BFF

Server-Side Rendering hoặc Backend-for-Frontend có thể **ẩn thông tin khỏi client** nếu áp chính sách đúng trước khi render. Nhưng nếu domain API có route khác không kiểm quyền, SSR **không bảo vệ được route đó**. Quyết định phải ở từng backend operation có hiệu lực.

## 22. List/search/count/bulk: kiểm trên **từng tập dữ liệu**

### Danh sách

~~~sql
-- RỦI RO: trả tất cả document trong DB để client tự lọc.
SELECT * FROM documents;
~~~

Client không được nhận tập dữ liệu toàn hệ thống rồi tự chọn tenant hợp lệ. Đúng hơn là query theo verified tenant và object scope **trước khi trả response**.

~~~sql
SELECT d.tenant_id, d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_actor_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND d.classification = 'normal'
ORDER BY d.id
LIMIT :page_size OFFSET :offset;
~~~

Query này mới thể hiện tenant/membership/classification, **chưa đủ cho các policy object-level** phức tạp (owner, project relation, explicit deny). Cần ghép đầy đủ điều kiện hoặc có cơ chế filter theo quyền tương đương trước khi count, paginate và expose metadata.

### Count, filter, autocomplete, sort

API có thể không trả tài liệu `T-B` nhưng `/search?owner=...`, count hoặc facets lại tiết lộ số lượng document của `T-B`. **Suy luận qua kết quả tổng hợp cũng có thể là rò rỉ**. Các điều kiện quyền cần áp lên cả tập row dùng để count/sort/filter/snippets.

### Bulk operation

~~~json
{
  "documentIds": ["D-A1", "D-A2", "D-B9"],
  "operation": "archive"
}
~~~

Nếu `D-A1` hợp lệ, không được dùng một Permit của D-A1 để xử lý cả `D-A2` và `D-B9`.

Có hai hợp đồng phổ biến:

- **All-or-nothing:** kiểm tất cả phần tử, nếu có một Deny thì rollback/không thực thi cả batch.
- **Partial result:** chỉ thực thi item có Permit riêng và trả trạng thái từng item, nhưng response cũng không được lộ chi tiết resource ngoài quyền.

Hãy định nghĩa rõ hợp đồng; cả hai vẫn yêu cầu check **từng object/action**, chống time-of-check/time-of-use và kiểm side effect.

## 23. Worker, queue và scheduled task

Background worker thường có quyền kỹ thuật lớn hơn một user bình thường. Đây là nguy cơ **confused deputy**.

### Kịch bản lỗi

~~~text
1. Lan chỉ được đọc D-A1 trong tenant T-A.
2. Lan bấm Export trên UI (UI có thể sai/hỏng).
3. API enqueue job { tenantId: "T-A", all: true }.
4. Worker dùng service account có quyền SELECT toàn database.
5. File CSV chứa dữ liệu của tenant T-A và T-B.
~~~

Kiểm nút Export ở browser là vô nghĩa nếu API và worker không đánh giá `document.export` và scope.

### Thiết kế job an toàn

~~~json
{
  "jobId": "job-501",
  "requestedByActorId": "user-lan",
  "verifiedTenantId": "T-A",
  "canonicalAction": "document.export",
  "resourceIds": ["D-A1"],
  "policyVersion": "authz-v4",
  "createdAt": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-28T10:15:00Z"
}
~~~

Đây là **job metadata đã được server tạo/ghi qua queue đáng tin**, không phải thứ browser tự gắn nhãn `verified`. Worker phải:

1. Xác thực nguồn event/job và kiểm tính toàn vẹn.
2. Nạp actor/effective subject và tenant scope từ nguồn tin cậy.
3. Xác minh permission export và tập resource/field theo chính sách thời điểm thực thi.
4. Không dùng service credential làm quyền nghiệp vụ của Lan.
5. Không tạo/tải file vượt tenant/field; file được lưu với ACL và TTL thích hợp.
6. Audit cả enqueue, execution, download và lỗi.

Nếu role bị thu hồi sau khi job được tạo, phải có quy tắc **authorization freshness**: tái đánh giá khi chạy, chốt quyền tại thời điểm tạo với phạm vi/TTL cụ thể, hoặc hủy. Với dữ liệu nhạy cảm, không nên mặc định permission tồn tại vĩnh viễn sau enqueue.

### Scheduled task không có user trực tiếp

Một cron job có thể hoạt động với **service principal** và policy độc lập, ví dụ `service:retention-cleanup` chỉ xóa tài nguyên hết hạn đúng tenant/retention scope. Không nên giả là admin người dùng bằng cách đặt `actorId="system"` và bỏ mọi kiểm soát.

## 24. File download, signed URL và object storage

UI ẩn nút Download không bảo vệ file nếu URL trực tiếp vẫn truy cập được.

~~~text
GET /api/documents/D-A1/attachments/F-8/download
~~~

Server phải:

- Xác thực actor và canonical action `attachment.download`.
- Resolve attachment `F-8`, parent document và tenant thật.
- Kiểm actor có quyền với cả attachment/document theo policy.
- Kiểm classification/field/retention và obligations.
- Chỉ sau Permit mới trả nội dung hoặc phát signed URL ngắn hạn.

**Storage key hoặc đường dẫn có tiền tố tenant không tự là policy.** Nếu bucket public hoặc signed URL bị phát quá rộng, người dùng có thể bypass API ở lần tải tiếp theo. URL đã phát có thể tiếp tục dùng tới expiry nếu storage không hỗ trợ revoke tức thời; phải chọn TTL, scope và revoke strategy phù hợp.

### Tránh sai ranh giới parent–child

Đừng tin:

~~~json
{
  "documentId": "D-A1",
  "attachmentId": "F-B9",
  "tenantId": "T-A"
}
~~~

Server cần xác minh `F-B9` thực sự thuộc `D-A1` và cùng tenant; nếu không, một attachment của `T-B` có thể bị tải qua URL document `T-A`.

## 25. Cache và authorization freshness

Một cache key chỉ theo path:

~~~text
cache key: /api/documents/D-A1
value: response gồm field restricted do auditor nhìn thấy
~~~

nếu dùng lại cho viewer có thể tạo **field-level disclosure**. Một cache khác có thể giữ `Permit` cũ sau khi role bị thu hồi hoặc document chuyển owner/tenant.

### Những yếu tố thường ảnh hưởng quyết định

~~~text
actor / effective subject
action
tenant
resource ID / owner / status / ancestry
membership và role assignment version
field visibility
policy version
context: step-up, case, purpose, device
grant/delegation status và expiry
~~~

Không nhất thiết nhét mọi trường vào một cache key. Có thể dùng **version stamps, invalidation, TTL ngắn hoặc không cache** decision nhạy cảm. Điều quan trọng là policy phải xác định khi nào cache được tin và cách thu hồi.

### Cache response và cache quyết định khác nhau

| Cache | Nội dung | Rủi ro |
| --- | --- | --- |
| **Response cache** | JSON/file thực tế | Lộ plaintext giữa user/tenant/role |
| **Decision cache** | Permit/Deny cho actor+resource+action | Permit stale sau revoke/move/status |
| **PIP cache** | Role, membership, ownership, graph | Policy tính từ thuộc tính cũ |
| **Frontend capabilities cache** | Nút được phép hiển thị | UI sai thời điểm; không nên tạo quyền server |

Cache frontend có thể dẫn tới UX cũ, nhưng **không được ảnh hưởng tính đúng đắn của PEP ở server**.

## 26. TOCTOU: quyền có thể đổi từ check tới commit

**Time-of-check/time-of-use** là chênh lệch thời điểm giữa **xác minh quyền** và **thực hiện action**.

~~~text
T1: Lan là editor active, owner D-A1, status=draft.
T2: Lan gửi PATCH D-A1; PDP trả Permit.
T3: Admin chuyển owner D-A1 sang Minh hoặc revoke role editor.
T4: PATCH của Lan vẫn UPDATE không điều kiện.

=> Nếu chỉ check tại T2, có thể ghi trái quyền tại T4.
~~~

### Phòng vệ phù hợp

- **Conditional update:** WHERE tenant, owner, status, version, membership/permission nếu nằm trong DB.
- **Optimistic locking:** so resource version, trả conflict khi version thay đổi.
- **Transaction/row lock:** đọc/ghi các dữ kiện liên quan trong phạm vi cô lập được thiết kế.
- **Permission/grant version:** kiểm dữ liệu quyền không bị thu hồi giữa check và use.
- **Atomic business transition:** không tách approve thành “kiểm rồi UPDATE status bằng ID-only” ở hai nơi.
- **Idempotency key:** bảo vệ retry action gây side effect nhiều lần khi response thất lạc.

**Không có một câu SQL nào bảo đảm mọi race trong mọi kiến trúc.** Nếu role nằm ở IAM external, cần quyết định consistency giữa permission service và DB, có thể dùng version, TTL, distributed protocol hoặc chấp nhận mô hình thu hồi có độ trễ được đánh giá rủi ro.

### Read cũng cần độ mới

Khi một document rời project mà Lan được phép đọc giữa lúc request đang chạy, policy có thể yêu cầu tái kiểm hoặc snapshot nhất quán trước khi phục vụ dữ liệu. Không cần bảo đảm “mọi read phải serializable” cho mọi hệ thống, nhưng phải **định nghĩa consistency** theo độ nhạy, không im lặng dùng Permit stale vô hạn.

### Event sau commit

Đừng phát webhook/email/report export “Approved” trước khi transaction thật sự commit. **Transactional outbox** hoặc cơ chế tương đương giúp liên kết thay đổi DB và event, nhưng vẫn cần consumer idempotent/retry và audit execution outcome chính xác.

## 27. Audit: quyết định quyền và kết quả thực thi

Một event chuẩn hóa có thể chứa:

~~~json
{
  "event": "authorization.decision",
  "requestId": "req-901",
  "actorId": "user-minh",
  "effectiveSubjectId": "user-minh",
  "action": "document.updateContent",
  "resourceId": "D-A1",
  "tenantId": "T-A",
  "policyId": "update-owned-draft.v1",
  "effect": "Deny",
  "reasonCode": "MISSING_FUNCTION_PERMISSION",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Audit nên ghi **actor thật**, tenant, canonical action, resource, source/phiên bản policy, effect, obligation và outcome thực thi. Nếu có delegation/impersonation, ghi issuer/delegator và effective subject đúng nghĩa.

### Không ghi bí mật vào log

Tránh ghi:

- Full access token, session cookie, API key, password.
- `riskNote`, số tài khoản ngân hàng, payload restricted.
- Toàn bộ request/response body khi có field nhạy cảm.
- SQL parameter chứa dữ liệu cá nhân không cần thiết.

Thay vào đó dùng structured event và **redaction/data minimization**. Lý do Deny chi tiết có thể chỉ nên ghi trong log nội bộ; client không nhất thiết được biết tenant/owner/resource của object bị Deny.

### Audit bắt buộc là obligation

Với action nhạy cảm như cấp role, chuyển tiền hoặc xóa dữ liệu, có thể yêu cầu **ghi audit đáng tin** trước hoặc cùng commit, theo kiến trúc. Một cờ frontend `auditEnabled=true` không đáp ứng nghĩa vụ. Nếu audit sink không thể đáp ứng mức bảo đảm bắt buộc, PEP không được tiếp tục action theo chính sách.

### Quan sát vận hành

- Số Deny theo action, rule, tenant ở mức tổng hợp an toàn.
- Số lỗi PDP/PIP timeout và request bị fail closed.
- Số HTTP 2xx khi conditional UPDATE trả 0 row — mục tiêu **0**.
- Số exception bị middleware “swallow” rồi tiếp tục command — mục tiêu **0**.
- Số endpoint/consumer không gọi PEP theo instrumentation/coverage.
- Số cross-tenant access hoặc field leak được phát hiện qua test.
- **Không có side effect khi thiếu Permit cuối cùng**.

## 28. Unit test policy bằng `node:test`

Giả định import `Actor`, `Membership`, `DocumentRecord`, `VerifiedContext`, `decideDocumentAccess` và `parseEditableDocumentPatch` từ module policy tương ứng:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const minh: Actor = { id: "minh", authenticated: true };
const viewerA: Membership = {
  userId: "minh",
  tenantId: "T-A",
  status: "active",
  roles: ["viewer"]
};
const editorA: Membership = {
  ...viewerA,
  roles: ["editor"]
};
const approverA: Membership = {
  ...viewerA,
  roles: ["approver"]
};
const draftOwned: DocumentRecord = {
  id: "D-A1",
  tenantId: "T-A",
  ownerId: "minh",
  createdBy: "lan",
  title: "Document A1",
  status: "draft",
  classification: "normal",
  version: 1,
  riskNote: "internal"
};
const context: VerifiedContext = {
  tenantId: "T-A",
  stepUpVerified: false,
  mandatoryAuditAvailable: true
};

function decide(overrides: {
  actor?: Actor;
  action?: string;
  membership?: Membership | null;
  document?: DocumentRecord;
  context?: VerifiedContext;
} = {}): Decision {
  return decideDocumentAccess({
    actor: overrides.actor ?? minh,
    action: overrides.action ?? "document.updateContent",
    membership: overrides.membership === undefined
      ? viewerA : overrides.membership,
    document: overrides.document ?? draftOwned,
    context: overrides.context ?? context
  });
}

test("viewer không được update dù UI có hiện nút", () => {
  assert.equal(decide().effect, "Deny");
});

test("editor owner được update khi draft", () => {
  assert.equal(decide({ membership: editorA }).effect, "Permit");
});

test("editor cùng tenant nhưng không owner thì Deny", () => {
  assert.equal(decide({
    membership: editorA,
    document: { ...draftOwned, ownerId: "nguoi-khac" }
  }).effect, "Deny");
});

test("editor owner nhưng document đã approved thì Deny", () => {
  assert.equal(decide({
    membership: editorA,
    document: { ...draftOwned, status: "approved" }
  }).effect, "Deny");
});

test("resource khác tenant không được áp role ở T-A", () => {
  assert.equal(decide({
    membership: editorA,
    document: { ...draftOwned, tenantId: "T-B" }
  }).effect, "Deny");
});

test("membership suspended hoặc subject không khớp thì Deny", () => {
  assert.equal(decide({
    membership: { ...editorA, status: "suspended" }
  }).effect, "Deny");
  assert.equal(decide({
    membership: { ...editorA, userId: "attacker" }
  }).effect, "Deny");
});

test("không xác thực hoặc membership null không có Permit", () => {
  assert.equal(decide({
    actor: { ...minh, authenticated: false },
    membership: editorA
  }).effect, "Deny");
  assert.equal(decide({ membership: null }).effect, "Deny");
});

test("read restricted yêu cầu direct owner và step-up", () => {
  const restricted = {
    ...draftOwned, classification: "restricted" as const
  };
  assert.equal(decide({
    action: "document.read",
    document: restricted
  }).effect, "Deny");
  assert.equal(decide({
    action: "document.read",
    document: restricted,
    context: { ...context, stepUpVerified: true }
  }).effect, "Permit");
});

test("approver chỉ được approve pending không phải creator", () => {
  const pending = {
    ...draftOwned, status: "pending" as const
  };
  assert.equal(decide({
    action: "document.approve",
    membership: approverA,
    document: pending,
    context: { ...context, stepUpVerified: true }
  }).effect, "Permit");

  assert.equal(decide({
    action: "document.approve",
    membership: approverA,
    document: { ...pending, createdBy: "minh" },
    context: { ...context, stepUpVerified: true }
  }).effect, "Deny");
});

test("approve khi audit obligation thiếu thì Deny", () => {
  assert.equal(decide({
    action: "document.approve",
    membership: approverA,
    document: { ...draftOwned, status: "pending" },
    context: {
      ...context,
      stepUpVerified: true,
      mandatoryAuditAvailable: false
    }
  }).effect, "Deny");
});

test("export và action chưa có Allow bị chặn", () => {
  assert.equal(decide({
    action: "document.export",
    membership: editorA
  }).effect, "Deny");
  assert.equal(decide({
    action: "admin.deleteAll",
    membership: editorA
  }).effect, "Deny");
});

test("PATCH từ chối owner, tenant, status và secret field", () => {
  for (const key of ["ownerId", "tenantId", "status", "riskNote"]) {
    assert.throws(() =>
      parseEditableDocumentPatch({
        title: "Hợp lệ",
        [key]: "attacker-value"
      })
    );
  }
});

test("PATCH chấp nhận title hợp lệ, bỏ khoảng trắng", () => {
  assert.deepEqual(
    parseEditableDocumentPatch({ title: "  Mới  " }),
    { title: "Mới" }
  );
});
~~~

Các unit test này chứng minh một số **nhánh logic của policy**, chưa chứng minh mọi entry point server đều gọi nó. Trong code thật, cần xây dựng fixture và mock PIP đáng tin, kiểm cả decision binding, lỗi ngoại lệ và thời điểm side effect.

## 29. Integration test: chứng minh server không tin client

Một bộ kiểm thử tốt phải **gửi request thật đến API**, không chỉ render UI hoặc kiểm thuộc tính `disabled`.

### Ma trận request

Giả sử:

- Minh là viewer active `T-A`.
- Lan là editor active `T-A`, owner `D-A1`.
- Hà là approver active `T-A`.
- Hoa là editor active `T-B`.
- `D-A1`: tenant `T-A`, owner Lan, draft.
- `D-A2`: tenant `T-A`, owner Minh, restricted.
- `D-B1`: tenant `T-B`, owner Hoa.

| Request | Kỳ vọng | Điều cần kiểm |
| --- | --- | --- |
| Minh gọi PATCH `D-A1` dù UI ẩn Edit | **Deny** | Không đổi DB |
| Minh sửa localStorage thành admin rồi PATCH | **Deny** | Role đến từ PIP, không từ storage client |
| Minh thêm `"role":"editor"` vào body | **Deny** | Không tin role client |
| Minh GET `D-B1` bằng ID thật | **Deny/404** | Không trả dữ liệu tenant `T-B` |
| Minh PATCH `ownerId` trên `D-A2` | **Deny field** | Không đổi ownership |
| Lan PATCH `title` của `D-A1` | **Permit** nếu role/owner/draft đúng | Chỉ cập nhật title/version |
| Lan PATCH `status=approved` bằng endpoint content | **Reject** | Không bypass approve workflow |
| Hoa dùng role editor `T-B` sửa `D-A1` | **Deny** | Role scope không xuyên tenant |
| Hà approve document do chính Hà tạo | **Deny** | SoD cấm tự approve |
| Hà approve document pending có quyền và step-up | **Có thể Permit** | Còn kiểm object/case/obligation |
| Hà approve khi audit bắt buộc lỗi | **Không commit** | Không có “Succeeded” giả |
| Viewer gọi GraphQL nested `riskNote` | **Deny field** | Không leak trong JSON |
| Viewer gọi export thay vì read | **Deny** | Action export riêng |
| Bulk gồm ID `T-A` và `T-B` | **Không cập nhật item ngoài tenant** | Test từng phần tử |
| Service worker thực thi job giả scope | **Deny/không xuất** | Không tin metadata client |
| Cache response editor dùng lại cho viewer | **Không rò** | Key/context và invalidation |
| PDP/PIP timeout/malformed decision | **Không thực thi** | Fail closed |
| Role/owner đổi giữa check và commit | **Không commit trái quyền** | TOCTOU |

### Test bypass bằng HTTP request trực tiếp

Một bài lab an toàn có thể dùng môi trường local/test được phép:

~~~http
PATCH /api/documents/D-A1/content HTTP/1.1
Cookie: session=<test-viewer-session>
Content-Type: application/json

{
  "title": "Bypass UI?",
  "isAdmin": true,
  "ownerId": "test-viewer"
}
~~~

Kỳ vọng là server **không update** (thiếu permission và payload chứa field trái phép), dù test đã bỏ qua toàn bộ giao diện. Không dùng thông tin người dùng thật hoặc tấn công hệ thống không được ủy quyền; mục đích là kiểm API do mình quản lý.

### Assertions cần thiết

~~~text
HTTP:
  không có 2xx thành công sai;
  không trả body/metadata resource ngoài quyền.

Database:
  title/status/ownerId/tenantId/version không đổi khi Deny.

Audit:
  ghi đúng actor/action/resource/decision/outcome;
  không ghi secret.

Queue/Side effects:
  không phát event, email, webhook, file trái quyền.

Cache:
  không ghi/đọc lại response nhạy cảm qua user/tenant khác.
~~~

**Một endpoint trả 403 nhưng đã UPDATE rồi rollback không thành công** hoặc đã gửi email/event trước khi trả lỗi vẫn là lỗi authorization.

## 30. Kiểm thử lỗi, concurrency và revocation

### Fault injection

Cố ý mô phỏng:

1. PIP membership trả timeout.
2. PDP unavailable hoặc trả cấu trúc thiếu `effect`.
3. Decision có Permit nhưng action/resource/tenant binding sai.
4. Audit sink không đáp ứng obligation bắt buộc.
5. Database transaction deadlock hoặc conditional UPDATE 0 row.
6. Session/role bị thu hồi ngay trước request.
7. Resource chuyển owner/tenant ngay trước commit.
8. Queue nhận job thiếu actor scope hoặc có tenant giả.
9. Redis cache còn Permit của policy version cũ.
10. GraphQL subscription giữ quyền sau khi member bị suspended.

**Kỳ vọng:** không có data/side effect trái quyền. Response có thể là 401/403/404/409/503 theo tình huống, nhưng không tự tạo Permit.

### Test TOCTOU bằng barrier

~~~text
1. Tạo D-A1, owner Lan, status draft, version 7.
2. R1 của Lan đánh giá document.updateContent -> Permit.
3. Tạm dừng R1 trước UPDATE.
4. R2 chuyển owner D-A1 sang Minh hoặc revoke role Lan.
5. Tiếp tục R1.
6. Kiểm transaction/policy của hệ thống:
   R1 không commit trái quyền nếu yêu cầu current authority.
7. Kiểm audit tách Permit-at-check và execution=Conflict.
~~~

Không nhất thiết dùng `setTimeout` để đoán thứ tự request. Barrier trong integration test giúp tái hiện race có kiểm soát.

### Regression test khi thêm API mới

Mỗi khi developer thêm route như `/documents/:id/duplicate`, `/transfer` hoặc `/export`:

- Action có trong permission catalog chưa?
- PEP có bao phủ route này không?
- Tài nguyên nguồn/đích được resolve đúng tenant chưa?
- Field/object-level and SoD có yêu cầu gì?
- Test Deny cho viewer, khác tenant, khác owner và PDP lỗi đã có chưa?

Một route mới không được mặc định accessible chỉ vì UI không có nút dẫn tới nó.

## 31. Bài tập tình huống: bảng quản lý tài liệu nhiều tenant

Ứng dụng `SECURITY_AUTHORIZATION_FUNDAMENTALS` giả định có:

~~~text
Tenant T-A:
  Minh: viewer
  Lan: editor
  Hà: approver

Tenant T-B:
  Hoa: editor

Documents:
  D-A1 — T-A, owner Lan, draft, normal
  D-A2 — T-A, owner Minh, pending, restricted
  D-B1 — T-B, owner Hoa, draft, normal
~~~

Frontend sử dụng:

~~~ts
const canEdit =
  currentUser.role === "editor" &&
  currentDocument.ownerId === currentUser.id;
~~~

Nút Edit chỉ được hiển thị khi `canEdit` là true. Nhưng backend có handler:

~~~ts
// Có lỗ hổng:
async function insecurePatch(req: any, res: any) {
  const doc = await database.findById(req.params.id);
  const updated = await database.update(doc.id, req.body);
  res.json(updated);
}
~~~

### Câu hỏi

1. Vì sao việc ẩn nút Edit không bảo vệ endpoint `insecurePatch`?
2. Minh có thể làm gì nếu biết ID `D-A1` và endpoint PATCH?
3. Hoa có thể dùng editor role `T-B` để sửa `D-A1` của `T-A` không? Vì sao?
4. Input nào có thể dẫn tới mass assignment nếu handler ghi toàn bộ body?
5. Nếu Lan có editor role và là owner `D-A1`, có được tự approve document chỉ bằng PATCH status không?
6. Những dữ kiện nào server phải lấy từ session/DB/PIP thay vì JSON request?
7. Hãy vẽ luồng PEP/PDP/PIP và viết policy cho `document.updateContent`.
8. Viết SQL UPDATE ràng buộc tenant, owner, role, draft, version.
9. Nếu role Lan bị revoke ngay trước commit, làm sao tránh update trái quyền?
10. Một worker export chạy service account toàn DB phải dùng scope nào?
11. Vì sao CORS và JWT signature không thay thế object-level authorization?
12. Viết ít nhất 10 test âm chứng minh UI bypass không dẫn tới side effect.

### Gợi ý giải

**1–3.** UI check chỉ quyết định hiển thị. Minh không có `document.updateContent`; Hoa không có membership/quyền ở `T-A`. Server phải Deny dù request được gửi bằng trình duyệt, CLI hay script.

**4.** Các trường `tenantId`, `ownerId`, `status`, `riskNote`, `roles`, `isAdmin` trong body không được đưa thẳng vào ORM update. API nội dung chỉ nhận allowlist như `title`.

**5.** Không. `document.approve` là action riêng với permission, status và SoD; edit title không đồng nghĩa approve.

**6–8.** Server xác thực actor, resolve resource thật, nạp role theo tenant, kiểm owner/status, chọn canonical action `document.updateContent` và thực thi conditional write như mục 12.

**9.** Cần mức nhất quán/revocation rõ; tái kiểm quyền trong transaction, version/lock hoặc cơ chế phù hợp. Không dùng một Permit đã cache không thời hạn.

**10.** Worker phải dùng effective actor, tenant, resource/action/field scope đã xác minh và revalidate theo policy; không dùng superuser privilege thay quyền user.

**11.** CORS là cơ chế browser; chữ ký JWT chứng minh nguồn/giá trị claim sau xác minh, không tự quyết định permission trên object cụ thể.

**12.** Kiểm false role từ body/localStorage, IDOR, cross-tenant, mass assignment, role revoked, owner khác, status approved, action approve qua PATCH, PDP lỗi, cache leak, GraphQL nested, worker/bulk và TOCTOU.

### Bài thực hành

Hãy refactor `insecurePatch` thành **hai lớp**:

1. API PEP nhận request, xác thực principal, lấy verified tenant, gọi policy cho `document.updateContent`.
2. Service/repository dùng conditional UPDATE và allowlist payload, audit decision + execution outcome.

Tạo bộ integration test gửi PATCH **không thông qua UI**, gồm cả request có `{"isAdmin":true}`, document ID thuộc tenant khác và simultaneous owner change. **Tiêu chí đạt** là không có database update/queue event/file khi thiếu Permit.

## 32. Checklist code review cho server-side enforcement

- [ ] UI guard được xem là UX, không phải bằng chứng authorization.
- [ ] Mọi operation có side effect và đọc dữ liệu nhạy cảm đều có PEP server-side.
- [ ] Server xác thực principal/session/token; không tin `userId` hoặc role từ client.
- [ ] Canonical action lấy từ route/domain command, không lấy từ field `action` tùy ý của caller.
- [ ] Object/resource/tenant/owner/status/version được resolve từ nguồn có thẩm quyền.
- [ ] Membership và permission được kiểm **theo tenant của resource**, không theo role toàn cục.
- [ ] Function-level Permit không tự mở mọi object; owner/relation/ABAC vẫn được xét.
- [ ] Đọc object không mở mọi field; response DTO allowlist/masking tại server.
- [ ] PATCH/PUT/mutation dùng schema allowlist, không spread request body vào ORM.
- [ ] Approval, transferOwnership, grantRole, delete, export là action riêng nếu nghiệp vụ cần.
- [ ] PEP nhận kết quả PDP đã được binding đúng actor/action/resource/tenant/context và còn hạn.
- [ ] `Deny`, `NotApplicable`, `Indeterminate` hoặc PDP/PIP lỗi đều không thực thi.
- [ ] Obligations (audit, masking, step-up, approval) được enforce, không chỉ hiển thị cờ.
- [ ] Database query có tenant/object scope; không dùng ID-only update.
- [ ] Conditional DML/transaction kiểm lại những điều kiện thay đổi tại điểm commit.
- [ ] Role/ownership/policy/grant cache có freshness, revocation và version phù hợp.
- [ ] Gateway không phải PEP duy nhất khi service/worker có thể được gọi trực tiếp.
- [ ] REST, GraphQL, gRPC, WebSocket, list/search, bulk, export và background job được kiểm.
- [ ] Object storage/file download kiểm parent/tenant và permission trước khi phát URL.
- [ ] CORS/CSRF/TLS/token/rate limit được triển khai đúng mục đích, không thay authorization.
- [ ] Audit phân biệt decision và execution; không ghi token/secret vào telemetry.
- [ ] Negative tests gửi request trực tiếp không qua UI, kiểm cả database, queue, cache, file.
- [ ] Tests bao gồm khác role/tenant/owner, field bị cấm, session revoked và PDP/PIP failure.
- [ ] Các endpoint mới được thêm policy/test trước khi deploy; default-deny cho action không biết.
- [ ] Không có response hoặc side effect trái quyền khi thiếu Permit cuối cùng đáng tin.

## 33. Ghi nhớ

**Không tin client-side check** nghĩa là mọi quyền an ninh phải được quyết định và thực thi tại **server**, bất kể giao diện có ẩn nút, khóa input, chặn route hay hiển thị quyền từ token/localStorage. Client có thể bỏ qua UI, sửa request và gọi trực tiếp API; vì vậy authentication chỉ là bước đầu, còn authorization phải xét **subject – action – resource – context**, role/RBAC, tenant, owner/ReBAC, field, ABAC và các nghĩa vụ. **PEP** cần bảo vệ tất cả entry point, **PDP/PIP** phải dùng dữ kiện có nguồn tin cậy; payload chỉ được ghi theo allowlist, resource được lọc theo tenant/object và giao dịch ghi phải chống TOCTOU. CORS, CSRF protection, TLS, frontend guards và JWT đều có vai trò riêng nhưng **không thay object/function authorization**. Khi không có Permit cuối cùng đúng scope hoặc việc đánh giá bị lỗi, server phải **deny by default / fail closed**, đồng thời bảo đảm **không có dữ liệu hoặc side effect nào vượt quyền**.

