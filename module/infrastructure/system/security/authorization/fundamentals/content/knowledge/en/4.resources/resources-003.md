# Resource hierarchy — Phân cấp tài nguyên trong hệ thống phân quyền

## Mục tiêu học tập

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, tài nguyên (*resource*) là đối tượng mà một chủ thể (*principal*) muốn thực hiện hành động. Bài này thuộc chương **Resource (bổ sung 2)** và tập trung vào câu hỏi: **quan hệ cha–con giữa các tài nguyên ảnh hưởng thế nào đến quyết định cấp quyền?**

Sau bài học, bạn có thể:

1. Nhận diện cây tài nguyên và phân biệt **quan hệ chứa đựng**, **quan hệ sở hữu**, **liên kết tham chiếu** với **kế thừa quyền truy cập**.
2. Thiết kế quy tắc kế thừa quyền rõ ràng, bao gồm quyền ở tài nguyên cha, quyền ở tài nguyên con, ngoại lệ và ranh giới không cho kế thừa.
3. Áp dụng RBAC, ABAC và quyền cấp đối tượng trong một hệ thống nhiều tenant mà không để quyền rò rỉ qua các nhánh tài nguyên.
4. Xác minh chuỗi tổ tiên từ dữ liệu server, kiểm tra quyền khi đọc/ghi/chuyển tài nguyên và xử lý chính sách **deny by default**.
5. Viết kiểm thử đối với BOLA/IDOR, thao tác di chuyển tài nguyên, thay đổi quyền ở cha và liên kết xuyên tenant; ghi audit đủ để giải thích quyết định.

## 1. Resource hierarchy là gì?

**Resource hierarchy** là mô hình tổ chức tài nguyên theo các cấp hoặc các quan hệ có hướng, thường là từ **cha** đến **con**. Ví dụ, một hệ thống quản lý tài liệu có tổ chức (*tenant*), không gian làm việc, dự án, thư mục và tệp.

```mermaid
flowchart TD
    T["Tenant: công ty A"] --> W["Workspace: Kỹ thuật"]
    W --> P["Project: Apollo"]
    P --> F["Folder: Thiết kế"]
    F --> D1["Document: API.md"]
    F --> D2["Document: schema.sql"]
    T --> H["Workspace: Nhân sự"]
    H --> S["Document: Hợp đồng"]
```

Mỗi nút trong sơ đồ là một tài nguyên có thể có danh tính, loại, tenant và chính sách quyền riêng. Quan hệ cha–con giúp hệ thống xác định một tệp nằm dưới thư mục nào, một dự án thuộc workspace nào, hoặc một tác vụ thuộc dự án nào.

Trong phân quyền, việc sử dụng cấu trúc phân cấp thường phục vụ hai mục tiêu:

- **Giới hạn phạm vi:** một principal được quản lý tài nguyên trong workspace A không mặc nhiên quản lý workspace B.
- **Quản lý quyền tập trung:** thay vì cấp thủ công cho hàng nghìn tệp, chính sách có thể cho phép quyền đọc trên một thư mục được áp dụng xuống các tệp con.

Điều quan trọng là **cây tài nguyên tự nó không tạo ra quyền**. Quyền được kế thừa hay không phải do **chính sách phân quyền** quy định. Một tài liệu nằm trong thư mục người dùng đọc được chưa chắc cũng được đọc nếu nó là tài liệu bí mật có quy tắc riêng.

## 2. Phân biệt các loại quan hệ giữa tài nguyên

Nhiều lỗi phân quyền xuất phát từ việc nhầm một kiểu quan hệ với một kiểu khác.

| Quan hệ | Ví dụ | Ý nghĩa đối với cấp quyền |
| --- | --- | --- |
| **Containment / parent–child** | Thư mục `design` chứa `api.md` | Có thể là cơ sở để kế thừa quyền nếu chính sách cho phép |
| **Ownership** | `usr_12` là người tạo `api.md` | Chỉ tạo quyền khi chính sách định nghĩa quyền theo chủ sở hữu; không suy từ vị trí của tệp |
| **Membership** | Người dùng thuộc dự án `apollo` | Có thể tạo quyền qua RBAC hoặc quan hệ, tùy chính sách dự án |
| **Reference / link** | Tài liệu A chứa URL trỏ đến tài liệu B | Không mặc nhiên cấp quyền đọc B |
| **Dependency** | Task X phụ thuộc task Y | Không mặc nhiên cấp quyền thực hiện Y |
| **Share / delegation** | Chủ tài liệu chia sẻ riêng cho `usr_31` | Là grant cấp đối tượng, cần kiểm chứng người cấp có quyền chia sẻ |

