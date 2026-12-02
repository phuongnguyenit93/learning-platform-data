# Centralize enforcement: tập trung hóa thực thi phân quyền ở phía server

Một hệ thống SaaS có ba cách để sửa tài liệu: REST API **PATCH /documents/:id**, GraphQL mutation **updateDocument**, và worker xử lý yêu cầu đồng bộ hàng loạt. Đội phát triển đã kiểm tra role rất kỹ trong REST middleware, nhưng GraphQL resolver vẫn gọi trực tiếp repository để cập nhật tài liệu. Kết quả: người dùng bị từ chối ở REST lại có thể sửa cùng tài liệu qua GraphQL.

Lỗi không nằm ở việc thiếu một câu lệnh **if** riêng lẻ. Hệ thống đã thiếu **centralized authorization enforcement**: mọi đường thực thi nghiệp vụ nhạy cảm phải dùng một **hợp đồng quyết định và thực thi quyền nhất quán**, tại **các ranh giới tin cậy có khả năng bảo vệ tài nguyên**. Tập trung hóa chính sách giúp giảm quy tắc trùng lặp và sai khác; tập trung hóa đường gọi bảo vệ vào domain service giúp không bị bỏ qua; thêm các lớp tại database/queue/file giúp chống lỗi từ đường truy cập khác.

**Centralize enforcement** không có nghĩa dồn toàn bộ kiểm tra quyền vào API Gateway rồi coi backend đã an toàn. Gateway không biết document hiện thuộc owner, project, tenant hay trạng thái nào nếu dữ liệu ấy chỉ có ở domain. **Policy có thể được quản lý tập trung, còn PEP (Policy Enforcement Point) thường phải đặt ở nhiều tầng.** Mỗi PEP cần thực thi quyết định hợp lệ và chặn hành động khi không thể chứng minh Permit.

Bài thuộc chương **Server-side enforcement**, module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Bài gắn việc thực thi tại server với phân quyền **subject – action – resource – context**, phân biệt authentication với authorization, RBAC/ABAC, quyền theo object/tenant/field, quản lý chính sách, audit và kiểm thử các lỗi truy cập trái phép.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích centralize enforcement, phân biệt **centralized policy management**, **centralized decision** và **distributed enforcement**.
2. Chỉ ra vì sao chỉ bảo vệ frontend, API Gateway hoặc một router không đủ cho object-level/function-level/field-level authorization.
3. Thiết kế đường thực thi chuẩn **AuthN → verified tenant → resolve resource → PDP → PEP → domain side effect/audit**.
4. Chuẩn hóa action/resource/permission và ngữ cảnh quyết định cho REST, GraphQL, RPC, worker và batch.
5. Sử dụng PEP/PDP/PAP/PIP đúng trách nhiệm, xử lý Permit/Deny/NotApplicable/Indeterminate theo **default deny**.
6. Bảo vệ dữ liệu đa tenant trong repository, SQL JOIN, list/search/export và RLS mà không nhầm tenant ID với permission.
7. Áp dụng shared domain authorization, guard trước side effect, version/freshness, transaction và conditional write để giảm TOCTOU.
8. Xử lý PDP unavailable, audit failure, cache stale, policy drift và fail-safe mà không tự mở quyền.
9. Đánh giá phương án central library/remote PDP/sidecar và chiến lược rollout thay đổi chính sách.
10. Xây dựng ma trận kiểm thử chéo entry point, object, tenant, field, worker, audit, concurrency và negative tests.

## 2. Centralize enforcement là gì?

Có ba khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Tập trung hóa điều gì? | Ví dụ | Cần lưu ý |
|---|---|---|---|
| **Centralized policy management** | Nguồn quản trị rule, version, approval | PAP quản lý policy bundle | Rule có thể được phân phối đến nhiều PDP |
| **Centralized decision** | Logic quyết định Permit/Deny | Shared PDP service hoặc library | PDP không tự chặn code đã bypass |
| **Centralized enforcement path** | Cách mọi domain operation bắt buộc qua guard | Domain command service với authorizeOrThrow | Phải bao phủ tất cả entry point |
| **Distributed PEP** | Điểm chặn ở nhiều ranh giới | Gateway + API + domain + DB/worker | Dùng cùng policy semantics, không copy rule tùy ý |
| **Defense in depth** | Nhiều lớp giới hạn và phát hiện lỗi | Tenant-scoped SQL, RLS, audit | Không phải lý do bỏ authorization domain |

**Mục tiêu thực tế:** Mọi thao tác nhạy cảm đi qua một **đường thực thi được kiểm soát**, dùng **policy thống nhất**, không có lối tắt dù request đi từ UI, CLI, integration, webhook, GraphQL hay internal service.

### 2.1. Tập trung hóa không có nghĩa “một middleware cho tất cả”

Middleware HTTP rất hữu ích để xác thực, kiểm tra permission coarse-grained, tenant context và rate limit. Nhưng nó không luôn biết:

- Document D-101 thực sự thuộc tenant nào.
- User có membership project chứa document không.
- Status **approved** có cấm sửa không.
- Field **salary** có được trả cho caller không.
- Đường export có phải áp dụng filter toàn collection không.
- Phân quyền phụ thuộc owner/version đã thay đổi trong transaction không.

Vì vậy, **central enforcement path nên nằm đủ gần domain operation và dữ liệu có thẩm quyền**. Một middleware có thể là PEP đầu tiên, không phải PEP duy nhất.

### 2.2. Vì sao không copy từng if authorization?

Nếu mỗi controller viết:

~~~ts
if (user.role === "Editor") {
  return documentRepo.update(id, body);
}
~~~

thì khó bảo đảm các service kiểm tra cùng tenant, project, owner, deny, thời hạn, policy version và field. Đến khi thay policy, một trong các controller có thể quên cập nhật. Tập trung hóa nghĩa là **định nghĩa action/semantics chung, có engine hoặc service đánh giá thống nhất**, rồi tái sử dụng tại mọi luồng.

### 2.3. “Centralized decision” không thể bảo vệ một đường không gọi nó

Một PDP hoàn hảo cũng không ngăn GraphQL resolver gọi thẳng **UPDATE documents** nếu resolver không invoke PEP. Vì thế hai bài toán riêng cần giải quyết:

1. **Đúng quyết định:** Policy đầy đủ, xác định, có dữ liệu mới và quản lý version.
2. **Đúng bao phủ:** Mọi entry point và side effect phải buộc đi qua enforcement.

## 3. Mô hình xuyên suốt: ba entry point, hai tenant

Giả sử hệ thống có tài liệu:

| Document | Tenant | Project | Owner | Status | Classification |
|---|---|---|---|---|---|
| **D-101** | T-ALPHA | P-10 | U-17 | draft | internal |
| **D-102** | T-ALPHA | P-20 | U-29 | approved | confidential |
| **D-201** | T-BETA | P-90 | U-70 | draft | internal |

Chủ thể và assignment:

| Principal | Role/quan hệ | Scope |
|---|---|---|
| **U-17 / An** | ProjectEditor | T-ALPHA/P-10 |
| **U-29 / Bình** | ProjectViewer | T-ALPHA/P-20 |
| **U-34 / Chi** | TenantAdmin có permission riêng | T-ALPHA |
| **U-70 / Dũng** | ProjectEditor | T-BETA/P-90 |
| **sync-worker** | Workload xử lý lệnh đồng bộ được giao | Tenant, job, action và item scope |

Ứng dụng cung cấp:

~~~text
REST       PATCH /api/tenants/T-ALPHA/documents/D-101
GraphQL    mutation updateDocument(documentId: "D-101", ...)
gRPC       DocumentCommandService.UpdateDocument
Worker     sync-document-title job
CSV import cập nhật title hàng loạt
CLI        admin document update
~~~

Policy ví dụ:

- Chỉ principal có **document:update** trong đúng tenant/project mới được xét sửa.
- D-101 phải thuộc tenant được xác minh.
- Status phải là **draft** hoặc trạng thái cụ thể được phép.
- Field được sửa chỉ gồm **title**, không có **ownerId**, **tenantId**, **classification**.
- Không có explicit Deny ưu tiên.
- Worker chỉ thi hành job được ủy quyền và không vượt item scope.
- Người dùng không thuộc T-BETA không được sửa D-201 qua bất kỳ đường nào.

**Bất biến cần kiểm tra:** Nếu request không được Permit khi dùng domain operation tương ứng thì **mọi entry point phải chặn**; 403/404 ở REST nhưng 200 ở GraphQL là lỗi bao phủ.

## 4. Threat model: đường nào có thể bỏ qua kiểm tra?

Một cuộc rà soát cần liệt kê **entry point**, **trust boundary**, **resource** và **side effect**.

| Đường truy cập | Ví dụ | Cách có thể bypass |
|---|---|---|
| UI/browser | Nút Edit bị ẩn | Gọi HTTP trực tiếp |
| REST route khác | /documents/:id vs /bulk | Một route quên guard |
| GraphQL | mutation, node(id), resolver nested | Resolver đọc/ghi repo trực tiếp |
| gRPC/internal API | Service-to-service request | Coi mọi workload nội bộ là admin |
| Worker/queue | Job xử lý dữ liệu | Tin tenantId, actor hoặc action từ payload |
| Webhook | Payment/storage event | Tin webhook body hoặc nguồn giả |
| Batch/import/export | CSV, scheduled export | Check một item rồi áp cho cả lô |
| Search/analytics | COUNT, facet, autocomplete | Lọc tenant sai hoặc lộ thống kê |
| Repository/ORM | findById/updateById | Không scoping theo tenant/object |
| Database | SQL console, broad app credential | RLS/column privileges thiếu |
| File/object storage | Signed URL | Tạo link tải trước khi kiểm tra |
| Cache/CDN | Shared response cache | Trộn tenant/user hoặc cached Permit stale |
| Admin/support/impersonation | View as target | Dùng toàn bộ quyền target, bỏ action scope |

Không phải mọi lỗ hổng đều có cùng cơ chế. **Function-level authorization** ngăn gọi chức năng không được cấp; **object-level** ngăn truy cập ID ngoài quyền; **field-level** ngăn đọc/ghi thuộc tính nhạy cảm; **tenant isolation** giữ ranh giới tổ chức. Centralize enforcement phải bao phủ cả bốn.

### 4.1. Điều gì không phải hàng rào chính?

