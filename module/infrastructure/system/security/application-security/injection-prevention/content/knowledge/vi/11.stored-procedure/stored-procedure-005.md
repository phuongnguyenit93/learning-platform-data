# SQL injection trong function: stored procedure không tự tạo ranh giới an toàn

## 1. Vì sao SQL injection vẫn xuất hiện bên trong database function?

Một ứng dụng có thể gọi **stored procedure** hoặc **database function** thay vì gửi toàn bộ SQL từ backend. Cách tổ chức này giúp gom logic gần dữ liệu, tái sử dụng truy vấn và kiểm soát điểm truy cập. Tuy nhiên, **đưa logic vào database không tự ngăn SQL injection**. Nếu function lấy tham số hoặc dữ liệu từ bảng, rồi **ghép chúng thành source SQL** để thực thi động, dữ liệu không tin cậy có thể bị database diễn giải như cú pháp truy vấn.

Trong module Injection Prevention, điểm yếu cần nhận diện là lúc một chuỗi từ HTTP, email, queue, file hoặc bảng dữ liệu được đưa vào câu lệnh SQL động bên trong function/procedure. Đây vẫn là cùng nguyên lý injection: **dữ liệu vượt qua trust boundary để trở thành lệnh**. Thực thi trong database thường còn nhạy cảm hơn khi function dùng quyền chủ sở hữu, truy cập nhiều bảng hoặc có khả năng tạo/sửa đối tượng.

**Phân biệt hai phát biểu:**

- **Đúng:** Stored procedure viết bằng SQL tĩnh và bind tham số đúng cách có thể là một cách thực thi truy vấn an toàn.
- **Sai:** Mọi lời gọi stored procedure đều an toàn, dù phần thân procedure có `EXECUTE` / `EXEC` nối chuỗi không tin cậy.

Hãy xem một function PostgreSQL minh họa:

```sql
-- KHÔNG AN TOÀN: chuỗi p_status trở thành một phần source SQL.
CREATE OR REPLACE FUNCTION app.count_orders_unsafe(p_status text)
RETURNS bigint
LANGUAGE plpgsql
AS $$
DECLARE
    v_count bigint;
BEGIN
    EXECUTE
        'SELECT count(*) FROM app.orders WHERE status = ''' ||
        p_status || ''''
    INTO v_count;

    RETURN v_count;
END;
$$;
```

Nếu `p_status` là một chuỗi bình thường như `paid`, query được dựng ra có dạng `WHERE status = 'paid'`. Nhưng nếu giá trị chứa cú pháp đóng chuỗi và thêm điều kiện, **câu truy vấn sau khi ghép** có thể khác hoàn toàn ý định ban đầu. Điều này xảy ra **bên trong function**, dù backend gọi function bằng một truy vấn đã parameterize.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định chính xác injection sink ở câu SQL được dựng và thực thi bên trong function/procedure.
2. Phân biệt **SQL tĩnh**, **dynamic SQL**, **giá trị bind** và **identifier động**.
3. Dùng PostgreSQL PL/pgSQL `EXECUTE ... USING` để bind giá trị trong dynamic SQL khi cần.
4. Dùng allowlist và quoting đúng ngữ cảnh cho tên bảng/cột, không nhầm với bind value.
5. Đánh giá rủi ro của `SECURITY DEFINER`, `search_path`, quyền `EXECUTE`, RLS và tenant isolation.
6. Viết kiểm thử chứng minh dữ liệu không thể thay đổi cấu trúc SQL hoặc làm function truy cập tài nguyên ngoài quyền.

## 2. Luồng tấn công đi qua những ranh giới nào?

Điểm nguy hiểm không nhất thiết nằm ở lệnh `CALL`, `SELECT function(...)` hay API ORM dùng để gọi function. Nó có thể nằm **bên trong phần thân**.

```mermaid
flowchart TD
    A["Input bên ngoài: HTTP / email / queue"] --> B["Backend: kiểm tra kiểu và quyền"]
    B --> C["Gọi function bằng bind parameters"]
    C --> D["Database function nhận giá trị"]
    D --> E{"Function xử lý giá trị thế nào?"}
    E -->|"SQL tĩnh hoặc EXECUTE USING"| F["Giá trị nằm ngoài cú pháp SQL"]
    E -->|"Nối chuỗi vào dynamic SQL"| G["Giá trị trở thành source SQL"]
    G --> H["Injection có thể thay đổi truy vấn"]
    F --> I["DB kiểm tra quyền và thực thi"]
    H --> I
```

Ví dụ backend gọi function bằng Node.js:

```ts
// Có bind ở backend, nhưng chưa đủ nếu function bên trong ghép SQL.
const result = await db.query(
  "SELECT app.count_orders_unsafe($1) AS count",
  [untrustedStatus]
);
```

Placeholder `$1` bảo vệ **câu truy vấn gọi function**. Nó không tự chứng minh phần thân `app.count_orders_unsafe` an toàn. Khi function nhận `p_status` rồi chèn vào source SQL bằng nối chuỗi, một điểm injection mới xuất hiện.

Các nguồn cần theo dõi gồm tham số function, giá trị truy xuất từ database, tên bảng được đọc từ metadata, JSON payload, định danh tenant, tên cột, điều kiện lọc, kiểu sắp xếp, tên schema và chuỗi được chuyển từ hệ thống bên ngoài.

## 3. Mổ xẻ một ví dụ SQL injection trong dynamic EXECUTE

Xét lại function không an toàn:

```sql
EXECUTE
    'SELECT count(*) FROM app.orders WHERE status = ''' ||
    p_status || ''''
INTO v_count;
```