**Ví dụ:** Một báo cáo của tenant B được gắn liên kết trong trang wiki của tenant A. Người có quyền xem wiki A **không** được tự động xem nội dung báo cáo B. Nếu hệ thống hỗ trợ chia sẻ xuyên tenant, cần một cơ chế chia sẻ riêng với đối tượng, scope, người cấp quyền và thời hạn được kiểm soát. Một URL hoặc một khóa ngoại tham chiếu không đủ để vượt ranh giới tenant.

### 2.1. Cây, DAG và đồ thị tổng quát

Không phải ứng dụng nào cũng có cùng cấu trúc:

- **Tree (cây):** mỗi nút con có nhiều nhất một cha; giữa nút và gốc có một đường tổ tiên. Phù hợp với tenant → workspace → project → folder → file.
- **DAG (đồ thị có hướng không chu trình):** một tài nguyên có thể có nhiều cha, ví dụ một tài liệu xuất hiện trong nhiều bộ sưu tập. Khi đó cần quyết định quyền từ **một** hay **tất cả** đường tổ tiên, quyền `DENY` có ưu tiên hay không và làm sao tránh mở quyền ngoài ý muốn.
- **Graph (đồ thị tổng quát):** quan hệ có thể tạo chu trình hoặc nhiều kiểu cạnh. Cần chính sách kiểm soát đường đi và loại cạnh; không nên áp dụng thuật toán kế thừa kiểu cây cho mọi cạnh một cách mù quáng.

Bài này chọn **cây một cha** làm mô hình thực hành. Khi ứng dụng cần nhiều cha, phải thiết kế rõ semantics của từng quan hệ và ngăn chu trình trước khi triển khai suy diễn quyền.

## 3. Quy tắc kế thừa quyền: thiết kế trước khi viết code

Giả sử hệ thống tài liệu hỗ trợ hai hành động `resource.read` và `resource.update`, với các grant cấp tại từng nút. Có nhiều mô hình hợp lệ, nhưng **phải chọn và tài liệu hóa chính xác một mô hình**.

| Mô hình | Ý nghĩa | Điểm cần cân nhắc |
| --- | --- | --- |
| **Không kế thừa** | Grant trên thư mục chỉ áp dụng cho chính thư mục | Chặt chẽ, nhưng phải cấp quyền riêng cho từng con hoặc dùng cơ chế nhóm khác |
| **Kế thừa xuống** | Grant `ALLOW` trên cha áp dụng cho con, trừ khi chính sách khác hạn chế | Quản trị thuận tiện; dễ tạo quyền rộng nếu người quản trị không hiểu phạm vi |
| **Kế thừa có điểm dừng** | Một nhánh đặt ranh giới và chỉ xét grant dưới ranh giới đó | Phù hợp thư mục bí mật; cần triển khai và kiểm thử rõ |
| **Kết hợp ALLOW và DENY** | Quyền từ cha có thể được từ chối tường minh ở con | Cần thứ tự ưu tiên và cách giải quyết xung đột nhất quán |

Đối với ví dụ xuyên suốt, ta chọn **chính sách minh họa**:

1. Grant `ALLOW` ở một nút có thể áp dụng cho nút đó và các hậu duệ qua các cạnh cha–con hợp lệ.
2. Grant `DENY` tường minh ở bất kỳ nút nào trên chuỗi tổ tiên được xét sẽ **ưu tiên hơn** `ALLOW` đối với cùng principal và action.
3. Nếu không có `ALLOW` phù hợp thì **DENY** (*deny by default*).
4. Mỗi nút có thể đặt `inheritPermissions = false` để **dừng xét grant từ các tổ tiên phía trên**. Grant ngay tại nút này và bên dưới vẫn được xét.
5. Không xét grant từ tài nguyên thuộc tenant khác. Việc chia sẻ xuyên tenant là một luồng riêng, không được mô phỏng bằng cách gắn nút sang cây của tenant khác.

Đây là **quy tắc được chọn cho bài thực hành**, không phải hành vi mặc định của mọi cơ sở dữ liệu, framework hay nhà cung cấp danh tính. Một số hệ thống dùng mô hình từ chối chỉ ở nút hiện tại; một số không có `DENY` tường minh. Không nên trộn các semantics trong cùng API.

