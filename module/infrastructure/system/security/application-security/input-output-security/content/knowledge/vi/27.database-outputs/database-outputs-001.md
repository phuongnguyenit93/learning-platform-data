# Parameterized query cho dữ liệu đi vào SQL

Ứng dụng thường dùng dữ liệu từ request, biểu mẫu, API hoặc message để truy vấn và cập nhật database. Nếu nối trực tiếp các giá trị đó vào chuỗi SQL, dữ liệu có thể thay đổi cấu trúc câu lệnh thay vì chỉ đóng vai trò giá trị. Đây là nguyên nhân phổ biến của SQL injection: attacker đưa cú pháp SQL vào một đầu vào mà ứng dụng tưởng chỉ là dữ liệu.

Parameterized query giải quyết ranh giới này bằng cách gửi cấu trúc câu SQL và các giá trị tham số riêng biệt. Database driver hoặc database engine xử lý giá trị theo kiểu dữ liệu và vị trí placeholder, không diễn giải chúng như một phần cú pháp SQL. Vì vậy, dữ liệu chứa dấu nháy, dấu gạch ngang hoặc chuỗi giống SQL vẫn được xử lý như giá trị.

Bài học này thuộc phạm vi bảo vệ dữ liệu đi vào database. Trọng tâm là dùng bound parameters cho mọi giá trị động, nhận diện những phần SQL không thể parameterize như tên bảng hoặc hướng sắp xếp, và kiểm tra các đường đi gián tiếp qua ORM, stored procedure, batch query và dynamic SQL.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích SQL injection hình thành khi dữ liệu bị ghép vào cú pháp SQL.
- Viết truy vấn dùng placeholder và bind parameter theo driver.
- Phân biệt parameter value với identifier, keyword và SQL fragment.
- Xử lý an toàn sort column, sort direction, table name và danh sách IN động.
- Hiểu cách parameterization hoạt động với prepared statement và stored procedure.
- Nhận diện API ORM hoặc raw query có thể bỏ qua parameter binding.
- Xử lý LIKE pattern, kiểu dữ liệu, NULL và số lượng tham số đúng cách.
- Kiểm tra authorization và business rule độc lập với parameterization.
- Kiểm thử SQL injection ở cả source query và đường chạy thực tế.

## 1. SQL injection xảy ra như thế nào?

SQL là ngôn ngữ có cú pháp. Dấu nháy, toán tử, comment marker, dấu ngoặc và keyword có thể làm thay đổi ý nghĩa của câu lệnh. Khi ứng dụng ghép input vào SQL string, database nhận một câu lệnh đã bị dữ liệu tác động.

Ví dụ không an toàn:

~~~ts
const sql =
  "SELECT id, email FROM users WHERE email = '" +
  email +
  "'";

const rows = await db.query(sql);
~~~

Nếu email chứa ký tự làm đóng chuỗi và thêm cú pháp SQL, truy vấn cuối cùng có thể khác với ý định ban đầu. Ứng dụng đã cho dữ liệu điều khiển cấu trúc câu lệnh.

Không thể sửa triệt để bằng cách xóa một vài ký tự như dấu nháy hoặc dấu chấm phẩy. SQL có nhiều cú pháp, encoding, kiểu dữ liệu và khác biệt giữa dialect. Một bộ lọc thủ công thường bỏ sót trường hợp hoặc làm hỏng giá trị hợp lệ.

### 1.1 Tách cấu trúc khỏi giá trị

Với parameterized query, SQL text chỉ chứa placeholder tại vị trí giá trị:

~~~sql
SELECT id, email
FROM users
WHERE email = ?
~~~

Giá trị được truyền riêng qua API bind:

~~~ts
const rows = await db.query(
  "SELECT id, email FROM users WHERE email = ?",
  [email]
);
~~~

Driver gửi statement và parameter values theo giao thức của database. Database xử lý placeholder như một giá trị có kiểu, không ghép nội dung của email thành SQL syntax.

### 1.2 So sánh hai cách

| Cách làm | Cách database nhận dữ liệu | Rủi ro |
|---|---|---|
| Nối chuỗi SQL | Một chuỗi SQL đã chứa input | Input có thể thay đổi cú pháp |
| Escape thủ công | Một chuỗi được biến đổi theo quy tắc tự viết | Dễ sai dialect, encoding hoặc context |
| Parameterized query | SQL template và parameter values tách biệt | Giá trị không thể trở thành SQL syntax tại placeholder |

