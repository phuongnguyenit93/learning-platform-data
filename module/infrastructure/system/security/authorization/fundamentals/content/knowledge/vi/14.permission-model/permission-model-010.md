# Permission catalog — Danh mục quyền trong mô hình phân quyền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **permission catalog** là gì và phân biệt danh mục quyền với **role**, **role assignment**, **policy**, **grant** và quyết định Permit/Deny.
2. Thiết kế permission ID chuẩn, rõ **action, loại resource, phạm vi, tác động nghiệp vụ và mức nhạy cảm**, không nhầm quyền đọc với quyền xuất dữ liệu, chia sẻ hay chuyển sở hữu.
3. Sử dụng catalog để xây dựng RBAC, đồng thời bổ sung ABAC, quan hệ cấp đối tượng và tenant khi đưa ra quyết định cho từng request.
4. Định nghĩa quy trình quản trị permission: đề xuất, review, phiên bản hóa, triển khai, thu hồi, thay thế và kiểm toán.
5. Triển khai registry và kiểm tra quyền ở server theo nguyên tắc **explicit allow / deny by default**, kèm kiểm thử không mở quyền trái phép.

## 1. Permission catalog là gì?

**Permission catalog (danh mục quyền)** là danh sách có quản lý và định nghĩa rõ những **loại thao tác được bảo vệ** mà một hệ thống hiểu và có thể kiểm soát. Mỗi mục có định danh ổn định (*permission ID*), ý nghĩa nghiệp vụ, resource liên quan và những quy tắc sử dụng đi kèm.

Trong ứng dụng SaaS quản lý chứng từ, một vài quyền là:

- `document.read`: yêu cầu đọc nội dung tài liệu được phép.
- `document.update`: yêu cầu sửa các trường nội dung hợp lệ của tài liệu.
- `document.share`: yêu cầu thay đổi quan hệ chia sẻ của tài liệu.
- `document.transferOwnership`: yêu cầu đổi chủ sở hữu tài liệu.
- `attachment.download`: yêu cầu tải tệp đính kèm.
- `report.export`: yêu cầu xuất một tập dữ liệu.

Catalog **không nói rằng người dùng nào đã có quyền**. Nó chỉ định nghĩa **hệ thống có những quyền nào, quyền đó có nghĩa gì và cần được thực thi ở đâu**. Việc một user cụ thể có được thao tác hay không còn phụ thuộc subject, role/grant, resource, tenant, context và policy hiện hành.

### Một permission khác một quyết định cấp quyền

| Khái niệm | Nó mô tả gì? | Ví dụ |
| --- | --- | --- |
| **Permission definition** | Loại hành động được bảo vệ | `document.update` |
| **Permission catalog** | Danh mục các permission và metadata | Danh sách `document.read`, `document.update`, `document.share`... |
| **Role** | Tập permission được nhóm theo chức năng | `editor` chứa quyền yêu cầu đọc/sửa |
| **Role assignment** | Ai đang có role trong phạm vi nào | Minh có role `editor` tại tenant `T-A` |
| **Object grant / relationship** | Quan hệ cụ thể giữa subject và resource | Minh là owner `D-1` hoặc project editor `P-7` |
| **Policy** | Điều kiện Permit/Deny trên subject–action–resource–context | Editor active chỉ sửa tài liệu draft mình sở hữu |
| **Decision** | Kết quả đánh giá một request cụ thể | `Permit` hoặc `Deny` |
| **Enforcement** | Hành vi server dựa trên decision | Từ chối cập nhật khi không có Permit |

Ví dụ Minh có role editor ở `T-A` và permission `document.update`, nhưng không có nghĩa Minh sửa được tài liệu `D-2` của Lan. Nếu policy đòi owner, PDP vẫn trả Deny cho yêu cầu này.

**Authentication** trả lời người gọi là ai. **Authorization** trả lời người đó có được làm hành động nào trên đối tượng nào trong hoàn cảnh nào. Permission catalog thuộc phần **thiết kế khả năng cấp quyền**, không phải cơ chế xác thực.

## 2. Vì sao hệ thống cần một catalog thống nhất?

Khi không có catalog, các nhóm phát triển thường dùng các chuỗi tự đặt trong code:

~~~text
canEditDoc
edit_document
document:write
updateDocument
manageFiles
DOC_EDITOR
~~~

Chúng có thể cùng nghĩa, khác nghĩa hoặc khác phạm vi mà không ai biết chắc. Hệ quả:

- **Thiếu kiểm soát:** endpoint mới không có permission hoặc kế thừa quyền quá rộng.
- **Không nhất quán:** REST yêu cầu `document.update` còn GraphQL mutation chỉ kiểm tra `document.read`.
- **Cấp thừa quyền:** role `editor` được gán thêm quyền share, delete hay export do dùng nhóm `manage` mơ hồ.
- **Khó rà soát:** quản trị viên không biết một permission cho phép thao tác thực tế nào.
- **Khó thay đổi:** rename permission làm policy, token, role mapping hoặc audit cũ mất tương thích.
- **Khó kiểm toán:** không có danh sách chuẩn để xác định quyền nhạy cảm nào được cấp, sử dụng hoặc bỏ sót.

Catalog là **hợp đồng chung** giữa sản phẩm, kỹ thuật, bảo mật, vận hành và kiểm thử. Tuy nhiên, catalog không tự bảo vệ dữ liệu; mọi đường truy cập vẫn cần PEP thực thi quyền đúng.

## 3. Mô hình hóa permission theo action và resource

Một cách đặt tên dễ hiểu là:

~~~text
<resource-type>.<business-action>

document.read
document.update
document.share
document.transferOwnership
invoice.approve
member.invite
role.grant
~~~

Trong Markdown này, dấu `<` và `>` minh họa các phần của quy tắc đặt tên; chúng không phải ký tự bắt buộc trong permission ID.

Tên được chọn phải **ổn định, nhất quán và dễ truy nguyên ý nghĩa**. Một dự án có thể dùng `document:read` thay vì `document.read`; không cần áp một dấu phân cách duy nhất cho mọi hệ thống.

