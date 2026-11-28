# Action attribute: thuộc tính của hành động trong ABAC

Lan là chuyên viên phân tích trong tenant A. Lan được xem báo cáo doanh thu R-17 trên giao diện. Sau khi đọc, Lan gọi API để **xuất toàn bộ báo cáo ra CSV**. Nếu server chỉ kiểm tra rằng Lan “có quyền truy cập báo cáo”, thao tác xuất có thể được cho phép dù chính sách yêu cầu xác thực bổ sung và mục đích xuất dữ liệu đã được phê duyệt.

Vấn đề nằm ở **action**: `report.read` và `report.export` là **hai hành động khác nhau**, có mức tác động và điều kiện kiểm soát khác nhau. Trong mô hình **Attribute-Based Access Control (ABAC)**, chính sách có thể xét **thuộc tính của hành động** (*action attributes*) bên cạnh thuộc tính chủ thể, tài nguyên và ngữ cảnh.

Bài học trả lời bốn câu hỏi:

1. **Action attribute là gì?** Khác tên action, HTTP method và các thuộc tính của resource như thế nào?
2. **Action ảnh hưởng quyết định Permit/Deny ra sao?** Ví dụ khi đọc, sửa, duyệt, chia sẻ và xuất dữ liệu.
3. **Ai xác định action và thuộc tính của nó?** Làm thế nào tránh để client giả mạo action ít nhạy cảm?
4. **Thực thi ở server và kiểm thử thế nào?** Để mọi endpoint, job và truy vấn tuân thủ chính sách.

## 1. Action attribute trong mô hình ABAC

Một yêu cầu phân quyền có thể biểu diễn bằng bốn nhóm dữ liệu:

```text
authorize(
  subject,  // Ai đang thực hiện?
  action,   // Hành động nào đang được yêu cầu?
  resource, // Trên tài nguyên cụ thể nào?
  context   // Trong điều kiện nào?
) -> ALLOW | DENY
```

Trong đó, **action** không nhất thiết chỉ là một chuỗi `"read"` hay `"update"`. Tổ chức có thể định nghĩa action thành một đối tượng có các thuộc tính được kiểm soát:

```json
{
  "id": "report.export",
  "category": "data_transfer",
  "effect": "disclose_data",
  "riskTier": "high",
  "requiresApprovedPurpose": true,
  "requiresRecentMfa": true
}
```

Đây là **cấu trúc ví dụ do ứng dụng định nghĩa**, không phải một schema ABAC chuẩn dùng chung cho mọi sản phẩm. Nó diễn tả ý nghĩa nghiệp vụ của hành động để policy có thể áp dụng những điều kiện thích hợp.

| Thành phần | Thuộc tính ví dụ | Câu hỏi chính |
| --- | --- | --- |
| **Subject** | `id`, `role`, `tenantId`, `teamIds`, trạng thái tài khoản | Người nào, có thẩm quyền và phạm vi gì? |
| **Action** | `id`, `category`, `effect`, `riskTier`, yêu cầu kiểm soát bổ sung | Họ đang muốn thực hiện **thao tác gì**? |
| **Resource** | `id`, `tenantId`, `ownerId`, `classification`, `state` | Hành động lên **đối tượng nào**? |
| **Context** | Thời gian server, bằng chứng MFA, purpose đã duyệt, kênh thực thi | Các điều kiện đang áp dụng có hợp lệ? |

**Điểm phân biệt:** `resource.classification = "restricted"` là **thuộc tính tài nguyên**, không phải action. `action.riskTier = "high"` là **thuộc tính hành động**. `context.mfaVerifiedAtMs` là **bằng chứng ngữ cảnh**; `action.requiresRecentMfa` là chính sách cho biết loại hành động đó cần bằng chứng này.

ABAC cho phép kết hợp tất cả các nhóm thuộc tính trong một quyết định. Không cần tạo một role riêng cho mọi biến thể như `analyst_export_confidential_with_mfa`.

### Tên action và thuộc tính action

Có hai cách diễn đạt thường gặp:

- **Action identifier:** `document.read`, `document.update`, `invoice.approve`. Tên duy nhất giúp gắn permission với thao tác nghiệp vụ.
- **Action metadata/attributes:** `category=data_transfer`, `mutatesResource=false`, `requiresRecentMfa=true`. Metadata giúp policy nhận diện các nhóm hành động hoặc những nghĩa vụ phải áp dụng.

Tên action thường đã đủ cho chính sách nhỏ. Metadata hữu ích khi nhiều action có **điểm chung rõ ràng**, chẳng hạn export báo cáo, xuất danh sách khách hàng và tải tập dữ liệu đều là hoạt động đưa dữ liệu ra ngoài.

Tuy nhiên, metadata là **một phần chính sách có thẩm quyền**, không phải thuộc tính người gọi muốn chọn tùy ý.

## 2. Phân loại action theo hậu quả nghiệp vụ

Cùng một resource có thể hỗ trợ nhiều action. Mỗi action cần chính sách và tên rõ ràng.

