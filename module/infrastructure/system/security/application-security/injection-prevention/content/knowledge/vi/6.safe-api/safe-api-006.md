# Query builder an toàn: xây dựng truy vấn mà không biến dữ liệu thành cú pháp

Trong ứng dụng, câu truy vấn cơ sở dữ liệu hiếm khi chỉ có một điều kiện cố định. API tìm kiếm có thể nhận **trạng thái đơn hàng**, **từ khóa**, **khoảng thời gian**, **cách sắp xếp** và **kích thước trang**. Khi ghép các điều kiện này bằng chuỗi SQL hoặc trực tiếp nhận đối tượng filter từ client, dữ liệu không tin cậy có nguy cơ trở thành một phần của **cú pháp truy vấn**. Đó là điểm khởi đầu của SQL injection hoặc NoSQL injection.

**Query builder** là API giúp biểu diễn cấu trúc truy vấn bằng các phương thức hoặc cây biểu thức thay vì tự ghép câu lệnh. Nếu sử dụng đúng, query builder sẽ tạo SQL với các **tham số được bind riêng**, đồng thời giúp kiểm soát điều kiện, phép nối bảng, sắp xếp và phân trang. Tuy nhiên, query builder không tự động làm mọi truy vấn an toàn: các tính năng **raw SQL**, lựa chọn tên cột/bảng động, nhận filter không được kiểm soát và bỏ qua điều kiện phân quyền vẫn có thể gây lỗi nghiêm trọng.

Bài học thuộc chương **Safe API** của module phòng chống injection. Trọng tâm là ranh giới giữa **giá trị dữ liệu**, **cú pháp truy vấn** và **quyền truy cập tài nguyên**. Nguyên tắc tương tự cũng hữu ích khi xử lý NoSQL, LDAP, XPath, template, shell và prompt injection: dữ liệu từ bên ngoài phải được giữ đúng vai trò dữ liệu trong ngữ cảnh mà nó được sử dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích sự khác nhau giữa ghép SQL bằng chuỗi, prepared statement và query builder.
- Sử dụng query builder với **value binding** cho các điều kiện lọc; phân biệt giá trị với **identifier** như tên cột, tên bảng hoặc hướng sắp xếp.
- Thiết kế truy vấn động từ các lựa chọn **đã được kiểm tra và ánh xạ bằng allowlist**.
- Nhận diện những đường vòng qua **raw expression**, filter object, chuỗi tìm kiếm, JSON operator và tên trường động.
- Đưa **tenant isolation**, quyền truy cập, giới hạn tài nguyên và nguyên tắc đặc quyền tối thiểu vào thiết kế truy vấn.
- Kiểm thử rằng query builder vẫn bảo vệ đúng khi nhận ký tự đặc biệt, điều kiện tùy chọn và input bất thường.

## 2. Query builder giúp tách dữ liệu khỏi câu lệnh thế nào?

Xét một màn hình tìm kiếm đơn hàng theo email:

~~~typescript
// KHÔNG AN TOÀN: email do client kiểm soát được nối thành câu SQL.
const sql =
  "SELECT id, email FROM orders WHERE email = '" + input.email + "'";
await db.raw(sql);
~~~

Nếu dữ liệu chứa ký tự mang ý nghĩa trong cú pháp SQL, chuỗi SQL cuối cùng có thể khác với ý định của lập trình viên. Hệ thống đã trao cho input quyền thay đổi **cấu trúc câu truy vấn**.

Cách dùng query builder theo mẫu Knex:

~~~typescript
// Cấu trúc do code quyết định; email là một giá trị.
const rows = await db("orders")
  .select("id", "email")
  .where("email", input.email);
~~~

Với driver PostgreSQL, query builder sẽ tạo biểu thức tương đương:

~~~sql
SELECT "id", "email"
FROM "orders"
WHERE "email" = $1;
-- $1 được bind bằng giá trị input.email.
~~~

**Bảng và cột** ở đây là các identifier do code xác định, còn **email** là giá trị được driver gửi theo cơ chế parameter binding. Ký tự đặc biệt trong email không được phép biến thành cú pháp SQL.

### 2.1. Hai phần của một truy vấn an toàn

Một cách xem cấu trúc truy vấn:

~~~text
Cấu trúc đáng tin cậy (do ứng dụng kiểm soát)
  SELECT id, email
  FROM orders
  WHERE tenant_id = [VALUE] AND email = [VALUE]
  ORDER BY created_at DESC
  LIMIT [VALUE]

Giá trị không tin cậy (được kiểm tra rồi bind)
  tenantId từ identity đã xác thực
  email từ request
  pageSize từ request đã giới hạn
~~~

Query builder hỗ trợ tách các phần trên, nhưng ứng dụng vẫn phải quyết định **điều kiện nào được phép xuất hiện**. Client được nhập giá trị của email; client không được gửi nguyên một điều kiện SQL để thay thế WHERE.

### 2.2. Prepared statement và query builder không đối lập

