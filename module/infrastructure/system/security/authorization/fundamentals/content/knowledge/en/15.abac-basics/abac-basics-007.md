# Attribute source trong ABAC: Chọn đúng nguồn dữ liệu để quyết định cấp quyền

Trong **Attribute-Based Access Control (ABAC)**, hệ thống không chỉ hỏi một người có role gì mà còn xét những **thuộc tính (attribute)** liên quan tới người đó, hành động, tài nguyên và môi trường. Ví dụ: “chỉ người thuộc tenant của báo cáo, có mức bảo mật phù hợp và đang sử dụng phiên đã xác minh mới được đọc báo cáo mật”.

Tuy nhiên, một biểu thức ABAC đúng về mặt logic vẫn có thể cấp quyền sai khi dữ liệu đầu vào đến từ **nguồn không đáng tin**, quá cũ, sai tenant hoặc bị thiếu. Một client có thể gửi `{"role":"admin","classification":"public"}`; nếu PDP tin các trường này, chính sách sẽ bị thao túng. Vì vậy, câu hỏi **attribute lấy từ đâu, có ai chịu trách nhiệm, tin đến mức nào và còn hiệu lực hay không** quan trọng không kém câu hỏi “so sánh thuộc tính như thế nào?”.

Bài học thuộc chương **ABAC nền tảng** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Trọng tâm là **Attribute source** — nguồn dữ liệu thuộc tính cho phân quyền dựa trên subject, action, resource và context. Bài kết nối ABAC với RBAC, quyền ở cấp đối tượng và tenant, thực thi ở server, chính sách, kiểm toán và kiểm thử những lỗi truy cập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại attribute theo **subject, action, resource, environment/context** và xác định nguồn có thẩm quyền cho từng loại.
2. Phân biệt **dữ liệu client cung cấp**, **claim trong token đã xác minh**, **metadata do server truy vấn** và **thuộc tính do hệ thống tự tính**.
3. Giải thích vai trò **PIP** trong việc cung cấp attribute cho **PDP**, cùng với trách nhiệm của **PEP** và **PAP**.
4. Thiết kế hợp đồng attribute gồm kiểu dữ liệu, nguồn gốc, tenant, thời điểm cập nhật, độ mới và phiên bản.
5. Xử lý dữ liệu thiếu, sai schema, mâu thuẫn nguồn, lỗi mạng và cache cũ theo nguyên tắc **fail closed**.
6. Viết và kiểm thử quyết định ABAC ở server để ngăn vượt quyền cấp đối tượng/tenant, truy cập dựa trên claim lỗi thời và lỗi TOCTOU.

## 2. Một quyết định ABAC cần những dữ kiện nào?

Xét yêu cầu:

```http
PATCH /api/reports/R42
Authorization: Bearer <verified-access-token>
Content-Type: application/json

{"title":"Kế hoạch mới"}
```

Giả sử chính sách nghiệp vụ là:

> Chỉ cho phép chỉnh sửa báo cáo khi chủ thể còn hoạt động, có quyền `report:update` trong tenant hiện hành, báo cáo nằm trong tenant đó, người gọi là chủ sở hữu hoặc được phân công sửa, báo cáo đang ở trạng thái `draft` và phiên đáp ứng các điều kiện bảo mật cần thiết.

PDP phải có một bộ attribute phù hợp:

| Nhóm | Attribute ví dụ | Tại sao cần |
|---|---|---|
| **Subject** | `subject.id`, `subject.active`, `subject.rolesByTenant`, `subject.clearance` | Định danh, trạng thái, vai trò và mức được phép của người gọi |
| **Action** | `action = report:update` | Xác định thao tác nghiệp vụ đang được yêu cầu |
| **Resource** | `report.id`, `report.tenantId`, `report.ownerId`, `report.status`, `report.classification` | Biết đúng đối tượng, chủ sở hữu, ranh giới tenant và điều kiện thao tác |
| **Context/environment** | `activeTenantId`, `session.valid`, `session.mfaVerifiedAt`, thời gian server | Kiểm tra phiên, tenant đang hoạt động và điều kiện ngữ cảnh |

**Authentication** xác minh người gọi là ai, còn **authorization** quyết định người đó có được thực hiện `report:update` trên **R42** trong **ngữ cảnh hiện tại** hay không. Việc một JWT có `sub` hợp lệ không làm các attribute owner, trạng thái tài nguyên hoặc membership trở nên tự động đáng tin.

Một quyền từ RBAC như `editor` có thể đóng góp vào quyết định ABAC; nó **không tự vượt qua** chính sách tenant, ownership, classification hay trạng thái `locked`.

## 3. Attribute source là gì? “Có dữ liệu” khác với “tin được dữ liệu”

**Attribute source** là nơi phát sinh hoặc được xem là có thẩm quyền cung cấp một thuộc tính phục vụ quyết định. Source có thể là kho identity, entitlement service, session store, cơ sở dữ liệu tài nguyên, policy service, tín hiệu mạng đã được gateway xác minh hoặc giá trị do server tính tại thời điểm đánh giá.