Nó đang ghép ba mảnh: phần SQL mở đầu, **giá trị p_status không tin cậy**, rồi dấu nháy đóng. Nếu giá trị làm thay đổi dấu nháy/biểu thức, statement cuối cùng được parse theo **cú pháp mới**, thay vì so sánh với nguyên giá trị của `p_status`.

Ví dụ trong môi trường thử nghiệm, chuỗi `paid' OR TRUE --` có thể khiến SQL dựng ra gần như:

```sql
SELECT count(*)
FROM app.orders
WHERE status = 'paid' OR TRUE --'
```

Trong câu này `OR TRUE` khiến điều kiện không còn chỉ lọc `paid`; `--` có thể biến phần còn lại của cùng dòng thành comment. Câu lệnh có thể trả về số dòng nhiều hơn dự kiến. Kết quả thực tế phụ thuộc dialect, cấu trúc statement, các điều kiện bổ sung và quyền của role đang thực thi.

Điều đáng chú ý không phải khả năng ghép được một payload duy nhất. **Chỉ cần giá trị thay đổi ngữ nghĩa của một câu SQL** là đủ gây lỗi, ngay cả khi driver hoặc database chặn việc thực hiện nhiều câu lệnh nối bằng dấu chấm phẩy. Hãy kiểm tra câu lệnh cuối cùng được function tạo ra, không chỉ lớp API gọi nó.

| Điểm trong hệ thống | Có thể đúng nhưng vẫn chưa đủ | Rủi ro còn lại |
| --- | --- | --- |
| HTTP handler | Validate `status` là string | String vẫn có thể chứa ký tự SQL |
| Backend → DB | Gọi function qua parameterized query | Function có thể dựng raw SQL từ giá trị |
| Function | Dùng `EXECUTE` để tạo query | Nếu nối giá trị vào source SQL, có injection |
| Database permissions | Role chỉ có `SELECT` | Dữ liệu nằm trong phạm vi `SELECT` vẫn có thể bị đọc sai |
| Output | API chỉ trả con số đếm | Số lượng có thể tiết lộ thông tin hoặc phá logic nghiệp vụ |

Một enum trạng thái được kiểm tra nghiêm ngặt sẽ loại bỏ nhiều payload trong ví dụ cụ thể, nhưng **không nên chỉ dựa vào allowlist đầu vào để chứng minh một điểm ghép SQL tổng quát an toàn**. Mã cần được thiết kế để giá trị không thể trở thành cú pháp.

## 4. Ưu tiên SQL tĩnh trong function khi không cần cấu trúc động

Trong PL/pgSQL, với truy vấn SQL thông thường, không có lý do dùng `EXECUTE` chỉ để thay một giá trị `status`. Hãy viết SQL tĩnh:

```sql
CREATE OR REPLACE FUNCTION app.count_orders_by_status(
    p_tenant_id uuid,
    p_status text
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_count bigint;
BEGIN
    IF p_status IS NULL
       OR p_status NOT IN ('pending', 'paid', 'cancelled') THEN
        RAISE EXCEPTION 'Invalid order status'
            USING ERRCODE = '22023';
    END IF;

    SELECT count(*)
      INTO v_count
      FROM app.orders AS o
     WHERE o.tenant_id = p_tenant_id
       AND o.status = p_status;

    RETURN v_count;
END;
$$;
```

Ở đây PostgreSQL xử lý tham chiếu tới biến PL/pgSQL `p_tenant_id` và `p_status` dưới dạng giá trị trong **câu lệnh SQL tĩnh**, không phải dựng chuỗi lệnh chứa nội dung hai biến. Dùng tiền tố `p_` và đặt alias `o.` cho cột giúp tránh tình huống tên biến trùng tên cột gây hiểu nhầm hoặc lỗi phân giải tên.

**Chú ý phân quyền:** Function nhận `p_tenant_id` từ caller chỉ kiểm tra nó có dạng UUID do khai báo kiểu tham số; nó **không biết caller có quyền trên tenant đó**. Backend phải lấy tenant từ danh tính đã xác thực hoặc áp dụng cơ chế phân quyền ở database. `SECURITY INVOKER` làm function chạy với quyền caller, nhưng cũng không tự tạo ra quyền theo tenant.

### Khi nào nên tránh procedure?

Nếu cùng truy vấn có thể thực hiện bằng ORM/SQL tĩnh trong service với parameter binding và authorization rõ ràng, stored procedure không mặc nhiên an toàn hay dễ bảo trì hơn. Chọn location của logic theo nhu cầu hiệu năng, consistency, transaction và kiến trúc; **đặt đúng ranh giới tin cậy và quyền** mới quyết định mức độ an toàn.

## 5. Khi phải dùng dynamic SQL: EXECUTE ... USING cho giá trị

Có những tình huống cần thay phần cấu trúc của truy vấn, chẳng hạn chọn một bảng trong tập đã được phê duyệt. Khi đó PL/pgSQL `EXECUTE` nhận một chuỗi SQL động. Các **giá trị** bên trong câu SQL vẫn có thể và nên được bind bằng `USING`:

```sql
CREATE OR REPLACE FUNCTION app.count_orders_dynamic(
    p_tenant_id uuid,
    p_status text
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_count bigint;
BEGIN
    EXECUTE
        'SELECT count(*) FROM app.orders ' ||
        'WHERE tenant_id = $1 AND status = $2'
    INTO v_count
    USING p_tenant_id, p_status;

    RETURN v_count;
END;
$$;
```

Trong đoạn trên:

- `$1` và `$2` nằm **bên trong chuỗi dynamic SQL**; chúng được gắn với `p_tenant_id` và `p_status` thông qua `USING`.
- Dấu nháy trong `p_status` vẫn được đưa vào như một **giá trị SQL**, không trở thành dấu nháy đóng string literal của câu SQL.
- Phần SQL được nối chỉ từ các **literal cố định** do lập trình viên viết.
- Thực tế ví dụ này **không cần dynamic SQL**; mục đích là minh họa cơ chế `EXECUTE ... USING`.

Trong PL/pgSQL, `EXECUTE ... USING` áp dụng cho các tham số giá trị trong những statement hỗ trợ cơ chế này. Với cấu trúc SQL như tên bảng/cột, không thể truyền một identifier chỉ bằng placeholder `$1`. Ngoài ra, khi làm dynamic SQL với các lệnh DDL/utility, phải hiểu cú pháp và giới hạn của từng loại lệnh; **đừng coi `USING` là bộ máy parameterize mọi vị trí SQL**.

### Cú pháp dễ nhầm

```sql
-- KHÔNG ĐÚNG: $1 ở đây không phải tên bảng trong FROM.
EXECUTE 'SELECT count(*) FROM $1' USING 'app.orders';

-- ĐÚNG VỀ PHÂN TÁCH GIÁ TRỊ:
EXECUTE 'SELECT count(*) FROM app.orders WHERE status = $1'
    INTO v_count USING p_status;
```

Đoạn đầu không biến giá trị `'app.orders'` thành identifier. Đoạn sau sử dụng `$1` đúng vị trí của một biểu thức giá trị. Đây cũng là nguyên tắc khi gọi prepared statements trong code ứng dụng.

## 6. Identifier động: allowlist và format('%I') thay vì raw string

Nếu function phải chọn một trong hai bảng `app.orders` và `app.archived_orders`, hãy để caller cung cấp **business key**, không cho truyền trực tiếp SQL fragment:

```sql
CREATE OR REPLACE FUNCTION app.count_orders_in_dataset(
    p_dataset text,
    p_tenant_id uuid,
    p_status text
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    v_table text;
    v_count bigint;
BEGIN
    CASE p_dataset
        WHEN 'current' THEN v_table := 'orders';
        WHEN 'archive' THEN v_table := 'archived_orders';
        ELSE
            RAISE EXCEPTION 'Unsupported dataset'
                USING ERRCODE = '22023';
    END CASE;

    EXECUTE format(
        'SELECT count(*) FROM %I.%I ' ||
        'WHERE tenant_id = $1 AND status = $2',
        'app',
        v_table
    )
    INTO v_count
    USING p_tenant_id, p_status;

    RETURN v_count;
END;
$$;
```

Hàm trên chỉ chọn hai tên bảng được lập trình viên định nghĩa. `format('%I')` xử lý cú pháp **identifier**; `USING` xử lý **giá trị**. Bảng phải tồn tại và có các cột tương ứng; việc được phép chọn dataset `archive` cũng cần kiểm tra quyền của caller/tenant theo nghiệp vụ và DB role.

| Thành phần | Nguồn được chấp nhận | Cách đặt vào SQL |
| --- | --- | --- |
| Dataset key `current` / `archive` | Enum/allowlist đã kiểm tra | Ánh xạ sang tên bảng do ứng dụng quản lý |
| Schema và table | Identifier được chọn từ cấu hình/metadata tin cậy | Quote **từng** identifier bằng `%I.%I` |
| `tenant_id` | Principal hoặc cơ chế xác thực có thẩm quyền | `$1` qua `USING` |
| `status` | Giá trị đầu vào sau validation | `$2` qua `USING` |
| Hướng `ASC` / `DESC` | Enum được phép | SQL literal cố định, không dùng `%I` hay `$1` |

**Phân biệt:** `format('%I', 'app.orders')` tạo **một identifier** có dấu chấm trong tên, khác với `format('%I.%I', 'app', 'orders')` tạo tên bảng kèm schema. `%L` của PostgreSQL là quoting cho **literal value**, không phải identifier; `%s` chèn text mà không identifier-quote. Tốt nhất dùng `USING` để bind các giá trị trong dynamic DML thay vì tự quote literal.

Chỉ dùng `quote_ident` hoặc `%I` mà không áp dụng allowlist và phân quyền vẫn có thể cho phép caller truy cập một bảng **có tên hợp lệ nhưng không được phép**. Escape cú pháp identifier và authorization là hai trách nhiệm khác nhau.

## 7. SECURITY INVOKER và SECURITY DEFINER: injection có thể trở thành leo thang quyền

PostgreSQL phân biệt hai cơ chế quan trọng:

- **`SECURITY INVOKER`** (mặc định): function chạy với quyền của role gọi nó. Nếu caller không thể đọc một bảng thì function thông thường cũng không thể dùng quyền cao hơn để đọc bảng đó.
- **`SECURITY DEFINER`**: function chạy với quyền của **role sở hữu function**. Đây là cơ chế có chủ đích để thực hiện thao tác được ủy quyền qua một điểm vào hẹp, nhưng trở thành nguy hiểm khi phần thân chứa dynamic SQL không an toàn.

Giả sử một function `SECURITY DEFINER` có quyền đọc bảng dữ liệu nhạy cảm, nhận `p_filter` rồi nối vào `WHERE`. Nếu caller chỉ có quyền `EXECUTE` function, hắn vẫn có thể điều khiển truy vấn được thực thi **với quyền của function owner**. Đây là trường hợp injection cộng với quyền quá rộng tạo ra rủi ro vượt quyền.

