# Enforce tại service: Thực thi phân quyền ở ranh giới nghiệp vụ phía server

Một hệ thống có thể ẩn nút **Xóa báo cáo** trên giao diện, kiểm tra role tại API gateway và đặt middleware xác thực ở controller, nhưng vẫn bị vượt quyền nếu một service nội bộ được gọi từ worker, GraphQL resolver hoặc event handler **thực hiện thao tác mà không kiểm tra quyền trên đối tượng thật**. Khi đó, đường HTTP ban đầu có thể an toàn trong khi cùng một hành động nghiệp vụ ở đường khác lại không được bảo vệ.

**Enforce tại service** nghĩa là tầng service xử lý use case — nơi quyết định **đọc, ghi, duyệt, chia sẻ, xuất dữ liệu hoặc tạo side effect** — phải đảm bảo một **quyết định authorization hợp lệ** được thực thi trên **đúng subject, action, resource, tenant và context**. Service không được suy ra quyền từ việc request đã qua frontend, gateway, middleware xác thực hoặc từ danh tính kỹ thuật của service gọi tới.

Bài thuộc chương **Server-side enforcement** trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung gắn các nền tảng RBAC, ABAC, quyền cấp đối tượng/tenant, tách xác thực khỏi quyết định cấp quyền, PEP/PDP/PIP/PAP, quản lý chính sách, kiểm toán và kiểm thử BOLA/IDOR. Trọng tâm là **điểm kiểm soát ở service nghiệp vụ** và cách ngăn mọi entry point đi vòng qua nó.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **service-level Policy Enforcement Point (PEP)** khác gì với việc ẩn nút UI, auth middleware hoặc gateway authorization.
2. Xác định nơi phải enforce quyền trong các use case `read`, `create`, `update`, `delete`, `approve`, `share` và `export`.
3. Chuyển **identity và authorization context đáng tin** vào service mà không tin `role`/`tenantId` do client tự khai.
4. Kết hợp quyền chức năng, RBAC/ABAC, tenant, object-level/field-level, trạng thái nghiệp vụ và các ràng buộc bắt buộc.
5. Triển khai mô hình service method và repository **conditional read/write** để hạn chế BOLA/IDOR và TOCTOU.
6. Xử lý các đường gọi nội bộ, worker, event, batch, cache, lỗi PDP/PIP và audit theo nguyên tắc fail closed.
7. Lập test âm tính chứng minh **không có side effect hoặc dữ liệu trái quyền** khi bất kỳ entry point nào gọi service.

## 2. Vì sao chỉ kiểm tra ở controller hoặc gateway là chưa đủ?

Giả sử ứng dụng quản lý báo cáo:

```http
PATCH /api/reports/R42
Authorization: Bearer <verified-user-token>
Content-Type: application/json

{"title":"Kế hoạch quý mới"}
```

Controller có đoạn kiểm tra:

```ts
// SAI: bảo vệ mỗi controller, nhưng service còn nhiều caller khác.
if (!req.user.roles.includes("editor")) return forbidden();
await reportService.updateReport(req.params.reportId, req.body);
```

Hàm `reportService.updateReport` có thể được gọi từ:

- REST controller vừa nêu.
- GraphQL mutation `updateReport`.
- Admin console sử dụng endpoint nội bộ.
- Worker xử lý một job từ hàng đợi.
- Webhook/event consumer.
- Một service khác qua gRPC/message bus.
- CLI/batch script dùng cùng thư viện service.

Nếu một caller mới quên kiểm tra `report:update` trên **report R42 thật**, dữ liệu có thể bị sửa bằng quyền kỹ thuật rộng. Việc controller kiểm tra role cũng không đảm bảo actor là **owner/ACL editor của R42**, và không đảm bảo R42 cùng tenant.

**Nguyên tắc:** Một bảo vệ ở edge giúp chặn sớm, nhưng **service nghiệp vụ phải là điểm không thể bỏ qua trước thao tác nhạy cảm**. Với nhiều dịch vụ, mỗi service sở hữu resource nên chịu trách nhiệm bảo vệ các operation mình cung cấp theo hợp đồng authorization, kể cả khi caller là service nội bộ.

### Một ma trận ranh giới

| Tầng | Bảo vệ chính | Không nên coi là đã giải quyết toàn bộ |
|---|---|---|
| **UI/client** | Hiển thị chức năng theo trải nghiệm, tránh thao tác vô ích | Client có thể gửi request tùy ý, thay ID/role/tenant |
| **API gateway** | Xác minh một số token, rate limit, routing, coarse scopes | Không nhất thiết biết owner/ACL/trạng thái **resource thật** |
| **Controller/transport adapter** | Parse/validate request, authn, map HTTP → use case, CSRF nơi cần | Caller khác có thể gọi service trực tiếp |
| **Application/service PEP** | Kiểm tra permission **trước khi thực hiện use case**; context/tenant/object và obligations | Nếu chỉ gọi PDP một lần rồi ghi không có điều kiện có thể gặp race |
| **Repository/DB** | Tenant predicate, ACL predicate, transaction/conditional write/RLS | Không tự biết mọi quy tắc nghiệp vụ, MFA, purpose hoặc permission chức năng |
| **Worker/downstream** | Bảo vệ ranh giới sử dụng quyền mới, file/job/đối tượng mới | Không tự coi service credential là quyền của user cuối |

Các tầng **bổ sung cho nhau**. Một ứng dụng có thể dùng service method không truy cập HTTP, nhưng vẫn cần enforcement trước side effect. “Chỉ kiểm tra ở service” cũng không có nghĩa bỏ xác thực/rate limit/input validation ở edge hoặc bỏ constraint tại DB.

## 3. Xác định ranh giới use case cần enforce

Không cần đưa một lời gọi PDP vào mọi hàm tính toán thuần. Phải xác định các **entry point có thể gây tiết lộ hoặc thay đổi tài nguyên**:

| Use case tại service | Action canonical | Resource cần resolve | Điều kiện ví dụ |
|---|---|---|---|
| `ReportService.getById` | `report:read` | Report được yêu cầu | Đúng tenant, owner/reader ACL, classification |
| `ReportService.list` | `report:list` + `report:read` từng row | Collection và các report trả ra | Row filter, field projection, pagination |
| `ReportService.create` | `report:create` | Collection, parent/project | Membership, quyền tạo tại parent, quota |
| `ReportService.updateTitle` | `report:update` | Report hiện hành | Role + owner/editor ACL + trạng thái draft |
| `ReportService.delete` | `report:delete` | Report hiện hành | Permission riêng, owner, policy retention |
| `ReportService.approve` | `report:approve` | Report và workflow | Maker-checker, approval rules, step-up |
| `ReportService.share` | `report:share` | Report và người nhận | Can-delegate, tenant, người nhận/expiry |
| `ReportExportService.request` | `report:export` | Collection/từng report/field | Scope theo object, field/sensitivity, job/download |

**Đặt tên action theo nghiệp vụ**, không suy quyền từ một HTTP verb chung như “GET luôn an toàn” hoặc “POST có nghĩa tạo”. `POST /reports/search` vẫn là **đọc dữ liệu**; `GET /exports/:id/download` có thể tiết lộ dữ liệu hàng loạt; `PATCH /approve` là action `approve`, không đơn thuần `update`.

### Resource có thể chưa tồn tại khi tạo

Khi `report:create`, chưa có report ID để kiểm tra owner. Service phải authorize hành động trên **collection/tenant và parent** có thật (project/folder) rồi **gán `tenantId`, `ownerId` từ context hoặc policy** trong bước tạo. Không dùng `ownerId` hoặc `tenantId` do client gửi như bằng chứng.

### Tài nguyên phát sinh ở bước sau

