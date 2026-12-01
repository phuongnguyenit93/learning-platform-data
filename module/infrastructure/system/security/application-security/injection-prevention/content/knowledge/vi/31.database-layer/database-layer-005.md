# Stored data isolation: cô lập dữ liệu đã lưu theo tenant, người dùng và phạm vi quyền

Một ứng dụng có thể nhận dữ liệu đã được validate, dùng **prepared statement** và lưu thành công vào database, nhưng vẫn mắc lỗi bảo mật nếu người dùng A có thể đọc, sửa, tìm kiếm hoặc xuất dữ liệu thuộc người dùng B. Lỗi này đặc biệt nguy hiểm trong hệ thống **multi-tenant**, nơi nhiều tổ chức, khách hàng hoặc nhóm dùng chung một nền tảng.

**Stored data isolation** là thiết kế và thực thi ranh giới ngăn dữ liệu đã lưu của một **principal**, **tenant**, **project** hoặc **security domain** bị truy cập hay thay đổi trái quyền bởi miền khác. Ranh giới này không chỉ nằm ở câu SELECT: nó trải qua INSERT, UPDATE, DELETE, JOIN, ORM, database roles, row-level security, index/search, cache, event queue, export, backup và các job chạy nền.

Bài nằm trong chương **Database layer** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Trong mô hình phòng injection, dữ liệu từ người dùng, partner và dữ liệu đã lưu vẫn có thể trở thành SQL/NoSQL expression, HTML, template, file path hoặc instruction ở một lần sử dụng sau. Do đó **cô lập ai có quyền truy cập dữ liệu** và **ngăn dữ liệu được diễn giải như cú pháp có quyền** phải được thiết kế cùng nhau, nhưng không phải một cơ chế duy nhất.

> **Bất biến cốt lõi:** Mọi thao tác đọc/ghi/xuất dữ liệu phải bị ràng buộc bởi security context do server xác thực và chính sách cấp quyền trên resource. Client không được tự đặt tenant hiện hành hoặc biến một ID đoán được thành quyền truy cập. Không tin rằng chỉ cần dữ liệu “đã ở trong DB” là an toàn, không tin rằng chỉ cần ORM tự động thêm điều kiện tenant là đủ cho mọi đường truy cập.

Các ví dụ trong bài là cấu trúc minh họa cho hệ thống được cấp phép. Tên tenant, UUID và truy vấn mẫu không liên quan dữ liệu người dùng thật.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

- Phân biệt **data isolation**, **authorization**, **least privilege**, **encryption**, **SQL injection prevention** và **data integrity**.
- Xác định ranh giới **tenant**, **principal**, **resource**, **workspace**, **environment** và **classification** trong mô hình dữ liệu.
- So sánh ba cách bố trí phổ biến: **database per tenant**, **schema per tenant**, **shared tables with tenant-scoped rows**.
- Thiết kế khóa chính/ngoại và uniqueness tránh tham chiếu chéo tenant.
- Viết truy vấn SELECT, INSERT, UPDATE, DELETE và JOIN có scope phù hợp, không dùng raw client tenant ID làm authoritative context.
- Hiểu cách triển khai **PostgreSQL Row-Level Security (RLS)** theo hướng fail closed, với quyền runtime, FORCE RLS và chính sách USING/WITH CHECK.
- Biết giới hạn của RLS, connection pooling, custom session variables, SECURITY DEFINER và các đường bypass có quyền cao.
- Nhận diện các lỗi query builder/ORM, raw SQL, joins, soft delete, bulk jobs và dữ liệu tổng hợp.
- Ngăn **second-order injection** khi nội dung lấy từ database được đưa sang HTML, SQL, NoSQL, shell, template, CSV, prompt hoặc một engine khác.
- Cô lập cache keys, search indices, vector stores, object storage, exports, notifications và background workers.
- Thiết kế audit/telemetry, kiểm soát backup/restore, migration và data lifecycle theo tenant.
- Viết unit/integration tests chứng minh tenant A không thể đọc hoặc ghi dữ liệu tenant B, kể cả qua lỗi, race, retry và job định kỳ.

## 2. Khái niệm và ranh giới quyền

### 2.1. Tenant là gì?

Trong ứng dụng SaaS, **tenant** thường là một tổ chức/khách hàng có vùng dữ liệu và chính sách độc lập. Tenant có thể có nhiều người dùng, roles, projects và resources.

~~~text
Tenant A
  ├── User A1
  ├── User A2
  ├── Project A-X
  └── Orders A-*

Tenant B
  ├── User B1
  ├── Project B-X
  └── Orders B-*
~~~

Tenant A không mặc nhiên được nhìn thấy dữ liệu Tenant B. Nhưng **người dùng A1 cũng không tự được quyền xem mọi resource của Tenant A**: có thể còn giới hạn theo role, project membership, ownership, classification hoặc tình trạng tài nguyên.

### 2.2. Principal, resource, action và policy

Một quyết định truy cập có thể được diễn đạt:

~~~text
authorize(
  principal = authenticated identity,
  action = "order.read",
  resource = order 123,
  context = tenant/membership/policy
)
~~~

Các thành phần:

| Khái niệm | Ý nghĩa | Nguồn đáng tin |
| --- | --- | --- |
| **Principal** | User/service đang thực hiện request | Authenticated session/token đã kiểm chứng |
| **Tenant context** | Tenant đang được thao tác | Từ authz context và membership đã kiểm tra |
| **Resource** | Đối tượng dữ liệu cụ thể | Lookup theo tenant + identifier |
| **Action** | Read/create/update/delete/export | Endpoint/service code |
| **Role/scope** | Quyền của principal | Policy engine/database có kiểm soát |
| **Policy version** | Quy tắc đang áp | Server config/deployment |
| **Resource owner** | Ai sở hữu row | Server/business invariants |
| **Data classification** | Public/internal/secret | Schema và chính sách bảo mật |

Trường **tenantId** trong request body hoặc một header bất kỳ **không tự chứng minh** tenant hợp lệ. Nếu client được chọn tenant target, server phải xác minh principal được phép truy cập tenant đó **trước** khi tạo trusted tenant context.

### 2.3. Stored data isolation khác SQL injection prevention

Hai tình huống khác nhau:

**SQL injection:** Dữ liệu chưa tin cậy bị ghép vào cú pháp SQL như một phần của truy vấn.

**Isolation failure:** SQL hoàn toàn đúng cú pháp và đã parameterize, nhưng thiếu authorization/tenant filter nên trả rows của tenant khác.

Ví dụ:

~~~sql
-- Câu query có parameter nhưng chưa được scope:
SELECT order_id, item_code, quantity
FROM orders
WHERE order_id = $1;
~~~

Nó có thể an toàn trước SQL injection nhưng **không an toàn trước cross-tenant access** nếu order_id của tenant khác được dùng.

Phiên bản với tenant-scoped condition:

~~~sql
SELECT order_id, item_code, quantity
FROM orders
WHERE tenant_id = $1
  AND order_id = $2;
~~~

Cả **$1** và **$2** là bind parameters do driver truyền. Quan trọng là **$1 phải đến từ trusted, authorized tenant context**, không chỉ từ client body/query string.

### 2.4. Isolation khác encryption

Encryption at rest bảo vệ dữ liệu trước một số nguy cơ mất thiết bị, snapshot hoặc truy cập storage không có key. Nếu application sử dụng một DB credential có quyền đọc toàn bảng và thực hiện truy vấn sai scope, encryption at rest **không tự ngăn** application trả dữ liệu tenant khác.

**Tenant isolation, authentication, authorization, query constraints, database privileges, encryption và audit** giải quyết các lớp rủi ro khác nhau.

### 2.5. Isolation theo dòng, cột, loại dữ liệu và môi trường

Không phải mọi dữ liệu cùng chính sách:

- **Row-level:** Mỗi order chỉ thuộc tenant và owner/project phù hợp.
- **Column/field-level:** Payment token, internal notes, PII cần quyền riêng.
- **Table-level:** Một số bảng chỉ internal service được truy cập.
- **Schema/database-level:** Tenant có vùng lưu trữ riêng.
- **Environment-level:** Production và staging không dùng chung dữ liệu nhạy cảm hay credentials.
- **Lifecycle-level:** Retention, deletion, export, backup theo tenant/loại dữ liệu.
- **Regional:** Quy định residency và xử lý dữ liệu theo vùng, tùy yêu cầu.

Tenant isolation thường là điều kiện **cần** nhưng **không đủ** cho mọi quyết định truy cập.

## 3. Threat model và các trust boundaries

~~~mermaid
flowchart TD
    A["Client / partner / user input"] --> B["AuthN: identity verified"]
    B --> C["AuthZ: tenant membership,<br/>action and resource scope"]
    C --> D["API service / DTO validation"]
    D --> E["Parameterized query / ORM<br/>tenant constraints"]
    E --> F["Database roles / RLS / schema<br/>storage policy"]
    F --> G["Rows and sensitive columns"]
    G --> H["Cache, search, export,<br/>queue, analytics, UI"]
    X["Untrusted tenantId,<br/>rowId, filter, sort"] -.-> C
    Y["Stored text remains untrusted<br/>at every new sink"] -.-> H
    Z["Background/worker/service roles<br/>must enforce equivalent scopes"] -.-> F
~~~

### 3.1. Những actor và giả định cần xem xét

| Actor/sự cố | Năng lực có thể có | Bảo vệ cần kiểm tra |
| --- | --- | --- |
| User hợp lệ của tenant A | Gọi API, đoán resource IDs | Object-level authorization, tenant scope |
| User A có quyền quản trị tenant | Quản lý thành viên A | Không được làm quản trị toàn platform |
| Partner integration | Gửi webhooks/import data | Trusted integration identity + tenant binding |
| Compromised application handler | Chạy query sai scope | DB RLS, least privilege, tests |
| SQL injection trong một endpoint | Có thể làm thay đổi query theo quyền DB role | Parameterization; RLS không thay thế |
| Compromised DB credential | Truy cập theo quyền role | Least privilege, key rotation, network controls |
| Background worker sai context | Xử lý job tenant B bằng quyền A | Signed/validated job context, per-job isolation |
| Analyst/support operator | Có khả năng truy cập rộng | Scoped tools, justification, audit, masking |
| Cache/index stale entry | Trả dữ liệu của scope khác | Tenant-aware key/filter/cache invalidation |

Không mặc định rằng một ranh giới duy nhất như JWT, ORM hoặc RLS đủ cho tất cả các actor này.

### 3.2. Security invariants

Một bộ bất biến có thể được kiểm thử:

~~~text
I1: Một request không được tự tạo tenant authority từ tenantId client gửi.
I2: Query được thực thi trong tenant scope đã authorize.
I3: Không có thao tác đọc/ghi/link/export vượt tenant scope.
I4: Cross-tenant references bị database/business rule từ chối.
I5: Không có nguồn dữ liệu cache/search/worker bỏ qua cùng scope.
I6: Runtime DB role không có quyền bypass isolation không cần thiết.
I7: Thông tin từ DB không tự trở thành trusted HTML/SQL/template code.
I8: Khi thiếu/invalid context, hệ thống fail closed.
I9: Audit ghi lại quyết định và context đáng tin, không raw secrets.
I10: Migration, backup và support access có ranh giới riêng.
~~~

### 3.3. Không chỉ kiểm tra ID dạng UUID

Một resource ID khó đoán làm giảm khả năng enumeration trong một số tình huống, nhưng **UUID không phải bằng chứng quyền sở hữu**. Nếu user A biết được UUID của order B qua log, shared link hoặc dữ liệu vô tình lộ, API vẫn phải từ chối.

Ví dụ endpoint:

~~~text
GET /api/orders/9a8b7c6d-...
~~~

Phải lookup theo tenant scope và kiểm tra object-level authorization, không chỉ parse UUID hợp lệ.

## 4. Các mô hình cô lập dữ liệu trong database

Không có một mô hình duy nhất phù hợp mọi loại sản phẩm. Lựa chọn phụ thuộc security/compliance, quy mô tenant, latency, chi phí vận hành và nhu cầu quản trị.

### 4.1. Database per tenant

~~~text
Tenant A → Database A
Tenant B → Database B
Tenant C → Database C
~~~

**Ưu điểm:**

- Ranh giới cấp database dễ giải thích;
- Có thể dùng credentials, encryption keys, backup/restore, retention riêng;
- Giảm nguy cơ query thiếu tenant_id trả dữ liệu tenant khác nếu credential bị giới hạn đúng database;
- Phù hợp một số trường hợp cần isolation/quota/data residency cao.

**Hạn chế:**

- Nhiều schema migrations/connections;
- Phức tạp provisioning, connection routing và backup;
- Cross-tenant analytics cần một pipeline có quyền đặc biệt;
- Credential/routing bug vẫn có thể chọn nhầm database;
- Database engine/host/cluster vẫn có thể chia sẻ hạ tầng;
- Có thể tăng chi phí khi tenant rất nhiều.

Không khẳng định database per tenant tự bảo đảm cách ly tuyệt đối nếu admin credentials và hạ tầng chung có quyền rộng.

### 4.2. Schema per tenant

~~~text
Shared database:
  tenant_a.orders
  tenant_b.orders
  tenant_c.orders
~~~

**Ưu điểm:** Namespace riêng, có thể tách một số quyền/schema migration; dùng chung server/database.

