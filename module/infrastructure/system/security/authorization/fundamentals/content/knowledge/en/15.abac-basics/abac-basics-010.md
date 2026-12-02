# ABAC so với RBAC: chọn mô hình phân quyền theo vai trò hay thuộc tính?

Giả sử An và Bình đều có role `editor` trong hệ thống quản lý tài liệu. Theo quy tắc RBAC cơ bản, cả hai có permission `document:update`. Tuy nhiên, An phụ trách dự án A, Bình phụ trách dự án B; tài liệu của dự án A chỉ cho người thuộc nhóm A chỉnh sửa, chưa bị khóa và vẫn nằm trong tenant đang làm việc. Nếu chỉ kiểm tra role `editor`, hệ thống có thể cho Bình sửa nhầm tài liệu A. **Attribute-Based Access Control (ABAC)** cho phép diễn đạt các điều kiện cụ thể đó bằng **thuộc tính của chủ thể, hành động, tài nguyên và ngữ cảnh**.

**Role-Based Access Control (RBAC)** và **ABAC** đều nhằm trả lời câu hỏi **ai được thực hiện hành động nào trên tài nguyên nào**. Khác biệt chủ yếu nằm ở **căn cứ ra quyết định**: RBAC dùng các role và permission gắn với role, còn ABAC đánh giá policy dựa trên tổ hợp thuộc tính. Trên thực tế, nhiều sản phẩm kết hợp cả hai: **role định nghĩa quyền nền, thuộc tính giới hạn việc sử dụng quyền trên yêu cầu cụ thể**.

Bài **ABAC so với RBAC** nằm trong chương **ABAC nền tảng** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta dùng mô hình **subject – action – resource – context**, phân biệt authentication với authorization, xem xét RBAC/ABAC theo đối tượng và tenant, thực thi ở server, quản trị policy, kiểm toán và kiểm thử lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích RBAC và ABAC bằng cùng một ví dụ, phân biệt **role**, **permission** và **attribute**.
2. So sánh độ linh hoạt, tính dễ quản trị, sự phụ thuộc dữ liệu, tính dễ giải thích và rủi ro của hai mô hình.
3. Chỉ ra trường hợp RBAC đơn thuần là đủ, trường hợp cần ABAC và lý do nên dùng **hybrid RBAC + ABAC**.
4. Viết policy theo thuộc tính subject, action, resource, context với **ràng buộc tenant và đối tượng**.
5. Thiết kế kiểm tra ở server, nguồn thuộc tính đáng tin cậy, xử lý lỗi **fail closed**, audit và ma trận kiểm thử các trường hợp vượt quyền.

## 2. RBAC là gì?

**RBAC** (*Role-Based Access Control*) cấp quyền dựa trên vai trò. Quản trị viên gắn permission vào role, rồi gán role cho user trong phạm vi phù hợp:

```text
User An  --được gán--> Role editor --chứa--> document:read
                                      \----> document:update

User Bình --được gán--> Role viewer --chứa--> document:read
```

Với một ứng dụng đa tenant, phải nói rõ role **có hiệu lực ở đâu**: An có thể là `editor` tại `T1` nhưng chỉ là `viewer` tại `T2`. `editor` trong `T1` không tạo ra quyền `document:update` trên dữ liệu `T2`.

Một phép kiểm tra RBAC nền đơn giản:

```text
hasPermission(subject, "document:update", tenantOf(resource))
= tồn tại một role assignment đang hiệu lực trong tenant đó
  mà role có permission "document:update".
```

**Ưu điểm:** phù hợp cơ cấu nhiệm vụ ổn định như `viewer`, `editor`, `finance_approver`; cấp quyền hàng loạt dễ, tương đối dễ giải thích và kiểm toán. **Giới hạn:** chỉ biết permission từ role chưa đủ phân biệt chủ sở hữu của một bản ghi, trạng thái tài liệu, bộ phận, độ nhạy cảm hoặc thời gian MFA.

### 2.1. Role có permission không tự chứng minh quyền đối tượng

Ví dụ `editor` được cấp `document:update`. Nếu yêu cầu là sửa `DOC-42` của tenant khác hoặc tài liệu đang bị khóa, việc cho phép chỉ vì thấy role `editor` tạo ra nguy cơ **IDOR/BOLA** và truy cập xuyên tenant. Một hệ thống dựa trên RBAC hoàn toàn vẫn **có thể** bổ sung các kiểm tra đối tượng ở code, nhưng lúc ấy quyết định thực tế đã vượt ngoài phép đối chiếu role-permission thuần túy.

### 2.2. Khi nào RBAC đơn giản là phù hợp?

