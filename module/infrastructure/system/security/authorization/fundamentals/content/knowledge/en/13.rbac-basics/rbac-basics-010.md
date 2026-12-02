# Role explosion — Bùng nổ vai trò trong RBAC

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích hiện tượng **role explosion** (bùng nổ vai trò), phân biệt nó với việc hệ thống có nhiều người dùng, nhiều permission hoặc nhiều **role assignment** hợp lệ.
2. Nhận diện những thiết kế RBAC tạo ra tổ hợp vai trò theo phòng ban, cấp bậc, tenant, vùng, trạng thái và tài nguyên cụ thể.
3. Tái cấu trúc mô hình theo **role → permission**, **user → role trong một phạm vi**, kết hợp ABAC/ReBAC khi quyền phụ thuộc thuộc tính hoặc quan hệ đối tượng.
4. Giữ nguyên các ranh giới **least privilege, tenant isolation, ownership, separation of duties** và nguyên tắc **deny by default** khi giảm số lượng role.
5. Viết policy và điểm thực thi tại server, thiết kế kiểm thử hồi quy, audit và kế hoạch chuyển đổi an toàn khỏi hệ thống vai trò phình to.

## 1. Ôn lại RBAC: role đại diện cho điều gì?

**Role-Based Access Control (RBAC)** là mô hình phân quyền bằng cách gán **permission** cho **role**, sau đó gán role cho chủ thể. Khi chủ thể yêu cầu một action, hệ thống kiểm tra liệu các role hợp lệ của chủ thể có permission cần thiết hay không.

~~~mermaid
flowchart LR
    U["User / subject"] -->|được gán trong phạm vi| R["Role"]
    R -->|chứa permission| P["Permission"]
    P -->|mô tả| A["Action trên resource type"]
    U -->|request| Q["Subject + action + resource + context"]
    Q --> D["Policy decision + enforcement"]
    R --> D
    A --> D
~~~

Ví dụ trong ứng dụng quản lý chứng từ:

| Role | Một số permission | Ý nghĩa |
| --- | --- | --- |
| `viewer` | `document.read` | Được yêu cầu đọc chứng từ trong phạm vi được phép |
| `editor` | `document.read`, `document.update` | Được yêu cầu đọc/sửa chứng từ theo policy |
| `approver` | `document.read`, `document.approve` | Được yêu cầu phê duyệt chứng từ theo quy trình |
| `tenant_admin` | `membership.view`, `membership.manage` | Quản trị thành viên trong đúng tenant |

**Permission ở bảng này không tự động cho phép tác động lên mọi đối tượng.** Role `editor` của tenant `T-A` không được dùng để sửa tài liệu của `T-B`; nếu policy yêu cầu editor chỉ sửa tài liệu do mình sở hữu, quyền ở cấp role vẫn chưa đủ.

Hãy phân biệt:

- **Authentication:** xác nhận ai đang gọi API.
- **Authorization:** quyết định người gọi có được thực hiện action trên resource trong context này không.
- **Role definition:** tên vai trò và tập permission mà nó đại diện.
- **Role assignment:** quan hệ gán role cho subject, thường có **tenant hoặc scope** và trạng thái hiệu lực.
- **Policy enforcement:** chặn hoặc cho thực thi quyết định tại server, không chỉ ẩn nút UI.

Khi role và scope được thiết kế hợp lý, cùng một role `editor` có thể được gán cho hàng nghìn người tại các tenant khác nhau mà **không cần tạo hàng nghìn tên role**.

## 2. Role explosion là gì?

**Role explosion** xảy ra khi số lượng vai trò phát triển quá lớn, chủ yếu do dùng các role riêng biệt để biểu diễn mọi tổ hợp thuộc tính, phạm vi, ngoại lệ và quan hệ đối tượng. Kết quả là mô hình khó hiểu, khó cấp/thu hồi quyền, khó kiểm toán và dễ cấp thừa quyền.

Ví dụ một công ty tạo các role:

~~~text
finance_viewer_north
finance_viewer_south
finance_editor_north
finance_editor_south
finance_editor_north_tenantA
finance_editor_north_tenantB
finance_approver_north_limit10m
finance_approver_north_limit20m
finance_approver_north_project123
... và hàng trăm biến thể khác
~~~

Những tên này đã trộn nhiều chiều độc lập:

| Chiều | Ví dụ | Thường nên đặt ở đâu? |
| --- | --- | --- |
| **Chức năng** | viewer, editor, approver | Role/permission |
| **Tenant** | `T-A`, `T-B` | Phạm vi của assignment và resource |
| **Khu vực** | North, South | Thuộc tính/điều kiện ABAC khi thích hợp |
| **Hạn mức** | 10 triệu, 20 triệu | Thuộc tính hạn mức từ nguồn tin cậy |
| **Project** | `P-123`, `P-456` | Quan hệ project hoặc scope đối tượng |
| **Trạng thái dữ liệu** | draft, pending, approved | Thuộc tính resource trong policy |
| **Ngoại lệ tạm thời** | Quyền dùng trong 2 giờ | Grant có thời hạn, phê duyệt và audit |

### Quy mô tăng theo tích Descartes

Giả sử hệ thống mã hóa tất cả tổ hợp **4 phòng ban × 3 cấp quyền × 5 vùng × 2 môi trường** thành role riêng:

\[
N_{roles} = 4 \times 3 \times 5 \times 2 = 120
\]

Nếu lại tạo một role cho từng tenant hoặc từng project, số lượng có thể tiếp tục nhân lên. Con số 120 chỉ minh họa **trường hợp mỗi tổ hợp cần một role riêng**; số role thực tế phụ thuộc tổ hợp nào được sử dụng và cách hệ thống định nghĩa scope.

