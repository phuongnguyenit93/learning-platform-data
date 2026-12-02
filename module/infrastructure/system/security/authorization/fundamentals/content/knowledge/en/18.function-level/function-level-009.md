# Function mapping: ánh xạ chức năng sang hành động và quyền truy cập

Một hệ thống quản lý tài liệu có các chức năng: xem danh sách, đọc nội dung, sửa bản nháp, phê duyệt, xuất CSV và quản lý quyền chia sẻ. Giao diện có thể chỉ hiển thị nút “Phê duyệt” cho người có role `approver`, nhưng attacker vẫn có thể gọi trực tiếp `POST /documents/42/approve`. Nếu API chỉ kiểm đã đăng nhập mà không biết **chức năng đó đòi quyền gì**, quyền ở giao diện không có giá trị bảo vệ.

**Function mapping** trong phân quyền là việc thiết lập mối quan hệ được quản trị rõ ràng giữa **đường thực thi chức năng** (HTTP route, controller, use case, RPC method, GraphQL resolver, message handler, background job...) và **hành động nghiệp vụ/permission** mà chủ thể phải có. Ánh xạ tốt giúp Policy Enforcement Point (PEP) biết phải yêu cầu Policy Decision Point (PDP) đánh giá **action nào, trên resource nào, trong tenant và ngữ cảnh nào** trước khi có tác dụng phụ hoặc phát dữ liệu.

Bài thuộc chương **Function-level** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Người học vận dụng mô hình **subject – action – resource – context**, RBAC/ABAC, quyền cấp đối tượng và tenant, enforcement tại server, quản trị policy, audit và kiểm thử lỗ hổng **Broken Function Level Authorization (BFLA)**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **function mapping** và phân biệt function, endpoint, action, permission, role, resource, handler và policy.
- Lập danh mục mọi đường vào dẫn tới chức năng cần bảo vệ, không chỉ những nút có trên UI.
- Xây **ma trận Function → Action → Resource → Policy/Scope** và phát hiện mapping thiếu, mơ hồ hoặc quá rộng.
- Thiết kế mapping có quy tắc **default deny** khi function hoặc action chưa được khai báo, không mặc định chức năng mới là public.
- Phân biệt mapping **một function một action**, **nhiều endpoint một action**, **một endpoint nhiều action** và chức năng có nhiều side effect.
- Tích hợp mapping vào PEP ở server; tính tenant principal, load resource, kiểm RBAC/ABAC/ACL và xử lý PDP lỗi.
- Bảo vệ các đường REST, GraphQL, gRPC, WebSocket, queue consumer, cron, export và API quản trị quyền một cách nhất quán.
- Viết kiểm thử coverage, authorization contract, BFLA, BOLA/IDOR, cross-tenant, stale policy, role escalation và TOCTOU.

## 2. Phân biệt function, endpoint, action và permission

Một lỗi phổ biến là dùng các từ sau như thể chúng đồng nghĩa:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Function (chức năng nghiệp vụ)** | Khả năng hệ thống cung cấp | Phê duyệt chứng từ |
| **Entrypoint** | Nơi người dùng/hệ thống có thể kích hoạt chức năng | `POST /invoices/:id/approve` |
| **Handler / use case** | Mã thực thi nghiệp vụ | `approveInvoice()` |
| **Action** | Định danh thao tác để policy kiểm tra | `invoice:approve` |
| **Permission** | Khả năng thực hiện action được cấp theo mô hình quyền | `invoice:approve` trong role `approver` |
| **Role** | Nhóm permission gán cho principal | `finance_approver` |
| **Resource** | Đối tượng mà action tác động | Invoice `inv-A-42` thuộc tenant A |
| **Context** | Điều kiện lúc request | Invoice đang `PENDING`; có MFA phù hợp |
| **Decision** | Kết quả đánh giá theo policy | `PERMIT`, `DENY` hoặc trạng thái lỗi/không áp dụng |

Tên permission có thể trùng tên action (`invoice:approve`) nhưng về mô hình, **action là điều được yêu cầu**, còn **permission/grant là cơ sở được cấp quyền**. Chức năng có action phù hợp không đồng nghĩa user nào gọi cũng được Permit.

### Phạm vi của “function-level”

Function-level authorization hỏi: **chủ thể có được sử dụng loại chức năng này không?** Ví dụ `viewer` không được gọi chức năng cấp role. Sau đó, object-level authorization hỏi: **chức năng ấy có được áp dụng cho đúng object này không?**

```text
Function check:
  Subject có thể thực hiện document:update không?

Object/context check:
  Subject có thể update doc-A-42 không?
  doc-A-42 có thuộc cùng tenant?
  Subject có owner/ACL/project scope?
  doc-A-42 có ở trạng thái cho phép update?
```

**Hai kiểm tra phải đi cùng nhau** nếu policy yêu cầu. BFLA là lỗi thiếu kiểm tra quyền của *chức năng*; BOLA/IDOR là lỗi thiếu kiểm tra quyền trên *đối tượng cụ thể*. Một route có mapping đúng vẫn có thể bị BOLA nếu bỏ bước tải object và kiểm tenant/ACL.

## 3. Vì sao function mapping quan trọng?

Trong nhiều codebase, một chức năng tồn tại ở nhiều nơi:

```text
UI button "Export"
    -> REST POST /documents/export
    -> GraphQL exportDocuments mutation
    -> Admin report endpoint
    -> Queue message ExportDocumentsRequested
    -> Worker executeExport()
```

Nếu chỉ REST controller kiểm `document:export` nhưng GraphQL resolver gọi thẳng `executeExport()`, một đường vào thứ hai có thể vượt quyền. Nếu chỉ ẩn nút trên UI, mọi API vẫn có thể bị gọi trực tiếp. Nếu middleware cho qua toàn bộ `POST` vì “đã đăng nhập”, chức năng có rủi ro cao bị bỏ ngỏ.

Function mapping giúp:

1. **Nhất quán:** các entrypoint tương đương dùng action/policy tương đương.
2. **Phát hiện thiếu coverage:** chức năng mới chưa có mapping phải bị chặn hoặc thất bại khi kiểm thử.
3. **Quản trị:** biết thay đổi role/permission sẽ ảnh hưởng những thao tác nào.
4. **Audit:** log được `invoice:approve` thay vì chỉ “HTTP POST”.
5. **Least privilege:** tách `document:read` khỏi `document:export` và `role:assign`.
6. **Testability:** có thể sinh ma trận kiểm thử từ manifest, kiểm cả Permit/Deny.
7. **Defense in depth:** bảo vệ ở entrypoint và những điểm thực thi nhạy cảm.

Một mapping không đầy đủ hoặc chỉ tồn tại trong tài liệu mà không được enforcement **không tạo ra an ninh**.

## 4. Các bước xây inventory chức năng

Trước khi gắn action, phải biết **những điểm nào có thể gây side effect hoặc phát thông tin**:

