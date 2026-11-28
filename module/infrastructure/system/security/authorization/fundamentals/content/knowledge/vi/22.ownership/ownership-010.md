# Kiểm tra ownership: Xác minh quyền sở hữu trên đúng đối tượng và tenant

Một API có thể xác thực người dùng thành công và xác nhận người đó có role `editor`, nhưng vẫn mắc lỗi nghiêm trọng nếu cho phép sửa **mọi** tài liệu có ID hợp lệ. Chẳng hạn, Alice được sửa báo cáo `R42` do mình sở hữu, rồi thay `R42` trong URL thành `R99` của Bob. Nếu backend chỉ kiểm tra `role=editor` mà không xác minh **người sở hữu thực tế của R99**, Alice có thể sửa dữ liệu ngoài phạm vi. Đây là một dạng **Broken Object Level Authorization (BOLA)**, thường được gọi là **IDOR** khi việc thay định danh làm lộ hoặc thay đổi đối tượng không được phép.

**Kiểm tra ownership** là quá trình lấy quan hệ sở hữu từ **nguồn dữ liệu có thẩm quyền**, gắn với **đúng đối tượng** và **đúng tenant**, rồi dùng quan hệ đó cùng action, permission, trạng thái và ngữ cảnh để quyết định cho phép hay từ chối. Owner là một **thuộc tính hoặc quan hệ dùng cho phân quyền**, chứ không phải giấy phép toàn năng: được sở hữu không tự có quyền phê duyệt, xuất dữ liệu nhạy cảm hay chuyển tài nguyên sang tenant khác.

Bài thuộc chương **Ownership** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung dựa trên mô hình **subject – action – resource – context**, kết hợp RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi ở server, quản lý policy, audit và kiểm thử lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `ownerId`, `createdById`, `assigneeId`, người quản lý nhóm và quan hệ ACL/delegation.
2. Lấy thông tin owner của **resource canonical** từ nguồn tin cậy thay vì tin `ownerId` trong request.
3. Kết hợp điều kiện ownership với permission/role trong tenant, trạng thái tài nguyên, clearance và context.
4. Thiết kế PEP/PDP/PIP xử lý các API đọc, sửa, xóa, tạo, chuyển quyền sở hữu, batch và tài nguyên lồng nhau.
5. Dùng query/conditional write hoặc transaction để tránh lỗi **time-of-check to time-of-use (TOCTOU)**.
6. Kiểm thử trực tiếp BOLA/IDOR, mass assignment, cache sai scope, thay owner đồng thời và các đường thực thi phụ.

## 2. Ownership là quan hệ nào?

Trên một đối tượng `report:R42`, nhiều quan hệ có thể cùng tồn tại:

```text
report:R42
  tenantId       = "alpha"
  ownerId        = "alice"
  createdById    = "bob"
  assigneeId     = "charlie"
  teamId         = "finance"
  status         = "draft"
  classification = "internal"
```

| Khái niệm | Nghĩa | Có phải owner? |
|---|---|---|
| **Owner** | Chủ thể/tổ chức được policy định nghĩa là chủ sở hữu hiện hành | Có, nếu dữ liệu đáng tin và còn hiệu lực |
| **Creator** | Người tạo bản ghi ban đầu, thường là dấu vết kiểm toán bất biến | Không nhất thiết; owner có thể đổi sau khi tạo |
| **Assignee** | Người đang được phân công xử lý | Không; có thể có quyền thao tác riêng |
| **Team member** | Thành viên nhóm liên quan | Không tự thành owner của mọi tài liệu trong nhóm |
| **ACL grantee** | Người được cấp quyền đọc/sửa theo đối tượng | Có quyền theo ACL, không trở thành owner |
| **Delegated reader** | Người được owner hoặc policy ủy quyền đọc | Không; quyền chỉ thuộc phạm vi grant |
| **Tenant admin** | Vai trò quản trị trong phạm vi tenant | Không mặc nhiên owner mọi resource |

Một báo cáo do Bob tạo nhưng được chuyển cho Alice thì `createdById=bob` và `ownerId=alice`. Nếu API tiếp tục dùng `createdById` để kiểm tra sửa, Bob có thể giữ quyền không đúng; Alice lại bị chặn dù là owner hiện hành. Hai trường chỉ tương đương khi hệ thống **bảo đảm bằng invariant** và chưa có tính năng chuyển ownership, không phải mặc định chung.

### Quyền của owner do policy quyết định

Với từng action phải hỏi: **ownership có phải điều kiện cần, điều kiện đủ, hay chỉ là một đường cấp quyền?**

| Action | Vai trò của ownership trong chính sách minh họa |
|---|---|
| `report:read` | Owner có thể là một đường đọc; ACL/nhóm có thể là đường khác |
| `report:update` | Owner + role editor + report còn `draft` |
| `report:delete` | Owner **và** permission delete riêng; có thể bị cấm khi đã publish |
| `report:approve` | Có thể **cấm chính người tạo/owner tự duyệt** theo maker-checker |
| `report:share` | Owner được chia sẻ nếu có permission share, giới hạn người nhận/tenant |
| `report:transfer_owner` | Quyền đặc biệt, cần kiểm tra tenant và người nhận |
| `report:export` | Cần permission export, điều kiện object/field và session assurance |

Vì vậy câu `if (resource.ownerId === user.id) allow()` chỉ an toàn khi policy **thật sự quy định owner là đủ cho đúng action đó** và các điều kiện bắt buộc khác đã được áp dụng.

## 3. Chủ thể, hành động, tài nguyên và ngữ cảnh trong phép kiểm ownership

Xét:

```http
PATCH /api/reports/R42
Authorization: Bearer <verified-token>
Content-Type: application/json

{"title":"Báo cáo điều chỉnh","ownerId":"alice","tenantId":"alpha"}
```

Một quyết định đúng cần:

| Thành phần | Giá trị/nguồn cần xác minh |
|---|---|
| **Subject** | `subject.id` từ phiên/token đã xác thực; trạng thái account và membership |
| **Action** | `report:update` do server ánh xạ từ handler/route, không từ body |
| **Resource** | Report **R42 thật** lấy từ database, gồm ID canonical, `tenantId`, `ownerId`, `status`, `version` |
| **Context** | Tenant đang hoạt động, session validity, assurance, thời gian/policy version |
| **Permission** | `report:update` được cấp trong đúng tenant, có thể qua RBAC/ACL |
| **Điều kiện** | Owner đúng subject, report draft, classification/field policy thỏa |

`ownerId` và `tenantId` trong body **là dữ liệu client tự khai**, không phải bằng chứng. Nếu API nhận hai trường đó và dùng để chứng minh quyền, client có thể mạo nhận mình là owner. Tại server phải resolve resource **bằng ID được yêu cầu** rồi lấy owner từ database hoặc service có thẩm quyền.

Một biểu thức policy:

```text
Permit(subject, report:update, report, ctx) khi:
  authenticated(subject)
  AND subject.active
  AND sessionValid(ctx)
  AND activeMember(subject, ctx.tenantId)
  AND hasPermission(subject, ctx.tenantId, "report:update")
  AND report.id == requestedCanonicalId
  AND report.tenantId == ctx.tenantId
  AND report.ownerId == subject.id
  AND report.status == "draft"
  AND allowedFields(requestedPatch)
  AND policyRequirements(ctx, report) satisfied
  AND không có overriding Deny hay lỗi đánh giá bắt buộc
```

