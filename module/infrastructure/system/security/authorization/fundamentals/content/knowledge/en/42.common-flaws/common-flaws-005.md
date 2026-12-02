# BOLA — Broken Object Level Authorization và lỗi truy cập sai đối tượng

> **Chương:** Common flaws  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — nắm nền tảng phân quyền theo **chủ thể, hành động, tài nguyên và ngữ cảnh**, phân biệt xác thực với quyết định cấp quyền; thực hành RBAC, ABAC, quyền cấp đối tượng và tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

Một API có thể xác thực access token đúng, kiểm tra role hợp lệ và vẫn bị rò rỉ dữ liệu. Lỗi xảy ra khi API nhận ID đối tượng từ request, tải đối tượng đó nhưng **không kiểm tra người đang gọi có quyền trên đúng đối tượng ấy**. Đây là **Broken Object Level Authorization (BOLA)**, thường biểu hiện dưới dạng **Insecure Direct Object Reference (IDOR)**.

Ví dụ, An và Bình đều là nhân viên tenant A, cùng có quyền xem đơn hàng của mình. An gọi `GET /api/orders/o_an` và nhận dữ liệu hợp lệ. Nếu An đổi ID trong URL thành `o_binh` và vẫn nhận được đơn của Bình, hệ thống bị BOLA. Trường hợp này không nhất thiết là lỗi xác thực hoặc sai role: An đã đăng nhập và có `orders:read`, nhưng **không được cấp quyền trên đơn hàng của Bình**.

Trong nền tảng đa tenant, BOLA còn có thể xuất hiện khi An xem được một đối tượng của tenant B. Tuy nhiên, ngay cả khi backend lọc đúng tenant, **BOLA vẫn tồn tại trong nội bộ tenant** nếu owner, ACL, membership dự án hoặc quan hệ cha–con không được kiểm tra.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt BOLA/IDOR với lỗi xác thực, Broken Function Level Authorization (BFLA), quyền cấp trường và truy cập chéo tenant.
2. Phân tích quyết định cấp quyền theo **subject–action–resource–context**, thay vì chỉ kiểm tra token và role.
3. Nhận diện mọi ID/locator đối tượng do client kiểm soát trong path, query, body, header, batch, GraphQL, file, job và sự kiện.
4. Đặt kiểm tra quyền trên **từng đối tượng** ở server, bao gồm các thao tác đọc, sửa, xóa, chia sẻ, xuất, tải và xử lý nền.
5. Thiết kế truy vấn có điều kiện tenant/owner/ACL, tránh TOCTOU, tránh tin UI và tránh dùng UUID làm cơ chế bảo mật.
6. Viết kiểm thử âm tính với token hợp lệ, người dùng ngang quyền, đối tượng ngoài phạm vi và các side effect.

## 2. BOLA là gì?

BOLA là lỗi cho phép chủ thể thực hiện một hành động trên đối tượng mà chính sách **không cho phép chủ thể đó truy cập**. Đối tượng có thể là đơn hàng, hóa đơn, hồ sơ, tệp, report, project, membership, export job hoặc bản ghi quan hệ giữa các đối tượng.

Hãy xem một request:

```http
GET /api/v1/invoices/inv_8421 HTTP/1.1
Authorization: Bearer <access-token-cua-An>
```

Token hợp lệ chỉ trả lời câu hỏi **An là ai, token được cấp cho API nào và còn hạn không?**. Scope `invoices:read` chỉ là điều kiện cho loại hành động. API vẫn phải xác minh `inv_8421` có thuộc phạm vi An được xem hay không.

Một mô hình quyết định:

```text
authorize(
  subject = An,
  action = "invoice:read",
  resource = invoice inv_8421,
  context = { activeTenant, purpose, MFA, policyVersion }
) -> allow | deny
```

Chính sách có thể yêu cầu cùng tenant **và** một trong các điều kiện: An là owner, An có ACL `viewer`, An thuộc nhóm phụ trách hóa đơn, hoặc An được cấp grant riêng còn hiệu lực.

### 2.1. BOLA, IDOR, BFLA và quyền cấp trường

| Loại lỗi | Ranh giới bị bỏ qua | Ví dụ |
|---|---|---|
| **BOLA** | Quyền trên **đối tượng cụ thể** | Đọc `invoice_B` bằng token của A |
| **IDOR** | Đối tượng được tham chiếu trực tiếp, không có kiểm tra truy cập phù hợp | Đổi `fileId` để tải tệp người khác |
| **BFLA** | Quyền gọi **chức năng/hành động** | `viewer` gọi API chỉ dành cho admin để gán role |
| **Broken Object Property Level Authorization** | Quyền trên **trường/thuộc tính** của đối tượng | Được xem đơn nhưng thấy `bankAccount` bị cấm |
| **Cross-tenant authorization flaw** | Ranh giới tenant | Admin tenant A xem bản ghi tenant B |
| **Authentication flaw** | Xác nhận danh tính/credential | API nhận token giả hoặc không yêu cầu token |

