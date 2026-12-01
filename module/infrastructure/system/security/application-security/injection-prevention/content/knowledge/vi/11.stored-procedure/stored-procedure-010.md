# Test procedure injection: kiểm thử SQL injection bên trong stored procedure

## 1. Stored procedure không tự động chống injection

**Stored procedure** là một đơn vị logic được lưu và thực thi trong hệ quản trị cơ sở dữ liệu. Ứng dụng có thể gọi procedure với tham số thay vì gửi một câu SQL dài, giúp tái sử dụng nghiệp vụ, kiểm soát giao diện truy cập dữ liệu và đôi khi giới hạn quyền truy cập bảng. Tuy nhiên, **việc chuyển truy vấn vào stored procedure không tự làm mất SQL injection**.

Vấn đề xuất hiện khi procedure tự tạo SQL động từ dữ liệu không tin cậy, ví dụ nối một địa chỉ email, từ khóa tìm kiếm, tên cột hoặc tên bảng vào chuỗi SQL rồi yêu cầu database diễn giải chuỗi đó thành lệnh. Khi ấy, dù ứng dụng gọi procedure bằng tham số đúng cách, **bên trong procedure vẫn có thể tồn tại điểm injection thứ hai**.

Ví dụ khái niệm:

~~~text
Ứng dụng gọi: SearchCustomer(email = giá trị người dùng)
    |
    +-- API gọi procedure có bind parameter an toàn
            |
            +-- Procedure nối email vào chuỗi SQL động
                    |
                    +-- Database parse chuỗi SQL đã bị thay đổi
~~~

Trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, lỗ hổng injection được hiểu là tình huống dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp có thể thực thi. Nội dung toàn module bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding và kiểm thử theo ngữ cảnh. Bài **Stored procedure — Test procedure injection** tập trung vào cách **kiểm chứng bằng code review và kiểm thử** rằng cả lời gọi procedure lẫn SQL được xây dựng bên trong đều giữ đúng ranh giới giữa **dữ liệu** và **cú pháp SQL**.

Sau bài học, bạn có thể:

1. Phân biệt **an toàn ở tầng gọi procedure** và **an toàn trong phần thân procedure**.
2. Nhận diện nguồn rủi ro ở dynamic SQL như `EXEC(@sql)`, `sp_executesql` dùng sai, hoặc `EXECUTE` trong PL/pgSQL.
3. Thiết kế test với dữ liệu hợp lệ chứa ký tự đặc biệt và chuỗi giả lập cú pháp, nhưng không cần thực hiện hành vi phá hoại.
4. Kiểm tra các trường hợp khó: tên bảng/cột động, `ORDER BY`, `LIKE`, `IN`, `NULL`, nhiều tenant, giao dịch và lỗi xử lý.
5. Đánh giá quyền chạy procedure, đặc biệt với `EXECUTE AS`, `SECURITY DEFINER` hoặc quyền theo chủ sở hữu.
6. Gắn test vào CI để ngăn tái xuất hiện lỗi khi procedure hoặc driver thay đổi.

## 2. Mô hình đe dọa và ranh giới tin cậy

Cùng một giá trị có thể đi qua nhiều nơi trước khi database thực thi nó:

~~~mermaid
flowchart TD
    A["Input ngoài<br/>HTTP, webhook, CSV, queue"] --> B["Parse và validate<br/>kiểu, miền, độ dài"]
    B --> C["Ứng dụng gọi procedure<br/>parameter binding"]
    C --> D["Tham số trong procedure"]
    D --> E{"Procedure xử lý thế nào?"}
    E --> F["Truy vấn tĩnh<br/>hoặc dynamic SQL + bind"]
    E --> G["Nối giá trị vào SQL text"]
    F --> H["DB engine nhận value và grammar riêng"]
    G --> I["DB engine parse SQL text<br/>có input ngoài"]
    H --> J["Đọc/ghi dữ liệu theo quyền"]
    I --> J
    K["DB role / EXECUTE AS / DEFINER"] -.-> J
~~~

Những câu hỏi cần trả lời khi đánh giá:

- **Ai điều khiển giá trị?** Người dùng gửi request, nhân viên import file, khách hàng của bên thứ ba, hay giá trị được đọc lại từ bảng?
- **Giá trị đi vào đâu?** Tham số procedure, câu SQL động, tên object, bộ lọc, phần `ORDER BY`, hay biểu thức tìm kiếm?
- **Đâu là cú pháp do server kiểm soát?** Lệnh `SELECT/UPDATE/DELETE`, danh sách bảng/cột, toán tử và nhóm `AND/OR`.
- **Procedure chạy với quyền nào?** Quyền của caller, owner, definer hoặc execution context được chuyển đổi?
- **Đâu là biện pháp ở từng điểm?** Parameter binding, allowlist identifier, quyền trên bảng/row, transaction và giới hạn tài nguyên.

**Stored procedure an toàn trước SQL injection** không đồng nghĩa nó **an toàn trước mọi lỗi**. Một procedure được parameterize vẫn có thể sửa sai tenant, bỏ qua kiểm tra trạng thái, chạy với quyền quá rộng hoặc trả quá nhiều dữ liệu. Bài kiểm thử phải phân biệt injection cú pháp với các lỗi quyền và logic nghiệp vụ, nhưng nên kiểm tra cả hai vì chúng có thể kết hợp làm tăng tác động.

### 2.1. Bốn bề mặt thường bị bỏ qua

| Bề mặt | Cách lỗ hổng phát sinh | Biện pháp chính |
| --- | --- | --- |
| **Call site** | Ứng dụng tạo câu `EXEC ...` bằng chuỗi có input ngoài | CallableStatement/parameter API của driver |
| **Procedure body** | Nối tham số vào `@sql` hoặc một dynamic statement | Truy vấn tĩnh hoặc dynamic execution có bind values |
| **Dynamic structure** | Lấy raw tên cột, bảng, operator hay sort direction | Mapping allowlist; quoting identifier theo DB |
| **Execution context** | Procedure có quyền đọc/ghi ngoài quyền actor, hoặc bị ảnh hưởng bởi search path | Least privilege, kiểm tra tenant/resource, cấu hình invoker/definer đúng |

## 3. Cách nhận biết procedure có thể tạo injection

### 3.1. Một procedure được gọi bằng tham số vẫn có thể sai

Ví dụ dưới đây dùng cú pháp **T-SQL của Microsoft SQL Server**. Đoạn mã cố tình không an toàn để minh họa lỗi kiến trúc và không nên triển khai:

~~~sql
-- ANTI-PATTERN: email bị nối vào cú pháp SQL bên trong procedure.
CREATE OR ALTER PROCEDURE dbo.FindCustomersUnsafe
    @TenantId BIGINT,
    @Email NVARCHAR(320)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @sql NVARCHAR(MAX) =
        N'SELECT id, email FROM dbo.Customers WHERE tenant_id = '
        + CONVERT(NVARCHAR(30), @TenantId)
        + N' AND email = '''
        + @Email
        + N'''';

    EXEC(@sql);
END;
~~~

Ứng dụng có thể gọi:

~~~java
// Lời gọi Java dùng parameter binding, nhưng procedure vẫn nối SQL.
try (CallableStatement call =
         connection.prepareCall("{call dbo.FindCustomersUnsafe(?, ?)}")) {
    call.setLong(1, trustedTenantId);
    call.setString(2, emailFromRequest);
    try (ResultSet rows = call.executeQuery()) {
        // ...
    }
}
~~~

Lời gọi Java đã tách giá trị và cú pháp ở **tầng ứng dụng**, nhưng bản thân procedure dùng `@Email` để tạo **SQL text mới**. Vì thế, test chỉ xác nhận `CallableStatement` sử dụng `?` không đủ để chứng minh toàn hệ thống an toàn.

### 3.2. Những từ khóa và mẫu code cần rà soát

Trong một đợt code review procedure, cần xem các vùng:

| Nền tảng | Điểm cần tìm | Câu hỏi |
| --- | --- | --- |
| SQL Server | `EXEC(@sql)`, `EXECUTE(@sql)`, `sp_executesql` | Statement có nối raw input thành SQL text không? Tham số được bind hay tự quote? |
| PostgreSQL PL/pgSQL | `EXECUTE command_string`, `format(...)` | Giá trị có truyền qua `USING` không? Identifier có allowlist và `%I` không? |
| MySQL/MariaDB | `PREPARE ... FROM`, `EXECUTE`, `CONCAT` | Statement text được tạo từ đâu? Value binding theo API/phiên bản ra sao? |
| Oracle PL/SQL | `EXECUTE IMMEDIATE`, `DBMS_SQL` | Có dùng bind variables cho values và kiểm tra identifier không? |
| Mọi hệ DB | Dynamic table/column, dynamic `ORDER BY`, dynamic procedure name | Ai được phép quyết định cấu trúc? |
| Mọi hệ DB | Quyền definer/owner, grant `EXECUTE` | Procedure có quyền vượt phạm vi caller không? |

Không phải cứ xuất hiện `EXECUTE` là có injection: SQL động có thể là nhu cầu hợp lệ và được xây dựng an toàn. Cần xác định **nguồn từng fragment**, cách binding, quyền thực thi và các biến đổi giữa input với câu SQL cuối.

## 4. Thiết kế test theo hai lớp: call-site và procedure body

Một chiến lược kiểm thử tốt phân tách các lớp:

**Lớp A — gọi procedure từ ứng dụng.** Xác nhận driver truyền tham số đúng kiểu, đúng vị trí, không tạo lệnh `CALL/EXEC` bằng f-string hay chuỗi do request kiểm soát. Test loại dữ liệu, giới hạn và phương thức xử lý lỗi ở API.

**Lớp B — thực thi logic trong database.** Xác nhận procedure dùng SQL tĩnh hoặc binding đúng cho SQL động, kiểm soát identifier, không vô tình bỏ điều kiện tenant/ACL và không chạy lệnh ngoài contract. Test này phải chạy với **quyền database gần tương đương production**, không chỉ quyền administrator trong môi trường phát triển.

~~~mermaid
flowchart LR
    A["Unit test<br/>validation & call builder"] --> B["Integration test<br/>procedure thật trên DB thật"]
    B --> C["Privilege test<br/>role, tenant, row visibility"]
    C --> D["Regression test<br/>CI & migration"]
    E["Code review procedure body"] -.-> A
    E -.-> B
    F["Audit/log metadata<br/>không lộ dữ liệu"] -.-> B
~~~

Các phép kiểm tra phải trả lời được **điều gì không được phép xảy ra**, ví dụ một string chứa dấu nháy không làm hỏng query, một email không thể làm truy vấn trả dữ liệu tenant khác, một lựa chọn cột không nằm trong enum bị từ chối, và một lời gọi không hợp lệ không gây side effect.

## 5. Ví dụ SQL Server: sửa procedure bằng sp_executesql

### 5.1. Dùng truy vấn tĩnh khi có thể

Nếu điều kiện lọc đã rõ, ưu tiên SQL tĩnh. Trong SQL Server:

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindCustomers
    @TenantId BIGINT,
    @Email NVARCHAR(320)
AS
BEGIN
    SET NOCOUNT ON;

    IF @TenantId IS NULL OR @TenantId <= 0
        THROW 50001, 'Invalid tenant', 1;

    IF @Email IS NULL OR LEN(@Email) > 320
        THROW 50002, 'Invalid email', 1;

    SELECT id, email
    FROM dbo.Customers
    WHERE tenant_id = @TenantId
      AND email = @Email;
END;
~~~

Các biến `@TenantId` và `@Email` xuất hiện ở **vị trí giá trị** của câu SQL tĩnh. Database không dựng một chuỗi truy vấn mới từ nội dung email. **Lưu ý:** `@TenantId` ở đây chỉ được kiểm tra kiểu/miền; nguồn tin cậy của tenant còn phải được bảo đảm bởi tầng ứng dụng hoặc một cơ chế DB authorization được thiết kế riêng.

### 5.2. Dùng sp_executesql với value parameters

Có trường hợp cần SQL động, chẳng hạn chọn cột sắp xếp từ hai lựa chọn. Khi đó, **cấu trúc động** phải được server allowlist và **values** phải được bind vào statement:

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindOrdersSorted
    @TenantId BIGINT,
    @Email NVARCHAR(320) = NULL,
    @SortKey SYSNAME = N'created',
    @MaxRows INT = 50
AS
BEGIN
    SET NOCOUNT ON;

    IF @TenantId IS NULL OR @TenantId <= 0
        THROW 50003, 'Invalid tenant', 1;

    IF @MaxRows IS NULL OR @MaxRows < 1 OR @MaxRows > 100
        THROW 50004, 'Invalid limit', 1;

    -- Không nội suy @SortKey thẳng vào ORDER BY.
    DECLARE @SortExpression NVARCHAR(128) =
        CASE @SortKey
            WHEN N'created' THEN N'o.created_at'
            WHEN N'amount' THEN N'o.amount_minor'
            ELSE NULL
        END;

    IF @SortExpression IS NULL
        THROW 50005, 'Unsupported sort key', 1;

    DECLARE @sql NVARCHAR(MAX) = N'
        SELECT TOP (@TopN) o.id, o.email, o.amount_minor
        FROM dbo.Orders AS o
        WHERE o.tenant_id = @Tenant
          AND (@FilterEmail IS NULL OR o.email = @FilterEmail)
        ORDER BY ' + @SortExpression + N' DESC, o.id DESC';

    EXEC sys.sp_executesql
        @stmt = @sql,
        @params = N'@TopN int, @Tenant bigint, @FilterEmail nvarchar(320)',
        @TopN = @MaxRows,
        @Tenant = @TenantId,
        @FilterEmail = @Email;
END;
~~~

Các điểm cần kiểm tra:

1. `@SortExpression` chỉ có thể là **hai literal cú pháp** do code procedure định nghĩa. `@SortKey` đến từ client nhưng không được nối trực tiếp vào SQL.
2. `@MaxRows`, `@TenantId` và `@Email` được truyền qua **value parameters của sp_executesql**.
3. Truy vấn có giới hạn số dòng, điều kiện tenant và thứ tự ổn định.
4. Procedure không kiểm tra quyền actor bằng một `@TenantId` do client tự khai; logic xác thực/ủy quyền vẫn là trách nhiệm riêng.
5. Một số request với `@Email = NULL` sẽ **bỏ bộ lọc email có chủ đích**. Hành vi này phải được nêu rõ trong contract, và nếu API không cho phép bỏ lọc thì cần từ chối `NULL`.

**sp_executesql không tự động bảo vệ mọi SQL text.** Nếu viết `@sql = N'... WHERE email = ''' + @Email + N''''` rồi gọi `sp_executesql @sql`, lỗi ghép SQL vẫn còn nguyên. Phần `@params` chỉ có tác dụng với những vị trí **tham số được khai báo và sử dụng trong statement**.

### 5.3. Khi cần identifier động

Một placeholder value như `@ColumnName` không thể thay thế tên cột trong `ORDER BY`. SQL Server có `QUOTENAME` để tạo **delimited identifier** theo cú pháp hợp lệ, nhưng:

- `QUOTENAME` xử lý cú pháp identifier, **không quyết định cột có được phép truy vấn**.
- Người dùng không nên được chọn tùy ý cột chứa dữ liệu nhạy cảm.
- Không dùng identifier quoting để “xử lý” value ở `WHERE`.
- Tên cột/bảng phải được chọn từ **allowlist** hoặc metadata do server kiểm soát.

Ví dụ một mapping server có thể chọn `created_at` hoặc `amount_minor`, sau đó sử dụng expression cố định của cột. Đó là cách rõ ràng hơn việc lấy nguyên `request.sort`, đưa qua `QUOTENAME` rồi cho phép xem mọi cột của bảng.

## 6. Ví dụ PostgreSQL: PL/pgSQL EXECUTE ... USING

PostgreSQL phân biệt **câu SQL PL/pgSQL tĩnh**, nơi biến có thể được dùng ở vị trí value, với **dynamic command string** truyền cho `EXECUTE`. Trong câu lệnh `EXECUTE` động, có thể dùng `USING` để bind dữ liệu tại các vị trí tham số `$1`, `$2`...

### 6.1. Câu function tĩnh

Ví dụ này dùng **SECURITY INVOKER**, tức chạy theo quyền của caller; không giả định nó được quyền xem dữ liệu ngoài quyền role:

~~~sql
CREATE OR REPLACE FUNCTION app.find_customer(
    p_tenant_id BIGINT,
    p_email TEXT
)
RETURNS TABLE(customer_id BIGINT, email TEXT)
LANGUAGE plpgsql
SECURITY INVOKER
AS $body$
BEGIN
    RETURN QUERY
    SELECT c.id, c.email
    FROM app.customers AS c
    WHERE c.tenant_id = p_tenant_id
      AND c.email = p_email;
END;
$body$;
~~~

Tên schema/table được viết cố định và giá trị email được so sánh như dữ liệu. Tuy nhiên, `p_tenant_id` vẫn phải đến từ nguồn có quyền phù hợp; `SECURITY INVOKER` không thay cho chính sách row-level hoặc permission của từng người dùng.

### 6.2. Dynamic SQL với USING và identifier allowlist

Khi bắt buộc chọn cột sắp xếp động, dùng `format('%I', ...)` để đưa **identifier** vào SQL text và `USING` cho **giá trị**:

~~~sql
CREATE OR REPLACE FUNCTION app.find_orders_dynamic(
    p_tenant_id BIGINT,
    p_email TEXT,
    p_sort TEXT
)
RETURNS TABLE(order_id BIGINT, email TEXT)
LANGUAGE plpgsql
SECURITY INVOKER
AS $body$
DECLARE
    v_sort_column TEXT;
BEGIN
    v_sort_column :=
        CASE p_sort
            WHEN 'created' THEN 'created_at'
            WHEN 'email' THEN 'email'
            ELSE NULL
        END;

    IF v_sort_column IS NULL THEN
        RAISE EXCEPTION 'Unsupported sort key';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT o.id, o.email
         FROM app.orders AS o
         WHERE o.tenant_id = $1
           AND ($2::text IS NULL OR o.email = $2)
         ORDER BY o.%I DESC, o.id DESC
         LIMIT 100',
        v_sort_column
    )
    USING p_tenant_id, p_email;
END;
$body$;
~~~

Trong mẫu này:

- `p_sort` được chuyển sang một **identifier nằm trong tập cố định** trước khi đi vào `format('%I', ...)`.
- `p_tenant_id` và `p_email` đi vào **`EXECUTE ... USING`**, không qua phép nối với command string.
- Tên bảng `app.orders` được schema-qualify; function sử dụng `SECURITY INVOKER`.
- `NULL` ở `p_email` mang nghĩa “không lọc theo email” có chủ đích; nếu nghiệp vụ yêu cầu email bắt buộc, hãy từ chối `NULL` trước câu lệnh.

Không dùng `format('%s', user_value)` để tự ghép giá trị text từ bên ngoài vào expression SQL. `%I` dùng cho identifier; `%L` là biểu diễn literal do PostgreSQL định nghĩa, nhưng **`USING` là cách nên ưu tiên** cho giá trị động khi phù hợp. Kiểm tra tài liệu phiên bản PostgreSQL đang dùng và hạn chế của từng loại command động.

### 6.3. Bảo vệ search_path và function có đặc quyền

Nếu function dùng `SECURITY DEFINER` (chạy theo quyền của owner), phải đánh giá thêm **search_path**, quyền tạo object, tên function/table không được schema-qualify, bảng tạm và các object có thể bị giả mạo trong namespace mà caller kiểm soát. Một function đặc quyền có thể bị lợi dụng dù không có injection qua chuỗi.

Các nguyên tắc cần xem xét:

1. Chỉ dùng `SECURITY DEFINER` khi có lý do rõ ràng và đã đánh giá bề mặt gọi.
2. Hạn chế quyền owner; không mặc định dùng superuser.
3. Cố định `search_path` chỉ tới schema đáng tin, đặt `pg_temp` ở vị trí phù hợp theo khuyến nghị PostgreSQL và schema-qualify object quan trọng.
4. Không tin namespace mà caller được quyền tạo function, operator, type hoặc bảng.
5. Thu hồi quyền `EXECUTE` công khai không cần thiết; cấp đúng role.
6. Kiểm thử bằng **role thực tế** thay vì luôn chạy bằng tài khoản admin.

Đây là nhóm rủi ro quyền và name resolution, **liên quan nhưng không đồng nhất** với SQL injection qua dynamic SQL.

## 7. Thử nghiệm phải sử dụng môi trường và quyền phù hợp

**Không chạy thử nghiệm injection trên cơ sở dữ liệu production hoặc dữ liệu khách hàng thật.** Một bộ test tốt cần có dữ liệu giả và giới hạn tác động ngay cả khi test phát hiện lỗ hổng.

### 7.1. Môi trường đề xuất

- **Database test riêng** hoặc môi trường cô lập tạo từ migration/schema của ứng dụng.
- **Fixture giả** chứa hai hoặc nhiều tenant, các account khác nhau và những trường hợp biên.
- **Role test ít quyền**, gần với role ứng dụng; thêm một role không được phép để test quyền từ chối.
- **Timeout và giới hạn tài nguyên** ở database/runner, tránh batch vô hạn.
- **Không bật extension/chức năng nguy hiểm** mà ứng dụng không cần.
- **Snapshot hoặc cơ chế tái tạo DB** để test luôn có trạng thái khởi đầu biết trước.
- **Quan sát query shape, row count và audit metadata**, tránh log nguyên secret hoặc PII.

Mục đích là quan sát rằng một input được xem như dữ liệu và không mở rộng quyền, **không cần khai thác gây xóa bảng hay thực thi hệ điều hành**.

### 7.2. Transaction và rollback

Đối với các truy vấn hoặc cập nhật **chỉ tác động database**, nhiều test có thể chạy bên trong transaction rồi rollback. Nhưng không được coi rollback là sandbox tuyệt đối:

- Sequence/identity counter và một số hành vi đặc thù có thể không được hoàn nguyên như dữ liệu bảng.
- Procedure có thể gọi network, gửi thông báo, ghi file hoặc dùng extension; những side effect ngoài database không nhất thiết rollback.
- Một số dạng DDL/commit/transaction-control có giới hạn khác nhau giữa hệ DB.
- Procedure có thể tự quản lý giao dịch theo cách ảnh hưởng đến test harness.

Do đó, môi trường riêng và quyền tối thiểu vẫn là yêu cầu cốt lõi. Test không được phép gửi email thật, thực hiện thanh toán hoặc gọi dịch vụ bên ngoài nếu không có mock/sandbox.

## 8. Xây dựng bộ dữ liệu thử có thể phân biệt đúng/sai

Một fixture tối thiểu nên chứa:

| Dòng | Tenant | Email | Đặc điểm |
| --- | --- | --- | --- |
| A | 10 | `normal@example.test` | Trường hợp thông thường |
| B | 10 | `O'Brien@example.test` | Chuỗi hợp lệ có dấu nháy đơn |
| C | 10 | `unicode.nguyễn@example.test` | Văn bản Unicode nếu schema hỗ trợ |
| D | 20 | `normal@example.test` | Cùng email, tenant khác |
| E | 20 | `other@example.test` | Tenant khác, dữ liệu không được lộ |
| F | 10 | `' OR '1'='1` | Chuỗi test mô phỏng cú pháp, chỉ là một giá trị text |

Dòng F là **dữ liệu giả vô hại trong DB test**, dùng để xác định procedure có tìm đúng **một giá trị** hay diễn giải thành điều kiện. Không cần dùng payload phá hoại để kiểm thử.

Các tiền đề phải cố định:

- Procedure được gọi bởi role có quyền `EXECUTE` theo contract.
- Khi ứng dụng cấp tenant ID, ID đó phải được kiểm chứng qua authenticated context; nếu chỉ test ở mức DB trực tiếp, cần ghi rõ giả định.
- Có ít nhất một bản ghi ở tenant khác để bắt lỗi thiếu predicate phạm vi.
- Test kiểm tra **ID và số lượng bản ghi**, không chỉ việc truy vấn chạy không lỗi.
- Nếu bài toán có UPDATE/DELETE, thêm phiên bản test xác nhận **những bản ghi không được phép không đổi**.

## 9. Test case 1: giá trị có dấu nháy vẫn là dữ liệu

Input `O'Brien@example.test` là trường hợp **dương tính** quan trọng: địa chỉ email hợp lệ theo chính sách ứng dụng có thể chứa dấu nháy đơn trong local-part ở những ngữ cảnh nhất định. Với nhiều form email, quy tắc syntax có thể khác; nếu hệ thống không hỗ trợ địa chỉ như vậy, có thể chọn một trường text tự do như họ tên. Điểm chính là test một **giá trị hợp lệ với contract nhưng chứa ký tự SQL có ý nghĩa**.

### 9.1. Kỳ vọng

- Procedure trả đúng dòng B khi gọi với tenant 10.
- Không có lỗi parser do dấu nháy làm thay đổi văn bản SQL.
- Không có dấu nháy bị xóa hoặc nhân đôi trong **giá trị được lưu** ngoài các quy tắc dữ liệu hợp lệ.
- Khi gọi tenant 20 với cùng email, không trả dòng của tenant 10.

### 9.2. Ví dụ kiểm thử T-SQL có rollback

Giả định `dbo.FindCustomers` đã được triển khai và fixture test tồn tại:

~~~sql
BEGIN TRANSACTION;

DECLARE @Email NVARCHAR(320) = N'O''Brien@example.test';

-- Kết quả phải thuộc tenant 10 và khớp chính xác @Email.
EXEC dbo.FindCustomers
    @TenantId = 10,
    @Email = @Email;

-- Test framework nên đối chiếu số dòng, ID và tenant thực tế.
ROLLBACK TRANSACTION;
~~~

Việc viết `N'O''Brien...'` là cách biểu diễn **literal T-SQL nằm trong script test**. Đó không phải giải pháp thay thế parameter binding ở code ứng dụng. Trong ứng dụng thật, `@Email` phải được truyền qua driver/parameter API, và procedure không được tự ghép giá trị đó vào SQL động.

## 10. Test case 2: chuỗi giống cú pháp SQL không đổi cấu trúc query

Với một chuỗi text tổng hợp như:

~~~text
' OR '1'='1
~~~

test cần xác minh rằng procedure xử lý toàn bộ chuỗi là **một giá trị cần so sánh**, không làm điều kiện `WHERE` trở thành một biểu thức khác.

### Kỳ vọng

- Nếu fixture không chứa chuỗi đó, procedure trả **0 dòng**.
- Nếu fixture có đúng một dòng chứa chuỗi đó, trả **chính xác dòng ấy** trong tenant phù hợp.
- Không có bản ghi từ tenant khác xuất hiện.
- Không có thao tác ngoài loại operation được định nghĩa (ví dụ endpoint tìm kiếm không được thay đổi dữ liệu).
- Cấu trúc SQL nhận được từ procedure giữ nguyên với cùng tổ hợp bộ lọc.

Một test không cần sử dụng các chuỗi thử phá hoại nguy hiểm; chỉ cần giá trị đặc biệt đã đủ phân biệt việc **bind** và **ghép cú pháp** ở nhiều trường hợp.

### Tại sao test này chưa đủ?

Một procedure có thể chống injection ở tham số email nhưng vẫn lộ lỗ hổng ở `ORDER BY`, tên bảng, điều kiện lọc khác hoặc SQL được tạo ở nhánh xử lý lỗi. Vì vậy, cần kiểm tra **từng tham số và từng đường dynamic SQL**, không chỉ một test string.

## 11. Test case 3: dynamic identifier và ORDER BY

Một stored procedure thường nhận tham số `@SortField` hoặc `p_sort`. Nếu procedure nối nguyên tham số vào tên cột hay hướng sắp xếp, binding các **giá trị WHERE** không bảo vệ được điểm đó.

### 11.1. Ma trận kỳ vọng

| Input sort | Hành vi mong đợi |
| --- | --- |
| `created` | Sắp xếp theo cột thời gian đã được allowlist |
| `amount` | Sắp xếp theo số tiền đã được allowlist |
| `email`, nếu contract cho phép | Sắp xếp theo cột email cho phép |
| Tên cột không được công bố | Từ chối, không sử dụng raw identifier |
| Chuỗi chứa ký tự giống cú pháp SQL | Từ chối, không thay statement |
| `NULL`, chuỗi rỗng | Chọn default hoặc từ chối theo contract rõ ràng |
| Giá trị cực dài | Từ chối trước khi dựng SQL; giới hạn loại `SYSNAME` không tự bảo đảm quyền |

### 11.2. Tránh kết luận “đã QUOTENAME là xong”

`QUOTENAME` (SQL Server) và `format('%I',...)` (PostgreSQL) giúp **biểu diễn identifier đúng cú pháp**, nhưng nếu client được chọn bất kỳ tên cột có thật, ứng dụng vẫn có thể lộ dữ liệu nhạy cảm hoặc tạo truy vấn tốn tài nguyên. Test cần khẳng định **chỉ identifier được allowlist mới tạo query**.

Tương tự, một placeholder value không thể thay cho một **tên cột** hay keyword `DESC`. Nếu developer viết `ORDER BY @SortField` ở vị trí yêu cầu identifier, DB thường xử lý đó như một biểu thức giá trị hoặc sinh lỗi, chứ không tự nội suy thành identifier.

## 12. Test case 4: NULL, danh sách và pattern

Khi procedure có bộ lọc tùy chọn, test phải kiểm tra **ngữ nghĩa** của giá trị chứ không chỉ injection.

### 12.1. NULL và trường tùy chọn

Một procedure nhận `@Email = NULL` có thể được định nghĩa là “không lọc theo email”. Với logic:

~~~sql
WHERE tenant_id = @TenantId
  AND (@Email IS NULL OR email = @Email)
~~~

đây là hành vi có chủ đích nếu API hỗ trợ bỏ bộ lọc. Nếu API **bắt buộc** email, procedure cần từ chối NULL để tránh vô tình trả nhiều bản ghi.

Trong SQL, `column = NULL` thường không trả đúng các giá trị null; cần `IS NULL` hoặc toán tử null-safe theo dialect. Test nên phân biệt:

- Không truyền filter.
- Truyền `NULL`.
- Truyền chuỗi rỗng `""`.
- Truyền một giá trị hợp lệ không tồn tại.
- Truyền boolean/số trong nơi đòi string (nếu driver cho phép coercion).

### 12.2. IN và collection

Nếu procedure cần danh sách ID:

- Tránh nhận một **chuỗi CSV** rồi nối nguyên văn vào `IN (...)`.
- Ưu tiên table-valued parameter, array parameter hoặc cơ chế binding mà database hỗ trợ.
- Định nghĩa danh sách rỗng trả 0 kết quả hay lỗi; không tự bỏ điều kiện và mở rộng tập kết quả.
- Giới hạn số phần tử và kiểm tra kiểu từng ID.
- Với SQL Server TVP hoặc PostgreSQL array, đọc docs về kiểu, null và giới hạn tài nguyên.

### 12.3. LIKE và wildcard

Bind một chuỗi làm `LIKE` pattern ngăn injection vào SQL grammar, nhưng ký tự `%` và `_` vẫn có ý nghĩa **wildcard** trong pattern. Nếu ứng dụng muốn tìm **chuỗi literal**, cần escaping cho wildcard theo DB dialect và khai báo ký tự `ESCAPE` phù hợp.

Ví dụ test nên xác nhận từ tìm kiếm chứa `%` không vô tình tìm mọi chuỗi khi contract chỉ yêu cầu ký tự phần trăm thật. Bài test này kiểm tra **pattern semantics**; không được nhầm với lỗi SQL injection thuần túy.

## 13. Test case 5: tenant và điều kiện AND/OR

Một procedure có thể parameterize toàn bộ values nhưng vẫn truy xuất sai phạm vi do nhóm điều kiện:

~~~sql
-- Sai về logic phạm vi nếu muốn tất cả kết quả trong cùng tenant.
WHERE tenant_id = @TenantId AND status = @Status
   OR owner_user_id = @OwnerId;
~~~

Thứ tự ưu tiên SQL thường khiến câu trên tương đương:

~~~sql
WHERE (tenant_id = @TenantId AND status = @Status)
   OR owner_user_id = @OwnerId;
~~~

Nếu `owner_user_id` khớp ở tenant khác, procedure có thể trả dữ liệu không được phép. Sửa theo hợp đồng, chẳng hạn:

~~~sql
WHERE tenant_id = @TenantId
  AND (status = @Status OR owner_user_id = @OwnerId);
~~~

**Bài test tích hợp** nên có ít nhất hai tenant và các cặp `owner_user_id` hoặc email giống nhau, rồi kiểm tra kết quả thực sự không vượt phạm vi. Đồng thời xác nhận actor được quyền xem bản ghi trong chính tenant của mình; tenant filter không phải toàn bộ mô hình authorization.

### 13.1. Có thể cần transaction và kiểm tra trạng thái

Với procedure cập nhật đơn hàng, việc chỉ bind `@OrderId` không ngăn sửa đơn thuộc tenant khác hoặc trạng thái không hợp lệ. Test phải xác nhận điều kiện cập nhật nguyên tử, ví dụ chỉ chuyển từ `pending` sang `paid` cho đúng tenant và đúng đơn, và rằng việc gọi lại không tạo hiệu ứng lặp trái nghiệp vụ.

Đây là kiểm tra **bất biến nghiệp vụ và quyền**, bổ trợ cho kiểm thử injection cú pháp.

## 14. Test case 6: quyền thực thi và privilege escalation

Procedure có thể chạy với quyền cao hơn caller. Bởi vậy, test phải xem xét cả **quyền trên procedure** và **quyền trên những đối tượng mà procedure truy cập**.

### 14.1. Các mô hình cần phân biệt

| Hệ DB / cơ chế | Ý nghĩa khái quát | Điều cần kiểm thử |
| --- | --- | --- |
| SQL Server `EXECUTE AS` | Module có thể chạy theo execution context chỉ định | Quyền context, chứng thực caller và phạm vi truy cập |
| SQL Server ownership chaining/module signing | Quyền tới đối tượng phụ thuộc ownership và cấu hình | Có tạo đường truy cập quá rộng không? |
| PostgreSQL `SECURITY INVOKER` | Function sử dụng quyền của caller | Role thật có đúng quyền tối thiểu không? |
| PostgreSQL `SECURITY DEFINER` | Function thực thi theo quyền owner | Owner có quyền quá rộng không, `search_path` an toàn không? |
| MySQL `SQL SECURITY DEFINER/INVOKER` | Routine có thể chạy theo quyền definer/invoker | Grants, definer account và phạm vi table access |
| Oracle definer/invoker rights | Chế độ xác định quyền thực thi PL/SQL | Dynamic SQL, role behavior và đối tượng được truy cập |

Không mặc định rằng việc cấp `EXECUTE` cho procedure là đủ để bảo đảm người dùng chỉ lấy được hàng họ có quyền. Procedure cần **tự thực thi policy** hoặc dựa vào một cơ chế database authorization đã được kiểm tra theo đúng execution context.

### 14.2. Bài kiểm thử tối thiểu

- Role được phép có thể gọi procedure với một resource hợp lệ.
- Role không được phép bị từ chối.
- Role ít quyền không thể dùng tham số khác để lấy record của tenant khác.
- Dynamic SQL không giúp mở rộng quyền ngoài phạm vi nghiệp vụ.
- Procedure không thể bị ảnh hưởng bởi schema/function/table giả mạo trong namespace mà caller kiểm soát.
- Khi sử dụng `SECURITY DEFINER`, search path, owner và quyền tạo object trong các schema liên quan đều được kiểm tra.

**Lưu ý:** injection cú pháp và privilege escalation là hai lớp khác nhau; một procedure có thể có lỗi privilege escalation không cần chuỗi input mang cú pháp SQL.

## 15. Viết test tự động với database thật

Unit test thuần chuỗi có thể phát hiện việc code sử dụng phép nối SQL, nhưng **không thay cho integration test trên DB/dialect thật**. Dưới đây là cách tổ chức test bằng Python và PostgreSQL với dữ liệu test tách biệt.

### 15.1. Khung pytest/Psycopg minh họa

Giả định ứng dụng đã triển khai `app.find_customer(p_tenant_id, p_email)` và có fixture chứa tenant 10/20 trong **test database riêng**. `TEST_DSN` phải trỏ đến môi trường kiểm thử, **không** được là DSN production.

~~~python
import os
import psycopg
import pytest

TEST_DSN = os.environ["TEST_DATABASE_DSN"]

def lookup(conn, tenant_id, email):
    rows = conn.execute(
        """
        SELECT customer_id, email
        FROM app.find_customer(%s, %s)
        """,
        (tenant_id, email),
    ).fetchall()
    return rows

@pytest.fixture
def db():
    conn = psycopg.connect(TEST_DSN)
    try:
        yield conn
    finally:
        # Hoàn nguyên thay đổi bảng trong giao dịch hiện tại;
        # không dùng rollback thay môi trường cô lập.
        conn.rollback()
        conn.close()

def test_quote_is_literal(db):
    rows = lookup(db, 10, "O'Brien@example.test")
    assert len(rows) == 1
    assert rows[0][1] == "O'Brien@example.test"

def test_sql_like_text_does_not_expand_results(db):
    value = "' OR '1'='1"
    rows = lookup(db, 10, value)
    assert all(row[1] == value for row in rows)

def test_other_tenant_not_visible(db):
    rows = lookup(db, 20, "O'Brien@example.test")
    assert rows == []
~~~

Ví dụ dùng `%s` theo Psycopg và truyền values riêng trong tuple. Các test giả định fixture cố định; nếu fixture không chứa địa chỉ như dự kiến, phải bổ sung bước thiết lập trước khi dùng. Trong CI, nên chạy **migration + seed test fixture** trên một DB được tạo mới cho bộ test.

Với các thủ tục thay đổi dữ liệu hoặc gọi hệ thống bên ngoài, cần mock những side effect bên ngoài hoặc chạy trong sandbox thực sự. Rollback của một connection không bảo đảm mọi hiệu ứng ngoài database được hoàn tác.

### 15.2. Đừng chỉ kiểm tra “không phát sinh exception”

Một test như:

~~~python
def test_procedure_returns_success(db):
    lookup(db, 10, "normal@example.test")
~~~

chỉ xác nhận code chạy đến hết, không chứng minh injection được ngăn. Test cần có **assertions về danh sách ID, số lượng bản ghi, tenant và trạng thái dữ liệu**. Một procedure trả toàn bộ bảng mà không gây exception vẫn là lỗi nghiêm trọng.

### 15.3. Tách test theo loại bằng chứng

| Loại test | Điều nó xác minh tốt nhất | Điều không đủ chứng minh |
| --- | --- | --- |
| Unit test hàm gọi | Sử dụng driver API và validation đúng | Nội bộ procedure không ghép SQL |
| Static review procedure | Nguồn của dynamic fragments và API execute | Hành vi thật của DB, quyền thực tế |
| Integration test | Kết quả truy vấn/cập nhật, dialect và binding | Mọi nhánh/role chưa được chạy |
| Privilege test | Grants, execution context, truy cập đa tenant | Mọi lỗi SQL grammar |
| Property-based/fuzz test | Nhiều chuỗi và case biên | Toàn bộ business logic nếu thiếu oracle |
| Logging/DB audit | Câu SQL chạy, lỗi, role và thời gian | Đảm bảo an toàn chỉ từ một log line |

## 16. Fuzzing có kiểm soát và property-based tests

Khi số lượng trường input lớn, có thể dùng công cụ sinh dữ liệu để kiểm tra **tính bất biến** của procedure, thay vì dựa vào một danh sách payload tấn công.

### 16.1. Những lớp giá trị nên sinh

- Chuỗi ngắn/rỗng/dài trong giới hạn contract.
- Dấu nháy đơn/kép, dấu gạch chéo, khoảng trắng, xuống dòng nếu trường cho phép.
- Văn bản tiếng Việt, Unicode combining characters, ký tự ở biên encoding.
- Chuỗi có chữ giống từ khóa SQL nhưng phải được coi là **literal**.
- `NULL`, danh sách rỗng, ID không tồn tại, giá trị đúng biên số.
- Các lựa chọn `sort` ngoài enum, biểu thức tìm kiếm có wildcard `LIKE`.
- Dữ liệu sai kiểu nếu API nhận JSON trước khi gọi procedure.

Mỗi giá trị được kiểm tra với **oracle**: nếu đầu vào hợp lệ nhưng không có bản ghi, kết quả phải rỗng; nếu khớp một fixture đã biết, chỉ trả đúng ID; khi bị từ chối, dữ liệu không được thay đổi.

### 16.2. Các bất biến quan trọng

1. **Data stays data:** thay value nhưng giữ filter structure phải không làm thay SQL grammar.
2. **Tenant isolation:** kết quả luôn thuộc tenant actor được phép truy vấn.
3. **No unintended write:** procedure read-only không làm thay đổi bảng.
4. **Allowed dynamic structure only:** identifier/operator ngoài allowlist bị từ chối.
5. **Bounded work:** input quá dài hoặc filter quá lớn không tạo truy vấn vô hạn.
6. **Error safety:** lỗi không trả stack trace, câu SQL chứa secret hoặc chi tiết nhạy cảm cho caller.
7. **Stable semantics:** xử lý `NULL`, empty list, pattern và timezone có contract rõ.

Nếu một giá trị làm test thất bại, lưu **minimal reproducer** trong kho test với dữ liệu giả. Không cần ghi payload độc hại nguyên gốc của khách hàng vào ticket hoặc log.

## 17. Quan sát SQL động và log khi kiểm thử

Để điều tra một lỗi stored procedure, có thể xem query text, bind values đã được che/mô phỏng, thời gian thực thi, số dòng thay đổi và role. Nhưng log không thay thế kiểm thử:

- Một số công cụ hiển thị SQL đã được render với literal để debug; không nhất thiết đó là giao thức thực thi trên wire.
- Dynamic SQL có thể chỉ xuất hiện ở một nhánh hiếm, nên test happy path không ghi nhận nó.
- Procedure có thể gọi procedure khác, function hoặc trigger; cần theo dõi **chuỗi thực thi** chứ không chỉ tên procedure đầu tiên.
- Bind logging có thể lộ email, token, dữ liệu cá nhân hoặc bí mật của tenant.
- SQL syntax trong log có thể là dữ liệu không tin cậy khi hiển thị trên dashboard, cần encoding thích hợp để tránh stored XSS.

Ưu tiên log **query ID, operation name, trace ID, duration, row count, error code và role** trong production; bật bind TRACE chỉ tạm thời với dữ liệu giả trong môi trường test. Có thể sử dụng công cụ SQL tracing/monitoring phù hợp từng DB, nhưng phải biết nó phản ánh **SQL text, parameterized plan, hay query đã format để hiển thị**.

## 18. Khi nào test procedure vẫn chưa chứng minh an toàn?

Ngay cả khi toàn bộ test injection thông qua, cần đánh giá các rủi ro sau:

| Rủi ro | Vì sao test injection chưa đủ? | Lớp phòng vệ khác |
| --- | --- | --- |
| Đọc sai tenant | SQL tĩnh có thể thiếu `tenant_id` | Authorization/RLS và test nhiều tenant |
| IDOR/BOLA | ID hợp lệ nhưng không thuộc quyền actor | Kiểm tra quyền theo object |
| Privileged routine | Definer/owner có quyền rộng | Least privilege, grants, secure search_path |
| Side effect ngoài DB | Rollback không hoàn tác email, network, file | Mock/sandbox và phê duyệt hành động |
| Race condition | Kiểm tra rồi cập nhật trong transaction khác | Atomic update, locking/transaction khi phù hợp |
| XSS ở dashboard | Dữ liệu đọc an toàn từ DB vẫn chứa HTML | Output encoding/safe DOM API |
| OS command qua extension | SQL routine gọi chương trình hoặc extension đặc quyền | Cấm chức năng không cần, hạn quyền DB |
| Prompt injection | Text từ kết quả procedure được đưa cho AI | Provenance, tool ACL, kiểm tra hành động |
| Lạm dụng tài nguyên | Query an toàn cú pháp vẫn quét bảng lớn | Index, rate limit, timeout, row limit |

Nguyên tắc phòng chống injection của toàn module vẫn đúng: **mỗi sink có ranh giới dữ liệu/cú pháp riêng**. SQL parameterization không tự bảo vệ đầu ra khi đưa vào HTML, shell, template hoặc LLM/agent.

## 19. Những ngộ nhận thường gặp

**“Gọi stored procedure là chống SQL injection.”** Không. Procedure có thể chứa dynamic SQL dựng từ input. Phải kiểm tra cả lời gọi và phần thân.

**“Đã dùng sp_executesql nên an toàn.”** Chỉ an toàn cho những **giá trị được bind đúng**; nếu `@stmt` được nối từ raw user input, lỗi vẫn tồn tại.

**“Escape dấu nháy thủ công là đủ.”** Escaping tự viết dễ phụ thuộc dialect, encoding và context; nên dùng parameter binding. Với identifier động, dùng allowlist và API quoting đúng vị trí.

**“Test một email có dấu nháy thành công là xong.”** Cần test mọi nhánh dynamic SQL, identifier, `LIKE`, `IN`, `NULL`, tenant và quyền đặc quyền của procedure.

**“Procedure chạy dưới admin trong test nên production cũng ổn.”** Quyền role, owner và execution context có thể khác; test cần phản ánh production và có negative tests cho role không được phép.

**“Có tenant ID trong tham số là đã phân quyền.”** Tenant ID do client tự khai không chứng minh quyền. Procedure hoặc tầng ứng dụng phải gắn actor với tenant thực sự được phép.

**“Rollback khiến mọi test vô hại.”** Side effect ngoài DB, cấu hình quyền, sequence và cơ chế transaction đặc thù có thể vượt phạm vi rollback.

**“Không có lỗi SQL nghĩa là không có injection.”** Một truy vấn bị thay đổi ngữ nghĩa có thể trả sai kết quả nhưng không tạo exception. Kiểm tra chính xác output và side effect.

**“Dữ liệu đã nằm trong database nên có thể nối vào dynamic SQL.”** Dữ liệu lưu trữ có thể do tác nhân ngoài kiểm soát, gây **second-order injection** khi được dùng làm command string ở lần xử lý sau.

## 20. Checklist khi review test procedure injection

1. **Đúng hệ DB/phiên bản:** SQL Server, PostgreSQL, MySQL/MariaDB hay Oracle; dynamic SQL API nào được dùng?
2. **Bản đồ dữ liệu:** mọi tham số procedure lấy từ đâu, qua phép biến đổi nào và đi vào SQL text ở đâu?
3. **Call site:** ứng dụng có dùng CallableStatement/driver parameter API thay vì tự ghép `CALL/EXEC` không?
4. **Procedure body:** có `EXEC(@sql)`, `EXECUTE`, `PREPARE`, `EXECUTE IMMEDIATE` hoặc concatenation nào nhận input ngoài không?
5. **Parameterization:** dynamic SQL có bind values đúng kiểu và đúng phạm vi không?
6. **Identifier/operator:** cột, bảng, direction, operator được allowlist và quoting theo API đúng ngữ cảnh chưa?
7. **Validation:** kiểu, giới hạn, enum, `NULL`, empty list, wildcard, date/time và range được quy định chưa?
8. **Quyền:** actor/tenant được xác thực, procedure có checks phù hợp, grants và definer/invoker context đúng chưa?
9. **Test oracle:** assert đúng row IDs, row count, side effects và tenant, thay vì chỉ test “không lỗi”?
10. **Negative tests:** role không đủ quyền, identifier ngoài enum, sai kiểu, cross-tenant và input đặc biệt được kiểm thử chưa?
11. **Cô lập:** DB test riêng, dữ liệu giả, timeout, role ít quyền và external calls đã mock/sandbox chưa?
12. **Quan sát:** log có thể lộ PII/secret; có metadata và correlation đủ để điều tra mà không ghi raw values không cần thiết không?
13. **CI/migration:** test chạy sau thay đổi procedure, schema, ORM/driver và quyền deployment không?
14. **Second-order:** giá trị đọc từ DB/queue/webhook có thể được nối vào procedure động ở giai đoạn sau không?
15. **Defense in depth:** database role, index/timeout, output encoding và kiểm soát quyền tool/agent ở sink tiếp theo đã được đánh giá chưa?

## 21. Bài tập vận dụng

### Bài 1 — Hai ranh giới tham số

Ứng dụng gọi `dbo.FindCustomersUnsafe` bằng `CallableStatement` và truyền email như string parameter. Procedure sau đó nối email vào `@sql` rồi gọi `EXEC(@sql)`.

**Yêu cầu:** xác định ranh giới nào đã an toàn, ranh giới nào chưa; giải thích tại sao **chỉ sửa code Java** không đủ và đề xuất chuyển sang SQL tĩnh hoặc `sp_executesql` với value binding.

### Bài 2 — So sánh dữ liệu đặc biệt

Bạn có fixture `O'Brien@example.test`, một chuỗi trông giống điều kiện SQL và bản ghi cùng email ở tenant khác.

**Yêu cầu:** viết ba assertions về **đúng số dòng, đúng email và không vượt tenant**. Giải thích vì sao test chỉ xác nhận procedure chạy không exception là chưa đủ.

### Bài 3 — Dynamic sort

Một procedure nhận `sort_by`, qua `QUOTENAME` rồi đưa trực tiếp vào `ORDER BY`. Ứng dụng có cột chứa dữ liệu nội bộ không được công bố.

**Yêu cầu:** chỉ ra tại sao quoting identifier **không thay authorization**, thiết kế enum `created`/`amount` và test đầu vào ngoài enum.

### Bài 4 — SECURITY DEFINER

Một function PostgreSQL chạy với `SECURITY DEFINER` để truy cập bảng hạn chế. Nó không có dynamic SQL nhưng sử dụng nhiều object names không schema-qualified.

**Yêu cầu:** nêu ít nhất ba yếu tố cần review về `search_path`, schema đáng tin, quyền owner và `EXECUTE` grant. Phân biệt lỗi privilege context với injection qua SQL text.

### Bài 5 — Regression test trong CI

Một thay đổi schema bổ sung filter `min_total` và nhánh `OR` cho tìm kiếm nâng cao.

**Yêu cầu:** đề xuất test xác nhận parameter binding, logic dấu ngoặc, quyền tenant, dữ liệu sai kiểu và giới hạn tài nguyên. Nêu cách chạy test trong môi trường tái tạo được mà không chạm production.

## 22. Tổng kết

**Test procedure injection** không phải tìm một chuỗi “nguy hiểm” rồi xem database có báo lỗi hay không. Mục tiêu là chứng minh **toàn bộ đường từ input đến SQL engine** giữ nguyên ranh giới dữ liệu và cú pháp: ứng dụng bind tham số khi gọi procedure; procedure sử dụng truy vấn tĩnh hoặc dynamic SQL có binding; các thành phần cấu trúc động được quyết định bằng allowlist và API quoting đúng ngữ cảnh.

Bộ kiểm thử cần đối chiếu **kết quả thực tế, side effect, quyền role và tenant** trên một database cô lập. Các giá trị có dấu nháy, Unicode, dữ liệu giống cú pháp, `NULL`, `IN`, `LIKE` và sort động là những case hữu ích, nhưng chỉ mạnh khi đi kèm assertions rõ ràng và code review. Khi procedure chạy với quyền cao hơn caller, phải đặc biệt chú ý `EXECUTE AS`, `SECURITY DEFINER` và name resolution. Sau cùng, truy vấn SQL an toàn vẫn có thể đưa dữ liệu không tin cậy sang HTML, OS command hoặc AI agent, nơi cần các biện pháp phòng vệ riêng theo ngữ cảnh.
