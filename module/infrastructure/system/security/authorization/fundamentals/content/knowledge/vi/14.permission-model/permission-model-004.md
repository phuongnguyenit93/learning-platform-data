# Permission theo API: Ánh xạ endpoint thành quyền nghiệp vụ rõ ràng

Một API có thể xác thực người gọi rất tốt nhưng vẫn phân quyền sai nếu chỉ hỏi “người này đã đăng nhập chưa?” hoặc “người này có vai trò `editor` không?”. Endpoint đọc, sửa, phê duyệt, xuất dữ liệu và xóa tác động đến những quyền khác nhau. Ngay cả khi hai API dùng cùng phương thức HTTP, chúng có thể cần những quyền nghiệp vụ hoàn toàn khác nhau.

**Permission theo API** là cách xác định **hành động được bảo vệ** ở mỗi điểm vào của hệ thống, ánh xạ hành động đó thành một permission có tên và kiểm tra permission cùng với **chủ thể (subject), tài nguyên (resource), ngữ cảnh (context)** trước khi thực thi. Mô hình này giúp các nhóm phát triển biết một route mới cần quyền gì, quản trị viên biết role nào được cấp quyền nào, và kiểm thử biết chính xác điều gì phải được cho phép hoặc từ chối.

Bài học thuộc chương **Permission model** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Chúng ta thiết kế quyền theo API trên nền RBAC, ABAC, quyền cấp đối tượng và tenant, đặt kiểm tra ở server, quản lý policy, ghi audit và kiểm thử những lỗi truy cập như IDOR/BOLA và broken function level authorization.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **endpoint**, **HTTP method**, **business action**, **permission**, **role** và **OAuth scope**.
2. Xây dựng permission catalog cùng bảng ánh xạ route → action → resource, tránh tên quyền mơ hồ hoặc quá rộng.
3. Xác định các quyền phù hợp cho API đọc một đối tượng, danh sách, tạo mới, cập nhật, phê duyệt, xóa, xuất dữ liệu và thao tác hàng loạt.
4. Kết hợp kiểm tra permission với **tenant, ownership/ACL, thuộc tính và trạng thái tài nguyên** để đưa ra quyết định trên đúng đối tượng.
5. Thiết kế PEP tại server và bảng route policy với nhánh mặc định từ chối khi thiếu khai báo hoặc thiếu dữ liệu.
6. Kiểm thử toàn bộ route và các đường thực thi phụ, đồng thời theo dõi thay đổi permission bằng version, audit và kiểm thử hồi quy.

## 2. Đặt tên permission theo hành động nghiệp vụ

Permission thường có dạng `<resource>:<action>`, ví dụ `report:read` và `report:approve`. Cú pháp này chỉ là quy ước; điều quan trọng là **ngữ nghĩa và phạm vi của từng quyền phải được định nghĩa nhất quán**.

| Khái niệm | Ví dụ | Vai trò trong hệ thống |
|---|---|---|
| HTTP endpoint | `PATCH /api/reports/:id` | Điểm vào của giao thức HTTP |
| Business action | “Sửa nội dung báo cáo” | Ý nghĩa thực sự của thao tác |
| Permission | `report:update` | Khả năng thực hiện một action trên loại tài nguyên được định nghĩa |
| Role | `editor` | Tập permission được gán cho subject theo phạm vi |
| OAuth scope | `reports.write` | Giới hạn năng lực token/client đã được ủy quyền |
| Resource | Báo cáo `R42` | Đối tượng cụ thể mà quyết định áp dụng |
| Context | Tenant hiện hoạt, MFA, trạng thái session | Điều kiện trong thời điểm request |

Một role có thể cấp nhiều permission; một permission có thể nằm trong nhiều role. Nhưng **có permission không có nghĩa được thực hiện action trên mọi đối tượng**. Ví dụ, `report:update` vẫn phải kiểm tra xem tài liệu có thuộc tenant và quyền sở hữu của người dùng, cũng như có còn sửa được hay không.

**HTTP method không phải permission.** Cùng là `POST`, các endpoint có thể làm những việc rất khác nhau:

```http
POST /api/reports                     # report:create
POST /api/reports/R42/approve         # report:approve
POST /api/reports/R42/share           # report:share
POST /api/reports/export              # report:export
POST /api/reports/bulk-delete         # report:delete trên nhiều đối tượng
```

Nếu chỉ có một quyền `reports:write` áp dụng cho mọi request `POST`, người dùng được tạo báo cáo có thể vô tình được phê duyệt hoặc xuất dữ liệu. Cần chọn độ chi tiết theo rủi ro và nghiệp vụ, không máy móc tạo permission mới cho mọi URL không có sự khác biệt thực chất.

## 3. Lập bảng ánh xạ endpoint → permission → tài nguyên

Giả sử hệ thống quản lý báo cáo nhiều tenant. Bước thiết kế đầu tiên là lập bảng **mọi endpoint liên quan tới dữ liệu bảo vệ** và xác định action tại server:

