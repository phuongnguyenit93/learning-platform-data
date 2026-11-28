# Static separation of duties: ngăn gán đồng thời các vai trò xung đột

Trong một hệ thống thanh toán, người **lập yêu cầu chi** không nên đồng thời có quyền **phê duyệt khoản chi** đó. Nếu một cá nhân có thể vừa tạo vừa duyệt giao dịch, quy trình kiểm soát độc lập có nguy cơ bị vô hiệu hóa. Một cách phòng ngừa từ đầu là **không cho cùng một chủ thể được gán hai vai trò xung đột**. Đó là ý tưởng của **Static Separation of Duties (SSD)**, hay **phân tách nhiệm vụ tĩnh**.

Ví dụ, tenant `T1` có các role `payment_preparer` (lập lệnh chi), `payment_approver` (duyệt lệnh chi) và `payment_auditor` (kiểm toán lệnh chi). Chính sách SSD quy định: một người tại `T1` **không được gán đồng thời** `payment_preparer` và `payment_approver`; người duyệt cũng không đồng thời giữ vai trò kiểm toán độc lập. Khi quản trị viên cố gán một role mới tạo xung đột, **server phải từ chối thao tác cấp role**, ngay cả khi người được cấp chưa từng thực hiện giao dịch nào.

Bài **Static separation of duties** thuộc chương **Separation of duties** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung vận dụng mô hình phân quyền **subject – action – resource – context**, phân biệt authentication với authorization, dùng RBAC làm nền tảng và kết hợp ABAC, quyền theo tài nguyên/tenant, quản lý policy, audit và kiểm thử lỗi vượt quyền.

> **Phân biệt cốt lõi:** SSD bảo vệ **tập role được gán cho chủ thể**. Nó không thay thế kiểm tra **hai người khác nhau thực hiện hai bước trên một giao dịch cụ thể**. Các quy tắc không tự duyệt, không phê duyệt việc mình đã đề xuất vẫn phải được kiểm tra tại điểm thực thi nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả nguyên tắc SSD, xác định **tập role xung đột**, **giới hạn số role được gán**, **principal** và **phạm vi áp dụng**.
2. Phân biệt **SSD**, **Dynamic Separation of Duties (DSD)** và **quy tắc phân tách theo từng giao dịch**.
3. Thiết kế ràng buộc SSD theo tenant, bao gồm **role hierarchy**, role kế thừa, nhóm người dùng, quyền quản trị và service account.
4. Kiểm tra SSD **trước và trong transaction cấp role**, chống cấp quyền đồng thời, cache cũ và đường quản trị bỏ qua policy.
5. Đọc ví dụ SQL/TypeScript, xác định nơi thực thi PEP/PDP, quản lý policy version, audit và thu hồi grant.
6. Viết bộ kiểm thử bao phủ role xung đột, scope đa tenant, role thừa kế, chuyển role, tài khoản thay thế và race condition.

## 2. SSD nằm ở đâu trong authorization?

Một hệ thống RBAC cơ bản có hai quan hệ:

```text
User/subject --(role assignment)--> Role --(permission assignment)--> Permission

Ví dụ:
Lan --assigned--> payment_preparer --grants--> payment:create
Bình --assigned--> payment_approver --grants--> payment:approve
```

**SSD đặt ràng buộc lên quan hệ gán role**: trước khi thêm `payment_approver` cho Lan, hệ thống phải kiểm tra việc này có vi phạm nhóm role xung đột với `payment_preparer` đang có hay không.

```mermaid
flowchart TD
    A[Admin yêu cầu gán role cho Lan] --> B[Xác thực actor và scope tenant]
    B --> C[Tải role đã gán và policy SSD hiện hành]
    C --> D[Thêm role dự kiến và tính role hiệu lực]
    D --> E{Tập role vi phạm SSD?}
    E -->|Có| X[DENY: không ghi assignment]
    E -->|Không| F[Kiểm tra quyền quản trị và điều kiện bổ sung]
    F --> G{Tất cả điều kiện đạt?}
    G -->|Không hoặc lỗi| X
    G -->|Có| H[Ghi assignment nguyên tử và audit]
```

SSD là một **constraint của mô hình cấp quyền**, khác với quyền thực hiện action `payment:approve` tại request. Kiểm tra cấp role có thể thành công, nhưng việc gọi API vẫn phải kiểm tra tenant, đối tượng, trạng thái giao dịch, chủ thể thực hiện bước trước và mọi chính sách liên quan.

### 2.1. Tại sao phải phân tách nhiệm vụ?

Các mục tiêu thường gặp:

- **Giảm rủi ro gian lận:** người tạo giao dịch không tự hoàn tất bước kiểm tra hoặc phê duyệt.
- **Giảm sai sót:** các trách nhiệm quan trọng cần có người kiểm chứng độc lập.
- **Bảo đảm kiểm soát nội bộ:** tránh một cá nhân nắm trọn chuỗi hành động rủi ro cao.
- **Thuận lợi audit:** vai trò và các quan hệ xung đột có thể được giải thích, rà soát, kiểm tra tự động.
- **Giới hạn privilege accumulation:** khi một user được thêm role theo thời gian, hệ thống không để các quyền không tương thích tích lũy.

SSD **không cam kết** phát hiện mọi hành vi gian lận. Hai người thông đồng, user dùng hai tài khoản, tài khoản dịch vụ thiếu kiểm soát hoặc API bỏ qua phân quyền vẫn có thể phá mục tiêu độc lập.

### 2.2. Role, permission và trách nhiệm nghiệp vụ

| Khái niệm | Ví dụ | Điều cần ghi nhớ |
| --- | --- | --- |
| **Role** | `payment_preparer` | Nhóm năng lực được gán cho user trong một scope |
| **Permission** | `payment:create` | Khả năng gọi một loại action được bảo vệ |
| **Role assignment** | Lan giữ `payment_preparer` ở `T1` | Thông tin SSD kiểm soát |
| **SSD constraint** | Cấm gán đồng thời `preparer` + `approver` | Ràng buộc trên tập role, không phụ thuộc giao dịch hiện tại |
| **Resource policy** | Chỉ duyệt giao dịch trong `T1` đang `pending` | Kiểm tra trên request cụ thể |
| **Transaction SoD** | `approverId != createdById` | Phân tách hai actor cho **một giao dịch** |