Có thể viết SQL tĩnh với placeholder trực tiếp:

~~~typescript
await db.raw(
  "SELECT id FROM orders WHERE tenant_id = ? AND email = ?",
  [authenticatedTenantId, validatedEmail]
);
~~~

Đây có thể là cách an toàn nếu phần SQL là **chuỗi cố định do lập trình viên viết** và dữ liệu được bind đúng. Query builder đặc biệt có ích khi cần thêm hoặc bỏ **các điều kiện tùy chọn** mà không phải tự ghép từng đoạn SQL.

Query builder không thay thế driver hay cơ chế bind. Mức bảo đảm thực tế phụ thuộc **API đang gọi**, **cách query builder biên dịch SQL**, **driver** và **cách ứng dụng truyền đầu vào**.

## 3. Ranh giới tin cậy khi dựng truy vấn

~~~mermaid
flowchart TD
    U["Nguồn không tin cậy<br/>request, webhook, CSV, database"] --> P["Parse và kiểm tra schema<br/>kiểu, độ dài, enum, range"]
    P --> A["Authorization<br/>tenant, owner, scope, operation"]
    A --> Q["Query builder<br/>chỉ cho cấu trúc được định nghĩa trong code"]
    Q --> I["Identifier động?<br/>map từ allowlist"]
    Q --> V["Giá trị dữ liệu<br/>bind qua parameter"]
    I --> D["Driver / database"]
    V --> D
    D --> R["Trả kết quả trong phạm vi quyền<br/>giới hạn số hàng và thời gian"]
~~~

Các ranh giới cần kiểm soát:

1. **Request → giá trị có kiểu:** Kiểm tra cấu trúc; không cho object hoặc mảng trở thành một giá trị scalar khi không được phép.
2. **Giá trị → lựa chọn cấu trúc:** Nếu client chọn một trường sắp xếp, cần ánh xạ từ enum sang tên cột **được code sở hữu**.
3. **Truy vấn → quyền:** Điều kiện **tenant_id**, **owner_id** và trạng thái nghiệp vụ phải xuất phát từ danh tính và chính sách do server kiểm soát.
4. **Builder → SQL/raw/driver:** API raw hoặc fragment có thể đưa văn bản vào cú pháp. Chỉ dùng fragment tĩnh và binding đúng nơi.
5. **Kết quả → ngữ cảnh khác:** Dữ liệu lấy từ DB vẫn có thể chứa XSS, template injection hoặc prompt injection; phải bảo vệ tại nơi hiển thị/sử dụng.

## 4. Ba nhóm thành phần trong query builder

| Thành phần | Ví dụ | Quy tắc an toàn |
| --- | --- | --- |
| **Giá trị** | Mã đơn, email, số lượng, ngày, trạng thái đã kiểm tra | Truyền bằng value binding; không tự escape bằng ghép chuỗi |
| **Identifier** | Tên bảng, cột, alias, schema | Dùng tên cố định hoặc map từ allowlist; không nhận tùy ý từ client |
| **Cấu trúc/keyword/operator** | AND/OR, JOIN, ORDER BY, ASC/DESC, toán tử JSON, hàm SQL | Chỉ cho các lựa chọn đã thiết kế trong code; validate enum và tổ hợp |

Điểm dễ sai là giả định placeholder có thể bind mọi thứ. Với nhiều hệ SQL, parameter đại diện cho **giá trị**, không đại diện cho **identifier** hoặc cả một biểu thức SQL:

~~~sql
-- Ý định không đúng: parameter không thay thế tên cột trong ORDER BY.
SELECT id FROM orders ORDER BY $1;

-- Cách đúng: chọn cột bằng allowlist ở ứng dụng,
-- rồi sinh ORDER BY từ identifier được kiểm soát.
SELECT id FROM orders ORDER BY created_at DESC;
~~~

Một số query builder có cơ chế **identifier binding** hoặc quoting identifier; cơ chế đó ngăn tên được diễn giải sai về cú pháp, nhưng không tự quyết định client **có được chọn cột đó về nghiệp vụ hay không**.

## 5. Ví dụ tổng hợp: API tìm kiếm đơn hàng bằng TypeScript, Zod và Knex

Giả sử hệ thống đa tenant cung cấp API tìm kiếm đơn hàng. Request cho phép các field sau:

| Field | Kiểu | Quy tắc |
| --- | --- | --- |
| **status** | Enum tùy chọn | **pending**, **paid**, **cancelled** |
| **customerName** | Chuỗi tùy chọn | Sau trim có 1–80 UTF-16 code units |
| **sort** | Enum | **recent**, **oldest**, **amount_high** |
| **page** | Số nguyên | 1–100 |
| **pageSize** | Số nguyên | 1–100 |
| **tenantId** | Không nhận từ client | Lấy từ identity đã xác thực ở server |

