# Ownership inheritance — Kế thừa quyền sở hữu trong phân quyền theo đối tượng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **chủ sở hữu trực tiếp của resource** với **quyền truy cập được kế thừa từ chủ sở hữu resource cha**; không tự coi hai khái niệm là một.
2. Xây dựng quy tắc kế thừa theo **project, folder, document, team** và theo **action**; chỉ rõ khi nào cần ngắt kế thừa, ngoại lệ hoặc explicit deny.
3. Kết hợp **RBAC, ABAC, ReBAC/ACL, tenant isolation** và ownership inheritance để đánh giá yêu cầu **subject – action – resource – context**.
4. Kiểm tra chuỗi tổ tiên từ nguồn dữ liệu tin cậy tại server, chống **BOLA/IDOR, cross-tenant, privilege escalation, vòng lặp graph và dữ liệu quyền lỗi thời**.
5. Áp dụng SQL, TypeScript, PEP/PDP/PIP, transaction và kiểm thử nhằm bảo đảm khi owner hoặc parent thay đổi thì không có hành động trái quyền.

## 1. Ownership inheritance nghĩa là gì?

Trong ứng dụng có tài nguyên phân cấp như **workspace → project → folder → document**, một object có thể được sở hữu trực tiếp bởi người hoặc tổ chức; đồng thời, policy có thể cho người sở hữu resource cha **một số quyền** trên resource con.

Đó là ý tưởng của **ownership inheritance**: quyền hoặc trách nhiệm liên quan đến ownership có thể **được suy ra qua quan hệ cha–con** nếu chính sách của hệ thống cho phép.

**Điểm cần nhớ:** *Kế thừa quyền từ ownership không nhất thiết là kế thừa chính trường `ownerId`.* Nếu document `D-1` có `ownerId=Minh` và folder cha `F-1` có `ownerId=Lan`, policy có thể cho Lan đọc `D-1` qua quyền sở hữu folder mà **không thay đổi owner trực tiếp của `D-1`**.

### Ví dụ phân cấp

~~~text
Tenant T-A
└── Project P-1 (owner: Lan)
    └── Folder F-1 (owner: Lan)
        ├── Document D-1 (owner: Minh, normal, draft)
        └── Document D-2 (owner: Minh, restricted, draft)

Tenant T-B
└── Project P-9 (owner: Hoa)
    └── Document D-9 (owner: Hoa, normal)
~~~

Giả sử **policy minh họa** cho phép chủ sở hữu project/folder:

- Đọc tài liệu `normal` ở các cấp con còn bật kế thừa.
- Không được tự động sửa, xóa, chia sẻ hay chuyển owner của document.
- Không được đọc `restricted` nếu không có quyền đọc nhạy cảm riêng.
- Không được truy cập tài liệu ở tenant khác.

Khi đó Lan có thể đọc `D-1` nhờ quan hệ với `F-1` hoặc `P-1`, nhưng **không tự sửa** `D-1` và không tự đọc `D-2`. Minh có thể sửa `D-1` nếu có permission `document.update`, cùng tenant và document còn `draft`.

### Hai cách diễn giải cần phân biệt

| Cách diễn giải | Ý nghĩa | Hệ quả thiết kế |
| --- | --- | --- |
| **Ownership metadata inheritance** | Child không lưu owner riêng, suy owner hiệu lực từ parent | Cần định nghĩa rõ quy tắc resolve owner và vòng đời khi parent đổi |
| **Inherited access from owner relationship** | Child có owner riêng; owner của ancestor được cấp **một số action** theo policy | Không ghi đè `child.ownerId`; đánh giá đường quan hệ cho mỗi request |

Bài này chủ yếu dùng cách thứ hai để minh họa vì dễ tách **ownership thực** và **quyền kế thừa**. Nếu sản phẩm dùng cách thứ nhất, phải quy định trường nào mang giá trị hiệu lực, cách override, thay đổi parent và cách ghi audit khi owner suy diễn thay đổi.

## 2. Vì sao ownership inheritance xuất hiện?

Không phải tổ chức nào cũng muốn cấp grant trên từng tài liệu. Một người phụ trách dự án thường cần xem nhiều tài liệu thuộc các folder con để vận hành. Nếu cấp thủ công `document.read` cho từng ID, hệ thống dễ gặp:

- **Permission/grant explosion:** hàng nghìn quyền giống nhau trên từng document.
- **Không nhất quán:** document mới tạo không được cấp grant đúng; document đã chuyển folder còn mang quyền cũ.
- **Khó thu hồi:** khi project lead đổi, phải truy tìm từng ACL đã tạo.
- **Khó kiểm toán:** không biết Permit xuất phát từ owner trực tiếp, ancestor owner hay grant ngoại lệ.

Kế thừa có thể giải quyết một phần, nhưng cũng tạo nguy cơ **mở rộng quyền ngoài ý muốn**. Một người vừa thành owner project không nên mặc nhiên được đọc hồ sơ lương, khóa bí mật hay dữ liệu restricted nằm sâu trong project nếu nghiệp vụ không cho phép.

**Thiết kế đúng cần diễn tả chính xác: ai được hưởng quyền nào, từ cấp cha nào, trong tenant nào, đối với loại resource nào và khi nào quyền đó hết hiệu lực.**

## 3. Ownership không đồng nghĩa có mọi permission

Một user có thể đồng thời có:

- **Role `editor`** ở tenant `T-A`: có permission yêu cầu `document.update`.
- **Ownership trực tiếp** đối với document `D-1`.
- **Ownership của folder `F-1`:** có thể sinh quyền kế thừa **đọc** document con.
- **Project editor grant:** có thể sinh quyền update trong một số trạng thái được phép.
- **Delegation/acting owner:** quyền tạm thời với phạm vi và hạn sử dụng.

Mỗi loại căn cứ quyền có ngữ nghĩa riêng. Một rule trong ví dụ:

~~~text
PERMIT document.read IF
  actor đã xác thực
  AND membership active ở tenant của document
  AND role grants document.read tại tenant đó
  AND (
    actor là owner trực tiếp của document
    OR (
      document.classification == normal
      AND actor là owner hợp lệ của một ancestor
      AND đường kế thừa không bị ngắt
    )
  )
  AND không có explicit deny bắt buộc

PERMIT document.update IF
  actor đã xác thực
  AND membership active cùng tenant
  AND role grants document.update
  AND actor là owner trực tiếp của document
  AND document.status == draft
  AND không có explicit deny bắt buộc

OTHERWISE: không thực thi.
~~~

**Kết luận:** Owner của project có thể đọc document normal nhờ inheritance, nhưng quyền `document.update` vẫn cần direct owner. Một sản phẩm khác có thể cho owner project sửa document con, song phải có **rule riêng được review**, không suy từ việc đọc hoặc tên role.

## 4. Các quan hệ cha–con có thể hỗ trợ kế thừa

| Cấu trúc | Resource cha | Resource con | Điều cần xác định |
| --- | --- | --- | --- |
| Project – folder | Project | Folder | Folder có inherit owner-access từ project không? |
| Folder – document | Folder | Document | Document có chặn kế thừa, có classification riêng không? |
| Team – project | Team | Project | Team lead có sở hữu project hay chỉ có role quản lý? |
| Workspace – repository | Workspace | Repository | Quyền đọc có được kế thừa khác quyền admin? |
| Organization – subunit | Org unit | Child unit | Ancestor nào được quyền xem các trường nhạy cảm? |
| Account – payment method | Account | Payment method | Có nên **cấm mặc định** kế thừa quyền thay phương thức thanh toán? |

Không phải quan hệ nào cũng là **ownership relationship**. Ví dụ `document.references(otherDocument)`, `project.taggedWith(label)` hoặc `user.follows(user)` không nên tạo quyền sở hữu chỉ vì cùng tồn tại trong graph. Kế thừa chỉ được tính qua **loại cạnh được policy cho phép**.

### Sơ đồ và phạm vi

~~~mermaid
flowchart TD
    T["Tenant T-A"] --> P["Project P-1 — owner Lan"]
    P --> F["Folder F-1 — owner Lan"]
    F --> D1["D-1 normal — owner Minh"]
    F --> D2["D-2 restricted — owner Minh"]
    T2["Tenant T-B"] --> P9["Project P-9 — owner Hoa"]
    P9 --> D9["D-9 — owner Hoa"]
~~~

Nếu Lan giữ role có `document.read` ở `T-A` và inheritance không bị ngắt, Lan có thể đọc `D-1` theo rule minh họa; không được suy ra Lan có quyền trên `D-9`. Một cạnh parent trỏ từ `T-A` sang `T-B` là **dữ liệu sai ranh giới** nếu mô hình không hỗ trợ quan hệ cross-tenant; cần chặn từ schema, policy và quy trình thay đổi.

