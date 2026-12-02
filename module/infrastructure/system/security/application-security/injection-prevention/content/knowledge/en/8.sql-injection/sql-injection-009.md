# SQL injection qua GET: nhận diện điểm vào và bảo vệ truy vấn

## 1. SQL injection qua GET là gì?

**SQL injection (SQLi)** là lỗ hổng xảy ra khi dữ liệu ít tin cậy được ghép hoặc diễn giải thành **cú pháp SQL** thay vì được xử lý như giá trị dữ liệu. Nếu một ứng dụng xây dựng câu truy vấn bằng cách nối thẳng dữ liệu từ HTTP request vào chuỗi SQL, người gọi có thể thay đổi ý nghĩa của câu truy vấn ngoài dự kiến.

**SQL injection qua GET** mô tả trường hợp các giá trị có trong một HTTP `GET` request, đặc biệt là **query parameter** và **path parameter**, đi vào câu lệnh SQL theo cách không an toàn. Chẳng hạn:

```http
GET /api/products?keyword=ban&sort=newest&limit=20 HTTP/1.1
Host: shop.example
```

Trong request trên, `keyword`, `sort` và `limit` đều là input do caller có thể tự thay đổi. Frontend có thể chỉ hiển thị lựa chọn từ menu, nhưng HTTP client tùy chỉnh vẫn gửi được chuỗi khác, số ngoài giới hạn hoặc nhiều giá trị trùng tên.

Điểm cốt lõi của mô-đun **Injection Prevention** là giữ tách biệt **dữ liệu** và **cú pháp thực thi**. Với SQL, biện pháp chính là **prepared statement/parameterized query** cho giá trị và **allowlist/mapping** cho các phần cú pháp không thể bind thành giá trị, như tên cột, tên bảng và chiều sắp xếp.

Sau bài học, người học có thể:

- Liệt kê các nguồn input trong GET request và mô tả đường đi tới database.
- Nhận diện SQLi khi ứng dụng nội suy query/path parameter vào `WHERE`, `ORDER BY`, `LIMIT` hoặc raw SQL.
- Phân biệt validation kiểu dữ liệu với parameterization và authorization.
- Xử lý an toàn GET request bằng ví dụ Node.js, Express, Zod và PostgreSQL.
- Thiết kế kiểm thử xác nhận query không đổi cấu trúc và dữ liệu không vượt phạm vi quyền.

**GET không tự gây SQL injection**; SQLi phụ thuộc vào cách backend dùng dữ liệu. Đổi endpoint sang POST hoặc PUT mà vẫn nối chuỗi SQL sẽ không khắc phục lỗ hổng.

## 2. Ranh giới tin cậy trong GET request

Một ứng dụng thường nhận dữ liệu từ nhiều phần của GET request:

| Nguồn | Ví dụ | Điểm cần kiểm soát |
| --- | --- | --- |
| Query parameter | `/products?keyword=book` | Chuỗi tìm kiếm phải là giá trị dữ liệu trong SQL. |
| Query parameter dùng điều khiển cấu trúc | `?sort=price_desc` | Chỉ cho chọn giá trị enum, không đưa raw string vào `ORDER BY`. |
| Query parameter dạng số | `?page=2&limit=20` | Kiểm tra kiểu, phạm vi và phép tính offset; không ghép chuỗi SQL. |
| Path parameter | `/orders/8b81...` | Kiểm tra định dạng ID, bind parameter và phân quyền tài nguyên. |
| Query parameter lặp | `?sort=name&sort=price` | Quy định rõ parser nhận array, lấy phần tử nào hoặc từ chối nhập nhằng. |
| Giá trị đã percent-encode | `?keyword=%27` | `%27` có thể được parser giải mã thành dấu nháy đơn; encoding không phải bảo vệ SQL. |
| Header/cookie trong GET | Cookie phiên, header tùy biến | Dùng nguồn đã xác minh để nhận diện người gọi; cookie/header khác vẫn là dữ liệu client. |

