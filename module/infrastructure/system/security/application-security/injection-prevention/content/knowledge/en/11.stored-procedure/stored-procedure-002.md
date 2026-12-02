# Dynamic SQL trong stored procedure: bảo vệ ranh giới giữa dữ liệu và câu lệnh

## 1. Vì sao stored procedure vẫn có thể bị SQL injection?

**Stored procedure** là đoạn logic được lưu và thực thi trong hệ quản trị cơ sở dữ liệu. Nó có thể nhận tham số, kiểm tra điều kiện, truy vấn và cập nhật dữ liệu. Nhiều hệ thống sử dụng procedure để tập trung nghiệp vụ, giảm số lần giao tiếp với database hoặc hạn chế quyền truy cập trực tiếp vào bảng.

Nhưng **đặt truy vấn trong procedure không tự động chống SQL injection**. Nếu procedure nhận dữ liệu từ API, job, bản ghi đã lưu hoặc một procedure khác rồi **nối thẳng vào chuỗi SQL động**, database vẫn phải phân tích chuỗi đó như cú pháp SQL tại thời điểm thực thi.

Ví dụ, một API gọi procedure để tìm đơn hàng theo `status` và `sort`. Trong procedure, đoạn mã dựng query theo cách:

```text
"SELECT ... FROM orders WHERE status = '" + p_status + "'"
```

Dữ liệu của `p_status` lúc này không còn được truyền như **giá trị**; nó được chèn vào **SQL text**. Nếu có ký tự với ý nghĩa cú pháp SQL, lệnh có thể bị diễn giải khác với ý định ban đầu.

Bài học thuộc chương **Stored procedure** của mô-đun **Injection Prevention**. Chủ đề trọng tâm là nhận diện và phòng chống **SQL injection trong dynamic SQL bên trong procedure**: bind tham số, kiểm soát identifier, hạn chế quyền thực thi, xác định ranh giới tin cậy và kiểm thử các đường đi dữ liệu. Những kỹ thuật này dựa trên cùng nguyên tắc tổng quát áp dụng với NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection: **không để dữ liệu không tin cậy trở thành cú pháp có thẩm quyền ở hệ thống đích**.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **SQL tĩnh trong procedure** và **dynamic SQL được tạo rồi chạy tại runtime**.
- Chỉ ra điểm injection khi dùng `EXECUTE`, `EXEC` hoặc API tương đương với chuỗi SQL được nối từ tham số.
- Sử dụng `EXECUTE ... USING` của PostgreSQL và `sp_executesql` của SQL Server để bind **giá trị**.
- Dùng allowlist, identifier quoting và kiểm soát quyền khi thật sự cần thay đổi tên cột/bảng/schema.
- Hiểu rủi ro tăng quyền từ `SECURITY DEFINER`, `EXECUTE AS`, `search_path` và quyền database quá rộng.
- Thiết kế kiểm thử từ đầu vào API đến kết quả thực thi procedure, không chỉ dựa trên HTTP status.

## 2. SQL tĩnh và SQL động khác nhau thế nào?

SQL tĩnh có cấu trúc được xác định ngay trong định nghĩa procedure; các tham số được SQL engine xử lý như giá trị dữ liệu. Dynamic SQL là văn bản lệnh được dựng trong lúc chạy, sau đó được database parse/thực thi.

| Khía cạnh | SQL tĩnh trong procedure | Dynamic SQL trong procedure |
| --- | --- | --- |
| Query text | Cố định trong thân procedure | Có thể thay đổi theo logic runtime |
| Tham số dữ liệu | Thường được tham chiếu bằng biến/tham số của procedure | Cần binding riêng ở API chạy SQL động |
| Tên bảng/cột | Thường cố định | Có thể được chọn động, phải kiểm soát nguồn |
| Nguy cơ SQLi | Thấp nếu không có đường nối cú pháp không tin cậy | Cao nếu dựng query bằng raw string từ nguồn không tin cậy |
| Quyền database | Vẫn phụ thuộc role/ngữ cảnh thực thi | Đặc biệt nhạy cảm khi SQL động chạy với quyền mở rộng |
| Khi nên sử dụng | Hầu hết nghiệp vụ có query rõ ràng | Báo cáo linh hoạt, cột sort được chọn, schema/partition được kiểm soát |

Sơ đồ ranh giới:

```mermaid
flowchart LR
    A["HTTP client / job / dữ liệu đã lưu"] --> B["API / service"]
    B --> C["Stored procedure: tham số"]
    C --> D["Kiểm tra kiểu và quyền"]
    D --> E{"Cần SQL động?"}
    E -->|"Không"| F["SQL tĩnh với biến"]
    E -->|"Có"| G["Allowlist cấu trúc + bind giá trị"]
    G --> H["EXECUTE USING / sp_executesql"]
    F --> I["DB engine"]
    H --> I
    C -.->|"Không nối raw input thành lệnh"| I
```

**Nguồn không tin cậy không chỉ là HTTP request trực tiếp.** Một tên cột hoặc filter từng được lưu trong database có thể trở thành nguồn gây *second-order SQL injection* nếu job nền/procedure lấy nó ra và nối vào SQL. Việc dữ liệu đã đi qua một procedure khác, hàng đợi hoặc bảng cấu hình **không làm nó tự trở thành trusted SQL fragment**.

## 3. Anti-pattern: nối tham số trực tiếp trong procedure

### 3.1. Ví dụ PostgreSQL không an toàn

Giả sử tồn tại bảng minh họa `app.orders` có các cột `id`, `tenant_id`, `status`, `total` và `created_at`. Procedure/function sau cho thấy cách sai khi xử lý một tham số lọc:

```sql
-- KHÔNG AN TOÀN: chỉ nhằm nhận diện lỗ hổng.
CREATE OR REPLACE FUNCTION app.unsafe_orders(p_status text)
RETURNS SETOF app.orders
LANGUAGE plpgsql
AS $$
BEGIN
  RETURN QUERY EXECUTE
    'SELECT * FROM app.orders WHERE status = ''' ||
    p_status ||
    '''';
END;
$$;
```

Phần `p_status` bị chèn vào *SQL literal* bằng phép nối chuỗi. Một giá trị có dấu nháy có thể gây lỗi cú pháp hoặc thay đổi cách database phân tích điều kiện. Chạy function bằng cách **bind tham số tại API gọi function** vẫn chưa đủ nếu bên trong function lại nối tham số đó thành raw SQL.

### 3.2. Ví dụ SQL Server không an toàn

```sql
-- KHÔNG AN TOÀN: không áp dụng cho production.
CREATE OR ALTER PROCEDURE dbo.UnsafeOrders
  @Status nvarchar(30)
AS
BEGIN
  DECLARE @sql nvarchar(max);
  SET @sql = N'SELECT id, status FROM dbo.orders WHERE status = '''
             + @Status + N'''';

  EXEC (@sql);
END;
```

`EXEC (@sql)` thực thi một chuỗi T-SQL đã được tạo. Nếu `@sql` được nối từ tham số client, những giá trị ấy có cơ hội ảnh hưởng đến cú pháp. Rủi ro cũng tồn tại khi nội dung raw đến từ bảng cấu hình, dữ liệu import hoặc tham số của procedure lồng nhau.

**Không nên chống SQLi bằng cách xóa dấu nháy, blacklist dấu chấm phẩy hoặc tự escape một số ký tự.** SQL có nhiều biểu thức và ngữ cảnh; kiểm tra bằng blacklist không thay thế việc giữ dữ liệu tách khỏi query text.

### 3.3. Tên cột/bảng cũng có thể bị injection

```sql
-- KHÔNG AN TOÀN: raw identifier và direction.
EXECUTE 'SELECT id, status FROM app.orders ORDER BY ' ||
        p_sort_column || ' ' || p_direction;
```

Tên cột và hướng sort nằm ở **cấu trúc SQL**. Dù không có chuỗi literal nào bị phá, việc cho caller kiểm soát một biểu thức `ORDER BY` vẫn nguy hiểm. Cần **allowlist/mapping** cho cấu trúc; không thể bind tên cột bằng một value placeholder.

## 4. Quy tắc nền tảng: giá trị được bind, cấu trúc được chọn từ allowlist

Trong procedure dùng SQL động, hãy phân loại từng phần của lệnh:

| Thành phần | Ví dụ | Biện pháp đúng |
| --- | --- | --- |
| Giá trị lọc | `tenant_id`, `status`, `order_id` | Parameter binding (`USING`, `sp_executesql` parameter). |
| Giá trị tìm kiếm | Tên, email, từ khóa | Binding; nếu dùng `LIKE`, thêm chính sách wildcard/literal. |
| Giới hạn phân trang | `limit`, `offset` | Kiểm tra khoảng số và bind nếu dialect/API hỗ trợ. |
| Tên cột sort | `created_at`, `total` | Enum nghiệp vụ → mapping tới cột cố định; identifier quoting khi cần. |
| Hướng sort | `ASC`, `DESC` | Enum → keyword cố định, không nối raw direction. |
| Tên schema/bảng | `app.orders`, bảng phân vùng | Chỉ lấy từ registry/metadata đáng tin cậy và được phân quyền; quote đúng từng identifier. |
| Biểu thức/`JOIN`/`GROUP BY` | Báo cáo linh hoạt | Các cấu trúc do server định nghĩa; không dùng raw SQL fragment từ request. |
| Quyền xem bản ghi | Người dùng/tenant/role | Xác thực, authorization, RLS hoặc policy database phù hợp. |

**Prepared statement và binding không biến một chuỗi thành identifier.** Ví dụ trong PostgreSQL:

```sql
-- Sai: $1 đại diện cho một giá trị, không phải tên bảng.
EXECUTE 'SELECT * FROM $1' USING 'app.orders';

-- Sai về ý nghĩa: "total" không được biến thành cột total.
EXECUTE 'SELECT id FROM app.orders ORDER BY $1' USING 'total';
```

Cơ chế quote identifier theo dialect (PostgreSQL `format('%I', name)`, SQL Server `QUOTENAME(name)`) giúp một tên được diễn giải như **một identifier**, nhưng **không tự đảm bảo** nó là bảng/cột mà người gọi có quyền truy cập. Luôn kiểm soát tập đối tượng được phép trước khi quote.

## 5. PostgreSQL: `EXECUTE ... USING` và `format('%I')`

### 5.1. Ví dụ đầy đủ: lọc đơn hàng và sort động được kiểm soát

Giả định database có schema `app` và bảng `app.orders` với:

- `id uuid`, `tenant_id uuid`;
- `status text`;
- `total numeric`;
- `created_at timestamptz`.

Function chỉ cho client chọn **ý định sắp xếp** `created`/`total` và `asc`/`desc`, không nhận SQL fragment tùy ý. Giá trị tenant phải đến từ lớp xác thực đáng tin cậy hoặc một chính sách bắt buộc ở database.

Ví dụ dùng **stored function** PostgreSQL vì cần trả về nhiều dòng bằng `RETURN QUERY EXECUTE`. Một **stored procedure** PostgreSQL gọi bằng `CALL` cũng có thể dùng `EXECUTE ... USING` để chạy SQL động, nhưng cơ chế trả kết quả khác và không sử dụng `RETURN QUERY` theo mẫu này. Nguyên tắc chống injection áp dụng cho cả hai loại routine.

```sql
CREATE OR REPLACE FUNCTION app.search_orders(
  p_tenant_id uuid,
  p_status text DEFAULT NULL,
  p_sort text DEFAULT 'created',
  p_direction text DEFAULT 'desc'
)
RETURNS TABLE (
  order_id uuid,
  status text,
  total numeric,
  created_at timestamptz
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
  v_sort_column text;
  v_direction text;
  v_sql text;
BEGIN
  IF p_tenant_id IS NULL THEN
    RAISE EXCEPTION 'Tenant is required' USING ERRCODE = '22023';
  END IF;

  IF p_status IS NOT NULL
     AND p_status NOT IN ('new', 'paid', 'cancelled') THEN
    RAISE EXCEPTION 'Invalid status' USING ERRCODE = '22023';
  END IF;

  CASE p_sort
    WHEN 'created' THEN v_sort_column := 'created_at';
    WHEN 'total' THEN v_sort_column := 'total';
    ELSE RAISE EXCEPTION 'Invalid sort' USING ERRCODE = '22023';
  END CASE;

  CASE p_direction
    WHEN 'asc' THEN v_direction := 'ASC';
    WHEN 'desc' THEN v_direction := 'DESC';
    ELSE RAISE EXCEPTION 'Invalid direction'
      USING ERRCODE = '22023';
  END CASE;

  v_sql := format(
    'SELECT o.id, o.status, o.total, o.created_at
       FROM app.orders AS o
      WHERE o.tenant_id = $1
        AND ($2::text IS NULL OR o.status = $2)
      ORDER BY o.%I %s, o.id ASC',
    v_sort_column, v_direction
  );

  RETURN QUERY EXECUTE v_sql USING p_tenant_id, p_status;
END;
$$;
```