### Ba cấp độ cần phân biệt

1. **Permission ID:** `document.update` — thao tác logic được kiểm soát.
2. **Resource instance:** `D-1` — tài liệu cụ thể mà user muốn sửa.
3. **Policy constraints:** tenant, owner, status, field allowlist, step-up và các ràng buộc khác.

Thông thường, **không tạo permission ID theo từng tài liệu**, ví dụ `document.D-1.update` hoặc `document.D-2.update`. Tài liệu nên là dữ liệu của request và quan hệ cấp đối tượng. Tránh tạo một role hoặc permission definition cho mỗi resource nếu ngữ nghĩa hành động giống nhau.

### Không gộp các hành động có mức rủi ro khác nhau

| Permission | Hành động nghiệp vụ | Rủi ro nếu bị gộp vào quyền quá rộng |
| --- | --- | --- |
| `document.read` | Xem nội dung và trường được phép | Đọc toàn bộ trường nhạy cảm của resource |
| `document.update` | Sửa nội dung được cho phép | Ghi đè owner, tenant hoặc trạng thái do mass assignment |
| `document.delete` | Xóa tài liệu theo quy tắc retention | Xóa dữ liệu quan trọng |
| `document.share` | Chia sẻ tài liệu cho subject khác | Tạo đường truy cập ngoài phạm vi |
| `document.transferOwnership` | Đổi người sở hữu | Thay đổi cơ sở xác định quyền trong tương lai |
| `document.approve` | Duyệt trạng thái nghiệp vụ | Bỏ qua quy tắc phê duyệt và separation of duties |
| `attachment.download` | Tải tệp gắn với tài liệu | Xuất tệp mà chỉ được xem metadata |
| `report.export` | Xuất nhiều tài nguyên | Lộ một tập dữ liệu lớn hoặc file kết quả lưu lâu |
| `role.grant` | Cấp role cho người khác | Leo thang đặc quyền hoặc chiếm tenant |

Quyền `document.read` **không tự mở quyền** `attachment.download` hoặc `report.export`; quyền `document.update` không tự cho phép `document.share` hay `document.transferOwnership`.

Các action có tên `manage` hoặc wildcard `document.*` chỉ nên tồn tại nếu đã định nghĩa rất rõ **các quyền con và nghĩa vụ**, có chủ sở hữu phê duyệt và có test đảm bảo không mở rộng vô ý. Đặc biệt không gán wildcard như một cách tránh việc thiết kế catalog.

## 4. Metadata nào nên có trong từng mục catalog?

Mỗi permission nên có thông tin vừa đủ cho review, thực thi và vận hành.

| Thuộc tính | Mục đích | Ví dụ |
| --- | --- | --- |
| `id` | Định danh duy nhất, ổn định | `document.share` |
| `description` | Ý nghĩa nghiệp vụ rõ ràng | “Chia sẻ tài liệu với người nhận hợp lệ” |
| `resourceType` | Loại đối tượng cần bảo vệ | `document` |
| `action` | Hành động chuẩn | `share` |
| `riskLevel` | Mức nhạy cảm để review, không phải điều kiện cấp quyền tự động | `high` |
| `scopeKinds` | Những phạm vi grant/role được hệ thống hỗ trợ | `tenant`, `project` hoặc `resource` |
| `conditions` | Các thuộc tính policy bắt buộc | active membership, owner, draft, step-up |
| `obligations` | Yêu cầu phải làm khi Permit | audit bắt buộc |
| `enforcementPoints` | Nơi phải chặn request | REST handler, GraphQL resolver, worker |
| `ownerTeam` | Nhóm chịu trách nhiệm về ngữ nghĩa quyền | Document Platform |
| `lifecycleStatus` | Trạng thái của định nghĩa | proposed/active/deprecated/retired |
| `introducedIn` | Mốc phiên bản có permission | `authz-policy-v3` |
| `replacement` | Quyền thay thế khi deprecate | `document.updateContent`, nếu có |

**Catalog metadata không đồng nghĩa một PDP tự hiểu tất cả thông tin trên.** Ví dụ `riskLevel=high` giúp quy trình review chặt hơn, nhưng không tự động chặn request nếu policy không đọc trường này. `scopeKinds` liệt kê các kiểu phạm vi được thiết kế; nó không phải bằng chứng user thuộc các phạm vi đó.

### Ví dụ catalog dễ đọc trong tài liệu

| Permission ID | Phạm vi khái niệm | Điều kiện cấp quyền điển hình | Mức rủi ro minh họa |
| --- | --- | --- | --- |
| `document.read` | Một tài liệu | Thành viên active cùng tenant; restricted cần quan hệ phù hợp | Trung bình |
| `document.update` | Một tài liệu | Editor active, owner hoặc project grant, trạng thái draft | Cao |
| `document.share` | Tài liệu + người nhận | Owner, người nhận hợp lệ, step-up/audit | Cao |
| `document.transferOwnership` | Tài liệu + owner mới | Quyền chuyển giao riêng; cả hai chủ thể hợp lệ | Cao |
| `attachment.download` | Một attachment | Quyền tải và quan hệ tài liệu cha | Cao |
| `report.export` | Một tập tài nguyên | Quyền export và scope được lọc | Cao |
| `role.grant` | Assignment trong tenant | Quản trị có quyền cấp role và ràng buộc quyền cấp | Rất cao |

Các mức rủi ro là **ví dụ đánh giá của ứng dụng**, không phải một bảng xếp hạng chuẩn cho mọi ngành.

## 5. Từ yêu cầu nghiệp vụ đến một permission mới

Giả sử sản phẩm thêm tính năng **chuyển chủ sở hữu tài liệu**. Đội phát triển không nên tái sử dụng `document.update` chỉ vì API dùng HTTP `PATCH`.

### Bước 1 — Mô tả nghiệp vụ