| Endpoint | Permission cần có | Resource/đích của quyết định | Điều kiện bổ sung điển hình |
|---|---|---|---|
| `GET /reports` | `report:list` | Tập báo cáo có thể nhìn thấy | Lọc từng đối tượng theo tenant, ACL/visibility, classification |
| `GET /reports/:id` | `report:read` | Báo cáo có ID thật trong database | Tenant, owner/ACL, clearance |
| `POST /reports` | `report:create` | Collection báo cáo trong tenant đã xác minh | Membership; server gán tenant và owner |
| `PATCH /reports/:id` | `report:update` | Báo cáo hiện có | Owner/assignment, trạng thái `draft`, field allowlist |
| `POST /reports/:id/approve` | `report:approve` | Báo cáo cần duyệt | Role approver, trạng thái `submitted`, maker-checker |
| `POST /reports/:id/share` | `report:share` | Báo cáo và người/nhóm nhận quyền | Có quyền chia sẻ và được phép mở phạm vi cho người nhận |
| `POST /reports/export` | `report:export` | Tập bản ghi và trường được xuất | MFA, giới hạn đối tượng/trường, kích thước |
| `DELETE /reports/:id` | `report:delete` | Báo cáo hiện có | Quyền xóa riêng, trạng thái, audit |
| `POST /reports/bulk-delete` | `report:delete` | **Từng** báo cáo trong batch | Mỗi đối tượng phải được cho phép; policy batch rõ ràng |
| `GET /reports/:id/audit` | `audit:read` | Nhật ký của báo cáo | Quyền xem audit, phạm vi tenant và dữ liệu nhạy cảm |

Đừng tự động ánh xạ `GET /reports` thành `report:read` mà không cân nhắc. **List** có thể làm lộ tên, số lượng hay metadata của nhiều báo cáo. Một số hệ thống gộp quyền list/read nhưng vẫn phải lọc tập kết quả theo từng bản ghi; một số hệ thống tách riêng `report:list` để quản lý rủi ro tốt hơn. Hãy chọn có chủ đích và ghi lại trong catalog.

### Đường vào mới phải có permission

Khi nhóm phát triển thêm `POST /reports/:id/publish`, phải xác định rõ đây là `report:publish` hay một action nghiệp vụ đã có ngữ nghĩa tương đương. Nếu chưa có policy, **mặc định từ chối**, không cho phép vì người dùng “có thể update”. Một route mới thiếu metadata permission phải bị chặn ở runtime hoặc bị cơ chế kiểm tra cấu hình ngăn đưa vào phục vụ.

## 4. Thiết kế permission catalog và role matrix

**Permission catalog** là danh mục chuẩn cho các quyền mà hệ thống hiểu. Mỗi quyền nên có:

- **Tên duy nhất và ổn định:** ví dụ `report:approve`; tránh nhiều tên khác nhau cho cùng một hành động mà không có lý do.
- **Mô tả nghiệp vụ:** quyền cho phép hành động gì, không bao gồm những hành động gì.
- **Loại resource và phạm vi:** báo cáo, collection, audit, tenant; quyền toàn hệ thống hay trong một tenant.
- **Điều kiện bắt buộc:** ownership/ACL, trạng thái, clearance, MFA hoặc separation of duties.
- **Ảnh hưởng/độ nhạy cảm:** xem, xuất hàng loạt, sửa quyền chia sẻ, xóa có mức tác động khác nhau.
- **Chủ sở hữu policy và phiên bản:** ai có quyền duyệt thay đổi và test nào phải đi cùng.

Ví dụ bảng RBAC minh họa **chỉ phần permission**, chưa quyết định quyền trên tài nguyên cụ thể:

| Role trong tenant | `report:list/read` | `report:create` | `report:update` | `report:approve` | `report:export` | `report:delete` |
|---|---|---|---|---|---|---|
| `viewer` | Có | Không | Không | Không | Không | Không |
| `editor` | Có | Có | Có điều kiện | Không | Không | Không |
| `approver` | Có | Không | Không | Có điều kiện | Không | Không |
| `auditor` | Có điều kiện | Không | Không | Không | Có điều kiện | Không |
| `tenant_owner` | Theo policy riêng | Theo policy | Theo policy | Theo policy | Theo policy | Theo policy |

Không mặc nhiên hiểu `tenant_owner` là toàn quyền; quyền của role cấp cao vẫn cần mô tả chính xác. Một quyền có điều kiện trong bảng có nghĩa **role tạo cơ sở xét cấp quyền**, còn quyết định cuối phải kiểm tra tài nguyên và ngữ cảnh.

### Kết hợp role, permission, scope và điều kiện

Một quyết định cho `report:update` có thể được biểu diễn:

```text
Permit chỉ khi:
  subject đã xác thực và account/session còn hiệu lực
  AND subject có membership trong active tenant
  AND token/client được ủy quyền thực hiện phạm vi ghi phù hợp
  AND role/ACL cấp permission report:update trong active tenant
  AND resource.kind == report và resource.tenantId == active tenant
  AND subject sở hữu hoặc được phân công sửa đúng resource
  AND resource.status cho phép sửa
  AND không có policy Deny ưu tiên hoặc lỗi đánh giá bắt buộc
Ngược lại: không thực hiện.
```

