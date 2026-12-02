# Write field permission: kiểm soát quyền ghi trên từng trường dữ liệu

Một nhân viên hỗ trợ có quyền gọi API `PATCH /tenants/T1/customers/C42` để sửa tên hiển thị và số điện thoại khách hàng. Nếu API nhận toàn bộ JSON từ client rồi ghi thẳng vào database, nhân viên có thể thêm `creditLimitCents`, `tenantId`, `accountManagerId` hoặc `isAdmin` vào payload để thay đổi dữ liệu ngoài thẩm quyền. Đây là một dạng **lỗi phân quyền ở cấp thuộc tính (property/field-level authorization)**, thường đi kèm **mass assignment**.

**Write field permission** là quyền **thay đổi một trường hoặc nhóm trường xác định của tài nguyên**, trong một operation và ngữ cảnh cụ thể. Kiểm tra `customer:update` chỉ trả lời được *có được yêu cầu sửa tài nguyên không?*; kiểm tra quyền ghi trường còn phải trả lời *được sửa chính xác những trường nào, bằng giá trị nào và ở trạng thái nào?*

Bài này thuộc chương **Field-level** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta sử dụng mô hình **subject – action – resource – context**, kết hợp RBAC, ABAC, quyền đối tượng và tenant, áp dụng kiểm soát tại server, quản lý policy, audit và kiểm thử các đường vượt quyền.

> **Nguyên tắc:** Có quyền xem một trường **không đồng nghĩa** có quyền sửa trường đó; có quyền sửa tài nguyên **không đồng nghĩa** được sửa mọi thuộc tính của tài nguyên. Client chỉ đề nghị thay đổi; server quyết định trường nào được phép và kiểm chứng giá trị trước khi commit.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt authorization **cấp chức năng**, **cấp đối tượng** và **cấp trường**, đặc biệt quyền đọc trường với quyền ghi trường.
2. Xây dựng ma trận quyền `subject/role × action × field × resource/context`, áp dụng **least privilege** và **deny by default**.
3. Thiết kế API PATCH/PUT/JSON Patch không cho client tự cập nhật các trường hệ thống, trường nhạy cảm hoặc quan hệ tenant/owner.
4. Viết mã server kết hợp **allowlist field**, xác thực kiểu dữ liệu, kiểm tra role/tenant/object, MFA và cập nhật có điều kiện.
5. Kiểm toán sự thay đổi giá trị, xử lý thu hồi quyền/TOCTOU và kiểm thử **mass assignment/Broken Object Property Level Authorization**.

## 2. Ba lớp phân quyền liên quan đến một thao tác ghi

Giả sử Lan muốn đổi trường `creditLimitCents` của khách hàng `C42`.

| Lớp | Câu hỏi bắt buộc | Ví dụ kiểm tra |
| --- | --- | --- |
| **Function-level** | Lan có được gọi operation `customer:update`? | Role của Lan có permission cập nhật hồ sơ? |
| **Object-level** | Lan có được sửa khách hàng `C42` cụ thể? | Cùng tenant, khách hàng còn active, có quan hệ quản lý phù hợp? |
| **Field/property-level** | Lan có được sửa `creditLimitCents` thành giá trị mới? | Role được cấp quyền ghi hạn mức, MFA mới, giá trị trong giới hạn? |

Muốn ghi thành công, **cả ba lớp và điều kiện nghiệp vụ** phải đạt. Một API chỉ kiểm tra role `support_agent` rồi gọi `repository.save({ ...customer, ...req.body })` đã bỏ qua lớp thứ ba. Một API kiểm tra trường nhưng quên tenant/ID lại mở đường **IDOR/BOLA**.

### 2.1. Read field permission khác write field permission

| Field | Được đọc? | Được ghi? | Ghi chú |
| --- | --- | --- | --- |
| `displayName` | Nhiều vai trò | Nhân viên hỗ trợ có quyền | Thông tin giao tiếp thông thường |
| `phoneNumber` | Nhân viên được phép xem | Nhân viên hỗ trợ được giao khách hàng | Có thể cần xác minh số điện thoại |
| `billingEmail` | Nhân viên kế toán phù hợp | Billing manager có quyền | Có thể ảnh hưởng nơi nhận hóa đơn |
| `creditLimitCents` | Một số vai trò tài chính | Billing manager có MFA/phê duyệt phù hợp | Ảnh hưởng rủi ro tài chính |
| `tenantId` | Có thể hiển thị mã tenant | **Không ghi qua endpoint này** | Thuộc tính ranh giới bảo mật |
| `accountManagerId` | Có thể xem theo policy | **Không ghi qua endpoint này** | Phải dùng workflow chuyển người phụ trách riêng |
| `roleIds`/`isAdmin` | Có thể hiển thị ở màn hình quản trị | **Không ghi qua endpoint hồ sơ** | Chỉ thay đổi qua API quản lý role đã phân quyền |

Một trường có thể **được đọc nhưng không được ghi** (ví dụ `createdAt`), hoặc **được ghi trong một quy trình nhưng không trả về đầy đủ** (ví dụ cập nhật bí mật mà API chỉ trả trạng thái). Quyền đọc và quyền ghi cần **policy và kết quả kiểm thử riêng**.