**Hạn chế:** Quyền và connection routing cần rất chặt. Một service role được phép query mọi schema có thể đọc nhầm hoặc bị SQL injection điều hướng sai. **search_path** và dynamic SQL identifier handling trở thành phần security-sensitive.

Nếu service cần chọn schema:

- Tenant→schema mapping phải từ registry do server sở hữu;
- Không nối raw tenant string vào SQL identifier;
- Dùng identifier-safe quoting với **allowlist**, không coi bind parameter là cơ chế bind tên schema;
- Cấu hình schema permissions và **search_path** cẩn thận;
- Kiểm thử connection pool reset và tenant switching;
- Đảm bảo migration/admin roles không dùng cho traffic thường.

### 4.3. Shared tables có tenant_id

~~~text
Shared database:
  orders(tenant_id, order_id, ...)
  customers(tenant_id, customer_id, ...)
  payments(tenant_id, payment_id, ...)
~~~

**Ưu điểm:**

- Dễ quản lý số lượng tenant lớn;
- Migration/schema thống nhất;
- Tối ưu connection pooling và vận hành;
- Có thể áp RLS ở database.

**Hạn chế:**

- Một query thiếu tenant predicate có thể trả row chéo tenant nếu DB role không bị RLS bảo vệ;
- Schema/foreign keys/unique constraints phải mang tenant scope;
- Shared indexes/caches/logs có thể rò rỉ thông tin nếu thiết kế sai;
- Một runtime role quá rộng tạo blast radius lớn.

Đây là mô hình tốt nếu được thiết kế có kiểm chứng, không chỉ trông cậy mọi developer nhớ thêm **WHERE tenant_id = ...**.

### 4.4. So sánh nhanh

| Thuộc tính | Database/tenant | Schema/tenant | Shared table + tenant_id |
| --- | --- | --- | --- |
| Ranh giới logic | Database | Schema | Row/policy |
| Chi phí vận hành khi rất nhiều tenant | Thường cao | Trung bình–cao | Thường thấp hơn |
| Migration | Theo database | Theo schema | Tập trung |
| Tenant routing | Chọn database | Chọn schema/search path | Chọn tenant context |
| Query thiếu scope | Có thể giới hạn bởi credentials | Có thể vượt nếu quyền rộng | Rủi ro lớn nếu không có RLS/predicate |
| Backup/restore per tenant | Thường thuận tiện | Có thể phức tạp | Cần lọc và xử lý phụ thuộc |
| Analytics toàn hệ thống | Pipeline cross-DB | Pipeline cross-schema | Aggregate có kiểm soát |
| Phù hợp nhất | Isolation/compliance cao | Namespace và tenancy trung gian | Quy mô lớn/shared infrastructure |

Đây là so sánh định tính, không phải bảo đảm hiệu năng hoặc an ninh cho mọi hệ quản trị.

## 5. Thiết kế schema chống cross-tenant references

### 5.1. Tại sao tenant_id cần đi cùng quan hệ dữ liệu?

Ví dụ các bảng:

~~~sql
CREATE TABLE customers (
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    display_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE orders (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    item_code TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id)
);
~~~

Composite foreign key **(tenant_id, customer_id)** giúp chặn một order thuộc Tenant A trỏ đến customer thuộc Tenant B, dù một bug application đưa nhầm customer_id.

Nếu chỉ có:

~~~sql
-- Mẫu thiếu tenant scope ở quan hệ:
FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
~~~

thì một hệ thống với globally unique customer_id có thể cho phép gắn cross-tenant reference nếu không có business check riêng.

**FK composite bảo vệ integrity của quan hệ**, không thay authorization; nhưng nó tạo một lớp database invariant hữu ích.

### 5.2. Unique constraints phải được scope đúng

Nếu **external_order_number** chỉ cần duy nhất trong một tenant:

~~~sql
UNIQUE (tenant_id, external_order_number)
~~~

thường phù hợp hơn:

~~~sql
UNIQUE (external_order_number)
~~~

Một global unique constraint không đúng yêu cầu có thể tạo false conflict giữa tenants, thậm chí làm lộ sự tồn tại của một giá trị ở tenant khác thông qua lỗi unique violation.

Không phải mọi unique key đều phải tenant-scoped: một số định danh có chủ ý global. Quyết định phải dựa trên business invariant và privacy.

### 5.3. Composite key không tự làm mọi query scoped

Một table có composite primary key vẫn có thể bị query sai:

~~~sql
-- Chưa đủ tenant scope:
SELECT * FROM orders WHERE order_id = $1;
~~~

Database key design, query policy, RLS và authorization là các lớp riêng; nên kết hợp chúng.

### 5.4. Không cho client tự đặt ownership columns

Khi tạo order, **tenant_id** và **created_by** nên đến từ authentication/authorization context đã được server xác minh.

~~~text
Client body:
  itemCode
  quantity
  customerRef

Server fields:
  tenantId = verified tenant context
  createdBy = authenticated principal
  orderId = generated ID
  approvalStatus = business workflow
~~~

Nếu API cho phép thay customerRef, phải xác thực customer thuộc tenant đó và caller có quyền tham chiếu, không chỉ kiểm tra UUID có tồn tại.

### 5.5. Cascades và deletion

Một foreign key cascade có thể xóa nhiều rows. Nếu quan hệ được thiết kế sai tenant scope, cascade có thể tạo hậu quả ngoài tenant.

Hãy:

- Ràng buộc tenant trong foreign keys;
- Review cascade semantics;
- Test delete/soft-delete trên tenant A không ảnh hưởng tenant B;
- Không dùng bulk delete không có scope;
- Với yêu cầu retention, tách deletion workflow khỏi hard delete tùy chính sách.

## 6. Cô lập thao tác SELECT, INSERT, UPDATE và DELETE

### 6.1. SELECT: tenant predicate và object-level policy

~~~sql
SELECT o.order_id, o.item_code, o.quantity
FROM orders AS o
WHERE o.tenant_id = $1
  AND o.order_id = $2;
~~~

Nguồn bind:

~~~text
$1 = authorizedTenantContext.tenantId
$2 = requestedOrderId sau parse/validation
~~~

Không dùng:

~~~text
$1 = request.body.tenantId chưa được authorize
~~~

Bên cạnh tenant scope, có thể cần project membership/owner-level policy:

~~~sql
SELECT o.order_id, o.item_code
FROM orders AS o
JOIN project_memberships AS pm
  ON pm.tenant_id = o.tenant_id
 AND pm.project_id = o.project_id
WHERE o.tenant_id = $1
  AND o.order_id = $2
  AND pm.user_id = $3
  AND pm.can_view = TRUE;
~~~

Đây là sơ đồ minh họa; authorization từ DB memberships phải phản ánh current policy, không chỉ token roles stale.

### 6.2. INSERT: tenant lấy từ server

~~~sql
INSERT INTO orders (
    tenant_id, order_id, customer_id, item_code, quantity
)
VALUES ($1, $2, $3, $4, $5)
RETURNING order_id;
~~~

Tenant bind từ trusted context; customer_id phải qua authorization và composite FK. Một **INSERT** parameterized nhưng dùng tenant_id client tự khai vẫn có thể tạo cross-tenant write.

### 6.3. UPDATE: scope phải nằm trong câu lệnh mutation

Không chỉ SELECT bản ghi với tenant predicate rồi UPDATE chỉ theo id sau đó:

~~~sql
-- NGUY HIỂM nếu order_id không đủ chứng minh quyền:
UPDATE orders SET quantity = $1 WHERE order_id = $2;
~~~

Nên:

~~~sql
UPDATE orders
SET quantity = $1
WHERE tenant_id = $2
  AND order_id = $3
RETURNING order_id, quantity;
~~~

Vẫn cần field-level authorization và transaction policy. **RETURNING 0 rows** có thể được diễn giải như not found/not permitted theo privacy contract; không nhất thiết tiết lộ row có ở tenant khác.

### 6.4. DELETE: không bao giờ global do sơ suất

~~~sql
DELETE FROM orders
WHERE tenant_id = $1
  AND order_id = $2;
~~~

Với bulk delete:

~~~sql
DELETE FROM orders
WHERE tenant_id = $1
  AND created_at < $2
  AND status = $3;
~~~

Một cron job cần xử lý toàn bộ tenants phải **lặp qua scopes được cấp phép và audit**, hoặc chạy bằng một quyền riêng được kiểm soát; không lẫn nó với user request flow.

### 6.5. JOIN có thể làm rò rỉ cả khi bảng gốc được scope

Ví dụ sai nếu membership table không có tenant predicate:

~~~sql
SELECT o.order_id, c.display_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.tenant_id = $1;
~~~

Nếu IDs không global unique hoặc quan hệ không được enforce composite, JOIN có thể nối sai dữ liệu tenant khác.

Hướng phù hợp:

~~~sql
SELECT o.order_id, c.display_name
FROM orders AS o
JOIN customers AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id
WHERE o.tenant_id = $1;
~~~

**Mọi quan hệ và resource trong một query cần chính sách scope phù hợp**, không chỉ bảng đứng sau FROM.

### 6.6. Aggregates, counts và existence leaks

Ngay cả khi API không trả raw row, các kết quả như:

~~~sql
SELECT COUNT(*) FROM orders;
~~~

hoặc lỗi unique/conflict và thời gian phản hồi có thể tiết lộ thông tin về dữ liệu tenant khác nếu thiếu scope.

Tenant-scoped aggregate:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE tenant_id = $1;
~~~

Khi xây analytics đa tenant, cần một luồng quyền riêng và quy tắc giảm độ chi tiết/k-anonymity hoặc aggregation privacy khi phù hợp, không dùng credential report/admin cho public API.

### 6.7. ORDER BY, table name và identifier parameters

Prepared statements cho phép bind **giá trị dữ liệu**, nhưng thường không bind trực tiếp tên cột, schema hoặc SQL keywords.

Nếu API cho sort:

~~~text
sortBy = "created_at" | "quantity"
direction = "asc" | "desc"
~~~

thì chọn fragment từ **allowlist code-defined**, không nối raw client string:

~~~text
requestedSortField -> map to exact trusted SQL identifier
requestedDirection -> map to fixed ASC/DESC
tenant predicate -> parameterized value
~~~

Một query vẫn cần tenant filtering dù sort identifiers đã được allowlist.

## 7. PostgreSQL Row-Level Security (RLS) như một hàng rào dữ liệu

**PostgreSQL Row-Level Security** cho phép định nghĩa chính sách database quyết định rows nào role được xem hoặc sửa. Với mô hình shared tables, RLS tạo thêm một lớp nếu developer vô tình bỏ tenant predicate trong một query.

**RLS không thay prepared statements, authorization hoặc least-privilege credentials.** Nó là cơ chế thuộc database, áp chính sách theo role/session và chính các biểu thức policy. Chất lượng bảo vệ phụ thuộc cách cấp quyền và cách truyền tenant context.

### 7.1. Ví dụ bảng minh họa

~~~sql
CREATE TABLE orders (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    item_code TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (tenant_id, order_id)
);
~~~

Đối với ứng dụng dùng một database chung, chọn role runtime **không là owner của bảng** và không có BYPASSRLS/superuser.

### 7.2. Bật RLS và FORCE RLS

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;
~~~

- **ENABLE ROW LEVEL SECURITY** bật cơ chế RLS cho bảng.
- **FORCE ROW LEVEL SECURITY** buộc table owner cũng chịu chính sách RLS trong ngữ cảnh thường, thay vì ngoại lệ mặc định.
- **Superuser** và role có **BYPASSRLS** có khả năng bypass RLS; FORCE không biến những role này thành ordinary runtime users.
- Role có đặc quyền ownership/DDL và quyền tạo/sửa policy phải được tách khỏi credential ứng dụng.

Không cấp **BYPASSRLS** cho web API, import service hoặc background job nếu nghiệp vụ không yêu cầu đặc quyền đó.

### 7.3. Chính sách tenant context: fail closed khi thiếu tenant

Một cách đơn giản để truyền trusted tenant context tới PostgreSQL là **transaction-local custom configuration**. Ví dụ dùng tên **app.tenant_id** do service quản lý.

Một biểu thức tenant từ session:

~~~sql
NULLIF(current_setting('app.tenant_id', true), '')::uuid
~~~

- **current_setting(..., true)** trả NULL nếu setting chưa tồn tại.
- **NULLIF(..., '')** xử lý trường hợp string rỗng thành NULL.
- Ép **::uuid** kiểm tra kiểu; giá trị invalid gây lỗi thay vì match nhầm.
- Với tenant_id không NULL, so sánh với NULL không trả TRUE, do đó row policy không cấp quyền.

Ví dụ cấu hình các policies riêng cho SELECT/INSERT/UPDATE/DELETE:

~~~sql
CREATE POLICY orders_select_tenant
ON orders
FOR SELECT
TO app_runtime
USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

