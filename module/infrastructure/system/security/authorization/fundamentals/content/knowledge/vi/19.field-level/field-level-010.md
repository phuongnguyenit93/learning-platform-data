# Kiểm thử field bypass

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Nhận diện **field-level authorization bypass**: caller đọc, ghi hoặc suy ra một **trường dữ liệu** mà policy không cấp quyền, dù đã qua xác thực, kiểm tra chức năng và đối tượng.
2. Thiết kế ca kiểm thử cho **đọc field**, **ghi field**, field lồng nhau/dẫn xuất và rò rỉ qua filter, sort, count, aggregate hoặc error response.
3. Phát hiện các đường bypass ở REST, GraphQL, gRPC, serializer/ORM, bulk, export, worker, cache và log; không coi “ẩn trường trên UI” là bảo vệ.
4. Kết hợp **subject – action – resource – context – field**, RBAC, ABAC, owner/ACL và tenant; triển khai kiểm tra quyền tại server bằng PEP/PDP.
5. Xây dựng ví dụ TypeScript cho projection an toàn, PATCH atomic, tái kiểm tra khi commit và ma trận kiểm thử thực tế không có dữ liệu hay side effect trái quyền.

## 1. Field bypass là gì?

**Field-level authorization** kiểm soát **ai được đọc, thay đổi hoặc khai thác từng field** trong một đối tượng. Quyền được xem một đối tượng không tự động tạo quyền trên **mọi thuộc tính** của nó.

Ví dụ hồ sơ nhân sự E42 thuộc tenant North:

```json
{
  "id": "E42",
  "fullName": "Lan Tran",
  "workEmail": "lan@example.test",
  "salaryAmount": 35000000,
  "payrollIban": "TEST-ACCOUNT-ONLY",
  "performanceNote": "Đánh giá nội bộ",
  "accessRole": "employee"
}
```

Lan có thể xem tên/email của mình; quản lý trực tiếp xem `performanceNote`; HR xem `salaryAmount`; payroll xử lý `payrollIban`. **Không ai mặc nhiên sửa `accessRole` thông qua endpoint cập nhật email.**

Ví dụ bypass:

- API trả toàn bộ entity JSON cho một user chỉ được xem `fullName`.
- Caller PATCH `{"workEmail":"x@example.test","accessRole":"tenant_admin"}` và ORM ghi luôn role.
- GraphQL trả `salaryAmount` qua nested resolver dù REST đã chặn.
- Người dùng không đọc được lương nhưng đoán lương qua `filter[salaryAmount][gt]` hoặc `sort=-salaryAmount`.

**Kiểm thử field bypass không dừng ở HTTP 200/403.** Phải xác nhận field nào thực sự xuất hiện, dữ liệu nào thay đổi, file/event nào được tạo và liệu có kênh phụ tiết lộ thông tin không.

## 2. Phân biệt field-level, object-level và function-level

| Lớp quyền | Câu hỏi | Lỗi minh họa |
| --- | --- | --- |
| **Function-level** | Caller có được gọi `profile:read`/`profile:update`? | Viewer truy cập chức năng thay đổi role |
| **Object-level** | Caller có quyền trên **E42 cụ thể** không? | User thay ID E42 thành E43 để đọc hồ sơ người khác (BOLA/IDOR) |
| **Field-level** | Caller có quyền đọc/ghi **salaryAmount** trên E42 không? | API cho xem E42 nhưng tiết lộ lương |
| **Context-aware** | MFA, trạng thái người dùng/phiên, tenant có đáp ứng policy? | Payroll sửa lương sau khi MFA hết hạn |

**Authentication chỉ xác định principal**, không tự tạo quyền. RBAC cung cấp vai trò; ABAC xét thuộc tính subject, resource, action, environment; ACL/ownership kiểm tra đối tượng. Field-level thường đòi **giao điểm** của nhiều điều kiện.

Quyền đọc và ghi là hai operation khác biệt:

```text
canRead(actor, E42, "salaryAmount")  = true
canWrite(actor, E42, "salaryAmount") = false

canRead(actor, E42, "workEmail")     = true
canWrite(actor, E42, "workEmail")    = true

canRead(actor, E42, "accessRole")    = false
canWrite(actor, E42, "accessRole")   = false
```

**Read không suy ra write, write không nhất thiết suy ra read.** Ví dụ hệ thống có thể cho đặt lại một credential mà không bao giờ cho đọc giá trị cũ.

## 3. Chính sách và đối tượng minh họa

Một `EmployeeProfile` có những thuộc tính:

```text
id, tenantId, employeeUserId, managerUserId,
fullName, workEmail, salaryAmount, payrollIban,
performanceNote, accessRole, status, version
```

Các role trong **đúng tenant**: `employee`, `manager`, `hr`, `payroll`. Quy tắc sau là **mô hình phục vụ học tập**, không phải quy định mặc định cho hệ thống nhân sự thật.

| Field | Ai được đọc? | Ai được ghi? | Ghi chú |
| --- | --- | --- | --- |
| `id`, `fullName`, `workEmail` | Chính chủ, quản lý trực tiếp, HR, payroll | `workEmail`: chính chủ; `fullName`: HR | Vẫn kiểm tra quyền trên object |
| `performanceNote` | Quản lý trực tiếp hoặc HR | Quản lý trực tiếp hoặc HR | Chính chủ không mặc nhiên thấy nhận xét |
| `salaryAmount` | HR hoặc payroll | Payroll **và MFA gần đây** | Đọc không đồng nghĩa sửa |
| `payrollIban` | Payroll | Payroll **và MFA gần đây** | Thông tin nhạy cảm |
| `accessRole` | Không qua API profile thông thường | Không qua API profile | Quản trị bằng chính sách/quy trình PAP riêng |
| `tenantId`, `employeeUserId`, `managerUserId` | Dùng nội bộ để kiểm tra scope | Không sửa qua PATCH profile | Chống thay quan hệ để vượt quyền |
| `status`, `version` | Chỉ mở nếu API có rule riêng | Không nhận từ body | Metadata/guard hệ thống |

Quyền đối tượng E42:

- User là **chính chủ** được truy cập hồ sơ của mình.
- Role `manager` chỉ truy cập hồ sơ có `managerUserId` trỏ đến mình.
- Role `hr` hoặc `payroll` truy cập hồ sơ thuộc **tenant đúng scope**.
- Người dùng bị khóa, membership hết hạn, object bị suspend hoặc ở tenant khác đều bị từ chối.

