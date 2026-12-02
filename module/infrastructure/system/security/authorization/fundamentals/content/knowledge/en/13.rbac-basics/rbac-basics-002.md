# Permission gắn với role: nền tảng cấp quyền theo vai trò (RBAC)

Trong một hệ thống quản lý tài liệu, nhiều người cùng cần các thao tác giống nhau. Nhân viên xem tài liệu, biên tập viên sửa bản nháp, còn người phụ trách công bố có thể xuất tài liệu đã được duyệt. Nếu quản trị viên phải cấp từng permission cho từng tài khoản, danh sách quyền nhanh chóng khó quản lý, khó kiểm toán và dễ bị cấp thừa.

**Role-Based Access Control (RBAC)** giải quyết vấn đề này bằng cách **gắn các permission với role**, sau đó gán role thích hợp cho người dùng. Ví dụ role `editor` được gắn `document:read` và `document:update`; khi Lan được gán `editor` trong tenant `T1`, Lan có thể được xem xét thực hiện hai hành động này **trong phạm vi T1**. Tuy nhiên, role không tự cho phép Lan sửa mọi tài liệu: hệ thống còn phải xét chủ sở hữu, trạng thái tài liệu và các điều kiện khác.

Bài **Permission gắn với role** thuộc chương **RBAC nền tảng** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung sử dụng mô hình **subject – action – resource – context**, phân biệt xác thực với cấp quyền, kết hợp RBAC/ABAC, quyền theo đối tượng và tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **user/subject**, **role**, **permission**, **role assignment** và **quyết định authorization**.
2. Giải thích các quan hệ **user → role** và **role → permission**, kể cả trường hợp nhiều người dùng, nhiều role và nhiều permission.
3. Thiết kế tập permission và role theo **least privilege**, không gộp thao tác nhạy cảm chỉ để tiện cấu hình.
4. Hiểu vì sao role và permission phải gắn với **tenant, đối tượng tài nguyên, trạng thái và ngữ cảnh** khi đánh giá yêu cầu.
5. Xây dựng ví dụ dữ liệu SQL, code TypeScript kiểm tra quyền ở server, quy trình đổi quyền và ma trận kiểm thử RBAC.

## 2. Bốn khái niệm cần phân biệt

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **User/subject** | Ai đang yêu cầu thao tác? | Tài khoản `usr_lan` đã được xác thực |
| **Role** | Chủ thể đang làm chức năng gì? | `viewer`, `editor`, `publisher` |
| **Permission** | Loại thao tác nào có thể được cấp? | `document:read`, `document:update`, `document:export` |
| **Role assignment** | User được gán role nào và trong phạm vi nào? | Lan có role `editor` ở tenant `T1` |

**Permission** thường được mô hình hóa như khả năng thực hiện **một action trên một loại resource**, ví dụ `document:update`. Đây là **quyền nền** để xem xét yêu cầu; nó chưa xác định một bản ghi cụ thể có được sửa hay không.

**Role** là tập hợp các permission phù hợp với nhiệm vụ. Một role không phải loại tài khoản đặc biệt, cũng không mặc nhiên là cấp bậc quản lý. Ví dụ `tenant_admin` có thể được quyền quản lý thành viên nhưng **không** tự có quyền đọc mọi hợp đồng riêng tư.

**Role assignment** liên kết user với role. Trong sản phẩm đa tenant, assignment cần có phạm vi: cùng một người có thể là `editor` ở `T1` và `viewer` ở `T2`.

**Authorization decision** trả lời câu hỏi cụ thể tại thời điểm yêu cầu:

```text
Có cho user usr_lan thực hiện document:update
trên tài liệu DOC-42 trong tenant T1 ngay bây giờ không?
```

Để trả lời, hệ thống dùng role-permission **cùng với** các ràng buộc của tài nguyên và ngữ cảnh.

### 2.1. Authentication không thay thế authorization

Đăng nhập thành công chứng minh user là ai. Từ đó mới có thể lấy các role assignment đáng tin cậy. Ví dụ:

```text
Đăng nhập hợp lệ                -> authentication thành công
Role editor tại T1              -> có permission document:update tại T1
DOC-42 thuộc Bình và private    -> kiểm tra đối tượng thất bại
Quyết định cuối                 -> DENY
```

Không dùng claim `role=admin` trong request body hoặc header do client tự đặt để quyết định permission. Role phải được xác minh từ token/phiên được tin cậy **và** nguồn membership/quyền còn hiệu lực theo yêu cầu thu hồi của hệ thống.