**Scope** và **permission nghiệp vụ** không nhất thiết có ánh xạ 1:1. Scope OAuth giới hạn **client/token được gọi ở mức nào**, còn permission thuộc về chính sách của subject trên resource. Một client có scope `reports.write` có thể được gọi API ghi, nhưng user vẫn phải được kiểm tra có `report:update` hay không; ngược lại user có role editor nhưng token chỉ có quyền đọc cũng không được ghi.

Ở cơ chế service-to-service, cần xác định hành động nào service được thực hiện bằng **danh tính service**, và hành động nào phải giữ **quyền của người dùng ủy quyền**. Không dùng token service có quyền rất rộng để âm thầm nâng quyền người dùng.

## 5. Permission theo API không thay thế cấp quyền theo đối tượng

Endpoint được bảo vệ bởi permission phù hợp mới là **cổng thứ nhất**. Bên trong, PDP còn phải kiểm tra **resource thực tế**:

| Tình huống | Kết quả kiểm tra permission | Quyết định cuối |
|---|---|---|
| Alice là editor tenant A, sửa report do Alice sở hữu, `draft` | `report:update` hợp lệ | `Permit` nếu đủ các điều kiện |
| Alice là editor tenant A, sửa report tenant B | `report:update` hợp lệ trong A | `Deny` vì tenant B |
| Alice là editor tenant A, sửa report của Bob nhưng không được phân công | `report:update` hợp lệ | `Deny` vì sai đối tượng |
| Alice là editor và owner nhưng report đã `locked` | `report:update` hợp lệ | `Deny` do trạng thái |
| Bob chỉ có role viewer, gửi request approve | Không có `report:approve` | `Deny` trước khi nghiệp vụ chạy |
| Alice được duyệt nhưng là người tạo chính report | `report:approve` hợp lệ | `Deny` theo quy tắc maker-checker |
| Hệ thống không tải được `resource.tenantId` | Permission RBAC có thể hợp lệ | Không thể xác minh quyền; fail closed |

Đây là điểm khác nhau giữa **Broken Function Level Authorization (BFLA)** — gọi chức năng/API không được cấp quyền — với **Broken Object Level Authorization (BOLA/IDOR)** — thao tác đối tượng không được phép dù endpoint có thể hợp lệ. API an toàn phải kiểm tra cả hai.

### Trường dữ liệu cũng có permission

Quyền `report:read` có thể chỉ cho phép xem `title`, `status`; trường `salary` hoặc `customerIdentity` có thể cần clearance riêng. Với `PATCH`, client không được tự thay `tenantId`, `ownerId`, `approvedBy` hoặc `classification` nếu action không cho phép. Đừng mass-assign toàn bộ request body vào database.

Một thao tác duyệt có thể cần `report:approve`; nó không nên được thực hiện bằng cách gửi `PATCH {"status":"approved"}` nếu `report:update` vốn chỉ cho phép sửa tiêu đề/nội dung. Hãy dùng danh sách trường được sửa và API nghiệp vụ riêng cho chuyển trạng thái có rủi ro.

## 6. Bảo vệ API bằng PEP–PDP–PIP–PAP

Kiến trúc chia trách nhiệm giúp nhất quán giữa nhiều route:

- **PEP – Policy Enforcement Point:** điểm thực thi tại middleware/handler/service, chặn mọi thao tác nếu không nhận quyết định `Permit` hợp lệ.
- **PDP – Policy Decision Point:** nhận subject, action, resource và context; kết hợp policy để quyết định quyền.
- **PIP – Policy Information Point:** truy vấn role/permission, tenant membership, owner, trạng thái, classification và các attribute từ nguồn có thẩm quyền.
- **PAP – Policy Administration Point:** quản lý danh mục permission, quan hệ role–permission và policy, cùng quy trình thay đổi/phiên bản.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant I as PIP / trusted data
    participant D as PDP
    participant S as Storage

    C->>E: POST /reports/R42/approve
    E->>E: Xác thực và ánh xạ report:approve
    E->>I: Lấy report metadata và role/tenant đáng tin
    I->>S: Truy vấn report, membership, trạng thái
    S-->>I: Dữ liệu hiện hành
    I-->>E: Subject + resource attributes
    E->>D: decide(subject, report:approve, R42, context)
    D-->>E: Permit / Deny / Indeterminate
    alt Permit
      E->>S: Approve có điều kiện tenant, status, version
      E-->>C: Kết quả thực thi
    else Deny hoặc Indeterminate
      E-->>C: Từ chối; không ghi
    end
