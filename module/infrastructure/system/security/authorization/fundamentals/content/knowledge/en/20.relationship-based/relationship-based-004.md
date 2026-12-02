# Manager relationship — Phân quyền theo quan hệ quản lý trong ReBAC

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **manager relationship** là một **quan hệ giữa các chủ thể** trong mô hình Relationship-Based Access Control (ReBAC), khác với role `manager` trong RBAC.
2. Phân biệt **quản lý trực tiếp**, **quản lý gián tiếp qua chuỗi báo cáo**, **quản lý theo chức năng** và **người được ủy quyền**, đồng thời biết vì sao không nên mặc định mọi quan hệ đều có thể kế thừa.
3. Xây dựng policy từ **subject – action – resource – context** kết hợp vai trò, quan hệ quản lý, tenant, trạng thái đối tượng, hạn mức và **separation of duties (SoD)**.
4. Biểu diễn quan hệ quản lý dưới dạng dữ liệu có hiệu lực/thời hạn, tra cứu tại server, tránh **cross-tenant access**, vòng lặp cây tổ chức, cache lỗi thời và **BOLA/BFLA**.
5. Thiết kế điểm thực thi PEP, truy vấn SQL, ví dụ TypeScript, audit và kiểm thử cho yêu cầu đọc/duyệt tài nguyên của nhân viên thuộc phạm vi quản lý.

## 1. Manager relationship là gì?

Trong hệ thống nhân sự hoặc quản lý chi phí, **manager relationship** cho biết **ai đang quản lý ai** hoặc **ai được giao quyền quản lý một phạm vi cụ thể**. Quan hệ này là một phần của dữ liệu tổ chức, không đơn thuần là một nhãn role.

Giả sử tenant `T-A` có:

~~~text
Giám đốc Hà
└── Trưởng nhóm Lan
    ├── Nhân viên Minh
    └── Nhân viên An

Tenant T-B:
└── Trưởng nhóm Bình
    └── Nhân viên Hoa
~~~

Tại `T-A`, Lan là **manager trực tiếp** của Minh và An; Hà là **manager trực tiếp** của Lan và **manager gián tiếp** của Minh, An. Bình ở `T-B` không có quan hệ quyền gì trên người hoặc tài liệu của `T-A` chỉ vì cũng có chức danh trưởng nhóm.

Một rule có thể cho phép:

> Manager được xem yêu cầu nghỉ phép của **nhân viên báo cáo trực tiếp** trong đúng tenant.

Nhưng rule khác có thể yêu cầu:

> Giám đốc được xem thống kê tổng hợp từ các cấp dưới gián tiếp, **không được tự duyệt tất cả đơn của cấp dưới mọi cấp**.

Hai rule dùng **các quan hệ khác nhau**. Do đó, cần mô tả quan hệ chính xác trước khi viết policy.

### Quan hệ không đồng nghĩa cấp mọi permission

Một bản ghi `managerOf(Lan, Minh)` có thể là **điều kiện** để Lan:

- Xem tiến độ công việc của Minh.
- Duyệt đơn nghỉ phép nếu Lan có role/permission `leave.approve`.
- Xem một số dữ liệu nhân sự của Minh khi mục đích và role đáp ứng policy.

Nó **không tự động** cho Lan đọc lương, đổi tài khoản ngân hàng, chuyển tenant, cấp role quản trị hoặc xem mọi tài liệu cá nhân của Minh.

Trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, trọng tâm luôn là: **xác thực ai đang gọi** trước; sau đó **quyết định được làm action nào trên resource nào trong context nào**; cuối cùng **PEP tại server phải thực thi quyết định**.

## 2. Manager relationship khác role “manager” ở điểm nào?

| Khía cạnh | Role `manager` (RBAC) | Quan hệ `managerOf` (ReBAC) |
| --- | --- | --- |
| Trả lời câu hỏi | Người dùng được yêu cầu loại action gì? | Người dùng quản lý **người hoặc phạm vi nào**? |
| Ví dụ | Lan có permission `expense.managerApprove` | Lan quản lý trực tiếp Minh tại `T-A` |
| Phạm vi | Định nghĩa chức năng, gán theo tenant/scope | Cạnh/quan hệ cụ thể, có tenant và thời hạn |
| Dữ liệu thay đổi | Đổi role/permission/assignment | Nhân viên chuyển bộ phận, manager nghỉ việc, thay sơ đồ tổ chức |
| Rủi ro nếu chỉ dùng một mình | Manager có thể duyệt mọi đơn cùng tenant | Người là manager nhưng chưa được cấp permission action vẫn gọi được chức năng |
| Cách kết hợp | Điều kiện cần cho action | Điều kiện đối tượng phải thuộc phạm vi quản lý |

Ví dụ Lan có role `manager` tại `T-A`, còn Bình có role `manager` tại `T-B`. Cả hai cùng sở hữu permission `expense.managerApprove`, nhưng **Lan chỉ có thể duyệt đơn nằm trong quan hệ quản lý mà policy cho phép**. Nếu cùng tenant có hai nhóm độc lập, Lan cũng không thể mặc nhiên duyệt đơn của nhóm kia.

Một policy thường biểu diễn:

~~~text
canManagerApprove(expense, actor) =
  authenticated(actor)
  AND activeMembership(actor, expense.tenantId)
  AND roleGrants(actor, expense.tenantId, expense.managerApprove)
  AND directManagerOf(actor, expense.employeeId, expense.tenantId)
  AND expense.status == pending
  AND expense.createdBy != actor.id
  AND amountWithinApprovedLimit(actor, expense)
  AND obligationsSatisfied
~~~

**Có cùng chức danh trong tổ chức không chứng minh có quan hệ trực tiếp với resource.** Ngược lại, một quan hệ quản lý được lưu trong HRIS không tự cấp permission `expense.managerApprove` nếu người quản lý bị suspended hoặc permission này chưa được gán.

## 3. Những loại quan hệ quản lý thường gặp

| Loại quan hệ | Ngữ nghĩa | Ví dụ policy thích hợp |
| --- | --- | --- |
| **Direct/line manager** | Người báo cáo trực tiếp cho một manager | Duyệt nghỉ phép cấp một |
| **Indirect/ancestor manager** | Manager nằm ở cấp trên trong chuỗi báo cáo | Xem dashboard tổng hợp của đơn vị |
| **Functional/dotted-line manager** | Quản lý về chuyên môn hoặc dự án, không nhất thiết là người báo cáo hành chính | Review tiến độ công việc chuyên môn |
| **Project lead** | Dẫn dắt một project mà subject tham gia | Sửa task trong project, không tự đọc hồ sơ nhân sự |
| **Acting/delegated manager** | Được ủy quyền thay manager khác trong phạm vi/thời gian cụ thể | Duyệt một số yêu cầu khi manager đi vắng |
| **Organizational administrator** | Quản trị tổ chức/quy trình, không nhất thiết là line manager | Sửa sơ đồ quan hệ theo policy riêng |

### Direct và indirect phải được phân biệt

~~~mermaid
flowchart TD
    H["Hà — director, T-A"] -->|direct manager| L["Lan — manager, T-A"]
    L -->|direct manager| M["Minh — employee, T-A"]
    L -->|direct manager| A["An — employee, T-A"]
    B["Bình — manager, T-B"] -->|direct manager| O["Hoa — employee, T-B"]
~~~

Nếu policy chỉ cấp cho **direct manager**, Hà **không tự động được duyệt** đơn của Minh. Hà chỉ được duyệt khi có rule cụ thể cho indirect manager, delegation hoặc permission đặc biệt với giới hạn hợp lệ.

