# String concatenation nguy hiểm

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **nối chuỗi (string concatenation)** để tạo câu SQL từ dữ liệu không tin cậy là nguyên nhân phổ biến của **SQL injection**.
- Xác định điểm dữ liệu vượt ranh giới từ **giá trị** sang **cú pháp SQL** trong các truy vấn `SELECT`, `UPDATE`, `DELETE`, điều kiện lọc, sắp xếp và tìm kiếm.
- Phân biệt thao tác nối chuỗi có nguy cơ với trường hợp xây **cú pháp cố định từ allowlist** do máy chủ kiểm soát.
- Dùng **parameterized queries / prepared statements**, tham số mảng và cơ chế binding của driver/ORM để truyền giá trị an toàn.
- Xử lý những vị trí SQL không thể bind như tên bảng, tên cột và hướng sắp xếp bằng **ánh xạ lựa chọn sang hằng số được phép**.
- Thiết kế kiểm thử phát hiện sự thay đổi cấu trúc SQL, bảo đảm phân quyền theo tài nguyên và giới hạn thiệt hại khi xảy ra lỗi.

Bài thuộc chương **SQL injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Nội dung tập trung vào tình huống dữ liệu không tin cậy bị đưa vào câu truy vấn dưới dạng cú pháp bằng cách ghép chuỗi và cách phòng vệ phù hợp. Đây là một trường hợp cụ thể của nguyên tắc tổng quát trong bảo mật ứng dụng: giữ **dữ liệu** tách khỏi **chỉ thị hoặc ngôn ngữ thực thi**.

## 1. Vấn đề không nằm ở dấu cộng, mà ở ranh giới dữ liệu và cú pháp

**String concatenation** là thao tác ghép nhiều chuỗi thành một chuỗi mới. Bản thân việc ghép chuỗi không phải lỗ hổng. Lỗ hổng xuất hiện khi ứng dụng ghép **dữ liệu do nguồn không tin cậy kiểm soát** vào một chuỗi mà **SQL parser** sẽ diễn giải như câu lệnh.

Ví dụ trong JavaScript:

~~~js
// Chỉ là thao tác chuỗi bình thường, không tạo SQL.
const greeting = "Xin chào " + userName;

// Có nguy cơ SQL injection: email được ghép vào cú pháp SQL.
const sql = "SELECT id FROM users WHERE email = '" + email + "'";
~~~

Ở ví dụ thứ hai, ứng dụng kỳ vọng `email` là một **giá trị cần tìm**. Nhưng SQL parser nhận **một chuỗi truy vấn hoàn chỉnh** và không biết đoạn nào vốn là dữ liệu người dùng đã nhập. Nếu giá trị chứa dấu nháy, toán tử hoặc cú pháp chú thích, cấu trúc câu SQL có thể bị thay đổi.

**Trust boundary** bị vượt là:

~~~mermaid
flowchart LR
    A["Nguồn không tin cậy\nquery, form, header, file, DB"] --> B["Nối chuỗi vào SQL text"]
    B --> C["SQL parser\nđọc toàn bộ như cú pháp"]
    C --> D["Cấu trúc truy vấn có thể bị đổi"]
    A --> E["Bind parameter\ntruyền giá trị riêng"]
    E --> F["SQL parser\ncấu trúc truy vấn cố định"]
    F --> G["Giá trị chỉ được dùng như dữ liệu"]
~~~

Nguyên tắc an toàn là dùng **một cấu trúc truy vấn do ứng dụng quyết định**, rồi truyền riêng các giá trị theo API tham số hóa mà driver hỗ trợ.

## 2. Minh họa SQL injection từ một truy vấn đơn giản

Giả sử API có chức năng tìm tài khoản theo email và chỉ lấy tài khoản đang hoạt động.

### 2.1. Cách viết dễ bị tấn công

~~~js
// Ví dụ CỐ Ý có lỗi để học; không dùng trong sản phẩm thực.
app.get("/api/accounts", async (req, res) => {
  const email = req.query.email;

  const sql =
    "SELECT id, email FROM users WHERE email = '" +
    email +
    "' AND active = TRUE";

  const result = await db.query(sql);
  return res.json(result.rows);
});
~~~

Khi đầu vào bình thường là `alice@example.test`, truy vấn dự kiến thành:

~~~sql
SELECT id, email
FROM users
WHERE email = 'alice@example.test' AND active = TRUE;
~~~

Nhưng trong một môi trường kiểm thử được phép, nếu trường email nhận chuỗi minh họa:

~~~text
' OR 1=1 -- 
~~~

thì phép nối chuỗi có thể tạo ra:

~~~sql
SELECT id, email
FROM users
WHERE email = '' OR 1=1 -- ' AND active = TRUE
~~~

Trong các hệ SQL hỗ trợ kiểu chú thích dòng `--` với cú pháp thích hợp, phần sau dấu chú thích có thể bị bỏ qua. Điều kiện `OR 1=1` khiến phạm vi kết quả khác xa truy vấn mong muốn. Đây là minh họa **tautology-based SQL injection**: dữ liệu người dùng được biến thành toán tử logic và cú pháp chú thích.