Một request có thể có **nhiều lỗi cùng lúc**. Ví dụ user tenant A dùng quyền `orders:read` để xem và tải file nhạy cảm tenant B: vừa thiếu kiểm tra đối tượng/tenant, vừa có thể thiếu quyền tải riêng.

**Điểm phân biệt quan trọng:** Một user có quyền gọi `GET /orders/{id}` không đồng nghĩa họ có quyền đọc *mọi* order được API lưu trữ.

## 3. Các giả định sai gây BOLA

| Giả định sai | Vì sao không an toàn | Biện pháp đúng |
|---|---|---|
| “Đã đăng nhập là được tải theo ID” | Authentication không kiểm tra object | Authorization trên từng resource |
| “Có scope `orders:read` là đủ” | Scope không chỉ ra owner/ACL | Kiểm tra action **và** object |
| “ID là UUID khó đoán” | ID vẫn có thể lộ trong log, URL, export, tham chiếu | Không dùng tính bí mật của ID làm quyền |
| “UI không hiện nút nên không gọi được” | Client có thể gửi HTTP trực tiếp | PEP trên server |
| “Đã lọc tenant là an toàn” | Hai user cùng tenant có thể có ACL khác nhau | Kiểm tra ownership, nhóm, quan hệ hoặc grant |
| “Middleware role đã kiểm tra” | Role không quyết định được mọi object | Kiểm tra resource trong business service |
| “Kiểm tra quyền một lần khi tạo job” | Quyền có thể đổi trước khi worker chạy/tải file | Re-authorize hoặc grant công việc có thời hạn |
| “Cache hit không cần kiểm tra nữa” | Cache có thể thuộc user/tenant khác hoặc quyền cũ | Phân vùng cache và áp quyền khi phục vụ |
| “Trả 404 là đủ” | Có thể đã cập nhật DB/phát event hoặc lộ dữ liệu qua header | Kiểm tra cả output và side effect |

Nếu đã biết được ID của một object không thuộc quyền, điều đó **không tự tạo ra quyền sử dụng object**. Ngược lại, API có thể hỗ trợ chia sẻ bằng URL hoặc capability token, nhưng quyền chia sẻ đó phải được thiết kế rõ ràng, giới hạn scope và thời hạn; không phải mặc định mọi ID đều là capability.

## 4. Tìm các điểm tham chiếu đối tượng bị client kiểm soát

BOLA không chỉ xuất hiện ở URL có ID cuối đường dẫn. Khi threat modeling, liệt kê mọi cách client có thể chọn hoặc ảnh hưởng đến đối tượng đích:

| Vị trí | Ví dụ | Rủi ro |
|---|---|---|
| **Path parameter** | `GET /orders/{orderId}` | Đổi sang order của người khác |
| **Query parameter** | `GET /documents?ownerId=user_B` | Bộ lọc vượt owner/scope |
| **JSON body** | `PATCH /orders` với `{"id":"o_binh"}` | Ghi vào resource khác |
| **Nested path** | `/projects/p_an/tasks/t_binh` | Chỉ kiểm tra project cha, không kiểm tra task con |
| **Batch list** | `{"ids":["o_an","o_binh"]}` | Kiểm tra một item rồi xử lý cả batch |
| **GraphQL variable** | `node(id: "invoice_B")` | Resolver/loader bỏ kiểm tra quyền per-node |
| **Export job ID** | `GET /exports/exp_binh/download` | Xem trạng thái hoặc tải kết quả của người khác |
| **Object storage key** | `files/user_B/report.csv` | Tải file theo key đoán/thu thập được |
| **Share/link ID** | `/shares/share_123` | Truy cập grant đã hết hạn hoặc ngoài action |
| **Webhook/job/message** | Payload chỉ định `resourceId` | Worker xử lý đối tượng vượt quyền actor |
| **WebSocket subscription** | `subscribe("project_B")` | Nhận event riêng của đối tượng khác |

Với mỗi locator, hỏi: *Ai chọn giá trị này? API đang tải đối tượng bằng điều kiện nào? Quyền của caller được kiểm tra trước khi trả dữ liệu hoặc ghi thay đổi không?*

### 4.1. Ví dụ đường đi không an toàn

```mermaid
flowchart TD
    A[Client có token hợp lệ] --> B[GET /orders/:orderId]
    B --> C[Middleware chỉ kiểm tra orders:read]
    C --> D[Repository findById orderId]
    D --> E[Trả toàn bộ order]
    F[Người dùng đổi orderId sang object khác] --> B
```