RBAC thường đủ làm **lớp cấp quyền nền** cho thao tác có phạm vi dễ định nghĩa, chẳng hạn ai được mở trang quản trị nội bộ hoặc ai được thao tác trong một ứng dụng không có phân quyền theo bản ghi. Ngay cả khi dùng RBAC, hệ thống vẫn phải thực hiện authentication, kiểm tra hiệu lực assignment, tenant và deny-by-default.

## 3. ABAC là gì?

**ABAC** (*Attribute-Based Access Control*) đánh giá policy dùng thuộc tính của nhiều thành phần trong **một yêu cầu cụ thể**:

| Nhóm thuộc tính | Ví dụ | Vai trò trong quyết định |
| --- | --- | --- |
| **Subject** | `id`, `tenantMembership`, `department`, `projectIds`, `clearance`, trạng thái tài khoản | Người gọi là ai và có quan hệ công việc nào? |
| **Action** | `document:read`, `document:update`, `invoice:approve`, mức rủi ro operation | Hành vi đang yêu cầu là gì? |
| **Resource** | `tenantId`, `ownerId`, `projectId`, `classification`, `status`, `locked` | Đối tượng nào bị tác động và có đặc tính gì? |
| **Environment/context** | Thời gian server, bằng chứng MFA, trạng thái phiên, nguồn truy cập đáng tin cậy | Điều kiện hiện tại có đáp ứng chính sách? |

Một policy ABAC mẫu cho thao tác sửa:

```text
ALLOW document:update IF
    subject.authenticated = true
    AND subject.active = true
    AND subject.memberOf(resource.tenantId) = true
    AND resource.projectId IN subject.editableProjectIds
    AND resource.status = "draft"
    AND resource.locked = false

OTHERWISE DENY
```

Trong ví dụ, cùng một user có thể **được sửa tài liệu của dự án A** nhưng **không được sửa tài liệu dự án B** dù không thay đổi role. Khi tài liệu chuyển sang trạng thái `published`, quyết định cũng đổi mà không cần tạo thêm role mới.

**ABAC không đồng nghĩa chỉ kiểm tra thuộc tính do client gửi.** `subject.editableProjectIds` phải được xác minh từ nguồn quản lý membership; `resource.tenantId`, `projectId`, `status` phải đến từ repository server; thời điểm hiện tại và MFA phải có nguồn đáng tin cậy. Nếu thuộc tính bắt buộc thiếu hoặc sai schema, không tự suy ra `true`.

### 3.1. Mô hình so sánh bằng cùng một yêu cầu

```mermaid
flowchart TD
    A[An yêu cầu sửa DOC-42] --> B{RBAC: có role editor và permission update?}
    B -->|Không| X[DENY]
    B -->|Có| C{ABAC: tenant, project, trạng thái và context hợp lệ?}
    C -->|Không| X
    C -->|Có| D[ALLOW]
```

Đây là mô hình **hybrid RBAC + ABAC**. Nếu dùng RBAC độc lập, sau bước kiểm tra permission có thể chưa đủ điều kiện an toàn để kết luận `ALLOW`. Nếu dùng ABAC độc lập, policy có thể quyết định qua thuộc tính công việc mà không cần bảng role-permission, nhưng vẫn phải kiểm soát rõ nguồn dữ liệu và ngữ nghĩa cho phép.

## 4. Bảng so sánh RBAC và ABAC

| Tiêu chí | RBAC | ABAC |
| --- | --- | --- |
| **Căn cứ chính** | Role assignment và permission gắn role | Policy điều kiện trên subject, action, resource, context |
| **Cấp quyền theo chức năng** | Rất thuận tiện: `viewer`, `editor`, `approver` | Có thể biểu diễn theo thuộc tính chức năng, nhưng phức tạp hơn nếu chỉ cần vài role |
| **Giới hạn từng bản ghi** | Cần ACL hoặc điều kiện bổ sung ngoài role nền | Biểu đạt trực tiếp qua `ownerId`, `projectId`, `classification`, tenant |
| **Giới hạn theo trạng thái và thời điểm** | Không phải thế mạnh của phép gán role-permission đơn thuần | Diễn đạt qua policy `status`, `locked`, MFA, thời gian |
| **Thêm ngoại lệ theo ngữ cảnh** | Dễ dẫn đến nhiều role hoặc kiểm tra rải rác trong code | Linh hoạt, không nhất thiết sinh role mới cho mỗi tổ hợp |
| **Quản trị ban đầu** | Dễ hình dung đối với tổ chức có nhóm nhiệm vụ rõ | Cần catalog thuộc tính, data ownership, policy và kiểm thử |
| **Giải thích quyết định** | Thường dễ truy vết qua `user → role → permission` | Cần chỉ ra điều kiện nào đạt/không đạt, nguồn và phiên bản thuộc tính |
| **Dữ liệu runtime** | Phụ thuộc role/membership và hiệu lực grant | Phụ thuộc thêm nhiều thuộc tính subject/resource/environment và độ tươi |
| **Rủi ro vận hành** | Role quá rộng, role explosion, privilege creep | Attribute poisoning, dữ liệu thiếu/stale, policy phức tạp hoặc mâu thuẫn |
| **Mở rộng cho tenant đa dạng** | Gắn role theo tenant; điều kiện đặc biệt có thể khó quản lý | Dễ mô tả chính sách khác nhau theo thuộc tính tenant/resource nếu thiết kế đúng |

