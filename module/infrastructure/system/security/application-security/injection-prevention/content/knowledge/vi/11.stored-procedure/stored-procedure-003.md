# Procedure privilege: thiết kế quyền thực thi stored procedure an toàn

> **Chương:** Stored procedure  
> **Bài học:** Procedure privilege  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Module bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection; đồng thời nhấn mạnh tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài này tập trung vào **đặc quyền của stored procedure/routine**, đặc biệt khi procedure là ranh giới giữa code ứng dụng và dữ liệu nhạy cảm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **quyền gọi procedure** với **quyền thao tác bảng/tài nguyên** mà procedure sử dụng.
2. Giải thích **definer-rights** và **invoker-rights** cùng tác động của chúng tới phạm vi thực thi khi xảy ra injection hoặc lỗi phân quyền.
3. Thiết kế quyền `EXECUTE`, chủ sở hữu routine, quyền schema/bảng và tài khoản ứng dụng theo **least privilege**.
4. Nhận diện nguy cơ **privilege escalation** khi procedure có quyền cao xử lý dynamic SQL hoặc chọn sai đối tượng.
5. Đọc và so sánh ví dụ của PostgreSQL, MySQL, SQL Server và Oracle mà không đánh đồng cơ chế đặc quyền giữa các DBMS.
6. Xây dựng kiểm thử cho các role được phép/không được phép, quyền truy cập dữ liệu, dynamic SQL và hành vi của procedure trong môi trường triển khai.

## 1. Procedure privilege là gì?

**Stored procedure** là routine lưu trong hệ quản trị cơ sở dữ liệu (DBMS), được gọi để thực hiện một tập thao tác đã định. Một DBMS còn có thể hỗ trợ **function** có giá trị trả về, các loại routine khác, hoặc thủ tục với các đặc điểm transaction riêng. Các quy tắc phân quyền cụ thể phụ thuộc sản phẩm và phiên bản.

**Procedure privilege** là tập quyền và ngữ cảnh bảo mật quyết định:

- Ai có quyền **gọi** procedure?
- Khi procedure chạy, các câu SQL bên trong được kiểm tra bằng **quyền của ai**?
- Procedure được phép đọc, sửa hoặc xóa những bảng, cột, schema và đối tượng nào?
- Khi procedure dùng **dynamic SQL**, hệ thống có giữ được ranh giới dữ liệu/cú pháp và quyền đã dự kiến không?
- Có thể lợi dụng procedure để thực hiện hành động mà caller không có quyền trực tiếp hay không?

Ví dụ, một account ứng dụng không có quyền `UPDATE` trực tiếp trên bảng `orders` nhưng được cấp quyền `EXECUTE` lên routine `submit_order(...)`. Routine có thể thực hiện một thay đổi cụ thể mà ứng dụng cần, trong phạm vi chính sách do người quản trị xác định.

Đây có thể là một cơ chế **đóng gói quyền** rất hữu ích. Nhưng nếu routine cho phép caller đưa vào tên bảng, câu SQL tùy ý hoặc ID của người dùng khác rồi thực thi với quyền cao, nó có thể trở thành **đường leo thang đặc quyền**, thậm chí khi client không truy cập bảng trực tiếp được.

## 2. Hai lớp quyền phải tách biệt

Giả sử có procedure `app.approve_request(request_id)`:

```text
Caller: app_runtime
        |
        | Có quyền EXECUTE?
        v
Stored procedure: app.approve_request
        |
        | Thực thi theo quyền caller hay owner?
        v
UPDATE private.requests
        |
        | Quyền sửa bảng/row và chính sách tenant?
        v
Dữ liệu được cập nhật
```

Cần phân biệt:

| Lớp kiểm soát | Câu hỏi | Ví dụ |
|---|---|---|
| **Quyền gọi routine** | Caller có được phép gọi routine này? | `GRANT EXECUTE ON ...` |
| **Ngữ cảnh thực thi** | SQL bên trong chạy theo quyền caller hay principal khác? | `SECURITY INVOKER` / `SECURITY DEFINER` |
| **Quyền trên đối tượng** | Ngữ cảnh hiện hành có `SELECT/INSERT/UPDATE/DELETE` trên bảng? | GRANT hạn chế theo đối tượng |
| **Quyền nghiệp vụ** | Caller có được chấp thuận **đối tượng cụ thể** này? | Không duyệt đơn hàng của tenant khác |
| **Ranh giới cú pháp SQL** | Input có được bind hay trở thành dynamic SQL? | `EXECUTE ... USING` / `sp_executesql` |
| **Quyền bên ngoài DB** | Routine có khả năng gọi network, file, extension, job? | Chỉ cấp khi thật sự cần |

Một role có quyền `EXECUTE` không mặc nhiên được cấp quyền trực tiếp trên mọi bảng procedure chạm tới. Ngược lại, quyền `EXECUTE` có thể đủ để **gián tiếp kích hoạt** một hành động trên những bảng mà caller không được quyền truy cập trực tiếp, nếu routine chạy với quyền cao hơn.

**Nguyên tắc trọng tâm:** đánh giá **quyền hiệu lực khi chạy** (*effective privileges*), không chỉ tên tài khoản đăng nhập hoặc một câu lệnh GRANT duy nhất.

## 3. Definer-rights và invoker-rights

### 3.1. Invoker-rights: chạy trong ngữ cảnh người gọi

Với cơ chế *invoker-rights*, các quyền truy cập đối tượng do câu lệnh bên trong routine thực hiện thường được đánh giá theo **người gọi**, có tính tới quy tắc roles, ownership và cơ chế riêng của DBMS.

```text
Role A gọi routine
        |
        v
Ràng buộc quyền của A
        |
        v
Chỉ truy cập được tài nguyên A được phép
```

Ưu điểm là hạn chế việc procedure vô tình cho caller một đặc quyền mạnh hơn. Hạn chế: caller có thể phải được cấp quyền trên những bảng/đối tượng mà routine sử dụng; điều này không phù hợp với mọi mô hình đóng gói quyền.

### 3.2. Definer-rights: chạy theo quyền chủ sở hữu/principal định nghĩa

Với *definer-rights*, một phần hoặc toàn bộ phép kiểm tra quyền bên trong routine được thực hiện bằng **quyền của principal định nghĩa/được chỉ định**, tùy DBMS.

```text
Role A chỉ có quyền gọi procedure
        |
        v
Procedure chạy theo quyền của owner
        |
        v
Có thể truy cập tài nguyên A không thể truy cập trực tiếp
```

Mẫu này hữu ích khi muốn **cấp một thao tác hẹp** mà không cấp quyền bảng rộng. Tuy nhiên, chủ sở hữu procedure có quyền quá cao có thể khiến một lỗi kiểm tra tham số, dynamic SQL hoặc object authorization gây tác động lớn hơn nhiều.

