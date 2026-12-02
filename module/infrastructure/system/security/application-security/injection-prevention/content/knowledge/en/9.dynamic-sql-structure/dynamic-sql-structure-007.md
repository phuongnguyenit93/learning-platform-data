# Dynamic LIMIT: giới hạn số dòng SQL an toàn khi giá trị đến từ người dùng

> **Chương:** SQL cấu trúc động  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** Dynamic LIMIT – cách cho phép client chọn số lượng kết quả mà không biến đầu vào thành cú pháp SQL, không mở truy vấn không giới hạn và không tạo lỗi phân quyền hoặc phân trang.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `LIMIT` là gì, và phân biệt **giá trị giới hạn số dòng** với **cấu trúc SQL** do ứng dụng quyết định.
2. Sử dụng **bind parameter/prepared statement** cho giá trị `LIMIT` trong dialect hỗ trợ thay vì nối raw input vào chuỗi SQL.
3. Định nghĩa giá trị mặc định, ngưỡng tối đa, kiểm tra số nguyên, không âm/dương và xử lý `null`, chuỗi rỗng, giá trị quá lớn, đầu vào lặp.
4. Kết hợp `LIMIT` với `ORDER BY` ổn định, `OFFSET` có giới hạn hoặc **keyset/cursor pagination** cho tập dữ liệu lớn.
5. Nhận diện sự khác biệt giữa PostgreSQL, MySQL, SQLite và SQL Server; không sao chép mù quáng cú pháp của một database sang database khác.
6. Thiết kế kiểm thử bảo mật và hiệu năng xác nhận rằng client không thể thay cấu trúc truy vấn, lấy dữ liệu ngoài quyền hoặc gây tải quá mức.

## 1. `LIMIT` là gì và vì sao phải thiết kế cẩn thận?

Trong nhiều hệ quản trị SQL, `LIMIT` giới hạn **số dòng tối đa trả về** của một truy vấn.

```sql
SELECT id, title, created_at
FROM articles
WHERE status = 'published'
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

Ở ví dụ trên, ứng dụng yêu cầu tối đa 20 bài viết, sắp xếp mới nhất trước. Con số 20 được cố định trong câu SQL. Với một API phân trang, người dùng có thể muốn 10, 20 hoặc 50 kết quả/trang; số này vì vậy trở thành **giá trị động**.

```http
GET /api/articles?pageSize=20 HTTP/1.1
Host: example.test
```

Nhưng nếu server nhận `pageSize` từ request rồi ghép nguyên chuỗi nó vào SQL, client có thể ảnh hưởng đến **cú pháp** của truy vấn, không chỉ số lượng dòng. Nếu server cho phép con số rất lớn hoặc cho phép bỏ hoàn toàn giới hạn, một request còn có thể làm quá tải database, application và network.

Do đó, Dynamic LIMIT có hai mục tiêu riêng:

- **An toàn injection:** dữ liệu client chỉ là **giá trị được bind**, không trở thành đoạn SQL.
- **An toàn nghiệp vụ/tài nguyên:** số dòng phải nằm trong chính sách mà server cho phép, không tiết lộ tài nguyên ngoài quyền và không tạo tải không kiểm soát.

`LIMIT` chỉ giới hạn số dòng trả về; **không thay thế** kiểm tra quyền, giới hạn thời gian truy vấn, index, filter hoặc hạn mức request.

## 2. Đừng nối raw LIMIT vào câu SQL

### 2.1. Mẫu dễ mắc lỗi

```js
// Không an toàn: pageSize là chuỗi do client gửi.
const pageSize = req.query.pageSize;

const sql =
  "SELECT id, title FROM articles ORDER BY created_at DESC LIMIT " +
  pageSize;

