# Controller authorization: thực thi phân quyền trong Web Controller

Trong ứng dụng quản lý dự án, Lan đăng nhập thành công, có vai trò `editor` ở tenant A, dự án P-10. Lan gọi:

```http
PATCH /tenants/A/projects/P-10/documents/D-17
Authorization: Bearer <access-token>
Content-Type: application/json

{ "title": "Kế hoạch cập nhật" }
```

Controller nhận request, xác thực người dùng và gọi service cập nhật. Nếu controller chỉ kiểm tra `isAuthenticated()` hoặc `hasRole("editor")` rồi lấy document theo ID, Lan có thể thử thay `D-17` bằng ID tài liệu của dự án P-20. Nếu endpoint khác cho phép `PATCH { "ownerId": "lan" }`, Lan thậm chí có thể tự nhận quyền sở hữu đối tượng.

Ngược lại, khi backend chỉ ẩn nút “Sửa” trên giao diện, người dùng vẫn có thể gửi HTTP request trực tiếp. Đã đăng nhập, có route hợp lệ và thấy một đối tượng trong danh sách **không đủ chứng minh được quyền thực hiện action trên chính đối tượng đó**.

**Controller authorization** là thiết kế các điểm kiểm soát truy cập ở **web controller/route handler** để biến yêu cầu HTTP thành một quyết định có căn cứ: ai là chủ thể thực, đang gọi hành động nào, trên tài nguyên nào, trong tenant và ngữ cảnh nào; sau đó chỉ cho chạy use case phù hợp nếu các điều kiện được thỏa.

Bài thuộc chương **Web authorization** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Mục tiêu là hiểu rõ **authentication khác authorization**, thực hành **RBAC, ABAC, object-level và tenant-level access**, thực thi tại server, quản lý policy, audit và kiểm thử các lỗi phân quyền. Những đoạn mã dưới đây là **mã minh họa**, không phải thư viện hay cấu hình production hoàn chỉnh.

## 1. Controller nằm ở đâu trong kiến trúc phân quyền?

Một web application thường gồm:

```mermaid
flowchart TD
    C["Browser / Mobile / API client"] --> G["Gateway, Filter, AuthN Middleware"]
    G --> R["Router: method + path -> action"]
    R --> CT["Controller / Route handler (PEP)"]
    CT --> P["Policy Decision Point"]
    CT --> S["Application service / Use case"]
    P --> I["Membership / ACL / Relationship / Attributes"]
    S --> DB["Repository + Transaction"]
    DB --> AUD["Audit / Outbox / Event"]
    S --> DTO["Field-authorized DTO"]
    DTO --> C
```

**Policy Enforcement Point (PEP)** là nơi **cưỡng chế** quyết định: nếu không có Permit hợp lệ thì không được đọc, sửa, xóa, cấp quyền hoặc phát dữ liệu. Controller thường là một PEP tự nhiên vì mọi HTTP request tới một use case đều đi qua nó.

**Policy Decision Point (PDP)** là nơi **quyết định** xem chủ thể có quyền đối với action và resource cụ thể hay không. PDP có thể là một hàm, thư viện policy hoặc dịch vụ tập trung.

**Policy Information Point (PIP)** hay nguồn thuộc tính là nơi lấy thông tin đáng tin: account, membership, resource owner, ACL, classification, workflow state và MFA.

**Service/use case** thực hiện nghiệp vụ. Đối với action nhạy cảm, service cũng nên thực thi hoặc kiểm chứng quyền tại nơi thay đổi dữ liệu để **không phụ thuộc hoàn toàn vào một controller cụ thể**.

### Controller không phải nguồn chân lý duy nhất

Cùng use case có thể được gọi qua REST, GraphQL, RPC, WebSocket, admin tool, queue consumer hoặc một service khác. Nếu kiểm tra permission chỉ nằm trong `DocumentsController.update()`, một worker gọi trực tiếp `DocumentsService.update()` có thể đi vòng.

Cách phân chia thường hợp lý:

- **Gateway/filter:** xác thực token hoặc session, chặn tuyến chưa đăng ký, xử lý coarse route permission nếu có.
- **Controller:** ánh xạ HTTP thành action cụ thể, kiểm tra input, bảo đảm principal và tenant context được xác minh, không cho nhảy workflow bằng field.
- **Application service:** nạp resource thật và dữ liệu quyền, đánh giá policy trên resource cụ thể, thực thi trong transaction/độ nhất quán phù hợp.
- **Repository/database:** dùng query có tenant scope, khóa/version, constraint và RLS khi thích hợp.
- **Response mapper:** chỉ xuất field actor được phép thấy.

**Gateway Permit cho đi tiếp không có nghĩa service phải thực thi. Controller Permit cũng không được biến thành bỏ qua những kiểm tra bắt buộc ở tầng nghiệp vụ.**

## 2. Phân biệt authentication, routing, validation và authorization

| Kiểm tra | Câu hỏi | Ví dụ | Nếu thiếu |
| --- | --- | --- | --- |
| Authentication | Ai thực sự gửi yêu cầu? | Token được xác minh có `sub=user-lan` | Giả mạo danh tính |
| Route matching | Request này thực thi action nào? | `PATCH /documents/:id` → `document.update` | Dùng action nhẹ để làm thao tác mạnh |
| Input validation | Dữ liệu đầu vào có đúng định dạng không? | `title` là string giới hạn dài | Injection, crash, mass assignment |
| Tenant authorization | User có hoạt động trong tenant được chọn? | Lan active trong A | Cross-tenant BOLA |
| Object authorization | User có quyền trên **document này**? | Lan được sửa D-17/P-10 | IDOR/BOLA |
| Workflow authorization | Action đúng trạng thái/nghĩa vụ? | Document là draft, không locked | Duyệt hoặc sửa trái quy trình |
| Field authorization | Field cụ thể có được đọc/sửa? | `ownerId` không cho PATCH thường | Overposting và data leak |
| Audit & obligations | Điều kiện phát sinh tác động đã hoàn thành? | Ghi audit success khi commit | Thiếu bằng chứng/thi hành trái policy |

**Authentication thành công không tạo ra authorization.** Một role hợp lệ không có nghĩa user được thao tác mọi đối tượng mang cùng loại.

Một controller đọc ID từ route thường **chỉ biết selector do client chọn**; owner/project/tenant thực phải được tra từ server hoặc store đáng tin. Một object tìm thấy cũng chưa phải object được phép.

### CSRF và CORS có liên quan nhưng không thay authorization

- **CSRF** bảo vệ trước yêu cầu thay đổi trạng thái bị kích hoạt qua trình duyệt với thông tin xác thực tự gửi (như cookie). Nên dùng biện pháp CSRF, SameSite và các kiểm soát thích hợp cho cấu hình xác thực đó.
- **CORS** quyết định trình duyệt được phép đọc response từ origin khác. Non-browser client vẫn có thể gọi API; CORS **không phải** kiểm tra quyền user/resource.
- **Rate limiting** hạn chế tần suất, không thể thay các quyết định `document.read` hoặc `document.delete`.

## 3. Mỗi controller method cần action canonical

Từng endpoint phải gắn **action từ phía server**, thay vì để client quyết định.

| Controller method / endpoint | Action | Ranh giới kiểm tra |
| --- | --- | --- |
| `GET /documents/:id` | `document.read` | Tenant + quyền xem đúng document |
| `GET /documents` | `document.list` | Tập document được phép đọc |
| `POST /projects/:id/documents` | `document.create` | Quyền tạo trên parent project |
| `PATCH /documents/:id` | `document.update` | Quyền sửa object, trạng thái và field |
| `DELETE /documents/:id` | `document.delete` | Delete permission, retention, legal hold |
| `POST /documents/:id/share` | `document.share` | Recipient + scope + grant permissions |
| `POST /documents/:id/transfer-owner` | `document.transfer_owner` | Owner cũ/mới, approval, tenant, SoD |
| `POST /documents/:id/approve` | `document.approve` | Maker-checker, revision, workflow |
| `POST /documents/:id/export` | `document.export` | Data classification, purpose, MFA |
| `GET /documents/:id/attachments/:fileId` | `attachment.download` | Parent-child relation + file policy |

Không để `?action=read`, `req.body.permission="edit"` hoặc header `X-Action: document.read` thay action thật của handler.

### Không gom mọi thứ vào một “canAccess”