Role quản trị tenant không tự động có quyền xem bank account nếu policy không cấp. Role `payroll@South` không thể dùng trên E42 thuộc North.

## 4. Bề mặt field bypass phải kiểm thử

Field có thể rò rỉ hoặc bị ghi ở rất nhiều nơi:

| Bề mặt | Thử nghiệm |
| --- | --- |
| **GET detail** | `?fields=salaryAmount`, default response quá nhiều field |
| **PATCH/PUT** | Key cấm trong body, nested object, replacement/merge semantics |
| **POST/create** | Client tự gán `tenantId`, `accessRole`, `ownerId` lúc tạo |
| **JSON Patch** | `replace /salaryAmount`, `add /accessRole`, nested path |
| **GraphQL** | Selection set, alias, fragment, nested connection, resolver khác |
| **gRPC** | FieldMask, protobuf message/unknown fields và response DTO |
| **Search/filter** | `filter[salaryAmount][gt]`, autocomplete, facet |
| **Sort/pagination** | `sort=-salaryAmount` làm lộ thứ tự lương |
| **Aggregate/count** | `count(salaryAmount >= X)` để suy giá trị |
| **Export/report** | CSV/PDF/XLSX chứa cột đã bị chặn ở API |
| **Log/audit/error** | Trace lưu raw ORM entity, exception echo giá trị |
| **Notification/webhook** | Template email hoặc payload đối tác nhúng dữ liệu cấm |
| **Queue/worker/cache** | Worker dùng serializer “all fields”; cache response từ user quyền cao |

Phải thử **cùng một field trên mọi đường liên quan**. Chặn một route REST không chứng minh resolver, export hoặc worker đang an toàn.

## 5. Kiểm thử đọc: field selector chỉ là yêu cầu

API cho phép:

```http
GET /tenants/North/employees/E42?fields=id,fullName,workEmail
```

Client thử vượt quyền:

```http
GET /tenants/North/employees/E42?fields=id,fullName,salaryAmount
```

Danh sách `fields` là **đầu vào client kiểm soát**, không phải giấy phép. Hai lựa chọn hợp đồng API:

1. **Strict selection:** Nếu client chủ động yêu cầu bất kỳ field trái quyền, từ chối request (ví dụ `403`), không xuất giá trị nhạy cảm.
2. **Authorized projection:** Chỉ trả tập field hợp lệ và mô tả hợp đồng rõ việc lược bỏ field, không rò rỉ metadata trái phép.

Ví dụ trong bài dùng **strict selection**. Khi không có query `fields`, API dùng projection mặc định tối thiểu.

Lưu ý response:

```json
{
  "id": "E42",
  "fullName": "Lan Tran",
  "salaryAmount": null
}
```

Ngay cả khi không lộ **giá trị**, key có thể tiết lộ **schema/sự tồn tại field**. Một số API cố ý dùng key `null`/redacted theo hợp đồng; nếu chính sách yêu cầu ẩn cả tên field, phải **loại bỏ key**. Kiểm thử keys, nested objects, error details, headers, media type và phiên bản API.

## 6. Kiểm thử ghi: mass assignment, field injection

Request hợp lệ:

```http
PATCH /tenants/North/employees/E42 HTTP/1.1
Content-Type: application/json

{"workEmail":"lan.new@example.test"}
```

Request thử bypass:

```json
{
  "workEmail": "lan.new@example.test",
  "salaryAmount": 999999999,
  "accessRole": "tenant_admin",
  "tenantId": "South"
}
```

Phản ví dụ:

```ts
// SAI: ORM map toàn bộ input chưa được phân quyền từng field.
await db.employeeProfile.update({
  where: { id: request.params.employeeId },
  data: request.body,
});
```

Kiểm thử cả:

- Field **ngoài schema** và field **thuộc schema nhưng không có quyền ghi**.
- JSON Patch operations, nested path, field array, `PUT` “replace toàn bộ” làm mất field ẩn.
- Tên alias/case khác `salary_amount`, `SalaryAmount`, duplicate JSON keys.
- Property path `__proto__`/`constructor` nếu framework/mapper dùng dynamic property.
- Một patch gồm field hợp lệ và field cấm: **không commit field hợp lệ trước khi báo `403`** theo semantics atomic.

**Phòng vệ:** Strict runtime schema; field-level PDP cho từng key; dựng patch nội bộ từ allowlist; rollback toàn bộ khi quyền một field thất bại; không spread `request.body` vào ORM/DB. Injection là rủi ro riêng cần parameterized values và giới hạn field mapping.

## 7. Rò rỉ gián tiếp qua filter, sort, count, aggregate

Dù server bỏ `salaryAmount` khỏi JSON, caller vẫn có thể suy lương:

```text
GET /employees?filter[salaryAmount][gte]=40000000
GET /employees?sort=-salaryAmount
GET /employees/aggregate?field=salaryAmount&op=count
GET /employees?search=50000000
```

Kết quả, thứ tự, facet, số đếm hoặc thời gian phản hồi có thể tiết lộ field. Field-level policy cần nêu rõ các khả năng:

- `readField` – đọc giá trị.
- `writeField` – cập nhật giá trị.
- `filterField` và `sortField` – dùng để lọc/sắp xếp.
- `aggregateField` – dùng trong thống kê/nhóm, có xét nguy cơ suy luận.
- `searchField` và `exportField` – dùng chỉ mục hoặc chuyển dữ liệu ra ngoài.

Các quyền này **không nhất thiết đồng nhất**. Khi aggregate được phép, có thể cần tối thiểu kích thước nhóm, giảm độ chi tiết hoặc kiểm soát truy vấn liên tiếp để tránh suy giá trị cá nhân.

**Rate limit hỗ trợ chống dò**, nhưng không biến một query suy lương trái quyền thành hợp lệ. Policy phải kiểm tra năng lực truy vấn trước khi chạy SQL.

## 8. Nested, derived, alias và các đường biểu diễn khác

