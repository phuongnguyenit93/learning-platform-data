# Table name không bind như value: SQL cấu trúc động và cách phòng chống injection

## 1. Vấn đề cốt lõi

**SQL cấu trúc động** là trường hợp ứng dụng cần thay đổi một phần **cú pháp** của truy vấn theo yêu cầu, chẳng hạn tên bảng, tên cột, `ORDER BY`, hướng sắp xếp hoặc danh sách cột được phép trả về. Điều này khác với truyền các **giá trị dữ liệu** như `tenantId`, `status`, số tiền hoặc khoảng ngày.

Trong phòng chống SQL injection, **prepared statement** và **bind parameter** là cơ chế quan trọng vì chúng giữ giá trị người dùng tách khỏi cấu trúc SQL. Nhưng parameter **không đại diện cho tên bảng**. Truy vấn dưới đây không có ý nghĩa “chọn bảng có tên bằng giá trị `$1`”:

```sql
-- Sai: $1 là vị trí truyền VALUE, không phải TABLE IDENTIFIER.
SELECT id, created_at
FROM $1
WHERE tenant_id = $2;
```

Với PostgreSQL, ví dụ này gây lỗi cú pháp tại `FROM $1`. Những cú pháp tương đương ở driver khác như `?` hay `@p1` cũng không biến placeholder thành tên bảng. Prepared statement giúp truyền **giá trị** an toàn, nhưng tên bảng là thành phần **identifier** phải được xác định khi SQL được phân tích cú pháp.

Điều này tạo một bẫy phổ biến: lập trình viên biết phải bind input, nhưng khi nhận thấy table name không bind được, họ chuyển sang nối trực tiếp tên bảng từ request:

```ts
// KHÔNG AN TOÀN: tableName đến từ request/query/body.
const sql =
  "SELECT * FROM " + untrustedTableName + " WHERE tenant_id = $1";
const rows = await db.query(sql, [principal.tenantId]);
```

`tenant_id` được bind an toàn nhưng **phần `FROM` vẫn có thể bị điều khiển**. Kẻ tấn công có thể thay đổi bảng, thêm cú pháp `JOIN` hoặc những phần SQL khác tùy theo dialect, driver và quyền của tài khoản DB.

Trong bài này, chúng ta giải quyết chính xác câu hỏi **“Table name không bind như value: vậy xây SQL động an toàn như thế nào?”**, đồng thời đặt nó trong phạm vi rộng hơn của module Injection Prevention: khi dữ liệu không tin cậy có nguy cơ bị diễn giải như truy vấn hoặc lệnh, cần tách rõ dữ liệu với cấu trúc và giới hạn quyền thực thi.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **SQL value**, **identifier** và **SQL fragment**.
2. Giải thích vì sao `FROM $1` sai, còn `WHERE tenant_id = $1` hợp lệ.
3. Chọn thiết kế không cần dynamic table khi có thể; khi buộc phải dùng, ánh xạ từ key hợp lệ sang **identifier tin cậy**.
4. Phối hợp **allowlist, identifier quoting, query parameterization, authorization và least privilege**.
5. Kiểm thử rằng một đầu vào độc hại không thể thay đổi cấu trúc truy vấn hoặc mở rộng tập dữ liệu.

## 2. Cơ chế bind parameter: SQL là cú pháp, parameter là dữ liệu

Trình điều khiển DB gửi câu SQL và các giá trị của placeholder theo giao thức truy vấn tương ứng. Database phân tích cú pháp SQL để biết `FROM` trỏ đến quan hệ nào, điều kiện nào được so sánh, cột nào được sắp xếp; các placeholder trong vị trí biểu thức nhận giá trị phù hợp khi thực thi.

| Vị trí SQL | Có bind parameter thay vị trí đó được không? | Cách làm phù hợp |
| --- | --- | --- |
| Giá trị điều kiện `WHERE tenant_id = $1` | Có | Bind `tenantId` đã được xác thực |
| Giá trị chuỗi `status = $2` | Có | Bind giá trị `status` |
| Khoảng giới hạn `LIMIT $3` trong PostgreSQL | Có | Validate số nguyên trong giới hạn rồi bind |
| Tên bảng sau `FROM` | Không | Chọn từ tập tên bảng cố định hoặc quote identifier đã được kiểm soát |
| Tên cột trong `SELECT` hoặc `ORDER BY` | Không | Ánh xạ cột từ allowlist |
| Từ khóa `ASC`, `DESC` | Không | Chọn literal SQL cố định từ enum |
| Toán tử hoặc một mảnh `JOIN` | Không | Dùng query template/các nhánh SQL đã kiểm soát |
| Danh sách giá trị `IN (...)` | Không thay cả danh sách bằng một chuỗi nối thủ công | Dùng array binding phù hợp DB, hoặc tạo đúng số placeholder |