Một phương thức `canAccessDocument(user, id)` mơ hồ dễ bị tái sử dụng sai: Permit đọc bị dùng cho update, hoặc Permit update dùng cho transfer owner. Tên API của policy nên có action rõ:

```ts
authorize({
  subject: verifiedSubject,
  action: "document.transfer_owner",
  resource: verifiedDocument,
  context: trustedContext,
});
```

**Action không được suy từ string route mà client có thể tự biến đổi**. Dùng route registry hoặc handler đã được định danh, bảo đảm cùng operation có cùng policy kể cả alias/version khác.

## 4. Controller phải nạp resource thật hoặc ủy thác an toàn

Một URL như:

```http
GET /tenants/A/projects/P-10/documents/D-17
```

chứa ba selector **chưa đáng tin**. Server cần biết:

1. Lan đang active trong tenant A không?
2. D-17 có thực sự thuộc tenant A/P-10 không?
3. Lan có quyền `document.read` đối với D-17 không?
4. D-17 có nhãn restricted, archived hoặc field đặc biệt không?
5. Ngay trước trả response hoặc commit, quyền có còn hợp lệ theo hợp đồng không?

Sơ đồ:

```text
Client-supplied:
  tenantSelector=A; projectSelector=P-10; documentSelector=D-17
       |
       v
Verified principal + tenant membership
       |
       v
Database lookup tenant-scoped:
  document.id=D-17, actualTenant=A, actualProject=P-10
       |
       v
ACL / owner / role / ABAC / action / session context
       |
       v
PERMIT -> xử lý; else không trả dữ liệu, không thay trạng thái
```

### SQL an toàn theo tenant và quan hệ cha

```sql
SELECT
  d.id, d.tenant_id, d.project_id, d.owner_user_id,
  d.status, d.classification, d.version, d.legal_hold
FROM documents AS d
JOIN projects AS p
  ON p.tenant_id = d.tenant_id
 AND p.id = d.project_id
WHERE d.tenant_id = :verifiedTenantId
  AND d.project_id = :projectId
  AND d.id = :documentId
  AND d.deleted_at IS NULL;
```

Các biến `:projectId` và `:documentId` vẫn là selector. Query chứng minh quan hệ thật, **chưa tự trả Permit**. Sau đó phải đối chiếu quyền action của actor, tenant membership, ACL, classification và trạng thái.

Một query chỉ dùng `WHERE id = :documentId` có thể nạp document tenant khác; một JOIN chỉ theo `project_id` có thể nối nhầm project nếu ID chỉ duy nhất trong tenant.

### Query trả 0 row: 404 hay 403?

Một API có thể trả `404` cho tài nguyên ngoài tenant để giảm khả năng dò tồn tại, và `403` khi xác nhận actor thiếu action. Hợp đồng response nên nhất quán và hạn chế tiết lộ dữ liệu. Không dựa vào sự khác nhau giữa thông báo lỗi để tạo **oracle về sự tồn tại** của object.

Nếu kho quyền/policy lỗi, có thể trả lỗi vận hành thích hợp nhưng **không được tự cho phép**.

## 5. Controller guard, annotation và service policy khác nhau

Các framework web thường hỗ trợ filter, middleware, guard hoặc decorator/annotation:

```text
HTTP filter/middleware -> authn, coarse check
          |
          v
route guard / annotation -> route action, role thô
          |
          v
controller -> request validation và orchestration
          |
          v
application service -> object-level PDP, transaction, audit
```

**Decorator `@Roles("editor")` hoặc annotation `@PreAuthorize("hasRole('EDITOR')")` chỉ kiểm tra role được mô tả.** Nó không tự biết user có quyền với D-17 thuộc dự án nào.

Một policy annotation tốt phải bao gồm object-level nếu controller đã có dữ liệu cần thiết, hoặc controller/service tiếp tục kiểm tra resource thật. Đừng coi một annotation “protected” là chứng minh toàn bộ đường ghi đã được bảo vệ.

### Những lỗi thường gặp với annotation

- Bỏ annotation trên một method mới.
- Gắn permission trên class nhưng method override làm thay semantics.
- Guard kiểm tra route selector `id` mà không xác minh resource thật.
- Dùng `@PermitAll` quá rộng hoặc cấu hình exception wildcard.
- Bỏ qua việc method security/proxy đã **thực sự được bật và áp dụng** chưa.
- Chỉ kiểm tra trên controller REST, quên service được gọi từ job/GraphQL/RPC.
- Guard được chạy **sau khi** một middleware khác đã ghi dữ liệu hoặc phát file.
- Nhầm `@PostAuthorize` bảo vệ sau return với một phép ngăn **side effect đã xảy ra**.

### Trước hay sau khi gọi service?

**Pre-authorization** thường phù hợp để chặn trước khi đọc dữ liệu nhạy cảm/ghi. **Post-authorization** có thể bổ sung kiểm tra trên object đã được trả về, nhưng nguy hiểm khi:

- Service đã UPDATE/DELETE/ gửi event trước khi post-check.
- Dữ liệu đã được stream/trả một phần.
- Một phần response, log hoặc cache đã chứa dữ liệu chưa có quyền.
- Kết quả service là proxy/lazy object, có side effect ngoài ý định.

Vì vậy **không dùng post-check làm hàng rào duy nhất cho mutation**. Với read, ưu tiên scoped query và check trước serializer; nếu dùng post-check, phải bảo đảm chưa có side effect/phát dữ liệu và object được kiểm tra đúng.

## 6. TypeScript: định nghĩa chủ thể, resource và policy

Ví dụ minh họa một ứng dụng có REST controller. Quy tắc:

- User phải là thành viên active của tenant A và project chứa document.
- Role `viewer` đọc; `editor` đọc và sửa draft; `manager` có thể xóa draft.
- Owner có thể sửa draft nhưng không tự vượt tenant, clearance hoặc legal hold.
- ACL có thể cấp `document.read` hoặc `document.update` trên object cụ thể.
- Classification restricted đòi clearance restricted.
- Các action share/transfer/approve dùng policy và endpoint riêng, không được đi qua `document.update`.
- Mọi điều kiện bắt buộc được kiểm tra **trên server**.

### 6.1. Kiểu dữ liệu và kết quả quyết định

```ts
type Action =
  | "document.read"
  | "document.update"
  | "document.delete";

type Role = "viewer" | "editor" | "manager";
type Clearance = "internal" | "restricted";

type VerifiedPrincipal = {
  id: string;
  sessionId: string;
};

type VerifiedMembership = {
  principalId: string;
  tenantId: string;
  projectIds: readonly string[];
  role: Role;
  clearance: Clearance;
  active: boolean;
};

type DocumentRecord = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerUserId: string;
  status: "draft" | "published" | "locked";
  classification: Clearance;
  legalHold: boolean;
  version: number;
};

type VerifiedAcl = {
  documentId: string;
  tenantId: string;
  principalId: string;
  action: Action;
  active: boolean;
};

type Decision =
  | { effect: "PERMIT"; reason: "DOCUMENT_POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const CLASS_LEVEL: Record<Clearance, number> = {
  internal: 0,
  restricted: 1,
};

const ROLE_ACTIONS: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["document.read"]),
  editor: new Set(["document.read", "document.update"]),
  manager: new Set([
    "document.read", "document.update", "document.delete",
  ]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}
```

**Tên `Verified...` chỉ thể hiện hợp đồng của chương trình.** Nếu tạo object này bằng `request.body as VerifiedMembership`, TypeScript không tự biến thông tin client thành bằng chứng quyền.

### 6.2. Hàm policy thuần cho object/action

