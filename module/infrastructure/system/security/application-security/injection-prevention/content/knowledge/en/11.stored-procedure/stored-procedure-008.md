# Không tin stored procedure là tự động an toàn trước injection

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao gọi **stored procedure** bằng tham số không đồng nghĩa mọi SQL bên trong procedure đều được tham số hóa.
2. Phân biệt ba ranh giới: ứng dụng gọi procedure, procedure xây câu SQL và database thực thi với một danh tính/quyền cụ thể.
3. Nhận diện mẫu nguy hiểm khi procedure dùng `EXEC`, `EXECUTE`, `PREPARE` hoặc cơ chế dynamic SQL tương đương để nối giá trị không tin cậy vào cú pháp.
4. Sử dụng cách truyền giá trị an toàn trong SQL Server (`sp_executesql`) và PostgreSQL PL/pgSQL (`EXECUTE ... USING`); chọn tên cột, bảng và chiều sắp xếp bằng allowlist.
5. Đánh giá ảnh hưởng của `EXECUTE AS`, `SECURITY DEFINER`, quyền trên bảng, tìm kiếm đối tượng và những hành vi ORM, trigger hoặc job có liên quan.
6. Thiết kế ca kiểm thử để chứng minh procedure không làm thay đổi cấu trúc SQL theo dữ liệu người dùng và không vượt quyền truy cập được cấp.

Bài thuộc chương **Stored procedure** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các kỹ thuật phòng vệ gồm tham số hóa, output encoding, kiểm thử và bảo vệ theo ngữ cảnh. Đề bài trực tiếp của bài này là **Không tin procedure là tự động an toàn**.

## 1. Stored procedure là gì và ngộ nhận phổ biến

Stored procedure là chương trình chứa logic xử lý dữ liệu, được định nghĩa trong hệ quản trị cơ sở dữ liệu và gọi từ ứng dụng hoặc các thành phần khác. Procedure có thể nhận tham số, chạy một hoặc nhiều truy vấn, thực hiện cập nhật, gọi procedure khác, dùng transaction và đôi khi tạo SQL động.

Ví dụ một ứng dụng quản lý đơn hàng có thể gọi:

~~~sql
-- Ví dụ ý tưởng về một API procedure:
CALL find_orders_by_status(42, 'paid');
~~~

Cú pháp gọi cụ thể khác nhau giữa PostgreSQL, MySQL, SQL Server, Oracle và API driver. Điểm quan trọng không phải tên `CALL`, `EXEC` hay `execute`, mà là **giá trị được sử dụng như thế nào ở mọi tầng**.

Một ngộ nhận thường gặp:

> “Chỉ cần đưa truy vấn vào stored procedure và ứng dụng gọi procedure bằng tham số là hết SQL injection.”

Nhận định này **không đúng**. Một procedure dùng câu SQL tĩnh với biến/tham số được tham chiếu đúng cách có thể an toàn ở ranh giới injection của truy vấn đó. Nhưng nếu procedure **ghép tham số thành chuỗi SQL rồi thực thi động**, dữ liệu lại được đưa vào cú pháp SQL. Hơn nữa, một procedure chạy với quyền cao có thể khuếch đại tác động của lỗi.

### Hai mẫu code có kết quả bảo mật khác nhau

~~~text
Mẫu A: tương đối an toàn về cấu trúc SQL
  App --bind--> procedure(name)
  Procedure --giá trị--> SELECT ... WHERE username = name

Mẫu B: có nguy cơ injection
  App --bind--> procedure(name)
  Procedure --nối chuỗi--> "SELECT ... WHERE username = '" + name + "'"
  Database --parse--> SQL text vừa được dựng
~~~

Trong mẫu B, việc binding ở lần gọi **không tự chuyển thành binding của câu SQL được dựng sau đó**. Đó là ranh giới quan trọng nhất của bài học.

## 2. Ba ranh giới cần kiểm tra

~~~mermaid
flowchart TD
    A["HTTP / form / API / job"] --> B{"Gọi stored procedure"}
    B -->|Bind giá trị| C["Tham số procedure"]
    B -->|Nối chuỗi câu CALL| X["Injection ngay tại application layer"]
    C --> D{"Logic bên trong procedure"}
    D -->|SQL tĩnh, dùng biến như giá trị| E["Truy vấn với cấu trúc cố định"]
    D -->|Ghép dữ liệu thành SQL text| F["Dynamic SQL có nguy cơ injection"]
    D -->|Dynamic SQL có bind + allowlist| G["Dynamic SQL được kiểm soát"]
    E --> H{"Execution context và quyền"}
    F --> H
    G --> H
    H --> I["Bảng, dữ liệu và tác động thực tế"]
~~~

Ba câu hỏi review tương ứng:

1. **Ở nơi gọi:** `CallableStatement`, `SqlCommand`, ORM hoặc database client có bind giá trị, hay ứng dụng đang nối dữ liệu vào chuỗi lệnh `CALL/EXEC`?
2. **Bên trong procedure:** các tham số được dùng trực tiếp trong SQL tĩnh, hay bị chèn vào câu SQL động? Nếu có dynamic SQL, những phần nào được bind, những phần nào là cấu trúc?
3. **Khi thực thi:** câu SQL chạy với quyền của người gọi, quyền người định nghĩa hay một execution context khác? Câu SQL có giữ điều kiện tenant, owner và soft delete không?

Một procedure có thể an toàn với injection nhưng vẫn sai **authorization**. Ngược lại, một câu SQL có đủ điều kiện tenant nhưng được ghép chuỗi không an toàn vẫn có nguy cơ injection.

## 3. Phân biệt SQL tĩnh và SQL động

### SQL tĩnh

SQL tĩnh là câu lệnh mà cấu trúc đã được viết cố định trong định nghĩa procedure. Tham số hoặc biến được sử dụng ở **vị trí giá trị** của biểu thức, không tạo câu SQL mới từ chuỗi.

Ví dụ SQL Server:

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindOrdersByStatus
    @TenantId bigint,
    @Status nvarchar(20)
AS
BEGIN
    SET NOCOUNT ON;

    SELECT o.id, o.status, o.created_at
    FROM dbo.Orders AS o
    WHERE o.tenant_id = @TenantId
      AND o.status = @Status
    ORDER BY o.created_at DESC, o.id ASC;
END;
~~~

