# SQL view: lớp truy vấn có kiểm soát và giới hạn của nó trong phòng chống injection

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **SQL view** là gì, phân biệt view thông thường, materialized view, bảng gốc và truy vấn dùng view.
2. Hiểu cách view giúp **đóng gói phép JOIN, phép tính, tập cột và tập dòng**, giảm việc ứng dụng phải tự ghép SQL phức tạp.
3. Phân biệt **view như lớp trừu tượng truy vấn** với **view như ranh giới cấp quyền**; chỉ ra vì sao một view không tự ngăn SQL injection.
4. Kết hợp **parameterized query**, allowlist cho SQL identifiers, least-privilege database roles, object/tenant authorization và row-level security (RLS).
5. Nhận biết sự khác biệt giữa **quyền của view owner/definer** và **quyền của người gọi/invoker** trong PostgreSQL, MySQL và các hệ quản trị khác.
6. Giải thích tác động của **predicate pushdown, `security_barrier`, leakproof functions** và vì sao tối ưu hóa query có thể quan trọng với view dùng để che dữ liệu.
7. Dùng **`WITH CHECK OPTION`** khi phù hợp cho updatable views, và không nhầm nó với kiểm soát `INSERT/UPDATE/DELETE` đầy đủ.
8. Hiểu giới hạn của **column projection/masking**, aggregate views, materialized views, caching và snapshot freshness.
9. Thiết kế và kiểm thử một API nhiều tenant dùng view an toàn: policy quyền, connection pooling, tenant context, migration và negative tests.
10. Xác định điểm cần review ở toàn bộ đường đi: **HTTP → service → SQL query/view → base tables → response/log/export**.

## 1. SQL view là gì?

**SQL view** là một đối tượng cơ sở dữ liệu biểu diễn một **truy vấn đã được định nghĩa sẵn** dưới dạng bảng logic. Khi ứng dụng `SELECT` từ view thông thường, database sử dụng định nghĩa view để tạo kết quả dựa trên các đối tượng nguồn và cơ chế tối ưu hóa của hệ quản trị.

Ví dụ một hệ thống bán hàng có bảng `sales.orders` chứa nhiều cột nội bộ:

```sql
-- PostgreSQL: bảng nguồn minh họa.
CREATE TABLE sales.orders (
    id            bigint PRIMARY KEY,
    tenant_id     uuid NOT NULL,
    customer_id   bigint NOT NULL,
    status        text NOT NULL,
    total_cents   bigint NOT NULL,
    fraud_score   numeric(5,2),
    internal_note text,
    created_at    timestamptz NOT NULL DEFAULT now()
);
```

Một API danh sách đơn hàng chỉ cần vài trường; thay vì `SELECT *`:

```sql
CREATE VIEW reporting.order_list AS
SELECT
    id,
    tenant_id,
    status,
    total_cents,
    created_at
FROM sales.orders;
```

Ứng dụng có thể:

```sql
SELECT id, status, total_cents
FROM reporting.order_list
WHERE tenant_id = $1 AND status = $2
ORDER BY created_at DESC
LIMIT $3;
```

Đoạn `$1`, `$2` và `$3` là placeholder của một **prepared/parameterized statement** theo cú pháp PostgreSQL driver. Giá trị được binding riêng, **không nối vào source SQL**.

**View có hai lợi ích rõ ràng:**

- Đóng gói tập trường và biểu thức truy vấn, giúp caller sử dụng một giao diện ổn định.
- Có thể tạo **điểm cấp quyền riêng** để role chỉ thấy các cột/hàng mà view chủ động công bố, khi database privileges được cấu hình thích hợp.

Nhưng view **không tự động** ngăn caller tạo SQL injection ở lệnh `SELECT FROM view`, và không tự động xác minh người gọi có quyền xem tenant hoặc bản ghi cụ thể.

## 2. View khác bảng, CTE và materialized view thế nào?

| Khái niệm | Bản chất | Dữ liệu được lưu riêng? | Rủi ro cần quan tâm |
| --- | --- | --- | --- |
| **Base table** | Lưu dữ liệu vật lý theo DB engine | Có | Quyền bảng, RLS, DML, secrets |
| **Normal SQL view** | Định nghĩa truy vấn có tên | Thông thường không lưu toàn bộ kết quả như bảng riêng | View owner/invoker, schema drift, predicate pushdown |
| **Materialized view** | Kết quả truy vấn được lưu và cần cơ chế refresh | Có | Snapshot stale, quyền trên dữ liệu đã materialize, refresh |
| **CTE (`WITH`)** | Biểu thức truy vấn cục bộ của một statement | Không phải đối tượng quyền độc lập như view | Query construction, optimization, scope |
| **Stored procedure/function** | Chương trình database có tham số/hành vi | Không tương đương view | Dynamic SQL, `SECURITY DEFINER`, side effects |
| **Application DTO** | Đối tượng dữ liệu trong code | Không phải DB object | Schema, authorization, serialization |

Lưu ý: cách optimizer xử lý normal view hoặc CTE phụ thuộc DBMS và phiên bản; “view là SQL được thay văn bản nguyên xi” chỉ là mô hình tư duy gần đúng, không mô tả tất cả hành vi tối ưu hóa.

**Normal view không phải bản sao dữ liệu riêng.** Một `SELECT` trên view có thể tác động trực tiếp lên base tables theo database transaction và isolation level.

**Materialized view không tự cập nhật mọi thay đổi của bảng nguồn**. Nó có thể giữ bản snapshot cũ cho tới khi refresh; policy quyền và phạm vi dữ liệu phải được thiết kế trên **đối tượng đã được materialize**, không giả định RLS của base table sẽ tự động lọc mọi query tới snapshot.

## 3. SQL view nằm ở ranh giới nào trong injection prevention?

Với API nhiều tenant, đường đi thường là:

```mermaid
flowchart TD
    A["HTTP/GraphQL request"] --> B["Authenticate principal"]
    B --> C["Authorize tenant, action, object"]
    C --> D["Validate typed filters, pagination, sort"]
    D --> E["Parameterized SELECT trên view"]
    E --> F["View definition + database privileges"]
    F --> G["Base tables / RLS / optimizer"]
    G --> H["Result rows"]
    H --> I["DTO + output encoding / audit"]
```

Có ít nhất **bốn ngữ pháp/quyền khác nhau**:

1. **HTTP data**: `status`, `tenantId`, `sort` và `limit` có thể bị user kiểm soát.
2. **SQL statement do ứng dụng phát ra**: dấu `?` hoặc `$1` phải nhận dữ liệu qua parameter binding; tên bảng/cột/sort direction được chọn từ trusted allowlist.
3. **View definition**: được tạo bằng migration/quy trình database có đặc quyền, không phải phần do client tự viết.
4. **Database authorization**: roles, grants, ownership, RLS, `SELECT`/`UPDATE` permissions và policy tenant.

SQL view chỉ tác động đến phần ba và có thể giúp phần bốn. Một view không loại bỏ nhu cầu phòng vệ ở phần hai hoặc authorization ở phần một.

> Nguyên tắc: **View là một thành phần của thiết kế quyền dữ liệu và giao diện truy vấn; parameterization vẫn là lớp chính chống SQL injection.**

## 4. View không tự chữa SQL injection

Ví dụ một API chuyển status từ HTTP thành SQL:

```javascript
// KHÔNG AN TOÀN: view vẫn bị sử dụng trong SQL được nối chuỗi.
const sql =
  "SELECT id, total_cents FROM reporting.order_list " +
  "WHERE status = '" + req.query.status + "'";
const rows = await db.query(sql);
```

Thay `sales.orders` bằng `reporting.order_list` không biến `status` thành dữ liệu. Câu query vẫn được dựng bằng nối chuỗi, và input có thể làm thay đổi cú pháp SQL nếu driver/database diễn giải kết quả.

Cách đúng với thư viện `pg` của Node.js:

```javascript
const result = await pool.query(
  `SELECT id, total_cents
    FROM reporting.order_list
    WHERE tenant_id = $1 AND status = $2
    ORDER BY created_at DESC
    LIMIT $3`,
  [trustedTenantId, validatedStatus, pageSize]
);
```

Trong ví dụ trên:

- `trustedTenantId` lấy từ authenticated/authorized tenant context, **không tin tham số tenant của HTTP**.
- `validatedStatus` là giá trị theo enum/contract.
- `pageSize` là integer được server giới hạn; một số DB drivers hỗ trợ bind cho LIMIT/OFFSET theo dialect.
- Cấu trúc SQL và view name do server kiểm soát.
- Query tiếp tục cần **database privileges và object authorization**.

Khi dùng ORM, điều tương tự áp dụng: ORM truy vấn qua view vẫn phải tránh raw SQL interpolation và những APIs như `unsafeRaw` với input.

## 5. View như lớp chỉ công bố những cột cần thiết

Một view có thể giúp giảm bề mặt lộ dữ liệu:

```sql
CREATE VIEW reporting.order_public AS
SELECT
    id,
    tenant_id,
    status,
    total_cents,
    created_at
FROM sales.orders;
```

View **không** đưa `fraud_score` hoặc `internal_note` vào tập cột được công bố. Nếu caller chỉ có quyền `SELECT` view và **không có quyền bảng nguồn**, một query hợp lệ của caller không được đọc trực tiếp hai cột ẩn thông qua base table.

Điều kiện then chốt:

- Role của ứng dụng phải **thực sự không có quyền** truy cập base table/column nhạy cảm qua các grant khác, inherited roles hoặc endpoint khác.
- Các view/functions/procedures khác không vô tình tiết lộ lại dữ liệu đó.
- View được cấp quyền đúng schema/role và định nghĩa không dùng `SELECT *` một cách thiếu kiểm soát.
- Nếu view dựa trên owner quyền cao, phải xem quyền owner và các function được gọi trong definition.
- Không rò dữ liệu qua **error messages, logging, aggregation, side channels hoặc response khác**.