**Authentication** trả lời “ai đang gọi?”, còn **ownership authorization** trả lời “người đó có quan hệ sở hữu phù hợp với **đúng đối tượng này** để làm **hành động này** hay không?”. Một token hợp lệ không thay thế query resource.

## 4. Nguồn có thẩm quyền của ownership

Thông tin sở hữu có thể nằm ở nhiều nơi:

- **Cột `owner_id` trong bảng resource** khi owner là một user.
- **Bảng quan hệ sở hữu** nếu resource có đồng sở hữu, owner là team/project hoặc nhiều loại chủ thể.
- **Service quản lý workflow/assignment** khi owner được chuyển theo vòng đời nghiệp vụ.
- **Quan hệ thừa kế từ parent** nếu policy xác định quyền trên object con dựa vào parent owner.

PIP (Policy Information Point) cần truy vấn nguồn đúng và trả về attribute đã chuẩn hóa, có định danh, tenant và phiên bản cần thiết. PDP không nên dùng bản sao `ownerId` cũ từ frontend hoặc cache không có chiến lược độ mới.

| Nguồn ứng viên | Được dùng làm bằng chứng owner? | Lý do |
|---|---|---|
| Cơ sở dữ liệu resource chính | Có, sau khi kiểm tra record và tenant | Nguồn canonical có thể cập nhật owner hợp lệ |
| Ownership service với giao diện có xác thực | Có, theo hợp đồng và giới hạn consistency | Nguồn có thẩm quyền khi ownership tách service |
| JWT claim `sub` | Dùng làm identity subject | Không chứng minh owner của object cụ thể |
| JWT claim `ownedReportIds` | Chỉ nếu được hệ thống thiết kế làm grant có phiên bản/hạn kiểm soát | Có thể cũ khi owner đổi |
| `ownerId` trong body/header/query | **Không** | Client tự khai hoặc sửa được |
| Kết quả tìm kiếm/cache | Chỉ khi có bảo đảm nguồn, độ mới, tenant và policy tương đương | Có thể stale hoặc thiếu ACL |
| Tên thư mục/đường dẫn từ client | Không trực tiếp | Không chứng minh chủ sở hữu hiện hành |

### Cần biết “ai sở hữu” và “ai có quyền dùng ownership”

Giả sử `ownerId` là mã team `team:finance`, không phải ID người dùng. Điều kiện `report.ownerId == subject.id` sẽ sai về ngữ nghĩa. Policy phải định nghĩa ownership qua thành viên hoặc quản lý team, ví dụ:

```text
isEffectiveOwner(user, report) =
  report.ownerType == "user" AND report.ownerId == user.id
  OR report.ownerType == "team"
     AND activeTeamMember(user, report.ownerId, report.tenantId)
     AND policyAllowsTeamOwnerAction(user, report, action)
```

Không tự coi mọi thành viên team đều có quyền xóa/chuyển owner; hành động nhạy cảm có thể chỉ dành cho team lead hoặc người được chỉ định.

## 5. Resolve đúng resource trước khi xét owner

Một lỗi IDOR điển hình:

```ts
// SAI: ownerId do client gửi, resource thật chưa được xác minh.
if (req.body.ownerId === req.user.id) {
  await reports.update(req.params.id, req.body);
}
```

Ngay cả khi subject được xác thực, request có thể đặt `ownerId` thành chính mình rồi cập nhật report bất kỳ.

Quy trình an toàn:

1. Middleware xác thực subject và xác minh tenant context/membership.
2. Handler xác định action theo route và validate ID ứng viên trong URL.
3. Repository tải **bản ghi canonical** trong tenant đã xác minh, gồm `ownerId`, `status`, `version`; không dùng owner do body gửi.
4. PDP xét permission nghiệp vụ, owner hoặc đường cấp quyền được policy cho phép, các điều kiện ABAC.
5. PEP chặn mọi xử lý khi không có `Permit` hợp lệ; với mutation, giữ các điều kiện quan trọng **ngay lúc ghi**.

```sql
SELECT id, tenant_id, owner_id, created_by_id, status, version
FROM reports
WHERE id = :requestedReportId
  AND tenant_id = :verifiedTenantId;
```

`:verifiedTenantId` lấy từ server-side request context sau khi kiểm tra membership. Nếu ID `42` tồn tại ở hai tenant, query chỉ theo `id=42` là không đủ. Ngay cả UUID khó đoán cũng **không phải cơ chế phân quyền**.

### Resource không tồn tại hay không được phép?

Khi không tìm thấy bản ghi trong tenant hiện hoạt, API có thể trả `404`. Khi tìm thấy nhưng user không đủ quyền, có thể trả `403` hoặc `404` để không tiết lộ sự tồn tại của resource, tùy hợp đồng bảo mật. Quan trọng hơn mã HTTP là **không đọc/ghi hoặc tiết lộ metadata trái quyền**. Tránh response như “Report R99 thuộc Bob, bạn không phải owner” cho người không có quyền biết Bob và R99.

## 6. Kiểm tra ownership cùng với RBAC, ABAC và ACL

Ownership không hoạt động đơn lẻ:

| Tình huống | Role/permission | Owner/quan hệ | Kết quả |
|---|---|---|---|
| Alice là editor và owner report draft tại alpha | `report:update` ở alpha | Đúng | Có thể `Permit` nếu đủ các điều kiện khác |
| Alice là editor alpha nhưng owner report là Bob | `report:update` ở alpha | Sai | `Deny` nếu policy yêu cầu owner |
| Bob là owner report alpha nhưng chỉ viewer, muốn xóa | Không có `report:delete` | Đúng | `Deny` |
| Alice là owner report beta nhưng active tenant alpha | Có role editor ở alpha | Owner đúng ID nhưng sai tenant | `Deny` |
| Alice là owner report đã locked | Có `report:update` | Đúng | `Deny` vì trạng thái |
| Approver nhận report do chính mình tạo | Có `report:approve` | Có thể là owner hiện tại | `Deny` theo maker-checker nếu policy cấm |
| Người được phân công sửa nhưng không là owner | Có quyền sửa qua ACL/assignment riêng | Sai | `Permit` **chỉ nếu policy cho đường đó**, không phải ownership |
| Report restricted, owner không có clearance | Có permission | Đúng | `Deny` do classification |

### Phân biệt đường cấp quyền và ràng buộc bắt buộc

Trong một policy, `owner OR explicitAclWriter` có thể là những **đường cấp** được chấp nhận. Nhưng `sameTenant AND sessionValid AND notLocked` là **ràng buộc bắt buộc** áp dụng cho tất cả đường cấp. Viết biểu thức không đúng dấu ngoặc dễ tạo lỗ hổng:

```text
SAI:
  isOwner OR (hasAcl AND sameTenant AND isDraft)

ĐÚNG theo policy ví dụ:
  (isOwner OR hasAcl) AND sameTenant AND isDraft
```

Tránh tình huống owner vượt mọi hạn chế chỉ vì `OR` được đặt ngoài predicate tenant/status.

## 7. PEP–PDP–PIP–PAP trong kiểm tra ownership

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant I as PIP + resource store
    participant D as PDP
    participant DB as Database
    C->>E: PATCH /reports/R42
    E->>E: Xác thực, action=report:update, tenant context
    E->>I: Resolve R42 trong tenant đã xác minh
    I->>DB: SELECT owner, status, version, tenant
    DB-->>I: Metadata chính thức
    I-->>E: Resource attributes
    E->>D: Decide(subject, report:update, R42, context)
    D-->>E: Permit / Deny / Indeterminate
    alt Permit
      E->>DB: Conditional update theo ID/tenant/owner/status/version
      DB-->>E: Row count / version
      E-->>C: Thành công hoặc conflict nếu điều kiện đổi
    else Không có Permit
      E-->>C: Từ chối; không ghi
    end
