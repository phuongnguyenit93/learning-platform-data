# Injection không bypass authorization

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **injection prevention** và **authorization**: tham số hóa giúp dữ liệu không bị diễn giải như câu lệnh; kiểm quyền quyết định người gọi được đọc/sửa/xóa **tài nguyên nào**.
- Giải thích vì sao **một câu SQL sử dụng prepared statement vẫn có thể làm lộ dữ liệu** nếu bỏ điều kiện tenant/owner hoặc truy cập object mà người gọi không được phép.
- Nhận biết các lỗi **BOLA/IDOR**, **broken function-level authorization**, field-level access control, mass assignment và cross-tenant data exposure tại database layer.
- Thiết kế **authorization invariant** theo principal, tenant, resource và action; gắn điều kiện quyền vào repository query mà không lấy `tenantId` hay `ownerId` từ request làm authority.
- Hiểu injection có thể phá một điều kiện quyền khi SQL/NoSQL query được tạo không an toàn, nhưng **ngăn injection không tự tạo ra điều kiện quyền còn thiếu**.
- Kết hợp parameter binding, explicit SQL identifiers, row/column scoping, database grants, row-level security (RLS), transaction và audit phù hợp.
- Review các ví dụ Node.js, Python, ORM, GraphQL, MongoDB; phát hiện bẫy về `findUnique`, `UPDATE`/`DELETE`, nested relation, query builder, stored procedure và cache.
- Viết test matrix về cùng tenant/khác tenant, cùng role/khác role, read/write/delete, pagination, export, search, bulk operations và lỗi quyền.

Bài thuộc chương **Database layer** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải như câu lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Ở đây, **database query là sink** và **phân quyền dữ liệu là bất biến nghiệp vụ** cần bảo vệ ngay cả khi truy vấn không có injection. Không có ghi chú bổ sung từ `SPECIAL_NOTE`.

## 1. Hiểu đúng tên bài: hai ranh giới không được nhầm

**“Injection không bypass authorization”** là mục tiêu thiết kế: dữ liệu không tin cậy không được làm thay đổi logic truy vấn để vượt rào phân quyền. Tuy nhiên, câu này **không có nghĩa** một ứng dụng đã chặn SQL injection thì mặc nhiên có authorization đúng, hoặc rằng injection không bao giờ có thể vượt qua điều kiện quyền.

Có hai câu hỏi độc lập:

1. **Injection safety:** Dữ liệu người dùng có bị diễn giải thành SQL/NoSQL syntax, operator, identifier hoặc lệnh ngoài ý định không?
2. **Authorization:** Sau khi dựng một truy vấn hợp lệ, người gọi có được phép truy cập **từng hàng, từng trường và hành động** mà truy vấn ảnh hưởng không?

Một hệ thống an toàn cần đạt **cả hai**. Thiếu một trong hai vẫn có thể dẫn đến rò rỉ hoặc sửa dữ liệu sai quyền.

## 2. Ví dụ đầu tiên: SQL hoàn toàn có parameter binding nhưng vẫn sai quyền

Một API:

~~~http
GET /api/orders/o_200
Authorization: Bearer [token-cua-user-A]
~~~

Repository:

~~~js
// Tham số hóa đúng, NHƯNG chưa kiểm owner/tenant.
async function loadOrder(db, orderId) {
  const result = await db.query(
    "SELECT id, customer_id, total_cents FROM orders WHERE id = $1",
    [orderId]
  );

  return result.rows[0] ?? null;
}
~~~

Client không thể đưa chuỗi SQL tùy ý qua `$1`, nhưng nếu ID `o_200` thuộc user B, user A vẫn có thể đọc order B khi database không có chính sách quyền bổ sung.

Đây là **Broken Object Level Authorization (BOLA)**, thường được gọi là **IDOR** khi object ID do người gọi chỉ định. Không cần có SQL injection để lỗi xảy ra.

Điều kiện quyền bị thiếu: **order phải nằm trong tập orders người gọi có quyền xem**.

## 3. Một phép sửa: scope được lấy từ trusted context

Một hướng an toàn hơn:

~~~js
async function loadVisibleOrder(db, orderId, principal) {
  if (!principal?.authenticated ||
      !principal.tenantId ||
      !principal.userId) {
    throw new Error("Authentication required");
  }

  const result = await db.query(
    `SELECT o.id, o.customer_id, o.total_cents
       FROM orders o
      WHERE o.id = $1
        AND o.tenant_id = $2
        AND o.customer_id = $3`,
    [orderId, principal.tenantId, principal.userId]
  );

  return result.rows[0] ?? null;
}
~~~

Trong ví dụ này, cả ba giá trị vẫn được bind dưới dạng data:

- `orderId`: định danh tài nguyên muốn xem, từ request.
- `principal.tenantId`: tenant đã xác thực/được backend cấp, không lấy từ query/body như một quyền tự khai.
- `principal.userId`: principal đã xác thực, có quyền sở hữu theo mô hình nghiệp vụ giả định.

Đây chỉ là **một mô hình quyền ví dụ**: nhân viên hỗ trợ, quản trị viên hoặc người dùng được chia sẻ order có thể cần quy tắc khác. Thay vì cho mọi role bỏ điều kiện một cách tùy ý, hãy mô hình hóa permissions rõ ràng trong service/repository hoặc policy engine.

## 4. Sơ đồ: injection control và authorization control độc lập

~~~mermaid
flowchart TD
  C["Client gửi ID, filter, sort, payload"] --> P["Parser + schema validation"]
  P --> S["Authenticated principal từ trusted context"]
  S --> A{"Principal được phép làm action với resource?"}
  A -->|"Không"| X["Reject / no data"]
  A -->|"Có"| Q["Repository với tenant/owner scope"]
  Q --> B["Parameterized values + allowlisted SQL structure"]
  B --> DB["Database; RLS/grants nếu có"]
  DB --> O["Chỉ trả approved rows/fields"]
  C -. "Không được tự chọn" .-> T["tenant/owner/role authority"]
  C -. "Không được thành cú pháp" .-> Y["Raw SQL/NoSQL source"]
~~~

Trong triển khai thực, **authorization** có thể được kiểm **trước query** (permission đối với action/tenant), **trong query** (row scoping), và **sau khi resolve record** (chính sách trên record cụ thể). Điều quan trọng không phải vị trí duy nhất, mà là **không có đường truy cập nào bỏ qua những điều kiện cần thiết**.

## 5. Bốn câu hỏi khi đánh giá một data access path

| Câu hỏi | Ví dụ | Biện pháp |
| --- | --- | --- |
| **Who?** | Principal nào, tenant nào? | Xác thực identity và scope server-side |
| **What?** | Order, invoice, customer nào? | Resolve resource và kiểm tenant/owner/ACL |
| **Action?** | Read, update, delete, export, approve? | RBAC/ABAC/capability theo hành động |
| **How?** | SQL/NoSQL được xây thế nào? | Parameters, identifier allowlist, safe query APIs |

Ngay cả nếu tất cả giá trị trong query đều bind an toàn, một người gọi chưa chắc được phép sử dụng hành động `approveInvoice` hoặc xem field `supplierCost`.

**Permission là quan hệ giữa principal, action và resource**, không phải một dấu tick chung trên request.

## 6. SQL injection có thể phá điều kiện quyền khi query unsafe

So sánh một câu SQL được ghép từ input:

~~~js
// CỐ Ý SAI: id từ client trở thành cú pháp SQL.
const sql =
  "SELECT * FROM orders WHERE tenant_id = '" +
  trustedTenantId + "' AND id = '" + rawId + "'";
~~~

Đoạn này dễ bị phá ngữ pháp truy vấn nếu `rawId` có ký tự được SQL parser hiểu là syntax. Trong bối cảnh như vậy, một injection có thể làm thay đổi biểu thức boolean và **vượt qua một phần điều kiện lọc quyền**.

