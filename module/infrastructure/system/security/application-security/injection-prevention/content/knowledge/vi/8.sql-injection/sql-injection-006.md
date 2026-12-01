# Dynamic value parameterization: tham số hóa giá trị động trong SQL

> **Chương:** SQL injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** Dynamic value parameterization – xây dựng câu SQL có giá trị thay đổi theo request mà vẫn tách biệt cú pháp truy vấn khỏi dữ liệu không tin cậy.

## Mục tiêu học tập

Sau khi hoàn thành bài này, người học có thể:

1. Giải thích **parameterized query**, **bind parameter** và **prepared statement** giúp ngăn SQL injection ở vị trí giá trị như thế nào.
2. Chỉ ra khác biệt giữa **giá trị động** và **cấu trúc SQL động** (tên bảng/cột, toán tử, hướng sắp xếp).
3. Xây dựng điều kiện `WHERE` tùy chọn, danh sách `IN`, phân trang và tìm kiếm `LIKE` bằng tham số mà không ghép trực tiếp input thành SQL.
4. Kết hợp tham số hóa với kiểm tra kiểu, giới hạn nghiệp vụ và phân quyền trên từng tài nguyên.
5. Nhận diện các sai lầm với ORM, stored procedure, giá trị `NULL`, escape chuỗi, danh sách rỗng và vị trí không hỗ trợ placeholder.
6. Viết ca kiểm thử xác nhận input chỉ được xử lý như dữ liệu trong mọi nhánh truy vấn.

## 1. Tại sao truy vấn SQL lại cần giá trị động?

Một ứng dụng thường phải thay đổi **giá trị trong điều kiện SQL** theo thao tác của người dùng:

- Đăng nhập hoặc tra cứu tài khoản theo `email`.
- Tìm đơn hàng theo `orderId` và tài khoản đang đăng nhập.
- Lọc sản phẩm theo `status`, `category` hoặc khoảng giá.
- Tìm tên gần đúng bằng `LIKE`/`ILIKE`.
- Lấy nhiều bản ghi theo một danh sách ID do client chọn.
- Giới hạn số dòng và vị trí bắt đầu của kết quả phân trang.

Ví dụ câu truy vấn có cấu trúc cố định nhưng giá trị thay đổi:

```sql
SELECT id, email
FROM users
WHERE email = $1;
```

Dù giá trị email có thể là `mai@example.test`, `o'neil@example.test` hay bất kỳ chuỗi hợp lệ nào, **cấu trúc SQL do ứng dụng định nghĩa phải giữ nguyên**.

**Dynamic value parameterization** là kỹ thuật đặt **placeholder** tại vị trí SQL dành cho một giá trị rồi cung cấp giá trị đó qua API bind parameter của driver/database. Đây là biện pháp phòng thủ chính cho các ngữ cảnh giá trị SQL, vì giá trị không được diễn giải như token SQL trong câu lệnh.

### Ranh giới dữ liệu và cú pháp

```mermaid
flowchart LR
    U["Input không tin cậy<br/>email, giá, ID..."] --> V["Validation theo hợp đồng"]
    C["Cấu trúc SQL do ứng dụng tạo<br/>WHERE email = $1"] --> Q["Database driver"]
    V -->|Giá trị bind| Q
    Q --> D["Database phân biệt<br/>SQL structure và parameter value"]
    D --> R["Kết quả được phân quyền"]
```

Parameterization **không biến dữ liệu thành đáng tin tuyệt đối**. Nó ngăn cách cú pháp SQL với giá trị đã được truyền đúng API; các rủi ro khác như truy cập nhầm tenant, giá trị vượt giới hạn, toán tử cho phép sai hoặc dữ liệu xuất ra HTML vẫn cần biện pháp riêng.

## 2. SQL injection xuất hiện khi nối dữ liệu thành câu lệnh

### 2.1. Cách viết không an toàn

Ví dụ Node.js với PostgreSQL:

```js
// KHÔNG AN TOÀN: userEmail đến từ req.body.
const userEmail = req.body.email;

const sql =
  "SELECT id, email FROM users WHERE email = '" + userEmail + "'";

const result = await db.query(sql);
```

Ứng dụng đã trộn **dữ liệu email** vào **chuỗi cú pháp SQL**. Nếu người gửi đưa dấu nháy hoặc chuỗi mang cú pháp SQL, họ có thể làm thay đổi cách database parse câu truy vấn. Kẻ tấn công không cần biết tên biến trong source: một request trực tiếp vẫn đủ để đưa dữ liệu vào vị trí sai.

