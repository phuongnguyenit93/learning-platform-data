# Field policy: chính sách phân quyền theo từng trường dữ liệu

Một người dùng được phép mở hồ sơ nhân viên không có nghĩa họ được xem **mức lương**, **ghi chú nhân sự** hoặc **số tài khoản ngân hàng** của nhân viên đó. Ngược lại, người quản lý có thể được sửa **chức danh hiển thị** nhưng không được tự thay **mức lương**, **tenantId** hay **vai trò quản trị**. Nếu API trả toàn bộ object rồi giao cho frontend ẩn một vài trường, dữ liệu nhạy cảm đã rời khỏi ranh giới tin cậy của server và vẫn có thể bị đọc qua Network, HTML hoặc state của trình duyệt.

**Field policy** là tập quy tắc quyết định chủ thể nào được **đọc, ghi, sửa, xóa, tìm kiếm, lọc, sắp xếp hoặc xuất** từng trường/thuộc tính của một tài nguyên, trong phạm vi và ngữ cảnh cụ thể. Nó bổ sung cho quyền ở cấp chức năng và cấp đối tượng, chứ không thay thế hai tầng đó.

Bài thuộc chương **Field-level** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Nội dung áp dụng mô hình **subject – action – resource – context**, kết hợp RBAC, ABAC, quyền cấp đối tượng/tenant, thực thi ở server, quản lý policy, audit và kiểm thử các lỗ hổng truy cập. Ví dụ sử dụng dữ liệu giả của hệ thống quản lý hồ sơ nhân sự và hóa đơn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa **field policy** và phân biệt phân quyền cấp field với **function-level**, **object-level** và **database column privilege**.
2. Thiết kế quyền **field:read**, **field:update**, **field:export**, **field:filter/sort** theo subject, action, resource và context.
3. Hiểu sự khác biệt giữa **omit**, **redact/mask**, **null** và **deny toàn request**; chọn ngữ nghĩa phù hợp cho API.
4. Chặn **excessive data exposure** bằng response DTO/serializer chạy tại server, không dựa vào CSS hoặc React để giấu dữ liệu.
5. Chặn **mass assignment** và **broken object property level authorization** bằng allowlist, validation và kiểm tra quyền trên từng trường được cập nhật.
6. Áp dụng field policy cho REST, GraphQL, nested fields, list/search, export, bulk update, import và background jobs.
7. Đặt điều kiện dựa trên role (RBAC), tenant, owner, classification, trạng thái, mục đích sử dụng và thuộc tính khác (ABAC).
8. Xử lý cache, policy version, attribute freshness, TOCTOU, fail closed và audit mà không tự làm lộ giá trị nhạy cảm.
9. Thiết kế các ca kiểm thử xác minh **không đọc/ghi/lộ trường ngoài quyền**, kể cả khi client tự thay payload, query hoặc route.

## 2. Field policy là gì?

Một đối tượng **EmployeeProfile** có thể gồm:

| Field | Nội dung | Độ nhạy cảm giả định |
|---|---|---|
| id | Mã hồ sơ | Thông thường, vẫn cần object-level AuthZ |
| displayName | Tên hiển thị | Nội bộ |
| department | Phòng ban | Nội bộ |
| workEmail | Email công việc | Có thể giới hạn |
| salary | Mức lương | Nhạy cảm |
| bankAccount | Tài khoản nhận lương | Rất nhạy cảm |
| managerNotes | Ghi chú nhân sự | Nhạy cảm |
| tenantId | Tenant sở hữu hồ sơ | Metadata bảo mật, không cho sửa qua API thông thường |
| status | active/suspended/terminated | Dữ liệu quản trị |
| version | Phiên bản phục vụ optimistic concurrency | Metadata nội bộ |

Giả sử người xem có quyền đọc hồ sơ nhân viên E-101. Field policy có thể quy định:

- Nhân viên thông thường xem **displayName**, **department** theo phạm vi danh bạ.
- Chủ hồ sơ có thể xem **workEmail** của chính mình.
- HR có nhiệm vụ được giao có thể xem **salary**, nhưng không mặc nhiên xem **bankAccount**.
- Payroll có thể xem **bankAccount** trong quy trình trả lương được cấp phép.
- Chỉ nhóm có quyền riêng được xem **managerNotes**.
- Không người gọi thông thường nào được gửi **tenantId** để đổi tenant của hồ sơ.

**Được mở object** không suy ra **được mở mọi field**. Ngược lại, permission field không cho phép vượt qua ranh giới object/tenant: có quyền xem salary của nhân viên trong T-ALPHA không cho phép xem salary của E-201 thuộc T-BETA.

### 2.1. Mô hình quyết định

Có thể mô tả một yêu cầu truy cập trường như sau:

~~~text
authorize(
  subject = U-17,
  action = employee.salary:read,
  resource = EmployeeProfile E-101 / field salary,
  context = { tenant: T-ALPHA, purpose: payroll, policyVersion: v8 }
)
=> Permit | Deny | NotApplicable | Indeterminate
~~~

Một mô hình khác dùng action chung **employee.field:read** và thuộc tính **fieldPath=salary**. Cả hai đều hợp lệ nếu policy engine có thể phân biệt trường, chủ thể, resource và context chính xác.

Tập field được Permit là **tập con** của các field có trong object. Với thao tác update, quyền ghi cũng là tập con riêng, thường **không trùng** với quyền đọc.

### 2.2. Read và write là hai permission khác nhau

Một người có thể đọc mức lương nhưng không được chỉnh sửa nó. Một service tích hợp có thể ghi **lastSyncAt** nhưng không được đọc toàn bộ hồ sơ. Không áp dụng suy diễn “đã read thì được update” hay “đã update thì được read” nếu policy không định nghĩa rõ.

| Tình huống | Có thể đọc? | Có thể sửa? |
|---|---|---|
| Nhân viên xem workEmail của mình | Có | Có thể có quy trình xác minh riêng |
| HR xem salary theo nhiệm vụ | Có | Chỉ khi có permission điều chỉnh lương |
| Payroll xem bankAccount | Có theo mục đích | Không nhất thiết |
| Worker cập nhật lastSyncAt | Không cần | Có trong phạm vi workload |
| User xem tenantId qua metadata | Tùy policy | Không được sửa tùy ý |

## 3. Phân biệt các tầng authorization

| Tầng | Câu hỏi chính | Ví dụ lỗi nếu bỏ qua |
|---|---|---|
| **Function-level** | Caller được dùng API/chức năng nào? | Viewer gọi được endpoint admin |
| **Object-level** | Caller được tác động đối tượng nào? | Đọc E-201 của tenant khác |
| **Field/property-level** | Caller được đọc/ghi thuộc tính nào của đối tượng? | Đọc salary hoặc sửa isAdmin trái quyền |
| **Database row/column** | Credential/truy vấn được truy cập hàng/cột nào? | DB role SELECT toàn bảng không hạn chế |
| **UI-level** | Có hiển thị trường/nút không? | CSS ẩn salary nhưng API vẫn trả salary |

Một request **PATCH /employees/E-101** có thể hợp lệ ở cấp chức năng nhưng bị Deny ở cấp object, hoặc được sửa object nhưng không được sửa **salary**. Tất cả tầng được áp dụng theo chính sách; **một Permit ở tầng này không được lặng lẽ thay thế tầng khác**.

### 3.1. BOPLA, excessive exposure và mass assignment

Trong kiểm thử API, thường gặp:

- **Broken Object Property Level Authorization (BOPLA):** Lỗi phân quyền ở cấp thuộc tính, có thể ảnh hưởng đọc hoặc ghi.
- **Excessive Data Exposure:** API trả nhiều field hơn caller cần/được phép, mặc dù UI có thể chỉ hiện một phần.
- **Mass Assignment:** Server bind trực tiếp các field trong request vào object/database model, cho caller sửa field nhạy cảm như role, ownerId, tenantId hoặc approvedBy.

Một lỗi có thể vừa là BOPLA vừa là mass assignment. Điều quan trọng là **xác định field nào được đọc/ghi và ai có quyền** trên resource thực tế.

### 3.2. ID khó đoán và ẩn nút không bảo vệ field

UUID, GraphQL schema, route guard, React conditional rendering hoặc CSS không phải biện pháp phân quyền. Dữ liệu được trả trong response, hydration state, script hoặc file export đã có thể bị đọc ngay cả khi giao diện không vẽ nó.

## 4. Ví dụ xuyên suốt: hồ sơ nhân sự đa tenant

