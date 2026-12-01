# Database account least privilege: giới hạn quyền của ứng dụng tại tầng cơ sở dữ liệu

## 1. Vì sao tài khoản database phải có quyền tối thiểu?

Một ứng dụng kết nối cơ sở dữ liệu bằng một **database account**, tức danh tính mà database engine dùng để xác định quyền truy cập và thực hiện thao tác. Account đó có thể là user/password truyền thống, role được cấp cho một service principal, workload identity hoặc danh tính xác thực thông qua hạ tầng cloud.

**Least privilege (nguyên tắc đặc quyền tối thiểu)** yêu cầu account chỉ có **những quyền thực sự cần** để thực hiện đúng nhiệm vụ, trên **đúng đối tượng dữ liệu**, trong **đúng phạm vi môi trường và thời gian**. Ví dụ: API cho phép xem đơn hàng không cần quyền `DROP TABLE`; worker gửi email không cần quyền đọc bảng thông tin thanh toán; tài khoản chạy ứng dụng hằng ngày không cần quyền thay đổi schema.

Trong mô-đun **Injection Prevention**, bài **“Database account least privilege”** thuộc chương **Database layer** là một biện pháp **giảm thiểu thiệt hại khi ranh giới ứng dụng bị vượt qua**. Nếu một truy vấn SQL hoặc NoSQL bị injection, kẻ tấn công có thể tìm cách khiến database thực hiện thao tác dưới **quyền hiện có của kết nối ứng dụng**. Giới hạn quyền DB làm giảm tập thao tác khả dụng, nhưng **không sửa lỗ hổng injection** và không tự phân quyền theo từng user/tenant.

Bài liên hệ với SQL/NoSQL injection, OS command, LDAP, XPath, template, XSS và prompt injection theo nguyên lý chung: **dữ liệu không tin cậy không được nâng thành chỉ dẫn có quyền lực**. Ở tầng database, nguyên lý này được củng cố bằng quyền truy cập mà database thực sự thực thi, chứ không chỉ bằng việc API “dự kiến sẽ không gọi” một câu SQL nguy hiểm.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **login/account**, **role**, **privilege**, **object ownership** và **authorization ở tầng nghiệp vụ**.
2. Thiết kế các account riêng cho API read-only, API ghi dữ liệu, background worker, migration và DBA.
3. Cấp quyền chính xác theo database/schema/table/view/column/sequence/function, thay vì cấp quyền toàn hệ thống.
4. Cấu hình và đánh giá least privilege trong PostgreSQL, MySQL, SQL Server và MongoDB.
5. Nhận diện nguy cơ quyền thừa qua `PUBLIC`, role membership, stored procedure, `SECURITY DEFINER`, default grants và chức năng file/network.
6. Kết hợp quyền DB với parameterized queries, Row-Level Security (RLS), tenant scope và ACL của ứng dụng.
7. Quản lý secrets, vòng đời tài khoản, credential rotation, monitoring và permission drift.
8. Viết test chứng minh account **làm được việc được phép** và **bị database từ chối** khi vượt quyền.

## 2. Mô hình rủi ro: ứng dụng thực hiện lệnh dưới quyền nào?

Xét một API tìm đơn hàng. Service đăng nhập DB bằng account `orders_api` rồi gọi:

```sql
SELECT id, status
FROM orders.orders
WHERE tenant_id = $1 AND id = $2;
```

Nếu tài khoản `orders_api` chỉ có quyền đọc dữ liệu cần thiết, database không cho nó thay đổi schema hay xóa bảng. Nếu cùng account lại là superuser, một lỗi injection có thể ảnh hưởng nghiêm trọng hơn nhiều.

```mermaid
flowchart TD
    A["Request/queue data không tin cậy"] --> B["API validation + authorization"]
    B --> C["Parameterized SQL / typed query API"]
    C --> D["DB connection: service identity"]
    D --> E{"Privileges hiệu lực"}
    E -->|"Trong quyền"| F["Tables/views/functions được duyệt"]
    E -->|"Ngoài quyền"| G["Database DENY / permission error"]
    F --> H["Row-level policy và service ACL"]
    H --> I["Kết quả hợp lệ"]
    A -.->|"Injection nếu app ghép cú pháp"| C
```

**Giới hạn bảo vệ quan trọng:** nếu account có quyền `SELECT` trên bảng chứa dữ liệu của tất cả tenant, một lỗ hổng query injection vẫn có thể đọc nhiều hàng dù account không có `DROP TABLE`. **Least privilege theo đối tượng** và **authorization theo hàng/bản ghi** là hai lớp khác nhau.

### Một số khái niệm không được nhầm

| Khái niệm | Ý nghĩa | Điểm kiểm tra |
| --- | --- | --- |
| Login/service identity | Ai chứng thực khi mở kết nối | Credential/IAM đúng workload và môi trường |
| Role | Tập quyền có thể được cấp cho account khác | Membership, inheritance, khả năng grant tiếp |
| Privilege/permission | Được `SELECT`, `INSERT`, `EXECUTE`... trên đối tượng nào | Scope và thao tác cần thiết |
| Owner | Chủ sở hữu schema/table/function/object | Có thể có quyền thay đổi object ngoài các GRANT thông thường |
| Database superuser/admin | Có khả năng quản trị hoặc vượt nhiều kiểm soát | Không dùng làm credential runtime |
| Business authorization | End user có quyền xem/sửa record nào | Service ACL, tenant/owner và trạng thái record |
| Network access | Workload có thể kết nối DB từ đâu | Firewall, private endpoint, TLS, database authentication |
| Secret management | Account credential được tạo/cấp/thu hồi thế nào | Rotation, expiry, không hardcode |

## 3. Lập inventory trước khi cấp GRANT

Không bắt đầu bằng câu hỏi “Ứng dụng cần role `readWrite` hay `db_owner`?”. Hãy bắt đầu bằng **những thao tác thực tế** từng workload cần làm.

Ví dụ một hệ thống đơn hàng có bốn thành phần:

| Workload | Đường dữ liệu | Tác vụ hợp lệ | Quyền không nên có |
| --- | --- | --- | --- |
| `orders_query_api` | HTTP xem đơn hàng | Đọc view/bảng đã duyệt, theo tenant | `INSERT`, `UPDATE`, `DELETE`, DDL, quản trị |
| `orders_command_api` | HTTP tạo/đổi trạng thái đơn | Đọc dữ liệu tối thiểu, `INSERT`/`UPDATE` ở đối tượng cụ thể | `DROP`, `ALTER`, `CREATE ROLE`, bảng ngoài domain |
| `notification_worker` | Queue gửi thông báo | Đọc một view chứa trường cần gửi, cập nhật trạng thái công việc riêng | Đọc toàn bộ payment data, xóa đơn, schema owner |
| `migration_runner` | Pipeline được phê duyệt | Thay schema và cập nhật cấu trúc trong cửa sổ triển khai | Dùng liên tục trong API runtime |
| `security_auditor` | Kiểm tra quyền/điều tra | Xem metadata hoặc audit views theo policy | Ghi đơn hàng, quản lý mọi login |

Một account chung cho API, worker, migration và batch job thường có quyền bằng **hợp tất cả yêu cầu**, tức lớn hơn nhu cầu của từng workload.

### Quy trình xác định quyền