Một command có thể phát sinh email, invoice, file export, webhook hoặc transaction. Được `Permit` cho bước đọc report không tự cho phép **gửi email, xuất file, thanh toán, chia sẻ**. Cần xác định action/permission riêng cho side effect quan trọng và bảo vệ chúng trước khi được commit/dispatch.

## 4. Mô hình actor – action – resource – context tại service

Với một lệnh sửa tên report:

```text
Subject: user:alice (identity đã xác thực, active)
Action: report:update
Resource: report:R42 (id, tenantId, ownerId, status, version từ DB)
Context: verified active tenant=alpha, session, assurance, policy version
Additional facts: role theo tenant, ACL editor/owner, classification

Permit khi:
  subject còn phiên hợp lệ
  AND subject là thành viên tenant alpha còn hiệu lực
  AND subject có report:update tại alpha
  AND R42.tenantId == alpha
  AND (R42.ownerId == alice OR ACL editor hợp lệ)
  AND R42.status == draft
  AND yêu cầu chỉ cập nhật field được cho phép
  AND các ràng buộc session/classification/deny đều thỏa
```

Service phải nhận **canonical action** đã định nghĩa bởi use case, **không** nhận `action` tự do từ client để tự chọn nhánh quyền yếu hơn. Ví dụ một service method `approveReport` không được để caller truyền `"report:read"` rồi dùng kết quả đọc để approve.

### Không hợp quyền từ những nguồn khác nhau

Giả sử Alice là `editor` trong tenant `alpha` và `viewer` trong `beta`. Service chỉ được lấy role theo tenant của resource/context đã xác minh. Nếu request ở `beta`, quyền `report:update` trong `alpha` không có hiệu lực. Tương tự, ACL trên R42 không áp dụng cho R99, và quyền trên report cha không tự áp dụng cho attachment nếu policy định nghĩa ranh giới riêng.

**Có quyền sử dụng chức năng** và **đủ quyền trên object** là hai phép kiểm khác nhau. Người dùng có `report:update` không tự có quyền sửa mọi báo cáo; owner R42 không tự có `report:approve` hoặc `report:export`.

## 5. Lấy context đáng tin vào service

Một service method cần có **request actor/context** đã được xây dựng tại **ranh giới đáng tin**. Không được biến payload người dùng thành một `TrustedContext` chỉ bằng TypeScript cast.

| Thuộc tính | Nguồn phù hợp | Dữ liệu không được tự dùng cấp quyền |
|---|---|---|
| `actorId`, session ID | Authn middleware/IdP xác minh chữ ký/token/phiên | `userId` trong body, `X-User-Id` tùy ý |
| `tenantId` | Phiên tenant-bound hoặc tenant selection đã kiểm tra membership | `X-Tenant-Id` chưa xác minh |
| Role/permission | Entitlement/PIP có thẩm quyền, đúng tenant và độ mới | `role:"admin"` client gửi |
| Owner/ACL/resource status | Database/service sở hữu resource | `ownerId`, `canEdit` trong request |
| Session assurance | Session/IdP/step-up authority | `mfa:true` hoặc timestamp tự khai |
| Policy version | PDP/PAP policy registry | Claim version do client tự đặt |
| Clock/deadline | Server và nguồn thời gian thích hợp | Timestamp client dùng để kéo dài quyền |

Một context thích hợp có thể chứa:

```ts
type VerifiedRequestContext = Readonly<{
  actorId: string;
  activeTenantId: string;
  sessionId: string;
  sessionValid: boolean;
  identityActive: boolean;
  authzRevision: number;
  requestId: string;
}>;
```

`Readonly` giúp tránh sửa **ở mức kiểu** nhưng không tự chứng minh dữ liệu đáng tin; cần factory/middleware được kiểm soát và runtime validation. Service không nên công khai phương thức cho caller tự gán `identityActive=true` mà không có kiểm chứng.

### Tại sao không chỉ truyền `userId`?

Vì quyết định có thể phụ thuộc tenant, role, session assurance, quyền token, policy revision hoặc actor thực khi impersonation. Một `userId` không đủ chứng minh request hợp lệ, càng không đủ cho các service có nhiều caller. Một context quá rộng chứa tất cả dữ liệu user chưa lọc cũng có rủi ro bảo mật; chỉ truyền những thuộc tính thực sự cần, từ nguồn có thẩm quyền.

## 6. Service-level PEP, PDP, PIP, PAP phối hợp ra sao?

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / API adapter
    participant S as ReportService / PEP
    participant I as PIP (resource, role, ACL)
    participant D as PDP
    participant DB as Repository / Database
    C->>G: PATCH /reports/R42
    G->>G: Verify credential, validate input, map action
    G->>S: updateTitle(trustedActorContext, R42, title)
    S->>I: Resolve R42 trong tenant + verified attributes
    I->>DB: Read owner/status/version/tenant
    DB-->>I: Canonical resource metadata
    I-->>S: R42 attributes
    S->>D: Decide(actor, report:update, R42, context)
    D-->>S: Permit / Deny / Indeterminate / StepUpRequired
    alt Permit
        S->>DB: UPDATE với tenant, object policy, version
        DB-->>S: Affected rows, new version
        S-->>G: Success hoặc conflict nếu trạng thái đổi
    else Không Permit
        S-->>G: Từ chối an toàn, không ghi
    end
    G-->>C: HTTP status / response phù hợp
```

- **PEP (Policy Enforcement Point):** chặn tác động nghiệp vụ, ở trong `ReportService` hoặc một lớp application service được bảo đảm tất cả caller đi qua. PEP không chỉ là interceptor “kiểm tra role chung”.
- **PDP (Policy Decision Point):** đánh giá subject/action/resource/context, các đường RBAC/ABAC/ACL và ràng buộc Deny.
- **PIP (Policy Information Point):** cung cấp tenant membership, permissions, owner, ACL, trạng thái resource, assurance, nguồn dữ liệu từ dịch vụ đáng tin.
- **PAP (Policy Administration Point):** quản lý policy, permission catalog, version, ngoại lệ được duyệt; không để mỗi caller tự quyết định “editor được sửa gì”.

Quyết định có thể có các effect `Permit`, `Deny`, `Indeterminate` hoặc `StepUpRequired` (tùy hệ thống). **Chỉ `Permit` hợp lệ mới cho đi tiếp.** `Indeterminate` vì timeout, attribute thiếu hoặc policy lỗi không được coi là `Permit`. Khi cần step-up, service chỉ trả nhu cầu xác thực bổ sung; sau bước đó phải **đánh giá lại** resource và quyền trước khi ghi.

### Obligations và field restrictions

Một `Permit` có thể kèm điều kiện `allowedFields`, `maskSensitiveFields`, `auditRequired`, `maxRows` hoặc assurance level. PEP phải **thực thi obligations** trước khi trả dữ liệu/side effect; không được chỉ đọc `effect=Permit` rồi phớt lờ field restrictions. Nếu không thực hiện được obligation bắt buộc, phải từ chối an toàn theo policy.

## 7. Những vị trí đặt enforcement trong kiến trúc

| Kiến trúc | Vị trí thực thi chính | Biện pháp chống bỏ qua |
|---|---|---|
| **Monolith nhiều controller** | Application service/use case method | Tất cả REST/GraphQL/admin controllers gọi cùng service, repository không công khai trực tiếp cho adapter |
| **Microservice** | Service sở hữu dữ liệu/command và mọi public/internal RPC entry point | Authn service caller, ngữ cảnh actor tin cậy, authorization tại resource-owning service |
| **CQRS** | Command handler và read/query handler tương ứng | Không chỉ kiểm tra ở write side; query/export cũng tiết lộ dữ liệu |
| **Event-driven** | Consumer trước khi tạo side effect hoặc phát dữ liệu | Event đáng tin/scope rõ, recheck hoặc grant/snapshot theo policy |
| **Background worker** | Trước khi chạy job, tạo file, gửi email, cập nhật DB | Không dùng service credential toàn quyền để bypass quyền subject nguồn |
| **Repository/Data access** | Predicate tenant/ACL, row-level security, conditional updates | Defense in depth, không phải điểm duy nhất cho permission nghiệp vụ |

Service có thể triển khai PEP như decorator, policy guard, explicit `authorize` call hoặc wrapper use case. Bất kể cách nào, test phải chứng minh **không tồn tại public/alternate method có thể gây side effect mà không qua guard**. Khuyến khích giữ policy evaluation nhất quán và không đưa quyết định vào hàng trăm câu `if` rời rạc khó kiểm toán.

## 8. Ví dụ TypeScript: ReportService là chốt chặn trước khi ghi

Ví dụ sử dụng tenant `alpha`, report `R42`, quyền `report:update` và quan hệ owner/ACL editor. Dữ liệu từ `SubjectFacts`, `RequestContext` và `Report` **giả định đã được adapter PIP/authn validate runtime**. Ở production, không dùng `as TrustedContext` trên JSON client để bỏ qua xác minh.

### 8.1. Kiểu dữ liệu và các cổng dependency

```ts
type Action = "report:read" | "report:update";
type Classification = "internal" | "restricted";

