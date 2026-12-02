# Auditing procedure: kiểm toán bảo mật stored procedure để ngăn injection và vượt quyền

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Xác định phạm vi **kiểm toán stored procedure**: những nguồn dữ liệu không tin cậy, lệnh SQL được thực thi, quyền của người gọi và quyền của procedure.
2. Phát hiện SQL injection trong **SQL động** bên trong procedure, kể cả khi ứng dụng đã sử dụng `PreparedStatement`, `CallableStatement` hoặc API ORM có tham số.
3. Phân biệt **SQL identifier** với **SQL value** và đánh giá cách dùng parameter binding, identifier quoting cùng allowlist trong procedure.
4. Kiểm tra các vấn đề `SECURITY DEFINER`, `EXECUTE AS`, `search_path`, quyền `EXECUTE`, ownership, truy cập chéo tenant và những procedure gọi lẫn nhau.
5. Đánh giá transaction, tác động phụ, ghi log/audit trail và rủi ro lộ dữ liệu từ thông báo lỗi hoặc câu truy vấn.
6. Thiết kế bảng kiểm, bài kiểm thử và báo cáo phát hiện có bằng chứng, mức độ ảnh hưởng, phương án sửa và kiểm thử hồi quy.

## 1. “Auditing procedure” nghĩa là kiểm tra điều gì?

**Stored procedure** là một chương trình hoặc routine được lưu và thực thi trong hệ quản trị cơ sở dữ liệu. Tùy nền tảng, nó có thể chứa các lệnh SQL tĩnh, nhánh điều kiện, vòng lặp, gọi routine khác, truy cập bảng, thực thi SQL động và xử lý ngoại lệ. Một số DBMS phân biệt *procedure* và *function*; từ **procedure** trong bài được dùng theo nghĩa kiểm toán các database routine có khả năng truy cập hoặc thay đổi dữ liệu.

**Auditing procedure** ở đây là quy trình rà soát thiết kế, mã nguồn, quyền thực thi và hành vi của các routine đó để phát hiện đường dữ liệu không tin cậy trở thành **cú pháp SQL**, cũng như những ranh giới quyền có thể bị vượt qua. Nội dung còn bao gồm kiểm tra cơ chế **ghi dấu kiểm toán** (*audit logging*), nhưng ghi log chỉ là một phần của toàn bộ hoạt động kiểm toán bảo mật.

Một cuộc kiểm toán đủ chiều sâu không chỉ đặt câu hỏi “có nối chuỗi SQL không?”. Cần hỏi:

- Ai có thể gọi routine này, qua API nào hoặc trực tiếp từ database?
- Đầu vào đến từ client, file, job nền, bảng cấu hình hay procedure khác? Dữ liệu có từng được kiểm tra trước đó nhưng sau này bị diễn giải lại không?
- Routine sử dụng **SQL tĩnh**, **SQL động** hay gọi code bên ngoài database?
- Thao tác chạy theo quyền của **người gọi** hay **chủ sở hữu/role được chỉ định**?
- Nó có thể đọc, sửa, xóa, export hoặc đổi quyền cho dữ liệu của tenant/người dùng khác không?
- Những chứng cứ nào chứng minh đã kiểm tra và không còn đường tấn công quan trọng?

Ví dụ, ứng dụng Java gọi:

```java
try (CallableStatement call = connection.prepareCall(
        "{call app.search_orders(?)}")) {
    call.setString(1, untrustedStatus);
    call.execute();
}
```

Việc dùng `CallableStatement` giúp truyền tham số đúng giao thức ở **ranh giới ứng dụng → database**. Nhưng nếu `app.search_orders` lại nối `untrustedStatus` vào câu SQL động, lỗ hổng injection vẫn tồn tại **bên trong procedure**. Kiểm toán phải theo đường dữ liệu cho đến điểm thực thi cuối.

## 2. Mô hình đe dọa và luồng dữ liệu của routine

```mermaid
flowchart TD
    A["HTTP, webhook, job, file, bảng dữ liệu"] --> B["API/DAO: bind tham số khi gọi procedure"]
    B --> C["Routine trong database"]
    C --> D{"Đầu vào đi đâu?"}
    D --> E["SQL tĩnh / bind value"]
    D --> F["SQL động: EXECUTE / PREPARE / sp_executesql"]
    D --> G["Gọi routine khác / DDL / chức năng đặc quyền"]
    E --> H["Bảng, view, tenant data"]
    F --> H
    G --> H
    H --> I["Kết quả, tác động phụ, audit log"]
```

Đánh giá cần đi qua **mỗi cạnh tin cậy** trong sơ đồ. Một giá trị từ database có thể là dữ liệu đã được người dùng lưu trước đó và không tự trở thành đáng tin. Một job chạy bằng service account cũng có thể nhận payload không tin cậy từ queue.

Đặc biệt quan trọng là phân biệt ba thuộc tính:

| Thuộc tính | Ví dụ | Kiểm soát tương ứng |
| --- | --- | --- |
| **Tính toàn vẹn của cú pháp** | `status` không được thay đổi `WHERE` | SQL tĩnh hoặc dynamic SQL có bind tham số |
| **Tính đúng đắn của đối tượng** | Chỉ đọc bảng/schema được phê duyệt | Allowlist identifier, API quote identifier, registry đáng tin |
| **Tính hợp lệ của quyền** | User A không thể xem hóa đơn của B | Object-level/tenant authorization, DB role quyền tối thiểu |

