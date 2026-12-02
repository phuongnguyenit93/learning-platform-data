# Parent-child relationship — Quan hệ cha–con trong phân quyền ReBAC

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền trả lời câu hỏi: **chủ thể (subject)** nào được làm **hành động (action)** gì trên **tài nguyên (resource)** nào, với **ngữ cảnh (context)** nào. Bài **Parent-child relationship** của chương **Relationship-based** tập trung vào một thành phần thường xuất hiện trong ứng dụng thực tế: quyền được suy ra từ **quan hệ giữa đối tượng cha và đối tượng con**.

Ví dụ, một thư mục `folder_5` chứa tài liệu `doc_17`. Nếu nhóm QA có quyền xem các tài liệu nằm dưới thư mục ấy, thành viên QA có thể được phép đọc `doc_17` **mà không cần ACL riêng trên từng tài liệu**. Nhưng hệ thống chỉ được suy ra quyền này khi **chính sách cho phép kế thừa**, quan hệ cha–con và membership được tải từ nguồn đáng tin, ranh giới tenant đúng và không có một quy tắc từ chối có hiệu lực.

> **Tư tưởng chính:** quan hệ `child → parent` không tự động có nghĩa “con kế thừa mọi quyền của cha”. Nó chỉ là **dữ kiện** để Policy Decision Point (PDP) đánh giá những permission được mô hình hóa rõ ràng, theo đúng đường quan hệ, phạm vi và thứ tự ưu tiên chính sách.

## 1. Parent-child relationship là gì?

Một **parent-child relationship** là cạnh có hướng trong mô hình tài nguyên: **con thuộc về cha**, **con nằm trong thư mục cha**, **comment thuộc tài liệu**, **task thuộc project**, hoặc **invoice line thuộc invoice**.

Các đối tượng có thể tạo thành cây hoặc đồ thị:

```mermaid
flowchart TD
    T["Tenant org_a"] --> P["Project p_7"]
    P --> F1["Folder f_5"]
    F1 --> F2["Folder f_6"]
    F2 --> D1["Document doc_17"]
    F2 --> D2["Document doc_18"]
    D1 --> C1["Comment comment_9"]
    QA["Group QA"] -. "viewer của f_5" .-> F1
    Minh["Minh"] -. "member của QA" .-> QA
```

Trong mô hình này:

- `doc_17.parent = folder:f_6` là **quan hệ cấu trúc**.
- `folder:f_6.parent = folder:f_5` cho phép đi từ tài liệu tới tổ tiên.
- `group:qa.viewer_of = folder:f_5` là **quan hệ được cấp quyền**.
- `user:minh.member_of = group:qa` là **quan hệ chủ thể**.
- Quyền Minh đọc `doc_17` chỉ xuất hiện nếu rule **cho đọc tài liệu con qua viewer của thư mục tổ tiên**, cùng các điều kiện khác.

Quan hệ cha–con có thể được lưu bằng khóa ngoại, bảng cạnh `parent_of`, graph store hoặc tuple của một authorization service. **Cách lưu không tự quyết định ngữ nghĩa cấp quyền**.

### Ví dụ các cặp cha–con

| Cha | Con | Quyền có thể được suy diễn nếu policy cho phép | Điều không nên mặc định |
| --- | --- | --- | --- |
| Project | Folder | Người xem project có thể xem tên folder | Người xem project được xóa mọi folder |
| Folder | Document | Người xem folder có thể đọc nội dung tài liệu con | Quyền đọc đồng nghĩa quyền sửa/chia sẻ |
| Document | Comment | Người xem document có thể xem comment thông thường | Người xem được sửa comment của người khác |
| Organization / Tenant | Project | Membership tenant có thể là điều kiện để truy cập project | Thành viên tenant được xem mọi project riêng tư |
| Invoice | Invoice line | Người xem hóa đơn có thể xem dòng chi tiết được phép | Người xem được đổi giá/thuế |

**Không nên nhầm quan hệ cấu trúc với quan hệ phân quyền.** Một tài liệu nằm trong project không có nghĩa mọi thành viên của project đều được sửa tài liệu đó; cách suy diễn phải là một phần của policy đã được phê duyệt.

## 2. ReBAC so với RBAC, ABAC và ACL trực tiếp

**ReBAC (Relationship-Based Access Control)** quyết định quyền dựa vào quan hệ giữa chủ thể và tài nguyên, hoặc giữa các tài nguyên với nhau.

| Mô hình | Căn cứ thường dùng | Với `doc_17` |
| --- | --- | --- |
| **RBAC** | Role được gán theo phạm vi | `editor@project_p7` có thể được yêu cầu quyền cập nhật |
| **ABAC** | Thuộc tính subject/resource/environment | `classification=internal` và MFA còn mới |
| **ACL trực tiếp** | Grant gắn vào object | `user:lan can_read doc_17` |
| **ReBAC** | Đường quan hệ được policy thừa nhận | Minh thuộc QA; QA được xem folder cha; doc_17 là hậu duệ của folder |

Hệ thống thực tế thường **kết hợp** các mô hình: role đặt giới hạn action; ReBAC/ACL xác định **đối tượng nào**; ABAC kiểm tra trạng thái tài nguyên và ngữ cảnh; tenant giới hạn phạm vi. Không cần chọn độc quyền một mô hình.

### Đọc quan hệ không giống đọc permission

```text
FACTS (bằng chứng quan hệ):
  document:doc_17 parent folder:f_6
  folder:f_6 parent folder:f_5
  group:qa viewer folder:f_5
  user:minh member group:qa

POLICY (được định nghĩa riêng):
  can_read(document) =
      directly_allowed(document)
      OR can_view_ancestor_folder(document)
      nếu actor, tenant, resource và context đều hợp lệ

DECISION:
  subject=minh, action=document:read, resource=doc_17
  => Permit / Deny / NotApplicable / Indeterminate
```

Nếu quan hệ `group:qa viewer folder:f_5` bị thu hồi hoặc `doc_17` được chuyển sang thư mục khác, quyết định có thể thay đổi ngay cả khi ID tài liệu và role của Minh không đổi.

## 3. Định nghĩa rành mạch cơ chế kế thừa

Trước khi viết code, cần trả lời năm câu hỏi:

1. **Action nào được kế thừa?** Ví dụ chỉ `document:read`, còn `document:update`, `document:delete` và `document:share` phải có grant trực tiếp.
2. **Kế thừa tới đâu?** Chỉ con trực tiếp hay toàn bộ hậu duệ?
3. **Ai được hưởng?** User trực tiếp, member của nhóm, role được gán ở cha, hay quan hệ owner?
4. **Xung đột xử lý thế nào?** `allow` ở cha và `deny` ở con; `deny` ở cha và `allow` ở con — cái nào thắng?
5. **Giới hạn bảo mật?** Có được vượt tenant, chuyển loại resource, qua vùng `restricted`, qua cạnh không xác minh hoặc qua resource đã xóa/archived không?

### Một policy minh họa xuyên suốt bài

Ứng dụng tài liệu nhiều tenant chọn các quy tắc **giả định** sau:

- Mỗi document/folder có **một parent tối đa** và cùng tenant với toàn bộ cha–con trong cây.
- Actor phải xác thực, active và có membership active trong **tenant thật** của document.
- `document:read` có thể được **allow** qua grant trực tiếp trên document, quan hệ owner, hoặc grant `read` của một folder tổ tiên có phạm vi `descendants`.
- Grant `deny` có hiệu lực trên chính document hoặc được kế thừa từ folder tổ tiên theo phạm vi `descendants` **ưu tiên hơn allow** (*deny-overrides* trong ví dụ).
- `document:update`, `document:delete`, `document:share` **không được kế thừa** từ quyền `read` trên folder; chúng có chính sách/action riêng.
- Resource cha đã `archived`/không active hoặc đường tổ tiên không xác minh đầy đủ thì không được sử dụng đường đó để cấp quyền.
- Group membership, ACL, parent link, tenant và policy đều phải lấy từ nguồn **server đáng tin**, có độ tươi phù hợp.

Đây **không phải hành vi mặc định của mọi hệ thống ReBAC**. Có sản phẩm không hỗ trợ explicit deny, có sản phẩm cho owner ưu tiên hơn deny, hoặc cho folder editor sửa tất cả tài liệu con. Những lựa chọn đó chỉ an toàn khi được định nghĩa, kiểm thử và kiểm toán nhất quán.

### Bảng kế thừa action theo ví dụ

| Quyền gốc trên folder | Đối tượng con | Kết quả theo policy giả định |
| --- | --- | --- |
| `read` với `scope=descendants` | Document trực tiếp | Có thể kế thừa `document:read` |
| `read` với `scope=descendants` | Document ở nhiều cấp folder | Có thể kế thừa `document:read` |
| `read` với `scope=self` | Document con | Không kế thừa |
| `update` trên folder | Document con | Không suy ra `document:update` |
| `share` trên folder | Document con | Không suy ra `document:share` |
| `deny read`, `scope=descendants` | Document con | Chặn đọc theo deny-overrides |
| `read` trên folder của tenant A | Document của tenant B | Không kế thừa, quan hệ sai phạm vi |

## 4. Kế thừa trực tiếp và kế thừa bắc cầu

**Kế thừa một cấp** chỉ áp dụng grant từ cha ngay sát con. **Kế thừa bắc cầu** cho phép truy theo nhiều cấp cha:

```text
folder f_1  (allow read descendants cho group QA)
  -> folder f_2
       -> folder f_3
            -> document doc_17
```

Nếu policy dùng `descendants` và cạnh cha–con hợp lệ, grant ở `f_1` có thể áp dụng tới `doc_17`. Nếu policy chỉ cho `directChildren`, cần chặn suy diễn qua `f_2` và `f_3`. Việc có một đường đi trong graph **không tự quyết định độ sâu được phép**.

### Xét deny ở nhiều cấp

Giả sử:

```text
f_1  allow read descendants: group QA
  f_2  deny  read descendants: user Minh
    doc_17
```

Minh thuộc nhóm QA. Theo chính sách **deny-overrides** minh họa, `deny` ở `f_2` thắng `allow` từ `f_1`, nên không được đọc `doc_17`.

Ngược lại, nếu có `deny` ở cha và `allow` trực tiếp ở con, chính sách ví dụ vẫn từ chối. Nếu sản phẩm muốn hỗ trợ “ngoại lệ allow ở con thắng deny ở cha”, đó là **một thuật toán ưu tiên khác**, phải quy định rõ về cấp bậc, scope, rủi ro và test; không để mã tự chọn tùy đường truy vấn.

### Mất kết nối đường quan hệ

Nếu `doc_17.parentId=f_3` nhưng không tìm thấy `f_3` do lỗi DB, dữ liệu hỏng hoặc truy vấn bị thiếu phạm vi, **không được xem thiếu cha là kết thúc cây hợp lệ**. Một root hợp lệ phải có `parentId=null` theo mô hình đã xác minh; “không tải được cha” khác với “đây là root”.

## 5. Quan hệ nhóm, owner và tenant trong cùng một chuỗi

Để suy ra quyền từ một ancestor, PDP có thể phải đi qua **hai chuỗi độc lập**:

```mermaid
flowchart LR
    U["user:minh"] -->|"member_of"| G["group:qa"]
    G -->|"viewer_of"| F["folder:f_5"]
    D["document:doc_17"] -->|"parent"| F2["folder:f_6"]
    F2 -->|"parent"| F
    F -->|"tenant"| T["org_a"]
    U -. "membership@org_a" .-> T
```

**Chuỗi subject** chứng minh Minh thực sự là member QA tại tenant phù hợp. **Chuỗi resource** chứng minh doc_17 nằm dưới f_5. Quyền chỉ xuất hiện khi policy chấp nhận phép kết hợp này.

Các điểm không thể bỏ qua:

- Group ID phải được định danh có namespace/tenant rõ ràng; `group:qa` ở org_a không đồng nghĩa `group:qa` ở org_b.
- Group membership phải đang hiệu lực, bao gồm quan hệ nhóm lồng nhóm nếu policy hỗ trợ.
- Owner trực tiếp của document không mặc nhiên là owner của toàn bộ folder hoặc project cha.
- Người có quyền **xem folder** không mặc định được **thay parent** của document để đưa nó sang một vùng được cấp quyền.
- Một actor có membership nhiều tenant phải được đánh giá theo **tenant thật của object**, không dùng role của tenant đang chọn tại UI.

**Chú ý:** Khi có nhiều đường đi tới một resource (multi-parent, shortcut, symlink), phải định nghĩa “có ít nhất một đường allow” hay “mọi đường đều an toàn”, cách gộp deny và cách xử lý chu kỳ. Phần ví dụ lập trình bên dưới cố ý dùng **single-parent tree** để tránh ngầm định ngữ nghĩa multi-parent.

## 6. Mô hình dữ liệu parent-child và relation tuple

Một cách lưu cấu trúc đơn giản:

```text
resources
  (tenant_id, resource_type, resource_id)
  parent_type?, parent_id?, state, authz_version

resource_grants
  tenant_id, resource_type, resource_id,
  principal_type, principal_id,
  permission, effect, scope, expires_at, revoked_at

tenant_memberships
  tenant_id, principal_id, role, active, authz_version

group_memberships
  tenant_id, group_id, principal_id, active, authz_version
```

Tùy schema, quan hệ có thể biểu diễn bằng tuple:

```text
document:doc_17#parent@folder:f_6
folder:f_6#parent@folder:f_5
folder:f_5#viewer@group:qa#member
group:qa#member@user:minh
```

Đây là **cú pháp minh họa kiểu relationship tuple**, không phải file policy chạy được trong một engine cụ thể. Dấu `#` được dùng để chỉ quan hệ; ngữ nghĩa `viewer` kế thừa qua `parent` phải được định nghĩa trong schema/policy của hệ thống đó.

### Một số ràng buộc dữ liệu nên có

