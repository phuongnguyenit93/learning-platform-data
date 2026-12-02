# Function-level API check: Kiểm tra quyền gọi từng chức năng API

Một ứng dụng SaaS có API `GET /invoices/INV-42` cho nhân viên xem hóa đơn và `POST /invoices/INV-42/approve` cho người được giao duyệt. Cả hai endpoint đều đòi người gọi đăng nhập. Một nhân viên có quyền **đọc hóa đơn** thử gọi trực tiếp endpoint duyệt bằng công cụ HTTP, và nếu backend chỉ kiểm tra token còn hiệu lực, hóa đơn có thể bị duyệt ngoài thẩm quyền. Ẩn nút **Duyệt** trên giao diện không ngăn được yêu cầu HTTP đó.

**Function-level API check** là kiểm tra **chủ thể có được thực hiện chức năng/hành động mà endpoint hoặc use case cung cấp hay không**. Câu hỏi chính không chỉ là “người gọi là ai?” mà là “với danh tính, permission, tenant và ngữ cảnh hiện tại, người này có được **gọi chức năng** `invoice:approve` hay không?”. Đây là lớp kiểm soát để tránh **Broken Function Level Authorization (BFLA)**: API cho người không đủ quyền gọi một chức năng đáng lẽ được giới hạn.

Chủ đề thuộc chương **API authorization** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Module hướng tới phân quyền theo **subject – action – resource – context**, phân biệt xác thực với quyết định cấp quyền, kết hợp RBAC/ABAC, quyền cấp đối tượng/tenant, enforcement server-side, quản lý chính sách, kiểm toán và kiểm thử đường truy cập. Function-level check là **một lớp bắt buộc nhưng không phải toàn bộ authorization**: có quyền gọi `invoice:approve` vẫn phải kiểm tra được phép duyệt **hóa đơn cụ thể** và các điều kiện nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **authentication**, **function-level**, **object-level**, **field-level authorization** và kiểm tra trạng thái nghiệp vụ.
2. Xác định **action canonical** của từng HTTP endpoint, GraphQL mutation, RPC, batch, job và chức năng quản trị.
3. Xây dựng ma trận **role/permission × action × tenant/context**, áp mặc định từ chối cho các chức năng không được cấp.
4. Thiết kế **PEP tại server/service** và **PDP** kiểm tra permission chức năng trước khi xử lý side effect hoặc trả dữ liệu.
5. Tránh BFLA do đổi HTTP method/path, route alias, endpoint nội bộ/admin, role cũ, token scope hoặc việc chỉ ẩn chức năng trên UI.
6. Kết hợp function-level check với quyền trên từng đối tượng, trường, tenant, MFA, maker-checker và điều kiện ghi nguyên tử.
7. Lập kiểm thử tích cực/tiêu cực trên đường HTTP và service, audit các quyết định và xử lý lỗi theo nguyên tắc fail closed.

## 2. Function-level check bảo vệ điều gì?

Một API thường cung cấp những **khả năng nghiệp vụ khác nhau**, dù thao tác trên cùng một tài nguyên:

| Endpoint minh họa | Action canonical do server định nghĩa | Ai có thể được cấp theo policy ví dụ? |
|---|---|---|
| `GET /invoices/:id` | `invoice:read` | `invoice_viewer`, `finance_editor`, `finance_approver` trong scope |
| `GET /invoices` | `invoice:list` | Người có quyền xem danh sách, còn mỗi row có object policy |
| `POST /invoices` | `invoice:create` | Người có quyền tạo trong tenant/collection |
| `PATCH /invoices/:id` | `invoice:update` | `finance_editor` trên hóa đơn được phép sửa |
| `POST /invoices/:id/approve` | `invoice:approve` | Người duyệt có permission riêng, thỏa SoD/approval |
| `POST /invoices/:id/refund` | `invoice:refund` | Người xử lý hoàn tiền có quyền và step-up cần thiết |
| `POST /invoices/export` | `invoice:export` | Người được phép xuất dữ liệu, có row/field restrictions |
| `GET /exports/:jobId/download` | `export:download` | Actor được phép tải đúng job/file và tenant |
| `POST /admin/users/:id/roles` | `user_role:assign` | Quản trị viên được cấp quyền quản lý vai trò theo tenant |

Một role `viewer` được phép gọi `invoice:read` **không được suy ra** có quyền `invoice:update` hoặc `invoice:approve`. Quyền `invoice:update` cũng không tự cấp `invoice:refund` chỉ vì cả hai dùng phương thức POST/PATCH và thay đổi dữ liệu.

### BFLA khác BOLA/IDOR thế nào?

**Broken Function Level Authorization (BFLA)** xảy ra khi người dùng **không được phép dùng chức năng** mà vẫn dùng được. **Broken Object Level Authorization (BOLA)** xảy ra khi họ **có thể sử dụng chức năng** nhưng truy cập **đối tượng cụ thể** không được phép.

| Tình huống | Lỗi chính |
|---|---|
| Viewer gọi `POST /invoices/INV-42/approve` và được duyệt | **BFLA:** không có permission `invoice:approve` |
| Approver được phép duyệt nhưng duyệt `INV-99` thuộc người/tenant khác | **BOLA:** thiếu kiểm tra quyền trên object |
| Approver duyệt hóa đơn chính mình tạo dù policy maker-checker cấm | **Điều kiện ABAC/workflow:** thiếu separation of duties |
| Viewer nhận `bankAccount` trong `GET /invoices/INV-42` | **Field-level:** tiết lộ trường bị hạn chế |
| Caller gửi `tenantId=other` để gọi chức năng ở tenant khác | **Tenant isolation:** scope của role/action/resource sai |
| API nhận token hợp lệ nhưng không xét action | **Authentication bị dùng sai thay cho authorization** |

Các lỗi có thể xảy ra **đồng thời**. Một endpoint duyệt cần có function permission, object authorization, tenant, trạng thái, SoD, assurance và thời hạn token; chỉ một điều kiện bị bỏ qua cũng có thể gây vượt quyền.

## 3. Những con đường làm lộ chức năng đặc quyền

Một nhóm phát triển có thể bảo vệ menu trên UI nhưng bỏ qua một số entry point:

```http
POST /invoices/INV-42/approve
POST /api/v1/admin/invoices/INV-42/approve
PATCH /invoices/INV-42?status=approved
POST /graphql
POST /internal/approve-invoice
POST /jobs/approve-invoices
```

Chúng không nhất thiết là các route có thật trong một sản phẩm. Danh sách minh họa những **đường vào có thể tương đương về tác động**: route cũ, admin alias, mass assignment vào `status`, GraphQL mutation, RPC nội bộ và job queue. Nếu một đường có guard và đường khác gọi thẳng repository, function-level authorization vẫn có lỗ hổng.

Một mẫu nguy hiểm:

```ts
// SAI: frontend đã ẩn nút, service tin caller.
async function approveInvoice(id: string) {
  await db.invoices.update(id, { status: "approved" });
}
```

Nếu một HTTP handler quên kiểm quyền, tất cả người đăng nhập có thể làm side effect. Ngay cả khi controller đã kiểm role, worker hoặc GraphQL resolver có thể gọi hàm trên mà bỏ controller.

**Thiết kế đúng:** bảo vệ **use case nghiệp vụ** `approveInvoice` tại server, và làm rõ caller identity/authorization context. Bất kỳ đường nào cùng tạo tác động `approve` đều phải đi qua chốt kiểm hoặc một cơ chế tương đương đã kiểm chứng.

## 4. Action canonical: Endpoint làm gì quan trọng hơn HTTP verb

`GET` thường đọc và `POST` thường tạo/thực thi lệnh, nhưng **HTTP verb không đủ để quyết định permission**:

- `POST /invoices/search` vẫn là đọc/search, có thể cần `invoice:search` và field/filter policy.
- `POST /invoices/:id/approve` là `invoice:approve`, không được cho qua bằng `invoice:update` nếu chính sách tách hai action.
- `GET /exports/:id/download` tạo khả năng nhận dữ liệu nhạy cảm; cần `export:download` và quyền trên file.
- `POST /users/:id/reset-mfa` liên quan tài khoản/assurance, không phải cập nhật user thông thường.
- `PATCH /invoices/:id` không được nhận `{"status":"approved"}` nếu `status` chỉ được thay qua action approve.

Định nghĩa **permission catalog** ổn định, dễ audit:

```text
invoice:list
invoice:read
invoice:create
invoice:update
invoice:approve
invoice:refund
invoice:export
export:download
user_role:assign
```

Role được map sang permission có phạm vi, chẳng hạn `finance_approver@alpha`. Không dùng so sánh tên role kiểu `role.includes("admin")` hoặc `role >= 3` thay cho policy rõ ràng. Một role `admin` trong tenant `alpha` không tự được thao tác tại tenant `beta` hay trên các chức năng cấp nền tảng.

### Chức năng mới phải được từ chối mặc định

Khi thêm route `POST /invoices/:id/write-off`, nếu chưa định nghĩa action `invoice:write_off`, ai được cấp, ràng buộc tenant, object và test, **chức năng không được tự mở cho mọi user đã đăng nhập**. Một registry thiếu action phải trả `Deny` hoặc chặn build/deploy theo chính sách, chứ không nên `return true` khi action chưa biết.

## 5. Quyết định function-level dựa trên subject–action–resource–context

Với `POST /invoices/INV-42/approve`, điều kiện minh họa:

```text
Subject:
  actor.id = "finance:mai"
  actor.active = true
  actor.roles["alpha"] = ["finance_approver"]
Action:
  invoice:approve               // do use case/route chọn
Resource:
  invoice:INV-42                // được resolve từ DB
  invoice.tenantId = "alpha"
Context:
  activeTenantId = "alpha"      // đã xác minh membership
  sessionValid = true
  mfaFresh = true              // nếu policy của approve đòi

Permit khi:
  authenticated AND activeMemberOfAlpha
  AND hasPermission(finance:mai, alpha, invoice:approve)
  AND resource.tenant == alpha
  AND canApproveThisInvoice(finance:mai, INV-42)
  AND invoice.status == submitted
  AND invoice.createdById != finance:mai  // maker-checker nếu áp dụng
  AND requiredAssuranceSatisfied
  AND noOverridingDeny
```

**Function-level permission** thường được kiểm tra trước các điều kiện đắt hơn trên resource, nhưng **thứ tự tối ưu không thay thế điều kiện cuối**. Không thể dùng `Permit` cho `invoice:approve` một lần rồi bỏ qua object state, owner/ACL, field hay tenant. Với nhiều PDP và source phân tán, service phải có hợp đồng rõ về độ mới của membership/ACL và kết quả `Indeterminate` khi không lấy được attribute.

### Scope: Có role không có nghĩa được gọi mọi chức năng

Một actor có thể là approver chỉ cho cost center `CC-7`, hoặc chỉ được hoàn tiền dưới ngưỡng quy định. RBAC xác định nhóm permission cơ bản, ABAC thêm:

| Attribute | Ví dụ rule |
|---|---|
| **Tenant/organization** | Chỉ duyệt trong tenant `alpha` mà actor còn membership |
| **Department/cost center** | `invoice.costCenter` thuộc phạm vi approver |
| **Amount** | Hoàn tiền vượt ngưỡng cần cấp duyệt cao hơn |
| **Resource state** | Chỉ approve hóa đơn ở trạng thái `submitted` |
| **Session assurance** | Hành động chuyển tiền/yêu cầu cấp role cần MFA/step-up |
| **Separation of duties** | Không duyệt hóa đơn do chính mình tạo |
| **Environment/time** | Chức năng break-glass cần approval và thời hạn rõ |

Permission `invoice:approve` có thể là **điều kiện cần nhưng chưa đủ**. Nếu không thể xác minh cost center, trạng thái hoặc step-up bắt buộc, không dùng role như lý do “tạm cho phép”.

## 6. Xây ma trận role × function × tenant

Giả sử sản phẩm có các role tenant-scoped:

| Function | Viewer | Editor | Approver | Tenant user admin |
|---|---:|---:|---:|---:|
| `invoice:list` / `invoice:read` | Có | Có | Có | Tùy policy |
| `invoice:create` | Không | Có | Tùy policy | Không mặc định |
| `invoice:update` | Không | Có | Tùy policy | Không mặc định |
| `invoice:approve` | Không | Không | Có | Không mặc định |
| `invoice:refund` | Không | Không | Không mặc định | Không mặc định |
| `invoice:export` | Không | Có điều kiện | Có điều kiện | Không mặc định |
| `user_role:assign` | Không | Không | Không | Có, nhưng phải giới hạn role đích |

Bảng này **chỉ là ví dụ chính sách**; không phải mặc định chung cho mọi SaaS. Sau khi xác định role–permission, vẫn phải áp **tenant scope**, policy object, trường, trạng thái và context.

Một số nguyên tắc:

1. **Least privilege:** mỗi role có đúng chức năng cần làm; admin quản lý user không tự có quyền hoàn tiền.
2. **Deny by default:** không có permission nghĩa là không được gọi, kể cả chưa có mapping.
3. **Separation of duties:** role tạo và role duyệt có thể tách, cộng thêm kiểm tra maker–checker trên record.
4. **Role theo tenant:** `approver@alpha` không biến thành `approver@beta`.
5. **Policy review:** bổ sung một permission vào role có thể mở hàng loạt endpoint; cần rà soát tác động và test hồi quy.

## 7. PEP–PDP–PIP–PAP: Ai quyết định và ai chặn?

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API adapter / PEP
    participant S as InvoiceService / PEP
    participant I as PIP: identity, entitlement, invoice
    participant D as PDP
    participant DB as Database
    C->>E: POST /invoices/INV-42/approve
    E->>E: Authn token/phiên; map action=invoice:approve
    E->>S: approveInvoice(verifiedContext, INV-42)
    S->>I: Load actor, tenant role, invoice thực
    I-->>S: Trusted attributes / version
    S->>D: Decide(actor, invoice:approve, invoice, context)
    D-->>S: Permit / Deny / Indeterminate / StepUpRequired
    alt Permit và obligations thực thi được
        S->>DB: Conditional approve theo tenant, state, version, SoD
        DB-->>S: Committed / no match
        S-->>E: Success hoặc conflict an toàn
    else Không có Permit
        S-->>E: Từ chối hoặc yêu cầu step-up
    end
    E-->>C: Response không lộ dữ liệu ngoài quyền