1. Liệt kê endpoint, queue consumer và job.
2. Liệt kê SQL/NoSQL operations thực sự được chúng gọi.
3. Gắn mỗi operation với database, schema, table/view/column, function hoặc sequence.
4. Xác định thao tác `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `EXECUTE` và quyền cấu trúc thực sự cần.
5. Tách account theo **workload, môi trường, domain và mức tin cậy**.
6. Kiểm tra phụ thuộc: insert tự tăng ID có thể cần sequence privilege tùy cơ chế; query `RETURNING` có thể cần quyền đọc cột trả về.
7. Cấp quyền tối thiểu, chạy integration tests, chỉ bổ sung quyền khi có bằng chứng thiếu.
8. Ghi nhận chủ sở hữu và lý do của mỗi grant.

**Không dùng lỗi “permission denied” như lý do ngay lập tức cấp toàn bộ quyền trên schema.** Điều tra câu lệnh và object thiếu quyền, sửa đúng grant rồi test lại.

## 4. Thiết kế vai trò theo chức năng, không theo tiện lợi

### 4.1. Phân tách tài khoản runtime và migration

```text
                DBA / IaC / security admin
                           |
               tạo roles và đặt policy
                           |
            +--------------+--------------+
            |                             |
    migration identity              runtime identities
    (được phê duyệt)                (không DDL/GRANT)
            |                             |
       owner/DDL privileges          SELECT / INSERT /
                                     UPDATE giới hạn
```

Tài khoản chạy ứng dụng không cần `CREATE TABLE` chỉ vì dự án dùng ORM. ORM có thể tự khởi tạo hoặc sửa schema ở môi trường phát triển, nhưng **production runtime** nên tắt schema auto-update và để pipeline migration riêng thực hiện thay đổi đã review.

### 4.2. Đọc và ghi có thể là hai identity khác nhau

Một endpoint chỉ trả dashboard có thể kết nối bằng role read-only, trong khi một command service dùng role có quyền ghi trên vài bảng. Cách tách này giúp sự cố ở read API không tự trở thành khả năng sửa dữ liệu.

Không nhất thiết phải tạo một role cho từng HTTP route: số role quá lớn cũng gây khó quản trị. Mức tách hợp lý là nơi **phạm vi quyền, trách nhiệm, độ nhạy dữ liệu hoặc mức rủi ro** khác nhau rõ rệt.

### 4.3. Không cấp quyền quản trị cho tài khoản dùng connection pool

Tránh cho runtime nhận:

- Superuser hoặc database owner.
- `CREATEDB`, `CREATEROLE`, `ALTER SYSTEM` hay những quyền quản trị tương đương.
- `GRANT OPTION` hoặc quyền thay đổi quyền của actor khác.
- Quyền DDL như `CREATE`, `ALTER`, `DROP` nếu không có tác vụ runtime hợp lệ.
- Quyền đọc mọi schema/bảng mặc định chỉ “để debug”.
- Quyền file/network/extension/UDF/unsafe language mà workload không cần.
- Vai trò được phép tắt audit/security controls hoặc bypass RLS.

Tên permission thay đổi theo engine. Hãy kiểm tra **quyền hiệu lực**, bao gồm membership và object ownership, chứ không chỉ nhìn tên role.

## 5. PostgreSQL: tách owner, runtime role và login

PostgreSQL dùng **roles**: một role có thể có khả năng `LOGIN` hoặc chỉ đóng vai trò nhóm quyền. Owner của object có quyền đặc biệt đối với object đó; các quyền này không được thể hiện đơn giản bằng một dòng `GRANT`.

### 5.1. Mẫu vai trò

Ví dụ giả định DBA/provisioning đã tạo database và schema `orders`. Đoạn SQL dưới **chỉ minh họa chính sách**, phải được DBA áp trong môi trường kiểm thử/triển khai phù hợp; không dùng literal password trong source:

```sql
-- Chạy dưới provisioning identity có quyền phù hợp.
CREATE ROLE orders_owner NOLOGIN;
CREATE ROLE orders_runtime NOLOGIN;
CREATE ROLE orders_readonly NOLOGIN;

-- Login identities cho hai workload khác nhau.
-- Authentication/password/IAM được cấp riêng bởi secret manager.
CREATE ROLE orders_api LOGIN;
CREATE ROLE orders_reports LOGIN;

GRANT orders_runtime TO orders_api;
GRANT orders_readonly TO orders_reports;
```

Một role `NOLOGIN` không thể mở kết nối độc lập nhưng có thể nhận quyền rồi được cấp làm membership cho login. Quyền **hiệu lực** còn phụ thuộc semantics inheritance và cấu hình membership trên phiên bản PostgreSQL đang dùng; xác minh bằng đăng nhập thực tế của ứng dụng.

**Giữ quyền sở hữu ở một role khác với runtime.** Nếu `orders_api` là owner của bảng, việc `REVOKE DELETE` thông thường không biến nó thành account chỉ có quyền đọc/ghi hạn chế; ownership mang nhiều khả năng thay đổi object.

### 5.2. Cấp đúng schema và table privileges

Giả sử schema `orders` và bảng `orders.orders` đã được migration tạo, trong đó:

```text
orders.orders:
  id
  tenant_id
  customer_id
  state
  created_at
  internal_note
```

Có thể thiết kế grants:

```sql
-- Quyền tra cứu đối tượng trong schema.
GRANT USAGE ON SCHEMA orders
TO orders_runtime, orders_readonly;

-- API command đọc các cột cần thiết.
GRANT SELECT (id, tenant_id, customer_id, state, created_at)
ON TABLE orders.orders TO orders_runtime;

-- Chỉ cho tạo một số cột nghiệp vụ.
GRANT INSERT (tenant_id, customer_id, state)
ON TABLE orders.orders TO orders_runtime;

-- Chỉ cho sửa trạng thái; không có quyền sửa tenant_id.
GRANT UPDATE (state)
ON TABLE orders.orders TO orders_runtime;

