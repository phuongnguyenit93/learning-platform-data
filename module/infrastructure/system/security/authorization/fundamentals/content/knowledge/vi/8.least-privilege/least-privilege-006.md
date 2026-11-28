# Least privilege cho API: Cấp đúng quyền cho đúng thao tác

**Least privilege** (nguyên tắc đặc quyền tối thiểu) yêu cầu mỗi chủ thể chỉ được thực hiện **những hành động cần thiết**, trên **những tài nguyên cần thiết**, trong **phạm vi và thời gian cần thiết**. Với API, nguyên tắc này phải được thể hiện bằng các quyết định cấp quyền cho từng yêu cầu ở phía server. Một API có xác thực đăng nhập vẫn có thể lộ dữ liệu nếu bất cứ người dùng đăng nhập nào cũng gọi được mọi endpoint.

Bài học thuộc chương **Least privilege** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Chúng ta áp dụng mô hình phân quyền theo **subject, action, resource, context** để thiết kế quyền API; kết hợp RBAC, ABAC, quyền cấp đối tượng và tenant; thực thi ở server, kiểm toán và kiểm thử những lỗi truy cập thường gặp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **authentication** (xác thực danh tính) và **authorization** (quyết định quyền) trong luồng gọi API.
2. Thiết kế các quyền API nhỏ, có tên và phạm vi rõ ràng thay vì dùng quyền rộng như `admin:*` hoặc `read:*` khi không cần.
3. Phân tích quyết định dựa trên **ai** gọi, **muốn làm gì**, **với tài nguyên nào**, **thuộc tenant nào**, **trong ngữ cảnh nào**.
4. Phân biệt OAuth scope, role, permission, ownership, thuộc tính và ranh giới tenant; biết vì sao một yếu tố riêng lẻ không đủ.
5. Đặt kiểm tra quyền ở đúng lớp server, xử lý mặc định từ chối, bảo vệ dữ liệu theo đối tượng và từng trường.
6. Kiểm thử lỗi vượt quyền theo chiều ngang, chiều dọc, vượt tenant và quyền bị thu hồi.

## 2. Vì sao API đặc biệt cần least privilege?

Xét hệ thống quản lý báo cáo nhiều tenant. Các endpoint có thể là:

```http
GET    /api/reports
GET    /api/reports/:reportId
POST   /api/reports
PATCH  /api/reports/:reportId
POST   /api/reports/:reportId/approve
POST   /api/reports/export
DELETE /api/reports/:reportId
```

Một người cần **xem báo cáo của nhóm** không vì thế được **sửa**, **phê duyệt**, **xuất hàng loạt** hay **xóa** báo cáo. Một nhân viên là `editor` trong tenant A cũng không có quyền sửa báo cáo của tenant B. Và kể cả trong tenant A, báo cáo bị khóa hoặc đã được phê duyệt có thể bị cấm sửa.

Nếu hệ thống chỉ dùng điều kiện `user != null`, mọi endpoint đều được gọi bởi mọi tài khoản đã đăng nhập. Nếu chỉ dùng `role === "editor"`, người dùng có thể thay ID tài nguyên trong URL để sửa đối tượng không thuộc quyền quản lý. Các lỗi này liên quan tới **Broken Object Level Authorization (BOLA/IDOR)** và **Broken Function Level Authorization (BFLA)**.

| Câu hỏi | Ví dụ kiểm tra | Nếu bỏ qua |
|---|---|---|
| **Subject:** ai yêu cầu? | Tài khoản đã xác thực, còn hoạt động, membership hiện hành | Tài khoản bị vô hiệu vẫn gọi API |
| **Action:** được làm gì? | `report:read` khác `report:approve` | Người chỉ được xem có thể phê duyệt |
| **Resource:** trên đối tượng nào? | `reportId`, owner, trạng thái, mức nhạy cảm | Người dùng đổi ID để lấy/sửa đối tượng khác |
| **Tenant:** thuộc miền quản trị nào? | Membership và `report.tenantId` từ nguồn tin cậy | Đọc hoặc ghi dữ liệu của tổ chức khác |
| **Context:** điều kiện lúc gọi? | Phiên còn hiệu lực, MFA gần đây, trạng thái khóa | Quyền được dùng ngoài điều kiện cho phép |