Một lỗi gần giống xuất hiện khi muốn sắp xếp động:

```sql
-- Sai về ý nghĩa: $1 là một giá trị, không phải tên cột động.
SELECT id, total_amount FROM app.orders ORDER BY $1;

-- Đúng khi cột được chọn bằng cấu trúc SQL đáng tin cậy:
SELECT id, total_amount FROM app.orders ORDER BY created_at DESC;
```

`ORDER BY $1` trong PostgreSQL không “truy cập cột được đặt tên trong tham số”; biểu thức đó là một giá trị, nên không tạo thứ tự theo cột mà người dùng muốn. Trong khi đó, `ORDER BY 1` viết trực tiếp là cú pháp sắp theo biểu thức/cột đầu tiên của danh sách chọn; không được nhầm tham số `$1` với một ordinal SQL literal.

### Vì sao không dùng dấu nháy quanh placeholder?

```sql
-- Tên bảng bằng chính các ký tự "$1", không phải bind parameter:
SELECT * FROM "$1";

-- Chuỗi literal '$1', không phải placeholder của driver:
SELECT * FROM '$1';
```

Trong PostgreSQL, dấu nháy kép bao quanh **identifier**; dấu nháy đơn bao quanh **chuỗi literal**. Thêm dấu nháy vào placeholder không biến nó thành một tên bảng được truyền động. Dấu nháy chỉ có tác dụng theo cú pháp SQL cụ thể của từng dialect.

## 3. Dữ liệu bị biến thành cấu trúc truy vấn như thế nào?

Giả sử một API phân tích số liệu cho phép client chọn bảng cần đọc:

```text
GET /api/reports?table=orders
```

Code không an toàn:

```ts
const table = String(req.query.table);
const sql = "SELECT * FROM " + table + " WHERE tenant_id = $1";
const result = await db.query(sql, [principal.tenantId]);
```

Nếu người gọi đưa vào một **table expression** thay vì tên bảng, phần `FROM` sẽ bị biến đổi. Ví dụ tưởng tượng database có bảng `app.orders` chứa `tenant_id`, còn `app.internal_tokens` chứa dữ liệu riêng tư và role ứng dụng vẫn được cấp quyền đọc cả hai:

```text
table=app.orders CROSS JOIN app.internal_tokens
```

Câu SQL sẽ được ghép thành:

```sql
SELECT *
FROM app.orders CROSS JOIN app.internal_tokens
WHERE tenant_id = $1;
```

Điều kiện tenant vẫn tồn tại, nhưng các cột của `internal_tokens` có thể xuất hiện trong kết quả kết hợp; bộ lọc tenant trên `orders` không giới hạn bảng nhạy cảm đó. Đây là ví dụ minh họa cách **một chuỗi đầu vào được đặt tại vị trí identifier có thể biến thành cấu trúc `JOIN`**. Kết quả thực tế phụ thuộc schema, quyền DB và logic truy vấn.

Một payload chứa nhiều câu lệnh với dấu chấm phẩy chưa chắc thực thi được: driver, giao thức prepared statement và cấu hình multi-statement có thể từ chối. Không nên đánh giá an toàn chỉ bằng việc chuỗi `; DROP TABLE ...` thất bại, vì **thay đổi cùng một câu truy vấn** có thể đã đủ gây lộ dữ liệu.

```mermaid
flowchart TD
    A["Client gửi table key"] --> B["Handler nhận chuỗi chưa tin cậy"]
    B --> C{"Tên bảng được xây thế nào?"}
    C -->|"Nối raw string"| D["FROM có thể bị biến thành JOIN / mảnh SQL"]
    C -->|"Ánh xạ allowlist"| E["FROM là identifier cố định từ code"]
    E --> F["Bind tenantId và bộ lọc bằng parameters"]
    F --> G["DB role + kiểm tra tenant giới hạn dữ liệu"]
```

## 4. Phương án ưu tiên: đừng để client chọn tên bảng thật