const result = await db.query(sql);
```

Một client bình thường có thể gửi `20`, nhưng ứng dụng chưa chứng minh rằng `pageSize` **chỉ có một số nguyên hợp lệ**. Giá trị không mong muốn có thể làm thay đổi hoặc làm hỏng cú pháp SQL. Việc code “thường chạy đúng” với một form có dropdown không ngăn người gửi HTTP request trực tiếp.

Cũng không nên xem việc dùng `encodeURIComponent`, Base64, blacklist từ khóa hoặc che giấu route là cách bảo vệ `LIMIT`: các lớp giải mã có thể đưa nội dung trở lại trước khi SQL được thực thi.

### 2.2. Tham số hóa giá trị LIMIT

Trong **PostgreSQL** với thư viện Node.js `pg`, có thể đặt placeholder tại vị trí giá trị `LIMIT`:

```js
const result = await db.query(
  "SELECT id, title FROM articles " +
    "WHERE status = $1 " +
    "ORDER BY created_at DESC, id DESC " +
    "LIMIT $2::integer",
  ["published", validatedPageSize]
);
```

`$2` được bind như một giá trị. `::integer` làm rõ kiểu được mong đợi trong PostgreSQL; cách cast này là cú pháp dành riêng cho PostgreSQL. `validatedPageSize` vẫn phải là số nguyên trong giới hạn của API.

**Bất biến an toàn:** khi client thay `pageSize` từ 10 sang 30, phần **cấu trúc SQL** vẫn như cũ; chỉ giá trị tham số thay đổi.

Việc bind giá trị bảo vệ ranh giới cú pháp, nhưng nó **không tự giới hạn** giá trị 30 thành một con số hợp lý. Server phải đặt ngưỡng trước khi chạy truy vấn.

## 3. Vì sao LIMIT vừa là giá trị vừa xuất hiện trong cấu trúc SQL?

Câu SQL chứa **keyword** `LIMIT`, nhưng đối số của nó là một **biểu thức số**. Trong các dialect cho phép bind biểu thức ở vị trí này, bạn có thể parameterize chính con số.

Điều này khác với tên cột hoặc hướng sắp xếp:

| Thành phần | Có thể bind như giá trị thông thường? | Cách triển khai |
|---|---|---|
| `WHERE user_id = ...` | Có | Placeholder cho ID. |
| `LIMIT ...` trong PostgreSQL | Có | Placeholder cho số dòng đã validate. |
| `OFFSET ...` trong PostgreSQL | Có | Placeholder cho độ lệch đã validate. |
| `ORDER BY tên_cột` | Không thay identifier bằng bind value | Ánh xạ lựa chọn sang tên cột/biểu thức cố định. |
| `ASC` hoặc `DESC` | Không dùng bind value để thay keyword | Enum và chọn đoạn SQL hard-code. |
| Tên bảng hoặc schema | Không | Allowlist/mapping server-side hoặc câu SQL riêng. |
| Một đoạn `WHERE` bất kỳ | Không | Dựng từ điều kiện cố định; bind từng giá trị. |

Chẳng hạn:

```js
// Không có ý nghĩa "sort theo tên cột client chọn" như mong đợi.
await db.query(
  "SELECT id FROM orders ORDER BY $1 LIMIT $2",
  [req.query.sortColumn, validatedPageSize]
);
```

Trong PostgreSQL, `$1` ở `ORDER BY` là **một giá trị biểu thức**, không phải tên cột động. Nó có thể tạo thứ tự không hữu ích, thay vì sort theo column. Muốn chọn cột, phải dùng **allowlist của những biểu thức do ứng dụng định nghĩa**.

Ngược lại, `LIMIT $2` ở dialect hỗ trợ là một cách bind giá trị hợp lệ. Vì thế, không nên suy luận rằng “mọi thứ sau keyword SQL đều không bind được”, cũng không nên suy luận “mọi vị trí trong SQL đều bind được”. **Đọc tài liệu dialect và API driver** là điều bắt buộc khi triển khai.

## 4. Định nghĩa hợp đồng đầu vào cho page size

Một endpoint thông thường có thể chọn:

- `pageSize` **mặc định 20** nếu client không cung cấp.
- Giá trị hợp lệ từ **1 đến 100**.
- Chỉ chấp nhận **số nguyên**, không nhận số âm, phân số, chuỗi không phải số, `NaN` hoặc `Infinity`.
- Đối với JSON body, nhận đúng kiểu JSON number nếu hợp đồng quy định number.
- Đối với HTTP query string, quy định rõ cách parse từ **chuỗi thập phân** sang số; không ép kiểu mơ hồ.
- Từ chối nhiều giá trị `pageSize` trong cùng request nếu API chỉ hỗ trợ một giá trị.

Các ngưỡng 20/100 là **ví dụ chính sách ứng dụng**, không phải chuẩn bảo mật áp dụng cho mọi hệ thống.

### Bảng ca biên

| Input `pageSize` | Chính sách ví dụ | Lý do |
|---|---|---|
| Không có field | Dùng 20 | Mặc định được server định nghĩa. |
| `"10"` trong query string | Chấp nhận, chuyển thành 10 | Đúng format và khoảng. |
| `"010"` | Từ chối theo hợp đồng chặt | Tránh nhiều biểu diễn không cần thiết. |
| `"0"` | Từ chối | API này yêu cầu ít nhất 1 dòng. |
| `"-1"` | Từ chối | Số âm không hợp lệ. |
| `"10.5"` | Từ chối | Không phải số nguyên. |
| `"1e2"` | Từ chối | Hợp đồng query chỉ nhận chữ số thập phân thông thường. |
| `"101"` | Từ chối | Vượt ngưỡng 100. |
| `""` hoặc khoảng trắng | Từ chối | Không tự biến chuỗi rỗng thành 0. |
| `"20"` lặp hai lần | Từ chối | Không cho parser chọn ngẫu nhiên giá trị đầu/cuối. |
| `null` trong JSON | Từ chối trừ khi được quy định | Không hiểu `null` là “unlimited”. |
| `true` trong JSON | Từ chối | Boolean không phải số nguyên. |

Không dùng trực tiếp `Number(raw)` hay `parseInt(raw, 10)` rồi tin kết quả:

```js
Number("");           // 0
Number(" 20 ");       // 20
parseInt("20items", 10); // 20
```

Những phép chuyển đổi trên có thể chấp nhận cả chuỗi ngoài hợp đồng. `Number` cũng có thể cho `Infinity` hoặc mất độ chính xác ở số quá lớn. Nên kiểm tra **cú pháp toàn bộ chuỗi trước** rồi mới chuyển sang số, và kiểm tra tiếp khoảng hợp lệ.

### Hàm parse query string nghiêm ngặt

```ts
function parsePageSize(raw: unknown): number {
  if (raw === undefined) return 20;

  // req.query có thể là string, array, object tùy parser.
  if (typeof raw !== "string") {
    throw new Error("pageSize must occur exactly once");
  }

  // Chỉ 1-3 chữ số, chữ số đầu không là 0.
  if (!/^[1-9][0-9]{0,2}$/.test(raw)) {
    throw new Error("Invalid pageSize format");
  }

  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value > 100) {
    throw new Error("pageSize is outside 1..100");
  }

  return value;
}
```

Hàm này yêu cầu chỉ nhận query string chuẩn hóa theo hợp đồng riêng của API. Đối với JSON body, nên dùng runtime schema `z.number().int().min(1).max(100)` thay vì chấp nhận string rồi ép kiểu ngầm. Nếu doanh nghiệp muốn hỗ trợ `0` để chỉ đếm dữ liệu, đó phải là **tính năng được quy định rõ**, không tự phát sinh từ cách parser diễn giải chuỗi rỗng.

## 5. Ví dụ endpoint TypeScript + Express + PostgreSQL

Giả sử API liệt kê đơn hàng trong tenant đã xác thực. Client chỉ được chọn `pageSize`, `offset` và `status` thông qua query string; tenant không phải giá trị được client tự quyết định.

### 5.1. Schema cho tham số query

```ts
import express from "express";
import { z } from "zod";
import { Pool } from "pg";