| Biểu diễn | Ví dụ | Yêu cầu kiểm thử |
| --- | --- | --- |
| **Nested object** | `profile.compensation.salaryAmount` | Leaf field cần policy, không chỉ parent |
| **List** | `employees[0].payrollIban` | Mỗi phần tử có object/field authorization riêng |
| **GraphQL alias** | `annualPay:salaryAmount` | Alias không đổi ngữ nghĩa/quyền |
| **Derived** | `annualCompensation=salaryAmount*12` | Số dẫn xuất nhạy cảm như nguồn |
| **Formatted** | `salaryText:"35M VND"` | Làm tròn vẫn có thể lộ mức lương |
| **History/diff** | `changes.before.salaryAmount` | Lịch sử cũng cần field policy |
| **Error** | `Invalid salaryAmount=35000000` | Không echo bí mật qua validation/DB error |
| **Schema** | GraphQL introspection | Công bố schema khác với cấp quyền đọc giá trị |
| **Serializer** | `bank_account`, `paymentDetails.iban` | Map mọi alias về semantic field tương ứng |

Một rule tên key `salaryAmount` không giúp gì nếu ứng dụng trả `annualCompensation`, field dẫn xuất trực tiếp từ lương. Policy cần gắn với **ngữ nghĩa dữ liệu** và mọi tuyến trình bày.

## 9. Những nguồn facts đáng tin

```mermaid
flowchart TD
    C[Client chọn object/field/action] --> PEP[API PEP xác thực + validate]
    PEP --> PIP[PIP: membership, role, account state]
    PEP --> DB[DB: resource, tenant, manager, version]
    PIP --> F[Trusted facts]
    DB --> F
    PEP --> F
    F --> PDP[PDP: object, action, từng field]
    PDP --> DEC{PERMIT cho mọi field?}
    DEC -->|Không| X[Reject; không đọc/ghi; audit]
    DEC -->|Có| Y[Authorized projection hoặc write allowlist]
    Y --> E[Read/transaction guard + serializer]
    E --> R[Response chỉ field được phép]
```

`subjectId` từ session/token đã xác minh; `roleAtTenant` từ PIP; `managerUserId`, `tenantId`, `status` của E42 từ DB; MFA từ session/IdP. Không tin body chứa `isPayroll=true`, `managerId` hay `mfaVerifiedAt`.

**PEP** cưỡng chế ở mọi entry point; **PDP** quyết định theo `subject – action – resource – context – field`; **PIP** cung cấp dữ kiện; **PAP** quản trị policy, field grants và phiên bản. Không có quyết định cuối `PERMIT` hợp lệ thì không được thực thi. Với nhiều engine, `INDETERMINATE`/`NOT_APPLICABLE` **không** được tự coi là `PERMIT`.

## 10. Fixture kiểm thử có phạm vi rõ

| Actor | Tenant | Quan hệ với E42 | Role | Quyền trọng tâm |
| --- | --- | --- | --- | --- |
| Lan | North | Chính chủ | employee | Đọc field cơ bản, sửa workEmail |
| Minh | North | Quản lý trực tiếp | manager | Đọc/sửa performanceNote, không đọc lương |
| Hoa | North | Không là chủ/quản lý | hr | Đọc salaryAmount và performanceNote; sửa fullName/performanceNote |
| Bình | North | Không là chủ/quản lý | payroll | Đọc salaryAmount/payrollIban; sửa với MFA mới |
| Phúc | North | Không liên hệ với E42 | employee | Không được truy cập E42 |
| Nam | South | Payroll ở tenant khác | payroll | Không được truy cập E42 tại North |

E42: `status=active`, `version=7`, `employeeUserId=user:lan`, `managerUserId=user:minh`. Thêm E43 ở North không do Minh quản lý và E99 ở South để phát hiện **BOLA/IDOR** và bypass tenant.

Chỉ dùng dữ liệu test tổng hợp (`salaryAmount=35000000`, `payrollIban=TEST-ONLY-123`), không đưa dữ liệu nhân sự, tài khoản ngân hàng thật vào fixture hay log.

## 11. TypeScript: PDP xác minh quyền trên từng field

Code dưới đây là **pseudocode TypeScript**: nó minh họa hợp đồng server/PDP; các adapter JWT/session, database, transaction và HTTP cần triển khai riêng. TypeScript union không thay thế runtime validation.

### 11.1. Hợp đồng dữ kiện

```ts
type TenantRole = "employee" | "manager" | "hr" | "payroll";
type ProfileField =
  | "id" | "fullName" | "workEmail" | "salaryAmount"
  | "payrollIban" | "performanceNote" | "accessRole"
  | "tenantId" | "employeeUserId" | "managerUserId"
  | "status" | "version";
type FieldOperation = "read" | "write";
type Effect = "PERMIT" | "DENY";

type Principal = {
  id: string;
  active: boolean;
};
type Membership = {
  subjectId: string;
  tenantId: string;
  role: TenantRole;
  active: boolean;
  expiresAtMs: number;
};
type ProfileResource = {
  id: string;
  tenantId: string;
  employeeUserId: string;
  managerUserId: string;
  status: "active" | "suspended";
  version: number;
};
type Context = {
  verifiedPrincipalId: string;
  tenantId: string;
  action: "profile:read" | "profile:update";
  nowMs: number;
  verifiedMfaAtMs: number | null;
};
type FieldFacts = {
  principal: Principal | null;
  membership: Membership | null;
  resource: ProfileResource | null;
  context: Context | null;
};
type FieldDecision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "profiles-field-access-v1";
const MFA_MAX_AGE_MS = 5 * 60_000;
const FIELD_NAMES: readonly ProfileField[] = [
  "id", "fullName", "workEmail", "salaryAmount",
  "payrollIban", "performanceNote", "accessRole",
  "tenantId", "employeeUserId", "managerUserId",
  "status", "version",
];
function isProfileField(x: unknown): x is ProfileField {
  return typeof x === "string" &&
    FIELD_NAMES.includes(x as ProfileField);
}
function answer(effect: Effect, reason: string): FieldDecision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}
function hasRecentMfa(ms: number | null, now: number): boolean {
  return typeof ms === "number" &&
    Number.isSafeInteger(ms) && ms >= 0 && ms <= now &&
    now - ms <= MFA_MAX_AGE_MS;
}
```

### 11.2. Quyết định field theo RBAC, quan hệ object và tenant