| Action | Ý nghĩa | Hậu quả đặc trưng | Kiểm soát có thể cần |
| --- | --- | --- | --- |
| `report.read` | Xem báo cáo trong phạm vi được cấp | Tiết lộ dữ liệu trên một màn hình | Tenant, đối tượng, phân loại, kiểm soát trường |
| `report.list` | Liệt kê báo cáo | Có thể lộ số lượng/tên/metadata | Lọc tập dữ liệu theo quyền trước khi phân trang |
| `report.update` | Thay đổi nội dung báo cáo | Sửa trạng thái dữ liệu | Role update, state, field allowlist, version |
| `report.approve` | Xác nhận báo cáo theo quy trình | Chuyển trạng thái, tạo trách nhiệm | Thẩm quyền duyệt, không tự duyệt, phiên bản |
| `report.export` | Xuất báo cáo thành tệp | Tạo bản sao dữ liệu dễ phát tán | Quyền export riêng, purpose, MFA, audit |
| `report.bulk_export` | Xuất nhiều báo cáo | Tiết lộ lượng dữ liệu lớn | Quyền action bulk, từng resource, hạn mức |
| `report.share` | Cấp quyền cho người nhận khác | Mở rộng tập người truy cập | Quyền share, người nhận, phạm vi và hạn dùng |
| `report.delete` | Xóa báo cáo | Có thể gây mất dữ liệu | Quyền delete, trạng thái và bảo vệ khôi phục |
| `member.role.assign` | Cấp role cho người khác | Mở rộng quyền cho chủ thể khác | Thẩm quyền gán role, tenant, SoD, audit |

Một số tên chứa động từ giống HTTP method nhưng **ý nghĩa do nghiệp vụ xác định**. `approve` có thể là cập nhật trạng thái về mặt database, nhưng **không** nên tự xem là một trường hợp của `update`.

### Action read không đồng nghĩa action export

Người dùng được đọc tài liệu có thể cần xem một số trường đã được masking hoặc bị giới hạn thời gian. Export thường làm phát sinh **bản sao có thể lưu, gửi và chia sẻ ngoài hệ thống**. Chính sách có thể yêu cầu:

- Một permission riêng: `report.export`.
- MFA vừa xác minh theo tiêu chí của tổ chức.
- Mục đích nghiệp vụ được duyệt.
- Hạn mức, phân loại nhạy cảm, đối tượng và trường dữ liệu phù hợp.
- Audit và đánh dấu dữ liệu khi phát hành file, nếu là nghĩa vụ bắt buộc.

**Được đọc không tự có quyền xuất.** Nếu action export bị thiếu mapping trong policy, hệ thống cần **deny by default**, không tự fallback sang quyền read.

### Action approve không đồng nghĩa action update

Một nhân viên được chỉnh sửa bản nháp `invoice.update` có thể bị cấm phê duyệt `invoice.approve` chính hóa đơn của mình. Dù hai action đều có thể ghi database, chúng có **ý nghĩa và kiểm soát khác nhau**:

```text
invoice.update:
  actor được sửa các trường đã cho phép
  AND invoice.state == draft

invoice.approve:
  actor có thẩm quyền duyệt ở giai đoạn hiện tại
  AND actor != invoice.submittedBy
  AND invoice.state == submitted
  AND invoice.version khớp bản đã xét
```

Nếu API cho user cập nhật `state = approved` bằng quyền `invoice.update`, hệ thống đã **bỏ qua action thật**. Vì vậy còn phải có allowlist các trường mà từng action được phép sửa.

## 3. Thuộc tính bất biến của loại action và tham số của một lần gọi

Điều quan trọng là không trộn lẫn **định nghĩa hành động** với **dữ liệu người gọi gửi trong từng request**.

| Loại dữ liệu | Ví dụ | Nguồn đáng tin |
| --- | --- | --- |
| **Action ID** | `report.export` | Mapping route/mutation/job đã đăng ký tại server |
| **Action metadata** | `riskTier=high`, `requiresRecentMfa=true` | Registry hoặc policy có quản lý phiên bản |
| **Resource ID** | `R-17` | Client có thể chọn ID; server phải nạp resource và xác minh quyền |
| **Requested fields** | `["id", "salary"]` | Có thể là input client, nhưng phải kiểm tra theo action và quyền field |
| **Batch size** | 200 báo cáo | Tính từ tập request đã validate; không tin `isSmallBatch=true` |
| **Target recipient** | `user-binh` hoặc email ngoài tổ chức | Input được xác thực, kiểm tra chính sách share và tenant |
| **Purpose** | “Kiểm toán quý IV” | Mục đích tự khai chưa đủ; cần approval/bằng chứng nếu policy yêu cầu |
| **MFA evidence** | Thời điểm xác thực bổ sung | Từ session/token đã được xác minh phía server |
| **Resource state** | `submitted` hoặc `approved` | Database/nguồn dữ liệu nghiệp vụ đáng tin |

Ví dụ client gửi:

```json
{
  "reportId": "R-17",
  "action": "report.read",
  "exportFormat": "csv",
  "riskTier": "low",
  "mfaPassed": true
}
```

Nếu handler thực tế tạo CSV, action cần kiểm tra là **`report.export`**, bất kể body nói `"report.read"`. Tương tự, `riskTier`, `mfaPassed` và `approvedPurpose` do người dùng tự khai không phải bằng chứng có quyền.

**Phân biệt:** một action type có thể được gắn `supportsBulk=true` trong registry; **số lượng bản ghi đang xuất** là thuộc tính của request/context, phải được tính hoặc xác minh sau validation. Hai nguồn dữ liệu này cùng ảnh hưởng đến chính sách, nhưng không nên nhập nhằng.

## 4. Thiết kế action taxonomy rõ ràng

Một danh mục action nhất quán giúp RBAC, ABAC, audit và API nói cùng một ngôn ngữ.

Ví dụ quy ước `resource.operation`:

```text
report.read
report.list
report.update
report.approve
report.export
report.bulk_export
report.share
report.delete
permission.grant
permission.revoke
policy.update
```

Nên đặt tên theo **hậu quả nghiệp vụ**, không chỉ dựa trên đường URL:

- `GET /reports/R-17` → `report.read`.
- `POST /reports/R-17/approve` → `report.approve`.
- `POST /reports/R-17/export` → `report.export`.
- `POST /reports/export-batch` → `report.bulk_export`.
- GraphQL `approveReport(id: ...)` → `report.approve`.
- Worker tạo tệp cho user → `report.export` hoặc một action hậu trường cụ thể, theo hợp đồng phân quyền.