Trong kiến trúc phân quyền, **Policy Information Point (PIP)** thường là thành phần đóng vai trò **truy xuất, chuẩn hóa và cung cấp attribute** cho PDP. PIP có thể truy vấn nhiều nguồn; không bắt buộc là một dịch vụ hay một bảng dữ liệu duy nhất.

### Phân loại nguồn theo độ tin cậy và trách nhiệm

| Nguồn | Ví dụ | Có thể dùng để cấp quyền trực tiếp? |
|---|---|---|
| **Identity provider/session store đã xác minh** | `subjectId`, session còn hạn, active tenant, MFA | Có, trong giới hạn thuộc tính mà nguồn đó thật sự quản lý và thời hạn hiệu lực |
| **Directory/entitlement service** | Account active, membership, role và permission theo tenant | Có, nếu là nguồn có thẩm quyền, đã xác thực và dữ liệu đủ mới |
| **Resource database/service** | `resource.tenantId`, owner, ACL, status, classification | Có, nếu truy vấn đúng record và validate dữ liệu |
| **Nguồn ngữ cảnh được kiểm soát ở server** | Thời gian hệ thống, trạng thái môi trường vận hành | Có, với điều kiện chất lượng/tính chính xác của nguồn đáp ứng policy |
| **JWT đã xác minh chữ ký** | `sub`, `scope`, một số role claim | Chỉ trong phạm vi và độ mới mà hệ thống đã thiết kế; token hợp lệ không bảo đảm role chưa bị thu hồi |
| **Path/query/body/header do client gửi** | `reportId`, `tenantId`, `isAdmin=true`, `X-Role: admin` | Không được dùng làm **bằng chứng quyền** nếu chưa kiểm tra với nguồn có thẩm quyền |
| **Giá trị tự tính từ thuộc tính tin cậy** | `sameTenant = subject.tenant == resource.tenant` | Có, nếu các đầu vào đã được xác minh và phép tính được định nghĩa rõ |

**Không phải mọi dữ liệu do client gửi đều vô dụng.** `reportId` trong URL là **định danh ứng viên** để server tìm đúng báo cáo; `startDate` là dữ liệu yêu cầu có thể dùng lọc; `selectedTenant` có thể là lựa chọn người dùng. Nhưng các giá trị này **chỉ trở thành dữ kiện cấp quyền sau khi server xác nhận ý nghĩa và điều kiện ràng buộc**. Ví dụ, khi chọn tenant, server phải xác minh membership rồi mới coi đó là active tenant hợp lệ.

## 4. Gắn mỗi attribute với một nguồn có thẩm quyền

Thiết kế ABAC bắt đầu bằng **attribute inventory**. Trước khi viết policy, nhóm phát triển xác định ai sở hữu dữ liệu, nơi đọc, schema, độ mới và độ nhạy của từng khóa:

| Attribute | Authoritative source | Rủi ro nếu chọn sai nguồn |
|---|---|---|
| `subject.id` | Middleware identity đã kiểm tra issuer/audience/chữ ký/phiên | Dùng `userId` client đưa ra dẫn đến mạo danh |
| `subject.active` | Account directory/trạng thái phiên có thẩm quyền | Token còn hạn nhưng account đã bị khóa |
| `subject.rolesByTenant` | Entitlement/role assignment service | Dùng role token quá cũ hoặc gộp role giữa các tenant |
| `subject.memberTenantIds` | Tenant membership service | Role ở tenant A bị áp dụng cho tenant B |
| `resource.tenantId` | Bảng resource/metadata service | Client sửa body để giả tenant của tài nguyên |
| `resource.ownerId` | Resource database hoặc service sở hữu quan hệ | Đổi ID trong URL để đọc/sửa record không được phân công |
| `resource.classification` | Classification service hoặc trường được quản trị có quy trình riêng | Thiếu nhãn bị coi là `public` |
| `resource.status` | Workflow/resource service | Cho phép sửa tài liệu đã chốt/khóa |
| `context.activeTenantId` | Session đã xác thực + kiểm chứng membership | Nhận `X-Tenant` từ client như quyền tự cấp |
| `context.mfaVerifiedAt` | Identity/session service có thẩm quyền | Tin `mfa=true` trong JSON body |
| `context.now` | Clock phía server được vận hành phù hợp | Client tự gửi thời gian để vượt hạn mức |

Một thuộc tính có thể **hiển thị ở nhiều nơi** nhưng không có nghĩa tất cả nơi đó đều có quyền **định nghĩa giá trị** của nó. Ví dụ, JWT chứa bản sao `role=editor`; entitlement service mới là nơi quản lý trạng thái thu hồi role hiện tại. Khi cần hiệu lực thu hồi nhanh, PDP phải đọc hoặc nhận tín hiệu cập nhật từ nguồn có thẩm quyền, không phụ thuộc vô thời hạn vào claim đã ký.

### Attribute source cho RBAC kết hợp ABAC

RBAC trả lời một phần câu hỏi “role nào cấp permission nào?”. ABAC bổ sung “trong điều kiện nào?”. Với cùng `report:update`:

```text
subject.rolesByTenant["alpha"] chứa "editor"     # role service
AND subject.memberTenantIds chứa "alpha"          # membership service
AND resource.tenantId == "alpha"                   # resource database
AND resource.ownerId == subject.id                 # resource database + identity
AND resource.status == "draft"                     # workflow/resource database
AND context.sessionValid == true                   # session service
```

