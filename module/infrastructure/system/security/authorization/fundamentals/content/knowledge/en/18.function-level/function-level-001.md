# Function-level authorization: phân quyền theo chức năng

## Mục tiêu học tập

**Function-level authorization** là cơ chế quyết định một chủ thể có được phép **gọi và thực hiện một chức năng nghiệp vụ cụ thể** hay không. Trong API hoặc ứng dụng backend, các chức năng có thể là đọc khóa học, xuất bản nội dung, sửa điểm, xuất báo cáo, cấp role, thu hồi thành viên hay thay đổi chính sách. Chúng không có cùng mức độ nhạy cảm: một người được xem khóa học không vì thế được quyền xuất bản khóa học; một tenant admin được mời thành viên không mặc nhiên được cấp role quản trị toàn hệ thống.

Bài học này thuộc chương **Function-level** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta áp dụng mô hình `subject–action–resource–context`, phân biệt **authentication** với **authorization**, kết hợp **RBAC**, **ABAC**, quyền theo đối tượng và tenant, thực thi tại server, quản trị policy, kiểm toán và kiểm thử đường truy cập.

Mục tiêu sau bài:

1. Hiểu quyền theo chức năng và phân biệt với **object-level authorization**, **field-level authorization** và xác thực.
2. Xác định **canonical action** theo ý nghĩa nghiệp vụ, không coi HTTP method, URL hay nút trên giao diện là đủ để định nghĩa quyền.
3. Nhận diện lỗi **Broken Function Level Authorization (BFLA)**, đặc biệt với chức năng quản trị, export, publish, xóa và gán role.
4. Đặt **PEP** ở API/domain service/worker để chỉ thực thi chức năng khi có `Permit` hợp lệ từ **PDP**.
5. Thiết kế policy dựa trên role, action, tenant, resource và context, đồng thời bảo vệ trường đầu vào, giá trị role đích và giao dịch ghi.
6. Viết ma trận kiểm thử các kịch bản quyền thấp gọi chức năng quyền cao, đường API phụ, thay route, method, tenant và resource ID.

## 1. Function-level authorization trả lời câu hỏi nào?

Một request có thể được tách thành:

```text
authorize(
  subject  = người dùng hoặc workload đã xác thực,
  action   = chức năng nghiệp vụ được yêu cầu,
  resource = đối tượng hoặc tập tài nguyên mục tiêu,
  context  = tenant, trạng thái, phân công, thời điểm và điều kiện
) -> Permit | Deny
```

**Function-level authorization** nhấn mạnh câu hỏi **“Chủ thể này có được sử dụng chức năng này không?”**. Đó là cánh cổng đầu tiên trước các điều kiện cụ thể hơn.

Ví dụ nền tảng học tập có ba chức năng:

| Chức năng | Canonical action | Ai có thể được xét cấp quyền? |
| --- | --- | --- |
| Xem mô tả khóa học | `course:read` | Học viên, giảng viên hoặc anonymous với nội dung công khai |
| Xuất bản khóa học | `course:publish` | Người có vai trò xuất bản, kèm điều kiện phê duyệt |
| Gán role cho thành viên | `membership:assign_role` | Tenant admin được ủy quyền, chỉ cho những role đích hợp lệ |

Nếu user An có role `viewer`, An có thể được phép đọc khóa học, nhưng **không** được gửi request xuất bản chỉ vì biết endpoint `POST /courses/{id}/publish`. Nếu An đã xác thực, session hợp lệ và có resource ID đúng, điều đó vẫn **không cấp chức năng publish**.

### Cấp quyền chức năng không đồng nghĩa được thao tác mọi đối tượng

Giả sử Bình có role `publisher` trong tenant A. Bình có thể có permission `course:publish`, nhưng chỉ được xuất bản khóa học đáp ứng **đúng tenant, phạm vi phân công và trạng thái phê duyệt**. Một function-level check đúng thường là **điều kiện cần**, không phải **điều kiện đủ**.

Một policy có thể yêu cầu:

```text
Permit course:publish nếu:
  subject có role publisher trong tenant của course
  AND subject được phân công course
  AND course.status == approved
  AND course.approvalValid == true
  AND request thỏa context bắt buộc
Ngược lại: Deny
```

Nói cách khác, không nên biến function-level authorization thành một boolean `isAdmin` rồi cho qua mọi action và mọi resource.

## 2. Khác biệt với authentication, object-level và field-level

Các tầng quyền dễ bị gộp nhầm:

| Tầng | Câu hỏi | Lỗi nếu bỏ qua |
| --- | --- | --- |
| **Authentication** | Chủ thể là ai, credential có hợp lệ không? | Người chưa đăng nhập giả danh user |
| **Function-level authorization** | Chủ thể có được thực hiện action này không? | Viewer gọi API publish hoặc assign role |
| **Object-level authorization** | Chủ thể có quyền trên **bản ghi này** không? | Publisher tenant A sửa khóa học tenant B |
| **Field-level authorization** | Chủ thể có quyền đọc/ghi **trường này** không? | Editor sửa `ownerId`, `tenantId` hoặc `gradePublished` |
| **Context/ABAC** | Trạng thái, thời điểm, approval và phạm vi có thỏa không? | Publish bản nháp chưa duyệt |
| **Enforcement** | Quyết định có thực sự được áp ở mọi đường thực thi không? | API trả `403` nhưng worker vẫn chạy |

**BFLA** (Broken Function Level Authorization) xảy ra khi người dùng truy cập được một chức năng lẽ ra bị giới hạn bởi quyền. Đây là nhóm vấn đề thường được thảo luận trong bảo mật API. **BOLA/IDOR** (Broken Object Level Authorization) nhấn mạnh sai phạm quyền **trên đối tượng cụ thể**.

Hai lỗi có thể xuất hiện đồng thời. Ví dụ:

- Viewer gọi `POST /api/admin/courses/42/publish` thành công: **BFLA** vì viewer không được dùng chức năng publish.
- Publisher tenant A thay `42` thành ID khóa học tenant B, vẫn publish được: **BOLA/cross-tenant** dù chức năng publish là loại hành động hợp lệ của publisher.
- Editor có quyền sửa tên khóa học nhưng gửi `{"ownerId":"attacker"}` và server lưu nguyên: **field-level authorization/mass assignment**; có thể dẫn đến leo thang quyền.

Chỉ kiểm tra một tầng không thay thế các tầng còn lại.

## 3. Các dạng chức năng cần bảo vệ

Không phải mọi action đều giống nhau. Danh mục dưới đây giúp nhận diện chính sách và mức rủi ro:

| Nhóm chức năng | Ví dụ canonical action | Tác động |
| --- | --- | --- |
| Đọc và duyệt | `course:read`, `course:list` | Có thể tiết lộ dữ liệu theo phạm vi |
| Tạo nội dung | `course:create`, `document:create` | Tạo bản ghi/quan hệ mới |
| Sửa nội dung | `course:update_content` | Thay đổi dữ liệu nhưng không mặc định đổi trạng thái/owner |
| Quản lý trạng thái | `course:publish`, `course:archive` | Thay điều kiện hiển thị và vòng đời |
| Phê duyệt | `policy:approve`, `grade:approve_correction` | Tạo chứng cứ cho các hành động tiếp theo |
| Xuất dữ liệu | `report:export`, `report:download` | Có thể tiết lộ dữ liệu quy mô lớn, cần row/field scope |
| Thao tác nguy hiểm | `course:delete`, `enrollment:finalize_grade` | Xóa/thay đổi kết quả khó khôi phục |
| Quản trị thành viên | `membership:invite`, `membership:assign_role`, `membership:disable` | Thay đổi quyền người khác |
| Quản trị policy | `policy:publish`, `role_hierarchy:add_edge` | Có thể mở quyền cho nhiều người |
| Vận hành hệ thống | `job:retry_sensitive`, `support:impersonate` | Có thể bỏ qua đường truy cập thông thường nếu không kiểm soát |

**Tên chức năng nên thể hiện hành động nghiệp vụ**. Hạn chế tên quyền quá chung như `manage` hoặc `admin` nếu chúng trộn nhiều khả năng có hậu quả khác nhau. Tách `membership:invite` khỏi `membership:assign_role` giúp người chỉ mời thành viên không thể cấp quyền cao.

### Chức năng công khai vẫn phải được định nghĩa

Một endpoint công khai như `course:read_public` có thể cho anonymous truy cập, nhưng chính sách phải kiểm tra tài nguyên **thực sự đã xuất bản và public**. “Không yêu cầu đăng nhập” không có nghĩa bỏ qua mọi điều kiện authorization.

## 4. BFLA: các kịch bản tấn công thực tế

### 4.1. Truy cập trực tiếp endpoint quản trị

Frontend chỉ hiển thị nút “Gán role” cho admin, nhưng user thường tìm được URL:

```http
PATCH /api/tenants/tenant-A/members/user-42/role
Content-Type: application/json

{"role":"tenant_admin"}
```

Nếu backend chỉ kiểm tra user đã đăng nhập rồi cập nhật, user thường có thể tự nâng quyền. **Ẩn nút, ẩn menu và client-side route guard không bảo vệ server.**

### 4.2. Đổi HTTP method hoặc đường dẫn

Ứng dụng bảo vệ `POST /courses/42/publish` nhưng có một endpoint cũ `PATCH /courses/42` cho phép đặt `status="published"`. Nếu endpoint cũ chỉ kiểm tra `course:update_content`, kẻ tấn công dùng đường này để đạt **chức năng xuất bản** không được cấp.

Tương tự, route API version mới, method override, GraphQL mutation hoặc RPC nội bộ có thể đi đến cùng domain operation. Mọi đường cần ánh xạ đến **cùng action có thẩm quyền** hoặc các action tương đương đã được kiểm soát.

### 4.3. Chức năng chỉ được chặn trong UI

Một viewer không thấy mục “Xuất dữ liệu” nhưng vẫn gọi `POST /reports/exports` bằng script. Nếu API thiếu PEP, một file chứa dữ liệu học viên có thể được tạo dù viewer không được quyền export.

### 4.4. Cấp quyền theo role tổng quát

Backend có điều kiện:

```ts
if (user.isStaff) {
  await assignRole(targetUserId, requestedRole);
}
```

Một nhân viên hỗ trợ cũng là staff nhưng không có trách nhiệm cấp quyền. Kiểm tra `isStaff` thay vì `membership:assign_role` là **function-level authorization quá rộng**. Ngay cả tenant admin được phép assign role cũng phải bị giới hạn **role đích và tenant đích**.

### 4.5. Đường xử lý nền bỏ kiểm tra

API tạo job xuất báo cáo có authorization, nhưng worker cho phép bất kỳ message có `jobType="EXPORT_ALL"` hoặc `isAuthorized=true`. Một user thiếu quyền có thể gọi đường queue/RPC khác để thực hiện chức năng đã bị chặn ở HTTP.

### 4.6. Endpoint “internal” hoặc debug bị phơi ra

Một chức năng hỗ trợ như `reindex-all`, `impersonate-user`, `retry-payment` hoặc `reset-grade` có thể chỉ dành cho vận hành. Nếu endpoint được truy cập ngoài ý muốn mà chỉ kiểm tra IP, tên header hoặc “đang ở mạng nội bộ”, hệ thống có nguy cơ mở chức năng quyền cao. **Internal** phải có xác thực workload và authorization chính xác, không chỉ dựa vào vị trí mạng.

## 5. Xác định canonical action từ thao tác thật

HTTP method hoặc route là **đầu vào định tuyến**, không phải mô hình quyền hoàn chỉnh. Server nên xây một ánh xạ rõ từ thao tác sang canonical action.

| Request/command | Action phải xét | Resource/context |
| --- | --- | --- |
| `GET /courses/42` | `course:read` | Course 42, quyền đọc và visibility |
| `GET /courses` | `course:list` | Collection đúng tenant; row filtering |
| `POST /courses` | `course:create` | Collection/parent, tenant được xác minh |
| `PATCH /courses/42/content` | `course:update_content` | Field allowlist, owner, trạng thái |
| `POST /courses/42/publish` | `course:publish` | Course 42, publisher, approval |
| `POST /courses/42/archive` | `course:archive` | Course 42, trạng thái và thời điểm |
| `POST /reports/exports` | `report:export` | Dataset, tenant, field list và phạm vi |
| `GET /exports/77/download` | `report:download` | File 77 và quyền của người nhận |
| `PATCH /tenants/A/members/42/role` | `membership:assign_role` | Membership, role đích, actor scope |
| `POST /admin/role-edges` | `role_hierarchy:add_edge` | Role graph, tenant/policy version |
| GraphQL `publishCourse` | `course:publish` | Cùng hành động nghiệp vụ với REST |

**Không tin** `req.body.action="course:read"` trong request thực tế sẽ xuất bản khóa học. Server phải tự chọn action dựa trên command cuối cùng sẽ thực hiện.

Ví dụ nguy hiểm:

```ts
// SAI: client chọn action để được kiểm tra,
// nhưng payload thực hiện một thao tác khác.
const allowed = await authorize(req.user, req.body.action, course);
if (allowed) {
  await courseRepository.updateById(course.id, req.body);
}
```