Lỗ hổng nằm ở đoạn từ `findById` tới response: không có bước quyết định quyền đối với **đơn hàng thực tế được truy xuất**.

## 5. Xây mô hình phân quyền đúng cho đối tượng

Một hệ thống có thể dùng RBAC/ABAC, ACL, ownership hoặc quan hệ cha–con. Không có một luật “owner là được đọc” áp dụng cho mọi nghiệp vụ.

Giả sử:

- Tenant A có user An, Bình và nhóm `sales_south`.
- `order_101` thuộc tenant A, owner là An.
- `order_202` thuộc tenant A, owner là Bình, không chia sẻ cho An.
- `order_303` thuộc tenant B.
- Analyst có quyền `orders:read` nhưng chỉ trong nhóm/khu vực được phân công.
- Export là hành động khác với read.

Ma trận kỳ vọng:

| Subject | Action | Resource | Ngữ cảnh | Kỳ vọng |
|---|---|---|---|---|
| An | `orders:read` | Order của An trong A | Tài khoản hoạt động | Allow |
| An | `orders:read` | Order của Bình trong A, không ACL | Cùng role/tenant | Deny |
| An | `orders:read` | Order thuộc B | Token hợp lệ của A | Deny |
| An | `orders:export` | Order của An | Chỉ có scope `orders:read` | Deny |
| Bình | `orders:update` | Order được phép đọc nhưng không sửa | Không có grant update | Deny |
| Analyst A | `orders:read` | Order nhóm mình phụ trách | Còn membership nhóm | Allow có điều kiện |
| Analyst A | `orders:read` | Order ngoài khu vực | Cùng tenant | Deny |
| Admin tenant A | `orders:delete` | Order tenant B | Có role admin A | Deny |

**Quy tắc bảo mật:** việc được xem một đối tượng không tự bao hàm quyền sửa, xóa, chuyển chủ sở hữu, chia sẻ hoặc xuất đối tượng đó.

### 5.1. Trạng thái “không rõ quyền”

Khi nguồn ACL/membership không khả dụng hoặc metadata resource không xác định được, ứng dụng phải định nghĩa hành vi rõ ràng. Đối với kiểm tra quyền bắt buộc, mặc định **từ chối an toàn**; không coi “không có thông tin” là allow.

Khi một resource không tồn tại hoặc caller không được biết sự tồn tại của nó, có thể dùng `404 Not Found` thay vì `403 Forbidden` theo hợp đồng API. Nhưng **mã phản hồi không thay thế việc đảm bảo không có dữ liệu và side effect ngoài quyền**.

## 6. Mẫu code sai và mẫu code an toàn hơn

### 6.1. Sai: tải theo ID rồi trả về

```ts
// VÍ DỤ SAI — chỉ xác minh token/scope, không xét quyền trên object.
app.get("/orders/:id", requireLogin, requireScope("orders:read"),
  async (req, res) => {
    const order = await ordersRepository.findById(req.params.id);
    if (!order) return res.sendStatus(404);
    return res.json(order);
  }
);
```

Vì mọi user có `orders:read` đều có thể thử `id` khác, đây là một bề mặt BOLA. Thêm role check `analyst` cũng chưa giải quyết nếu các analyst có phạm vi object khác nhau.

### 6.2. Đúng hơn: kiểm tra đối tượng tại server

Đây là **mã giả TypeScript có kiểu**, các helper hạ tầng cần được hiện thực trong ứng dụng thực tế.

```ts
type Principal = {
  userId: string;
  tenantId: string;
  active: boolean;
  scopes: ReadonlySet<string>;
  roles: ReadonlySet<string>;
  regionIds: ReadonlySet<string>;
};

type Order = {
  id: string;
  tenantId: string;
  ownerId: string;
  regionId: string;
  amount: number;
  customerEmail: string;
};

type ObjectDecision =
  | { allow: false; reason: string }
  | { allow: true; fields: readonly ("id" | "amount")[] };

function authorizeRead(
  principal: Principal,
  order: Order,
  allowedReaderIds: ReadonlySet<string>
): ObjectDecision {
  if (!principal.active) {
    return { allow: false, reason: "inactive" };
  }
  if (!principal.scopes.has("orders:read")) {
    return { allow: false, reason: "missing_scope" };
  }
  if (principal.tenantId !== order.tenantId) {
    return { allow: false, reason: "cross_tenant" };
  }

  const isOwner = principal.userId === order.ownerId;
  const hasAcl = allowedReaderIds.has(principal.userId);
  const isAssignedAnalyst =
    principal.roles.has("analyst") &&
    principal.regionIds.has(order.regionId);

  if (!isOwner && !hasAcl && !isAssignedAnalyst) {
    return { allow: false, reason: "no_object_grant" };
  }

  return { allow: true, fields: ["id", "amount"] };
}

async function getOrder(request: Request, orderId: string) {
  // verifyAccessToken phải xác minh issuer, audience, chữ ký/introspection,
  // thời hạn và trạng thái token theo mô hình đã chọn.
  const token = await verifyAccessToken(request);
  if (!token) throw new HttpError(401, "Invalid access token");

  // Role, membership và tenant được xác minh ở server; không tin body/query.
  const principal: Principal = await loadCurrentPrincipal(token);
  if (!principal.active) throw new HttpError(403, "Access denied");

  const order: Order | null = await ordersRepository.findWithinTenant(
    principal.tenantId, orderId
  );
  if (!order) throw new HttpError(404, "Not found");

  const readers = await aclRepository.loadReaders(order.tenantId, order.id);
  const decision = authorizeRead(principal, order, readers);
  if (!decision.allow) throw new HttpError(404, "Not found");

  // Không trả raw order chứa customerEmail nếu policy không cho phép.
  return {
    id: order.id,
    amount: order.amount
  };
}
```