**Transitive relationship** (tính bắc cầu) là lựa chọn của policy, không phải thuộc tính tự động của mọi quan hệ. Có thể cho hierarchy access ở dashboard nhưng cấm ở function approve.

### Một người có nhiều tuyến quản lý

Một nhân viên có thể:

- Báo cáo hành chính cho Lan.
- Báo cáo chuyên môn cho Hà.
- Thuộc project do một quản lý khác phụ trách.

Khi có nhiều cạnh, cần đặt **tên quan hệ** như `line_manager`, `functional_manager`, `project_lead`; policy `leave.approve` có thể chỉ chấp nhận `line_manager`, còn `task.review` có thể chấp nhận `project_lead`. Nếu dùng một nhãn `manager` chung cho tất cả, có nguy cơ mở quyền quá rộng.

## 4. Biểu diễn quan hệ quản lý dưới dạng graph

ReBAC mô hình hóa quyền dựa trên **các cạnh quan hệ** giữa subject và object (có thể là user, team, project hoặc tài liệu). Với quan hệ manager, một tuple minh họa:

~~~text
tenant:       T-A
subject:      user:lan
relation:     line_manager_of
object:       user:minh
effective:    2026-11-01 -> 2026-12-31
status:       active
source:       HRIS / workflow được ủy quyền
~~~

**Cạnh quan hệ là dữ liệu có vòng đời**, không phải lời khẳng định do người gọi API tự gửi. Một manager có thể thay đổi trong ngày, một nhân viên bị chuyển tenant hoặc một delegation hết hạn.

Ví dụ quan hệ khác:

~~~text
user:lan --line_manager_of--> user:minh
user:ha  --line_manager_of--> user:lan
user:minh --member_of-------> team:alpha
team:alpha --belongs_to-----> tenant:T-A
expense:E-101 --submitted_by-> user:minh
expense:E-101 --belongs_to----> tenant:T-A
~~~

Từ graph trên, policy có thể suy ra Lan là direct manager của nhân viên gửi expense `E-101` **nếu edge và tenant còn hiệu lực**. Nhưng không thể suy từ việc Minh ở team Alpha rằng Hà có permission `expense.managerApprove` nếu policy cấm quản lý gián tiếp duyệt.

### Resource thực cần gắn đúng nhân viên đích

Một request `POST /expenses/E-101/manager-approve` không được lấy `employeeId=minh` từ body rồi dùng để chứng minh Lan là manager. Server phải resolve `E-101.employeeId` từ database, rồi so với edge quản lý được xác minh.

~~~text
Sai:
  Client gửi { employeeId: "minh", managerId: "lan" }
  Server tin rằng Lan quản lý expense E-101.

Đúng:
  Server resolve E-101 -> employeeId thật từ DB.
  PIP resolve line_manager_of(Lan, employee thật) đúng tenant.
  PDP xét role, quan hệ, trạng thái, SoD và context.
~~~

## 5. Định nghĩa policy theo subject – action – resource – context

Giả sử một hệ thống chi phí nhiều tenant có yêu cầu nghiệp vụ:

1. Nhân viên có thể đọc expense của chính mình khi được cấp `expense.readOwn`.
2. Manager có `expense.readTeam` chỉ được đọc expense của **nhân viên trực tiếp**.
3. Manager có `expense.managerApprove` chỉ duyệt expense `pending` của nhân viên trực tiếp trong hạn mức và **không do chính manager tạo**.
4. Giám đốc có `expense.readOrgSummary` có thể xem dữ liệu **tổng hợp** của cấp dưới gián tiếp; không mặc định được đọc `bankAccount` hoặc duyệt đơn.
5. Admin nhân sự có thể cập nhật quan hệ manager qua `orgRelationship.manage` được kiểm soát, nhưng không vì thế tự được duyệt mọi expense.

### Permission và điều kiện bổ sung

| Action | Permission từ role | Relation bắt buộc | Context/ABAC |
| --- | --- | --- | --- |
| `expense.readOwn` | employee | `expense.employeeId == subject.id` | Đúng tenant, field masking |
| `expense.readTeam` | manager | `line_manager_of(actor, expense.employeeId)` | Chỉ trường được phép |
| `expense.managerApprove` | manager | Direct manager của nhân viên | Pending, không tự duyệt, hạn mức |
| `expense.readOrgSummary` | director | Có đường ancestor manager được cho phép | Chỉ số liệu tổng hợp, scope tenant |
| `expense.exportTeam` | manager có quyền export | Tập nhân viên thuộc phạm vi được phép | Chỉ cột và khoảng thời gian được duyệt |
| `orgRelationship.manage` | HR admin được ủy quyền | Quản trị edge cho đúng tenant | Approval, audit, SoD |

### Điều kiện nào phải áp cho mọi nhánh?

Một biểu thức nguy hiểm:

~~~text
SAI:
  isLineManager(subject, employee)
  OR hasGlobalManagerRole(subject)
  OR expense.tenantId == subject.selectedTenant
~~~

Nó tạo các nhánh `OR` có thể bỏ qua tenant, object ownership hoặc permission action.

Biểu thức đúng của policy minh họa:

~~~text
PERMIT expense.managerApprove IF
    authenticated(actor)
AND activeMembership(actor, expense.tenantId)
AND activeMembership(expense.employeeId, expense.tenantId)
AND roleGrants(actor, expense.tenantId, expense.managerApprove)
AND activeLineManagerEdge(
      tenant = expense.tenantId,
      manager = actor.id,
      report = expense.employeeId
    )
AND expense.status == pending
AND expense.createdBy != actor.id
AND expense.amountMinor <= verifiedApprovalLimit(actor, expense.currency)
AND allMandatoryObligationsSatisfied

ELSE: không thực thi.
~~~

Mọi thuộc tính cần thiết, kể cả `expense.tenantId`, `employeeId`, `amountMinor`, currency và trạng thái edge phải đến từ **nguồn tin cậy**. Nếu PIP không trả edge hoặc role, không được tự mặc định Permit.

### Quản lý trực tiếp không đồng nghĩa quyền truy cập dữ liệu nhạy cảm

Một manager đọc expense trong phạm vi nhóm có thể chỉ thấy `amount`, `merchant` và `status`, nhưng không được xem tài khoản ngân hàng hoặc ghi chú điều tra. **Field-level authorization** vẫn cần áp khi build response. Role/relationship đủ cho object không tự cấp tất cả các field.

## 6. Relationship dữ liệu phải có độ tin cậy và hiệu lực

Một cạnh `line_manager_of` nên có những thuộc tính:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `tenantId` | Tenant chứa quan hệ |
| `managerUserId` | Subject là người quản lý |
| `reportUserId` | Nhân viên được quản lý |
| `relationType` | Line manager, functional manager, acting manager... |
| `validFrom` / `validUntil` | Khoảng thời gian quan hệ có hiệu lực |
| `status` | Active, revoked, pending... |
| `source` | HRIS, quy trình phê duyệt hoặc admin được ủy quyền |
| `version` | Phiên bản để kiểm soát thay đổi và cache |
| `createdBy` / `approvedBy` | Ai thay đổi quan hệ và ai phê duyệt |

**Ghi chú:** một HRIS hoặc hệ thống tổ chức có thể là nguồn sự thật cho line manager; nhưng đối với acting manager có thể phải đọc từ **delegation service** riêng. Không dùng trường `managerId` trong form hoặc header không được xác minh làm căn cứ cấp quyền.

### Kiểm tra thời hạn

Một quan hệ được tạo trong quá khứ chưa chắc còn hợp lệ:

~~~text
line_manager_of(Lan, Minh, T-A)
validFrom = 2026-11-01
validUntil = 2026-12-01
status = active

Nếu now >= validUntil:
  quan hệ đã hết hiệu lực,
  không được Permit dựa trên cạnh này.
