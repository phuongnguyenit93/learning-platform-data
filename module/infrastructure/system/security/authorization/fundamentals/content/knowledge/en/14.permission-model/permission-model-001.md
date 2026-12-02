# Permission theo action: định nghĩa quyền từ hành động nghiệp vụ

Một user có thể xem tài liệu nhưng không được sửa, có thể xem báo cáo nhưng không được xuất CSV, hoặc có quyền tạo yêu cầu thanh toán nhưng không được tự phê duyệt. Nếu hệ thống chỉ hỏi “user có role `editor` không?” rồi mở tất cả thao tác trên tài liệu, những ranh giới này dễ bị phá vỡ.

**Permission theo action** là cách mô hình hóa quyền dựa trên **hành động được phép thực hiện**, chẳng hạn `document:read`, `document:update`, `document:publish` hoặc `report:export`. Action được định nghĩa bằng **ngữ nghĩa nghiệp vụ**, không đơn thuần bằng URL hay HTTP method. Khi đánh giá một request, hệ thống kết hợp permission phù hợp với **subject – action – resource – context** để quyết định liệu thao tác cụ thể có được thực thi hay không.

Bài thuộc chương **Permission model** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung liên kết việc phân quyền theo action với RBAC, ABAC, ACL/object-level authorization, tenant isolation, thực thi tại server, quản trị policy, audit và kiểm thử lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **action**, **permission**, **role**, **resource**, **scope** và **authorization decision**.
- Thiết kế danh mục action từ nghiệp vụ với tên rõ ràng, ví dụ `document:read`, `document:approve`, `document:share`.
- Hiểu tại sao `read` không mặc nhiên bao gồm `list`, `download`, `export` hoặc `share`; `update` không mặc nhiên bao gồm `publish` hay `delete`.
- Liên kết permission theo action với role assignment (RBAC), thuộc tính (ABAC), owner/ACL và tenant principal.
- Ánh xạ các route, GraphQL resolver, background job và sự kiện nghiệp vụ vào **action kiểm tra quyền độc lập**.
- Thiết kế policy/PEP có nguyên tắc **chỉ Permit khi action được cấp hợp lệ**, kể cả với action mới hoặc action không được nhận diện.
- Xây dựng cấu trúc dữ liệu, code minh họa, audit và kiểm thử để ngăn BFLA, BOLA/IDOR và truy cập chéo tenant.

## 2. Action, permission và decision không phải một

### Action là thao tác muốn thực hiện

**Action** mô tả một hành động trên loại tài nguyên hoặc miền nghiệp vụ:

```text
document:read
document:create
document:update
document:delete
document:publish
document:share
document:export
member:invite
role:assign
invoice:approve
```

Tên action chỉ là **định danh ổn định**. Nó không tự cấp quyền. User gọi endpoint xuất dữ liệu có thể yêu cầu action `document:export`, còn PDP phải xét user, tài nguyên, tenant, các điều kiện cụ thể và policy để trả quyết định.

### Permission là khả năng được cấp theo chính sách

Một permission có thể được hiểu là quyền thực hiện một **action trên một loại tài nguyên hoặc phạm vi xác định**. Ví dụ:

```text
Permission definition:
  code          = "document:update"
  resourceType  = "document"
  action        = "update"

Grant:
  principal     = "tp-A-17"
  permission    = "document:update"
  scope         = "project-A1"
  tenant        = "tenant-A"
```

Trong RBAC, permission thường được gán cho **role** rồi role được gán cho principal. Trong hệ thống có ACL, một grant có thể gắn trực tiếp với object; trong ABAC, permission còn phụ thuộc vào thuộc tính tại thời điểm đánh giá. Cần phân biệt **định nghĩa permission** với **grant/assignment** và **kết quả evaluation**.

### Decision là kết quả với đủ đầu vào

```text
AuthorizationDecision = Evaluate(
  subject = tenantPrincipal + roles + grants,
  action = "document:update",
  resource = document("doc-A-42"),
  context = request + state + policy environment
)
```

| Thành phần | Ví dụ | Trả lời câu hỏi |
| --- | --- | --- |
| **Subject** | Lan, `tp-A-17`, role `editor` | Ai đang yêu cầu, trong tư cách nào? |
| **Action** | `document:update` | Muốn thực hiện thao tác gì? |
| **Resource** | `doc-A-42`, owner Lan, tenant A | Trên tài nguyên nào? |
| **Context** | Trạng thái `DRAFT`, thời điểm, mức xác thực | Điều kiện hiện tại ra sao? |
| **Decision** | `PERMIT` hoặc `DENY` | Có được thực thi action này không? |

**Có permission trong danh sách role không có nghĩa mọi request với action ấy đều được phép.** Nếu user có `document:update` nhưng tài liệu thuộc tenant khác hoặc đang `PUBLISHED`, PDP/PEP vẫn có thể từ chối.

## 3. Xây danh mục action theo nghiệp vụ

Một catalog action tốt phản ánh **những khả năng quan trọng cần được kiểm soát riêng**, không chỉ các thao tác CRUD.

### Ví dụ vòng đời tài liệu

| Action | Ý nghĩa nghiệp vụ | Điều kiện thường gặp |
| --- | --- | --- |
| `document:create` | Tạo tài liệu trong phạm vi được cấp | Có quyền tạo trong tenant/project |
| `document:list` | Liệt kê tập tài liệu/metadata | Filter theo tenant, visibility và quyền trên từng item |
| `document:read` | Xem nội dung tài liệu cụ thể | ACL, classification, owner |
| `document:update` | Chỉnh sửa nội dung hoặc thuộc tính được phép | State `DRAFT`, grant sửa, field restrictions |
| `document:delete` | Xóa hoặc đưa vào thùng rác | Không bị legal hold; quyền xóa riêng |
| `document:submit` | Gửi tài liệu vào luồng review | Role và state transition hợp lệ |
| `document:approve` | Phê duyệt tài liệu | Approver, không vi phạm SoD |
| `document:publish` | Xuất bản cho đối tượng đọc mới | Có quyền publish, state thích hợp |
| `document:download` | Tải bản gốc hoặc file đính kèm | Đúng artifact và chính sách chia sẻ |
| `document:export` | Xuất dữ liệu thành file/tập dữ liệu | Giới hạn hàng, trường, tenant và đích xuất |
| `document:share` | Cấp khả năng truy cập cho người khác | Có quyền quản trị chia sẻ, người nhận hợp lệ |
| `document:manage_permissions` | Sửa ACL của tài liệu | Phải có quyền quản lý permission, không chỉ quyền đọc |

