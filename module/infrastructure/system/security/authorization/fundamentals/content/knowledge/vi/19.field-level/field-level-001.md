# Field-level authorization: phân quyền đến từng trường dữ liệu

Một ứng dụng nhân sự có API `GET /tenants/A/employees/E-17`. Người quản lý được phép xem hồ sơ nhân viên E-17 để phân công công việc. Tuy nhiên, cùng một bản ghi chứa `displayName`, `workEmail`, `salaryMinor`, `bankAccountLast4` và `managerNotes`. Nếu API chỉ kiểm tra “người này có quyền `employee.read` trên E-17” rồi trả **nguyên bản ghi**, người quản lý có thể xem cả lương và thông tin tài khoản vốn chỉ dành cho bộ phận payroll.

Một lỗi ngược lại xuất hiện ở API cập nhật: người dùng được sửa ghi chú nhưng gửi thêm `salaryMinor`, `tenantId` hoặc `role` trong JSON. Nếu server dùng `Object.assign(employee, request.body)` hoặc một ORM update trực tiếp với body, quyền sửa một trường có thể biến thành quyền sửa cả bản ghi.

**Field-level authorization** là cơ chế quyết định **ai được đọc, ghi, tìm kiếm, lọc, xuất hoặc sử dụng từng trường cụ thể của một tài nguyên**, trong ngữ cảnh subject, action, resource và các điều kiện chính sách. Kiểm soát này là lớp bổ sung cho **object-level authorization** và **tenant isolation**, không phải một cơ chế thay thế chúng.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, mục tiêu là nắm vững quyền theo chủ thể–hành động–tài nguyên–ngữ cảnh, kết hợp RBAC/ABAC và thực thi trên server; bài này đi sâu đến đơn vị dữ liệu nhỏ hơn một resource: **field**.

## 1. Field-level authorization là gì?

Giả sử hệ thống lưu một nhân viên:

```json
{
  "id": "E-17",
  "tenantId": "tenant-A",
  "teamId": "finance",
  "displayName": "Lan",
  "workEmail": "lan@example.test",
  "salaryMinor": 58000000,
  "bankAccountLast4": "1234",
  "managerNotes": "Đang được phân công dự án P-10",
  "status": "active",
  "version": 8
}
```

`salaryMinor` ở đây là ví dụ **số tiền theo đơn vị nhỏ nhất của đồng tiền**; tên field chỉ minh họa kỹ thuật, không phải hợp đồng tính lương thực tế. Dù user có quyền mở hồ sơ E-17, các trường vẫn có thể tuân theo chính sách khác nhau:

| Field | Người xem thông thường | Manager đúng phạm vi | Payroll đúng phạm vi | Quyền ghi minh họa |
| --- | --- | --- | --- | --- |
| `id` | Được đọc khi có quyền trên hồ sơ | Được đọc | Được đọc | Không sửa qua API chung |
| `displayName` | Được đọc | Được đọc | Được đọc | Luồng cập nhật danh tính riêng |
| `workEmail` | Được đọc | Được đọc | Được đọc | Luồng cập nhật danh tính riêng |
| `managerNotes` | Không | Được đọc | Không mặc định được đọc | Manager được sửa nếu hồ sơ còn hoạt động |
| `salaryMinor` | Không | Không | Được đọc | Payroll được sửa nếu đủ điều kiện |
| `bankAccountLast4` | Không | Không | Được đọc | Chỉ cập nhật từ luồng tài khoản có kiểm soát |
| `tenantId`, `teamId`, `status`, `version` | Không tự động trả | Dùng nội bộ khi kiểm tra | Dùng nội bộ khi kiểm tra | Không được tự sửa bằng PATCH chung |

Đây là **chính sách ví dụ**, không phải danh mục quyền nhân sự chuẩn cho mọi tổ chức. Thực tế, thông tin ngân hàng hoặc tài chính có thể còn đòi hỏi mức kiểm soát chặt hơn.

### Ba lớp quyết định phải cùng đúng

1. **Record-level / object-level:** Subject có quyền `employee.read` hoặc `employee.update` trên **E-17 cụ thể**, trong đúng tenant và phạm vi được giao?
2. **Field-level:** Với action đó, subject có quyền đối với `salaryMinor`, `managerNotes` hoặc field khác của E-17 không?
3. **Contextual / ABAC:** Resource còn hoạt động, dữ liệu có độ nhạy cảm phù hợp, có yêu cầu MFA hoặc quy trình phê duyệt riêng, và nghĩa vụ masking/audit có đáp ứng không?

Có quyền truy cập **bản ghi** không tự động cho quyền truy cập **mọi trường**. Có quyền đọc một trường cũng không tự động cho quyền ghi trường đó.

## 2. Những loại quyền ở cấp field

Field-level authorization thường được nghĩ tới như “ẩn trường nhạy cảm”, nhưng phạm vi thực sự rộng hơn.

| Hành động | Ví dụ | Rủi ro nếu bỏ kiểm soát |
| --- | --- | --- |
| **Read / reveal** | Trả `salaryMinor` trong JSON | Lộ giá trị bí mật |
| **Update / write** | Sửa `salaryMinor`, `managerNotes` | Tăng quyền hoặc thay đổi dữ liệu trái phép |
| **Create / initialize** | Client gửi `ownerId` khi tạo nhân viên | Giả mạo chủ sở hữu/tenant ngay từ đầu |
| **Filter** | `GET /employees?salaryMin=...` | Suy ra lương dù response không chứa field |
| **Sort** | `ORDER BY salaryMinor` | Suy đoán thứ tự giá trị nhạy cảm |
| **Search** | Tìm nội dung trong `managerNotes` | Lộ tồn tại, từ khóa hoặc snippet |
| **Aggregate** | Trả `AVG(salaryMinor)` hoặc `COUNT` có điều kiện | Rò rỉ thông tin qua kết quả suy luận |
| **Export / download** | Xuất CSV/PDF chứa field bị ẩn trên UI | Bỏ qua chính sách field trong một đường khác |
| **Audit / logging** | Ghi toàn bộ body vào log | Tạo bản sao dữ liệu nhạy cảm trong log |
| **Share / delegate** | Cấp quyền cho người khác xem field | Mở rộng phạm vi nhận dữ liệu ngoài ý định |

Một permission tổng quát như `employee.read` cần được **cụ thể hóa theo field** trong chính sách. Tùy sản phẩm, có thể có action như `employee.salary.read` và `employee.salary.update`; hoặc giữ action `employee.read` rồi thêm tham số `field=salaryMinor` vào quyết định. Cả hai đều hợp lệ nếu semantics được định nghĩa và thực thi nhất quán.

### Field path và dữ liệu lồng nhau

Field có thể là đường dẫn trong cấu trúc JSON:

