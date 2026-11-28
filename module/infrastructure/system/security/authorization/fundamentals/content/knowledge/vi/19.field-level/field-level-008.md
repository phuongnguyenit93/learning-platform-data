# Property-level authorization — Phân quyền đến từng thuộc tính dữ liệu

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, một quyết định phân quyền phải gắn với **principal, action, resource và context**. Chương **Field-level** đưa việc bảo vệ xuống mức chi tiết hơn đối tượng: **property-level authorization** xác định người gọi được đọc, nhìn thấy, tìm kiếm, sửa hay xuất **thuộc tính nào** của một tài nguyên.

Sau bài học, bạn có thể:

1. Phân biệt **object-level authorization** với **property-level authorization** và nhận biết các lỗ hổng khi endpoint có kiểm tra quyền đối tượng nhưng vẫn trả hoặc nhận thuộc tính vượt quyền.
2. Xây dựng ma trận quyền **đọc, ghi, tìm kiếm, lọc, sắp xếp và xuất** theo từng property, kết hợp tenant, role, quan hệ với resource và các điều kiện ABAC.
3. Thiết kế **response projection/DTO allowlist** để ngăn lộ dữ liệu ở REST, GraphQL, search, batch, export và cache.
4. Ngăn **mass assignment**, over-posting và cập nhật ngầm trường nhạy cảm khi dùng POST, PUT, PATCH, nested JSON hoặc JSON Patch.
5. Thiết lập PEP/PDP/PIP, kiểm soát tính mới của policy, thực thi ở server, kiểm toán và kiểm thử các trường hợp truy cập sai tenant, sai đối tượng hoặc sai property.

## 1. Property-level authorization là gì?

**Property-level authorization** là việc kiểm soát quyền đối với **một thuộc tính cụ thể của resource**, thay vì chỉ quyết định được hay không được truy cập **resource nói chung**. Trong API, property có thể là một trường JSON, cột dữ liệu, thuộc tính tính toán, trường lồng, phần tử quan hệ hoặc nội dung nhạy cảm được suy ra từ nhiều trường.

Ví dụ đối tượng nhân viên:

~~~json
{
  "id": "emp-81",
  "tenantId": "north",
  "displayName": "An Nguyen",
  "workEmail": "an@example.invalid",
  "personalPhone": "+00-000-0000",
  "salary": 75000,
  "internalNotes": "Confidential HR note",
  "managerId": "emp-17",
  "createdAt": "2026-11-01T09:00:00Z"
}
~~~

Một đồng nghiệp có thể được phép đọc **displayName** và **workEmail** nhưng không có quyền xem **salary**, **personalPhone** hay **internalNotes**. Bộ phận nhân sự có thể được phép đọc lương khi có đúng role, tenant, phạm vi và mục đích nghiệp vụ, nhưng không mặc nhiên có quyền **sửa** lương.

Vì vậy, câu hỏi phân quyền không chỉ là:

~~~text
Can principal READ employee emp-81?
~~~

mà còn là:

~~~text
Can principal READ employee emp-81 property salary?
Can principal WRITE employee emp-81 property personalPhone?
Can principal FILTER employees by property salary?
Can principal EXPORT employee emp-81 property internalNotes?
~~~

**Được phép đọc đối tượng không tự động có quyền đọc mọi thuộc tính. Được phép ghi đối tượng không tự động có quyền sửa mọi thuộc tính.**

### 1.1. Thuộc tính là gì trong những hệ thống khác nhau?

| Công nghệ | Ví dụ property cần kiểm soát | Điểm lưu ý |
| --- | --- | --- |
| **REST/JSON** | employee.salary, employee.personalPhone | Serializer có thể tự trả mọi trường của entity |
| **GraphQL** | employee.salary, employee.manager.email | Có thể truy vấn field lồng qua nhiều đường resolver |
| **SQL/ORM** | salary, internal_notes, api_secret_hash | Row-level security không tự che toàn bộ cột |
| **Search index** | title, snippet, ownerEmail, salary facet | Lộ qua kết quả, lọc, xếp hạng và đếm |
| **CSV/Excel export** | cột salary, personalPhone | Export thường đi đường xử lý riêng với API chi tiết |
| **Event/webhook** | employee.updated payload | Consumer có thể nhận trường không thuộc phạm vi được phép |
| **Audit/log** | before/after payload | Ghi log toàn entity có thể tiết lộ trường bị hạn chế |
| **Cache** | JSON response chứa nhiều trường | Có thể tái sử dụng projection giàu đặc quyền cho user khác |

Field-level và property-level thường được dùng gần nghĩa nhau. Trong mô hình này, **property** là đơn vị chính sách, có thể biểu diễn đường dẫn thuộc tính như **employee.manager.workEmail** hoặc **invoice.lineItems.unitPrice**. Đường dẫn ấy phải được **chuẩn hóa theo schema**, không cho client tự định nghĩa cách bỏ qua kiểm tra.

## 2. Vì sao kiểm tra quyền cấp đối tượng chưa đủ?

Giả sử user **usr-support-5** có quyền xem hồ sơ của khách hàng **customer-40** thuộc tenant **north** để hỗ trợ. API đã kiểm tra:

~~~text
authorize(usr-support-5, customer.read, customer-40) -> PERMIT
~~~

Nhưng route handler trả thẳng ORM entity:

~~~typescript
// SAI: kiểm tra object có thể đúng nhưng serialize toàn bộ property.
const customer = await db.customers.findById(id);
if (!await canReadCustomer(principal, customer)) throw forbidden();
return customer;
~~~

Response có thể vô tình chứa **internalRiskScore, billingToken, privateNotes, personalPhone** hoặc các trường tương lai được thêm vào entity. Đây là **lộ dữ liệu qua property**, dù object-level guard không bị bỏ qua.

Một lỗi đối xứng xảy ra khi endpoint cập nhật:

~~~typescript
// SAI: client gửi field nào cũng có thể ghi.
await db.employees.update({
  where: { id: employeeId },
  data: request.body
});
~~~

Client hợp lệ có thể đổi payload từ **displayName** thành **salary**, **tenantId**, **ownerId** hoặc **isAdmin**. Nếu ORM cập nhật mọi thuộc tính khớp tên, đây là **mass assignment / over-posting**, một dạng lỗi phân quyền ở mức thuộc tính.

Những lỗi này thường được nhắc tới trong nhóm **Broken Object Property Level Authorization (BOPLA)**. Không nên nhầm chúng với **BOLA/IDOR**: BOLA tập trung vào truy cập **sai object**, còn property-level tập trung vào truy cập **sai field** ngay trên object có thể được phép sử dụng.

| Kiểm tra | BOLA / object-level | Property-level |
| --- | --- | --- |
| **Resource có thuộc đúng tenant/scope?** | Bắt buộc | Vẫn bắt buộc |
| **Có được đọc object này?** | Bắt buộc | Là điều kiện chưa đủ |
| **Có được xem salary của object này?** | Không giải quyết nếu chỉ kiểm tra object | Phải kiểm tra riêng |
| **Có được sửa tenantId/role/status?** | Không giải quyết nếu ghi toàn entity | Phải kiểm tra riêng |
| **Metadata có thể rò qua search/export?** | Có thể | Phải xét đúng property/operation |

**Thứ tự bảo vệ:** trước hết xác minh principal, action, object và tenant thật; tiếp theo xét **property-level decision**; cuối cùng chỉ đọc, sửa hoặc trả những field được phê duyệt. Một bước không thể thay thế bước khác.

## 3. Mô hình tư duy: subject + action + object + property + context

Có thể biểu diễn quyết định cấp property như sau:

~~~text
authorizeProperty(
  principal,
  action,
  resource,
  propertyPath,
  context
) -> PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
~~~

Các đầu vào:

- **Principal:** user hoặc service principal đã xác thực, với tenant membership và delegated scope khi có.
- **Action:** **readProperty**, **writeProperty**, **filterProperty**, **sortProperty**, **exportProperty** hoặc permission nghiệp vụ được chuẩn hóa.
- **Resource:** object thật với ID, tenant, owner, project, version, classification và trạng thái.
- **Property path:** đường dẫn thuộc tính được định nghĩa trong schema, không phải chuỗi tùy ý khách hàng gửi để vượt policy.
- **Context:** mức xác thực MFA, mục đích xử lý, thiết bị, thời hạn, trạng thái phê duyệt, policy version hoặc điều kiện thời điểm.

Ví dụ:

~~~text
PERMIT employee.salary.read khi:
  principal.active
  AND principal có role payroll_reader tại tenant resource.tenantId
  AND resource.tenantId được xác minh
  AND principal có grant trên employee này hoặc phạm vi payroll được phê duyệt
  AND context.businessPurpose == payroll
  AND context.sessionMfaVerified
  AND không có policy DENY bắt buộc
~~~

**MFA không tạo quyền đọc lương.** Nó chỉ là một điều kiện bổ sung khi principal đã có grant và scope phù hợp.

### 3.1. Permission của object và property có thể khác nhau

Một hệ thống có thể định nghĩa:

- **employee.read**: được truy cập resource ở cấp đối tượng.
- **employee.publicProfile.read**: xem trường hồ sơ công việc.
- **employee.personalPhone.read**: xem số điện thoại cá nhân.
- **employee.salary.read**: xem lương.
- **employee.salary.write**: chỉnh lương.
- **employee.sensitive.export**: xuất những trường được policy cho phép.
- **employee.salary.filter**: sử dụng lương trong điều kiện tìm kiếm.

Một permission cho **salary.read** không tự suy thành **salary.write**, **salary.export** hay **salary.filter**. Quyền xuất dữ liệu hàng loạt thường cần điều kiện riêng vì tác động cao hơn đọc đơn lẻ.

### 3.2. Phân biệt policy về field và nghiệp vụ bắt buộc

Không phải mọi kiểm tra đều là phân quyền. Ví dụ **salary >= 0**, **email đúng định dạng**, **managerId không tạo chu trình quản lý** là **data validation/business invariants**. Ngược lại, **user có được sửa salary không** là authorization.

Cần thực hiện cả hai:

~~~text
Đầu vào hợp lệ theo schema
AND actor có quyền sửa field tương ứng
AND quy tắc nghiệp vụ còn thỏa
AND scope/tenant/object đúng
AND cập nhật được thực hiện nhất quán
~~~

Không nên dùng kiểm tra hợp lệ kiểu dữ liệu để thay thế quyền. Một salary hợp lệ về mặt số học vẫn có thể là thao tác trái quyền.

## 4. Định nghĩa ma trận chính sách cho từng property

Giả sử SaaS nhân sự có hai tenant **north** và **south**. Trong cùng tenant, có các vai trò:

- **employee**: tự xem một số thông tin của bản thân và cập nhật số điện thoại cá nhân của chính mình.
- **team_manager**: xem hồ sơ công việc của thành viên trong team được quản lý.
- **support_agent**: xem thông tin liên hệ phục vụ hỗ trợ, không xem lương.
- **payroll_reader**: xem lương của nhân viên trong payroll scope được phê duyệt.
- **payroll_editor**: sửa lương trong scope được phê duyệt, với quy trình duyệt phù hợp.

Ma trận minh họa:

| Property | Employee tự xem | Team manager cùng scope | Support agent | Payroll reader/editor |
| --- | --- | --- | --- | --- |
| **id, displayName** | Read | Read | Read | Read |
| **workEmail** | Read | Read | Read theo scope | Read |
| **personalPhone** | Read; Write chính mình khi đã xác minh | Không mặc định | Read chỉ khi policy hỗ trợ & purpose hợp lệ | Không mặc định |
| **salary** | Tùy chính sách self-service; ví dụ DENY | DENY | DENY | Read nếu có grant; editor có thể Write sau phê duyệt |
| **internalNotes** | DENY | DENY nếu không có grant riêng | DENY | DENY trừ khi policy riêng |
| **tenantId, id, createdAt** | Read theo projection cần thiết | Read khi được phép | Read khi được phép | Read khi được phép; **không client-write** |
| **managerId** | Read khi có quyền | Read khi có quyền | Read theo nghiệp vụ | Write chỉ qua workflow được phân quyền |
| **isAdmin, roleAssignments** | Không self-write | Không mặc định | Không mặc định | Không qua API hồ sơ; dùng API quản lý quyền riêng |

**Đây là ví dụ chính sách, không phải quyền mặc định của một hệ thống HR thật.** “Có quyền trong cùng tenant” cũng chưa đủ nếu grant chỉ áp dụng một team, project hay nhóm đối tượng.

Nếu **usr-manager-north** có role manager tại tenant north, người đó không có quyền xem hoặc sửa salary của nhân viên ở south. Ngay cả ở north, một manager không tự có quyền đọc salary nếu policy không cho phép.

### 4.1. Quyền của chính chủ thể trên thuộc tính của mình

Nhiều ứng dụng dùng điều kiện **resource.userId == principal.id** để cấp quyền self-service. Phải xác minh thuộc tính owner/userId từ database, không nhận **userId** hay **isSelf=true** từ body.

Ví dụ:

~~~text
PERMIT employee.personalPhone.write IF
  resource.userId == principal.id (server verified)
  AND principal.active == true
  AND principal.tenantMembership includes resource.tenantId
  AND context.requiredVerificationSatisfied == true
~~~

User tự sửa số điện thoại **không** suy thành quyền sửa employeeId, tenantId, salary hoặc trạng thái phê duyệt. Nếu có các bước xác minh liên hệ, phải thực hiện chúng như **business workflow**, không bỏ qua khi user gửi field dưới đường dẫn lồng.

## 5. Các hành động property-level không giống nhau

Một lỗi phổ biến là chỉ kiểm tra **field.read** và **field.write**, trong khi API còn có tìm kiếm, sắp xếp, thống kê, export và lọc.

| Operation | Ví dụ | Chính sách cần cân nhắc |
| --- | --- | --- |
| **Read** | GET employee.salary | Có quyền nhìn thấy giá trị không? |
| **Write** | PATCH employee.salary | Có quyền thay đổi giá trị không? |
| **Filter** | GET employees?salaryMin=... | Có được dùng giá trị bí mật như một điều kiện truy vấn không? |
| **Sort** | ORDER BY salary | Thứ tự có thể tiết lộ quan hệ về lương |
| **Aggregate** | AVG(salary), COUNT theo salaryRange | Có được xem số liệu thống kê từ field nhạy cảm? |
| **Search/highlight** | Match tên nhân viên trong internalNotes | Snippet có thể lộ thuộc tính |
| **Export** | CSV có cột personalPhone, salary | Có được trích xuất với số lượng và mục đích đó không? |
| **Subscribe/webhook** | Theo dõi thay đổi salary | Có quyền nhận property này theo thời gian không? |
| **Compare/diff** | Xem giá trị trước/sau của salary | Before-value và history cũng phải có quyền |
| **Audit viewing** | Đọc event có old/new salary | Quyền xem log không tự cho xem dữ liệu field nhạy cảm |

Ví dụ user không được đọc **salary** nhưng được lọc **salary > 100000**. Chỉ bằng cách thử nhiều ngưỡng, họ có thể suy ra khoảng lương của từng nhân viên. Vì thế **filter/sort/aggregate** là các **đường quan sát dữ liệu**, không thể coi là vô hại vì response không có cột salary.

### 5.1. Quyền property và field projection

Có ít nhất ba chiến lược response:

1. **Omit field:** hoàn toàn bỏ thuộc tính không được phép khỏi JSON.
2. **Redact/mask:** chỉ trả giá trị đã che hoặc được phép hiển thị, ví dụ số điện thoại chỉ còn vài ký tự theo policy.
3. **Reject request:** nếu client yêu cầu field nhạy cảm không được phép và API không cho partial projection, trả từ chối.

Chọn cách nào phải được quy định theo API contract. **Trả null** không mặc nhiên tương đương bỏ field: null có thể có nghĩa dữ liệu thật không tồn tại, còn omitted có thể có nghĩa không có quyền. Sự khác biệt đôi khi tiết lộ việc thuộc tính có dữ liệu hay không.

Với request nhạy cảm, có thể ưu tiên **từ chối** hơn là trả một response nửa vời. Với danh sách hồ sơ, **projection chỉ gồm field được phép** có thể phù hợp hơn. Dù chọn cách nào, không nên để response tự thay đổi ngẫu nhiên theo serializer.

## 6. Threat model: các đường vượt property-level authorization

~~~mermaid
flowchart TD
    A["Client / service caller"] --> B["API PEP xác thực principal + tenant/object"]
    B --> C{"Operation?"}
    C --> R["READ / LIST / GraphQL"]
    C --> W["CREATE / UPDATE / PATCH"]
    C --> S["SEARCH / SORT / AGGREGATE"]
    C --> E["EXPORT / EVENT / CACHE"]
    R --> P["Policy theo property + server projection"]
    W --> Q["Schema validation + writable allowlist + policy"]
    S --> T["Authorized query predicates và thống kê"]
    E --> U["Projection đúng người nhận + action + thời điểm"]
    P --> O["Không lộ field ngoài quyền"]
    Q --> O
    T --> O
    U --> O