Các giả định của ví dụ: PostgreSQL, bảng **orders**, cột **tenant_id**, **customer_name**, **status**, **total_cents**, **created_at** và **id**. Middleware trước khi gọi hàm đã xác thực người dùng và xác định quyền truy cập tenant; trong thực tế phải thực thi authorization đó trước khi query.

### 5.1. Định nghĩa schema và allowlist

~~~typescript
import type { Knex } from "knex";
import { z } from "zod";

const searchSchema = z.object({
  status: z.enum(["pending", "paid", "cancelled"]).optional(),
  customerName: z.string().trim().min(1).max(80).optional(),
  sort: z.enum(["recent", "oldest", "amount_high"]).default("recent"),
  page: z.number().int().min(1).max(100),
  pageSize: z.number().int().min(1).max(100)
}).strict();

const SORT_OPTIONS = {
  recent: ["created_at", "desc"],
  oldest: ["created_at", "asc"],
  amount_high: ["total_cents", "desc"]
} as const;

// Với PostgreSQL ILIKE, ! là escape character do truy vấn chỉ định.
// Escape cả !, % và _ để từ khóa được hiểu theo nghĩa văn bản.
function escapeLikeLiteral(value: string): string {
  return value.replace(/[!%_]/g, (character) => "!" + character);
}
~~~

Trong trường hợp này, tên cột và hướng sắp xếp không lấy trực tiếp từ request. Chuỗi **recent** chỉ là khóa của một map đã định nghĩa trong mã nguồn.

### 5.2. Xây dựng truy vấn từ các điều kiện hợp lệ

~~~typescript
export function buildOrderSearch(
  db: Knex,
  authenticatedTenantId: string,
  requestBody: unknown
) {
  // Từ chối request sai kiểu, sai range hoặc có field lạ.
  const input = searchSchema.parse(requestBody);

  const query = db("orders")
    .select("id", "status", "customer_name", "total_cents", "created_at")
    .where("tenant_id", authenticatedTenantId);

  if (input.status !== undefined) {
    query.andWhere("status", input.status);
  }

  if (input.customerName !== undefined) {
    const pattern = "%" + escapeLikeLiteral(input.customerName) + "%";

    // SQL fragment này là hằng số do lập trình viên sở hữu.
    // Pattern được bind qua placeholder, không nối vào SQL.
    query.andWhereRaw("customer_name ILIKE ? ESCAPE '!'", [pattern]);
  }

  const sortRule = SORT_OPTIONS[input.sort];

  query
    .orderBy(sortRule[0], sortRule[1])
    .orderBy("id", "asc")
    .limit(input.pageSize)
    .offset((input.page - 1) * input.pageSize);

  return query;
}

// authenticatedTenantId phải được cung cấp từ ngữ cảnh đã xác thực,
// sau khi caller kiểm tra user có quyền truy vấn tenant tương ứng.
// const rows = await buildOrderSearch(db, tenantId, req.body);
~~~

### 5.3. Vì sao cách này an toàn hơn?

- **WHERE tenant_id** luôn xuất hiện và lấy giá trị từ ngữ cảnh xác thực. Client không có field để sửa tenant.
- **status** chỉ có thể là một trong ba giá trị đã quy định; builder tự bind giá trị, không coi nó như SQL.
- **customerName** bị giới hạn độ dài. Dù tên chứa dấu nháy hay ký tự đặc biệt, giá trị vẫn được bind.
- **ILIKE** có thêm chính sách cho wildcard. Ký tự **%** và **_** là ký tự đặc biệt của mẫu LIKE; bind parameter ngăn SQL injection, còn escape wildcard kiểm soát **ý nghĩa tìm kiếm**. Ký tự **!** cũng được escape để tránh thay đổi ngữ nghĩa.
- **sort** là enum ánh xạ sang tên cột và hướng sắp xếp cố định. Không truyền chuỗi SQL hoặc identifier tự do từ request vào builder.
- **page/pageSize** là số nguyên nằm trong range; với ngưỡng ví dụ, offset tối đa là 9.900, tránh tạo offset quá lớn ngoài hợp đồng.
- **id** là tiêu chí sắp xếp phụ để kết quả có thứ tự ổn định khi nhiều đơn có cùng ngày tạo hoặc giá trị tiền.

**Phạm vi của đoạn code:** Hàm này trình bày cách dựng truy vấn; nó chưa triển khai authentication, kiểm tra quyền theo role/scope, response API, logging hay timeout. Nếu ứng dụng cho user truy vấn nhiều tenant, điều kiện tenant cần được tạo từ **tập tenant mà user được cấp quyền** sau kiểm tra authorization. Không thay việc kiểm tra đó bằng cách tin tenantId gửi từ body.

### 5.4. Raw expression có được dùng không?

Ví dụ sử dụng **andWhereRaw()** cho cú pháp **ESCAPE '!'** của PostgreSQL. Chìa khóa là **fragment SQL hoàn toàn cố định** và mọi giá trị động truyền trong mảng binding. Có những trường hợp query builder không cung cấp API thuận tiện cho một cấu trúc SQL cụ thể; raw expression có thể cần thiết nhưng phải được review như SQL thủ công.