Để chính sách có ý nghĩa, **sáu thuộc tính phải được lấy và xác minh với phạm vi đúng**. Một permission hợp lệ không thể bù cho `resource.tenantId` sai hoặc thiếu.

## 5. Luồng PEP – PDP – PIP – PAP để truy xuất thuộc tính

| Thành phần | Trách nhiệm liên quan tới attribute |
|---|---|
| **PEP – Policy Enforcement Point** | Chặn request tại server, xác thực ngữ cảnh yêu cầu, gọi quyết định và thi hành chỉ khi có `Permit` hợp lệ |
| **PDP – Policy Decision Point** | Xác định attribute policy cần, đối chiếu điều kiện và thuật toán kết hợp policy, trả kết quả |
| **PIP – Policy Information Point** | Kết nối nguồn có thẩm quyền, chuẩn hóa, kiểm tra, trả attribute cùng thông tin nguồn và lỗi |
| **PAP – Policy Administration Point** | Quản lý policy, tên/kiểu attribute, phiên bản và điều kiện sử dụng |

```mermaid
sequenceDiagram
    autonumber
    participant U as Client
    participant E as PEP / API server
    participant D as PDP
    participant I as PIP
    participant S as Identity/Entitlement/Resource stores
    participant P as PAP / Policy store
    U->>E: PATCH /reports/R42
    E->>E: Xác thực; action=report:update, resourceId=R42
    E->>D: Evaluate(verifiedSubject, action, resourceId)
    D->>P: Lấy policy/phiên bản đã triển khai
    P-->>D: Quy tắc và các attribute cần dùng
    D->>I: Lấy role, membership, resource, session
    I->>S: Truy vấn nguồn có thẩm quyền
    S-->>I: Attribute + dữ liệu phiên bản/thời điểm
    I-->>D: Attribute được chuẩn hóa hoặc lỗi
    D->>D: Kiểm tra nguồn, kiểu, tenant, độ mới; đánh giá policy
    D-->>E: Permit / Deny / Indeterminate
    alt Permit và ràng buộc khi ghi vẫn đúng
      E->>E: Thực thi chỉ đúng resource đã kiểm tra
      E-->>U: Kết quả được phép
    else Không có Permit hợp lệ
      E-->>U: Từ chối an toàn
    end
```

Sơ đồ minh họa **PDP pull**: PDP chủ động lấy attribute từ PIP. Hệ thống cũng có thể dùng **PEP push**: PEP lấy dữ liệu qua các adapter PIP đáng tin rồi gửi kèm yêu cầu đến PDP. Với cả hai, cần kiểm soát nguồn và không tin attribute do client tự khai. PDP có thể cache policy đã được PAP phân phối thay vì gọi PAP trên mỗi request.

### Chỉ lấy attribute mà policy cần

Không nhất thiết đọc mọi trường của user và resource cho mỗi yêu cầu. Nếu policy `report:read` không quan tâm `resource.locked` thì không cần truy xuất trạng thái khóa chỉ để đọc; nếu policy `report:update` phụ thuộc `locked` và ownership thì bắt buộc tải các thuộc tính đó. Truy xuất có chọn lọc giúp giảm độ trễ và hạn chế xử lý dữ liệu nhạy cảm không cần thiết.

Trong engine phức tạp, PDP có thể gọi PIP nhiều vòng vì phải biết `resource.type` rồi mới chọn policy/attribute phụ thuộc. Thiết kế cần giới hạn số vòng, timeout và tổng deadline để không treo request.

## 6. Hợp đồng thuộc tính: schema, provenance, version và độ mới

Để attribute đáng tin, hệ thống phải có **hợp đồng (attribute contract)** thay vì chỉ một object JSON không quy tắc.

Ví dụ yêu cầu tra cứu từ PDP:

```json
{
  "requestId": "req-802",
  "subjectId": "u-17",
  "sessionId": "verified-session-reference",
  "resource": { "kind": "report", "id": "R42" },
  "requiredAttributes": [
    "subject.active",
    "subject.rolesByTenant",
    "subject.memberTenantIds",
    "resource.tenantId",
    "resource.ownerId",
    "resource.status",
    "context.activeTenantId"
  ]
}
```

`sessionId` được minh họa như định danh **do middleware xác thực cấp**, không phải chuỗi PIP tin trực tiếp từ client. Kênh PDP–PIP cần xác thực dịch vụ và ủy quyền truy vấn loại attribute tương ứng.

Phản hồi minh họa:

```json
{
  "requestId": "req-802",
  "attributes": {
    "subject.active": true,
    "subject.rolesByTenant": { "alpha": ["editor"] },
    "subject.memberTenantIds": ["alpha"],
    "resource.tenantId": "alpha",
    "resource.ownerId": "u-17",
    "resource.status": "draft",
    "context.activeTenantId": "alpha"
  },
  "sourceVersions": {
    "subject.rolesByTenant": "entitlement-rev-63",
    "resource.status": "report-version-18"
  },
  "retrievedAt": "2026-11-28T10:00:00Z",
  "schemaVersion": "authz-attributes-v2"
}
```