Nếu sản phẩm có những action này, điều quan trọng là **định nghĩa rõ ranh giới**, không bắt buộc tên phải chính xác như bảng. Ví dụ một ứng dụng có thể xem `download` là một biến thể `read` nếu đó là **quyết định policy có chủ đích, đã đánh giá rủi ro và được thực thi nhất quán**. Không được tự giả định hai thao tác tương đương chỉ vì đều trả dữ liệu.

### Ví dụ quản trị tenant

| Action | Không đồng nghĩa với |
| --- | --- |
| `member:read` | `member:invite` |
| `member:invite` | `member:remove` |
| `role:read` | `role:assign` |
| `role:assign` | `role:publish_definition` hoặc `policy:publish` |
| `api_key:create` | `api_key:read_secret` |
| `billing:read` | `billing:update_payment_method` |

Các action quản trị có mức rủi ro cao cần chính sách **least privilege**, reviewer/approval nếu cần và audit rõ actor, target, tenant.

## 4. Đặt tên action có hệ thống

Một quy ước thường gặp:

```text
<resource-type-or-domain>:<verb>

Ví dụ:
  document:read
  document:update
  document:export
  invoice:approve
  team:manage_members
  role:assign
```

Đây là **quy ước do ứng dụng chọn**, không phải cú pháp bắt buộc của mọi policy engine. Điều cần giữ là tên action **duy nhất, có nghĩa ổn định và không mơ hồ**.

### Quy tắc thực tế

1. **Dùng động từ nghiệp vụ:** `publish`, `approve`, `refund` thể hiện ranh giới tốt hơn `write` nếu hai thao tác có độ nhạy cảm khác nhau.
2. **Tránh tên quá rộng:** `document:manage` dễ bao gồm update, delete, share và export ngoài ý định.
3. **Tránh tên dựa vào UI:** `click_publish_button` có thể thay đổi khi thiết kế giao diện, trong khi action `document:publish` vẫn ổn định.
4. **Tránh tên dựa vào path/HTTP verb:** `POST_/documents` vừa khó quản trị vừa không phản ánh thao tác.
5. **Có namespace/resource type:** phân biệt `invoice:approve` với `document:approve`.
6. **Xác định ngữ nghĩa từng action:** điều kiện, dữ liệu trả về, side effect, object scope và log.
7. **Version/migrate có kiểm soát:** đổi tên action phải cập nhật code, policy, kiểm thử, catalog và audit.

Một action mới chưa có rule cho phép phải **mặc định bị từ chối**, thay vì được đưa vào `all_actions` ngoài kiểm soát.

### Permission catalog nên ghi gì?

| Thuộc tính | Ví dụ |
| --- | --- |
| `code` | `document:export` |
| `resourceType` | `document` |
| `description` | Xuất dữ liệu tài liệu hoặc danh sách tài liệu |
| `riskLevel` | `HIGH` |
| `scopeType` | `tenant/project/object` |
| `requiresObjectCheck` | `true` |
| `dataClassification` | Cho phép theo policy dữ liệu |
| `auditCategory` | `DATA_EXPORT` |
| `status` | `ACTIVE` hoặc `DEPRECATED` |

Các trường này là **schema minh họa của ứng dụng**. Catalog giúp các team không tạo tên tương đương nhưng khác cách viết, ví dụ `doc:export` và `document:download_all`, khi thực tế cùng side effect cần kiểm tra.

## 5. Action nghiệp vụ khác HTTP method

HTTP method mô tả ý định xử lý tài nguyên trên giao thức HTTP, **không tự quyết định quyền nghiệp vụ**.

| HTTP request | Action nghiệp vụ đề xuất | Vì sao không thể chỉ kiểm method? |
| --- | --- | --- |
| `GET /documents/:id` | `document:read` | Cần kiểm quyền trên đúng object |
| `GET /documents` | `document:list` | Có thể lộ metadata hoặc số lượng bản ghi |
| `PATCH /documents/:id` | `document:update` | Cần kiểm field và state |
| `POST /documents/:id/submit` | `document:submit` | POST này không phải “tạo tài liệu” |
| `POST /documents/:id/approve` | `document:approve` | Quyền duyệt tách quyền sửa |
| `POST /documents/export` | `document:export` | Xuất hàng loạt không phải create thông thường |
| `POST /documents/:id/share` | `document:share` | Có thể tạo grant cho user khác |
| `DELETE /documents/:id` | `document:delete` | Quyền xóa riêng, legal hold |
| `POST /roles/:id/assignments` | `role:assign` | Phải kiểm quyền quản trị role và target |

Một URL `POST` có thể thực hiện bất kỳ thao tác nghiệp vụ nào; một `GET` cũng có thể lộ thông tin nhạy cảm. **Không nên thiết kế permission chỉ có `GET_ALLOWED` hoặc `POST_ALLOWED`**.

### Action không phải tên frontend event

Frontend ẩn nút “Export” cho viewer là cải thiện UX, nhưng caller vẫn có thể gửi HTTP trực tiếp, gọi GraphQL mutation, WebSocket action hoặc message tương đương. **Server phải ánh xạ mọi đường vào thực hiện cùng side effect sang cùng chính sách action**, không tin rằng nút đã ẩn.

## 6. Một action có thể bao phủ nhiều endpoint — và ngược lại

Đôi khi một action được dùng ở nhiều endpoint:

```text
GET  /documents/:id
POST /graphql { document(id: ...) { ... } }
gRPC DocumentService.GetDocument

Đều có thể cần kiểm document:read trên đúng object.
```

Ngược lại, một endpoint có thể chứa nhiều hành động độc lập:

```http
POST /api/documents/:id/actions
Content-Type: application/json

{"operation": "publish"}
```

Nếu backend phân nhánh theo `operation`, cần **map rõ từng giá trị tới action được phép**:

```ts
const DOCUMENT_OPERATIONS = {
  submit: "document:submit",
  approve: "document:approve",
  publish: "document:publish"
} as const;

type DocumentOperation = keyof typeof DOCUMENT_OPERATIONS;

function resolveAction(input: unknown) {
  if (typeof input !== "string" ||
      !Object.prototype.hasOwnProperty.call(DOCUMENT_OPERATIONS, input)) {
    throw new BadRequestError("Unknown document operation");
  }
  return DOCUMENT_OPERATIONS[input as DocumentOperation];
}
```

Nếu client gửi `operation="delete_everything"`, không được rơi về `document:read` hay `document:manage` mặc định. **Unknown action → không có Permit**. Cần tránh cả việc client tự gửi chuỗi `permission="document:publish"` rồi backend tin rằng user đã có permission đó.

### Bulk endpoint

Một request có thể chứa 100 tài liệu:

```json
{
  "action": "document:update",
  "documentIds": ["doc-1", "doc-2", "doc-3"],
  "changes": { "tag": "reviewed" }
}
```

Có quyền `document:update` trên **một** object không tự cấp quyền trên **toàn bộ batch**. Cần định nghĩa rõ atomicity:

- **All-or-nothing:** chỉ thực thi nếu mọi object đều được phép và đáp ứng điều kiện.
- **Partial success:** thực thi từng object được phép, trả kết quả an toàn theo từng item.

Không được vừa cập nhật item trái quyền vừa trả tổng quát “một vài mục thất bại”. Một request batch mới có thể cần action riêng nếu có rủi ro bổ sung như xuất/đổi hàng loạt.

## 7. RBAC: role chỉ gom permission theo action

Trong RBAC, **Permission–Role Assignment (PA)** ánh xạ permission vào role, còn **User–Role Assignment (UA)** gán principal vào role:

```mermaid
flowchart LR
    U["Lan / tenantPrincipal tp-A-17"] -->|"UA"| E["role: editor"]
    E -->|"PA"| P1["document:read"]
    E -->|"PA"| P2["document:create"]
    E -->|"PA"| P3["document:update"]
    V["Minh / tenantPrincipal tp-A-24"] -->|"UA"| A["role: approver"]
    A -->|"PA"| P1
    A -->|"PA"| P4["document:approve"]
    P2 --> C["Policy + tenant/object/context"]
    P3 --> C
    P4 --> C
    C --> D["PEP quyết định action cho request cụ thể"]
```

Ví dụ:

| Role | Các action được gán | Điều kiện bổ sung không thuộc bản thân role |
| --- | --- | --- |
| `viewer` | `document:read`, `document:list` | Chỉ những object được phép nhìn |
| `editor` | `document:read`, `document:create`, `document:update` | Bản nháp thuộc project/owner được cấp |
| `approver` | `document:read`, `document:approve` | Không tự duyệt tài liệu mình tạo |
| `exporter` | `document:export` | Phạm vi dòng/trường/tenant và chính sách xuất |
| `tenant_admin` | `member:invite`, `role:assign_limited` | Chỉ role grantable, không tự nâng thành system admin |

Role giúp quản lý permission theo chức năng, nhưng không thể thay thế kiểm tra object và ngữ cảnh. **Permission ứng viên từ role** chỉ là một trong các điều kiện:

```text
CanPerform(subject, action, resource, context) =
  HasActionPermission(subject, action, tenant)
  AND ResourceScopeAllowed(subject, resource)
  AND ContextConditionsAllowed(subject, resource, context)
  AND NoApplicableBlockingPolicy(...)
```

Đây là một cách biểu diễn ý tưởng; cách kết hợp Permit/Deny/NotApplicable phụ thuộc policy engine. Nếu một điều kiện bắt buộc chưa chứng minh được, PEP **không được cho phép**.

### Nhiều role không làm mất giới hạn

Một user có `viewer` và `exporter` có các permission ứng viên `document:read` và `document:export`. Nhưng permission export chỉ có hiệu lực khi người đó thuộc tenant, có quyền trên tập tài liệu được xuất, và policy về field/destination được đáp ứng. Không dùng phép hợp role để bỏ qua deny rule hoặc ABAC.

## 8. Scope của permission: tenant, project và object

Một định nghĩa action không nói **ở đâu** nó được phép. Scope có thể là:

| Scope | Ví dụ | Nguy cơ nếu không ràng buộc |
| --- | --- | --- |
| Global/system | `policy:publish_global` | Admin tenant ảnh hưởng toàn bộ hệ thống |
| Tenant | `member:invite` trong tenant A | Role A dùng để mời member vào B |
| Project | `document:create` trong project A1 | User tạo dữ liệu ngoài project |
| Object | `document:update` trên `doc-A-42` | User sửa object của người khác |
| Field | Sửa `title` nhưng không sửa `classification` | Mass assignment thay nhãn dữ liệu |
| Relation/ownership | Owner hoặc collaborator được sửa | Đoán ID của object người khác để sửa |

Một grant có thể được diễn đạt:

```text
grant:
  principal = tp-A-17
  action = "document:update"
  tenant = tenant-A
  resource_scope = "project:A1"
  condition = "document.state == DRAFT"
```

Đây là schema minh họa, không phải cú pháp chuẩn chung. Trong hệ thống dùng RBAC, scope có thể được gắn vào **role assignment** hoặc **principal**, rồi kết hợp ABAC. Trong hệ thống ACL, object grant sẽ chứa resource ID. Quan trọng là người đánh giá quyền phải hiểu **scope có hiệu lực ở thời điểm request**.

### Permission theo action và tenant principal

Lan là editor tại tenant A và viewer tại tenant B:

```text
tenant-A / tp-A-17:
  permissions = document:read, document:update

tenant-B / tp-B-17:
  permissions = document:read
```

Khi Lan gọi `PATCH /tenants/tenant-B/documents/doc-B-1`, backend **không được dùng `document:update` từ tenant A**. Dù tên action giống nhau, role/grant phải được resolve trong chính tenant B và kiểm đúng tài liệu B.

## 9. Thiết kế action đủ nhỏ, nhưng không gây bùng nổ quyền

Action quá rộng và quá nhỏ đều có nhược điểm.