**Giải thích từng lớp:**

1. `SECURITY INVOKER` (cũng là mặc định trong PostgreSQL) cho function chạy với quyền của người gọi, thay vì tự nâng quyền lên chủ sở hữu function.
2. `p_status` và `p_tenant_id` xuất hiện trong chuỗi SQL động **chỉ dưới dạng placeholder `$1`/`$2`**; `RETURN QUERY EXECUTE ... USING` cung cấp giá trị tương ứng.
3. `p_sort` được chuyển qua `CASE` thành một tên cột duy nhất do code định nghĩa. `format('%I', v_sort_column)` quote tên cột theo luật identifier của PostgreSQL; trong SQL mẫu, phần `o.` cố định.
4. `p_direction` chỉ được phép chọn hai keyword cố định `ASC` hoặc `DESC`. `%s` chỉ là **nội suy chuỗi**, không phải cơ chế escape, nên ở đây an toàn **vì `v_direction` không chứa raw input**.
5. `app.orders` đã được schema-qualify và không do client chọn; điều kiện `tenant_id` dùng một giá trị được bind.
6. `o.id ASC` là khóa sắp xếp phụ giúp kết quả ổn định khi nhiều hàng có cùng `total` hoặc `created_at`.

**Chú ý về phân quyền tenant:** tham số `p_tenant_id` không tự trở thành đáng tin chỉ vì có kiểu `uuid`. Nếu database cho các client ít tin cậy gọi trực tiếp function và truyền bất kỳ tenant ID nào, function trên **chưa tự bảo vệ khỏi truy cập khác tenant**. Phải hạn chế quyền gọi và quyền bảng, dùng row-level security (RLS) hoặc ánh xạ tenant từ ngữ cảnh đã được database xác minh. Nếu function chỉ được gọi qua backend, backend phải lấy tenant từ phiên/token đã xác thực và thực thi kiểm tra quyền; các lớp khác vẫn cần giảm nguy cơ bypass.

### 5.2. Gọi function từ backend

Đoạn TypeScript minh họa dùng `pg` để bind cả tham số truyền vào function. Việc kiểm tra schema vẫn cần thực hiện ở HTTP handler hoặc service.

```ts
import { Pool } from "pg";
import { z } from "zod";

const pool = new Pool();
const searchSchema = z.object({
  status: z.enum(["new", "paid", "cancelled"]).nullable().optional(),
  sort: z.enum(["created", "total"]).default("created"),
  direction: z.enum(["asc", "desc"]).default("desc"),
}).strict();

export async function searchOrders(
  rawQuery: unknown,
  tenantIdFromVerifiedSession: string,
) {
  const input = searchSchema.parse(rawQuery);

  const result = await pool.query(
    `SELECT *
       FROM app.search_orders($1::uuid, $2::text, $3::text, $4::text)`,
    [
      tenantIdFromVerifiedSession,
      input.status ?? null,
      input.sort,
      input.direction,
    ],
  );
  return result.rows;
}
```

**Hai lần tách cấu trúc và dữ liệu:** backend bind tham số khi gọi function; bên trong function lại dùng `EXECUTE ... USING` cho SQL động. Nếu một trong hai lớp nội suy raw data thành câu lệnh, lớp kia không đảm bảo loại bỏ hết SQL injection.

### 5.3. Identifier động thực sự cần thiết

Nếu công cụ quản trị nội bộ cần chọn bảng từ một tập đã định nghĩa, quy trình đúng là:

1. Xác minh người gọi có quyền thực hiện nghiệp vụ.
2. Ánh xạ mã tài nguyên từ một registry **được ứng dụng/server quản lý** sang tên schema và table.
3. Quote **từng identifier** riêng bằng `%I`, thay vì nối raw string.
4. Bind các giá trị `WHERE` qua `USING`.

Ví dụ minh họa một đoạn thân procedure sau khi `v_schema` và `v_table` đã được kiểm tra bằng allowlist và policy:

```sql
v_sql := format(
  'SELECT id FROM %I.%I WHERE tenant_id = $1',
  v_schema,
  v_table
);

RETURN QUERY EXECUTE v_sql USING p_tenant_id;
```