**Giới hạn độ dài, thay đổi cách encode hoặc xóa một số từ khóa không sửa nguyên nhân này.** Ngay cả các chuỗi hợp lệ như tên `O'Neil` cũng có dấu nháy; hệ thống phải xử lý chúng như dữ liệu.

### 2.2. Tham số hóa đúng

```js
const userEmail = validatedBody.email;

const result = await db.query(
  "SELECT id, email FROM users WHERE email = $1",
  [userEmail]
);
```

Ở PostgreSQL với thư viện `pg`, `$1` là placeholder cho giá trị thứ nhất; mảng `[userEmail]` là danh sách tham số. Driver gửi cấu trúc câu truy vấn và các giá trị qua cơ chế bind tương ứng. Giá trị không tự trở thành một phần cú pháp truy vấn.

Ví dụ cùng câu SQL, hai giá trị:

| Giá trị tham số `$1` | Cấu trúc SQL được thực thi |
|---|---|
| `mai@example.test` | `WHERE email = $1` |
| `o'neil@example.test` | `WHERE email = $1` |
| Một chuỗi chứa ký tự giống cú pháp SQL | `WHERE email = $1` |

Đây là **bất biến bảo mật** cần giữ: thay đổi giá trị tham số không thay đổi cấu trúc SQL mà ứng dụng đã lựa chọn.

### 2.3. Placeholder là dữ liệu, không phải đoạn mã

Không nên làm kiểu:

```js
// Sai: ghép input thành SQL trước, rồi đưa nguyên câu SQL vào query().
const sql = "SELECT id FROM users WHERE email = '" + email + "'";
await db.query(sql);
```

Việc dùng một hàm tên `query()` không tự tạo parameterization; điều quyết định là **giá trị được truyền riêng qua API tham số**. Tương tự, truyền một chuỗi tự escape vào driver không tương đương với bind parameter.

Các driver khác nhau dùng placeholder khác nhau, chẳng hạn `?`, `:email` hoặc `$1`; không nên chép cú pháp PostgreSQL sang database khác mà không kiểm tra API của driver.

## 3. Phân biệt giá trị động và cấu trúc SQL động

Cần xác định input đang được dùng ở **vị trí giá trị** hay **vị trí cú pháp/định danh SQL**.

| Thành phần muốn thay đổi | Có thường bind bằng placeholder giá trị không? | Thiết kế phù hợp |
|---|---|---|
| `WHERE email = ...` | Có | `WHERE email = $1` và bind email. |
| `WHERE amount >= ...` | Có | `WHERE amount >= $1` và bind số. |
| `INSERT (..., name) VALUES (...)` | Có | Bind từng giá trị trong `VALUES`. |
| `UPDATE ... SET status = ...` | Có | Bind status nếu người gọi được phép thay đổi. |
| `LIMIT ...` / `OFFSET ...` | Nhiều driver có hỗ trợ, phụ thuộc dialect | Validate số nguyên/giới hạn rồi bind theo API hỗ trợ. |
| `ORDER BY tên_cột` | Không phải placeholder giá trị thông thường | Ánh xạ enum client sang tên cột cố định trong code. |
| `ASC` / `DESC` | Không | Cho phép một tập lựa chọn cố định, chọn biểu thức SQL do code định nghĩa. |
| Tên bảng, tên schema | Không | Chọn bằng mapping/allowlist do server quản lý; tốt nhất tránh tùy ý từ client. |
| Toán tử như `=`, `>=`, `LIKE` | Không | Chọn giữa các biểu thức/truy vấn cố định sau validation. |
| Một đoạn `WHERE` bất kỳ | Không | Dựng từ các mảnh SQL cố định, bind các giá trị của chúng. |

Ví dụ sai:

```js
// Không hợp lệ về ý nghĩa: placeholder được dùng để thay tên cột.
await db.query("SELECT id FROM users ORDER BY $1", [requestedColumn]);
```

Trong nhiều database, `$1` được hiểu là **biểu thức giá trị**, không phải identifier thay thế tên cột. Tùy database, câu query có thể chạy nhưng chỉ sắp theo một giá trị hằng, hoặc bị từ chối; tuyệt đối không coi đó là cách chọn column an toàn.

Giải pháp:

```ts
const ORDER = {
  newest: "created_at DESC",
  oldest: "created_at ASC",
  name: "display_name ASC",
} as const;

type SortOption = keyof typeof ORDER;

function chooseSort(value: unknown): SortOption {
  if (value === "newest" || value === "oldest" || value === "name") {
    return value;
  }
  throw new Error("Unsupported sort");
}

const orderClause = ORDER[chooseSort(requestedSort)];
const sql =
  "SELECT id, display_name FROM users " +
  "WHERE tenant_id = $1 ORDER BY " + orderClause;
const result = await db.query(sql, [verifiedTenantId]);
```