**Không có mô hình nào tự động an toàn hơn trong mọi trường hợp.** RBAC triển khai đúng với ranh giới tài nguyên có thể an toàn; ABAC triển khai sai với thuộc tính do client tự khai có thể nguy hiểm hơn. Kết quả phụ thuộc vào **độ đúng của policy, nguồn dữ liệu và việc thực thi ở server**.

## 5. Ví dụ minh họa xuyên suốt: hai editor, hai dự án

Giả sử tenant `T1` có dự án `A` và `B`. An và Bình đều có role `editor` trong `T1`. An phụ trách dự án `A`; Bình phụ trách dự án `B`.

| Tài liệu | Tenant | Dự án | Owner | Trạng thái |
| --- | --- | --- | --- | --- |
| `DOC-A1` | `T1` | `A` | An | `draft` |
| `DOC-A2` | `T1` | `A` | Bình | `draft` |
| `DOC-B1` | `T1` | `B` | Bình | `draft` |
| `DOC-A3` | `T1` | `A` | An | `published` |
| `DOC-C1` | `T2` | `A` | An | `draft` |

Chính sách nghiệp vụ minh họa: role `editor` cho permission `document:update` trong tenant đang được cấp; nhưng thao tác sửa chỉ được phép khi user là **thành viên dự án có quyền sửa**, tài liệu ở trạng thái `draft`, chưa khóa, và không vượt tenant. Không bắt buộc phải là owner trong policy này, do hai thành viên dự án có thể cùng biên tập.

| Yêu cầu | Chỉ xét role `editor` trong `T1` | RBAC + ABAC đầy đủ | Lý do |
| --- | --- | --- | --- |
| An sửa `DOC-A1` | Quyền nền có | **ALLOW** | Đúng tenant, có quyền dự án A, draft |
| An sửa `DOC-A2` | Quyền nền có | **ALLOW** | Khác owner nhưng được phân công dự án A |
| An sửa `DOC-B1` | Quyền nền có | **DENY** | Không có quyền sửa dự án B |
| An sửa `DOC-A3` | Quyền nền có | **DENY** | Đã `published` |
| An sửa `DOC-C1` | Không có permission theo `T2` | **DENY** | Role ở `T1` không áp dụng `T2` |
| Bình sửa `DOC-B1` | Quyền nền có | **ALLOW** | Đúng dự án B, draft |

Ở đây, **owner** và **project membership** là hai quan hệ khác nhau. Không phải tài liệu nào của người khác cũng bị cấm sửa: chính sách ABAC quyết định ai được cộng tác trên tài liệu. Ngược lại, chỉ có `ownerId` khớp cũng không cho phép vượt tenant hoặc bỏ qua trạng thái `published`.

### 5.1. Trường hợp ABAC còn quan trọng hơn role

Giả sử hệ thống bổ sung trường `classification` (`standard`/`restricted`) và yêu cầu muốn export bản `restricted` phải có cấp độ bảo mật được xác minh. Tạo nhiều role như `editor_A_restricted_night_shift` cho mỗi điều kiện sẽ làm bùng nổ số role. Có thể giữ role chức năng và biểu đạt thuộc tính/ràng buộc trong policy, chẳng hạn:

```text
ALLOW document:export WHEN
    subject có permission document:export trong resource.tenantId
    AND subject được đọc resource
    AND subject.clearance >= resource.requiredClearance
    AND subject.mfaVerifiedRecently = true
    AND resource.exportAllowed = true
```

Các thuộc tính `clearance`, `requiredClearance` và bằng chứng MFA phải có **quy tắc so sánh, nguồn quản trị và thời gian hiệu lực rõ ràng**. Không tự giả định rằng `restricted` luôn chỉ cần so sánh chuỗi hoặc chỉ cần một MFA gần đây.

## 6. Kết hợp RBAC và ABAC theo cách không mở rộng quyền

Một cách phổ biến là dùng phép giao điều kiện:

```text
ALLOW = HasRolePermission
        AND SameTenant
        AND ObjectRelationshipSatisfied
        AND ResourceStateAllowed
        AND EnvironmentRequirementsSatisfied

Mọi điều kiện bắt buộc không đạt hoặc không thể xác minh -> DENY / chặn
```