```

- **PEP:** nằm ở route/controller/service, chỉ thực thi sau khi quyết định được cấp và đúng resource.
- **PDP:** kiểm tra action, permission, quan hệ owner/ACL, tenant, trạng thái và policy combining.
- **PIP:** lấy owner, tenant, role, membership, classification, session từ nguồn có thẩm quyền; cần schema và độ mới đáng tin.
- **PAP:** định nghĩa hành động nào cần owner, ai có thể chuyển owner, điều kiện quản trị và phiên bản policy.

Nếu PIP lỗi hoặc `ownerId` thiếu/sai kiểu, không được mặc định owner bằng current user. PDP có thể trả `Indeterminate`; **PEP phải fail closed**, không cho phép do hệ thống “không đọc được owner”.

## 8. Ví dụ TypeScript: Quyết định quyền trên đúng owner và object

Mô hình bên dưới có bốn action với các điều kiện khác nhau. Ví dụ giả định adapter PIP đã xác minh identity, phiên, schema subject, role/permission và metadata report ở runtime. Kiểu TypeScript **không tự làm dữ liệu từ JSON/DB trở nên đáng tin**.

```ts
type Action =
  | "report:read"
  | "report:update"
  | "report:delete"
  | "report:transfer_owner";

type Subject = {
  id: string;
  active: boolean;
  memberTenantIds: string[];
  permissionsByTenant: Record<string, Action[]>;
  tokenPermissions: Action[];       // token/client đã được xác minh
  clearance: "standard" | "restricted";
};

type VerifiedSession = {
  subjectId: string;
  valid: boolean;
  activeTenantId: string;
  mfaVerifiedAtMs?: number;         // từ IdP/session authority
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdById: string;
  editorIds: string[];              // ACL từ nguồn có thẩm quyền
  viewerIds: string[];
  status: "draft" | "submitted" | "locked";
  classification: "internal" | "restricted";
  version: number;
};

type Context = { nowMs: number };
type Decision = {
  effect: "Permit" | "Deny" | "Indeterminate";
  reasonCode: string;
  expectedVersion?: number;
};

function hasRecentVerifiedMfa(
  session: VerifiedSession,
  nowMs: number,
  maxAgeMs: number,
): boolean {
  const at = session.mfaVerifiedAtMs;
  return typeof at === "number" && Number.isFinite(at) &&
    Number.isFinite(nowMs) &&
    at <= nowMs && nowMs - at <= maxAgeMs;
}

function decideReportAction(
  subject: Subject,
  session: VerifiedSession,
  action: Action,
  report: Report,
  ctx: Context,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "Deny", reasonCode });
  const uncertain = (reasonCode: string): Decision =>
    ({ effect: "Indeterminate", reasonCode });
  const permit = (): Decision => ({
    effect: "Permit", reasonCode: "authorized",
    expectedVersion: report.version,
  });

  // Kiểm tra các attribute cốt lõi, gồm phân biệt thiếu và có giá trị.
  if (typeof subject.id !== "string" || !subject.id ||
      typeof report.id !== "string" || !report.id ||
      typeof report.tenantId !== "string" || !report.tenantId ||
      typeof report.ownerId !== "string" || !report.ownerId ||
      !Number.isSafeInteger(report.version) || report.version < 0 ||
      !Array.isArray(report.editorIds) ||
      !Array.isArray(report.viewerIds))
    return uncertain("invalid_resource_or_identity_attributes");

  if (!session.valid || !subject.active ||
      session.subjectId !== subject.id)
    return deny("invalid_subject_or_session");
  const tenant = session.activeTenantId;
  if (!Array.isArray(subject.memberTenantIds) ||
      !subject.memberTenantIds.includes(tenant) ||
      report.tenantId !== tenant)
    return deny("tenant_boundary");

  const permissions = subject.permissionsByTenant[tenant];
  if (!Array.isArray(permissions) ||
      !Array.isArray(subject.tokenPermissions))
    return uncertain("permission_attributes_unavailable");
  if (!permissions.includes(action) ||
      !subject.tokenPermissions.includes(action))
    return deny("missing_action_permission");

  if (report.classification !== "internal" &&
      report.classification !== "restricted")
    return uncertain("classification_unavailable");
  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("clearance_required");

  const isOwner = report.ownerId === subject.id;
  const hasEditAcl = report.editorIds.includes(subject.id);
  const hasReadAcl = report.viewerIds.includes(subject.id);

  if (action === "report:read")
    return isOwner || hasEditAcl || hasReadAcl
      ? permit() : deny("no_object_read_grant");

  if (action === "report:update")
    return report.status === "draft" && (isOwner || hasEditAcl)
      ? permit() : deny("not_editable_by_subject");

  if (action === "report:delete")
    return report.status === "draft" && isOwner
      ? permit() : deny("only_owner_can_delete_draft");

  if (action === "report:transfer_owner")
    return isOwner && report.status !== "locked" &&
      hasRecentVerifiedMfa(session, ctx.nowMs, 5 * 60_000)
      ? permit() : deny("transfer_conditions_not_met");

  return deny("unsupported_action");
}
```

### Vì sao kiểm tra nhiều điều kiện?

- `subject.id` và `session.subjectId` phải khớp; không nhận `userId` do body gửi để thay actor.
- `permissionsByTenant[tenant]` chỉ có hiệu lực trong **tenant hiện hành**; `tokenPermissions` bổ sung giới hạn token/client. Trong OAuth thực, scope có thể khác tên permission và cần bảng ánh xạ đã định nghĩa.
- `report.tenantId` được kiểm tra **trước** quan hệ owner và ACL. Owner cùng ID nhưng sai tenant không có quyền.
- `report:read` cho ba đường: owner, editor được cấp ACL, viewer được cấp ACL. `report:update` chỉ chấp nhận owner hoặc editor ACL khi draft. `report:delete` yêu cầu owner **và** permission delete riêng.
- `report:transfer_owner` yêu cầu owner, permission đặc biệt và MFA đủ mới. Hàm này **chưa xem xét người nhận ownership**; handler chuyển owner phải kiểm tra người nhận trước khi ghi.
- `createdById` được lưu để audit nhưng không dùng làm bằng chứng ownership hiện hành. Khi nghiệp vụ maker-checker, phải kiểm tra creator trong action approve riêng, không lấy owner thay thế tùy ý.

Mã còn là ví dụ học tập: nên dùng validator runtime cho **mọi** trường bắt buộc (kể cả trạng thái, clearance, ACL ID và timestamp), kiểm soát freshness/cache và xử lý PIP/PDP timeout thành `Indeterminate`/fail closed. Thông tin `expectedVersion` do PDP trả giúp kết nối với conditional update, nhưng nó **không tự bảo đảm** atomicity nếu repository bỏ điều kiện khi ghi.

## 9. Handler server: Check đúng report, ghi đúng report

Một mẫu lỗi khác là **check một ID nhưng ghi ID khác**:

```ts
// SAI: quyền được kiểm tra trên path R42, thao tác lại dùng body.reportId.
const report = await repo.findById(req.params.reportId);
if (report.ownerId === req.user.id) {
  await repo.update(req.body.reportId, req.body);
}
```

Client có thể đổi `req.body.reportId` thành R99 sau khi vượt qua kiểm tra trên R42. Cần dùng **canonical resource** đã resolve, và bảo vệ điều kiện tại query/transaction:

```ts
// Pseudocode: các helper thuộc framework và hệ thống PIP cụ thể.
async function patchReportHandler(req: HttpRequest) {
  const subject = await loadVerifiedSubject(req);
  const session = await loadVerifiedSession(req);
  const reportId = validateReportId(req.params.reportId);
  const report = await repo.findReportWithinTenant(
    reportId, session.activeTenantId,
  );
  if (!report) return notFoundResponse();

  const decision = decideReportAction(
    subject, session, "report:update", report,
    { nowMs: Date.now() },
  );
  await auditAuthorization({
    subjectId: subject.id, tenantId: report.tenantId,
    reportId: report.id, action: "report:update", decision,
  });
  if (decision.effect !== "Permit")
    return denyOrUnavailable(decision);

  // Chỉ nhận trường mà report:update được sửa.
  const patch = validateEditableReportFields(req.body);
  const updated = await repo.updateDraftReportIfCurrent({
    id: report.id,                // KHÔNG dùng req.body.reportId
    tenantId: report.tenantId,    // KHÔNG dùng req.body.tenantId
    actorId: subject.id,
    expectedVersion: decision.expectedVersion!,
    patch,
  });
  return updated ? okResponse(updated) : conflictResponse();
}
```

Repository tương ứng có thể dùng lệnh có điều kiện:

```sql
UPDATE reports
SET title = :validatedTitle,
    version = version + 1
