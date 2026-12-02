# Không append raw identifier: bảo vệ cấu trúc SQL động

## 1. Vấn đề: giá trị dữ liệu khác định danh SQL

Trong SQL, **identifier (định danh)** là tên được dùng để chỉ đối tượng hoặc thành phần của câu truy vấn, chẳng hạn **schema**, **table**, **column**, **alias** hoặc tên chỉ mục. Chúng khác với **giá trị dữ liệu** như tên khách hàng, ID đơn hàng, số tiền hay một từ khóa tìm kiếm.

**Không append raw identifier** nghĩa là **không nối thẳng một tên bảng/cột/schema hoặc mảnh cú pháp SQL do client cung cấp vào câu truy vấn**. Khi ứng dụng cần tạo truy vấn động, hãy chọn thành phần cấu trúc từ tập cố định do server định nghĩa; những giá trị dữ liệu đi kèm vẫn phải được truyền riêng qua parameter binding.

Quy tắc này là một nguyên tắc quan trọng của chương **SQL cấu trúc động** trong mô-đun **Injection Prevention**. SQL injection xuất hiện khi dữ liệu ít tin cậy bị diễn giải như cú pháp thực thi. Với SQL cấu trúc động, rủi ro không chỉ nằm ở chuỗi trong `WHERE` mà còn ở những vị trí lập trình viên thường cho rằng “chỉ là tên cột”: `SELECT`, `FROM`, `JOIN`, `ORDER BY`, `GROUP BY`, tên schema hoặc các biểu thức tính toán.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **value parameter** và **SQL identifier**, hiểu vì sao placeholder không dùng để thay thế tên cột/bảng.
- Phát hiện lỗi khi dùng `req.query.column`, `sort`, `table` hoặc một trường JSON để nối vào cấu trúc SQL.
- Dùng **allowlist/mapping** từ tên công khai của API sang định danh hoặc mảnh SQL **do server kiểm soát**.
- Hiểu tác dụng và giới hạn của **identifier quoting**, query builder/ORM và phân quyền database.
- Xây dựng kiểm thử đảm bảo dữ liệu từ client không thể biến thành tên đối tượng hoặc cú pháp SQL tùy ý.

## 2. Điều gì xảy ra nếu nối raw identifier?

Một API tìm sản phẩm có thể nhận request:

```http
GET /api/products?sort=price&direction=desc HTTP/1.1
Host: shop.example
```

Lỗi thường gặp là trực tiếp coi nội dung `sort` hoặc `direction` như một phần SQL:

```ts
// KHÔNG AN TOÀN — ví dụ chỉ để nhận diện lỗi.
const sort = req.query.sort ?? "created_at";
const direction = req.query.direction ?? "DESC";

const sql =
  "SELECT id, name, price FROM products ORDER BY " +
  sort + " " + direction;

const rows = await pool.query(sql);
```

Ở đây, `sort` không còn là một giá trị SQL thông thường: nó được đưa vào vị trí mà SQL parser mong đợi **biểu thức sắp xếp**. Caller có thể gửi một tên cột không được phép, biểu thức tính toán hoặc phần cú pháp không dự kiến. Không cần dựa vào một payload cụ thể mới xác định được lỗ hổng: **cấu trúc câu truy vấn đã phụ thuộc vào chuỗi raw do client điều khiển**.

Một anti-pattern khác dùng tên bảng do người gọi chọn:

```ts
// KHÔNG AN TOÀN — raw table name đến từ request.
const table = req.query.table;
const sql = `SELECT * FROM ${table} WHERE owner_id = $1`;
const result = await pool.query(sql, [verifiedUserId]);
```

Mặc dù `verifiedUserId` đã được bind bằng `$1`, tên bảng vẫn là phần cú pháp ghép thẳng. Một DB role đủ quyền có thể cho phép truy vấn nhầm bảng, vượt phạm vi nghiệp vụ; một số loại chuỗi còn có thể gây lỗi SQL hoặc tạo cơ hội injection tùy ngữ cảnh.

**Không phải mọi hệ quản trị hay driver đều cho phép nhiều SQL statement trong một lệnh**, nhưng cấm nhiều statement không đồng nghĩa với việc nối raw identifier là an toàn. Việc thay đổi cột, biểu thức, bảng hoặc logic của *một* câu truy vấn đã có thể gây hậu quả bảo mật.