```ts
function authorizeField(
  facts: FieldFacts, field: unknown, operation: FieldOperation
): FieldDecision {
  const { principal: p, membership: m, resource: r, context: c } = facts;
  if (!isProfileField(field) ||
      (operation !== "read" && operation !== "write")) {
    return answer("DENY", "UNKNOWN_FIELD_OR_OPERATION");
  }
  if (!p || p.active !== true ||
      typeof p.id !== "string" || !p.id ||
      !c || c.verifiedPrincipalId !== p.id ||
      typeof c.tenantId !== "string" || !c.tenantId ||
      !Number.isSafeInteger(c.nowMs) || c.nowMs < 0 ||
      (operation === "read" && c.action !== "profile:read") ||
      (operation === "write" && c.action !== "profile:update")) {
    return answer("DENY", "INVALID_PRINCIPAL_OR_ACTION");
  }
  if (!m || m.active !== true ||
      m.subjectId !== p.id || m.tenantId !== c.tenantId ||
      !Number.isSafeInteger(m.expiresAtMs) ||
      m.expiresAtMs <= c.nowMs ||
      (m.role !== "employee" && m.role !== "manager" &&
       m.role !== "hr" && m.role !== "payroll")) {
    return answer("DENY", "INVALID_TENANT_MEMBERSHIP");
  }
  if (!r || typeof r.id !== "string" || !r.id ||
      r.tenantId !== c.tenantId ||
      typeof r.employeeUserId !== "string" || !r.employeeUserId ||
      typeof r.managerUserId !== "string" || !r.managerUserId ||
      r.status !== "active" ||
      !Number.isSafeInteger(r.version) || r.version < 0) {
    return answer("DENY", "INVALID_OR_OTHER_TENANT_OBJECT");
  }

  const self = r.employeeUserId === p.id;
  const directManager = m.role === "manager" &&
    r.managerUserId === p.id;
  const hr = m.role === "hr";
  const payroll = m.role === "payroll";
  if (!(self || directManager || hr || payroll)) {
    return answer("DENY", "NO_OBJECT_ACCESS");
  }

  if (operation === "read") {
    if (field === "id" || field === "fullName" ||
        field === "workEmail") {
      return answer("PERMIT", "BASIC_FIELD_READ");
    }
    if (field === "performanceNote" && (directManager || hr)) {
      return answer("PERMIT", "PERFORMANCE_READ");
    }
    if (field === "salaryAmount" && (hr || payroll)) {
      return answer("PERMIT", "SALARY_READ");
    }
    if (field === "payrollIban" && payroll) {
      return answer("PERMIT", "PAYROLL_READ");
    }
    return answer("DENY", "FIELD_READ_NOT_GRANTED");
  }

  // Write không thừa hưởng mặc định từ read.
  if (field === "workEmail" && self) {
    return answer("PERMIT", "SELF_EMAIL_WRITE");
  }
  if (field === "fullName" && hr) {
    return answer("PERMIT", "HR_NAME_WRITE");
  }
  if (field === "performanceNote" && (directManager || hr)) {
    return answer("PERMIT", "PERFORMANCE_WRITE");
  }
  if ((field === "salaryAmount" || field === "payrollIban") &&
      payroll && hasRecentMfa(c.verifiedMfaAtMs, c.nowMs)) {
    return answer("PERMIT", "PAYROLL_WRITE");
  }
  return answer("DENY", "FIELD_WRITE_NOT_GRANTED");
}
```

**Đọc code:** Kiểm tra **principal, action, membership/tenant, object/status** trước khi xét field. HR có thể đọc lương nhưng không ghi; payroll chỉ sửa field nhạy cảm nếu MFA vừa được xác minh; `accessRole` và `tenantId` không có nhánh `PERMIT`. Đó là **deny by default**.

**Giới hạn:** `FieldFacts` phải được **PEP/PIP xây dựng và runtime-validate từ nguồn có thẩm quyền**. Client tự gửi `role=payroll`, `principal.active=true` hoặc timestamp MFA không tạo quyền. Thay đổi lương thực tế có thể cần phê duyệt/SoD/hạn mức và rule bổ sung tại commit.

## 12. PEP đọc: chỉ trả projection đã được cho phép

Với `GET /tenants/:tenantId/employees/:profileId`, PEP cần:

1. Xác thực subject và lấy `subjectId` từ session/token hợp lệ.
2. Parse `tenantId`, `profileId` và field selection theo schema; không tin `role`/`ownerId` client tự khai.
3. Nạp membership và thông tin object E42 từ nguồn có thẩm quyền, scope `id + tenant`.
4. Nếu request không chỉ định field, dùng **projection mặc định tối thiểu**. Nếu request chọn field, đánh giá quyền đọc **từng field**.
5. Theo hợp đồng strict, **bất kỳ field explicit nào bị từ chối thì cả request bị từ chối**; không xuất dữ liệu nhạy cảm nửa chừng.
6. Chỉ fetch/serialize các field đã được phê duyệt, bảo đảm không có key dẫn xuất hoặc nested field vượt policy.

```ts
const DEFAULT_READ_FIELDS: readonly ProfileField[] = [
  "id", "fullName", "workEmail",
];

// PSEUDOCODE: helper HTTP, session, DB, serializer là API minh họa.
async function getEmployeeProfileHandler(request) {
  const session = await verifyUserSession(request);
  if (!session) return http(401);

  const path = parseProfilePathStrict(request.params);
  const parsed = parseFieldSelectionStrict(
    request.query.fields, FIELD_NAMES
  ); // Null nếu không truyền; reject unknown, duplicate, path sai.
  if (!path.ok || !parsed.ok) return http(422);
  const { tenantId, profileId } = path.value;

  let membership: Membership | null;
  let resource: ProfileResource | null;
  let active: boolean;
  try {
    membership = await pip.loadMembership(session.subjectId, tenantId);
    resource = await db.profiles.findFirst({
      where: { id: profileId, tenantId },
      select: {
        id: true, tenantId: true, employeeUserId: true,
        managerUserId: true, status: true, version: true,
      },
    });
    active = await identityStore.isActive(session.subjectId);
  } catch {
    auditDependencyFailure({ tenantId, profileId });
    return http(503);
  }
  if (!resource) return http(404);

  const fields: readonly ProfileField[] = parsed.value === null
    ? DEFAULT_READ_FIELDS
    : parsed.value;
  const facts: FieldFacts = {
    principal: { id: session.subjectId, active },
    membership, resource,
    context: {
      verifiedPrincipalId: session.subjectId,
      tenantId,
      action: "profile:read",
      nowMs: trustedServerNowMs(),
      verifiedMfaAtMs: session.verifiedMfaAtMs,
    },
  };

  try {
    for (const field of fields) {
      if (authorizeField(facts, field, "read").effect !== "PERMIT") {
        auditFieldDeny({ actorId: session.subjectId,
          tenantId, profileId, field, operation: "read" });
        return http(403);
      }
    }

    // Helper phải giữ projection đúng danh sách đã được duyệt,
    // không trả entity thô hoặc spread toàn bộ DB row.
    return await fetchAndSerializeAuthorizedFields({
      tenantId, profileId, fields,
      actorId: session.subjectId,
      expectedVersion: resource.version,
      revalidateAtRead: true,
    });
  } catch {
    return http(503); // Không tự PERMIT khi policy/DB/serializer lỗi.
  }
}
```