So sánh:

~~~typescript
// Nguy hiểm: raw SQL sinh ra từ input của client.
query.andWhereRaw(
  "customer_name ILIKE '%" + input.customerName + "%'"
);

// An toàn hơn: SQL tĩnh, dữ liệu bind riêng.
query.andWhereRaw(
  "customer_name ILIKE ? ESCAPE '!'",
  ["%" + escapeLikeLiteral(input.customerName) + "%"]
);
~~~

Nếu một chuỗi SQL raw chứa tên bảng, tên cột, toán tử hoặc fragment đến từ người dùng, value binding không sửa được tất cả lỗi đó. Hãy chuyển các lựa chọn này về enum/allowlist trước khi dựng truy vấn.

## 6. Các mẫu sai cần phát hiện trong code review

### 6.1. Nối chuỗi trực tiếp vào raw SQL

~~~typescript
// Không an toàn.
db.raw("SELECT * FROM orders WHERE id = " + request.query.id);

// Đúng hướng: SQL cố định và value binding.
db.raw("SELECT * FROM orders WHERE id = ?", [validatedOrderId]);
~~~

Dù đã có kiểm tra độ dài hoặc regex, tham số hóa vẫn là biện pháp chính. Regex chỉ giúp xác định **ID có đúng định dạng nghiệp vụ**.

### 6.2. Đưa toàn bộ request object vào where()

~~~typescript
// Khó kiểm soát: client có thể chọn field bất kỳ mà builder hiểu.
db("users").where(req.body);

// Chính sách rõ ràng: chỉ lấy field được phép.
const input = loginSchema.parse(req.body);
db("users").where("email", input.email);
~~~

Nhiều thư viện query builder diễn giải object như bản đồ **column → value**. Vì vậy, nếu truyền toàn bộ request, client có thể điều khiển các trường lọc ngoài hợp đồng, dù driver vẫn escape dữ liệu an toàn khỏi SQL injection. Đây là lỗi **vượt quyền cấu trúc truy vấn**, có thể gây rò rỉ hoặc logic sai.

Trong NoSQL, việc nhận object truy vấn nguyên vẹn còn nguy hiểm hơn khi object có thể mang toán tử như **$ne**, **$gt**, **$or** hoặc cấu trúc aggregation.

### 6.3. Dùng tên cột từ request mà không có allowlist

~~~typescript
// Sai: tên cột đến trực tiếp từ request.
db("orders").orderBy(req.query.sortBy);

// Đúng: client chỉ được chọn khóa nghiệp vụ.
const SORT_COLUMNS = {
  created: "created_at",
  total: "total_cents"
} as const;

const sortKey = sortKeySchema.parse(req.query.sortBy);
db("orders").orderBy(SORT_COLUMNS[sortKey], "desc");
~~~

Ngay cả khi thư viện quote identifier đúng và ngăn phá cú pháp SQL, việc sắp xếp theo cột nội bộ hoặc cột nhạy cảm vẫn có thể tiết lộ thông tin qua thứ tự kết quả hoặc tạo truy vấn tốn tài nguyên. **Quoting identifier** và **authorization cho phép chọn identifier** là hai quyết định khác nhau.

### 6.4. Client quyết định bảng, schema hoặc join

Một API như **GET /query?table=users&join=payments** cho client điều khiển bảng/join có thể vô tình trao quyền truy cập quan hệ dữ liệu ngoài phạm vi. Cách tiếp cận phù hợp là định nghĩa sẵn các **mẫu truy vấn theo use case**, hoặc map lựa chọn report sang tập join được cho phép.

### 6.5. Nhúng biểu thức SQL vào placeholder

Một parameter như **"created_at DESC"** là giá trị, không phải đoạn SQL để ORDER BY thực thi. Không cố khắc phục bằng nối chuỗi vào raw SQL. Hãy mô hình hóa trường sắp xếp và hướng sắp xếp thành lựa chọn riêng, được ánh xạ trong code.

### 6.6. Tin rằng ORM đã giải quyết toàn bộ injection

ORM có thể cung cấp API query builder an toàn cho điều kiện thông thường nhưng vẫn có **raw query**, **literal expression**, **string interpolation** hoặc dynamic mapping. Khi thoát khỏi API có cấu trúc, khả năng chống injection lại phụ thuộc vào cách viết SQL của lập trình viên.

Cần review từng đường gọi thực tế thay vì dựa vào nhãn “đã dùng ORM”.

## 7. Dựng điều kiện động mà không mất kiểm soát

### 7.1. Điều kiện tùy chọn

Một truy vấn có nhiều filter tùy chọn vẫn có thể dùng những nhánh code rõ ràng:

~~~typescript
const query = db("orders").where("tenant_id", authenticatedTenantId);

if (input.status) {
  query.andWhere("status", input.status);
}