## 3. Hai quan hệ cốt lõi: User–Role và Role–Permission

RBAC cơ bản mô hình hóa hai phép gán:

```text
UA (User Assignment)       : User <-> Role
PA (Permission Assignment) : Role <-> Permission
```

Đây thường là các quan hệ **nhiều–nhiều**:

- Một user có thể nhận nhiều role, ví dụ `viewer` và `auditor` tại cùng một tenant khi chính sách cho phép.
- Một role có thể được gán cho nhiều user, ví dụ tất cả biên tập viên dự án.
- Một role có thể chứa nhiều permission.
- Một permission có thể thuộc nhiều role, ví dụ `document:read` thuộc cả `viewer` và `editor`.

```mermaid
flowchart LR
    A[Lan] -->|được gán tại T1| R1[Role editor]
    B[Bình] -->|được gán tại T1| R1
    C[An] -->|được gán tại T1| R2[Role viewer]
    R1 --> P1[document:read]
    R1 --> P2[document:update]
    R2 --> P1
    P1 --> E[PDP kiểm tra resource và context]
    P2 --> E
    E --> F{ALLOW / DENY}
```

**Điểm quan trọng:** mũi tên từ role đến permission diễn tả **quyền được cấp qua cấu hình**, không phải quyền truy cập tức thời vào mọi bản ghi. Quyết định thực tế vẫn nằm ở bước kiểm tra policy.

### 3.1. Ví dụ tập permission của ứng dụng

| Permission | Ý nghĩa | Rủi ro cần lưu ý |
| --- | --- | --- |
| `document:read` | Đọc tài liệu mà user có quyền xem | Có thể lộ tài liệu riêng tư |
| `document:update` | Sửa nội dung tài liệu được phép | Thay đổi hoặc phá hủy dữ liệu |
| `document:export` | Tạo/tải bản xuất dữ liệu được phép | Có thể tạo bản sao khó thu hồi |
| `document:share` | Thay đổi người/phạm vi được xem | Mở rộng đối tượng được tiếp cận dữ liệu |
| `member:invite` | Mời người vào một tenant | Ảnh hưởng quyền truy cập trong tenant |
| `role:assign` | Gán role cho người khác | Có thể dẫn đến leo thang đặc quyền |

Không nên gộp `document:read`, `document:export`, `document:share` và `role:assign` thành một permission chung `manage` chỉ vì cùng xuất hiện trên giao diện quản lý. **Permission càng rõ hành động, càng dễ đánh giá rủi ro và cấp tối thiểu.**

### 3.2. Ví dụ gắn permission vào role

| Role | Permission được gắn | Không tự bao gồm |
| --- | --- | --- |
| `viewer` | `document:read` | Sửa, export, share |
| `editor` | `document:read`, `document:update` | Export, xóa vĩnh viễn, phân quyền |
| `publisher` | `document:read`, `document:export` | Sửa tài liệu, gán role |
| `membership_manager` | `member:invite` | Đọc tài liệu private, gán quyền admin |

Các tập trên chỉ là **chính sách minh họa**, không phải định nghĩa role bắt buộc cho mọi hệ thống. Chẳng hạn, nhiều sản phẩm yêu cầu quyền `document:export` phải tách khỏi role `publisher` và cấp tạm theo yêu cầu được phê duyệt.

## 4. Cơ chế gán permission cho role khác gì gán trực tiếp cho user?

Giả sử có 40 biên tập viên và 2 permission `document:read`, `document:update`.

**Cấp trực tiếp theo user** yêu cầu quản lý nhiều bản ghi user-permission, và khi cần bỏ `document:update`, quản trị viên phải xác định tất cả tài khoản đang có quyền đó.

**Cấp qua role** tách thành hai bước:

```text
ROLE editor   -> document:read
ROLE editor   -> document:update

Lan  -> role editor trong T1
Bình -> role editor trong T1
...
```

Khi bỏ `document:update` khỏi định nghĩa role `editor`, **mọi assignment đang dùng cùng định nghĩa role đó** bị ảnh hưởng khi policy mới có hiệu lực. Đây vừa là ưu điểm quản trị, vừa là rủi ro: một thay đổi nhỏ trong **role–permission mapping** có thể đồng loạt mở hoặc thu hẹp quyền của rất nhiều user.

