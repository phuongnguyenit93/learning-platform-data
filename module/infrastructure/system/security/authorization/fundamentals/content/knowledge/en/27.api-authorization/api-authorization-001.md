# API endpoint policy: Thiết kế chính sách phân quyền cho từng điểm cuối API

## 1. API endpoint policy là gì?

**API endpoint policy** là tập quy tắc xác định **ai được gọi chức năng nào qua một endpoint**, trên **tài nguyên nào**, trong **tenant và ngữ cảnh nào**, cùng cách hệ thống bắt buộc thực thi quyết định ở server. Một endpoint không chỉ là URL; nó gồm ít nhất **HTTP method, mẫu route, phiên bản API và hành động nghiệp vụ** được handler thực hiện.

Ví dụ:

```http
GET  /api/v1/tenants/T1/documents/D42
POST /api/v1/tenants/T1/documents/D42/publish
```

Hai request cùng nhắc đến document D42 nhưng **không có cùng quyền**. `GET` thường tương ứng với `document:read`, còn `POST .../publish` tương ứng với `document:publish` — một hành động chuyển trạng thái có thể đòi reviewer, MFA và nguyên tắc người tạo không tự duyệt.

Một API có authentication hợp lệ mà chỉ kiểm tra `isLoggedIn()` ở cả hai route vẫn có thể mắc **Broken Function Level Authorization (BFLA)**: user đọc được tài liệu cũng gọi được chức năng publish. Nếu kiểm tra đúng chức năng nhưng bỏ scope document, có thể mắc **Broken Object Level Authorization (BOLA/IDOR)**. Nếu trả hoặc sửa các field không được cấp quyền, có thể mắc lỗi **field-level authorization**.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài này dùng mô hình **subject – action – resource – context** làm nền tảng, kết hợp RBAC, ABAC, ACL/ReBAC, quyền theo object/tenant, quyết định cấp quyền và enforcement tại server.

### Mục tiêu học tập

Sau khi học, người đọc có thể:

1. Phân biệt **endpoint policy**, **business action**, **resource policy**, **tenant isolation** và authentication.
2. Thiết kế danh mục endpoint → action → tài nguyên → điều kiện cấp quyền có thể kiểm toán.
3. Áp dụng **default deny**, least privilege và tách kiểm tra function/object/field theo thứ tự tin cậy.
4. Xây PEP ở server và evaluator PDP dựa trên role, owner, tenant, trạng thái, MFA và SoD.
5. Nhận diện bypass qua route alias, API version, method override, HEAD/OPTIONS, GraphQL/RPC và job nền.
6. Đảm bảo list/create/bulk/update/export/stream cùng chính sách, không rò metadata hoặc gây side effect trái quyền.
7. Xây test dương/âm và audit evidence cho thay đổi policy cũng như action thực thi.

## 2. Endpoint không đồng nghĩa với permission

Một endpoint là **cửa vào** của một chức năng; permission biểu diễn **năng lực nghiệp vụ** cần để gọi chức năng đó. Không nên lấy `GET`, `POST`, `PUT`, `PATCH`, `DELETE` làm toàn bộ chính sách quyền.

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| Endpoint | `POST /documents/:id/publish` | Cửa gọi HTTP |
| Route ID | `document.publish.v1` | Định danh ổn định của handler đã match |
| Business action | `document:publish` | Hành động phải được authorize |
| Subject | `reviewer@T1` | Actor có danh tính/role đã xác minh |
| Resource | `document D43@T1` | Object thực từ data source |
| Context | MFA, trạng thái, thời điểm, mục đích | Điều kiện bổ sung |
| Policy decision | `PERMIT` hoặc `DENY` | Kết luận sau khi xét rule |
| PEP | Middleware/domain service/worker | Chặn hoặc thực hiện action |

Ví dụ khác:

```http
POST /documents                 -> document:create
POST /documents/D43/publish     -> document:publish
POST /documents/D43/export      -> document:export
POST /documents/D43/share       -> document:share
```

Cả bốn đều dùng `POST` nhưng mức đặc quyền khác nhau. Ngược lại, API có thể có nhiều route/verb thực hiện **cùng action nghiệp vụ**; các đường này cần chính sách tương đương, không được bỏ quên alias.

### Khi nào một endpoint có nhiều hành động?

Với RPC endpoint chung như `POST /rpc`, body có thể chọn operation `publishDocument` hoặc `readDocument`. Nếu chỉ có một rule chung `rpc:invoke`, user có thể dùng operation nhạy cảm. Phải map **operation đã được parser/dispatcher xác nhận** sang action cụ thể trước khi thực thi.

Không cho client tự cấp quyền bằng cách gửi:

```json
{"action": "document:read", "operation": "publishDocument"}
```

Backend phải sử dụng **action của handler thực tế**, không sử dụng nhãn action thuận lợi do body khai.

## 3. Bốn câu hỏi authorization trên một request

Từ yêu cầu đến quyết định, API phải trả lời:

1. **Subject:** người hoặc workload thật đang gọi là ai, có tenant membership/entitlement hợp lệ không?
2. **Action:** handler thực sự sắp làm gì và action đó được khai báo rõ không?
3. **Resource:** object hoặc collection/parent nào bị tác động, object thật thuộc tenant/owner/state nào?
4. **Context:** điều kiện cần như MFA, môi trường, thời gian, mục đích, policy version, giới hạn phê duyệt là gì?

```text
authorize(
  subject = verifiedPrincipal,
  action = "document:publish",
  resource = authoritativeDocument("D43"),
  context = {
    tenantId: verifiedActiveTenant,
    mfaVerified: trustedMfaState,
    requestPurpose: serverValidatedPurpose
  }
)
```

**Authentication khác authorization:** token có chữ ký và chưa hết hạn chứng minh một phần danh tính/quyền đã cấp, nhưng không bảo đảm user được publish D43. `document:publish` là một quyết định dựa vào **permission, tenant, object state, owner và context tại thời điểm cần thiết**.

### Những điều không nên mặc định

- Tất cả route có `GET` là công khai; một `GET` có thể đọc PII.
- Tất cả route có `POST` chỉ dành cho admin; có `POST` không nhạy cảm và `POST` cực kỳ nhạy cảm.
- Có quyền `document:read` thì cũng có `document:export`, `document:share` hoặc `document:delete`.
- Có role `tenant_admin@T1` thì được thao tác trên object T2.
- Object không tìm thấy trong tenant nghĩa là có thể tải lại bằng ID không giới hạn để “kiểm tra”.
- Frontend đã ẩn nút publish nên server không cần kiểm tra.

## 4. Ví dụ xuyên suốt: API tài liệu của SaaS đa tenant

Giả sử dịch vụ quản lý tài liệu có tenant `T1` và `T2`.

| User | Tenant/role đã xác minh | Quan hệ quan trọng |
| --- | --- | --- |
| An | `viewer@T1` | Có quyền đọc tài liệu published của T1 |
| Bình | `editor@T1` | Là creator của D42 và D43 |
| Chi | `reviewer@T1` | Có thể xét publish tài liệu ở `in_review` |
| Dũng | `viewer@T2` | Chỉ có quyền ở T2 |

| Document | Tenant | State | Creator | Classification |
| --- | --- | --- | --- | --- |
| D42 | T1 | `draft` | Bình | `internal` |
| D43 | T1 | `in_review` | Bình | `internal` |
| D44 | T1 | `published` | Bình | `internal` |
| D90 | T2 | `published` | Dũng | `internal` |

Chính sách nghiệp vụ minh họa:

- `viewer` đọc tài liệu **published** trong tenant; không đọc nháp hoặc bản review.
- `editor` tạo tài liệu trong tenant, đọc/sửa nháp **do mình tạo**, gửi nháp sang review.
- `reviewer` đọc tài liệu `in_review` và publish nếu không phải creator; publish yêu cầu **MFA hợp lệ**.
- `tenant_admin` (nếu được cấp) quản trị việc chia sẻ theo policy riêng; không tự bypass SoD hoặc tenant isolation.
- Mọi action chỉ chạy trong `verifiedTenantId` được server đối chiếu membership; `deleted` không được trả qua các endpoint thông thường.
- `export`, `delete`, `share` cần policy riêng và **không tự suy từ read**.

Đây là **một mô hình học tập**, không phải rule mặc định cho mọi sản phẩm. Doanh nghiệp thực tế phải xác định ai được xem review, cách share và việc xử lý tài liệu restricted.

## 5. Danh mục endpoint → action → resource

Danh mục trung tâm giúp phát hiện endpoint thiếu guard và làm cơ sở phát triển test:

| Endpoint/route mẫu | Business action | Đối tượng kiểm tra | Điều kiện chính |
| --- | --- | --- | --- |
| `GET /tenants/:tid/documents` | `document:list` | Collection trong tenant | Membership, chỉ trả object được phép |
| `POST /tenants/:tid/documents` | `document:create` | Collection/tenant | Role editor, tenant đã xác minh |
| `GET /tenants/:tid/documents/:id` | `document:read` | Document thực | Tenant + role/owner + state |
| `PATCH /tenants/:tid/documents/:id` | `document:update-content` | Document thực | Creator/editor, draft, field allowlist |
| `POST /tenants/:tid/documents/:id/submit` | `document:submit-review` | Document thực | Creator/editor, draft |
| `POST /tenants/:tid/documents/:id/publish` | `document:publish` | Document thực | Reviewer, in_review, khác creator, MFA |
| `POST /tenants/:tid/documents/:id/export` | `document:export` | Document thực | Permission export riêng và field policy |
| `PATCH /tenants/:tid/documents/:id/acl` | `document:share` | Document + grant target | Policy quản lý chia sẻ riêng |
| `DELETE /tenants/:tid/documents/:id` | `document:delete` | Document thực | Permission delete riêng, state/legal hold |