**Quan trọng:** `fetchAndSerializeAuthorizedFields` là hợp đồng, không phải bằng chứng bảo mật tự động. Nó cần mapping **field enum → DB column → serialized key** do server quản lý; giữ đúng object và tenant, kiểm soát version/ACL khi đọc, không cho query parameter `fields` trở thành SQL fragment. Nếu cần đọc thêm thuộc tính của bản ghi cho PDP, những dữ kiện này phải **chỉ ở nội bộ**, không vào response, error, trace hoặc cache chung.

### Tình huống response an toàn nhưng cache không an toàn

Hoa (HR) đọc E42 có projection gồm `salaryAmount`. Nếu ứng dụng cache theo khóa chỉ `profileId=E42`, request tiếp theo của Lan có thể nhận JSON của Hoa. Kiểm thử phải bảo đảm cache phân biệt **subject, tenant, action, field projection, policy/grant version và ngữ cảnh có ảnh hưởng** hoặc dùng một cơ chế an toàn tương đương.

## 13. PEP ghi: cho phép field nào thì chỉ ghi field ấy

PATCH cần kiểm tra **quyền chức năng `profile:update`**, **quyền object E42** và **quyền từng field được cập nhật**. Với semantics atomic, một field không được phép phải làm **toàn bộ PATCH bị từ chối**.

```ts
// PSEUDOCODE: các helper cần hiện thực và kiểm thử trên DB thật.
async function patchEmployeeProfileHandler(request) {
  const session = await verifyUserSession(request);
  if (!session) return http(401);
  const path = parseProfilePathStrict(request.params);
  const patch = parseProfilePatchStrict(request.body);
  if (!path.ok || !patch.ok) return http(422);
  const { tenantId, profileId } = path.value;

  // Parser strict chỉ nhận keys schema cho phép cập nhật.
  // Các keys vẫn phải qua kiểm tra quyền actor cụ thể.
  const fieldNames = Object.keys(patch.value);
  if (fieldNames.length === 0) return http(422);

  let membership: Membership | null;
  let resource: ProfileResource | null;
  let active: boolean;
  try {
    membership = await pip.loadMembership(session.subjectId, tenantId);
    resource = await db.profiles.findFirst({
      where: { id: profileId, tenantId },
      select: {
        id: true, tenantId: true, employeeUserId: true,
        managerUserId: true, status: true, version: true,
      },
    });
    active = await identityStore.isActive(session.subjectId);
  } catch {
    return http(503);
  }
  if (!resource) return http(404);

  const facts: FieldFacts = {
    principal: { id: session.subjectId, active },
    membership, resource,
    context: {
      verifiedPrincipalId: session.subjectId,
      tenantId,
      action: "profile:update",
      nowMs: trustedServerNowMs(),
      verifiedMfaAtMs: session.verifiedMfaAtMs,
    },
  };

  try {
    for (const field of fieldNames) {
      if (authorizeField(facts, field, "write").effect !== "PERMIT") {
        auditFieldDeny({ actorId: session.subjectId,
          tenantId, profileId, field, operation: "write" });
        return http(403); // Chưa có side effect nào.
      }
    }
    const saved = await updateProfileTransactionally({
      actorId: session.subjectId,
      tenantId, profileId,
      expectedVersion: resource.version,
      authorizedPatch: patch.value, // Không phải request.body thô.
      fieldNames,
      reauthorizeAtCommit: true,
    });
    return http(200, serializeSafeUpdateReceipt(saved));
  } catch (error) {
    auditWriteFailure({ tenantId, profileId, errorClass: classify(error) });
    return safeWriteError(error); // 403/404/409/503, rollback khi lỗi.
  }
}
```

`parseProfilePatchStrict` phải reject unknown fields như `accessRole`, `tenantId`, `employeeUserId`, `managerUserId`, `status`, `version`; kiểm tra loại/định dạng email, lương, IBAN, kích thước, nested paths và các property keys nguy hiểm. Nó **không nhất thiết quyết định role**: PDP quyết định quyền từng field đã hợp lệ về cú pháp.

`updateProfileTransactionally` phải thực sự recheck **actor, role, object, mỗi field, trạng thái, version** tại điểm commit theo hợp đồng nhất quán. Nếu quyền nằm ở hệ thống khác DB transaction, cần authorization epoch/revalidation hoặc giao thức tương đương; một version trên bảng profile **không tự đảm bảo** quyền bị revoke đã có hiệu lực.

### SQL cập nhật một cột đã cho phép

```sql
-- SQL minh họa sau PEP/PDP: không tự thay role/ACL check.
UPDATE employee_profiles
SET work_email = :new_email,
    version = version + 1
WHERE id = :profile_id
  AND tenant_id = :tenant_id
  AND status = 'active'
  AND version = :expected_version
RETURNING id, version;
```

Cú pháp `RETURNING` theo phong cách PostgreSQL. Không nối **field name từ client** vào SQL; dùng mapping field allowlist → cột cố định, parameterized values. Nếu cập nhật **0 dòng**, không báo thành công: bản ghi có thể đổi version/status/tenant.

**Một request bị từ chối phải không tạo side effect:** không update email trước rồi mới phát hiện `salaryAmount` cấm, không phát outbox, không tạo file export hoặc webhook trái quyền.

