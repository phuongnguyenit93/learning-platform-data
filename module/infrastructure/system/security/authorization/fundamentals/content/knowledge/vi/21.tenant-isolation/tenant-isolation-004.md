# Cross-tenant request — Ngăn yêu cầu truy cập vượt ranh giới tenant

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **cross-tenant request** trong ứng dụng đa khách hàng (*multi-tenant*), phân biệt yêu cầu trái phép xuyên tenant với việc một user **chuyển tenant hợp lệ**.
2. Nhận diện rủi ro **cross-tenant data exposure**, **BOLA/IDOR**, sai phạm vi role, cache nhầm tenant và việc tin `tenantId` do client tự khai.
3. Xây dựng chính sách authorization dựa trên **subject – action – resource – context** với membership, role/permission, tenant của resource, owner/relationship và trạng thái nghiệp vụ.
4. Enforce tenant isolation tại server qua **PEP/PDP/PIP**, truy vấn có điều kiện, khóa ngoại ghép theo tenant và các lớp phòng vệ như Row-Level Security (RLS) khi thích hợp.
5. Kiểm thử các đường REST, GraphQL, bulk, search, export, file, job nền, service-to-service và ủy quyền ngoại lệ, đồng thời kiểm tra **không có side effect** khi một request không được Permit.

## 1. Cross-tenant request là gì?

**Tenant** là ranh giới tổ chức/khách hàng được hệ thống dùng để phân vùng dữ liệu và quyền. Trong SaaS quản lý chứng từ, tenant `T-A` thuộc doanh nghiệp A, tenant `T-B` thuộc doanh nghiệp B. Người dùng và tài liệu có thể cùng nằm trong một hạ tầng ứng dụng hoặc database, nhưng không vì thế được truy cập dữ liệu lẫn nhau.

Một **cross-tenant request** là request có liên quan tới tenant khác với phạm vi mà actor đang được cho phép sử dụng trong ngữ cảnh request. Ví dụ user của `T-A` gửi một ID document thuộc `T-B`.

~~~text
Actor: user-minh
Membership active: (Minh, T-A, editor)
Requested action: document.update
Target resource: D-B7 (tenant = T-B)
Current authorized context: T-A

=> Không có membership/permission hợp lệ tại T-B.
=> Không được thực thi update D-B7.
~~~

**Một request tới tenant khác không phải lúc nào cũng là tấn công.** Một consultant có thể là thành viên hợp lệ của cả `T-A` và `T-B`, nhưng mỗi role và quyền chỉ có hiệu lực **trong tenant được gán**. Nếu ứng dụng hỗ trợ chuyển tenant, cần xác minh lựa chọn tenant, membership và target resource ở **mỗi request** theo hợp đồng.

### Phân biệt ba tình huống

| Tình huống | Ví dụ | Quy tắc |
| --- | --- | --- |
| **Xuyên tenant trái quyền** | Minh chỉ có editor tại `T-A` nhưng gọi update tài liệu `T-B` | Không Permit |
| **Chuyển tenant hợp lệ** | Lan có membership active ở cả `T-A` và `T-B`, chuyển ngữ cảnh sang `T-B` rồi đọc tài liệu được phép | Có thể Permit sau khi kiểm đủ role/resource tại `T-B` |
| **Chia sẻ xuyên tenant có kiểm soát** | Tenant `T-A` xuất bản một tài nguyên cho đối tác `T-B` qua grant cụ thể | Chỉ Permit theo policy chia sẻ riêng, không mở toàn bộ dữ liệu |

**Không được kết luận** “user đã đăng nhập” hoặc “user có role editor ở đâu đó” là đủ. Tenant isolation là một phần của authorization, không phải hiệu ứng mặc định của authentication.

## 2. Ranh giới tenant nằm ở đâu trong mô hình quyền?

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, quyết định cấp quyền phụ thuộc:

- **Subject:** ai thực sự gọi; session/credential đã xác thực; actor có membership nào?
- **Action:** `document.read`, `document.update`, `membership.invite`, `report.export`...?
- **Resource:** document/attachment/project/job nào; nó thuộc tenant nào?
- **Context:** tenant đang hoạt động đã được xác minh, trạng thái object, owner, thời gian, thiết bị, ủy quyền...

Ví dụ:

~~~text
PERMIT document.update
  IF actor authenticated
  AND activeTenantContext == document.tenantId
  AND activeMembership(actor, document.tenantId)
  AND roleGrants(actor, document.tenantId, document.update)
  AND (document.ownerId == actor.id
       OR validProjectEditGrant(actor, document))
  AND document.status == draft

ELSE: không thực thi.
~~~

Trong policy minh họa, tất cả điều kiện được nối bằng **AND**: tài liệu cùng tenant nhưng khác owner vẫn có thể bị Deny; cùng role nhưng tài liệu đã approved cũng bị Deny.

### Những thuộc tính không thay thế nhau

| Khái niệm | Chức năng | Sai lầm điển hình |
| --- | --- | --- |
| `subject.id` | Danh tính đã xác thực | Tin `userId` từ JSON body |
| `membership.tenantId` | Tenant mà subject là thành viên | Gộp role của mọi tenant thành một danh sách |
| `activeTenantId` | Tenant đang được chọn trong ngữ cảnh request | Dùng header client như bằng chứng có quyền |
| `resource.tenantId` | Tenant sở hữu tài nguyên theo nguồn dữ liệu | Suy từ URL mà không đối chiếu DB |
| `permission` | Action nghiệp vụ mà role được phép yêu cầu | Coi `editor` tại `T-A` là editor toàn hệ thống |
| `ownerId` / `projectGrant` | Quyền trên đối tượng cụ thể | Coi cùng tenant là đọc/sửa mọi tài liệu |
| `actorId` / `effectiveSubjectId` | Actor thực và chủ thể được đại diện | Cho service/impersonation vượt tenant không audit |

**Tenant scope không làm object-level policy trở nên thừa.** Tenant isolation giới hạn “khách hàng nào”; BOLA/IDOR còn đòi hỏi “đối tượng nào trong khách hàng đó”.

## 3. Các kịch bản tấn công cross-tenant phổ biến

### 3.1. Thay ID đối tượng trong URL

~~~text
GET /api/documents/D-A1  (document thuộc T-A)
GET /api/documents/D-B7  (document thuộc T-B)
~~~

Nếu handler chỉ chạy `db.findById(id)` và trả JSON cho mọi user đã login, user có thể truy cập `D-B7`. Đây là **Broken Object Level Authorization (BOLA)**; cách dùng ID trực tiếp còn được gọi là **IDOR** trong nhiều tình huống.

**Không thể khắc phục bằng UUID khó đoán**: ID vẫn có thể rò từ URL, email, log, notification, file export hoặc liên kết chia sẻ.

### 3.2. Sửa tenant header hoặc tham số body

~~~http
GET /api/documents/D-B7
Authorization: Bearer <token>
X-Tenant-ID: T-B
~~~

`X-Tenant-ID`, `?tenantId=T-B` và body `{"tenantId":"T-B"}` có thể là **yêu cầu chọn tenant**, nhưng bản thân chúng **không chứng minh** caller thuộc `T-B`. Server phải xác minh membership tại tenant đó và đối chiếu tenant thật của resource.

### 3.3. Token/session chứa role không gắn tenant

~~~json
{
  "sub": "user-minh",
  "roles": ["editor"],
  "tenantId": "T-A"
}
~~~