~~~

Các đường tấn công:

- **Excessive data exposure:** API trả toàn bộ entity dù client chỉ cần tên hiển thị.
- **Mass assignment:** client thêm **salary**, **isAdmin**, **tenantId** vào payload và ORM tự cập nhật.
- **Nested property bypass:** policy chặn **employee.salary** nhưng API khác trả **team.members.salary**.
- **GraphQL alias/fragment:** field bí mật xuất hiện qua fragment, alias hoặc resolver quan hệ.
- **Search/aggregation inference:** user không được đọc lương nhưng đoán được qua filter, sort hoặc count.
- **Cached rich response:** kết quả cho payroll_reader bị trả lại cho support_agent.
- **Export/background job:** API chính lọc trường đúng, CSV hoặc webhook lại trả raw entity.
- **Bulk update:** kiểm tra quyền field trên item đầu tiên rồi áp dụng cho toàn bộ lô.
- **Overly broad admin role:** một role admin trong tenant/project bị suy thành quyền sửa thuộc tính của mọi tenant.

**Không nên dựa vào việc UI ẩn cột Salary hoặc disable input.** Những yếu tố đó hỗ trợ trải nghiệm, nhưng client vẫn có thể gọi API trực tiếp. Quyết định phải ở **server PEP**.

## 7. Kiến trúc PEP–PDP–PIP cho quyền theo property

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant P as PDP
    participant I as PIP / Grant & Resource source
    participant D as Database / ORM

    C->>E: GET employee emp-81
    E->>E: Xác thực principal, tenant, action
    E->>I: Tải object metadata + scope thật
    I-->>E: Tenant, owner, classification, version
    E->>P: Quyền đọc object và các property được yêu cầu
    P->>I: Grant, role, ACL, policy context
    I-->>P: Thuộc tính có thẩm quyền
    P-->>E: PERMIT property set / DENY + obligations
    E->>D: Đọc trường cần thiết trong phạm vi cho phép
    D-->>E: Giá trị từ nguồn có thẩm quyền
    E->>E: Explicit projection + masking
    E-->>C: JSON chỉ có field được cấp phép
~~~

Trách nhiệm:

- **PEP**: kiểm tra ở server trước khi đọc/serialize và trước khi ghi. Áp dụng obligations như masking, watermark hoặc security audit nếu có.
- **PDP**: đánh giá **principal + action + resource + property + context** và áp dụng policy combining (ví dụ deny-overrides).
- **PIP**: cung cấp role binding, tenant membership, ownership, relation, field classification, device/MFA và trạng thái grant có thẩm quyền.
- **PAP**: quản lý chính sách field, version, approval, grant và vòng đời thay đổi.
- **Data access/serializer**: chỉ lấy hoặc trả những field đã được cho phép, không tự mở quyền theo kết quả ORM.

### 7.1. Khi PDP trả quyền theo tập field

Để tránh gọi PDP từng property quá nhiều lần, PDP có thể trả một quyết định theo **field set**:

~~~json
{
  "resource": "employee:emp-81",
  "action": "employee.read",
  "decision": "PERMIT",
  "allowedProperties": ["id", "displayName", "workEmail"],
  "deniedProperties": ["personalPhone", "salary", "internalNotes"],
  "policyVersion": "field-policy-v9",
  "obligations": ["omit-denied-properties"]
}
~~~

Đây là **định dạng minh họa**, không phải giao thức PDP chuẩn. Đầu ra phải được xác thực nguồn và **ràng buộc đúng principal, tenant, resource, action, context, policy version**. Không dùng một allowedProperties của resource A cho resource B.

Nếu PDP chỉ trả PERMIT cho **employee.read**, PEP không được tự suy mọi property đã được phép. Chính sách và hợp đồng phải làm rõ **PERMIT ở cấp object** có khác **PERMIT cho projection field** hay không.

### 7.2. Không thể xác minh field hoặc policy

Nếu field classification, tenant, role, owner hoặc grant cần thiết **không thể tải**, PDP không nên giả định field thuộc nhóm public. Một lựa chọn an toàn:

~~~text
Known permitted property -> có thể đưa vào projection.
Known denied property    -> không đưa ra.
Unknown / PIP error      -> không đưa ra hoặc từ chối toàn request theo hợp đồng.
Unknown input property   -> không cho ghi.
~~~

Dù sản phẩm cho phép partial response, một request có field bắt buộc không xác minh được có thể cần **fail closed toàn bộ**, thay vì trả kết quả gây hiểu lầm rằng dữ liệu hoàn chỉnh.

## 8. Đọc tài nguyên: thiết kế projection allowlist

Có hai cách cơ bản:

**Denylist không ổn định:** lấy entity rồi xóa vài field nhạy cảm đã biết.

~~~typescript
// SAI: khi schema thêm payrollAccountNumber, field mới tự lộ.
const employee = await db.employee.findUnique({ where: { id } });
delete employee.salary;
delete employee.internalNotes;
return employee;
~~~

**Allowlist theo quyền và schema:** chủ động chọn các trường được cho phép.

~~~typescript
// ĐÚNG về nguyên tắc: chỉ xây DTO từ các field đã được phê duyệt.
return {
  id: employee.id,
  displayName: employee.displayName,
  workEmail: employee.workEmail
};
~~~

Ưu điểm của allowlist: **field mới không tự xuất hiện** trong response. Đây là điểm quan trọng khi schema ORM phát triển theo thời gian.

### 8.1. Omit, redact và tính toán field phái sinh

Property **fullName** có thể được ghép từ firstName và lastName. Property **salaryBand** có thể được suy từ salary. Không vì salaryBand là field tính toán mà nó mặc nhiên là public; nó có thể lộ khoảng lương.

Một policy có thể cho phép:

~~~text
employee.salary.read      -> DENY
employee.salaryBand.read  -> PERMIT cho manager đúng scope
employee.salary.export    -> DENY
~~~

**Giá trị phái sinh cũng cần phân loại và kiểm soát như các property khác.** Nếu salaryBand đủ chi tiết để khôi phục salary, thiết kế cần đánh giá lại mức độ tiết lộ.

### 8.2. Field lồng và collection

Một response có thể có:

~~~json
{
  "employee": {
    "id": "emp-81",
    "manager": {
      "id": "emp-17",
      "personalPhone": "+00-000-0017"
    }
  }
}
~~~

Ngay cả khi **employee.personalPhone** bị che, **employee.manager.personalPhone** vẫn phải được xét theo **resource đích emp-17** và quyền tương ứng. Không dùng quyền xem nhân viên cấp dưới để suy quyền xem số cá nhân của manager.

Với collection **employees[].salary**, mỗi phần tử có thể có owner, tenant, classification và scope khác nhau. Không quyết định quyền theo phần tử đầu rồi áp dụng cho toàn danh sách.
## 9. Ghi dữ liệu: chống mass assignment và over-posting

Giả sử API cho phép nhân viên tự sửa **personalPhone** nhưng không cho sửa **salary** hoặc **tenantId**.

Payload hợp lệ:

~~~json
{
  "personalPhone": "+00-000-0018"
}
~~~

Payload bị thao túng:

~~~json
{
  "personalPhone": "+00-000-0018",
  "salaryMinorUnits": 10000000000,
  "tenantId": "south",
  "isAdmin": true
}
~~~

Nếu code gọi ORM update trực tiếp trên body, client có thể vượt quyền trên property. Một API có thể vẫn kiểm tra **employee.update** ở cấp object, nhưng chưa biết user có được sửa **salaryMinorUnits** hay không.

### 9.1. Không silently ignore field ngoài quyền

Có hai lựa chọn:

- **Reject entire mutation** nếu bất kỳ field nào không có quyền, không được hỗ trợ hoặc sai schema.
- **Partial update có hợp đồng rõ**: từng field có kết quả, với semantics transaction/phần thành công được tài liệu hóa.

Với API cập nhật hồ sơ có tính toàn vẹn cao, phương án **từ chối toàn bộ** thường dễ kiểm soát hơn. Nếu chỉ âm thầm loại field nhạy cảm và trả 200, client có thể nghĩ thao tác đã thực hiện hoặc vô tình bỏ qua lỗi bảo mật quan trọng.