Không cần viết payload khai thác thực tế để thấy lỗ hổng: bất kỳ input nào có thể thoát khỏi **data literal context** đều là dấu hiệu đang trao quyền thay đổi câu SQL cho caller.

Hướng đúng:

~~~js
const sql =
  "SELECT * FROM orders WHERE tenant_id = $1 AND id = $2";

const result = await db.query(sql, [
  trustedTenantId,
  validatedOrderId
]);
~~~

Parameter binding ngăn raw `id` trở thành SQL operators. Nhưng nếu bỏ `tenant_id = $1` thì **prepared statement vẫn có thể truy cập sai hàng**.

## 7. So sánh hai loại lỗi qua cùng một truy vấn

| Tình trạng | Injection safety | Authorization | Kết quả |
| --- | --- | --- | --- |
| Nối raw SQL, không kiểm tenant | Sai | Sai | Rủi ro ở cả hai ranh giới |
| Prepared query, không kiểm tenant | Đúng ở value context | Sai | Có thể BOLA/IDOR |
| Nối raw SQL, có `WHERE tenant_id = ...` | Sai | Có ý định kiểm nhưng dễ bị phá | Không đủ an toàn |
| Prepared query + đúng row scope | Đúng cho values | Đúng theo policy đã xét | Hướng cần hướng tới |
| Prepared + row scope, nhưng public đọc field bí mật | Đúng | Sai ở field level | Vẫn lộ dữ liệu |
| Prepared + đúng read scope, mutation không kiểm action | Đúng | Sai ở function level | Vẫn sửa dữ liệu trái quyền |

Bảng mô tả **nguyên tắc**, không phải xác nhận toàn bộ hệ thống đã an toàn. Còn phải xét NoSQL operators, dynamic identifiers, relation authorization, DB privileges và concurrency.

## 8. BOLA/IDOR trong database layer

**Broken Object Level Authorization** xảy ra khi API nhận object identifier nhưng không xác minh người gọi có quyền trên object được chỉ định.

Ví dụ:

~~~http
GET /api/customers/c_100
GET /api/customers/c_101
GET /api/customers/c_102
~~~

Nếu API chỉ kiểm “đã đăng nhập” rồi query `WHERE id = $1`, người dùng có thể truy cập ID của khách hàng khác. ID **ngẫu nhiên, UUID hoặc khó đoán không thay authorization**.

Các điểm kiểm:

- Mỗi record có owner/tenant/ACL quan hệ thế nào?
- Nếu customer thuộc nhiều organization, scope theo membership nào?
- List/detail/download routes có kiểm cùng policy không?
- Nested relation có thể expose customer qua order hoặc report khác không?
- Cache và export có làm mất tenant scope không?

**Không dựa vào việc ID là bí mật**: UI, logs, links, browser history hoặc notifications có thể làm lộ các ID hoàn toàn hợp lệ.

## 9. RBAC, ABAC và row-level permissions

Một số mô hình:

- **RBAC:** Role `viewer`, `editor`, `admin` cho phép các hành động theo nhóm quyền.
- **ABAC:** Quyết định dựa trên attributes như tenant, department, owner, object status, resource region.
- **ACL/relationship-based:** Ai được chia sẻ quyền trên resource cụ thể, ví dụ member của project.
- **Capability-based:** Một quyền cụ thể gắn với token/định danh có scope và thời hạn; phải được xác minh.

Ví dụ policy:

~~~text
CanReadOrder(principal, order):
  principal.authenticated
  AND principal.tenantId == order.tenantId
  AND (
    order.customerId == principal.userId
    OR principal có vai trò SUPPORT đối với order thuộc tenant đó
    OR có explicit share permission
  )
~~~

**Không chuyển role hoặc ownerId từ client thành principal attributes**. Những attributes này phải đến từ authentication/session/authorization service do backend kiểm soát.

## 10. Authentication là bước trước, không phải điều kiện đủ

Đoạn code:

~~~js
if (!req.user) {
  return res.status(401).end();
}

return repository.getById(req.params.id);
~~~

chỉ xác minh user đã đăng nhập; nó **không chứng minh** `req.user` có quyền với `req.params.id`.

Khác biệt:

~~~text
Authentication:
  Bạn là ai?

Authorization:
  Bạn có quyền làm thao tác này trên đối tượng này không?

Injection prevention:
  Dữ liệu bạn cung cấp có bị hiểu như query syntax không?
~~~

Không nên ghi trong review “endpoint có JWT middleware nên đã an toàn” nếu repository query còn thiếu tenant/owner scopes.

## 11. Tenant scope không được lấy từ body hoặc query param như authority

Ví dụ request:

~~~json
{
  "tenantId": "tenant-other",
  "orderId": "o_200"
}
~~~

Sai:

~~~js
const result = await db.query(
  "SELECT * FROM orders WHERE tenant_id = $1 AND id = $2",
  [req.body.tenantId, req.body.orderId]
);
~~~

SQL đã được bind an toàn nhưng **tenant scope do attacker tự khai**. Nếu caller được quyền chuyển đổi giữa nhiều tenants, backend phải xác định tập tenant hợp lệ của principal rồi chọn tenant hiện hành sau khi kiểm membership.

Hướng:

~~~js
const tenantId = await authorization.resolveAllowedTenant({
  principal: req.principal,
  requestedTenantId: req.body.tenantId
});

// tenantId đã được kiểm qua membership/permission.
const result = await repository.findVisible({
  tenantId,
  orderId: req.body.orderId
});
~~~

Nếu sản phẩm chỉ có một tenant/session, lấy tenant từ trusted context. **Không xem `tenantId` client gửi là quyền chỉ vì nó được parameterize.**

## 12. Field-level authorization độc lập với row-level scope

Giả sử bảng `customers` có:

~~~text
id | tenant_id | display_name | email | internal_note | risk_score
~~~

Một member có thể được đọc `display_name`, còn `internal_note` và `risk_score` chỉ dành cho nhóm hạn chế.

Ngay cả query đã scope đúng tenant:

~~~sql
SELECT *
FROM customers
WHERE tenant_id = $1 AND id = $2;
~~~

vẫn có nguy cơ lộ dữ liệu nếu response serializer gửi **toàn bộ columns**.

Ưu tiên:

~~~sql
SELECT id, display_name
FROM customers
WHERE tenant_id = $1 AND id = $2;
~~~

Và tạo DTO response chỉ gồm fields được phép. Với nhiều roles, dùng explicit projections hoặc field resolvers có authorization. **Không coi một row hợp lệ là quyền xem tất cả columns của row**.

**Kết luận nền tảng:** Không thể thay kiểm quyền bằng câu query đúng cú pháp. Cần đảm bảo cả lựa chọn hàng, lựa chọn cột, hành động và quyền của chủ thể.

## 13. UPDATE cũng phải scope tài nguyên và hành động

Một lệnh tham số hóa nhưng thiếu điều kiện owner:

~~~sql
UPDATE orders
SET shipping_note = $1
WHERE id = $2;
~~~

Không có injection qua `$1`/`$2`, nhưng bất kỳ caller có quyền gọi endpoint cũng có thể sửa một order theo ID nếu không có lớp kiểm quyền khác.

Một mô hình cụ thể cho customer được sửa ghi chú của **đơn hàng mình** ở trạng thái draft:

~~~sql
UPDATE orders
SET shipping_note = $1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = $2
  AND tenant_id = $3
  AND customer_id = $4
  AND status = 'DRAFT'
RETURNING id, shipping_note;
~~~

Điều kiện `status = 'DRAFT'` là **quy tắc nghiệp vụ do server quy định**, không phải cờ client tự chọn để vượt workflow. `tenant_id`/`customer_id` đến từ trusted context.

**Quan trọng:** Với hành động `approve`, `refund` hoặc `delete`, policy hoàn toàn khác. Không thể tái dùng cùng một `WHERE` rồi kết luận mọi mutation an toàn.