| Tác vụ quản trị | Qua role | Cần chú ý |
| --- | --- | --- |
| Thêm biên tập viên | Gán `editor` vào đúng tenant | Xác minh quyền của người gán và phạm vi tenant |
| Biên tập viên chuyển nhóm | Gỡ role cũ, cấp role mới nếu cần | Không để quyền cũ tích lũy |
| Thêm permission vào `editor` | Cập nhật định nghĩa role | Đánh giá mọi user/tenant dùng role đó |
| Bỏ permission khỏi `editor` | Cập nhật định nghĩa role, đồng bộ cache | Kiểm tra user còn quyền qua role/grant khác không |
| Xóa role `editor` | Migrate/thu hồi assignment trước | Tránh dangling binding và fallback mặc định cho phép |

### 4.1. Nhiều role: phép hợp quyền không thay thế các điều kiện khác

Với mô hình RBAC chỉ có **grant cho phép**, một user có nhiều role trong cùng tenant thường nhận tập permission là **hợp** của các permission trên những role đang hiệu lực:

```text
Permissions(user, T1) = Union(
    Permissions(role) với role đã gán hợp lệ cho user trong T1
)
```

Ví dụ người có `viewer` và `publisher` được xem xét `document:read` và `document:export`. Nhưng **không được hiểu phép hợp quyền là bất kỳ policy nào ALLOW thì mọi ràng buộc khác đều bị bỏ qua**. ABAC, quyền theo đối tượng, ranh giới tenant, điều kiện MFA và các rule `DENY` bắt buộc vẫn phải được áp dụng theo thuật toán kết hợp đã định nghĩa.

### 4.2. Role hierarchy và constraint là phần mở rộng, không mặc định

Một số mô hình RBAC hỗ trợ **kế thừa role** (role hierarchy), ví dụ `senior_editor` kế thừa permission của `editor`. Hệ thống phải kiểm soát quan hệ kế thừa để tránh vô tình nâng quyền hoặc tạo vòng lặp.

Một số mô hình còn hỗ trợ **separation of duties (SoD)**: cùng một người có thể không được vừa lập vừa duyệt chính giao dịch của mình; hoặc không được đồng thời có hai role xung đột. Những điều kiện này cần được kiểm tra khi **gán/khởi hoạt role** và/hoặc khi **thực hiện action**, không được suy ra rằng role có permission `invoice:approve` thì mọi hóa đơn đều duyệt được.

Trong bài học cơ bản, ta dùng **role không kế thừa** và các grant cho phép tường minh để dễ nhìn thấy toàn bộ tập permission.

## 5. Gắn permission vào role trong hệ thống đa tenant

Trong ứng dụng đa tenant, cần phân biệt rõ:

- **Định nghĩa role:** ví dụ `editor` có hai permission `document:read` và `document:update`.
- **Role assignment có phạm vi:** Lan được cấp `editor` trong `T1`, nhưng chỉ `viewer` trong `T2`.
- **Resource có tenant:** `DOC-42` thuộc `T1`; phải xét permission trong `T1`, không lấy từ `T2`.
- **Quyền ở cấp đối tượng:** ngay trong `T1`, tài liệu private có thể chỉ cho owner đọc hoặc sửa.

| Yêu cầu | Quyền theo role của Lan | Quy tắc bổ sung | Kết quả |
| --- | --- | --- | --- |
| Đọc tài liệu tenant-public nội bộ tại `T1` | `editor` có `document:read` ở `T1` | Tài liệu cho phép thành viên `T1` đọc | **ALLOW** |
| Sửa bản nháp do Lan sở hữu tại `T1` | `editor` có `document:update` ở `T1` | Đúng owner, chưa khóa | **ALLOW** |
| Sửa tài liệu private của Bình tại `T1` | Có `document:update` ở `T1` | Không có quyền trên bản ghi | **DENY** |
| Sửa tài liệu do Lan sở hữu tại `T2` | `viewer` chỉ có `document:read` ở `T2` | Không có quyền update trong tenant đích | **DENY** |
| Đọc hợp đồng của `T3` | Không có membership `T3` | Sai ranh giới tenant | **DENY** |
| Export tài liệu từ `T1` | `editor` thiếu `document:export` | Cần permission riêng | **DENY** |

**Không truyền role toàn cục từ subject vào mọi request** nếu quyền được phân theo tenant. Một role chỉ có ý nghĩa trong **phạm vi đã cấp**, và việc user có role ở một tenant khác không tạo bất kỳ quyền nào trên tài nguyên đích.

### 5.1. RBAC cung cấp quyền nền; ABAC và ACL giới hạn thực thi

Mô hình quyết định kết hợp có thể viết:

```text
ALLOW document:update IF
    subject đã xác thực và còn active
    AND subject là thành viên active của resource.tenantId
    AND tồn tại role assignment hợp lệ trong tenant đó
    AND role đó chứa permission document:update
    AND resource.ownerId = subject.id
    AND resource.status = draft
    AND resource.locked = false

OTHERWISE DENY
```

Trong quy tắc này, **permission gắn với role là điều kiện cần, nhưng chưa đủ**. Nếu hệ thống hỗ trợ ACL chia sẻ ở cấp bản ghi hoặc permission grant trực tiếp, chúng phải có ngữ nghĩa kết hợp rõ ràng; không mặc định rằng ACL cho phép có thể vượt qua mọi ranh giới tenant hoặc policy cấm.

## 6. Mô hình lưu trữ Role–Permission trong cơ sở dữ liệu

Thiết kế phổ biến tách **danh mục role**, **danh mục permission**, **bảng ghép role_permission**, **membership** và **gán role theo tenant**. Ví dụ SQL dưới đây mang tính mô hình (cú pháp ngoại khóa/kiểu dữ liệu có thể được điều chỉnh theo database thực tế):

```sql
CREATE TABLE roles (
  id BIGINT PRIMARY KEY,
  code VARCHAR(64) NOT NULL UNIQUE
);

CREATE TABLE permissions (
  code VARCHAR(128) PRIMARY KEY
);

CREATE TABLE role_permissions (
  role_id BIGINT NOT NULL REFERENCES roles(id),
  permission_code VARCHAR(128) NOT NULL REFERENCES permissions(code),
  PRIMARY KEY (role_id, permission_code)
);

CREATE TABLE tenant_memberships (
  user_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  active BOOLEAN NOT NULL,
  PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE user_role_assignments (
  user_id VARCHAR(64) NOT NULL,
  tenant_id VARCHAR(64) NOT NULL,
  role_id BIGINT NOT NULL REFERENCES roles(id),
  active BOOLEAN NOT NULL,
  expires_at TIMESTAMP NULL,
  PRIMARY KEY (user_id, tenant_id, role_id),
  FOREIGN KEY (user_id, tenant_id)
    REFERENCES tenant_memberships(user_id, tenant_id)
);
```

**Lưu ý quan trọng về phạm vi:** ví dụ dùng **định nghĩa role dùng chung toàn hệ thống**, nhưng assignment có phạm vi tenant. Do đó việc **sửa `role_permissions` của `editor`** ảnh hưởng mọi tenant dùng định nghĩa `editor`. Nếu sản phẩm cho phép role tùy chỉnh theo từng tenant, cần mô hình **tenant-scoped role definitions** và ràng buộc phù hợp để tenant này không sửa role của tenant khác.

Một truy vấn kiểm tra **permission nền** (chưa thay thế kiểm tra subject active, owner, trạng thái và điều kiện ABAC) có thể là:

```sql
SELECT EXISTS (
  SELECT 1
  FROM tenant_memberships AS m
  JOIN user_role_assignments AS a
    ON a.user_id = m.user_id AND a.tenant_id = m.tenant_id
  JOIN role_permissions AS rp ON rp.role_id = a.role_id
  WHERE m.user_id = :user_id
    AND m.tenant_id = :tenant_id
    AND m.active = TRUE
    AND a.active = TRUE
    AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
    AND rp.permission_code = :permission_code
) AS has_role_permission;
```

Tham số `:user_id` phải đến từ principal được **server xác thực**, `:tenant_id` từ tài nguyên/tenant đang truy cập đã xác minh và `:permission_code` từ action do endpoint xác định. Không dùng các tham số client tự gửi làm bằng chứng quyền. SQL trên là một phép kiểm tra **nền** và phải được kết hợp với chính sách hiện hành tại điểm thực thi.

Trong production, cần thêm ràng buộc tính hợp lệ của role, kiểm soát ai được gán role, quản lý lịch sử, kiểm tra dữ liệu tenant đáng tin cậy và các chỉ mục truy vấn. Khóa chính ghép của ví dụ chỉ lưu **trạng thái assignment hiện tại**; lịch sử thay đổi cần hệ thống audit riêng hoặc bảng versioned phù hợp.

## 7. Ví dụ TypeScript: giải role ra permission và ra quyết định theo tài nguyên

Đoạn code sau mô phỏng bảng `role_permissions` bằng cấu hình trong server. Trong hệ thống thật, có thể lấy cấu hình này từ policy registry hoặc database tin cậy do bộ phận quản trị policy kiểm soát. `principal`, membership và tài liệu cũng phải được lấy từ nguồn đáng tin cậy, không dựng trực tiếp từ JSON request chưa xác minh.