WHERE id = :resolvedReportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion
RETURNING id, tenant_id, version;
```

**Lưu ý:** query trên chỉ hỗ trợ đường **owner update**. Nếu policy cho phép `editor ACL` sửa, repository phải dùng một predicate quyền ACL **đã được thiết kế và kiểm chứng tương đương**; không nên loại bỏ điều kiện owner mà không thay bằng kiểm tra ACL an toàn. Một ví dụ khi ACL cùng database:

```sql
UPDATE reports r
SET title = :validatedTitle,
    version = r.version + 1
WHERE r.id = :resolvedReportId
  AND r.tenant_id = :verifiedTenantId
  AND r.status = 'draft'
  AND r.version = :expectedVersion
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1 FROM report_acl a
      WHERE a.report_id = r.id
        AND a.tenant_id = r.tenant_id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_update = TRUE
    )
  )
RETURNING r.id, r.version;
```

Hai câu SQL dùng cú pháp PostgreSQL minh họa; trong triển khai thật cần kiểm soát permission `report:update` và tenant membership ở PEP/PDP **trước** lệnh ghi, cùng chiến lược độ mới của ACL khi phân tán. Kiểm tra số dòng cập nhật: **0** không phải thành công; nó có thể là report không tồn tại, sai quyền, đã đổi owner hoặc version, cần trả lỗi phù hợp mà không tiết lộ dữ liệu trái quyền.

### TOCTOU: Owner đổi giữa check và write

```text
T1: Alice là owner R42, PDP trả Permit với version 8.
T2: Admin chuyển R42 sang owner Bob, version thành 9.
T3: Alice cố sửa R42 theo quyết định lúc T1.
```

Nếu câu `UPDATE` chỉ có `WHERE id=R42`, Alice vẫn ghi được. Với `owner_id=Alice` và `version=8` ở predicate, thao tác phải thất bại. Khi ownership/role/ACL được lưu ở **dịch vụ khác**, một transaction database nội bộ không tự bảo đảm tính nguyên tử liên dịch vụ; cần version/revision, cơ chế thu hồi hoặc recheck theo cam kết nhất quán đã xác định.

## 10. Ownership khi tạo mới: Server xác lập owner, không để client tự cấp

Trong thao tác `POST /reports`, resource chưa có ID để kiểm tra owner. Quyền tạo được đánh giá trên **collection/parent** trong tenant đích:

```text
Permit(report:create) khi:
  subject có membership và permission report:create trong tenant đã xác minh
  AND parent/folder/project đích (nếu có) nằm trong tenant đó
  AND subject có quyền tạo dưới parent theo policy
  AND các giới hạn nghiệp vụ/quota/context thỏa
```

Khi insert, owner phải được gán từ ngữ cảnh server hoặc quy tắc nghiệp vụ rõ:

```sql
INSERT INTO reports (
  id, tenant_id, owner_id, created_by_id, title, status, version
)
VALUES (
  :serverGeneratedId,
  :verifiedTenantId,
  :verifiedSubjectId,
  :verifiedSubjectId,
  :validatedTitle,
  'draft',
  1
);
```

Nếu người dùng tạo hộ cho phòng ban, owner có thể là **team** hoặc một người nhận được chỉ định, nhưng chỉ khi có permission **create-on-behalf/assign-owner** phù hợp và đã kiểm tra người nhận thuộc đúng tenant. Không lấy `ownerId` từ request rồi lưu mù quáng. Tránh cho client cập nhật `tenantId`, `ownerId`, `createdById` hoặc `approvedById` qua `PATCH` thông thường.

### Mass assignment và sửa owner gián tiếp

Đoạn mã nguy hiểm:

```ts
// SAI: request có thể chứa ownerId, tenantId, status, approvedById.
await repo.update(reportId, { ...req.body });
```

Nếu người dùng có `report:update` cho phép sửa `title`, họ không được tự thay `ownerId` để chiếm quyền hoặc chuyển owner sang tài khoản khác. Hãy dùng **DTO/allowlist** dành riêng cho từng action, ví dụ `report:update_content` chỉ sửa `title`, `description`, còn `report:transfer_owner` qua endpoint khác. Phân biệt rõ **write field permission** và **ownership transfer permission**.

## 11. Chuyển ownership là hành động đặc biệt

Chuyển owner thay đổi **ai sẽ có quyền trong tương lai**, nên rủi ro cao hơn sửa nội dung. Một API ví dụ:

```http
POST /api/reports/R42/transfer-owner
Authorization: Bearer <verified-token>
Content-Type: application/json

{"newOwnerId":"bob"}
```

Quy trình server:

1. Xác minh actor/session, route action `report:transfer_owner` và resource R42 thật trong tenant đã xác minh.
2. Kiểm tra actor đang là owner hiện hành **hoặc** có quyền transfer được policy cấp riêng; có MFA/step-up/approval nếu bắt buộc.
3. Kiểm tra người nhận Bob **tồn tại, active, là thành viên tenant đích và được phép nhận ownership**; không cho chuyển sang tenant khác nếu không có chính sách cross-tenant riêng.
4. Kiểm tra trạng thái report, hạn chế khi đang khóa/duyệt, và các quy tắc quan hệ cha/nhóm.
5. Thực thi chuyển ownership có điều kiện theo tenant, owner cũ, version và trạng thái; log actor, old/new owner và kết quả commit.
6. Cập nhật/invalidate ACL, grant phụ thuộc owner, cache quyền, index/search và job nếu policy yêu cầu; không để “owner cũ” tiếp tục có quyền chỉ vì dữ liệu cache.

Ví dụ với policy **owner hiện hành tự chuyển**:

```sql
UPDATE reports
SET owner_id = :verifiedNewOwnerId,
    version = version + 1
WHERE id = :resolvedReportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedCurrentOwnerId
  AND status <> 'locked'
  AND version = :expectedVersion