1. Mỗi resource có khóa định danh toàn cục hoặc khóa kép `(tenant_id, id)` không mơ hồ.
2. `parentId` tồn tại hoặc `null` khi là root hợp lệ; không để child trỏ parent bị xóa không kiểm soát.
3. Parent và child phải cùng tenant khi policy nội bộ yêu cầu; nếu muốn cross-tenant sharing phải dùng quan hệ/grant riêng.
4. Không cho phép chu kỳ: `A.parent=B` và `B.parent=A`, hay chu kỳ dài hơn.
5. Mỗi thao tác tạo/chuyển parent phải được phân quyền, kiểm soát loại resource hợp lệ và cập nhật/invalidate phiên bản quyền liên quan.
6. Cần đủ chỉ mục để truy ngược ancestor/descendant và tải grant đúng tenant.
7. Quy định rõ khi nào folder bị xóa/archived, con bị xóa theo, chuyển đi, hay mất quyền kế thừa.
8. Bản ghi grant phải có hiệu lực, hạn dùng, chủ thể phù hợp và người cấp quyền đã được ủy quyền hợp lệ.

Khóa ngoại tổ hợp, kiểm tra ứng dụng, constraint hoặc trigger có thể là **defense in depth**. Nhưng một ràng buộc DB bảo đảm parent cùng tenant **không tự chứng minh actor có quyền đọc/sửa con**.

## 7. Query cây tổ tiên: đừng bỏ qua tính đầy đủ của đường đi

Với một hệ quản trị quan hệ hỗ trợ **recursive CTE** như PostgreSQL, có thể truy các ancestor từ document:

```sql
-- Ví dụ khái niệm: id/parent_id là UUID và id chỉ duy nhất trong tenant.
WITH RECURSIVE lineage AS (
  SELECT
    r.id, r.parent_id, r.tenant_id,
    0 AS depth,
    ARRAY[r.id] AS visited
  FROM resources r
  WHERE r.tenant_id = :verified_tenant_id
    AND r.id = :document_id

  UNION ALL

  SELECT
    parent.id, parent.parent_id, parent.tenant_id,
    l.depth + 1,
    l.visited || parent.id
  FROM resources parent
  JOIN lineage l
    ON parent.tenant_id = l.tenant_id
   AND parent.id = l.parent_id
  WHERE l.depth < :max_depth
    AND NOT (parent.id = ANY(l.visited))
)
SELECT id, parent_id, tenant_id, depth
FROM lineage
ORDER BY depth ASC;
```

**Cảnh báo quan trọng:** query trả một tập dòng **không có nghĩa đã chứng minh cây đầy đủ**. Kết quả có thể dừng sớm do chu kỳ, giới hạn `max_depth`, parent bị thiếu hoặc không khớp tenant. Lớp truy vấn/PIP phải kiểm tra:

- Dòng đầu tiên đúng document yêu cầu, trong tenant đã xác minh.
- Mỗi cặp ancestor đúng quan hệ `child.parentId = parent.id` và cùng tenant.
- Nút cuối thực sự là root hợp lệ (`parentId=null`) trong mô hình này.
- Không có ID lặp, chu kỳ hay vượt giới hạn độ sâu.
- Tất cả grant/quan hệ mà policy cần đã được tải đầy đủ, không chỉ “một số kết quả”.
- Lỗi DB, timeout hoặc đọc snapshot không nhất quán không được biến thành “cây rỗng, vậy chắc được quyền”.

Nếu không bảo đảm tính đầy đủ, trả trạng thái **unavailable/indeterminate**; PEP không thực thi action khi chưa có `Permit` đáng tin.

### Kỹ thuật alternative

Ngoài recursive CTE, hệ thống có thể dùng closure table, materialized path, graph database hoặc authorization service hỗ trợ relation traversal. Mỗi cách có vấn đề riêng: cache path cũ sau move, số lượng đường đi rất lớn, độ sâu giới hạn, độ trễ đồng bộ, và quyền gắn với version của graph. **Tối ưu truy vấn không được thay đổi ngữ nghĩa policy**.

## 8. Quy trình PDP cho `document:read` qua parent

Chính sách minh họa ở mục 3 có thể được triển khai dưới dạng pipeline:

```mermaid
flowchart TD
    A["subject, action=document:read, document"] --> B{"Actor, tenant membership, resource hợp lệ?"}
    B -->|"Không"| D["Deny"]
    B -->|"Có"| C{"Snapshot lineage/ACL đầy đủ?"}
    C -->|"Không / PIP lỗi"| I["Indeterminate; không thực thi"]
    C -->|"Có"| E{"Có deny áp dụng trực tiếp hoặc từ ancestor?"}
    E -->|"Có"| D
    E -->|"Không"| F{"Owner hoặc allow trực tiếp / kế thừa?"}
    F -->|"Có"| P["Permit có điều kiện"]
    F -->|"Không"| D
```

Một số trạng thái PDP có thể phân biệt `Permit`, `Deny`, `NotApplicable`, `Indeterminate`; những giá trị này phụ thuộc engine. Dù áp dụng mô hình nào, **NotApplicable/Indeterminate không tự biến thành Permit**. Lỗi tải quan hệ là vấn đề độ tin cậy nguồn dữ liệu; không dùng fallback “nếu không thấy cha thì bỏ qua deny ở cha”.

### Mô hình đầu vào cần kiểm soát

| Đầu vào PDP | Nguồn đúng | Vì sao quan trọng |
| --- | --- | --- |
| Subject ID, session | Authentication trên server | Chặn giả danh caller |
| Action | Ánh xạ từ endpoint/service | Không tin body tự gửi `action=read` cho endpoint xóa |
| Document ID | Request dùng làm khóa tra cứu | ID không phải bằng chứng quyền |
| Document tenant | Repository server đáng tin | Chặn dùng role của tenant khác |
| Parent chain | Kho dữ liệu/graph đáng tin | Chứng minh đường quan hệ thật |
| ACL của mọi node liên quan | PIP truy vấn đầy đủ, đúng scope | Không bỏ sót deny hoặc allow |
| Group memberships | Service identity/relations đáng tin | Không tin `groupIds` từ client |
| Environment | Server time, verified session, risk khi cần | Xét expiry và policy điều kiện |
| Policy version | PAP/PDP | Reproduce/kiểm toán quyết định |

## 9. Ví dụ TypeScript: tính quyền đọc qua chuỗi cha–con

Đoạn sau là **ví dụ chính sách thuần** để học, không phụ thuộc framework. Đầu vào là một snapshot do server đã xác minh:

- `nodes` theo thứ tự **document → parent → ... → root**.
- `grants` gồm **toàn bộ** grant có thể áp dụng trên các node trong chuỗi này, kể cả `deny`.
- `actor.groupIds`, `tenantMembershipActive` do PIP/identity service xác minh.
- `scope="self"` chỉ áp dụng trên node gốc được cấp; `scope="descendants"` được phép truyền xuống hậu duệ.
- Chỉ quyết định `document:read`. `update`, `share`, `delete` là các action khác, không được suy từ kết quả này.

### Kiểu dữ liệu và snapshot