Tài nguyên và thuộc tính phải được tải từ nguồn tin cậy ở server; client có thể cung cấp ID để *chỉ định* đối tượng nhưng không được tự khai `ownerId`, `tenantId`, `role` hay `classification` để quyết định quyền.

## 3. Tách các quyền API thành thao tác cụ thể

Quyền nên đặt tên theo **tài nguyên + hành động nghiệp vụ**. Phương thức HTTP là gợi ý, nhưng không thay thế hành động nghiệp vụ: `POST /reports/export` dùng `report:export`, còn `POST /reports/:id/approve` dùng `report:approve`.

| Permission | Hành động | Phạm vi tối thiểu đề xuất |
|---|---|---|
| `report:list` | Liệt kê báo cáo | Chỉ báo cáo người gọi được biết sự tồn tại và được xem |
| `report:read` | Đọc một báo cáo | Theo tenant, đối tượng và mức phân loại |
| `report:create` | Tạo báo cáo | Trong tenant mà subject là thành viên, với thuộc tính được server xác định |
| `report:update` | Sửa nội dung | Đúng chủ sở hữu/nhóm được phân công; trạng thái còn cho phép sửa |
| `report:approve` | Phê duyệt | Người có quyền phê duyệt, không tự phê duyệt nếu quy trình cấm |
| `report:export` | Xuất nhiều báo cáo | Quyền riêng, lọc từng bản ghi và từng trường, có thể cần MFA |
| `report:delete` | Xóa | Chỉ nhóm được ủy quyền đặc biệt; ghi audit và giới hạn điều kiện |
| `audit:read` | Xem nhật ký | Vai trò kiểm toán với phạm vi tenant và dữ liệu phù hợp |

Không nên mặc định cho phép `export` chỉ vì có `read`: xuất hàng loạt làm tăng phạm vi và mức tác động nếu quyền bị lạm dụng. Tương tự, một endpoint cập nhật chỉ một thuộc tính như `report:rename` có thể tách khỏi quyền sửa trạng thái nhạy cảm như `report:approve`.

### Ma trận quyền theo vai trò chỉ là bước đầu

| Role trong một tenant | List/Read báo cáo được phép | Create | Update | Approve | Export | Delete |
|---|---|---|---|---|---|---|
| `viewer` | Có | Không | Không | Không | Không | Không |
| `editor` | Có | Có | Chỉ báo cáo được giao hoặc sở hữu | Không | Không | Không |
| `approver` | Có | Không | Không | Báo cáo thuộc phạm vi phân công | Không | Không |
| `auditor` | Có, theo nhiệm vụ | Không | Không | Không | Có, có điều kiện | Không |

Bảng là **ví dụ chính sách ứng dụng**, không phải tiêu chuẩn chung. Có role `editor` chưa đủ để sửa *mọi* báo cáo; PDP còn kiểm tra đúng tenant, quyền cấp đối tượng, trạng thái và ngữ cảnh.

## 4. Phân biệt scope, role, permission, thuộc tính và ownership

Những khái niệm này bổ sung cho nhau:

- **Scope**: giới hạn năng lực mà client/token được cấp, ví dụ `report:read`. Nó trả lời *ứng dụng/phiên gọi API được ủy quyền tới mức nào*. Scope không tự chứng minh subject được đọc báo cáo `R42`.
- **Role (RBAC)**: tập quyền nghiệp vụ của subject trong một phạm vi, ví dụ `editor` **trong tenant A**, không phải `editor` toàn hệ thống.
- **Permission**: quyền thực hiện một action cụ thể, được tổng hợp từ role, ACL hoặc policy khác. Ví dụ `report:update`.
- **Ownership/ACL**: quan hệ với đối tượng cụ thể, ví dụ `report.ownerId === subject.id`. Nó không bảo đảm được bỏ qua mọi quy tắc bảo vệ khác.
- **ABAC**: điều kiện thuộc tính, ví dụ báo cáo đang ở trạng thái `draft`, subject có clearance `restricted`, hoặc phiên vừa xác minh MFA.
- **Tenant boundary**: giới hạn bắt buộc của miền dữ liệu. Role hoặc scope của tenant A không tự mở quyền trong tenant B.

Quyết định cuối thường là **giao của nhiều điều kiện**, không phải “thỏa một điều kiện là đủ”.