Cách đúng là **validate command**, chọn action từ handler và chỉ ghi các field phù hợp. Nếu một request hỗ trợ nhiều tác động nghiệp vụ (sửa tiêu đề, thay owner, publish), phải phân rã và kiểm tra **tất cả các action thực sự** hoặc tách endpoint.

### Hàm nghiệp vụ là ranh giới đáng bảo vệ

Một route mới có thể bị thêm mà quên middleware. Đặt guard tại **domain service** cho chức năng nhạy cảm giúp giảm khả năng bypass, ví dụ mọi cách publish đều gọi `publishCourseAuthorized(...)`. Tuy vậy, service không được tin rằng caller đã được phép chỉ vì lệnh được gửi từ một controller nội bộ; nó cần hợp đồng principal/authorization đáng tin hoặc tự đánh giá quyền.

## 6. Kiến trúc PEP/PDP/PIP/PAP cho quyền chức năng

Có thể bố trí nhiều lớp bảo vệ:

```mermaid
flowchart TD
    A[Client / REST / GraphQL / Worker] --> B[Authentication & route]
    B --> C[PEP: xác định action]
    C --> D[PIP: membership, object, tenant, context]
    D --> E[PDP: đánh giá policy]
    E -->|Permit| F[Domain service: thực thi guard]
    E -->|Deny hoặc không xác định| G[Chặn, không side effect]
    F --> H[Database, event, audit]
    P[PAP: policy, version, role mapping] --> E
```

- **PEP — Policy Enforcement Point:** chặn hay cho chạy action thực tế, ở middleware, controller, service, worker, gateway hoặc database.
- **PDP — Policy Decision Point:** đánh giá policy với subject/action/resource/context.
- **PIP — Policy Information Point:** cung cấp role, membership, owner, trạng thái, phân công và thuộc tính đáng tin.
- **PAP — Policy Administration Point:** quản lý permission catalog, role mapping, policy version, review và phát hành.

### Guard middleware và guard tại domain service

**Middleware/route guard** hữu ích khi action có thể xác định ngay từ route, ví dụ `requireAction("report:export")`. Nó giúp từ chối sớm và chuẩn hóa log. Nhưng nếu quyết định cần resource, owner, tenant hoặc payload cụ thể, middleware chỉ kiểm tra role chung **chưa đủ**.

**Domain-service guard** đặt sát thao tác nhạy cảm, nơi có đủ resource và context. Một thiết kế mạnh thường có **guard ở biên HTTP để từ chối sớm** cùng **guard ở service/transaction để bảo vệ invariant**. Hai lớp phải dùng semantics policy thống nhất; nếu mâu thuẫn, không được mở quyền dựa vào kết quả lỏng hơn.

### Sơ đồ tuần tự

```mermaid
sequenceDiagram
    participant U as Client
    participant PEP as API/PEP
    participant PIP as PIP/Repository
    participant PDP as PDP
    participant S as Domain Service
    participant DB as Database
    U->>PEP: POST /courses/42/publish
    PEP->>PEP: Xác thực principal, action=course:publish
    PEP->>PIP: Lấy role/membership và course
    PIP-->>PEP: Thuộc tính đã xác minh
    PEP->>PDP: subject/action/course/context
    alt Permit
        PDP-->>PEP: Permit
        PEP->>S: publish với authorization guards
        S->>DB: Transaction kiểm tra role/tenant/status
        DB-->>S: Applied hoặc conflict
        S-->>PEP: Kết quả
        PEP-->>U: Thành công hoặc conflict
    else Deny hoặc lỗi
        PDP-->>PEP: Không Permit
        PEP-->>U: Từ chối/lỗi an toàn, không cập nhật
    end
```

## 7. RBAC: ai được dùng loại chức năng nào?

**RBAC** thường là điểm khởi đầu dễ quản trị: mỗi role có các permission/action ứng viên.

| Role trong một tenant | `course:read` | `course:update_content` | `course:publish` | `report:export` | `membership:assign_role` |
| --- | --- | --- | --- | --- | --- |
| `viewer` | Có | Không | Không | Không | Không |
| `editor` | Có | Có | Không | Không | Không |
| `publisher` | Có | Không | Có | Không | Không |
| `analyst` | Có khi policy cho phép | Không | Không | Có | Không |
| `tenant_admin` | Không tự động | Không tự động | Không tự động | Không tự động | Có trong giới hạn |

Bảng là **policy minh họa**. Sản phẩm có thể chọn role khác, nhưng nên giữ nguyên tắc: **quản trị thành viên không tự động kéo theo quyền đọc/sửa/xuất mọi dữ liệu của tenant**.

Nếu có **role hierarchy**, cần tính effective permissions từ cả quyền trực tiếp lẫn kế thừa. Tuy nhiên, thêm permission `course:delete_all` vào role junior có thể vô tình cấp chức năng này cho toàn bộ role senior. Việc đổi role mapping/hierarchy phải qua review và kiểm thử ảnh hưởng.

### SoD: quyền phê duyệt khác quyền tự đề xuất

Một người có thể sở hữu cả hai role nhưng chính sách vẫn yêu cầu **người phê duyệt khác người đề xuất**. Ví dụ `grade:approve_correction` cần kiểm tra transaction context, không chỉ role reviewer. Function-level authorization trả lời **được gọi chức năng phê duyệt không**, còn ABAC/SoD trả lời **được phê duyệt đề xuất này không**.

## 8. ABAC và object scope: chỉ RBAC chưa đủ

Giả sử An là publisher của tenant A. Policy publish:

```text
Permit course:publish khi:
  subject.role@course.tenantId chứa publisher
  AND subject được phân công course
  AND course.status == approved
  AND approval của course còn hiệu lực
  AND tenant context đã xác minh khớp course.tenantId
Ngược lại: Deny
```

| Tình huống | Function permission | Object/context | Quyết định |
| --- | --- | --- | --- |
| Publisher A, course A assigned/approved | Có | Đủ | `Permit` |
| Viewer A, course A assigned/approved | Không | Đủ | `Deny` (BFLA nếu vẫn cho chạy) |
| Publisher A, course B | Có ở A | Sai tenant | `Deny` (BOLA/cross-tenant nếu vẫn cho chạy) |
| Publisher A, course A nhưng draft | Có | Thiếu trạng thái approved | `Deny` |
| Publisher A, course A nhưng không assigned | Có | Sai object scope | `Deny` |
| Publisher A, approval bị thu hồi | Có | Điều kiện không còn hiệu lực | `Deny` |

Một boolean `isPublisher=true` không có tenant scope không đủ. Phải xác minh membership của subject **trong tenant của resource**. Tài nguyên cụ thể cần được tải từ backend, không tin `tenantId` hoặc `status` do client khai báo.

### Quyền theo field vẫn cần song song

