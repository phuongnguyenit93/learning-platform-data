# Không nối chuỗi input vào query

Khi ứng dụng truy vấn database, dữ liệu do người dùng gửi phải được xem là **giá trị dữ liệu**, không phải một phần của câu lệnh SQL. Nếu nối chuỗi input vào query, ký tự trong input có thể thay đổi cú pháp mà database thực thi. Đây là nguyên nhân phổ biến của SQL injection: một request được gửi với mục đích tìm kiếm hoặc cập nhật bình thường có thể làm query thực hiện điều kiện, thao tác hoặc phạm vi dữ liệu ngoài dự kiến.

Biện pháp chính là dùng **parameterized query / prepared statement**: viết cấu trúc SQL cố định, đặt placeholder tại vị trí giá trị và truyền dữ liệu qua tham số riêng của driver. Database nhận biết phần nào là câu lệnh và phần nào là dữ liệu. Không tự quote, escape hoặc encode input rồi ghép vào SQL như cách thay thế cho parameter binding.

Parameter binding áp dụng cho giá trị như email, tên, ID, ngày tháng và nội dung tìm kiếm. Nó không thể thay thế tên bảng, tên cột, từ khóa SQL hoặc hướng sắp xếp. Nếu cần lựa chọn các thành phần cấu trúc động, hãy ánh xạ lựa chọn nghiệp vụ qua allowlist gồm các identifier cố định do ứng dụng định nghĩa.

## Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích cách nối input vào query tạo ra SQL injection.
- Viết query có placeholder và bind giá trị bằng API của database driver.
- Phân biệt giá trị có thể bind với identifier hoặc cú pháp SQL cần allowlist.
- Xử lý an toàn danh sách IN, ORDER BY, LIMIT, OFFSET và tìm kiếm LIKE.
- Nhận diện rủi ro trong ORM, raw query, stored procedure và dynamic SQL.
- Phòng tránh second-order SQL injection khi dữ liệu đã lưu được dùng trong query về sau.
- Kết hợp schema validation, authorization, least privilege và kiểm thử hồi quy.

## 1. Vì sao nối chuỗi input nguy hiểm

Giả sử ứng dụng tìm một tài khoản theo email. Cách xây query bằng nối chuỗi:

~~~javascript
const sql =
  "SELECT id, display_name FROM users WHERE email = '" +
  request.body.email +
  "'";

const rows = await database.query(sql);
~~~

Ứng dụng đang trộn hai loại nội dung trong một chuỗi:

- Cú pháp SQL do developer định nghĩa: SELECT, FROM, WHERE.
- Giá trị email do request cung cấp.

Database chỉ nhận được một câu lệnh hoàn chỉnh. Khi giá trị chứa dấu nháy hoặc cú pháp SQL, parser có thể hiểu một phần input như cú pháp thay vì dữ liệu. Việc kiểm tra email ở form không bảo đảm an toàn: validation có thể sai, bị bỏ qua ở endpoint khác hoặc không phù hợp với mọi trường hợp hợp lệ.

### Ví dụ an toàn với parameter binding

~~~javascript
const sql =
  "SELECT id, display_name FROM users WHERE email = $1";

const result = await database.query(sql, [request.body.email]);
~~~

Ở đây $1 là placeholder theo cú pháp của driver. Giá trị email được truyền riêng trong mảng tham số. Driver gửi câu lệnh và giá trị theo giao thức parameterized query; database không diễn giải nội dung email như một phần cú pháp SQL.

Cú pháp placeholder khác nhau giữa các driver:

| Hệ sinh thái | Ví dụ placeholder |
|---|---|
| PostgreSQL | $1, $2 |
| MySQL/MariaDB driver | ? |
| SQL Server | @email hoặc parameter object của driver |
| SQLite | ?, ?1, :email tùy API |

Luôn theo tài liệu của driver đang dùng. Không tự thay placeholder bằng chuỗi trước khi gửi query.

## 2. Parameterized query tách code khỏi data

Prepared statement xác định cấu trúc query trước; parameter binding cung cấp giá trị riêng. Với query có tham số, dấu nháy, dấu chấm phẩy hoặc từ khóa xuất hiện trong dữ liệu không được dùng để sửa cấu trúc câu lệnh.

Ví dụ:

~~~javascript
const sql = [
  "SELECT id, display_name",
  "FROM users",
  "WHERE tenant_id = $1",
  "  AND email = $2",
  "  AND is_active = $3"
].join("\n");

const result = await database.query(
  sql,
  [authenticatedActor.tenantId, validatedEmail, true]
);
~~~

Cấu trúc query do ứng dụng định nghĩa. tenantId lấy từ actor đã xác thực và được dùng trong điều kiện phạm vi dữ liệu; validatedEmail là giá trị đã kiểm tra theo schema. Bind parameter bảo vệ cú pháp, còn xác thực và authorization vẫn quyết định actor có được truy vấn dữ liệu hay không.

### Không thêm dấu nháy quanh placeholder

Placeholder đại diện cho giá trị hoàn chỉnh. Không tự thêm quote:

~~~sql
-- Dùng đúng placeholder theo driver:
WHERE email = $1

-- Không quote placeholder theo cách biến nó thành chuỗi literal:
WHERE email = '$1'
~~~

Trong ví dụ thứ hai, $1 có thể bị database xem như văn bản literal thay vì placeholder, tùy driver và dialect. Để driver xử lý placeholder đúng cách.

### Bind type và schema

Driver có thể suy luận kiểu từ giá trị runtime hoặc nhận type metadata riêng. Hãy dùng kiểu phù hợp với schema database và kiểm tra miền dữ liệu:

- ID số phải là integer hợp lệ trong phạm vi cột.
- UUID phải parse đúng định dạng.
- Timestamp phải được parse theo quy tắc timezone đã công bố.
- Boolean phải là boolean thực tế theo hợp đồng API.
- Decimal tiền tệ cần kiểu và precision phù hợp; tránh chuyển qua floating point nếu có nguy cơ mất chính xác.

Parameter binding ngăn input trở thành cú pháp SQL; nó không thay thế kiểm tra kiểu, miền số, quan hệ nghiệp vụ hoặc quyền truy cập.

## 3. Giá trị bind được, identifier thì không

Một placeholder thông thường chỉ thay thế **giá trị**. Nó không thể thay tên bảng, tên cột, keyword hoặc direction của ORDER BY.

Ví dụ sau không hoạt động theo ý định trong nhiều driver:

~~~sql
SELECT * FROM $1 WHERE id = $2
~~~

Nếu $1 được bind như một giá trị, database không diễn giải nó thành tên bảng. Identifier là một phần cấu trúc của câu lệnh và phải được quyết định trước khi query được parse.

### Dùng allowlist cho tên cột sắp xếp

Không nối trực tiếp sort từ request:

~~~javascript
// Không an toàn: client quyết định identifier SQL
const sql =
  "SELECT id, display_name FROM users ORDER BY " +
  request.query.sort;
~~~

Thay vào đó, ánh xạ lựa chọn nghiệp vụ sang identifier cố định:

~~~javascript
const sortColumns = new Map([
  ["name", "display_name"],
  ["created", "created_at"],
  ["status", "account_status"]
]);

const sortColumn = sortColumns.get(request.query.sort);

if (!sortColumn) {
  throw new Error("Unsupported sort field");
}

const directions = new Map([
  ["asc", "ASC"],
  ["desc", "DESC"]
]);
const direction = directions.get(request.query.direction || "asc");

if (!direction) {
  throw new Error("Unsupported sort direction");
}

const result = await database.query(
  "SELECT id, display_name FROM users ORDER BY " +
    sortColumn + " " + direction +
    " LIMIT $1",
  [validatedLimit]
);
~~~

sortColumn chỉ có thể nhận một trong các identifier do ứng dụng định nghĩa. direction được chuyển thành một trong hai keyword cố định. validatedLimit là giá trị bind và đã được kiểm tra miền. Không có chuỗi identifier hoặc keyword nào được lấy nguyên văn từ request.

Nếu database driver hoặc query builder có API quote identifier, vẫn cần allowlist trước khi dùng. Quoting giúp identifier được parse đúng; nó không quyết định identifier đó có được phép theo nghiệp vụ hay không.

### Không dùng blacklist cho identifier

Một blacklist kiểu cấm dấu cách, dấu chấm phẩy hoặc từ khóa DROP rất dễ bỏ sót các cách biểu diễn SQL hợp lệ khác. Dùng allowlist chính xác. Nếu lựa chọn không nằm trong tập được công bố, từ chối request hoặc dùng mặc định đã định nghĩa.