Dữ liệu giả:

| Profile | Tenant | Chủ hồ sơ | Department | Status |
|---|---|---|---|---|
| E-101 | T-ALPHA | U-17 (An) | Finance | active |
| E-102 | T-ALPHA | U-29 (Bình) | Engineering | active |
| E-103 | T-ALPHA | U-34 (Chi) | HR | suspended |
| E-201 | T-BETA | U-70 (Dũng) | Finance | active |

Role và assignment:

- U-17: **EmployeeViewer** tại T-ALPHA, có thể đọc các trường danh bạ phù hợp.
- U-29: **TeamManager** tại T-ALPHA, quản lý nhóm được giao nhưng không tự có quyền xem mọi salary.
- U-34: **HRReader** tại T-ALPHA, có quyền xem salary khi đúng mục đích/quan hệ được duyệt.
- U-90: **PayrollOperator** tại T-BETA, chỉ có quyền truy cập dữ liệu payroll thuộc T-BETA.
- **hr-sync-worker:** workload cập nhật một số thuộc tính được chỉ định, không tự có quyền sửa role/tenant.

Giả định policy:

| Subject | Resource | Action/field | Kết quả |
|---|---|---|---|
| U-17 | E-101 | read displayName | Permit |
| U-17 | E-101 | read workEmail | Permit vì là chủ hồ sơ |
| U-17 | E-102 | read salary | Deny |
| U-34 | E-102 | read salary cho mục đích HR được duyệt | Permit nếu đủ điều kiện |
| U-34 | E-201 | read salary | Deny do tenant |
| U-29 | E-102 | update displayName | Permit nếu quyền quản lý và trạng thái hợp lệ |
| U-29 | E-102 | update salary | Deny |
| U-17 | E-101 | update tenantId | Deny |
| hr-sync-worker | E-101 | update lastSyncAt | Permit trong job được giao |

Bảng giả định này cho thấy **field policy là hàm của subject, resource, field, action, context và policy**, không phải danh sách cột được công khai chung cho mọi người.

## 5. Field path, nested object và schema

Một field có thể ở nhiều mức lồng nhau:

~~~json
{
  "id": "E-101",
  "displayName": "An",
  "contact": {
    "workEmail": "an@example.test",
    "personalPhone": "000-000-000"
  },
  "compensation": {
    "salary": 42000,
    "bankAccount": "EXAMPLE-ACCOUNT-001"
  },
  "security": {
    "isTenantAdmin": false
  }
}
~~~

Field policy cần định danh rõ:

- **displayName**
- **contact.workEmail**
- **contact.personalPhone**
- **compensation.salary**
- **compensation.bankAccount**
- **security.isTenantAdmin**

Đừng chỉ kiểm tra field cha **compensation** rồi cho đọc toàn bộ field con. Một Permit cho **workEmail** không bao hàm personalPhone. Cũng không dùng **read:profile** làm Permit chung cho mọi trường khi đặc tả yêu cầu phân cấp.

### 5.1. Chống bypass qua cách biểu diễn path

Client có thể dùng JSON Patch, GraphQL alias, nested DTO, tên key viết hoa/thường khác nhau hoặc ký hiệu path. Hệ thống cần **canonicalize đường dẫn field** theo schema có kiểm soát.

Ví dụ JSON Patch:

~~~json
[
  { "op": "replace", "path": "/displayName", "value": "An N." },
  { "op": "replace", "path": "/security/isTenantAdmin", "value": true }
]
~~~

Nếu caller chỉ được sửa displayName, operation thứ hai phải bị từ chối trước ghi. Không chỉ kiểm tra tên **displayName** ở JSON object nhưng bỏ qua **JSON Patch path**; mọi cách biểu diễn update phải dùng chung field authorization.