Nếu một role `finance_manager` thừa kế quyền `payment:approve`, policy SSD phải tính **role hiệu lực và quyền kế thừa**, không chỉ tìm đúng chuỗi tên `payment_approver` trong bảng role assignment.

## 3. Phân biệt SSD, DSD và phân tách theo giao dịch

Ba cơ chế được dùng ở các lớp khác nhau:

| Cơ chế | Ràng buộc ở đâu? | Ví dụ | Thời điểm kiểm tra chính |
| --- | --- | --- | --- |
| **SSD — static** | **Role được gán** cho principal | User không được giữ đồng thời role `preparer` và `approver` | Lúc gán/sửa role, thay role hierarchy, rà soát policy |
| **DSD — dynamic** | **Role được kích hoạt** trong một phiên/ngữ cảnh hoạt động | User được gán cả hai role nhưng không được kích hoạt đồng thời | Lúc kích hoạt role, chuyển session/context |
| **Transaction/operational SoD** | **Quan hệ giữa những hành động trên cùng resource** | Người duyệt một payment không được là người tạo payment ấy | Lúc thực hiện bước approve/commit |

### 3.1. SSD: cấm ngay từ lúc gán role

```text
AssignedRoles(Lan, T1) = { payment_preparer }

Yêu cầu thêm payment_approver:
ProposedRoles = { payment_preparer, payment_approver }

SSD constraint: tối đa 1 trong 2 role này.
=> DENY trước khi lưu.
```

SSD không quan tâm Lan hiện đang mở tab nào hoặc đã bấm nút duyệt chưa. **Tập role được gán không được chứa tổ hợp bị cấm**.

### 3.2. DSD: cho gán nhưng hạn chế kích hoạt

Trong một policy DSD minh họa, user **có thể được gán cả hai role** nhưng tại một thời điểm chỉ được **kích hoạt một role**:

```text
AssignedRoles(Lan, T1) = { payment_preparer, payment_approver }
ActiveRoles(session S1) = { payment_preparer }  -> có thể hợp lệ DSD
ActiveRoles(session S2) = { payment_approver } -> có thể hợp lệ DSD riêng S2
```

**Cảnh báo:** Nếu người dùng có hai session hoạt động cùng lúc, chỉ kiểm tra `ActiveRoles` **trong từng session** có thể không bảo đảm độc lập trên toàn tài khoản. Chính sách DSD cần xác định phạm vi phiên/người dùng và cách đồng bộ. Dù vậy, không thể chỉ dùng DSD để chứng minh hai **con người khác nhau** đã tham gia cùng một payment.

### 3.3. Quy tắc theo giao dịch: phải có hai actor khác nhau

```ts
// Kiểm tra nghiệp vụ tại server khi duyệt một giao dịch cụ thể:
if (payment.createdBy === approver.id) {
  return { effect: "DENY", reason: "SELF_APPROVAL_FORBIDDEN" };
}
```

Một rule tương tự có thể áp trên người đã tạo invoice, người yêu cầu hoàn tiền, người tạo release hoặc người đã phê duyệt cấp quyền. Đây là **ràng buộc dựa trên lịch sử/thuộc tính giao dịch**, không phải định nghĩa đầy đủ của SSD.

**Điểm quan trọng:** SSD có thể làm hành vi tự duyệt khó xảy ra hơn bằng cách ngăn một user có cả role tạo và duyệt. Tuy nhiên vẫn phải kiểm tra `createdBy` và `approverId` trên từng giao dịch nếu sản phẩm yêu cầu hai người độc lập, đặc biệt khi có role kế thừa, tài khoản thay thế, delegation, import và hành động chạy nền.

## 4. Thiết kế tập role xung đột và cardinality

Một SSD constraint có thể được mô tả bởi:

```text
Constraint = {
  id: "PAYMENT_MAKER_CHECKER",
  scope: "tenant",
  roles: ["payment_preparer", "payment_approver"],
  maxAssigned: 1
}

Yêu cầu: trong mỗi tenant, số role hiệu lực
thuộc tập constraint.roles của một principal <= maxAssigned.
```

Trong bài này, `maxAssigned` nghĩa là **số role được phép có đồng thời**. Đây là cách diễn đạt rõ ràng để tránh nhầm quy ước cardinality giữa các tài liệu RBAC; một số định nghĩa SSD khác dùng ngưỡng **số role tối thiểu gây vi phạm** thay cho giới hạn tối đa.

### 4.1. Các mẫu SSD thường gặp

| Tập role | Giới hạn minh họa | Mục đích |
| --- | --- | --- |
| `payment_preparer`, `payment_approver` | Tối đa 1 | Tách người lập và người duyệt |
| `payment_approver`, `payment_auditor` | Tối đa 1 | Người duyệt không tự kiểm toán trách nhiệm của mình |
| `role_grant_requester`, `role_grant_approver` | Tối đa 1 | Người đề xuất cấp quyền không tự duyệt yêu cầu |
| `policy_author`, `policy_publisher` | Tối đa 1 | Người viết rule không tự phát hành khi policy bắt buộc review độc lập |
| `vendor_creator`, `vendor_payment_authorizer` | Tối đa 1 | Ngăn tạo đối tác giả rồi tự chuyển tiền |

Đây là ví dụ chính sách, không phải yêu cầu bắt buộc cho mọi tổ chức. Một bộ phận nhỏ có thể chọn DSD hoặc phê duyệt theo giao dịch thay cho SSD ở một số khâu, nhưng phải đánh giá mức rủi ro, khả năng thực thi và những điểm vượt quyền.

### 4.2. Ràng buộc k-trên-n

Giả sử có bốn role xung đột ở quy trình thay đổi cấu hình: `config_author`, `config_reviewer`, `config_publisher`, `config_auditor`. Chính sách có thể chọn **tối đa 2 trên 4 role**, thay vì cấm mọi cặp:

```text
SSD group S = { author, reviewer, publisher, auditor }
maxAssigned = 2

{ author, reviewer }                 => chưa vi phạm SSD group
{ author, reviewer, publisher }      => vi phạm SSD group
```

**Tối đa 2 trong 4 không đồng nghĩa mọi cặp đều an toàn.** Nếu chính sách cấm riêng `author` + `publisher`, phải bổ sung ràng buộc cặp hoặc rule khác. Hãy xác định **tổ hợp rủi ro thật** thay vì chỉ chọn con số tùy ý.