const app = express();
const db = new Pool();

const pageSizeParam = z.string()
  .regex(/^[1-9][0-9]{0,2}$/)
  .transform(Number)
  .refine((n) => Number.isSafeInteger(n) && n <= 100);

const offsetParam = z.string()
  .regex(/^(0|[1-9][0-9]{0,4})$/)
  .transform(Number)
  .refine((n) => Number.isSafeInteger(n) && n <= 10000);

const listOrdersQuery = z.object({
  pageSize: pageSizeParam.optional(),
  offset: offsetParam.optional(),
  status: z.enum(["open", "closed"]).optional(),
}).strict();

type AuthContext = {
  tenantId: string;
  permissions: string[];
};
```

`status` là enum; `offset` được giới hạn riêng vì chi phí phân trang bằng OFFSET có thể lớn. Với `req.query` có key trùng, tùy query parser Express, kết quả có thể là array; schema yêu cầu string/enum nên từ chối dạng đó. Nếu môi trường dùng proxy/parser thay đổi cách giữ key trùng, cần kiểm tra chính sách nhất quán ở tầng nhận HTTP.

### 5.2. Route sử dụng bind parameters

```ts
app.get("/api/orders", async (req, res, next) => {
  // Middleware xác thực thực tế phải điền giá trị này
  // chỉ sau khi xác minh session/token và quyền tenant.
  const auth = res.locals.auth as AuthContext | undefined;

  if (!auth) {
    return res.status(401).json({ error: "Unauthenticated" });
  }

  const parsed = listOrdersQuery.safeParse(req.query);
  if (!parsed.success) {
    return res.status(400).json({ error: "Invalid query" });
  }

  const pageSize = parsed.data.pageSize ?? 20;
  const offset = parsed.data.offset ?? 0;
  const status = parsed.data.status ?? "open";

  // Chỉ người có quyền phù hợp mới được xem đơn đã đóng.
  if (
    status === "closed" &&
    !auth.permissions.includes("orders:closed:read")
  ) {
    return res.status(403).json({ error: "Forbidden" });
  }

  try {
    const result = await db.query(
      "SELECT id, status, created_at " +
        "FROM orders " +
        "WHERE tenant_id = $1 AND status = $2 " +
        "ORDER BY created_at DESC, id DESC " +
        "LIMIT $3::integer OFFSET $4::integer",
      [auth.tenantId, status, pageSize, offset]
    );

    return res.json({
      items: result.rows,
      pageSize,
      offset,
    });
  } catch (error) {
    return next(error);
  }
});
```

**Phân tích an toàn:**

1. Câu SQL luôn chứa `LIMIT $3::integer` và `OFFSET $4::integer`; client không được gửi đoạn cú pháp SQL.
2. Giá trị `pageSize` và `offset` được chuyển đổi theo schema chặt, có giới hạn trước khi bind.
3. `tenant_id = $1` giới hạn kết quả trong tenant của người dùng đã xác thực; `status` không được phép vượt quyền nghiệp vụ.
4. `ORDER BY created_at DESC, id DESC` cho thứ tự xác định khi nhiều bản ghi có cùng thời gian tạo. `id` cần là khóa duy nhất để làm tie-breaker.
5. Response chỉ trả trường được truy vấn, tránh vô tình trả các cột nhạy cảm qua `SELECT *`.
6. Error handler, cơ chế xác thực, kết nối DB và kiểm soát quyền thực tế là phần phải triển khai riêng; code minh họa không phải ứng dụng hoàn chỉnh.

**Lưu ý:** kiểm tra `tenantId` từ middleware chỉ có ý nghĩa khi nó đã được xác minh. Nếu hỗ trợ người dùng đổi tenant đang hoạt động, phải kiểm tra thành viên/quyền với tenant được chọn; không lấy `tenantId` tự khai từ query mà dùng như bằng chứng sở hữu.

## 6. LIMIT động giữa các hệ quản trị SQL

Các database không dùng một cú pháp giống nhau cho giới hạn số dòng.

| Hệ quản trị | Ví dụ tham số hóa thường gặp | Ghi chú |
|---|---|---|
| **PostgreSQL** | `LIMIT $1 OFFSET $2` | Driver như `pg` hỗ trợ bind giá trị; có thể ép kiểu `::integer` khi cần. |
| **MySQL** | `LIMIT ? OFFSET ?` | Sử dụng API prepared statement thực sự của driver hỗ trợ placeholder tại `LIMIT`; xác minh mode và version. |
| **SQLite** | `LIMIT ? OFFSET ?` | Bind số nguyên qua API chuẩn của thư viện SQLite. |
| **SQL Server** | `ORDER BY created_at DESC OFFSET @offset ROWS FETCH NEXT @pageSize ROWS ONLY` | Sử dụng tham số của driver; cần `ORDER BY` cho cú pháp `OFFSET/FETCH`. Có thể dùng `TOP (@pageSize)` cho trường hợp phù hợp. |

Với SQL Server, ví dụ câu SQL:

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = @tenantId
ORDER BY created_at DESC, id DESC
OFFSET @offset ROWS
FETCH NEXT @pageSize ROWS ONLY;
```

