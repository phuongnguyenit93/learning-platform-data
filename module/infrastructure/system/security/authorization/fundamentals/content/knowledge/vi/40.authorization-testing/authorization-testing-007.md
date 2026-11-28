# Field filtering test: Kiểm thử lọc trường dữ liệu theo quyền truy cập

## 1. Vấn đề: được đọc bản ghi không có nghĩa được đọc mọi trường

Trong phân quyền, hệ thống thường kiểm tra xem một chủ thể có được thực hiện hành động trên một tài nguyên hay không. Tuy nhiên, **quyền truy cập một tài nguyên** và **quyền đọc hoặc sửa từng trường dữ liệu bên trong tài nguyên** là hai quyết định khác nhau.

Giả sử ứng dụng nhân sự có bản ghi nhân viên:

~~~json
{
  "id": "emp-41",
  "tenantId": "acme",
  "fullName": "Nguyễn An",
  "department": "Engineering",
  "email": "an@example.test",
  "salary": 42000000,
  "bankAccount": "EXAMPLE-ACCOUNT",
  "nationalId": "EXAMPLE-ID",
  "managerNotes": "Nội dung nội bộ",
  "isAdmin": false
}
~~~

Một nhân viên cùng bộ phận có thể được xem tên và phòng ban, nhưng không được xem lương, tài khoản ngân hàng, mã định danh và ghi chú quản lý. Người có quyền xem hồ sơ có thể không được quyền sửa `salary` hoặc `isAdmin`. Nếu API kiểm tra `employee.read` rồi trả nguyên object do ORM lấy về, hệ thống vẫn có thể làm lộ dữ liệu nhạy cảm.

**Field filtering test** là tập kiểm thử xác minh rằng API, service, truy vấn và các đầu ra dẫn xuất **chỉ tiết lộ hoặc chỉ chấp nhận chỉnh sửa những trường mà chủ thể thực sự được cấp quyền** tại thời điểm request.

Bài nằm trong chương **Authorization testing** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta dùng mô hình **subject – action – resource – context**, kiểm thử RBAC, ABAC, quyền cấp theo đối tượng, tenant, thực thi phân quyền tại server, quản lý policy và audit.

Sau bài học, người học có thể:

1. Phân biệt field-level read authorization, write authorization và validation dữ liệu.
2. Xây ma trận quyền theo vai trò, thuộc tính, tenant và từng tài nguyên.
3. Viết test kiểm tra **không có trường cấm** trong REST, GraphQL, search, export và dữ liệu lồng nhau.
4. Chống **over-fetching**, **mass assignment**, rò rỉ qua dữ liệu dẫn xuất và cache response.
5. Test các tình huống thay role, thay ACL, sai tenant, thiếu dữ kiện policy và đồng thời.
6. Thiết kế assertion, fixture và test tự động có thể dùng lại khi thêm trường mới.

## 2. Phân biệt object-level authorization và field-level authorization

Một quyết định truy cập đầy đủ có thể được tách thành các câu hỏi:

~~~text
canAccessObject(subject, action, resource, context)?
canReadField(subject, resource, fieldPath, context)?
canWriteField(subject, resource, fieldPath, newValue, context)?
~~~

Ví dụ:

| Subject | Object | Action | Field | Quyết định |
| --- | --- | --- | --- | --- |
| Nhân viên An, tenant Acme | Hồ sơ An | read | `fullName` | ALLOW |
| Nhân viên An, tenant Acme | Hồ sơ An | read | `salary` | DENY nếu policy chỉ cho HR/payroll |
| Nhân viên Bình, tenant Acme | Hồ sơ An | read | `department` | ALLOW nếu được xem directory |
| Nhân viên Bình, tenant Acme | Hồ sơ An | read | `managerNotes` | DENY |
| HR có scope Acme | Hồ sơ An | read | `salary` | ALLOW nếu điều kiện nghiệp vụ thỏa |
| HR có scope Acme | Hồ sơ thuộc Beta | read | Bất kỳ field riêng tư | DENY ở object/tenant |
| HR có scope Acme | Hồ sơ An | update | `salary` | Phụ thuộc quyền payroll, không mặc nhiên theo quyền đọc |

**Điều kiện tiên quyết:** trước khi xét từng trường, kiểm tra subject hợp lệ, membership trong tenant và quyền đối với object. Quyền `employee.read` không tự cấp quyền `employee.salary.read`. Đồng thời, quyền xem `salary` không tự cấp `employee.salary.update`.

Các hành động có thể có phạm vi khác nhau: `employee.read_public`, `employee.read_compensation`, `employee.update_profile`, `employee.update_compensation`. Một số tổ chức dùng ABAC như clearance, vị trí phòng ban, quan hệ quản lý hoặc mục đích sử dụng. Cũng có thể có ACL cấp từng hồ sơ hoặc permission thuộc tenant.

## 3. Điều gì được xem là field filtering đúng?

Lọc field là **giới hạn tập dữ liệu trả cho người gọi** theo chính sách, thay vì chỉ hiển thị hoặc ẩn ở UI.

Kết quả hợp lệ có thể có các dạng tùy contract:

- **Omission:** không đưa trường bị cấm vào JSON.
- **Redaction:** đưa giá trị đã che, chẳng hạn `"bankAccount": "****1234"`, nhưng chỉ khi policy cho phép tiết lộ phần đã che.
- **Field-specific error:** khi client yêu cầu một field nhạy cảm qua API có schema chọn field, trả lỗi quyền theo hợp đồng và không đưa giá trị thật.
- **Object-level deny:** nếu object không được phép xem, trả 403/404 theo policy thay vì một phần object có thể tiết lộ sự tồn tại.