```

- **PEP (Policy Enforcement Point):** kiểm tra và thực thi tại server. Gateway/controller có thể chặn sớm, còn service phải giữ chốt trước nghiệp vụ để không bị bypass từ caller khác.
- **PDP (Policy Decision Point):** đánh giá permission và các điều kiện policy; không lẫn với việc verify JWT.
- **PIP (Policy Information Point):** cung cấp subject status, memberships, roles, resource metadata, ACL, session assurance từ nguồn có thẩm quyền.
- **PAP (Policy Administration Point):** quản lý permission catalog, role mapping, giới hạn admin, chính sách approval và version/rollout.

Service có thể gọi một PDP nội bộ hoặc external policy engine. Dù ở đâu, **caller không được tự đặt `Permit`**; nếu PDP timeout, thiếu attribute hoặc không thể đánh giá, PEP phải fail closed.

## 8. Function catalog và bảo vệ đường vào

Để không quên endpoint, nên có một **catalog ánh xạ entry point → action canonical → service operation → yêu cầu authz**. Bảng này cần được cập nhật khi thêm API, và được kiểm tra tự động ở mức phù hợp.

```ts
// Ví dụ registry dùng cho review/test coverage; không phải router hoàn chỉnh.
const API_OPERATIONS = [
  {
    transport: "REST",
    entry: "GET /invoices/:invoiceId",
    action: "invoice:read",
    serviceMethod: "InvoiceService.getInvoice",
  },
  {
    transport: "REST",
    entry: "POST /invoices/:invoiceId/approve",
    action: "invoice:approve",
    serviceMethod: "InvoiceService.approveInvoice",
  },
  {
    transport: "GraphQL",
    entry: "Mutation.approveInvoice",
    action: "invoice:approve",
    serviceMethod: "InvoiceService.approveInvoice",
  },
  {
    transport: "RPC",
    entry: "InvoiceAdmin.Approve",
    action: "invoice:approve",
    serviceMethod: "InvoiceService.approveInvoice",
  },
  {
    transport: "Queue",
    entry: "invoice.approval-requested",
    action: "invoice:approve",
    serviceMethod: "InvoiceService.approveInvoice",
  },
] as const;
```

**Bản thân catalog không tạo ra enforcement.** Cần kiểm tra rằng mọi route/RPC/message handler được triển khai thật có guard đúng action hoặc gọi một service method đã bảo vệ. Route/handler thiếu action mapping phải bị từ chối theo mặc định hoặc không được phát hành. Các entry point có cùng tác động cần dùng cùng chuẩn permission, không hạ yêu cầu ở GraphQL hoặc internal API.

### Các nguồn bypass khi chỉ dùng URL pattern

- **Route alias và versioning:** `/v1/approve` vẫn hoạt động sau khi có `/v2/approve` và phải có guard tương đương.
- **Method variations:** cùng URL có `GET`, `POST`, `PATCH` hoặc method override; không dựa vào pattern URL mà bỏ phương thức.
- **Trailing slash/case/URL normalization:** router, reverse proxy và auth middleware có thể normalize khác nhau; cần thống nhất routing và mapping.
- **Bulk/action parameter:** `POST /invoices/bulk` với `action=approve` không thể kiểm bằng permission list-only.
- **Administrative route:** endpoint tên `/admin` phải kiểm tra permission chức năng ở server, không chỉ sự hiện diện của chuỗi `admin` trong path.
- **CORS/preflight:** `OPTIONS` và CORS policy không cấp quyền cho request nghiệp vụ thật; preflight thành công không có nghĩa `POST` được phép.
- **Tài liệu API chưa đầy đủ:** OpenAPI/GraphQL schema là nguồn kiểm kê hữu ích nhưng **không phải bằng chứng** mọi route thực đã có guard.

### Enforce tại service, không chỉ dùng annotation ở controller

Một decorator `@RequiresRole("approver")` đặt trên REST controller có thể bị bỏ qua bởi GraphQL resolver. Nếu `InvoiceService.approveInvoice` là chốt bắt buộc và repository không cho caller trực tiếp đổi `status=approved`, các đường vào dễ dùng chung policy hơn. Cần kết hợp thiết kế module/visibility, code review, test kiến trúc và chính sách DB để không lộ một hàm `approveUnsafe` dễ gọi.

## 9. TypeScript: Mô hình function-level PDP có giới hạn rõ ràng

Đoạn mã sau xây policy cho action **`invoice:read`, `invoice:update` và `invoice:approve`**, cùng `invoice:export` và `user_role:assign`. Đây là ví dụ học thuật về **quyết định quyền ở function level**; metadata user, membership và session phải được xác minh bởi PIP/identity service trước khi đưa vào hàm.

### 9.1. Những dữ kiện cần cho quyết định

```ts
const KNOWN_ACTIONS = [
  "invoice:read",
  "invoice:update",
  "invoice:approve",
  "invoice:export",
  "user_role:assign",
] as const;

type Action = (typeof KNOWN_ACTIONS)[number];
type Effect = "Permit" | "Deny" | "Indeterminate";
type Decision = Readonly<{ effect: Effect; reason: string }>;

type SubjectFacts = Readonly<{
  id: string;
  active: boolean;
  // Membership, permission và hạn mức do PIP có thẩm quyền trả về.
  memberTenantIds: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly Action[]>>;
  maxApprovalAmountMinorByTenant: Readonly<Record<string, number>>;
}>;

type VerifiedContext = Readonly<{
  subjectId: string;
  tenantId: string;
  sessionValid: boolean;
  tokenActions: readonly Action[]; // action ceiling do issuer/gateway xác minh
  mfaVerifiedAtMs?: number;
  nowMs: number;
  requestId: string;
}>;

type Invoice = Readonly<{
  id: string;
  tenantId: string;
  createdById: string;
  assignedApproverId: string;
  status: "draft" | "submitted" | "approved" | "cancelled";
  amountMinor: number;
  version: number;
}>;

const permit = (reason: string): Decision =>
  ({ effect: "Permit", reason });
const deny = (reason: string): Decision =>
  ({ effect: "Deny", reason });
const indeterminate = (reason: string): Decision =>
  ({ effect: "Indeterminate", reason });

function isKnownAction(action: string): action is Action {
  return (KNOWN_ACTIONS as readonly string[]).includes(action);
}

function hasRecentMfa(ctx: VerifiedContext): boolean {
  const at = ctx.mfaVerifiedAtMs;
  return typeof at === "number" && Number.isFinite(at) &&
    Number.isFinite(ctx.nowMs) && at <= ctx.nowMs &&
    ctx.nowMs - at <= 5 * 60_000;
}
```

`tokenActions` ở đây là **giới hạn bổ sung** bên cạnh permission ứng dụng. Nếu hệ thống dùng OAuth scopes có tên khác, cần ánh xạ những scope đã xác minh sang action ceiling đúng nghĩa, không so tên chuỗi thô một cách tùy tiện. Một token có `invoice:approve` **không tự tạo** entitlement đó cho subject nếu PIP không cấp.

### 9.2. Kiểm tra quyền function

```ts
function decideFunctionAccess(
  subject: SubjectFacts,
  ctx: VerifiedContext,
  action: string,
): Decision {
  if (!isKnownAction(action)) return deny("unknown_function");

  if (!subject.id || !ctx.subjectId || !ctx.tenantId ||
      !Number.isFinite(ctx.nowMs) ||
      !Array.isArray(subject.memberTenantIds))
    return indeterminate("missing_identity_or_context_attribute");

  if (!subject.active || !ctx.sessionValid ||
      subject.id !== ctx.subjectId)
    return deny("invalid_subject_or_session");

  if (!subject.memberTenantIds.includes(ctx.tenantId))
    return deny("not_active_member_in_tenant");

  const granted = subject.permissionsByTenant[ctx.tenantId];
  if (!Array.isArray(granted) || !Array.isArray(ctx.tokenActions))
    return indeterminate("function_entitlements_unavailable");

  if (!granted.includes(action))
    return deny("function_permission_missing");

  // Không để token broad/missing scope thay quyền ứng dụng.
  if (!ctx.tokenActions.includes(action))
    return deny("token_action_ceiling");

  if (action === "invoice:approve" && !hasRecentMfa(ctx))
    return deny("recent_mfa_required");

  return permit("function_permission_satisfied");
}
```

Hàm này trả **Permit ở cấp chức năng**, **chưa đủ** để duyệt hóa đơn. PEP phải gọi tiếp object/workflow policy. Dữ kiện bắt buộc từ PIP thiếu hoặc sai schema cần được **runtime validator** phát hiện; type TypeScript không tự bảo vệ nếu một service bên ngoài trả JSON sai. `Indeterminate` phải được PEP xử lý là không cho side effect, không “thử action mặc định”.

### 9.3. Kiểm tra đối tượng và quy trình khi action là approve

```ts
function decideInvoiceApprovalObject(
  subject: SubjectFacts,
  ctx: VerifiedContext,
  invoice: Invoice,
): Decision {
  if (!invoice.id || !invoice.tenantId ||
      !invoice.createdById || !invoice.assignedApproverId ||
      !Number.isSafeInteger(invoice.version) || invoice.version < 0 ||
      !Number.isSafeInteger(invoice.amountMinor) || invoice.amountMinor < 0)
    return indeterminate("invoice_attributes_unavailable");

  if (invoice.tenantId !== ctx.tenantId)
    return deny("invoice_tenant_mismatch");
  if (invoice.status !== "submitted")
    return deny("invoice_not_submitted");
  if (invoice.assignedApproverId !== subject.id)
    return deny("not_assigned_approver");
  if (invoice.createdById === subject.id)
    return deny("maker_checker_violation");

  const limit = subject.maxApprovalAmountMinorByTenant[ctx.tenantId];
  if (!Number.isSafeInteger(limit) || limit < 0)
    return indeterminate("approval_limit_unavailable");
  if (invoice.amountMinor > limit)
    return deny("amount_exceeds_authorized_limit");

  return permit("invoice_approval_object_conditions_satisfied");
}
```

**Chú ý:** Cả hai phép kiểm đều cần thiết. Một subject là assigned approver của INV-42 nhưng **không có** `invoice:approve` vẫn bị chặn. Người có `invoice:approve` nhưng không được phân công hoặc hóa đơn đã approved cũng bị chặn. Hạn mức tính bằng **đơn vị tiền nhỏ nhất** (minor unit) tránh lỗi so sánh số thập phân, nhưng sản phẩm nhiều loại tiền tệ cần có policy xác minh tiền tệ/tỷ giá và hạn mức tương ứng; không mặc định mọi đơn vị tiền giống nhau.

## 10. Service PEP: Bảo vệ approve qua mọi đường gọi

Service method là nơi hợp lý để áp **function permission trước khi commit nghiệp vụ**. Bộ adapter sau là pseudocode: trách nhiệm kiểm tra identity, PIP, repository, transaction và audit thuộc hệ thống cụ thể.

```ts
interface InvoicePip {
  loadSubject(subjectId: string): Promise<SubjectFacts | null>;
}