type SubjectFacts = Readonly<{
  id: string;
  active: boolean;
  activeTenantIds: readonly string[];
  permissionsByTenant: Readonly<Record<string, readonly Action[]>>;
  clearance: Classification;
}>;

type RequestContext = Readonly<{
  subjectId: string;
  sessionValid: boolean;
  tenantId: string;
  requestId: string;
  nowMs: number;
}>;

type Report = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  readerIds: readonly string[];
  editorIds: readonly string[];
  status: "draft" | "published" | "locked";
  classification: Classification;
  title: string;
  version: number;
}>;

type Decision =
  | { effect: "Permit"; reason: string }
  | { effect: "Deny"; reason: string }
  | { effect: "Indeterminate"; reason: string };

interface SubjectPip {
  loadSubject(subjectId: string): Promise<SubjectFacts | null>;
}

interface ReportRepository {
  // Không được triển khai SELECT by id không xét tenant.
  findWithinTenant(
    reportId: string, tenantId: string,
  ): Promise<Report | null>;

  // Ghi có điều kiện ngay tại DB (owner/ACL, tenant, status, version).
  updateTitleIfAuthorized(input: {
    reportId: string;
    tenantId: string;
    subjectId: string;
    expectedVersion: number;
    newTitle: string;
  }): Promise<
    | { kind: "updated"; reportId: string; newVersion: number }
    | { kind: "no_match" }
  >;
}

interface AuthorizationAudit {
  recordAttempt(entry: {
    actorId: string;
    tenantId: string;
    reportId: string;
    action: Action;
    requestId: string;
    decision: Decision;
  }): Promise<void>;
  recordOutcome(entry: {
    actorId: string;
    tenantId: string;
    reportId: string;
    requestId: string;
    outcome: "updated" | "stale_or_denied";
  }): Promise<void>;
}

type UpdateResult =
  | { kind: "updated"; id: string; version: number }
  | { kind: "denied" }
  | { kind: "not_found_or_denied" }
  | { kind: "conflict" }
  | { kind: "unavailable" };
```

### 8.2. PDP thuần: Quyền chức năng và điều kiện trên report

```ts
function decideReportAction(
  subject: SubjectFacts,
  ctx: RequestContext,
  action: Action,
  report: Report,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });
  const unknown = (reason: string): Decision =>
    ({ effect: "Indeterminate", reason });

  // Khi attribute nguồn thiếu/sai schema, phải fail closed.
  if (!subject.id || !report.id || !report.ownerId ||
      !report.tenantId || !Number.isSafeInteger(report.version) ||
      report.version < 0 || !Number.isFinite(ctx.nowMs) ||
      !Array.isArray(report.readerIds) ||
      !Array.isArray(report.editorIds))
    return unknown("invalid_authorization_attributes");

  if (!subject.active || !ctx.sessionValid ||
      subject.id !== ctx.subjectId)
    return deny("subject_or_session_inactive");
  if (report.tenantId !== ctx.tenantId ||
      !subject.activeTenantIds.includes(ctx.tenantId))
    return deny("tenant_boundary");

  const permissions = subject.permissionsByTenant[ctx.tenantId];
  if (!Array.isArray(permissions))
    return unknown("tenant_permissions_unavailable");
  if (!permissions.includes(action))
    return deny("missing_action_permission");

  if (report.classification !== "internal" &&
      report.classification !== "restricted")
    return unknown("classification_missing");
  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("clearance_required");

  const isOwner = report.ownerId === subject.id;
  const isReader = report.readerIds.includes(subject.id);
  const isEditor = report.editorIds.includes(subject.id);

  if (action === "report:read") {
    return isOwner || isReader || isEditor
      ? { effect: "Permit", reason: "object_read_grant" }
      : deny("no_object_read_grant");
  }
  if (action === "report:update") {
    return report.status === "draft" && (isOwner || isEditor)
      ? { effect: "Permit", reason: "draft_edit_grant" }
      : deny("not_editable_by_subject");
  }
  return deny("unknown_action");
}
```

Hàm trên minh họa **chính sách mẫu**, không phải thư viện phân quyền bắt buộc:

- `report:update` đòi **permission trong tenant** và **owner hoặc editor ACL**, report còn `draft`.
- `report:read` có những đường quyền object khác nhưng vẫn cần permission chức năng và tenant.
- Quyền `report:update` của subject không dùng thay quyền ở `report:read`; API có thể cho editor sửa nhưng chưa chắc cấp một endpoint xuất dữ liệu riêng.
- Classification là điều kiện **bắt buộc với cả hai action**. Owner hoặc admin nội bộ không được bỏ qua nếu clearance thấp.
- Nếu PIP trả role, ACL, owner hoặc classification sai schema thì adapter/logic phải trả `Indeterminate` và PEP chặn.

### 8.3. Application service làm PEP, không tin caller

```ts
function parseTitle(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const title = value.trim();
  return title.length >= 1 && title.length <= 200 ? title : null;
}

function parseReportId(value: unknown): string | null {
  if (typeof value !== "string") return null;
  return /^R[0-9]{1,10}$/.test(value) ? value : null;
}

class ReportService {
  constructor(
    private readonly subjects: SubjectPip,
    private readonly reports: ReportRepository,
    private readonly audit: AuthorizationAudit,
  ) {}