```ts
type NodeKind = "folder" | "document";
type ResourceNode = {
  id: string;
  kind: NodeKind;
  tenantId: string;
  parentId: string | null;
  ownerId: string | null;          // nguồn server; chỉ dùng cho target
  state: "active" | "archived";
  authzVersion: number;
};

type Actor = {
  id: string;
  active: boolean;
  tenantId: string;               // membership tại tenant thật
  tenantMembershipActive: boolean;
  groupIds: readonly string[];    // nguồn server đáng tin
};

type Grant = {
  resourceId: string;
  resourceKind: NodeKind;
  tenantId: string;
  principal: { kind: "user" | "group"; id: string };
  permission: "read" | "update" | "share";
  effect: "allow" | "deny";
  scope: "self" | "descendants";
  revoked: boolean;
  expiresAtMs: number | null;
};

type GraphSnapshot =
  | {
      kind: "complete";
      nodes: readonly ResourceNode[]; // target trước, root cuối
      grants: readonly Grant[];
      relationRevision: string;
    }
  | { kind: "unavailable" };

type Decision =
  | { effect: "Permit"; reason: "OWNER_OR_RELATION" }
  | {
      effect: "Deny";
      reason: "INVALID_SCOPE" | "INACTIVE" |
              "EXPLICIT_DENY" | "NO_APPLICABLE_ALLOW";
    }
  | { effect: "Indeterminate"; reason: "GRAPH_UNAVAILABLE_OR_INVALID" };

const MAX_LINEAGE_NODES = 32; // ví dụ: phải chọn theo sản phẩm
```

Lưu ý: `GraphSnapshot.kind="complete"` **không được lấy từ JSON client**. Nó chỉ có nghĩa khi lớp PIP xác nhận đã tải đầy đủ quan hệ và grant cần cho rule hiện hành, trên một snapshot/consistency model thích hợp. Bản thân các kiểu TypeScript không validate dữ liệu runtime.

### Hàm quyết định có kiểm tra tính toàn vẹn chuỗi

```ts
function decideDocumentRead(
  actor: Actor,
  target: ResourceNode,
  snapshot: GraphSnapshot,
  nowMs: number
): Decision {
  if (!actor.active || !actor.tenantMembershipActive ||
      actor.tenantId !== target.tenantId) {
    return { effect: "Deny", reason: "INVALID_SCOPE" };
  }

  if (target.kind !== "document" || target.state !== "active") {
    return { effect: "Deny", reason: "INACTIVE" };
  }

  if (snapshot.kind !== "complete") {
    return {
      effect: "Indeterminate",
      reason: "GRAPH_UNAVAILABLE_OR_INVALID"
    };
  }

  const nodes = snapshot.nodes;
  if (nodes.length < 1 || nodes.length > MAX_LINEAGE_NODES ||
      nodes[0].id !== target.id ||
      nodes[0].kind !== target.kind ||
      nodes[0].parentId !== target.parentId ||
      nodes[0].tenantId !== target.tenantId ||
      nodes[0].authzVersion !== target.authzVersion) {
    return {
      effect: "Indeterminate",
      reason: "GRAPH_UNAVAILABLE_OR_INVALID"
    };
  }

  const visited = new Set<string>();
  for (let i = 0; i < nodes.length; i++) {
    const node = nodes[i];
    const key = node.kind + ":" + node.id;
    if (!node.id || visited.has(key) ||
        node.tenantId !== target.tenantId ||
        node.state !== "active" ||
        (i > 0 && node.kind !== "folder")) {
      return {
        effect: "Indeterminate",
        reason: "GRAPH_UNAVAILABLE_OR_INVALID"
      };
    }
    visited.add(key);

    const expectedParentId =
      i + 1 < nodes.length ? nodes[i + 1].id : null;
    if (node.parentId !== expectedParentId) {
      // Một root thật có parentId=null; thiếu parent khác root.
      return {
        effect: "Indeterminate",
        reason: "GRAPH_UNAVAILABLE_OR_INVALID"
      };
    }
  }

  if (snapshot.grants.some(g =>
    !visited.has(g.resourceKind + ":" + g.resourceId) ||
    g.tenantId !== target.tenantId
  )) {
    return {
      effect: "Indeterminate",
      reason: "GRAPH_UNAVAILABLE_OR_INVALID"
    };
  }

  const appliesToActor = (g: Grant): boolean =>
    (g.principal.kind === "user" && g.principal.id === actor.id) ||
    (g.principal.kind === "group" &&
      actor.groupIds.includes(g.principal.id));

  const matching = snapshot.grants.filter(g => {
    if (g.permission !== "read" || g.revoked ||
        (g.expiresAtMs !== null && nowMs >= g.expiresAtMs) ||
        !appliesToActor(g)) {
      return false;
    }
    // Grant trực tiếp trên document luôn áp dụng cho document.
    // Grant từ ancestor chỉ áp dụng khi có scope descendants.
    return (g.resourceKind === target.kind &&
      g.resourceId === target.id) ||
      g.scope === "descendants";
  });

  if (matching.some(g => g.effect === "deny")) {
    return { effect: "Deny", reason: "EXPLICIT_DENY" };
  }

  // Owner là quan hệ trực tiếp; vẫn chịu deny-overrides như policy đã định.
  // ownerId lấy từ document của server, KHÔNG từ request body.
  const hasDirectOrInheritedAllow =
    target.ownerId === actor.id ||
    matching.some(g => g.effect === "allow");

  if (hasDirectOrInheritedAllow) {
    return { effect: "Permit", reason: "OWNER_OR_RELATION" };
  }
  return { effect: "Deny", reason: "NO_APPLICABLE_ALLOW" };
}
```

Ví dụ này xét cả **owner trực tiếp** (qua `target.ownerId` từ repository), **grant trực tiếp** và **grant kế thừa**. Owner vẫn không vượt qua explicit deny; có thể thay cách biểu diễn owner thành tuple quan hệ đã xác minh trong `grants` nếu kiến trúc authorization sử dụng graph thống nhất. Việc sử dụng `resourceKind` trong grant và khóa visited `kind:id` tránh nhầm tài liệu với folder khi ID của hai loại trùng nhau. `parentId` trong ví dụ luôn trỏ tới **folder**; hệ thống có parent nhiều loại phải biểu diễn và kiểm tra thêm `parentKind`.

### Giới hạn của hàm ví dụ

- `nodes` phải do PIP tạo theo **quan hệ cha–con cùng tenant**, không lấy mảng ID do caller tự ghép.
- `target.ownerId`, `target.parentId`, `target.authzVersion` và snapshot phải đến từ **cùng trạng thái tin cậy**; nếu các giá trị mâu thuẫn, không được sử dụng để cấp quyền.
- `groupIds` phải được kiểm tra phạm vi tenant, expiry, group nesting và thu hồi theo policy; các nhóm khác tenant không được dùng dù ID trùng.
- `matching` giả định `snapshot.grants` là tập đầy đủ các grant trên mọi node của lineage. PIP phải chứng minh tính đầy đủ; nếu bỏ sót `deny` ở ancestor, kết quả có thể sai.
- Một node đã `archived` khiến hàm trả `Indeterminate` do snapshot không thể dùng làm đường cấp quyền. Hệ thống có thể chọn `Deny` nếu biết chắc trạng thái hợp lệ và policy cấm đọc tài nguyên archived; **cả hai đều không cấp quyền**.
- `snapshot.nodes[0]` và `target` cần được lấy từ cùng snapshot nhất quán; nếu target đổi parent giữa hai lần đọc, phải phát hiện bằng version/consistency guard.
- `relationRevision` có ý nghĩa cho kiểm toán/cache, nhưng code không tự xác minh revision của backend; nguồn PIP phải bảo đảm.
- Hàm chỉ cho thấy quyết định tại **một thời điểm**; trước các thao tác ghi phải có transaction/guard để xử lý TOCTOU.