### 2.2. Broken Object Property Level Authorization (BOPLA)

Trong nhóm rủi ro API, **Broken Object Property Level Authorization** bao gồm việc server không kiểm soát đúng quyền với từng thuộc tính đối tượng, dẫn đến **ghi trái phép (mass assignment)** hoặc **lộ thuộc tính khi đọc (excessive data exposure)**. Đây không phải lỗi có thể sửa chỉ bằng cách ẩn input nhạy cảm trên UI.

```http
PATCH /tenants/T1/customers/C42 HTTP/1.1
Content-Type: application/json

{
  "displayName": "Khách hàng A",
  "creditLimitCents": 50000000,
  "tenantId": "T2",
  "isAdmin": true
}
```

Nếu client không có quyền ghi các trường nhạy cảm, server phải **từ chối payload trái quyền hoặc loại bỏ theo một hợp đồng tường minh không gây hiểu nhầm**. Với admin/financial API, lựa chọn dễ kiểm chứng là **từ chối toàn bộ request**, trả lỗi thích hợp và bảo đảm **không trường nào đã bị cập nhật**.

## 3. Thiết kế chính sách ghi theo trường

Một quyền ghi có thể diễn tả bằng bộ điều kiện:

```text
canWriteField(subject, operation, resource, field, proposedValue, context)

ALLOW nếu tất cả đều đúng:
  subject được xác thực và còn hiệu lực
  AND subject có quyền operation trong tenant của resource
  AND subject được sửa resource cụ thể
  AND field nằm trong tập có thể ghi của operation này
  AND role/grant được cấp quyền với field đó
  AND trạng thái resource, thuộc tính subject và context cho phép
  AND proposedValue thỏa schema + quy tắc nghiệp vụ

OTHERWISE DENY / không thực thi
```

**Permission theo field không chỉ là tên field.** Cùng `creditLimitCents`, người có `billing_manager` có thể được sửa trong giới hạn cho phép, nhưng người có `support_agent` không được sửa, kể cả có permission chung `customer:update`.

### 3.1. Ma trận quyền ghi mẫu

Giả sử hệ thống có ba role theo tenant: `viewer`, `support_agent`, `billing_manager`.

| Field có thể gửi trong PATCH | `viewer` | `support_agent` | `billing_manager` |
| --- | --- | --- | --- |
| `displayName` | Không | Có, với khách hàng được giao | Không theo policy minh họa |
| `phoneNumber` | Không | Có, với khách hàng được giao | Không theo policy minh họa |
| `billingEmail` | Không | Không | Có, yêu cầu MFA mới |
| `creditLimitCents` | Không | Không | Có, MFA mới và giới hạn giá trị |
| `tenantId`, `accountManagerId`, `roleIds`, `isAdmin` | Không | Không | Không |

Bảng chỉ là **permission nền gắn với trường**. Quyền vẫn phụ thuộc vào tenant, trạng thái khách hàng, hiệu lực membership và policy hiện hành. Trong production, thay `creditLimitCents` có thể yêu cầu **phê duyệt hai người** hoặc một operation riêng như `customer:credit-limit-adjust` thay vì PATCH chung; thiết kế theo mức độ rủi ro nghiệp vụ.

### 3.2. Không mặc định trường mới là trường được sửa

Nếu model thêm `payoutBankAccount`, một lệnh tổng quát `Object.assign(entity, req.body)` sẽ có nguy cơ tự cho user sửa field mới. Với **allowlist tường minh**, trường chưa khai báo mặc định bị từ chối; việc đưa vào danh mục phải có review chính sách, validation và test.

```text
Tập writable fields cho PATCH profile v1:
  {displayName, phoneNumber, billingEmail, creditLimitCents}

Model thêm payoutBankAccount:
  KHÔNG tự xuất hiện trong writable set.
  Cần action, điều kiện field, workflow và kiểm thử riêng.
```

### 3.3. Không suy ra quyền ghi từ role tên `admin`

`tenant_admin` có thể quản lý member nhưng không nhất thiết được đổi hạn mức tín dụng; `platform_admin` có thể vận hành hệ thống nhưng không mặc nhiên có quyền sửa dữ liệu thanh toán riêng tư. Phải **định nghĩa quyền trên trường theo nhiệm vụ**, không dùng điều kiện `isAdmin ? allowAllFields : limitedFields` nếu không có một chính sách bao trùm có kiểm soát.

## 4. Luồng kiểm tra ở server và phạm vi kiểm soát

```mermaid
flowchart TD
    A[Client gửi PATCH với các field] --> B[PEP xác thực subject và action]
    B --> C[Repository tìm resource trong tenant]
    C --> D[PIP lấy membership, ACL, state, MFA]
    D --> E[PDP kiểm tra object + field policy]
    F[PAP: policy và version có hiệu lực] --> E
    E --> G{Tất cả field được phép và value hợp lệ?}
    G -->|Không / lỗi| H[Từ chối, không có partial write]
    G -->|Có| I[Conditional update / transaction]
    I --> J{Trạng thái còn phù hợp khi commit?}
    J -->|Không| K[Conflict, không ghi trái quyền]
    J -->|Có| L[Audit thay đổi và trả view được phép đọc]
```