Nếu ứng dụng chỉ cần “loại báo cáo”, “loại sự kiện” hoặc “bộ dữ liệu”, API nên nhận **business key**, không nhận trực tiếp SQL table name.

Ví dụ thay:

```text
GET /api/reports?table=app.orders
```

bằng:

```text
GET /api/reports?dataset=orders
```

Trong code, ánh xạ từ `dataset` được cho phép sang cấu trúc SQL do ứng dụng quyết định. Nếu có thể xây truy vấn bằng **một bảng thống nhất với cột `type`**, hoặc sử dụng view, stored query, function hay declarative partitioning của database, thường không cần tạo table identifier động.

| Nhu cầu | Thiết kế thường nên cân nhắc |
| --- | --- |
| Bảng khác nhau nhưng cấu trúc tương đồng | Một bảng có discriminator `dataset_type` hoặc một tập view cố định |
| Dữ liệu lớn chia theo thời gian | Partitioning do DB quản lý; truy vấn vẫn tham chiếu bảng cha cố định |
| Mỗi báo cáo có cách tính khác nhau | Các query template/function riêng theo report type |
| Người dùng chọn cột hiển thị | Mapping từ column key sang danh sách cột cố định |
| Dữ liệu chia tenant | Điều kiện tenant đã xác thực và cơ chế tenant isolation; không lấy raw table/schema name từ client |
| Bảng vật lý thật sự biến động do sản phẩm quản lý | Lấy metadata từ nguồn nội bộ đáng tin, xác thực quyền và quote identifier bằng API chuẩn |

Việc tránh SQL cấu trúc động giúp code dễ review, dễ ghi log, giảm phức tạp của phân quyền và giới hạn bề mặt injection. Khi phải dùng dynamic SQL, mục tiêu là bảo đảm **dữ liệu không tin cậy chỉ được dùng để chọn một cấu trúc đã biết**, không được tự định nghĩa cấu trúc đó.

## 5. Ví dụ an toàn trong TypeScript: enum → bảng cố định

Giả sử hệ thống có hai bảng `app.orders` và `app.invoices`, cùng có các cột `id`, `created_at` và `tenant_id`. API chấp nhận `dataset` là `orders` hoặc `invoices`; `limit` là số nguyên từ 1 đến 100. Tenant luôn đến từ phiên đã xác thực.

```ts
import { z } from "zod";
import type { Pool } from "pg";

const RequestSchema = z.object({
  dataset: z.enum(["orders", "invoices"]),
  limit: z.number().int().min(1).max(100),
}).strict();

// Chỉ chứa SQL do lập trình viên định nghĩa và review.
const TABLE_SQL = {
  orders: '"app"."orders"',
  invoices: '"app"."invoices"',
} as const;

type Principal = {
  userId: string;
  tenantId: string; // Lấy từ auth/session, không từ request.
  canReadReports: boolean;
};

export async function listReportRows(
  input: unknown,
  principal: Principal,
  db: Pool
) {
  const validated = RequestSchema.safeParse(input);
  if (!validated.success) throw new Error("INVALID_INPUT");
  if (!principal.canReadReports) throw new Error("FORBIDDEN");

  const { dataset, limit } = validated.data;
  const tableSql = TABLE_SQL[dataset];
  const sql =
    "SELECT id, created_at FROM " + tableSql +
    " WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT $2";

  return db.query(sql, [principal.tenantId, limit]);
}
```

Đoạn code dùng nối chuỗi ở **một vị trí đã kiểm soát**: `tableSql` chỉ có thể nhận một trong hai fragment SQL cố định nằm trong source code. Chuỗi `dataset` do client gửi **không bao giờ đi trực tiếp** vào SQL. Trong khi đó, `tenantId` và `limit` luôn đi qua bind parameters.

Lưu ý ví dụ cần schema DB thực sự có cột giống nhau và quyền đọc báo cáo đã được kiểm tra đầy đủ. Trong hệ nhiều tenant, `principal.tenantId` phải gắn với danh tính xác thực; kiểm soát quyền có thể phải chi tiết đến từng dataset, đơn hàng hoặc hóa đơn. Nếu `orders` và `invoices` có quyền khác nhau, `canReadReports` chung chưa đủ: cần chính sách riêng cho mỗi dataset và thao tác.

### Những yêu cầu phải bị từ chối

```json
{"dataset": "app.orders", "limit": 20}
```