| Cách thiết kế | Rủi ro | Hướng cân bằng |
| --- | --- | --- |
| Một action `document:manage` cho mọi thao tác | Được sửa đồng nghĩa được xóa, share và export | Tách action có rủi ro và side effect khác biệt |
| Mỗi trường UI có một action mới | Role/permission explosion, khó review và đồng bộ | Giữ action nghiệp vụ, dùng field-level policy cho dữ liệu nhạy cảm |
| Tất cả API dùng `resource:read` | Khó phát hiện download/export/list đặc biệt | Tách các thao tác có khối lượng hoặc khả năng rò rỉ khác nhau |
| Dùng action động theo ID, ví dụ `document:read:doc-42` | Catalog khổng lồ và khó duy trì | Action cố định + resource scope/ACL riêng |
| Mọi action ngầm bao gồm mọi action “nhỏ hơn” | Quyền mở rộng không rõ ràng | Chỉ dùng implication/hierarchy nếu được tài liệu hóa và kiểm thử |

Nguyên tắc gợi ý: **tách action khi người quản trị có lý do chính đáng để cấp thao tác này nhưng từ chối thao tác kia**. Những thao tác gây thay đổi quyền, phát hành công khai, phê duyệt, xóa vĩnh viễn, xuất hàng loạt hoặc lộ trường nhạy cảm thường là ứng viên tách riêng.

### Có nên cho `admin` sở hữu mọi action?

Không nên định nghĩa một role “all permissions” rồi áp dụng thiếu phạm vi. System admin và tenant admin có trách nhiệm khác nhau. Ngay cả người có quyền `policy:manage` cũng có thể không được tùy ý `data:export` nếu tổ chức áp dụng separation of duties. Với hành động nhạy cảm, có thể yêu cầu xác thực mạnh hơn, approval hoặc quy trình break-glass được quản lý riêng.

### Action hierarchy: chỉ khi được quy định rõ

Một policy có thể **chủ động** định nghĩa `document:manage` bao gồm `document:update` và `document:delete`. Nhưng nếu đã chọn semantics như vậy, cần ghi rõ và kiểm thử; đừng tự suy “write chắc chắn bao gồm read” hay “admin chắc chắn được export”. Trong nhiều hệ thống, khả năng đọc dữ liệu hoặc xuất dữ liệu có thể bị kiểm soát độc lập với khả năng cập nhật.

## 10. Quyền action theo state và workflow

Action thường phụ thuộc vào trạng thái resource:

```mermaid
flowchart LR
    D["DRAFT"] -->|"document:submit"| R["IN_REVIEW"]
    R -->|"document:approve"| A["APPROVED"]
    A -->|"document:publish"| P["PUBLISHED"]
    R -->|"document:reject"| D
```

Một user có permission `document:publish` chưa chắc được xuất bản tài liệu đang `DRAFT`, vì luồng nghiệp vụ chỉ cho publish từ `APPROVED`. Một approver có `document:approve` cũng chưa chắc được duyệt tài liệu do chính mình tạo.

| Action | Điều kiện có thể bắt buộc |
| --- | --- |
| `document:update` | State `DRAFT`, grant sửa trên object |
| `document:submit` | State `DRAFT`, actor có quyền submit |
| `document:approve` | State `IN_REVIEW`, actor khác creator, role phù hợp |
| `document:publish` | State `APPROVED`, role/grant publish |
| `document:delete` | Không có legal hold; retention cho phép |

**Permission trả lời “loại hành động nào được cấp”; state machine và ABAC trả lời “hành động đó có hợp lệ với đối tượng và ngữ cảnh lúc này không”.** Cả hai phải được bảo đảm tại server.

## 11. Schema SQL cho permission catalog và role mapping

Một thiết kế PostgreSQL có thể tách **định nghĩa permission** khỏi **role** và **assignment**. Ví dụ catalog dùng mã action toàn hệ thống, còn role thuộc tenant:

```sql
CREATE TABLE permission_definitions (
  code TEXT PRIMARY KEY,
  resource_type TEXT NOT NULL,
  action_name TEXT NOT NULL,
  description TEXT NOT NULL,
  risk_level TEXT NOT NULL
    CHECK (risk_level IN ('LOW', 'MEDIUM', 'HIGH')),
  status TEXT NOT NULL
    CHECK (status IN ('ACTIVE', 'DEPRECATED')),
  UNIQUE (resource_type, action_name)
);

CREATE TABLE tenant_roles (
  id UUID NOT NULL,
  tenant_id UUID NOT NULL,
  code TEXT NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('ACTIVE', 'DISABLED')),
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, code)
);

CREATE TABLE role_permissions (
  tenant_id UUID NOT NULL,
  role_id UUID NOT NULL,
  permission_code TEXT NOT NULL
    REFERENCES permission_definitions(code),
  PRIMARY KEY (tenant_id, role_id, permission_code),
  FOREIGN KEY (tenant_id, role_id)
    REFERENCES tenant_roles(tenant_id, id)
);

CREATE TABLE tenant_principals (
  id UUID NOT NULL,
  tenant_id UUID NOT NULL,
  account_id UUID NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')),
  PRIMARY KEY (tenant_id, id),
  UNIQUE (tenant_id, account_id)
);

CREATE TABLE role_assignments (
  tenant_id UUID NOT NULL,
  principal_id UUID NOT NULL,
  role_id UUID NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('ACTIVE', 'REVOKED')),
  PRIMARY KEY (tenant_id, principal_id, role_id),
  FOREIGN KEY (tenant_id, principal_id)
    REFERENCES tenant_principals(tenant_id, id),
  FOREIGN KEY (tenant_id, role_id)
    REFERENCES tenant_roles(tenant_id, id)
);
```

**Đây là schema giáo dục**, chưa phải đầy đủ cho production. Cần foreign key tới tenant/account, thời hạn và lịch sử role assignment, phiên bản policy, migration, audit/outbox và hệ thống nguồn của object grant. Việc dùng permission catalog chung không có nghĩa **assignment chung**: role và principal vẫn ràng buộc tenant.

### Truy vấn permission ứng viên