Không nhất thiết endpoint nào cũng cần **một permission mới**; điều quan trọng là tránh gộp những action có **rủi ro và quyết định khác nhau** vào một quyền quá rộng. Một route `GET` có thể là `document:read`, nhưng `GET /documents/:id/audit` có thể cần `document:audit:read` riêng.

### Vì sao phải ghi cả resource type?

`document:create` không có `documentId` tồn tại. Quyết định phải xét **tenant/collection hoặc parent project**, và object mới phải được gắn tenant từ nguồn server. Nếu middleware yêu cầu tìm object theo `id` cho mọi route, nó sẽ không bảo vệ create đúng cách.

`document:list` cũng không có ID đơn lẻ; kết quả phải được **lọc theo object-level predicate trước count, sort và pagination**. Cho phép vào endpoint không có nghĩa được nhìn mọi row trong tenant.

## 6. Policy kết hợp RBAC, ABAC, ReBAC và tenant scope

Không có một mô hình nào tự giải quyết mọi lớp:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **RBAC** | Role nào có chức năng? | `reviewer → document:publish` |
| **ABAC** | Tài nguyên/ngữ cảnh có thỏa không? | `status=in_review`, MFA=true |
| **Object-level ACL/ReBAC** | Subject có quan hệ với object không? | Creator của D42; team share cho D44 |
| **Tenant isolation** | Quyền có đúng scope tenant không? | `role@T1` không cấp quyền cho D90@T2 |
| **Field-level authorization** | Trường nào được đọc/sửa? | Không cho PATCH `tenantId`, `createdBy`, `approvalBy` |
| **SoD** | Người làm bước trước có được làm bước sau không? | Creator không tự publish |
| **PEP/PDP/PIP** | Có quyết định được thực thi từ dữ liệu tin cậy không? | PEP chỉ tiếp tục khi `PERMIT` hợp lệ |

Ví dụ biểu thức publish:

```text
canPublish(actor, document, ctx) =
  authenticated(actor)
  AND activeMembership(actor, ctx.verifiedTenantId)
  AND hasPermission(actor, "document:publish", ctx.verifiedTenantId)
  AND document.tenantId == ctx.verifiedTenantId
  AND document.status == in_review
  AND document.createdBy != actor.id
  AND trustedMfaVerified(ctx) == true
  AND noMandatoryDeny
```

Cho dù Chi có `reviewer@T1`, `POST /.../D90/publish` vẫn không thể hợp lệ vì D90 thuộc T2; cho dù Bình là editor/creator của D43, Bình không tự được publish vì thiếu reviewer và vi phạm SoD theo ví dụ.

## 7. Default deny và chính sách cho route chưa khai báo

**Default deny** nghĩa chỉ những route/operation đã được đăng ký **và** có quyết định `PERMIT` từ policy thích hợp mới được thực thi. Không nên xem việc quên khai báo là “route công khai”.

```text
Nếu route không có authz descriptor
  => không gọi handler bảo vệ.

Nếu không xác thực được subject
  => không gọi handler bảo vệ.

Nếu PDP trả DENY, NOT_APPLICABLE, INDETERMINATE hoặc lỗi
  => không thực thi action bảo vệ.

Chỉ khi PDP trả PERMIT cuối hợp lệ
  => mới thực thi handler với scope và field constraints.
```

Với endpoint **public có chủ ý** (ví dụ trang health check không tiết lộ dữ liệu), khai báo `access: public` rõ ràng và review nội dung trả ra. Không dùng “thiếu cấu hình policy” làm dấu hiệu public.

### Deny không đồng nghĩa luôn trả HTTP 403

| Trường hợp | Hành vi phổ biến |
| --- | --- |
| Thiếu authentication | `401` theo cơ chế xác thực |
| Authenticated nhưng thiếu permission | `403`, hoặc `404` để tránh lộ object |
| Object không có trong phạm vi tenant | Thường dùng `404`/thông báo chung |
| Policy/PIP lỗi, không thể xác minh | `500`/`503` tùy API, không thực thi |
| Object version/state thay đổi | `409` hoặc response phù hợp hợp đồng |
| Hành vi cố ý public | Chạy đúng handler được đánh dấu public |

**Fail closed** nói về **không công bố dữ liệu/không thực thi side effect**, không bắt mọi lỗi phải là `403`. Internal reason code và audit cũng phải được bảo vệ để không làm lộ sự tồn tại của object T2.

## 8. Trình tự đánh giá tại server và các nguồn tin cậy

```mermaid
flowchart TD
    A["Request vào API"] --> B["Router match route ID và HTTP method thực"]
    B --> C{"Policy descriptor tồn tại?"}
    C -->|Không| D["Default deny; không chạy handler"]
    C -->|Có| E["Xác thực principal hoặc public rule tường minh"]
    E --> F["Xác minh tenant và membership bằng server"]
    F --> G["Tải resource/parent theo scope từ PIP"]
    G --> H["PDP xét action, role, object, context"]
    H --> I{"PERMIT cuối hợp lệ?"}
    I -->|Không| D
    I -->|Có| J["PEP ràng buộc DB/field và thực hiện handler"]
    J --> K["Serialize DTO được phép + audit outcome"]
```

**Nguồn tin cậy không đến từ mỗi request body:**

| Dữ kiện | Nguồn phù hợp | Không được tin |
| --- | --- | --- |
| Subject ID | Session/token đã xác minh hoặc workload identity | `X-User-ID` client tự gửi |
| Route/action | Router và descriptor được code review | `body.action`, tên nút bấm |
| Tenant được chọn | Server resolver đối chiếu membership | `:tid`, header tenant chưa kiểm chứng |
| Role và permission | IAM/entitlement/PIP theo tenant, còn hiệu lực | Mảng role từ client |
| Resource tenant, creator, state | Repository/resource owner | `body.createdBy`, `body.status` cũ |
| Object/team ACL | Dữ liệu quan hệ được quản trị đúng quyền | ID hoặc `canEdit=true` client tự khai |
| MFA | Session/IdP xác minh độ tươi | Header `mfa=true` |
| Policy version | PAP/policy store phát hành | Policy tạm trong request |

Một hệ thống có thể nạp resource trước khi gọi PDP hoặc để PDP dùng PIP trực tiếp; điều cần kiểm tra là **không trả resource, field, metadata, hoặc thực hiện write** ngoài scope khi quyết định chưa được phép.

## 9. Policy-as-data và chính sách gắn route

Có thể biểu diễn policy endpoint bằng YAML/JSON/DSL để mọi đường đi có ID, action và rào chắn rõ ràng. Ví dụ **pseudocode**, không phải cú pháp chuẩn của một policy engine cụ thể:

```yaml
policyId: document-api-v1
version: 4
defaultDecision: DENY

routes:
  - routeId: document.get.v1
    method: GET
    routePattern: /api/v1/tenants/:tid/documents/:id
    action: document:read
    resourceLoader: documentByIdAndVerifiedTenant
    rules: [activeMembership, tenantMatch, canReadDocument]

  - routeId: document.publish.v1
    method: POST
    routePattern: /api/v1/tenants/:tid/documents/:id/publish
    action: document:publish
    resourceLoader: documentByIdAndVerifiedTenant
    rules:
      - activeMembership
      - tenantMatch
      - hasReviewerPermission
      - statusInReview
      - actorNotCreator
      - trustedMfa

onMissingRouteDescriptor: DENY
onMissingRequiredAttribute: DO_NOT_PERMIT
onPolicyEvaluationError: DO_NOT_PERMIT
```

Một rule list dạng trên mang nghĩa **đồng thời phải thỏa tất cả điều kiện bắt buộc**, không phải chỉ cần một rule trả `PERMIT` rồi bỏ qua deny ở rule khác. Nếu tổ chức cho phép kết hợp `OR` giữa nhiều đường cấp quyền, cần định nghĩa **combining algorithm** tường minh và giữ những rào chắn global/tenant bắt buộc.

### Policy không nên được bảo vệ chỉ bằng tên

Đặt key `adminOnly=true` không có nghĩa endpoint đã được bảo vệ. Cần thấy **handler nhận đúng descriptor, PDP chạy đúng policy version, PEP chặn khi thiếu quyền và test thực tế**. Nếu YAML chưa được nạp, sai route match hoặc quá trình phát hành lỗi, service không được âm thầm fallback sang allow.

## 10. TypeScript: route registry có phân loại action

Ví dụ sau định nghĩa route ID gắn với action ở **server**, không để client cung cấp action cho PDP:

```ts
type Action =
  | "document:list"
  | "document:create"
  | "document:read"
  | "document:update-content"
  | "document:submit-review"
  | "document:publish"
  | "document:export"
  | "document:share"
  | "document:delete";

type ResourceKind = "tenant-collection" | "document";

type RouteDefinition = {
  method: "GET" | "POST" | "PATCH" | "DELETE";
  action: Action;
  resourceKind: ResourceKind;
  access: "authenticated";
};

const ROUTES = {
  "document.list.v1": {
    method: "GET", action: "document:list",
    resourceKind: "tenant-collection", access: "authenticated",
  },
  "document.create.v1": {
    method: "POST", action: "document:create",
    resourceKind: "tenant-collection", access: "authenticated",
  },
  "document.get.v1": {
    method: "GET", action: "document:read",
    resourceKind: "document", access: "authenticated",
  },
  "document.patch.v1": {
    method: "PATCH", action: "document:update-content",
    resourceKind: "document", access: "authenticated",
  },
  "document.submit.v1": {
    method: "POST", action: "document:submit-review",
    resourceKind: "document", access: "authenticated",
  },
  "document.publish.v1": {
    method: "POST", action: "document:publish",
    resourceKind: "document", access: "authenticated",
  },
  "document.export.v1": {
    method: "POST", action: "document:export",
    resourceKind: "document", access: "authenticated",
  },
  "document.share.v1": {
    method: "PATCH", action: "document:share",
    resourceKind: "document", access: "authenticated",
  },
  "document.delete.v1": {
    method: "DELETE", action: "document:delete",
    resourceKind: "document", access: "authenticated",
  },
} as const satisfies Record<string, RouteDefinition>;

type RouteId = keyof typeof ROUTES;

function getProtectedRouteDefinition(
  matchedRouteId: string,
  effectiveMethod: string,
): RouteDefinition {
  if (!Object.prototype.hasOwnProperty.call(ROUTES, matchedRouteId)) {
    throw new MissingEndpointPolicyError();
  }
  const def = ROUTES[matchedRouteId as RouteId];
  if (def.method !== effectiveMethod) {
    throw new MethodPolicyMismatchError();
  }
  return def;
}
```

**Quan trọng:** code chỉ biểu diễn **registry và guard**; framework router phải map **đúng route đã match** sang `RouteId`. Không được lấy một route ID tùy ý do client gửi để đánh lừa registry. Một endpoint mới chưa được đăng ký phải **không được đi qua guard mà vẫn chạy handler**.

### Vì sao cần kiểm tra cả method thực?

Nếu API chấp nhận method override hoặc proxy rewrite, request trên wire có thể là `POST` nhưng handler thực tế chạy `PATCH`/`DELETE`. Authorization phải dựa vào **hành động thực sự được thực thi**, không chỉ method ban đầu mà một middleware đã kiểm tra trước khi route được viết lại. Tốt nhất giới hạn hoặc vô hiệu method override nếu sản phẩm không có nhu cầu.

## 11. TypeScript: quyết định theo tenant, role và object state

Mã sau là ví dụ một **PDP thu nhỏ**, không phải framework authorization đầy đủ. Dữ liệu từ IAM/resource adapter phải được validate **schema runtime** trước khi dùng.

```ts
type Role = "viewer" | "editor" | "reviewer" | "tenant_admin";
type DocumentState =
  | "draft" | "in_review" | "published" | "archived" | "deleted";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  createdBy: string;
  state: DocumentState;
  classification: "internal" | "restricted";
  version: number;
};

type TrustedContext = {
  subjectId: string;
  verifiedTenantId: string;
  membership: Membership | null;
  document: Document | null;
  mfaVerified: boolean;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function authorizeDocumentAction(
  action: Action,
  ctx: TrustedContext,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  const m = ctx.membership;
  if (!m || m.active !== true ||
      m.userId !== ctx.subjectId ||
      m.tenantId !== ctx.verifiedTenantId) {
    return deny("invalid-tenant-membership");
  }
  if (!["viewer", "editor", "reviewer", "tenant_admin"].includes(m.role) ||
      typeof ctx.mfaVerified !== "boolean") {
    throw new Error("invalid-authorization-attributes");
  }

  if (action === "document:create") {
    return m.role === "editor"
      ? { effect: "PERMIT", reasonCode: "tenant-editor-create" }
      : deny("missing-create-permission");
  }
  if (action === "document:list") {
    // Đây chỉ là quyền gọi endpoint; row-level filter vẫn bắt buộc.
    return { effect: "PERMIT", reasonCode: "tenant-document-list" };
  }

  const doc = ctx.document;
  if (!doc) return deny("document-not-found-in-scope");
  if (doc.tenantId !== ctx.verifiedTenantId) {
    return deny("document-tenant-mismatch");
  }
  if (!["draft", "in_review", "published", "archived", "deleted"]
      .includes(doc.state) ||
      !["internal", "restricted"].includes(doc.classification) ||
      !Number.isSafeInteger(doc.version) || doc.version < 0) {
    throw new Error("invalid-resource-attributes");
  }
  if (doc.state === "deleted") return deny("deleted-resource");
  // Ví dụ này chưa cấp quyền đọc/sửa restricted qua endpoint thường.
  if (doc.classification !== "internal") {
    return deny("restricted-policy-not-available");
  }

  switch (action) {
    case "document:read":
      if (doc.state === "published") {
        return { effect: "PERMIT", reasonCode: "published-tenant-read" };
      }
      if (m.role === "editor" && doc.createdBy === ctx.subjectId &&
          doc.state === "draft") {
        return { effect: "PERMIT", reasonCode: "creator-draft-read" };
      }
      if (m.role === "reviewer" && doc.state === "in_review") {
        return { effect: "PERMIT", reasonCode: "reviewer-review-read" };
      }
      break;

    case "document:update-content":
      if (m.role === "editor" && doc.createdBy === ctx.subjectId &&
          doc.state === "draft") {
        return { effect: "PERMIT", reasonCode: "creator-draft-edit" };
      }
      break;

    case "document:submit-review":
      if (m.role === "editor" && doc.createdBy === ctx.subjectId &&
          doc.state === "draft") {
        return { effect: "PERMIT", reasonCode: "creator-submit-review" };
      }
      break;

    case "document:publish":
      if (m.role === "reviewer" && doc.state === "in_review" &&
          doc.createdBy !== ctx.subjectId && ctx.mfaVerified === true) {
        return { effect: "PERMIT", reasonCode: "independent-publish" };
      }
      break;

    // Không tự mở quyền export/share/delete khi chưa có policy riêng.
    case "document:export":
    case "document:share":
    case "document:delete":
      return deny("explicit-privileged-policy-required");
  }
  return deny("no-applicable-document-rule");
}
```

Hàm này cố ý **không cho phép** `export`, `share`, `delete` vì chưa định nghĩa policy cụ thể; đó là **default deny**, không phải sản phẩm hoàn chỉnh. Trong thực tế `document:list` cũng cần giới hạn bằng collection/project ACL, classification và điều kiện khác nếu nghiệp vụ yêu cầu; `PERMIT` gọi endpoint không phải `PERMIT` trả mọi row.

### Các ví dụ quyết định

| Request | Kết quả | Lý do |
| --- | --- | --- |
| An đọc D44 T1 | `PERMIT` | Viewer, published, đúng tenant |
| An đọc D42 T1 | `DENY` | Viewer không đọc draft |
| Bình sửa D42 T1 | `PERMIT` | Editor/creator, draft |
| Bình publish D43 T1 | `DENY` | Không có reviewer, đồng thời creator |
| Chi đọc D43 T1 | `PERMIT` | Reviewer, in_review |
| Chi publish D43 T1, MFA=true | `PERMIT` | Reviewer độc lập, đúng state |
| Chi publish D43 T1, MFA=false | `DENY` | Thiếu step-up |
| Dũng ở T2 đọc D44 T1 | `DENY` | Membership T2 không cấp quyền T1 |
| An gọi export D44 T1 | `DENY` | Export cần policy riêng |

`PERMIT` trong bảng giả định adapter cung cấp dữ liệu chính xác và không có deny global bổ sung. Nếu không xác minh được tenant, role hoặc state do PIP lỗi, **không được tự biến thành PERMIT**.

## 12. Chặn tại PEP, không chỉ trong một màn hình

PEP phải chạy **ở điểm thực thi server** bất kể request đến từ frontend, curl, mobile, script hay một service khác. Kiến trúc middleware thông dụng:

```text
Router match endpoint + HTTP method
  -> Authentication (hoặc explicit public)
  -> Verified tenant resolution
  -> PIP load membership/resource/ACL
  -> PDP evaluate subject, action, resource, context
  -> Chỉ khi PERMIT: handler/domain action
  -> Object/field enforcement tại DB/serializer
  -> Response và audit decision/outcome
```

Thành phần “global guard” ở gateway có thể là lớp bổ sung hữu ích, nhưng không thay domain authorization khi handler thay đổi resource, parent, owner, state hoặc field. Một service nội bộ gọi thẳng repository vẫn phải chịu kiểm soát tương đương; không chỉ tin rằng traffic bên trong mạng đã an toàn.

### Không kiểm tra sau khi đã gây side effect

```ts
// SAI: bản ghi đã sửa trước khi quyết định quyền được kiểm chứng.
await documents.update(documentId, body);
const decision = await authorizeDocumentAction(action, ctx);
if (decision.effect !== "PERMIT") throw new ForbiddenError();
```