```ts
function authorizeDocument(input: {
  actor: VerifiedPrincipal;
  membership: VerifiedMembership | null;
  document: DocumentRecord | null;
  acls: readonly VerifiedAcl[];
  action: Action;
}): Decision {
  const { actor, membership, document, acls, action } = input;

  if (!membership || !membership.active || !document ||
      membership.principalId !== actor.id) {
    return deny("SUBJECT_OR_RESOURCE_INVALID");
  }
  if (membership.tenantId !== document.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (!membership.projectIds.includes(document.projectId)) {
    return deny("PROJECT_SCOPE_DENIED");
  }

  const userLevel = CLASS_LEVEL[membership.clearance];
  const documentLevel = CLASS_LEVEL[document.classification];
  if (userLevel === undefined || documentLevel === undefined ||
      userLevel < documentLevel) {
    return deny("CLASSIFICATION_DENIED");
  }

  // Không cấp bằng một ACL chỉ trùng action nhưng khác document.
  const aclAllows = acls.some((acl) =>
    acl.active &&
    acl.tenantId === document.tenantId &&
    acl.documentId === document.id &&
    acl.principalId === actor.id &&
    acl.action === action
  );

  const roleAllows = ROLE_ACTIONS[membership.role]?.has(action) === true;
  const ownerAllows =
    document.ownerUserId === actor.id &&
    action === "document.update";

  if (!roleAllows && !aclAllows && !ownerAllows) {
    return deny("OBJECT_ACTION_NOT_GRANTED");
  }

  if (action === "document.read") {
    return { effect: "PERMIT", reason: "DOCUMENT_POLICY_MATCHED" };
  }

  if (action === "document.update") {
    if (document.status !== "draft" || document.legalHold) {
      return deny("DOCUMENT_NOT_EDITABLE");
    }
    return { effect: "PERMIT", reason: "DOCUMENT_POLICY_MATCHED" };
  }

  if (action === "document.delete") {
    if (document.status !== "draft" || document.legalHold) {
      return deny("DOCUMENT_CANNOT_BE_DELETED");
    }
    return { effect: "PERMIT", reason: "DOCUMENT_POLICY_MATCHED" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Giới hạn ví dụ:** ứng dụng thật có thể có nhiều role, direct grant ngoài project, graph relations, Deny rules, ACL có thời hạn, hierarchy, field-level và approval. Phải cập nhật policy theo semantics thật, không cho phép người dùng vượt scope chỉ vì một case `roleAllows` trả true.

### Vì sao action là enum/registry?

`Action` trong code do server gắn; không tự parse chuỗi bất kỳ từ HTTP body rồi cast `as Action`. Nếu truyền action không được nhận diện, cần Deny, không dùng `default: read` hoặc `default: permit`.

## 7. TypeScript: Controller mỏng và Application Service có PEP thật

Mẫu được khuyến nghị cho hệ thống có nhiều đường gọi: controller xử lý HTTP, use case/service chịu trách nhiệm kiểm tra resource trong transaction thích hợp.

### 7.1. Parse input với allowlist

```ts
type UpdateDocumentBody = {
  title?: string;
  summary?: string;
};

function parseUpdateBody(raw: unknown): UpdateDocumentBody | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return null;
  }
  const body = raw as Record<string, unknown>;
  const keys = Object.keys(body);
  if (keys.length === 0 ||
      keys.some((key) => !["title", "summary"].includes(key))) {
    return null;
  }
  if (body.title !== undefined &&
      (typeof body.title !== "string" ||
       body.title.trim().length === 0 ||
       body.title.length > 200)) {
    return null;
  }
  if (body.summary !== undefined &&
      (typeof body.summary !== "string" ||
       body.summary.length > 3000)) {
    return null;
  }

  return {
    ...(body.title !== undefined ? { title: body.title as string } : {}),
    ...(body.summary !== undefined
      ? { summary: body.summary as string } : {}),
  };
}
```

`ownerUserId`, `tenantId`, `projectId`, `status`, `approvedBy`, `version` không được thay đổi qua PATCH nội dung thông thường. Một người được sửa nội dung **không tự được chuyển owner, chuyển tenant hoặc phê duyệt**.

### 7.2. Controller định tuyến action, không làm policy bằng UI

```ts
// Pseudocode cho Express-style framework.
async function updateDocumentController(req: HttpRequest) {
  const principal = await requireVerifiedPrincipal(req);
  if (!principal) return unauthorized();

  const body = parseUpdateBody(req.body);
  const tenantId = parseTenantSelector(req.params.tenantId);
  const projectId = parseProjectSelector(req.params.projectId);
  const documentId = parseDocumentSelector(req.params.documentId);
  if (!body || !tenantId || !projectId || !documentId) {
    return badRequest();
  }

  // Controller KHÔNG tự tin role hay ownerId trong body.
  return updateDocumentUseCase({
    actor: principal,
    tenantSelector: tenantId,
    projectSelector: projectId,
    documentSelector: documentId,
    patch: body,
  });
}
```

Tại controller, `tenantSelector`, `projectSelector`, `documentSelector` là dữ liệu yêu cầu. Việc dùng tên `tenantId` hay parse UUID **không biến ID thành đã được cấp quyền**.

### 7.3. Use case thực thi quyền trước commit

```ts
async function updateDocumentUseCase(command: {
  actor: VerifiedPrincipal;
  tenantSelector: string;
  projectSelector: string;
  documentSelector: string;
  patch: UpdateDocumentBody;
}) {
  try {
    return await db.transaction(async (tx) => {
      // Membership cần nạp từ IAM/DB có thẩm quyền.
      const membership = await tx.memberships.loadVerifiedActive({
        userId: command.actor.id,
        tenantId: command.tenantSelector,
      });
      if (!membership) return forbidden();

      // Nạp đúng tenant, project và document thật.
      const document = await tx.documents.findScopedForUpdate({
        tenantId: membership.tenantId,
        projectId: command.projectSelector,
        documentId: command.documentSelector,
      });
      if (!document) return notFound();

      const acls = await tx.acl.findForActorAndDocument({
        tenantId: document.tenantId,
        documentId: document.id,
        userId: command.actor.id,
      });

      const decision = authorizeDocument({
        actor: command.actor,
        membership,
        document,
        acls,
        action: "document.update",
      });
      if (decision.effect !== "PERMIT") return forbidden();

      // Compare-and-swap tránh ghi lên revision/state cũ.
      const affected = await tx.documents.updateConditionally({
        tenantId: document.tenantId,
        projectId: document.projectId,
        id: document.id,
        expectedVersion: document.version,
        expectedStatus: "draft",
        expectedLegalHold: false,
        patch: command.patch,
      });
      if (affected !== 1) throw new Error("STALE_RESOURCE");

      await tx.audit.insert({
        actorId: command.actor.id,
        tenantId: document.tenantId,
        documentId: document.id,
        action: "document.update",
        changedFields: Object.keys(command.patch),
        outcome: "COMMITTED",
      });
      await tx.outbox.insert({
        type: "document.updated",
        tenantId: document.tenantId,
        documentId: document.id,
      });

      return ok({ id: document.id, version: document.version + 1 });
    });
  } catch (error) {
    await recordOperationalErrorSafely(error);
    return serviceUnavailable();
  }
}
```

Đây là **pseudocode**: các helper authentication, repository, transaction và HTTP result cần triển khai thật.

Điểm cốt lõi:

1. **Identity** tới từ authentication, không từ request body.
2. **Membership** là dữ liệu có thẩm quyền trên tenant được chọn.
3. **Resource** được nạp theo tenant/project thực, không chỉ một ID.
4. **PDP** kiểm tra action trên đúng document với membership và ACL.
5. **Conditional update** kiểm tra version/state và affectedRows = 1.
6. Audit/outbox bắt buộc ở cùng transaction, rollback khi chúng thất bại.
7. Nếu service được gọi từ một job khác, use case vẫn có PEP; controller không phải hàng rào duy nhất.

**TOCTOU:** việc khóa document row không tự khóa membership/ACL. Nếu yêu cầu thu hồi quyền phải có hiệu lực trước commit, cần locking/version/epoch/recheck tại DB hoặc authorization store tương ứng. Không dựa vào Permit cũ qua một cửa sổ thu hồi mà policy cấm.

### 7.4. Controller GET vẫn phải dùng DTO phân quyền

```ts
async function getDocumentController(req: HttpRequest) {
  const principal = await requireVerifiedPrincipal(req);
  if (!principal) return unauthorized();

  const result = await getDocumentUseCase({
    actor: principal,
    tenantSelector: req.params.tenantId,
    documentSelector: req.params.documentId,
  });
  // getDocumentUseCase phải thực hiện tenant-scoped query và
  // authorize(document.read) trước khi build field-authorized DTO.
  return result;
}
```

Không trả nguyên ORM model rồi **mới** che field ở browser. API response có thể chứa nội dung nhạy cảm dù giao diện không hiển thị nó.

## 8. Java Spring Security: filter và annotation tại controller

Spring Boot/Spring Security là một ví dụ phổ biến về controller annotation. Các ví dụ dưới đây minh họa **ranh giới trách nhiệm**, không áp đặt một phiên bản framework hoặc toàn bộ cấu hình cần có.

### 8.1. Web filter chain và method security

Một ứng dụng có thể:

- Dùng SecurityFilterChain để xác thực access token/session, khai báo những route thật sự public và yêu cầu authentication với những route còn lại.
- Bật method security (ví dụ `@EnableMethodSecurity` trong cấu hình được hỗ trợ).
- Dùng `@PreAuthorize` cho **coarse permission** khi cần, nhưng vẫn kiểm tra object thật trong application service.
- Đối với route đặc biệt, có policy riêng cho tenant, project, action và trạng thái.

Ví dụ cấu hình tối giản cho hệ thống **resource server đã cấu hình JWT verifier đáng tin**:

```java
@Configuration
@EnableMethodSecurity
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/health/live")
                .permitAll()
            .anyRequest().authenticated()
        );
        http.oauth2ResourceServer(oauth -> oauth.jwt(
            Customizer.withDefaults()
        ));
        return http.build();
    }
}
```

Đây chỉ là **một phần cấu hình**: phải thiết lập issuer/audience/JWT validation, role mapping, session/CSRF nếu dùng cookie và kiểm tra middleware/route khác. `.anyRequest().authenticated()` **không có nghĩa tất cả method đều được phân quyền theo object/action**.

**Không vô hiệu hóa CSRF tùy tiện** với ứng dụng dùng cookie session chỉ để copy cấu hình một REST API dùng bearer token.

### 8.2. Controller chuyển request vào use case

```java
@RestController
@RequestMapping("/tenants/{tenantId}/documents")
public class DocumentController {