Đây là **hợp đồng ví dụ**, không phải chuẩn định dạng bắt buộc. Những yếu tố cần xác định rõ:

- **Kiểu và miền giá trị:** `subject.active` phải là boolean, `tenantId` là định danh hợp lệ, `classification` thuộc allowlist; không ép mọi chuỗi thành truthy.
- **Nguồn có thẩm quyền:** ai được quyền cập nhật role, classification, session và resource ownership.
- **Đúng identity và scope:** subject ID trong phản hồi phải khớp identity đã xác thực; resource ID/type và tenant phải khớp tài nguyên được yêu cầu.
- **Độ mới (freshness):** dữ liệu tuổi tối đa bao lâu, khi quyền bị thu hồi thì cache bị vô hiệu ra sao.
- **Version/consistency:** role revision, resource version, policy version; không gộp các snapshot khác nhau mà không biết ảnh hưởng.
- **Tính đầy đủ:** trường policy yêu cầu bị thiếu là lỗi đánh giá, không đồng nghĩa với giá trị `false`, `[]` hoặc `public`.
- **Bảo mật nguồn:** xác thực dịch vụ, phân quyền tối thiểu cho PIP, truyền dữ liệu qua kênh an toàn và log có chọn lọc.

## 7. Thiếu attribute, sai kiểu và mâu thuẫn nguồn: Không được đoán quyền

PDP cần phân biệt **giá trị hợp lệ không thỏa điều kiện** và **không có dữ kiện đáng tin để đánh giá**:

| Dữ liệu PIP | Ý nghĩa | Cách xử lý |
|---|---|---|
| `rolesByTenant["alpha"] = []` từ nguồn đúng, schema hợp lệ | Đã tra cứu; user không có role ở alpha | Không cấp quyền dựa trên role |
| `rolesByTenant["alpha"]` không có key dù policy bắt buộc kiểm tra | Attribute thiếu/chưa xác định | `Indeterminate`; PEP chặn |
| `resource.status = "locked"` đúng schema | Tài liệu đang bị khóa | `Deny` khi policy cấm sửa |
| `resource.classification = null` không được policy hỗ trợ | Thiếu giá trị bắt buộc | Không biến thành `public`; chặn |
| `subject.active = "false"` (string) | Sai kiểu; string `"false"` có thể truthy trong code | Lỗi schema; chặn |
| PIP timeout, lỗi mạng, lỗi dịch vụ | Không lấy được attribute đáng tin | `Indeterminate`; PEP chặn |
| Session store nói activeTenant A, resource DB nói tenant B | Dữ liệu có thật nhưng không thỏa tenant boundary | `Deny` |
| Hai nguồn role mâu thuẫn | Không rõ nguồn nào có thẩm quyền hoặc dữ liệu đã đổi | Theo quy tắc ưu tiên nguồn đã phê duyệt; nếu không phân giải an toàn được, chặn |

**Default deny**: không có policy nào cho phép → từ chối. **Explicit deny**: một policy áp dụng và chủ động từ chối. **Fail closed**: policy không thể đánh giá tin cậy do lỗi hoặc thiếu dữ kiện → không thực thi hành động. Cách phân loại kết quả nội bộ có thể khác giữa các engine, nhưng PEP **chỉ chấp nhận `Permit` hợp lệ**.

### Tránh ưu tiên “nguồn thuận lợi hơn”

Ví dụ JWT cũ nói `role=editor`, còn entitlement service hiện hành nói đã bị thu hồi. Nếu entitlement service là nguồn hiện hành có thẩm quyền, không chọn role từ JWT chỉ vì nó cấp quyền. Nếu yêu cầu chính sách cho phép token tự mang role trong thời hạn nhất định, phải **thiết kế rõ cam kết thu hồi**, vòng đời token và giới hạn sử dụng; không âm thầm chuyển nguồn khi hệ thống lỗi.

## 8. Ví dụ TypeScript: Đọc attribute từ nhiều nguồn rồi đánh giá ABAC

Ví dụ dùng API báo cáo. PEP cung cấp identity đã xác minh và action do server ánh xạ. PIP tập hợp dữ kiện subject, session và resource; PDP từ chối an toàn khi thiếu thông tin. Dữ liệu PIP đi qua mạng được xem là `unknown` để nhấn mạnh **kiểm tra schema ở runtime**, không dùng ép kiểu `as` thay cho validate.