## 3. Vì sao không thể bind tên cột/bảng bằng `$1`?

Prepared statements hỗ trợ tách **query text** khỏi **data values**. Ví dụ an toàn:

```ts
await pool.query(
  "SELECT id, name FROM public.products WHERE tenant_id = $1 AND id = $2",
  [verifiedTenantId, productId],
);
```

Database hiểu `$1` và `$2` là **giá trị**, không phải tên cột hoặc các từ khóa SQL. Vì vậy hai cách sau **không tạo kết quả mong muốn**:

```ts
// SAI VỀ Ý NGHĨA — không phải cách chọn cột động.
await pool.query(
  "SELECT id, name FROM public.products ORDER BY $1",
  ["price"],
);

// SAI VỀ CÚ PHÁP ở phần tên bảng/identifier.
await pool.query(
  "SELECT id, name FROM $1 WHERE tenant_id = $2",
  ["public.products", verifiedTenantId],
);
```

Trong ví dụ `ORDER BY $1`, PostgreSQL xử lý placeholder như **một biểu thức giá trị**, không diễn giải chuỗi `"price"` thành cột `price`; điều này không tương đương `ORDER BY price`. Ở vị trí bảng, `FROM $1` không hợp lệ về ngữ pháp SQL vì vị trí đó cần một *relation/identifier*, không phải một expression value.

**Kết luận:** bind parameters cho các giá trị; để lựa chọn SQL identifier một cách có kiểm soát, cần **mapping hoặc API xử lý identifier đúng loại**, kết hợp policy cho đối tượng nào được phép sử dụng.

## 4. Ranh giới tin cậy: người gọi chọn ý định, server chọn cú pháp

```mermaid
flowchart LR
    A["GET/JSON/cookie: sort, fields, filter"] --> B["Parser + schema validation"]
    B --> C["Enum và phân quyền"]
    C --> D["Mapping do server định nghĩa"]
    D --> E["SQL text với identifier cố định"]
    B --> F["Value parameters"]
    E --> G["Database driver"]
    F --> G
    G --> H["Database role quyền tối thiểu"]
```

Thay vì cho client chỉ định **SQL fragment**, API nên công bố các lựa chọn **nghiệp vụ**:

| Lựa chọn client được phép gửi | Server diễn giải thành | Cách bảo vệ |
| --- | --- | --- |
| `sort=price` | `p.price` | Enum + mapping trong code. |
| `sort=created` | `p.created_at` | Enum + mapping trong code. |
| `direction=desc` | `DESC` | Enum + mapping sang từ khóa cố định. |
| `fields=name,price` | Danh sách cột được phép chọn | Tách và validate từng tên field; mapping từng mục; giới hạn số mục. |
| `filterField=status` | `p.status` | Enum + mapping; toán tử từ tập cố định. |
| `filterValue=active` | Một data value | Bind parameter `$n`; không chèn raw vào SQL. |
| `table=...` | **Không cho client tự chọn table** | Thiết kế endpoint/resource rõ ràng; nếu thật sự cần, phải có registry tài nguyên được phân quyền. |
| `tenant=...` | Không quyết định phạm vi tenant từ input này | Lấy identity/tenant từ session/token đã xác minh rồi áp dụng quyền. |

Khác biệt quan trọng: `sort=price` là **ý định đã được hợp đồng API cho phép**, không phải lệnh “hãy thực thi SQL string `price` mà tôi cung cấp”. Server tự quyết định đoạn SQL tương ứng.

### Không trộn cơ chế bảo vệ cấu trúc với bảo vệ giá trị

- **Identifier/structure:** dùng allowlist, mapping hoặc builder tạo identifier từ nguồn đáng tin cậy.
- **Value:** dùng parameterized query/bind parameters.
- **Authorization:** quyết định người dùng/tenant có được xem đối tượng và trường đó không.
- **Resource controls:** giới hạn số cột, độ phức tạp query, phân trang, timeout, rate limit và quyền DB.

Một trường `sort` đúng enum không chứng minh caller được phép xem dữ liệu của mọi tenant. Một giá trị `WHERE` được bind đúng không làm tên bảng raw an toàn.

## 5. Ví dụ TypeScript: chọn cột sắp xếp an toàn với PostgreSQL