if (input.createdAfter) {
  query.andWhere("created_at", ">=", input.createdAfter);
}

if (input.createdBefore) {
  query.andWhere("created_at", "<", input.createdBefore);
}
~~~

Tất cả tên cột và toán tử đều được quyết định bởi code. Giá trị ở mỗi nhánh được kiểm tra kiểu/range rồi truyền như dữ liệu.

### 7.2. Nhóm OR và AND

Một lỗi logic thường gặp là thêm **OR** nhưng không nhóm điều kiện:

~~~sql
-- Sai về phân quyền: OR có thể làm điều kiện tenant_id bị bỏ qua
-- ở một nhánh do thứ tự ưu tiên AND/OR.
WHERE tenant_id = $1 AND status = 'paid' OR status = 'pending';
~~~

Điều kiện tương ứng phải là:

~~~sql
WHERE tenant_id = $1
  AND (status = 'paid' OR status = 'pending');
~~~

Với query builder, dùng callback nhóm các điều kiện:

~~~typescript
db("orders")
  .where("tenant_id", authenticatedTenantId)
  .andWhere(function () {
    this.where("status", "paid").orWhere("status", "pending");
  });
~~~

Một query hoàn toàn không có SQL injection vẫn có thể gây **authorization bypass** nếu điều kiện AND/OR được nhóm sai. Đây là lý do cần kiểm tra cả cây điều kiện được tạo.

### 7.3. WHERE IN và danh sách từ client

Đối với danh sách trạng thái hoặc ID:

- Kiểm tra mọi phần tử theo schema, không cho object lọt vào.
- Giới hạn số phần tử và tổng kích thước.
- Quy định rõ ý nghĩa của danh sách rỗng: không lọc, không khớp bản ghi nào hay request lỗi.
- Dùng phương thức **whereIn()** hoặc cú pháp bind phù hợp; không tạo **IN ('a','b')** bằng cách nối chuỗi.
- Bảo đảm điều kiện tenant/owner vẫn được giữ.

~~~typescript
const allowedStatuses = z.array(
  z.enum(["pending", "paid", "cancelled"])
).min(1).max(3).parse(requestBody.statuses);

query.whereIn("status", allowedStatuses);
~~~

Điều kiện array dài được giới hạn giúp tránh truy vấn lớn, nhưng không thay thế quota và timeout ở database.

### 7.4. Pagination và sắp xếp ổn định

Giới hạn **LIMIT**, **OFFSET**, số lượng filter và số lần join là phần của thiết kế query builder an toàn. Một truy vấn được tham số hóa vẫn có thể tiêu thụ quá nhiều tài nguyên nếu client được lấy hàng triệu dòng hoặc thực hiện nhiều phép nối không giới hạn.

Trong hệ thống lớn, phân trang kiểu **keyset/cursor** thường hiệu quả hơn OFFSET sâu. Tuy nhiên, cursor nhận từ client vẫn phải được xác minh cấu trúc, phạm vi tenant, thời hạn và ràng buộc với bộ lọc; cursor không tự cấp quyền đọc dữ liệu.

## 8. Các ngữ cảnh truy vấn đặc biệt

### 8.1. LIKE và ILIKE: an toàn cú pháp khác với an toàn ngữ nghĩa

Trong SQL, **%** và **_** có ý nghĩa wildcard trong mẫu LIKE. Khi dùng parameter binding, input chứa chúng **không biến thành SQL injection**, nhưng có thể làm mẫu tìm kiếm khớp nhiều bản ghi hơn dự kiến.

Nếu API hỗ trợ tìm kiếm như một chuỗi literal, phải escape wildcard theo **escape character đã chỉ định trong SQL**. Nếu API chủ đích hỗ trợ wildcard cho user, phải công bố rõ ngữ nghĩa và đặt giới hạn chi phí truy vấn.

### 8.2. Full-text search

Một số hàm full-text search nhận **ngôn ngữ truy vấn riêng**, có cú pháp operator. Bind parameter ngăn SQL injection, nhưng không ngăn user điều khiển ý nghĩa của **ngôn ngữ full-text** nếu dùng hàm nhận query syntax.

Ví dụ trên PostgreSQL, với từ khóa thông thường có thể cân nhắc **plainto_tsquery** hoặc hàm phù hợp use case; nếu cho phép cú pháp tìm kiếm nâng cao, cần kiểm soát grammar, độ dài, chi phí và quyền của truy vấn. Không nhầm “bind an toàn khỏi SQL injection” với “mọi biểu thức tìm kiếm đều hợp lệ về nghiệp vụ”.

### 8.3. JSON/JSONB và tên thuộc tính động

JSON có thể xuất hiện như **giá trị** hoặc là **cấu trúc toán tử**. Không đưa một JSON object được gửi qua HTTP trực tiếp vào những phần của SQL/NoSQL cho phép chọn toán tử hoặc path tùy ý.

Nếu cần lọc theo một số thuộc tính JSON:

- Định nghĩa danh sách **JSON key** được hỗ trợ.
- Giới hạn kiểu và kích thước của giá trị.
- Dựng biểu thức JSON trong code; không nối JSON path tùy ý vào raw SQL.
- Kiểm tra quyền của những thuộc tính nhạy cảm.

### 8.4. Aggregate, expression và tên hàm

Các chức năng report thường cho client chọn **groupBy**, **metric**, **aggregation** hoặc **join**. Thay vì nhận một biểu thức như **SUM(amount)**, ánh xạ những lựa chọn kiểu **total_amount**, **order_count**, **daily** tới mẫu query builder do server định nghĩa.

Tương tự, đừng cho client chọn SQL function hoặc fragment tự do chỉ vì hệ thống đã có parameter binding cho giá trị đầu vào.

### 8.5. Stored/second-order injection

Một giá trị nhập hôm nay có thể được lưu an toàn bằng builder, rồi ngày mai bị một job lấy ra và ghép thành raw SQL. Việc dữ liệu “đã ở database” không biến nó thành trusted query syntax.

Mọi consumer phải xem xét lại ranh giới dữ liệu → cú pháp khi tái sử dụng mô tả, tên cột, saved filter, report template hoặc query fragment được lưu.

## 9. So sánh với NoSQL query builder

Trong MongoDB và những hệ NoSQL có toán tử truy vấn, ranh giới tin cậy khác SQL nhưng nguyên tắc vẫn là: **client không được quyết định cây toán tử**.

Ví dụ kiểu JavaScript với collection MongoDB:

~~~javascript
// Nguy hiểm: filter object đến trực tiếp từ request.
// Một object có thể chứa các operator đặc biệt.
const users = await collection
  .find(req.body.filter)
  .toArray();

// Mô hình an toàn hơn: server tạo filter từ scalar đã kiểm tra.
const input = z.object({
  email: z.string().email()
}).strict().parse(req.body);

const usersForTenant = await collection
  .find({
    tenantId: authenticatedTenantId,
    email: input.email
  })
  .limit(50)
  .toArray();
~~~

Ở ví dụ thứ hai, **email** buộc là chuỗi và **tenantId** đến từ ngữ cảnh server; request không thể tự thêm toán tử **$ne** hoặc thay đổi tenant filter. Nếu cần lọc theo nhiều trường, ánh xạ từng trường từ schema sang cấu trúc filter cố định.

**Lưu ý:** NoSQL injection có thể xảy ra dù không có SQL. Các API **$where**, aggregation pipeline, dynamic operator, update document và expression builder cần được kiểm tra riêng. Với thao tác cập nhật, chỉ nhận các field được phép rồi dựng câu update bằng server-controlled operators như **$set**; không gán toàn bộ request thành update document.

## 10. Authorization và query builder: câu truy vấn đúng cú pháp vẫn có thể sai quyền

Một query builder có thể tạo SQL hoàn toàn được tham số hóa nhưng thiếu điều kiện tenant:

~~~typescript
// Không có SQL injection, nhưng có thể đọc dữ liệu tenant khác.
db("orders").where("id", validatedOrderId);
~~~

Mô hình có điều kiện quyền:

~~~typescript
db("orders")
  .where("tenant_id", authenticatedTenantId)
  .andWhere("id", validatedOrderId);
~~~

Tùy nghiệp vụ, chỉ điều kiện tenant vẫn chưa đủ. Một đơn hàng có thể thuộc tenant nhưng chỉ một nhóm role được xem chi tiết hoặc trạng thái thanh toán. **Authentication**, **authorization**, **data visibility** và **injection prevention** phải cùng được thực thi.

Các kiểm soát bổ sung hữu ích:

| Kiểm soát | Vai trò |
| --- | --- |
| Tài khoản DB với quyền tối thiểu | Giảm hậu quả khi đường query có lỗi |
| Row-level security nếu kiến trúc phù hợp | Thêm lớp kiểm soát dữ liệu theo row ở database |
| Transaction và isolation thích hợp | Bảo vệ tính nhất quán khi đọc/sửa nhiều bản ghi |
| Query timeout và connection pool | Giảm nguy cơ một query chiếm tài nguyên quá lâu |
| Index và giới hạn kết quả | Giảm chi phí các filter hợp lệ nhưng nặng |
| Audit/log có cấu trúc | Điều tra hành vi mà không phơi lộ SQL, token hoặc PII |

Nếu dùng row-level security, cần cấu hình role, connection/session context và pooling đúng; không mặc nhiên cho rằng RLS đang áp dụng với mọi tài khoản truy cập database.

## 11. Kiểm thử query builder an toàn

### 11.1. Xác minh SQL và bindings

Với các query builder như Knex, có thể biên dịch truy vấn để xem **SQL text** và **mảng binding**, rồi kiểm tra rằng giá trị do client gửi không xuất hiện như một fragment trong SQL text:

~~~typescript
import assert from "node:assert/strict";

