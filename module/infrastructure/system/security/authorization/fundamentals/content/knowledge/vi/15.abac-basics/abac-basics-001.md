# Attribute-based authorization: phân quyền dựa trên thuộc tính (ABAC)

Một quản lý có vai trò `manager` được xem báo cáo của nhóm mình. Tuy nhiên, báo cáo R-18 chứa thông tin lương ở mức `restricted`; người này chỉ được phép xử lý dữ liệu ở mức `confidential`. Nếu hệ thống chỉ kiểm tra “có role manager”, thông tin nhạy cảm có thể bị lộ. Trường hợp khác: người quản lý được xem báo cáo nhưng không được xuất toàn bộ dữ liệu ra CSV khi chưa có mục đích nghiệp vụ được phê duyệt.

**Attribute-based authorization** là cách ra quyết định cấp quyền dựa trên **thuộc tính của chủ thể, hành động, tài nguyên và ngữ cảnh** của chính yêu cầu đang xử lý. Mô hình thường gọi là **ABAC (Attribute-Based Access Control)**.

Thay vì chỉ hỏi “người dùng thuộc role nào?”, ABAC có thể hỏi thêm: “Người đó thuộc tenant và nhóm nào?”, “Tài nguyên có độ nhạy cảm gì?”, “Đang yêu cầu đọc, sửa hay xuất?”, “Tài nguyên ở trạng thái nào?” và “Các điều kiện hiện tại có hợp lệ không?”.

Bài học này thuộc module `SECURITY_AUTHORIZATION_FUNDAMENTALS`: mục tiêu là hiểu cách ABAC đưa ra quyết định và thực thi ở **server**, kết hợp với RBAC, quyền cấp đối tượng, tenant isolation, kiểm toán và kiểm thử vượt quyền.

## 1. ABAC là gì?

Một quyết định authorization có thể được biểu diễn như sau:

```text
authorize(subject, action, resource, context)
    -> ALLOW | DENY
```

Trong ABAC, mỗi thành phần cung cấp những **attribute** (thuộc tính) có ý nghĩa đối với chính sách:

| Thành phần | Thuộc tính điển hình | Ví dụ |
| --- | --- | --- |
| **Subject** | `userId`, `tenantId`, `role`, `department`, `teamIds`, `clearance`, trạng thái membership | Lan thuộc team Finance của tenant A, clearance confidential |
| **Action** | Tên thao tác và mức độ tác động | `report.read`, `report.update`, `report.export` |
| **Resource** | `id`, `tenantId`, `ownerId`, `teamId`, `classification`, `state` | R-17 thuộc A, team Finance, classification confidential |
| **Environment / context** | Thời điểm, độ mới của MFA, purpose đã được duyệt, phiên giao dịch, chính sách đang áp dụng | MFA xác minh cách đây 2 phút, mục đích export hợp lệ |

**ABAC không nhất thiết phải dùng tất cả thuộc tính trong mọi quyết định.** Một policy đơn giản có thể chỉ xét tenant và owner; policy khác cần độ nhạy cảm dữ liệu, trạng thái, thời gian hoặc quan hệ nhóm. Chỉ thêm thuộc tính nếu chúng có vai trò rõ ràng trong nhu cầu bảo vệ.

Ví dụ một quy tắc đọc:

```text
ALLOW report.read khi:
  subject.active = true
  AND subject.tenantId = resource.tenantId
  AND subject.teamIds chứa resource.teamId
  AND subject.clearance >= resource.classification
  AND action = report.read

Nếu thiếu căn cứ cấp phép hoặc điều kiện không đúng => DENY.
```

Tại đây, **cùng role** chưa chắc có cùng kết quả: hai manager ở hai nhóm khác nhau có thể chỉ được đọc tập báo cáo của nhóm mình. Một người có quyền đọc báo cáo `internal` cũng chưa chắc được đọc báo cáo `restricted`.

### Phân biệt authentication với authorization

**Authentication** xác minh danh tính: token/session của Lan có hợp lệ không, service gọi thực sự là service nào. **Authorization** đánh giá yêu cầu cụ thể: Lan có được đọc **R-17** tại thời điểm này không?

Các thuộc tính như `role` hay `teamIds` có thể xuất phát từ danh tính đã xác thực hoặc membership trên server, nhưng chỉ có token hợp lệ **không** chứng minh mọi thuộc tính vẫn còn hiệu lực. User có thể bị chuyển nhóm, rời tenant hoặc thu hồi quyền sau khi token được phát hành.

## 2. ABAC khác RBAC và quyền cấp đối tượng như thế nào?

Không cần chọn đúng **một** mô hình cho toàn hệ thống. Nhiều ứng dụng dùng RBAC cho quyền thao tác cơ sở, ABAC cho điều kiện phụ thuộc dữ liệu/ngữ cảnh, và ACL hoặc quan hệ để giới hạn đối tượng cụ thể.

| Mô hình | Trọng tâm | Ví dụ | Giới hạn nếu dùng riêng |
| --- | --- | --- | --- |
| **RBAC** | Role → permission | `editor` có `document.update` | Có role chưa đủ để biết được sửa *tài liệu nào* |
| **ABAC** | Điều kiện trên thuộc tính | Cho sửa nếu đúng tenant, đúng team và `state=draft` | Cần dữ liệu thuộc tính đúng, nhất quán và chính sách dễ kiểm toán |
| **Object-level ACL / grant** | Quyền trên từng đối tượng | Bình được `document.read` trên D-10 | Nhiều grant cần quản lý vòng đời, scope và thu hồi |
| **ReBAC (relationship-based)** | Quan hệ giữa các thực thể | Người dùng là thành viên dự án chứa tài liệu | Cần xác định/kiểm tra quan hệ đúng thời điểm |