**Lưu ý:** JSON Pointer có escaping cho dấu **~** và **/**. Nếu ứng dụng nhận path, hãy dùng parser và danh sách field hợp lệ thay vì các phép thay chuỗi đơn giản có thể dẫn tới alias hoặc bypass.

### 5.2. Unknown fields cũng là một trạng thái cần xử lý

Khi payload có field **__proto__**, **role**, **tenantId** hoặc key không thuộc schema, không nên âm thầm ghi nó. Với API update nhạy cảm, cách an toàn là **reject unknown fields** và không lưu gì, đồng thời validate kiểu và giá trị cho field được phép.

## 6. Thiết kế field policy theo hành động

Field policy không chỉ liên quan read/update. Một trường có thể bị lộ gián tiếp qua điều kiện lọc hoặc dữ liệu tổng hợp.

| Hành động | Ví dụ | Câu hỏi authorization |
|---|---|---|
| **read** | GET employee.salary | Caller được xem giá trị không? |
| **create** | POST employee với compensation.salary | Caller được đặt field khi tạo không? |
| **update** | PATCH employee.salary | Caller được sửa field hiện tại không? |
| **delete/unset** | JSON Patch remove personalPhone | Caller được xóa field không? |
| **filter** | GET employees?salary_gt=... | Caller có được suy ra thông tin theo salary không? |
| **sort** | sort=salary | Thứ tự có tiết lộ salary tương đối không? |
| **search** | Tìm nhân viên theo ghi chú riêng | Caller có quyền tìm trong trường đó không? |
| **aggregate** | COUNT theo ngưỡng lương | Có thể tiết lộ dữ liệu theo từng nhóm không? |
| **export** | CSV có salary/bankAccount | Caller được xuất field và các hàng đó không? |
| **audit/log** | Ghi giá trị trước/sau vào log | Người dùng hoặc operator log có quyền xem không? |
| **compute** | Trả flag isHighIncome từ salary | Output dẫn xuất có tiết lộ thông tin bị cấm không? |

**Được đọc field không mặc nhiên được export**, vì export có thể cho lưu hàng nghìn giá trị ngoài ứng dụng và tạo một loại tài nguyên mới. Tương tự, **không được đọc salary** thường có nghĩa không thể tùy ý filter/sort/aggregate trên salary nếu các phép đó tiết lộ thông tin mà policy muốn giữ kín.

### 6.1. Field permission nên được gắn với loại resource

Ví dụ danh mục permission:

~~~text
employee:read
employee.field:displayName:read
employee.field:workEmail:read
employee.field:salary:read
employee.field:salary:update
employee.field:bankAccount:read
employee.field:bankAccount:update
employee.field:salary:export
employee.field:salary:filter
employee.field:salary:aggregate
~~~

Đây là cách đặt tên minh họa. Hệ thống cũng có thể lưu **action + resourceType + fieldPath** dưới dạng thuộc tính thay vì tạo một permission code cho mọi tổ hợp. Điều quan trọng là có ngữ nghĩa rõ ràng, tránh role explosion và kiểm soát được thay đổi.

## 7. Policy precedence, default deny và điều kiện bắt buộc

Field policy cần xác định cách kết hợp các rule. Ví dụ:

~~~text
Global guardrails:
  Deny mọi field access nếu subject không còn active.
  Deny nếu subject và resource khác tenant (trừ policy cross-tenant riêng).
  Deny update tenantId, ownerId, security.isTenantAdmin trên API profile thường.
  Deny field access khi bắt buộc mà thiếu metadata để đánh giá.

Object gate:
  Yêu cầu permission employee:read hoặc employee:update đúng object/scope.

Field-specific rules:
  Permit displayName:read theo quyền directory được cấp.
  Permit salary:read cho HRReader có assignment đúng tenant và purpose HR.
  Permit salary:update cho CompensationManager qua workflow được duyệt.
  Permit bankAccount:read cho PayrollOperator trong job payroll hợp lệ.

Default:
  Không có Permit cuối hợp lệ => không tiết lộ/không sửa field.
~~~

Nếu một rule Permit rộng xung đột với global Deny, thuật toán combining phải bảo đảm **Deny bắt buộc không bị override**. Không dựa vào thứ tự tình cờ của các mục trong mảng policy hay hi vọng service nào đó kiểm tra trước.

### 7.1. Policy target phải chính xác

Rule cho field **salary** thuộc **EmployeeProfile** không tự áp dụng cho cột **salary** của một loại resource khác. Target nên chứa **resource type, field path, action và scope**. Nếu có inheritance giữa resource types, cần được định nghĩa và kiểm thử.

### 7.2. ABAC và mục đích truy cập

Một HRReader có thể chỉ được xem salary khi đang xử lý nhiệm vụ được giao, trong tenant mình phụ trách. Một trường **purpose=payroll** do client tùy ý gửi **không tự là bằng chứng**. Mục đích có thể cần được ràng buộc với job/workflow do server cấp, có thời hạn, actor và audit.

### 7.3. Trạng thái field có thể thay đổi

Nếu hồ sơ chuyển từ active sang terminated, hoặc thuộc tính classification tăng, Permit trước đó có thể mất hiệu lực. PIP/PDP phải kiểm tra dữ liệu đủ mới; cached field decision không được tồn tại quá mức thu hồi quyền cho phép.

## 8. Kiến trúc PEP, PDP, PAP, PIP cho Field policy

~~~mermaid
flowchart TD
    A["Client gọi GET/PATCH Employee"] --> B["API/PEP: xác thực principal"]
    B --> C["Resolve resource đúng tenant"]
    C --> D["PDP: quyền object + action"]
    D --> E{"Object Permit?"}
    E -- "Không" --> X["Không đọc/trả/sửa dữ liệu"]
    E -- "Có" --> F["PDP: quyết định theo field"]
    G["PIP: role, membership, status, relation, classification"] --> D
    G --> F
    H["PAP: policy version và guardrails"] --> D
    H --> F
    F --> I{"Field decisions"}
    I --> J["READ: tạo DTO chỉ gồm fields Permit"]
    I --> K["WRITE: reject fields không Permit"]
    J --> L["Response đã lọc"]
    K --> M["UPDATE có điều kiện + audit"]
~~~

**PEP** có thể nằm ở API handler, service layer, GraphQL field resolver, query builder, serializer, worker hoặc ranh giới dữ liệu. **PDP** đánh giá quyền, **PIP** cung cấp thuộc tính, **PAP** quản trị policy có version.

Một hệ thống nhỏ có thể hiện thực logic này bằng hàm trong ứng dụng. Vấn đề không nằm ở số lượng microservice mà ở việc **tất cả đường truy cập đều thực thi cùng chính sách, tại điểm tin cậy**.

### 8.1. Object gate trước field policy

Nếu người gọi không có quyền đối với E-201, không nên tiếp tục trả **displayName** hay **salary** chỉ vì một field rule cho phép một loại trường trong tenant khác. Chỉ những field được thiết kế công khai độc lập mới có thể có policy truy cập riêng; đây phải là **mô hình tài nguyên và API công khai rõ**, không phải bypass ngầm của object gate.

### 8.2. Batch field decisions và version

PDP có thể đánh giá một tập field trong một lần để giảm overhead. Kết quả phải ràng buộc với **subject, action, resource, tenant, field path và policy version**. Không dùng kết quả Permit của E-101.salary cho E-102.salary hoặc cho action salary:export.

## 9. Quy tắc trả dữ liệu: omit, mask, null hay deny?

Một API có bốn cách ứng xử phổ biến khi field không được phép đọc.

| Chiến lược | Ví dụ | Khi phù hợp | Rủi ro |
|---|---|---|---|
| **Omit field** | Không có key salary trong JSON | DTO thay đổi theo quyền, tránh lộ giá trị | Client phải phân biệt missing với null |
| **Mask/redact** | salary: "**REDACTED**" | UI hợp đồng cần chỉ rõ dữ liệu bị che | Dễ nhầm mask với giá trị thật, có thể lộ định dạng/độ dài |
| **Null** | salary: null | Hợp đồng schema cho phép và giải thích được | Null có thể mang nghĩa “chưa có lương”, không phải “bị cấm” |
| **Deny toàn request** | 403 cho yêu cầu chọn salary | Client yêu cầu chính xác field cấm hoặc tài nguyên quá nhạy cảm | Làm mất cả dữ liệu công khai, nhưng rõ ràng về quyền |

Không có lựa chọn áp dụng cho mọi API. Cần xác định **ngữ nghĩa ổn định**: nếu người dùng gọi GET profile mặc định, có thể trả các trường được Permit; nếu người dùng chủ ý yêu cầu **fields=salary**, API có thể trả 403 thay vì lặng lẽ bỏ qua. Với update chứa một trường cấm, nên **từ chối toàn payload** nếu hợp đồng atomic, không âm thầm sửa phần còn lại.

### 9.1. Redaction phải được thực hiện ở server

~~~json
{
  "id": "E-101",
  "displayName": "An",
  "department": "Finance"
}
~~~

Đây là response cho user có quyền chỉ xem danh bạ. **salary, bankAccount và managerNotes không tồn tại trong response**, không bị ẩn bằng CSS sau khi server đã gửi.

Một trường được che bằng chuỗi **REDACTED** vẫn có thể tiết lộ có/không có giá trị; chính sách phải quyết định việc tiết lộ sự tồn tại của trường có được phép không.

### 9.2. Tránh serialized DTO dùng lại không kiểm soát

Các thao tác như **res.json(profileEntity)**, **return ormModel**, GraphQL default resolver hoặc toJSON tự động có thể trả thêm field khi schema/model được mở rộng. Dùng **explicit response projection** hoặc serializer dựa trên field decisions; khi thêm field mới, default là **không public** cho tới khi có policy rõ.

## 10. TypeScript: Field policy cho API đọc

Ví dụ minh họa API **GET /api/employees/:id**. Các nguồn **profileRepo**, **authz**, **audit** là giao diện của hệ thống thật, không phải code tự chạy. Middleware **requireAuthentication** tạo principal đã xác thực và active tenant đã được kiểm tra membership.

~~~ts
type Effect = "Permit" | "Deny" | "Indeterminate";
type ReadField = "displayName" | "department" | "workEmail" |
                 "salary" | "bankAccount" | "managerNotes";

type Principal = {
  userId: string;
  activeTenantId: string;
  enabled: boolean;
};

type EmployeeMeta = {
  id: string;
  tenantId: string;
  userId: string;
  department: string;
  status: "active" | "suspended" | "terminated";
  version: number;
};

type EmployeeRecord = EmployeeMeta & {
  displayName: string;
  workEmail: string;
  salary: number;
  bankAccount: string;
  managerNotes: string;
};

const DEFAULT_READ_FIELDS: readonly ReadField[] = [
  "displayName", "department", "workEmail",
  "salary", "bankAccount", "managerNotes"
];

async function readEmployeeForPrincipal(
  subject: Principal,
  employeeId: string
): Promise<Record<string, unknown> | null> {
  const metadata: EmployeeMeta | null =
    await profileRepo.getMetadataWithinTenant({
      id: employeeId,
      tenantId: subject.activeTenantId
    });
  if (!metadata) return null;

  const objectDecision: Effect = await authz.decideObject({
    subject, action: "employee:read", resource: metadata
  });
  if (objectDecision !== "Permit") {
    // Đường lỗi tạm thời của Indeterminate phải được phân biệt
    // với Deny trong handler production.
    throw new Error("EMPLOYEE_READ_NOT_PERMITTED");
  }

  const fieldDecisions = await authz.decideFields({
    subject, action: "employee.field:read",
    resource: metadata, fieldPaths: DEFAULT_READ_FIELDS
  });

  // Không trả dữ liệu khi không thể đánh giá đầy đủ policy bắt buộc.
  if (DEFAULT_READ_FIELDS.some(
    f => fieldDecisions[f] === "Indeterminate" ||
         fieldDecisions[f] === undefined
  )) {
    throw new Error("FIELD_AUTHORIZATION_UNAVAILABLE");
  }

  // Việc fetch record hoàn chỉnh trong tầng tin cậy cần bảo vệ
  // DB credential, memory, logging và đường serialize.
  const record: EmployeeRecord =
    await profileRepo.getRecordWithinTenant({
      id: employeeId, tenantId: subject.activeTenantId
    });

  const dto: Record<string, unknown> = { id: metadata.id };
  for (const field of DEFAULT_READ_FIELDS) {
    if (fieldDecisions[field] === "Permit") {
      dto[field] = record[field];
    }
  }
  return dto;
}
~~~

**Quan trọng về ví dụ:** Mã này minh họa cách quyết định field và **chỉ serialize field được Permit**. Một triển khai production nên tránh đọc cả bankAccount nếu không cần bằng cách tạo **projection truy vấn từ danh sách field được phép**, nhưng phải thực hiện projection với danh sách cột server kiểm soát, không ghép tên cột do client cung cấp. Nếu object đã thay đổi hoặc quyền bị thu hồi giữa metadata lookup và lấy nội dung, cần snapshot/version fence hoặc kiểm tra lại gần thời điểm trả dữ liệu.

Trong code, **id** cũng là field được giả định có thể trả khi object read được Permit. Nếu ID hoặc metadata cần chính sách riêng, phải bổ sung vào field decisions. **Deny** sẽ làm field bị omit; còn **Indeterminate** dẫn đến lỗi, không tự trở thành Permit.

### 10.1. Xử lý HTTP có ý nghĩa

Một handler nên phân biệt:

- Object không tồn tại trong scope: 404.
- Object Deny: 403 hoặc 404 theo policy che sự tồn tại.
- Field bị Deny trong response mặc định: omit/mask theo hợp đồng.
- PDP/PIP lỗi hoặc kết quả Indeterminate: không trả field; thường 503 theo contract.
- Thành công: trả DTO chỉ gồm field được phép.

Mã minh họa bên trên gộp lỗi object vào exception để ngắn gọn; production nên dùng typed decisions/errors và không vô tình trả 500 hay rò rỉ reason code cho caller.

### 10.2. Không quyết định bằng field do client tự quảng cáo

Client có thể gửi **?fields=salary,bankAccount**. Backend phải parse danh sách field theo schema, kiểm tra **read permission của từng field**, rồi mới query/serialize. Query projection không phải chứng cứ quyền.

## 11. TypeScript: Chặn mass assignment khi PATCH

Giả sử endpoint chỉ cho sửa hai field **displayName** và **workEmail** trong luồng thông thường; còn salary, bankAccount, tenantId, isTenantAdmin cần workflow riêng.

Một cách tiếp cận an toàn là dùng **allowlist cố định** và từ chối **toàn bộ payload** nếu có field lạ hoặc field không được phép. Không sử dụng **Object.assign(employee, req.body)** hoặc **ORM.update({data: req.body})**.

~~~ts
type EditableField = "displayName" | "workEmail";
const EDITABLE_FIELDS = new Set<string>([
  "displayName", "workEmail"
]);

type ValidatedPatch = Partial<Record<EditableField, string>>;

function parsePatch(body: unknown): ValidatedPatch | null {
  if (!body || typeof body !== "object" || Array.isArray(body) ||
      Object.getPrototypeOf(body) !== Object.prototype) {
    return null;
  }

  const input = body as Record<string, unknown>;
  const keys = Object.keys(input);
  if (keys.length === 0 || keys.length > 2) return null;

  const patch: ValidatedPatch = {};
  for (const key of keys) {
    if (!EDITABLE_FIELDS.has(key)) return null;
    const value = input[key];
    if (typeof value !== "string" ||
        value.length < 1 || value.length > 200) return null;
    if (key === "displayName") patch.displayName = value;
    if (key === "workEmail") patch.workEmail = value;
  }
  return patch;
}

app.patch(
  "/api/employees/:id",
  requireAuthentication,
  async (req, res) => {
    const subject = req.principal as Principal;
    const patch = parsePatch(req.body);
    if (!patch) {
      return res.status(422).json({ code: "INVALID_FIELDS" });
    }

    const employee = await profileRepo.getMetadataWithinTenant({
      id: req.params.id,
      tenantId: subject.activeTenantId
    });
    if (!employee) return res.sendStatus(404);

    try {
      const objectEffect: Effect = await authz.decideObject({
        subject, action: "employee:update", resource: employee
      });
      if (objectEffect === "Deny") return res.sendStatus(403);
      if (objectEffect !== "Permit") {
        return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
      }

      for (const field of Object.keys(patch) as EditableField[]) {
        const effect: Effect = await authz.decideField({
          subject, action: "employee.field:update",
          resource: employee, fieldPath: field,
          proposedValue: patch[field]
        });
        if (effect === "Deny") return res.sendStatus(403);
        if (effect !== "Permit") {
          return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
        }
      }
    } catch {
      return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
    }

    // Repo chỉ cập nhật cột trong allowlist, dùng parameter binding
    // và điều kiện tenant, trạng thái, phiên bản.
    const changed = await profileRepo.updateAllowedFields({
      id: employee.id,
      tenantId: employee.tenantId,
      expectedVersion: employee.version,
      patch
    });
    if (!changed) {
      return res.status(409).json({ code: "STATE_CHANGED" });
    }
    return res.status(204).send();
  }
);
~~~

**Giới hạn của ví dụ:** Hàm **parsePatch** kiểm tra kiểu và độ dài tối thiểu; production cần validate email, normalize dữ liệu theo nghiệp vụ và xử lý Unicode/canonicalization khi cần. **updateAllowedFields** phải ánh xạ các key sang tên cột cố định được lập trình sẵn, không tự nối tên cột từ input. Những trường khác như salary phải có **endpoint/workflow riêng** với permission, approval và transaction tương ứng; không mở bằng cách sửa EDITABLE_FIELDS mà quên policy.

### 11.1. Payload có field cấm phải không gây side effect

~~~json
{
  "displayName": "Bình M.",
  "tenantId": "T-BETA",
  "isTenantAdmin": true
}
~~~

Trong ví dụ, **toàn payload bị reject**. Không được âm thầm cập nhật displayName trước rồi mới phát hiện tenantId trái quyền. Nếu sản phẩm hỗ trợ partial success theo field, phải có hợp đồng riêng, audit theo field và bảo đảm không có field cấm được ghi.

### 11.2. Create khác update

Một field như **createdBy**, **tenantId** hoặc **createdAt** thường được **server gán khi tạo** và không cho client điều khiển. Permission **employee:create** không tự cấp quyền gửi mọi field trong POST. Đối với PATCH, cần phân biệt **replace**, **remove/unset**, **append** và các thao tác đặc thù trên mảng/JSON nested nếu chúng có ngữ nghĩa bảo mật khác nhau.

## 12. SQL và database column privileges

Field policy được thực thi chủ yếu ở tầng nghiệp vụ, nhưng database có thể cung cấp lớp phòng thủ bổ sung.

### 12.1. Truy vấn chỉ chọn cột cần thiết

~~~sql
-- Ví dụ: endpoint danh bạ chỉ trả field không nhạy cảm
-- và đã được server cấp quyền ở phạm vi object tương ứng.
SELECT e.id, e.display_name, e.department
FROM employee_profiles AS e
WHERE e.tenant_id = :verified_tenant_id
  AND e.id = :employee_id;
~~~

Một query **SELECT \*** rồi trả ORM entity là đường tạo excessive data exposure khi bảng thêm cột mới. Sử dụng explicit projection giảm nguy cơ lộ ngoài ý muốn nhưng **vẫn cần authorization** cho object và field.

### 12.2. GRANT cột ở PostgreSQL

~~~sql
-- Minh họa cấp SELECT trên những cột không nhạy cảm
-- cho một DB role tách biệt chỉ phục vụ danh bạ.
GRANT SELECT (id, tenant_id, display_name, department)
ON TABLE employee_profiles
TO directory_reader;

-- Không cấp SELECT toàn bảng hoặc salary/bank_account
-- cho directory_reader nếu không có nhu cầu.
~~~

**Giới hạn quan trọng:** Quyền cấp cột không thay thế kiểm tra hàng/tenant hoặc object-level. Nếu tất cả request ứng dụng dùng chung một DB role có thể đọc salary, không thể dựa riêng vào DB GRANT để xác định người dùng cuối có quyền salary hay không. Cần policy tại API/service và giới hạn credential theo workload.

### 12.3. VIEW và Row-Level Security

Một view **employee_directory** chỉ chiếu id, display_name, department có thể giúp tách dữ liệu danh bạ khỏi dữ liệu payroll. **Row-Level Security (RLS)** kiểm soát hàng; **column privileges/view** kiểm soát cột. Chúng bổ sung cho field policy nghiệp vụ, đặc biệt khi có nhiều loại người dùng và workload.

Chú ý:

- Role có quyền bypass hoặc sở hữu bảng có thể có hành vi RLS đặc biệt.
- View cần kiểm tra cơ chế owner/invoker, schema/search_path và quyền nguồn theo phiên bản DB sử dụng.
- Cơ chế tenant bằng biến session không tự bảo vệ được nếu kẻ tấn công có thể chạy SQL tùy ý bằng chính database credential đó.
- Một field policy có điều kiện theo **purpose**, **owner** hoặc **workflow** không nhất thiết biểu diễn đầy đủ chỉ bằng GRANT cột.

### 12.4. Field update phải giới hạn cả cột và hàng

~~~sql
UPDATE employee_profiles
SET display_name = :validated_display_name,
    version = version + 1
WHERE id = :employee_id
  AND tenant_id = :verified_tenant_id
  AND status = 'active'
  AND version = :expected_version
RETURNING id, version;
~~~

Câu SQL chỉ là minh họa cho việc cập nhật **display_name**. Caller vẫn cần Permit **employee:update** và **employee.field:displayName:update**, kiểm tra quan hệ/owner khi policy yêu cầu. Nếu count hàng cập nhật bằng 0, không báo thành công; xử lý conflict hoặc Deny theo hợp đồng.

## 13. GraphQL field authorization

GraphQL giúp client tự chọn trường, do đó đặc biệt dễ lộ thông tin nếu object resolver trả model có dữ liệu nhạy cảm và default resolver tự đọc property.

~~~graphql
query {
  employee(id: "E-102") {
    id
    displayName
    salary
    compensation {
      bankAccount
    }
  }
}
~~~

Một request trên có thể hợp lệ ở mức **employee:read** nhưng thiếu quyền đọc salary hoặc bankAccount. Quy trình cần đảm bảo:

1. Resolver object xác minh principal, tenant và quyền đối tượng.
2. Resolver cho **salary** kiểm tra quyền field hoặc dùng dữ liệu đã được chọn lọc theo quyết định.
3. Nested field **compensation.bankAccount** có policy riêng.
4. Alias, fragment, interface, union, node(id) và query batch không tạo đường bypass.
5. Field bị từ chối trả lỗi/null theo GraphQL schema contract mà không đưa giá trị nhạy cảm vào extensions/log.
6. DataLoader/cache không dùng response nhạy cảm của principal trước cho principal sau.

### 13.1. Alias không tạo permission

~~~graphql
query {
  employee(id: "E-102") {
    publicName: displayName
    hiddenValue: salary
  }
}
~~~

Dù client đổi alias **hiddenValue**, field gốc vẫn là **salary**. Field policy phải dựa trên **schema field identity/canonical field path**, không trên tên alias trong response.

### 13.2. Nullable và non-null fields

Trong GraphQL, resolver Deny có thể trả null và lỗi theo hợp đồng, nhưng nếu field khai báo non-null, lỗi có thể lan lên object/parent. Thiết kế schema cho field nhạy cảm cần xét authorization và null propagation; không để default serialization trả giá trị thật rồi cố che ở client.

### 13.3. Introspection không phải cơ chế bảo mật

Việc bật/tắt introspection không thay thế authorization trên từng field. Người dùng có thể biết tên field qua nhiều nguồn; **biết tên salary không được làm nó đọc được**. Cần test resolver và các đường data fetching thực sự.

## 14. Filter, sort, search và inference attacks

Một lỗi khó nhận ra: API đã omit salary khỏi response nhưng vẫn cho user lọc theo salary:

~~~http
GET /api/employees?salaryGreaterThan=100000 HTTP/1.1
Authorization: Bearer <TEST_TOKEN>
~~~

Nếu response trả chính xác các employee matching điều kiện, user có thể suy ra salary nằm trên/dưới một ngưỡng dù không được đọc giá trị. Thực hiện nhiều truy vấn threshold có thể tiết lộ khoảng giá trị.

Tương tự:

- **sort=salary** tiết lộ thứ tự tương đối.
- **countBySalaryBand** có thể tiết lộ phân bố hoặc trường hợp cá biệt.
- **search=secret phrase** trên managerNotes tiết lộ tồn tại nội dung nhạy cảm.
- **autocomplete** có thể đưa snippet từ field cấm.
- **facet/aggregation** có thể lộ số lượng đối tượng thuộc nhóm nhạy cảm.

### 14.1. Query policy riêng

Có thể tách các quyền:

| Quyền | Hành vi |
|---|---|
| salary:read | Đọc salary trực tiếp |
| salary:filter | Sử dụng điều kiện lọc trên salary |
| salary:sort | Sắp xếp theo salary |
| salary:aggregate | Tính số liệu tổng hợp theo salary |
| salary:export | Xuất salary |
| salary:update | Thay đổi salary |

Không nhất thiết mỗi hành động cần một permission code vật lý, nhưng policy phải quyết định được. Hạn chế phép suy luận bằng minimum group size, aggregation policy, rate limits hoặc cơ chế bảo vệ riêng khi threat model yêu cầu; **rate limiting không thay thế authorization**.

### 14.2. Collection scope trước khi dùng field

Một user có quyền lọc **department** vẫn chỉ được xem kết quả trong tenant và tập object được cấp quyền. Không tính COUNT toàn hệ thống trước rồi chỉ lọc item hiển thị. Query planner và search index phải áp dụng **row visibility + field query policy** trước khi tiết lộ kết quả.

## 15. Export, batch, background job và file dẫn xuất

Một API export có thể tạo CSV chứa nhiều hồ sơ, không chỉ trả một JSON.

~~~text
id,displayName,department,salary,bankAccount
E-101,An,Finance,42000,EXAMPLE-ACCOUNT-001
E-102,Bình,Engineering,51000,EXAMPLE-ACCOUNT-002
~~~

Với user chỉ có quyền danh bạ, file này là **rò rỉ field-level** dù API danh bạ chính đã bỏ salary và bankAccount.

Quy trình export an toàn:

1. Kiểm tra **function-level permission** (employee:export) theo tenant/workflow.
2. Tạo **row visibility scope** và xác định collection phù hợp.
3. Kiểm tra **field export policy** cho từng cột và trường hợp cần thiết theo item.
4. Tạo tập cột được phép **ở server**, không tin danh sách cột do client chọn là quyền.
5. Worker xác minh job, delegation, tenant và policy/version hiện hành theo hợp đồng.
6. File kết quả phải có quyền truy cập, thời hạn, audit và cách thu hồi riêng.
7. Không đưa field cấm vào file, log, metadata, preview hoặc download link.

### 15.1. Bulk update cũng cần field-level check

Một batch PATCH có thể chứa nhiều nhân viên và nhiều trường khác nhau. Server phải kiểm tra **từng object và từng field được yêu cầu sửa**. Với all-or-nothing, một field cấm có thể khiến **toàn batch không ghi gì**. Với partial success, cần ghi rõ item/field nào được xử lý và không tiết lộ metadata ngoài scope.

### 15.2. Import không được tự cấp quyền

Import CSV gồm field **role**, **salary**, **tenantId** hay **isAdmin** phải được kiểm tra policy đặc biệt. Chỉ có quyền **employee:import** không tự cấp quyền sửa mọi field; cần role assignment, target role allowlist và approval nếu có.

### 15.3. Worker credential rộng không phải quyền của người dùng

Một worker có quyền SELECT payroll table có thể cần thiết về mặt kỹ thuật, nhưng nó không tự được xuất tất cả lương cho caller bất kỳ. Worker phải áp dụng phạm vi job và field policy, hoặc được tách thành workload chỉ phục vụ một chức năng có kiểm soát.

## 16. Trường dẫn xuất và truyền dữ liệu ra ngoài

Field policy phải xét **derived fields**: giá trị không trực tiếp là cột nhạy cảm nhưng được tính từ cột đó.

Ví dụ:

~~~json
{
  "salary": null,
  "isHighIncome": true,
  "salaryBand": "100k+"
}
~~~

Ẩn salary nhưng trả **isHighIncome** và **salaryBand** có thể làm lộ thông tin chính sách muốn giữ kín. Derived field cần permission/classification riêng, hoặc policy chấp nhận rõ phép công bố dữ liệu tổng hợp.

Các kênh thường bị bỏ sót:

- Email template và thông báo push.
- Logs, traces, APM attributes và error reports.
- Cache object, CDN, shared memory hoặc Redis.
- GraphQL error extensions.
- SSR HTML, hydration JSON, frontend state, browser storage.
- BI dashboard, search index, event stream, audit export.
- Webhook outbound và integration payload.
- CSV, PDF, file tạm, object-storage metadata và signed URLs.

**Trường nhạy cảm đã xuất hiện ở kênh không tin cậy vẫn là exposure**, dù API chính có field policy đúng.

### 16.1. Data minimization

Nên giảm tối đa việc tải, giữ và chuyển field mà workflow không cần. Không log salary hay bankAccount chỉ để debug một lỗi không liên quan. Khi cần dữ liệu audit, ưu tiên mã quyết định, field path, version, actor và các tham chiếu được bảo vệ thay vì toàn bộ giá trị.

## 17. Caching và quyền thay đổi

Field policy có thể thay đổi theo thời gian:

- User bị thu hồi role hoặc rời tenant.
- HRReader không còn được giao nhiệm vụ payroll.
- Employee chuyển department, thay owner hoặc trạng thái.
- Field classification tăng mức nhạy cảm.
- PAP phát hành policy v9 với rule Deny mới.
- Một export job chạy sau khi quyền được thu hồi.

### 17.1. Cache cần ràng buộc field set và principal

Không cache toàn bộ EmployeeProfile (bao gồm salary) theo **employeeId** rồi trả lại cho người khác. Một khóa quyết định/response phù hợp có thể xét:

~~~text
principalId + tenantId + resourceId + action +
requestedFieldSet + object/attributeVersion + policyVersion +
relevantContext
~~~

Ngay cả khi key đúng, permission vẫn có thể bị thu hồi. Cần TTL, cache invalidation, version fence hoặc **không cache** dữ liệu nhạy cảm theo threat model.

### 17.2. HTTP caching và SSR

Response riêng tư nên có HTTP cache policy phù hợp, ví dụ **Cache-Control: private, no-store** khi yêu cầu không lưu cache. Không để CDN/shared cache phục vụ response chứa salary của HR cho người dùng Viewer. Nếu sử dụng server rendering, phải áp dụng field policy **trước khi serialize HTML/hydration state**.

### 17.3. Field policy version drift

PDP-A dùng policy v9 đã cấm salary:read nhưng PDP-B còn v8 cho Permit. Với field nhạy cảm, PEP có thể yêu cầu **minimum policy version**, từ chối quyết định cũ và ghi nhận drift. Không chọn kết quả cho phép chỉ vì một replica trả Permit.

### 17.4. Attribute freshness

Các thuộc tính như role, tenant membership, classification và object status phải đáp ứng freshness contract. Nếu không biết nguồn dữ liệu có còn hiệu lực, không dùng cached Permit ngoài giới hạn được thiết kế.

## 18. TOCTOU: quyết định field và thao tác ghi

Một request PATCH có thể được Permit khi employee status=active, nhưng tài khoản đã chuyển suspended trước thời điểm ghi. Một request khác có thể thay owner hoặc tăng version của hồ sơ.

Đối với thao tác ghi, cần:

- Xác định các điều kiện authorization dựa trên trạng thái có thể đổi.
- Dùng transaction hoặc **UPDATE có điều kiện** với tenant/status/version.
- Không dùng field permission cũ sau khi role/membership bị thu hồi ngoài freshness contract.
- Nếu cần kiểm tra quan hệ từ hệ thống khác, thiết kế reauthorization/version fence gần điểm commit.
- Chỉ báo thành công khi số bản ghi cập nhật và audit thực sự phù hợp hợp đồng.

~~~mermaid
sequenceDiagram
    participant API as API/PEP
    participant PDP as PDP
    participant DB as Employee DB
    participant W as Workflow khác

    API->>DB: Đọc E-101 status=active, version=5
    API->>PDP: employee.field:displayName:update
    PDP-->>API: Permit
    W->>DB: E-101 chuyển suspended, version=6
    DB-->>W: Committed
    API->>DB: UPDATE WHERE version=5 AND status=active
    DB-->>API: 0 rows / conflict
~~~

**Optimistic concurrency không tự giải quyết việc membership hoặc quyền từ IAM bị thu hồi** khi nguồn quyền nằm ngoài database. Cần thiết kế riêng cho các thay đổi quyền có yêu cầu hiệu lực tức thời.

## 19. Fail closed: thiếu attribute hoặc PDP/PIP gặp lỗi

| Tình huống | Ngữ nghĩa | Hành vi PEP |
|---|---|---|
| Field Permit hợp lệ | Policy cho phép action trên field cụ thể | Có thể đọc/ghi field trong phạm vi đó |
| Field Deny | Policy từ chối | Không đọc/ghi field |
| NotApplicable | Không có rule grant phù hợp | Default deny cho field |
| Indeterminate | Thiếu dữ liệu, policy lỗi hoặc không đánh giá được | Không Permit; phản hồi/omit theo hợp đồng fail-safe |
| PDP/PIP unavailable | Không có quyết định đáng tin | Không xuất/ghi field; thường lỗi tạm thời |
| Policy version quá cũ | Quyết định không đáp ứng mức hiệu lực tối thiểu | Không chấp nhận Permit |
| Trạng thái object đổi lúc ghi | Quyết định dựa trên metadata cũ | Conditional write/transaction chặn |

**Fail closed** ở field-level có nghĩa không để field nhạy cảm đi qua ranh giới bảo vệ hoặc bị sửa khi chưa có Permit hợp lệ. Hệ thống có thể được thiết kế trả các field công khai còn lại khi một field không có quyền, nhưng **không được âm thầm coi Indeterminate thành Deny hợp lệ rồi tuyên bố yêu cầu thành công nếu hợp đồng yêu cầu tính đầy đủ**.

### 19.1. Tránh lỗi rò rỉ qua error message

Không trả stack trace hoặc message như **salary access denied for user U-17 because employee E-201 is in T-BETA and salary=...**. Response công khai nên dùng mã lỗi chung; audit nội bộ ghi reason code với quyền đọc phù hợp.

## 20. Audit và quan sát Field policy

Một hệ thống có field-level authorization nên audit cả **thay đổi policy** và **quyết định runtime**.

| Trường audit | Ví dụ | Mục đích |
|---|---|---|
| actorId / actorType | U-34 / user | Chủ thể đã xác thực |
| action | employee.field:read | Hành động |
| resourceType/resourceId | EmployeeProfile/E-102 | Resource |
| fieldPath | salary | Field được yêu cầu |
| verifiedTenantId | T-ALPHA | Phạm vi đã xác minh |
| decision | Deny | Permit/Deny/Indeterminate |
| reasonCode | NO_SALARY_READ_GRANT | Giải thích nội bộ |
| policyVersion | v9 | Chính sách thực sự áp dụng |
| attributeVersion | membership v42 | Nguồn dữ liệu quan trọng |
| requestId | req-field-901 | Correlation |
| enforcementOutcome | OMITTED/BLOCKED | Field có bị lộ hoặc cập nhật không |

Ví dụ:

~~~json
{
  "requestId": "req-field-901",
  "actorId": "U-17",
  "action": "employee.field:read",
  "resourceType": "EmployeeProfile",
  "resourceId": "E-102",
  "fieldPath": "salary",
  "verifiedTenantId": "T-ALPHA",
  "decision": "Deny",
  "reasonCode": "NO_SALARY_READ_GRANT",
  "policyVersion": "v9",
  "enforcementOutcome": "OMITTED"
}
~~~

**Không cần log giá trị salary hoặc bankAccount** để chứng minh Deny. Log cần giới hạn truy cập, thời gian lưu, tránh metadata nhạy cảm bị công khai. Khi field policy được sửa, lưu **old/new version, diff permission, actor, reviewer, approval và scope**.

### 20.1. Metric hữu ích

- Số quyết định field Permit/Deny/Indeterminate theo action và resource type.
- Số payload update bị từ chối vì field lạ hoặc field cấm.
- Tỷ lệ response thiếu field theo hợp đồng và lý do.
- Số lần yêu cầu filter/sort/export trên field nhạy cảm.
- Tỷ lệ lỗi PDP/PIP, policy version drift và stale permission.
- Số lần có side effect sau Deny được test phát hiện (mục tiêu: 0).
- Số job export bị chặn và số cột đã được kiểm soát theo policy.

Không tự kết luận một người cố tấn công chỉ vì có Deny; cần xem workflow, context và hành vi bất thường.

## 21. Những lỗi Field policy thường gặp

### Lỗi A: Frontend ẩn field nhưng backend vẫn gửi giá trị

~~~ts
// SAI: Trả toàn bộ ORM entity rồi dùng UI giấu salary.
res.json(employee);
~~~

**Sửa:** Serializer/DTO tại server chỉ chiếu những field được Permit.

### Lỗi B: Object read được Permit thì tất cả field đều được đọc

Một user có employee:read không tự có salary:read hoặc bankAccount:read. Cần field policy riêng cho những trường nhạy cảm.

### Lỗi C: Mass assignment khi update

~~~ts
// SAI: Body do client điều khiển có thể chứa ownerId,
// tenantId, role hoặc isTenantAdmin.
await db.employees.update(req.params.id, req.body);
~~~

**Sửa:** Validate schema, reject unknown fields, kiểm tra mỗi field và dùng update projection/allowlist ở repository.

### Lỗi D: Chỉ kiểm tra field name, quên object và tenant

HRReader của T-ALPHA có salary:read nhưng xem E-201 thuộc T-BETA. **Sửa:** Object/tenant gate phải được kiểm tra trước field policy.

### Lỗi E: Grant đọc bị dùng làm quyền ghi

User được xem workEmail nhưng không có permission sửa nó; API vẫn nhận PATCH. **Sửa:** Tách action **read/update/delete/unset**.

### Lỗi F: GraphQL default resolver đưa field ra ngoài

Resolver root bảo vệ object nhưng salary được tự resolve. **Sửa:** Field resolvers hoặc projection được kiểm soát theo policy.

### Lỗi G: Che salary nhưng cho lọc/sort theo salary

Caller suy ra mức lương qua số lượng hoặc thứ tự. **Sửa:** Có query policy cho field nhạy cảm.

### Lỗi H: CSV/BI/webhook có cột nhạy cảm

API JSON đã lọc nhưng export dùng SELECT * hoặc mapping khác. **Sửa:** Dùng field decisions cho mọi output channel.

### Lỗi I: JSON Patch bypass field allowlist

PATCH dạng object bị kiểm tra nhưng path **/security/isTenantAdmin** trong JSON Patch được xử lý bởi thư viện tổng quát. **Sửa:** Canonicalize/validate từng operation và field path.