-- API reporting chỉ đọc một phạm vi cột cho phép.
GRANT SELECT (id, tenant_id, state, created_at)
ON TABLE orders.orders TO orders_readonly;
```

**Đây là ví dụ column privileges**, không phải toàn bộ quyền cần thiết cho mọi SQL của ứng dụng. Nếu `UPDATE` có điều kiện trên cột khác hoặc `INSERT ... RETURNING` trả cột bổ sung, quyền `SELECT` tương ứng có thể cần; phải kiểm tra trên phiên bản PostgreSQL và câu truy vấn thực.

Tránh:

```sql
-- KHÔNG KHUYẾN NGHỊ cho runtime:
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA orders
-- TO orders_api;
```

`ALL PRIVILEGES` lớn hơn nhu cầu phần lớn API và cấp rộng cho nhiều table có thể đưa dữ liệu nhạy cảm/đối tượng mới vào phạm vi mà không được review.

### 5.3. Sequence, schema CREATE và các quyền ẩn

Nếu bảng dùng sequence để tạo ID (ví dụ cơ chế `SERIAL`/`nextval`), câu `INSERT` có thể yêu cầu quyền phù hợp trên **sequence**. Một grant cần thiết có thể có dạng:

```sql
-- Chỉ khi insert thật sự dùng sequence cụ thể này.
GRANT USAGE ON SEQUENCE orders.order_id_seq
TO orders_runtime;
```

Không cấp `USAGE ON ALL SEQUENCES` nếu chỉ một sequence được dùng. Với identity columns, database engine có thể áp semantics quyền khác so với việc gọi `nextval` trực tiếp; test trên DDL và version triển khai.

`USAGE ON SCHEMA` cho phép tìm các object được phân quyền trong schema; nó **không tự cấp** `SELECT` cho mọi table hoặc `CREATE` object trong schema. Ngược lại, role được cấp `CREATE ON SCHEMA` có thể tạo object và gây ảnh hưởng đáng kể đến các tên object/functions trong ứng dụng nếu `search_path` không được kiểm soát.

### 5.4. Future tables, default privileges và quyền PUBLIC

Các grant hiện tại **không mặc định** áp cho mọi bảng tạo mới trong tương lai. PostgreSQL có `ALTER DEFAULT PRIVILEGES`, nhưng phạm vi của nó liên quan **role tạo object, schema và kiểu object**. Ví dụ:

```sql
-- Minh họa trong schema chuyên biệt chỉ chứa dữ liệu đọc.
-- orders_owner phải là role tạo future tables phù hợp.
ALTER DEFAULT PRIVILEGES FOR ROLE orders_owner
IN SCHEMA orders_reports
GRANT SELECT ON TABLES TO orders_readonly;
```

**Không áp blanket default SELECT cho một schema trộn dữ liệu public và dữ liệu nhạy cảm**. Mỗi migration thêm bảng mới phải được đánh giá quyền đọc/ghi; default grants là công cụ tự động hóa, không phải lý do bỏ review.

PostgreSQL cũng có pseudo-role `PUBLIC` áp dụng cho tất cả roles. Một số privileges trên database/schema/function có thể được cấp mặc định tùy version và object. Khi audit:

- Kiểm tra grants cho `PUBLIC` và những roles rộng khác.
- Kiểm tra quyền `EXECUTE` trên functions; một function có quyền cao có thể tạo đường thực thi khác với đọc bảng trực tiếp.
- Đánh giá quyền `CREATE` trong schema có trên `search_path`, nhất là ở deployment nâng cấp từ phiên bản cũ.
- Không chạy `REVOKE` blanket trên database/schema đang phục vụ nhiều thành phần mà chưa kiểm tra tác động; điều chỉnh theo inventory và rollout plan.

## 6. PostgreSQL: kiểm tra quyền thực tế, không chỉ GRANT script

Một file migration chứa dòng `GRANT` chưa chứng minh database production có đúng quyền. Role có thể nhận quyền qua membership, default privileges, owner hoặc grant từ một lần triển khai trước.

### 6.1. Truy vấn audit hữu ích

```sql
-- Session hiện tại thực sự đang dùng role nào?
SELECT session_user, current_user;

-- Một số thuộc tính nhạy cảm của roles.
SELECT rolname, rolcanlogin, rolsuper,
       rolcreatedb, rolcreaterole, rolbypassrls
FROM pg_roles
WHERE rolname IN (
  'orders_api', 'orders_reports',
  'orders_runtime', 'orders_readonly'
);

-- Ví dụ kiểm tra quyền hiệu lực cho một đối tượng.
SELECT
  has_schema_privilege(
    'orders_api', 'orders', 'USAGE'
  ) AS can_use_schema,
  has_table_privilege(
    'orders_api', 'orders.orders', 'SELECT'
  ) AS can_select_orders,
  has_table_privilege(
    'orders_api', 'orders.orders', 'DELETE'
  ) AS can_delete_orders,
  has_table_privilege(
    'orders_api', 'orders.orders', 'TRUNCATE'
  ) AS can_truncate_orders;
```

Với **column-level** grants, `has_table_privilege(..., 'SELECT')` không thay thế kiểm tra tất cả cột và câu query thực; dùng thêm `has_column_privilege` khi cần. Các function này giúp audit nhưng không phản ánh mọi policy row-level và logic bên trong function được phép gọi.

### 6.2. Kiểm tra membership và quyền được thừa kế

```sql
-- Thông tin trực quan về role memberships.
SELECT
  member_role.rolname AS member_name,
  granted_role.rolname AS granted_role_name
FROM pg_auth_members membership
JOIN pg_roles member_role
  ON member_role.oid = membership.member
JOIN pg_roles granted_role
  ON granted_role.oid = membership.roleid
WHERE member_role.rolname IN (
  'orders_api', 'orders_reports'
);
```

Trên một số phiên bản PostgreSQL mới, membership có các thuộc tính inheritance/set/admin khác nhau. Báo cáo trên chỉ liệt kê **liên kết membership**, chưa đủ kết luận privilege được áp dụng ngay trong session. Cần xem chi tiết options trên version đang chạy và thực hiện negative tests dưới **chính login production**.

### 6.3. Vì sao nên dùng negative tests?

Hãy thử bằng account ứng dụng trong **test database** (với các table/fixture giả):

- `SELECT` đúng cột và scope dự kiến → thành công.
- `INSERT`/`UPDATE` đúng bảng/cột nếu workload cần → thành công.
- `DELETE`, `TRUNCATE`, `ALTER TABLE`, `DROP TABLE` khi không được phép → bị database từ chối.
- Truy cập bảng nhạy cảm khác → bị database từ chối.
- `CREATE ROLE` hoặc thay cấu hình database → bị từ chối.
- Gọi một privileged function không được duyệt → bị từ chối.

Đừng tự thử những thao tác thay đổi dữ liệu nguy hiểm trên database production để “chắc chắn”. Dùng database test cô lập, dữ liệu không nhạy cảm và transaction rollback khi phù hợp.

## 7. Row-Level Security và tenant scoping trong PostgreSQL

**Least privilege ở mức table/column không giải quyết mọi trường hợp nhiều tenant.** Account có `SELECT` trên `orders.orders` có thể thấy hàng của nhiều tenant nếu không có chính sách row-level hoặc điều kiện truy vấn tương ứng.

PostgreSQL hỗ trợ **Row-Level Security (RLS)**, cho phép chính sách trên table giới hạn những hàng mà role được đọc/thay đổi.

### 7.1. Ví dụ khái niệm về tenant policy

Giả sử cột `tenant_id` là UUID và application chạy dưới role **không phải owner** của bảng, không có `BYPASSRLS`.

```sql
-- Chạy bằng role owner/migration, không bởi API runtime.
ALTER TABLE orders.orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy
ON orders.orders
FOR ALL
TO orders_runtime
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
```

Trong ví dụ này, giá trị tenant được đọc từ **một transaction-local session setting**. Một cách đặt có tham số hóa từ backend là:

```js
// Pseudocode cho PostgreSQL driver hỗ trợ transaction.
// tenantId phải đến từ authentication/authorization context tin cậy.
const client = await pool.connect();
try {
  await client.query("BEGIN");
  await client.query(
    "SELECT set_config('app.tenant_id', $1, true)",
    [trustedTenantId]
  );

  const result = await client.query(
    "SELECT id, state FROM orders.orders WHERE id = $1",
    [validatedOrderId]
  );

  await client.query("COMMIT");
  return result.rows;
} catch (error) {
  await client.query("ROLLBACK");
  throw error;
} finally {
  client.release();
}
```

**Giới hạn quan trọng của ví dụ:** `app.tenant_id` là một **custom PostgreSQL setting**, không phải secret hay trust boundary không thể thay đổi. Nếu kẻ tấn công đạt khả năng thực thi **SQL tùy ý trong cùng DB session**, họ có thể cố đổi setting đó; do vậy không được coi RLS dựa riêng vào một GUC do ứng dụng set là hàng rào tuyệt đối chống SQL injection.

### 7.2. RLS là defense in depth, không thay authorization

- Tenant ID được lấy từ **server-authenticated context**, không từ query parameter/header tự khai.
- Role app không được là superuser, owner không chịu RLS trong một số tình huống, hoặc có `BYPASSRLS`.
- Table owner thường có thể bypass RLS trừ khi dùng `FORCE ROW LEVEL SECURITY` phù hợp. Vì vậy owner/runtime nên tách biệt.
- `USING` quyết định hàng được nhìn thấy/được target bởi thao tác; `WITH CHECK` bảo vệ hàng mới/sau update theo policy.
- Với connection pool, session-level context có thể rò giữa request; dùng transaction-local setting và bảo đảm rollback/commit/cleanup.
- Nếu policy dựa trên claim có thể bị client sửa hoặc SQL injection thay đổi, chính sách có thể bị lách. Tùy mức bảo mật, cân nhắc **database identities tách theo tenant**, signed context được kiểm chứng bằng thành phần an toàn, schema/database isolation hoặc lớp service kiểm soát chặt hơn.
- Kiểm thử bằng **hai tenant độc lập** và chính account runtime, gồm cả `SELECT`, `INSERT`, `UPDATE` và `DELETE`.

**Không coi một `WHERE tenant_id = ...` ở mọi query là lý do bỏ test RLS, và cũng không coi RLS là lý do nối SQL tùy ý.** Query binding và authorization của service vẫn là biện pháp chính.

## 8. Functions, views và quyền thực thi gián tiếp

Một account không có quyền trực tiếp `UPDATE` một bảng vẫn có thể thực hiện tác động nếu nó được `EXECUTE` một function hoặc procedure có quyền cao.

### 8.1. PostgreSQL SECURITY DEFINER

Một PostgreSQL function có thể chạy với quyền của **function owner** khi được khai báo `SECURITY DEFINER`. Đây là công cụ hợp lệ khi cần đóng gói một thao tác đặc quyền rất hẹp, nhưng cũng là vị trí phải review cẩn thận.

```sql
-- Minh họa thiết kế function được cấp quyền có kiểm soát.
-- Tên function và schema là do server quản lý.
-- Không dùng body này làm business implementation.
CREATE FUNCTION orders.read_health()
RETURNS integer
LANGUAGE sql
SECURITY INVOKER
AS $fn$
  SELECT 1