~~~

Nếu `validUntil` có thể null để biểu thị không ghi ngày kết thúc, vẫn phải kiểm tra `status=active`, thành viên còn thuộc tenant, tín hiệu thu hồi và policy freshness. *Không có ngày kết thúc* không có nghĩa cạnh được phép tồn tại vĩnh viễn sau khi người quản lý chuyển bộ phận.

### Quan hệ do ai được phép thay đổi?

Chỉnh sửa tuyến báo cáo có thể **gián tiếp cấp quyền xem/duyệt rất nhiều tài nguyên**. Vì thế `orgRelationship.manage` là một action nhạy cảm:

- Không cho user tự POST `managerUserId=attacker` để nhận quyền.
- Giới hạn admin được đổi edge **trong tenant và phạm vi tổ chức được ủy quyền**.
- Dùng approval/SoD khi thay đổi manager của bộ phận nhạy cảm.
- Kiểm tra người quản lý và nhân viên đều thuộc tenant và không vi phạm constraints.
- Ghi audit old/new manager, lý do, thời điểm, actor thực và phê duyệt.
- Invalidate cache/decision phụ thuộc edge đã thay đổi.

Đây là cách ngăn **privilege escalation qua sửa dữ liệu quan hệ**, ngay cả khi endpoint approve đã có kiểm tra ReBAC.

## 7. Sơ đồ luồng PEP – PDP – PIP cho manager relationship

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant R as Expense DB
    participant I as Membership + Manager PIP
    participant D as PDP
    C->>E: POST /expenses/E-101/manager-approve
    E->>E: Authenticate actor, action từ route
    E->>R: Resolve E-101 + tenant + employee + status
    R-->>E: Expense thật và version
    E->>I: Membership + direct manager edge trong tenant
    I-->>E: Roles + edge còn hiệu lực
    E->>D: Actor/action/expense/context
    D-->>E: Permit/Deny/Indeterminate + obligations
    alt Permit cuối cùng đáng tin
        E->>R: Conditional update + audit/outbox
        R-->>E: Succeeded hoặc Conflict
        E-->>C: Kết quả an toàn
    else Không có Permit hợp lệ
        E-->>C: Không thực thi action
    end
~~~

### Trách nhiệm của từng thành phần

- **PEP:** server/API hoặc command handler chặn action, không chỉ ẩn nút UI.
- **PDP:** kết hợp permission RBAC, ReBAC, tenant, ABAC, SoD và quyết định cuối cùng.
- **PIP:** nạp membership, reporting edges, trạng thái expense, hạn mức và context từ nguồn có thẩm quyền.
- **PAP:** quản lý policy, phiên bản, quyền quản trị edge và rollout.

Không cho frontend tự quyết định `isManager=true` rồi gửi PEP như một khẳng định tin cậy. Nếu dữ liệu từ HRIS chậm hoặc nguồn manager PIP lỗi, action nhạy cảm cần **fail closed**; có thể trả 503 hoặc lỗi phù hợp thay vì tự suy diễn manager bằng tên phòng ban.

## 8. SQL: mô hình quan hệ manager theo tenant

Ví dụ PostgreSQL đơn giản dùng **một dòng cho một quan hệ**. Đây là cấu trúc để học; cần điều chỉnh với schema, transaction và yêu cầu doanh nghiệp thực.