```mermaid
flowchart TD
    U["Caller ít quyền"] --> F["SECURITY DEFINER function"]
    F --> Q{"Có ghép input vào SQL động?"}
    Q -->|"Có"| V["Truy vấn sai có thể chạy bằng quyền function owner"]
    Q -->|"Không"| S["Truy vấn đã kiểm soát; policy nghiệp vụ vẫn cần"]
    V --> D[("Bảng / function nằm trong phạm vi owner")]
    S --> D
```

**Giảm thiểu theo nhiều lớp:**

1. Ưu tiên `SECURITY INVOKER` khi không cần nâng quyền.
2. Nếu phải dùng `SECURITY DEFINER`, cho function một **owner chuyên dụng**, không là superuser, không sở hữu toàn bộ dữ liệu hoặc được cấp quyền vượt nhu cầu.
3. Chỉ cấp `EXECUTE` cho các role thực sự được phép gọi; thu hồi quyền mặc định của `PUBLIC`.
4. Không ghép input thành SQL; dùng query tĩnh, hoặc `EXECUTE ... USING` và allowlist identifier.
5. Bảo vệ `search_path`, phân giải tên object và lời gọi function khác để tránh chạy nhầm object do caller điều khiển.
6. Kiểm tra tenant, đối tượng và trạng thái nghiệp vụ bằng dữ liệu có thẩm quyền; không coi UUID hợp lệ hoặc lời khai `role=admin` là bằng chứng phân quyền.

### Ví dụ DEFInER chỉ dành cho tác vụ báo cáo đặc quyền

Giả sử một service quản trị nội bộ thật sự được phép xem tổng số đơn hàng theo trạng thái **trên toàn hệ thống**. Không mở chức năng đó cho client thông thường. Function được tạo trong transaction để việc thu hồi quyền `EXECUTE` mặc định và cấp quyền đích diễn ra cùng một thao tác triển khai:

```sql
BEGIN;

CREATE OR REPLACE FUNCTION app.ops_count_orders(p_status text)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    v_count bigint;
BEGIN
    IF p_status IS NULL
       OR p_status NOT IN ('pending', 'paid', 'cancelled') THEN
        RAISE EXCEPTION 'Invalid status'
            USING ERRCODE = '22023';
    END IF;

    SELECT count(*) INTO v_count
    FROM app.orders AS o
    WHERE o.status = p_status;

    RETURN v_count;
END;
$$;

-- Quy trình triển khai phải sở hữu/cấu hình owner ít quyền.
-- Role app_report_owner và reporting_service phải được tạo trước.
ALTER FUNCTION app.ops_count_orders(text) OWNER TO app_report_owner;

REVOKE ALL ON FUNCTION app.ops_count_orders(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.ops_count_orders(text)
    TO reporting_service;

COMMIT;
```

Đoạn code là mẫu minh họa, không phải migration cắm vào môi trường bất kỳ. `app_report_owner` phải có quyền sở hữu function theo quy trình triển khai và chỉ có quyền `SELECT` cần thiết đối với `app.orders`; tránh cấp quyền `BYPASSRLS`, superuser hoặc quyền thay đổi schema. `reporting_service` phải là danh tính service quản trị đã xác thực và được kiểm soát, **không phải một role dùng chung cho mọi kết nối người dùng**.

Function cố định bảng `app.orders`, không chấp nhận tên bảng do caller chọn, không nối input vào SQL và giới hạn `search_path`. Nếu người dùng cuối cần báo cáo theo tenant, hãy xây một hàm **khác** với chính sách tenant/row authorization riêng; không dùng hàm đếm toàn hệ thống rồi trông chờ frontend lọc kết quả.

### search_path, object shadowing và function hijacking

Trong PostgreSQL, tên bảng/function không được schema-qualify có thể được phân giải theo `search_path`. Một schema mà caller có quyền tạo object hoặc một temporary object có thể gây sai khác khi function quyền cao dùng tên không đủ điều kiện.

Vì vậy, một `SECURITY DEFINER` được thiết kế chặt nên dùng **schema-qualified names** cho những object quan trọng, cấu hình `SET search_path` chỉ chứa schema tin cậy và đặt `pg_temp` sau schema tin cậy khi cần. Ví dụ ở trên dùng `app.orders` và các built-in theo phạm vi `pg_catalog`. Việc khóa search path không thay thế audit các function, operator và object khác được gọi trong thân function; đặc biệt cần xem các thành phần có thể bị caller kiểm soát.

### RLS và ngữ cảnh tenant

Row-Level Security (RLS) có thể bổ sung cô lập tenant, nhưng PostgreSQL có các trường hợp được miễn chính sách, chẳng hạn superuser, role có `BYPASSRLS` và thông thường table owner (trừ những cấu hình bổ sung như `FORCE ROW LEVEL SECURITY`). Một `SECURITY DEFINER` chạy dưới role sở hữu bảng có thể tạo khác biệt so với role gọi.

Nếu hệ thống truyền tenant qua session setting do application tự gán, phải xét liệu role thực thi SQL có thể thay đổi setting đó hay không. **Session setting không tự là bằng chứng phân quyền trước khả năng chạy SQL tùy ý.** Phòng vệ SQL injection, quyền DB và cách xác định tenant phải được thiết kế đồng bộ.

## 8. Đừng chỉ rà soát procedure ở tầng gọi

Một API Java, Node.js hoặc Python có thể gọi stored procedure một cách an toàn về cú pháp, nhưng vẫn có điểm injection trong các lớp sâu hơn.