`ORDER` chỉ chứa **chuỗi SQL cố định của ứng dụng**. Input chọn một key trong allowlist, không trực tiếp trở thành cú pháp SQL.

## 4. Tham số hóa khi số lượng điều kiện WHERE thay đổi

Một API tìm sản phẩm có thể nhận nhiều filter tùy chọn. **Giá trị thay đổi** theo request và **số lượng điều kiện** cũng thay đổi, nhưng mỗi mảnh cú pháp vẫn có thể được server định nghĩa trước.

### 4.1. Mẫu code an toàn với PostgreSQL và TypeScript

Giả sử endpoint chỉ chấp nhận JSON body. `tenantId` được lấy từ danh tính đã xác thực; client có thể gửi `q`, `status`, `minPriceCents`, `maxPriceCents`, `limit` và `sort`.

```ts
import { z } from "zod";
import type { Pool } from "pg";

const searchSchema = z.object({
  q: z.string().trim().min(1).max(100).optional(),
  status: z.enum(["active", "archived"]).optional(),
  minPriceCents: z.number().int().min(0).max(1_000_000_000).optional(),
  maxPriceCents: z.number().int().min(0).max(1_000_000_000).optional(),
  sort: z.enum(["newest", "price_asc"]).default("newest"),
  limit: z.number().int().min(1).max(100).default(20),
}).strict().refine(
  (input) =>
    input.minPriceCents === undefined ||
    input.maxPriceCents === undefined ||
    input.minPriceCents <= input.maxPriceCents,
  { path: ["maxPriceCents"], message: "Invalid price range" }
);

type VerifiedContext = {
  tenantId: string;
  canViewArchived: boolean;
};

// Nếu muốn tìm dấu %, _, ! theo nghĩa ký tự thông thường,
// escape wildcard cho LIKE bằng ký tự escape là !.
function escapeLikeText(value: string): string {
  return value.replace(/[!%_]/g, (char) => "!" + char);
}

async function searchProducts(
  db: Pool,
  rawBody: unknown,
  auth: VerifiedContext
) {
  const input = searchSchema.parse(rawBody);

  if (input.status === "archived" && !auth.canViewArchived) {
    throw new Error("Forbidden");
  }

  const conditions: string[] = ["tenant_id = $1"];
  const values: unknown[] = [auth.tenantId];

  if (input.status !== undefined) {
    values.push(input.status);
    conditions.push("status = $" + values.length);
  } else if (!auth.canViewArchived) {
    // Điều kiện cố định do server áp dụng cho người dùng không có quyền.
    conditions.push("status = 'active'");
  }

  if (input.minPriceCents !== undefined) {
    values.push(input.minPriceCents);
    conditions.push("price_cents >= $" + values.length);
  }

  if (input.maxPriceCents !== undefined) {
    values.push(input.maxPriceCents);
    conditions.push("price_cents <= $" + values.length);
  }

  if (input.q !== undefined) {
    values.push("%" + escapeLikeText(input.q) + "%");
    conditions.push("name ILIKE $" + values.length + " ESCAPE '!'");
  }

  // Chỉ chọn các biểu thức SQL cố định; không nối raw sort từ client.
  const orderBy = input.sort === "price_asc"
    ? "price_cents ASC, id ASC"
    : "created_at DESC, id DESC";

  values.push(input.limit);
  const sql = [
    "SELECT id, name, status, price_cents, created_at",
    "FROM products",
    "WHERE " + conditions.join(" AND "),
    "ORDER BY " + orderBy,
    "LIMIT $" + values.length,
  ].join("\n");

  return db.query(sql, values);
}
```

**Các điểm cần đánh giá:**

1. `searchSchema` kiểm tra runtime các field, kiểu, khoảng giá và giới hạn. Trong API nhận query string hoặc form-urlencoded, cần có quy tắc parse/chuyển đổi kiểu riêng trước khi đưa vào schema này.
2. `auth.tenantId` đến từ cơ chế xác thực **đã được server xác minh**. Nếu người dùng có nhiều tenant, phải xác minh quyền đối với tenant được chọn.
3. `conditions` chỉ được thêm từ **mảnh SQL cố định**; mỗi giá trị được `push` vào `values`, và placeholder được tạo từ vị trí tương ứng. Không có field nào cho phép client tự gửi đoạn SQL.
4. `status` và `sort` là enum; quyền xem trạng thái `archived` được kiểm tra độc lập. Giá trị đúng schema không tự chứng minh người dùng có quyền.
5. `q` đi qua `escapeLikeText` để dấu `%`/`_` được hiểu như ký tự thông thường. Đây là xử lý **ý nghĩa mẫu LIKE**, khác với cơ chế chống SQL injection do bind parameter đảm nhiệm.
6. `limit` được giới hạn rồi bind; có một số lượng tối đa kết quả giúp giảm rủi ro sử dụng tài nguyên quá mức.
7. Thứ tự sắp xếp có tiêu chí phụ `id` để ổn định khi giá trị chính trùng nhau; với dữ liệu thay đổi liên tục hoặc phân trang sâu, ứng dụng có thể cần keyset pagination thay `OFFSET`.

