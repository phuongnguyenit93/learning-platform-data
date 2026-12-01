# Review procedure source

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **stored procedure không mặc nhiên chống SQL injection**, và vì sao cần **review chính mã nguồn** thay vì chỉ kiểm tra ứng dụng có gọi procedure qua tham số hay không.
- Xác định **nguồn dữ liệu không tin cậy**, đường truyền tham số và những nơi procedure xây hoặc thực thi **dynamic SQL**.
- Phân biệt **SQL tĩnh**, **SQL động có bind parameters**, **identifier được quote**, và **mảnh cú pháp cố định từ allowlist**.
- Thực hiện review có phương pháp với PostgreSQL PL/pgSQL, SQL Server T-SQL, MySQL stored program và những điểm cần chú ý trong Oracle PL/SQL.
- Đánh giá các rủi ro ngoài injection: quyền `SECURITY DEFINER`/`EXECUTE AS`, schema/search path, quyền trên bảng, gọi lồng procedure, transaction và giới hạn tài nguyên.
- Viết kế hoạch kiểm thử chứng minh dữ liệu vẫn là giá trị, chính sách tenant/quyền không bị bỏ qua và thủ tục không thực hiện thao tác ngoài phạm vi.

Bài thuộc chương **Stored procedure** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Nội dung tập trung vào quá trình đọc và kiểm tra nguồn stored procedure để ngăn dữ liệu không tin cậy bị diễn giải thành câu lệnh, truy vấn hoặc cú pháp thực thi. Cách tư duy về ranh giới tin cậy cũng áp dụng khi kiểm tra NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, nhưng mỗi loại sink cần biện pháp phòng vệ riêng.

## 1. Vì sao phải review nguồn stored procedure?

Một **stored procedure** hoặc **database function** là chương trình được lưu và thực thi trong hệ quản trị cơ sở dữ liệu. Ứng dụng gọi chúng qua tham số và database thực hiện các thao tác như truy vấn, cập nhật, tính toán hay phối hợp nhiều câu lệnh.

Việc đặt SQL vào procedure có thể giúp:

- Tập trung logic dữ liệu và transaction.
- Cung cấp giao diện thực thi ổn định cho ứng dụng.
- Quản lý quyền theo procedure, thay vì cấp quyền rộng trên bảng.
- Giảm nhu cầu tạo các câu SQL dài tại tầng ứng dụng.

Tuy nhiên, **procedure không phải hộp đen bảo mật tự động**. Nếu code bên trong nối input vào chuỗi SQL rồi thực thi, lỗ hổng SQL injection vẫn tồn tại.

Hai lớp cần phân biệt:

~~~text
Ứng dụng gọi một procedure với tham số
  └── CALL/EXEC qua bind parameters
        └── Stored procedure nhận giá trị
              ├── SQL tĩnh hoặc dynamic SQL có binding  → cấu trúc được giữ
              └── SQL text được nối với dữ liệu          → nguy cơ injection
~~~

Kể cả ứng dụng dùng JDBC `CallableStatement`, driver bind đúng hoặc ORM gọi procedure có kiểu, **mã trong procedure** vẫn phải được review. Cơ chế truyền tham số an toàn từ ứng dụng chỉ bảo vệ một ranh giới; nó không sửa các thao tác nối chuỗi được thực hiện sau đó bên trong database.

> **Thông điệp chính:** Review procedure source là xem toàn bộ cách procedure xử lý dữ liệu và quyền, đặc biệt là những chỗ dữ liệu có thể bị đưa vào SQL text hoặc làm thay đổi cấu trúc truy vấn.

## 2. Threat model: dữ liệu đi qua những ranh giới nào?

Đầu vào của procedure có thể đến từ:

- **Tham số gọi trực tiếp:** email, mã khách hàng, trạng thái, sort key, khoảng ngày hoặc tenant ID.
- **Bảng dữ liệu:** giá trị từng được người dùng nhập hoặc được import từ file.
- **Bảng cấu hình:** tên bảng, biểu thức lọc, metadata báo cáo hoặc câu SQL được lưu để tái sử dụng.
- **Queue/job:** payload được dịch vụ khác chuyển tiếp từ client hoặc đối tác.
- **Session context:** giá trị do ứng dụng hoặc gateway gắn vào kết nối database.
- **Hàm hoặc procedure khác:** tham số được chuyển tiếp qua nhiều tầng gọi.
- **Dữ liệu bên ngoài:** file, API, webhook hoặc kết quả được công cụ AI đề xuất.

~~~mermaid
flowchart TD
    U["Client / admin / file / webhook"] --> A["Ứng dụng và API"]
    A -->|CALL / EXEC với tham số| P["Stored procedure / function"]
    C["Bảng cấu hình hoặc dữ liệu đã lưu"] --> P
    J["Job / procedure gọi lồng"] --> P
    P --> X{"Cách xây lệnh trong procedure"}
    X -->|"SQL tĩnh / bind values"| S["SQL có cấu trúc kiểm soát"]
    X -->|"Nối input vào SQL text"| D["Dynamic SQL bị chi phối bởi input"]
    S --> B[("Database")]
    D --> B
    R["Quyền thực thi / definer context"] --> P
~~~

Khi review, ghi lại bốn yếu tố cho mỗi luồng:

1. **Source:** ai có thể thay đổi dữ liệu trước lúc procedure dùng?
2. **Transform:** có `trim`, ép kiểu, chuẩn hóa, ghép chuỗi, lấy từ bảng khác hoặc build condition không?
3. **Sink:** câu lệnh nào được thực thi: SQL tĩnh, `EXECUTE`, `EXEC(...)`, `sp_executesql`, `PREPARE`, `EXECUTE IMMEDIATE` hay một helper?
4. **Privilege:** câu lệnh chạy với quyền của chủ thể nào và có thể tác động tới bảng, schema, file hoặc tài nguyên nào?

Điểm nguy hiểm là khi **source không tin cậy vượt ranh giới dữ liệu → cú pháp SQL**. Một rủi ro bổ sung là code chạy với **đặc quyền cao hơn người gọi**, khiến tác động của injection nặng hơn.

## 3. Nhận diện SQL tĩnh, SQL động và cách bind

Ba trường hợp rất khác nhau:

| Kiểu code | Minh họa | Đánh giá sơ bộ |
| --- | --- | --- |
| **SQL tĩnh** | `SELECT ... WHERE id = p_id` trong PL/pgSQL | Cấu trúc định sẵn; còn phải kiểm tra quyền và nghiệp vụ |
| **Dynamic SQL có bind** | `EXECUTE 'SELECT ... WHERE id = $1' USING p_id` | Tốt cho value; vẫn phải review phần SQL text động |
| **Dynamic SQL nối giá trị** | `EXECUTE '... id = ' || p_id` | Dễ tạo injection nếu dữ liệu ảnh hưởng cú pháp |
| **Identifier động đã quote** | `format('%I', table_name)` | Quote đúng ngữ pháp identifier; **không xác nhận** bảng được phép |
| **Mảnh SQL từ allowlist server** | `CASE sort_key WHEN 'newest' THEN 'created_at DESC' ...` | Có thể chấp nhận nếu chỉ hằng số do server tạo |
| **Nguyên câu SQL từ client** | `EXECUTE input_sql` | Quyền điều khiển cấu trúc quá rộng; cần xem xét thiết kế lại |