```ts
// Backend dùng bind parameter, không có injection trực tiếp ở lệnh gọi.
await pool.query(
  "SELECT app.count_orders_in_dataset($1, $2, $3)",
  [validatedDataset, principal.tenantId, validatedStatus]
);
```

Đây là một lớp bảo vệ đúng, nhưng cần truy tiếp:

- `count_orders_in_dataset` có sử dụng SQL động không?
- Tên bảng và trường lựa chọn có nằm trong allowlist không?
- Các giá trị trong dynamic SQL có đi qua `USING` hoặc cơ chế bind tương ứng không?
- Function gọi function khác, trigger, extension hoặc truy vấn view có quyền cao không?
- Role nào là **effective execution role**? Function có `SECURITY DEFINER` không?
- Có thể truy cập bảng, hàng hoặc tenant khác với mục đích của API không?

Điểm kiểm tra không dừng lại ở source của API. Với stored procedure, **toàn bộ chuỗi thực thi trong DB** là một phần của bề mặt tấn công.

### Second-order injection từ dữ liệu đã lưu

Giả sử một bảng cấu hình chứa `report_filter` hoặc `source_table` do người dùng hoặc hệ thống đối tác từng ghi. Việc lưu giá trị này bằng prepared statement **không làm nó đáng tin cậy**. Một batch job đọc lại trường cấu hình rồi ghép nó vào `EXECUTE` có thể gây **second-order SQL injection**: dữ liệu chỉ trở thành câu lệnh tại thời điểm sử dụng về sau.

```text
Client/đối tác → lưu filter trong DB bằng parameter
          ↓
Batch job đọc filter từ DB
          ↓
Function nối filter vào dynamic SQL
          ↓
SQL injection xuất hiện ở bước sử dụng lần hai
```

Do đó, khi truy ngược nguồn của dynamic SQL, đừng dừng ở câu “dữ liệu lấy từ bảng nội bộ”. Cần biết ai có thể ghi bảng đó, giá trị được cập nhật như thế nào, và function dùng nó như **dữ liệu** hay **cú pháp**.

## 9. Các cách phòng thủ không thể thay thế nhau

| Biện pháp | Giải quyết | Không tự giải quyết |
| --- | --- | --- |
| SQL tĩnh trong function | Không phải dựng cú pháp SQL từ input cho nhu cầu chỉ thay value | Quyền đối tượng hoặc hiển thị HTML |
| `EXECUTE ... USING` | Bind giá trị trong dynamic SQL của PL/pgSQL | Tên bảng/cột, keyword hoặc fragment cấu trúc |
| Allowlist identifier | Chọn tập bảng/cột/nhánh truy vấn đã được duyệt | Quyền của caller trên từng tài nguyên nếu không kiểm tra |
| `format('%I')` / `quote_ident` | Quote identifier đúng cú pháp PostgreSQL | Không chứng minh identifier được phép |
| Parameterized call từ backend | Ngăn injection ở câu gọi function | Injection bên trong function |
| `SECURITY INVOKER` | Sử dụng quyền caller thay vì nâng quyền của owner | Caller vẫn có thể được cấp quyền quá rộng |
| `SECURITY DEFINER` thiết kế chặt | Tạo một cổng quyền hẹp cho tác vụ cần quyền đặc biệt | Có thể mở rộng hậu quả injection nếu code/owner/policy sai |
| DB grants/RLS | Giới hạn bảng, hàng, action theo cấu hình | Không loại bỏ cú pháp injection; có ngoại lệ và điều kiện cấu hình |
| Input validation | Từ chối kiểu/enum/range ngoài contract | Text hợp lệ vẫn có thể nguy hiểm nếu ghép vào SQL |
| Timeout, quota, audit | Hạn chế/quan sát lạm dụng tài nguyên và điều tra | Không tự bảo đảm truy vấn không bị thao túng |

Một ứng dụng có thể sử dụng **tất cả** các biện pháp phù hợp cùng lúc: input contract rõ ràng, query tĩnh hoặc parameterization, allowlist cho identifier, phân quyền đối tượng, quyền DB tối thiểu, hạn chế tài nguyên và kiểm thử thực tế.

## 10. Sự khác biệt giữa các hệ quản trị cơ sở dữ liệu

Khái niệm **“giá trị được bind, cấu trúc được chọn từ code”** áp dụng rộng rãi, nhưng cú pháp và khả năng của DBMS khác nhau.

### PostgreSQL: PL/pgSQL

- SQL tĩnh với biến PL/pgSQL là lựa chọn ưu tiên khi cấu trúc không đổi.
- Dynamic SQL: `EXECUTE command_string INTO ... USING ...`; `USING` bind **value**.
- Identifier động: `format('%I', name)` hoặc `quote_ident`, kết hợp allowlist.
- Quyền function: `SECURITY INVOKER` / `SECURITY DEFINER`, `GRANT EXECUTE`, `search_path` và RLS.
- Với DDL hoặc utility statements, không mặc định rằng mọi placeholder hoạt động giống truy vấn dữ liệu; cân nhắc API chuyên dụng và quoting identifier.

### SQL Server: T-SQL

SQL Server có dynamic SQL và `sp_executesql` để tách statement khỏi **giá trị tham số**:

```sql
-- T-SQL: tham số giá trị tách khỏi chuỗi dynamic SQL.
DECLARE @sql nvarchar(max) =
    N'SELECT COUNT(*) FROM dbo.Orders ' +
    N'WHERE TenantId = @tenant AND Status = @status';

EXEC sys.sp_executesql
    @sql,
    N'@tenant uniqueidentifier, @status nvarchar(20)',
    @tenant = @TenantId,
    @status = @Status;
```