Giả sử endpoint `GET /api/products` cho phép người dùng tìm sản phẩm trong tenant đã xác thực và sắp xếp theo `created`, `name` hoặc `price`. Schema ví dụ có bảng `public.products` với `tenant_id`, `id`, `name`, `price`, `created_at` và `status` (lưu dạng text).

**Hợp đồng GET query:**

- `sort`: enum `created`, `name`, `price`; mặc định `created`.
- `direction`: enum `asc` hoặc `desc`; mặc định `desc`.
- `q`: chuỗi tìm kiếm tối đa 80 ký tự UTF-16, không rỗng sau trim nếu được cung cấp.
- `status`: tùy chọn `active` hoặc `archived`.
- `limit`: chuỗi chữ số từ `1` đến `100`, mặc định `20`.
- `tenant_id`: **không** lấy từ query parameter; lấy từ middleware phiên/token đã kiểm chứng.

```ts
import { z } from "zod";
import { Pool } from "pg";

const pool = new Pool();

const querySchema = z.object({
  sort: z.enum(["created", "name", "price"]).default("created"),
  direction: z.enum(["asc", "desc"]).default("desc"),
  q: z.string().trim().min(1).max(80).optional(),
  status: z.enum(["active", "archived"]).optional(),
  limit: z.string()
    .regex(/^(?:[1-9]|[1-9][0-9]|100)$/)
    .default("20"),
}).strict();

// Chỉ chứa các SQL fragment do lập trình viên định nghĩa.
const SORT_COLUMN_SQL = {
  created: "p.created_at",
  name: "p.name",
  price: "p.price",
} as const;

const SORT_DIRECTION_SQL = {
  asc: "ASC",
  desc: "DESC",
} as const;

export async function listProducts(
  rawQuery: unknown,
  tenantIdFromVerifiedSession: string,
) {
  const input = querySchema.parse(rawQuery);

  const queryText = `
    SELECT p.id, p.name, p.price, p.created_at
    FROM public.products AS p
    WHERE p.tenant_id = $1
      AND ($2::text IS NULL OR p.name ILIKE '%' || $2 || '%')
      AND ($3::text IS NULL OR p.status = $3)
    ORDER BY ${SORT_COLUMN_SQL[input.sort]}
             ${SORT_DIRECTION_SQL[input.direction]}, p.id ASC
    LIMIT $4
  `;

  const values = [
    tenantIdFromVerifiedSession,
    input.q ?? null,
    input.status ?? null,
    Number(input.limit),
  ];

  const result = await pool.query(queryText, values);
  return result.rows;
}
```

### Vì sao cấu trúc SQL không phụ thuộc raw input?

1. `querySchema` kiểm tra dữ liệu HTTP tại runtime. Chuỗi `"price DESC"`, object, array hoặc tham số thừa đều không được nhận làm `sort`.
2. `SORT_COLUMN_SQL` và `SORT_DIRECTION_SQL` chỉ chứa hằng số SQL do server định nghĩa. Chỉ sau khi `sort`/`direction` qua enum mới được dùng để chọn fragment.
3. Các giá trị `tenantId`, từ khóa `q`, `status` và `limit` được truyền riêng trong mảng `values` theo `$1` đến `$4`.
4. Điều kiện `tenant_id = $1` giới hạn kết quả theo tenant đã được xác minh. Trong ứng dụng thực tế vẫn phải thực hiện phân quyền phù hợp với tài nguyên, role và từng field.
5. `p.id ASC` là một khóa phụ cố định giúp thứ tự ổn định hơn khi nhiều sản phẩm có cùng giá hoặc thời điểm tạo. Với phân trang trên dữ liệu thay đổi liên tục, có thể cần keyset pagination hoặc hợp đồng thứ tự rõ ràng hơn.

**Lưu ý về `ILIKE`:** PostgreSQL coi `%` và `_` trong pattern là ký tự đại diện. Việc bind `q` ngăn SQL injection, nhưng **không** biến wildcard thành ký tự literal. Nếu yêu cầu tìm đúng substring literal, phải escape wildcard theo quy tắc `LIKE` và định nghĩa ký tự escape nhất quán. Đây là vấn đề ngữ nghĩa tìm kiếm, không phải lỗ hổng identifier injection.

Trong code thực tế, HTTP handler cần bắt lỗi Zod và trả `400` hoặc `422` theo hợp đồng; kiểm soát timeout, index, giới hạn request; không gửi nguyên raw query hoặc thông tin kết nối DB trong lỗi trả về client.