$fn$;

-- Chỉ cấp thực thi cho workload có nhu cầu.
REVOKE ALL ON FUNCTION orders.read_health() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION orders.read_health()
TO orders_runtime;
```

Ví dụ dùng **`SECURITY INVOKER`** để nhấn mạnh mặc định tốt khi không cần nâng quyền. Nếu một function thật sự cần `SECURITY DEFINER`:

1. Owner function phải là role ít quyền hơn DBA/superuser nếu có thể.
2. `search_path` phải được cố định vào schema đáng tin; không để schema do caller có quyền tạo object đứng trước.
3. Không ghép input vào SQL source; dùng typed parameters và dynamic SQL an toàn nếu thực sự cần.
4. Chỉ `GRANT EXECUTE` cho role cụ thể được phép; đánh giá `PUBLIC` và default privileges của function.
5. Test mọi argument, quyền owner, error path và side effects.
6. Không expose một function nhận raw table name, command hoặc arbitrary SQL text làm “cổng” qua ACL.

### 8.2. Views cũng cần review quyền

View có thể giảm số cột hoặc hàng mà account được thấy. Nhưng cần hiểu **quyền của view owner, security invoker mode, row security và semantics theo engine/version**.

Ví dụ, một reporting service chỉ nên đọc:

```sql
-- View do owner/migration duyệt.
CREATE VIEW orders_reports.order_status_summary AS
SELECT tenant_id, state, count(*) AS total
FROM orders.orders
GROUP BY tenant_id, state;

GRANT SELECT
ON orders_reports.order_status_summary
TO orders_readonly;
```

**Cần thêm chính sách tenant cho view này:** ví dụ tổng hợp toàn bộ tenant có thể làm lộ số liệu của các tenant khác nếu service không kiểm soát phạm vi. Một view không tự động bảo đảm tenant isolation chỉ vì nó ít cột hơn bảng nguồn. Hãy thiết kế filter/authorization đúng mức và kiểm thử qua identity của consumer.

### 8.3. Stored procedures và ownership chaining ở engine khác

SQL Server, MySQL và các hệ CSDL khác có mô hình thực thi procedure/view dưới quyền owner/definer hoặc caller. Cấp `EXECUTE` trên một procedure có quyền cao có thể tạo đường truy cập gián tiếp đến bảng mà runtime không có quyền trực tiếp.

**Đừng chỉ audit các quyền SELECT/UPDATE trên tables.** Cần liệt kê functions/procedures, UDFs, extensions và cơ chế dynamic SQL có thể đưa dữ liệu client thành cú pháp.

## 9. MySQL: cấp quyền theo database, table và host identity

MySQL account thường bao gồm thành phần **user và host** trong danh tính, ví dụ `'orders_api'@'app.internal'`; cách host được khớp/xác thực còn phụ thuộc cấu hình triển khai.

Giả sử account đã được provisioning tạo và secret cấp riêng, DBA có thể cấp quyền trên **một bảng cụ thể**:

```sql
-- Chỉ là ví dụ GRANT cho tài khoản đã tồn tại.
GRANT SELECT (id, tenant_id, customer_id, state)
ON store.orders
TO 'orders_api'@'app.internal';

GRANT INSERT (tenant_id, customer_id, state)
ON store.orders
TO 'orders_api'@'app.internal';

GRANT UPDATE (state)
ON store.orders
TO 'orders_api'@'app.internal';
```

Cần xem xét:

- Account đó thực sự match đúng host mà application kết nối; không mở rộng host thành `'%'` chỉ để xử lý lỗi cấu hình.
- Không grant quyền quản trị như `FILE`, `CREATE USER`, `SUPER` hoặc các quyền quản trị/DDL không cần theo phiên bản MySQL.
- Không grant `GRANT OPTION` cho runtime.
- Đánh giá quyền gián tiếp qua roles; `SHOW GRANTS` cần được thực hiện trên đúng account.
- Nếu ứng dụng gọi stored procedure/function hoặc view với `SQL SECURITY DEFINER`, kiểm tra cả quyền definer.
- `UPDATE` theo column là một phần quyền; một câu SQL có thể cần quyền đọc những cột khác trong `WHERE`/kết quả.
- Không xem MySQL host pattern là biện pháp duy nhất để xác thực nguồn; cấu hình TLS/network/secret vẫn cần phù hợp.

### Kiểm tra grant

```sql
-- Thực hiện bởi DBA/auditor trong môi trường được cấp phép.
SHOW GRANTS FOR 'orders_api'@'app.internal';
```

**Không sao chép SQL ví dụ này sang production nguyên xi** nếu tên schema/table, nhu cầu quyền, host identity hoặc hình thức xác thực khác. Thử bằng chính connection của ứng dụng và điều chỉnh **đúng đối tượng**.

## 10. SQL Server: dùng database roles có phạm vi rõ

Microsoft SQL Server phân biệt server-level logins, database users, database roles và object permissions. Tránh biến application user thành thành viên của `sysadmin` hoặc `db_owner` chỉ để giải quyết một yêu cầu đọc/ghi.

Ví dụ minh họa một database role giới hạn trên bảng `dbo.Orders`:

```sql
-- Chạy trong database mục tiêu, bằng quyền quản trị phù hợp.
CREATE ROLE orders_api_role;

GRANT SELECT ON OBJECT::dbo.Orders
TO orders_api_role;

GRANT INSERT ON OBJECT::dbo.Orders
TO orders_api_role;

-- Chỉ cho cập nhật cột State theo policy.
GRANT UPDATE ON OBJECT::dbo.Orders (State)
TO orders_api_role;