Hỏi: Ai được chuyển quyền? Chuyển cho ai? Khi nào? Có được chuyển giữa hai tenant không? Cần phê duyệt hoặc thông báo gì? Có lưu lịch sử và khả năng thu hồi không?

### Bước 2 — Tạo permission có tên riêng

Đề xuất `document.transferOwnership`. Định nghĩa rõ permission này bảo vệ **một lần thay đổi owner**, không bao gồm quyền cấp role, đổi tenant hoặc chia sẻ công khai.

### Bước 3 — Định nghĩa policy

Ví dụ policy:

~~~text
PERMIT document.transferOwnership IF
  authenticated(subject)
  AND activeMembership(subject, document.tenantId)
  AND subject có quyền transferOwnership trong đúng tenant
  AND document.status thuộc trạng thái được phép chuyển
  AND newOwner có membership hợp lệ cùng tenant
  AND context.stepUpSatisfied
  AND không có policy bắt buộc nào Deny

DEFAULT: không thực thi
~~~

Các thuộc tính `document.tenantId` và membership phải lấy từ nguồn tin cậy; `newOwnerId` của client chỉ là tham số đích cần xác minh. Không được dùng tên permission làm cách bỏ qua các điều kiện tenant hoặc ownership.

### Bước 4 — Xác định điểm thực thi

Route/mutation/command nào xử lý chuyển owner phải gọi enforcement; repository phải cập nhật có điều kiện và ghi audit. Không cho phép `document.update` sửa trực tiếp trường `ownerId`.

### Bước 5 — Review và test

Tạo ca đúng quyền, thiếu quyền, khác tenant, owner mới không hợp lệ, tài liệu khóa, step-up hết hiệu lực, PDP/PIP lỗi, yêu cầu lặp và thay đổi đồng thời.

### Bước 6 — Version/rollout

Thêm permission mới ở trạng thái **chưa tự gán cho mọi role cũ**. Người quản trị policy quyết định role nào có thể mang permission mới; mỗi role mapping cần review. Một endpoint mới chưa có rule Permit phải mặc định từ chối.

## 6. Quan hệ giữa catalog, RBAC, ABAC và cấp quyền theo đối tượng

Catalog đưa ra **vốn từ vựng permission**. RBAC/ABAC/ReBAC sử dụng vốn từ vựng đó để quyết định quyền trên request.

~~~mermaid
flowchart TD
    C["Permission catalog: action được định nghĩa"] --> P["Policy / PDP"]
    R["Role-permission mapping (RBAC)"] --> P
    M["Tenant membership / assignment"] --> P
    O["Owner / project relationship / ACL"] --> P
    A["Resource status, limits, step-up (ABAC)"] --> P
    Q["Request: subject + action + resource + context"] --> P
    P --> D{"Final decision?"}
    D -->|Permit hợp lệ| E["PEP thực thi đúng scope"]
    D -->|Deny / lỗi / không áp dụng| F["PEP chặn, audit"]
~~~

Ví dụ role editor có permission `document.update` trong tenant `T-A`. Khi Minh sửa `D-1`:

- **Catalog:** `document.update` là action hợp lệ.
- **RBAC:** role editor ở `T-A` có quyền yêu cầu action này.
- **Tenant isolation:** `D-1` thực sự thuộc `T-A` và membership của Minh active ở `T-A`.
- **Object-level:** Minh là owner `D-1` hoặc có project grant theo policy.
- **ABAC:** `D-1` đang draft; nếu restricted, step-up phải đạt.
- **PDP:** kết hợp điều kiện để tạo quyết định cuối cùng.
- **PEP:** chỉ sửa trường hợp lệ khi Permit và ràng buộc ghi vẫn đúng.

**Có permission trong role chỉ là điều kiện cần trong mô hình này, không tự động là điều kiện đủ.**

### Tenant scope khác loại permission

Hai user ở hai tenant có thể cùng có role editor và cùng permission `document.update`. Điều đó không có nghĩa họ chia sẻ phạm vi resource. Assignment phải có tenant:

~~~text
Role definition:
  editor -> document.read, document.update

Role assignment:
  (Minh, T-A, editor)
  (Hoa, T-B, editor)

Request:
  (Minh, document.update, D-9 thuộc T-B)
Result:
  Deny vì không có membership/assignment phù hợp tại T-B.
~~~

Không tạo permission mới `document.update.T-A` và `document.update.T-B` chỉ vì tenant khác nhau, trừ khi sản phẩm có yêu cầu đặc thù với ngữ nghĩa quyền thật sự khác và đã được thiết kế rõ. Trộn tenant vào ID của mọi permission dễ tạo **permission explosion** giống role explosion.

### Resource-level grant

Nếu user được chia sẻ tài liệu riêng lẻ, không cần tạo permission definition mới `document.D-9.read`. Giữ permission `document.read` và lưu grant theo resource:

~~~text
Grant: user Lan có quan hệ viewer với document D-9 thuộc T-A
Policy: document.read Permit nếu membership tenant hợp lệ
        AND (tài liệu normal theo rule chung OR grant viewer hợp lệ).
~~~

Phải định nghĩa ai được **tạo grant** và ai được **thu hồi grant** bằng permission riêng, chẳng hạn `document.share`; không coi việc có quyền đọc là có quyền cấp quyền đọc cho người khác.

## 7. Registry/manifest minh họa cho permission catalog

Một catalog nên có **nguồn sự thật được quản lý phiên bản**. Có thể dùng YAML/JSON trong repository, bảng database hoặc công cụ policy administration phù hợp. Ví dụ bên dưới là **manifest mô tả**, không phải cú pháp chuẩn mà mọi engine đều có thể thực thi trực tiếp.