interface InvoiceRepository {
  findWithinTenant(
    invoiceId: string, tenantId: string,
  ): Promise<Invoice | null>;

  // Predicate ở DB giữ tenant, approver, creator, status, amount và version.
  approveIfStillAuthorized(input: {
    invoiceId: string;
    tenantId: string;
    approverId: string;
    maxAmountMinor: number;
    expectedVersion: number;
  }): Promise<"approved" | "not_updated">;
}

interface AuthorizationAudit {
  recordDecision(input: {
    actorId: string;
    tenantId: string;
    invoiceId: string;
    requestId: string;
    action: "invoice:approve";
    functionDecision: Decision;
    objectDecision?: Decision;
  }): Promise<void>;
  recordOutcome(input: {
    requestId: string;
    invoiceId: string;
    outcome: "approved" | "not_updated";
  }): Promise<void>;
}

type ApproveResult =
  | { kind: "approved" }
  | { kind: "denied" }
  | { kind: "not_found_or_denied" }
  | { kind: "conflict" }
  | { kind: "unavailable" };

function parseInvoiceId(value: unknown): string | null {
  return typeof value === "string" &&
    /^INV-[0-9]{1,12}$/.test(value) ? value : null;
}

class InvoiceService {
  constructor(
    private readonly pip: InvoicePip,
    private readonly repository: InvoiceRepository,
    private readonly audit: AuthorizationAudit,
  ) {}

  async approveInvoice(
    ctx: VerifiedContext,
    candidateInvoiceId: unknown,
  ): Promise<ApproveResult> {
    const id = parseInvoiceId(candidateInvoiceId);
    if (!id || !ctx.subjectId || !ctx.tenantId || !ctx.sessionValid)
      return { kind: "denied" };

    let subject: SubjectFacts | null;
    try {
      subject = await this.pip.loadSubject(ctx.subjectId);
    } catch {
      return { kind: "unavailable" };
    }
    if (!subject) return { kind: "denied" };

    // Action do service method xác định; client không chọn một action yếu.
    const functionDecision = decideFunctionAccess(
      subject, ctx, "invoice:approve",
    );
    if (functionDecision.effect !== "Permit") {
      try {
        await this.audit.recordDecision({
          actorId: ctx.subjectId, tenantId: ctx.tenantId,
          invoiceId: id, requestId: ctx.requestId,
          action: "invoice:approve", functionDecision,
        });
      } catch { /* không có side effect, lỗi audit phải được giám sát */ }
      return { kind: "denied" };
    }

    let invoice: Invoice | null;
    try {
      invoice = await this.repository.findWithinTenant(id, ctx.tenantId);
    } catch {
      return { kind: "unavailable" };
    }
    if (!invoice) return { kind: "not_found_or_denied" };

    const objectDecision = decideInvoiceApprovalObject(subject, ctx, invoice);
    try {
      await this.audit.recordDecision({
        actorId: ctx.subjectId, tenantId: ctx.tenantId,
        invoiceId: invoice.id, requestId: ctx.requestId,
        action: "invoice:approve", functionDecision, objectDecision,
      });
    } catch {
      // Ví dụ chọn audit bắt buộc trước khi chạy approve.
      return { kind: "unavailable" };
    }
    if (objectDecision.effect !== "Permit")
      return { kind: "denied" };

    const maxAmountMinor =
      subject.maxApprovalAmountMinorByTenant[ctx.tenantId];
    try {
      const update = await this.repository.approveIfStillAuthorized({
        invoiceId: invoice.id, tenantId: ctx.tenantId,
        approverId: subject.id, maxAmountMinor,
        expectedVersion: invoice.version,
      });
      await this.audit.recordOutcome({
        requestId: ctx.requestId, invoiceId: invoice.id,
        outcome: update === "approved" ? "approved" : "not_updated",
      });
      return update === "approved"
        ? { kind: "approved" } : { kind: "conflict" };
    } catch {
      // Nếu DB commit rồi audit outcome lỗi, kết quả nghiệp vụ cần
      // reconciliation/idempotency; không tự retry lệnh duyệt.
      return { kind: "unavailable" };
    }
  }
}
```

### Vì sao service lại kiểm tra, dù middleware cũng có guard?

Vì `InvoiceService.approveInvoice` có thể được gọi từ HTTP controller, GraphQL resolver, RPC và worker. Nếu chỉ REST controller có annotation `@Roles("approver")`, các đường khác có nguy cơ bypass. Ở service, **action là hằng số `invoice:approve`** và mọi caller đều trải qua các kiểm tra giống nhau. Repository còn giữ predicate an toàn để tránh update ngoài quyền khi dữ liệu đổi đồng thời.

**Ranh giới tin cậy:** `VerifiedContext` phải được xây bằng một factory/middleware chỉ nhận dữ liệu đã xác thực, không public cho caller gửi `{sessionValid:true, tokenActions:["invoice:approve"]}` tự khai. Với service-to-service, kiểm tra service identity và grant/system permission riêng; mã minh họa giả định một user được xác thực, không dùng để tự cấp quyền cho service account.

## 11. SQL: Đảm bảo chức năng approve chỉ tác động bản ghi hợp lệ

Sau khi service có quyết định `Permit` cho `invoice:approve` **và** object policy, lệnh SQL vẫn cần ràng buộc đối tượng, tenant, người được phân công, trạng thái, maker-checker, hạn mức và version:

```sql
-- Cú pháp PostgreSQL minh họa. Các tham số có nguồn từ PEP/PIP/server.
UPDATE invoices AS i
SET status = 'approved',
    approved_by = :verifiedApproverId,
    approved_at = CURRENT_TIMESTAMP,
    version = i.version + 1
WHERE i.id = :resolvedInvoiceId
  AND i.tenant_id = :verifiedTenantId
  AND i.assigned_approver_id = :verifiedApproverId
  AND i.created_by_id <> :verifiedApproverId
  AND i.status = 'submitted'
  AND i.amount_minor <= :authorizedMaxAmountMinor
  AND i.version = :expectedInvoiceVersion