- **PEP** (Policy Enforcement Point) là API handler, service layer hoặc worker có trách nhiệm **chặn trước khi ghi**.
- **PDP** (Policy Decision Point) đánh giá người dùng có quyền operation, object và từng trường không.
- **PIP** (Policy Information Point) cung cấp role/membership, tenant, trạng thái tài nguyên, MFA và dữ liệu liên quan.
- **PAP** (Policy Administration Point) quản lý, duyệt và phát hành phiên bản chính sách.

Khi PDP/PIP không có đủ thông tin, kết quả không được biến thành `ALLOW`. Mọi endpoint khác có thể sửa cùng trường (REST v1, GraphQL mutation, bulk import, background job, support tooling) cũng phải có lớp kiểm tra tương đương.

### 4.1. Field-level không thay thế kiểm tra object-level

Lan có role `support_agent` ở tenant `T1` và được sửa `phoneNumber` **của khách hàng Lan phụ trách**. Một khách hàng `C43` cũng thuộc `T1` nhưng do Bình phụ trách không được tự trở thành writable chỉ vì cùng tenant. Còn `C99` thuộc `T2` phải bị chặn ở ranh giới tenant, ngay cả khi biết ID và field hợp lệ.

### 4.2. Field-level khác kiểm tra hợp lệ của dữ liệu

**Authorization**: Lan có được sửa `phoneNumber` của `C42` không? **Validation**: số điện thoại mới có đúng định dạng không? **Business rule**: cần xác minh số điện thoại mới bằng OTP trước khi kích hoạt không? Cả ba đều cần được thỏa mãn; JSON schema hợp lệ **không chứng minh** quyền ghi.

### 4.3. Quyền ghi có thể phụ thuộc giá trị cũ và mới

Ví dụ một billing manager chỉ được nâng hạn mức trong ngưỡng 50 triệu đồng, không được sửa hạn mức của khách hàng đã bị khóa, hoặc cần phê duyệt khi tăng trên 20%. Những điều kiện này phải xét `oldValue`, `newValue`, state, hành động, context và các version cần thiết. Một allowlist thuần `creditLimitCents: true` **không đủ** với nghiệp vụ như vậy.

## 5. Thiết kế DTO an toàn và giới hạn trường cho PATCH

Không sử dụng entity database làm request DTO nếu entity có trường hệ thống. Ví dụ **không an toàn**:

```ts
// SAI: body có thể chứa tenantId, accountManagerId hoặc creditLimitCents.
const customer = await customers.findById(req.params.id);
Object.assign(customer, req.body);
await customers.save(customer);

// SAI: client có thể đổi path/body để vượt quyền.
if (req.body.role === "billing_manager") {
  await customers.update(req.params.id, req.body);
}
```

Thay vào đó, tạo **update command riêng** với các key được khai báo, kiểm tra **từng field gửi lên**, rồi dựng câu lệnh ghi từ map server kiểm soát.

### 5.1. Phân biệt absent, null và giá trị rỗng

Với PATCH, field **vắng mặt** nghĩa là không yêu cầu thay đổi; `null` có thể nghĩa là xóa giá trị nếu schema cho phép; `""` là chuỗi rỗng, có thể hợp lệ hoặc không. Không dùng `if (body.field)` để phát hiện field cần cập nhật vì `0`, `false`, `""` có thể là giá trị hợp lệ. Hãy kiểm tra **key có thực sự xuất hiện** và xác minh quyền ngay cả khi value bằng giá trị cũ.

```text
PATCH {}                          -> Không thay đổi; có thể từ chối 400
PATCH {"displayName":"Lan"}        -> Yêu cầu ghi displayName
PATCH {"phoneNumber":null}        -> Yêu cầu xóa số; policy/schema phải cho phép
PATCH {"creditLimitCents":0}      -> Yêu cầu sửa giá trị thành 0, không được bỏ qua
```

### 5.2. Không “im lặng bỏ qua” field trái quyền khi rủi ro cao

Một API có thể chọn **lọc trường không hợp lệ** nếu contract định nghĩa rõ và người dùng hiểu chỉ một phần yêu cầu được thực hiện. Nhưng với cập nhật dữ liệu nhạy cảm, điều đó dễ che giấu nỗ lực leo thang hoặc làm workflow hoạt động ngoài dự kiến. Mô hình ở bài này chọn **atomic reject**: nếu có *bất kỳ field* không được phép, **không ghi field nào**.

## 6. Ví dụ TypeScript: kiểm tra từng trường trước khi ghi

Ví dụ minh họa một API PATCH cho khách hàng trong SaaS đa tenant. `VerifiedActor` và `Customer` chỉ được tạo từ dữ liệu **server đã kiểm chứng**, không từ request body tự khai.

### 6.1. Định nghĩa vai trò, trường và điều kiện