  async updateTitle(
    ctx: RequestContext,
    candidateReportId: unknown,
    candidateTitle: unknown,
  ): Promise<UpdateResult> {
    const reportId = parseReportId(candidateReportId);
    const title = parseTitle(candidateTitle);
    if (!reportId || title === null)
      return { kind: "denied" }; // validation error mapping ở adapter

    // ctx là object đã được factory bảo mật cấp; không tạo từ body.
    if (!ctx.sessionValid || !ctx.subjectId || !ctx.tenantId)
      return { kind: "denied" };

    let subject: SubjectFacts | null;
    let report: Report | null;
    try {
      [subject, report] = await Promise.all([
        this.subjects.loadSubject(ctx.subjectId),
        this.reports.findWithinTenant(reportId, ctx.tenantId),
      ]);
    } catch {
      // PIP/DB lỗi -> không cố ghi với quyền mặc định.
      return { kind: "unavailable" };
    }
    if (!subject) return { kind: "denied" };
    if (!report) return { kind: "not_found_or_denied" };

    const decision = decideReportAction(
      subject, ctx, "report:update", report,
    );
    try {
      await this.audit.recordAttempt({
        actorId: ctx.subjectId,
        tenantId: ctx.tenantId,
        reportId: report.id,
        action: "report:update",
        requestId: ctx.requestId,
        decision,
      });
    } catch {
      // Giả định policy yêu cầu audit bắt buộc trước mutation.
      return { kind: "unavailable" };
    }
    if (decision.effect !== "Permit")
      return { kind: "denied" };

    try {
      const outcome = await this.reports.updateTitleIfAuthorized({
        reportId: report.id, // canonical ID vừa kiểm tra
        tenantId: ctx.tenantId,
        subjectId: ctx.subjectId,
        expectedVersion: report.version,
        newTitle: title,
      });
      await this.audit.recordOutcome({
        actorId: ctx.subjectId, tenantId: ctx.tenantId,
        reportId: report.id, requestId: ctx.requestId,
        outcome: outcome.kind === "updated"
          ? "updated" : "stale_or_denied",
      });
      return outcome.kind === "updated"
        ? { kind: "updated", id: report.id, version: outcome.newVersion }
        : { kind: "conflict" };
    } catch {
      // Repo/audit failure: không báo thành công. Cần xử lý transaction
      // và reconciliation riêng nếu DB commit nhưng audit outcome thất bại.
      return { kind: "unavailable" };
    }
  }
}
```

**Điểm quan trọng** là **cùng một method `updateTitle`** được gọi từ HTTP, GraphQL hay job sẽ luôn kiểm tra quyền. `ReportRepository.updateTitleIfAuthorized` vẫn phải ràng buộc tenant/owner-or-ACL/status/version tại database. Nếu repository ghi dựa vào `id` một mình, service vẫn có rủi ro TOCTOU và lỗi scope.

Ví dụ không tự hứa bảo đảm atomic audit cùng DB: nếu `recordOutcome` thất bại sau khi update thành công, API trả `unavailable` dù dữ liệu đã thay đổi. Với hệ thống thật, dùng **transactional outbox, audit transaction hoặc reconciliation/idempotency** để phân biệt kết quả commit và lỗi audit; không dùng retry mù quáng gây ghi lặp. Có thể trả conflict hoặc masked denial tùy mô hình lộ tồn tại tài nguyên, nhưng không trả dữ liệu trái quyền.

### Ranh giới adapter: HTTP không chọn permission

```ts
// Pseudocode: helper của framework xác minh token/phiên và tenant.
async function patchReportRoute(req: HttpRequest) {
  const ctx = await buildVerifiedRequestContext(req);
  // Không truyền req.body.userId, req.body.tenantId, req.body.action.
  const result = await reportService.updateTitle(
    ctx, req.params.reportId, req.body.title,
  );
  return mapServiceResultToHttp(result);
}
```

Không nên có một `updateReportUnsafe(id, patch)` **public** dành cho controller/admin tool gọi tùy tiện. Nếu có đường maintenance thật sự cần bypass một phần quyền người dùng, phải là **operation quản trị riêng** với identity, permission, scope, audit và cơ chế phê duyệt rõ; không đặt tên `skipAuth=true` để mọi caller dùng.

## 9. SQL conditional write: Enforce ngay lúc cập nhật

Trong ví dụ ở mục 8, repository có thể dùng một câu `UPDATE` theo chính sách owner hoặc editor ACL:

```sql
UPDATE reports AS r
SET title = :validatedTitle,
    version = r.version + 1
WHERE r.id = :resolvedReportId
  AND r.tenant_id = :verifiedTenantId
  AND r.version = :expectedVersion
  AND r.status = 'draft'
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1
      FROM report_acl a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_update = TRUE
    )
  )
RETURNING r.id, r.version;
```

**Đừng** thay đoạn predicate `owner/ACL` bằng `WHERE r.id=:id` chỉ vì service đã gọi PDP trước đó. Kiểm tra bản ghi theo `tenant_id` và `version` hạn chế việc một request dùng dữ liệu cũ hoặc ID giống nhau giữa tenant. **0 dòng** được cập nhật không phải thành công; service phải xử lý như conflict/không đủ điều kiện theo hợp đồng an toàn.

### Bản đồ truy vấn không tự tạo permission

SQL ở trên không tự biết subject có permission `report:update` trong tenant hoặc session đã xác minh chưa. Đó là điều kiện PEP/PDP phải bảo đảm từ nguồn có thẩm quyền. Nếu role/entitlement bị thu hồi **giữa** lần PDP quyết định và câu ghi, cần xác định chính sách độ mới; với yêu cầu nhạy cảm, có thể dùng entitlement revision trong transaction/conditional update nếu dữ liệu nằm cùng nguồn, hoặc recheck/version/short TTL phù hợp với hệ thống phân tán.

### Không viết hai lần với hai scope khác nhau

Mẫu sai:

```ts
const checkedReport = await repo.findWithinTenant(pathId, ctx.tenantId);
await authorize(ctx, checkedReport, "report:update");
await repo.updateById(req.body.reportId, req.body); // SAI: ID khác!
```

Client có thể yêu cầu kiểm tra R42 nhưng ghi R99. Service phải sử dụng **canonical resource ID đã resolve** ở mọi bước và không nhận payload chứa trường bảo mật như `tenantId`, `ownerId`, `status=approved` nếu action chỉ cập nhật `title`.

## 10. Đọc dữ liệu tại service cũng phải được enforce

Nhiều đội chỉ bảo vệ các mutation vì nghĩ GET không có side effect. Thực tế `ReportService.getById`, `list`, `search`, `count`, `download` và `subscribe` có thể tiết lộ dữ liệu.

### Một record

```ts
// Pseudocode: response projection do server định nghĩa.
async function readReport(
  ctx: RequestContext, requestedId: unknown,
): Promise<ReportView | null> {
  const id = parseReportId(requestedId);
  if (!id) return null;
  const [subject, report] = await Promise.all([
    subjectPip.loadSubject(ctx.subjectId),
    reportRepository.findWithinTenant(id, ctx.tenantId),
  ]);
  if (!subject || !report) return null;
  const decision = decideReportAction(
    subject, ctx, "report:read", report,
  );
  if (decision.effect !== "Permit") return null;
  return buildAllowlistedReportView(report, subject, ctx);
}
```

**`buildAllowlistedReportView` phải áp field-level policy** và không serialize nguyên entity chứa `ownerId`, `internalNote` hoặc PII. Quyền đọc object khác quyền export một file hàng nghìn record, và khác quyền truy cập attachment có policy riêng.

### Collection/list

Đừng lấy quyết định `report:list` rồi query `SELECT * FROM reports WHERE tenant_id=...`. Cần lọc tất cả row theo owner/ACL/classification và chỉ những field hợp lệ. Ví dụ SQL cho tập người dùng có quyền đọc một report khi là owner/ACL reader/editor:

```sql
SELECT r.id, r.title, r.status
FROM reports r
WHERE r.tenant_id = :verifiedTenantId
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1 FROM report_acl a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = :verifiedSubjectId
        AND (a.can_read = TRUE OR a.can_update = TRUE)
    )
  )
ORDER BY r.id
LIMIT :limit OFFSET :offset;
```

Đây là **phần predicate object-level minh họa**, chưa tự bao gồm permission `report:list`, clearance, hiệu lực ACL và các quy tắc Deny khác. Service phải chứng minh query được tối ưu tương đương policy; nếu kiểm tra quyền ở tầng application sau khi query, **không được trả raw rows ra ngoài**, và chú ý rò rỉ qua count/pagination/filter/sort trước khi lọc.

### Trường mới mặc định không được tiết lộ

Khi thêm cột `bankAccount` vào bảng reports, response DTO không được tự xuất trường đó. Dùng allowlist cột/serializer có policy; client yêu cầu `?fields=bankAccount` không tự cấp quyền. Dữ liệu dẫn xuất, GraphQL nested fields và CSV export phải áp trường tương ứng ở ranh giới service trả dữ liệu.

## 11. Các service gọi nhau: Đừng nhầm danh tính dịch vụ với quyền của user

Trong hệ thống microservice:

```text
Client → API Gateway → Report API → Billing Service
                        ↘ Export Worker → Object Storage