Parameterized query là biện pháp chính để ngăn SQL injection cho giá trị. Validation vẫn cần để kiểm tra kiểu, độ dài, miền giá trị và nghiệp vụ; validation không thay thế parameter binding.

## 2. Placeholder và bind parameter

Mỗi database driver có cú pháp placeholder riêng. Không tự giả định mọi driver dùng dấu hỏi.

| Hệ quản trị / driver thường gặp | Placeholder minh họa |
|---|---|
| PostgreSQL với node-postgres | $1, $2, $3 |
| MySQL và nhiều driver JDBC | ? |
| SQLite | ?, ?1 hoặc tên parameter theo API |
| SQL Server | @name hoặc parameter object theo driver |
| Oracle | :name hoặc positional bind theo driver |

Hãy đọc tài liệu driver và dùng đúng API bind. Không thay placeholder bằng format string, template literal hoặc nối chuỗi.

### 2.1 Ví dụ PostgreSQL với Node.js

~~~ts
const result = await pool.query(
  "SELECT id, status FROM orders " +
    "WHERE customer_id = $1 AND created_at >= $2 AND status = $3",
  [customerId, startDate, status]
);
~~~

Giá trị nằm trong mảng tham số. Không đưa dữ liệu vào chuỗi SQL.

### 2.2 Ví dụ Python với sqlite3

~~~python
cursor.execute(
    "SELECT id, email FROM users WHERE email = ?",
    (email,)
)
rows = cursor.fetchall()
~~~

Dùng tuple hoặc sequence tham số theo API. Không dùng toán tử phần trăm hoặc f-string để đưa input vào SQL:

~~~python
# Không an toàn
sql = "SELECT id FROM users WHERE email = '%s'" % email
cursor.execute(sql)
~~~

### 2.3 Ví dụ Java với JDBC

~~~java
String sql = "SELECT id, email FROM users WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            // Đọc kết quả
        }
    }
}
~~~

PreparedStatement bind giá trị qua setter phù hợp với kiểu dữ liệu. Không tạo câu SQL mới bằng cách nối input vào chuỗi trước khi gọi prepareStatement.

### 2.4 Ví dụ cập nhật dữ liệu

~~~ts
await pool.query(
  "UPDATE profiles SET display_name = $1 WHERE user_id = $2",
  [displayName, authenticatedUserId]
);
~~~

Cả displayName và user ID đều là giá trị parameter. Tuy nhiên, authenticatedUserId phải đến từ context xác thực ở server, không được tin giá trị userId do client tự gửi. Parameterization ngăn injection; nó không tự chứng minh caller có quyền cập nhật hồ sơ đó.

## 3. Parameterization bảo vệ điều gì và không bảo vệ điều gì?

Parameter binding áp dụng cho giá trị tại vị trí mà SQL grammar cho phép một parameter. Nó không thể thay thế tên bảng, tên cột, keyword, toán tử hoặc một đoạn cú pháp tùy ý.

| Thành phần truy vấn | Có thể bind như value? | Cách xử lý |
|---|---|---|
| Email, tên, mô tả | Có | Bound parameter |
| ID, số lượng, ngày tháng | Có | Bound parameter với kiểu phù hợp |
| Giá trị trong điều kiện WHERE | Có | Bound parameter |
| Giá trị INSERT/UPDATE | Có | Bound parameter |
| Tên bảng | Thường không | Allowlist identifier và quote theo dialect |
| Tên cột | Thường không | Allowlist identifier |
| ASC/DESC | Không phải value | Chọn từ enum/allowlist cố định |
| Keyword như SELECT, JOIN | Không | SQL template cố định |
| Toán tử hoặc SQL fragment | Không | Mapping từ lựa chọn được phép sang fragment cố định |
| Nhiều giá trị trong IN | Không thể bind cả danh sách vào một placeholder thông thường | Tạo placeholder theo số lượng hoặc dùng array/table parameter theo driver |

Không cố bind identifier bằng cách đặt placeholder sau FROM hoặc ORDER BY rồi kỳ vọng driver thay nó thành tên cột. Nhiều database sẽ hiểu đó là value hoặc báo lỗi, không phải identifier.

## 4. Dynamic identifier: tên bảng và tên cột