### Ma trận kiểm thử chính sách

| Actor / quan hệ | Kết quả `document:read` dự kiến |
| --- | --- |
| Minh thuộc QA; QA có `allow read descendants` tại folder ancestor | `Permit` nếu không có deny và mọi điều kiện khác hợp lệ |
| Minh có allow ở ancestor nhưng deny trên document | `Deny` |
| Minh có allow trực tiếp document nhưng deny ở ancestor với `descendants` | `Deny` |
| QA chỉ có `allow read self` tại folder ancestor | `Deny` nếu không có allow khác |
| Minh ở tenant B, document ở tenant A | `Deny` |
| Chuỗi cha thiếu một node hoặc có vòng lặp | `Indeterminate`, không cho đọc |
| PIP trả ACL/lineage không đầy đủ | `Indeterminate`, không cho đọc |
| Quyền `update` ở folder nhưng request `read` document | Không suy ra `read` nếu policy không có rule tương ứng |
| Grant hết hạn/đã revoke | Không còn áp dụng |

## 10. PEP tại server: kiểm tra trước khi xuất dữ liệu

Ví dụ endpoint `GET /documents/:id`:

```ts
// Giả mã: các dependency, Request và Reply do ứng dụng định nghĩa.
async function getDocument(request: Request, reply: Reply) {
  const requestId = createTrustedRequestId();
  const principal = await authenticateRequest(request);
  if (!principal) {
    return reply.status(401).send({ error: "UNAUTHENTICATED", requestId });
  }

  const documentId = parseDocumentId(request.params.id);
  if (!documentId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Ví dụ giả định documentId duy nhất toàn cục.
  // Nếu ID chỉ duy nhất trong tenant: dùng khóa (tenantId, documentId)
  // sau khi xác minh tenant scope; không loadById trần.
  const document = await documents.loadTrustedById(documentId);
  if (!document) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  let actor: Actor;
  let snapshot: GraphSnapshot;
  try {
    actor = await principalAttributes.forTenant(
      principal.id, document.tenantId
    );
    snapshot = await graphPip.loadCompleteLineageWithGrants({
      tenantId: document.tenantId,
      documentId: document.id,
      requiredPermission: "read"
    });
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  const decision = decideDocumentRead(
    actor, document, snapshot, Date.now()
  );
  await auditDecision({
    requestId, actorId: principal.id, action: "document:read",
    resourceId: document.id, tenantId: document.tenantId,
    effect: decision.effect, reason: decision.reason
  });

  if (decision.effect === "Indeterminate") {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }
  if (decision.effect !== "Permit") {
    // API private có thể che giấu sự tồn tại của object.
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  reply.header("Cache-Control", "no-store");
  return reply.status(200).send({
    data: toAuthorizedDocumentReadDto(document),
    requestId
  });
}
```

**Giả mã không chạy độc lập.** `documents.loadTrustedById`, `principalAttributes`, `graphPip`, `auditDecision` và hàm DTO là các điểm tích hợp chưa hiện thực. Trong production, lỗi tải document phải được bắt và phản hồi an toàn, không tạo phép rò dữ liệu. Nếu graph/PIP thiếu dữ liệu, truy vấn lỗi hoặc không chứng minh được đường quan hệ, **không trả nội dung**.

Điều kiện `document:read` là quyền ở **cấp đối tượng**, chưa tự cấp quyền xem mọi thuộc tính. DTO có thể cần giới hạn `body`, `ownerEmail`, ACL và field nhạy cảm theo **field-level authorization**. Trước khi stream file, trả `ETag`/`Last-Modified` hoặc `304` cũng phải kiểm tra quyền tương ứng.

### Một lưu ý về hàm `principalAttributes.forTenant`

Nếu actor **không có membership** tại tenant nhưng PIP hoạt động bình thường, kết quả phải được mô hình hóa thành `inactive/not_found` (từ chối), khác với **PIP không truy cập được**. Tuyệt đối không tạo một `Actor` hợp lệ với `tenantMembershipActive=true` như giá trị mặc định khi nguồn lỗi.

## 11. Di chuyển object: đổi parent cũng là đổi ranh giới quyền

Một chức năng **Move document** thường nguy hiểm hơn vẻ ngoài:

```text
Trước:
  folder public_to_project    (QA có read descendants)
      doc_17

Sau:
  folder restricted           (không cấp read cho QA)
      doc_17
```

Chỉ đổi `parentId` đã làm thay đổi quyền suy ra. Ngược lại, nếu di chuyển tài liệu hạn chế vào một folder có `allow read descendants` rộng, dữ liệu có thể vô tình được tiết lộ cho nhiều người.

### Những quyền cần kiểm tra khi reparent

Đối với `POST /documents/doc_17/move`, policy có thể yêu cầu:

1. Actor có permission **move** trên tài liệu đích, không chỉ `document:read`.
2. Actor có quyền phù hợp trên **source parent** và **destination parent**; quyền “thêm vào folder” khác quyền “lấy tài liệu ra”.
3. Source/destination tenant thực tế được xác minh; trong policy single-tenant, **không** cho nối cạnh cha–con qua tenant.
4. Destination không phải chính document hoặc hậu duệ của node đang di chuyển (ngăn vòng lặp).
5. Các ràng buộc về classification, retention, owner, explicit deny và quyền hiện tại/sau move đều được kiểm tra.
6. Transaction cập nhật parent link, graph/relation revision, cache invalidation/audit (hoặc outbox) theo thiết kế nhất quán.
7. Đối với di chuyển qua tenant được hỗ trợ tường minh, dùng **workflow riêng** để chuyển ACL, owner, grant và các dữ liệu phụ thuộc, không chỉ sửa `tenantId`.

**Không dùng nguyên `newParentId` từ request như bằng chứng caller có quyền trên thư mục đó.** Đây chỉ là ID yêu cầu để server tra cứu và kiểm tra.

### Pseudo-transaction cho reparent

```ts
// Giả mã thuật toán, không phải code transaction đầy đủ.
async function moveDocument(cmd: MoveDocumentCommand, actor: Principal) {
  return database.transaction(async tx => {
    const document = await tx.loadDocumentForUpdate(cmd.documentId);
    const oldParent = await tx.loadParentForUpdate(document.parentId);
    const newParent = await tx.loadFolderForUpdate(cmd.newParentId);

    assertSameTenant(document, oldParent, newParent);
    await requirePermit(actor, "document:move", document, tx);
    await requirePermit(actor, "folder:remove-child", oldParent, tx);
    await requirePermit(actor, "folder:add-child", newParent, tx);
    await requireNoCycleOrInvalidDescendant(document, newParent, tx);
    await requireClassificationAndStateRules(document, newParent, tx);

    await tx.changeParentWithVersionGuard({
      documentId: document.id,
      expectedParentId: oldParent.id,
      expectedVersion: document.authzVersion,
      newParentId: newParent.id
    });
    await tx.bumpRelationRevisions(document.id, oldParent.id, newParent.id);
    await tx.enqueueAuditAndInvalidationOutbox({
      actorId: actor.id, action: "document:move",
      documentId: document.id,
      sourceParentId: oldParent.id,
      destinationParentId: newParent.id
    });
  });
}
```