Một token được ký hợp lệ nhưng middleware chỉ đọc `roles=["editor"]` rồi bỏ qua `tenantId` có thể cấp quyền editor trên object của `T-B`. Nếu token có nhiều tenant/role assignment, engine phải bảo toàn **cặp (tenant, role)**; không hợp nhất mọi role thành `["viewer", "editor", "admin"]` toàn hệ thống.

### 3.4. Chọn sai tenant của resource cha

~~~text
POST /projects/P-A1/documents/D-B7/attach
~~~

Nếu `P-A1` thuộc `T-A` còn `D-B7` thuộc `T-B`, handler phải kiểm tra quan hệ thật của cả project và document. Dùng tenant của parent để gán ngầm cho child hoặc tin `projectId` gửi lên là cách tạo liên kết xuyên tenant trái phép.

### 3.5. Cache hoặc file object storage dùng key thiếu tenant

Cache key `document:D-101` có thể trả dữ liệu sai nếu ID không duy nhất toàn hệ thống hoặc cache response bị dùng lại cho actor khác tenant. Một pre-signed URL dài hạn cũng có thể tiếp tục cho tải file sau khi permission/tenant đã đổi.

### 3.6. Background worker dùng service account quá rộng

API có thể kiểm tenant khi tạo export, nhưng worker chạy `SELECT * FROM documents` bằng service credential toàn DB và tạo file bao gồm cả `T-B`. Đây là rủi ro **confused deputy**: quyền kỹ thuật của service bị dùng thay cho quyền nghiệp vụ của actor.

## 4. Cách xác định tenant đáng tin ở từng request

Một quy trình nhiều tenant thường có **hai thông tin khác nhau**:

1. **Tenant requested/selected:** client hoặc session cho biết user muốn làm việc với tenant nào.
2. **Tenant thực của target resource:** xác định từ database, graph/ACL hoặc nguồn có thẩm quyền.

Request được phép không phải vì hai chuỗi `tenantId` trong header và body trùng nhau; phải có **liên kết có thể xác minh** giữa actor, tenant và resource.

### Ba bước cốt lõi

~~~mermaid
flowchart TD
    A["Actor đã xác thực"] --> B["Tenant muốn sử dụng: candidate"]
    B --> C["Xác minh membership active của actor tại tenant đó"]
    C --> D["Resolve resource thật: tenant, owner, status"]
    D --> E{"Candidate tenant == resource.tenantId?"}
    E -->|Không| X["Không thực thi"]
    E -->|Có| F["Đánh giá role/permission + object/context"]
    F --> G{"Final Permit?"}
    G -->|Có| H["PEP thực thi action có ràng buộc"]
    G -->|Không| X
~~~

### Khác nhau giữa selected tenant và tenant claim trong token

- Nếu **session chỉ đại diện một tenant**, tenant có thể được cố định trong session đã xác minh. Mọi request tới resource khác tenant phải bị chặn hoặc yêu cầu chuyển tenant bằng luồng được ủy quyền.
- Nếu **user có nhiều membership**, client có thể chọn `T-B` làm tenant mục tiêu, nhưng server phải kiểm membership active tại `T-B` và xác định role **riêng của `T-B`**. Không tái dùng role từ `T-A`.
- Nếu token chỉ mang `tenantId=T-A`, request trực tiếp tới `T-B` không được tự hợp lệ bằng cách đổi header. Cần đổi ngữ cảnh/credential hoặc cơ chế multi-tenant được thiết kế và xác minh rõ.
- Nếu ID tenant có trong hostname/path như `tenant-a.example.test` hoặc `/tenants/T-A/...`, đó vẫn là **định tuyến/yêu cầu phạm vi**, không phải bằng chứng authorization.

### Ma trận nguồn tin cậy

| Giá trị | Nguồn nên dùng | Không nên tin tuyệt đối |
| --- | --- | --- |
| `actor.id` | Authentication đã xác minh session/token | `actorId` do body khai |
| `activeTenantId` | Session context hoặc candidate đã qua xác minh membership | Header `X-Tenant-ID` chưa kiểm |
| `membership` | Tenant directory/DB/PIP tại đúng tenant | Role list do client tự gửi |
| `document.tenantId` | Resource repository đã xác minh | `tenantId` từ URL làm nguồn sự thật |
| `project.tenantId` | Project repository | Client nói project thuộc tenant nào |
| `grant` | Kho quan hệ/quyền chia sẻ đã kiểm | `sharedWith` trong JSON do caller gửi |
| `now` / `policyVersion` | Server/PDP/PAP đáng tin | Timestamp/phiên bản tùy ý từ browser |

Nếu không tải được dữ liệu quan trọng từ PIP vì timeout, **không tự suy ra tenant** từ ID hay claim chưa kiểm; với action đang yêu cầu Permit, cần fail closed.

## 5. Authentication không thay thế tenant authorization

Ứng dụng phải xác thực chữ ký, issuer, audience, expiry, token type và các ràng buộc khác theo thiết kế trước khi lấy claim; nhưng **token hợp lệ không tự cấp mọi quyền**.

### Role nên đi cùng tenant

~~~json
{
  "sub": "user-lan",
  "memberships": [
    {
      "tenantId": "T-A",
      "roles": ["editor"]
    },
    {
      "tenantId": "T-B",
      "roles": ["viewer"]
    }
  ]
}
~~~

Khi Lan truy cập `T-B`, quyền `document.update` của role `editor` tại `T-A` **không được áp dụng**. Một token nhiều membership có thể là snapshot bị cũ; hệ thống vẫn cần chính sách freshness/revocation phù hợp với hành động.

**Đừng trao quyền theo điều kiện** `actor.roles.includes("editor")` **nếu roles đã bị gộp từ nhiều tenant**. Kiểm tra phải là kiểu `hasPermission(actor, tenantOfResource, action)` và bảo đảm assignment active.

### Đổi tenant hợp lệ

Một UX cho chọn tổ chức có thể:

1. User đăng nhập bằng danh tính cá nhân.
2. UI liệt kê những tenant họ có membership active, từ server.
3. User chọn `T-B`.
4. Server xác minh membership, tạo/ngữ cảnh hóa tenant mới bằng cơ chế session/credential đáng tin.
5. Mọi API request tiếp theo so context tenant với resource tenant và role assignment.
6. Khi chuyển sang `T-A`, context được thay mới; response/cache của `T-B` không dùng lại cho `T-A`.

Việc user có cả hai membership chỉ làm **có thể** chuyển tenant; nó không cho API tự trộn dữ liệu của hai tổ chức trong một response không có chính sách cross-tenant riêng.

## 6. Policy tenant isolation kết hợp RBAC, ABAC và object-level

Xét ứng dụng tài liệu có:

- `viewer`: permission `document.read`.
- `editor`: permission `document.read` và `document.update`.
- `approver`: permission `document.read` và `document.approve`.

Policy minh họa:

~~~text
PERMIT document.read IF
  authenticated(actor)
  AND verifiedActiveTenant == document.tenantId
  AND activeMembership(actor, document.tenantId)
  AND roleGrants(actor, document.tenantId, document.read)
  AND (document.classification == normal
       OR document.ownerId == actor.id)

PERMIT document.update IF
  authenticated(actor)
  AND verifiedActiveTenant == document.tenantId
  AND activeMembership(actor, document.tenantId)
  AND roleGrants(actor, document.tenantId, document.update)
  AND document.ownerId == actor.id
  AND document.status == draft