### 4.3. Scope tenant, dự án và toàn tổ chức

Một constraint phải nêu rõ **phạm vi áp dụng**:

| Phạm vi | Ví dụ | Hệ quả |
| --- | --- | --- |
| **Tenant-scoped** | Không vừa `preparer` vừa `approver` trong cùng `T1` | User có role khác nhau ở `T1`/`T2` nếu hai tenant độc lập |
| **Project-scoped** | Tách người lập và kiểm tra trong cùng project | Phải lưu và xác minh `projectId` của assignment |
| **Organization/global** | Người vận hành production không đồng thời duyệt thay đổi kiểm soát bảo mật toàn nền tảng | Xung đột có thể áp qua nhiều tenant/project |
| **Transaction-scoped** | Không duyệt giao dịch chính mình tạo | Đây là rule tại request, không thay thế constraint role tĩnh |

Một role trong `T1` không tự mang sang `T2`. Nhưng nếu cùng một cá nhân kiểm soát cả hai tenant thông qua luồng xuyên tenant, hoặc nghiệp vụ gom dữ liệu nhiều tenant, policy có thể cần **SSD global** hoặc ràng buộc workflow bổ sung; đừng giả định tenant-scoped luôn đầy đủ.

## 5. Role hierarchy, nhóm người dùng và quyền hiệu lực

SSD kiểm tra tên role trực tiếp là chưa đủ khi mô hình RBAC có kế thừa và các cơ chế cấp quyền gián tiếp.

### 5.1. Role hierarchy có thể tạo xung đột ẩn

Ví dụ:

```text
senior_approver --inherits--> payment_approver
payment_preparer --inherits--> payment_reader

Lan đã được gán payment_preparer.
Admin muốn gán senior_approver cho Lan.

Nếu chỉ so sánh tên role trực tiếp:
  {payment_preparer, senior_approver} -> tưởng như không xung đột

Nếu tính role hiệu lực:
  {payment_preparer, senior_approver, payment_approver, payment_reader}
  -> VI PHẠM PAYMENT_MAKER_CHECKER
```

Để bảo vệ SSD, cần tính **effective roles** từ tất cả role đang được gán và các quan hệ kế thừa có ý nghĩa quyền; đồng thời rà soát cả **thay đổi định nghĩa role hierarchy/permission**, vì thêm một cạnh kế thừa có thể tạo vi phạm trên hàng nghìn user mà không có thao tác gán role mới.

### 5.2. Group/IdP và các kênh cấp quyền gián tiếp

Nếu hệ thống ánh xạ `group/finance_approvers` từ IdP thành role `payment_approver`, SSD phải xét **role thu được từ group** cùng với role gán trực tiếp. Không thể cho user có `payment_preparer` nhận group approver mà bỏ qua constraint chỉ vì thay đổi xảy ra trong IdP hoặc sync job.

Các kênh cần kiểm soát gồm: admin UI, API trực tiếp, bulk import, SCIM/directory sync, service account provisioning, role hierarchy update, policy migration và restore từ backup. **Chỉ cần một kênh không kiểm tra SSD, ràng buộc tĩnh sẽ không còn được bảo đảm.**

### 5.3. Tài khoản thay thế và service identity

SSD thường được mô hình hóa trên **principal/user ID**. Nếu cùng một người có tài khoản `lan.employee` và `lan.admin`, hai role xung đột có thể bị gán cho hai principal khác nhau và vượt một ràng buộc chỉ theo user ID. Khi mục tiêu yêu cầu phân tách **con người thực**, cần quản lý liên kết các tài khoản với một danh tính chịu trách nhiệm, quy tắc cho tài khoản đặc quyền và audit tương ứng.

Service account, bot hoặc worker cũng cần policy: một dịch vụ tự tạo và tự duyệt có thể phá maker-checker dù con người được phân tách. Thiết kế có thể tách service identity, yêu cầu phê duyệt độc lập và giới hạn delegation; không mặc định service account được miễn SSD.

### 5.4. Platform admin không nên là đường thoát khỏi SSD

Nếu một `platform_admin` có thể gán tùy ý hai role xung đột cho mình hoặc sửa policy SSD mà không cần phê duyệt, constraint chỉ có ý nghĩa hình thức. Thay đổi role, permission mapping, role hierarchy và SSD policy cần **quyền quản trị riêng**, SoD cho người đề xuất/phê duyệt và audit. Luồng khẩn cấp (*break-glass*) nếu có phải có mục đích, hạn dùng, cảnh báo và phê duyệt/hậu kiểm; không biến thành `ignoreSSD=true` thường trực.

## 6. SQL và transaction: kiểm tra SSD lúc gán role

Trong hệ thống đa tenant, role assignment phải lưu tenant; một user có thể giữ các role hợp lệ ở nhiều tenant. Ví dụ schema tối giản:

```sql
CREATE TABLE tenant_memberships (
  tenant_id VARCHAR(64) NOT NULL,
  user_id VARCHAR(64) NOT NULL,
  active BOOLEAN NOT NULL,
  role_version BIGINT NOT NULL DEFAULT 0,
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE tenant_role_assignments (
  tenant_id VARCHAR(64) NOT NULL,
  user_id VARCHAR(64) NOT NULL,
  role_code VARCHAR(64) NOT NULL,
  granted_by VARCHAR(64) NOT NULL,
  granted_at TIMESTAMP NOT NULL,
  PRIMARY KEY (tenant_id, user_id, role_code),
  FOREIGN KEY (tenant_id, user_id)
    REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE ssd_constraints (
  id VARCHAR(64) PRIMARY KEY,
  scope_kind VARCHAR(24) NOT NULL,
  max_assigned INTEGER NOT NULL CHECK (max_assigned >= 1),
  policy_version BIGINT NOT NULL,
  CHECK (scope_kind IN ('TENANT', 'GLOBAL'))
);

CREATE TABLE ssd_constraint_roles (
  constraint_id VARCHAR(64) NOT NULL REFERENCES ssd_constraints(id),
  role_code VARCHAR(64) NOT NULL,
  PRIMARY KEY (constraint_id, role_code)
);
```