Một hệ thống có thể định nghĩa `report.download_original` riêng nếu tải dữ liệu gốc khác đáng kể việc xuất bản đã lọc. Điều quan trọng là **không gom những action cần chính sách khác nhau vào một nhãn chung** như `manage`.

### Không lạm dụng các nhóm metadata quá rộng

Ví dụ `riskTier=high` có thể được dùng để yêu cầu MFA, nhưng không thay thế permission riêng. Nếu chỉ cần `role=manager AND riskTier=high`, một manager có thể vô tình được phép **mọi** action mức high, gồm cả thay quyền hoặc xóa dữ liệu.

Một chính sách chặt thường kiểm tra:

```text
RBAC:       subject.role được quyền action.id
Object:     subject có quyền action.id trên resource cụ thể
ABAC:       tenant, classification, state, context hợp lệ
Metadata:   nếu action.requiresRecentMfa thì kiểm tra MFA
            nếu action.requiresApprovedPurpose thì kiểm tra purpose
Obligation: thực hiện audit/masking/watermark khi policy yêu cầu
```

Metadata nhóm nên **thêm ràng buộc**, không tự thay thế kiểm tra action ID và quyền theo tài nguyên.

## 5. Ví dụ chính sách: cùng subject và resource, khác action

Giả định ứng dụng báo cáo nhiều tenant:

- Lan là `analyst` tenant A, thuộc nhóm Finance và được phép xử lý báo cáo mức `confidential`.
- R-17 thuộc tenant A, nhóm Finance, mức `confidential`, trạng thái `submitted`, do Bình tạo.
- Theo RBAC, `analyst` có `report.read` và `report.export`; không có `report.approve` hoặc `report.share`.
- `report.export` đòi hỏi purpose đã duyệt, MFA gần đây và nghĩa vụ audit.
- `report.approve` dành cho người có thẩm quyền `approver`, không được tự duyệt, chỉ khi trạng thái phù hợp.
- `report.share` cần role riêng và không được chia sẻ với người ngoài tenant trong luồng thông thường.

| Subject, resource | Action | Điều kiện đáng chú ý | Kết quả |
| --- | --- | --- | --- |
| Lan, R-17 | `report.read` | Đúng tenant/team/clearance | **ALLOW** nếu mọi điều kiện khác đúng |
| Lan, R-17 | `report.export` | Chưa có approved purpose | **DENY** |
| Lan, R-17 | `report.export` | Purpose đã duyệt, MFA mới | **ALLOW** nếu nghĩa vụ audit được thực hiện |
| Lan, R-17 | `report.approve` | Role analyst không có approve | **DENY** |
| Lan, R-17 | `report.share` | Role analyst không có share | **DENY** |
| Manager của tenant B, R-17 | `report.read` | Resource thuộc tenant A | **DENY** dù có role manager ở B |
| Approver A duyệt báo cáo do chính mình gửi | `report.approve` | Vi phạm maker–checker | **DENY** |
| Auditor A xuất 1000 bản ghi theo một Permit cho R-17 | `report.bulk_export` | Một Permit theo single resource không bao phủ toàn bộ lô | **Không được tự động cho phép** |

Thay đổi **duy nhất action** có thể đổi quyết định từ Allow sang Deny, dù subject, resource và tenant không đổi. Đây là lý do tên action phải phản ánh chính xác hành vi sẽ diễn ra.

### Bài toán action và trạng thái resource

Một số action gắn với máy trạng thái:

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> submitted: report.submit
    submitted --> approved: report.approve
    submitted --> rejected: report.reject
    rejected --> draft: report.revise
    approved --> archived: report.archive
```

Cùng `report.approve` có thể được phép trên resource `submitted` nhưng bị từ chối ở `draft` hay `approved`. Chính sách cần xét **thuộc tính resource.state**, không được coi action hợp lệ là đủ.

## 6. PDP/PEP: action phải xuất phát từ hành vi thực tại server

**Policy Decision Point (PDP)** đánh giá yêu cầu và trả kết quả. **Policy Enforcement Point (PEP)** là lớp tại server bắt buộc phải thực hiện quyết định trước khi hành động được bảo vệ.

```mermaid
flowchart TD
    A["Request: POST /reports/R-17/export"] --> B["Route xác định action.id = report.export"]
    B --> C["Xác thực người gọi"]
    C --> D["Nạp membership, report, grant và context đáng tin"]
    D --> E["PDP xét role + action attrs + tenant + object + ABAC"]
    E --> F{"Hiệu lực cuối?"}
    F -- "DENY/không đánh giá được" --> X["Không phát file / không thực thi"]
    F -- "PERMIT" --> G["Kiểm tra obligations, thời hạn, trạng thái"]
    G --> H{"Đủ điều kiện thực thi?"}
    H -- "Không" --> X
    H -- "Có" --> I["Tạo file riêng tư, ghi audit bắt buộc"]
    I --> J["Chỉ sau đó cấp bản xuất hợp lệ"]