PERMIT document.approve IF
  authenticated(actor)
  AND verifiedActiveTenant == document.tenantId
  AND activeMembership(actor, document.tenantId)
  AND roleGrants(actor, document.tenantId, document.approve)
  AND document.status == pending
  AND document.createdBy != actor.id

ELSE: không thực thi.
~~~

**Tenant guard là điều kiện chung**, phải áp trước những nhánh quyền theo owner, project grant hoặc role. Không viết:

~~~text
SAI:
  hasRole(actor, editor)
  OR document.ownerId == actor.id
  OR document.tenantId == selectedTenant
~~~

Biểu thức trên có thể cho phép chỉ bằng **một** điều kiện, bỏ qua các điều kiện còn lại. Tenant isolation, authentication và các ràng buộc bắt buộc cần được kết hợp theo policy cuối cùng.

### Owner không thay thế tenant

Một document cũ có `ownerId=Minh` nhưng đã chuyển hợp lệ sang `T-B` trong khi Minh không còn membership ở `T-B`. Policy vẫn phải từ chối. Việc ownerId khớp không tự cấp quyền tenant.

### Tenant admin không phải superadmin

Role `tenant_admin` chỉ có ý nghĩa **trong tenant được gán**. Nó không tự cho đọc hồ sơ restricted của khách hàng khác, không tự được dùng để tạo/sửa tenant toàn hệ thống, và không thể cấp role vượt tập quyền ủy quyền trong tenant.

## 7. Quy trình PEP – PDP – PIP cho request chéo tenant

~~~mermaid
sequenceDiagram
    participant U as Client
    participant E as API / PEP
    participant I as Identity/Membership PIP
    participant R as Resource DB
    participant D as PDP
    U->>E: PATCH /documents/D-B7 (tenant candidate T-A)
    E->>E: Authenticate actor, xác định action chuẩn
    E->>I: Verify active tenant context và membership
    I-->>E: Actor active tại T-A, role editor
    E->>R: Resolve D-B7
    R-->>E: D-B7 thuộc T-B, owner khác actor
    E->>D: subject/action/resource/context
    D-->>E: Deny vì tenant mismatch
    E-->>U: Không thực thi, lỗi an toàn
~~~

**Một số hệ thống nên lọc resource theo tenant ngay từ lần query đầu**, thay vì resolve ID không scope rồi mới so sánh; cách đó hạn chế cả dữ liệu bị lộ trong log/trace. Nếu cần kiểm tenant sau khi resolve để có policy phức tạp, tuyệt đối không serialize hoặc đưa dữ liệu ra side effect trước Permit.

### PEP và PDP phải thống nhất phạm vi

Kết quả `Permit` chỉ có hiệu lực cho **actor, action, resource, tenant và context** mà PDP đã đánh giá. PEP không được dùng Permit của `document.read` với resource `D-A1` để cập nhật `D-B7` hoặc để xuất cả tenant `T-B`.

PDP trả `Deny`, `NotApplicable`, `Indeterminate` hay lỗi mạng đều không phải căn cứ thực thi. Nếu có obligations như audit, masking, step-up hoặc duyệt độc lập, PEP phải đáp ứng trước khi chạy action.

## 8. SQL: thiết kế schema có tenant boundary

Tầng application phải enforce, nhưng schema có thể bổ sung rào chắn chống liên kết sai tenant.

Ví dụ lược đồ PostgreSQL đơn giản:

~~~sql
CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE documents (
    id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    status TEXT NOT NULL,
    classification TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (owner_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);

CREATE TABLE projects (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE project_documents (
    tenant_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    document_id TEXT NOT NULL,
    PRIMARY KEY (tenant_id, project_id, document_id),
    FOREIGN KEY (tenant_id, project_id)
      REFERENCES projects(tenant_id, id),
    FOREIGN KEY (tenant_id, document_id)
      REFERENCES documents(tenant_id, id)
);
~~~

**Khóa chính ghép (tenant_id, id)** giúp duy trì tính nhất quán khi ID tài nguyên có thể trùng giữa các tenant. **Khóa ngoại ghép** trên `project_documents` ngăn liên kết một project `T-A` với document `T-B` qua cùng một row tenant.

Điểm cần lưu ý:

- Foreign key tới membership **không bảo đảm** membership đang `active`; vẫn cần policy runtime.
- `owner_id` có thể là user đã bị suspended hoặc rời tổ chức; cần quy trình đổi owner hợp lệ, không xóa mọi dữ liệu theo cascade một cách vô ý.
- Tenant ID có thể được thiết kế immutable đối với update thông thường; chuyển tenant hợp lệ cần một **migration workflow riêng**, không cho client PATCH `tenantId`.
- Một số tài nguyên là **global/shared** theo nghiệp vụ: phải có model sở hữu và grant riêng, không gán tùy tiện `tenant_id=NULL` rồi bỏ check.

### Query đúng: ID và tenant cùng nằm trong WHERE

~~~sql
SELECT d.id, d.tenant_id, d.owner_id, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.user_id = :authenticated_actor_id
 AND m.tenant_id = d.tenant_id
 AND m.status = 'active'
WHERE d.id = :document_id
  AND d.tenant_id = :verified_active_tenant_id;
~~~

Không tìm thấy hàng có thể do không tồn tại, khác tenant hoặc thiếu membership; client không nhất thiết cần biết lý do nào.

**Query trên mới kiểm ranh giới tenant và membership**, chưa chứng minh actor có permission `document.read` hoặc object-level access. PEP/PDP vẫn phải áp rule cho action và resource.

### Query sai điển hình

~~~sql
-- SAI: chỉ tìm ID, bỏ qua tenant của resource.
SELECT * FROM documents
WHERE id = :document_id;

-- SAI: chỉ tìm user có role editor ở bất kỳ tenant nào.
SELECT 1 FROM tenant_role_assignments
WHERE user_id = :authenticated_actor_id
  AND role_id = 'editor';

-- SAI: lọc theo tenant do client gửi mà chưa xác minh.
SELECT * FROM documents
WHERE tenant_id = :unverified_client_tenant_id;
~~~

Với composite primary key, query thiếu tenant còn có thể trả **nhiều dòng trùng ID**, khiến code lấy nhầm bản ghi của tenant khác. Đừng dựa vào `LIMIT 1` để che lỗi thiết kế scope.

## 9. Tenant-scoped role và permission trong SQL

~~~sql
CREATE TABLE roles (
    role_id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    permission_id TEXT NOT NULL,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_role_assignments (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    expires_at TIMESTAMPTZ,
    PRIMARY KEY (user_id, tenant_id, role_id),
    FOREIGN KEY (user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);
~~~

Để kiểm role/permission của actor tại **tenant resource**, có thể dùng:

~~~sql
SELECT 1
FROM tenant_memberships AS m
JOIN tenant_role_assignments AS a
  ON a.user_id = m.user_id
 AND a.tenant_id = m.tenant_id
JOIN role_permissions AS rp
  ON rp.role_id = a.role_id
WHERE m.user_id = :authenticated_actor_id
  AND m.tenant_id = :verified_resource_tenant_id
  AND m.status = 'active'
  AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
  AND rp.permission_id = :canonical_action
LIMIT 1;
~~~

Ở đây, `:verified_resource_tenant_id` phải đến từ dữ liệu đã resolve của resource/target chứ không phải một trường tự khai. Query vẫn chưa kiểm owner, trạng thái hay các obligation khác.

## 10. Thực thi có điều kiện để chống TOCTOU

Một race có thể xảy ra ngay cả khi PDP trả Permit đúng tại T1:

~~~text
T1: Minh là editor active tại T-A, owner D-A1, status draft.
T2: Membership Minh bị suspended hoặc document chuyển owner.
T3: Handler chạy UPDATE theo quyết định Permit cũ tại T1.
=> Nếu UPDATE không có guard, dữ liệu có thể bị sửa trái quyền.
~~~

Một conditional update điển hình:

~~~sql
UPDATE documents AS d
SET status = 'reviewed',
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_active_tenant_id
  AND d.owner_id = :authenticated_actor_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS a
      ON a.user_id = m.user_id
     AND a.tenant_id = m.tenant_id
    JOIN role_permissions AS rp
      ON rp.role_id = a.role_id
    WHERE m.user_id = :authenticated_actor_id
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
      AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
      AND rp.permission_id = 'document.markReviewed'
  )
RETURNING d.tenant_id, d.id, d.version;
~~~

Đây là action minh họa **`document.markReviewed`**; nếu ứng dụng không có action này, cần định nghĩa permission và rule trước khi triển khai. Không sử dụng lệnh SQL này như thay thế mọi kiểm tra tại PEP: vẫn cần quyết định action, context, audit và những ràng buộc nghiệp vụ khác.

**Nếu 0 row được cập nhật, không báo thành công.** Một câu SQL kiểm điều kiện không tự giải quyết mọi race khi role/tenant mapping thay đổi trong transaction khác. Cần thiết kế isolation level, locking, optimistic version hoặc cơ chế nhất quán phù hợp với yêu cầu thu hồi quyền.

### Không cho PATCH tenant hoặc owner qua endpoint chung

~~~json
{
  "title": "Tài liệu mới",
  "tenantId": "T-B",
  "ownerId": "user-attacker",
  "status": "approved"
}
~~~

Nếu backend dùng `db.update({ data: request.body })`, actor có thể vượt tenant bằng **mass assignment**. Endpoint sửa nội dung chỉ nên nhận **allowlist field**, còn chuyển owner, trạng thái hoặc tenant phải dùng action riêng có policy, approval và audit tương ứng.

## 11. Row-Level Security (RLS): phòng vệ tầng database

Với PostgreSQL, **RLS** có thể hỗ trợ giới hạn hàng theo tenant. Đây là **defense in depth**, không thay thế authorization nghiệp vụ tại API.

Mẫu minh họa:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_policy
ON documents
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
);

CREATE POLICY documents_tenant_insert_policy
ON documents
FOR INSERT
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')
);
~~~

Đối với policy áp dụng mọi command, `USING` giới hạn row được thấy/đổi/xóa; `WITH CHECK` liên quan tới row mới được tạo hoặc giá trị sau update tùy command/policy. **Phải kiểm tra hiệu ứng kết hợp của nhiều policy permissive/restrictive**, vì chúng có thể tạo tập được phép rộng hơn dự kiến.

### Bốn cảnh báo quan trọng về RLS

1. `app.tenant_id` phải được thiết lập từ **verified tenant context** bởi mã server đáng tin **trong transaction/connection hiện hành**, không lấy thẳng header client rồi `SET` mà không kiểm membership.
2. Dùng `SET LOCAL` hoặc cơ chế transaction-scoped tương đương giúp giảm nguy cơ **tenant context rò giữa hai request qua connection pool**. Transaction và pooler cần được cấu hình tương thích.
3. Database role siêu quyền, owner của bảng hoặc role có `BYPASSRLS` có thể bỏ qua chính sách tùy cấu hình; `FORCE ROW LEVEL SECURITY` có ý nghĩa đối với table owner nhưng **không buộc superuser/BYPASSRLS** chịu RLS. Hãy dùng ứng dụng role tối thiểu.
4. RLS theo tenant **không tự kiểm owner/role/permission/action**. Một user cùng tenant vẫn có thể không được đọc hoặc sửa mọi row.

Nếu cấu hình tenant bị thiếu hoặc giá trị không hợp lệ, policy nên **không khớp row nào** thay vì mở toàn bộ bảng. Kiểm thử phải có trường hợp transaction **không đặt tenant**, tenant bị đổi, pool reuse và role bypass.

## 12. TypeScript: policy tenant-scoped minh họa

Ví dụ này dùng role assignment gắn tenant và resource được nạp từ server. Hàm quyết định được viết thành mã không phụ thuộc framework để dễ test.

~~~ts
type Action = "document.read" | "document.update";
type Role = "viewer" | "editor";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "restricted";
  status: "draft" | "approved";
  version: number;
};

type VerifiedContext = {
  activeTenantId: string;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const ROLE_ACTIONS: Readonly<Record<Role, readonly Action[]>> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.update"]
};

