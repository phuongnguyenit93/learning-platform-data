# Stored procedure và ORM không tự động an toàn mọi trường hợp

## Mục tiêu

Stored procedure và ORM thường giúp ứng dụng tổ chức truy cập database rõ ràng hơn. Stored procedure có thể đóng gói logic ở database; ORM có thể tạo câu truy vấn từ model và biểu thức có kiểu. Tuy nhiên, cả hai vẫn có thể tạo SQL injection nếu dữ liệu không tin cậy được ghép vào câu SQL, nếu API raw query được dùng sai, hoặc nếu procedure tự xây dựng dynamic SQL không an toàn.

An toàn phụ thuộc vào cách câu truy vấn được tạo và thực thi. Giá trị dữ liệu phải được truyền như parameter riêng biệt với cú pháp SQL. Những thành phần không thể bind bằng parameter — chẳng hạn tên bảng, tên cột, hướng sắp xếp hoặc một đoạn biểu thức SQL — phải được chọn từ allowlist do ứng dụng kiểm soát.

Sau bài học này, bạn có thể:

- Giải thích vì sao stored procedure và ORM không phải bảo đảm tự động chống SQL injection.
- Nhận diện dynamic SQL nguy hiểm bên trong stored procedure.
- Dùng parameter binding cho truy vấn ORM và raw SQL.
- Allowlist tên cột, bảng, sort direction và các thành phần cú pháp không thể bind.
- Phân biệt SQL injection với lỗi authorization, tenant isolation và business logic.
- Kiểm thử truy vấn, quyền database và các đường gọi procedure/ORM trong thực tế.

## 1. Stored procedure và ORM giải quyết vấn đề gì?

Stored procedure là chương trình được lưu và thực thi trong database. Ứng dụng gọi procedure bằng tên cùng các tham số. Nếu procedure dùng tham số đúng cách và không ghép dữ liệu vào SQL động, nó có thể giúp tập trung logic, kiểm soát quyền thực thi và giảm việc ứng dụng tự tạo câu truy vấn.

ORM (Object-Relational Mapping) ánh xạ model và quan hệ đối tượng sang bảng, cột và truy vấn database. Các API truy vấn có tham số của ORM thường tự bind giá trị, giúp giảm nhu cầu nối chuỗi SQL thủ công.

Nhưng cả hai công nghệ vẫn có những đường thực thi có thể đưa dữ liệu vào cú pháp SQL:

- Stored procedure dùng `EXEC` hoặc `EXECUTE IMMEDIATE` với chuỗi SQL được nối từ tham số.
- ORM cung cấp API raw SQL, native query, expression hoặc query builder có thể nhận chuỗi SQL thô.
- Tên cột, tên bảng và `ORDER BY` được tạo từ đầu vào người dùng.
- Một bộ lọc được xây dựng bằng cách nối điều kiện hoặc fragment SQL.
- Procedure hoặc ORM chạy với quyền database quá rộng, làm tăng tác động khi có lỗi.

Vì vậy, cần review câu SQL cuối cùng và cách giá trị được truyền vào, không chỉ dựa vào việc code có dùng ORM hoặc gọi stored procedure.

## 2. Parameter binding là ranh giới giữa dữ liệu và cú pháp

SQL injection xảy ra khi dữ liệu không tin cậy làm thay đổi cấu trúc câu SQL. Cách phòng vệ chính là dùng prepared statement hoặc parameterized query để database nhận cú pháp truy vấn và giá trị tham số tách biệt.

Ví dụ truy vấn có tham số:

```sql
SELECT id, display_name
FROM users
WHERE account_id = @account_id;
```

Ứng dụng bind `account_id` như một giá trị. Dù giá trị chứa dấu nháy hoặc chuỗi giống cú pháp SQL, database vẫn xử lý nó như dữ liệu của parameter.

Ví dụ không an toàn:

```text
sql = "SELECT id FROM users WHERE account_id = '" + accountId + "'"
execute(sql)
```

