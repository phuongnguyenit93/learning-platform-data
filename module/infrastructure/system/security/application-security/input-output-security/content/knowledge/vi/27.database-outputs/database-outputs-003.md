# Encoding không thay thế query parameterization

Encoding và query parameterization giải quyết hai vấn đề khác nhau. Encoding biểu diễn dữ liệu theo một định dạng hoặc context cụ thể; parameterization giữ giá trị đầu vào tách khỏi cấu trúc câu lệnh SQL. Nếu ứng dụng nối chuỗi người dùng vào SQL, việc URL-encode, HTML-encode, Base64 hoặc tự escape dấu nháy không biến câu lệnh đó thành an toàn.

Để chống SQL injection, hãy dùng prepared statement hoặc API query có bind parameter cho mọi giá trị dữ liệu. Với tên bảng, tên cột, từ khóa hoặc chiều sắp xếp không thể bind như value, hãy chọn từ allowlist cố định do ứng dụng kiểm soát. Khi dữ liệu truy vấn được đưa ra giao diện, tiếp tục encode theo output context, ví dụ HTML text hoặc HTML attribute. Parameterization bảo vệ câu truy vấn; output encoding bảo vệ nơi dữ liệu được hiển thị.

## 1. SQL injection là lỗi trộn code và data

SQL là ngôn ngữ có cấu trúc. Parser phân biệt keyword, identifier, operator, literal và delimiter. Khi ứng dụng tạo SQL bằng cách nối chuỗi, dữ liệu đầu vào có thể thay đổi cấu trúc mà lập trình viên dự định.

Ví dụ không an toàn:

~~~js
const sql = `SELECT id, email FROM users WHERE email = '${email}'`;
const result = await db.query(sql);
~~~

Ở đây `email` được ghép vào source SQL. Nếu giá trị chứa ký tự có ý nghĩa trong SQL string literal, nó có thể làm thay đổi cách parser đọc phần còn lại của câu lệnh. Việc thêm dấu nháy quanh biến không tạo ra ranh giới đáng tin cậy vì chính dữ liệu có thể chứa dấu nháy hoặc cú pháp điều khiển.

SQL injection có thể dẫn đến đọc dữ liệu ngoài quyền, sửa hoặc xóa bản ghi, vượt qua kiểm tra đăng nhập, thay đổi dữ liệu nghiệp vụ hoặc thực hiện thao tác đặc quyền mà tài khoản database được cấp. Mức độ ảnh hưởng phụ thuộc loại database, quyền tài khoản, cấu hình driver và cách ứng dụng xử lý kết quả.

## 2. Parameterization giữ giá trị ngoài cấu trúc SQL

Prepared statement tách câu lệnh SQL khỏi các giá trị sẽ được truyền vào. Ứng dụng gửi câu lệnh có placeholder cùng danh sách parameter qua API của driver; driver/database xử lý các parameter như value, không ghép chúng thành SQL source. Cơ chế truyền cụ thể tùy driver, nhưng hợp đồng bind phải giữ ranh giới giữa cấu trúc câu lệnh và dữ liệu. Giá trị chứa dấu nháy, dấu chấm phẩy hoặc chuỗi trông giống keyword vẫn được xử lý như value, không trở thành cú pháp mới.

Ví dụ an toàn với Node.js và PostgreSQL:

~~~js
const result = await pool.query(
  'SELECT id, email FROM users WHERE email = $1',
  [email]
);
~~~

Placeholder `$1` là vị trí value; `email` được truyền riêng trong mảng parameter. Cú pháp placeholder phụ thuộc driver: PostgreSQL thường dùng `$1`, MySQL và SQLite thường dùng `?`, còn một số thư viện hỗ trợ tên parameter. Hãy theo đúng API của driver đang dùng.

Ví dụ Python với SQLite:

~~~python
cursor.execute(
    'SELECT id, email FROM users WHERE email = ?',
    (email,),
)
row = cursor.fetchone()
~~~

Ví dụ Java JDBC:

~~~java
String sql = "SELECT id, email FROM users WHERE email = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    try (ResultSet rows = statement.executeQuery()) {
        // Đọc kết quả theo schema dự kiến.
    }
}
~~~