Không nên trình bày view là **data masking tự động**. Việc bỏ cột khỏi `SELECT` chỉ là **projection**. Masking/redaction có thể cần biểu thức riêng và chính sách người gọi.

## 6. Ví dụ phân quyền PostgreSQL theo view

Giả sử dùng role `api_readonly`, schema `sales` chứa bảng nguồn, `reporting` chứa view. Đây là **mẫu tư duy quản trị**, không phải script triển khai nguyên xi cho production:

```sql
-- Chạy bằng vai trò quản trị schema phù hợp.
CREATE VIEW reporting.order_public AS
SELECT id, tenant_id, status, total_cents, created_at
FROM sales.orders;

-- Quyền vào schema chứa view.
GRANT USAGE ON SCHEMA reporting TO api_readonly;

-- Role API chỉ được SELECT đối tượng view này.
GRANT SELECT ON reporting.order_public TO api_readonly;

-- Không cấp SELECT trên sales.orders cho api_readonly.
-- Cần kiểm tra grants hiện hữu, inherited roles và PUBLIC.
```

**Không có một dòng `REVOKE` duy nhất bảo đảm role không còn quyền bảng**. Cần audit effective privileges, role membership, database defaults và những đường truy cập khác.

Đối với **default PostgreSQL view privilege model**, view thường tham chiếu bảng nguồn dưới quyền của **view owner** chứ không đơn giản thay bằng quyền caller trên từng base table. Do đó:

- View owner phải có quyền cần thiết với nguồn.
- Caller cần quyền `SELECT` trên view.
- Caller không nhất thiết cần `SELECT` trực tiếp trên base table, nếu view hoạt động theo owner context mặc định và quyền khác không yêu cầu.
- **RLS** trên base table có thể được đánh giá theo **view owner** trong mô hình này. Nếu owner bypass RLS hoặc là table owner không chịu FORCE RLS, kết quả có thể rộng hơn bạn kỳ vọng.

**Dùng role owner riêng với quyền tối thiểu**, tránh dùng superuser hoặc role có `BYPASSRLS` làm owner cho view dữ liệu nhạy cảm khi không thật sự cần.

## 7. SQL SECURITY DEFINER và INVOKER: các DBMS khác nhau

Không có một quy tắc thống nhất áp dụng nguyên xi cho mọi database.

| DBMS | Điểm cần xem | Hệ quả |
| --- | --- | --- |
| PostgreSQL | View owner context mặc định; `security_invoker` trên phiên bản hỗ trợ | Quyền bảng nguồn và RLS context có thể thay đổi |
| MySQL | `SQL SECURITY DEFINER` hoặc `INVOKER` trên view | Definer/invoker ảnh hưởng privilege checking |
| SQL Server | Ownership chaining, permissions trên view và underlying objects | Chain có thể tránh kiểm tra quyền từng object nếu ownership rules phù hợp |
| Oracle Database | View owner/definer privileges, privileges và các database security policies liên quan | Không dùng mô hình PostgreSQL để suy quyền Oracle |
| Một số cloud warehouses | Authorized views, row access policies, column policy tags… | Chính sách phụ thuộc engine/sản phẩm |

Các cú pháp như `security_barrier` là tính năng riêng của PostgreSQL, không phải `CREATE VIEW` portable của SQL chuẩn.

**Trước khi dùng view làm security boundary, phải kiểm tra quyền thực tế trên đúng DBMS, phiên bản và cấu hình.**

## 8. PostgreSQL `security_invoker` và bài toán quyền bảng gốc

Trên các phiên bản PostgreSQL hỗ trợ `security_invoker`, một view có thể được khai báo:

```sql
CREATE VIEW reporting.order_public
WITH (security_invoker = true)
AS
SELECT id, tenant_id, status, total_cents, created_at
FROM sales.orders;
```

Với option này, các kiểm tra quyền trên underlying tables và RLS được thực hiện theo **người gọi** trong các khía cạnh mà tính năng xác định, thay vì dùng view owner như mô hình view mặc định.

Điều cần suy nghĩ:

1. Một caller muốn query invoker-view có thể cần **quyền SELECT phù hợp trên base table**. Nếu bạn dùng view như **đường duy nhất** để truy cập bảng, việc cấp quyền base table cho caller có thể phá mục tiêu chặn truy vấn trực tiếp.
2. Đừng quảng cáo một `security_invoker` view như “cho quyền chỉ view mà không cho quyền bảng” nếu DB engine yêu cầu quyền bảng nguồn.
3. Có thể kết hợp **RLS** để ràng buộc row scope trên base table, nhưng cần xem quyền SELECT cột/bảng và các đường truy vấn trực tiếp.
4. Nếu mục tiêu là **column projection độc quyền**, mô hình owner-view + least-privilege grant có thể phù hợp hơn, với điều kiện đã review RLS/owner.
5. Nếu mục tiêu là **RLS theo caller**, invoker-view có lợi trong bối cảnh phù hợp nhưng phải thiết kế grants và roles tương ứng.

**Không có đáp án duy nhất giữa owner và invoker.** Thiết kế đúng phụ thuộc mục tiêu: che cột, cô lập tenant, cho phép DML qua view, portability hay compatibility với app connection role.

## 9. PostgreSQL security_barrier: phòng vệ trong quá trình tối ưu hóa

PostgreSQL hỗ trợ option:

```sql
CREATE VIEW reporting.visible_orders
WITH (security_barrier = true)
AS
SELECT id, tenant_id, status, total_cents
FROM sales.orders
WHERE status <> 'internal';
```

**`security_barrier`** được thiết kế để giảm nguy cơ một số biểu thức do người gọi đưa vào bị đẩy xuống và đánh giá trên các hàng mà view đáng lẽ phải lọc, qua đó vô tình tiết lộ dữ liệu qua các hàm **không an toàn về rò rỉ** (*leaky functions*).

Nếu một function ném error chứa giá trị đầu vào hoặc có side effects/logging/timing phụ thuộc dữ liệu, thứ tự đánh giá predicate quan trọng hơn trong một view dùng làm hàng rào bảo mật.

Giới hạn:

- PostgreSQL vẫn có những tối ưu hóa có tính đến **leakproof functions/operators** theo quy tắc riêng; `security_barrier` không tương đương “mọi hàm luôn chạy theo thứ tự text SQL”.
- Một số query plans có thể kém tối ưu do hạn chế predicate pushdown.
- Barrier **không sửa grants sai**, không thay RLS hay object authorization và không tự ngăn SQL injection.
- Timing, cardinality, aggregate, error và các **side channels** khác cần được đánh giá theo threat model.
- Nếu filter tenant dựa trên một giá trị do caller dễ giả mạo, barrier không biến giá trị đó thành identity đáng tin.

Một view có predicate nhạy cảm nên được test với database version, indexes và query plans thật, không chỉ kiểm tra rằng `security_barrier` đã xuất hiện trong DDL.

## 10. Predicate pushdown, query planner và thứ tự đánh giá

Một nhầm lẫn phổ biến là “SQL `WHERE` được đánh giá tuần tự từ trái sang phải”. Trong SQL, optimizer thường được phép sắp xếp và biến đổi các phép tính để tối ưu, miễn đáp ứng semantics được yêu cầu.

Ví dụ:

```sql
SELECT id
FROM reporting.visible_orders
WHERE custom_check(status);
```

Không tự giả định `custom_check` luôn chạy **sau** mọi predicate của view chỉ vì câu `WHERE` ngoài được viết phía sau view. Khi một function có side effect, error message hoặc behavior khác phụ thuộc hàng ẩn, việc **ai được phép gọi function**, **view có barrier không**, và **optimizer có thể pushdown không** là các câu hỏi quan trọng.

Để bảo vệ dữ liệu:

- Không dùng các function thiếu kiểm soát side effects trong security-critical predicates.
- Review function privileges, ownership, search path và side effects nếu view gọi function.
- Xác định khi nào cần `security_barrier` trên PostgreSQL.
- Đừng dùng việc sửa text SQL để “ép thứ tự chạy” trong khi DBMS có thể optimize khác đi.
- Dựa vào **database access control/RLS** để thiết lập quyền trên row; dùng barrier trong đúng loại tình huống rò dữ liệu qua planner.

**Security behavior không nên dựa vào một query plan tình cờ xuất hiện trong lần EXPLAIN hôm nay.**

## 11. Tenant isolation: vì sao `WHERE tenant_id = ?` chưa phải toàn bộ câu chuyện?

Một ứng dụng nhiều tenant thường chạy:

```sql
SELECT id, status, total_cents
FROM reporting.order_public
WHERE tenant_id = $1;
```

Giải pháp này hữu ích nếu `$1` là **tenant ID được xác minh từ principal** và mọi endpoint/queries đều truyền đúng điều kiện. Nhưng:

- Một endpoint khác có thể quên `WHERE tenant_id`.
- Dịch vụ báo cáo có thể query trực tiếp base table hoặc view có scope rộng.
- ORM scope có thể vô tình bị tắt.
- Một query export/list có thể dùng tenant từ `req.query.tenantId` không được authorize.
- Một dynamic SQL injection có thể thay điều kiện nếu code nối string.
- Cache có thể lưu kết quả tenant A nhưng dùng key không scoped cho tenant B.

**Một view có `tenant_id` trong SELECT không tự lọc tenant.** Ví dụ `reporting.order_public` ở trên chỉ giới hạn cột, không giới hạn hàng. Caller có quyền trên view có thể query nhiều tenant nếu không có ràng buộc khác.

Giải pháp cần gồm **authentication + tenant authorization**, predicate/server mapping nhất quán, database-level policies khi phù hợp và kiểm thử nhiều code paths.

## 12. PostgreSQL RLS: một lớp bảo vệ khác với view