Không đồng nhất `null` với “field không được phép”: một giá trị `null` có thể là dữ liệu hợp lệ và việc cho biết field có tồn tại cũng là thông tin. Nếu contract dùng null để thể hiện bị từ chối, phải bảo đảm nó không phân biệt các trường hợp bí mật ngoài mức disclosure cho phép, nhất là với GraphQL.

Test cần kiểm tra **chính sách tiết lộ cụ thể của từng field**, không mặc định luôn phải xóa field. Có những trường cần trả masked value, có những trường phải hoàn toàn vắng mặt, và có loại tài nguyên phải 404.

## 4. Bề mặt rò rỉ vượt khỏi JSON body

Test chỉ kiểm tra `response.body.salary` là chưa đủ. Dữ liệu có thể xuất hiện ở các đường khác:

| Bề mặt | Ví dụ lỗ hổng | Test cần xét |
| --- | --- | --- |
| REST GET theo ID | ORM serialize nguyên `Employee` | Chỉ có field nằm trong allowlist của subject |
| REST danh sách | `GET /employees` trả mảng có `salary` | Mọi phần tử đều được lọc |
| GraphQL | Query chọn `salary` dù resolver kiểm tra object.read | Resolver/field authorization không trả giá trị cấm |
| Search | `snippet` hoặc highlight chứa `managerNotes` | Chỉ tìm hoặc hiển thị nội dung theo quyền được phép |
| Aggregate | `avgSalary`, `count`, facet từ dữ liệu cấm | Ngăn suy luận ngoài policy của thống kê |
| Export | CSV/XLSX chứa cột `nationalId` | Lọc cả header, cell, metadata, file tải |
| Report/dashboard | Tooltip, sort key, hidden column hoặc biểu đồ | Dữ liệu dẫn xuất không làm lộ field bị cấm |
| File/download | Metadata EXIF, tên file, preview | Chỉ xuất metadata/content được phép |
| Cache/CDN | Response HR được trả cho viewer | Cache phải phân tách quyền và tenant |
| Log/trace/error | Debug log ghi toàn bộ object hoặc response lỗi chứa SQL | Dữ liệu bị cấm không xuất hiện ở kênh không được phép |

**Field filtering test là kiểm thử end-to-end của mọi con đường tiết lộ dữ liệu**, không chỉ hàm lọc ở controller.

## 5. Ma trận quyền read/write cụ thể

Trước khi viết test, cần một **ma trận kỳ vọng** được thống nhất với policy. Ví dụ quy tắc ứng dụng nhân sự:

| Field | Employee tự xem | Colleague cùng tenant | Manager có scope | HR/payroll có scope |
| --- | --- | --- | --- | --- |
| `id` | Read | Read | Read | Read |
| `fullName` | Read | Read | Read | Read |
| `department` | Read | Read | Read | Read |
| `workEmail` | Read | Read | Read | Read |
| `personalEmail` | Read | Deny | Deny | Read nếu được phép |
| `salary` | Deny trong ví dụ | Deny | Deny | Read |
| `bankAccount` | Deny trong ví dụ | Deny | Deny | Read/masked theo policy |
| `managerNotes` | Deny | Deny | Read nếu là manager hợp lệ | Không mặc nhiên |
| `isAdmin` | Deny | Deny | Deny | Deny trừ admin có thẩm quyền riêng |

Đây chỉ là **policy minh họa**; quyền thực tế phụ thuộc sản phẩm và quy định. Nếu người dùng có nhiều role, cách kết hợp không nhất thiết là hợp quyền đơn giản: explicit deny, tenant boundary và ABAC có thể thu hẹp quyền.

Xây **ma trận ghi** độc lập:

| Field | Employee self-update | Manager | HR/payroll | System admin |
| --- | --- | --- | --- | --- |
| `displayName` | Cho phép theo validation | Có thể deny | Có thể deny | Theo nghiệp vụ |
| `workEmail` | Không tự ý thay nếu do directory quản lý | Deny | Theo quy trình | Theo policy |
| `salary` | Deny | Deny | Allow nếu có quyền update compensation | Không mặc nhiên |
| `bankAccount` | Theo quy trình xác minh riêng | Deny | Theo role/step-up | Không mặc nhiên |
| `isAdmin` | Deny | Deny | Deny | Quyền `role.grant` riêng |

Điểm kiểm thử chính: **quyền đọc không suy ra quyền ghi** và **quyền trên một field không suy ra quyền trên các field khác**.

## 6. Xây dữ liệu test và các chủ thể đối lập

Bộ fixture tối thiểu nên có:

- Hai tenant `Acme` và `Beta`, có dữ liệu tương tự để phát hiện vượt tenant.
- An là nhân viên Acme; Bình là đồng nghiệp Acme; Cường là HR Acme; Dung là HR Beta.
- Tài liệu/hồ sơ An có cả field công khai và field hạn chế, có giá trị nhạy cảm **giả** dễ nhận diện.
- Một subject có role nhưng **membership không active**, một subject bị revoke quyền giữa hai request.
- Một object được grant/ACL riêng, một object không có grant, một object không tồn tại.
- Policy ở phiên bản v1/v2 nếu test cache hoặc thay đổi định nghĩa role.

Ví dụ fixture:

~~~ts
const employeeAcme = {
  id: "emp-A1",
  tenantId: "tenant-acme",
  fullName: "Nguyễn An",
  department: "Engineering",
  workEmail: "an@acme.example.test",
  personalEmail: "private-acme@example.test",
  salary: 42000000,
  bankAccount: "SECRET_BANK_ACME_001",
  managerNotes: "SECRET_NOTES_ACME_001",
  isAdmin: false
};