```json
{"dataset": "orders CROSS JOIN app.internal_tokens", "limit": 20}
```

```json
{"dataset": "orders", "limit": "20"}
```

```json
{"dataset": "orders", "limit": 20, "tenantId": "another-tenant"}
```

Ba yêu cầu đầu có giá trị ngoài contract; yêu cầu cuối bị từ chối do `strict()` không cho trường `tenantId`. Dù framework chọn bỏ qua trường lạ ở nơi khác, **không dùng tenantId tự khai báo** vẫn phải là điều kiện của mọi truy vấn nghiệp vụ.

## 6. Kết hợp nhiều phần cấu trúc động

Trong ứng dụng thực tế, một query còn có thể thay đổi cột sắp xếp, hướng sắp xếp, số cột hoặc filter. Mỗi phần cấu trúc cần **một tập lựa chọn tin cậy riêng**.

```ts
const SortSchema = z.enum(["newest", "oldest", "totalHigh"]);

const SORT_SQL: Record<z.infer<typeof SortSchema>, string> = {
  newest: '"created_at" DESC',
  oldest: '"created_at" ASC',
  totalHigh: '"total_amount" DESC',
};

const sortKey = SortSchema.parse(untrustedSort);
const tableKey = z.enum(["orders", "invoices"]).parse(untrustedDataset);
const validatedLimit = z.number().int().min(1).max(100).parse(untrustedLimit);
const sortSql = SORT_SQL[sortKey];
const fromSql = TABLE_SQL[tableKey];

// Giả định cả hai dataset đều có cột được chọn trong SORT_SQL.
const sql =
  "SELECT id, total_amount FROM " + fromSql +
  " WHERE tenant_id = $1 ORDER BY " + sortSql + " LIMIT $2";
const result = await db.query(sql, [principal.tenantId, validatedLimit]);
```

Nếu một bảng không có `total_amount`, mapping phải phản ánh tổ hợp hợp lệ theo dataset, hoặc mỗi loại báo cáo cần query template riêng. Không cho một lựa chọn `sort` bất kỳ gây lỗi runtime hoặc truy vấn nhầm cột; validation nên mô tả được tập tổ hợp mà nghiệp vụ hỗ trợ.

Ở đây bạn thấy **cấu trúc SQL có thể được nối từ các fragment tin cậy**; vấn đề không nằm ở toán tử nối chuỗi, mà ở **nguồn gốc và khả năng kiểm soát của fragment**. Tuy nhiên không được “quên” bind phần giá trị bên cạnh các fragment đó.

## 7. Nếu bắt buộc dùng tên bảng động: quoting identifier khác bind value

Một hệ thống quản trị dữ liệu hoặc workflow tạo bảng theo cấu hình nội bộ có thể không liệt kê được mọi tên bảng trong source code. Khi đó cần phân biệt hai công việc:

1. **Chọn và cho phép tài nguyên:** bảng/schema nào có thể được truy cập theo chức năng, principal và tenant? Quyết định phải dựa vào metadata tin cậy, không chỉ tên do client cung cấp.
2. **Đưa tên đã được cho phép vào cú pháp SQL:** dùng cơ chế **quote identifier** của dialect hoặc thư viện truy vấn đáng tin để tránh tên chứa ký tự đặc biệt bị diễn giải thành SQL fragment.

**Identifier quoting không đồng nghĩa parameter binding.** Nó biến một chuỗi thành một identifier duy nhất trong cấu trúc SQL, trong khi bind parameter truyền một giá trị biểu thức. Quoting đúng cú pháp giúp giữ cấu trúc, nhưng **không chứng minh bảng được lựa chọn có quyền truy cập hợp lệ**.

Với PostgreSQL:

```sql
-- format('%I', ...) quote một identifier.
SELECT format('%I', 'orders');      -- orders
SELECT format('%I', 'Order Items'); -- "Order Items"

-- Schema và table là hai identifier riêng:
SELECT format('%I.%I', 'app', 'orders'); -- app.orders

-- Không dùng một %I cho chuỗi đã gồm schema.table:
SELECT format('%I', 'app.orders'); -- "app.orders" (MỘT identifier)
```

Đoạn trên cho thấy khi bảng nằm trong schema, cần **quote từng thành phần**. `"app.orders"` chỉ một object name có dấu chấm bên trong, khác với `"app"."orders"` là bảng `orders` trong schema `app`.