```

Một điều kiện tiên quyết là **PEP biết chính xác action nào đang chạy**:

- Router `POST /reports/:id/export` gắn tường minh `report.export`.
- GraphQL mutation có mapping tương đương.
- Worker nhận job `exportReport` phải kiểm tra quyền export của chủ thể hoặc grant ủy quyền hợp lệ.
- `GET /reports` phải kiểm tra action `report.list` **và** áp dụng ràng buộc mỗi bản ghi được xuất hiện trong kết quả.
- Tải tệp đính kèm hoặc URL ký sẵn phải có kiểm soát cấp phát/tải phù hợp, không dựa vào URL khó đoán.

Nếu có code mới gọi `exportReport()` từ đường phụ mà không qua PEP, policy hoàn chỉnh đến đâu cũng không có tác dụng. Cần thiết kế điểm thực thi bắt buộc và kiểm thử đường bypass.

### HTTP method chỉ là tín hiệu định tuyến

`GET` thường dùng để đọc, `PATCH` để cập nhật, `POST` cho thao tác nghiệp vụ; tuy nhiên:

- `POST /invoices/:id/approve` thực thi **`invoice.approve`**.
- `POST /reports/:id/export` có thể chỉ tạo một job, nhưng job đó sẽ tạo bản sao dữ liệu; quyền cần xét là **export**, không phải “POST”.
- `GET /files/:id/download` có thể làm lộ dữ liệu gốc mà người gọi không có quyền xem trên API thông thường.
- GraphQL có thể truyền nhiều operation qua một URL HTTP duy nhất.

**Không dùng `req.method === "GET"` làm lý do mặc định cấp quyền đọc trên mọi resource.**

## 7. Ví dụ TypeScript: metadata hành động và quyết định ABAC

Dưới đây là ví dụ cho từng báo cáo cụ thể. Policy kết hợp:

- RBAC xác định role nào có quyền action.
- Tenant isolation và phạm vi đối tượng giới hạn report có thể truy cập.
- Clearance và trạng thái bảo vệ resource.
- Action metadata chỉ định các kiểm soát bổ sung như MFA và purpose.
- Từ chối mặc định khi không xác nhận được action/thuộc tính.

### Định nghĩa action registry đáng tin cậy

```ts
type ActionId =
  | "report.read"
  | "report.export"
  | "report.approve"
  | "report.share";

type Role = "viewer" | "analyst" | "approver" | "steward";
type Sensitivity = "internal" | "confidential" | "restricted";

type ActionAttributes = {
  id: ActionId;
  category: "read" | "transfer" | "workflow" | "access_admin";
  riskTier: "standard" | "high";
  requiresRecentMfa: boolean;
  requiresApprovedPurpose: boolean;
};

const ACTIONS: Record<ActionId, ActionAttributes> = {
  "report.read": {
    id: "report.read",
    category: "read",
    riskTier: "standard",
    requiresRecentMfa: false,
    requiresApprovedPurpose: false,
  },
  "report.export": {
    id: "report.export",
    category: "transfer",
    riskTier: "high",
    requiresRecentMfa: true,
    requiresApprovedPurpose: true,
  },
  "report.approve": {
    id: "report.approve",
    category: "workflow",
    riskTier: "high",
    requiresRecentMfa: true,
    requiresApprovedPurpose: false,
  },
  "report.share": {
    id: "report.share",
    category: "access_admin",
    riskTier: "high",
    requiresRecentMfa: true,
    requiresApprovedPurpose: false,
  },
};

const ROLE_ACTIONS: Record<Role, ReadonlySet<ActionId>> = {
  viewer: new Set(["report.read"]),
  analyst: new Set(["report.read", "report.export"]),
  approver: new Set(["report.read", "report.approve"]),
  steward: new Set(["report.read", "report.share"]),
};
```

Tập `ACTIONS` là **cấu hình tin cậy trên server**, có thể lưu ở policy service hoặc phiên bản cấu hình được kiểm soát. Người dùng không được tự sửa `riskTier` hoặc `requiresRecentMfa`. Trong hệ thống thật, việc cập nhật registry và ma trận quyền cũng phải trải qua quản trị policy, kiểm thử và audit.

### Thuộc tính subject, resource và context

```ts
type Subject = {
  id: string;
  tenantId: string;
  role: Role;
  teamIds: readonly string[];
  clearance: Sensitivity;
  active: boolean;
};

type Report = {
  id: string;
  tenantId: string;
  teamId: string;
  classification: Sensitivity;
  state: "draft" | "submitted" | "approved" | "archived";
  submittedById: string;
};

type Context = {
  nowMs: number;
  recentMfaAtMs: number | null;
  approvedExportPurpose: boolean;
  // Quyền này đã được server tính cho đúng subject/report/tenant.
  verifiedObjectActions: ReadonlySet<ActionId>;
  // Người nhận đã được xác minh cho action share.
  shareRecipientTenantId: string | null;
};