```ts
type Action = "report:read" | "report:update";
type Effect = "Permit" | "Deny" | "Indeterminate";

type VerifiedIdentity = { subjectId: string; sessionId: string };
type AuthzRequest = {
  identity: VerifiedIdentity;
  resourceId: string;
  action: Action; // handler chọn, không nhận quyền từ request body
};

type SubjectFacts = {
  id: string;
  active: boolean;
  memberTenantIds: string[];
  rolesByTenant: Record<string, string[]>;
  clearance: "standard" | "restricted";
};

type SessionFacts = {
  subjectId: string;
  valid: boolean;
  activeTenantId: string;
};

type ReportFacts = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "public" | "restricted";
  status: "draft" | "locked";
  version: number;
};

interface PIP {
  getSubject(id: string): Promise<unknown>;
  getSession(id: string): Promise<unknown>;
  getReport(id: string): Promise<unknown>;
}

type Decision = {
  effect: Effect;
  reasonCode: string;
  policyVersion: string;
  resourceVersion?: number;
};

const POLICY_VERSION = "report-authz-v4";
const isRecord = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const isString = (v: unknown): v is string =>
  typeof v === "string" && v.length > 0;
const isStringList = (v: unknown): v is string[] =>
  Array.isArray(v) && v.every(isString);

function isSubject(v: unknown): v is SubjectFacts {
  if (!isRecord(v) || !isRecord(v.rolesByTenant)) return false;
  return isString(v.id) && typeof v.active === "boolean" &&
    isStringList(v.memberTenantIds) &&
    Object.values(v.rolesByTenant).every(isStringList) &&
    (v.clearance === "standard" || v.clearance === "restricted");
}

function isSession(v: unknown): v is SessionFacts {
  return isRecord(v) && isString(v.subjectId) &&
    typeof v.valid === "boolean" && isString(v.activeTenantId);
}

function isReport(v: unknown): v is ReportFacts {
  return isRecord(v) && isString(v.id) && isString(v.tenantId) &&
    isString(v.ownerId) &&
    (v.classification === "public" || v.classification === "restricted") &&
    (v.status === "draft" || v.status === "locked") &&
    typeof v.version === "number" &&
    Number.isSafeInteger(v.version) && v.version >= 0;
}

async function authorize(req: AuthzRequest, pip: PIP): Promise<Decision> {
  const deny = (reasonCode: string, resourceVersion?: number): Decision => ({
    effect: "Deny", reasonCode, policyVersion: POLICY_VERSION, resourceVersion,
  });
  const indeterminate = (reasonCode: string): Decision => ({
    effect: "Indeterminate", reasonCode, policyVersion: POLICY_VERSION,
  });

  let subjectRaw: unknown, sessionRaw: unknown, reportRaw: unknown;
  try {
    [subjectRaw, sessionRaw, reportRaw] = await Promise.all([
      pip.getSubject(req.identity.subjectId),
      pip.getSession(req.identity.sessionId),
      pip.getReport(req.resourceId),
    ]);
  } catch {
    return indeterminate("pip_unavailable");
  }

  if (reportRaw === null) return deny("resource_not_found");
  if (!isSubject(subjectRaw) || !isSession(sessionRaw) || !isReport(reportRaw))
    return indeterminate("missing_or_invalid_attributes");

  // Kiểm chứng dữ liệu trả về đúng subject/session và resource đã yêu cầu.
  if (subjectRaw.id !== req.identity.subjectId ||
      sessionRaw.subjectId !== subjectRaw.id ||
      reportRaw.id !== req.resourceId)
    return indeterminate("attribute_identity_mismatch");

  if (!subjectRaw.active || !sessionRaw.valid)
    return deny("inactive_account_or_session", reportRaw.version);

  const tenant = sessionRaw.activeTenantId; // do session store xác nhận
  if (!subjectRaw.memberTenantIds.includes(tenant) ||
      reportRaw.tenantId !== tenant)
    return deny("tenant_boundary", reportRaw.version);

  // Policy yêu cầu tập role của tenant phải tồn tại và đúng schema.
  const roles = subjectRaw.rolesByTenant[tenant];
  if (!Array.isArray(roles))
    return indeterminate("missing_tenant_roles");

  if (reportRaw.classification === "restricted" &&
      subjectRaw.clearance !== "restricted")
    return deny("insufficient_clearance", reportRaw.version);

  if (req.action === "report:read") {
    const allowed = roles.includes("viewer") || roles.includes("editor");
    return allowed
      ? { effect: "Permit", reasonCode: "read_allowed",
          policyVersion: POLICY_VERSION, resourceVersion: reportRaw.version }
      : deny("missing_read_grant", reportRaw.version);
  }

  if (req.action === "report:update") {
    const allowed = roles.includes("editor") &&
      reportRaw.ownerId === subjectRaw.id && reportRaw.status === "draft";
    return allowed
      ? { effect: "Permit", reasonCode: "update_allowed",
          policyVersion: POLICY_VERSION, resourceVersion: reportRaw.version }
      : deny("update_conditions_not_met", reportRaw.version);
  }

  return deny("unsupported_action", reportRaw.version);
}
```

**Đọc kết quả của ví dụ:**

- `isSubject`, `isSession` và `isReport` kiểm tra kiểu dữ liệu trước khi dùng. `active="false"` (chuỗi) sẽ không vượt qua validator boolean.
- `subject.id`, `session.subjectId` và `resource.id` phải khớp với định danh trong yêu cầu **đã được xác thực/chuẩn hóa**, tránh PIP trả một record khác.
- `rolesByTenant[tenant]` chỉ lấy role trong **tenant hiện hoạt**, không gộp mọi role của subject ở các tenant khác nhau.
- Role `editor` chưa đủ để sửa: report còn phải đúng tenant, owner, trạng thái và classification.
- Lỗi mạng, thiếu metadata hoặc dữ kiện sai schema trả `Indeterminate`; **PEP phải chặn**, không được coi đó là quyền cho phép.