Một procedure có thể **không bị SQL injection** nhưng vẫn thiếu quyền truy cập; hoặc có kiểm tra quyền nghiệp vụ nhưng vẫn ghép input làm cú pháp SQL. Kiểm toán phải tìm cả hai.

## 3. Chuẩn bị phạm vi và lập inventory

Trước khi đọc từng đoạn code, cần xác định phạm vi kiểm toán được phép: DBMS, schema, môi trường kiểm thử, nhóm routine, phiên bản triển khai và các ứng dụng gọi tới. Không chạy payload phá hoại trên production; dùng dữ liệu giả lập và tài khoản thử nghiệm có quyền tối thiểu.

Đối với mỗi routine, lập một bản ghi:

| Trường inventory | Nội dung cần thu thập |
| --- | --- |
| Định danh | Schema, tên, loại function/procedure, signature và phiên bản |
| Mục đích | Nghiệp vụ, bảng/tenant được phép truy cập, tác động phụ |
| Điểm gọi | API, background job, scheduler, routine gọi lồng nhau |
| Tham số | Tên, kiểu, nullable, giới hạn, nguồn giá trị, default |
| SQL sink | SQL tĩnh, `EXECUTE`, `sp_executesql`, `PREPARE`, truy vấn ORM/raw từ nơi khác |
| Quyền | Caller/definer, role owner, quyền `EXECUTE`, bảng và schema |
| Phạm vi dữ liệu | Owner, tenant, trạng thái, chính sách cấp hàng |
| Dependency | Routine khác, view, trigger, function, extension, object name động |
| Giám sát | Log/audit event, correlation ID, cảnh báo, bảo vệ dữ liệu nhạy cảm |
| Kiểm thử | Test hiện có, thiếu sót, dữ liệu mẫu, kết quả xác minh |

Một routine được ứng dụng gọi qua prepared statement **không được bỏ qua khỏi danh sách**. Đặc biệt chú ý routine có tên liên quan tới tìm kiếm linh hoạt, lọc/sắp xếp, báo cáo, import/export, migration, quản trị người dùng, đổi tenant, tạo bảng hoặc chạy SQL từ cấu hình.

Kiểm toán theo **đồ thị lời gọi**: nếu procedure A gọi B, B lại dùng SQL động trong C, đầu vào của A vẫn có thể đi đến sink trong C. Đừng chỉ kiểm tra file hoặc định nghĩa routine ở lớp ngoài cùng.

## 4. Tìm nguồn không tin cậy và theo dõi đến sink SQL

Nguồn dữ liệu cần đánh dấu trong luồng kiểm toán bao gồm:

1. Tham số procedure do API truyền từ query, path, JSON body, form, HTTP header hoặc mobile app.
2. Giá trị từ webhook, hệ thống đối tác, file CSV/XML/JSON, hàng đợi sự kiện và công cụ tích hợp.
3. Giá trị lấy từ bảng ứng dụng: tên báo cáo, điều kiện lọc đã lưu, template, tên cột hoặc schema do người dùng từng khai.
4. Các giá trị từ session/database configuration, `search_path`, bảng mapping tenant, metadata thay đổi theo vai trò.
5. Kết quả do routine khác trả về, kể cả routine đã được định danh “internal”.

Đối với mỗi nguồn, ghi lại các phép chuyển đổi như `CAST`, nối chuỗi, `format`, decode, escape hoặc ánh xạ enum. Sau đó tìm nơi giá trị được **diễn giải là cú pháp hoặc quyền điều khiển**:

- PostgreSQL PL/pgSQL: `EXECUTE command_string`, `format(...)`, tên bảng/schema động, `SECURITY DEFINER`.
- SQL Server: `EXEC(@sql)`, `sp_executesql`, `EXECUTE AS`, SQL động dựng từ `nvarchar`.
- MySQL/MariaDB: `PREPARE`, `EXECUTE`, `SQL SECURITY DEFINER`, routine có quyền thực thi cao.
- Ngoài SQL: thao tác filesystem, extension, external program, API có khả năng gọi hệ điều hành hoặc network, tùy DBMS và quyền đã cấp.

Đánh dấu một đường đi là **an toàn trước injection** chỉ khi dữ liệu cuối cùng được đưa vào **vị trí value đã bind**, hoặc phần cú pháp động được chọn từ tập tin cậy và quote đúng dialect. Regex kiểm tra dấu nháy không đủ để bảo đảm SQL an toàn ở mọi hoàn cảnh.

## 5. Ví dụ kiểm toán PostgreSQL: EXECUTE nối dữ liệu vào SQL

Xem một function minh họa:

```sql
-- KHÔNG AN TOÀN: p_status đi vào SQL text.
CREATE OR REPLACE FUNCTION app.count_orders_unsafe(p_status text)
RETURNS bigint
LANGUAGE plpgsql
AS $$
DECLARE
    v_count bigint;
BEGIN
    EXECUTE
        'SELECT COUNT(*) FROM app.orders WHERE status = '''
        || p_status || ''''
    INTO v_count;

    RETURN v_count;
END;
$$;
```