RETURNING id, owner_id, version;
```

Lệnh này **không thay thế** các kiểm tra `report:transfer_owner`, membership người nhận, MFA và quy trình duyệt trước khi ghi. Nếu có chính sách chuyển owner cần sự chấp nhận của người nhận, phải tạo trạng thái `pending_transfer` và chỉ hoàn tất khi người nhận xác nhận qua luồng đáng tin; không giả vờ lệnh `UPDATE` trực tiếp tương đương quy trình hai bên.

### Owner cũ có tiếp tục đọc được không?

Đó là **quyết định chính sách**, không phải hiệu ứng tự động của chuyển owner. Nếu sau chuyển owner cũ chỉ được đọc khi có ACL mới, service phải kiểm tra ACL và không giữ quyền do owner cũ. Nếu muốn owner cũ tiếp tục đọc, hãy tạo grant/ACL có phạm vi, nguồn cấp hợp lệ và thời hạn. `createdById` thường vẫn là owner cũ khi họ chính là người tạo, nhưng **không được dùng creator như đường quyền mặc định** nếu chính sách không cho phép.

### Khi nhiều owner hoặc owner là tổ chức

Hệ thống có thể cho đồng sở hữu, sở hữu bởi team, hoặc quan hệ `project#owner@group`. Lúc đó “transfer” có thể đổi **tập quan hệ** thay vì cột đơn. Cần định nghĩa actor nào được thêm/xóa owner, số owner tối thiểu, quy tắc không để resource mất người quản lý, và điều kiện tenant. Không tự đổi `ownerId` thành mảng rồi coi việc kiểm tra `includes(userId)` là đủ cho mọi action.

## 12. Resource lồng nhau và ownership kế thừa

Xét:

```http
GET    /projects/P7/reports/R42
PATCH  /projects/P7/reports/R42
POST   /reports/R42/comments
GET    /reports/R42/attachments/A9
```

Một lỗi thường gặp là API chỉ kiểm tra owner của `P7` nhưng không xác minh **R42 thật sự thuộc P7**, hoặc chỉ kiểm tra owner của R42 rồi cho truy cập attachment A9 thuộc report khác.

Các bước cần có:

1. Resolve project P7 trong tenant đã xác minh.
2. Resolve report R42 bằng ràng buộc `report.projectId=P7` **và** cùng tenant.
3. Kiểm tra policy có **thừa kế ownership** từ project không. Nếu report có owner riêng, cần kiểm tra owner thực của report theo action.
4. Với comment/attachment, xác minh parent-child relation thật trong database và quyền riêng nếu policy của object con không kế thừa.

```sql
SELECT r.id, r.project_id, r.owner_id, r.tenant_id
FROM reports r
JOIN projects p
  ON p.id = r.project_id
 AND p.tenant_id = r.tenant_id
WHERE p.id = :requestedProjectId
  AND r.id = :requestedReportId
  AND r.tenant_id = :verifiedTenantId;
```

Đây mới là **resource resolution**; còn phải kiểm tra `report:read`/`report:update`, owner/ACL và điều kiện policy. Được sở hữu project không tự động sở hữu report nếu sản phẩm không định nghĩa quan hệ kế thừa.

### Owner của parent khác creator của child

Khi tạo comment dưới R42, người tạo comment có thể là `comment.ownerId`, trong khi quyền đọc comment phụ thuộc cả quyền xem report cha. Người dùng không được đọc R42 không thể lấy comment C9 chỉ bằng cách biết comment ID, trừ khi có chính sách chia sẻ độc lập được chứng minh rõ.

## 13. Danh sách, tìm kiếm, batch và export phải giữ ownership

Đối với `GET /reports`, chỉ kiểm tra quyền `report:list` không đủ. Cần bảo đảm **từng record trong kết quả** được phép đọc:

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
        AND a.can_read = TRUE
    )
  )
ORDER BY r.id
LIMIT :limit OFFSET :offset;
```

Đây là filter minh họa. Nếu còn chính sách classification, group, status hoặc Deny, phải đưa điều kiện tương ứng vào query hoặc quy trình lọc an toàn đã được chứng minh. Kết quả `count`, `search`, `sort` và pagination cũng có thể tiết lộ metadata của record ngoài quyền nếu không cùng scope.

### Batch không được kiểm tra một object rồi cho phép tất cả

```http
POST /api/reports/bulk-delete
Content-Type: application/json