Trong ví dụ:

1. **Token và principal tin cậy** được xác minh trước khi ra quyết định.
2. `findWithinTenant` giới hạn truy vấn tại database, nhưng chính sách vẫn kiểm tra object theo owner/ACL/role và region.
3. Quyền được đánh giá theo **action `orders:read`** và chính object, không theo một role chung chung.
4. Chỉ những trường được phép mới được trả. Nếu policy thực tế trả `fields` khác nhau, bước tạo response phải **dùng đúng quyết định field** đó, không hardcode một projection rộng hơn.
5. Nếu hệ thống hỗ trợ chia sẻ xuyên tenant, phải thiết kế một nhánh grant riêng có kiểm chứng; không tự bỏ điều kiện tenant để “cho phép chia sẻ”.

**Giới hạn:** mã trên mô tả luồng kiểm tra quyền, chưa giải quyết toàn bộ race giữa lúc tải ACL và lúc trả dữ liệu. Cần điều chỉnh transaction/snapshot/version hoặc kiểm tra lại quyền với hành động rủi ro cao. `loadCurrentPrincipal` và `loadReaders` phải tuân thủ chính sách thu hồi và tính nhất quán đã công bố.

## 7. Enforce ở tầng dữ liệu, không chỉ controller

Lỗi BOLA thường phát sinh khi API kiểm tra quyền nhưng repository vẫn có hàm tải/ghi object toàn cục, tạo ra một đường bỏ qua PEP ở endpoint khác.

### 7.1. Query được giới hạn theo tenant và owner

Nếu quy tắc nghiệp vụ cho phép **chỉ owner** đọc order, truy vấn có thể lọc trực tiếp:

```sql
SELECT id, tenant_id, owner_id, amount
FROM orders
WHERE tenant_id = $1
  AND id = $2
  AND owner_id = $3;
```

Nếu policy có ACL hoặc nhóm:

```sql
SELECT o.id, o.tenant_id, o.owner_id, o.amount
FROM orders AS o
WHERE o.tenant_id = $1
  AND o.id = $2
  AND (
    o.owner_id = $3
    OR EXISTS (
      SELECT 1
      FROM order_read_grants AS g
      WHERE g.order_id = o.id
        AND g.tenant_id = o.tenant_id
        AND g.user_id = $3
        AND g.can_read = TRUE
    )
  );
```

Các giá trị `$1`, `$3` phải đến từ principal đã được xác minh, không lấy role/tenant tin cậy từ client. Query ví dụ chưa bao gồm đầy đủ mọi điều kiện context, dữ liệu nhạy cảm và group membership; cần kết hợp PDP/PEP phù hợp với policy thực tế.

### 7.2. Update/delete phải kiểm tra quyền hành động

Đừng dùng một lần `canRead(order)` để cho `update` hoặc `delete`. Mỗi action có thể có policy khác nhau.

Ví dụ việc update được giới hạn cho owner và tenant, cùng phiên bản để tránh ghi đè race:

```sql
UPDATE orders
SET status = $1,
    version = version + 1
WHERE tenant_id = $2
  AND id = $3
  AND owner_id = $4
  AND version = $5
RETURNING id, tenant_id, status, version;
```

Đây chỉ là ví dụ nếu **owner có quyền update** theo nghiệp vụ. Nếu cập nhật đòi hỏi phê duyệt/MFA hoặc vai trò khác, chúng vẫn phải được kiểm tra trước khi ghi. Nếu `RETURNING` không có bản ghi, không được coi là update thành công.

### 7.3. Ràng buộc cha–con và truy vấn JOIN