### 3.3. So sánh thực hành

| Tiêu chí | Invoker-rights | Definer-rights |
|---|---|---|
| Nguồn quyền chủ đạo | Người gọi, theo quy tắc DBMS | Principal sở hữu/định nghĩa routine |
| Caller cần quyền bảng trực tiếp? | Thường có, trừ các cơ chế cấp quyền khác | Có thể không cần |
| Phù hợp | Truy vấn dựa trên quyền của chính caller | Đóng gói một thao tác đặc biệt đã giới hạn |
| Rủi ro đáng chú ý | Cấp quyền bảng rộng cho app role để procedure chạy được | Mở rộng quyền ngoài ý muốn qua procedure |
| Khi cần kiểm tra kỹ | Quyền role, tenant, query được gọi | Chủ sở hữu, schema resolution, dynamic SQL, tất cả input |
| Bảo vệ injection có tự động? | **Không** | **Không** |

Chính sách mặc định **khác nhau giữa các DBMS**. Đừng sao chép một giả định “procedure luôn chạy bằng quyền owner” hoặc “luôn chạy bằng quyền caller” sang hệ khác.

## 4. Procedure privilege liên quan gì đến injection?

Injection xảy ra khi dữ liệu không tin cậy bị diễn giải như **cú pháp/chỉ thị**. Quyền procedure quyết định **mức ảnh hưởng** khi điều đó xảy ra.

```text
API input / import / queue / DB đã lưu
                     |
                     v
           Parameter của procedure
                     |
                     v
            Validation / Authorization
                     |
            +--------+---------+
            |                  |
            v                  v
     Static SQL + bind     Dynamic SQL từ chuỗi
            |                  |
            v                  v
      Dữ liệu tách biệt     Có thể đổi cấu trúc câu SQL
            |                  |
            +--------+---------+
                     |
                     v
          Effective privilege của routine
                     |
                     v
      Dữ liệu / đối tượng / hành động bị tác động
```

Nếu procedure chạy với quyền rộng và tự nối `p_filter`, `p_table`, `p_sort` vào SQL, đầu vào có thể trở thành một đoạn truy vấn có **quyền của procedure owner**, không chỉ quyền mà caller có trực tiếp.

Ngược lại, một procedure dùng hoàn toàn static SQL và bind parameter vẫn có thể mắc lỗi **ủy quyền nghiệp vụ**: caller được chạy `approve_invoice(id)` nhưng có thể truyền ID hóa đơn của một tenant khác. Đây là lỗi kiểm soát truy cập (IDOR/BOLA), không nhất thiết là injection.

Hai yếu tố cần xử lý song song:

1. **Dữ liệu không được tự thay đổi cấu trúc truy vấn** — parameterization, allowlist, API có cấu trúc.
2. **Caller không được lợi dụng quyền procedure vượt phạm vi hành động được phép** — EXECUTE tối thiểu, owner ít quyền, kiểm tra đối tượng/tenant.

## 5. Bảng quyền mẫu cho một hệ thống

Giả sử ứng dụng có ba role:

- `report_reader`: chỉ xem thông tin báo cáo đã xuất bản.
- `job_runner`: chạy thao tác xử lý công việc nền được phê duyệt.
- `routine_owner`: sở hữu các routine giới hạn quyền và bảng liên quan; không phải superuser.

Một policy ví dụ:

| Role | Đọc bảng nội bộ trực tiếp | Gọi `get_public_price` | Gọi `set_job_priority` | Thay định nghĩa routine |
|---|---|---|---|---|
| `report_reader` | Không | Có | Không | Không |
| `job_runner` | Theo nhu cầu tối thiểu | Theo chức năng | Có | Không |
| `routine_owner` | Chỉ bảng cần thiết | Có thể | Có thể | Có trên routine được sở hữu |
| Role quản trị triển khai | Trong cửa sổ quản trị | Theo policy | Theo policy | Có qua pipeline kiểm soát |

Đây là **mô hình minh họa**, không phải cú pháp GRANT áp dụng nguyên vẹn cho mọi DBMS.

Các quyết định quan trọng:

- Quyền `EXECUTE` nên được cấp cho **role chức năng**, không tự cấp cho mọi account hoặc `PUBLIC`.
- Chủ sở hữu routine không nên là **superuser/DBA** nếu routine chỉ cần một vài quyền bảng.
- Application runtime không được có quyền **thay đổi định nghĩa routine**, chỉnh owner hoặc tạo object trong schema mà routine tin cậy.
- Cần kiểm soát khả năng **caller tác động trực tiếp/gián tiếp** tới các bảng routine sử dụng, nhất là khi dữ liệu nằm trong nhiều tenant.
- Các routine có side effect lớn, ví dụ xóa dữ liệu hoặc tạo thanh toán, cần chính sách riêng dù cùng được gọi từ một service.

## 6. PostgreSQL: SECURITY INVOKER, SECURITY DEFINER và EXECUTE

PostgreSQL hỗ trợ `SECURITY INVOKER` và `SECURITY DEFINER` trên function/procedure ở những phiên bản hỗ trợ cú pháp tương ứng.

- `SECURITY INVOKER`: mặc định; kiểm tra quyền trong ngữ cảnh người gọi.
- `SECURITY DEFINER`: routine thực thi với quyền của chủ sở hữu theo quy tắc PostgreSQL.
- Quyền `EXECUTE` trên function/procedure cho phép caller gọi routine đó.
- Tên hàm có thể **overload theo kiểu tham số**; câu GRANT/REVOKE cần chỉ đúng signature.
- PostgreSQL còn có `USAGE` trên schema; việc thấy routine trong schema và việc có quyền gọi routine là hai lớp khác nhau.

**Lưu ý quan trọng:** trong PostgreSQL, quyền `EXECUTE` cho function/procedure mới có thể được cấp mặc định cho `PUBLIC` theo default privileges. Với routine nhạy cảm, cần thu hồi quyền này **trong cùng transaction với lúc tạo** trước khi routine trở nên khả dụng cho session khác; đồng thời kiểm tra chính sách default privileges của môi trường.

### 6.1. Static SQL với SECURITY DEFINER: ví dụ có phạm vi hẹp

Giả sử `app_private.catalog_price` là bảng nội bộ chứa giá và trạng thái xuất bản. Chỉ cho application đọc **giá đang được công bố**, không cho role ứng dụng đọc trực tiếp bảng.