### 3.1. Ví dụ thực tế về kế thừa

```mermaid
flowchart TD
    T["Tenant A"] --> W["Workspace Engineering<br/>ALLOW usr_12: resource.read"]
    W --> F["Folder Public"]
    F --> D["File guide.md"]
    W --> S["Folder Secrets<br/>inheritPermissions=false"]
    S --> K["File keys.md"]
    W --> R["File roadmap.md<br/>DENY usr_12: resource.read"]
```

Trong mô hình đã chọn:

| Yêu cầu của `usr_12` | Kết quả | Giải thích |
| --- | --- | --- |
| Đọc `guide.md` | `ALLOW` | Kế thừa `ALLOW` từ workspace |
| Đọc `roadmap.md` | `DENY` | `DENY` trực tiếp trên tệp có ưu tiên |
| Đọc `keys.md` | `DENY` | Nhánh `Secrets` dừng kế thừa; không có `ALLOW` phía dưới |
| Đọc `keys.md` sau khi được cấp `ALLOW` tại `Secrets` | `ALLOW` | Grant mới nằm trong phần chuỗi được phép xét, nếu không có `DENY` áp dụng |

**Phân biệt hai cách kiểm tra:** một hệ thống có thể yêu cầu quyền `traverse` hoặc `list` trên từng thư mục để đi qua đường dẫn; hệ thống khác có thể cho mở trực tiếp tệp khi có `read` trên chính tệp. Quy tắc *traversal* phải được định nghĩa độc lập, không thể suy từ `read` một cách phổ quát.

## 4. Principal, action, resource và context trong cây tài nguyên

Đối với một request, bộ kiểm tra quyền nhận bốn loại đầu vào:

```text
authorize(principal, action, resource, context) -> ALLOW | DENY
```

Ví dụ một nhà phát triển gửi yêu cầu đọc tài liệu:

```http
GET /api/tenants/tenant-a/workspaces/eng/documents/doc-708 HTTP/1.1
Authorization: Bearer <access-token>
```

- **Principal:** người dùng hoặc dịch vụ được ánh xạ từ phiên/token **đã xác thực**.
- **Action:** `resource.read` (hoặc một permission được chuẩn hóa cho loại tài nguyên thực tế).
- **Resource:** `doc-708` cùng các thuộc tính được tải từ kho dữ liệu phía server: `tenantId`, `parentId`, `classification`, trạng thái.
- **Context:** tenant đang được đề nghị, thời điểm, mức xác thực, phiên bản chính sách, điều kiện môi trường hoặc mối liên hệ với tác vụ.

Đường dẫn `/tenants/tenant-a/...` chỉ là **đề nghị phạm vi từ client**. Server phải xác minh tenant mà principal được phép hoạt động, tenant thực của tài liệu và các nút tổ tiên; không chấp nhận đường dẫn làm bằng chứng quyền.

### 4.1. RBAC gắn với phạm vi trong hierarchy

Role có thể được gán ở cấp tenant, workspace hoặc project. Ví dụ:

| Principal | Scope | Role | Phạm vi áp dụng dự kiến |
| --- | --- | --- | --- |
| `usr_12` | Workspace `eng` của tenant A | `viewer` | Chỉ các tài nguyên trong phạm vi `eng` mà chính sách cho kế thừa |
| `usr_30` | Project `apollo` của tenant A | `editor` | Các tài nguyên thuộc `apollo` theo định nghĩa role |
| `usr_70` | Tenant B | `tenant_admin` | Tài nguyên tenant B; không áp dụng cho tenant A |

**Role là quan hệ gán quyền, không phải đường tổ tiên.** Thiết kế có thể chuyển role thành grant phù hợp khi đánh giá, nhưng phải giữ ranh giới scope và loại hành động: có quyền sửa tài liệu không mặc nhiên có quyền thay đổi ACL, di chuyển thư mục hoặc quản trị tenant.

### 4.2. ABAC và quyền cấp đối tượng

ABAC có thể cấm đọc tài liệu `classification=restricted` nếu principal không thuộc nhóm đủ điều kiện, hoặc yêu cầu MFA cho thao tác xuất dữ liệu. Các điều kiện này có thể **hạn chế một `ALLOW` kế thừa**; không nên để quyền từ thư mục cha vô hiệu hóa các điều kiện bảo mật của tài nguyên con.