Một số giao diện cho phép chọn cột sắp xếp, bộ lọc hoặc loại báo cáo. Tên cột là SQL identifier, không phải value parameter. Không nối trực tiếp tên cột từ request.

Ví dụ không an toàn:

~~~ts
const sql =
  "SELECT id, email FROM users ORDER BY " +
  request.query.sort;
~~~

Nếu sort chứa cú pháp SQL, câu lệnh có thể bị thay đổi.

### 4.1 Dùng allowlist mapping

Ánh xạ lựa chọn bên ngoài sang identifier cố định do ứng dụng định nghĩa:

~~~ts
const sortColumns = {
  email: "email",
  created: "created_at",
  status: "status"
} as const;

type SortKey = keyof typeof sortColumns;

function getSortColumn(raw: unknown): string {
  if (
    typeof raw !== "string" ||
    !Object.hasOwn(sortColumns, raw)
  ) {
    throw new Error("Unsupported sort field");
  }

  return sortColumns[raw as SortKey];
}
~~~

Sau đó chỉ ghép identifier lấy từ mapping cố định, còn các giá trị khác vẫn bind:

~~~ts
const column = getSortColumn(request.query.sort);
const direction =
  request.query.direction === "desc" ? "DESC" : "ASC";

const result = await pool.query(
  "SELECT id, email, status FROM users ORDER BY " +
    column + " " + direction +
    " LIMIT $1 OFFSET $2",
  [pageSize, offset]
);
~~~

Ở ví dụ này:

- column chỉ có thể là một trong các chuỗi cố định do ứng dụng định nghĩa.
- direction chỉ có thể là ASC hoặc DESC từ lựa chọn được kiểm soát.
- pageSize và offset được bind như giá trị.
- Không ghép raw request string vào SQL.

Nếu dialect yêu cầu quote identifier, dùng API quote identifier của driver hoặc query builder đáng tin cậy. Quoting giúp identifier không phá cú pháp, nhưng không thay thế allowlist: người dùng vẫn không nên được chọn một bảng hoặc cột bất kỳ.

### 4.2 Identifier allowlist theo chức năng

Không dùng một allowlist toàn cục cho mọi endpoint. Endpoint báo cáo có thể cho phép sort theo created_at, còn endpoint người dùng không nên cho phép sort theo password_hash hoặc internal_flag.

Allowlist nên gắn với use case và quyền:

- Chỉ công bố cột cần thiết.
- Ánh xạ tên API ổn định sang tên database nội bộ.
- Không dùng tên cột do client gửi trực tiếp.
- Không cho phép tên schema/table tùy ý.
- Kiểm tra quyền trước khi tạo truy vấn.
- Duy trì mapping trong code hoặc metadata được kiểm soát.

## 5. Danh sách động trong mệnh đề IN

Một placeholder thông thường đại diện cho một giá trị, không tự mở rộng thành nhiều giá trị trong SQL.

Mẫu không đúng kỳ vọng:

~~~sql
SELECT id FROM users WHERE id IN (?)
~~~

Nếu truyền một chuỗi như "1,2,3", database thường coi đó là một value duy nhất chứ không phải ba ID.

### 5.1 Tạo placeholder theo số lượng phần tử

Với driver hỗ trợ positional placeholder:

~~~ts
async function findUsersByIds(ids: number[]) {
  if (ids.length === 0 || ids.length > 500) {
    throw new Error("Invalid number of IDs");
  }

  const placeholders = ids.map((_, index) => "$" + (index + 1)).join(", ");

  const result = await pool.query(
    "SELECT id, email FROM users WHERE id IN (" + placeholders + ")",
    ids
  );

  return result.rows;
}
~~~

Chỉ số placeholder được tạo từ độ dài mảng, không từ nội dung giá trị. Mọi ID vẫn được bind. Cần giới hạn số phần tử để tránh query quá lớn hoặc vượt giới hạn parameter của database.

Nếu mảng rỗng, định nghĩa rõ kết quả nghiệp vụ. Có thể trả danh sách rỗng ngay mà không chạy SQL hoặc dùng predicate luôn false; không tạo IN () vì cú pháp này không hợp lệ trong nhiều dialect.

### 5.2 Dùng array hoặc table-valued parameter khi có hỗ trợ

Một số database và driver hỗ trợ array parameter, unnest, table-valued parameter hoặc temporary table. Các cơ chế này có thể hiệu quả hơn với danh sách lớn.