Parameterization cần được dùng cho mọi giá trị: chuỗi, số, ngày giờ, boolean, ID, giá trị filter, nội dung tìm kiếm và dữ liệu lấy từ database hoặc message queue. Không chỉ parameterize những field được xem là nguy hiểm.

## 3. Vì sao encoding không thể thay thế parameterization?

Mỗi loại encoding có mục đích riêng:

| Kỹ thuật | Mục đích | Vì sao không chống SQL injection khi nối chuỗi |
|---|---|---|
| URL percent encoding | Biểu diễn dữ liệu trong URL component | Database SQL parser không dùng URL decoding làm quy tắc phân tách code/data |
| HTML encoding | Hiển thị dữ liệu như text trong HTML | SQL parser không hiểu HTML entity như một lớp bảo vệ SQL literal |
| JSON serialization | Tạo JSON hợp lệ | JSON string sau khi nối vào SQL vẫn có thể bị SQL parser diễn giải sai |
| Base64 | Biểu diễn byte dưới dạng ký tự | Không phải cơ chế tách parameter; decode hoặc dùng sai vị trí vẫn có thể tạo SQL |
| SQL string escaping thủ công | Escape một số ký tự theo dialect | Phụ thuộc dialect, charset, mode và cách literal được dựng; dễ thiếu hoặc sai |
| Prepared statement/bind parameter | Truyền value tách khỏi SQL syntax | Đây là cơ chế đúng để ngăn value trở thành cú pháp SQL |

Ví dụ, URL-encode một giá trị trước khi nối vào SQL chỉ biến đổi cách biểu diễn của chuỗi. Nếu ứng dụng decode trước khi query, dữ liệu ban đầu quay lại; nếu không decode, câu truy vấn có thể tìm sai giá trị. Cả hai trường hợp đều không tạo được ranh giới code/data như bind parameter.

HTML-encode một giá trị rồi đưa vào SQL cũng sai mục đích. SQL parser không xem `&apos;` hoặc `&#39;` là dấu nháy SQL theo một quy tắc phổ quát; dữ liệu có thể bị lưu sai hoặc vẫn tạo injection nếu có bước decode khác.

Không tự viết hàm thay dấu nháy, xóa dấu chấm phẩy hoặc loại bỏ chuỗi như `OR`, `SELECT`, `--`. Blacklist không thể mô tả đầy đủ grammar SQL và có thể làm hỏng dữ liệu hợp lệ. Hãy parameterize thay vì cố đoán ký tự nguy hiểm.

## 4. Parameter chỉ dùng cho value, không dùng cho identifier

Bind parameter đại diện cho giá trị dữ liệu. Nó thường không thể thay thế tên bảng, tên cột, keyword, toán tử hoặc phần cú pháp SQL. Ví dụ, `ORDER BY ?` thường sắp xếp theo một value hằng hoặc bị driver/database từ chối; nó không biến parameter thành tên cột.

Khi cần lựa chọn cột sắp xếp, bảng hoặc chiều ASC/DESC, ánh xạ lựa chọn của người dùng sang một tập fragment cố định do ứng dụng định nghĩa:

~~~js
const sortColumns = new Map([
  ['created', 'created_at'],
  ['name', 'display_name']
]);

const sortDirections = new Map([
  ['ascending', 'ASC'],
  ['descending', 'DESC']
]);

const column = sortColumns.get(requestedSort);
const direction = sortDirections.get(requestedDirection);

if (!column || !direction) {
  throw new Error('Unsupported sort option');
}

const result = await pool.query(
  `SELECT id, display_name, created_at
   FROM users
   ORDER BY ${column} ${direction}
   LIMIT $1`,
  [pageSize]
);
~~~

Ở ví dụ này, chỉ các fragment `created_at`, `display_name`, `ASC` và `DESC` đã định nghĩa trong source mới được đưa vào cấu trúc SQL. `pageSize` vẫn là value nên được bind. Không thay allowlist bằng kiểm tra regex lỏng như “chỉ chứa chữ và dấu gạch dưới”; tên hợp lệ về ký tự vẫn có thể là identifier ngoài quyền truy cập.