Hiệu ứng cụ thể phụ thuộc hệ quản trị, cú pháp chú thích, cách ứng dụng xây truy vấn và quyền tài khoản cơ sở dữ liệu. Ví dụ chỉ dùng để phân tích cơ chế trong môi trường thử nghiệm; không dùng để kiểm tra các hệ thống khi chưa được phép.

### 2.2. Điểm sai nằm ở đâu?

Có ba bước quan trọng:

1. Ứng dụng **đặt dấu nháy bằng tay** xung quanh giá trị email.
2. Nó **nối nguyên chuỗi email** vào câu lệnh và gửi toàn bộ cho SQL parser.
3. SQL parser diễn giải mọi ký tự trong câu lệnh theo ngữ pháp SQL; ranh giới do lập trình viên “ngầm mong đợi” không còn được bảo đảm.

Lỗi không xuất phát từ việc email có ký tự “xấu”. Một tên người hợp lệ vẫn có thể chứa dấu nháy đơn. Hệ thống đúng phải **lưu và truy vấn được giá trị hợp lệ đó** mà không làm thay đổi cú pháp.

### 2.3. Viết lại bằng tham số hóa

~~~js
// Ví dụ PostgreSQL với pg: giá trị tách khỏi câu SQL.
app.get("/api/accounts", async (req, res) => {
  const email = req.query.email;

  if (typeof email !== "string" ||
      email.length < 1 || email.length > 254) {
    return res.sendStatus(400);
  }

  const result = await db.query(
    "SELECT id, email FROM users WHERE email = $1 AND active = TRUE",
    [email]
  );

  return res.json(result.rows);
});
~~~

`$1` là placeholder ở vị trí **giá trị**. Driver và database truyền/nhận dữ liệu theo cơ chế parameter binding; chuỗi email không được ghép vào cú pháp của truy vấn. Vì vậy, chuỗi chứa dấu nháy hoặc toán tử SQL vẫn chỉ là **một giá trị email** cần so sánh.

Kiểm tra kiểu và độ dài giúp áp dụng hợp đồng API; cơ chế **ngăn SQL injection ở vị trí giá trị** là tham số hóa. Cần cả hai khi đầu vào có giới hạn nghiệp vụ và chi phí xử lý.

## 3. Những nguồn có thể làm xuất hiện phép nối chuỗi nguy hiểm

Nguồn đầu vào không chỉ là `req.query` hoặc `req.body`. Những giá trị sau đều cần được xét theo đường đi đến SQL sink:

| Nguồn | Ví dụ | Sai lầm phổ biến |
| --- | --- | --- |
| Query string / form | Email, từ khóa, mã sản phẩm | Nối thẳng vào mệnh đề `WHERE` |
| Header / cookie | User-Agent, locale, tracking ID | Xem metadata là “kỹ thuật” nên tin cậy |
| File upload / CSV import | Tên file, tiêu đề cột, giá trị từng dòng | Tạo SQL theo giá trị đọc từ file |
| Webhook / API đối tác | ID tham chiếu, trạng thái, metadata | Tin rằng gọi qua server-to-server thì an toàn |
| Database / cache / queue | Tên hiển thị hoặc cấu hình từng được lưu | Coi dữ liệu đọc từ DB là an toàn để nối vào một SQL mới |
| Input từ admin | Trường sort, tên báo cáo, filter | Cho rằng người có quyền không thể cung cấp dữ liệu nguy hiểm |
| Nội dung do AI tạo | Tên trường, bộ lọc, đoạn SQL được đề xuất | Thực thi nguyên truy vấn do mô hình tạo mà không kiểm soát |

Dù dữ liệu đi qua nhiều bước, nguồn gốc **không tự đổi** thành mã được phép thực thi. Một giá trị đã được lưu an toàn bằng tham số hóa vẫn có thể gây **second-order SQL injection** nếu sau này được lấy ra và nối vào truy vấn khác.

## 4. Những kiểu nối chuỗi dễ bỏ sót

### 4.1. Ghép số trực tiếp vào SQL

~~~js
// Nguy hiểm nếu userId chưa được kiểm soát và truyền dưới dạng chuỗi.
const sql = "SELECT id, name FROM users WHERE id = " + req.params.userId;
~~~

Lập trình viên đôi khi nghĩ “ID là số nên không thể injection”. Nhưng URL parameter thường được nhận như **chuỗi**, và client có thể gửi nội dung khác với số mong đợi.

Hướng an toàn:

~~~js
const userId = Number(req.params.userId);

if (!Number.isSafeInteger(userId) || userId <= 0) {
  return res.sendStatus(400);
}

const result = await db.query(
  "SELECT id, name FROM users WHERE id = $1",
  [userId]
);
~~~

Ở đây có cả **kiểm tra kiểu số** và **bind parameter**. Nếu ID cần hỗ trợ số nguyên vượt giới hạn an toàn của JavaScript, hãy dùng định dạng chuỗi và cơ chế kiểu dữ liệu tương ứng của driver thay vì ép qua `Number`.