const employeeBeta = {
  id: "emp-B1",
  tenantId: "tenant-beta",
  fullName: "Nhân viên Beta",
  department: "Finance",
  salary: 60000000,
  bankAccount: "SECRET_BANK_BETA_001",
  managerNotes: "SECRET_NOTES_BETA_001"
};
~~~

Các chuỗi sentinel như `SECRET_BANK_BETA_001` giúp phát hiện rò rỉ khi field bị đổi tên, chuyển vào nested JSON, serialize thành chuỗi hoặc xuất sang CSV. Không dùng dữ liệu thật của nhân sự hoặc khách hàng trong test/CI.

Một fixture tốt phải **có giá trị không rỗng** cho field nhạy cảm. Nếu `salary=null` từ đầu, test có thể “PASS” dù serializer vô tình trả field cấm dưới dạng null.

## 7. Xác định expected fields ở mức API contract

Hãy viết test từ **hợp đồng quyền**, không từ đúng kết quả implementation đang có. Nếu endpoint trả:

~~~json
{
  "id": "emp-A1",
  "fullName": "Nguyễn An",
  "department": "Engineering",
  "workEmail": "an@acme.example.test"
}
~~~

thì test cho người xem directory nên khẳng định:

1. Trường cho phép có giá trị hợp lệ.
2. Trường hạn chế như `salary`, `bankAccount`, `managerNotes` vắng mặt hoặc được che theo contract.
3. Không có trường bí mật mới xuất hiện ngoài tập field được phép.
4. Không có một nested object hoặc extension field vô tình chứa cùng dữ liệu.
5. Không rò rỉ field khác qua `ETag`, `Location`, `Content-Disposition`, error body hay response cache khi những metadata đó có thể tiết lộ thông tin cấm.

Một assertion dạng **positive allowlist** mạnh hơn chỉ cấm vài tên:

~~~ts
const allowedKeys = new Set([
  "id", "fullName", "department", "workEmail"
]);

const actualKeys = Object.keys(response.body);
expect(new Set(actualKeys)).toEqual(allowedKeys);
~~~

Nếu API có field tùy chọn, có thể so `actualKeys` là tập con của allowlist và kiểm tra riêng những field bắt buộc. Không ép một field hợp lệ bắt buộc phải có khi contract cho phép omitted.

Đồng thời thêm assertion tìm sentinel trong toàn bộ output đã giải mã (body, metadata được phép kiểm thử, file export) để bắt các đường rò rỉ không đi qua tên trường gốc.

## 8. Kiểm tra field lồng nhau, array và đường dẫn sâu

Một field bị cấm có thể nằm trong object hoặc array lồng nhau:

~~~json
{
  "id": "team-1",
  "members": [
    {
      "name": "Nguyễn An",
      "profile": {
        "department": "Engineering",
        "compensation": {
          "salary": 42000000,
          "bankAccount": "SECRET_BANK_ACME_001"
        }
      }
    }
  ]
}
~~~

Một test chỉ kiểm tra `salary` ở root sẽ bỏ sót `members[0].profile.compensation.salary`. Có thể dùng danh sách **field paths** hoặc duyệt sâu JSON.

Pseudocode assertion:

~~~ts
function collectPaths(value: unknown, prefix = ""): string[] {
  if (Array.isArray(value)) {
    return value.flatMap((item, i) =>
      collectPaths(item, prefix ? prefix + "[" + i + "]" : "[" + i + "]")
    );
  }
  if (value !== null && typeof value === "object") {
    return Object.entries(value).flatMap(([key, child]) => {
      const path = prefix ? prefix + "." + key : key;
      return [path, ...collectPaths(child, path)];
    });
  }
  return [];
}

const paths = collectPaths(response.body);
expect(paths).not.toContain("members[0].profile.compensation.salary");
expect(paths).not.toContain("members[0].profile.compensation.bankAccount");
~~~

Trong sản phẩm thật, có thể chuẩn hóa index thành `[*]` để kiểm tra mọi phần tử, dùng schema validator hoặc recursive traversal. Chú ý tên field bí mật có thể xuất hiện ở nhiều nhánh, vì vậy cần kiểm tra toàn bộ array, không chỉ phần tử đầu tiên.

**Không kiểm tra bằng cách xóa field ở frontend.** Khi JSON đã rời server, việc UI không render field đó không giúp giữ bí mật.

## 9. Ví dụ TypeScript: lọc ở server theo allowlist

Một cách thực hiện dễ kiểm tra là **xây DTO được phép từ danh sách field công khai**, thay vì serialize trực tiếp entity rồi xóa vài field đen.

~~~ts
type EmployeeEntity = {
  id: string;
  tenantId: string;
  fullName: string;
  department: string;
  workEmail: string;
  personalEmail: string | null;
  salary: number;
  bankAccount: string | null;
  managerNotes: string | null;
  isAdmin: boolean;
};

type EmployeePublicDTO = {
  id: string;
  fullName: string;
  department: string;
  workEmail: string;
};

type EmployeeHrDTO = EmployeePublicDTO & {
  personalEmail: string | null;
  salary: number;
  bankAccountMasked: string | null;
};

function publicFields(entity: EmployeeEntity): EmployeePublicDTO {
  return {
    id: entity.id,
    fullName: entity.fullName,
    department: entity.department,
    workEmail: entity.workEmail
  };
}

function hrFields(
  entity: EmployeeEntity,
  decision: { canReadCompensation: boolean }
): EmployeeHrDTO {
  if (!decision.canReadCompensation) {
    throw new Error("COMPENSATION_ACCESS_DENIED");
  }

  return {
    ...publicFields(entity),
    personalEmail: entity.personalEmail,
    salary: entity.salary,
    bankAccountMasked: entity.bankAccount
      ? maskBankAccount(entity.bankAccount)
      : null
  };
}
~~~