```ts
type Role = "viewer" | "support_agent" | "billing_manager";
type EditableField =
  | "displayName"
  | "phoneNumber"
  | "billingEmail"
  | "creditLimitCents";

type TenantGrant = Readonly<{
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
}>;

type VerifiedActor = Readonly<{
  subjectId: string;
  authenticated: boolean;
  active: boolean;
  grants: readonly TenantGrant[];
  verifiedMfaAtMs: number | null;
}>;

type Customer = Readonly<{
  id: string;
  tenantId: string;
  accountManagerId: string;
  status: "active" | "suspended";
  version: number;
  displayName: string;
  phoneNumber: string;
  billingEmail: string;
  creditLimitCents: number;
}>;

type Decision =
  | { effect: "PERMIT"; changes: Partial<Record<EditableField, string | number>> }
  | { effect: "DENY"; reason: string };

const allowedFields: ReadonlySet<string> = new Set<EditableField>([
  "displayName", "phoneNumber", "billingEmail", "creditLimitCents",
]);

const supportFields: ReadonlySet<string> = new Set<EditableField>([
  "displayName", "phoneNumber",
]);

const billingFields: ReadonlySet<string> = new Set<EditableField>([
  "billingEmail", "creditLimitCents",
]);

function hasFreshMfa(mfaAt: number | null, now: number): boolean {
  return mfaAt !== null && Number.isFinite(mfaAt) &&
    Number.isFinite(now) && mfaAt <= now && now - mfaAt <= 5 * 60_000;
}

function validValue(field: EditableField, value: unknown): boolean {
  switch (field) {
    case "displayName":
      return typeof value === "string" &&
        value.trim().length > 0 && value.length <= 120;
    case "phoneNumber":
      return typeof value === "string" && /^\+[1-9]\d{7,14}$/.test(value);
    case "billingEmail":
      return typeof value === "string" && value.length <= 254 &&
        /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
    case "creditLimitCents":
      return typeof value === "number" && Number.isSafeInteger(value) &&
        value >= 0 && value <= 50_000_000;
  }
}
```

`validValue()` dùng quy tắc minh họa: regex số điện thoại/email không thay thế thư viện xác thực chuyên dụng, và giới hạn 50 triệu *cent* (theo đơn vị tiền tệ hệ thống) chỉ là ví dụ. Production có thể yêu cầu xác minh email/điện thoại, duyệt hạn mức, giới hạn theo tenant và currency cụ thể.

### 6.2. Đánh giá permission cho toàn bộ patch

```ts
function authorizeCustomerPatch(
  actor: VerifiedActor | null,
  resource: Customer,
  patch: unknown,
  nowMs: number,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!actor?.authenticated || !actor.active || !Number.isFinite(nowMs)) {
    return deny("INVALID_ACTOR_OR_TIME");
  }
  if (resource.status !== "active") return deny("CUSTOMER_NOT_ACTIVE");

  // Object phải là JSON record phẳng; không cho array, null hay class object.
  if (patch === null || typeof patch !== "object" || Array.isArray(patch) ||
      Object.getPrototypeOf(patch) !== Object.prototype) {
    return deny("INVALID_PATCH_OBJECT");
  }
  const record = patch as Record<string, unknown>;
  const keys = Object.keys(record);
  if (keys.length === 0 || keys.length > 4) return deny("INVALID_FIELD_COUNT");

  const grants = actor.grants.filter(g =>
    g.active && g.tenantId === resource.tenantId
  );
  if (grants.length === 0) return deny("NO_ACTIVE_TENANT_GRANT");

  const support = grants.some(g => g.roles.includes("support_agent")) &&
    resource.accountManagerId === actor.subjectId;
  const billing = grants.some(g => g.roles.includes("billing_manager")) &&
    hasFreshMfa(actor.verifiedMfaAtMs, nowMs);

  const changes: Partial<Record<EditableField, string | number>> = {};
  for (const key of keys) {
    if (!allowedFields.has(key)) return deny("FIELD_NOT_IN_ALLOWLIST");
    const field = key as EditableField;
    const canWrite = (support && supportFields.has(field)) ||
      (billing && billingFields.has(field));
    if (!canWrite) return deny("FIELD_WRITE_NOT_GRANTED");
    const value = record[key];
    if (!validValue(field, value)) return deny("INVALID_FIELD_VALUE");
    // Chỉ gán sau khi kiểm tra quyền + value. Không dùng ...req.body.
    (changes as Record<string, string | number>)[field] =
      value as string | number;
  }
  return { effect: "PERMIT", changes };
}
```

**Điểm an toàn của ví dụ:**

1. Kiểm tra **actor, tenant và trạng thái resource** trước khi xét trường. Permission của `T1` không áp dụng cho resource `T2`.
2. `support_agent` chỉ sửa trường hỗ trợ khi là `accountManagerId` của khách hàng; `billing_manager` chỉ sửa trường billing khi MFA còn mới.
3. Với người có cả hai role, mỗi nhánh cấp quyền phải thỏa **đầy đủ điều kiện của chính nhánh đó**. Không lấy quyền của role billing để bỏ kiểm tra owner cho trường support.
4. **Tất cả key phải hợp lệ**; `tenantId`, `isAdmin`, nested object, array và field không đăng ký đều không được ghi. Một patch hỗn hợp có một field trái quyền sẽ bị từ chối toàn bộ.
5. TypeScript type **không xác thực dữ liệu runtime**; ở biên HTTP phải áp schema, giới hạn payload, key trùng/đường dẫn lạ và các yêu cầu parse nghiêm ngặt tương ứng.