Điều nguy hiểm không chỉ là chi phí lưu 120 bản ghi. Mỗi role còn phải được đặt tên, gán permission, review, kiểm thử, cấp phát, thu hồi, giải thích cho đội hỗ trợ và đồng bộ với hệ thống danh tính. Khi một permission đổi, người quản trị phải xác định nó ảnh hưởng đến bao nhiêu biến thể.

**Nhiều role không tự động là lỗi bảo mật.** Một tổ chức lớn có thể có rất nhiều chức năng nghiệp vụ thực sự khác nhau. Role explosion là vấn đề khi nhiều vai trò **trùng nghĩa, chỉ khác thuộc tính/phạm vi hoặc tạo ra ngoại lệ khó kiểm soát**.

## 3. Những nguyên nhân thường dẫn đến role explosion

### 3.1. Nhúng tenant hoặc tên khách hàng vào tên role

~~~text
Sai về khả năng mở rộng:
  editor_tenantA
  editor_tenantB
  editor_tenantC

Tốt hơn:
  Role definition: editor
  Assignment:
    (Minh, tenant A, editor)
    (Lan, tenant B, editor)
~~~

Ở cách thứ hai, permission của `editor` được định nghĩa một lần. Membership/assignment quyết định editor **ở tenant nào**. Với hệ thống cho phép tenant tùy biến role, có thể có role definition **theo tenant** và các quyền khác nhau; tuy nhiên vẫn không cần tạo role theo mọi người dùng hoặc mọi đối tượng.

### 3.2. Biến trạng thái hoặc ngữ cảnh thành tên role

Ví dụ `editor_draft`, `editor_approved`, `approver_under_10m`, `approver_over_10m`. Trạng thái tài liệu có thể đổi từ draft sang approved mà role của user không đổi. Hạn mức cũng có thể thay đổi theo chính sách hoặc quyết định ủy quyền.

**ABAC (Attribute-Based Access Control)** phù hợp hơn cho điều kiện động:

~~~text
PERMIT invoice.approve
  IF subject có role approver trong tenant của invoice
  AND invoice.status == pending
  AND invoice.amount <= subject.approvalLimit
  AND invoice.createdBy != subject.id
~~~

Role biểu diễn chức năng duyệt; trạng thái, hạn mức và nguyên tắc không tự duyệt là **điều kiện policy**.

### 3.3. Một role cho mỗi resource hoặc mỗi lần chia sẻ

Nếu tạo `project123_editor`, `project124_editor` rồi `document42_editor`, số role tăng theo số đối tượng. Mô hình này khó thu hồi quyền khi resource bị xóa/chuyển tenant.

Thường có thể dùng **ReBAC (Relationship-Based Access Control)** hoặc quyền cấp đối tượng:

~~~text
role: editor
relationship: user Minh is project_editor of project P-123
policy: editor được sửa document nếu document thuộc P-123
        và quan hệ project_editor còn hiệu lực
~~~

Không phải mọi quyền per-object đều cần ReBAC chuyên dụng. Hệ thống nhỏ có thể dùng ACL/bảng grant theo resource. Mấu chốt là **lưu quan hệ ở dữ liệu cấp đối tượng**, thay vì tạo một role definition toàn hệ thống cho mỗi resource.

### 3.4. Tạo role riêng cho từng ngoại lệ

Các tên như `editor_except_delete`, `editor_except_export`, `editor_temp_2026` xuất hiện khi đội vận hành sửa mô hình role để đáp ứng yêu cầu riêng lẻ.

Giải pháp có thể là:

- Tách permission theo action rõ ràng: `document.update` không đồng nghĩa `document.delete`.
- Dùng assignment/grant có **scope, người phê duyệt, thời hạn, lý do và cơ chế thu hồi**.
- Tạo role mới chỉ khi có **một chức năng ổn định, đủ phổ biến và có owner quản trị**, không vì mỗi yêu cầu cá biệt.

Không nên cố giải quyết mọi ngoại lệ bằng thuộc tính tùy ý do client cung cấp; dữ liệu ngoại lệ vẫn phải có nguồn có thẩm quyền và được kiểm toán.

### 3.5. Dùng “super role” để né sự phức tạp

Khi role quá nhiều, có người đề nghị gán `superadmin` hoặc `all_access` cho toàn bộ nhân viên hỗ trợ để khỏi tìm quyền tương ứng. Điều này làm đơn giản hóa danh sách nhưng **không giải quyết gốc rễ**: nó mở rộng đặc quyền quá mức và vi phạm *least privilege*.

Nếu cần quyền khẩn cấp (*break-glass*), hãy định nghĩa một policy riêng có giới hạn tenant/action/thời gian, xác thực bổ sung, phê duyệt và audit.

## 4. Nhận diện role explosion bằng dữ liệu

Không có một ngưỡng toàn ngành, chẳng hạn “trên 50 role là sai”. Cần nhìn vào **ý nghĩa và khả năng quản trị** của role.