Hãy dùng API được driver hỗ trợ và bind toàn bộ danh sách như parameter. Không chuyển danh sách thành chuỗi phân cách dấu phẩy rồi nối vào SQL.

## 6. LIKE và wildcard semantics

Parameterization ngăn giá trị trở thành SQL syntax, nhưng không tự thay đổi ý nghĩa wildcard của LIKE. Trong SQL, phần trăm và dấu gạch dưới thường có ý nghĩa khớp nhiều ký tự hoặc một ký tự.

Ví dụ:

~~~ts
const result = await pool.query(
  "SELECT id, title FROM documents WHERE title LIKE $1",
  ["%" + searchTerm + "%"]
);
~~~

Truy vấn này an toàn khỏi SQL injection vì searchTerm được bind. Nhưng nếu sản phẩm muốn tìm chuỗi literal, ký tự % hoặc _ do người dùng nhập vẫn mang ý nghĩa wildcard.

### 6.1 Escape wildcard khi cần tìm literal

Nếu yêu cầu là tìm đúng chuỗi con theo nghĩa literal, escape ký tự wildcard theo dialect và khai báo escape character:

~~~sql
SELECT id, title
FROM documents
WHERE title LIKE $1 ESCAPE '\'
~~~

Ứng dụng cần tạo pattern bằng hàm escape LIKE phù hợp:

~~~ts
function escapeLikeLiteral(value: string): string {
  return value.replace(/[\\%_]/g, "\\$&");
}

const pattern = "%" + escapeLikeLiteral(searchTerm) + "%";

const result = await pool.query(
  "SELECT id, title FROM documents WHERE title LIKE $1 ESCAPE '\\'",
  [pattern]
);
~~~

Cú pháp escape và cách biểu diễn backslash có thể khác giữa database dialect và string literal của ngôn ngữ. Kiểm tra tài liệu database/driver và test trên đúng hệ quản trị. LIKE escaping kiểm soát wildcard semantics; parameter binding vẫn là biện pháp chống SQL injection.

## 7. Kiểu dữ liệu, NULL và chuyển đổi

Bind parameter với kiểu dữ liệu phù hợp giúp database xử lý đúng giá trị và có thể cải thiện kế hoạch truy vấn.

- Dùng integer cho số đếm và ID số.
- Dùng decimal/numeric cho giá trị tiền tệ, tránh float nhị phân khi cần chính xác.
- Dùng date/timestamp API phù hợp với timezone của hệ thống.
- Dùng boolean cho cờ.
- Dùng binary parameter cho dữ liệu byte.
- Dùng NULL thực sự, không dùng chuỗi "NULL".
- Không tự chuyển mọi giá trị thành chuỗi nếu driver có hỗ trợ kiểu cụ thể.

Ví dụ:

~~~ts
await pool.query(
  "INSERT INTO invoices (customer_id, amount, due_at, paid_at) " +
    "VALUES ($1, $2, $3, $4)",
  [customerId, amountDecimal, dueAt, null]
);
~~~

Nếu tham số là null, SQL predicate cần xử lý đúng ngữ nghĩa. Điều kiện column = NULL thường không trả kết quả như mong muốn; dùng IS NULL hoặc xây điều kiện theo logic rõ ràng.

Không dùng giá trị đặc biệt như chuỗi rỗng để đại diện NULL nếu hợp đồng API phân biệt hai trạng thái.

## 8. Prepared statement và vòng đời truy vấn

Parameterized query có thể được driver triển khai bằng prepared statement, extended query protocol hoặc cơ chế bind riêng. Không phải mọi API đều giữ statement đã prepare lâu dài; chi tiết phụ thuộc driver và database.

Các lợi ích thường gặp:

- Tách SQL structure khỏi values.
- Giảm nguy cơ injection khi bind đúng.
- Có thể tái sử dụng statement.
- Có thể giảm chi phí parse/plan trong một số trường hợp.
- Làm code rõ ràng hơn về vị trí dữ liệu.

Không nên tuyên bố prepared statement luôn nhanh hơn. Lợi ích hiệu năng phụ thuộc workload, database, statement cache và kế hoạch thực thi.

### 8.1 Không tái sử dụng statement sai cách

Nếu driver hỗ trợ named prepared statement, tên statement phải ổn định và không do người dùng điều khiển. Quản lý statement cache theo connection pool và vòng đời driver. Không giữ statement hoặc transaction lâu hơn cần thiết.