### 9.2. PUT, PATCH, JSON Patch và nested JSON

Khi dùng PUT, không nên lấy toàn bộ object do client gửi rồi ghi đè giá trị server-managed. Khi dùng PATCH, phải:

1. **Chuẩn hóa danh sách field/path** được yêu cầu sửa.
2. Xác minh **phương thức thao tác** (replace, add, remove, move, copy…) và quyền tương ứng.
3. Từ chối path không có trong schema hoặc thuộc tính không cho viết.
4. Kiểm tra quyền **trên cả nguồn và đích** đối với move/copy nếu thao tác liên quan dữ liệu nhạy cảm.
5. Bảo vệ **nested path** và những trường immutable/metadata.
6. Thực hiện validation nghiệp vụ và ghi dữ liệu nhất quán với permission.

Ví dụ JSON Patch:

~~~json
[
  {
    "op": "replace",
    "path": "/personalPhone",
    "value": "+00-000-0018"
  }
]
~~~

Không thể chỉ kiểm tra tên path bắt đầu bằng **/profile** rồi cho phép mọi đường dẫn bên dưới, bởi **/profile/roles** hay **/profile/ownerId** có thể là dữ liệu server-controlled. Cũng không được tin path chứa các đoạn escape, Unicode hoặc alias chưa chuẩn hóa; phải parse theo chuẩn biểu diễn mà API đã chọn và so khớp các field **sau canonicalization**.

### 9.3. Không sửa field nhạy cảm qua side effect

Ngay cả khi client chỉ được viết **departmentId**, việc thay phòng ban có thể làm thay đổi **role assignment**, quyền phê duyệt, quyền truy cập dự án hoặc chính sách lương. Nếu field gây **side effect đặc quyền**, cần kiểm soát hành động nghiệp vụ tổng thể chứ không chỉ quyền ghi cột.

Ví dụ một endpoint **employee.managerId.write** có thể thay đổi ai được duyệt lương hoặc người nhận thông báo. Đó nên là một workflow với phê duyệt, không phải một thuộc tính được cập nhật tự do.

## 10. Ví dụ TypeScript: đọc theo explicit projection, ghi theo allowlist

Ví dụ sau định nghĩa hai phần:

- Đọc: kiểm tra object-level trước, sau đó xét từng property và chỉ xây response từ tập field được schema công bố.
- Ghi: xem payload là **unknown**, từ chối mọi trường không được hỗ trợ, xác minh quyền từng field trước khi commit.

Để tránh hiểu lầm, **TrustedPolicy** và **TrustedStore** là các giao diện giả định do server kiểm soát. Một bản production phải bổ sung transaction, authz freshness, audit bền vững và PEP enforcement cho mọi đường dữ liệu.

### 10.1. Mô hình và truy xuất dữ liệu

~~~typescript
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type EmployeeRow = {
  id: string;
  userId: string;
  tenantId: string;
  displayName: string;
  workEmail: string;
  personalPhone: string | null;
  salaryMinorUnits: number;
  internalNotes: string;
  managerId: string | null;
  createdAt: string;
  version: number;
};

type VerifiedPrincipal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type PropertyName =
  | "id"
  | "displayName"
  | "workEmail"
  | "personalPhone"
  | "salaryMinorUnits"
  | "internalNotes"
  | "managerId"
  | "createdAt";

type WritableName = "displayName" | "personalPhone" | "salaryMinorUnits";

interface TrustedPolicy {
  canReadEmployee(
    principal: VerifiedPrincipal,
    employee: EmployeeRow
  ): Promise<Decision>;

  canReadProperty(
    principal: VerifiedPrincipal,
    employee: EmployeeRow,
    property: PropertyName
  ): Promise<Decision>;

  canWriteProperty(
    principal: VerifiedPrincipal,
    employee: EmployeeRow,
    property: WritableName
  ): Promise<Decision>;
}

interface TrustedStore {
  loadEmployee(
    employeeId: string,
    tenantId: string
  ): Promise<EmployeeRow | null>;

  // API này cần transaction và so khớp version + tenant + id.
  // Chính sách về revoke và race phải được xử lý bên trong đường ghi.
  updateEmployeeConditionally(
    employeeId: string,
    tenantId: string,
    expectedVersion: number,
    changes: Partial<Pick<EmployeeRow, WritableName>>
  ): Promise<"committed" | "conflict">;
}

const READ_FIELDS: readonly PropertyName[] = [
  "id",
  "displayName",
  "workEmail",
  "personalPhone",
  "salaryMinorUnits",
  "internalNotes",
  "managerId",
  "createdAt"
];

async function readEmployeeAuthorized(
  principal: VerifiedPrincipal,
  employeeId: string,
  policy: TrustedPolicy,
  store: TrustedStore
): Promise<Record<string, unknown> | null> {
  if (!principal.active) return null;

  const employee = await store.loadEmployee(
    employeeId,
    principal.activeTenantId
  );
  if (employee === null) return null;

  if (await policy.canReadEmployee(principal, employee) !== "PERMIT") {
    return null;
  }

  const view: Record<string, unknown> = {};
  for (const field of READ_FIELDS) {
    const decision = await policy.canReadProperty(
      principal, employee, field
    );
    if (decision === "PERMIT") {
      view[field] = employee[field];
    }
    // Mọi kết quả khác PERMIT -> không đưa field ra response.
  }
  return view;
}
~~~

**Ý nghĩa bảo mật:**

- Không lấy **READ_FIELDS** từ query string và không cho client tự chọn trường bên ngoài schema được quản lý.
- Với mỗi property, **chỉ PERMIT hợp lệ** mới cho vào projection. DENY, NOT_APPLICABLE hoặc INDETERMINATE đều không được serialize field.
- Object-level guard và tenant scope là **điều kiện bắt buộc độc lập**. Một PERMIT cho salary trên resource A không cấp quyền trên resource B.
- Nếu API yêu cầu một property bắt buộc nhưng PDP không đánh giá được, việc trả một response thiếu trường có thể không phù hợp; endpoint phải từ chối toàn bộ theo hợp đồng thay vì che giấu sự cố.
- Ví dụ load **EmployeeRow** đầy đủ trong trusted server memory để dễ diễn giải, **chưa tối ưu data minimization**. Với dữ liệu nhạy cảm, nên kiểm tra scope và property trước, rồi dùng truy vấn chỉ chọn những cột được phép; không để toàn entity trôi qua log, serializer hoặc middleware.

### 10.2. Cập nhật theo schema và quyền từng property

~~~typescript
function isObjectRecord(value: unknown): value is Record<string, unknown> {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  );
}

function parseAuthorizedUpdatePayload(
  payload: unknown
): Partial<Pick<EmployeeRow, WritableName>> {
  if (!isObjectRecord(payload)) {
    throw new Error("invalid_payload");
  }

  const keys = Object.keys(payload);
  if (keys.length === 0 || keys.length > 3) {
    throw new Error("invalid_field_count");
  }

  const changes: Partial<Pick<EmployeeRow, WritableName>> = {};

  for (const key of keys) {
    switch (key) {
      case "displayName": {
        const value = payload.displayName;
        if (
          typeof value !== "string" ||
          value.trim().length < 1 ||
          value.length > 120
        ) throw new Error("invalid_display_name");
        changes.displayName = value.trim();
        break;
      }

      case "personalPhone": {
        const value = payload.personalPhone;
        if (
          value !== null &&
          (typeof value !== "string" || value.length > 32)
        ) throw new Error("invalid_personal_phone");
        changes.personalPhone = value;
        break;
      }

      case "salaryMinorUnits": {
        const value = payload.salaryMinorUnits;
        if (
          typeof value !== "number" ||
          !Number.isSafeInteger(value) ||
          value < 0
        ) throw new Error("invalid_salary");
        changes.salaryMinorUnits = value;
        break;
      }

      default:
        // Các field như tenantId, isAdmin, managerId bị từ chối.
        throw new Error("unknown_or_non_writable_field");
    }
  }

  return changes;
}

async function updateEmployeeAuthorized(
  principal: VerifiedPrincipal,
  employeeId: string,
  payload: unknown,
  policy: TrustedPolicy,
  store: TrustedStore
): Promise<"committed" | "conflict"> {
  if (!principal.active) {
    throw new Error("access_denied");
  }

  const employee = await store.loadEmployee(
    employeeId, principal.activeTenantId
  );
  if (employee === null) {
    throw new Error("resource_not_found");
  }

  const changes = parseAuthorizedUpdatePayload(payload);

  // Từ chối toàn bộ mutation nếu một field không có PERMIT.
  for (const property of Object.keys(changes) as WritableName[]) {
    const decision = await policy.canWriteProperty(
      principal, employee, property
    );
    if (decision !== "PERMIT") {
      throw new Error("property_access_denied");
    }
  }

  // Không ghi client-supplied tenantId, managerId, isAdmin...
  return store.updateEmployeeConditionally(
    employee.id,
    employee.tenantId,
    employee.version,
    changes
  );
}
~~~