`@tenantId`, `@offset` và `@pageSize` phải được **bind bằng API driver** của SQL Server; không tự thay chuỗi bằng phép nối từ request.

Với MySQL:

```sql
SELECT id, title
FROM articles
WHERE status = ?
ORDER BY created_at DESC, id DESC
LIMIT ? OFFSET ?;
```

Số lượng placeholder và thứ tự giá trị phải khớp với API driver và chế độ prepared statement đang sử dụng. **Không** chép cú pháp `$1` của PostgreSQL sang MySQL; cũng không cho rằng mọi ORM hỗ trợ cùng cách bind trong mọi dialect.

Nếu một môi trường thật sự **không hỗ trợ** bind trực tiếp tại vị trí giới hạn, giải pháp an toàn là validate nghiêm ngặt thành số nguyên trong khoảng rồi để code dựng từ số đã được kiểm soát, hoặc chọn giữa các truy vấn cố định theo thiết kế. Tuy nhiên nên **ưu tiên API bind** khi dialect/driver hỗ trợ và không sử dụng raw chuỗi input trong SQL.

## 7. Giá trị đặc biệt: NULL, ALL, số âm và LIMIT 0

Cách database xử lý các giá trị đặc biệt có thể khác nhau. Đặc biệt với **PostgreSQL**:

- `LIMIT ALL` có nghĩa không áp dụng giới hạn số dòng do mệnh đề `LIMIT`.
- `LIMIT NULL` có ngữ nghĩa tương tự không giới hạn theo đặc tả PostgreSQL.
- `LIMIT 0` trả về tối đa 0 dòng.
- Một giá trị `LIMIT` âm không phải giá trị số dòng hợp lệ và thường bị từ chối.

**Đây là lý do không được cho input `null` đồng nghĩa với “để trống” khi đưa vào bind parameter** nếu ứng dụng yêu cầu tối đa 100 dòng. Trong PostgreSQL, bind `NULL` cho `LIMIT` có thể dẫn đến truy vấn không giới hạn.

Ví dụ chống sai lầm:

```ts
// KHÔNG NÊN: null ở đây không phải "lấy 20 dòng".
const pageSize = req.body.pageSize ?? null;

await db.query(
  "SELECT id FROM articles ORDER BY id DESC LIMIT $1",
  [pageSize]
);
```

Thay bằng hợp đồng rõ ràng:

```ts
const pageSize = rawPageSize === undefined
  ? 20
  : validatePositivePageSize(rawPageSize);

await db.query(
  "SELECT id FROM articles ORDER BY id DESC LIMIT $1::integer",
  [pageSize]
);
```

Trong ví dụ, `validatePositivePageSize` phải trả số nguyên từ 1 đến ngưỡng tối đa, hoặc ném lỗi nếu raw input là null/chuỗi sai. Với batch job nội bộ thực sự cần lấy toàn bộ dữ liệu, hãy thiết kế luồng riêng có quyền rõ ràng, streaming hoặc chia lô; không để client tự gửi sentinel `"all"` để bỏ giới hạn.

## 8. Vì sao LIMIT cần ORDER BY ổn định?

Không có `ORDER BY`, SQL **không bảo đảm thứ tự các dòng**. Hai lần gọi `LIMIT 20` có thể nhận các tập con không giống nhau khi kế hoạch truy vấn, dữ liệu hoặc chỉ mục thay đổi.

```sql
-- Không bảo đảm "20 bài mới nhất".
SELECT id, title FROM articles LIMIT 20;
```

Muốn trả bài mới nhất, hãy ghi rõ:

```sql
SELECT id, title, created_at
FROM articles
WHERE status = 'published'
ORDER BY created_at DESC, id DESC
LIMIT $1::integer;
```

`id` là tie-breaker để phân biệt các bản ghi có cùng `created_at`. Nếu `created_at` cho phép `NULL`, cần định nghĩa thứ tự `NULLS FIRST` / `NULLS LAST` theo dialect và nghiệp vụ. Nếu sort dựa vào cột không ổn định (ví dụ score thay đổi), tập dữ liệu giữa các trang có thể dịch chuyển ngay cả khi query đã parameterized.

**Kết luận quan trọng:** bind `LIMIT` chống injection ở vị trí giá trị; `ORDER BY` xác định ý nghĩa của “dòng đầu tiên”. Hai vấn đề này độc lập nhưng đều cần đúng để API phân trang đáng tin.