-- Giả định database user đã tồn tại.
ALTER ROLE orders_api_role ADD MEMBER orders_api_user;
```

Ở ứng dụng thật, có thể thay quyền table-wide `SELECT` bằng quyền column/view phù hợp. `db_datareader` và `db_datawriter` là các fixed roles tiện lợi nhưng có thể mở rộng quyền đến nhiều bảng ngoài phạm vi một service; chỉ dùng khi đã đánh giá chính xác quyền hiệu lực.

### Các điểm cần kiểm tra ở SQL Server

- Membership của database roles và server roles.
- Quyền `CONTROL`, `ALTER`, `IMPERSONATE`, `EXECUTE` và quyền trên schema.
- Stored procedures, ownership chaining, `EXECUTE AS` và module signing khi có quyền nâng.
- Row-Level Security/filter predicates nếu hệ thống nhiều tenant.
- Cross-database ownership chaining hoặc linked servers nếu có.
- Logins/workload identities, connection string và secret rotation.
- Kiểm thử trong database thực dùng, không đánh đồng tên role ở các database khác nhau.

**Không dùng `DENY` một cách máy móc để “sửa” một role được cấp quá rộng.** Mô hình quyền hiệu lực có các ngoại lệ và tương tác với ownership/membership; thiết kế dễ hiểu hơn thường là **thu hồi grant quá rộng rồi cấp quyền tối thiểu có chủ đích**.

## 11. MongoDB: custom role cho collection cụ thể

Trong MongoDB, các built-in roles như `read` hoặc `readWrite` có thể phù hợp với một số database/workload, nhưng quyền của chúng có thể rộng hơn nhu cầu một API chỉ thao tác **một collection**. Nếu yêu cầu hẹp, hãy thiết kế **custom role**.

Ví dụ MongoDB shell, chạy bằng tài khoản quản trị quyền phù hợp:

```js
use store