Ví dụ kết hợp:

```text
RBAC:     role analyst được report.read
Object:   analyst là thành viên team sở hữu R-17, hoặc có ACL đọc R-17
ABAC:     tenant trùng, clearance đủ, report không bị chặn theo state
Kết quả: ALLOW khi tất cả điều kiện bắt buộc đều đúng.
```

Một thuộc tính ABAC có thể mang thông tin quan hệ (`teamIds`, `ownerId`), nhưng hệ thống vẫn cần **nguồn sự thật** để chứng minh quan hệ đó. Chỉ vì client gửi `ownerId = currentUser` không có nghĩa người đó thực sự là chủ sở hữu.

### Khi nào ABAC hữu ích?

ABAC phát huy tác dụng khi quyền phụ thuộc vào những điều kiện khó mô tả bằng một danh sách role nhỏ:

- Người có role `editor` chỉ sửa dữ liệu thuộc dự án được phân công.
- Dữ liệu `restricted` đòi hỏi clearance hoặc điều kiện kiểm soát bổ sung.
- Tài liệu chỉ được sửa ở trạng thái `draft`.
- Thao tác xuất dữ liệu cần MFA đủ mới hoặc mục đích nghiệp vụ đã duyệt.
- Người quản lý được phê duyệt yêu cầu khi số tiền nằm trong hạn mức.
- Một service được truy cập tài nguyên chỉ trong tenant và audience đã được ủy quyền.

Nếu dùng RBAC thuần để diễn đạt tất cả tổ hợp trên, dễ xuất hiện *role explosion*: các vai trò như `editor_finance_confidential_draft` hoặc `manager_tenantA_project7_export` trở nên khó quản lý. ABAC cho phép định nghĩa **quy tắc kết hợp các thuộc tính** thay vì tạo role mới cho từng trường hợp.

## 3. Bốn nhóm thuộc tính và nguồn tin cậy

### Thuộc tính chủ thể (Subject attributes)

Ví dụ: `id`, trạng thái tài khoản, membership tenant, role, nhóm, clearance, quan hệ được ủy quyền.

**Nguồn nên dùng:** hệ thống danh tính, kho membership, dịch vụ quản lý nhóm hoặc grant đã được server xác minh. Không tin trực tiếp dữ liệu từ request body như:

```json
{
  "role": "admin",
  "tenantId": "tenant-A",
  "clearance": "restricted"
}
```

User có thể tự gửi JSON như trên. Server phải xác định role và clearance từ cơ chế cấp quyền có thẩm quyền, không để client “chọn” thuộc tính để tăng quyền.

### Thuộc tính tài nguyên (Resource attributes)

Ví dụ: ID, tenant sở hữu, nhóm/dự án chứa tài nguyên, người tạo, phân loại nhạy cảm, trạng thái nghiệp vụ, phiên bản.

Một báo cáo có thể có dữ liệu:

```json
{
  "id": "R-17",
  "tenantId": "tenant-A",
  "teamId": "finance",
  "ownerId": "user-mai",
  "classification": "confidential",
  "state": "draft",
  "version": 8
}
```

Các trường phải được lấy từ **resource thực trong database hoặc nguồn tin cậy tương đương**. Nếu URL ghi `/tenants/A/reports/R-17`, điều đó không chứng minh báo cáo thực sự thuộc tenant A.

Một thuộc tính quan trọng có thể **nhạy cảm hơn tài nguyên bao ngoài**. Ví dụ cả hồ sơ nhân sự là `internal` nhưng trường `salary` là `confidential`; policy cho đọc hồ sơ không tự cho phép đọc từng trường.

### Thuộc tính hành động (Action attributes)

`report.read`, `report.update`, `report.approve`, `report.export` và `report.share` là **những hành động khác nhau** dù có thể nằm trên cùng resource.

| Action | Điều kiện ABAC minh họa |
| --- | --- |
| `report.read` | Cùng tenant, đúng nhóm/phạm vi, clearance đáp ứng |
| `report.update` | Có quyền update, report đang `draft` |
| `report.approve` | Đúng giai đoạn, trong hạn mức, không tự duyệt |
| `report.export` | Có quyền export riêng, purpose hợp lệ, MFA đủ mới |
| `report.share` | Người nhận và phạm vi chia sẻ phù hợp độ nhạy cảm |

**Không suy `export` từ `read`**, hoặc `approve` từ `update`. Chính sách phải đánh giá **đúng action** mà handler chuẩn bị thực hiện.

### Thuộc tính môi trường/ngữ cảnh (Environment attributes)

Ví dụ: thời gian hiện tại ở phía server, trạng thái xác thực bổ sung, yêu cầu đã được phê duyệt, điều kiện truy cập hiện tại, nguồn/kênh được xác minh.

Những điều kiện này dễ sai nếu lấy từ client:

- Không lấy `Date.now()` hoặc múi giờ từ trình duyệt làm bằng chứng thời gian cấp quyền.
- Không tin `mfa=true` do client gửi; dùng bằng chứng từ phiên xác thực đã được xác minh.
- Không coi chuỗi `purpose="audit"` client tự khai là **purpose đã được phê duyệt**.
- Không mặc định địa chỉ IP, vị trí địa lý hoặc thiết bị là thuộc tính đáng tin và quyết định duy nhất. Các tín hiệu này có thể thay đổi, bị proxy che hoặc không phù hợp để phân quyền rủi ro cao.

Đặt câu hỏi: **ai tạo giá trị này, ai có thể sửa nó, giá trị được kiểm chứng khi nào và có còn hợp lệ ở thời điểm quyết định không?**

## 4. Đọc một chính sách ABAC từ tình huống thực tế

Giả định ứng dụng báo cáo của tenant A:

- Lan là `analyst`, membership còn hiệu lực, thuộc nhóm Finance, clearance `confidential`.
- R-17 thuộc tenant A, team Finance, classification `confidential`, state `draft`.
- R-18 thuộc tenant A, team HR, classification `internal`.
- R-19 thuộc tenant B, team Finance, classification `internal`.
- R-20 thuộc tenant A, team Finance, classification `restricted`.
- Theo RBAC, `analyst` được `report.read` và `report.export`; action export còn có chính sách riêng.

| Yêu cầu | Các thuộc tính chi phối | Kết quả |
| --- | --- | --- |
| Lan đọc R-17 | Tenant trùng, thuộc Finance, clearance đủ | **ALLOW** nếu điều kiện khác hợp lệ |
| Lan đọc R-18 | Không ở team HR, không có grant đặc biệt | **DENY** dù R-18 ít nhạy cảm |
| Lan đọc R-19 | Báo cáo thuộc tenant B | **DENY** dù tên nhóm trùng |
| Lan đọc R-20 | Clearance confidential không đủ cho restricted | **DENY** |
| Lan export R-17 chưa có purpose được duyệt | Action export yêu cầu purpose hợp lệ | **DENY export** dù được read |
| Lan sửa R-17 nếu analyst không có permission update | RBAC không cấp action update | **DENY update** |
| Lan đọc tài liệu không có classification đáng tin | Thiếu đầu vào chính sách bắt buộc | **Không thực thi**; lỗi đánh giá hoặc từ chối theo hợp đồng |

Đây là **chính sách minh họa**, không có quy tắc chung rằng `confidential` luôn lớn hơn `internal` trong mọi tổ chức. Tổ chức cần định nghĩa nhãn và độ ưu tiên cụ thể trước khi dùng so sánh.

### Policy không chỉ là một phép so sánh

Nếu chỉ kiểm tra `clearance >= classification`, Lan có thể đọc dữ liệu tenant B miễn dữ liệu “ít nhạy cảm”. Sai vì **clearance không thay thế tenant isolation hoặc quyền cấp đối tượng**.

Quy tắc tổng hợp:

```text
ALLOW khi
  subject có danh tính và membership hợp lệ
  AND resource đã được tải từ nguồn tin cậy
  AND subject.tenantId == resource.tenantId
  AND role cho phép action
  AND subject có quan hệ/grant với đúng resource cho action
  AND subject.clearance đáp ứng resource.classification
  AND resource.state hợp lệ cho action
  AND context đáp ứng các điều kiện bổ sung của action
  AND không có explicit DENY ưu tiên

Ngược lại: không thực thi action.
```

## 5. PDP, PEP và luồng ra quyết định

**Policy Decision Point (PDP)** đánh giá thuộc tính và trả kết quả. **Policy Enforcement Point (PEP)** đứng tại server để thực thi: chỉ chạy action khi nhận quyết định Permit phù hợp, thỏa mọi nghĩa vụ bắt buộc.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as API / PEP
    participant ATTR as Membership / Resource / ACL
    participant PDP as Policy Decision
    participant DB as Business data
    U->>API: Request action + resource ID
    API->>API: Xác thực danh tính
    API->>ATTR: Nạp thuộc tính tin cậy theo tenant/resource
    ATTR-->>API: Subject + resource + scope + context
    API->>PDP: Đánh giá ABAC với action thực
    PDP-->>API: PERMIT / DENY / INDETERMINATE
    alt PERMIT và đủ nghĩa vụ
        API->>DB: Đọc/ghi trong phạm vi được cho phép
        DB-->>API: Kết quả
        API-->>U: Dữ liệu đã lọc / phản hồi hợp lệ
    else DENY hoặc không đánh giá được
        API-->>U: Từ chối/lỗi, không thực thi
    end