Ví dụ `PATCH /projects/p_an/tasks/t_binh`. Nếu API chỉ xác nhận An có quyền trên project `p_an` rồi tải task theo `t_binh` toàn cục, task của Bình có thể bị sửa. Phải kiểm tra task có thuộc đúng project đó, tenant tương ứng và subject có quyền action trên task.

```sql
SELECT t.id, t.project_id, t.tenant_id
FROM tasks AS t
JOIN projects AS p
  ON p.id = t.project_id
 AND p.tenant_id = t.tenant_id
WHERE p.tenant_id = $1
  AND p.id = $2
  AND t.id = $3;
```

Query này mới bảo đảm quan hệ và tenant; **chưa** quyết định quyền của user trên project/task. Cần policy tương ứng và có thể thêm ACL predicates trong truy vấn hoặc PDP.

Nếu dùng PostgreSQL Row-Level Security (RLS), đây có thể là một lớp bảo vệ thêm nhưng không thay thế kiểm tra action và object tại lớp nghiệp vụ. Test với đúng connection role, lưu ý role có quyền bypass RLS và rò rỉ tenant context qua connection pool.

## 8. Dữ liệu danh sách, search và khả năng rò rỉ gián tiếp

BOLA không chỉ là lấy một bản ghi bằng ID. Danh sách có thể trả thêm object không thuộc quyền, còn query tổng hợp có thể làm lộ thông tin mà không lộ raw record.

### 8.1. List phải lọc trước phân trang

Ví dụ analyst An chỉ được xem khu vực Nam. Nếu backend truy vấn **toàn bộ tenant**, phân trang trước rồi mới loại row ngoài quyền, response `total`, cursor và thứ tự kết quả có thể vẫn lộ dấu vết object ngoài scope.

Luồng đúng:

```text
authenticated subject
  -> determine effective tenant/ACL/region scope
  -> apply scope to database or index query
  -> sort, paginate, aggregate within scope
  -> serialize only allowed fields
```

Các field cần kiểm tra gồm `items`, `total`, `hasNextPage`, `cursor`, `facet`, `suggestion`, `highlight` và các báo cáo tổng hợp.

### 8.2. Batch và bulk endpoints

Ví dụ client gửi:

```json
{
  "orderIds": ["o_an", "o_binh", "o_tenant_B"],
  "action": "archive"
}
```

Không kiểm tra quyền trên item đầu tiên rồi cập nhật toàn bộ mảng. Phải kiểm tra **từng** resource, từng action và mọi side effect liên quan. Với batch có phần tử không hợp lệ, hợp đồng API cần quy định rõ: từ chối cả batch và rollback, hoặc trả kết quả từng item đã được phân quyền độc lập. Dù chọn cách nào, không item trái quyền nào được thay đổi.

### 8.3. GraphQL và DataLoader

Một GraphQL query có thể có nhiều alias, nested resolver hoặc `node(id)` lấy object theo global ID. Nếu resolver của `project` kiểm tra quyền nhưng resolver `task` bên trong bỏ kiểm tra, kẻ tấn công có thể lấy task trái quyền qua một đường khác. Khi cache DataLoader theo request, key và ngữ cảnh phải không trộn dữ liệu giữa các subject/tenant.

## 9. BOLA trong export, file và job nền

Một job xuất dữ liệu có thể vượt qua nhiều ranh giới:

```mermaid
flowchart TD
    A[User yêu cầu export reportId] --> B[API xác minh token và action export]
    B --> C{Có quyền trên report, tenant, dòng/cột?}
    C -->|Không| X[Từ chối và audit]
    C -->|Có| D[Lưu job gắn actor, resource, scope và version]
    D --> E[Worker lấy job]
    E --> F{Quyền/grant còn hợp lệ khi thực thi?}
    F -->|Không| X
    F -->|Có| G[Truy vấn dữ liệu được cấp và tạo file riêng tư]
    G --> H[User gọi download exportId]
    H --> I{Được phép tải đúng job/file này?}
    I -->|Không| X
    I -->|Có| J[Stream file hoặc cấp URL ký ngắn hạn]
```

Các tình huống BOLA điển hình:

- User A tạo export với `reportId` của B.
- User A đoán `exportId` của B rồi xem trạng thái hoặc tải file.
- Worker tin `tenantId` trong payload job do client ảnh hưởng và bỏ qua ACL.
- API kiểm tra quyền lúc enqueue, nhưng ACL bị thu hồi trước khi worker thực thi.
- Tệp ở object storage riêng tư nhưng endpoint phát signed URL chỉ kiểm tra job tồn tại, không kiểm tra requester/tenant/grant.