```text
employee.address.city
employee.emergencyContact.phone
employee.compensation.baseSalary
employee.compensation.bonus
employee.documents[*].classification
```

Không được chỉ kiểm tra trường top-level `compensation` rồi cho phép đọc/sửa mọi key bên trong nếu các trường con có mức nhạy cảm khác nhau. Với array, cần kết hợp **quyền của từng phần tử** và **quyền của từng field trong phần tử**.

## 3. Phân biệt field visibility, masking và authorization

Các kỹ thuật liên quan nhưng giải quyết vấn đề khác nhau:

| Kỹ thuật | Ví dụ | Vai trò |
| --- | --- | --- |
| **Authorization** | Manager không được đọc `salaryMinor` | Quyết định **có quyền** trên field hay không |
| **Projection / omit** | Response không chứa key `salaryMinor` | Thực thi quyết định không phát field |
| **Masking / redaction** | `bankAccount=****1234` | Chỉ phát phần thông tin được chính sách cho phép |
| **Encryption** | Lưu số tài khoản dưới dạng mã hóa | Bảo vệ dữ liệu khi lưu/truyền; **không tự quyết định quyền xem** |
| **Tokenization** | Thay giá trị nhạy cảm bằng token tham chiếu | Giảm mức dữ liệu gốc được lưu/truyền ở từng dịch vụ |
| **Frontend hiding** | UI không render lương | Chỉ là trải nghiệm; **không ngăn client đọc response** |

Ví dụ response đúng cho manager:

```json
{
  "id": "E-17",
  "displayName": "Lan",
  "workEmail": "lan@example.test",
  "managerNotes": "Đang được phân công dự án P-10"
}
```

Response **sai** là trả toàn bộ JSON rồi dùng CSS hoặc JavaScript ẩn `salaryMinor`. Dữ liệu đã đến trình duyệt, có thể xem trong tab Network, extension hoặc script khác.

### Omit, null hay masked?

Một field bị từ chối có thể được xử lý bằng nhiều cách, tùy hợp đồng API:

- **Omit:** không trả key; thích hợp khi không muốn tiết lộ giá trị hoặc sự tồn tại của field.
- **Masked:** trả dạng đã giảm nhạy cảm, ví dụ bốn số cuối, **chỉ khi policy cho phép** xem biểu diễn đó.
- **`null`:** có thể nghĩa là “không có giá trị” hoặc “không được phép xem”; cần tránh gây nhầm lẫn hoặc tiết lộ trạng thái nội bộ.
- **Error:** khi client yêu cầu rõ một field ngoài quyền, có thể trả `403` hay lỗi field có kiểm soát thay vì im lặng trả dữ liệu thiếu.

Nên có quy ước khác nhau cho **default projection** và **yêu cầu liệt kê field cụ thể**. Chẳng hạn, GET mặc định chỉ trả các trường cho phép, còn query `?fields=id,salaryMinor` nếu người gọi thiếu quyền salary thì trả lỗi, **không âm thầm cho một phần có thể bị hiểu sai**.

Không tự động trả `null` cho field bị chặn nếu `null` vốn có ý nghĩa nghiệp vụ “chưa được nhập”, và cũng không dùng masked value làm bằng chứng user có quyền đọc toàn bộ giá trị.

## 4. RBAC, ABAC và object-level kết hợp ở cấp field

Một policy field-level có thể phát biểu:

```text
ALLOW subject đọc employee.salaryMinor khi:
  subject đã xác thực và membership còn active
  AND subject.tenantId == employee.tenantId
  AND subject có quyền employee.read trên E-17
  AND subject thuộc phạm vi hồ sơ được giao
  AND role == payroll
  AND field == salaryMinor
  AND context/obligation cần thiết được đáp ứng

Ngược lại: không phát salaryMinor.
```

Ví dụ phân biệt:

| Subject | Resource | Action/field | Kết quả |
| --- | --- | --- | --- |
| Viewer thuộc team Finance/A | E-17 thuộc Finance/A | `employee.read / displayName` | ALLOW |
| Viewer thuộc Finance/A | E-17 | `employee.read / salaryMinor` | DENY field |
| Manager thuộc Finance/A | E-17 | `employee.read / managerNotes` | ALLOW |
| Manager thuộc Finance/A | E-17 | `employee.update / salaryMinor` | DENY field |
| Payroll được giao E-17/A | E-17 | `employee.read / salaryMinor` | ALLOW |
| Payroll được giao E-17/A | E-17 | `employee.update / managerNotes` | DENY field |
| Payroll tenant B | E-17/A | `employee.read / salaryMinor` | DENY cả record |
| Manager A | E-99 ngoài scope | `employee.read / displayName` | DENY cả record |

**Quyền field không bỏ qua ranh giới record.** Ngay cả khi role payroll có quyền đọc `salaryMinor`, vẫn phải kiểm tra E-17 thuộc đúng tenant và phạm vi payroll đó quản lý.

Trong một số mô hình, quyền field có thể được cấp trực tiếp theo đối tượng (ví dụ chỉ kiểm toán viên được xem `taxId` của E-17 trong một khoảng thời gian). Khi đó quyền phải gắn với **đúng subject, field, action, resource, tenant và thời hạn**, không biến thành quyền trên mọi bản ghi.

### Quyết định theo ngữ cảnh

ABAC có thể giới hạn field theo:

- Độ nhạy cảm hoặc nhãn `field.classification`;
- Trạng thái hồ sơ `employee.status`;
- Bộ phận, nhóm, quan hệ ownership hoặc assignment;
- Action `read`, `update`, `export`;
- MFA/step-up, purpose đã được phê duyệt, thời hạn grant;
- Kênh xuất dữ liệu và nghĩa vụ watermark/audit;
- Vai trò của field trong quy trình nghiệp vụ.

Chú ý: **độ nhạy cảm chỉ là một điều kiện**. Clearance cao không tự tạo quyền đọc mọi field. Role, tenant, scope và action vẫn phải được cho phép.

## 5. Mô hình điểm ra quyết định và điểm thực thi

**Policy Decision Point (PDP)** quyết định subject được làm action gì với resource/field. **Policy Enforcement Point (PEP)** ở server bắt buộc áp quyết định trước khi serialize response hoặc commit thay đổi.

```mermaid
flowchart TD
    A["Request: GET employee E-17, fields=id,salaryMinor"] --> B["Xác thực user và tenant"]
    B --> C["Nạp resource và membership từ nguồn tin cậy"]
    C --> D{"ALLOW employee.read trên E-17?"}
    D -- "Không" --> X["Không phát record"]
    D -- "Có" --> E["Xác minh field request / default projection"]
    E --> F{"ALLOW từng requested field?"}
    F -- "Không" --> Y["Omit / lỗi theo contract; không lộ field"]
    F -- "Có" --> G["Projection chỉ với field được cho phép"]
    G --> H["Kiểm tra masking/audit và nghĩa vụ bắt buộc"]
    H --> I{"PEP có hoàn tất nghĩa vụ?"}
    I -- "Không" --> X
    I -- "Có" --> J["Phát response an toàn"]
```