## 4. Xử lý danh sách IN an toàn

Không nối các phần tử của array thành SQL:

~~~javascript
// Không an toàn
const sql =
  "SELECT id FROM products WHERE id IN (" +
  request.body.ids.join(",") +
  ")";
~~~

Hãy tạo đúng số placeholder dựa trên số phần tử đã kiểm tra, rồi truyền từng giá trị qua tham số:

~~~javascript
const ids = validateProductIds(request.body.ids);

if (ids.length === 0) {
  return [];
}

const placeholders = ids.map((_, index) => "$" + (index + 1)).join(", ");

const result = await database.query(
  "SELECT id, name FROM products WHERE id IN (" +
    placeholders +
    ")",
  ids
);
~~~

Trong ví dụ, nội dung của ids không được ghép vào SQL. Chỉ số lượng placeholder được tạo từ độ dài array; mỗi ID được bind riêng. validateProductIds cần xác nhận đây là array, giới hạn số phần tử, parse từng ID và loại bỏ hoặc từ chối duplicate theo hợp đồng.

Một số driver hỗ trợ bind array hoặc table-valued parameter. Có thể dùng các API đó nếu hiểu rõ semantics và giới hạn. Với danh sách rỗng, quyết định rõ trả về không có kết quả hay bỏ điều kiện theo nghiệp vụ; đừng tạo IN () hoặc vô tình biến thành query không giới hạn.

## 5. LIKE và ký tự wildcard

Parameterized query ngăn input trở thành cú pháp SQL, nhưng không thay đổi ý nghĩa wildcard của LIKE. Trong SQL, % thường khớp chuỗi bất kỳ và _ khớp một ký tự. Nếu tính năng tìm kiếm yêu cầu khớp literal, người dùng có thể nhập wildcard và mở rộng tập kết quả dù không có SQL injection.

Ví dụ dùng parameter binding:

~~~javascript
const pattern = "%" + searchText + "%";

const result = await database.query(
  "SELECT id, title FROM documents WHERE title LIKE $1",
  [pattern]
);
~~~

Query an toàn về phân tách code/data, nhưng % và _ trong searchText vẫn có ý nghĩa wildcard. Nếu muốn tìm literal, escape wildcard theo dialect và chỉ định ESCAPE:

~~~sql
SELECT id, title
FROM documents
WHERE title LIKE $1 ESCAPE '\';
~~~

~~~javascript
function escapeLikeLiteral(value) {
  return value
    .replaceAll("\\", "\\\\")
    .replaceAll("%", "\\%")
    .replaceAll("_", "\\_");
}

const pattern = "%" + escapeLikeLiteral(searchText) + "%";

const result = await database.query(
  "SELECT id, title FROM documents WHERE title LIKE $1 ESCAPE '\\'",
  [pattern]
);
~~~

Ví dụ minh họa dùng backslash làm escape character; cú pháp string literal và cách escape có thể khác theo database/dialect. Kiểm tra tài liệu driver/database và test trên hệ quản trị thực tế. Parameter binding chống SQL injection; escape wildcard chỉ kiểm soát ngữ nghĩa tìm kiếm.

## 6. LIMIT, OFFSET và giá trị điều khiển phân trang

Một số hệ quản trị cho phép bind LIMIT và OFFSET như giá trị; một số query builder có API riêng. Dù vậy, cần validate kiểu và giới hạn miền:

~~~javascript
function parsePageSize(value) {
  if (
    typeof value !== "number" ||
    !Number.isInteger(value) ||
    value < 1 ||
    value > 100
  ) {
    throw new Error("Invalid page size");
  }

  return value;
}
~~~

Sau đó bind giá trị theo cú pháp driver:

~~~javascript
const result = await database.query(
  "SELECT id, title FROM documents ORDER BY created_at DESC LIMIT $1 OFFSET $2",
  [pageSize, offset]
);
~~~

offset cũng cần là integer không âm và có giới hạn để tránh query tốn tài nguyên. Không nối chuỗi số từ client vào SQL chỉ vì trường đó được gọi là số. Nếu dialect không hỗ trợ bind cho vị trí này, dùng API query builder hoặc chuyển đổi thành số nguyên đã kiểm tra rồi serialize theo quy tắc được tài liệu driver xác nhận; không dùng chuỗi thô.

## 7. ORM và query builder không tự động an toàn trong mọi trường hợp