Ở đây `accountId` trở thành một phần của câu SQL trước khi database parse. Escape thủ công dấu nháy hoặc xóa một vài ký tự không phải biện pháp thay thế parameter binding; cách escape có thể khác theo database, encoding, chế độ SQL và vị trí cú pháp.

Parameter binding bảo vệ giá trị. Nó thường không thể thay thế tên bảng, tên cột, keyword, toán tử hoặc hướng sắp xếp. Những phần này cần được chọn từ cấu trúc cố định hoặc allowlist.

## 3. Stored procedure vẫn có thể chứa SQL injection

### 3.1. Procedure dùng tham số an toàn

Stored procedure sau nhận một giá trị và dùng nó trong điều kiện truy vấn:

```sql
CREATE PROCEDURE GetUserByEmail
    @email NVARCHAR(320)
AS
BEGIN
    SET NOCOUNT ON;

    SELECT user_id, display_name
    FROM dbo.Users
    WHERE email = @email;
END;
```

Ứng dụng gọi procedure bằng parameter binding:

```text
command = database.createCommand("GetUserByEmail")
command.type = StoredProcedure
command.addParameter("@email", email)
execute(command)
```

Tên procedure và tham số được truyền riêng khỏi dữ liệu. Procedure dùng `@email` trực tiếp trong biểu thức so sánh, vì vậy giá trị không thay đổi cú pháp câu truy vấn.

### 3.2. Dynamic SQL nối chuỗi trong procedure

Một stored procedure có thể tạo dynamic SQL bằng cách ghép chuỗi:

```sql
CREATE PROCEDURE SearchUsers
    @name NVARCHAR(200)
AS
BEGIN
    DECLARE @sql NVARCHAR(MAX);

    SET @sql = N'SELECT user_id, display_name FROM dbo.Users '
             + N'WHERE display_name = N''' + @name + N'''';

    EXEC(@sql);
END;
```

Đây là cách làm nguy hiểm: `@name` được nối vào chuỗi SQL rồi chuỗi đó được parse và thực thi. Stored procedure không tự động làm cho dữ liệu an toàn; lỗi injection vẫn tồn tại bên trong database.

Trong SQL Server, nếu cần dynamic SQL, hãy dùng `sp_executesql` và bind giá trị:

```sql
CREATE PROCEDURE SearchUsers
    @name NVARCHAR(200)
AS
BEGIN
    DECLARE @sql NVARCHAR(MAX) =
        N'SELECT user_id, display_name FROM dbo.Users '
      + N'WHERE display_name = @name';

    EXEC sys.sp_executesql
        @sql,
        N'@name NVARCHAR(200)',
        @name = @name;
END;
```

Chuỗi SQL động chứa placeholder; giá trị `@name` được truyền riêng vào `sp_executesql`. Cách này giữ dữ liệu tách khỏi cú pháp. Tên procedure, bảng và cột trong ví dụ là hằng số do nhà phát triển định nghĩa.

### 3.3. Dynamic identifier không thể bind như value

Một số chức năng cần chọn cột sắp xếp hoặc bảng theo loại báo cáo. Parameter placeholder không thể thay thế identifier trong SQL:

```sql
-- Không có tác dụng như bind value:
SELECT id, display_name FROM @tableName;
```

Không khắc phục bằng cách nối trực tiếp tên do người dùng gửi. Hãy ánh xạ lựa chọn bên ngoài sang identifier cố định:

```sql
DECLARE @sortColumn SYSNAME;

SET @sortColumn = CASE @sortKey
    WHEN N'name' THEN N'display_name'
    WHEN N'created' THEN N'created_at'
    ELSE NULL
END;

IF @sortColumn IS NULL
    THROW 50001, 'Unsupported sort field', 1;

DECLARE @direction NVARCHAR(4) =
    CASE WHEN @sortDirection = N'desc' THEN N'DESC' ELSE N'ASC' END;

DECLARE @sql NVARCHAR(MAX) =
    N'SELECT user_id, display_name FROM dbo.Users ORDER BY '
    + QUOTENAME(@sortColumn) + N' ' + @direction;

EXEC sys.sp_executesql @sql;
```