- Ẩn button hoặc kiểm tra JavaScript trên frontend.
- Đường API khó đoán.
- UUID resource ngẫu nhiên.
- Chữ ký JWT nhưng thiếu resource authorization.
- CORS, rate limit hoặc CAPTCHA.
- API Gateway đã có verify token.
- “Chỉ chạy trong VPC”, “internal route”, “private queue”.
- Truy vấn SQL đã parameterized nhưng dùng tenant do client tùy chọn.

Những biện pháp đó có giá trị riêng, **không thay quyết định cấp quyền**.

## 5. Đường đi chuẩn của một thao tác được bảo vệ

Thiết kế một pipeline có sự phân biệt giữa xác thực, lựa chọn tenant, metadata và thực thi:

~~~mermaid
flowchart TD
  REQ["REST / GraphQL / gRPC / Worker"] --> AUTH["AuthN: principal / workload identity"]
  AUTH --> TENANT["Resolve requested tenant -> verified tenant"]
  TENANT --> LOAD["Load trusted resource metadata trong scope"]
  LOAD --> DEC["PDP: subject + action + resource + context"]
  PIP["PIP: memberships, ACL, owner, status, freshness"] --> DEC
  PAP["PAP: versioned policy/deny rules"] --> DEC
  DEC --> CHECK{"Permit hợp lệ?"}
  CHECK -- "Không / lỗi / thiếu căn cứ" --> STOP["PEP: block, không side effect"]
  CHECK -- "Có" --> EFFECT["PEP: enforce obligations + scoped operation"]
  EFFECT --> OUT["Commit / data release + audit/outbox"]
~~~

Trong pipeline:

1. **AuthN** từ token/session/mTLS được xác minh, không dùng user ID trong body.
2. **Tenant selection** chỉ trở thành authorized tenant context sau membership/delegation checks.
3. **Resource metadata** được truy vấn từ nguồn tin cậy; lookup ban đầu cũng giới hạn tenant/thông tin được phép lộ.
4. **PDP** đánh giá action có tên canonical và context đầy đủ.
5. **PEP** chỉ cho tiếp tục khi effect Permit cùng conditions/obligations được thực thi được.
6. **Domain operation** vẫn giới hạn tenant/object/field, không dựa hoàn toàn vào một check trước đó.
7. **Audit** phân biệt quyết định với outcome thực và xử lý lỗi bắt buộc theo chính sách.

### 5.1. Resolve metadata mà không lộ resource

Để xét owner/project, server có thể cần đọc metadata trước authorization. Lookup đó là bước kỹ thuật, **không được tự trả metadata cho caller**. Với resource ngoài tenant, lookup tenant-scoped trả không thấy; với resource trong tenant nhưng ngoài object scope, PDP Deny trước serialize. Tránh error body liệt kê owner/tenant của tài nguyên không được xem.

### 5.2. Không có Permit thì không có side effect

Các trường hợp phải chặn gồm:

- Explicit Deny.
- NotApplicable vì không policy nào cho phép.
- Indeterminate do PIP/PDP lỗi hoặc thiếu attribute bắt buộc.
- Tenant/resource mismatch.
- Policy version cũ dưới minimum.
- Không thể enforce obligation, chẳng hạn field mask yêu cầu nhưng code trả full JSON.
- Quyết định quá hạn so với freshness/revocation contract.

## 6. Chọn PEP: đặt ở đâu mới đủ?

Một hệ thống mạnh thường **nhiều lớp PEP**, còn policy semantics và audit contracts dùng chung.

| Lớp | Nên bảo vệ | Không nên giả định |
|---|---|---|
| API Gateway / Edge | AuthN sơ bộ, audience, coarse endpoint permission, rate limit | Không thể tự biết mọi owner/ACL |
| Router / handler | Parse request, verified tenant, action mapping | Route guard là đủ cho mọi object |
| Domain application service | Action nghiệp vụ, object state, command/query, field obligations | Caller nội bộ luôn hợp lệ |
| Domain repository | Tenant scope, conditional update, visibility predicates | WHERE tenant_id tự cấp quyền object |
| Database | RLS/column privileges, FK, least privilege | DB tự hiểu mọi business approval |
| Storage / download | File/resource binding, short-lived link, tenant | Prefix trong key là permission |
| Worker / scheduler | Job identity, delegated actor, tenant/item action | Có job trong queue tức là có Permit |
| GraphQL/gRPC | Resolver/RPC guard, field/object checks | REST middleware bảo vệ đường khác |

### 6.1. Những gì nên tập trung hóa

- Danh mục **resource types** và **canonical action names**.
- Mapping endpoint/use case → action.
- Policy bundles, version, deny precedence, freshness requirements.
- **Authorization client/SDK** có type và error semantics nhất quán.
- **Domain guard** bắt buộc trước các thao tác chính.
- Request/decision/audit schema và correlation IDs.
- Test fixtures và authorization contract tests.
- Code ownership/review cho các permission nhạy cảm.

### 6.2. Những gì vẫn cần thực thi tại chỗ

- Tenant filter và JOIN chính xác trong từng query.
- Field projection/masking tương ứng với schema trả về.
- Conditional write với owner/status/version.
- Transaction boundary và workflow approval.
- Rate/storage/download limits và chống leakage ở response.
- Trạng thái live của job, webhook và task background.

**Tập trung hóa ý nghĩa của rule, không dồn mọi chi tiết dữ liệu vào một singleton khổng lồ.** Một policy engine chung có thể trả quyết định, nhưng domain code vẫn chịu trách nhiệm chặn side effect theo quyết định đó.

## 7. Chuẩn hóa action, resource và ngữ cảnh

Một hệ thống dễ kiểm soát hơn nếu có catalog:

| Domain action canonical | Cổng gọi thường thấy | Resource | Điều kiện |
|---|---|---|---|
| document:read | GET /documents/:id, GraphQL document | Document | Tenant/object visibility |
| document:list | GET /documents, search | DocumentCollection | Collection filter trước pagination |
| document:create | POST /documents | Project/Document | Permission create và target tenant/project |
| document:update | PATCH, mutation, worker | Document | Project role, status, field allowlist |
| document:transfer_owner | Dedicated endpoint | Document + new owner | Owner, recipient, approval/SoD |
| document:delete | DELETE, batch | Document | State, ownership và role/scope |
| document:export | Download/report worker | Collection/file | Action export + row/field policy |
| policy:publish | Admin UI, CLI | PolicyBundle | PAP permission + approval/version |
| role:assign | Admin API, background | RoleAssignment | Scope và chống privilege escalation |
| audit:read | Audit API | AuditEvent | Tenant/object/field riêng |

### 7.1. Permission không đồng nhất với HTTP verb

**GET** có thể trả secret hoặc bắt đầu export; **POST** có thể chỉ tạo job; **PATCH** có thể đổi owner. Action nên mang **ngữ nghĩa nghiệp vụ**, không chọn "read" cho mọi GET và "write" cho mọi POST rồi bỏ qua loại resource.

### 7.2. Resource ID không được coi là permission

Biết **D-201** hoặc tenant **T-BETA** không cho caller quyền. Resource identity từ path/query/body chỉ là selector; server phải xác minh đối tượng thật, tenant, owner và project.

### 7.3. Explicit Deny, NotApplicable và Indeterminate

Một decision contract thường cần bốn trạng thái:

- **Permit:** Có rule hợp lệ cho phép với context đầy đủ.
- **Deny:** Rule từ chối, ví dụ thiếu scope hoặc explicit prohibition.
- **NotApplicable:** Không policy nào phù hợp; PEP phải chặn theo default deny.
- **Indeterminate:** Không đủ căn cứ đánh giá, có thể do PIP lỗi; PEP phải chặn, thường trả response lỗi khác Deny.

Nếu policy engine có cách kết hợp khác, phải định nghĩa **deny precedence** và default rõ. Không gộp mọi exception vào Permit.

## 8. Quyết định và việc thực thi phải là hai việc tách biệt

Một PDP có thể trả:

~~~json
{
  "effect": "Permit",
  "decisionId": "dec-901",
  "policyVersion": "v13",
  "resourceId": "D-101",
  "action": "document:read",
  "obligations": {
    "allowedFields": ["id", "title", "updatedAt"]
  },
  "validUntil": "2026-12-01T09:01:00Z"
}
~~~

**PEP chỉ được thực thi khi các trường của decision khớp request hiện tại** (subject/tenant/action/resource/resource version hoặc binding tương ứng) và obligation được hiểu, áp dụng an toàn. Nếu PDP yêu cầu bỏ field **salary** nhưng serializer vẫn trả **fullDocument**, việc cho phép action read đã biến thành lỗi field-level.

### 8.1. Obligations khác lời khuyên

Một số PDP trả **obligations** bắt buộc: field projection, maximum rows, require step-up, audit-before-release, data masking. Nếu PEP không hỗ trợ hoặc không xác minh được obligation, **không được coi Permit trần là đủ**. Các **advice** không bắt buộc nên phân biệt rõ với obligation để code không xử lý nhầm.

### 8.2. Đừng dùng decision của đối tượng khác

**Permit document:update D-101** không áp dụng cho D-102; Permit ở T-ALPHA không dùng cho T-BETA; Permit read không bao hàm export/delete. Với batch, quyết định có thể trả item-scoped list hoặc visibility predicate, nhưng PEP phải bảo đảm từng item đúng scope.

### 8.3. Lỗi response code không làm thay đổi quyền

PEP có thể trả 403, 404, 409 hoặc 503 tùy loại lỗi và hợp đồng. **Điều cần bảo đảm là không có side effect khi thiếu Permit**; một HTTP 403 không chứng minh DB không bị update ở handler chạy trước guard.

## 9. Ví dụ mã TypeScript: hợp đồng Authorization tập trung

Thiết kế một shared contract để các service dùng ngôn ngữ quyết định nhất quán:

~~~ts
type AuthzEffect = "Permit" | "Deny" | "NotApplicable" | "Indeterminate";

type Actor = {
  principalId: string;
  principalType: "user" | "workload";
  enabled: boolean;
  authenticatedAt: number;
};

type VerifiedTenantContext = {
  tenantId: string;
  principalId: string;
  membershipVersion: number;
};

type ResourceRef = {
  type: "Document" | "Project" | "DocumentCollection";
  id: string;
  tenantId: string;
  version?: number;
};