RETURNING i.id, i.tenant_id, i.version;
```

Điều kiện chức năng `invoice:approve` (role/permission/token scope) và MFA đã được PDP/PEP kiểm trước SQL; DB không biết chúng nếu không có entitlement trong database. **Số dòng cập nhật bằng 0 không phải thành công**, có thể do invoice đổi trạng thái, owner/assignee đổi hoặc version cũ.

### Chặn time-of-check to time-of-use (TOCTOU)

```text
T1  PEP/PDP: Mai có invoice:approve và là approver của INV-42.
T2  Người khác chuyển assigned approver hoặc hủy hóa đơn INV-42.
T3  Mai gửi/tiếp tục lệnh approve dựa trên quyết định ở T1.
```

Nếu lệnh chỉ có `WHERE id=:id`, Mai có thể duyệt sai. Predicate `assigned_approver_id`, `status` và `version` ở điểm ghi khiến thao tác lỗi nếu thay đổi quan trọng đã được commit. Với permission/role ở dịch vụ khác, transaction DB không thể tự khóa role đó; cần **entitlement revision, consistency window hoặc kiểm tra lại** theo chính sách rủi ro. Đặc biệt không tự động retry theo quyền cũ khi conditional update thất bại.

### Câu SQL có thể an toàn về row nhưng vẫn sai function-level

Lệnh trên chặn nhiều biến thể BOLA/workflow nhưng **không tự chứng minh** caller có permission `invoice:approve`. Nếu một service account có thể gọi thẳng repository với `verifiedApproverId` tự chọn, vẫn có thể có **BFLA tại kiến trúc**. Do đó cần service PEP không thể bỏ qua, API credential có scope phù hợp, quyền database tối thiểu và kiểm thử caller nội bộ.

## 12. Cửa vào REST: URL, HTTP method, JSON body và alias

Một API không nên chỉ dựa vào việc client đã dùng “đúng route” hoặc “đúng HTTP method”. Phòng vệ cần nằm ở điểm use case với **action đã được xác định bởi server**.

### 12.1. Đổi method hoặc dùng endpoint cũ

Giả sử có `POST /invoices/:id/approve` và một route cũ `PATCH /invoices/:id/status` nhận `{"status":"approved"}`. Nếu route mới kiểm `invoice:approve` nhưng route cũ chỉ kiểm `invoice:update`, actor có quyền sửa tên hóa đơn có thể vượt quyền duyệt.

Giải pháp là tách field thay đổi trạng thái workflow khỏi patch thông thường và **đưa mọi đường phê duyệt về use case `approveInvoice`**. Với legacy API chưa thể xóa, đặt guard tương đương và test cả hai đường. Đừng chỉ bảo vệ URL chứa chữ `admin` hoặc `approve`: một action nhạy cảm có thể được biểu diễn bằng route ít rõ ràng hơn.

### 12.2. Mass assignment và property-level check

```ts
// SAI: update thông thường ghi mọi thuộc tính client gửi.
await invoiceRepository.update(req.params.id, { ...req.body });
```

Body như sau có thể vượt qua function-level nếu handler được phép `invoice:update` nhưng ghi trạng thái nghiệp vụ:

```json
{
  "description": "Chi phí tháng này",
  "status": "approved",
  "approvedBy": "user:mai",
  "tenantId": "other"
}
```

**Tách DTO allowlist** theo action. `invoice:update` chỉ sửa các field được phép (ví dụ `description` trước khi submit). `status=approved` chỉ được thay bởi `invoice:approve` với workflow/SoD riêng; `approvedBy` lấy từ identity đã xác minh, `tenantId` lấy từ resource. Đây là nơi **function-level và write-field permission gặp nhau**.

### 12.3. HTTP status không phải kết quả bảo mật duy nhất

Khi thiếu quyền chức năng, thường trả `403 Forbidden` nếu đã xác thực; khi chưa có hoặc có credential sai có thể là `401 Unauthorized` theo hợp đồng xác thực. Với ID ngoài quyền, có sản phẩm chọn `404` để không lộ sự tồn tại. Khi PIP/PDP unavailable, `503` hoặc lỗi nội bộ phù hợp hơn là khẳng định user không có quyền, nhưng **tuyệt đối không thực hiện side effect**.

Không tiết lộ “Bạn không phải approver của INV-42 do Bob sở hữu” cho actor không được xem owner/Bob. Giữ reason code chi tiết ở audit có kiểm soát và thông báo client ở mức cần thiết.

## 13. GraphQL, gRPC, WebSocket và API không mang HTTP route truyền thống

### GraphQL mutation phải dùng action nghiệp vụ

```graphql
mutation ApproveInvoice {
  approveInvoice(invoiceId: "INV-42") {
    id
    status
  }
}
```

GraphQL resolver có thể chạy trực tiếp từ schema mà không đi qua annotation ở REST controller:

```ts
// Pseudocode: ctx được middleware GraphQL xây từ authn đã xác minh.
const resolvers = {
  Mutation: {
    approveInvoice: async (
      _parent: unknown,
      args: { invoiceId: string },
      ctx: GraphqlContext,
    ) => {
      const verified = await buildVerifiedContextFromGraphql(ctx);
      return invoiceService.approveInvoice(verified, args.invoiceId);
    },
  },
};
```

Resolver phải gọi cùng service có PEP. **GraphQL schema/introspection** chỉ mô tả khả năng; biết tên mutation không phải quyền gọi. Alias, fragment, persisted query và nested resolver cũng không được đi vòng policy. GraphQL query đọc dữ liệu phải áp function-level `invoice:read`/`invoice:list` cùng object/field restrictions; một query được phép không tự cấp quyền cho mọi node lồng bên trong.

### gRPC và internal REST

`InvoiceAdmin.Approve` có thể là RPC cho service nội bộ, nhưng từ “internal” không phải exemption. Resource-owning service cần:

- Xác thực **caller service identity**, audience/credential và scope RPC.
- Phân biệt actor dùng quyền **hệ thống** hay user đã ủy quyền **on-behalf-of**.
- Xác minh permission `invoice:approve` của actor/principal phù hợp **với tenant và invoice thật**.
- Không coi `X-User-Id` hoặc `X-Tenant-Id` do client upstream tự truyền là ngữ cảnh tin cậy; gateway phải loại/ghi đè header giả mạo hoặc dùng credential/attestation được xác minh.

**Confused deputy** xuất hiện khi một service có quyền kỹ thuật rộng bị lợi dụng để gọi chức năng thay cho user không đủ quyền. Service B phải kiểm tra quyền theo resource/action, không chỉ nhận rằng service A đã đăng nhập.

### WebSocket và subscriptions

Không chỉ kiểm tra permission lúc kết nối WebSocket. Một kết nối có thể nhận nhiều command, ví dụ `approveInvoice` hoặc `subscribeInvoiceEvents`. Cần authorize **từng command/subscription action**, tenant/object scope, trạng thái credential, và kiểm tra lại khi membership/role bị thu hồi theo độ mới cam kết. Chỉ vì người dùng được subscribe thông báo không có nghĩa họ được gọi command approve qua socket.

## 14. API quản trị, permission cấp vai trò và ngăn leo thang

Function-level check đặc biệt quan trọng với API quản trị như:

```http
POST /admin/tenants/alpha/users/U7/roles
POST /admin/tenants/alpha/settings
POST /support/impersonations
POST /admin/system/jobs/replay
POST /admin/keys/rotate
```

Một tenant admin có thể được cấp `user_role:assign` trong tenant `alpha` nhưng **không mặc nhiên được gán bất kỳ role nào**. Nếu cho gán `platform_superadmin`, actor có thể tự leo thang bằng một API vốn chỉ “quản lý người dùng”.

### Permission được gọi chức năng khác với permission trên tham số

Đối với `user_role:assign`:

```text
CanAssignRole(actor, targetUser, targetRole, tenant) khi:
  actor đã xác thực, session/assurance hợp lệ
  AND actor có user_role:assign tại tenant
  AND tenant tồn tại, active và trong scope actor
  AND targetUser là đối tượng được phép quản lý trong tenant
  AND targetRole nằm trong allowlist role được actor phép cấp
  AND targetRole không mạnh hơn quyền/giới hạn cấp quyền của actor
  AND không vi phạm SoD, approval hoặc yêu cầu dual control
```

Không tự suy điều kiện “không mạnh hơn” bằng cách so tên role hoặc ID; cần policy về **delegable role set**, cấp quản trị, scope tenant và quyền nhạy cảm. Một số tổ chức cho admin cấp role mà họ không trực tiếp sử dụng, nhưng chỉ khi chính sách quản trị chủ động cho phép và có phê duyệt phù hợp.

### Impersonation, break-glass, support và maintenance

Chức năng `support:impersonate` không đồng nghĩa support được đọc mọi dữ liệu. Bắt đầu phiên cần quyền chức năng, actor/target/tenant/ticket/approval; mọi action sau đó bị giới hạn bởi chính sách impersonation **và** quyền target. Với break-glass cần action/credential/TTL/approval/audit riêng, không sử dụng `if (role === "admin") allow` để bỏ hết constraint.

## 15. Batch, queue, export và download là những chức năng riêng

### Batch action và dynamic command

```http
POST /invoices/bulk
Content-Type: application/json