ORM thường cung cấp phương thức có parameter binding:

~~~javascript
const user = await User.findOne({
  where: { email: validatedEmail }
});
~~~

Cách này thường an toàn hơn việc tự dựng SQL vì ORM quản lý placeholder và bind value. Tuy nhiên, nhiều ORM cũng cho phép raw query, literal expression, fragment hoặc dynamic order clause. Những đường escape khỏi abstraction đó cần review riêng.

### Raw query

Dùng API raw có tham số:

~~~javascript
const rows = await sequelize.query(
  "SELECT id, display_name FROM users WHERE email = :email",
  {
    replacements: { email: validatedEmail },
    type: QueryTypes.SELECT
  }
);
~~~

Ví dụ trên minh họa API có cơ chế thay thế/bind tham số của thư viện. Cần đọc tài liệu phiên bản ORM đang dùng để phân biệt replacements với bind parameters thực sự, cách xử lý type và identifier. Không tự nội suy validatedEmail vào template string SQL.

### Query builder

Ưu tiên API như where("email", email) hoặc where({ email }) mà thư viện xác nhận có bind value. Với orderBy, table name hoặc column name, dùng enum/allowlist; không giả định query builder tự validate tên identifier từ input.

### Review code tìm kiếm

Khi review ORM, tìm:

- Raw query và template literal.
- Hàm literal, raw, unsafe hoặc API tương tự.
- Dynamic table/column/order expression.
- Query fragment được lấy từ cấu hình hoặc database.
- API có tùy chọn tắt escaping/binding.
- Cách xử lý list, JSON path, full-text expression và stored query.

Tên ORM hoặc query builder không phải bằng chứng mọi query đều an toàn. Kiểm tra cách thư viện gửi giá trị tới driver.

## 8. Stored procedure và dynamic SQL

Stored procedure có thể giảm việc ứng dụng ghép query, nhưng bản thân procedure vẫn có thể chứa SQL injection nếu xây dynamic SQL bằng nối chuỗi.

### Không an toàn trong procedure