### Lỗi J: Cached response được chia sẻ giữa role/tenant

HR nhận response có salary rồi CDN trả cho Viewer. **Sửa:** HTTP cache policy, key theo principal/scope/field set và không cache dữ liệu cực nhạy cảm nếu không bảo đảm.

### Lỗi K: Null và redaction bị hiểu nhầm

Client coi salary:null là “nhân viên chưa có lương”, dù thực chất không có quyền. **Sửa:** Hợp đồng phân biệt null/missing/redacted phù hợp.

### Lỗi L: Thêm field mới tự được serialize

ORM entity tăng thuộc tính **nationalId**; API mặc định trả toàn bộ object. **Sửa:** Schema response default deny và test khi thêm field.

### Lỗi M: Không kiểm tra side effect sau Deny

Server trả 403 nhưng đã update displayName trước khi phát hiện payload còn salary. **Sửa:** Validate và authorize toàn payload trước transaction/cập nhật.

### Lỗi N: Dữ liệu dẫn xuất làm lộ giá trị cấm

Field salary ẩn nhưng **salaryBand**, **isHighIncome** được trả. **Sửa:** Classify và kiểm soát field dẫn xuất.

## 22. Ma trận kiểm thử Field policy

Giả sử hai tenant T-ALPHA và T-BETA, các profile E-101/E-102/E-201; User U-17 là EmployeeViewer, U-34 là HRReader đúng T-ALPHA, U-90 là PayrollOperator đúng T-BETA. Có role quản lý với quyền sửa displayName theo assignment và policy nhưng không có salary:update. Tài liệu test dùng dữ liệu giả.