```

Một số kiến trúc để PDP **tự** gọi PIP và chỉ nhận các ID từ PEP, thay vì PEP tải attribute rồi truyền tới PDP như sơ đồ. Cả hai cần kiểm tra dữ liệu nguồn, độ mới, schema và phạm vi tenant; client không được tự khai điều kiện cấp quyền.

### Thời điểm kiểm tra quyền

1. **Route admission:** người gọi đã xác thực, action được registry công nhận, scope/token cho phép gọi nhóm chức năng này.
2. **Resource resolution:** nạp resource đúng ID, loại, tenant, owner, trạng thái từ server; với create/list cần giải quyết collection/parent/tập bản ghi.
3. **Policy decision:** kiểm tra permission RBAC/ACL và điều kiện ABAC; mặc định từ chối khi không có `Permit`; chặn khi có `Deny` hoặc lỗi bắt buộc.
4. **Enforcement:** chỉ thực thi đúng đối tượng đã kiểm tra, giữ các điều kiện quan trọng ngay khi ghi; audit decision và kết quả thao tác.

## 7. Ví dụ TypeScript: permission catalog và decision trên server

Đoạn mã dưới đây minh họa permission catalog dùng chung cho các endpoint. Nó giả định subject và resource được nạp từ nguồn tin cậy ở server và đã **validate runtime**; dữ liệu mạng/token không được ép kiểu rồi tin tưởng trực tiếp.

```ts
type Permission =
  | "report:list"
  | "report:read"
  | "report:create"
  | "report:update"
  | "report:approve"
  | "report:export"
  | "report:delete";

type Role = "viewer" | "editor" | "approver" | "auditor";

// Mỗi role có tập permission nghiệp vụ trong một tenant.
const rolePermissions: Record<Role, readonly Permission[]> = {
  viewer: ["report:list", "report:read"],
  editor: ["report:list", "report:read", "report:create", "report:update"],
  approver: ["report:list", "report:read", "report:approve"],
  auditor: ["report:list", "report:read", "report:export"],
};

type Subject = {
  id: string;
  active: boolean;
  activeTenantId: string;            // lấy từ session đã xác minh
  memberTenantIds: string[];         // từ entitlement/membership service
  rolesByTenant: Record<string, Role[]>;
  tokenPermissions: Permission[];    // quyền token/client đã được xác minh
  clearance: "standard" | "restricted";
};

type Report = {
  id: string;
  tenantId: string;                  // lấy từ DB/resource service
  ownerId: string;
  createdById: string;               // người tạo, có thể khác owner hiện tại
  visibleToTenant: boolean;
  classification: "public" | "restricted";
  status: "draft" | "submitted" | "approved" | "locked";
  version: number;
};

type ResourceTarget =
  | { kind: "collection"; tenantId: string }
  | { kind: "report"; report: Report };

type Context = {
  sessionValid: boolean;
  mfaVerifiedAtMs?: number;          // từ session/identity service tin cậy
  nowMs: number;                     // từ clock phía server
};

type Decision = {
  effect: "Permit" | "Deny";
  reasonCode: string;
};

function decide(
  subject: Subject,
  permission: Permission,
  target: ResourceTarget,
  context: Context,
): Decision {
  const deny = (reasonCode: string): Decision => ({ effect: "Deny", reasonCode });
  const permit = (): Decision => ({ effect: "Permit", reasonCode: "granted" });

  if (!context.sessionValid || !subject.active) return deny("invalid_identity");
  const tenant = subject.activeTenantId;
  if (!subject.memberTenantIds.includes(tenant)) return deny("not_tenant_member");
  if (target.kind === "collection" && target.tenantId !== tenant)
    return deny("tenant_boundary");
  if (target.kind === "report" && target.report.tenantId !== tenant)
    return deny("tenant_boundary");

  // Token/client không được vượt giới hạn năng lực đã cấp.
  if (!subject.tokenPermissions.includes(permission))
    return deny("missing_token_permission");

  const roles = subject.rolesByTenant[tenant];
  if (!Array.isArray(roles)) return deny("missing_role_attributes");
  const effective = new Set<Permission>(
    roles.flatMap(role => rolePermissions[role] ?? []),
  );
  if (!effective.has(permission)) return deny("missing_role_permission");

  // Các quyền collection cần đánh giá trong phạm vi collection.
  if (target.kind === "collection") {
    return permission === "report:list" || permission === "report:create"
      ? permit()
      : deny("resource_required");
  }

  const report = target.report;
  if (permission === "report:list" || permission === "report:create")
    return deny("collection_required");

  // Ràng buộc ABAC áp dụng trước quyết định cho phép.
  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("insufficient_clearance");

  const visible = report.ownerId === subject.id || report.visibleToTenant;
  if (permission === "report:read") {
    return visible ? permit() : deny("not_visible");
  }

  if (permission === "report:update") {
    const canUpdate = roles.includes("editor") &&
      report.ownerId === subject.id &&
      report.status === "draft";
    return canUpdate ? permit() : deny("not_editable_by_subject");
  }

  if (permission === "report:approve") {
    const canApprove = roles.includes("approver") &&
      report.createdById !== subject.id &&
      report.status === "submitted";
    return canApprove ? permit() : deny("approval_conditions_not_met");
  }

  if (permission === "report:export") {
    const mfaAt = context.mfaVerifiedAtMs;
    const recentMfa = mfaAt !== undefined && mfaAt <= context.nowMs &&
      context.nowMs - mfaAt <= 5 * 60_000;
    return visible && roles.includes("auditor") && recentMfa
      ? permit()
      : deny("export_conditions_not_met");
  }

  // Chưa định nghĩa điều kiện report:delete: không tự cho phép.
  return deny("no_explicit_delete_policy");
}
```

**Các giả định của ví dụ:**

- `tokenPermissions` là danh sách khả năng token được xác minh đã ánh xạ vào permission nghiệp vụ. Trong OAuth thực, scope có thể đặt tên khác và cần một bảng ánh xạ rõ ràng; không mặc nhiên coi chúng giống nhau.
- `report:list` tại collection chỉ cho phép gọi API liệt kê; **từng bản ghi vẫn phải được lọc theo policy đọc**. `report:export` trên một record được minh họa để kiểm tra quyền và MFA, còn export nhiều record phải áp dụng chính sách trên từng phần tử/tập dữ liệu.
- Với `report:delete`, tuy role không có quyền trong bảng, nhánh cuối vẫn trả `Deny`. Nếu sau này một role được bổ sung delete permission, cần triển khai quy tắc rõ ràng để thực sự cấp quyền; không được coi permission RBAC đơn lẻ là đủ.
- Mã cố ý không dùng `admin:*` hoặc “nếu không khớp thì cho qua”. Khi policy/resource mới được thêm, đường chưa cấu hình bị từ chối theo **default deny**.
- Nếu thiếu/sai kiểu attribute, PIP bị timeout hoặc PDP bị lỗi, lớp tích hợp cần trả kết quả không cho phép thực thi (ví dụ `Indeterminate` rồi PEP fail closed). Không đặt mặc định `active=true` hoặc `classification=public` khi không đọc được nguồn.

## 8. Route registry: tránh quên kiểm tra permission

Một mẫu hữu ích là gắn mỗi route với action và cách xác định resource **ngay tại thời điểm đăng ký route**. Các route không có metadata hoặc chưa được policy catalog hỗ trợ phải bị chặn.

```ts
// Bảng mô tả route; handler/framework cụ thể nằm ngoài ví dụ.
type RoutePolicy = {
  method: "GET" | "POST" | "PATCH" | "DELETE";
  path: string;
  permission: Permission;
  target: "collection" | "report";
};