```ts
type Permission =
  | "document:read"
  | "document:update"
  | "document:export"
  | "member:invite";

type Role = "viewer" | "editor" | "publisher" | "membership_manager";

const ROLE_PERMISSIONS: Readonly<Record<Role, readonly Permission[]>> = {
  viewer: ["document:read"],
  editor: ["document:read", "document:update"],
  publisher: ["document:read", "document:export"],
  membership_manager: ["member:invite"],
};

type TenantMembership = Readonly<{
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
  validUntilMs: number | null;
}>;

type Principal = Readonly<{
  id: string;
  active: boolean;
  memberships: readonly TenantMembership[];
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  classification: "standard" | "restricted";
  status: "draft" | "published" | "archived";
  locked: boolean;
}>;

type Environment = Readonly<{
  nowMs: number;
  verifiedMfaAtMs: number | null;
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

function hasRolePermission(
  subject: Principal,
  tenantId: string,
  permission: Permission,
  nowMs: number,
): boolean {
  if (!subject.active || !Number.isFinite(nowMs)) return false;
  return subject.memberships.some(m =>
    m.active &&
    m.tenantId === tenantId &&
    (m.validUntilMs === null ||
      (Number.isFinite(m.validUntilMs) && nowMs < m.validUntilMs)) &&
    m.roles.some(role => ROLE_PERMISSIONS[role]?.includes(permission) === true)
  );
}

function authorizeDocument(
  subject: Principal | null,
  action: "document:read" | "document:update" | "document:export",
  resource: Document,
  context: Environment,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!subject || !subject.active) return deny("INVALID_SUBJECT");
  if (!Number.isFinite(context.nowMs)) return deny("UNTRUSTED_CLOCK");

  if (!hasRolePermission(subject, resource.tenantId, action, context.nowMs)) {
    return deny("ACTION_NOT_GRANTED_FOR_TENANT");
  }
  if (resource.status === "archived") return deny("DOCUMENT_ARCHIVED");

  const canReadObject = resource.visibility === "tenant" ||
    resource.ownerId === subject.id;
  if (!canReadObject) return deny("OBJECT_ACCESS_DENIED");

  if (action === "document:read") return { effect: "ALLOW" };

  if (action === "document:update") {
    if (resource.ownerId !== subject.id) return deny("NOT_OWNER");
    if (resource.status !== "draft" || resource.locked) {
      return deny("NOT_EDITABLE");
    }
    return { effect: "ALLOW" };
  }

  if (action === "document:export") {
    if (resource.classification !== "standard") {
      return deny("RESTRICTED_EXPORT");
    }
    // Permission export chỉ hữu ích khi user vẫn có quyền đọc.
    if (!hasRolePermission(subject, resource.tenantId,
        "document:read", context.nowMs)) {
      return deny("READ_PERMISSION_REQUIRED");
    }
    const ageMs = context.verifiedMfaAtMs === null
      ? NaN : context.nowMs - context.verifiedMfaAtMs;
    if (!Number.isFinite(ageMs) || ageMs < 0 || ageMs > 10 * 60_000) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return { effect: "ALLOW" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Giải thích:** `hasRolePermission()` chỉ kiểm tra permission được gán qua role **trong đúng tenant và còn hiệu lực**; `authorizeDocument()` tiếp tục kiểm tra tài liệu cụ thể. User `editor` có permission `document:update` nhưng vẫn không được sửa tài liệu private của người khác. User `publisher` có thể export tài liệu phù hợp khi có quyền đọc, phân loại dữ liệu cho phép và MFA còn mới.

Ví dụ sử dụng:

```ts
const lan: Principal = {
  id: "usr_lan",
  active: true,
  memberships: [
    { tenantId: "T1", active: true, roles: ["editor"], validUntilMs: null },
    { tenantId: "T2", active: true, roles: ["viewer"], validUntilMs: null },
  ],
};

const doc: Document = {
  id: "DOC-42", tenantId: "T1", ownerId: "usr_lan",
  visibility: "private", classification: "standard",
  status: "draft", locked: false,
};

const env: Environment = { nowMs: Date.now(), verifiedMfaAtMs: null };

authorizeDocument(lan, "document:update", doc, env);
// { effect: "ALLOW" }: editor trong T1, owner, bản nháp chưa khóa.

authorizeDocument(lan, "document:export", doc, env);
// { effect: "DENY", reason: "ACTION_NOT_GRANTED_FOR_TENANT" }.

authorizeDocument(lan, "document:update", { ...doc, tenantId: "T2" }, env);
// { effect: "DENY", reason: "ACTION_NOT_GRANTED_FOR_TENANT" }.

