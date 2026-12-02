# Permission theo scope — Giới hạn quyền theo phạm vi tài nguyên

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, một quyết định cấp quyền phải gắn với **principal**, **action**, **resource** và **context**. Chương **Permission model** giải thích cách biểu diễn quyền sao cho hệ thống không chỉ biết *được làm gì*, mà còn biết *được làm trên phần nào của hệ thống*. Bài **Permission theo scope** tập trung vào yếu tố **phạm vi hiệu lực của permission** (*permission scope*).

Sau bài học, bạn có thể:

1. Phân biệt tên permission, grant, role binding và **scope**; giải thích vì sao permission không có phạm vi dễ tạo quyền vượt nhu cầu.
2. Thiết kế phạm vi quyền cho **tenant, workspace, project, folder và một đối tượng cụ thể**, nhận biết quan hệ cha–con và giới hạn của kế thừa.
3. Kết hợp scope với **RBAC**, **ABAC**, ACL cấp đối tượng, chủ sở hữu và context mà không làm nhầm lẫn quyền ở tenant khác.
4. Xây dựng kiểm tra quyền tại server cho từng resource và truy vấn danh sách, bảo vệ trước BOLA/IDOR, sửa ID trên URL, thay đổi cây tài nguyên và TOCTOU.
5. Kiểm thử, audit, thu hồi và rà soát permission theo scope trong cả request đồng bộ lẫn service principal hoặc job bất đồng bộ.

## 1. Scope trả lời câu hỏi nào?

**Permission** mô tả một hành động có thể được thực hiện, ví dụ **document.read** hoặc **document.delete**. **Scope** mô tả ranh giới tài nguyên mà một grant hoặc role binding có hiệu lực.

Ví dụ: Minh được gán role **editor** trong **project-7** của tenant **north**. Dù role editor có permission **document.update**, không thể kết luận Minh có thể sửa mọi tài liệu trong tenant north hay ở tenant south.

~~~text
Ai?       principal = usr-minh
Làm gì?    action = document.update
Trên đâu?  scope = project:project-7 thuộc tenant:north
Đối tượng? resource = document:doc-42 thuộc project-7
Bối cảnh?  account active, membership hợp lệ, policy hiện hành, ...
~~~

Một grant minh họa có thể được biểu diễn:

~~~json
{
  "principalId": "usr-minh",
  "role": "editor",
  "scope": {
    "type": "project",
    "id": "project-7",
    "tenantId": "north"
  },
  "status": "active"
}
~~~

Grant trên có nghĩa principal nhận các permission của role trong scope được định nghĩa, **không có nghĩa** principal được gán một role editor trên mọi project.

**Công thức tư duy:**

~~~text
Permission hiệu lực =
  principal và grant hợp lệ
  AND action nằm trong permission của grant
  AND resource nằm trong scope được grant bao phủ
  AND tenant và quan hệ đối tượng được xác minh
  AND mọi điều kiện policy/context liên quan đều thỏa
  AND không có quy tắc từ chối ưu tiên
~~~

Không có bằng chứng **ALLOW** hợp lệ thì **DENY** (*deny by default*); khi không xác minh được dữ liệu cần thiết thì **fail closed**.

## 2. Phân biệt permission, role, binding và scope

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Permission / action** | Khả năng nghiệp vụ được xét | document.read, document.update, document.delete |
| **Role** | Nhóm permission theo nhiệm vụ | viewer, editor, project_admin |
| **Role binding** | Gán role cho principal trong một scope | usr-minh là editor ở project-7 |
| **Direct grant / ACL** | Cấp một action hoặc vai trò trực tiếp trên resource | usr-lan được đọc doc-42 |
| **Scope** | Phạm vi tài nguyên mà grant áp dụng | tenant:north, project:project-7, document:doc-42 |
| **Condition / ABAC** | Điều kiện bổ sung để được phép | account active, MFA, classification, thời hạn |
| **Effective permission** | Kết quả sau khi kết hợp tất cả nguồn quyền | Có thể cập nhật doc-42, không thể cập nhật doc-99 |

Một role có thể được định nghĩa giống nhau cho nhiều tenant nhưng các **binding** khác nhau sẽ mang phạm vi khác nhau. Do đó:

~~~text
role = editor
khác với
roleBinding = (usr-minh, editor, tenant:north/project:project-7)
~~~

Không thể suy từ tên role **admin**, **owner** hay **editor** rằng có quyền toàn hệ thống. Cần biết role đó gắn ở **đâu**, permission nào thật sự thuộc role và chính sách đang dùng thuật toán kết hợp nào.

### 2.1. Scope không giống context

Scope thường biểu diễn **tập tài nguyên**. Context là dữ liệu dùng để quyết định quyền tại thời điểm yêu cầu như MFA, thời gian, mục đích truy cập, trạng thái tài khoản hoặc thuộc tính của tài nguyên.

Ví dụ:

~~~text
grant scope = project:project-7
action = document.export

condition = resource.classification != "restricted"
            AND context.mfaVerified == true
~~~

Scope project-7 cho biết ứng viên đối tượng nào được xét; điều kiện ABAC còn có thể ngăn export một tài liệu nhạy cảm **ngay trong project-7**.

Cũng không nên dùng cột **ownerUserId** như bằng chứng scope duy nhất: quyền sở hữu có thể là một điều kiện policy riêng, có thể thay đổi và cần được truy xuất từ server.

## 3. Các cấp scope thường gặp