```text
Permit report:update chỉ khi:
  identity đã xác thực và subject còn hiệu lực
  AND token/session được phép report:update
  AND subject là thành viên tenant đang hoạt động
  AND report thuộc đúng tenant đó
  AND role cho phép sửa trong tenant
  AND subject có quan hệ hợp lệ với report
  AND report còn ở trạng thái có thể sửa
  AND không có chính sách Deny ưu tiên hơn
Ngược lại: Deny.
```

Chính sách có thể cấp quyền từ nhiều nguồn khác nhau (ví dụ `editor` được phân công **hoặc** owner được cấp ACL). Tuy nhiên, các chốt chặn bắt buộc như tenant boundary, tình trạng account và trạng thái khóa phải được áp dụng nhất quán cho mọi con đường cấp phép.

## 5. Đặt điểm kiểm tra tại server và tại đối tượng thật

Một thiết kế dễ kiểm soát phân biệt:

1. **Authentication middleware** kiểm tra token/phiên, audience, issuer, hạn sử dụng và danh tính. Nó không tự biến “đã đăng nhập” thành quyền nghiệp vụ.
2. **PEP (Policy Enforcement Point)** tại route/service gọi quyết định cấp quyền với subject đã xác thực, action do server ánh xạ, ID tài nguyên và ngữ cảnh.
3. **PDP (Policy Decision Point)** đánh giá chính sách, có thể gọi **PIP (Policy Information Point)** lấy membership, role, owner, tenant, trạng thái thực từ server/database; **PAP (Policy Administration Point)** quản lý các chính sách.
4. **Data access layer** giới hạn truy vấn theo tenant/đối tượng và bảo đảm điều kiện còn đúng khi đọc/ghi. Database permission hoặc row-level security có thể tăng chiều sâu bảo vệ, nhưng không thay thế hoàn toàn kiểm tra nghiệp vụ.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant D as PDP
    participant I as PIP
    participant DB as Database
    C->>E: PATCH /reports/R42
    E->>E: Xác thực và xác định action report:update
    E->>D: authorize(subjectId, action, R42, session)
    D->>I: Đọc role, membership, resource metadata
    I->>DB: Truy vấn nguồn dữ liệu có thẩm quyền
    DB-->>I: tenantId, ownerId, status, version
    I-->>D: Thuộc tính đã xác minh
    D-->>E: Permit / Deny / Indeterminate
    alt Permit
        E->>DB: UPDATE có điều kiện tenant, owner, status, version
        DB-->>E: Số bản ghi được sửa
        E-->>C: Thành công hoặc lỗi xung đột an toàn
    else Deny hoặc không xác định
        E-->>C: Từ chối
    end
```

Ẩn nút trên giao diện, cấu hình CORS, hoặc chỉ kiểm tra ở API gateway **không đủ** cho phân quyền cấp đối tượng. Gateway thường biết endpoint và token nhưng có thể không biết owner, tenant hay trạng thái `locked` của bản ghi; điểm thực thi phải có thông tin để kiểm tra toàn bộ điều kiện cần thiết.

### Mặc định từ chối và fail closed

Chọn quy tắc an toàn cho các kết quả:

| Kết quả | Cách PEP xử lý |
|---|---|
| `Permit` hợp lệ, đủ nghĩa vụ | Được thực hiện hành động trong phạm vi quyết định |
| `Deny` | Chặn hành động |
| Không có policy nào cấp quyền (`NotApplicable`) | Chặn theo **default deny** |
| PDP/PIP lỗi, thiếu thuộc tính bắt buộc (`Indeterminate`) | Chặn theo **fail closed** |

Không đưa ra `Permit` vì “không tìm thấy chính sách cấm” hoặc vì lookup membership bị timeout. Nếu nhiều chính sách cùng áp dụng, quy tắc kết hợp như **deny-overrides** cần được định nghĩa rõ và kiểm thử; một policy cho phép rộng không tự vô hiệu các quy tắc cấm.

## 6. Ví dụ TypeScript: least privilege cho API báo cáo

Ví dụ tối giản dưới đây thể hiện quyết định ở server trên **một đối tượng đã được tải từ database**. Trong ứng dụng thật, `Subject` phải được dựng từ identity/session/entitlement có thẩm quyền và `Report` từ kho dữ liệu có kiểm tra schema; không sao chép các trường này từ request body.

```ts
type Action = "report:read" | "report:update" | "report:export";
type Role = "viewer" | "editor" | "auditor";