Đây là đoạn code minh họa, chưa chứa route/middleware HTTP, schema database, error handler hoặc transaction. Khi triển khai cần bảo đảm `auth` chỉ được tạo sau kiểm tra session/token và các quyền liên quan.

### 4.2. Vì sao điều kiện được ghép chuỗi ở đây vẫn an toàn?

Nối string không phải lúc nào cũng tạo injection. Điểm quyết định là **string nào có thể điều khiển cú pháp**.

Trong ví dụ, `"status = $" + values.length`, `"price_cents >= $" + values.length` và `"WHERE " + conditions.join(" AND ")` đều ghép từ các phần do chương trình kiểm soát. Dữ liệu người dùng không được đưa vào chuỗi SQL; nó chỉ đi vào `values`.

Ngược lại, đoạn sau làm mất tính an toàn:

```ts
// KHÔNG AN TOÀN: người dùng được chọn một đoạn WHERE tùy ý.
const conditions = ["tenant_id = $1", req.body.rawWhere];
const sql = "SELECT * FROM products WHERE " + conditions.join(" AND ");
await db.query(sql, [auth.tenantId]);
```

Không có placeholder nào bảo vệ cú pháp của `rawWhere` vì nó đã là một phần của câu SQL.

## 5. Danh sách giá trị động: IN, ANY và số lượng phần tử biến đổi

Một endpoint có thể tìm nhiều đơn hàng theo danh sách ID. Số lượng ID không cố định, nhưng mỗi ID vẫn phải được coi là giá trị.

### 5.1. PostgreSQL: bind cả mảng bằng ANY

Với cột `id` kiểu UUID:

```ts
import { z } from "zod";

const idListSchema = z.array(z.string().uuid()).max(100);

async function getOrdersByIds(
  db: Pool,
  rawIds: unknown,
  auth: { tenantId: string }
) {
  const ids = idListSchema.parse(rawIds);

  if (ids.length === 0) {
    return []; // Quy tắc nghiệp vụ: danh sách rỗng trả kết quả rỗng.
  }

  const result = await db.query(
    "SELECT id, total_cents FROM orders " +
      "WHERE tenant_id = $1 AND id = ANY($2::uuid[])",
    [auth.tenantId, ids]
  );
  return result.rows;
}
```

Ở đây:

- `$2::uuid[]` ép tham số thứ hai thành mảng UUID của PostgreSQL, giúp database có kiểu rõ ràng.
- Danh sách ID và độ dài của nó không tham gia viết cú pháp SQL.
- `tenant_id = $1` vẫn bắt buộc để giới hạn dữ liệu theo phạm vi đã xác minh.
- Giới hạn 100 phần tử giúp tránh request quá lớn. Nếu cần hàng nghìn ID, đánh giá batch, bảng tạm hoặc chiến lược truy vấn phù hợp.

### 5.2. Các database dùng IN và dấu hỏi chấm

Ở một số driver SQL dùng dấu `?` làm placeholder, có thể dựng đúng số lượng placeholder từ **số phần tử**, sau khi kiểm tra giới hạn:

```js
const ids = validateIdList(rawIds);
if (ids.length === 0) return [];

const marks = ids.map(() => "?").join(", ");
const sql = "SELECT id FROM orders WHERE id IN (" + marks + ")";

const rows = await connection.execute(sql, ids);
```

Điểm an toàn là `marks` **chỉ chứa ký tự `?` do ứng dụng tạo**. ID thực tế nằm riêng trong mảng tham số `ids`. Cần kiểm tra ngữ pháp driver và đảm bảo danh sách rỗng được xử lý có chủ đích; `IN ()` không có hành vi nhất quán giữa các SQL dialect.

**Không** dùng:

```js
// KHÔNG AN TOÀN: biến danh sách thành đoạn SQL tự viết.
const sql = "SELECT id FROM orders WHERE id IN (" + ids.join(",") + ")";
```

Bên cạnh nguy cơ injection, chuỗi tự ghép còn dễ sai quote và kiểu dữ liệu.