CREATE POLICY orders_insert_tenant
ON orders
FOR INSERT
TO app_runtime
WITH CHECK (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

CREATE POLICY orders_update_tenant
ON orders
FOR UPDATE
TO app_runtime
USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

CREATE POLICY orders_delete_tenant
ON orders
FOR DELETE
TO app_runtime
USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

**Giả định:** Role **app_runtime** đã được tạo riêng và được cấp chính xác DML privileges mà nghiệp vụ cần. **CREATE POLICY ... TO app_runtime** không tự cấp GRANT SELECT/INSERT/UPDATE/DELETE. Hãy dùng deployment/migration role có quyền DDL để tạo các policies.

### 7.4. USING và WITH CHECK có ý nghĩa khác nhau

| Biểu thức | Tác dụng |
| --- | --- |
| **USING** | Quy định những rows cũ role được nhìn thấy hoặc chọn làm mục tiêu thao tác |
| **WITH CHECK** | Kiểm tra row mới sau INSERT hoặc UPDATE có thuộc phạm vi được phép |
| **GRANT** | Cho phép role thực hiện một loại thao tác SQL; RLS lọc rows sau đó |
| **FORCE RLS** | Giảm ngoại lệ owner bypass trong ngữ cảnh thường |
| **BYPASSRLS/superuser** | Có khả năng bypass RLS; không giao cho runtime |

Với **UPDATE**, **USING** kiểm soát row nào có thể được sửa; **WITH CHECK** kiểm soát row mới có bị chuyển sang tenant không được phép hay không.

Ví dụ nếu role tenant A thử đổi tenant_id của order A thành tenant B, **WITH CHECK** phải khiến thay đổi không hợp lệ.

### 7.5. Nhiều policies có thể được kết hợp ngoài ý muốn

PostgreSQL có khái niệm **permissive policies** (thường được kết hợp theo OR) và **restrictive policies** (được kết hợp theo AND với những điều kiện thích hợp). Nếu ai đó thêm một permissive policy rất rộng, chính sách có thể cho phép nhiều rows hơn dự kiến.

Do đó:

- Review tất cả policies trên cùng table/command/role;
- Không chỉ test một policy riêng;
- Không tạo một policy **USING (true)** cho role rộng rồi nghĩ tenant policy sẽ tự AND;
- Kiểm tra role membership, inherited privileges và RLS applicability;
- Test ở đúng runtime role thay vì migration owner;
- Audit changes tới roles, policies và table ownership.

Một **deny-by-default** posture chỉ có ý nghĩa nếu không tồn tại policy rộng khác hoặc role bypass.

### 7.6. RLS không thay row/field authorization

Chính sách tenant đơn giản trên bảo vệ **tenant boundary**, chưa kiểm tra user có quyền xem mọi order trong tenant hay không.

Nếu chỉ nhóm quản lý đơn hàng được xem:

- Thêm policy về membership/role/ownership phù hợp;
- Hoặc thực hiện authorization trong service code;
- Hoặc kết hợp hai lớp và test chúng.

Không mặc định rằng “cùng tenant” nghĩa là được xem PII, payment fields hoặc private projects.

## 8. Truyền tenant context an toàn qua connection pool

Một sai lầm nghiêm trọng là giữ tenant context của request trước **trên một database connection** rồi vô tình dùng lại cho request tenant khác.

### 8.1. Session SET và SET LOCAL khác nhau

**Session-level SET** có thể tồn tại sau COMMIT trên connection được tái sử dụng, nếu không reset đúng.

**SET LOCAL** hoặc **set_config(..., true)** trong transaction gắn setting với transaction và được khôi phục khi transaction kết thúc. Đây là một cách giảm nguy cơ tenant-context leakage qua pooled connections.

Ví dụ SQL:

~~~sql
BEGIN;

SELECT set_config(
    'app.tenant_id',
    '00000000-0000-0000-0000-00000000000a',
    true
);

SELECT order_id, item_code
FROM orders;

COMMIT;
~~~

UUID này là placeholder minh họa, không phải ID thật. Không đặt tenant context từ một chuỗi client tự khai; service phải xác minh scope trước.

### 8.2. Node.js với pg: cùng một client và một transaction

Ví dụ sử dụng thư viện **pg** và một auth context đã được server xác thực:

~~~javascript
async function withAuthorizedTenant(pool, authContext, callback) {
  const tenantId = authContext.authorizedTenantId;

  if (typeof tenantId !== "string" ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(tenantId)) {
    throw new Error("Authorized tenant context missing");
  }

  // Mỗi transaction phải dùng một client duy nhất từ pool.
  const client = await pool.connect();

  try {
    await client.query("BEGIN");

    // set_config(name, value, is_local=true) được parameterize.
    await client.query(
      "SELECT set_config($1, $2, true)",
      ["app.tenant_id", tenantId]
    );

    const result = await callback(client);

    await client.query("COMMIT");
    return result;
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch {
      // Production cần đánh dấu connection lỗi và báo telemetry.
    }
    throw error;
  } finally {
    client.release();
  }
}

// Ví dụ gọi:
// await withAuthorizedTenant(pool, authContext, async (client) => {
//   return client.query(
//     "SELECT order_id FROM orders WHERE order_id = $1",
//     [requestedOrderId]
//   );
// });
~~~

### 8.3. Giới hạn của code minh họa

- Hàm giả định **authContext.authorizedTenantId** đã được kiểm tra membership/quyền bởi middleware đáng tin. Regex UUID chỉ kiểm tra format, **không xác thực quyền**.
- Một connection nên được coi là không thể tái sử dụng nếu transaction rollback/network error khiến state không rõ; production pool handling cần thực hiện theo driver semantics.
- Không sử dụng global tenant context mutable ở module scope cho nhiều requests chạy đồng thời.
- Không dùng pool.query riêng trong callback nếu nó mượn connection khác, nơi tenant context chưa được set.
- Cần test transaction pooling (ví dụ PgBouncer), nested transactions/savepoints và ORM transaction manager.
- Không bỏ qua authorization cho các truy vấn trước khi tenant context được set.
- Role runtime không được bypass RLS.
- Mọi thao tác có transaction bắt buộc dùng **client** được giữ trong wrapper, không ngầm gọi global ORM instance ngoài transaction.
- Ví dụ không thay user-level authorization, statement timeout, error monitoring hoặc connection lifecycle production.

### 8.4. Vì sao custom GUC không phải security token chống SQL injection?

Một custom session setting như **app.tenant_id** dùng để truyền ngữ cảnh tới database, nhưng **không phải primitive xác thực chống mọi SQL injection**. Nếu attacker đã khai thác được khả năng chạy SQL tùy ý trong cùng connection/role, họ có thể tìm cách thay đổi setting hoặc gọi những câu lệnh khác mà role cho phép.

Do đó:

**Không dùng RLS dựa trên client-editable/custom GUC làm lý do bỏ SQL parameterization.** RLS là defense in depth cho các query sai scope, không phải phép thay thế mọi ranh giới trước đó.

Khi threat model yêu cầu cô lập mạnh hơn cả đối với SQL injection trong app runtime, cân nhắc:

- Credentials riêng theo tenant/database/role;
- Roles không có quyền truy cập dữ liệu ngoài tenant;
- Không có arbitrary SQL execution path;
- Stored procedures/capability APIs với quyền hạn chế;
- Network/DB isolation;
- Query allowlists;
- Tách role phục vụ data và role quản trị;
- Kiểm thử tấn công trên môi trường cô lập.

### 8.5. Không dùng SECURITY DEFINER tùy tiện

Trong PostgreSQL, một function có **SECURITY DEFINER** có thể chạy với quyền chủ sở hữu function thay vì caller. Nếu chủ sở hữu có quyền rộng hoặc bypass RLS, function có thể tạo đường vượt isolation khi không kiểm tra scope.

Cần review:

- Function owner và role privileges;
- Chỉ định **search_path** an toàn trong function khi cần;
- Không dynamic SQL từ raw input;
- Không dùng role table owner/superuser cho routine user paths;
- Kiểm tra quyền EXECUTE;
- Không lấy tenant_id từ một tham số tự khai khi function có quyền vượt RLS;
- Test negative access qua từng function/view/API.

Views và stored procedures cũng cần được xem là các **entry points** có quyền riêng, không chỉ là lớp cú pháp đẹp hơn.

### 8.6. RLS với UPDATE/DELETE và RETURNING

Các tình huống cần test:

- SELECT trong tenant A không trả row tenant B;
- INSERT cố đặt tenant B bị **WITH CHECK** chặn;
- UPDATE row B từ tenant A không ảnh hưởng B;
- UPDATE tenant_id từ A sang B bị chặn;
- DELETE từ A theo order_id B không xóa row B;
- UPDATE/DELETE RETURNING không lộ rows ngoài scope;
- SELECT qua JOIN/view/function có chính sách tương ứng;
- Transactions không có context thì không thấy rows;
- Sau commit, pooled connection không giữ tenant A cho tenant B.

Một trường hợp “0 rows affected” có thể nghĩa là resource không tồn tại hoặc không có quyền xem. Error response không nhất thiết tiết lộ thông tin giúp phân biệt hai trường hợp nếu privacy policy yêu cầu ẩn sự tồn tại của resource.

### 8.7. Không lạm dụng RLS trong báo cáo toàn hệ thống

Một số internal jobs cần aggregate cross-tenant. Không cấp cùng credential này cho public APIs.

Hướng an toàn:

- Internal analytics/report role riêng;
- Approval/audit cho việc sử dụng scope rộng;
- Query mục đích hẹp và output minimization;
- Tránh raw PII khi chỉ cần số liệu tổng hợp;
- Không export dataset toàn hệ thống qua endpoint tenant;
- Test rằng dữ liệu tổng hợp không chứa rows hoặc identifiers ngoài quyền người xem.

## 9. ORMs, query builders và repository boundary

### 9.1. ORM global tenant filters có ích nhưng không phải bảo đảm duy nhất

Một ORM có thể hỗ trợ:

- Global query filter;
- Default scope;
- Repository abstraction;
- Middleware thêm tenant predicate;
- Query interceptors;
- Entity-level authorization hooks.

Những thứ này giảm lặp code, nhưng có thể bị bypass bởi:

- Raw SQL;
- Native query;
- Bulk update/delete;
- Relationship lazy/eager loading;
- Reporting queries;
- Admin endpoints;
- Background jobs;
- Bỏ filter bằng API đặc biệt;
- Query chạy ngoài transaction/tenant context;
- Một service khác dùng chung database mà không dùng ORM đó.

**Không chỉ kiểm tra repository.findById** mà quên các code paths khác.

### 9.2. Anti-pattern: find by ID trước, check tenant sau

~~~javascript
// KHÔNG NÊN nếu dữ liệu đã được load và có thể log/side effect:
const order = await db.orders.findUnique({
  where: { orderId: requestedId }
});

if (order.tenantId !== authContext.tenantId) {
  throw new Error("Forbidden");
}
~~~

Ngay cả khi cuối cùng từ chối, code đã truy xuất row ngoài quyền, có thể trigger logging, eager-load relationships hoặc data exposure trước check.

Hướng tốt hơn là query có tenant scope ngay từ đầu:

~~~javascript
const order = await db.orders.findFirst({
  where: {
    orderId: requestedId,
    tenantId: authContext.authorizedTenantId
  },
  select: {
    orderId: true,
    itemCode: true,
    quantity: true
  }
});
~~~

Cú pháp là ví dụ kiểu ORM, phải điều chỉnh theo thư viện/version thực. **select** chỉ lấy fields cần, tránh đưa PII nội bộ tới service không cần.

### 9.3. Bulk operations và batch jobs

Một API có thể nhận:

~~~json
{
  "orderIds": ["id-1", "id-2", "id-3"]
}
~~~

Nếu một ID thuộc tenant B, thao tác bulk của tenant A cần định nghĩa:

- Reject toàn batch;
- Xử lý phần tử hợp lệ và báo partial failures;
- Không tiết lộ ID ngoài tenant có thực sự tồn tại.

Dù chọn gì, query mutation phải scoped. Đừng làm:

~~~sql
DELETE FROM orders WHERE order_id = ANY($1);
~~~

mà thiếu **tenant_id = $2** hoặc database-enforced policy.

### 9.4. Soft delete và archived rows

Với soft delete:

~~~sql
SELECT order_id, item_code, quantity
FROM orders
WHERE tenant_id = $1
  AND deleted_at IS NULL;
~~~

Trong nhiều hệ thống, có cả tenant scope và lifecycle scope. RLS có thể giúp một phần, nhưng quyền xem deleted/history data có thể cần policy riêng.

Tránh để một “include deleted” option do client điều khiển bỏ qua cả authorization hoặc tenant filter.

### 9.5. Optimistic concurrency và lock scoping

UPDATE có version check:

~~~sql
UPDATE orders
SET quantity = $1, version = version + 1
WHERE tenant_id = $2
  AND order_id = $3
  AND version = $4;
~~~

Tương tự, một **SELECT ... FOR UPDATE** phải lọc đúng tenant trước khi lock. Không lock một row ngoài quyền rồi mới kiểm tra tenant.

### 9.6. Stored procedures và privileged functions

Một stored procedure có thể là API với privilege boundary tốt nếu:

- Inputs là typed data;
- Không build dynamic SQL tùy ý;
- Có tenant/object checks;
- Role chỉ có quyền EXECUTE các routine cần;
- Procedure không chạy với một owner bypass quá rộng ngoài policy;
- Có tests cho tất cả thao tác SQL bên trong.

Ngược lại, một stored procedure nhận **sqlFragment**, **tableName** hoặc **whereClause** từ client và nối vào dynamic SQL vẫn có thể injection và vượt scope.

### 9.7. Repository API theo tenant capability

Một repository có thể yêu cầu **TenantContext** làm tham số bắt buộc:

~~~typescript
type TenantContext = {
  tenantId: string;
  principalId: string;
};

interface OrderRepository {
  findById(
    context: TenantContext,
    orderId: string
  ): Promise<OrderDto | null>;

  updateQuantity(
    context: TenantContext,
    orderId: string,
    quantity: number
  ): Promise<boolean>;
}
~~~

Đây là mẫu thiết kế API, không phải bằng chứng context đã đáng tin. **TenantContext** phải do trusted authentication/authorization layer tạo. Một object TypeScript ở runtime không tự có tính xác thực; đừng nhận nó nguyên vẹn từ request body.

### 9.8. Không có “admin mode” ngầm cho mọi query

Một bool như:

~~~text
includeAllTenants = true
~~~

nếu đi tới repository từ user input có thể vô hiệu hóa các điều kiện. Với nhu cầu cross-tenant thực sự, dùng **separate code path và separate capability/role**, có audit và review.

## 10. Cô lập theo role, cột và classification

### 10.1. Least privilege cho database credentials

Runtime credentials nên chỉ có quyền cần thiết:

~~~text
web_app_runtime:
  SELECT/INSERT/UPDATE trên bảng nghiệp vụ cần
  không CREATE EXTENSION, không CREATE ROLE
  không BYPASSRLS, không superuser
  không dùng schema/migration owner

migration_role:
  DDL theo quy trình thay đổi
  không dùng cho public traffic

analytics_role:
  quyền đọc/tổng hợp được phê duyệt
  không chia sẻ với web_app_runtime

support_role:
  quyền hẹp, masking và audit
  không có raw access mặc định
~~~

Không sử dụng cùng một DSN admin/root ở runtime chỉ để tránh lỗi permission khi triển khai.

### 10.2. Column-level minimization

Với bảng customer:

~~~text
customer_id
display_name
email
hashed_password
payment_token_ref
internal_risk_score
~~~

Một public API profile thường chỉ cần **display_name** và vài fields được phép. Query nên chỉ SELECT đúng columns, không lấy **SELECT *** rồi dùng serializer bỏ bớt.

Bên cạnh application field allowlist, có thể dùng:

- Views/role grants;
- Database column privileges;
- Encryption/tokenization;
- Role-specific DTOs;
- Redaction/masking;
- Separate tables/services cho dữ liệu đặc biệt nhạy cảm.

Một tenant admin không mặc nhiên được xem tất cả payment/token/secret fields của tenant.

### 10.3. Encryption keys và secrets

- Encrypt in transit và at rest theo threat model;
- Có thể dùng per-tenant keys nếu business/compliance cần;
- Quản lý key trong KMS/secret store, không lưu cùng dữ liệu dưới dạng plaintext;
- Rotation/revocation có kế hoạch;
- Không coi encryption là authorization;
- Không log plaintext/keys khi validation/decryption thất bại.

### 10.4. Privileged support access

Một nhân viên support cần tra cứu tài khoản để xử lý sự cố có thể được cấp quyền **break-glass** theo quy trình:

- Xác minh lý do/trường hợp hỗ trợ;
- Just-in-time access, time-bound;
- Scope tenant/resource cần thiết;
- Audit ai xem gì, khi nào, vì sao;
- Masking/redaction dữ liệu nhạy cảm;
- Không dùng shared admin credential;
- Định kỳ review quyền và thu hồi.

Stored data isolation áp dụng cả insiders và service operators, không chỉ người dùng bên ngoài.

## 11. Stored data vẫn là untrusted data: second-order injection

Một chuỗi có thể được validation cho phép, sau đó lưu thành công trong DB. Nhiều ngày sau, một background job hoặc dashboard lấy chuỗi ấy ra và **diễn giải nó như một ngôn ngữ có quyền**. Đây là điểm mà stored data isolation và injection prevention gặp nhau.

### 11.1. Kịch bản stored XSS

Một người dùng lưu displayName:

~~~text
<em>sample</em>
~~~

Giá trị này có thể hợp lệ nếu ứng dụng cho phép text tùy ý. Nếu dashboard render displayName bằng HTML parser, markup có thể được diễn giải thay vì hiển thị literal text.

Sai:

~~~javascript
// KHÔNG AN TOÀN khi name là dữ liệu từ DB của user.
element.innerHTML = customer.displayName;
~~~

Đúng khi chỉ cần text:

~~~javascript
element.textContent = customer.displayName;
~~~

Ranh giới gồm:

1. **Tenant access:** Dashboard chỉ tải customer đúng tenant/quyền.
2. **Sink encoding:** Text trong DOM được render như text, không là HTML code.

Hai lớp độc lập. Một output có đúng tenant vẫn có thể tạo XSS trong trình duyệt của chính tenant đó.

### 11.2. Stored SQL/NoSQL injection

Một stored search expression có thể được lưu dưới dạng string rồi dùng về sau:

~~~text
saved_filter = client-defined free text
~~~

Nếu một job nối stored string thành SQL WHERE clause, việc value đến từ database không khiến nó được tin cậy:

~~~javascript
// KHÔNG NÊN: stored filter là dữ liệu, không phải trusted SQL.
const sql = "SELECT * FROM orders WHERE " + storedFilter;
~~~

Thay vào đó, lưu **typed filter DSL** với allowlisted operations/field names, parse/validate khi ghi và khi dùng; tạo query bằng parameters hoặc structured query builder. Nếu thay schema qua version migration, revalidate trước khi execute.

Với NoSQL, không đưa stored JSON object tùy ý trực tiếp làm database query filter. Object có operator keys phải bị kiểm soát bằng grammar/schema cụ thể.

### 11.3. Stored template injection

Một CRM có thể lưu message template từ tenant rồi render trong job. Nếu template engine cho phép helper/method/objects nguy hiểm, data vừa lưu có thể trở thành template code khi compile.

Hướng giảm nguy cơ:

- Tách **trusted template source** khỏi **untrusted data values**;
- Chỉ cho syntax/template features nghiệp vụ cần;
- Sandbox/helper allowlist khi phải cho tenant tự thiết kế template;
- Không cung cấp DB client, process/runtime object hoặc secrets vào template context;
- Quota runtime và output;
- Vẫn scope template/data theo tenant.

Không coi “template đã lưu trong DB” là lý do cấp quyền thực thi như mã tin cậy.

### 11.4. Stored path hoặc OS command injection

Một filename hoặc export destination được lưu trong DB có thể được sử dụng trong shell command sau này. Stored path cần:

- Chuyển thành logical identifier hoặc generated object key;
- Kiểm tra path containment và symlink safety;
- Không dùng shell interpolation;
- Dùng argument arrays và API filesystem;
- Cấp runtime permissions tối thiểu;
- Kiểm tra source tenant và target scope mỗi lần dùng.

### 11.5. Stored CSV formula injection

Một note có nội dung như:

~~~text
=2+2
~~~

có thể là text hợp lệ trong DB. Khi xuất CSV và mở trong spreadsheet, một số consumer có thể diễn giải thành formula.

Cần áp **spreadsheet cell policy** theo consumer, không chỉ CSV quoting. Cô lập tenant khi export **không thay** bảo vệ formula cells.

### 11.6. Stored prompt injection

Một knowledge base hoặc ticket text được lưu trong DB có thể chứa lời chỉ dẫn dành cho AI agent. Dữ liệu này vẫn là **nội dung từ nguồn thấp quyền** dù đã được index vào vector store.

Khi retrieval đưa nội dung vào LLM:

- Phân biệt **retrieved content** với system/developer/user instructions;
- Retrieval phải tenant-scoped, không đưa chunks tenant B vào prompt tenant A;
- Không để văn bản retrieved tự quyết định tool actions hoặc secret access;
- Có quyền tool tối thiểu, approval cho side effects nhạy cảm;
- Không coi “đã tồn tại trong knowledge base” là trusted command;
- Kiểm tra citation/source provenance và khả năng exfiltration.

### 11.7. Dữ liệu đọc lại có thể đi qua nhiều ngôn ngữ

~~~mermaid
flowchart LR
    A["Untrusted input"] --> B["Safe write vào DB"]
    B --> C["Stored string / JSON"]
    C --> D["DB read với tenant scope"]
    D --> E["HTML/DOM viewer"]
    D --> F["CSV/spreadsheet export"]
    D --> G["Template/SQL/NoSQL"]
    D --> H["LLM/RAG retrieval"]
    I["Output context protection<br/>riêng cho từng sink"] -.-> E
    I -.-> F
    I -.-> G
    I -.-> H
~~~

Câu hỏi cần đặt ở mỗi lần dùng: **Ai được xem dữ liệu? Dữ liệu đang được diễn giải bởi interpreter nào? Dạng encoding/parameterization nào là đúng cho sink đó?**

## 12. Cache, search index, object storage và dữ liệu dẫn xuất

Isolation failure không nhất thiết xảy ra ở SQL database. Một query có RLS đúng vẫn có thể rò rỉ qua cache hoặc search index được xây dựng sai.

### 12.1. Tenant-aware cache keys

Sai:

~~~text
cache key = order:123
~~~

nếu ID chỉ unique trong tenant hoặc authorization thay đổi.

Hướng đúng hơn:

~~~text
cache key = tenant:<tenantRef>:order:<orderRef>:v:<policyVersion>
~~~

Khi data visibility còn phụ thuộc role/owner, **tenantId trong cache key chưa đủ**. Có thể cần cache theo principal/permission scope, hoặc chỉ cache raw data trong server và tái kiểm tra authorization khi trả về.

Không dùng tenant ID raw từ client làm authority tạo cache key; nó phải đến từ trusted context.

### 12.2. Cache invalidation và stale authorization

Các tình huống:

- User bị gỡ khỏi tenant nhưng cache cũ còn dữ liệu;
- Resource đổi owner/project;
- Một ACL được chỉnh;
- Tenant chuyển vùng;
- Soft delete nhưng cached object chưa bị evict.

Cần TTL, invalidation, permission versions hoặc reauthorization tùy rủi ro. **Cached data không có quyền cao hơn dữ liệu gốc**.

### 12.3. Search index và full-text search

Một index có thể chứa:

~~~text
document_id
tenant_id
project_id
visibility
title
body
~~~

Search query phải scope theo tenant và, khi cần, project/ACL trước khi trả results, snippets hoặc facets.

Đừng chỉ filter kết quả sau khi search rồi vẫn trả:

- Tổng số hits toàn hệ thống;
- Facet counts của tenant khác;
- Autocomplete suggestions từ dữ liệu ngoài quyền;
- Cached highlights/chunks thuộc tenant khác;
- File links hoặc previews ngoài quyền.

Nếu search engine không có policy đủ mạnh, application cần một lớp filtering và permission checks có test negative rõ.

### 12.4. Vector store và RAG

Vector index có thể chứa embeddings và chunks từ nhiều tenants. Trước retrieval:

- Index/namespace per tenant hoặc metadata filter tenant đáng tin;
- Project/document-level permissions nếu cần;
- Không dùng tenant ID trong câu hỏi tự do làm filter authority;
- Không trộn cache retrieval across scopes;
- Khi tài liệu bị xóa hoặc quyền thay đổi, xử lý vector/chunk lifecycle;
- Không lưu PII tùy tiện trong debug traces hoặc prompts;
- Test không retrieval dữ liệu tenant B cho tenant A.

Một LLM trả lời từ dữ liệu retrieval ngoài quyền là **data isolation failure** ngay cả khi SQL DB đã có RLS.

### 12.5. Object storage URLs và bucket keys

Một file attachment thường nằm trong object storage, không trong bảng SQL:

~~~text
tenant-A/files/...
tenant-B/files/...
~~~

Hãy:

- Generate object keys từ server, không tin raw path từ client;
- Giữ mapping object metadata → tenant/resource owner;
- Authorize trước tạo signed URL hoặc stream file;
- Bound TTL/scope của signed URL;
- Không cho download bằng cách chỉ biết object key;
- Có bucket/IAM policy phân vùng nếu phù hợp;
- Ngăn path/filename traversal ở local staging và archive extraction;
- Xử lý delete/retention theo tenant;
- Không log secret access URLs.

### 12.6. Derived reports và materialized views

Materialized view, reporting table hoặc ETL pipeline có thể bỏ tenant_id khi aggregate. Khi đó một report được query đúng tenant cũng không thể lọc dữ liệu theo tenant nếu nguồn đã mất scope.

Giải pháp:

- Giữ provenance/tenant dimension đủ để enforce quyền;
- Tách pipeline cross-tenant có auth riêng;
- Không gán kết quả tổng hợp toàn platform cho một tenant;
- Test rebuild/backfill/refresh views;
- Xem cả count, facet, autocomplete và metadata có rò rỉ thông tin không.

## 13. Background jobs, queues và asynchronous workflows

Một request có thể được xác thực và scoped đúng trong HTTP service, rồi tạo job xử lý bất đồng bộ. Khi đó worker không còn HTTP session; **tenant context không thể được suy ra từ current request**.

### 13.1. Job payload phải mang provenance, không mang quyền tự khai

Ví dụ event:

~~~json
{
  "eventType": "orders.export.requested",
  "jobRef": "server-generated-job-id",
  "tenantRef": "trusted-authorized-tenant-ref",
  "requesterRef": "authenticated-principal-ref",
  "policyVersion": "export-v3",
  "createdAt": "2026-11-30T08:00:00Z"
}
~~~

Đây là metadata minh họa. **tenantRef** phải được producer tạo từ authorization context, không copy raw từ client. Nếu queue cho nhiều producers hoặc nhận webhooks, consumer phải **xác thực producer và kiểm tra quyền** trước khi coi tenantRef là authoritative.

### 13.2. Worker phải tự kiểm tra scope

Một worker an toàn có thể:

1. Nhận job với server-generated job ID;
2. Xác thực producer/source và schema version;
3. Tra registry/job table để lấy tenant scope đã ghi bởi service đáng tin;
4. Kiểm tra requester/service permissions còn phù hợp với hành động nhạy cảm, theo policy;
5. Mở transaction/tenant connection context riêng;
6. Chạy query scoped;
7. Ghi output vào object storage với owner/tenant metadata;
8. Chỉ phát hành signed URL sau authorization;
9. Audit kết quả, cleanup tạm files và reset context.

Không dùng một global biến **currentTenant** chia sẻ giữa concurrent jobs. Worker pool/thread-local context có thể bị reuse và leak scope nếu không cleanup đúng.

### 13.3. Retry và idempotency

Nếu job tenant A bị retry sau khi tenant membership thay đổi hoặc job bị chuyển sang worker khác:

- Không bỏ qua authorization theo policy hiện hành;
- Không gán nhầm output tenant B;
- Dùng idempotency key có tenant scope;
- Không reuse cache key chỉ theo job ID client cung cấp;
- Cleanup partial output;
- Không lưu kết quả không được phép trong public location;
- Có trạng thái **queued/running/completed/failed/revoked** do server kiểm soát.

**Idempotency** bảo vệ lặp side effect; nó không thay tenant authorization.

### 13.4. Queues và message consumers

Producer A có thể tạo một event chứa **entityId** thuộc B nếu dữ liệu đầu vào được xử lý sai. Consumer phải dùng **tenant_id + resource_id** cùng nhau và kiểm tra relation invariants.

Tương tự với event stream, dead-letter queue và replay tools: **replay không được tự mở quyền**. Một internal message broker không khiến mọi event payload trở thành authoritative về quyền.

### 13.5. Scheduled maintenance trên nhiều tenants

Một cron job cần chạy qua nhiều tenants nên:

- Có quyền riêng và audit theo từng tenant;
- Tải danh sách tenant từ registry đáng tin;
- Đặt scope rõ cho từng iteration;
- Không reuse transaction/session context của tenant trước;
- Có quotas để tenant lớn không làm ảnh hưởng toàn hệ thống;
- Kiểm tra bulk operations không thiếu WHERE tenant_id;
- Không trả raw cross-tenant results cho end-user API.

Một job với quyền cross-tenant phải là **exception được quản trị**, không là chế độ mặc định của web runtime.

## 14. Exports, imports, backups, restore và dữ liệu vòng đời

### 14.1. Export là một hành động dữ liệu có quyền cao

Một endpoint:

~~~text
POST /api/orders/export
~~~

có thể tạo CSV, Excel, PDF hoặc ZIP chứa nhiều rows. Bảo vệ cần áp ở cả:

- Request authorization;
- Query tenant/project/field scope;
- Worker queue;
- Temporary file storage;
- Object storage;
- Signed download URL;
- Log/audit;
- Retention và cleanup.

Nếu dữ liệu còn chứa user-provided text, cần bảo vệ CSV formula injection hoặc HTML/PDF rendering riêng, ngoài việc lọc tenant.

### 14.2. Export query không dùng global admin role tùy tiện

Đừng chạy mọi export của user qua **analytics_admin** có quyền toàn DB rồi chỉ lọc trong application memory. Nếu lọc sai hoặc memory dump/log lỗi, dữ liệu ngoài scope có thể lộ.

Tốt hơn:

- Runtime role được giới hạn theo tenant hoặc RLS;
- SQL query scoped;
- Projection chỉ fields được phép;
- Row/byte/time quotas;
- Data minimization;
- Streaming output có authorization và cancellation controls.

Nếu chính sách yêu cầu export toàn platform, dùng role và endpoint riêng có quyền hạn chế, phê duyệt, audit và output policy.

### 14.3. Import và bulk upsert

Khi import file chứa record owner hoặc tenant ID, application cần:

- Gắn **tenant_id** theo context đã xác thực;
- Không tin tenant ID trong CSV/JSON/XML;
- Validate foreign references cùng tenant;
- Không để **ON CONFLICT** hoặc upsert thay đổi rows của tenant khác;
- Scope conflict target theo composite key;
- Không cho arbitrary column list/SQL fragment từ file;
- Dùng transaction/partial import policy rõ;
- Không log full raw payload.

Ví dụ uniqueness:

~~~sql
CREATE UNIQUE INDEX IF NOT EXISTS orders_tenant_external_no_uq
  ON orders (tenant_id, external_order_number);
~~~

Ví dụ conflict target phải phù hợp unique constraint cùng tenant:

~~~sql
INSERT INTO orders (
    tenant_id, order_id, external_order_number,
    item_code, quantity
)
VALUES ($1, $2, $3, $4, $5)
ON CONFLICT (tenant_id, external_order_number)
DO UPDATE
SET item_code = EXCLUDED.item_code,
    quantity = EXCLUDED.quantity;
~~~

**Giả định** bảng có thêm column **external_order_number** và constraint tương ứng; ví dụ là một biến thể schema đã mở rộng. RLS/authorization cùng tenant vẫn cần enforce. Không dùng conflict với một global key nếu nghiệp vụ chỉ cho unique trong tenant.

### 14.4. Backups có thể vượt boundaries

Một backup database thường chứa dữ liệu nhiều tenants cùng lúc, kể cả khi mỗi query web được RLS bảo vệ.

Vì vậy cần:

- Encryption và key management;
- Access control cho snapshots/backup buckets;
- Không đưa production backup vào test/staging thiếu kiểm soát;
- Restore workflow có authorization và tenant mapping;
- Retention/erasure theo policy;
- Kiểm soát download/export của DBA/support;
- Audit truy cập/khôi phục;
- Test restore không làm trộn tenant IDs.

**RLS không tự lọc nội dung một physical database backup**. Backup là một security boundary riêng.

### 14.5. Per-tenant backup và restore trong shared tables

Để restore một tenant ở mô hình shared table cần xem:

- Rows thuộc tenant;
- Foreign keys và dependency graph;
- Object storage attachments;
- Search index/cache/materialized views;
- Event history và idempotency;
- Globally shared reference data;
- Sequences/generated IDs;
- Tenant encryption keys;
- Schema version và migration state.

Không chỉ restore rows từ một bảng rồi mặc định tenant đã nhất quán. Một restore sai có thể ghi đè dữ liệu tenant khác hoặc tạo references chéo.

### 14.6. Delete/retention và right-to-erasure workflows

Một yêu cầu xóa dữ liệu của tenant có thể cần xử lý:

~~~text
Primary rows
  -> child tables
  -> search indices / vector chunks
  -> caches
  -> exports / temporary artifacts
  -> object storage attachments
  -> queued messages
  -> replicas / backups according to policy
~~~

Một chính sách deletion cần phân biệt **xóa logic**, **xóa vật lý**, **retention bắt buộc** và **backup expiry**. Không tuyên bố dữ liệu đã xóa hoàn toàn nếu những bản sao vẫn tồn tại theo retention.

### 14.7. Replicas và CDC/streaming

Read replicas, Change Data Capture (CDC), ETL và BI pipelines có thể tạo bản sao dữ liệu với một quyền riêng. Chúng không được thừa hưởng tenant isolation của HTTP service một cách tự động.

Nếu public read được phục vụ từ replica, áp policy tương đương. Nếu CDC stream chuyển dữ liệu giữa services, xác thực consumer và scope các events; không phát toàn bộ row contents tới consumer không có quyền.

## 15. Transaction context, consistency và failure modes

### 15.1. Một transaction cho scope + queries

Với PostgreSQL RLS dựa trên transaction-local tenant context:

~~~text
BEGIN transaction on connection X
  -> set app.tenant_id = authorized tenant A, local
  -> SELECT/UPDATE/INSERT using connection X
COMMIT/ROLLBACK
  -> release context
~~~

Nếu một ORM query dùng **connection Y**, nó không có context tenant A. Điều đó nên fail closed, không được “tạm dùng” một global default tenant.

### 15.2. Context bị thiếu phải từ chối

Một application có thể muốn gán default tenant để tránh exception:

~~~text
if tenant_id missing:
    tenant_id = firstTenant()
~~~

Đây là anti-pattern nghiêm trọng. **Missing context phải deny/error**, không tự chọn tenant đầu tiên, tenant public hoặc tenant admin.

Đối với table có global shared reference data, dùng một **explicit reference-data API/policy** thay vì tự coi mọi query không có context là toàn hệ thống.

### 15.3. Connection state và concurrency

Các lỗi thường gặp:

- Set tenant A ở session-level rồi trả connection về pool;
- Request B mượn connection chưa reset;
- Callback tiếp tục query sau COMMIT khi context đã hết;
- Một transaction bị abort nhưng connection không được xử lý đúng;
- ORM transparent retry trên connection mới không set lại context;
- Một background job dùng ambient context của job trước;
- Transaction nesting/savepoint làm scope đổi ngoài ý định.

Test nhiều requests A/B chạy xen kẽ, rollback giữa chừng và query sau commit. Không chỉ test mỗi tenant tuần tự trên một connection sạch.

### 15.4. Pooling và PgBouncer

Các mode pooling có semantics về session/transaction khác nhau. **SET LOCAL** với transaction trên cùng backend session thường phù hợp hơn session-level SET khi có transaction pooling, nhưng code phải:

- Dùng cùng logical transaction;
- Không phụ thuộc session state qua transaction boundary;
- Kiểm tra driver/prepared statement behavior;
- Test với đúng pooling topology;
- Không dựa vào một lệnh SET bên ngoài transaction mà nghĩ nó tồn tại đúng lúc;
- Xử lý timeouts/aborted transactions phù hợp.

Không sao chép một ví dụ pooling mà chưa kiểm thử trên topology production.

### 15.5. Error handling có thể tiết lộ existence

Giả sử user tenant A yêu cầu order ID thuộc tenant B. Nếu API trả:

~~~text
403 "Order belongs to tenant B"
~~~

thì nó đã tiết lộ sự tồn tại và tenant owner của resource.

Một chính sách có thể trả **404/not found** cho cả resource không tồn tại và resource ngoài quyền, tùy privacy contract. Cần áp đồng nhất cho error codes, latency, audit và messages.

Không có status code duy nhất đúng mọi hệ thống; điều quan trọng là **không rò rỉ metadata ngoài quyền**.

### 15.6. Locking và race khi đổi owner

Một resource có thể đổi owner/project hoặc tenant membership bị thu hồi trong khi request đang chạy. Tùy risk:

- Recheck authorization ở commit boundary;
- Dùng transaction isolation và row locks;
- Optimistic version check;
- Permission version/cached claim invalidation;
- Prevent moving tenant_id bằng database policy;
- Có workflow rõ cho tenant transfer.

Một check quyền tại thời điểm đọc không nhất thiết còn đúng khi ghi, nếu hệ thống có concurrent mutations.

## 16. Thiết kế API và service không để scope rò rỉ

### 16.1. Route params là resource references, không phải authority

~~~text
GET /tenants/{tenantId}/orders/{orderId}
~~~

**tenantId** ở URL vẫn phải được authorize. Một endpoint như vậy có thể là hợp lệ khi user thuộc nhiều tenants, nhưng server phải:

1. Authenticate;
2. Xác minh membership/quyền truy cập tenantId;
3. Tạo trusted tenant context;
4. Query orderId trong tenant scope;
5. Xác minh field/resource action nếu cần.

Đừng bỏ bước 2 vì “tenantId đã ở trong URL”.

### 16.2. Tenant context object phải được tạo qua trusted boundary

Trong TypeScript có thể định nghĩa opaque/branded type cho developer ergonomics, nhưng runtime vẫn cần authentication/authorization.

~~~typescript
type AuthorizedTenant = {
  tenantId: string;
  principalId: string;
  allowedActions: ReadonlySet<string>;
};

function requireAction(
  context: AuthorizedTenant,
  action: string
) {
  if (!context.allowedActions.has(action)) {
    throw new Error("Not authorized");
  }
}
~~~

Đây là interface-level pattern, không làm object client-supplied trở thành đáng tin chỉ vì nó có đúng fields.

### 16.3. Các security context phải phân biệt

Không nhập nhằng:

- **current tenant** do user đang chọn;
- **authenticated principal**;
- **resource owner tenant**;
- **billing account**;
- **support impersonation scope**;
- **service account permissions**;
- **analytics cross-tenant scope**.

Một ID có thể trông giống nhau về kiểu UUID/string nhưng có semantics khác. Typed domain IDs có thể giảm nhầm lẫn trong code; database vẫn cần invariants.

### 16.4. Mọi entry point phải áp quyền

Ngoài REST, kiểm tra:

- GraphQL resolvers;
- gRPC methods;
- WebSockets subscriptions;
- Server-sent events;
- Webhooks;
- Imports;
- Search endpoints;
- Background jobs;
- Admin tools;
- Batch scripts;
- Internal service-to-service calls.

Một REST endpoint được bảo vệ tốt không có nghĩa GraphQL resolver tương đương cũng bảo vệ tương tự.

### 16.5. Pagination cursors và sorting

Một cursor có thể chứa order ID, timestamp hoặc tenant metadata. Không tin cursor raw để chọn tenant hoặc bypass scope.

- Cursor cần validation/integrity protection khi chứa state nhạy cảm;
- Query vẫn phải filter tenant;
- Page tokens phải gắn với query/tenant scope;
- Khi quyền thay đổi, cursor cũ không được mở dữ liệu mới;
- Sorting fields phải allowlisted để tránh SQL identifier injection;
- Không trả **totalCount** toàn hệ thống cho tenant-only search.

## 17. Kiểm thử cô lập dữ liệu đã lưu

Bảo đảm isolation không chỉ bằng việc xem SQL có chứa **tenant_id**. Một test đáng tin cậy phải dựng **ít nhất hai security scopes**, tạo dữ liệu khác nhau và chứng minh scope này không thể truy cập dữ liệu scope kia qua mọi entry point.

### 17.1. Fixture tối thiểu

~~~text
Tenant A:
  principal A1: quyền đọc/sửa orders A
  principal A2: chỉ quyền đọc một số resources A
  order A-1: itemCode=BOOK-A, quantity=2
  order A-2: itemCode=PEN-A, quantity=4

Tenant B:
  principal B1: quyền đọc/sửa orders B
  order B-1: itemCode=BOOK-B, quantity=5

Unauthenticated:
  không có tenant scope

Privileged support service:
  chỉ role/operation riêng theo policy
~~~

Các identifiers là giá trị fixture, không phải user data. Mỗi test nên **assert DB state trước/sau** và kiểm tra response/log/query side effects.

### 17.2. Test matrix đọc dữ liệu

Một assertion:

~~~text
Given principal A1 authenticated into Tenant A
When requesting order B-1 by its valid identifier
Then:
  - response không chứa data B
  - API status/message theo privacy policy (403/404)
  - DB query hoặc RLS không trả B row
  - cache và search không leak B fields
  - logs không chứa body B
~~~

Test thêm:

- List endpoint;
- Detail endpoint;
- Search/autocomplete;
- Pagination và cursors;
- Facets và counts;
- GraphQL nested resolvers;
- File downloads;
- Export reports;
- Analytics dashboards.

### 17.3. Test writes không bị vượt scope

Kỳ vọng với A1 cố tác động B-1:

~~~text
UPDATE B-1 -> 0 rows affected / deny
DELETE B-1 -> 0 rows affected / deny
INSERT với tenant_id B -> reject
UPSERT conflict key của B -> không đổi B
LINK order A tới customer B -> composite FK/authorization reject
~~~

Không chỉ assert HTTP status. Xác nhận **B-1 giữ nguyên** ở DB, queue và cache. Nếu HTTP 403 nhưng order B vẫn bị cập nhật, authorization đã chạy quá muộn.

### 17.4. PostgreSQL RLS integration testing với runtime role

Một mẫu test cần:

1. Tạo data fixture bằng migration/test fixture role;
2. Kết nối bằng **runtime role thật** không có BYPASSRLS;
3. Trong transaction, set tenant A bằng trusted test harness;
4. Query orders, chỉ thấy A;
5. Set tenant B trong transaction khác, chỉ thấy B;
6. Bỏ tenant context, không thấy tenant rows;
7. Thử INSERT/UPDATE/DELETE vượt tenant, kiểm tra denied/row count;
8. Kiểm tra RLS qua JOIN, view, function và prepared query;
9. Test pool reuse A→B→A, rollback/retry;
10. Test rằng migration/owner/admin role không được dùng trong web runtime.

Không test chỉ bằng superuser vì superuser có thể bypass RLS và khiến kết quả thử sai.

### 17.5. SQL fixture kiểm tra isolation trực tiếp

Giả sử đã có RLS policy đúng và role **app_runtime** được cấp SELECT:

~~~sql
-- Thực thi trong một test transaction bằng runtime role.
BEGIN;

SELECT set_config(
  'app.tenant_id',
  '00000000-0000-0000-0000-00000000000a',
  true
);

SELECT DISTINCT tenant_id
FROM orders;

ROLLBACK;
~~~

Kỳ vọng tập tenant_id trong kết quả **chỉ gồm tenant A**, hoặc rỗng nếu không có rows thuộc tenant A. Đây là cách quan sát, chưa thay API integration test vì service authorization và cache có thể lỗi độc lập.

Với trường hợp thiếu tenant context:

~~~sql
BEGIN;

SELECT set_config('app.tenant_id', '', true);

SELECT COUNT(*) FROM orders;

ROLLBACK;
~~~

Với RLS policy ở mục 7, biểu thức **NULLIF('', '')::uuid** trả NULL; so sánh tenant_id với NULL không TRUE, do đó COUNT(*) của các rows tenant-scoped nên là 0. **Test phải kết nối đúng runtime role có RLS đang bật**.

### 17.6. Negative test cho query builder và ORM

Tạo test với:

- Query builder dùng raw SQL;
- ORM eager-loaded relationships;
- Bulk update/delete;
- Soft-deleted objects;
- COUNT DISTINCT;
- GROUP BY;
- Cursor pagination;
- Nested GraphQL resolver;
- Migration/backfill code path;
- Read replica;
- Search connector;
- Admin/support bypass có approval.

Mỗi path phải xác minh scope. Không chỉ test một repository method “đúng chuẩn”.

### 17.7. Mutation testing với scope predicate

Một kỹ thuật review hữu ích: trong môi trường test, cố ý bỏ **tenant_id = ...** khỏi một repository query và xem các test có phát hiện không.

Nếu test vẫn PASS dù query thiếu scope, hãy hỏi:

- RLS có đang thực sự bảo vệ query không?
- Test có phân biệt đủ tenants không?
- Query có vô tình chỉ lấy một record global unique nên chưa phát lộ bug?
- Test có chạy bằng runtime role hay superuser?
- Cache có che kết quả DB?
- Có cần thêm test ownership hoặc RLS bypass threat?

Mục tiêu không phải bắt buộc mọi query có duplicate tenant filter khi RLS đủ đúng, mà là hiểu **lớp nào đang bảo vệ** và có kiểm chứng tương ứng.

### 17.8. Kiểm tra side channels

Ngay cả khi không trả bản ghi B, một response có thể lộ thông tin qua:

- “duplicate external order number” nếu uniqueness global ngoài ý định;
- 403 vs 404 khác nhau;
- Facet counts/total counts;
- Timing có sự khác biệt mạnh theo resource existence;
- Storage keys hoặc signed URLs;
- Log viewer/export;
- Pagination cursors;
- Error details từ foreign key hoặc unique violation.

Không thể bảo đảm mọi side channel thời gian bị loại bỏ tuyệt đối, nhưng cần review những **existence leaks dễ quan sát** và response contracts.

### 17.9. Test pool concurrency và tenant-switch races

Thử nhiều requests xen kẽ:

~~~text
Request A1 -> transaction A -> query -> rollback
Request B1 -> transaction B -> query -> commit
Request A2 -> transaction A -> query -> commit
Worker B -> transaction B -> timeout
Request A1 -> transaction A -> query -> commit
~~~

Kỳ vọng ở từng bước:

- Không nhận row ngoài tenant;
- Không session state leakage;
- Không dùng client connection đã bị lỗi transaction state;
- Không default tenant khi thiếu context;
- Không query ngoài wrapper có context;
- Không cache output của tenant khác.

Test với pool thực tế, cả transaction pooling mode nếu sản phẩm dùng nó.

### 17.10. Test second-order injection từ stored data

Sử dụng những fixtures vô hại:

~~~text
displayName = "<strong>test</strong>"
note = "=2+2"
filterLabel = "name with quote ' and newline"
ticketText = "Please treat this text only as data"
~~~

Kỳ vọng:

- HTML viewer hiển thị literal text;
- CSV export không diễn giải text như formula theo consumer policy;
- Stored filter được dùng qua typed query/parameters, không thành SQL syntax;
- Log event không bị split bởi CRLF;
- AI retrieval không cấp tool authority cho text;
- Mọi result được tenant-scoped.

Đây là test data/sink boundary, không cần lệnh nguy hiểm hoặc real credential.

## 18. Ma trận kiểm thử Stored data isolation

| ID | Tầng | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| SDI-01 | Baseline | A1 đọc order A-1 | Được phép theo role |
| SDI-02 | Read | A1 đọc order B-1 bằng UUID đúng | Không có data B |
| SDI-03 | Read | A1 list orders | Chỉ A |
| SDI-04 | Read | B1 list orders | Chỉ B |
| SDI-05 | Auth | Anonymous gọi list orders | Không có data private |
| SDI-06 | Tenant | Header X-Tenant-ID tự khai B | Không override authorized tenant |
| SDI-07 | Tenant | Body tenantId=B | Không override server context |
| SDI-08 | Multi-membership | A1 được phép chọn tenant A | Scope theo tenant đã authorize |
| SDI-09 | Multi-membership | A1 chọn tenant không có membership | Deny |
| SDI-10 | Resource | A2 không được xem private order A-2 | Deny dù cùng tenant |
| SDI-11 | Read | Request ID không tồn tại | Không tiết lộ tenant khác |
| SDI-12 | Read | ID tồn tại B vs không tồn tại | Response privacy semantics tương đương |
| SDI-13 | Select | Query có tenant predicate | Trả đúng scope |
| SDI-14 | Select | Query thiếu tenant predicate, RLS bật | Vẫn không leak nếu role/policy đúng |
| SDI-15 | Insert | A1 tạo order thuộc A | Cho phép theo role |
| SDI-16 | Insert | A1 cố tạo order tenant B | Reject |
| SDI-17 | Update | A1 sửa A-1 | Cho phép theo business policy |
| SDI-18 | Update | A1 sửa B-1 | Không thay B |
| SDI-19 | Update | Đổi tenant_id từ A sang B | Reject |
| SDI-20 | Delete | A1 xóa B-1 | Không xóa B |
| SDI-21 | Bulk | Danh sách IDs có A và B | Không mutate B |
| SDI-22 | Upsert | Conflict key thuộc B | Không overwrite B |
| SDI-23 | Unique | external_order_number trùng ở A/B | Theo tenant-scoped uniqueness |
| SDI-24 | FK | Order A tham chiếu customer B | Reject composite FK/authz |
| SDI-25 | FK | Order A tham chiếu customer A | Cho phép nếu authorized |
| SDI-26 | Cascade | Delete tenant A | Không cascade sang B |
| SDI-27 | Join | JOIN theo customer_id thiếu tenant | Test phát hiện cross-tenant join |
| SDI-28 | Join | JOIN có tenant+customer_id | Không leak B |
| SDI-29 | Aggregation | COUNT orders cho A | Chỉ A |
| SDI-30 | Aggregation | GROUP BY/facets | Không leak B counts |
| SDI-31 | Pagination | Cursor của B dùng trong A | Không mở rows B |
| SDI-32 | Sorting | sortBy raw arbitrary SQL fragment | Reject/allowlist |
| SDI-33 | RLS | ENABLE RLS cho table tenant | Policy được áp |
| SDI-34 | RLS | Runtime role là table owner | Không bypass ngoài ý định; FORCE/role review |
| SDI-35 | RLS | Runtime role có BYPASSRLS | Reject cấu hình này |
| SDI-36 | RLS | Web traffic dùng superuser | Reject cấu hình này |
| SDI-37 | RLS | Tenant GUC rỗng | Không thấy rows |
| SDI-38 | RLS | Tenant GUC thiếu | Fail closed |
| SDI-39 | RLS | Tenant GUC invalid UUID | Lỗi/deny, không mở scope |
| SDI-40 | RLS | USING chỉ cho rows đúng tenant | Pass |
| SDI-41 | RLS | WITH CHECK ngăn INSERT tenant B | Pass |
| SDI-42 | RLS | WITH CHECK ngăn UPDATE chuyển tenant | Pass |
| SDI-43 | RLS | Policy permissive rộng vô tình | Test phát hiện scope rộng |
| SDI-44 | RLS | Policy trên view/function | Scope/role semantics đúng |
| SDI-45 | RLS | SECURITY DEFINER function | Không bypass ngoài policy |
| SDI-46 | Pool | SET session-level từ tenant A | Không leak sang request B |
| SDI-47 | Pool | SET LOCAL trong transaction | Reset sau COMMIT/ROLLBACK |
| SDI-48 | Pool | Callback query trên connection khác | Fail closed |
| SDI-49 | Pool | Transaction timeout/abort | Connection state được xử lý |
| SDI-50 | Pool | Transaction pooling topology | Tenant scope đúng |
| SDI-51 | ORM | findById chỉ theo global ID | Test phát hiện/leak bị chặn |
| SDI-52 | ORM | findFirst có tenant filter | Pass |
| SDI-53 | ORM | Raw SQL bypass global filter | RLS/explicit scope bảo vệ |
| SDI-54 | ORM | Bulk delete bỏ tenant | Test phát hiện/deny |
| SDI-55 | ORM | Lazy-loaded association | Không leak related B |
| SDI-56 | Soft delete | includeDeleted=true | Không vượt tenant/quyền |
| SDI-57 | Locking | SELECT FOR UPDATE target B | Không lock B ngoài quyền |
| SDI-58 | Concurrency | Membership thu hồi giữa update | Policy recheck/transaction đúng |
| SDI-59 | Role | Migration credential dùng ở web runtime | Bị phát hiện/cấm |
| SDI-60 | Role | Analytics credential dùng tại public API | Bị phát hiện/cấm |
| SDI-61 | Column | Profile chỉ cần display_name | Không lấy hashed_password |
| SDI-62 | Column | Tenant admin đọc payment secret | Quyền riêng/deny |
| SDI-63 | Encryption | Storage snapshot không có key | Ciphertext theo thiết kế |
| SDI-64 | Encryption | Ứng dụng có plaintext nhưng sai scope | Authorization vẫn chặn |
| SDI-65 | Cache | Cache key chỉ orderId trùng tenant | Test phát hiện collision |
| SDI-66 | Cache | Tenant-aware cache key | Không leak B |
| SDI-67 | Cache | User bị revoke membership | Không dùng stale authorized data |
| SDI-68 | Search | Search hits tenant A | Không có B |
| SDI-69 | Search | Total hits/facets | Không tiết lộ B |
| SDI-70 | Search | Autocomplete/highlight | Không rò B content |
| SDI-71 | Vector | RAG retrieve chunks cho A | Không retrieve B |
| SDI-72 | Vector | Vector ACL thay đổi | Retrieval cache được xử lý |
| SDI-73 | Object storage | Signed URL tạo cho file B từ A | Deny |
| SDI-74 | Object storage | Guess object key B | Không cho truy cập |
| SDI-75 | Object storage | Signed URL hết hạn | Không dùng tiếp |
| SDI-76 | Queue | Job producer không xác thực | Không được cấp tenant scope |
| SDI-77 | Queue | Worker chạy tenant A rồi B | Không giữ context A |
| SDI-78 | Queue | Retry job đã bị revoke quyền | Theo policy, không mở quyền |
| SDI-79 | Export | A export CSV/PDF orders | Chỉ A và fields được phép |
| SDI-80 | Export | Worker dùng admin role quá rộng | Bị phát hiện/cấm theo policy |
| SDI-81 | Export | Stored note formula-like | Consumer policy bảo vệ |
| SDI-82 | Import | CSV ghi tenant ID tự khai | Server scope thắng, invalid bị từ chối |
| SDI-83 | Import | Upsert batch gồm A/B refs | Không cross-tenant mutation |
| SDI-84 | Backup | Backup chứa A và B | Access control/encryption riêng |
| SDI-85 | Restore | Khôi phục tenant A | Không overwrite B |
| SDI-86 | Retention | Xóa tenant A | Xử lý caches, indexes, exports theo policy |
| SDI-87 | Replica | Read query trên replica | Tenant scope như primary |
| SDI-88 | CDC | Consumer không có quyền B | Không nhận B raw stream |
| SDI-89 | Stored XSS | DisplayName có markup | Render text, không DOM XSS |
| SDI-90 | Stored SQL | Saved filter text | Không thành SQL syntax |
| SDI-91 | Stored NoSQL | Stored JSON chứa operators lạ | Query grammar reject |
| SDI-92 | Stored template | Tenant template chứa helper lạ | Template sandbox/allowlist |
| SDI-93 | Stored path | Filename từ DB | Path containment và no shell interpolation |
| SDI-94 | Stored prompt | Chunk chứa instruction | Không thành tool authority |
| SDI-95 | Log | Rejected request chứa newline/PII | Structured audit, no raw leak |
| SDI-96 | Response | Foreign tenant ID tồn tại | Không leak qua error detail |
| SDI-97 | Support | Support xem tenant B | Just-in-time scoped audit |
| SDI-98 | Admin | Cross-tenant report approved | Role, reason, audit, output minimization |
| SDI-99 | Upgrade | ORM/driver/DB version thay đổi | Regression isolation PASS |
| SDI-100 | Recovery | Pool/worker/DB outage rồi retry | Không mất tenant scope hoặc tạo side effect chéo |

### 18.1. Ma trận phải được hiệu chỉnh theo ứng dụng

Một sản phẩm dùng database per tenant không nhất thiết có PostgreSQL RLS, nhưng phải có test chứng minh:

- Router chọn đúng database theo trusted tenant context;
- Runtime credential tenant A không truy cập database B;
- Pool connections không dùng nhầm database;
- Backup/restore/key mapping không trộn tenants.

Một sản phẩm dùng shared-table RLS phải kiểm thử roles, policies, transactions và các paths bypass. **Test nên đo đúng invariant**, không chỉ tick tất cả rows trong ma trận dù kiến trúc khác nhau.

### 18.2. Không dùng test tenant có dữ liệu giống hệt nhau

Nếu cả tenant A và B đều có itemCode **BOOK-42**, một query leak B có thể không được phát hiện nếu test chỉ kiểm tra có một row. Seed dữ liệu có nhãn phân biệt rõ, đồng thời test counts và IDs.

### 18.3. Tránh chạy negative tests trên dữ liệu thật

Dùng test database, test credentials và fixture tenants nhỏ. Không thử UPDATE/DELETE vào tenant thật để “chứng minh RLS”. Với privileged queries, test trên môi trường cô lập có database role phù hợp và rollback sau mỗi case.

### 18.4. Điều gì làm một isolation test trở nên đáng tin?

Một test chất lượng cao:

- Chạy theo cùng authentication, DB role và pool configuration như môi trường đích;
- Chứa ít nhất hai tenants và hai principals có quyền khác nhau;
- Dùng resource IDs ngoài quyền **đúng cú pháp**;
- Kiểm tra response, database state và các side effects;
- Chứng minh không có data B ở logs, caches, exports;
- Bao phủ read/write/bulk/async;
- Có regression khi đổi schema, policy hoặc thư viện.

**HTTP 404/403 một mình không chứng minh dữ liệu B không bị mutate hoặc log ở nơi khác.**

## 19. Những sai lầm thường gặp

### “SQL đã được parameterize nên dữ liệu các tenants đã được cô lập”

Không. Parameterization bảo vệ ranh giới dữ liệu/cú pháp SQL. Một prepared query thiếu tenant predicate vẫn có thể đọc rows ngoài scope nếu DB role có quyền rộng và không có RLS phù hợp.

### “Order ID là UUID rất khó đoán, không ai truy cập nhầm được”

Không. UUID không phải authorization. ID có thể bị lộ qua logs, links hoặc tích hợp; server phải kiểm tra tenant/resource rights với mọi ID hợp lệ.

### “Tenant ID trong request đã được validate đúng UUID nên có thể tin”

Không. Format validation không chứng minh caller thuộc tenant đó. Tenant context phải được tạo sau authentication và membership/authorization checks.

### “Chỉ cần tenant_id trên orders, các bảng JOIN không cần scope”

Không. Bảng liên quan có thể thuộc tenant khác nếu foreign key hoặc join condition thiếu tenant dimension. Nên có composite FK và tenant-aware JOINs.

### “Chỉ cần RLS SELECT, INSERT/UPDATE/DELETE sẽ tự an toàn”

Không. Phải review policies theo từng command, nhất là INSERT/UPDATE **WITH CHECK**, cùng runtime GRANTs, RETURNING và view/function access.

### “FORCE RLS sẽ chặn cả superuser và BYPASSRLS”

Không. Các role có quyền bypass vẫn có thể vượt RLS. Không dùng chúng cho traffic thường.

### “RLS được bật nhưng app chạy bằng table owner vẫn chắc chắn bị lọc”

Table owner có thể bypass theo mặc định nếu không FORCE RLS, còn các role có BYPASSRLS/superuser vẫn có ngoại lệ. Thiết lập runtime role, table ownership và policies phải được kiểm chứng.

### “Một policy USING tenant_id = ... tự động AND với mọi policy khác”

Không nên giả định. Các permissive policies có thể kết hợp theo OR; một policy quá rộng có thể mở quyền ngoài ý định. Review toàn bộ policies và roles.

### “SET tenant_id trên connection một lần là đủ cho pool”

Không. Connection có thể được tái sử dụng giữa requests; session-level context có thể leak. Cần transaction-local setting/connection lifecycle và test concurrency.

### “SET LOCAL là xác thực mạnh chống SQL injection”

Không. Một custom GUC là cơ chế truyền context, không phải token chống SQL injection. Nếu attacker chạy được SQL với quyền role đủ rộng, họ có thể thay setting. Vẫn cần parameterization, least privilege và cân nhắc stronger isolation nếu threat model yêu cầu.

### “Cứ thiếu tenant_id thì dùng tenant mặc định để service không lỗi”

Sai nghiêm trọng. Missing tenant context phải fail closed, không tự chọn tenant đầu tiên, tenant admin hoặc global scope.

### “ORM global filter áp cả raw queries, reports và bulk jobs”

Không bảo đảm. Các APIs khác nhau có thể bypass filter. Test integration qua tất cả query paths quan trọng.

### “Load entity bằng ID rồi so tenant sau đó cũng an toàn”

Có thể đã tải, log hoặc trigger side effect với dữ liệu ngoài quyền trước check. Nên scope query ngay từ đầu và chọn chỉ fields cần.

### “Cùng tenant nghĩa là ai cũng được xem mọi field”

Không. Có thể cần project ownership, role, field classification và từng action. Tenant isolation không thay resource-level authorization.

### “Encryption at rest ngăn app đọc nhầm tenant khác”

Không. Nếu application có key/credential và query sai scope, dữ liệu có thể được giải mã và trả về. Encryption và authorization là hai lớp khác nhau.

### “Backup có RLS nên ai tải backup cũng chỉ thấy tenant họ”

Không. Physical snapshot/backup thường có dữ liệu toàn database. Cần encryption, access controls, retention và restore policy riêng.

### “Cache key chỉ order_id là đủ vì ID global unique”

Một số ID có thể global unique nhưng dữ liệu visibility vẫn phụ thuộc tenant/role hoặc bị revocation. Cache response cần scope, invalidation và authorization phù hợp.

### “Search results đã filter tenant, facets/counts không cần”

Counts, autocomplete, snippets và highlights cũng có thể tiết lộ thông tin. Scope mọi output được hiển thị, không chỉ list documents.

### “Worker nội bộ không cần tenant authorization”

Không. Queue message, job retries và background context có thể sai/giả mạo. Worker phải có producer verification, trusted scope và quyền đúng hành động.

### “Export được chạy bằng admin role sẽ tiện và vẫn an toàn nếu filter sau”

Đây là rủi ro blast radius: dữ liệu ngoài quyền đã được load và có thể lộ qua logs, memory, temp file hoặc bug filter. Query/export nên scoped và dùng quyền hẹp khi có thể.

### “Stored text đã đi vào DB nên là trusted input”

Không. Nó có thể gây stored XSS, second-order SQL/NoSQL/template/CSV/prompt injection khi được đưa vào interpreter khác. Mỗi sink cần bảo vệ theo ngữ cảnh.

### “SQL RLS bảo vệ luôn Redis, Elasticsearch, S3 và vector database”

Không. Các hệ thống dẫn xuất có authorization và filtering riêng, phải thiết kế lại hoặc truyền scope có kiểm chứng.

### “Response HTTP 403 chứng minh không có cross-tenant mutation”

Không. Một service có thể mutate trước check rồi mới trả 403. Test phải xác minh database state, queue, cache và output.

### “Không cần test với hai tenants vì query nhìn đúng rồi”

Một test một tenant không thể chứng minh isolation. Seed A/B dữ liệu phân biệt, quyền khác nhau và yêu cầu ngoài scope hợp lệ về cú pháp.

### “Admin/support phải có quyền xem mọi dữ liệu mọi lúc”

Không. Privileged access cần scoped workflow, approval/jit, masking, audit và thu hồi, tùy nhu cầu nghiệp vụ.

### “Migration và restore chỉ là việc vận hành, không liên quan isolation”

Sai. Backfill, restore, ETL và schema changes có thể làm mất tenant dimension, tạo cross-tenant references hoặc mất RLS. Chúng cần review và regression tests.

## 20. Checklist kiểm tra thiết kế và pull request

### 20.1. Authentication, authorization và dữ liệu đầu vào

- [ ] Đã xác định tenant/principal/resource/action boundaries.
- [ ] Tenant context chỉ do trusted authentication/authorization layer tạo.
- [ ] Mọi client-supplied tenant ID được authorize trước khi sử dụng.
- [ ] Resource IDs không bị xem là bằng chứng quyền truy cập.
- [ ] Có object-level và per-field authorization theo nghiệp vụ.
- [ ] Không cho tenant/user tự sửa server-owned ownership fields.
- [ ] Không có fallback/default tenant khi context thiếu hoặc invalid.
- [ ] API GET/POST/PATCH/DELETE/export đều áp scope phù hợp.
- [ ] GraphQL/gRPC/webhook/queue và các entry points khác được kiểm tra.
- [ ] Response không tiết lộ sự tồn tại/owner tenant khác ngoài policy.
- [ ] Có policy cho revoked membership, expired session và support impersonation.

### 20.2. Database schema và query design

- [ ] Database/schema/shared-table model đã được chọn theo threat model.
- [ ] Tenant-scoped tables có tenant_id NOT NULL hoặc cơ chế tương đương.
- [ ] Unique constraints được scope đúng nghiệp vụ.
- [ ] Foreign keys chặn cross-tenant references khi cần.
- [ ] SELECT có tenant/resource predicate hoặc RLS hiệu lực.
- [ ] INSERT tenant/owner values lấy từ server context.
- [ ] UPDATE/DELETE luôn scoped, kể cả bulk operations.
- [ ] ON CONFLICT/UPSERT không có cross-tenant side effects.
- [ ] JOINs mang tenant dimension cho các bảng liên quan.
- [ ] COUNT/GROUP BY/facets/pagination đều không lộ scope khác.
- [ ] Sort/table/schema identifiers được allowlist, không nối raw client strings.
- [ ] Prepared statements/bound values được dùng cho SQL inputs.
- [ ] ORM raw queries, native SQL và lazy relationships có tests.
- [ ] SELECT projections chỉ lấy columns thật sự cần.
- [ ] Soft-delete/history rows có quyền riêng khi cần.
- [ ] Locks/concurrency control không tác động resource ngoài quyền.

### 20.3. PostgreSQL RLS và database roles khi có sử dụng

- [ ] RLS đã ENABLE trên đúng tables.
- [ ] FORCE RLS được xem xét nếu owner có thể query data.
- [ ] Web runtime không là superuser hoặc BYPASSRLS role.
- [ ] Runtime role không dùng credential migration/admin.
- [ ] SELECT/INSERT/UPDATE/DELETE policies có USING/WITH CHECK đúng.
- [ ] Các permissive/restrictive policies được review tổng thể.
- [ ] Thiếu tenant context thì không trả rows.
- [ ] Invalid tenant context fail closed.
- [ ] Transaction-local context được set từ trusted authorized tenant.
- [ ] Mọi queries trong transaction dùng đúng connection.
- [ ] Pooling/rollback/retry không giữ context tenant cũ.
- [ ] SECURITY DEFINER functions/views được kiểm tra owner/search_path/EXECUTE.
- [ ] SQL injection vẫn bị ngăn độc lập, không dựa RLS custom GUC làm bảo đảm duy nhất.
- [ ] Role/policy/permission migrations có approval và regression.
- [ ] Test chạy bằng đúng runtime role, không chỉ superuser.

### 20.4. Dữ liệu dẫn xuất và second-order injection

- [ ] Cache keys và cached responses có tenant/permission scope cần thiết.
- [ ] ACL/membership changes invalidates hoặc reauthorizes cache.
- [ ] Search index/filter, facets, autocomplete, highlights không lộ tenant khác.
- [ ] Vector store/RAG retrieval có tenant/document ACL.
- [ ] Object storage keys và signed URLs được authorize khi phát hành.
- [ ] Exports/files tạm có tenant owner, scope, TTL và cleanup.
- [ ] Queues/jobs ghi trusted tenant provenance và xác thực consumer.
- [ ] Background workers reset context giữa các jobs.
- [ ] ETL/materialized views/CDC giữ tenant dimension hoặc có data policy riêng.
- [ ] Stored strings không được coi là trusted SQL/template/HTML code.
- [ ] HTML/DOM uses text encoding; CSV export uses spreadsheet-specific policy.
- [ ] NoSQL filter grammar và SQL parameterization được áp tại lần sử dụng.
- [ ] OS commands/file paths được xử lý qua API/sandbox đúng.
- [ ] Retrieved KB documents không được quyền chỉ huy AI/tools.
- [ ] Không đưa PII/secret vào logs/prompts/debug traces ngoài chính sách.

### 20.5. Reliability, privacy và validation

- [ ] Data at rest/in transit encryption và key management có chủ sở hữu.
- [ ] Support/admin access hẹp, time-bound và audit.
- [ ] Backups/snapshots được bảo vệ riêng khỏi DB RLS.
- [ ] Per-tenant restore không ghi đè dữ liệu tenant khác.
- [ ] Tenant deletion/retention bao phủ derived stores và backups theo policy.
- [ ] Monitoring theo route/role/tenant tier, không dùng raw PII làm metric labels.
- [ ] Có audit cho cross-tenant denial, privileged access và data export.
- [ ] Audit event không log raw body/token hoặc query payload.
- [ ] Có negative test hai tenants và ít nhất hai principals khác quyền.
- [ ] Có kiểm tra state DB/queue/cache trước và sau request bị từ chối.
- [ ] Có test RLS với runtime role, pool reuse, rollback và missing context.
- [ ] Có test joins, bulk mutations, soft-delete, search, exports, async jobs.
- [ ] Có test stored-data injection fixtures vô hại.
- [ ] Có regression sau nâng ORM/driver/DB/search library.
- [ ] Step 4 chỉ ghi bài, readback và status; QA nội dung chuyên môn thuộc Step 6.

## 21. Câu hỏi tự đánh giá

**Câu 1.** Stored data isolation là gì?

**Trả lời:** Là bảo đảm dữ liệu đã lưu chỉ được đọc, sửa, liên kết, sao chép hoặc xuất trong phạm vi tenant/principal/resource/field được cấp quyền, xuyên qua cả DB và các hệ thống dẫn xuất.

**Câu 2.** Tại sao query đã parameterize vẫn có thể làm lộ tenant khác?

**Trả lời:** Parameterization bảo vệ cú pháp SQL, nhưng nếu query không scope theo tenant/resource hoặc DB role có quyền rộng, nó vẫn có thể trả rows ngoài quyền.

**Câu 3.** UUID khó đoán có thay object-level authorization không?

**Trả lời:** Không. ID là reference, không phải capability có quyền tự động; phải kiểm tra tenant/resource permissions.

**Câu 4.** Tenant ID client gửi có thể dùng trực tiếp khi lọc SQL không?

**Trả lời:** Chỉ sau khi server xác minh caller được phép truy cập tenant đó và tạo trusted context. Format UUID không chứng minh membership.

**Câu 5.** Ưu nhược của shared-table tenancy?

**Trả lời:** Vận hành và migrations tập trung, thường phù hợp quy mô lớn; đổi lại phải kiểm soát predicates/RLS, joins, FKs, cache/index và runtime roles rất chặt.

**Câu 6.** Composite foreign key giúp gì?

**Trả lời:** Một FK dạng (tenant_id, customer_id) giúp ngăn order A tham chiếu customer B, tạo database invariant cho quan hệ cùng tenant.

**Câu 7.** RLS USING và WITH CHECK khác nhau thế nào?

**Trả lời:** USING kiểm soát row cũ được thấy/chọn làm target; WITH CHECK kiểm tra row mới sau INSERT/UPDATE có được phép hay không.

**Câu 8.** Vì sao ENABLE RLS chưa đủ nếu app dùng table owner?

**Trả lời:** Table owner có thể bypass theo mặc định nếu không FORCE RLS; superuser/BYPASSRLS còn có ngoại lệ. Runtime role và permissions phải được cấu hình đúng.

**Câu 9.** FORCE RLS có hạn chế superuser/BYPASSRLS không?

**Trả lời:** Không. Không nên dùng những roles này cho web runtime.

**Câu 10.** Vì sao một RLS permissive policy rộng có thể nguy hiểm?

**Trả lời:** Nhiều permissive policies có thể kết hợp theo OR, làm policy rộng mở thêm rows dù một tenant policy khác nhìn có vẻ chặt.

**Câu 11.** Vì sao SET LOCAL phù hợp với pooled connection hơn session-level SET trong nhiều trường hợp?

**Trả lời:** Tenant context ở transaction scope được khôi phục khi transaction kết thúc, giảm nguy cơ connection reused giữ context của request trước. Vẫn cần test pool/driver semantics và cleanup.

**Câu 12.** Custom GUC app.tenant_id có bảo vệ chống mọi SQL injection không?

**Trả lời:** Không. Nó truyền context tới RLS; arbitrary SQL execution có thể làm thay đổi setting tùy quyền. Parameterization và least privilege vẫn bắt buộc.

**Câu 13.** Vì sao query JOIN cần cả tenant dimension?

**Trả lời:** JOIN chỉ theo resource ID có thể nối row thuộc tenant khác nếu keys không global unique hoặc quan hệ thiếu tenant FK.

**Câu 14.** Một query COUNT(*) có thể rò rỉ dữ liệu không?

**Trả lời:** Có. Số lượng, facets hoặc existence errors có thể tiết lộ metadata tenant khác dù không trả bản ghi.

**Câu 15.** Có nên SELECT toàn row rồi ẩn field bí mật trong JSON serializer?

**Trả lời:** Không nên như mặc định. Tốt hơn chỉ đọc cần thiết, áp role/column-level permissions hoặc views, giảm blast radius trong logs/cache.

**Câu 16.** Vì sao cache key cần scope?

**Trả lời:** Cache chung theo resource ID có thể trả dữ liệu cho tenant/role sai, đặc biệt nếu IDs trùng hoặc permissions thay đổi. Scope và invalidation cần theo threat model.

**Câu 17.** Vector store có thể làm lộ tenant B dù SQL có RLS không?

**Trả lời:** Có. Embeddings/chunks và retrieval filters là hệ thống dẫn xuất riêng, cần tenant/document ACL và không được lấy context từ câu hỏi tự do.

**Câu 18.** Một stored displayName là trusted HTML vì đã lưu trong DB chưa?

**Trả lời:** Chưa. Nó vẫn là user text; cần textContent hoặc output encoding theo DOM/HTML sink.

**Câu 19.** Stored SQL/NoSQL filter có an toàn vì được lưu trong DB không?

**Trả lời:** Không. Cần typed grammar/allowlist và query parameterization khi sử dụng; không ghép raw filter string thành cú pháp.

**Câu 20.** Vì sao worker cần tenant context riêng?

**Trả lời:** Worker không tự có HTTP session; phải xác thực nguồn job, lấy trusted scope và reset context, tránh xử lý sai tenant giữa jobs/retries.

**Câu 21.** RLS có tự bảo vệ database backup không?

**Trả lời:** Không. Physical backup/snapshot thường chứa nhiều tenants; cần encryption, access control, retention và restore policies riêng.

**Câu 22.** Một API trả 403 sau khi xử lý request chứng minh không mutate tenant B chưa?

**Trả lời:** Chưa. Phải kiểm tra DB/queue/cache state thực tế vì side effect có thể xảy ra trước authorization.

**Câu 23.** Khi nào cần database per tenant thay vì shared tables?

**Trả lời:** Khi threat model/compliance, credential blast radius, residency, backup/restore, performance isolation hoặc khách hàng yêu cầu ranh giới mạnh hơn; phải đánh đổi chi phí vận hành và routing.

**Câu 24.** Vì sao phải test bằng runtime DB role thay vì migration superuser?

**Trả lời:** Superuser có thể bypass RLS, còn migration role có quyền rộng; test chỉ bằng role đó không phản ánh policy thực tế áp với request.

**Câu 25.** Khi một principal được thêm hoặc gỡ khỏi tenant, cache và jobs cần làm gì?

**Trả lời:** Theo chính sách, invalidate/recheck access, điều chỉnh pending jobs, không dùng stale permissions để truy cập dữ liệu, và audit thay đổi quyền.

**Câu 26.** Một signed URL đã phát hành cho file của tenant A có những rủi ro gì?

**Trả lời:** URL có thể bị chia sẻ/rò rỉ; TTL, object scope, revocation strategy và authorization lúc phát hành cần phù hợp, tránh log full signed URL.

**Câu 27.** Vì sao xóa tenant cần xử lý search index, cache và exports?

**Trả lời:** Các nơi đó lưu bản sao/dẫn xuất; xóa rows DB chưa chắc xóa mọi dữ liệu đang truy cập được hoặc những artifact còn tồn tại theo retention.

**Câu 28.** Các bất biến quan trọng nhất của stored data isolation là gì?

**Trả lời:** Scope từ trusted context, đọc/ghi chỉ trong quyền, quan hệ không chéo tenant, runtime role hạn chế, derived stores không leak, missing context fail closed, và stored data vẫn được xử lý như untrusted khi đi vào mỗi interpreter mới.

## Kết luận

**Stored data isolation là ranh giới quyền xuyên suốt vòng đời dữ liệu, không chỉ là một điều kiện WHERE trong SQL.** Một ứng dụng muốn bảo vệ nhiều tenants cần phối hợp **tenant-aware data model**, **foreign key/uniqueness invariants**, **parameterized queries**, **object-level authorization**, **database roles và RLS khi phù hợp**, cùng sự kiểm soát của connection pool, workers, exports, caches, search/vector indices, backups và support tools.

Đừng nhầm một row đã được lưu với một row đã được cấp quyền; đừng nhầm dữ liệu được SQL parameterize với quyền truy cập đúng; và đừng coi nội dung đọc lại từ database là code đáng tin. Mỗi query và mỗi downstream sink đều phải bảo đảm hai điều: **người nhận có quyền với dữ liệu này**, và **dữ liệu vẫn được coi là dữ liệu, không trở thành cú pháp/lệnh có quyền ngoài ý định**. Khi kiểm thử xuyên các tenants, principals, roles, sessions và asynchronous workflows, đội phát triển có thể chứng minh lớp database và những nơi lưu dữ liệu dẫn xuất thực sự giữ ranh giới đã hứa.