| Dấu hiệu | Câu hỏi chẩn đoán |
| --- | --- |
| Role có tên rất dài chứa tenant, vùng, hạn mức, project | Có thuộc tính nào đang bị nhúng vào role thay vì policy/scope không? |
| Nhiều role có cùng tập permission | Chúng có khác ngữ nghĩa nghiệp vụ, hay chỉ khác tên/scope? |
| Tạo role mỗi lần onboarding khách hàng | Vì sao role definition phải lặp cho tenant mới? |
| User có hàng chục role gần giống nhau | User thực sự có nhiều nhiệm vụ hay assignment bị phân mảnh? |
| Không biết role nào còn được sử dụng | Có owner, usage log và quy trình deprecate không? |
| Rule cấp quyền phụ thuộc rất nhiều trường hợp ngoại lệ | Mô hình đang thiếu thuộc tính hoặc quan hệ đối tượng nào? |
| Quyền khó thu hồi khi resource đổi owner hoặc project | Phạm vi role có được liên kết với resource hiện tại không? |
| Team hỗ trợ dùng role “quản trị tất cả” | Có dấu hiệu role sprawl khiến hệ thống phải cấp quá quyền không? |

### Chỉ số có thể theo dõi

1. **Số role definition:** theo sản phẩm/tenant, xu hướng tăng hàng tháng.
2. **Số role khác tên nhưng cùng permission set:** gợi ý trùng lặp, cần review ngữ nghĩa trước khi gộp.
3. **Số role được tạo mỗi khi thêm tenant/project:** phát hiện role-per-resource.
4. **Số role có 0 assignment và không còn policy tham chiếu:** ứng viên deprecate, không xóa mù quáng.
5. **Số assignment mỗi user và mật độ permission hiệu lực:** giúp nhận diện tích lũy đặc quyền.
6. **Số ngoại lệ có thời hạn nhưng chưa thu hồi:** phản ánh nợ quản trị.
7. **Độ khó review:** thời gian phê duyệt yêu cầu cấp quyền, số lần cấp nhầm hoặc phải sửa lại.

**Đừng tối ưu chỉ để giảm số lượng role.** Hai role có cùng permission hiện tại vẫn có thể khác trách nhiệm tuân thủ, owner hoặc kế hoạch thay đổi trong tương lai. Hãy dựa vào đặc tả nghiệp vụ và kiểm thử, không chỉ đếm bản ghi.

## 5. Phân chia lại trách nhiệm giữa RBAC, ABAC, ReBAC và tenant scope

Cách tiếp cận thường hiệu quả là giữ **RBAC** cho những chức năng ổn định, dùng **ABAC** cho điều kiện động, và **ReBAC/ACL** cho quan hệ với tài nguyên cụ thể.

| Câu hỏi | Mô hình phù hợp | Ví dụ |
| --- | --- | --- |
| Người dùng có quyền yêu cầu loại thao tác nào? | RBAC | `editor` có `document.update` |
| Người dùng thuộc doanh nghiệp nào? | Tenant-scoped membership/role assignment | Minh là editor ở `T-A` |
| Trạng thái hiện tại cho phép thao tác chưa? | ABAC | Document phải `draft` |
| Mức tiền có trong hạn mức? | ABAC với dữ liệu đáng tin | Amount không vượt approval limit |
| Người dùng sở hữu đối tượng này không? | Object attribute hoặc ReBAC | `document.ownerId == subject.id` |
| Có được sửa tài liệu trong project này? | ReBAC/ACL hoặc scoped grant | Quan hệ `project_editor` tại `P-7` |
| Có cấm tự phê duyệt không? | Constraint/policy nghiệp vụ | `expense.createdBy != subject.id` |

**Mô hình lai không có nghĩa “RBAC hoặc ABAC, thỏa một là được”.** Thường các điều kiện phải cùng đúng:

~~~text
canUpdateDocument =
    authenticated(subject)
AND activeMembership(subject, resource.tenantId)
AND roleGrants(subject, resource.tenantId, "document.update")
AND (resource.ownerId == subject.id OR activeProjectEditGrant(...))
AND resource.status == "draft"
AND context.stepUpSatisfied IF resource.classification == "restricted"
~~~

Tập điều kiện trên là một **explicit allow**. Nếu thiếu membership, owner/grant không xác minh được hoặc PDP lỗi thì không cấp Permit. Điều kiện quyền của user, quan hệ object và tenant phải được kiểm tra ở **server**.

### Minh họa trước và sau tái thiết kế

~~~mermaid
flowchart TD
    A["Trước: Role theo mọi tổ hợp"] --> A1["finance_editor_T-A_north_project7"]
    A --> A2["finance_editor_T-A_south_project8"]
    A --> A3["finance_editor_T-B_north_project5"]
    B["Sau: Chính sách ghép các chiều"] --> C["Role: finance_editor"]
    B --> D["Assignment: user + tenant"]
    B --> E["Relationship: user + project"]
    B --> F["ABAC: region, state, limits"]
    C --> G["PDP xét đồng thời tất cả điều kiện"]
    D --> G
    E --> G
    F --> G
~~~

Mô hình sau có thể cần **nhiều dòng assignment hoặc relationship** hơn trước; đó không nhất thiết là vấn đề. Những dòng dữ liệu này biểu diễn quan hệ thực, có vòng đời cụ thể. Điều cần tránh là **sinh thêm role definition vì mỗi biến thể dữ liệu**.

## 6. Role hierarchy: hữu ích nhưng không phải thuốc chữa mọi trường hợp

**Role hierarchy** cho phép một role kế thừa permission của role khác, ví dụ `editor` có các permission đọc của `viewer`. Nó giảm lặp permission khi quan hệ quyền thực sự là bao hàm ổn định.

~~~text
viewer:
  - document.read

editor extends viewer:
  - document.update

approver:
  - document.read
  - document.approve
~~~

Tuy nhiên, `approver` không nhất thiết kế thừa `editor`, vì **được phê duyệt không có nghĩa được sửa nội dung**, đặc biệt nếu nghiệp vụ cần tách nhiệm vụ.

Các rủi ro cần kiểm soát:

- **Kế thừa ngoài ý muốn:** permission mới thêm vào role cha có thể mở quyền cho mọi role con.
- **Chu trình kế thừa:** role A → B → A nếu engine không chặn có thể gây lỗi suy diễn.
- **Hierarchy xuyên tenant:** không được dùng role admin của `T-A` để kế thừa quyền của `T-B`.
- **Tập role phình rộng:** nhiều lớp kế thừa khiến reviewer khó biết quyền hiệu lực của user.
- **Separation of duties:** role kế thừa không được phá vỡ ràng buộc “người tạo không tự duyệt”.

Nếu chức năng thay đổi theo trạng thái/region/owner, **hierarchy đơn thuần không đủ**; cần điều kiện ABAC/ReBAC.

### Separation of duties (SoD)

Hai loại ràng buộc thường gặp:

- **Static SoD:** một người không được đồng thời giữ những role xung đột trong cùng phạm vi, ví dụ `payroll_preparer` và `payroll_auditor` nếu quy định tách người thực hiện và kiểm tra.
- **Dynamic SoD:** một người có thể có các role phù hợp nhưng không được tự duyệt giao dịch mình tạo, xét bằng `resource.createdBy != actor.id` tại thời điểm yêu cầu.

Không nên tạo các role như `approver_not_creator_doc123` cho từng tài liệu để xử lý dynamic SoD. Policy kiểm tra điều kiện theo **resource hiện tại** sẽ rõ hơn và dễ audit hơn.

## 7. Mô hình dữ liệu giữ role ổn định và gán đúng tenant

Ví dụ một thiết kế database đơn giản:

~~~sql
-- Định nghĩa role dùng chung. Role có thể được cấu hình theo
-- tenant nếu sản phẩm hỗ trợ custom roles; ví dụ này không làm vậy.
CREATE TABLE roles (
    id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(id),
    action TEXT NOT NULL,
    PRIMARY KEY (role_id, action)
);

-- Membership xác định user có mặt tại tenant và còn active không.
CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

-- Gán role tại tenant, thay vì tạo role mới theo tên tenant.
CREATE TABLE tenant_role_assignments (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES roles(id),
    PRIMARY KEY (user_id, tenant_id, role_id),
    FOREIGN KEY (user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);

-- Resource giữ ranh giới tenant và quan hệ ownership.
CREATE TABLE documents (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    project_id TEXT,
    status TEXT NOT NULL,
    classification TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);

-- Quan hệ đối tượng lưu riêng; không tạo "project-123-editor" role.
CREATE TABLE project_edit_grants (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    expires_at TIMESTAMP,
    PRIMARY KEY (user_id, tenant_id, project_id)
);
~~~

Đây là **lược đồ minh họa**, không phải bản thiết kế production hoàn chỉnh. Với dữ liệu quan trọng cần bổ sung khóa ngoại đảm bảo project/owner thuộc cùng tenant, phạm vi tài nguyên được xác minh, chỉ mục, lịch sử thay đổi, cột cấp/thu hồi và chính sách hàng ở DB (nếu sử dụng). Bản ghi `project_edit_grants` phải được cấp và thu hồi qua action có policy riêng, không cho client tự thêm.

### Minh họa dữ liệu thay vì tạo role theo tenant

~~~text
roles:
  viewer
  editor
  approver

role_permissions:
  viewer   -> document.read
  editor   -> document.read, document.update
  approver -> document.read, document.approve

tenant_memberships:
  Minh, T-A, active
  Lan,  T-A, active
  Hoa,  T-B, active

tenant_role_assignments:
  Minh, T-A, editor
  Lan,  T-A, viewer
  Hoa,  T-B, editor
~~~

Hệ thống vẫn phải xác định **membership tại tenant của resource**, không dùng mọi role của người dùng gộp chung một tập không có scope.

### Truy vấn xác minh RBAC trong đúng tenant

~~~sql
SELECT 1
FROM tenant_memberships AS m
JOIN tenant_role_assignments AS a
  ON a.user_id = m.user_id
 AND a.tenant_id = m.tenant_id
JOIN role_permissions AS rp
  ON rp.role_id = a.role_id
WHERE m.user_id = :authenticated_user_id
  AND m.tenant_id = :resource_tenant_id
  AND m.status = 'active'
  AND rp.action = :canonical_action
LIMIT 1;
~~~

Query trên chứng minh **điều kiện RBAC trong tenant** theo dữ liệu hiện tại. Nó **chưa** kiểm tra ownership, trạng thái document, classification, dynamic SoD hoặc nghĩa vụ audit; không được dùng kết quả của query làm toàn bộ Permit cho mọi action.

## 8. Từ thiết kế tới policy thực thi tại server

Giả sử nhóm đã giảm role definition xuống `viewer`, `editor` và `approver`. Một hệ thống vẫn phải kiểm tra thêm quan hệ tài nguyên và context để tránh biến “ít role hơn” thành “nhiều quyền hơn”.

Chính sách của ví dụ:

- `document.read`: viewer/editor/approver active tại tenant được đọc tài liệu `normal`; restricted chỉ owner được đọc.
- `document.update`: editor active được sửa tài liệu draft **do mình sở hữu** hoặc có grant `project_editor` còn hiệu lực trên project thuộc đúng tenant; restricted cần step-up.
- `document.approve`: approver active được duyệt tài liệu `pending` trong tenant nhưng không phải người tạo.
- Mọi action khác hoặc thiếu thuộc tính bắt buộc đều không được cho phép.

### Hàm quyết định TypeScript minh họa

~~~ts
type Role = "viewer" | "editor" | "approver";
type Action = "document.read" | "document.update" | "document.approve";

type Subject = { id: string; authenticated: boolean };

type TenantMembership = {
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  projectId: string | null;
  status: "draft" | "pending" | "approved";
  classification: "normal" | "restricted";
  version: number;
};

type Context = {
  stepUpSatisfied: boolean;
  validProjectEditGrant: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reason: string };

const ROLE_ACTIONS: Readonly<Record<Role, readonly Action[]>> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.update"],
  approver: ["document.read", "document.approve"]
};