`%I.%I` đại diện cho **hai identifier riêng**. Không dùng `format('%I', 'app.orders')` nếu muốn chỉ `app` là schema và `orders` là bảng: cách đó tạo một identifier có dấu chấm trong tên. `%L` của PostgreSQL có thể tạo SQL literal đã quote, nhưng với **data values trong dynamic SELECT/UPDATE/DELETE/INSERT**, ưu tiên `USING` thay vì nhúng literal.

**Lưu ý về cú pháp:** `EXECUTE ... USING` trong PL/pgSQL là cơ chế thực thi SQL động *bên trong* procedure/function và không giống SQL-level `PREPARE`/`EXECUTE`. Các utility statement có thể có quy tắc bind khác với các lệnh truy vấn thông thường; không dùng raw nối chuỗi để thay thế một cách tùy tiện.

## 6. SQL Server: `sp_executesql` thay vì `EXEC(@sql)` với giá trị nối sẵn

Trong Microsoft SQL Server, `sp_executesql` cho phép truyền một chuỗi T-SQL có **tham số được khai báo riêng**. Quy tắc giống PostgreSQL: giá trị được bind; tên cột/bảng phải do server chọn hoặc qua cơ chế quote identifier phù hợp.

```sql
CREATE OR ALTER PROCEDURE dbo.SearchOrders
  @TenantId uniqueidentifier,
  @Status nvarchar(30) = NULL,
  @SortKey nvarchar(20) = N'created',
  @Direction nvarchar(4) = N'desc'
AS
BEGIN
  SET NOCOUNT ON;

  DECLARE @SortExpression nvarchar(50);
  DECLARE @DirectionSql nvarchar(4);

  SET @SortExpression = CASE @SortKey
    WHEN N'created' THEN N'o.created_at'
    WHEN N'total' THEN N'o.total'
    ELSE NULL
  END;

  SET @DirectionSql = CASE @Direction
    WHEN N'asc' THEN N'ASC'
    WHEN N'desc' THEN N'DESC'
    ELSE NULL
  END;

  IF @TenantId IS NULL
    THROW 50001, N'Tenant is required', 1;
  IF @SortExpression IS NULL OR @DirectionSql IS NULL
    THROW 50002, N'Invalid sort option', 1;

  DECLARE @Sql nvarchar(max) =
    N'SELECT o.id, o.status, o.total, o.created_at
        FROM dbo.orders AS o
       WHERE o.tenant_id = @tenant
         AND (@status IS NULL OR o.status = @status)
       ORDER BY ' + @SortExpression + N' ' + @DirectionSql
       + N', o.id ASC';

  EXEC sys.sp_executesql
    @stmt = @Sql,
    @params = N'@tenant uniqueidentifier, @status nvarchar(30)',
    @tenant = @TenantId,
    @status = @Status;
END;
```

Ở đây:

- `@SortExpression` và `@DirectionSql` **không lấy nguyên văn từ client**; chúng chỉ có thể là các mảnh SQL do người viết ứng dụng định nghĩa.
- `@tenant` và `@status` được khai báo trong `@params` và truyền bằng `sp_executesql`, nên không bị nối thành literal T-SQL.
- Có kiểm tra option sai trước khi dựng câu lệnh.
- `@TenantId` phải đến từ nguồn quyền đã được backend/DB xác minh, không phải một giá trị tin cậy chỉ vì nó hợp lệ về định dạng.

SQL Server hỗ trợ hàm `QUOTENAME` cho identifier, nhưng chỉ quote đúng cú pháp **không đồng nghĩa** bảng/cột được phép sử dụng. Với định danh nhiều phần như `schema.table`, phải quote từng phần, xác minh độ dài/giới hạn của `sysname` và quyền truy cập. Không dùng `QUOTENAME` để thay thế bind parameters cho data values.

**Đặc biệt:** `EXECUTE AS`, ownership chaining, chữ ký module và quyền truy cập đối tượng có thể thay đổi effective permissions của procedure/dynamic SQL. Cần kiểm tra riêng chính sách bảo mật theo đúng SQL Server deployment, không giả định một procedure chạy với đúng quyền của caller trong mọi cấu hình.

## 7. Dynamic SQL kết hợp quyền cao: rủi ro tăng quyền