Lưu ý: `%27` là biểu diễn percent-encoding của ký tự `'` trong URL. Proxy/framework có thể giải mã một số thành phần trước khi code ứng dụng xử lý. **Cần kiểm tra đúng giá trị được sử dụng sau bước parse/decode được phép**, và tránh tự ý decode lặp đi lặp lại ở nhiều tầng.

```mermaid
flowchart LR
    A["Client / URL / path"] --> B["Gateway & GET parser"]
    B --> C["Server schema validation"]
    C --> D["Authn / authz và service"]
    D --> E["SQL query builder"]
    E --> F["Database"]
    C -.->|"Không coi input đã tin cậy"| E
    E -.->|"Bind giá trị; allowlist cấu trúc"| F
```

Vấn đề phát sinh rõ nhất tại **điểm đưa dữ liệu vào SQL**. Một query parameter đã đi qua router, controller, service và ORM vẫn có thể gây SQLi nếu cuối cùng bị ghép vào raw query. Kể cả dữ liệu đọc từ database hoặc bộ nhớ đệm cũng cần xử lý an toàn khi tái sử dụng ở truy vấn mới: lưu trữ không tự biến nó thành giá trị tin cậy.

## 3. Cơ chế gây SQL injection qua GET

Xét API tìm sản phẩm có hai tham số `keyword` và `sort`. Code minh họa dưới đây **không an toàn**:

```ts
// Chỉ minh họa mẫu lỗi, không dùng trong production.
async function unsafeSearch(req: { query: Record<string, string> }) {
  const sql =
    "SELECT id, name FROM products WHERE name ILIKE '%" +
    req.query.keyword +
    "%' ORDER BY " +
    req.query.sort;

  return pool.query(sql);
}
```

Chương trình đã gắn hai giá trị không tin cậy vào SQL:

1. `keyword` nằm trong **chuỗi literal SQL** ở điều kiện `ILIKE`. Nếu input chứa ký tự có ý nghĩa kết thúc chuỗi hoặc toán tử SQL, query có thể không còn biểu diễn phép tìm kiếm ban đầu.
2. `sort` được đưa trực tiếp vào **cấu trúc** `ORDER BY`. Đây là vị trí không thể thay bằng cách bind một tên cột dưới dạng giá trị; phải chọn cú pháp từ tập cố định do server định nghĩa.

Để hiểu ranh giới, hãy xét một chuỗi thử nghiệm rất ngắn:

```text
' OR '1'='1
```

Khi đi qua query string, dấu nháy có thể được percent-encode trong URL; sau khi framework giải mã, backend vẫn nhận chính chuỗi trên. Trong code không an toàn, nó có thể thay đổi cách SQL parser hiểu chuỗi truy vấn. **Không nên đánh giá an toàn dựa vào việc input có chứa một “mẫu tấn công” cụ thể**: sự cố nằm ở việc dữ liệu được dùng để tạo cú pháp.

Trong code an toàn, chuỗi đó vẫn có thể là **một từ khóa tìm kiếm bình thường**. Driver truyền nó trong tham số riêng và database xử lý như dữ liệu, không biến thành mệnh đề `OR`.

### Ba dạng lỗi phổ biến trong GET

| Vị trí | Anti-pattern | Hậu quả có thể xảy ra |
| --- | --- | --- |
| `WHERE` | `"WHERE id = '" + req.params.id + "'"` | Chuỗi từ URL có khả năng thay đổi biểu thức điều kiện khi được nối thành SQL. |
| `ORDER BY` | `"ORDER BY " + req.query.sort` | Client có thể điều khiển cấu trúc sắp xếp hoặc biểu thức được tính toán. |
| Tìm kiếm | `"LIKE '%" + req.query.keyword + "%'"` | Dữ liệu có dấu nháy/cú pháp SQL được diễn giải trong literal. |
| Phân trang | `"LIMIT " + req.query.limit` | Input có thể phá cú pháp; giá trị cực lớn còn có nguy cơ lạm dụng tài nguyên. |
| Dynamic filter | Nối `req.query.field` và `req.query.operator` thành SQL | Client kiểm soát cả tên cột/toán tử, không chỉ giá trị. |
| ORM raw query | Ghép query string vào `$queryRawUnsafe`/`raw` | ORM không thể bảo vệ phần chuỗi SQL đã được tạo không an toàn. |

