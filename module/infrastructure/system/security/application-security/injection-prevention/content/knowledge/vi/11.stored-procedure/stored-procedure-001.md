# Procedure parameter binding: Truyền tham số an toàn cho stored procedure

## 1. Stored procedure không tự động loại bỏ SQL injection

**Stored procedure** là thủ tục được định nghĩa và thực thi trong hệ quản trị cơ sở dữ liệu (DBMS). Ứng dụng gọi thủ tục bằng tên và các đối số; bên trong thủ tục có thể thực thi một hoặc nhiều câu SQL, kiểm tra điều kiện nghiệp vụ, quản lý lỗi hoặc thực hiện thao tác ghi. **Procedure parameter binding** là cách cung cấp các giá trị đối số bằng API có tham số thay vì ghép chúng thành chuỗi lệnh SQL.

Một nhầm lẫn phổ biến là: **“Đã gọi stored procedure thì không còn SQL injection.”** Thực tế, thủ tục có thể bị đưa vào con đường injection ở **hai vị trí**:

1. **Tại phía ứng dụng gọi thủ tục:** client tạo một câu lệnh `EXEC`, `CALL` hoặc PL/SQL block bằng cách nối giá trị chưa tin cậy vào SQL text.
2. **Bên trong thủ tục:** thủ tục nhận giá trị qua tham số đúng cách, nhưng lại ghép tham số đó vào **dynamic SQL** và thực thi chuỗi vừa tạo.

Biện pháp cần thiết là **binding ở cả hai ranh giới khi có dynamic SQL**: ứng dụng truyền đối số qua API driver; thủ tục sử dụng biến tham số trong **static SQL**, hoặc dùng cơ chế parameter binding riêng của DBMS khi thực thi dynamic SQL.

Bài này thuộc chương **Stored procedure** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu các dạng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi — SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection — với trọng tâm là parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài tập trung vào **stored procedure và SQL injection**, đồng thời đặt giải pháp vào chiến lược phòng thủ nhiều lớp.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện injection tại **call site**, trong **procedure body** và trong các luồng sử dụng lại dữ liệu.
- Phân biệt **static SQL**, **dynamic SQL**, **value parameter** và **SQL identifier**.
- Viết ví dụ binding đúng với SQL Server, PostgreSQL, MySQL và ứng dụng Java/JDBC.
- Dùng `sp_executesql` hoặc `EXECUTE ... USING` đúng vị trí và hiểu giới hạn theo từng DBMS.
- Áp dụng allowlist cho tên bảng/cột hoặc hướng sắp xếp động, thay vì cố bind chúng như giá trị.
- Kiểm tra quyền `EXECUTE`, definer/invoker context, tenant authorization và các bất biến nghiệp vụ.
- Thiết kế test chứng minh **giá trị đầu vào không làm thay đổi SQL structure hoặc phạm vi thao tác**.

## 2. Phân biệt call binding và binding bên trong thủ tục

Hãy xem một luồng yêu cầu tìm khách hàng theo email:

~~~mermaid
flowchart TD
    A["HTTP request: email"] --> B["Ứng dụng: schema / authorization"]
    B --> C["Driver: call procedure + bind arguments"]
    C --> D["Stored procedure nhận p_email"]
    D --> E{"Procedure tạo SQL thế nào?"}
    E -->|"Static SQL sử dụng biến"| F["SQL engine xử lý biến như giá trị"]
    E -->|"Dynamic SQL với bind"| G["Dynamic statement + parameter values"]
    E -->|"Nối p_email vào SQL text"| H["Dữ liệu có thể thành SQL syntax"]
    F --> I["Query shape không do email điều khiển"]
    G --> I
    H --> J["SQL injection risk"]
~~~

| Ranh giới | Làm đúng | Làm sai |
| --- | --- | --- |
| **HTTP → ứng dụng** | Parse kiểu/độ dài, xác định actor và tenant từ ngữ cảnh tin cậy. | Tin request chứa tenantId hay role là bằng chứng quyền. |
| **Ứng dụng → procedure** | Gọi procedure qua parameter API của driver. | Nối email vào chuỗi `EXEC ... 'email'` rồi gửi đi. |
| **Procedure → static SQL** | Dùng biến tham số trực tiếp trong `WHERE` hoặc `VALUES`. | Chuyển SQL tĩnh thành string động không cần thiết. |
| **Procedure → dynamic SQL** | Bind lại giá trị bằng cơ chế dynamic statement parameter của DBMS. | Nối tham số vào câu `EXEC(...)`/`EXECUTE`. |
| **Dynamic identifier** | Chọn tên bảng/cột từ allowlist và quote identifier đúng dialect. | Chèn raw tên bảng/cột do client chọn. |
| **SQL engine → dữ liệu** | Chỉ đọc/ghi theo quyền, tenant, trạng thái được phép. | Tưởng parameterization tự kiểm tra authorization. |

Một giá trị được truyền đúng thành tham số đầu vào của stored procedure **chưa tự được bảo vệ vĩnh viễn**: nếu nó được nối vào một câu SQL mới, ranh giới dữ liệu–cú pháp lại bị phá vỡ.

## 3. Ví dụ nền tảng với SQL Server: static SQL

Giả sử ứng dụng sử dụng bảng `dbo.Customers` với các cột `CustomerId`, `TenantId`, `Email`. Stored procedure chỉ tìm khách hàng thuộc tenant hiện tại theo email.

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindCustomerByEmail
    @TenantId BIGINT,
    @Email NVARCHAR(320)
AS
BEGIN
    SET NOCOUNT ON;

    SELECT CustomerId, Email
    FROM dbo.Customers
    WHERE TenantId = @TenantId
      AND Email = @Email;
END;
GO
~~~

Đây là **static SQL**: SQL Server biết cấu trúc truy vấn và dùng `@TenantId`, `@Email` làm biến giá trị trong điều kiện. Tên email chứa dấu nháy đơn vẫn là dữ liệu, không trở thành một toán tử SQL.

### 3.1. Gọi bằng tham số từ ứng dụng

Ví dụ Python với driver `pyodbc`:

~~~python
def find_customer(cursor, tenant_id: int, email: str):
    if type(tenant_id) is not int or tenant_id <= 0:
        raise ValueError("Invalid tenant")
    if type(email) is not str or len(email) > 320:
        raise ValueError("Invalid email value")

    # ? là placeholder của pyodbc.
    cursor.execute(
        "EXEC dbo.FindCustomerByEmail @TenantId=?, @Email=?",
        (tenant_id, email),
    )
    return cursor.fetchall()
~~~

Các giá trị được cung cấp **riêng** cho driver; không chèn dấu nháy và không dùng Python string formatting để thay `?`. Cú pháp gọi và placeholder có thể khác với các driver khác; phải dùng API mà driver thực sự hỗ trợ.

**Ví dụ không an toàn tại call site:**

~~~python
# KHÔNG AN TOÀN: email trở thành một phần của SQL text.
command = (
    "EXEC dbo.FindCustomerByEmail "
    f"@TenantId={tenant_id}, @Email='{email}'"
)
cursor.execute(command)
~~~

Ngay cả khi body của procedure dùng static SQL an toàn, đoạn gọi thủ tục bằng phép nối chuỗi **vẫn tạo rủi ro** trước khi tham số đến được thủ tục.

### 3.2. Trong Java/JDBC: CallableStatement

~~~java
String call = "{call dbo.FindCustomerByEmail(?, ?)}";

try (CallableStatement statement =
         connection.prepareCall(call)) {

    statement.setLong(1, authenticatedTenantId);
    statement.setString(2, requestedEmail);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            long customerId = rs.getLong("CustomerId");
            String email = rs.getString("Email");
            // Chỉ sử dụng bản ghi trong phạm vi quyền.
        }
    }
}
~~~

`prepareCall` và các phương thức `setLong`, `setString` giúp tách procedure call khỏi tham số. Hình thức escape call, cách lấy result set/OUT parameter và số result set phụ thuộc driver/database; ví dụ minh họa thủ tục trả một result set.

**Phân biệt:** API `CallableStatement` là cơ chế binding phía ứng dụng; **nó không kiểm tra hộ phần dynamic SQL bên trong procedure**.

## 4. Phản ví dụ: procedure nhận tham số nhưng vẫn dễ bị injection

Một procedure có thể nhận `@Email` đúng cách rồi xây SQL động sai:

~~~sql
-- KHÔNG AN TOÀN: minh họa anti-pattern.
CREATE OR ALTER PROCEDURE dbo.FindCustomerUnsafe
    @Email NVARCHAR(320)