const routePolicies: readonly RoutePolicy[] = [
  { method: "GET", path: "/reports", permission: "report:list", target: "collection" },
  { method: "GET", path: "/reports/:id", permission: "report:read", target: "report" },
  { method: "POST", path: "/reports", permission: "report:create", target: "collection" },
  { method: "PATCH", path: "/reports/:id", permission: "report:update", target: "report" },
  { method: "POST", path: "/reports/:id/approve", permission: "report:approve", target: "report" },
  { method: "POST", path: "/reports/export", permission: "report:export", target: "collection" },
];

// Chính sách export collection cần được định nghĩa riêng và kiểm tra từng
// report/trường được xuất, không dùng nhánh collection Permit của decide().
// Nếu registry không có entry cho route, middleware bắt buộc từ chối.
```

Bảng trên chỉ là **mô tả ánh xạ**, chưa phải middleware có thể chạy độc lập. Khi triển khai, phải kiểm tra:

1. Route thực tế có được ánh xạ với **đúng** method và action, không nhầm `approve` thành `update`.
2. Route dùng **đúng** target loader (collection hay đối tượng), nạp dữ liệu tenant, owner và trạng thái từ nguồn tin cậy.
3. Kiểm tra quyền diễn ra trong **mọi** đường thực thi, kể cả GraphQL resolver, RPC, job nền, handler sự kiện và API quản trị.
4. Không có route được truy cập nếu không có khai báo quyền hợp lệ; có thể dùng test so sánh route registry với bảng permission đã phê duyệt.
5. Những route như export, bulk và share có policy riêng về phạm vi, vì kết quả có thể bao gồm nhiều đối tượng hoặc cấp quyền cho người khác.

Đặc biệt, ví dụ `report:export` trong registry có target collection, còn hàm `decide` ở mục 7 **cố ý không cấp export ở cấp collection**. Điều này nhắc rằng bảng route và hàm chính sách phải khớp nhau: cần xây dựng nhánh `authorizeExportCollection` riêng cho bộ lọc/giới hạn và kiểm tra từng report, trước khi đưa endpoint đó vào production. Không “sửa” bằng cách cho phép mọi collection action khi role có `report:export`.

### Luồng API minh họa

```ts
// Pseudocode: lớp ứng dụng có cơ chế authn, PIP, DB và response riêng.
async function updateReportHandler(req: HttpRequest) {
  const subject = await loadVerifiedSubject(req); // subject + membership + scope
  const report = await findReportInTenant(req.params.id, subject.activeTenantId);
  if (!report) return notFoundResponse();

  const decision = decide(
    subject,
    "report:update",                  // từ route, không từ body
    { kind: "report", report },
    await loadVerifiedContext(req),
  );
  await auditAuthorization(subject.id, "report:update", report.id, decision);
  if (decision.effect !== "Permit") return forbiddenResponse();

  const patch = validateEditableFields(req.body); // chỉ ví dụ title/description
  // Giữ các điều kiện quyết định ngay khi ghi, tránh TOCTOU.
  const updated = await updateDraftReportIfCurrent({
    id: report.id,
    tenantId: report.tenantId,
    ownerId: subject.id,
    expectedVersion: report.version,
    patch,
  });
  return updated ? okResponse(updated) : conflictResponse();
}
```

Ở đây, dữ liệu `ownerId`, `tenantId` và `status` phải lấy từ bản ghi thật. Client gửi `{"tenantId":"other","ownerId":"self","status":"approved"}` không được khiến API thay đổi hoặc vượt qua những trường đó. Quyền đổi trạng thái sang approved là `report:approve`, đi qua một handler và policy riêng.

## 9. Quyền cho collection, list, export, batch và API lồng nhau

### 9.1. List và search

`GET /reports` có permission `report:list`, nhưng danh sách trả về vẫn phải có ranh giới tenant/đối tượng. Ví dụ chính sách cho phép xem report do user sở hữu hoặc report được chia sẻ trong tenant:

```sql
SELECT id, title, status
FROM reports
WHERE tenant_id = :verifiedTenantId
  AND (owner_id = :verifiedSubjectId OR visible_to_tenant = TRUE)