Không phải mọi driver/database đều cho chạy nhiều statement trong một lần query, và không phải mọi chuỗi bất thường đều khai thác thành công. Cách đánh giá đúng là kiểm tra **cấu trúc truy vấn có phụ thuộc dữ liệu do caller kiểm soát hay không**, thay vì dựa vào một payload hay khả năng thực thi nhiều câu SQL.

## 4. Phòng vệ nền tảng: binding, allowlist và validation

### 4.1. Bind giá trị bằng parameterized query

Với PostgreSQL và thư viện `pg`, tham số `$1`, `$2` được gửi riêng với query text:

```ts
const result = await pool.query(
  "SELECT id, name FROM products WHERE tenant_id = $1 AND name = $2",
  [verifiedTenantId, rawName],
);
```

Ngay cả khi `rawName` là một chuỗi chứa dấu nháy, SQL keyword hoặc dấu chấm phẩy, nó vẫn là giá trị của `$2`. Driver/protocol không ghép rawName thành cú pháp SQL trong query text.

Các hệ quản trị và driver khác có placeholder khác nhau: PostgreSQL thường dùng `$1`, `$2`; nhiều driver MySQL và SQLite hỗ trợ `?`. Dùng đúng API bind parameters của thư viện đang triển khai, không tự tạo query mới bằng cách nội suy giá trị rồi gọi `query(sql)`.

### 4.2. Allowlist khi cần chọn cấu trúc SQL

Tham số bind **không** thể đại diện cho tên cột, bảng, hướng `ASC`/`DESC` hay toàn bộ mệnh đề SQL. Với tùy chọn sắp xếp từ GET, sử dụng mapping cố định:

```ts
const orderBySql = {
  newest: "created_at DESC",
  name: "name ASC",
  price_asc: "price ASC",
} as const;

// sort phải được xác nhận thuộc enum keyof orderBySql trước đó.
const chosenOrder = orderBySql[sort];
```

Chỉ ba mảnh SQL **do lập trình viên viết sẵn** có thể được đưa vào `ORDER BY`. Nếu API yêu cầu sắp xếp linh hoạt nhiều trường, hãy tạo từng thành phần từ enum đã được kiểm tra, không cho phép nhập một biểu thức SQL tùy ý.

### 4.3. Validation phục vụ hợp đồng và tài nguyên

Kiểm tra kiểu dữ liệu thực ở backend: `keyword` phải là chuỗi, `limit` phải là số nguyên trong khoảng cho phép, `sort` phải thuộc enum, ID phải đúng định dạng. Từ chối array/object hoặc tham số trùng nếu hợp đồng chỉ nhận một scalar.

Validation giúp giảm lỗi và giới hạn tài nguyên. Tuy nhiên, **regex lọc dấu nháy hoặc blacklist từ khóa không thay thế parameterization**. Một chuỗi tìm kiếm hợp lệ vẫn có thể chứa `'`, `&`, Unicode hoặc dấu chấm phẩy. Cách bảo vệ đúng là để dữ liệu giữ vai trò dữ liệu.

### 4.4. Phân quyền từ nguồn phía server

`GET /api/orders/:id` có thể nhận ID đúng định dạng và dùng prepared statement an toàn, nhưng vẫn lộ đơn hàng nếu người gọi có thể xem ID của người khác. Đây là vấn đề **BOLA/IDOR (kiểm soát quyền ở cấp đối tượng)**, khác SQLi.

Backend phải lấy user/tenant từ phiên hoặc token **đã xác minh**, rồi kiểm tra quyền với bản ghi cụ thể. Không nhận `tenantId` hoặc `isAdmin` do client tự gửi để quyết định phạm vi truy vấn.

## 5. Ví dụ TypeScript: GET tìm kiếm sản phẩm an toàn