| Nguồn | Ví dụ cần lập danh mục | Nguy cơ bỏ sót |
| --- | --- | --- |
| REST | `POST /roles/assign`, `GET /documents` | API cũ không có UI vẫn truy cập được |
| GraphQL | `approveInvoice` mutation, nested `documents` field | Root được kiểm nhưng nested resolver không |
| gRPC/RPC | `InvoiceService.Approve` | Tin mạng nội bộ mà bỏ authorization |
| WebSocket | Message `document.publish` | Chỉ kiểm lúc kết nối, không kiểm từng command |
| Message consumer | `ExportRequested` handler | Message giả/tái phát dùng quyền service rộng |
| Cron/scheduled job | `expireShareLinks`, `syncRoles` | Job chạy dưới quyền admin chung |
| Admin/maintenance | Bulk role assignment, import CSV | Đường nội bộ không có grantable scope |
| File/data access | Download, presigned URL, stream | API đọc được bảo vệ nhưng artifact public |
| Search/list/report | Query, autocomplete, count, export | Lộ dữ liệu qua metadata/tập dữ liệu |
| Webhook | Billing event, workflow callback | Nhận user/tenant giả từ payload |

Mỗi function nên ghi **owner kỹ thuật/nghiệp vụ**, danh sách entrypoint, action, resource type, tenant scope, mức nhạy cảm, kết quả tác động, policy version và kiểm thử bắt buộc. Không lấy “không thấy trên menu” làm lý do bỏ function khỏi inventory.

### Inventory tối thiểu

```text
functionId: document.approve
entrypoints:
  - POST /api/tenants/:tenantId/documents/:documentId/approve
  - Mutation.approveDocument
useCase: ApproveDocument
action: document:approve
resourceType: document
scope: tenant + specific object
additionalConstraints:
  - document.state == IN_REVIEW
  - reviewer != document.createdBy
  - required approval obligations
securityOwner: document-team
```

Đây là cấu trúc manifest **minh họa**, không phải chuẩn bắt buộc. Mọi entrypoint nêu trên phải được thực thi bằng chính sách, không chỉ khai báo.

## 5. Ma trận Function → Action → Resource → Policy

Một ma trận mapping cụ thể giúp review quyền:

| Function/handler | Entrypoint | Action | Resource | Ràng buộc |
| --- | --- | --- | --- | --- |
| `listDocuments` | `GET /documents` | `document:list` | Collection trong tenant | Phải lọc object có quyền, count/facet an toàn |
| `readDocument` | `GET /documents/:id` | `document:read` | Document cụ thể | Tenant + ACL/owner + classification |
| `updateDocument` | `PATCH /documents/:id` | `document:update` | Document cụ thể | Owner/editor grant + state `DRAFT` |
| `submitDocument` | `POST /documents/:id/submit` | `document:submit` | Document cụ thể | State transition hợp lệ |
| `approveDocument` | `POST /documents/:id/approve` | `document:approve` | Document cụ thể | Reviewer + SoD; không tự phê duyệt |
| `publishDocument` | `POST /documents/:id/publish` | `document:publish` | Document cụ thể | State `APPROVED`, publisher grant |
| `exportDocuments` | `POST /documents/export` | `document:export` | Collection/project | Row/field scoping, worker recheck |
| `shareDocument` | `POST /documents/:id/share` | `document:share` | Document + người nhận | Grantable scope, ACL, tenant |
| `inviteMember` | `POST /members/invite` | `member:invite` | Tenant + invitee | Actor có quyền quản trị membership |
| `assignRole` | `POST /roles/assign` | `role:assign` | Tenant principal + role | Grantable roles, SoD, approval |
| `publishPolicy` | `POST /policies/publish` | `policy:publish` | Policy set/version | Quyền PAP, review/rollout độc lập |

Tên endpoint và action chỉ là ví dụ. Điều quan trọng: **không suy action từ tên method, HTTP method hoặc tên role một cách tùy tiện**; dùng ý nghĩa nghiệp vụ đã được đội kỹ thuật và chủ sở hữu policy thống nhất.

### Những trường hợp cần ghi rõ

- Một function có nhiều action **tùy input** phải map nhánh nghiệp vụ, không dùng action dễ nhất.
- Một function tạo nhiều side effect phải kiểm đủ quyền hoặc tách transaction/workflow.
- Một function gọi một function khác không có nghĩa quyền ở điểm gọi tự động bao phủ mọi thao tác bên trong.
- Nếu một action có phạm vi rộng như `manage`, cần làm rõ nó bao gồm gì, tránh vô ý cấp xóa/export.

## 6. Luồng mapping từ request đến enforcement

```mermaid
flowchart TD
  A["REST / GraphQL / RPC / job / WebSocket"] --> B["Entry adapter + authentication"]
  B --> C["Chọn function ID và action theo manifest"]
  C --> D{"Mapping có tồn tại và hợp lệ?"}
  D -- "Không" --> X["Deny / chặn cấu hình sai"]
  D -- "Có" --> E["Resolve principal theo tenant yêu cầu"]
  E --> F["Load resource/target đáng tin"]
  F --> G["PEP hỏi PDP: subject, action, resource, context"]
  G --> H{"Permit hợp lệ + obligations thỏa?"}
  H -- "Không / lỗi" --> X
  H -- "Có" --> I["Kiểm tra state/version/tenant tại điểm thực thi"]
  I --> J["Thực thi use case / side effect"]
  J --> K["Audit + response đúng phạm vi"]
```

**Mapping xác định action cần kiểm**, không tự trả Permit. PEP phải dùng identity đã xác thực, principal đúng tenant, action đã định nghĩa, resource thuộc phạm vi và context còn hợp lệ. PDP có thể dùng RBAC/ABAC/ACL hoặc engine khác; PEP chịu trách nhiệm **không tiếp tục** nếu không nhận được Permit được xác minh.

Thứ tự load resource có thể khác tùy hệ thống. Ví dụ một URL chỉ có document ID cần truy vấn an toàn để xác định tenant; việc đọc metadata trước đánh giá quyền phải giảm thiểu rò rỉ và tuyệt đối không phát dữ liệu ngoài quyền.

## 7. Chức năng nghiệp vụ không phải HTTP method

`POST` không đồng nghĩa `create`; `GET` không đồng nghĩa public:

| Request | Mapping đúng về mặt ngữ nghĩa |
| --- | --- |
| `GET /documents/:id` | `document:read` |
| `GET /documents/:id/download` | `document:download` hoặc một policy đọc có định nghĩa tải rõ |
| `POST /documents/:id/approve` | `document:approve` |
| `POST /documents/:id/publish` | `document:publish` |
| `POST /documents/export` | `document:export` |
| `POST /members/:id/disable` | `member:disable` |
| `POST /roles/:id/assign` | `role:assign` |
| `DELETE /documents/:id` | `document:delete` |

Nếu middleware cấu hình `all GET => read, all POST => write`, action `publish`, `approve`, `share` và `export` có thể bị kiểm sai mức đặc quyền. Bản thân route có thể được thay đổi mà **ngữ nghĩa action vẫn như cũ**.

### Một action, nhiều endpoint

Cùng khả năng đọc tài liệu có thể xuất hiện ở:

```text
REST: GET /documents/:id
GraphQL: document(id: ...)
gRPC: DocumentService.GetDocument
Internal facade: getDocumentDetails()
```

Nếu tất cả đều thực sự trả cùng loại nội dung dưới cùng policy, chúng có thể map về `document:read`. Tuy nhiên, GraphQL có thể yêu cầu thêm field-level action cho dữ liệu nhạy cảm; endpoint tải bản gốc có thể cần `document:download` riêng.

## 8. Một endpoint có nhiều action tùy nhánh

Ví dụ API chung:

```http
POST /api/documents/doc-42/commands
Content-Type: application/json

{"command": "publish"}
```

Không an toàn nếu middleware kiểm `document:update` cho cả endpoint, sau đó handler gọi `publish()` hoặc `delete()` tùy chuỗi client gửi.

### Map lệnh bằng allowlist

```ts
const COMMAND_ACTIONS = {
  submit: "document:submit",
  approve: "document:approve",
  publish: "document:publish",
  archive: "document:archive"
} as const;

type DocumentCommand = keyof typeof COMMAND_ACTIONS;

function parseCommand(value: unknown): DocumentCommand {
  if (typeof value !== "string" ||
      !Object.prototype.hasOwnProperty.call(COMMAND_ACTIONS, value)) {
    throw new BadRequestError("Unsupported document command");
  }
  return value as DocumentCommand;
}

function actionForCommand(command: DocumentCommand) {
  return COMMAND_ACTIONS[command];
}
```

Client chọn **lệnh muốn thực hiện**, nhưng server quyết định action tương ứng bằng map đã review. Client không được tự gửi `requiredPermission="document:read"` để khiến một lệnh `publish` bị kiểm nhầm thành đọc.

### Thêm lệnh mới phải bổ sung policy

Nếu developer thêm `restore` vào switch mà quên bổ sung `document:restore` và kiểm quyền, CI nên phát hiện. Trong runtime, **unknown function/command phải bị từ chối**, không rơi về `document:read` hoặc `authenticated_user`. Không nên viết:

```ts
// SAI: function mới tự được gán action nhẹ nhất.
const action = COMMAND_ACTIONS[command] ?? "document:read";
```

## 9. Một function chứa nhiều side effect

Function `approveAndPublish()` có thể:

1. Phê duyệt một document.
2. Chuyển state sang `PUBLISHED`.
3. Gửi thông báo cho toàn tenant.
4. Tạo link public hoặc export artifact.

Nếu caller chỉ có `document:approve`, điều đó **không tự cấp `document:publish`, `document:share` hoặc `document:export`**. Cần chọn một trong các thiết kế có chủ ý:

- **Tách function:** `approve` rồi `publish`, từng bước có PEP/policy và state machine riêng.
- **Composite business action:** `document:approve_and_publish` với policy quy định rõ tất cả side effect, phạm vi, obligations và reviewer.
- **Kiểm từng action cần thiết:** thực thi trong transaction/workflow đảm bảo tất cả điều kiện bắt buộc thỏa trước khi tạo side effect không thể hoàn tác.

Không chỉ kiểm action đầu tiên rồi thực hiện side effect nhạy cảm thứ hai vì “đã ở trong cùng function”.

### Cảnh báo về transaction

Nếu function tạo nhiều side effect ở DB và hệ thống ngoài, transaction DB đơn lẻ không đảm bảo atomicity xuyên queue, email, object storage. Có thể dùng transactional outbox, workflow idempotent và bước verify/compensation khi phù hợp. **Không phát signed URL hoặc file trước khi quyền tương ứng được xác minh.**

## 10. Mapping manifest và mặc định từ chối

Một cách quản trị là định nghĩa manifest dùng chung cho route registration, audit và kiểm thử. Mỗi entrypoint cần thuộc một trong hai nhóm:

1. **Protected:** có action, resource resolver, policy scope rõ ràng.
2. **Explicit public:** được duyệt là public theo mục đích, có giới hạn riêng (rate limit, exposure) và không nhầm với “chưa cấu hình”.

Không có nhóm thứ ba “chưa biết thì cho qua”.

### Manifest TypeScript minh họa

```ts
type ProtectedRoute = {
  kind: "protected";
  routeId: string;
  method: "GET" | "POST" | "PATCH" | "DELETE";
  path: string;
  action: string;
  resourceType: string;
  resourceResolver: string;
  ownerTeam: string;
};

type PublicRoute = {
  kind: "public";
  routeId: string;
  method: "GET" | "POST";
  path: string;
  publicReason: string;
  ownerTeam: string;
};

type RouteDefinition = ProtectedRoute | PublicRoute;

const routes = [
  {
    kind: "protected",
    routeId: "documents.get",
    method: "GET",
    path: "/tenants/:tenantId/documents/:documentId",
    action: "document:read",
    resourceType: "document",
    resourceResolver: "loadDocumentForTenant",
    ownerTeam: "documents"
  },
  {
    kind: "protected",
    routeId: "documents.publish",
    method: "POST",
    path: "/tenants/:tenantId/documents/:documentId/publish",
    action: "document:publish",
    resourceType: "document",
    resourceResolver: "loadDocumentForTenant",
    ownerTeam: "documents"
  },
  {
    kind: "public",
    routeId: "health.liveness",
    method: "GET",
    path: "/health/live",
    publicReason: "No private metadata; operational probe",
    ownerTeam: "platform"
  }
] satisfies readonly RouteDefinition[];
```

**Ví dụ chưa có framework router thật**: application phải đăng ký đúng các route tương ứng, kiểm biến route params, bảo đảm không có handler được dựng ngoài manifest. Một manifest chỉ là dữ liệu; nếu không gắn với enforcement và coverage test, nó có thể bị lệch khỏi runtime.

### Mẫu kiểm tra khi khởi động

```ts
function assertRouteCoverage(
  registered: readonly { method: string; path: string }[],
  declared: readonly RouteDefinition[]
) {
  const keys = (method: string, path: string) => method + " " + path;
  const declarations = new Set<string>();
  for (const def of declared) {
    const key = keys(def.method, def.path);
    if (declarations.has(key)) throw new Error("Duplicate route: " + key);
    declarations.add(key);
    if (def.kind === "protected" &&
        (!def.action || !def.resourceResolver)) {
      throw new Error("Incomplete protected route: " + key);
    }
  }
  for (const route of registered) {
    if (!declarations.has(keys(route.method, route.path))) {
      throw new Error("Unmapped route: " + route.method + " " + route.path);
    }
  }
}
```

Đoạn này chỉ kiểm **coverage cơ bản**. Production cần chuẩn hóa path template, method HEAD/OPTIONS, version và prefix router, wildcard, route precedence, plugin routes, dynamic feature flags, danh sách handler ngoài HTTP và logic kiểm public route được phê duyệt.

## 11. Mapping tại controller hay service layer?

Đặt PEP ở **controller** giúp mỗi entrypoint rõ action. Nhưng một use case có thể được gọi từ controller khác, queue consumer hoặc test harness. Nếu chỉ controller kiểm quyền, đường khác gọi thẳng business service sẽ thành bypass.

### Hai lớp phòng vệ bổ sung

- **Entry PEP:** route/method/resolver được map đúng action, xác thực actor, tenant, loại resource và trả lỗi an toàn.
- **Use-case/domain PEP:** trước một thao tác nhạy cảm, đảm bảo caller truyền `AuthorizedContext` hoặc gọi authorization service với action/object cụ thể; đặc biệt khi cùng use case có nhiều caller.

Hai lớp không có nghĩa kiểm lặp mọi field vô hạn: chúng nên chia trách nhiệm rõ ràng, không sử dụng hai policy mâu thuẫn. Ví dụ entrypoint chặn caller không được gọi chức năng `role:assign`, còn domain service kiểm **role target nào actor được phép cấp** và chống self-grant.

### Trust boundary của internal API