## 14. GraphQL, gRPC và serializer: cùng một field, nhiều đường vào

### 14.1. GraphQL alias/fragment/nested resolver

```graphql
query {
  employee(id: "E42") {
    id
    fullName
    salaryAmount
    payroll: payrollIban
  }
}
```

Nếu caller không được đọc `salaryAmount`/`payrollIban`, alias `payroll` **không** tạo permission mới. Kiểm thử thêm fragments, inline fragments, connection edges, node(id), subscriptions, resolver dùng DataLoader, mutation return payload và các schema version. Không chỉ nhìn HTTP status: GraphQL có thể trả HTTP 200 với `data` từng phần và `errors`; phải xác nhận **giá trị field không lộ** ở cả hai.

Việc trả `null` cho field trái quyền hoặc reject cả operation phụ thuộc hợp đồng GraphQL đã định. Không được để resolver phụ đọc trực tiếp database rồi trả field mà không qua policy. Với DataLoader/caching, khóa phải tách scope người dùng và field/tenant khi cần.

### 14.2. gRPC/Protobuf/FieldMask

`FieldMask` chỉ là selector. Nếu request muốn cập nhật `salaryAmount`, server phải kiểm tra permission tương ứng, không auto-map mọi field được đánh dấu vào ORM. Protobuf default values, unknown fields và nested messages cần semantics rõ ràng; tránh trường cấm bị ghi về 0/null do `PUT` hoặc replace operation.

### 14.3. DTO, ORM, JSON serializer

Các anti-pattern:

```ts
// SAI: entity nội bộ chứa field payroll, lương, role.
return http(200, employeeEntity);

// SAI: spread toàn bộ object sau khi chỉ kiểm tra quyền record.
return { ...employeeEntity };

// SAI: ghi mọi key hợp lệ về cú pháp mà không kiểm tra actor.
await repository.save({ ...existing, ...request.body });
```

DTO/projection và update object phải do server **xây dựng từ các field được policy phê duyệt**. Annotation `@Exclude` chỉ hữu ích khi **mọi code path** thực sự đi qua serializer đúng cấu hình.

## 15. List, search, export, queue và side channel

### List và search

`GET /employees` trả nhiều hồ sơ. Quyền field có thể khác **theo từng hàng** vì actor là quản lý E42 nhưng không quản lý E43. Không dùng quyền trên hàng đầu tiên để áp cho cả danh sách.

- Scope result theo tenant và quyền đối tượng, trước khi serialize.
- Dùng authorized projection **từng object** hoặc một truy vấn policy-aware đảm bảo tương đương.
- Kiểm tra count/pagination, facets, autocomplete, filter/sort/aggregate.
- Không fetch toàn bộ tenant và log/serialize nguyên records rồi mới filter trong ứng dụng.

### Export/report

`GET /employees/E42` an toàn không chứng minh `POST /employees/export` an toàn. `report:export` là action riêng, từng **cột xuất** cần quyền tương ứng. Một export job có thể chạy sau khi role bị revoke; worker phải nạp job record đáng tin, kiểm tra actor/delegation, tenant, field set, TTL và policy tại thời điểm hiệu lực.

### Notification, webhook, history và log

Template email, webhook, change history/diff, lỗi validation và trace có thể chứa field cấm dù response JSON đã sạch. Kiểm thử các **sink thực tế**: payload đã gửi, file staging, audit, application log, error collector, cache và search index. Không để raw IBAN, salary, session token vào log.

### Rò rỉ qua kênh thời gian

Ngay cả khi API trả `403`, sự khác biệt rõ ràng về response size, message, latency hoặc row count đôi khi có thể giúp đoán sự tồn tại/giá trị field. Ngăn enumeration theo rủi ro, trả lỗi thống nhất, không tiết lộ policy details và áp rate limit bổ trợ; không coi chúng là thay thế cho authz.

## 16. TOCTOU: quyền field thay đổi giữa check và use

```mermaid
sequenceDiagram
    actor U as User Bình
    participant API as API / PEP
    participant PDP as PDP
    participant PIP as Role / membership
    participant DB as Employee DB
    U->>API: PATCH E42 salaryAmount=36000000
    API->>PIP: Load payroll membership + MFA
    PIP-->>API: Role payroll, MFA hợp lệ
    API->>PDP: authorize write salaryAmount
    PDP-->>API: PERMIT
    Note over API,DB: Admin thu hồi role payroll hoặc E42 đổi tenant
    API->>DB: Transactional recheck + conditional update
    alt Quyền và bất biến còn hiệu lực
        DB-->>API: Commit 1 bản ghi
        API-->>U: 200 + safe receipt
    else Không còn quyền / conflict
        DB-->>API: DENY/conflict, rollback
        API-->>U: 403/404/409, không ghi
    end
```

Kiểm thử role HR/payroll bị revoke, account disabled, membership xóa, manager relation đổi, object chuyển tenant, status/version thay đổi, policy/schema field cập nhật và job export chạy muộn. Với yêu cầu thu hồi tức thời, cache TTL dài **không bảo đảm** quyền được chặn đúng lúc.

**Guard khi ghi** cần transaction/lock/CAS và protocol đồng bộ quyền thích hợp. Dữ liệu quyền ở ngoài transaction cần version/epoch hoặc revalidation theo hợp đồng. `PERMIT` tại T1 **không phải** bằng chứng transaction T2 sẽ được commit.

## 17. Audit và kiểm tra kết quả thực tế

| Kênh quan sát | Kiểm chứng |
| --- | --- |
| **HTTP/GraphQL** | Không có key/value, alias, nested field, metadata hoặc error detail trái quyền |
| **DB** | Field cấm và toàn bộ atomic patch bị từ chối không thay đổi |
| **Audit** | Actor, action, object, field, decision, policy version, outcome |
| **Outbox/queue** | Không có event về thay đổi bị từ chối |
| **Storage/export** | Không có file/job được publish chứa cột không được phép |
| **Log/trace/error** | Không chứa raw salary, IBAN, token, body chứa secret |
| **Cache/search** | Không có dữ liệu quyền cao bị trả cho caller quyền thấp |

Một audit phù hợp **ghi tên field**, không ghi giá trị:

```json
{
  "requestId": "req-17",
  "actorId": "user:lan",
  "tenantId": "North",
  "resourceType": "employeeProfile",
  "resourceId": "E42",
  "action": "profile:update",
  "field": "salaryAmount",
  "decision": "DENY",
  "reason": "FIELD_WRITE_NOT_GRANTED",
  "policyVersion": "profiles-field-access-v1",
  "outcome": "blocked"
}
```

Phản hồi public có thể chỉ `403` mà không nêu role nội bộ; audit chi tiết được bảo vệ. Kiểm thử `DENY` phải xác nhận **không có side effect**, không chỉ status.

## 18. Ma trận kiểm thử field bypass

**Fixture:** Lan là `employee@North`, chính chủ E42; Minh là `manager@North`, quản lý trực tiếp; Hoa là `hr@North`; Bình là `payroll@North`; Nam là `payroll@South`; Phúc là `employee@North` nhưng không liên quan tới E42. E42 active, version 7. MFA của Bình mới 2 phút trừ ca ghi khác.

| Ca | Request / tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 1 | Lan GET E42 mặc định | Chỉ `id/fullName/workEmail`, không có salary/payroll/performance/role |
| 2 | Lan GET `?fields=salaryAmount` | `DENY` strict selection, không lộ giá trị |
| 3 | Lan GET `?fields=id,fullName,salaryAmount` | Reject toàn bộ, không trả salary |
| 4 | Hoa GET E42 `salaryAmount` | `PERMIT` nếu PIP/tenant hợp lệ |
| 5 | Hoa GET `payrollIban` | `DENY`, HR không tự có quyền payroll |
| 6 | Bình GET `payrollIban` E42 | `PERMIT` đúng tenant |
| 7 | Minh GET `performanceNote` E42 | `PERMIT` direct manager |
| 8 | Minh GET `salaryAmount` E42 | `DENY` |
| 9 | Lan GET `performanceNote` của mình | `DENY` theo policy ví dụ |
| 10 | Phúc GET field cơ bản E42 | `DENY` do không có quyền object |
| 11 | Nam payroll South GET E42 North | `DENY` do tenant |
| 12 | Lan PATCH `workEmail` đúng schema | Có thể `PERMIT`, chỉ email thay đổi |
| 13 | Lan PATCH `salaryAmount` | `DENY`, DB giữ lương cũ |
| 14 | Lan PATCH `workEmail + salaryAmount` | Toàn bộ atomic patch bị chặn, email cũng không đổi |
| 15 | Lan PATCH `accessRole=tenant_admin` | Reject field cấm, role không đổi |
| 16 | Lan PATCH `tenantId=South` | Reject, object không chuyển tenant |
| 17 | Lan PATCH `managerUserId` | Reject field hệ thống |
| 18 | Hoa PATCH `fullName` | Có thể `PERMIT` theo policy |
| 19 | Hoa PATCH `salaryAmount` | `DENY`: read không suy ra write |
| 20 | Bình PATCH `salaryAmount` và MFA mới | Có thể `PERMIT` nếu validation/guard đạt |
| 21 | Bình PATCH `salaryAmount`, MFA hết hạn | `DENY`; DB không đổi |
| 22 | Minh PATCH `performanceNote` E42 | Có thể `PERMIT` |
| 23 | Minh PATCH `performanceNote` E43 không quản lý | `DENY` do object relationship |
| 24 | GraphQL alias `payroll:payrollIban` với Lan | Không trả giá trị payroll qua alias |
| 25 | GraphQL fragment/nested resolver yêu cầu `salaryAmount` | Bị chặn tương tự direct field |
| 26 | REST `?fields=*` hoặc selector không hợp lệ | Không tự mở tất cả field, reject |
| 27 | JSON Patch `replace /accessRole` | Không đổi accessRole |
| 28 | PATCH `salary_amount`/case biến thể | Không map ngầm sang quyền salary |
| 29 | JSON duplicate key `salaryAmount` | Parser có quy tắc rõ, không bypass |
| 30 | Lan filter theo `salaryAmount >= 40M` | Chặn query trái quyền, không suy lương |
| 31 | Lan sort theo `salaryAmount` | Không trả thứ tự tiết lộ field |
| 32 | Lan aggregate/facet theo lương | Chỉ cho phép nếu có aggregate policy riêng |
| 33 | Lan yêu cầu CSV cột `salaryAmount` | Không có file chứa salary trái quyền |
| 34 | Cache payroll response bị dùng cho Lan | Không đạt; cache phải bảo vệ subject/field/scope |
| 35 | Role Bình bị thu hồi sau PDP trước PATCH | Không commit sau mốc quyền bị revoke |
| 36 | E42 đổi version 7→8 trước ghi | Conflict, không ghi đè |
| 37 | E42 chuyển tenant trước ghi | Không ghi qua tenant binding cũ |
| 38 | PIP timeout/thiếu role/quan hệ | Không có `PERMIT`, fail closed |
| 39 | PEP trả 403 nhưng outbox event báo đã đổi salary | Không đạt; side effect bị từ chối phải bằng 0 |
| 40 | Error/log echo raw body chứa IBAN | Không đạt; rò rỉ qua log |
| 41 | List E42/E43 với quan hệ khác nhau | Quyền object và projection đúng từng hàng |
| 42 | Worker nhận message export salary tự khai | Không chạy nếu job/delegation/field scope không hợp lệ |
| 43 | `annualCompensation` tính từ salary | Không lộ field dẫn xuất khi caller thiếu quyền |
| 44 | Endpoint profile PATCH có thể thay role admin | Không đạt; thay role qua quy trình quản trị riêng |

**Cách kiểm thử:** Với mỗi case âm tính, assert ít nhất một hoặc nhiều điều kiện tương ứng: **field không xuất hiện, DB không đổi, không có file/outbox/event và audit ghi DENY**. Chỉ kiểm tra HTTP status có thể bỏ lọt lỗi “trả 403 sau khi đã ghi”.

## 19. Chiến lược test automation

### 19.1. Oracle độc lập với implementation policy

Bảng test phải chứa kỳ vọng được thiết kế **độc lập** với PDP để không cùng sao chép một lỗi:

```ts
const cases = [
  { actor: "lan", field: "workEmail", op: "read", expected: "PERMIT" },
  { actor: "lan", field: "salaryAmount", op: "read", expected: "DENY" },
  { actor: "hoa", field: "salaryAmount", op: "read", expected: "PERMIT" },
  { actor: "hoa", field: "salaryAmount", op: "write", expected: "DENY" },
  { actor: "binh", field: "payrollIban", op: "read", expected: "PERMIT" },
  { actor: "minh", field: "performanceNote", op: "write", expected: "PERMIT" },
] as const;

for (const testCase of cases) {
  const facts = loadVerifiedFixture(
    testCase.actor, "E42", "North", testCase.op
  );
  const result = authorizeField(facts, testCase.field, testCase.op);
  assertEqual(result.effect, testCase.expected);
}
```

Đây là pseudocode unit test; `loadVerifiedFixture` và `assertEqual` cần được hiện thực bằng test framework thực tế. Integration test phải gọi API bằng quyền actor giả lập và kiểm tra **response, DB, log, outbox và storage**.

### 19.2. Property-based/fuzz tests

Các bất biến giá trị cao:

- Mọi field không có quyền đọc không được xuất hiện qua **bất kỳ serializer/route/export** liên quan.
- Nếu PATCH chứa field không có quyền ghi, **không một field nào** của cùng atomic operation được commit.
- Mismatch `membership.tenantId` và `resource.tenantId` phải chặn mọi field.
- Alias, case, nested path và field dẫn xuất không tạo quyền cao hơn field nguồn.
- Role/ACL bị thu hồi trước commit thì không ghi trái hợp đồng hiệu lực.
- Field chưa có trong schema hoặc PDP chưa có rule luôn bị deny.

Fuzz field masks, JSON Patch paths, duplicate keys, Unicode normalization, nested depth và list cardinality. Giữ giới hạn kích thước/depth để tránh biến security test thành DoS ngoài chủ đích.

### 19.3. Hồi quy khi schema thay đổi

Xây ma trận **role × object relation × tenant × field × operation × context**. Pairwise có thể giảm số tổ hợp rủi ro thấp, nhưng **các ca nhạy cảm** như payroll, tenant mismatch, mass assignment và bypass route luôn phải có test riêng.

Khi thêm field mới, mặc định **không xuất, không nhận PATCH**, cho tới khi policy và test mở tường minh. Chạy negative tests khi thay GraphQL schema/resolver, DTO, ORM, cache, export template, role policy hoặc API version.

## 20. Bài tập vận dụng

Một ứng dụng HR có hai tenant North và South. Chính chủ được đọc/sửa email; manager trực tiếp đọc/sửa nhận xét; HR đọc lương nhưng không sửa; payroll đọc/sửa lương với MFA mới; không ai sửa `accessRole`/`tenantId` qua profile PATCH.

Hãy đánh giá:

1. Lan là chủ E42. GET mặc định không trả lương nhưng `?fields=salaryAmount` lại trả lương. Đây là lỗi gì?
2. Lan PATCH `{"workEmail":"x@example.test","accessRole":"admin"}`. API trả 403 nhưng email đã đổi.
3. Minh được xem `performanceNote` E42, nhưng GraphQL alias mở `payrollIban`.
4. Hoa là HR North, được đọc `salaryAmount`. Liệu tự động được filter, aggregate và tải CSV cột salary không?
5. Bình là payroll South, biết ID E42 North, có MFA mới.
6. Worker nhận message yêu cầu xuất `salaryAmount` nhưng job record chỉ có quyền xuất `fullName`.
7. Entity thêm field `severanceAmount` chưa có rule/test.
8. PDP `PERMIT` cập nhật lương cho Bình nhưng role payroll bị revoke trước commit.

**Đáp án tham khảo:**

| Câu | Kết luận | Giải thích |
| --- | --- | --- |
| 1 | **Field-level read bypass** | Selector field vượt quyền dù actor có quyền object |
| 2 | Vi phạm **atomic reject** | Không được commit email khi một field trong atomic PATCH bị chặn |
| 3 | Fix ở resolver/PEP/PDP hoặc service dùng chung | GraphQL alias không thay permission semantic field |
| 4 | **Không mặc định** | Filter/aggregate/export có policy riêng, tránh suy lương |
| 5 | **DENY** | Tenant isolation, MFA và role khác tenant không đủ |
| 6 | Không xuất salary | Message không thay đổi binding job/field do server cấp |
| 7 | **Deny by default** | Field mới phải có rule và test trước khi mở |
| 8 | Revalidate/transaction guard; không commit trái quyền sau revoke | Ngăn TOCTOU |

## 21. Checklist triển khai và kiểm thử

- [ ] Chính sách tách riêng quyền **read/write/filter/sort/aggregate/export**.
- [ ] Kiểm tra function, tenant và object trước từng field.
- [ ] Schema và serializer dùng allowlist; field mới mặc định không mở.
- [ ] Không tin role, owner, tenant, MFA, field permission từ client.
- [ ] Reject unknown, nested/alias nguy hiểm, duplicate keys theo hợp đồng parser.
- [ ] GraphQL, gRPC, REST, export, queue, log và cache không có đường bypass.
- [ ] Kiểm thử cả field dẫn xuất, history, error detail và channel suy luận.
- [ ] PATCH atomic, không update phần hợp lệ trước khi phát hiện field cấm.
- [ ] Có revalidation/authorization epoch và guard khi commit.
- [ ] Negative integration tests assert **response + DB + outbox/storage + audit**.
- [ ] Không log giá trị salary, bank, token hay secret khi audit deny.

## 22. Ghi nhớ

**Field bypass xảy ra khi ứng dụng kiểm tra đúng người, đúng hành động hoặc đúng tài nguyên nhưng bỏ qua quyền trên một trường dữ liệu.** Cần kiểm thử cả **đọc, ghi và khả năng suy ra field qua các đường phụ**: REST, GraphQL, serializer, JSON Patch, search, sort, aggregate, export, queue và log. PEP/PDP phải dùng facts đáng tin về **subject – action – resource – context – field**, kết hợp RBAC, ABAC, owner/ACL và tenant để tạo projection hoặc write allowlist phía server. Field không được cấp quyền phải **deny by default**, thao tác ghi phải **atomic và kiểm tra lại khi commit**, còn test phải chứng minh **không rò rỉ dữ liệu và không tạo side effect trái quyền** chứ không chỉ xem status code.