Editor được `course:update_content` không được thay `ownerId`, `tenantId` hoặc `status` để lách các action riêng như `course:change_owner` và `course:publish`. DTO và serializer phải dùng allowlist field.

## 9. Ví dụ TypeScript: policy chức năng có tenant và đối tượng

Ta minh họa hai chức năng:

1. `course:publish` — dành cho publisher có phân công trên course đã duyệt.
2. `membership:assign_role` — dành cho tenant admin, **chỉ được gán role `viewer` hoặc `editor`** trong đúng tenant.

Đây là quy tắc mẫu. Chính sách sản phẩm thật có thể yêu cầu approval, MFA và các điều kiện ủy quyền khác.

### 9.1. Kiểu dữ liệu và command do server kiểm soát

```ts
type Role = "viewer" | "editor" | "publisher" | "tenant_admin";
type Action = "course:publish" | "membership:assign_role";

type Principal = {
  userId: string;
  tenantId: string;              // Tenant đã xác minh membership.
  roles: ReadonlySet<Role>;      // Role ở đúng tenant, không phải toàn account.
  assignedCourseIds: ReadonlySet<string>;
};

type Course = {
  id: string;
  tenantId: string;
  status: "draft" | "approved" | "published";
  approvalValid: boolean;
  version: number;
};

type Membership = {
  id: string;
  tenantId: string;
  userId: string;
  role: Role;
  version: number;
};

type Command =
  | {
      action: "course:publish";
      resource: Course;
    }
  | {
      action: "membership:assign_role";
      resource: Membership;
      requestedRole: Role;
    };

type Decision = { effect: "Permit" } | { effect: "Deny"; reason: string };
```

`Principal` phải đến từ authentication và membership backend đáng tin. Giá trị `requestedRole` trong command là **ý định được validate từ client**; policy còn phải kiểm tra có được phép gán role đích đó hay không. `resource.tenantId` phải lấy từ repository.

### 9.2. PDP đánh giá action cụ thể

```ts
function decide(principal: Principal, command: Command): Decision {
  const resource = command.resource;

  // Giới hạn đầu tiên: đúng tenant của resource.
  if (resource.tenantId !== principal.tenantId) {
    return { effect: "Deny", reason: "CROSS_TENANT" };
  }

  switch (command.action) {
    case "course:publish": {
      const course = command.resource;
      const allowed =
        principal.roles.has("publisher") &&
        principal.assignedCourseIds.has(course.id) &&
        course.status === "approved" &&
        course.approvalValid;

      return allowed
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "COURSE_PUBLISH_FORBIDDEN" };
    }

    case "membership:assign_role": {
      const allowedRoles: ReadonlySet<Role> =
        new Set<Role>(["viewer", "editor"]);

      const allowed =
        principal.roles.has("tenant_admin") &&
        allowedRoles.has(command.requestedRole);

      return allowed
        ? { effect: "Permit" }
        : { effect: "Deny", reason: "ROLE_ASSIGNMENT_FORBIDDEN" };
    }
  }
}
```

Các điều kiện không có quyền mặc định. Policy áp cả **function-level check** (có role phù hợp) và **resource/context check** (đúng tenant, assigned course, trạng thái, role đích hợp lệ).

**Lưu ý:** permission gán `editor` trong ví dụ có thể mang ý nghĩa rất khác ở sản phẩm thật. Nếu editor có quyền quản trị nhạy cảm hoặc policy có role hierarchy, cần kiểm tra **tập quyền hiệu lực của role đích** và delegation ceiling, không chỉ so một chuỗi role.

### 9.3. PEP tại handler xuất bản khóa học

```ts
// Các kiểu RequestContext/ResponseContext, repository, audit
// là interface minh họa cần được hiện thực thật.
async function publishCourse(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor = await principalService.requireForTenant(
    req.authenticatedSession,
    req.trustedTenantContext.tenantId,
  );
  if (!actor) return res.sendStatus(403);

  const course = await courseRepository.findByIdAndTenant(
    req.params.courseId,
    actor.tenantId,
  );
  if (!course) return res.sendStatus(404);

  // Server cố định action, không tin req.body.action.
  const decision = decide(actor, {
    action: "course:publish",
    resource: course,
  });

  if (decision.effect !== "Permit") {
    await auditAuthzDenied(actor.userId, "course:publish", course.id);
    return res.sendStatus(403);
  }

  // Repository bắt buộc giữ membership/role, assignment,
  // approval, tenant, status và version tại điểm ghi.
  const result = await courseRepository.publishWithGuards({
    actorId: actor.userId,
    tenantId: actor.tenantId,
    courseId: course.id,
    requiredAction: "course:publish",
    expectedVersion: course.version,
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "published") return res.sendStatus(503);

  await auditAuthzApplied(actor.userId, "course:publish", course.id);
  return res.sendStatus(204);
}
```

Hàm `publishWithGuards` là **hợp đồng**, không phải bảo đảm tự động: triển khai thật phải tái kiểm tra authorization và bất biến resource bằng transaction hoặc cơ chế nhất quán tương đương. Nếu approval, role hoặc assignment bị thu hồi sau quyết định ban đầu, không được commit theo chính sách hiệu lực đã định.

### 9.4. PEP tại chức năng gán role

```ts
function parseAssignRole(body: unknown):
  | { ok: true; role: Role }
  | { ok: false } {
  if (typeof body !== "object" || body === null || Array.isArray(body)) {
    return { ok: false };
  }

  const fields = Object.entries(body);
  if (fields.length !== 1 || fields[0][0] !== "role") {
    return { ok: false };
  }

  const role = fields[0][1];
  if (
    role !== "viewer" &&
    role !== "editor" &&
    role !== "publisher" &&
    role !== "tenant_admin"
  ) {
    return { ok: false };
  }

  return { ok: true, role };
}

async function assignMemberRole(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor = await principalService.requireForTenant(
    req.authenticatedSession,
    req.trustedTenantContext.tenantId,
  );
  if (!actor) return res.sendStatus(403);

  const parsed = parseAssignRole(req.body);
  if (!parsed.ok) return res.sendStatus(400);

  const membership = await membershipRepository.findByIdAndTenant(
    req.params.membershipId,
    actor.tenantId,
  );
  if (!membership) return res.sendStatus(404);

  const decision = decide(actor, {
    action: "membership:assign_role",
    resource: membership,
    requestedRole: parsed.role,
  });
  if (decision.effect !== "Permit") {
    await auditAuthzDenied(actor.userId, "membership:assign_role",
      membership.id);
    return res.sendStatus(403);
  }

  // Transaction phải xác minh actor vẫn là tenant_admin,
  // role đích còn nằm trong delegation ceiling hiện hành,
  // target vẫn thuộc đúng tenant và version chưa thay đổi.
  const result = await membershipRepository.assignRoleWithGuards({
    actorId: actor.userId,
    tenantId: actor.tenantId,
    membershipId: membership.id,
    newRole: parsed.role,
    expectedVersion: membership.version,
    requiredAction: "membership:assign_role",
  });

  if (result === "forbidden") return res.sendStatus(403);
  if (result === "conflict") return res.sendStatus(409);
  if (result !== "updated") return res.sendStatus(503);

  await auditAuthzApplied(actor.userId, "membership:assign_role",
    membership.id);
  return res.sendStatus(204);
}
```