```sql
-- Thực thi trong migration đáng tin, với owner/role phù hợp.
BEGIN;

CREATE FUNCTION app_private.get_public_price(p_sku text)
RETURNS numeric
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, app_private, pg_temp
AS $$
    SELECT cp.public_price
    FROM app_private.catalog_price AS cp
    WHERE cp.sku = p_sku
      AND cp.is_published = true
$$;

REVOKE ALL ON FUNCTION app_private.get_public_price(text)
FROM PUBLIC;

GRANT USAGE ON SCHEMA app_private TO report_reader;

GRANT EXECUTE ON FUNCTION app_private.get_public_price(text)
TO report_reader;

COMMIT;
```

Điều kiện vận hành cần có:

1. **Owner thật của function** phải có quyền `SELECT` trên bảng tương ứng; owner chỉ cần đúng quyền đó, không nên là superuser.
2. `report_reader` không được cấp quyền `SELECT` trực tiếp trên bảng nội bộ nếu thiết kế là chỉ đọc qua function.
3. Schema `app_private` và mọi schema được dùng để phân giải tên trong function phải là **schema tin cậy**, không cho role bên ngoài tạo object tại đó.
4. Logic `is_published = true` là một ràng buộc nghiệp vụ cụ thể; nếu giá khác nhau theo tenant/customer, phải có cơ chế kiểm tra quyền tương ứng.
5. Khai báo `search_path` hạn chế khả năng tên object bị thay đổi ý nghĩa bởi schema do caller kiểm soát. Đặt `pg_temp` cuối giúp tránh một số dạng che khuất tên relation/type qua bảng tạm.
6. Cần test trên PostgreSQL version, owner, GRANT/REVOKE và schema thực tế. Đây là ví dụ **function** để minh họa cùng nguyên lý privilege áp dụng cho routine; không phải quy định rằng mọi business operation phải viết thành function.

Cần tạo sẵn schema, bảng và roles trước khi chạy đoạn này; không tự suy ra tên môi trường thật từ ví dụ.

### 6.2. Procedure có side effect giới hạn

Ví dụ một role công việc nền được quyền chỉnh độ ưu tiên các công việc đang xếp hàng:

```sql
BEGIN;

CREATE PROCEDURE app_private.set_job_priority(
    p_job_id bigint,
    p_priority integer
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, app_private, pg_temp
AS $$
BEGIN
    IF p_priority NOT BETWEEN 1 AND 5 THEN
        RAISE EXCEPTION 'priority out of range';
    END IF;

    UPDATE app_private.jobs
       SET priority = p_priority
     WHERE id = p_job_id
       AND state = 'queued';
END;
$$;

REVOKE ALL ON PROCEDURE
    app_private.set_job_priority(bigint, integer)
FROM PUBLIC;

GRANT USAGE ON SCHEMA app_private TO job_runner;
GRANT EXECUTE ON PROCEDURE
    app_private.set_job_priority(bigint, integer)
TO job_runner;

COMMIT;
```

Ở ví dụ này, `job_runner` là role nội bộ **được chính sách cho phép đổi ưu tiên của các job đang queued**. Nếu chức năng chạy cho nhiều tenant hoặc caller khác nhau, bắt buộc phải thêm kiểm tra **job ownership/tenant/role**; riêng điều kiện `state = 'queued'` không đủ cho phân quyền đa tenant.

Trong PL/pgSQL, các biến `p_job_id`, `p_priority` được tham chiếu trong **static SQL** như giá trị, không được nối vào query text. Nếu đổi đoạn `UPDATE` sang dynamic SQL, phải xem lại cơ chế bind và quyền.

**Đặc điểm PostgreSQL:** procedure `SECURITY DEFINER` và procedure có attached `SET` clause bị hạn chế thực hiện transaction control như `COMMIT`/`ROLLBACK` bên trong. Đây là chi tiết quan trọng khi triển khai workflow cần transaction riêng; không thêm transaction control vào ví dụ mà không xem tài liệu/version và nhu cầu thực tế.

## 7. PostgreSQL: search_path, schema và object shadowing

Một điểm yếu đặc thù của routine chạy với quyền owner là **tên đối tượng chưa phân giải đầy đủ** (*unqualified names*) trong SQL. PostgreSQL sử dụng `search_path` để tìm function, relation, operator và đối tượng theo quy tắc namespace tương ứng.

Nếu routine `SECURITY DEFINER` tham chiếu một tên mà caller có thể làm nó phân giải sang object do mình tạo, hành vi trong ngữ cảnh quyền cao có thể bị ảnh hưởng.

Ví dụ giả định có function định nghĩa bằng quyền cao nhưng gọi một function helper không định rõ schema:

```sql
-- Mẫu cần review: "calculate_fee" được phân giải qua search_path.
SELECT calculate_fee(p_amount);
```

Để giảm rủi ro:

- Đặt `SET search_path` cố định chỉ gồm những schema đáng tin; thường đặt `pg_catalog`, schema sở hữu object tin cậy và `pg_temp` ở cuối cho các tình huống cần xét temp relation.
- Schema-qualify những object quan trọng, ví dụ `app_private.jobs` hoặc `app_private.calculate_fee(...)`.
- Không cấp `CREATE` trong schema thuộc trusted search path cho role không tin cậy.
- Tránh chạy routine dưới owner có quyền quá cao; `search_path` không thay quyền tối thiểu.
- Xem xét overload, loại dữ liệu, operator và ảnh hưởng từ schema/user-defined objects; không chỉ so sánh tên bảng.
- Kiểm thử với role caller thực sự, có khả năng tạo object tại những schema được cấp, để phát hiện sai khác giữa môi trường dev và production.

**Không gán độ tin cậy cho một schema chỉ vì nó tên là `public`.** Quyền `CREATE` và default privileges trên schema phụ thuộc cấu hình/version/migration; phải kiểm tra hệ thống đang triển khai.

## 8. MySQL: DEFINER, SQL SECURITY và EXECUTE

MySQL hỗ trợ đặc tính `SQL SECURITY DEFINER` và `SQL SECURITY INVOKER` cho stored routines. `DEFINER` xác định account định nghĩa để DBMS xét quyền trong chế độ definer; chế độ áp dụng còn phụ thuộc đối tượng và cú pháp.

Ở MySQL, `SQL SECURITY DEFINER` là chế độ mặc định thường gặp khi routine không khai báo rõ, nên khi review code **không được giả định** procedure chạy theo quyền người gọi chỉ vì caller dùng `CALL`.

### 8.1. Ví dụ routine chỉ trả giá đã công bố

```sql
-- Minh họa MySQL: account DEFINER phải tồn tại và có quyền cần thiết.
CREATE DEFINER = 'routine_owner'@'localhost'
PROCEDURE app.get_public_price(IN p_sku VARCHAR(64))
SQL SECURITY DEFINER
READS SQL DATA
SELECT public_price
FROM app.catalog_price
WHERE sku = p_sku
  AND is_published = 1;

GRANT EXECUTE ON PROCEDURE app.get_public_price
TO 'app_client'@'localhost';
```