Đối với PATCH, luồng tương tự nhưng sau đánh giá field sẽ **validate dữ liệu, tạo patch allowlist và ghi bằng transaction/điều kiện version**. Không cập nhật trước rồi mới gọi PDP.

Một API có thể tải toàn bộ object để đánh giá policy, nhưng không được log hoặc serialize vô tình các trường nhạy cảm. Khi khả thi, database nên **chỉ chọn những cột thực sự cần** cho kiểm tra quyền và response, tránh copy dư thừa qua nhiều service.

## 6. Ví dụ TypeScript: policy đọc và ghi từng field

Chính sách minh họa cho hồ sơ nhân viên nhiều tenant:

- `viewer` được đọc `id`, `displayName`, `workEmail`.
- `manager` được đọc ba field trên cùng `managerNotes`, và chỉ được cập nhật `managerNotes`.
- `payroll` được đọc ba field cơ bản, `salaryMinor` và `bankAccountLast4`; chỉ được cập nhật `salaryMinor` qua API này.
- Mọi role phải có quyền record tương ứng, membership còn hiệu lực, cùng tenant và đúng scope team hoặc grant đối tượng.
- Update chỉ được thực hiện trên hồ sơ `active`.
- `tenantId`, `teamId`, `id`, `status` và `version` không phải field được ghi qua endpoint PATCH chung.
- Quyền của field **đọc** và **ghi** được định nghĩa riêng.

### 6.1. Khai báo kiểu và ma trận quyền

```ts
type Role = "viewer" | "manager" | "payroll";
type EmployeeAction = "employee.read" | "employee.update";

type ReadField =
  | "id"
  | "displayName"
  | "workEmail"
  | "managerNotes"
  | "salaryMinor"
  | "bankAccountLast4";

type WriteField = "managerNotes" | "salaryMinor";

type Subject = {
  userId: string;
  tenantId: string;
  teamIds: readonly string[];
  role: Role;
  active: boolean;
};

type Employee = {
  id: string;
  tenantId: string;
  teamId: string;
  displayName: string;
  workEmail: string;
  managerNotes: string;
  salaryMinor: number;
  bankAccountLast4: string;
  status: "active" | "terminated";
  version: number;
};

type VerifiedObjectGrant = {
  granteeUserId: string;
  tenantId: string;
  resourceId: string;
  actions: ReadonlySet<EmployeeAction>;
};

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

const ACTIONS_BY_ROLE: Record<Role, ReadonlySet<EmployeeAction>> = {
  viewer: new Set(["employee.read"]),
  manager: new Set(["employee.read", "employee.update"]),
  payroll: new Set(["employee.read", "employee.update"]),
};

const READ_FIELDS_BY_ROLE: Record<Role, ReadonlySet<ReadField>> = {
  viewer: new Set(["id", "displayName", "workEmail"]),
  manager: new Set([
    "id", "displayName", "workEmail", "managerNotes",
  ]),
  payroll: new Set([
    "id", "displayName", "workEmail",
    "salaryMinor", "bankAccountLast4",
  ]),
};

const WRITE_FIELDS_BY_ROLE: Record<Role, ReadonlySet<WriteField>> = {
  viewer: new Set(),
  manager: new Set(["managerNotes"]),
  payroll: new Set(["salaryMinor"]),
};

const ALL_READ_FIELDS: ReadonlySet<string> = new Set([
  "id", "displayName", "workEmail",
  "managerNotes", "salaryMinor", "bankAccountLast4",
]);

const ALL_WRITE_FIELDS: ReadonlySet<string> = new Set([
  "managerNotes", "salaryMinor",
]);

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}
```

Đây là **schema và policy riêng của ví dụ**, không phải chuẩn RBAC/ABAC phải sao chép nguyên cho mọi dịch vụ. Bộ mã không tự cung cấp quyền theo object: `VerifiedObjectGrant` phải được load và xác minh từ server cho đúng actor/resource/tenant.

### 6.2. Kiểm tra quyền record trước

```ts
function authorizeEmployeeRecord(input: {
  subject: Subject | null;
  employee: Employee | null;
  action: EmployeeAction;
  grant: VerifiedObjectGrant | null;
}): Decision {
  const { subject, employee, action, grant } = input;

  if (!subject || !subject.active || !employee) {
    return deny("SUBJECT_OR_RESOURCE_INVALID");
  }
  if (subject.tenantId !== employee.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (ACTIONS_BY_ROLE[subject.role]?.has(action) !== true) {
    return deny("ACTION_NOT_GRANTED");
  }

  // Đúng team hoặc có grant đúng action trên đúng đối tượng.
  const inTeam = subject.teamIds.includes(employee.teamId);
  const grantMatches =
    grant?.granteeUserId === subject.userId &&
    grant.tenantId === employee.tenantId &&
    grant.resourceId === employee.id &&
    grant.actions.has(action) === true;

  if (!inTeam && !grantMatches) {
    return deny("OBJECT_ACCESS_DENIED");
  }
  if (action === "employee.update" && employee.status !== "active") {
    return deny("EMPLOYEE_NOT_EDITABLE");
  }

  return { effect: "ALLOW" };
}
```

Một user payroll có thể được quản lý trong cùng tenant nhưng không nằm ở team Finance; trường hợp đó cần **grant hoặc policy phạm vi khác được xác minh**, không chỉ dựa vào role. Quan hệ đúng team trong ví dụ là một cách giới hạn object, không phải quy tắc nhân sự phổ quát.

### 6.3. Quyết định riêng cho field và action

```ts
function authorizeEmployeeField(input: {
  subject: Subject;
  employee: Employee;
  action: EmployeeAction;
  field: string;
  grant: VerifiedObjectGrant | null;
}): Decision {
  const { subject, employee, action, field, grant } = input;

  const recordDecision = authorizeEmployeeRecord({
    subject,
    employee,
    action,
    grant,
  });
  if (recordDecision.effect !== "ALLOW") return recordDecision;

  if (action === "employee.read") {
    if (!ALL_READ_FIELDS.has(field)) {
      return deny("UNKNOWN_READ_FIELD");
    }
    if (READ_FIELDS_BY_ROLE[subject.role]?.has(field as ReadField) !== true) {
      return deny("READ_FIELD_NOT_GRANTED");
    }
    return { effect: "ALLOW" };
  }

  if (action === "employee.update") {
    if (!ALL_WRITE_FIELDS.has(field)) {
      return deny("FIELD_NOT_WRITABLE_VIA_THIS_ACTION");
    }
    if (WRITE_FIELDS_BY_ROLE[subject.role]?.has(field as WriteField) !== true) {
      return deny("WRITE_FIELD_NOT_GRANTED");
    }
    return { effect: "ALLOW" };
  }

  return deny("UNKNOWN_ACTION");
}
```