// Sử dụng tên mang ký tự SQL đặc biệt như một giá trị dữ liệu.
const unusualName = "O'Reilly%_";

const query = buildOrderSearch(db, "tenant-test", {
  page: 1,
  pageSize: 20,
  sort: "recent",
  customerName: unusualName
});

const compiled = query.toSQL();

assert.equal(compiled.sql.includes(unusualName), false);
assert.ok(compiled.bindings.includes("tenant-test"));
assert.ok(compiled.bindings.includes("%O'Reilly!%!_%"));
~~~

Trong ví dụ, ký tự **%** và **_** trong tên được escape theo quy tắc ILIKE; ký tự dấu nháy vẫn chỉ nằm trong giá trị được bind.

**Giới hạn của phép kiểm thử:** Việc không thấy một chuỗi trong SQL text chỉ là một tín hiệu; phải kết hợp kiểm tra cấu trúc truy vấn, tất cả đường chạy raw, hành vi thực với database và các điều kiện authorization. Kết quả biên dịch còn tùy dialect/driver và phiên bản thư viện.

### 11.2. Bảng ca kiểm thử bắt buộc

| Nhóm | Input hoặc tình huống | Kỳ vọng |
| --- | --- | --- |
| Giá trị chứa ký tự SQL | Dấu nháy, comment delimiter, dấu gạch chéo | Lưu/tìm đúng như dữ liệu; không thay đổi cấu trúc SQL |
| Tên sắp xếp sai enum | **sort = "internal_secret"** | Schema từ chối trước khi dựng query |
| Hướng sắp xếp tùy ý | **"DESC; ..."** | Không trở thành fragment SQL; request bị từ chối |
| Filter object | Field **status** là object thay vì string | Schema từ chối; không đưa toán tử vào query |
| Field lạ | **tenantId**, **isAdmin**, **rawWhere** từ client | Schema strict từ chối hoặc không sử dụng |
| Chuỗi tìm kiếm có **%** và **_** | Từ khóa muốn tìm literal | Không tự mở rộng wildcard nếu hợp đồng không cho phép |
| Danh sách rỗng/khổng lồ | **statuses=[]** hoặc hàng nghìn ID | Xử lý đúng contract; giới hạn số phần tử |
| Phân trang | **pageSize=0**, âm, rất lớn; **page** quá sâu | Từ chối hoặc xử lý theo range đã công bố |
| Quan hệ AND/OR | Status **paid** hoặc **pending** | Điều kiện tenant luôn áp dụng cho cả hai nhánh |
| Phân quyền | ID của đơn thuộc tenant khác | Không đọc hoặc sửa dữ liệu ngoài quyền |
| Stored filter | Chuỗi từng được lưu vào DB rồi dùng lại | Vẫn được coi là dữ liệu tại sink; không nối vào raw SQL |
| Hiệu năng | Filter hợp lệ nhưng tìm kiếm tốn tài nguyên | Có timeout/quota/index phù hợp, không làm cạn pool |

### 11.3. Kiểm thử end-to-end

Một bộ kiểm thử có ý nghĩa nên chạy với database kiểm thử hoặc môi trường cô lập, xác minh:

1. Request hợp lệ trả đúng hàng thuộc tenant và đúng thứ tự.
2. Input sai schema không gọi truy vấn ngoài ý muốn.
3. Request của tenant A không thấy được bản ghi của tenant B.
4. Dữ liệu chứa ký tự đặc biệt vẫn được tìm và lưu chính xác.
5. Không có side effect nếu thao tác bị từ chối.
6. Điều kiện OR/AND, JOIN, grouping và pagination không làm mất ràng buộc quyền.
7. Query không vượt các giới hạn tài nguyên đã công bố.

Không cần coi mọi dấu nháy là payload nguy hiểm cần chặn; mục tiêu của test là **chứng minh dữ liệu chỉ được dùng như dữ liệu**.

## 12. Hướng dẫn review code thực tế

Khi review một query builder, đừng chỉ tìm những lời gọi **where()** có vẻ an toàn. Hãy lần theo dữ liệu:

1. **Nguồn:** Giá trị xuất phát từ request, partner, queue, CSV hay một bản ghi được lưu từ trước?
2. **Schema:** Mọi field, kiểu, enum và giới hạn đã được kiểm tra chưa?
3. **Cấu trúc:** Client có chọn table, column, operator, raw expression, join, sort hoặc aggregation hay không?
4. **Mapping:** Những lựa chọn có được map qua allowlist của server hay không?
5. **Binding:** Giá trị có đi vào parameter binding, hay bị nối thành chuỗi SQL?
6. **Quyền:** Điều kiện tenant/owner/role có luôn được áp dụng và nhóm logic đúng không?
7. **Chi phí:** Limit, offset, batch size, số join, timeout và quota có hợp lý không?
8. **Sau truy vấn:** Kết quả có được encode đúng khi hiển thị, hoặc xử lý an toàn khi chuyển sang shell, template, LLM không?

