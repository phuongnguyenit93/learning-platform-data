# Validate procedure argument: xác thực tham số stored procedure để ngăn injection

Stored procedure và database function thường được dùng để tập trung logic nghiệp vụ, tái sử dụng truy vấn và kiểm soát quyền truy cập dữ liệu. Một API có thể gọi procedure để tìm đơn hàng, tạo phiếu đặt hàng, cập nhật tồn kho, xuất báo cáo hoặc thực hiện tác vụ quản trị. Giá trị truyền vào procedure có thể bắt nguồn từ JSON request, form, tệp CSV, webhook của đối tác, message queue hoặc một bảng dữ liệu được lưu trước.

**Validate procedure argument** là quá trình xác nhận từng tham số đúng **kiểu dữ liệu, miền giá trị, cấu trúc, ngữ nghĩa và phạm vi được phép** trước khi sử dụng. Tuy nhiên, chỉ kiểm tra đầu vào không đủ để phòng SQL injection: nếu procedure ghép tham số vào một chuỗi dynamic SQL rồi thực thi, dữ liệu không tin cậy vẫn có thể trở thành **cú pháp truy vấn**.

Bài học thuộc chương **Stored procedure** của module phòng chống injection. Trọng tâm là thiết kế hợp đồng tham số, phân biệt static SQL với dynamic SQL, truyền giá trị qua bind, allowlist identifier/toán tử, kiểm tra quyền ở database và kiểm thử cả đường gọi từ ứng dụng lẫn mã procedure.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Giải thích vì sao **stored procedure không tự động ngăn SQL injection**, kể cả khi ứng dụng gọi procedure qua API có tham số.
- Phân loại tham số thành **giá trị nghiệp vụ**, **lựa chọn cấu trúc truy vấn** và **ngữ cảnh quyền**.
- Kiểm tra kiểu, NULL, độ dài, precision/scale, range, enum, ngày giờ, JSON và danh sách tham số.
- Viết logic SQL tĩnh và dynamic SQL an toàn trong PostgreSQL PL/pgSQL, hiểu cách dùng **EXECUTE ... USING**.
- Áp dụng **sp_executesql** với tham số có kiểu và allowlist tên cột khi dùng SQL Server.
- Nhận diện rủi ro **SECURITY DEFINER/INVOKER**, quyền EXECUTE, search_path, dynamic identifier và kiểm tra rồi cập nhật trong transaction.
- Thiết kế test cho lỗi injection, sai kiểu, mất chính xác, vượt quyền, dữ liệu lưu trước và tình huống đồng thời.

## 2. Stored procedure nằm ở trust boundary nào?

Giả sử client gửi yêu cầu tìm sản phẩm:

~~~json
{
  "category": "books",
  "sort": "newest",
  "maxRows": 20
}
~~~

Ứng dụng parse JSON và gọi một stored procedure hoặc database function. Tại thời điểm gọi, database nhận **giá trị tham số**; chúng không tự động được quyền quyết định tên bảng, cột, lệnh SQL hoặc identity của người gọi.

~~~mermaid
flowchart TD
    A["Client, partner, CSV, queue<br/>input không tin cậy"] --> B["API parser / schema<br/>byte limit, kiểu, range"]
    B --> C["Authentication và authorization<br/>tenant, owner, operation"]
    C --> D["Driver gọi procedure<br/>tham số được bind"]
    D --> E["Procedure validation<br/>NULL, enum, range, quan hệ field"]
    E --> F{"Procedure dùng loại truy vấn nào?"}
    F --> G["Static SQL: giá trị là biến/parameter"]
    F --> H["Dynamic SQL: cấu trúc allowlist<br/>và value binding"]
    G --> I["DB permissions, constraints,<br/>transaction, resource limits"]
    H --> I
~~~

Có **hai ranh giới dữ liệu → cú pháp** cần xem xét riêng:

1. **Ứng dụng → lời gọi procedure:** Ứng dụng phải gọi procedure bằng API có tham số, không ghép các giá trị không tin cậy vào một chuỗi **CALL/EXEC**.
2. **Bên trong procedure → SQL engine:** Procedure không được đưa tham số vào dynamic SQL bằng phép nối chuỗi. Nếu cần SQL động, phải tách identifier/cấu trúc được phép khỏi **giá trị được bind**.

Ngoài ra còn có ranh giới **danh tính → quyền dữ liệu**. Procedure có thể chạy với đặc quyền của người định nghĩa hoặc theo ngữ cảnh thực thi; việc chọn quyền sai có thể gây rò rỉ hoặc cập nhật ngoài phạm vi dù không có injection.

## 3. Bốn lớp kiểm tra khác nhau

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Kiểu và cấu trúc** | Tham số có đúng loại đã công bố? | quantity là số nguyên, không phải JSON object |
| **Giá trị và quan hệ** | Tham số nằm trong miền nghiệp vụ? | 1 ≤ quantity ≤ 1000; from trước to |
| **Cấu trúc truy vấn** | Input có thể quyết định identifier, operator hoặc SQL text? | sort chỉ là enum được map sang cột cố định |
| **Authorization** | Chủ thể được phép thao tác trên đối tượng nào? | Đơn hàng thuộc tenant người gọi có quyền |

Giá trị hợp lệ **không tự chứng minh quyền**. Cấu trúc truy vấn được tham số hóa **không tự chứng minh điều kiện nghiệp vụ đúng**. Một procedure có thể có schema chặt, nhưng vẫn bị injection nếu dùng phép nối SQL text.

### Phân biệt ba nhóm argument

1. **Giá trị nghiệp vụ:** email, orderId, amount, maxRows, category. Các giá trị này nên được bind vào SQL và kiểm tra domain.
2. **Lựa chọn cấu trúc:** sortKey, reportType, filterOperator, groupBy. Các tham số này chỉ được dùng để chọn **mẫu truy vấn hoặc identifier do code định nghĩa**, không dùng trực tiếp như fragment SQL.
3. **Ngữ cảnh quyền:** tenant, principal, role hoặc mục tiêu dữ liệu. Phải được xác lập/xác minh ở server hoặc database; không coi một tham số **actorId** hay **tenantId** do client tự khai báo là bằng chứng quyền.