Tại sink `EXECUTE`, `p_status` bị đặt vào cùng chuỗi với dấu nháy SQL. Nếu input chứa dấu nháy và cú pháp SQL, database có thể hiểu phần đó như biểu thức chứ không phải chỉ một status.

### Sửa tốt nhất: không dùng SQL động nếu không cần

```sql
CREATE OR REPLACE FUNCTION app.count_orders_safe(p_status text)
RETURNS bigint
LANGUAGE plpgsql
AS $$
DECLARE
    v_count bigint;
BEGIN
    SELECT COUNT(*)
      INTO v_count
      FROM app.orders
     WHERE status = p_status;

    RETURN v_count;
END;
$$;
```

Trong PL/pgSQL, câu truy vấn SQL tĩnh có thể dùng biến của function làm **giá trị** được hệ thống xử lý qua cơ chế tham số của PL/pgSQL. Cấu trúc `WHERE` do code quy định. Không cần dựng một câu SQL khác ở mỗi request.

### Khi bắt buộc dùng SQL động: EXECUTE ... USING

```sql
CREATE OR REPLACE FUNCTION app.count_orders_dynamic(p_status text)
RETURNS bigint
LANGUAGE plpgsql
AS $$
DECLARE
    v_count bigint;
BEGIN
    EXECUTE
        'SELECT COUNT(*) FROM app.orders WHERE status = $1'
    INTO v_count
    USING p_status;

    RETURN v_count;
END;
$$;
```

Trong câu lệnh động của PL/pgSQL, `$1` là vị trí tham số truyền qua `USING`. `p_status` không bị nối vào chuỗi SQL. Cần phân biệt cú pháp `$1` của `EXECUTE ... USING` với placeholder của driver gọi database; cả hai đều nhằm giữ **value** tách biệt khỏi cú pháp ở **ranh giới tương ứng**.

Một finding kiểm toán nên ghi rõ:

| Trạng thái | Bằng chứng | Kết luận |
| --- | --- | --- |
| Vulnerable | `EXECUTE` + nối `p_status` giữa dấu nháy | Dữ liệu có thể trở thành cú pháp SQL |
| Preferred | Truy vấn PL/pgSQL tĩnh với `status = p_status` | Không cần dựng SQL động |
| Acceptable khi cần động | `EXECUTE '... status = $1' USING p_status` | Value được bind, không đổi cấu trúc SQL |

Nhớ rằng ba phiên bản trên **chưa tự bảo đảm quyền truy cập**: nếu người gọi không được phép đếm đơn của toàn hệ thống, procedure vẫn cần giới hạn tenant/owner hoặc chỉ được cấp `EXECUTE` cho một role được ủy quyền.

## 6. Dynamic identifiers: không thể bind tên bảng, schema hoặc cột như value

Một trường hợp cần SQL động thực sự là báo cáo theo bảng hoặc schema được lựa chọn lúc chạy. Nhưng placeholder dành cho **giá trị**, không phải identifier. Với PostgreSQL, dùng `format('%I', name)` hoặc API identifier của driver; đồng thời xác minh tên được chọn là **đối tượng được phép**.

Ví dụ function chỉ cho chọn hai cách sắp xếp từ một danh sách cố định:

```sql
CREATE OR REPLACE FUNCTION app.list_orders_checked(
    p_status text,
    p_sort text
)
RETURNS TABLE(order_id bigint, total_cents bigint)
LANGUAGE plpgsql
AS $$
DECLARE
    v_order_by text;
BEGIN
    v_order_by := CASE p_sort
        WHEN 'newest' THEN 'created_at DESC'
        WHEN 'amount' THEN 'total_cents DESC'
        ELSE NULL
    END;

    IF v_order_by IS NULL THEN
        RAISE EXCEPTION 'Unsupported sort key';
    END IF;

    RETURN QUERY EXECUTE format(
        'SELECT id, total_cents FROM app.orders ' ||
        'WHERE status = $1 ORDER BY %s LIMIT 50',
        v_order_by
    ) USING p_status;
END;
$$;
```

Trong function này, `v_order_by` là **một trong hai mảnh cú pháp hằng do server khai báo**, nên `format(... %s ...)` không nhận SQL tự do từ client. `p_status` vẫn được bind bằng `USING`. Nếu có điều kiện owner/tenant, function phải bổ sung điều kiện quyền thích hợp, không chỉ dùng một input `ownerId` do client tự khai.

Với tên bảng động, ví dụ:

```sql
-- v_schema_name đã được suy ra từ registry sau khi kiểm tra quyền.
EXECUTE format(
    'SELECT COUNT(*) FROM %I.%I WHERE status = $1',
    v_schema_name, 'orders'
) INTO v_count USING p_status;
```

`%I` tạo identifier được quote theo quy tắc PostgreSQL. Dấu chấm tách schema và table nằm trong SQL template, không nhận như một identifier raw. `%L` có thể tạo **SQL literal** đã quote nhưng không phải lựa chọn chính cho giá trị có thể bind: ưu tiên `USING`, tránh sinh SQL bằng cách chèn literal khi không cần.