### 6.3. Thử kết quả theo role và field

```ts
const now = Date.parse("2026-11-28T02:00:00Z");
const actor: VerifiedActor = {
  subjectId: "usr_lan", authenticated: true, active: true,
  verifiedMfaAtMs: null,
  grants: [{ tenantId: "T1", active: true, roles: ["support_agent"] }],
};
const customer: Customer = {
  id: "C42", tenantId: "T1", accountManagerId: "usr_lan",
  status: "active", version: 7,
  displayName: "Khách hàng A", phoneNumber: "+84901234567",
  billingEmail: "billing@example.test", creditLimitCents: 1000000,
};

authorizeCustomerPatch(actor, customer, { displayName: "Tên mới" }, now);
// PERMIT: support được sửa tên khách hàng mình phụ trách.

authorizeCustomerPatch(actor, customer,
  { displayName: "Tên mới", creditLimitCents: 50000000 }, now);
// DENY: field creditLimitCents trái quyền; không ghi cả displayName.

authorizeCustomerPatch(actor, customer, { tenantId: "T2" }, now);
// DENY: FIELD_NOT_IN_ALLOWLIST.

authorizeCustomerPatch(actor, { ...customer, accountManagerId: "usr_binh" },
  { phoneNumber: "+84907654321" }, now);
// DENY: FIELD_WRITE_NOT_GRANTED do không phải người phụ trách.

authorizeCustomerPatch(actor, { ...customer, tenantId: "T2" },
  { displayName: "Tên mới" }, now);
// DENY: NO_ACTIVE_TENANT_GRANT.

const billingActor: VerifiedActor = {
  ...actor, verifiedMfaAtMs: now - 60_000,
  grants: [{ tenantId: "T1", active: true, roles: ["billing_manager"] }],
};
authorizeCustomerPatch(billingActor, customer,
  { billingEmail: "new@example.test", creditLimitCents: 2000000 }, now);
// PERMIT: chỉ trong phạm vi/giới hạn minh họa, MFA mới.
```

Mỗi `PERMIT` ở đây chỉ là **quyết định trước khi ghi**. Dữ liệu thực, phiên membership, hạn mức, workflow tài chính và state có thể thay đổi, nên server cần cơ chế ghi nguyên tử/điều kiện và audit phù hợp trước khi trả thành công.

## 7. Tích hợp PEP với API cập nhật có điều kiện

Endpoint phải xác định **operation** là `customer:update`, lấy resource và membership từ server, gọi policy kiểm tra các field, sau đó tạo bản ghi thay đổi **từ đối tượng đã được authorize**, tuyệt đối không truyền nguyên `req.body` vào ORM.

```ts
// Pseudocode: dependencies identity, customers, audit do ứng dụng cung cấp.
app.patch("/tenants/:tenantId/customers/:id", requireAuthentication,
  async (req, res) => {
    try {
      const actor = await identity.loadVerifiedActor(
        req.auth.subjectId, req.auth.sessionId,
      );
      const customer = await customers.findWithinTenant(
        req.params.tenantId, req.params.id,
      );
      if (!customer) return res.sendStatus(404);

      const expectedVersion = req.body?.expectedVersion;
      if (!Number.isSafeInteger(expectedVersion) || expectedVersion < 0) {
        return res.sendStatus(400);
      }
      // expectedVersion là metadata đồng thời, KHÔNG phải field ghi.
      const { expectedVersion: _v, ...requestedFields } = req.body;
      const decision = authorizeCustomerPatch(
        actor, customer, requestedFields, Date.now(),
      );
      await audit.recordFieldWriteAttempt(req.auth.subjectId, customer.id, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // updateFieldsAtomically CHỈ nhận changes đã được authorize.
      // Bảo đảm tenant, resource state, version, field scope trong DB.
      const outcome = await customers.updateFieldsAtomically({
        tenantId: customer.tenantId,
        customerId: customer.id,
        expectedVersion,
        actorId: actor!.subjectId,
        changes: decision.changes,
      });
      if (!outcome.updated) return res.sendStatus(409);

      await audit.recordFieldWriteCommitted(
        req.auth.subjectId, customer.id, Object.keys(decision.changes),
      );
      return res.status(204).end();
    } catch (error) {
      reportFieldAuthorizationFailure(error);
      return res.sendStatus(503); // Không mặc định cấp phép khi lỗi.
    }
  });
```

**Đây là pseudocode tích hợp, không phải API chạy độc lập.** Ở production, xác minh `req.body` là JSON object phẳng **trước** khi destructure, dùng parser/schema strict, giới hạn payload, ràng buộc loại content và không chấp nhận key bất thường. Phần `updateFieldsAtomically()` phải thực sự kiểm tra **điều kiện nghiệp vụ và quyền bị thu hồi** tại mức nhất quán đã cam kết; một `expectedVersion` của resource không tự phát hiện membership của actor đổi giữa check và commit.

### 7.1. Cập nhật SQL có điều kiện thay vì save mọi field