Một API không nên có argument tên **sqlFragment** hoặc **whereClause** để cho client tùy ý chỉ định mã truy vấn, trừ khi sản phẩm thực sự cung cấp một DSL được kiểm soát và có cơ chế authorization riêng.

## 4. Hợp đồng tham số cần mô tả những gì?

Trước khi triển khai procedure, ghi rõ từng tham số:

| Thuộc tính | Câu hỏi cần xác định | Ví dụ |
| --- | --- | --- |
| Tên và vị trí | Gọi theo tên hay theo thứ tự? | p_category, p_max_rows |
| Kiểu | SQL type và kiểu bên API là gì? | text, integer, uuid, numeric |
| NULL/default | NULL có hợp lệ? Bỏ qua field có nghĩa gì? | p_status có thể NULL để không lọc |
| Độ dài | Đo byte hay ký tự? Có bị cắt trước validation? | category tối đa 40 ký tự |
| Range | Min/max có bao gồm ngưỡng? | maxRows từ 1 đến 100 |
| Enum | Giá trị/nhánh được phép là gì? | newest, price_low |
| Precision/scale | Kiểm tra số thập phân, tiền, phần lẻ? | numeric(12,2), tiền ở đơn vị cent |
| Quan hệ | Các tham số có phải nhất quán với nhau? | start_at nhỏ hơn end_at |
| Authorization | Ai được gọi, với đối tượng nào? | tài khoản đã có quyền trên tenant |
| Side effect | Procedure đọc, ghi, xóa hay gọi hệ khác? | thay đổi tồn kho, xóa dữ liệu |
| Resource budget | Query có giới hạn hàng, thời gian, số ID? | tối đa 100 kết quả |

**Các ngưỡng trong bài đều là ví dụ**, không phải tiêu chuẩn bắt buộc. Hệ thống thực phải căn cứ nghiệp vụ, dữ liệu, khả năng xử lý và quy tắc của database đang dùng.

### 4.1. Kiểm tra NULL và giá trị rỗng

SQL có logic ba giá trị: **TRUE**, **FALSE**, **UNKNOWN**. Một điều kiện như:

~~~sql
-- Nếu p_max_rows NULL, so sánh này không trả TRUE:
p_max_rows < 1
~~~

không bắt được NULL bằng cách kiểm tra phạm vi thông thường. Vì vậy, khi tham số bắt buộc, cần kiểm tra rõ:

~~~sql
IF p_max_rows IS NULL
   OR p_max_rows < 1
   OR p_max_rows > 100
THEN
    RAISE EXCEPTION 'invalid max rows';
END IF;
~~~

Với tham số tùy chọn, phải định nghĩa rõ **NULL** nghĩa là “không áp dụng filter”, “dùng mặc định” hay “không hợp lệ”. Không tự xem chuỗi rỗng là NULL nếu hợp đồng không cho phép.

### 4.2. Kiểu SQL không thay thế domain validation

Một tham số **integer** vẫn có thể mang giá trị âm, 0 hoặc rất lớn. **text** vẫn có thể chứa hàng triệu ký tự hoặc cú pháp đặc biệt. **uuid** có thể đúng định dạng nhưng thuộc tài nguyên của người khác. **numeric** có thể hợp lệ về kiểu nhưng vượt hạn mức nghiệp vụ.

Kiểu dữ liệu là điều kiện cần, không phải toàn bộ hợp đồng.

### 4.3. Sự cố trước khi procedure kịp validate

Một số driver/database ép kiểu, làm tròn hoặc cắt dữ liệu **trước khi body procedure chạy**. Ví dụ:

- Một giá trị được nhận vào tham số string có chiều dài cố định có thể đã bị cắt ngắn theo semantics của hệ DB/driver.
- Chuỗi decimal có thể được chuyển sang số trước khi procedure thấy biểu diễn gốc.
- Timestamp có thể đã đổi timezone hoặc độ chính xác.
- Một ID lớn chuyển qua JavaScript Number có thể mất chính xác trước khi đến database.

Vì vậy cần kiểm tra **ở API và tại procedure**, đồng thời bảo đảm kiểu/độ dài của parameter binding phản ánh đúng contract. Validation bên trong procedure không thể phát hiện nguyên văn dữ liệu nếu nó đã bị biến đổi mất thông tin trước đó.

## 5. PostgreSQL: ví dụ function dùng SQL tĩnh an toàn

Trong PostgreSQL, **stored procedure** được gọi bằng **CALL**; **function** thường được gọi bằng **SELECT** và phù hợp khi muốn trả tập hàng. Cơ chế validate argument và phòng dynamic SQL injection áp dụng cho cả hai kiểu đối tượng. Ví dụ trước dùng **function trả bảng** để minh họa truy vấn đọc, rồi phần sau trình bày dynamic SQL và procedure có side effect.

Giả sử có bảng **app.products** với cột **id**, **name**, **category**, **created_at** và **price_cents**. Chức năng tìm danh mục chỉ hỗ trợ **books**, **home**, **tools** và tối đa 100 hàng:

~~~sql
CREATE OR REPLACE FUNCTION app.find_catalog(
    p_category text,
    p_max_rows integer
)
RETURNS TABLE (
    product_id bigint,
    product_name text
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $fn$
BEGIN
    IF p_category IS NULL
       OR p_category NOT IN ('books', 'home', 'tools') THEN
        RAISE EXCEPTION 'invalid category'
            USING ERRCODE = '22023';
    END IF;

    IF p_max_rows IS NULL
       OR p_max_rows < 1
       OR p_max_rows > 100 THEN
        RAISE EXCEPTION 'invalid max_rows'
            USING ERRCODE = '22023';
    END IF;

    RETURN QUERY
    SELECT p.id, p.name
    FROM app.products AS p
    WHERE p.category = p_category
    ORDER BY p.id
    LIMIT p_max_rows;
END;
$fn$;
~~~

**Vì sao không có SQL injection ở phần truy vấn tĩnh?** Câu **SELECT ... WHERE ... LIMIT ...** là SQL tĩnh; **p_category** và **p_max_rows** được dùng như **biến có giá trị** trong PL/pgSQL, không bị nối vào SQL text. Dấu nháy trong category không thể thay đổi cấu trúc truy vấn.

**Vì sao vẫn cần validation?** Hàm chỉ hỗ trợ ba category, limit 1–100, không chấp nhận NULL. Kiểu text/integer không tự thể hiện đầy đủ quy tắc đó. Validation bảo vệ ngữ nghĩa và chi phí, còn cách viết SQL tĩnh bảo vệ ranh giới cú pháp.

**Giới hạn minh họa:** Cơ sở dữ liệu, schema, bảng và quyền SELECT phải được thiết lập riêng. **SECURITY INVOKER** dùng quyền của role gọi function; một tài khoản thiếu quyền đọc bảng có thể không chạy được, điều này cần được thiết kế chủ đích. Với dữ liệu có phân quyền theo tenant, ví dụ cần bổ sung kiểm soát owner/tenant thích hợp.

### 5.1. Gọi function bằng parameter binding ở ứng dụng

Ví dụ Node.js với **pg**:

~~~typescript
const result = await pool.query(
  "SELECT product_id, product_name FROM app.find_catalog($1, $2)",
  [validatedCategory, validatedMaxRows]
);
~~~

Không gọi function bằng cách nối:

~~~typescript
// KHÔNG AN TOÀN: vẫn tạo SQL text từ dữ liệu người dùng.
const sql =
  "SELECT * FROM app.find_catalog('" +
  req.body.category +
  "', " +
  req.body.maxRows +
  ")";

await pool.query(sql);
~~~

Một procedure viết đúng vẫn có thể bị rủi ro ở **lớp gọi** nếu ứng dụng ghép SQL text. Vì vậy cần kiểm tra cả hai đầu: API driver và logic bên trong database.

### 5.2. SQL tĩnh thường là lựa chọn ưu tiên

Nếu chỉ cần ba bộ lọc tùy chọn, không nhất thiết phải dùng dynamic SQL. Có thể tạo những nhánh SQL tĩnh hoặc điều kiện có parameter, miễn là tất cả đường đi giữ đúng authorization. Dynamic SQL chỉ nên xuất hiện khi cấu trúc thực sự phải thay đổi, như một tập cột sắp xếp hoặc một số loại báo cáo được thiết kế sẵn.

## 6. PostgreSQL: dynamic SQL và EXECUTE ... USING

Nhiều procedure cần chọn tên cột sắp xếp hoặc một phần cấu trúc truy vấn theo input. Đây là nơi thường xuất hiện lỗi:

~~~sql
-- KHÔNG AN TOÀN: p_category bị nối vào SQL text.
-- Ví dụ này chỉ minh họa anti-pattern.
EXECUTE
    'SELECT id FROM app.products WHERE category = '''
    || p_category
    || '''';
~~~

Dù procedure có khai báo **p_category text**, việc nối dữ liệu vào SQL text khiến database phải phân tích lại toàn bộ chuỗi như một câu lệnh mới. Điều này tạo rủi ro SQL injection.

### 6.1. Giữ giá trị ở USING, cấu trúc ở allowlist

Ví dụ function cho phép chọn **newest** hoặc **price_low**. Tên cột/hướng sắp xếp được ánh xạ từ những lựa chọn định sẵn, còn category và limit vẫn được bind qua **USING**.

~~~sql
CREATE OR REPLACE FUNCTION app.find_catalog_sorted(
    p_category text,
    p_sort text,
    p_max_rows integer
)
RETURNS TABLE (
    product_id bigint,
    product_name text,
    price_cents bigint
)
LANGUAGE plpgsql
SECURITY INVOKER
AS $fn$
DECLARE
    v_sort_column text;
    v_sort_direction text;
BEGIN
    IF p_category IS NULL
       OR p_category NOT IN ('books', 'home', 'tools') THEN
        RAISE EXCEPTION 'invalid category'
            USING ERRCODE = '22023';
    END IF;

    IF p_max_rows IS NULL
       OR p_max_rows NOT BETWEEN 1 AND 100 THEN
        RAISE EXCEPTION 'invalid max_rows'
            USING ERRCODE = '22023';
    END IF;

    IF p_sort = 'newest' THEN
        v_sort_column := 'created_at';
        v_sort_direction := 'DESC';
    ELSIF p_sort = 'price_low' THEN
        v_sort_column := 'price_cents';
        v_sort_direction := 'ASC';
    ELSE
        -- Nhánh này cũng từ chối p_sort = NULL.
        RAISE EXCEPTION 'invalid sort'
            USING ERRCODE = '22023';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT p.id, p.name, p.price_cents
         FROM app.products AS p
         WHERE p.category = $1
         ORDER BY p.%I %s, p.id ASC
         LIMIT $2',
        v_sort_column,
        v_sort_direction
    )
    USING p_category, p_max_rows;
END;
$fn$;
~~~

Phân tích:

- **p_sort** được kiểm tra bằng nhánh **IF/ELSIF**, chỉ có hai lựa chọn hợp lệ.
- **v_sort_column** và **v_sort_direction** là chuỗi **do code quyết định**, không lấy nguyên từ input.
- **format(..., %I, ...)** quote tên cột như SQL identifier, thay vì dùng nó như giá trị text.
- **%s** chèn hướng sort; ở đây an toàn vì chỉ nhận chính xác **ASC/DESC** từ những nhánh code cố định. Không chuyển nguyên p_sort vào **%s**.
- **$1** và **$2** trong câu SQL động là placeholder cho **USING p_category, p_max_rows**. Giá trị không bị nối vào câu SQL.
- **ORDER BY p.id ASC** giúp ổn định thứ tự khi nhiều hàng có cùng ngày tạo hoặc giá.

**Điểm tinh tế:** **format('%L', value)** có thể quote SQL literal theo ngữ pháp PostgreSQL, nhưng khi cần chuyển dữ liệu động vào lệnh SQL, **EXECUTE ... USING** thường rõ ràng và ít lỗi hơn. **%I** dùng cho identifier, **%L** dùng cho literal, **%s** chèn văn bản; không được hoán đổi chúng và không coi quote identifier là cơ chế authorization.

### 6.2. Điều gì phải được allowlist ngoài sort?

| Thành phần động | Tại sao không bind như giá trị thông thường? | Thiết kế phù hợp |
| --- | --- | --- |
| Tên bảng/schema | SQL placeholder không đại diện cho identifier | Map use case sang identifier cố định |
| Tên cột | Identifier thuộc grammar SQL | Map enum sang tên cột, quote bằng API phù hợp |
| ASC/DESC | SQL keyword | Chọn hằng ASC hoặc DESC trong code |
| JOIN/aggregate | Biểu thức/cấu trúc SQL | Dùng mẫu truy vấn đã kiểm tra |
| Toán tử so sánh | >=, <, = là cú pháp | Map enum theo từng kiểu field |
| Giá trị so sánh | Đây là data | Truyền bằng USING/binding |
| LIMIT | Giá trị số | Range limit và binding |
| JSONPath expression | Ngôn ngữ biểu thức riêng | Path cố định hoặc DSL có kiểm soát |

**Được quote đúng** không đồng nghĩa **được phép lựa chọn**. Dù một tên cột được quote mà không phá SQL syntax, người dùng có thể không được quyền sort hoặc group theo cột nhạy cảm.

## 7. SQL Server: validate argument và sp_executesql

Trong SQL Server, stored procedure thường nhận các tham số khai báo bằng **@ParamName**. Khi cần dynamic SQL, **sp_executesql** cho phép bind giá trị có kiểu riêng khỏi chuỗi T-SQL được thực thi.

Ví dụ dưới đây chỉ hỗ trợ hai kiểu sort và tối đa 100 dòng từ bảng **dbo.Products**. SQL text động chỉ chứa tên cột/hướng sort được map trong procedure, còn **@Category** và **@MaxRows** được bind riêng.

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindCatalog
    @Category nvarchar(40),
    @Sort nvarchar(20),
    @MaxRows int
AS
BEGIN
    SET NOCOUNT ON;

    IF @Category IS NULL
       OR @Category NOT IN (N'books', N'home', N'tools')
    BEGIN
        THROW 50001, 'Invalid category', 1;
    END;

    IF @Sort IS NULL
       OR @Sort NOT IN (N'newest', N'price_low')
    BEGIN
        THROW 50002, 'Invalid sort', 1;
    END;

    IF @MaxRows IS NULL
       OR @MaxRows NOT BETWEEN 1 AND 100
    BEGIN
        THROW 50003, 'Invalid max rows', 1;
    END;

    DECLARE @Column sysname;
    DECLARE @Direction nvarchar(4);

    IF @Sort = N'newest'
    BEGIN
        SET @Column = N'created_at';
        SET @Direction = N'DESC';
    END
    ELSE
    BEGIN
        SET @Column = N'price_cents';
        SET @Direction = N'ASC';
    END;

    DECLARE @Sql nvarchar(max) =
        N'SELECT TOP (@Take) id, name, price_cents
          FROM dbo.Products
          WHERE category = @Cat
          ORDER BY ' + QUOTENAME(@Column)
          + N' ' + @Direction + N', id ASC;';

    EXEC sys.sp_executesql
        @Sql,
        N'@Take int, @Cat nvarchar(40)',
        @Take = @MaxRows,
        @Cat = @Category;
END;
~~~

**Vì sao dùng QUOTENAME?** Hàm quote một identifier cho cú pháp SQL Server. Tuy nhiên, QUOTENAME **không xác nhận quyền chọn tên cột** và có giới hạn đối với đầu vào tên identifier. Trong ví dụ, **@Column** chỉ được tạo từ hai giá trị nội bộ, nên không cần nhận trực tiếp tên cột từ request.

**Vì sao sp_executesql không phải lá chắn tự động?** Nếu developer đã nối **@Category** vào **@Sql** trước khi gọi **sp_executesql**, dữ liệu có thể đã trở thành cú pháp. Chỉ những phần được khai báo và truyền qua danh sách parameter của **sp_executesql** mới được bind riêng.

**Vì sao cần validation ở API nữa?** Tham số **nvarchar(40)** không bảo đảm procedure có thể quan sát chính xác văn bản gốc quá 40 ký tự sau các bước chuyển kiểu. Ứng dụng phải giới hạn độ dài/kiểu trước khi gọi; procedure xác thực tiếp trên giá trị nó thực sự nhận.

Với SQL Server, cần thiết kế quyền **EXECUTE**, quyền bảng, ownership chaining, **EXECUTE AS**, module signing và transaction theo policy. Quyền thực thi procedure không mặc nhiên cho phép mọi người dùng truy cập mọi hàng dữ liệu liên quan.

### 7.1. Anti-pattern với EXEC chuỗi

~~~sql
-- KHÔNG AN TOÀN: @Email được nối trực tiếp vào T-SQL text.
DECLARE @Sql nvarchar(max) =
    N'SELECT id FROM dbo.Accounts WHERE email = '''
    + @Email + N'''';

EXEC (@Sql);
~~~

Cách sửa nếu SQL không cần thay đổi cấu trúc:

~~~sql
SELECT id
FROM dbo.Accounts
WHERE email = @Email;
~~~

Nếu buộc dùng dynamic SQL:

~~~sql
DECLARE @Sql nvarchar(max) =
    N'SELECT id FROM dbo.Accounts WHERE email = @EmailArg';

EXEC sys.sp_executesql
    @Sql,
    N'@EmailArg nvarchar(254)',
    @EmailArg = @Email;
~~~

**Static SQL là lựa chọn đơn giản hơn** nếu không có nhu cầu cấu trúc động. Không phải mọi stored procedure đều cần dynamic SQL.

## 8. Validate ở API, driver và procedure: trách nhiệm khác nhau

Validation tại nhiều tầng không phải lặp lại vô ích. Mỗi tầng bảo vệ một thời điểm và một loại rủi ro.

| Tầng | Điều cần kiểm soát | Vì sao cần tại tầng đó |
| --- | --- | --- |
| Edge/API ingress | Kích thước body, timeout, rate limit | Chặn tiêu hao tài nguyên trước khi parse |
| Parser/schema | Kiểu JSON, field lạ, số phần tử | Không để dữ liệu sai dạng đến domain |
| Domain/application | Range, enum, quyền nghiệp vụ | Có ngữ cảnh user, tenant và thao tác |
| Driver call | Bind đúng type/size và gọi đúng procedure | Tránh tự ghép CALL/EXEC, mất precision |
| Procedure | NULL, range, tổ hợp tham số, object state | Bảo vệ khi có nhiều đường gọi |
| SQL tĩnh/động | Binding và allowlist identifier | Ngăn dữ liệu thành SQL syntax |
| Database constraints | Bất biến cuối cùng | Giữ integrity khi procedure bị bypass |
| Database role/transaction | Quyền, isolation, timeout | Giảm blast radius, chống race |

### 8.1. Không tự ép kiểu một cách lỏng lẻo

Ở phía JavaScript:

~~~javascript
Number("")           // 0
Number("0x10")       // 16
parseInt("12extra")  // 12
~~~

Nếu hợp đồng yêu cầu số nguyên JSON từ 1 đến 100, các chuỗi trên nên bị từ chối ở API thay vì được chuyển đổi không rõ nghĩa. Nếu chấp nhận số dưới dạng query string hoặc form data, cần một parser thập phân chặt và quy tắc công bố rõ.

Ở database, không nên dựa vào lỗi cast vô tình xảy ra như một cách validation duy nhất. Phân biệt lỗi đầu vào với lỗi nội bộ; log an toàn và trả mã lỗi phù hợp.

### 8.2. Số rất lớn và precision

Với JavaScript, số nguyên vượt phạm vi **Number.isSafeInteger** có thể mất chính xác. Một orderId lớn hoặc số tiền có nhiều chữ số nên được truyền theo wire format giữ nguyên chữ số, ví dụ string thập phân được kiểm tra rồi chuyển sang BigInt/decimal phù hợp.

Với **numeric(p,s)**, phải xác định rõ số chữ số, precision và chính sách làm tròn. Đừng để dữ liệu được âm thầm làm tròn theo cách tạo thay đổi tiền hoặc giới hạn nghiệp vụ; nếu công việc cần làm tròn thì thuật toán và thời điểm làm tròn phải được công bố.

### 8.3. Chuỗi và Unicode

Độ dài có thể được đo bằng byte UTF-8, UTF-16 code unit, Unicode code point hoặc grapheme. Hợp đồng API và kiểu SQL phải nhất quán về cách đo. Một **nvarchar(40)** ở SQL Server có semantics khác với **text** ở PostgreSQL và giới hạn byte HTTP.

Nếu tham số là **mã kỹ thuật**, ưu tiên pattern/enum hẹp. Nếu là tên người, địa chỉ hoặc mô tả, ký tự Unicode và dấu nháy có thể hoàn toàn hợp lệ; giữ chúng như data và bind, không cấm máy móc vì sợ injection.

### 8.4. Ngày giờ và khoảng thời gian

Với **startAt/endAt**, kiểm tra:

- Cả hai có format và timezone được phép.
- **startAt < endAt** theo hợp đồng.
- Khoảng không vượt hạn mức, ví dụ tối đa 90 ngày.
- Các mốc không nằm ngoài phạm vi dữ liệu được cấp quyền.
- Kiểu **timestamp/timestamptz/datetimeoffset** tương ứng với ngữ nghĩa nghiệp vụ.

Không trộn mili-giây và giây, hoặc giả định “90 ngày lịch” luôn là 90 × 24 giờ tại mọi timezone.

## 9. Procedure nhận JSON, array hoặc table-valued parameter

Không phải procedure chỉ nhận scalar. Một nghiệp vụ có thể đưa vào danh sách ID, mảng JSON hoặc tham số kiểu bảng. Càng linh hoạt, càng cần kiểm soát **cấu trúc và tài nguyên**.

### 9.1. JSON argument

Một procedure có thể nhận JSON chứa các bộ lọc. Nếu code đọc ra trường **whereSql**, **tableName** hoặc **jsonPath** rồi nối vào dynamic SQL, parser JSON không giúp ngăn injection.

Thiết kế phù hợp:

~~~json
{
  "statuses": ["paid", "pending"],
  "sort": "newest",
  "maxRows": 20
}
~~~

Procedure/ứng dụng cần kiểm tra:

1. JSON đúng dạng object, không phải array/null ngoài hợp đồng.
2. Chỉ có những field được công bố và kiểu đúng.
3. Danh sách status có số phần tử tối đa; từng status thuộc enum.
4. Sort chỉ chọn mẫu truy vấn đã được map.
5. maxRows là số nguyên trong range.
6. Bất kỳ giá trị nào dùng trong SQL đều được bind hoặc tham chiếu dưới dạng biến.
7. Điều kiện tenant/owner và quyền trên từng trường luôn được áp dụng.

Khi parse JSON bằng các hàm database, cần hiểu rõ cách chúng xử lý key trùng, NULL, chuyển kiểu và lỗi parse. Nếu phải cấm key trùng, có thể cần kiểm soát từ **raw JSON trước khi biến thành kiểu đã làm mất thông tin**.

### 9.2. Array và danh sách ID

Ví dụ một API xóa nhiều mục nhận danh sách ID. Ngoài kiểm tra kiểu từng ID, còn cần:

- Giới hạn số ID, tổng byte và số phần tử trùng.
- Xác nhận từng tài nguyên thuộc phạm vi được phép.
- Không xây chuỗi **IN (id1,id2,...)** bằng phép nối.
- Dùng tham số mảng/cơ chế table-valued parameter phù hợp hệ DB, hoặc bảng tạm đã được tạo và quản lý an toàn.
- Xác định hành vi atomic/partial success rõ ràng.

Với PostgreSQL, một query tĩnh có thể dùng kiểu mảng và **ANY**:

~~~sql
SELECT id, status
FROM app.orders
WHERE tenant_id = p_authorized_tenant
  AND id = ANY(p_order_ids);
~~~

Đây chỉ minh họa cú pháp dữ liệu mảng; cần bảo đảm **p_order_ids** có kiểu cụ thể, được giới hạn số phần tử và **p_authorized_tenant** đến từ ngữ cảnh đã xác thực. Không nhận một tenant tùy ý trong request làm bằng chứng quyền.

### 9.3. SQL Server table-valued parameter

SQL Server cho phép truyền danh sách bản ghi theo **table-valued parameter (TVP)** được định nghĩa bằng user-defined table type. Nó thuận tiện hơn ghép một danh sách ID thành SQL text, nhưng TVP vẫn cần giới hạn số hàng, validation từng dòng, kiểm tra quyền và xử lý transaction.

**Truyền bằng bảng có kiểu là cách biểu diễn dữ liệu, không phải xác thực quyền truy cập.**

## 10. Authorization và quyền thực thi procedure

Một procedure có thể thực thi với quyền rộng hơn ứng dụng dự kiến. Rủi ro injection có thể trở nên nghiêm trọng hơn nếu procedure sở hữu quyền đọc hoặc sửa dữ liệu nhạy cảm.

### 10.1. PostgreSQL SECURITY INVOKER và SECURITY DEFINER

- **SECURITY INVOKER**: function chạy theo quyền của role gọi; đây là mặc định của function PostgreSQL và phù hợp nhiều trường hợp thông thường.
- **SECURITY DEFINER**: function chạy với quyền của role sở hữu function, nên phải kiểm soát nghiêm ngặt ai được gọi và những đối tượng mà function có thể truy cập.

Với function có **SECURITY DEFINER**, cần chú ý **search_path**, schema có thể ghi bởi role không tin cậy, đối tượng bị shadow và những hàm được gọi gián tiếp. Chọn search_path chỉ gồm schema đáng tin cùng cách xử lý **pg_temp** phù hợp, và schema-qualify đối tượng quan trọng.

Một function chạy với quyền cao nhưng nhận tên bảng/SQL fragment tùy ý có thể tạo rủi ro lớn hơn nhiều so với một truy vấn đọc dữ liệu đơn giản.

Không sử dụng role sở hữu quyền quá rộng nếu không cần. Thu hồi quyền EXECUTE không cần thiết và chỉ cấp quyền đúng nhóm sử dụng, đồng thời kiểm soát quyền thay đổi function/schema.

### 10.2. SQL Server EXECUTE AS và ownership chaining

Trong SQL Server, procedure có thể hưởng lợi từ cơ chế **ownership chaining**, chạy với **EXECUTE AS** hoặc được ký module để cấp quyền có phạm vi cụ thể. Chọn mô hình nào cũng cần hiểu **principal nào có quyền đọc/ghi ở thời điểm câu lệnh thực thi**.

Dynamic SQL có thể thay đổi đường kiểm tra quyền so với SQL tĩnh. Không coi quyền EXECUTE procedure tương đương việc đã kiểm soát mọi bảng hoặc tài nguyên mà procedure chạm tới.

### 10.3. Identity do client khai báo không phải quyền

Ví dụ:

~~~json
{
  "actorId": "user-123",
  "tenantId": "tenant-A",
  "orderId": "order-789"
}
~~~

Các chuỗi này là dữ liệu do client gửi. Nếu ứng dụng chuyển nguyên vào một procedure chạy với quyền rộng và procedure dùng **tenantId** như bằng chứng phân quyền, người gọi có thể thay tenant để tác động tới dữ liệu khác.

Cần xác lập identity từ cơ chế xác thực đáng tin; kiểm tra object ownership và role ở server/database; đồng thời tạo predicate giới hạn thao tác đúng dữ liệu được phép. Trong hệ thống có connection pool, thông tin ngữ cảnh phiên phải được thiết lập/xóa hoặc ràng buộc với transaction đúng cách, tránh rò rỉ giữa các request.

## 11. Validation không thể thay thế transaction và tính nhất quán

Procedure cập nhật tồn kho, số dư, hạn mức hoặc trạng thái đơn thường có các phép kiểm tra phụ thuộc dữ liệu hiện tại. Những kiểm tra đó có thể bị ảnh hưởng bởi các giao dịch đồng thời.

### 11.1. Lỗi kiểm tra rồi cập nhật

Một pattern dễ gặp:

~~~text
T1: Đọc available = 5
T2: Đọc available = 5
T1: Kiểm tra yêu cầu 4 <= 5
T2: Kiểm tra yêu cầu 4 <= 5
T1: Trừ 4
T2: Trừ 4
~~~

Nếu transaction/isolation và điều kiện cập nhật không phù hợp, dữ liệu có thể bị trừ quá hạn mức dù mỗi request có **quantity** nằm trong range cho phép.

### 11.2. Ví dụ cập nhật có điều kiện nguyên tử

Một pattern PostgreSQL minh họa dùng điều kiện trong lệnh UPDATE:

~~~sql
UPDATE app.inventory AS i
SET available = i.available - p_quantity
WHERE i.product_id = p_product_id
  AND i.available >= p_quantity;
~~~

Sau UPDATE, kiểm tra **FOUND** hoặc số hàng thay đổi theo API ngôn ngữ của procedure, và xử lý hết hàng/ID không tồn tại/không có quyền theo chính sách. **p_quantity** phải được kiểm tra là số nguyên dương trong ngưỡng trước đó; đối tượng sản phẩm phải thuộc phạm vi được phép thao tác.

Điều kiện gắn vào UPDATE làm giảm nguy cơ race so với **SELECT available** rồi **UPDATE không điều kiện**. Tuy nhiên, nghiệp vụ phức tạp vẫn cần transaction, isolation, khóa hoặc optimistic concurrency control theo mô hình dữ liệu.

### 11.3. Database constraint là lớp cuối cùng

~~~sql
ALTER TABLE app.inventory
ADD CONSTRAINT inventory_available_nonnegative
CHECK (available >= 0);
~~~

Constraint giúp từ chối trạng thái không hợp lệ, kể cả khi có đường ghi khác bỏ qua API. Nó không giải quyết ai được phép điều chỉnh tồn kho, và không ngăn dynamic SQL injection. Cần kết hợp constraint với quyền, giao dịch và bind.

## 12. Những sai lầm thường gặp

### Sai lầm 1: “Procedure tự động miễn nhiễm SQL injection”

Không đúng. Procedure chứa **EXECUTE/EXEC** trên chuỗi được ghép từ input vẫn có thể bị injection. Chỉ thay truy vấn trong API thành lệnh gọi procedure không làm mất ranh giới dữ liệu → cú pháp bên trong database.

### Sai lầm 2: “Parameter là text nên có thể nối vào dynamic SQL”

Sai. Kiểu text chỉ cho biết loại dữ liệu. Một chuỗi text vẫn có ký tự mang ý nghĩa trong SQL. Dùng **EXECUTE ... USING** (PL/pgSQL), **sp_executesql** với parameter (SQL Server), hoặc prepared statement tương ứng hệ DB.

### Sai lầm 3: “Đã dùng QUOTENAME / %I thì không cần allowlist”

Identifier quoting giúp tạo **cú pháp identifier hợp lệ**, không chứng minh cột/bảng đó được phép truy vấn. Nếu client được chọn mọi bảng, họ vẫn có thể truy cập ngoài phạm vi nghiệp vụ hoặc tạo query nặng dù identifier được quote.

### Sai lầm 4: “Đã bind giá trị thì mọi nhánh truy vấn đúng quyền”

SQL có thể được tham số hóa hoàn toàn nhưng một nhánh **OR** thiếu điều kiện tenant vẫn đọc dữ liệu sai quyền. Phải kiểm tra logic AND/OR, JOIN, owner filter và side effect.

### Sai lầm 5: “Procedure validate được mọi thứ, API không cần kiểm tra”

Không đúng. Input quá lớn có thể làm cạn tài nguyên trước khi procedure chạy; chuyển kiểu có thể mất dữ liệu nguyên gốc; một số trường có thể bị cắt ngắn trước lúc vào body. API và procedure cần những lớp giới hạn phù hợp.

### Sai lầm 6: “Tham số đã ở trong database là trusted”

Một trường **sortExpression** hoặc **whereSql** có thể được user lưu vào bảng qua prepared statement. Khi procedure đọc lại rồi ghép thành SQL động, đó là **second-order injection**. Stored data vẫn phải revalidate ở sink.

### Sai lầm 7: “Validation chỉ cần kiểm tra chiều dài”

Một chuỗi ngắn vẫn có thể chứa cú pháp SQL. Chiều dài giúp bảo vệ schema/tài nguyên, còn parameter binding bảo vệ cú pháp. Cả hai giải quyết vấn đề khác nhau.

### Sai lầm 8: “Có thể dùng một sanitizer cho SQL, LDAP, HTML và shell”

Không có một quy tắc escape chung cho mọi ngôn ngữ. Khi dữ liệu từ procedure được trả ra và chuyển sang HTML, template, shell hoặc LLM, nó vẫn là dữ liệu không tin cậy tại ngữ cảnh mới. Mỗi sink cần API và phòng vệ riêng.

## 13. Kiểm thử Validate procedure argument

Bộ test nên kiểm tra từ **ứng dụng gọi procedure** cho đến **hành vi database**, không chỉ HTTP status. Cần xác minh input sai không gây side effect, không lộ dữ liệu và không làm thay đổi SQL grammar.

### 13.1. Ma trận giá trị biên

Giả sử tham số **p_max_rows** có miền **1–100**:

| Giá trị | Kỳ vọng |
| --- | --- |
| NULL | Từ chối |
| 0 | Từ chối |
| 1 | Chấp nhận |
| 2 | Chấp nhận |
| 99 | Chấp nhận |
| 100 | Chấp nhận |
| 101 | Từ chối |
| -1 | Từ chối |
| 1.5 | Từ chối ở API nếu hợp đồng yêu cầu integer |
| "20" | Từ chối ở API nếu JSON number là bắt buộc |
| Giá trị rất lớn | Bị từ chối hoặc báo lỗi kiểu có kiểm soát |

Bảng này minh họa **boundary value analysis**. Với procedure thực tế, cần thử ngưỡng của mỗi kiểu và cả những trường hợp driver ép kiểu ngoài mong đợi.

### 13.2. Ma trận injection, cấu trúc và quyền

| Nhóm | Input/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Giá trị có dấu nháy | Category/tên có ký tự dấu nháy | Được xử lý như giá trị hoặc bị từ chối theo enum; không thành SQL text |
| SQL fragment trong value | Chuỗi có SQL comment/dấu phân cách | Không đổi cấu trúc query |
| Sort ngoài enum | **sort = arbitrary_column** | Từ chối trước dynamic SQL |
| Tên bảng/cột tự do | Argument **tableName** từ client | Không được forward trực tiếp thành identifier |
| NULL/sai kiểu | **maxRows = NULL**, object JSON thay số | Từ chối theo contract |
| Vượt range | maxRows rất lớn | Không tạo truy vấn không giới hạn |
| JSON filter lạ | Field/operator ngoài schema | Từ chối |
| Mảng quá dài | Danh sách hàng nghìn ID | Chặn trước SQL/TVP hoặc theo quota |
| Khoảng ngày không hợp lệ | startAt sau endAt | Từ chối |
| Decimal/ID lớn | Số vượt safe integer hoặc scale | Không âm thầm mất chính xác |
| Cross-tenant | orderId thuộc tenant khác | Không đọc/sửa/xóa bản ghi ngoài quyền |
| Dynamic SQL | Category có ký tự đặc biệt | Giá trị xuất hiện trong bindings/USING, không trong fragment |
| SECURITY DEFINER | Caller quyền thấp yêu cầu đối tượng nhạy cảm | Không mở rộng quyền ngoài policy |
| Stored value | Saved filter có raw SQL | Revalidate; không thực thi fragment |
| Concurrent updates | Hai request cùng trừ tồn kho | Không vi phạm bất biến |
| Database error | Lỗi constraint hoặc dữ liệu không tồn tại | Xử lý lỗi an toàn, không lộ secret/SQL internals |

### 13.3. Kiểm thử thực thi và side effect

Với mỗi trường hợp bị từ chối:

1. Xác minh không có dữ liệu bị cập nhật/xóa trái phép.
2. Xác minh không đọc được hàng hoặc cột ngoài phạm vi quyền.
3. Xác minh dynamic SQL không nhận fragment từ input.
4. Xác minh procedure không nâng quyền bất ngờ hoặc truy cập schema không tin cậy.
5. Xác minh số hàng và thời gian thực thi không vượt hạn mức hợp đồng.
6. Xác minh error/log không tiết lộ SQL text nhạy cảm, credential hay PII.

Với trường hợp hợp lệ, kiểm tra kết quả trả về chính xác ngay cả khi input chứa dấu nháy, Unicode và ký tự đặc biệt. **Chặn mọi ký tự lạ** không phải bằng chứng đã chống injection đúng cách.

### 13.4. Kiểm tra cả đường gọi từ client

Nếu API dùng JDBC, Node.js driver, Hibernate/JPA hoặc một connector khác, test cần kiểm tra tham số thực sự được bind qua API của driver. Với JDBC, ưu tiên **CallableStatement** có placeholder và setter có kiểu, không tạo **CALL** bằng string concatenation. Với Node.js, dùng binding của database driver; với ORM, kiểm tra các đường gọi raw SQL riêng.

Bên trong database, integration test với role quyền thấp và dữ liệu đa tenant cho thấy rõ tác động phân quyền hơn là chỉ đọc source code procedure.

## 14. Checklist review procedure

- [ ] Tất cả argument có contract về kiểu, NULL, enum, range, độ dài, precision/scale và đơn vị.
- [ ] Validation ở API có thể bắt dữ liệu sai trước khi driver ép kiểu/cắt ngắn.
- [ ] Procedure kiểm tra lại các bất biến quan trọng cho mọi đường gọi.
- [ ] Không có phép nối giá trị input vào SQL text được thực thi.
- [ ] Static SQL được ưu tiên khi cấu trúc không cần thay đổi.
- [ ] Dynamic SQL dùng **EXECUTE ... USING**, **sp_executesql** hoặc cơ chế bind phù hợp.
- [ ] Tên cột/bảng, toán tử, sort direction, JOIN và function đến từ enum/allowlist của server.
- [ ] Identifier quoting được dùng đúng nhưng không thay thế authorization.
- [ ] Identity, tenant, owner và quyền thao tác được xác lập từ nguồn đáng tin cậy.
- [ ] Đã xét **SECURITY DEFINER/INVOKER**, EXECUTE AS, schema/search_path và quyền database.
- [ ] JSON/array/TVP được kiểm tra cấu trúc, số phần tử, field/operator và độ phức tạp.
- [ ] Những lệnh UPDATE/DELETE dùng WHERE đầy đủ, kiểm tra số hàng và transaction.
- [ ] Database constraint, timeout, quota và role quyền tối thiểu được thiết kế phù hợp.
- [ ] Saved argument/filter từ database hay queue được revalidate tại nơi sử dụng.
- [ ] Có test boundary, injection, cross-tenant, concurrent update và quyền thực thi.

## 15. Câu hỏi tự đánh giá

**Câu 1.** Ứng dụng gọi stored procedure qua API có bind parameter. Procedure lại ghép một tham số vào dynamic SQL. Hệ thống có an toàn khỏi SQL injection không?

**Trả lời:** Không. Binding ở đường gọi chỉ bảo vệ cú pháp lời gọi procedure. Bên trong procedure, dynamic SQL vẫn phải sử dụng cơ chế bind như **EXECUTE ... USING** hoặc **sp_executesql** và không nối giá trị vào SQL text.

**Câu 2.** Tham số **maxRows** là integer. Vì sao procedure vẫn phải kiểm tra 1–100?

**Trả lời:** Kiểu integer không cấm số âm, 0 hoặc số cực lớn. Range limit kiểm soát hợp đồng và tài nguyên, trong khi parameter binding giải quyết ranh giới cú pháp.

**Câu 3.** Procedure nhận **sort = "price_low"** và dùng map tới tên cột **price_cents**, sau đó quote identifier. Vì sao vẫn cần map allowlist?

**Trả lời:** Identifier quoting chỉ bảo vệ ngữ pháp identifier. Allowlist quyết định user được phép chọn cột nào và phép sắp xếp nào. Truyền trực tiếp tên cột tự do có thể làm lộ thông tin hoặc tạo truy vấn nặng.

**Câu 4.** Một tham số **nvarchar(40)** trong SQL Server được truyền giá trị dài hơn 40 ký tự. Tại sao chỉ validate trong procedure chưa chắc đủ?

**Trả lời:** Giá trị có thể đã bị chuyển đổi/cắt ngắn trước khi body procedure nhận được, tùy driver và quy tắc database. Cần kiểm tra độ dài gốc ở API và thống nhất loại/size binding; procedure kiểm tra tiếp những gì nó thực nhận.

**Câu 5.** Procedure có điều kiện tenant chính xác và dùng prepared statement, nhưng chạy **SECURITY DEFINER** với quyền rộng. Có phải không còn rủi ro?

**Trả lời:** Vẫn có rủi ro nếu quyền EXECUTE, search_path, object lookup hoặc các đường thao tác khác cho phép dùng quyền của owner ngoài chính sách. Phải thiết kế quyền tối thiểu, đối tượng đáng tin cậy và kiểm thử với role ít quyền.

**Câu 6.** Tại sao procedure kiểm tra tồn kho còn 5, rồi cập nhật giảm 4 có thể sai khi hai request chạy đồng thời?

**Trả lời:** Hai transaction có thể cùng thấy giá trị cũ rồi cập nhật theo logic không được đồng bộ. Cần điều kiện cập nhật nguyên tử, transaction/isolation hoặc khóa/optimistic concurrency thích hợp, cùng database constraint.

**Câu 7.** Procedure nhận JSON với field **whereSql** từ saved report rồi chèn vào câu SQL động. Bản ghi đã được lưu bằng prepared statement. Có an toàn không?

**Trả lời:** Không. Đây có thể là second-order SQL injection. Dữ liệu lưu trước vẫn phải được kiểm tra lại và chuyển thành query theo enum/DSL hạn chế thay vì thực thi fragment.

**Câu 8.** Một procedure bind an toàn giá trị email, nhưng có thể được gọi bởi bất kỳ user nào để tìm email của mọi tenant. Có lỗi gì?

**Trả lời:** Truy vấn có thể không mắc SQL injection nhưng vi phạm authorization. Cần kiểm tra quyền truy cập bản ghi và ràng buộc tenant/owner, không dựa vào việc giá trị được bind để suy ra quyền.

## Kết luận

**Validate procedure argument là kiểm tra hợp đồng dữ liệu và quyền tại một ranh giới thực thi quan trọng của database.** Procedure an toàn cần kiểm tra NULL, kiểu, range, cấu trúc và ngữ nghĩa; tách giá trị khỏi SQL text bằng bind; map mọi lựa chọn identifier/toán tử qua allowlist; và duy trì quyền tối thiểu, transaction, constraint và giới hạn tài nguyên. Stored procedure giúp đóng gói logic nhưng **không tự miễn nhiễm injection**. Cả lời gọi từ ứng dụng lẫn SQL bên trong procedure phải được thiết kế và kiểm thử theo đúng ngữ cảnh.