Đoạn mã không tự tạo security bằng tên hàm. `assignRoleWithGuards` phải kiểm tra toàn bộ bất biến và không cho actor mở rộng quyền cho bản thân vượt thẩm quyền. Trong hệ thống có nhiều loại role, có thể yêu cầu người phê duyệt độc lập và MFA cho việc cấp quyền cao; không coi `tenant_admin` được cấp mọi role đích.

### 9.5. Nếu API chấp nhận quá nhiều field?

Cấm cập nhật `role`, `ownerId`, `tenantId`, `status` bằng endpoint chỉ được sửa tên hiển thị. **Mass assignment** có thể biến quyền `profile:update` thành quyền gán role. Dùng DTO/allowlist và hàm nghiệp vụ riêng, không đưa nguyên `req.body` vào entity update.

## 10. Bảo vệ chức năng quản trị và ngăn privilege escalation

Chức năng `membership:assign_role` có thể cấp thêm quyền cho người khác. Vì vậy không đủ để kiểm tra “actor là admin” mà còn phải kiểm tra **thẩm quyền được ủy quyền** của actor.

### Các câu hỏi bắt buộc khi cấp role

1. **Ai thực hiện?** Principal có membership và quyền `membership:assign_role` còn hiệu lực trong tenant nào?
2. **Đối tượng đích?** Target membership thuộc tenant nào, có tồn tại và ở trạng thái phù hợp không?
3. **Role đích?** Actor có được gán role đó không? Có vượt delegation ceiling không?
4. **Nguồn permission của role đích?** Role hierarchy hoặc permission mapping có thay đổi sau khi kiểm tra không?
5. **Tự nâng quyền?** Có cho actor sửa chính role của mình hay cấp role senior để tạo đường leo thang không?
6. **Quy trình nhạy cảm?** Có cần người duyệt độc lập, MFA gần đây, lý do hoặc thời hạn cấp quyền không?
7. **Tác động sau cập nhật?** Session/token/cache nào phải phản ánh việc cấp hoặc thu hồi role?

### Thay role hierarchy cũng là chức năng đặc quyền

Người chỉ được gán role `viewer` không được sửa định nghĩa `viewer` để nó kế thừa `platform_admin`. Các action như `role_permissions:assign` và `role_hierarchy:add_edge` phải có quyền riêng, đánh giá ảnh hưởng lên effective permissions và được kiểm toán.

### Impersonation và support tooling

Một tính năng “đăng nhập thay người dùng” phục vụ hỗ trợ không phải chức năng bình thường. Nó cần chính sách riêng, mục đích, scope, thời hạn, cách xác thực mạnh và audit; không được coi việc thuộc nhóm hỗ trợ đồng nghĩa tự động được làm mọi hành động của người bị impersonate.

## 11. Quyền chức năng ở nhiều giao thức và đường đi

Một action có thể được thực hiện qua nhiều điểm vào:

| Đường vào | Ví dụ | Điểm cần chặn |
| --- | --- | --- |
| REST | `POST /courses/42/publish` | Route/handler/domain service |
| GraphQL | `mutation publishCourse(id: 42)` | Mutation resolver/domain service |
| RPC nội bộ | `PublishCourseCommand` | Xác thực service và user delegation, policy cùng action |
| WebSocket | Message yêu cầu chấm điểm | Kiểm tra từng message nhạy cảm, không chỉ lúc mở connection |
| Batch API | Publish nhiều khóa học | Quyền trên function và từng resource |
| Queue worker | Tạo file report export | Actor/ủy nhiệm hợp lệ, tenant, dataset và field scope |
| CLI/admin script | Gán role hoặc xóa dữ liệu | Identity của người vận hành/workload và action cụ thể |
| API phiên bản cũ | `/v1/courses/42/state` | Không được bỏ qua policy vì endpoint cũ |
| Download gateway | Tải file export | Action `report:download` riêng, resource và tenant |

### GraphQL resolver

Một middleware chỉ kiểm tra `isAuthenticated` cho toàn bộ GraphQL endpoint không đủ để bảo vệ các mutation `assignRole`, `publishCourse`, `deleteCourse`. Mỗi resolver cần ánh xạ đúng action. Với nested field chứa dữ liệu nhạy cảm, cần thêm **field-level** và **object-level checks**.

### WebSocket

User có thể được xác thực lúc mở socket nhưng role bị thu hồi sau đó. Với mỗi message thay đổi điểm hoặc trạng thái khóa học, PEP cần xác định action và kiểm tra quyền theo cam kết hiệu lực hiện tại, không coi quyền lúc handshake là vĩnh viễn.

### Worker và message queue

Một job có thể nhận payload:

```json
{
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "jobType": "EXPORT_REPORT",
  "isAuthorized": true
}
```

`isAuthorized=true` **không tự là bằng chứng**: message có thể sai nguồn, bị replay hoặc role của actor đã hết hiệu lực. Worker phải xác minh ủy nhiệm có scope, TTL và độ tin cậy phù hợp hoặc đánh giá lại action tại thời điểm chạy. Dù service account có quyền DB rộng, kết quả phải giới hạn tenant, hàng và cột mà nghiệp vụ đã cấp.

### Batch

Một `course:bulk_publish` có thể được cấp như một function riêng, nhưng không vì vậy được publish mọi course được liệt kê trong body. Phải kiểm tra từng resource hoặc tập resource theo policy có scope tương đương, xử lý all-or-nothing/per-item và không làm lộ tồn tại course ngoài tenant.

## 12. Liên kết function-level với dữ liệu collection, row và field

Quyền `report:export` có thể cho tạo job, nhưng không tự cho đọc **mọi dòng và mọi cột**.

Ví dụ analyst tenant A chỉ được xuất thống kê của khóa học mà họ phụ trách và cột đã được duyệt. Backend cần:

- **Function gate:** analyst có `report:export` theo role/policy.
- **Resource scope:** dataset và course thuộc tenant A; actor được phân công.
- **Row scope:** câu truy vấn chỉ gồm bản ghi hợp lệ theo policy.
- **Field scope:** chỉ những cột đã được phép, không trả thông tin riêng tư không cần thiết.
- **Output gate:** file kết quả cần quyền `report:download` hoặc capability hợp lệ riêng.
- **Lifecycle:** job và link có TTL, chính sách thu hồi và audit.