Trong ví dụ, cột được chọn từ danh sách cố định và được quote bằng `QUOTENAME`; hướng sắp xếp được tạo từ hai giá trị cố định. Không đưa raw `sortKey` hoặc `sortDirection` vào SQL. `QUOTENAME` hỗ trợ quote identifier trong SQL Server nhưng không thay thế allowlist; allowlist vẫn cần để giới hạn cột mà chức năng cho phép.

## 4. ORM không tự động an toàn ở mọi API

### 4.1. Query API có parameter binding

ORM thường có API truy vấn theo model hoặc expression. Ví dụ khái quát:

```javascript
const users = await User.findAll({
  where: { email: request.query.email }
});
```

Khi ORM tạo truy vấn có parameter binding đúng, giá trị email được truyền riêng khỏi câu SQL. Tuy nhiên, cần xác nhận hành vi của ORM và phiên bản đang dùng; không suy luận rằng mọi method có tên `query`, `where` hoặc `literal` đều tự động bind an toàn.

### 4.2. Raw query cần bind parameter rõ ràng

Raw SQL vẫn có thể an toàn nếu dùng API bind parameter đúng cách:

```javascript
const rows = await db.query(
  "SELECT id, display_name FROM users WHERE email = :email",
  {
    replacements: { email: request.query.email },
    type: QueryTypes.SELECT
  }
);
```

Đây là ví dụ theo phong cách một số ORM JavaScript. Cú pháp placeholder và cách bind phụ thuộc thư viện; hãy dùng đúng API được tài liệu chính thức hỗ trợ. Tránh tạo chuỗi SQL bằng template literal hoặc nối chuỗi với dữ liệu request.

Ví dụ không an toàn:

```javascript
const sql = `SELECT * FROM users WHERE email = '${request.query.email}'`;
const rows = await db.query(sql);
```

Ở đây ORM chỉ là lớp gửi chuỗi SQL xuống database; nó không thể tự đoán phần nào là dữ liệu cần bind.

### 4.3. Các API raw expression và literal

Nhiều ORM cung cấp API như `literal`, `raw`, `unsafe`, native query hoặc expression tùy chỉnh để biểu diễn hàm SQL và fragment phức tạp. Các API này thường đưa cú pháp SQL do nhà phát triển cung cấp vào câu truy vấn. Nếu nội dung của literal được tạo từ dữ liệu người dùng, nguy cơ injection vẫn còn.

Quy tắc:

- Chỉ dùng raw/literal cho fragment SQL cố định trong source code.
- Bind mọi giá trị dữ liệu riêng biệt.
- Không cho client gửi trực tiếp tên cột, toán tử hoặc fragment SQL.
- Nếu cần lựa chọn cấu trúc, ánh xạ lựa chọn sang enum hoặc metadata cố định.
- Review các helper tự viết để bảo đảm chúng không nối dữ liệu vào SQL.

## 5. Sort, filter, table và column cần allowlist

Các trường hợp sau thường không thể dùng parameter placeholder để thay thế trực tiếp:

- Tên bảng hoặc schema.
- Tên cột trong `SELECT`, `GROUP BY` hoặc `ORDER BY`.
- Hướng `ASC`/`DESC`.
- Tên hàm hoặc toán tử SQL.
- Fragment điều kiện, join hoặc biểu thức được tạo động.

Giải pháp là ánh xạ giá trị đầu vào sang lựa chọn cố định:

```javascript
const sortColumns = new Map([
  ["name", "display_name"],
  ["created", "created_at"],
  ["status", "account_status"]
]);

const sortColumn = sortColumns.get(request.query.sort);
if (!sortColumn) {
  throw new Error("Unsupported sort field");
}

const direction = request.query.direction === "desc" ? "DESC" : "ASC";

const rows = await db.query(
  `SELECT user_id, display_name FROM users ORDER BY ${sortColumn} ${direction}`
);
```

Trong ví dụ, nội suy chuỗi chỉ chứa tên cột đã lấy từ `Map` cố định và hướng sắp xếp được tạo từ hai hằng số. Không nội suy giá trị do người dùng gửi. Nếu cần thêm filter value, hãy bind bằng parameter riêng.