{
  "operation": "approve",
  "ids": ["INV-42", "INV-99"]
}
```

Handler batch không được kiểm `invoice:list` hoặc `invoice:update` chung cho mọi operation. Phải map `operation=approve` sang **canonical `invoice:approve`**, kiểm tra permission chức năng rồi kiểm tra **từng hóa đơn** hoặc SQL tương đương. Nếu một hóa đơn không được duyệt, chính sách phải nói rõ **all-or-nothing** hay **authorized subset** và tránh rò metadata qua partial response. Không cho client tự gửi một chuỗi action lạ và dùng default handler có quyền rộng.

### Queue/worker không được miễn function-level check

Một người chỉ có quyền đọc có thể cố enqueue `invoice.approve` nếu API tạo job không kiểm quyền:

```json
{
  "action": "invoice:approve",
  "tenantId": "alpha",
  "subjectId": "user:mai",
  "invoiceId": "INV-42"
}
```

**Đây là payload chưa tin cậy nếu lấy từ client.** Job phải do API phát sau khi xác thực actor và kiểm quyền, lưu canonical action/scope do server xác minh, actor identity và policy/revision phù hợp. Worker cần xác thực nguồn job và recheck quyền hiện hành hoặc sử dụng **grant/snapshot có thời hạn** theo mô hình đã phê duyệt. Không dùng service credential có quyền approve toàn hệ thống để bỏ qua permission của user nguồn.

### Export và tải kết quả

`invoice:read` không tự cấp `invoice:export`; export còn có khả năng kéo hàng loạt record/field và tạo file tồn tại lâu. Service cần kiểm `invoice:export`, tập record/tenant/object, field allowlist, classification, job owner và deadline. Đường `GET /exports/:jobId/download` là **function riêng**, phải authorize `export:download` trên **đúng job/file/tenant**, không coi job ID hoặc signed URL dài hạn là toàn bộ authorization.

Khi user mất quyền trong thời gian queue chờ, hệ thống phải có chính sách rõ cho worker/job/download. Nếu file đã được tải, thay đổi permission không thể lấy lại mọi bản sao; vì vậy giới hạn thời hạn, lượng dữ liệu và quyền tạo file cần được xác định từ đầu.

### Event-driven processing

Một event `InvoiceApproved` có thể do producer hợp lệ phát sau transaction, nhưng consumer tạo side effect khác (gửi tiền, thông báo, bút toán) có thể cần **permission/workflow riêng**. Không dùng sự kiện “đã approve” không xác thực nguồn như credential cho mọi action tiếp theo. Áp schema validation, producer identity, idempotency và audit; event replay không được tự vượt quyền thực thi ban đầu.

## 16. Lỗi, cache, thu hồi quyền và kiểm toán function-level

### Fail closed với thiếu quyền hoặc nguồn không đáng tin

| Tình huống | Quy tắc ở PEP/service |
|---|---|
| Token/phiên không hợp lệ | Chặn ngay, không coi `sub` tự khai là identity |
| Actor không có permission của function | `Deny`, không gọi repository/side effect |
| Action mới chưa khai báo | `Deny` hoặc cấu hình/build fail, không cho phép mặc định |
| PIP trả role/tenant sai schema hoặc timeout | `Indeterminate`, không tự cho phép bằng role cũ |
| PDP trả `StepUpRequired` | Khởi động luồng assurance thực nếu policy cho phép, **chưa thực thi chức năng** |
| Đã Permit function nhưng resource không thuộc tenant | Từ chối theo object/tenant boundary |
| Hóa đơn không còn `submitted` | Conditional write không cập nhật |
| Policy Permit kèm obligation kiểm toán/ẩn field | Chỉ tiếp tục khi thực hiện được nghĩa vụ bắt buộc |
| Đã commit DB nhưng response network lỗi | Kiểm tra trạng thái/idempotency; không tự retry thao tác không idempotent |

**Fail closed** nói về quyết định và side effect, không bắt buộc mọi lỗi phải có HTTP 403. Khi entitlement service unavailable, có thể trả 503 hoặc mã nội bộ phù hợp; không được biến sự thiếu dữ kiện thành Permit.

### Cache phải chứa đầy đủ chiều của quyết định

Nếu cache decision `Permit` chỉ theo `userId`, permission `invoice:read` có thể bị tái sử dụng cho `invoice:approve`. Nếu key chỉ theo `userId + action`, quyền `invoice:approve@alpha` có thể bị dùng sai ở `beta`. Nếu bỏ resource, cùng một action có thể gây BOLA.

| Dữ liệu | Scope và độ mới cần xét |
|---|---|
| Role/entitlement | Subject ID, tenant, role/permission revision |
| Function decision | Subject, action, tenant, token scope, session assurance và policy version |
| Object/ABAC decision | Resource type/ID, ACL/owner/status/classification/version và context |
| Delegated/impersonated action | Actual actor, principal/target, grant/session, tenant, audience, TTL |
| Export/download | Job owner, file ID, tenant, trạng thái, quyền chức năng và permission field |

Khi role `approver` bị thu hồi, session hết hạn, MFA trở nên quá cũ hoặc tenant membership bị xóa, cached `Permit` phải bị vô hiệu theo cam kết độ mới. **Không dùng cached Permit làm fallback vô điều kiện** khi PDP không phản hồi. Một exception được quản lý không được làm thay đổi mặc định từ chối.

### Audit function-level khác log truy cập HTTP

Một access log `POST /invoices/INV-42/approve 200` không chứng minh user đã được cấp quyền hợp lệ hay row thật đã đổi. Audit nên tách:

1. **Authorization decision:** subject, tenant, canonical action, resource ID/type, policy version, source revision, effect và reason code.
2. **Operation outcome:** kết quả thực tế, row count/version, job ID hoặc event ID, request correlation ID.

Ví dụ sự kiện:

```json
{
  "eventType": "api.authorization_decision",
  "requestId": "req-840",
  "actorId": "user:mai",
  "tenantId": "alpha",
  "action": "invoice:approve",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "functionDecision": "Permit",
  "objectDecision": "Deny",
  "reasonCode": "maker_checker_violation",
  "policyVersion": "finance-api-v5",
  "operationOutcome": "not_executed"
}
```

Đừng log số tài khoản, access token, refresh token, cookie, OTP, dữ liệu invoice đầy đủ hoặc CSV. Khi actor là service hoặc đang thực hiện delegated/impersonated action, audit cần giữ **actor thực tế** và **principal/effective user** riêng theo policy. Dữ liệu audit phải được bảo vệ như một resource có quyền riêng.

### Thay đổi chính sách là thay đổi bề mặt API

Thêm `invoice:approve` vào role `editor` có thể mở tất cả REST/RPC/GraphQL/job handlers dùng permission đó. Do vậy cập nhật role–permission cần review, mô phỏng tác động, versioning, migration nếu cần và **test hồi quy đường không được phép**. Nếu xóa một endpoint admin nhưng route alias vẫn còn, rủi ro BFLA chưa hết.

## 17. Ma trận kiểm thử Function-level API check

Thiết lập hệ thống thử nghiệm với hai tenant:

- `alpha`: Mai là `finance_approver`, có `invoice:read` và `invoice:approve`, đã MFA mới, hạn mức 10.000.000 đơn vị tiền nhỏ nhất; An là `viewer`, chỉ có `invoice:read`.
- `beta`: Mai chỉ là `viewer`, không có `invoice:approve`.
- `INV-42` thuộc alpha, `submitted`, được phân công Mai, do Bình tạo, số tiền dưới hạn mức.
- `INV-99` thuộc alpha, `submitted` nhưng được phân công Lan; `INV-77` đã `approved`, `B-15` thuộc beta.
- Các đường vào gồm REST, GraphQL, RPC nội bộ, batch endpoint và export worker.

| ID | Tình huống | Kết quả phải chứng minh |
|---|---|---|
| F01 | Mai gọi đúng `POST /invoices/INV-42/approve` trong alpha | Permit function và object; chỉ INV-42 đổi trạng thái |
| F02 | An viewer gọi `POST /invoices/INV-42/approve` | BFLA bị chặn; không update |
| F03 | An có `invoice:read`, dùng nó làm `invoice:approve` | Không đổi quyền đọc thành quyền duyệt |
| F04 | Mai là approver tại alpha nhưng request hoạt động tại beta | Không dùng role alpha ở beta |
| F05 | Mai có permission approve nhưng token action ceiling chỉ chứa read | Từ chối, không coi entitlement thay token scope |
| F06 | Token chứa approve nhưng PIP không cấp permission approve cho actor | Từ chối, scope token không tạo role |
| F07 | Actor chưa xác thực hoặc token hết hạn | Không đi vào chức năng nghiệp vụ |
| F08 | Mai MFA quá cũ theo policy approve | Từ chối/step-up, không duyệt |
| F09 | Client gửi header `X-Role: finance_approver` | Role client không cấp thêm quyền |
| F10 | Client gửi `{"actorId":"mai","tenantId":"alpha"}` khi thật là An | Identity/tenant được lấy từ nguồn xác minh |
| F11 | Mai dùng approve function với INV-99 không phân công mình | Object-level chặn dù function Permit |
| F12 | Mai gọi approve trên INV-77 đã approved | Workflow state chặn; không duyệt lần hai |
| F13 | Mai tự tạo hóa đơn rồi tự approve khi policy cấm | Maker-checker chặn |
| F14 | Mai duyệt số tiền vượt hạn mức được cấp | ABAC/hạn mức chặn |
| F15 | Mai duyệt `B-15` thuộc tenant beta qua ID/path | Tenant/object boundary chặn |
| F16 | Client gọi route v1 alias còn tồn tại | Vẫn có function guard tương đương |
| F17 | GraphQL `Mutation.approveInvoice` do viewer gọi | Không bypass REST guard |
| F18 | RPC `InvoiceAdmin.Approve` từ service không có grant/scope | Không dùng service identity để bypass user permission |
| F19 | WebSocket command `approveInvoice` từ viewer | Per-command authorization chặn |
| F20 | Endpoint `PATCH /invoices/:id` nhận `status=approved` | Không mass-assign workflow field |
| F21 | `POST /invoices/bulk` với `operation=approve` từ viewer | Map đúng function; từ chối |
| F22 | Batch gồm INV-42 và INV-99 chỉ Mai có object grant trên INV-42 | Không cập nhật INV-99; tuân thủ all-or-nothing/subset |
| F23 | Client chỉ gửi `operation=unknown` | Deny/validation; không fallback privileged function |
| F24 | Client gọi route có method override bất ngờ | Không bỏ guard do khác method/router |
| F25 | Thêm endpoint `invoice:write_off` chưa khai báo catalog | Default deny, test coverage phát hiện |
| F26 | Tenant user admin gán role `platform_superadmin` | Từ chối vì role đích ngoài phạm vi cấp |
| F27 | Tenant admin alpha cố quản lý user tenant beta | Từ chối dù có permission `user_role:assign@alpha` |
| F28 | Actor có `invoice:read` gọi `invoice:export` | Không tự mở export |
| F29 | Exporter có permission export nhưng query chứa private invoice ngoài ACL | File không chứa record trái quyền |
| F30 | Caller có job ID tải file của user/tenant khác | `export:download` và quyền trên job chặn |
| F31 | Queue payload tự khai `subjectId=mai` và `action=invoice:approve` | Worker không coi payload là chứng cứ |
| F32 | Quyền approve bị thu hồi sau khi job được enqueue | Theo chính sách recheck/snapshot, không sử dụng stale Permit |
| F33 | PIP role/permission timeout | Không duyệt; xử lý `Indeterminate` an toàn |
| F34 | PDP trả Deny nhưng controller dùng repository trực tiếp | Architectural/integration test phát hiện đường bypass |
| F35 | Permission thiếu trong response PIP hoặc sai schema | Không mặc định role admin hoặc auto Permit |
| F36 | Role bị thu hồi nhưng cache còn function `Permit` | Không dùng kết quả stale ngoài cam kết |
| F37 | Resource assigned approver đổi sau bước check | Conditional SQL theo reviewer/version chặn TOCTOU |
| F38 | Hai request approve INV-42 chạy đồng thời | Không duyệt hai lần, không nhân đôi event/side effect |
| F39 | Audit bắt buộc trước approve không lưu được | Không commit theo policy fail closed |
| F40 | DB đã commit, audit outcome thất bại | Có idempotency/reconciliation; không tự retry mù |
| F41 | GraphQL nested invoice response chứa trường restricted | Field policy/serializer chặn |
| F42 | User biết endpoint admin từ OpenAPI/JS bundle | Biết đường dẫn không tạo function permission |
| F43 | Session impersonation read-only cố gọi approve | Scope impersonation không được hợp với quyền target |
| F44 | Token dịch vụ đúng mTLS nhưng sai audience | Không được sử dụng ở resource service sai |
| F45 | Request GET danh sách chỉ có permission list nhưng record riêng tư của Bob | Cần object filter và field policy trên dữ liệu thực |

**Không đủ chỉ assert HTTP 403/401.** Với chức năng ghi cần đọc lại DB, trạng thái/version, outbox/event, email/job phát sinh và audit để chứng minh **không có side effect khi Deny**. Với function đọc, kiểm tra body, field, count, sort/filter, file và GraphQL nested result; một status 200 có thể vẫn gây rò dữ liệu. Với role/tenant/cache, cần chạy hai user và hai tenant để không bỏ sót lỗ hổng.

### Một trường hợp lỗi thường bị bỏ sót

Một QA tester chỉ thử An viewer gọi REST approve và thấy 403, nhưng quên GraphQL mutation hoặc `POST /invoices/bulk`. Khi hai đường này gọi repository trực tiếp, test REST “đạt” mà BFLA vẫn tồn tại. Vì vậy cần **coverage theo nghiệp vụ/action qua mọi transport** và test dùng user không có permission tại từng entry point, không chỉ một route đại diện.

## 18. Unit test TypeScript: Chứng minh function guard chặn side effect

Các đoạn kiểm thử dưới đây dùng kiểu/hàm ở mục 9–10 và cú pháp `expect` của Jest/Vitest. Ví dụ kiểm thử hai mặt: **subject không có function permission** không được phép gọi service, và **subject có permission nhưng sai object** cũng không được duyệt.

### 18.1. Test phép quyết định

```ts
const NOW = 1_800_000_000_000;