PostgreSQL có Row-Level Security (RLS) trên bảng để ràng buộc các hàng mà một role được phép đọc/ghi theo policy.

Một mô hình dữ liệu:

```sql
ALTER TABLE sales.orders ENABLE ROW LEVEL SECURITY;

-- Chỉ là policy minh họa. app.tenant_id không được coi là nguồn
-- identity mạnh nếu caller có thể tùy ý chạy SQL trên connection.
CREATE POLICY orders_select_tenant
ON sales.orders
FOR SELECT
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

Ý nghĩa:

- Mỗi statement phải tuân theo policy với những role **thực sự chịu RLS**.
- `current_setting(..., true)` có thể trả NULL nếu setting chưa tồn tại; so sánh với NULL không xác nhận hàng nào, nhưng cần xử lý lỗi format/identity theo policy.
- Table owner có thể được đối xử đặc biệt với RLS; cần review `FORCE ROW LEVEL SECURITY`, superuser, `BYPASSRLS` và ownership.
- Đối với view mặc định, RLS có thể chạy theo **view owner**, không nhất thiết theo app caller.
- Một session-level variable do app đặt là cơ chế **truyền ngữ cảnh**, **không phải chứng cứ mật mã về tenant**.

**RLS có thể giảm thiểu tác động của việc quên tenant filter**, nhưng không thay authentication, object/action authorization hoặc parameterized SQL. Nếu attacker có thể thực thi arbitrary SQL có quyền sửa `app.tenant_id`, policy chỉ dựa vào setting đó có thể bị đánh lừa.

Trong những hệ thống có yêu cầu bảo mật cao, cân nhắc identity/role model, trusted DB boundary và test khả năng điều khiển session state, thay vì hứa rằng một GUC custom sẽ ngăn mọi SQL injection.

## 13. Truyền tenant context an toàn với connection pool

Một pattern PostgreSQL có thể dùng **transaction-local setting** khi ứng dụng tin cậy đã xác minh tenant:

```typescript
// Minh họa với pg; ctx.tenantId được xác minh bởi authz layer.
const client = await pool.connect();