Ví dụ **riêng cho support agent sửa `displayName`**:

```sql
UPDATE customers
SET display_name = :new_display_name,
    version = version + 1
WHERE id = :customer_id
  AND tenant_id = :resource_tenant_id
  AND account_manager_id = :authenticated_subject_id
  AND status = 'active'
  AND version = :expected_version;
```

Sau lệnh này, kiểm tra số hàng cập nhật: `0` có nghĩa điều kiện không còn đúng hoặc version đã đổi, phải **không báo ghi thành công**. Câu lệnh này bổ sung kiểm soát object/state và concurrency, nhưng **không thay thế** role/membership được xác minh ở server. Nếu yêu cầu thu hồi role tức thời, cần cơ chế transaction/authorization version fence hoặc kiểm tra cùng snapshot nhất quán được thiết kế phù hợp.

### 7.2. Với ORM, chỉ cập nhật map đã được kiểm chứng

Không dùng:

```ts
// SAI: spread body không được kiểm chứng vào entity.
await repo.update({ id: customer.id }, req.body);

// SAI: cho client tự chọn tên cột SQL.
await db.query(`UPDATE customers SET ${req.body.field} = ?`, [req.body.value]);
```

Chỉ cho các key đã được **allowlist + authorized** chuyển sang column mapping do server khai báo. Không nối tên field do client gửi thẳng vào SQL; parameterized query bảo vệ **giá trị**, không tự bảo vệ các định danh cột/tên bảng. Với ORM hỗ trợ update DTO, schema cần tách input, policy, mapper và entity DB.

## 8. PATCH, PUT, JSON Patch và trường lồng nhau

### 8.1. PATCH và PUT không tự quyết định quyền ghi

- `PATCH` thường sửa một phần tài nguyên, nhưng **mọi field gửi lên** vẫn phải được kiểm tra. `PATCH` không có nghĩa “ít rủi ro”.
- `PUT` có thể mang ý nghĩa thay thế toàn bộ representation; nếu serializer dùng giá trị mặc định cho field thiếu, có thể vô tình xóa quyền hoặc đổi trường bảo mật. Hãy dùng DTO công khai phù hợp và giữ trường hệ thống ngoài input.
- Thao tác bulk cần kiểm tra **từng item và từng field**; một role được sửa `displayName` của C42 không được suy ra quyền sửa tất cả khách hàng.

### 8.2. JSON Patch và đường dẫn field

Nếu API nhận JSON Patch (ví dụ `{ "op": "replace", "path": "/creditLimitCents", "value": 2000000 }`), phải kiểm tra cả **operation của patch**, **đường dẫn canonical**, **mục tiêu và giá trị**. Những lệnh `move`, `copy`, `remove`, đường dẫn lồng nhau hay phần tử mảng có thể tạo thay đổi ngoài một trường tưởng như an toàn.

Ví dụ:

```json
[
  { "op": "replace", "path": "/displayName", "value": "Tên mới" },
  { "op": "replace", "path": "/roles/0", "value": "tenant_admin" }
]
```

Chỉ có quyền sửa `/displayName` thì **phải từ chối patch này**; không xử lý lệnh đầu rồi mới phát hiện lệnh sau. Với JSON Pointer, cần decode đúng escape `~0`, `~1`, chuẩn hóa path theo schema và chặn mọi path không nằm trong danh mục, kể cả alias/case/cách biểu diễn khác. Nếu không cần JSON Patch, dùng DTO phẳng với tập field tường minh sẽ dễ kiểm thử hơn.

### 8.3. Nested object và arrays cần permission có granularity rõ

Ví dụ `contact.address.city` có thể sửa được nhưng `contact.address.country` cần kiểm tra khác. Không cho phép sửa cả `contact` chỉ vì một field con được phép. Với `items[2].price`, chỉ kiểm tra tên field `items` là quá rộng; một thay đổi có thể ảnh hưởng đến nhiều phần tử, thứ tự hoặc tổng tiền. Khi nhu cầu nhiều, hãy định nghĩa operation riêng như `invoice:change-line-item-price` có ràng buộc object, giá trị và transaction.

### 8.4. Computed, server-owned và immutable fields

Các field `createdAt`, `approvedBy`, `paidAt`, `tenantId`, `ownerId`, `totalComputed`, `permissions` thường cần được tính từ sự kiện/server hoặc chỉ thay đổi qua workflow chuyên biệt. Việc client gửi giá trị hợp lệ về kiểu **không cấp quyền sửa**. Gắn `readonly` trong TypeScript hoặc `disabled` trong HTML chỉ hỗ trợ lập trình/UX, không phải lớp bảo mật server.

## 9. Chống TOCTOU, cache và thu hồi quyền ghi

Một request có thể được cho phép tại `t1`, nhưng tới `t2` khách hàng đổi người phụ trách, chuyển tenant, bị khóa hoặc role bị thu hồi. **Time-of-check to time-of-use (TOCTOU)** xuất hiện khi thao tác ghi dựa trên quyết định cũ và không kiểm tra các bất biến tại commit.