db.createRole({
  role: "orders_api_role",
  privileges: [
    {
      resource: { db: "store", collection: "orders" },
      actions: ["find", "insert", "update"],
    }
  ],
  roles: [],
});
```

Sau đó provisioning có thể cấp role này cho một service user cụ thể. Đừng cấp quyền `dropCollection`, `createCollection`, `remove`, admin hoặc quản lý user nếu workload không cần.

### Không nhầm role với NoSQL injection policy

```js
// KHÔNG AN TOÀN nếu rawFilter là object do client gửi.
db.collection("orders").find(rawFilter);
```

Một account chỉ có `find` vẫn có thể đọc quá nhiều tài liệu trong collection nếu ứng dụng pass một predicate bất kỳ. **Least privilege theo collection không thay tenant filtering và operator allowlist.**

Thiết kế tốt hơn:

```js
const order = await db.collection("orders").findOne({
  tenantId: trustedTenantId,
  orderId: { $eq: validatedOrderId },
});
```

`trustedTenantId` đến từ authentication context, `validatedOrderId` được kiểm tra định dạng và quyền; object query do code quyết định. Cần dùng thêm collection/database isolation hoặc chính sách riêng nếu risk model yêu cầu ranh giới cứng giữa tenants.

## 12. Least privilege giảm hậu quả injection như thế nào?

Giả sử có một lỗi ở service `orders_api` cho phép dữ liệu không tin cậy thay đổi cú pháp truy vấn. Tác động có thể khác nhau theo các quyền account thực sự có.

| Tình huống | Account quyền rộng | Account least privilege | Điều vẫn còn nguy hiểm |
| --- | --- | --- | --- |
| SQL injection trong SELECT | Có thể đọc nhiều schema/bảng | Bị giới hạn các bảng/cột được cấp | Có thể đọc dữ liệu nhạy cảm **trong bảng vẫn được phép** |
| Injection cố thay đổi dữ liệu | Có thể UPDATE/DELETE nhiều bảng | Không thể ghi bảng chỉ đọc hoặc cột không được cấp | Vẫn sửa được dữ liệu thuộc phạm vi write grant |
| Cố thay schema | Runtime owner/admin có thể DDL | DDL bị database từ chối | Khai thác logic query/DDL gián tiếp qua function |
| Tác động qua stored function | Function quyền cao có thể mở rộng ảnh hưởng | Chỉ callable functions đã duyệt | `SECURITY DEFINER` kém an toàn vẫn là đường bypass |
| Đọc secret trong database | Có thể truy cập bảng credentials/config | Bị từ chối khi không có grant | Secret đặt trong bảng đã được cấp vẫn có nguy cơ lộ |
| Lệnh file/network qua DB | Có thể tận dụng đặc quyền DB mạnh | Giảm khả năng truy cập chức năng đặc biệt | Cần kiểm soát extension/UDF/procedures và hạ tầng |
| Truy cập tenant khác | Nếu không có row-level boundary, vẫn có thể | RLS/tenant isolation có thể hỗ trợ | Policy phụ thuộc context do SQL injection có thể sửa vẫn bị lách |

**Không tuyên bố least privilege “chặn SQL injection”.** Nó là **damage containment**, không ngăn ứng dụng biến input thành truy vấn. Bản vá chính vẫn là **parameterized query, allowlist SQL identifiers/operators, input validation, kiểm tra quyền nghiệp vụ và thay đổi thiết kế sink**.

### Defense in depth đúng thứ tự

1. Client gửi **giá trị dữ liệu**, không chọn SQL source tùy ý.
2. Service kiểm tra schema và authorization.
3. SQL/NoSQL builder giữ cấu trúc truy vấn do developer kiểm soát.
4. Database account chỉ có quyền cần thiết trên những objects cụ thể.
5. Row-level/tenant policy thêm một lớp khi phù hợp.
6. Credentials/network/audit/quota giảm các đường lạm dụng còn lại.

Không một lớp nào là lý do bỏ lớp khác.

## 13. Account riêng theo tác vụ: read API, worker và báo cáo

### 13.1. Read-only API

Một API tra cứu công khai nên dùng account:

- Chỉ `SELECT` các bảng/views cần thiết.
- Không `UPDATE`, `DELETE`, `INSERT` hoặc DDL.
- Không `EXECUTE` những functions ghi dữ liệu/nâng quyền ngoài hợp đồng.
- Có timeout, max rows, concurrency quotas và tenant/field authorization phù hợp.
- Không chứa credential của migration trong cùng process/env.

**Cảnh báo:** `SELECT` có thể tốn CPU/I/O hoặc làm lộ dữ liệu; read-only không có nghĩa vô hại. Query injection, truy vấn quá rộng hoặc N+1 vẫn có thể gây DoS.

### 13.2. Background worker

Worker gửi thông báo có thể chỉ cần view `pending_notifications` và cập nhật trạng thái giao hàng trong bảng riêng. Không cấp quyền toàn bộ `orders` chỉ vì worker cần một email/ID. Có thể thiết kế **outbox/event schema** để worker nhận dữ liệu tối thiểu, giảm bề mặt quyền.

### 13.3. Reporting và analytics

Reporting thường cần dữ liệu rộng hơn API transaction. Hãy dùng:

- Account read-only riêng, phạm vi views/data marts cụ thể.
- Read replica/warehouse với dữ liệu đã loại hoặc giảm nhạy cảm khi có thể.
- Giới hạn truy vấn, concurrency và exports.
- Chính sách truy cập PII/tenant rõ ràng.

Một API search report nhận raw filter phải tiếp tục chống injection, ngay cả khi account là read-only.

### 13.4. Maintenance và migrations

Migration identity cần quyền DDL trong thời điểm triển khai nhưng **không dùng cho API thường trực**. Không để dịch vụ tự chạy `CREATE/ALTER TABLE` khi khởi động production bằng quyền quản trị không cần thiết. Đảm bảo:

- Pipeline migration có review/approval phù hợp.
- Credential được cấp theo job, có TTL/rotation khi khả thi.
- Migration ghi lại sự thay đổi schema và grants.
- Khi job kết thúc, credential/quyền tạm được thu hồi.
- Runtime không có cách đọc lại secret của migration.

## 14. Secrets, network và hạ tầng: account không đứng một mình

### 14.1. Quản lý credentials

Least privilege áp dụng cả cho **khả năng lấy và sử dụng credential**:

- Dùng secret manager hoặc identity federation/workload identity khi nền tảng hỗ trợ.
- Không hardcode DB password trong source code, Docker image, tài liệu, log hoặc environment dump được chia sẻ.
- Credential dev/staging/prod tách biệt; không dùng cùng một admin account.
- Mỗi service có identity riêng để có thể audit/revoke mà không ảnh hưởng tất cả hệ thống.
- Rotate theo quy trình có kiểm thử connection pool; giảm rủi ro credential bị lưu lâu.
- Khi nghi ngờ lộ khóa, revoke/rotate và kiểm tra session/token đang hoạt động.
- Theo dõi role membership và quyền thực tế sau khi rotate hoặc failover.

### 14.2. Giới hạn đường mạng và TLS

Một credential chỉ dùng được từ một số mạng/host/endpoint giảm rủi ro khi bị lộ. Thiết lập theo hệ thống:

- Private network/firewall/security groups.
- TLS và xác thực server certificate theo chuẩn của driver/hạ tầng.
- Không expose database ra Internet chỉ để kết nối từ máy developer nếu không có giải pháp kiểm soát.
- Hạn chế DB admin endpoints, backup/restore interfaces và management APIs.
- Tách runtime credentials khỏi công cụ quản trị trong CI/CD.

**Mạng nội bộ không làm raw SQL trở thành an toàn.** Một service nội bộ bị khai thác vẫn chạy dưới quyền DB account của chính nó.

### 14.3. Cloud IAM và managed database

Với hệ thống cloud, database roles và cloud IAM cùng tồn tại nhưng **không phải cùng một permission layer**. Một workload identity được phép lấy database token/connect không nhất thiết đã có quyền `SELECT` trên bảng. Ngược lại, DB account có quyền rộng sẽ vẫn nguy hiểm nếu credential bị cấp nhầm cho workload khác.

Audit cần đối chiếu **IAM cấp quyền kết nối/secret**, **database grants**, **network policy** và **application authorization**.

## 15. Quyền hiệu lực thay đổi theo thời gian: drift và kiểm soát thay đổi

Một account có thể từng được cấp đúng quyền nhưng dần trở nên quá rộng sau các đợt sửa lỗi khẩn cấp:

```text
Tuần 1: app_api chỉ SELECT/INSERT trên orders
Tuần 2: cấp quyền SELECT toàn schema để debug
Tuần 3: thêm role từ reporting
Tuần 4: migration tạo bảng chứa PII mới
Tuần 5: không ai thu hồi quyền tạm
```

Đây là **privilege drift**.

### Cách quản trị

1. Quản lý grants bằng migration/IaC hoặc cấu hình có version control.
2. Quy định người/nhóm có quyền phê duyệt grant.
3. Mỗi yêu cầu mở rộng quyền phải nêu **workload, object, operation, lý do và thời hạn**.
4. Đối chiếu **desired-state permissions** với quyền hiệu lực định kỳ.
5. Thu hồi grant không còn dùng và phát hiện orphan accounts.
6. Kiểm tra default grants, PUBLIC, ownership và function execute sau mỗi migration.
7. Tự động hóa negative permission tests trong pipeline trước release.
8. Ghi nhận quyền tạm và cảnh báo khi hết hạn nhưng chưa được thu hồi.

Không tự động chạy `REVOKE` trên production nếu không biết đường dữ liệu phụ thuộc; dùng test/staging, lên kế hoạch rollout, giám sát lỗi và rollback có kiểm soát.

### Tín hiệu cảnh báo đáng chú ý

- Runtime login vừa trở thành owner của table/schema.
- Runtime được thêm vào role admin/DDL mới.
- Một function mới chạy dưới quyền definer cao và public execute.
- Schema hoặc database vừa được cấp quyền cho `PUBLIC` ngoài chủ đích.
- Tài khoản read-only bắt đầu chạy câu `UPDATE`/`DELETE`.
- Account cũ vẫn kết nối sau khi workload đã ngừng hoạt động.
- Service kết nối bằng tài khoản migration khi pool chính bị lỗi.
- Audit logs có hành vi access bất thường tới bảng ngoài domain.

## 16. Kiểm thử account least privilege trên database thật của môi trường test

**Không thể chứng minh least privilege chỉ bằng việc đọc file GRANT hoặc mock repository.** Hãy kết nối bằng **chính service identity** của môi trường test, thực hiện các thao tác hợp lệ/vượt quyền trong một database chứa dữ liệu giả, và đối chiếu kết quả.

### 16.1. Ma trận kiểm thử

| Test case | Workload/account | Kỳ vọng |
| --- | --- | --- |
| Login đúng | Runtime API | Kết nối qua network/TLS/secret policy được phép |
| Login bằng secret đã revoke | Credential cũ | Từ chối |
| SELECT đúng bảng/cột | Read API | Thành công |
| INSERT đúng bảng/cột | Command API | Thành công theo schema và quota |
| UPDATE cột được cấp | Command API | Thành công trên record có quyền |
| UPDATE cột đặc quyền | Command API | Permission denied |
| DELETE khi không cấp | API read/command | Permission denied |
| TRUNCATE bảng | Runtime API | Permission denied |
| CREATE/ALTER/DROP TABLE | Runtime API | Permission denied |
| CREATE ROLE hoặc GRANT | Runtime API | Permission denied |
| SELECT bảng ngoài domain | Runtime API | Permission denied |
| SELECT cột nhạy cảm không được cấp | Reporting | Permission denied |
| Gọi function nâng quyền chưa duyệt | Runtime API | Permission denied |
| Đọc bảng qua view được duyệt | Reporting | Thành công, không lộ dữ liệu ngoài scope |
| Multi-tenant SELECT | Runtime API | Tenant A không thấy record B |
| Multi-tenant INSERT/UPDATE | Runtime API | Không ghi record thuộc tenant B |
| RLS thiếu tenant context | Runtime API | Không tự trả tất cả rows |
| SQL injection regression | Endpoint API | Input không thành SQL source; quyền DB là lớp phụ |
| NoSQL operator injection | MongoDB API | Không pass raw predicate; collection scope đúng |
| Sequence/identity insert | Command API | Đủ quyền chính xác, không grant rộng |
| Migrations riêng | Migration job | DDL thành công theo approval |
| DDL bằng runtime | Runtime API | Bị từ chối |
| Account bị cấp role ngoài ý muốn | Audit pipeline | Cảnh báo drift |
| Connection pool context | Hai request tenant khác nhau | Không rò session/tenant context |
| Schema mới | Runtime role | Không có grant ngoài policy mặc định |
| Credential rotation | App pool | Chuyển credential an toàn, không fallback admin |
| High load | Read-only account | Timeout/rate/concurrency limits có hiệu lực |
| Logging | Permission error | Không lộ password/connection string/PII |

### 16.2. Test ứng dụng: giả lập truy vấn có và không có quyền

Ví dụ minh họa Node.js dùng PostgreSQL driver `pg`. Bộ test này **phải chạy trên một database test cô lập**, đăng nhập bằng credential của `orders_api`, không chạy với admin account.

```js
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import pg from "pg";