Mẫu mã **không xử lý đầy đủ cơ chế timeout, authn của service-to-service, version của từng nguồn, cache, policy combining hay kiểm soát MFA**. Trong triển khai thật, adapter PIP cần giới hạn deadline, kết nối tin cậy và bổ sung metadata provenance/độ mới; PDP hoặc PEP cần xử lý policy version và các obligation. Nếu client có token scope giới hạn action, phải kiểm tra scope đã xác minh như một chốt chặn bổ sung.

### PEP thực thi quyết định trên server

```ts
// Pseudocode: helper tùy thuộc framework và database của ứng dụng.
async function patchReportHandler(req: HttpRequest, pip: PIP) {
  const identity = requireVerifiedIdentity(req);
  const reportId = req.params.reportId;
  const decision = await authorize({
    identity, resourceId: reportId, action: "report:update",
  }, pip);

  await auditDecision(identity.subjectId, reportId, decision);
  if (decision.effect !== "Permit") return forbidOrUnavailable(decision);

  const patch = validateEditableFields(req.body); // chỉ cho title/description
  const updated = await updateReportIfCurrent({
    id: reportId,
    expectedVersion: decision.resourceVersion!,
    verifiedIdentity: identity,
    patch,
  });
  return updated ? okResponse(updated) : conflictOrNotFoundResponse();
}
```

Hàm `updateReportIfCurrent` phải xác minh lại các điều kiện quan trọng ở thời điểm ghi (tenant, owner, trạng thái và version) bằng transaction/conditional update phù hợp. Ví dụ handler chỉ cho thấy **nơi đặt PEP**, không phải triển khai hoàn chỉnh. Không dùng `req.body.tenantId` hay `req.body.ownerId` để quyết định quyền; không dùng `requestId` sai khác đối tượng PDP đã kiểm tra để ghi database.

## 9. Độ mới (freshness), cache và thu hồi quyền

ABAC có thể sai ngay cả khi mọi attribute từng đúng tại một thời điểm. Ví dụ:

```text
09:00  PIP lưu role editor của Alice trong cache.
09:05  Quản trị viên thu hồi role editor ở nguồn entitlement.
09:10  Alice gửi report:update.
09:10  PDP dùng cache 09:00 và trả Permit nếu không kiểm soát độ mới.
```

Nếu hệ thống cam kết role bị thu hồi có hiệu lực ngay hoặc trong một giới hạn ngắn, **cache phải tuân thủ cam kết đó**. Giải pháp có thể là TTL phù hợp mức rủi ro, invalidation qua sự kiện, kiểm tra revision, hoặc đọc lại nguồn có thẩm quyền cho hành động nhạy cảm. Không có một TTL mặc định phù hợp cho mọi nghiệp vụ.

### Cache key cần bao gồm phạm vi

Không cache role chỉ theo `subjectId` rồi dùng cho mọi tenant. Khóa cache thuộc tính/decision phải phản ánh phạm vi và các yếu tố có thể đổi quyết định:

| Loại cache | Thuộc tính/khóa cần cân nhắc | Rủi ro nếu thiếu |
|---|---|---|
| Membership/roles | Subject, tenant, nguồn, revision, giới hạn tuổi | Role tenant A áp dụng cho tenant B |
| Resource metadata | Resource type, canonical ID, tenant/namespace, version | Quyết định hoặc dữ liệu của đối tượng khác bị tái sử dụng |
| Session/MFA | Session ID, subject, trạng thái, expiration, thời điểm MFA | Dùng phiên hết hạn hoặc xác minh MFA đã quá cũ |
| Authorization decision | Subject, action, resource, tenant, policy version và thuộc tính phụ thuộc | Dùng lại `Permit` sau khi policy/owner/status đổi |

Không có snapshot nhất quán tự động khi PDP gọi các nguồn khác nhau. Một kết quả có thể chứa role mới từ entitlement nhưng `resource.ownerId` cũ từ database. Với thao tác rủi ro cao, cần thiết kế version, transaction, conditional write hoặc kiểm tra lại trong giới hạn mà hệ thống có thể bảo đảm.

### TOCTOU: Attribute đúng lúc kiểm tra nhưng sai lúc thực thi

```text
T1: PDP đọc report.status = draft, version = 18 -> Permit.
T2: Workflow khác đổi status thành locked, version = 19.
T3: API cố ghi bằng quyết định dựa trên version 18.
```

Một phương án bảo vệ tại database:

```sql
UPDATE reports
SET title = :validatedTitle, version = version + 1
WHERE id = :verifiedReportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion;
```

Nếu số bản ghi bị cập nhật bằng `0`, không báo thành công. Với role/membership ở service khác, cần lựa chọn mức độ nhất quán và thu hồi quyền phù hợp; một câu SQL không tạo transaction xuyên các hệ thống một cách tự động.

## 10. Quy tắc an toàn cho nguồn context và dữ liệu do client mang đến

Một số attribute môi trường khó xác minh hơn dữ liệu database:

- **Thời gian:** dùng đồng hồ phía server và xử lý timezone/quy tắc thời gian rõ ràng; không tin `requestedTime` do client tự khai để vượt điều kiện giờ hành chính.
- **IP client:** phải hiểu chuỗi proxy tin cậy. Header `X-Forwarded-For` có thể bị client giả nếu gateway không chặn/ghi đè đúng; cần xác định IP qua hạ tầng reverse proxy được cấu hình an toàn. IP/địa lý không nên là bằng chứng danh tính duy nhất.
- **Thiết bị/độ tin cậy:** một cờ `deviceTrusted=true` do client tự khai không đủ; tín hiệu cần nguồn xác minh thực tế và thời hạn phù hợp.
- **MFA:** dựa trên identity/session service đã xác nhận, không dựa vào JSON body hoặc chỉ thông báo UI “đã xác thực”.
- **Nhãn phân loại tài nguyên:** không đặt mặc định `public` khi dữ liệu thiếu hoặc service phân loại lỗi. Có thể lưu ở trạng thái chờ phân loại với policy truy cập hạn chế.
- **Active tenant:** nếu client được phép chọn tenant qua path/header, server phải kiểm tra membership và ngữ cảnh phiên; không lấy lựa chọn đó làm một “bằng chứng quyền”.

Đặc biệt, các attribute **suy ra từ client** (địa lý thiết bị, thời gian thiết bị, cờ tính năng) có thể dùng hỗ trợ trải nghiệm hoặc đánh giá rủi ro, nhưng không nên nâng thành bằng chứng cấp quyền mạnh nếu không có quy trình xác minh thích hợp.

## 11. Bảo mật và quyền riêng tư khi PIP tập hợp attribute

PIP có thể đọc nhiều thông tin hơn người dùng cuối được phép thấy. Vì vậy **least privilege** cũng áp dụng cho bản thân hệ thống cung cấp attribute:

1. **Xác thực dịch vụ:** PDP/PIP dùng service identity riêng với kênh xác thực, không dựa vào IP nội bộ để mặc định tin tưởng.
2. **Chỉ truy vấn attribute cần thiết:** policy chỉ cần tenant và role thì không gửi toàn bộ hồ sơ cá nhân, token hoặc tài liệu.
3. **Phân quyền trên nguồn dữ liệu:** PIP không nên được cấp quyền sửa role/ACL chỉ để phục vụ truy vấn đọc; tách quyền đọc và quản trị.
4. **Validate và chuẩn hóa:** dùng schema version, kiểu dữ liệu, định danh canonical và mapping nguồn được duyệt; không âm thầm thay thế lỗi bằng giá trị có lợi.
5. **Bảo vệ tenant:** kiểm tra scope truy vấn, key cache và đối tượng đích; tránh trộn dữ liệu giữa tenant chỉ vì ID nội bộ trùng.
6. **Kiểm soát log và trace:** ghi nguồn, version, reason code, độ trễ; không ghi toàn bộ attribute nhạy cảm hoặc dữ liệu định danh không cần thiết.
7. **Giám sát vận hành:** theo dõi PIP timeout, schema mismatch, missing attribute, cache stale và quyết định `Indeterminate`.

Khi cần kiểm toán, một bản ghi quyết định có thể gồm `requestId`, subject ID đã xác minh, action, resource type/ID, tenant, policy version, effect, reason code, attribute source/version và thời điểm đánh giá. Thông tin đủ để điều tra **không đồng nghĩa** phải lưu toàn bộ giá trị thuộc tính nhạy cảm.

## 12. Ma trận kiểm thử Attribute source

Giả sử Alice thuộc tenant `alpha`, có role `editor`, là owner của `R42`; báo cáo đang `draft` và có classification `public`. Test cần kiểm tra **nguồn và độ tin cậy** của attribute, không chỉ đưa một object đã chuẩn bị vào PDP.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| A01 | Attribute từ nguồn đúng, account/session hợp lệ, editor là owner | `Permit` cho `report:update` nếu thỏa đủ điều kiện |
| A02 | Client gửi `{"roles":["admin"]}`, PIP trả roles không có editor | Không cấp quyền theo body |
| A03 | Client gửi `tenantId=alpha`, resource DB nói `beta` | `Deny` vì sai tenant |
| A04 | Client đổi URL từ `R42` sang report của người khác | Quyết định trên record thật; không tự dùng owner của `R42` |
| A05 | PIP trả `subject.active="false"` (chuỗi) | Lỗi schema, không cấp quyền |
| A06 | PIP role trả `rolesByTenant.alpha=[]` hợp lệ | Không có grant từ role; `Deny` nếu không có đường cấp khác |
| A07 | PIP thiếu `rolesByTenant.alpha` | `Indeterminate`; PEP chặn |
| A08 | PIP report thiếu `classification` bắt buộc | Không mặc định `public`; PEP chặn |
| A09 | PIP không phản hồi/timeout | `Indeterminate`; không có side effect |
| A10 | Session có subject ID khác với directory | Không được cấp quyền do identity mismatch |
| A11 | Metadata resource có ID khác với ID được hỏi | Không dùng metadata sai đối tượng để cấp quyền |
| A12 | Token có role cũ, entitlement đã thu hồi | Tuân thủ nguồn có thẩm quyền và cam kết độ mới/thu hồi |
| A13 | Cache role tenant A được dùng cho request tenant B | Test phải phát hiện; không cấp quyền vượt tenant |
| A14 | Report đổi `draft` thành `locked` trước lúc ghi | Conditional update chặn thao tác cũ |
| A15 | IP header do client giả, gateway không xác thực | Không coi header giả là thuộc tính tin cậy để cấp quyền |
| A16 | Role `editor` đúng nhưng resource classification `restricted`, clearance thấp | `Deny` theo ABAC |