Một query minh họa:

```sql
SELECT course_id, enrollment_count
FROM authorized_course_enrollment_summary
WHERE tenant_id = :trusted_tenant_id
  AND course_id IN (:authorized_course_ids);
```

`authorized_course_ids` phải được tính tại backend từ quyền hiệu lực/ủy nhiệm đáng tin, không nhận nguyên danh sách do client tự khai. Cách truyền mảng vào SQL phải dùng bind parameter phù hợp với database driver, không nối chuỗi để sinh truy vấn.

**Function permission là một cửa kiểm soát cần thiết, không phải giấy phép bỏ qua lọc dữ liệu.**

### Tạo đối tượng mới cần virtual resource

Ở `course:create`, khóa học chưa tồn tại để kiểm tra owner. Resource dùng cho authorization có thể là `course_collection(tenant=A, department=3)` hoặc parent đã xác minh. Function gate `course:create` phải kết hợp quyền trên parent/tenant và chính sách tạo trường như visibility/status.

## 13. Fail closed và trạng thái quyết định

PDP có thể có các kết quả mở rộng tùy engine:

| Kết quả | Ý nghĩa | Hành vi PEP với chức năng có bảo vệ |
| --- | --- | --- |
| `Permit` | Có quy tắc cho phép đúng yêu cầu | Thực thi nếu giữ được scope và obligations |
| `Deny` | Chính sách từ chối | Không chạy chức năng |
| `NotApplicable` | Không có policy phù hợp | Không tự mở quyền |
| `Indeterminate` | Không thể đánh giá chắc chắn | Không chạy chức năng |
| Timeout/malformed response | Không có quyết định đáng tin | Không chạy chức năng; trả lỗi phù hợp |

**Không viết** kiểu `if (decision !== "Deny") perform()`. Chỉ tiếp tục khi có `Permit` hợp lệ cho **đúng chủ thể, action, đối tượng và ngữ cảnh**, cùng các obligations có thể được thi hành.

Phân biệt phản hồi:

- `401` khi endpoint yêu cầu xác thực nhưng credential không hợp lệ.
- `403` khi đã xác thực nhưng không có quyền gọi chức năng.
- `404` khi cần che giấu sự tồn tại của resource ngoài scope.
- `503` hoặc lỗi hệ thống phù hợp khi PDP/PIP không sẵn sàng, chứ không diễn giải lỗi kỹ thuật thành thiếu role vĩnh viễn.
- `409` khi resource/role/policy đã thay đổi gây xung đột tại lúc commit.

**Fail closed** không đồng nghĩa mọi lỗi đều phải trả `403`; nghĩa là **không được có side effect hoặc lộ dữ liệu trái quyền** trong bất kỳ trường hợp nào không có Permit đáng tin cậy.

### CSRF, rate limit và mạng nội bộ không thay thế authorization

CSRF token giúp ngăn một lớp tấn công trình duyệt, rate limiting giúp hạn chế lạm dụng, network ACL hạn chế nguồn kết nối. Chúng đều hữu ích nhưng **không trả lời user này có được phép `membership:assign_role` không**. Một user đã đăng nhập hợp lệ vẫn có thể cố gọi chức năng không được cấp.

## 14. Thay đổi đồng thời và authorization tại điểm ghi

Một quyết định `Permit` hợp lệ tại thời điểm `t1` có thể lỗi thời tại `t3`:

```text
t0: An có role publisher ở tenant A, course-42 approved.
t1: PDP Permit cho course:publish.
t2: Admin thu hồi role publisher hoặc hủy approval.
t3: API cũ vẫn ghi course.status=published.
```

Đây là lỗi **time-of-check/time-of-use (TOCTOU)**. Kiểm tra ở controller trước transaction là cần nhưng có thể không đủ.

SQL guard minh họa giới hạn resource:

```sql
UPDATE courses
SET status = 'published',
    version = version + 1
WHERE id = :course_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'approved'
  AND version = :expected_version;
```

Câu SQL này **không tự xác minh role, phân công hoặc approval**. Cần kết hợp transaction/service guard nhất quán với nguồn membership/approval. Nếu không thể xác minh quyền hiện hành theo yêu cầu, không commit. Không phát `CoursePublished` khi DB update không thành công; có thể dùng **transactional outbox** để đảm bảo event đáng tin cậy.

Với `membership:assign_role`, guard còn cần kiểm tra actor vẫn có quyền cấp role mục tiêu trong tenant, role đích không vượt delegation ceiling và target membership chưa bị thay đổi.

## 15. Quản trị policy và kiểm kê chức năng

Không thể bảo vệ chức năng không biết đang tồn tại. Một ứng dụng lớn có thể có REST, GraphQL, v1/v2 API, admin UI, worker, RPC và script nội bộ. Khi chỉ thêm middleware cho các route nổi bật, các đường phụ dễ bị bỏ sót.

### Action inventory

Có thể quản lý bảng:

| Nhóm thông tin | Ví dụ | Mục đích |
| --- | --- | --- |
| Canonical action | `course:publish` | Tên quyền thống nhất giữa API và policy |
| Business meaning | Công bố khóa học đã duyệt | Phân biệt với sửa nội dung |
| Privilege level | Nhạy cảm, thay trạng thái công khai | Chọn yêu cầu MFA/approval nếu cần |
| Exposed entry points | REST v1/v2, GraphQL, worker | Không bỏ sót đường thực thi |
| Resource kind | Course | Xác định scope/tenant/owner |
| Allowed roles | Publisher tenant-scoped | RBAC ứng viên |
| ABAC constraints | Approved, assigned, tenant đúng | Ngăn BOLA và sai trạng thái |
| PEP locations | Handler, domain service, transaction | Kiểm tra có chặn thực tế |
| Policy version | `v12` | Truy vết phát hành và thay đổi |
| Audit/tests | Các case cho phép/từ chối, fault injection | Có bằng chứng thực thi |

### Quy trình thêm chức năng mới

1. Định nghĩa action nghiệp vụ và loại resource.
2. Xác định ai có quyền ứng viên và giới hạn tenant/object/context.
3. Ánh xạ mọi route, resolver, RPC và worker có thể gọi chức năng.
4. Tạo PEP tại đường thực thi, không chỉ ở giao diện.
5. Áp schema field và transaction guard.
6. Viết test cho role thiếu quyền, sai tenant, dữ liệu sai trạng thái và đường bypass.
7. Review thay đổi role mapping/hierarchy, policy version và rollout.
8. Thử lại những quyền cũ để chắc rằng action mới **không tự được cấp qua wildcard**.

**Quyền mặc định nên là Deny** cho action chưa có policy. Một route mới chưa được đưa vào catalog phải bị chặn hoặc chưa phát hành, không tự lấy permission chung như `authenticated:user`.