Điểm cần hiểu:

- `app_client` được phép gọi routine, không cần tự có `SELECT` trực tiếp trên bảng nếu thiết kế privilege đáp ứng quy tắc MySQL tương ứng.
- `routine_owner` phải là account được quản trị, có **quyền tối thiểu** cho operation; tránh dùng tài khoản DBA có đặc quyền rộng.
- Routine chỉ có thể đọc giá đang công bố theo filter cố định. Nếu có giá theo tenant hoặc đối tác, logic này **không đủ** và cần ràng buộc đối tượng theo quyền.
- Các account host pattern, cách deploy `DEFINER`, role activation và quyền dynamic privileges phụ thuộc phiên bản/cấu hình MySQL.
- Câu lệnh nhiều statement trong công cụ MySQL client có thể cần cách đặt delimiter thích hợp; ví dụ trên dùng **một câu SELECT** làm thân procedure nhằm minh họa quyền mà không tạo khối `BEGIN ... END`.

### 8.2. Invoker-rights

Khi routine là `SQL SECURITY INVOKER`, quyền truy cập đối tượng bên trong thường xét theo quyền của account gọi. Nếu caller chỉ có `EXECUTE` mà không có quyền `SELECT` trên bảng, routine có thể không thực hiện được thao tác đọc.

Việc chọn chế độ **không phải tối ưu hóa cú pháp**; nó là quyết định kiến trúc phân quyền:

- Invoker khi caller đã có hoặc nên có quyền trên dữ liệu.
- Definer khi cần cấp **một hoạt động hẹp**, thay vì cấp quyền bảng rộng.
- Nếu definer có quyền rộng, phải review từng input và mọi dynamic SQL trong routine.

MySQL còn có quyền tạo/sửa/xóa routine, grant options và cơ chế account/role. Không nên cho role runtime có quyền `ALTER ROUTINE`, `CREATE ROUTINE` hoặc thay đổi routine owner nếu điều đó làm vô hiệu ranh giới bảo mật.

## 9. SQL Server: EXECUTE AS, ownership chaining và module signing

SQL Server có cơ chế phân quyền riêng, không sử dụng từ khóa `SECURITY DEFINER` của PostgreSQL hay `SQL SECURITY DEFINER` của MySQL.

Các lựa chọn cần biết:

- Procedure có thể thực thi theo `CALLER` (ngữ cảnh người gọi) hoặc theo principal được chỉ định qua `EXECUTE AS`, như `OWNER`, `SELF` hoặc user phù hợp với cú pháp/phiên bản.
- **Ownership chaining** có thể cho phép một routine đã được cấp quyền thực thi truy cập object có cùng owner mà không cần caller có quyền trực tiếp trên mọi object, tùy chuỗi quyền và cấu hình.
- **Dynamic SQL** có quy tắc kiểm tra quyền khác static SQL trong ownership chain; đừng coi cùng một quyền là đủ trong cả hai trường hợp.
- **Module signing bằng certificate** là một lựa chọn cấp thêm quyền có kiểm soát cho module mà không cần chạy toàn bộ procedure dưới một principal đặc quyền rộng; cần triển khai/quản lý chữ ký đúng quy trình.

### Ví dụ static procedure và quyền gọi

```sql
CREATE OR ALTER PROCEDURE dbo.GetPublishedPrice
    @Sku nvarchar(64)
WITH EXECUTE AS CALLER
AS
BEGIN
    SET NOCOUNT ON;

    SELECT PublicPrice
    FROM dbo.CatalogPrice
    WHERE Sku = @Sku
      AND IsPublished = 1;
END;
```

Sau khi tạo, DBA/migration có thể cấp quyền `EXECUTE` cho role:

```sql
GRANT EXECUTE ON OBJECT::dbo.GetPublishedPrice
TO AppReadRole;
```

**Cảnh báo khi đọc ví dụ:** việc `AppReadRole` có thể gọi thành công không chỉ phụ thuộc `EXECUTE`, mà còn phụ thuộc quyền bảng, ownership chaining và cấu hình ownership. Chỉ định `CALLER` không tự chứng minh rằng mọi quyền trực tiếp đều bắt buộc; SQL Server có cơ chế ownership chain có thể cho phép thao tác qua procedure.

Với routine đặc quyền cao, cân nhắc so sánh `EXECUTE AS` với **certificate signing** để tránh cấp rộng và để quyền bổ sung được gắn với một module cụ thể. Không chọn `EXECUTE AS OWNER` chỉ vì nó “chạy được”, khi owner có nhiều quyền không cần thiết.

## 10. Oracle: AUTHID DEFINER và AUTHID CURRENT_USER

Trong Oracle, stored PL/SQL program units có cơ chế **definer's rights** và **invoker's rights** thông qua `AUTHID`:

- `AUTHID DEFINER`: chạy theo quyền của owner theo quy tắc Oracle; là chế độ mặc định thường gặp.
- `AUTHID CURRENT_USER`: invoker's rights; kiểm tra quyền theo caller/ngữ cảnh hiện hành, bao gồm những quy tắc riêng về roles và object resolution.
- Quyền `EXECUTE` cho phép caller chạy routine theo cơ chế tương ứng.
- Các yêu cầu **direct grants** và việc roles có hiệu lực trong compile/runtime của PL/SQL có quy tắc chi tiết, khác với PostgreSQL/MySQL/SQL Server.

Ví dụ khái niệm:

```sql
CREATE OR REPLACE PROCEDURE get_public_price (
    p_sku IN VARCHAR2
)
AUTHID DEFINER
AS
BEGIN
    -- Truy vấn tĩnh có điều kiện nghiệp vụ,
    -- không ghép input thành SQL động.
    NULL;
END;
/
```

Đây là ví dụ **khung** nhấn mạnh `AUTHID`, không phải implementation thực hiện truy vấn. Với Oracle, dynamic SQL thông qua `EXECUTE IMMEDIATE` hoặc DBMS_SQL phải được kiểm soát bằng **bind variables cho giá trị**, identifier được allowlist và kiểm tra quyền. Thực thi trong schema đặc quyền có thể làm khuếch đại tác động của một mảnh SQL động không tin cậy.

**Không dùng một ma trận “mọi DBMS giống nhau”** để suy về quyền của Oracle. Cần test với owner, grants trực tiếp, invoker và phiên bản Oracle đang vận hành.

## 11. Dynamic SQL bên trong procedure: điểm dễ vượt quyền

Stored procedure có thể hoàn toàn dùng **static SQL**:

```sql
UPDATE app_private.jobs
SET priority = p_priority
WHERE id = p_job_id;
```