## 6. Chọn động cột `SELECT`, `GROUP BY` và bộ lọc

Các ứng dụng báo cáo thường cần cho caller chọn một số cột trả về. Đây là nhu cầu chính đáng, nhưng không nên nhận `fields` rồi nối nguyên vào `SELECT`:

```ts
// KHÔNG AN TOÀN: raw fields là một SQL fragment do client điều khiển.
const sql = `SELECT ${req.query.fields} FROM public.products`;
```

Thay vào đó, tạo danh sách các **field key** hợp lệ và ánh xạ từng key sang cột/biểu thức cố định. Giới hạn số lượng cột và kiểm tra quyền xem từng cột:

```ts
const VISIBLE_COLUMNS = {
  id: "p.id",
  name: "p.name",
  price: "p.price",
  createdAt: "p.created_at",
} as const;

const fieldListSchema = z.array(
  z.enum(["id", "name", "price", "createdAt"]),
).min(1).max(4);

function selectColumns(rawKeys: unknown): string {
  const keys = fieldListSchema.parse(rawKeys);
  const uniqueKeys = [...new Set(keys)];
  return uniqueKeys.map((key) => VISIBLE_COLUMNS[key]).join(", ");
}

// Ví dụ gọi từ service sau schema validation và authorization.
const columnsSql = selectColumns(["id", "name"]);
const sql = `SELECT ${columnsSql}
             FROM public.products AS p
             WHERE p.tenant_id = $1`;
const rows = await pool.query(sql, [tenantIdFromVerifiedSession]);
```

Đoạn trên minh họa **cấu trúc dynamic an toàn**: mặc dù `columnsSql` được nối vào SQL, nó chỉ được tạo từ hằng số đã được ứng dụng định nghĩa. Không cho giá trị raw được dùng làm column expression, alias, function name hoặc SQL keyword. Trong thực tế, có thể thay danh sách cố định này bằng query builder cung cấp identifier nodes an toàn; cần kiểm tra cách thư viện phân biệt identifier và raw SQL.

**Phân quyền cột rất quan trọng:** nếu API có dữ liệu nhạy cảm như `internal_note`, `salary` hoặc `secret`, không thêm chúng vào allowlist chỉ vì tên cột có tồn tại. Các field được phép có thể thay đổi theo role/nghiệp vụ; mapping và policy phải phản ánh điều đó.

### Dynamic filter và operator

Một API có thể cho phép lọc theo `status`, `category` hoặc `price`. Không nhận raw SQL kiểu `field=price&operator=>=&value=100` rồi nối cả `field` và `operator` vào query. Nên chọn **field** và **operator** từ mapping cố định, kiểm tra sự kết hợp nào có nghĩa, bind **value**. Ví dụ `price` chỉ cho phép so sánh số, `status` chỉ cho phép bằng một enum, còn `created_at` có thể cho phép khoảng thời gian theo định dạng đã kiểm tra.

`GROUP BY`, `JOIN`, tên aggregate function và các biểu thức báo cáo cũng tương tự: server định nghĩa trước các kiểu báo cáo cho phép, kiểm soát quan hệ giữa chúng và đảm bảo quyền truy cập. Không nhận một chuỗi `groupBy` hoặc `joinClause` rồi coi đó là “định danh đơn giản”.

## 7. Identifier quoting là gì, và vì sao không đủ?

Trong PostgreSQL, identifier có thể được đặt trong dấu nháy kép: `"column_name"`. Khi xây SQL động ở những nơi **thật sự** cần identifier tùy biến (ví dụ công cụ quản trị nội bộ), có thể dùng cơ chế quoting **đúng dialect** để tên đối tượng được hiểu như **một identifier**, không như chuỗi token SQL bất kỳ.

Ví dụ, trong PostgreSQL, hàm `format` với placeholder `%I` dành cho **identifier**, còn `%L` dành cho literal. Trong mã PL/pgSQL, cấu trúc phổ biến là:

```sql
-- Ví dụ cho tác vụ quản trị đáng tin cậy, không phải API public.
-- schema_name và table_name vẫn cần được cấp phép trước khi sử dụng.
EXECUTE format(
  'SELECT count(*) FROM %I.%I WHERE owner_id = $1',
  schema_name,
  table_name
)
USING verified_owner_id;
```

Trong ví dụ này:

- `%I` quote identifier theo cú pháp PostgreSQL, bao gồm dấu nháy kép ở các trường hợp cần thiết, nên không đơn thuần nối raw string.
- `USING` truyền `verified_owner_id` dưới dạng **giá trị bind**, không cần đưa giá trị đó vào `format`.
- **Quoting không quyết định quyền**. Nếu người gọi vẫn được chọn bất kỳ bảng nào mà DB role có thể đọc, ứng dụng có thể lộ dữ liệu hoàn toàn hợp lệ về cú pháp.
- Với tên có nhiều thành phần (schema + table), quote **từng thành phần**. Không coi `"schema.table"` là tương đương `"schema"."table"`.
- Cần kiểm soát quyền, schema sở hữu đối tượng và `search_path`, nhất là với stored procedure hoặc hàm `SECURITY DEFINER`.

Do đó, **identifier quoting là cơ chế an toàn về cú pháp**, còn **allowlist/authorization là cơ chế an toàn về ý nghĩa và quyền**. Một thư viện có API `identifier(name)` hoặc quoting theo driver không làm tên bảng bất kỳ trở thành tài nguyên được phép.

### Vì sao không tự viết hàm quote identifier?

Các quy tắc escape, phân biệt chữ hoa/thường, Unicode, dấu nháy lồng nhau, null byte và tên nhiều thành phần khác nhau theo SQL dialect. Tự ghép `" + input + "` hoặc thay vài ký tự dễ sai. Nếu bắt buộc cần identifier động, ưu tiên **API quoting của driver/query builder được duy trì** và kiểm soát nguồn tên. Tránh tự viết một “escape SQL” dùng chung cho cả value, identifier và expression.

## 8. Các tình huống nâng cao cần đặc biệt thận trọng

### 8.1. Nhiều tenant, nhiều schema hoặc bảng theo tháng

Một thiết kế multi-tenant có thể đặt dữ liệu trong các schema khác nhau. Không dùng trực tiếp `req.query.tenantSchema` để chọn bảng. Hãy xác minh người gọi, tra **tenant registry phía server**, ánh xạ tới schema được cho phép và dùng quoting đúng cách nếu cần. Cân nhắc mô hình một schema chung với `tenant_id` và row-level security nếu phù hợp kiến trúc; không có một cách tiếp cận bắt buộc cho mọi hệ thống.

Nếu bảng phân vùng theo tháng, client có thể chỉ chọn khoảng ngày hợp lệ; server tự quyết định partition/table từ registry và metadata đáng tin cậy. Tên bảng vật lý không nên trở thành tham số mở trong API công khai.

### 8.2. ORM/query builder không tự loại bỏ mọi SQLi

ORM thường giúp tránh SQLi khi dùng API dựng query với type và bind values. Nhưng các lối thoát như `raw`, `unsafe`, chuỗi `literal` hoặc template SQL bị nội suy thủ công vẫn có thể đưa input vào cấu trúc SQL. Cần kiểm tra từng API và câu hỏi:

- Đối số này là **value** được bind hay là **SQL fragment**?
- Identifier được trích từ schema/metadata do server kiểm soát hay raw từ request?
- Query builder có API chọn cột/`orderBy` bằng enum/safe identifier node không?
- API raw có kiểm tra quyền truy cập bảng/cột và điều kiện tenant không?

Đừng đánh giá tính an toàn của code chỉ qua việc thấy nó “sử dụng ORM”.

### 8.3. Identifier quoting không phải output encoding HTML

HTML encoding, percent-encoding URL, Unicode normalization và SQL identifier quoting xử lý **những ngữ cảnh khác nhau**. Một tên cột đã URL-encode vẫn có thể bị parser giải mã trước khi đưa vào SQL. Một tên cột được HTML-escape có thể làm sai query và không đảm bảo an toàn. Cần chọn cơ chế đúng nơi dữ liệu được diễn giải.

### 8.4. Các mảnh SQL gián tiếp khác

Raw `direction` (`ASC`/`DESC`), `NULLS FIRST/LAST`, tên aggregate, `JOIN`, `COLLATE`, `OFFSET`, `LIMIT`, `HAVING` và biểu thức sắp xếp đều có thể ảnh hưởng cấu trúc hoặc chi phí truy vấn. Dù một số vị trí nhận bind parameters như `LIMIT` trong PostgreSQL, các keyword và cấu trúc khác vẫn phải được chọn từ tập giá trị cố định hoặc API query builder an toàn.