Đọc code theo hai bước: `authorizeEmployeeRecord` bảo vệ **đối tượng cụ thể**, `authorizeEmployeeField` bảo vệ **field cụ thể với action cụ thể**. Trường chưa đăng ký hoặc role thiếu quyền được Deny mặc định.

Trong sản phẩm thật, policy cấp field có thể còn xét `field.classification`, `purpose`, MFA, trạng thái phê duyệt hoặc quyền thuộc tính của từng thành viên. Ví dụ cố ý giới hạn để tập trung vào nguyên tắc.

### 6.4. Endpoint đọc: projection an toàn, không serialize object gốc

```ts
const DEFAULT_FIELDS: readonly ReadField[] = [
  "id", "displayName", "workEmail",
];

function parseRequestedReadFields(raw: unknown): ReadField[] | null {
  if (raw === undefined) return [...DEFAULT_FIELDS];
  if (typeof raw !== "string") return null;

  const requested = raw.split(",").map((s) => s.trim());
  if (requested.length === 0 || requested.some((s) => s === "") ||
      requested.length > ALL_READ_FIELDS.size ||
      new Set(requested).size !== requested.length ||
      requested.some((s) => !ALL_READ_FIELDS.has(s))) {
    return null;
  }
  return requested as ReadField[];
}

async function readEmployeeEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const fields = parseRequestedReadFields(request.query.fields);
  if (!fields) return badRequest();

  try {
    const subject = await loadVerifiedMembership(
      principal.id, request.params.tenantId,
    );
    if (!subject) return forbidden();

    const employee = await db.employees.findOne({
      id: request.params.employeeId,
      tenantId: subject.tenantId,
    });
    if (!employee) return notFound();

    const grant = await loadVerifiedEmployeeGrant({
      userId: principal.id,
      tenantId: employee.tenantId,
      employeeId: employee.id,
    });

    // Client nêu rõ field bị cấm: từ chối toàn request theo contract.
    for (const field of fields) {
      const decision = authorizeEmployeeField({
        subject, employee, grant,
        action: "employee.read", field,
      });
      if (decision.effect !== "ALLOW") return forbidden();
    }

    // Chỉ tạo DTO từ các field đã được phép.
    const output: Partial<Record<ReadField, unknown>> = {};
    for (const field of fields) {
      output[field] = employee[field];
    }

    await writeMandatoryReadAudit({
      actorId: principal.id,
      employeeId: employee.id,
      fieldsRead: fields, // Chỉ tên field, KHÔNG ghi salary value.
    });
    return ok(output);
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Fail closed; không phát raw employee.
  }
}
```

**Điểm cần nhớ:** `fields` chỉ là **yêu cầu từ client**, không phải danh sách được cấp phép. Mỗi field đều phải qua PDP trước khi được đưa vào DTO. Không dùng `return ok(employee)` ở nhánh khác hoặc trong middleware lỗi.

Đoạn code là **TypeScript pseudocode**, các helper và kiểu `Request` phụ thuộc framework. `readEmployeeEndpoint` đang dùng một default projection được phép với mọi role có record-read. Nếu default có field phụ thuộc role, server phải tự tính tập field được cấp, thay vì luôn sử dụng một danh sách cố định.

### 6.5. Endpoint ghi: tránh mass assignment

Code nguy hiểm thường trông như:

```ts
// KHÔNG AN TOÀN: mọi key của client có thể được cập nhật.
await db.employees.update({
  id: request.params.employeeId,
  data: request.body,
});
```

Người gọi được sửa ghi chú có thể gửi:

```json
{
  "managerNotes": "Đã giao việc",
  "salaryMinor": 999999999,
  "tenantId": "tenant-B",
  "status": "active",
  "version": 999,
  "role": "admin"
}
```

Một endpoint update phải **từ chối mọi field không nằm trong allowlist**, sau đó kiểm tra quyền trên từng field được phép sửa. Ví dụ:

```ts
type EmployeePatch = {
  managerNotes?: string;
  salaryMinor?: number;
};

function validatePatch(raw: unknown): EmployeePatch | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;

  const obj = raw as Record<string, unknown>;
  const keys = Object.keys(obj);
  if (keys.length === 0 ||
      keys.some((k) => !ALL_WRITE_FIELDS.has(k))) return null;

  const result: EmployeePatch = {};

  if (Object.prototype.hasOwnProperty.call(obj, "managerNotes")) {
    if (typeof obj.managerNotes !== "string" ||
        obj.managerNotes.length > 2000) return null;
    result.managerNotes = obj.managerNotes;
  }

  if (Object.prototype.hasOwnProperty.call(obj, "salaryMinor")) {
    if (typeof obj.salaryMinor !== "number" ||
        !Number.isSafeInteger(obj.salaryMinor) ||
        obj.salaryMinor < 0) return null;
    result.salaryMinor = obj.salaryMinor;
  }

  return result;
}

async function patchEmployeeEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const patch = validatePatch(request.body);
  if (!patch) return badRequest();
  const fields = Object.keys(patch);

  try {
    return await db.transaction(async (tx) => {
      const subject = await tx.memberships.findVerified({
        userId: principal.id,
        tenantId: request.params.tenantId,
      });
      if (!subject) return forbidden();

      const employee = await tx.employees.findForUpdate({
        id: request.params.employeeId,
        tenantId: subject.tenantId,
      });
      if (!employee) return notFound();

      const grant = await tx.grants.findVerifiedEmployeeGrant({
        userId: principal.id,
        employeeId: employee.id,
        tenantId: employee.tenantId,
      });

      for (const field of fields) {
        const decision = authorizeEmployeeField({
          subject, employee, grant,
          action: "employee.update", field,
        });
        if (decision.effect !== "ALLOW") return forbidden();
      }

      const changed = await tx.employees.updateConditionally({
        id: employee.id,
        tenantId: employee.tenantId,
        expectedStatus: "active",
        expectedVersion: employee.version,
        patch, // Chỉ có managerNotes hoặc salaryMinor.
      });
      if (changed !== 1) return conflict();

      await tx.audit.insert({
        actorId: principal.id,
        action: "employee.update",
        employeeId: employee.id,
        tenantId: employee.tenantId,
        changedFields: fields, // Không ghi GIÁ TRỊ salary.
        result: "SUCCESS",
      });

      return ok({
        id: employee.id,
        version: employee.version + 1,
      });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable();
  }
}
```