Đối với PL/pgSQL, đây là câu SQL với biến thủ tục là **giá trị**, không phải chuỗi do caller lắp ráp thành cú pháp.

Trái lại, ví dụ rủi ro:

```sql
-- Ví dụ PL/pgSQL có nguy cơ: p_order_column do caller kiểm soát.
EXECUTE 'SELECT id FROM app_private.jobs ORDER BY ' || p_order_column;
```

Nếu procedure có quyền cao, tên cột hoặc mảnh SQL do caller gửi có thể được diễn giải với **quyền hiệu lực của routine**. Một input được kiểm tra bằng regex “chỉ chữ và số” chưa chắc thuộc trường được phép; có thể trỏ tới cột nội bộ hoặc tạo phép xử lý ngoài hợp đồng.

### 11.1. Bind giá trị, allowlist cấu trúc

Ví dụ PL/pgSQL dùng một `sort_key` hữu hạn:

```sql
-- Ví dụ là một đoạn trong function/procedure đã được khai báo biến phù hợp.
IF p_sort_key = 'newest' THEN
    v_column := 'created_at';
ELSIF p_sort_key = 'priority' THEN
    v_column := 'priority';
ELSE
    RAISE EXCEPTION 'Unsupported sort';
END IF;

RETURN QUERY EXECUTE format(
    'SELECT j.id, j.created_at, j.priority
       FROM app_private.jobs AS j
      WHERE j.team_id = $1
      ORDER BY j.%I DESC',
    v_column
)
USING p_team_id;
```

Đoạn này là **minh họa phần thân của một set-returning function**, không phải một procedure `CALL` nguyên vẹn. `v_column` chỉ có thể là một trong hai identifier hằng. `format('%I', ...)` quote identifier theo grammar PostgreSQL, còn `USING p_team_id` bind dữ liệu vào placeholder `$1` của dynamic SQL PL/pgSQL.

**Lưu ý phân quyền:** `p_team_id` chỉ là một giá trị; nếu caller có thể đặt ID nhóm tùy ý, procedure vẫn có thể trả dữ liệu ngoài quyền. Trong routine quyền cao, cần áp chính sách actor/tenant độc lập. Tránh cho caller trực tiếp điều khiển bảng/schema hay câu query tùy ý.

### 11.2. %I, %L và %s khác nhau

Với `format` của PostgreSQL:

| Placeholder | Ý nghĩa | Dùng để làm gì? |
|---|---|---|
| `%I` | Quote một SQL identifier | Tên cột/bảng **đã được phép** khi buộc phải động |
| `%L` | Quote một SQL literal | Dữ liệu literal khi API bind không phù hợp, cần cân nhắc |
| `%s` | Chèn chuỗi theo dạng text | Chỉ dành cho fragment SQL đáng tin, **không** cho raw input |
| `EXECUTE ... USING` | Bind các giá trị dữ liệu | Ưu tiên cho giá trị ở vị trí SQL hỗ trợ |

Identifier quoting bảo vệ **cú pháp**, không bảo vệ **quyền chọn identifier**. Nếu caller chọn một cột nhạy cảm nhưng tên cột đã được quote hợp lệ, query vẫn có thể trái policy. Do đó phải có allowlist theo nghiệp vụ.

### 11.3. Mẫu tương đương trên các DBMS

- **PostgreSQL:** PL/pgSQL `EXECUTE ... USING`, `format('%I',...)` cho identifier đã qua policy.
- **SQL Server:** `sp_executesql` với tham số cho giá trị; `QUOTENAME` cho identifier sau allowlist khi cần. Không ghép raw `@sql` từ client.
- **MySQL:** prepared statement từ SQL text động và cơ chế binding phù hợp phiên bản; identifier không phải giá trị bind, cần mapping allowlist. Review thêm quyền definer.
- **Oracle:** `EXECUTE IMMEDIATE ... USING`, `DBMS_SQL` và API kiểm tra identifier phù hợp; không xem quoting/validation cú pháp là quyền truy cập.

Không có **một cú pháp chung** cho mọi DBMS; cùng một thiết kế cần được triển khai và kiểm thử theo driver, grammar và quyền của hệ thống đó.

## 12. EXECUTE privilege không đồng nghĩa với authorization nghiệp vụ

Giả sử routine `approve_invoice(p_invoice_id)` dùng static SQL và chạy với quyền definer. Chỉ role `accountant_app` có quyền gọi procedure. Nhưng tài khoản ứng dụng phục vụ **nhiều khách hàng**.

Nếu caller có thể truyền bất kỳ `p_invoice_id` nào, routine có thể duyệt hóa đơn của tenant khác dù không có injection.

```text
Ứng dụng nhiều tenant
   |
   | Caller được quyền EXECUTE approve_invoice
   v
Procedure nhận invoice_id
   |
   | Thiếu kiểm tra owner/tenant
   v
UPDATE invoice bất kỳ -> sai phân quyền
```

Đây là **lỗi authorization ở mức đối tượng**, thường được mô tả như IDOR/BOLA, và có thể nghiêm trọng như injection trong một số ngữ cảnh.

### Thiết kế tốt hơn

1. Xác định **danh tính và quyền thực của người gọi nghiệp vụ**, không chỉ tên DB role dùng chung.
2. Bảo đảm `invoice_id` thuộc đúng tenant/chủ sở hữu được phép và trạng thái có thể chuyển.
3. Không tin tham số `p_actor_id` hay `p_tenant_id` nếu caller có quyền tự sửa những giá trị đó. Nếu chỉ có một DB role chung cho toàn bộ user, phải có cách xác thực caller đáng tin ở ứng dụng hoặc cơ chế DB session context được bảo vệ.
4. Giữ SQL/PL cố định hoặc bind giá trị, kể cả khi điều kiện phân quyền đã tồn tại.
5. Giới hạn số dòng cập nhật và quan sát side effect, đặc biệt với routine quyền cao.

**Đặc quyền của database account không thay thế quyền của người dùng cuối.** Hai loại danh tính có thể khác nhau hoàn toàn.

## 13. Row-level security, ownership và SECURITY DEFINER

Một số DBMS hỗ trợ cơ chế bảo mật theo dòng (RLS) hoặc tương đương. Việc routine definer có tuân RLS như caller hay không **phụ thuộc DBMS, chủ sở hữu đối tượng và cấu hình**.

Đặc biệt với PostgreSQL:

- Table owner thường có thể **bỏ qua RLS** trừ khi bảng dùng `FORCE ROW LEVEL SECURITY`.
- Superuser và role có thuộc tính `BYPASSRLS` có thể bỏ qua RLS theo các quy tắc PostgreSQL.
- `SECURITY DEFINER` sử dụng ngữ cảnh quyền owner của routine; bởi vậy cần xem xét RLS có được áp dụng thực sự đối với role này hay không.
- Một function definer dùng `SELECT ... WHERE id = p_id` nhưng không gắn tenant có thể trở thành đường đọc bản ghi ngoài tenant nếu owner bypass RLS.