## 16. Audit quyết định và kết quả thực thi

Một bản ghi audit nên phân biệt **người yêu cầu**, **chức năng**, **resource**, **quyết định cấp quyền** và **thao tác thực sự đã xảy ra**.

```json
{
  "timestamp": "2026-11-28T09:00:00Z",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "membership:assign_role",
  "resourceType": "tenant_membership",
  "resourceId": "membership-42",
  "requestedRole": "tenant_admin",
  "policyVersion": "function-authz-v12",
  "authorizationDecision": "Deny",
  "reasonCode": "ROLE_TARGET_NOT_DELEGABLE",
  "executionOutcome": "NotExecuted",
  "traceId": "req-abc123"
}
```

Đây là ví dụ. Không nên ghi access token, secret hoặc toàn bộ dữ liệu cá nhân không cần thiết. Khi thay đổi role, nên ghi role cũ/mới và căn cứ phê duyệt trong hệ thống audit có kiểm soát theo yêu cầu, nhưng vẫn hạn chế người xem log.

Một `Permit` chưa có nghĩa transaction thành công. Nếu role hoặc trạng thái khóa học thay đổi trước lúc ghi, có thể audit `authorizationDecision=Permit` cùng `executionOutcome=Conflict`; không ghi Applied nếu không commit.

### Các tín hiệu giám sát đáng chú ý

- Số lượng yêu cầu `Deny` tới chức năng quản trị từ role quyền thấp.
- Một canonical action được gọi qua endpoint mới chưa có metadata/PEP.
- Các request `Permit` trên một tenant xuất hiện ở tài nguyên tenant khác.
- Lỗi PDP/PIP, thiếu policy và trường hợp `NotApplicable/Indeterminate`.
- Sự gia tăng export, delete, assign role hoặc impersonation sau policy change.
- Khoảng thời gian từ khi thu hồi role đến lúc mọi PEP từ chối.
- Các thay đổi DB/job/event xuất hiện sau khi authorization bị từ chối.

Giám sát giúp phát hiện lỗi và hành vi bất thường, nhưng **không thay thế việc chặn**.

## 17. Các lỗi triển khai thường gặp

### 17.1. Chỉ kiểm soát màn hình và nút bấm

Frontend ẩn button `Delete`, backend vẫn cho `DELETE /courses/42` chạy nếu user đăng nhập. **Khắc phục:** PEP ở server, kiểm thử gọi endpoint trực tiếp.

### 17.2. Middleware dùng role quá rộng

`requireStaff()` được dùng cho cả xem báo cáo và gán role admin. **Khắc phục:** canonical action riêng, role/permission mapping rõ và ABAC cần thiết.

### 17.3. Gắn permission theo URL nhưng endpoint khác cùng tác dụng

`/admin/publish` đã bảo vệ, `PATCH /courses/:id` vẫn chấp nhận `status=published`. **Khắc phục:** chuẩn hóa command/action và giới hạn field, đặt guard ở domain service.

### 17.4. Admin tenant A có quyền ở tenant B

Quyền gán role được kiểm tra bằng `isTenantAdmin` toàn account, không kiểm tra tenant của target. **Khắc phục:** membership actor ở tenant đích, resource scope và repository guards.

### 17.5. Admin được cấp mọi role đích

Tenant admin chỉ được quản lý thành viên nhưng có thể gán `platform_admin` cho chính mình. **Khắc phục:** delegation ceiling, role target policy, SoD/approval cho quyền cao.

### 17.6. Chỉ kiểm tra chức năng, quên resource và context

Publisher được phép publish nhưng có thể công bố bản nháp chưa duyệt hoặc khóa học không được giao. **Khắc phục:** function + object + ABAC trong cùng quyết định.

### 17.7. Ẩn dữ liệu trong UI nhưng API export tất cả

Viewer được xem dashboard nhưng gọi export CSV chứa mọi email/điểm. **Khắc phục:** action export riêng, row/field scope và quyền download.

### 17.8. Worker tin quyền tại thời điểm enqueue vĩnh viễn

Role bị gỡ nhưng worker chạy job bằng service account rộng quyền. **Khắc phục:** đánh giá lại hoặc ủy nhiệm có TTL, actor/action/tenant/dataset binding.

### 17.9. PDP lỗi thì mặc định Allow

Code dùng `catch(() => true)` để giữ tính sẵn sàng. **Khắc phục:** fail closed và trả lỗi dịch vụ phù hợp.

### 17.10. Side effect xảy ra trước authorization

Controller enqueue job hoặc ghi DB rồi mới kiểm tra quyền. **Khắc phục:** xác định action, đánh giá và chặn **trước** tác động, giữ guard tại điểm ghi.

### 17.11. Action mới tự kế thừa wildcard

Role có `course:*` và được phép `course:delete_all` ngay khi tính năng mới xuất hiện. **Khắc phục:** review wildcard và effective-permission diff trước phát hành.

### 17.12. Kiểm thử chỉ nhìn status code

API trả `403` nhưng bản ghi đã cập nhật hoặc queue đã nhận job. **Khắc phục:** assert database, event, file và audit để chứng minh chức năng thực sự bị chặn.

## 18. Kiểm thử function-level authorization

Một hệ thống có thể có policy đúng nhưng một resolver/quy trình chạy nền không dùng chính sách đó. Kiểm thử phải bao phủ cả **quyết định** và **thực thi thực tế**.

### 18.1. Ma trận chức năng

Giả định các role và policy ở phần 7–9:

| Principal | Chức năng | Resource/context | Kỳ vọng |
| --- | --- | --- | --- |
| Viewer A | `course:read` | Khóa học A được phép đọc | `Permit` |
| Viewer A | `course:publish` | Khóa học A đã approved | `Deny` |
| Editor A | `course:publish` | Course A | `Deny` |
| Publisher A, assigned | `course:publish` | Course A đã approved | `Permit` |
| Publisher A, chưa assigned | `course:publish` | Course A approved | `Deny` |
| Publisher A, assigned | `course:publish` | Course A vẫn draft | `Deny` |
| Publisher A | `course:publish` | Course tenant B | `Deny` |
| Tenant admin A | `membership:assign_role` | Member A, role viewer | `Permit` |
| Tenant admin A | `membership:assign_role` | Member A, role editor | `Permit` theo policy ví dụ |
| Tenant admin A | `membership:assign_role` | Member A, role tenant_admin | `Deny` |
| Tenant admin A | `membership:assign_role` | Member B | `Deny` |
| Viewer A | `membership:assign_role` | Member A | `Deny` |
| Anonymous | `course:publish` | Bất kỳ | Không được thực thi |
| User có role cũ trong token | `course:publish` | Role vừa bị thu hồi | Từ chối theo cam kết hiệu lực |
| Worker thiếu ủy nhiệm | `report:export` | Dataset A | Không thực thi |
| Principal hợp lệ, PDP lỗi | Chức năng nhạy cảm | Bất kỳ | Không thực thi |