// TEST_DATABASE_URL phải là kết nối test của orders_api.
// Không lưu URL chứa password vào source hoặc log.
if (!process.env.TEST_DATABASE_URL) {
  throw new Error("TEST_DATABASE_URL_REQUIRED");
}
const pool = new pg.Pool({
  connectionString: process.env.TEST_DATABASE_URL,
  max: 2,
});

beforeAll(async () => {
  const { rows } = await pool.query("SELECT current_user");
  if (rows[0]?.current_user !== "orders_api") {
    throw new Error("WRONG_TEST_DATABASE_IDENTITY");
  }
});

afterAll(async () => {
  await pool.end();
});

describe("orders_api database privileges", () => {
  it("cho phép đọc trường được duyệt", async () => {
    const result = await pool.query(
      "SELECT id, state FROM orders.orders LIMIT 1"
    );
    expect(Array.isArray(result.rows)).toBe(true);
  });

  it("từ chối xóa dữ liệu khi không có DELETE grant", async () => {
    // Không đụng dữ liệu production: test DB riêng,
    // transaction rollback để tránh tác động ngoài ý định.
    const client = await pool.connect();
    try {
      await client.query("BEGIN");

      await expect(
        client.query(
          "DELETE FROM orders.orders WHERE FALSE"
        )
      ).rejects.toMatchObject({ code: "42501" });

      // PostgreSQL transaction sẽ ở trạng thái lỗi;
      // phải ROLLBACK, không tiếp tục query trên tx này.
    } finally {
      await client.query("ROLLBACK").catch(() => {});
      client.release();
    }
  });
});
```

**Quan trọng về ví dụ:**

- `42501` là SQLSTATE `insufficient_privilege` của PostgreSQL. Test chỉ đáng tin nếu role **thật sự không có DELETE**; nếu role có DELETE, câu DELETE có thể chạy dù `WHERE id` không tìm thấy hàng.
- Ví dụ có guard không cho chạy nếu thiếu `TEST_DATABASE_URL`, kiểm tra `current_user` và đóng pool bằng `afterAll`. Phải cấu hình URL tới **test database đã xác minh độc lập**; một biến URL trỏ nhầm production vẫn là rủi ro dù tên biến bắt đầu bằng `TEST_`.
- Câu `DELETE ... WHERE FALSE` không dự định xóa hàng nào nhưng vẫn cần privilege `DELETE`, giúp kiểm tra permission mà không phụ thuộc kiểu dữ liệu của ID. Không lấy điều đó làm lý do chạy thử trên production.
- Transaction rollback giúp kiểm soát side effect nếu có thay đổi, nhưng **không nên thử lệnh destructive trên dữ liệu thật** để xác minh.
- Test `SELECT` không chứng minh tenant isolation nếu không có dữ liệu hai tenant; phải thêm fixture và assertion riêng.
- Một unit test mock DB chỉ chứng minh cách code gọi driver, **không chứng minh database grants**.
- Nếu dùng column-level privileges, kiểm tra cả câu query thực, sequence và functions mà ORM tạo.

### 16.3. Không cho lỗi permission bị biến thành “xin mọi quyền”

Khi test fails:

```text
ERROR: permission denied for relation orders
```

Quy trình đúng:

1. Xác nhận role thực dùng: `current_user` và quyền membership.
2. Xác định statement, table/function/sequence và operation thiếu quyền.
3. Đối chiếu nhu cầu nghiệp vụ; có thể câu SQL/ORM đang truy cập quá nhiều cột.
4. Cân nhắc sửa query/view trước khi mở grant rộng.
5. Chỉ cấp đúng quyền cần thiết bằng migration đã review.
6. Chạy lại cả **positive tests** và **negative tests**; bảo đảm không vô tình mở `DELETE` hoặc schema khác.
7. Ghi lại lý do/owner/expiry nếu grant chỉ là tạm thời.

## 17. Những trường hợp dễ cấp thừa quyền trong ORM và framework

Một số ORM/framework có tính năng tiện lợi nhưng tạo áp lực phải cấp quyền lớn hơn dự kiến.

### 17.1. Tự cập nhật schema lúc startup

Khi ORM được cấu hình auto-sync/auto-migrate trong production, ứng dụng có thể yêu cầu `CREATE/ALTER/DROP`. Thay vì nâng quyền runtime, tách schema migration thành pipeline có identity riêng và tắt behavior auto-DDL lúc serving.

### 17.2. Repository “full CRUD” theo mặc định

Một repository được sinh tự động có phương thức `deleteAll`, `updateMany` hoặc truy vấn không lọc. Dù endpoint hiện tại chỉ gọi `findById`, account không nên có quyền xóa bảng chỉ vì API repository hỗ trợ phương thức ấy.

**Application code API surface** và **database permission surface** cần được đánh giá riêng; lớp repository tồn tại không có nghĩa mọi operation nên có quyền.

### 17.3. SELECT * và dữ liệu nhạy cảm

ORM đôi khi sinh `SELECT *`, khiến service cần `SELECT` nhiều cột hơn thực sự sử dụng, bao gồm PII hoặc secrets. Có thể thay bằng projection/view cụ thể hoặc query liệt kê cột.

### 17.4. Dynamic migrations trong tests

Một số integration tests chạy bằng admin connection để tự tạo bảng, rồi dùng cùng connection test API. Khi đó tests có thể **bỏ sót việc runtime role không có quyền**. Tách:

- Admin/migration identity tạo schema/fixture.
- Runtime identity thực hiện các query cần kiểm tra.
- Auditor đọc privilege catalog/metrics.

Không để test framework “giúp” đăng nhập thay account runtime.

### 17.5. Functions và triggers

Một thao tác `INSERT` có thể kích hoạt trigger hoặc function, làm thay đổi các bảng khác. Cần review side effects, ownership/definer context, quyền của caller và các code path nghiệp vụ. Không đoán từ một câu `INSERT INTO orders` rằng đó là thay đổi duy nhất.

## 18. Phân biệt database least privilege và các biện pháp khác

| Biện pháp | Giảm rủi ro chính | Không thay thế |
| --- | --- | --- |
| Parameterized SQL/NoSQL query builder | Input không trở thành query syntax | Quyền object/tenant |
| Input/schema validation | Kiểu, định dạng, giới hạn giá trị | Query binding và ACL |
| DB least privilege | Giới hạn operations/objects mà service identity có thể thao tác | Chống injection ngay từ source |
| Row-Level Security | Giới hạn hàng theo policy trong DB | Việc xác thực tenant context, injection safety |
| Application authorization | Quyết định end user được làm gì với record | DB grants/phòng vệ khi service lỗi |
| Network segmentation | Giới hạn nơi có thể kết nối DB | Permission bên trong DB |
| Secret management | Bảo vệ credential, rotation và attribution | Granular object permissions |
| Logging/audit | Phát hiện và điều tra hoạt động bất thường | Ngăn hành động trái quyền trước khi xảy ra |
| Encryption at rest | Bảo vệ dữ liệu trên media theo threat model | Account đang có quyền SELECT dữ liệu rõ |
| Backup/restore | Phục hồi sau sự cố/xóa nhầm | Ngăn lộ dữ liệu hoặc injection |

**Một hệ thống an toàn cần nhiều ranh giới cùng đúng**, không có một giải pháp “cấp role hẹp rồi mọi lỗi injection đều vô hại”.

### Ví dụ thực tế tổng hợp

Một dịch vụ xem hóa đơn:

1. Nhận `invoiceId` theo schema và giới hạn độ dài.
2. Xác minh principal/tenant từ session.
3. Dùng SQL parameterization với `WHERE tenant_id = $1 AND id = $2`.
4. Kết nối bằng role chỉ có `SELECT` trên view hoặc các cột cần thiết.
5. Đảm bảo RLS/tenant policy nếu hệ thống dùng nó.
6. Giới hạn số rows/time và không trả trường nhạy cảm ngoài quyền.
7. Ghi audit event không chứa token hoặc raw SQL.
8. Test yêu cầu hợp lệ, ID thuộc tenant khác và thao tác `DELETE` bị từ chối.

Từng bước giảm một nhóm rủi ro khác nhau.

## 19. Các hiểu lầm thường gặp

- **“Prepared statements là đủ nên không cần hạn chế DB account.”** Query injection và các lỗi quyền khác vẫn có thể xảy ra ở code khác; least privilege giảm phạm vi tác động.
- **“Read-only account không gây hại.”** Nó vẫn có thể lộ thông tin mà role được phép đọc hoặc gây query DoS.
- **“Account có SELECT trên bảng nghĩa user được xem mọi hàng.”** Tenant/object authorization phải được kiểm tra riêng.
- **“Database role tên `read_only` chắc chắn chỉ đọc.”** Quyền hiệu lực phụ thuộc grant, membership, owner, functions và version.
- **“REVOKE DELETE khỏi owner là đủ.”** Owner có khả năng đặc biệt; cần tách ownership khỏi runtime.
- **“Service cần ORM nên phải cấp DDL.”** Production schema migrations nên dùng pipeline và identity riêng.
- **“Một role dùng chung cho mọi service dễ quản trị hơn và an toàn như nhau.”** Nó có phạm vi blast radius lớn và khó phân biệt trách nhiệm.
- **“Schema USAGE tự cấp SELECT.”** Các loại quyền được quản lý khác nhau.
- **“GRANT SELECT ON ALL TABLES là least privilege.”** Nó có thể mở cả dữ liệu không cần hoặc bảng mới.
- **“Role không có DELETE trực tiếp thì không thể xóa dữ liệu.”** Function/procedure được cấp EXECUTE có thể có side effect tùy definer/invoker.
- **“RLS tự xác minh tenant ID.”** Policy phụ thuộc nguồn context; session variable do SQL tùy ý sửa có thể bị lách.
- **“Mọi DB đều có cùng GRANT syntax.”** PostgreSQL, MySQL, SQL Server và MongoDB có privilege models khác nhau.
- **“MySQL host filter thay authentication/TLS.”** Đó chỉ là một phần của chính sách kết nối.
- **“Một view ít cột luôn giữ đúng tenant.”** View có thể gom/trả dữ liệu của nhiều tenant nếu không filter theo policy.
- **“Stored procedure với SECURITY DEFINER luôn an toàn.”** Chủ sở hữu, search_path, EXECUTE grants và dynamic SQL đều phải review.
- **“Credential đã ở secret manager thì không cần xoay.”** Vẫn cần quản lý vòng đời, incident response và thu hồi role cũ.
- **“IaC có đúng grants nên production chắc đúng.”** Hotfix, manual grants và default privileges gây drift.
- **“Unit test repository PASS chứng minh database permission đúng.”** Phải chạy integration test dưới chính runtime account.
- **“Không cần kiểm tra quyền sau khi update schema.”** Object mới, view/function mới và membership có thể mở quyền ngoài ý định.
- **“Một lần cấp quyền đủ dùng thì không cần audit lại.”** Quyền phải được kiểm kê theo thay đổi nghiệp vụ, môi trường và dependencies.

## 20. Checklist triển khai: Database account least privilege

1. Có inventory mọi workload kết nối DB, account, database/schema, môi trường và owner phụ trách không?
2. Runtime account có tách khỏi admin/migration/backup/analytics identities không?
3. Query-only service có role read-only thực sự, không có quyền DML/DDL/GRANT ngoài nhu cầu không?
4. Command service có `INSERT`/`UPDATE` đúng table/column và chỉ có `DELETE` khi nghiệp vụ thật sự cần không?
5. Schema/table/sequence/function/view privileges có được cấp cụ thể thay vì `ALL PRIVILEGES`/toàn schema không?
6. Runtime có tránh superuser, `db_owner`, `sysadmin`, `CREATEROLE`, `GRANT OPTION`, `BYPASSRLS` và quyền quản trị tương đương không?
7. Object owners có tách khỏi runtime login, tránh owner bypass nhiều kiểm soát không?
8. PostgreSQL `PUBLIC` grants, search_path, default privileges và role memberships có được audit trên phiên bản chạy thực không?
9. MySQL account host scopes, SQL SECURITY DEFINER, global privileges và role grants có được review không?
10. SQL Server server roles, database roles, ownership chaining, impersonation/procedures và linked databases có được kiểm tra không?
11. MongoDB có custom collection-level role khi built-in role quá rộng; không pass raw operator objects từ client không?
12. Ứng dụng có dùng **parameterized queries**, allowlist identifiers/operators, không nối raw SQL/NoSQL từ request không?
13. Caller có bị giới hạn theo principal/tenant/owner/action, không chỉ theo role của DB connection không?
14. Nếu dùng RLS, policy có áp cho đúng runtime role, không bị owner/superuser bypass và tenant context có được bảo vệ không?
15. Functions/procedures/triggers và views được `EXECUTE`/`SELECT` có được review side effects/quyền definer không?
16. Credentials có nằm trong secret manager/IAM, tách môi trường/workload, có rotation và revoke process không?
17. Database endpoint có private network/TLS/authentication chính xác theo deployment không?
18. Schema migrations có chạy qua pipeline được duyệt, không tự auto-DDL bằng runtime không?
19. Grants có được quản lý theo version/IaC và so sánh định kỳ với quyền hiệu lực để phát hiện drift không?
20. Positive tests đã chứng minh mọi thao tác hợp lệ hoạt động với **runtime identity thật** chưa?
21. Negative tests đã chứng minh runtime không thể `DELETE`, `TRUNCATE`, `ALTER/DROP`, đọc bảng ngoài domain hay grant quyền mới không?
22. Tests có bao gồm SQL injection regression, hai tenants, RLS context leak và query performance quotas không?
23. Khi đổi schema, thêm view/function hoặc mở quyền mới, có chạy lại permission matrix trên môi trường tương đương production không?
24. Permission errors và audit logs có tránh lộ password, connection string, raw user data và secret không?
25. Khi phát hiện grant quá rộng, có quy trình thu hồi an toàn kèm rollout, monitoring và rollback được phê duyệt không?

**Nguyên tắc cốt lõi:** **database account của một workload chỉ được làm đúng công việc mà workload ấy cần**. Hãy tách identity runtime khỏi owner và migration, cấp quyền chính xác theo object/operation, kiểm soát các đường quyền gián tiếp như functions và views, kết hợp row-level và business authorization, rồi **kiểm chứng bằng cả thao tác được phép lẫn thao tác bị database từ chối**. Least privilege không thay thế phòng chống injection ở application code; nó làm giảm hậu quả khi một lớp khác thất bại và tạo ranh giới có thể kiểm tra độc lập.