{"ids":["R42","R99","S17"]}
```

Giả sử Alice sở hữu R42, Bob sở hữu R99 và S17 thuộc tenant khác. Nếu API chỉ kiểm tra Alice là owner của **R42 đầu tiên** rồi xóa cả ba ID thì sai.

Hai chính sách thường dùng:

- **All-or-nothing:** chỉ thực hiện khi **tất cả ID** đều được cấp quyền `report:delete`, đúng tenant, đúng owner/ACL và trạng thái hợp lệ; nếu một ID không đủ quyền thì toàn bộ batch không tác động.
- **Authorized subset:** chỉ thao tác trên các object đã được chứng minh đủ quyền, có hợp đồng partial success rõ và không làm lộ sự tồn tại của ID bị từ chối.

Với all-or-nothing phải xử lý ID trùng, ID không tồn tại và race giữa lúc kiểm tra với lúc thực thi. Dùng transaction/locking hoặc câu ghi có điều kiện phù hợp để đạt bảo đảm nguyên tử; **không đếm số request ID thô** khi chúng lặp nhau.

### Export cần quyền chức năng và quyền object

Sở hữu report hoặc có quyền đọc R42 **không đồng nghĩa** được tải file CSV chứa dữ liệu toàn tenant. Với `POST /reports/export`, cần permission `report:export` riêng, lọc tập record theo owner/ACL/tenant, giới hạn trường/PII và session assurance tùy chính sách. Nếu export chạy nền, job phải mang subject/tenant/resource scope đã được xác minh; worker không thể dùng service account để bỏ qua ownership.

### GraphQL và API liên quan

Một root resolver `project` có quyền không có nghĩa nested resolver `project.reports` được tự trả mọi báo cáo. Mỗi resource có boundary khác nhau phải resolve và áp policy tương ứng. Với GraphQL DataLoader/cache, key theo tenant và canonical resource, tránh trả object/authorization result của user khác. Tương tự, endpoint `/users/:id/reports` không được tin `:id` là người gọi mà bỏ qua điều kiện subject/tenant.

## 14. Cache, background job và thu hồi ownership

Quan hệ owner thay đổi theo thời gian. Nếu Alice chuyển R42 cho Bob, cached `Permit` của Alice có thể không còn hợp lệ. Cache authorization phải xét:

| Cache | Ràng buộc tối thiểu cần xem xét | Nếu bỏ qua |
|---|---|---|
| Resource metadata | Resource type, canonical ID, tenant, version | Cache nhầm owner hoặc nhầm tenant |
| Quyết định quyền | Subject, action, tenant, resource, policy version, owner/ACL revision | `Permit` cũ sau chuyển owner |
| Session/role | Subject, tenant, session state, entitlement revision | Dùng role tenant khác hoặc đã bị thu hồi |
| File/job export | Owner của job, tenant, resource scope, hạn dùng | Người không còn quyền tiếp tục tải file |
| Frontend response | User, tenant, visible fields, object version | Hiển thị dữ liệu người khác trong UI |

Độ mới của cache phải đáp ứng **cam kết thu hồi quyền**. Khi owner đổi, có thể vô hiệu cache theo resource/tenant, tăng version/epoch, hoặc recheck tại điểm truy cập nhạy cảm. **Không dùng cached Permit vô hạn** khi ownership/ACL là thuộc tính có thể thay đổi.

### Job nền và thay đổi ownership

```text
T1: Alice là owner R42, tạo job xuất báo cáo.
T2: R42 chuyển owner sang Bob, quyền export của Alice bị thu hồi.
T3: Worker bắt đầu chạy bằng service identity có quyền đọc database.
T4: Alice thử tải file được tạo.
```

Các điểm cần thiết kế rõ:

1. Quyền tạo job tại T1 không đồng nghĩa được quyền xem dữ liệu vô thời hạn.
2. Worker tại T3 phải tuân thủ mô hình recheck/snapshot được chính sách phê duyệt; không tự coi service identity là authorization của Alice.
3. File/job có resource owner và scope riêng; API download tại T4 cần kiểm tra quyền trên **job/file**, tenant và trạng thái quyền theo policy. Nếu dùng signed URL, phải hiểu khả năng tải còn hiệu lực đến hạn nếu không có cơ chế thu hồi đặc biệt.
4. Nếu job bị hủy do không đủ quyền, file partial phải **không thể tải**, cần cleanup và audit.

**Không thể thu hồi bản sao dữ liệu đã tải về máy người dùng** chỉ bằng cách đổi owner trên server. Vì thế chính sách export, phân loại trường, watermark, TTL và giới hạn tải là một lớp quản trị dữ liệu quan trọng.

### Thay owner đồng thời với thao tác khác

Một thao tác chuyển owner và một thao tác sửa nội dung có thể chạy song song. Với ownership trong cùng database, conditional update dựa trên `owner_id` và `version` giúp tránh một số race. Nếu quyền cấp qua nhóm/ACL ở dịch vụ riêng, cần xác định cách đánh giá nhất quán, thời hạn stale và chiến lược invalidate. Cơ chế optimistic concurrency không tự bảo đảm rằng một permission ở hệ thống khác không đổi giữa hai lời gọi.

## 15. Lỗi thiết kế ownership thường gặp

| Sai lầm | Hậu quả | Cách phòng ngừa |
|---|---|---|
| Kiểm tra `ownerId` trong body | Người gọi tự nhận mình là owner | Dùng owner từ resource database |
| Chỉ kiểm tra role hoặc token scope | Editor sửa mọi report | Kết hợp permission với owner/ACL và tenant |
| Dùng `createdById` thay `ownerId` | Creator cũ giữ quyền sau transfer | Phân biệt owner hiện hành và creator |
| Dùng `isOwner || isAdmin` mà không giới hạn tenant | Admin ở tenant B vượt sang tenant A | Ràng buộc tenant cho **mọi** đường cấp quyền |
| Query update chỉ `WHERE id=:id` | TOCTOU, ghi sai record sau check | Conditional write theo tenant, owner/ACL, status, version |
| Check ID ở path, ghi ID ở body | BOLA dù đã có bước kiểm tra ban đầu | Chỉ thao tác canonical resource đã resolve |
| Serializer dùng `{...entity}` | Lộ `ownerId`, dữ liệu nhạy cảm hoặc trường nội bộ | Field-level projection và DTO allowlist |
| Cho `PATCH` thay `ownerId` | Tự chiếm quyền hoặc bỏ quyền của người khác | Transfer endpoint và write field policy riêng |
| Kiểm tra owner của parent mà không verify child relation | Xem/sửa file con thuộc parent khác | Verify parent-child với tenant |
| Batch chỉ kiểm tra ID đầu | Xóa hàng loạt record ngoài quyền | Policy trên từng ID, transaction/scope đúng |
| Cache quyền không xét owner version | Tiếp tục truy cập sau chuyển owner | Cache scope/invalidation/version |
| Owner thiếu/sai schema → cho qua | Fail open khi PIP lỗi | Fail closed, quyết định Indeterminate |
| User là owner nên bỏ qua MFA/classification | Vượt điều kiện ABAC | Ownership không override constraints |
| ID khó đoán được coi là bảo mật | Người biết URL có thể truy cập | Kiểm tra object-level tại server |
| Tên role `superadmin` tự bypass mọi predicate | Lộ dữ liệu cross-tenant | Policy admin có scope, approval/audit |
| Log toàn bộ record khi PDP từ chối | Rò rỉ dữ liệu qua telemetry | Log metadata tối thiểu, không log giá trị nhạy cảm |

### Tư duy “ownership là quyền” có thể sai ở đâu?

Trong một số sản phẩm, creator chính là owner và owner được quyền đọc mọi nội dung **vào lúc tạo**. Nhưng khi chức năng phát triển — chuyển owner, đồng sở hữu, project ownership, tenant administration, thừa kế ACL — quan hệ “từng tạo” không còn đủ. Vì vậy cần **định nghĩa bất biến nghiệp vụ và test hồi quy**, không chỉ đặt tên trường `ownerId` rồi tin toàn bộ hệ thống dùng nó đúng.

## 16. Audit và quản trị policy sở hữu

Một quyết định ownership có thể cần được giải thích sau nhiều tháng. Audit nên ghi:

1. **Identity đã xác minh** của actor, tenant, action, canonical resource type/ID và correlation/request ID.
2. **Đường cấp quyền** được xét: owner, ACL editor, delegated reader hay vai trò quản trị được cấp rõ; policy version và kết quả `Permit/Deny/Indeterminate`.
3. **Resource version** và thông tin thay đổi owner: old/new owner IDs, ai khởi tạo transfer, có approval/acceptance không, commit có thành công không.
4. **Context** cần thiết: trạng thái phiên, assurance đáp ứng hay không, scope tenant, mà không lưu token/MFA secret.
5. **Kết quả thực thi:** thao tác có thực sự update/delete/transfer hay chỉ được phép về lý thuyết; number of affected rows/version mới khi phù hợp.

Không cần log toàn bộ nội dung report hoặc bí mật của đối tượng để chứng minh ownership. Nếu bản thân owner ID là thông tin cá nhân nhạy cảm, cần giới hạn quyền truy cập audit/log và thời gian lưu. Audit của **decision** và audit của **DB commit** là hai sự kiện có thể khác nhau: `Permit` không đồng nghĩa thao tác đã thành công, nhất là khi điều kiện owner/version đổi trước khi ghi.

### Version policy và thay đổi owner model

Khi chuyển từ “một owner là user” sang “owner có thể là team”, phải xem lại:

- Schema và migration: `owner_type`/`owner_id` hoặc bảng quan hệ; unique/ràng buộc tenant.
- Cách tính `isEffectiveOwner` ở từng action; role trong team không tự mở quyền delete/transfer.
- Cache key, version, invalidation khi team membership thay đổi.
- API create/update/transfer, batch, export, search, GraphQL và admin tools.
- Audit và những grant/ACL đã tạo dựa trên owner cũ.
- Bộ test cross-tenant, quyền của creator/assignee, owner chuyển qua lại và đường lỗi.

Nếu thay chính sách để owner tự động được quyền export hoặc share, những owner cũ có thể nhận **quyền mới ngoài dự kiến**. Cần phê duyệt thay đổi, migration quyền khi cần, release theo version và kiểm thử trước khi bật; không tự mở rộng ý nghĩa ownership mà không đánh giá tác động.

## 17. Ma trận kiểm thử ownership và BOLA/IDOR

Chuẩn bị dữ liệu giả định:

- Tenant `alpha` có R42 (owner Alice, `draft`), R99 (owner Bob, `draft`), R77 (owner Alice, `locked`).
- Tenant `beta` có B17 (owner Alice nhưng thuộc tenant khác).
- Alice có `report:read`/`report:update` trong alpha; Bob có các quyền được cấp riêng theo policy; viewer không có `report:update`.
- Một tài nguyên có thể có `editor ACL` hoặc `viewer ACL`; creator và owner đôi khi khác nhau.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| O01 | Alice có permission update và là owner R42 trong alpha | Cho phép nếu report còn draft và session hợp lệ |
| O02 | Alice đổi URL sang R99 của Bob | `Deny`; R99 không thay đổi |
| O03 | Alice gửi `{"ownerId":"alice"}` khi gọi sửa R99 | Không coi body là bằng chứng owner |
| O04 | Alice có role editor alpha nhưng sửa B17 beta | `Deny` vì sai tenant |
| O05 | Alice là owner B17 beta nhưng đang ở alpha | `Deny`, không lấy owner bỏ qua tenant |
| O06 | Owner R42 không có `report:delete` | Không được xóa dù sở hữu |
| O07 | Viewer alpha có object ACL đọc R42, cố update | Không thể dùng permission read thành update |
| O08 | Alice sửa R77 đã `locked` | `Deny` theo trạng thái |
| O09 | Alice được cấp editor ACL cho R99 và có permission update | `Permit` nếu policy cho phép và DB thực thi đúng ACL |
| O10 | Alice có viewer ACL R99, không có editor ACL | Không update R99 |
| O11 | R42 có `createdById=bob`, `ownerId=alice` | Alice được xét theo owner hiện tại; Bob không tự giữ quyền |
| O12 | R42 đổi owner Alice → Bob trước khi Alice ghi | Conditional update/version không cập nhật |
| O13 | API check R42 nhưng body chỉ định `reportId=R99` | Không bao giờ ghi R99 |
| O14 | API tạo mới nhận body `ownerId=bob` mà thiếu quyền create-on-behalf | Không tự đặt owner Bob |
| O15 | API PATCH nhận `tenantId`, `ownerId`, `approvedById` | Các trường không nằm trong allowlist không bị ghi |
| O16 | Chuyển owner R42 sang thành viên tenant khác | Từ chối nếu không có chính sách cross-tenant |
| O17 | Chuyển owner khi thiếu `report:transfer_owner` | Từ chối dù actor đang sở hữu |
| O18 | Chuyển owner khi MFA thiếu hoặc quá cũ | Từ chối/step-up theo hợp đồng, không ghi |
| O19 | Chuyển owner khi version đã đổi | Không báo thành công nếu conditional update thất bại |
| O20 | Owner project P7 yêu cầu report không thuộc P7 | Không coi R42 là child của P7 |
| O21 | Owner R42 truy cập attachment A9 thuộc R99 | Không tự cho phép do chỉ biết ID attachment |
| O22 | Batch có R42 và R99, chỉ Alice sở hữu R42 | Không tác động R99; tuân thủ mode all-or-nothing/partial |
| O23 | Export tất cả report alpha, gồm private của Bob | Không có record/field trái quyền trong file |
| O24 | List/search/count chứa record ngoài ACL của user | Không tiết lộ dữ liệu hoặc metadata ngoài scope |
| O25 | Owner bị chuyển nhưng cache vẫn lưu `Permit` cũ | Áp version/invalidation/độ mới đúng |
| O26 | Session hết hạn, account bị khóa hoặc membership bị thu hồi | Không cấp quyền chỉ vì ownerId còn khớp |
| O27 | PIP thiếu owner/tenant/status hoặc trả sai schema | Fail closed, không đặt owner mặc định bằng subject |
| O28 | Client thử report ID cùng giá trị ở tenant khác | Không cache/resolve nhầm object |
| O29 | GraphQL nested report/comment trả raw owner data | Policy object và field vẫn được áp |
| O30 | Job chạy sau khi owner/ACL đổi | Tuân thủ policy recheck/snapshot; không dùng quyền service account thay user |
| O31 | Bản ghi restricted, Alice owner nhưng clearance thấp | `Deny` theo ABAC |
| O32 | Owner cố approve report do chính mình tạo khi maker-checker cấm | `Deny` theo chính sách SoD |
| O33 | API trả lỗi chứa tên owner của report không được phép | Không tiết lộ metadata trái quyền |
| O34 | Hai yêu cầu update/transfer chạy đồng thời | Không vượt qua kiểm tra owner/version khi commit |
| O35 | Ghi audit bị lỗi ở thao tác cần audit bắt buộc | Áp chính sách fail closed đã duyệt, không lặng lẽ bỏ audit |

### Kiểm tra kết quả thật chứ không chỉ status code

Với mỗi ca, nên xác minh:

1. **HTTP:** status/response không tiết lộ object hoặc owner ngoài quyền.
2. **Database:** row count, owner, tenant, status, version và giá trị cột sau request vẫn đúng.
3. **Side effect:** không tạo file, job, email, event hoặc webhook trái quyền khi trả `Deny`.
4. **Cache:** user/tenant sau khi chuyển ownership không nhận dữ liệu/quyền đã hết hiệu lực.
5. **Audit:** actor, resource, action, decision và kết quả commit được ghi chính xác, không chứa bí mật.

Thử cả các ca **được phép** (positive tests) để bảo đảm test suite không “đạt” chỉ vì implementation luôn từ chối tất cả. Với lỗ hổng BOLA, hai user cùng tenant nhưng owner khác nhau là fixture thiết yếu; chỉ test cross-tenant sẽ bỏ sót rất nhiều lỗi.

## 18. Unit test TypeScript cho ownership policy

Ví dụ sử dụng các kiểu và hàm ở mục 8. Các câu lệnh `expect` giả định Jest/Vitest; đây là kiểm thử logic khi dữ liệu đầu vào đã được xác minh, không phải test tích hợp database.

```ts
const NOW = 1_800_000_000_000;