## 14. DELETE và số hàng bị ảnh hưởng

Một đoạn Node.js sử dụng `pg`:

~~~js
async function deleteOwnDraftOrder(db, principal, orderId) {
  if (!principal?.tenantId || !principal?.userId) {
    throw new Error("Unauthenticated");
  }

  const result = await db.query(
    `DELETE FROM orders
      WHERE id = $1
        AND tenant_id = $2
        AND customer_id = $3
        AND status = 'DRAFT'
    RETURNING id`,
    [orderId, principal.tenantId, principal.userId]
  );

  if (result.rowCount === 0) {
    // Không tiết lộ ID không tồn tại hay thuộc người khác.
    return {deleted: false};
  }

  return {deleted: true};
}
~~~

Tùy API contract, có thể trả `404`, `403` hoặc một kết quả idempotent không tiết lộ sự tồn tại của tài nguyên ngoài quyền. **Không trả nguyên SQL/params hoặc nội dung row không thuộc quyền** trong error response.

Nếu hệ thống dùng soft-delete, thay bằng `UPDATE ... SET deleted_at = ...` nhưng vẫn giữ **điều kiện quyền trong WHERE** và xử lý trạng thái nhất quán.

## 15. Đừng kiểm quyền sau khi đã UPDATE

Một anti-pattern:

~~~js
// SAI: đã thay đổi dữ liệu trước khi kiểm quyền.
await db.query(
  "UPDATE invoices SET status = $1 WHERE id = $2",
  ["APPROVED", invoiceId]
);

const authorized = await authz.canApprove(
  principal, invoiceId
);

if (!authorized) throw new Error("Forbidden");
~~~

Nếu không dùng transaction, side effect đã xảy ra. Ngay cả khi trong transaction, thiết kế check-then-action không đúng chỗ còn có race và thiếu enforcement ở các code paths khác.

Hướng thiết kế:

1. Kiểm người gọi có **quyền hành động** ở service layer.
2. Thực hiện mutation **được scope theo tenant/resource/state** trong cùng transaction khi cần.
3. Nếu có quyền phụ thuộc record status/ownership, kiểm lại trong transaction hoặc áp điều kiện ngay trong `WHERE`.
4. Kiểm `rowCount`/`RETURNING` và không coi zero affected rows là thành công.
5. Không để side effects gửi email/webhook xảy ra trước khi transaction commit; cân nhắc transactional outbox khi phù hợp.

## 16. Bulk operations phải tính đến mọi ID

Một API:

~~~json
{
  "ids": ["o_1", "o_2", "o_3"],
  "action": "archive"
}
~~~

Sai dù được bind:

~~~sql
UPDATE orders
SET archived_at = CURRENT_TIMESTAMP
WHERE id = ANY($1);
~~~

Nếu `ids` chứa order ngoài tenant, database có thể sửa chúng. Cần ràng buộc **tenant, role, trạng thái và owner** cho toàn bộ tập:

~~~sql
UPDATE orders
SET archived_at = CURRENT_TIMESTAMP
WHERE id = ANY($1)
  AND tenant_id = $2
  AND customer_id = $3
  AND status IN ('FULFILLED', 'CANCELLED')
RETURNING id;
~~~

Các quyết định nghiệp vụ bắt buộc:

- Có chấp nhận **partial success** không, hay phải fail toàn bộ nếu một ID không được phép?
- Có cần reject duplicate IDs?
- Có giới hạn số IDs, bytes và thời gian thao tác không?
- Response có làm lộ ID nào tồn tại nhưng không có quyền không?
- Nếu cần all-or-nothing, phải dùng transaction và cơ chế kiểm số rows/scoping phù hợp, tránh race.
- Audit ghi caller, action, số lượng tài nguyên hợp lệ mà không lộ nội dung ngoài quyền.

**Parameter hóa danh sách IDs không thay permission trên từng ID.**

## 17. ORM không tự giải quyết object authorization

Ví dụ Prisma-style TypeScript:

~~~ts
// Không đủ: ID là input, có thể thuộc tenant khác.
const order = await prisma.order.findUnique({
  where: {id: input.id}
});
~~~

Một truy vấn được scope rõ:

~~~ts
const order = await prisma.order.findFirst({
  where: {
    id: input.id,
    tenantId: principal.tenantId,
    customerId: principal.userId,
    deletedAt: null
  },
  select: {
    id: true,
    status: true,
    totalCents: true
  }
});
~~~

Lưu ý:

- `principal.tenantId` và `principal.userId` **đã xác thực**; không lấy nguyên request.
- `findFirst`/`findUnique` phụ thuộc schema/version ORM và unique constraints; mục tiêu là **điều kiện scope** có hiệu lực.
- `select` hạn chế fields được trả; không coi object entity nguyên bản là response DTO.
- ORM ngăn nhiều kiểu SQL injection khi dùng APIs đúng, nhưng `rawQuery`, dynamic sort/fields và unsafe interpolation vẫn cần review.
- Nếu có **admin scope**, xác định rõ tác vụ và tenant được phép; không đơn giản truyền `undefined` để bỏ mọi filter.

## 18. ORM scopes, global filters và soft-delete

Một số ORM có global query filters hoặc scopes giúp mặc định thêm:

~~~text
tenant_id = trustedTenant
deleted_at IS NULL
~~~

Chúng hữu ích như **defense in depth**, nhưng cần kiểm:

- Query raw SQL có bypass filter không?
- Eager-loaded relations có dùng cùng tenant scope không?
- Bulk update/delete có áp filter không?
- Background jobs/migrations có chạy dưới scope rộng hơn không?
- Admin `unscoped()` hoặc `ignoreQueryFilters()` có bị sử dụng tùy tiện không?
- Cache và DataLoader có hiểu tenant scope không?
- Soft-deleted record còn bị expose ở search/export/count APIs không?

Không được có quy tắc “đã dùng ORM thì mọi repository đều được phân quyền”. Test những đường **cố tình bỏ scope** và đảm bảo chỉ code có quyền, có audit mới dùng chúng.

## 19. Relation access: phải kiểm cả quan hệ cha–con

Giả sử `order_lines` lưu `order_id`, còn `orders` lưu tenant/owner. Một endpoint:

~~~http
GET /api/order-lines/line_123
~~~

Sai nếu chỉ:

~~~sql
SELECT *
FROM order_lines
WHERE id = $1;
~~~

Một cách gắn scope qua parent:

~~~sql
SELECT l.id, l.sku, l.quantity
FROM order_lines AS l
JOIN orders AS o ON o.id = l.order_id
WHERE l.id = $1
  AND o.tenant_id = $2
  AND o.customer_id = $3;
~~~

Điều kiện quyền phụ thuộc **order parent**, không nhất thiết có `tenant_id` trực tiếp trên line. Nếu một line có thể được chia sẻ theo group/project ACL, thay bằng join đến bảng membership/permissions tương ứng.

**Đừng assume quyền trên parent chỉ vì URL có parent ID.** Endpoint `GET /orders/:orderId/lines/:lineId` phải xác minh `lineId` **thực sự thuộc orderId được kiểm quyền**.

## 20. Pagination, search, count và export cũng cần scope

Một application có thể bảo vệ detail view nhưng quên list/export:

~~~sql
-- Sai với multi-tenant nếu không có rào quyền ở tầng khác.
SELECT id, status
FROM invoices
ORDER BY created_at DESC
LIMIT $1;
~~~

Phải có scope:

~~~sql
SELECT id, status
FROM invoices
WHERE tenant_id = $1
  AND owner_id = $2
ORDER BY created_at DESC, id DESC
LIMIT $3;
~~~

Đừng bỏ qua:

- Search autocomplete và full-text search.
- `COUNT(*)`, aggregate sum, dashboard metrics.
- Export CSV/XLSX, scheduled report và email attachment.
- Pagination cursor có thể chứa ID thuộc tenant khác.
- GraphQL list fields, nested connections, DataLoader fetches.
- Archive/history endpoints và audit events.
- Số rows/errors/status có thể tiết lộ sự tồn tại của dữ liệu ngoài quyền.

Ngay cả khi response không chứa item details, aggregate hoặc total count vẫn có thể tiết lộ hoạt động của tenant khác.

## 21. Dynamic sort, projection và query structure

Binding data values là cần thiết nhưng không thể trực tiếp dùng bind placeholders cho mọi **SQL identifier** hoặc keyword.

Ví dụ sai:

~~~js
const sql =
  "SELECT " + req.query.columns +
  " FROM invoices ORDER BY " + req.query.sort;
~~~

Một allowlist mapping:

~~~js
const SORT_SQL = Object.freeze({
  NEWEST: "i.created_at DESC, i.id DESC",
  AMOUNT_ASC: "i.total_cents ASC, i.id ASC",
  AMOUNT_DESC: "i.total_cents DESC, i.id DESC"
});

function buildOrderBy(sort) {
  if (!Object.hasOwn(SORT_SQL, sort)) {
    throw new Error("Unsupported sort");
  }
  return SORT_SQL[sort];
}

async function listInvoices(db, principal, {sort, limit}) {
  if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
    throw new Error("Invalid limit");
  }

  const sql = `
    SELECT i.id, i.status, i.total_cents
      FROM invoices i
     WHERE i.tenant_id = $1 AND i.owner_id = $2
     ORDER BY ${buildOrderBy(sort)}
     LIMIT $3
  `;

  return (await db.query(sql, [
    principal.tenantId, principal.userId, limit
  ])).rows;
}
~~~

Ở đây interpolation chỉ chèn một trong **ba hằng SQL literal có kiểm soát**, không chèn raw user string. `limit` và identifiers tài nguyên là bound values.

**Sort allowlist không đồng nghĩa quyền đọc field nhạy cảm**: một trường có thể không được hiển thị nhưng nếu cho sort/filter theo nó, caller vẫn có thể suy luận dữ liệu. Review **search/sort/filter permission** riêng.

## 22. Data integrity: INSERT phải gán owner từ server

Một INSERT có thể parameterized nhưng sai quyền:

~~~sql
INSERT INTO invoices (tenant_id, owner_id, amount_cents)
VALUES ($1, $2, $3);
~~~

Nếu `$1` và `$2` do client tự gửi, người dùng có thể tạo record dưới tenant hoặc owner khác. Điều đó không phải SQL injection, mà là **mass assignment/authorization failure**.

Đúng hướng:

~~~js
async function createInvoice(db, principal, input) {
  // principal được xác thực; amount được validate theo schema.
  if (!Number.isSafeInteger(input.amountCents) ||
      input.amountCents <= 0 ||
      input.amountCents > 10_000_000) {
    throw new Error("Invalid amount");
  }

  return (await db.query(
    `INSERT INTO invoices
       (tenant_id, owner_id, amount_cents, status)
     VALUES ($1, $2, $3, 'DRAFT')
     RETURNING id, amount_cents, status`,
    [principal.tenantId, principal.userId, input.amountCents]
  )).rows[0];
}
~~~

**Không đưa `tenantId`, `ownerId`, `approved`, `role`, `isAdmin` trong generic create DTO** nếu chúng là server-managed fields. Nếu nghiệp vụ cho phép tạo thay người khác, đây phải là một action có permission check riêng.

## 23. Transaction và TOCTOU: quyền có thể thay giữa check và write

Một flow:

~~~text
T0: đọc order và xác định user có quyền sửa
T1: người khác đổi owner/status/permission
T2: UPDATE theo id đơn thuần
~~~

Khoảng T0–T2 tạo race khi permission dựa trên trạng thái có thể thay đổi.

Giảm rủi ro:

- Gắn scope và trạng thái vào **câu UPDATE/DELETE thực sự**.
- Dùng transaction khi có nhiều thao tác cần tính nhất quán.
- Cân nhắc row lock (`SELECT ... FOR UPDATE`) khi nghiệp vụ cần, sau đó update trong cùng transaction.
- Dùng optimistic concurrency với `version` khi phù hợp.
- Kiểm affected rows; không dựa vào check cũ ngoài transaction.
- Tránh gọi side effect (email/payment) trước commit; dùng outbox/idempotency khi cần.

Không phải mọi route đều cần locking, nhưng nếu ownership hoặc state thay đổi có thể cấp/thu quyền trong khi mutation chạy, **authorization là điều kiện phải giữ tại thời điểm side effect**.

## 24. Database least privilege như lớp phòng vệ bổ sung

Ứng dụng không nên kết nối database bằng superuser/owner có quyền rộng mặc định.

Có thể tách:

- Read-only reporting service: chỉ `SELECT` các views/tables cần thiết.
- Application service: `SELECT/INSERT/UPDATE` phạm vi cần thiết, giới hạn `DELETE` nếu không cần.
- Migration/admin jobs: DB role riêng, không dùng credentials trong API runtime.
- Service cho public queries: không có quyền truy cập bảng secrets hoặc hệ thống audit nhạy cảm.
- Database function/procedure: kiểm `EXECUTE` grants, owner/definer rights.

Hạn quyền DB giúp giảm tác động nếu có injection hoặc lỗi authorization ở application layer. Nhưng **GRANT SELECT ON orders** không tự kiểm owner từng row; cần row-level policy hoặc WHERE/auth logic tương ứng.

## 25. PostgreSQL RLS: chặn cross-tenant ở một lớp sâu hơn

PostgreSQL **Row-Level Security (RLS)** cho phép database tự thêm điều kiện row access theo policies. Đây là lựa chọn hữu ích cho multi-tenant systems nếu được triển khai đúng.

Ví dụ giả định `orders.tenant_id` là UUID và application đặt trusted tenant context trong transaction:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy
ON orders
FOR ALL
USING (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
);
~~~

Ý nghĩa:

- `USING`: những rows mà một role có thể nhìn/sửa/xóa theo policy.
- `WITH CHECK`: những **giá trị rows mới** do `INSERT`/`UPDATE` tạo ra phải thỏa điều kiện.
- Nếu context không được set, biểu thức so sánh với `NULL` không true nên policy ở ví dụ có xu hướng **fail closed** đối với role bị RLS cưỡng chế.
- RLS được áp theo **database role thực thi**, có ngoại lệ với table owner/privileged roles như phần tiếp theo.
- Đây là **minh họa cấu trúc policy**, chưa đủ cho mô hình role/customer/share và chưa chứng minh tất cả DB objects đều được RLS bảo vệ.

Cần test từng action `SELECT`, `INSERT`, `UPDATE`, `DELETE` và nested views/functions, không chỉ một truy vấn đọc.

## 26. PostgreSQL: đặt tenant context trong đúng transaction

Nếu connection pool dùng lại database connections, một context theo **session** rất dễ bị sai nếu không reset. Một cách quản lý trong PostgreSQL là đặt custom setting có phạm vi **transaction-local**:

~~~python
def load_order_in_tenant(conn, trusted_tenant_id, order_id):
    # trusted_tenant_id lấy từ authz context, không lấy raw request.
    with conn.transaction():
        conn.execute(
            "SELECT set_config('app.tenant_id', %s, true)",
            (str(trusted_tenant_id),)
        )
        row = conn.execute(
            "SELECT id, status FROM orders WHERE id = %s",
            (order_id,)
        ).fetchone()
        return row
~~~

Đoạn code minh họa cú pháp **psycopg 3** và PostgreSQL:

- Tham số thứ ba `true` yêu cầu `set_config` ở phạm vi local transaction.
- Câu `SELECT` phải chạy **trong cùng transaction/connection** để context còn hiệu lực.
- Không cho caller tự chọn `trusted_tenant_id` ngoài membership/permission.
- Tránh giữ custom tenant context cũ trên pooled connection.
- Nếu một request cần nhiều DB calls, toàn bộ những thao tác cần cùng policy phải chạy dưới context hợp lệ.
- Kiểm lỗi/missing tenant và rollback theo transaction wrapper.

**RLS dựa trên biến application đặt không tự xác thực danh tính**: nếu một DB connection/role được phép tự set tenant tùy ý và attacker có thể điều khiển context hoặc SQL, policy có thể bị vượt. Đây là lớp phòng vệ bổ sung, không phải thay identity boundary.

## 27. Những trường hợp RLS dễ bị đánh giá quá mức

Các điều kiện cần kiểm trước khi nói “database đã tự phân quyền”:

1. DB superuser hoặc role có thuộc tính **`BYPASSRLS`** có thể bypass RLS.
2. Table owner thông thường có thể bypass nếu không dùng `FORCE ROW LEVEL SECURITY` khi phù hợp.
3. `SECURITY DEFINER` functions có thể chạy với quyền của definer; cần review hiệu lực RLS và data access.
4. Views có semantics quyền/owner khác nhau theo PostgreSQL version/config.
5. Một policy quá rộng như `USING (true)` cho role ứng dụng sẽ không cách ly tenant.
6. Chỉ có `USING` mà không kiểm đúng **write semantics** có thể dẫn đến lỗi cập nhật/insert khi policy nhiều nhánh.
7. Migration jobs, reporting roles, background workers có thể dùng DB credentials quyền cao.
8. RLS không tự che **sensitive columns** trong một row được phép.
9. RLS không kiểm **function-level permission** như duyệt hoàn tiền, trừ khi có policy bổ sung.
10. SQL injection vào một role quá quyền vẫn nguy hiểm ngay cả khi bảng khác bật RLS.

Nếu cần table-owner role chịu RLS, có thể dùng:

~~~sql
ALTER TABLE orders FORCE ROW LEVEL SECURITY;
~~~

Nhưng không thể thay việc **dùng restricted application role** bằng một tùy chọn trên bảng; superuser và roles có đặc quyền đặc biệt vẫn cần phân tách. Hãy test bằng **đúng credentials/roles** production app dùng, không bằng migration admin.

## 28. Stored procedures, SECURITY DEFINER và dynamic SQL

Stored procedures/functions có thể giúp đóng gói access logic, nhưng không tự bảo đảm authorization nếu:

- API caller có thể gọi mọi procedure bằng quyền quá rộng.
- Procedure không kiểm principal/tenant.
- Procedure tạo dynamic SQL bằng string concatenation.
- `SECURITY DEFINER` chạy với quyền cao hơn caller và không kiểm hành động.
- Quyền `EXECUTE` được cấp quá rộng.
- Function dùng `search_path` không kiểm soát và dynamic object resolution.
- Trigger/side effect diễn ra dù dữ liệu đầu vào chưa được phép.

Một stored procedure **an toàn về injection** vẫn có thể xóa record trái quyền nếu logic quyền thiếu. Ngược lại, một procedure kiểm owner nhưng dựng query dynamic không an toàn vẫn có rủi ro injection.

Với PostgreSQL, các function nhạy cảm cần chú ý `SECURITY INVOKER` vs `SECURITY DEFINER`, `search_path`, role/grants, row policies và parameterized dynamic SQL phù hợp. Không gửi untrusted SQL identifiers mà không có allowlist/quoting theo đúng grammar.

**Rào quyền mạnh nhất là không trao capability thực thi chức năng nhạy cảm nếu caller không được phép**, cộng thêm scoped data conditions ngay ở thao tác database.

## 29. NoSQL: structured API không có nghĩa tự có authorization

Một MongoDB query có thể an toàn về cú pháp nhưng sai quyền:

~~~js
// Sai quyền: biết object ID là có thể đọc.
const invoice = await invoices.findOne({
  _id: new ObjectId(rawId)
});
~~~

Scope đúng:

~~~js
function requireObjectId(raw) {
  if (typeof raw !== "string" ||
      !/^[a-fA-F0-9]{24}$/u.test(raw)) {
    throw new Error("Invalid invoice ID");
  }
  return new ObjectId(raw);
}

async function findVisibleInvoice(collection, principal, rawId) {
  if (!principal?.tenantId || !principal?.userId) {
    throw new Error("Unauthenticated");
  }

  return collection.findOne(
    {
      _id: requireObjectId(rawId),
      tenantId: principal.tenantId,
      ownerId: principal.userId
    },
    {
      projection: {
        _id: 1,
        status: 1,
        totalCents: 1
      }
    }
  );
}
~~~

Đây là ví dụ cho MongoDB driver với `ObjectId` được import từ thư viện. Việc kiểm 24 ký tự hex là một policy định danh ví dụ; trong thực tế schema ID có thể khác.

**Hai lớp tách biệt:**

- Query chỉ dùng **operators và fields do code định nghĩa**, không để raw input trở thành `$where`, `$or`, aggregation stage hoặc arbitrary filter object.
- Query có `tenantId`/`ownerId` đến từ **trusted principal**, không phải body/query của client.

Một query document `{tenantId: ...}` được build bằng object literal cũng không tự phân quyền nếu giá trị tenant do client tự khai.

## 30. NoSQL object spread có thể xóa hoặc ghi đè scope

Anti-pattern:

~~~js
// Sai: key của client có thể ghi đè tenantId hoặc thêm operators.
const filter = {
  tenantId: principal.tenantId,
  ...request.body.filter
};

const results = await collection.find(filter).toArray();
~~~

Tùy dữ liệu và driver, một raw filter object còn có thể chứa operators thay đổi ý nghĩa truy vấn. **Không dùng object spread của dữ liệu chưa kiểm để xây query security-sensitive.**

Hướng đúng:

~~~js
function buildSearchFilter(principal, input) {
  const filter = {
    tenantId: principal.tenantId,
    deletedAt: null
  };

  if (input.status !== undefined) {
    if (!["DRAFT", "PAID"].includes(input.status)) {
      throw new Error("Unsupported status");
    }
    filter.status = input.status;
  }

  if (input.minTotal !== undefined) {
    if (!Number.isSafeInteger(input.minTotal) ||
        input.minTotal < 0) {
      throw new Error("Invalid minTotal");
    }
    filter.totalCents = {$gte: input.minTotal};
  }

  return filter;
}
~~~

`$gte` là operator **do code tạo**, không phải raw key client đưa vào. Nhưng còn phải kiểm quyền của caller đối với hành động search và collection này, cũng như limits/pagination.

## 31. GraphQL resolver: một field hợp lệ có thể đọc sai record

GraphQL schema validation xác nhận field có tồn tại trên type, nhưng **không xác minh user có quyền với mọi record**.

Ví dụ:

~~~graphql
type Query {
  invoice(id: ID!): Invoice
}

type Invoice {
  id: ID!
  totalCents: Int!
  customerEmail: String
  internalNote: String
}
~~~

Resolver không đủ:

~~~js
const resolvers = {
  Query: {
    invoice: (_, {id}, ctx) =>
      ctx.db.invoice.findUnique({where: {id}})
  }
};
~~~

Với multi-tenant app, dùng data service có scope rõ:

~~~js
const resolvers = {
  Query: {
    invoice: (_, {id}, ctx) =>
      ctx.services.invoices.findVisibleById({
        invoiceId: id,
        principal: ctx.principal,
        tenantId: ctx.principal.tenantId
      })
  },
  Invoice: {
    internalNote: (invoice, _, ctx) =>
      ctx.permissions.canReadInternalNote(ctx.principal, invoice)
        ? invoice.internalNote
        : null
  }
};
~~~