### 4.2. Ghép tên cột và hướng sắp xếp

~~~js
// Có nguy cơ: orderBy là một phần cú pháp SQL.
const sql =
  "SELECT id, amount, created_at FROM invoices ORDER BY " +
  req.query.orderBy;
~~~

Dù trang web chỉ có dropdown hợp lệ, người dùng vẫn có thể tự tạo request. Tên cột và các từ khóa như `ASC`/`DESC` là **cú pháp**, không phải vị trí có thể bind như email hoặc ID. Không nên thử chuyển toàn bộ chuỗi `"created_at DESC"` thành một tham số giá trị rồi mong database coi đó là cú pháp hợp lệ.

Cách đúng là ánh xạ lựa chọn do client gửi sang **mảnh SQL cố định**:

~~~js
const sortFragments = Object.freeze({
  newest: "created_at DESC",
  oldest: "created_at ASC",
  amount_high: "amount DESC"
});

const requested = req.query.sort;

if (typeof requested !== "string" ||
    !Object.hasOwn(sortFragments, requested)) {
  return res.sendStatus(400);
}

const sql =
  "SELECT id, amount, created_at FROM invoices " +
  "WHERE tenant_id = $1 ORDER BY " + sortFragments[requested];

const result = await db.query(sql, [req.auth.tenantId]);
~~~

Ở ví dụ này, có phép nối chuỗi nhưng phần được nối **chỉ đến từ các hằng số trong mã nguồn**. Không có đoạn SQL tùy ý do client tạo được đưa vào câu lệnh.

### 4.3. Ghép nhiều giá trị bằng `join(",")`

~~~js
// Dù ids là mảng, việc ghép phần tử thành SQL vẫn có rủi ro.
const sql =
  "SELECT id FROM orders WHERE id IN (" + ids.join(",") + ")";
~~~

Thay vì tạo chuỗi SQL từ từng giá trị, dùng tham số mảng nếu driver/database hỗ trợ. Ví dụ PostgreSQL:

~~~js
if (!Array.isArray(ids) ||
    ids.length < 1 || ids.length > 100 ||
    ids.some(id => !Number.isSafeInteger(id) || id <= 0)) {
  return res.sendStatus(400);
}

const result = await db.query(
  "SELECT id FROM orders WHERE tenant_id = $1 AND id = ANY($2::bigint[])",
  [req.auth.tenantId, ids]
);
~~~

Với hệ cơ sở dữ liệu khác, có thể cần sinh danh sách placeholder phù hợp rồi **bind từng giá trị**, chứ không nối dữ liệu trực tiếp. Mảng rỗng cần có ngữ nghĩa rõ: không được vô tình hiểu là “không lọc” và trả mọi bản ghi.

### 4.4. Ghép điều kiện tùy chọn

Một số API cho phép nhiều bộ lọc. Thay vì ghép cả tên trường, toán tử và giá trị từ client, hãy giữ phần cú pháp do server quyết định và chỉ thêm các mệnh đề đã biết.

~~~js
const clauses = ["tenant_id = $1"];
const values = [req.auth.tenantId];

if (typeof req.query.status === "string") {
  const allowed = new Set(["pending", "paid", "cancelled"]);

  if (!allowed.has(req.query.status)) {
    return res.sendStatus(400);
  }

  values.push(req.query.status);
  clauses.push("status = $" + values.length);
}

const sql =
  "SELECT id, total FROM invoices WHERE " +
  clauses.join(" AND ");

const result = await db.query(sql, values);
~~~

Vì các **mảnh điều kiện** là hằng số do server lựa chọn và phần `$n` chỉ được tạo bằng số thứ tự placeholder nội bộ, cách xây câu query này vẫn giữ dữ liệu trong danh sách `values`. Nếu tên trường hoặc toán tử đến từ client, phải có allowlist riêng.

## 5. Ghép chuỗi trong LIKE/ILIKE: injection và wildcard là hai vấn đề

Một API tìm tên sản phẩm theo từ khóa có thể viết sai:

~~~js
// Không an toàn: keyword được đặt giữa dấu nháy trong SQL text.
const sql =
  "SELECT id, name FROM products WHERE name ILIKE '%" +
  req.query.keyword +
  "%'";
~~~

Cách đúng là bind giá trị của pattern:

~~~js
const keyword = req.query.keyword;
if (typeof keyword !== "string" || keyword.length > 100) {
  return res.sendStatus(400);
}

const result = await db.query(
  "SELECT id, name FROM products WHERE name ILIKE $1",
  ["%" + keyword + "%"]
);
~~~

Điểm tinh tế: Trong truy vấn `LIKE`, ký tự `%` và `_` có **ngữ nghĩa wildcard** ngay cả khi nằm trong một **giá trị đã bind**. Điều này **không phải SQL injection**: cấu trúc SQL vẫn giữ nguyên, nhưng phạm vi tìm kiếm có thể rộng hơn mong muốn.

Nếu yêu cầu là “tìm chứa chuỗi nguyên văn”, ứng dụng phải escape các ký tự wildcard ở **ngữ pháp pattern**:

~~~js
function escapeLikePattern(value) {
  return value.replace(/[!%_]/g, ch => "!" + ch);
}

const pattern = "%" + escapeLikePattern(keyword) + "%";

const result = await db.query(
  "SELECT id, name FROM products WHERE name ILIKE $1 ESCAPE '!'",
  [pattern]
);
~~~

Ví dụ dùng ký tự `!` làm escape theo cú pháp PostgreSQL được minh họa. Những hệ quản trị khác có thể có cú pháp/khả năng tương đương nhưng không giống hệt. Điều cần phân biệt là **bind parameter bảo vệ cú pháp SQL**, còn escape wildcard bảo vệ **ngữ nghĩa tìm kiếm nguyên văn**.

## 6. Không chỉ SELECT: UPDATE, DELETE, INSERT cũng có nguy cơ

Injection không chỉ làm lộ dữ liệu. Khi dữ liệu được ghép vào câu SQL có tác dụng ghi, rủi ro có thể ảnh hưởng đến tính toàn vẹn dữ liệu.

### 6.1. UPDATE có giá trị được nối chuỗi

~~~js
// Không an toàn: comment và ID đều được nối vào câu SQL.
const sql =
  "UPDATE tickets SET comment = '" + req.body.comment +
  "' WHERE id = " + req.params.id;

await db.query(sql);
~~~

Cách an toàn dùng binding và kiểm tra quyền trên tài nguyên:

~~~js
const id = Number(req.params.id);
if (!Number.isSafeInteger(id) || id <= 0 ||
    typeof req.body.comment !== "string" ||
    req.body.comment.length > 2000) {
  return res.sendStatus(400);
}

// owner_id chỉ minh họa một chính sách; hệ thực có thể dùng ACL khác.
const result = await db.query(
  `UPDATE tickets
   SET comment = $1
   WHERE id = $2 AND owner_id = $3
   RETURNING id`,
  [req.body.comment, id, req.auth.userId]
);

if (result.rowCount === 0) {
  return res.sendStatus(404);
}
return res.sendStatus(204);
~~~

`RETURNING id` cho biết thao tác đã áp dụng lên bản ghi nào; với mô hình này, điều kiện quyền được gắn ngay trong câu cập nhật. Khi hệ thống có quyền chia sẻ hoặc nhóm, cần thay điều kiện `owner_id` bằng chính sách phù hợp.

### 6.2. DELETE cần kiểm tra quyền và ràng buộc tham số

~~~js
const result = await db.query(
  "DELETE FROM attachments WHERE id = $1 AND owner_id = $2 RETURNING id",
  [attachmentId, req.auth.userId]
);
~~~

Dù `attachmentId` đã được kiểm tra kiểu, nó vẫn phải được bind. Quyền thực hiện hành động **xóa** cần được kiểm tra riêng với quyền **xem**.

### 6.3. INSERT với dữ liệu văn bản

Tên người dùng, địa chỉ và nội dung ghi chú thường có ký tự nháy hoặc ký tự Unicode hoàn toàn hợp lệ. Không nối thủ công để xây câu `INSERT`; dùng tham số để bảo toàn dữ liệu.

~~~js
await db.query(
  "INSERT INTO notes (owner_id, title, body) VALUES ($1, $2, $3)",
  [req.auth.userId, title, body]
);
~~~

Trong cả ba trường hợp, thao tác của ứng dụng nên được xác định **trước** khi dữ liệu người dùng được đưa tới database: câu `UPDATE`, `DELETE` hay `INSERT` và các cột đích là quyết định của server, không phải “mẫu SQL” do client cung cấp.

## 7. ORM và query builder có loại bỏ string concatenation nguy hiểm không?

ORM hoặc query builder có thể giúp giảm thao tác ghép SQL thủ công, nhưng không mặc nhiên ngăn mọi SQL injection.

| Cách sử dụng | Đánh giá |
| --- | --- |
| Dùng hàm truy vấn có **parameter binding** cho giá trị | Hướng phòng vệ chính |
| Dùng query builder tạo điều kiện từ field/operator đã xác định | Thường an toàn hơn ghép chuỗi thủ công, nhưng cần kiểm tra API |
| Dùng ORM với biểu thức `raw`/`literal` chứa dữ liệu client | Vẫn có nguy cơ injection |
| Chuyển tên cột, tên bảng hoặc hướng sort tùy ý cho ORM | Cần hiểu cách ORM escape/quote identifier và giới hạn lựa chọn |
| Tự dựng câu SQL từ dữ liệu rồi chuyển cho ORM thực thi | ORM không tự làm chuỗi đã ghép trở thành an toàn |

Ví dụ khái niệm về API raw:

~~~js
// RỦI RO: cấu trúc raw SQL từ client, dù được chạy qua ORM.
const unsafeSql =
  "SELECT id FROM users WHERE email = '" + req.query.email + "'";

await orm.executeRaw(unsafeSql);
~~~