Trong ví dụ này, `@Status` được T-SQL xử lý như giá trị của một biểu thức. Không có phép nối `@Status` vào cú pháp SQL. Tuy vậy, procedure vẫn cần ràng buộc quyền: ai được `EXECUTE`, ai được nhìn đơn hàng của tenant nào, dữ liệu đầu vào có đúng schema và liệu bảng có chứa thông tin nhạy cảm hay không.

### SQL động

SQL động là câu truy vấn được tạo trong lúc chạy, thường dưới dạng chuỗi rồi được đưa cho SQL engine phân tích cú pháp. Nó có thể cần thiết khi tên bảng, cột hoặc một phần cấu trúc thực sự thay đổi theo chức năng. **Dynamic SQL không mặc định là injection**, nhưng cách ghép dữ liệu vào nó là nguồn lỗi phổ biến.

~~~sql
-- SQL Server: ví dụ nguy hiểm, chỉ dùng để nhận diện khi review.
CREATE OR ALTER PROCEDURE dbo.FindUserUnsafe
    @Username nvarchar(100)
AS
BEGIN
    DECLARE @sql nvarchar(max);

    SET @sql =
        N'SELECT id, username FROM dbo.Users WHERE username = N''' +
        @Username + N'''';

    EXEC (@sql);
END;
~~~

`@Username` tuy đã là tham số của procedure, nhưng sau phép nối chuỗi, giá trị của nó trở thành một phần văn bản SQL mới. Khi `EXEC (@sql)` chạy, SQL parser sẽ phân tích **câu lệnh vừa tạo**, không còn biết phần nào ban đầu là dữ liệu do người gọi truyền.

Đừng nghĩ rằng mọi đầu vào đều phải có mục đích tấn công mới gây lỗi: tên chứa dấu nháy đơn có thể đã làm câu truy vấn bị sai cú pháp. Các chuỗi trông giống biểu thức SQL còn có thể gây sai lệch điều kiện hoặc kết quả, tùy quyền thực thi và môi trường.

## 4. Gọi procedure từ ứng dụng: cũng phải dùng binding

Ngay cả khi nội dung procedure là SQL tĩnh, ứng dụng vẫn có thể tạo injection bằng cách nối trực tiếp giá trị vào lệnh gọi.

~~~java
// SAI: nối userName vào chuỗi CALL/EXEC.
String sql =
    "EXEC dbo.FindUserByName @Username = N'" + userName + "'";
statement.execute(sql);
~~~

Cách phù hợp hơn với JDBC là API `CallableStatement`:

~~~java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;

public void listOrders(
        Connection connection,
        long authenticatedTenantId,
        String status) throws Exception {

    try (CallableStatement stmt =
             connection.prepareCall("{call dbo.FindOrdersByStatus(?, ?)}")) {

        stmt.setLong(1, authenticatedTenantId);
        stmt.setString(2, status);

        try (ResultSet rs = stmt.executeQuery()) {
            while (rs.next()) {
                long id = rs.getLong("id");
                // Xử lý hàng dữ liệu theo nghiệp vụ.
            }
        }
    }
}
~~~

Đây là minh họa cho JDBC với procedure trả một result set; cách xử lý result set, output parameters, transaction và cú pháp call có thể khác theo driver. Dù API bên ngoài bind đúng, **vẫn phải review câu lệnh bên trong** `FindOrdersByStatus`. Không lấy `authenticatedTenantId` từ một field ẩn trong request; nó cần được xác minh từ ngữ cảnh xác thực.

Tương tự, `EntityManager.createStoredProcedureQuery` hoặc API procedure của ORM chỉ bảo đảm những gì tài liệu provider nêu về việc truyền tham số. Nó không “khử độc” các đoạn dynamic SQL mà procedure tự xây ở database.

## 5. SQL Server: sp_executesql không tự động an toàn nếu dùng sai

`sp_executesql` cho phép thực thi một câu T-SQL động và khai báo các tham số của câu đó. Nhưng bản thân việc gọi `sp_executesql` chưa đủ nếu biến đầu vào đã bị chèn trực tiếp vào `@stmt`.

### Vẫn nguy hiểm: ghép giá trị trước khi gọi sp_executesql

~~~sql
-- SAI: @Username đã được nội suy vào @stmt.
DECLARE @sql nvarchar(max) =
    N'SELECT id FROM dbo.Users WHERE username = N''' +
    @Username + N'''';

EXEC sys.sp_executesql @sql;
~~~

Trình thông dịch vẫn nhận một SQL text mà dữ liệu người dùng có thể làm thay đổi cấu trúc.

### Đúng: để placeholder trong câu SQL động rồi bind giá trị

~~~sql
-- Bên trong procedure, @TenantId và @Username là tham số đầu vào.
DECLARE @sql nvarchar(max) =
    N'SELECT id, username ' +
    N'FROM dbo.Users ' +
    N'WHERE tenant_id = @pTenantId AND username = @pUsername';

EXEC sys.sp_executesql
    @stmt = @sql,
    @params = N'@pTenantId bigint, @pUsername nvarchar(100)',
    @pTenantId = @TenantId,
    @pUsername = @Username;
~~~

Ở đây có **hai bộ biến cần phân biệt**:

| Biến | Vai trò |
|---|---|
| `@TenantId`, `@Username` | Tham số hoặc biến đang tồn tại trong procedure bên ngoài |
| `@pTenantId`, `@pUsername` | Placeholder/parameter được khai báo cho **câu SQL động** |
| `@sql` | Câu SQL chứa mẫu truy vấn; không ghép giá trị người dùng |

Binding chỉ có tác dụng khi giá trị được đưa qua phần khai báo/tham số của `sp_executesql`, và SQL text chứa tham chiếu đến những placeholder tương ứng.

**Không phải mọi phần SQL đều bind được.** Tên cột trong `ORDER BY`, tên bảng, một phần `JOIN` hay từ khóa `ASC`/`DESC` thuộc cấu trúc; chúng cần được lựa chọn theo allowlist hoặc câu truy vấn mẫu cố định, không lấy nguyên văn từ request.

## 6. Dynamic ORDER BY trong procedure: allowlist cấu trúc, bind giá trị

Giả sử báo cáo cho phép sắp đơn hàng theo thời điểm tạo hoặc tổng tiền. Không làm:

~~~sql
-- SAI: @SortBy là chuỗi không tin cậy được đặt vào cú pháp.
SET @sql = N'SELECT id, total FROM dbo.Orders ORDER BY ' + @SortBy;
EXEC (@sql);
~~~

Thay vào đó, ánh xạ **khóa nghiệp vụ** thành các mảnh SQL do code định nghĩa:

~~~sql
CREATE OR ALTER PROCEDURE dbo.SearchOrders
    @TenantId bigint,
    @Status nvarchar(20),
    @SortKey nvarchar(20),
    @Direction nvarchar(4)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @SortColumn nvarchar(50) =
        CASE @SortKey
            WHEN N'newest' THEN N'o.created_at'
            WHEN N'amount' THEN N'o.total'
            ELSE NULL
        END;

    DECLARE @SortDirection nvarchar(4) =
        CASE @Direction
            WHEN N'asc' THEN N'ASC'
            WHEN N'desc' THEN N'DESC'
            ELSE NULL
        END;

    IF @SortColumn IS NULL OR @SortDirection IS NULL
        THROW 50001, N'Unsupported sort option', 1;

    -- Chỉ nối hai hằng số do code lựa chọn, không nối input trực tiếp.
    DECLARE @sql nvarchar(max) =
        N'SELECT o.id, o.total, o.created_at ' +
        N'FROM dbo.Orders AS o ' +
        N'WHERE o.tenant_id = @pTenantId ' +
        N'AND o.status = @pStatus ' +
        N'ORDER BY ' + @SortColumn + N' ' + @SortDirection +
        N', o.id ASC';

    EXEC sys.sp_executesql
        @stmt = @sql,
        @params = N'@pTenantId bigint, @pStatus nvarchar(20)',
        @pTenantId = @TenantId,
        @pStatus = @Status;
END;
~~~

Trong thiết kế này:

1. Người gọi chỉ được chọn `newest` hoặc `amount`, `asc` hoặc `desc`.
2. Cột và chiều sort là các chuỗi **được định nghĩa cứng trong procedure**.
3. `@TenantId` và `@Status` tiếp tục là **giá trị được bind trong câu SQL động**.
4. `o.id ASC` là khóa phụ để có thứ tự xác định khi các hàng trùng giá trị sort tại cùng một ảnh chụp dữ liệu.
5. Một sort key hợp lệ về schema vẫn có thể cần kiểm tra quyền: không cho phép sắp theo các trường nội bộ nhạy cảm chỉ vì chúng tồn tại.

Nếu hệ thống hỗ trợ nhiều trường sort, mỗi phần tử của danh sách phải qua schema, giới hạn số trường, loại trùng và ánh xạ từ code. Không chấp nhận một tham số `@OrderByClause` chứa SQL tùy ý.

## 7. PostgreSQL PL/pgSQL: EXECUTE ... USING

Trong PostgreSQL, một hàm PL/pgSQL có thể dùng `EXECUTE` để thực thi câu SQL được tạo động. Nếu xây SQL bằng cách nối giá trị vào chuỗi, nguy cơ injection xuất hiện tương tự SQL Server.

### Mẫu sai

~~~sql
-- Bên trong hàm PL/pgSQL, p_username là đầu vào.
-- SAI: giá trị được đặt vào cú pháp SQL bằng phép nối.
EXECUTE
    'SELECT id FROM app.users WHERE username = ''' ||
    p_username || '''';
~~~

### Mẫu đúng khi chỉ thay đổi giá trị

~~~sql
-- Câu SQL động giữ placeholder $1, $2.
RETURN QUERY EXECUTE
    'SELECT u.id FROM app.users AS u ' ||
    'WHERE u.tenant_id = $1 AND u.username = $2'
USING p_tenant_id, p_username;
~~~

`USING` truyền **giá trị** vào các placeholder `$1`, `$2` của câu SQL động trong PL/pgSQL. Không cần escape dấu nháy thủ công, không biến tên chứa nháy đơn thành mảnh SQL.

### Trường hợp bắt buộc chọn tên cột

PostgreSQL cung cấp `format('%I', identifier)` để quote một **identifier** trong chuỗi SQL động. Tuy nhiên, quote đúng không có nghĩa bất kỳ cột nào người dùng đề xuất đều được phép sử dụng: vẫn phải chọn từ allowlist.

~~~sql
CREATE OR REPLACE FUNCTION app.search_orders(
    p_tenant_id bigint,
    p_status text,
    p_sort_key text
)
RETURNS TABLE (order_id bigint, total numeric)
LANGUAGE plpgsql
SECURITY INVOKER
AS $fn$
DECLARE
    sort_column text;
BEGIN
    sort_column := CASE p_sort_key
        WHEN 'newest' THEN 'created_at'
        WHEN 'amount' THEN 'total'
        ELSE NULL
    END;

    IF sort_column IS NULL THEN
        RAISE EXCEPTION 'Unsupported sort option';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT o.id, o.total
         FROM app.orders AS o
         WHERE o.tenant_id = $1
           AND o.status = $2
         ORDER BY o.%I DESC, o.id ASC',
        sort_column
    )
    USING p_tenant_id, p_status;
END;
$fn$;
~~~

Điểm cần quan sát:

- `format(..., sort_column)` chỉ tạo identifier đã được **server chọn từ allowlist**. `%I` có tác dụng quote identifier.
- `$1`, `$2` xuất hiện trong SQL text động; `USING` cung cấp giá trị.
- `SECURITY INVOKER` giữ nguyên nguyên tắc thực thi theo quyền người gọi, nhưng cần thiết kế quyền truy cập thực tế cho schema và bảng.
- Mã giả định kiểu cột `id bigint` và `total numeric` khớp với kiểu trả về. Ở dự án thực cần kiểm tra kiểu, collation và kế hoạch thực thi.

Không áp dụng máy móc cú pháp `EXECUTE ... USING` của PL/pgSQL cho SQL Server hoặc MySQL; mỗi hệ quản trị có API và giới hạn riêng.

## 8. Một số hệ quản trị khác: cùng nguyên tắc, cú pháp khác

### MySQL

Trong MySQL, stored procedure có thể sử dụng SQL tĩnh với tham số `IN`:

~~~sql
DELIMITER //

CREATE PROCEDURE get_orders_by_status(
    IN p_tenant_id BIGINT,
    IN p_status VARCHAR(20)
)
BEGIN
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = p_tenant_id
      AND status = p_status
    ORDER BY created_at DESC, id ASC;
END //

DELIMITER ;
~~~

`DELIMITER` là chỉ thị thường dùng trong client `mysql` khi nhập định nghĩa procedure; nó không phải cú pháp SQL được server lưu làm nội dung routine. Câu SELECT ở đây không xây SQL text từ chuỗi, nên không đặt `p_status` vào vị trí cú pháp.

MySQL còn có `PREPARE`/`EXECUTE` cho dynamic SQL, với cú pháp và quy tắc biến/placeholder riêng. Nếu procedure phải dùng cách đó, hãy xác minh mọi **giá trị** được truyền qua cơ chế binding được hỗ trợ; các tên bảng/cột phải qua allowlist và escaping identifier đúng ngữ cảnh. Không dựa vào quy tắc bind của PostgreSQL hay SQL Server để suy ra cách viết MySQL.

### Oracle

Trong Oracle PL/SQL, có thể dùng `EXECUTE IMMEDIATE ... USING` hoặc API `DBMS_SQL` để thực thi SQL động với bind variables. Nếu xây identifier động, Oracle cung cấp `DBMS_ASSERT` hỗ trợ kiểm tra một số dạng tên/identifier. Nhưng **kiểm tra cú pháp tên hợp lệ không thay thế allowlist và authorization**.

Một quy tắc cần giữ xuyên mọi hệ quản trị:

> Bind **giá trị**; chọn **cấu trúc** bằng mã đáng tin cậy; kiểm tra **quyền** độc lập.

## 9. Parameter binding không giải quyết mọi ngữ nghĩa của giá trị

Ngay cả khi mọi giá trị đi qua placeholder, các toán tử SQL vẫn có quy tắc riêng:

| Tình huống | Binding bảo vệ điều gì? | Cần kiểm soát thêm |
|---|---|---|
| Tên chứa `'` | Không phá string literal của SQL | Kiểu, độ dài, quyền dữ liệu |
| `LIKE` với `%` hoặc `_` | Không đổi cấu trúc SQL | Có cho phép wildcard hay cần escape nguyên văn? |
| `IN` nhiều giá trị | Giá trị không bị nối thành SQL | Giới hạn số phần tử; bind từng giá trị/collection theo dialect |
| `NULL` | Chuyển giá trị null đúng cơ chế | `= NULL` khác `IS NULL`; định nghĩa ngữ nghĩa |
| Tên bảng hoặc cột | Không thể dùng bind value như identifier | Allowlist/quote identifier đúng dialect |
| `ORDER BY` | Giá trị lọc được bind | Chiều sort và biểu thức là cú pháp được kiểm soát |
| Thời gian hoặc decimal | Tham số không biến thành text SQL | Parse kiểu, timezone, độ chính xác và giới hạn |

### LIKE: wildcard không phải SQL injection

Nếu một procedure dùng:

~~~sql
SELECT id FROM dbo.Users WHERE username LIKE @Pattern;
~~~

thì `@Pattern` có thể là `%an%` do ứng dụng hoặc procedure tạo. Ký tự `%` và `_` là wildcard trong `LIKE`, dù `@Pattern` là giá trị được bind. Nếu tính năng chỉ muốn so khớp nguyên văn, cần escape wildcard theo ngữ pháp `LIKE` của database rồi bind pattern.

**Đừng dùng blacklist dấu nháy, dấu phần trăm hoặc từ khóa SQL làm lớp phòng vệ chính.** Đầu vào hợp lệ vẫn có thể chứa các ký tự ấy; cơ chế binding và chính sách nghiệp vụ giải quyết hai vấn đề khác nhau.

### NULL

Một tham số đầu vào có giá trị SQL NULL không khiến `col = @Param` trở thành phép kiểm tra null đúng. Procedure phải chọn biểu thức `IS NULL` nếu nghiệp vụ muốn tìm bản ghi chưa có giá trị, hoặc dùng toán tử null-safe của dialect phù hợp.

## 10. Danh sách nhiều giá trị và bảng trung gian

Một procedure có thể nhận danh sách trạng thái, mã sản phẩm hoặc ID. Không nên tạo:

~~~sql
-- SAI nếu @StatusList chứa các giá trị được ghép để tạo SQL text.
SET @sql =
    N'SELECT id FROM dbo.Orders WHERE status IN (' +
    @StatusList + N')';
EXEC (@sql);
~~~

Các lựa chọn an toàn tùy hệ quản trị:

- **SQL Server:** table-valued parameter với kiểu bảng do server định nghĩa; hoặc parse một biểu diễn danh sách đã kiểm tra vào bảng tạm/bảng biến rồi JOIN.
- **PostgreSQL:** bind array và dùng `= ANY($1::text[])` trong ngữ cảnh phù hợp; kiểm tra kích thước và kiểu từng phần tử.
- **MySQL/Oracle:** sử dụng dạng collection/table phù hợp dialect, hoặc tạo placeholder cho từng phần tử và bind tách biệt qua API được hỗ trợ.

Với SQL Server, table-valued parameter có thể được dùng mà không phải nối danh sách thành câu SQL:

~~~sql
-- Kiểu bảng do server định nghĩa.
CREATE TYPE dbo.StatusList AS TABLE (
    status nvarchar(20) NOT NULL PRIMARY KEY
);
GO

CREATE OR ALTER PROCEDURE dbo.FindOrdersByStatuses
    @TenantId bigint,
    @Statuses dbo.StatusList READONLY
AS
BEGIN
    SET NOCOUNT ON;

    SELECT o.id, o.status
    FROM dbo.Orders AS o
    INNER JOIN @Statuses AS s ON s.status = o.status
    WHERE o.tenant_id = @TenantId;
END;
GO
~~~

`GO` là bộ phân cách batch của một số công cụ SQL Server, không phải câu lệnh T-SQL. Trong ứng dụng, vẫn phải giới hạn số giá trị và kiểm tra enum trạng thái trước khi gọi procedure. Quyền `EXECUTE` và quyền sử dụng table type cần được cấu hình phù hợp với mô hình cấp quyền của SQL Server.

## 11. Execution context: procedure có thể chạy với quyền cao hơn

Injection chỉ là một phần của bài toán bảo mật. Procedure còn có thể thực thi trong một **ngữ cảnh quyền** khác người gọi trực tiếp.

### SQL Server

SQL Server có cơ chế ownership chaining, quyền `EXECUTE`, `EXECUTE AS` và ký module bằng certificate. Các cơ chế này có thể cho phép ứng dụng gọi procedure mà không cần cấp quyền trực tiếp trên từng bảng. Tuy nhiên:

- Quyền thực sự của câu SQL tĩnh và câu **dynamic SQL** có thể khác nhau do cơ chế ownership chaining, execution context và module signing.
- Dùng `EXECUTE AS OWNER` hoặc một context có nhiều quyền có thể làm hậu quả của lỗi injection nghiêm trọng hơn.
- Một procedure nhận tenant ID từ caller mà không kiểm tra quyền có thể tạo truy cập chéo tenant, dù SQL không bị injection.
- Cấp `EXECUTE` cho toàn bộ nhóm người dùng trên một procedure có quyền cao cần được đánh giá theo tác động thực tế của từng nhánh lệnh.

Không nên thiết kế một procedure “tiện dụng” có quyền rộng chỉ để tránh cấu hình quyền database một cách tường minh.

### PostgreSQL

PostgreSQL phân biệt `SECURITY INVOKER` và `SECURITY DEFINER` cho function. Với `SECURITY DEFINER`, function chạy với đặc quyền của người sở hữu, vì vậy những đối tượng được tham chiếu không đủ chặt chẽ có thể ảnh hưởng tới truy vấn.

Các biện pháp thường cần xem xét:

1. Sử dụng `SECURITY INVOKER` khi không cần nâng quyền.
2. Nếu buộc phải dùng `SECURITY DEFINER`, hạn chế quyền của owner, xác định **search_path đáng tin**, và schema-qualify bảng/function quan trọng.
3. Không để schema mà người dùng không tin cậy có quyền tạo object được tìm kiếm trước schema đáng tin trong execution context đặc quyền.
4. Kiểm soát các đối tượng tạm, tên hàm/toán tử và những trường hợp shadowing liên quan đến phiên bản và cấu hình.
5. Thiết kế rõ quyền `EXECUTE` trên function và quyền đối với tài nguyên được truy xuất.

Lời khuyên “dùng `SECURITY DEFINER` để truy vấn chạy được” có thể giải quyết lỗi thiếu quyền trong ngắn hạn nhưng mở rộng tác động bảo mật của một lỗi dynamic SQL hoặc object-resolution.

### Cần phân biệt quyền database và quyền nghiệp vụ

Database role có thể được phép đọc bảng, nhưng người dùng đang đăng nhập ứng dụng vẫn chỉ được xem một số đơn hàng. Procedure cần ràng buộc `tenant_id`, owner ID hoặc chính sách row-level security tương ứng. Nếu gọi procedure bằng một tài khoản database dùng chung cho mọi tenant, **không thể mặc định database tự biết tenant của request** trừ khi ứng dụng thiết lập context đáng tin cậy và chính sách xử lý nó được thiết kế chính xác.

## 12. Tên bảng/cột động: quote identifier không thay thế allowlist

Đôi khi procedure phải truy vấn một trong vài bảng báo cáo hoặc sort theo một trong nhiều cột. Các API như `QUOTENAME` (SQL Server), `format('%I', ...)` (PostgreSQL), các hàm quote identifier của driver hoặc `DBMS_ASSERT` (Oracle) có thể giúp xử lý **cú pháp identifier**.

Nhưng có hai câu hỏi khác nhau:

- **Cú pháp:** Tên được biểu diễn hợp lệ để parser không hiểu thành nhiều token không mong đợi hay không?
- **Quyền:** Người gọi có được phép chọn bảng/cột đó không?

Ví dụ một endpoint chỉ được phép sắp theo `created_at` hoặc `total` không nên chấp nhận `internal_risk_score` chỉ vì nó là tên cột hợp lệ và có thể quote đúng. Hãy map `newest → created_at`, `amount → total` theo mã nguồn.

Một mối nguy khác là lấy tên bảng từ input sau URL decode hoặc JSON parse, kiểm tra sơ sài rồi lại thay đổi nó bằng normalization/decoding ở một tầng sau. Quy tắc áp dụng là **kiểm tra giá trị ở dạng cuối được dùng** và không decode ngoài hợp đồng.

## 13. Stored procedure có thể có các sink thứ hai

Một procedure không chỉ đọc hoặc ghi một bảng. Nó có thể:

- Ghi nội dung người dùng vào một bảng báo cáo được render sau này trên HTML.
- Chuyển dữ liệu sang hàng đợi để job khác xử lý.
- Gọi dynamic SQL trong procedure khác.
- Lưu chuỗi cấu hình được dùng về sau để chọn tên cột, template hoặc đối số lệnh.
- Trả về nội dung sẽ được nhúng vào prompt của hệ thống AI.

Binding giá trị ở procedure giúp chống **SQL injection tại câu SQL đó**; nó **không thay thế**:

| Sink tiếp theo | Rủi ro còn tồn tại | Biện pháp tương ứng |
|---|---|---|
| HTML/template | Stored XSS hoặc template injection khi render sai | Output encoding, template cố định, sanitizer có chính sách |
| NoSQL query | Object chứa cấu trúc toán tử không được phép | Schema chặt và query builder an toàn |
| OS command | Chuỗi thành đối số shell hoặc option | Argument array, executable cố định, giới hạn quyền |
| LDAP/XPath | Chuỗi thành cú pháp filter/query | Builder/variable binding hoặc escape theo ngữ pháp |
| LLM/RAG/agent | Nội dung lưu trữ chứa chỉ dẫn nhằm đổi hành vi agent | Dữ liệu không được nâng thành instruction; kiểm tra quyền tool ở backend |

Đừng xem dữ liệu đã lưu bởi một procedure được parameterize là “trusted code”. Nguồn gốc và cách sử dụng sau vẫn quyết định mức độ tin cậy.

## 14. Second-order injection từ dữ liệu đã lưu

Giả sử ứng dụng lưu bộ lọc báo cáo:

~~~json
{
  "status": "paid",
  "sortBy": "newest"
}
~~~

Lần lưu dữ liệu ban đầu có thể rất an toàn:

~~~sql
-- Ví dụ SQL Server: values truyền như tham số.
INSERT INTO dbo.SavedReports(tenant_id, status, sort_key)
VALUES (@TenantId, @Status, @SortKey);
~~~

Một tháng sau, job đọc `sort_key` và nối nó vào `ORDER BY` để tạo SQL động. Nếu dữ liệu lưu trước hoặc một công cụ quản trị khác có thể sửa trường ấy, **second-order injection** vẫn có thể xảy ra.

Quy tắc:

1. Tham số hóa thao tác ghi **và** mọi câu SQL dùng dữ liệu sau khi đọc.
2. Với cấu trúc động, validate lại cấu hình đã lưu theo **allowlist hiện hành**.
3. Không tin rằng dữ liệu đến từ database đã được kiểm tra bằng cùng phiên bản schema hay cùng nguồn.
4. Thực hiện authorization ở thời điểm tác vụ chạy; quyền và trạng thái tài nguyên có thể đã đổi.
5. Không cho job thực thi câu SQL tự do chỉ vì chuỗi đó đã lưu trong bảng cấu hình.

Một procedure an toàn khi lưu không thể bảo đảm một procedure khác an toàn khi đọc; phải kiểm tra đầy đủ **dataflow**.

## 15. Kiểm soát input validation và canonicalization

Input validation có ích nhưng không thể thay thế parameter binding:

- Kiểm tra **kiểu và miền giá trị**: `status` là enum, `tenantId` là ID hợp lệ, `sortKey` nằm trong allowlist.
- Giới hạn **độ dài string, số phần tử list và kích thước batch**.
- Parse dữ liệu theo **đúng giao thức** trước khi kiểm tra: JSON escape, URL percent encoding hoặc form data có thể tạo giá trị khác raw text ban đầu.
- Tránh decode nhiều lần sau validation rồi đưa kết quả vào dynamic SQL.
- Nếu input là JSON object lồng nhau, không biến nguyên object thành fragment SQL, tên cột hoặc chuỗi `WHERE`.

Ví dụ tên người dùng `O'Neil` là một chuỗi hợp lệ. Khi dùng SQL tĩnh hay dynamic SQL có binding, không cần cấm dấu nháy đơn. Ngược lại, việc chặn từ khóa `SELECT`, `OR`, `--` không ngăn được injection một cách có hệ thống vì những bộ thông dịch có nhiều ngữ cảnh cú pháp và cách biểu diễn.

## 16. Thực thi tối thiểu quyền và thu hẹp phạm vi tác động

Ngoài việc ngăn data-to-code, một hệ thống nên hạn chế hậu quả nếu vẫn tồn tại lỗ hổng:

| Biện pháp | Giá trị bảo mật | Giới hạn cần nhớ |
|---|---|---|
Account chỉ có quyền cần thiết | Hạn chế thao tác trên dữ liệu và schema | Không sửa được logic sai trong phạm vi quyền hiện có |
| Grant `EXECUTE` có chọn lọc | Không để mọi caller gọi procedure nhạy cảm | Procedure được cấp quyền vẫn cần authorization |
| Row-level security phù hợp | Có thể ràng buộc dữ liệu theo vai trò/context | Context phải đáng tin, cấu hình đúng, không mặc định tự có |
| Owner/definer không có quyền quá rộng | Giảm tác động của lỗi dynamic SQL | Cần kiểm tra search path và object resolution |
| Timeout, quota, limit | Giảm ảnh hưởng khi query tốn CPU/I/O | Không ngăn việc trả sai dữ liệu đã được phép truy cập |
| Transaction rõ ràng | Giảm trạng thái ghi dở khi lỗi | Không tự biến thao tác trái phép thành được cấp quyền |
| Audit có kiểm soát | Hỗ trợ phát hiện truy vấn bất thường | Tránh log tham số chứa bí mật/dữ liệu cá nhân |

Không nên cấp quyền `ALTER`, `DROP`, quyền mở rộng filesystem hoặc tài khoản quản trị cho procedure chỉ phục vụ tra cứu thông thường. Hạn chế cả khả năng thực thi procedure khác hoặc truy cập chức năng database có quyền cao khi không có nhu cầu nghiệp vụ.

## 17. Kiểm thử: chứng minh không đổi cú pháp và không vượt quyền

Đừng chỉ thấy câu lệnh `CALL` dùng placeholder rồi đánh dấu đã an toàn. Kiểm thử cần đi **tới dynamic SQL bên trong** và quan sát kết quả trên database thử nghiệm.

| Ca kiểm thử | Giá trị/kịch bản | Điều cần xác nhận |
|---|---|---|
| Tên có nháy đơn | `O'Neil` | Truy vấn chạy, so khớp nguyên văn, không lỗi cú pháp |
| Chuỗi trông như SQL | `x' OR '1'='1` dùng như giá trị tìm kiếm | Không mở rộng điều kiện `WHERE` |
| Sort key ngoài allowlist | `private_score` | Procedure từ chối, không ghép vào ORDER BY |
| Chiều sort không hợp lệ | `descending` | Từ chối, không nội suy raw input |
| Kiểu sai hoặc quá dài | `status` dài bất thường | Xử lý theo schema, không gây tiêu tốn tài nguyên ngoài mức cho phép |
| NULL | `@Status = NULL` | Có chính sách: từ chối, bỏ filter hoặc `IS NULL`, không suy diễn |
| Danh sách IN | Danh sách rỗng, quá lớn, sai enum | Xử lý trước khi tạo SQL, không nối các phần tử |
| Tenant khác | ID hợp lệ nhưng không được phép | Không trả/cập nhật dữ liệu ngoài tenant |
| Quyền caller thấp | Role chỉ có quyền EXECUTE cần thiết | Không đọc/ghi vượt phạm vi được thiết kế |
| Definer/owner quyền cao | Procedure có execution context đặc biệt | Không mở rộng tác động khi có input bất thường |
| PostgreSQL search_path | Có schema có khả năng chứa object không tin cậy | Không resolve nhầm object trong context có đặc quyền |
| Stored config | `sort_key` được lưu rồi job đọc lại | Job vẫn áp dụng allowlist |
| CALL từ ứng dụng | API truyền parameter qua driver | Không nội suy dữ liệu vào câu CALL trước khi bind |
| Multi-statement behavior | Driver/database có chính sách riêng | An toàn không dựa vào việc chặn nhiều statement |
| Stored procedure lồng nhau | Proc A gọi proc B có dynamic SQL | B vẫn bind giá trị và kiểm soát cấu trúc |

### Tập dữ liệu thử nghiệm

Chuẩn bị một database test riêng, gồm:

- Hai tenant, có đơn hàng trùng trạng thái và tên tương tự.
- Một vài tên hợp lệ có dấu nháy đơn hoặc ký tự Unicode.
- Một giá trị chứa văn bản **trông giống cú pháp SQL**, nhưng được lưu như một chuỗi dữ liệu.
- Một tài khoản chỉ có quyền thực thi procedure được chỉ định, và một tài khoản DBA dùng riêng cho setup fixture.
- Một bản cấu hình báo cáo lưu sẵn để kiểm thử job chạy lại.

Kiểm tra **số hàng, ID, phạm vi tenant và dữ liệu thực tế**. HTTP 200 chỉ cho biết request được xử lý, không tự chứng minh truy vấn không bị thay đổi logic.

## 18. Ví dụ kiểm thử tự động ở application boundary

Mẫu sau dùng JUnit để kiểm tra một service gọi procedure thông qua `CallableStatement`. Các đối tượng connection và dữ liệu fixture cần được cung cấp bởi test setup; mã nhấn mạnh các bất biến cần quan sát:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class StoredProcedureIntegrationTest {
    private OrderProcedureRepository repository; // Inject từ test setup.

    @Test
    void validStatusReturnsOnlyCurrentTenant() throws Exception {
        // Fixture: tenant 42 có 2 đơn "paid"; tenant 99 có 1 đơn "paid".
        List<Long> ids = repository.findIdsByStatus(42L, "paid");
        assertEquals(2, ids.size());
        assertFalse(ids.contains(9001L)); // ID của tenant 99 trong fixture.
    }

    @Test
    void sqlLookingTextIsNotExecutedAsSql() throws Exception {
        // Fixture không có đơn có status bằng nguyên chuỗi này.
        List<Long> ids =
            repository.findIdsByStatus(42L, "x' OR '1'='1");
        assertTrue(ids.isEmpty());
    }

    @Test
    void unsupportedSortKeyIsRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> repository.findSorted(42L, "paid", "private_score"));
    }
}
~~~

Trong ví dụ, `OrderProcedureRepository` là thành phần giả định của hệ thống; các test này không chạy độc lập nếu thiếu datasource, schema, migrations và test fixture. Quan trọng hơn, chỉ test call-site chưa đủ: trong kiểm thử tích hợp, phải dùng **đúng định nghĩa stored procedure đang chạy** để quan sát hành vi dynamic SQL bên trong.

### Kiểm thử cấu trúc truy vấn khi procedure dùng dynamic SQL

Một phương pháp review hiệu quả là xác nhận:

1. Mẫu SQL text chứa placeholder và không chứa giá trị thử nghiệm được nối nguyên văn.
2. `sp_executesql` có danh sách tham số phù hợp; `EXECUTE ... USING` có số và thứ tự tham số đúng.
3. Các fragment động (`ORDER BY`, identifier, join) chỉ đến từ mapping/enum cố định.
4. SQL cuối cùng không làm mất điều kiện tenant, soft delete hoặc các ràng buộc quyền.
5. Kết quả trên database thử nghiệm đúng cả khi đầu vào chứa ký tự đặc biệt.

Một số công cụ log hiển thị truy vấn với giá trị đã được điền vào để dễ đọc; chỉ nhìn chuỗi debug đó **không đủ để suy ra** ứng dụng đã nối chuỗi nguy hiểm. Cần xác minh API và đường đi của binding thực tế.

## 19. Xử lý lỗi và quan sát vận hành

Procedure có thể phát sinh lỗi validation, lỗi SQL, timeout, vi phạm constraint hoặc lỗi quyền. Phản hồi API nên phân loại thành mã lỗi phù hợp, nhưng không làm lộ nguyên SQL text, connection string, tên bảng nhạy cảm hoặc giá trị đầu vào.

Gợi ý vận hành:

- Log correlation ID, tên procedure được phép, loại lỗi, thời gian và số hàng ảnh hưởng.
- Với tham số nhạy cảm, chỉ log loại/độ dài hoặc mã kiểm thử có chủ đích; không log token, mật khẩu, toàn bộ dữ liệu cá nhân.
- Theo dõi những lời gọi thất bại lặp lại với sort key không hợp lệ hoặc số lượng kết quả bất thường.
- Giới hạn thời gian thực thi và số hàng/giá trị cần xử lý theo hợp đồng API.
- Kiểm tra transaction rollback với các procedure ghi dữ liệu để tránh cập nhật dở.
- Khi tối ưu dynamic SQL, xét plan cache, parameter sensitivity và index, nhưng **không bỏ binding** để đạt một tối ưu ngắn hạn.

Thông báo lỗi có thể được đưa vào hệ thống giám sát như một chuỗi dữ liệu không tin cậy; không nhúng nó vào HTML hay một bộ thông dịch khác dưới dạng cú pháp.

## 20. Bảng lỗi thường gặp và cách sửa

| Lỗi thiết kế | Vì sao nguy hiểm | Hướng sửa |
|---|---|---|
| “Procedure có tham số thì an toàn” | Procedure có thể nối tham số thành SQL text | Review dynamic SQL bên trong |
| `EXEC(@sql)` với dữ liệu đã ghép | SQL parser diễn giải dữ liệu thành cú pháp | `sp_executesql` và bind đúng placeholder |
| `sp_executesql` nhưng vẫn nối `@Username` | Hàm thực thi không tự chuyển chuỗi đã nối thành bind | Chuyển dữ liệu vào khai báo tham số của `sp_executesql` |
| PostgreSQL `EXECUTE` nối string literal từ input | Dữ liệu bị parse lại thành SQL | Dùng `USING` |
| Ghép `ORDER BY` raw từ client | Cho client chọn biểu thức SQL | Allowlist tên cột và chiều |
| Chỉ dùng `QUOTENAME`/`%I` cho mọi cột | Quoting không chứng minh quyền chọn cột | Mapping theo nghiệp vụ và authorization |
| Truyền cả danh sách `IN` thành chuỗi | Phần tử thành cú pháp SQL | Table-valued parameter, array bind hoặc placeholders |
| Procedure chạy dưới owner quá mạnh | Tăng tác động nếu xuất hiện injection | Quyền tối thiểu, invoker nếu phù hợp |
| Dùng `SECURITY DEFINER` không khóa search_path | Dễ có sai lệch object resolution trong context đặc quyền | Search path đáng tin, schema-qualify |
| App ghép câu `CALL` từ input | Injection xảy ra trước khi vào procedure | CallableStatement/driver parameter binding |
| Chỉ bảo vệ procedure đầu tiên | Procedure khác, trigger hoặc job vẫn có thể tạo SQL động | Review mọi nơi tiêu thụ dữ liệu |
| Tin cấu hình từ database | Có thể phát sinh second-order injection | Validate/bind lại khi dùng |
| Dùng bind thay authorization | Câu SQL an toàn vẫn truy cập sai dữ liệu | Kiểm tra tenant, owner và quyền |

## 21. Quy trình review stored procedure trong dự án

Khi duyệt một procedure, có thể làm theo trình tự:

1. **Xác định hợp đồng:** tên procedure, tham số, kiểu, dữ liệu đầu ra, bảng bị đọc/ghi và caller được phép.
2. **Tìm các điểm SQL động:** `EXEC`, `sp_executesql`, `EXECUTE`, `PREPARE`, `DBMS_SQL` hoặc những hàm wrapper.
3. **Lần theo nguồn giá trị:** HTTP, queue, file, database, config, kết quả gọi function khác.
4. **Phân loại từng đoạn nối chuỗi:** giá trị, identifier, keyword, toàn bộ fragment hay chỉ là câu SQL tĩnh do code lựa chọn?
5. **Kiểm tra binding:** mọi giá trị đi vào SQL động phải có placeholder và API bind tương ứng.
6. **Kiểm tra identifier:** allowlist/enum, quoting đúng dialect, quyền chọn bảng/cột và trường hợp bất hợp lệ.
7. **Kiểm tra quyền thực thi:** `EXECUTE`, definer/invoker, module signing, search path, row-level security và điều kiện tenant.
8. **Kiểm tra quy tắc dữ liệu:** schema validation, NULL, LIKE, collection, kiểu ngày/số, giới hạn kích thước.
9. **Kiểm tra luồng sau:** nested procedures, triggers, jobs, bảng lưu config, giao diện HTML và tích hợp AI.
10. **Kiểm thử tích hợp:** dùng DB test đúng dialect, dữ liệu có ký tự đặc biệt, nhiều tenant, caller quyền thấp và cấu hình đã lưu.
11. **Đánh giá vận hành:** timeout, transaction, kế hoạch truy vấn, logging và giám sát lỗi.

Quy trình này giúp tránh kết luận dựa trên tên “stored procedure”, thay vào đó xác minh cụ thể **cách dữ liệu đi tới bộ thông dịch và tác động mà nó có thể gây ra**.

## 22. Bài tập tình huống

Một hệ thống thương mại có procedure tạo báo cáo đơn hàng với các tham số:

~~~text
tenantId   : ID tenant từ phiên đã xác thực
status     : paid | pending | cancelled
sortBy     : newest | amount
direction  : asc | desc
pageSize   : số nguyên 1–100
~~~

Thiết kế procedure cho SQL Server và một phiên bản tương đương cho PostgreSQL. Yêu cầu:

1. Không cho client gửi một đoạn SQL `ORDER BY` hoàn chỉnh.
2. Dùng `sp_executesql` hoặc `EXECUTE ... USING` để bind **tenant, status và pageSize** ở nơi dialect hỗ trợ.
3. Ánh xạ `sortBy` và `direction` qua allowlist. Có khóa phụ `id` để sắp xếp ổn định.
4. Giới hạn quyền để procedure không đọc bảng ngoài phạm vi cần thiết; kiểm tra tenant ID không thể do client tự đổi.
5. Với PostgreSQL, giả sử dùng `SECURITY DEFINER` vì yêu cầu nghiệp vụ đặc biệt: xác định owner, search path, object qualification và quyền `EXECUTE` an toàn.
6. Viết test cho tên trạng thái không hợp lệ, sort key ngoài allowlist, pageSize quá lớn, ID tenant khác và cấu hình báo cáo đã lưu.
7. Trình bày vì sao một procedure có thể vẫn nguy hiểm nếu gọi từ ứng dụng bằng chuỗi `EXEC ...` được nối thủ công.

Đáp án đạt yêu cầu phải chỉ rõ **giá trị nào được bind, fragment nào do code cố định, ai có quyền thực thi và test quan sát điều gì**; không chỉ liệt kê ký tự cần cấm.

## 23. Câu hỏi tự kiểm tra

1. Vì sao procedure được gọi bằng tham số không mặc nhiên ngăn SQL injection bên trong?
2. Phân biệt `EXEC(@sql)` với `sp_executesql` có khai báo và bind tham số. Trường hợp nào `sp_executesql` vẫn nguy hiểm?
3. Ở PostgreSQL PL/pgSQL, `EXECUTE ... USING` giải quyết vấn đề gì và có bind được tên cột không?
4. Tại sao `QUOTENAME` hoặc `format('%I', ...)` không đủ để cho phép mọi tên bảng/cột?
5. Khi nào có thể dùng SQL tĩnh thay vì dynamic SQL? Nó mang lại lợi ích gì cho review?
6. Một procedure có named parameters hoặc positional parameters trong ứng dụng nhưng vẫn nối giá trị thành câu SQL bên trong sẽ tạo rủi ro gì?
7. `LIKE` với ký tự `%` hoặc `_` khác SQL injection như thế nào?
8. Nên xử lý danh sách nhiều trạng thái trong procedure ra sao để không nối các phần tử thành SQL?
9. `SECURITY INVOKER` và `SECURITY DEFINER` khác nhau về quyền thực thi như thế nào?
10. Vì sao `search_path` có thể quan trọng với function chạy dưới đặc quyền cao?
11. Nếu procedure chạy bằng tài khoản database dùng chung, tenant ID cần được bảo vệ ra sao?
12. Vì sao SQL injection có thể xuất hiện ở background job dù procedure ghi dữ liệu ban đầu an toàn?
13. Binding ở stored procedure có giúp ngăn stored XSS trong trang web đọc dữ liệu ra không?
14. Một kiểm thử chỉ xác nhận HTTP 200 có chứng minh procedure an toàn không? Cần quan sát thêm gì?
15. Ba bằng chứng nào bạn cần để kết luận một procedure thực sự tách dữ liệu khỏi SQL syntax và không vượt quyền?

## Kết luận

**Stored procedure không tự động an toàn.** Nó chỉ là một nơi khác để đặt logic thực thi: ứng dụng có thể gọi sai, procedure có thể ghép dữ liệu thành dynamic SQL, và quyền của procedure có thể rộng hơn quyền người dùng. Phòng chống injection đòi hỏi **parameter binding ở mọi ranh giới thực thi**, **allowlist cho cấu trúc SQL động**, **validation và canonicalization đúng ngữ cảnh**, **quyền tối thiểu**, cùng **kiểm thử kết quả và phạm vi dữ liệu thực tế**. Một lời gọi procedure an toàn chỉ là bước đầu; điều quan trọng là toàn bộ chuỗi từ input đến SQL engine và các consumer tiếp theo vẫn giữ dữ liệu ở vai trò dữ liệu.