Một nền tảng SaaS có thể tổ chức tài nguyên theo thứ bậc:

~~~mermaid
flowchart TD
    S["Hệ thống"]
    S --> A["Tenant: north"]
    S --> B["Tenant: south"]
    A --> W1["Workspace: research"]
    A --> W2["Workspace: finance"]
    W1 --> P1["Project: project-7"]
    W1 --> P2["Project: project-8"]
    P1 --> D1["Document: doc-42"]
    P2 --> D2["Document: doc-99"]
    B --> W3["Workspace: support"]
    W3 --> P3["Project: project-20"]
    P3 --> D3["Document: doc-201"]
~~~

| Scope | Phạm vi ví dụ | Khi sử dụng |
| --- | --- | --- |
| **System / global** | Một tập chức năng toàn hệ thống được định nghĩa rõ | Quản trị hạ tầng chuyên biệt, rất hạn chế |
| **Tenant / organization** | Tài nguyên thuộc tenant north | Quản lý nội dung và membership của một tổ chức |
| **Workspace** | Các project trong workspace research | Cộng tác theo nhóm/phòng ban |
| **Project** | Tài nguyên trong project-7 | Quyền theo dự án |
| **Folder / subtree** | Folder và hậu duệ được policy cho kế thừa | Tài liệu có cấu trúc cây |
| **Object / resource instance** | Chỉ document doc-42 | Chia sẻ hoặc cấp quyền chính xác cho một đối tượng |
| **Field / operation-specific** | Chỉ đọc trường công khai hoặc chỉ xem báo cáo tổng hợp | Bảo vệ dữ liệu nhạy cảm, yêu cầu policy/obligation cụ thể |

**Tên scope và phạm vi không phải tiêu chuẩn chung của mọi framework.** Ứng dụng phải định nghĩa chính xác loại tài nguyên nào thuộc mỗi scope, cách xác định quan hệ và action nào được hỗ trợ.

Một quyền system/global cũng **không đồng nghĩa bỏ qua mọi ràng buộc tenant hoặc bảo mật**. Nếu có super-admin, cần quy tắc rõ, đặc quyền tối thiểu, audit và cơ chế kiểm soát riêng.

## 4. Quan hệ scope: bao phủ không tự động có nghĩa kế thừa

Có hai câu hỏi tách biệt:

1. Tài nguyên **có thuộc** một phạm vi không? Ví dụ doc-42 nằm trong project-7.
2. Permission được gán ở scope cha **có được áp dụng xuống** tài nguyên con không?

Câu trả lời cho (2) là **do chính sách định nghĩa**, không tự suy ra từ (1).

Ví dụ một hệ thống có quy tắc:

- Role **project_editor** ở project-7 được cấp **document.update** trên mọi document thuộc project đó, trừ các điều kiện chặn.
- Role **workspace_viewer** ở research được cấp **document.read** trên tài liệu thuộc mọi project trong research.
- Grant **document.read** trực tiếp tại doc-42 không được tự suy ngược thành quyền đọc project-7, workspace research hoặc doc-99.

~~~text
Binding: editor @ project-7
    -> Có thể áp dụng xuống doc-42 nếu rule cho phép
    -> Không áp dụng lên doc-99 ở project-8
    -> Không áp dụng lên project-7 của tenant khác
~~~

### 4.1. Không nhầm containment với các quan hệ khác

| Quan hệ | Ví dụ | Có tự mở rộng scope không? |
| --- | --- | --- |
| **Containment (chứa)** | Project chứa document | Chỉ khi policy cho quyền cha áp xuống con |
| **Ownership (sở hữu)** | User là owner của document | Không tự áp dụng các quyền của role; là một nguồn/điều kiện khác |
| **Reference/link** | Task tham chiếu document | Không; link không tự cấp quyền |
| **Membership** | User thuộc group | Có thể mang grant qua group theo policy, không phải chứa tài nguyên |
| **Share/delegation** | Document chia sẻ trực tiếp cho user | Chỉ action/resource/scope được cấp rõ |
| **Dependency** | Document có attachment | Chỉ liên quan xử lý nghiệp vụ; không tự mở quyền đọc attachment |

Với mô hình graph/DAG (một tài nguyên có nhiều quan hệ cha), phải định nghĩa **cạnh quan hệ nào cho phép kế thừa permission**. Không chạy tìm tất cả tổ tiên rồi coi mọi mối liên kết đều cấp quyền.

### 4.2. Điểm dừng kế thừa và từ chối tường minh

Một số hệ thống cho phép ngắt kế thừa ở thư mục nhạy cảm. Ví dụ folder **HR-private** dưới workspace research có chính sách **inheritPermissions=false**, lúc này quyền workspace_viewer không áp dụng xuống folder và tài liệu của nó nếu policy quy định như vậy.

Nếu có rule **DENY tường minh** ở resource hoặc policy bắt buộc theo tenant, hệ thống cần xác định thuật toán kết hợp, ví dụ **deny-overrides**. Với policy đó, dù có ALLOW từ role scope cha thì DENY liên quan vẫn chặn.

Không được giả định **ALLOW ở scope gần đối tượng nhất luôn thắng**, hay **quyền ở cha luôn thắng quyền ở con**. Đây là lựa chọn của permission model, phải ghi rõ và kiểm thử.

## 5. Tenant là ranh giới bảo vệ độc lập

Trong nhiều hệ thống SaaS, tenant là ranh giới dữ liệu và quản trị bắt buộc. Một binding:

~~~text
principal = usr-minh
role = tenant_admin
scope = tenant:north
~~~

không tự tạo quyền với resource thuộc tenant **south**.

Server phải xác định **tenant thực của resource** từ database/PIP có thẩm quyền. URL, header hay body như **X-Tenant-Id: north** chỉ là dữ liệu request, không đủ để chứng minh resource thuộc north hoặc caller là thành viên hợp lệ.

| Tình huống | Kết quả đúng |
| --- | --- |
| User là editor ở north, document thuộc north, trong project được cấp | Có thể PERMIT nếu các điều kiện khác thỏa |
| User là editor ở north, document thuộc south | DENY trừ policy chia sẻ xuyên tenant được thiết kế rõ |
| Client đặt đường dẫn north nhưng ID trỏ đến document của south | Không áp dụng role north cho document south |
| User có admin ở north và viewer ở south | Không dùng admin north để sửa document south |
| Service nhận tenantId từ job do client gửi | Phải xác minh tenant và scope từ nguồn tin cậy |

Nếu ứng dụng hỗ trợ **chia sẻ xuyên tenant**, cần một **mô hình rõ ràng về đối tượng chia sẻ, hành động, principal nhận và giới hạn dữ liệu**. Không được coi khả năng đổi tenant trên URL là cơ chế chia sẻ.

### 5.1. Tenant có thể chứa nhiều workspace và project

Không nên chỉ kiểm tra principal có membership trong tenant là đủ để xem mọi project. Một người có thể là **member** của north nhưng chỉ có **project_editor** ở project-7. Membership chứng minh thuộc tổ chức; role/project binding mới quyết định hành động trong phạm vi cụ thể.

Một số sản phẩm cấp role **tenant_viewer** có quyền đọc mọi project của tenant. Đó phải là rule đã được phê duyệt, không phải giả định chung.

## 6. RBAC scoped binding: cùng role, khác phạm vi

Xét ứng dụng tài liệu có role:

| Role | Các permission minh họa |
| --- | --- |
| viewer | document.read |
| editor | document.read, document.update |
| project_admin | document.read, document.update, project.manage |
| compliance_reader | document.read với điều kiện compliance riêng |

Các binding:

| Principal | Role | Scope |
| --- | --- | --- |
| usr-minh | editor | project:project-7 của north |
| usr-minh | viewer | project:project-8 của north |
| usr-lan | project_admin | project:project-8 của north |
| usr-lan | viewer | tenant:south |

Kết quả minh họa:

| Yêu cầu | Quyết định dự kiến |
| --- | --- |
| Minh sửa doc-42 thuộc project-7 | Có thể PERMIT |
| Minh sửa doc-99 thuộc project-8 | DENY nếu không có grant khác |
| Minh đọc doc-99 ở project-8 | Có thể PERMIT |
| Lan quản lý project-8 ở north | Có thể PERMIT |
| Lan sửa document ở south khi chỉ có viewer | DENY |
| Minh sửa doc-201 ở south | DENY |

Từ **có thể PERMIT** được dùng vì role và scope chỉ là điều kiện cần trong nhiều hệ thống: resource có thể bị khóa, ACL có DENY, ABAC yêu cầu MFA hoặc account không còn active.

## 7. ABAC bổ sung điều kiện cho scope

Scope quyết định **một nhóm tài nguyên đủ điều kiện xét quyền**. ABAC quyết định request cụ thể có thỏa các thuộc tính và điều kiện hay không.

Ví dụ một policy dành cho xuất tài liệu:

~~~text
PERMIT document.export khi:
  principal có grant export với scope bao phủ resource
  AND principal.active == true
  AND resource.tenantId == principal.allowedTenantId
  AND resource.classification != "restricted"
  AND context.mfaVerified == true
  AND grant.expiresAt > now (nếu có thời hạn)
~~~

Một user có role **exporter** tại workspace research nhưng không bật MFA vẫn có thể bị DENY. Tài liệu classification restricted trong workspace cũng có thể không được xuất.

**Các thuộc tính phải đáng tin:** owner, classification, legalHold, tenant, trạng thái membership và policy version được đọc từ server hoặc PIP đã xác thực. Không cho client gửi **classification=public**, **ownerId=me** hay **mfaVerified=true** để thay đổi quyền.

## 8. Scope trong policy decision: quy trình xét quyền

Một PEP/PDP có thể xử lý như sau:

~~~mermaid
flowchart TD
    A["PEP nhận request"] --> B["Xác thực principal"]
    B --> C["Chuẩn hóa action"]
    C --> D["Tải resource + tenant + ancestry thật"]
    D --> E["Kiểm tra membership/ủy quyền trong tenant"]
    E --> F["Lấy role binding, grant, ACL liên quan"]
    F --> G["Lọc các grant có scope bao phủ resource"]
    G --> H["Đánh giá ABAC, DENY và policy combining"]
    H --> I{"PERMIT hợp lệ?"}
    I -->|"Không / không đủ dữ liệu"| N["Deny by default, fail closed"]
    I -->|"Có"| J["PEP thực thi action có điều kiện"]
    J --> K["Audit principal/action/resource/scope/outcome"]
    N --> K
~~~

Thứ tự các kiểm tra có thể được tối ưu khác nhau, nhưng bất biến không đổi:

1. Principal phải được xác thực (trừ action công khai được cho phép rõ ràng).
2. Action phải đúng ngữ nghĩa nghiệp vụ, không chỉ phương thức HTTP.
3. Resource và tenant thực phải được xác minh từ nguồn có thẩm quyền.
4. Grant/role binding phải **bao phủ đúng resource** và còn hiệu lực.
5. Mọi giới hạn ABAC/deny/obligation bắt buộc phải được thực thi.
6. Không có PERMIT hợp lệ hoặc thiếu dữ liệu quan trọng thì không được thực hiện action.

**Đừng đưa kết quả PERMIT của một resource khác vào cache rồi tái sử dụng cho object mới.** Request xét quyền luôn cần ràng buộc với principal, action, resource, tenant và context.

## 9. Ví dụ TypeScript: đánh giá grant theo scope

Giả định sản phẩm có cây **tenant → workspace → project → document** và quy tắc rõ: grant document.read/update/delete ở tenant bao phủ document của tenant; grant workspace bao phủ document trong workspace; grant project bao phủ document trong project; grant object chỉ bao phủ document có ID khớp. Đây là **semantics minh họa của ứng dụng**, không phải mặc định của tất cả hệ thống.

Hàm dưới đây giả định principal, membership, metadata document và grant đã được **server kiểm chứng**. Mỗi grant đã được **materialize thành action cụ thể** từ role/ACL; không cho client tự tạo mảng grant.

~~~typescript
type Action = "document.read" | "document.update" | "document.delete";
type ScopeType = "tenant" | "workspace" | "project" | "document";
type Effect = "ALLOW" | "DENY";

type Principal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type Membership = {
  principalId: string;
  tenantId: string;
  active: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  workspaceId: string;
  projectId: string;
  classification: "internal" | "restricted";
  legalHold: boolean;
  deleted: boolean;
};

type Grant = {
  id: string;
  principalId: string;
  tenantId: string;
  action: Action;
  effect: Effect;
  scopeType: ScopeType;
  scopeId: string;
  active: boolean;
  expiresAtMs: number | null;
};

type TrustedContext = {
  nowMs: number;
  mfaVerified: boolean;
};

type Decision = "PERMIT" | "DENY";

function coversDocumentScope(
  grant: Grant,
  document: DocumentResource
): boolean {
  if (grant.tenantId !== document.tenantId) return false;

  switch (grant.scopeType) {
    case "tenant":
      return grant.scopeId === document.tenantId;
    case "workspace":
      return grant.scopeId === document.workspaceId;
    case "project":
      return grant.scopeId === document.projectId;
    case "document":
      return grant.scopeId === document.id;
  }
}

function isApplicableGrant(
  grant: Grant,
  principal: Principal,
  action: Action,
  document: DocumentResource,
  context: TrustedContext
): boolean {
  return (
    grant.active &&
    (grant.expiresAtMs === null ||
      grant.expiresAtMs > context.nowMs) &&
    grant.principalId === principal.id &&
    grant.action === action &&
    coversDocumentScope(grant, document)
  );
}

function decideDocumentAction(
  principal: Principal,
  membership: Membership | null,
  action: Action,
  document: DocumentResource,
  grants: readonly Grant[],
  context: TrustedContext
): Decision {
  // Từ chối các trạng thái và ranh giới chung trước.
  if (!principal.active || document.deleted) return "DENY";
  if (principal.activeTenantId !== document.tenantId) return "DENY";

  if (
    !membership?.active ||
    membership.principalId !== principal.id ||
    membership.tenantId !== document.tenantId
  ) return "DENY";

  // Ràng buộc ABAC có hiệu lực trên mọi grant trong ví dụ.
  if (
    document.classification === "restricted" &&
    !context.mfaVerified
  ) return "DENY";

  if (action === "document.delete" && document.legalHold) {
    return "DENY";
  }

  const matches = grants.filter(grant =>
    isApplicableGrant(grant, principal, action, document, context)
  );

  // Quy tắc kết hợp được chọn: DENY tường minh thắng ALLOW.
  if (matches.some(grant => grant.effect === "DENY")) return "DENY";
  if (matches.some(grant => grant.effect === "ALLOW")) return "PERMIT";

  return "DENY"; // Không có grant phù hợp: deny by default.
}
~~~

### 9.1. Kết quả với cùng principal và khác scope

Giả sử usr-minh có grant ALLOW document.update ở **project-7 của north**, còn doc-42 thuộc project-7 và doc-99 thuộc project-8.

~~~text
decide(document.update, doc-42) -> PERMIT nếu điều kiện khác hợp lệ
decide(document.update, doc-99) -> DENY
decide(document.update, doc-201 của south) -> DENY
~~~

Giả sử doc-42 có classification **restricted** và principal chưa có MFA hợp lệ, cả ba yêu cầu trên đều bị DENY theo ràng buộc ABAC của ví dụ.

**Giới hạn quan trọng của code:**

- Nó chỉ xét loại resource **document**, bốn loại scope và quy tắc kế thừa minh họa. Không tự áp dụng cho project.manage, billing hoặc object có nhiều parent.
- Quan hệ workspaceId/projectId của document phải được lấy từ nguồn đáng tin và kiểm tra đúng tenant, đúng hierarchy. Nếu metadata/ancestry thiếu hoặc mâu thuẫn, phải **fail closed**; không biến chuỗi rỗng thành một scope hợp lệ.
- Dữ liệu runtime phải được validate schema. TypeScript chỉ mô tả kiểu ở thời điểm biên dịch, không xác thực dữ liệu mạng.
- Không có explicit allow nào được suy từ ownership hoặc tên role; những quyền đó cần được materialize thành grant hoặc đánh giá bằng policy riêng.
- Rule DENY ưu tiên và ABAC được chọn **theo thiết kế ví dụ**. Engine khác có thể dùng policy combining khác; phải cố định và kiểm thử semantics.
- Chưa thể hiện obligation (lọc field), authz epoch, delegated scopes hoặc xử lý TOCTOU ở database.
- Không cho client gửi principal, membership, grants hoặc context.mfaVerified để PDP coi là nguồn tin cậy.