## 6. Tìm kiếm LIKE/ILIKE: bind giá trị vẫn cần kiểm soát wildcard

Với SQL `LIKE`, hai ký tự `%` và `_` có ý nghĩa đặc biệt: `%` khớp chuỗi bất kỳ, `_` khớp một ký tự.

Ví dụ:

```sql
SELECT id FROM products WHERE name ILIKE $1;
```

Nếu bind tham số `%phone%`, ứng dụng đang **chủ đích sử dụng pattern**, không phải chuỗi `phone` chính xác. Parameterization vẫn ngăn việc giá trị này thay đổi cú pháp SQL, nhưng không giải quyết **ngữ nghĩa wildcard**.

Cần chọn rõ chức năng:

- **Tìm theo pattern có hỗ trợ wildcard:** cho phép ký tự wildcard theo quy tắc của sản phẩm, bind toàn bộ pattern và giới hạn độ dài/tần suất truy vấn.
- **Tìm chuỗi literal bên trong tên:** escape ký tự wildcard theo quy ước của SQL dialect, rồi thêm ký tự `%` do server tạo để biểu diễn “contains”.
- **Tìm chính xác:** dùng `= $1` hoặc toán tử so khớp phù hợp, không tự dùng `LIKE`.

Ví dụ PostgreSQL tìm chuỗi literal:

```ts
function literalLikePattern(text: string): string {
  const escaped = text.replace(/[!%_]/g, (char) => "!" + char);
  return "%" + escaped + "%";
}

const result = await db.query(
  "SELECT id FROM products WHERE name ILIKE $1 ESCAPE '!'",
  [literalLikePattern(validatedQuery)]
);
```

Ký tự `!` được chọn làm escape của `LIKE`. Đây là **escape theo ngữ nghĩa pattern**, khác với việc escape dấu nháy để chống SQL injection. Bind parameter mới là cơ chế giữ giá trị khỏi trở thành cú pháp SQL.

Đồng thời, tìm kiếm `%...%` có thể tốn tài nguyên trên bảng lớn. Các giới hạn độ dài, rate limit, index hoặc full-text search nên được xem xét theo tải thực tế.

## 7. NULL và ba giá trị logic trong SQL

SQL dùng `NULL` để biểu diễn giá trị chưa biết/không có giá trị theo mô hình dữ liệu. So sánh `column = NULL` không hoạt động như so sánh với một giá trị thông thường.

Ví dụ sai về logic:

```sql
-- Không tìm bản ghi có deleted_at là NULL.
SELECT id FROM users WHERE deleted_at = $1;
```

Nếu `$1` là `null`, điều kiện bằng nhau cho kết quả `UNKNOWN`, không phải `TRUE`. Khi muốn lọc đúng các bản ghi chưa xóa, dùng cấu trúc SQL cố định:

```sql
SELECT id
FROM users
WHERE deleted_at IS NULL
  AND tenant_id = $1;
```

Khi endpoint có filter tùy chọn, đừng biến `undefined`, `null` và chuỗi rỗng thành cùng một ý nghĩa một cách ngẫu nhiên. Hãy định nghĩa:

- Field **không có**: bỏ điều kiện lọc hay dùng mặc định nào?
- Field **null**: có được phép yêu cầu `IS NULL` không?
- Field **chuỗi rỗng**: là giá trị hợp lệ hay lỗi validation?

Nếu lựa chọn “chỉ tìm giá trị NULL” được phép, ứng dụng có thể thêm đoạn `"field IS NULL"` **cố định** từ một enum hoặc quy tắc nghiệp vụ; không cho client tự gửi cú pháp `IS NULL`.

## 8. Kiểu dữ liệu, giới hạn và phân quyền vẫn cần thiết

Tham số hóa ngăn injection ở vị trí giá trị, nhưng nó không xác định input nào hợp lệ hoặc được phép.

### 8.1. Kiểu dữ liệu và tài nguyên

```sql
SELECT id, price_cents
FROM products
WHERE price_cents >= $1
LIMIT $2;
```

Giá trị bind phải được kiểm tra là số phù hợp, có giới hạn và thống nhất với kiểu cột. Một `limit` quá lớn có thể làm truy vấn tốn tài nguyên dù hoàn toàn không có SQL injection.

Đối với tiền tệ, nên dùng đơn vị nguyên nhỏ nhất hoặc kiểu số thập phân chính xác theo yêu cầu nghiệp vụ. Với ID số nguyên lớn hoặc decimal, tránh vô tình mất độ chính xác vì ép sang floating point ở client/runtime trước khi bind.

### 8.2. Quyền trên tài nguyên

Truy vấn sau đã parameterize nhưng có thể vẫn sai về bảo mật:

```ts
await db.query(
  "SELECT id, total_cents FROM orders WHERE id = $1",
  [req.body.orderId]
);
```

Nếu API trả đơn hàng cho bất kỳ ai biết ID, lỗ hổng **truy cập đối tượng trái quyền** vẫn tồn tại. Thiết kế phù hợp có thể yêu cầu tenant hoặc quyền sở hữu trong điều kiện:

```ts
await db.query(
  "SELECT id, total_cents FROM orders " +
    "WHERE id = $1 AND tenant_id = $2",
  [validatedOrderId, auth.tenantId]
);
```

`auth.tenantId` phải được xác minh từ session/token và quyền của người gọi; không lấy trực tiếp `tenantId` từ body. Với quyền phức tạp, thêm logic authorization hoặc row-level security tương ứng.

### 8.3. Ảnh hưởng của dữ liệu đến cách query chạy

Bộ lọc giá quá rộng, wildcard search không giới hạn, danh sách hàng nghìn ID hay truy vấn phân trang sâu có thể tạo gánh nặng. Parameterized query không thay cho index, timeout, rate limit và chính sách giới hạn tài nguyên.

## 9. ORM, query builder và stored procedure có an toàn tự động không?

Không nên kết luận rằng “dùng ORM” hoặc “dùng stored procedure” thì mọi giá trị đã được bind.

### 9.1. ORM/query builder

Các API ORM thông thường, khi xây dựng điều kiện bằng object hoặc phương thức bind, thường hỗ trợ parameterization. Nhưng nhiều ORM cũng có **raw query**, **raw expression**, **literal SQL** hoặc các hàm cho phép ghép chuỗi.

Ví dụ quy tắc review:

| Mẫu code | Cần kiểm tra |
|---|---|
| `repository.find({ where: { email } })` | ORM có bind giá trị và quyền truy cập được kiểm tra không? |
| `queryBuilder.where("email = :email", { email })` | Tham số `email` có được bind qua API đúng thư viện không? |
| `raw("... " + userInput)` | Nguy cơ SQL injection do raw input trở thành cú pháp. |
| `orderBy(userSort)` | Thư viện coi tham số là identifier, biểu thức hay raw SQL? Có allowlist không? |

Cú pháp cụ thể phụ thuộc ORM, version và database dialect. Trong code review, hãy nhìn **API thực sự được gọi** và cách nó xây dựng query, không chỉ tên lớp `Repository` hay `QueryBuilder`.

### 9.2. Stored procedure

Stored procedure có thể nhận tham số an toàn nhưng **vẫn nguy hiểm nếu procedure tạo dynamic SQL bằng nối chuỗi**.

```sql
-- Ý tưởng không an toàn bên trong procedure:
-- dynamic_sql = 'SELECT ... WHERE name = ''' + input_name + ''''
-- EXECUTE dynamic_sql;
```

Khi procedure cần SQL động, vẫn phải sử dụng cơ chế bind/parameterization của database bên trong procedure, và allowlist cho identifier/đoạn cú pháp. Lời gọi procedure có parameter không tự bảo vệ những đoạn SQL mà procedure tự ghép từ giá trị nhận vào.

### 9.3. Driver và emulated prepared statement

Một số driver có cơ chế chuẩn bị câu lệnh ở client hoặc mô phỏng placeholder tùy cấu hình. Về mặt kiểm soát, điều cần xác minh là **API driver được tài liệu hóa để bind giá trị an toàn**, không phải tự escape chuỗi bằng regex hoặc quote thủ công. Với hệ thống nhạy cảm, kiểm tra cả dialect, version, cấu hình driver và các API raw SQL đang sử dụng.

## 10. Tránh những cách “tham số hóa giả”

### 10.1. Tự thêm dấu nháy quanh giá trị

```js
// Sai: userInput vẫn được nối vào chuỗi SQL.
const sql = "SELECT * FROM users WHERE name = '" + userInput + "'";
```

Việc tự escape dấu nháy hoặc dùng `replaceAll("'", "''")` không thay cho parameterization: quy tắc escape thay đổi theo SQL dialect/ngữ cảnh, dễ bỏ sót lỗi và không giải quyết tên cột hoặc cú pháp động.

### 10.2. Dùng string interpolation rồi gọi API parameterized

```js
// Sai: đã ghép giá trị thành text SQL trước khi gọi db.query.
const sql = "SELECT id FROM users WHERE email = '" + rawEmail + "'";
await db.query(sql, []);
```

Một mảng tham số rỗng không sửa được điều kiện SQL đã bị ghép trực tiếp.

### 10.3. Bind “tên cột” hoặc “toán tử” như thể chúng là value