```sql
SELECT DISTINCT pd.code
FROM tenant_principals tp
JOIN role_assignments ra
  ON ra.tenant_id = tp.tenant_id
 AND ra.principal_id = tp.id
JOIN tenant_roles tr
  ON tr.tenant_id = ra.tenant_id
 AND tr.id = ra.role_id
JOIN role_permissions rp
  ON rp.tenant_id = tr.tenant_id
 AND rp.role_id = tr.id
JOIN permission_definitions pd
  ON pd.code = rp.permission_code
WHERE tp.tenant_id = :requested_tenant_id
  AND tp.id = :resolved_tenant_principal_id
  AND tp.status = 'ACTIVE'
  AND ra.status = 'ACTIVE'
  AND tr.status = 'ACTIVE'
  AND pd.status = 'ACTIVE';
```

Truy vấn này chứng minh rằng principal có permission ứng viên `document:update` **trong tenant**, nhưng **không chứng minh** quyền sửa `doc-X` cụ thể. Nếu có ACL, role scope, ABAC, dynamic groups hoặc deny policies, cần evaluation riêng trên đúng resource/context.

### Không cho client lựa chọn principal cần truy vấn

`:resolved_tenant_principal_id` phải do server xác định sau khi xác thực identity và kiểm tra membership. Không lấy trường `principalId` trong body rồi dùng làm principal của actor. Nếu API dành cho admin xem quyền user khác, cần action `permission:inspect` hoặc tương đương trên target và tenant.

## 12. PEP: ánh xạ action và thực thi đúng ở server

Luồng khái quát:

```mermaid
flowchart TD
    A["Client gọi endpoint"] --> B["Authentication / resolve tenant principal"]
    B --> C["Route/handler xác định action nghiệp vụ"]
    C --> D["Load resource trong tenant + thuộc tính tin cậy"]
    D --> E["PDP đánh giá subject/action/resource/context"]
    E --> F{"PERMIT hợp lệ?"}
    F -- "Không / lỗi" --> X["DENY hoặc fail closed; không side effect"]
    F -- "Có" --> G{"Obligation và điều kiện ghi/đọc còn hợp lệ?"}
    G -- "Không" --> X
    G -- "Có" --> H["Thực thi truy vấn/cập nhật có điều kiện"]
    H --> I["Audit và response đúng phạm vi"]
```

Điều quan trọng nhất: **PEP không cấp quyền chỉ vì tên action có trong client, vì user có role có vẻ phù hợp, hoặc vì PDP trả HTTP 200**. Nó phải kiểm tra kết quả evaluation hợp lệ và áp dụng nghĩa vụ cùng giới hạn dữ liệu.

### TypeScript minh họa

```ts
type DocumentAction =
  | "document:read"
  | "document:update"
  | "document:publish"
  | "document:export"
  | "document:delete";

type Decision = {
  effect: "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";
  obligations?: unknown[];
};

async function updateDocument(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const documentId = parseDocumentId(req.params.documentId);
  const input = validateEditableFields(req.body);

  // Principal và role từ server, không lấy từ request body.
  const principal = await tenantPrincipals.findActive({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  const resource = await documents.findOne({
    tenantId,
    documentId
  });
  if (!resource) throw new NotFoundError();

  const action: DocumentAction = "document:update";
  let decision: Decision;
  try {
    const raw: unknown = await pdp.evaluate({
      subject: {
        tenantPrincipalId: principal.id,
        tenantId,
        roles: principal.roles
      },
      action,
      resource: {
        type: "document",
        id: resource.id,
        tenantId: resource.tenantId,
        ownerPrincipalId: resource.ownerPrincipalId,
        state: resource.state,
        version: resource.version
      },
      context: {
        requestedTenantId: tenantId,
        operation: "edit-content"
      }
    });
    decision = parseValidatedPolicyDecision(raw);
  } catch (error) {
    await auditPdpFailure({ actorId: actor.id, tenantId, documentId });
    throw new ServiceUnavailableError();
  }

  // Chỉ Permit hợp lệ mới được đi tiếp.
  if (decision.effect !== "PERMIT") {
    await auditAuthorizationDenied({
      actorId: actor.id, tenantId, documentId, action
    });
    throw new ForbiddenError();
  }

  // Nghĩa vụ bắt buộc: validate và thực thi theo hợp đồng PEP.
  const obligations = parseRequiredObligations(decision.obligations);
  await obligationEnforcer.prepare(obligations);

  // Bảo vệ state/version/tenant ngay lúc ghi.
  const changed = await documents.updateIfCurrent({
    tenantId,
    documentId,
    expectedVersion: resource.version,
    expectedState: "DRAFT",
    expectedOwnerPrincipalId: resource.ownerPrincipalId,
    fields: input
  });
  if (!changed) throw new ConflictError();

  await obligationEnforcer.complete(obligations, changed);
  return res.status(200).json({
    id: changed.id,
    version: changed.version
  });
}
```

Đây là **mã minh họa**. Những hàm `parseValidatedPolicyDecision`, `obligationEnforcer` và repository phải được triển khai để bảo vệ thực tế. Đặc biệt:

- Nếu obligation bắt buộc như audit phải hoàn thành cùng thao tác ghi, cần **transactional outbox hoặc cơ chế nguyên tử phù hợp**. Không coi việc gọi `complete` sau commit rồi thất bại là đã đáp ứng obligation.
- Điều kiện owner, ACL, role, membership hoặc policy có thể thay đổi trong lúc xử lý; hệ thống phải có chiến lược transaction/conditional authorization chống **TOCTOU**. `expectedVersion` không tự bảo đảm quyền thành viên vẫn hợp lệ.
- Khi PDP dùng AuthZEN 1.0, response cơ bản có Boolean `decision` chứ không dùng trực tiếp enum `effect` trong ví dụ. Cần adapter có validate schema và fail closed.
- `NOT_APPLICABLE`, `INDETERMINATE`, timeout hoặc response hỏng không được hiểu là Permit.

### Lấy ranh giới action ở đâu?

Backend có thể dùng một **central action catalog** hoặc mapper ở controller/service layer để tránh mỗi endpoint tự tạo chuỗi không nhất quán. Nhưng mapping này không được trở thành điểm bypass nếu developer thêm route mới mà quên đăng ký action. Có thể bắt buộc action metadata cho mọi handler cần bảo vệ và dùng kiểm thử contract hoặc middleware default deny để phát hiện route thiếu metadata.