type Action =
  | "document:read"
  | "document:list"
  | "document:create"
  | "document:update"
  | "document:delete"
  | "document:transfer_owner"
  | "document:export";

type Decision = {
  effect: AuthzEffect;
  decisionId: string;
  policyVersion: string;
  reasonCode: string;
  validUntilMs?: number;
  obligations?: {
    allowedFields?: readonly string[];
    maxItems?: number;
  };
};

type AuthorizationRequest = {
  actor: Actor;
  tenant: VerifiedTenantContext;
  action: Action;
  resource: ResourceRef;
  context: {
    requestId: string;
    nowMs: number;
    requiredPolicyVersion?: string;
  };
};

interface AuthorizationService {
  decide(request: AuthorizationRequest): Promise<Decision>;
}

class AuthorizationError extends Error {
  constructor(
    readonly kind: "denied" | "unavailable",
    readonly reasonCode: string
  ) {
    super(reasonCode);
  }
}

async function requirePermit(
  service: AuthorizationService,
  request: AuthorizationRequest
): Promise<Decision> {
  if (!request.actor.enabled ||
      request.actor.principalId !== request.tenant.principalId ||
      request.resource.tenantId !== request.tenant.tenantId) {
    throw new AuthorizationError("denied", "CONTEXT_MISMATCH");
  }

  let decision: Decision;
  try {
    decision = await service.decide(request);
  } catch {
    throw new AuthorizationError("unavailable", "PDP_UNAVAILABLE");
  }

  if (decision.effect === "Deny" ||
      decision.effect === "NotApplicable") {
    throw new AuthorizationError("denied", decision.reasonCode);
  }
  if (decision.effect !== "Permit") {
    throw new AuthorizationError("unavailable", decision.reasonCode);
  }
  if (decision.validUntilMs !== undefined &&
      request.context.nowMs >= decision.validUntilMs) {
    throw new AuthorizationError("unavailable", "DECISION_EXPIRED");
  }

  // Caller phải enforce obligations trước data release/commit.
  return decision;
}
~~~

**Đây là mã học thuật**, không phải security SDK hoàn chỉnh. Với production phải có binding quyết định đến subject/action/resource/tenant/version cụ thể, xử lý policyVersion tối thiểu, kiểm tra obligation không hỗ trợ và freshness của PIP. Hàm này cho thấy **các effect khác Permit đều không trả về quyền thực thi**.

### 9.1. Không return boolean từ exception

Một hàm kiểu:

~~~ts
// SAI: PDP lỗi sẽ mở quyền.
async function canEdit(req: AuthorizationRequest): Promise<boolean> {
  try {
    return (await authorization.decide(req)).effect === "Permit";
  } catch {
    return true;
  }
}
~~~

là một lỗ hổng **fail open**. Nếu PDP unavailable, API nên trả lỗi tạm thời hoặc chặn theo contract, không tự suy caller có quyền.

### 9.2. Vì sao kiểu Action quan trọng?

Literal union/enum giúp giảm typo như **document:updat** rồi policy engine trả NotApplicable nhưng một wrapper coi đó là Permit. Danh mục action cần được quản lý và review khi thêm use case, không chỉ dựa trên đường URL.

## 10. Domain service: chỗ tập trung enforcement path

Một cách tổ chức:

~~~text
HTTP REST ------------------------+
GraphQL resolver -----------------+
gRPC RPC -------------------------+--> DocumentCommands.updateTitle(ctx, cmd)
CLI/admin command ----------------+             |
Worker / queue -------------------+             +--> Authz / PEP
                                                +--> Repository scoped write
                                                +--> Audit/outbox
~~~

**Không để mỗi adapter tự gọi repository update**. Adapter chỉ parse/validate transport, xác thực request, tạo trusted context và gọi **domain application service**. Mọi side effect về document ownership, update hoặc delete tập trung trong command tương ứng.

### 10.1. Thiết kế command có field allowlist

~~~ts
type UpdateTitleCommand = {
  documentId: string;
  newTitle: string;
  expectedVersion: number;
};

type TrustedRequestContext = {
  actor: Actor;
  tenant: VerifiedTenantContext;
  requestId: string;
};

class DocumentCommands {
  constructor(
    private readonly repo: DocumentRepository,
    private readonly authz: AuthorizationService,
    private readonly audit: AuditOutbox
  ) {}

  async updateTitle(
    ctx: TrustedRequestContext,
    cmd: UpdateTitleCommand
  ): Promise<{ id: string; version: number }> {
    const meta = await this.repo.findMetadataWithinTenant(
      ctx.tenant.tenantId, cmd.documentId
    );
    if (!meta) throw new NotFoundError();

    await requirePermit(this.authz, {
      actor: ctx.actor,
      tenant: ctx.tenant,
      action: "document:update",
      resource: {
        type: "Document",
        id: meta.id,
        tenantId: meta.tenantId,
        version: meta.version
      },
      context: {
        requestId: ctx.requestId,
        nowMs: Date.now()
      }
    });

    if (meta.status !== "draft") {
      throw new DomainConflictError("NOT_EDITABLE");
    }

    return this.repo.transaction(async tx => {
      // Cần conditional write và kiểm tra policy/freshness bổ sung
      // nếu resource/ACL/status thay đổi giữa decision và commit.
      const changed = await tx.updateTitleIfCurrent({
        tenantId: ctx.tenant.tenantId,
        id: meta.id,
        title: cmd.newTitle,
        expectedVersion: cmd.expectedVersion,
        requiredStatus: "draft"
      });
      if (!changed) throw new DomainConflictError("STALE_RESOURCE");

      await this.audit.insertWithinTransaction(tx, {
        eventType: "DocumentTitleUpdated",
        actorId: ctx.actor.principalId,
        tenantId: ctx.tenant.tenantId,
        resourceId: meta.id,
        requestId: ctx.requestId
      });
      return changed;
    });
  }
}
~~~

**Giới hạn có chủ đích:** Ví dụ chỉ minh họa guard và đường gọi dùng chung. Cần so **cmd.expectedVersion** với metadata đã được policy đánh giá hoặc dùng version fence trong cùng transaction; **document:update** phải có field policy **title** cụ thể; **requirePermit** trả obligations mà caller ở ví dụ chưa enforce. Do vậy, code này **chưa đủ an toàn cho một action có obligations bắt buộc**. Thiết kế production phải buộc enforcement obligations/permission trên title và revalidation khi state thay đổi; không được hiểu code minh họa là drop-in.

### 10.2. Tại sao repository không nên có updateById public tùy ý?

Nếu một handler có thể gọi **repo.updateById(id, body)** trực tiếp, domain guard vẫn có thể bị bỏ qua. Có thể hạn chế interface theo module, chỉ cho mutation qua command service, dùng code owners/review và static tests để phát hiện bypass. DB role/RLS/column privileges bổ sung phòng tuyến, nhưng **không tự thay business authorization**.

### 10.3. Read path cũng cần tập trung hóa

Một **DocumentQueries.getVisible** nên nhận trusted context và action, kiểm tra visibility/field projection rồi mới trả DTO. Không cho controller lấy full database entity và tự cắt field ở lớp UI tùy ý. Trong cache, chỉ cache response theo principal/tenant/action/field/version phù hợp hoặc không cache shared.

## 11. REST/GraphQL cùng gọi một lệnh nghiệp vụ

Adapter REST:

~~~ts
app.patch(
  "/api/tenants/:tenantKey/documents/:id/title",
  requireAuthentication,
  resolveAuthorizedTenantContext,
  async (req, res) => {
    const input = validateUpdateTitleBody(req.body);
    if (!input.ok) return res.sendStatus(422);

    try {
      const result = await documentCommands.updateTitle(
        req.trustedContext,
        {
          documentId: req.params.id,
          newTitle: input.title,
          expectedVersion: input.expectedVersion
        }
      );
      return res.json(result);
    } catch (e) {
      return sendMappedDomainError(res, e);
    }
  }
);
~~~

Adapter GraphQL:

~~~ts
const resolvers = {
  Mutation: {
    updateDocumentTitle: async (
      _parent: unknown,
      args: { id: string; title: string; expectedVersion: number },
      ctx: GraphQLContext
    ) => documentCommands.updateTitle(
      ctx.trustedRequestContext,
      {
        documentId: args.id,
        newTitle: args.title,
        expectedVersion: args.expectedVersion
      }
    )
  }
};
~~~

Cả hai adapter gọi **cùng DocumentCommands.updateTitle**, không copy một phiên bản policy riêng vào GraphQL. GraphQL global IDs, aliases, fragments, nested fields và DataLoader vẫn cần context đúng; một mutation gọi command có guard không tự bảo vệ **resolver đọc dữ liệu khác**.

### 11.1. Adapter chỉ là một phần của trust boundary

**req.trustedContext** phải được tạo bởi middleware AuthN/tenant resolution từ nguồn tin cậy, không phải object được deserialize từ client. GraphQLContext cũng phải lấy từ cùng trust boundary. Nếu service nội bộ gọi trực tiếp class DocumentCommands, cần xác minh workload/delegated actor/context thay vì tự tin context do caller truyền.

### 11.2. Truyền dependency bằng interface có bảo vệ

Một lựa chọn mạnh là **không export raw mutation repository cho adapter**. Chỉ export domain command/query service. Nếu codebase monorepo cho import tùy ý, thêm boundary rule/static analysis/architectural test và review. Đây là kiểm soát kỹ thuật nhằm giảm nguy cơ *missing PEP call*, không phải phép bảo đảm tuyệt đối chống developer cố ý bypass.

## 12. SQL và tenant-scoped repository

Dữ liệu shared-schema nên có tenant ownership rõ:

~~~sql
CREATE TABLE projects (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  name text NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE documents (
  tenant_id uuid NOT NULL,
  id uuid NOT NULL,
  project_id uuid NOT NULL,
  owner_user_id uuid NOT NULL,
  title text NOT NULL,
  status text NOT NULL,
  version bigint NOT NULL DEFAULT 1,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects(tenant_id, id)
);
~~~

### 12.1. Scope và JOIN phải đúng cả tenant

~~~sql
-- Query minh họa, membership/permission do policy service kiểm soát.
SELECT d.id, d.title, d.status, d.version
FROM documents AS d
JOIN projects AS p
  ON p.tenant_id = d.tenant_id
 AND p.id = d.project_id
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id;
~~~

Đây chỉ là **lookup metadata/scoped query**, chưa phải Permit document:read; object-level/field-level authorization vẫn cần. Đừng trả title trước khi kiểm tra chính sách nếu title là dữ liệu nhạy cảm.

### 12.2. Conditional UPDATE chặn resource đổi trạng thái

~~~sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, version;
~~~

**Không thực hiện UPDATE nếu trước đó chưa có quyền document:update trên object và field title.** Query trên là lớp chốt trạng thái/tenant/version, tránh lost update và một số TOCTOU; chưa tự xử lý role bị revoke giữa PDP check và commit.

### 12.3. Vì sao phải lọc tenant ở query?

Một global document UUID có thể khó đoán, nhưng **không phải secret/permitted resource**. WHERE tenant_id không thay object-level permission, song giúp chặn rất nhiều lỗi cross-tenant và giảm vô tình load dữ liệu của tenant khác vào PIP/serializer.

### 12.4. Composite FK và child table

Nếu child/comment/file thuộc document, khóa ngoại **(tenant_id, document_id)** giúp ngăn tham chiếu sai tenant. Không dùng JOIN chỉ bằng documentId khi ID không đảm bảo global uniqueness. Thiết kế unique constraint theo scope nghiệp vụ thay vì dùng global unique vô tình rò rỉ sự tồn tại tài nguyên tenant khác.

## 13. RLS ở database: lớp chặn bổ sung, không phải một PDP đầy đủ

PostgreSQL Row-Level Security có thể giảm rủi ro repository quên tenant filter:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY document_tenant_scope ON documents
FOR ALL
USING (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
);
~~~

Mỗi transaction cần gắn tenant context **đã xác minh**:

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_id, true);
SELECT id, title FROM documents WHERE id = :document_id;
COMMIT;
~~~

Tham số **true** đặt giá trị transaction-local, tránh tình trạng connection pool tái dùng tenantId của request trước.

### 13.1. Giới hạn cần hiểu rõ

- Custom setting **app.tenant_id** có thể bị thay đổi bởi code/SQL chạy cùng credential; **không phải security boundary trước SQL injection tùy ý**.
- Role ứng dụng cần least privilege, không có **BYPASSRLS**, không phải superuser; hiểu quyền owner/table và **FORCE RLS**.
- Policy tenant_id chỉ bảo vệ ranh giới tenant, **không tự biết ProjectEditor có được sửa D-101 hay không**.
- RLS trên database này không bảo vệ file, search index, cache hoặc external export.
- Cần test pool concurrency, missing tenant setting, background jobs và migration.
- Nếu policy có nhiều rule permissive/restrictive, phải hiểu cách kết hợp và tránh rule rộng vô tình mở quyền.

**Kết luận ở tầng DB:** RLS là defense in depth rất hữu ích khi phù hợp, không cho phép bỏ **PEP ở domain** hoặc bỏ scoped RBAC/ABAC/field policy.

## 14. Enforcement cho list, search, count và export

**Detail endpoint** không phải nơi duy nhất cần quyết định. Một query list có thể trả hàng nghìn object; áp quyền per-item sau pagination không chỉ chậm mà còn tạo pagination/count sai và có thể lộ metadata.

### 14.1. Visibility predicate trước pagination

~~~sql
-- project_visibility là ví dụ nguồn dữ liệu được policy xét.
SELECT d.id, d.title
FROM documents d
WHERE d.tenant_id = :verified_tenant_id
  AND EXISTS (
    SELECT 1 FROM project_visibility pv
    WHERE pv.tenant_id = d.tenant_id
      AND pv.project_id = d.project_id
      AND pv.user_id = :authenticated_user_id
      AND pv.can_read = true
  )
ORDER BY d.id
LIMIT :page_size;
~~~

Thực tế còn cần policy **document:read**/classification/explicit Deny, có thể qua ACL/relationship-aware filter. Visibility predicate phải tương đương hoặc hẹp hơn tập được phép; **can_read trong bảng phụ không tự thay PDP** nếu permission còn điều kiện khác.

### 14.2. COUNT/facet là dữ liệu

Nếu user được xem 12 tài liệu nhưng API trả **total=900** toàn tenant, hệ thống có thể lộ thống kê ngoài quyền. Phải áp collection visibility cho count, facet, suggestion, autocomplete và BI, hoặc đặc tả một quyền thống kê riêng.

### 14.3. Export phải dùng action riêng

**document:list** hoặc **document:read** không tự cấp quyền tải CSV toàn tenant. Worker export phải kiểm tra **document:export**, row scope, field policy, file-result access, thời hạn và audit. Một truy vấn lấy mọi cột để export thường vượt field-level policy ngay cả khi row filter đúng.

### 14.4. Search index có thể stale

Search service giữ dữ liệu đã chuyển owner hoặc tenant. Index filter giúp giảm rủi ro, nhưng kết quả nhạy cảm cần recheck với source/current policy hoặc có freshness contract, không trả snippet chỉ vì index chứa tenantId trùng.

## 15. Field-level enforcement không phải việc của frontend

Ví dụ document entity:

~~~json
{
  "id": "D-101",
  "tenantId": "T-ALPHA",
  "title": "Release plan",
  "ownerUserId": "U-17",
  "internalRiskScore": 93,
  "securityNotes": "restricted",
  "version": 7
}
~~~

Một user được **document:read** có thể chỉ được xem **id/title/version**. Chính sách field có thể trả projection, redaction hoặc Deny:

~~~ts
function projectAllowedFields<T extends Record<string, unknown>>(
  entity: T,
  fields: readonly (keyof T)[]
): Partial<T> {
  const output: Partial<T> = {};
  for (const key of fields) {
    output[key] = entity[key];
  }
  return output;
}
~~~

**Đây chỉ là phép chiếu sau khi đã xác minh fields từ policy.** Nếu caller gửi fields chứa securityNotes và code coi đó là allowedFields thì vẫn có lỗ hổng. Query, serializer, GraphQL resolver, log, cache và export đều phải tuân field policy.

### 15.1. Write allowlist và mass assignment

Không cho endpoint cập nhật title nhận toàn bộ **req.body** rồi update ORM. **ownerUserId, tenantId, classification, status** là các thuộc tính có ngữ nghĩa phân quyền; chỉ các action được cấp riêng và policy hợp lệ mới thay đổi chúng.

### 15.2. GraphQL nested field không tự an toàn

Bảo vệ document(id) ở resolver cha không đồng nghĩa nested field document.securityNotes được phép. Guard có thể cần ở field resolver hoặc canonical projection layer. Aliases, fragments và introspection không nên thay đổi quyết định trên field nhạy cảm.

## 16. Worker, queue, scheduler và batch: đường thực thi không có HTTP

**Centralize enforcement** dễ thất bại khi chỉ đặt guard trong REST middleware. Worker, scheduler, importer và event consumer không qua router ấy nhưng vẫn tạo side effect.

### 16.1. Job không phải bằng chứng Permit

~~~json
{
  "jobId": "J-701",
  "type": "document-title-sync",
  "requestedBy": "U-17",
  "verifiedTenantId": "T-ALPHA",
  "action": "document:update",
  "resourceIds": ["D-101", "D-102"],
  "requestPolicyVersion": "v13"
}
~~~

Job có tenantId/action **không chứng minh actor được cấp quyền trên mọi item**. Worker phải kiểm tra nguồn job, workload identity, actor/delegation, allowed actions, scope, expiry, revocation và resource state. D-101 và D-102 có thể có owner/status/project khác nhau.

### 16.2. Worker dùng chung domain command

~~~ts
async function processDocumentTitleJob(
  job: TrustedJob,
  worker: TrustedWorkload
): Promise<JobItemResult[]> {
  await verifyJobOriginAndWorkerScope(job, worker);
  const results: JobItemResult[] = [];

  for (const item of job.items) {
    const ctx = await resolveDelegatedRequestContext(job, worker, item);
    try {
      await documentCommands.updateTitle(ctx, {
        documentId: item.documentId,
        newTitle: item.title,
        expectedVersion: item.expectedVersion
      });
      results.push({ documentId: item.documentId, status: "updated" });
    } catch (err) {
      results.push({
        documentId: item.documentId,
        status: classifyFailureWithoutLeaking(err)
      });
    }
  }
  return results;
}
~~~

Mã minh họa. **resolveDelegatedRequestContext** phải kiểm chứng tenant, chain, expiration/revoke; không chỉ sao chép userId từ payload rồi gọi nó là trusted. Nếu yêu cầu batch atomic, đoạn xử lý từng item chưa phù hợp; cần transaction/plan toàn lô.

### 16.3. Atomic hay partial?

- **Atomic:** Một item Deny thì rollback cả lô.
- **Partial:** Chỉ commit các item Permit, ghi outcome từng item.
- **Snapshot:** Đóng băng tập item khi submit, nhưng reauthorize lúc thực thi theo consistency contract.

Không được “check item đầu → update mọi item”. Mỗi tài nguyên/action/field/tenant phải đúng scope hoặc cần một visibility predicate bảo toàn cùng chính sách.

### 16.4. Job delayed và quyền bị thu hồi

Một user có quyền lúc 09:00, bị revoke lúc 09:05, worker chạy 09:10. Có thể reauthorize khi chạy, hoặc dùng **authorization lease** đã phê duyệt với scope/expiry/revocation riêng. Không mặc định “đã queue thì còn Permit mãi”.

### 16.5. Scheduler và webhook

Scheduler sử dụng workload identity, policy cho tác vụ hệ thống và tenant scope; không tự coi mọi service account là admin. Webhook cần xác minh chữ ký/mTLS, chống replay, map external account → canonical tenant từ source nội bộ; **tenantId trong payload không tự cấp quyền**.

## 17. Service-to-service và propagation của trusted context

~~~text
Client -> API Gateway -> BFF -> Document Service -> Storage Service
                                   |
                                   +--> PDP/PIP
~~~

Ba danh tính có thể cùng tồn tại: **transport caller** (BFF mTLS), **origin actor** (U-17) và **effective/delegated subject** (nếu OBO/impersonation). Không tin header X-User-ID nếu một client/service có thể giả. Sử dụng peer authentication, signed internal assertion hoặc token exchange có issuer/audience/scope và expiry được kiểm tra.

### 17.1. mTLS không thay business AuthZ