Do đó, trước khi cho một routine đọc/sửa dữ liệu đa tenant:

1. Xác định **ai là owner của routine** và ai là owner của bảng.
2. Kiểm tra RLS/row policy trên bảng và tác động của quyền owner/BYPASSRLS.
3. Không dựa vào giả định “đã bật RLS thì mọi procedure đều tự được bảo vệ”.
4. Xác minh bằng test dưới **role đúng và đường gọi đúng**, không chỉ dùng tài khoản DBA.
5. Nếu cần áp policy theo user, thiết kế nguồn user identity không thể giả mạo và được ràng buộc tại điểm kiểm tra quyền.

RLS là lớp hỗ trợ mạnh khi thiết kế đúng, nhưng **không miễn trừ việc kiểm tra quyền của routine**.

## 14. Quyền tạo, sửa và sở hữu routine

Tài khoản chỉ có `EXECUTE` có phạm vi khác hoàn toàn với tài khoản có khả năng `CREATE`, `ALTER`, `DROP` hoặc thay đổi chủ sở hữu routine.

Một kế hoạch quyền nên tách:

- **Migration/deployment role:** tạo/đổi routine có kiểm soát, thực hiện GRANT/REVOKE.
- **Routine owner:** chủ thể tối thiểu sở hữu routine và có đúng quyền bảng/function cần thiết.
- **Application runtime:** chỉ có `EXECUTE` trên routine cần gọi và quyền schema phù hợp.
- **Read-only consumer:** chỉ gọi routine đọc dữ liệu đã cho phép.
- **Auditor/operator:** có quyền quan sát thích hợp, không đồng nghĩa với quyền sửa procedure.

Rủi ro cấu hình thường gặp:

1. Tạo routine bởi tài khoản quản trị cao nhất, vô tình cấp quyền definer rộng.
2. Để `PUBLIC` hoặc một role dùng chung được `EXECUTE` trên procedure có side effect nhạy cảm.
3. Cấp `CREATE` trên schema tin cậy cho account có thể gửi input không tin cậy.
4. Cho application runtime `ALTER ROUTINE` hoặc quyền thay body procedure.
5. Migration thay owner hoặc default privileges mà không rà soát policy cũ.
6. Cho routine tự gọi các routine khác mạnh hơn thông qua chain quyền không được review.
7. Để tài khoản definer bị xóa/đổi khi triển khai sang môi trường khác, làm routine lỗi hoặc chạy không đúng ngữ cảnh kỳ vọng.

**Ownership phải là một phần của review bảo mật**, không chỉ là chi tiết kỹ thuật của migration.

## 15. Khi nào dùng procedure như một API bảo mật?

Có ba mô hình phổ biến.

### 15.1. Chỉ dùng truy vấn ở application layer

Ứng dụng kết nối DB bằng role có các quyền bảng cần thiết, dùng prepared statements/ORM, authorization ở service và có thể RLS. Không cần tạo definer routine chỉ để gọi một câu `SELECT` đơn giản.

**Ưu:** hệ thống ít lớp hơn; có thể dễ quan sát và test. **Nhược:** application role cần quyền trực tiếp trên một số đối tượng; phải quản lý kỹ phạm vi.

### 15.2. Procedure invoker cho logic chung

Procedure đóng gói một thao tác/phép tính, nhưng vẫn chạy dưới quyền caller. Phù hợp khi các caller đã được cấp quyền dữ liệu tương ứng và không cần trao thêm privilege.

**Ưu:** giới hạn rủi ro leo thang quyền. **Nhược:** cần bảo đảm quyền bảng/role phù hợp với mỗi caller và ngữ cảnh.

### 15.3. Procedure definer như một capability hẹp

Application role **không có quyền bảng rộng**, chỉ được gọi một routine duy nhất thực hiện một tác vụ rất cụ thể với input đã được kiểm soát.

Ví dụ: role chỉ được gọi `get_public_price` hoặc một routine ghi audit theo chính sách nghiêm ngặt, chứ không được `UPDATE` mọi bảng.

**Ưu:** giới hạn bề mặt DB được cấp cho app. **Nhược:** đòi hỏi review kỹ owner, quyền, schema resolution, parameter binding và authorization vì procedure là một **ranh giới đặc quyền**.

Cách chọn phải dựa trên threat model, tính năng, cơ chế DBMS và năng lực kiểm thử; không coi definer luôn tốt hơn hoặc kém hơn invoker.

## 16. Case study: xuất báo cáo hóa đơn đa tenant

### Bối cảnh

Một dịch vụ báo cáo dùng một DB role chung để phục vụ nhiều tenant. Ứng dụng được cấp quyền `EXECUTE` trên procedure `export_invoices(p_tenant_id, p_sort)` chạy theo definer; role chủ sở hữu có quyền đọc bảng hóa đơn của mọi tenant.

### Phiên bản dễ tổn thương

```text
Client gửi tenant_id và sort tùy ý
              |
              v
Ứng dụng chuyển thẳng vào procedure
              |
              v
Procedure chạy bằng quyền owner
    |                    |
    | Không kiểm tra     | Ghép p_sort vào ORDER BY
    | quyền tenant       | (dynamic SQL không an toàn)
    v                    v
Rò dữ liệu tenant khác   SQL injection với quyền owner
```

Ở đây tồn tại **hai lỗi khác nhau**: phân quyền đối tượng thiếu kiểm soát và cú pháp SQL bị điều khiển bởi input. Cả hai được khuếch đại nếu owner có quyền rất rộng.

### Thiết kế cải thiện

1. Ứng dụng xác thực người dùng và kiểm tra họ được phép xem tenant nào.
2. Chỉ định tenant từ **ngữ cảnh đáng tin** và xác minh lại ở lớp phù hợp nếu DB có thể nhận lệnh từ nhiều caller.
3. Procedure chỉ hỗ trợ lựa chọn `sort_key` hữu hạn, ví dụ `created`/`amount`; map sang identifier đã định.
4. Tham số `tenant_id` và giá trị lọc được **bind** trong câu SQL, không nối text.
5. Routine owner chỉ có `SELECT` trên các bảng cần đọc, không có quyền sửa/xóa schema hoặc đọc dữ liệu ngoài nhu cầu nếu có thể tách role.
6. Nếu muốn RLS áp dụng, xác minh quyền owner và chính sách RLS thực tế.
7. `EXECUTE` chỉ cấp cho role dịch vụ báo cáo; thu hồi quyền từ `PUBLIC` hoặc role không được phép.
8. Giới hạn số dòng, timeout, trường export và xử lý output encoding/CSV theo ngữ cảnh.
9. Test cả việc role thông thường không thể gọi routine, và việc một tenant không đọc được hóa đơn của tenant khác.