function decideDocumentRequest(input: {
  actor: Actor;
  action: string;
  resource: Document;
  membership: Membership | null;
  context: VerifiedContext;
}): Decision {
  const { actor, action, resource, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (context.activeTenantId !== resource.tenantId) {
    return deny("TENANT_CONTEXT_MISMATCH");
  }
  if (!membership ||
      !membership.active ||
      membership.userId !== actor.id ||
      membership.tenantId !== resource.tenantId) {
    return deny("NO_ACTIVE_MEMBERSHIP_IN_RESOURCE_TENANT");
  }

  if (action !== "document.read" && action !== "document.update") {
    return deny("ACTION_NOT_SUPPORTED");
  }

  if (!membership.roles.some(role =>
        ROLE_ACTIONS[role]?.includes(action) === true)) {
    return deny("MISSING_ROLE_PERMISSION");
  }

  if (action === "document.read") {
    if (resource.classification !== "normal" &&
        resource.ownerId !== actor.id) {
      return deny("RESTRICTED_NOT_OWNER");
    }
    return { effect: "Permit", ruleId: "tenant-read.v1" };
  }

  if (action === "document.update") {
    if (resource.ownerId !== actor.id) return deny("NOT_OWNER");
    if (resource.status !== "draft") return deny("NOT_DRAFT");
    return { effect: "Permit", ruleId: "tenant-update-owned.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Điều kiện tiên quyết:** `VerifiedContext` phải được tạo sau khi server xác minh tenant đang được chọn, session và membership. TypeScript không tự chứng minh đối tượng có đúng nguồn tin cậy. Nếu một bên có thể gọi hàm với `activeTenantId="T-B"` do browser tự chọn mà middleware chưa kiểm membership, kiến trúc đã sai ở ranh giới trước hàm.

Role permission trong code là ví dụ tĩnh. Hệ thống production có thể đọc catalog/role mappings từ policy service, nhưng vẫn phải bảo đảm **role của tenant này không dùng cho tenant khác**.

## 13. Handler server-side: resolve tài nguyên trong tenant

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // auth, membershipService, db, audit, response là API minh họa.
  const actor = await requireAuthenticatedActor(request);

  // Server xác minh context đã chọn: có thể từ session hoặc
  // candidate tenant đã kiểm tra membership, không tin header thô.
  const activeTenantId = await resolveVerifiedActiveTenant({
    actorId: actor.id,
    request
  });

  let document: Document | null;
  let membership: Membership | null;
  try {
    // Tenant-scoped lookup: ID cùng tenant mới có thể được resolve.
    document = await db.findDocumentInTenant({
      id: documentId,
      tenantId: activeTenantId
    });
    if (!document) return notFound();

    membership = await membershipService.loadMembership({
      actorId: actor.id,
      tenantId: activeTenantId
    });
  } catch {
    return serviceUnavailable();
  }

  const decision = decideDocumentRequest({
    actor: { id: actor.id, authenticated: true },
    action: "document.update", // Action từ route/command tại server.
    resource: document,
    membership,
    context: { activeTenantId }
  });

  await auditAuthorizationDecision({
    actorId: actor.id,
    action: "document.update",
    tenantId: activeTenantId,
    documentId,
    decision
  });

  if (decision.effect !== "Permit") return forbidden();

  // Allowlist trường nội dung; không cho đổi tenant/owner/status.
  const changes = validateEditableContentFields(await request.json());
  const updated = await db.updateOwnedDraftConditionally({
    id: document.id,
    tenantId: activeTenantId,
    actorId: actor.id,
    expectedVersion: document.version,
    changes
  });

  if (!updated) return conflictOrNotFound();
  return ok(toAuthorizedDocumentView(updated));
}
~~~

Handler là **pseudocode TypeScript**, không phải bộ SDK thực thi có sẵn. Trong production:

- Nếu `resolveVerifiedActiveTenant` hoặc authentication thất bại, không tiếp tục. Mọi lỗi PIP/PDP phải fail closed.
- `findDocumentInTenant` phải thực sự dùng `WHERE tenant_id = verifiedTenantId`, không chỉ so trong code sau khi lấy mọi tenant.
- `updateOwnedDraftConditionally` phải giữ tenant, owner, status, version và permission còn hiệu lực tại điểm ghi theo cơ chế nhất quán.
- `toAuthorizedDocumentView` phải áp field-level policy và không trả dữ liệu mật ngoài quyền.
- Nếu audit là nghĩa vụ bắt buộc, lỗi audit phải chặn hành động hoặc được xử lý bằng transaction/outbox an toàn.

Khi user không được thấy tài liệu của `T-B`, trả `404` cho scoped lookup có thể là lựa chọn để tránh tiết lộ sự tồn tại. Không nên gửi thông báo cụ thể “D-B7 thuộc doanh nghiệp khác” cho caller không được quyền biết.

## 14. Phân trang, search, report, aggregate và export

Tenant isolation phải áp ngay **trên tập row**, không chỉ sau khi lấy dữ liệu về rồi lọc ở frontend.

### Truy vấn danh sách tenant-scoped

~~~sql
SELECT d.id, d.status, d.classification
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.user_id = :authenticated_actor_id
 AND m.tenant_id = d.tenant_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_active_tenant_id
  AND d.classification = 'normal'
ORDER BY d.id
LIMIT :page_size OFFSET :offset;
~~~

Query này cho một policy đọc `normal` minh họa, **chưa kiểm tra permission `document.read`**, owner hoặc quy tắc field khác. Với hệ thống có sharing, phải áp điều kiện object tương đương policy cuối cùng trong query.

### Đừng đếm trước khi lọc tenant

~~~text
SAI:
  countAllDocuments()
  listAllDocuments()
  filterByTenantAndRoleInBrowser()

ĐÚNG:
  xác minh actor/tenant/permission;
  query có tenant/object scope;
  count, sort, pagination và response trên tập được phép.
~~~

Nếu một endpoint `/search` có filter toàn database hoặc autocomplete trả tên project `T-B`, user `T-A` có thể suy luận dữ liệu dù không tải document trực tiếp. Vì thế **filter, sort, facets, count, snippets và aggregate** cũng phải tenant-scoped trước khi trả kết quả.

### Export là một function riêng

Permission `document.read` không nhất thiết cho phép `report.export`. Một file CSV/PDF có thể chứa lượng lớn dữ liệu hoặc trường nhạy cảm:

1. Kiểm `report.export` trong tenant được xác minh.
2. Ràng buộc tập row theo tenant/object scope, không dùng truy vấn toàn DB.
3. Áp field-level policy cho từng cột.
4. Ghi actor, tenant, scope, thời hạn và policy version trong job.
5. Xác minh quyền tải kết quả ở endpoint download.

Không để tên file, error, metadata, preview hoặc cache công khai làm lộ dữ liệu tenant khác.

## 15. Parent–child, foreign key và quan hệ liên tenant

Request có thể mang nhiều ID:

~~~text
POST /tenants/T-A/projects/P-11/documents
Body: { "documentId": "D-B7" }
~~~

Nếu project `P-11` thuộc `T-A` còn `D-B7` thuộc `T-B`, server phải **resolve và so tenant của cả hai**. Không được gán child vào parent chỉ vì user có quyền trên parent.

### Composite key và join đúng

~~~sql
SELECT d.id, p.id AS project_id
FROM documents AS d
JOIN project_documents AS pd
  ON pd.tenant_id = d.tenant_id
 AND pd.document_id = d.id
JOIN projects AS p
  ON p.tenant_id = pd.tenant_id
 AND p.id = pd.project_id
WHERE d.tenant_id = :verified_active_tenant_id
  AND d.id = :document_id
  AND p.id = :project_id;
~~~

Nếu join chỉ theo `id` mà bỏ `tenant_id`, hai hàng có ID trùng ở các tenant khác nhau có thể bị ghép nhầm. Đây là lỗi phổ biến trong hệ thống sử dụng ID chỉ duy nhất **bên trong từng tenant**.

### Attachment và object storage

Một attachment có thể được định danh riêng với document:

- Kiểm attachment thuộc **document thật** nào.
- Kiểm document thuộc tenant nào và policy của subject trên document/attachment.
- Không tin `documentId` do client gửi kèm `attachmentId` nếu chưa xác minh quan hệ.
- Object storage key có thể chứa tiền tố tenant, nhưng **prefix/path không phải authorization policy**.
- Signed URL cần thời hạn và scope phù hợp; phải có chính sách khi quyền bị thu hồi sau khi URL được phát.

## 16. Cache, search index và queue: tenant context phải được truyền đúng

### Cache partitioning

Một cache key như `document:D-101` có thể thiếu thông tin:

~~~text
Không đủ:
  document:D-101
  roles:user-minh
  response:/api/dashboard

Ví dụ có scope hơn:
  tenant:T-A:document:D-101
  tenant:T-A:user:user-minh:action:document.read:policy:v4
~~~

Ngay cả cache key có tenant, response còn có thể phụ thuộc **owner, field visibility, role, context và policy version**. Không cache full response đã có sensitive field rồi dùng lại cho viewer hoặc tenant khác. Các quyết định nhạy cảm cần TTL/invalidation phù hợp, nhất là sau revoke.

### Search index

Nếu indexer đưa documents của mọi tenant vào chung index, query bắt buộc lọc tenant và object policy đáng tin. Không phụ thuộc vào filter do browser tự gửi; adapter search tại server phải áp filter được xác minh, kể cả autocomplete/facets/highlight.

### Queue và worker

Một payload job nên chứa dữ liệu đã validate để làm **ngữ cảnh truy xuất**, không thay thế quyền:

~~~json
{
  "jobType": "report.export",
  "requestId": "req-301",
  "requestedBy": "user-lan",
  "verifiedTenantId": "T-A",
  "requestedResourceScope": {
    "projectId": "P-11"
  },
  "policyVersion": "authz-v4",
  "createdAt": "2026-11-28T10:00:00Z"
}
~~~

Worker phải bảo vệ integrity của job source/queue, tenant scope, permission và resource set; chính sách sẽ quyết định **khi nào tái đánh giá** nếu actor đổi role hoặc bị thu hồi membership. Một job do client tự đẩy vào queue với `verifiedTenantId` giả cũng không được tin.

**Service credential có thể có quyền kỹ thuật để chạy batch, nhưng không phải quyền thay mặt mọi tenant.** Nếu job thực hiện tác vụ quản trị xuyên tenant hợp lệ, phải có identity, scope và policy riêng cho hệ thống đó.

## 17. Chia sẻ tài nguyên xuyên tenant có kiểm soát

Đôi khi doanh nghiệp muốn cho đối tác xem một tài liệu từ tenant khác. Không nên giải quyết bằng cách:

~~~text
if (document.shared) {
  return Permit; // SAI: không có subject/tenant/action/expiry.
}
~~~

Thay vào đó, cần một **cross-tenant sharing grant** hoặc mô hình resource chia sẻ với quy tắc rõ ràng:

~~~json
{
  "grantId": "share-701",
  "sourceTenantId": "T-A",
  "resourceId": "D-A9",
  "recipientTenantId": "T-B",
  "recipientSubjectId": "user-hoa",
  "allowedActions": ["document.read"],
  "allowedFields": ["title", "summary"],
  "expiresAt": "2026-12-05T00:00:00Z",
  "status": "active"
}
~~~

Một policy cho share cần kiểm:

1. Grant được tạo bởi actor có `document.share` tại tenant nguồn và được phê duyệt theo quy trình.
2. Resource vẫn thuộc **sourceTenant** đã khai, tồn tại và cho phép chia sẻ.
3. Người nhận thuộc **recipientTenant** đúng và có định danh/credential hợp lệ.
4. **Action**, field, scope, thời hạn và tình trạng thu hồi đều còn hiệu lực.
5. Không truy cập hoặc suy luận tài liệu khác của tenant nguồn.
6. Việc đọc/xuất bị audit theo actor thực, tenant nguồn và tenant nhận.

**Không dùng membership thông thường ở tenant nhận như bằng chứng được vào toàn bộ tenant nguồn.** Đây là **policy ngoại lệ được định nghĩa riêng**, không thay đổi mặc định tenant isolation.

### Rủi ro khi sao chép dữ liệu sang tenant nhận

Chia sẻ bằng **grant tới resource nguồn** khác với **copy dữ liệu**:

- Grant có thể được thu hồi tương đối trực tiếp tại nguồn (nhưng phải quản lý cache/signed URL).
- Bản copy đã nằm trong tenant nhận có vòng đời, retention, quyền và cơ chế thu hồi khác.
- Phải quyết định dữ liệu nhạy cảm nào được sao chép và ai chịu trách nhiệm xóa/hạn chế bản copy.

Không gọi cả hai cách là “share” mà không mô tả quyền sở hữu và mô hình audit.

## 18. Service-to-service, impersonation và break-glass

### Internal API vẫn cần tenant authorization

Một service nội bộ có mTLS hoặc service token hợp lệ nhưng gọi:

~~~text
GET /internal/tenants/T-B/documents/D-B7
~~~

Authentication của service chỉ chứng minh **service nào** đang gọi. Service còn phải được ủy quyền để truy xuất tenant `T-B` và action/resource tương ứng. Khi hành động thay mặt user, cần giữ **actor/service principal** và **effective subject** rõ ràng; không được biến role service toàn hệ thống thành quyền dữ liệu của user.

### Impersonation và hỗ trợ khách hàng

Nhân viên hỗ trợ có thể cần xem một vấn đề của tenant khách hàng. Quyền này phải có policy riêng, ví dụ:

- Đúng ticket support đã được phê duyệt.
- Phạm vi tenant/resource/action tối thiểu.
- Thời hạn rõ và step-up nếu cần.
- Audit nhân viên hỗ trợ thực, subject được đại diện và ticket.
- Ngăn tải/export dữ liệu sensitive nếu không có grant tương ứng.

Không cho user đổi `X-Impersonate-User` hoặc `X-Tenant-ID` để trở thành admin của tenant khác.

### Break-glass không phải bỏ mọi guard

Quyền khẩn cấp có thể cần để khôi phục sự cố, nhưng phải có **căn cứ cấp quyền tường minh**, TTL, reason, logging/approval, giám sát và giới hạn hành động. Một flag `isSuperAdmin` kiểm tra bằng chuỗi không đủ.

## 19. HTTP response, thông tin bị lộ và audit

### Có nên trả 403 hay 404?

| Trường hợp | Phản hồi thường gặp | Cần bảo vệ điều gì? |
| --- | --- | --- |
| Chưa xác thực | `401` | Không đọc/ghi resource |
| Đã xác thực, không thuộc tenant | `403` hoặc `404` | Không tiết lộ document/owner/tenant không được phép |
| Resource không tồn tại | `404` | Không phơi bày thông tin khác |
| Membership/PDP/PIP lỗi | `503` hoặc mã phù hợp | Không cho phép action khi không có Permit |
| Permit nhưng resource/version đổi | `409` hoặc đáp ứng an toàn | Không ghi trái điều kiện |

Một ứng dụng có thể **trả 404 cho resource bị Deny** nhằm tránh phân biệt “không tồn tại” và “tồn tại ở tenant khác”. Cần thực hiện nhất quán, không vô tình lộ qua response time, count, thông báo, mã lỗi riêng hoặc audit endpoint công khai.

### Audit một cross-tenant attempt

~~~json
{
  "event": "authorization.tenant_boundary",
  "requestId": "req-401",
  "actorId": "user-minh",
  "action": "document.update",
  "verifiedActiveTenantId": "T-A",
  "resourceId": "D-B7",
  "decision": "Deny",
  "reasonCode": "TENANT_CONTEXT_MISMATCH",
  "policyVersion": "authz-v4",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Trong log nội bộ, có thể ghi tenant resource sau khi xác minh theo mức truy cập của auditor; **không gửi thông tin tenant khác ra response cho caller không có quyền**. Không ghi token, cookie, khóa bí mật hoặc toàn bộ nội dung document vào log.

### Metrics hữu ích

- Deny do tenant mismatch theo endpoint/action, ở mức tổng hợp tránh lộ dữ liệu.
- Số response/query không có tenant filter trong test hoặc instrumentation.
- Số lần dùng stale membership, cache chéo tenant hoặc context sai.
- Tỷ lệ lỗi PDP/PIP và mức độ bị ảnh hưởng theo tenant.
- Tỷ lệ job/export vượt scope được phát hiện trước khi commit.
- **Không có update, file, queue event hoặc dữ liệu trả ra khi không có Permit hợp lệ.**

## 20. Ma trận kiểm thử cross-tenant request

### Bộ dữ liệu

- Minh: membership `editor` active tại `T-A`, không có membership `T-B`.
- Lan: `editor` active tại `T-A` và `viewer` active tại `T-B`.
- Hoa: `editor` active tại `T-B`.
- Bình: `tenant_admin` active tại `T-B`, không thuộc `T-A`.
- `D-A1`: tenant `T-A`, owner Minh, `draft`, `normal`.
- `D-A2`: tenant `T-A`, owner Lan, `draft`, `restricted`.
- `D-B1`: tenant `T-B`, owner Hoa, `draft`, `normal`.
- `D-B2`: tenant `T-B`, owner Lan, `approved`, `normal`.
- Không có grant chia sẻ xuyên tenant nào, trừ khi test nêu cụ thể.

| Request | Kỳ vọng | Giải thích |
| --- | --- | --- |
| Minh đọc `D-A1` khi active tenant `T-A` | **Permit** | Role/tenant/object đúng theo policy ví dụ |
| Minh sửa `D-A1` | **Permit** | Editor/owner/draft tại `T-A` |
| Minh sửa `D-B1` | **Deny** | Không có membership `T-B` |
| Minh gửi `X-Tenant-ID=T-B` rồi sửa `D-B1` | **Deny** | Header không cấp membership |
| Minh gửi body `tenantId=T-A` với ID `D-B1` | **Deny** | Tenant của resource thật không khớp |
| Lan đọc `D-B2` sau khi chuyển tenant hợp lệ sang `T-B` | **Permit** | Viewer active tại `T-B`, normal |
| Lan sửa `D-B2` khi active tenant `T-B` | **Deny** | Viewer `T-B` không có permission update; document approved |
| Lan dùng role editor `T-A` để sửa `D-B2` | **Deny** | Không được gộp role các tenant |
| Lan đọc `D-A2` khi active tenant `T-B` | **Deny** | Tenant context mismatch, dù Lan có membership ở `T-A` |
| Lan chuyển ngữ cảnh hợp lệ sang `T-A` rồi đọc `D-A2` | **Permit** theo rule restricted owner | Active `T-A`, owner Lan |
| Bình là tenant admin `T-B` đọc `D-A1` | **Deny** | Admin không vượt tenant |
| Hoa cố thêm document `D-A1` vào project `T-B` | **Deny** | Parent–child cross-tenant |
| Viewer gọi export khi chỉ có quyền read | **Deny** | Export là action riêng |
| PDP/PIP timeout | **Không thực thi** | Fail closed |
| Actor đang làm việc ở `T-A` nhận cached response `T-B` | **Không được lộ** | Cache partition/binding |
| Queue job có `verifiedTenantId=T-B` giả | **Không được tin** | Job source/integrity phải xác minh |
| Resource đổi tenant/owner sau Permit | **Không commit trái quyền** | Transaction/conditional update |

### Unit test TypeScript với `node:test`

Giả định `decideDocumentRequest` và các kiểu ở mục 12 đã có trong project:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const minh: Actor = { id: "minh", authenticated: true };
const editorA: Membership = {
  userId: "minh",
  tenantId: "T-A",
  active: true,
  roles: ["editor"]
};
const docA: Document = {
  id: "D-A1",
  tenantId: "T-A",
  ownerId: "minh",
  classification: "normal",
  status: "draft",
  version: 1
};
const docB: Document = {
  ...docA,
  id: "D-B1",
  tenantId: "T-B",
  ownerId: "hoa"
};

function effect(input: {
  actor?: Actor;
  action?: string;
  resource?: Document;
  membership?: Membership | null;
  activeTenantId?: string;
} = {}) {
  return decideDocumentRequest({
    actor: input.actor ?? minh,
    action: input.action ?? "document.update",
    resource: input.resource ?? docA,
    membership: input.membership === undefined
      ? editorA : input.membership,
    context: { activeTenantId: input.activeTenantId ?? "T-A" }
  }).effect;
}

test("editor/owner active đúng tenant được phép update draft", () => {
  assert.equal(effect(), "Permit");
});

test("ID resource thuộc tenant khác luôn bị từ chối", () => {
  assert.equal(effect({ resource: docB }), "Deny");
});

test("đổi selected tenant mà không đổi membership không tạo quyền", () => {
  assert.equal(effect({
    resource: docB,
    activeTenantId: "T-B"
  }), "Deny");
});

test("role editor của tenant A không có hiệu lực tại tenant B", () => {
  assert.equal(effect({
    resource: { ...docB, ownerId: "minh" },
    activeTenantId: "T-B"
  }), "Deny");
});

test("viewer hợp lệ ở tenant B được đọc nhưng không sửa", () => {
  const actor: Actor = { id: "lan", authenticated: true };
  const viewerB: Membership = {
    userId: "lan", tenantId: "T-B",
    active: true, roles: ["viewer"]
  };
  const data = { ...docB, ownerId: "lan" };

  assert.equal(effect({
    actor, action: "document.read",
    resource: data, membership: viewerB,
    activeTenantId: "T-B"
  }), "Permit");
  assert.equal(effect({
    actor, action: "document.update",
    resource: data, membership: viewerB,
    activeTenantId: "T-B"
  }), "Deny");
});

test("membership suspended, sai user hoặc action chưa định nghĩa", () => {
  assert.equal(effect({
    membership: { ...editorA, active: false }
  }), "Deny");
  assert.equal(effect({
    membership: { ...editorA, userId: "attacker" }
  }), "Deny");
  assert.equal(effect({ action: "document.export" }), "Deny");
});

test("đúng role/tenant nhưng không owner không được update", () => {
  assert.equal(effect({
    resource: { ...docA, ownerId: "lan" }
  }), "Deny");
});
~~~

Những unit test chỉ đánh giá **policy**, không chứng minh API thật tải đúng tenant từ DB. Cần integration/e2e test để kiểm dữ liệu và side effect.

## 21. Integration test và fault injection

### Checklist test các đường xuyên tenant

1. **REST ID tampering:** đổi `documentId` từ `T-A` sang `T-B`, không nhận dữ liệu.
2. **Chọn tenant bằng URL/header/body:** xác minh candidate không thay membership hoặc active session một cách tùy ý.
3. **Multi-membership:** user có role khác nhau ở hai tenant; đổi tenant hợp lệ và kiểm role đúng từng tenant.
4. **List/search/count:** bảo đảm tất cả row/filter/facet được scoped trước pagination/aggregate.
5. **Nested resource:** project `T-A` không liên kết attachment/document `T-B`; kiểm composite foreign key và service guard.
6. **GraphQL/gRPC:** resolver hoặc service method không bypass PEP của REST.
7. **Database RLS:** không tenant context, tenant sai, connection pool reuse, owner/BYPASSRLS và nhiều policy kết hợp.
8. **Cache:** cùng ID ở hai tenant; viewer và editor nhận field khác nhau; policy version thay đổi.
9. **Export/background job:** worker không thể xuất row từ tenant khác hoặc thêm cột chưa được phép.
10. **Signed URL:** file `T-B` không thể tải từ request `T-A`; URL hết hạn và có chính sách revoke.
11. **Role revocation:** membership bị suspended sau Permit, conditional write không cập nhật trái quyền.
12. **Policy/PIP fault:** timeout, malformed decision, tenant mismatch, response stale; không side effect.
13. **Impersonation/servicing:** chỉ permit đúng ticket/grant đã duyệt, lưu actor thực và target tenant.
14. **Bulk:** một ID ngoài tenant không được cập nhật chỉ vì phần tử đầu batch đúng tenant.
15. **Mass assignment:** body chứa `tenantId`, `ownerId` và `status` trái phép không được ghi.

### Kiểm kết quả thực thay vì chỉ nhìn HTTP

Với một request bị Deny, kiểm:

~~~text
HTTP response: không có body/metadata của tenant khác
Database:     0 row trái quyền bị cập nhật/xóa
Object store: không phát URL và không sinh file trái quyền
Queue:        không phát side-effect job/event
Cache:        không lưu hoặc trả response vượt tenant
Audit:        có decision Deny và execution NotExecuted
~~~

Trường hợp Permit nhưng không commit do conflict cần audit **authorization=Permit, execution=Conflict/NotExecuted**, không ghi sai “đã cập nhật”.

### Một ví dụ test race condition

~~~text
1. Tạo document D-A1 ở T-A, owner Minh, version 7.
2. Cho request R1 của Minh đánh giá policy -> Permit.
3. Chặn R1 trước thao tác UPDATE bằng barrier test.
4. Giao dịch R2 chuyển owner của D-A1 sang Lan hoặc revoke role.
5. Tiếp tục R1.
6. Xác minh R1 không sửa document theo quyền cũ.
7. Xác minh audit/response phản ánh conflict, không thành công.
~~~

Đây là cách kiểm **TOCTOU** có kiểm soát, không cần đoán request sẽ chạy nhanh hay chậm.

## 22. Bài tập thiết kế: cổng cộng tác nhiều doanh nghiệp

Một hệ thống có ba tenant:

- `T-A`: công ty A, Minh là editor.
- `T-B`: công ty B, Hoa là approver.
- `T-C`: đối tác C, Lan là viewer.

Yêu cầu:

1. Mỗi tenant sở hữu các project/document riêng.
2. User có thể có membership ở nhiều tenant với role khác nhau.
3. Một tenant có thể chia sẻ **một tài liệu** cho một đối tác khác trong thời hạn ngắn, chỉ được đọc `title` và `summary`.
4. Tenant admin chỉ quản lý thành viên của tenant mình.
5. Worker tạo báo cáo chỉ được lấy những document mà actor được xuất.
6. Không được sửa `tenantId` qua PATCH thông thường.

### Câu hỏi

1. Cần lưu **những trường nào** để xác minh membership và tenant thực của document?
2. Điều gì xảy ra nếu Minh biết `documentId` của tenant `T-B`?
3. User có role editor tại `T-A` và viewer tại `T-B` thì khi truy cập `T-B` được thực hiện những action nào?
4. Nếu một URL `/tenants/T-A/documents/D-B7` chứa tenant path `T-A` nhưng document thuộc `T-B` thì quyết định nào đúng?
5. Định nghĩa một cross-tenant read grant hợp lệ cho đối tác `T-C`, gồm field/action/expiry.
6. Vì sao object storage prefix `tenants/T-A/...` hoặc token có role `admin` không đủ thay thế authorization?
7. Cách ngăn worker export trả dữ liệu nhiều tenant khi chỉ được yêu cầu xuất `T-A`?
8. Hãy viết ít nhất tám negative test bao gồm cache sai tenant, chuyển tenant không hợp lệ và lỗi PDP.

### Gợi ý trả lời

1. Có `membership(userId,tenantId,status,roles)`, `document(id,tenantId,ownerId,status,version)`, project relationship và policy/grant phù hợp.
2. **Deny** nếu Minh không có membership/grant hợp lệ ở `T-B`; biết ID không phải quyền.
3. Chỉ các permission được cấp qua role `viewer` tại `T-B` và các rule object/context tương ứng; không lấy editor ở `T-A` để update `T-B`.
4. **Không thực thi** vì tenant candidate không khớp tenant thật của target; API có thể trả 404 để che sự tồn tại.
5. Grant xác định resource `D-A9` thuộc `T-A`, recipient cụ thể trong `T-C`, action `document.read`, field `title/summary`, thời hạn và trạng thái active, cùng quy trình revoke/audit.
6. Prefix/token chỉ là định tuyến hoặc chứng thực một số claim; PEP vẫn phải xác minh actor, action, resource, tenant và grant.
7. Tạo export job từ scope được xác minh, lọc row theo tenant và object, giới hạn cột, tái đánh giá theo chính sách và kiểm download.
8. Test các ID ngoài tenant, role sai tenant, thiếu membership, forged header/body, cross-tenant parent/child, cache collision, RLS unset tenant, service account bypass, PDP timeout và role revoked.

## 23. Checklist triển khai cross-tenant request an toàn

- [ ] Actor được xác thực; tenant request là candidate cần xác minh, không phải quyền tự động.
- [ ] Membership và role/permission luôn gắn đúng tenant; không gộp role từ mọi tenant.
- [ ] Tenant của target resource được resolve từ nguồn đáng tin; không suy duy nhất từ URL/body/header.
- [ ] Verified active tenant và tenant của resource phải khớp, trừ policy cross-tenant grant tường minh.
- [ ] Cùng tenant chưa đủ: object ownership, action, field visibility, trạng thái và context vẫn cần kiểm.
- [ ] PEP tại server kiểm Permit cuối cùng đúng actor/action/resource/tenant/context.
- [ ] Deny, NotApplicable, Indeterminate, timeout hay PIP lỗi đều **không được thực thi**.
- [ ] SQL/ORM dùng tenant-scoped query; không sử dụng ID-only query cho tài nguyên tenant.
- [ ] Schema dùng khóa và quan hệ tenant-consistent; parent/child không ghép nhầm tenant.
- [ ] Conditional write/transaction kiểm lại tenant, owner, permission, status, version để chống TOCTOU.
- [ ] DB RLS (nếu dùng) lấy context đã xác minh, transaction-scoped và kiểm role bypass/connection pool.
- [ ] Không cho mass assignment sửa `tenantId`, `ownerId` hay role qua PATCH chung.
- [ ] List, search, count, sort, aggregate, export, nested resolver và bulk đều giữ tenant scope.
- [ ] Cache response/decision/search index và object storage key không gây rò chéo tenant.
- [ ] Job nền và service account không dùng quyền kỹ thuật thay permission nghiệp vụ.
- [ ] Cross-tenant sharing/delegation/impersonation chỉ qua grant có subject, resource, action, tenant, TTL, audit.
- [ ] Role revocation, tenant switch, move/copy resource và policy rollout có freshness/invalidation.
- [ ] Audit tách effect và execution outcome, tránh trả chi tiết tenant/resource bị Deny cho caller.
- [ ] Negative test kiểm cả response, database, file, event, cache và log; không chỉ HTTP status.

## 24. Ghi nhớ

**Cross-tenant request phải được xét bằng ranh giới tenant của chủ thể và của tài nguyên thực, không bằng sự trùng khớp của những chuỗi do client khai.** Trong ứng dụng đa khách hàng, authentication chỉ xác định người gọi; một role chỉ có hiệu lực **trong tenant mà nó được gán**. Muốn Permit, PEP/PDP phải kết hợp **subject – action – resource – context**, membership active, permission tại tenant của resource, object-level authorization và điều kiện nghiệp vụ. Truy vấn tenant-scoped, khóa ngoại ghép, conditional update và RLS là những lớp phòng vệ bổ sung; không lớp nào tự thay thế quyết định cuối cùng ở server. Những ngoại lệ chia sẻ xuyên tenant phải có grant cụ thể, giới hạn action/field/resource/thời hạn và audit. Khi thiếu Permit đáng tin hoặc dữ liệu xác minh bị lỗi, hệ thống phải **deny by default / fail closed**, bảo đảm không có dữ liệu hoặc side effect nào vượt qua tenant boundary.