~~~sql
-- Minh họa dạng lỗi: ghép input thành câu lệnh động
SET @sql = CONCAT(
  'SELECT id FROM users WHERE email = ''',
  input_email,
  ''''
);

PREPARE stmt FROM @sql;
EXECUTE stmt;
~~~

Input vẫn được trộn vào cú pháp SQL. Việc query chạy bên trong stored procedure không làm nó tự an toàn.

### Dùng tham số trong dynamic SQL

Với SQL Server, có thể dùng sp_executesql cùng tham số cho giá trị:

~~~sql
DECLARE @sql nvarchar(max) =
  N'SELECT id FROM dbo.Users WHERE email = @email';

EXEC sys.sp_executesql
  @sql,
  N'@email nvarchar(320)',
  @email = @InputEmail;
~~~

Ví dụ giả định InputEmail là tham số đầu vào đã khai báo của procedure. Với database khác, dùng cơ chế bind parameter tương đương. Nếu dynamic SQL cần identifier, ánh xạ qua allowlist và dùng hàm quote identifier đúng dialect. Không đưa raw input vào tên bảng/cột, biểu thức hoặc keyword.

### Quyền thực thi procedure

Kiểm tra quyền của tài khoản database gọi procedure. Stored procedure có thể chạy với quyền owner/definer tùy cấu hình, nên lỗi injection trong procedure có thể có tác động rộng. Dùng quyền tối thiểu, schema riêng và policy thực thi rõ ràng.

## 9. Second-order SQL injection: dữ liệu đã lưu vẫn không đáng tin

Một lỗi khó phát hiện là dữ liệu ban đầu được lưu an toàn bằng parameter binding, nhưng về sau được đọc ra rồi nối vào query động. Khi đó, input cũ có thể trở thành cú pháp SQL ở một luồng khác.

Ví dụ:

1. API nhận tên cột hoặc giá trị lọc từ người dùng.
2. Dữ liệu được lưu vào bảng cấu hình bằng query có bind parameter.
3. Một tác vụ báo cáo đọc cấu hình đó.
4. Tác vụ ghép giá trị đã lưu vào ORDER BY hoặc WHERE như SQL text.

Việc lưu dữ liệu bằng prepared statement ở bước đầu không bảo đảm lần sử dụng sau an toàn. Dữ liệu từ database, cache, file, queue, CMS hoặc dịch vụ khác vẫn phải được xem là untrusted khi được đưa vào query.

Giải pháp:

- Lưu lựa chọn nghiệp vụ như created, name hoặc status, không lưu đoạn SQL.
- Khi đọc lại, ánh xạ lựa chọn qua allowlist hiện tại.
- Bind mọi giá trị tại mỗi lần thực thi query.
- Không lưu SQL fragment do user hoặc tenant cung cấp.
- Nếu cấu hình chứa biểu thức nghiệp vụ, parse bằng grammar riêng và chuyển thành query plan nội bộ đã kiểm soát.

## 10. Parameter binding không thay thế authorization

Một query có bind parameter vẫn có thể trả dữ liệu mà actor không được phép xem nếu điều kiện quyền bị thiếu.

Ví dụ:

~~~javascript
// Có bind parameter nhưng thiếu phạm vi tenant/owner
const result = await database.query(
  "SELECT id, title FROM documents WHERE id = $1",
  [documentId]
);
~~~

Nếu API cho người dùng chọn bất kỳ documentId, query có thể trả tài liệu của người khác. Parameterization chống SQL injection; authorization kiểm tra actor có quyền trên tài nguyên.

Ví dụ có kiểm tra phạm vi:

~~~javascript
const result = await database.query(
  "SELECT id, title FROM documents WHERE id = $1 AND tenant_id = $2",
  [validatedDocumentId, authenticatedActor.tenantId]
);
~~~

Tùy mô hình, cần thêm owner, membership, trạng thái hoặc policy. tenantId phải đến từ actor đã xác thực hoặc context server tin cậy, không lấy từ request rồi mặc nhiên tin.

### Không dùng parameterization để che lỗi mass assignment

Nếu ứng dụng map toàn bộ request vào filter hoặc điều kiện query, người gửi có thể chọn field nhạy cảm. Xác định rõ field được phép tìm kiếm/cập nhật; ánh xạ chúng qua schema và policy. Không để client chọn cột như is_admin, tenant_id hoặc deleted_at chỉ bằng cách gửi tên field.

## 11. Validation, canonicalization và escaping có vai trò riêng

Các lớp kiểm soát không thay thế lẫn nhau:

| Biện pháp | Mục đích | Có thay parameter binding không? |
|---|---|---|
| Input validation | Kiểm tra kiểu, miền và hợp đồng nghiệp vụ | Không |
| Canonicalization | Chuẩn hóa biểu diễn trước khi so sánh/policy | Không |
| SQL parameter binding | Giữ giá trị tách khỏi cú pháp query | Đây là kiểm soát chính cho SQL values |
| Identifier allowlist | Chọn cấu trúc động trong tập cho phép | Cần cho identifier; parameter binding không áp dụng |
| Least privilege | Giới hạn thiệt hại nếu query hoặc ứng dụng có lỗi | Không |
| Output encoding | Bảo vệ khi dữ liệu được đưa vào HTML/JS/URL/log | Không |

Không dùng HTML encoding, URL encoding hoặc JavaScript escaping để làm sạch SQL. Các encoding đó thuộc ngữ cảnh khác. Cũng không dựa vào việc loại bỏ dấu nháy hoặc dấu chấm phẩy. SQL có nhiều quy tắc quote, comment, charset và dialect; tự viết escaping rất dễ sai.

Nếu một hệ thống cũ bắt buộc dùng escaping, cần đánh giá riêng theo driver, charset, SQL mode và database version. Ưu tiên chuyển sang parameter binding thay vì duy trì bộ escape thủ công.

## 12. Least privilege và giới hạn tác động

Parameterization ngăn input thay đổi cú pháp query, nhưng một lỗi authorization, logic hoặc cấu hình database vẫn có thể gây thiệt hại. Tài khoản database của ứng dụng nên có quyền tối thiểu:

- Chỉ truy cập database/schema cần thiết.
- Chỉ có SELECT/INSERT/UPDATE/DELETE cần cho chức năng.
- Không dùng tài khoản ứng dụng có quyền quản trị database.
- Không cấp quyền tạo user, extension, procedure hoặc schema nếu không cần.
- Tách quyền migration khỏi quyền runtime.
- Dùng view hoặc stored procedure có quyền giới hạn khi phù hợp.
- Giới hạn thời gian query, số hàng trả về và kết nối đồng thời.
- Theo dõi query bất thường và lỗi permission mà không ghi bí mật.

Nếu một query bị khai thác hoặc viết sai, least privilege giúp giảm phạm vi truy cập và khả năng thay đổi dữ liệu.

## 13. Error handling và logging

Không trả nguyên database error cho client. Thông báo lỗi có thể tiết lộ:

- Tên bảng, cột, schema và index.
- SQL text hoặc query fragment.
- Đường dẫn database server.
- Phiên bản driver/database.
- Dữ liệu người dùng khác hoặc thông tin nhạy cảm.

Client nên nhận lỗi nghiệp vụ tổng quát cùng correlation ID. Log nội bộ có cấu trúc nên ghi operation name, request ID, actor ID nội bộ phù hợp, duration, outcome và mã lỗi đã phân loại. Không ghi password, access token, session ID hoặc toàn bộ parameter nhạy cảm.

Nếu cần log query để debug, dùng cơ chế redaction của driver/observability tool và chỉ bật trong môi trường được kiểm soát. Không để log trở thành kênh rò rỉ dữ liệu.

## 14. Kiểm thử SQL injection và regression

Kiểm thử cần xác nhận dữ liệu không làm thay đổi cấu trúc query, đồng thời xác minh authorization và semantics nghiệp vụ.

### Các nhóm test

- Giá trị chứa dấu nháy đơn/kép, backslash, comment marker và ký tự Unicode.
- String rỗng, null, giá trị rất dài và kiểu dữ liệu sai.
- Number âm, số thập phân, vượt giới hạn và bigint.
- Array rỗng, array quá lớn, duplicate ID và ID sai định dạng.
- Sort key không nằm trong allowlist; direction lạ.
- Wildcard % và _ trong tìm kiếm literal.
- Dữ liệu đã lưu rồi được dùng lại trong báo cáo hoặc dynamic query.
- Raw query trong ORM và stored procedure có dynamic SQL.
- Request của tenant/user khác nhằm xác minh object-level authorization.

### Tiêu chí PASS

- Input được bind như giá trị; query structure không thay đổi.
- Giá trị không hợp lệ bị từ chối theo schema, không được ép kiểu mơ hồ.
- Identifier chỉ nhận từ allowlist; lựa chọn lạ bị từ chối.
- Query IN không thể mở rộng thành cú pháp SQL.
- Tìm kiếm LIKE tuân thủ semantics literal hoặc wildcard đã công bố.
- Actor không đọc hoặc sửa dữ liệu ngoài phạm vi quyền.
- Second-order path cũng dùng parameter binding/allowlist.
- Lỗi trả cho client không lộ SQL hoặc chi tiết schema.
- Test chạy trên database engine/version thực tế mà ứng dụng hỗ trợ.

### Kiểm tra bằng query logging hoặc tracing

Trong test environment, có thể quan sát query template và danh sách parameter đã redacted để xác minh driver dùng bind parameters. Không ghi parameter nhạy cảm nguyên văn. Nếu tracing chỉ hiển thị query đã nội suy để phục vụ debug, cần xác minh ở tầng driver hoặc test instrumentation rằng giá trị được gửi tách biệt.

## 15. Ví dụ tổng hợp: tìm kiếm và sắp xếp tài liệu

~~~javascript
const sortColumns = new Map([
  ["title", "title"],
  ["created", "created_at"]
]);

const sortColumn = sortColumns.get(request.query.sort || "created");

if (!sortColumn) {
  throw new Error("Unsupported sort field");
}

const pageSize = parsePageSize(request.query.pageSize);
const offset = parseOffset(request.query.offset);

const result = await database.query(
  "SELECT id, title, created_at " +
    "FROM documents " +
    "WHERE tenant_id = $1 AND title LIKE $2 " +
    "ORDER BY " + sortColumn + " DESC " +
    "LIMIT $3 OFFSET $4",
  [
    authenticatedActor.tenantId,
    "%" + escapeLikeLiteral(validatedSearchText) + "%",
    pageSize,
    offset
  ]
);
~~~

Thiết kế này minh họa các ranh giới:

- tenant_id lấy từ actor đã xác thực và bind như giá trị.
- Search text được validate và bind; wildcard được escape theo policy literal.
- Sort column được chọn từ Map, không lấy raw identifier từ request.
- Page size và offset được parse, giới hạn miền rồi bind.
- Query structure được định nghĩa trong mã nguồn.

Trong ứng dụng thực tế, cần dùng cú pháp placeholder và hàm escape LIKE phù hợp database/driver. Cần kiểm tra quyền truy cập tài liệu và các filter khác theo policy; ví dụ chỉ minh họa một truy vấn đọc.

## 16. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Nối input vào SQL string | Input có thể trở thành cú pháp SQL | Prepared statement và bind parameters |
| Escape dấu nháy bằng replace | Không bao phủ dialect, charset và mọi vị trí | Không tự escape; bind giá trị |
| Quote placeholder | Có thể biến placeholder thành literal | Dùng cú pháp placeholder của driver |
| Bind tên cột hoặc tên bảng | Placeholder thường chỉ dành cho value | Identifier allowlist và API quote đúng dialect |
| Nối ORDER BY từ query param | Client có thể điều khiển SQL structure | Map sort key và direction sang hằng số |
| Nối array vào IN (...) | Phần tử có thể thay đổi query | Placeholder riêng hoặc array parameter API |
| Nghĩ LIKE đã an toàn hoàn toàn | Wildcard vẫn thay đổi phạm vi tìm kiếm | Escape %/_ nếu cần literal search |
| ORM được coi là tự an toàn | Raw/literal fragment có thể bỏ qua binding | Review raw API và dùng bind/replacements đúng cách |
| Stored procedure ghép dynamic SQL | Procedure vẫn có thể bị injection | Bind giá trị trong dynamic SQL |
| Chỉ bind khi ghi database | Dữ liệu lưu có thể bị nối vào query sau này | Parameterize mỗi lần sử dụng |
| Bind nhưng bỏ tenant/owner check | Query vẫn có thể trả dữ liệu trái phép | Authorization theo actor và resource |
| Dùng database account quá quyền | Lỗi query có tác động lớn | Least privilege và tách runtime/migration |
| Trả SQL error cho client | Rò schema và chi tiết triển khai | Lỗi tổng quát, correlation ID và log redacted |

## 17. Checklist thiết kế và code review

- [ ] Query có cấu trúc cố định; mọi giá trị từ request được bind qua driver.
- [ ] Không nối, nội suy hoặc format input vào SQL string.
- [ ] Không tự escape dấu nháy hoặc dùng HTML/URL encoding cho SQL.
- [ ] Placeholder không bị quote và đúng cú pháp driver/database.
- [ ] Kiểu dữ liệu và miền giá trị được validate trước khi bind.
- [ ] Identifier động như table, column, sort direction và operator chỉ được chọn qua allowlist.
- [ ] Query IN dùng placeholder riêng hoặc API array parameter; xử lý array rỗng và giới hạn số phần tử.
- [ ] LIKE có policy rõ cho wildcard % và _.
- [ ] LIMIT/OFFSET được kiểm tra kiểu, miền và bind theo dialect.
- [ ] ORM raw query, literal fragment và query builder dynamic identifier được review riêng.
- [ ] Stored procedure không ghép input vào dynamic SQL; dùng parameter binding bên trong procedure.
- [ ] Dữ liệu lấy từ database, cache, queue hoặc CMS vẫn được coi là untrusted khi tạo query sau này.
- [ ] Query có tenant/owner/object-level authorization theo actor đã xác thực.
- [ ] Không map toàn bộ request vào filter hoặc entity database.
- [ ] Database runtime account có quyền tối thiểu; migration dùng credential riêng.
- [ ] Error response không lộ SQL/schema; log không chứa bí mật hoặc parameter nhạy cảm.
- [ ] Có regression test cho type mismatch, quote, wildcard, dynamic identifier, array, second-order injection và authorization.

## Kết luận

Không nối chuỗi input vào query là nguyên tắc cốt lõi để ngăn SQL injection. Hãy giữ SQL structure cố định, bind mọi giá trị bằng prepared statement và chỉ chọn identifier động qua allowlist. Parameter binding không thay thế validation, authorization hoặc giới hạn nghiệp vụ; dữ liệu đã lưu vẫn không đáng tin khi được dùng lại, và stored procedure/ORM raw query vẫn có thể mắc lỗi nếu tự ghép SQL. Kết hợp least privilege, logging có redaction và regression test trên database thực tế để giữ ranh giới code/data ở mọi đường truy vấn.