Nếu database hỗ trợ API quote identifier, có thể dùng nó như lớp hỗ trợ sau khi kiểm tra identifier thuộc allowlist. Quote identifier không thay thế allowlist nghiệp vụ và không nên dùng để chấp nhận tên bảng tùy ý từ người dùng.

## 5. Các trường hợp SQL động thường bị bỏ sót

### Bộ lọc tùy chọn

Với nhiều bộ lọc, tạo các predicate cố định theo lựa chọn đã kiểm tra rồi bind từng value:

~~~js
const predicates = [];
const values = [];

if (typeof filters.status === 'string') {
  values.push(filters.status);
  predicates.push(`status = $${values.length}`);
}

if (filters.ownerId !== undefined) {
  values.push(filters.ownerId);
  predicates.push(`owner_id = $${values.length}`);
}

const where = predicates.length ? `WHERE ${predicates.join(' AND ')}` : '';
const sql = `SELECT id, status, owner_id FROM tasks ${where}`;
const result = await pool.query(sql, values);
~~~

Các đoạn SQL được ghép ở đây là cú pháp cố định do ứng dụng tạo; dữ liệu người dùng chỉ đi qua `values`. Khi số lượng filter lớn, cân nhắc query builder có hỗ trợ bind parameter để tránh tự quản lý placeholder.

### IN clause và danh sách giá trị

Không nối danh sách ID thành chuỗi SQL như `IN (${ids.join(',')})`. Tạo đúng số placeholder bằng query builder hoặc dùng API array parameter của driver/database. Mỗi phần tử phải được bind như một value và giới hạn số phần tử để tránh query quá lớn.

### LIKE và wildcard

Parameterization ngăn value trở thành cú pháp SQL, nhưng không thay đổi ý nghĩa wildcard của `LIKE`. Trong nhiều dialect, `%` và `_` vẫn là wildcard ngay cả khi được bind. Nếu nghiệp vụ muốn tìm chuỗi literal, escape wildcard theo quy tắc dialect và dùng mệnh đề `ESCAPE` phù hợp; vẫn bind kết quả làm parameter. Đây là kiểm soát semantics tìm kiếm, không phải thay thế parameterization.

### Stored procedure và dynamic SQL

Stored procedure không tự động an toàn. Nếu procedure nối input vào chuỗi SQL động rồi thực thi, SQL injection vẫn có thể xảy ra bên trong database. Dùng API thực thi dynamic SQL có parameter riêng, truyền value vào parameter list và chỉ ghép identifier đã allowlist/quote đúng dialect.

### ORM và raw query

ORM thường cung cấp query builder có parameterization, nhưng API raw query có thể có hai dạng: bind parameter an toàn và string interpolation không an toàn. Đọc tài liệu driver/ORM, phân biệt placeholder với template interpolation và kiểm tra query thực tế. Không cho rằng chỉ vì code gọi ORM thì mọi truy vấn đều tự động an toàn.

## 6. Second-order SQL injection

Second-order SQL injection xảy ra khi dữ liệu ban đầu được lưu như dữ liệu bình thường, nhưng một thao tác khác đọc lại rồi nối nó vào câu SQL động. Lúc ghi, ứng dụng có thể không thấy vấn đề; injection chỉ xuất hiện ở một job, báo cáo hoặc chức năng quản trị chạy sau đó.

Ví dụ luồng rủi ro:

1. Người dùng tạo một tên báo cáo hoặc giá trị filter được lưu trong database.
2. Một tác vụ nền đọc giá trị đó.
3. Tác vụ ghép giá trị vào `WHERE`, `ORDER BY` hoặc câu lệnh DDL.
4. Database parse chuỗi đã ghép như SQL source.

Cách phòng vệ vẫn là parameterize query ở mọi lần sử dụng. Không coi dữ liệu lấy từ database là đáng tin chỉ vì nó đã được lưu qua một API có validation. Nếu dữ liệu được dùng làm identifier, map qua allowlist ở thời điểm tạo câu truy vấn.

## 7. Encoding vẫn cần thiết ở các output context khác