## 9. LIMIT + OFFSET: đơn giản nhưng có chi phí

Một API phân trang theo số trang thường dùng:

```sql
SELECT id, title, created_at
FROM articles
WHERE status = $1
ORDER BY created_at DESC, id DESC
LIMIT $2::integer OFFSET $3::integer;
```

Nếu `pageSize = 20` và `offset = 40`, người dùng nhận các dòng ở vị trí từ 41 đến 60 trong thứ tự truy vấn tại thời điểm chạy (tính theo cách đánh số người dùng, không phải cú pháp SQL).

### 9.1. Các lỗi thường gặp

- **Không giới hạn `OFFSET`:** `offset` rất lớn có thể khiến database phải duyệt/bỏ qua nhiều dòng trước khi trả trang nhỏ.
- **Tự tính offset bằng số không an toàn:** `(page - 1) * pageSize` có thể vượt giới hạn số nguyên hoặc tạo số âm nếu đầu vào không được kiểm tra.
- **Thiếu thứ tự ổn định:** trang 1 và trang 2 có thể trùng/thiếu bản ghi ngoài dự kiến.
- **Dữ liệu thay đổi giữa các request:** thêm hoặc xóa bản ghi có thể làm vị trí của các dòng dịch chuyển, khiến phân trang OFFSET bị trùng hoặc bỏ sót bản ghi.
- **Cho phép pageSize cực lớn:** vừa tăng tải DB và truyền mạng, vừa làm khó việc kiểm soát thời gian phản hồi.

### 9.2. Tính offset từ số trang

```ts
function calculateOffset(page: number, pageSize: number): number {
  if (!Number.isSafeInteger(page) || page < 1 || page > 500) {
    throw new Error("Invalid page number");
  }
  if (!Number.isSafeInteger(pageSize) ||
      pageSize < 1 || pageSize > 100) {
    throw new Error("Invalid page size");
  }

  const offset = (page - 1) * pageSize;

  if (!Number.isSafeInteger(offset) || offset > 10000) {
    throw new Error("Offset exceeds policy limit");
  }

  return offset;
}
```

`500` và `10000` chỉ là ví dụ. Việc hạn chế offset phụ thuộc dữ liệu, SLA, index và chi phí query thực tế.

### 9.3. Tìm xem còn trang sau hay không

Một cách thông dụng là lấy nhiều hơn nhu cầu **một dòng** rồi chỉ trả `pageSize` dòng:

```ts
const fetchSize = pageSize + 1; // Server nội bộ chủ động lấy thêm 1.
const result = await db.query(
  "SELECT id, created_at FROM articles " +
    "WHERE status = $1 " +
    "ORDER BY created_at DESC, id DESC " +
    "LIMIT $2::integer OFFSET $3::integer",
  ["published", fetchSize, offset]
);

const hasNextPage = result.rows.length > pageSize;
const items = result.rows.slice(0, pageSize);
```

Kỹ thuật này không yêu cầu `COUNT(*)` ở mọi request, nhưng vẫn chịu hạn chế của OFFSET khi dữ liệu thay đổi giữa các lần gọi. Nó cũng phải được giới hạn theo chính sách server: client không được tùy ý yêu cầu hàng triệu dòng.

## 10. Keyset/cursor pagination: lựa chọn cho dữ liệu lớn

Khi người dùng cuộn liên tục qua nhiều trang, **keyset pagination** thường phù hợp hơn OFFSET sâu. Thay vì “bỏ qua 100.000 dòng”, truy vấn yêu cầu “lấy các bản ghi **sau** vị trí cuối cùng đã xem” dựa trên khóa sắp xếp.

Giả sử thứ tự là:

```sql
ORDER BY created_at DESC, id DESC
```

Nếu dòng cuối trang trước có `created_at = 2026-11-30T07:00:00Z` và `id = uuid-cursor`, trang tiếp có thể dùng PostgreSQL tuple comparison:

```sql
SELECT id, title, created_at
FROM articles
WHERE tenant_id = $1
  AND (created_at, id) < ($2::timestamptz, $3::uuid)
ORDER BY created_at DESC, id DESC
LIMIT $4::integer;
```

Hai tham số `$2` và `$3` là giá trị vị trí cursor; `$4` vẫn là page size bind. Với lần gọi **đầu tiên**, ứng dụng chọn truy vấn cố định không có điều kiện cursor. Với lần gọi tiếp theo, ứng dụng thêm điều kiện **cố định** này và bind những giá trị được parse/validate.

Điều kiện so sánh bộ `(created_at, id) < (...)` tương ứng với việc đi xuống trong thứ tự **DESC/DESC**, với giả định hai trường không `NULL` và kiểu dữ liệu có quan hệ thứ tự phù hợp. Nếu sort có nhiều cột theo hướng khác nhau, điều kiện keyset cần thiết kế khác; không sao chép biểu thức trên cho mọi kiểu sort.

### Keyset không phải lời giải tuyệt đối