### 7.1. `SECURITY DEFINER` của PostgreSQL

Function `SECURITY DEFINER` thực thi với quyền của **chủ sở hữu function**, không phải mặc định quyền của người gọi. Nó hữu ích trong một số mô hình cấp quyền, nhưng tạo ra ranh giới cực kỳ nhạy cảm: **SQL động không an toàn trong function quyền cao có thể mở rộng tác động của injection**.

Những biện pháp cần cân nhắc:

- Chỉ dùng `SECURITY DEFINER` khi có nhu cầu thật sự; nếu không, giữ `SECURITY INVOKER`.
- Chủ sở hữu function nên là role chuyên dụng có quyền tối thiểu, không phải superuser hoặc role có quyền không cần thiết.
- Với function cần quyền cao, khóa `search_path` về schema tin cậy; tránh schema do attacker có thể tạo đối tượng và cân nhắc đặt `pg_temp` sau các schema đáng tin khi phù hợp.
- Schema-qualify tên bảng/function quan trọng, đặc biệt khi có khả năng tên đối tượng bị shadowing.
- Hạn chế quyền `EXECUTE` của function; không để `PUBLIC` gọi function nhạy cảm theo mặc định nếu điều đó không phù hợp.
- Không vô tình vô hiệu hóa RLS qua quyền của owner/role `BYPASSRLS`; kiểm tra hành vi RLS với đúng owner và các tùy chọn liên quan.
- Kết hợp allowlist cấu trúc và bind giá trị **ngay cả khi** đã kiểm soát quyền.

Một mẫu cấu hình `search_path` cho function có quyền cao có thể là `SET search_path = pg_catalog, app, pg_temp`, với điều kiện `app` là schema tin cậy không cho đối tượng không tin cậy được tạo vào. Đây không phải câu lệnh đủ bảo đảm an toàn nếu các object/role khác vẫn được cấu hình rộng.

### 7.2. Các procedure khác, SQL Server và quyền truy cập

Với SQL Server, cơ chế `EXECUTE AS` hoặc ký module cũng có thể khiến lệnh SQL bên trong procedure chạy với quyền khác người gọi. Với MySQL, stored routine `SQL SECURITY DEFINER` so với `INVOKER` có ý nghĩa tương tự về quyền. Vì vậy cần review cả **nguồn input**, **cách xây SQL động**, **effective role** và **đối tượng database** mà routine được phép truy cập.

**Ít quyền nhất (least privilege)** không thay thế binding và allowlist. Nó giúp giảm ảnh hưởng khi một chỗ bị lỗi. Ngược lại, query đã được bind đúng vẫn có thể đọc dữ liệu ngoài phạm vi nếu chính sách phân quyền không đúng.

## 8. Khi nào không nên dùng dynamic SQL?

Nhiều tình huống không cần dynamic SQL:

- **Tìm bản ghi theo ID/status:** viết SQL tĩnh và dùng tham số của procedure.
- **Sắp xếp trong tập rất nhỏ:** cân nhắc các câu SQL tĩnh riêng cho từng phương án hoặc mapping ở service.
- **Nhiều bộ lọc tùy chọn:** có thể dùng SQL tĩnh với điều kiện tùy chọn; cần cân nhắc hiệu năng/index khi dữ liệu lớn.
- **Nhiều thao tác nghiệp vụ:** dùng nhiều procedure rõ ràng thay vì một procedure nhận `action` và raw SQL fragment.
- **Chọn bảng phân vùng:** nếu database đã có native partitioning, thường nên để planner xử lý thay vì cho client truyền tên bảng vật lý.
- **Báo cáo ad hoc:** nếu thật sự cần query linh hoạt, dùng query builder có schema/type an toàn, kiểm soát field/operation và cấp quyền qua lớp báo cáo riêng.

Dynamic SQL có thể làm việc quản lý execution plan, logging và hiệu năng phức tạp hơn. Trong PostgreSQL, PL/pgSQL `EXECUTE` tạo và lập kế hoạch query động tại thời điểm chạy; có thể khác với cơ chế cache plan của SQL tĩnh. `sp_executesql` của SQL Server có thể hỗ trợ kế hoạch thực thi tái sử dụng trong điều kiện phù hợp, nhưng vẫn cần đánh giá truy vấn thực tế.