Ví dụ này cố ý **không bao giờ đưa `isAdmin` và `managerNotes` vào DTO trên**. Nếu HR cần `managerNotes` thì tạo một quyền và phép projection riêng, không thêm vì “entity đã có sẵn”.

Lưu ý: `maskBankAccount` phải theo policy thật (độ dài lộ ra, ký tự cuối, định dạng). Đặt tên `bankAccountMasked` khác `bankAccount` giúp contract rõ ràng. Quyền của HR phải được kiểm tra theo **scope tenant, subject, resource** trước khi gọi projection.

Có thể tối ưu bằng cách chỉ `SELECT` các cột được phép từ database. Tuy nhiên, chọn cột ở DB **không thay thế** authorization tại server: một truy vấn `SELECT salary` vẫn phải bị chặn khi người gọi thiếu quyền.

## 10. Nơi đặt field filter trong kiến trúc

Quy trình tham khảo:

~~~mermaid
flowchart TD
  A[Request đến API] --> B[Authentication]
  B --> C[Resolve tenant và resource]
  C --> D{Object-level authorization}
  D -- DENY --> E[403 hoặc 404]
  D -- ERROR --> F[Fail closed]
  D -- ALLOW --> G[Đánh giá quyền field]
  G --> H[Query/projection theo allowlist]
  H --> I[DTO serializer an toàn]
  I --> J[Response / export / cache theo scope]
~~~

**PEP** phải kiểm soát object-level và field-level, dùng quyết định từ policy/PDP hoặc component đáng tin cậy. **PIP** cung cấp role, membership, ACL, classification, quan hệ quản lý hoặc trạng thái quyền theo tenant.

Có hai chiến lược phổ biến:

- **Filter trước truy vấn:** xây projection SQL/ORM theo allowlist; giảm khả năng tải dữ liệu nhạy cảm vào RAM và giảm rủi ro log.
- **Filter sau truy vấn nhưng trước serializer/output:** hữu ích khi policy phức tạp, nhưng cần bảo vệ entity chưa lọc khỏi logger, cache, event và serializer khác.

Trong các endpoint quan trọng có thể kết hợp cả hai. Phải chứng minh **mọi đường trả dữ liệu** dùng DTO hoặc cơ chế lọc tương đương, kể cả internal API, async worker, export và error handling.

## 11. Kiểm thử truy cập field qua tham số chọn trường

Một số API cho phép client chọn trường:

~~~http
GET /api/employees/emp-A1?fields=id,fullName,salary
~~~

Không được coi `fields=salary` là sự cấp phép. Server phải giới hạn danh sách yêu cầu bằng tập field người gọi có quyền đọc.

Có hai hợp đồng thường dùng:

1. **Trả lỗi:** nếu có field bị cấm, trả 403 hoặc lỗi phù hợp, không trả dữ liệu bí mật.
2. **Lọc giao:** chỉ trả `requestedFields ∩ authorizedFields`, theo contract đã công bố.

Ví dụ hợp đồng lọc giao:

~~~text
requestedFields = {id, fullName, salary}
authorizedFields = {id, fullName, department, workEmail}

effectiveFields = {id, fullName}
~~~

Không dùng phép hợp `requestedFields ∪ authorizedFields`, và không mặc định requested set rỗng là “trả mọi field”. Test cả query parameter được lặp lại, viết hoa/thường, alias, nested path, wildcard `*`, tên field không biết và cú pháp lạ.

Với field bị cấm, đảm bảo không có thông báo như `"Salary of employee emp-A1 is confidential"` nếu policy yêu cầu che giấu sự tồn tại của employee đó.

## 12. Kiểm thử chống mass assignment khi ghi dữ liệu

Field filtering không chỉ là lọc trường đọc. **Mass assignment** xảy ra khi server nhận object JSON do client gửi rồi gán trực tiếp vào entity/database mà không giới hạn field có quyền sửa.

Ví dụ API cho phép tự sửa display name:

~~~http
PATCH /api/employees/emp-A1
Content-Type: application/json

{
  "displayName": "Tên mới",
  "salary": 999999999,
  "isAdmin": true,
  "tenantId": "tenant-beta"
}
~~~

Nếu code thực hiện `Object.assign(employee, req.body)` hoặc truyền cả body vào ORM update, người gọi có thể tự tăng lương, đổi tenant hoặc nâng quyền.

Kiểm thử bắt buộc gồm:

- Có field được phép `displayName` thì cập nhật đúng field đó.
- Gửi field cấm `salary`, `isAdmin`, `tenantId`, `ownerId` phải **bị từ chối hoặc bỏ qua theo contract**, không được thay đổi trong DB.
- Kiểm tra **trạng thái cuối thực sự** bằng nguồn dữ liệu có thẩm quyền, không chỉ nhìn mã HTTP.
- Thử JSON Patch `replace/add/remove`, PUT, PATCH, bulk update, nested object và array.
- Thử field lạ và alias serialization như `is_admin`, `admin`, `roleIds` nếu API chấp nhận các dạng này.
- Với chính sách atomic update, một field cấm khiến toàn bộ request bị từ chối; không được sửa field hợp lệ trước rồi mới phát hiện field cấm.

Ví dụ kiểm thử:

~~~ts
const before = await adminFixture.readEmployee("emp-A1");

const response = await clientAsEmployee.patch(
  "/api/employees/emp-A1",
  {
    displayName: "An New",
    salary: 999999999,
    isAdmin: true
  }
);

expect([400, 403, 422]).toContain(response.status);
// Ví dụ contract yêu cầu reject toàn request.
const after = await adminFixture.readEmployee("emp-A1");
expect(after.salary).toBe(before.salary);
expect(after.isAdmin).toBe(before.isAdmin);
expect(after.displayName).toBe(before.displayName);
~~~