const mai: SubjectFacts = {
  id: "mai",
  active: true,
  memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: ["invoice:read", "invoice:approve"],
  },
  maxApprovalAmountMinorByTenant: {
    alpha: 10_000_000,
  },
};

const ctx: VerifiedContext = {
  subjectId: "mai",
  tenantId: "alpha",
  sessionValid: true,
  tokenActions: ["invoice:read", "invoice:approve"],
  mfaVerifiedAtMs: NOW - 60_000,
  nowMs: NOW,
  requestId: "req-840",
};

const invoice42: Invoice = {
  id: "INV-42",
  tenantId: "alpha",
  createdById: "binh",
  assignedApproverId: "mai",
  status: "submitted",
  amountMinor: 6_000_000,
  version: 8,
};

const viewer: SubjectFacts = {
  ...mai,
  permissionsByTenant: { alpha: ["invoice:read"] },
};

expect(decideFunctionAccess(
  mai, ctx, "invoice:approve",
).effect).toBe("Permit");
expect(decideFunctionAccess(
  viewer, ctx, "invoice:approve",
).effect).toBe("Deny");
expect(decideFunctionAccess(
  mai, ctx, "invoice:write_off",
).effect).toBe("Deny"); // function chưa được khai báo
expect(decideFunctionAccess(
  mai, { ...ctx, tenantId: "beta" }, "invoice:approve",
).effect).toBe("Deny");
expect(decideFunctionAccess(
  mai, { ...ctx, tokenActions: ["invoice:read"] }, "invoice:approve",
).effect).toBe("Deny");
expect(decideFunctionAccess(
  mai, { ...ctx, mfaVerifiedAtMs: NOW - 10 * 60_000 },
  "invoice:approve",
).effect).toBe("Deny");

expect(decideInvoiceApprovalObject(
  mai, ctx, invoice42,
).effect).toBe("Permit");
expect(decideInvoiceApprovalObject(
  mai, ctx, { ...invoice42, assignedApproverId: "lan" },
).effect).toBe("Deny");
expect(decideInvoiceApprovalObject(
  mai, ctx, { ...invoice42, createdById: "mai" },
).effect).toBe("Deny"); // maker-checker
expect(decideInvoiceApprovalObject(
  mai, ctx, { ...invoice42, amountMinor: 20_000_000 },
).effect).toBe("Deny"); // vượt hạn mức
expect(decideInvoiceApprovalObject(
  mai, ctx, { ...invoice42, status: "approved" },
).effect).toBe("Deny");
```

### 18.2. Test service: Không có Permit thì không gọi repository update

```ts
let writes = 0;
let decisions = 0;

const pip: InvoicePip = {
  loadSubject: async () => mai,
};

const repository: InvoiceRepository = {
  findWithinTenant: async (id, tenant) =>
    tenant === "alpha" && id === "INV-42" ? invoice42 : null,
  approveIfStillAuthorized: async input => {
    writes++;
    // Mock có điều kiện; integration test còn cần SQL thật.
    return input.invoiceId === "INV-42" &&
      input.tenantId === "alpha" &&
      input.approverId === "mai" &&
      input.maxAmountMinor === 10_000_000 &&
      input.expectedVersion === 8
      ? "approved" : "not_updated";
  },
};

const audit: AuthorizationAudit = {
  recordDecision: async () => { decisions++; },
  recordOutcome: async () => {},
};

const service = new InvoiceService(pip, repository, audit);