AS
BEGIN
    DECLARE @sql NVARCHAR(MAX);

    SET @sql =
        N'SELECT CustomerId FROM dbo.Customers WHERE Email = N'''
        + @Email + N'''';

    EXEC (@sql);
END;
GO
~~~

Điều gì xảy ra?

1. Ứng dụng có thể dùng `CallableStatement` để truyền `@Email` vào procedure; bước đầu này có binding.
2. Procedure tự đặt dấu nháy quanh `@Email` và tạo một **chuỗi SQL hoàn chỉnh**.
3. SQL Server diễn giải `@sql` như một câu lệnh mới. Ký tự trong email có thể ảnh hưởng cấu trúc truy vấn.
4. Cơ chế binding tại phía ứng dụng **không được kế thừa** vào câu lệnh động vừa tạo.

Điểm yếu không nằm ở việc procedure có nhiều tham số hay stored procedure được tạo bằng một quyền cụ thể. Nó nằm ở **thao tác ghép dữ liệu thành cú pháp SQL ở lần diễn giải thứ hai**.

Không nên sửa bằng cách chỉ thay dấu nháy đơn thành hai dấu nháy trong chuỗi. Manual escaping có thể phức tạp theo kiểu, ngữ cảnh, dialect, collation và thay đổi chương trình. **Ưu tiên binding thay cho tự nối.**

## 5. SQL Server: dùng sp_executesql để bind dynamic SQL

Nếu nghiệp vụ thật sự cần dynamic SQL, SQL Server cung cấp `sys.sp_executesql` với danh sách tham số riêng.

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindCustomerSafeDynamic
    @TenantId BIGINT,
    @Email NVARCHAR(320)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @sql NVARCHAR(MAX) =
        N'SELECT CustomerId, Email FROM dbo.Customers
          WHERE TenantId = @tenant AND Email = @email';

    EXEC sys.sp_executesql
        @stmt = @sql,
        @params = N'@tenant BIGINT, @email NVARCHAR(320)',
        @tenant = @TenantId,
        @email = @Email;
END;
GO
~~~

Giải thích:

- `@stmt` là câu SQL động **có placeholder tham số**, thay vì chứa giá trị email đã nội suy.
- `@params` khai báo tên và kiểu của các tham số dùng **trong câu SQL động**.
- `@tenant = @TenantId` và `@email = @Email` truyền các giá trị hiện có vào câu SQL động.
- Dù giá trị `@Email` có ký tự đặc biệt, nó vẫn được xử lý ở **vị trí dữ liệu**.

Ở đây có **hai cấp** tham số:

| Cấp | Tham số | Vai trò |
| --- | --- | --- |
| Procedure interface | `@TenantId`, `@Email` | Nhận giá trị từ ứng dụng khi gọi procedure. |
| Dynamic statement | `@tenant`, `@email` | Binding giá trị vào câu SQL tạo bởi procedure. |

Trong ví dụ này, việc dùng dynamic SQL không cần thiết vì truy vấn tĩnh đã đủ đáp ứng nghiệp vụ; mục đích là phân biệt **cơ chế binding nội bộ**.

### 5.1. sp_executesql không làm an toàn SQL text tự ghép

Phản ví dụ:

~~~sql
-- KHÔNG AN TOÀN: SQL text đã bị ghép trước khi gọi sp_executesql.
SET @sql = N'SELECT CustomerId FROM dbo.Customers WHERE Email = N'''
         + @Email + N'''';

EXEC sys.sp_executesql @stmt = @sql;
~~~

Gọi `sp_executesql` ở đây **không sửa được việc dữ liệu đã thành cú pháp** trong `@sql`. Phải để giá trị ngoài statement text và khai báo tham số trong `@params`.

### 5.2. Không thể bind tên bảng hoặc tên cột như giá trị

SQL parameter binding không có nghĩa `@table` có thể tự thay thành tên bảng trong `FROM`. Những thứ như tên bảng/cột, hướng `ASC`/`DESC` và toán tử tạo nên **cấu trúc SQL**, không phải value thông thường.

Để cho client chọn cột sắp xếp, ánh xạ lựa chọn sang một tập tên do server định nghĩa:

~~~sql
CREATE OR ALTER PROCEDURE dbo.ListCustomers
    @TenantId BIGINT,
    @SortKey NVARCHAR(20),
    @Direction NVARCHAR(4)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @SortColumn SYSNAME =
        CASE @SortKey
            WHEN N'name' THEN N'DisplayName'
            WHEN N'created' THEN N'CreatedAt'
            WHEN N'id' THEN N'CustomerId'
            ELSE NULL
        END;

    DECLARE @SortDirection NVARCHAR(4) =
        CASE LOWER(@Direction)
            WHEN N'asc' THEN N'ASC'
            WHEN N'desc' THEN N'DESC'
            ELSE NULL
        END;

    IF @SortColumn IS NULL OR @SortDirection IS NULL
        THROW 50001, 'Invalid sort selection', 1;

    DECLARE @sql NVARCHAR(MAX) =
        N'SELECT CustomerId, DisplayName, CreatedAt
            FROM dbo.Customers
           WHERE TenantId = @tenant
           ORDER BY ' + QUOTENAME(@SortColumn) + N' ' + @SortDirection;

    EXEC sys.sp_executesql
        @stmt = @sql,
        @params = N'@tenant BIGINT',
        @tenant = @TenantId;
END;
GO
~~~

Ở ví dụ này:

- `CASE` ánh xạ các lựa chọn sang **tên cột/hướng do server kiểm soát**.
- `QUOTENAME` tạo cú pháp SQL identifier được delimit đúng cho SQL Server; **QUOTENAME không phải cơ chế cấp quyền**. Allowlists vẫn cần để giới hạn lựa chọn được phép.
- `@TenantId` vẫn được bind làm **value** trong `WHERE`.
- Các tên/keyword nội suy vào `@sql` đều đến từ một tập hằng số đã khai báo, không phải raw user input.

Thực tế có thể đơn giản hơn: nhiều trường hợp chỉ cần xây một trong vài câu SQL tĩnh, hoặc dùng biểu thức `CASE` trong `ORDER BY` nếu phù hợp. **Ít dynamic SQL hơn thường đồng nghĩa ít chỗ cần đánh giá rủi ro hơn.**

## 6. PostgreSQL: function parameters và EXECUTE ... USING

Trong PostgreSQL, phần lớn logic tương tự stored procedure có thể được viết bằng **function** trong PL/pgSQL; cũng có `CREATE PROCEDURE` và `CALL` cho stored procedure. Các ví dụ dưới đây dùng function để minh họa cơ chế **static SQL và dynamic SQL binding** trong PL/pgSQL. Điều đó không có nghĩa hai khái niệm function/procedure hoàn toàn đồng nhất về giao dịch hoặc cách gọi.

### 6.1. Static SQL dùng biến function

~~~sql
CREATE OR REPLACE FUNCTION app.find_customers(
    p_tenant_id BIGINT,
    p_email TEXT
)
RETURNS TABLE(customer_id BIGINT, email TEXT)
LANGUAGE plpgsql
SECURITY INVOKER
AS $function$
BEGIN
    RETURN QUERY
    SELECT c.customer_id, c.email
      FROM app.customers AS c
     WHERE c.tenant_id = p_tenant_id
       AND c.email = p_email;
END;
$function$;
~~~

`p_tenant_id` và `p_email` là các biến tham số của function, không bị ghép thành SQL text. Từ phía ứng dụng, gọi function cũng cần binding:

~~~python
# Ví dụ với psycopg cho PostgreSQL.
with conn.cursor() as cur:
    cur.execute(
        "SELECT customer_id, email "
        "FROM app.find_customers(%s, %s)",
        (authenticated_tenant_id, requested_email),
    )
    rows = cur.fetchall()
~~~

`%s` là value placeholder của driver `psycopg`; không tự sử dụng phép nội suy `%` của Python để thay giá trị vào SQL. Tùy API, cách gọi **procedure** qua `CALL` có thể khác với cách gọi **function** qua `SELECT`.

### 6.2. Dynamic SQL an toàn với EXECUTE ... USING

Trong PL/pgSQL, `EXECUTE` thực thi một câu SQL động. Muốn đưa giá trị vào câu lệnh này, dùng **`USING`** với các placeholder `$1`, `$2` trong **dynamic command**:

~~~sql
CREATE OR REPLACE FUNCTION app.find_customers_dynamic(
    p_tenant_id BIGINT,
    p_email TEXT
)
RETURNS TABLE(customer_id BIGINT, email TEXT)
LANGUAGE plpgsql
SECURITY INVOKER
AS $function$
BEGIN
    RETURN QUERY EXECUTE
        'SELECT c.customer_id, c.email
           FROM app.customers AS c
          WHERE c.tenant_id = $1
            AND c.email = $2'
        USING p_tenant_id, p_email;
END;
$function$;
~~~

**Đúng:** `USING` cung cấp giá trị riêng cho dynamic statement. **Sai:** nối `p_email` vào string SQL, thêm dấu nháy bằng tay rồi gọi `EXECUTE`.

`EXECUTE ... USING` trong PL/pgSQL là cơ chế dành cho câu lệnh dynamic bên trong function/procedure; không nên nhầm nó với việc truyền tham số qua API Python/Java ở phía ứng dụng.

### 6.3. Identifier động: allowlist, format %I và quote_ident

Trong PostgreSQL, value placeholder `$1` **không** đại diện cho tên bảng/cột. Khi buộc phải thay đổi identifier:

~~~sql
CREATE OR REPLACE FUNCTION app.customer_count_by_column(
    p_column TEXT,
    p_value TEXT
)
RETURNS BIGINT
LANGUAGE plpgsql
SECURITY INVOKER
AS $function$
DECLARE
    v_column TEXT;
    v_count BIGINT;
BEGIN
    v_column := CASE p_column
        WHEN 'email' THEN 'email'
        WHEN 'external_ref' THEN 'external_ref'
        ELSE NULL
    END;

    IF v_column IS NULL THEN
        RAISE EXCEPTION 'Unsupported column';
    END IF;

    EXECUTE format(
        'SELECT count(*) FROM app.customers WHERE %I = $1',
        v_column
    )
    INTO v_count
    USING p_value;

    RETURN v_count;
END;
$function$;
~~~

`format('%I', identifier)` quote identifier theo quy tắc PostgreSQL; các giá trị vẫn được bind qua `USING`. Một tên cột được quote đúng **không chứng minh client được phép tra cứu cột đó**, vì vậy allowlist vẫn là bắt buộc. Nếu field có kiểu khác nhau, thiết kế cần có API/nhánh truy vấn xử lý đúng kiểu thay vì ép mọi thứ thành text.

## 7. MySQL: procedure parameters và dynamic SQL có giới hạn riêng

Trong MySQL, một stored procedure có thể dùng tham số trực tiếp với static SQL:

~~~sql
DELIMITER //

CREATE PROCEDURE find_customer(
    IN p_tenant_id BIGINT,
    IN p_email VARCHAR(320)
)
BEGIN
    SELECT customer_id, email
      FROM customers
     WHERE tenant_id = p_tenant_id
       AND email = p_email;
END//

DELIMITER ;
~~~

Ứng dụng nên gọi procedure bằng API có tham số của driver. Ví dụ Python với MySQL Connector/Python:

~~~python
# Ví dụ dành cho driver hỗ trợ callproc.
cursor.callproc(
    "find_customer",
    (authenticated_tenant_id, requested_email),
)
# Cách đọc result sets phụ thuộc API driver.
~~~

Không dựng chuỗi `CALL find_customer(..., 'email')` bằng phép nối giá trị từ request.

Với dynamic SQL trong MySQL, cơ chế `PREPARE` / `EXECUTE ... USING` có cú pháp và giới hạn khác SQL Server/PostgreSQL. Trong các phiên bản MySQL hỗ trợ chuẩn bị statement bên trong stored procedure, có thể truyền value qua **session user variables** được cung cấp cho `EXECUTE ... USING`. Các biến này thuộc phạm vi session; cần quản lý vòng đời cẩn thận khi connection được tái sử dụng và không nhầm biến local với user variable. Không cố suy rằng `sp_executesql` hoặc cú pháp `USING` của PostgreSQL áp dụng nguyên xi cho MySQL.

**Thiết kế ưu tiên:** nếu mục tiêu chỉ là lọc theo các biến đầu vào, dùng **static SQL** trong procedure như ví dụ trên. Chỉ dùng dynamic SQL khi nghiệp vụ thật sự cần, và đối chiếu chính xác phiên bản DBMS cùng tài liệu driver.

## 8. Oracle PL/SQL: bind variables với EXECUTE IMMEDIATE

Oracle PL/SQL hỗ trợ cơ chế dynamic SQL bằng `EXECUTE IMMEDIATE`. Đối với giá trị, sử dụng `USING` thay vì nội suy dữ liệu vào chuỗi:

~~~sql
-- Minh họa ý tưởng trong thân một PL/SQL procedure.
DECLARE
    v_count NUMBER;
    p_tenant_id NUMBER := 42;
    p_email VARCHAR2(320) := 'person@example.test';
BEGIN
    EXECUTE IMMEDIATE
        'SELECT COUNT(*) FROM app.customers
          WHERE tenant_id = :tenant_id
            AND email = :email'
        INTO v_count
        USING p_tenant_id, p_email;
END;
/
~~~

Dấu `:tenant_id` và `:email` trong dynamic SQL là bind placeholders; các giá trị được truyền qua `USING`. Cú pháp chi tiết của OUT/IN OUT binds và câu lệnh DML có thể khác nhau. Khi cần tên object/column động, ưu tiên mapping allowlist và các API kiểm tra identifier dành cho Oracle, ví dụ các hàm thích hợp trong `DBMS_ASSERT`, thay vì ghép raw tên nhận từ request. **Kiểm tra identifier hợp lệ không đồng nghĩa đã cấp quyền sử dụng identifier đó.**

Các DBMS có nhiều khác biệt về cách quote identifier, giao dịch, context quyền và API chuẩn bị câu lệnh. Nguyên tắc chung là **biến nào là dữ liệu thì bind; thành phần cấu trúc thì giới hạn bằng allowlist và builder an toàn theo dialect**.

## 9. Cách xử lý IN, LIKE, NULL và kiểu dữ liệu

### 9.1. Danh sách IN

Một placeholder thường là **một giá trị**, không có nghĩa tự chuyển chuỗi `'1,2,3'` thành ba phần tử SQL. Một số DBMS hỗ trợ table-valued parameters, array binds, temporary tables hoặc API binding collection. Chọn cơ chế phù hợp thay vì ghép ID thành câu `IN (...)` từ raw input.

Ví dụ SQL Server với **table-valued parameter**:

~~~sql
-- Định nghĩa kiểu table do DB quản lý.
CREATE TYPE dbo.IdList AS TABLE (Id BIGINT NOT NULL);
GO

CREATE OR ALTER PROCEDURE dbo.FindOrdersByIds
    @TenantId BIGINT,
    @Ids dbo.IdList READONLY
AS
BEGIN
    SET NOCOUNT ON;

    SELECT o.OrderId, o.Status
      FROM dbo.Orders AS o
      JOIN @Ids AS selected ON selected.Id = o.OrderId
     WHERE o.TenantId = @TenantId;
END;
GO
~~~

Ứng dụng phải sử dụng driver/API hỗ trợ truyền table-valued parameter, áp giới hạn số lượng/phần tử và kiểm tra quyền cho các order ID. Không coi ví dụ là lời khuyên tạo type mới cho mọi endpoint: tập ID nhỏ hoặc query đơn giản có thể được xử lý bằng placeholder array/từng tham số tùy DB.

### 9.2. LIKE: binding không loại bỏ semantics của wildcard

Ngay cả khi một pattern được bind như value, dấu `%` và `_` thường là wildcard trong `LIKE`. Nếu nghiệp vụ yêu cầu tìm **literal text**, phải escape các wildcard theo cú pháp DB, rồi **vẫn bind** pattern.

Ví dụ với SQL Server:

~~~sql
-- @SearchTerm là parameter string của procedure.
-- Ví dụ dùng ! làm ký tự ESCAPE trong SQL LIKE.
DECLARE @Pattern NVARCHAR(600);

SET @Pattern = N'%' +
    REPLACE(
        REPLACE(
            REPLACE(@SearchTerm, N'!', N'!!'),
        N'%', N'!%'),
    N'_', N'!_')
    + N'%';

SELECT CustomerId, DisplayName
FROM dbo.Customers
WHERE DisplayName LIKE @Pattern ESCAPE N'!';
~~~

Nếu hệ thống có quy tắc collation và wildcard khác (ví dụ các pattern đặc thù của SQL Server), cần xem xét **toàn bộ grammar LIKE** được hỗ trợ và kiểm thử chuỗi đặc biệt theo dialect. Đây là vấn đề về **ý nghĩa bộ lọc**, không phải bằng chứng rằng parameter binding đã bị phá vỡ.

### 9.3. NULL, số và ngày tháng

- Khai báo đúng kiểu tham số thay vì nhận mọi giá trị như string rồi tự đổi kiểu trong câu SQL động.
- Xác định rõ `NULL` nghĩa là không lọc, lọc bản ghi có giá trị null, hay từ chối request; đây là **quy tắc nghiệp vụ**.
- Không ghép text `NULL` vào biểu thức, và không giả định `column = NULL` tương đương `IS NULL`.
- Giới hạn số lượng, độ dài, giá trị ngày và miền số trước khi thực thi; dùng typed binding để giảm chuyển đổi mơ hồ và lỗi hiệu năng.
- Tránh dùng literal định dạng ngày phụ thuộc locale khi binding giá trị kiểu date/datetime đã được driver hỗ trợ.

## 10. Tham số có ý nghĩa về quyền: không tin tenantId do client khai

Một procedure có binding đúng vẫn có thể đọc hoặc sửa dữ liệu không thuộc quyền nếu **ngữ cảnh authorization không được xác minh**.

~~~sql
-- Về SQL injection là an toàn ở vị trí @CustomerId,
-- nhưng thiếu ràng buộc tenant nếu người gọi được chọn ID tùy ý.
CREATE OR ALTER PROCEDURE dbo.GetCustomerById
    @CustomerId BIGINT
AS
BEGIN
    SELECT CustomerId, TenantId, Email
    FROM dbo.Customers
    WHERE CustomerId = @CustomerId;
END;
GO
~~~

Cần kiểm tra actor/tenant/target/action:

~~~sql
CREATE OR ALTER PROCEDURE dbo.GetCustomerByIdScoped
    @CustomerId BIGINT,
    @TenantId BIGINT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT CustomerId, Email
    FROM dbo.Customers
    WHERE CustomerId = @CustomerId
      AND TenantId = @TenantId;
END;
GO
~~~

Tuy nhiên, có thêm tham số `@TenantId` **chưa đủ** nếu caller có thể tùy ý khai tenant của người khác. Ứng dụng phải lấy tenant từ **ngữ cảnh xác thực đã được server kiểm chứng**, hoặc áp chính sách truy cập đáng tin ở database. Nếu có nhiều đường gọi procedure, cần xác định rõ chỗ nào chịu trách nhiệm kiểm tra quyền.

### 10.1. Tránh confused deputy với procedure đặc quyền

Một procedure có thể thực thi với **quyền mạnh hơn caller** để hoàn thành tác vụ giới hạn. Đây là một tính năng hữu ích nhưng cũng có thể khiến procedure thành **confused deputy** nếu cho phép caller chọn tài nguyên hoặc thao tác tùy ý.

Các kiểm tra cần có:

1. Chỉ cấp quyền `EXECUTE` cho các role cần dùng.
2. Procedure chỉ thực hiện những thao tác đã định nghĩa và kiểm tra actor/target/tenant.
3. Không cho client tùy chọn tên bảng, stored procedure khác hoặc SQL fragment.
4. Tránh dùng quyền owner/definer rộng hơn mục tiêu cần thiết.
5. Audit các thay đổi nhạy cảm và kiểm tra side effect, không chỉ kết quả trả về.

Trong SQL Server, có nhiều cơ chế context/quyền như **ownership chaining**, `EXECUTE AS` và module signing. Trong PostgreSQL có `SECURITY INVOKER` / `SECURITY DEFINER`. Trong MySQL có `SQL SECURITY INVOKER` / `SQL SECURITY DEFINER`. Chúng có ngữ nghĩa khác nhau; cần đánh giá theo DBMS và chính sách tổ chức, không coi “definer” là trạng thái mặc định an toàn.

## 11. SECURITY DEFINER/EXECUTE AS: đặt ranh giới đặc quyền chính xác

### 11.1. PostgreSQL SECURITY DEFINER và search_path

Một PostgreSQL function `SECURITY DEFINER` thường thực thi với quyền của owner function. Nếu function sử dụng tên object không được schema-qualify và `search_path` chứa schema mà người dùng không đáng tin được phép tạo object, logic có thể tham chiếu object không mong muốn.

Các nguyên tắc khi thật sự cần function đặc quyền:

- Chỉ dùng `SECURITY DEFINER` khi nghiệp vụ buộc phải nâng quyền; nếu không, giữ `SECURITY INVOKER`.
- Dùng tên object với schema đáng tin, giới hạn `search_path` trong function ở những schema tin cậy; đưa `pg_temp` ở cuối khi phù hợp theo hướng dẫn bảo mật PostgreSQL.
- Kiểm soát quyền tạo object trong schema được function tìm kiếm.
- Cấp và thu hồi quyền `EXECUTE` có chủ đích, xét việc quyền EXECUTE có thể được cấp mặc định cho PUBLIC tùy cấu hình.
- Kiểm tra input, quyền caller và các câu dynamic SQL bên trong; chức năng đặc quyền **không làm các chuỗi SQL tự an toàn**.

~~~sql
-- Minh họa khung định nghĩa function có ranh giới search_path.
CREATE OR REPLACE FUNCTION app.read_scoped_count(
    p_tenant_id BIGINT
)
RETURNS BIGINT
LANGUAGE sql
SECURITY DEFINER
SET search_path = app, pg_temp
AS $function$
    SELECT count(*)
    FROM app.customers
    WHERE tenant_id = p_tenant_id;
$function$;
~~~

Khung này **không phải mẫu cấp quyền hoàn chỉnh**: cần chỉ định owner tin cậy, phân quyền EXECUTE, xác minh tenant của caller và cân nhắc transaction khi triển khai thật. Nếu function definer chỉ nhận `p_tenant_id` rồi tin nguyên giá trị do người dùng khai, nó có thể lộ số liệu chéo tenant dù SQL đã binding đúng.

### 11.2. SQL Server và MySQL

- Với SQL Server, đánh giá `EXECUTE AS CALLER/OWNER`, permission chaining, module signing và database role. Chỉ cấp quyền thao tác phù hợp để procedure thực hiện nhiệm vụ.
- Với MySQL, phân biệt `SQL SECURITY DEFINER` và `SQL SECURITY INVOKER`; bảo đảm account definer có quyền tối thiểu và thủ tục không cho client điều khiển dynamic SQL hoặc bảng nhạy cảm.
- Với mọi DBMS, **quyền EXECUTE trên procedure không thay thế validation và authorization bên trong nghiệp vụ**.

## 12. Transaction và kiểm soát cập nhật: chống injection chưa đủ

Stored procedure thường thực hiện thao tác ghi, nên cần bảo vệ **tính toàn vẹn** bên cạnh chống SQL injection.

Ví dụ cập nhật địa chỉ của order khi còn ở trạng thái phù hợp:

~~~sql
CREATE OR ALTER PROCEDURE dbo.UpdateShippingAddress
    @OrderId BIGINT,
    @TenantId BIGINT,
    @Address NVARCHAR(500)
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE dbo.Orders
       SET ShippingAddress = @Address
     WHERE OrderId = @OrderId
       AND TenantId = @TenantId
       AND Status = N'PENDING';

    IF @@ROWCOUNT <> 1
        THROW 50002, 'Order unavailable or not editable', 1;
END;
GO
~~~

**Binding và static SQL** giữ cấu trúc truy vấn; điều kiện `TenantId` và `Status` bảo vệ phạm vi và bất biến nghiệp vụ. Khi có nhiều bước ghi phụ thuộc nhau, cần transaction với xử lý lỗi/rollback theo DBMS và quy ước ownership của transaction. Nếu ứng dụng đã quản lý transaction phía ngoài, procedure không nên tự quyết định commit mà không có hợp đồng rõ ràng.

Một số điểm cần review:

- Giới hạn số bản ghi bị cập nhật/xóa; dùng điều kiện tenant/owner và kiểm tra `rowcount` hoặc tính tương đương.
- Kiểm tra trạng thái hợp lệ **trước side effect**; cân nhắc khóa, optimistic concurrency hoặc điều kiện trạng thái nguyên tử.
- Không cho phép parameter quyết định tùy ý danh sách cột được cập nhật.
- Ghi audit hữu ích nhưng không lưu secrets/token trong log.
- Tài khoản DB được giới hạn quyền, ngay cả khi procedure hỗ trợ nhiều chức năng.

Đầu vào đúng cú pháp và SQL được bind vẫn có thể gây **business logic flaw**; vì vậy không đồng nhất chống SQL injection với an toàn toàn bộ thao tác.

## 13. Second-order injection trong stored procedure

Giả sử một header HTTP hoặc mô tả chiến dịch được lưu bằng câu `INSERT` an toàn. Một procedure phân tích đọc lại giá trị rồi dựng dynamic SQL để tổng hợp báo cáo.

~~~sql
-- Phác họa anti-pattern, không dùng trong production.
-- @StoredLabel đã được đọc an toàn từ một bản ghi khác.
DECLARE @sql NVARCHAR(MAX);

SET @sql = N'SELECT COUNT(*) FROM dbo.Events WHERE Label = N'''
         + @StoredLabel + N'''';

EXEC (@sql);
~~~

Dữ liệu đã qua **database, queue, cache hoặc bảng log** vẫn có thể có nguồn gốc không tin cậy. Khi đưa vào một SQL sink mới, nó vẫn phải được bind:

~~~sql
DECLARE @sql NVARCHAR(MAX) =
    N'SELECT COUNT(*) FROM dbo.Events WHERE Label = @label';

EXEC sys.sp_executesql
    @stmt = @sql,
    @params = N'@label NVARCHAR(500)',
    @label = @StoredLabel;
~~~

Đây là **second-order SQL injection**: đầu vào ảnh hưởng đến câu lệnh ở bước xử lý sau, không phải ngay lúc được lưu. Code review không nên dừng ở controller hoặc lớp repository; cần kiểm tra **job, ETL, report, audit procedure và migration utility** nhận dữ liệu từ các nguồn lưu trữ.

## 14. Phân biệt lỗi tương tự nhưng không phải SQL injection

| Tình huống | Bản chất | Biện pháp chính |
| --- | --- | --- |
| Người dùng đổi nội dung câu SQL bằng input | **SQL injection** | Prepared statement/binding; allowlist phần cấu trúc. |
| Procedure bind đúng nhưng sửa bản ghi tenant khác | **Broken access control** | Authorization, tenant scoping và quyền DB. |
| LIKE pattern chứa `%` làm mở rộng kết quả | **Thay đổi semantics tìm kiếm**, không nhất thiết SQL injection | Quy định wildcard literal hay pattern, escape đúng dialect và bind. |
| DB user có quyền DDL không cần thiết | **Excessive privilege** | Least privilege, tách vai trò và quyền EXECUTE. |
| Procedure chạy sai transaction hoặc cập nhật một nửa | **Integrity/business logic flaw** | Transaction, constraints, rollback và idempotency. |
| Giá trị từ procedure được đưa vào HTML như markup | **XSS** tại browser sink | Contextual output encoding, DOM text API hoặc sanitizer. |
| Tool AI đọc kết quả procedure rồi làm theo chỉ dẫn trong dữ liệu | **Prompt injection** | Phân cấp chỉ dẫn, schema tool và kiểm tra quyền thực thi độc lập. |

Một hệ thống có thể mắc nhiều lỗi cùng lúc. Phòng vệ theo ngữ cảnh bảo đảm **mỗi interpreter và mỗi trust boundary** được xử lý bằng cơ chế đúng loại.

## 15. Chiến lược kiểm thử procedure parameter binding

Kiểm thử cần xác nhận **dữ liệu đầu vào không thay đổi SQL structure, kết quả hoặc quyền thao tác ngoài quy định**. Dùng môi trường thử nghiệm, tài khoản quyền thấp và dữ liệu giả lập.

| Ca thử | Thiết lập | Kết quả mong muốn |
| --- | --- | --- |
| Giá trị có dấu nháy đơn | Email/tên như `O'Reilly` trong field cho phép văn bản tự do | Stored procedure trả/lưu đúng literal; không gây SQL syntax error do nối chuỗi. |
| Chuỗi giống toán tử SQL | Field string chứa ký tự có ý nghĩa với parser | Vẫn được xử lý như một value; không nới điều kiện truy vấn. |
| Call site sử dụng JDBC/pyodbc | Truyền giá trị bất thường qua API tham số | Không có phép nối giá trị vào `EXEC`/`CALL` text. |
| Dynamic SQL trong procedure | Procedure sử dụng `sp_executesql` hoặc `EXECUTE ... USING` | SQL shape không phụ thuộc nội dung value; chỉ có bound params thay đổi. |
| Dynamic sort/table name | Lựa chọn nằm ngoài allowlist | Từ chối; không chèn raw identifier vào SQL text. |
| Danh sách IN | 0, 1, nhiều phần tử và vượt giới hạn | Kết quả theo chính sách; không nội suy danh sách raw thành SQL. |
| LIKE wildcard | Chuỗi tìm kiếm có `%`, `_` và ký tự escape | Literal/pattern semantics theo hợp đồng và value vẫn bind. |
| NULL/type/range | null, số âm, dữ liệu rất dài, kiểu không hợp lệ | Parser và procedure xử lý theo hợp đồng, không lỗi khó kiểm soát. |
| Tenant scope | User A cung cấp ID thuộc tenant B | Không đọc/ghi B ngay cả khi cú pháp query hoàn toàn hợp lệ. |
| Privileged procedure | Caller chỉ có EXECUTE hoặc quyền hạn chế | Không thể thao tác bảng hoặc chức năng ngoài nghiệp vụ đã cấp. |
| Second-order dữ liệu | Header/label đã lưu rồi dùng trong report procedure | Report query tiếp tục bind; không đưa dữ liệu đã lưu vào SQL syntax. |
| Giao dịch nhiều bước | Một bước ghi thất bại giữa chừng | Transaction/rollback bảo toàn trạng thái theo quy tắc. |

### 15.1. Mẫu test tích hợp

~~~text
Arrange:
  - Tạo tenant A và B, mỗi tenant có khách hàng và đơn hàng riêng.
  - Tạo một tên hiển thị có dấu nháy đơn nhưng hợp lệ theo hợp đồng.
  - Thiết lập tài khoản database có quyền đủ cho use case, không có quyền admin.
Act:
  - Gọi procedure tìm tên bằng parameter API.
  - Gọi procedure báo cáo dynamic SQL với cùng giá trị.
  - User A yêu cầu cập nhật đơn hàng của tenant B.
Assert:
  - Cả hai procedure đọc đúng literal value, không đổi SQL structure.
  - Không có bản ghi B bị thay đổi hoặc rò rỉ ngoài quyền.
  - Câu UPDATE bị từ chối hoặc không cập nhật khi trạng thái sai.
  - Audit ghi đúng actor, target và kết quả, không lộ token hay bí mật.
~~~

Không chỉ dựa vào HTTP 200/400 hoặc lỗi parser. Kiểm tra **trạng thái dữ liệu trước/sau** và quyền thực tế của DB account. Một request trả lỗi vẫn có thể đã gây side effect trước khi transaction rollback.

### 15.2. Review và instrument động

- Tại ứng dụng, xác minh dùng `CallableStatement`, `cursor.execute(sql, values)` hoặc procedure call API thật sự hỗ trợ binding.
- Trong procedure, tìm `EXEC(@sql)`, `EXECUTE immediate`, `PREPARE`, chuỗi SQL được nối bằng `+` hoặc `CONCAT`; xác định liệu phần nối có phải **input/value** hay **identifier từ allowlist**.
- Với SQL Server, kiểm tra `sp_executesql` có **param definition và actual values** hay chỉ nhận statement text đã ghép.
- Với PostgreSQL, kiểm tra `EXECUTE ... USING` cho value và `format('%I', ...)` kết hợp allowlist cho identifier.
- Với các query có side effect, kiểm tra rowcount, tenant filter, transaction và quyền.
- Tránh ghi trực tiếp mật khẩu, token hoặc dữ liệu cá nhân nhạy cảm trong trace; log SQL đã render để debug **không tự chứng minh** driver đã nối chuỗi khi thực thi.

## 16. Những sai lầm và cách sửa

**Sai lầm 1: “Stored procedure là an toàn vì đã được biên dịch sẵn.”** Static SQL dùng biến có đặc tính tốt, nhưng dynamic SQL trong procedure vẫn có thể bị injection. Cần xem câu SQL được xây thực tế.

**Sai lầm 2: “Dùng CallableStatement rồi nên procedure muốn làm gì cũng được.”** Binding tại call site không chuyển thành binding trong một dynamic statement mới. Hãy bind lại ở lớp thực thi dynamic SQL.

**Sai lầm 3: “Chỉ cần QUOTENAME/quote_ident mọi input.”** Quote identifier chỉ áp dụng ngữ pháp tên object và không kiểm tra quyền. **Value phải bind**, identifier động phải được allowlist trước khi quote.

**Sai lầm 4: “Nếu không bind được bảng/cột thì ghép tên người dùng vào query.”** Không. Chọn một tập tên/keyword cố định hoặc dựng các nhánh câu SQL sẵn. Việc tên đúng regex chưa bảo đảm được phép sử dụng.

**Sai lầm 5: “Chỉ cần xóa dấu nháy đơn trong tên.”** Blacklist phá dữ liệu hợp lệ, khó bao phủ mọi tình huống. Hãy giữ giá trị nguyên bản theo hợp đồng và dùng parameterization.

**Sai lầm 6: “Procedure có quyền owner thì không cần kiểm tra tenant.”** Quyền definer/owner có thể làm hậu quả **lớn hơn** nếu một caller được dẫn dắt thực thi chức năng ngoài mục đích. Cần authorization và giới hạn quyền độc lập.

**Sai lầm 7: “Dữ liệu DB đã được INSERT an toàn thì có thể nội suy ở report.”** Không. Second-order injection xảy ra khi dữ liệu được đọc lại rồi chuyển thành SQL syntax.

**Sai lầm 8: “Binding thay thế validation và business rules.”** Binding bảo vệ ranh giới cú pháp, nhưng không bảo đảm giá trị nằm trong miền cho phép hoặc người gọi có quyền cập nhật bản ghi.

**Sai lầm 9: “WAF sẽ chặn mọi lỗi injection trong procedure.”** Job nội bộ, queue và batch có thể không qua WAF. Phòng vệ gốc phải nằm tại SQL sink.

**Sai lầm 10: “Có log nghĩa là chắc chắn phát hiện được khai thác.”** Cần tín hiệu đúng, giám sát hữu ích, quyền truy cập log rõ ràng và quy trình khôi phục có kiểm chứng.

## 17. Checklist thiết kế và code review

1. **Nguồn dữ liệu:** Tham số procedure đến từ request, service, queue, DB, log hay file nào?
2. **Call site:** Ứng dụng có dùng driver parameter API thay vì dựng chuỗi `EXEC`/`CALL`?
3. **Static SQL:** Có thể dùng truy vấn tĩnh với biến procedure thay cho dynamic SQL không?
4. **Dynamic SQL:** Nếu cần, mỗi **value** có bind bằng `sp_executesql` / `EXECUTE ... USING` / API tương ứng không?
5. **Identifier:** Tên bảng/cột, toán tử, hướng sort có map qua allowlist trước khi quote?
6. **Kiểu dữ liệu:** Parameter SQL có type/length phù hợp, giá trị bất thường/null được xử lý đúng?
7. **List và LIKE:** Có xử lý collection an toàn, wildcard semantics và giới hạn kết quả?
8. **Authorization:** Actor, tenant, target, action và trạng thái có được xác minh tại ranh giới đáng tin?
9. **Privilege context:** Procedure chạy theo invoker/definer/owner nào, có thể chạm object nào?
10. **Schema resolution:** Với function đặc quyền, search_path, schema và quyền tạo object đã được khóa phù hợp?
11. **Transaction:** Có side effect nào xảy ra trước validation, authorization hoặc rollback không?
12. **Second-order:** Query trong report/ETL/worker có bind lại dữ liệu đã lưu không?
13. **Audit:** Có log kết quả, số bản ghi thay đổi, quyền và nguồn tương quan mà không làm lộ secrets?
14. **Kiểm thử:** Test dấu nháy, kiểu sai, sort lạ, tenant chéo, quyền DB thấp và lỗi giữa transaction đã có chưa?

## 18. Câu hỏi ôn tập

**Câu 1.** Ứng dụng dùng `CallableStatement` để gọi procedure. Bên trong procedure có `EXEC(@sql)` với `@sql` được nối từ tham số. Có còn SQL injection không?

**Trả lời:** Có thể còn. `CallableStatement` bảo vệ ranh giới truyền tham số ở call site, nhưng câu dynamic SQL bên trong vẫn có thể nhận dữ liệu ở vị trí cú pháp. Phải bind value một lần nữa khi thực thi dynamic statement.

**Câu 2.** `sp_executesql` có luôn chống được injection nếu được gọi sau khi ghép string?

**Trả lời:** Không. Nó chỉ có thể bảo vệ value khi statement text chứa **placeholder**, có `@params` khai báo và giá trị được bind. Nếu input đã bị nối vào `@stmt` thành cú pháp, gọi `sp_executesql` không sửa được lỗi.

**Câu 3.** Tại sao không truyền tên cột vào value placeholder?

**Trả lời:** Value parameter đại diện cho **dữ liệu**, không phải SQL identifier. Tên cột là thành phần cú pháp; phải chọn từ allowlist và quote bằng API đúng dialect khi cần.

**Câu 4.** Function `SECURITY DEFINER` trong PostgreSQL có nghĩa là có thể tin `p_tenant_id` được truyền vào không?

**Trả lời:** Không. Quyền chạy với owner khác với authorization của caller trên tenant. Function cần xác minh phạm vi quyền, quản lý search_path và tránh để đầu vào điều khiển tài nguyên đặc quyền.

**Câu 5.** Stored procedure đã ghi một nhãn an toàn bằng static SQL; report procedure đọc lại nhãn rồi ghép vào dynamic SQL. Vì sao vẫn nguy hiểm?

**Trả lời:** Vì nhãn vẫn là dữ liệu có nguồn gốc không tin cậy và đã được **diễn giải lần thứ hai** thành SQL text. Đó là second-order SQL injection; report procedure phải bind lại dữ liệu ở dynamic sink mới.

## 19. Ghi nhớ

**Procedure parameter binding cần được duy trì tại mọi lần dữ liệu đi vào một SQL interpreter.** Gọi procedure bằng API của driver với các tham số riêng; dùng biến procedure trong static SQL; khi thật sự cần dynamic SQL, bind các value bằng cơ chế tương ứng của DBMS — ví dụ `sp_executesql` ở SQL Server hoặc `EXECUTE ... USING` trong PostgreSQL/PLpgSQL. Nếu một tham số đã bị nối vào SQL text, việc gọi tên một API “prepared” sau đó không làm nó tự trở lại vai trò dữ liệu.

**Stored procedure không phải ranh giới tin cậy tuyệt đối.** Kiểm soát identifier động bằng allowlist, áp dụng schema validation, quyền EXECUTE/definer tối thiểu, authorization theo actor/tenant/target, transaction và audit. Dữ liệu trong database, queue hoặc báo cáo cũng cần được bind khi xuất hiện tại sink mới. Các lớp này kết hợp để chống SQL injection trực tiếp và second-order, đồng thời giới hạn tác động khi một biện pháp thất bại.