## 10. Ví dụ PostgreSQL: truy vấn được lọc theo tenant và scope

Giả sử database lưu:

- **documents**: id, tenant_id, workspace_id, project_id, title, deleted_at.
- **tenant_memberships**: user_id, tenant_id, status.
- **role_bindings**: user_id, tenant_id, role_id, scope_type, scope_id, active.
- **role_permissions**: role_id, resource_type, action.

Role binding scoped ở tenant/workspace/project/document; mọi ID scope phải được validate thuộc đúng tenant khi cấp binding.

Ví dụ sau truy xuất tài liệu **nếu** user có một role cho phép **document.read** với phạm vi bao phủ tài liệu.

~~~sql
-- $1: verified_user_id từ session/token hợp lệ
-- $2: requested_document_id
-- $3: verified_active_tenant_id được server xác minh

SELECT d.id, d.tenant_id, d.title
FROM documents AS d
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = $1
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
  )
  AND EXISTS (
    SELECT 1
    FROM role_bindings AS b
    JOIN role_permissions AS p
      ON p.role_id = b.role_id
    WHERE b.user_id = $1
      AND b.tenant_id = d.tenant_id
      AND b.active = TRUE
      AND p.resource_type = 'document'
      AND p.action = 'document.read'
      AND (
        (b.scope_type = 'tenant'
         AND b.scope_id = d.tenant_id)
        OR
        (b.scope_type = 'workspace'
         AND b.scope_id = d.workspace_id)
        OR
        (b.scope_type = 'project'
         AND b.scope_id = d.project_id)
        OR
        (b.scope_type = 'document'
         AND b.scope_id = d.id)
      )
  );
~~~

**Chú ý:** Query trên chỉ mô tả phần **tìm grant ALLOW qua RBAC**. Nó **chưa thực thi** explicit DENY, ABAC, quyền trực tiếp không qua role, trạng thái khóa dữ liệu, điều kiện thời hạn grant, hierarchy đặc biệt hay obligation. Vì vậy chỉ dùng được nếu chính sách ứng dụng đã xác định các điều kiện đó không liên quan, hoặc bước PDP/PEP khác kiểm tra đầy đủ trước khi trả dữ liệu. Không copy query này như một authorization engine hoàn chỉnh.

**Ràng buộc tenant phải xuất hiện ở mọi quan hệ cần bảo vệ.** Điều kiện b.tenant_id = d.tenant_id giúp ngăn một role binding của tenant khác được dùng cho tài liệu hiện tại, nhưng **chưa đủ** nếu hệ thống cho phép dữ liệu workspace/project sai tenant. Cần bảo vệ các foreign key, ownership relation và kiểm tra khi tạo/move resource.

### 10.1. Truy vấn danh sách cần giới hạn tại nguồn

Với endpoint **GET /documents**, không nên lấy mọi tài liệu rồi để UI tự ẩn tài liệu ngoài quyền. Tùy mô hình, hãy:

- Truy vấn với **predicate theo tenant và scope** ngay trong database, hoặc
- Lấy một tập ứng viên được giới hạn an toàn rồi đánh giá policy từng resource trước khi trả, hoặc
- Sử dụng bộ lọc được PDP tạo và PEP áp dụng, có kiểm soát về độ chính xác và version.

Không được suy rằng vì user được đọc **một document** nên được liệt kê tất cả. Permission **document.list** và **document.read** có thể khác nhau; số lượng bản ghi, metadata và cursor cũng có thể làm lộ tài nguyên.

Nếu có phân trang, luôn kết hợp predicate quyền **trước khi** công bố dữ liệu. Tính toán tổng số, thống kê và search index cũng phải bảo vệ cùng scope.

## 11. Vai trò của PEP, PDP, PAP và PIP

Mỗi thành phần có trách nhiệm với scope:

| Thành phần | Vai trò |
| --- | --- |
| **PEP** | Chặn request, xác định action và resource cụ thể, thực thi quyết định tại server |
| **PDP** | Kết hợp grant, scope, ABAC, DENY và policy để trả quyết định |
| **PIP** | Cung cấp membership, ACL, parent relationship, tenant và trạng thái resource từ nguồn tin cậy |
| **PAP** | Quản lý role definition, binding, scope grant, phê duyệt, version và thu hồi |

Một PEP gọi PDP với documentId do client gửi cần đảm bảo **PDP hoặc PIP tra cứu đúng resource và tenant thực**. Nếu PEP gửi tenantId lấy nguyên từ URL và PDP tin trường ấy vô điều kiện, việc thay ID có thể gây truy cập chéo tenant.

PEP phải kiểm tra kết quả gắn với **đúng principal, action, resource, tenant, phiên bản và các obligation**. Kết quả PERMIT dành cho doc-42 không được dùng cho doc-99 hoặc cho action delete.

## 12. Scope trong mutation, di chuyển tài nguyên và TOCTOU