Ví dụ unit test cho hàm `authorize`:

```ts
const subject = {
  id: "alice", active: true,
  memberTenantIds: ["alpha"],
  rolesByTenant: { alpha: ["editor"] },
  clearance: "standard",
};
const session = {
  subjectId: "alice", valid: true, activeTenantId: "alpha",
};
const report = {
  id: "R42", tenantId: "alpha", ownerId: "alice",
  classification: "public", status: "draft", version: 18,
};
const req: AuthzRequest = {
  identity: { subjectId: "alice", sessionId: "session-1" },
  resourceId: "R42", action: "report:update",
};

function fakePip(
  overrides: Partial<{ subject: unknown; session: unknown; report: unknown }> = {},
): PIP {
  return {
    getSubject: async () => overrides.subject ?? subject,
    getSession: async () => overrides.session ?? session,
    getReport: async () => overrides.report ?? report,
  };
}

expect((await authorize(req, fakePip())).effect).toBe("Permit");
expect((await authorize(req, fakePip({
  subject: { ...subject, rolesByTenant: { alpha: [] } },
}))).effect).toBe("Deny");
expect((await authorize(req, fakePip({
  subject: { ...subject, active: "false" },
}))).effect).toBe("Indeterminate");
expect((await authorize(req, fakePip({
  report: { ...report, tenantId: "beta" },
}))).effect).toBe("Deny");
expect((await authorize(req, fakePip({
  report: { ...report, classification: undefined },
}))).effect).toBe("Indeterminate");
```

Các `expect` giả định Jest/Vitest. `fakePip` minh họa cách thay dữ liệu, không phải integration test với nguồn thật. Lưu ý toán tử `??` trong helper chỉ phù hợp với những fixture không cần mô phỏng giá trị `null`; khi kiểm thử resource không tồn tại, cần xây helper phân biệt **key không được truyền** với **key có giá trị null**.

Integration test cần chứng minh: middleware không tin header/body role, PIP thật chỉ đọc tenant/owner từ nguồn có thẩm quyền, cache có khóa và độ mới đúng, PDP xử lý timeout đúng, PEP chặn khi không có `Permit`, và database không thay đổi khi resource bị khóa hoặc quyền bị thu hồi.

## 13. Bài tập tình huống

Một nền tảng đa tenant lưu tài liệu có ba nguồn thông tin:

- **JWT** chứa `sub="mai"` và `role="editor"` được phát hành 30 phút trước.
- **Entitlement service** vừa gỡ quyền editor của Mai trong tenant `north` nhưng vẫn cho Mai membership ở đó.
- **Document database** xác định tài liệu `D9` thuộc tenant `south`, owner là Bình, classification `restricted`.

Mai gửi request:

```http
PATCH /documents/D9
X-Tenant: north
X-Role: admin

{"title":"Đã sửa","classification":"public","ownerId":"mai"}
```

**Hãy trả lời:**

1. Mỗi attribute quan trọng của request phải đến từ nguồn nào? Có thể tin `X-Role` và body `classification`/`ownerId` không?
2. JWT còn hợp lệ có đủ chứng minh Mai vẫn là editor trong `north` không? Quyết định phụ thuộc cam kết thu hồi nào?
3. Nếu Mai là thành viên `north` nhưng `D9` thuộc `south`, PDP phải kết luận gì?
4. Nếu entitlement service timeout trong lúc quyết định, PDP và PEP xử lý thế nào?
5. Nếu một report/document vừa đổi tenant hoặc trạng thái sau khi PDP kiểm tra, cần kiểm soát gì tại thời điểm ghi?

**Gợi ý:** Identity từ token/session đã xác minh, role/membership từ nguồn entitlement có thẩm quyền, owner/tenant/classification từ database, active tenant từ ngữ cảnh phiên đã kiểm tra membership. Không tin body/header tự khai. Tài liệu `D9` không cùng tenant hiện hoạt nên phải từ chối; role đã thu hồi không được tự dùng lại trái cam kết độ mới. PIP lỗi thì không có `Permit` an toàn. Khi ghi cần transaction/điều kiện theo ID, tenant, owner, trạng thái và version phù hợp.

## 14. Ghi nhớ

**Attribute source** là nền tảng độ tin cậy của ABAC. Một điều kiện policy chỉ đúng khi các attribute dùng để xét nó có **nguồn có thẩm quyền, định danh chính xác, kiểu dữ liệu hợp lệ, phạm vi tenant đúng và độ mới phù hợp**. PIP cung cấp dữ kiện, PDP đánh giá policy, PEP thực thi quyết định ở server và PAP quản lý chính sách. Claim đã ký, client body, cache hay một bản ghi thiếu thuộc tính không được tự nâng thành bằng chứng cấp quyền. Khi thiếu dữ kiện bắt buộc hoặc nguồn không đáng tin, phải từ chối an toàn; kiểm thử, version và audit giúp chứng minh quyết định vẫn đúng khi hệ thống thay đổi hoặc gặp sự cố.