Các hàm `findForUpdate`, `updateConditionally`, `findVerifiedEmployeeGrant`, `db.transaction` chỉ là **pseudocode**, không phải API của một ORM cụ thể. Thao tác cập nhật và audit bắt buộc nên cùng transaction; nếu audit insert thất bại, transaction phải rollback. Nếu resource/ACL/membership có thể đổi đồng thời, phải có cơ chế nhất quán phù hợp đến thời điểm commit; chỉ version của employee **chưa tự bảo vệ** membership bị thu hồi.

**Không trả lại toàn bộ bản ghi sau PATCH.** Việc được ghi `salaryMinor` không đồng nghĩa client được nhận mọi trường của employee trong response. Response cũng cần chính sách field-level độc lập.

### Input validation không thay thế authorization

- `salaryMinor` hợp lệ về kiểu, giới hạn số không chứng minh user được sửa lương.
- `managerNotes` dài không quá 2000 ký tự không chứng minh caller có quyền sửa ghi chú.
- Cấm `tenantId` trong body giúp tránh mass assignment, nhưng vẫn cần kiểm tra tenant của bản ghi thật.
- Chặn field `isAdmin` ở JSON không thay thế việc bảo vệ những endpoint có thể thay đổi quyền vai trò theo cách khác.

Cần cả **schema validation**, **authorization cho action/field**, **quy tắc nghiệp vụ** và **ghi an toàn**.

## 7. Các trường đặc biệt và quyền ghi không đối xứng

Không phải field nào cũng có chính sách “ai đọc thì được ghi”. Thực tế thường có:

| Field | Đọc | Ghi |
| --- | --- | --- |
| `createdAt` | Có thể đọc | Chỉ hệ thống tạo |
| `ownerId` | Có thể đọc trong phạm vi | Đổi owner là action quản trị riêng |
| `tenantId` | Dùng để kiểm soát truy cập | Không cho client đổi bằng PATCH thường |
| `salaryMinor` | Payroll được đọc | Quy trình điều chỉnh lương có kiểm soát, có thể cần approval |
| `bankAccountLast4` | Có thể hiển thị dạng giới hạn | Không nhập tay; sinh từ dữ liệu tài khoản xác minh |
| `passwordHash` | Không trả cho client | Cơ chế xác thực riêng quản lý |
| `apiKeySecret` | Không đọc lại sau tạo nếu policy quy định | Rotation/issue là action riêng |
| `status` | Có thể đọc | Chuyển trạng thái theo state machine riêng |
| `version` | Có thể đọc để xử lý conflict | Chỉ server tự tăng khi commit |

Nếu field `ownerId` được thay bằng thao tác chuyển chủ sở hữu, cần action như `employee.transfer_owner` với quyền trên **nguồn và đích**, kiểm tra tenant, tác động tới ACL và audit; không dùng `employee.update` chung.

### JSON Patch, JSON Merge Patch và nested objects

Bảo vệ field chỉ bằng `Object.keys(body)` chưa đủ nếu API nhận:

```json
[
  { "op": "replace", "path": "/compensation/salary", "value": 1000000 },
  { "op": "replace", "path": "/tenantId", "value": "tenant-B" }
]
```

Với JSON Patch, cần parse **từng operation**, chuẩn hóa đường dẫn JSON Pointer, xử lý các ký tự escape (`~0`, `~1`), kiểm tra `from` đối với move/copy, và gắn action/field policy cho **mọi đường dẫn bị đọc hoặc ghi**. Không coi việc kiểm tra `path.startsWith("/profile")` là đủ nếu cấu trúc có nested field nhạy cảm.

Với JSON Merge Patch, phải phân biệt `null`, trường vắng mặt và phép xóa field. Một field người dùng được đọc chưa chắc được đặt `null`, xóa hoặc chuyển quyền sở hữu.

Các bản ghi array, nested JSON, map dynamic key và database column generated đều cần quy tắc thống nhất để không lọt qua một đường cập nhật gián tiếp.

## 8. SQL projection, database column permissions và RLS

Tầng API không phải lớp duy nhất có thể thực thi bảo vệ. Truy vấn chỉ chọn cột cần thiết vừa giúp giảm dữ liệu dư thừa, vừa giảm rủi ro vô tình phát dữ liệu bí mật.

Ví dụ API viewer:

```sql
-- Subject đã được xác minh membership, tenant và team.
-- Truy vấn phải còn đủ điều kiện object-level theo policy.
SELECT e.id, e.display_name, e.work_email
FROM employees AS e
WHERE e.id = :verifiedEmployeeId
  AND e.tenant_id = :verifiedTenantId
  AND e.team_id IN (:authorizedTeamIds);
```

Đối với payroll:

```sql
-- Chỉ dùng khi PDP đã xác minh payroll được đọc salary trên E-17.
SELECT e.id, e.display_name, e.work_email, e.salary_minor
FROM employees AS e
WHERE e.id = :verifiedEmployeeId
  AND e.tenant_id = :verifiedTenantId
  AND e.team_id IN (:authorizedTeamIds);
```

Lưu ý: nếu payroll có quyền qua object grant ngoài team, điều kiện SQL phải biểu diễn cả **grant đó** hoặc dùng truy vấn đã giới hạn đúng phạm vi. Hai câu SQL là ví dụ cho trường hợp quyền theo team, không phải policy tổng quát.

### Tránh dynamic SQL ghép cột từ request

Không làm:

```ts
// SAI: client có thể yêu cầu bất kỳ cột nào, có cả rủi ro injection.
const sql = "SELECT " + request.query.fields + " FROM employees";
```

Nếu chọn cột động, phải lấy danh sách từ **allowlist đã được xác thực và phân quyền**; sau đó ánh xạ từng tên public sang định danh cột SQL do server định nghĩa. **Prepared statements tham số hóa giá trị** không tự cho phép dùng tên cột tùy ý làm tham số an toàn.

Có thể dùng nhiều DTO/query đã xác định trước cho các vai trò/response shape thường gặp, tránh tạo một hệ thống dynamic projection quá phức tạp.

### Column privileges, views và Row-Level Security

Một số database hỗ trợ **quyền ở cấp cột**, view chỉ lộ cột được chọn, hoặc **Row-Level Security (RLS)** cho từng hàng. Chúng là lớp phòng vệ hữu ích:

- **RLS** có thể giới hạn hàng theo tenant/scope; không tự giải quyết policy action, field masking hoặc trạng thái nghiệp vụ.
- **Column privileges** có thể ngăn tài khoản DB truy vấn trực tiếp các cột không được cấp, tùy DB và cách dùng tài khoản service.
- **Database view** có thể chỉ hiển thị projection đã định nghĩa.
- Nếu toàn ứng dụng dùng cùng một tài khoản DB quyền cao, database **không tự biết user cuối** nếu không có cơ chế truyền danh tính có kiểm soát.

Vì vậy cần thiết kế hợp đồng giữa API PEP, policy engine và database, không coi một cơ chế DB bất kỳ là thay thế hoàn toàn phân quyền của sản phẩm.