Cách an toàn hơn là dùng **API raw có hỗ trợ binding** của chính thư viện đó nếu cần SQL thủ công, hoặc query builder có điều kiện và giá trị tách biệt. Tên API và cú pháp placeholder có thể khác nhau giữa các ORM; phải đọc hợp đồng của thư viện đang sử dụng.

Đặc biệt, một helper tự viết có tên `sanitizeSql` hoặc `safeQuery` chưa chứng minh nó bảo vệ được ngữ pháp SQL. Hãy nhìn vào cách nó tạo query và bind values, không chỉ nhìn tên hàm.

## 8. Input validation và escaping không thay thế parameterization

Có ba chiến lược dễ bị nhầm:

| Chiến lược | Nó giải quyết gì? | Giới hạn |
| --- | --- | --- |
| **Input validation** | Kiểm tra dữ liệu đúng kiểu, format, enum, độ dài, range | Không tự tách dữ liệu khỏi cú pháp SQL |
| **SQL escaping** theo API đúng hệ DB | Escape một giá trị trong một ngữ cảnh cụ thể | Phụ thuộc dialect, encoding, mode và vị trí; dễ sai nếu dùng thủ công |
| **Parameterized query / prepared statement** | Tách giá trị khỏi SQL text qua API của driver | Không tự bind tên bảng/cột hoặc kiểm tra quyền/chi phí |

Ưu tiên **parameterized query** cho giá trị. Có những hệ thống hoặc trường hợp đặc biệt cần xây cú pháp động; khi đó phải giới hạn **chính phần cú pháp** bằng allowlist hoặc API chuyên dụng cho định danh SQL. Không coi câu lệnh “escape toàn bộ chuỗi rồi nối vào SQL” là phương án mặc định cho ứng dụng mới.

### Vì sao blacklist ký tự không đủ?

Giả sử input cho phép dấu nháy trong tên người. Nếu bỏ dấu nháy khỏi dữ liệu, ứng dụng làm sai tên hợp lệ; nếu cố cấm một danh sách từ khóa SQL, có thể vô tình cấm nội dung bình thường nhưng vẫn bỏ sót nhiều dạng diễn giải. Ký tự, cú pháp chú thích và quy tắc quoting khác nhau giữa các hệ quản trị và chế độ cấu hình.

Validation nên mô tả **dữ liệu được phép**, chẳng hạn ID là số nguyên dương, status thuộc enum, keyword dài không quá 100 ký tự. Việc bảo vệ SQL parser vẫn thuộc trách nhiệm **binding và cấu trúc truy vấn**.

### Có phải mọi phép nối trong truy vấn đều nguy hiểm?

Không. Ghép **các mảnh SQL cố định** do server định nghĩa, hoặc tạo placeholder theo chỉ số nội bộ để bind values, có thể là một cách xây query hợp lệ. Câu hỏi cần hỏi trong review là:

> **Một giá trị do nguồn không tin cậy kiểm soát có thể trực tiếp xuất hiện trong phần SQL text được parser diễn giải như cú pháp hay không?**

Nếu có, phải kiểm tra lại. Nếu không, cần xem tiếp cơ chế bind, quyền và chi phí xử lý.

## 9. Second-order SQL injection: dữ liệu lưu rồi mới được nối

Một lỗi dễ bỏ sót là khi giá trị được lưu vào database an toàn, nhưng về sau lại được dùng để xây một truy vấn khác bằng nối chuỗi.

~~~text
Bước 1: Người dùng gửi tên báo cáo có ký tự đặc biệt.
Bước 2: API lưu tên báo cáo bằng INSERT có tham số.
Bước 3: Job nền đọc tên báo cáo từ database.
Bước 4: Job ghép tên báo cáo trực tiếp vào SQL text mới.
Bước 5: SQL parser diễn giải phần tên như cú pháp.
~~~

Bước 2 **không “làm sạch” dữ liệu** cho mọi lần sử dụng sau. Đây là **second-order injection**, vì ảnh hưởng xuất hiện khi dữ liệu không tin cậy được tái sử dụng tại một sink khác.

Phòng vệ:

1. Theo dõi nguồn gốc dữ liệu qua database, queue, cache và các dịch vụ nội bộ.
2. Tránh giả định “dữ liệu lấy từ bảng cấu hình” mặc nhiên đáng tin để dùng làm SQL source.
3. Dùng bind parameters ở **mọi truy vấn** chứa giá trị, kể cả trong job nội bộ.
4. Nếu nghiệp vụ cho phép cấu hình động như tên cột hoặc báo cáo, ánh xạ chúng sang tập định danh được kiểm soát tại thời điểm xây SQL.
5. Kiểm thử đường đi **nhận → lưu → đọc lại → thực thi**.

## 10. SQL injection so với authorization failure

Một API có thể **không có SQL injection** nhưng vẫn để lộ dữ liệu nếu thiếu kiểm tra quyền theo đối tượng.

~~~js
// Bind tham số an toàn đối với SQL injection,
// nhưng thiếu kiểm tra quyền đọc đối tượng.
const result = await db.query(
  "SELECT id, owner_id, amount FROM invoices WHERE id = $1",
  [invoiceId]
);
~~~