**Cảnh báo về toán tử OR:** Biểu thức `hasRolePermission(...) OR abacCondition(...)` có thể khiến một nhánh bỏ qua ranh giới tenant hoặc chính sách cấm của nhánh kia. OR chỉ phù hợp khi mỗi nhánh cấp quyền được **chủ động định nghĩa**, tự đáp ứng đầy đủ các bất biến bảo mật bắt buộc; không dùng OR chỉ để tăng tỷ lệ cho phép.

Ví dụ sai:

```ts
// KHÔNG AN TOÀN: role editor là đủ để bỏ qua tenant và object policy.
return subject.roles.includes("editor") ||
  (subject.tenantId === document.tenantId && subject.id === document.ownerId);
```

Ví dụ tốt hơn cho trường hợp biên tập theo dự án:

```text
sameTenant AND hasRolePermission("document:update")
AND canEditProject(resource.projectId)
AND resource.status = draft AND NOT resource.locked
```

**Quy tắc `DENY` tường minh và thuật toán kết hợp policy** cần được thiết kế riêng nếu có nhiều bộ policy (deny-overrides, first-applicable, biểu thức conjunction...). Quyền từ role hoặc thuộc tính không được tự thắng một ràng buộc cấm bắt buộc như không vượt tenant.

## 7. Ví dụ TypeScript: cùng yêu cầu, hai phép đánh giá

Ví dụ sau đặt một **RBAC baseline** cạnh **hybrid RBAC + ABAC**. Mô hình tối giản dùng `viewer` và `editor` với permission theo tenant; hệ thống thật có thể có nhiều role, ACL, deny rule và nguồn dữ liệu khác.

```ts
type Action = "document:read" | "document:update";
type Role = "viewer" | "editor";

type Membership = Readonly<{
  tenantId: string;
  active: boolean;
  role: Role;
  editableProjectIds: readonly string[];
}>;

type Subject = Readonly<{
  id: string;
  active: boolean;
  memberships: readonly Membership[];
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  projectId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  status: "draft" | "published" | "archived";
  locked: boolean;
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

const rolePermissions: Readonly<Record<Role, readonly Action[]>> = {
  viewer: ["document:read"],
  editor: ["document:read", "document:update"],
};

function getMembership(subject: Subject, tenantId: string): Membership | null {
  return subject.memberships.find(m => m.active && m.tenantId === tenantId) ?? null;
}

// Chỉ xét role-permission nền. KHÔNG dùng hàm này làm điểm kiểm tra cuối
// cho API đọc/sửa tài liệu khi hệ thống cần project/object/tenant policy.
function hasRbacPermission(
  subject: Subject,
  action: Action,
  resource: Document,
): boolean {
  if (!subject.active) return false;
  const membership = getMembership(subject, resource.tenantId);
  return membership !== null &&
    (rolePermissions[membership.role]?.includes(action) ?? false);
}

function authorizeWithRbacAndAbac(
  subject: Subject | null,
  action: Action,
  resource: Document,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });

  if (!subject || !subject.active) return deny("INVALID_SUBJECT");
  const membership = getMembership(subject, resource.tenantId);
  if (!membership) return deny("NO_ACTIVE_TENANT_MEMBERSHIP");
  if (!hasRbacPermission(subject, action, resource)) {
    return deny("ACTION_NOT_GRANTED_IN_TENANT");
  }
  if (resource.status === "archived") return deny("DOCUMENT_ARCHIVED");

  // Chính sách đọc minh họa: tài liệu tenant được đọc bởi người có read;
  // tài liệu private chỉ người sở hữu có permission read mới được xem.
  if (action === "document:read") {
    if (resource.visibility !== "tenant" && resource.ownerId !== subject.id) {
      return deny("PRIVATE_OBJECT_ACCESS_DENIED");
    }
    return { effect: "ALLOW" };
  }

  // Quyền sửa dùng thuộc tính dự án thay vì chỉ role editor.
  if (action === "document:update") {
    if (!membership.editableProjectIds.includes(resource.projectId)) {
      return deny("PROJECT_ACCESS_DENIED");
    }
    if (resource.status !== "draft" || resource.locked) {
      return deny("DOCUMENT_NOT_EDITABLE");
    }
    return { effect: "ALLOW" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Giải thích:** `hasRbacPermission()` chỉ chứng minh user có quyền nền `document:update` **trong tenant của tài liệu**. `authorizeWithRbacAndAbac()` tiếp tục xét dự án và trạng thái khi sửa. Một user có role `editor` không thuộc dự án B sẽ bị từ chối sửa `DOC-B1` dù RBAC baseline trả `true`.

### 7.1. Thử các tình huống

```ts
const an: Subject = {
  id: "an", active: true,
  memberships: [{
    tenantId: "T1", active: true, role: "editor",
    editableProjectIds: ["A"],
  }],
};

const doc: Document = {
  id: "DOC-A1", tenantId: "T1", projectId: "A", ownerId: "an",
  visibility: "tenant", status: "draft", locked: false,
};