type Subject = {
  id: string;
  active: boolean;
  activeTenantId: string;       // từ session đã kiểm chứng
  memberTenantIds: string[];    // PIP / membership service
  rolesByTenant: Record<string, Role[]>;
  scopes: Action[];             // từ token đã xác minh hoặc entitlement tin cậy
  clearance: "standard" | "restricted";
};

type Report = {
  id: string;
  tenantId: string;              // DB, không phải client body
  ownerId: string;
  status: "draft" | "approved" | "locked";
  classification: "public" | "restricted";
  version: number;
};

type AccessContext = {
  sessionValid: boolean;
  mfaVerifiedAtMs?: number;      // từ session/IdP có thẩm quyền
  nowMs: number;                 // thời gian tin cậy phía server
};

type Decision = {
  effect: "Permit" | "Deny";
  reason: string;
};

function authorize(
  subject: Subject,
  action: Action,
  report: Report,
  context: AccessContext
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });
  const permit = (reason: string): Decision => ({ effect: "Permit", reason });

  if (!context.sessionValid || !subject.active) return deny("inactive_identity");
  const tenantId = subject.activeTenantId;
  if (!subject.memberTenantIds.includes(tenantId)) return deny("not_tenant_member");
  if (report.tenantId !== tenantId) return deny("cross_tenant");
  if (!subject.scopes.includes(action)) return deny("missing_scope");

  const roles = subject.rolesByTenant[tenantId];
  if (!Array.isArray(roles)) return deny("role_data_unavailable");

  // Ràng buộc phân loại áp dụng cho cả read, update và export.
  if (report.classification === "restricted" &&
      subject.clearance !== "restricted") {
    return deny("insufficient_clearance");
  }

  if (action === "report:read") {
    const canRead = roles.some(role =>
      role === "viewer" || role === "editor" || role === "auditor"
    );
    return canRead ? permit("read_allowed") : deny("no_read_grant");
  }

  if (action === "report:update") {
    if (report.status !== "draft") return deny("not_editable");
    // Chính sách ví dụ: editor chỉ sửa báo cáo do chính mình sở hữu.
    const canUpdate = roles.includes("editor") && report.ownerId === subject.id;
    return canUpdate ? permit("update_allowed") : deny("not_owner_editor");
  }

  // Export có tác động lớn hơn read: role riêng và MFA gần đây.
  const mfaAt = context.mfaVerifiedAtMs;
  const recentMfa = mfaAt !== undefined &&
    mfaAt <= context.nowMs && context.nowMs - mfaAt <= 5 * 60_000;
  const canExport = roles.includes("auditor") && recentMfa;
  return canExport ? permit("export_allowed") : deny("export_restricted");
}
```

Trong ví dụ, `viewer` không thể sửa báo cáo kể cả khi biết ID; `editor` không thể sửa tài liệu của người khác; và `auditor` không tự có quyền xuất dữ liệu nếu token thiếu scope `report:export` hoặc phiên không có MFA gần đây. Chọn các điều kiện này tùy chính sách nghiệp vụ thực tế.

**Giới hạn của ví dụ:** chữ ký TypeScript chỉ biểu diễn kiểu; dữ liệu PIP qua mạng vẫn cần validate runtime, timeout và xử lý lỗi. Khi không truy xuất được thuộc tính bắt buộc, lớp gọi phải từ chối, không tạo giá trị mặc định có lợi cho quyền. Một engine PDP lớn hơn có thể trả `Indeterminate` riêng; ở đây `Deny` dùng để minh họa kết quả thực thi fail closed.

### Tích hợp vào handler mà không tin client body

```ts
// Pseudocode: tên hàm database/session là giao diện minh họa.
async function patchReport(req: HttpRequest) {
  const subject = await loadSubjectFromVerifiedSession(req);
  const report = await loadReportFromDatabase(req.params.reportId);
  if (!report) return notFoundResponse();

  const decision = authorize(subject, "report:update", report, {
    sessionValid: subject.sessionValid,
    mfaVerifiedAtMs: subject.mfaVerifiedAtMs,
    nowMs: Date.now(),
  });
  await recordAuthorizationAudit(subject.id, report.id, decision);
  if (decision.effect !== "Permit") return forbiddenResponse();

  // Chỉ nhận các trường được phép sửa; KHÔNG nhận ownerId, tenantId, status.
  const patch = validateEditableReportFields(req.body);
  const updated = await updateDraftReportIfVersionMatches({
    reportId: report.id,
    tenantId: subject.activeTenantId,
    ownerId: subject.id,
    expectedVersion: report.version,
    patch,
  });
  if (!updated) return conflictOrNotFoundResponse();
  return okResponse(updated);
}
```

Ở đây `loadSubjectFromVerifiedSession` có thể trả thêm dữ liệu session phục vụ handler; trong triển khai thật cần định nghĩa kiểu trả về rõ ràng. Chỉ cho phép những trường được phép sửa (field allowlist). Khách gửi `{"tenantId":"other","ownerId":"attacker","status":"approved"}` phải bị từ chối hoặc bỏ qua theo hợp đồng API, không được ghi các trường nhạy cảm đó bằng mass assignment.

### Khóa điều kiện khi ghi để tránh TOCTOU

Nếu report bị khóa sau khi kiểm tra quyền nhưng trước khi cập nhật, kiểm tra trước đó đã hết hiệu lực. Đoạn SQL minh họa cách gắn điều kiện vào chính thao tác ghi:

```sql
UPDATE reports
SET title = :newTitle, version = version + 1
WHERE id = :reportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion;
```

Nếu số dòng cập nhật bằng `0`, API không được báo sửa thành công: tài nguyên có thể không tồn tại, đã đổi version, đổi quyền sở hữu hoặc bị khóa. `version` bảo vệ trạng thái của tài nguyên; với những thuộc tính chủ thể thay đổi nhanh (ví dụ role/membership vừa bị thu hồi), còn cần chiến lược làm mới quyền hoặc kiểm tra có thẩm quyền trong phạm vi transaction/độ nhất quán mà hệ thống cam kết. Một điều kiện SQL đơn lẻ không bảo đảm tính nguyên tử cho dữ liệu phân quyền nằm ở nhiều hệ thống khác nhau.

## 7. Endpoint danh sách, tìm kiếm, export và phân quyền theo trường

Kiểm tra `GET /reports/:id` là chưa đủ. Các API trả **nhiều bản ghi** dễ gây rò rỉ hàng loạt nếu chỉ kiểm tra “có quyền đọc báo cáo” rồi chạy `SELECT * FROM reports`.

Ví dụ với chính sách `editor` chỉ được đọc những báo cáo được sở hữu:

```sql
SELECT id, title, status, updated_at
FROM reports
WHERE tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
ORDER BY updated_at DESC
LIMIT :limit OFFSET :offset;
```

Nếu `viewer` được phép xem báo cáo của cả nhóm, cần thêm điều kiện nhóm/ACL đúng chính sách. Không sử dụng điều kiện owner ở trên như một quy tắc mặc định cho mọi role. Một API tìm kiếm, thống kê, đếm số lượng, autocomplete hoặc export cũng phải áp dụng **cùng ranh giới dữ liệu**, vì ngay cả tổng số bản ghi hoặc tên báo cáo cũng có thể làm lộ thông tin.

Phân quyền theo **trường dữ liệu** cũng là một phần của least privilege: người được xem tiêu đề và trạng thái không tự có quyền xem số tiền, thông tin khách hàng, trường phân loại nội bộ hoặc audit metadata. Thiết kế DTO/response allowlist theo quyền và dùng phép biến đổi dữ liệu phía server; tránh trả toàn bộ entity rồi chỉ ẩn ở giao diện.

Khi xuất dữ liệu hàng loạt, cần kiểm tra `report:export` riêng, lọc từng bản ghi, chọn trường hợp lệ và giới hạn số lượng/phạm vi. Nếu tạo export bất đồng bộ, worker thực hiện export phải gắn với danh tính/phạm vi ủy quyền được kiểm chứng và xem xét quyền còn hiệu lực tại thời điểm chạy; không để tác vụ nền vô tình chạy với quyền đọc toàn bộ database.

## 8. Least privilege cho token, service account và API nội bộ

Principle of least privilege áp dụng cho cả **người dùng**, **ứng dụng**, **dịch vụ** và **tác vụ nền**.

### Token và OAuth scope

- **Giới hạn `aud` (audience)**: token dùng cho `report-api` không đương nhiên được chấp nhận ở `billing-api`.
- **Giới hạn scope**: ứng dụng chỉ đọc báo cáo được cấp `report:read`, không xin sẵn `report:delete`, `tenant:admin` hay wildcard.
- **Giới hạn thời gian và thu hồi**: access token có vòng đời phù hợp; dùng cơ chế thu hồi, introspection hoặc kiểm tra quyền hiện hành nếu hệ thống cần phản ánh việc gỡ quyền nhanh.
- **Không coi scope là quyền cấp đối tượng**: token đã xác minh `report:update` vẫn phải kiểm tra owner, tenant, trạng thái tài nguyên và các điều kiện khác.
- **Không tin header hoặc claim tùy ý**: server xác minh chữ ký/issuer/audience/token type theo thiết kế; `X-Role: admin` tự khai không phải bằng chứng quyền.

### Service-to-service và machine identity

Giả sử `notification-service` chỉ cần đọc `reportId`, `title` và `ownerId` để gửi thông báo. Nó không cần `report:delete`, khả năng đọc mọi trường nhạy cảm hay quyền quản trị tenant. Hãy cấp service identity riêng cho từng workload, scope/permission cụ thể và quyền database tối thiểu.

Khi một service gọi thay mặt người dùng, **phân biệt quyền của service với quyền người dùng**. Token service mạnh hơn không được tự động nâng quyền của người dùng đang gọi. Dùng cơ chế ủy quyền/delegation đáng tin cậy và quyết định dựa trên cả chủ thể ủy quyền, tác vụ cho phép và giới hạn tài nguyên; không chỉ forward chuỗi `userId` do client cung cấp.

Đối với job nền, batch processor, CI/CD hoặc webhook, giới hạn credential theo môi trường, chức năng và tài nguyên. Không dùng chung một API key quản trị toàn hệ thống cho mọi dịch vụ. Credential phải được lưu và luân chuyển theo quy trình an toàn, có quyền riêng để thu hồi mà không làm gián đoạn các chức năng không liên quan.

## 9. Quyền tạm thời, tác vụ đặc biệt và ngoại lệ

Một số hành động cần quyền mở rộng trong thời gian ngắn: xử lý sự cố, xuất dữ liệu phục vụ kiểm toán, sửa cấu hình khẩn cấp. Least privilege không cấm các thao tác đó; nó yêu cầu giới hạn **ai**, **làm gì**, **với đối tượng nào** và **trong bao lâu**.

Ví dụ chính sách xuất dữ liệu nhạy cảm có thể yêu cầu:

1. Subject có vai trò `auditor` trong tenant của tài nguyên.
2. Token/session có scope `report:export` và MFA vừa được xác nhận.
3. Yêu cầu nêu phạm vi báo cáo và trường dữ liệu cần xuất.
4. Dữ liệu xuất bị giới hạn theo tenant/ACL; có audit ai đã yêu cầu và phạm vi nào.
5. Quyền bổ sung hết hạn sau thời gian ngắn hoặc sau khi công việc hoàn tất.

Quyền `break-glass` trong tình huống khẩn cấp phải được thiết kế bằng policy riêng, có phê duyệt hoặc kiểm soát được định nghĩa trước, thời hạn, bằng chứng lý do và audit. Chỉ thêm role `superadmin` không phải thiết kế đầy đủ. Nếu hệ thống dùng **deny-overrides**, ngoại lệ phải được thể hiện minh bạch trong điều kiện/độ ưu tiên của policy; một `Permit` mới không tự vượt qua `Deny` bắt buộc như ranh giới tenant.

## 10. Phản hồi API và kiểm toán quyền

| Trường hợp | Phản hồi thường gặp | Lưu ý |
|---|---|---|
| Thiếu/không hợp lệ thông tin xác thực | `401 Unauthorized` | Không nhầm `401` với “đăng nhập rồi nhưng thiếu quyền” |
| Có danh tính nhưng không đủ quyền | `403 Forbidden` | Không tiết lộ chính sách hoặc thuộc tính nhạy cảm |
| Đối tượng không tồn tại hoặc cần che sự tồn tại | `404 Not Found` | Áp dụng nhất quán để tránh tiết lộ ID của tenant khác |
| Phiên hết hạn / token bị thu hồi | `401` hoặc cơ chế tương ứng | Kiểm tra token/phiên hiện hành |
| Không thỏa điều kiện phiên bản khi ghi | `409 Conflict` hoặc mã nghiệp vụ phù hợp | Không coi là đã cập nhật |
| Hệ thống quyết định quyền gặp lỗi | Từ chối thực thi; mã lỗi client theo chính sách API | Không chuyển lỗi PIP/PDP thành `Permit` |

Ghi audit với `requestId`, subject, tenant, action, resource ID, kết quả, mã lý do, phiên bản chính sách, và dấu thời gian. Đối với thao tác nhạy cảm, ghi thêm phạm vi được phép và kết quả thực thi. Không đưa token, toàn bộ nội dung báo cáo, thông tin bí mật hay dữ liệu cá nhân không cần thiết vào log.

Để kiểm soát quyền theo thời gian, tổ chức nên rà soát quyền được cấp, role ít sử dụng, wildcard scope, service account không còn chủ sở hữu và quyền khẩn cấp chưa thu hồi. Việc thay đổi policy cần review, version và kiểm thử hồi quy.

## 11. Ma trận kiểm thử cho API có quyền tối thiểu

Kiểm thử phải bao phủ **cả endpoint lẫn tài nguyên cụ thể**. Thử trực tiếp request đến API, không chỉ quan sát nút hiển thị ở giao diện.

| Ca kiểm thử | Đầu vào / tình huống | Kỳ vọng |
|---|---|---|
| Người xem cố sửa | Role `viewer`, scope `report:read`, gọi `PATCH` | Từ chối |
| Chỉ có scope nhưng thiếu role | Token chứa `report:update`, subject không phải `editor` | Từ chối |
| Chỉ có role nhưng thiếu scope | `editor` hợp lệ, token không có `report:update` | Từ chối |
| Truy cập ngoài tenant | Subject tenant A sửa `reportId` thuộc B | Từ chối, không đọc/ghi dữ liệu B |
| Cùng tenant nhưng khác owner | `editor` A sửa báo cáo của B, không có ACL liên quan | Từ chối theo policy ví dụ |
| Tài nguyên bị khóa | Chủ sở hữu là `editor`, nhưng `status = locked` | Từ chối |
| Đọc dữ liệu restricted | `viewer` có scope đọc nhưng clearance không đủ | Từ chối |
| Vượt quyền theo chức năng | `viewer` gọi `POST /reports/:id/approve` trực tiếp | Từ chối |
| Xuất hàng loạt | Token có `report:read` nhưng không có `report:export` | Từ chối export |
| Trường nhạy cảm | Khách gửi `tenantId`, `ownerId`, `status` khi PATCH | Không thay đổi trường ngoài allowlist |
| Lỗi lookup quyền | PIP timeout/thiếu membership | Từ chối an toàn |
| Thay quyền trong lúc chạy | Role bị thu hồi hoặc report đổi version trước khi ghi | Không ghi dựa trên quyết định đã hết hiệu lực |
| Danh sách và phân trang | Người dùng liệt kê/tìm kiếm/export báo cáo | Không có bản ghi/trường ngoài phạm vi |

Ví dụ test unit cho bộ đánh giá ở mục 6, sử dụng fixture đúng các kiểu đã khai báo:

```ts
const subject: Subject = {
  id: "u1", active: true, activeTenantId: "A",
  memberTenantIds: ["A"], rolesByTenant: { A: ["editor"] },
  scopes: ["report:read", "report:update"],
  clearance: "standard",
};
const report: Report = {
  id: "R1", tenantId: "A", ownerId: "u1",
  status: "draft", classification: "public", version: 2,
};
const context: AccessContext = {
  sessionValid: true, nowMs: Date.now(),
};