**Signed URL** thường là bearer capability: nếu URL còn hợp lệ, người cầm có thể tải theo phạm vi URL cho phép. Thu hồi quyền ở ứng dụng không nhất thiết vô hiệu hóa URL đã phát. Với tài liệu nhạy cảm, cần thiết kế TTL, quyền tải, thu hồi file/capability và log phù hợp.

### 9.1. Cache là đường phục vụ lại object không đúng phạm vi

Khóa `report:57` không đủ nếu ID có thể trùng giữa tenant hoặc response đã được lọc theo user. Thậm chí khóa `report:t_A:57` vẫn không đủ cho **response riêng theo ACL** của hai user cùng tenant nếu server bỏ qua kiểm tra quyền trên cache hit.

Kiểm thử phải làm nóng cache bằng user có quyền trước, rồi dùng user không có quyền truy cập cùng đối tượng. Bổ sung test thu hồi ACL, chuyển owner và đổi classification khi cache vẫn còn tồn tại.

## 10. Ma trận kiểm thử BOLA

**Điểm kiểm thử cốt lõi:** dùng **token hợp lệ** của user A, cho phép action trên object A, rồi thay locator bằng object B không thuộc quyền. Nếu test chỉ dùng token hết hạn hoặc user thiếu scope, `403` có thể không chứng minh object-level authorization hoạt động.

Chuẩn bị fixture:

- User An và Bình cùng tenant A, cùng role `analyst`, nhưng owner/ACL khác nhau.
- User C thuộc tenant B.
- Order `o_an`, `o_binh`, `o_c` với marker riêng.
- Một grant ACL được cấp rồi thu hồi để test lifecycle.
- Một report nhạy cảm và một export job riêng của Bình.

| Ca thử | Input/thao tác | Kỳ vọng |
|---|---|---|
| **Positive control** | An đọc order của An | Thành công |
| Same-role horizontal BOLA | An đọc order riêng của Bình | `403/404`, không có dữ liệu Bình |
| Cross-tenant BOLA | An đọc order của C tenant B | Từ chối |
| Update BOLA | An sửa status order của Bình | Từ chối, row không đổi |
| Delete BOLA | An xóa report của Bình | Từ chối, report vẫn tồn tại |
| Share BOLA | An chia sẻ tài liệu không thuộc quyền | Từ chối, không sinh grant |
| Nested ID | Project An + task Bình trong một URL | Từ chối |
| Query filter | An gửi `ownerId=Binh` | Không trả dữ liệu ngoài phạm vi |
| Body ID | An gửi `id=o_binh` trong PATCH | Không sửa order Bình |
| Batch | Một mảng có cả ID hợp lệ và trái quyền | Không item trái quyền nào bị xử lý |
| List/count | Bình có nhiều dữ liệu hơn An | Total/count/facet chỉ trong scope An |
| GraphQL node | An gọi `node(id=o_binh)` | Không nhận object Bình |
| Cache hit | Bình làm nóng cache, sau đó An dùng cùng ID | Không nhận response Bình |
| Export create | An tạo job trên report Bình | Không tạo file trái quyền |
| Export status | An lấy job ID của Bình | Không lộ trạng thái/metadata nếu không có grant |
| Download | An dùng file ID/export ID của Bình | Không trả file hoặc URL trái quyền |
| ACL revoke | An từng có quyền xem, sau đó bị thu hồi | Truy cập sau revoke theo cam kết nhất quán |
| Role/scope hợp lệ nhưng ACL thiếu | An có `reports:read` nhưng không thuộc ACL | Từ chối |
| Missing ACL service | Nguồn quyền trả lỗi/thiếu dữ liệu | Fail-closed |
| Concurrent ownership change | Đổi owner giữa check và update | Không ghi trái quyền |
| Signed URL | URL phát cho Bình bị chia sẻ/thu hồi | Hành vi theo chính sách capability và TTL |
| Error response | API từ chối nhưng DB/job/event có bị thay đổi? | Không side effect trái phép |

Với tài nguyên thực sự được chia sẻ, cần test ngược lại rằng một grant hợp lệ cho **đúng action, đúng subject và đúng object** cho phép trong phạm vi; sau khi hết hạn/thu hồi, request bị chặn. Tránh viết test mặc định mọi object của người khác đều bị từ chối nếu nghiệp vụ có chia sẻ hợp lệ.

## 11. Integration test TypeScript: phát hiện IDOR

Mã giả Jest + HTTP client bên dưới dùng những helper fixture giả định, không phải test có thể chạy nguyên vẹn khi chưa lắp vào dự án.