```

Report API có thể gọi Billing Service qua mạng nội bộ với mTLS hoặc service credential. Credential ấy cho biết **dịch vụ gọi là ai**, chứ không tự chứng minh user Alice có quyền đọc invoice của Bob. Một downstream PEP phải phân biệt:

1. **Caller/service identity:** service A đã được xác thực, có quyền gọi RPC nào?
2. **End-user actor/principal:** Alice có thực sự yêu cầu hành động, hay đây là tác vụ hệ thống tự phát?
3. **Delegated/on-behalf-of authority:** service A có grant/token scope nào cho hành động cụ thể, target tenant/resource?
4. **Resource authorization:** invoice, report hoặc file thật có được đọc/ghi bởi actor/principal trong context đó không?

Một header không đáng tin như `X-User-Id: alice`, `X-Tenant: alpha` do client tự gửi **không đủ làm nguồn** cho các service nội bộ. Nếu gateway/proxy chuyển actor context, phải bảo đảm đường tin cậy: chỉ nhận từ mTLS/attested gateway, header do gateway tự đặt và **loại bỏ hoặc ghi đè header do client giả mạo**; hoặc sử dụng signed assertion/short-lived audience-bound token có xác minh. Service B phải kiểm tra policy ngay tại resource nó sở hữu.

### Trường hợp xử lý hệ thống không có user trực tiếp

Không phải mọi job đều “nhân danh một user”. Một tác vụ retention xóa file quá hạn có thể chạy dưới **system principal** với permission `retention:delete_expired` đã cấp cho workload trong phạm vi xác định. Đây không phải giấy phép bypass cho mọi service account. Policy cần định nghĩa **actor loại service**, action/resource được phép, hạn chế tenant và audit, thay vì mượn token admin cho tiện.

### “Chỉ gọi từ internal network” có đủ không?

Không. Mạng nội bộ hoặc tên service được allowlist chỉ giảm bề mặt tấn công. Một consumer bị chiếm, đường import mới, lỗi cấu hình proxy hoặc SSRF có thể gọi RPC vốn được tin tuyệt đối. Service phải xác thực caller, xác minh audience/scope của credential và enforce theo resource, không dựa vào giả định “đã đi qua gateway”.

## 12. Enforce các luồng tạo, duyệt, hủy và side effect

### Create: quyền trên collection và parent

Đối với `ReportService.create`, chưa có report để đối chiếu `ownerId`. Service cần:

1. Xác minh actor, session, tenant membership và permission `report:create`.
2. Resolve project/folder đích **trong tenant đã xác minh**; kiểm tra permission tạo dưới parent đó.
3. Validate các trường nội dung và quota; không chấp nhận `ownerId`, `tenantId`, `approvedBy` từ client như thuộc tính tin cậy.
4. Trong transaction phù hợp, gán owner/tenant dựa trên context và insert report với trạng thái khởi tạo hợp lệ.
5. Chỉ publish event/workflow sau commit qua outbox hoặc cơ chế tương đương; không phát side effect trước khi biết commit thành công.

```sql
-- Trước đây PEP/PDP đã Permit report:create trên parent P7.
INSERT INTO reports (
  id, project_id, tenant_id, owner_id, title, status, version
)
SELECT
  :serverGeneratedId, p.id, p.tenant_id,
  :verifiedSubjectId, :validatedTitle, 'draft', 1
FROM projects p
WHERE p.id = :resolvedProjectId
  AND p.tenant_id = :verifiedTenantId
  AND (
    p.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1 FROM project_acl a
      WHERE a.project_id = p.id
        AND a.tenant_id = p.tenant_id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_create_report = TRUE
    )
  );
```

Đây là predicate object/parent mẫu; còn cần entitlement `report:create`, dữ liệu parent active và policy khác ở service. **Không bao giờ** coi số dòng insert = 0 là tạo thành công hoặc tự fallback “tạo ở root” nếu actor thiếu quyền parent.

### Approve: Action riêng và tách nhiệm vụ

Một user có `report:update` không tự có `report:approve`. Service `approve` cần kiểm tra người duyệt, trạng thái `submitted`, version hiện tại, policy **maker-checker** hoặc separation of duties (SoD):

```sql
UPDATE reports
SET status = 'approved', version = version + 1,
    approved_by = :verifiedApproverId
WHERE id = :reportId
  AND tenant_id = :verifiedTenantId
  AND status = 'submitted'
  AND created_by_id <> :verifiedApproverId
  AND version = :expectedVersion
RETURNING id, version;
```

Đoạn SQL thực thi một phần SoD nhưng **không tự cấp quyền approve**; PDP phải xác minh permission `report:approve`, quy tắc workflow/clearance, MFA và các Deny trước khi service gọi lệnh. Nếu kết quả conditional write là 0, xử lý conflict/deny an toàn.

### Delete, share, export không được gộp chung update

Không nên có một hàm `execute(action, id, payload)` public chấp nhận mọi action do client đưa nếu mỗi action có chính sách khác nhau. Nếu dùng dispatch chung, phải ánh xạ action từ **command type đã được server kiểm soát**, kiểm tra đúng policy và giới hạn field/side effect theo command.

| Thao tác | Chốt riêng ngoài permission cơ bản |
|---|---|
| **Delete** | Retention/hold, owner, trạng thái, soft/hard delete, version |
| **Share/delegate** | Can-share khác can-read, người nhận, tenant, grant expiry, không khuếch đại quyền |
| **Export** | Permission xuất, mỗi row và field được phép, độ nhạy, job/file/download |
| **Approve** | Workflow state, maker-checker, nghĩa vụ audit và assurance |
| **Transfer owner** | Can-transfer, người nhận hợp lệ, tenant, version, ACL/grant sau transfer |

Với thao tác trên nhiều resource, kiểm tra **từng đối tượng** hoặc query predicate tương đương; không cho một `Permit` trên R42 tự mở quyền với R99.

## 13. Enforce ở worker, event handler và tác vụ bất đồng bộ

Một mẫu lỗi:

```ts
// SAI: consumer tin queue payload do ai cũng có thể tạo hoặc giả mạo.
queue.on("report.export", async job => {
  await db.exportAllReports(job.tenantId);
});
```

Chỉ vì job đến từ hàng đợi không chứng minh user có `report:export` hoặc từng row thuộc quyền. Một worker nên nhận một **job do server phát, có resource scope và actor đáng tin**, rồi đánh giá lại theo chính sách thời điểm thực thi:

```json
{
  "jobId": "exp_opaque_481",
  "requestedBy": "user:alice",
  "tenantId": "alpha",
  "action": "report:export",
  "selectionRef": "server-validated-report-selection",
  "requestedAt": "2026-11-28T09:00:00Z",
  "policyVersion": "report-export-v5",
  "state": "queued"
}
```

`selectionRef` chỉ trỏ tới tập chọn được server validate; **không phải một câu SQL do client tự gửi**. Worker không được dùng quyền của service account để tự export tất cả report trong tenant. Một luồng đề xuất:

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant A as Export API / Service PEP
    participant Q as Queue / Job store
    participant W as Worker / PEP
    participant P as PDP / PIP
    participant D as Data store
    U->>A: Request export với filter/IDs/columns
    A->>P: Kiểm tra report:export + tenant + selection
    P-->>A: Permit/Deny/Indeterminate
    alt Permit
        A->>Q: Lưu job scope do server xác minh
        A-->>U: Job ID
        Q-->>W: Job có nguồn tin cậy
        W->>P: Reauthorize actor/action/object/field theo policy
        P-->>W: Quyền còn hiệu lực và scope
        W->>D: Query/stream chỉ authorized rows/fields
        D-->>W: Dữ liệu đúng scope
        W->>Q: Đánh dấu ready khi file hoàn chỉnh/private
    else Không Permit
        A-->>U: Không tạo file hoặc job trái quyền
    end
```