```js
// Sai mục đích: placeholder không dùng thay tên column.
await db.query(
  "SELECT id FROM users ORDER BY $1",
  [req.body.sortColumn]
);
```

Dùng allowlist chọn giữa các đoạn SQL cố định như `"created_at DESC"` hoặc `"display_name ASC"`.

### 10.4. Ghép danh sách hoặc cả JSON filter vào query

```js
// Sai: danh sách được biến thành cú pháp SQL.
const clause = rawIds.join(",");
const sql = "SELECT * FROM orders WHERE id IN (" + clause + ")";
```

Số lượng placeholder được phép tạo động, còn giá trị từng ID vẫn phải bind.

### 10.5. Nghĩ rằng validation đã “làm sạch” SQL

Một string đúng định dạng hoặc dài dưới 100 ký tự vẫn có thể chứa ký tự SQL có ý nghĩa. Validation là lớp kiểm tra dữ liệu; parameterization là lớp bảo vệ ngữ nghĩa câu lệnh. Cần cả hai khi áp dụng.

## 11. Kiểm thử dynamic value parameterization

Kiểm thử không nên chỉ gửi một chuỗi tấn công mẫu và mong ứng dụng trả lỗi. Mục tiêu là xác nhận **cấu trúc truy vấn chỉ thay đổi theo các lựa chọn do server cho phép** và **mọi giá trị không tin cậy được bind**.

| Ca kiểm thử | Dữ liệu đầu vào | Kỳ vọng |
|---|---|---|
| Tên chứa dấu nháy | `O'Neil` | Tìm hoặc lưu đúng như giá trị văn bản; query không bị thay cú pháp. |
| Giá trị giống token SQL | Chuỗi chứa dấu nháy, dấu chấm phẩy và từ khóa SQL | Vẫn là dữ liệu trong tham số; không thực thi thao tác ngoài ý muốn. |
| Nhiều filter tùy chọn | Không filter, một filter, nhiều filter cùng lúc | Placeholder đánh số đúng, giá trị không lệch điều kiện. |
| Khoảng giá | min nhỏ, min=max, min>max | Ràng buộc đúng; trường hợp sai bị từ chối. |
| LIKE wildcard | Tìm chuỗi có `%`, `_`, `!` | Khớp literal khi chức năng yêu cầu; không mở rộng tập kết quả ngoài quy tắc. |
| Danh sách rỗng | `ids = []` | Kết quả rỗng hoặc chính sách rõ ràng; không tạo `IN ()` lỗi. |
| Danh sách nhiều ID | `ids` tối đa; vượt giới hạn | Bind đúng từng giá trị/array; vượt giới hạn bị từ chối. |
| NULL và không có field | `null`, field vắng mặt, `""` | Mỗi dạng có ý nghĩa rõ, không dùng `= NULL` sai logic. |
| Sort hợp lệ | `newest`, `price_asc` | Chỉ chọn expression SQL từ allowlist. |
| Sort không hợp lệ | Tên cột hoặc mệnh đề tùy ý | Bị từ chối, không trở thành `ORDER BY`. |
| Limit quá lớn | Số ngoài phạm vi cho phép | Server chặn trước khi query. |
| Truy cập chéo tenant | ID đơn hàng hợp lệ nhưng tenant khác | Không trả/sửa tài nguyên ngoài quyền. |
| ORM raw query | Các code path tự viết SQL | Không có giá trị client được nội suy vào raw SQL. |
| Stored procedure dynamic | Tham số được dùng để tạo query nội bộ | Dynamic SQL bên trong procedure vẫn bind giá trị đúng. |

### Quan sát gì khi chạy test?

1. **Phản hồi và dữ liệu thực tế:** một request không được phép không làm thay đổi bản ghi, phát sự kiện hoặc cập nhật trạng thái trước khi lỗi được trả về.
2. **Các nhánh code:** mọi trường hợp filter/sort/danh sách có số placeholder tương ứng với số giá trị; test bằng dữ liệu đúng kiểu và cả giá trị biên.
3. **Câu query và bind parameters:** có thể instrument driver trong môi trường test để quan sát **SQL text** và **số lượng/kiểu tham số**. Không log bí mật, password, token hoặc dữ liệu nhạy cảm ra môi trường sản xuất.
4. **Authorization:** câu query đã parameterize vẫn phải giới hạn quyền theo user/tenant hoặc cơ chế phù hợp.
5. **Tải thực tế:** test `LIKE`, `IN` và giới hạn phân trang trên tập dữ liệu đại diện để đánh giá index và timeout.