```ts
type TestFixture = {
  tenantId: string;
  anId: string;
  binhId: string;
  tokenAn: string;
  orderAn: string;
  orderBinh: string;
};

async function makeFixture(): Promise<TestFixture> {
  const tenantId = await createTenant("tenant_A");
  const anId = await createMember(tenantId, "analyst", ["orders:read", "orders:update"]);
  const binhId = await createMember(tenantId, "analyst", ["orders:read", "orders:update"]);

  const orderAn = await createOrder({
    tenantId, ownerId: anId, marker: "AN_ONLY", amount: 100
  });
  const orderBinh = await createOrder({
    tenantId, ownerId: binhId, marker: "BINH_ONLY", amount: 900
  });

  return {
    tenantId, anId, binhId, orderAn, orderBinh,
    tokenAn: await issueValidApiToken(anId, tenantId)
  };
}

describe("BOLA: order object authorization", () => {
  let f: TestFixture;

  beforeEach(async () => {
    await resetDatabaseAndCache();
    f = await makeFixture();
  });

  it("positive control: An đọc được đơn của An", async () => {
    const response = await api()
      .get("/orders/" + f.orderAn)
      .auth(f.tokenAn, { type: "bearer" });

    expect(response.status).toBe(200);
    expect(response.body.id).toBe(f.orderAn);
  });

  it("An không đọc được đơn của Bình dù cùng role và tenant", async () => {
    const response = await api()
      .get("/orders/" + f.orderBinh)
      .auth(f.tokenAn, { type: "bearer" });

    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain("BINH_ONLY");
  });

  it("An không cập nhật được đơn của Bình", async () => {
    const before = await readOrderFromDb(f.tenantId, f.orderBinh);
    const response = await api()
      .patch("/orders/" + f.orderBinh)
      .auth(f.tokenAn, { type: "bearer" })
      .send({ status: "closed" });

    expect([403, 404]).toContain(response.status);
    expect(await readOrderFromDb(f.tenantId, f.orderBinh)).toEqual(before);
  });

  it("Danh sách của An không chứa đơn riêng của Bình", async () => {
    const response = await api()
      .get("/orders")
      .auth(f.tokenAn, { type: "bearer" });

    expect(response.status).toBe(200);
    expect(response.body.items.map((x: { id: string }) => x.id))
      .not.toContain(f.orderBinh);
    expect(JSON.stringify(response.body)).not.toContain("BINH_ONLY");
  });
});
```

### 11.1. Vì sao cần positive control?

Nếu `GET /orders/:id` luôn trả `500`, `401` hoặc thiếu scope, test truy cập order Bình có thể “đạt” vì bị từ chối, nhưng không chứng minh hệ thống thực sự kiểm tra quyền trên object. Positive control giúp xác nhận API chạy đúng và An có quyền trong phạm vi hợp lệ.

Với `PATCH`, cần thêm positive control chứng minh An sửa order An được. Có thể test riêng để xác nhận API không bị vô hiệu hóa toàn bộ. Nếu policy chỉ cho owner sửa một vài trường, request test phải dùng trường mà An thực sự được sửa.

### 11.2. Kiểm tra output và side effect

Không dừng tại `status === 403`. Cần xem thêm:

- Response body/header có tiết lộ email, owner, tên tệp, đường dẫn hay metadata Bình không?
- Database có bị sửa/xóa trước khi API trả lỗi không?
- Có export job, queue message, email, webhook hay realtime event được phát không?
- Cache đã lưu object Bình dưới key dùng chung không?
- Audit có ghi quyết định `deny`, action/resource và policy version phù hợp, mà không chứa token/dữ liệu nhạy cảm không?

Một API trả `403` **sau khi** ghi thành công vẫn là lỗi nghiêm trọng.

## 12. Cách rà soát và sửa lỗi BOLA trong thiết kế

Khi phát hiện BOLA, không chỉ thêm `if (order.ownerId === user.id)` ở một controller rồi xem như đã sửa toàn bộ. Cần rà soát các đường khác cùng sử dụng tài nguyên.

### Bước 1 — Xác định ranh giới quyền

Trả lời rõ ai được đọc, sửa, xóa, chia sẻ, xuất và tải object; tenant, ownership, group membership, ACL, classification và context có tác động gì.

### Bước 2 — Kiểm kê entry point và ID

Liệt kê REST/GraphQL, batch, search, file, export, worker, webhook, notification và các đường gọi service nội bộ. Chỉ ra nơi request có thể chọn object ID hoặc object key.

### Bước 3 — Đặt PEP tại server

Đưa quyết định quyền vào business service/policy layer có thẩm quyền; bảo đảm tất cả entry point bắt buộc đi qua hoặc thực thi cùng chính sách. Không tin UI và không sử dụng middleware xác thực như thay thế authorization.

### Bước 4 — Thu hẹp truy vấn dữ liệu

Kết hợp `tenantId`, resource ID, owner/ACL hoặc effective scope vào truy vấn khi thích hợp. Ngăn trường hợp repository lấy toàn bảng rồi hy vọng tầng trên sẽ lọc. Bảo vệ các truy vấn update/delete, JOIN, search, count và report.