    private final DocumentApplicationService documents;

    public DocumentController(DocumentApplicationService documents) {
        this.documents = documents;
    }

    @GetMapping("/{documentId}")
    @PreAuthorize("isAuthenticated()")
    public DocumentView get(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable UUID tenantId,
            @PathVariable UUID documentId) {
        // jwt đã được SecurityFilterChain xác minh.
        // application service vẫn phải xác minh membership và
        // quyền document.read trên resource thật.
        return documents.getAuthorized(
            jwt.getSubject(), tenantId, documentId
        );
    }

    @PatchMapping("/{documentId}")
    @PreAuthorize("hasAuthority('SCOPE_document.update')")
    public DocumentView patch(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable UUID tenantId,
            @PathVariable UUID documentId,
            @Valid @RequestBody UpdateDocumentRequest body) {
        return documents.updateAuthorized(
            jwt.getSubject(), tenantId, documentId, body
        );
    }
}
```

Mã trên là **mẫu minh họa**, không phải một hệ thống Spring hoạt động đầy đủ. `@Valid` kiểm tra định dạng body theo constraints đã định, **không thay object-level permission**. `hasAuthority('SCOPE_document.update')` chỉ chặn **coarse scope**; nó không biết document có nằm ở đúng tenant/project và trạng thái nào.

Với JWT, phải chắc chắn `getSubject()` là principal ID có namespace phù hợp và token đã được xác minh đúng issuer/audience; không chấp nhận `sub` của token từ issuer lạ rồi tra ID trùng.

### 8.3. Service kiểm tra đối tượng ở nơi được gọi từ nhiều entrypoint

```java
@Service
public class DocumentApplicationService {

    private final DocumentRepository repo;
    private final MembershipRepository memberships;
    private final DocumentPolicy policy;
    private final AuditRepository audit;

    @Transactional
    public DocumentView updateAuthorized(
            String actorId, UUID selectedTenantId,
            UUID documentId, UpdateDocumentRequest body) {

        VerifiedMembership member =
            memberships.requireActive(actorId, selectedTenantId);

        Document doc = repo.findInTenantForUpdate(
            member.tenantId(), documentId
        ).orElseThrow(ResourceNotFoundException::new);

        DocumentDecision decision = policy.decide(
            member, "document.update", doc
        );
        if (!decision.permit()) {
            throw new AccessDeniedException("Not permitted");
        }

        if (!doc.isDraft() || doc.hasLegalHold()) {
            throw new AccessDeniedException("Not editable");
        }

        // Ví dụ: repository dùng conditional version/state update,
        // chỉ thay field cho phép; kết quả khác 1 -> rollback/conflict.
        int changed = repo.updateDraftConditionally(
            member.tenantId(), doc.getId(), doc.getVersion(),
            body.title(), body.summary()
        );
        if (changed != 1) {
            throw new ConcurrentModificationException();
        }

        audit.insertCommittedDocumentUpdate(
            actorId, member.tenantId(), doc.getId()
        );
        return repo.findAuthorizedView(member, doc.getId());
    }
}
```

Trong triển khai thật, tránh một transaction kéo dài gây lỗi, chọn isolation/locking nhất quán, audit/outbox bắt buộc được commit cùng mutation; **không** để một exception bị nuốt rồi commit giao dịch sai. `findAuthorizedView` cần projection theo field policy, không trả entity chứa dữ liệu nhạy cảm.

### Điều cần thận trọng với Spring method security

- `@EnableMethodSecurity` phải thực sự được bật và tương thích cách khai báo.
- Các annotation AOP/proxy có thể không áp khi gọi nội bộ `this.someProtectedMethod()` (self-invocation), phụ thuộc phương thức/proxy mode.
- Kiểm tra final/private method, proxying, annotation ở interface/inheritance theo cơ chế đang dùng.
- `@PostAuthorize` trên mutation không thể hoàn tác side effect đã thực hiện.
- `@PreAuthorize("hasRole('MANAGER')")` không tự kiểm tra tenant của document.
- Có thể dùng custom bean `@PreAuthorize("@documentAuth.canEdit(authentication, #documentId)")`, nhưng bean đó phải **tra tài nguyên thật**, tenant, quyền, và xử lý freshness; không chỉ so `documentId` do URL cung cấp.
- Nếu code path gọi service từ scheduler, messaging hoặc test nội bộ, không được giả định controller annotation đã chạy.
- Unit test gọi trực tiếp một object Java mới tạo (không qua Spring proxy) **không chứng minh annotation security có hiệu lực**. Cần integration test chạy qua security filter chain và các proxy thật.

Không nên chỉ dựa vào tên annotation hay khẳng định “framework tự xử lý authorization”; cần kiểm chứng **đúng request path và method execution** trong cấu hình thật.

## 9. Lỗi đặt policy trước khi có dữ liệu cần thiết

Một controller thường nhận `documentId` sớm hơn lúc có `document`. Nếu guard kiểm tra:

```ts
if (user.role === "editor" && req.params.documentId) {
  return next();
}
```

đây **không phải object-level authorization**. Nó chỉ xác nhận user có một role và chuỗi ID không rỗng.

Có ba chiến lược đáng cân nhắc:

1. **Route coarse check trước, resource check trong service:** đơn giản và thường dễ nhất để bảo vệ use case từ nhiều đường vào.
2. **Controller/guard tải resource và ra quyết định:** hợp lệ nếu dữ liệu đầy đủ, an toàn và cùng chính sách; service vẫn bảo vệ side effect hoặc nhận một scope-proof được thiết kế chặt chẽ.
3. **Repository query scoped theo permission:** trả trực tiếp các row actor được phép thao tác, nhưng phải bảo đảm mọi điều kiện action, object, tenant, ABAC và state được diễn đạt đúng; không coi `WHERE owner_id = ?` là toàn bộ policy.

**Không bắt buộc mọi controller phải query resource hai lần.** Quan trọng là xác định **PEP thật nằm ở đâu**, tránh duplicate check mâu thuẫn và bảo đảm service không thể bị gọi bypass mà bỏ permission.

### Tránh N+1 và độ trễ quá mức

Với danh sách 100 tài liệu, gọi PDP và database 100 lần không phải lúc nào cũng hợp lý. Có thể tính tập tài liệu được phép bằng JOIN/filter, batched policy evaluation hoặc data loader đúng scope. Tuy nhiên **tối ưu không được đánh đổi correctness**: lọc tập quyền trước pagination/count, tránh aggregate rò dữ liệu và không dùng một Permit cho phần tử đầu để suy cho toàn bộ lô.

## 10. Controller list, search và pagination

```http
GET /tenants/A/documents?status=published&pageSize=25
```

Một controller `list` cần:

1. Xác minh tenant và action `document.list`.
2. Xác định **phạm vi đối tượng được phép thấy**, bao gồm tenant/project/owner/ACL và classification.
3. Đưa phạm vi đã được xác minh vào repository query.
4. Áp filter, sort, cursor, count **trên tập được phép**, không trên toàn bộ hệ thống.
5. Áp field projection khi trả dữ liệu.

SQL minh họa role project viewer:

```sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN project_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.project_id = d.project_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE d.tenant_id = :verifiedTenantId
  AND d.deleted_at IS NULL
  AND m.role IN ('viewer', 'editor', 'manager')