**Lưu ý:** bảng `ssd_constraints` chỉ minh họa catalog chính sách. Trong production cần quản lý group áp dụng cho tenant nào, định nghĩa role/hierarchy, policy version đang có hiệu lực và cách kết hợp constraint global + tenant. Việc role code nằm trong các bảng **không tự thực thi SSD**; cần policy evaluator, transaction và/hoặc database trigger được thiết kế phù hợp.

### 6.1. Tránh check-then-insert không nguyên tử

Giả sử hai admin cùng lúc gán role cho Lan:

```text
Transaction A đọc roles(Lan) = {}
Transaction B đọc roles(Lan) = {}
A kiểm tra thêm payment_preparer -> hợp lệ
B kiểm tra thêm payment_approver -> hợp lệ
A commit payment_preparer
B commit payment_approver

Kết quả: hai grant xung đột cùng tồn tại dù từng phép kiểm tra đều PASS.
```

Đây là **race condition**. Phải khóa/serialize thay đổi role cho cùng subject và scope hoặc dùng một cơ chế ràng buộc tương đương.

### 6.2. Transaction minh họa với khóa membership

```sql
BEGIN;

-- Khóa bản ghi membership (tenant, user) làm điểm serialize.
-- Mọi đường gán/gỡ role trong scope này phải tuân thủ cùng quy ước.
SELECT tenant_id, user_id, role_version
FROM tenant_memberships
WHERE tenant_id = :tenant_id AND user_id = :target_user_id
  AND active = TRUE
FOR UPDATE;

-- Đọc tập role sau khi đã có khóa.
SELECT role_code
FROM tenant_role_assignments
WHERE tenant_id = :tenant_id AND user_id = :target_user_id;

-- Ứng dụng/PDP tính tập đề xuất, role hierarchy closure, mọi SSD group.
-- Nếu xung đột, quyền quản trị không hợp lệ, policy lỗi: ROLLBACK.

INSERT INTO tenant_role_assignments
  (tenant_id, user_id, role_code, granted_by, granted_at)
VALUES
  (:tenant_id, :target_user_id, :new_role_code,
   :authenticated_admin_id, CURRENT_TIMESTAMP);

UPDATE tenant_memberships
SET role_version = role_version + 1
WHERE tenant_id = :tenant_id AND user_id = :target_user_id;

-- Ghi audit/outbox bền vững trong transaction nếu yêu cầu.
COMMIT;
```

Đây là **chuỗi SQL kèm các bước policy minh họa**, không phải script tự vận hành an toàn: **chỉ INSERT nếu toàn bộ kiểm tra trước đó đã PASS**. Nếu membership không tồn tại hoặc không active, phải rollback. Phải bảo đảm tất cả writers (bao gồm admin API, sync worker, migration, restore) dùng cùng cơ chế khóa/ràng buộc. Với constraint global hoặc role cấp qua group/IdP, khóa một hàng membership ở tenant **chưa đủ**; cần serialization theo principal/phạm vi global hoặc cơ chế bảo toàn bất biến tương ứng.

### 6.3. Vì sao SQL CHECK đơn giản không đủ?

Một `CHECK (role_code <> 'payment_approver')` trên **một hàng** không thể biết hàng khác của cùng user đã mang `payment_preparer`. SSD là ràng buộc **giữa nhiều assignment**, đôi khi qua kế thừa role và nhóm, nên thường cần transaction được serialize, trigger bảo vệ, dịch vụ cấp quyền tập trung hoặc một mô hình dữ liệu cho phép dùng ràng buộc mạnh phù hợp.

**Không bỏ qua kiểm tra ở database chỉ vì UI đã ẩn role xung đột.** Client có thể gọi API trực tiếp, nhiều quản trị viên có thể cấp quyền cùng lúc, và job đồng bộ ngoài UI có thể thay đổi role.

## 7. TypeScript: kiểm tra SSD trước khi cấp role

Ví dụ sau dùng tập role tiền định và hai constraint:

- `PAYMENT_MAKER_CHECKER`: không đồng thời giữ role tạo và duyệt payment.
- `APPROVAL_AUDIT_INDEPENDENCE`: không đồng thời giữ role duyệt và kiểm toán payment.

Một role `senior_approver` **kế thừa** `payment_approver`, vì vậy cũng xung đột với `payment_preparer`. Hàm kiểm tra được thiết kế như **PDP thuần**: nhận dữ liệu đã xác minh, trả `PERMIT` hoặc `DENY` và không tự ghi database.

### 7.1. Khai báo role và ràng buộc

```ts
type Role =
  | "payment_reader"
  | "payment_preparer"
  | "payment_approver"
  | "payment_auditor"
  | "senior_approver";

type SsdConstraint = Readonly<{
  id: string;
  roles: readonly Role[];
  maxAssigned: number;
}>;

const ROLE_INHERITS: Readonly<Record<Role, readonly Role[]>> = {
  payment_reader: [],
  payment_preparer: ["payment_reader"],
  payment_approver: ["payment_reader"],
  payment_auditor: ["payment_reader"],
  senior_approver: ["payment_approver"],
};

const TENANT_SSD: readonly SsdConstraint[] = [
  {
    id: "PAYMENT_MAKER_CHECKER",
    roles: ["payment_preparer", "payment_approver"],
    maxAssigned: 1,
  },
  {
    id: "APPROVAL_AUDIT_INDEPENDENCE",
    roles: ["payment_approver", "payment_auditor"],
    maxAssigned: 1,
  },
];

type Decision =
  | { effect: "PERMIT" }
  | { effect: "DENY"; reason: string };

function effectiveRoles(assignedRoles: readonly Role[]): Set<Role> {
  const result = new Set<Role>();
  const visit = (role: Role): void => {
    // Không chấp nhận role runtime nằm ngoài catalog tin cậy.
    if (!Object.prototype.hasOwnProperty.call(ROLE_INHERITS, role)) {
      throw new Error("UNKNOWN_ROLE");
    }
    if (result.has(role)) return;
    result.add(role);
    for (const inherited of ROLE_INHERITS[role]) visit(inherited);
  };
  assignedRoles.forEach(visit);
  return result;
}

function evaluateStaticSeparation(assignedRoles: readonly Role[]): Decision {
  let effective: Set<Role>;
  try {
    effective = effectiveRoles(assignedRoles);
  } catch {
    return { effect: "DENY", reason: "UNKNOWN_ROLE_OR_POLICY" };
  }

  for (const constraint of TENANT_SSD) {
    // Các role mà user thực sự có, kể cả kế thừa.
    const count = constraint.roles.filter(r => effective.has(r)).length;
    if (count > constraint.maxAssigned) {
      return {
        effect: "DENY",
        reason: "SSD_CONFLICT:" + constraint.id,
      };
    }
  }
  return { effect: "PERMIT" };
}
```