- Cursor phải có **schema/kiểu** hợp lệ; không cho client gửi nguyên đoạn SQL.
- Cursor nên ràng buộc với **sort/filter/tenant**, chẳng hạn bằng token có xác thực HMAC hoặc trạng thái lưu phía server, nếu ứng dụng không muốn client tự thay đổi vị trí.
- Chữ ký/HMAC của cursor giúp bảo đảm tính toàn vẹn token, nhưng **không thay authorization** trên từng tài nguyên.
- Chỉ mục kết hợp như `(tenant_id, created_at DESC, id DESC)` có thể quan trọng tùy điều kiện thực tế; cần đo kế hoạch query để xác nhận.
- Dữ liệu cập nhật/xóa trong lúc người dùng phân trang vẫn có thể làm thay đổi kết quả. Nếu cần snapshot nhất quán, phải thiết kế cơ chế snapshot/transaction hoặc versioning theo nghiệp vụ.

Keyset thường giúp giảm chi phí so với OFFSET rất sâu, nhưng không làm mọi truy vấn nhanh tự động; nó vẫn phụ thuộc filter, index và mức độ cập nhật dữ liệu.

## 11. Dynamic LIMIT và dynamic ORDER BY thường xuất hiện cùng nhau

Khi API hỗ trợ sort, không được làm mất ranh giới cú pháp SQL:

```js
// KHÔNG AN TOÀN: sort là đoạn SQL client tự gửi.
const sql =
  "SELECT id FROM articles ORDER BY " + req.query.sort +
  " LIMIT " + req.query.pageSize;
```

Đặt `LIMIT` đã bind nhưng `ORDER BY` vẫn ghép trực tiếp raw input **chưa đủ**.

Sử dụng mapping cố định:

```ts
const ORDER_BY = {
  newest: "created_at DESC, id DESC",
  oldest: "created_at ASC, id ASC",
  title: "title ASC, id ASC",
} as const;

type SortMode = keyof typeof ORDER_BY;

function parseSortMode(raw: unknown): SortMode {
  if (raw === "newest" || raw === "oldest" || raw === "title") {
    return raw;
  }
  throw new Error("Unsupported sort mode");
}

const orderBy = ORDER_BY[parseSortMode(req.query.sort ?? "newest")];

const sql =
  "SELECT id, title FROM articles " +
  "WHERE status = $1 ORDER BY " + orderBy +
  " LIMIT $2::integer";

const result = await db.query(sql, [
  "published",
  validatedPageSize
]);
```

Ở đây, đoạn `orderBy` **chỉ được chọn từ ba chuỗi SQL do developer định nghĩa**, còn `validatedPageSize` được bind. Nếu cho phép chọn thêm bảng, cột hay toán tử, phải thiết kế allowlist tương tự hoặc các câu query riêng.

Một tiêu chí đánh giá: **phần nào có thể thay đổi cấu trúc SQL thì phần đó phải xuất phát từ lựa chọn cố định của ứng dụng, không phải nguyên văn input**.

## 12. Hiệu năng và an toàn dữ liệu: LIMIT không phải rào chắn toàn năng

Một truy vấn có `LIMIT 20` không nhất thiết chỉ đọc hoặc tính toán 20 dòng từ database. Tùy điều kiện, JOIN, filter, sort, aggregate và kế hoạch thực thi, database có thể cần xử lý nhiều bản ghi trước khi đưa ra 20 dòng cuối.

```sql
SELECT customer_id, SUM(amount_cents) AS total_cents
FROM transactions
WHERE tenant_id = $1
GROUP BY customer_id
ORDER BY total_cents DESC
LIMIT $2::integer;
```

Để tìm những khách hàng có tổng giao dịch cao nhất, engine có thể phải đọc và tổng hợp nhiều giao dịch trước khi áp dụng giới hạn kết quả. Do đó cần:

- Kiểm tra **query plan** và index theo trường lọc/thứ tự hay dùng.
- Đặt **query timeout/statement timeout** phù hợp ở driver hoặc DB.
- Giới hạn độ phức tạp filter, số mục trong danh sách, tần suất request và kích thước response.
- Tránh cho client chọn những JOIN, bảng, biểu thức hoặc điều kiện tùy ý.
- Cân nhắc **keyset pagination**, caching hoặc công việc nền do hệ thống quản lý đối với truy vấn nặng.
- Hạn chế các cột được trả về và luôn ràng buộc quyền theo user/tenant.

### Không nhầm giới hạn số dòng với giới hạn quyền

```sql
-- Đã giới hạn dòng nhưng vẫn không có điều kiện quyền.
SELECT id, customer_email
FROM orders
ORDER BY created_at DESC
LIMIT $1;
```

Query này có thể trả một vài đơn hàng của người dùng khác. **`LIMIT` không kiểm tra authorization**. Cần thêm điều kiện quyền hoặc cơ chế bảo vệ dữ liệu phù hợp, ví dụ:

```sql
SELECT id, customer_email
FROM orders
WHERE tenant_id = $1
ORDER BY created_at DESC, id DESC
LIMIT $2::integer;
```

`tenant_id = $1` chỉ hữu ích khi giá trị tenant được lấy từ ngữ cảnh đã được xác minh và quyền của người gọi đã được kiểm tra.

## 13. Những lỗi thường gặp khi triển khai Dynamic LIMIT

### 13.1. Tin giá trị đã được chọn ở frontend

Một dropdown chỉ có lựa chọn 10, 20 và 50 không ngăn client gửi `1000000` hoặc chuỗi không phải số. Validation và giới hạn phải nằm phía server.