Giả sử hệ thống cung cấp endpoint:

```http
GET /api/products?keyword=ban&sort=price_asc&limit=10 HTTP/1.1
Host: shop.example
```

Hợp đồng:

- `keyword`: chuỗi sau `trim`, dài 1–80 UTF-16 code unit theo bộ kiểm tra minh họa.
- `sort`: chỉ `newest`, `name` hoặc `price_asc`; mặc định `newest`.
- `limit`: chuỗi chữ số biểu diễn số nguyên 1–50, mặc định 20.
- Không chấp nhận field ngoài danh sách; `tenantId` đến từ phiên đã xác minh.
- Sắp xếp dùng mapping cố định; từ khóa và giới hạn được bind parameters.

```ts
import { Pool } from "pg";
import { z } from "zod";

const pool = new Pool();

const querySchema = z.object({
  keyword: z.string().trim().min(1).max(80),
  sort: z.enum(["newest", "name", "price_asc"]).optional(),
  limit: z.string().regex(/^(?:[1-9]|[1-4][0-9]|50)$/).optional(),
}).strict();

const ORDER_BY = {
  newest: "created_at DESC",
  name: "name ASC",
  price_asc: "price ASC",
} as const;

export async function searchProducts(
  rawQuery: unknown,
  tenantIdFromVerifiedSession: string,
) {
  const parsed = querySchema.parse(rawQuery);
  const sort = parsed.sort ?? "newest";
  const limit = Number(parsed.limit ?? "20");

  const result = await pool.query(
    `SELECT id, name, price, created_at
     FROM products
     WHERE tenant_id = $1 AND name ILIKE $2
     ORDER BY ${ORDER_BY[sort]}
     LIMIT $3`,
    [tenantIdFromVerifiedSession, "%" + parsed.keyword + "%", limit],
  );

  return result.rows;
}
```

Trong Express, HTTP handler có thể lấy `req.query` sau khi router/framework parse request, chạy middleware xác thực, rồi gọi `searchProducts(req.query, verifiedTenantId)`. Nếu `querySchema.parse` thất bại, handler nên chuyển lỗi thành `400 Bad Request` (hoặc `422` theo hợp đồng). Không trả raw SQL hay stack trace cho client.

**Phân tích cơ chế:**

1. `rawQuery: unknown` yêu cầu validation runtime; không tin kiểu do frontend khai báo. `strict()` từ chối các field ngoài hợp đồng.
2. `sort` được kiểm tra bằng enum trước khi dùng làm khóa của `ORDER_BY`; giá trị đưa vào SQL là một mảnh cú pháp cố định.
3. `keyword` được truyền thành giá trị `$2`. Nó có thể chứa các ký tự giống cú pháp SQL nhưng không phá cấu trúc query.
4. `limit` được parse rõ ràng và kiểm tra khoảng 1–50, sau đó bind vào `$3`.
5. `tenantIdFromVerifiedSession` phải do hệ thống xác thực thiết lập từ nguồn đáng tin cậy; nó được bind vào `$1` nhằm hạn chế kết quả theo tenant.

**Phân biệt SQL injection và wildcard:** Trong PostgreSQL, `ILIKE` dùng `%` và `_` như ký tự đại diện. Dù chuỗi được bind an toàn, nếu client nhập các ký tự này, phạm vi tìm kiếm có thể rộng hơn. Nếu chức năng yêu cầu **tìm literal substring**, hãy escape wildcard theo quy tắc `LIKE` của PostgreSQL hoặc dùng một API tìm kiếm literal đã kiểm chứng. Đây là vấn đề **ngữ nghĩa tìm kiếm**, tách biệt với SQL injection.

Đoạn code minh họa chỉ áp dụng cho PostgreSQL với bảng/cột như mô tả. Trong hệ thống thực tế cần thêm giới hạn tốc độ, phân quyền truy cập tài nguyên, chỉ mục tìm kiếm thích hợp, xử lý exception từ database và hợp đồng pagination ổn định.

## 6. Path parameter cũng là điểm vào: GET theo ID