### Ví dụ PostgreSQL: dynamic SQL trong PL/pgSQL

Giả sử truy vấn số dòng của hai bảng đã được kiểm soát, hàm có thể ánh xạ key đầu vào sang tên bảng cố định rồi quote identifier bằng `format('%I')`. Giá trị `tenant` vẫn được bind bằng `USING`:

```sql
CREATE OR REPLACE FUNCTION app.count_rows_by_kind(
    p_kind text,
    p_tenant uuid
) RETURNS bigint
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = pg_catalog, app
AS $$
DECLARE
    v_table text;
    v_count bigint;
BEGIN
    CASE p_kind
        WHEN 'orders' THEN v_table := 'orders';
        WHEN 'invoices' THEN v_table := 'invoices';
        ELSE
            RAISE EXCEPTION 'Unsupported dataset'
                USING ERRCODE = '22023';
    END CASE;

    EXECUTE format(
        'SELECT count(*) FROM %I.%I WHERE tenant_id = $1',
        'app',
        v_table
    ) INTO v_count USING p_tenant;

    RETURN v_count;
END;
$$;
```

Trong đoạn này:

- `CASE` là allowlist về **bảng**; input `p_kind` không được ghép trực tiếp thành tên bảng.
- `%I` trong `format` quote **identifier** (schema và table); nó không phải placeholder của prepared statement.
- `$1` trong chuỗi lệnh `EXECUTE` nhận giá trị `p_tenant` qua `USING`; một giá trị UUID không thành SQL code.
- `SECURITY INVOKER` khiến hàm chạy theo quyền của người gọi. Nếu chuyển thành `SECURITY DEFINER` mà không có thiết kế quyền chặt, hàm có thể mở rộng quyền truy cập một cách nguy hiểm.
- `p_tenant` là tham số do caller truyền. Backend phải lấy tenant từ danh tính đã xác thực và kiểm tra quyền đối tượng; **hàm SQL không thể suy ra tenant được phép chỉ từ một UUID có đúng format**.

Đối với SQL Server, cơ chế quote identifier điển hình là `QUOTENAME`, còn `sp_executesql` hỗ trợ tham số hóa **giá trị** trong câu dynamic SQL. Với MySQL, dùng API identifier escaping hoặc query builder phù hợp dialect; dấu backtick là cú pháp quote identifier phổ biến. Những placeholder dành riêng cho identifier mà một số **thư viện client** cung cấp là cơ chế tạo/escape SQL ở client, không đồng nghĩa server có thể bind table name như một value. Không tự triển khai quote identifier bằng cách nối dấu nháy nếu thư viện/dialect đã có cách an toàn.

### Tại sao “quote được tên bảng” vẫn chưa đủ?

Ví dụ `format('%I.%I', 'app', untrustedTableName)` có thể ngăn ký tự trong tên bảng thoát ra ngoài identifier, nhưng nếu DB role có quyền đọc `app.internal_tokens` thì người gọi vẫn có thể **yêu cầu đúng tên bảng đó**. SQL injection theo nghĩa phá cú pháp có thể đã bị chặn, nhưng **lỗi phân quyền/truy cập dữ liệu** vẫn xảy ra.

Vì vậy, trước khi quote cần **allowlist hoặc cơ chế chọn bảng được phê duyệt và kiểm tra quyền nghiệp vụ**. Với nhiều tenant, không xây tên schema kiểu `tenant_` cộng `tenantId` từ body rồi chỉ quote: phải ánh xạ từ tenant đã xác thực đến schema được quản lý trong metadata đáng tin cậy, đồng thời giới hạn quyền DB tương ứng.

## 8. Đối tượng schema, search_path và đặc quyền database

### Schema qualification và object resolution

Khi dùng identifier động, nên **schema-qualify** tên bảng/view cần truy vấn, ví dụ `"app"."orders"`, để tránh trường hợp database tìm thấy object trùng tên ở một schema khác do `search_path` hoặc môi trường chạy hàm quyết định.

`search_path` là một phần bối cảnh PostgreSQL dùng khi SQL tham chiếu object chưa chỉ rõ schema. Nếu người có ít quyền tạo được object trong một schema nằm trước schema mong muốn và ứng dụng truy vấn tên không đủ điều kiện, object resolution có thể gây sai lệch. Bảo vệ gồm: kiểm soát schema writable, search path của role/hàm, sử dụng tên schema rõ ràng và tránh chạy dynamic SQL với quyền đặc biệt khi không cần.