Một mục tiêu review hữu ích là kiểm tra code không có đoạn `rawInput` nối trực tiếp vào câu SQL, kể cả trong helper, query builder hay stored procedure mà ứng dụng gọi.

## 12. Bài tập tình huống: tìm kiếm đơn hàng

Hệ thống nhận body:

```json
{
  "customerEmail": "mai@example.test",
  "statuses": ["paid", "shipped"],
  "minTotalCents": 100000,
  "sort": "newest",
  "limit": 30,
  "tenantId": "tenant-other"
}
```

Yêu cầu: nhân viên được tìm đơn hàng trong tenant được xác thực; có thể lọc email, danh sách trạng thái, tổng tiền tối thiểu và chọn thứ tự trong tập cho phép.

**Hãy thiết kế:**

1. Schema cho `customerEmail`, `statuses`, `minTotalCents`, `sort` và `limit` có kiểu/giới hạn nào?
2. `tenantId` phải đến từ đâu? Việc danh sách trạng thái hợp lệ có chứng minh quyền xem đơn hàng không?
3. Cần sử dụng những placeholder nào cho email và giá trị tổng tiền?
4. Nên xử lý danh sách `statuses` rỗng như thế nào?
5. Nếu `sort` là `newest`, biểu thức SQL nào được phép; nếu client gửi `sort` khác enum thì sao?
6. Tên khách hàng chứa dấu nháy có cần bị từ chối chỉ vì ký tự đó không?

**Gợi ý đáp án:** trường từ client phải có schema chặt, trạng thái là enum và danh sách bị giới hạn số phần tử; tenant từ session/token đã xác thực và được ràng buộc quyền. Bind email và số tiền; với PostgreSQL có thể bind danh sách status bằng `= ANY($n::text[])` hoặc tạo placeholder có kiểm soát. Danh sách rỗng cần quy tắc nghiệp vụ rõ: có thể trả rỗng nếu lọc theo tập rỗng, hoặc bỏ filter nếu API công bố như vậy. Sort chỉ chọn giữa chuỗi SQL hard-code. Dấu nháy trong dữ liệu hợp lệ vẫn được bind; không tự động xóa hoặc chặn vì lo ngại SQL injection.

## 13. Checklist khi review giá trị động trong SQL

- [ ] Mọi đầu vào không tin cậy có hợp đồng runtime: kiểu, độ dài, enum, khoảng giá trị và số phần tử.
- [ ] Giá trị từ path, query, body, cookie, file, webhook hoặc service ngoài đi vào SQL bằng API bind tham số.
- [ ] Không tự nối/escape/quote giá trị vào SQL text.
- [ ] Placeholder và danh sách tham số được quản lý đúng vị trí trong mọi nhánh filter.
- [ ] Điều kiện `WHERE` tùy chọn chỉ ghép **mảnh SQL cố định**, không ghép raw biểu thức từ client.
- [ ] `IN`/`ANY` xử lý danh sách rỗng, danh sách dài và kiểu phần tử rõ ràng.
- [ ] `LIKE`/`ILIKE` phân biệt pattern và literal; escape wildcard khi chức năng cần.
- [ ] `NULL` được xử lý theo logic SQL, không dùng `= NULL` như so sánh thường.
- [ ] Identifier, toán tử, hướng sort và tên bảng dùng allowlist/ánh xạ từ lựa chọn cố định.
- [ ] Phân trang và giới hạn tài nguyên được kiểm tra; tránh truy vấn quá rộng do input.
- [ ] User/tenant và authorization được xác minh độc lập, không tin field tự khai.
- [ ] ORM/raw SQL/stored procedure được review tại điểm tạo câu lệnh thực sự.
- [ ] Có test giá trị chứa ký tự SQL, nhiều nhánh filter, danh sách, kiểu, wildcard, quyền và side effect.
- [ ] Khi xuất kết quả SQL ra HTML/template/AI tool, tiếp tục bảo vệ **đúng ngữ cảnh mới**.

## Ghi nhớ

**Dynamic value parameterization cho phép câu SQL làm việc với các giá trị thay đổi mà không biến dữ liệu không tin cậy thành cú pháp truy vấn.** Hãy giữ cấu trúc SQL do ứng dụng kiểm soát và bind từng giá trị qua API chuẩn của driver. Với điều kiện lọc tùy chọn, `IN`, `LIKE` hay phân trang, giá trị vẫn phải nằm trong tham số. Với tên bảng/cột, toán tử và hướng sắp xếp, dùng **allowlist cấu trúc SQL cố định**. Kết hợp điều đó với validation, phân quyền, giới hạn tài nguyên và output encoding theo ngữ cảnh để phòng ngừa SQL injection mà vẫn đảm bảo nghiệp vụ đúng.