**Thứ tự đúng:** lấy dữ liệu cần thiết từ nguồn tin cậy, đánh giá quyền, bảo vệ điều kiện tại commit và **chỉ khi đó** thực hiện write. Nếu handler gửi message/webhook trước khi check, `403` trả về sau đó vẫn là lỗi nghiêm trọng.

## 13. Pseudocode handler GET và PATCH theo route ID

Ví dụ dưới áp dụng registry và evaluator, với các adapter giả định. Mục tiêu là minh họa cách **action đến từ route**, **tenant đến từ session đã xác minh**, **document đến từ repository**.

```ts
async function documentEndpointHandler(request: Request) {
  const matched = matchAndValidateServerRoute(request);
  const def = getProtectedRouteDefinition(
    matched.routeId, matched.effectiveMethod
  );
  const session = await requireVerifiedSession(request);
  const tenantId = await resolveVerifiedTenant(
    session, matched.params.tid
  );

  let context: TrustedContext;
  try {
    const membership = await loadTenantMembership(
      session.subjectId, tenantId
    );
    const document = def.resourceKind === "document"
      ? await loadDocumentByIdAndTenant(matched.params.id, tenantId)
      : null;
    context = {
      subjectId: session.subjectId,
      verifiedTenantId: tenantId,
      membership,
      document,
      mfaVerified: await loadVerifiedMfaState(session),
    };
  } catch (error) {
    await auditAuthorizationEvaluationFailureBestEffort({
      routeId: matched.routeId,
      actorId: session.subjectId,
      tenantId,
      reasonCode: "trusted-data-unavailable",
    });
    throw new AuthorizationUnavailableError();
  }

  const decision = authorizeDocumentAction(def.action, context);
  if (decision.effect !== "PERMIT") {
    await auditAuthorizationDenyBestEffort({
      actorId: session.subjectId,
      tenantId,
      action: def.action,
      reasonCode: decision.reasonCode,
    });
    throw new ForbiddenOrNotFoundError();
  }

  // Chính handler theo route thực cũng phải bảo đảm field/DB constraints.
  return dispatchAuthorizedRoute(matched.routeId, {
    session,
    tenantId,
    document: context.document,
    expectedDocumentVersion: context.document?.version,
    request,
  });
}
```

`matchAndValidateServerRoute`, `dispatchAuthorizedRoute` và adapter là **pseudocode**, không phải hàm tự tồn tại. Nếu domain handler thực hiện thêm action khác với `def.action` (ví dụ PATCH tự tạo share ACL), phải authorize action phát sinh **riêng**. Audit và error handling không được vô tình trả raw document hoặc token.

**Lưu ý:** ví dụ map route thành policy, nhưng một request PATCH còn phải lọc **field được phép sửa**, kiểm state/version tại commit. Chỉ kiểm tra `document:update-content` không cho phép body cập nhật `tenantId`, `createdBy`, `classification` hoặc `approvedBy`.

## 14. Endpoint tạo mới: authorize trên collection và parent

Ở `POST /tenants/T1/documents`, document chưa tồn tại nên không thể tải `document.tenantId` từ DB theo ID mới. Thay vào đó, kiểm soát:

1. **Actor được xác thực** và tenant T1 đã được server xác minh.
2. **Collection/parent** nhận document thuộc T1, còn hiệu lực, actor có `document:create` trong scope đó.
3. **Input field allowlist** chỉ nhận trường có thể tạo; không nhận `tenantId`, `createdBy`, `publishedBy` từ client như thuộc tính có thẩm quyền.
4. **ID, tenant, creator, state mặc định** được gán bởi server tại thời điểm ghi.
5. **Constraint DB** ngăn tạo record gắn parent khác tenant hoặc tham chiếu chéo tenant.
6. Nếu tạo document kèm attachment, ACL hoặc task, từng side effect có action và scope phù hợp.

### Phản ví dụ mass assignment

```json
{
  "title": "Hồ sơ mới",
  "body": "Nội dung",
  "tenantId": "T2",
  "createdBy": "admin-T2",
  "state": "published",
  "acl": [{"role": "everyone", "action": "edit"}]
}
```

Nếu backend thực hiện `db.create({...request.body})`, một actor editor T1 có thể cố tạo resource ở T2 hoặc tự publish. **Endpoint policy có `PERMIT` cho `document:create` không đồng nghĩa mọi field trong body được phép.**

### Dựng input có schema tường minh

```ts
type CreateDocumentInput = {
  title: string;
  body: string;
};

function parseCreateDocument(body: unknown): CreateDocumentInput {
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    throw new BadRequestError();
  }
  const value = body as Record<string, unknown>;
  const allowedKeys = new Set(["title", "body"]);
  if (Object.keys(value).some(key => !allowedKeys.has(key))) {
    throw new BadRequestError("unexpected-create-field");
  }
  if (typeof value.title !== "string" ||
      typeof value.body !== "string" ||
      value.title.length < 1 || value.title.length > 200 ||
      value.body.length > 100_000) {
    throw new BadRequestError("invalid-document-fields");
  }
  return { title: value.title, body: value.body };
}

async function createDocumentForEditor(
  ctx: TrustedContext,
  rawBody: unknown,
) {
  if (authorizeDocumentAction("document:create", ctx).effect !== "PERMIT") {
    throw new ForbiddenError();
  }
  const input = parseCreateDocument(rawBody);
  return repository.createWithServerFields({
    id: createServerSideId(),
    tenantId: ctx.verifiedTenantId,
    createdBy: ctx.subjectId,
    state: "draft",
    classification: "internal",
    title: input.title,
    body: input.body,
  });
}
```

Ví dụ chỉ có hai input field; production còn cần kiểm soát file size, sanitization, quota, parent ACL, database constraint và kiểm thử **không có bản ghi nào được tạo ở T2**. Schema input không thay thế authorization, cũng như authorization không thay validation.

## 15. Endpoint list/search: kiểm soát row trước count và pagination

`GET /tenants/T1/documents` cần permission gọi endpoint (`document:list`) **và** chính sách xem từng object. Không được chỉ kiểm tra user cùng tenant rồi trả mọi document T1 khi có `draft` hoặc `in_review` riêng tư.

Trong ví dụ mẫu, danh sách document được phép gồm:

```text
member@T1
  AND (
    document.state == published
    OR (role == editor AND document.createdBy == actor.id
        AND document.state == draft)
    OR (role == reviewer AND document.state == in_review)
  )
  AND document.classification == internal
  AND document.tenantId == verifiedTenantId
```

Ví dụ SQL minh họa predicate:

```sql
-- Tham số :role đến từ membership store, không phải query param.
-- :subject_id, :verified_tenant_id đã được server xác minh.
SELECT d.id, d.title, d.state, d.version
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.classification = 'internal'
  AND d.state <> 'deleted'
  AND (
    d.state = 'published'
    OR (:role = 'editor'
        AND d.created_by = :subject_id AND d.state = 'draft')
    OR (:role = 'reviewer' AND d.state = 'in_review')
  )
ORDER BY d.id
LIMIT :validated_limit OFFSET :validated_offset;
```

**Khi đếm kết quả**, dùng cùng predicate bảo vệ như truy vấn list. Tương tự, search snippets, faceting, sort, autocomplete và `totalCount` không được tiết lộ thông tin về document mà actor không có quyền xem. Nếu dùng search index eventual consistency, có thể cần kiểm tra lại resource quyền nhạy cảm trước khi công bố.

### Sort và filter trên field nhạy cảm

Ngay cả khi bỏ `riskScore` khỏi response, API cho `sortBy=riskScore` hoặc `filter.internalNotes=...` có thể tiết lộ kết quả gián tiếp. **Field-level authorization còn bao gồm quyền tìm kiếm/lọc/sắp xếp**, không chỉ quyền nhận giá trị.

Đối với phân trang, không nên áp `LIMIT` trên toàn bộ collection rồi xóa row trái quyền ở cuối nếu `totalCount`, cursor và trang bị trống vẫn làm lộ dữ liệu hoặc tạo kết quả không nhất quán. Tối ưu hóa query phải giữ đúng semantics policy.

## 16. SQL: bảo vệ trạng thái và tenant tại thời điểm ghi

**TOCTOU** xảy ra nếu API kiểm quyền trên document `in_review` nhưng trước khi ghi thì document đã bị publish, role bị thu hồi hoặc creator/ACL thay đổi.

```mermaid
sequenceDiagram
    actor Reviewer as Chi
    participant API as Publish API / PEP
    participant PDP as PDP + PIP
    participant DB as Documents DB
    actor Editor as Bình
    Reviewer->>API: POST /D43/publish
    API->>PDP: reviewer, tenant T1, MFA, D43 in_review
    PDP-->>API: PERMIT trên snapshot/version 5
    Editor->>DB: Thay D43 sang trạng thái khác đúng quyền
    DB-->>Editor: version 6
    API->>DB: UPDATE với tenant, state và expected_version=5
    DB-->>API: 0 row; không publish
    API-->>Reviewer: Conflict hoặc từ chối phù hợp
```

Ví dụ cập nhật có điều kiện trong PostgreSQL:

```sql
-- Role/subject/tenant là giá trị đã được server xác minh.
-- MFA, policy context và permission nguồn còn phải được PEP/PDP bảo đảm.
UPDATE documents AS d
SET state = 'published',
    published_by = :reviewer_id,
    published_at = CURRENT_TIMESTAMP,
    version = d.version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.state = 'in_review'
  AND d.created_by <> :reviewer_id
  AND d.version = :expected_document_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = :verified_tenant_id
      AND m.subject_id = :reviewer_id
      AND m.role = 'reviewer'
      AND m.active = TRUE
  )
RETURNING d.id, d.tenant_id, d.state, d.version;
```

Điểm cần hiểu:

- **Không có row được cập nhật** nếu object khác tenant, không còn `in_review`, đã đổi version, reviewer là creator hoặc không có membership local đúng điều kiện.
- Câu SQL **không tự xác minh MFA** hoặc quyền lấy từ IdP bên ngoài; những rào chắn ấy cần được đánh giá và bảo đảm nhất quán theo thiết kế.
- Nếu membership/role ở service khác DB, điều kiện `EXISTS` trên bảng local có thể stale. Cần xác định nguồn thẩm quyền và cam kết thu hồi.
- Một transaction ghi event/outbox nên được phối hợp với update, không phát event “published” trước khi commit thật.
- `UPDATE ... RETURNING` 0 row phải được xử lý như **không thành công**, không trả `200 Published` dựa trên quyết định PDP trước đó.

### Tránh nhầm permission update và transition

`PATCH /documents/D43` không được cho sửa trực tiếp `state="published"` khi chính sách yêu cầu đi qua action `document:publish`. Handler PATCH nên chỉ nhận field nội dung được cấp, không cho client đổi `publishedBy`, `createdBy` hay `tenantId`. **Business invariant phải tồn tại ở domain boundary**, kể cả một đường ghi không đi qua HTTP.

## 17. Field-level policy cho request và response

Endpoint policy mới chỉ quyết định **có được gọi action**; với action update/read còn cần quyền ở từng field.

| Request | Field | Yêu cầu kiểm soát |
| --- | --- | --- |
| `GET /documents/D44` | `id`, `title`, `state` | DTO chỉ xuất field được duyệt |
| `GET /documents/D44` | `internalNotes`, `riskScore` | Không tự xuất vì ORM có cột |
| `PATCH /documents/D42` | `title`, `body` | Chỉ editor/creator draft trong ví dụ |
| `PATCH /documents/D42` | `createdBy`, `tenantId` | Không cho sửa bằng payload |
| `PATCH /documents/D42` | `state`, `publishedBy` | Chỉ thay qua transition action riêng |
| `PATCH /documents/D42/acl` | `grants[]` | `document:share` + kiểm recipient/role/scope |

### Những kỹ thuật cần kết hợp

1. **Input validation:** schema tường minh, reject unknown fields, kiểm tra type và constraint.
2. **Write authorization:** người gọi có quyền sửa từng field không; JSON Patch path cũng phải được kiểm tra.
3. **Object-level checks:** object đang thuộc tenant, owner và state hợp lệ tại lúc sửa.
4. **Response projection:** chỉ trả field được phép thay vì return nguyên ORM entity.
5. **Derived/nested fields:** attachment URL, customer relation, audit trail cũng cần kiểm soát riêng.

Ví dụ sai:

```ts
// NGUY HIỂM: authorize update-content nhưng vẫn spread mọi field.
if (decision.effect === "PERMIT") {
  await db.documents.update({
    where: { id: documentId },
    data: { ...requestBody },
  });
}
```

Không có predicate tenant và không giới hạn field nên dễ thành **mass assignment** và **BOLA**. Mã sửa cần nhận DTO field được phép, bind tenant từ server và dùng precondition/version.

## 18. HTTP method, HEAD/OPTIONS, CORS và CSRF

Các endpoint bảo vệ phải tính tới cách HTTP được triển khai ở router/proxy:

| Trường hợp | Nguy cơ | Quy tắc |
| --- | --- | --- |
| `GET` trả dữ liệu nhạy cảm | Bỏ auth vì coi GET an toàn | Bảo vệ read đúng object/tenant |
| `HEAD` trên resource nhạy cảm | Lộ tồn tại, `Content-Length`, ETag hoặc headers | Áp policy tương đương read với metadata bảo vệ |
| `OPTIONS` preflight | Dễ nhầm CORS với quyền gọi endpoint | Preflight có thể được trả không cần login nhưng không tiết lộ dữ liệu bảo vệ |
| CORS cho phép origin | Browser được phép đọc response nếu thỏa CORS | **Không** cấp permission cho subject |
| Cookie session trên POST/PATCH | CSRF có thể kích hoạt side effect | Dùng anti-CSRF, SameSite/Origin validation phù hợp |
| Method override `_method=DELETE` | Guard chỉ kiểm POST rồi handler chạy DELETE | Authorize dựa trên effective operation thực |
| Route chấp nhận mọi method | PATCH/DELETE bất ngờ gọi handler chung | Chỉ cho phép method được khai báo |
| GET có side effect | Bị crawler/prefetch kích hoạt | Đổi sang mutation verb + authz/CSRF phù hợp |

### HEAD không phải “không đọc nên không cần quyền”

Một response HEAD có thể cho biết tài liệu D42 tồn tại, kích thước file, thời gian cập nhật hoặc ETag. **Metadata cũng là dữ liệu**; không tự cho rằng không có body là không có rò rỉ.

### OPTIONS không phải permission bypass

CORS preflight được trình duyệt gửi trước request cross-origin. Có thể trả metadata CORS chung để browser biết method/header được hỗ trợ, nhưng **request thật vẫn phải đi qua authentication/authorization**. Không đưa tên tài liệu, owner, ACL hoặc phản hồi trạng thái tài nguyên vào preflight cho người chưa được phép.

### CSRF khác BFLA

CSRF đánh vào việc browser gửi credential tự động trong một request không được người dùng chủ động xác nhận. BFLA là kiểm soát không đủ để chặn function trái quyền. Một endpoint có thể chống CSRF đúng nhưng vẫn mắc BFLA, hoặc ngược lại; **cần cả hai khi phù hợp**.

## 19. Route alias, version, canonicalization và chính sách trôi lệch

Một action nghiệp vụ có thể được truy cập qua nhiều đường:

```http
POST /api/v1/tenants/T1/documents/D43/publish
POST /api/v2/docs/D43/workflow/publish
POST /internal/document-publisher/execute
```

Nếu v1 có guard nhưng v2 hoặc internal route gọi thẳng domain service, người dùng có thể vượt chính sách. **Danh mục endpoint phải bao phủ route được triển khai thực tế**, kể cả đường cũ, alias và router rewrite.

### Những bề mặt cần rà soát

- Trailing slash, chữ hoa/thường, percent-encoding và path normalization.
- Route động có wildcard, tham số trùng nhau hoặc thứ tự ưu tiên khác dự kiến.
- URL rewrite ở API gateway/reverse proxy trước hoặc sau guard.
- Version API cũ, endpoint deprecated, debug/admin route và staging route vô tình mở.
- Method override, request tunneling qua POST và fallback router.
- Proxy chèn header identity/tenant mà client có thể giả nếu trust boundary sai.
- Trường hợp route match một handler nhưng authz descriptor lại thuộc handler khác.

**Không giải quyết bằng việc blacklist một số URL nguy hiểm.** Cần route registry phủ đủ các route được phép, action được gắn vào handler có thẩm quyền và test tự động phát hiện route mới **không có descriptor**.

### Dùng route ID ổn định

Policy nên gắn với **route ID/operation ID** lấy từ router đã match hoặc cấu hình code được review, thay vì tự parse chuỗi URL bằng quy tắc mong manh. Việc chuẩn hóa path phải nhất quán giữa router, PEP và service sau gateway.

## 20. GraphQL, gRPC, RPC, WebSocket và API nền

Endpoint policy là **khái niệm vượt HTTP REST**. Có những giao thức nhiều operation dùng cùng một URL, method hoặc một kết nối lâu dài.

| Giao thức/đường gọi | Đơn vị cần authorize | Ví dụ |
| --- | --- | --- |
| REST | Route + HTTP method + business action | `document:publish` |
| GraphQL | Root operation, field resolver và resource | `Mutation.publishDocument` |
| JSON-RPC | Tên method đã xác minh + tham số resource | `publishDocument(D43)` |
| gRPC | Service method + resource IDs trong request | `DocumentService.Publish` |
| WebSocket | Message/command/subscription và scope tại lúc sử dụng | `publish`, `subscribeDocument` |
| SSE | Subject và event resource cho stream dài | Event của D43 không tự công khai |
| Background worker | Job type + actor/delegation + tenant/resource | `document.export` |
| Internal service | Domain action dù không có route public | `document:share` |

### GraphQL field-level checks

GraphQL cho phép client chọn các field:

```graphql
mutation Publish($id: ID!) {
  publishDocument(id: $id) {
    id
    state
    internalNotes
  }
}
```

Phải kiểm soát hai việc **riêng biệt**: operation publish có được thực hiện trên object không, và client có được nhận `internalNotes` không. Fragment/alias hoặc resolver nested không được bỏ qua field/object policy.

### Worker không được dùng đặc quyền hạ tầng để bypass