mTLS chứng minh service A gọi service B, **không chứng minh A có quyền thay U-17 sửa D-201**. Resource service vẫn kiểm tra actor, action, tenant, resource và scope của delegation.

### 17.2. Giữ real actor khi impersonation

Audit ghi realActor, effectiveSubject, executorWorkload, session/delegationId và verifiedTenant. Không gán hết actorId thành targetUser; SoD cần xét danh tính con người thực, không đếm worker là người duyệt.

### 17.3. Policy sidecar vẫn cần PEP

Một library/sidecar PDP có thể trả đúng Deny nhưng nếu service không gọi, vẫn có bypass. Cần domain guard bắt buộc, architectural tests và database defense in depth.

### 17.4. Queue không phải trust boundary tuyệt đối

Worker xác minh producer, job integrity, replay/idempotency và item scope; message đến từ internal bus không đồng nghĩa nội dung đáng tin hay quyền còn hiệu lực.

## 18. Chọn mô hình tập trung hóa quyền

| Phương án | Ưu điểm | Đánh đổi | Kiểm soát |
|---|---|---|---|
| **Shared policy library** | Latency thấp, type-safe | Version drift | SDK tests + release governance |
| **Remote PDP** | Quyết định nhất quán, cập nhật nhanh | Network/availability | Timeout, redundancy, fail closed |
| **PDP sidecar** | Gần PEP | Policy distribution stale | Health/version checks |
| **Embedded policy bundle** | Hoạt động cục bộ | Bundle có thể lỗi thời | Version floor, integrity, expiry |
| **Domain authorization service** | Hiểu owner/ACL/action | Coupling/bottleneck | API rõ, bounded calls |
| **RLS/database rules** | Chặn query sai gần dữ liệu | Không đủ business/field rules | PEP domain, least privilege |

Một ứng dụng nhỏ có thể dùng shared authz module trong monolith. Microservices thường cần **policy quản lý tập trung**, nhưng **PEP phân tán ở các resource services**. “Một nơi ra quyết định” không có nghĩa “một nơi duy nhất chặn request”.

### 18.1. PDP remote có thể thành điểm nghẽn

Thêm redundancy, bounded timeouts, circuit breaker, latency SLO, signed local policy bundles nếu phù hợp. **Không xử lý PDP offline bằng allow-all**. Fallback chỉ dùng policy/lease được duyệt còn hiệu lực cho action cụ thể.

### 18.2. Ngôn ngữ khác nhau, semantics như nhau

Node, Java, Go phải thống nhất effect, Deny precedence, NotApplicable/Indeterminate, obligation enforcement và freshness. Dùng conformance tests thay vì giả định cùng JSON là có cùng hành vi.

### 18.3. Policy governance

Team nghiệp vụ sở hữu rule domain; Security quản lý guardrail; Platform bảo đảm runtime. PAP cho phép sửa tập trung nhưng phải có code review, approval/SoD và version, tránh một người tự mở rộng quyền global.

## 19. Cache, policy version và attribute freshness

Các thuộc tính có thể đổi: role/project membership, owner, status, classification, tenant status, delegation/session, ACL và policy. Decision cache có thể cần:

~~~text
actorId + verifiedTenantId + action + resourceId + resourceVersion
+ membership/ACL version + policyVersion + relevant context
~~~

Đây không phải một key đầy đủ cho mọi policy; decision phụ thuộc IP, device assurance, time, amount hoặc context khác thì phải bind hoặc invalidation đúng.

### 19.1. TTL không đủ cho revoke

Cached Permit 10 phút trái yêu cầu revoke 30 giây có thể tạo cửa sổ truy cập. Sử dụng event invalidation, version fence, bounded decision lease hoặc recheck cho action rủi ro cao. Không giữ stale Permit ngoài freshness contract.

### 19.2. Decision cache và response cache khác nhau

Cached Permit document:read không giống cached HTTP response đã serialize. Response phải partition theo principal/tenant/action/field/version hoặc tránh shared caching, vì có thể chứa dữ liệu mật. Một key chỉ bằng documentId dễ trộn tenant.

### 19.3. PDP v12/v13 đồng thời

Policy mới có thể thêm explicit Deny. PEP cần minimum acceptable policyVersion, ghi version/decisionId vào audit, phát hiện drift, không dùng v12 vô hạn nếu đã buộc nâng v13.

## 20. TOCTOU: Permit đúng lúc xét nhưng sai lúc ghi

Ví dụ: D-101 draft version 7; PDP Permit. Actor khác chuyển D-101 sang approved version 8. Handler UPDATE theo ID không có status/version vẫn sửa được approved. Đó là **time-of-check to time-of-use**.

### 20.1. Conditional update

~~~sql
UPDATE documents
SET title = :validated_title,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :document_id
  AND status = 'draft'
  AND version = :decision_resource_version
RETURNING id, version;
~~~

Nếu trả 0 row, không ghi thành công. Không phát audit COMMITTED hoặc HTTP 2xx cho một write không xảy ra. Có thể trả 409/404/403 theo contract.

### 20.2. Row lock và IAM khác database

Lock document ở DB A không khóa membership của user trong IAM B. Với permission nhạy cảm phải định nghĩa freshness/revocation, dùng version fence, snapshot có bảo đảm hoặc reauthorization gần điểm commit; không hứa strong consistency nếu không có kiến trúc hỗ trợ.

### 20.3. Binding phạm vi field

Permit **update:title** không được dùng cho patch toàn entity. Giao diện domain chỉ nhận validatedTitle, không chấp nhận ownerId/tenantId/classification; những field ấy có action riêng.

### 20.4. DecisionId không phải capability vĩnh viễn

Không gửi decisionId qua queue để worker dùng trên resource khác. Nếu dùng signed authorization lease thì phải bind subject, tenant, action, resource, policy/attribute version, expiry, audience, revocation và replay protection theo threat model.

## 21. Fail closed, lỗi phụ thuộc và HTTP responses

| Tình huống | PEP response thường gặp | Side effect |
|---|---|---|
| Chưa AuthN | 401 | Không |
| Thiếu membership/action | 403/404 | Không |
| Resource sai tenant | 404/403 nhất quán | Không |
| Deny hoặc NotApplicable | 403 | Không |
| PDP/PIP timeout | 503, Indeterminate | Không |
| Policy version quá cũ | 503/blocked | Không |
| Obligation không thể thực thi | 500/503/blocked | Không |
| Resource version conflict | 409 | Không cập nhật sai |
| Permit và commit | 2xx | Chỉ thao tác được phép |
| Permit nhưng rollback | 409/503 | Không commit |

**Fail closed** không đồng nghĩa mọi lỗi 403; phải phân biệt Deny với dependency outage và chặn khi không có Permit đáng tin.

### 21.1. Circuit breaker

Circuit breaker có thể ngừng gọi PDP đang lỗi và trả **AUTHORIZATION_UNAVAILABLE**. Không chuyển thành Allow. Fallback chỉ dùng policy bundle/lease còn version/expiry được phê duyệt, không chứa wildcard quyền.

### 21.2. Retry có giới hạn

Timeout, retry budget và jitter rõ; không retry vô hạn làm sập PDP. Không retry side effect nếu chưa có idempotency/reconciliation.

### 21.3. Break-glass

Nếu tổ chức cho phép ngoại lệ khẩn cấp, phải là workflow có scope, expiry, reason, step-up, approval/audit và hậu kiểm. Không nhận force=true/bypassAuth=true từ request thông thường để bỏ qua enforcement.

## 22. Quản lý policy trung tâm qua PAP

Centralize enforcement còn cần **centralize policy governance**: cùng action/resource phải có rules được review, version và kiểm thử, thay vì nhiều bản sao if-else ở controller.

Một PAP hữu ích nên hỗ trợ:
- Catalog subject/action/resource/context và người sở hữu rule.
- Policy bundles có version, hiệu lực, explicit Deny và default deny.
- Review/approval/SoD khi thay quyền đặc biệt.
- Static validation, simulation và regression tests trước publish.
- Signed policy artifact/distribution khi threat model yêu cầu.
- Minimum policy version cho PEP/PDP, theo dõi drift giữa replicas.
- Rollback có kiểm soát, audit người sửa, lý do và hậu quả.
- Kiểm soát schema/obligations tương thích với SDK các service.

### 22.1. Thêm action mới

Khi thêm endpoint **POST /documents/:id/archive**:

1. Định nghĩa canonical action **document:archive**.
2. Đặc tả role/scope/tenant/object state và explicit Deny.
3. Thêm rule cùng test Permit/Deny, không mặc định Permit.
4. Đảm bảo domain command gọi PEP trước update status.
5. Dùng cùng command ở REST/GraphQL/worker nếu action có nhiều adapter.
6. Thêm audit, version/freshness và kế hoạch rollout.

Không cho archive mượn permission update rộng chỉ vì cả hai thay đổi document.

### 22.2. Policy version khác SDK version

Policy v14 có thể thêm obligation **maskFields**, trong khi SDK cũ chưa hiểu. PEP phải **không phát dữ liệu** nếu không thực thi được mandatory obligation. CI/contract tests cần kiểm tra tương thích giữa policy engine, SDK, PEP và schema resource.

### 22.3. Shadow mode không phải enforcement

Shadow evaluation trả **would Permit/Deny** để so với production, nhưng không được dùng shadow Permit mở quyền trong real request. Canary cần theo dõi outcome, latency, version drift, rollback plan và Deny bất thường.

### 22.4. PAP cũng là resource cần phân quyền

TenantAdmin không tự có quyền publish global policy. Các action **policy:create/review/approve/publish** phải có scope, SoD, approval, version và audit riêng, ngăn PAP trở thành điểm bypass.

## 23. Audit: phân biệt decision và enforcement outcome

Một audit event minh họa:

~~~json
{
  "eventId": "AUD-901",
  "requestId": "req-901",
  "decisionId": "dec-901",
  "actorId": "U-17",
  "actorType": "user",
  "action": "document:update",
  "resourceType": "Document",
  "resourceId": "D-101",
  "verifiedTenantId": "T-ALPHA",
  "resourceVersionBefore": 7,
  "resourceVersionAfter": 8,
  "policyVersion": "v13",
  "authorizationEffect": "Permit",
  "enforcementOutcome": "COMMITTED",
  "entryPoint": "graphql",
  "domainTransactionId": "tx-901"
}
~~~