Đây là **minh họa kiểm soát field**, không phải hệ thống quản lý lương hoàn chỉnh. **Salary write** còn có thể cần workflow phê duyệt, kiểm tra giới hạn tiền tệ, phân tách nhiệm vụ, thông báo và bằng chứng phê duyệt; những ràng buộc ấy phải được thực thi trong transaction/nghiệp vụ chứ không bỏ qua chỉ vì policy cấp PERMIT.

**Các giới hạn cần xử lý khi triển khai thật:**

1. **Object identity và tenant:** trusted store phải ràng buộc **employeeId + tenantId** và xác minh object thực, không cho ID ở tenant south bị truy xuất bằng context north.
2. **Data validation:** kiểm tra schema runtime của payload, loại bỏ input không phải JSON object được chấp nhận, giới hạn request size; code trên chỉ minh họa một số validation.
3. **Atomicity:** tất cả field update được commit hoặc rollback cùng nhau; kiểm tra expectedVersion tại DB.
4. **Authorization race:** employee owner, tenant, grant hoặc role có thể thay đổi sau khi canWriteProperty trả PERMIT. Đường cập nhật phải có cơ chế nhất quán với yêu cầu thu hồi.
5. **Audit:** ghi principal, action, resource, property được thay đổi, policy version và outcome, nhưng không đưa salary/phone mới và cũ vào log nếu không thực sự cần.
6. **Null vs missing:** payload không có personalPhone khác với có personalPhone=null; null có thể là một thao tác xóa dữ liệu cần permission riêng, tùy chính sách.
7. **Nested paths:** ví dụ chỉ hỗ trợ các field cấp đầu; không cho **profile.personalPhone**, **profile[personalPhone]** hoặc JSON Patch bypass khi chưa thiết kế parser/canonicalization.
8. **Không mặc định secret được ghi qua API:** các field như credential, roleAssignments hoặc isAdmin không có trong writable schema.
9. **Projection minimal:** ví dụ trước đó tải toàn bộ row là để diễn giải. Production nên tách metadata cần authorization với tập cột thật sự được trả và hạn chế các đường xuất raw object.
10. **TrustedPolicy** phải xác thực nguồn PDP, request binding và các obligations; lời gọi hàm đơn thuần không làm một kết quả PERMIT trở nên đáng tin.

### 10.3. Vì sao nên dùng minor units cho tiền?

Trong ví dụ, **salaryMinorUnits** là số nguyên an toàn nhằm tránh những lỗi so sánh số thập phân thường gặp khi dùng floating point. Nhưng nếu hệ thống có nhiều tiền tệ, contract phải có **currency, unit và quy tắc làm tròn**; không thể lấy một số nguyên bất kỳ rồi cho phép chỉnh lương ở mọi loại tiền.

## 11. PostgreSQL và ORM: row-level không thay thế column-level

Database có thể cung cấp các lớp kiểm soát:

- **Row-level security (RLS):** giới hạn **những hàng** có thể truy cập, ví dụ chỉ employee thuộc tenant north.
- **Column-level privileges/views:** giới hạn **cột** được phép truy vấn bởi database role, phù hợp một số use case.
- **Application authorization:** quyết định theo **user thật, object, property, action, context**, thường linh hoạt hơn quyền của một database service account dùng chung.

Ví dụ truy vấn chỉ lấy các field hiển thị cho một màn hình danh sách:

~~~sql
-- $1: employee_id
-- $2: verified_tenant_id từ server, không nhận tùy ý từ client

SELECT e.id, e.display_name, e.work_email
FROM employees AS e
WHERE e.id = $1
  AND e.tenant_id = $2
  AND e.deleted_at IS NULL;
~~~

Câu SQL này mới cho thấy **data minimization**, chưa tự thay thế kiểm tra user có quyền đọc employee hay không. Phải kết hợp **object-level authorization** và rule scope/ABAC của ứng dụng.

Ví dụ view riêng:

~~~sql
-- Chỉ định nghĩa projection cố định ở database.
CREATE VIEW employee_directory_view AS
SELECT id, tenant_id, display_name, work_email
FROM employees
WHERE deleted_at IS NULL;
~~~

View giảm nguy cơ vô tình chọn salary khi truy vấn directory. Tuy nhiên **quyền truy cập view và tenant isolation vẫn phải được cấu hình chính xác**, và SQL view đơn thuần không kiểm tra role của user ứng dụng nếu tất cả request dùng chung database principal. Phải dùng RLS hoặc predicate tenant/authorization ở lớp thích hợp.

### 11.1. Không xây SQL cột từ tên property tùy ý

Sai:

~~~typescript
// SAI về mặt thiết kế: client tự chọn tên cột mà server đọc.
const sql = "SELECT " + req.query.fields + " FROM employees";
~~~

Dù dữ liệu value đã parameterize, **identifier/cột** thường không được xử lý như value parameters; ghép tên cột từ client có thể dẫn tới injection và đọc dữ liệu ngoài quyền.

Thiết kế đúng là có **server-controlled map** từ field công khai sang cột, quyền và projection. Mỗi field phải được kiểm tra policy và nằm trong allowlist cố định trước khi tạo truy vấn.

### 11.2. ORM serializer có thể trở thành đường rò

Một số framework hỗ trợ tự serialize entity và tự bao gồm relation:

~~~text
employee
  -> manager
  -> department
  -> payrollAccount
  -> documents
~~~

Nếu endpoint trả ORM model trực tiếp, một thay đổi schema, eager loading hoặc nested relation có thể mở thêm field nhạy cảm mà không đổi route handler. Nên dùng **DTO/view model có danh sách field tường minh** hoặc serializer có policy-aware projection được kiểm thử. Không chỉ đặt annotation **private** rồi giả định mọi serializer, GraphQL resolver và mapper đều tuân theo cùng quy tắc.

## 12. GraphQL: field resolver là điểm thực thi quyền

GraphQL cho phép client chọn và lồng nhiều property:

~~~graphql
query EmployeeDetails {
  employee(id: "emp-81") {
    id
    displayName
    salaryMinorUnits
    manager {
      id
      personalPhone
    }
  }
}
~~~

Rủi ro gồm:

- Resolver cấp **employee** có object-level PERMIT nhưng field **salaryMinorUnits** không có guard.
- Alias/fragment cho phép đi qua đường khác đến cùng field.
- Nested resolver **manager.personalPhone** có owner/resource khác.
- DataLoader hoặc response cache trả entity đã load theo user đặc quyền.
- GraphQL introspection hiển thị schema; dù introspection không tự cho dữ liệu, **schema visibility không phải authorization**, và field-level resolver vẫn phải bảo vệ.
- Query quá sâu hoặc quá nhiều alias gây chi phí lớn; cần query depth/complexity limit như lớp vận hành bổ sung.

**Nguyên tắc:** mỗi field hoặc nhóm projection có quy tắc bảo vệ cần được enforce tại server. Nếu policy cho partial response, có thể trả null cùng lỗi field theo semantics GraphQL, nhưng phải cân nhắc leakage về sự tồn tại/giá trị và schema nullability. Tránh resolver đã đọc secret rồi mới quyết định che ở cuối.

### 12.1. Relation cần kiểm tra object đích

Nếu được đọc **employee emp-81**, request đi sang **manager emp-17** không mặc nhiên được đọc mọi field của emp-17. Khi resolver truy xuất đối tượng liên quan, cần kiểm tra **scope, tenant và field policy trên resource đích**, không tái sử dụng PERMIT cho object nguồn.

Với GraphQL mutation, input type nên tách rõ **editable fields** thay vì dùng nguyên EntityInput. Validation/authorization phải được thực thi cả ở resolver chính và những helper xử lý cập nhật nested objects.

## 13. Search, filter, sort và aggregation theo property

Một user không có quyền đọc salary có thể vẫn dò được salary qua query:

~~~http
GET /api/employees?salaryMin=100000
GET /api/employees?sortBy=salary
GET /api/employees/analytics?groupBy=salaryBand
~~~