Với mỗi lần thực thi, truyền parameter values theo API. Không tạo một prepared statement bằng cách nối input vào SQL trước rồi bind thêm một vài giá trị còn lại.

## 9. Stored procedure vẫn có thể có SQL injection

Stored procedure không tự động an toàn. Một procedure có thể nối tham số vào dynamic SQL rồi thực thi.

Ví dụ ý tưởng không an toàn trong procedure:

~~~sql
-- Minh họa hành vi nguy hiểm, không dùng trong production.
SET @sql = CONCAT(
  'SELECT * FROM users WHERE email = ''',
  input_email,
  ''''
);
PREPARE stmt FROM @sql;
EXECUTE stmt;
~~~

Stored procedure cần dùng cơ chế bind parameter của database khi thực thi dynamic SQL. Tên bảng/cột động vẫn phải qua allowlist và quote theo dialect.

Khi review stored procedure:

- Tìm EXECUTE IMMEDIATE, EXEC, PREPARE hoặc hàm dynamic SQL tương đương.
- Kiểm tra mọi giá trị có được bind đúng không.
- Kiểm tra identifier được chọn từ allowlist.
- Kiểm tra procedure có quyền quá rộng hay không.
- Xem xét quyền execute và quyền của owner theo nguyên tắc tối thiểu.
- Kiểm thử với input chứa ký tự và cú pháp SQL đặc biệt.

## 10. ORM và query builder không tự động bảo vệ mọi truy vấn

ORM thường cung cấp API an toàn cho điều kiện có cấu trúc:

~~~ts
const user = await prisma.user.findUnique({
  where: { email }
});
~~~

Query builder cũng thường bind value khi dùng API parameter:

~~~ts
const rows = await knex("users")
  .where({ email })
  .select("id", "email");
~~~

Nhưng raw query hoặc template API có thể cho phép nối chuỗi:

~~~ts
// Không an toàn nếu email do người dùng kiểm soát.
const rows = await prisma.$queryRawUnsafe(
  "SELECT id FROM users WHERE email = '" + email + "'"
);
~~~

Dùng API raw query có tham số theo đúng tài liệu ORM. Ví dụ, tagged-template raw query của một số ORM bind các biểu thức được truyền vào như parameter values; cần xác minh phiên bản và API đang dùng. Không nhầm template literal JavaScript thông thường với tagged template được ORM xử lý, và không xây SQL template động từ input.

Checklist khi review ORM:

- Dùng structured query API cho CRUD thông thường.
- Ưu tiên parameterized raw query nếu cần SQL tùy chỉnh.
- Tránh unsafe/raw string API.
- Không nối input vào SQL fragment.
- Dynamic identifier vẫn cần allowlist.
- Kiểm tra query log và generated SQL khi cần, nhưng không log secret hoặc dữ liệu nhạy cảm.
- Rà soát plugin, extension và helper nội bộ có thể tạo raw SQL.

## 11. Batch query, transaction và nhiều statement

Parameterization cần áp dụng cho từng statement trong batch. Không tạo một chuỗi nhiều statement bằng cách nối input rồi gửi tới driver.

Với transaction:

- Bind mọi giá trị trong từng câu lệnh.
- Dùng transaction API của driver.
- Không ghép input vào tên bảng hoặc câu lệnh commit/rollback.
- Giới hạn thời gian và số lượng thao tác.
- Kiểm tra quyền trước khi thay đổi dữ liệu.
- Đảm bảo rollback khi một bước thất bại.

Nếu driver cho phép multi-statement, cân nhắc tắt tính năng này nếu ứng dụng không cần. Điều đó có thể giảm bề mặt ảnh hưởng khi một đường nối chuỗi SQL còn sót lại, nhưng không thay thế parameterization.

## 12. Second-order SQL injection

Một giá trị có thể được lưu an toàn như dữ liệu nhưng sau đó được đọc lại và nối vào một câu SQL mới. Đây là second-order SQL injection.

Ví dụ:

1. Người dùng nhập tên báo cáo.
2. Ứng dụng lưu tên bằng parameterized INSERT.
3. Một tác vụ sau đó đọc tên báo cáo.
4. Tác vụ nối tên vào dynamic SQL để tạo truy vấn.
5. Dữ liệu được lưu trước đó trở thành cú pháp SQL ở lần sử dụng sau.

Parameterization phải được dùng tại mọi điểm thực thi SQL, không chỉ tại endpoint đầu tiên. Dữ liệu trong database không mặc nhiên đáng tin cậy; nguồn gốc và cách nó được sử dụng mới quyết định rủi ro.

## 13. Validation và authorization vẫn cần thiết

Parameterized query không xác minh giá trị có hợp lệ về nghiệp vụ hay caller có quyền truy cập dữ liệu hay không.

Ví dụ truy vấn có bind customerId an toàn khỏi SQL injection nhưng vẫn có thể cho phép người dùng đọc dữ liệu khách hàng khác nếu không kiểm tra ownership.

Cần tách các lớp:

- **Parameterization:** ngăn value trở thành SQL syntax.
- **Validation:** kiểm tra kiểu, độ dài, miền và format.
- **Authorization:** xác định caller có quyền truy cập tài nguyên.
- **Business rules:** xác nhận thao tác hợp lệ trong trạng thái hiện tại.
- **Least privilege:** giới hạn quyền của database account.

Ví dụ:

~~~ts
const customerId = authenticatedContext.customerId;

const result = await pool.query(
  "SELECT id, total FROM orders WHERE id = $1 AND customer_id = $2",
  [orderId, customerId]
);
~~~

orderId có thể đến từ route nhưng phải validate format. customerId lấy từ context xác thực. Query bind cả hai, đồng thời giới hạn kết quả theo chủ sở hữu. Trong một số kiến trúc, authorization có thể được thực hiện ở service hoặc database policy; phải bảo đảm không có đường bỏ qua.

## 14. Quyền database và tác động khi có lỗi

Parameterization là kiểm soát quan trọng nhưng không phải lý do để database account có quyền rộng.

- Dùng account riêng cho ứng dụng và môi trường.
- Chỉ cấp SELECT/INSERT/UPDATE/DELETE cần thiết.
- Không dùng quyền DBA hoặc owner cho request runtime thông thường.
- Tách migration account khỏi runtime account.
- Giới hạn quyền truy cập schema và function.
- Dùng row-level security nếu phù hợp, nhưng kiểm tra context session được thiết lập an toàn.
- Không lưu credential database trong bundle frontend.
- Rotate secret và giới hạn network access.

Nếu có một lỗi SQL injection ở đường code khác, least privilege có thể giảm phạm vi dữ liệu và thao tác attacker có thể thực hiện.

## 15. Logging và lỗi database

Không trả raw SQL, stack trace hoặc thông tin kết nối database cho client.

Response công khai nên:

- Dùng mã lỗi ổn định.
- Không tiết lộ schema/table nội bộ.
- Không trả parameter values.
- Không trả connection string hoặc server hostname.
- Có request ID để tra cứu sự cố.

Log nội bộ có thể ghi query name hoặc operation ID, thời gian thực thi, row count và mã lỗi. Nếu cần ghi SQL để debug, không đưa secret, token, dữ liệu cá nhân hoặc parameter values nhạy cảm vào log mặc định. Dùng redaction và quyền truy cập phù hợp.

Không log nguyên văn payload độc hại mà không giới hạn và escape control characters; điều đó có thể gây log forging hoặc tăng dung lượng log.

## 16. Kiểm thử parameterized query

Test phải xác nhận giá trị được xử lý như dữ liệu và không thể thay đổi cấu trúc truy vấn.

### 16.1 Unit test và integration test

- Giá trị chứa dấu nháy đơn/kép được lưu và tìm kiếm đúng.
- Chuỗi chứa comment marker, dấu chấm phẩy và keyword SQL không thay đổi cấu trúc truy vấn.
- Unicode và ký tự điều khiển được xử lý theo validation policy.
- Null, số lớn, decimal và timestamp được bind đúng kiểu.
- Dynamic sort chỉ nhận cột và hướng trong allowlist.
- Danh sách IN rỗng, một phần tử và nhiều phần tử có hành vi xác định.
- LIKE wildcard được xử lý đúng yêu cầu literal hoặc pattern.
- Stored procedure dynamic SQL dùng bind parameters.
- ORM raw query không có đường nối chuỗi.
- Request bị từ chối không tạo side effect.
- User không thể đọc dữ liệu tenant hoặc owner khác.

### 16.2 Kiểm tra generated query và driver behavior

Trong môi trường test, có thể kiểm tra SQL template và parameter array riêng biệt hoặc bật query instrumentation của driver. Không cần log raw production parameters để chứng minh parameterization.

Test trên database dialect thực tế. SQLite, PostgreSQL, MySQL và SQL Server có placeholder, kiểu dữ liệu, LIKE escape, identifier quoting và giới hạn parameter khác nhau.

Static analysis có thể phát hiện:

- SQL string concatenation.
- Template literal đưa input vào raw SQL.
- Unsafe ORM method.
- Dynamic SQL trong stored procedure.
- Query API không truyền parameter array/object.
- Identifier được tạo từ request.

Không kết luận an toàn chỉ vì truy vấn chứa dấu hỏi hoặc ký hiệu $1. Cần xác nhận driver thực sự bind parameter qua API tương ứng.

## 17. Các lỗi triển khai thường gặp

- **Escape dấu nháy rồi nối SQL:** escape thủ công dễ sai dialect và encoding.
- **Bind cả tên cột như parameter:** placeholder chỉ dành cho value, không phải identifier.
- **Nối sort direction từ request:** ASC/DESC là cú pháp, phải chọn từ allowlist.
- **Bind một chuỗi CSV cho IN:** database coi đó là một value, không phải danh sách.
- **Dùng ORM rồi mặc định mọi API đều an toàn:** raw/unsafe API có thể bỏ parameter binding.
- **Stored procedure nối input vào dynamic SQL:** procedure vẫn có thể chứa injection.
- **Parameterize ở lần ghi nhưng nối ở lần đọc:** tạo second-order SQL injection.
- **Coi LIKE parameter là literal search:** wildcard % và _ vẫn có ý nghĩa riêng.
- **Không kiểm tra kiểu hoặc miền giá trị:** query an toàn cú pháp nhưng sai nghiệp vụ.
- **Tin user ID từ request:** parameterization không thay authorization.
- **Log toàn bộ parameter values:** có thể làm lộ PII, token hoặc secret.
- **Dùng account database quyền cao:** tăng tác động khi có lỗi ở một đường khác.
- **Test chỉ bằng mock:** không phát hiện khác biệt placeholder và driver behavior.

## 18. Checklist trước khi phát hành

- [ ] Mọi SQL value động được truyền bằng bound parameter.
- [ ] Không nối request data vào SQL string hoặc raw query.
- [ ] Placeholder đúng cú pháp của driver/database đang dùng.
- [ ] Parameter được bind theo kiểu dữ liệu phù hợp.
- [ ] Tên bảng, tên cột và sort direction lấy từ allowlist cố định.
- [ ] Identifier được quote bằng API phù hợp khi cần.
- [ ] Danh sách IN dùng placeholder riêng hoặc array/table parameter an toàn.
- [ ] Danh sách rỗng và danh sách quá lớn được xử lý rõ.
- [ ] LIKE wildcard được escape nếu yêu cầu tìm literal.
- [ ] Stored procedure không nối input vào dynamic SQL.
- [ ] ORM raw/unsafe API được loại bỏ hoặc review riêng.
- [ ] Không có second-order injection ở tác vụ đọc dữ liệu đã lưu.
- [ ] Validation, authorization và business rules chạy độc lập.
- [ ] Database account theo least privilege.
- [ ] Error response không tiết lộ SQL, schema hoặc connection details.
- [ ] Log không ghi parameter nhạy cảm và xử lý control characters.
- [ ] Có integration test trên database dialect thực tế.
- [ ] Static analysis rà soát raw SQL, concatenation và unsafe ORM calls.

## Kết luận

Parameterized query giữ SQL structure tách khỏi dữ liệu đầu vào bằng cách dùng placeholder và bind values qua driver. Đây là biện pháp chính để ngăn giá trị không tin cậy trở thành cú pháp SQL. Mọi value động trong WHERE, INSERT, UPDATE, DELETE và LIMIT/OFFSET cần được bind. Tên bảng/cột, keyword và hướng sort phải được chọn từ allowlist vì chúng là cấu trúc SQL, không phải parameter value. Áp dụng cùng nguyên tắc trong ORM, stored procedure, batch query và các tác vụ sử dụng dữ liệu đã lưu. Kết hợp validation, authorization, least privilege, logging an toàn và integration test trên database thật để bảo vệ toàn bộ đường truy cập dữ liệu.