Kể cả khi không có SQLi, một lựa chọn cho phép sort trên cột tính toán tốn kém, join bảng lớn hoặc cấp nhiều trường có thể gây lạm dụng tài nguyên. Ngoài allowlist còn cần giới hạn số tổ hợp, độ phức tạp và quyền.

## 9. Kiểm thử: chứng minh identifier không đến từ raw input

Mục tiêu kiểm thử là xác nhận **query text chỉ thay đổi trong tập cấu trúc do server cho phép**, còn **giá trị từ caller nằm trong bind parameters**. Không chỉ dựa vào HTTP status hoặc việc một chuỗi tấn công cụ thể có gây lỗi hay không.

| Ca kiểm thử | Đầu vào | Hành vi kỳ vọng |
| --- | --- | --- |
| Sắp xếp hợp lệ | `sort=price&direction=asc` | Query dùng `p.price ASC` từ mapping; dữ liệu nằm trong bind values. |
| Sắp xếp mặc định | Không có `sort` | Chọn `p.created_at` từ mapping; không lấy raw SQL tùy ý. |
| Chuỗi như mảnh SQL | `sort=price DESC` | Bị enum từ chối; không trở thành `ORDER BY`. |
| Chuỗi giống comment | `sort=name--` | Bị từ chối vì không thuộc enum. |
| Tên bảng tự chọn | `table=other_table` | Bị schema từ chối/ignored theo chính sách nghiêm ngặt; không đổi `FROM public.products`. |
| Tên schema không được phép | `tenantSchema=private` | Không được dùng làm tên schema; tenant xác định phía server. |
| Chiều sort sai | `direction=ascending` | Bị từ chối vì không thuộc enum `asc`/`desc`. |
| Array/object thay scalar | `sort[]=price` hoặc JSON object | Bị schema từ chối, không bị ép thành chuỗi SQL. |
| Tham số GET lặp | `sort=price&sort=name` | Tầng parser/backend xử lý theo một chính sách rõ ràng; không mơ hồ. |
| Từ khóa có dấu nháy | `q=O%27Reilly` | Vẫn là data value `$2`, không thay đổi query text. |
| Từ khóa giống SQLi | `q=%27%20OR%201%3D1` | Được bind như dữ liệu nếu đúng schema, không loại bỏ điều kiện tenant. |
| Status ngoài enum | `status=deleted` | Bị từ chối, không biến thành toán tử/biểu thức SQL. |
| Limit vượt 100 | `limit=10000` | Bị từ chối trước DB. |
| Field không được phép | Yêu cầu `internal_note` trong `fields` | Bị từ chối theo allowlist hoặc policy phân quyền cột. |
| Thử đổi quyền tenant | Thêm `tenant_id=other` trong query | Không thay đổi `tenantIdFromVerifiedSession`. |
| Cấu trúc nhiều field | Lặp `fields=name,price,...` vượt giới hạn | Bị từ chối, tránh query quá rộng hoặc phức tạp. |
| Sai encoding/Unicode | Identifier lạ, percent-encoded, chuỗi fullwidth | Không được “sửa” thành identifier tùy ý sau validation. |
| Dữ liệu sau khi lưu | Giá trị có tên giống cột/bảng trong DB | Khi tái sử dụng, vẫn bind như value hoặc chọn qua mapping. |

### Unit test kiểm tra query text và values

Một chiến lược là dependency-inject database client hoặc mock `pool.query` để ghi nhận text và mảng giá trị. Ví dụ *pseudocode*:

```ts
const captured: Array<{ sql: string; values: unknown[] }> = [];

mockPool.query = async (sql, values) => {
  captured.push({ sql, values });
  return { rows: [] };
};

await listProducts(
  { sort: "price", direction: "asc", q: "' OR 1=1 --", limit: "10" },
  "tenant-from-verified-session",
);

expect(captured).toHaveLength(1);
expect(captured[0].sql).toContain("ORDER BY p.price ASC");
expect(captured[0].sql).toContain("p.tenant_id = $1");
expect(captured[0].sql).not.toContain("' OR 1=1 --");
expect(captured[0].values).toEqual([
  "tenant-from-verified-session",
  "' OR 1=1 --",
  null,
  10,
]);
```