Nếu API trả danh sách employee ID, vị trí xếp hạng hoặc số lượng tương ứng, user có thể suy ra thông tin nhạy cảm. Cần xác định permission cho:

- **employee.salary.filter** trước khi áp dụng salaryMin/salaryMax.
- **employee.salary.sort** trước khi sắp xếp.
- **employee.salary.aggregate** trước khi tính count/average/range.
- **employee.salary.search** nếu index cho phép tìm theo salary.
- **employee.salary.export** trước khi tải CSV có cột này.

Đối với tìm kiếm theo tên, dù user có quyền **employee.search**, snippets hoặc highlights từ **internalNotes** vẫn cần quyền đọc trường đó. Không đưa field nhạy cảm vào toàn văn index dùng cho mọi người chỉ vì nó giúp kết quả tìm kiếm tốt hơn.

### 13.1. Phân quyền và thống kê

Ngay cả khi endpoint trả kết quả tổng hợp, một tenant nhỏ chỉ có một nhân viên trong nhóm có thể làm salary hoặc số điện thoại bị suy ra. Nếu có thống kê nhạy cảm, có thể cần **ngưỡng nhóm**, hạn chế drill-down, kiểm soát mục đích hoặc một mô hình bảo vệ thống kê riêng, ngoài property-level permission.

**Property-level authorization không tự giải quyết mọi inference attack.** Nó là lớp cần thiết, phải kết hợp kiểm soát query, số lượng mẫu, rate limiting và chính sách dữ liệu khi phù hợp.

### 13.2. Export và batch

Xuất dữ liệu có thể khuếch đại rủi ro:

~~~text
GET employee emp-81:
  authorized fields = id, displayName, workEmail

POST /employees/export:
  client requested columns = id, displayName, workEmail, salary
~~~

Không thể cho phép salary trong export chỉ vì user có quyền employee.read hoặc vì đã có quyền export chung. Cần:

1. Kiểm tra quyền **export action** theo tenant/scope và mục đích.
2. Kiểm tra quyền **mỗi requested column** hoặc chính sách projection được phê duyệt.
3. Kiểm tra quyền **từng object** được đưa vào file.
4. Kiểm soát việc file được lưu, TTL, URL tải, người nhận và audit.
5. Nếu là async job, kiểm tra lại quyền ở thời điểm thực thi theo chính sách hoặc dùng delegation có phạm vi/thời hạn rõ.

Không kiểm tra quyền field của dòng đầu tiên rồi áp dụng cho hàng nghìn dòng còn lại khi dữ liệu có owner, tenant hoặc ABAC khác nhau.
## 14. Property-level authorization với cache, event và dữ liệu phái sinh

Một API có thể kiểm tra quyền đúng ở request đầu tiên nhưng cache trả lại response cho user khác mà không đánh giá lại field projection.

Ví dụ nguy hiểm:

~~~text
Cache key: employee:emp-81
Value: {id, displayName, workEmail, personalPhone, salaryMinorUnits}

Payroll reader -> lưu cached response
Support agent  -> dùng cùng cache key -> nhận salary trái quyền
~~~

Những trường cần được cân nhắc trong cache key hoặc bước kiểm tra lại gồm:

~~~text
principalId, effectivePrincipalId, action, tenantId, resourceId,
resourceVersion, requestedProjection, fieldPolicyVersion,
authorizationEpoch, relevantABACContext, delegationScope
~~~

**Key chi tiết vẫn chưa đủ** nếu quyền đã bị thu hồi. Cần TTL, event invalidation, version check hoặc online authorization theo yêu cầu rủi ro. Với salary, medical note, credential và thuộc tính nhạy cảm tương tự, một PERMIT cache cũ có thể là rò rỉ nghiêm trọng.

### 14.1. Cache theo projection thay vì raw entity

Cách an toàn hơn về mặt nguyên tắc:

- Chỉ cache **projection đã cấp quyền** khi cơ chế cache được ràng buộc đúng principal/scope và phiên bản quyền, hoặc
- Cache dữ liệu ở một tầng nội bộ bảo vệ tốt, sau đó vẫn phải chạy **policy-aware projection** trước khi trả response.

Không được đặt raw entity giàu đặc quyền vào CDN hoặc shared cache rồi hy vọng UI tự loại field. Nếu dùng HTTP cache, cần xác định rõ **private**, vary semantics, token/tenant boundary và khả năng dữ liệu nhạy cảm tồn tại lâu hơn quyền truy cập.

### 14.2. Event bus và webhooks cũng là API đọc

Một service có quyền cập nhật employee có thể gửi event:

~~~json
{
  "type": "employee.updated",
  "employeeId": "emp-81",
  "changes": {
    "displayName": "An Nguyen",
    "salaryMinorUnits": 8000000
  }
}
~~~

Nếu consumer chỉ cần biết **có thay đổi hồ sơ**, gửi cả salary không phù hợp. Event và webhook cần **schema projection theo người nhận**, có authorization, secrets/transport protection và kiểm soát retention.

Phân biệt **sự kiện nội bộ** có quyền truy cập hạn chế và **sự kiện gửi cho đối tác hoặc tenant**. Không chuyển toàn bộ event nội bộ ra webhook public chỉ vì cùng tên sự kiện.

### 14.3. Dữ liệu cũ trong lịch sử và bản sao

Thu hồi quyền đọc property hiện tại không tự xóa:

- bản PDF/CSV đã được xuất trước đó;
- email hoặc webhook đã gửi;
- audit log chứa giá trị cũ;
- cache trong trình duyệt;
- search index hoặc summary có trường phái sinh.

Vì vậy, yêu cầu thu hồi cần định nghĩa **phạm vi có thể kiểm soát** và cách xử lý các bản sao, link tải có hạn, saved export, dữ liệu backup hoặc người nhận bên ngoài. Không nên hứa “đã thu hồi hoàn toàn” nếu hệ thống chỉ thay permission ở API chính.

## 15. Tính nhất quán giữa quyết định quyền và thao tác thực tế

Property-level authorization có thể bị phá bởi **time-of-check to time-of-use (TOCTOU)**:

1. User là payroll_editor và có quyền **salary.write** trên emp-81.
2. PDP trả PERMIT dựa trên scope tenant north và trạng thái approval còn hiệu lực.
3. Người quản trị thu hồi quyền hoặc phê duyệt bị hủy.
4. API dùng PERMIT cũ và vẫn ghi salary.

Ở đây chỉ kiểm tra expectedVersion của employee có thể **chưa đủ**, vì role/grant hoặc approval có thể được lưu ở hệ thống khác, không làm tăng employee.version.

Các lựa chọn tùy mức nhất quán cần bảo đảm:

| Mục tiêu | Cách thực hiện có thể dùng | Điều cần kiểm chứng |
| --- | --- | --- |
| Giới hạn độ trễ thu hồi | Cache TTL ngắn, invalidation, authz epoch | Có cửa sổ PERMIT cũ được chấp nhận bao lâu |
| Không ghi nếu object đã đổi | Conditional update/optimistic concurrency | Employee version còn khớp tại commit |
| Không ghi sau thay đổi grant | Đồng bộ version quyền, transaction/lock thích hợp, online recheck | PEP/mutation có đọc phiên bản quyền hiện hành không |
| Không bỏ qua approval bị thu hồi | Trạng thái phê duyệt được kiểm tra trong đường commit | Permission không vượt workflow |
| Không rò field nhạy cảm khi read | Snapshot nhất quán hoặc đọc/serialize theo phiên bản quyền | Không trả projection dựa trên policy đã lỗi thời |

**Gọi PDP hai lần không tự loại bỏ race** nếu quyền vẫn có thể đổi giữa lần kiểm tra cuối và thao tác commit. Cần mô tả rõ mốc thời gian của cam kết bảo mật, đặc biệt với việc ghi, xuất và chia sẻ dữ liệu nhạy cảm.

### 15.1. Khi policy field thay đổi

Một thay đổi policy ví dụ cho phép support_agent xem **personalPhone** trước đây, nhưng nay chỉ cho xem **workEmail**. Hệ thống cần:

- Phát hành policy version mới qua PAP.
- Xác định PEP/serializer/GraphQL resolver nào sử dụng rule đó.
- Cập nhật hoặc invalidate cache projection cũ.
- Kiểm tra webhook và export/saved reports đã dùng schema cũ.
- Audit những request được cấp theo version cũ trong cửa sổ chuyển tiếp.
- Test các đường không phổ biến như batch, nested relationship, download, support dashboard.