| # | Tình huống kiểm thử | Kết quả mong đợi |
|---|---|---|
| 1 | User không xác thực GET E-101 | Không trả dữ liệu bảo vệ, AuthN phù hợp |
| 2 | U-17 đọc E-101 có object read | Chỉ trả field được cấp |
| 3 | U-17 gọi E-102.salary trực tiếp | Không trả salary nếu không có grant |
| 4 | HRReader U-34 đọc E-102.salary đúng workflow | Có thể Permit nếu policy và scope thỏa |
| 5 | U-34 thử đọc E-201.salary của T-BETA | Deny trước field data |
| 6 | U-17 có read displayName nhưng không có salary:read | DTO bỏ salary |
| 7 | User có salary:read nhưng thiếu employee:read trên E-102 | Không tự vượt object gate |
| 8 | GET profile trả toàn bộ ORM entity | Test fail nếu xuất field không Permit |
| 9 | UI CSS ẩn bankAccount nhưng JSON vẫn có | Test fail vì data exposure |
| 10 | GET ?fields=salary khi thiếu quyền | Reject/omit theo hợp đồng, không giá trị |
| 11 | GET ?fields=displayName,salary khi salary bị cấm | Phản hồi đúng contract, không lộ salary |
| 12 | GET field nested compensation.bankAccount | Kiểm tra đúng nested path |
| 13 | GraphQL alias hiddenValue:salary | Không bypass policy |
| 14 | GraphQL fragment chứa salary | Không bypass field resolver |
| 15 | GraphQL node(id) trả salary qua đường khác | Cùng policy |
| 16 | GraphQL nested compensation.bankAccount | Không đọc qua resolver con nếu thiếu quyền |
| 17 | GraphQL non-null field bị Deny | Không lộ data; null/error propagation hợp đồng |
| 18 | DataLoader dùng cache giữa U-34 và U-17 | Không tái sử dụng salary ngoài scope |
| 19 | User read workEmail nhưng PATCH không có update grant | Deny, dữ liệu không đổi |
| 20 | Manager sửa displayName đúng quyền | Chỉ cập nhật field đó |
| 21 | Manager gửi displayName và salary trong một PATCH | Atomic reject, không sửa cả displayName |
| 22 | Client gửi tenantId=T-BETA | Không chuyển tenant của resource |
| 23 | Client gửi isTenantAdmin=true | Không nâng quyền |
| 24 | Client gửi __proto__ hoặc unknown property | Reject, không ghi |
| 25 | JSON Patch replace /security/isTenantAdmin | Deny |
| 26 | JSON Patch remove /compensation/salary | Deny nếu thiếu quyền remove |
| 27 | Client gửi nested object chứa field cấm | Không bypass bằng nesting |
| 28 | Client gửi array/map field path bất thường | Parser/canonicalization từ chối |
| 29 | Update đúng field nhưng resource thuộc tenant khác | Deny |
| 30 | Object chuyển status sau field Permit | Conditional UPDATE không ghi sai |
| 31 | Role update bị revoke trước request | Không sử dụng cached Permit quá hạn |
| 32 | PDP/PIP unavailable khi quyết định salary:read | Không trả salary, lỗi an toàn |
| 33 | Indeterminate do thiếu classification | Không tự Permit |
| 34 | PDP trả Permit field từ policy quá cũ | Version fence chặn theo contract |
| 35 | User sort=salary khi không có sort permission | Deny hoặc chặn query |
| 36 | User filter salaryGreaterThan nhiều lần | Không suy luận qua filter chưa được cấp |
| 37 | COUNT/facet theo salary vượt scope | Không tiết lộ thống kê ngoài quyền |
| 38 | Search index có snippet managerNotes | Không trả snippet trái quyền |
| 39 | Export CSV có salary nhưng user chỉ có directory read | Không xuất salary |
| 40 | Export qua worker dùng credential rộng | Áp dụng job scope và field export policy |
| 41 | Job download ID của user khác | Không đọc file kết quả ngoài quyền |
| 42 | Batch update gồm một field cấm | All-or-nothing/partial đúng hợp đồng |
| 43 | Import hồ sơ có salary/role target nhạy cảm | Không gán field ngoài quyền |
| 44 | SSR HTML/hydration chứa bankAccount | Test fail nếu user thiếu quyền |
| 45 | Shared CDN cache chứa salary từ response HR | Không phục vụ Viewer |
| 46 | Notification/webhook chứa salary ngoài field policy | Test phát hiện lộ kênh phụ |
| 47 | Response có isHighIncome làm lộ salary | Derived field policy được áp dụng |
| 48 | API trả 403 nhưng DB salary đã đổi | Test fail: side effect trái phép |
| 49 | Audit Deny salary:read | Có actor/action/object/field/version, không có giá trị salary |
| 50 | Thêm field nationalId mới vào ORM | Không xuất tự động khi chưa có policy/schema |
| 51 | User dùng quyền read salary để gọi export salary | Export bị kiểm tra permission riêng |
| 52 | User được update lastSyncAt qua worker | Không tự có quyền read toàn profile |