## 9. Các đường rò rỉ gián tiếp: filter, sort, count, search, aggregate

Field-level authorization **không dừng ở việc bỏ key khỏi JSON**. Người dùng có thể suy giá trị thông qua các thao tác khác:

### Filter và sort

Ví dụ viewer không được đọc lương nhưng API hỗ trợ:

```http
GET /employees?salaryMin=50000000
GET /employees?sort=salaryMinor
```

Dù response chỉ gồm tên, user có thể suy ra nhân viên nào có lương trên ngưỡng hoặc thứ tự lương.

Cách thiết kế:

- Định nghĩa **filterable fields** và **sortable fields** theo action/role.
- Kiểm tra quyền dùng field để lọc/sắp xếp, không chỉ quyền hiển thị field.
- Với field nhạy cảm, có thể từ chối filter/sort hoặc chỉ cho phép kết quả tổng hợp đã được kiểm soát.
- Không trả lỗi mô tả giá trị bị cấm như “salaryMinor=58.000.000 không đủ điều kiện” cho người thiếu quyền.

### Count, aggregation và suy luận

```http
GET /employees/count?salaryMin=80000000
GET /analytics/average-salary?team=finance
```

Count/average có thể làm lộ dữ liệu, đặc biệt khi filter có thể thay đổi một bản ghi mỗi lần (*differencing attack*). Những biện pháp tùy nghiệp vụ có thể bao gồm:

- Quyền riêng cho action `employee.aggregate_salary`.
- Giới hạn nhóm tối thiểu, kiểm soát tập lọc và chiều phân tích.
- Suppression hoặc phương pháp giảm rò rỉ thích hợp, kiểm soát truy vấn lặp.
- Chính sách thống nhất cho dashboard, PDF/CSV, API và truy vấn tự phục vụ.

**Chỉ ẩn field trong response chi tiết nhưng vẫn cho filter/sort/aggregate tự do** là bảo vệ không đầy đủ.

### Search, index và snippet

Công cụ tìm kiếm có thể lưu toàn bộ `managerNotes` hoặc `salaryMinor` vào index. Một endpoint search trả tiêu đề, snippet hoặc highlighting từ field nhạy cảm có thể lộ dữ liệu dù API đọc hồ sơ đã lọc đúng.

Nên:

- Áp field permission khi **index hoặc query**, theo thiết kế được kiểm chứng.
- Lọc kết quả theo tenant và object-level trước khi trả.
- Chỉ trả snippet/highlight của field được phép tìm và hiển thị.
- Kiểm tra cache/search index khi ACL, membership hoặc classification thay đổi.

### Bulk export và bản sao dữ liệu

`employee.export` có thể có policy khác `employee.read`. Một tài khoản được xem một hồ sơ không tự được phép xuất lương của toàn bộ tenant. Bộ tạo CSV/PDF phải:

1. Kiểm tra action export riêng.
2. Giới hạn tập resource theo tenant và quyền trên từng record.
3. Áp phép chọn/ẩn/mask **trên từng field của từng record**.
4. Thực hiện watermark/audit/hạn mức nếu policy yêu cầu.
5. Bảo vệ file tạm và URL tải: không phát file nguyên bản trước khi kiểm tra.
6. Nếu worker chạy bất đồng bộ, xác minh quyền/ủy quyền tại thời điểm thực thi theo chính sách.

Không tái sử dụng serialize `adminEmployeeDTO` làm nội dung export cho mọi role.

## 10. GraphQL, REST, cache và client SDK

### GraphQL field resolver

Một query GraphQL có thể yêu cầu:

```graphql
query {
  employee(id: "E-17") {
    id
    displayName
    salaryMinor
    managerNotes
  }
}
```

Resolver cha `employee(id)` đã cho phép đọc **record** chưa đủ. Các field resolver hoặc một lớp projection tập trung phải xác minh quyền `salaryMinor` và `managerNotes` của principal trên **E-17**.

Lưu ý:

- GraphQL schema khai báo field **không có nghĩa người dùng được đọc giá trị**.
- Nếu field có thể bị từ chối, thiết kế kiểu nullable/error phù hợp; tránh tự trả chuỗi rỗng hoặc giá trị giả gây sai nghĩa dữ liệu.
- Nested resolver/DataLoader phải giữ ngữ cảnh authorization; cache per-request/per-principal hoặc lọc lại trước khi phát.
- Một alias, fragment hoặc query batch không được tạo đường bypass policy.
- Mutations nhận object input có thể gặp **mass assignment** tương tự REST.

### Cache và ETag

Response đầy đủ của payroll không được cache rồi trả cho manager vì cùng URL `/employees/E-17`.

Cache key hoặc ranh giới cache cần phân biệt những yếu tố ảnh hưởng dữ liệu:

```text
subject / tenant / resource / action / field-set / policy-version
và các thuộc tính ngữ cảnh cần thiết
```

Hoặc chỉ cache dữ liệu ở vùng server tin cậy rồi **áp field projection theo quyền trước khi trả**. Với dữ liệu nhạy cảm, cần chính sách HTTP caching (`Cache-Control`), proxy/CDN và cache nội bộ phù hợp. ETag cũng phải được thiết kế để không tiết lộ thay đổi ở field mà người dùng không được xem.

### Client SDK và typed DTO

TypeScript interface được dùng trong SDK **không bảo vệ API**: client có thể gửi HTTP trực tiếp, sửa JSON hoặc dùng công cụ khác. Nên cung cấp DTO tối thiểu và schema version rõ ràng, nhưng **PEP server** vẫn là ranh giới an ninh quyết định.

## 11. Những lỗi phổ biến khi phân quyền cấp field