hasRbacPermission(an, "document:update", doc);
// true: role editor trong T1 chứa permission document:update.

authorizeWithRbacAndAbac(an, "document:update", doc);
// { effect: "ALLOW" }

authorizeWithRbacAndAbac(an, "document:update", { ...doc, projectId: "B" });
// { effect: "DENY", reason: "PROJECT_ACCESS_DENIED" }

authorizeWithRbacAndAbac(an, "document:update", { ...doc, status: "published" });
// { effect: "DENY", reason: "DOCUMENT_NOT_EDITABLE" }

authorizeWithRbacAndAbac(an, "document:update", { ...doc, tenantId: "T2" });
// { effect: "DENY", reason: "NO_ACTIVE_TENANT_MEMBERSHIP" }
```

**Giả định bảo mật:** `Subject` và `Document` phải được tạo từ các nguồn **server đã xác minh**, không từ dữ liệu người gọi có thể tự sửa. Trong triển khai thật, nếu ứng dụng cho user **nhiều role** trong cùng tenant thì phải định nghĩa cách kết hợp các role hợp lệ, chứ không tùy ý lấy role đầu tiên. Mô hình này chỉ minh họa phép so sánh RBAC/ABAC, không có nghĩa mọi ứng dụng nên cho mọi editor trong cùng dự án sửa bất kỳ tài liệu nào; nếu cần ràng buộc owner/ACL/classification, phải bổ sung vào policy.

### 7.2. Tại sao phải validate thuộc tính ở runtime?

TypeScript type chỉ hỗ trợ kiểm tra trong quá trình phát triển. Dữ liệu từ JSON, database, cache hoặc message queue có thể sai schema trong runtime. Nếu `editableProjectIds` bị thiếu, không được coi đó là “tất cả dự án”; nếu `resource.tenantId` rỗng, không được bỏ qua tenant check.

```ts
// KHÔNG AN TOÀN: nếu resource.tenantId thiếu, bỏ qua kiểm tra tenant.
if (!resource.tenantId || membership.tenantId === resource.tenantId) {
  return { effect: "ALLOW" };
}

// An toàn hơn: không cấp quyền khi thuộc tính bắt buộc không hợp lệ.
if (typeof resource.tenantId !== "string" || !resource.tenantId) {
  return { effect: "DENY", reason: "INVALID_RESOURCE_TENANT" };
}
```

Đối với dịch vụ policy hỗ trợ `INDETERMINATE`, việc không đọc được dữ liệu hoặc không xác minh được schema có thể trả **INDETERMINATE**, nhưng **PEP phải chặn** chứ không chuyển thành `PERMIT`.

## 8. PEP, PDP, PAP, PIP trong RBAC và ABAC

Trong cả hai mô hình, server cần một **Policy Enforcement Point (PEP)** chặn và thực thi quyết định. **Policy Decision Point (PDP)** là nơi đánh giá policy; **Policy Administration Point (PAP)** quản lý policy/version; **Policy Information Point (PIP)** cung cấp thuộc tính tin cậy.

| Thành phần | Trong RBAC | Trong ABAC/hybrid |
| --- | --- | --- |
| **PEP** | Chặn API khi không có permission phù hợp | Chặn API trừ khi mọi điều kiện RBAC+ABAC bắt buộc đạt |
| **PDP** | Giải role assignment và permission | Đánh giá rule theo subject/action/resource/environment |
| **PAP** | Quản lý role–permission mapping, quy tắc gán role | Quản lý các biểu thức điều kiện, scope, phiên bản và thuật toán kết hợp |
| **PIP** | Cung cấp role/membership còn hiệu lực | Cung cấp thêm owner, project, classification, trạng thái, MFA, thời gian |

```mermaid
flowchart TD
    A[API request] --> B[Authentication: xác minh principal]
    B --> C[PEP: xác định action và resource]
    C --> D[PIP: membership, resource attributes, context]
    D --> E[PDP: RBAC + ABAC policy]
    F[PAP: policy và version đã phát hành] --> E
    E --> G{PERMIT hợp lệ?}
    G -->|Không hoặc lỗi| H[PEP chặn, audit]
    G -->|Có| I[PEP thực thi theo phạm vi và nghĩa vụ]