Điều kiện `requireNoCycleOrInvalidDescendant` phải kiểm tra trên **đồ thị đủ mới** và chống thay đổi cạnh đồng thời. Đối với thao tác move nhiều node, cần chiến lược khóa/serialization hoặc version bảo vệ cả chuỗi quan hệ. Kiểm tra một lần rồi ghi bằng truy vấn chỉ `WHERE id=?` có thể mắc **TOCTOU (time-of-check to time-of-use)**.

## 12. Xung đột policy và ngoại lệ inheritance

Một thiết kế cần tránh suy luận quyền theo “cảm giác”:

| Tình huống | Cần đặc tả rõ |
| --- | --- |
| Folder cho read descendants, document con restricted | Cho phép hay yêu cầu clearance thêm? |
| Folder cha allow, folder trung gian deny | Deny có ghi đè allow không? |
| Document có allow trực tiếp nhưng cha deny descendants | Có ngoại lệ cho direct allow không? |
| Owner document khác owner folder | Quyền owner có lan giữa hai resource không? |
| Folder cho share, document con không cho share | Action share có được kế thừa không? |
| Tài liệu nằm dưới hai folder (multi-parent) | Any-path allow hay all-path/deny-overrides? |
| Folder chuyển tenant | Inherited ACL được thu hồi, chuyển đổi hay phê duyệt lại? |
| Folder bị archived, document vẫn active | Có cho đi qua parent archived để đọc con không? |
| Principal bị xóa khỏi group | Quyền suy diễn dừng hiệu lực khi nào? |

Trong ví dụ của bài, **deny-overrides** và **action-scoped inheritance** đã được chọn trước; nếu tổ chức muốn áp dụng một thuật toán khác, cần ghi thành rule có phiên bản và negative tests tương ứng.

### “Stop inheritance” và boundary đặc biệt

Một số hệ thống có folder đánh dấu `inheritanceBoundary=true`, hoặc document `confidential` không nhận allow từ folder cha. Đó là một rule hợp lệ nếu được thiết kế tường minh. Khi duyệt ancestor, thuật toán phải dừng/đổi ngữ nghĩa đúng boundary **mà vẫn không bỏ qua deny bắt buộc** theo policy. Không tự coi `inheritanceBoundary` vắng mặt là `false` nếu dữ liệu cần thiết không được tải.

**Rule không đơn điệu:** thêm một quan hệ `allow` có thể tăng quyền, nhưng thêm `deny` có thể làm mất quyền. Nếu engine chỉ tối ưu theo allow và không biểu diễn deny, phải nêu rõ giới hạn và dùng cách triển khai policy tương thích thay vì giả định deny-overrides đã có sẵn.

## 13. Cache, revision và thu hồi quyền kế thừa

Quyền ReBAC phụ thuộc **nhiều resource khác nhau**. Một `Permit` trên `doc_17` có thể bị vô hiệu bởi:

- Minh rời nhóm QA hoặc group QA bị thu hồi quyền ở folder cha.
- Folder trung gian bị move, xóa, archived hoặc đổi tenant.
- Grant `deny` mới được thêm vào một ancestor.
- Document thay owner/classification hoặc trạng thái.
- Chính sách thay đổi cách kế thừa hoặc độ sâu tối đa.
- Grant hết hạn, group membership hết hạn, session bị thu hồi.

Vì vậy cache key không nên chỉ là `subjectId:documentId`. Cần xét:

```text
principal + action + resourceType/id + tenant
+ policyVersion
+ resourceAuthzVersion
+ lineage/relationRevision
+ membership/groupRevision
+ relevant grantRevision
+ context / expiry / consistency token
```

Không nhất thiết đưa toàn bộ đường graph và PII vào key; có thể dùng version/digest từ hệ thống authorization. Cần định nghĩa **độ trễ thu hồi tối đa được chấp nhận**. Nếu dự án yêu cầu thu hồi ngay, TTL dài không đủ; phải có invalidation/version/consistent read hoặc không cache `Permit` cho các action nhạy cảm.

### Invalidation theo hậu duệ

Khi quyền trên folder `f_5` thay đổi, **mọi document hậu duệ** có thể bị ảnh hưởng. Chỉ xóa cache của `f_5` là thiếu. Các chiến lược có thể gồm revision gắn với nhánh, version của graph, reverse dependency, thay đổi thế hệ cache hoặc tái đánh giá khi quan hệ thay đổi.

Đừng tự dùng `Permit` cũ nếu không tải được lineage hoặc ACL mới mà không chứng minh kết quả còn hiệu lực. `PIP unavailable` khác với `no allow grant`.

### Quyền tại enqueue và execute

Một job export được enqueue khi Minh có quyền đọc folder, nhưng chạy sau khi Minh rời QA. Chính sách cần xác định **tái xác minh lúc chạy** hay sử dụng capability hạn chế thời gian/phạm vi có cơ chế thu hồi. `202 Accepted` không cấp quyền đọc nội dung vĩnh viễn; endpoint tải output và xem job cũng phải kiểm tra riêng.

## 14. Multi-tenant và tài nguyên chia sẻ qua quan hệ

Trong SaaS, cùng một ID folder có thể xuất hiện ở nhiều tenant nếu schema dùng khóa kép. Mọi cạnh `child.parent`, `group.member` và `grant` phải được phân giải **trong namespace chính xác**.

**Phản mẫu:**

```ts
// SAI: document và folder được tải theo ID, không xét tenant.
const document = await db.documents.findById(documentId);
const folder = await db.folders.findById(document.parentId);
if (folder.viewerUserIds.includes(currentUser.id)) {
  return document;
}
```

Nếu dữ liệu sai tenant, ID trùng hoặc parent link giả, code trên có thể cho quyền qua folder không thuộc object thật. Trong mô hình internal single-tenant, cần xác minh `document.tenantId === folder.tenantId` trên **mọi cạnh**.

### Chia sẻ xuyên tenant là chính sách riêng

Một nền tảng có thể cho user org_a xem tài liệu org_b qua invitation/grant cụ thể. Khi đó quyền phải gắn với **grantee, action, resource, issuer, expiry, scope và điều kiện revoke**. Không tự tạo quyền toàn tenant B hoặc cho phép các quan hệ parent công khai nối tùy ý giữa tenant A và B.

Với **resource owner tenant** và tenant nhận chia sẻ, cần xác định rõ:

- Ai được sửa nội dung, thay parent, xóa và thu hồi?
- Quyền của tenant nhận chia sẻ có lan tới children hay chỉ một resource?
- Khi object di chuyển, grant tiếp tục hay hết hiệu lực?
- Những field/metadata nào tenant nhận được phép xem?

Nếu hệ thống không hỗ trợ cross-tenant inheritance, mọi đường cha–con vượt tenant phải được coi là dữ liệu không hợp lệ, **không cấp quyền**.

## 15. Bảo vệ các đường thực thi khác: list, GraphQL, batch, export