### 13.2. Coi parseInt là đủ

`parseInt("10extra", 10)` trả 10. Nếu hợp đồng chỉ cho phép chữ số thập phân, đây là việc chấp nhận chuỗi không hợp lệ. Validate toàn bộ chuỗi, rồi mới chuyển sang number.

### 13.3. Dùng NULL làm giá trị mặc định

Trong PostgreSQL, `LIMIT NULL` là không giới hạn; nếu API yêu cầu tối đa 100 dòng thì phải bảo đảm giá trị bind **không được null**.

### 13.4. Cho phép sentinel “all” qua API công khai

Biến thể `pageSize=all` có thể làm một request lấy toàn bộ bảng. Nếu cần export, hãy thiết kế luồng export có quyền riêng, chia lô, quota, kiểm soát thời gian và cơ chế truyền dữ liệu phù hợp.

### 13.5. Bind LIMIT nhưng ghép ORDER BY

`LIMIT $1` không ngăn SQL injection ở `ORDER BY ` nếu sort được nối trực tiếp từ client. Phải review **toàn bộ câu query**.

### 13.6. Không kiểm tra kiểu ở runtime

Trong TypeScript, `req.query.pageSize as number` không chuyển query string thành số và không validate runtime. Type assertion chỉ thay đổi cách compiler hiểu giá trị.

### 13.7. Tự áp dụng một kiểu SQL cho mọi database

`LIMIT $1` là cú pháp phù hợp với PostgreSQL, không phải mẫu dùng chung cho SQL Server. Hãy kiểm tra dialect, thư viện driver, ORM và cách placeholder được bind.

### 13.8. Dựa vào LIMIT để giải quyết DoS

Một `LIMIT` nhỏ không bảo đảm truy vấn nhẹ nếu JOIN/aggregate/filter tốn kém. Cần giám sát, timeout, index và giới hạn độ phức tạp theo nghiệp vụ.

## 14. Kiểm thử Dynamic LIMIT

Kiểm thử nên xác nhận **cấu trúc query**, **ngữ nghĩa kết quả**, **giới hạn tài nguyên** và **phân quyền**.

| Trường hợp | Input hoặc điều kiện | Kỳ vọng |
|---|---|---|
| Mặc định | Không gửi `pageSize` | Dùng giới hạn mặc định (ví dụ 20). |
| Giá trị min/max | `1` và `100` | Được chấp nhận, số dòng không vượt giới hạn. |
| Giá trị vượt max | `101`, `1000000` | Từ chối có kiểm soát. |
| Số âm hoặc 0 | `-1`, `0` | Từ chối theo hợp đồng API. |
| Chuỗi lẫn ký tự | `20extra`, `20.5`, `1e2` | Không ép kiểu lỏng, từ chối. |
| Chuỗi rỗng/space | `""`, `" 20 "` | Theo hợp đồng chặt, từ chối. |
| Query key trùng | `pageSize=10&pageSize=50` | Không có khác biệt parser; từ chối giá trị không đơn nhất. |
| Giá trị null | JSON `null` hoặc trạng thái null trong code | Không trở thành `LIMIT NULL` làm truy vấn không giới hạn. |
| Mẫu giống SQL | Chuỗi chứa keyword hoặc mệnh đề SQL | Không thay đổi cấu trúc query; validation từ chối. |
| Giá trị bind đúng | Đổi 10 sang 30 | Query text giữ cấu trúc; chỉ tham số limit đổi. |
| Sort hợp lệ | `newest`, `oldest`, `title` | Chỉ chọn expression từ allowlist. |
| Sort ngoài danh sách | Tên cột hoặc đoạn SQL tự do | Bị từ chối, không được ghép vào query. |
| Không có ORDER BY | Review truy vấn giới hạn dòng | Phát hiện endpoint không bảo đảm thứ tự. |
| Trùng sort key | Nhiều dòng có cùng timestamp | Tie-breaker ID tạo thứ tự xác định tại cùng snapshot. |
| OFFSET sâu | Offset vượt giới hạn | Bị từ chối hoặc chuyển sang chính sách pagination khác. |
| Truy cập tenant khác | Người dùng biết ID/tenant của người khác | Không nhận dữ liệu ngoài quyền dù `LIMIT` nhỏ. |
| Query tốn tài nguyên | JOIN, aggregate hoặc wildcard search | Timeout, query plan và quota phù hợp. |
| Keyset cursor bị sửa | Token sai hoặc không khớp filter/tenant | Bị từ chối theo chính sách cursor, không vượt authorization. |

### Unit test cho hàm parsePageSize

```ts
// Ví dụ phác thảo với test runner bất kỳ.
const valid = [
  [undefined, 20],
  ["1", 1],
  ["20", 20],
  ["100", 100],
] as const;

for (const [input, expected] of valid) {
  if (parsePageSize(input) !== expected) {
    throw new Error("Unexpected pageSize");
  }
}

const invalid: unknown[] = [
  "", "0", "-1", "1.5", "1e2", "020",
  "101", "99999", "20items", null, true,
  ["10", "50"], { value: "20" },
];

for (const input of invalid) {
  let rejected = false;
  try {
    parsePageSize(input);
  } catch {
    rejected = true;
  }
  if (!rejected) throw new Error("Expected input to be rejected");
}
```

### Integration test trên database