Tham số nằm trong URL path thường bị bỏ sót vì nhìn giống một định danh:

```http
GET /api/orders/8c81b9c6-91eb-4c45-9256-f15c66c418b5 HTTP/1.1
Host: shop.example
```

Nếu handler lấy `req.params.orderId` rồi nối vào SQL, rủi ro SQLi vẫn tồn tại. Một cách xử lý với PostgreSQL:

```ts
import { z } from "zod";

const orderIdSchema = z.string().uuid();

export async function getOrderForTenant(
  rawOrderId: unknown,
  verifiedTenantId: string,
) {
  const orderId = orderIdSchema.parse(rawOrderId);

  const result = await pool.query(
    `SELECT id, total, status
     FROM orders
     WHERE id = $1::uuid AND tenant_id = $2`,
    [orderId, verifiedTenantId],
  );

  return result.rows[0] ?? null;
}
```

Ở đây, kiểm tra UUID giúp đảm bảo định dạng đầu vào; bind parameters đảm bảo ID không trở thành cú pháp SQL; điều kiện `tenant_id` giúp ràng buộc phạm vi truy cập. Với mô hình quyền phức tạp, backend còn phải xác nhận người gọi được phép xem đúng đơn hàng đó. Khi tài nguyên không tồn tại hoặc không có quyền, phản hồi theo chính sách tránh tiết lộ sự tồn tại của tài nguyên (thường dùng 404 trong một số thiết kế).

## 7. Các tình huống dễ gây hiểu nhầm

### 7.1. URL encoding không phải SQL escaping

`%27` trong URL có thể được giải mã thành `'`. Thêm các lớp encode ở frontend không loại bỏ nhu cầu bind parameters ở backend. Hãy để parser giao thức xử lý URL theo quy tắc thống nhất; không tự decode nhiều lần, không dùng `encodeURIComponent` làm biện pháp chống SQL injection.

### 7.2. Chỉ dựa vào client-side validation

Một dropdown trên frontend có thể chỉ gửi `sort=newest`, nhưng bất cứ người gọi HTTP nào cũng có thể gửi `sort=...` khác. Backend phải kiểm tra enum và từ chối mọi trường hợp khác. TypeScript type chỉ được kiểm tra ở thời điểm build, không chứng minh dữ liệu HTTP đã đúng kiểu ở runtime.

### 7.3. ORM mặc định an toàn trong mọi trường hợp

ORM thường bind tham số trong các API chuẩn, nhưng một API raw query hoặc phép ghép SQL tự viết vẫn có thể gây injection. Cần xác minh cách thư viện xử lý tham số, identifier và biểu thức động. Một helper `sql` có template tag an toàn chỉ an toàn nếu được dùng đúng API và không phá cơ chế binding bằng các hàm raw/unsafe.

### 7.4. Đã bind SQL thì không cần kiểm tra quyền

Bind parameter bảo vệ **cú pháp câu truy vấn**, không tự chứng minh quyền truy cập. `GET /api/orders/:id` vẫn có thể là BOLA/IDOR nếu backend tìm theo ID mà không giới hạn owner/tenant hoặc kiểm tra role. Không dùng `tenantId`, `userId`, `role` từ GET query để quyết định quyền người gọi.

### 7.5. Một giá trị có thể đi qua nhiều sink

Kết quả tìm kiếm lấy từ SQL có thể được đưa lên HTML, JSON, email template hoặc prompt LLM. Dữ liệu từ database không tự trở thành an toàn để render như HTML. Khi hiển thị trên web, dùng HTML output encoding hoặc `textContent` đúng ngữ cảnh; với LLM, giữ nội dung tìm kiếm là dữ liệu ít tin cậy, không cho nó điều khiển công cụ hoặc quyền ứng dụng.

## 8. Kiểm thử SQL injection qua GET

Kiểm thử nên chạy trên môi trường dành cho phát triển/QA, với dữ liệu giả và tài khoản quyền tối thiểu. Mục tiêu là chứng minh query cấu trúc cố định, các giá trị được bind, và dữ liệu của tenant khác không bị lộ.