ORDER BY created_at DESC
LIMIT :limit OFFSET :offset;
```

Đây mới là **bộ lọc cơ bản**. Nếu policy còn yêu cầu clearance với classification, ACL nhóm hoặc từng trường dữ liệu, cần đưa các điều kiện tương ứng vào query/cơ chế lọc trước khi trả response. Page count, search, thống kê và cache cũng phải tuân thủ phạm vi đó; chỉ ẩn record ở frontend không đủ.

### 9.2. Export nhiều đối tượng

Đối với `POST /reports/export`, hãy kiểm tra quyền `report:export`, điều kiện phiên như MFA, phạm vi trường và số lượng; sau đó áp policy xem/xuất trên **từng bản ghi** hoặc trên một query mà tính đúng đắn đã được chứng minh. Nếu export bất đồng bộ, worker phải nhận ngữ cảnh ủy quyền có phạm vi và xem xét hiệu lực quyền tại thời điểm chạy; không dùng credential của job để bỏ qua quyền user.

### 9.3. Batch và thay đổi đồng thời

API `bulk-delete` có thể chứa 10 ID, trong đó một ID thuộc tenant khác. Phải kiểm tra `report:delete` trên từng đối tượng hoặc query có ràng buộc đã được kiểm chứng. Chọn rõ **all-or-nothing** (một mục không đủ quyền thì hủy toàn bộ) hay **partial success** (chỉ thao tác đối tượng hợp lệ); không để mục không được phép bị xử lý lẫn trong batch.

Với cập nhật/phê duyệt, resource có thể đổi trạng thái giữa lúc PDP cho phép và lúc database ghi. Kết hợp permission decision với **conditional write**:

```sql
UPDATE reports
SET title = :title, version = version + 1
WHERE id = :reportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion;
```

Chỉ coi thành công nếu số bản ghi cập nhật đúng kỳ vọng. Cơ chế này chặn nhiều lỗi **time-of-check to time-of-use (TOCTOU)** ở trạng thái của report; đối với role và membership ở dịch vụ khác, phải có chiến lược độ mới/thu hồi quyền phù hợp.

### 9.4. Tài nguyên lồng nhau và create

`POST /reports/R42/comments` cần permission `comment:create` **trên report cha `R42`** cùng điều kiện trạng thái của report. Khi tạo comment, server tự gán `reportId` và tenant theo parent đã xác minh. `GET /reports/R42/comments/C7` cần chứng minh comment `C7` thực sự thuộc report `R42`, cùng tenant, rồi kiểm tra quyền `comment:read`. Không chỉ kiểm tra rằng user có quyền đọc “một comment bất kỳ”.

Với `POST /reports`, resource chưa có ID; quyền `report:create` áp dụng cho **collection trong tenant đích**, và server phải gán `tenantId`, `ownerId`, visibility, classification và trạng thái khởi tạo an toàn. Sau khi tạo, các quyền `read` và `update` vẫn được đánh giá riêng trên resource mới.

## 10. Permission model và các lỗi thường gặp

| Lỗi | Biểu hiện | Cách phòng ngừa |
|---|---|---|
| **Broken Function Level Authorization** | Viewer gọi thẳng endpoint `approve` dù nút bị ẩn | Mỗi action/route có permission ở server |
| **Broken Object Level Authorization (IDOR/BOLA)** | Editor đổi ID để sửa report khác | Kiểm tra resource thật, owner/ACL, tenant |
| **Dùng role thay permission** | `role=admin` tự mở mọi API cũ/mới | Catalog quyền rõ và scoped role |
| **Một permission quá rộng** | `report:write` bao gồm create, approve, delete, export | Tách action rủi ro khác nhau |
| **Route chưa đăng ký** | Endpoint mới đi qua nhánh fallback `Allow` | Default deny và kiểm tra route coverage |
| **Tin metadata trong body** | Client tự gửi owner/tenant/role | Tải nguồn tin cậy, allowlist trường |
| **Chỉ kiểm tra token scope** | Token có scope nhưng user không có quyền resource | Kết hợp scope, role/permission, resource |
| **Nhầm tenant trong cache** | Quyền tenant A áp dụng lại cho tenant B | Cache key theo subject, tenant, action, resource và policy version |
| **Lỗi policy/PIP dẫn đến cho phép** | Lookup timeout, handler bỏ kiểm tra | Fail closed; PEP chỉ thực thi sau Permit hợp lệ |
| **Đọc/ghi khác đối tượng** | Check ID trong path nhưng ghi ID từ body | Dùng canonical resource đã kiểm tra khi thực thi |

Một điểm đáng chú ý: `403` hoặc `404` tùy thiết kế có thể dùng khi chủ thể thiếu quyền đối tượng, nhưng API không được lộ owner, tenant hay dữ liệu nhạy cảm trong lỗi. `401` dành cho thiếu/không hợp lệ xác thực; lỗi PDP/PIP có thể trả mã lỗi dịch vụ phù hợp, miễn hành động được bảo vệ không diễn ra.

## 11. Kiểm thử permission trên toàn bộ API

Một ma trận test tốt kết hợp **subject × permission/action × resource × context** và kiểm tra kết quả tại **đường HTTP thực**, không chỉ test trực tiếp hàm `decide`.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| P01 | Viewer đọc report được chia sẻ, cùng tenant, classification phù hợp | Cho phép |
| P02 | Viewer gọi `PATCH /reports/R42` | Từ chối vì thiếu `report:update` |
| P03 | Editor có scope đọc nhưng gọi update | Từ chối vì token/client không được phép ghi |
| P04 | Editor có permission update nhưng report khác owner | Từ chối ở mức đối tượng |
| P05 | Editor sửa report khác tenant | Từ chối, không đọc/ghi dữ liệu tenant khác |
| P06 | Editor sửa report đã `locked` | Từ chối theo trạng thái |
| P07 | Approver gọi approve report chính mình tạo | Từ chối theo maker-checker |
| P08 | Viewer gọi `POST /reports/export` | Từ chối vì thiếu permission export |
| P09 | Auditor export không có MFA theo policy | Từ chối |
| P10 | Route `POST /reports/:id/publish` chưa có policy | Từ chối mặc định |
| P11 | PIP không cấp được membership hoặc classification bắt buộc | Từ chối an toàn |
| P12 | List/search trả kèm một report tenant khác | Test phát hiện rò rỉ; kết quả phải lọc đúng |
| P13 | Bulk có một đối tượng không được cấp quyền | Không thao tác đối tượng trái quyền |
| P14 | Client gửi `ownerId`, `tenantId`, `status` trong PATCH | Không được ghi trường ngoài allowlist |
| P15 | Report đổi từ `draft` sang `locked` trước lúc ghi | Conditional write không cập nhật |
| P16 | Role bị thu hồi nhưng token/cache còn hạn | Tuân thủ cam kết thời điểm thu hồi quyền |

Ví dụ unit test cho policy minh họa:

```ts
const alice: Subject = {
  id: "alice",
  active: true,
  activeTenantId: "A",
  memberTenantIds: ["A"],
  rolesByTenant: { A: ["editor"] },
  tokenPermissions: ["report:read", "report:update"],
  clearance: "standard",
};
const report: Report = {
  id: "R42", tenantId: "A", ownerId: "alice", createdById: "alice",
  visibleToTenant: false, classification: "public",
  status: "draft", version: 3,
};
const ctx: Context = { sessionValid: true, nowMs: Date.now() };