Trong ứng dụng thực tế, không cần và không nên trực tiếp ghi đè client DB dùng chung chỉ để test; dùng dependency injection, fake query executor hoặc spy của test framework. Phần quan trọng là chứng minh dữ liệu `q` không xuất hiện như cấu trúc SQL, còn các fragment `p.price` và `ASC` là những giá trị được lựa chọn từ mapping cố định.

Integration test cần thêm các trường hợp phân quyền tenant, quyền xem cột nhạy cảm, query timeout, xử lý lỗi và sự khác biệt parser khi có tham số lặp/URL-encoded input.

## 10. Sai lầm thường gặp

- **“Dùng `$1` để truyền tên cột là đủ.”** Placeholder biểu diễn value; nó không trở thành SQL identifier.
- **“Định danh không có dấu nháy nên không nguy hiểm.”** SQL parser nhận nhiều loại cú pháp ngoài literal, đặc biệt trong `ORDER BY` và expression.
- **“Đã quote identifier nên mọi bảng đều được phép.”** Identifier quoting giải quyết cú pháp, không giải quyết phân quyền hay phạm vi nghiệp vụ.
- **“Chỉ blacklist dấu chấm phẩy hoặc keyword nguy hiểm.”** SQLi không yêu cầu nhiều statement; blacklist dễ bỏ sót và làm hỏng input hợp lệ.
- **“`ORDER BY` chỉ thay thứ tự nên không liên quan bảo mật.”** Raw expression có thể ảnh hưởng kết quả, chi phí truy vấn hoặc hành vi không dự kiến.
- **“ORM tự chống SQL injection cho mọi API.”** Các API raw/unsafe vẫn có thể tạo SQL động từ input không tin cậy.
- **“Chỉ cần kiểm tra identifier bằng regex chữ/số.”** Một tên cột hợp lệ về cú pháp chưa chắc được phép truy vấn; phải dùng mapping và policy.
- **“Cột có trong database thì client được chọn.”** Những cột chứa dữ liệu nhạy cảm vẫn đòi hỏi phân quyền cấp field và use case.
- **“Đã chuẩn hóa Unicode hoặc URL-decode thì đã an toàn.”** Canonicalization không thay thế mapping identifier hay parameter binding.
- **“Đã bind value thì query an toàn hoàn toàn.”** Raw tên bảng/cột, join, operator, `ORDER BY` và `COLLATE` vẫn có thể là điểm injection.

## 11. Checklist áp dụng trong code review

1. Có chỗ nào nối `req.query`, `req.body`, path/cookie, config không tin cậy vào **tên bảng/cột/schema/alias**, `ORDER BY`, `GROUP BY`, `JOIN` hoặc raw SQL không?
2. Những field dynamic có được biểu diễn bằng **enum nghiệp vụ** và mapping tới SQL fragment cố định của server không?
3. Định danh và các thành phần cấu trúc có được tạo từ cùng một tập cho phép, không bao gồm raw string của client, không dựa vào blacklist ký tự không?
4. Các giá trị lọc/search/tenant/status/limit có dùng bind parameters đúng driver và dialect không?
5. Identifier nào bắt buộc động đã được quote qua API chuyên dụng và **được phân quyền độc lập** chưa?
6. Với multi-tenant/schema động, tên tài nguyên có xuất phát từ server-side registry và phiên đã xác minh không?
7. Các API raw query của ORM hoặc query builder có bị dùng để đưa user input thành SQL fragment không?
8. Field nhạy cảm, bảng ngoài phạm vi, quyền schema, `search_path` và DB role có được giới hạn không?
9. Có giới hạn số cột, số sort keys, độ phức tạp join/group, limit, timeout và rate limit không?
10. Bộ kiểm thử đã xác nhận query text chỉ chứa fragment cố định và dữ liệu không tin cậy nằm ở bind values chưa?

**Nguyên tắc cốt lõi:** **không append raw SQL identifier từ nguồn ít tin cậy**. Hãy để client chọn **ý định được hợp đồng cho phép**, còn server chọn **tên cột/bảng/schema và các mảnh SQL từ allowlist hoặc mapping**; tất cả giá trị dữ liệu được truyền bằng **parameter binding**. Identifier quoting, kiểm tra kiểu, phân quyền và quyền DB tối thiểu là những lớp bảo vệ bổ sung, không thay thế nhau.