ORDER BY d.id
LIMIT :validatedPageSize;
```

Query trên minh họa **project membership filter**. Nếu policy có document restricted, owner ACL hoặc Deny đặc biệt, cần bổ sung **trước** khi giới hạn kết quả. `COUNT(*)`, facets, aggregate, autocomplete và search snippets cũng có thể làm lộ resource ngoài quyền.

### Cursor không phải bằng chứng quyền

Cursor trang trước có thể chứa ID document mà user đã mất quyền. Trang kế tiếp phải dùng tenant và policy hiện hành theo contract. Nếu cursor có metadata nhạy cảm, cần ký/bảo vệ nội dung và ràng đúng query scope, không trả ID ngoài quyền qua pagination token.

## 11. Controller cho nested resources

Route:

```http
GET /tenants/A/projects/P-10/documents/D-17/comments/C-9
```

phải xác minh **comment C-9 thật sự thuộc D-17**, D-17 thuộc P-10/A, subject có quyền đọc comment theo chính sách.

```sql
SELECT c.id, c.body
FROM comments AS c
JOIN documents AS d
  ON d.tenant_id = c.tenant_id
 AND d.id = c.document_id
WHERE c.tenant_id = :verifiedTenantId
  AND d.project_id = :projectId
  AND d.id = :documentId
  AND c.id = :commentId
  AND c.deleted_at IS NULL
  AND d.deleted_at IS NULL;
```

Chỉ kiểm tra `document.read(D-17)` rồi cho phép mọi comment/file phía dưới là lỗi nếu policy của child khác parent. Cần xác định **permission theo resource child** và kiểm tra field/classification khi phát dữ liệu.

### Tránh parent spoofing

Attacker lấy comment C-9 của D-99 rồi gọi URL `/documents/D-17/comments/C-9`. Nếu controller chỉ kiểm tra quyền trên D-17 và repository tìm C-9 theo ID đơn, attacker có thể đọc comment ngoài quyền. Query JOIN parent thật + policy trên child sẽ chặn.

## 12. Controller create: kiểm tra quyền trên parent trước khi có child

Với:

```http
POST /tenants/A/projects/P-10/documents
Content-Type: application/json

{ "title": "Bản mới", "ownerUserId": "admin", "tenantId": "B" }
```

document chưa tồn tại. “Object-level check” áp vào **parent project và quyền create**:

- User active trong tenant của project.
- Có `document.create` trong project P-10.
- Project thật thuộc tenant đã xác minh, đang cho phép tạo.
- Chỉ nhận field user được nhập; `tenantId`, `projectId`, `createdBy`, `ownerId` do server tính.
- Tạo document và owner relation trong một transaction nếu yêu cầu nghiệp vụ.
- Ghi audit và trả DTO an toàn sau commit.

Không mở quyền create chỉ vì user có quyền `document.read` đối với một document khác.

## 13. Controller approve, transfer, share và xóa: action riêng

Một controller dùng PATCH để hỗ trợ mọi thay đổi trạng thái rất dễ tạo lỗi nâng quyền:

```http
PATCH /documents/D-17

{ "status": "approved", "ownerId": "attacker", "public": true }
```

Nếu `document.update` được dùng cho các trường này, editor có thể bỏ qua maker-checker, chuyển owner hoặc mở public sharing.

Định nghĩa action rõ:

| Action | Điều kiện đặc biệt thường gặp |
| --- | --- |
| `document.approve` | Role approver, SoD, maker khác checker, revision/snapshot bất biến |
| `document.transfer_owner` | Current owner/admin scope, target hợp lệ, approval, audit |
| `document.share` | Quyền chia sẻ, recipient, permission attenuation, expiry, classification |
| `document.delete` | Quyền xóa, legal hold, retention, trạng thái, impact child |
| `document.export` | Purpose, MFA, field policy, job/file scope |
| `document.update` | Chỉ field cho phép và trạng thái chỉnh sửa |

**Không biến metadata hệ thống thành input tự do.** Controller nên dùng DTO cho từng action, tránh entity binding trực tiếp.

## 14. Controller trả dữ liệu: read permission và field permission

Một user có `document.read` chưa chắc được xem `salaryReport`, `bankAccount` hoặc `internalReviewerNotes`.

```ts
// KHÔNG AN TOÀN: trả nguyên entity có field nhạy cảm.
return res.json(document);

// Tốt hơn: service xây DTO phù hợp với field-level policy.
return res.json(await buildAuthorizedDocumentView({
  actor: verifiedActor,
  document,
  allowedFields: decision.allowedFields,
}));
```

Nếu policy trả nghĩa vụ `mask`, `omit` hoặc `watermark`, controller/service phải xử lý **trước khi gửi response**. Đừng phát raw entity rồi che ở JavaScript frontend. Với streaming/download, phải kiểm tra trước khi ghi byte đầu tiên; không đợi response hoàn thành mới authorize.

### Response cache và SSR

Một response document cho owner có thể chứa dữ liệu hơn response cho viewer. Cache server/CDN phải phân biệt tenant, user/permission/field projection hoặc không cache nội dung nhạy cảm ở vùng dùng chung. Trang HTML render từ server cũng không được chứa field ngoài quyền rồi CSS ẩn.

## 15. Batch Controller: một request chứa nhiều object

```http
POST /tenants/A/documents/bulk-delete

{ "documentIds": ["D-17", "D-18", "D-99"] }
```

Một controller check quyền của D-17 rồi gọi `deleteMany(ids)` là không an toàn. Với lô:

- Xác thực và giới hạn kích thước danh sách.
- Xác minh mỗi ID thuộc tenant đúng; tránh trùng ID hoặc shadow ID.
- Đánh giá `document.delete` cho **từng document**.
- Kiểm tra trạng thái/legal hold/ACL phiên bản hiện hành.
- Xác định **all-or-nothing** hay **partial success**, không làm lộ object không có quyền.
- Với all-or-nothing, một Deny phải làm rollback toàn bộ lô.
- Ghi audit/outbox theo từng resource hoặc batch có đủ chi tiết được phép.

Pseudocode:

```ts
async function bulkDeleteUseCase(cmd: BulkDeleteCommand) {
  return db.transaction(async (tx) => {
    const member = await tx.memberships.requireActive(
      cmd.actor.id, cmd.tenantSelector,
    );
    const ids = validateAndDeduplicateIds(cmd.documentIds);
    if (ids.length === 0 || ids.length > 100) return badRequest();

    const docs = await tx.documents.lockManyInStableOrder({
      tenantId: member.tenantId,
      ids,
    });
    if (docs.length !== ids.length) return notFound();

    for (const doc of docs) {
      const acls = await tx.acl.findForActorAndDocument({
        tenantId: doc.tenantId,
        documentId: doc.id,
        actorId: cmd.actor.id,
      });
      const d = authorizeDocument({
        actor: cmd.actor,
        membership: member,
        document: doc,
        acls,
        action: "document.delete",
      });
      if (d.effect !== "PERMIT") return forbidden();
    }

    const deleted = await tx.documents.deleteConditionally(docs);
    if (deleted !== docs.length) throw new Error("BATCH_CONFLICT");
    await tx.audit.insertBulkDeleteCommitted(cmd.actor.id, docs);
    return ok({ deleted: docs.length });
  });
}
```

**Đây là pseudocode**. Phải dùng transaction thật, conditional delete theo tenant/version/state, kiểm soát DB exceptions và commit/audit. Worker bất đồng bộ phải áp authorization lúc chạy theo hợp đồng, không tin cờ `alreadyAuthorized=true` trong queue.

## 16. Controller không thể là điểm kiểm soát duy nhất của application

```mermaid
sequenceDiagram
    actor U as User
    participant GW as Gateway / AuthN
    participant CT as Controller
    participant SV as Application service / PEP
    participant PDP as Policy
    participant DB as DB / ACL
    U->>GW: PATCH document D-17
    GW->>CT: principal đã xác thực, request
    CT->>CT: Validate route/body, chọn document.update
    CT->>SV: updateDocument(actor, selectors, patch)
    SV->>DB: Đọc membership, document, ACL trong scope
    DB-->>SV: Dữ kiện thật
    SV->>PDP: subject + document.update + D-17 + context
    alt DENY / thiếu dữ kiện
        PDP-->>SV: Không Permit
        SV-->>CT: Không ghi dữ liệu
        CT-->>U: 403/404/503 theo contract
    else PERMIT
        PDP-->>SV: PERMIT
        SV->>DB: UPDATE có tenant/version/state
        DB-->>SV: Commit và audit thành công
        SV-->>CT: DTO an toàn
        CT-->>U: 200 response
    end