```

Không được nhầm **xác thực thành công** với **được cấp quyền**. Cũng không được coi “PDP không trả DENY” là PERMIT. Một số engine có kết quả nội bộ như `NotApplicable` hoặc `Indeterminate`; điểm thực thi phải quy định rõ cách xử lý và **fail closed** khi chưa có quyết định cho phép hợp lệ.

### Obligation sau quyết định

Quyết định có thể kèm **nghĩa vụ bắt buộc**:

```json
{
  "effect": "PERMIT",
  "obligations": [
    { "type": "omitFields", "fields": ["salary"] },
    { "type": "audit", "event": "REPORT_READ" }
  ]
}
```

PEP phải loại bỏ trường `salary` và hoàn thành audit theo hợp đồng trước khi phát dữ liệu. Nếu không hỗ trợ nghĩa vụ bắt buộc, không được trả response gốc rồi bỏ qua nó.

Trong kiến trúc nhiều service, gateway, API, worker, GraphQL resolver và download handler đều có thể là PEP. Cần bảo vệ **mọi lối vào có thể thực hiện action**, không chỉ một route trong frontend.

## 6. Ví dụ TypeScript: ABAC kết hợp RBAC, tenant và object grant

Giả sử mỗi report thuộc một tenant và một nhóm. Role quy định action nền, còn ABAC kiểm tra ranh giới tenant, thành viên nhóm, classification, trạng thái và điều kiện export.

Chính sách minh họa:

1. Người dùng phải có membership còn hoạt động trong tenant của report.
2. Role phải được phép action; `viewer` chỉ đọc, `analyst` được đọc/xuất, `editor` được đọc/sửa.
3. Người gọi phải thuộc nhóm của report **hoặc** có grant cấp đối tượng được server xác minh **cho action đó**.
4. Clearance phải đáp ứng classification.
5. Chỉ sửa report ở trạng thái `draft`.
6. Export report `restricted` bị cấm trong luồng thông thường; report khác cần mục đích đã duyệt và MFA trong 5 phút gần nhất.

```ts
type Action = "report.read" | "report.update" | "report.export";
type Role = "viewer" | "analyst" | "editor";
type Sensitivity = "internal" | "confidential" | "restricted";

type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  role: Role;
  teamIds: readonly string[];
  clearance: Sensitivity;
};

type Report = {
  id: string;
  tenantId: string;
  teamId: string;
  classification: Sensitivity;
  state: "draft" | "published" | "archived";
  version: number;
};

type Context = {
  nowMs: number;
  recentMfaAtMs: number | null;
  exportPurposeApproved: boolean;
  // Grant đã được server nạp riêng cho subject + report + tenant.
  verifiedObjectActions: ReadonlySet<Action>;
};

type Decision =
  | { effect: "ALLOW"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const roleActions: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["report.read"]),
  analyst: new Set(["report.read", "report.export"]),
  editor: new Set(["report.read", "report.update"]),
};

const sensitivityLevel: Record<Sensitivity, number> = {
  internal: 0,
  confidential: 1,
  restricted: 2,
};