Quyền cấp đối tượng cho phép chia sẻ trực tiếp `doc-708` với `usr_44`. Một grant trực tiếp trên tệp cần đi qua cùng quy trình xác thực, kiểm tra tenant và hạn chế ABAC. Khi chia sẻ riêng, hệ thống phải xác minh **người chia sẻ có quyền cấp quyền** (`resource.share`) đối với chính đối tượng; quyền `read` không tự đồng nghĩa với quyền `share`.

## 5. Mô hình dữ liệu cây tài nguyên

Với cơ sở dữ liệu quan hệ, cách phổ biến là lưu **adjacency list**: mỗi nút có `parent_id` trỏ tới cha trực tiếp.

```sql
CREATE TABLE resources (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    parent_id TEXT NULL REFERENCES resources(id),
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    inherit_permissions BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX resources_parent_idx ON resources(parent_id);
CREATE INDEX resources_tenant_parent_idx ON resources(tenant_id, parent_id);

CREATE TABLE resource_acl (
    resource_id TEXT NOT NULL REFERENCES resources(id),
    principal_id TEXT NOT NULL,
    action TEXT NOT NULL,
    effect TEXT NOT NULL CHECK (effect IN ('ALLOW', 'DENY')),
    PRIMARY KEY (resource_id, principal_id, action)
);
```

Đây là lược đồ đơn giản phục vụ học tập. Ở hệ thống thực tế cần ràng buộc hoặc logic giao dịch để bảo đảm **cùng tenant**, **không có chu trình**, **đúng loại cha được phép** và **không có cha khi tài nguyên là root**. Khóa ngoại `parent_id` ở trên **chưa tự đảm bảo** tất cả các điều kiện này. Nếu ID không duy nhất trên toàn hệ thống, cần khóa/phép tham chiếu kết hợp `tenant_id` phù hợp.

### 5.1. Lấy chuỗi tổ tiên đáng tin cậy

Truy vấn sau dùng PostgreSQL và lấy tổ tiên của tài nguyên **từ con lên cha**, giới hạn cùng tenant. Mảng `visited` giúp chặn lặp vô hạn nếu dữ liệu có lỗi chu trình; đó không phải biện pháp thay thế xác thực dữ liệu khi ghi.

```sql
WITH RECURSIVE chain AS (
    SELECT id, parent_id, tenant_id, inherit_permissions,
           ARRAY[id] AS visited, 0 AS depth
    FROM resources
    WHERE id = $1 AND tenant_id = $2

    UNION ALL

    SELECT p.id, p.parent_id, p.tenant_id, p.inherit_permissions,
           c.visited || p.id, c.depth + 1
    FROM resources AS p
    JOIN chain AS c ON p.id = c.parent_id
    WHERE p.tenant_id = $2
      AND NOT p.id = ANY(c.visited)
      AND c.depth < 100
      -- Nếu nút hiện tại dừng kế thừa, không đọc grant của cha phía trên.
      AND c.inherit_permissions = TRUE
)
SELECT id, tenant_id, parent_id, inherit_permissions, depth
FROM chain
ORDER BY depth ASC;
```

Lưu ý hai điều độc lập:

1. **Lấy chuỗi tổ tiên** chỉ tạo dữ liệu cho bộ đánh giá quyền; không chứng minh principal có quyền với nút nào.
2. Nếu chuỗi bị thiếu do cấu trúc sai, parent khác tenant, vượt giới hạn độ sâu hoặc phát hiện chu trình, hệ thống cần **từ chối** và báo lỗi dữ liệu/chính sách. Không được coi một chuỗi bị cắt bất thường là bằng chứng đủ để cho phép.

Trong thực tế có thể dùng closure table, materialized path hoặc cơ chế phân cấp của cơ sở dữ liệu để tăng hiệu năng. Mỗi cách cần bảo toàn tenant và quyền khi đổi cha. Đường dẫn chuỗi như `/tenant-a/eng/apollo/` do client truyền lên không được dùng như nguồn có thẩm quyền để suy quyền.

## 6. Triển khai kiểm tra kế thừa quyền ở server

Ví dụ TypeScript dưới đây triển khai đúng chính sách tại mục 3: **`DENY` ưu tiên**, có `inheritPermissions=false`, và **từ chối mặc định**. Hệ thống đã xác thực principal trước khi gọi hàm; các nút và grant được server tải từ cơ sở dữ liệu, không nhận trực tiếp từ body người dùng.