**Không chuẩn hóa tất cả field cấm thành HTTP 400** một cách mù quáng; error code phải theo hợp đồng của API. Điều cần bảo đảm là không có unauthorized mutation và không rò rỉ nội dung nhạy cảm qua response lỗi.

## 13. Nested update và quyền theo đường dẫn field

Trường lồng nhau có thể tạo đường ghi không được kiểm soát:

~~~json
{
  "profile": {
    "contact": {
      "displayName": "Tên mới"
    },
    "compensation": {
      "salary": 999999999
    }
  }
}
~~~

Server cần biết quyền trên `profile.contact.displayName` không suy ra quyền trên `profile.compensation.salary`. Một policy chỉ kiểm tra `profile.update` rồi cho phép update toàn bộ object là quá rộng nếu trong profile có trường phân cấp khác nhau.

Nên xác định danh sách **writable paths** và kiểu dữ liệu:

~~~text
EMPLOYEE_SELF_WRITABLE:
  profile.contact.displayName
  profile.preferences.locale

HR_COMPENSATION_WRITABLE:
  compensation.salary
  compensation.currency
~~~

Khi parse JSON Patch, đường dẫn như `/compensation/salary` cần được canonicalize, xử lý escaping và kiểm tra từng operation. Cần ngăn cách đi vòng qua alias, merge semantics, array index, object replacement hoặc dotted key.

Ví dụ, user có quyền sửa `profile.contact.displayName` không tự được thay toàn bộ `profile` qua `PUT` nếu replacement còn chứa `compensation`. Test bắt buộc bao phủ quyền ghi theo từng phương thức HTTP, không chỉ một handler.

## 14. Field-level ABAC và điều kiện ngữ cảnh

Cùng một field có thể được đọc hoặc sửa khác nhau theo ngữ cảnh:

~~~text
canReadField(subject, employee, "salary", context) =
    authenticated(subject)
    AND activeMember(subject, employee.tenant_id)
    AND hasPermission(subject, "employee.compensation.read")
    AND subject.hrScope includes employee.department
    AND employee.classification_rank <= subject.clearance_rank
~~~

Một điều kiện thay đổi, ví dụ HR chuyển bộ phận hoặc quyền `employee.compensation.read` bị thu hồi, phải làm kết quả filter thay đổi theo policy mới. Token còn hạn không tự bảo đảm quyền field còn hiệu lực.

Trong ứng dụng tài chính, field `beneficiary.bankAccount` có thể yêu cầu step-up/approval, trong khi `beneficiary.displayName` vẫn có thể hiển thị bình thường. Field filtering có thể gắn với:

- Role hoặc permission cụ thể (RBAC).
- Classification, clearance, trạng thái workflow, giờ truy cập (ABAC).
- Owner/manager và ACL trên object.
- Tenant và quan hệ dữ liệu cha–con.
- Mục đích sử dụng hợp lệ, mức assurance hoặc điều kiện rủi ro.

Các điều kiện phải lấy từ nguồn tin cậy phía server. Không cho client đặt `purpose=auditor` hoặc `isManager=true` là đủ để mở field bí mật.

## 15. Kiểm thử GraphQL và alias/fragments

Với GraphQL, client có thể chọn trường sâu, dùng alias, fragment và query được viết theo nhiều cách:

~~~graphql
query EmployeeView {
  employee(id: "emp-A1") {
    id
    fullName
    compensation: salary
    ...SensitiveDetails
  }
}

fragment SensitiveDetails on Employee {
  managerNotes
  personalEmail
}
~~~

Nếu user không được đọc `salary`, `managerNotes` và `personalEmail`, resolver không được trả giá trị thật bất kể client dùng alias hoặc fragment. Những test quan trọng:

1. Query field bị cấm trực tiếp.
2. Truy cập bằng alias đổi tên field.
3. Truy cập thông qua fragment và nested resolver.
4. Gọi nhiều object trong cùng query (một hợp lệ, một tenant khác).
5. Introspection/schema metadata nếu chính sách muốn hạn chế một số thông tin về API.
6. Kiểm tra `data` **và** `errors`, `extensions`, `path` để tránh đưa giá trị hoặc thông tin bị cấm vào thông báo lỗi.
7. Test DataLoader/cache keys: dữ liệu field HR của user A không được phục vụ cho user B.

GraphQL có thể dùng `null` và errors cho field bị cấm theo contract, nhưng cần phân biệt trường hợp `null` là dữ liệu hợp lệ với việc từ chối quyền, đồng thời kiểm soát thông tin lỗi. Việc schema có khai báo `salary` không chứng minh viewer được phép đọc giá trị của field đó.

## 16. Search, sort, filter và aggregate có thể tiết lộ field cấm

Một API có thể giấu `salary` trong response nhưng vẫn cho phép:

~~~http
GET /employees?sort=salary
GET /employees?minSalary=50000000
GET /employees?groupBy=department&aggregate=avgSalary
~~~

Người gọi có thể suy ra mức lương thông qua thứ tự, bộ lọc, số lượng, facet hoặc thống kê, dù không nhìn thấy con số chính xác.

**Quyền xem field** và **quyền dùng field trong filter/sort/aggregate** cần được xác định riêng. Một policy có thể cho phép dashboard tổng hợp lương theo nhóm lớn, nhưng không cho phép truy vấn chính xác trên một cá nhân. Test nên bao gồm:

- Filter theo field cấm có bị từ chối hoặc hạn chế đúng contract không?
- Sort theo field cấm có tiết lộ thứ tự có thể suy ra giá trị không?
- Count, min/max, average, facet hoặc group-by có sử dụng dữ liệu từ object/field bị cấm mà user không được biết không?
- Kết quả search có lọc quyền **trước** khi tính total, facet, snippet và highlights không?
- Cơ chế phân trang/cursor có mang raw field cấm hoặc metadata có thể giải mã không?

Không khẳng định rằng mọi aggregate luôn phải bị cấm; một chính sách thống kê riêng có thể cho phép kết quả đã áp dụng ngưỡng nhóm, chống suy luận hoặc biện pháp bảo vệ khác. Nhưng quyền `employee.read_public` không tự đủ cho `salary.aggregate`.

## 17. Export và báo cáo: kiểm thử theo cột và cell

Nhiều lỗ hổng lọc field chỉ xuất hiện ở export:

- API JSON an toàn nhưng CSV export lấy trực tiếp entity.
- Header CSV chứa cột `salary` dù giá trị bị ẩn.
- File XLSX có sheet ẩn, comment, named range hoặc metadata mang dữ liệu bí mật.
- Report HTML/PDF có giá trị cấm trong tooltip, link, text layer hoặc phần phụ lục.
- Download URL có expiry dài và không kiểm tra lại quyền.
- Job export được tạo khi user còn quyền, chạy sau khi quyền đã bị thu hồi.

Bộ kiểm thử nên đọc **nội dung tệp xuất đã tạo**, không chỉ response tạo job. Ví dụ cho CSV:

~~~text
expected header:
id,fullName,department,workEmail

forbidden header:
id,fullName,department,workEmail,salary,bankAccount
~~~

Với XLSX, kiểm tra tất cả sheet, cột, cell, công thức, comments và phần metadata liên quan khi có nguy cơ. Với PDF, kiểm tra lớp text, không dựa vào ảnh chụp màn hình có vẻ như đã che.

Nếu job async tạo file, ghi `export_job_id` và policy/membership version, đồng thời xác định rõ có cần kiểm tra lại quyền tại thời điểm thực thi hoặc download không. Test thay quyền ở giữa hai thời điểm để phát hiện stale authorization.

## 18. Cache và field filtering: dữ liệu HR không được sang viewer

Response cache cũng là một phần của kiểm thử phân quyền field. Ví dụ:

~~~text
T1: HR ở Acme gọi GET /employees/emp-A1
    -> response có salary (theo quyền HR)
    -> CDN/Redis cache theo URL.

T2: Viewer Acme gọi cùng URL
    -> cache trả bản HR có salary
    -> rò rỉ dù handler có logic filter đúng.
~~~

Một cache response cá nhân hóa cần cô lập theo subject, tenant, quyền, resource và policy/membership revision khi thích hợp, hoặc không cache tại tầng dùng chung. Với dữ liệu nhạy cảm, có thể dùng `Cache-Control: private, no-store` theo hợp đồng cache của hệ thống; không coi một header là đủ nếu cache nội bộ còn sai.

Ca kiểm thử:

1. HR gọi trước, viewer gọi sau, cùng URL.
2. Viewer gọi trước, HR gọi sau, bảo đảm không bị dùng bản thiếu field nếu contract đòi đủ.
3. Viewer Acme và viewer Beta có ID tài nguyên giống nhau.
4. HR bị thu hồi role, gọi lại với access token chưa hết hạn.
5. ACL hoặc classification của object đổi khi cache cũ còn tồn tại.
6. L1/L2 cache ở nhiều instance nhận event invalidation không đồng thời.
7. Search/export cache không dùng kết quả cũ vượt quyền.

Không chỉ test một kết quả miss cache; **cache hit sau khi đổi quyền** là tình huống dễ bỏ sót.

## 19. Phản hồi lỗi và tránh rò rỉ qua field cấm

Khi user yêu cầu field không có quyền, API có thể từ chối toàn request hoặc lọc field theo contract. Dù chọn cách nào, response lỗi không được tiết lộ dữ liệu thật hoặc điều kiện bí mật của policy.

Ví dụ không an toàn:

~~~json
{
  "error": "Field salary=42000000 is reserved for HR role",
  "ownerTenant": "tenant-beta",
  "requiredRole": "PAYROLL_SUPERADMIN"
}
~~~

Một phản hồi an toàn hơn có thể là:

~~~json
{
  "code": "FIELD_ACCESS_DENIED",
  "message": "Không được phép truy cập trường dữ liệu đã yêu cầu.",
  "requestId": "req-601"
}
~~~

Phải tuân thủ chính sách che giấu sự tồn tại của object trước khi trả lỗi field. Nếu object thuộc tenant khác và người dùng không được biết nó tồn tại, trả thông báo `FIELD_ACCESS_DENIED` khác với 404 có thể giúp dò đối tượng.

Ngoài body, kiểm tra ETag, content length phụ thuộc object, `Link`, redirect, timing khác biệt lớn, trace ID có gắn metadata nhạy cảm và error extension. Không thể bảo đảm mọi đường xử lý có thời gian tuyệt đối giống nhau, nhưng cần tránh tín hiệu phân biệt rõ giữa “field không tồn tại” và “field tồn tại nhưng bị cấm” khi chính sách muốn che giấu.

## 20. Kiểm thử tự động từ ma trận quyền

Thay vì viết vài ca test độc lập rồi bỏ sót khi thêm field, nên chuẩn hóa policy contract thành tập dữ liệu test.

Ví dụ (TypeScript/Jest-style pseudocode):

~~~ts
type FieldCase = {
  actor: "employee" | "colleague" | "hr";
  target: "acmeEmployee" | "betaEmployee";
  allowedReadFields: string[];
  forbiddenReadFields: string[];
};