Một service nội bộ không nên tự hiểu “request đến từ backend” nghĩa là đã được ủy quyền. Service-to-service cần xác minh workload identity, audience, tenant scope và nếu đang hành động thay user thì kiểm delegation/initiator. Không lấy `X-User-Id` hoặc `X-Role` từ caller không đáng tin.

## 12. TypeScript: PEP wrapper map function sang action

Ví dụ framework-agnostic gần pseudocode, thể hiện sự phân tách **mapping → principal → resource → decision → handler**:

```ts
type FunctionSpec = {
  id: string;
  action: string;
  resourceType: "document" | "role_assignment";
};

type AuthzInput = {
  subject: {
    actorId: string;
    tenantPrincipalId: string;
    tenantId: string;
  };
  action: string;
  resource: {
    type: string;
    id: string;
    tenantId: string;
    state?: string;
    ownerPrincipalId?: string;
    version?: number;
  };
  context: {
    functionId: string;
    requestId: string;
  };
};

async function enforceFunction(
  req: Request,
  spec: FunctionSpec,
  loadResource: (
    tenantId: string,
    req: Request
  ) => Promise<{
    id: string;
    tenantId: string;
    state?: string;
    ownerPrincipalId?: string;
    version?: number;
  } | null>
) {
  if (!actionCatalog.isKnown(spec.action)) {
    throw new ConfigurationError("Unknown action: " + spec.action);
  }

  const actor = await authentication.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const principal = await tenantPrincipals.findActive({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  const resource = await loadResource(tenantId, req);
  if (!resource) throw new NotFoundError();
  if (resource.tenantId !== tenantId) {
    throw new ForbiddenError(); // Không lộ dữ liệu resource ngoài tenant.
  }

  const input: AuthzInput = {
    subject: {
      actorId: actor.id,
      tenantPrincipalId: principal.id,
      tenantId
    },
    action: spec.action,
    resource: {
      type: spec.resourceType,
      id: resource.id,
      tenantId: resource.tenantId,
      state: resource.state,
      ownerPrincipalId: resource.ownerPrincipalId,
      version: resource.version
    },
    context: {
      functionId: spec.id,
      requestId: req.id
    }
  };

  let raw: unknown;
  try {
    raw = await pdp.evaluate(input);
  } catch (error) {
    await audit.authorizationDependencyFailed({
      requestId: req.id, functionId: spec.id, tenantId
    });
    throw new ServiceUnavailableError("AUTHORIZATION_UNAVAILABLE");
  }

  const decision = parseValidatedDecision(raw);
  if (decision.kind !== "PERMIT") throw new ForbiddenError();
  const obligations = validateSupportedObligations(decision.obligations);

  return {
    actor,
    principal,
    tenantId,
    resource,
    requiredAction: spec.action,
    obligations
  };
}
```

Các interface và repository trong ví dụ là **hợp đồng minh họa**, không phải API có sẵn. `parseValidatedDecision` phải hiểu đúng schema của PDP đang dùng. Ví dụ nếu dùng AuthZEN Authorization API 1.0, quyết định cơ bản thường là Boolean `decision` trong response; không truyền tùy ý enum `kind` từ client.

### Dùng wrapper ở handler

```ts
async function publishDocument(req: Request, res: Response) {
  const ctx = await enforceFunction(
    req,
    {
      id: "documents.publish",
      action: "document:publish",
      resourceType: "document"
    },
    async (tenantId, request) => {
      return documents.findOne({
        tenantId,
        documentId: parseDocumentId(request.params.documentId)
      });
    }
  );

  // Các nghĩa vụ bắt buộc phải được xử lý theo hợp đồng,
  // ví dụ MFA/audit/approval không được bỏ qua.
  await obligations.prepare(ctx.obligations);

  const updated = await documents.publishIfCurrent({
    tenantId: ctx.tenantId,
    documentId: ctx.resource.id,
    expectedVersion: ctx.resource.version,
    expectedState: "APPROVED",
    // Check owner/ACL/membership hiện hành nếu policy phụ thuộc.
    principalId: ctx.principal.id
  });
  if (!updated) throw new ConflictError();

  // Nếu audit là obligation bắt buộc, dùng transaction/outbox
  // thay vì commit rồi best-effort log.
  await obligations.complete(ctx.obligations, updated);
  return res.status(200).json({ id: updated.id, state: updated.state });
}
```

Điểm cốt lõi: mapping đảm bảo handler dùng `document:publish` chứ không lẫn `document:update`; tuy vậy **state, owner, tenant, ACL và version ở lúc commit** vẫn phải được bảo vệ. Với hệ thống nhiều nguồn quyền, `publishIfCurrent` cần transaction/conditional check hoặc re-evaluation thích hợp để tránh TOCTOU. Ví dụ không tạo một security proof hoàn chỉnh chỉ bằng `expectedVersion`.

## 13. Bản đồ đối tượng (resource mapping)

Function mapping đúng action nhưng **sai resource** vẫn không đủ an toàn.

Ví dụ request:

```http
POST /tenants/tenant-A/documents/doc-B-9/publish
```

Nếu PEP hỏi PDP với resource `{tenantId:"tenant-A", id:"doc-B-9"}` lấy hoàn toàn từ URL, PDP có thể đánh giá object giả không thuộc database. Server cần **tải object từ nguồn có thẩm quyền** bằng tenant + ID (hoặc canonical ID rồi kiểm ownership/tenant) trước khi xây resource context.

### Bảng nguồn resource

| Function | Resource phải resolve từ đâu? | Vì sao? |
| --- | --- | --- |
| `document:read` | Database tài liệu trong tenant | Xác định đúng object, owner, classification |
| `document:publish` | Bản ghi tài liệu và workflow state | Kiểm `APPROVED` và object permission |
| `role:assign` | Target tenant principal và target role | Ngăn role khác tenant/tự nâng quyền |
| `invoice:approve` | Invoice và người tạo/approval state | Bảo vệ SoD |
| `document:export` | Project/collection scope và tập hàng đã lọc | Không xuất object/field trái quyền |
| `share_link:create` | Document, share recipient và policy | Không tạo link cho object ngoài quyền |

Không cho client tự định nghĩa `resource.ownerId`, `resource.state`, `targetRoleIsGrantable` để vượt policy. Với tính năng có resource chưa tồn tại như `create`, policy thường đánh giá **parent container/tenant/project**, action tạo, các thuộc tính đề xuất được validate và hạn mức; không thể dùng object ID chưa tạo như bằng chứng đã có quyền.

## 14. Function mapping và RBAC/ABAC

Mapping chỉ định action, còn policy quyết định:

```text
Function: publishDocument()
Action: document:publish

Subject:
  tenantPrincipal = tp-A-17
  roles = [publisher]

Resource:
  doc-A-42, tenant A, project A1
  owner = tp-A-24, state = APPROVED

Context:
  membership active
  required approval evidence present

PERMIT khi:
  role/grant cấp document:publish trong A;
  object nằm trong scope được cấp;
  state và approval đúng;
  không có applicable deny hoặc obligation chưa thực thi.
```

**RBAC:** role `publisher` chứa permission `document:publish`. **ABAC:** trạng thái `APPROVED`, classification/visibility, clearance, risk score hoặc ngữ cảnh nghiệp vụ. **Object-level:** project membership, ACL, owner/relationship. **Tenant-level:** user và resource thuộc cùng tenant, trừ workflow cross-tenant được phép có kiểm soát.