~~~yaml
catalogVersion: 3
permissions:
  - id: document.read
    resourceType: document
    action: read
    description: Đọc nội dung tài liệu theo phạm vi được phép
    riskLevel: medium
    scopeKinds: [tenant, resource]
    ownerTeam: document-platform
    status: active
    enforcementPoints: [document-detail-api, document-list-query]

  - id: document.update
    resourceType: document
    action: update
    description: Sửa các trường nội dung hợp lệ của tài liệu
    riskLevel: high
    scopeKinds: [tenant, project, resource]
    ownerTeam: document-platform
    status: active
    enforcementPoints: [document-update-api, document-command-service]

  - id: document.share
    resourceType: document
    action: share
    description: Thay đổi quan hệ chia sẻ tài liệu
    riskLevel: high
    scopeKinds: [tenant, resource]
    ownerTeam: document-platform
    status: active
    enforcementPoints: [document-sharing-api]

  - id: role.grant
    resourceType: tenant-role-assignment
    action: grant
    description: Gán role trong tenant theo policy ủy quyền
    riskLevel: critical
    scopeKinds: [tenant]
    ownerTeam: identity-security
    status: active
    enforcementPoints: [role-assignment-service]
~~~

### Điều kiện của một registry tốt

1. Không có hai permission ID trùng nhau.
2. Tên ID và ý nghĩa rõ ràng; tránh `manage_all` không tài liệu hóa.
3. Mỗi permission có owner và tình trạng quản lý.
4. Action/resource type dùng cùng quy ước với API và policy.
5. Khi thay đổi ý nghĩa làm **mở rộng quyền**, phải review như thay đổi bảo mật, không coi là sửa câu mô tả vô hại.
6. Khi đổi tên hoặc deprecate, có kế hoạch chuyển role mapping, policy, audit và các client phụ thuộc.
7. Unknown permission hoặc permission đã retired không được cấp quyền mặc định.

## 8. Mô hình dữ liệu quản lý catalog và role-permission

Trong mô hình RBAC đơn giản, có thể giữ các bảng khác nhau cho **định nghĩa permission**, **mapping role–permission** và **assignment role**.

~~~sql
-- Danh mục quyền: những action được hệ thống nhận diện.
CREATE TABLE permission_catalog (
    permission_id TEXT PRIMARY KEY,
    resource_type TEXT NOT NULL,
    action_name TEXT NOT NULL,
    description TEXT NOT NULL,
    risk_level TEXT NOT NULL,
    lifecycle_status TEXT NOT NULL
        CHECK (lifecycle_status IN ('active', 'deprecated', 'retired'))
);

-- Role định nghĩa chức năng; ở ví dụ này role là dùng chung.
CREATE TABLE roles (
    role_id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    permission_id TEXT NOT NULL
        REFERENCES permission_catalog(permission_id),
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE tenant_role_assignments (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    PRIMARY KEY (user_id, tenant_id, role_id),
    FOREIGN KEY (user_id, tenant_id)
        REFERENCES tenant_memberships(user_id, tenant_id)
);
~~~

**Lược đồ chỉ minh họa.** Production cần bổ sung policy quản lý role custom theo tenant nếu có, constraints về quyền cấp role, phiên bản, timestamp, audit, soft-delete/revoke và chỉ mục. Một khóa ngoại tới `permission_catalog` không tự bảo đảm permission đang `active` hoặc policy cho phép hành động trên resource.

### Kiểm tra điều kiện RBAC tại tenant thực của resource

~~~sql
SELECT 1
FROM tenant_memberships AS m
JOIN tenant_role_assignments AS a
  ON a.user_id = m.user_id
 AND a.tenant_id = m.tenant_id
JOIN role_permissions AS rp
  ON rp.role_id = a.role_id
JOIN permission_catalog AS p
  ON p.permission_id = rp.permission_id
WHERE m.user_id = :authenticated_subject_id
  AND m.tenant_id = :resource_tenant_id
  AND m.status = 'active'
  AND p.permission_id = :canonical_permission_id
  AND p.lifecycle_status = 'active'
LIMIT 1;
~~~

Truy vấn này xác minh **permission có trong role active tại tenant**, nhưng chưa chứng minh user có quyền trên **resource cụ thể**. Với `document.update` vẫn cần kiểm tra owner/grant, trạng thái, field, context; với `invoice.approve` còn có hạn mức và separation of duties.

### Không để người dùng tự cấp quyền

Các hành động thay đổi `roles`, `role_permissions`, `tenant_role_assignments` và ACL/resource grant phải qua permission chuyên biệt như `role.grant` hoặc `policy.manage` được xét trong scope thích hợp, có approval và audit. Không dùng `PATCH /users/:id` để user tự chèn `role_id=tenant_admin` hoặc gửi JSON `permissions=["role.grant"]` rồi tin ngay.

## 9. TypeScript: catalog có kiểu và ánh xạ action chuẩn

Một registry trong mã nguồn giúp loại bỏ chuỗi permission viết tùy tiện và hỗ trợ review ở thời điểm phát triển.

~~~ts
const PERMISSIONS = {
  "document.read": {
    resourceType: "document",
    risk: "medium"
  },
  "document.update": {
    resourceType: "document",
    risk: "high"
  },
  "document.share": {
    resourceType: "document",
    risk: "high"
  },
  "attachment.download": {
    resourceType: "attachment",
    risk: "high"
  },
  "report.export": {
    resourceType: "report",
    risk: "high"
  },
  "role.grant": {
    resourceType: "tenant-role-assignment",
    risk: "critical"
  }
} as const;

type PermissionId = keyof typeof PERMISSIONS;

function isKnownPermission(value: string): value is PermissionId {
  return Object.prototype.hasOwnProperty.call(PERMISSIONS, value);
}

// Server quyết định action tương ứng với endpoint/command.
function permissionForDocumentCommand(
  command: "read" | "update" | "share"
): PermissionId {
  switch (command) {
    case "read": return "document.read";
    case "update": return "document.update";
    case "share": return "document.share";
  }
}
~~~

**Quan trọng:** metadata `risk` của registry không phải logic cho phép. Một permission hợp lệ về mặt cú pháp vẫn **không làm người dùng có quyền**; policy và membership/grant phải được đánh giá khi xử lý request.

Hàm `isKnownPermission` chỉ xác minh ID có trong object; nếu cần kiểm soát permission đang active/deprecated/retired, phải kết hợp catalog lifecycle trong nguồn dữ liệu/manifest và chính sách triển khai tương ứng.

### Ví dụ policy với tenant và quyền cấp đối tượng

Ứng dụng giả định:

- `viewer` có `document.read`;
- `editor` có `document.read` và `document.update`;
- `owner` là **quan hệ với tài liệu**, không phải tên role toàn tenant trong ví dụ này;
- `document.update` chỉ cho editor active là owner trên tài liệu draft.

~~~ts
type Role = "viewer" | "editor";
type Action = "document.read" | "document.update";

type Subject = { id: string; authenticated: boolean };
type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  status: "active" | "suspended";
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "approved";
  version: number;
};
type Decision =
  | { effect: "Permit"; permissionId: Action }
  | { effect: "Deny"; reasonCode: string };