### 18.2. Unit test cho PDP

```ts
expect(decide(publisherA, {
  action: "course:publish",
  resource: approvedAssignedCourseA,
}).effect).toBe("Permit");

expect(decide(viewerA, {
  action: "course:publish",
  resource: approvedAssignedCourseA,
}).effect).toBe("Deny");

expect(decide(publisherA, {
  action: "course:publish",
  resource: approvedCourseB,
}).effect).toBe("Deny");

expect(decide(tenantAdminA, {
  action: "membership:assign_role",
  resource: memberA,
  requestedRole: "viewer",
}).effect).toBe("Permit");

expect(decide(tenantAdminA, {
  action: "membership:assign_role",
  resource: memberA,
  requestedRole: "tenant_admin",
}).effect).toBe("Deny");
```

Các biến là fixture test minh họa. Unit test chỉ cho biết policy evaluator hoạt động theo input, **chưa chứng minh** API thực sự chọn đúng action và tải thuộc tính tin cậy.

### 18.3. Integration test gọi API thật

```text
Given: An có role viewer tenant A
When:  An POST /courses/course-42/publish
Then:  API từ chối
And:   status course-42 không đổi
And:   không phát event CoursePublished

Given: An có role editor nhưng không publisher
When:  An PATCH /courses/course-42/content với status=published
Then:  payload ngoài allowlist bị reject
And:   course-42 không được publish

Given: Bình là tenant_admin A
When:  Bình PATCH role của member-A thành tenant_admin
Then:  API kiểm tra membership:assign_role + role đích
And:   từ chối nâng quyền ngoài delegation ceiling

Given: Bình là tenant_admin A
When:  Bình thay membershipId sang member thuộc tenant B
Then:  không có role nào ở tenant B thay đổi
And:   API không làm lộ dữ liệu member B

Given: PDP trả Indeterminate hoặc timeout
When:  caller yêu cầu export báo cáo
Then:  API không tạo job hoặc file
And:   trả lỗi dịch vụ thích hợp
```

### 18.4. Kiểm thử các đường bypass

- **HTTP method:** POST/PATCH/DELETE hoặc method override có thể chạm cùng domain operation không?
- **API version:** v1/v2, alias route, endpoint internal/debug đã được kiểm kê chưa?
- **GraphQL:** mutation quyền cao có PEP riêng không? Nested resolver có làm lộ field không?
- **WebSocket:** một message nhạy cảm sau khi role bị thu hồi có bị chặn không?
- **RPC/worker:** service account không dùng quyền hạ tầng để bypass quyền actor cuối.
- **Bulk:** có kiểm tra tất cả resource và tenant thay vì phần tử đầu tiên không?
- **Role hierarchy:** role thấp có nhận action mới qua wildcard/cạnh kế thừa ngoài dự định không?
- **Race condition:** role/resource thay đổi giữa `Permit` và commit có được guard không?
- **Deny side effects:** không có DB update, event, email, job hoặc file trái quyền.
- **Public endpoints:** anonymous chỉ đọc dữ liệu được công khai thực sự, không gọi function quản trị.

## 19. Bài tập thực hành: bảo vệ chức năng nền tảng học tập

Một ứng dụng nhiều tenant có các chức năng:

1. `course:read` — xem khóa học.
2. `course:update_content` — biên tập bản nháp được giao.
3. `course:publish` — công bố khóa học đã duyệt.
4. `report:export` — xuất thống kê học viên.
5. `membership:assign_role` — gán role cho thành viên trong tenant.
6. `policy:publish` — kích hoạt bản policy mới.

Hãy thực hiện:

1. **Lập bảng chức năng:** mapping từng route REST/GraphQL/worker vào canonical action, đánh dấu chức năng công khai, thông thường và đặc quyền.
2. **Viết chính sách RBAC:** vai trò viewer, editor, publisher, analyst, tenant_admin và policy_admin được phép gọi action nào. Giải thích vì sao tenant admin không mặc nhiên có quyền xuất điểm hoặc publish policy.
3. **Thêm điều kiện ABAC:** tenant, owner/assignment, status, approval, field scope và role đích.
4. **Đặt PEP:** cho API, domain service, worker và download gateway. Chỉ ra nơi có thể bị bypass nếu chỉ bảo vệ frontend.
5. **Chống leo thang đặc quyền:** bảo vệ `membership:assign_role` và `role_hierarchy:add_edge`, giới hạn delegation ceiling, tự cấp quyền và SoD.
6. **Viết test:** ít nhất 10 ca gồm viewer gọi publish, editor sửa status qua PATCH nội dung, admin gán role quá cao, admin A thao tác tenant B, endpoint v1, GraphQL, worker export, PDP timeout, role thu hồi và thao tác đồng thời.
7. **Audit:** thiết kế record có actor, action, tenant/resource, role đích khi cần, policy version, authorization decision và execution outcome.

**Câu hỏi tự đánh giá:** Một người dùng có role `editor` chỉ được sửa `title` và `description` nhưng gửi `PATCH /courses/42` với `{"status":"published"}`. Middleware kiểm tra `course:update_content` rồi controller cập nhật toàn bộ payload. Lỗi nằm ở đâu?

**Đáp án:** Hệ thống **không tách chức năng xuất bản khỏi sửa nội dung**, đồng thời thiếu **field allowlist** và guard ở domain service. Cần cố định canonical action theo thao tác thực, loại bỏ/không chấp nhận field đặc quyền ở endpoint nội dung và chỉ cho publish qua policy `course:publish` trên course/tenant/context phù hợp.

## Ghi nhớ

**Function-level authorization xác định liệu một chủ thể có được phép thực hiện một chức năng nghiệp vụ hay không**, không chỉ liệu họ đã đăng nhập hoặc có thể nhìn thấy nút trên giao diện. Các chức năng có tác động khác nhau — đọc, sửa, publish, export, xóa, gán role, thay policy — cần canonical action và điều kiện cấp quyền rõ ràng.

Để tránh **BFLA**, server phải định tuyến request tới đúng action, áp **PDP/PEP** ở mọi đường gọi, giữ **RBAC + ABAC + object/tenant/field scope**, mặc định từ chối khi không có `Permit` hợp lệ và bảo vệ transaction khỏi thay đổi quyền/trạng thái đồng thời. Kiểm kê endpoint, kiểm toán và kiểm thử **không có side effect sau khi bị từ chối** là bằng chứng rằng quyền chức năng thực sự được thực thi.