## 5. Ba câu hỏi trước khi bật inheritance

### 5.1. Kế thừa **loại quyền nào**?

Các action có rủi ro khác nhau:

| Action | Ví dụ chính sách kế thừa | Rủi ro nếu kế thừa quá rộng |
| --- | --- | --- |
| `document.read` | Có thể inherit cho tài liệu normal | Lộ dữ liệu không thuộc phạm vi thực tế |
| `document.update` | Không inherit trong ví dụ | Owner project sửa tài liệu nhân viên ngoài ý muốn |
| `document.delete` | Không inherit mặc định | Xóa hàng loạt dữ liệu quan trọng |
| `document.share` | Không inherit mặc định | Tạo quyền truy cập cho người thứ ba |
| `document.transferOwnership` | Action riêng, không inherit tự động | Chiếm quyền hoặc chuyển ownership bất hợp pháp |
| `attachment.download` | Kiểm permission riêng trên file và document cha | Tải file restricted dù chỉ có quyền xem metadata |
| `report.export` | Action riêng, tập row và field được lọc | Xuất hàng loạt dữ liệu ngoài quyền |
| `policy.manage` | Không kế thừa chỉ nhờ owner project | Thay đổi chính sách toàn hệ thống |

**Không dùng một flag `inheritAllPermissions=true`** mà không xét action và data classification. Kế thừa quyền đọc metadata không đồng nghĩa kế thừa quyền chia sẻ hoặc phê duyệt.

### 5.2. Kế thừa **đến độ sâu nào**?

- **Direct parent only:** chỉ owner của folder cha gần nhất.
- **All ancestors:** owner của project ở nhiều cấp trên cũng hưởng quyền.
- **Bounded depth:** chỉ tối đa N cấp, ví dụ project → folder → document.
- **Typed ancestry:** chỉ đi qua các cạnh `contains` thuộc một tập resource type cụ thể.

Giới hạn độ sâu là **quy tắc chính sách**, không chỉ tối ưu hiệu năng. Nếu policy nói chỉ direct parent, không được bật recursive query tới mọi ancestor rồi sử dụng kết quả cho action nhạy cảm.

### 5.3. Khi nào **dừng kế thừa**?

Các ví dụ:

- Document có classification `restricted`.
- Folder có `inheritanceMode=break`.
- Resource được chuyển sang một project ngoài scope.
- Owner ancestor bị suspended hoặc tenant membership bị thu hồi.
- Cạnh cha–con hết hiệu lực, bị chuyển hoặc không thể xác minh.
- Policy đặt explicit deny hoặc legal hold.

Nếu child chặn inheritance, **owner của ancestor phía trên điểm ngắt không tiếp tục được Permit qua đường đó**. Điều này khác với việc **direct owner của child** vẫn có thể được quyền theo rule riêng.

## 6. Direct owner, inherited owner và effective permissions

Ví dụ:

~~~text
Project P-1 owner Lan
  Folder F-1 owner An, mode = inherit
    Document D-1 owner Minh, mode = inherit
    Document D-2 owner Minh, mode = break
~~~

Với action `document.read` trên tài liệu normal:

| Actor | `D-1` | `D-2` | Giải thích |
| --- | --- | --- | --- |
| Minh | Có thể Permit | Có thể Permit | Direct owner, nếu role và tenant hợp lệ |
| An | Có thể Permit | Không từ inheritance | Owner folder; `D-2` chặn kế thừa |
| Lan | Có thể Permit | Không từ inheritance | Owner project; `D-1` cho đi lên ancestor |
| Hoa (tenant khác) | Deny | Deny | Tenant guard không cho vượt |
| Người không có permission read | Deny | Deny | Ownership không thay permission hành động |

Nếu `F-1` đặt `inheritanceMode=break`, An vẫn là **owner trực tiếp của F-1**, nhưng Lan không còn hưởng quyền qua F-1 để xuống D-1. Với cách biểu diễn “mode nằm trên child”, việc duyệt từ document lên parent phải **dừng khi gặp resource hiện tại có mode break**.

### Đừng ghi lại owner của ancestor vào child

Một anti-pattern:

~~~text
Khi project P-1 đổi owner từ Lan sang Hà:
  chạy UPDATE mọi document trong cây
  SET ownerId = Hà
~~~

Nếu `D-1` vốn thuộc Minh, thao tác này **xóa mất owner trực tiếp** chỉ vì thay owner project. Trừ khi nghiệp vụ xác định owner metadata bắt buộc kế thừa hoàn toàn, nên **giữ owner thực của child**, tính quyền kế thừa qua graph và kiểm tra lại sau khi cây thay đổi.

### Direct owner không đồng nghĩa creator

`createdBy` là dấu vết ai tạo resource; `ownerId` là quan hệ sở hữu hiện tại. Sau khi chuyển owner của document từ Minh sang Lan, Minh có thể vẫn là creator nhưng không còn quyền dựa trên direct ownership. Owner của ancestor vẫn là quan hệ khác, không bị đồng nhất với creator.

## 7. Inheritance có thể bị chặn bởi policy độc lập

Kế thừa có thể tạo **một căn cứ positive**, nhưng hệ thống có thể có **các hạn chế bắt buộc**:

- Tenant isolation.
- Data classification.
- Membership active và role/permission đúng.
- Không thuộc legal hold/record locked với action sửa/xóa.
- Step-up với trường dữ liệu restricted hoặc export.
- Explicit deny trên resource hoặc một ancestor theo mô hình hiệu lực đã xác định.
- Separation of duties cho approve.

Điều quan trọng là **xác định thuật toán kết hợp chính sách**, không để một Permit do inherited owner ghi đè điều kiện cấm.

### Một chính sách minh họa

~~~text
function canReadDocument(actor, document):
  nếu actor chưa authenticated          -> Deny
  nếu không active ở document.tenant    -> Deny
  nếu role không có document.read       -> Deny
  nếu explicit deny đang áp dụng        -> Deny
  nếu actor là direct owner             -> Permit
  nếu document restricted               -> Deny inherited read
  nếu path ancestor không hợp lệ        -> Deny
  nếu actor sở hữu ancestor hợp lệ      -> Permit
  còn lại                               -> Deny
~~~

**Thứ tự điều kiện** trong ví dụ bảo đảm owner trực tiếp vẫn phải qua membership/permission và explicit deny. Một nghiệp vụ khác có thể cho direct owner đọc restricted với step-up; khi đó cần bổ sung điều kiện step-up tường minh.

### Explicit deny áp dụng ở đâu?

Ví dụ dữ liệu:

~~~text
Project P-1: owner Lan
  Folder F-1: inherit
    Document D-1: inherit, explicit deny Lan on document.read
~~~

Một cơ chế *deny-overrides* sẽ từ chối Lan đọc `D-1` dù Lan là owner `P-1`. Tuy nhiên, **deny ở cha có truyền xuống con hay không** phải được định nghĩa độc lập: nếu deny không inheritable, nó chỉ áp dụng cho đúng resource; nếu deny được kế thừa, cần đánh giá nó trên toàn đường đi đã xác minh.

**Không có một thuật toán inheritance/deny duy nhất cho mọi engine**. Ghi rõ loại deny, phạm vi, thứ tự ưu tiên và test; nếu thiếu dữ liệu để đánh giá một deny bắt buộc, không được coi là `false` rồi Permit.

## 8. Parent chain và nguồn dữ liệu tin cậy

Với request `GET /documents/D-1`, client có thể gửi:

~~~json
{
  "documentId": "D-1",
  "folderId": "F-1",
  "projectId": "P-1",
  "ownerId": "user-lan",
  "inheritanceMode": "inherit"
}
~~~

Đây **không phải chứng cứ quyền**. User có thể tự sửa `folderId` và `ownerId`. Server phải:

1. Xác thực actor.
2. Resolve `D-1` theo tenant verified từ database.
3. Theo `parentId` **thực** của object để tìm ancestors, có kiểm ranh giới tenant và loại cạnh.
4. Nạp owner/membership/role/explicit deny từ PIP nguồn có thẩm quyền.
5. Đánh giá policy trên actor/action/document/context.
6. Chỉ thực thi nếu PDP trả Permit cuối cùng hợp lệ.

### Graph có thể hỏng hoặc không đầy đủ

Các trường hợp:

- Parent bị xóa nhưng child còn `parentId` mồ côi.
- Child trỏ tới parent ở tenant khác.
- Parent path có chu trình `A → B → C → A`.
- Đường parent bị đổi trong khi request đang chạy.
- Một node được mô hình hóa với nhiều parent không được policy hỗ trợ.
- Cache trả owner/parent cũ sau khi resource move.