const ROLE_PERMISSIONS: Record<Role, readonly Action[]> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.update"]
};

function decideDocumentAccess(input: {
  subject: Subject;
  action: string;
  resource: Document;
  membership: Membership | null;
}): Decision {
  const { subject, action, resource, membership } = input;
  const deny = (reasonCode: string): Decision =>
    ({ effect: "Deny", reasonCode });

  if (!subject.authenticated) return deny("UNAUTHENTICATED");
  if (action !== "document.read" && action !== "document.update") {
    return deny("UNKNOWN_OR_UNSUPPORTED_PERMISSION");
  }
  if (!membership ||
      membership.userId !== subject.id ||
      membership.tenantId !== resource.tenantId ||
      membership.status !== "active") {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  if (!ROLE_PERMISSIONS[membership.role].includes(action)) {
    return deny("ROLE_LACKS_PERMISSION");
  }

  if (action === "document.update") {
    if (resource.ownerId !== subject.id) {
      return deny("NOT_RESOURCE_OWNER");
    }
    if (resource.status !== "draft") {
      return deny("RESOURCE_STATE_BLOCKED");
    }
  }
  return { effect: "Permit", permissionId: action };
}
~~~

Hàm trên minh họa **RBAC + ownership + tenant + trạng thái**. Nó không cho phép `document.share` hay `role.grant` dù các ID này xuất hiện trong registry: những action đó **chưa có rule trong hàm policy này**, nên phải có policy/PEP riêng và mặc định từ chối cho tới khi được định nghĩa.

Trong production, đầu vào phải được validate ở runtime, gồm cả `membership.role` và dữ liệu của `resource`. Nếu PIP/database timeout hoặc thiếu thuộc tính, phải **fail closed** thay vì gán giá trị role/owner mặc định để cho qua.

## 10. Enforce permission tại server, không chỉ ở UI

Một endpoint update tài liệu cần lấy danh tính từ authentication, resource từ database và permission từ ánh xạ server:

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // Các hàm auth/db/response là giao diện minh họa.
  const actor = await requireAuthenticatedSubject(request);

  let doc: Document | null;
  let membership: Membership | null;
  try {
    doc = await db.findDocumentById(documentId);
    if (!doc) return notFound();
    membership = await db.findMembership(actor.id, doc.tenantId);
  } catch {
    // Không tải được thuộc tính quan trọng => không tự cấp quyền.
    return serviceUnavailable();
  }

  const action = permissionForDocumentCommand("update");
  const decision = decideDocumentAccess({
    subject: { id: actor.id, authenticated: true },
    action,
    resource: doc,
    membership
  });
  await auditAuthorizationDecision(actor.id, doc.id, action, decision);
  if (decision.effect !== "Permit") return forbidden();

  // Chỉ cập nhật field nội dung; không cho client đổi owner/tenant/status.
  const changes = validateEditableFields(request);
  const updated = await db.updateOwnedDraftConditionally({
    documentId: doc.id,
    tenantId: doc.tenantId,
    ownerId: actor.id,
    expectedVersion: doc.version,
    changes
  });
  if (!updated) return conflict();
  return ok(toAuthorizedDocumentView(updated));
}
~~~

Handler minh họa chưa bao gồm toàn bộ xử lý ngoại lệ; code thật phải bảo đảm **lỗi PDP, audit bắt buộc hoặc transaction** không tạo Permit và không để side effect chạy trái quyền. Nếu audit là obligation bắt buộc, phải xử lý thất bại theo hợp đồng chính sách.

### Chống TOCTOU khi ghi

Quyền có thể thay đổi từ lúc PDP trả Permit tới lúc database nhận lệnh update. Điều kiện tại điểm ghi nên ràng buộc tenant, owner, status, version và tư cách thành viên phù hợp:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_subject_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS a
      ON a.user_id = m.user_id
     AND a.tenant_id = m.tenant_id
    JOIN role_permissions AS rp ON rp.role_id = a.role_id
    WHERE m.user_id = :authenticated_subject_id
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
      AND rp.permission_id = 'document.update'
  )
RETURNING d.id, d.version;
~~~

Nếu câu SQL trả 0 hàng, action không được báo thành công. Tùy isolation level và cách thu hồi membership/role, cần thêm transaction, lock, phiên bản thuộc tính hoặc cơ chế đồng bộ. **Một câu SQL riêng lẻ không giải quyết mọi tình huống thu hồi quyền đồng thời**.

## 11. Catalog cho quyền đọc theo tập, trường dữ liệu và công việc nền

Catalog cần bao phủ không chỉ CRUD của một resource mà cả **những đường trích xuất hoặc thay đổi gián tiếp**.

### Đọc chi tiết và danh sách

`document.read` trên một đối tượng không tự cho phép query danh sách trả mọi tài liệu. Catalog có thể dùng cùng permission đọc nhưng policy list/search phải thực thi **lọc theo từng resource** hoặc quyền theo tập tương đương, trước đếm và phân trang.

Ví dụ SQL cho chính sách: viewer/editor active trong tenant được đọc tài liệu `normal`, owner active được đọc cả `restricted`:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_subject_id
 AND m.status = 'active'