Quyền hiệu lực có thể thay đổi khi resource được di chuyển.

Ví dụ doc-42 đang ở project-7 (Minh có editor), sau đó được chuyển sang project-8 (Minh chỉ là viewer). Quyền **document.update** của Minh cần được xét theo vị trí và chính sách **hiện hành**, không giữ nguyên PERMIT của project-7.

Khi move resource:

1. Kiểm tra quyền **di chuyển ở nguồn** và **tạo/đưa vào nơi đích** theo action riêng đã định nghĩa.
2. Xác minh source/destination có cùng tenant hay cho phép chuyển xuyên tenant theo một quy trình được kiểm soát.
3. Cập nhật quan hệ parent/workspace/project trong transaction phù hợp; kiểm tra chu trình nếu hierarchy cho phép parent-child.
4. Tính lại/invalidate quyền hiệu lực và cache liên quan.
5. Audit actor, resource, nguồn/đích và hậu quả thay đổi quyền.

**TOCTOU:** Nếu PEP xét quyền update khi document ở project-7 nhưng trước câu lệnh UPDATE document đã chuyển sang project-8, quyết định cũ có thể không hợp lệ. Với mutation nhạy cảm, dùng transaction, locking, optimistic concurrency hoặc conditional write kiểm tra scope và resource version phù hợp với cam kết nhất quán.

Một version của document có thể hỗ trợ chống race trên resource nhưng chưa tự giải quyết thay đổi **role binding hoặc grant** diễn ra đồng thời ở nơi khác. Với yêu cầu thu hồi tức thì, cần thêm đồng bộ permission version/epoch hoặc cơ chế tương đương.

## 13. Scope cho service principal, token và job bất đồng bộ

Service principal cũng cần permission theo scope, không phải mặc định toàn hệ thống.

Ví dụ job **report-worker** chỉ cần:

~~~json
{
  "servicePrincipal": "svc-report-worker",
  "permission": "report.generate",
  "scope": {
    "tenantId": "north",
    "projectId": "project-7"
  },
  "expiresAt": "2026-12-01T00:00:00Z"
}
~~~

Số liệu ngày và ID chỉ là ví dụ. Service không cần **tenant.admin** hoặc **document.delete** chỉ vì chạy trong backend.

Khi service làm thay người dùng:

- **Actor:** danh tính service thực thi.
- **Effective principal:** user được đại diện, nếu có.
- **Delegated scope:** những action/resource/tenant được user và hệ thống ủy quyền hợp lệ.
- **Execution context:** trạng thái quyền và tài nguyên tại thời điểm job chạy hoặc bằng chứng ủy quyền chốt trước có thời hạn.

Không cho worker có quyền kỹ thuật rộng dùng quyền đó để vượt hạn chế của user (*confused deputy*). Nếu job được queue khi user còn quyền rồi thực thi sau khi grant bị thu hồi, chính sách phải quy định **kiểm tra lại tại lúc chạy** hay sử dụng delegation đã phê duyệt có scope, expiry và revocation rõ.

### 13.1. Scope trong token không thay thế mọi kiểm tra

Một JWT có claim **scope=project-7** có thể hợp lệ về chữ ký nhưng thông tin grant đã cũ sau revoke hoặc resource move. Để đạt yêu cầu độ mới, có thể dùng TTL ngắn, online authorization, introspection, authz epoch hoặc cache invalidation; chọn theo rủi ro.

**Không lấy scope tự khai từ query/body** làm quyền. Ngay cả scope trong token đã ký cũng chỉ có ý nghĩa trong **issuer, audience, thời hạn và chính sách quyền** tương ứng.

## 14. Cache quyết định phải bao gồm scope

Một kết quả authorization cache thường phụ thuộc principal, action, resource, tenant, context, policy version và các grant/quan hệ.

~~~text
KHÔNG AN TOÀN:
  cache["document.read"] = PERMIT

CŨNG KHÔNG ĐỦ:
  cache["doc-42"] = PERMIT

CẦN RÀNG BUỘC:
  cache[principal, action, resourceId, tenantId,
        resourceVersion, policyVersion, relevantContext,
        authorizationEpoch] = decision
~~~

Ngay cả key đầy đủ vẫn cần **TTL và invalidation** khi role binding, nhóm, ACL, tenant membership hoặc quan hệ resource thay đổi. Một permit cũ ở project-7 có thể trở nên sai ngay khi document chuyển sang project-8.

Với action xóa, export nhạy cảm hoặc quản trị, không tiếp tục dùng cached PERMIT khi không thể kiểm chứng độ mới bắt buộc. **Fail closed** khi không có quyết định đáng tin.

## 15. Vòng đời cấp, giảm và thu hồi scope

Một binding nên có owner, lý do, thời điểm cấp, người phê duyệt, thời hạn và phạm vi resource được kiểm chứng.

| Thay đổi | Cần thực hiện |
| --- | --- |
| **Grant** | Kiểm tra actor có quyền cấp trên scope đó; tránh grant rộng hơn quyền được ủy quyền |
| **Expand scope** | Coi như mở rộng đặc quyền; yêu cầu phê duyệt và impact analysis |
| **Reduce scope** | Thu hẹp từ tenant xuống project hoặc từ project xuống object khi nghiệp vụ cho phép |
| **Revoke** | Gỡ grant/binding ở đúng nguồn; kiểm tra đường cấp khác vẫn ALLOW không |
| **Role permission change** | Tính lại effective permissions của mọi binding có cùng role |
| **Resource move** | Tính lại phạm vi dựa trên ancestry và policy hiện hành |
| **Tenant offboarding** | Thu hồi membership và các delegation/credential liên quan theo chính sách |