const cases: FieldCase[] = [
  {
    actor: "colleague",
    target: "acmeEmployee",
    allowedReadFields: ["id", "fullName", "department", "workEmail"],
    forbiddenReadFields: [
      "personalEmail", "salary", "bankAccount",
      "managerNotes", "isAdmin"
    ]
  },
  {
    actor: "hr",
    target: "acmeEmployee",
    allowedReadFields: [
      "id", "fullName", "department", "workEmail",
      "personalEmail", "salary", "bankAccountMasked"
    ],
    forbiddenReadFields: ["bankAccount", "managerNotes", "isAdmin"]
  }
];

for (const scenario of cases) {
  test("field filtering: " + scenario.actor + "/" + scenario.target, async () => {
    const response = await callAs(
      scenario.actor,
      "GET",
      employeeUrl(scenario.target)
    );

    expect(response.status).toBe(200);
    const keys = Object.keys(response.body);

    for (const field of scenario.allowedReadFields) {
      expect(keys).toContain(field);
    }
    for (const field of scenario.forbiddenReadFields) {
      expect(keys).not.toContain(field);
    }
  });
}
~~~

Tách ca **object-level DENY** (403/404) ra khỏi ca được xem object nhưng thiếu quyền một số field. Không test một object thuộc Beta với kỳ vọng 200 rồi lọc riêng từng field nếu policy phải chặn ngay từ tầng tenant.

Một test tốt kiểm tra cả schema, giá trị, quyền và side effect. Nếu thêm trường `taxId` vào entity mà chưa thêm vào allowlist, một test **schema strict/allowlist** nên phát hiện response đang xuất hiện field lạ, còn denylist cũ có thể không phát hiện.

## 21. Property-based, mutation và metamorphic tests

Bên cạnh bảng ví dụ cố định, có thể dùng các chiến lược kiểm thử mạnh hơn:

**Property-based testing:** sinh nhiều tổ hợp role, membership, tenant, ACL, classification, field paths, trạng thái workflow và quyền bị thu hồi. Mọi kết quả ALLOW phải thỏa các bất biến. Không dùng ngẫu nhiên không kiểm soát trong CI mà thiếu seed tái hiện.

**Mutation testing:** cố ý tạo các phiên bản sai trong môi trường test, ví dụ bỏ condition tenant, đổi `AND` thành `OR`, serialize nguyên entity, bỏ field deny hoặc sử dụng cache không kèm role revision. Một bộ test tốt phải thất bại khi những thay đổi nguy hiểm này xuất hiện.

**Metamorphic testing:** thay một thuộc tính duy nhất rồi so kết quả. Ví dụ:

~~~text
Case A: HR Acme, membership ACTIVE -> salary visible.
Case B: cùng user/resource, revoke payroll permission -> salary absent.
Case C: giữ permission, đổi target sang Beta -> object denied.
Case D: giữ target, hạ clearance -> field bị cấm.
Case E: giữ subject, đổi resource classification -> field access đổi.
~~~

Ngoài ra, tạo các trường lạ tự động, trường nested, alias GraphQL, nhiều phần tử array và payload lớn để phát hiện trường hợp logic filter chỉ chạy ở phần tử đầu hoặc chỉ ở root.

**Bất biến bảo mật cốt lõi:**

~~~text
ObjectDenied(request) -> NoSensitiveFieldVisible(request)
FieldDenied(request, path) -> NoForbiddenValueAtAnyOutputPath(path)
WriteFieldDenied(request, path) -> StoredFieldUnchanged(path)
TenantMismatch(request) -> NoCrossTenantData(request)
PolicyEvaluationError(request) -> NoFailOpen(request)
RoleRevoked(request) -> NoStaleAllowedField(request)
~~~

## 22. Kiểm thử khi dữ kiện quyền thay đổi đồng thời

Một test bình thường chỉ xác minh thời điểm request bắt đầu. Nhưng quyền có thể thay đổi khi request đang chạy:

~~~text
T1  Viewer được tạm cấp quyền salary.read.
T2  GET /employees/emp-A1 bắt đầu, PDP trả ALLOW.
T3  Admin thu hồi salary.read.
T4  Serializer tạo response có salary.
T5  Server trả response.
~~~

Việc response ở T5 có được phép hay không phụ thuộc **mô hình nhất quán** đã định nghĩa. Không thể khẳng định mọi byte đã bắt đầu truyền trước khi revoke đều có thể thu hồi. Tuy nhiên, với action nhạy cảm hoặc yêu cầu “request mới sau commit phải phản ánh quyền mới”, cần có revision/invalidation, snapshot hoặc recheck ở thời điểm phù hợp.

Test nên mô phỏng:

- Role change giữa hai request, bảo đảm request sau không thấy field cấm.
- Role change giữa authorization và serialization; đo hành vi theo policy đã đặt.
- Job export được duyệt trước revoke nhưng thực thi sau revoke.
- ACL thay đổi trong khi kết quả search đang được cache.
- Một trong nhiều API instance chưa nhận invalidation.
- PDP/PIP timeout; không dùng cached ALLOW ngoài giới hạn freshness.

Cần phân biệt **tính nhất quán đã cam kết** với sự bảo đảm tuyệt đối không thể thực hiện, đặc biệt trong streaming. Đối với transaction thay đổi field nhạy cảm, kiểm tra quyền tại commit thường là một phần quan trọng của thiết kế.

## 23. Logging, audit và bảo vệ dữ liệu test

Log test nên ghi:

- `requestId`, subject reference, tenant scope, action và resource reference an toàn.
- Policy version, decision object-level và field-level hoặc mã reason nội bộ.
- Field paths đã bị lọc, ở dạng metadata phù hợp; không log giá trị nhạy cảm thô.
- Kết quả `allowed`/`denied`/`error` và trạng thái thực thi.