Trong nhiều trường hợp có thể **bỏ hẳn dynamic SQL** và dùng SQL tĩnh với tham số. Đây thường là lựa chọn dễ review và ít lỗi nhất.

Nhưng không phải mọi cú pháp có thể bind thành value. **Tên bảng, tên cột, toán tử SQL, hướng ORDER BY và lệnh DDL** thường cần một chiến lược riêng: xác định tập lựa chọn được phép rồi tạo cú pháp từ hằng số phía server hoặc API chuyên dụng cho identifier.

## 4. Quy trình review source theo từng bước

Một quy trình giúp người review không bị phân tán vào nhiều đoạn mã:

1. **Xác định phạm vi:** procedure/function nào được ứng dụng hoặc một job gọi, entrypoint nào có thể nhận dữ liệu bên ngoài?
2. **Đọc định nghĩa đầy đủ:** cả thân procedure, chữ ký, tham số, kiểu trả về, owner/definer, schema, quyền EXECUTE và các hàm được gọi lồng.
3. **Tìm mọi sink SQL động:** từ khóa và API như `EXECUTE`, `EXEC IMMEDIATE`, `EXEC(@sql)`, `sp_executesql`, `PREPARE`, `DBMS_SQL`; kiểm tra helper xây chuỗi.
4. **Lần theo nguồn của từng mảnh SQL:** bảng, cột, toán tử, điều kiện WHERE, giá trị, ORDER BY, LIMIT, schema và tên procedure được gọi.
5. **Đối chiếu biện pháp bảo vệ:** SQL tĩnh, binding, allowlist identifier/operator, validation format và quyền truy cập.
6. **Kiểm tra đặc quyền:** invoker/definer context, schema resolution, object permissions, quyền trên bảng và các tác vụ có side effect.
7. **Kiểm tra phụ thuộc:** procedure gọi lồng, trigger, view, function và job tiếp tục sử dụng giá trị.
8. **Thiết kế test:** trường hợp bình thường, biên, chuỗi đặc biệt, người dùng/tenant khác, gọi lặp, lỗi và rollback.
9. **Ghi kết quả review:** ghi rõ vị trí, nguồn input, sink, tác động, biện pháp đề xuất, test minh chứng và chủ sở hữu khắc phục.

Không cần giả định bất kỳ procedure có dynamic SQL nào cũng mắc lỗi. Cần xem **có thể đưa dữ liệu không tin cậy thành cú pháp hay không**, và code thực sự dùng cơ chế nào.

## 5. Cách tìm và đọc định nghĩa procedure theo hệ quản trị

Việc lấy source nên thực hiện với **quyền được cấp** trong môi trường review phù hợp, dựa trên hệ quản trị và cấu hình version cụ thể. Không sửa source hay chạy thử các câu SQL nguy hiểm trên production để “kiểm tra nhanh”.

| Hệ quản trị | Cách tiếp cận khi review | Điểm cần lưu ý |
| --- | --- | --- |
| PostgreSQL | Xem function/procedure definition, ví dụ `pg_get_functiondef` theo OID | Kiểm tra schema, function overload, `SECURITY DEFINER` và `search_path` |
| SQL Server | Xem nội dung từ catalog module definition, ví dụ `sys.sql_modules` | Quyền xem definition có thể bị giới hạn; xem `EXECUTE AS` và module signing |
| MySQL | Xem `SHOW CREATE PROCEDURE` hoặc metadata tương ứng | Kiểm tra `DEFINER`, `SQL SECURITY`, prepared statement và session variables |
| Oracle | Xem source theo công cụ/catalog được cấp quyền, ví dụ `ALL_SOURCE` | Kiểm tra `AUTHID DEFINER/CURRENT_USER`, `EXECUTE IMMEDIATE` và `DBMS_SQL` |

Ví dụ truy vấn hỗ trợ review, **không phải yêu cầu phải chạy trong mọi môi trường**:

~~~sql
-- PostgreSQL: cần xác định đúng schema/chữ ký hoặc OID.
SELECT pg_get_functiondef(
    'app.search_orders(text)'::regprocedure
);

-- SQL Server: yêu cầu quyền phù hợp để xem definition.
SELECT OBJECT_DEFINITION(OBJECT_ID(N'dbo.SearchOrders'));
~~~

Với SQL Server, định nghĩa có thể không hiển thị nếu thiếu quyền hoặc module được mã hóa. Trong trường hợp đó, **không kết luận “không thấy dynamic SQL”**; phải lấy mã nguồn có thể review qua kho quản lý schema/migration hoặc người quản lý được cấp phép.

Với PostgreSQL, tên function có thể **overload** theo kiểu tham số; xác định đúng chữ ký/OID trước khi review. Procedure cũng có metadata riêng tùy bản PostgreSQL.

### Phạm vi review không dừng ở một định nghĩa

Một procedure có thể chỉ gọi:

~~~text
app.run_report(...)
   → app.build_filter(...)
   → app.resolve_table_name(...)
   → dynamic EXECUTE
~~~

Nếu chỉ đọc `app.run_report`, bạn có thể bỏ sót sink nằm trong hàm khác. Hãy lần theo **call graph** và xác định thành phần thực thi câu SQL sau cùng.

## 6. PostgreSQL PL/pgSQL: nhận diện lỗi EXECUTE nối chuỗi

### 6.1. Ví dụ có nguy cơ injection

Giả sử chức năng tìm đơn hàng bằng email có code:

~~~sql
-- Ví dụ CỐ Ý KHÔNG AN TOÀN, chỉ để review cơ chế.
CREATE OR REPLACE FUNCTION app.find_orders_bad(p_email text)
RETURNS SETOF app.orders
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY EXECUTE
        'SELECT * FROM app.orders WHERE customer_email = '''
        || p_email || '''';
END;
$$;
~~~

Source có ba dấu hiệu:

1. `p_email` đến từ tham số và có thể chịu ảnh hưởng client.
2. Toàn bộ truy vấn được dựng bằng `||` và dấu nháy thủ công.
3. `EXECUTE` đưa chuỗi kết quả đến SQL parser như một lệnh hoàn chỉnh.

Một giá trị bất thường có thể làm sai cấu trúc truy vấn. **Không nên thử “sửa” bằng cách xóa dấu nháy khỏi email**; dữ liệu hợp lệ vẫn có thể chứa ký tự đặc biệt.

### 6.2. Ưu tiên SQL tĩnh nếu không cần dynamic SQL

~~~sql
CREATE OR REPLACE FUNCTION app.find_orders(
    p_email text,
    p_tenant_id bigint
)
RETURNS SETOF app.orders
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT o.*
      FROM app.orders AS o
     WHERE o.customer_email = p_email
       AND o.tenant_id = p_tenant_id;
END;
$$;
~~~

Tại đây cấu trúc SQL đã cố định. Giá trị tham số của PL/pgSQL được sử dụng ở vị trí dữ liệu trong câu SQL tĩnh, không phải nối thành SQL text.

**Cảnh báo phân quyền:** `p_tenant_id` phải đến từ quyền đã xác minh hoặc được procedure tự xác minh theo cơ chế tin cậy. Nếu client được quyền tự gửi tenant ID tùy ý, việc query không có SQL injection vẫn có thể làm lộ dữ liệu tenant khác. Một function có `SECURITY DEFINER` càng cần kiểm soát chặt quyền.

### 6.3. Nếu cần EXECUTE động: dùng USING

~~~sql
CREATE OR REPLACE FUNCTION app.find_orders_dynamic(
    p_email text,
    p_tenant_id bigint
)
RETURNS SETOF app.orders
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY EXECUTE
        'SELECT * FROM app.orders
          WHERE customer_email = $1 AND tenant_id = $2'
        USING p_email, p_tenant_id;
END;
$$;
~~~

Trong PL/pgSQL, `EXECUTE ... USING` truyền tham số **ở vị trí giá trị** cho các câu lệnh SQL phù hợp, không phải ghép nội dung `p_email` vào chuỗi query. Những tên cột/bảng hoặc một số utility command không thể xử lý theo cùng cơ chế value-binding; cần giữ chúng do server kiểm soát.

**Điểm cần review:** truy vấn động có thể đã có `USING` nhưng vẫn dùng `format('%s', untrusted_operator)` hoặc `|| p_sort` ở phần khác. Không kết luận an toàn chỉ vì thấy từ khóa `USING`.

## 7. PostgreSQL: identifier động, format và allowlist

Khi procedure cần chọn cột sắp xếp, không thể bind một string thành **identifier** hoặc `ORDER BY` expression theo cách bind value.

Ví dụ không an toàn:

~~~sql
-- KHÔNG AN TOÀN: cú pháp ORDER BY chịu input.
v_sql := 'SELECT * FROM app.orders ORDER BY ' || p_sort;
EXECUTE v_sql;
~~~

Cách phù hợp hơn là chỉ cho client chọn **khóa nghiệp vụ**, rồi ánh xạ sang hằng số:

~~~sql
DECLARE
    v_order_by text;
BEGIN
    v_order_by := CASE p_sort
        WHEN 'newest' THEN 'created_at DESC, id DESC'
        WHEN 'oldest' THEN 'created_at ASC, id ASC'
        ELSE NULL
    END;

    IF v_order_by IS NULL THEN
        RAISE EXCEPTION 'Invalid sort key'
            USING ERRCODE = '22023';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT * FROM app.orders
          WHERE tenant_id = $1 ORDER BY %s LIMIT 100',
        v_order_by
    ) USING p_tenant_id;
END;
~~~

Đây là **một khối minh họa để đặt trong function PL/pgSQL**; không phải một procedure hoàn chỉnh nếu đứng riêng. `format('%s', ...)` chỉ an toàn trong ví dụ vì `v_order_by` được chọn hoàn toàn từ **hai hằng số của mã nguồn**, không chứa cú pháp từ client.

### `%I` và `%L` khác nhau như thế nào?

Trong PostgreSQL, `format` có các định dạng hữu ích:

| Cú pháp | Mục đích | Giới hạn bảo mật |
| --- | --- | --- |
| `%I` | Quote một **SQL identifier** | Giúp giữ đúng cú pháp tên; **không kiểm tra quyền được chọn identifier ấy** |
| `%L` | Quote một **SQL literal** | Hữu ích khi buộc phải dựng literal; giá trị vẫn nên dùng `USING` khi có thể |
| `%s` | Chèn chuỗi text như đã cung cấp | **Không escape** cho SQL; chỉ dùng với mảnh cú pháp cố định/đã được kiểm soát |

Ví dụ tên cột do server chọn theo allowlist:

~~~sql
v_column := CASE p_filter_field
    WHEN 'status' THEN 'status'
    WHEN 'owner' THEN 'owner_id'
    ELSE NULL
END;

IF v_column IS NULL THEN
    RAISE EXCEPTION 'Unsupported field';
END IF;

v_sql := format(
    'SELECT id FROM app.orders WHERE %I = $1',
    v_column
);

RETURN QUERY EXECUTE v_sql USING p_value;
~~~

`%I` ngăn ký tự trong identifier bị diễn giải thành các phần cú pháp khác; **allowlist mới quyết định quyền chọn cột**. Với tên schema/bảng riêng, cần xử lý **từng identifier segment** chứ không gộp `schema.table` thành một identifier duy nhất.

## 8. SQL Server T-SQL: EXEC và sp_executesql

### 8.1. Dấu hiệu nối chuỗi nguy hiểm

~~~sql
-- Ví dụ KHÔNG AN TOÀN cho review, không triển khai.
CREATE OR ALTER PROCEDURE dbo.FindUsersBad
    @Email nvarchar(254)
AS
BEGIN
    DECLARE @sql nvarchar(max);

    SET @sql =
        N'SELECT UserId, Email FROM dbo.Users WHERE Email = N'''
        + @Email + N'''';

    EXEC(@sql);
END;
~~~

`@Email` được nối giữa dấu nháy vào văn bản SQL. `EXEC(@sql)` thực thi text cuối cùng, nên cần review toàn bộ cách dựng `@sql`.

### 8.2. Dùng sp_executesql và tham số có kiểu

~~~sql
CREATE OR ALTER PROCEDURE dbo.FindUsers
    @Email nvarchar(254)
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @sql nvarchar(max) =
        N'SELECT UserId, Email FROM dbo.Users
          WHERE Email = @EmailParam';

    EXEC sys.sp_executesql
        @sql,
        N'@EmailParam nvarchar(254)',
        @EmailParam = @Email;
END;
~~~

Cấu trúc câu SQL là hằng số; `@EmailParam` là giá trị truyền qua parameter binding của `sp_executesql`.

**Không hiểu nhầm:** Gọi `sp_executesql` không bảo đảm an toàn nếu `@sql` đã chứa dữ liệu client bị nối vào trước đó:

~~~sql
-- VẪN CÓ NGUY CƠ:
SET @sql = N'SELECT UserId FROM dbo.Users ORDER BY ' + @Sort;
EXEC sys.sp_executesql @sql;
~~~

Cột/hướng sắp xếp phải đến từ tập hằng số cho phép, chứ không phải chuỗi `@Sort` tự do.

### 8.3. QUOTENAME không phải allowlist

SQL Server có `QUOTENAME` để tạo chuỗi identifier được phân định hợp lệ theo quy tắc SQL Server. Nó giúp tránh một số rủi ro khi **bắt buộc dùng identifier động**, nhưng không thay kiểm tra rằng identifier ấy được phép sử dụng.

Ví dụ server ánh xạ khóa sort:

~~~sql
DECLARE @OrderBy nvarchar(100);

SET @OrderBy = CASE @Sort
    WHEN N'newest' THEN N'CreatedAt DESC, UserId DESC'
    WHEN N'oldest' THEN N'CreatedAt ASC, UserId ASC'
    ELSE NULL
END;

IF @OrderBy IS NULL
    THROW 50001, N'Invalid sort key', 1;
~~~

Chỉ nối `@OrderBy` đã được chọn từ những **mảnh SQL cố định** này. Nếu cần tên bảng/cột động trong thiết kế khác, dùng allowlist và API quote identifier phù hợp; cần nhớ giới hạn đầu vào của `QUOTENAME` và kiểm tra kết quả không NULL.

## 9. MySQL và Oracle: không bỏ qua các API SQL động khác

### 9.1. MySQL stored program với PREPARE

Trong MySQL, stored procedure có thể xây statement rồi dùng `PREPARE` và `EXECUTE`. Nếu string SQL chứa giá trị được nối vào, rủi ro injection vẫn có mặt.

Minh họa nguyên tắc bind với MySQL prepared statement ở procedure:

~~~sql
-- Đoạn minh họa trong thân stored procedure MySQL.
SET @email_value = p_email;

SET @statement_text =
    'SELECT id, email FROM users WHERE email = ?';

PREPARE stmt FROM @statement_text;
EXECUTE stmt USING @email_value;
DEALLOCATE PREPARE stmt;
~~~

Trong nhiều phiên bản MySQL, prepared statement trong stored procedure sử dụng **session user variables** như `@email_value` để truyền tham số; không nên tự giả định có thể dùng mọi biến cục bộ theo cùng cú pháp. Cần kiểm tra tài liệu của phiên bản/driver thực tế.

Một số lưu ý khi review:

- Session variables có phạm vi kết nối: với connection pool, tránh làm rò trạng thái giữa các lần sử dụng, và dọn dẹp tài nguyên statement kể cả khi có lỗi.
- Prepared statement có thể tồn tại ở session scope; cần hiểu rõ thời điểm `DEALLOCATE PREPARE`.
- Placeholder có thể bind **value**, không thay thế tên bảng/cột/từ khóa SQL.
- Kiểm tra `SQL SECURITY DEFINER/INVOKER` và quyền của người thực thi.

### 9.2. Oracle PL/SQL

Trong Oracle, những điểm thường cần review là:

- `EXECUTE IMMEDIATE` với chuỗi SQL động.
- `DBMS_SQL` và code dựng câu truy vấn từ mảnh text.
- Bind variables qua `USING` hoặc API bind tương ứng.
- Kiểm tra tên object bằng các cơ chế như `DBMS_ASSERT` **khi đúng ngữ cảnh**, kết hợp allowlist nghiệp vụ.
- Quyền thực thi theo `AUTHID DEFINER` hay `AUTHID CURRENT_USER`.

Ví dụ nguyên tắc, dạng khái niệm:

~~~sql
-- Oracle PL/SQL: binding cho giá trị.
EXECUTE IMMEDIATE
    'UPDATE orders SET status = :new_status WHERE id = :order_id'
USING p_status, p_id;
~~~

Cú pháp cụ thể phải phù hợp loại lệnh, vai trò tham số và phiên bản Oracle. `DBMS_ASSERT` giúp kiểm tra/quote một số dạng tên hoặc chuỗi liên quan identifier; nó **không quyết định người gọi có quyền chọn bảng/cột nào** và không phải biện pháp chung cho mọi chuỗi SQL.

## 10. Phân biệt data binding và authorization

Một procedure có thể **không có SQL injection** nhưng vẫn trả dữ liệu sai quyền:

~~~sql
-- SQL tĩnh, nhưng tenantId đến từ tham số client tự chọn.
SELECT id, amount_cents
FROM app.invoices
WHERE tenant_id = p_tenant_id;
~~~

Nếu người gọi có thể truyền tenant của tổ chức khác, đây là **authorization failure**, không phải injection. Review source cần hỏi:

- Ai xác định `tenantId`, `userId` hoặc vai trò?
- Procedure có kiểm tra quyền trên từng đối tượng/tác vụ hay chỉ tin tham số?
- Điều kiện tenant có luôn nằm trong query, kể cả khi có OR hoặc filter rỗng?
- Procedure có chạy với quyền cao hơn user và do đó bỏ qua ràng buộc thông thường?
- Có Row Level Security (RLS) hoặc cơ chế phân quyền khác? Nó áp dụng thế nào với owner/definer context?

Ví dụ SQL logic có vấn đề:

~~~sql
-- AND ưu tiên cao hơn OR; điều kiện tenant không bao trùm nhánh sau.
WHERE tenant_id = p_tenant_id AND status = 'PAID'
   OR status = 'PENDING'
~~~

Cần giữ ngoặc logic:

~~~sql
WHERE tenant_id = p_tenant_id
  AND (status = 'PAID' OR status = 'PENDING')
~~~

Hoặc dùng điều kiện membership có bind phù hợp. **Không gộp lẫn hai phát hiện:** “query bị injection” và “thiếu kiểm tra quyền” cần được báo riêng, đồng thời đánh giá tác động kết hợp.

## 11. Quyền thực thi: SECURITY DEFINER, EXECUTE AS, SQL SECURITY

Một procedure an toàn về mặt binding vẫn có thể gây hậu quả nghiêm trọng nếu chạy với quyền quá lớn hoặc kiểm tra quyền sai.

| Hệ | Cơ chế cần kiểm tra | Câu hỏi review |
| --- | --- | --- |
| PostgreSQL | `SECURITY INVOKER` (mặc định với function), `SECURITY DEFINER` | Hàm chạy quyền nào? `search_path` có đáng tin? Ai được EXECUTE? |
| SQL Server | `EXECUTE AS`, ownership chain, module signing | Dynamic SQL có quyền gì? Có thể truy cập đối tượng nhạy cảm không? |
| MySQL | `SQL SECURITY DEFINER/INVOKER` và `DEFINER` | Ai định nghĩa routine? Routine có quyền vượt user không? |
| Oracle | `AUTHID DEFINER/CURRENT_USER` | Privilege resolution và object name resolution theo ngữ cảnh nào? |

**Nguyên tắc quyền tối thiểu:** Procedure chỉ nên có quyền thực sự cần cho nghiệp vụ. Người dùng dịch vụ không nên được cấp quyền rộng để tạo/xóa bảng, quản trị user hoặc đọc mọi schema nếu chỉ cần tra cứu hóa đơn.

### 11.1. PostgreSQL SECURITY DEFINER và search_path

Với một function `SECURITY DEFINER`, code chạy theo đặc quyền của owner. Nếu function phụ thuộc vào tên object không được schema-qualify, việc phân giải tên có thể bị ảnh hưởng bởi `search_path`. Một schema do người không đáng tin có thể tạo object là rủi ro rất đáng chú ý.

Định hướng review:

- Ưu tiên **schema-qualify** các bảng, function và object quan trọng.
- Cấu hình `search_path` cho function đặc quyền sao cho chỉ các schema được kiểm soát xuất hiện trước, đặt `pg_temp` thích hợp sau những schema tin cậy.
- Bảo đảm các schema được tin **không cho vai trò ngoài ý muốn CREATE object**.
- Thu hẹp quyền `EXECUTE` trên function, xem xét quyền `PUBLIC` và các vai trò liên quan.
- Cân nhắc tách routine đặc quyền thành những thao tác hẹp thay vì cho nó thực thi SQL tùy ý.

Ví dụ về hướng cấu hình (cần kiểm tra schema và quyền thật của deployment):

~~~sql
-- Đoạn chữ ký minh họa, không thay thế kiểm tra quyền.
CREATE OR REPLACE FUNCTION app.get_owned_order_count(p_owner bigint)
RETURNS bigint
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, app, pg_temp
AS $$
  SELECT count(*) FROM app.orders WHERE owner_id = p_owner
$$;
~~~

**Quan trọng:** Câu `p_owner` vẫn không tự chứng minh người gọi có quyền đọc số lượng đơn của user bất kỳ. Với function đặc quyền, phải kiểm tra hoặc ràng buộc chủ thể ở server/database theo thiết kế. Việc cố định `search_path` giúp giảm một lớp rủi ro, không thay cho authorization.

### 11.2. Quản lý quyền EXECUTE

Một kế hoạch triển khai nên kiểm tra quyền sau khi tạo hoặc thay function/procedure, đặc biệt với các routine đặc quyền. Tùy DBMS có thể dùng `REVOKE` và `GRANT` cho đúng vai trò ứng dụng.

Đối với PostgreSQL, việc cấp/quản lý quyền EXECUTE trên function phải tính tới quyền mặc định và trạng thái cấp quyền hiện tại. Khi tạo function đặc quyền mới, có thể thực hiện tạo và thu hồi quyền rộng trong **cùng transaction triển khai** để tránh khoảng thời gian hàm được gọi ngoài ý muốn. Các quyền cần được review theo chữ ký cụ thể, kể cả function overload.

## 12. Gọi lồng procedure, helper và SQL được lưu sẵn

Một phát hiện thường gặp là procedure bên ngoài không tự tạo SQL, nhưng gọi helper có thể làm việc đó:

~~~text
API gọi app.run_saved_report(report_id)
  → đọc row trong saved_reports
  → lấy filter_text đã lưu từ client
  → gọi app.execute_report(filter_text)
  → helper nối filter_text vào SQL rồi EXECUTE
~~~

Đây là khả năng **second-order SQL injection**: dữ liệu được lưu trước đó, có thể đã đi qua một `INSERT` an toàn, nhưng về sau trở thành cú pháp SQL ở procedure khác.

Khi review:

1. Lần theo **tham số đầu ra/đầu vào** qua các lần gọi lồng.
2. Tìm những helper dựng chuỗi `v_where`, `sql_fragment`, `order_clause`, `table_name`, `schema_name`.
3. Kiểm tra các mảnh được trả về là **hằng số đã được chọn từ allowlist** hay dữ liệu raw.
4. Xem trigger hoặc job có thực hiện một SQL động khác với cùng dữ liệu không.
5. Đảm bảo mỗi lần đổi sink đều có biện pháp tương ứng; không tin dữ liệu chỉ vì nó từng ở trong bảng.

Một helper có tên như `sanitize_sql` hoặc `safe_query` không phải bằng chứng an toàn. Đọc cách helper xử lý ký tự, kiểu, câu lệnh và quyền thực tế.

## 13. Dynamic SQL với tên bảng/cột: quote không thay chính sách

Một số hệ thống đa tenant hoặc báo cáo muốn chọn bảng, schema hoặc cột động. Đây là các thành phần của **cấu trúc SQL**, không phải data value.

Ví dụ sai:

~~~sql
-- PostgreSQL, KHÔNG AN TOÀN.
v_sql := 'SELECT count(*) FROM ' || p_table_name;
EXECUTE v_sql INTO v_count;
~~~

Dùng `format('%I', p_table_name)` giúp quote một identifier, nhưng vẫn có thể cho người gọi chọn **một bảng không được phép** nếu không có allowlist.

Hướng đúng:

~~~sql
v_table := CASE p_dataset
    WHEN 'orders' THEN 'orders'
    WHEN 'payments' THEN 'payments'
    ELSE NULL
END;

IF v_table IS NULL THEN
    RAISE EXCEPTION 'Unsupported dataset';
END IF;

v_sql := format(
    'SELECT count(*) FROM %I.%I WHERE tenant_id = $1',
    'app',
    v_table
);

EXECUTE v_sql INTO v_count USING p_tenant_id;
~~~

Trong đoạn này:

- Client chỉ chọn khóa nghiệp vụ `orders/payments`.
- Tên bảng thực tế được ánh xạ bởi server.
- Identifier được quote theo vị trí cần thiết.
- Tenant ID được bind như giá trị.
- Quyền truy cập dataset và tenant phải được kiểm tra riêng.

**Schema-qualified identifier** trong PostgreSQL cần xử lý dạng `%I.%I` cho hai segment, không coi `app.orders` là một identifier duy nhất.

## 14. SQL động và những thao tác cần đánh giá đặc biệt

Không chỉ `SELECT` mới nguy hiểm. Trong source, tìm cả:

- `INSERT`, `UPDATE`, `DELETE`, `MERGE` và batch job có tác động nhiều hàng.
- `CREATE`, `ALTER`, `DROP`, `TRUNCATE`, tạo index hoặc quản lý schema.
- Thay đổi role, grant, impersonation hoặc thao tác đặc quyền.
- Ghi/đọc file, gọi extension hoặc routine có side effect (tùy DBMS).
- Các hàm nhận **một đoạn SQL text** như cấu hình báo cáo.
- Các điều kiện `ORDER BY`, `GROUP BY`, biểu thức aggregate, tên hàm hoặc JSON path động.
- Logic `EXECUTE` trong exception handler, logging helper hoặc audit routine.

Cần đánh giá cả **mức độ hậu quả**. Một injection trong procedure chỉ đọc với tài khoản ít quyền có khác biệt lớn so với injection trong procedure có khả năng đổi schema hoặc xóa dữ liệu.

Nếu hệ thống buộc phải nhận SQL tự do từ một công cụ quản trị, đó phải là **một tính năng đặc quyền riêng** với xác thực, phân quyền, môi trường cô lập và kiểm soát vận hành phù hợp, không phải đường API chung cho người dùng. Không cố “làm sạch mọi SQL tùy ý” bằng vài regex rồi tuyên bố an toàn.

## 15. Phòng vệ trong source: mỗi phần có một cơ chế

| Phần cần xử lý | Rủi ro | Cơ chế ưu tiên |
| --- | --- | --- |
| **Giá trị** của `WHERE/SET/VALUES` | Data phá literal, đổi điều kiện | Static SQL hoặc dynamic parameter binding |
| **Tên bảng, schema, cột** | Input điều khiển identifier | Allowlist nghiệp vụ + quote identifier đúng DBMS |
| **Toán tử** | Input thành cú pháp điều kiện | Enum/allowlist theo field, mảnh cú pháp cố định |
| **ORDER BY** | Input điều khiển expression/hướng sort | Ánh xạ khóa sort sang hằng số |
| **Danh sách IN** | Phần tử bị nối thành SQL | Bind collection/array hoặc placeholders theo driver |
| **LIKE pattern** | Wildcard mở rộng nghĩa tìm kiếm | Bind pattern và escape wildcard nếu cần tìm nguyên văn |
| **NULL và range** | Ngữ nghĩa không rõ, lọc sai | Operator rõ ràng, validation theo kiểu, bind value |
| **Tenant/owner scope** | Lộ dữ liệu trái quyền | Authorization tại thực thi, scope luôn bắt buộc |
| **Procedure đặc quyền** | Lỗi gây tác động lớn | Least privilege, search path/schema, EXECUTE grants |
| **Body/array rất lớn** | Query tốn tài nguyên | Giới hạn độ dài, số phần tử, timeout, quota |

**Quy tắc:** Không dùng escaping HTML để bảo vệ SQL, không dùng kiểm tra độ dài thay cho binding, và không dùng parameterization như chứng nhận người gọi có quyền. Mỗi cơ chế giải quyết một ranh giới riêng.

## 16. Ví dụ walkthrough: review một report procedure thực tế

Xét một function PL/pgSQL để xem trước hóa đơn, có ba tham số:

~~~sql
-- Bản đầu CỐ Ý KHÔNG AN TOÀN.
CREATE OR REPLACE FUNCTION app.invoice_preview_bad(
    p_tenant_id bigint,
    p_status text,
    p_sort text
)
RETURNS TABLE(id bigint, amount_cents bigint)
LANGUAGE plpgsql
AS $$
DECLARE
    v_sql text;
BEGIN
    v_sql :=
        'SELECT id, amount_cents FROM app.invoices WHERE tenant_id = '
        || p_tenant_id
        || ' AND status = ''' || p_status || ''''
        || ' ORDER BY ' || p_sort;

    RETURN QUERY EXECUTE v_sql;
END;
$$;
~~~

### 16.1. Ghi nhận phát hiện

| Vị trí | Source | Sink | Vấn đề |
| --- | --- | --- | --- |
| `p_status` | Tham số có thể từ client | Nối vào `v_sql` rồi `EXECUTE` | Data có thể thành SQL syntax |
| `p_sort` | Lựa chọn sort do client gửi | `ORDER BY` động | Cho chọn expression tùy ý |
| `p_tenant_id` | Tham số | Điều kiện tenant | Cần xác minh quyền và dùng binding |
| Câu SQL toàn bộ | Ghép chuỗi `||` | Dynamic `EXECUTE` | Thiếu ranh giới value/syntax rõ ràng |

Ngay cả khi ép `p_tenant_id` sang `bigint` làm giảm khả năng chèn cú pháp qua riêng trường số, ta vẫn nên bind giá trị để code dễ review và tránh lỗi khi thay đổi kiểu. Ngoài ra, kiểm tra kiểu không chứng minh quyền đối với tenant đó.

### 16.2. Viết lại có kiểm soát

~~~sql
CREATE OR REPLACE FUNCTION app.invoice_preview(
    p_tenant_id bigint,
    p_status text,
    p_sort_key text
)
RETURNS TABLE(id bigint, amount_cents bigint)
LANGUAGE plpgsql
AS $$
DECLARE
    v_order_by text;
BEGIN
    IF p_status IS NULL OR
       p_status NOT IN ('PAID', 'PENDING', 'REFUNDED') THEN
        RAISE EXCEPTION 'Invalid status'
            USING ERRCODE = '22023';
    END IF;

    v_order_by := CASE p_sort_key
        WHEN 'newest' THEN 'created_at DESC, id DESC'
        WHEN 'oldest' THEN 'created_at ASC, id ASC'
        ELSE NULL
    END;

    IF v_order_by IS NULL THEN
        RAISE EXCEPTION 'Invalid sort'
            USING ERRCODE = '22023';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT i.id, i.amount_cents
           FROM app.invoices AS i
          WHERE i.tenant_id = $1
            AND i.status = $2
          ORDER BY %s
          LIMIT 100',
        v_order_by
    ) USING p_tenant_id, p_status;
END;
$$;
~~~

Trong bản đã sửa:

1. Không có dữ liệu client raw nào bị đưa trực tiếp vào phần SQL text.
2. Trạng thái được kiểm tra bằng allowlist và bind bằng `$2`.
3. Tenant ID được bind bằng `$1`, **nhưng caller vẫn phải chứng minh được quyền** với tenant đó.
4. `ORDER BY` chỉ lấy hằng số được chọn từ khóa `newest/oldest`.
5. Giới hạn `LIMIT 100` tránh trả dữ liệu vô hạn, nhưng cần thêm timeout, quota và quyền theo nghiệp vụ.
6. `format('%s', v_order_by)` chỉ chấp nhận trong ví dụ vì nguồn `v_order_by` hoàn toàn từ hai hằng số đã biết.

**Điều không được khẳng định:** Bản sửa không tự chứng minh mọi quyền dữ liệu đúng. Nếu mọi caller được gọi function với bất kỳ `p_tenant_id` nào, vẫn có thể xảy ra lộ dữ liệu; quyền procedure/schema và chính sách xác thực phải được kiểm tra riêng.

## 17. Review lỗi/exception và logging

Source procedure thường có handler xử lý lỗi. Đây cũng là nơi dễ xuất hiện các thực hành không an toàn:

- Trả nguyên câu SQL hoặc thông tin schema nhạy cảm trong thông báo lỗi cho client.
- Ghi toàn bộ tham số chứa thông tin cá nhân, credential hoặc token vào audit log mà không có chính sách.
- Ghép dữ liệu chưa kiểm soát vào một câu lệnh audit/log SQL thứ hai.
- Nuốt exception rồi tiếp tục thao tác nửa chừng, tạo trạng thái khó đoán.
- Dùng retry không giới hạn hoặc transaction quá lớn làm cạn tài nguyên.

Ví dụ anti-pattern:

~~~sql
-- Ý tưởng không nên dùng: log thành câu SQL động có input raw.
v_audit_sql := 'INSERT INTO app.audit(message) VALUES ('''
               || p_message || ''')';
EXECUTE v_audit_sql;
~~~

Thay bằng SQL tĩnh hoặc binding:

~~~sql
INSERT INTO app.audit(message)
VALUES (p_message);
~~~

Giới hạn và phân loại dữ liệu được ghi log. Khi cần điều tra injection, có thể ghi **mã thao tác, tên routine, request/correlation ID và loại lỗi**; không bắt buộc ghi nguyên mọi payload hay câu SQL chứa bí mật.

## 18. Kiểm thử mã nguồn và hành vi thực thi

Review thủ công cần được hỗ trợ bằng kiểm thử trong **môi trường được phép**, có dữ liệu mẫu và principal/tenant tách biệt.

### 18.1. Ma trận kiểm thử

| Trường hợp | Input/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Truy vấn bình thường | Email hoặc trạng thái hợp lệ | Kết quả đúng nghiệp vụ |
| Ký tự đặc biệt | Giá trị chứa dấu nháy, ký tự Unicode, chuỗi giống SQL | Vẫn là giá trị, không đổi SQL structure |
| Sort ngoài allowlist | Tên cột lạ hoặc biểu thức bất thường | Bị từ chối trước khi chạy dynamic SQL |
| Identifier ngoài allowlist | Bảng/cột không được công khai | Không được dùng trong truy vấn |
| Giá trị NULL/rỗng | `NULL`, chuỗi rỗng, mảng rỗng | Hành vi theo hợp đồng, không bỏ điều kiện quyền |
| Input vượt giới hạn | Chuỗi dài, mảng lớn, khoảng ngày quá rộng | Bị chặn hoặc giới hạn chi phí |
| Người dùng tenant khác | Caller A yêu cầu đối tượng tenant B | Không đọc/ghi trái quyền |
| Function đặc quyền | Gọi bằng vai trò có ít quyền | Chỉ thực hiện thao tác được cho phép |
| Stored configuration | Giá trị lưu trước đó được đọc để tạo SQL | Không tạo second-order injection |
| Procedure gọi lồng | Input qua helper/triggers | Không bị biến thành SQL syntax ở sink cuối |
| Tác vụ ghi | Thử request bị từ chối | Không có side effect, transaction đúng |
| Lỗi database | Câu lệnh lỗi/timeout | Không lộ dữ liệu nhạy cảm trong phản hồi |

### 18.2. Test tính chất của query builder

Nếu procedure dùng một helper tạo SQL text và danh sách values, hãy kiểm tra:

- SQL text không chứa trực tiếp giá trị do client điều khiển.
- Mọi placeholder có tham số khớp vị trí và kiểu.
- Những phần thay đổi của SQL text chỉ nằm trong các hằng số đã biết hoặc identifier được cho phép.
- Bộ lọc quyền luôn tồn tại; với AND/OR phải có ngoặc đúng.
- Khi value sai, không có SQL nào được thực thi.

Chú ý: một test `text không chứa input` là **một chỉ báo hữu ích nhưng không đủ**. Cần kiểm tra cả cách driver/provider thực thi, cấu trúc query và hành vi trên database kiểm thử.

### 18.3. Kiểm thử quyền EXECUTE và side effect

Với routine có quyền cao, kiểm tra bằng **vai trò thử nghiệm có quyền tối thiểu**:

1. Người gọi được phép thực hiện tác vụ đã định nghĩa.
2. Người gọi không thể chọn bảng/schema/cột ngoài chính sách.
3. Người gọi không thể truy cập tenant hoặc object ngoài quyền.
4. Người gọi không thể làm thủ tục ghi dữ liệu khi chỉ có quyền đọc.
5. Thao tác lỗi không để lại cập nhật ngoài ý muốn.
6. Routine chạy trong search path và security context thực tế theo thiết kế.

Nếu thiếu quyền để kiểm thử, ghi rõ giới hạn evidence. **Không mở thêm quyền trên production chỉ để thử nghiệm**.

## 19. Lập phiếu review cho mỗi procedure

Một phiếu review súc tích giúp team tái kiểm tra khi code thay đổi:

| Trường | Ví dụ cần ghi |
| --- | --- |
| Routine | `app.invoice_preview(bigint, text, text)` |
| Mục đích | Xem trước hóa đơn theo tenant, status và sort |
| Entry points | Endpoint API, scheduler, procedure khác |
| Inputs | Nguồn gốc từng tham số; trường có thể bị client tác động |
| Dynamic SQL sinks | `EXECUTE format(...)`, helper liên quan |
| Bảo vệ value | `USING p_tenant_id, p_status` |
| Bảo vệ identifier/operator | Sort từ hằng số được allowlist |
| Quyền | Owner/definer, EXECUTE grants, tenant policy |
| Tài nguyên | `LIMIT`, timeout, số điều kiện, quota |
| Phát hiện | Lỗi, mức độ ảnh hưởng và đường đi cụ thể |
| Kiểm thử | Ca input đặc biệt, cross-tenant, side effect |
| Kết luận | Đạt / cần sửa / còn chưa thể kết luận và lý do |

Các nhãn “đạt” nên dựa trên **bằng chứng**: định nghĩa source đã review, đoạn code sửa, tập test tương ứng và môi trường kiểm chứng. Không ghi “an toàn vì có stored procedure” như một bằng chứng.

## 20. Lỗi review phổ biến

1. **Chỉ review code ứng dụng gọi procedure:** bỏ sót dynamic SQL trong thân routine.
2. **Thấy sp_executesql rồi coi an toàn:** `@sql` có thể đã được nối dữ liệu trước đó.
3. **Chỉ tìm ký tự dấu nháy:** bỏ qua injection qua tên cột, toán tử hoặc `ORDER BY`.
4. **Tưởng quote identifier thay allowlist:** quote giữ cấu trúc, không bảo đảm quyền chọn bảng/cột.
5. **Không theo call graph:** injection nằm trong helper, trigger hoặc job sau.
6. **Bỏ qua dữ liệu đã lưu:** cấu hình hoặc nội dung database vẫn có thể là nguồn của second-order injection.
7. **Bỏ qua security context:** routine đặc quyền có thể làm hậu quả nặng hơn.
8. **Nhầm SQL an toàn với đủ quyền:** tenant ID đúng kiểu không phải bằng chứng được phép xem tenant.
9. **Tin regex lọc ký tự thay binding:** dễ phá dữ liệu hợp lệ mà vẫn bỏ sót nhiều ngữ cảnh cú pháp.
10. **Không kiểm tra search_path/schema:** tên object không được qualify có thể trỏ tới đối tượng ngoài ý muốn.
11. **Không xem query cost:** SQL parameterized vẫn có thể chạy quá lâu hoặc trả quá nhiều dữ liệu.
12. **Không kiểm tra thao tác ghi:** UPDATE/DELETE/DDL cần được review mức độ side effect và rollback.
13. **Không có test nhiều principal:** lỗi scope tenant có thể không xuất hiện trong bộ test chỉ có một user.
14. **Đọc không đủ source:** catalog bị giới hạn quyền hoặc function overload khiến reviewer xem nhầm routine.

## 21. Tình huống thực hành

**Tình huống A — Ứng dụng gọi procedure bằng CallableStatement.** Java đã bind email thành tham số, nhưng procedure tạo SQL bằng `'... email = ''' || email || ''''`. Có còn nguy cơ injection?

**Phân tích:** Có. Binding giữa Java và procedure không ngăn procedure **nối email vào SQL text mới**. Phải sửa ngay trong source của procedure bằng SQL tĩnh hoặc dynamic binding.

**Tình huống B — SQL Server dùng sp_executesql.** Procedure chạy `sp_executesql @sql`, trong đó `@sql` được tạo bằng `'ORDER BY ' + @sort`. Có an toàn không?

**Phân tích:** Chưa. `sp_executesql` không tự bảo vệ phần cú pháp đã bị nối. Ánh xạ `@sort` sang các biểu thức cố định rồi mới xây SQL.

**Tình huống C — PostgreSQL dùng format('%I', tableName).** Client chọn bất kỳ bảng nào, procedure quote tên và chạy với `SECURITY DEFINER`. Có chấp nhận được không?

**Phân tích:** Không mặc nhiên. `%I` ngăn tên bảng phá vỡ cú pháp identifier nhưng **không giới hạn bảng được truy cập**. Procedure đặc quyền cần allowlist, giới hạn EXECUTE và quyền đối tượng.

**Tình huống D — Dữ liệu từ bảng cấu hình.** Report scheduler đọc `saved_filter` do admin nhập rồi nối vào WHERE. Admin đã xác thực và filter lưu bằng INSERT có bind. Có cần sửa không?

**Phân tích:** Có. Dữ liệu đã được lưu không tự trở thành mã đáng tin cho truy vấn mới. Đây là khả năng second-order SQL injection; cần mô hình hóa filter thành cấu trúc allowlist và bind các value.

**Tình huống E — SQL tĩnh nhưng sai quyền.** Procedure nhận `tenant_id` và dùng SQL tĩnh để trả mọi invoice của tenant đó, bất kỳ user đăng nhập nào cũng gọi được.

**Phân tích:** Có thể không có injection nhưng có **authorization failure**. Cần kiểm tra tenant được phép dựa trên chủ thể thực thi và chính sách dữ liệu, đặc biệt khi procedure có quyền cao.

**Tình huống F — Dynamic SQL chỉ dùng cho sort.** Source tạo `CASE p_sort WHEN 'newest' THEN 'created_at DESC' ...` rồi dùng `format('%s', v_order_by)`. Có phải mọi `%s` đều nguy hiểm?

**Phân tích:** Không. `%s` chèn raw text nên **nguy hiểm nếu input raw đi vào**, nhưng ví dụ có thể an toàn khi `v_order_by` chỉ lấy từ các **hằng số allowlist của server**. Reviewer phải kiểm tra mọi đường gán biến và trường hợp ELSE.

**Tình huống G — SECURITY DEFINER với search_path không cố định.** Function tham chiếu tên object không schema-qualified và một schema trong search path cho vai trò khác tạo object.

**Phân tích:** Rủi ro phân giải tên object trong context đặc quyền. Cần xác định schema đáng tin, qualify object và đặt search path phù hợp; kiểm tra quyền CREATE/EXECUTE thực tế.

## 22. Checklist code review

- [ ] Đã xác định đúng **procedure/function signature, schema và phiên bản** đang được gọi.
- [ ] Có đủ source của routine, helper, trigger và các procedure gọi lồng liên quan.
- [ ] Đã liệt kê **source input** từ client, bảng, file, queue, admin và cấu hình.
- [ ] Đã tìm các sink `EXECUTE`, `EXEC(...)`, `sp_executesql`, `PREPARE`, `EXECUTE IMMEDIATE`, `DBMS_SQL`.
- [ ] Không có giá trị không tin cậy bị nối trực tiếp vào SQL text để SQL parser hiểu thành cú pháp.
- [ ] Giá trị trong `WHERE/SET/VALUES` được dùng trong SQL tĩnh hoặc **parameter binding** của DBMS.
- [ ] Tên bảng/cột/schema, toán tử và sort được **allowlist**, identifier được quote theo đúng engine nếu cần.
- [ ] `IN`, `LIKE`, `NULL`, range, `AND/OR` có ngữ nghĩa và giới hạn rõ ràng.
- [ ] Tenant/owner scope và object-level authorization luôn có hiệu lực, kể cả nhánh OR và filter rỗng.
- [ ] Đã review `SECURITY DEFINER`, `EXECUTE AS`, `DEFINER`, `AUTHID` và quyền EXECUTE thực tế.
- [ ] Với routine đặc quyền, schema/search path và quyền tạo object không làm thay đổi tên được phân giải ngoài ý muốn.
- [ ] Tài khoản/role database có **quyền tối thiểu**, nhất là với thao tác ghi/DDL.
- [ ] Có giới hạn query cost, kích thước input, timeout, kết quả và transaction theo nhu cầu.
- [ ] Không xem dữ liệu từ bảng cấu hình hoặc từ procedure khác là cú pháp đáng tin.
- [ ] Error handling không rò bí mật và không tự tạo SQL injection trong câu lệnh audit/log.
- [ ] Test tích hợp có người dùng/tenant khác nhau, giá trị đặc biệt, code path động và side effect.
- [ ] Các phát hiện được ghi rõ **vị trí, điều kiện, tác động, đề xuất và bằng chứng xác minh**.

## 23. Ghi nhớ

- **Review procedure source** là đọc mã thực thi bên trong database và các phụ thuộc của nó để xác định liệu dữ liệu không tin cậy có bị biến thành **SQL text** hay không.
- **Stored procedure không tự động loại bỏ SQL injection**: mã `EXECUTE`/`EXEC`/`PREPARE` có thể vẫn ghép chuỗi nguy hiểm.
- **SQL tĩnh hoặc parameterized dynamic SQL** là lựa chọn ưu tiên cho giá trị. **Identifier, operator và sort** cần allowlist và xử lý cú pháp riêng.
- Quyền `SECURITY DEFINER`/`EXECUTE AS`, search path, object permissions và logic tenant ảnh hưởng trực tiếp tới **phạm vi tác động** của lỗi.
- Dữ liệu đã đi qua database, queue hoặc admin vẫn có thể gây **second-order injection** ở lần tạo query sau.
- Kiểm thử phải xác minh **đúng cấu trúc truy vấn, đúng phạm vi dữ liệu, đúng quyền và không có side effect ngoài ý muốn**; không dựa vào việc procedure “chạy được” hay “không báo lỗi”.