Bên cạnh unit test validator, hãy test endpoint thật:

1. Gửi các giá trị `pageSize` qua HTTP để xác minh framework và parser xử lý key trùng, null và chuỗi.
2. Instrument query trong môi trường test để kiểm tra **SQL text** không chứa input và driver nhận bind parameter cho `LIMIT`.
3. Dùng bộ dữ liệu có nhiều bản ghi cùng `created_at` để test thứ tự phụ `id`.
4. Đảm bảo endpoint không trả dữ liệu của tenant khác khi page size lớn nhất.
5. Kiểm tra response/side effect và giám sát tài nguyên với offset sâu, filter phức tạp.
6. Khi dùng nhiều dialect, chạy test riêng với chính driver/database được triển khai; không chỉ dùng mock.

Không log payload hay bind parameters nhạy cảm ra production để phục vụ test. Thông báo lỗi cho client nên đủ để sửa query, nhưng không tiết lộ câu SQL nội bộ, stack trace hoặc dữ liệu người khác.

## 15. Tình huống thực hành: API lịch sử giao dịch

Ứng dụng có endpoint:

```http
GET /api/transactions?pageSize=5000&sort=latest&offset=200000 HTTP/1.1
Host: example.test
```

Backend hiện tại:

```js
const sql =
  "SELECT * FROM transactions " +
  "WHERE account_id = '" + req.query.accountId + "' " +
  "ORDER BY " + req.query.sort +
  " LIMIT " + req.query.pageSize +
  " OFFSET " + req.query.offset;

const results = await db.query(sql);
```

**Hãy phân tích và thiết kế lại:**

1. Những giá trị nào đang bị ghép trực tiếp vào SQL?
2. `LIMIT` và `OFFSET` nên được truyền thế nào nếu dùng PostgreSQL?
3. Vì sao không thể bind `sort` như một tên cột?
4. Nếu chỉ cho phép tối đa 100 dòng/trang và offset 10.000, request hiện tại phải được xử lý ra sao?
5. `accountId` phải đến từ đâu và được kiểm tra quyền thế nào?
6. Nếu người dùng muốn xem lịch sử nhiều năm và offset rất sâu, nên đề xuất cơ chế nào?
7. Truy vấn có `LIMIT 100` nhưng chứa `SELECT *` và thiếu index có thể vẫn gặp rủi ro gì?

**Hướng giải:** xác minh danh tính và quyền với account; dựng SQL cố định có `WHERE account_id = $1`, `LIMIT $2`, `OFFSET $3` và bind tham số sau khi validate. `sort` phải là một enum ánh xạ sang những biểu thức `ORDER BY` do server định nghĩa, thêm khóa phụ duy nhất để ổn định. Từ chối số dòng/offset vượt ngưỡng theo chính sách. Nếu cần duyệt dữ liệu lớn, xem xét keyset pagination hoặc quy trình export giới hạn riêng. Chọn các cột cần trả về, thiết kế index, timeout và quota phù hợp.

## 16. Checklist code review

- [ ] Input `pageSize` chỉ nhận một giá trị, đúng kiểu và đúng định dạng theo nguồn HTTP.
- [ ] Có default và max server-side; không cho `null`/sentinel “all” vô tình tạo truy vấn không giới hạn.
- [ ] Trong dialect hỗ trợ, `LIMIT` được bind như value thay vì ghép raw input vào SQL.
- [ ] `OFFSET` cũng được bind, giới hạn và kiểm tra phép tính nếu được suy ra từ số trang.
- [ ] `ORDER BY` chọn từ allowlist; không đưa tên cột hoặc hướng sort của client trực tiếp vào câu SQL.
- [ ] Thứ tự có tie-breaker duy nhất và chính sách xử lý `NULL` khi cần.
- [ ] Pagination có tính đến dữ liệu thay đổi giữa các trang; cân nhắc keyset cho offset sâu.
- [ ] Cursor được kiểm tra kiểu, phạm vi/filter/tenant và tính toàn vẹn nếu cần; không chứa SQL tự do.
- [ ] Query luôn giới hạn theo quyền người dùng, tenant và tài nguyên; `LIMIT` không thay authorization.
- [ ] Có index, timeout, rate limit/quota và giới hạn độ phức tạp truy vấn thích hợp.
- [ ] ORM/query builder/stored procedure không lén ghép raw giá trị LIMIT hoặc sort.
- [ ] Test bao gồm sai kiểu, giá trị biên, null, key trùng, large offset, sort tùy ý và cross-tenant access.
- [ ] Kết quả khi được đưa sang HTML, template hoặc AI tool tiếp tục được bảo vệ theo ngữ cảnh mới.

## Ghi nhớ

**Dynamic LIMIT không có nghĩa cho client quyền viết cấu trúc SQL.** Trong PostgreSQL và những dialect có API bind phù hợp, số dòng là **giá trị tham số hóa**; còn `ORDER BY`, tên cột và các lựa chọn cấu trúc phải do ứng dụng chọn từ allowlist. Server phải kiểm soát giá trị mặc định, ngưỡng tối đa, `NULL`, `OFFSET` và quyền trên tài nguyên. Kết hợp `LIMIT` được bind với thứ tự ổn định, phân trang phù hợp, timeout và index giúp phòng ngừa SQL injection đồng thời giữ API đúng nghiệp vụ và bền vững dưới tải.