**Lưu ý thiết kế:** `ROLE_INHERITS` được coi là cấu hình đã qua review. Khi phát hành policy, phải kiểm tra **không có chu kỳ kế thừa sai**, danh mục role tồn tại và toàn bộ SSD constraint hợp lệ. Hàm có `Set` tránh đệ quy vô hạn khi đọc cấu hình bị lỗi, nhưng không nên xem việc tự bỏ qua chu kỳ là cách chấp nhận một policy sai; policy không hợp lệ phải bị từ chối khi publish.

### 7.2. Kiểm tra cấp role của admin

Trong ví dụ, admin có một danh sách role **được phép gán** theo từng tenant, được lấy từ nguồn quản trị có thẩm quyền. Chính sách bổ sung cấm tự gán role và yêu cầu MFA mới trong 5 phút.

```ts
type RoleGrantAuthority = Readonly<{
  tenantId: string;
  active: boolean;
  grantableRoles: readonly Role[];
}>;

type AdminActor = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  verifiedMfaAtMs: number | null;
  grantAuthorities: readonly RoleGrantAuthority[];
}>;

type TargetMembership = Readonly<{
  userId: string;
  tenantId: string;
  active: boolean;
  roleVersion: number;
  assignedRoles: readonly Role[];
}>;

type GrantRequest = Readonly<{
  tenantId: string;
  targetUserId: string;
  requestedRole: Role;
  expectedRoleVersion: number;
  nowMs: number;
}>;

function freshMfa(atMs: number | null, nowMs: number): boolean {
  return atMs !== null && Number.isFinite(atMs) &&
    Number.isFinite(nowMs) && atMs <= nowMs &&
    nowMs - atMs <= 5 * 60_000;
}

function authorizeRoleGrant(
  actor: AdminActor | null,
  target: TargetMembership | null,
  request: GrantRequest,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!actor?.authenticated || !actor.active) return deny("INVALID_ADMIN");
  if (!target?.active) return deny("INACTIVE_TARGET");
  if (target.tenantId !== request.tenantId ||
      target.userId !== request.targetUserId) {
    return deny("TARGET_SCOPE_MISMATCH");
  }
  if (actor.id === target.userId) return deny("SELF_GRANT_FORBIDDEN");
  if (!Number.isSafeInteger(target.roleVersion) ||
      target.roleVersion < 0 ||
      target.roleVersion !== request.expectedRoleVersion) {
    return deny("STALE_ROLE_VERSION");
  }

  const authority = actor.grantAuthorities.find(a =>
    a.active && a.tenantId === target.tenantId &&
    a.grantableRoles.includes(request.requestedRole)
  );
  if (!authority) return deny("ROLE_GRANT_NOT_AUTHORIZED");
  if (!freshMfa(actor.verifiedMfaAtMs, request.nowMs)) {
    return deny("FRESH_MFA_REQUIRED");
  }
  if (target.assignedRoles.includes(request.requestedRole)) {
    return deny("ROLE_ALREADY_ASSIGNED");
  }

  // Quan trọng: chỉ tính role của đúng membership trong tenant,
  // rồi tính tiếp toàn bộ role kế thừa của tập đề xuất.
  return evaluateStaticSeparation([
    ...target.assignedRoles,
    request.requestedRole,
  ]);
}
```

Ở production, việc gán role phải kiểm tra **policy version**, trạng thái user và quyền admin hiện hành từ **PIP/IAM**. `grantAuthorities` là thông tin server xác minh, **không** phải field `grantableRoles` client được tự gửi. `TargetMembership` phải được đọc trong transaction bảo đảm nhất quán; không dùng bản snapshot lấy lúc người quản trị mở trang.

### 7.3. Kiểm thử trực tiếp bộ policy

```ts
const t0 = Date.parse("2026-11-28T03:00:00Z");
const actor: AdminActor = {
  id: "admin_1", authenticated: true, active: true,
  verifiedMfaAtMs: t0 - 60_000,
  grantAuthorities: [{
    tenantId: "T1", active: true,
    grantableRoles: [
      "payment_reader", "payment_preparer", "payment_approver",
      "payment_auditor", "senior_approver",
    ],
  }],
};
const target: TargetMembership = {
  userId: "usr_lan", tenantId: "T1", active: true,
  roleVersion: 8, assignedRoles: ["payment_preparer"],
};
const request: GrantRequest = {
  tenantId: "T1", targetUserId: "usr_lan",
  requestedRole: "payment_approver",
  expectedRoleVersion: 8, nowMs: t0,
};

authorizeRoleGrant(actor, target, request);
// DENY: SSD_CONFLICT:PAYMENT_MAKER_CHECKER.

authorizeRoleGrant(actor, target, {
  ...request, requestedRole: "senior_approver",
});
// DENY: role senior_approver kế thừa payment_approver.

authorizeRoleGrant(actor, target, {
  ...request, requestedRole: "payment_auditor",
});
// PERMIT theo hai constraint minh họa: preparer + auditor không xung đột.

authorizeRoleGrant(actor, { ...target, tenantId: "T2" }, {
  ...request, tenantId: "T2", requestedRole: "payment_auditor",
});
// DENY: ROLE_GRANT_NOT_AUTHORIZED (actor chỉ được quản trị T1).

authorizeRoleGrant(actor, target, {
  ...request, requestedRole: "payment_auditor",
  expectedRoleVersion: 7,
});
// DENY: STALE_ROLE_VERSION.
```

Khi user chuyển từ `payment_preparer` sang `payment_approver`, quy trình phải **gỡ role cũ và kiểm tra tập role kết quả trước khi gán role mới**, tốt nhất trong một transaction. Không được gán role mới trước rồi “sẽ gỡ role cũ sau” nếu chính sách đòi SSD không bị vi phạm tại bất kỳ trạng thái đã commit nào.