## 13. Action đối với list, read, search và export

**Được phép gọi `document:list`** chưa chắc có quyền nhận thông tin của **mọi tài liệu**. Với tập tài nguyên, permission còn phải có ngữ nghĩa query.

Ví dụ:

```sql
SELECT d.id, d.title, d.state
FROM documents d
JOIN document_grants g
  ON g.tenant_id = d.tenant_id
 AND g.document_id = d.id
 AND g.principal_id = :tenant_principal_id
 AND g.permission_code = 'document:read'
 AND g.status = 'ACTIVE'
WHERE d.tenant_id = :tenant_id
  AND d.deleted_at IS NULL;
```

Câu SQL chỉ minh họa trường hợp ACL có grant trực tiếp. Ứng dụng thật có thể cho phép đọc qua owner, role tenant, group hoặc ABAC; query cần áp dụng **đúng chính sách hợp nhất** chứ không thay thế mọi kiểu quyền bằng `JOIN document_grants`. Điều cốt lõi là server phải lọc **hàng dữ liệu được phép** trước khi phân trang, tính tổng, trả kết quả hoặc xuất file.

### Danh sách và metadata leak

Một hệ thống có thể có `document:list` để hiển thị những object mà actor được phép khám phá, nhưng `document:read` để đọc nội dung chi tiết. Hãy định nghĩa rõ trường nào được phép lộ khi list; danh sách chỉ chứa `id`, `title` hoặc `owner` cũng có thể làm rò dữ liệu. `count`, autocomplete và search facets cũng cần tuân thủ policy visibility.

### Export cần đánh giá riêng

Giả sử viewer được đọc màn hình của 10 tài liệu nhưng không được xuất tất cả sang CSV. Nếu chỉ kiểm `document:read` rồi cho `POST /export`, ứng dụng tạo một kênh **trích xuất dữ liệu hàng loạt** ngoài ý định.

Một export an toàn thường cần:

1. Action riêng `document:export` hoặc chính sách tương đương được định nghĩa tường minh.
2. Scope tenant, project, object và **field-level**; không chỉ giới hạn UI.
3. Kiểm tra quyền tại **lúc tạo job**, **khi worker thực thi** và **khi tải artifact** theo yêu cầu vòng đời.
4. Storage riêng tư, link hết hạn và giới hạn người có thể tải.
5. Kiểm soát CSV injection, đích xuất, metadata file, audit và hạn mức nếu cần.

Không suy ra “được đọc một tài liệu” đồng nghĩa “được tải tập dữ liệu chứa tài liệu ấy dưới mọi định dạng”.

### Field-level permissions

`document:update` có thể cho sửa `title` nhưng không cho sửa `classification` hoặc `ownerId`. Khi đó:

- **Action permission** xác định loại thao tác.
- **Field policy** xác định cột/thuộc tính nào được đọc hoặc ghi.
- **Object policy** xác định object nào thuộc phạm vi quyền.

Nếu code dùng `Object.assign(document, req.body)` sau khi kiểm `document:update`, client có thể tự sửa `ownerId` hoặc `visibility`. Phải validate **allowlist trường** ở server; những trường nhạy cảm có thể cần action riêng như `document:change_owner`.

## 14. Action liên quan thay đổi permission

Nhóm action có thể tự mở rộng quyền của chủ thể cần được tách rõ:

```text
permission:read
permission:grant
permission:revoke
role:assign
role:unassign
role:edit_definition
policy:publish
```

**Granting permission** là một hành động nghiệp vụ có rủi ro cao. Nếu user có `document:update`, điều đó không có nghĩa họ được cấp `document:manage_permissions` cho bản thân hoặc người khác.

### Kiểm tra grantable scope

Ví dụ quản trị viên tenant A có thể gán `viewer` và `editor` trong project A1, nhưng không được:

- Tạo role `system_admin`.
- Gán quyền `policy:publish_global`.
- Gán role cho principal thuộc tenant B.
- Tự cấp role quản trị cao hơn mức cho phép.
- Cho phép người nhận truy cập object mà chính policy không cho chia sẻ.

Một yêu cầu gán role cần đánh giá:

```text
Subject: actor quản trị đang xác thực
Action: role:assign
Resource: targetTenantPrincipal + targetRole + scope
Context: grantableRoles, approval, SoD, policyVersion
```

**Permission được đề nghị gán** không thể tự đóng vai trò bằng chứng rằng actor được quyền gán nó. Backend phải kiểm tra action quản trị và danh sách role/permission actor được phép cấp, giữ audit.

## 15. Quản trị catalog permission và vòng đời action

Một catalog hành động thay đổi khi sản phẩm phát triển. Vòng đời có thể gồm:

| Giai đoạn | Việc cần làm |
| --- | --- |
| **Đề xuất** | Mô tả action, side effect, resource type, đối tượng rủi ro |
| **Review** | Xác định cần action riêng hay có thể dùng permission hiện có |
| **Đăng ký** | Tạo code action ổn định, chủ sở hữu và chính sách default deny |
| **Cấp quyền** | Cập nhật role/ACL/policy có kiểm soát, review ảnh hưởng tới user hiện hữu |
| **Triển khai** | Bảo đảm endpoint/worker gọi đúng action; policy rollout đồng bộ |
| **Kiểm thử** | Có phép thử Permit/Deny, object/tenant/field và đường lỗi |
| **Quan sát** | Audit, metrics và phát hiện action không có policy |
| **Deprecated** | Ngừng cấp mới, chuyển đổi caller và policy, loại bỏ quyền cũ |

### Rủi ro khi mở rộng role

Thêm `document:export` vào role `viewer` **tăng quyền của tất cả viewer hiện hữu**, không chỉ user mới. Thay đổi `PA` (permission–role mapping) có thể ảnh hưởng nhiều tenant nếu role template dùng chung. Vì vậy, thay đổi định nghĩa role nên có diff, impact analysis, review và kiểm thử regression.

### Action mới chưa có policy

Nếu backend đã có endpoint `document:archive` nhưng PDP chưa định nghĩa permission tương ứng, PEP nên **DENY/NotApplicable → không thực thi**, thay vì tự ánh xạ sang `document:update` chỉ để tránh lỗi. Khi triển khai rollout nhiều service, cần có thứ tự phát hành policy/cấu hình và cảnh báo `NO_MATCH` để phát hiện chức năng chưa hoạt động mà không mở quyền.