### Không mã hóa toàn bộ policy vào mapping

Một mapping `approveDocument → document:approve` nên ổn định dù role của người duyệt thay đổi theo tổ chức. Nếu mapping chỉ là `if(role=="manager")` trong mỗi controller, business owner sẽ khó quản lý quyền và dễ lệch giữa các endpoint. Đưa logic role/attribute vào policy có version và ownership rõ ràng, còn mapping giữ **ngữ nghĩa chức năng**.

## 15. Function mapping cho danh sách, tìm kiếm và export

Một function `listDocuments()` có thể kiểm `document:list` tại route; nhưng tập document trả về còn cần **object collection filtering**:

```text
GET /documents
   -> action document:list
   -> principal có quyền list trong tenant
   -> query chỉ lấy object discoverable/readable theo policy
   -> ORDER BY / LIMIT trên authorized set
   -> chỉ serialize các field được phép
```

Những sai lầm:

- Kiểm `document:list` một lần rồi `SELECT * FROM documents WHERE tenant_id=?`.
- Dùng `COUNT(*)` của toàn tenant dù item đã lọc theo ACL.
- Lọc quyền sau `LIMIT` làm phân trang thiếu item và lộ thống kê.
- Cho `document:read` mặc nhiên xuất CSV toàn bộ tenant.

### Action cho export

`document:export` có thể khác `document:list` và `document:download`. Function mapping phải bảo vệ:

1. API **tạo job export**.
2. Worker **thực hiện export** với service principal và initiator scope.
3. Query **chọn object/field được phép** trong tenant.
4. Endpoint hoặc signed URL **tải artifact** có authentication/authorization và TTL.

Một job đã được queue **không phải giấy phép vô hạn**; khi quyền bị thu hồi trước khi thực thi, worker cần recheck theo chính sách revocation.

## 16. Function mapping cho GraphQL

GraphQL không nhất thiết có một HTTP route cho mỗi chức năng. Phần lớn request dùng `POST /graphql`, nên map tất cả vào `graphql:access` là quá rộng.

Ví dụ:

```graphql
mutation {
  approveInvoice(id: "inv-A-42") {
    id
    status
  }
}
```

Mapping đúng nên ở resolver/use case:

```text
Mutation.approveInvoice -> invoice:approve
Query.document(id)       -> document:read
Query.documents          -> document:list + object filtering
Document.owner.email     -> owner:read_contact (khi field nhạy cảm)
Mutation.assignRole      -> role:assign
```

### Nested resolvers

```graphql
query {
  projects {
    documents {
      id
      title
      owner { email }
    }
  }
}
```

Đã cho `project:list` không đồng nghĩa tự cho `document:list` hoặc quyền xem `owner.email`. Các collection/field nhạy cảm cần PEP ở đúng resolver hoặc data access layer, không chỉ root. DataLoader/cache scoped theo request/tenant/principal; không dùng cache toàn cục theo document ID nếu ID có thể trùng và quyền khác nhau.

### GraphQL aliases và batching

Một request có thể gửi nhiều field/mutation với aliases. Không kiểm duy nhất “operation type=mutation” rồi cho tất cả. Mỗi field/use case được gọi phải có mapping và enforcement, kể cả khi client đổi alias hoặc ghép nhiều operation hợp lệ trong một request.

## 17. Function mapping cho gRPC, WebSocket và message

### gRPC

```text
DocumentService/GetDocument       -> document:read
DocumentService/PublishDocument   -> document:publish
RoleService/AssignRole            -> role:assign
```

Interceptor có thể tra service/method và áp action mapping. Nhưng object target và field quyền vẫn cần được kiểm ở service layer. Service identity qua mTLS hoặc token phải được xác thực; internal RPC không tự có `admin`.

### WebSocket

Authentication khi mở socket **không đủ** để cấp quyền mọi message:

```json
{
  "event": "document.publish",
  "tenantId": "tenant-A",
  "documentId": "doc-A-42"
}
```

Message dispatcher map `document.publish` → `document:publish`. Mỗi command phải kiểm principal, tenant, object và trạng thái quyền còn hiệu lực. Nếu role bị thu hồi trong khi socket vẫn mở, hệ thống cần cơ chế re-evaluation hoặc invalidation để không dùng quyền từ lúc connect mãi mãi.

### Message consumer và queue

Một worker nhận `DocumentPublishRequested` không được mặc nhiên coi message là lệnh đủ thẩm quyền. Cần xác thực nguồn/producer theo trust boundary, bảo vệ queue và message integrity, tra task có nguồn gốc đáng tin, kiểm idempotency/expiry và phân biệt:

- **Executor actor:** service principal của worker.
- **Initiator:** user hoặc service đã yêu cầu chức năng.
- **Effective authorization:** quyền, delegation và scope được phép tại thời điểm thực thi.

Nếu worker dùng service credential có quyền toàn tenant để thực hiện một task của viewer, đó có thể là lỗi **confused deputy**. Function mapping phải bao gồm **action của worker** và cách kiểm scope của initiator.

## 18. Action quản trị: nơi function mapping dễ bị khai thác

Các chức năng cấp quyền phải được map riêng:

| Function | Action | Kiểm tra bắt buộc ngoài action |
| --- | --- | --- |
| `inviteMember` | `member:invite` | Tenant, người nhận, quota/approval |
| `removeMember` | `member:remove` | Target, SoD, quyền không làm mất owner cuối |
| `assignRole` | `role:assign` | Target tenant, role grantable, self-grant |
| `revokeRole` | `role:revoke` | Actor, target, role, phạm vi |
| `editRoleDefinition` | `role:edit_definition` | Permission mới ảnh hưởng mọi member role |
| `grantObjectAccess` | `permission:grant` | Chỉ object và permission được cấp quyền chia sẻ |
| `publishPolicy` | `policy:publish` | PAP permission, version, approval, rollback |
| `impersonateUser` | `identity:impersonate` | Approval, actor/effective subject, TTL, audit |

Một quản trị viên tenant có thể được `member:invite` nhưng không có `role:assign`. Một người được `role:assign_limited` cũng không được gán mọi role: **target role** là một phần của resource/context trong phép kiểm, cần giới hạn **grantable roles**.

### Tự nâng quyền (self-escalation)

```http
POST /tenants/A/role-assignments
Content-Type: application/json

{"targetPrincipalId":"me","roleCode":"system_admin"}
```

Nếu mapping route là `member:update` hoặc chỉ kiểm “đã đăng nhập”, user có thể gán quyền cao cho chính mình. Mapping đúng `role:assign` là cần thiết **nhưng chưa đủ**: policy phải chặn role ngoài grantable scope, tự phê duyệt nếu cấm và thay đổi sai tenant.

## 19. SQL/policy catalog phục vụ truy vết mapping

Ngoài code manifest, hệ thống có thể quản lý action catalog và bảng registry để audit thay đổi:

```sql
CREATE TABLE action_catalog (
    action_code TEXT PRIMARY KEY,
    resource_type TEXT NOT NULL,
    description TEXT NOT NULL,
    risk_level TEXT NOT NULL CHECK
      (risk_level IN ('LOW', 'MEDIUM', 'HIGH')),
    status TEXT NOT NULL CHECK
      (status IN ('ACTIVE', 'DEPRECATED'))
);

CREATE TABLE function_registry (
    function_id TEXT PRIMARY KEY,
    entrypoint_type TEXT NOT NULL,
    entrypoint_name TEXT NOT NULL,
    required_action TEXT NOT NULL REFERENCES action_catalog(action_code),
    resource_type TEXT NOT NULL,
    owner_team TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'DISABLED')),
    UNIQUE (entrypoint_type, entrypoint_name)
);

CREATE TABLE function_mapping_audit (
    id UUID PRIMARY KEY,
    function_id TEXT NOT NULL,
    old_action TEXT,
    new_action TEXT NOT NULL,
    change_reason TEXT NOT NULL,
    changed_by TEXT NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Đây là mô hình **giáo dục**, không bắt buộc mọi ứng dụng lưu mapping trong DB. Với dynamic command mapping, một entrypoint có thể có nhiều action tùy nhánh; bảng `function_registry` một action/entrypoint sẽ cần tách bảng `function_action_rules` hoặc function ID chi tiết cho từng command. **Schema ở đây phù hợp trường hợp một function một action**, không được dùng để gộp tất cả nhánh thành quyền nhẹ nhất.

Một registry có lợi cho review tác động:

- Thêm action `document:archive`: endpoint/worker nào yêu cầu?
- Đổi `role:assign` thành `role:assign_privileged`: những handler nào phải đổi?
- Vô hiệu hóa permission: chức năng nào trở thành không dùng được?
- Công bố action mới: đã có policy/RBAC mapping/kiểm thử tương ứng chưa?

Nếu source of truth là code, DB registry nên được đồng bộ bằng pipeline có kiểm soát, không trở thành nguồn thứ hai mâu thuẫn.

## 20. Quản lý vòng đời mapping và quyền sở hữu

Một mapping sống cùng tính năng:

```mermaid
flowchart LR
  A["Đề xuất chức năng"] --> B["Định nghĩa action/resource/scope"]
  B --> C["Security & business review"]
  C --> D["Cập nhật manifest + policy + role mapping"]
  D --> E["Triển khai handler với PEP"]
  E --> F["Coverage & negative authorization tests"]
  F --> G["Audit + monitor production"]
  G --> H["Review/change/deprecate mapping"]
  H --> C
```

### Checklist khi thêm một function mới

1. Liệt kê mọi entrypoint kể cả batch, GraphQL, worker và admin.
2. Xác định action nghiệp vụ và mức rủi ro; tránh tái dùng action quá rộng.
3. Định nghĩa resource type, tenant và cách resolve ID/owner/state.
4. Kiểm quyền cơ sở RBAC và object/ABAC/context.
5. Quy định response cho thiếu quyền, policy no-match và lỗi PDP/PIP.
6. Định nghĩa obligations, approval, audit và retention nếu cần.
7. Đăng ký mapping vào manifest/catalog có owner.
8. Viết negative tests và coverage tests trước rollout.
9. Kiểm đường hỗ trợ legacy và worker không bypass.
10. Khi đổi action, phân tích tác động tới role, grants, policy và user hiện hành.

### Thay mapping có thể gây tăng đặc quyền

Đổi `document:export` thành `document:read` trên export endpoint không phải một chỉnh sửa tên vô hại: mọi user có quyền read có thể được phép xuất hàng loạt. Hệ thống nên có review diff ở PR và kiểm thử các invariant, không chấp nhận mapping xuống quyền yếu hơn mà không có phê duyệt nghiệp vụ và bảo mật.

## 21. Contract tests và CI để chống route bỏ sót

Một bộ test nên kiểm:

- Tất cả entrypoint được đăng ký đều có mapping **protected** hoặc **explicit public** được duyệt.
- Mọi action trong manifest tồn tại trong catalog; action đã deprecated không được dùng cho function mới.
- Một route/command không có hai mapping mâu thuẫn.
- Function có side effect nhạy cảm không bị map sang action `read/list`.
- Route khác dẫn đến cùng use case có cùng security contract khi ngữ nghĩa tương đương.
- Test với principal **không quyền**, **sai tenant** và **quyền trên object khác**.
- Test cho hành vi **PDP lỗi/timeout**, **missing attribute** và **policy no-match**.
- CI phát hiện endpoint mới không có test hoặc metadata authorization.

### Pseudocode kiểm tra coverage

```ts
for (const handler of runtimeEntryPoints.enumerate()) {
  const mapping = functionManifest.find(handler.identity);
  assert(mapping !== undefined, "Unmapped handler: " + handler.identity);

  if (mapping.kind === "public") {
    assert(publicRouteReview.hasApproval(mapping.routeId));
  } else {
    assert(actionCatalog.hasActive(mapping.action));
    assert(resourceResolvers.has(mapping.resourceResolver));
    assert(authorizationTests.hasNegativeCase(mapping.routeId));
  }
}
```

Không có API `runtimeEntryPoints.enumerate()` chung cho mọi framework; cần adapter riêng cho framework router, GraphQL schema, gRPC descriptors, WebSocket dispatch table và message consumers. Một số handler động không thể enumerate tĩnh, khi đó phải kết hợp kiểm thử tích hợp/routing và runtime deny mặc định.

### Test thay đổi action giữa hai bản phát hành

Một “mapping diff gate” có thể phát hiện:

```text
documents.export:
  oldAction: document:export
  newAction: document:read

Result: HIGH-RISK MAPPING CHANGE
Required: owner/security approval + negative test export-as-viewer
```

Tác động lên quyền thực tế có thể rất lớn dù chỉ đổi một chuỗi; xem mapping như **một phần của security policy** cần review.

## 22. Kiểm thử BFLA và BOLA cùng lúc

Khác biệt:

| Lỗi | Ví dụ | Test đúng trọng tâm |
| --- | --- | --- |
| **BFLA** | Viewer trực tiếp gọi API `role:assign` | Viewer bị từ chối, không có assignment |
| **BOLA/IDOR** | Editor update document private của người khác | Có action nhưng resource không thuộc quyền vẫn bị chặn |
| **Cross-tenant** | Editor A dùng quyền update trên object B | Không dùng quyền tenant A ở B |
| **Mass assignment** | User có update tự gửi `role=admin` hoặc `ownerId` | Server không sửa field vượt quyền |
| **Confused deputy** | Worker có service privilege xuất dữ liệu thay viewer | Worker kiểm scope/initiator, không vượt quyền |
| **Policy bypass** | GraphQL mutation gọi use case không qua PEP | Cùng policy như REST |

Một ca test thành công về function permission không chứng minh mọi object đã an toàn; và một endpoint đọc object an toàn không chứng minh các function cấp quyền/administration đã được bảo vệ.

### Ví dụ negative test (pseudocode)

```ts
it("viewer cannot invoke role:assign", async () => {
  const before = await db.roleAssignments.count({ tenantId: "A" });

  const response = await api.as("viewer-A").post(
    "/api/tenants/A/roles/assign",
    { targetPrincipalId: "tp-A-17", roleCode: "admin" }
  );

  expect(response.status).toBe(403);
  const after = await db.roleAssignments.count({ tenantId: "A" });
  expect(after).toBe(before); // Không có side effect.
});