```ts
type Action = "resource.read" | "resource.update";
type Effect = "ALLOW" | "DENY";

type Principal = {
  id: string;
  activeTenantId: string;
  tenantMembershipActive: boolean; // Tra từ nguồn có thẩm quyền.
};

type ResourceNode = {
  id: string;
  tenantId: string;
  parentId: string | null;
  inheritPermissions: boolean;
};

type Grant = {
  resourceId: string;
  principalId: string;
  action: Action;
  effect: Effect;
};

type AuthorizationData = {
  // Mỗi nút trong map được server tải từ kho dữ liệu đáng tin cậy.
  nodesById: ReadonlyMap<string, ResourceNode>;
  grants: readonly Grant[];
};

function canAccess(
  principal: Principal,
  action: Action,
  resourceId: string,
  data: AuthorizationData
): boolean {
  if (!principal.tenantMembershipActive) return false;

  const seen = new Set<string>();
  const lineage: ResourceNode[] = [];
  let currentId: string | null = resourceId;

  while (currentId !== null) {
    if (seen.has(currentId) || lineage.length >= 100) return false;
    seen.add(currentId);

    const node: ResourceNode | undefined = data.nodesById.get(currentId);
    if (!node || node.tenantId !== principal.activeTenantId) return false;
    lineage.push(node);

    // Grant tại nút này vẫn áp dụng; các grant phía trên không áp dụng nữa.
    if (!node.inheritPermissions) break;
    currentId = node.parentId;
  }

  const applicableIds = new Set(lineage.map(node => node.id));
  const applicableGrants = data.grants.filter(grant =>
    applicableIds.has(grant.resourceId) &&
    grant.principalId === principal.id &&
    grant.action === action
  );

  if (applicableGrants.some(grant => grant.effect === "DENY")) return false;
  return applicableGrants.some(grant => grant.effect === "ALLOW");
}
```

**Giả định của ví dụ:** `nodesById` chứa toàn bộ tổ tiên cần xét; root hợp lệ là nút có `parentId=null`. Ở trường hợp nút đánh dấu dừng kế thừa, chuỗi được kết thúc có chủ đích. Code này **chưa** triển khai chính sách ABAC, role và group; các điều kiện bổ sung phải được kiểm tra bởi bộ đánh giá quyền tổng thể trước khi hành động được thực thi. Tài nguyên được đánh dấu riêng tư hoặc có yêu cầu MFA không thể được phép chỉ vì hàm `canAccess` trả `true`.

Trong hệ thống production cần tải và xác minh toàn bộ chuỗi theo transaction/snapshot phù hợp, phát hiện chuỗi không hoàn chỉnh và xác thực tính hợp lệ cấu trúc; không để caller tự xây dựng `nodesById` hoặc `grants`. Nếu dùng RLS (*Row-Level Security*), hãy xem đó là thêm một lớp bảo vệ và vẫn định nghĩa rõ chính sách truy cập trên API; một truy vấn không trả dữ liệu không thay thế toàn bộ kiểm tra quyền nghiệp vụ.

### 6.1. Điều kiện bổ sung trước khi `ALLOW`

Một quy trình thực tế có thể mô tả như sau:

```mermaid
flowchart TD
    A["Nhận yêu cầu"] --> B["Xác thực token/session"]
    B -->|Không hợp lệ| U["401 Unauthorized"]
    B -->|Hợp lệ| C["Xác định principal và tenant được phép"]
    C --> D["Tải resource + chuỗi tổ tiên từ server"]
    D -->|Sai tenant/cấu trúc| X["DENY"]
    D --> E["Kiểm tra grant và kế thừa quyền"]
    E -->|Không có ALLOW / có DENY| X
    E --> F["Kiểm tra ABAC, loại resource và điều kiện context"]
    F -->|Không thỏa| X
    F --> G["Thực thi action trong phạm vi đã kiểm tra"]
```

Khi không tìm thấy tài nguyên, API có thể trả `404 Not Found`; khi xác thực hợp lệ nhưng thiếu quyền, có thể trả `403 Forbidden` hoặc `404` để che giấu sự tồn tại của tài nguyên, tùy chính sách công khai dữ liệu. Quyết định từ chối vẫn phải được thực thi nhất quán ở backend.