```text
t1: Lan còn support_agent và quản lý C42 -> field displayName được phép
t2: C42 chuyển sang Bình hoặc Lan bị gỡ role
t3: Một request PATCH còn đang xử lý mới ghi DB

Nếu không có kiểm soát tại commit: request có thể ghi trái quyền.
```

Các biện pháp cần lựa chọn theo mức bảo đảm yêu cầu:

1. **Optimistic concurrency**: `version` hoặc ETag (`If-Match`) để phát hiện tài nguyên đã đổi; tránh ghi đè dữ liệu của người khác.
2. **Conditional update/transaction**: ràng buộc tenant, owner/manager và trạng thái ngay tại DB khi ghi.
3. **Grant/policy epoch**: nếu quyền của actor có thể bị thu hồi trong lúc request, kiểm tra phiên bản quyền đáng tin cậy tại điểm thực thi hoặc đặt kiểm tra và cập nhật trong cơ chế nhất quán thích hợp.
4. **Không tái sử dụng permit lỗi thời**: cached permission phải xét subject, action, tenant, object, field, policy version và context, cùng cơ chế thu hồi phù hợp.
5. **Worker và job nền**: không nhận một cờ `mayWriteAnyField=true` từ queue; worker phải đánh giá lại hoặc dùng ủy quyền có scope, thời hạn và cơ chế revoke được thiết kế.

Nếu policy/PIP không khả dụng và server không xác minh được quyền ghi, phải **fail closed**. Một `PERMIT` trên `displayName` không thể đem tái sử dụng cho `creditLimitCents` hoặc khách hàng khác.

## 10. Audit quyền ghi theo trường

Audit cần chỉ ra **trường được yêu cầu, trường được cho phép, kết quả, nguồn policy và thay đổi thực tế**; tránh chỉ ghi `customer:update=ALLOW` rồi không biết client đã sửa trường nào.

```json
{
  "requestId": "req_6402",
  "subjectId": "usr_lan",
  "tenantId": "T1",
  "action": "customer:update",
  "resourceId": "C42",
  "requestedFields": ["displayName", "creditLimitCents"],
  "allowedFieldPolicy": "customer-write-fields-v4",
  "decision": "DENY",
  "reason": "FIELD_WRITE_NOT_GRANTED",
  "enforcement": "NO_WRITE"
}
```

Không mặc định ghi **giá trị trước/sau** cho mọi trường: số điện thoại, email thanh toán, thông tin ngân hàng, bí mật và dữ liệu cá nhân cần được che/giảm thiểu theo chính sách. Với thay đổi tài chính cần truy vết, có thể ghi định danh sự kiện, giá trị được bảo vệ theo quyền, hash/chênh lệch có kiểm soát hoặc tham chiếu audit bền vững.

Nếu audit **bắt buộc** phải ghi thành công cùng thay đổi, cần transaction/outbox hoặc thiết kế bảo đảm tương đương. Không để database đã commit rồi trả `403`/`503` và tuyên bố request bị chặn. Nên có các metric: lần thử ghi field trái quyền, field mới chưa allowlist, truy cập xuyên tenant, policy mismatch, grant stale, số lần update 0 row do conflict và độ trễ thu hồi.

## 11. Ma trận kiểm thử write field permission

Kết hợp unit test policy với integration test thực tế đi qua API, ORM, database, các đường GraphQL/bulk/worker và audit. Ngoài status code, phải kiểm tra **dữ liệu database trước/sau**.