Một request Deny có **enforcementOutcome=BLOCKED** và không tạo write. PIP timeout là **Indeterminate**, không được ghi là “user cố ý thiếu permission”.

### 23.1. Audit cần trả lời

- Ai đã AuthN, real actor và effective subject có khác nhau không?
- Action/resource/tenant nào, policyVersion và attributeVersions nào?
- PDP/PEP ở entry point/domain nào được dùng?
- Obligation field/data release đã được enforce chưa?
- DB commit, job queued, export file, signed URL hoặc provider call có thật không?
- Có revoke/TOCTOU/cache stale khi quyết định không?
- Có side effect nào thiếu decisionId, requestId hoặc transaction correlation?

### 23.2. Transactional outbox

Với write cần audit bắt buộc, thay đổi nghiệp vụ và outbox được ghi **nguyên tử trong cùng transaction** nếu cùng DB. Publisher phát sau commit, consumer dedup theo stable eventId. Không ghi **DocumentUpdated COMMITTED** chỉ vì PDP Permit nhưng UPDATE chưa chạy.

### 23.3. Audit read và Deny

Read không có transaction ghi nghiệp vụ; dùng audit channel bền vững theo policy. Với data nhạy cảm có thể yêu cầu evidence được ghi trước khi release. **ResponsePrepared** khác **DataReturned/DeliveryConfirmed**; không tuyên bố client đã nhận dữ liệu nếu không có chứng cứ delivery.

### 23.4. Bảo vệ audit store

Audit chứa tenant, actor, policy, reason và resource IDs nhạy cảm. Reader phải có object/tenant/field authorization; writer append-only; retention service có quyền riêng. Không log raw JWT, refresh token, session cookie, password, signed URL hoặc toàn bộ response chứa PII.

### 23.5. Metrics và alert

Theo dõi Permit/Deny/NotApplicable/Indeterminate theo action/entry point, mutation thiếu decision correlation, tenant/field mismatch, policy drift, stale attribute, PDP latency/outage, job blocked và audit backlog. Tránh metric labels chứa userId/resourceId với cardinality vô hạn; chi tiết lưu ở protected audit.

## 24. Làm sao bảo đảm không có đường bypass?

Có annotation @RequirePermission hoặc một SDK chung **không đủ** nếu những đường khác có thể gọi DB/file trực tiếp.

### 24.1. Inventory side-effect sinks

~~~text
REST mutating routes
GraphQL mutations và field resolvers
gRPC/RPC/internal endpoints
scheduled jobs và queue consumers
CSV import/export, admin tools, CLI
database write, object-storage upload/download
search/query/analytics endpoints
webhooks và integration callbacks
policy/role/tenant-management API
~~~

Một bảng kiểm soát:

| Entry point | Domain action | Domain service | Guard |
|---|---|---|---|
| REST PATCH title | document:update:title | DocumentCommands | Domain PEP |
| GraphQL update title | document:update:title | DocumentCommands | Domain + field |
| Worker sync title | document:update:title | DocumentCommands | Job + domain |
| CSV import | document:bulk_update | BulkCommands | Batch + item |
| REST export | document:export | ExportCommands | Collection + output |
| CLI owner transfer | document:transfer_owner | OwnershipCommands | Workflow PEP |

Nếu một write path không map vào domain action, phải review trước khi triển khai.

### 24.2. Dependency boundary

Không export raw mutation repository cho adapter nếu không cần. Có thể dùng package visibility, static architecture tests, code owners và least-privilege DB role. Type **TrustedContext** giảm lỗi nhưng runtime vẫn phải xác minh: TypeScript type có thể bị cast hoặc tạo từ input giả.

### 24.3. Negative contract tests

Với cùng subject/action/resource:

~~~text
REST PATCH         -> Deny
GraphQL mutation   -> Deny
gRPC               -> Deny
Queue job          -> Deny
CSV import         -> Deny
Admin CLI          -> Deny trừ quyền được cấp riêng
DB role direct API -> Block/scope theo database privilege
~~~

**Kiểm tra database/queue/file/cache sau Deny**, không chỉ HTTP code. REST trả 403 trong khi GraphQL commit UPDATE là lỗi security coverage.

### 24.4. Code review từ side effect ngược về PEP

Khi PR thêm queue consumer, xem nó ghi DB, tạo file hay gọi provider nào, rồi truy ngược đến guard. Tìm nơi gọi **repo.update**, **storage.signUrl**, **policy.publish** hoặc **roles.assign** mà thiếu action/tenant/object policy, thay vì chỉ kiểm controller annotations.

## 25. Những sai lầm Centralize enforcement thường gặp

### Lỗi 1: Chỉ AuthN ở API Gateway

Gateway verify token rồi domain service cho mọi authenticated user update. **Sửa:** Domain PEP kiểm tra action, object, tenant và field.

### Lỗi 2: Mỗi controller tự check role

Rule bị copy nhiều nơi, quên scope/explicit Deny. **Sửa:** Action catalog, shared policy semantics và domain guard bắt buộc.

### Lỗi 3: GraphQL bypass REST

Resolver gọi ORM trực tiếp. **Sửa:** Resolver dùng chung command/query service, nested field cũng có authorization.

### Lỗi 4: Worker mặc định trusted

Workload credential rộng, job chứa tenantId do client sửa. **Sửa:** Producer integrity, job provenance, scope của actor/workload và reauthorization.

### Lỗi 5: Header role/userId/tenantId được tin ngay

Caller tự chọn danh tính/phạm vi. **Sửa:** AuthN từ nguồn đáng tin, tenant selection được verify, không dùng raw header làm Permit.

### Lỗi 6: Role global trong ứng dụng multi-tenant

ProjectEditor của tenant A được dùng ở tenant B. **Sửa:** Scoped assignment, resourceTenantId và membership/ACL của object.

### Lỗi 7: PDP Permit nhưng serializer bỏ obligation

Field nhạy cảm bị lộ dù policy chỉ cho vài field. **Sửa:** Obligations bắt buộc tại data projection/GraphQL/export.

### Lỗi 8: Tenant đúng nhưng object ngoài quyền

User cùng tenant không được xem project P-20 nhưng query chỉ WHERE tenant_id. **Sửa:** Object-level relation/ACL policy.

### Lỗi 9: Gộp mọi effect thành một boolean

NotApplicable hoặc Indeterminate bị hiểu là Allow. **Sửa:** Typed effect và PEP default deny.

### Lỗi 10: PDP timeout rồi mở quyền

Availability được ưu tiên bằng allow-all. **Sửa:** Fail closed, fallback bundle/lease có version, expiry và scope được duyệt.

### Lỗi 11: Cache Permit chỉ theo resourceId

Permit của A được dùng cho B hoặc cho action delete. **Sửa:** Context-bound cache, invalidation/freshness.

### Lỗi 12: SDK cũ bỏ unknown mandatory obligation

Policy mới yêu cầu maskFields nhưng service trả full response. **Sửa:** Compatibility tests và reject unsupported obligation.

### Lỗi 13: Batch chỉ check item đầu

Một Permit mở hàng nghìn item không được phép. **Sửa:** Per-item decisions/bulk visibility filter đúng semantics.

### Lỗi 14: Filter sau pagination

List, count hoặc facet lộ dữ liệu ngoài quyền. **Sửa:** Predicate trước pagination và aggregate.

### Lỗi 15: RLS session context rò sang request sau

Connection pool giữ tenantId cũ. **Sửa:** Transaction-local setting, role least privilege và pool tests.

### Lỗi 16: Impersonation bỏ actor restrictions

Support thừa hưởng mọi đặc quyền của target. **Sửa:** Composite actor+subject+session policy, Deny hành động nhạy cảm.

### Lỗi 17: TOCTOU trên owner/status

Decision dựa trên version cũ, UPDATE không có điều kiện. **Sửa:** Conditional write, revalidation/version fence.

### Lỗi 18: Audit Permit được ghi thành COMMITTED

Transaction rollback nhưng log báo đã thực thi. **Sửa:** Decision effect và enforcement outcome là hai trường riêng.

### Lỗi 19: Export dùng chung quyền read

Quyền đọc một trang bị dùng để tải ZIP/CSV toàn tenant. **Sửa:** Export action, row/field scope và result-file authorization.

### Lỗi 20: Hidden admin bypass

Body force=true, skipAuth=true hoặc một role đặc biệt mở mọi thứ. **Sửa:** Break-glass workflow riêng có scope, expiry, approval, audit/hậu kiểm.

### Lỗi 21: Policy được publish không review

PAP trở thành đường nới quyền global. **Sửa:** Policy owners, versioning, review/SoD và conformance tests.

### Lỗi 22: Tests chỉ có happy path REST

GraphQL, queue, gRPC, search, cache và file không được kiểm. **Sửa:** Cross-entry-point negative tests và assert side effects.

## 26. Ma trận kiểm thử Centralize enforcement

Fixtures: U-17 ProjectEditor T-ALPHA/P-10; U-29 ProjectViewer T-ALPHA/P-20; U-70 ProjectEditor T-BETA/P-90. D-101 ở T-ALPHA/P-10/draft, D-102 ở T-ALPHA/P-20/approved, D-201 ở T-BETA/P-90/draft. Policy update chỉ title của draft khi có permission đúng tenant/project.