Với action cần chứng minh inherited ownership, **không tìm thấy đường tin cậy nghĩa là không có căn cứ Permit**. Không được gán parent mặc định dựa vào URL hoặc lấy cạnh đầu tiên bất kỳ để cho qua.

## 9. PEP–PDP–PIP: luồng kiểm tra quyền kế thừa

~~~mermaid
sequenceDiagram
    participant U as Client
    participant E as Server / PEP
    participant R as Resource Repository
    participant I as Membership + Ownership PIP
    participant D as PDP
    U->>E: GET /documents/D-1
    E->>E: Authenticate actor, action=document.read
    E->>R: Resolve document + tenant thật
    R-->>E: D-1, tenant T-A, owner, parent, mode
    E->>I: Membership, role, ancestry + deny/ACL
    I-->>E: Trusted parent path + owner/grant trạng thái
    E->>D: Subject/action/resource/context
    D-->>E: Permit / Deny / Indeterminate + obligations
    alt Permit cuối cùng đúng scope
        E->>E: Projection/masking/audit nếu bắt buộc
        E-->>U: Chỉ dữ liệu được phép
    else Không có Permit đáng tin
        E-->>U: Không tiết lộ resource
    end
~~~

### Trách nhiệm của từng thành phần

| Thành phần | Vai trò |
| --- | --- |
| **PEP** | Chặn mọi đường truy cập không có Permit; không chỉ ẩn UI |
| **PDP** | Kết hợp RBAC, owner trực tiếp, inherited owner, tenant, deny, context |
| **PIP** | Nạp membership, parent chain, owner, trạng thái inheritance, ACL |
| **PAP** | Quản lý policy, phạm vi action được kế thừa, version và rollout |
| **Database** | Giữ toàn vẹn tenant/parent, hỗ trợ scoped queries và conditional update |

Không nên biến `hasInheritedOwner()` thành middleware trả `true` rồi bỏ qua role, status, tenant hoặc classification. Nó chỉ là **một điều kiện quan hệ** trong quyết định tổng hợp.

## 10. SQL: mô hình hóa cây resource trong một tenant

Ví dụ PostgreSQL dùng một bảng resource chung để biểu diễn project, folder và document. Các bảng là **mô hình học tập**, không phải lược đồ bắt buộc cho mọi ứng dụng.

~~~sql
CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE resources (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    resource_type TEXT NOT NULL
      CHECK (resource_type IN ('project', 'folder', 'document')),
    parent_id TEXT,
    owner_user_id TEXT NOT NULL,
    inheritance_mode TEXT NOT NULL DEFAULT 'inherit'
      CHECK (inheritance_mode IN ('inherit', 'break')),
    classification TEXT NOT NULL DEFAULT 'normal'
      CHECK (classification IN ('normal', 'restricted')),
    lifecycle_status TEXT NOT NULL DEFAULT 'draft'
      CHECK (lifecycle_status IN ('draft', 'approved', 'archived')),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id),
    CHECK (parent_id IS NULL OR parent_id <> id),
    FOREIGN KEY (tenant_id, parent_id)
      REFERENCES resources(tenant_id, id),
    FOREIGN KEY (owner_user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);

CREATE INDEX idx_resources_parent
    ON resources (tenant_id, parent_id, resource_type);
~~~

**Khóa ngoại ghép** `(tenant_id,parent_id)` tới `(tenant_id,id)` giúp ngăn một resource thuộc `T-A` tham chiếu trực tiếp parent thuộc `T-B` khi các ID cùng schema. Nó không tự chống:

- Chu trình dài hơn một cạnh.
- Quan hệ kiểu sai (document làm parent của project).
- User owner bị suspended.
- Quyền sửa parent/owner không được kiểm soát.
- Trạng thái policy bị lỗi hoặc thay đổi đồng thời.

Khi dùng PostgreSQL và `parent_id` là NULL, FK ghép mặc định có cơ chế xử lý NULL phù hợp cho node gốc; cần xem lại migration, on-delete strategy và constraints thực tế. Không nên dùng cascade xóa hàng loạt resource chỉ vì một project bị xóa nếu nghiệp vụ không cho phép.

### Quy ước loại parent

Policy ví dụ:

~~~text
Project.parentId = NULL.
Folder.parentType ∈ {project, folder}.
Document.parentType ∈ {project, folder}.
Document không làm parent của bất cứ node nào.
~~~

Lược đồ trên **chưa enforce** tất cả ràng buộc loại parent; cần validation trong transaction, trigger hoặc mô hình bảng chuyên biệt tùy kiến trúc. Một chuỗi parent hợp lệ về FK nhưng sai loại vẫn phải bị reject trong nguồn dữ liệu hoặc policy.

## 11. SQL recursive CTE: truy tìm ancestor có kiểm soát

Muốn xác định owner của những tổ tiên hợp lệ, có thể dùng recursive CTE. Mẫu dưới đây **duyệt từ target lên parent**, dừng khi gặp node `break`, cấm vượt tenant và cắt vòng lặp.

~~~sql
WITH RECURSIVE ancestors AS (
  SELECT r.tenant_id,
         r.id,
         r.parent_id,
         r.owner_user_id,
         r.inheritance_mode,
         r.resource_type,
         ARRAY[r.id]::text[] AS visited,
         0 AS depth
  FROM resources AS r
  WHERE r.tenant_id = :verified_tenant_id
    AND r.id = :target_document_id

  UNION ALL

  SELECT p.tenant_id,
         p.id,
         p.parent_id,
         p.owner_user_id,
         p.inheritance_mode,
         p.resource_type,
         a.visited || p.id,
         a.depth + 1
  FROM ancestors AS a
  JOIN resources AS p
    ON p.tenant_id = a.tenant_id
   AND p.id = a.parent_id
  WHERE a.inheritance_mode = 'inherit'
    AND p.id <> ALL(a.visited)
    AND a.depth < 15
)
SELECT id, parent_id, owner_user_id,
       inheritance_mode, resource_type, depth
FROM ancestors
ORDER BY depth;
~~~

**Ý nghĩa kết quả:**

- `depth=0` là tài liệu đích với owner trực tiếp.
- `depth=1` là parent gần nhất **chỉ khi child cho phép inherit**.
- `depth≥2` là tổ tiên xa hơn khi mọi cạnh trên đường đi cho phép tiếp tục.
- Một node `break` vẫn có thể xuất hiện trong kết quả như ancestor hợp lệ gần nhất; việc duyệt **từ node đó lên trên** mới bị chặn.

### Cảnh báo quan trọng: Query trả path chưa đồng nghĩa Permit

CTE trả dữ liệu ancestry, **không phải quyết định authorization**. Muốn Permit cho inherited owner vẫn phải xác minh:

1. Actor authenticated và membership active ở tenant resource.
2. Role của actor có `document.read` trong tenant.
3. Resource là document, classification cho phép inheritance.
4. Ancestor owner có quan hệ hợp lệ trong path và chính sách cho phép độ sâu đó.
5. Không có deny/ACL/context bắt buộc nào chặn.

Đặc biệt, CTE **cắt ở depth 15**. Nếu đường thật sâu hơn hoặc có vòng lặp, query có thể trả path **không đầy đủ**. **Không được coi đó là bằng chứng đủ cho Permit** nếu policy đòi duyệt cả chuỗi để kiểm deny, break hoặc các điều kiện khác. Adapter nên xác nhận path kết thúc tự nhiên tại root/break và reject path không hoàn chỉnh, trừ khi policy định nghĩa rõ giới hạn và yêu cầu không cần kiểm phần trên.

### Một kiểm tra mức quan hệ đọc kế thừa

~~~sql
-- Chỉ là điều kiện owner-ancestor, CHƯA phải quyết định cuối.
WITH RECURSIVE a AS (
  SELECT tenant_id, id, parent_id, owner_user_id,
         inheritance_mode, ARRAY[id]::text[] AS path, 0 AS depth
  FROM resources
  WHERE tenant_id = :verified_tenant_id
    AND id = :target_document_id
  UNION ALL
  SELECT p.tenant_id, p.id, p.parent_id, p.owner_user_id,
         p.inheritance_mode, a.path || p.id, a.depth + 1
  FROM a
  JOIN resources p
    ON p.tenant_id = a.tenant_id
   AND p.id = a.parent_id
  WHERE a.inheritance_mode = 'inherit'
    AND p.id <> ALL(a.path)
    AND a.depth < 15
)
SELECT EXISTS (
  SELECT 1 FROM a
  WHERE depth > 0
    AND owner_user_id = :authenticated_actor_id
) AS has_inherited_owner_candidate;
~~~

Không dùng boolean này để cho phép update/delete/share. Nó cũng **không kiểm completeness** của path; khi thiếu parent, vòng lặp hoặc giới hạn depth, PIP phải xử lý tình trạng lỗi an toàn trước khi cung cấp căn cứ Permit.