Một endpoint `GET /documents/:id` có policy đúng chưa bảo đảm cả hệ thống an toàn. Các đường khác cũng phải áp dụng logic kế thừa tương đương:

| Đường thực thi | Cần kiểm soát |
| --- | --- |
| `GET /folders/:id/children` | Quyền liệt kê folder không tự cho đọc nội dung mọi child |
| `GET /documents` với filter project | Chỉ trả item mà actor được phép; count/facet không lộ dữ liệu ngoài quyền |
| Search index | Search result phải phản ánh quyền hiện hành, kể cả sau reparent/revoke |
| GraphQL nested resolver | Truy vấn `folder { documents { content } }` phải kiểm tra quyền từng document/field |
| Export/Download | Kiểm tra quyền trên đối tượng và tập con được xuất; không dựa chỉ vào job ID |
| Batch delete/move | Kiểm tra từng object, source/destination và policy atomic/per-item |
| gRPC/microservice | Không tin service network để bỏ qua quan hệ tenant/ACL |
| WebSocket/SSE subscription | Kiểm tra lúc đăng ký và khi quyền thay đổi theo cơ chế sản phẩm |

**Authorization-aware filtering:** lọc tập resource theo quyền trước khi tính `total`, pagination, sort/facet nếu metadata đó nhạy cảm. Việc chỉ lọc `items[]` ở cuối sau khi đã đếm toàn hệ thống vẫn có thể làm lộ thông tin.

Với batch thao tác, thiết kế rõ **all-or-nothing** hay **per-item**; đừng để một child không có quyền làm lộ cấu trúc của nhánh khác trong response lỗi.

## 16. Audit và khả năng điều tra một quyết định qua quan hệ

Một sự kiện audit có thể ghi **bằng chứng giải thích đủ để truy vết**, nhưng không nhất thiết lưu toàn bộ graph:

```json
{
  "requestId": "req_620",
  "subjectId": "usr_minh",
  "action": "document:read",
  "resourceId": "doc_17",
  "resourceTenantId": "org_a",
  "decisionEffect": "Permit",
  "policyVersion": "doc-access-v7",
  "relationRevision": "graph-org-a-204",
  "evidenceSummary": {
    "matchedGrantResource": "folder:f_5",
    "matchedRelation": "group:qa#viewer",
    "ancestorDepth": 2
  },
  "enforcementOutcome": "RESPONSE_ALLOWED"
}
```

Đây là dữ liệu minh họa. Khi điều tra `Deny` hoặc `Indeterminate`, có thể cần ghi lý do như `EXPLICIT_DENY`, `MISSING_PARENT`, `GRAPH_UNAVAILABLE` hoặc `WRONG_TENANT`. Không trả danh sách ACL/nhóm/owner/tenant không được phép biết cho client. Audit cần kiểm soát truy cập, thời hạn lưu và tính toàn vẹn; không ghi token, secret hoặc toàn bộ nội dung tài liệu không cần thiết.

### Quyết định, enforcement và business outcome khác nhau

`Permit` chỉ cho phép **thực thi**. Một thao tác `document:move` có thể được `Permit` nhưng DB rollback vì conflict; audit phải phân biệt `DECISION_PERMIT` và `TRANSACTION_ROLLED_BACK`. Một truy vấn đọc có thể bị từ chối bởi nghĩa vụ redaction hoặc lỗi PEP dù PDP cho `Permit`.

## 17. Các lỗi triển khai thường gặp

| Lỗi | Biểu hiện | Hướng khắc phục |
| --- | --- | --- |
| Kế thừa toàn bộ action | `read folder` thành `delete document` | Explicit action inheritance matrix |
| Tin parent ID từ client | Request tự gắn document vào folder được quyền | Tải quan hệ thật từ DB/graph |
| Chỉ kiểm tra cha trực tiếp | Bỏ deny ở ancestor cao hơn | Duyệt đủ chiều sâu theo policy |
| Không phân biệt root và missing parent | Truy vấn fail thành `parentId=null` | Snapshot completeness; fail closed |
| Không kiểm tra tenant trên từng cạnh | Suy quyền từ folder org_b sang doc org_a | Tenant-bound graph traversal/constraint |
| Bỏ qua chu kỳ | Traversal lặp vô hạn hoặc bỏ sót policy | Visited set, max depth, consistency |
| Chỉ tải allow | Không thấy explicit deny ở ancestor | Tải đủ grant theo policy |
| Đọc ACL cũ | Quyền nhóm đã bị revoke | Revision/TTL/invalidation đúng cam kết |
| Move không kiểm tra destination | Đưa tài liệu restricted vào folder public | Authorization cho move + old/new parent |
| Lock chỉ document | Parent/grant thay đổi giữa check và commit | Transaction/guard đầy đủ nguồn quyền |
| Trả nguyên entity | Lộ owner, group, ACL và classification | DTO/field-level projection |
| Query list lọc sau khi count | Lộ tổng số tài liệu ngoài quyền | Filter/aggregate trên tập đã cấp quyền |
| Tin group claim client | User tự khai `memberOf=qa` | PIP xác minh membership theo tenant |
| Tự coi shared link là membership | Một grant read trên doc thành quyền toàn folder | Scope grantee/action/resource rõ |
| Owner override deny ngoài policy | Cùng request trả Permit ở service này, Deny ở service khác | Rule combining thống nhất/test |

## 18. Ma trận kiểm thử parent-child relationship

Thiết lập fixture có **hai tenant**, nhiều cấp folder, một document owner, một nhóm QA, các grant allow/deny, trạng thái tài nguyên và revision. Kiểm thử cả **quyết định** lẫn **side effect**, nhất là khi quan hệ thay đổi.