const MAX_MFA_AGE_MS = 5 * 60 * 1000;

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorizeReport(
  subject: Subject | null,
  action: Action,
  report: Report | null,
  context: Context,
): Decision {
  if (!subject || !subject.active) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (!report) return deny("RESOURCE_UNAVAILABLE");
  if (!Number.isSafeInteger(context.nowMs) || context.nowMs <= 0) {
    return deny("INVALID_TRUSTED_TIME");
  }

  if (subject.tenantId !== report.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (roleActions[subject.role]?.has(action) !== true) {
    return deny("ACTION_NOT_GRANTED");
  }

  const sameTeam = subject.teamIds.includes(report.teamId);
  const directGrant = context.verifiedObjectActions.has(action);
  if (!sameTeam && !directGrant) {
    return deny("OBJECT_SCOPE_DENIED");
  }

  const clearanceLevel = sensitivityLevel[subject.clearance];
  const resourceLevel = sensitivityLevel[report.classification];
  if (clearanceLevel === undefined || resourceLevel === undefined ||
      clearanceLevel < resourceLevel) {
    return deny("CLASSIFICATION_DENIED");
  }

  if (action === "report.update" && report.state !== "draft") {
    return deny("REPORT_NOT_EDITABLE");
  }

  if (action === "report.export") {
    if (report.classification === "restricted") {
      return deny("RESTRICTED_EXPORT_FORBIDDEN");
    }
    if (!context.exportPurposeApproved) {
      return deny("EXPORT_PURPOSE_NOT_APPROVED");
    }
    if (context.recentMfaAtMs === null ||
        !Number.isSafeInteger(context.recentMfaAtMs) ||
        context.recentMfaAtMs > context.nowMs ||
        context.nowMs - context.recentMfaAtMs > MAX_MFA_AGE_MS) {
      return deny("RECENT_MFA_REQUIRED");
    }
  }

  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

Đây là một **policy minh họa** chứ không phải quy tắc chung bắt buộc. Vai trò, mức classification, ngưỡng MFA 5 phút và cách kết hợp quyền nhóm/ACL phải được doanh nghiệp xác định theo rủi ro. Đặc biệt, không nên coi thời gian MFA “5 phút” là tiêu chuẩn pháp lý hoặc chuẩn áp dụng cho mọi hệ thống.

**Nguồn thuộc tính phải đáng tin cậy:**

- `subject.role` và `subject.teamIds`: từ membership được server xác minh; không từ request body.
- `report.tenantId`, `report.classification`, `report.state`: từ resource thật; không từ query string.
- `verifiedObjectActions`: ACL/grant kiểm chứng cho **đúng actor, report và tenant**, không phải một tập quyền tùy ý client gửi.
- `recentMfaAtMs`: từ phiên đã xác thực/cơ chế assurance tin cậy, không từ header `mfa=true`.
- `exportPurposeApproved`: từ quy trình approval/nguồn tin cậy, không chỉ là chuỗi “purpose” client tự khai.

Hàm `authorizeReport` là **PDP thuần**, nên không có side effect. Nó cũng không thực thi việc giảm trường, audit, transaction hay tạo CSV: những việc đó thuộc PEP và lớp nghiệp vụ.

### Tại endpoint phải nạp thuộc tính theo resource thực

```ts
async function readReportEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    const membership = await loadActiveMembership({
      userId: principal.id,
      tenantId: request.params.tenantId,
    });
    if (!membership) return forbidden();

    // Không tin reportId hoặc tenantId là bằng chứng quyền.
    const report = await db.reports.findOne({
      id: request.params.reportId,
      tenantId: membership.tenantId,
    });
    if (!report) return notFound();

    // Phải truy vấn grant của ĐÚNG subject, resource và tenant.
    const objectActions = await loadVerifiedObjectActions({
      userId: principal.id,
      reportId: report.id,
      tenantId: report.tenantId,
    });

    const context: Context = {
      nowMs: Date.now(), // Đồng hồ server.
      recentMfaAtMs: await verifiedMfaTime(principal),
      exportPurposeApproved: false, // Không cần cho action read.
      verifiedObjectActions: objectActions,
    };

    const decision = authorizeReport(
      membership,
      "report.read",
      report,
      context,
    );
    if (decision.effect !== "ALLOW") return forbidden();

    // Projection/field-level policy phải được áp dụng nếu report có
    // các trường nhạy cảm hơn mức classification của toàn report.
    const safeView = await buildAuthorizedReportView(
      membership, report,
    );
    await writeMandatoryReadAudit(principal.id, report.id);

    return ok(safeView);
  } catch (error) {
    await reportOperationalErrorSafely(error);
    return serviceUnavailable(); // Lỗi không được thành PERMIT.
  }
}
```

Ví dụ này là **pseudocode**: `authenticate`, `db`, `buildAuthorizedReportView` và các helper đại diện cho API đã có của ứng dụng. Khi dùng thực tế cần xác thực schema dữ liệu nhận từ HTTP/DB/service, tránh để role hoặc classification ngoài danh mục đi vào policy không được kiểm tra.

Với `report.update`, ngoài quyết định ABAC còn cần **validate trường được sửa**, kiểm tra trạng thái/`version` trong câu lệnh cập nhật nguyên tử và giữ quyền nhất quán khi membership/ACL thay đổi đồng thời. Với `report.export`, cần áp đúng action export, tạo file an toàn, thực thi obligations và kiểm tra lại quyền theo hợp đồng nếu job chạy nền.

### Những gì mã minh họa chưa bao phủ

Hàm không biểu diễn đầy đủ policy cho trường dữ liệu, delegated subject, tenant admin đặc biệt, quy tắc đồng tiền/hạn mức hoặc quan hệ dự án nhiều tầng. Đừng biến một ví dụ ngắn thành “policy chung” bằng cách bỏ các điều kiện đặc thù của sản phẩm.

## 7. Dữ liệu thuộc tính: độ tin cậy, độ mới và vòng đời

Một chính sách ABAC chính xác về logic vẫn có thể cấp quyền sai nếu **attribute đầu vào sai hoặc đã cũ**.

### Nguồn gốc và thẩm quyền

| Thuộc tính | Nguồn nên tin cậy | Vấn đề phải kiểm soát |
| --- | --- | --- |
| Membership/role | IAM hoặc database membership của tenant | User đổi vai trò hoặc rời tenant |
| Team/project | Quan hệ dự án phía server | Thành viên bị loại khỏi nhóm, tài liệu di chuyển nhóm |
| Classification | Metadata do service tài nguyên quản trị | Nhãn bị hạ trái phép, thiếu nhãn hoặc đổi nhãn |
| Owner | Resource thực trong database | Client giả mạo `ownerId` hoặc owner thay đổi |
| Clearance | Cơ chế phê duyệt cấp clearance | Không cấp clearance chỉ do người dùng tự khai |
| MFA freshness | Phiên xác thực được xác minh | Phiên hết hạn, mốc thời gian giả, token không đồng bộ |
| Purpose approval | Quy trình phê duyệt nghiệp vụ | Purpose tự khai không bằng purpose đã được duyệt |
| Object grant | ACL/quan hệ đúng resource và action | Grant bị thu hồi nhưng cache chưa cập nhật |

### Thiếu thuộc tính phải xử lý ra sao?

Giả sử không đọc được `classification` của R-17 vì dịch vụ metadata lỗi. Không thể tự gán `internal` cho nhanh rồi cho phép. Khi một thuộc tính **bắt buộc để đánh giá policy** không khả dụng, hệ thống phải **không thực thi action**, phân loại lỗi phù hợp và ghi nhận giám sát.

Phân biệt:

- **DENY:** chính sách kiểm tra đầy đủ và kết luận chủ thể không có quyền.
- **NOT_APPLICABLE:** không có policy cấp phép cho yêu cầu.
- **INDETERMINATE:** không thể đánh giá vì lỗi hoặc thiếu dữ liệu tin cậy bắt buộc.

Các engine có tên gọi khác nhau, nhưng **chỉ PERMIT hợp lệ** mới được tiếp tục thực thi. Lỗi database hoặc PDP không được biến thành kết quả ALLOW.

### Cache và thu hồi quyền

Để giảm độ trễ, hệ thống có thể cache membership, nhóm hoặc policy decision. Cần đánh giá rủi ro:

1. Cache key phải gắn đúng `subject, action, resource, tenant` và những yếu tố ngữ cảnh ảnh hưởng quyết định.
2. TTL/phiên bản phải phản ánh yêu cầu thu hồi role/grant.
3. Thay đổi resource, classification, nhóm hoặc policy phải làm cache hết hiệu lực khi cần.
4. Không dùng bản payload đã cấp quyền cho admin để trả nguyên cho user ít quyền.
5. Với hành động nhạy cảm, có thể cần đánh giá lại quyền tại thời điểm commit hoặc cấp dữ liệu.

Nếu một user bị loại khỏi P-10 nhưng quyền đọc cũ vẫn còn trong cache một giờ, ABAC đã đánh giá theo thuộc tính **không còn đúng**. Thu hồi quyền cần chiến lược nhất quán rõ ràng chứ không chỉ sửa một dòng database.

## 8. Quy tắc kết hợp, ưu tiên và deny by default

Một hệ thống thường có nhiều policy:

```text
P1: RBAC cho role analyst được report.read
P2: ABAC yêu cầu subject.tenantId = report.tenantId
P3: Resource thuộc team subject đang tham gia hoặc có ACL
P4: classification không vượt clearance
P5: DENY report.export khi classification = restricted
```

**Không được nối các quy tắc thành “chỉ cần một policy Permit là đủ”** nếu các điều kiện bảo vệ phải đồng thời đúng. Ví dụ P1 cho phép role analyst đọc không được tự vượt qua P2 về tenant.

Có thể diễn đạt một quyết định ABAC theo cấu trúc:

```mermaid
flowchart TD
    A["Request subject + action + resource + context"] --> B{"Danh tính và membership hợp lệ?"}
    B -- "Không" --> Z["DENY / không thực thi"]
    B -- "Có" --> C{"Đúng tenant?"}
    C -- "Không" --> Z
    C -- "Có" --> D{"Role cho phép action?"}
    D -- "Không" --> Z
    D -- "Có" --> E{"Quan hệ/grant đúng resource?"}
    E -- "Không" --> Z
    E -- "Có" --> F{"Thuộc tính và ngữ cảnh thỏa policy?"}
    F -- "Không / thiếu dữ liệu" --> Z
    F -- "Có" --> G["PERMIT với obligations phù hợp"]
    G --> H["PEP xác minh nghĩa vụ, rồi mới thực thi"]
```

Nếu dùng policy engine có nhiều rule, cần định nghĩa thuật toán *combining* (ví dụ **deny-overrides** cho những điều kiện cấm ưu tiên) và cách hợp nhất **obligations**. Hành vi phụ thuộc từng engine, không được tự khẳng định mọi hệ thống tự động ưu tiên Deny theo cùng một cách.

### Tránh policy mâu thuẫn

Ví dụ:

- Policy A: analyst được đọc report của nhóm.
- Policy B: tài liệu `restricted` chỉ được xem bởi user có clearance tương ứng.
- Policy C: tenant admin được đọc mọi báo cáo trong tenant.

Nếu P3 được triển khai thành `OR role = tenant_admin` ở ngoài các điều kiện bảo vệ khác, admin có thể đọc cả dữ liệu `restricted` không được phép. Hãy quy định rõ **quyền admin có phải tuân thủ classification và tenant không**, và kiểm thử trường hợp đặc biệt.

## 9. ABAC ở server: không chỉ với một GET

**Đánh giá tại server** phải bao phủ mọi lối vào có thể thực hiện action. Frontend ẩn nút không ngăn người dùng gọi API trực tiếp.

| Đường thao tác | Điều cần kiểm tra | Lỗi dễ gặp |
| --- | --- | --- |
| `GET /reports/:id` | Đúng tenant, scope, classification và quyền read | Đoán ID để đọc báo cáo khác (BOLA/IDOR) |
| `PATCH /reports/:id` | Có update, state hợp lệ, field allowlist, version nhất quán | Được read thì cũng sửa được |
| `POST /reports/:id/export` | Export riêng, mục đích và MFA hợp lệ, tập dữ liệu đúng quyền | Có read thì được export toàn bộ |
| `GET /reports` / search | Lọc theo quyền trước trả list, count, pagination, snippet | Danh sách làm lộ report ngoài scope |
| `POST /reports/bulk-update` | Kiểm tra từng report và điều kiện trạng thái | Chỉ kiểm tra ID đầu tiên rồi sửa cả lô |
| GraphQL/field resolver | Quyền ở cấp record và cấp field | Trả field `salary` trong nested resolver |
| Worker tạo PDF/CSV | Quyền/delegation của người khởi tạo, đúng thời điểm và scope | Service account bỏ qua kiểm tra |
| File download/signed URL | Quyền cấp URL, thời hạn và khả năng dùng lại | URL có thể bị chia sẻ ngoài quyền |
| Cache/search index | Khóa và lọc theo tenant, subject, classification phù hợp | User ít quyền nhận cache của admin |
| WebSocket/RPC | Kiểm tra action/resource từng sự kiện nhạy cảm | Chỉ xác thực kết nối ban đầu |

### Độ nhạy cảm ở cấp trường và dữ liệu dẫn xuất

Một báo cáo `internal` có thể chứa một trường `salary` ở mức `confidential`. Nếu policy chung chỉ đánh giá classification của report, có thể lộ field nhạy cảm. Cần kiểm soát cấp trường, projection hoặc masking theo chính sách:

```json
{
  "id": "R-17",
  "title": "Báo cáo tháng 11",
  "department": "Finance"
}
```

Đây là ví dụ response cho người không được xem salary; backend **không được trả salary rồi chỉ ẩn trên UI**. Với export, aggregate hoặc PDF, cần kiểm tra **mọi dữ liệu thực sự xuất ra**, gồm tài liệu đính kèm và kết quả suy luận.

### Thao tác ghi và lỗi cạnh tranh

Một request có thể được ALLOW khi report còn `draft`. Nhưng sau đó người khác chuyển report thành `published` trước khi câu lệnh update chạy. Nếu backend chỉ kiểm tra một lần mà ghi vô điều kiện, điều kiện ABAC “chỉ sửa draft” có thể bị vượt qua.

Một câu lệnh ghi có ràng buộc giúp bảo vệ trạng thái:

```sql
UPDATE reports
SET title = :validatedTitle,
    version = version + 1
WHERE id = :verifiedReportId
  AND tenant_id = :verifiedTenantId
  AND state = 'draft'
  AND version = :expectedVersion;
```

Nếu không cập nhật đúng một bản ghi, trả conflict hoặc đánh giá lại theo quy trình. Và nếu membership/grant có thể bị thu hồi đồng thời, chỉ kiểm tra `version` của report **chưa đủ**: cần mô hình giao dịch hoặc kiểm tra quyền nhất quán thích hợp với yêu cầu nghiệp vụ.

## 10. Kiểm thử ABAC theo bảng quyết định

Kiểm thử tốt phải thay đổi **từng nhóm thuộc tính** trong subject–action–resource–context. Chỉ có test role `admin` và `viewer` sẽ không phát hiện lỗi sai tenant, sai team, classification hoặc thời gian.

Giả định test fixture:

```text
Lan:
  tenant A, analyst, active
  teamIds = [Finance]
  clearance = confidential
  object grant trên R-18: report.read
R-17:
  tenant A, team Finance, confidential, draft
R-18:
  tenant A, team HR, internal, draft
R-19:
  tenant B, team Finance, internal, draft
R-20:
  tenant A, team Finance, restricted, draft
R-21:
  tenant A, team Finance, internal, published
```

| Ca | Subject, action, resource, context | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan `report.read` R-17 | **ALLOW** |
| 2 | Lan `report.read` R-18 với grant đọc đúng ID | **ALLOW** nếu điều kiện khác hợp lệ |
| 3 | Lan `report.export` R-18 khi chỉ có grant đọc và không ở team HR | **DENY** vì grant không bao phủ export |
| 4 | Lan `report.read` R-19 tenant B | **DENY** |
| 5 | Lan `report.read` R-20 restricted | **DENY** do clearance |
| 6 | Lan `report.export` R-17, purpose chưa phê duyệt | **DENY** |
| 7 | Lan `report.export` R-17, purpose hợp lệ, MFA 2 phút trước | **ALLOW** nếu các điều kiện khác đúng |
| 8 | Lan export R-17, MFA 10 phút trước | **DENY** trong policy ví dụ |
| 9 | Lan export R-17, `mfaAtMs` do client tự gửi | **Không dùng dữ liệu tự khai** làm căn cứ ALLOW |
| 10 | Lan dùng role analyst để `report.update` R-17 | **DENY** vì role không cho update |
| 11 | Editor A được phân công sửa R-21 `published` | **DENY** do state |
| 12 | Report thiếu classification đáng tin | **Không thực thi**; lỗi đánh giá / deny theo hợp đồng |
| 13 | Membership Lan không còn `active` | **DENY** |
| 14 | R-17 đổi team trong lúc request chạy | **Không thực thi** dựa trên scope đã mất hiệu lực |
| 15 | Hai request cập nhật cùng report/version | Không commit hai bản ghi trái chính sách |
| 16 | Query list và search có report tenant B | Không trả bản ghi/metadata ngoài quyền |
| 17 | Worker export khi delegated grant đã hết hạn | **Không thực thi** action |
| 18 | PDP timeout hoặc trả kết quả không xác định | **Fail closed**, không phát dữ liệu |
| 19 | PERMIT kèm nghĩa vụ mask nhưng PEP không hỗ trợ | **Không phát dữ liệu nguyên bản** |
| 20 | User cấp thấp yêu cầu cache report của payroll admin | Không nhận payload vượt quyền |

Cần test cả **policy unit tests** lẫn **integration tests qua endpoint thật**. Một hàm `authorizeReport` đúng không bảo vệ được endpoint bỏ quên gọi nó. Với trường hợp Deny, phải xác minh không ghi database, không phát CSV/PDF, không lộ metadata qua lỗi, count hoặc cache.

### Mẫu pseudocode kiểm thử

```ts
test("không được đọc report khác tenant", async () => {
  const response = await api.get("/tenants/B/reports/R-19")
    .asUser("lan-tenant-A");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("Finance");
});

test("được read nhưng chưa chắc được export", async () => {
  const response = await api.post("/tenants/A/reports/R-17/export")
    .asUser("lan-tenant-A")
    .withUnapprovedPurpose();

  expect(response.status).toBe(403);
  expect(await exportedFiles.countFor("R-17")).toBe(0);
});
```

Pseudocode phụ thuộc test framework và hợp đồng API cụ thể. Giá trị là kiểm tra **kết quả và tác động phụ**, không chỉ đường đi trong hàm policy.

## 11. Audit và quản lý vòng đời policy ABAC

ABAC dùng nhiều thuộc tính hơn, nên việc truy vết **vì sao** một quyết định được đưa ra trở nên quan trọng. Audit nên ghi metadata cần thiết và được bảo vệ riêng:

```json
{
  "actorId": "user-lan",
  "tenantId": "tenant-A",
  "action": "report.export",
  "resourceType": "report",
  "resourceId": "R-17",
  "decision": "DENY",
  "reasonCode": "EXPORT_PURPOSE_NOT_APPROVED",
  "policyVersion": "report-abac-v3",
  "correlationId": "req-901"
}
```

Không ghi token, mật khẩu, raw nội dung báo cáo, salary hoặc dữ liệu cá nhân không cần thiết. Reason code nội bộ có thể tiết lộ thông tin về resource; phản hồi API cho người không có quyền nên tránh đưa chi tiết nhạy cảm.

Một chính sách ABAC cần vòng đời quản trị:

1. **Định nghĩa policy có phiên bản:** nêu chủ thể, action, resource, thuộc tính, nguồn dữ liệu, điều kiện Deny/Allow và obligation.
2. **Review với người sở hữu nghiệp vụ/bảo mật:** kiểm tra đúng ý định, phạm vi tenant, tác động đối với role hiện hữu.
3. **Kiểm thử bảng quyết định:** gồm ca Permit, Deny, thuộc tính thiếu/sai, cập nhật đồng thời và đường bypass.
4. **Triển khai kiểm soát:** giám sát sự thay đổi số lượt Deny/Permit, không dùng feature flag để mặc định mở quyền.
5. **Thay đổi và thu hồi:** cập nhật policy, membership, classification/grant và cơ chế cache theo ràng buộc nhất quán.
6. **Audit và giải thích:** giữ policy version và reason code để điều tra khi người dùng báo “tôi từng xem được nhưng nay bị chặn”.

Tránh để chính sách nằm rải rác không đồng bộ ở frontend, API, batch job và worker. Nếu dùng PDP tập trung, vẫn cần mỗi PEP thực thi đúng quyết định và biết xử lý khi dịch vụ policy lỗi.

## 12. Bài tập tình huống

Một hệ thống phê duyệt hợp đồng có hai tenant A và B. Chính sách như sau:

- `legal_reviewer` có `contract.read` trong dự án được phân công.
- `legal_approver` có thể `contract.approve` nếu đúng tenant, contract ở `submitted` và người duyệt **không phải người đã submit**.
- Với contract `restricted`, người duyệt còn cần clearance tương ứng.
- Contract của tenant khác luôn bị chặn.
- `contract.export` là action riêng, cần grant export và nghĩa vụ watermark + audit.
- Nếu thiếu thuộc tính bắt buộc hoặc policy service lỗi, không thực thi.

Dữ liệu:

| Đối tượng | Thuộc tính |
| --- | --- |
| An | Legal approver của tenant A, clearance confidential, thuộc dự án P-1 |
| Bình | Legal reviewer của tenant A, clearance restricted, thuộc P-1 |
| C-10 | tenant A, project P-1, confidential, `submitted`, do Lan submit |
| C-20 | tenant A, project P-1, restricted, `submitted`, do An submit |
| C-30 | tenant B, project P-1, internal, `submitted` |

**Hãy quyết định và nêu điều kiện:**

| Yêu cầu | Đáp án |
| --- | --- |
| An approve C-10 | **ALLOW** nếu role và các điều kiện còn lại hợp lệ |
| An approve C-20 | **DENY**, vừa là người submit vừa thiếu clearance restricted |
| An approve C-30 | **DENY**, khác tenant dù cùng tên dự án |
| Bình đọc C-20 | **ALLOW** nếu role, scope và các điều kiện khác hợp lệ |
| Bình approve C-10 | **DENY**, role reviewer không cho action approve |
| An export C-10 khi chỉ có approve | **DENY** nếu chưa có grant export |
| An approve C-10 khi contract đã được chuyển `approved` | **DENY**, trạng thái không phù hợp |
| An approve khi server không tải được classification | **Không thực thi**, xử lý như lỗi đánh giá phù hợp |
| Worker export khi PDP trả Permit nhưng watermark thất bại | **Không cấp file tải** vì nghĩa vụ bắt buộc chưa hoàn thành |

**Câu hỏi nâng cao:** Nếu Bình được chuyển sang nhóm khác nhưng token cũ vẫn chứa nhóm P-1, điều gì có thể xảy ra nếu API chỉ tin token chưa hết hạn?

**Gợi ý:** Quyền trên P-1 có thể tiếp tục được dùng dù membership thực đã bị thu hồi. Cần chính sách về độ mới của thuộc tính, TTL của token/cache, version/epoch hoặc kiểm tra nhóm hiện tại ở server, phù hợp yêu cầu thu hồi và rủi ro của action. Không “vá” lỗi bằng cách cho mọi người có role `legal_reviewer` đọc toàn tenant.

## Ghi nhớ

**Attribute-based authorization (ABAC)** đánh giá quyền theo **thuộc tính của subject, action, resource và context**, chứ không chỉ dựa vào tên role. Trong thực tế, ABAC thường kết hợp với **RBAC, quyền trên từng đối tượng và tenant isolation** để quyết định chính xác ai được làm gì trên tài nguyên nào, khi nào. Dữ liệu thuộc tính phải đến từ nguồn đáng tin cậy, được cập nhật đúng thời điểm và kiểm tra ở **server**; kết quả thiếu hoặc lỗi không được biến thành Permit. Chính sách cần **deny by default, fail closed**, thực thi cả nghĩa vụ bắt buộc, kiểm thử với ma trận thuộc tính và ghi audit có kiểm soát.