## 8. PEP ở server và ràng buộc khi commit

Role assignment là một **operation quản trị đặc quyền**, ví dụ `role:assign`. Một API an toàn cần phân biệt ba quyết định:

1. **Actor authorization:** admin có quyền gán **role được yêu cầu** cho **target trong tenant** không?
2. **SSD:** tập role dự kiến của target có thỏa tất cả constraint trong scope đó không?
3. **Persistence consistency:** trạng thái target, policy và actor authorization có còn hợp lệ tại thời điểm commit không?

### 8.1. Pseudocode cho endpoint cấp role

```ts
// Pseudocode: framework, DB, IAM, audit và parser được triển khai riêng.
app.post("/tenants/:tenantId/members/:userId/roles", requireAuth,
  async (req, res) => {
    const requestedRole = parseKnownRole(req.body?.role);
    const expectedVersion = req.body?.expectedRoleVersion;
    if (!requestedRole ||
        !Number.isSafeInteger(expectedVersion) || expectedVersion < 0) {
      return res.sendStatus(400);
    }

    try {
      const outcome = await database.transaction(async tx => {
        // Khóa membership tại (tenant, target) để serialize mọi writer.
        const target = await tx.lockMembership(
          req.params.tenantId, req.params.userId
        );
        if (!target) return { status: "NOT_FOUND" };

        const actor = await iam.currentVerifiedRoleAdmin(
          req.auth.subjectId, req.auth.sessionId, tx
        );
        const decision = authorizeRoleGrant(actor, target, {
          tenantId: target.tenantId,
          targetUserId: target.userId,
          requestedRole,
          expectedRoleVersion: expectedVersion,
          nowMs: Date.now(),
        });
        if (decision.effect !== "PERMIT") {
          return { status: "DENIED" };
        }

        // Cùng policy/version được khóa hoặc xác nhận còn hiệu lực.
        await tx.assertCurrentSsdPolicyAndActorGrant(actor, target);
        await tx.insertRoleAssignment({
          tenantId: target.tenantId,
          userId: target.userId,
          role: requestedRole,
          grantedBy: actor!.id,
        });
        await tx.incrementRoleVersion(target);
        await tx.appendAuditOutbox({
          action: "role:assign",
          actorId: actor!.id,
          tenantId: target.tenantId,
          targetId: target.userId,
          role: requestedRole,
        });
        return { status: "COMMITTED" };
      });

      if (outcome.status === "NOT_FOUND") return res.sendStatus(404);
      if (outcome.status === "DENIED") return res.sendStatus(403);
      return res.sendStatus(204);
    } catch (err) {
      reportRoleGrantFailure(err);
      return res.sendStatus(503); // Không cấp role khi không kiểm tra được.
    }
  });
```

Đây là **mã giả tích hợp**, không phải code chạy độc lập. Một repository thực phải bảo đảm các thao tác `lockMembership`, `insertRoleAssignment` và cập nhật version **cùng transaction**; nếu kiểm tra policy/actor grant lỗi thì rollback. Cần kiểm soát phân phối policy và quyền admin theo **consistency contract**, không dựa vào một assertion chỉ có tên hay một cache không thể phát hiện thu hồi.

**Audit bắt buộc** nên gắn với commit qua transaction/outbox hoặc cơ chế bền vững tương đương; nếu đã ghi role rồi audit thất bại, trả HTTP lỗi không tự hủy thay đổi. Với thao tác retry hoặc hai admin cùng gửi, cần thiết kế idempotency/concurrency và log trạng thái thực tế.

### 8.2. Không kiểm tra SSD chỉ ở frontend

Các nút “không chọn được vai trò xung đột” trong UI giúp user tránh thao tác sai. Nhưng backend phải tự kiểm tra vì client có thể:

- Gọi trực tiếp API bằng HTTP, GraphQL hoặc RPC.
- Sửa request body thêm `role=payment_approver`.
- Dùng tab cũ sau khi role hiện hành thay đổi.
- Gửi hai request cấp role đồng thời.
- Sử dụng bulk import hoặc directory sync bỏ qua form quản trị.

Một middleware chỉ kiểm tra `isAdmin` cũng chưa đủ: admin có thể được cấp quyền quản lý role ở `T1` nhưng không ở `T2`, hoặc chỉ được gán `payment_reader` chứ không được gán `senior_approver`.

## 9. SSD không thay thế authorization theo action, object và context

Một người có một tập role hợp lệ theo SSD **không tự được phép** làm mọi hành động do role đó mang lại. Cần đánh giá đầy đủ:

```text
authorize(subject, action, resource, context)
  subject được xác thực và còn active
  AND permission action trong đúng tenant
  AND resource thuộc phạm vi được phép
  AND trạng thái resource hợp lệ
  AND điều kiện SoD theo giao dịch đạt
  AND các điều kiện ABAC/ACL/MFA khác đạt
  -> PERMIT; ngược lại DENY
```

### 9.1. Ví dụ: phê duyệt payment còn cần người khác lập

```ts
// Pseudocode đánh giá một payment cụ thể, ngoài SSD ở thời điểm cấp role.
function authorizePaymentApproval(
  actor: { id: string; active: boolean; tenantId: string;
           effectiveRoles: readonly string[] },
  payment: { id: string; tenantId: string; createdBy: string;
             status: "draft" | "pending" | "approved" },
): Decision {
  if (!actor.active || actor.tenantId !== payment.tenantId) {
    return { effect: "DENY", reason: "TENANT_OR_ACTOR_INVALID" };
  }
  if (!actor.effectiveRoles.includes("payment_approver")) {
    return { effect: "DENY", reason: "APPROVE_PERMISSION_MISSING" };
  }
  if (payment.status !== "pending") {
    return { effect: "DENY", reason: "PAYMENT_NOT_PENDING" };
  }
  if (payment.createdBy === actor.id) {
    return { effect: "DENY", reason: "SELF_APPROVAL_FORBIDDEN" };
  }
  return { effect: "PERMIT" };
}
```

Role và payment phải được lấy từ nguồn **server tin cậy**. Nếu có impersonation hoặc tài khoản thay thế, phải quy chiếu đến **actor chịu trách nhiệm thực**, không chỉ so sánh chuỗi user ID mà attacker có thể tự khai. Lệnh duyệt phải cập nhật có điều kiện theo tenant, status, version và rule creator; nếu tài nguyên đổi giữa check và commit, phải ngăn **TOCTOU**.