JOIN tenant_role_assignments AS a
  ON a.tenant_id = m.tenant_id
 AND a.user_id = m.user_id
JOIN role_permissions AS rp
  ON rp.role_id = a.role_id
 AND rp.permission_id = 'document.read'
WHERE d.tenant_id = :verified_tenant_id
  AND (d.classification = 'normal'
       OR d.owner_id = :authenticated_subject_id)
ORDER BY d.created_at DESC
LIMIT :page_size OFFSET :offset;
~~~

Ví dụ này dùng quan hệ có thể trả trùng dòng nếu user có nhiều role cấp `document.read`; code thật phải xử lý bằng `EXISTS`, `DISTINCT` hoặc mô hình khác để phân trang/count đúng. Quan trọng hơn, mọi rule đọc còn lại (sharing, project, field masking, trạng thái) phải được áp tương đương với policy cuối cùng.

### Trường dữ liệu

Cho phép `document.read` **không có nghĩa mọi field được đọc**. Một số hệ thống cần permission riêng như `document.readSensitive` hoặc obligation để mask field nhạy cảm. Tương tự, `document.update` chỉ cho đổi các trường nội dung; `ownerId`, `tenantId` và `status=approved` cần action khác và kiểm soát riêng.

Chọn permission theo field riêng hay ABAC/obligation phụ thuộc độ phức tạp và yêu cầu kiểm toán. Đừng tạo một permission ID cho mỗi cột nếu các cột có chung ngữ nghĩa bảo vệ và có thể dùng policy field-level rõ ràng.

### Download, export và background job

- `attachment.download` phải kiểm tra file thực, tài liệu cha và tenant trước khi cấp signed URL.
- `report.export` cần xác định tập dữ liệu mà actor được phép xuất, thời điểm chốt quyền và thời hạn kết quả.
- `export.download` có thể là permission riêng để kiểm soát người tải lại tệp được tạo từ job trước đó.
- Service account chạy worker có quyền database rộng **không được dùng quyền kỹ thuật để vượt scope của người yêu cầu**.
- Với bulk action, phải xét từng phần tử hoặc toàn bộ tập theo mô hình all-or-nothing/partial-success đã định nghĩa.

## 12. Vòng đời của một permission: thêm, sửa, ngừng dùng, thu hồi

Danh mục quyền là **sản phẩm sống**, không phải danh sách sinh ra một lần rồi bỏ quên.

~~~mermaid
flowchart LR
    A["Proposed"] --> B["Reviewed"]
    B --> C["Active"]
    C --> D["Deprecated"]
    D --> E["Retired"]
    C --> F["New version / replacement"]
    F --> B
~~~

### 12.1. Tạo permission mới

Phải mô tả action/resource, mức rủi ro, owner, nguồn thuộc tính, các endpoint cần enforce và ma trận kiểm thử. Quyền mới **không tự động được gán** cho mọi role cũ vì sản phẩm vừa có thêm chức năng.

### 12.2. Sửa ngữ nghĩa permission

Nếu `document.update` trước đây chỉ sửa tiêu đề và nội dung, sau đó trở thành quyền chuyển owner, đó là **mở rộng quyền nghiêm trọng**. Không âm thầm sửa định nghĩa; nên tạo permission riêng `document.transferOwnership`, migrate policy và kiểm tra tác động lên các assignment cũ.

Thay đổi câu mô tả không làm thay đổi quyền có thể là cập nhật metadata; thay đổi tập action, scope hoặc rule Permit phải được review như thay đổi bảo mật.

### 12.3. Deprecate và retire

Khi bỏ `file.manage` để thay bằng `file.read`, `file.upload` và `file.delete`:

1. Thống kê role, policy, endpoint, job và token nào đang dùng ID cũ.
2. Xác định mapping mới **không tự mở rộng quyền**; mỗi quyền cần được phê duyệt theo chức năng.
3. Chạy kiểm thử so sánh **old decision / new decision / business expectation**.
4. Chuyển dần role assignment và enforcement, giám sát sai khác.
5. Đánh dấu deprecated, sau đó retired khi không còn đường hợp lệ dùng ID cũ.
6. Giữ khả năng đọc audit lịch sử; không xóa ý nghĩa cũ khiến log không giải thích được.

`retired` nghĩa permission không còn được sử dụng để cấp quyền mới theo chính sách đã định; việc dừng chấp nhận token/cached decision cũ phải có phương án xử lý rõ.

### 12.4. Cache và thu hồi

Một permission mới bị xóa khỏi role chưa chắc có hiệu lực ngay nếu PDP cache decision, token chứa role hoặc worker giữ snapshot quyền cũ. Cần quy định **TTL, invalidation, version, event thu hồi và mức độ nhất quán**; action nhạy cảm như `role.grant` có thể yêu cầu quyết định tươi và cấm dùng Permit cũ.

## 13. Quản trị permission catalog và ngăn leo thang đặc quyền

### Ai được sửa catalog và role-permission?

Sửa catalog hoặc mapping permission vào role có thể tác động tới hàng nghìn người dùng. Cần tách:

- **Người đề xuất:** product/engineer nêu nhu cầu nghiệp vụ.
- **Người review:** security và owner của resource đánh giá rủi ro.
- **Người phê duyệt:** cấp có thẩm quyền theo mức rủi ro.
- **PAP / hệ thống triển khai policy:** quản lý phiên bản, phát hành và rollback.
- **Người vận hành:** theo dõi, audit và xử lý sự cố, không tự nâng quyền để sửa nhanh.

Permission `role.grant` hoặc `permission.manage` phải có policy **tự thân rất chặt**. Ví dụ tenant admin chỉ được gán **những role được phép gán** trong tenant mình, không được gán `superadmin` hoặc cấp permission có sức mạnh lớn hơn quyền ủy quyền của mình.

### Không tin permission do client tự khai

Ví dụ request body:

~~~json
{
  "documentId": "D-1",
  "permission": "role.grant",
  "role": "tenant_admin",
  "tenantId": "T-B"
}
~~~