Không đánh đồng **revoke một grant** với **mất quyền hiệu lực**: user có thể còn cùng permission qua group, role khác, ACL trực tiếp hoặc grant cha. Phải đánh giá lại trên đúng principal/action/resource/context.

Audit mỗi thay đổi scope cần lưu actor, target principal, action, old/new scope, tenant, policy version, thời điểm và kết quả lan truyền. Chính API quản lý grant cũng phải thực thi quyền tại server.

## 16. Lỗ hổng khi mô hình hóa scope sai

| Lỗi | Hậu quả | Cách phòng ngừa |
| --- | --- | --- |
| Chỉ kiểm tra tên role | Editor project A sửa document project B | Kiểm tra role binding scope và resource thực |
| Tin tenantId từ client | Truy cập xuyên tenant | Tra tenant thực, membership và scope server-side |
| Role ở tenant A được dùng tại B | Phá tenant isolation | Ràng buộc mọi grant với tenant và resource tenant |
| Kế thừa theo mọi liên kết graph | Quyền lan qua reference/share không hợp lệ | Chỉ dùng quan hệ có semantics kế thừa đã định |
| Quyền đọc suy thành update/delete | Leo thang tác động | Tách action rõ ràng, không suy permission theo HTTP method |
| Grant object dùng cho toàn project | BOLA/IDOR | So khớp scope type và ID chính xác |
| Không kiểm tra ABAC sau scope match | Xuất tài liệu restricted hoặc đang legal hold | Ràng buộc chính sách context/attribute |
| Admin global không có ranh giới | Tài khoản bị lộ có ảnh hưởng toàn hệ thống | Scope tối thiểu, kiểm soát riêng, audit |
| Move resource nhưng cache PERMIT cũ còn | Quyền không đúng theo parent/tenant mới | Version và invalidation khi chuyển tài nguyên |
| Chỉ lọc ở UI | API list/download lộ dữ liệu | Filter/enforce ở server |
| Chỉ kiểm tra tài liệu đầu tiên của batch | Tài liệu còn lại ngoài quyền vẫn được xử lý | Kiểm tra từng resource hoặc policy toàn bộ tập |
| Token scope cũ còn hiệu lực sau revoke | Vượt hạn quyền sau thu hồi | TTL, version, introspection hoặc online PDP |
| Thiếu dữ liệu ancestry vẫn ALLOW | Sai phạm vi do parent chain hỏng | Fail closed khi thiếu/mâu thuẫn thuộc tính |

**BOLA/IDOR** thường là hậu quả trực tiếp của việc authorization chỉ kiểm tra action mà không ràng buộc với **đối tượng và scope thật**.

## 17. Audit và ma trận kiểm thử permission theo scope

Một audit event hữu ích có thể lưu:

~~~json
{
  "requestId": "req-981",
  "principalId": "usr-minh",
  "action": "document.update",
  "resourceId": "doc-99",
  "resourceTenantId": "north",
  "matchedScope": null,
  "policyVersion": "policy-v22",
  "authorizationDecision": "DENY",
  "reason": "no_matching_scope",
  "enforcementOutcome": "blocked"
}
~~~

Trường **matchedScope** giúp điều tra vì sao một ALLOW được áp dụng; khi DENY do không có grant thì có thể là null. Không log nguyên token, grant secret hay nội dung tài liệu.

### 17.1. Ma trận kiểm thử

Thiết lập tenant **north/south**, workspace **research/finance**, project **project-7/project-8** và document **doc-42/doc-99/doc-201** như sơ đồ mục 3.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Editor project-7 update doc-42 thuộc project-7 | Có thể PERMIT nếu điều kiện policy thỏa |
| Editor project-7 update doc-99 thuộc project-8 | DENY |
| Viewer project-8 read doc-99 | Có thể PERMIT |
| Viewer project-8 delete doc-99 | DENY |
| Admin north thử update doc-201 thuộc south | DENY nếu không có grant xuyên tenant rõ |
| Client đổi URL tenant north nhưng ID tài liệu của south | DENY theo tenant thực |
| Grant object doc-42 thử đọc doc-99 | DENY |
| Workspace viewer đọc document thuộc workspace khác | DENY |
| Direct DENY tại doc-42 và ALLOW từ project-7 | DENY nếu policy chọn deny-overrides |
| Folder bị ngắt kế thừa | Grant ở cha không cấp quyền xuống folder theo policy |
| Document restricted, grant trong scope nhưng chưa MFA | DENY theo ABAC minh họa |
| Batch gồm doc-42 và doc-201 | Không xử lý đối tượng ngoài scope; theo chính sách atomic/partial rõ |
| Resource chuyển project trong khi đang UPDATE | Không dùng quyền theo project cũ nếu điều kiện đã thay đổi |
| Thu hồi role assignment nhưng grant qua group còn | Kiểm tra effective permissions, không mặc định DENY |
| Service ở north dùng delegated scope đọc tài liệu của south | DENY nếu không được ủy quyền xuyên tenant |
| PDP/PIP thiếu tenant thật hoặc hierarchy | Fail closed, không suy PERMIT |
| API list tài liệu tenant south với role ở north | Không trả record/metadata ngoài scope |
| Cache PERMIT của doc-42 được dùng cho doc-99 | Bị phát hiện và chặn |
| Người không có grant.manage sửa scope lên tenant | API quản lý quyền ở server DENY |
| Role editor bị bổ sung permission delete | Review tất cả binding và impact trước khi áp dụng |