## 7. Các thay đổi cấu trúc phải kích hoạt kiểm tra lại quyền

Resource hierarchy không phải dữ liệu bất biến. Những thao tác thay đổi cây có thể làm thay đổi quyền của **toàn bộ cây con**, ngay cả khi ACL không đổi.

### 7.1. Di chuyển tài nguyên (`move`)

Giả sử `folder-private` chỉ người quản trị được đọc. Một người có quyền sửa metadata của `folder-private` cố di chuyển nó vào `folder-public`, nơi mọi nhân viên có quyền `resource.read` kế thừa. Nếu hệ thống tự cho kế thừa quyền từ cha mới, toàn bộ tệp trong thư mục riêng tư có thể bị lộ.

Trước khi `move`, server cần xác minh tối thiểu:

1. Principal có quyền thao tác chuyển tài nguyên, theo chính sách đối với **nguồn** và **đích** (ví dụ `resource.move`, `resource.attach`), không suy từ quyền `read`.
2. Nút nguồn và cha mới là các loại tương thích; không di chuyển nút vào hậu duệ của chính nó.
3. Tenant/phạm vi được duy trì đúng; không cho phép chuyển xuyên tenant trừ quy trình được thiết kế riêng.
4. Mức phân loại, ranh giới kế thừa và ACL hiệu lực của **cây con sau di chuyển** không tạo truy cập ngoài ý muốn.
5. Cập nhật quan hệ cha–con và các chỉ mục/cache liên quan **một cách nhất quán**, ghi audit trước/sau khi chuyển.

Việc kiểm tra quyền trước khi ghi và cập nhật cây nên được thực hiện trong giao dịch hoặc cơ chế bảo đảm nhất quán thích hợp để tránh *time-of-check to time-of-use* (TOCTOU). Nếu không có khả năng đánh giá hậu quả chính sách sau di chuyển một cách an toàn, **từ chối thao tác** là lựa chọn hợp lý.

### 7.2. Thay đổi quyền trên nút cha

Thêm `ALLOW` tại thư mục gốc có thể mở quyền cho hàng nghìn nút con. Thu hồi grant tại cha có thể chặn quyền kế thừa ở toàn bộ subtree; nhưng grant trực tiếp tại con có thể vẫn cho phép truy cập theo chính sách đã chọn. Cần xác định rõ ý nghĩa nghiệp vụ của thao tác **thu hồi quyền**: thu hồi một grant cha hay thu hồi mọi quyền trên cả cây con. Hai thao tác này không giống nhau.

Nếu hệ thống sử dụng cache quyết định quyền, phải có cơ chế invalidation hoặc giới hạn thời gian sống khi ACL, membership, tenant, quan hệ cha–con hay thuộc tính resource thay đổi. Cache dựa vào `resourceId` nhưng bỏ qua `principalId`, `tenantId`, `action` hoặc phiên bản chính sách rất dễ dẫn tới áp dụng nhầm quyền.

### 7.3. Xóa, khôi phục và sao chép

- **Xóa:** quyết định xóa nút cha phải xác định số phận các nút con và quyền yêu cầu; thao tác `delete` không tự động đồng nghĩa với quyền xóa toàn bộ subtree.
- **Khôi phục:** khi trả tài nguyên về vị trí cũ hoặc vị trí mới, phải xét lại ACL hiệu lực và tenant.
- **Sao chép:** không tự động sao chép ACL nhạy cảm sang tài nguyên mới nếu chính sách không cho phép; phải xác định quyền chủ sở hữu và kế thừa ở đích.

## 8. Lỗ hổng thường gặp khi phân quyền theo hierarchy