Nếu người dùng B có thể đổi ID để xem hóa đơn của A, đó là **authorization failure**. Tham số hóa ngăn dữ liệu biến thành cú pháp, nhưng không quyết định người dùng nào được đọc bản ghi nào.

Tương tự, một ứng dụng có điều kiện quyền trong câu truy vấn nhưng ghép chuỗi client vào SQL trước đó có thể khiến **cấu trúc điều kiện quyền bị thay đổi** bằng injection.

Thiết kế đúng cần bảo vệ cả hai:

~~~js
const result = await db.query(
  `SELECT id, amount
   FROM invoices
   WHERE id = $1 AND owner_id = $2`,
  [invoiceId, req.auth.userId]
);
~~~

Chính sách thực có thể yêu cầu kiểm tra vai trò, nhóm chia sẻ, tenant hoặc quyền theo từng hành động. Không thay kiểm tra quyền bằng giả định rằng chỉ người đăng nhập mới biết ID.

## 11. Quyền tối thiểu và phòng vệ theo lớp

Parameterized query xử lý nguyên nhân chính tại ranh giới **dữ liệu → SQL syntax**. Một hệ thống thực vẫn cần nhiều lớp phòng vệ để ngăn lỗi lan rộng và giảm hậu quả.

### 11.1. Quyền của tài khoản database

Tài khoản ứng dụng chỉ nên được cấp những thao tác cần cho chức năng:

- Tài khoản API chỉ đọc dữ liệu không cần có quyền sửa schema.
- Job cập nhật dữ liệu chỉ được quyền trên những bảng/đối tượng cần thiết.
- Không dùng tài khoản quản trị database cho tất cả yêu cầu web.
- Hạn chế chức năng đọc/ghi file hệ thống, thực thi chương trình hoặc các đặc quyền mở rộng của DB nếu nghiệp vụ không cần.

Quyền tối thiểu **không thay thế** parameterization, nhưng có thể giảm mức độ ảnh hưởng khi một lỗ hổng chưa được phát hiện.

### 11.2. Giới hạn công việc

Ngay cả truy vấn được bind đúng vẫn có thể gây quá tải nếu người dùng gửi danh sách ID quá lớn hoặc điều kiện tìm kiếm quá rộng. Cần thêm:

- Giới hạn số phần tử, độ dài và độ phức tạp input.
- Phân trang và giới hạn kết quả.
- Query timeout, quota và rate limit phù hợp.
- Kiểm soát những trường được phép dùng để tìm kiếm hoặc sắp xếp.
- Xem xét chỉ mục và chi phí query theo dữ liệu thực tế.

### 11.3. Thông báo lỗi và log

Không nên trả nguyên thông báo lỗi SQL, schema hoặc stack trace cho người dùng. Log phía server có thể ghi **mã lỗi, route, request ID, loại thao tác** và thông tin cần điều tra theo chính sách; tránh ghi token, mật khẩu hoặc toàn bộ dữ liệu cá nhân không cần thiết.

Lỗi SQL trong log không phải bằng chứng duy nhất về injection: có dạng injection thay đổi kết quả mà không tạo exception. Cần kiểm tra **đường xây query** và hành vi tại database.

## 12. Bảo vệ có khác theo PostgreSQL, MySQL, SQLite và các thư viện không?

Nguyên tắc **tách SQL text và giá trị** tương tự, nhưng API binding khác nhau.

| Công nghệ minh họa | Dạng API tham số hóa thường gặp | Điều cần chú ý |
| --- | --- | --- |
| PostgreSQL với thư viện `pg` (Node.js) | `db.query("... WHERE id = $1", [id])` | Placeholder `$1`, `$2` là cú pháp API cụ thể |
| MySQL client hỗ trợ binding | `execute("... WHERE id = ?", [id])` | Kiểm tra driver, nhất là khác biệt giữa `query` formatting và prepared execution |
| Python DB-API | `cursor.execute(sql, params)` | Kiểu placeholder thay đổi theo driver (`?`, `%s`, named...) |
| JDBC | `PreparedStatement` với phương thức `setXxx` | Không tự nối dữ liệu vào query text trước khi prepare |
| ORM/query builder | API theo trường, điều kiện và giá trị | Tránh escape hatch/raw expression nhận input tùy ý |

Ví dụ Python (kiểu placeholder phù hợp một driver dùng `%s`):

~~~python
# Ví dụ minh họa cơ chế binding; cú pháp placeholder tùy driver.
cursor.execute(
    "SELECT id, email FROM users WHERE email = %s",
    (email,)
)
~~~

Ví dụ Java JDBC:

~~~java
String sql = "SELECT id, email FROM users WHERE email = ?";
try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, email);
    try (ResultSet rows = stmt.executeQuery()) {
        // Xử lý kết quả theo nghiệp vụ.
    }
}
~~~

**Đừng tự chọn cú pháp placeholder từ ví dụ của hệ khác**; hãy dùng API tham số hóa chính thức của driver thực tế. Nếu thư viện thực hiện interpolation ở phía client, phải hiểu cơ chế escaping của nó và tuân thủ hướng dẫn cấu hình được khuyến nghị.