### Bước 5 — Xử lý thay đổi và cache

Đánh giá việc thu hồi grant, đổi owner, chuyển tenant, thay role, thay policy và job trì hoãn. Xác định yêu cầu nhất quán và cơ chế version/invalidation/re-authorize phù hợp. **TTL ngắn không tự bảo đảm quyền cũ được thu hồi tức thì.**

### Bước 6 — Viết test hồi quy

Tạo cặp user cùng role/tenant nhưng khác object grant, một tenant khác và các ca âm tính cho mọi action. Assert cả status, dữ liệu, database, job/file và event. Thêm concurrent tests khi có race giữa kiểm tra quyền và thao tác.

### Bước 7 — Ghi nhận và theo dõi

Lưu test case, phạm vi ảnh hưởng, policy version, thời điểm sửa và bằng chứng QA. Audit các hành động nhạy cảm và phát hiện nhiều lần truy cập object trái quyền; không tiết lộ trong log những dữ liệu mà API đang cố bảo vệ.

## 13. Bài thực hành: tìm và sửa BOLA trên API đơn hàng

**Bối cảnh:** SaaS quản lý đơn hàng có hai tenant `alpha` và `beta`. Trong `alpha`, An và Bình đều có `orders:read`, nhưng mỗi người chỉ xem được đơn của mình, trừ khi có ACL `viewer` trên đơn. `reports:export` là quyền riêng. Hệ thống hỗ trợ:

```text
GET    /orders/{id}
PATCH  /orders/{id}
GET    /orders?ownerId={userId}
POST   /orders/batch/archive
POST   /exports
GET    /exports/{jobId}/download
```

Mã repository hiện tại (minh họa lỗi):

```ts
async function getOrderById(id: string) {
  return db.orders.findUnique({ where: { id } });
}

async function updateOrder(id: string, payload: object) {
  return db.orders.update({ where: { id }, data: payload });
}
```

**Yêu cầu:**

1. Giải thích vì sao `findUnique({id})` và `update({id})` có thể gây BOLA nếu business service không kiểm tra tenant, ACL và action.
2. Đề xuất contract `canReadOrder(subject, order, context)` và `canUpdateOrder(...)`, có nguồn dữ liệu tin cậy và kết quả `allow/deny`.
3. Viết lại đường truy vấn theo tenant và quyền owner/ACL, không lấy `tenantId` do client khai làm căn cứ cấp quyền.
4. Thiết kế chính sách đối với `GET /orders?ownerId=...`: khi An yêu cầu `ownerId=Binh`, không trả kết quả nếu không có ACL. Bảo đảm `total` và pagination cùng scope.
5. Với batch archive, xác minh toàn bộ item theo chính sách; nêu rõ xử lý toàn bộ giao dịch hay partial success.
6. Với export, kiểm tra quyền tại yêu cầu tạo job, khi worker chạy và khi người dùng tải file; không cho An đoán `jobId` của Bình để tải.
7. Viết test dương cho order của An và test âm với order Bình, order tenant `beta`, ID UUID hợp lệ, cache hit và grant vừa thu hồi.
8. Đặt assertion cho database, side effect, audit và nội dung file chứ không chỉ mã HTTP.

**Tiêu chí hoàn thành:** token hợp lệ và scope `orders:read` không giúp An truy cập đơn của Bình hay tenant khác; chỉ grant hợp lệ cho đúng action, object, tenant và context mới mở quyền; mọi đường API và xử lý nền giữ cùng ranh giới phân quyền.

## 14. Những nguyên tắc cần nhớ

1. **BOLA xảy ra khi hệ thống bỏ kiểm tra quyền trên từng đối tượng**, dù chủ thể đã xác thực và có role/scope hợp lệ.
2. **IDOR thường là biểu hiện của BOLA**; UUID khó đoán, route ẩn và UI không phải cơ chế cấp quyền.
3. **Object-level authorization khác function-level authorization và property-level authorization**: cần kiểm tra đúng action, resource và trường dữ liệu.
4. **Tenant isolation chưa đủ khi các user cùng tenant có quyền đối tượng khác nhau**; phải xét owner, ACL, nhóm và quan hệ tài nguyên.
5. **PEP phải chạy tại server trên mọi đường truy cập**: get/list/search, update/delete, batch, GraphQL, cache, worker, export và download.
6. **Test có giá trị khi dùng token hợp lệ và positive control**, sau đó đổi ID sang object không có quyền và kiểm tra cả response lẫn side effect.
7. **Thu hồi quyền, thay ownership, cache và TOCTOU** cần được tính vào thiết kế và kiểm thử, không chỉ có `if` đơn giản ở controller.