### 22.1. Kiểm thử theo ba tầng

- **Function-level:** Caller có quyền gọi API GET/PATCH/export/query cụ thể không?
- **Object-level:** Caller có quyền đối với đúng E-101/E-102/E-201 và tenant không?
- **Field-level:** Caller được đọc/sửa những field nào, qua cách biểu diễn và kênh nào?

Một test field policy không thể chỉ assert **HTTP 403**: nó phải kiểm tra **JSON payload, nested field, dữ liệu trong DB, CSV, job queue, SSR, cache, log và audit**. Không có Permit cho một field phải đồng nghĩa trường đó không được lộ hoặc bị sửa.

### 22.2. Ví dụ integration test

~~~ts
describe("Employee field policy", () => {
  it("does not expose salary to directory viewer", async () => {
    const response = await request(app)
      .get("/api/employees/E-102")
      .set("Authorization", "Bearer TEST_TOKEN_U17");

    expect(response.status).toBe(200);
    expect(response.body).not.toHaveProperty("salary");
    expect(response.body).not.toHaveProperty("bankAccount");
  });

  it("rejects mass-assignment payload atomically", async () => {
    const before = await testDb.getEmployee("E-101");

    const response = await request(app)
      .patch("/api/employees/E-101")
      .set("Authorization", "Bearer TEST_TOKEN_MANAGER")
      .send({
        displayName: "Updated name",
        isTenantAdmin: true
      });

    expect([403, 422]).toContain(response.status);
    const after = await testDb.getEmployee("E-101");
    expect(after.displayName).toBe(before.displayName);
    expect(after.isTenantAdmin).toBe(before.isTenantAdmin);
  });

  it("does not allow cross-tenant field access", async () => {
    const response = await request(app)
      .get("/api/employees/E-201")
      .set("Authorization", "Bearer TEST_TOKEN_HR_ALPHA");

    expect([403, 404]).toContain(response.status);
    expect(response.text).not.toContain("PRIVATE_SALARY_E201");
  });
});
~~~