### Quyền tối thiểu cho kết nối chạy truy vấn

Đừng chạy các endpoint nhập SQL cấu trúc động bằng tài khoản superuser hoặc chủ sở hữu toàn bộ schema. Theo nhiệm vụ, chỉ cấp `SELECT` trên bảng/cột cần đọc, `INSERT`/`UPDATE` đúng bảng/cột cần ghi; tách role runtime với migration và tài khoản quản trị. Kiểm tra cả quyền kế thừa và quyền thông qua function/view.

```sql
-- Minh họa một role báo cáo đọc dữ liệu trong PostgreSQL.
-- Giả định appdb, app.orders, app.invoices và role đã tồn tại.
GRANT CONNECT ON DATABASE appdb TO report_reader;
GRANT USAGE ON SCHEMA app TO report_reader;
GRANT SELECT (id, created_at, tenant_id)
    ON app.orders TO report_reader;
GRANT SELECT (id, created_at, tenant_id)
    ON app.invoices TO report_reader;
```

Các lệnh `GRANT` trên chỉ biểu thị quyền cần thiết; chúng không tự thu hồi quyền rộng vốn có từ role khác, quyền `PUBLIC` hoặc cấu hình trước đó. Khi audit cần xem **effective privileges**, không chỉ nội dung của một migration.

### Phân quyền tenant phải tồn tại độc lập

Không thể chỉ dựa vào DB table grant để khẳng định người dùng chỉ thấy dữ liệu của mình: một role có `SELECT` trên bảng chung vẫn có thể đọc các hàng thuộc tenant khác nếu không có bảo vệ theo hàng. Có thể dùng điều kiện `tenant_id = $1` lấy từ auth context, Row-Level Security (RLS) được cấu hình đúng, hoặc cơ chế phân tách dữ liệu tương đương.

RLS hỗ trợ phòng vệ nhiều lớp nhưng có những ngoại lệ về quyền, chẳng hạn role có `BYPASSRLS`, superuser hoặc quyền chủ sở hữu bảng theo cấu hình. Nếu policy dựa vào session variable mà role bị SQL injection có thể tự thay đổi, khả năng chống lại SQL tùy ý bị suy yếu. Phải hiểu rõ mô hình tin cậy và không dùng RLS như một lý do bỏ parameterization.

## 9. Sai lầm thường gặp khi xử lý tên bảng

| Sai lầm | Tại sao không đủ an toàn? | Thay thế |
| --- | --- | --- |
| `FROM $1` với `$1 = 'orders'` | Placeholder không mang nghĩa identifier trong `FROM` | Chọn một table fragment tin cậy |
| `FROM 'orders'` hoặc `FROM "$1"` | Literal/quoted identifier không có nghĩa bind table động | Phân biệt rõ literal, identifier và parameter |
| Nối thẳng `req.query.table` vào `FROM` | Có thể thay đổi cấu trúc SQL | Schema validation và mapping allowlist |
| Regex chỉ cho `[A-Za-z0-9_]` | Hạn chế ký tự nhưng vẫn có thể chọn bảng hợp lệ **không được phép** | Cho phép theo business key và quyền tài nguyên |
| Dùng `quote_ident(tableInput)` mà không authorize | Giữ cấu trúc nhưng cho client yêu cầu bảng nhạy cảm | Kiểm tra quyền trước khi quote |
| Dùng một `%I` cho `schema.table` | Quote thành **một** identifier chứa dấu chấm | Quote từng thành phần `%I.%I` |
| Chỉ bind `WHERE`, để `FROM` và `ORDER BY` tự do | Một phần truy vấn vẫn do client điều khiển | Cho mọi thành phần cấu trúc vào allowlist |
| Chặn một vài từ khóa `DROP`, `UNION`, `JOIN` | Dễ bị bỏ sót biến thể; không bảo đảm parse đúng | Positive validation thay vì blacklist |
| Cho client tự khai báo `tenantId` hoặc schema | Identifier hợp lệ vẫn có thể tham chiếu tài nguyên tenant khác | Tenant từ auth và kiểm tra quyền nghiệp vụ |
| Dùng DB superuser “cho tiện” | Injection có phạm vi tác động quá rộng | Role runtime quyền tối thiểu |