| Lỗ hổng | Ví dụ | Cách ngăn chặn |
| --- | --- | --- |
| **BOLA/IDOR** | Đổi `/documents/doc-708` thành ID tài liệu người khác | Kiểm tra quyền trên đối tượng thực, không dựa vào việc đăng nhập |
| **Path traversal theo quyền** | Caller truyền `/workspace/public/../private/secret` | Canonicalize đường dẫn an toàn và ánh xạ bằng resource ID/server-side hierarchy; không suy quyền từ chuỗi path tự khai |
| **Kế thừa qua sai loại quan hệ** | Có link đến báo cáo thì tự được đọc báo cáo | Chỉ cạnh cha–con thuộc chính sách mới tham gia suy quyền; link không cấp quyền |
| **Rò rỉ xuyên tenant** | Grant ở tenant A được xét cho file tenant B | Kiểm tra tenant của principal, resource và toàn bộ chuỗi tổ tiên |
| **Thiếu ranh giới tại nhánh nhạy cảm** | File mật kế thừa `ALLOW` từ thư mục công khai | Định nghĩa cơ chế dừng kế thừa và điều kiện ABAC/deny rõ ràng |
| **Chuyển tài nguyên để mở quyền** | Move tài liệu riêng tư vào thư mục được chia sẻ rộng | Thẩm định quyền move, cha đích và quyền hiệu lực sau move |
| **Chu trình hierarchy** | Đặt A làm cha của B khi B đã là hậu duệ của A | Ngăn chu trình ở thao tác ghi; truy vấn cũng phải giới hạn/phát hiện chu trình |
| **Cache quyền cũ** | ACL bị thu hồi nhưng kết quả `ALLOW` còn trong cache | Key cache đủ ngữ cảnh, invalidation/version và TTL phù hợp |
| **Quyền UI thay cho server** | Ẩn nút xóa nhưng API vẫn cho xóa tài nguyên con | Thực thi authorization ở API/tầng tin cậy cho mọi action |

**Nguyên tắc:** thiếu thông tin hoặc không thể chứng minh chuỗi tổ tiên hợp lệ phải dẫn tới `DENY` (*fail closed*). Không có grant phù hợp phải dẫn tới `DENY` (*deny by default*). Các mã lỗi HTTP và chi tiết audit cần được thiết kế để không làm lộ tài nguyên nhạy cảm.

## 9. Audit cho quyết định theo phân cấp

Audit chỉ ghi `principalId` và `resourceId` đôi khi không đủ để giải thích vì sao một tài liệu được cho phép đọc. Đối với chính sách kế thừa, nhật ký quyết định nên ghi hoặc tham chiếu một cách có kiểm soát:

| Trường | Ví dụ | Công dụng |
| --- | --- | --- |
| `principalId` | `usr_12` | Xác định chủ thể |
| `action` | `resource.read` | Hành động được yêu cầu |
| `resourceId`, `tenantId` | `doc-708`, `tenant-a` | Xác định tài nguyên/phạm vi |
| `decision` | `DENY` | Kết quả cuối cùng |
| `matchedRule` | `acl-deny-doc-708` | Giải thích rule quyết định (nếu có) |
| `policyVersion` | `v12` | Tái hiện phiên bản chính sách đã dùng |
| `hierarchyVersion` | `tree-341` | Xác định cấu trúc tại thời điểm đánh giá |
| `requestId`, `timestamp` | `req-981`, thời điểm xử lý | Hỗ trợ điều tra sự cố và tương quan request |

Hệ thống có thể thêm ID của grant kế thừa và nút phát sinh grant, nhưng cần cân đối giữa khả năng truy vết, dung lượng log và bảo mật. Không ghi access token, mật khẩu, secret hay nội dung nhạy cảm của tài nguyên. Đối với thao tác `move`, nên có bản ghi riêng cho **nguồn, đích, actor và các thay đổi quan hệ**.

## 10. Ma trận kiểm thử thực hành

Thiết lập hai tenant `A` và `B`. Tenant A có `workspace-public` với grant `ALLOW resource.read` cho `usr_12`, một thư mục con `private` đặt `inheritPermissions=false`, và một tài liệu `blocked.md` có `DENY resource.read` cho `usr_12`. Tenant B có `workspace-b` và `doc-b`.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| `usr_12` đọc tệp con thông thường của `workspace-public` | `ALLOW` nếu không có điều kiện hạn chế khác |
| `usr_12` đọc `blocked.md` | `DENY` vì rule `DENY` ưu tiên |
| `usr_12` đọc tệp trong `private` mà không có grant bên dưới ranh giới | `DENY` vì không kế thừa từ `workspace-public` |
| Cấp `ALLOW` trực tiếp tại `private`, rồi đọc tệp con không bị deny | `ALLOW` trong phạm vi chính sách minh họa |
| Dùng principal thuộc tenant A để đọc `doc-b` của tenant B | `DENY` nếu không có cơ chế chia sẻ xuyên tenant được cấp rõ |
| Thêm link trỏ đến `doc-b` vào tài liệu ở tenant A | Không phát sinh quyền đọc `doc-b` |
| Thử di chuyển `private` vào thư mục khác mà không có quyền `resource.move` | `DENY`, không đổi quan hệ cha–con |
| Thử chuyển một thư mục thành con của chính hậu duệ của nó | Thao tác bị từ chối; cấu trúc không tạo chu trình |
| Thu hồi `ALLOW` trên workspace rồi kiểm tra tệp con | Không còn quyền kế thừa từ grant đó sau thời điểm hiệu lực quy định |
| Client gửi path hoặc header `X-Tenant-Id` giả | Không tự làm thay đổi quyền thực tế ở server |