Ví dụ giả định `@TenantId` và `@Status` đã tồn tại trong procedure hoặc batch và được xác định bởi contract/authorization thích hợp. Nếu cần tên bảng động, `@tenant` không thay thế được identifier; cân nhắc allowlist và `QUOTENAME` cho identifier, không nối raw table name. SQL Server có các cơ chế quyền như `EXECUTE AS` và ownership chaining; khi đánh giá privilege escalation phải xét mô hình quyền của hệ quản trị này, không áp đặt trực tiếp giả định PostgreSQL.

### Oracle và MySQL

- **Oracle PL/SQL:** có `EXECUTE IMMEDIATE ... USING` để bind giá trị trong dynamic SQL. Với identifier, phải có allowlist và cơ chế kiểm tra tên phù hợp (ví dụ các chức năng thuộc `DBMS_ASSERT` khi áp dụng đúng mục đích); vẫn cần kiểm tra quyền thực thi.
- **MySQL:** stored program có thể sử dụng prepared statements ở các ngữ cảnh được hỗ trợ; cơ chế parameter marker dành cho giá trị, không thay tên bảng. Stored routines có ngữ cảnh `SQL SECURITY DEFINER` hoặc `INVOKER` và giới hạn riêng của SQL động; cần review theo phiên bản, loại routine và cấu hình thực tế.

Không chép nguyên code `EXECUTE ... USING`, placeholder hoặc quy tắc identifier quoting từ DBMS này sang DBMS khác. Dùng **tài liệu của chính dialect/provider đang triển khai** và integration test để xác minh chức năng và quyền hiệu lực.

## 11. Những sai lầm thường gặp khi dùng function/procedure

| Sai lầm | Nguyên nhân nguy hiểm | Cách sửa |
| --- | --- | --- |
| “Backend đã bind tham số khi `CALL`, nên function an toàn” | Function có thể tự nối giá trị thành dynamic SQL | Audit phần thân function và mọi lời gọi sâu |
| Nối `p_status` vào chuỗi `EXECUTE` | Giá trị có thể đổi cú pháp điều kiện | SQL tĩnh hoặc `EXECUTE ... USING` |
| `EXECUTE 'SELECT ... FROM $1' USING table_name` | `$1` là vị trí **value**, không phải table identifier | Mapping table key, quote identifier bằng `%I` |
| Dùng `format('%s', p_table)` với dữ liệu ngoài | `%s` chèn nguyên văn, không quote identifier | Allowlist và `%I` cho identifier |
| Dùng `format('%I', 'app.orders')` cho schema.table | Trở thành một identifier có dấu chấm, không phải hai identifier | `format('%I.%I', 'app', 'orders')` |
| Chỉ `quote_ident`, không authorize | Có thể chọn bảng thật nhưng **không được phép** | Business key, metadata tin cậy, kiểm tra quyền |
| Function chạy `SECURITY DEFINER` với owner quản trị | Lỗi injection có thể chạy với quyền quá rộng | INVOKER khi có thể, owner riêng ít quyền |
| `SECURITY DEFINER` để search path tùy ý | Có thể tham chiếu nhầm object hoặc function trong schema không tin cậy | Khóa search path, schema-qualify, kiểm soát schema writable |
| Không thu hồi `EXECUTE` từ `PUBLIC` | Caller không dự kiến có thể gọi function có quyền đặc biệt | `REVOKE` và `GRANT` theo role trong quy trình triển khai |
| Chỉ kiểm tra UUID tenant đúng format | UUID hợp lệ không chứng minh quyền tenant | Tenant từ auth hoặc policy DB có thẩm quyền |
| Dùng RLS mà không hiểu effective role | Function owner/BYPASSRLS có thể không chịu cùng chính sách | Kiểm thử effective permissions và cấu hình RLS |
| Tin giá trị cấu hình đọc lại từ bảng | Dữ liệu có thể do người ngoài ghi từ trước | Coi mọi nguồn input là không tin cậy tại SQL sink |
| Chặn vài chuỗi như `DROP`, `OR`, `--` | Biến thể cú pháp khác vẫn có thể tác động truy vấn | Cấu trúc tách dữ liệu, validate theo contract |
| Trả nguyên lỗi SQL và nội dung câu lệnh | Tiết lộ schema, query, thông tin nội bộ | Lỗi public ổn định, log được kiểm soát |

### SQL injection có thể xảy ra mà không dùng EXECUTE

Cần phân biệt lỗi SQL injection với **lỗi thiết kế truy vấn**. Một function SQL tĩnh nhưng nhận `p_tenant_id` do client tùy ý cung cấp có thể đọc sai tenant: đó thường là lỗi authorization, không nhất thiết là SQL injection. Tương tự, function dùng `SELECT *` và trả dữ liệu rộng hơn nhu cầu có thể lộ thông tin dù không có nối chuỗi.

Mặt khác, một function SQL tĩnh có thể gọi một function khác dựng SQL động, hoặc gọi code phía ngoài database. Khi đó injection vẫn tồn tại trong chuỗi thực thi. Đánh giá bảo mật cần xác định **điểm dữ liệu được diễn giải thành cú pháp**, không chỉ tìm đúng từ khóa `EXECUTE` trong một file.

## 12. Kiểm thử SQL injection trong function

Một bộ kiểm thử tốt cần có **hai chiều**: yêu cầu hợp lệ hoạt động đúng và dữ liệu độc hại không thể đổi cấu trúc SQL, truy cập bảng trái quyền hoặc tạo side effect. Chạy các test có payload injection trên **database thử nghiệm cô lập**, không trên dữ liệu production.