| Trường hợp | Kỳ vọng |
| --- | --- |
| User có allow `read descendants` ở folder cha gần nhất | Có thể `Permit` đọc document con |
| User có allow ở folder ông sau nhiều cấp | `Permit` nếu policy transitive và không có deny |
| Folder cha chỉ có `scope=self` | Không lan quyền xuống document |
| User thuộc nhóm QA và group có viewer grant | Áp dụng theo group membership đã xác minh |
| User không thuộc QA dù client tự khai QA | Không có quyền qua quan hệ nhóm |
| Grant allow trực tiếp ở document | Có thể `Permit` nếu rule còn thỏa |
| Grant deny trực tiếp ở document và allow ancestor | `Deny` theo deny-overrides |
| Grant deny ancestor và allow trực tiếp ở document | `Deny` theo ví dụ |
| Quyền update ở folder nhưng request read document | Không suy nhầm action |
| Quyền read folder nhưng request delete document | `Deny` nếu thiếu quyền delete riêng |
| Group membership bị revoke | Quyền kế thừa chấm dứt trong giới hạn thu hồi |
| Grant ở ancestor hết hạn | Không tiếp tục dùng allow sau expiry |
| Actor org_b nhưng document/folder ở org_a | `Deny` |
| Parent thực tế org_b, child org_a | Không cấp quyền; dữ liệu không hợp lệ |
| ID folder lặp ở hai tenant | Không lấy nhầm folder khác tenant |
| Parent ID thiếu dữ liệu do hỏng quan hệ | `Indeterminate`/lỗi an toàn, không `Permit` |
| PIP timeout khi tải lineage hoặc ACL | Không `Permit` |
| Chuỗi cha có chu kỳ | Phát hiện và chặn; không loop vô hạn |
| Chuỗi cha vượt giới hạn độ sâu | Không cho phép từ snapshot không đầy đủ |
| Folder ancestor `archived` hoặc không active | Không áp dụng quyền kế thừa trái chính sách |
| Document chuyển sang folder không có allow | Quyền được tính lại; cache cũ không mở quyền |
| Document chuyển sang folder có allow rộng | Move cần authorization và kiểm tra classification |
| User chỉ được add child vào destination, không được move source | Không thực hiện move |
| Move tạo vòng lặp cha–con | Bị chặn cả khi có race concurrent |
| Parent/grant bị thay đổi giữa PDP và transaction | Guard/recheck chặn ghi nếu quyền mất hiệu lực |
| Graph cache chưa invalidate sau reparent | Test phát hiện stale `Permit` |
| Query list/count/search có document ngoài quyền | Không lộ item hoặc metadata trái quyền |
| GraphQL resolver đọc document qua folder | Không bỏ qua object- và field-level |
| Worker export chạy sau khi group bị thu hồi | Áp dụng policy tại execute hoặc capability có phạm vi rõ |
| Cross-tenant share cấp read trên một document | Không mở quyền toàn folder/tenant hoặc action khác |
| Response lỗi chứa danh sách ancestor bí mật | Test phát hiện rò rỉ |
| Audit decision ghi matched relation/version | Có bằng chứng đủ truy vết, không ghi secret |

### Bài tập tình huống

**Tình huống A — Kế thừa không đúng action.** QA có `read descendants` trên `folder:f_5`. Endpoint `DELETE /documents/doc_17` kiểm tra cùng hàm `canReadViaParent` rồi xóa. Sai ở đâu?

**Đáp án:** Quyền đọc không tự cấp quyền xóa. Cần action `document:delete` và chính sách kế thừa riêng (nếu có), cùng object/tenant authorization và transaction.

**Tình huống B — Allow ở ông, deny ở cha.** Group QA được phép đọc folder gốc; Minh bị deny read descendants tại folder trung gian. Minh có đọc được tài liệu ở dưới folder trung gian không?

**Đáp án:** Không trong policy ví dụ `deny-overrides`. Cần tải đủ ancestor và grant, không dừng ngay khi tìm thấy allow đầu tiên.

**Tình huống C — Thiếu parent.** `doc_17.parentId=f_6` nhưng PIP không tải được `f_6`. Developer coi `doc_17` là root và cho owner đọc. Có nên làm không?

**Đáp án:** Không được **tự suy** root từ lỗi tải parent; cần phân biệt dữ liệu không tồn tại được xác nhận, root thật `parentId=null`, và nguồn không sẵn sàng. Nếu policy cần kiểm tra deny trên ancestor, thiếu đường cha đồng nghĩa không đủ bằng chứng cấp quyền.

**Tình huống D — Chuyển tài liệu.** Actor có quyền edit document và add-child vào folder công khai. Actor chuyển document `restricted` vào folder đó, sau đó mọi viewer folder đọc được. Cần bổ sung gì?

**Đáp án:** Move là action nhạy cảm: cần kiểm tra source/destination, classification/visibility, quyền thay quan hệ, ranh giới tenant, vòng lặp và transaction/invalidation trước khi commit.

**Tình huống E — Một user ở hai tenant.** Lan là editor ở org_a và viewer ở org_b. Document thuộc org_b nhưng parent ID được truyền từ folder org_a trong request. Có thể dùng quyền từ org_a để đọc document org_b không?

**Đáp án:** Không. Phải tải parent thực từ server và kiểm tra cùng tenant qua mọi cạnh. Role và grant ở org_a không tự tạo quyền ở org_b.

**Tình huống F — Cache sau thu hồi group.** Minh rời nhóm QA, nhưng response cache và authorization cache vẫn trả nội dung từ quyền cũ trong một giờ. Cần thay đổi gì?

**Đáp án:** Cache phải tính đến group/grant/relation revision, TTL và cam kết độ trễ thu hồi; dữ liệu nhạy cảm có thể cần tái đánh giá trực tiếp, invalidation cho hậu duệ và bảo vệ response cache theo principal/tenant.

## 19. Checklist triển khai

- [ ] Parent-child relationship được định danh đúng resource, tenant và loại quan hệ?
- [ ] Rule cho phép kế thừa **action nào**, độ sâu nào và scope `self/descendants` được khai báo tường minh?
- [ ] Quy tắc xung đột allow/deny, owner, group và trường hợp ngoại lệ rõ ràng?
- [ ] PIP tải đầy đủ đường ancestor và grant, có nguồn/provenance/version nhất quán?
- [ ] Phân biệt root thật với missing parent, DB/PIP timeout và snapshot không đủ?
- [ ] Có giới hạn độ sâu, kiểm tra visited/cycle và kiểm thử trường hợp multi-parent nếu hỗ trợ?
- [ ] Membership/role/group được xác minh từ server và đúng tenant của resource?
- [ ] Các cạnh parent–child có ràng buộc toàn vẹn cùng tenant, parent type và quan hệ cha–con?
- [ ] PEP chặn `Deny`, `NotApplicable`, `Indeterminate` và lỗi trước khi xuất dữ liệu hoặc ghi DB?
- [ ] Move/reparent có kiểm tra permission source/destination, classification, vòng lặp và race condition?
- [ ] Graph/ACL cache được invalidated khi tổ tiên, grant, group, owner hoặc policy thay đổi?
- [ ] List/search/GraphQL/batch/download/worker dùng policy object và field tương đương?
- [ ] Response lỗi không tiết lộ ancestor/ACL/owner/tenant; audit giữ bằng chứng tối thiểu?
- [ ] Negative test bao phủ deny kế thừa, cross-tenant, thiếu parent, stale grant và TOCTOU?

## 20. Kết luận

**Parent-child relationship** là nền tảng của nhiều hệ thống **Relationship-Based Access Control (ReBAC)**: quyền có thể được suy ra dọc theo đường từ resource con tới folder/project/tenant cha, kết hợp với quan hệ user–group hoặc role đã được xác minh. Tuy nhiên, **cạnh quan hệ là dữ liệu**, không phải một lệnh cấp quyền tự động. Chỉ những action được policy quy định mới được kế thừa, trong đúng phạm vi, trạng thái, tenant và thuật toán gộp rule.

Để triển khai an toàn, cần xác minh **đường cha–con đầy đủ và nhất quán**, chống vòng lặp, kiểm tra deny/allow cùng group membership, ràng buộc tenant tại mỗi cạnh, quản lý move/reparent như một action nhạy cảm, vô hiệu hóa quyết định cache sau thay đổi quan hệ và thực thi ở **server PEP**. Khi kết hợp với RBAC, ABAC, quyền theo đối tượng, kiểm toán và kiểm thử BOLA/IDOR, mô hình cha–con sẽ giảm việc cấp grant thủ công mà vẫn giữ **least privilege**, **deny by default** và **fail closed**.