expect(authorize(subject, "report:update", report, context).effect)
  .toBe("Permit");
expect(authorize(subject, "report:update", { ...report, tenantId: "B" }, context).effect)
  .toBe("Deny");
expect(authorize(subject, "report:update", { ...report, ownerId: "u2" }, context).effect)
  .toBe("Deny");
expect(authorize(subject, "report:update", { ...report, status: "locked" }, context).effect)
  .toBe("Deny");
expect(authorize({ ...subject, scopes: ["report:read"] },
  "report:update", report, context).effect).toBe("Deny");
```

Các lệnh `expect` giả định runner kiểm thử như Jest/Vitest. Cần thêm **integration test** với session, PIP, database và endpoint thực để xác minh thuộc tính được lấy từ nguồn tin cậy, filter danh sách thật sự áp dụng và điều kiện cập nhật là nguyên tử. Một unit test chỉ chứng minh hàm `authorize` đúng với input được đưa vào, chưa chứng minh API không tin dữ liệu giả mạo từ client.

## 12. Quy trình áp dụng least privilege cho API đang vận hành

Khi cải tiến hệ thống có sẵn, làm theo thứ tự giảm rủi ro:

1. **Kiểm kê** endpoint, hành động nghiệp vụ, loại subject (người dùng/service), scope/role đang có và dữ liệu bị ảnh hưởng.
2. **Định nghĩa ma trận quyền** theo hành động, đối tượng, tenant và ngữ cảnh; tách quyền tác động lớn như export, approve, delete.
3. **Xác định nguồn thuộc tính đáng tin** cho role, membership, owner, trạng thái, chính sách và độ mới dữ liệu.
4. **Áp kiểm tra tập trung có thể tái sử dụng** ở API/service, đồng thời ràng buộc truy vấn dữ liệu theo tenant/đối tượng và allowlist trường.
5. **Đặt mặc định từ chối** cho route/action không được khai báo và cho lỗi của PDP/PIP; kiểm tra đường đi thay thế (batch, nội bộ, GraphQL, admin API).
6. **Tạo bộ test phủ các chiều vượt quyền** và kiểm tra trước/sau khi thu hồi quyền hoặc thay đổi trạng thái tài nguyên.
7. **Triển khai và giám sát**: audit lý do từ chối, lỗi lookup, quyền hiếm dùng, scope quá rộng và ngoại lệ khẩn cấp. Nếu phải chuyển từ quyền rộng sang quyền hẹp, đánh giá ảnh hưởng khách hàng và triển khai chính sách có phiên bản.

Ví dụ, nếu một service cũ đang dùng token `reports:*` cho cả đọc tiêu đề và xóa, cần thống kê những hành động thực sự được dùng rồi phát hành token/service identity mới chỉ có `report:read`. Thay đổi phải được kiểm thử tại các endpoint và các job liên quan, tránh làm gián đoạn chức năng hợp lệ hoặc bỏ quên đường gọi phụ.

## 13. Bài tập tình huống

Một API có ba tenant `alpha`, `beta`, `gamma`. Lan là `editor` của `alpha`, sở hữu báo cáo `R-10` và có token scope `report:read report:update`. Lan gọi lần lượt:

1. `GET /reports/R-10` khi báo cáo là `public`.
2. `PATCH /reports/R-10` sau khi báo cáo chuyển sang `locked`.
3. `PATCH /reports/R-11` với `R-11` do đồng nghiệp trong `alpha` sở hữu.
4. `GET /reports/R-20` với `R-20` thuộc `beta`.
5. `POST /reports/export` với yêu cầu xuất toàn bộ báo cáo của `alpha`.
6. `PATCH /reports/R-10` cùng body `{"title":"Sửa","tenantId":"beta","ownerId":"lan"}`.

**Hãy xác định Permit/Deny cho từng yêu cầu theo chính sách ví dụ trong bài**, chỉ ra thuộc tính PDP phải lấy từ PIP và nêu cách PEP xử lý body ở tình huống 6.

**Gợi ý:** Trường hợp 1 được phép nếu danh tính, session, tenant và role đều hợp lệ; các trường hợp 2–5 bị từ chối vì trạng thái khóa, khác chủ sở hữu, khác tenant và thiếu `report:export`. Ở trường hợp 6, API không cho client tự sửa `tenantId` hay `ownerId`; đồng thời yêu cầu vẫn không được cập nhật vì `R-10` đang `locked`. Nếu trạng thái tài nguyên hoặc role thay đổi giữa kiểm tra và ghi, phải đánh giá/ghi với cơ chế nhất quán thích hợp.

## 14. Ghi nhớ

**Least privilege cho API** là giới hạn quyền ở **từng hành động, tài nguyên, tenant, trường dữ liệu và ngữ cảnh**, cho cả người dùng lẫn service account. Authentication chỉ xác nhận danh tính; scope, role, ownership và thuộc tính phải được kết hợp thành quyết định cấp quyền nhất quán. PEP phải bảo vệ endpoint thực tế trên server, PIP cung cấp dữ liệu đáng tin, PDP từ chối khi thiếu quyền hoặc không đánh giá an toàn được. Truy vấn dữ liệu và thao tác ghi phải tiếp tục duy trì ranh giới đó; kiểm toán và kiểm thử các tình huống vượt quyền giúp bảo đảm chính sách có hiệu lực ngoài lý thuyết.