### Checklist có thể dùng trong pull request

- [ ] Không ghép input không tin cậy vào SQL string hay raw expression.
- [ ] Mọi giá trị động được bind riêng; query builder/driver được dùng theo API an toàn.
- [ ] Tên bảng, cột, operator, sort direction, aggregation và join đến từ code hoặc allowlist.
- [ ] Request được parse theo schema cụ thể; không truyền nguyên request object vào **where**, **update** hay **aggregation**.
- [ ] Những fragment raw là hằng số có lý do sử dụng rõ ràng; mọi giá trị trong đó được bind.
- [ ] Đã xử lý wildcard/search grammar đúng hợp đồng; phân biệt ngữ nghĩa tìm kiếm với SQL injection.
- [ ] Các điều kiện AND/OR được nhóm đúng; tenant/owner restriction không thể bị một nhánh OR bỏ qua.
- [ ] Phân trang và batch có giới hạn; query có index/timeout/quota phù hợp.
- [ ] Quyền DB tối thiểu; kiểm tra quyền ứng dụng không phụ thuộc vào việc ID khó đoán.
- [ ] Có test cho input chứa ký tự đặc biệt, filter sai kiểu, sort lạ, tenant khác và stored query fragments.

## 13. Câu hỏi tự đánh giá

**Câu 1.** Một developer dùng query builder nhưng gọi **whereRaw()** rồi nối trực tiếp chuỗi từ request. Query đã an toàn chưa?

**Trả lời:** Chưa. Query builder có API raw không bảo đảm cấu trúc được tách khỏi dữ liệu. Phần SQL phải là fragment do ứng dụng định nghĩa, còn giá trị phải được truyền bằng binding.

**Câu 2.** Vì sao không thể bind **ORDER BY $1** với giá trị **created_at DESC** để cho client chọn cột và hướng sắp xếp?

**Trả lời:** Parameter thường biểu diễn một giá trị, không phải identifier/keyword của SQL. Cần map lựa chọn người dùng sang cột và hướng sắp xếp thuộc tập được phép trước khi xây dựng query.

**Câu 3.** API dùng prepared statement, nhưng điều kiện truy vấn là **tenant_id = A AND status = paid OR status = pending**. Có còn rủi ro không?

**Trả lời:** Có. Do ưu tiên AND/OR, nhánh **status = pending** có thể không còn bị giới hạn tenant. Đây là lỗi logic/phân quyền, dù không có SQL injection. Cần đặt ngoặc hoặc nhóm điều kiện trong builder.

**Câu 4.** Từ khóa đã được bind an toàn vào **ILIKE**. Vì sao người dùng nhập dấu **%** vẫn có thể khiến API trả kết quả bất ngờ?

**Trả lời:** Bind ngăn SQL injection, nhưng dấu **%** là wildcard của ngôn ngữ mẫu LIKE. Nếu nghiệp vụ muốn tìm chuỗi literal thì phải escape wildcard theo quy tắc ILIKE; nếu cho phép wildcard, cần công bố rõ và giới hạn chi phí.

**Câu 5.** Client gửi **{"email":{"$ne":null}}** trong một hệ MongoDB. Nếu backend chuyển nguyên object thành filter, có thể xảy ra điều gì?

**Trả lời:** Object đó có thể được diễn giải như toán tử NoSQL thay vì một email string. Cần schema yêu cầu email là string và dựng filter bằng cấu trúc do server quyết định.

**Câu 6.** API dùng builder đúng cách, giới hạn 100 bản ghi và chỉ lấy đơn theo **orderId**. Có thể bỏ kiểm tra tenant vì orderId là UUID không?

**Trả lời:** Không. UUID không tự chứng minh quyền. Query vẫn phải giới hạn tài nguyên theo tenant/owner và role phù hợp với người gọi.

**Câu 7.** Một stored report chứa trường **sortExpression** do người dùng lưu. Khi chạy lại báo cáo, developer đưa trường này vào raw SQL vì dữ liệu đến từ DB. Có an toàn không?

**Trả lời:** Không. Dữ liệu trong DB có thể bắt nguồn từ nguồn không tin cậy. Đây là rủi ro **second-order injection**; cần map stored expression sang lựa chọn do server kiểm soát, hoặc thiết kế biểu thức được parse/validate theo grammar riêng.

## Kết luận

**Query builder an toàn giữ cấu trúc truy vấn nằm trong quyền kiểm soát của ứng dụng, còn input bên ngoài chỉ cung cấp những giá trị và lựa chọn đã được kiểm tra.** Dùng parameter binding cho dữ liệu, allowlist cho identifier và operator, review kỹ mọi raw fragment và giữ điều kiện phân quyền đúng trong mọi nhánh. Khi truy vấn đã an toàn về cú pháp, vẫn cần kiểm tra phạm vi tenant, tài nguyên và cách dữ liệu được sử dụng ở những sink khác. Đó là cách query builder trở thành một **Safe API** thực sự trong phòng chống injection.