Các token chỉ là placeholder của fixture test. Trường **salary** không có trong response là kỳ vọng của chính sách ví dụ; ứng dụng dùng mask/null thay vì omit phải thay assertion theo hợp đồng, nhưng tuyệt đối không để giá trị thật lộ ra.

## 23. Bài tập tình huống

Một SaaS nhân sự có bảng **employee_profiles** gồm id, tenant_id, display_name, work_email, salary, bank_account, manager_notes, is_tenant_admin. Frontend hiển thị:

- Nhân viên xem tên/phòng ban.
- HR đọc salary theo nhiệm vụ.
- Payroll đọc bankAccount.
- Manager sửa displayName.

Đội phát triển xây API:

~~~ts
app.get("/api/employees/:id", requireAuthentication,
  async (req, res) => {
    const employee = await db.employees.findById(req.params.id);
    res.json(employee);
  }
);

app.patch("/api/employees/:id", requireAuthentication,
  async (req, res) => {
    await db.employees.update(req.params.id, req.body);
    res.sendStatus(204);
  }
);
~~~

UI dùng CSS ẩn salary và bankAccount với người không có role HR/Payroll. Hệ thống có hai tenant và một GraphQL endpoint dùng model EmployeeProfile tương tự.

**Câu hỏi:**

1. Hãy xác định tối thiểu tám vấn đề về object-level và field-level authorization.
2. Thiết kế permission map cho **read**, **update**, **export** trên displayName, salary và bankAccount.
3. Viết nguyên tắc lấy tenant và object metadata từ nguồn server tin cậy.
4. Đề xuất chiến lược serializer/DTO khi user thiếu salary:read.
5. Thiết kế validation cho PATCH nếu body chứa displayName và isTenantAdmin.
6. Đề xuất cách bảo vệ GraphQL salary/nested bankAccount và alias.
7. Người không được đọc salary có được filter/sort theo salary không? Cần xem xét rủi ro gì?
8. Nếu HR bị thu hồi quyền giữa lúc tạo export và lúc worker chạy, hệ thống phải làm gì?
9. Đề xuất ít nhất sáu test âm tính và nêu cách chứng minh **không có side effect**.