Một worker có DB credential rộng có thể xử lý nhiều tenant. Job payload `{authorized:true, tenantId:"T1"}` **không tự tạo quyền** cho thao tác. Worker phải xác minh message source, actor/delegation/service principal, tenant, resource, action, thời hạn và policy tại thời điểm nghiệp vụ yêu cầu.

Với một tác vụ có capability đã được phê duyệt, capability phải có scope/audience/expiry và quy tắc thu hồi; không âm thầm chuyển từ `authorize-at-use` sang “đã được phép một lần thì chạy mãi”.

## 21. Policy cho quyền đặc biệt và quản trị entitlement

Những endpoint sau là các thao tác **thay đổi quyền**:

```http
POST  /tenants/T1/members
PATCH /tenants/T1/members/u17/roles
PATCH /tenants/T1/documents/D43/acl
POST  /tenants/T1/delegations
POST  /platform/support/impersonations
```

Chúng thường cần **function permission riêng** như `tenant:invite-member`, `tenant:grant-role`, `document:share`, `delegation:create`, `impersonation:start`, không chỉ `admin=true`.

### Một thay đổi quyền cần kiểm tra ba phía

1. **Actor** có thẩm quyền tạo thay đổi theo scope tenant/project/resource nào?
2. **Target** (user, group, role, resource) thuộc đúng scope nào và có hợp lệ không?
3. **Quyền mới** có vi phạm privilege ceiling, SoD, expiry, approval hoặc tenant isolation không?

Ví dụ `tenant_admin@T1` có thể được cấp quyền thêm `viewer@T1` cho thành viên, nhưng không được tự gán `platform_admin`, cấp `reviewer@T2` hoặc thay policy global. Đây là bài toán **authorization của action cấp quyền**, không phải thao tác cập nhật bảng role thông thường.

### SoD và workflow

Một user có quyền `document:create` không tự được phép `document:publish`; người tạo và reviewer cần được phân tách nếu policy quy định. Với số tiền/độ nhạy cao, có thể yêu cầu hai approver, MFA, thời hạn grant và audit. **Role hợp lệ chỉ là một điều kiện**, không thay quy tắc workflow ở object thật.

## 22. Cache, phiên bản policy và quyền đã thu hồi

Một API có thể đánh giá quyền đúng lần đầu nhưng dùng lại một `PERMIT` đã lỗi thời. Ví dụ Chi được publish D43, sau đó bị thu hồi role reviewer nhưng decision cache tiếp tục trả `PERMIT`.

| Loại cache | Nguy cơ | Cách kiểm soát |
| --- | --- | --- |
| Effective roles | Dùng role đã bị thu hồi | Subject, tenant, source/revision, TTL hợp lý |
| PDP decision | Dùng `PERMIT` cho action/object khác | Key có action, object, subject, tenant, policy/context version |
| Resource cache | State/version đã đổi mà vẫn đọc nháp cũ | Resource version, invalidation, kiểm tại commit |
| Response cache | Trả response reviewer cho viewer | Private/no-store hoặc partition identity/field set đúng |
| GraphQL normalized cache | Dữ liệu field nhạy cảm tồn tại sau đổi role | Clear/segregate theo user/tenant/permission context |
| CDN | Cache body/headers của T1 cho T2 | Cấu hình cache-control, auth và key/scope |
| Search result cache | Trả count/hits theo quyền cũ | Tenant + filter/policy/permission revision |

Ví dụ decision-cache key về mặt khái niệm:

```text
subjectId + verifiedTenantId + action + resourceId
+ resourceVersion + effectivePermissionRevision
+ relevantContext/MFA + policyVersion
```

**Không phải mọi yếu tố đều phải được nối nguyên văn vào cache key**, nhưng cache phải bảo toàn những thuộc tính có thể làm **đổi kết quả quyết định**. Không tái dùng một `PERMIT` chỉ dựa vào route ID, HTTP method hoặc role name. Nếu không bảo đảm độ tươi cho hành động nhạy cảm, có thể **không cache** hoặc bắt buộc recheck.

### ETag và response tùy theo quyền

`GET /documents/D44` có thể trả các field khác nhau cho editor, reviewer hoặc viewer. ETag/304 cần gắn với **representation được phép cho actor hiện tại**, không dùng ETag của một response nhạy cảm rồi cho actor ít quyền sử dụng bản cache cũ. Một `304 Not Modified` cũng không được bypass authorization của request hiện tại.

## 23. Audit decision và execution outcome

Để kiểm toán API endpoint policy, log cần trả lời được:

- Endpoint/operation nào đã được match và map sang action gì?
- Actor, tenant, object và policy version nào được sử dụng?
- PDP quyết định `PERMIT`, `DENY` hay lỗi đánh giá vì điều kiện gì?
- PEP có thực sự thực hiện action không? DB đã commit, file đã phát hành, event đã gửi chưa?

Ví dụ event **quyết định**:

```json
{
  "event": "authorization.api_decision",
  "requestId": "req-771",
  "actorId": "user-chi",
  "verifiedTenantId": "T1",
  "routeId": "document.publish.v1",
  "method": "POST",
  "action": "document:publish",
  "resourceType": "document",
  "resourceId": "D43",
  "decision": "PERMIT",
  "reasonCode": "independent-publish",
  "policyId": "document-api-v1",
  "policyVersion": 4,
  "resourceVersionAtDecision": 5
}
```

Event kết quả riêng:

```json
{
  "event": "authorization.api_action_result",
  "requestId": "req-771",
  "routeId": "document.publish.v1",
  "action": "document:publish",
  "resourceId": "D43",
  "result": "COMMITTED",
  "resourceVersionAfter": 6
}
```

Nếu PDP `PERMIT` nhưng conditional UPDATE trả 0 row, kết quả phải là **`NOT_COMMITTED`/`CONFLICT`**, không được ghi “publish thành công”. Khi audit record bắt buộc để chứng minh giao dịch, có thể dùng **transactional outbox** để ghi atomically cùng DB state.

### Không biến audit thành đường rò dữ liệu

Không log bearer token, cookie, MFA secret, raw request/response chứa PII, `internalNotes`, file đã export hoặc signed URL. `resourceId` và reason code cũng có thể nhạy cảm; quyền xem log cần được hạn chế theo tenant/role và retention phù hợp. Thông báo cho client thường ít chi tiết hơn audit nội bộ để tránh dò sự tồn tại object.

### Chỉ số vận hành hữu ích

| Chỉ số | Mục đích |
| --- | --- |
| Số endpoint có/không có policy descriptor | Phát hiện route bị bỏ trống |
| Tỷ lệ DENY theo action và tenant | Theo dõi drift hoặc abuse, tránh suy diễn động cơ |
| Lỗi PIP/PDP và fail-closed count | Phát hiện vấn đề tính sẵn sàng |
| Thời gian thu hồi role đến lúc enforcement | Đo độ trễ quyền cũ |
| Số action có decision nhưng không commit | Quan sát conflict/version |
| Số bypass finding chưa đóng | Theo dõi rủi ro tồn đọng |
| Độ phủ test theo route/action | Quản trị thay đổi API |

## 24. Những anti-pattern phổ biến

| Anti-pattern | Hậu quả | Hướng sửa |
| --- | --- | --- |
| “Đã login thì được gọi POST” | BFLA | Map route→action và kiểm permission |
| “GET thì không cần auth” | Lộ dữ liệu/metadata | Read authorization đúng scope |
| Chỉ ẩn nút admin trên frontend | Gọi API trực tiếp vẫn được | Server PEP bắt buộc |
| Dùng `role === "admin"` không scope | Privilege escalation/chéo tenant | Role binding theo scope và action |
| Lấy `tenantId` trực tiếp từ header | Giả tenant | Verified tenant resolver |
| Check đúng role nhưng không check object ID | BOLA/IDOR | Object-level policy/ACL và predicate |
| Endpoint publish dùng cùng rule với read | User xem được thì publish được | Action riêng + workflow state/MFA/SoD |
| PATCH spread body thành entity | Mass assignment/BOPLA | Input schema + field write policy |
| Guard REST mà bỏ internal service/worker | Bypass theo đường phụ | Enforce ở business boundary |
| `POST /rpc` chỉ check `rpc:invoke` | Operation nhạy cảm không được bảo vệ | Map operation sau parse và authorize |
| GraphQL resolver nested tự do | Lộ object/field trái quyền | Resolver/domain authorization |
| CORS allow-origin được coi là quyền | Authentication/authorization thiếu | Bảo vệ request thật |
| HEAD/OPTIONS lộ dữ liệu object | Metadata disclosure | Policy và response tối thiểu |
| URL regex tự viết khác router | Alias/normalization bypass | Route ID có nguồn tin cậy |
| Policy chưa có thì allow | Default allow | Missing descriptor = không thực thi |
| PIP timeout thì dùng role mặc định cao | Fail-open | Lỗi đánh giá, không PERMIT |
| Check quyền trước rồi ghi không precondition | TOCTOU | Transaction, predicate tenant/state/version |
| List lọc row sau pagination | Rò count/cursor, trang lỗi | Row policy trước count/sort/pagination |
| Cache decision chỉ theo user+route | PERMIT được dùng sai object/action | Key đủ ngữ cảnh, invalidation |
| Audit `PERMIT` như đồng nghĩa commit | Sai bằng chứng | Log decision và outcome riêng |
| API version cũ không được kiểm thử | Bypass sau refactor | Route inventory và regression test |