| Tình huống | Dữ liệu đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Giá trị hợp lệ | `p_status = 'paid'` | Đếm đúng bản ghi của status và tenant được phép |
| Dấu nháy trong string | `O'Reilly` ở trường text thích hợp | Được coi như một giá trị; không đổi cấu trúc SQL |
| Biểu thức boolean lồng trong input | `paid' OR TRUE --` | Không thay đổi mệnh đề `WHERE` khi dùng binding |
| Dấu chấm phẩy, comment | Input chứa `;` hoặc `--` | Không chèn thêm lệnh/câu SQL |
| Input ngoài enum | `p_status = 'unknown'` | Reject có kiểm soát nếu function có contract enum |
| NULL | `p_status = NULL` | Theo contract: reject hoặc xử lý đúng ngữ nghĩa; không tự biến thành bộ lọc mở |
| Identifier lạ | `p_dataset = 'internal_tokens'` | Bị từ chối bởi allowlist |
| Fragment thay tên bảng | `p_dataset = 'orders JOIN ...'` | Không đi vào source SQL |
| Ký tự đặc biệt trong identifier hợp lệ | Tên bảng có khoảng trắng trong metadata đáng tin | Quote identifier đúng dialect; không thành nhiều token SQL |
| Tenant khác | UUID của tenant B khi principal thuộc A | Không trả dữ liệu B; policy backend/DB từ chối |
| Role không được gọi function | Caller thiếu quyền `EXECUTE` | DB từ chối |
| Role thiếu `SELECT` | Function `SECURITY INVOKER` truy cập bảng cấm | DB từ chối |
| Function `SECURITY DEFINER` | Caller có `EXECUTE` nhưng không được quyền dữ liệu vượt phạm vi | Function chỉ trả kết quả được policy cho phép |
| search_path giả mạo | Caller có object trùng tên trong schema writable | Không làm function gọi nhầm object |
| Dữ liệu lưu từ trước | Filter từ DB bị chứa chuỗi giống cú pháp SQL | Dùng binding/allowlist ở thời điểm chạy |
| Lỗi DB tạm thời | Timeout, deadlock, mất kết nối | Xử lý lỗi hệ thống, không tự retry vô hạn hoặc đổi sang role quản trị |

### Ví dụ kiểm thử hành vi

Giả sử `app.orders` trong DB thử nghiệm có ba dòng:

- Hai đơn thuộc tenant A: một `paid`, một `pending`.
- Một đơn thuộc tenant B: trạng thái `paid`.

Gọi `app.count_orders_by_status(tenant_A, 'paid')` phải trả `1`, không phải `2`; gọi với `status` sai enum phải báo lỗi validation; gọi từ role không có quyền bảng trong chế độ `SECURITY INVOKER` phải thất bại. Từ phía service, cố yêu cầu tenant B khi đã xác thực là tenant A phải bị từ chối **trước hoặc tại ranh giới phân quyền**, dù `tenant_B` là UUID hợp lệ.

Với function dynamic, thử `p_dataset` không thuộc allowlist và xác nhận không có lệnh tùy ý được chạy. Với `EXECUTE ... USING`, có thể chọn một trường văn bản tự do hợp lệ cho phép chứa dấu nháy hoặc dấu chấm phẩy để chứng minh chuỗi đó được coi như **một giá trị**. Không chỉ so sánh HTTP status: hãy kiểm tra dữ liệu DB, các bảng ngoài phạm vi và những side effect liên quan.

### Kiểm tra SQL cuối cùng và quyền hiệu lực

Một cách kiểm tra bổ trợ trong môi trường thử nghiệm là log hoặc quan sát statement template mà function sử dụng, cùng loại tham số đã được bind. Không nên log giá trị nhạy cảm nguyên văn, SQL text chứa secret hoặc thông tin định danh người dùng vào log ứng dụng. Một snapshot của SQL template có thể giúp phát hiện việc lập trình viên vô tình thay `USING` bằng nối chuỗi.

Để chứng minh **least privilege**, integration test phải chạy bằng role tương đương production, bao gồm quyền `EXECUTE`, `SELECT`, quyền kế thừa, `search_path` và RLS thực tế. Mock database có thể xác nhận lời gọi function nhưng không chứng minh function owner có hay không có quyền nguy hiểm.

## 13. Checklist review function/procedure trong codebase