## 13. Kiểm thử: chứng minh dữ liệu không đổi cấu trúc SQL

Kiểm thử SQL injection nên kết hợp **review code** và **kiểm thử hành vi**. Một phản hồi `200 OK`, hoặc việc ứng dụng không phát sinh lỗi SQL, chưa đủ để kết luận an toàn.

### 13.1. Ma trận ca kiểm thử

| Nhóm thử | Biến thể đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| Giá trị bình thường | Email, tên người, keyword hợp lệ | Kết quả đúng hợp đồng |
| Ký tự đặc biệt | Dấu nháy, dấu gạch chéo, ký tự Unicode | Không làm thay đổi SQL structure; được xử lý như giá trị |
| Toán tử và chú thích | Chuỗi trông như SQL syntax trong input dạng text | Không đổi điều kiện query; không mở rộng dữ liệu |
| Số và ID | Chuỗi sai kiểu, số âm, số quá lớn, phần tử mảng | Bị từ chối theo schema hoặc xử lý như giá trị phù hợp |
| Dynamic sort | Tên cột hoặc hướng sắp xếp ngoài allowlist | Bị từ chối; không truyền cú pháp tùy ý |
| Mảng `IN` | Rỗng, max, max+1, phần tử trùng/sai kiểu | Theo hợp đồng; giá trị được bind |
| `LIKE` | Ký tự wildcard `%`, `_` | Không đổi SQL structure; ngữ nghĩa tìm kiếm được định nghĩa rõ |
| Dữ liệu lưu trước đó | Giá trị đặc biệt lưu rồi dùng ở job | Không thành cú pháp SQL khi đọc lại |
| Quyền truy cập | Người dùng B yêu cầu dữ liệu của A | Bị từ chối theo chính sách |
| Batch/timeout | Nhiều request hợp lệ liên tiếp | Không vượt giới hạn tài nguyên |

### 13.2. Kiểm tra cấu trúc câu truy vấn và danh sách giá trị

Một chiến lược hữu ích ở unit test là tách việc **xây câu truy vấn** khỏi việc thực thi:

~~~js
function buildUserLookup(email) {
  return {
    text: "SELECT id, email FROM users WHERE email = $1",
    values: [email]
  };
}

const input = "' OR 1=1 --";
const statement = buildUserLookup(input);

// Cú pháp SQL giữ cố định; payload chỉ nằm trong values.
if (statement.text.includes(input)) {
  throw new Error("unexpected SQL concatenation");
}
if (statement.values[0] !== input) {
  throw new Error("binding lost input value");
}
~~~

Đây là ví dụ giải thích **thuộc tính cần xác minh**; không phải một bài test độc lập chứng minh toàn bộ query engine an toàn. Trong hệ thống thật, cần kiểm tra adapter/driver và gọi database kiểm thử bằng tham số để xác minh các hành vi mong đợi.

Khi xây query động, có thể xác nhận rằng mọi mảnh SQL thay đổi chỉ đến từ danh sách hằng số được phép; còn giá trị client vẫn được lưu ở phần `values`.

### 13.3. Kiểm thử phân quyền riêng

Giữ input đúng kiểu và câu truy vấn đã tham số hóa, nhưng thay danh tính, vai trò hoặc tenant. Kiểm tra:

1. Người dùng không đủ quyền không đọc được bản ghi khác.
2. Người dùng có quyền đọc nhưng không có quyền sửa/xóa không thực hiện được hành động có side effect.
3. Admin của một tenant không truy cập được dữ liệu tenant khác ngoài chính sách.
4. Nếu một batch chứa ID ngoài quyền, kết quả tuân theo chính sách all-or-nothing hoặc partial success đã khai báo.

Việc thử injection và thử phân quyền cần có ca riêng, đồng thời có ca kết hợp để phát hiện khả năng một lỗi làm trầm trọng lỗi khác.

## 14. Tình huống áp dụng

**Tình huống A — Tham số trong WHERE.** Một API nhận `username` và dùng `"WHERE username = '" + username + "'"`. API đã giới hạn 32 ký tự. Có thể coi là an toàn?

**Phân tích:** Không. Giới hạn độ dài không tách dữ liệu khỏi cú pháp. Cần bind `username` như một giá trị trong câu truy vấn cố định. Validation vẫn có ích để kiểm soát hợp đồng tên người dùng.

**Tình huống B — Sort key trên giao diện.** Dropdown chỉ có “Mới nhất” và “Cũ nhất”, nhưng server lấy `req.query.sort` ghép vào `ORDER BY`. Lỗi ở đâu?

**Phân tích:** Ràng buộc ở client có thể bị bỏ qua; giá trị trở thành cú pháp SQL. Server nên cho client chọn khóa như `newest`, ánh xạ sang biểu thức SQL cố định.

**Tình huống C — Query builder trong ORM.** ORM dùng giá trị đã bind để tìm email, nhưng một phần `rawWhere` được ghép từ client. Còn nguy cơ injection?