**Không nên dùng dynamic SQL chỉ để “giải quyết” dấu nháy trong dữ liệu.** Prepared statement hoặc SQL tĩnh với tham số đã đáp ứng nhiệm vụ đó.

## 9. Chiến lược kiểm thử SQL injection trong procedure

Kiểm thử cần đi qua cả hai ranh giới: **API → tham số procedure** và **procedure → dynamic SQL text**. Hãy dùng database test có dữ liệu giả, role tối thiểu, không chạy payload nguy hiểm trên hệ thống dùng chung.

| Ca kiểm thử | Input/điều kiện | Hành vi kỳ vọng |
| --- | --- | --- |
| Trạng thái hợp lệ | `status=paid` | Query chỉ lọc theo giá trị `paid` của tenant có quyền. |
| Trạng thái có dấu nháy | `status=O'Reilly` ở procedure hỗ trợ chuỗi bất kỳ | Giá trị được bind; không thành cú pháp SQL hay lỗi parser do nối chuỗi. |
| Chuỗi giống SQLi | `status=' OR '1'='1` trong bài test giá trị text | Không biến thành điều kiện `OR`; nếu nghiệp vụ chỉ nhận enum thì bị validation từ chối. |
| Chọn sort hợp lệ | `sort=total&direction=asc` | Query động chỉ có `o."total" ASC` ở PostgreSQL, hoặc fragment tương ứng do mapping tạo. |
| Sort sai | `sort=total DESC` | Bị từ chối trước `EXECUTE`, không đi vào SQL text. |
| Direction sai | `direction=DESC;...` | Bị từ chối vì không thuộc enum. |
| Tên bảng tùy ý | `table=other_table` | Không được dùng trực tiếp; chỉ chọn được tài nguyên trong registry được phân quyền. |
| Null/sai kiểu | `tenantId` null, `sort` object, chuỗi quá dài | Bị từ chối theo hợp đồng schema hoặc trong procedure; không phát sinh query ngoài dự kiến. |
| Bảng/cột chứa ký tự đặc biệt | Identifier hợp lệ nhưng cần quote | Được quote đúng qua API dialect; không làm thay đổi ranh giới schema/table. |
| Tham số GET lặp | Nhiều `sort` hoặc `status` trong request | Parser và validation xử lý nhất quán, không chọn ngẫu nhiên giá trị. |
| Thử đổi tenant | Caller truyền tenant của người khác | Không được đọc dữ liệu trái quyền, kể cả khi cú pháp SQL hoàn toàn an toàn. |
| Caller có role hạn chế | Chạy procedure dưới đúng DB role production | Chỉ truy cập bảng/hành động cần thiết, không cần superuser. |
| Search path bị can thiệp | Tạo tên object trùng trong schema không tin cậy ở test | Function quyền cao không resolve sang object do attacker kiểm soát. |
| RLS/`SECURITY DEFINER` | Kiểm thử các owner/role có và không có RLS | Policy hàng và hiệu lực quyền đúng theo thiết kế. |
| Dữ liệu second-order | Giá trị “cấu trúc” đã lưu rồi dùng lại | Không bị nối raw thành SQL ở job/procedure chạy sau. |
| Output/log lỗi | Query fail hoặc hết timeout | Trả lỗi ổn định; không lộ raw SQL chứa bí mật, secret hay stack trace. |

### Kiểm thử cấu trúc SQL, không chỉ HTTP status

Unit test của lớp service có thể xác nhận các tham số procedure được bind ở lời gọi driver. Nhưng điều đó **chưa chứng minh** phần `EXECUTE` bên trong procedure an toàn; cần thêm kiểm tra source/routine và **integration test trên database**.

Trong PostgreSQL, có thể quan sát query động bằng log/tracing phù hợp trong môi trường test hoặc thiết kế các trường hợp không cho phép thay đổi tên bảng/cột. Với SQL Server, review `@stmt` và danh sách `@params` đưa vào `sp_executesql`. Nên kiểm tra cả những ca dùng đúng quyền caller thay vì tài khoản phát triển có quyền cao.

Một ví dụ tư duy để review:

```text
Yêu cầu 1: sort=created  → SQL chứa ORDER BY o."created_at" DESC
Yêu cầu 2: sort=total    → SQL chứa ORDER BY o."total" DESC
Yêu cầu 3: sort=raw_sql  → Bị từ chối, không tạo câu lệnh thứ ba

Ở cả yêu cầu 1 và 2:
  tenant_id, status → chỉ có ở bind values,
  không xuất hiện như SQL code được nối từ request.
```