const alice: Subject = {
  id: "alice",
  active: true,
  memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: [
      "report:read",
      "report:update",
      "report:delete",
      "report:transfer_owner",
    ],
  },
  tokenPermissions: [
    "report:read",
    "report:update",
    "report:delete",
    "report:transfer_owner",
  ],
  clearance: "standard",
};

const session: VerifiedSession = {
  subjectId: "alice",
  valid: true,
  activeTenantId: "alpha",
  mfaVerifiedAtMs: NOW - 60_000,
};

const r42: Report = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "alice",
  createdById: "bob",
  editorIds: [],
  viewerIds: [],
  status: "draft",
  classification: "internal",
  version: 8,
};

const ctx: Context = { nowMs: NOW };

expect(decideReportAction(
  alice, session, "report:update", r42, ctx,
).effect).toBe("Permit");

expect(decideReportAction(
  alice, session, "report:update",
  { ...r42, ownerId: "bob" }, ctx,
).effect).toBe("Deny");

expect(decideReportAction(
  alice, session, "report:update",
  { ...r42, tenantId: "beta" }, ctx,
).effect).toBe("Deny");

expect(decideReportAction(
  alice, session, "report:update",
  { ...r42, status: "locked" }, ctx,
).effect).toBe("Deny");

expect(decideReportAction(
  alice, session, "report:update",
  { ...r42, ownerId: "bob", editorIds: ["alice"] }, ctx,
).effect).toBe("Permit"); // đường editor ACL được policy cho phép