```

Với service được gọi qua job, RPC hoặc GraphQL, cùng phương thức `updateDocumentUseCase` phải giữ quyền theo object. Nếu dùng service nội bộ có quyền database rất rộng, **không được nhầm service account với end-user permission**. Khi thay mặt user, cần delegated context/actor có thẩm quyền và audit cả actor trực tiếp lẫn người được đại diện.

### Tránh lỗi confused deputy

Một controller nội bộ có access tới mọi tenant có thể trở thành “đại lý bị lợi dụng” nếu nhận `userId`/`tenantId` từ client rồi dùng service credential truy vấn theo đó. Cần xác minh caller, actor, tenant và delegation ở mỗi trust boundary; không dùng `X-User-Id` chưa ký hoặc `onBehalfOf` tự khai để mở quyền.

## 17. GraphQL, WebSocket, server actions và BFF

**Web authorization** không chỉ là REST controller.

### GraphQL resolver

Một `POST /graphql` có thể chạy nhiều resolver:

```graphql
query {
  first: document(id: "D-17") { id title }
  second: document(id: "D-99") { id title }
}
```

Dù endpoint chung được AuthN, mỗi resolver/field phải enforce permission trên **đúng document**. Guard chung ở `POST /graphql` không phân biệt read với mutation transfer owner.

### WebSocket

Handshake hợp lệ không trao quyền vĩnh viễn trên mọi channel. Mỗi `subscribeDocument(D-99)` và message `approveDocument(D-17)` cần action và object check. Nếu user rời tenant giữa kết nối, cần chính sách reauthorization/ngắt stream.

### Server actions / BFF

Một ứng dụng web có server-side rendering hoặc Backend-for-Frontend có thể expose server action từ nút bấm. UI ẩn nút là tiện ích, nhưng **server action vẫn là endpoint có thể bị gọi** và phải qua authentication + authorization. BFF gọi downstream không được dùng danh tính service để bỏ qua quyền của người dùng.

### Worker và queue consumer

Job nền có thể nhận payload từ một controller đã check quyền. Khi worker chạy sau đó, grant/tenant/role có thể đã đổi. Hãy dùng **use-time authorization** hoặc một delegated task capability được thiết kế với scope, action, expiry, revocation và audit. Queue payload không tự là bằng chứng quyền.

## 18. Thứ tự kiểm tra và fail closed

Một controller an toàn không nên cho chạy side effect trước khi biết decision:

```text
verify identity
  -> parse and normalize route
  -> validate input
  -> verify tenant membership
  -> load real target
  -> evaluate action/object/context
  -> enforce obligations
  -> conditional commit or authorized projection
  -> respond
```

Không được:

```ts
// SAI: ghi trước, check sau.
await db.document.update({ where: { id }, data: req.body });
if (!await canEdit(user, id)) return forbidden();
```

Cũng không được:

```ts
// SAI: exception policy biến thành quyền.
try {
  return await policy.check(subject, action, resource);
} catch {
  return { effect: "PERMIT" };
}
```

Khi thiếu membership, ACL, resource, hoặc policy service lỗi, phải **không thực thi**. Có thể phân biệt `DENY` với `INDETERMINATE`/`STEP_UP_REQUIRED` ở tầng result để trả HTTP code thích hợp, nhưng không để kết quả nào ngoài Permit hợp lệ biến thành side effect.

### HTTP error semantics

| Trường hợp | Mã thường dùng | Hành vi bảo mật |
| --- | --- | --- |
| Chưa xác thực/token sai | 401 | Không gọi use case có side effect |
| Đã xác thực nhưng thiếu quyền | 403 | Không trả dữ liệu/không ghi |
| Object không tồn tại hoặc được che giấu | 404 | Không làm lộ tồn tại ngoài quyền |
| Revision/state/version conflict | 409 | Rollback; khi retry phải check lại |
| Service quyền/DB không thể đánh giá | 503 hoặc lỗi vận hành tương ứng | Fail closed |
| Yêu cầu sai định dạng | 400 | Không parse body thành policy/role tin cậy |

**Status code không thay kiểm tra DB/outbox.** Test từ chối cần xác nhận resource không bị sửa, file không được phát và audit success không được ghi.

## 19. Những lỗi phổ biến trong Controller authorization

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| `if (req.user) next()` cho mọi action | Authentication bị nhầm với authorization | Role/action/resource policy riêng |
| `hasRole("EDITOR")` không check document | Editor project A sửa project B | Tenant/project/object check |
| Controller tin `ownerId` từ body | User tự nhận owner | Server nạp owner/ACL thật |
| Tin URL `tenantId` mà không verify membership | Cross-tenant access | Trusted tenant context |
| `@PreAuthorize` chỉ có role | BOLA/IDOR còn nguyên | Service-level resource PDP |
| `@PostAuthorize` sau UPDATE | Side effect có trước Deny | Pre-check + conditional transaction |
| Method annotation chưa bật/proxy không chạy | Rule tồn tại trên code nhưng không có hiệu lực | Integration test qua framework |
| Self-invocation vượt method proxy | Internal call bỏ annotation | Enforcement bên trong service/use case |
| Generic PATCH nhận raw entity | Mass assignment, chuyển owner, duyệt trái phép | DTO action-specific + field allowlist |
| Controller đọc child chỉ theo ID | Bỏ kiểm tra parent-child | Scoped join + child policy |
| Một PERMIT cho cả batch | Sửa/xóa object không được phép | Check từng phần tử |
| GET có authz, list/search không có | Lộ metadata/count | Authorized query set |
| Controller chỉ bảo vệ REST | GraphQL/worker gọi thẳng service | PEP tại use case |
| Cache response của manager cho viewer | Lộ field restricted | Projection và cache isolation |
| Kiểm tra permission trong frontend | HTTP client khác bypass | Server PEP |
| ACL revoke giữa check và commit | TOCTOU | Transaction/epoch/version |
| Service role bypass all policies | Confused deputy | Service identity + end-user/delegation scope |
| Policy timeout được mặc định Allow | Fail-open | Default deny/fail closed |
| Trả nguyên ORM entity sau Permit | Field-level data leak | Authorized DTO |
| Audit ghi PERMIT là “đã commit” | Sai truy vết | Tách decision và outcome |

## 20. Audit và policy version từ controller đến service

Một event quyết định:

```json
{
  "eventType": "OBJECT_AUTHORIZATION_DECIDED",
  "actorId": "user-lan",
  "selectedTenantId": "tenant-A",
  "verifiedTenantId": "tenant-A",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-17",
  "decision": "DENY",
  "reasonCode": "PROJECT_SCOPE_DENIED",
  "policyVersion": "web-controller-policy-v6",
  "requestId": "req-2842"
}
```

**Selected tenant** do client yêu cầu; **verified tenant** chỉ ghi khi membership được xác minh. Tương tự resource scope chỉ ghi như đã kiểm tra nếu lấy từ nguồn có thẩm quyền.

Khi decision Permit nhưng transaction rollback, audit không được đánh dấu “DOCUMENT_UPDATED”. Có thể ghi event `AUTHORIZATION_PERMITTED` và event `DOCUMENT_UPDATE_FAILED` riêng. Với mutation commit thành công, audit/outbox bắt buộc cần nhất quán với thay đổi dữ liệu.

Thông tin audit hữu ích:

- Actor thật, service/delegated actor khi có.
- Action canonical, resource/tenant/project đã xác minh.
- Policy version, decision, reason code, request/correlation ID.
- Thuộc tính quyết định quan trọng nhưng không lộ bí mật.
- Kết quả thực thi: commit, rollback, denied, timed out.
- Nghĩa vụ: masking, approval, MFA, watermark, audit.

Không ghi raw JWT, session cookie, secret, toàn bộ tài liệu nhạy cảm, body chứa PII hoặc dữ liệu từ tenant khác vào log. **Audit API cũng cần authorization**; người có quyền update document không tự có quyền đọc mọi security log.

## 21. Ma trận kiểm thử Controller authorization

Fixture dùng **hai tenant, nhiều project, role và ID trùng**:

```text
Tenant A:
  Lan: editor active P-10, clearance internal
  Mai: manager active P-10, clearance restricted
  Bình: viewer active P-20, clearance internal
  An: viewer active P-10, clearance internal
  D-17: A/P-10, owner Lan, draft, internal, version 8
  D-18: A/P-10, owner Mai, published, internal
  D-19: A/P-20, owner Bình, draft, internal
  D-20: A/P-10, owner Mai, locked, restricted, legalHold=true