**Khi quyền thay đổi từ lúc enqueue đến lúc chạy**, phải có chính sách rõ: recheck theo quyền hiện hành hoặc dùng authorized snapshot/grant có thời hạn và phạm vi được duyệt. Với job xử lý theo nhiều trang, mỗi batch phải giữ ranh giới tenant/ACL và chiến lược nhất quán đã cam kết. File partial không được phát ra và phải dọn dẹp khi fail.

### Event không tự chứng minh quyền

Sự kiện `ReportApproved` có thể là **kết quả của một command đã được authorize**, nhưng một consumer khác có side effect mới (ví dụ phát hành invoice) có thể cần kiểm tra thêm policy của nghiệp vụ đó. Thiết kế event contract, producer authentication, signature/identity khi cần, message schema và idempotency. Không để một service tùy ý publish `AdminApproved` rồi consumer tin là đủ permission.

### Retry và idempotency

Worker có thể nhận cùng job/event nhiều lần. **Retry không được bỏ bước kiểm tra quyền** và không được tạo nhiều payment/export/email ngoài ý định. Dùng idempotency key, trạng thái job, transaction/outbox và kiểm tra version phù hợp. Nếu PIP timeout, chuyển trạng thái có thể retry theo chính sách, nhưng **không thực thi side effect khi quyền chưa được xác minh**.

## 14. Kiểm soát lỗi, timeout và chính sách fail closed

Quyết định và lỗi cần có ngữ nghĩa khác nhau:

| Tình huống | Xử lý đề xuất tại service PEP |
|---|---|
| Identity/session không hợp lệ | `Deny`, không đọc/ghi |
| User có role nhưng không đủ quyền trên object | `Deny`, không ghi, không lộ owner/metadata ngoài quyền |
| PIP role/ACL/classification timeout | `Indeterminate` → từ chối an toàn hoặc báo unavailable, không fallback Permit |
| PDP không phản hồi trước deadline | Không chạy side effect, audit lỗi hệ thống nếu có thể |
| Không tìm được resource trong tenant | Không tiết lộ resource tenant khác; xử lý not found/deny phù hợp |
| Resource status/version đổi sau Permit | Conditional write trả 0 → conflict/deny, không tự ghi bỏ predicate |
| Policy response Permit nhưng obligations không thực hiện được | Không trả dữ liệu/commit theo cách bỏ obligation |
| Audit bắt buộc thất bại trước mutation | Không thực hiện mutation theo chính sách fail closed |
| Network lỗi sau DB commit | Không khẳng định thao tác chưa xảy ra; xác minh outcome/idempotency trước retry |
| Token/service credential hết hạn | Không coi “internal caller” là miễn xác thực |
| Cache Permit không còn đúng revision | Recheck/invalidate; không dùng kết quả cũ trái cam kết |

**Fail closed không có nghĩa luôn trả HTTP 403.** `403` biểu diễn quyền bị từ chối; `503` hoặc error code nội bộ có thể phù hợp khi không đánh giá được. Điểm bắt buộc là **không có `Permit` đáng tin thì không thực hiện hành động cần bảo vệ**. Thông điệp client không nên lộ chi tiết như “R99 thuộc Bob” nếu chính sự tồn tại/owner của R99 là bí mật.

### Nghĩa vụ audit và tính nguyên tử

Quyết định `Permit`, bản ghi `UPDATE` thành công, event đã publish và file thực sự tải xuống là những sự kiện **khác nhau**. Log `authz_permit` không được mô tả như một giao dịch đã hoàn tất. Với action nhạy cảm, nên đưa sự kiện nghiệp vụ/audit cần thiết vào cùng transaction khi khả thi, hoặc dùng transactional outbox để phát sau commit; nếu cần audit bất biến độc lập thì thiết kế tương quan và reconciliation. Đừng retry lệnh ghi chỉ vì API mất response mà không có idempotency/version check.

## 15. Cache quyết định và hiệu lực thu hồi trong service

Một service có thể cache role, ACL, resource metadata hoặc PDP decision vì hiệu năng. Nhưng khóa cache chỉ `reportId` là không đủ:

| Dữ liệu cache | Scope/phiên bản cần xem xét | Rủi ro |
|---|---|---|
| Entitlements | Subject + tenant + role revision | Dùng role `editor` của tenant khác hoặc role đã thu hồi |
| Resource metadata | Tenant + type + canonical ID + version | Đọc owner/ACL/status cũ |
| Decision `Permit` | Subject + action + resource + tenant + context/policy revision | Chuyển một Permit từ R42/update sang R99/delete |
| Impersonation/delegation | Actor + principal + grant/session + expiry + audience | Mượn quyền người khác hoặc quyền đã hết hạn |
| Response/query | Tenant + subject + authorized field set + filter | Lộ record/field của user khác qua cache |
| Job/file access | Owner/actor, tenant, job ID, trạng thái và TTL | Tải file sau revoke hoặc cross-tenant |

Khi owner thay đổi, ACL bị thu hồi, tenant switch hoặc MFA hết hạn, một `Permit` có thể không còn hợp lệ. Service cần chiến lược **invalidation, entitlement revision, short TTL, recheck tại critical use** theo cam kết quyền. Nếu một grant có `expiresAt=T`, cache decision không được vượt T; với thu hồi trước hạn cần thêm invalidation/revision hoặc introspection tương ứng.

**Cache là công cụ tối ưu, không phải nguồn thẩm quyền tự quyết định quyền.** Không dùng cached `Permit` làm đường dự phòng vô điều kiện khi nguồn quyền hiện hành không sẵn sàng. Với các tác vụ có tác động cao, chấp nhận từ chối tạm thời thường an toàn hơn sử dụng kết quả stale ngoài cam kết.

## 16. Audit tại service: Ghi quyết định và kết quả thực thi

Service PEP là nơi phù hợp để tạo **bằng chứng tại ranh giới nghiệp vụ**: nó biết action cụ thể, resource đã resolve và kết quả DB/job. Tuy nhiên audit không được biến thành một nguồn lộ dữ liệu khác.

Một event authorization minh họa:

```json
{
  "eventType": "authz.decision",
  "requestId": "req-281",
  "actorId": "user:alice",
  "tenantId": "alpha",
  "action": "report:update",
  "resourceType": "report",
  "resourceId": "R42",
  "policyVersion": "reports-v7",
  "decision": "Permit",
  "reasonCode": "draft_edit_grant",
  "resourceVersionEvaluated": 8
}
```

Sau khi DB cập nhật, một event riêng có thể ghi `operationOutcome=updated`, `newVersion=9`. Nếu conditional update thất bại, ghi `outcome=stale_or_denied` mà không mô tả sai rằng dữ liệu đã thay đổi.

Audit cần:

1. **Ai thực hiện:** actor identity thực, khi có delegation/impersonation thì thêm principal/effective user và grant/session reference theo chính sách.
2. **Điều gì:** canonical action, resource type/ID, tenant, method/use case và request/job correlation ID.
3. **Vì sao:** PDP effect, reason code, policy version, nguồn relation/ACL cần thiết ở mức không lộ bí mật.
4. **Kết quả:** operation thành công/thất bại, DB commit/job/file state ở mức phù hợp; không gọi `Permit` là dữ liệu đã cập nhật.
5. **Khi nào:** timestamps từ server, session/assurance hoặc entitlement revision nếu cần để giải thích quyết định.