Trong production, field resolver có thể cần async authorization và GraphQL nullability/error contract; đây là **mô hình logic**. Nếu `internalNote` không nên xuất hiện cho public users, cân nhắc loại khỏi public schema thay vì để null.

**GraphQL variables, query validation và alias/fragments không thay quyền trong nested resolvers.**

## 32. Cache hoặc DataLoader có thể phá tenant isolation

Ví dụ dùng một shared cache chỉ có key:

~~~text
cache key: invoice:i_123
cached value: Invoice owner=tenant-A, internal fields...
~~~

Nếu tenant B có thể gọi lookup cùng ID và nhận cached result, repository query có thể đã scope đúng nhưng **cache layer bỏ qua scope**.

Nguyên tắc:

1. Cache keys hoặc cache namespaces bao gồm tenant/permission scope **nếu kết quả phụ thuộc scope**.
2. Prefer request-scoped DataLoader đối với dữ liệu authorization-sensitive.
3. Không coi `invoiceId` duy nhất là bằng chứng caller có quyền xem.
4. Khi authorization thay đổi, kiểm cache invalidation và revocation behavior.
5. Nếu cache giữ domain object có internal fields, response serializers/field resolvers vẫn kiểm quyền.
6. Test A xem trước, B xem sau và ngược lại; làm ấm cache bằng admin rồi gọi như user thường.

Một **safe SQL query** hoàn toàn không bảo vệ dữ liệu nếu response đã bị thay bằng entry sai tenant từ cache.

## 33. Background job và export không tự kế thừa quyền của request

Một workflow:

~~~text
HTTP request "export invoices"
    ↓
Queue message: tenantId, requested filters, userId
    ↓
Background worker
    ↓
SELECT / CSV / upload object storage
    ↓
Download link / email attachment
~~~

Những lỗi hay gặp:

- Worker lấy `tenantId` từ message mà không xác minh nguồn hoặc ownership.
- Worker chạy dưới service DB role quá rộng và quên scope.
- Export dùng ORM query khác so với API list.
- Link download không kiểm principal/resource.
- Job được tạo khi user còn quyền nhưng chạy sau khi quyền đã bị thu hồi.
- Một report aggregate tính toàn tenant khác do thiếu `WHERE`.
- Tên file/CSV fields tạo thêm injection ở downstream spreadsheet.

Thiết kế:

- Xác thực người yêu cầu **tại lúc tạo job**.
- Job message mang server-issued resource IDs/scope và provenance, không tin raw client claim.
- Nếu policy yêu cầu quyền còn hiệu lực lúc thực thi hoặc lúc download, **re-check** ở các thời điểm đó.
- Worker query phải có tenant/owner scope, dù credential có quyền đọc rộng hơn.
- Cơ chế download kiểm quyền/expiry hoặc signed URL phù hợp.
- Audit actor, action, data scope và thời gian.

## 34. Security context qua microservices

Một API có thể gọi nhiều dịch vụ:

~~~mermaid
flowchart LR
  U["Client"] --> G["API gateway"]
  G --> O["Orders service"]
  O --> C["Customers service"]
  O --> D["Database"]
  C --> DB["Customer DB"]
~~~

Mỗi service có thể cần:

- User/tenant identity đã được xác thực hoặc propagated qua trusted mechanism.
- Service-to-service authentication cho caller.
- Authorization theo **resource** ở dịch vụ nắm dữ liệu.
- Bound parameters/structured queries tại repository địa phương.
- Scope hạn chế cho retries, async jobs và shared caches.
- Không tin raw `X-Tenant-ID` hoặc `X-User-ID` forwarded từ internet nếu gateway không xác minh và kiểm soát header.

Một service khác được gọi từ “bên trong VPC” không tự có quyền đọc mọi tenant. Trong mô hình zero-trust hoặc multi-tenant, **identity và quyền phải được xét tại data-owning boundary**.

## 35. Authorization trong database views và materialized views

Một view có thể giúp chỉ expose các cột:

~~~sql
CREATE VIEW public_invoice_summary AS
SELECT id, tenant_id, owner_id, total_cents, status
FROM invoices;
~~~

Nhưng view này **không tự giới hạn tenant**. Một role có quyền `SELECT` view có thể nhìn nhiều tenants nếu không có RLS/policy hoặc filter thêm.

Lưu ý:

- Quyền trên view, base table và execution context tùy DB/version.
- Materialized view có thể lưu dữ liệu đã tổng hợp không còn row policies của base table ở thời điểm đọc.
- Reporting roles với quyền rộng có thể tạo leak qua dashboard/export.
- Aggregates có thể gây side-channel dù raw rows bị ẩn.
- Views/CTEs không thay chính sách tenant/role nếu thiếu điều kiện.

**Tên view có chữ `public` hay `secure` không chứng minh truy vấn có quyền**. Review GRANT, owner, RLS/view semantics và caller identity thực.

## 36. Multi-tenant auth khác với tách database/schema

Các mô hình:

| Kiểu multi-tenancy | Điểm mạnh | Rủi ro cần xét |
| --- | --- | --- |
| Chung bảng, `tenant_id` | Vận hành dễ, truy vấn linh hoạt | Quên scope/ORM filter, leaked aggregate |
| Chung DB, schema riêng | Giảm vài rủi ro data mixing | Dynamic `search_path`/schema selection và grants |
| Database riêng theo tenant | Ranh giới vận hành tốt hơn | Chọn DB connection theo tenant client khai, credential routing |
| Hệ thống lai | Tùy sản phẩm và quy mô | Cache, export, migrations, cross-tenant admin |

**Tách database/schema không tự chứng minh authorization.** Nếu router chọn connection bằng raw `tenantId` của request, caller vẫn có thể chuyển sang dữ liệu tenant khác.

Nguyên tắc: quyết định tenant được phép tại trusted authentication/authorization boundary, sau đó chỉ chọn connection/schema theo mapping server quản lý. Với dynamic schema/table names, dùng allowlist/identifier APIs; data parameter binding không tự bảo vệ SQL identifiers.

## 37. Authorization errors không nên làm lộ dữ liệu ngoài quyền

Khi query scope đúng và không tìm thấy row, backend có thể chọn một public response:

~~~json
{
  "code": "NOT_FOUND",
  "message": "Không tìm thấy tài nguyên."
}
~~~

Tùy nghiệp vụ, không phân biệt “ID không tồn tại” và “ID thuộc tenant khác” giúp giảm enumeration. Với tài nguyên mà caller **được phép biết là tồn tại**, API có thể trả `403` hợp lý; lựa chọn phải được xác định trong error policy.

Không nên trả:

~~~json
{
  "message": "Order o_999 thuộc tenant-B, bạn là tenant-A",
  "sql": "SELECT * FROM orders WHERE id='o_999'",
  "debugUserId": "u_456"
}
~~~

Lỗi authorization không được lộ raw DB query, record owner khác, internal columns hoặc secrets. **Che error text không thay quyền**; trước hết truy vấn phải không trả unauthorized rows, sau đó error output mới được giảm thông tin theo context.

## 38. Test matrix: một ID, nhiều principal, nhiều hành động

Một fixture nên có ít nhất:

~~~text
tenant-A:
  user-A1 → order-A1 (owner)
  user-A2 → order-A2 (non-owner đối với user-A1)
  manager-A → quản lý một tập orders được phân công

tenant-B:
  user-B1 → order-B1
  manager-B → chỉ quản lý tenant-B
~~~

Sau đó kiểm:

| Principal | Tài nguyên | Read | Update | Delete | Yêu cầu |
| --- | --- | --- | --- | --- | --- |
| User A1 | Order A1 của chính mình | Có | Theo trạng thái | Theo chính sách | Không lộ field internal |
| User A1 | Order A2 cùng tenant | Không mặc định | Không | Không | Không chỉ kiểm tenant |
| User A1 | Order B1 khác tenant | Không | Không | Không | Không cross-tenant |
| Manager A | Order A trong phạm vi được giao | Theo role/ACL | Theo action | Theo action | Không thành global admin |
| Manager A | Order B | Không | Không | Không | Không cross-tenant |
| User B1 | Order A1 | Không | Không | Không | Thứ tự test không ảnh hưởng |
| Anonymous | Mọi order private | Không | Không | Không | Authentication required |