**Quoting không thay authorization.** Một tên schema hợp lệ về cú pháp nhưng thuộc tenant khác vẫn không được phép truy cập. Routine phải lấy schema từ registry đáng tin, kiểm tra quyền với tenant và hạn chế DB role truy cập sai phạm vi.

## 7. Đối chiếu cú pháp SQL Server và MySQL

Khác biệt giữa DBMS là một mục kiểm toán quan trọng. Không được lấy escaping của PostgreSQL áp sang SQL Server hoặc MySQL.

### SQL Server: tham số hóa trong sp_executesql

```sql
-- @status đến từ tham số routine đã được kiểm tra.
DECLARE @sql nvarchar(max) =
    N'SELECT COUNT(*) AS total FROM dbo.Orders WHERE Status = @status';

EXEC sys.sp_executesql
    @sql,
    N'@status nvarchar(32)',
    @status = @status;
```

`sp_executesql` cho phép truyền giá trị riêng khỏi SQL text, nhưng không cứu một câu SQL đã bị nối input vào phần cú pháp trước đó. Nếu tên bảng/cột là động, cần allowlist và API quote identifier như `QUOTENAME` đúng phạm vi hỗ trợ. `QUOTENAME` xử lý identifier, **không** cấp quyền và không phải phương pháp quote mọi kiểu literal. SQL Server cũng có `EXEC(@sql)`: nếu `@sql` chứa input nối thẳng, nguy cơ injection vẫn hiện hữu.

### MySQL/MariaDB: PREPARE, EXECUTE và SQL SECURITY

Các DBMS này hỗ trợ prepared statement và có cơ chế routine chạy với quyền của *definer* hoặc *invoker*. Kiểm toán cần xác định chính xác phiên bản/giới hạn bind tham số, cách tạo SQL động trong stored routine và quyền `EXECUTE`. Một câu `PREPARE` từ chuỗi đã ghép input vẫn có thể bị injection; tên bảng/schema thường không được thay bằng marker value.

Không sao chép cú pháp `EXECUTE ... USING` giữa PostgreSQL và MySQL mà không kiểm tra tài liệu DBMS: cùng từ khóa nhưng quy tắc tham số, biến và môi trường thực thi có thể khác nhau.

### Ma trận ngắn theo DBMS

| DBMS | Sink SQL động cần rà soát | Cơ chế ràng buộc | Quyền đặc biệt |
| --- | --- | --- | --- |
| PostgreSQL | PL/pgSQL `EXECUTE`, `format`, DDL động | `EXECUTE ... USING` cho value; `%I` cho identifier | `SECURITY DEFINER`, `search_path`, `EXECUTE`, schema ACL |
| SQL Server | `EXEC(@sql)`, `sp_executesql`, dynamic DDL | `sp_executesql` với khai báo và bind params; `QUOTENAME` cho identifier | `EXECUTE AS`, ownership chaining, module signing, permissions |
| MySQL/MariaDB | `PREPARE`, `EXECUTE`, SQL dựng từ `CONCAT` | Parameter markers theo dialect và phiên bản; kiểm tra API hiện hành | `SQL SECURITY DEFINER/INVOKER`, `DEFINER`, quyền routine |

## 8. Audit quyền: caller, owner, definer và search_path

Một routine có thể thực thi dưới quyền **người gọi** hoặc dưới quyền **chủ sở hữu/definer**. Điều này ảnh hưởng trực tiếp tới hậu quả của injection: nếu procedure có nhiều quyền hơn caller, một lỗi có thể biến thành **leo thang đặc quyền**.

### PostgreSQL SECURITY DEFINER

```sql
CREATE FUNCTION app.public_product_count()
RETURNS bigint
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, app, pg_temp
AS $$
    SELECT COUNT(*) FROM app.products WHERE is_published = true;
$$;

REVOKE ALL ON FUNCTION app.public_product_count() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.public_product_count() TO app_runtime;
```

Ví dụ này cố định cả truy vấn lẫn bảng và chỉ trả số lượng sản phẩm công khai. Một function `SECURITY DEFINER` **không tự an toàn** chỉ nhờ có `SET search_path`; audit vẫn phải xác minh chủ sở hữu function, quyền tạo object trong các schema của path, quyền `EXECUTE`, cơ chế gọi và mọi function/view phụ thuộc. Nếu định nghĩa function được triển khai bằng migration, việc thu hồi/cấp quyền nên thực hiện trong cùng transaction phù hợp để tránh cửa sổ quyền ngoài dự kiến.

Đối với function đặc quyền:

1. Ưu tiên tên object **fully qualified**, ví dụ `app.products`.
2. Định nghĩa `search_path` chỉ bao gồm những schema đáng tin, đặt `pg_temp` phù hợp để tránh shadowing; tránh schema mà caller có quyền tạo object.
3. Kiểm tra các lệnh không qualified, function operator lookup, extension và routine được gọi lồng nhau.
4. Chỉ cấp `EXECUTE` cho role thực sự cần; kiểm tra các quyền mặc định khi triển khai.
5. Không dùng owner là superuser nếu không cần thiết; tránh biến một routine thông thường thành cửa ngõ dùng quyền quản trị.
6. Đánh giá cả SQL injection **và** lỗi lựa chọn đối tượng/tenant không đúng quyền.