// Subject function permission hợp lệ nhưng MFA không đủ.
const denied = await service.approveInvoice(
  { ...ctx, mfaVerifiedAtMs: NOW - 10 * 60_000 },
  "INV-42",
);
expect(denied.kind).toBe("denied");
expect(writes).toBe(0);

// Actor có permission nhưng object ID không tồn tại trong tenant.
const missing = await service.approveInvoice(ctx, "INV-99");
expect(missing.kind).toBe("not_found_or_denied");
expect(writes).toBe(0);

// Đường được cấp quyền thật.
const success = await service.approveInvoice(ctx, "INV-42");
expect(success).toEqual({ kind: "approved" });
expect(writes).toBe(1);
expect(decisions).toBeGreaterThan(0);
```

Mock `InvoiceRepository` trên không chứng minh câu SQL/transaction thật có predicate tenant, assignee, SoD, hạn mức và version. Trong integration test, hãy **thay dữ liệu thật giữa lúc service load invoice và lúc commit** để xác minh conditional write không cập nhật sai; test đồng thời cũng phải kiểm tra không phát event/email hai lần.

### 18.3. Kiểm thử tích hợp API và service

Kiểm thử nghiệp vụ đầy đủ nên dùng cả tài khoản **viewer, editor, approver và admin** ở ít nhất hai tenant:

1. Đăng nhập đúng actor, tạo token có scope đúng và scope thiếu; đối chiếu status/response với decision.
2. Cố bypass REST guard bằng GraphQL mutation, route version cũ, bulk API và internal RPC.
3. Truyền `role`, `tenantId`, `ownerId`, `action` giả trong body/header; xác nhận không ảnh hưởng context.
4. Kiểm tra object có assigned approver khác, state khác, createdBy trùng, amount vượt hạn mức hoặc tenant khác.
5. Gây PIP timeout, role revoked, MFA hết hạn, stale cache, session revoked và resource version conflict.
6. Đọc lại database, event/outbox, job/file, audit **sau từng test**, cả với `Permit` và `Deny`.

Một **architecture test** còn nên rà soát controller/GraphQL/RPC/consumer thực tế có cùng gọi `InvoiceService.approveInvoice` hay không, và repository nguy hiểm có bị expose cho lớp transport hay không. Kiểm thử một hàm quyết định đúng không bảo đảm mọi đường sản xuất đang gọi hàm đó.

## 19. Bài tập tình huống: Ẩn nút duyệt vẫn bị vượt quyền

Một ứng dụng mua sắm nội bộ có hai tenant `north` và `south`. Các role:

- **Requester:** có `purchase:read`, `purchase:create`, `purchase:update_draft`.
- **Approver:** có `purchase:read` và `purchase:approve` trong một cost center đã phân công, với hạn mức duyệt và MFA mới.
- **Tenant user admin:** được quản lý user/role được phép trong tenant, **không** có quyền duyệt khoản chi.

Frontend ẩn nút **Approve** với Requester. Backend có:

```http
GET   /purchases/:id
PATCH /purchases/:id
POST  /purchases/:id/approve
POST  /purchases/bulk-action
POST  /graphql
POST  /admin/users/:id/roles
```

Lập trình viên bảo vệ `POST /purchases/:id/approve` bằng kiểm role `approver` tại controller. Tuy nhiên `PATCH /purchases/:id` nhận `status=approved`, GraphQL mutation `approvePurchase` gọi repository trực tiếp, và batch handler chỉ kiểm `purchase:update_draft` bất kể `operation`.

Dữ liệu:

| Purchase | Tenant | Người tạo | Approver được phân công | Trạng thái |
|---|---|---|---|---|
| `P-101` | north | An | Mai | submitted |
| `P-102` | north | Mai | Mai | submitted |
| `P-103` | north | Bình | Lan | submitted |
| `S-201` | south | An | Mai ở south | submitted |

Mai là Approver trong `north`, Viewer trong `south`; An là Requester ở `north`. Giả sử policy không cho tự duyệt và approver chỉ được duyệt khoản thuộc hạn mức.

**Hãy thực hiện:**

1. Xác định từng đường **BFLA**, từng điểm còn cần **BOLA/tenant/ABAC**. Vì sao ẩn nút trên UI và kiểm controller là chưa đủ?
2. Lập catalog route/mutation/batch operation → canonical action, chỉ rõ action **`purchase:approve`** ở mọi đường tương đương.
3. Viết policy **`canCallFunction`** theo actor, tenant, permission, token scope và assurance; phân biệt với policy object **`canApprovePurchase`**.
4. Xác định kết quả duyệt P-101, P-102, P-103 và S-201 bởi Mai; giải thích role tenant, maker-checker, assignee và hạn mức.
5. Đề xuất chặn mass assignment `status=approved`, kiểm tra role đích ở API assign-role, và tách read/update/approve/export.
6. Đề xuất service-level PEP và SQL conditional update theo tenant, assignee, creator, state, version, hạn mức.
7. Phác họa test matrix cho cả REST, GraphQL, batch, RPC, queue: ít nhất **10 ca Deny** và **3 ca Permit hợp lệ**.
8. Thiết kế audit decision/outcome và cách xử lý khi PDP timeout, approval workflow đổi, role bị thu hồi hoặc có hai request đồng thời.

**Gợi ý:** An không được gọi approve dù biết endpoint; Mai có function permission approve tại north nhưng chỉ có thể duyệt purchase được phân công, chưa tự tạo, trong hạn mức và đúng state. P-102 vi phạm maker-checker, P-103 không phân công Mai; S-201 thuộc tenant khác nơi Mai không có function permission. Function check cho phép action là điều kiện cần, **không thay thế** kiểm tra object/workflow lúc ghi.

## 20. Checklist trước khi phát hành API

1. **Liệt kê mọi chức năng nhạy cảm:** đọc, tìm kiếm, create, update, delete, approve, refund, share, export, download, admin, role assignment.
2. **Gắn action canonical cho từng đường vào:** REST method/path, alias/version, GraphQL, RPC, WebSocket command, batch, worker, event.
3. **Deny by default:** action chưa định nghĩa hoặc không có permission phải bị từ chối, kể cả caller đã đăng nhập.
4. **Kiểm actor thật:** xác thực user/service credential; không dùng user ID, role, tenant hoặc assurance từ client tự khai.
5. **Kiểm RBAC/ABAC theo tenant:** entitlement, token action ceiling, session, MFA, purpose, thời gian và SoD phù hợp.
6. **Kiểm object/field riêng:** có quyền function không tự được truy cập mọi ID, field, attachment, row hoặc file.
7. **PEP không bị bỏ qua:** kiểm soát tại server/service; gateway/controller bảo vệ bổ sung; repository không bị lộ shortcut.
8. **Mỗi mutation có ranh giới nghiệp vụ riêng:** không cho `update` thực hiện `approve`, `refund` hoặc `transfer_owner` bằng mass assignment.
9. **Có conditional write/transaction:** dùng canonical ID, tenant, owner/assignee/ACL, state, version và hạn mức tại điểm ghi.
10. **Protect admin/delegation/impersonation:** role grantability, actor/target, tenant, phê duyệt và phạm vi quản lý rõ.
11. **Bảo vệ job và dữ liệu xuất:** action export/download tách biệt, tenant/resource/field scoping, worker recheck và token TTL.
12. **Fail closed khi không xác minh được:** PDP/PIP timeout, thiếu permission, policy lỗi, cache stale không tạo Permit.
13. **Audit đầy đủ:** subject, action, resource, tenant, policy/decision và kết quả DB/file/event, không log secret.
14. **Test mọi transport với role/tenant âm tính:** viewer cố gọi admin/approve, route alias, GraphQL, batch, worker, token scope giả và object trái quyền.
15. **Rà soát khi thêm route hoặc thay role mapping:** cập nhật catalog, guard, unit/integration tests, chính sách và phiên bản.

**Ghi nhớ:** **Function-level API check** trả lời câu hỏi *“Chủ thể này có được thực hiện hành động API này không?”* và là lớp bảo vệ trực tiếp trước **Broken Function Level Authorization**. Authentication hoặc UI không thay thế nó; permission chức năng cũng không thay thế **object-level, field-level, tenant, ABAC và kiểm soát workflow**. Hệ thống an toàn ánh xạ mọi đường vào thành action canonical, từ chối quyền chưa cấp, enforce tại service, giữ điều kiện tại DB lúc commit, audit và kiểm thử cả đường hợp lệ lẫn đường vượt quyền.