Với API danh sách, không chỉ kiểm tra quyền trên thư mục chứa: kết quả phải được lọc theo chính sách hiển thị từng đối tượng (và có thể theo quyền `list` trên thư mục). Các đường tải file, xem bản nháp, lịch sử phiên bản, xuất dữ liệu, tác vụ nền và API truy cập trực tiếp đều cần những phép kiểm tra tương ứng.

## 11. Bài tập tình huống: phân quyền dự án

**Bối cảnh:** Tenant `acme` có cấu trúc:

```text
acme/
└── workspace-engineering/       ALLOW usr_42: resource.read
    ├── project-portal/
    │   └── handbook.md
    ├── project-hr/               inheritPermissions=false
    │   └── salaries.xlsx
    └── release-plan.md           DENY usr_42: resource.read
```

Một quản trị viên muốn chuyển `project-hr` vào `workspace-shared`, nơi có grant đọc cho đông đảo nhân viên. Người dùng `usr_42` hiện chỉ có grant đọc tại `workspace-engineering`.

Hãy tự phân tích:

1. Với chính sách ở mục 3, `usr_42` được đọc `handbook.md`, `salaries.xlsx` và `release-plan.md` hay không? Vì sao?
2. Nếu quản trị viên xóa `inheritPermissions=false` tại `project-hr`, quyền hiệu lực của `salaries.xlsx` có thể thay đổi thế nào?
3. Trước khi chuyển `project-hr` sang `workspace-shared`, server cần kiểm tra những gì ngoài quyền sửa metadata của thư mục?
4. Nếu nhân viên tạo liên kết từ `handbook.md` sang `salaries.xlsx`, liên kết có làm phát sinh quyền đọc bảng lương không?
5. Sau khi thu hồi quyền đọc tại `workspace-engineering`, vì sao vẫn phải xem xét các grant trực tiếp ở tài nguyên con và cache quyền?

**Gợi ý lời giải:**

1. `handbook.md`: `ALLOW` từ workspace nếu không có điều kiện khác; `salaries.xlsx`: `DENY` vì ranh giới ngắt kế thừa và chưa có `ALLOW` tại nhánh HR; `release-plan.md`: `DENY` bởi grant từ chối trực tiếp.
2. Nếu không còn ranh giới, grant đọc tại workspace có thể truyền xuống `salaries.xlsx`, làm lộ dữ liệu. Chính sách ABAC về dữ liệu nhạy cảm có thể vẫn chặn; không nên phụ thuộc hoàn toàn vào một cờ cấu trúc.
3. Kiểm tra action `move`/`attach`, quyền đối với nguồn và cha đích, cùng tenant, tính hợp lệ cây, ngữ cảnh phân loại và **tập quyền hiệu lực sau di chuyển**; cập nhật nhất quán và ghi audit.
4. Không. Liên kết tham chiếu không phải grant và không thay thế kiểm tra quyền trên tài liệu đích.
5. Thu hồi một grant ở cha chưa chắc xóa các grant con; đồng thời cache có thể còn giữ quyết định cũ cho đến khi được cập nhật hoặc hết hạn.

## Ghi nhớ

**Resource hierarchy mô tả cấu trúc tài nguyên; authorization policy mới quyết định quyền được kế thừa như thế nào.** Mọi quyết định truy cập phải xét **principal, action, resource và context**, kiểm chứng tenant và chuỗi tổ tiên bằng dữ liệu đáng tin cậy ở server. Thiết kế cần làm rõ hiệu lực `ALLOW`/`DENY`, ranh giới kế thừa, thay đổi cấu trúc, quyền ở cấp đối tượng và thuộc tính ABAC. Với dữ liệu nhạy cảm, chính sách an toàn mặc định từ chối khi thiếu bằng chứng, đồng thời kiểm toán và kiểm thử những hành vi thay đổi hoặc vượt ranh giới của cây tài nguyên.