**Phân tích:** Có. Tính an toàn của đoạn đã bind không tự bảo vệ phần raw SQL có cấu trúc do client kiểm soát. Cần bỏ `rawWhere` hoặc xây nó từ hợp đồng trường/toán tử được phép và bind values.

**Tình huống D — Job đọc lại cấu hình.** Admin tạo một tên báo cáo; API lưu bằng parameterized `INSERT`. Job hôm sau ghép tên báo cáo trực tiếp vào SQL `SELECT`. Đã xử lý đúng ở bước nhập thì có an toàn chưa?

**Phân tích:** Chưa. Đây là nguy cơ **second-order SQL injection**. Tại thời điểm job tạo SQL, giá trị vẫn là dữ liệu không tin cậy cho sink mới.

**Tình huống E — LIKE có wildcard.** API sử dụng `ILIKE $1` và bind pattern từ keyword. Người dùng nhập `%` khiến phạm vi tìm kiếm rộng. Đây có phải SQL injection?

**Phân tích:** Không phải SQL injection nếu cấu trúc truy vấn không đổi. Đây là **ngữ nghĩa wildcard** của pattern. Nếu nghiệp vụ yêu cầu tìm chuỗi nguyên văn, cần escape wildcard của `LIKE`.

**Tình huống F — Đọc được hóa đơn khác tenant.** API dùng SQL với tham số `$1` cho ID nhưng thiếu điều kiện tenant, khiến người dùng xem dữ liệu ngoài quyền. Có thể kết luận SQL injection?

**Phân tích:** Chưa có dấu hiệu input trở thành SQL syntax. Đây phù hợp với **authorization failure**. Cần kiểm tra quyền theo tài nguyên/tenant độc lập với binding.

**Tình huống G — User ID đã parse sang số.** Sau khi `Number(id)` và `Number.isSafeInteger(id)`, một lập trình viên nối số đó vào SQL. Có nên chấp nhận?

**Phân tích:** Với một số đã được kiểm soát chặt, một số trường hợp có thể không tạo SQL injection trực tiếp; tuy nhiên chính sách thống nhất vẫn nên dùng **bind parameters**. Nó giữ ranh giới dữ liệu/cú pháp rõ ràng, giảm nguy cơ khi refactor, thay đổi kiểu hoặc dùng lại helper với input khác.

## 15. Checklist khi review truy vấn SQL

- [ ] Tìm mọi nơi tạo SQL bằng `+`, template interpolation, `join`, formatting hoặc hàm helper.
- [ ] Xác định **nguồn** của mỗi mảnh chuỗi: hằng số server, giá trị client, metadata, file, DB hay service khác.
- [ ] Các giá trị trong `WHERE`, `SET`, `INSERT VALUES`, `LIMIT` và mảng điều kiện có được truyền bằng API binding phù hợp không?
- [ ] Tên bảng/cột, hướng sort, tên biểu thức hoặc toán tử động có được chọn từ allowlist phía server không?
- [ ] ORM/query builder có lệnh `raw` hoặc API cho phép truyền cú pháp client không?
- [ ] Input validation kiểm tra kiểu, schema, độ dài, enum, số phần tử và độ phức tạp theo hợp đồng không?
- [ ] Phân quyền tài nguyên/tenant có được thực thi ở server hoặc tầng dữ liệu phù hợp không?
- [ ] Tài khoản database có quyền tối thiểu và query có giới hạn tài nguyên thích hợp không?
- [ ] Có kiểm thử dữ liệu đặc biệt, cấu trúc query, dynamic sort, `LIKE` và dữ liệu được lưu rồi sử dụng lại không?
- [ ] Khi lỗi xảy ra, log hữu ích để điều tra nhưng phản hồi không làm lộ schema, câu SQL hay bí mật không cần thiết không?

## 16. Ghi nhớ

- **String concatenation gây nguy hiểm khi dữ liệu không tin cậy được ghép vào SQL text mà parser sẽ hiểu là cú pháp.**
- SQL injection là lỗi ở ranh giới **dữ liệu → truy vấn/chỉ thị**, không phụ thuộc việc input xuất phát từ form, header, admin hay database.
- **Parameterized query / prepared statement** là biện pháp chính cho **giá trị**: giữ SQL structure cố định và truyền input qua binding.
- Những thành phần **cú pháp động** như tên cột, tên bảng và hướng `ORDER BY` cần allowlist hoặc API định danh chuyên dụng, vì chúng không phải giá trị SQL thông thường.
- Input validation, quyền tối thiểu và giới hạn tài nguyên giúp phòng vệ theo lớp, nhưng không thay cho parameterization.
- Query tham số hóa vẫn cần **authorization** theo người dùng, hành động, đối tượng và tenant; hai cơ chế giải quyết hai vấn đề khác nhau.
- Kiểm thử cả dữ liệu gửi trực tiếp và dữ liệu **lưu rồi đọc lại**, vì truy vấn nguy hiểm có thể được tạo ở một thời điểm khác với lúc nhập.