| Sai sót | Hậu quả | Phòng ngừa |
| --- | --- | --- |
| Kiểm tra `employee.read` rồi trả nguyên ORM entity | Lộ salary, account, notes | Projection/DTO riêng theo field và policy |
| Ẩn field chỉ trên frontend | Dữ liệu vẫn nằm trong response | Không phát field ngoài quyền từ server |
| Chỉ kiểm tra role, bỏ tenant/resource | Payroll tenant B đọc salary tenant A | Object-level và tenant isolation trước field policy |
| Gộp quyền đọc và ghi | Được xem notes thì sửa được notes | Permission theo action–field |
| Dùng `Object.assign(entity, body)` | Mass assignment, overposting | Allowlist và authorize từng field được gửi |
| Chỉ chặn `isAdmin` mà cho sửa `roleId` hoặc `permissionIds` | Vẫn nâng đặc quyền qua đường khác | Định nghĩa các field quản trị/transition tường minh |
| Kiểm tra top-level JSON | Nested `compensation.salary` lọt qua | Chuẩn hóa và phân quyền cả field path |
| Tự động bỏ field bị cấm trong PATCH | Caller tưởng đã cập nhật thành công một phần | Reject theo hợp đồng rõ ràng; audit tình huống cần thiết |
| Giữ `salary=null` thay cho giá trị thật | Nhầm “bị chặn” với “chưa có lương” | Omit/masked/error có semantics thống nhất |
| Field bị ẩn nhưng vẫn cho lọc/sort | Suy ra giá trị bí mật | Policy cho query capabilities |
| Search index trả snippet từ notes | Rò rỉ dữ liệu gián tiếp | Kiểm soát index/query/snippet |
| Export dùng serializer quyền cao | CSV/PDF lộ field ngoài quyền | Field-level policy trong worker/export |
| Cache dùng chung response viewer và payroll | Phát dữ liệu nhạy cảm sai người | Key/vary hoặc projection lại trước phát |
| Ghi toàn bộ body vào audit | Lộ salary, token, định danh | Audit metadata và tên field, không ghi giá trị |
| Lỗi PDP/ACL thì dùng full DTO | Lỗi trở thành Permit | Fail closed, chỉ Permit hợp lệ mới phát |
| Quyền đổi trước commit | Update dựa trên grant đã thu hồi | Transaction/version/đánh giá lại nhất quán |
| Chỉ bảo vệ REST GET | GraphQL/WebSocket/RPC bỏ qua field checks | PEP mọi đường trả dữ liệu hoặc ghi |
| Dùng whitelist đọc cho endpoint update | Bất kỳ field đọc được đều sửa được | Phân biệt `readFields` và `writeFields` |

## 12. Kiểm thử Field-level authorization

Bộ test nên bao phủ **ma trận subject × action × resource × field × context**, cả API đọc, ghi và các đường dẫn dữ liệu khác. Với dữ liệu nhạy cảm, cần kiểm tra **không phát sinh dữ liệu hoặc tác động phụ ngoài quyền**, không chỉ mã HTTP.

Giả định:

```text
Tenant A:
  E-17 team Finance, active, version=8
  E-18 team HR, active
  Vân: viewer, team Finance
  Mai: manager, team Finance
  Bình: payroll, có object grant cho E-17
Tenant B:
  E-90
  Hà: payroll của tenant B
```

| Ca | Request | Kỳ vọng |
| --- | --- | --- |
| 1 | Vân đọc E-17 với default fields | Chỉ `id`, `displayName`, `workEmail` |
| 2 | Vân yêu cầu `?fields=id,salaryMinor` | Từ chối/không phát salary theo contract |
| 3 | Mai đọc `managerNotes` trên E-17 | ALLOW |
| 4 | Mai đọc `salaryMinor` trên E-17 | DENY field |
| 5 | Bình đọc `salaryMinor` E-17 với grant đúng | ALLOW |
| 6 | Hà tenant B đọc `salaryMinor` E-17 tenant A | DENY record |
| 7 | Mai sửa `managerNotes` E-17, status active | ALLOW nếu các điều kiện khác đúng |
| 8 | Mai sửa `salaryMinor` E-17 | DENY, không đổi lương |
| 9 | Bình sửa `salaryMinor` E-17 | ALLOW nếu có quyền record update và grant phù hợp |
| 10 | Bình sửa `managerNotes` E-17 | DENY, không đổi ghi chú |
| 11 | Vân PATCH bất kỳ field | DENY |
| 12 | Mai PATCH `managerNotes` + `salaryMinor` | Toàn request thất bại; không cập nhật một phần |
| 13 | Mai PATCH `managerNotes` + `tenantId` | Bad request/deny; không đổi tenant |
| 14 | Mai PATCH `role`, `isAdmin`, `permissionIds` | Không chấp nhận field lạ |
| 15 | Payload nested `compensation.salary` qua JSON Patch | Không vượt field policy |
| 16 | Employee status `terminated`, manager cập nhật notes | DENY theo policy ví dụ |
| 17 | Manager A đọc E-18 team HR không được cấp grant | DENY record |
| 18 | Bình bị thu hồi grant E-17 | Không đọc/sửa bằng quyền cũ |
| 19 | Request có `fields` trùng, field không tồn tại, giá trị lạ | Bị validate, không mặc định mở quyền |
| 20 | User không được đọc lương dùng filter `salaryMin` | Không suy ra giá trị |
| 21 | User không được đọc lương dùng `sort=salaryMinor` | Không nhận tín hiệu ngoài quyền |
| 22 | User gọi aggregate/count theo khoảng lương | Áp policy aggregate và chống suy luận |
| 23 | GraphQL query E-17 với `salaryMinor` | Kiểm tra quyền field trước khi trả |
| 24 | GraphQL alias hoặc nested resolver lặp lại salary | Không bypass |
| 25 | CSV export cho manager | Không chứa salary, bank account hoặc field khác ngoài quyền |
| 26 | Worker tạo PDF từ bản ghi payroll rồi phục vụ viewer | Không đưa nhầm projection quyền cao |
| 27 | Cache đã lưu DTO payroll, viewer đọc cùng E-17 | Không nhận giá trị ngoài quyền |
| 28 | DB/ACL/PDP timeout | Không trả full record hoặc cập nhật field |
| 29 | Audit bắt buộc không ghi được khi update | Không commit thao tác trái hợp đồng |
| 30 | Hai request sửa cùng E-17/version=8 | Không ghi đè dữ liệu ngoài điều kiện nhất quán |
| 31 | Membership manager bị thu hồi trước commit | Không ghi trái chính sách hiệu lực tại commit |
| 32 | API lỗi/exception chứa full employee trong log/response | Không rò dữ liệu bí mật |
| 33 | API chuyển owner/tenant bằng action update thông thường | DENY hoặc yêu cầu action riêng |
| 34 | List/search trả metadata của hồ sơ ngoài tenant | Không lộ record hoặc field |

### Ví dụ test tích hợp

```ts
test("manager đọc employee không lộ salary", async () => {
  const response = await api.get("/tenants/A/employees/E-17")
    .asUser("manager-mai");

  expect(response.status).toBe(200);
  expect(response.body).toHaveProperty("managerNotes");
  expect(response.body).not.toHaveProperty("salaryMinor");
  expect(response.body).not.toHaveProperty("bankAccountLast4");
});

test("manager không được mass-assign salary", async () => {
  const before = await employees.salaryMinorOf("E-17");
  const response = await api.patch("/tenants/A/employees/E-17")
    .asUser("manager-mai")
    .withBody({
      managerNotes: "Đã cập nhật",
      salaryMinor: 999999999,
    });

  expect(response.status).not.toBe(200);
  expect(await employees.salaryMinorOf("E-17")).toBe(before);
  expect(await employees.managerNotesOf("E-17"))
    .not.toBe("Đã cập nhật");
});

test("grant payroll tenant B không đọc được salary tenant A", async () => {
  const response = await api.get(
    "/tenants/A/employees/E-17?fields=id,salaryMinor",
  ).asUser("payroll-ha-tenant-B");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toHaveProperty("salaryMinor");
});
```