expect(decideReportAction(
  alice, session, "report:delete",
  { ...r42, ownerId: "bob", editorIds: ["alice"] }, ctx,
).effect).toBe("Deny"); // ACL sửa không phải quyền xóa

expect(decideReportAction(
  { ...alice, permissionsByTenant: { alpha: ["report:read"] } },
  session, "report:update", r42, ctx,
).effect).toBe("Deny"); // owner vẫn cần permission update

expect(decideReportAction(
  alice, session, "report:transfer_owner", r42, ctx,
).effect).toBe("Permit");

expect(decideReportAction(
  alice,
  { ...session, mfaVerifiedAtMs: NOW - 10 * 60_000 },
  "report:transfer_owner", r42, ctx,
).effect).toBe("Deny");

expect(decideReportAction(
  alice, session, "report:read",
  { ...r42, classification: "restricted" }, ctx,
).effect).toBe("Deny");

expect(decideReportAction(
  alice, session, "report:update",
  { ...r42, ownerId: "" }, ctx,
).effect).toBe("Indeterminate");
```

### Những test integration không thể thay bằng unit test

Một hàm `decideReportAction` có thể đúng nhưng ứng dụng vẫn lỗi nếu controller không gọi hàm, repository dùng nhầm ID, hoặc SQL bỏ điều kiện owner. Do đó, hãy kiểm tra trực tiếp đường HTTP và database:

```text
Given:
  Alice và Bob ở tenant alpha.
  Alice là owner R42.
  Bob là owner R99.
  Alice có report:update nhưng không có ACL trên R99.

When:
  Alice gửi PATCH /reports/R99
  với body {"title":"Tấn công","ownerId":"alice"}.

Then:
  API không thành công.
  R99.title, R99.ownerId, R99.version không đổi.
  Không có job/event phụ làm thay đổi R99.
  Audit ghi denied authorization cho R99.
```

Test đồng thời nên dùng **hai transaction/request**: request A đọc version cũ, request B chuyển owner và tăng version, request A thử ghi. Kỳ vọng không có cập nhật trái quyền và API trả kết quả phù hợp với optimistic lock, không tự retry bằng quyền cũ.

## 19. Bài tập tình huống: Tài liệu được chuyển quyền

Một ứng dụng quản lý hợp đồng theo tenant có các tài nguyên:

| Contract | Tenant | Owner hiện tại | Người tạo | Trạng thái |
|---|---|---|---|---|
| `C10` | `north` | Mai | Nam | `draft` |
| `C11` | `north` | Nam | Nam | `approved` |
| `C99` | `south` | Mai | Mai | `draft` |

Mai là `editor` ở north, `viewer` ở south. Nam từng tạo C10 nhưng đã chuyển owner sang Mai. Một số API:

```http
GET   /contracts/:id
PATCH /contracts/:id
POST  /contracts/:id/transfer-owner
POST  /contracts/export
GET   /projects/:projectId/contracts/:contractId
```

Developer hiện viết:

```ts
// Cố ý sai để phân tích.
async function updateContract(req: HttpRequest) {
  if (req.user.role !== "editor") return forbidden();
  const ownerId = req.body.ownerId ?? req.user.id;
  if (ownerId !== req.user.id) return forbidden();
  return db.contracts.update(req.params.id, req.body);
}
```

**Yêu cầu phân tích:**

1. Trong mã có những nguồn dữ liệu không đáng tin nào? Vì sao không thể dùng `ownerId` body hoặc role toàn cục để kiểm tra quyền?
2. Mai được sửa C10, C11, C99 trong những điều kiện nào? Phân biệt owner, role theo tenant và trạng thái approved.
3. Nam còn có quyền sửa C10 chỉ vì `createdById=Nam` không? Khi nào ACL/delegation có thể tạo đường quyền riêng?
4. Thiết kế truy vấn load và conditional update để chặn BOLA/IDOR; giữ `tenantId`, `ownerId`, trạng thái và version ở đâu?
5. Endpoint transfer-owner cần permission/điều kiện nào, làm sao xác minh người nhận cùng tenant và ngăn mass assignment?
6. Nếu export C10 và C11 trong một file, quyền object/field cần đánh giá ra sao?
7. Với endpoint lồng `/projects/P7/contracts/C10`, phải chứng minh quan hệ parent-child nào?
8. Hãy lập ít nhất mười test bao gồm owner hiện tại, creator cũ, ACL, sai tenant, role, state, transfer, race, cache và PIP timeout.

**Gợi ý:** Mọi quyết định dựa trên identity/tenant hiện hoạt đã xác minh, contract thật từ database và permission của action trong tenant đó. C10 chỉ có thể sửa nếu Mai có permission, owner/ACL thỏa, draft và những điều kiện khác; C11 owner Nam, đã approved; C99 ở south nên role editor north không có hiệu lực. Tách transfer owner, export và nested resource thành policy riêng. SQL ghi có điều kiện hoặc transaction giúp ngăn trạng thái thay đổi sau khi kiểm tra.

## 20. Checklist triển khai và ghi nhớ

Trước khi đưa endpoint bảo vệ bằng ownership vào production:

1. **Xác thực actor** tại server và ánh xạ action từ route, không tin subject/role do client tự khai.
2. **Resolve đúng resource canonical**, ID, type, tenant, owner và version từ nguồn có thẩm quyền.
3. **Phân biệt owner và creator/assignee/ACL/delegate**, không coi người từng tạo là owner hiện hành nếu dữ liệu có thể được chuyển.
4. **Kiểm tra role/permission trong đúng tenant**, kết hợp ownership với các điều kiện bắt buộc như session, classification, trạng thái, Deny.
5. **Không cho tự sửa owner** qua DTO update thông thường; transfer-owner có permission, kiểm tra người nhận, ràng buộc tenant và audit riêng.
6. **Giữ ID/tenant/owner/ACL/status/version khi ghi**, tránh TOCTOU và check ID khác với update ID.
7. **Kiểm tra mọi resource boundary** ở parent-child, list, batch, search, export, GraphQL, job và download.
8. **Quản lý cache/thu hồi** khi owner, role, ACL, session hoặc policy thay đổi; không tin quyết định cũ vô thời hạn.
9. **Fail closed** khi thiếu owner/tenant/permission attribute hoặc PIP/PDP lỗi; không mặc định owner là current user.
10. **Kiểm thử cả Permit lẫn Deny** với hai user cùng tenant, hai tenant khác nhau, quyền creator/owner và các thao tác đồng thời.
11. **Audit decision và commit riêng**, không log nội dung nhạy cảm; chứng minh điều gì đã được cấp quyền và điều gì thật sự được thực hiện.
12. **Rà soát thay đổi policy/schema** khi thêm đồng sở hữu, owner nhóm, quyền quản trị hoặc transfer, tránh mở quyền cho dữ liệu cũ ngoài ý định.

**Ghi nhớ:** **Ownership là một quan hệ trên tài nguyên cụ thể**, không phải vai trò toàn cục và không tự tạo mọi permission. Kiểm tra an toàn luôn dựa trên **owner hiện hành từ nguồn tin cậy**, **đúng resource và tenant**, kết hợp action, RBAC/ABAC, ACL, session và trạng thái. PEP chỉ thực thi khi PDP có `Permit` đáng tin; database phải giữ những điều kiện quan trọng ngay lúc ghi. Đây là ranh giới cốt lõi để chặn việc thay ID, tự khai owner hoặc tận dụng quyền cũ nhằm đọc/sửa đối tượng của người khác.