Sau khi truy vấn an toàn, dữ liệu database có thể được hiển thị trong HTML, JSON, URL, CSV hoặc log. Parameterization không bảo vệ những điểm xuất này. Một trường được lưu hợp lệ có thể chứa ký tự đặc biệt hoặc markup do người dùng nhập.

| Nơi xuất dữ liệu | Kiểm soát phù hợp |
|---|---|
| HTML text | `textContent` hoặc template auto-escaping |
| HTML attribute | Attribute encoding và thuộc tính có dấu nháy; kiểm tra URL nếu là `href`/`src` |
| JavaScript | Tránh ghép dữ liệu vào source; dùng JSON endpoint hoặc serializer đúng context |
| URL query/path | URL API và encode từng component |
| JSON response | JSON serializer chuẩn và chỉ trả field được phép |
| CSV/spreadsheet | Quy tắc xuất CSV và xử lý formula injection theo mục đích |
| Log | Structured logging, redaction và xử lý ký tự điều khiển |

Ví dụ, một câu truy vấn dùng bind parameter có thể hoàn toàn an toàn trước SQL injection, nhưng kết quả `displayName` vẫn phải được render bằng `textContent` hoặc HTML auto-escaping. Không dùng kết quả database làm HTML chỉ vì database là nguồn nội bộ.

## 8. Charset, collation và SQL escaping thủ công

Tự escape SQL string literal rất dễ sai vì cách diễn giải phụ thuộc dialect, charset kết nối, SQL mode và API thực thi. Một chuỗi có thể được xử lý khác khi connection encoding hoặc chế độ quote thay đổi. Việc encode sang một charset khác cũng có thể làm thay đổi byte hoặc ký tự mà database nhận.

Không dùng một hàm escape tự viết hoặc một hàm từ dialect khác cho mọi database. Nếu một hệ thống legacy bắt buộc phải dựng literal, cần dùng API chính thức của đúng driver/database và có đánh giá chuyên biệt; kế hoạch dài hạn vẫn nên chuyển sang parameterized query.

Collation và normalization còn ảnh hưởng đến so sánh dữ liệu, không phải cơ chế chống injection. Hãy xác định charset kết nối và kiểu cột rõ ràng, nhưng không nhầm chuẩn hóa Unicode hoặc chuyển encoding với parameterization.

## 9. Quyền database là lớp phòng vệ bổ sung

Parameterization là kiểm soát chính cho SQL injection, nhưng tài khoản database vẫn cần quyền tối thiểu:

- Tài khoản đọc chỉ có quyền đọc các schema/bảng cần thiết.
- Tài khoản ghi chỉ có quyền thao tác cần cho chức năng; tránh quyền quản trị hoặc DDL nếu không cần.
- Tách tài khoản cho migration, ứng dụng runtime, báo cáo và job nền khi phù hợp.
- Không chạy ứng dụng bằng tài khoản owner/superuser.
- Giới hạn network access và secret database; không ghi credential vào log.
- Dùng transaction và kiểm tra kết quả để kiểm soát tính toàn vẹn nghiệp vụ.

Quyền tối thiểu giảm tác động nếu còn lỗi, nhưng không làm truy vấn nối chuỗi trở nên an toàn. Một tài khoản ít quyền vẫn có thể làm lộ hoặc sửa dữ liệu mà tài khoản đó được phép truy cập.

## 10. Lỗi triển khai thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| URL/HTML/Base64 encode rồi nối vào SQL | Encoding không tách dữ liệu khỏi SQL grammar | Prepared statement và bind parameter |
| Tự thay dấu nháy hoặc xóa từ khóa SQL | Blacklist thiếu, sai dialect và làm hỏng dữ liệu | Parameterize mọi value |
| Dùng placeholder cho tên cột/bảng | Placeholder đại diện value, không phải identifier | Allowlist identifier và map sang fragment cố định |
| Chỉ parameterize ở API ghi dữ liệu | Job/report có thể nối dữ liệu đã lưu vào SQL | Parameterize ở mọi điểm query, kể cả second-order use |
| Stored procedure nối dynamic SQL | Injection vẫn xảy ra trong database | Parameterize bên trong procedure |
| Tin ORM tự động bảo vệ raw query | String interpolation có thể tạo SQL source | Dùng đúng bind API và review raw query |
| Parameterize LIKE nhưng quên wildcard semantics | `%` và `_` vẫn có ý nghĩa tìm kiếm | Escape wildcard theo dialect nếu cần tìm literal |
| Truy vấn an toàn rồi đưa kết quả vào `innerHTML` | Có thể phát sinh XSS | Output encode theo HTML/JS/URL context |
| Chỉ dựa vào quyền DB thấp | Lỗi injection vẫn tác động dữ liệu được cấp quyền | Kết hợp parameterization và least privilege |