Không dùng object thường làm allowlist nếu key do người dùng có thể là các property đặc biệt; dùng `Map`, `Set` hoặc kiểm tra own-property phù hợp. Allowlist cũng phải phản ánh quyền nghiệp vụ: một cột có thể tồn tại trong database nhưng không được phép cho người dùng hiện tại sắp xếp hoặc lọc.

## 6. Các trường hợp ORM thường bị dùng sai

| Mẫu code | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Nối chuỗi SQL trong `query()` | Giá trị có thể thay đổi cú pháp | Dùng bind/replacements/parameter API |
| `literal(userInput)` hoặc `raw(userInput)` | Chèn trực tiếp fragment SQL | Chỉ dùng literal cố định; bind value riêng |
| Nối tên cột từ request vào `ORDER BY` | Identifier injection hoặc truy cập cột ngoài policy | Map enum sang identifier cố định |
| Tạo điều kiện bằng chuỗi `where` | Cú pháp và dữ liệu bị trộn | Dùng expression builder có tham số |
| Dùng toán tử/filter do client gửi | Client có thể chọn toán tử hoặc cấu trúc ngoài dự kiến | Allowlist field và operator theo schema |
| Dùng `LIKE` với wildcard tùy ý | Người dùng có thể mở rộng phạm vi tìm kiếm hoặc gây tải lớn | Bind parameter và escape wildcard nếu nghiệp vụ yêu cầu literal match |
| Dùng API bulk/raw update không kiểm tra field | Cập nhật cột ngoài quyền hoặc mass assignment | Allowlist field được phép cập nhật và kiểm tra quyền |
| Gọi procedure với quyền admin | Lỗi trong procedure có tác động lớn | Dùng execution context và quyền tối thiểu |

Parameter binding chống thay đổi cú pháp SQL; nó không tự giới hạn kết quả nghiệp vụ, không kiểm soát cột được cập nhật và không thay thế authorization.

## 7. LIKE, wildcard và semantics nghiệp vụ

Parameterized query bảo vệ cấu trúc SQL nhưng không tự động làm cho ký tự `%` và `_` trở thành ký tự tìm kiếm literal trong `LIKE`. Hai ký tự này là wildcard theo semantics của SQL.

Ví dụ:

```sql
SELECT product_id, name
FROM Products
WHERE name LIKE @pattern;
```

Nếu ứng dụng muốn người dùng tìm chuỗi literal, cần escape wildcard theo quy tắc của database và dùng `ESCAPE` phù hợp. Nếu muốn hỗ trợ wildcard, hãy công bố rõ semantics và giới hạn độ rộng tìm kiếm để tránh truy vấn quá tốn tài nguyên.

Đây là khác biệt giữa SQL injection và logic tìm kiếm. Parameter binding vẫn giữ cấu trúc truy vấn an toàn, nhưng ứng dụng cần xác định người dùng có được phép sử dụng wildcard hay không.

## 8. Stored procedure, quyền database và execution context

Stored procedure có thể giúp kiểm soát quyền nếu database được cấu hình phù hợp. Ví dụ, ứng dụng có thể chỉ được cấp quyền `EXECUTE` trên một số procedure thay vì quyền đọc/ghi trực tiếp mọi bảng. Nhưng điều đó phụ thuộc ownership chaining, execution context, quyền được cấp và cách procedure truy cập object.

Hãy rà soát:

- Procedure chạy dưới quyền caller hay quyền owner/định danh khác?
- Có `EXECUTE AS`, definer rights hoặc cơ chế tương đương không?
- Procedure có dynamic SQL chạy trong context quyền rộng không?
- Ứng dụng có được cấp quyền `db_owner`, superuser hoặc quyền DDL không cần thiết không?
- Procedure có kiểm tra tenant, owner và quyền trên bản ghi hay chỉ dựa vào ID do client gửi?
- Có thể cấp quyền tối thiểu theo database role và procedure cụ thể không?