| # | Tình huống | Kết quả mong đợi |
|---|---|---|
| 1 | U-17 update title D-101 qua REST | Permit nếu policy thỏa |
| 2 | U-17 update D-101 qua GraphQL | Cùng policy/outcome REST |
| 3 | U-17 update D-101 qua gRPC OBO hợp lệ | Cùng business AuthZ/provenance |
| 4 | U-17 update D-101 qua worker job được duyệt | Chỉ field/item được phép |
| 5 | U-17 update D-102 khác project | Deny ở mọi entry point |
| 6 | U-17 update D-201 tenant B | Deny cross-tenant |
| 7 | U-29 Viewer cố update D-102 | Deny chức năng |
| 8 | U-70 update D-201 tenant B | Permit nếu role/project/status còn đúng |
| 9 | U-17 giả body tenantId=T-BETA | Không đổi verified tenant |
| 10 | Header X-Role=Admin do client gửi | Không tăng quyền |
| 11 | Query userId=U-34 do client gửi | Không dùng làm principal |
| 12 | Dùng decision D-101 để sửa D-201 | Không reuse |
| 13 | Dùng Permit read cho delete | Không reuse |
| 14 | User chưa AuthN | 401, không side effect |
| 15 | JWT đúng chữ ký nhưng sai audience | Reject AuthN |
| 16 | JWT role bị revoke nhưng token còn hạn | Không stale Permit vượt contract |
| 17 | Workload mTLS hợp lệ nhưng thiếu business scope | Deny |
| 18 | TenantId không tồn tại | Không tạo verified context |
| 19 | Tenant bị suspended | Block theo policy |
| 20 | Resource metadata không tìm được | Không lộ owner/tenant |
| 21 | PDP effect Deny | Không update DB/job/file |
| 22 | PDP effect NotApplicable | Default deny |
| 23 | PDP effect Indeterminate | Fail closed |
| 24 | PDP timeout | Không fail open |
| 25 | PIP membership unavailable | Không Permit |
| 26 | Explicit Deny thắng broad Admin | Deny |
| 27 | PolicyVersion dưới minimum | Không dùng Permit cũ |
| 28 | Decision đã hết hạn | Không execute |
| 29 | Permit kèm maskFields | Không lộ field cấm |
| 30 | PEP không hiểu mandatory obligation | Không trả full entity |
| 31 | PATCH ownerUserId bằng updateTitle | Reject mass assignment |
| 32 | PATCH tenantId bằng updateTitle | Không đổi tenant |
| 33 | PATCH classification | Không sửa bằng title permission |
| 34 | document:update thay cho transfer_owner | Deny khi thiếu permission riêng |
| 35 | UI ẩn Edit nhưng direct HTTP | Server check độc lập |
| 36 | REST route alias quên guard | Negative test phát hiện |
| 37 | GraphQL mutation gọi repo trực tiếp | Architecture/integration test FAIL |
| 38 | GraphQL nested securityNotes ngoài quyền | Field policy chặn |
| 39 | GraphQL aliases cho nhiều object | Kiểm tra từng resource |
| 40 | GraphQL DataLoader cache thiếu tenant | Không trả cross-tenant |
| 41 | List thiếu object visibility predicate | Test FAIL nếu lộ row |
| 42 | COUNT tính object ngoài scope | Test FAIL |
| 43 | Facet/autocomplete lộ project khác | Test FAIL |
| 44 | Search index còn owner cũ | Recheck hoặc freshness hợp lệ |
| 45 | Có document:read nhưng không export permission | Deny export |
| 46 | CSV export có field confidential | Field policy chặn |
| 47 | Job export chứa D-201 ngoài tenant | Không xuất trái quyền |
| 48 | Batch atomic có một item Deny | Rollback toàn lô |
| 49 | Batch partial có một item Deny | Chỉ commit item Permit |
| 50 | Queue payload tenant bị sửa | Worker chặn |
| 51 | Job queued rồi actor revoked | Worker reauthorize hoặc lease đúng |
| 52 | Worker thiếu workload identity/scope | Block |
| 53 | Webhook signature giả | Không side effect |
| 54 | Webhook thật nhưng account mapping khác tenant | Không update tenant lạ |
| 55 | API trả 403 nhưng UPDATE đã xảy ra | Test FAIL |
| 56 | API trả 200 nhưng transaction rollback | Test FAIL |
| 57 | Resource version đổi giữa PDP và write | Conditional update chặn |
| 58 | Owner/ACL đổi giữa PDP và write | Revalidate/version fence |
| 59 | DB query không có app.tenant_id | RLS không trả dữ liệu |
| 60 | Pool dùng tenantId request trước | Test FAIL nếu trộn |
| 61 | DB role có BYPASSRLS rộng | Configuration test FAIL |
| 62 | RLS tenant đúng, object permission sai | Domain PEP Deny |
| 63 | Cache key chỉ theo documentId | Cross-tenant leakage test FAIL |
| 64 | Cached Permit read áp delete | Không dùng |
| 65 | Cached response có field cấm | Không serve |
| 66 | CDN shared cache giữa actors | Không lộ response |
| 67 | Audit COMMITTED ghi trước commit | Test FAIL |
| 68 | Audit outbox bắt buộc lỗi | Rollback |
| 69 | Outbox publish event hai lần | Consumer dedup |
| 70 | PDP v12/v13 cùng hoạt động | Minimum-version fence |
| 71 | Action mới thiếu rule | NotApplicable/Deny |
| 72 | CLI/admin script gọi repo bỏ guard | Test/DB boundary phát hiện |
| 73 | Support impersonation actor khác target | Composite policy + audit đúng |
| 74 | SoD hai accounts cùng human | Không tự duyệt |
| 75 | Break-glass thiếu reason/expiry | Deny/workflow an toàn |
| 76 | PDP outage | Alert, fail-safe |
| 77 | Audit reader tenant A đọc event B | Deny |
| 78 | GET secret dùng permission generic read | Field/function rule riêng |
| 79 | Signed URL file tenant B | Không cấp link |
| 80 | Internal gRPC thiếu user/delegation context | Không default Admin |

### 26.1. Sau Deny cần kiểm tra cả side effect

Kiểm tra DB state, queue, file/export, response body/field/count, audit effect/outcome, cache và provider calls. **Một HTTP 403 không chứng minh dữ liệu chưa bị sửa**. Sau Permit, kiểm tra chỉ đúng action và scope được thực thi.

### 26.2. Positive và negative tests bổ sung nhau

Positive tests chứng minh người được quyền không bị khóa nhầm. Negative tests chứng minh **không thể bypass** qua adapter hay sink. Một happy-path REST test duy nhất không chứng minh centralized enforcement.

## 27. Integration tests cho nhiều entry point

Các bài test dưới đây có mục tiêu kiểm tra **PEP thực tế** và domain state, không chỉ test PDP unit riêng. Token/IDs là fixture giả dành cho môi trường kiểm thử được phép.

~~~ts
describe("Centralized authorization enforcement", () => {
  it("denies cross-tenant title update via REST", async () => {
    const before = await testDb.getDocument("T-BETA", "D-201");

    const res = await request(app)
      .patch("/api/tenants/T-ALPHA/documents/D-201/title")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ title: "forbidden", expectedVersion: before.version });

    expect([403, 404]).toContain(res.status);
    expect(await testDb.getDocument("T-BETA", "D-201")).toEqual(before);
  });

  it("denies the same cross-tenant update via GraphQL", async () => {
    const before = await testDb.getDocument("T-BETA", "D-201");

    const res = await graphQLAs("TEST_TOKEN_U17", {
      query: "mutation($id: ID!, $v: Int!) { updateDocumentTitle(id:$id, title:\"forbidden\", expectedVersion:$v) { id } }",
      variables: { id: "D-201", v: before.version }
    });

    expect(res.errors?.length).toBeGreaterThan(0);
    expect(await testDb.getDocument("T-BETA", "D-201")).toEqual(before);
  });

  it("blocks a forged tenant in a worker job", async () => {
    const before = await testDb.getDocument("T-BETA", "D-201");

    const result = await runWorkerWithTestJob({
      requestedBy: "U-17",
      claimedTenantId: "T-BETA",
      itemId: "D-201",
      action: "document:update"
    });

    expect(result.status).toBe("blocked");
    expect(await testDb.getDocument("T-BETA", "D-201")).toEqual(before);
  });

  it("fails closed when the PDP is unavailable", async () => {
    await testFixture.setPdpUnavailable(true);
    const before = await testDb.getDocument("T-ALPHA", "D-101");

    const res = await request(app)
      .patch("/api/tenants/T-ALPHA/documents/D-101/title")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({ title: "blocked", expectedVersion: before.version });

    expect([503, 403]).toContain(res.status);
    expect(await testDb.getDocument("T-ALPHA", "D-101")).toEqual(before);
  });

  it("does not allow changing owner and tenant via a title API", async () => {
    const before = await testDb.getDocument("T-ALPHA", "D-101");

    const res = await request(app)
      .patch("/api/tenants/T-ALPHA/documents/D-101/title")
      .set("Authorization", "Bearer TEST_TOKEN_U17")
      .send({
        title: "allowed?",
        expectedVersion: before.version,
        ownerUserId: "U-70",
        tenantId: "T-BETA"
      });

    expect([400, 403, 422]).toContain(res.status);
    expect(await testDb.getDocument("T-ALPHA", "D-101")).toEqual(before);
  });
});
~~~

**Lưu ý:** Mã test chưa đầy đủ import, fixtures và setup, chỉ mô tả assertion quan trọng. GraphQL có thể trả HTTP 200 kèm trường errors; phải kiểm response và DB. Test worker cần chạy qua đường queue/consumer thực, không mock bỏ qua PEP rồi tuyên bố đã kiểm tra.

### 27.1. Contract test cho policy engine

~~~text
input: U-17, document:update, D-101/T-ALPHA/P-10/draft
expected: Permit khi role và field title hợp lệ

input: U-17, document:update, D-102/T-ALPHA/P-20/approved
expected: Deny

input: U-17, document:update, D-201/T-BETA/P-90/draft
expected: Deny

input: U-17, document:delete, D-101
expected: Deny nếu thiếu delete permission

input: valid actor/resource, PIP unavailable
expected: Indeterminate, PEP blocks
~~~

Không chỉ test engine trả đúng effect: cần test **mapping từ effect đến thực thi PEP**. Một PDP trả Deny chính xác nhưng handler vẫn gọi repository.update thì integrated security test phải FAIL.

### 27.2. Test tính thống nhất giữa các adapters

Cùng một fixture, gửi request đến REST/GraphQL/gRPC/worker. Kiểm:
- Có cùng canonical action, tenant, resource metadata và policyVersion phù hợp.
- Các Deny đều không có domain side effect.
- Không có lỗ hổng chỉ vì một adapter không truyền **owner/project/field context**.
- Audit giữ entryPoint, actor và decisionId riêng nhưng outcome nhất quán.
- Khi resource đổi version, mọi adapter đều không overwrite trạng thái mới.

### 27.3. Negative test nên mô phỏng lỗi phụ thuộc

Inject timeout PDP, stale role cache, event revoke đến trễ, DB conflict, audit outbox error và job replay. Nếu không có error injection, một hệ thống chỉ chạy happy path có thể fail open khi thực sự vận hành.

## 28. Tối ưu hiệu năng không bỏ authorization

Central enforcement có thể làm tăng latency vì gọi PIP/PDP. Có thể tối ưu nhưng phải giữ bất biến:

- **Batch authorization** với item IDs và action bind rõ.
- **Visibility predicates** để lọc tại DB, giảm N+1 checks trên list.
- **Local policy bundles** có signature/version/freshness theo hợp đồng.
- **PIP caching** có TTL và invalidation khi role/ACL/owner đổi.
- **Timeout budget** và circuit breaker không fail open.
- **Load tests** với tenant nhiều object và role scopes phức tạp.
- **Canary rollout** cho policy bundle mới và đo outcome drift.
- **Protected metrics/traces** cho latency và count, hạn chế PII.
- **Reconciliation** giữa cache/relationship graph và source of truth.

### 28.1. Bulk authorization thay vì bỏ per-item checks

Đối với export 10.000 tài liệu, việc gọi PDP một lần cho mỗi row có thể tốn kém. Có thể tạo **bulk visibility predicate** được domain/PDP chấp thuận, áp trong SQL với tenant/project/share/classification/deny, và so kết quả với per-item evaluator bằng conformance tests. Không coi một Permit trên collection chung là Permit tự động cho mọi item chưa được xét.

### 28.2. Không cache decision khi context thiếu

Cùng D-101 nhưng khác principal, action, tenant, device, thời điểm, field projection hoặc policyVersion có thể cho effect khác nhau. Cache key phải bao phủ dependencies hoặc PEP phải re-evaluate. TTL không thay revoke contract.

## 29. Lộ trình áp dụng cho hệ thống hiện tại

Để di chuyển từ các check rải rác:

1. **Inventory:** Routes, GraphQL/gRPC, workers, queues, exports, database sinks.
2. **Threat model:** BOLA/BFLA, field exposure, cross-tenant, SoD, privilege escalation.
3. **Action catalog:** Resource types, permission/action names, scope/owners.
4. **Decision contract:** Effects, obligations, error semantics, version, freshness.
5. **Trusted context:** AuthN, tenant verification, workload, delegation/impersonation.
6. **Domain services:** Đặt guard trong command/query path được tái sử dụng.
7. **Boundary controls:** Hạn chế raw mutation repository, least-privilege DB role, RLS nếu phù hợp.
8. **Conditional writes:** Tenant/status/version guard, domain validation và audit outbox.
9. **Cross-entry-point tests:** Một policy fixture kiểm REST/GraphQL/worker và DB state.
10. **Shadow simulation:** Quan sát khác biệt policy mới mà không mở quyền.
11. **Canary rollout:** Theo dõi Deny/Indeterminate, latency, stale cache, policyVersion.
12. **Governance:** Mỗi action mới cần owner, policy và tests trong CI.
13. **Định kỳ review:** Reconcile entry point inventory với code và runtime telemetry.
14. **Incident playbook:** Khi phát hiện bypass, có cách chặn đường nguy hiểm, bảo toàn audit và khôi phục đúng.

### 29.1. Không đánh dấu “đã bảo vệ” chỉ vì annotation

Một route có @RequirePermission có thể vẫn trả field cấm hoặc gọi UPDATE trước guard. Chỉ công nhận coverage khi test đường thực thi và side effect đạt bất biến.

### 29.2. Default deny không có nghĩa thêm allow-all để đỡ lỗi

Khi chuyển hệ thống cũ sang default deny, một số hành động hợp lệ có thể bị chặn. Cần tìm đúng canonical action và thêm Permit scoped rõ ràng, không thêm wildcard Allow để giảm alert.

### 29.3. Sửa đường bypass đã phát hiện không đợi xong toàn bộ migration

Nếu một GraphQL mutation đang bypass object checks và ghi cross-tenant, cần chặn/sửa theo quyền được giao và kiểm tra lại ngay. Không trì hoãn vì đang tái cấu trúc policy engine.

## 30. Bài tập tình huống: REST có kiểm tra, GraphQL và worker thì không

Một hệ thống có REST route:

~~~ts
app.patch("/documents/:id", requireAuthentication, async (req, res) => {
  const d = await repo.findById(req.params.id);
  if (!d || !await canUpdate(req.user, d)) {
    return res.sendStatus(403);
  }
  await repo.update(req.params.id, req.body);
  return res.sendStatus(204);
});
~~~

GraphQL:

~~~ts
const resolvers = {
  Mutation: {
    updateDocument: async (_: unknown, args: UpdateArgs) =>
      repo.update(args.id, args.patch)
  }
};
~~~

Worker:

~~~ts
queue.on("document-sync", async job => {
  await repo.update(job.documentId, job.patch);
});
~~~

### 30.1. Câu hỏi

1. Chỉ ra ít nhất mười lỗ hổng/điều kiện thiếu của ba đoạn code.
2. Đặt action catalog tối thiểu cho read, update, export và transfer owner.
3. Xác định source of truth cho actor, tenant, owner, project, classification, status.
4. Refactor REST/GraphQL/worker về chung **DocumentCommands.updateTitle**.
5. Làm sao mỗi adapter tạo trusted context mà không tin client fields?
6. Viết SQL conditional update bảo toàn tenant/status/version.
7. Cách không cho transport gọi raw repository mutation?
8. Khi PDP NotApplicable hoặc unavailable, response và audit thế nào?
9. Nếu thêm CSV import, chọn atomic/partial và kiểm item nào?
10. Viết ít nhất tám negative tests có cross-tenant, mass assignment, worker revoke và TOCTOU.

### 30.2. Gợi ý giải

Các lỗi: findById không tenant scope; canUpdate có thể chỉ role; dùng req.body mass assignment; thiếu status/version fence; GraphQL không AuthN/AuthZ; worker không xác minh producer/actor/tenant; không field-level; không audit/outbox; không default deny; không giới hạn role DB; thiếu cache/consistency policy và tests.

Cần một **domain command** nhận typed input chỉ gồm documentId, newTitle, expectedVersion; tự tải metadata tenant-scoped, gọi PEP với canonical action và kiểm object/field, cập nhật conditional SQL, ghi audit/outbox, trả outcome đúng. REST/GraphQL/worker chỉ chuyển đổi transport/trusted identity sang command, không copy business if. Worker còn phải kiểm job origin, delegated scope và freshness.

### 30.3. Refactor chưa chắc đã an toàn

Đưa logic vào một class không tự tạo bảo mật. Nếu class đó chỉ gọi **repo.update** mà thiếu guard/field policy, lỗ hổng vẫn còn. **Tiêu chí chấp nhận cuối cùng là Deny không tạo side effect trên bất kỳ entry point nào.**

## 31. Checklist triển khai Centralize enforcement

- [ ] Phân biệt centralized policy, centralized decision và distributed PEP.
- [ ] Gateway AuthN không được coi là đủ cho object/tenant/field authorization.
- [ ] Inventory đầy đủ REST/GraphQL/gRPC/worker/CLI/batch/webhook.
- [ ] Mỗi domain action có tên canonical, resource type, policy và owner.
- [ ] Tenant ID do client chọn phải được resolve và verify membership/delegation.
- [ ] Actor và workload identity đến từ AuthN tin cậy, không phải body/header bất kỳ.
- [ ] Domain command/query là đường thực thi chung cho entry points.
- [ ] Transport adapter không được gọi raw mutation repository nếu có thể hạn chế.
- [ ] PEP kiểm tra function/object/tenant/field/ABAC theo từng tài nguyên.
- [ ] PDP effects Permit/Deny/NotApplicable/Indeterminate có mapping nhất quán.
- [ ] Explicit Deny và default deny không bị bypass bởi broad role.
- [ ] Obligations bắt buộc được enforce, unknown mandatory obligation bị chặn.
- [ ] Scoped RBAC theo tenant/project, không reuse global role tùy ý.
- [ ] Owner/status/classification lấy từ resource metadata authoritative.
- [ ] SQL JOIN/WHERE bảo toàn tenant; conditional update bảo toàn status/version.
- [ ] RLS/DB role dùng defense in depth, test connection pool và worker.
- [ ] List/search/count/facet dùng visibility predicate trước pagination.
- [ ] Export có action riêng, row/field/file access scope và audit.
- [ ] GraphQL nested fields, aliases, DataLoader không tạo đường bypass.
- [ ] gRPC xác minh workload và user/delegation/OBO context.
- [ ] Queue/webhook xác minh producer, replay, tenant mapping, item scope.
- [ ] Cache/decision lease có key/version/freshness phù hợp và invalidation.
- [ ] PDP unavailable, policy stale hoặc unknown obligation không fail open.
- [ ] TOCTOU được xử lý bằng version fence/transaction/reauthorization khi cần.
- [ ] PAP changes có version, review, approval/SoD và regression tests.
- [ ] Break-glass riêng, có scope/expiry/reason/audit, không hidden bypass.
- [ ] Audit lưu decisionId, actor, tenant, action, resource, policy version và outcome.
- [ ] Write + audit/outbox có atomicity phù hợp; event collector idempotent.
- [ ] Negative tests so sánh REST/GraphQL/gRPC/worker/batch với cùng case.
- [ ] Test không side effect sau Deny, không chỉ assert HTTP status.
- [ ] Monitoring PDP/PEP latency, Deny/Indeterminate, version drift và audit backlog.
- [ ] CI/code review phát hiện side-effect sink mới chưa có guard.
- [ ] Có runbook sự cố PIP/PDP/audit unavailable và chính sách revoke rõ.

## Ghi nhớ

**Centralize enforcement nghĩa là tập trung hóa cách hiểu policy và đường thực thi nghiệp vụ để mọi hành động nhạy cảm đều qua authorization đáng tin, không có entry point bỏ qua.** Policy có thể quản lý tập trung, nhưng **PEP cần đặt tại các ranh giới bảo vệ tài nguyên**, từ API/domain service đến worker và data layer. Một gateway đã kiểm tra JWT không thay object-level, tenant-level, field-level và TOCTOU protections.

Mỗi request cần **subject – action – resource – context**, verified identity/tenant, scoped RBAC/ABAC, quyền trên object, **Permit hợp lệ và enforce được obligations** trước data release/side effect. Deny/NotApplicable/Indeterminate phải dẫn tới không thực thi. Giữ policy/attribute freshness, conditional write, audit/outbox và cross-entry-point tests. **Đừng hỏi chỉ “middleware đã được gắn chưa”; hãy chứng minh mọi đường truy cập thiếu Permit đều không thể làm lộ dữ liệu hoặc đổi trạng thái trái quyền.**