Không biến chuỗi `permission` do browser gửi thành bằng chứng user có quyền. Server phải xác thực actor, xác định **action chuẩn từ endpoint/command**, nạp resource và tenant thật, đánh giá policy, sau đó chặn hoặc cho thực thi.

### Ghi nhận audit

Một audit event thay đổi catalog có thể là:

~~~json
{
  "event": "authorization.permission.updated",
  "permissionId": "document.share",
  "catalogVersionBefore": 2,
  "catalogVersionAfter": 3,
  "actorId": "admin-17",
  "approvedBy": "security-reviewer-9",
  "reason": "Add mandatory approval for external sharing",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Các ID và timestamp chỉ là ví dụ. Với request thực tế, audit nên lưu subject/action/resource/tenant, policy version, effect/reason và **execution outcome**. Không ghi token, secret hoặc dữ liệu khách hàng không cần thiết vào log.

## 14. Những lỗi thiết kế catalog thường gặp

| Lỗi | Nguy cơ | Biện pháp |
| --- | --- | --- |
| Dùng `manage_all` không có đặc tả | Cấp thừa quyền | Tách action có nghĩa rõ |
| Trùng ID cho hai ý nghĩa nghiệp vụ | Quyết định sai hoặc audit mơ hồ | Registry duy nhất, kiểm tra CI |
| Mỗi tenant/project có permission ID riêng | Permission explosion | Scope và object grant |
| Permission được xem như Permit cuối cùng | Bỏ qua tenant/owner/status | Policy kết hợp RBAC/ABAC/ReBAC |
| Endpoint mới không gắn permission | Bypass authorization | Default deny, coverage test |
| Tự thêm permission nhạy cảm vào role cũ | Mở quyền rộng không được review | Approval và diff role-permission |
| Role admin có mọi permission theo wildcard | Leo thang đặc quyền | Least privilege, break-glass có kiểm soát |
| Client được tự gửi role/permission/owner | Giả mạo quyền | Thuộc tính do server xác minh |
| Permission `document.update` sửa cả owner/status | Mass assignment | Allowlist field và action riêng |
| Dùng catalog để lọc UI nhưng không kiểm tra API | Gọi API trực tiếp vượt quyền | PEP server-side tại mọi đường |
| List/export không áp cùng quyền đọc | Lộ dữ liệu qua đường gián tiếp | Row/field filter và export scope |
| Bỏ qua lifecycle deprecated/retired | Quyền cũ còn sử dụng vô hạn | Version, rollout và thu hồi |
| PDP/PIP lỗi thì cho phép | Fail-open | Chỉ Permit đáng tin mới thực thi |

## 15. Kiểm thử permission catalog

### Kiểm thử tính toàn vẹn danh mục

Kiểm tra tự động khi build hoặc review:

1. Permission ID duy nhất, đúng quy ước và có mô tả.
2. Resource type, action, risk và status thuộc tập giá trị có chủ đích.
3. Mọi permission ở role mapping đều tồn tại và được phép dùng theo lifecycle.
4. Mỗi endpoint/command nhạy cảm có ánh xạ permission rõ, không mặc định `allow`.
5. Quyền mới nhạy cảm không tự động được gán vào các role quá rộng.
6. Permission bị rename/deprecate có kế hoạch migration và không làm mất khả năng đọc audit cũ.
7. Role hierarchy và wildcard (nếu có) không mở thêm permission ngoài dự kiến.

### Ma trận kiểm thử theo subject–action–resource–context

Giả sử:

- Minh là editor active tại `T-A`, owner `D-1`.
- Lan là viewer active tại `T-A`, owner `D-2`.
- Hoa là editor active tại `T-B`, owner `D-3`.
- `D-1`: tenant `T-A`, draft.
- `D-2`: tenant `T-A`, draft.
- `D-3`: tenant `T-B`, draft.
- `D-4`: tenant `T-A`, owner Minh, approved.

| Request | Kết quả mong đợi | Lý do |
| --- | --- | --- |
| Minh đọc `D-1` | Permit | Editor active, cùng tenant |
| Minh sửa `D-1` | Permit | Editor active, owner, draft |
| Lan đọc `D-1` | Permit | Viewer active, cùng tenant, theo policy đọc normal |
| Lan sửa `D-2` | Deny | Viewer không có permission update |
| Minh sửa `D-2` | Deny | Có role nhưng không phải owner |
| Minh sửa `D-4` | Deny | Tài liệu đã approved |
| Hoa sửa `D-1` | Deny | Role tại `T-B` không có hiệu lực ở `T-A` |
| Minh gọi `document.share` khi chỉ có quyền update | Deny | Permission share phải được cấp riêng |
| Minh gọi `document.transferOwnership` chưa có policy | Deny | Unknown/unimplemented action không mở quyền |
| Người lạ gửi `permission=role.grant` trong body | Deny | Client không thể tự cấp quyền |
| PDP timeout khi Minh sửa `D-1` | Không thực thi | Không có Permit cuối cùng |
| Membership Minh bị suspended | Deny | Không còn membership active |
| Editor có Permit nhưng version `D-1` đổi trước SQL | Conflict/không cập nhật | Authorization khác execution outcome |

### Unit test ngắn cho policy

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const subject: Subject = { id: "minh", authenticated: true };
const membership: Membership = {
  userId: "minh", tenantId: "T-A",
  role: "editor", status: "active"
};
const document: Document = {
  id: "D-1", tenantId: "T-A",
  ownerId: "minh", status: "draft", version: 1
};

test("editor được sửa draft do mình sở hữu", () => {
  const decision = decideDocumentAccess({
    subject,
    action: "document.update",
    resource: document,
    membership
  });
  assert.equal(decision.effect, "Permit");
});

test("permission có trong catalog không có nghĩa tự được cấp", () => {
  const decision = decideDocumentAccess({
    subject,
    action: "document.share",
    resource: document,
    membership
  });
  assert.equal(decision.effect, "Deny");
});

test("khác owner, khác tenant hoặc sai trạng thái bị từ chối", () => {
  for (const resource of [
    { ...document, ownerId: "lan" },
    { ...document, tenantId: "T-B" },
    { ...document, status: "approved" as const }
  ]) {
    assert.equal(
      decideDocumentAccess({
        subject, action: "document.update",
        resource, membership
      }).effect,
      "Deny"
    );
  }
});

test("action không nhận diện được mặc định từ chối", () => {
  assert.equal(
    decideDocumentAccess({
      subject, action: "document.unknown",
      resource: document, membership
    }).effect,
    "Deny"
  );
});
~~~

Những test này chỉ chứng minh **hàm policy**. Integration test phải gọi API thật, kiểm tra database, object storage, queue và audit: một request Deny không được sửa bản ghi, tạo grant, phát signed URL hoặc chạy job trái quyền.

## 16. Bài tập áp dụng: thiết kế catalog cho ứng dụng hóa đơn

Một ứng dụng hóa đơn có:

- Nhân viên tạo và xem hóa đơn của mình trong tenant.
- Kế toán chỉnh thông tin hóa đơn `draft`.
- Quản lý duyệt hóa đơn `pending` trong hạn mức, không được duyệt hóa đơn do mình tạo.
- Admin tenant mời thành viên và gán một số role được ủy quyền, **không** gán superadmin.
- Người có quyền đọc hóa đơn chưa chắc được xuất báo cáo tổng hợp hoặc tải tệp đính kèm.

### Yêu cầu

1. Tạo danh sách permission ID có nghĩa rõ thay cho `invoice.manage`.
2. Phân biệt permission catalog với role-permission mapping.
3. Chọn điều kiện policy ngoài role cho `invoice.approve`.
4. Đề xuất một permission nhạy cảm cần review riêng.
5. Nêu ba test khi thêm `invoice.export` để bảo đảm không mở quyền cho role cũ.

### Gợi ý lời giải

| Permission ID | Ý nghĩa | Ví dụ role có thể được xem xét cấp |
| --- | --- | --- |
| `invoice.create` | Tạo hóa đơn ở tenant/project hợp lệ | Employee |
| `invoice.read` | Đọc hóa đơn trong scope cho phép | Employee, Accountant, Manager |
| `invoice.updateDraft` | Sửa các trường draft được phép | Accountant |
| `invoice.submit` | Gửi hóa đơn vào quy trình duyệt | Employee hoặc owner theo policy |
| `invoice.approve` | Phê duyệt hóa đơn pending | Manager |
| `invoice.reject` | Từ chối hóa đơn theo quy trình | Manager |
| `invoice.export` | Xuất tập hóa đơn được phép | Vai trò export riêng hoặc cấp có kiểm soát |
| `invoice.attachmentDownload` | Tải tệp đính kèm hợp lệ | Vai trò phù hợp theo policy |
| `member.invite` | Mời thành viên vào tenant | Tenant admin |
| `role.grant` | Gán role nằm trong quyền ủy quyền | Tenant admin được giới hạn |

Policy `invoice.approve` cần xét **membership active đúng tenant**, role manager, invoice pending, hạn mức được server xác minh, không tự duyệt (`invoice.createdBy != actor.id`) và các điều kiện bổ sung của quy trình. Catalog chỉ định danh action; không tự thực thi các điều kiện đó.

Khi thêm `invoice.export`, ba test quan trọng:

1. Role chỉ có `invoice.read` **không** tự được xuất dữ liệu.
2. Export chỉ chứa invoice thuộc tenant/tập resource được phép; cả count và file kết quả không rò dữ liệu tenant khác.
3. Khi PDP/PIP lỗi, permission không được mặc định Permit và không tạo export job hay file trái quyền.

## 17. Checklist hoàn thiện permission catalog

- [ ] Mỗi permission có ID ổn định, resource/action và ý nghĩa nghiệp vụ rõ ràng.
- [ ] Catalog không nhầm với role assignment, policy hoặc quyết định Permit.
- [ ] Những action nhạy cảm như share, export, delete, transferOwnership và role.grant có quyền riêng khi cần.
- [ ] Role-permission mapping có owner và quy trình review; không tự cấp quyền mới cho role cũ.
- [ ] Tenant được áp trong assignment/resource; không phải quyền mặc định toàn hệ thống.
- [ ] Object-level grant/relationship và ABAC xử lý owner, project, status, limit và step-up.
- [ ] Unknown, deprecated/retired hoặc chưa triển khai permission không được mặc định cho phép.
- [ ] UI, REST, GraphQL, service, worker, attachment và export đều có enforcement đúng scope.
- [ ] Không tin `permission`, `role`, `tenantId` hoặc `ownerId` do client tự khai.
- [ ] Có test Permit/Deny, cross-tenant, ownership, lỗi PDP/PIP, TOCTOU, bulk và side effect.
- [ ] Catalog và role mappings có version, audit, kế hoạch migration/rollback và thu hồi cache.
- [ ] Những người được phép sửa catalog, role-permission và grant được quản trị bằng policy riêng.

## 18. Ghi nhớ

**Permission catalog là bản đồ chuẩn của các hành động cần bảo vệ**, không phải danh sách quyền đã cấp cho một người dùng. Danh mục tốt giúp mỗi permission có **định danh rõ, phạm vi nghiệp vụ nhất quán, chủ sở hữu, trạng thái vòng đời và điểm enforcement**. Role có thể chứa permission, nhưng quyết định cho request vẫn phải xét **subject – action – resource – context**, gồm RBAC, ABAC, quyền cấp đối tượng và tenant. **Chỉ Permit cuối cùng đáng tin mới được PEP tại server thực thi**; permission chưa biết, chính sách chưa có, thiếu dữ liệu hoặc lỗi đánh giá đều phải **deny by default**. Quản trị, phiên bản hóa, kiểm thử và audit catalog giúp mở rộng chức năng mà không vô tình mở rộng đặc quyền.