authorizeDocument(lan, "document:update", { ...doc, ownerId: "usr_binh" }, env);
// { effect: "DENY", reason: "OBJECT_ACCESS_DENIED" }.
```

**Giới hạn minh họa:** `roles` là trạng thái đã được server xác minh, không phải list role do client gửi. Nếu role assignment có thời hạn **riêng từng role**, cần kiểm tra thời hạn từng assignment thay vì chỉ có `validUntilMs` chung cho membership như ví dụ. Kiểm tra runtime schema là bắt buộc khi dữ liệu đến từ mạng, database hoặc cache; **TypeScript type không tự bảo đảm** role, tenant hoặc trạng thái hợp lệ.

### 7.1. Thực thi tại API server, không chỉ tại giao diện

Ẩn nút **Sửa** với user `viewer` là hữu ích cho UX nhưng **không bảo vệ API**. PEP (Policy Enforcement Point) phải xác định action cho mỗi endpoint, lấy resource từ nguồn tin cậy và gọi policy decision trước khi đọc/ghi:

```ts
// Pseudocode: repository, authentication và audit là thành phần ứng dụng.
app.patch("/tenants/:tenantId/documents/:id", requireAuthentication,
  async (req, res) => {
    const principal = await userDirectory.loadVerifiedPrincipal(req.auth.userId);
    const document = await documents.findWithinTenant(
      req.params.tenantId, req.params.id,
    );
    if (!document) return res.sendStatus(404);

    const decision = authorizeDocument(
      principal,
      "document:update", // Route xác định action, không tin req.body.action.
      document,
      { nowMs: Date.now(), verifiedMfaAtMs: req.auth.verifiedMfaAtMs },
    );
    auditAuthorization(req.auth.userId, document.id, decision);
    if (decision.effect !== "ALLOW") return res.sendStatus(403);

    // Update có điều kiện để chống thay đổi owner/status giữa check và commit.
    return documents.updateDraftConditionally(document, req.body, res);
  });