Kiểm thử cần thực thi ở API/server hoặc policy engine tích hợp với **đúng dữ liệu tài nguyên**, không chỉ kiểm tra nút UI bị ẩn. Bổ sung các endpoint export, download, GraphQL, search, job queue, webhook và file storage khi hệ thống có sử dụng.

## 18. Tình huống thực hành: quyền theo project và tenant

**Bối cảnh:** Nền tảng SaaS gồm tenant **atlas** và **nova**. Trong atlas có workspace **engineering** với hai project **core** và **mobile**.

- An là **editor** ở project core và **viewer** ở project mobile.
- Bình là **tenant_admin** của atlas nhưng không có membership ở nova.
- Tài liệu **core-spec** thuộc project core; **mobile-plan** thuộc project mobile.
- Tài liệu **payroll** thuộc tenant nova, có ID mà client có thể đoán.
- **core-secret** nằm trong project core nhưng có classification restricted và yêu cầu MFA để đọc.
- Service **sync-worker** có quyền document.read chỉ trong project core.

Hãy phân tích:

1. An có được cập nhật **core-spec** không? Còn **mobile-plan**?
2. Nếu An được chia sẻ riêng quyền **document.read** trên mobile-plan, việc chia sẻ có cấp thêm quyền delete hay sửa cả project mobile không?
3. Bình có thể sửa payroll bằng cách gửi đường dẫn atlas và đổi document ID không?
4. Sync-worker có được dùng quyền read của project core để đọc payroll hoặc xóa core-spec không?
5. An có thể đọc core-secret khi chưa MFA, dù là editor ở core không?
6. Nếu core-spec được chuyển từ core sang mobile giữa lúc PEP kiểm tra và thực thi update, phải làm gì?
7. Nếu một admin muốn cấp An role editor ở toàn tenant atlas thay vì riêng project core, vì sao đây là mở rộng quyền cần đánh giá?
8. Cần audit những trường nào để giải thích một request bị DENY vì scope?

**Gợi ý đáp án:**

1. An có thể được PERMIT update core-spec nếu thỏa các điều kiện khác; update mobile-plan bị DENY nếu chỉ có viewer tại mobile.
2. Không. ACL theo object và action chỉ cho đọc mobile-plan; không suy thành delete, update hoặc quyền trên project.
3. Không. Resource thật thuộc nova; role tenant_admin của atlas không tự áp dụng cho nova.
4. Không. Scope của service là core và action read; không bao phủ nova hay action delete.
5. Không nếu policy ABAC yêu cầu MFA cho restricted document.
6. Phải bảo đảm quyết định dựa trên vị trí và version hiện hành bằng transaction/conditional mutation hoặc kiểm tra lại có đồng bộ; không dùng PERMIT từ scope cũ.
7. Vì từ một project được mở sang toàn bộ tenant, tăng số đối tượng có thể bị tác động; cần phê duyệt, least privilege và impact analysis.
8. Ghi principal, action, resource ID, tenant thực, scope được xét/khớp, policy version, decision/reason, PEP enforcement, request ID và thời điểm; không ghi secret.

## 19. Checklist thiết kế permission theo scope

- [ ] Mỗi role binding/grant có **scope type, scope ID và tenant** đáng tin cậy.
- [ ] Permission được chuẩn hóa theo **action** nghiệp vụ, không suy quyền từ tên role.
- [ ] Quy tắc **scope bao phủ resource** được viết và kiểm thử cho từng resource type.
- [ ] Chỉ các quan hệ đã định nghĩa mới cho kế thừa; không nhầm reference với containment.
- [ ] Tenant thực của resource được xác minh server-side, độc lập với client input.
- [ ] RBAC, ABAC, ACL và DENY được kết hợp theo semantics rõ ràng.
- [ ] Không có ALLOW phù hợp hoặc thiếu dữ liệu thì **deny by default / fail closed**.
- [ ] PEP thực thi ở server cho read, update, delete, export và danh sách.
- [ ] Bulk/job/delegation kiểm tra từng đối tượng và tenant theo chính sách.
- [ ] Cache, token, resource move và revoke có version/invalidation phù hợp.
- [ ] API cấp/thu hồi grant cũng có permission quản trị theo scope.
- [ ] Audit ghi principal/action/resource/tenant/scope và kết quả thực thi.
- [ ] Test BOLA/IDOR, cross-tenant, hierarchy, cache cũ và TOCTOU.

## Ghi nhớ

**Permission theo scope kết hợp câu hỏi “được làm gì?” với “được làm trên tài nguyên nào?”** Một role hoặc grant chỉ tạo quyền trong **phạm vi và điều kiện đã được định nghĩa**, không mặc nhiên mở ra toàn tenant hay toàn hệ thống. Để quyết định đúng, server phải xác minh **principal, action, resource, context**, tenant thực, quan hệ cha–con, RBAC/ABAC, ACL cấp đối tượng và các chính sách hạn chế. Quyền ở scope cha chỉ được áp dụng xuống con khi policy cho phép; quyền ở tenant này không tự chuyển sang tenant khác. **Deny by default, fail closed, least privilege, thực thi tại PEP và kiểm thử object-level** là những nền tảng giúp mô hình scope tránh biến thành lỗ hổng truy cập.