### 9.2. Quyền theo tenant và quyền cấp đối tượng

SSD ví dụ được áp ở `T1`, nên một approver không tự có quyền approve payment `T2`. Ngay trong `T1`, approver có thể chỉ được duyệt giao dịch thuộc bộ phận/quy mô/loại tiền được phân quyền. Chính sách **ABAC và object-level** vẫn kiểm tra thuộc tính của payment, ngữ cảnh, hạn mức, MFA và workflow.

### 9.3. Tài khoản quản trị và service account vẫn phải có giới hạn

Nếu platform admin hoặc service account được quyền gọi thẳng `payments.approve()` mà không kiểm tra người tạo/duyệt, SSD của user trở nên vô nghĩa. Mọi đường thực thi có thể đưa giao dịch tới trạng thái `approved` phải có PEP tương ứng, kể cả job, webhook, migration có tác động nghiệp vụ và support tooling.

## 10. Quản lý vòng đời và audit SSD

### 10.1. Khi cấp mới, đổi hoặc gỡ role

| Sự kiện | Kiểm soát bắt buộc |
| --- | --- |
| Gán role mới cho user | Kiểm tra authority, scope, tập role dự kiến, hierarchy closure, SSD |
| Chuyển từ role cũ sang role mới | Gỡ và gán **nguyên tử** theo policy, không để trạng thái xung đột đã commit |
| Thêm role qua group/IdP | Reconcile role hiệu lực và constraint trước khi áp grant |
| Sửa role hierarchy | Mô phỏng role hiệu lực của tất cả user bị ảnh hưởng; từ chối publish nếu tạo vi phạm |
| Sửa role–permission mapping | Đánh giá liệu permission mới phá mục tiêu phân tách nhiệm vụ dù tên role không đổi |
| Sửa SSD policy | Version, review, đánh giá tác động tới grant đã tồn tại, migration rõ |
| User rời tenant | Thu hồi membership/role, đồng bộ token/cache/worker phù hợp |
| Break-glass hoặc delegation | Policy riêng có scope, hạn dùng, approval/audit; không cho bỏ qua SSD mặc định |

Một thay đổi policy có thể biến hai role vốn hợp lệ thành **xung đột** dù không ai gán role mới. Vì vậy **kiểm tra chỉ lúc gán role là chưa đủ**: cần pre-publish validation, migration cho assignment hiện tại và audit nhất quán.

### 10.2. Revocation, cache và thời gian hiệu lực

Nếu Lan được chuyển khỏi `payment_preparer` và cấp `payment_approver`, access token hoặc cache chứa role cũ phải được xử lý theo yêu cầu độ tươi. Ngược lại, không được dựa vào cache thiếu role `payment_preparer` để cho phép gán `payment_approver` khi store đã cấp role thứ nhất.

Cache decision cho role assignment cần xét target, tenant, tập role/version, hierarchy/SSD policy version và authority của actor. Với action rủi ro cao, nếu không thể xác minh grant hoặc policy hiện hành, **fail closed**; không tự áp chính sách cũ nới lỏng hơn khi service policy lỗi.

### 10.3. Audit lý do chặn cấp quyền

```json
{
  "event": "authorization.role_assignment_decision",
  "requestId": "req_813",
  "actorId": "admin_1",
  "targetUserId": "usr_lan",
  "tenantId": "T1",
  "action": "role:assign",
  "requestedRole": "senior_approver",
  "currentRoles": ["payment_preparer"],
  "effectiveConflictRole": "payment_approver",
  "constraintId": "PAYMENT_MAKER_CHECKER",
  "policyVersion": "ssd-v3",
  "decision": "DENY",
  "enforcement": "NO_GRANT"
}
```

Log nên thể hiện actor thật, target, tenant, role hiện tại và đề xuất, constraint bị vi phạm, phiên bản policy và kết quả **thực thi trong database**. Hạn chế dữ liệu cá nhân, không ghi access token, MFA secret hay thông tin ngoài phạm vi cần audit. Sự kiện `DENY` không nên tiết lộ toàn bộ cấu trúc role/hierarchy cho client không có thẩm quyền.

### 10.4. Kiểm toán cả các grant đã tồn tại

Định kỳ kiểm tra:

- Mỗi user có bao nhiêu role trực tiếp và role kế thừa trong từng scope.
- Có trường hợp nào vượt `maxAssigned` hoặc grant được cấp qua group/sync chưa được tính hay không.
- Một người có nhiều tài khoản nhưng thực chất giữ hai nhiệm vụ xung đột không.
- Role `superuser` hoặc dịch vụ có permission tương đương cả hai vai trò mà SSD không phát hiện.
- Policy mới, hierarchy mới, tenant migration hay restore có làm mất ranh giới SoD không.
- Lịch sử maker/checker trên giao dịch thực tế có đúng **hai actor độc lập** không.

## 11. Ma trận kiểm thử Static separation of duties