## 12. SQL: quyền cục bộ, override và explicit deny

Một tổ chức thường cần **grant cục bộ** trên document độc lập với owner ancestor. Có thể mô hình hóa:

~~~sql
CREATE TABLE resource_grants (
    tenant_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    subject_user_id TEXT NOT NULL,
    action_name TEXT NOT NULL,
    effect TEXT NOT NULL CHECK (effect IN ('allow', 'deny')),
    expires_at TIMESTAMPTZ,
    created_by TEXT NOT NULL,
    PRIMARY KEY (tenant_id, resource_id, subject_user_id,
                 action_name, effect),
    FOREIGN KEY (tenant_id, resource_id)
      REFERENCES resources(tenant_id, id),
    FOREIGN KEY (subject_user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);
~~~

Một explicit deny trên `D-1` có thể chặn inherited allow theo policy:

~~~sql
SELECT EXISTS (
  SELECT 1
  FROM resource_grants AS g
  WHERE g.tenant_id = :verified_tenant_id
    AND g.resource_id = :verified_document_id
    AND g.subject_user_id = :authenticated_actor_id
    AND g.action_name = 'document.read'
    AND g.effect = 'deny'
    AND (g.expires_at IS NULL OR
         g.expires_at > CURRENT_TIMESTAMP)
) AS explicitly_denied_on_document;
~~~

Đây chỉ là **deny ở chính document**. Nếu sản phẩm hỗ trợ deny kế thừa từ ancestor, query và policy phải xét **đúng mọi ancestor mà deny còn hiệu lực**, kể cả các quy tắc break, depth và deny scope. Không được lấy ví dụ trên rồi tuyên bố đã kiểm toàn bộ deny.

### Khác nhau giữa “break inheritance” và “deny”

| Cơ chế | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Break** | Không truyền quyền của ancestor qua node này | Folder private không kế thừa project owner |
| **Explicit deny** | Chủ động cấm một actor/action/scope được chỉ định | Lan bị cấm đọc `D-1` dù có nguồn allow khác |
| **No grant** | Không có căn cứ allow | Actor không có role/grant/ownership |
| **Local allow grant** | Thêm quyền cụ thể cho một actor | Minh chia sẻ `D-1` chỉ đọc cho Hoa theo policy |

**Break không nhất thiết cấm direct owner hay grant cục bộ.** Ngược lại, explicit deny có thể vô hiệu hóa cả direct owner nếu hệ thống dùng deny-overrides. Những khác biệt này phải được tài liệu hóa trước khi viết query.

## 13. TypeScript: policy ownership inheritance thuần

Ví dụ sau minh họa:

- `document.read`: viewer/editor active cùng tenant; **direct owner** được đọc; **ancestor owner** được đọc document `normal` khi path hợp lệ và không bị break.
- `document.update`: chỉ editor active là **direct owner** được sửa document `draft`.
- Explicit deny lấy từ nguồn tin cậy có hiệu lực ưu tiên.
- Thiếu path, dữ liệu path sai, tenant mismatch hoặc action chưa được định nghĩa đều **Deny**.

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
  status: "active" | "suspended";
  roles: readonly Role[];
};

type ResourceNode = {
  id: string;
  tenantId: string;
  type: "project" | "folder" | "document";
  parentId: string | null;
  ownerId: string;
  inheritanceMode: "inherit" | "break";
  classification: "normal" | "restricted";
  status: "draft" | "approved";
  version: number;
};

type VerifiedContext = {
  activeTenantId: string;
  // Null = không xác minh được nguồn deny; không được suy false.
  explicitDeny: boolean | null;
};

type Decision =
  | { effect: "Permit"; ruleId: string; basis: string }
  | { effect: "Deny"; reasonCode: string };

const ROLE_PERMISSIONS: Readonly<Record<Role, readonly Action[]>> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.update"]
};

const MAX_PATH_NODES = 16;

// path[0] = target, path[1] = parent, ...; PIP tạo path bằng
// truy vấn đã xác minh, không phải một mảng do client gửi.
function isCompleteTrustedPath(
  path: readonly ResourceNode[]
): boolean {
  if (path.length < 1 || path.length > MAX_PATH_NODES) return false;

  const seen = new Set<string>();
  const tenantId = path[0].tenantId;
  for (let i = 0; i < path.length; i++) {
    const node = path[i];
    if (!node.id || !node.ownerId ||
        node.tenantId !== tenantId || seen.has(node.id)) {
      return false;
    }
    seen.add(node.id);

    if (i + 1 < path.length) {
      // Đi qua cạnh chỉ khi child cho phép inherit.
      if (node.inheritanceMode !== "inherit" ||
          node.parentId !== path[i + 1].id) {
        return false;
      }
    } else {
      // Path phải kết thúc tự nhiên tại root hoặc điểm break.
      if (node.parentId !== null &&
          node.inheritanceMode !== "break") {
        return false;
      }
    }
  }
  return true;
}