it("editor cannot publish other tenant's document", async () => {
  const previous = await db.documents.version("tenant-B", "doc-B-9");
  const response = await api.as("editor-A").post(
    "/api/tenants/A/documents/doc-B-9/publish"
  );
  expect([403, 404]).toContain(response.status);
  expect(await db.documents.version("tenant-B", "doc-B-9"))
    .toBe(previous);
});
```

`api.as` và `db.documents.version` là helper giả lập. Điều quan trọng là **assert trạng thái backend và không lộ dữ liệu**, không chỉ kiểm HTTP status.

## 23. Ma trận kiểm thử Function mapping

Giả định:

- Tenant A có Lan `editor`, Minh `viewer`, Hoa `approver`, An `tenant_admin_limited`.
- Tenant B có user, role và document tách biệt.
- Document `doc-A-1` do Lan tạo, state `DRAFT`; `doc-A-2` là private của Minh; `doc-B-1` thuộc B.
- Một hệ thống có REST, GraphQL, WebSocket, queue worker và export.
- PDP giả lập `PERMIT`, `DENY`, no-match, timeout, response sai.

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1. REST read hợp lệ | Viewer đọc document được cấp ACL | Mapping `document:read` và policy cho phép |
| 2. REST publish sai chức năng | Editor gọi publish chỉ có update | DENY, state không đổi |
| 3. Mapping route thiếu | Thêm route `/bulk-publish` chưa khai báo | CI/startup fail hoặc runtime default deny |
| 4. Mapping action không tồn tại | Route dùng `document:super_action` | Fail closed, cảnh báo cấu hình |
| 5. Mapping duplicate | Hai registry entries khác action cùng route | Fail validation |
| 6. Public route explicit | Health liveness được duyệt public | Không yêu cầu role nhưng không lộ private data |
| 7. Public route giả | Endpoint đổi mật khẩu bị khai public | Review/test chặn sai cấu hình |
| 8. HTTP POST nhập nhằng | Submit và approve đều POST | Kiểm action riêng |
| 9. Client giả action | Body gửi `requiredAction=read` khi publish | Server dùng action mapping, không đọc từ body |
| 10. Unknown command | Body gửi `command=delete_all` | Không fallback sang action ít quyền |
| 11. Nested branch | Command approve gọi publish bên trong | Không publish khi thiếu quyền/contract |
| 12. Một action nhiều entrypoints | REST và GraphQL đọc cùng tài liệu | Cùng chính sách object-level phù hợp |
| 13. GraphQL mutation | Viewer gọi `approveInvoice` mutation | DENY dù `POST /graphql` được phép |
| 14. GraphQL nested field | List project rồi đọc owner.email | Field riêng bị redaction/deny |
| 15. GraphQL alias | Đổi alias/tạo nhiều mutation | Từng use case vẫn được kiểm |
| 16. gRPC method | Viewer gọi `RoleService.AssignRole` | DENY theo `role:assign` |
| 17. WebSocket command | Socket kết nối trước khi role bị revoke | Command mới bị re-evaluate/deny |
| 18. Queue giả | Message thiếu nguồn tin cậy | Không được coi là authorized task |
| 19. Worker confused deputy | Export worker có quyền rộng, initiator viewer | Không tạo file ngoài quyền viewer |
| 20. Export job chạy trễ | Role bị thu hồi sau khi enqueue | Worker kiểm lại theo policy |
| 21. Signed URL | Viewer đoán URL export của admin | Không tải được artifact |
| 22. Tenant role | Lan editor A, viewer B, update B | DENY, không dùng role A |
| 23. Object-level | Lan edit private doc của Minh | DENY dù có `document:update` |
| 24. Owner/state TOCTOU | Document đổi state sau PDP Permit | Conditional update abort/recheck |
| 25. Role assign hạn chế | An cấp role viewer cho member A | Permit khi grantable và approval hợp lệ |
| 26. Self privilege escalation | An tự cấp system_admin | DENY |
| 27. Cross-tenant role grant | Admin A gán role user B | DENY, không tiết lộ metadata B |
| 28. Service-to-service | Internal RPC gửi `X-User-Id=admin` giả | Không tin header, xác thực service/delegation |
| 29. PDP DENY | Function có role nhưng policy object deny | Không side effect |
| 30. PDP no-match | Action mới chưa có rule | Deny by default |
| 31. PDP timeout | Authorization service không phản hồi | Lỗi hạ tầng, không Permit |
| 32. Malformed PDP response | Missing/wrong decision field | Không thực thi |
| 33. List route | Có `document:list` nhưng item private | Query collection lọc object trước phân trang |
| 34. Count/facet leak | List đúng item nhưng count toàn tenant | Không lộ count/facet trái quyền |
| 35. Bulk operation | Một batch gồm object được và không được phép | Không side effect trái quyền |
| 36. Field mass assignment | User update title kèm `ownerId` | Không đổi owner trái quyền |
| 37. Cache mapping cũ | Route mới đổi action nhưng cache còn permit cũ | Không dùng cached authorization sai version |
| 38. Deploy policy lệch version | Function action mới, PDP cũ | Deny và cảnh báo, không cấp mặc định |
| 39. Audit | Function allowed/denied/error | Log functionId/action/tenant/resource/actor/outcome |
| 40. Mapping coverage report | Liệt kê route, jobs và mutations | Phát hiện entrypoint thiếu/không có negative test |

### Các bất biến nên kiểm bằng property-based tests

```text
Invariant A:
  ProtectedFunction không có mapping hợp lệ
  => ProtectedSideEffects == 0.

Invariant B:
  Caller thiếu permission cho mappedAction
  => không thực hiện function, dù đã authentication.

Invariant C:
  Function mapping đúng action nhưng resource/tenant trái quyền
  => không được Permit.

Invariant D:
  Một use case xuất dữ liệu qua REST/GraphQL/worker
  => không đường nào bypass policy hành động và object scope.

Invariant E:
  PDP timeout/malformed/no-match
  => không có protected data release hoặc write.

Invariant F:
  Mapping đổi từ action mạnh sang action yếu
  => phải có review tác động, negative tests và policy rollout.