Để chứng minh SSD hoạt động, phải test **cả PDP và thay đổi role thật sau transaction**. Không chỉ assert API trả `403`; cần xác nhận database **không chứa tổ hợp role bị cấm** sau mọi yêu cầu hoặc race.

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Gán role đầu tiên | User `T1` chưa có role, thêm `payment_preparer` | **PERMIT** nếu actor có quyền |
| Gán maker rồi checker | Đang có `payment_preparer`, thêm `payment_approver` | **DENY** |
| Gán checker rồi maker | Đang có `payment_approver`, thêm `payment_preparer` | **DENY** |
| Gán reader với maker | Đang có `payment_preparer`, thêm `payment_reader` | **PERMIT** nếu policy khác đạt |
| Approver và auditor | Có `payment_approver`, thêm `payment_auditor` | **DENY** |
| Preparer và auditor | Có `payment_preparer`, thêm `payment_auditor` | **PERMIT** theo constraint minh họa |
| Vai trò kế thừa | Có `payment_preparer`, thêm `senior_approver` | **DENY**, role hiệu lực chứa approver |
| Kế thừa thay đổi | Thêm cạnh `senior_approver → approver` cho các user đã có maker | Phát hiện vi phạm trước publish |
| Group mapping mới | Group IdP cấp approver cho user có maker | Không áp role hiệu lực trái SSD |
| Role tên mới tương đương | Role mới có permission approve nhưng không nằm trong nhóm SSD | Review policy phát hiện đường cấp quyền tương đương |
| Hai tenant độc lập | Preparer ở T1, approver ở T2 | Có thể hợp lệ nếu SSD chỉ tenant-scoped |
| Constraint global | Cùng user có role xung đột trên hai tenant dưới global rule | **DENY** nếu policy global quy định |
| Self-grant | Admin gán role cho chính mình | **DENY** theo rule quản trị minh họa |
| Admin sai tenant | Admin T1 cấp role cho target T2 | **DENY** |
| Admin thiếu quyền cấp role | Actor viewer gọi API role assignment | **DENY** |
| MFA hết độ mới | Admin có quyền nhưng MFA quá hạn | **DENY/step-up**, không grant |
| User inactive | Target không còn active | **DENY** |
| Role đã được gán | Thêm duplicate role | Không tạo duplicate; contract xử lý rõ |
| Version role sai | Client gửi version cũ | Không ghi đè thay đổi mới |
| Hai admin đồng thời | Một người gán maker, người kia gán checker | Tối đa một giao dịch commit, không vi phạm SSD |
| Khác HTTP entry point | GraphQL/bulk/API cũ cấp role | Không bỏ qua SSD |
| SCIM/directory sync | External group thêm role xung đột | Không materialize grant trái policy |
| Rollback giữa transaction | Lỗi sau INSERT trước COMMIT | Không còn grant bán phần |
| Gỡ maker rồi gán checker | Chuyển role trong transaction đúng policy | **PERMIT**, không có state đã commit trái SSD |
| DSD không thay SSD | User có hai assigned roles nhưng chỉ bật một | Vẫn **DENY** nếu chính sách là SSD |
| Tự duyệt giao dịch | Payment do chính actor tạo dù role hợp lệ | **DENY** theo rule transaction SoD |
| Hai account cùng một người | Một account maker, account kia checker | Phải áp identity-linkage policy nếu yêu cầu hai người thật |
| Service account bypass | Worker duyệt mà không kiểm tra creator/authorization | Integration test phát hiện đường bỏ PEP |
| Platform admin bypass | Dùng role admin làm `allowAll` | **DENY** khi không có exception được quản trị riêng |
| Cache role stale | Cache không thấy maker đang hiệu lực | Không cấp checker dựa trên cache lỗi thời |
| PDP/PIP lỗi | Không đọc được current roles/hierarchy | **Fail closed**, không cấp role |
| Policy không hợp lệ | Cycle hierarchy, role lạ, constraint sai | Chặn publish hoặc **DENY** khi runtime |
| Audit bắt buộc lỗi | Không bảo đảm ghi sự kiện cấp role | Không commit trái contract; durable outbox |
| Cross-tenant object | Approver T1 gọi approve payment T2 | **DENY** |
| TOCTOU ở payment | Payment đổi trạng thái sau authorization | Conditional update chặn commit sai |

**Unit test** kiểm tra constraint groups, hierarchy closure, actor authority, tenant và policy version. **Integration test** phải chạy song song hai request cấp role, kiểm tra DB sau commit, các luồng GraphQL/SCIM/worker, revoke/cache và API nghiệp vụ; không được chỉ dựa vào mock trong UI.

### Bài tập thực hành

Tại tenant `T1` có các constraint:

```text
SSD_1: {payment_preparer, payment_approver}, maxAssigned = 1
SSD_2: {payment_approver, payment_auditor}, maxAssigned = 1

senior_approver inherits payment_approver
```

Lan đang có `payment_preparer`, Bình có `payment_approver`, An có `payment_auditor`. Admin hợp lệ ở `T1` yêu cầu:

1. Gán `payment_auditor` cho Lan.
2. Gán `senior_approver` cho Lan.
3. Gán `payment_auditor` cho Bình.
4. Gán `payment_preparer` cho An.
5. Gán `payment_approver` cho Lan ở tenant `T2`, nơi Lan chưa có role nào và admin khác có thẩm quyền thực hiện.
6. Chấp nhận một yêu cầu duyệt payment do chính Bình tạo nếu Bình hiện có role `payment_approver`.

**Đáp án và giải thích:** (1) **Có thể PERMIT** theo hai SSD group vì `preparer` không xung đột với `auditor`; vẫn cần actor authorization. (2) **DENY** vì `senior_approver` kế thừa `payment_approver`, xung đột với `preparer`. (3) **DENY** theo SSD_2. (4) **Có thể PERMIT** theo hai constraint minh họa vì `auditor` không xung đột với `preparer`. (5) **Có thể PERMIT** nếu SSD chỉ có scope tenant và `T2` độc lập; nếu có global SSD thì phải xét thêm. (6) **DENY** theo **transaction SoD** nếu chính sách cấm tự duyệt: role approver hợp lệ không cho phép duyệt payment do chính mình tạo.

## 12. Ghi nhớ

- **SSD bảo vệ tập role được gán**, không chỉ những role đang hoạt động trong một session. Khi thêm role xung đột phải **từ chối trước khi commit**.
- **DSD kiểm soát role được kích hoạt**, còn quy tắc **hai người khác nhau trên một giao dịch** thuộc kiểm tra nghiệp vụ theo resource/lịch sử; ba lớp có thể bổ sung nhau.
- **Constraint phải khai báo tập role, cardinality và scope**. Hãy tính **role kế thừa**, role cấp qua group và mọi kênh gán quyền; role đổi tên hoặc được thêm permission mới cũng cần review.
- **RBAC là quyền nền; ABAC, object-level và tenant boundary vẫn bắt buộc** khi thực hiện action. SSD không thay thế kiểm tra người tạo/duyệt, trạng thái, MFA hay hạn mức.
- **Cấp/gỡ role cần được serialize trong transaction**, có version/fence, deny-by-default và audit; hai request đồng thời không được tạo ra tổ hợp role bị cấm.
- **Policy lifecycle, cache, service account, admin và tài khoản thay thế** đều có thể làm mất hiệu lực SSD nếu không được kiểm soát; cần kiểm thử các đường truy cập thật và kiểm toán định kỳ.