function decide(
  subject: Subject,
  action: string,
  resource: Document,
  membership: TenantMembership | null,
  context: Context
): Decision {
  const deny = (reason: string): Decision => ({
    effect: "Deny",
    reason
  });

  if (!subject.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      !membership.active ||
      membership.userId !== subject.id ||
      membership.tenantId !== resource.tenantId) {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  const canonicalAction = action as Action;
  const roleGrantsAction = membership.roles.some(role =>
    ROLE_ACTIONS[role]?.includes(canonicalAction) === true
  );
  if (!roleGrantsAction) return deny("MISSING_ACTION_PERMISSION");

  if (action === "document.read") {
    if (resource.classification === "normal" ||
        resource.ownerId === subject.id) {
      return { effect: "Permit", ruleId: "read-normal-or-owned" };
    }
    return deny("READ_RESTRICTED");
  }

  if (action === "document.update") {
    if (resource.status !== "draft") return deny("NOT_DRAFT");

    // validProjectEditGrant chỉ được true nếu server đã xác minh:
    // grant.active; cùng tenant; đúng project của resource; chưa hết hạn.
    const related =
      resource.ownerId === subject.id ||
      (resource.projectId !== null && context.validProjectEditGrant);
    if (!related) return deny("NO_OBJECT_RELATIONSHIP");

    if (resource.classification === "restricted" &&
        !context.stepUpSatisfied) {
      return deny("STEP_UP_REQUIRED");
    }
    return { effect: "Permit", ruleId: "update-owned-or-project" };
  }

  if (action === "document.approve") {
    if (resource.status !== "pending") return deny("NOT_PENDING");
    if (resource.createdBy === subject.id) return deny("SELF_APPROVAL");
    return { effect: "Permit", ruleId: "approve-not-self" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

Đây là **ví dụ về ngữ nghĩa policy**, không phải authorization library sản xuất. Cụm `action as Action` không phải kiểm tra đầu vào runtime; ở phiên bản production, PEP cần ánh xạ và validate action từ route/command chuẩn trước khi gọi hàm. Nếu `roles` nhận dữ liệu không hợp lệ từ ngoài, lớp adapter phải chuẩn hóa và từ chối giá trị lạ trước khi đánh giá.

**Điểm tối quan trọng:** `context.validProjectEditGrant` không được lấy từ body client. Nó phải được tính từ quan hệ `user/tenant/project`, khớp project thật của document và còn hiệu lực tại thời điểm cần thiết. Nếu PIP không tải được grant, không được giả định grant hợp lệ.

### Handler bảo vệ tài nguyên tại server

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // Các hàm db, auth, response là giao diện minh họa.
  const actor = await requireAuthenticatedSubject(request);
  const document = await db.findDocumentById(documentId);
  if (!document) return notFound();

  const membership = await db.findActiveMembershipWithRoles(
    actor.id, document.tenantId
  );
  const projectGrant = document.projectId
    ? await db.findActiveProjectEditGrant({
        userId: actor.id,
        tenantId: document.tenantId,
        projectId: document.projectId
      })
    : null;

  // Project grant phải được server kiểm tra đúng owner/project/tenant.
  const decision = decide(
    { id: actor.id, authenticated: true },
    "document.update",
    document,
    membership,
    {
      stepUpSatisfied: await verifiedStepUpContext(request, actor),
      validProjectEditGrant: projectGrant !== null
    }
  );
  await auditAuthorizationDecision(actor.id, document.id, decision);
  if (decision.effect !== "Permit") return forbidden();

  // Action update không được thay owner, tenant, role hay status.
  const changes = validateDocumentContentFields(request);
  const updated = await db.updateDraftWithCurrentPolicyConditions({
    id: document.id,
    tenantId: document.tenantId,
    actorId: actor.id,
    expectedVersion: document.version,
    changes
  });
  if (!updated) return conflict();
  return ok(updated);
}
~~~

**Mã trên rút gọn để minh họa luồng**. Trong production, mọi lỗi truy vấn membership/grant hoặc context phải dẫn tới *fail closed*, không mặc định Permit. Hàm `updateDraftWithCurrentPolicyConditions` cần ràng buộc lại **tenant, trạng thái draft, version, vai trò active và quan hệ owner/project** trong transaction hoặc cơ chế nhất quán tương đương, vì quan hệ có thể đổi sau khi policy đánh giá. Không được để một conditional update chỉ kiểm tra `status` mà bỏ điều kiện quyền cấp đối tượng.

Nếu có Permit nhưng ghi thất bại do thay đổi đồng thời, ghi **authorization=Permit, execution=Conflict**, không báo cập nhật thành công. Nếu action phát sinh email, webhook hoặc outbox event, chỉ phát khi giao dịch được phép commit.

## 9. Role explosion và những lỗi bảo mật có liên quan

| Thiết kế sai | Hậu quả | Hướng phòng tránh |
| --- | --- | --- |
| Mỗi tenant có một tên role editor riêng | Role definition phình to, khó đồng bộ permission | Tenant-scoped assignment |
| Role editor dùng toàn hệ thống, không kèm tenant | **Cross-tenant access** | Kiểm tra role trong tenant resource |
| Role project123-editor và project124-editor | Bùng nổ theo số resource | Relationship/ACL theo project |
| Role approver_10m, approver_20m | Hạn mức động bị mã hóa cứng | ABAC với limit tin cậy |
| Vai trò `manage_all` dùng thay cho ngoại lệ | Cấp thừa quyền | Least privilege, grant có scope/thời hạn |
| Gộp role khi không hiểu SoD | Một người tự duyệt giao dịch của mình | Constraint static/dynamic SoD |
| Chỉ check RBAC | **BOLA/IDOR** khi cùng role, khác owner | Policy object-level và status |
| Client khai `tenantId/role/ownerId` | Giả mạo thông tin cấp quyền | Resolve từ session/database |
| Cache quyết định theo `role` đơn lẻ | Dùng Permit sai subject/resource/tenant | Cache key đủ scope, TTL/invalidation |
| Gỡ role cũ nhưng bỏ sót job/GraphQL/CLI | Đường phụ bypass policy | Enforcement ở server/service và mọi entry point |
| Migration tự động gộp permission | Tăng đặc quyền ngoài dự kiến | Shadow evaluation, diff, kiểm thử âm |
| PDP/PIP lỗi được diễn giải thành Allow | Fail-open | Deny by default, audit lỗi |

**Role explosion là dấu hiệu thiết kế**, không phải một kiểu tấn công riêng. Tuy nhiên, nó làm tăng xác suất **misconfiguration** và khiến review/thu hồi quyền không theo kịp, tạo cơ hội cho escalation hoặc truy cập vượt phạm vi.

## 10. Tái cấu trúc role an toàn theo từng giai đoạn

Không nên đổi hàng trăm role trực tiếp sang vài role mới trên production mà không so sánh quyền hiệu lực. Giảm số role có thể vô tình **nới rộng quyền** nếu bỏ mất chiều tenant, project, hạn mức hoặc trạng thái vốn được mã hóa trong tên role cũ.

### Giai đoạn 1 — Kiểm kê quyền hiệu lực

Thu thập một bản kiểm kê được phân quyền truy cập gồm:

- Role definition, permission của từng role và role hierarchy.
- Assignment của từng subject/tenant, trạng thái active và hiệu lực thời gian.
- Những nơi code kiểm tra role name trực tiếp và các đặc quyền nằm trong config.
- Ngoại lệ per-user, per-project, quyền chia sẻ và các job/consumer liên quan.
- Dữ liệu audit thực tế cho biết action nào đang được dùng.

**Không suy luận quyền dựa trên tên role** như `finance_north` nếu thực tế nó có thêm permission khác. Cần tính **quyền hiệu lực** theo policy hiện hành.

### Giai đoạn 2 — Phân rã theo chiều

Ví dụ role cũ `finance_editor_T-A_north_P-7` được tách thành:

~~~text
role definition = finance_editor
tenant assignment = user trong T-A có finance_editor
region attribute = north (nếu policy nghiệp vụ yêu cầu)
project relationship = user có quyền sửa tại P-7
context = tài liệu draft, khoản tiền trong hạn mức, ...
~~~

Chỉ tách một chiều nếu nó có dữ liệu tin cậy và **ngữ nghĩa quyền rõ ràng**. Nếu “north” thực ra là một ranh giới pháp lý cần giữ cứng, nó phải tồn tại ở policy hoặc mô hình scope, không được xóa chỉ vì muốn ít role hơn.

### Giai đoạn 3 — Tạo ma trận trước/sau

Với mỗi mẫu request trọng yếu, tính:

~~~text
(subject, action, resource, context)
  -> old decision
  -> proposed new decision
  -> expected business policy
~~~

Các chênh lệch cần được phân loại:

- **Old Deny → New Permit:** rủi ro mở quyền, bắt buộc review.
- **Old Permit → New Deny:** có thể là sửa lỗi bảo mật hoặc gây gián đoạn nghiệp vụ; phải được quyết định có chủ đích.
- **Cùng effect nhưng khác scope/obligation:** vẫn cần xem xét vì có thể lộ thêm trường dữ liệu hoặc thay đổi hành vi audit.

Không lấy kết quả policy cũ làm “chân lý” nếu nó vốn có lỗ hổng. Hãy đối chiếu với yêu cầu nghiệp vụ được phê duyệt.

### Giai đoạn 4 — Chuyển đổi có kiểm soát

1. Viết policy mới và unit/integration test, nhất là cross-tenant, per-object và SoD.
2. Chạy **shadow evaluation** trên request mẫu hoặc traffic được phép dùng để so sánh quyết định, nhưng chỉ policy cũ đang được áp dụng thực tế cho tới khi được phê duyệt.
3. Áp dụng feature flag/rollout theo tenant hoặc nhóm có thể giám sát, theo quy trình an toàn.
4. Bảo đảm cache, token mang quyền, PDP replica và job đang chờ không sử dụng dữ liệu/policy cũ quá hạn.
5. Sau khi ổn định, thu hồi assignment cũ, deprecate role không dùng, lưu audit và tài liệu rollback.

**Rollback phải khôi phục trạng thái quyền được phê duyệt**, không tự động dùng role toàn quyền để “khôi phục dịch vụ”. Khi chưa xác minh được quyền, PEP vẫn phải fail closed.

## 11. Quản trị role sau khi giảm bùng nổ

Để không quay lại tình trạng cũ, cần một quy trình quản trị:

| Hoạt động | Quy tắc khuyến nghị |
| --- | --- |
| **Đề xuất role mới** | Phải nêu chức năng ổn định nào chưa được role hiện tại đáp ứng |
| **Tạo permission** | Dùng action có tên rõ ngữ nghĩa, phạm vi resource cụ thể |
| **Cấp role** | Kiểm tra người cấp có quyền `role.grant` tại tenant tương ứng |
| **Phê duyệt quyền nhạy cảm** | Có owner/approver độc lập, tách nhiệm vụ khi cần |
| **Ngoại lệ** | Có scope, lý do, thời hạn và cơ chế tự thu hồi |
| **Review định kỳ** | Đối chiếu assignment với nhu cầu công việc, kiểm tra role không dùng |
| **Thu hồi** | Vô hiệu hóa membership/grant, xử lý cache và job đang chạy |
| **Phiên bản policy** | Review thay đổi role-permission và impact trên mọi tenant |
| **Audit** | Lưu actor cấp/thu hồi role, tenant, mục tiêu, lý do và kết quả |

### Audit quyết định và thay đổi role

Một bản ghi cấp role có thể là:

~~~json
{
  "event": "authorization.role_assignment.created",
  "actorId": "admin-17",
  "subjectId": "user-minh",
  "tenantId": "T-A",
  "roleId": "editor",
  "approvedBy": "manager-3",
  "reasonCode": "PROJECT_TEAM_ONBOARDING",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Các ID/thời điểm chỉ minh họa. Audit cần được bảo vệ khỏi sửa trái phép, không ghi token hoặc thông tin nhạy cảm dư thừa. Với impersonation hoặc service account, lưu **actor thực** và **effective subject** thay vì gán tất cả thay đổi cho tài khoản bị đại diện.

Quyền cấp `editor` cũng phải dựa trên policy, không cho người nhận tự thay đổi `roleId` bằng mass assignment hay sửa API `PATCH /users/:id`.

## 12. Ma trận kiểm thử: ít role hơn nhưng quyền không rộng hơn

Giả sử role definition mới gồm `viewer`, `editor` và `approver`, được gán theo tenant:

- Minh: editor active tại `T-A`, owner tài liệu `D-1`.
- Lan: editor active tại `T-A`, owner tài liệu `D-2`.
- Hoa: editor active tại `T-B`, owner tài liệu `D-3`.
- Bình: approver active tại `T-A`.
- `D-1`: tenant `T-A`, owner Minh, creator Minh, draft, normal, project `P-1`.
- `D-2`: tenant `T-A`, owner Lan, creator Lan, draft, restricted, project `P-2`.
- `D-3`: tenant `T-B`, owner Hoa, creator Hoa, draft, normal, project `P-3`.
- `D-4`: tenant `T-A`, owner Minh, creator Lan, pending, normal, project `P-1`.

| Request | Kết quả mong đợi | Lý do |
| --- | --- | --- |
| Minh đọc `D-1` | Permit | Editor active cùng tenant, normal |
| Minh sửa `D-1` | Permit | Editor, owner, draft |
| Lan sửa `D-1` không có project grant | Deny | Cùng role/tenant nhưng không owner hoặc editor project |
| Lan sửa `D-1` có project grant `P-1` hợp lệ | Permit | Quan hệ per-project được xác minh; document draft |
| Hoa sửa `D-1` | Deny | Khác tenant, role của `T-B` không có hiệu lực ở `T-A` |
| Minh đọc `D-2` | Deny | Restricted, không owner |
| Lan sửa `D-2` chưa step-up | Deny | Context chưa đạt |
| Lan sửa `D-2` đã step-up | Permit | Editor, owner, draft, step-up |
| Minh sửa `D-4` | Deny | Tài liệu pending, không còn draft |
| Bình phê duyệt `D-4` | Permit | Approver active, pending, không phải creator |
| Lan được thêm role approver và cố duyệt `D-4` | Deny | Lan là creator, dynamic SoD chặn |
| Minh dùng ID `D-3` | Deny | Không có membership tại `T-B` |
| Minh gọi `role.grant` không có permission | Deny | Action không được explicit allow |
| PDP/PIP không tải được grant | Không thực thi | Không suy ra grant từ role |

**Lưu ý:** mã minh họa ở mục 8 chưa tự diễn tả mọi cách chuyển từ `document.update` sang phê duyệt. Đây là những action khác nhau; mỗi test phải gọi policy đúng action, không sử dụng Permit của một action để thay thế action khác.

### Những test quan trọng khi migration

- Role của cùng subject tại `T-A` không được “rơi” vào quyết định tại `T-B`.
- User cùng role và tenant nhưng khác owner không được tự động sửa resource của nhau.
- Thu hồi project grant làm mất Permit tương ứng, dù role `editor` vẫn còn.
- Role hierarchy không cấp permission mới ngoài ý muốn, nhất là quyền cấp role/chuyển owner.
- Thay permission của `editor` không bất ngờ mở quyền trên mọi tenant có editor.
- Audit của các request Deny/Permit và các lần gán/thu hồi role còn truy vết được.
- Cache decision/role assignment được invalidation hoặc đảm bảo độ mới theo rủi ro.
- API list, search, export, signed URL và job nền bảo vệ đúng tập dữ liệu, không chỉ endpoint đọc một document.
- Lỗi PDP/PIP, thiếu owner/tenant hoặc response policy không đáng tin đều **không cấp quyền**.

## 13. Bài tập thiết kế lại role explosion

Một SaaS bán hàng có:

~~~text
sales_reader_T-A
sales_editor_T-A
sales_editor_T-A_north
sales_editor_T-A_south
sales_editor_T-B
sales_editor_T-B_north
sales_approver_T-A_under10m
sales_approver_T-A_under50m
sales_approver_T-B_under10m
sales_editor_T-A_project17
sales_editor_T-A_project18
...
~~~

Yêu cầu nghiệp vụ:

1. Người dùng chỉ được thao tác trên tenant đang có membership active.
2. `sales_editor` được sửa deal thuộc project mình tham gia và còn `draft`.
3. `sales_approver` được duyệt deal `pending` trong giới hạn tiền được cấp; không tự duyệt deal do mình tạo.
4. Khu vực `north/south` chỉ giới hạn dữ liệu khi ứng dụng/tenant có chính sách phân vùng vùng.
5. Người dùng có thể giữ nhiều role ở những tenant khác nhau, nhưng role tại tenant này không mở quyền tenant khác.

### Câu hỏi

1. Những chiều nào nên giữ trong role definition, chiều nào nên chuyển thành scope, attribute hoặc relationship?
2. Nếu có 3 loại chức năng, 10 tenant và 5 khu vực, việc tạo mọi tổ hợp thành role sẽ cần bao nhiêu role definition?
3. Mô hình dữ liệu nào cho phép user là editor tại `T-A` và viewer tại `T-B` mà không tạo thêm role mới?
4. Policy `deal.approve` cần điều kiện SoD và hạn mức nào?
5. Vì sao gộp `sales_editor_T-A` và `sales_editor_T-B` thành `sales_editor` mà không kiểm tra tenant là lỗi nghiêm trọng?
6. Những ca test nào chứng minh quá trình migration không tạo quyền mới ngoài ý muốn?

### Gợi ý lời giải

1. Giữ role `sales_reader`, `sales_editor`, `sales_approver` theo chức năng; tenant ở assignment; project ở relationship; vùng, trạng thái, hạn mức ở thuộc tính/policy.
2. Nếu thực sự tạo toàn bộ tổ hợp: `3 × 10 × 5 = 150` role definition. Không phải SaaS nào cũng cần mọi tổ hợp.
3. Bảng `tenant_role_assignments(user_id, tenant_id, role_id)` liên kết `tenant_memberships`.
4. Membership active đúng tenant, role approver, deal pending, amount trong limit theo đơn vị tiền phù hợp, `createdBy != actor.id`, không có ràng buộc khác chặn.
5. Role tên chung chỉ mô tả permission; thiếu tenant guard sẽ gây cross-tenant access.
6. Test role-permission, owner/project scope, tenant, trạng thái, amount, SoD, thu hồi grant, cache, PDP/PIP failure, bulk/export/job.

### Bài tập thực hành ngắn

Viết một bảng policy gồm các cột `subject role`, `action`, `tenant membership`, `resource relationship`, `context` và `expected decision` cho các trường hợp: editor cùng project; editor khác project; approver tự duyệt; approver vượt hạn mức; user có role chỉ ở tenant khác.

**Tiêu chí đạt:** mô hình mới có ít role definition hơn, nhưng mỗi Permit vẫn chứng minh được **subject – action – resource – context** phù hợp. Sự đơn giản về cấu trúc **không được đánh đổi bằng quyền rộng hơn**.

## 14. Checklist thiết kế RBAC tránh bùng nổ vai trò

- [ ] Role definition đại diện cho chức năng ổn định, không mã hóa mọi tenant/project/trạng thái.
- [ ] Quyền nghiệp vụ được biểu diễn thành action chuẩn và permission rõ nghĩa.
- [ ] Gán role có scope đúng tenant; membership có trạng thái và cơ chế thu hồi.
- [ ] Thuộc tính động được kiểm tra bằng ABAC dựa trên dữ liệu tin cậy.
- [ ] Quan hệ per-object/per-project được biểu diễn bằng ReBAC/ACL hoặc grant có scope.
- [ ] Role hierarchy chỉ được dùng khi permission thật sự bao hàm; đã kiểm tra role xung đột và SoD.
- [ ] Không dùng superadmin để che thiếu sót thiết kế hoặc ngoại lệ không có thời hạn.
- [ ] PDP/PEP đánh giá đồng thời role, tenant, owner/quan hệ và context; mặc định Deny.
- [ ] Không tin `roleId`, `tenantId`, `ownerId` hay context nhạy cảm do client tự khai.
- [ ] API list/search/export/bulk/job/attachment dùng cùng nguyên tắc authorization.
- [ ] Kiểm tra TOCTOU, quyền bị thu hồi, decision cache và version của policy.
- [ ] Có owner quản lý role, quy trình đề xuất/grant/revoke, audit và review định kỳ.
- [ ] Migration có inventory, ma trận chênh lệch, shadow evaluation, rollout và rollback an toàn.
- [ ] Không xóa role cũ khi chưa xác minh assignment/phụ thuộc; không mở quyền ngoài ý muốn.

## 15. Ghi nhớ

**Role explosion** là hậu quả của việc dùng role để mã hóa quá nhiều chiều khác nhau — chức năng, tenant, vùng, project, owner, hạn mức và ngoại lệ — khiến RBAC khó mở rộng, khó review và dễ cấp sai quyền. Cách xử lý không phải chỉ **giảm số role bằng mọi giá**, mà là **đặt đúng thông tin vào đúng mô hình**: role cho chức năng, assignment cho tenant/scope, ABAC cho điều kiện động, ReBAC/ACL cho quan hệ tài nguyên, policy cho quy tắc kết hợp. Mọi request vẫn phải được xác thực và được **PEP tại server** thực thi theo **subject – action – resource – context**, với **deny by default**, audit, kiểm thử cross-tenant/ownership và kiểm soát thu hồi quyền. Giảm role thành công là khi hệ thống **dễ hiểu hơn mà không nới rộng phạm vi được phép**.