### SQL Server EXECUTE AS và module permissions

Với SQL Server, `EXECUTE AS`, ownership chaining và module signing ảnh hưởng tới security context. Một procedure có `EXECUTE AS OWNER` có thể truy cập tài nguyên mà caller không trực tiếp truy cập được. Khi audit, xác định role thực sự dùng ở các đoạn SQL động, quyền đối với object và đường gọi chéo database; không suy ra quyền chỉ từ tên người gọi HTTP.

### Quyền EXECUTE và quyền trong thân procedure

Trong kiểm toán, ghi lại ít nhất: ai có quyền gọi, procedure có thể đọc/sửa object nào, và DB role của ứng dụng có thể gọi procedure ngoài chức năng cho phép không. Hạn chế `PUBLIC` hoặc các role tổng quát nếu routine nhạy cảm; việc tài khoản ứng dụng có quyền `EXECUTE` không có nghĩa mọi user web được phép gọi nó theo mọi tham số.

## 9. Authorization và dữ liệu nhiều tenant trong routine

Một function sử dụng SQL tĩnh, không có injection, vẫn có thể trả thông tin ngoài phạm vi:

```sql
-- Có parameter binding, nhưng chưa có scope theo caller/tenant.
SELECT id, total_cents FROM app.invoices WHERE id = p_invoice_id;
```

Nếu `p_invoice_id` thuộc tenant B và caller chỉ được truy cập tenant A, việc tìm thấy hàng đó là lỗi **Broken Object Level Authorization (BOLA)**. Do đó, audit phải xác nhận nơi kiểm tra quyền:

- Ứng dụng đã xác thực principal và membership trước khi gọi chưa?
- Procedure có tự thực thi kiểm tra tenant/action hay chỉ tin `p_tenant_id` do client truyền?
- Nếu dùng row-level security (RLS), role thực thi có bypass policy không?
- Có code path khác gọi trực tiếp procedure mà không qua service đã kiểm tra quyền không?
- Các câu `UPDATE`/`DELETE` có scope và điều kiện nghiệp vụ, hay chỉ dùng ID?

Một thiết kế có thể dựa vào **role database tách theo tenant**, kiểm soát tập dữ liệu bằng RLS hoặc một lớp service cung cấp tenant context đáng tin. Chọn cách nào tùy mô hình hệ thống, nhưng **routine không nên coi input `tenantId` hoặc custom session variable là bằng chứng quyền độc lập**.

Nếu dùng session setting để truyền danh tính, phải bảo vệ cách thiết lập, vòng đời transaction và pool, vì một setting bị client SQL tùy ý thay đổi có thể phá vỡ ranh giới. Đặc biệt với `SECURITY DEFINER`, cần xem role đặc quyền có vô tình bỏ qua RLS hoặc kiểm tra owner/tenant hay không.

## 10. Audit transaction, ngoại lệ và tác động phụ

Kiểm toán procedure không dừng ở SQL injection. Một routine có thể có nhiều bước:

```text
1. Đọc quyền và trạng thái đơn hàng
2. Trừ tồn kho
3. Đổi trạng thái thanh toán
4. Ghi lịch sử
5. Gọi tác vụ khác
```

Khi kiểm tra, cần phân biệt lỗi xảy ra **trước khi có thay đổi** và **sau khi đã thay đổi một phần dữ liệu**. Xem xét:

- Có transaction phù hợp để bảo đảm các thao tác liên quan không bị ghi dở dang không?
- Exception handler có nuốt lỗi rồi trả trạng thái thành công hay không?
- Có nhánh `WHEN OTHERS` chỉ ghi log rồi tiếp tục, khiến trạng thái dữ liệu không nhất quán?
- Có thể gọi routine lặp lại làm trùng thanh toán, email hoặc sự kiện không? Cần idempotency key/constraint theo nghiệp vụ?
- Có kiểm tra số hàng bị thay đổi và trạng thái trước/sau không?
- Truy vấn kiểm tra quyền và truy vấn cập nhật có bị **TOCTOU/race condition** khi dữ liệu thay đổi giữa hai thời điểm không?
- Có dùng khóa hoặc optimistic locking phù hợp ở các thao tác nhạy cảm không?

Một `UPDATE` có điều kiện quyền và trạng thái trong cùng câu lệnh thường dễ kiểm tra hơn chuỗi “SELECT kiểm tra → UPDATE chỉ theo ID” có thể bị thay đổi trạng thái đồng thời:

```sql
UPDATE app.orders
   SET status = 'cancelled'
 WHERE id = p_order_id
   AND owner_id = p_authorized_owner_id
   AND status = 'pending';
```

Ở đây `p_authorized_owner_id` phải đến từ nguồn đáng tin hoặc đã được xác minh; nếu caller tự khai ID bất kỳ thì predicate vẫn không đủ. Cần kiểm tra **số hàng bị ảnh hưởng** để phân biệt cập nhật thành công với tài nguyên sai quyền/trạng thái.

Quy tắc transaction cụ thể phụ thuộc DBMS: không phải mọi stored function được phép `COMMIT`/`ROLLBACK` trực tiếp; một số DBMS khác nhau về savepoint, DDL transaction và cơ chế exception. Audit phải dựa trên sản phẩm và phiên bản thật.