```

## 24. Audit và quan sát coverage

Log authorization nên chứa **function ID và action code có ngữ nghĩa**, thay vì chỉ HTTP method:

```json
{
  "eventType": "function_authorization_evaluated",
  "requestId": "req-42c",
  "entrypoint": "REST",
  "functionId": "documents.publish",
  "mappedAction": "document:publish",
  "tenantId": "tenant-A",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "resourceType": "document",
  "resourceId": "doc-A-42",
  "policyVersion": "documents-v12",
  "decision": "DENY",
  "reasonCode": "MISSING_ACTION_PERMISSION",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

Đây là **event nội bộ minh họa**. Không ghi raw token, cookie, secret, nội dung tài liệu hoặc toàn bộ ACL vào log. Reason code có thể lộ cấu trúc quyền; chỉ hiển thị ra client khi policy disclosure cho phép.

### Chỉ số cần theo dõi

| Chỉ số | Ý nghĩa |
| --- | --- |
| Tỷ lệ entrypoint đã mapped | Phát hiện route, resolver hoặc job mới không được kiểm |
| Số function mapped tới action không tồn tại | Lỗi rollout/cấu hình |
| Lượng `DENY` theo function/action | Phát hiện thử quyền, UX sai hoặc policy drift |
| Số `NotApplicable`/PDP errors | Phát hiện mapping-policy không khớp |
| Authorization latency theo function | Tác động hiệu năng, N+1 PDP |
| Số thay đổi mapping rủi ro cao | Đưa vào security review |
| Chênh lệch REST/GraphQL/worker behavior | Phát hiện đường bypass |
| Số protected side effect sau `DENY` | Phải bằng 0; cảnh báo nghiêm trọng |

Không đặt user ID hoặc document ID làm metric label cardinality cao. Dùng trace/log hạn chế truy cập để điều tra từng request.

## 25. Các lỗi triển khai thường gặp

**1. Ánh xạ theo tên HTTP method.** Mọi POST có action `create`, làm approve/publish/export dùng sai permission.

**2. Kiểm role tại frontend.** Ẩn menu nhưng API vẫn cho viewer gọi `role:assign`.

**3. Route mới chưa có mapping mà vẫn chạy.** Thiếu default deny và coverage test.

**4. Một action quá rộng.** `document:manage` mở cả share/export/delete mà role chỉ nên sửa.

**5. Một endpoint nhiều nhánh nhưng chỉ kiểm một action.** `operation=publish` dùng permission `document:update`.

**6. Tin action do client tự gửi.** Client tự chọn `document:read` cho function ghi.

**7. Map action đúng nhưng lấy resource từ body giả.** Client khai owner/tenant/state để PDP Permit.

**8. Bỏ scope tenant.** Permission tenant A được dùng trên object tenant B.

**9. Chỉ kiểm ở controller.** Job/GraphQL/RPC gọi thẳng use case bên dưới.

**10. Chỉ kiểm function-level.** Editor có `document:update` sửa được tài liệu private của user khác.

**11. Chỉ kiểm object-level.** User được đọc một object nên được gọi function export hoặc role assign.

**12. Quyền kế thừa bị quên.** Function gỡ role nhưng quyền vẫn đến qua group/ACL, báo cáo thu hồi sai.

**13. Mapping/policy rollout không đồng bộ.** Action mới bị no-match rồi developer sửa tạm bằng `allow all`.

**14. PDP/PIP lỗi thành Permit.** `catch(() => true)` mở chức năng bảo vệ.

**15. Đường nội bộ dùng superuser.** Worker có thể thay user gọi chức năng ngoài quyền.

**16. Không recheck khi trạng thái đổi.** Permit lúc object `DRAFT` vẫn được dùng sau khi chuyển `PUBLISHED`.

**17. Audit chỉ log status HTTP.** Không biết action nào bị kiểm và side effect thực tế.

**18. Không bảo vệ bulk, import và maintenance.** Một endpoint quản trị khác bypass mọi rule gán role thông thường.

## 26. Bài tập tình huống: “Một endpoint cho mọi lệnh”

Một team triển khai:

```ts
async function documentCommands(req, res) {
  const user = req.authenticatedUser;
  if (!user.roles.includes("editor")) throw new ForbiddenError();

  switch (req.body.command) {
    case "update":
      return updateDoc(req.params.id, req.body.changes);
    case "approve":
      return approveDoc(req.params.id);
    case "publish":
      return publishDoc(req.params.id);
    case "share":
      return shareDoc(req.params.id, req.body.targetUserId);
    default:
      throw new BadRequestError();
  }
}
```

Hãy nhận diện các lỗi:

1. **Mapping theo role thay vì action:** `editor` không mặc định có `document:approve`, `document:publish` hoặc `document:share`.
2. **Không dùng tenant principal:** role có thể thuộc tenant khác.
3. **Không resolve resource đáng tin:** ID tùy ý có thể trỏ object khác owner/tenant.
4. **Không kiểm state:** approve/publish có transition rule, SoD và obligations.
5. **Không kiểm field/recipient:** `changes` có thể chứa owner/classification; `targetUserId` có thể nằm ngoài scope chia sẻ.
6. **Không có PDP/PEP per command:** chức năng mới trong switch dễ tự được phép.
7. **Không có version/transaction:** document có thể đổi giữa check và update.
8. **Không audit action cụ thể:** khó xác minh ai đã duyệt/xuất bản/chia sẻ.
9. **Không bảo vệ đường gọi use case khác:** GraphQL/worker có thể gọi các hàm bên dưới trực tiếp.

### Một hướng sửa

```text
command == update
  => document:update + tenant/object/field/state checks

command == approve
  => document:approve + reviewer + SoD + state checks

command == publish
  => document:publish + publisher + approved state checks

command == share
  => document:share + grantable scope + recipient checks

unknown command
  => reject; không có fallback action
```

Sau khi map action, dùng cùng enforcement ở service layer, lấy resource từ DB/PIP đáng tin, validate input và kiểm các nghĩa vụ. Những hành động có side effect đáng kể cần audit/transaction thích hợp.

## 27. Checklist triển khai Function mapping

- Đã định nghĩa rõ **function, entrypoint, action, permission, role, resource** và phạm vi policy chưa?
- Có kiểm kê đủ REST, GraphQL, gRPC, WebSocket, webhook, worker, cron, bulk/import và admin functions không?
- Mọi đường thực thi bảo vệ có mapping hoặc đánh dấu **explicit public đã review** không?
- Mapping mới/không khớp catalog có **default deny**, CI hoặc startup validation không?
- Các command động có allowlist action theo nhánh, không tin action trong body không?
- Chức năng một-nhiều side effect đã tách action hoặc dùng composite contract đủ chặt chưa?
- Mọi handler có lấy actor từ authentication, tenant principal và resource từ nguồn đáng tin không?
- Có kết hợp function permission RBAC với tenant/object ACL/ABAC/state/context tại server không?
- API cấp role/quyền đã kiểm target role, target principal, grantable scope, SoD và self-escalation chưa?
- Internal RPC và worker có service principal, initiator/delegation scope thay vì mặc định superuser không?
- List/search/count/export có object filtering và field-level projection đúng không?
- GraphQL nested resolver/DataLoader có bảo vệ từng collection và field nhạy cảm không?
- Có xử lý TOCTOU, token/ACL revocation, mapping version và cache invalidation không?
- PDP/PIP timeout, malformed decision, action no-match có fail closed không?
- Mapping change có owner, review diff, migration và regression tests không?
- Audit có ghi functionId, action, actor, tenant, resource, decision và side effect không?
- Test matrix đã bao phủ BFLA, BOLA, cross-tenant, bypass qua worker/GraphQL, role escalation và public-route drift chưa?

## Tổng kết

**Function mapping** biến một “chức năng kỹ thuật” thành một yêu cầu authorization có ngữ nghĩa: **function nào → action nào → resource nào → policy/scope nào**. Mapping phải bao phủ **mọi đường vào** (REST, GraphQL, RPC, WebSocket, worker...) và **mọi nhánh có side effect**, không dựa vào nút UI, HTTP method hoặc tên role. Nhưng mapping tự nó chưa đủ: **PEP cần xác thực principal, tải resource đúng tenant, kiểm RBAC/ABAC/ACL và chỉ thực thi sau Permit hợp lệ**, đồng thời bảo vệ state/transaction/obligations khi dữ liệu thay đổi. Khi kết hợp manifest có owner, default deny, kiểm thử coverage và negative cases, audit và review thay đổi mapping, hệ thống có thể ngăn BFLA mà vẫn giữ nguyên các ranh giới **object-level authorization, tenant isolation và least privilege**.