Khi phân quyền thực tế khác (ví dụ cùng tenant members được xem toàn bộ orders), điều chỉnh ô kỳ vọng theo **policy đã xác nhận**. Bảng không áp một mô hình owner cứng cho mọi ứng dụng.

## 39. Integration test: prepared query vẫn cần tenant và owner

Ví dụ test minh họa với `node:test` và `supertest`, giả định application factory có kiểm principal, repository và database fixture:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const request = require("supertest");

// createTestApp()/loginAs() là các helper test cần có trong dự án.
test("user A không đọc order tenant B", async () => {
  const app = await createTestApp();
  const tokenA = await loginAs("user-A");

  const response = await request(app)
    .get("/api/orders/order-B1")
    .set("Authorization", "Bearer " + tokenA);

  assert.ok([403, 404].includes(response.status));
  assert.equal(response.body?.customerEmail, undefined);
  assert.equal(response.body?.internalNote, undefined);
});

test("owner đọc đúng projection được phép", async () => {
  const app = await createTestApp();
  const tokenA = await loginAs("user-A");

  const response = await request(app)
    .get("/api/orders/order-A1")
    .set("Authorization", "Bearer " + tokenA);

  assert.equal(response.status, 200);
  assert.equal(response.body.id, "order-A1");
  assert.equal(response.body.internalNote, undefined);
});

test("cùng tenant nhưng khác owner không tự có quyền", async () => {
  const app = await createTestApp();
  const tokenA = await loginAs("user-A");

  const response = await request(app)
    .get("/api/orders/order-A2")
    .set("Authorization", "Bearer " + tokenA);

  assert.ok([403, 404].includes(response.status));
});
~~~

Đây là **bộ khung test**, không phải mã chạy độc lập vì application factory, test DB, identities và routes phải được dự án cung cấp. Cần chạy qua đúng HTTP/auth middleware/ORM/database integration để kiểm invariant thực, không chỉ mock một hàm trả true/false.

## 40. Test UPDATE/DELETE: quyền và trạng thái ở thời điểm ghi

Một bộ test mutation nên kiểm:

~~~text
1. Owner sửa order DRAFT của chính mình → thành công.
2. Owner sửa order đã LOCKED/PAID → từ chối theo workflow.
3. User A sửa order user B cùng tenant → không đổi dữ liệu.
4. User A sửa order tenant B → không đổi dữ liệu.
5. User A xóa ID ngoài quyền → không xóa bất cứ hàng nào.
6. Manager A thử approve order tenant B → từ chối.
7. Client gửi ownerId/tenantId khác trong body → không đổi authority.
8. Hai concurrent updates với version sai → conflict, không ghi đè.
9. Bulk request trộn authorized và unauthorized IDs → xử lý đúng all-or-nothing/partial policy.
10. Error messages không tiết lộ owner/tenant khác hoặc raw SQL.
~~~

Dùng **read-after-write từ một trusted test connection** để chứng minh không có thay đổi trái phép:

~~~js
const before = await testDb.getOrder("order-B1");

await attemptUpdateAs("user-A", "order-B1", {
  shippingNote: "new note"
});

const after = await testDb.getOrder("order-B1");

assert.equal(after.shippingNote, before.shippingNote);
~~~

Không chỉ kiểm API trả `403`: code có thể đã ghi dữ liệu rồi mới ném lỗi. Kiểm actual database state, audit events và external side effects.

## 41. Test injection prevention và authorization riêng biệt

Hai loại test có mục tiêu khác nhau:

**Nhóm A — Injection safety:**

- Một ID chứa dấu nháy hoặc ký tự đặc biệt vẫn được bind thành **giá trị dữ liệu**, không thay SQL AST.
- Sort/filter/column names ngoài allowlist bị từ chối.
- NoSQL operator-like input không được spread thành query operators.
- ORM raw SQL/custom query builders không ghép untrusted content.
- SQL error không trả raw query/bind parameters trong response.

**Nhóm B — Authorization:**

- User đã xác thực nhưng không phải owner không được xem/sửa.
- User có cùng role nhưng tenant khác không được phép.
- Field internal không đi vào response ngay cả khi row hợp lệ.
- Nested relations, counts, search, export, download không vượt quyền.
- Service/worker/cache không bỏ qua scope.
- Role admin/support chỉ có quyền trong phạm vi được chỉ định.

Có thể viết thêm test kết hợp: input đặc biệt từ tenant A không được tác động tenant B; tuy nhiên **một test “không khai thác được injection” không tự chứng minh phân quyền đầy đủ**, và ngược lại.

## 42. PostgreSQL RLS: test bằng restricted application role

Kiểm thử RLS phải dùng connection/credentials thực tế của application role, không dùng role migration/owner có khả năng bypass.

Một kịch bản test:

~~~text
BEGIN
  Set trusted tenant context = tenant-A
  SELECT orders              → chỉ rows tenant-A
  UPDATE order tenant-B      → 0 rows hoặc policy reject
  INSERT tenant-B row        → WITH CHECK reject
ROLLBACK

BEGIN
  Không set tenant context
  SELECT orders              → không có rows theo fail-closed policy
ROLLBACK

BEGIN
  Set trusted tenant context = tenant-B
  SELECT orders              → chỉ rows tenant-B
ROLLBACK
~~~

Tùy chính sách thực, `UPDATE` không khớp row có thể trả 0 thay vì exception, còn `INSERT` không thỏa `WITH CHECK` thường bị policy từ chối. **Đừng viết test chỉ dựa vào một thông báo lỗi cụ thể**; xác minh không có dữ liệu ngoài quyền được đọc hoặc thay đổi.

Test thêm:

- Pooled connection A rồi B không rò tenant context.
- Background worker/transaction không đặt context phải fail theo policy.
- `FORCE ROW LEVEL SECURITY`, table owner, `BYPASSRLS`/privileged roles được hiểu đúng.
- Views/functions với execution context khác không vô tình bỏ qua RLS.
- Một table mới được tạo trong migration không bị thiếu policy.
- Quyền GRANT/REVOKE có đúng với least-privileged runtime role không.

## 43. Các tình huống cần tự phân tích

**A — Câu SQL có `$1` nhưng chỉ lọc `WHERE id = $1`.** User A đọc record B.

*Phân tích:* Injection prevention có tác dụng, nhưng thiếu object-level authorization. Thêm owner/tenant/ACL scope từ trusted principal.

**B — Query có `tenant_id = $1` nhưng `$1` lấy từ request JSON.**

*Phân tích:* Điều kiện SQL đúng cú pháp nhưng tenant là self-declared authority. Xác minh tenant membership và lấy scope từ backend.

**C — API dùng ORM `findUnique({id})`.** Team kết luận ORM bảo vệ SQL injection nên endpoint an toàn.

*Phân tích:* ORM safe API không tự kiểm object ownership; dùng scope và giới hạn fields.

**D — `UPDATE` theo ID rồi kiểm quyền ở bước sau.**

*Phân tích:* Mutation có thể đã thực hiện. Kiểm quyền trước và trong mutation/transaction; kiểm affected rows.

**E — Owner order được xem cột `internal_note`.**

*Phân tích:* Row-level authorization đúng nhưng field-level authorization sai. Dùng explicit projection và response DTO.

**F — Sort key lấy trực tiếp từ request.**

*Phân tích:* Dù WHERE values được parameterize, dynamic `ORDER BY` vẫn là cấu trúc SQL. Dùng enum → literal mapping.