## 11. Kiểm thử và review truy vấn

Kiểm thử cần xác nhận giá trị được truyền như data và không làm thay đổi cấu trúc câu truy vấn. Một số ca nên có:

- Giá trị chứa dấu nháy đơn/kép, dấu gạch chéo ngược, dấu chấm phẩy và chuỗi giống keyword SQL.
- Unicode, dấu kết hợp, ký tự null và chuỗi dài theo giới hạn field.
- Giá trị rỗng, null, số âm, số rất lớn và kiểu dữ liệu sai.
- Query filter tùy chọn, danh sách `IN`, `LIKE`, sort column và sort direction.
- Key không có trong allowlist identifier và giá trị sort bất thường.
- Dữ liệu lưu trước đó được đọc lại trong job, báo cáo hoặc stored procedure.
- Raw query của ORM, dynamic SQL trong stored procedure và query builder.
- Kết quả query được render trong HTML, JSON, CSV và log theo đúng output context.

Trong code review, tìm các API thực thi SQL và dấu hiệu ghép chuỗi: template literal, toán tử `+`, `format`, `sprintf`, `StringBuilder`, raw query và dynamic execution. Với mỗi truy vấn, xác định phần nào là SQL syntax cố định, phần nào là identifier được allowlist và phần nào là value được bind.

Nếu logging query, không ghi parameter chứa mật khẩu, token, thông tin cá nhân hoặc dữ liệu nhạy cảm. Dùng query fingerprint hoặc log đã redaction khi cần điều tra.

## 12. Checklist triển khai

- [ ] Dùng prepared statement hoặc bind parameter cho mọi giá trị dữ liệu trong SQL.
- [ ] Không nối input vào SQL string; không coi URL encoding, HTML encoding, Base64 hoặc escaping thủ công là biện pháp chống SQL injection.
- [ ] Giữ tên bảng, tên cột, keyword và chiều sort cố định hoặc ánh xạ từ allowlist.
- [ ] Giới hạn số phần tử trong `IN`, số filter và kích thước query động.
- [ ] Xử lý `LIKE` wildcard theo semantics nghiệp vụ, đồng thời vẫn bind parameter.
- [ ] Kiểm tra stored procedure, ORM raw query, job nền và second-order SQL injection.
- [ ] Dùng charset/driver API được hỗ trợ; không tự viết SQL escape chung cho nhiều dialect.
- [ ] Cấp quyền database tối thiểu và tách tài khoản theo vai trò khi phù hợp.
- [ ] Sau khi đọc dữ liệu, encode theo HTML, JavaScript, URL, JSON, CSV hoặc log context tương ứng.
- [ ] Kiểm thử giá trị đặc biệt, Unicode, identifier không allowlist và query paths chạy nền.
- [ ] Review mọi điểm thực thi SQL và bảo đảm parameter thực sự được bind bởi driver.
- [ ] Redact dữ liệu nhạy cảm trong query log, exception và telemetry.

Parameterization và encoding không phải hai cách làm thay thế nhau. Bind parameter giữ value tách khỏi SQL syntax và là biện pháp chính để chống SQL injection. Allowlist kiểm soát phần cấu trúc động không thể bind như identifier. Sau khi dữ liệu được đọc ra, output encoding vẫn cần thiết cho context hiển thị. Khi mỗi kỹ thuật được dùng đúng ranh giới, ứng dụng vừa bảo vệ truy vấn database vừa tránh injection ở các đầu ra tiếp theo.