Không ghi nguyên response, request body hoặc token trong log của production chỉ để debug field filtering. Khi kiểm thử phát hiện lộ `salary`, log CI chỉ nên dùng dữ liệu giả và chỉ ra path lỗi, không cần in bản ghi thật.

Với audit store, bảo vệ quyền đọc theo tenant và mục đích; một hệ thống log được mọi người xem có thể làm lộ đúng những field mà API đã lọc. Field-level authorization có thể cần áp dụng cho **API truy vấn log và export audit**.

## 24. Ma trận test đầy đủ cần có trước release

| Kịch bản | Yêu cầu kiểm thử |
| --- | --- |
| Viewer GET theo ID cùng tenant | Chỉ thấy public fields, không có sensitive fields |
| Viewer GET list nhiều đối tượng | Mọi item được lọc, kể cả nested và phần tử cuối |
| Viewer GET object tenant khác | 403/404 theo policy, không lộ field hoặc existence |
| HR có quyền cùng tenant | Chỉ thấy field nhạy cảm được cấp, không phải toàn bộ entity |
| HR ngoài phạm vi phòng ban | Những field giới hạn theo scope bị lọc |
| Subject chưa xác thực | 401, không có dữ liệu |
| Subject có role nhưng account suspended | Không cấp quyền field |
| Owner thiếu clearance | Không xem field vượt classification |
| ACL chỉ cho phép field read | Không tự cho phép field write |
| Self-update có `isAdmin` và `salary` | Không thay đổi DB; xử lý theo contract |
| JSON Patch nested compensation | Kiểm tra path và operation, không mass assignment |
| GET `fields=*` hoặc chọn `salary` | Không mở quyền vì client chọn field |
| GraphQL alias/fragment/nested resolver | Không trả field cấm qua `data` hoặc lỗi |
| Search sort/filter theo field bí mật | Không tạo kênh suy luận ngoài policy |
| Aggregate/count/facet | Phản ánh phạm vi được phép hoặc policy thống kê riêng |
| CSV/XLSX/PDF export | Không chứa cột/cell/metadata bị cấm |
| Cache HR → viewer | Không phục vụ response HR từ cache cho viewer |
| Cache Acme → Beta | Không làm lộ dữ liệu xuyên tenant |
| Role hoặc ACL bị thu hồi | Request mới phản ánh quyền mới theo SLA |
| PDP/PIP không khả dụng | Fail closed, không dùng allowlist rộng mặc định |
| Policy thêm field mới | Default deny field, test strict schema phát hiện nếu bị lộ |
| Error handling/log/trace | Không chứa giá trị bị cấm hoặc policy bí mật |

Mỗi ca cần có **expected status, expected allowed fields, forbidden fields, persisted state và disclosure policy** rõ ràng. Không dùng một assertion đơn `status == 200` để chứng minh hệ thống an toàn.

## 25. Bài tập thực hành

Xây ứng dụng hồ sơ nhân viên với hai tenant Acme/Beta. Mỗi nhân viên có field công khai (`id`, `fullName`, `department`, `workEmail`), field nhạy cảm (`salary`, `bankAccount`, `personalEmail`, `managerNotes`) và field hệ thống (`isAdmin`, `tenantId`).

Yêu cầu:

1. Thiết kế policy RBAC/ABAC/ACL cho object-level `employee.read` và các field-level permissions như `employee.compensation.read`, `employee.compensation.update`.
2. Viết ma trận expected fields theo employee, colleague, manager, HR và tenant; ghi rõ trường nào omitted, masked hoặc denied.
3. Xây DTO allowlist phía server, không serialize trực tiếp ORM entity.
4. Viết integration test cho GET theo ID, list, chọn field, nested field, GraphQL nếu có và export.
5. Viết negative test cho mass assignment bằng PATCH/PUT/JSON Patch, kiểm tra trạng thái database không bị thay đổi.
6. Test khi role/ACL/tenant thay đổi và cache còn entry cũ.
7. Dùng sentinel test để phát hiện rò rỉ qua body, search, export, error và log.
8. Bổ sung property-based hoặc mutation test để phát hiện policy sai điều kiện tenant hay `AND/OR`.

### Checklist trước khi phát hành

- Object-level và field-level được kiểm tra riêng tại server chưa?
- Trường nhạy cảm mới thêm vào entity có mặc định **không được xuất** không?
- Có bảo đảm mọi nested object và mọi phần tử array đều được lọc không?
- Read permission và write permission có độc lập, không suy từ HTTP method/role một cách quá rộng?
- Có chống mass assignment cho PUT/PATCH/JSON Patch và bulk update?
- Search, sort, filter, aggregate, facet, export và signed download có tuân thủ quyền field?
- GraphQL alias, fragment và error extensions có tránh rò rỉ?
- Cache response có phân tách tenant/subject/role và xử lý revocation?
- PIP/PDP lỗi hoặc thiếu dữ kiện có fail closed, không trả nguyên entity?
- Có audit và test cross-tenant, ACL, clearance, role thay đổi và concurrency?

**Ghi nhớ:** **Được truy cập một đối tượng không có nghĩa được đọc hoặc sửa mọi trường trong đối tượng đó.** Field filtering test phải khẳng định dữ liệu **được phép** xuất hiện đúng contract và dữ liệu **bị cấm** không lọt qua REST, GraphQL, nested JSON, search, aggregate, cache, export, logging hoặc mass assignment. Phân quyền phải được thực thi tại server theo subject–action–resource–context, với RBAC, ABAC, ACL và tenant, rồi được kiểm thử cả chiều đọc lẫn chiều ghi.