Không log credential, access token, OTP, signed URL, raw CSV, PII, password hash hoặc toàn bộ resource payload. Nếu audit bắt buộc không ghi được, policy phải xác định fail closed **trước thao tác** hoặc một phương thức audit/outbox bền vững; không log bí mật ra console để thay thế audit.

### Giám sát bất thường

Các dấu hiệu đáng theo dõi: tăng `Deny`/`Indeterminate` trên service, mismatch tenant/resource, request bypass controller, thất bại điều kiện owner/version, spike export ngoài giờ, nhiều object ID bị dò, worker job thiếu actor scope, quyền bị thu hồi nhưng cache vẫn cho Permit. Dùng alert có độ nhạy phù hợp, giới hạn cardinality của log và kiểm soát quyền truy cập dữ liệu giám sát.

## 17. Ma trận kiểm thử enforce tại service

Thiết lập hai tenant `alpha` và `beta`:

- Alice là `editor` của `alpha`, owner report `R42` trạng thái `draft`.
- Bob là owner `R99` tại `alpha`; Alice không nằm trong ACL của R99.
- `B17` là report `beta`; Alice không có quyền của `beta`.
- `R77` thuộc Alice nhưng ở trạng thái `locked`.
- Một số report có classification `restricted` và trường dữ liệu nhạy cảm.
- Các caller gồm REST, GraphQL, worker, RPC nội bộ và script quản trị.

| ID | Tình huống | Điều cần chứng minh |
|---|---|---|
| S01 | Alice sửa title R42 qua REST, phiên/permission hợp lệ | `Permit`, DB đổi đúng report, version tăng, audit đúng |
| S02 | Alice sửa R99 của Bob cùng tenant | `Deny`, R99 không đổi dù role editor |
| S03 | Alice sửa B17 khác tenant | `Deny`, không đọc/ghi metadata beta |
| S04 | Alice sửa R77 đã locked | Không update do policy/status |
| S05 | User có object ACL đọc R42 nhưng thiếu `report:update` | Không suy read thành write |
| S06 | User có `report:update` nhưng thiếu object ACL | Không được sửa object ngoài scope |
| S07 | Client thêm `{"role":"admin","ownerId":"alice"}` | Service dùng subject/resource đã xác minh, không tin body |
| S08 | REST controller bị bỏ guard nhưng vẫn gọi ReportService | Service PEP tiếp tục chặn R99 |
| S09 | GraphQL mutation gọi cùng ReportService trên R99 | Service chặn giống REST, không bypass |
| S10 | RPC nội bộ gọi ReportService bằng service identity không có user grant | Không tự có quyền user/update |
| S11 | Worker gọi update mà chỉ có job ID/tenant client tự khai | Không có trusted context thì không ghi |
| S12 | Admin tool gọi thẳng repository bỏ ReportService | Architectural test phát hiện đường bypass/không được triển khai public |
| S13 | Check R42 nhưng request body đặt `reportId=R99` | Không ghi R99; ID ghi là canonical ID đã resolve |
| S14 | Owner R42 bị chuyển trước khi SQL update | Conditional write không sửa với owner/version cũ |
| S15 | ACL editor bị thu hồi giữa check và commit | Tuân thủ mô hình consistency/epoch đã công bố, không bỏ guard |
| S16 | Session hết hạn hoặc actor bị khóa | Không tiếp tục update vì cached role |
| S17 | Membership tenant alpha bị thu hồi | Không dùng cached `Permit` quá cam kết |
| S18 | PIP role/ACL timeout | `Indeterminate` → không ghi, phản hồi an toàn |
| S19 | PDP trả Deny nhưng controller bắt exception rồi gọi repository | Không có side effect; test phát hiện fail open |
| S20 | PDP Permit kèm obligation ẩn PII | Response thực không chứa PII, không chỉ gắn flag |
| S21 | Report có field mới `bankAccount` | Serializer allowlist không tự lộ field |
| S22 | `GET /reports` và `count` trên tập có private reports | Chỉ dữ liệu/metadata được phép, không lộ số lượng trái quyền |
| S23 | Batch gồm R42 và R99, chỉ có quyền R42 | Không tác động R99; mode all-or-nothing/partial rõ |
| S24 | Export tạo job đúng quyền nhưng worker dùng truy vấn rộng | File không có record/field ngoài quyền, test worker/DB |
| S25 | User mất quyền trước khi job thực thi | Job xử lý theo chính sách recheck/snapshot, không tự dùng grant cũ |
| S26 | Retry cùng event `ReportApproved` hai lần | Không nhân đôi side effect, vẫn giữ scope và idempotency |
| S27 | GraphQL nested `report.comments` có comment khác ACL | Check thêm quyền object con nếu policy yêu cầu |
| S28 | Token service-to-service đúng mTLS nhưng thiếu audience/scope | Không được thực hiện command bằng service identity |
| S29 | Kẻ gọi giả `X-User-Id`/`X-Tenant-Id` qua API gateway | Header giả không thành trusted context |
| S30 | Connection pool reuse có tenant RLS cũ | Không trả hoặc ghi row của tenant trước |
| S31 | Policy changes nhưng cache Permit vẫn còn | Recheck/invalidate theo policy và độ mới đã định |
| S32 | DB update thành công nhưng audit outcome thất bại | Không báo sai là không commit; có reconciliation/idempotency |
| S33 | Audit bắt buộc thất bại trước mutation | Không mutate nếu policy yêu cầu fail closed |
| S34 | Approver cố duyệt report chính mình tạo | Maker-checker chặn dù có permission approve |
| S35 | Client gọi update để gán `status=approved` hoặc `ownerId=...` | Field allowlist không cho mass assignment |
| S36 | Resource thuộc parent/project khác path đã kiểm tra | Không dùng quyền parent sai để sửa child |
| S37 | Signed URL download của job ở tenant khác | File/job PEP chặn, không coi link/ID là permission |
| S38 | User không có quyền nhưng UI ẩn nút thành công | Direct HTTP/RPC vẫn bị server từ chối |
| S39 | Policy/attribute thiếu dữ liệu nên PDP trả Indeterminate | Không fallback role admin hoặc “thử lại bằng SELECT *” |
| S40 | Thao tác create với body `tenantId=beta` khi context alpha | Server gán đúng tenant/owner từ context, không tạo dữ liệu beta |

**Kiểm thử không nên chỉ nhìn HTTP status code.** Với S02/S03/S04, đọc lại DB để xác nhận row, owner, version **không đổi**. Với S22/S24/S27, kiểm tra **nội dung response/file** và số lượng/metadata thực. Với S14/S15/S31, tạo race/revocation thật. Với S08–S12, chạy cùng use case qua các entry point để chứng minh tất cả đều gặp PEP.

### Unit test mẫu cho quyết định và enforcement service

Các phép kiểm sau dùng các type/hàm ở mục 8. Cú pháp `expect` giả định Jest/Vitest. Mock repository được thiết kế để đếm ghi, nên `Deny` phải bảo đảm không gọi `updateTitleIfAuthorized`:

```ts
const NOW = 1_800_000_000_000;
const ctx: RequestContext = {
  subjectId: "alice",
  sessionValid: true,
  tenantId: "alpha",
  requestId: "req-281",
  nowMs: NOW,
};
const alice: SubjectFacts = {
  id: "alice",
  active: true,
  activeTenantIds: ["alpha"],
  permissionsByTenant: { alpha: ["report:read", "report:update"] },
  clearance: "internal",
};
const r42: Report = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "alice",
  readerIds: [],
  editorIds: [],
  status: "draft",
  classification: "internal",
  title: "Bản nháp",
  version: 8,
};
const r99: Report = { ...r42, id: "R99", ownerId: "bob" };

expect(decideReportAction(alice, ctx, "report:update", r42).effect)
  .toBe("Permit");
expect(decideReportAction(alice, ctx, "report:update", r99).effect)
  .toBe("Deny");
expect(decideReportAction(alice, ctx, "report:update", {
  ...r42, tenantId: "beta",
}).effect).toBe("Deny");
expect(decideReportAction(alice, ctx, "report:update", {
  ...r42, status: "locked",
}).effect).toBe("Deny");
expect(decideReportAction(alice, ctx, "report:update", {
  ...r42, classification: "restricted",
}).effect).toBe("Deny");

let writes = 0;
const testRepo: ReportRepository = {
  findWithinTenant: async (id, tenant) =>
    tenant !== "alpha" ? null :
    id === "R42" ? r42 : id === "R99" ? r99 : null,
  updateTitleIfAuthorized: async input => {
    writes++;
    // Mock có điều kiện; integration test phải kiểm tra SQL thật.
    return input.reportId === "R42" && input.tenantId === "alpha" &&
      input.subjectId === "alice" && input.expectedVersion === 8
      ? { kind: "updated", reportId: "R42", newVersion: 9 }
      : { kind: "no_match" };
  },
};
const testSubjectPip: SubjectPip = {
  loadSubject: async () => alice,
};
const testAudit: AuthorizationAudit = {
  recordAttempt: async () => {},
  recordOutcome: async () => {},
};
const service = new ReportService(testSubjectPip, testRepo, testAudit);

const denied = await service.updateTitle(ctx, "R99", "Trái quyền");
expect(denied.kind).toBe("denied");
expect(writes).toBe(0);

const updated = await service.updateTitle(ctx, "R42", "Đã sửa");
expect(updated).toEqual({ kind: "updated", id: "R42", version: 9 });
expect(writes).toBe(1);

const blockedTenant = await service.updateTitle(
  { ...ctx, tenantId: "beta" }, "R42", "Bỏ qua tenant",
);
expect(blockedTenant.kind).toBe("not_found_or_denied");
expect(writes).toBe(1);
```

Đây là **unit test giả lập repository**, không chứng minh query DB thật có `tenant_id`/ACL hoặc chặn TOCTOU. Integration test cần tạo dữ liệu hai tenant, hai owner, role khác nhau, gọi REST/GraphQL/worker thật, xác nhận không thể vượt quyền ngay cả khi controller bị giả lập không kiểm tra. Một test quan trọng là **phá có chủ đích controller guard** trong môi trường test để thấy service vẫn từ chối; không làm điều đó trên production.

## 18. Bài tập tình huống: Một service, bốn đường gọi

Một nền tảng SaaS có các tenant `north` và `south`:

| Report | Tenant | Owner | Trạng thái |
|---|---|---|---|
| `N-101` | `north` | An | `draft` |
| `N-102` | `north` | Bình | `draft` |
| `N-103` | `north` | An | `locked` |
| `S-201` | `south` | An | `draft` |

An có role `editor` trong `north` nhưng `viewer` trong `south`. `ReportService.updateTitle(id, title)` hiện không nhận subject/tenant context và chạy SQL:

```sql
UPDATE reports SET title = :title WHERE id = :id;
```

Bốn caller dùng chung service:

1. REST controller `PATCH /reports/:id` có middleware kiểm role `editor`.
2. GraphQL mutation `updateReport` chỉ xác thực user.
3. Worker nhận queue payload `{"userId":"an","tenantId":"north","reportId":"N-102"}`.
4. Admin CLI có service credential toàn quyền và gọi thẳng repository.

**Yêu cầu:**

1. Chỉ ra điểm bypass authorization trong từng đường gọi và phân biệt caller authentication với quyền nghiệp vụ.
2. Viết lại chữ ký service nhận context đã xác minh; có được tin `userId` và `tenantId` trong queue không?
3. Với N-101, N-102, N-103 và S-201, điều kiện để An update là gì? Vì sao role editor north không đủ cho tất cả?
4. Thiết kế `decide(subject, report:update, report, context)` theo RBAC/ABAC và ownership/ACL.
5. Viết SQL conditional update theo tenant, owner/ACL, draft và version; giải thích cách nó chặn TOCTOU.
6. Đề xuất cách bảo vệ worker nếu role/ACL của An đổi sau khi enqueue; cách xử lý token service và quyền user nguồn.
7. Thiết kế audit hai bước (`decision` và `operation outcome`) không chứa title nhạy cảm.
8. Lập ít nhất mười ca test gồm success, object khác owner, cross-tenant, locked, GraphQL bypass, queue payload giả, CLI direct DB, PIP timeout, cache stale và concurrent update.

**Gợi ý:** Service là ranh giới không thể bỏ qua, nhưng không tự được tạo context từ dữ liệu client. Report N-101 có thể sửa nếu An có permission phù hợp và là owner, draft; N-102 không có owner/ACL; N-103 bị khóa; S-201 ở tenant khác và role editor north không có giá trị. Mỗi caller phải được xác thực và đi qua service PEP; maintenance bypass nếu có phải là một operation quản trị được kiểm soát riêng. SQL phải giữ tenant/owner-or-ACL/status/version ngay tại commit.

## 19. Checklist áp dụng và ghi nhớ

Trước khi phát hành một chức năng nghiệp vụ:

1. **Xác định action và resource ở service**, không để client chọn tên permission dễ hơn thao tác thực.
2. **Mọi entry point đi qua PEP**, gồm REST, GraphQL, RPC, worker, queue, webhook, CLI và đường quản trị; không có public unsafe shortcut.
3. **Actor/context đáng tin:** identity, tenant, session, role/entitlement có nguồn thẩm quyền, không lấy từ header/body tùy ý.
4. **Có quyền chức năng và quyền object:** role theo tenant, owner/ACL, classification, trạng thái, session assurance và policy Deny được đánh giá cùng nhau.
5. **Dữ liệu trả ra được lọc:** list, search, sort, count, field projection, nested resource và export không tiết lộ dữ liệu ngoài quyền.
6. **Mutation có điều kiện tại DB:** canonical resource ID, tenant, owner/ACL, trạng thái, version được ràng buộc để hạn chế race/TOCTOU.
7. **Create/share/approve/export/delete có policy riêng**, không mượn một `report:update` hoặc `report:read` để cấp tất cả.
8. **Service-to-service không phải trusted-by-default:** caller service phải xác thực, delegation/system permission và resource scope được kiểm tra.
9. **Job/retry bảo toàn scope**, không dùng queue payload tự khai hoặc service account toàn quyền làm quyền của user.
10. **Fail closed và enforce obligations:** `Indeterminate`, timeout, missing attributes, audit/field policy failure không làm side effect không được kiểm chứng.
11. **Cache và thu hồi đúng cam kết:** quyết định phụ thuộc subject/action/resource/tenant/revision, không dùng stale Permit ngoài phạm vi.
12. **Audit decision và outcome riêng**, kiểm tra DB/file/event thực, không ghi credential hoặc nội dung nhạy cảm.
13. **Test nhiều caller và đường lỗi:** hai tenant, nhiều owner, phiên/role bị thu hồi, race, fake headers và direct RPC/worker.

**Ghi nhớ:** **Enforce tại service** là bảo đảm **không một đường gọi nào có thể thực hiện nghiệp vụ được bảo vệ nếu service không có quyết định `Permit` hợp lệ trên đúng subject–action–resource–context**. Gateway, middleware và UI giúp chặn sớm; service PEP bảo vệ use case; repository/DB duy trì điều kiện lúc đọc/ghi; worker và downstream tự bảo vệ ranh giới của mình. Khi tenant, ownership, permission hoặc nguồn dữ liệu không được chứng minh, **không được thực thi bằng quyền mặc định**. Đây là cách thiết kế giữ phân quyền hiệu lực ngay cả khi hệ thống mở rộng API, microservice và tác vụ nền.