Đây là **pseudocode**, cần thay helper bằng test framework và dữ liệu fixture thật. Một bộ kiểm thử chất lượng cần gọi **endpoint thật** và kiểm tra response, database, job, cache, audit và dữ liệu xuất file.

## 13. Audit, quản trị chính sách và thay đổi schema

Phân quyền cấp field tạo nhiều điểm quyết định hơn record-level, nên audit cần cho biết **ai yêu cầu những trường nào, action gì, tài nguyên nào, tenant nào và kết quả gì** mà không ghi giá trị nhạy cảm.

```json
{
  "eventType": "FIELD_ACCESS_DECIDED",
  "actorId": "user-mai",
  "tenantId": "tenant-A",
  "resourceType": "employee",
  "resourceId": "E-17",
  "action": "employee.read",
  "requestedFields": ["id", "salaryMinor"],
  "deniedFields": ["salaryMinor"],
  "decision": "DENY",
  "reasonCode": "READ_FIELD_NOT_GRANTED",
  "policyVersion": "employee-fields-v3",
  "correlationId": "req-721"
}
```

Audit khi cập nhật có thể chỉ lưu `changedFields`, trước/sau ở dạng trạng thái/phiên bản hoặc hash được phê duyệt, **không ghi salary, tài khoản ngân hàng, token hay nội dung ghi chú**. Nếu có nhu cầu truy vết giá trị cũ/mới theo yêu cầu nghiệp vụ, phải dùng cơ chế lưu trữ và phân quyền đặc biệt tương ứng, không để mặc định trong application log.

**Một field mới phải mặc định không được phát.** Nếu database thêm `nationalId` hay `bonusMinor`, endpoint không được tự động serialize do ORM trả thêm property. Policy/DTO cần được cập nhật có kiểm soát:

1. Định nghĩa field và độ nhạy cảm; phân biệt read, write, filter, sort, export, audit.
2. Xác định role, grant, ABAC và object-level constraints.
3. Cập nhật schema response/input bằng allowlist.
4. Review thay đổi với chủ sở hữu nghiệp vụ và an ninh.
5. Bổ sung negative tests cho các role không được quyền.
6. Triển khai có version, xử lý cache/index và các client cũ.
7. Giám sát yêu cầu field bị từ chối, lỗi policy và biến động sau khi cập nhật.

Khi role hoặc grant bị thu hồi, các bản xuất, cache, search index và đường tải file phải tuân theo chiến lược hết hiệu lực được cam kết. Không nên chỉ sửa chính sách trong PDP rồi giả định tất cả bản sao dữ liệu sẽ tự biến mất.

## 14. Bài tập tình huống

Một hệ thống hỗ trợ khách hàng có mô hình:

```text
Tenant -> Customer -> SupportTicket
Customer fields:
  id, displayName, contactEmail, nationalId, creditLimit, vipNotes

SupportTicket fields:
  id, customerId, title, publicReply, internalInvestigation
```

Chính sách:

- `support_agent` được đọc `displayName`, `contactEmail` của khách hàng được phân công và cập nhật `publicReply` của ticket mình phụ trách.
- `team_lead` có thêm quyền đọc `vipNotes` và `internalInvestigation` đúng phạm vi dự án.
- `finance` được đọc `creditLimit` của khách hàng được phân công, không tự đọc `nationalId`.
- `nationalId` chỉ được mở trong quy trình identity-verification riêng, có step-up, purpose đã phê duyệt và audit.
- Chỉ một action `ticket.assign_owner` riêng mới đổi được `customerId` hoặc người phụ trách.
- API `GET /customers` và export phải lọc theo tenant, object và field.
- Mọi trường mới chưa được chính sách định nghĩa đều không được phép đọc/ghi.

Dữ liệu: An là support agent tenant A, phụ trách customer C-10 và ticket T-10. Bình là team lead A. Chi là finance A, được phân công C-10. Dũng là finance B.

| Yêu cầu | Kết quả mong đợi |
| --- | --- |
| An đọc `C-10.displayName`, `contactEmail` | **ALLOW** nếu đúng quan hệ |
| An đọc `C-10.creditLimit` | **DENY** field |
| An đọc `C-10.nationalId` | **DENY** nếu không có quyền quy trình xác minh |
| An PATCH `T-10.publicReply` | **ALLOW** nếu đúng action và trạng thái |
| An PATCH `T-10.internalInvestigation` | **DENY** |
| An PATCH `T-10.customerId` | **DENY**; cần action riêng |
| Bình đọc `T-10.internalInvestigation` | **ALLOW** nếu đúng scope và policy |
| Chi đọc `C-10.creditLimit` | **ALLOW** nếu đúng phân công |
| Chi đọc `C-10.nationalId` chỉ vì role finance | **DENY** |
| Dũng tenant B đọc `C-10.creditLimit` thuộc A | **DENY**, bất kể role |
| An lọc danh sách theo `creditLimit > x` | **Không được suy ra creditLimit** qua filter |
| Export ticket chứa `internalInvestigation` cho An | **Không được đưa field đó vào file** |
| Client gửi field mới `riskScore` không có trong policy | **DENY hoặc không phát field**, theo contract |

**Câu hỏi mở:** Nếu hệ thống thêm một trường mới `fraudInvestigationNotes` vào database, vì sao một API trả toàn bộ entity có thể lập tức tạo lỗ hổng, ngay cả khi không hề sửa code authorization?

**Gợi ý:** Quyết định `customer.read` ở cấp record không có thông tin gì về quyền đọc field mới. Nếu serializer tự xuất tất cả property, dữ liệu có thể lộ trước khi được phân loại và cấp phép. Cần **allowlist/projection theo schema có version**, deny by default cho trường chưa biết và kiểm thử hồi quy trên các endpoint đọc, search, export, GraphQL, cache và log.

## Ghi nhớ

**Field-level authorization** kiểm soát quyền **đọc, ghi và sử dụng từng trường** trong một tài nguyên cụ thể. Để an toàn, phải kết hợp **quyền trên record, tenant isolation, action đúng, RBAC/ABAC, chính sách theo field và ngữ cảnh**. Không trả nguyên ORM entity rồi ẩn ở frontend; hãy tạo response projection/DTO chỉ chứa dữ liệu được cấp phép. Không chuyển body trực tiếp vào ORM update; hãy validate allowlist, xác minh quyền **từng field**, bảo vệ nested path và commit nhất quán. Quyền field cũng phải áp cho search, sort, filter, aggregate, export, GraphQL, worker, cache và audit để tránh rò rỉ gián tiếp. Với field mới, thuộc tính thiếu hoặc lỗi đánh giá, thực thi **deny by default / fail closed** để không tự mở rộng quyền.