### Policy ownership và audit

Mọi action nên có owner phụ trách ngữ nghĩa và thay đổi. Lưu audit khi tạo/sửa/xóa permission definition, thay PA của role hoặc cấp grant trực tiếp. Policy Administration Point (PAP) có thể quản lý quy trình phát hành; Policy Decision Point (PDP) đánh giá; Policy Enforcement Point (PEP) thực thi; Policy Information Point (PIP) cung cấp thuộc tính tin cậy.

## 16. Audit permission theo action

Audit cần cho phép truy ra **ai** thực hiện **action nào** trên **resource nào**, theo **tenant**, với quyết định và kết quả thực thi ra sao.

```json
{
  "eventType": "authorization_evaluated",
  "requestId": "req-726",
  "actorId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "tenantId": "tenant-A",
  "action": "document:export",
  "resourceType": "document",
  "resourceScope": "project-A1",
  "policyVersion": "doc-policy-v8",
  "decision": "DENY",
  "reasonCode": "ACTION_PERMISSION_MISSING",
  "executed": false
}
```

Ví dụ trên là event nội bộ minh họa. **Reason code** có thể được phép dùng trong log/telemetry nhưng không nhất thiết được hiển thị cho caller nếu có nguy cơ lộ thông tin về role, object hoặc tenant.

Một vài nguyên tắc:

- Ghi **action code ổn định**, không chỉ URL hoặc HTTP method.
- Tách **decision audit** (PDP nói Permit/Deny) với **enforcement audit** (hành động thực sự thực hiện hay bị chặn).
- Với job bất đồng bộ, giữ initiator, executor service, action được yêu cầu và kết quả tại từng checkpoint.
- Không log raw token, credential, dữ liệu PII nhạy cảm hoặc toàn bộ tài liệu.
- Kiểm soát quyền xem audit và retention theo tenant/độ nhạy cảm.
- Nếu audit là obligation bắt buộc, dùng cơ chế bền vững để tránh “Permit thành công nhưng audit thất bại thầm lặng”.

## 17. Những lỗi bảo mật thường gặp

| Sai lầm | Kịch bản | Hướng phòng ngừa |
| --- | --- | --- |
| **BFLA (Broken Function Level Authorization)** | Viewer gọi `POST /roles/assign` và tự cấp admin | Action quản trị riêng, kiểm tra tại server |
| **BOLA/IDOR** | Editor đổi `documentId` để sửa object người khác | Action + object/ACL/tenant check |
| **Action quá rộng** | `document:manage` cho phép cả xóa và export | Tách action theo rủi ro |
| **Tin HTTP method** | Cứ `POST` thì coi `document:create` | Route/mutation map sang action nghiệp vụ |
| **UI-only enforcement** | Ẩn nút export nhưng API vẫn chạy | PEP ở server và worker |
| **Action input giả** | Client gửi `permission="admin"` để vượt check | Action được xác định từ operation đã validate |
| **Role cross-tenant** | Admin ở A được cho thao tác role ở B | Principal, assignment và resource theo tenant |
| **Mass assignment field** | `document:update` sửa luôn `ownerId` | Field-level allowlist và permission chuyên biệt |
| **Read implies export** | Viewer lấy CSV toàn bộ tenant | `document:export` riêng và scoping dữ liệu |
| **Share implies assign-all** | User share document rồi cấp quyền quản trị toàn tenant | Scope quyền share đúng resource/recipient |
| **Policy no-match mặc định allow** | Action mới không có rule nhưng API mở | Deny by default |
| **PDP timeout fail open** | Lỗi mạng được coi như không có deny | Chỉ Permit hợp lệ mới thực thi |
| **TOCTOU** | Object đổi owner/state sau evaluation | Conditional update/transaction và recheck |
| **Không bảo vệ batch** | Có quyền một ID, endpoint cập nhật 100 IDs | Đánh giá từng object hoặc policy batch chặt |
| **Permission alias không kiểm soát** | `download` bị hiểu nhầm là `read` trong service khác | Catalog/adapter và contract tests |
| **Cache grant sai key** | `document:update` của A dùng cho B | Subject/tenant/action/resource/context key, invalidation |
| **Worker bypass** | API chặn export nhưng background job chạy bằng superuser | Service principal + authorization checkpoint |
| **Lộ metadata khi DENY** | Response nói owner và classification của object bí mật | Response tối thiểu, audit nội bộ có kiểm soát |

### Tránh policy drift giữa các service

Một service dùng action `document:export`, service khác dùng `document:read` cho cùng việc phát CSV sẽ tạo quyền không nhất quán. Cần contract test trên các đường tạo side effect, cùng version catalog và giám sát việc policy rollout. Có thể dùng middleware/mapping tập trung, nhưng vẫn cần ownership tại từng service để không bỏ sót các đường nền hoặc đường truy cập khác HTTP.

## 18. Ma trận kiểm thử Permission theo action

Giả định:

- Tenant A: Lan có role `editor` với `document:read/create/update`; Minh có `viewer` với `document:read`; Hoa có role `exporter` chỉ cho project A1.
- Tenant B có tài liệu và role riêng; Lan chỉ có `viewer` tại B.
- `doc-A-1` thuộc Lan, state `DRAFT`; `doc-A-2` thuộc Minh, private; `doc-A-3` ở `APPROVED`.
- Một số tài liệu có trường `personalId` nhạy cảm; role editor không được sửa classification/owner.
- Có PDP giả lập cho Permit/Deny/NotApplicable/timeout.