```

Đây là **pseudocode kiến trúc**, không phải ứng dụng chạy độc lập. `findWithinTenant()` chỉ là một lớp bảo vệ: role vẫn phải được chọn theo **tenant thực tế của tài liệu**, đã được server xác nhận. Khi cập nhật dữ liệu, repository cần allowlist trường được sửa và điều kiện đồng thời để ngăn user tự đổi `tenantId`, `ownerId`, trạng thái bảo mật hoặc khai thác **time-of-check to time-of-use (TOCTOU)**. Nếu lỗi PDP/PIP hoặc không có rule hợp lệ, phải **fail closed**.

## 8. Quản lý việc gắn permission với role một cách an toàn

Thêm permission vào role thường tác động lên **toàn bộ người dùng đang giữ role đó** trong các phạm vi liên quan. Vì vậy, việc sửa bảng role-permission là thay đổi chính sách bảo mật, không phải thao tác cấu hình tùy ý.

### 8.1. Quy trình thêm một permission vào role

1. **Xác định nhu cầu:** nhiệm vụ cụ thể nào cần action mới? Có thể cấp theo nhóm nhỏ, tenant hay tài nguyên thay vì cấp cho mọi editor không?
2. **Đánh giá tác động:** role đang được gán cho bao nhiêu người và tenant? Có khả năng truy cập dữ liệu nhạy cảm hoặc tự nâng đặc quyền không?
3. **Phê duyệt:** người thay đổi mapping có đúng thẩm quyền không? Tác vụ đặc biệt cần tách người yêu cầu và người phê duyệt khi phù hợp.
4. **Cập nhật chính sách có version:** ghi nhận `policyVersion`, owner, change ticket và quy tắc kết hợp với ABAC/deny.
5. **Kiểm thử:** xác nhận người được cấp có thể hoàn thành nhiệm vụ, nhưng không truy cập chéo tenant, đọc object private hoặc vượt giới hạn ngữ cảnh.
6. **Rollout và theo dõi:** phân phối policy cho PDP/PEP, invalidate cache khi cần, quan sát quyết định `ALLOW` mới và khả năng rollback an toàn.

Nếu thêm `role:assign` vào `editor`, toàn bộ editor có thể nhận khả năng gán role cho người khác. Đây là thay đổi rủi ro cao; không nên “gộp cho tiện”, và phải kiểm soát đối tượng được gán, role tối đa có thể gán, chống tự nâng quyền và phạm vi tenant.

### 8.2. Gỡ permission và thu hồi quyền

Khi gỡ `document:update` khỏi role `editor`, người có role này không còn permission đó **qua role editor** sau khi thay đổi có hiệu lực. Tuy nhiên, họ có thể vẫn có `document:update` qua **role khác hoặc grant trực tiếp** nếu hệ thống hỗ trợ. Vì vậy cần kiểm tra **đường cấp quyền còn lại**, không chỉ sửa một dòng trong `role_permissions`.

Nếu token/decision cache còn giữ permission cũ, phải có cơ chế TTL, invalidation, policy version/epoch và/hoặc kiểm tra trạng thái hiện hành đủ để đáp ứng yêu cầu thu hồi. `PERMIT` đã cache không được được dùng vô điều kiện sau khi quyền đã bị thu hồi.

### 8.3. Tránh privilege creep và role explosion

- **Privilege creep:** người dùng đổi nhiệm vụ nhưng role cũ vẫn còn. Vòng đời joiner–mover–leaver cần cấp đúng role mới, thu hồi role không còn cần, rà soát định kỳ.
- **Role explosion:** tạo một role mới cho mỗi user hoặc mỗi tổ hợp tài nguyên dẫn đến quá nhiều role khó quản lý. Giữ role theo chức năng phổ biến; điều kiện riêng của từng tài liệu nên xét ở ABAC/ACL thay vì tạo role `editor_DOC_42` tràn lan.
- **Overprivileged role:** một role chứa quá nhiều action không liên quan, tạo “quyền dùng chung” rủi ro cao. Tách action nhạy cảm như export, share, delete, grant-role.
- **Self-escalation:** người quản lý member tự gán `tenant_admin` hoặc thêm `role:assign` cho chính role mình đang giữ. Cần chính sách cấp quyền riêng, phân tách trách nhiệm và audit.

## 9. Audit và khả năng giải thích quyền qua role

Khi audit một thao tác, chỉ log `user.role = editor` là chưa đủ nếu user có nhiều role hoặc role được đổi. Một sự kiện nội bộ nên lưu **action cụ thể, tenant/resource, role/mapping tạo grant nền, policy version, kết quả cuối cùng và lý do**.

```json
{
  "requestId": "req_722",
  "subjectId": "usr_lan",
  "tenantId": "T1",
  "action": "document:update",
  "resourceId": "DOC-42",
  "matchedRole": "editor",
  "grantedPermission": "document:update",
  "decision": "DENY",
  "reason": "NOT_OWNER",
  "policyVersion": "rbac-documents-v3"
}
```

**Phân biệt grant nền với kết quả cuối:** `matchedRole=editor` cho biết vì sao user có permission hành động, nhưng `decision=DENY` cho biết **policy cấp đối tượng** đã chặn thao tác. Không ghi `matchedRole` giả khi thực tế không có role nào khớp; audit cũng cần ghi thay đổi gán role, sửa role-permission và thu hồi quyền do ai thực hiện.

Không ghi token, cookie, mật khẩu, nội dung tài liệu bí mật hoặc dữ liệu cá nhân không cần thiết. Bảo vệ log và hạn chế người có quyền tra cứu; sử dụng correlation ID để liên kết PEP, PDP, PIP và thao tác cơ sở dữ liệu.

## 10. Ma trận kiểm thử permission gắn với role

Kiểm thử cần bao phủ **hai phép gán** (role-permission, user-role), **phạm vi tenant**, **policy cấp đối tượng** và **đường thực thi**.

| Ca kiểm thử | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Role được gán đúng | `viewer` ở `T1`, đọc tài liệu nội bộ `T1` | **ALLOW** khi quyền đối tượng đạt |
| Role thiếu permission | `viewer` sửa bản nháp mình sở hữu | **DENY** |
| Có permission qua role | `editor` ở `T1` sửa tài liệu mình sở hữu, chưa khóa | **ALLOW** |
| User có nhiều role | Cả `viewer` và `publisher` ở cùng tenant | Có tập permission hợp lệ của cả hai role, vẫn xét policy |
| Gán role ở tenant khác | `editor` trong `T1`, `viewer` trong `T2`, sửa tài liệu `T2` | **DENY** |
| Không có membership | User không thuộc tenant `T3` | **DENY** |
| Không phải owner | `editor` ở `T1` sửa tài liệu private của người khác | **DENY** |
| Trạng thái tài liệu | `editor` sửa tài liệu locked hoặc published | **DENY** |
| Xuất dữ liệu khi thiếu role | `editor` gọi `document:export` | **DENY** |
| Xuất dữ liệu restricted | `publisher` có `export`, tài liệu restricted | **DENY** |
| Thiếu MFA hợp lệ | `publisher` export, không có MFA mới | **DENY** |
| Role assignment hết hạn | `validUntilMs <= nowMs` | **DENY** |
| Membership bị thu hồi | Assignment cũ còn trong token nhưng membership inactive | **DENY** theo thời hạn thu hồi áp dụng |
| Role bị thay đổi | Gỡ permission `update` khỏi role `editor` | Không còn quyền qua role đó; kiểm tra các đường grant khác |
| Role mới hoặc action mới | Thêm action `document:delete` nhưng chưa cấp cho role | **DENY** mặc định |
| Giả mạo role | Body/header chứa `role=publisher` | Server bỏ qua dữ liệu không đáng tin cậy |
| Thay đổi role trái thẩm quyền | User tự gán `membership_manager`/`tenant_admin` | **DENY**, ghi audit |
| API bỏ middleware | Client gọi trực tiếp endpoint sửa tài liệu | Integration test phát hiện, không cho bypass |
| Bulk operation | Một danh sách có tài liệu của nhiều owner/tenant | Không sửa/trả dữ liệu ngoài quyền |
| Cache quyền cũ | Permission bị gỡ nhưng PDP cache permit cũ | Không dùng permit đã bị thu hồi trái chính sách |
| PIP/PDP lỗi | Không lấy được membership hoặc role-permission | **Fail closed**, không thực thi |

**Unit test** xác nhận role chứa đúng những permission đã định nghĩa và hàm quyết định xử lý đủ điều kiện. **Integration test** phải đi qua middleware authentication, nguồn membership/role-permission, repository, các route đọc/sửa/export, job và cache để phát hiện đường kiểm tra quyền bị bỏ quên. Với thao tác ghi, ngoài mã HTTP cần kiểm tra **không có bản ghi nào bị sửa trái quyền**.

### Bài tập tình huống

Ứng dụng có `viewer = {document:read}`, `editor = {document:read, document:update}`, `publisher = {document:read, document:export}`. Lan là `editor` tại `T1` và `viewer` tại `T2`. Tài liệu `A` thuộc `T1`, do Lan sở hữu, đang ở trạng thái `draft` và chưa khóa. Tài liệu `B` thuộc `T1`, là tài liệu private của Bình. Tài liệu `C` thuộc `T2`, do Lan sở hữu.

**Câu hỏi:** Lan được (1) sửa `A`, (2) đọc `B`, (3) xuất `A`, (4) sửa `C` hay không? Nếu quản trị viên gỡ `document:update` khỏi định nghĩa role `editor`, điều gì thay đổi?

**Đáp án:** (1) **ALLOW** vì Lan có `document:update` qua role `editor` trong `T1` và tài liệu đáp ứng điều kiện owner, trạng thái. (2) **DENY** vì dù có `document:read` trong `T1`, `B` là tài liệu private của người khác. (3) **DENY** vì role `editor` không có permission export. (4) **DENY** vì Lan chỉ là `viewer` ở `T2`. Sau khi gỡ `document:update` khỏi `editor` và thay đổi có hiệu lực, (1) cũng phải **DENY** nếu không tồn tại grant hợp lệ khác; kiểm thử cần xác nhận không còn permit cũ từ cache/token.

## 11. Ghi nhớ

- **RBAC gắn permission với role**, rồi **gán role cho user** trong một phạm vi xác định. Hai quan hệ user–role và role–permission thường là nhiều–nhiều.
- **Role không tự cấp quyền trên mọi đối tượng**: quyền nền phải kết hợp với resource/tenant, owner, trạng thái và điều kiện ngữ cảnh theo policy ở server.
- **Một user có thể mang nhiều role**; các grant cho phép thường được hợp lại, nhưng không được bỏ qua rule `DENY`, ABAC, ACL, SoD hoặc ranh giới tenant.
- **Thiết kế permission chi tiết theo action** và role nhỏ theo nhiệm vụ; tách export, share, xóa và quản lý role để giữ nguyên tắc đặc quyền tối thiểu.
- **Thêm/gỡ permission khỏi role ảnh hưởng nhiều user**; phải review tác động, version policy, đồng bộ PDP/PEP, xử lý cache/token và rà soát quyền tồn dư.
- **Kiểm thử và audit cả nguồn gốc grant lẫn quyết định cuối** để phát hiện IDOR/BOLA, truy cập xuyên tenant, giả role, tự nâng quyền và những endpoint bỏ kiểm tra authorization.