## 11. Audit logging: ghi dấu đủ điều tra nhưng không tạo sink mới

Để điều tra và xác minh, hệ thống nên ghi sự kiện có cấu trúc cho những thao tác nhạy cảm như cấp quyền, thay đổi cấu hình, xuất dữ liệu hoặc thất bại quyền truy cập. Nhưng **log bản thân nó cũng là sink của dữ liệu không tin cậy**.

Một audit event có thể gồm:

| Trường | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `event_id` | Định danh sự kiện để đối chiếu | Do hệ thống tạo, hạn chế trùng |
| `occurred_at` | Thời gian sự kiện | Dùng nguồn thời gian đáng tin của hệ thống |
| `principal_id` | Danh tính đã xác thực | Không lấy từ header tự khai |
| `tenant_id` | Phạm vi tenant đã xác minh | Phân biệt với tenant do request đề xuất |
| `routine` và `action` | Thao tác được gọi | Tên/enum theo danh sách kiểm soát |
| `resource_id` | Đối tượng liên quan | Không lưu dữ liệu nhạy cảm không cần thiết |
| `outcome` | Allowed/denied/success/failure | Phân biệt yêu cầu được chấp nhận và thực thi thành công |
| `request_id` | Liên kết từ API đến DB/job | Không thay cho cơ chế phân quyền |
| `reason_code` | Mã lỗi hoặc policy | Không ghi stack trace/raw SQL cho người dùng |

**Không log** mật khẩu, token, khóa API, cookie, dữ liệu thẻ hoặc toàn bộ tham số nhạy cảm. Khi ghi JSON/text, dùng API log có cấu trúc; tránh ghép nguyên input vào log format, câu truy vấn lưu log hoặc trang dashboard không được escape.

Chú ý đặc biệt về **rollback**: nếu bản ghi audit được tạo trong cùng transaction với nghiệp vụ, một rollback có thể xóa luôn dấu vết về yêu cầu thất bại. Nếu cần ghi nhận cả sự kiện từ chối/lỗi, nên thiết kế cơ chế log bên ngoài transaction thất bại (ví dụ log bảo mật tại service/DB auditing facility phù hợp), với kiểm soát nhất quán và bảo vệ dữ liệu. Đừng nghĩ một lệnh `INSERT INTO audit_log` bên trong procedure sẽ luôn tồn tại sau rollback.

Audit log cần được phân quyền truy cập, chính sách retention và chống sửa/xóa không được phép; thông báo lỗi trả về client không được lộ SQL text, tên bảng nhạy cảm, dữ liệu tenant khác hay thông tin xác thực.

## 12. Quy trình audit từng bước có thể lặp lại

Một quy trình khả thi gồm bảy bước:

1. **Lập inventory và phạm vi:** lấy danh sách routine đã được chủ hệ thống phê duyệt; ghi version, entry point, DBMS và các quyền đang có.
2. **Xác định contract:** tham số, kiểu, tenant context, trạng thái nghiệp vụ, các object được phép truy cập và tác động phụ.
3. **Lập bản đồ dataflow:** theo dữ liệu từ API/bảng/job qua các call chain tới SQL động, routine khác, DDL hoặc external facility.
4. **Kiểm tra SQL syntax/data:** ưu tiên SQL tĩnh; nơi có SQL động thì bind value, kiểm soát identifier/operator bằng allowlist và quote đúng dialect.
5. **Kiểm tra quyền và session:** EXECUTE grants, definer/invoker, search path, role, RLS, tenant isolation, connection pooling và khả năng bypass từ direct DB calls.
6. **Kiểm tra hành vi:** transaction, concurrency, lỗi, log, monitoring và quản lý tài nguyên.
7. **Kiểm thử và bàn giao:** tái hiện an toàn trên dữ liệu giả, sửa code, ghi bằng chứng readback/test, tạo test hồi quy và phân công owner.

Không nên chỉ “grep EXECUTE rồi kết luận”. SQL động là một dấu hiệu cần xem xét; một lệnh `EXECUTE` với `USING`, identifier allowlist và quyền hợp lệ có thể đúng. Ngược lại, SQL hoàn toàn tĩnh vẫn có thể gây BOLA hoặc đặc quyền vượt phạm vi.

### Bảng đánh giá mức độ ưu tiên

| Dấu hiệu | Tác động có thể có | Ưu tiên xử lý |
| --- | --- | --- |
| SQL động ghép input + routine chạy bằng quyền cao | SQL injection kết hợp leo thang quyền | Rất cao; khắc phục sớm |
| Caller có thể chọn schema/tenant khác | Đọc/sửa dữ liệu chéo tenant | Cao, tùy phạm vi và dữ liệu |
| `SECURITY DEFINER` có search path không đáng tin | Object shadowing, sử dụng quyền owner sai | Cao; cần kiểm chứng cấu hình |
| Role ứng dụng có quyền DDL/superuser | Tác động mạnh khi có lỗi khác | Cao; giới hạn quyền |
| Log chứa token hoặc dữ liệu bí mật | Rò rỉ thông tin từ kênh giám sát | Cao, theo tính nhạy cảm |
| Thiếu transaction/kiểm tra affected rows | Trạng thái nghiệp vụ sai hoặc cập nhật ngoài dự kiến | Theo tác động nghiệp vụ |
| Chưa có test payload/boundary | Khó phát hiện regression | Bổ sung test trong quy trình |