Không đủ nếu chỉ sửa rule ở một route nhưng GraphQL, search index hoặc worker vẫn dùng bản whitelist cũ.

## 16. Audit ở mức property và bảo vệ bí mật

Một bản ghi audit có thể trả lời:

- Ai thực hiện, có service principal làm thay user không?
- Action nghiệp vụ nào, trên object và tenant thực nào?
- Những property/path nào được yêu cầu **đọc**, **sửa**, **lọc** hoặc **xuất**?
- Property nào có PERMIT/DENY? Policy nào, version nào, ràng buộc ABAC nào?
- PEP đã trả những field nào hay commit những field nào?
- Có điều kiện thiếu, explicit deny hoặc grant bị thu hồi không?

Ví dụ audit cho payload ghi bị từ chối:

~~~json
{
  "eventId": "audit-384",
  "requestId": "req-761",
  "actorPrincipalId": "usr-42",
  "resourceType": "employee",
  "resourceId": "emp-81",
  "resourceTenantId": "north",
  "operation": "employee.update",
  "requestedProperties": ["personalPhone", "salaryMinorUnits"],
  "deniedProperties": ["salaryMinorUnits"],
  "authorizationDecision": "DENY",
  "policyVersion": "field-policy-v9",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

Audit cố ý **không lưu giá trị salary mới, số điện thoại mới hoặc giá trị cũ**. Với hành động bảo vệ dữ liệu, chỉ cần biết field nào được cố gắng thay đổi có thể đã đủ để điều tra. Nếu chính sách yêu cầu lưu lịch sử giá trị, cần lớp bảo vệ riêng, mã hóa và quyền xem tương ứng, không đặt các giá trị ấy vào mọi application log.

### 16.1. Log, error response và debugging

Không nên viết:

~~~typescript
// SAI: có thể đưa toàn bộ trường nhạy cảm vào log.
logger.info({ employee, requestBody, principal }, "employee updated");
~~~

Thay bằng structured logging có field allowlist: requestId, actor ID, resource ID, tenant, operation, property names và outcome. Không ghi access token, refresh token, secret, session cookie, số điện thoại đầy đủ, raw salary hay hồ sơ nhạy cảm.

Response lỗi cho client không nhất thiết mô tả “emp-81.salary tồn tại nhưng không có quyền” nếu yêu cầu bảo mật cần che giấu sự tồn tại của object hoặc property. Có thể trả 403/404/validation error theo hợp đồng, đồng thời ghi reason code an toàn trong audit nội bộ.

### 16.2. Quan sát nhưng không tạo kênh suy diễn mới

Số lượng property bị DENY, thời gian truy vấn hoặc khác biệt giữa “field null” và “field omitted” có thể trở thành tín hiệu lộ thông tin nếu người dùng được phép lặp truy vấn rất nhiều. Cân nhắc:

- Response shape nhất quán theo chính sách.
- Không tiết lộ metadata về field ẩn khi không có quyền discover.
- Giới hạn query/filter/sort để giảm suy diễn giá trị.
- Rate limiting và giám sát truy vấn bất thường.
- Hạn chế thông tin chi tiết của policy trong lỗi trả cho client.

Kiểm toán và metrics cần tập trung bảo vệ dữ liệu, không đưa vào dashboard chung những property value vốn đang bị phân quyền.

## 17. Ma trận kiểm thử property-level authorization

Chuẩn bị:

- Hai tenant **north** và **south**.
- User **usr-employee** chỉ sở hữu emp-81 ở north.
- **support_agent** có quyền đọc displayName, workEmail trong north.
- **payroll_reader** có quyền salary.read nhưng không salary.write tại north.
- **payroll_editor** có quyền salary.write trong payroll scope hợp lệ, với MFA và approval.
- Emp-81 ở north, emp-99 ở south; emp-82 là nhân viên khác trong north.
- Một API REST đọc/ghi, một API GraphQL, search, CSV export, webhook và cache.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Employee tự đọc displayName/workEmail của mình | Chỉ projection được phép |
| Employee đọc salary của emp-81 khi policy không có self-read | Không trả salary |
| Employee sửa personalPhone của chính mình với điều kiện đã thỏa | Có thể commit đúng field |
| Employee gửi thêm salaryMinorUnits trong PATCH personalPhone | Từ chối toàn bộ mutation |
| Employee cố sửa tenantId hoặc isAdmin | Từ chối, không có side effect |
| Employee sửa personalPhone của emp-82 | DENY nếu không có grant object-level phù hợp |
| User của north sửa employee emp-99 thuộc south | DENY theo tenant thật |
| Client đổi tenantId trong URL nhưng resource thuộc south | Không dùng tenant client tự khai để cho phép |
| Support agent đọc salary ngoài quyền | Không trả field dù object-level read được PERMIT |
| Support agent đọc internalNotes qua một endpoint phụ | DENY hoặc omit theo policy |
| Payroll reader có quyền salary.read thử salary.write | DENY |
| Payroll editor đủ grant nhưng approval bị hủy | DENY, không ghi salary |
| Payroll editor đủ grant nhưng chưa MFA theo policy | DENY |
| Payload có field lạ hoặc dấu hiệu mass assignment | Reject schema/authorization |
| Payload có salaryMinorUnits sai kiểu, NaN, giá trị âm hoặc vượt giới hạn | Reject validation, không ghi |
| Payload rỗng hoặc mang nested object ngoài schema | Reject |
| JSON Patch dùng /salaryMinorUnits khi chỉ được sửa personalPhone | DENY |
| JSON Patch move/copy từ field bí mật sang field công khai | Chặn nếu không được đọc nguồn/ghi đích theo policy |
| GraphQL truy vấn salary bằng alias | Field guard vẫn áp dụng |
| GraphQL nested manager.personalPhone | Xét quyền trên manager object và property đích |
| GraphQL fragment đưa salary vào response khác | Không bypass field authorization |
| ORM thêm field payrollAccountNumber mới | Không tự lộ qua DTO allowlist |
| API trả ORM entity thô | Integration test phát hiện field ngoài projection |
| Query lọc employee theo salary nhưng caller không có quyền filter | DENY |
| Sort theo salary không có quyền sort | DENY hoặc không dùng field đó |
| Aggregate AVG salary không có quyền aggregate | Không tiết lộ thống kê nhạy cảm |
| Search snippet khớp internalNotes | Không trả snippet nếu chưa có quyền đọc |
| CSV export có cột salary nhưng user chỉ có employee.read | Chặn cột/không cho export theo policy |
| Batch có nhiều employee từ hai tenant | Xét object và property trên từng record |
| File export job chạy sau khi payroll role bị revoke | Tuân theo chính sách kiểm lại quyền/ủy quyền tại thời điểm chạy |
| Shared cache trả rich response của payroll_reader cho support_agent | Không rò salary |
| CDN cache response người dùng đặc quyền | Không tái dùng sai scope/tenant |
| Webhook gửi employee.updated chứa salary cho bên không được phép | Loại field hoặc chặn delivery |
| Audit ghi raw request body có salary | Test phát hiện lộ dữ liệu trong log |
| PIP không tải được field classification/role | Không tự PERMIT field nhạy cảm |
| PDP trả PERMIT cho object nhưng không có property permission | PEP không suy mọi field đều được đọc |
| Policy version cũ còn trong sidecar sau revoke | Kiểm tra TTL, version và trạng thái theo SLA |
| Resource owner thay đổi giữa authz và mutation | Từ chối hoặc xử lý race theo bảo đảm đã định |
| Client gửi trường null để xóa personalPhone | Xét semantics xóa và quyền tương ứng |
| Error response tiết lộ sự tồn tại của salary ở object không có quyền | Không rò thông tin ngoài hợp đồng |
| Field-level authorization trên API chính nhưng bỏ ở GraphQL/export | Test phát hiện lỗ hổng đường phụ |
| Service principal ghi thay người dùng | Kiểm tra actor/effective user/delegated property scope, tránh confused deputy |

**Kiểm thử phải dùng đường thực thi server**, không chỉ chụp UI thiếu một cột. Một test tốt kiểm tra cả **giá trị không xuất hiện trong response**, **database không bị cập nhật**, **event/cache/export không bị lộ**, và audit ghi đúng reason/outcome.

### 17.1. Bài kiểm tra bất biến sau cập nhật

Với một request chỉ được sửa personalPhone:

~~~text
Before:
  emp-81.personalPhone = A
  emp-81.salaryMinorUnits = S
  emp-81.tenantId = north
  emp-81.isAdmin = false

Allowed PATCH personalPhone = B

After (nếu commit thành công):
  personalPhone = B
  salaryMinorUnits = S        (không đổi)
  tenantId = north           (không đổi)
  isAdmin = false            (không đổi)
~~~

Đối với một payload chứa field không được quyền, **toàn bộ dữ liệu** phải giữ nguyên nếu API chọn semantics atomic rejection.

### 17.2. Property-based tests và schema evolution

Ngoài các test case cố định, có thể tạo test sinh tổ hợp field ngẫu nhiên, thử mọi property ngoài allowlist, nhiều cấp nested path và các role/scope khác nhau. Cần có test khi **thêm field mới vào entity**: field mới mặc định **không được đưa ra response hoặc cho phép ghi** cho đến khi policy, schema và kiểm thử được cập nhật có chủ đích.

Đây là ứng dụng thực tế của **deny by default** trong quá trình phát triển schema.

## 18. Bài tập tình huống: hồ sơ nhân viên bị lộ qua field và export

**Bối cảnh:** SaaS quản lý nhân sự có tenant **atlas** và **nova**.

- Nhân viên **An** có quyền xem hồ sơ công việc của mình ở atlas và tự sửa personalPhone.
- **Bình** là support_agent ở atlas, có quyền đọc displayName/workEmail của nhân viên thuộc phạm vi hỗ trợ.
- **Chi** là payroll_reader ở atlas, có quyền đọc salary trong scope, không có quyền sửa.
- **Dũng** là payroll_editor ở atlas, có thể sửa salary khi MFA và approval hợp lệ.
- **Employee emp-A** ở atlas có salary, personalPhone, internalNotes, managerId; **emp-N** ở nova.
- Endpoint **GET /employees/{id}** kiểm tra employee.read nhưng sau đó trả nguyên ORM entity.
- Endpoint **PATCH /employees/{id}** chỉ kiểm tra employee.update rồi cập nhật bằng request body.
- GraphQL cho phép truy vấn employee.salary và employee.manager.personalPhone.
- CSV export và search filter salary chưa có policy riêng.
- CDN cache dùng key chỉ gồm employee ID.
- Một job export do Bình khởi tạo chạy sau khi quyền của Bình bị thay đổi.

**Câu hỏi:**

1. Vì sao kiểm tra employee.read vẫn không bảo vệ salary và internalNotes trong GET?
2. Bình được đọc displayName của emp-A có được nhìn thấy personalPhone hay salary không?
3. An gửi PATCH vừa sửa personalPhone vừa thêm isAdmin=true. Server nên xử lý thế nào?
4. Chi có salary.read; tại sao vẫn không được gửi salaryMinorUnits trong PATCH?
5. Dũng đủ role nhưng thiếu MFA hoặc approval đã hết hạn. Có thể ghi salary không?
6. Nếu Bình gửi URL employee ID thuộc nova nhưng header tenantId=atlas, server phải dùng tenant nào?
7. GraphQL alias, fragment và nested manager phải được bảo vệ ở đâu?
8. Vì sao filter, sort và aggregate theo salary cũng là vấn đề property-level authorization?
9. CSV export có thể dùng trực tiếp response serializer của admin không?
10. CDN cache key employee ID có thể tạo lỗ hổng gì?
11. Job export chạy sau khi role của Bình bị thu hồi cần kiểm tra điều gì?
12. Audit nên ghi gì để phát hiện payload cố sửa salary mà không ghi lộ giá trị salary?
13. Khi thêm trường **bankAccountNumber** vào database, làm sao bảo đảm nó không tự xuất hiện?
14. Nếu authorization trả PERMIT nhưng trước lúc commit, employee chuyển tenant, cần biện pháp gì?

**Gợi ý lời giải:**

1. Quyền object-level chỉ xác nhận truy cập emp-A; **salary/internalNotes là các property riêng** cần policy read/projection, không được serialize entity thô.
2. **Không**, trừ khi Bình có grant riêng theo scope và điều kiện. Role support_agent trong ví dụ chỉ cấp displayName/workEmail.
3. Từ chối toàn bộ mutation nếu contract atomic; **isAdmin** nằm ngoài writable schema và ngoài quyền. Không silently bỏ field đó rồi báo thành công.
4. **Read khác write.** Grant salary.read không bao gồm salary.write.
5. **Không.** MFA và approval là điều kiện ABAC/workflow bắt buộc, không được bỏ qua chỉ vì role phù hợp.
6. Tenant thật từ resource store: emp-N thuộc **nova**; dùng membership/grant của atlas là sai.
7. Tại **resolver/PEP server** cho từng resource/property hoặc projection tương đương; object-level PERMIT không tự cho phép nested field.
8. Chúng có thể suy ra giá trị salary qua thứ tự, số lượng hoặc ngưỡng dù salary không xuất hiện trực tiếp trong JSON.
9. **Không.** Export cần quyền theo action, cột và từng object; không dùng serializer giàu đặc quyền cho người nhận ngoài scope.
10. Response chứa salary do payroll_reader tạo có thể bị trả cho support_agent/employee; cần phân tách projection theo quyền và quản lý cache/revalidation.
11. Căn cứ theo policy: kiểm tra lại user/delegation/property scope tại thời điểm chạy, hoặc chứng minh một ủy quyền đã chốt còn hợp lệ, có scope/expiry/revocation rõ.
12. Ghi actor, requestId, tenant thực, resource, action, requestedProperties, deniedProperties, policyVersion, outcome; **không log salary value**.
13. Dùng DTO/read allowlist, write allowlist và test schema evolution; field mới không tự được đọc/ghi.
14. Dùng transaction/conditional mutation, version/authorization epoch hoặc cơ chế nhất quán tương ứng; không chỉ dựa vào tenant từ request hay PERMIT cũ.

## 19. Checklist thiết kế property-level authorization

- [ ] Có **object-level authorization** và tenant isolation trước khi xét các property.
- [ ] Mỗi property quan trọng có quyền theo **read/write/filter/sort/aggregate/export** khi cần.
- [ ] Các vai trò và grant được ràng buộc với đúng tenant, team, project hoặc object.
- [ ] Dùng **response DTO/allowlist** để field mới không tự lộ ra.
- [ ] Kiểm tra property lồng, relation, array, derived field, alias và GraphQL resolver.
- [ ] Không serialize raw ORM entity ra API, export, webhook hoặc cache ngoài boundary được bảo vệ.
- [ ] Input ghi có schema explicit; field ngoài schema hoặc ngoài quyền bị từ chối.
- [ ] PUT/PATCH/JSON Patch kiểm tra field/path sau canonicalization, kể cả operation move/copy/remove.
- [ ] Quyền write không thay thế validation, approval, workflow hoặc bất biến nghiệp vụ.
- [ ] Từ chối toàn bộ mutation khi có property trái quyền nếu contract yêu cầu atomic.
- [ ] Không nhận role, owner, tenant, policy version hoặc MFA tự khai làm dữ liệu có thẩm quyền.
- [ ] Điều kiện ABAC và explicit DENY được đánh giá theo semantics đã định.
- [ ] PEP thực thi tại server, gồm REST, GraphQL, batch, search, export, job và service-to-service.
- [ ] Cache gắn với principal/tenant/projection/policy version, có invalidation khi quyền đổi.
- [ ] Không dùng PERMIT cũ để vượt revoke, resource move hoặc thay đổi classification.
- [ ] Audit field name và outcome đủ điều tra nhưng không ghi giá trị nhạy cảm.
- [ ] Test object-level, tenant, đọc/ghi, field lồng, schema mới, mass assignment và inference.
- [ ] Có quy trình phê duyệt, version, rollback và đánh giá tác động khi sửa field policy.

## Ghi nhớ

**Property-level authorization làm rõ không chỉ “ai được truy cập đối tượng nào”, mà còn “ai được làm thao tác gì trên từng thuộc tính của đối tượng đó”.** Một PERMIT cho **employee.read** không mặc nhiên cho phép đọc **salary**, và một PERMIT cho **employee.update** không tự cấp quyền viết **tenantId** hay **roleAssignments**. Hệ thống phải xét **principal, action, resource, property và context**, kết hợp RBAC/ABAC, scope theo tenant/object, deny by default và fail closed. **DTO allowlist khi đọc, writable allowlist khi ghi, kiểm soát mọi đường truy xuất dữ liệu tại server, audit và negative tests** là các biện pháp thiết yếu để ngăn lộ dữ liệu và mass assignment trong REST, GraphQL, search, export và các tác vụ bất đồng bộ.