| Ca kiểm thử | Input/tình huống | Kỳ vọng |
| --- | --- | --- |
| Đọc hợp lệ | Minh đọc tài liệu được ACL cho phép | `PERMIT`, dữ liệu chỉ gồm trường được phép |
| Đọc ngoài ACL | Minh đọc object private của Lan | `DENY`/`404` phù hợp, không lộ nội dung |
| Sửa bản nháp | Lan sửa `doc-A-1` state `DRAFT` | Thành công khi scope/state/version còn hợp lệ |
| Sửa object không sở hữu | Lan sửa `doc-A-2` private | Từ chối dù role có `document:update` |
| Sửa tài liệu sai state | Lan update `doc-A-3` `APPROVED` | Từ chối nếu policy chỉ cho DRAFT |
| Đổi field owner | Lan gửi `ownerId=Lan` trên object của Minh | Không sửa owner; validate field |
| Không có export | Lan gọi `POST /export` chỉ với role editor | Từ chối nếu editor không được cấp `document:export` |
| Export có scope | Hoa export project A1 | Chỉ tập hàng/trường được phép trong A1 |
| Export ngoài scope | Hoa export project A2 | Từ chối, không tạo file/job |
| Download riêng | Minh có read nhưng không có download theo policy | Không phát artifact tải xuống |
| Share trái phép | Lan có update nhưng không có share | Không tạo ACL cho người khác |
| Publish trái phép | Lan có update nhưng không có publish | Không chuyển `APPROVED → PUBLISHED` |
| Approve SoD | Approver thử duyệt tài liệu do chính mình tạo | Từ chối theo rule SoD |
| Cross-tenant | Lan dùng `document:update` từ tenant A để sửa B | Không thực thi; chỉ dùng role/grant tenant B |
| Action mới | Gọi `document:archive` chưa có policy | NotApplicable/default deny |
| Unknown operation | Body có `operation="dropAll"` | Không ánh xạ mặc định sang action hợp lệ |
| GET/POST khác semantics | Cùng HTTP `POST` nhưng submit và approve | Kiểm tra action riêng, không dùng POST chung |
| GraphQL resolver | Gọi mutation publish thay vì REST | Phân quyền `document:publish` như REST |
| Bulk mixed scope | Batch có object cho phép và không cho phép | Theo contract all-or-nothing hoặc partial safe |
| List metadata | Request list chứa tài liệu private | Không lộ item/count/facet ngoài quyền |
| Client giả role | Body gửi `roles=["admin"]` | Không ảnh hưởng principal/decision |
| Cấp role trái phép | Viewer gọi `role:assign` | Không tạo assignment, audit nỗ lực |
| Grantable role | Tenant admin thử cấp system admin | Từ chối vượt quyền grantable |
| Role definition đổi | Thêm export cho viewer | Phát hiện tăng quyền diện rộng, cần review |
| Cache tenant khác | Cache Permit A, request B | Không dùng lại Permit sai tenant |
| Cache object khác | Cache update `doc-A-1`, request `doc-A-2` | Không tái sử dụng Permit sai object |
| PDP timeout | Không nhận decision hợp lệ | Fail closed, không side effect |
| Malformed decision | PDP trả response thiếu `decision` | Không cấp quyền |
| TOCTOU | State đổi DRAFT → APPROVED giữa evaluation và commit | Update không vượt ràng buộc |
| Background job | Worker export khi permission đã bị thu hồi | Chặn phát artifact theo chính sách hiệu lực |
| Audit | Action denied/allowed/failed | Log action/resource/tenant/actor và side effect chính xác |

### Kiểm thử bất biến

```text
Invariant 1:
  action không có Permission/Permit phù hợp
  => không thực hiện protected action.

Invariant 2:
  HasActionPermission(subject, action)
  nhưng ResourceScopeAllowed == false
  => DENY.

Invariant 3:
  ActionPermission tại tenant A
  không tạo ActionPermission ở tenant B.

Invariant 4:
  document:read không tự cấp document:export,
  document:share, document:delete hoặc document:publish.

Invariant 5:
  Request tạo side effect qua REST, GraphQL, worker hoặc batch
  => cùng action và policy bắt buộc đều được kiểm tra tại server.
```

Kiểm thử không chỉ assert HTTP `403`/`200`. Hãy kiểm tra **database, file export, audit, queue, thông điệp gửi đi, object storage, signed URL và permission assignment** để bảo đảm không có side effect trái phép xảy ra trước khi trả lỗi.

## 19. Checklist thiết kế Permission theo action

- Mỗi chức năng nghiệp vụ nhạy cảm đã có action rõ ràng trong catalog chưa?
- Tên action có ổn định, phản ánh ngữ nghĩa, không phụ thuộc HTTP method hay nút UI không?
- Có phân biệt `read`, `list`, `download`, `export`, `share`, `update`, `publish` và `delete` khi rủi ro khác nhau không?
- Permission được định nghĩa tách khỏi role assignment và grant scope không?
- PEP có lấy subject/tenant từ identity và membership đã xác thực, không tin client tự khai không?
- Scope tenant, project, object, field và context có được kiểm tra **cùng action** không?
- Có bảo vệ route, GraphQL, batch, job nền, export và các đường side effect khác nhau không?
- Action mới hoặc action chưa match policy có **deny by default** không?
- Nếu có action hierarchy/alias, semantics và kiểm thử có được mô tả tường minh không?
- API quản lý role/permission có action riêng, grantable scope và SoD không?
- List/search/count/export có lọc dữ liệu tại server thay vì ẩn trên UI không?
- Có bảo vệ TOCTOU, revocation, cache và PDP lỗi không?
- Thay đổi permission mapping của role có được review tác động trên toàn bộ user/tenant không?
- Audit có phân biệt action, decision, enforcement và không làm lộ dữ liệu nhạy cảm không?
- Test matrix có bao gồm BFLA, BOLA, cross-tenant, mass assignment, action không tồn tại và background job không?

## Tổng kết

**Permission theo action** giúp hệ thống mô tả chính xác **chủ thể được làm việc gì** thay vì suy quyền từ tên role, HTTP method hay giao diện. Một permission như `document:update` hoặc `document:export` xác định **loại hành động**, nhưng quyền hiệu lực còn phụ thuộc vào **tenant, resource/object, trường dữ liệu, ngữ cảnh và các policy hạn chế**. Thiết kế catalog action rõ ràng, gán permission vào role có kiểm soát, ánh xạ mọi đường thực thi về đúng action, áp dụng **deny by default** tại PEP và kiểm thử side effect thực tế sẽ giúp RBAC/ABAC vận hành nhất quán, hỗ trợ **least privilege** và giảm nguy cơ BFLA, BOLA/IDOR cũng như rò rỉ dữ liệu giữa các tenant.