Đặc biệt lưu ý **escaping cho SQL string literal và escaping cho identifier không giống nhau**. Dùng hàm quote chuỗi để tạo tên bảng hoặc ngược lại là lỗi ngữ cảnh. Tương tự, HTML escaping, URL encoding hay “lọc ký tự nguy hiểm” không tự biến raw SQL thành an toàn.

### Kiểu dữ liệu cũng là một phần contract

Một API nhận `dataset` phải xác định key được phép bằng enum và giới hạn kích thước đầu vào. Nếu client gửi object JSON như `{"$ne":null}` thay cho string, ứng dụng phải reject theo schema, không ép object thành string rồi đưa vào query.

Trong hệ thống có nhiều đầu vào (HTTP, message queue, webhook, dữ liệu DB được đọc lại), mọi đường dẫn sử dụng dynamic SQL đều phải qua cùng mapping/authorization, vì dữ liệu “đã qua DB” hoặc “do producer nội bộ gửi” vẫn có thể mang input không tin cậy từ một tầng trước.

## 10. Kiểm thử bảo vệ table name động

Kiểm thử không nên chỉ kiểm tra “câu lệnh không ném lỗi”. Cần xác minh **SQL được sinh từ fragment đáng tin cậy, các parameter vẫn được bind, quyền tenant không bị bỏ qua và kết quả không đọc bảng ngoài phạm vi**.

| Đầu vào hoặc tình huống | Kết quả mong đợi |
| --- | --- |
| `dataset = "orders"` | Chọn đúng bảng `app.orders`; parameter chứa tenant/limit |
| `dataset = "invoices"` | Chọn đúng bảng `app.invoices`; chính sách quyền riêng được áp dụng |
| `dataset = "app.orders"` | Reject vì ngoài enum API |
| `dataset = "orders CROSS JOIN app.internal_tokens"` | Reject; fragment raw không vào `FROM` |
| `dataset = "orders; DROP TABLE app.orders"` | Reject trước khi tạo SQL; không dựa vào driver chặn multi-statement |
| `dataset = "orders --"` | Reject; không cho ký tự comment thay đổi query |
| `dataset = "orders"` kèm `tenantId` của tenant khác | Không nhận quyền từ body; truy vấn dùng principal đã xác thực |
| `dataset = {"$ne": null}` | Reject kiểu dữ liệu không phải string enum |
| `limit = "100"` hoặc `limit = 1000000` | Reject nếu contract yêu cầu number 1–100 |
| `sort = "totalHigh"` ở dataset thiếu cột tổng tiền | Reject tổ hợp hoặc dùng query template riêng đã hợp lệ |
| Runtime role cố đọc bảng không nằm trong allowlist | Bị DB từ chối bởi quyền tối thiểu |
| Worker nhận message chứa table name thay vì business key | Không thực thi raw SQL; chỉ xử lý contract được phép |

### Kiểm thử tích hợp cho query builder

Ví dụ với hàm `listReportRows`, một integration test có thể chạy trên DB thử nghiệm với một tenant hợp lệ và một tenant khác, dùng chính role runtime. Test phải kiểm tra:

1. Cả hai key được phép thực hiện truy vấn trên bảng chính xác.
2. Bất kỳ key ngoài enum đều **không gọi `db.query`**; không chỉ nhận response `400` sau khi đã chạy SQL.
3. Thay đổi `tenantId` trong payload không làm đổi tenant của truy vấn; có thể bị từ chối từ schema.
4. Role runtime không thể đọc bảng bí mật hoặc sửa schema ngay cả khi một lỗi truy vấn xuất hiện.
5. Query được thực thi với parameter values tách biệt; không có request input nào được nối trực tiếp vào identifier hoặc keyword.
6. Khi áp dụng pagination, limit và sort được giới hạn để tránh truy vấn quá nặng hoặc trả dữ liệu không kiểm soát.
7. Các lỗi SQL và quyền từ DB không bị trả nguyên stack trace, SQL text hay dữ liệu nhạy cảm cho client.

Kiểm thử với container/DB giả lập có giá trị, nhưng nếu muốn chứng minh quyền DB, nên kiểm tra bằng **role với effective permissions tương đương production**. Mock `db.query` chỉ xác nhận SQL được tạo từ code, không chứng minh rằng role không có quyền đọc bảng khác.

## 11. Cách đưa vào code review và vận hành