**Bài học:** không nên sửa lỗi chỉ bằng cách đưa query từ application vào stored procedure. Nếu procedure vẫn nhận cấu trúc do client viết hoặc chạy quyền quá rộng, rủi ro có thể tăng.

## 17. Quy trình kiểm thử procedure privilege

Kiểm thử phải đi từ **quyền thực tế** và **hành vi**, không chỉ xem DDL có `GRANT`.

### 17.1. Ma trận kiểm thử quyền

| Ca kiểm thử | Kỳ vọng |
|---|---|
| Role có `EXECUTE` trên routine đọc | Gọi thành công, chỉ đọc dữ liệu đúng phạm vi |
| Role không được cấp `EXECUTE` | Bị từ chối gọi routine |
| Role có `EXECUTE` nhưng không có quyền bảng trực tiếp | Đúng hành vi đã thiết kế với definer; không thể đọc bảng bằng query riêng |
| Procedure invoker trên bảng mà caller thiếu quyền | Thao tác bị từ chối theo policy DBMS |
| Procedure definer với owner tối thiểu | Chạy được hành động cần thiết, không mở quyền bảng khác |
| Role runtime cố `CREATE/ALTER` routine trong schema tin cậy | Bị từ chối |
| Caller truyền ID ngoài tenant | Không trả/sửa dữ liệu ngoài quyền |
| Caller truyền tên cột ngoài allowlist | Bị từ chối trước khi dynamic SQL chạy |
| Tên người có dấu nháy hoặc chuỗi trông như SQL | Được coi là dữ liệu khi bind |
| Dữ liệu đã lưu trước đó được job dùng lại | Không trở thành dynamic SQL không tin cậy |
| RLS bật và definer là owner bảng | Test xác nhận RLS có/không được áp theo ý định |
| Schema khác có object trùng tên | Không đổi đối tượng mà security-definer routine truy cập |
| Deploy thay owner hoặc role | Bộ quyền thực tế vẫn đúng sau migration |

### 17.2. Kiểm thử bằng role thật

Trong môi trường staging được phép, DBA có thể dùng một session ở quyền admin để thử lệnh dưới role đích (cú pháp phụ thuộc DBMS):

```sql
-- Minh họa PostgreSQL trên staging do quản trị viên kiểm soát.
SET ROLE report_reader;

-- Phải được phép theo policy:
SELECT app_private.get_public_price('SKU-123');

-- Nếu role không được cấp SELECT trực tiếp, lệnh này phải bị từ chối:
SELECT * FROM app_private.catalog_price;

RESET ROLE;
```

Kỳ vọng còn phải được xác thực bằng **trạng thái GRANT, owner và dữ liệu fixture**. Chỉ chạy `SET ROLE` khi tài khoản test được quyền chuyển role; không xem `SET ROLE` như khả năng mà người dùng ứng dụng bất kỳ đều có.

Để kiểm thử role không được gọi, dùng role staging khác không có `EXECUTE` và xác nhận quyền không bị cấp gián tiếp qua role membership hoặc `PUBLIC`.

### 17.3. Test điểm injection