1. **Phạm vi:** Function được gọi qua endpoint, queue, ORM, trigger hay batch nào? Có nhận dữ liệu bên ngoài trực tiếp hoặc gián tiếp không?
2. **Nguồn dữ liệu:** Những chuỗi đi vào phần thân có đến từ payload, cột DB, metadata, file hoặc thông điệp không tin cậy không?
3. **SQL động:** Có `EXECUTE`, `EXEC`, `sp_executesql`, `EXECUTE IMMEDIATE` hoặc API tương đương không?
4. **Giá trị:** Mọi biến xuất hiện ở vị trí value đã dùng SQL tĩnh hoặc binding thích hợp (`USING`/parameter API) thay vì nối chuỗi chưa?
5. **Cấu trúc:** Tên schema, bảng, cột, `ORDER BY`, keyword và điều kiện động có xuất phát từ allowlist/metadata đáng tin, được quote đúng dialect không?
6. **Phân quyền:** Caller có quyền trên tenant, dataset và hành động thực sự không? Function có tự tin vào role/tenant do input khai báo không?
7. **Effective role:** Function chạy INVOKER hay DEFINER? Owner có phải superuser, table owner, role `BYPASSRLS` hoặc được cấp quyền rộng không?
8. **Điểm vào function:** Quyền `EXECUTE` có bị mở cho `PUBLIC` hay role không cần thiết không? Quyền cấp tạm thời có được thu hồi không?
9. **Object resolution:** `search_path` và các tên object/function trong phần thân có an toàn khi caller có quyền tạo object ở schema khác hoặc temporary schema không?
10. **Downstream:** Function có gọi function khác, trigger, extension, external program hoặc dịch vụ có quyền cao hơn không?
11. **Giới hạn:** Query có thể chạy quá lâu, quét quá nhiều hàng, giữ lock dài hoặc phát sinh tài nguyên không giới hạn không?
12. **Dữ liệu đầu ra:** Kết quả có lộ bảng/cột nhạy cảm hoặc đi vào HTML/template/AI tool mà không có phòng vệ đúng ngữ cảnh không?
13. **Lỗi và log:** Có phân biệt invalid input, forbidden và lỗi hệ thống; tránh đưa query/stack trace/secret ra client chưa?
14. **Kiểm thử:** Có test cả input hợp lệ, payload injection, quyền role thực tế, cross-tenant và second-order injection không?

## 14. Bài tập tự đánh giá

**Tình huống 1.** Backend dùng `SELECT app.search_orders($1)` với bind parameter. Phần thân `search_orders` gọi `EXECUTE '... WHERE customer = ''' || p_customer || ''''`. Backend đã phòng SQL injection đầy đủ chưa?

**Trả lời:** Chưa. Câu gọi bên ngoài được parameterize, nhưng câu SQL mới được dựng trong function vẫn nội suy dữ liệu. Cần SQL tĩnh hoặc `EXECUTE ... USING` cho `p_customer`.

**Tình huống 2.** Trong PL/pgSQL, muốn người dùng chọn `orders` hoặc `archived_orders`, developer viết `EXECUTE 'SELECT ... FROM $1' USING p_table`. Vì sao không hoạt động?

**Trả lời:** Placeholder `$1` dành cho giá trị trong biểu thức, không phải tên bảng trong `FROM`. Nên nhận business key qua allowlist, ánh xạ sang identifier cố định và `format('%I.%I', schema, table)` nếu cần dựng tên bảng.

**Tình huống 3.** Function không nối chuỗi, dùng query tĩnh nhưng chạy `SECURITY DEFINER` và cho phép caller gửi bất kỳ `tenantId` nào. Có thể phát sinh vấn đề gì?

**Trả lời:** Có thể là **lỗi phân quyền** nghiêm trọng: query vẫn an toàn trước SQL injection nhưng caller có thể yêu cầu dữ liệu tenant khác trong phạm vi owner. Cần kiểm tra quyền tenant từ nguồn có thẩm quyền, giới hạn owner/`EXECUTE` và thiết kế chính sách dữ liệu rõ ràng.

**Tình huống 4.** Một function dùng `format('%I', p_table)` và không có injection phá cú pháp. Client vẫn chọn được bảng chứa secret mà DB owner có quyền đọc. Có an toàn không?

**Trả lời:** Không. Identifier quoting giữ đầu vào thành một identifier, nhưng không đảm bảo **quyền chọn tài nguyên**. Cần allowlist/authorization, DB grants giới hạn và tránh `SECURITY DEFINER` quyền quá rộng.

**Tình huống 5.** Một batch job lấy chuỗi `filter` từ bảng cấu hình, sau đó nối vào dynamic SQL. Vì sao việc giá trị đã được lưu bằng prepared statement không đảm bảo an toàn?

**Trả lời:** Prepared statement chỉ bảo vệ thao tác **ghi dữ liệu ban đầu**. Khi batch job đọc và chuyển nội dung đó thành cú pháp truy vấn, nó tạo ra **second-order SQL injection**. Cần áp dụng validation và binding tại điểm sử dụng về sau.

## 15. Tóm tắt nguyên tắc thực hành

Từ một stored procedure an toàn về mặt chống injection, ta cần nhìn thấy những thuộc tính sau:

1. **Cấu trúc query được kiểm soát:** ưu tiên SQL tĩnh; các nhánh dynamic SQL chỉ chọn cấu trúc do ứng dụng định nghĩa.
2. **Giá trị không bị nội suy thành code:** dùng biến SQL tĩnh hoặc `EXECUTE ... USING` / parameter API đúng dialect.
3. **Identifier được quyết định và quote đúng cách:** allowlist + `format('%I')`/API tương ứng; không nhầm identifier với bind value.
4. **Quyền chạy có giới hạn:** `SECURITY INVOKER` khi có thể; `SECURITY DEFINER` chỉ khi thật sự cần, owner ít quyền, `EXECUTE` được kiểm soát và `search_path` an toàn.
5. **Quyền nghiệp vụ được kiểm tra độc lập:** tenant, đối tượng, action và trạng thái phải dựa trên danh tính và dữ liệu có thẩm quyền.
6. **Kiểm thử trên đường thực thi thật:** bao gồm function gọi function, dữ liệu đã lưu, quyền DB, RLS, lỗi và side effect.

**Ghi nhớ:** SQL injection có thể nằm **bên trong function**, dù backend đã gọi function bằng prepared statement. Stored procedure là một vị trí đặt logic, không phải hàng rào bảo mật tự động. Chỉ khi dữ liệu không tin cậy được giữ ở vai trò **giá trị**, cấu trúc SQL được kiểm soát và quyền thực thi được giới hạn, function mới góp phần xây dựng hệ thống chống injection đúng cách.