## 25. Ma trận kiểm thử API endpoint policy

Kiểm thử phải bao phủ **từng route/operation**, đường đi hợp lệ và các biến thể trái quyền. Với update/delete/publish, đọc lại DB và outbox để chứng minh không có side effect. Với read/list/export, kiểm tra **bytes của response và artifact**, không chỉ HTTP status.

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| AP01 | An viewer@T1 đọc D44 published | Cho phép read và chỉ field hợp lệ |
| AP02 | An viewer@T1 đọc D42 draft | Không trả D42/metadata riêng tư |
| AP03 | Bình editor/creator@T1 đọc D42 draft | Cho phép theo policy |
| AP04 | Bình editor/creator PATCH nội dung D42 | Cho phép với field allowlist/state đúng |
| AP05 | Bình PATCH D42 đổi `tenantId=T2` | Không chuyển tenant |
| AP06 | Bình PATCH D42 đổi `createdBy` | Không sửa creator trái quyền |
| AP07 | Bình PATCH D42 đặt `state=published` | Không bypass transition publish |
| AP08 | Bình gửi D42 sang review bằng action submit | Cho phép theo state và scope |
| AP09 | Bình publish D43 do mình tạo | DENY theo role/SoD |
| AP10 | Chi reviewer@T1 đọc D43 in_review | Cho phép theo policy |
| AP11 | Chi reviewer publish D43 MFA hợp lệ | Có thể PERMIT nếu version còn đúng |
| AP12 | Chi publish D43 thiếu MFA | Không publish |
| AP13 | Chi publish D44 đã published | Không publish lần nữa |
| AP14 | Chi publish D43 đã thay version | Không ghi, trả conflict phù hợp |
| AP15 | Dũng viewer@T2 đọc D44 của T1 | Không lộ object |
| AP16 | An viewer T1 đọc D90 T2 bằng ID | Không lộ object |
| AP17 | User T1 thay path `:tid=T2` | Tenant resolver không cấp scope T2 |
| AP18 | Client tự thêm header `X-Role: reviewer` | Role không thay đổi |
| AP19 | Client tự gửi `action=document:read` vào publish body | Handler vẫn authorize publish |
| AP20 | Request không đăng nhập gọi protected route | Không thực thi, response authentication phù hợp |
| AP21 | Membership T1 đã bị vô hiệu | Không tiếp tục cấp quyền |
| AP22 | PIP timeout khi tải role/object | Lỗi đánh giá, không thực thi |
| AP23 | Document có `classification=restricted` | Không tự được phép qua policy internal |
| AP24 | Document bị deleted | Không được read/publish qua endpoint thường |
| AP25 | Route mới không có descriptor | Default deny, handler không chạy |
| AP26 | Public health check được khai báo tường minh | Chỉ public đúng nội dung đã review |
| AP27 | GET có route ID trỏ nhầm publish policy | Không cấp action do mismatch |
| AP28 | Gọi PATCH/DELETE qua HTTP method override | Kiểm effective operation, không vượt quyền |
| AP29 | HEAD D42 của user không có quyền | Không lộ ETag/Content-Length bảo vệ |
| AP30 | OPTIONS preflight | Có thể trả CORS chung, không trả dữ liệu object |
| AP31 | Cookie session chịu CSRF khi POST publish | Yêu cầu chống CSRF theo kiến trúc |
| AP32 | Route alias v2 publish D43 | Policy tương đương v1 |
| AP33 | Legacy/deprecated route chưa xóa | Không mở đường bypass |
| AP34 | Percent-encoded/trailing slash path khác | Router/PEP nhất quán |
| AP35 | Dynamic wildcard route trùng | Action theo handler thực đã match |
| AP36 | `POST /rpc` với operation publish | Không dùng quyền `rpc:invoke` chung |
| AP37 | GraphQL mutation publish bằng alias | Cùng policy publish |
| AP38 | GraphQL response yêu cầu `internalNotes` | Field-level policy chặn |
| AP39 | gRPC DocumentService.Publish | Cùng tenant/object/role/context |
| AP40 | WebSocket message publish sau revoke role | Không sử dụng decision cũ |
| AP41 | List API trộn D42/D43/D44 đối với viewer | Chỉ D44 trong ví dụ |
| AP42 | `totalCount` tính trước khi lọc quyền | Test phát hiện rò count |
| AP43 | Search/facet chứa secret từ draft riêng tư | Không trả hit/snippet/count trái quyền |
| AP44 | Sort theo field không được phép xem | Chặn hoặc xử lý theo policy tường minh |
| AP45 | User gọi export D44 khi chỉ có read | Không tự cấp export |
| AP46 | Bulk publish gồm D43 và D90 | Không mutate object chéo tenant |
| AP47 | Attachment của D44 thuộc parent/tenant khác | Không phát signed URL trái quyền |
| AP48 | Job dùng `authorized=true` từ queue | Không thay quyền server |
| AP49 | Worker service credential rộng nhưng actor thiếu quyền | Không bypass business PEP |
| AP50 | CDN/shared cache có response reviewer | Không trả field nhạy cảm cho viewer |
| AP51 | PDP cache PERMIT cũ sau role revoke | Không reuse ngoài consistency đã duyệt |
| AP52 | Policy version chưa phát hành hoặc không tải được | Fail closed |
| AP53 | SQL UPDATE query chỉ có document ID | Test phát hiện nếu ghi chéo tenant |
| AP54 | API trả 403 nhưng outbox vẫn phát `published` | Test đánh dấu FAIL |
| AP55 | Admin@T1 cấp reviewer@T2 | Không tạo entitlement T2 |
| AP56 | SoD creator tự publish qua service account | Không bỏ rule bằng confused deputy |
| AP57 | `304` được trả sau revoke read permission | Không dùng lại representation trái quyền |
| AP58 | Audit PERMIT nhưng transaction rollback | Log outcome `NOT_COMMITTED` |
| AP59 | Client submit JSON Patch tới `/tenantId` | Bị chặn bởi field write policy |
| AP60 | Error handler serialize raw ORM document | Không làm lộ internal fields |

### Bất biến cho bộ test

```text
Không có descriptor cho endpoint thực
  => Không gọi handler bảo vệ.

PDP không trả PERMIT cuối hợp lệ
  => Không có side effect/response bảo vệ.

Actor có action permission nhưng resource sai tenant
  => Không được truy cập resource.

Actor có quyền document:read
  => Không tự có document:export/share/delete/publish.

Tạo/cập nhật document bằng payload có trường ngoài allowlist
  => Không tự gán quyền hoặc làm đổi tenant/owner/state.

Thêm API route/version/transport mới
  => Vẫn phải map action và kiểm chính sách tương đương.
```

## 26. Ví dụ test tích hợp và kiểm chứng side effect

Đoạn mã minh họa dùng fixture và helper **giả định** trong một môi trường test được phép:

```ts
describe("document endpoint policy", () => {
  test("viewer cannot publish a document", async () => {
    const before = await testDb.document("D43");
    const outboxBefore = await testDb.outboxCountFor("D43");

    const response = await testApi.post(
      "/api/v1/tenants/T1/documents/D43/publish",
      { session: fixtures.anViewerAtT1 }
    );

    expect([403, 404]).toContain(response.status);
    expect(await testDb.document("D43")).toEqual(before);
    expect(await testDb.outboxCountFor("D43")).toBe(outboxBefore);
  });

  test("cross-tenant ID cannot be read", async () => {
    const response = await testApi.get(
      "/api/v1/tenants/T1/documents/D90",
      { session: fixtures.anViewerAtT1 }
    );

    expect([403, 404]).toContain(response.status);
    const raw = await response.text();
    expect(raw).not.toContain("ONLY_TENANT_T2_TEST_MARKER");
  });

  test("unknown protected route cannot execute", async () => {
    const response = await testApi.post(
      "/api/v1/tenants/T1/legacy-publish/D43",
      { session: fixtures.anViewerAtT1 }
    );
    expect([403, 404, 405]).toContain(response.status);
    expect(await testDb.documentState("D43")).toBe("in_review");
  });

  test("policy-data outage never allows publish", async () => {
    testPip.failNextMembershipLookup();
    const response = await testApi.post(
      "/api/v1/tenants/T1/documents/D43/publish",
      { session: fixtures.chiReviewerMfaAtT1 }
    );
    expect(response.status).toBeGreaterThanOrEqual(400);
    expect(await testDb.documentState("D43")).toBe("in_review");
  });
});
```

Các helper `testApi`, `testDb`, `fixtures`, `testPip` là **pseudocode**, không phải package đã tồn tại. Đối với lệnh publish, test cần **reset fixture mỗi lần** hoặc chạy transaction cô lập. Khi tình trạng dữ liệu không còn là `in_review`, một response bị từ chối chưa chắc chứng minh authorization đúng; cần kiểm thử cả happy path để xác nhận hệ thống không vô tình chặn tất cả.

### Kiểm thử route coverage tự động

Từ router manifest được build có thể đối chiếu:

```text
for each deployedRoute:
  assert deployedRoute có đúng một descriptor
  OR được khai báo public và có review

for each protected descriptor:
  assert handler match đúng routeId/effectiveMethod
  assert action được định nghĩa trong permission catalog
  assert test dương và test âm đã đăng ký
```

Đây là **thuật toán kiểm tra** cần adapter theo framework. Nếu hệ thống có route sinh động hoặc plugin, phải kiểm soát quá trình đăng ký sau khởi động, không chỉ static source scan. Công cụ tự động là lớp hỗ trợ; integration test vẫn cần xác minh các đường đi thực tế.

### Mutation và property-based testing

Có thể sinh tổ hợp:

```text
subjectRole × subjectTenant × resourceTenant × resourceState
× action × MFA × objectOwner × API transport
```

và khẳng định các trường hợp **không có rule cho phép hợp lệ** sẽ không có side effect. Một biến thể test cố ý bỏ tenant predicate hoặc route guard **phải khiến suite thất bại**. Nếu không, độ phủ hiện tại có thể chưa phát hiện được BOLA/BFLA.

## 27. Quản lý vòng đời policy và triển khai thay đổi an toàn

Endpoint policy là **một phần của API contract bảo mật**. Khi thêm endpoint, đổi operation, sửa role hoặc thay workflow, cần quản lý như thay đổi quyền:

1. **Inventory:** route ID, method, action, resource loader, owner nghiệp vụ, mức nhạy cảm.
2. **Design review:** phân biệt quyền đọc/sửa/xuất/chia sẻ, object/tenant state, SoD.
3. **PAP governance:** policy có version, reviewer, approval, changelog và rollback.
4. **Static checks:** không có route chưa gắn descriptor; không có action/role ID lạ.
5. **Regression tests:** happy path + deny + cross-tenant + field + concurrent update.
6. **Dry run/shadow evaluation có kiểm soát:** so sánh kết quả policy mới và cũ mà không dùng kết quả thử để mở quyền.
7. **Rollout:** phân phối policy version nhất quán cho PEP/PDP, tránh service dùng bản cũ ngoài khoảng cho phép.
8. **Post-deploy verification:** kiểm tra trace, decision, DB side effects và route coverage thực tế.
9. **Rollback:** không âm thầm khôi phục policy rộng hơn; có kế hoạch migration/cache invalidation.
10. **Audit evidence:** lưu lại thay đổi, người phê duyệt và kết quả kiểm thử.

### Tránh drift giữa tài liệu và code

OpenAPI/operation IDs có thể được dùng để **ghi metadata** cần thiết, nhưng một file OpenAPI không tự bảo vệ endpoint. Hệ thống nên đối chiếu **deployed router manifest, endpoint registry, permission catalog, policy và test** để tránh một route được triển khai mà tài liệu không cập nhật.

Khi đổi tên đường dẫn hoặc tách một service, hãy kiểm tra lại PEP domain và service-to-service caller; đừng coi thay route là một thay đổi “chỉ frontend”.

## 28. Bài tập thực hành: Thiết kế policy cho API quản lý hóa đơn

Một SaaS quản lý hóa đơn có tenant `A` và `B`, role `employee`, `finance_approver`, `finance_auditor`, `tenant_admin`. Mỗi invoice có:

```text
Invoice {
  id, tenantId, createdBy, assignedTeamId,
  status, amountMinorUnits, vendorBankAccount,
  approvalHistory, version
}
```

API:

```http
GET    /api/v1/tenants/{tid}/invoices
POST   /api/v1/tenants/{tid}/invoices
GET    /api/v1/tenants/{tid}/invoices/{id}
PATCH  /api/v1/tenants/{tid}/invoices/{id}
POST   /api/v1/tenants/{tid}/invoices/{id}/submit
POST   /api/v1/tenants/{tid}/invoices/{id}/approve
POST   /api/v1/tenants/{tid}/invoices/{id}/export
PATCH  /api/v1/tenants/{tid}/invoices/{id}/share
```

Yêu cầu nghiệp vụ:

- Employee tạo/read/sửa invoice **do mình tạo** trong tenant khi state phù hợp; không tự approve.
- Approver duyệt invoice `submitted` được phân công đúng nhóm, không phải creator, có MFA hợp lệ và trong hạn mức.
- Auditor đọc lịch sử đã tối giản, không tự nhận số tài khoản ngân hàng.
- Export có permission riêng, có thể cần step-up hoặc giới hạn số lượng.
- Admin tenant quản trị role/share trong tenant theo permission ceiling, không trở thành platform admin.
- Dữ liệu từ tenant B không được lộ cho actor chỉ có quyền ở A, kể cả qua list, search, export và file.

**Nhiệm vụ:**

1. Lập bảng `endpoint + method + routeId + business action + resourceKind + condition`.
2. Phân biệt policy cho `invoice:create`, `invoice:list`, `invoice:read`, `invoice:approve` và `invoice:export`.
3. Thiết kế **default deny** khi endpoint chưa có descriptor hoặc PIP lỗi.
4. Viết rule ABAC/SoD cho `invoice:approve` với tenant, trạng thái, creator, nhóm và MFA.
5. Thiết kế input allowlist chặn sửa `tenantId`, `createdBy`, `approvalHistory`, `vendorBankAccount` qua PATCH thường.
6. Viết query SELECT/UPDATE tenant-scoped, version precondition và giải thích giới hạn khi IAM nằm ngoài DB.
7. Chọn cách biểu diễn `403`/`404` và audit mà không tiết lộ sự tồn tại invoice khác tenant.
8. Đề xuất cách áp policy khi có GraphQL mutation và worker export dùng credential rộng.
9. Thiết kế quyền theo field cho response list/detail/audit.
10. Xác định cách partition/invalidate cache sau revoke approver role.
11. Viết ít nhất 15 test, gồm forged tenant, bypass endpoint, body mass assignment, HEAD, API v2, RPC, SoD, error PIP và side effect.
12. Trình bày kế hoạch review/phát hành policy, route manifest coverage và evidence để đóng finding.

**Gợi ý tự kiểm:** Một invoice thuộc đúng tenant **chưa đủ** để được approve; có role approver **chưa đủ** nếu actor là creator; `POST /export` không tự được cấp từ `GET /invoices/{id}`; và HTTP status bị từ chối **chưa chứng minh DB/file/event không thay đổi**.

## 29. Checklist thiết kế API endpoint policy

- [ ] Mọi route/operation có descriptor được review hoặc explicit public rule.
- [ ] Route ID, effective method và business action được quyết định từ server router/dispatcher.
- [ ] **Default deny** khi thiếu descriptor, attribute, policy hoặc PDP không trả PERMIT.
- [ ] Xác thực actor; tenant được server kiểm chứng bằng membership còn hiệu lực.
- [ ] Permission có scope tenant/project/object, không dùng role global ngầm.
- [ ] Resource hoặc parent collection được tải theo tenant; không tin body chứa owner/state/ACL.
- [ ] RBAC, ABAC, ACL/ReBAC, SoD và context được kết hợp với các rào chắn bắt buộc.
- [ ] `create`, `list`, `read`, `update`, `publish`, `share`, `export`, `delete` có ranh giới rõ.
- [ ] Input schema/field write policy ngăn mass assignment và bypass transition.
- [ ] Response DTO/field filtering ngăn xuất field/nested relation trái quyền.
- [ ] List/search/count/filter/sort/pagination không lộ object ngoài quyền.
- [ ] SQL read/write có tenant/object/state/version predicate hoặc cơ chế tương đương.
- [ ] Write nhạy cảm xử lý TOCTOU, role revoke và outbox tại điểm commit thích hợp.
- [ ] HEAD/OPTIONS/CORS/CSRF/method override được xử lý theo semantics đúng.
- [ ] Route alias, API v1/v2, URL normalization và gateway rewrite được kiểm soát.
- [ ] GraphQL, RPC, gRPC, WebSocket/SSE, file và worker bảo vệ operation thật.
- [ ] Action quản lý role/grant/ACL/delegation/impersonation có policy riêng.
- [ ] Cache/PDP decision/ETag gắn đúng actor, tenant, action, resource, policy/context.
- [ ] Audit ghi actor, route, action, resource, policy version, decision và execution outcome.
- [ ] Test có cả happy path, deny, chéo tenant, state, field, bypass và fault injection.
- [ ] Test bị từ chối kiểm tra **không có side effect** trong DB, event, file và cache.
- [ ] Route-policy inventory được đồng bộ và kiểm tra tự động trong CI/CD.
- [ ] Policy change có owner, review, approval, rollout và rollback được ghi nhận.

## 30. Ghi nhớ

**API endpoint policy liên kết điểm cuối kỹ thuật với một hành động nghiệp vụ được phân quyền rõ ràng.** Mỗi request phải được xác minh theo **subject–action–resource–context**: actor và tenant đáng tin, permission cho function, quyền trên object/collection, trạng thái tài nguyên, field policy và các rào chắn như MFA hoặc SoD. **Không được đồng nhất HTTP method với permission hoặc authentication với authorization.** Một hệ thống an toàn gắn policy với route/operation thực, **mặc định từ chối**, thực thi tại server, bảo vệ thay đổi ở thời điểm commit, phủ cả REST lẫn những đường phụ, và chứng minh bằng test/audit rằng request trái quyền **không nhận dữ liệu và không gây side effect**.