Với giá trị đầu vào bất thường, kết quả kiểm thử đúng không nhất thiết là trả lỗi: nếu field được phép chứa ký tự như dấu nháy, nó phải vẫn được xem như **dữ liệu hợp lệ**; nếu field chỉ cho phép enum, nó phải bị từ chối bởi schema. Đừng nhầm **validation** với **SQL injection prevention**.

## 10. Những hiểu lầm cần tránh

- **“Procedure luôn chống SQL injection.”** Chỉ những đoạn thực sự giữ input tách khỏi SQL text mới có đặc tính đó.
- **“API đã bind tham số khi gọi procedure là đủ.”** Procedure vẫn có thể nối chính tham số đó thành SQL động.
- **“`EXECUTE ... USING` có thể bind bảng/cột.”** Placeholder đại diện cho data values, không phải identifier hoặc SQL keyword.
- **“`format('%I', name)` cho phép dùng mọi bảng.”** Identifier quoting ngăn lỗi cú pháp do tên, nhưng không cho phép đọc bảng bất kỳ.
- **“`%s` trong PostgreSQL format là escape an toàn.”** `%s` chỉ thay chuỗi; chỉ dùng khi đầu vào đã là hằng số/mảnh SQL đáng tin.
- **“`sp_executesql` tự an toàn dù đã nối input vào @stmt.”** Nếu raw input đã làm thay đổi `@stmt`, parameter binding cho các phần khác không cứu được query.
- **“`QUOTENAME` thay thế phân quyền.”** Việc quote đúng không chứng minh đối tượng thuộc tập cho phép hoặc được caller truy cập.
- **“`SECURITY DEFINER` giúp procedure an toàn hơn.”** Nó có thể khuếch đại ảnh hưởng của injection hoặc lỗi quyền nếu cấu hình sai.
- **“Đã lưu dữ liệu trong bảng cấu hình thì đáng tin.”** Đây vẫn có thể là dữ liệu second-order do người ngoài ảnh hưởng.
- **“Chỉ cần chặn dấu nháy.”** Dynamic SQL injection có thể nằm trong `ORDER BY`, tên identifier, operator hoặc biểu thức mà không cần phá literal.

## 11. Checklist review trước khi triển khai

1. Routine có thật sự cần SQL động không, hay có thể chuyển sang SQL tĩnh với tham số?
2. Đã đánh dấu tất cả nguồn tham số từ HTTP/client, file, database và job, kể cả input second-order chưa?
3. Có chỗ nào dùng `EXECUTE`, `EXEC(@sql)`, `PREPARE`, raw query hoặc nối chuỗi từ dữ liệu không tin cậy không?
4. Mọi **data value** có được bind qua `USING`, `sp_executesql` hoặc API parameterized tương đương của dialect không?
5. Các **identifier, sort, direction, operator, JOIN, GROUP BY** có được chọn từ allowlist/mapping do server quản lý không?
6. Identifier buộc phải động có được quote bằng API đúng dialect **sau khi** xác minh quyền và tập đối tượng được phép không?
7. Function/procedure chạy với `INVOKER` hay `DEFINER`/`EXECUTE AS`? Effective role, `search_path`, RLS và quyền bảng đã được audit chưa?
8. Tenant/user/role có lấy từ nguồn xác thực đáng tin cậy hay chỉ từ tham số do caller tự cung cấp?
9. Có kiểm soát kích thước, số trường, query complexity, timeout, giới hạn kết quả, tài nguyên DB và log an toàn không?
10. Integration test đã kiểm tra dấu nháy, option sai, raw identifier, quyền khác tenant, RLS và dữ liệu second-order chưa?

**Nguyên tắc cốt lõi:** **stored procedure không phải lá chắn chống SQL injection theo mặc định**. Với SQL động trong procedure, **tham số hóa mọi giá trị**, **allowlist/quote đúng mọi identifier bắt buộc động**, và **giới hạn quyền thực thi**. Chỉ khi cả cấu trúc câu lệnh, dữ liệu đầu vào và quyền truy cập đều được kiểm soát, ứng dụng mới có thể sử dụng dynamic SQL một cách an toàn và có thể kiểm chứng.