| Ca kiểm thử | Đầu vào/tình huống | Kết quả cần có |
| --- | --- | --- |
| Support sửa tên đúng quyền | Support T1, quản lý C42, patch `displayName` | **PERMIT**, chỉ tên thay đổi |
| Support sửa số điện thoại | Đúng quyền, số hợp lệ | **PERMIT** trong phạm vi hỗ trợ |
| Support sửa hạn mức | Thêm `creditLimitCents` vào payload | **DENY**, DB không đổi |
| Support gửi patch trộn | `displayName` hợp lệ + `creditLimitCents` trái quyền | **DENY toàn bộ**, tên không đổi |
| Support khác owner | Support T1 nhưng C42 giao người khác | **DENY** |
| Cross-tenant | Support T1 sửa khách hàng T2 | **DENY** |
| Viewer gửi PATCH | Có quyền read, không có write field | **DENY** |
| Billing manager sửa email | Đúng tenant, MFA mới, email hợp lệ | **PERMIT** |
| Billing thiếu MFA | Ghi `billingEmail` hoặc `creditLimitCents` | **DENY** |
| Billing MFA quá hạn | `verifiedMfaAtMs` quá ngưỡng | **DENY**, không ghi |
| Billing thay tên | Chỉ có billing role, patch `displayName` | **DENY** theo policy mẫu |
| Actor có hai role | Cả support và billing, đúng owner, MFA mới | Chỉ ghi field mỗi nhánh thật sự cho phép |
| Actor đã bị thu hồi role | Session còn hạn nhưng membership inactive | **DENY** theo chính sách thu hồi |
| Khách hàng suspended | Role/field đúng nhưng resource bị khóa | **DENY** |
| Đổi tenantId | Payload có `tenantId` | **DENY**, không di chuyển bản ghi |
| Đổi accountManagerId | Payload có `accountManagerId` | **DENY**, cần workflow khác |
| Tự nâng quyền | Payload có `roleIds`/`isAdmin` | **DENY**, không phát sinh grant |
| Unknown field | Model mới thêm `payoutBankAccount` | **DENY** cho tới khi review policy |
| Patch rỗng | `{}` | Từ chối như contract đã định; không ghi |
| Field null/trái kiểu | `phoneNumber: null`, `creditLimitCents: "500"` | **DENY** nếu schema không hỗ trợ |
| Số tiền âm/quá lớn | `creditLimitCents: -1` hoặc vượt ngưỡng | **DENY** |
| Field giá trị bằng hiện tại | Support không có quyền gửi `billingEmail` dù value không đổi | **DENY** (no-op không bỏ qua auth) |
| JSON Patch path lạ | `/roles/0`, `/tenantId`, nested alias | **DENY**, không chạy từng op một cách dở dang |
| PUT thay thế toàn bộ | Body bỏ field hệ thống, serializer mặc định giá trị mới | Không thay đổi field ngoài quyền |
| Bulk nhiều ID | Một item khác tenant/manager | Không ghi item trái quyền; contract atomic/partial rõ |
| TOCTOU đổi owner | Owner đổi sau kiểm tra, trước commit | Conditional update/transaction chặn |
| TOCTOU đổi role | Role bị thu hồi trước commit | Áp consistency/revocation contract, không ghi trái quyền |
| Cache permit cho field khác | Cache `displayName` được dùng cho `creditLimitCents` | Phải bị chặn, không dùng chung scope |
| PIP/PDP lỗi | Không biết membership, owner, policy | **Fail closed**, không ghi |
| API đọc lộ field nhạy cảm | PATCH trả toàn bộ entity từ DB | Response phải qua read-field policy/serializer |
| Route cũ/GraphQL bypass | Endpoint khác cập nhật thẳng ORM | Integration test phát hiện đường bỏ PEP |
| Audit bắt buộc lỗi | Không thể ghi bằng chứng thay đổi | Không commit hoặc dùng cơ chế bền vững đã thiết kế |

**Quan trọng:** Không chỉ assert HTTP `403`. Một API có thể cập nhật `creditLimitCents` rồi mới trả lỗi, và đó vẫn là lỗ hổng. Test phải xác minh **không field trái quyền nào đổi**, các trường liên quan giữ nguyên và sự kiện audit không tuyên bố thất bại sai với trạng thái DB.

### Bài tập tình huống

Lan là `support_agent` tại `T1` và được giao khách hàng `C42`. Bình là `billing_manager` tại `T1`, vừa làm MFA 2 phút trước. `C42` đang `active`. Chỉ support được sửa `displayName`/`phoneNumber` với khách hàng mình phụ trách; chỉ billing được sửa `billingEmail`/`creditLimitCents` với MFA mới. Không ai được sửa `tenantId`/`accountManagerId` trong endpoint chung.

**Câu hỏi:** Điều gì xảy ra khi (1) Lan gửi `{displayName: "Tên mới"}`, (2) Lan gửi `{displayName: "Tên mới", creditLimitCents: 10000000}`, (3) Bình sửa `creditLimitCents`, (4) Bình gửi thêm `tenantId: "T2"`, (5) admin chuyển C42 sang người phụ trách khác giữa lúc request của Lan đang chờ commit?

**Đáp án:** (1) Có thể **PERMIT** nếu đủ điều kiện và dữ liệu hợp lệ. (2) **DENY toàn bộ** vì một field trái quyền; không cập nhật cả tên. (3) Có thể **PERMIT** nếu giá trị trong hạn mức và các điều kiện tài chính khác đạt. (4) **DENY toàn bộ** vì `tenantId` không có trong writable set. (5) Cần **conditional update/transaction hoặc tái kiểm tra** để không ghi theo quyền owner/manager đã lỗi thời; nếu bất biến không còn đúng thì không commit.

## 12. Ghi nhớ

- **Write field permission** kiểm soát **thuộc tính nào** được sửa, **bởi ai**, **trên đối tượng nào**, **với giá trị/ngữ cảnh nào**; permission chung `resource:update` chưa đủ.
- **Function-level, object-level và field-level phải cùng đạt**. Quyền đọc field không suy ra quyền ghi; role admin không đồng nghĩa được sửa mọi field.
- **Deny by default cho field mới và field hệ thống**; dùng DTO/allowlist/schema strict, không truyền trực tiếp `req.body` cho ORM hoặc cập nhật dynamic column từ client.
- **Kiểm tra toàn bộ patch trước khi ghi**; xử lý null/absent, JSON Patch, nested object, array và bulk theo hợp đồng rõ, không để partial write ngoài ý muốn.
- **RBAC + ABAC theo tenant/owner/status/MFA** cùng kiểm tra giá trị và optimistic concurrency giúp ngăn mass assignment, BOPLA, IDOR/BOLA và TOCTOU.
- **PEP ở server, audit và test dữ liệu thực tế** là bắt buộc; khi không xác minh được quyền, policy hoặc thuộc tính cần thiết thì **fail closed**.