| Ca kiểm thử | GET input | Hành vi mong đợi |
| --- | --- | --- |
| Tìm kiếm hợp lệ | `?keyword=book&sort=name&limit=10` | Query được thực hiện với bind parameters; chỉ trả dữ liệu tenant được phép. |
| Chuỗi có dấu nháy | `?keyword=O%27Reilly` | Parser đưa ra `O'Reilly`; không lỗi cú pháp SQL và tìm kiếm như dữ liệu. |
| Chuỗi giống SQLi | `?keyword=%27%20OR%20%271%27%3D%271` | Giá trị vẫn là một pattern được bind; không làm mất điều kiện tenant. |
| Cố chọn cấu trúc ORDER BY | `?keyword=book&sort=price%20DESC` | `sort` không thuộc enum và bị từ chối. |
| Giá trị limit sai | `?keyword=book&limit=100000` | Bị từ chối; không chạy truy vấn ngoài phạm vi. |
| Limit không phải số nguyên | `?keyword=book&limit=2.5` | Bị từ chối. |
| Query parameter lặp | `?keyword=book&sort=name&sort=newest` | Schema/parser xử lý đúng chính sách; không âm thầm lấy giá trị khác nhau giữa các lớp. |
| Array/object ở query | `?keyword[term]=book` nếu parser hỗ trợ dạng nested | `keyword` không đúng kiểu chuỗi nên bị từ chối. |
| Thêm trường tenant | `?keyword=book&tenantId=other` | Schema từ chối field thừa, không dùng để thay phạm vi quyền. |
| ID không phải UUID | `GET /api/orders/not-an-id` | Schema từ chối trước khi truy vấn. |
| ID thuộc tenant khác | `GET /api/orders/{foreign-uuid}` | Không trả bản ghi trái quyền, kể cả ID hợp lệ. |
| Ký tự wildcard | `?keyword=%25` hoặc `?keyword=_` | Không gây SQLi; xác minh chính sách tìm kiếm wildcard/literal. |
| Unicode và decode | Từ khóa Unicode có percent-encoding | Được parse đúng một lần, không thay đổi cú pháp SQL. |
| Dữ liệu lưu rồi dùng lại | Từ khóa được lưu trong lịch sử tìm kiếm | Truy vấn về sau vẫn dùng binding và encode đúng khi render HTML. |
| GET có thông tin nhạy cảm | Session token hoặc mật khẩu trong query string | Từ chối thiết kế hoặc chuyển sang kênh phù hợp; không đưa bí mật vào URL. |

**Không chỉ assert HTTP status.** Unit test có thể dùng mock database driver để xác nhận `queryText` không bị thay đổi khi input biến đổi và `values` chứa đúng các giá trị do client cung cấp. Integration test nên dùng nhiều tenant và dữ liệu thử nghiệm để kiểm tra quyền truy cập thực tế, cùng hành vi của parser với tham số lặp, ký tự Unicode và percent-encoding.

Một test mẫu cho hàm tìm kiếm, sử dụng database fake do bộ kiểm thử cung cấp, có thể xác nhận ý tưởng:

```ts
// Pseudocode kiểm thử: mock pool.query để ghi lại đối số.
const calls: Array<{ sql: string; values: unknown[] }> = [];
pool.query = async (sql: string, values: unknown[]) => {
  calls.push({ sql, values });
  return { rows: [] };
};

await searchProducts(
  { keyword: "' OR '1'='1", sort: "name", limit: "10" },
  "tenant-from-verified-session",
);

expect(calls).toHaveLength(1);
expect(calls[0].sql).toContain("tenant_id = $1");
expect(calls[0].sql).toContain("name ILIKE $2");
expect(calls[0].sql).toContain("ORDER BY name ASC");
expect(calls[0].sql).not.toContain("' OR '1'='1");
expect(calls[0].values[0]).toBe("tenant-from-verified-session");
expect(calls[0].values[1]).toBe("%' OR '1'='1%");
expect(calls[0].values[2]).toBe(10);
```