try {
  await client.query("BEGIN");

  await client.query(
    "SELECT set_config('app.tenant_id', $1, true)",
    [ctx.tenantId]
  );

  const result = await client.query(
    `SELECT id, status, total_cents
      FROM reporting.order_public
      WHERE tenant_id = $1 AND status = $2
      ORDER BY created_at DESC
      LIMIT $3`,
    [ctx.tenantId, validatedStatus, pageSize]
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

`set_config(..., true)` đặt giá trị local cho transaction. Cách này giúp **giảm nguy cơ rò session variable** khi connection được tái sử dụng; tuy nhiên phải bảo đảm:

1. `ctx.tenantId` đến từ trusted principal/authorization, **không** từ raw request.
2. Dùng **cùng một client/transaction** cho setting và query.
3. Pooler/transaction-pooling behavior được test thật.
4. Không có code chạy DB query trước khi tenant context được thiết lập.
5. Mọi error path rollback hoặc kết thúc transaction đúng cách.
6. Role view và policy RLS có semantics phù hợp với thiết kế.
7. Không có SQL injection cho phép caller thay session context tùy ý.
8. Không dùng `set_config` như cách cấp quyền nếu attacker đã có quyền chạy SQL tự do.

**Nguy cơ chính không phải bản thân câu `set_config` mà là nguồn tenant context và ranh giới đặc quyền.** Với endpoint đọc dữ liệu nhạy cảm, object-level authorization vẫn phải kiểm tra riêng khi cần.

## 14. Owner-view, invoker-view và RLS: lựa chọn theo mục tiêu

Một bảng quyết định nhanh:

| Mục tiêu | Cách tiếp cận cân nhắc | Điều phải test |
| --- | --- | --- |
| Caller chỉ thấy một tập cột | View có projection hẹp; role không có direct base-table privileges | Effective grants và đường bypass |
| Caller cần RLS theo role của mình | Invoker semantics khi engine hỗ trợ; hoặc base-table RLS trực tiếp | RLS identity + underlying grants |
| Tenant qua app session context | RLS có policy đọc context đáng tin trong threat model | Reset/pool isolation, SQLi bypass, missing context |
| View chứa predicate nhạy cảm với leaky functions | PostgreSQL `security_barrier` nếu phù hợp | Planner behavior và function privileges |
| View cho API đọc-only | `SELECT` grant, không DML grant; review updatable view | INSERT/UPDATE/DELETE attempts |
| Reporting aggregate | Aggregate view/secured reporting service | Group-size leakage, small cohorts, side channels |
| Snapshot dữ liệu | Materialized view + refresh policy | Stale data, refresh role, snapshot grants |
| Dữ liệu chứa quyền nhiều tenant | RLS, tenant-scoped repository, authz, cache partition | Cross-tenant negative tests |

**Không ghép tất cả cờ và grants mà thiếu mô hình.** Ví dụ việc chuyển một owner-view sang `security_invoker=true` có thể làm view không hoạt động do thiếu quyền bảng nguồn — hoặc buộc cấp quyền base table khiến các giới hạn dự định mất đi.

Đối với thiết kế đang vận hành, thử nghiệm bằng **role ứng dụng thực tế**, không test bằng superuser hoặc role chủ sở hữu bảng rồi kết luận policy an toàn.

## 15. MySQL: SQL SECURITY DEFINER và INVOKER

MySQL cho phép khai báo security context của view:

```sql
-- MySQL: syntax và quyền thực tế phụ thuộc version/role.
CREATE
  SQL SECURITY DEFINER
VIEW reporting.order_public AS
SELECT id, tenant_id, status, total_cents
FROM sales.orders;
```

Với `SQL SECURITY DEFINER`, việc kiểm tra privileges cho truy cập các đối tượng bên dưới dựa trên **definer context** theo quy tắc MySQL. Với `SQL SECURITY INVOKER`, quyền của caller được sử dụng ở những khía cạnh liên quan.

Các lưu ý:

- Một definer có quyền quá rộng làm tăng phạm vi tác động nếu view định nghĩa sai.
- Nếu definer account bị xóa hoặc chưa được cấp đúng privileges, view có thể báo lỗi.
- `GRANT SELECT ON view` và grants trên base table phải được review theo security mode.
- Không giả định MySQL có PostgreSQL `security_barrier` hoặc `security_invoker` syntax.
- SQL mode, `DEFINER`, privilege changes, schema migrations và database version có thể ảnh hưởng behavior.
- Nếu view gọi stored functions, xem **quyền và security context của function** riêng.
- Ràng buộc tenant vẫn cần được chứng minh theo thiết kế và các tính năng chính xác của MySQL deployment.

Không dùng MySQL `SQL SECURITY DEFINER` như giải pháp tổng quát cho mọi ứng dụng; một definer có quyền cao có thể làm một bug ở view thành truy cập dữ liệu quá rộng.

## 16. SQL Server: ownership chaining, view grants và RLS

Trong SQL Server, permissions trên views và underlying objects còn liên quan đến **ownership chaining**. Một chain có owner phù hợp có thể khiến database không kiểm tra mọi quyền underlying object theo cùng cách với truy vấn trực tiếp.

Điều cần làm:

- Cấp `SELECT` view cho đúng database principals.
- Review owners của schema/view/base objects và cross-database ownership/cross-schema behavior.
- Không suy luận từ `GRANT SELECT` view rằng mọi đường đọc bảng nguồn đều bị chặn.
- Với dữ liệu tenant, xem SQL Server Row-Level Security policies và session context design nếu phù hợp.
- Xác minh việc row filtering xảy ra dưới đúng security context.
- Tránh lấy tenant identity từ input SQL/HTTP chưa được xác minh.
- Nếu dùng `SCHEMABINDING` để ổn định dependency/schema, hiểu rằng nó **không tự tạo authorization hoặc injection protection**.
- Với stored procedures hoặc dynamic SQL được gọi bởi view/functions, review cơ chế permission và trust riêng.

**Các điều khoản cụ thể phụ thuộc phiên bản và cấu hình SQL Server.** Hãy kiểm thử bằng account/token của dịch vụ thật và negative cases.

## 17. Oracle và các nền tảng khác: tránh suy luận từ một dialect

Oracle Database có view privileges, definer-related semantics và các cơ chế database security như Virtual Private Database (VPD) / policies ở môi trường phù hợp. Những cơ chế này **không thể sao chép trực tiếp** từ PostgreSQL hoặc SQL Server.

Các managed warehouses như BigQuery, Snowflake hay các analytics platforms có thể dùng authorized views, row access policies, masking policies, security-definer semantics hoặc snapshot data governance khác nhau.

Câu hỏi không đổi giữa các nền tảng:

1. Ai có quyền chạy `SELECT` trên view?
2. Query trong view được thực hiện dưới quyền nào?
3. Caller có thể truy cập base tables hoặc đối tượng liên quan bằng đường khác không?
4. Row/column policies có được áp dưới đúng identity không?
5. View có bị optimizer rewrite gây data exposure qua function/errors/aggregates không?
6. Materialized outputs có snapshot permissions/refresh policy riêng không?
7. Query của ứng dụng có còn được parameterize và kiểm tra quyền không?

Không giả định cùng tên “view” đồng nghĩa cùng security behavior trên mọi database.

## 18. View không có tham số: khi nào cần lọc bên ngoài?

Normal SQL view thường **không nhận tham số trực tiếp như một function**. Một mô hình thông dụng:

```sql
CREATE VIEW reporting.order_public AS
SELECT id, tenant_id, status, total_cents
FROM sales.orders;
```

Ứng dụng lọc bằng **prepared SQL**:

```sql
SELECT id, status, total_cents
FROM reporting.order_public
WHERE tenant_id = $1
  AND status = $2
LIMIT $3;
```

Ưu điểm:

- View definition cố định, qua migration có review.
- Giá trị query tách khỏi SQL syntax bằng placeholders.
- Indexes/planner có thể tối ưu theo khả năng của DBMS.
- Client không tự thay được danh sách cột trong view.

Nhược điểm/bẫy:

- Nếu view chứa dữ liệu nhiều tenant và caller có quyền không hạn chế, bỏ `WHERE tenant_id` ở một endpoint có thể lộ dữ liệu.
- Không dùng một `tenant_id` input raw làm filter rồi gọi đó là authorization.
- Một view có nhiều JOIN/aggregate có thể đắt hơn dự kiến, dù caller truyền LIMIT.
- Dynamic ORDER BY hoặc tên view chưa được allowlist vẫn có thể bị SQL injection nếu code nối chuỗi.

Nếu cần một API DB có tham số và logic quyền phức tạp, cân nhắc **parameterized function/stored procedure với security review** hoặc query builder có kiểu; không cố mô phỏng view động bằng string-concatenated `CREATE VIEW` trong mỗi request.

## 19. SQL identifiers không thể “bind” như giá trị

Parameterized SQL giải quyết **values**; nó không thay thế cơ chế xây tên cột, tên bảng, `ORDER BY` direction hoặc biểu thức SQL.

API chọn sắp xếp:

```json
{
  "status": "paid",
  "sortBy": "createdAt",
  "direction": "desc"
}
```

Mẫu sai:

```javascript
// KHÔNG AN TOÀN: raw identifier/direction được ghép vào SQL.
const sql =
  "SELECT id, status FROM reporting.order_public " +
  "ORDER BY " + req.query.sortBy + " " + req.query.direction;
```

Ngay cả khi nguồn là view, `sortBy` và `direction` vẫn là phần cú pháp. Không thể giả định `ORDER BY $1` sẽ chọn cột theo tên do placeholder chứa; parameter thường biểu diễn **giá trị**, không định danh SQL.

Cách đúng là **map giá trị enum sang SQL fragment cố định**:

```javascript
const ORDER_COLUMNS = Object.freeze({
  createdAt: "created_at",
  total: "total_cents",
  id: "id",
});

const DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

function buildOrderListQuery(sortBy, direction) {
  if (!Object.hasOwn(ORDER_COLUMNS, sortBy) ||
      !Object.hasOwn(DIRECTIONS, direction)) {
    throw new TypeError("Sort field/direction không hợp lệ");
  }

  const column = ORDER_COLUMNS[sortBy];
  const dir = DIRECTIONS[direction];

  return `SELECT id, status, total_cents
    FROM reporting.order_public
    WHERE tenant_id = $1 AND status = $2
    ORDER BY ` + column + " " + dir + `, id ASC
    LIMIT $3`;
}

const sql = buildOrderListQuery(validatedSortBy, validatedDirection);
const result = await pool.query(
  sql,
  [trustedTenantId, validatedStatus, validatedPageSize]
);
```

Đoạn code trên chỉ nối những literal **được server định nghĩa**, không nối input trực tiếp. `Object.hasOwn` tránh vô tình nhận tên thuộc tính kế thừa như một lựa chọn allowlisted.

**Cần xử lý kiểu dữ liệu của `sortBy` và `direction` trước** để đảm bảo caller đưa string đúng contract, không object hoặc array. Có thể dùng schema validator hoặc explicit type checks.

## 20. Dynamic view names và phân vùng tenant

Một anti-pattern là cho client chọn view name:

```javascript
// KHÔNG AN TOÀN: viewName có thể trở thành SQL syntax.
const sql = "SELECT * FROM " + req.query.viewName;
```

Trong một hệ thống báo cáo có nhiều view, một cách là registry cố định:

```javascript
const REPORT_VIEWS = Object.freeze({
  orders: "reporting.order_public",
  dailyRevenue: "reporting.daily_revenue",
  invoices: "reporting.invoice_public",
});

function selectReportView(reportType) {
  if (typeof reportType !== "string" ||
      !Object.hasOwn(REPORT_VIEWS, reportType)) {
    throw new TypeError("Report type không hỗ trợ");
  }
  return REPORT_VIEWS[reportType];
}
```

Sau khi map sang identifier cố định, **vẫn phải kiểm tra quyền report type và dữ liệu**. Không có chuyện mọi authenticated caller đều được quyền dùng view có trong registry.

Nếu mỗi tenant có schema/view riêng, không xây schema name từ tenant slug raw. Chọn tên định danh từ **registry do server sở hữu**, chuẩn hóa và quote identifier bằng API được DB driver hỗ trợ khi phải tạo SQL động; cân nhắc mô hình tenant isolation rõ ràng và số lượng database objects cần quản lý.

**Prepared parameter không dùng để thay tên view**, và SQL identifier escaping không thay authorization.

## 21. Updatable view: SELECT-only không phải thuộc tính mặc định

Một số normal views trong SQL DBMS **có thể updatable** nếu định nghĩa đáp ứng điều kiện cụ thể. Nghĩa là caller được cấp `INSERT`, `UPDATE` hoặc `DELETE` trên view có thể khiến thao tác truyền xuống base table theo database rules.

Ví dụ PostgreSQL một view đơn giản:

```sql
CREATE VIEW reporting.open_orders AS
SELECT id, tenant_id, status, total_cents
FROM sales.orders
WHERE status = 'open';
```

Tùy định nghĩa và DBMS, view dạng này có thể được coi là automatically updatable. Vì vậy:

- **Không giả định mọi view là read-only**.
- Chỉ `GRANT SELECT` cho API read-only role.
- Nếu ứng dụng cần DML qua view, cấp quyền **theo action** và review update semantics.
- Với view phức tạp, database có thể không cho DML hoặc sử dụng triggers/rules đặc biệt.
- DML permissions trên view và underlying table phụ thuộc security context.

Nếu business chỉ muốn query dữ liệu đã được kiểm soát, đừng cấp `UPDATE` chỉ vì view đã “lọc cột nhạy cảm”.

## 22. `WITH CHECK OPTION`: kiểm soát các thay đổi còn nằm trong view

Với updatable view, `WITH CHECK OPTION` có thể buộc các hàng được thêm/sửa qua view tiếp tục **thỏa predicate của view** theo hỗ trợ của DBMS.

Ví dụ PostgreSQL:

```sql
CREATE VIEW reporting.open_orders AS
SELECT id, tenant_id, status, total_cents
FROM sales.orders
WHERE status = 'open'
WITH LOCAL CHECK OPTION;
```

Ý tưởng: nếu caller cố `UPDATE` qua view để đổi `status` thành `'closed'`, hàng mới không còn thuộc tập `status='open'`; `CHECK OPTION` có thể làm thao tác bị từ chối.

**Phân biệt:**

- `LOCAL CHECK OPTION` và `CASCADED CHECK OPTION` có semantics khác nhau với các view lồng nhau, tùy DBMS và kiểu view.
- Các hệ quản trị có ràng buộc về **updatable views, triggers/rules, expressions, joins**; phải đọc behavior của version đang dùng.
- `CHECK OPTION` **không cấp quyền**, không xác minh tenant và không thay row-level authorization.
- Nếu view dùng predicate `WHERE tenant_id = ...` dựa trên nguồn ngữ cảnh không đáng tin, option không tự biến nguồn đó thành trusted tenant.
- Việc update qua base table hoặc view khác có thể không chịu cùng `CHECK OPTION`.

Nó là công cụ **giữ invariant của view khi DML diễn ra qua đường đó**, không phải bộ lọc SQL injection.

## 23. Check option và RLS không đồng nhất

Hai quy tắc có thể cùng tồn tại:

**View CHECK OPTION:** kiểm tra rằng row sau DML vẫn thuộc điều kiện view theo semantics của database.

**Row-Level Security policy:** đặt điều kiện truy cập/sửa các rows theo role/policy trên base table, thường phân biệt `USING` với `WITH CHECK` khi DBMS hỗ trợ.

Ví dụ khái niệm:

```text
View predicate:
  status = 'open'

RLS SELECT/UPDATE USING:
  tenant_id = authorized_tenant

RLS UPDATE WITH CHECK:
  tenant_id = authorized_tenant

Business authorization:
  principal được sửa order này?
```

Nếu chỉ áp view `status='open'` mà không kiểm tra tenant, caller có thể thao tác order mở của tenant khác khi grants cho phép. Nếu chỉ áp RLS tenant mà không kiểm tra order ownership/action, caller vẫn có thể cập nhật đối tượng không thuộc quyền trong tenant.

**DML permission, view invariant, RLS row predicate và business authorization là các lớp khác nhau.**

## 24. Không đưa input vào CREATE VIEW động

`CREATE VIEW` được dùng trong migrations/build/deploy có quyền quản trị database. Nếu app cho tenant soạn arbitrary SQL rồi lưu thành một view, app đang trao một **năng lực diễn giải SQL source**, không còn là trường lọc dữ liệu đơn giản.

Anti-pattern:

```javascript
// KHÔNG AN TOÀN: arbitrary selectText từ HTTP trở thành SQL DDL.
const ddl = "CREATE VIEW reporting.user_report AS " + req.body.selectText;
await adminDb.query(ddl);
```

Biện pháp chính:

1. **Không** nhận raw `SELECT`/`CREATE VIEW` từ API người dùng thông thường.
2. Định nghĩa các view trong **versioned migrations** đã review.
3. Nếu sản phẩm cho tạo báo cáo tùy biến, dùng **DSL/AST allowlist** hoặc một query builder chỉ chọn bảng/cột/điều kiện có quyền.
4. Tách **DDL role** khỏi runtime application role.
5. Kiểm soát schema ownership, `CREATE` privilege và search path.
6. Test migration rollback/dependency changes và existing grants.
7. Không dùng định danh được nối từ client để tạo/drop view hoặc schema.

Nếu bắt buộc cho trusted admins viết SQL tùy chỉnh, coi đó là một **privileged query authoring capability**, có isolation, approval/audit và quyền database riêng — không gọi đó là “đã sanitize input bằng view”.

## 25. View owner, function execution và search_path

Một view có thể gọi SQL functions. Nếu function có quyền cao hoặc được dùng trong một `SECURITY DEFINER` function/routine, cách resolve tên, search path và object ownership có thể trở thành vấn đề bảo mật.

Các câu hỏi quan trọng:

- View owner có quyền gì trên base tables và functions?
- Function được gọi với quyền invoker hay definer theo đặc tính DBMS?
- Có dynamic SQL bên trong function không?
- Các tên object/function có được **schema-qualified** khi cần không?
- Search path có cho một role kém tin cậy tạo object rồi được resolve trước object đáng tin không?
- App role có quyền `CREATE` ở schema mà code đặc quyền tìm kiếm không?
- Có sử dụng extension/custom function với side effects hoặc error messages chứa dữ liệu nhạy cảm không?

Ví dụ một view đơn giản nên tham chiếu đối tượng tường minh:

```sql
CREATE VIEW reporting.order_public AS
SELECT
    o.id,
    o.tenant_id,
    o.status,
    o.total_cents
FROM sales.orders AS o;
```

Đối với PostgreSQL, `CREATE VIEW` lưu biểu diễn được phân tích từ các tên đã resolve tại thời điểm tạo; đây **không phải lý do** bỏ kiểm soát search path trong các functions/procedures được view gọi hoặc các migrations khác.

**Đừng chạy migrations/DDL bằng runtime web role** có input đến từ client.

## 26. Aggregate view: che cột nhưng vẫn có thể rò thông tin

Giả sử một view cho dashboard:

```sql
CREATE VIEW reporting.revenue_by_tenant_day AS
SELECT
    tenant_id,
    created_at::date AS day,
    COUNT(*) AS order_count,
    SUM(total_cents) AS gross_revenue_cents
FROM sales.orders
GROUP BY tenant_id, created_at::date;
```

View này không hiển thị `customer_id` hay `internal_note`. Tuy vậy:

- `tenant_id` vẫn có thể làm lộ tổng doanh thu **tenant khác** nếu caller đọc được mọi rows.
- Các nhóm nhỏ (ví dụ một đơn hàng trong một ngày) có thể giúp suy ra giá trị của một record.
- Filtering nhiều lần theo tiêu chí khác nhau có thể tạo **differencing attacks**.
- Một aggregate trên dữ liệu lớn có thể rất đắt, cần index/materialization/quotas.
- `COUNT(*)` và `SUM` có semantics với NULL/duplicates cần hiểu theo dữ liệu.
- Snapshot/caching của aggregate có thể giữ thông tin đã bị thu hồi quyền.

**Projection/aggregation không tự đồng nghĩa với anonymization**. Nếu view phục vụ analytics nhạy cảm, cần row/tenant scope, threshold/group-size policy, access control, rate/query limits và privacy review tùy use case.

Đừng dùng một `security_barrier` flag để tuyên bố không còn leakage từ số đếm hoặc tổng.

## 27. Views nối nhiều bảng và kiểm tra phạm vi từng bảng

Ví dụ:

```sql
CREATE VIEW reporting.order_summary AS
SELECT
    o.id,
    o.tenant_id,
    o.status,
    c.display_name AS customer_name,
    p.label AS product_label
FROM sales.orders AS o
JOIN sales.customers AS c
  ON c.id = o.customer_id
JOIN catalog.products AS p
  ON p.id = o.product_id;
```

Nếu bảng có **IDs chỉ duy nhất trong tenant**, JOIN chỉ theo `id` có thể làm gắn dữ liệu từ tenant khác. Ngay cả khi ID global-unique, cần review nguồn dữ liệu và các policy trên bảng liên quan.

Thiết kế phụ thuộc schema, nhưng thường cần predicates rõ:

```sql
-- Khi customers cũng phân vùng theo tenant và khóa logic cần tenant_id:
JOIN sales.customers AS c
  ON c.id = o.customer_id
 AND c.tenant_id = o.tenant_id
```

Với shared catalog có dữ liệu chung, join logic khác. **Không thêm tenant predicate máy móc vào bảng dùng chung** mà phải mô tả rõ bảng nào global, bảng nào scoped.

Rủi ro khác:

- JOIN một-nhiều có thể nhân rows và gây sai số aggregates.
- LEFT JOIN có thể khiến một số field NULL, tạo khác biệt đáng kể về hiển thị/quyền.
- Column ở bảng khác có thể nhạy cảm hơn dự kiến.
- RLS trên mỗi bảng có thể được áp dưới các roles khác nhau tùy view security semantics.
- View có thể gọi function để tính một field và function đó mở ra query khác.
- Một security filter ở outer query có thể bị bỏ quên ở endpoint khác.

**Review view như một dataflow graph**, không chỉ nhìn danh sách cột SELECT.

## 28. Materialized view: dữ liệu đã được chụp lại cần policy riêng

Một materialized view lưu **kết quả** của query tại thời điểm tạo/refresh theo engine. Ví dụ PostgreSQL:

```sql
CREATE MATERIALIZED VIEW reporting.daily_sales_snapshot AS
SELECT
    tenant_id,
    created_at::date AS day,
    COUNT(*) AS order_count,
    SUM(total_cents) AS revenue_cents
FROM sales.orders
GROUP BY tenant_id, created_at::date;
```

Cần thiết kế:

1. Ai được `SELECT` snapshot?
2. Ai được `REFRESH MATERIALIZED VIEW` hoặc thực hiện refresh job?
3. Snapshot có gồm dữ liệu tenant không được công bố không?
4. Khi quyền trên base table bị thu hồi, dữ liệu đã materialize có vẫn tồn tại không?
5. Refresh có chạy dưới quyền/role phù hợp không?
6. Job refresh có cost, lock behavior, resource quota và lịch phù hợp không?
7. Cache và response từ snapshot có scoped theo tenant không?
8. Có cần masking hoặc materialization **riêng theo tenant** không?

**Không giả định RLS của base table tự động áp khi đọc materialized view**. Đối với PostgreSQL, materialized view được xử lý như đối tượng lưu dữ liệu riêng cho phép đọc theo privileges của chính nó; cần xác minh tính năng/policy của version nếu muốn có row filtering riêng.

**Không giải thích materialized view là normal view có query cache tự động**, vì freshness, index, refresh và permissions là kiến trúc khác.

## 29. Hiệu năng: view không tự làm SELECT nhanh hơn

Một normal view thường là cách biểu đạt truy vấn logic, không mặc định có index riêng chứa dữ liệu. Planner vẫn cần làm việc trên underlying tables theo cơ chế DBMS.

Những vấn đề thường gặp:

- View có nhiều JOIN/aggregation mà API chỉ muốn một field đơn giản.
- `SELECT *` lấy thêm cột không cần thiết.
- Predicate pushdown bị hạn chế bởi view boundaries hoặc `security_barrier`.
- Biểu thức trên indexed column làm giảm khả năng dùng index.
- Pagination OFFSET sâu dẫn đến scan/sort tốn tài nguyên.
- Các filters không có index và queries bị gọi lặp từ ORM.
- Nested views tạo chuỗi phụ thuộc khó đo.
- Materialized view refresh quá thường xuyên hoặc quá nặng.
- Query timeout không được cấu hình.

Cách cải thiện:

- Dùng `EXPLAIN`/execution statistics trên môi trường kiểm thử, **không đưa dữ liệu nhạy cảm vào log**.
- Tạo indexes trên base tables theo truy vấn thực tế; với materialized views, DBMS có thể cho indexes trên snapshot theo hỗ trợ.
- Đặt `LIMIT`/pagination và có deterministic order.
- Chọn explicit columns, không dùng `SELECT *` theo thói quen.
- Giữ field/expression và join scope phù hợp business.
- Dùng quotas/timeouts/concurrency controls.
- Chấp nhận tradeoff security/performance nếu cần `security_barrier`; không tắt bảo vệ chỉ vì plan chậm.

**SQL injection prevention và query performance là hai tiêu chí độc lập.** Một query parameterized hoàn toàn vẫn có thể DoS nếu scan hàng tỷ rows.

## 30. Views và ORM: entity mapping không tự xác minh quyền

ORM có thể map một view vào read-only entity/projection:

```text
GraphQL resolver / REST handler
  -> ORM repository method
  -> SELECT FROM reporting.order_public
  -> row mapping into DTO
```

Điều cần audit:

- Repository có hỗ trợ **tenant-scoped predicates** không?
- ORM query có dùng parameter binding cho filters không?
- Caller có thể chọn raw SQL fragments từ sort/filter input không?
- View có được map dưới dạng read-only ở ORM khi business cần read-only không?
- Entity relationships/lazy loading có vô tình query bảng gốc ngoài phạm vi view không?
- ORM cache có key chứa tenant/principal/schema version khi cần không?
- Database role có quyền trực tiếp trên bảng nguồn hay không?
- Những truy vấn `count`, `exists` và export có áp cùng policy không?

**Một ORM entity được gắn nhãn “view” trong code không phải database permission.** Nếu role vẫn có `SELECT` trên tables khác hoặc ORM tự query quan hệ ngoài view, người dùng có thể nhìn thấy dữ liệu vượt tập dự kiến.

Nếu cần viết qua business API, ưu tiên command/service riêng có authorization thay vì để ORM gọi DML qua updatable view mà không review.

## 31. Data masking trong view: đừng trả dữ liệu quá sớm

Một view có thể tạo giá trị masked:

```sql
CREATE VIEW reporting.customer_support AS
SELECT
    id,
    tenant_id,
    display_name,
    NULL::text AS email_redacted
FROM sales.customers;
```

Đây là **ẩn trường email bằng không công bố giá trị thật**. Khi thiết kế masking tinh vi như “chỉ hiển thị bốn ký tự cuối”, cần xét:

- Masking có đảo ngược/suy đoán được không?
- Caller có thể query base table hoặc một view khác để lấy giá trị thật không?
- Function masking có leak error/timing/length?
- Các aggregate, search filter hoặc sorting có vô tình cho phép suy ra hidden value không?
- Quyền xem dữ liệu thật có được xét theo principal/role không?
- Có cần **database masking policy** native thay vì biểu thức CASE thủ công?

Một view **không phải phương tiện encryption**. Nếu process có thể truy vấn view chỉ trả masked column nhưng vẫn có grant trên source column, lớp bảo vệ có thể bị bypass.

Tốt hơn nữa, **không đưa PII vào query/DTO nếu endpoint không cần**, thay vì lấy về rồi mask ở frontend.

## 32. Schema evolution: đổi bảng nguồn có thể đổi hành vi view

Khi tạo hoặc sửa bảng nguồn, cần xem:

- Thêm/xóa/đổi type của column mà view đang dùng.
- Đổi semantics của `status`, `total_cents` hoặc tenant key.
- Thay ownership, grants, RLS và policy.
- Thêm table hoặc function mới vào JOIN/view definition.
- Thay materialized view refresh job và freshness.
- Đổi sort order/collation/timezone ảnh hưởng kết quả.
- Thay default privileges cho migrations sau.
- Thay query planner/optimizer theo DB version.

Trong PostgreSQL, thay định nghĩa view bằng `CREATE OR REPLACE VIEW` có những ràng buộc về **cột hiện hữu, tên, thứ tự và kiểu**; một thay đổi breaking có thể cần kế hoạch migration tạo view phiên bản mới. Không giả định câu lệnh replace hỗ trợ mọi kiểu sửa tùy ý.

Một chiến lược versioned contract:

```text
reporting.order_public_v1   # API cũ đang dùng
reporting.order_public_v2   # API mới đã review/test
            |
            +--> chuyển client/runtime role sang v2
            +--> kiểm tra grants và RLS
            +--> bỏ v1 khi không còn consumer
```

**Tên view là một API contract của database**: thay đổi có thể ảnh hưởng nhiều consumers, kể cả report jobs, admin tools và cached queries. Thử trên role thật, không chỉ migration success.

## 33. SQL injection qua view definition và migration tooling

Không chỉ runtime `SELECT`, cả scripts tạo view cũng có thể gặp injection nếu nhận identifiers, schema names hoặc expression fragments từ input không tin cậy.

Ví dụ nguy hiểm:

```javascript
// KHÔNG AN TOÀN: tenantSlug từ HTTP thành một phần DDL.
const ddl =
  "CREATE VIEW " + req.body.tenantSlug + "_orders AS " +
  "SELECT * FROM sales.orders";
```

Nguyên tắc:

- DDL chỉ do trusted migration/system role chạy.
- SQL source được review và version controlled.
- Nếu phải generate SQL từ metadata, dùng **identifier quoting của DB driver** và **allowlisted names**; không nối arbitrary user input.
- Đừng chấp nhận raw `WHERE`, `JOIN`, `ORDER BY` hoặc column expression fragments từ dashboard request.
- Khi tạo dynamic report views được phép, giới hạn source tables/columns và SQL features thông qua **AST/query builder policy**.
- Có approval, audit và resource quotas cho mọi trusted SQL authoring feature.
- Không trộn user-request processing với schema-changing privileges.

Nếu một user có đặc quyền thật sự để quản trị SQL, đó là một lớp quyền riêng cần tách khỏi API thông thường, không phải lỗ hổng injection theo cùng threat model.

## 34. Chọn mô hình quyền theo một security contract rõ

Trước khi viết DDL, hãy trả lời chính xác **vai trò nào được nhìn thấy những hàng/cột nào** và **vai trò nào được tạo/sửa cấu trúc**.

Ví dụ một mô hình:

| Vai trò | SELECT view | SELECT base table | DML base table | CREATE/DROP view |
| --- | --- | --- | --- | --- |
| `api_reader` | Chỉ view API được duyệt | Không (nếu dùng owner-view) | Không | Không |
| `api_writer` | Theo nghiệp vụ | Hạn chế theo thiết kế | Chỉ những bảng/actions cho phép | Không |
| `reporting_job` | Các reporting views | Theo job/data scope | Thường không | Không |
| `view_owner` | Chủ view | Quyền nguồn tối thiểu để view chạy | Không nếu không cần | Theo schema ownership |
| `migration_role` | Dùng cho DDL/migration | Có quyền triển khai | Theo migration | Có |
| `database_admin` | Quản trị đặc quyền | Theo trách nhiệm vận hành | Theo trách nhiệm vận hành | Có |

**Bảng là ma trận mục tiêu**, không phải syntax `GRANT`. Với invoker-view, caller có thể cần base-table privileges và ma trận phải đổi tương ứng.

Những điều nên làm:

1. Tách runtime roles khỏi schema/migration ownership.
2. Không dùng superuser hoặc owner có khả năng bypass RLS cho mọi web request.
3. Thử **effective privileges**, không chỉ đọc một file migrations.
4. Review grants qua role membership, `PUBLIC`, default privileges và objects trong schema khác.
5. Thu hồi các đường đọc data không mong muốn qua functions, views khác, debug endpoints và reporting roles.
6. Áp row/column policy theo DBMS khi có yêu cầu ngăn bypass.
7. Không cấp `CREATE` cho application role ở schema có objects phục vụ code đặc quyền.
8. Kiểm tra connection pool/DB credentials không vô tình chạy bằng migration role.

**Một view đã lọc các cột nhưng role vẫn có `SELECT * FROM sales.orders` là một lớp trình bày, không phải hàng rào dữ liệu.**

## 35. Error handling, telemetry và bí mật trong database layer

Khi database từ chối truy cập hoặc policy sai, service phải trả một lỗi phù hợp mà không lộ chi tiết schema, credentials hoặc SQL query text nhạy cảm.

Một sự kiện audit có thể chứa:

```json
{
  "event": "db.view.query",
  "operation": "orders.list",
  "viewId": "reporting.order_public_v2",
  "tenantId": "tenant-a",
  "role": "api_reader",
  "rowsReturned": 20,
  "elapsedMs": 18,
  "outcome": "success",
  "correlationId": "req-104"
}
```

`tenantId` phải đến từ identity đã xác minh, không phải header `X-Tenant-Id` chưa được authorize; `role` và `outcome` phải do service/DB instrumentation cung cấp.

Theo dõi:

- Permission-denied errors trên views/base tables.
- Những query còn đọc trực tiếp bảng nguồn sau khi đã migrate.
- RLS policy rejections khi có đủ telemetry và không lộ dữ liệu nhạy cảm.
- Thay đổi query plan, rows scanned, latency, sort/temp spill.
- Materialized snapshot age và refresh failures.
- Số rows response theo endpoint/tenant.
- Pool connection/session variable leakage tests.
- Database errors do view dependency/schema changes.
- Abnormal SQL statement structures hoặc attempts vào unauthorized relations.
- Thay đổi view owner/grants/security attributes sau migrations.

Không mặc định log toàn bộ SQL statement có **bound parameters** hoặc dữ liệu trả về. SQL logs có thể chứa email, PII, filter nhạy cảm hoặc secret.

Lỗi database như “permission denied for table X” nên được ghi trong **internal diagnostics có kiểm soát**; API response cho client dùng thông báo chung. Không xử lý lỗi `permission denied` bằng cách retry dưới một **role có quyền cao hơn**.

## 36. Ma trận kiểm thử bảo mật và chức năng SQL view

Kiểm thử trong database staging/test **được cấp phép**, với role giống runtime. Không dùng superuser cho phép đo quyền ứng dụng.

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| API đọc view | Role `api_reader` | `SELECT` được phép |
| Đọc trực tiếp base table | Role chỉ được grant view | Bị từ chối nếu thiết kế owner-view |
| Cột bị ẩn | `fraud_score` không có trong view | Caller không SELECT được cột qua view |
| Query injection string | `status` giống cú pháp SQL | Được bind như value, không đổi statement |
| Dynamic ORDER BY | Client gửi field ngoài enum | Reject trước DB |
| Sort direction | Giá trị không phải `asc`/`desc` | Reject |
| Dynamic view name | Client gửi identifier tùy ý | Chỉ registry allowlist được chấp nhận |
| Query có LIMIT hợp lệ | Page size trong range | Bound parameters và bounded result |
| Page size quá lớn | `limit=100000` | Reject/limit theo contract |
| Tenant A | Query records tenant A | Chỉ rows có quyền |
| Tenant B | Principal A xin data B | Bị chặn ở authz/database |
| Tenant ID từ request | Khác trusted principal tenant | Không được dùng làm authority |
| Không có tenant context | Missing RLS session state | Fail closed |
| Invalid tenant UUID | Context format sai | Controlled error, không mở scope |
| Pool connection reuse | A rồi B dùng cùng connection | Không mang session state của A sang B |
| Transaction rollback | Error sau `set_config` | Context không leak |
| Owner view + RLS | View owner có quyền đặc biệt | Test hiệu lực row policy |
| Invoker view | Caller thiếu base privileges | Permission behavior đúng kỳ vọng |
| SECURITY DEFINER/INVOKER | MySQL context khác nhau | Grants được test theo mode |
| Security barrier | PostgreSQL leaky predicate test trong lab | Không làm lộ data qua đường kiểm thử đã định |
| View dùng function | Function permissions và search path | Không mở privileged side effect |
| DML qua read-only API role | `UPDATE`/`DELETE` view | Bị từ chối |
| Updatable view + CHECK OPTION | DML làm row ra khỏi view | Bị reject theo DB semantics |
| DML qua đường khác | Base table/direct function | Chỉ role có quyền |
| JOIN tenant | Keys trùng giữa tenants | Không kết hợp dữ liệu chéo tenant |
| Aggregate tenant | Count/sum của B | Không thấy ở A |
| Aggregate nhóm nhỏ | Một record | Đánh giá privacy policy |
| Snapshot stale | Quyền thu hồi trước refresh | Policy trên materialized data đúng |
| Materialized view refresh | Role không có quyền | Bị từ chối |
| Materialized view SELECT | Caller không được grant | Bị từ chối |
| View migration | Add/drop/change column | Schema/grants/consumers còn đúng |
| Role membership | Caller có inherited privileges | Không vô tình bypass view |
| PUBLIC grants | Default schema/object privileges | Không cấp quyền ngoài ý muốn |
| SQL function injection | Function dynamic SQL dùng input | Parameterized/allowlisted bên trong |
| ORM lazy loading | Entity view có relations | Không query bảng/cột ngoài quyền |
| ORM caching | Tenant A/B cùng object IDs | Không reuse data ngoài scope |
| Query timeout | Slow view JOIN/aggregation | Bounded work/cancellation |
| Error response | Permission/SQL error | Không lộ schema/secret/PII |
| Log/CSV export | Kết quả text có markup/công thức | Output encoding theo sink |
| Database upgrade | Thay planner/engine version | Functional/security regression pass |

**Một test HTTP chỉ thấy status 403 chưa đủ** nếu app đã query trước khi quyết định authorization hoặc đã cache dữ liệu ngoài quyền. Nên quan sát **DB statements, result rows, side effects và cache state**.

## 37. Unit test: đảm bảo binding thay vì nối input

Ví dụ một lớp repository Node.js nhận đúng các giá trị đã xác minh:

```javascript
export async function listOrders(
  db,
  principal,
  { status, sortBy, direction, limit }
) {
  if (!principal?.tenantId) {
    throw new Error("Unauthorized");
  }

  const allowedStatuses = new Set(["open", "paid", "cancelled"]);
  const columns = Object.freeze({
    createdAt: "created_at",
    total: "total_cents",
  });
  const directions = Object.freeze({
    asc: "ASC",
    desc: "DESC",
  });

  if (!allowedStatuses.has(status)) {
    throw new TypeError("status không hợp lệ");
  }
  if (typeof sortBy !== "string" ||
      !Object.hasOwn(columns, sortBy) ||
      typeof direction !== "string" ||
      !Object.hasOwn(directions, direction)) {
    throw new TypeError("Sort không hợp lệ");
  }
  if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
    throw new TypeError("Limit ngoài range");
  }

  const text =
    `SELECT id, status, total_cents
       FROM reporting.order_public
       WHERE tenant_id = $1 AND status = $2
       ORDER BY ` + columns[sortBy] + " " + directions[direction] +
    `, id ASC
       LIMIT $3`;

  return (await db.query(text, [
    principal.tenantId, status, limit,
  ])).rows;
}
```

Và một unit test với DB fake:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("untrusted status is always bound as data", async () => {
  const calls = [];
  const fakeDb = {
    query: async (text, params) => {
      calls.push({ text, params });
      return { rows: [] };
    },
  };

  await listOrders(
    fakeDb,
    { tenantId: "tenant-a" },
    { status: "paid", sortBy: "createdAt",
      direction: "desc", limit: 20 }
  );

  assert.equal(calls.length, 1);
  assert.match(calls[0].text, /WHERE tenant_id = \$1 AND status = \$2/);
  assert.deepEqual(calls[0].params, ["tenant-a", "paid", 20]);
  assert.match(calls[0].text, /ORDER BY created_at DESC/);
});

test("rejects unknown sort before database query", async () => {
  let called = false;
  const fakeDb = {
    query: async () => { called = true; return { rows: [] }; },
  };

  await assert.rejects(
    listOrders(
      fakeDb,
      { tenantId: "tenant-a" },
      { status: "paid", sortBy: "untrusted-field",
        direction: "desc", limit: 20 }
    ),
    TypeError
  );
  assert.equal(called, false);
});
```

Test này chứng minh repository tạo SQL text với **fixed fragments** và values tách riêng. Nó **không chứng minh tenant A được phân quyền truy cập object A** hoặc RLS đã được cấu hình đúng; cần integration test database.

`tenantId` trong fixture không cần là UUID thật vì fake DB không thực thi SQL; nếu test với PostgreSQL và schema `uuid`, dùng UUID fixture hợp lệ.

## 38. Integration test: dùng chính database role của ứng dụng

Một integration test có thể khởi tạo schema và roles chuyên dụng trong **database test cô lập**, rồi chạy các thử nghiệm:

```text
Given:
  tenant A: order A1, A2
  tenant B: order B1
  runtime role = api_reader
  view = reporting.order_public
  base table = sales.orders

Test:
  - Query view với verified tenant A.
  - Query view không filter tenant, xác nhận cơ chế bảo vệ
    phù hợp thiết kế (RLS hoặc từ chối quyền).
  - Query trực tiếp sales.orders, xác nhận effective grants.
  - Query với tenant B nhưng principal A, xác nhận authz reject.
  - Test session reuse A -> B -> A.
  - Test DML privilege, hidden fields, function privileges.
```

**Một chú ý quan trọng:** Với owner-view chỉ cấp `SELECT` view và không có RLS/tenant predicate, một test `SELECT * FROM reporting.order_public` **có thể trả nhiều tenants**. Điều đó không phải behavior bí ẩn: view này được thiết kế để che cột, không lọc hàng. Nếu business kỳ vọng tenant isolation, phải thêm **một lớp enforce row scope thực sự**, không chỉ assert happy-path query có `WHERE tenant_id=$1`.

Có thể dùng `SET ROLE`/test database accounts để mô phỏng quyền, nhưng phải bảo đảm role switch được phép và test không vô tình giữ quyền của administrator. Đối với production-like environment, kết nối bằng **đúng credentials của runtime role** sẽ giúp phát hiện effective privilege rõ hơn.

Khi test RLS dựa trên tenant session context, tạo **cùng transaction** cho việc đặt context và query, rồi verify khi thay context không giữ data/setting của tenant trước.

## 39. Case study: API danh sách đơn hàng nhiều tenant

Một sản phẩm SaaS có nhiều tenant. Bảng `sales.orders` chứa `tenant_id`, `customer_email`, `internal_note` và `total_cents`. API `GET /orders` chỉ cần trả trạng thái và tổng tiền. Thiết kế cũ:

```javascript
// KHÔNG AN TOÀN: thiếu authz và nối SQL trực tiếp.
app.get("/orders", async (req, res) => {
  const sql =
    "SELECT * FROM sales.orders WHERE tenant_id = '" +
    req.query.tenantId + "' AND status = '" +
    req.query.status + "' ORDER BY " +
    req.query.sortBy;

  const rows = await db.query(sql);
  res.json(rows);
});
```

### 39.1. Những lỗi độc lập

1. **SQL injection:** `tenantId`, `status` và `sortBy` được ghép vào SQL syntax.
2. **Authorization:** tenant ID do client tự khai, không từ authenticated principal.
3. **Excessive data exposure:** `SELECT *` trả cả `customer_email`, `internal_note` không cần thiết.
4. **Database privileges:** app role có thể query base table trực tiếp.
5. **IDOR/BOLA:** query theo tenant không đủ để đảm bảo quyền trên từng order nếu hệ thống có owner/project scopes.
6. **Missing pagination:** request có thể trả quá nhiều rows.
7. **Caching:** response cache có thể lẫn tenant nếu key không scoped.
8. **SQL identifier injection:** dynamic `ORDER BY` không thể sửa bằng value binding đơn thuần.
9. **No statement timeout:** filter/sort có thể gây DB scan lớn.
10. **Logging/privacy:** error logs hoặc raw SQL chứa PII.
11. **Schema drift:** thêm cột nhạy cảm vào base table có thể vô tình xuất hiện qua `SELECT *`.
12. **Không có negative tests:** API hoạt động với tenant A chưa chứng minh không đọc B.

### 39.2. Thiết kế sửa: view chỉ công bố các cột cần thiết

```sql
CREATE VIEW reporting.order_public AS
SELECT
    id,
    tenant_id,
    status,
    total_cents,
    created_at
FROM sales.orders;
```

Dùng runtime role `api_reader` có quyền SELECT view và không có direct base-table SELECT trong mô hình owner-view. Chọn dedicated least-privilege view owner. Xác định row isolation riêng: authenticated-tenant filter + object authorization trong service, hoặc RLS/row-filtering database policy được thiết kế rõ.

**Không tuyên bố chỉ tạo view này đã cô lập tenant.** `SELECT * FROM reporting.order_public` vẫn có thể chứa rows của nhiều tenants nếu caller có quyền và không có row policy.

### 39.3. API mới

```text
GET /orders?status=paid&sortBy=createdAt&direction=desc&limit=20
  -> authenticate principal
  -> derive authorized tenant from session
  -> validate status enum, sort enum, limit range
  -> authorize orders.list within tenant
  -> execute parameterized SELECT from view
  -> apply RLS/role/row policy as designed
  -> return typed DTO with explicit fields
  -> audit without raw PII
```

Khi route yêu cầu một order cụ thể:

```sql
SELECT id, status, total_cents
FROM reporting.order_public
WHERE tenant_id = $1 AND id = $2;
```

Service vẫn xác minh caller có quyền đối với `id` nếu quyền phức tạp hơn tenant-level. Không dùng kết quả `SELECT` trả về một dòng để bỏ qua việc ràng buộc action-level permission.

### 39.4. Thực nghiệm cần đạt

- Input `status` lạ bị schema reject và không thay SQL statement.
- `sortBy` chỉ chọn cột từ allowlist; không nối raw input.
- Tài khoản A không xem order của B qua API, reporting API hoặc cache.
- `api_reader` không đọc trực tiếp bảng nguồn trong mô hình đã chọn.
- View không có `customer_email` và `internal_note`.
- Query thiếu tenant filter **không được mở scope** nếu security contract yêu cầu enforce ở database; nếu chỉ enforce ở service, có test chống mọi đường bỏ filter và ghi rõ defense-in-depth gap.
- Lỗi RLS/permission không được retry bằng admin connection.
- Pagination và query deadline hoạt động khi dataset lớn.
- Migrations/replacements không vô tình khôi phục `SELECT *`.
- Audit không để lộ parameter values hoặc dữ liệu nhạy cảm.
- Owner/invoker mode và effective grants được test bằng runtime role.
- Side channels từ aggregate/functions được xem xét theo threat model.

## 40. Kế hoạch migration từ base-table access sang SQL view

Một hệ thống đã có nhiều repository queries trên base tables nên chuyển đổi theo giai đoạn:

**Giai đoạn 1 — Inventory.** Tìm endpoints, jobs, ORM repositories và scripts đang đọc `sales.orders`; phân loại mục đích, cột cần đọc, tenant scope và quyền.

**Giai đoạn 2 — Thiết kế contract.** Định nghĩa view cột/hàng theo use case, owner/invoker mode, grants, RLS, performance target và fallback policy.

**Giai đoạn 3 — Tạo view phiên bản mới.** Migration chạy bằng role DDL được phê duyệt; dùng explicit columns/schema qualification.

**Giai đoạn 4 — Unit + integration tests.** Kiểm tra parameter binding, sort allowlist, row scope, grants và materialized policies nếu có.

**Giai đoạn 5 — Chuyển runtime code.** ORM/repository query qua view, typed DTO; không dùng nguyên raw `SELECT *` từ view vào response.

**Giai đoạn 6 — Giảm privileges.** Sau khi tất cả consumers cần thiết đã migrate, thu hồi direct base-table privileges theo mô hình quyền. Kiểm tra role membership và pathways khác.

**Giai đoạn 7 — Quan sát production.** Theo dõi permission errors, query latency, row counts, query plan, leaks, cache behavior và rollback readiness.

**Giai đoạn 8 — Loại bỏ legacy.** Dọn old code paths, unused views, overprivileged roles, stale query templates và cập nhật onboarding docs.

**Rollback phải được cân nhắc từ đầu.** Không phục hồi quyền đọc bảng rộng cho API role mà không có risk assessment chỉ để “chữa nhanh lỗi permission”.

## 41. Các ngộ nhận phổ biến

| Ngộ nhận | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| “Dùng SQL view thì không có SQL injection” | Caller vẫn có thể nối values/identifiers vào `SELECT FROM view` | Bind values; allowlist identifiers |
| “VIEW tự che tất cả cột nhạy cảm” | Caller có thể có grant bảng/view khác | Least privilege + effective grant tests |
| “View luôn lọc tenant” | View projection có thể trả mọi tenant | Row policy/authz riêng |
| “View luôn read-only” | Một số view updatable và DML được hỗ trợ | Restrict DML grants; review CHECK OPTION |
| “RLS luôn theo caller khi query qua view” | Có owner-view vs invoker-view semantics | Xác minh DB version và security mode |
| “`security_invoker` có thể cho quyền chỉ view và không cần bảng” | Invoker có thể phải có underlying privileges | Thiết kế role/grants cho phù hợp |
| “`security_barrier` ngăn mọi rò thông tin” | Không sửa grants, aggregate/timing leaks, hay authz | Barrier + quyền + privacy review |
| “`WHERE` luôn chạy theo thứ tự viết” | Optimizer được phép biến đổi biểu thức | Không dựa vào text order cho secrecy |
| “`WITH CHECK OPTION` là RLS” | Chỉ giữ view predicate cho DML theo rule | RLS/authz/grants riêng |
| “Materialized view luôn dùng RLS của base table” | Snapshot là object có quyền/refresh riêng | Snapshot grants/scope riêng |
| “VIEW là index, query chắc chắn nhanh hơn” | Normal view thường không lưu/index riêng | EXPLAIN, base indexes, quotas |
| “Có tenant ID trong query là có quyền” | ID có thể do client tự khai | Principal-derived, authorized tenant |
| “RLS dùng custom session variable là không thể bypass” | Arbitrary SQL có thể sửa context nếu có khả năng | Ngăn SQLi, trusted boundary/roles |
| “SQL identifier có thể bind như values” | Placeholder không thay column/table syntax | Trusted enum-to-SQL mapping |
| “Thêm cột vào bảng không ảnh hưởng view” | Query/permissions/migrations có thể đổi behavior | Versioned schema tests |
| “ORM map view là đủ bảo mật” | ORM có lazy loading/raw SQL/cache và DB grants khác | Repo/authz/DB tests |
| “Aggregate không trả PII nên không lộ data” | Có thể suy từ nhóm nhỏ hoặc lọc nhiều lần | Privacy/aggregation policy |
| “API trả 403 nên database không bị truy cập” | Query/side effects có thể xảy ra trước error | Test DB activity & cache |
| “View owner là admin cho tiện” | Owner quyền cao có thể bypass row policies | Dedicated least-privilege owner |
| “Một bộ test bằng superuser là đủ” | Superuser có thể bypass permissions/RLS | Test với runtime role |

## 42. Checklist code review: SQL view và phòng chống injection

1. View được tạo từ **trusted migration source**, không phải raw SQL client gửi, đúng không?
2. Query `SELECT FROM view` có dùng **parameterized values** thay nối chuỗi không?
3. Tên view/column, `ORDER BY`/direction và identifiers có **server allowlist** không?
4. Tenant ID được lấy từ authenticated/authorized context hay raw request?
5. Object/action/field authorization có độc lập với view không?
6. View có chỉ công bố **cột cần thiết**, không `SELECT *` tùy tiện?
7. Các hidden columns có bị lộ qua direct base-table grants, functions hoặc view khác không?
8. Runtime role có đặc quyền tối thiểu, khác migration/DB admin role không?
9. Owner/definer của view có quyền cao hơn cần thiết hoặc bypass RLS không?
10. Nếu dùng invoker-view, underlying privileges và direct-table access đã được review chưa?
11. PostgreSQL `security_barrier` có cần thiết với predicate và leaky functions không?
12. Có hiểu function/security context và search path của các routines được gọi không?
13. Database RLS/row policy có áp dưới đúng identity, ownership, role membership không?
14. Với tenant session context, có dùng cùng transaction/client, rollback và pool isolation tests không?
15. Session variable có bị nhầm là identity không thể bị thay đổi nếu attacker có SQL capability không?
16. Một view có nhiều JOIN đã đảm bảo tenant scope trên **mọi bảng cần thiết** chưa?
17. View aggregates có thể leak thông tin qua nhóm nhỏ/filter/differencing không?
18. Materialized view có grants, refresh role, snapshot access và freshness policy riêng không?
19. Normal view có được xem đúng là query logic, không giả định có index riêng không?
20. Có pagination, DB statement timeout, concurrency và result-size quotas không?
21. Có review updatable-view semantics và chỉ cấp `SELECT` nếu API read-only không?
22. Nếu dùng `WITH CHECK OPTION`, có test DML khỏi view predicate và các đường DML khác không?
23. ORM cache/lazy loading có query bảng gốc hoặc lẫn tenant không?
24. Có unit tests cho bind values, sort allowlist và data types không?
25. Có integration tests với **credentials của role thật**, không chỉ superuser không?
26. Có negative tests về hidden fields, direct tables, cross-tenant rows và denied actions không?
27. Query errors/logs có tránh lộ SQL texts, secrets, PII và stack traces không?
28. View/schema migration có audit grants, owner, RLS, view dependencies, query plans không?
29. Có regression tests sau DB/ORM/dependency version upgrade không?
30. Có quy trình phân quyền riêng cho report authoring nếu cho tạo SQL động không?
31. Có chống second-order data từ saved filters/config/dashboard reports khi dùng query builder không?
32. Các output từ view đi sang HTML/CSV/JSON có xử lý encoding theo sink không?
33. Nếu quyền view thay đổi, đã rà soát cache, snapshot và các clients còn dùng view cũ chưa?
34. Có người phụ trách view contract, schema policy và performance budgets không?
35. Khi admission/query fails, code có fail closed thay vì retry với privileged connection không?

## 43. Ghi nhớ

**SQL view** giúp biến một truy vấn có cột, JOIN và biểu thức rõ ràng thành **giao diện database có tên**, có thể được cấp quyền riêng. Nó hữu ích khi muốn giới hạn **những cột/quan hệ mà application role có thể trực tiếp truy cập**, giảm lặp query logic và chuẩn hóa dữ liệu trả về.

Nhưng **view không phải bộ lọc injection**. SQL của caller vẫn phải dùng parameter binding cho values và allowlist cho identifiers; RLS, tenant/object/field authorization và effective database grants phải được thiết kế độc lập. **Owner/definer vs invoker** là quyết định bảo mật quan trọng: default view behavior, `security_invoker`, `security_barrier`, ownership chaining và RLS có thể khác nhau theo DBMS/version. Không áp máy móc một mô hình PostgreSQL lên MySQL, SQL Server hay Oracle.

Normal view khác materialized view về lưu trữ, refresh, permissions và chi phí. Một view có thể updatable; `WITH CHECK OPTION` giữ invariant DML trong phạm vi hỗ trợ, không thay row policy hoặc business authorization. Khi dùng view cho tenant/reporting, hãy test cả **SQLi, grants, hidden fields, cross-tenant access, planner/performance, connection pooling, snapshots và side channels**.

Tư duy cần ghi nhớ: **source SQL do server kiểm soát → bound values → authorized database role/view → đúng row/column policy → typed output theo sink**. View là **một lớp** trong chuỗi phòng vệ, không phải phép thay thế các lớp khác.