function decideDocumentAccess(input: {
  actor: Actor;
  action: string;
  path: readonly ResourceNode[] | null;
  membership: Membership | null;
  context: VerifiedContext;
}): Decision {
  const { actor, action, path, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (!path || !isCompleteTrustedPath(path)) {
    return deny("INVALID_OR_INCOMPLETE_ANCESTRY");
  }

  const target = path[0];
  if (target.type !== "document") {
    return deny("WRONG_RESOURCE_TYPE");
  }
  if (context.activeTenantId !== target.tenantId ||
      !membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== target.tenantId ||
      membership.status !== "active") {
    return deny("TENANT_OR_MEMBERSHIP_MISMATCH");
  }

  if (context.explicitDeny === null) {
    return deny("DENY_POLICY_UNVERIFIED");
  }
  if (context.explicitDeny) return deny("EXPLICIT_DENY");

  if (action !== "document.read" && action !== "document.update") {
    return deny("UNSUPPORTED_ACTION");
  }
  const allowedByRole = membership.roles.some(role =>
    ROLE_PERMISSIONS[role]?.includes(action) === true
  );
  if (!allowedByRole) return deny("ROLE_LACKS_PERMISSION");

  const directOwner = target.ownerId === actor.id;
  const inheritedOwner = path.slice(1).some(
    ancestor => ancestor.ownerId === actor.id
  );

  if (action === "document.read") {
    if (directOwner) {
      return { effect: "Permit", ruleId: "read-direct-owner.v1",
        basis: "direct-owner" };
    }
    if (target.classification === "normal" && inheritedOwner) {
      return { effect: "Permit", ruleId: "read-ancestor-owner.v1",
        basis: "inherited-owner" };
    }
    return deny("NO_READ_RELATION");
  }

  if (action === "document.update") {
    if (!directOwner) return deny("DIRECT_OWNER_REQUIRED");
    if (target.status !== "draft") return deny("NOT_DRAFT");
    return { effect: "Permit", ruleId: "update-owned-draft.v1",
      basis: "direct-owner" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Các giả định quan trọng:**

1. Hàm nhận **path hoàn chỉnh đã được PIP truy vấn, xác minh integrity và runtime schema**. Chỉ định type TypeScript không bảo đảm mảng đến từ nguồn tin cậy.
2. `context.explicitDeny` được tính theo **policy deny đã thống nhất**, không phải boolean do client tự gửi. Nếu deny có thể nằm trên ancestor, adapter phải kiểm toàn bộ scope áp dụng.
3. Hàm minh họa cho phép direct owner đọc document `restricted` nếu có role `document.read`; sản phẩm thực tế có thể yêu cầu step-up, masking hoặc permission `readSensitive` riêng.
4. Membership phải có role hợp lệ, còn hiệu lực. Với nhiều role/role hierarchy hoặc grant ngoại lệ, cần policy mở rộng tương ứng.
5. Bất kỳ stale/malformed/partial path nào có thể ảnh hưởng quyết định phải được coi là lỗi đánh giá và **không có Permit**.

### Vì sao kiểm tra path hoàn chỉnh?

Một tình huống:

~~~text
D-1 -> F-1 -> P-1 -> root (parent đổi)
PIP chỉ trả [D-1, F-1] do query timeout.

Nếu Lan là owner F-1:
  Không nên tự lấy path nửa vời làm bằng chứng đủ cho Permit
  nếu policy còn có deny kế thừa từ P-1/root hoặc ràng buộc graph khác.
~~~

Trong ví dụ, `isCompleteTrustedPath` từ chối path bị cắt khi node cuối vẫn muốn inherit và còn `parentId`. **Đây vẫn chỉ là kiểm tra cấu trúc dữ liệu**. Kẻ tấn công có thể giả một path “đủ đẹp” nếu PEP tin input client; nguồn PIP và transaction/freshness mới tạo ranh giới tin cậy.

## 14. PEP tại server: kiểm quyền trước khi trả tài liệu

~~~ts
async function readDocument(request: Request, documentId: string) {
  // auth/db/ownershipPip/policy/audit/response là API minh họa.
  const actor = await requireAuthenticatedActor(request);
  const activeTenantId = await resolveVerifiedTenantContext({
    actorId: actor.id, request
  });

  let path: readonly ResourceNode[] | null;
  let membership: Membership | null;
  let explicitDeny: boolean | null;

  try {
    path = await ownershipPip.loadCompleteVerifiedAncestorPath({
      documentId, tenantId: activeTenantId
    });
    if (!path) return notFound();
    membership = await db.loadActiveMembershipWithRoles({
      actorId: actor.id, tenantId: activeTenantId
    });
    explicitDeny = await ownershipPip.checkApplicableDeny({
      actorId: actor.id, tenantId: activeTenantId,
      targetId: documentId, action: "document.read", path
    });
  } catch {
    // Không có attribute/decision đáng tin.
    return serviceUnavailable();
  }

  const decision = decideDocumentAccess({
    actor: { id: actor.id, authenticated: true },
    action: "document.read",
    path,
    membership,
    context: { activeTenantId, explicitDeny }
  });

  await auditAuthorizationDecision({
    actorId: actor.id,
    resourceId: documentId,
    tenantId: activeTenantId,
    action: "document.read",
    decision
  });

  if (decision.effect !== "Permit") {
    return notFoundOrForbidden();
  }

  // Chỉ lấy/trả trường được phép, không serialize entity thô.
  const document = await db.loadDocumentInTenant({
    id: documentId, tenantId: activeTenantId
  });
  if (!document) return notFound();
  return ok(toAuthorizedDocumentView(actor, document, decision));
}
~~~

Đây là **pseudocode**: implementation thật cần bảo đảm quyết định vẫn đúng với resource hiện hành, không xảy ra race làm document đổi parent/tenant/owner sau khi path được lấy. Với dữ liệu nhạy cảm hoặc đọc yêu cầu snapshot nhất quán, có thể cần truy vấn và đánh giá trong một transaction/snapshot, version pinning hoặc cơ chế phù hợp; không coi Permit ở đầu request là vĩnh viễn.

**Đọc cũng có TOCTOU:** Nếu document được chuyển khỏi folder được phép trong lúc xử lý, PEP không được vô ý trả dữ liệu theo ancestry cũ khi yêu cầu chính sách đòi đánh giá tại thời điểm phục vụ. Độ mới quyết định và mức nhất quán phải được định nghĩa theo rủi ro.

## 15. Thay đổi parent, owner và tenant tác động ra sao?

Inheritance khiến quyền có thể thay đổi **mà không cần sửa role/ACL trên document**.

### Tình huống chuyển folder

~~~text
T1: Project P-1 owner Lan
      Folder F-1
        Document D-1 (owner Minh, inherit)

T2: Document D-1 được chuyển sang Project P-2 (owner Hoa)

Sau move:
  Lan không còn inherited access qua P-1 đối với D-1.
  Hoa có thể có inherited read từ P-2, nếu policy cho phép.
  Minh vẫn là direct owner D-1 nếu không có transferOwnership.
~~~

Nếu hệ thống lưu cache `canRead(Lan,D-1)=true`, phải invalidate hoặc hết hạn theo policy khi `D-1.parentId` đổi. Không được để quyền cũ tồn tại vô thời hạn chỉ vì role và direct owner chưa đổi.

### Đổi owner project

Owner `P-1` chuyển từ Lan sang Hà:

- Quyền kế thừa của Lan trên document con có thể mất hiệu lực.
- Hà có thể có quyền đọc kế thừa theo rule.
- Direct owner của `D-1` vẫn là Minh nếu nghiệp vụ không yêu cầu chuyển.
- Các decision cache phụ thuộc ancestry phải được cập nhật/thu hồi.
- Audit cần ghi *ai* thay owner project, owner cũ/mới và ảnh hưởng policy liên quan.

### Đổi tenant

**Không cho phép chuyển tenant bằng PATCH `tenantId` thông thường**. Nếu có quy trình chuyển tài nguyên giữa tenant, phải xác minh quyền ở tenant nguồn/đích, ràng buộc parent–child, owner/membership/grants, dữ liệu nhạy cảm, retention, audit và các bản copy. Kế thừa **không được vượt tenant** chỉ vì parent ID có thể được tìm thấy trong database.

### Xóa parent hoặc owner rời tổ chức

Nếu owner bị suspended hoặc xóa membership, hệ thống cần quy trình quản trị tài nguyên mồ côi:

- Không tự cấp ownership cho người truy cập đầu tiên.
- Không cho mọi tenant admin “nhận” toàn bộ object nếu policy không cho phép.
- Có process reassign, approval, audit và chính sách retention.
- Đánh giá lại inherited grants khi parent bị xóa/move/archived.

## 16. Kế thừa quyền khi có nhiều parent hoặc shortcut

Một số hệ thống cho document xuất hiện ở nhiều folder qua shortcut/alias. **Thấy một link trong folder không tự chứng minh document thuộc folder đó về quyền sở hữu.**

### Mô hình single-parent

Mỗi resource có đúng một `parentId`; đường ancestry là một chuỗi. Quy tắc inheritance có thể được định nghĩa đơn giản và truy vấn dễ kiểm soát.

### Mô hình multi-parent hoặc DAG

Nếu resource có nhiều parent:

~~~text
Folder F-1 (owner Lan) ---\
                           Document D-1 (owner Minh)
Folder F-2 (owner Hoa) ---/
~~~

Cần trả lời:

- **Một** parent cho phép đọc đã đủ Permit hay phải xét tất cả?
- Explicit deny từ một nhánh có chặn allow từ nhánh còn lại không?
- Shortcut là **quan hệ hiển thị** hay **quan hệ sở hữu**?
- Khi bỏ một parent, quyền từ nhánh đó có bị thu hồi không?
- Nếu một parent thuộc tenant khác, liên kết ấy có được policy cross-tenant cấp riêng không?

Một lựa chọn an toàn là **không kế thừa qua shortcut** trừ khi có grant chia sẻ tường minh; nếu hỗ trợ DAG, phải định nghĩa thuật toán kết hợp đường đi, visited set và deny-precedence. **Không tự lấy path đầu tiên** mà bỏ qua các nhánh có deny bắt buộc.

## 17. Chống vòng lặp, độ sâu lớn và lỗi graph

Một graph không hợp lệ:

~~~text
P-1 -> F-1 -> F-2 -> P-1
~~~

Nếu engine đệ quy không có visited set, nó có thể:

- Lặp vô hạn hoặc gây quá tải.
- Trả kết quả không ổn định.
- Tạo đường sở hữu sai dẫn tới Permit trái quyền.

Biện pháp:

1. **Validation khi tạo/move parent**: không cho node thành ancestor của chính nó.
2. **Composite tenant foreign key**: cấm parent khác tenant trong mô hình single-tenant tree.
3. **Visited set** ở graph traversal.
4. **Max depth/timeout** rõ ràng, reject nếu graph chưa được giải quyết đầy đủ.
5. **Bản ghi parent/owner version** để phát hiện change trong khi đánh giá.
6. **Monitoring** graph có cycle, orphan, parent type sai hoặc độ sâu bất thường.

**Giới hạn độ sâu không được biến thành cơ chế “cắt bớt graph rồi vẫn Permit”.** Nếu policy cần xét toàn chuỗi, thiếu phần dữ liệu nghĩa là không có quyết định đáng tin.

## 18. Cache, revocation và tính nhất quán của quyền kế thừa

Quyền inherited đặc biệt nhạy với thay đổi **ở một node cha**: chuyển ownership của project có thể ảnh hưởng hàng nghìn document con.

### Cache key cần đủ chiều

~~~text
Không đủ:
  canRead:user-lan:document-D1

Tối thiểu cần cân nhắc:
  actor / effective subject
  action
  resource + tenant
  parent/owner/ACL lineage version
  role/membership version
  policy version
  relevant context (classification, status, step-up...)
~~~

Không nhất thiết phải ghép toàn bộ thành một chuỗi key; có thể dùng version stamps, invalidation events hoặc TTL. Nhưng cache **không được bỏ qua dữ kiện** làm thay đổi quyết định.

### Thu hồi hiệu lực

Khi Hà chuyển owner project, một số thiết kế chọn:

- **Versioned ancestry:** ghi version của parent relation và kiểm nó khi dùng cached Permit.
- **Event invalidation:** phát sự kiện `resource.parent.changed` hoặc `resource.owner.changed` và xóa cache liên quan.
- **Short TTL:** giảm khoảng stale nhưng không bảo đảm thu hồi tức thời.
- **Fresh check:** action nhạy cảm tái đánh giá mỗi request hoặc tại điểm commit.

Một quyết định cũ có thể tiếp tục được sử dụng một khoảng thời gian nếu hệ thống có cache bất đồng bộ. Rủi ro chấp nhận được và mục tiêu thu hồi phải được quy định; **không hứa tính tức thời tuyệt đối nếu kiến trúc không bảo đảm**.

### Export hoặc job nền

Một job export được tạo lúc Lan còn là owner project có thể chạy sau khi project được chuyển cho Hà. Cần chính sách:

- Quyền được chốt tại thời điểm tạo job hay tái đánh giá lúc worker chạy?
- Nếu parent/owner đã đổi, có hủy job hoặc thu hẹp tập dữ liệu không?
- Tải file kết quả có cần kiểm quyền hiện tại không?
- Dữ liệu cũ đã xuất vào file cần TTL, encryption, ACL và xóa theo hợp đồng nào?

Không dùng service account có quyền DB rộng để bỏ qua vấn đề lineage hoặc cấp toàn bộ dữ liệu cho user.

## 19. TOCTOU tại điểm ghi

Giả sử ứng dụng khác cho phép **owner project cập nhật metadata một số document con**. Cần policy riêng cho `document.updateMetadataInherited` thay vì mượn quyền `document.read`.

~~~text
T1: Lan là owner project P-1 chứa D-1 -> PDP Permit.
T2: D-1 chuyển sang project P-2 thuộc Hoa.
T3: Handler vẫn sửa metadata D-1 theo decision tại T1.
~~~

Nếu action cho phép inherited write, **conditional update phải ràng buộc ancestry hoặc snapshot/version đã đánh giá**, đồng thời kiểm role, tenant, status, deny và resource thật.

### Update chỉ dành cho direct owner trong ví dụ chính

~~~sql
UPDATE resources AS d
SET lifecycle_status = 'approved',
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :verified_document_id
  AND d.resource_type = 'document'
  AND d.owner_user_id = :authenticated_actor_id
  AND d.lifecycle_status = 'draft'
  AND d.version = :expected_document_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :authenticated_actor_id
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

Đây **chưa là policy hoàn chỉnh**: phải kiểm actor được phép thực hiện **action chuyển trạng thái** ở tầng role/permission và các ràng buộc SoD/workflow. Không được coi quyền `document.update` tự bao gồm `document.approve`. SQL chỉ minh họa **ràng buộc owner/tenant/state/version** khi ghi; nếu nghiệp vụ dùng action `document.approve`, phải bổ sung guard action đúng.

Nếu UPDATE trả 0 row thì PEP không được báo đã cập nhật thành công. Với nguồn role/ACL khác database, cần thiết kế transaction, locking, độ mới policy và cơ chế đồng bộ thích hợp để ngăn Permit stale tạo side effect.

### Đổi parent phải là một action có kiểm soát

Move document từ folder này sang folder khác có thể **thay đổi căn cứ quyền**. Một action `document.move` nên xác minh:

1. Actor có quyền move trên **document nguồn**.
2. Actor có quyền đưa document vào **parent đích**.
3. Parent và document ở đúng tenant, hoặc có workflow cross-tenant được phép.
4. Không tạo cycle hoặc loại parent không hợp lệ.
5. Không vi phạm classification, retention, legal hold hoặc resource lock.
6. Transaction cập nhật parent + version, audit old/new parent, invalidation cache/ACL.

Không cho một PATCH nội dung thông thường đổi `parentId` nếu action này chưa được cấp.

## 20. List/search, file và field-level khi dùng inheritance

### Danh sách được phép

Một API `GET /projects/P-1/documents` không được trả **mọi document** chỉ vì Lan là owner `P-1`. Nếu một folder ở giữa `break` hoặc document restricted, những resource đó có thể bị Deny.

~~~text
Không đủ:
  SELECT * FROM documents WHERE project_id = 'P-1';
  trả cho owner của project.

Cần:
  xác minh tenant/role/action;
  tìm tập document có đường inherited access hợp lệ;
  trừ các explicit deny và restricted không được phép;
  áp field-level projection;
  rồi mới count, sort, paginate, aggregate và response.
~~~

Nếu áp filter quyền **sau** phân trang, user có thể nhận danh sách thiếu trang hoặc suy ra số lượng tài liệu restricted. Cần query được phép ở database/search index trước các phép tổng hợp và phân trang, hoặc engine có cơ chế nhất quán tương đương.

### Attachment và child resource

`attachment.download` **không tự có** chỉ vì có `document.read`:

- Attachment phải thuộc document cha thật, trong đúng tenant.
- Policy phải định nghĩa download có được kế thừa không.
- File restricted có thể có quy tắc chặt hơn document.
- Signed URL cần audience, expiry và quy tắc thu hồi.
- Không trả `storageKey` hoặc URL nếu chưa có Permit.

### Field nhạy cảm

Một owner project có thể đọc tên tài liệu nhưng **không được xem `salary`, `bankAccount` hoặc `riskNote`** nằm trong document. Field-level policy phải áp sau khi xác nhận object-level access, không phải “parent owner có Permit nên serialize toàn bộ object”.

### Tìm kiếm và thống kê

Search autocomplete, snippets, facets, count và aggregate có thể tiết lộ resource bị ngắt kế thừa. Không chỉ lọc kết quả chi tiết; **mọi kênh trả dữ liệu** cần dùng cùng điều kiện tenant, ancestry, deny và field scope.

## 21. Chia sẻ, delegation và ownership inheritance

### Resource share khác ownership inheritance

Một người có thể chia sẻ document `D-1` cho Hoa chỉ quyền đọc. Grant đó **không biến Hoa thành owner của `D-1` hay folder cha**, và không tự lan sang tất cả sibling documents.

~~~json
{
  "tenantId": "T-A",
  "resourceId": "D-1",
  "subjectId": "user-hoa",
  "relation": "viewer",
  "allowedActions": ["document.read"],
  "inheritsToDescendants": false,
  "expiresAt": "2026-12-31T00:00:00Z"
}
~~~

Grant là ví dụ; `inheritsToDescendants` cần được PAP/policy quy định, không phải một cờ do bên nhận tự khai.

### Acting owner/delegation

Lan có thể tạm ủy quyền cho Hà quản lý folder trong thời gian nghỉ phép. Một delegation nên có:

- Delegator, delegate, tenant và resource scope.
- Các action cụ thể được phép.
- Thời hạn, trạng thái phê duyệt và khả năng thu hồi.
- Quy tắc nó có kế thừa xuống descendants hay không.
- Audit actor thực, effective subject nếu có và người ủy quyền.

**Không đồng nhất delegation với việc đổi owner thật.** Nếu cần chuyển ownership vĩnh viễn, dùng action transferOwnership riêng có kiểm soát và audit.

### Cross-tenant share

Một tài liệu từ tenant `T-A` có thể được chia sẻ cho đối tác `T-B` theo một grant riêng. Điều đó không được làm cho owner project `T-B` có quyền kế thừa trên **toàn bộ cây `T-A`**. Cross-tenant access cần policy riêng theo subject/resource/action/field/expiry, không mở bằng việc tạo parent liên tenant tùy tiện.

## 22. Audit và quản lý thay đổi inheritance

Khi PDP cho phép truy cập qua inherited owner, audit nên ghi **căn cứ quyền** để giải thích quyết định.

~~~json
{
  "event": "authorization.ownership_inheritance",
  "requestId": "req-1101",
  "actorId": "user-lan",
  "action": "document.read",
  "resourceId": "D-1",
  "tenantId": "T-A",
  "effect": "Permit",
  "basis": "inherited-owner",
  "matchedAncestorId": "P-1",
  "policyId": "document.read.inherited-owner.v1",
  "lineageVersion": "lineage-12",
  "executionOutcome": "Succeeded",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Một event khi move parent:

~~~json
{
  "event": "resource.parent_changed",
  "actorId": "user-admin-7",
  "tenantId": "T-A",
  "resourceId": "D-1",
  "oldParentId": "F-1",
  "newParentId": "F-9",
  "reason": "Approved project transfer",
  "versionBefore": 4,
  "versionAfter": 5,
  "timestamp": "2026-11-28T10:05:00Z"
}
~~~

Không log nội dung nhạy cảm hoặc token chỉ để giải thích ownership. Đối với Deny, cần phân biệt `NO_INHERITED_OWNER`, `TENANT_MISMATCH`, `PATH_INCOMPLETE`, `EXPLICIT_DENY` và `POLICY_UNAVAILABLE` trong telemetry nội bộ, nhưng không nhất thiết trả lý do chi tiết cho client vì có thể lộ sự tồn tại của resource.

### Chỉ số giám sát

- Tỷ lệ quyết định dựa trên **direct owner** so với **inherited owner**.
- Số graph lỗi: chu trình, orphan, cross-tenant parent, child/parent type sai.
- Độ trễ tìm ancestor và timeout từ PIP.
- Thời gian hiệu lực thu hồi sau parent move/ownership transfer.
- Các request tới resource bị break inheritance.
- **Số side effect khi không có Permit cuối cùng hợp lệ phải bằng 0**.

## 23. Ma trận kiểm thử ownership inheritance

Giả sử:

- Minh: `editor` active tại `T-A`, owner của `D-1`, `D-2`.
- Lan: `viewer` active tại `T-A`, owner của `P-1`.
- An: `viewer` active tại `T-A`, owner của `F-1`.
- Hoa: `editor` active tại `T-B`, không có membership tại `T-A`.
- `P-1` (T-A, owner Lan) → `F-1` (T-A, owner An) → `D-1` (T-A, owner Minh, normal, draft, inherit).
- `D-2` cùng folder nhưng `inheritanceMode=break`.
- `D-3` (T-A, restricted, owner Minh, inherit).
- `D-9` thuộc `T-B`.

| Yêu cầu | Kỳ vọng | Nguyên nhân |
| --- | --- | --- |
| Minh đọc `D-1` | **Permit** | Direct owner + role read + tenant |
| Lan đọc `D-1` | **Permit** | Owner project ancestor, document normal và path hợp lệ |
| An đọc `D-1` | **Permit** | Owner folder ancestor |
| Lan sửa `D-1` | **Deny** | Role viewer thiếu update; inherited owner không có update |
| An có role editor nhưng không direct owner, thử sửa `D-1` | **Deny** | Policy update yêu cầu direct owner |
| Minh sửa `D-1` | **Permit** | Editor + direct owner + draft |
| Lan đọc `D-2` | **Deny** | Inheritance break tại document |
| An đọc `D-2` | **Deny** | Break chặn cả owner folder |
| Minh đọc `D-2` | **Permit** | Break không chặn direct owner theo ví dụ |
| Lan đọc `D-3` | **Deny** | Restricted không cho inherited read |
| Hoa đọc `D-1` dù owner của một project ở `T-B` | **Deny** | Không có membership trong tenant resource |
| Actor có role nhưng path trỏ sang `T-B` | **Deny** | Graph/tenant không hợp lệ |
| Actor có inherited allow nhưng explicit deny áp dụng | **Deny** | Deny-overrides trong ví dụ |
| Parent chain gặp cycle/orphan | **Deny** cho inherited access | Không có path hoàn chỉnh đáng tin |
| Lan có Permit cache, `D-1` chuyển folder trước response | Không dùng Permit stale trái policy | Parent/version đã đổi |
| PDP/PIP timeout | **Không thực thi** | Fail closed |
| Lan thử share `D-1` chỉ từ inherited read | **Deny** | Không có permission share |
| User gửi `parentId=P-1` tự khai để được đọc `D-9` | **Deny** | Parent thật và tenant phải từ database |

### Unit test TypeScript với `node:test`

Ví dụ test cho `decideDocumentAccess` ở mục 13:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const actor: Actor = { id: "lan", authenticated: true };
const membership: Membership = {
  userId: "lan",
  tenantId: "T-A",
  status: "active",
  roles: ["viewer"]
};

const project: ResourceNode = {
  id: "P-1", tenantId: "T-A", type: "project",
  parentId: null, ownerId: "lan",
  inheritanceMode: "inherit", classification: "normal",
  status: "draft", version: 1
};
const folder: ResourceNode = {
  id: "F-1", tenantId: "T-A", type: "folder",
  parentId: "P-1", ownerId: "an",
  inheritanceMode: "inherit", classification: "normal",
  status: "draft", version: 1
};
const document: ResourceNode = {
  id: "D-1", tenantId: "T-A", type: "document",
  parentId: "F-1", ownerId: "minh",
  inheritanceMode: "inherit", classification: "normal",
  status: "draft", version: 1
};

const context: VerifiedContext = {
  activeTenantId: "T-A", explicitDeny: false
};

function effect(overrides: {
  actor?: Actor;
  action?: string;
  path?: readonly ResourceNode[] | null;
  membership?: Membership | null;
  context?: VerifiedContext;
} = {}): Decision["effect"] {
  return decideDocumentAccess({
    actor: overrides.actor ?? actor,
    action: overrides.action ?? "document.read",
    path: overrides.path === undefined
      ? [document, folder, project] : overrides.path,
    membership: overrides.membership === undefined
      ? membership : overrides.membership,
    context: overrides.context ?? context
  }).effect;
}

test("project owner được đọc normal document qua inheritance", () => {
  assert.equal(effect(), "Permit");
});

test("break ở document chặn owner ancestor", () => {
  assert.equal(effect({
    path: [{ ...document, inheritanceMode: "break" }]
  }), "Deny");
});

test("document restricted không tự mở quyền đọc kế thừa", () => {
  assert.equal(effect({
    path: [{ ...document, classification: "restricted" },
      folder, project]
  }), "Deny");
});

test("ancestor owner không tự có permission update", () => {
  assert.equal(effect({ action: "document.update" }), "Deny");
  assert.equal(effect({
    action: "document.update",
    membership: { ...membership, roles: ["editor"] }
  }), "Deny");
});

test("direct owner có editor + draft thì được update", () => {
  assert.equal(effect({
    actor: { id: "minh", authenticated: true },
    action: "document.update",
    membership: { ...membership, userId: "minh", roles: ["editor"] }
  }), "Permit");
});

test("khác tenant, explicit deny và deny chưa xác minh", () => {
  assert.equal(effect({
    context: { ...context, activeTenantId: "T-B" }
  }), "Deny");
  assert.equal(effect({
    context: { ...context, explicitDeny: true }
  }), "Deny");
  assert.equal(effect({
    context: { ...context, explicitDeny: null }
  }), "Deny");
});

test("path không đầy đủ, sai cạnh và cycle bị từ chối", () => {
  assert.equal(effect({ path: [document, folder] }), "Deny");
  assert.equal(effect({
    path: [document, { ...folder, id: "F-wrong" }, project]
  }), "Deny");
  assert.equal(effect({
    path: [document, { ...folder, parentId: "D-1" }, document]
  }), "Deny");
});

test("role suspended và action chưa định nghĩa bị từ chối", () => {
  assert.equal(effect({
    membership: { ...membership, status: "suspended" }
  }), "Deny");
  assert.equal(effect({ action: "document.share" }), "Deny");
});
~~~

**Giới hạn của unit test:** các node test là fake object có thể bị sửa tùy ý trong code. Integration test phải chứng minh **PIP chỉ lấy parent chain thật và không tin chuỗi do client gửi**. Test một policy function cũng chưa chứng minh mọi route/worker đều gọi PEP.

## 24. Integration test và kiểm thử đồng thời

### Các test bắt buộc

1. **IDOR/BOLA:** user của folder `F-1` đổi ID thành document ngoài cây; không đọc được.
2. **Tenant boundary:** link parent ở `T-A` trỏ `T-B` bị schema hoặc policy từ chối.
3. **Break inheritance:** owner ancestor không còn đọc sau khi child chuyển sang `break`.
4. **Direct owner không bị mất quyền oan:** break không tự chặn direct owner nếu policy cho phép.
5. **Role permission:** owner project không có `document.read` thì không được đọc.
6. **Action separation:** Permit `document.read` không cấp `document.update/delete/share`.
7. **Sensitive field:** document được đọc nhưng field restricted không rò trong JSON, GraphQL hoặc export.
8. **Recursive graph:** cycle, parent mồ côi, quá depth, multi-parent không hỗ trợ đều fail closed.
9. **Parent move:** sau move, cached inherited permission của ancestor cũ không dùng lại.
10. **Owner change:** owner mới hưởng đúng policy, owner cũ bị thu hồi theo mục tiêu freshness.
11. **Explicit deny:** deny ở resource/ancestor đúng scope chặn inherited allow.
12. **Bulk/list:** kiểm từng item và lọc tập trước count/pagination.
13. **Attachment/signed URL:** file không thể tải chỉ vì quyền đọc metadata của folder.
14. **Background export:** worker không dùng role kỹ thuật để bỏ inherited scope.
15. **PIP/PDP failure:** timeout, malformed path, stale snapshot không tạo Permit.
16. **Mass assignment:** PATCH body chứa `ownerId`, `parentId`, `tenantId` không tạo quyền.
17. **TOCTOU:** role/grant/parent/owner/status đổi sau khi đánh giá và trước commit.

### Test race condition theo barrier

~~~text
1. Tạo D-1 dưới F-1 của P-1 (owner Lan).
2. Request R1 của Lan đánh giá quyền đọc D-1 -> Permit qua P-1.
3. Tạm dừng R1 trước khi trả dữ liệu nhạy cảm.
4. Request R2 chuyển D-1 sang F-9 thuộc project Hoa, commit.
5. Tiếp tục R1.
6. Theo hợp đồng consistency/freshness đã định:
   - Tái đánh giá và chặn nếu Permit cũ không còn hợp lệ, hoặc
   - Dùng snapshot có thời điểm rõ đã được policy chấp nhận.
7. Bảo đảm không ghi audit sai rằng quyết định cũ vẫn mới nhất.
~~~

Với **action ghi** cần điều kiện mạnh hơn: nếu authorization phụ thuộc parent/ancestor, transaction phải bảo đảm ancestry/permission vẫn hợp lệ tại thời điểm commit theo mô hình consistency yêu cầu. Không chỉ kiểm `document.version` nếu parent có thể đổi nhưng version document không đổi.

### Không chỉ kiểm mã HTTP

Khi Deny/Indeterminate, hãy kiểm:

~~~text
Response:    Không có body/metadata tài liệu trái quyền.
Database:    Không có row bị cập nhật/xóa/move trái quyền.
Queue:       Không có event hoặc job trái quyền.
ObjectStore: Không phát signed URL hoặc file vượt scope.
Cache:       Không phục hồi Permit từ lineage cũ.
Audit:       Decision/Execution phản ánh đúng trạng thái.
~~~

Một response `403` trả sau khi đã phát event hoặc ghi database **không phải thực thi bảo mật đúng**.

## 25. Bài tập tình huống: dự án chứa folder riêng tư

Một ứng dụng quản lý thiết kế có:

~~~text
Tenant T-A
  Project Website P-W: owner Lan
    Folder Public F-P: owner Minh, inherit
      Document Specs D-S: owner Minh, normal, inherit
    Folder HR F-H: owner Hà, break
      Document Salary D-L: owner Hà, restricted, inherit

Tenant T-B
  Project Client P-C: owner Hoa
    Document Contract D-C: owner Hoa
~~~

Role tại `T-A`:

- Lan: viewer, có `document.read`.
- Minh: editor, có `document.read` và `document.update`.
- Hà: editor và thêm quyền đọc tài liệu `restricted` của mình sau điều kiện chính sách.
- Hoa chỉ có role ở `T-B`.

Chính sách:

1. Owner ancestor được đọc document `normal` qua chain `inherit`, không có quyền update kế thừa.
2. Folder `break` chặn mọi quyền từ ancestors phía trên, **không xóa owner trực tiếp hoặc grant cục bộ**.
3. Restricted chỉ direct owner với các điều kiện bảo mật riêng được đọc.
4. Role/membership phải active trong tenant của document.

### Câu hỏi

1. Lan có được đọc `D-S` không? Vì sao?
2. Lan có được đọc `D-L` nếu là project owner?
3. Minh có được sửa `D-S`?
4. Minh có được sửa `D-L` khi biết ID?
5. Hoa có được đọc `D-S` do cùng là owner một project khác?
6. Nếu `F-P` đổi `inheritanceMode=break`, quyền của Lan trên `D-S` thay đổi thế nào?
7. Nếu `D-S` chuyển sang `F-H`, quyền Lan/Minh/Hà thay đổi ra sao và cần audit gì?
8. Nếu Lan được delegated `document.share` trên `F-P`, delegation đó có tự cho share `D-L` hoặc các project tenant khác không?
9. Nếu cached Permit của Lan còn sau khi `F-P` chuyển owner, cần xử lý ra sao?

### Gợi ý giải

1. **Có thể Permit:** Lan có `document.read` ở `T-A`, là owner `P-W`, `F-P` và `D-S` bật inherit, `D-S` normal.
2. **Không:** `F-H` là điểm break; `D-L` còn restricted, không tự kế thừa từ project owner.
3. **Có thể Permit:** Minh là direct owner `D-S`, role editor đúng tenant, document ở trạng thái cho phép theo policy update.
4. **Không:** Minh không phải owner `D-L` và không có permission/relationship thích hợp.
5. **Không:** Owner project `T-B` không có quyền tại `T-A`; ID không phải căn cứ quyền.
6. **Mất inherited read của Lan** qua `F-P`; Minh vẫn có quyền direct owner của `D-S` theo role/policy.
7. Cần đánh giá lại ancestor path mới, `inheritanceMode` của document và folder đích, classification; audit old/new parent và invalidation. Không được coi việc move tự chuyển direct owner trừ khi có rule riêng.
8. **Không:** delegation phải có action, resource scope, tenant, thời hạn và inheritance rule rõ; không tự lan sang folder break hoặc tenant khác.
9. Invalidate hoặc kiểm lineage version/TTL và tái đánh giá theo action; không dùng Permit stale vượt yêu cầu thu hồi.

### Bài thực hành

Hãy định nghĩa thêm action `document.move` và một policy cho phép **owner folder nguồn** hoặc **owner trực tiếp của document** đề xuất di chuyển, nhưng chỉ người có quyền ghi vào folder đích mới được xác nhận. Tạo ít nhất tám ca test âm: khác tenant, parent type sai, cycle, missing role, restricted blocked, permission bị thu hồi, move đồng thời và forged parentId.

## 26. Checklist thiết kế ownership inheritance an toàn

- [ ] Phân biệt direct owner metadata với quyền kế thừa từ owner resource cha.
- [ ] Xác định rõ action được inherit; không bật wildcard `inheritAll` thiếu kiểm soát.
- [ ] Định nghĩa direct parent hay all ancestors, giới hạn depth, loại resource và loại cạnh hợp lệ.
- [ ] Có rule break inheritance, explicit deny và thứ tự kết hợp policy rõ ràng.
- [ ] RBAC/permission theo tenant và object-level vẫn là điều kiện bắt buộc; ownership không cấp quyền toàn hệ thống.
- [ ] Parent/owner/tenant/classification lấy từ nguồn có thẩm quyền, không tin body/header của client.
- [ ] Foreign key ghép bảo vệ parent và child cùng tenant khi mô hình yêu cầu.
- [ ] Graph traversal có visited set, cycle detection, max depth và kiểm path completeness.
- [ ] Orphan/malformed/stale path không được tạo Permit inherited.
- [ ] Kế thừa quyền đọc không tự mở update, delete, share, transferOwnership hay export.
- [ ] Move resource, đổi owner/parent, thay inheritance mode phải qua action riêng có kiểm soát.
- [ ] Quan hệ delegation, ACL cục bộ và cross-tenant sharing có scope, thời hạn, quyền cấp và thu hồi riêng.
- [ ] PEP server-side bao phủ REST, GraphQL, service, list/search/count, file, export và background job.
- [ ] Dữ liệu restricted và field nhạy cảm có rule riêng, không được lộ từ owner project.
- [ ] Caches/decision theo actor, tenant, action, resource, lineage, policy version và context.
- [ ] Có cơ chế re-evaluate/transaction/conditional write chống TOCTOU khi parent hoặc owner đổi.
- [ ] Thiếu dữ liệu PIP, PDP lỗi, decision sai scope, deny bắt buộc chưa xác minh => **không thực thi**.
- [ ] Audit ghi căn cứ direct/inherited, matched ancestor, policy/lineage version và execution outcome.
- [ ] Test BOLA/IDOR, cross-tenant, break, deny, graph cycle, move, revoke và negative side effects.
- [ ] Khi thêm loại resource/action mới, review inheritance policy trước khi cho phép mặc định.

## 27. Ghi nhớ

**Ownership inheritance không có nghĩa “owner của parent được toàn quyền trên mọi child”.** Nó là một **quy tắc cấp quyền dựa trên quan hệ cha–con**, chỉ tồn tại khi policy xác định rõ action, chiều và độ sâu kế thừa, điểm ngắt, ngoại lệ và tenant boundary. Owner trực tiếp của document có thể vẫn khác owner của project; inherited read không tự trở thành update, share hay transfer. Muốn Permit, server phải kết hợp **subject – action – resource – context**, role/permission, membership active đúng tenant, đường ancestry đáng tin, classification và các deny/obligations bắt buộc. Parent/owner/grant có thể đổi trong khi xử lý, nên phải kiểm freshness, transaction và thu hồi cache. Khi path không đầy đủ, tenant sai hoặc PDP/PIP lỗi, PEP phải **deny by default / fail closed**; kiểm thử phải chứng minh **không có dữ liệu hay side effect nào vượt ngoài quyền sở hữu và quyền kế thừa đã được cấp**.