**G — NoSQL filter dùng `{tenantId, ...userFilter}`.**

*Phân tích:* Input có thể ghi đè scope hoặc thêm operators. Tạo query object từ allowed keys/values, không spread raw input.

**H — GraphQL `invoice(id)` được expose ở nhiều paths.**

*Phân tích:* Mỗi resolver/nested path cần bảo đảm tenant/resource quyền; schema validation không tự làm điều đó.

**I — RLS bật nhưng API dùng DB table owner.**

*Phân tích:* Có thể bypass RLS tùy vai trò/config. Test với restricted runtime role và đánh giá FORCE RLS/privileges.

**J — Manager chỉ được xem orders của nhóm mình.** Query chỉ lọc tenant.

*Phân tích:* Tenant membership không tự cấp mọi resource. Cần ACL/team relation hoặc ABAC phù hợp.

**K — CSV export chạy bởi job có quyền DB rộng.**

*Phân tích:* Worker phải giữ original principal/scope, xác minh khi phù hợp, không chỉ vì job được enqueue hợp lệ mà xuất toàn bộ dữ liệu.

**L — Cache global chỉ key theo `invoiceId`.** A xem trước, B nhận cached entity.

*Phân tích:* Dù SQL ở đường gốc scope đúng, cache có thể bỏ quyền. Isolate keys/request scope và validate response authorization.

**M — Một query count trả tổng records của tất cả tenants.**

*Phân tích:* Aggregate là thông tin; cũng cần row scope. Không coi counts là an toàn vì không trả từng row.

**N — Stored procedure có `SECURITY DEFINER` và quyền `EXECUTE` rộng.**

*Phân tích:* Cần xem definer capabilities, search_path, permission checks và query construction; không mặc định procedure là safe.

## 44. Những anti-pattern phổ biến

| Anti-pattern | Vì sao không đủ |
| --- | --- |
| “Có prepared statements là không cần auth” | Không chặn BOLA/IDOR |
| “Có JWT middleware là được xem mọi ID” | Authentication không phải object authorization |
| “ID là UUID khó đoán nên an toàn” | ID không là quyền |
| “WHERE tenant_id nhưng lấy từ client” | Client tự khai scope |
| “Chỉ kiểm tenant, không kiểm owner/ACL” | Sai nếu model quyền chặt hơn tenant |
| “SELECT * rồi trả ORM entity” | Có thể lộ sensitive columns |
| “Check auth sau UPDATE” | Side effect đã xảy ra |
| “Bulk IDs đã parameterize” | Chưa kiểm quyền từng row |
| “ORM tự thêm global filter mọi nơi” | Raw/bulk/admin/unscoped có thể bypass |
| “Sort field đã được bind” | SQL identifier/ORDER BY cần allowlist |
| “Dùng RLS thì không cần app authorization” | RLS không tự kiểm action/field nghiệp vụ |
| “RLS test bằng superuser” | Test sai execution role |
| “Admin role bỏ tenant scope ở mọi action” | Role thường vẫn có giới hạn |
| “Shared cache chỉ cần key object ID” | Có thể rò dữ liệu khác principal |
| “Queue worker nội bộ tự đáng tin” | Stored request/producer có thể không đáng tin |
| “Ẩn lỗi 403 là đã an toàn” | Database có thể đã bị thay đổi |
| “Stored procedure luôn chống injection” | Có dynamic SQL và definer privilege |
| “Database view có chữ secure nên đã kiểm quyền” | Phải kiểm grants/RLS/view semantics |
| “Một test đọc order hợp lệ đã đủ” | Thiếu negative cross-tenant tests |

## 45. Checklist thiết kế và code review

- [ ] Đã xác định rõ principal, tenant, resource, action và scope cho mỗi endpoint.
- [ ] Principal attributes đến từ trusted authentication/authorization, không từ raw client body.
- [ ] Có phân biệt authentication, authorization và injection prevention trong design/test.
- [ ] BOLA/IDOR được kiểm cho detail/list/nested endpoints.
- [ ] SQL values dùng parameterized queries, không string concatenation.
- [ ] SQL identifiers/sort/projection lấy từ allowlisted literal mappings.
- [ ] NoSQL filter/operator keys không lấy trực tiếp arbitrary client objects.
- [ ] `WHERE`/repository scope phù hợp tenant/owner/ACL và loại tài nguyên.
- [ ] Quyền đọc, tạo, sửa, xóa, duyệt và export được kiểm theo action.
- [ ] Không dùng `SELECT *` khi response chỉ cần vài public fields.
- [ ] Field-level authorization và response DTO không lộ internal fields.
- [ ] `INSERT` tạo owner/tenant bằng server context theo policy.
- [ ] `UPDATE`/`DELETE` có scoped predicates và state constraints.
- [ ] Affected rows/RETURNING được kiểm; zero rows không là silent success.
- [ ] Bulk mutations xác định all-or-nothing/partial semantics và quyền từng ID.
- [ ] Transactions/locks/version checks xử lý quyền phụ thuộc trạng thái và race.
- [ ] Nested relations và parent-child ownership được kiểm đầy đủ.
- [ ] Search/count/aggregates/pagination/report/export đều giữ row scope.
- [ ] Cache/DataLoader không trả dữ liệu từ principal/tenant khác.
- [ ] Background jobs/retries/downstream services giữ hoặc re-check scope theo policy.
- [ ] Database runtime role chỉ có GRANT tối thiểu, khác migration/admin role.
- [ ] Nếu dùng PostgreSQL RLS, có `USING`/`WITH CHECK`, fail closed và tests thực.
- [ ] RLS tests chạy với restricted application role, không chỉ superuser.
- [ ] Có đánh giá `SECURITY DEFINER`, `search_path`, views và stored procedure grants.
- [ ] Pool connection không rò tenant/session context giữa requests.
- [ ] API errors không lộ raw SQL, parameters, owner/tenant khác hoặc stack.
- [ ] Có audit/logging theo actor/action/resource mà không ghi dữ liệu riêng quá mức.
- [ ] Có negative tests cross-user, cross-tenant, cross-role và action denial.
- [ ] Có kiểm tra database state sau unauthorized mutations, không chỉ HTTP status.
- [ ] Có tests concurrent update, cached data, raw SQL/ORM bypass và bulk operations.
- [ ] Mọi thay đổi schema, permission policy, ORM hoặc DB role đều chạy regression tests.

## 46. Ghi nhớ

- **Injection prevention không đồng nghĩa authorization.** Parameterized SQL giúp dữ liệu không bị biến thành cú pháp SQL, nhưng câu query vẫn có thể thiếu owner/tenant/ACL predicates.
- **Injection có thể làm lệch điều kiện quyền nếu query unsafe.** Muốn không bypass, phải vừa tách data khỏi syntax vừa duy trì permission invariants ở mọi truy vấn.
- **Object-level, function-level và field-level authorization là ba phạm vi khác nhau.** Một user được xem order của mình chưa chắc được duyệt/hoàn tiền hoặc xem internal notes.
- **Scope phải đến từ principal/tenant đã được backend xác minh**, không đến từ `tenantId`, `ownerId` hoặc role người dùng tự khai trong JSON.
- **Đọc và ghi đều cần scope:** `SELECT`, `INSERT`, `UPDATE`, `DELETE`, bulk, relations, search, counts, exports và background jobs.
- **ORM, RLS, DB GRANT và caching** là các lớp có thể hỗ trợ nhau; không lớp nào thay được policy nghiệp vụ toàn diện.
- **Kiểm thử âm tính là bắt buộc:** một request an toàn phải ngăn người không có quyền đọc hoặc thay đổi dữ liệu, kể cả khi ID hợp lệ và SQL đã parameterize.
- Thiết kế vững chắc kết hợp **trusted identity + explicit authorization + scoped repositories + parameterized/allowlisted queries + least privilege + negative end-to-end tests**.