~~~sql
CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE manager_relationships (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    manager_user_id TEXT NOT NULL,
    report_user_id TEXT NOT NULL,
    relation_type TEXT NOT NULL
      CHECK (relation_type IN ('line_manager', 'functional_manager')),
    status TEXT NOT NULL
      CHECK (status IN ('active', 'revoked', 'pending')),
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 1,
    created_by TEXT NOT NULL,
    CHECK (manager_user_id <> report_user_id),
    CHECK (valid_until IS NULL OR valid_until > valid_from),
    FOREIGN KEY (manager_user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id),
    FOREIGN KEY (report_user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);

CREATE INDEX idx_manager_active_scope
ON manager_relationships
    (tenant_id, manager_user_id, relation_type,
     report_user_id, status, valid_from, valid_until);
~~~

Hai khóa ngoại ghép giúp cả manager và report **được tham chiếu trong cùng tenant**. Nhưng khóa ngoại **không bảo đảm membership đang active**, không chống chu trình quản lý và không ngăn nhiều dòng active trùng thời hạn. Cần bổ sung constraint/quy trình kiểm soát hoặc mô hình dùng current-edge và history riêng tùy nghiệp vụ.

### Kiểm tra quản lý trực tiếp

~~~sql
SELECT 1
FROM manager_relationships AS rel
JOIN tenant_memberships AS manager_m
  ON manager_m.user_id = rel.manager_user_id
 AND manager_m.tenant_id = rel.tenant_id
JOIN tenant_memberships AS report_m
  ON report_m.user_id = rel.report_user_id
 AND report_m.tenant_id = rel.tenant_id
WHERE rel.tenant_id = :verified_expense_tenant_id
  AND rel.manager_user_id = :authenticated_actor_id
  AND rel.report_user_id = :verified_expense_employee_id
  AND rel.relation_type = 'line_manager'
  AND rel.status = 'active'
  AND rel.valid_from <= CURRENT_TIMESTAMP
  AND (rel.valid_until IS NULL
       OR rel.valid_until > CURRENT_TIMESTAMP)
  AND manager_m.status = 'active'
  AND report_m.status = 'active'
LIMIT 1;
~~~

Kết quả này chứng minh **quan hệ trực tiếp** đang hợp lệ theo database. Nó **chưa cấp Permit** vì thiếu role/permission, trạng thái expense, SoD, hạn mức và obligations.

### Query nào dễ tạo lỗ hổng?

~~~sql
-- SAI: chỉ kiểm actor có một report ở bất kỳ đâu.
SELECT 1
FROM manager_relationships
WHERE manager_user_id = :actor_id
LIMIT 1;

-- SAI: tin tenant được client khai thay vì tenant resource.
SELECT 1
FROM manager_relationships
WHERE manager_user_id = :actor_id
  AND tenant_id = :client_supplied_tenant_id;
~~~

Một trong hai query này có thể cho manager được duyệt expense của **người không thuộc đội mình hoặc tenant khác**. Hãy lấy `expense.employeeId` và `expense.tenantId` từ bản ghi expense đã resolve, rồi liên kết đúng cạnh.

## 9. Quản lý gián tiếp: recursive query có chính sách rõ

Nếu nghiệp vụ cho phép director đọc **summary** của nhân viên cấp dưới nhiều tầng, cần tìm **ancestor manager** trong cây báo cáo. Đừng mặc định sử dụng kết quả này cho action `expense.managerApprove`.

### Ví dụ recursive CTE theo PostgreSQL

Đoạn sau lấy các cấp dưới theo **line manager**, trong đúng tenant, theo cạnh có hiệu lực. Mảng đường đi chống lặp và giới hạn cấp bảo vệ khỏi vòng lặp/cây sâu bất thường.

~~~sql
WITH RECURSIVE reports AS (
  -- Cấp báo cáo trực tiếp của người xem.
  SELECT rel.report_user_id AS employee_id,
         ARRAY[:authenticated_manager_id, rel.report_user_id]::text[]
           AS path,
         1 AS depth
  FROM manager_relationships AS rel
  JOIN tenant_memberships AS m
    ON m.user_id = rel.report_user_id
   AND m.tenant_id = rel.tenant_id
   AND m.status = 'active'
  WHERE rel.tenant_id = :verified_tenant_id
    AND rel.manager_user_id = :authenticated_manager_id
    AND rel.relation_type = 'line_manager'
    AND rel.status = 'active'
    AND rel.valid_from <= CURRENT_TIMESTAMP
    AND (rel.valid_until IS NULL
         OR rel.valid_until > CURRENT_TIMESTAMP)

  UNION ALL

  -- Mở rộng xuống một cấp; không đi qua node đã nằm trên path.
  SELECT rel.report_user_id,
         reports.path || rel.report_user_id,
         reports.depth + 1
  FROM manager_relationships AS rel
  JOIN reports ON rel.manager_user_id = reports.employee_id
  JOIN tenant_memberships AS m
    ON m.user_id = rel.report_user_id
   AND m.tenant_id = rel.tenant_id
   AND m.status = 'active'
  WHERE rel.tenant_id = :verified_tenant_id
    AND rel.relation_type = 'line_manager'
    AND rel.status = 'active'
    AND rel.valid_from <= CURRENT_TIMESTAMP
    AND (rel.valid_until IS NULL
         OR rel.valid_until > CURRENT_TIMESTAMP)
    AND rel.report_user_id <> ALL(reports.path)
    AND reports.depth < 10
)
SELECT DISTINCT employee_id
FROM reports;
~~~

**Giới hạn của ví dụ:** cần xác minh **manager khởi đầu** có membership active và role/permission thích hợp **ở bên ngoài CTE**, đồng thời thiết kế rõ cách xử lý nếu dữ liệu có chu trình, nhiều parent, quan hệ theo thời điểm khác nhau hoặc độ sâu vượt giới hạn. Không dùng trực tiếp danh sách này để trả hồ sơ nhạy cảm hoặc duyệt expense; PDP vẫn phải xét action và classification.

### Ba chính sách khác nhau dùng một reporting graph

| Action | Có dùng transitive relation? | Giới hạn |
| --- | --- | --- |
| `expense.managerApprove` | **Không** trong ví dụ | Chỉ direct manager, pending, SoD, hạn mức |
| `expense.readTeam` | Theo policy, thường direct | Chỉ row và field thuộc quyền |
| `org.readSummary` | **Có thể có** | Chỉ aggregate đã được ủy quyền, không tự lộ salary/account |

Một hệ thống có thể dùng **depth = 1** cho approval và cho summary ở độ sâu **tối đa N** theo role. Phải test chính xác thuật toán, không chỉ hỏi “người này có nằm trong cây hay không”.

## 10. TypeScript: xét quyền manager trên expense

Hàm policy dưới đây mô phỏng một quy tắc **chỉ manager trực tiếp được duyệt**, có role được cấp tại tenant và hạn mức theo loại tiền. Dữ liệu đã được xác thực và nạp từ PIP/DB đáng tin trước khi vào policy.

~~~ts
type Action =
  | "expense.readTeam"
  | "expense.managerApprove";

type Subject = {
  id: string;
  authenticated: boolean;
};

type ManagerMembership = {
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly ("employee" | "manager" | "director")[];
  // Hạn mức được tính theo đơn vị nhỏ nhất của từng tiền tệ.
  approvalLimitMinorByCurrency: Readonly<Record<string, number>>;
};

type Expense = {
  id: string;
  tenantId: string;
  employeeId: string;
  createdBy: string;
  status: "draft" | "pending" | "approved";
  amountMinor: number;
  currency: string;
  version: number;
};

// Chỉ adapter PIP tin cậy được tạo đối tượng kiểu này sau
// khi kiểm tra nguồn, tenant, quan hệ và thời hạn ở runtime.
type VerifiedManagerLink = {
  managerId: string;
  reportId: string;
  tenantId: string;
  relationType: "line_manager" | "functional_manager";
  status: "active" | "revoked";
  validFromMs: number;
  validUntilMs: number | null;
  relationVersion: number;
};

type Context = {
  nowMs: number;
  managerLink: VerifiedManagerLink | null;
  mandatoryObligationsAvailable: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

function activeDirectManagerLink(
  actorId: string,
  expense: Expense,
  context: Context
): boolean {
  const rel = context.managerLink;
  if (!rel || rel.status !== "active" ||
      rel.relationType !== "line_manager") return false;

  const validTimes =
    Number.isSafeInteger(context.nowMs) &&
    Number.isSafeInteger(rel.validFromMs) &&
    (rel.validUntilMs === null ||
      Number.isSafeInteger(rel.validUntilMs)) &&
    rel.validFromMs <= context.nowMs &&
    (rel.validUntilMs === null || rel.validUntilMs > context.nowMs);

  return validTimes &&
    rel.managerId === actorId &&
    rel.reportId === expense.employeeId &&
    rel.tenantId === expense.tenantId;
}

function decideExpenseManagerAction(input: {
  actor: Subject;
  action: string;
  expense: Expense;
  membership: ManagerMembership | null;
  context: Context;
}): Decision {
  const { actor, action, expense, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny",
    reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      !membership.active ||
      membership.userId !== actor.id ||
      membership.tenantId !== expense.tenantId ||
      !membership.roles.includes("manager")) {
    return deny("MISSING_MANAGER_ROLE_IN_TENANT");
  }

  if (!activeDirectManagerLink(actor.id, expense, context)) {
    return deny("NO_ACTIVE_DIRECT_MANAGER_RELATION");
  }

  if (!context.mandatoryObligationsAvailable) {
    return deny("MANDATORY_OBLIGATION_UNAVAILABLE");
  }

  if (action === "expense.readTeam") {
    return { effect: "Permit", ruleId: "read-direct-report.v1" };
  }

  if (action === "expense.managerApprove") {
    if (expense.status !== "pending") return deny("NOT_PENDING");
    if (expense.createdBy === actor.id) return deny("SELF_APPROVAL");

    // Kiểm tiền tệ và giá trị số nguyên trước khi so hạn mức.
    const limit = membership.approvalLimitMinorByCurrency[expense.currency];
    if (!Number.isSafeInteger(expense.amountMinor) ||
        expense.amountMinor < 0 ||
        !Number.isSafeInteger(limit) ||
        limit < 0 ||
        expense.amountMinor > limit) {
      return deny("APPROVAL_LIMIT_NOT_MET");
    }
    return { effect: "Permit", ruleId: "approve-direct-report.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Lưu ý bảo mật:** kiểu `VerifiedManagerLink` không tự làm JSON đáng tin. Adapter PIP phải xác minh nguồn (HRIS/quy trình được phê duyệt), quan hệ, tenant, mốc thời gian và trạng thái tại runtime, rồi mới truyền vào hàm. Nếu PIP trả dữ liệu thiếu/malformed/timeout, không được tạo cạnh giả để cấp Permit.

Đoạn code giả định role `manager` có permission `expense.readTeam` và `expense.managerApprove` theo policy ví dụ. Trong production, tốt hơn là lấy **role–permission mapping** từ catalog/version đã review, không hard-code một role có quyền duyệt vô hạn.

### Vì sao hạn mức phải gắn với currency?

So sánh `amount <= 1000000` mà không có tiền tệ có thể sai: một triệu VND khác một triệu USD. Hạn mức nên được cung cấp từ nguồn tin cậy ở **đơn vị nhỏ nhất của tiền tệ** hoặc một kiểu tiền chính xác, áp dụng quy tắc tỷ giá và thời điểm định giá nếu cần. Mã TypeScript trên dùng integer minor units cho ví dụ đơn giản; không dùng floating point không kiểm soát để ra quyết định tài chính.

## 11. PEP tại server cho function duyệt chi phí

Quyền manager phải được enforce tại API/service; không dựa vào dữ liệu `managerId` được render trên giao diện.

~~~ts
async function managerApproveExpense(request: Request, expenseId: string) {
  // auth, db, managerPip, audit và response là interface minh họa.
  const actor = await requireAuthenticatedActor(request);

  let expense: Expense | null;
  let membership: ManagerMembership | null;
  let managerLink: VerifiedManagerLink | null;
  try {
    expense = await db.findExpenseById(expenseId);
    if (!expense) return notFound();

    // Luôn dùng tenant/employee thật từ expense trong DB.
    membership = await db.loadManagerMembership({
      actorId: actor.id,
      tenantId: expense.tenantId
    });
    managerLink = await managerPip.loadVerifiedDirectManagerLink({
      tenantId: expense.tenantId,
      managerId: actor.id,
      reportId: expense.employeeId
    });
  } catch {
    // Không có dữ liệu PIP đáng tin => không duyệt.
    return serviceUnavailable();
  }

  const decision = decideExpenseManagerAction({
    actor: { id: actor.id, authenticated: true },
    action: "expense.managerApprove", // Server ánh xạ từ route.
    expense,
    membership,
    context: {
      nowMs: Date.now(),
      managerLink,
      mandatoryObligationsAvailable: true
    }
  });

  if (decision.effect !== "Permit") {
    await auditBestEffortDeniedDecision({
      actorId: actor.id,
      action: "expense.managerApprove",
      expenseId,
      reasonCode: decision.reasonCode
    });
    return forbidden();
  }

  // Không cho client PATCH status tùy ý hoặc đổi employeeId/tenantId.
  try {
    return await db.transaction(async tx => {
      const updated = await tx.approveExpenseIfCurrentlyAuthorized({
        expenseId: expense.id,
        verifiedTenantId: expense.tenantId,
        expectedEmployeeId: expense.employeeId,
        actorId: actor.id,
        expectedVersion: expense.version,
        currency: expense.currency,
        amountMinor: expense.amountMinor
      });
      if (!updated) return conflict();

      await tx.insertMandatoryAudit({
        actorId: actor.id,
        action: "expense.managerApprove",
        resourceId: expense.id,
        tenantId: expense.tenantId,
        decision: "Permit",
        execution: "Succeeded"
      });
      await tx.insertOutbox({
        type: "expense.managerApproved",
        expenseId: expense.id,
        tenantId: expense.tenantId
      });
      return ok({ id: expense.id, status: updated.status });
    });
  } catch {
    return serviceUnavailable();
  }
}
~~~

Đây là **pseudocode minh họa**: `approveExpenseIfCurrentlyAuthorized` bắt buộc phải kiểm tra lại các điều kiện ràng buộc đúng tenant, employee, quan hệ manager, role/permission, SoD, trạng thái, hạn mức và version theo cơ chế nhất quán phù hợp. Không được viết repository chỉ update `WHERE id = ...` rồi cho rằng Permit trước đó đủ an toàn.

Nếu audit là obligation bắt buộc, phải ghi audit trong cùng transaction hoặc thiết kế tin cậy tương đương. `Permit` có nghĩa action **có thể** thực thi, **không bảo đảm đã commit thành công**.

## 12. Chống TOCTOU khi thay đổi quan hệ manager

Rủi ro **time-of-check/time-of-use** rất rõ khi manager relationship đổi:

~~~text
T1: Lan đang là manager trực tiếp của Minh -> PDP Permit duyệt E-101.
T2: HR thay manager của Minh từ Lan sang An, thu hồi edge cũ.
T3: Request của Lan chạy UPDATE E-101 theo Permit tại T1.

Nếu không kiểm tra ở điểm ghi, Lan có thể duyệt sau khi hết quyền.
~~~

### SQL UPDATE có điều kiện

Ví dụ minh họa query tại điểm ghi. Các bảng `expenses`, `roles`, `role_permissions` và `tenant_role_assignments` ở đây là thành phần giả định đã được định nghĩa phù hợp trong hệ thống.

~~~sql
UPDATE expenses AS e
SET status = 'manager_approved',
    version = version + 1,
    manager_approved_by = :authenticated_actor_id
WHERE e.id = :expense_id
  AND e.tenant_id = :verified_tenant_id
  AND e.employee_id = :expected_employee_id
  AND e.status = 'pending'
  AND e.created_by <> :authenticated_actor_id
  AND e.version = :expected_version
  AND e.amount_minor <= :verified_limit_minor
  AND e.currency = :verified_limit_currency
  AND EXISTS (
    SELECT 1
    FROM manager_relationships AS rel
    JOIN tenant_memberships AS manager_m
      ON manager_m.tenant_id = rel.tenant_id
     AND manager_m.user_id = rel.manager_user_id
    JOIN tenant_memberships AS report_m
      ON report_m.tenant_id = rel.tenant_id
     AND report_m.user_id = rel.report_user_id
    WHERE rel.tenant_id = e.tenant_id
      AND rel.manager_user_id = :authenticated_actor_id
      AND rel.report_user_id = e.employee_id
      AND rel.relation_type = 'line_manager'
      AND rel.status = 'active'
      AND rel.valid_from <= CURRENT_TIMESTAMP
      AND (rel.valid_until IS NULL OR
           rel.valid_until > CURRENT_TIMESTAMP)
      AND manager_m.status = 'active'
      AND report_m.status = 'active'
  )
  AND EXISTS (
    SELECT 1
    FROM tenant_role_assignments AS a
    JOIN role_permissions AS rp ON rp.role_id = a.role_id
    WHERE a.user_id = :authenticated_actor_id
      AND a.tenant_id = e.tenant_id
      AND a.status = 'active'
      AND rp.permission_id = 'expense.managerApprove'
  )
RETURNING e.id, e.status, e.version;
~~~

**Cảnh báo quan trọng:**

1. `:verified_limit_minor` và `:verified_limit_currency` phải được lấy từ nguồn hạn mức có thẩm quyền; không lấy trực tiếp từ request. Nếu hạn mức thay đổi đồng thời, cần kiểm soát freshness/transaction tương ứng.
2. Ví dụ giả định bảng assignment có cột `status`, còn `manager_relationships` có cấu trúc ở mục 8. Không nên copy nguyên câu SQL vào một schema chưa tương thích.
3. Việc kiểm tra các bảng trong câu SQL **không tự chứng minh chống được mọi race** với transaction thu hồi quan hệ đang chạy. Cần xác định isolation level, locking, version hoặc transaction boundary theo yêu cầu nhất quán.
4. Nếu UPDATE trả 0 row, không được báo đã duyệt; có thể trả `409 Conflict` hoặc phản hồi an toàn theo hợp đồng API.

### Cách tiếp cận khác: phiên bản quan hệ

Nếu hệ thống có `relationshipVersion`, có thể ràng buộc quyết định với phiên bản dữ liệu quản lý đã đọc:

~~~text
PDP evaluation:
  relation = line_manager_of(Lan, Minh, T-A)
  relationVersion = 12

Commit:
  chỉ ghi khi relation vẫn active và version == 12
  cùng tất cả điều kiện role/tenant/expense khác.
~~~

Version giúp phát hiện edge stale, nhưng phải kiểm tra trên **nguồn có thẩm quyền** và xử lý giao dịch đúng; một version trong token cũ không tự bảo đảm quyền còn hiệu lực.

## 13. Cẩn thận với vòng lặp, nhiều manager và cấu trúc tổ chức phức tạp

### Chu trình reporting

~~~text
Lan -> Minh
Minh -> An
An -> Lan   (vòng lặp bất thường)
~~~

Nếu policy tính ancestor manager bằng graph traversal không có kiểm tra chu trình, nó có thể truy vấn vô hạn hoặc cấp quyền gián tiếp không được mong đợi.

Thiết kế cần:

- Phòng ngừa **self-manager**.
- Phát hiện chu trình khi tạo/sửa edge.
- Giới hạn độ sâu traversal và visited nodes.
- Có quy tắc khi dữ liệu tổ chức không hợp lệ hoặc chưa đồng bộ.
- Không tự chọn một manager “bất kỳ” khi có hai direct manager mâu thuẫn.

### Multiple reporting lines

Nếu Minh vừa có line manager Lan, vừa có functional manager Hà:

~~~text
line_manager_of(Lan, Minh)      -> có thể duyệt leave/expense.
functional_manager_of(Hà, Minh) -> có thể review kỹ thuật.
~~~

Hà **không mặc nhiên có** `expense.managerApprove` từ functional edge. Nếu nghiệp vụ muốn cho functional manager tham gia, hãy định nghĩa rule/action rõ và review rủi ro.

### Khi manager có thể quản lý chính mình qua đường gián tiếp

Ngay cả khi `managerId != reportId` ở mỗi cạnh, một chu trình dài có thể khiến user trở thành ancestor của chính mình. Policy cho phép indirect manager cần đặc biệt chặn đường vòng dẫn tới actor và kiểm tra SoD trên expense `createdBy`, người thụ hưởng và các quan hệ tài chính liên quan.

## 14. Ủy quyền và người quản lý tạm quyền

Một line manager có thể nghỉ phép và muốn cấp quyền duyệt trong thời hạn ngắn cho người thay thế. **Delegation không được biểu diễn bằng cách sửa hẳn cấu trúc báo cáo** nếu nghiệp vụ chỉ là quyền tạm thời.

Ví dụ tuple ủy quyền:

~~~json
{
  "tenantId": "T-A",
  "delegatorId": "user-lan",
  "delegateId": "user-ha",
  "relation": "acting_manager_for",
  "allowedActions": ["expense.managerApprove"],
  "scope": {
    "employeeIds": ["user-minh", "user-an"]
  },
  "validFrom": "2026-11-28T00:00:00Z",
  "validUntil": "2026-12-03T00:00:00Z",
  "status": "approved"
}
~~~

**Hợp đồng delegation phải nêu rõ:**

1. Ai có quyền tạo, phê duyệt và thu hồi delegation.
2. Delegate có cần role/permission nền nào để thực thi action không.
3. Scope tenant, nhân viên, action, thời hạn và hạn mức có bị thu hẹp không.
4. Delegation có được truyền tiếp (re-delegation) không; mặc định không nên tự mở.
5. SoD có vẫn cấm delegate tự duyệt chi phí của mình không (thường có).
6. Audit ghi **actor thực** là Hà, **delegator** là Lan và resource/tenant liên quan.

**Không đánh đồng delegation với impersonation.** Nếu có cơ chế hành động thay mặt, cần xác minh quyền actor được đại diện, bảo vệ token/credential và ghi hai danh tính riêng; không chỉ đổi `subjectId` theo header client.

### Thu hồi delegation trong khi job đang chạy

Một job được chấp nhận khi delegation còn hiệu lực có thể chạy sau khi quan hệ bị thu hồi. Phải xác định lúc nào permission được chốt, lúc nào tái đánh giá, cache TTL và cách hủy job nếu không còn quyền. Với action tài chính, việc dùng grant cũ vô thời hạn thường không phù hợp.

## 15. Manager relationship trong read, list, search và export

### Chỉ đọc tài nguyên của direct reports

Một endpoint danh sách expense theo nhóm không nên:

~~~sql
-- SAI: trả mọi expense của tenant vì actor có role manager.
SELECT * FROM expenses
WHERE tenant_id = :tenant_id;
~~~

Thay vào đó, query phải giới hạn nhân viên nằm trong quan hệ được phép:

~~~sql
SELECT e.id, e.employee_id, e.amount_minor, e.currency, e.status
FROM expenses AS e
JOIN manager_relationships AS rel
  ON rel.tenant_id = e.tenant_id
 AND rel.report_user_id = e.employee_id
 AND rel.manager_user_id = :authenticated_actor_id
 AND rel.relation_type = 'line_manager'
 AND rel.status = 'active'
 AND rel.valid_from <= CURRENT_TIMESTAMP
 AND (rel.valid_until IS NULL OR
      rel.valid_until > CURRENT_TIMESTAMP)
JOIN tenant_memberships AS manager_m
  ON manager_m.user_id = :authenticated_actor_id
 AND manager_m.tenant_id = e.tenant_id
 AND manager_m.status = 'active'
WHERE e.tenant_id = :verified_tenant_id
ORDER BY e.id
LIMIT :page_size OFFSET :offset;
~~~

**Đây chưa là full policy**: cần kiểm tra actor có permission `expense.readTeam` và bảo vệ các field như account, health/medical reasons hoặc nhận xét nhạy cảm. Nếu có nhiều edge trùng hợp lệ, query có thể lặp row; trong production nên dùng `EXISTS` hoặc giải quyết uniqueness để count/pagination nhất quán.

### Đếm và tổng hợp

`COUNT(*)` trên toàn tenant có thể làm lộ quy mô dữ liệu của nhóm khác. Trước khi tính aggregate hoặc phân trang, phải lọc **tập row có quyền** theo tenant/relation. Với org summary cho indirect reports, cần thêm permission summary và quy tắc chống suy luận các nhóm rất nhỏ nếu nghiệp vụ yêu cầu.

### Export và job nền

`expense.exportTeam` không tự suy từ `expense.readTeam`. File xuất có thể chứa nhiều field hoặc lượng dữ liệu lớn; phải:

- Đánh giá permission export riêng.
- Xác định tập nhân viên đúng direct/indirect scope đã được phép.
- Chỉ xuất field được cấp, không tự thêm `bankAccount`/`riskNote`.
- Giữ actor, tenant, scope, thời điểm và phiên bản policy trong job.
- Kiểm soát quyền khi worker chạy và khi người dùng tải file theo chính sách.
- Không dùng service account có DB privilege rộng để xuất ngoài quyền của user.

### Tài nguyên không gắn trực tiếp với employee

Với task/document thuộc project, quan hệ manager nhân sự **chưa chắc** được dùng để phân quyền task. Nếu policy dựa vào `project_lead` hoặc `team_editor`, phải tìm quan hệ đúng loại và đúng resource cha, không suy chung “manager luôn có quyền”.

## 16. Response, audit và vận hành khi quan hệ thay đổi

### HTTP status và hạn chế lộ sự tồn tại tài nguyên

| Tình huống | Phản hồi có thể dùng | Điều quan trọng |
| --- | --- | --- |
| Chưa xác thực actor | `401` | Không chạy function |
| Không phải direct manager hoặc thiếu role | `403` hoặc `404` | Không lộ dữ liệu của employee ngoài quyền |
| Resource không tồn tại | `404` | Không suy ra quan hệ của người khác |
| PIP/PDP timeout hoặc edge không xác minh được | `503`/lỗi thích hợp | Fail closed, không tự gán manager |
| Permit nhưng edge/status/version đổi trước commit | `409`/response phù hợp | Không cập nhật |
| Permit và approve thành công | `200`/`204` | Audit và side effect nhất quán |

Các mã là gợi ý thiết kế, không phải quy tắc bắt buộc duy nhất. Với API đa tenant, `404` thường được dùng để che sự tồn tại của object ngoài quyền; vẫn phải bảo vệ response metadata, log có thể xem và timing side channel khi phù hợp.

### Audit một quyết định ReBAC

~~~json
{
  "event": "authorization.relationship_decision",
  "requestId": "req-901",
  "actorId": "user-lan",
  "action": "expense.managerApprove",
  "resourceId": "E-101",
  "tenantId": "T-A",
  "relation": "line_manager",
  "relationVersion": 12,
  "policyId": "manager-expense-approve.v1",
  "effect": "Deny",
  "reasonCode": "NO_ACTIVE_DIRECT_MANAGER_RELATION",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Đây là dữ liệu minh họa, không chứa thông tin khoản chi hoặc ghi chú cá nhân. Với delegation, ghi thêm delegator và scope đã xác minh. Audit **decision** và **execution outcome** phải tách rời: Permit tại T1 nhưng UPDATE 0 row tại T2 là **Permit + Conflict**, không phải “đã duyệt”.

### Theo dõi vận hành

- Số cạnh manager active bị trùng, sai tenant, chu trình hoặc mồ côi.
- Độ trễ đồng bộ HRIS/graph service và tuổi dữ liệu PIP.
- Tỷ lệ Deny theo action, relation type và tenant; bất thường sau thay sơ đồ tổ chức.
- Số permission cache chưa được invalidate sau revoke.
- Số request không có Permit nhưng vẫn tạo update, export hoặc side effect — **phải bằng 0**.

### Bảo vệ quyền riêng tư

Manager relationship tiết lộ cơ cấu tổ chức và có thể gián tiếp lộ thông tin nhân sự. Không cho API tùy ý liệt kê toàn bộ graph nếu caller chỉ có quyền xem đội mình. Audit/log nên giới hạn ID và metadata cần thiết, có retention và quyền xem phù hợp.

## 17. Ma trận kiểm thử manager relationship

**Dữ liệu bài test:**

- `T-A`: Hà (director), Lan (manager), Minh và An (employee), Phúc (manager nhóm khác).
- `T-B`: Bình (manager), Hoa (employee).
- Quan hệ **line manager active**: `Hà → Lan`, `Lan → Minh`, `Lan → An`, `Bình → Hoa`.
- `E-101`: tenant `T-A`, employee Minh, creator Minh, status pending, amount 500.000 VND.
- `E-102`: tenant `T-A`, employee An, creator An, status pending, amount 5.000.000 VND.
- `E-201`: tenant `T-B`, employee Hoa, creator Hoa, status pending.
- Lan có role manager active tại `T-A` và hạn mức 1.000.000 VND; Phúc cũng là manager active `T-A` nhưng không quản lý Minh/An.
- Hà có role director, chỉ có quyền `expense.readOrgSummary` qua transitive relation; không có permission `expense.managerApprove` trong ví dụ.

| Request | Kỳ vọng | Giải thích |
| --- | --- | --- |
| Lan duyệt `E-101` | **Permit** | Direct manager, đúng tenant, pending, trong hạn mức |
| Phúc duyệt `E-101` | **Deny** | Cùng role và tenant nhưng không có manager relation |
| Bình duyệt `E-101` | **Deny** | Manager tại tenant khác |
| Hà duyệt `E-101` | **Deny** | Chỉ indirect manager, không có permission approve |
| Hà đọc org summary của Minh | Có thể **Permit** | Director + transitive relation + policy summary |
| Lan duyệt `E-102` | **Deny** | Vượt hạn mức được cấp |
| Lan đọc expense `E-101` | Có thể **Permit** | Direct report + permission readTeam |
| Lan đọc bankAccount của Minh | **Deny** nếu không có policy field riêng | Manager relation không mở dữ liệu nhạy cảm |
| Lan duyệt expense do chính Lan tạo | **Deny** | SoD cấm tự duyệt |
| Lan có role manager nhưng edge với Minh hết hạn | **Deny** | Quan hệ không còn hiệu lực |
| Lan có functional edge với Minh nhưng không có line edge | **Deny** đối với approve | Sai loại quan hệ |
| Lan không còn membership active tại `T-A` | **Deny** | Role/tenant không còn hợp lệ |
| Client gửi `managerId=lan` và `employeeId=minh` giả | **Deny** nếu resource/edge thật không khớp | Không tin client |
| HR chuyển Minh sang manager mới giữa check và commit | **Không commit** | Chống TOCTOU |
| PIP timeout hoặc edge malformed | **Không thực thi** | Fail closed |
| Export chứa expense của nhân viên `T-B` | **Deny/loại khỏi tập** | Tenant isolation |

### Unit test TypeScript bằng `node:test`

Giả định import kiểu/hàm ở mục 10:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;
const actor: Subject = { id: "lan", authenticated: true };
const membership: ManagerMembership = {
  userId: "lan",
  tenantId: "T-A",
  active: true,
  roles: ["manager"],
  approvalLimitMinorByCurrency: { VND: 1_000_000 }
};
const expense: Expense = {
  id: "E-101",
  tenantId: "T-A",
  employeeId: "minh",
  createdBy: "minh",
  status: "pending",
  amountMinor: 500_000,
  currency: "VND",
  version: 1
};
const link: VerifiedManagerLink = {
  managerId: "lan",
  reportId: "minh",
  tenantId: "T-A",
  relationType: "line_manager",
  status: "active",
  validFromMs: now - 1000,
  validUntilMs: now + 60_000,
  relationVersion: 12
};

const context: Context = {
  nowMs: now,
  managerLink: link,
  mandatoryObligationsAvailable: true
};

function effect(overrides: {
  action?: string;
  expense?: Expense;
  membership?: ManagerMembership | null;
  context?: Context;
  actor?: Subject;
} = {}) {
  return decideExpenseManagerAction({
    actor: overrides.actor ?? actor,
    action: overrides.action ?? "expense.managerApprove",
    expense: overrides.expense ?? expense,
    membership: overrides.membership === undefined
      ? membership : overrides.membership,
    context: overrides.context ?? context
  }).effect;
}

test("direct manager đúng role/tenant/hạn mức được Permit", () => {
  assert.equal(effect(), "Permit");
});

test("không phải manager trực tiếp thì Deny", () => {
  assert.equal(effect({
    context: { ...context, managerLink: null }
  }), "Deny");
  assert.equal(effect({
    context: {
      ...context,
      managerLink: { ...link, relationType: "functional_manager" }
    }
  }), "Deny");
});

test("sai tenant hoặc edge không khớp report bị Deny", () => {
  assert.equal(effect({
    expense: { ...expense, tenantId: "T-B" }
  }), "Deny");
  assert.equal(effect({
    context: {
      ...context,
      managerLink: { ...link, reportId: "nguoi-khac" }
    }
  }), "Deny");
});

test("đã thu hồi hoặc hết hạn quan hệ thì Deny", () => {
  assert.equal(effect({
    context: {
      ...context,
      managerLink: { ...link, status: "revoked" }
    }
  }), "Deny");
  assert.equal(effect({
    context: {
      ...context,
      managerLink: { ...link, validUntilMs: now - 1 }
    }
  }), "Deny");
});

test("self-approval và pending constraint", () => {
  assert.equal(effect({
    expense: { ...expense, createdBy: "lan" }
  }), "Deny");
  assert.equal(effect({
    expense: { ...expense, status: "approved" }
  }), "Deny");
});

test("quá hạn mức hoặc sai tiền tệ thì Deny", () => {
  assert.equal(effect({
    expense: { ...expense, amountMinor: 2_000_000 }
  }), "Deny");
  assert.equal(effect({
    expense: { ...expense, currency: "USD" }
  }), "Deny");
});

test("role bị thu hồi, action khác hoặc obligation lỗi thì Deny", () => {
  assert.equal(effect({
    membership: { ...membership, active: false }
  }), "Deny");
  assert.equal(effect({ action: "expense.exportTeam" }), "Deny");
  assert.equal(effect({
    context: { ...context, mandatoryObligationsAvailable: false }
  }), "Deny");
});
~~~

**Unit test không thay thế integration test.** Test API thật phải kiểm **database row/version, queue event, export file và audit** sau khi Deny hoặc gặp lỗi. Khi một user gửi URL/ID của expense ngoài quyền, cả nội dung lẫn metadata nhạy cảm đều không được trả ra.

### Những integration test cần thiết

1. **Đổi manager giữa PDP và UPDATE:** mô phỏng đồng thời, bảo đảm transaction không commit trái quyền.
2. **Sai resource employee:** body tự khai `employeeId` khác dữ liệu thật phải bị bỏ qua hoặc từ chối.
3. **Role tại tenant khác:** role không được truyền xuyên tenant.
4. **Chu trình reporting:** import edge tạo cycle phải bị phát hiện/khống chế, traversal không vô hạn.
5. **Đường REST/GraphQL/gRPC:** mọi entry point của approve đều gọi enforcement tương đương.
6. **Bulk approve:** một ID thuộc employee khác không được đi qua vì phần tử đầu tiên có Permit.
7. **Export/query:** lọc row trước count, limit và CSV; không xuất sensitive field.
8. **Delegation:** hết hạn, vượt scope, tự duyệt và re-delegate trái chính sách đều Deny.
9. **PIP unavailable/stale cache:** không mặc định user là manager; quyết định đáp ứng độ mới.
10. **Audit/side effect:** không phát webhook hoặc cập nhật trạng thái khi Deny/Indeterminate.

## 18. Bài tập tình huống: chuyển quản lý giữa tháng

Một doanh nghiệp có:

~~~text
Tenant T-A:
  Manager Lan -> Minh
  Manager Phúc -> An

Ngày 01/12, Minh chuyển nhóm:
  Manager mới: Phúc
  Manager cũ: Lan
~~~

Minh gửi expense `E-500` ngày 28/11, khi vẫn thuộc nhóm Lan. Ngày 02/12, Phúc nhận yêu cầu duyệt. Policy nghiệp vụ nói “chỉ manager **hiện tại** của nhân viên tại thời điểm duyệt mới được approve”, trừ khi có delegation được phê duyệt.

### Câu hỏi

1. Ngày 02/12, Lan có thể duyệt `E-500` chỉ vì là manager lúc tạo expense không?
2. Phúc có thể duyệt `E-500` nếu có role manager active và direct edge hiện tại?
3. Nếu hệ thống dùng manager **tại thời điểm phát sinh expense** thay vì hiện tại, cần lưu và xác minh thông tin nào?
4. Nếu Lan và Phúc cùng xuất hiện là direct manager active vì đồng bộ lỗi, nên xử lý thế nào?
5. Trường hợp Hà là director của Phúc, có thể tự approve `E-500` qua quan hệ gián tiếp không?
6. Làm sao bảo vệ một request Lan gửi ngày 30/11 nhưng chỉ commit vào ngày 02/12?
7. Audit cần ghi những gì khi quyết định Permit ở thời điểm cũ nhưng không còn hợp lệ tại lúc commit?

### Gợi ý trả lời

1. **Không** theo policy “manager hiện tại”: quan hệ cũ đã hết hạn, không thể dùng để Permit tại 02/12.
2. **Có thể**, nếu Phúc đáp ứng đầy đủ permission, tenant, direct relation, hạn mức, trạng thái pending, SoD và obligations.
3. Cần một **snapshot/quan hệ lịch sử có hiệu lực theo thời gian** và policy định nghĩa thời điểm chốt quyền; không tự suy từ thời gian tạo expense mà bỏ kiểm tra tenant/role.
4. Nếu nghiệp vụ chỉ cho một line manager, cần phát hiện conflict và **không tùy chọn một người một cách ngẫu nhiên** để cấp quyền. Thực hiện quy trình khắc phục và xử lý lỗi an toàn.
5. **Không**, nếu action approve chỉ cho direct manager. Vai trò director hoặc đường bắc cầu không tự cấp permission đó.
6. Dùng conditional update/transaction xác minh edge còn active ở lúc ghi, phiên bản và những điều kiện còn hiệu lực; nếu không khớp thì không commit.
7. Ghi actor, action, resource, tenant, relation/policy version và phân biệt **authorization decision Permit** với **execution outcome Conflict/NotExecuted**, không ghi sai rằng khoản chi đã được duyệt.

### Bài thực hành

Hãy viết một policy `leave.approve` có thể lựa chọn *direct manager hiện tại* hoặc *acting manager được ủy quyền*. Chỉ rõ hai nhánh đều phải áp các điều kiện chung: membership active cùng tenant, permission approve, leave pending, không tự duyệt, delegation còn hạn và không vượt scope. Viết test cho việc delegation hết hạn giữa request, role bị thu hồi và employee chuyển tenant.

## 19. Checklist triển khai manager relationship

- [ ] Phân biệt role manager (được yêu cầu action) với direct/indirect/functional manager relationship (quản lý ai).
- [ ] Định nghĩa rõ relation type cho từng action; không tự kế thừa quyền approve qua ancestor.
- [ ] Manager edge gắn tenant, manager, report, trạng thái, thời hạn và nguồn tin cậy.
- [ ] Mỗi quan hệ có quy trình cấp/sửa/thu hồi, review, audit và cơ chế invalidate cache.
- [ ] Không tin `managerId`, `employeeId`, `tenantId` hoặc `isManager` do client tự khai.
- [ ] Resource thật phải được resolve từ server; cạnh relationship đối chiếu với `resource.employeeId`.
- [ ] Membership/role của actor được kiểm tra ở tenant của resource, không phải tenant tùy ý.
- [ ] Policy kết hợp RBAC, direct manager relation, status, SoD, hạn mức và obligations.
- [ ] Người quản lý không mặc nhiên đọc salary, bankAccount hoặc mọi field nhạy cảm.
- [ ] Graph traversal có cycle detection, độ sâu và cơ chế xử lý multi-manager/edge sai.
- [ ] Delegation tách biệt với permanent reporting line, có action/scope/thời hạn/approval.
- [ ] PEP thực thi tại server/service cho REST, GraphQL, worker, list, bulk và export.
- [ ] Không có Permit hợp lệ, thiếu edge hoặc PIP/PDP lỗi thì **fail closed**.
- [ ] Conditional write/transaction bảo vệ quyền khi manager/role/resource đổi giữa check và commit.
- [ ] Cache decision và role/edge version có scope đầy đủ, TTL và quy trình thu hồi.
- [ ] Audit lưu actor/effective subject, relation, tenant, policy và execution outcome, không lộ dữ liệu dư thừa.
- [ ] Test cùng tenant khác team, chéo tenant, indirect-only, functional-only, expired/revoked edge.
- [ ] Test self-approval, over-limit, job/export, lỗi đồng bộ và TOCTOU.
- [ ] Kiểm tra **không có database update hoặc side effect** khi không có Permit.

## 20. Ghi nhớ

**Manager relationship** là quan hệ cụ thể giữa người quản lý và người được quản lý, không phải tấm vé toàn quyền gắn với role `manager`. ReBAC dùng cạnh quan hệ để xác định **đúng nhân viên hoặc tài nguyên thuộc phạm vi quản lý**, còn RBAC cho biết subject được yêu cầu **loại action** nào. Để có Permit, hệ thống phải kết hợp **subject – action – resource – context**, quan hệ direct/indirect đúng ngữ nghĩa, tenant, membership, trạng thái, hạn mức và separation of duties. Quan hệ phải đến từ nguồn đáng tin, có thời hạn/thu hồi và xử lý an toàn khi graph sai hoặc stale. PEP tại server phải **deny by default**, chỉ thực thi Permit cuối cùng hợp lệ và kiểm tra lại tại điểm ghi chống TOCTOU; audit cùng kiểm thử phải chứng minh **không có hành động, dữ liệu hay side effect nào vượt phạm vi quản lý được cấp**.