### Gợi ý giải quyết

**1. Vấn đề:** Chỉ AuthN; không xác minh tenant; không kiểm tra object; GET trả toàn entity; UI che sau khi dữ liệu đã tới; PATCH nhận toàn body; có thể đổi isTenantAdmin, salary, owner/tenant; không kiểm tra role/field action; thiếu transaction/concurrency; GraphQL có đường bypass; chưa bảo vệ export/cache/audit.

**2. Permission map:** Mỗi field có read và update riêng, export riêng nếu nghiệp vụ cần. Manager có thể update displayName theo object scope; HR salary:read theo tenant/nhiệm vụ; Payroll bankAccount:read trong workflow phù hợp; không role nào có quyền update trường bảo mật chung nếu chưa được cấp rõ.

**3. Tenant/source:** Lấy principal qua AuthN, xác minh tenant membership, truy vấn profile theo ID + verified tenant, lấy owner/status từ DB và role assignment từ IAM/PIP.

**4. Serializer:** DTO explicit chỉ thêm field được Permit; một lựa chọn là omit salary và bankAccount; không trả full object rồi ẩn CSS.

**5. PATCH:** Reject unknown/forbidden field trước khi update; nếu payload có isTenantAdmin thì toàn request thất bại theo atomic contract; không update displayName trước rồi mới trả lỗi.

**6. GraphQL:** Resolver object và từng field nhạy cảm, nested, alias/fragment/node/batch dùng cùng policy. Không dùng default resolver để lộ value.

**7. Query inference:** Filter/sort có thể tiết lộ salary qua thứ tự/số lượng; cần field query permission hoặc giới hạn thống kê được phê duyệt.

**8. Async:** Worker kiểm tra job identity, tenant, field export permission và revocation theo hợp đồng tại thời điểm thực thi; không xuất file dựa trên cached Permit cũ ngoài hạn.

**9. Tests:** Cross-tenant GET, Viewer GET salary, PATCH isTenantAdmin, PATCH hỗn hợp, GraphQL alias salary, export CSV salary, filter salary, stale cache, SSR leakage và bảo đảm DB/job/file không đổi sau Deny.

## 24. Checklist triển khai Field policy

- [ ] Định danh field nhạy cảm, nested path, field dẫn xuất và data classification.
- [ ] Phân biệt function permission, object permission và field permission.
- [ ] Tách read, create, update, unset, filter, sort, aggregate và export theo policy.
- [ ] Kiểm tra principal, tenant, owner/relationship và object gate trước field decisions.
- [ ] Role RBAC và điều kiện ABAC dựa trên nguồn đáng tin, không tin purpose/tenant từ client.
- [ ] Default deny cho field mới hoặc field thiếu rule; global Deny không bị override.
- [ ] Response DTO/serializer chỉ phát hành field Permit, không trả toàn ORM entity.
- [ ] Chọn rõ omit, redact, null hoặc deny toàn request và tài liệu hóa semantics.
- [ ] Không để dữ liệu nhạy cảm xuất hiện trong HTML, hydration, cache, log, telemetry.
- [ ] GraphQL resolver, alias, fragments, nested fields và DataLoader tuân thủ policy.
- [ ] PATCH/POST có schema allowlist, reject unknown/forbidden và validate từng field.
- [ ] JSON Patch/path nested được canonicalize và kiểm tra trên field đích.
- [ ] DB update ràng buộc tenant, status, version và chỉ cột được phép.
- [ ] SQL projection, view/column GRANT/RLS được dùng như lớp phòng thủ bổ sung.
- [ ] List, search, filter, sort, count, facet và aggregate không làm lộ field qua suy luận.
- [ ] Export/CSV/webhook/worker/batch chỉ dùng field và object được Permit.
- [ ] Field decisions/cache ràng buộc principal, action, resource, field set, tenant và policy version.
- [ ] Revocation, attribute freshness, policy drift và TOCTOU được xử lý theo rủi ro.
- [ ] PDP/PIP unavailable không làm lộ hay sửa field ngoài quyền.
- [ ] Audit có fieldPath, decision, actor, policyVersion và không ghi giá trị nhạy cảm không cần.
- [ ] Test direct API, GraphQL, SSR, export, unknown fields, mixed PATCH và cross-tenant.
- [ ] Kiểm tra DB, response, file, queue và log sau Deny, không chỉ status code.

## Ghi nhớ

**Field policy là quyết định cấp quyền cho từng thuộc tính của một đối tượng, theo chủ thể, hành động và ngữ cảnh cụ thể.** Một user được xem EmployeeProfile chưa chắc được đọc salary; có quyền đọc salary chưa chắc được sửa hoặc export. Thực thi field policy ở **server** bằng object gate, field decisions, response projection và update allowlist; không dùng UI để ẩn dữ liệu đã gửi. Đặc biệt phải bảo vệ GraphQL/nested fields, filter/sort/aggregation, batch/export/worker, cache và log. Kết hợp RBAC, ABAC, tenant, fail closed, kiểm toán và kiểm thử cả dữ liệu lẫn side effect để ngăn **BOPLA, excessive data exposure và mass assignment**.