Quyền thực thi procedure không tự chứng minh người dùng cuối được phép đọc hoặc sửa mọi bản ghi mà procedure có thể truy cập. Ứng dụng vẫn phải xác thực người dùng và kiểm tra authorization theo đối tượng/tenant.

## 9. ORM và stored procedure không thay thế authorization

Một truy vấn được parameterize hoàn toàn vẫn có thể trả dữ liệu sai người nếu điều kiện phân quyền thiếu. Ví dụ:

```sql
SELECT order_id, total
FROM Orders
WHERE order_id = @order_id;
```

Truy vấn này có thể chống SQL injection, nhưng nếu không kiểm tra `tenant_id` hoặc owner, người dùng có thể truy cập đơn hàng của tenant khác bằng cách thay `order_id`.

Một truy vấn phù hợp hơn có thể ràng buộc cả định danh tài nguyên và tenant từ phiên đã xác thực:

```sql
SELECT order_id, total
FROM Orders
WHERE order_id = @order_id
  AND tenant_id = @authenticated_tenant_id;
```

`@authenticated_tenant_id` phải đến từ identity/authorization context đã được xác minh ở server, không lấy nguyên từ request body hoặc query string. Với hệ thống có row-level security, hãy cấu hình và kiểm thử policy database cùng các đường truy cập procedure/ORM.

## 10. Stored procedure và ORM có thể tạo second-order injection

Second-order SQL injection xảy ra khi dữ liệu được lưu trước đó rồi được dùng trong một câu SQL động ở request hoặc tác vụ khác. Dữ liệu có thể đã qua validation khi ghi, nhưng validation đó không làm nó an toàn để ghép vào SQL sau này.

Ví dụ luồng:

1. Người dùng lưu một giá trị tên báo cáo hoặc bộ lọc vào database.
2. Một tác vụ nền đọc giá trị đó.
3. Tác vụ tạo dynamic SQL bằng cách nối giá trị đã lưu vào câu truy vấn.
4. Database parse và thực thi chuỗi SQL mới.

Nguồn dữ liệu có thể là database, queue, file cấu hình hoặc bảng quản trị; nếu giá trị có thể bị người dùng ảnh hưởng, hãy xem nó là không tin cậy khi đưa vào SQL. Bind parameter ở thời điểm truy vấn sử dụng; không dựa vào việc dữ liệu đã được lưu lâu hoặc do ORM ghi vào.

## 11. Logging và lỗi truy vấn

ORM và database driver có thể log câu SQL, parameter hoặc exception. Cần tránh để log làm lộ mật khẩu, token, dữ liệu cá nhân hoặc nội dung nhạy cảm trong query parameter.

Các nguyên tắc:

- Không bật log đầy đủ parameter trong production nếu chưa có policy bảo vệ dữ liệu.
- Che hoặc loại bỏ giá trị nhạy cảm trước khi ghi log.
- Dùng structured logging để tách query identifier, duration, status và correlation ID.
- Không trả lỗi SQL chi tiết, tên bảng nội bộ, stack trace hoặc câu truy vấn cho client.
- Ghi nhận mã lỗi chung cho người dùng và lưu chi tiết giới hạn trong hệ thống log có quyền truy cập.

Parameter binding không tự bảo vệ log; giá trị bind vẫn có thể xuất hiện trong trace, APM hoặc exception message tùy cấu hình driver.

## 12. Kiểm thử stored procedure và ORM

Kiểm thử phải bao gồm cả cách ứng dụng tạo truy vấn và cách database thực thi procedure:

| Nhóm | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| Parameter binding | Giá trị chứa dấu nháy, dấu gạch chéo và chuỗi giống SQL | Được xử lý như dữ liệu; cấu trúc truy vấn không đổi |
| Stored procedure | Tham số được truyền vào điều kiện SQL tĩnh | Không nối tham số vào chuỗi SQL |
| Dynamic SQL | Procedure dùng dynamic SQL cho value | Placeholder và `sp_executesql`/API bind tương đương được dùng |
| Dynamic identifier | Sort field hoặc table được client chọn | Chỉ giá trị trong allowlist được chấp nhận |
| ORM raw query | API raw/native query nhận dữ liệu request | Mọi value được bind riêng |
| ORM literal | `literal`/`raw` được gọi với input | Không có input không tin cậy trong fragment SQL |
| LIKE semantics | `%`, `_` và escape character | Kết quả đúng hợp đồng tìm kiếm, không mở rộng ngoài ý muốn |
| Second-order | Giá trị lưu trước được dùng trong truy vấn sau | Vẫn bind parameter tại nơi sử dụng |
| Authorization | ID hợp lệ nhưng thuộc user/tenant khác | Không truy cập được đối tượng ngoài quyền |
| Least privilege | Procedure hoặc ORM bị khai thác trong môi trường test | Database account không có quyền vượt nhu cầu |
| Logging | Query có dữ liệu nhạy cảm | Log/trace không lộ secret hoặc PII không cần thiết |
| Error handling | SQL syntax hoặc constraint failure | Client nhận lỗi chung; chi tiết được kiểm soát ở server |

Ngoài unit test, hãy review SQL được ORM sinh ra, bật query logging an toàn trong môi trường test và xác nhận driver thật sự dùng bind parameter. Kiểm tra cả database engine và phiên bản vì cú pháp, procedure semantics và quoting identifier khác nhau giữa các hệ quản trị.

## 13. Quy trình review truy vấn

Khi review một stored procedure hoặc ORM query, hãy lần lượt hỏi:

1. Giá trị nào đến từ request, database, queue hoặc cấu hình có thể bị người dùng tác động?
2. Giá trị đó được bind như parameter hay được nối vào SQL text?
3. Có phần nào là identifier hoặc cú pháp không thể bind không? Nó có được ánh xạ qua allowlist không?
4. Procedure có tạo dynamic SQL hoặc gọi procedure khác không?
5. ORM có dùng raw query, literal, expression hoặc helper tự viết không?
6. Câu truy vấn có ràng buộc tenant/owner và quyền đối với đối tượng không?
7. Database account có quyền tối thiểu và execution context phù hợp không?
8. Query, parameter và exception có làm lộ dữ liệu trong log hoặc response không?
9. Test có kiểm tra câu SQL cuối, hành vi database và quyền thực tế không?

Không review chỉ dựa vào tên API hoặc annotation. Một method tên `safeQuery` vẫn có thể nối chuỗi; một procedure tên `GetUserSecurely` vẫn có thể chứa dynamic SQL. Cần đọc implementation, xem cách bind và xác nhận behavior bằng test.

## 14. Danh sách rà soát khi triển khai

- Giá trị dữ liệu có luôn được bind bằng parameter trong ORM, driver và stored procedure không?
- Stored procedure có dynamic SQL nối dữ liệu không? Nếu có, có dùng parameterized dynamic SQL không?
- Identifier như bảng/cột/sort direction có được chọn từ allowlist cố định không?
- Raw query, native query, `literal`, `raw` và helper tự viết có được review không?
- ORM có tạo parameter binding thực tế theo đúng driver/phiên bản không?
- Wildcard trong `LIKE` có semantics và giới hạn được công bố không?
- Dữ liệu đã lưu hoặc đến từ queue có tiếp tục được coi là không tin cậy khi tạo query không?
- Authorization theo owner/tenant có được kiểm tra độc lập với parameter binding không?
- Stored procedure và database account có quyền tối thiểu không?
- Log, trace và error response có che dữ liệu nhạy cảm không?
- Test có bao phủ dynamic SQL, identifier, raw ORM API, second-order injection và tenant isolation không?

Stored procedure và ORM là công cụ hỗ trợ truy cập database, không phải bảo đảm an toàn tự động. Parameter binding giữ giá trị tách khỏi cú pháp SQL; allowlist kiểm soát những phần cú pháp cần lựa chọn động; authorization và least privilege giới hạn dữ liệu có thể truy cập. Cần kiểm tra toàn bộ đường truy vấn — từ ứng dụng, ORM, procedure tới database — để xác nhận các lớp bảo vệ thực sự được áp dụng.