- Dùng giá trị có dấu nháy trong tham số dữ liệu để bảo đảm static SQL/bind không đổi nghĩa.
- Thử `sort_key` hoặc identifier không nằm trong allowlist, xác minh bị từ chối.
- Kiểm tra code review cho ``EXECUTE` dynamic, `sp_executesql`, `EXECUTE IMMEDIATE` và API tương tự.
- Đối với procedure có quyền cao, kiểm tra đầu vào từ queue/job/config đã lưu, không chỉ từ HTTP.
- Xác minh role của procedure không có quyền thao tác ngoài phạm vi được phép, **kể cả khi điều kiện bảo vệ sai**.

### 17.4. Test deploy và rollback

Một routine có thể an toàn trong local dev nhưng sai quyền ở staging/production nếu owner khác, schema khác, default grants khác hoặc migration không thu hồi `PUBLIC`. Vì vậy cần xác minh **sau deploy**: owner, execute grants, grants trên schema, quyền bảng, search path, RLS và role membership.

Các migration cần có quy trình rollback/redeploy mà không vô tình khôi phục quyền mặc định quá rộng.

## 18. Audit, logging và vận hành quyền procedure

Quản trị quyền không dừng ở câu lệnh `GRANT`.

- **Inventory:** lưu danh sách procedure/function đặc quyền, owner, mode definer/invoker, caller roles và đối tượng được truy cập.
- **Review thay đổi:** mọi thay đổi body/owner/execute grants/schema/search path cần review bảo mật.
- **Logging:** ghi actor, routine, kết quả, loại hành động và phạm vi đối tượng theo policy; tránh ghi plaintext token, secret hoặc toàn bộ payload nhạy cảm.
- **Giám sát:** phát hiện routine có side effect lớn bị gọi bất thường, số lần lỗi quyền tăng hoặc sự kiện thay đổi đặc quyền.
- **Tách tài khoản:** runtime dùng credential riêng, migration/DBA không trộn vào pool application.
- **Quản lý secret:** không đưa credential quản trị vào procedure body, source, log hoặc output của truy vấn.
- **Kiểm tra phụ thuộc:** routine được gọi gián tiếp từ trigger, job scheduler hoặc routine khác cũng cần rà soát chain quyền.

Nếu log được hiển thị trong web UI, dữ liệu input trong log vẫn phải **output encode** để tránh XSS; nếu pipeline nhận nội dung log đưa vào LLM, phải coi đó là dữ liệu không tin cậy, không phải chỉ thị.

## 19. Những hiểu nhầm thường gặp

### “Stored procedure tự chống SQL injection”

Không đúng. Static SQL dùng tham số có thể hạn chế injection, nhưng dynamic SQL ghép input bên trong procedure vẫn có thể gây SQLi. Stored procedure chỉ đổi **vị trí sink**, không làm biến mất ranh giới dữ liệu/cú pháp.

### “Đã GRANT EXECUTE thì caller được quyền mọi bảng”

Không đúng. Quyền gọi routine và quyền thao tác đối tượng là hai lớp khác nhau; tác động thực tế còn phụ thuộc definer/invoker, ownership chain, grants và DBMS.

### “SECURITY DEFINER luôn an toàn hơn”

Definer có thể đóng gói một capability hẹp, nhưng cũng làm khuếch đại rủi ro khi routine có input không kiểm soát, search path không tin cậy hoặc owner quá nhiều quyền.

### “SQL SECURITY INVOKER luôn an toàn hơn”

Invoker giảm một số rủi ro leo thang, nhưng có thể buộc ứng dụng cấp quyền bảng rộng hơn cho caller. Chọn theo mô hình quyền, không theo một khẩu hiệu đơn giản.

### “Có quyền EXECUTE tức là được quyền sửa mọi record mà routine chạm tới”

`EXECUTE` chỉ là quyền gọi theo chính sách DBMS. **Quyền nghiệp vụ theo actor, tenant và object** cần được kiểm tra trong đường thực thi phù hợp.

### “Quote identifier là đủ”

Quote identifier giúp bảo vệ grammar nhưng không tự xác minh caller được chọn bảng/cột đó. Allowlist theo nghiệp vụ vẫn cần, nhất là với routine chạy quyền cao.

### “RLS luôn bảo vệ procedure definer”

Không thể giả định. Chủ sở hữu bảng, `FORCE ROW LEVEL SECURITY`, `BYPASSRLS` và quyền của definer có thể làm thay đổi việc áp policy theo DBMS.

### “Quyền trên dev giống production”

Default privileges, owner, role memberships, schema `public`, chức năng module signing và cách deploy có thể khác nhau. Phải test quyền dưới role thực tế trên staging/production theo quy trình.

### “Chỉ cần giảm quyền DB, không cần bind”

Least privilege giảm phạm vi tác động nhưng không thay thế phương pháp tách dữ liệu khỏi SQL. Một query đọc sai phạm vi vẫn có thể gây rò rỉ dữ liệu nghiêm trọng dù không có quyền ghi.

### “Tài khoản DB dùng chung đại diện cho quyền của từng user”

Một connection pool có thể dùng một DB role cho hàng nghìn người dùng. DBA thấy một principal không có nghĩa DB đã biết quyền trên từng user/tenant; phải có cách truyền/xác thực ngữ cảnh nghiệp vụ an toàn.

## 20. Checklist cho PR và migration

- [ ] Đã xác định rõ **caller role**, **routine owner**, **security mode** và **đối tượng** mà routine chạm tới.
- [ ] Có lý do nghiệp vụ rõ ràng khi dùng definer-rights thay cho invoker-rights.
- [ ] Owner chỉ có các quyền bảng/schema/routine tối thiểu; không phải superuser nếu không thật sự cần.
- [ ] Quyền `EXECUTE` chỉ cấp cho đúng role cần gọi; kiểm tra quyền `PUBLIC` và role membership.
- [ ] Application runtime không được sửa định nghĩa routine hoặc tạo object trong trusted schema.
- [ ] Mọi dữ liệu truyền vào dynamic SQL được bind theo API DBMS; identifier/operator động đi qua allowlist.
- [ ] Security-definer routine dùng search path hoặc object resolution được kiểm soát, không gọi object từ schema không tin cậy.
- [ ] Đã kiểm tra tenant/owner/actor và quyền trên **từng đối tượng**, không chỉ quyền gọi procedure.
- [ ] Đã kiểm tra RLS, ownership chaining, definer/invoker và quyền của owner theo DBMS thật.
- [ ] Query và thao tác thay đổi dữ liệu có giới hạn tài nguyên, số bản ghi, timeout và side effect phù hợp.
- [ ] Các routine gọi chéo, trigger, job và dữ liệu đã lưu được xem xét trong dataflow.
- [ ] Có test với role được phép và bị từ chối, bao gồm khả năng đọc bảng trực tiếp và gọi routine.
- [ ] Có test input đặc biệt, sort key lạ, object trùng tên, dữ liệu cross-tenant và quyền sau deploy.
- [ ] Logging/audit không làm lộ secret, và dữ liệu log được xử lý an toàn khi xuất sang hệ thống khác.
- [ ] Chính sách quyền, owner và việc thu hồi EXECUTE được đưa vào migration trong transaction/đường triển khai phù hợp.
- [ ] Review tính đúng đắn của ví dụ và cú pháp theo **đúng phiên bản PostgreSQL/MySQL/SQL Server/Oracle** được sử dụng.

## 21. Liên hệ với các nhóm injection khác

Procedure privilege nhấn mạnh **phạm vi hành động mà một interpreter có thể thực hiện**, nên có liên hệ trực tiếp với những chủ đề trong module injection prevention.

| Nhóm injection | Ranh giới cần bảo vệ | Vai trò của quyền |
|---|---|---|
| **SQL injection** | Giá trị không trở thành cú pháp SQL, kể cả dynamic SQL trong procedure | Role/definer quyết định bảng và thao tác bị ảnh hưởng |
| **NoSQL injection** | Filter/operator không do client tùy ý điều khiển | DB role chỉ được thực hiện thao tác đúng scope |
| **OS command injection** | Không ghép input thành shell command | Process identity và quyền filesystem/network giới hạn hậu quả |
| **LDAP injection** | Filter/DN không bị dữ liệu thay đổi cú pháp | LDAP bind principal giới hạn đối tượng có thể đọc/sửa |
| **XPath injection** | Expression không được ghép từ input | Quyền truy cập nguồn XML và output giới hạn tác động |
| **Template injection** | Template source do ứng dụng quản lý | Giới hạn object/capability mà template engine có thể gọi |
| **XSS** | Nội dung không tin cậy được encode theo HTML/DOM context | Same-origin và quyền phiên người dùng quyết định tác động |
| **Prompt injection** | Tài liệu/website không trở thành policy của agent | Tool scope và authorization ở server hạn chế hành động mô hình đề xuất |

Đối với SQL procedure, **parameterization** là phòng vệ tại parser; **EXECUTE/owner privileges** là phòng vệ tại quyền; **authorization** là phòng vệ tại tài nguyên nghiệp vụ. Chúng hỗ trợ nhau, không thay thế nhau.

## 22. Tổng kết

**Procedure privilege** là thiết kế quyền **ai được gọi routine**, **routine chạy với quyền của ai**, và **quyền ấy được dùng để đọc hoặc thay đổi tài nguyên nào**. Cơ chế definer-rights có thể cung cấp một capability hẹp cho application role mà không phải trao quyền bảng rộng, nhưng cũng có thể khuếch đại tác động của SQL injection, lỗi search path hoặc thiếu kiểm tra tenant.

Để áp dụng an toàn, hãy **chọn invoker/definer có chủ đích, dùng owner ít quyền, thu hẹp EXECUTE, giữ static SQL hoặc bind giá trị của dynamic SQL, allowlist mọi thành phần cấu trúc, xác minh quyền theo đối tượng và kiểm thử với role thực tế**. Một stored procedure an toàn là sự kết hợp của **ranh giới cú pháp, ranh giới quyền và ranh giới nghiệp vụ**, chứ không phải chỉ là việc đưa câu SQL vào bên trong database.