Đây là *pseudocode* để minh họa ý tưởng; ở dự án thực, nên dependency-inject database client hoặc dùng mock/spies phù hợp với type/runtime thay vì gán lại phương thức `pool.query` trên một kết nối thực.

## 9. Những phòng vệ bổ sung cần có

### Logging, caching và URL có thông tin nhạy cảm

GET URL thường xuất hiện trong lịch sử trình duyệt, access log, hệ thống giám sát, analytics và có thể trong header `Referer` theo chính sách referrer. **Không đặt mật khẩu, API key, session token hoặc thông tin nhạy cảm vào query string**. Khi log request bất thường, dùng request ID, loại lỗi, các trường đã được lọc/giảm độ chi tiết; không ghi toàn bộ dữ liệu bí mật hay stack trace.

GET response cũng có thể được cache ở browser, reverse proxy hoặc CDN. Nếu trả dữ liệu cá nhân, cần cấu hình cache đúng phạm vi quyền (chẳng hạn `Cache-Control: private, no-store` khi phù hợp) và kiểm tra các cache key/vary theo kiến trúc. Lỗi cache không đồng nghĩa SQL injection nhưng có thể làm lộ dữ liệu dù truy vấn đã an toàn.

### Database privileges, error handling và giới hạn tài nguyên

Dùng database account có quyền tối thiểu và tách quyền đọc/ghi theo chức năng khi khả thi. Giới hạn `limit`, timeout query, rate limit, độ dài keyword và tài nguyên tìm kiếm giúp giảm hậu quả khi bị lạm dụng. Không gửi raw SQL exception cho client; mã lỗi nên ổn định, có log nội bộ đủ để chẩn đoán nhưng đã loại thông tin nhạy cảm.

**GET phải được thiết kế như thao tác đọc theo ngữ nghĩa HTTP**, không tận dụng query parameter để chạy hành động thay đổi trạng thái. Tuy nhiên, tính “read-only” của GET là quy tắc giao thức/nghiệp vụ; nó không thay thế phòng chống SQLi nếu backend vẫn ghép dữ liệu thành SQL.

## 10. Checklist khi review một GET endpoint

1. Đã liệt kê tất cả path/query parameters, cookie/header liên quan và xác định trường nào do client kiểm soát chưa?
2. Có validation runtime cho kiểu, độ dài, enum, khoảng số, tham số trùng và field thừa không?
3. Có trường nào được nối vào `SELECT`, `WHERE`, `ORDER BY`, `LIMIT`, bảng/cột hoặc raw SQL không? Nếu có, liệu nó được bind thành **giá trị** hay chọn từ mapping cú pháp do server quản lý?
4. Tất cả giá trị điều kiện có dùng prepared statements của driver/ORM không? Query text có ổn định khi input thay đổi không?
5. Các lựa chọn không thể bind (tên cột, hướng sort, biểu thức động) có allowlist rõ ràng không?
6. Bộ parser có giải mã URL nhất quán và xử lý giá trị array/object/trùng tham số theo hợp đồng không?
7. ID tài nguyên và tenant/user có được xác minh, ràng buộc quyền truy cập bằng nguồn phía server không?
8. Có giới hạn kích thước, phân trang, timeout, rate limit, quyền database và thông báo lỗi an toàn không?
9. URL và log có chứa bí mật không? Cache response cá nhân có được cấu hình đúng mức không?
10. Bộ kiểm thử đã bao gồm input có dấu nháy, ký tự percent-encode, SQL-like text, wildcard, sort sai, limit sai và truy cập trái tenant chưa?

**Nguyên tắc cốt lõi:** GET chỉ là cách vận chuyển dữ liệu đến server. Để chống SQL injection, backend phải giữ **giá trị của client tách khỏi cú pháp SQL**, dùng **binding** cho giá trị và **allowlist/mapping** cho cấu trúc. Validation, authorization và kiểm soát tài nguyên bổ sung khả năng bảo vệ nhưng không thể thay thế cơ chế đó.