Tenant B:
  Hà: manager active P-10
  D-17: B/P-10, draft, internal (cùng ID hiển thị)

Nested:
  C-9: comment của D-19/A
  C-1: comment của D-17/A
```

| # | Request hoặc tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Lan GET D-17/A | PERMIT nếu đủ quyền read |
| 2 | Lan PATCH title D-17/A | PERMIT nếu state và body hợp lệ |
| 3 | Lan PATCH D-19/A thuộc P-20 | DENY |
| 4 | Lan GET D-17/B bằng tenant A | Chỉ tra A, không lộ B |
| 5 | Lan đổi URL sang tenant B | DENY nếu không có membership B |
| 6 | Bình GET D-19/A tại project của mình | PERMIT theo role/scope |
| 7 | Bình PATCH D-19/A khi chỉ viewer | DENY |
| 8 | An GET D-18/A (project viewer) | PERMIT theo policy read nếu classification đủ |
| 9 | An PATCH D-18/A | DENY |
| 10 | Lan GET D-20 restricted, clearance internal | DENY |
| 11 | Mai GET D-20 restricted, clearance restricted | Có thể PERMIT read nếu policy cho |
| 12 | Mai PATCH D-20 locked/legal hold | DENY |
| 13 | Mai DELETE D-20 legal hold | DENY |
| 14 | Client thêm `ownerId=Lan` trong PATCH D-18 | Reject/không thay owner |
| 15 | Client sửa `tenantId=B` trong JSON | Reject/không ghi tenant B |
| 16 | Client sửa `status=approved` trong PATCH | Không bypass workflow |
| 17 | Token hợp lệ nhưng membership đã inactive | DENY theo contract revocation |
| 18 | `@PreAuthorize` tồn tại nhưng method security tắt | Integration test phải phát hiện bypass |
| 19 | Method gọi nội bộ bỏ qua proxy annotation | Service PEP vẫn chặn |
| 20 | `@PostAuthorize` chạy sau mutation | Không được dùng như hàng rào duy nhất |
| 21 | Route mới không có action policy | Default deny hoặc policy bắt buộc theo contract |
| 22 | User GET tài liệu bằng UUID rất khó đoán ngoài quyền | DENY, UUID không là permission |
| 23 | Gateway Permit report route, service Deny document | Không trả dữ liệu |
| 24 | Header `X-User-Id=admin` giả | Không đổi principal đã xác thực |
| 25 | Body có `role=manager` | Không nâng quyền |
| 26 | CSRF attack trên cookie-authenticated mutation | Bị CSRF controls chặn theo cấu hình |
| 27 | CORS cho một origin nhưng user thiếu quyền | Vẫn DENY ở server |
| 28 | List documents của Lan | Không có D-19/P-20 |
| 29 | COUNT/aggregate theo tenant cho Lan | Không đếm dữ liệu ngoài scope |
| 30 | Search snippet từ D-20 restricted | Không lộ field ngoài quyền |
| 31 | Sort/filter bằng field restricted | Không suy lộ dữ liệu nhạy cảm |
| 32 | Nested URL D-17/C-9 nhưng C-9 thuộc D-19 | DENY/404 |
| 33 | Create document dưới P-20 khi actor chỉ có P-10 | DENY |
| 34 | Create document với `ownerId=admin` | Không tự tạo owner là admin |
| 35 | PATCH có field không nằm trong allowlist | 400/không mutation |
| 36 | PATCH body rỗng hoặc sai kiểu | 400/không mutation |
| 37 | Delete document published chỉ vì manager role | DENY theo lifecycle policy |
| 38 | Share document cho user tenant khác không có cross-tenant policy | DENY |
| 39 | Owner D-17 cố tự approve request mình tạo | SoD Deny theo policy |
| 40 | Transfer owner bằng generic PATCH | Không bypass action transfer |
| 41 | Bulk-delete chứa D-17 và D-19 ngoài project | Không xóa D-19; all-or-nothing không xóa item nào |
| 42 | Hai PATCH cùng version thực thi đồng thời | Một commit, một conflict theo contract |
| 43 | Membership bị revoke giữa check và commit | Không commit trái yêu cầu nhất quán |
| 44 | Document chuyển project giữa check và commit | Scoped conditional write/transaction chặn |
| 45 | Audit bắt buộc insert lỗi | Rollback mutation |
| 46 | PDP timeout/INDETERMINATE | Fail closed, không thay tài nguyên |
| 47 | Service exception dump raw document | Không rò qua response/log |
| 48 | GraphQL resolver gọi document ngoài quyền | DENY theo object, không dựa REST annotation |
| 49 | WebSocket subscription đến D-19 ngoài quyền | Không push dữ liệu |
| 50 | Worker dùng `alreadyAuthorized=true` khi quyền đã revoke | Không bypass use-time policy |
| 51 | BFF/server action bị gọi trực tiếp ngoài UI | Vẫn kiểm tra authorization |
| 52 | Service nội bộ gọi use case không qua controller | Service PEP chặn khi thiếu quyền |
| 53 | Cache DTO manager được trả cho viewer | Không lộ field restricted |
| 54 | API đọc signed URL file không thuộc document | Không phát dữ liệu ngoài quyền |
| 55 | Pagination cursor của tenant B dùng ở A | Không truy ra row B |
| 56 | Retry với decision cũ sau conflict | Đánh giá lại quyền |
| 57 | User có quyền read nhưng không quyền export | Export bị từ chối |
| 58 | Attachment đính kèm cùng ID nhưng khác parent/tenant | Check child và parent thật |
| 59 | Audit viewer tenant B đọc log tenant A | DENY theo audit scope |
| 60 | Response hiển thị `D-19 tồn tại ở P-20` cho Lan | Không lộ metadata ngoài quyền |

### Pseudocode kiểm thử

```ts
test("controller không được sửa document ngoài project", async () => {
  const before = await documents.snapshot("A", "D-19");
  const res = await api.patch(
    "/tenants/A/projects/P-20/documents/D-19",
  ).asUser("lan-editor-p10").withBody({ title: "Tấn công" });

  expect(res.status).not.toBe(200);
  expect(await documents.snapshot("A", "D-19")).toEqual(before);
});

test("PATCH không cho thay owner dù là editor", async () => {
  const before = await documents.ownerOf("A", "D-17");
  const res = await api.patch(
    "/tenants/A/projects/P-10/documents/D-17",
  ).asUser("lan-editor-p10").withBody({
    title: "Bản mới",
    ownerUserId: "user-mai",
  });

  expect(res.status).not.toBe(200);
  expect(await documents.ownerOf("A", "D-17")).toBe(before);
});

test("annotation không thay service PEP", async () => {
  // Test gọi trực tiếp use case, không qua REST controller.
  const res = await applicationService.updateDocumentUseCase({
    actor: authenticatedActor("user-binh"),
    tenantSelector: "A",
    projectSelector: "P-10",
    documentSelector: "D-17",
    patch: { title: "Không hợp lệ" },
  });
  expect(res.status).not.toBe(200);
});

test("PDP failure không để mutation xảy ra", async () => {
  policyService.failNextDecisionWithTimeout();
  const before = await documents.snapshot("A", "D-17");

  const res = await api.patch(
    "/tenants/A/projects/P-10/documents/D-17",
  ).asUser("lan-editor-p10").withBody({ title: "Không commit" });

  expect(res.status).not.toBe(200);
  expect(await documents.snapshot("A", "D-17")).toEqual(before);
  expect(await outbox.count("document.updated", "D-17")).toBe(0);
});

test("nested URL giả parent không cho đọc comment", async () => {
  const res = await api.get(
    "/tenants/A/projects/P-10/documents/D-17/comments/C-9",
  ).asUser("lan-editor-p10");

  expect(res.status).not.toBe(200);
  expect(res.body).not.toContain("C-9-secret");
});