Mức độ thực tế phụ thuộc khả năng khai thác, yêu cầu xác thực, quyền của procedure, tài nguyên liên quan và các kiểm soát sẵn có. Không gán mức độ chỉ dựa vào một pattern mà chưa xác minh luồng dữ liệu.

## 13. Bộ kiểm thử thực hành cho procedure

Tạo tài khoản thử nghiệm có **ít quyền**, hai principal/tenant mẫu và dữ liệu phân biệt. Kiểm thử cả qua API ứng dụng và trực tiếp qua quyền `EXECUTE` mà role thực tế có, nếu môi trường cho phép.

| Trường hợp | Dữ liệu/hành vi thử | Kết quả mong đợi |
| --- | --- | --- |
| Input thường | `status='paid'` | Truy vấn đúng trạng thái |
| Chuỗi dấu nháy | `O'Brien` trong trường text | Không lỗi cú pháp; giá trị giữ nguyên |
| Cấu trúc SQL trong value | `' OR '1'='1` | Không thay đổi điều kiện; được bind hoặc bị từ chối đúng contract |
| Ký tự comment | `--` và `;` trong text | Không thay đổi số lệnh thực thi |
| Giá trị rỗng/null | Empty string, SQL NULL | Hành vi đúng với schema; không tự đổi predicate |
| Identifier lạ | Tên cột/schema ngoài allowlist | Bị từ chối, không truy vấn object ngoài phạm vi |
| Input có dấu chấm/quote | Tên schema chứa ký tự đặc biệt trong registry test | Quote đúng từng identifier hoặc từ chối theo naming policy |
| Tenant khác | User A đưa ID của tenant B | Không truy cập dữ liệu B |
| Gọi trực tiếp qua DB role | Role runtime gọi routine nhạy cảm | Bị chặn nếu không có quyền EXECUTE/chức năng |
| Definer và search path | Caller có quyền tạo object trong schema không tin cậy | Routine đặc quyền không resolve nhầm object |
| SQL động lồng nhau | Procedure A gọi B có `EXECUTE` | Binding và authorization còn hiệu lực ở B |
| Dữ liệu lưu rồi dùng lại | Tên report lưu an toàn, dùng trong job | Không second-order injection |
| Bulk update | Request có ID hợp lệ nhưng sai chủ | Số hàng thay đổi là 0, không vượt quyền |
| Giao dịch thất bại | Lỗi giữa hai bước cập nhật | Không để trạng thái dở dang trái contract |
| Logging lỗi/rollback | Routine từ chối/lỗi | Có audit event theo thiết kế, không lộ bí mật |
| Tài nguyên | Tham số dài, danh sách lớn, truy vấn nặng | Giới hạn kích thước/timeout, lỗi kiểm soát |

Ví dụ kiểm thử function PostgreSQL trong **database thử nghiệm**:

```sql
-- Chỉ minh họa việc gọi function; không chạy trên dữ liệu thật.
SELECT app.count_orders_safe('paid');
SELECT app.count_orders_safe(''' OR ''1''=''1');
```

Giá trị thứ hai là một **string literal SQL** mô phỏng nội dung `' OR '1'='1`, không phải một đoạn SQL được ghép vào procedure. Test cần xác minh kết quả không rộng hơn dự kiến và không có thay đổi ngoài ý muốn. Khi kiểm tra có quyền, sử dụng tài khoản chỉ được phép gọi function và so sánh kết quả qua nhiều principal/tenant.

Một test chỉ thấy HTTP `200` hoặc `400` là chưa đủ. Cần xác minh số hàng trả về, thay đổi database, side effect, audit event và role thực thi thực tế. Nếu dùng tracing, tránh thu toàn bộ giá trị tham số nhạy cảm.

## 14. Viết finding audit rõ ràng, có thể sửa và xác minh

Mẫu một phát hiện kiểm toán:

```text
ID: DB-SP-001
Đối tượng: app.count_orders_unsafe(p_status text)
Nguồn: p_status nhận từ HTTP request, qua repository call
Sink: PL/pgSQL EXECUTE nối chuỗi
Rủi ro: input có thể ảnh hưởng cú pháp SQL
Quyền thực thi: cần xác minh role nào có EXECUTE, đặc biệt role đặc quyền
Bằng chứng: biểu thức EXECUTE '... status = ''' || p_status || ''''
Tác động: có thể làm sai phạm vi hàng được truy vấn; tác động cụ thể tùy quyền
Khắc phục: dùng SQL tĩnh hoặc EXECUTE ... USING, hạn chế EXECUTE grants
Regression: test string chứa nháy, logic OR giả, tenant B, role ít quyền
Trạng thái: cần triển khai và kiểm thử lại trên DB/staging tương ứng
```

Báo cáo tốt không chỉ ghi “SQL injection: critical” mà cần chỉ ra **đường dữ liệu đến sink**, **quyền thực thi**, **dữ liệu/tác động bị ảnh hưởng**, **bản sửa cụ thể** và **bằng chứng kiểm thử**. Nếu không chứng minh được một giả định, ghi rõ “cần xác minh”, không suy diễn quyền từ tên function hay tên role.