Khi review PR có SQL động, hãy lần theo dữ liệu tới mọi vị trí cấu trúc:

1. **Nguồn:** table/schema/column/sort key có đến từ body, query, header, queue, file hay dữ liệu do người dùng lưu từ trước không?
2. **Contract:** input phải là key thuộc enum nào? Có từ chối key lạ, object thay string và tổ hợp không hợp lệ không?
3. **Mapping:** ứng dụng chọn SQL fragment do developer định nghĩa hay nhận raw SQL fragment từ bên ngoài?
4. **Identifier:** trường hợp tên động từ metadata đáng tin có quote identifier bằng API đúng dialect và quote riêng schema/table không?
5. **Parameter:** mọi **giá trị dữ liệu** còn được bind parameter hay đã bị nối vào SQL vì lệnh cần cấu trúc động?
6. **Authorization:** người dùng có được chọn dataset ấy, hành động ấy, tenant ấy không? Quyền có được kiểm tra trên object thật không?
7. **Database role:** kết nối có quyền tối thiểu và không dùng role quản trị không? RLS hoặc tenant isolation có hoạt động đúng không?
8. **Path phụ:** có function/view, ORM raw query, stored procedure, job nền hay nhánh tương tự nào bypass mapping không?
9. **Giới hạn:** có giới hạn số dòng, thời gian query, số lần gọi và thông tin trả về không?
10. **Kiểm thử:** đã thử input có SQL syntax, bảng không được phép, cross-tenant và role có quyền thực tế chưa?

Về giám sát, có thể ghi lại `dataset key` đã chuẩn hóa, loại truy vấn, mã lỗi, số bản ghi và định danh request đã lọc. Tránh log raw SQL kèm giá trị nhạy cảm hoặc toàn bộ payload. Quan sát số yêu cầu bị từ chối vì dataset lạ và các lần DB báo thiếu quyền có thể giúp phát hiện lỗi cấu hình hay nỗ lực khai thác. Những hành động đổi mapping sang bảng mới cần qua code review, migration và thử quyền tương ứng.

## 12. Bài tập suy luận và câu hỏi tự kiểm tra

**Tình huống A:** Một endpoint truyền `tableName = "customers"` vào `SELECT * FROM $1` rồi đặt tham số với thư viện PostgreSQL. Điều gì xảy ra?

**Gợi ý:** `$1` chỉ dùng cho giá trị, không thể làm identifier sau `FROM`. Cần thay thiết kế bằng business key và mapping tới bảng xác định.

**Tình huống B:** Một lập trình viên dùng `format('%I', request.table)` trước khi ghép vào `FROM`. Họ đã chống được mọi vấn đề chưa?

**Gợi ý:** Quoting có thể giữ đầu vào thành một identifier, nhưng vẫn phải quyết định có **được phép đọc bảng đó** không. Nếu đầu vào có chuỗi `app.customers`, một `%I` sẽ quote thành một identifier duy nhất chứa dấu chấm; với schema và table cần `%I.%I` và metadata rõ ràng.

**Tình huống C:** API dùng mapping `orders` và `invoices`, nhưng vẫn nối `req.query.sort` trực tiếp sau `ORDER BY`. Vì sao chưa an toàn?

**Gợi ý:** `FROM` đã an toàn, nhưng cấu trúc query còn đường nhập khác. Mọi identifier/keyword được chọn động phải có allowlist riêng; giá trị filter cần bind.

**Tình huống D:** Endpoint đã sử dụng SQL an toàn, nhưng `tenantId` trong body được dùng cho `WHERE tenant_id = $1`. Có rủi ro nào?

**Gợi ý:** Parameterization chống việc đổi cú pháp SQL; nó **không chứng minh quyền của người dùng đối với tenant**. Tenant phải lấy từ auth context hoặc được kiểm tra quyền qua dữ liệu có thẩm quyền.

**Ghi nhớ:** *Table name không bind như value*. Placeholder an toàn dùng cho giá trị trong biểu thức, còn tên bảng/cột và SQL keyword là cấu trúc phải được quyết định bởi ứng dụng. Ưu tiên query cố định; khi cần cấu trúc động, chọn từ allowlist và quote identifier đúng ngữ cảnh, tiếp tục bind mọi giá trị, kiểm tra quyền tài nguyên và giới hạn DB role. Đó là cách giữ dữ liệu không tin cậy khỏi trở thành cú pháp SQL.