```

Một PIP hoặc PDP lỗi có thể khiến ABAC không đánh giá được; **không được cho phép chỉ vì không lấy được `ownerId` hay `projectId`**. Với RBAC cũng tương tự: nếu không truy vấn được role/membership đang hiệu lực, không tự giả định có role `viewer` hoặc `admin`.

### 8.1. API server phải kiểm tra thực tế, không chỉ ẩn nút UI

```ts
// Pseudocode: middleware, repository và audit do ứng dụng định nghĩa.
app.patch("/tenants/:tenantId/documents/:id", requireAuthentication,
  async (req, res) => {
    const principal = await identity.loadVerifiedSubject(req.auth.userId);
    const resource = await documents.findWithinTenant(
      req.params.tenantId, req.params.id,
    );
    if (!resource) return res.sendStatus(404);

    const decision = authorizeWithRbacAndAbac(
      principal, "document:update", resource,
    );
    await auditDecision(req.auth.userId, resource.id, decision);
    if (decision.effect !== "ALLOW") return res.sendStatus(403);

    // Chỉ sửa trường được phép, kiểm tra trạng thái tại thời điểm commit.
    return documents.updateDraftConditionally(resource, req.body, res);
  });
```

Đây là **mã giả tích hợp**, không phải một service chạy độc lập. Dù API có endpoint `PATCH`, user không được tự sửa `tenantId`, `projectId`, `ownerId` hoặc trạng thái phê duyệt nếu các thuộc tính đó cần quy trình riêng. `updateDraftConditionally()` phải có allowlist field và kiểm tra đồng thời để ngăn **mass assignment** và **time-of-check to time-of-use (TOCTOU)**. Các API list/search/bulk, tải file, GraphQL, worker cũng cần cùng ranh giới kiểm tra.

## 9. Ưu điểm, hạn chế và rủi ro khi dùng ABAC

### 9.1. Vì sao ABAC giúp tránh role explosion?

Nếu tổ chức có 12 phòng ban, 5 mức dữ liệu và 3 môi trường, tạo role riêng cho từng tổ hợp có thể tạo ra nhiều role khó hiểu. Thay vì `editor_sales_restricted`, `editor_hr_standard`, `editor_finance_internal`, có thể dùng role `editor` và policy dựa trên `subject.department`, `resource.department`, `subject.clearance`, `resource.classification`.

**Nhưng không nên lạm dụng ABAC:** mỗi điều kiện bổ sung làm tăng yêu cầu thu thập/duy trì dữ liệu và khả năng xuất hiện lỗi. Với ứng dụng nhỏ có vài chức năng cố định, RBAC đơn giản cùng vài kiểm tra object-level có thể dễ vận hành hơn.

### 9.2. Attribute poisoning: khi nguồn thuộc tính không đáng tin cậy

Một lỗ hổng điển hình là dùng `req.body.department`, `X-Tenant-Id` hoặc `role` từ header client làm căn cứ **cho phép**. Kẻ tấn công có thể tự đổi thuộc tính để qua policy.

| Thuộc tính | Nguồn nên tin | Không nên tin như bằng chứng quyền |
| --- | --- | --- |
| `subject.id` | Principal đã được authentication xác thực | `userId` tự khai trong body |
| `membership`, `role`, `projectIds` | IAM/directory, bảng membership/grant có kiểm soát | Header `X-Role`, `X-Project-Ids` của client |
| `resource.tenantId`, `ownerId`, `classification` | Database/repository server | `tenantId`, `ownerId` trong payload sửa tài liệu |
| Thời gian, MFA | Đồng hồ server, bằng chứng phiên/IdP đã kiểm chứng | `mfaFresh=true` từ client |
| Chính sách có hiệu lực | PAP/policy registry được quản trị và version hóa | Cấu hình do người dùng gửi kèm request |

Hệ thống phải phân biệt **dữ liệu client yêu cầu** (ví dụ ID dự án mục tiêu) với **dữ liệu server xác minh** (user thực sự được tham gia dự án hay không).

### 9.3. Dữ liệu stale và chi phí đánh giá

ABAC có thể cần nhiều thuộc tính hơn RBAC thuần, nên phải cân nhắc hiệu năng và độ mới: membership dự án bị thu hồi, classification thay đổi, tài liệu được khóa, MFA hết hạn. Nếu cache một quyết định `PERMIT`, key/TTL/invalidation phải xét subject, action, resource, tenant, policy version và các thuộc tính ảnh hưởng. Một `PERMIT` dựa trên phiên bản cũ không được mặc nhiên dùng sau thay đổi bảo mật.

Với thao tác ghi, kết quả đánh giá tại thời điểm `t1` có thể không còn đúng khi cập nhật DB tại `t2`. Transaction, optimistic concurrency, conditional update hoặc kiểm tra lại tại thời điểm commit giúp ngăn race condition. Không chỉ tối ưu bằng cách bỏ kiểm tra ở batch/background job.

### 9.4. Rule mâu thuẫn và khả năng giải thích

ABAC thường có nhiều rule: policy cho nhóm dự án, policy cấm export dữ liệu `restricted`, policy tenant, policy MFA. Cần định nghĩa rõ **thuật toán kết hợp**; không để một `PERMIT` từ rule dự án vượt một `DENY` bắt buộc từ policy bảo vệ dữ liệu.

Audit nên nêu lý do `PROJECT_ACCESS_DENIED`, `TENANT_MISMATCH`, `MFA_REQUIRED`, `RESOURCE_LOCKED` và policy version, thay vì chỉ log `denied=true`. Tuy nhiên, không nên trả toàn bộ lý do nội bộ cho client nếu nó có thể tiết lộ tài nguyên private hoặc cấu trúc policy.

## 10. Chọn RBAC, ABAC hay kết hợp?

| Bối cảnh | Thiết kế thường phù hợp | Lý do |
| --- | --- | --- |
| Hệ thống vài nhóm công việc, action cố định | **RBAC nền** và kiểm tra đối tượng cần thiết | Dễ cấp role, ít policy động |
| Nhiều dự án, người cùng role nhưng phạm vi dữ liệu khác nhau | **Hybrid RBAC + ABAC/ACL** | Role cấp quyền hành động, thuộc tính giới hạn dự án/đối tượng |
| Dữ liệu phân loại nhạy cảm, MFA, thời điểm, trạng thái workflow | **Hybrid hoặc ABAC mạnh** | Quyết định phụ thuộc ngữ cảnh, không thể chỉ xét role |
| Một số rule hoàn toàn dựa trên quan hệ thuộc tính | **ABAC** | Không cần sinh role cho mọi tổ hợp tài nguyên/ngữ cảnh |
| Multi-tenant với role theo khách hàng | **RBAC theo tenant + kiểm tra tenant/resource** | Không áp role tenant này sang tenant khác |
| Hệ thống có ACL chia sẻ tài liệu theo từng user | **RBAC/ABAC + ACL hoặc ReBAC phù hợp** | Quan hệ chia sẻ cụ thể không nhất thiết biến thành role mới |

**ReBAC** (*Relationship-Based Access Control*) mô tả quyền thông qua quan hệ giữa subject và resource (ví dụ member–project–document). Nó có thể bổ sung cho cả RBAC và ABAC. Không cần đưa mọi vấn đề quan hệ đối tượng vào role; quan trọng là mô hình có ngữ nghĩa rõ và có thể kiểm tra nhất quán ở server.

### 10.1. Lộ trình chuyển từ RBAC đơn giản sang hybrid

1. **Liệt kê action và role đang cấp:** `document:read`, `document:update`, `document:export`, `role:assign`, ...; tìm role quá rộng.
2. **Xác định điều kiện ngoài role:** tenant, owner, project membership, classification, trạng thái, MFA, thời hạn.
3. **Chọn nguồn dữ liệu có thẩm quyền:** PIP/repository nào trả các thuộc tính, ai được thay đổi chúng, độ mới cần đạt.
4. **Viết policy và deny-by-default:** role permission là điều kiện nền; điều kiện object/tenant là rào bảo mật bắt buộc.
5. **So sánh quyết định cũ/mới:** trong môi trường test hoặc shadow evaluation có kiểm soát; rà soát mọi thay đổi `ALLOW → DENY` và đặc biệt `DENY → ALLOW`.
6. **Phát hành có version và cập nhật PEP/PDP:** kiểm soát phân phối policy, cache và sự thay đổi quyền đang hiệu lực.
7. **Kiểm thử, audit và rà soát định kỳ:** test case tích cực/tiêu cực, lỗi thuộc tính, truy cập chéo tenant, thu hồi, TOCTOU, bulk và job nền.

**Tránh “nâng cấp” bằng cách chỉ thêm `if (resource.projectId)` trước khi dùng role cũ.** Điều kiện sai hoặc thiếu dữ liệu có thể làm lỗ hổng nghiêm trọng hơn. Mọi nhánh phải có semantics rõ ràng, kiểm chứng giá trị ở runtime và xác định hành động khi không đủ dữ liệu.

## 11. Ma trận kiểm thử RBAC so với ABAC

| Ca kiểm thử | Role/permission | Thuộc tính/ngữ cảnh | Kết quả hybrid |
| --- | --- | --- | --- |
| Editor dự án A sửa bản nháp A | Có `document:update` | Đúng tenant, thuộc dự án, draft | **ALLOW** |
| Editor dự án A sửa bản nháp B | Có `document:update` | Không có quyền dự án B | **DENY** |
| Editor dự án A sửa bản đã published | Có `document:update` | `status=published` | **DENY** |
| Viewer trong tenant sửa tài liệu mình sở hữu | Không có `document:update` | Owner trùng user | **DENY** |
| Editor của T1 sửa tài liệu T2 | Role chỉ thuộc T1 | `resource.tenantId=T2` | **DENY** |
| Editor inactive | Role từng được cấp | `subject.active=false` | **DENY** |
| User bị gỡ khỏi dự án | Role editor còn đó | Membership dự án không còn | **DENY** |
| User thiếu role editor nhưng nằm trong dự án A | Không có permission update | Dự án đúng | **DENY** theo hybrid đã định nghĩa |
| Tài liệu private của người khác | Có permission read | Owner khác, visibility private | **DENY** |
| Editor sửa dự án A đang khóa | Có permission update | `locked=true` | **DENY** |
| PIP không tải được projectIds | Có permission update | Không biết quyền dự án | **Không thực thi** (fail closed) |
| Thiếu `resource.tenantId` | Có role editor | Thuộc tính bắt buộc sai schema | **Không thực thi** |
| Header giả mạo role editor | Viewer thật | Header client khai `editor` | **DENY** |
| Body giả mạo ownerId | Có role nhưng không có quyền đối tượng | Client thay `ownerId` | **DENY** |
| Cập nhật role/attribute | Token/cache còn dữ liệu cũ | Quyền bị thu hồi | Không dùng permit stale trái chính sách |
| Export tài liệu restricted | Có permission export | Chính sách classification cấm | **DENY** |
| MFA quá cũ | Có permission export | Bằng chứng MFA không đạt ngưỡng | **DENY** |
| Action mới chưa cấp | Role cũ không chứa action | Resource hợp lệ | **DENY** theo mặc định |
| API bỏ PEP | Role và attribute policy đều đúng | Endpoint gọi thẳng repository | Integration test phải phát hiện bypass |
| Bulk operation trộn tenant | Có role tại T1 | Có tài liệu của T2 trong danh sách | Không trả/sửa dữ liệu trái quyền |
| TOCTOU | Có permit khi bản nháp chưa khóa | DB khóa tài liệu trước commit | Conditional update/transaction chặn ghi |

**Unit test** kiểm tra role-permission mapping, rule thuộc tính và kết hợp policy. **Integration test** phải kiểm tra endpoint thật, authentication, PIP/database, cache, GraphQL, background worker và hệ quả đọc/ghi. Đừng chỉ assert rằng API trả `403`; hãy chứng minh dữ liệu trái quyền **không bị trả ra hoặc cập nhật**.

### Bài tập tình huống

Lan và Bình đều là `editor` trong tenant `T1`. Lan có quyền sửa dự án `A`; Bình có quyền sửa dự án `B`. `DOC-1` thuộc `A`, đang là `draft`; `DOC-2` thuộc `B`, cũng là `draft`; `DOC-3` thuộc `A` nhưng đã `published`. Lan còn có role `viewer` ở `T2`.

**Câu hỏi:** Nếu chỉ kiểm tra role `editor` trong `T1`, Lan có thể bị cấp thừa quyền ở đâu? Với hybrid RBAC + ABAC, Lan có được sửa `DOC-1`, `DOC-2`, `DOC-3` và tài liệu ở `T2` không? Nếu dịch vụ PIP không tải được danh sách dự án của Lan thì phải xử lý ra sao?

**Đáp án:** Kiểm tra role đơn thuần có nguy cơ cho Lan sửa cả `DOC-2` và `DOC-3`, dù không thuộc dự án B hoặc tài liệu đã published. Với hybrid: `DOC-1` **ALLOW** nếu các điều kiện khác đạt; `DOC-2` **DENY** vì không có quyền dự án B; `DOC-3` **DENY** vì sai trạng thái; tài liệu ở `T2` **DENY** đối với update vì role của Lan tại đó chỉ là `viewer`. Nếu PIP lỗi, server **không được suy ra Lan có quyền tất cả dự án**; PDP có thể trả `INDETERMINATE` và PEP phải chặn.

## 12. Ghi nhớ

- **RBAC** dựa trên role và permission gắn với role; **ABAC** dựa trên thuộc tính của **subject, action, resource, environment/context** để đánh giá policy.
- **RBAC phù hợp cấp quyền nền theo nhiệm vụ**; **ABAC phù hợp giới hạn theo tenant, dự án, owner, classification, trạng thái và MFA**. Hai mô hình thường được kết hợp.
- **Role có permission là điều kiện cần nhưng không luôn đủ**: mọi ranh giới object-level, tenant và deny rule bắt buộc vẫn phải được thực thi trên server.
- **ABAC không tự an toàn hơn RBAC** nếu thuộc tính thiếu, cũ hoặc do client giả mạo. Nguồn thuộc tính, policy version, cache và cách xử lý lỗi quyết định độ tin cậy.
- **Hybrid nên diễn đạt điều kiện bắt buộc rõ ràng**, tránh phép OR làm role vượt policy đối tượng hoặc tenant; khi không có quyết định hợp lệ thì **deny by default/fail closed**.
- **Quản trị và kiểm thử cả policy lẫn hành vi API thật** để phát hiện vượt quyền, IDOR/BOLA, truy cập xuyên tenant, mass assignment, TOCTOU và tác vụ hàng loạt bỏ qua kiểm tra.