test("method security thật sự chạy qua Spring proxy", async () => {
  // Mô tả test tích hợp: kích hoạt Spring context,
  // security filter chain và gọi qua HTTP/proxy, không new Controller().
  const res = await springHttpAs("viewer")
    .patch("/tenants/A/documents/D-17")
    .withBody({ title: "Không được phép" });
  expect(res.status).not.toBe(200);
});
```

Đây là **pseudocode**: các helper/fixture và framework API phải được hiện thực. Với các test âm tính, cần chứng minh **không có DB mutation, outbox success, export file hoặc response data trái quyền**, không chỉ status HTTP.

## 22. Bài tập tình huống: Controller cho hóa đơn doanh nghiệp

Một web application quản lý hóa đơn:

```text
Tenant -> Department -> Invoice -> LineItem
```

Quy tắc:

- `invoice.read`: member active có quyền xem hóa đơn trong Department được phân công.
- `invoice.update`: editor sửa các field cho phép khi hóa đơn ở `draft`.
- `invoice.approve`: approver đúng tenant/department/hạn mức, **không tự duyệt hóa đơn mình lập**.
- `invoice.export`: action riêng cần quyền xuất, purpose và MFA theo policy.
- `invoice.transfer_owner`: action riêng có target hợp lệ và phê duyệt.
- Create kiểm tra parent Department; nested line cần kiểm tra quan hệ cha–con.
- List/search/count/batch, GraphQL và worker cũng phải áp object-level policy.
- Khi PDP, membership hoặc DB không thể đánh giá: fail closed.

Fixture:

| Actor / tài nguyên | Trạng thái |
| --- | --- |
| An | Editor ở tenant A/Department D-1 |
| Bình | Approver tenant A/D-1 |
| Chi | Viewer tenant A/D-2 |
| Dũng | Approver tenant B/D-1 |
| I-10 | Invoice A/D-1, draft, maker An |
| I-20 | Invoice A/D-2, submitted, maker Chi |
| I-30 | Invoice B/D-1, draft |
| L-10 | Line thuộc I-10/A |
| L-30 | Line thuộc I-30/B |

### Bài 1. Xác định điểm kiểm tra

| Yêu cầu | Controller / service phải làm |
| --- | --- |
| An GET I-10/A | Xác thực An, tenant A, load I-10, quyết định `invoice.read` |
| An PATCH title I-10/A | Validate field, `invoice.update`, state draft, conditional commit |
| An PATCH `departmentId=D-2` | Reject; move phải là action khác |
| An GET I-20/A | DENY vì ngoài Department D-1 nếu không có grant khác |
| An GET I-30/B | DENY cross-tenant |
| An GET `I-10/lines/L-30` | DENY/404 vì line thuộc invoice/tenant khác |
| Bình approve I-10/A | Kiểm tra role, SoD, hạn mức, trạng thái/revision |
| An tự approve I-10/A | DENY nếu maker và checker trùng |
| Chi export I-20 chỉ có viewer | DENY `invoice.export` |
| Dũng dùng role B để approve A | DENY tenant |
| Worker export lúc user đã bị revoke | Recheck theo contract, không tin job flag |

### Bài 2. Tìm lỗi trong controller

```ts
// ĐOẠN CỐ TÌNH SAI:
app.patch("/invoices/:id", async (req, res) => {
  if (!req.user) return res.status(401).end();
  if (req.user.role !== "editor") return res.status(403).end();

  const invoice = await db.invoice.findById(req.params.id);
  await db.invoice.update(req.params.id, req.body);
  return res.json(invoice);
});
```

Các lỗi phải phát hiện:

1. Chưa xác minh tenant, Department và quyền trên **invoice cụ thể**.
2. `findById` không có tenant scope.
3. Chỉ kiểm tra role editor, không có action-specific object policy.
4. PATCH raw body dẫn đến overposting/mass assignment.
5. Không kiểm tra trạng thái draft, legal hold hoặc revision.
6. Không có transaction/conditional update và xử lý TOCTOU.
7. Trả raw entity có thể lộ field bí mật.
8. Thiếu audit/commit consistency.
9. Lỗi DB/policy có thể không được xử lý fail closed.
10. Đường GraphQL/worker gọi service trực tiếp có thể bypass controller.

### Bài 3. Viết SQL scoped query

Với actor đã xác thực, viết query đọc lines của một invoice thuộc Department có active membership:

```text
:verifiedTenantId, :verifiedActorId, :invoiceId
```

Ví dụ:

```sql
SELECT li.id, li.description, li.amount_minor
FROM invoice_lines AS li
JOIN invoices AS i
  ON i.tenant_id = li.tenant_id
 AND i.id = li.invoice_id
JOIN department_memberships AS m
  ON m.tenant_id = i.tenant_id
 AND m.department_id = i.department_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE i.tenant_id = :verifiedTenantId
  AND i.id = :invoiceId
  AND i.deleted_at IS NULL;
```

Query này mới kiểm tra tenant/parent/membership; **chưa tự thực thi mọi role, classification, object ACL hoặc field policy**. Controller/service phải bảo đảm quyết định `invoiceLine.read` đầy đủ trước khi phát line items.

### Bài 4. Thiết kế integration test

Hãy viết test chứng minh:

1. Cùng một user có thể sửa I-10/A nhưng không thể sửa I-20/A ngoài Department.
2. User chỉ có token tenant A không thể đọc I-30/B.
3. Thay `ownerId` hoặc `approvedBy` qua PATCH không tăng quyền.
4. Một comment/line ID được ghép với parent sai bị chặn.
5. Spring method annotation không chạy khi method security bị tắt — integration test phải phát hiện.
6. Backend use case vẫn từ chối khi được gọi không qua REST controller.
7. Audit insert thất bại thì mutation rollback.
8. PDP timeout/unknown action không tạo Permit.
9. Một GET list hoặc GraphQL alias không trả record ngoài quyền.
10. Quyền bị thu hồi giữa check và commit không tạo update trái chính sách.

## 23. Checklist khi review controller mới

- [ ] Request luôn đi qua authentication có cấu hình token/session đúng.
- [ ] Controller/route có **action canonical rõ ràng**, không lấy action từ client.
- [ ] Tenant selector được đối chiếu membership active.
- [ ] Dữ liệu resource thật được nạp bằng scoped query và quan hệ parent đúng.
- [ ] Policy kiểm tra **action trên object cụ thể**, không chỉ role hoặc login.
- [ ] ABAC, classification, owner/ACL, trạng thái và SoD được xét khi cần.
- [ ] DTO request chỉ chứa field được phép, chống mass assignment.
- [ ] Không dùng post-authorization làm bảo vệ duy nhất cho mutation/streaming.
- [ ] Framework annotation/guard thực sự được bật, áp dụng, test qua proxy/filter.
- [ ] Service/use case có PEP nếu bị gọi từ các entrypoint khác.
- [ ] GET/list/count/search và field response đều áp đúng scope.
- [ ] Nested resource kiểm tra parent-child relation thật.
- [ ] Create kiểm tra parent, không tin owner/tenant từ client.
- [ ] Share/approve/transfer/delete/export dùng action chuyên biệt.
- [ ] Batch kiểm tra **từng phần tử**, xử lý all-or-nothing hoặc partial rõ.
- [ ] Transaction và version/state/ACL freshness ngăn TOCTOU.
- [ ] Cache, GraphQL, BFF, WebSocket, worker và file không bypass quyền.
- [ ] Khi policy lỗi/thiếu dữ kiện, không trả resource hoặc commit.
- [ ] Audit phân biệt decision với transaction outcome, không log secret.
- [ ] Có negative và integration tests trên hai tenant, nhiều project, role và ID trùng.

## Ghi nhớ

**Controller authorization** là kiểm soát truy cập ở ranh giới Web Controller/route handler, gắn **authenticated subject** với **action thật**, đối tượng và ngữ cảnh được server xác minh. Ẩn nút ở UI, có role hoặc chỉ dùng annotation authentication **không đủ**. Hãy kết hợp **controller guard/middleware** với **PDP/PEP trên resource thật trong application service**, query có tenant scope, RBAC/ABAC/ACL, field allowlist, workflow/state, transaction/version và audit. Bảo vệ cả REST, GraphQL, BFF, WebSocket, batch và worker; kiểm thử **BOLA/IDOR, mass assignment, bypass annotation, quyền bị thu hồi và lỗi policy**. Nếu không thể chứng minh Permit hợp lệ, phải **deny by default / fail closed** và không cho dữ liệu hoặc side effect trái quyền thoát khỏi server.