type Decision =
  | { effect: "ALLOW"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const LEVEL: Record<Sensitivity, number> = {
  internal: 0,
  confidential: 1,
  restricted: 2,
};

const MAX_MFA_AGE_MS = 5 * 60 * 1000; // Ngưỡng minh họa.
const deny = (reason: string): Decision => ({ effect: "DENY", reason });
```

### Hàm quyết định: action là đối tượng chính sách, không phải body client

```ts
function authorizeReport(
  subject: Subject | null,
  actionId: string,
  report: Report | null,
  context: Context,
): Decision {
  if (!subject || !subject.active || !report) {
    return deny("SUBJECT_OR_RESOURCE_UNAVAILABLE");
  }

  // Kiểm tra runtime, không tin client gửi một action hợp lệ.
  if (!Object.prototype.hasOwnProperty.call(ACTIONS, actionId)) {
    return deny("UNKNOWN_ACTION");
  }
  const action = ACTIONS[actionId as ActionId];

  if (subject.tenantId !== report.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (ROLE_ACTIONS[subject.role]?.has(action.id) !== true) {
    return deny("ROLE_ACTION_DENIED");
  }

  // Mô hình ví dụ yêu cầu đúng team HOẶC grant action trực tiếp.
  const sameTeam = subject.teamIds.includes(report.teamId);
  const hasDirectGrant = context.verifiedObjectActions.has(action.id);
  if (!sameTeam && !hasDirectGrant) {
    return deny("OBJECT_SCOPE_DENIED");
  }

  const userLevel = LEVEL[subject.clearance];
  const reportLevel = LEVEL[report.classification];
  if (userLevel === undefined || reportLevel === undefined ||
      userLevel < reportLevel) {
    return deny("CLASSIFICATION_DENIED");
  }

  if (!Number.isSafeInteger(context.nowMs) || context.nowMs <= 0) {
    return deny("INVALID_TRUSTED_TIME");
  }

  if (action.requiresRecentMfa) {
    const mfaAt = context.recentMfaAtMs;
    if (mfaAt === null || !Number.isSafeInteger(mfaAt) ||
        mfaAt > context.nowMs ||
        context.nowMs - mfaAt > MAX_MFA_AGE_MS) {
      return deny("RECENT_MFA_REQUIRED");
    }
  }

  if (action.requiresApprovedPurpose &&
      !context.approvedExportPurpose) {
    return deny("EXPORT_PURPOSE_NOT_APPROVED");
  }

  // Điều kiện riêng cho từng hành động nghiệp vụ.
  if (action.id === "report.export" &&
      report.classification === "restricted") {
    return deny("RESTRICTED_EXPORT_FORBIDDEN");
  }

  if (action.id === "report.approve") {
    if (report.state !== "submitted") {
      return deny("INVALID_APPROVAL_STATE");
    }
    if (report.submittedById === subject.id) {
      return deny("SELF_APPROVAL_FORBIDDEN");
    }
  }

  if (action.id === "report.share") {
    if (report.classification === "restricted") {
      return deny("SHARE_RESTRICTED");
    }
    if (context.shareRecipientTenantId !== report.tenantId) {
      return deny("RECIPIENT_TENANT_MISMATCH");
    }
  }

  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

Phân tích kết quả:

- Cùng `subject, resource, context` nhưng đổi `actionId` từ `report.read` sang `report.export` thì chính sách yêu cầu thêm MFA và purpose.
- `report.approve` kiểm tra trạng thái và không tự duyệt; hành động không bị hiểu nhầm là `report.update`.
- `report.share` xét người nhận và phân loại tài nguyên.
- Action chưa đăng ký, role không có quyền, sai tenant hoặc thiếu thuộc tính bắt buộc đều không dẫn đến ALLOW.
- Các thuộc tính action như `requiresRecentMfa` dùng để **thêm điều kiện**, không tự cho phép role thực hiện action.

**Giới hạn cố ý của ví dụ:** `Context.verifiedObjectActions` và `approvedExportPurpose` chỉ là kiểu biểu diễn kết quả **server đã xác minh** từ ACL/approval thực tế. Tuyệt đối không tạo chúng trực tiếp từ `req.body`. Trong production cần kiểm tra dữ liệu action, subject, report và context ở runtime; TypeScript type không chứng minh một JSON hoặc dữ liệu từ service khác là đáng tin.

Vai trò, hạn mức MFA và quy tắc chia sẻ bên trên chỉ phục vụ học tập; tổ chức có thể áp dụng chính sách khác nhưng phải định nghĩa và kiểm thử rõ ràng.

## 8. Endpoint thực thi action được server xác định

Policy đúng vẫn vô dụng nếu route nhạy cảm gọi vào handler mà không kiểm tra authorization, hoặc nếu PEP dựa vào action mà client tự khai.

Ví dụ pseudocode cho API export:

```ts
async function exportReportEndpoint(request: Request) {
  const actor = await authenticate(request);
  if (!actor) return unauthorized();

  // Action ID là hằng số gắn với hành vi endpoint.
  const actionId: ActionId = "report.export";

  try {
    const member = await loadActiveMembership(
      actor.id,
      request.params.tenantId,
    );
    if (!member) return forbidden();

    const report = await db.reports.findOne({
      id: request.params.reportId,
      tenantId: member.tenantId,
    });
    if (!report) return notFound();

    const objectActions = await loadVerifiedObjectActions({
      userId: actor.id,
      tenantId: report.tenantId,
      reportId: report.id,
    });

    const context: Context = {
      nowMs: Date.now(), // Đồng hồ server.
      recentMfaAtMs: await loadVerifiedMfaTime(actor),
      approvedExportPurpose: await hasApprovedExportPurpose({
        actorId: actor.id,
        reportId: report.id,
        tenantId: report.tenantId,
      }),
      verifiedObjectActions: objectActions,
      shareRecipientTenantId: null, // Không áp dụng khi export.
    };

    const decision = authorizeReport(
      member,
      actionId,
      report,
      context,
    );
    if (decision.effect !== "ALLOW") return forbidden();

    // Không tạo và phát file trực tiếp trước khi đáp ứng obligation.
    const draft = await createPrivateExport(report, member);
    await writeMandatoryExportAudit({
      actorId: actor.id,
      actionId,
      reportId: report.id,
      tenantId: report.tenantId,
    });
    return await releaseAuthorizedExport(draft, actor.id);
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Fail closed.
  }
}
```

Đây là **pseudocode**, không phải chương trình độc lập hoàn chỉnh. `authenticate`, `loadActiveMembership`, `loadVerifiedMfaTime`, các thao tác export và audit là hạ tầng cần tự triển khai. Với export thực tế, còn phải bảo đảm file tạo trong vùng riêng tư, không bị trả từ cache trước khi cấp phép, dữ liệu trong file được lọc theo field/resource và các nghĩa vụ khác (như watermark) được thực thi nếu policy yêu cầu.

Nếu export chạy qua worker bất đồng bộ, cần xác định **ai là actor**, **ai được đại diện**, **quyền export còn hiệu lực tại lúc chạy không** và **thời điểm hoàn thành obligation**. Service account không được tự bỏ qua quyền của người yêu cầu.

### Đường bypass từ API khác

Hãy tưởng tượng hệ thống có:

```ts
router.get("/reports/:id", requireAuthorization("report.read"), readReport);
router.post("/reports/:id/export",
  requireAuthorization("report.export"), exportReport);
```

Nếu một endpoint mới `POST /reports/:id/email` gọi hàm `exportReport` rồi gửi file nhưng chỉ kiểm tra `report.read`, chính sách đã bị bỏ qua qua **đường vòng**. Vì vậy điểm thực thi nằm cả ở tuyến đường lẫn **ranh giới dịch vụ tạo bản xuất có hậu quả dữ liệu**; không dựa hoàn toàn vào việc UI hiển thị nút nào.

## 9. Action attribute trong collection, bulk, field và các tác vụ phức hợp

### List/search là một action riêng

Một `GET /reports` không nhất thiết có một resource đơn lẻ. Policy phải quyết định người dùng có `report.list` hay không **và** lọc đúng tập báo cáo đủ điều kiện trước khi trả:

```sql
-- Ví dụ đơn giản: người dùng có report.list, membership tenant A
-- và được xem các team nằm trong tập server đã xác minh.
SELECT id, title, team_id
FROM reports
WHERE tenant_id = :verifiedTenantId
  AND team_id IN (:authorizedTeamIds)
ORDER BY id
LIMIT :pageSize;
```

Đây là minh họa cho ứng dụng cấp quyền theo team; nếu còn ACL/owner/classification, truy vấn hoặc bước kiểm tra phải bao phủ các điều kiện đó. Không truy vấn toàn bộ rồi chỉ ẩn trên frontend. `COUNT(*)`, pagination, autocomplete và kết quả tổng hợp cũng có thể làm lộ dữ liệu ngoài quyền.

### Bulk export là action có hậu quả tổng hợp

Một request `report.bulk_export` có thể xử lý 500 báo cáo. Chỉ việc policy cho `report.export` trên **R-17** không chứng minh được user được xuất cả 500.

Chính sách có thể yêu cầu:

```text
ALLOW report.bulk_export khi:
  role được phép report.bulk_export
  AND tập resource không vượt hạn mức được duyệt
  AND TẤT CẢ resource được phép export tại tenant và phạm vi tương ứng
  AND kiểm tra classification/field cho từng resource
  AND purpose/MFA/approval theo đúng quy định
  AND audit và các nghĩa vụ trước khi phát file đã hoàn thành
```

Nếu API hỗ trợ kết quả một phần, cần định nghĩa rõ contract, tránh đưa tên/ID của resource bị cấm vào kết quả. Với trường hợp all-or-nothing, chỉ một resource chưa đủ quyền phải làm thất bại cả lô.

### Action share là thao tác cấp quyền, không chỉ xuất dữ liệu

`report.share` thường thay đổi ACL/grant và mở quyền cho người nhận. Ngoài kiểm tra permission share của actor, cần kiểm tra **được chia sẻ cho ai, action nào, trên resource nào, thời hạn bao lâu**.

Một người có quyền chia sẻ để đọc không tự nhiên được cấp quyền export hoặc cấp role quản trị cho người khác. Hành động `permission.grant` có thể cần một policy riêng, maker–checker và audit của người cấp.

### Action với field hoặc biến thể dữ liệu

Một API có thể hỗ trợ `report.read_summary` và `report.read_full` nếu hai thao tác có chính sách khác nhau; hoặc giữ `report.read` và cho policy quyết định projection/masking dựa trên requested fields, vai trò và classification.

Hai cách đều có thể hợp lệ. Điều quan trọng là **không trả trường nhạy cảm chỉ vì tên action trông giống read**. Nếu có obligation mask, PEP phải thực hiện trước khi serialize, stream hoặc cache kết quả.

### Hành động tổng hợp/chạy nhiều bước

Một nghiệp vụ `approveAndPublish` có thể gồm:

1. `document.approve`.
2. `document.publish`.
3. `document.notify`.

Nếu mỗi bước có tác động và chủ thể được phép khác nhau, không nên coi Permit cho bước đầu là Permit cho mọi bước. Cần policy cho composite action với semantics rõ ràng, hoặc kiểm tra từng sub-action tại ranh giới thực thi thích hợp. Khi thay đổi trạng thái đồng thời, phải dùng transaction hoặc cơ chế nhất quán, không dùng quyết định trên phiên bản resource cũ để cập nhật vô điều kiện.

## 10. Lỗi phân quyền liên quan action attribute

| Sai sót | Cách khai thác/hậu quả | Cách phòng ngừa |
| --- | --- | --- |
| Tin `action=report.read` trong body | Client gọi export nhưng tự khai action đọc | Server xác định action theo handler thực |
| Dùng HTTP method thay action nghiệp vụ | `POST approve` bị xem như mọi thao tác update | Ánh xạ rõ `invoice.approve`, `invoice.update` |
| Dùng role `editor` cho mọi action | Editor được share/export/approve ngoài nhu cầu | Ma trận permission riêng cho từng action |
| Registry action có default rủi ro thấp | Action mới thiếu metadata bị bỏ qua MFA/audit | Không có định nghĩa đầy đủ ⇒ không thực thi |
| Policy chỉ kiểm tra `riskTier=high` | Một role được phép quá nhiều action high khác nhau | Kiểm tra action ID và object scope trước |
| Tin `mfaPassed=true` hoặc `purposeApproved=true` | Bỏ qua điều kiện ngữ cảnh | Bằng chứng từ session/approval đáng tin |
| Dùng `read` để cho `export` | Xuất file có thể tiết lộ dữ liệu vượt phạm vi | Permission export và obligation riêng |
| Dùng `update` để cho `approve` | Người sửa tự phê duyệt | Action approve riêng, SoD và state machine |
| Chỉ xét action mà bỏ tenant/resource | Role từ tenant A thao tác ở tenant B | Tenant và object-level luôn bắt buộc |
| Chỉ bảo vệ REST | GraphQL, worker, gRPC có thể gọi action trực tiếp | PEP ở mọi ranh giới thực thi |
| Bulk kiểm tra một phần tử | Phần tử còn lại bị xử lý trái quyền | Kiểm tra toàn bộ tập và contract batch |
| Xuất tệp trước khi mask/audit | Đã lộ dữ liệu dù trả lỗi sau | Hoàn thành nghĩa vụ trước khi phát |
| Thay action metadata không có version | Policy và PEP diễn giải khác nhau | Registry/policy versioning và regression tests |
| Dữ liệu đổi giữa Permit và commit | Approve tài liệu đã sửa hoặc đã đổi trạng thái | Kiểm tra version, transaction/đánh giá lại |
| Cache Permit không gắn action | Permit read bị tái dùng cho export | Cache key gồm subject/action/resource/context cần thiết |

**Deny by default**: chỉ khi action được nhận diện, tất cả điều kiện cần thỏa và không có rule Deny bắt buộc thì mới Permit. Nếu PDP lỗi hoặc thiếu metadata action cần thiết, phải **fail closed**: không thực thi action; trả lỗi vận hành phù hợp thay vì cho qua.

## 11. Kiểm thử action attribute

Để kiểm thử đầy đủ, hãy giữ cố định subject và resource rồi **chỉ thay action**; sau đó giữ action và thay từng thuộc tính liên quan. Test kết quả thực tế ở server, không chỉ unit test hàm policy.

Giả định:

```text
Lan: analyst tenant A, team Finance, clearance confidential, active
R-17: tenant A, team Finance, confidential, submitted, submittedBy=Bình
R-18: tenant B, team Finance, internal, submitted
R-19: tenant A, team Finance, restricted, submitted
R-20: tenant A, team HR, internal, submitted, không có object grant

MFA của Lan: 2 phút trước, nếu được khai báo "fresh"
Purpose của Lan: có thể approved hoặc not-approved
```

| Ca | Subject/resource/action/context | Kỳ vọng |
| --- | --- | --- |
| 1 | Lan `report.read` R-17 | **ALLOW** |
| 2 | Lan `report.export` R-17, purpose không được duyệt | **DENY** |
| 3 | Lan `report.export` R-17, purpose đã duyệt, MFA mới | **ALLOW** nếu nghĩa vụ thực thi |
| 4 | Lan `report.export` R-17, MFA cũ | **DENY** |
| 5 | Lan `report.approve` R-17 | **DENY**, role analyst không được approve |
| 6 | Lan `report.share` R-17 | **DENY**, role analyst không được share |
| 7 | Lan `report.read` R-18 tenant B | **DENY** |
| 8 | Lan `report.read` R-19 restricted | **DENY** vì clearance |
| 9 | Lan `report.read` R-20 team HR không được cấp đối tượng | **DENY** |
| 10 | Approver hợp lệ A `report.approve` R-17 do chính mình gửi | **DENY** do self-approval |
| 11 | Approver hợp lệ A `report.approve` R-17, khác người gửi | **ALLOW** nếu MFA và điều kiện khác đúng |
| 12 | Approver A `report.approve` R-17 đã `approved` | **DENY** do state |
| 13 | Steward A `report.share` R-17 cho user tenant B | **DENY** theo policy ví dụ |
| 14 | Client gửi `action="report.read"` nhưng gọi endpoint export | Server vẫn xét **`report.export`** |
| 15 | Client gửi `riskTier="standard"` cho export | Không làm thay đổi metadata server |
| 16 | Action lạ `report.download_all` chưa có policy | **DENY/không thực thi** |
| 17 | PERMIT export nhưng audit bắt buộc thất bại | Không phát file |
| 18 | Bulk export gồm R-17 và R-18 | Không xuất R-18 trái tenant |
| 19 | Worker tạo file khi grant ủy quyền hết hạn | Không tiếp tục export |
| 20 | Policy/registry metadata thiếu hoặc PDP timeout | **Không thực thi**; phân loại lỗi |
| 21 | Cho đọc report qua GraphQL/REST nhưng export qua gRPC | Các đường đều áp chính sách theo action |
| 22 | Role bị thu hồi giữa kiểm tra và thao tác ghi | Không commit trái chính sách nhất quán đã chọn |

### Ví dụ test API

```ts
test("được read không đồng nghĩa được export", async () => {
  const response = await api.post("/reports/R-17/export")
    .asUser("lan-tenant-A")
    .withUnapprovedPurpose();

  expect(response.status).toBe(403);
  expect(await exports.countFor("R-17")).toBe(0);
});

test("body không thể hạ action export thành read", async () => {
  const response = await api.post("/reports/R-17/export")
    .asUser("lan-tenant-A")
    .withBody({ action: "report.read", riskTier: "standard" });

  expect(response.status).toBe(403);
  expect(await exports.countFor("R-17")).toBe(0);
});

test("action chưa đăng ký không được mặc định cho phép", async () => {
  const decision = authorizeReport(
    verifiedSubject,
    "report.unknown_action",
    verifiedReport,
    verifiedContext,
  );
  expect(decision.effect).toBe("DENY");
});
```

Đây là pseudocode kiểm thử; các helper phải được triển khai tùy test framework và fixture. Với test bị Deny, ngoài mã HTTP nên xác minh **không tạo bản xuất, không sửa database, không phát event tác động phụ và không lộ dữ liệu qua metadata/cache**.

## 12. Audit và quản trị định nghĩa action

Action registry và các metadata đi kèm cũng là **một phần của chính sách bảo mật**. Việc thay đổi `report.export.requiresRecentMfa` từ `true` sang `false` có thể làm giảm mức bảo vệ trên toàn bộ hệ thống mà không cần sửa một dòng handler.

Nên quản trị thay đổi theo quy trình:

1. **Định nghĩa action có chủ đích:** action ID, mô tả hậu quả nghiệp vụ, scope, các nhóm thuộc tính hỗ trợ.
2. **Gán permission:** role, grant và quyền cấp đối tượng nào cho phép action.
3. **Định nghĩa điều kiện ABAC:** tenant, classification, state, purpose, MFA, SoD và hành động kết hợp.
4. **Định nghĩa nghĩa vụ:** audit, masking, watermark hoặc bước khác nếu là bắt buộc.
5. **Review và kiểm thử âm tính:** thay một action/thuộc tính tại một thời điểm, kiểm tra bypass ở mọi kênh.
6. **Triển khai có phiên bản:** bảo đảm PDP/PEP cùng hiểu metadata; action mới thiếu policy không được mở quyền.
7. **Audit thay đổi:** ai sửa mapping/metadata, lúc nào, vì sao, phiên bản trước/sau và tác động dự kiến.

Audit event của một thao tác export có thể như sau:

```json
{
  "actorId": "user-lan",
  "tenantId": "tenant-A",
  "action": "report.export",
  "actionCategory": "transfer",
  "resourceType": "report",
  "resourceId": "R-17",
  "decision": "DENY",
  "reasonCode": "EXPORT_PURPOSE_NOT_APPROVED",
  "policyVersion": "reports-abac-v5",
  "actionRegistryVersion": "actions-v3",
  "correlationId": "req-831"
}
```

**Không ghi** access token, giá trị lương, file CSV, mật khẩu hoặc toàn bộ body nhạy cảm. Audit cần phân biệt **policy đã Permit** với **file đã thực sự được phát**, nhất là khi export tạo job bất đồng bộ hoặc lỗi ngay sau quyết định. Người xem audit cũng cần được phân quyền theo tenant và phạm vi nghiệp vụ.

## 13. Bài tập tình huống

Một ứng dụng quản lý yêu cầu mua sắm định nghĩa:

- `purchase.read`: nhân viên được đọc yêu cầu trong dự án của mình.
- `purchase.update`: người tạo được sửa khi ở trạng thái `draft`.
- `purchase.submit`: người tạo có thể gửi bản nháp để duyệt.
- `purchase.approve`: manager đúng tenant và dự án được duyệt đề nghị `submitted` **không do chính mình gửi**.
- `purchase.export`: finance có quyền export, cần purpose được duyệt và audit trước khi phát file.
- `purchase.bulk_export`: ngoài quyền export còn cần permission bulk riêng và đánh giá mọi đề nghị trong danh sách.

An là người tạo PR-10 tại dự án P-1, tenant A. Bình là manager P-1 của tenant A, cũng là người tạo PR-20. Hà là finance tenant A nhưng không có quyền bulk export.

**Hãy quyết định:**

| Yêu cầu | Kết quả |
| --- | --- |
| An sửa PR-10 đang `draft` | **ALLOW** nếu có update và điều kiện khác hợp lệ |
| An tự thay `status=approved` qua endpoint update | **DENY**; update không được thay thế approve |
| Bình duyệt PR-10 đã `submitted` | **ALLOW** nếu đúng quyền và giới hạn nghiệp vụ |
| Bình duyệt PR-20 do chính Bình gửi | **DENY** do self-approval |
| Hà xuất PR-10 khi purpose chưa duyệt | **DENY** dù có quyền export |
| Hà xuất PR-10 khi purpose đã duyệt và audit thành công | **ALLOW** nếu mọi điều kiện khác hợp lệ |
| Hà dùng `purchase.export` để xuất một lô PR-10, PR-20 | **DENY** nếu chưa có `purchase.bulk_export` |
| Client gửi `action=purchase.read` trong request export | **Vẫn phải xét purchase.export** |
| Manager tenant B dùng role của B duyệt PR-10 tenant A | **DENY** vì tenant isolation |
| Worker xuất file nhưng không tải được policy | **Không phát file**, fail closed |

**Câu hỏi suy luận:** Vì sao không nên có một action duy nhất `purchase.manage` bao phủ đọc, sửa, duyệt, xuất và cấp quyền?

**Gợi ý:** Những hành động có **hậu quả và điều kiện khác nhau**: sửa phụ thuộc trạng thái draft, duyệt cần maker–checker, export cần purpose/audit, cấp quyền cần thẩm quyền riêng. Một action chung khiến chính sách dễ quá rộng, khó kiểm toán và mở đường vượt quyền. Nên đặt tên các action nghiệp vụ đủ cụ thể, kết hợp action metadata với RBAC, ABAC và kiểm soát tài nguyên.

## Ghi nhớ

**Action attribute** là thuộc tính mô tả **hành động đang được thực hiện** trong ABAC, ví dụ tên action, loại tác động và yêu cầu kiểm soát bổ sung. Quyết định an toàn phải xét đúng **subject–action–resource–context**: cùng người dùng và báo cáo nhưng `read`, `export`, `approve` hay `share` có thể cho kết quả khác nhau. Server phải tự xác định action theo hành vi thực, quản lý metadata từ nguồn tin cậy, không tin action hoặc risk tier do client gửi, đồng thời kết hợp RBAC, quyền đối tượng, tenant isolation, điều kiện ABAC và obligations. Chỉ khi có quyết định Permit hợp lệ và PEP thực thi đầy đủ mới được thực hiện hành động; mọi action thiếu định nghĩa hoặc dữ liệu đánh giá phải **không tự động được cho phép**.