expect(decide(alice, "report:update", { kind: "report", report }, ctx).effect)
  .toBe("Permit");
expect(decide(alice, "report:update", {
  kind: "report", report: { ...report, tenantId: "B" },
}, ctx).effect).toBe("Deny");
expect(decide(alice, "report:update", {
  kind: "report", report: { ...report, ownerId: "bob" },
}, ctx).effect).toBe("Deny");
expect(decide(alice, "report:update", {
  kind: "report", report: { ...report, status: "locked" },
}, ctx).effect).toBe("Deny");
expect(decide({ ...alice, tokenPermissions: ["report:read"] },
  "report:update", { kind: "report", report }, ctx).effect).toBe("Deny");
```

Các lệnh `expect` giả định Jest/Vitest, không phải một tệp kiểm thử độc lập đã cấu hình. Cần integration test chứng minh route metadata, middleware PEP, PIP, truy vấn tenant, lọc danh sách, writer transaction và audit thực sự hoạt động. Một unit test của policy không đảm bảo controller không bỏ qua policy.

### Test route coverage và tình huống thiếu policy

Có thể duy trì danh sách các route thực tế để đối chiếu `(method, path, permission, target loader)` với registry đã phê duyệt. Các test cần phát hiện route mới chưa khai permission, action không nằm trong catalog, route lồng nhau dùng sai target loader, và endpoint export được đặt quyền `read` thay cho `export`. **Không chỉ so số lượng route**; phải đối chiếu method, path, action và dữ liệu mà endpoint thực sự dùng.

## 12. Quản lý permission theo vòng đời sản phẩm

Permission model thay đổi khi sản phẩm có tính năng mới. Nếu không có quy trình, một role được cấp từ nhiều năm trước có thể bất ngờ được quyền trên endpoint mới chỉ vì wildcard hoặc tên quyền được mở rộng.

Quy trình đề xuất:

1. **Đề xuất action:** mô tả nhu cầu nghiệp vụ, resource type, tác động dữ liệu, đối tượng và ngữ cảnh.
2. **Chọn permission:** tái sử dụng permission hiện có nếu ngữ nghĩa thật sự tương đương; tách quyền riêng nếu hành động có mức rủi ro hoặc phạm vi khác.
3. **Cập nhật catalog và role matrix:** xác định role nào được cấp quyền trong tenant/phạm vi nào, ai phê duyệt.
4. **Viết PEP/PDP và bộ lọc dữ liệu:** nạp attribute từ nguồn tin cậy, default deny khi thiếu policy, kiểm tra action và object.
5. **Kiểm thử trước triển khai:** test được phép và bị cấm, role–tenant–resource matrix, endpoint mới, quyền đã thu hồi, lỗi PIP/PDP.
6. **Version và rollout:** theo dõi phiên bản policy, thay đổi role assignment, kiểm tra dịch vụ nào đang dùng policy cũ.
7. **Audit và rà soát:** xem các quyền wildcard, quyền không dùng, service account có quyền rộng và các trường hợp từ chối bất thường.

Với permission đã cấp cho khách hàng, **đổi ngữ nghĩa** có thể gây cấp quyền ngoài dự kiến. Ví dụ nếu `report:update` trước đây chỉ sửa tiêu đề, việc mở rộng nó để cho phép phê duyệt sẽ làm các role editor cũ có thêm quyền. Nên thêm `report:approve` riêng, kiểm tra migration policy và audit quyết định phân quyền trước/sau rollout.

Nhật ký authorization nên chứa `requestId`, subject ID, tenant, action/permission, canonical resource ID, decision, reason code, policy version và kết quả thao tác khi cần. Không ghi token, toàn bộ dữ liệu report hay thông tin nội bộ nhạy cảm vào response/log. Kiểm toán cho phép trả lời “vì sao API này được gọi thành công?” mà không dựa trên phỏng đoán từ tên role.

## 13. Bài tập thực hành: Thiết kế permission cho API nhiệm vụ

Một ứng dụng quản lý nhiệm vụ theo tenant có các endpoint:

```http
GET    /tasks
GET    /tasks/:id
POST   /tasks
PATCH  /tasks/:id
POST   /tasks/:id/assign
POST   /tasks/:id/complete
POST   /tasks/export
DELETE /tasks/:id
```

Các vai trò dự kiến: `member` được đọc và tạo task; `assignee` được cập nhật task được giao; `team_lead` được phân công và đánh dấu hoàn tất trong phạm vi nhóm; `auditor` được xuất báo cáo nhiệm vụ trong phạm vi được phê duyệt. Mỗi task có `tenantId`, `ownerId`, `assigneeId`, `teamId`, `status` và `version`.

**Yêu cầu:**

1. Đặt tên permission cho từng endpoint. `task:assign`, `task:complete` và `task:export` có nên tách khỏi `task:update` không? Giải thích.
2. Tạo bảng role → permission; nêu điều kiện ownership, assignee, team, tenant và trạng thái bắt buộc cho từng action.
3. Thiết kế luồng PEP/PDP/PIP cho `POST /tasks/T42/complete`, trong đó task có thể chuyển trạng thái ngay trước lúc ghi.
4. Nếu `GET /tasks` trả task tenant B khi user đang ở tenant A, cần kiểm tra ở tầng nào và viết test gì?
5. Khi thêm route `POST /tasks/T42/reopen` nhưng chưa có permission tương ứng, kết quả an toàn là gì?

**Gợi ý:** Tách `task:assign`, `task:complete` và `task:export` khi chúng thay đổi trách nhiệm hoặc phạm vi dữ liệu khác với chỉnh sửa thông thường. PEP xác định action ở server; PIP tải task và role/membership đáng tin; PDP kiểm tra permission, tenant, người được giao, trạng thái và ngữ cảnh. Lệnh ghi phải gắn `taskId`, `tenantId` và `version` đã xác minh. API list/search/export chỉ trả đối tượng nằm trong phạm vi. Route mới thiếu policy phải bị từ chối cho tới khi được thiết kế và kiểm thử.

## 14. Ghi nhớ

**Permission theo API** là cầu nối giữa **hành động nghiệp vụ** của endpoint và **quyết định cấp quyền** trên resource thực. Mỗi route cần action rõ ràng, permission có ngữ nghĩa ổn định, ranh giới tenant và kiểm tra đối tượng/ngữ cảnh tại server. Role và OAuth scope chỉ góp phần vào quyết định; chúng không tự thay thế ownership, ACL, ABAC hay trạng thái resource. Danh mục permission, route registry, default deny, kiểm thử âm tính, audit và quản lý phiên bản giúp tính năng mới không âm thầm mở rộng quyền của người dùng hoặc service.