Khi kiểm toán nhiều routine, có thể phân nhóm theo lỗi hệ thống: tất cả chỗ nối SQL, tất cả function definer có search path không phù hợp, tất cả procedure ghi log tham số thô, hoặc tất cả caller có quyền EXECUTE vượt chức năng. Các quy tắc kiểm tra tĩnh và code review giúp tìm ứng viên, nhưng vẫn phải phân tích theo ngữ cảnh từng routine.

## 15. Bài tập tình huống: procedure báo cáo có quyền cao

Giả sử một hệ thống báo cáo dùng PostgreSQL. Ứng dụng gọi procedure dưới đây sau khi người dùng chọn `tenant`, `sort` và `status`:

```sql
-- Ví dụ cố ý KHÔNG AN TOÀN để phân tích.
CREATE OR REPLACE FUNCTION app.report_orders_unsafe(
    p_schema text,
    p_status text,
    p_sort text
)
RETURNS TABLE(id bigint, total_cents bigint)
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
BEGIN
    RETURN QUERY EXECUTE
        'SELECT id, total_cents FROM ' || p_schema ||
        '.orders WHERE status = ''' || p_status ||
        ''' ORDER BY ' || p_sort;
END;
$$;
```

Ứng dụng lấy `p_schema` từ header `X-Tenant-Schema`, `p_status` từ query string và `p_sort` từ URL. Function owner có quyền đọc tất cả tenant; người dùng thường có quyền `EXECUTE`.

**Câu hỏi:** Hãy xác định các lỗi chính và thiết kế thứ tự sửa theo mức độ rủi ro.

**Gợi ý đáp án:**

1. **Ba chuỗi đầu vào đều bị ghép vào SQL text.** `p_schema` và `p_sort` là cú pháp SQL; `p_status` phải là value được bind. Chỉ việc gọi function qua `CallableStatement` không sửa được SQL động bên trong.
2. **Header tenant không đáng tin.** Server cần xác thực principal, kiểm tra membership/role với tenant được chọn và tra registry đáng tin để lấy schema. Việc quote tên schema không tự xác minh quyền.
3. **Identifier:** dùng `format('%I.%I', v_schema, 'orders')` hoặc API identifier builder phù hợp; chọn schema từ registry đã phân quyền, không chèn `p_schema` raw.
4. **Sort:** ánh xạ `newest`/`amount` sang biểu thức `created_at DESC`/`total_cents DESC` cố định của ứng dụng; không chèn `p_sort` raw.
5. **Value:** chuyển SQL động sang `... WHERE status = $1` và `EXECUTE ... USING p_status`; hoặc dùng SQL tĩnh nếu không cần schema/sort động.
6. **Đặc quyền:** xem xét bỏ `SECURITY DEFINER` nếu không thật sự cần, hoặc giới hạn owner role, `EXECUTE` grant, `search_path` và những object có thể bị caller chi phối.
7. **Truy cập dữ liệu:** áp authorization theo tenant và hành động kể cả khi tên schema đã được quote; đánh giá database role quyền tối thiểu và cách ly giữa tenant.
8. **Kiểm thử:** thử status có dấu nháy và cú pháp OR, sort ngoài allowlist, header trỏ tenant khác, tên schema bất thường, gọi trực tiếp với DB role, search-path shadowing và lỗi rollback. Xác minh hàng trả về không vượt phạm vi.

Phần xử lý SQL động **chỉ minh họa sau khi có registry và authorization đáng tin**:

```sql
-- v_schema là tên lấy từ registry đã xác minh quyền (không phải header thô).
-- v_order_by chỉ là biểu thức SQL hằng chọn từ allowlist.
RETURN QUERY EXECUTE format(
    'SELECT id, total_cents FROM %I.%I ' ||
    'WHERE status = $1 ORDER BY %s LIMIT 100',
    v_schema, 'orders', v_order_by
) USING p_status;
```

Đoạn code không thay thế phần kiểm tra quyền hoặc thiết kế `SECURITY DEFINER` an toàn. Điểm dừng kiểm toán là lúc có **bằng chứng** rằng caller không thể chọn tenant ngoài quyền, phần identifier không tạo SQL bất ngờ, status được bind và role database không có đặc quyền dư thừa.

## Ghi nhớ

**Auditing procedure phải đi từ nguồn dữ liệu đến sink SQL và đi tiếp đến quyền thực thi.** Hãy kiểm tra SQL động và parameter binding **bên trong** routine, không chỉ ở lớp gọi. Dùng SQL tĩnh khi có thể; khi cần `EXECUTE`, bind value, quote identifier và giới hạn cấu trúc động bằng allowlist. Song song, kiểm tra `SECURITY DEFINER`/`EXECUTE AS`, `search_path`, `EXECUTE` grants, tenant/owner authorization, transaction và audit trail. Một procedure không có injection vẫn có thể vượt quyền; một procedure gọi bằng API có tham số vẫn có thể injection từ bên trong. Kiểm thử với dữ liệu và role thực tế trong môi trường được phép để chứng minh cả **cấu trúc truy vấn** lẫn **phạm vi quyền** đều được bảo vệ.
