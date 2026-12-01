# Least privilege database user: Quyền tối thiểu cho tài khoản cơ sở dữ liệu khi dùng stored procedure

## 1. Vì sao stored procedure vẫn cần tài khoản database có quyền tối thiểu?

**Least privilege (nguyên tắc đặc quyền tối thiểu)** yêu cầu mỗi danh tính, dịch vụ và tiến trình chỉ có **những quyền cần thiết để thực hiện chức năng đã được cho phép**, trong đúng phạm vi tài nguyên và thời gian cần thiết. Với ứng dụng sử dụng cơ sở dữ liệu, điều đó có nghĩa tài khoản mà ứng dụng dùng để kết nối database không nên mặc định có quyền quản trị, tạo/xóa bảng, đọc mọi dữ liệu hoặc thực thi mọi procedure.

**Stored procedure** là một chương trình lưu trong hệ quản trị cơ sở dữ liệu, có thể chứa logic truy vấn, kiểm tra điều kiện, cập nhật dữ liệu và đôi khi cả SQL động. Việc chuyển thao tác từ mã ứng dụng vào stored procedure **không tự biến thao tác thành an toàn**: procedure vẫn có thể nối input vào SQL, chạy với quyền quá cao, trả dữ liệu ngoài quyền của người dùng hoặc sử dụng tài nguyên quá mức.

Ví dụ hệ thống chỉ cần liệt kê các sản phẩm đã công bố:

```text
Chức năng của ứng dụng:
  Xem danh sách sản phẩm đang bán.

Tài khoản kết nối DB:
  Cần được gọi procedure GetPublishedProducts.

Những quyền không cần cho chức năng này:
  DROP TABLE, ALTER DATABASE, quản trị tài khoản,
  đọc dữ liệu nhân sự, thay đổi giá hoặc xóa đơn hàng.
```

Nếu một lỗ hổng injection xảy ra, tài khoản database với quyền rộng có thể khiến tác động lan sang các bảng, thao tác và tài nguyên không liên quan. **Giới hạn quyền làm giảm phạm vi thiệt hại (*blast radius*)**, nhưng không phải cách sửa nguyên nhân injection.

Đây là bài trong chương **Stored procedure**, thuộc module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tập trung vào việc dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các kỹ thuật phòng vệ bao gồm tham số hóa, output encoding, kiểm thử và kiểm soát theo ngữ cảnh. Bài này đi sâu vào **ranh giới quyền của tài khoản database và procedure**, nhằm kết hợp với các biện pháp chống injection tại nơi xây và thực thi câu lệnh.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt tài khoản kết nối database, vai trò/role, chủ sở hữu procedure và danh tính người dùng nghiệp vụ.
2. Xác định quyền tối thiểu cần cấp cho ứng dụng khi gọi stored procedure và những quyền không nên cấp.
3. Hiểu cách mô hình `INVOKER`, `DEFINER`, `EXECUTE AS` và ownership chaining ảnh hưởng quyền thực thi theo từng hệ quản trị.
4. Giải thích vì sao `GRANT EXECUTE`, câu SQL được binding và cơ chế authorization cấp bản ghi là **những biện pháp riêng biệt**.
5. Thiết kế kiểm thử bằng tài khoản thực sự bị giới hạn quyền, quan sát quyền truy cập bảng, procedure, tài nguyên và thao tác ngoài phạm vi.

## 2. Những danh tính cần phân biệt

Khi một người dùng mở trang sản phẩm, nhiều danh tính có thể tham gia:

```mermaid
flowchart TD
    A["Người dùng ứng dụng: Alice"] --> B["API xác thực và kiểm tra quyền"]
    B --> C["Kết nối DB bằng app_runtime"]
    C --> D{"Procedure chạy bằng quyền của ai?"}
    D --> E["Quyền caller/invoker"]
    D --> F["Quyền owner/definer hoặc module được ủy quyền"]
    E --> G["Bảng / view / function / thao tác DB"]
    F --> G
    G --> H["Kết quả chỉ được trả trong phạm vi quyền của Alice"]
```

**Bốn khái niệm khác nhau** thường bị gộp nhầm:

| Danh tính hoặc đối tượng | Trách nhiệm | Có được tin trực tiếp từ request? |
| --- | --- | --- |
| **Application end user** | Alice/Bob thực hiện thao tác nghiệp vụ | Không; phải xác thực session/token |
| **Application DB login/user** | Tài khoản kết nối DB, chẳng hạn `app_runtime` | Do cấu hình server/secret management cung cấp |
| **Database role** | Nhóm quyền `EXECUTE`, `SELECT`, `INSERT`... | Do quản trị/triển khai kiểm soát |
| **Procedure owner/definer** | Danh tính ảnh hưởng quyền khi procedure chạy trong một số mô hình | Được cấu hình và quản lý qua quá trình triển khai |

Ví dụ 1.000 khách hàng có thể dùng chung một DB login của ứng dụng. DB chỉ thấy một danh tính `app_runtime` cho các kết nối này. **Quyền gọi procedure của `app_runtime` không chứng minh Alice được đọc hồ sơ của Bob**. Ứng dụng vẫn phải xác thực và cưỡng chế authorization cấp đối tượng, tenant, hành động và trường dữ liệu.

Trong các kiến trúc dùng danh tính database riêng cho từng người dùng, có thể áp dụng mô hình khác, nhưng nguyên tắc vẫn vậy: xác định **ai là principal ở mỗi tầng** và quyền của họ được kiểm tra ở đâu.

## 3. Quyền nào thường cần và quyền nào không nên cấp?

Một tài khoản ứng dụng chuyên gọi stored procedure thường cần:

- Quyền **kết nối** vào đúng database/schema theo cấu hình hệ quản trị.
- Quyền **EXECUTE** trên những procedure/function thực sự được ứng dụng sử dụng.
- Quyền **USAGE** với schema hoặc những quyền phụ trợ mà hệ quản trị yêu cầu, nếu có.
- Quyền đọc/ghi trực tiếp trên bảng **chỉ khi thiết kế thực sự cần** và không có cơ chế quyền thông qua procedure phù hợp.

Ngược lại, thường không nên cấp:

- Quyền `superuser`, `sysadmin`, `db_owner`, `ALL PRIVILEGES` chỉ để ứng dụng hoạt động.
- Quyền quản trị user/role, thay đổi schema, cài extension, thao tác hệ thống hoặc thực thi code OS nếu không có nhu cầu đã được phê duyệt.
- Quyền `SELECT`/`UPDATE`/`DELETE` trên **mọi bảng** khi ứng dụng chỉ cần một số procedure có chức năng hẹp.
- Quyền tạo procedure/function hoặc sửa định nghĩa của đối tượng đang chạy với đặc quyền cao.
- Quyền gọi các procedure quản trị hoặc xuất dữ liệu nhạy cảm không thuộc chức năng sản phẩm.

### Quyền không đồng nghĩa giữa các hệ quản trị

| Hệ quản trị | Một số cơ chế liên quan | Lưu ý |
| --- | --- | --- |
| **Microsoft SQL Server** | `GRANT EXECUTE`, `EXECUTE AS`, ownership chaining, module signing | Quyền với bảng bên trong procedure có thể được giải quyết qua ownership chain; SQL động có quy tắc riêng |
| **PostgreSQL** | `GRANT EXECUTE ON FUNCTION`, `SECURITY INVOKER`, `SECURITY DEFINER`, role/schema permissions | Function mặc định có thể nhận `EXECUTE` cho `PUBLIC`; phải xét quyền mặc định và `search_path` |
| **MySQL** | `GRANT EXECUTE ON PROCEDURE`, `SQL SECURITY DEFINER/INVOKER`, `DEFINER` | Quyền thực thi thân routine phụ thuộc security context; tài khoản definer không nên quá rộng |

Vì khác biệt cú pháp và cách xử lý quyền, **không sao chép nguyên mẫu GRANT hoặc cấu hình security context giữa các database**. Những ví dụ dưới đây được tách riêng theo nền tảng và ghi rõ giả định.

## 4. Ví dụ SQL Server: chỉ cấp EXECUTE trên procedure được phép

Giả sử SQL Server có bảng `dbo.Products` và ứng dụng chỉ cần đọc sản phẩm được công bố theo danh mục. Ta tạo một procedure có thao tác cố định:

```sql
CREATE OR ALTER PROCEDURE dbo.GetPublishedProducts
    @CategoryId int
AS
BEGIN
    SET NOCOUNT ON;

    SELECT ProductId, ProductName, Price
    FROM dbo.Products
    WHERE CategoryId = @CategoryId
      AND IsPublished = 1;
END;
GO
```

`@CategoryId` là **tham số được dùng như một giá trị** trong câu SQL tĩnh; không phải một mảnh SQL mà client tự cung cấp. Ứng dụng có thể gọi procedure bằng command có kiểu trong ADO.NET:

```csharp
using System.Data;
using Microsoft.Data.SqlClient;

using var command = new SqlCommand(
    "dbo.GetPublishedProducts",
    connection
);
command.CommandType = CommandType.StoredProcedure;
command.Parameters.Add("@CategoryId", SqlDbType.Int).Value = categoryId;

using var reader = command.ExecuteReader();
// Đọc và serialize những trường cần thiết sau khi đã kiểm tra quyền.
```

`categoryId` phải được parse/validate là số nguyên đúng miền giá trị. Nhưng **không cần** ghép nó thành chuỗi SQL, cũng không cần tự escape dấu nháy. Lệnh chọn procedure được ứng dụng cố định.

### 4.1. Cấp quyền cho role chỉ có chức năng đọc này

Giả sử user `app_runtime` đã được tạo và gắn với login ứng dụng theo quy trình triển khai:

```sql
CREATE ROLE app_product_reader;
GO

GRANT EXECUTE ON OBJECT::dbo.GetPublishedProducts
TO app_product_reader;
GO

ALTER ROLE app_product_reader ADD MEMBER app_runtime;
GO
```

**Không thêm `app_runtime` vào `db_owner` hoặc cấp `SELECT ON SCHEMA::dbo` chỉ để procedure chạy.** Với SQL Server, nếu procedure và bảng tham chiếu phù hợp điều kiện **ownership chaining** (ví dụ cùng owner), người gọi có thể chỉ cần quyền `EXECUTE` trên procedure mà không cần `SELECT` trực tiếp trên bảng.

Điều này phụ thuộc cấu trúc sở hữu đối tượng và cách câu lệnh được thực thi. Nếu procedure dùng **dynamic SQL**, ownership chaining thông thường không tự mở rộng sang câu SQL động đó. Không nên cấp rộng quyền bảng để “chữa lỗi permission denied” khi chưa hiểu vấn đề; phải đánh giá cơ chế cấp quyền có giới hạn, chẳng hạn `EXECUTE AS` hoặc module signing với đặc quyền phù hợp.

### 4.2. Kiểm tra bằng danh tính có quyền hạn thực

Trong môi trường thử nghiệm được ủy quyền, dùng tài khoản không có quyền quản trị để xác minh:

```sql
-- Kỳ vọng: được phép.
EXEC dbo.GetPublishedProducts @CategoryId = 3;

-- Kỳ vọng: bị từ chối nếu role thực sự không có SELECT trực tiếp
-- và không nhận thêm quyền từ vai trò nào khác.
SELECT TOP (1) ProductId FROM dbo.Products;

-- Kỳ vọng: bị từ chối nếu không được cấp quyền DDL.
-- Không chạy lệnh phá hủy thật; kiểm tra quyền qua metadata
-- hoặc một câu lệnh an toàn trong môi trường test.
```

Ở đây, hai dòng đầu nên được chạy với **cùng danh tính `app_runtime` mà ứng dụng dùng**, không dùng tài khoản quản trị. Nếu một truy vấn trực tiếp thành công, cần kiểm tra role thừa, quyền kế thừa, grant cũ, ownership hoặc cơ chế bảo mật khác trước khi kết luận cấu hình đúng.

Khi dùng kiểm thử `EXECUTE AS USER` để mô phỏng principal, chính người thực hiện mô phỏng phải có quyền impersonation thích hợp. Không đưa quyền impersonation đó vào tài khoản runtime chỉ để phục vụ test.

## 5. Nguy cơ khi procedure chạy bằng quyền chủ sở hữu

Một số hệ quản trị cho phép procedure được thực thi trong **security context mạnh hơn caller**. Cơ chế này có ích: ứng dụng có thể được cấp quyền gọi một tác vụ hẹp mà không phải nhận quyền đọc/ghi toàn bộ bảng. Nhưng cơ chế đó cũng có thể **khuếch đại tác động** nếu procedure bị khai thác.

Ví dụ SQL Server có thể sử dụng:

```sql
CREATE OR ALTER PROCEDURE dbo.RunApprovedOperation
    @ObjectId int
WITH EXECUTE AS OWNER
AS
BEGIN
    SET NOCOUNT ON;
    -- Logic cố định, kiểm tra quyền/điều kiện nghiệp vụ
    -- và sử dụng tham số an toàn tại mọi câu lệnh.
    SELECT ObjectId
    FROM dbo.ApprovedObjects
    WHERE ObjectId = @ObjectId;
END;
GO
```

Mệnh đề `EXECUTE AS OWNER` có thể giúp kiểm soát quyền bên trong module, **nhưng chỉ phù hợp khi owner và toàn bộ hoạt động của procedure đã được xem xét**. Nếu owner có quyền quá rộng, hoặc procedure tạo dynamic SQL từ input, rủi ro có thể cao hơn nhiều so với quyền của caller.

Một thiết kế phòng vệ cần:

1. Xác định lý do thực sự cần **nâng quyền trong module**.
2. Giới hạn danh tính owner/definer hoặc cơ chế quyền được ủy quyền tới **những đối tượng và thao tác tối thiểu**.
3. Giữ truy vấn tĩnh hoặc dùng binding/allowlist khi buộc phải dùng SQL động.
4. Không cho runtime sửa định nghĩa procedure, bảng điều khiển cấu hình hoặc đối tượng mà procedure có thể thực thi.
5. Kiểm soát **quyền nghiệp vụ** của end user trước khi cho chạy operation, kể cả khi database cho phép caller EXECUTE.
6. Kiểm thử cả lệnh hợp lệ lẫn trường hợp vượt quyền dưới đúng security context.

Đối với SQL Server, **module signing bằng certificate** là một lựa chọn cấp quyền có phạm vi cho module mà không cần trao cùng quyền trực tiếp cho caller. Kỹ thuật này có quy trình ký, quản lý khóa và tái ký khi thay đổi module; phải được thiết kế bởi người quản trị hiểu chính xác quyền được cộng thêm.

## 6. PostgreSQL: `SECURITY INVOKER`, `SECURITY DEFINER` và quyền `EXECUTE`

Trong PostgreSQL, function mặc định dùng quyền của **người gọi** (`SECURITY INVOKER`). Khi khai báo `SECURITY DEFINER`, function có thể chạy với đặc quyền của **người sở hữu function**. Đây là cơ chế hữu ích để cung cấp một API database hẹp, nhưng phải thiết kế đặc biệt cẩn thận.

### 6.1. Ý tưởng kiến trúc ba vai trò

```text
app_runtime       LOGIN, chỉ gọi API function đã cho phép
report_fn_owner   NOLOGIN, sở hữu function cần quyền hạn có giới hạn
migration_role    quản lý DDL lúc triển khai, không dùng cho request

app_runtime --EXECUTE--> api.list_published_products(...)
report_fn_owner --SELECT--> app_data.products
```

Điểm quan trọng: `report_fn_owner` không phải `postgres`/superuser. Nó chỉ có quyền cần thiết đối với bảng liên quan. Nếu function có lỗ hổng, phạm vi quyền mà nó thực thi cũng được giới hạn tốt hơn.

### 6.2. Ví dụ PostgreSQL minh họa

Giả sử các schema `api`, `app_data` và bảng `app_data.products` đã được tạo bởi quá trình migration. Đoạn sau là **mẫu thiết kế để điều chỉnh**, không phải script cài đặt độc lập cho mọi môi trường:

```sql
-- Thực thi trong quá trình triển khai bằng tài khoản quản lý DDL.
CREATE ROLE app_runtime LOGIN;
CREATE ROLE report_fn_owner NOLOGIN;

-- Tài khoản sở hữu function chỉ cần truy cập bảng cụ thể.
GRANT USAGE ON SCHEMA app_data TO report_fn_owner;
GRANT SELECT ON app_data.products TO report_fn_owner;

BEGIN;

CREATE FUNCTION api.list_published_products(p_category_id integer)
RETURNS TABLE (product_id bigint, product_name text)
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $function$
    SELECT p.id, p.name
    FROM app_data.products AS p
    WHERE p.category_id = p_category_id
      AND p.is_published = true
$function$;

-- Thao tác thay chủ sở hữu cần quyền DDL tương ứng.
ALTER FUNCTION api.list_published_products(integer)
OWNER TO report_fn_owner;

-- Function PostgreSQL thường có quyền EXECUTE mặc định cho PUBLIC:
-- thu hồi trong cùng transaction khi tạo để tránh cửa sổ cấp quyền.
REVOKE ALL ON FUNCTION api.list_published_products(integer) FROM PUBLIC;
GRANT USAGE ON SCHEMA api TO app_runtime;
GRANT EXECUTE ON FUNCTION api.list_published_products(integer)
TO app_runtime;

COMMIT;
```

**Giả định của ví dụ:** kiểu dữ liệu `p.id` đúng là `bigint`, `p.name` là `text`, người chạy migration có quyền thay owner, các schema/bảng tồn tại và `app_runtime` không nhận thêm quyền từ role khác. Trong thực tế cần cấu hình mật khẩu/secret, quyền `CONNECT`, sở hữu schema, default privileges và lifecycle role theo hệ thống quản trị tài khoản; không sử dụng trực tiếp mẫu này khi chưa kiểm chứng.

Điểm bảo mật:

- **`SECURITY DEFINER`** giúp caller chạy một truy vấn được giới hạn thông qua quyền của `report_fn_owner`.
- **`search_path` được cố định** và tên bảng được schema-qualify; `pg_temp` đặt ở cuối giúp giảm rủi ro đối tượng giả mạo trong quá trình resolve tên. Các function phức tạp vẫn cần xem xét name resolution của mọi object/operator/function được sử dụng.
- **Thu hồi quyền `PUBLIC`** tránh việc một function nhạy cảm được mọi role có quyền truy cập database thực thi theo quyền mặc định.
- **Không cấp SELECT trực tiếp** trên `app_data.products` cho `app_runtime` chỉ vì function cần đọc bảng đó.
- **`report_fn_owner` phải có quyền tối thiểu**. Nếu nó được cấp quyền rộng, `SECURITY DEFINER` sẽ trở thành cầu nối nâng quyền nguy hiểm.

PostgreSQL `SECURITY DEFINER` rất nhạy cảm với `search_path`, schema cho phép người khác tạo object và hàm/operator được resolve động. **Không xem `SET search_path` đơn lẻ là bảo đảm tuyệt đối**: cần tránh đặt schema người dùng ghi được trong đường tìm kiếm, schema-qualify đối tượng và review từng biểu thức của function.

### 6.3. Quyền mặc định của function và schema

Một vấn đề thường bị bỏ sót: PostgreSQL thông thường cấp `EXECUTE` trên function mới cho `PUBLIC` theo default privileges, trừ khi đã thay đổi chính sách mặc định. Vì vậy:

- Thu hồi quyền `PUBLIC` trong **cùng giao dịch tạo function** nếu function cần hạn quyền.
- Xem xét `ALTER DEFAULT PRIVILEGES` cho role/schema phù hợp, không giả định các chính sách của role khác tự được áp dụng.
- Kiểm tra schema `api` có `USAGE` đúng phạm vi; schema `app_data` không tự cho runtime đọc bảng trực tiếp.
- Nếu dùng function overload, xét tất cả signature và quyền trên từng function tương ứng.

### 6.4. Row-level security không tự cứu mọi `SECURITY DEFINER`

PostgreSQL có **row-level security (RLS)** để hạn chế dòng theo chính sách. Tuy nhiên, một số vai trò hoặc chủ sở hữu bảng có thể **bỏ qua RLS** theo quy tắc của PostgreSQL; còn `SECURITY DEFINER` có thể chạy dưới danh tính khác với caller.

Do đó, phải kiểm tra **owner thực sự của bảng/function**, thuộc tính `BYPASSRLS`, cách cấu hình `FORCE ROW LEVEL SECURITY` khi phù hợp, và nguồn định danh mà policy sử dụng. **Không mặc định RLS áp dụng y hệt khi đổi từ `INVOKER` sang `DEFINER`.**

Nếu ứng dụng dùng chung một login DB cho mọi người dùng, việc truyền `tenant_id` qua tham số function mà không kiểm tra quyền cũng chưa giải quyết được phân quyền: client có thể yêu cầu một tenant khác. Một cơ chế kiểm tra principal/tenant đáng tin cậy phải tồn tại ở tầng ứng dụng hoặc ở database với nguồn danh tính và policy được thiết kế đúng.

## 7. MySQL: `SQL SECURITY DEFINER` và `INVOKER`

MySQL hỗ trợ cơ chế bảo mật của stored routine qua `SQL SECURITY DEFINER` và `SQL SECURITY INVOKER`. Ở chế độ `DEFINER`, routine thực thi những thao tác bên trong theo ngữ cảnh quyền của tài khoản definer; ở `INVOKER`, quyền của caller được áp dụng.

Ví dụ về một routine chỉ đọc sản phẩm công bố (cú pháp minh họa, các công cụ dòng lệnh có thể yêu cầu chỉnh dấu phân tách `DELIMITER` khi tạo procedure):

```sql
DELIMITER $$

CREATE DEFINER = 'report_definer'@'localhost'
PROCEDURE shopdb.list_published_products(IN p_category_id INT)
SQL SECURITY DEFINER
BEGIN
    SELECT product_id, product_name
    FROM shopdb.products
    WHERE category_id = p_category_id
      AND is_published = 1;
END$$

DELIMITER ;
```

Sau khi tạo routine, người quản trị cấp quyền theo danh tính ứng dụng:

```sql
GRANT EXECUTE ON PROCEDURE shopdb.list_published_products
TO 'app_runtime'@'app-host';
```

**Điều kiện quan trọng:** tài khoản `report_definer` phải tồn tại với quyền tối thiểu trên `shopdb.products`; `app_runtime` phải có quyền kết nối và không được kế thừa những quyền thừa. Định danh gồm phần user/host là đặc trưng của MySQL, phải khớp với cấu hình thật. Quyền tạo routine, tạo definer tùy ý và quyền thay đổi routine cần được giới hạn ở quy trình migration đáng tin cậy.

Các vấn đề phải kiểm tra trong MySQL:

- Definer **không nên** là tài khoản DBA/superuser chỉ vì việc tạo procedure dễ hơn.
- Tránh phụ thuộc vào definer bị xóa hoặc thay đổi ngoài kiểm soát; kiểm tra lifecycle của tài khoản và routine.
- Xem xét quyền role đang hoạt động của definer/invoker theo phiên bản và cấu hình MySQL thực tế.
- Không cho người dùng thay đổi tên routine hoặc câu SQL trong body qua một trường request tùy ý.
- Kiểm tra việc gọi routine bằng caller thật, không chỉ bằng tài khoản có toàn quyền trong môi trường phát triển.

## 8. Stored procedure có SQL động: quyền tối thiểu vẫn không sửa injection

Một sai lầm phổ biến là cho rằng mọi lệnh nằm trong stored procedure đều đã được database bảo vệ. Nếu procedure **tự tạo chuỗi SQL** từ dữ liệu chưa tin cậy, ranh giới dữ liệu–cú pháp vẫn bị phá.

### 8.1. Ví dụ SQL Server có lỗi

```sql
CREATE OR ALTER PROCEDURE dbo.SearchInvoicesUnsafe
    @SortExpression nvarchar(200)
AS
BEGIN
    DECLARE @sql nvarchar(max) =
        N'SELECT InvoiceId, Amount FROM dbo.Invoices ORDER BY '
        + @SortExpression;

    EXEC (@sql);
END;
GO
```

Ở đây caller gửi một string được đặt trực tiếp sau `ORDER BY`. Procedure **không kiểm soát** chuỗi ấy chỉ chứa tên cột và từ khóa định sẵn. Nếu procedure chạy bằng security context có quyền rộng, rủi ro có thể vượt xa quyền trực tiếp của login gọi procedure.

Không chữa lỗi bằng cách chỉ cấp `EXECUTE` cho caller. **Chính body procedure phải được sửa** để tạo query an toàn, và security context vẫn phải có quyền tối thiểu.

### 8.2. Cách xây SQL động có kiểm soát

Trong trường hợp phải tạo câu SQL động, có thể **allowlist cột và chiều**, rồi bind các giá trị bằng `sp_executesql`:

```sql
CREATE OR ALTER PROCEDURE dbo.SearchInvoices
    @CustomerId int,
    @SortKey nvarchar(20),
    @Descending bit
AS
BEGIN
    SET NOCOUNT ON;

    IF @SortKey NOT IN (N'date', N'amount')
       OR @SortKey IS NULL
    BEGIN
        THROW 50001, 'Unsupported sort field', 1;
    END;

    DECLARE @ColumnName sysname =
        CASE @SortKey
            WHEN N'date' THEN N'CreatedAt'
            WHEN N'amount' THEN N'Amount'
        END;

    DECLARE @Direction nvarchar(4) =
        CASE WHEN @Descending = 1 THEN N'DESC'
             ELSE N'ASC'
        END;

    DECLARE @sql nvarchar(max) =
        N'SELECT InvoiceId, Amount FROM dbo.Invoices '
      + N'WHERE CustomerId = @BoundCustomerId '
      + N'ORDER BY ' + QUOTENAME(@ColumnName)
      + N' ' + @Direction + N', InvoiceId ASC';

    EXEC sys.sp_executesql
        @sql,
        N'@BoundCustomerId int',
        @BoundCustomerId = @CustomerId;
END;
GO
```

Trong ví dụ này:

1. `@SortKey` chỉ được chọn giữa hai **mã nghiệp vụ**; tên cột được lấy từ literal cố định.
2. `@Direction` chỉ có `ASC` hoặc `DESC` do procedure tạo, không đến trực tiếp từ chuỗi client.
3. `QUOTENAME` biểu diễn identifier đúng ngữ pháp SQL Server, nhưng **không thay thế allowlist**. Hàm này không quyết định cột nào được phép xem/sắp xếp.
4. `@CustomerId` được binding thành `@BoundCustomerId` bên trong câu SQL động, không được nối thành text.
5. `InvoiceId ASC` là tiêu chí phụ để thứ tự ổn định trong một trạng thái dữ liệu.

**Giới hạn quan trọng:** đây là ví dụ xây SQL an toàn trước injection, **chưa phải procedure đầy đủ về authorization**. `@CustomerId` do caller gửi **không chứng minh** người gọi có quyền với khách hàng đó. Procedure/app phải kiểm tra phạm vi tenant/ACL bằng một nguồn danh tính đáng tin cậy. Ngoài ra, **SQL động có thể không hưởng ownership chaining theo cách giống SQL tĩnh**, nên cần cơ chế cấp quyền phù hợp (chẳng hạn module signing hoặc một `EXECUTE AS` được giới hạn) và kiểm thử với tài khoản runtime thực tế.

Trước khi triển khai, cần xử lý rõ `@Descending IS NULL` theo hợp đồng API; ví dụ trên ngầm xem NULL như `ASC` qua nhánh `ELSE`. Với API yêu cầu giá trị bắt buộc, hãy từ chối NULL bằng validation riêng để tránh hiểu nhầm.

## 9. Ngăn leo thang quyền thông qua procedure

Một procedure có đặc quyền cao là **điểm trung gian có quyền** giữa caller và đối tượng database. Dù caller không có quyền `SELECT` hoặc `UPDATE` trực tiếp, procedure có thể thực hiện thao tác thay caller nếu mô hình bảo mật cho phép. Vì vậy việc cấp `EXECUTE` phải dựa trên **khả năng thực tế của procedure**, không chỉ dựa trên tên hoặc số dòng code.

### 9.1. Nguy cơ khi procedure quá “đa năng”

Ví dụ một procedure tên `ExecuteAdminAction` nhận `@Action` và `@Object` rồi dựa vào những chuỗi này để cập nhật bất cứ bảng nào. Dù ứng dụng chỉ cần một chức năng nhỏ, việc cấp `EXECUTE` có thể vô tình cho phép gọi nhiều nhánh khác nhau.

Thiết kế tốt hơn:

- Tách thành những procedure hẹp như `GetPublishedProducts`, `CreateOrder`, `ApproveRefund`.
- Cấp quyền `EXECUTE` cho **role tương ứng với chức năng**, không gom mọi procedure vào một role tổng quát.
- Xác minh ở server những end user nào được thực hiện từng hành động.
- Nếu procedure có tham số chọn hành động, dùng **allowlist nghiệp vụ** và giới hạn quyền theo từng nhánh; không cho phép truyền SQL fragment, tên bảng hoặc quyền tùy ý.

### 9.2. Quyền sửa procedure nguy hiểm hơn vẻ ngoài

Giả sử một role được quyền `ALTER`/`CREATE OR REPLACE` procedure chạy dưới `DEFINER` quyền cao. Role đó có thể tìm cách **thay đổi nội dung mà security context có quyền cao sẽ thực thi**. Đây là một ranh giới leo thang quyền quan trọng.

Vì vậy:

1. Tài khoản runtime không được tùy ý sửa procedure/function/schema.
2. Migration được thực hiện bằng role quản trị riêng, có kiểm soát review, ký hoặc triển khai phù hợp.
3. Chặn khả năng một user ít quyền tạo object giả mạo trong schema/path mà procedure tin cậy.
4. Theo dõi thay đổi DDL, owner/definer và grant; review quyền sau mỗi migration.
5. Không cất bí mật quản trị database trong cấu hình runtime chỉ để thuận tiện triển khai.

### 9.3. Quyền tối thiểu cho tác vụ ngoài database

Một số database cung cấp tính năng liên quan file hệ thống, chạy chương trình, network, extension hoặc liên kết sang nguồn dữ liệu khác. Đây là các quyền rủi ro cao và thường **không cần** cho nghiệp vụ gọi procedure đọc/ghi dữ liệu thông thường.

Trong SQL Server, không nên bật/cấp các năng lực thực thi OS như `xp_cmdshell` chỉ để một procedure làm việc đơn giản. Với PostgreSQL/MySQL, cũng cần tránh cấp quyền superuser, quyền thao tác file/extension hoặc quyền quản trị nếu không được chứng minh là cần thiết. **Quyền quá rộng có thể biến một lỗi logic hoặc injection nhỏ thành xâm phạm hệ thống lớn hơn.**

## 10. Least privilege không thay thế authorization nghiệp vụ

**Database authorization** và **application authorization** thường ở hai tầng khác nhau.

Ví dụ `app_runtime` được `EXECUTE dbo.GetInvoice`. Điều này nghĩa là **login của ứng dụng có thể gọi procedure** theo quyền database, không nghĩa Alice có quyền xem mọi hóa đơn mà procedure trả về.

| Câu hỏi | Bên chịu trách nhiệm chính | Biện pháp |
| --- | --- | --- |
| `app_runtime` có được gọi `GetInvoice` không? | Database role/permission | `GRANT EXECUTE` có giới hạn |
| Alice có được xem hóa đơn 42 không? | Authorization nghiệp vụ, có thể tích hợp DB policy | Kiểm tra owner/tenant/ACL theo danh tính xác thực |
| `GetInvoice` có an toàn trước SQL injection không? | Code procedure và driver/DB API | SQL tĩnh hoặc parameterization + allowlist cấu trúc |
| Hóa đơn được phép xem có field nào cần ẩn không? | Field-level authorization/serialization | Chỉ trả các trường được phép |
| HTML hiển thị hóa đơn có an toàn không? | Tầng output | Output encoding theo ngữ cảnh |
| Một lần gọi có thể chiếm toàn bộ hệ thống không? | Thiết kế và vận hành database | Limit, timeout, index, quota, giám sát |

### 10.1. Đừng tin `tenantId` hay `userId` do client khai báo

Một procedure có tham số `@TenantId` là bình thường khi **giá trị đó do ứng dụng suy ra từ danh tính đã xác thực và truyền qua binding**. Nếu ứng dụng chuyển trực tiếp `?tenantId=123` từ URL xuống procedure rồi coi đó là “kiểm tra quyền”, client có thể thay ID.

Tại biên API cần kiểm tra **subject, action, resource, context**. Đối với mô hình multi-tenant:

- Scope vào đúng tenant được xác thực.
- Kiểm tra ACL/owner khi có hạn quyền sâu hơn trong tenant.
- Không để owner/definer rộng làm rơi điều kiện kiểm soát quyền ở câu truy vấn.
- Cân nhắc kiểm tra lại quyền khi thao tác bất đồng bộ, export dữ liệu hoặc trạng thái thay đổi.

Một stored procedure có thể giúp đặt kiểm tra quyền gần dữ liệu, nhưng vẫn phải biết **ngữ cảnh chủ thể đến từ đâu và có thể bị giả mạo không**.

### 10.2. Bảo đảm tính nguyên tử của kiểm tra quyền khi ghi

Với thao tác cập nhật trạng thái, chỉ kiểm tra quyền ở một truy vấn rồi sửa bằng truy vấn khác có thể tạo *time-of-check/time-of-use (TOCTOU)*. Khi phù hợp, thực hiện cập nhật có điều kiện hoặc giao dịch:

```sql
-- Pseudocode SQL có placeholder: cấu trúc cụ thể tùy hệ quản trị.
UPDATE orders
SET status = ?
WHERE id = ?
  AND tenant_id = ?
  AND status = ?;
```

Các giá trị phải được binding; số dòng bị ảnh hưởng cần được kiểm tra. Nếu còn điều kiện ACL hoặc quyền duyệt, hãy kết hợp chúng vào logic giao dịch/kiểm tra khóa phù hợp thay vì chỉ kiểm tra tenant. **Procedure có quyền UPDATE không có nghĩa mọi lần cập nhật đều hợp lệ về nghiệp vụ.**

## 11. Vai trò của quyền tối thiểu trong phòng chống injection

Một lỗ hổng injection có thể tìm cách biến dữ liệu thành câu lệnh khác. Khi tài khoản DB quá nhiều quyền, việc khai thác có thể ảnh hưởng tới nhiều tài nguyên hơn.

```mermaid
flowchart LR
    A["Input không tin cậy"] --> B["Lỗi ghép SQL trong procedure"]
    B --> C["Parser thực thi cấu trúc ngoài dự kiến"]
    C --> D{"Quyền hiệu lực của security context?"}
    D -->|"Quyền rộng"| E["Phạm vi thiệt hại có thể lớn"]
    D -->|"Quyền tối thiểu"| F["Giới hạn tập đối tượng/thao tác có thể thực hiện"]
    G["Binding + allowlist + kiểm tra quyền"] --> H["Ngăn lỗi và hạn chế tác động từ đầu"]
```

**Defense in depth** đòi hỏi đồng thời:

1. **Phòng ngừa tại nguồn:** validation theo kiểu/ý nghĩa, giới hạn cấu trúc và số lượng input.
2. **Phòng ngừa tại sink:** dùng SQL tĩnh, bind parameter; nếu cần SQL động, mapping cấu trúc từ allowlist.
3. **Phân quyền:** kiểm tra end user có quyền thực hiện action trên đúng tài nguyên.
4. **Quyền database tối thiểu:** runtime và definer chỉ có những quyền cần thiết.
5. **Giới hạn vận hành:** giới hạn kết quả, timeout, quota, transaction/lock, index và quan sát truy vấn.
6. **Output safety:** không vì dữ liệu đến từ stored procedure mà đưa thẳng vào HTML, template source hoặc shell.

Quyền tối thiểu **không chữa được lỗi query logic** bên trong một procedure được phép chạy. Ví dụ procedure chỉ có quyền đọc bảng sản phẩm nhưng một điều kiện SQL động bị thay đổi có thể vẫn đọc **nhiều dòng hơn dự kiến trong bảng sản phẩm**. Vì vậy người học không nên xem đây là cơ chế ngăn injection chính.

## 12. Vận hành: tách migration, runtime và tác vụ nền

Một ứng dụng doanh nghiệp thường có nhiều loại tiến trình:

| Loại tiến trình | Quyền nên cấp | Điều cần tránh |
| --- | --- | --- |
| **Web/API runtime** | Gọi những procedure phục vụ API tương ứng, quyền dữ liệu tối thiểu | `db_owner`, quyền DDL, mọi `EXECUTE` không cần thiết |
| **Reporting worker** | Gọi procedure báo cáo, đọc nguồn dữ liệu được phép | Dùng credential quản trị để tối ưu hóa tốc độ phát triển |
| **Job sửa dữ liệu có kiểm soát** | Quyền ghi có giới hạn theo tác vụ, log/audit | Mọi job dùng chung một tài khoản có quyền toàn cục |
| **Migration/DDL** | Tạo/sửa bảng, procedure, grant trong thời điểm triển khai | Dùng credential DDL cho request hàng ngày |
| **Monitoring/health** | Đọc metadata/chỉ số cần thiết, không truy vấn dữ liệu bí mật | Cấp quyền đọc mọi bảng vì tiện xây dashboard |

### 12.1. Secret management và connection pool

- Không hard-code mật khẩu hoặc token DB trong mã, file cấu hình công khai hoặc log.
- Dùng secret manager/identity integration phù hợp; xoay vòng credential và thu hồi tài khoản cũ có quy trình.
- Mỗi dịch vụ hoặc workload có thể cần role riêng. Không dùng một tài khoản siêu quyền chia sẻ cho mọi thành phần.
- Kiểm tra connection pool có **reset session state** đầy đủ khi trả kết nối, đặc biệt nếu ứng dụng dùng `SET ROLE`, session variables, temporary objects hoặc context ảnh hưởng quyền.
- Đảm bảo các tác vụ nền, queue consumer và batch export không lặng lẽ sử dụng credential có phạm vi rộng hơn API mà chúng phục vụ.

Đối với đa tenant, việc lưu tenant trong một biến session DB phải có thiết kế ranh giới đáng tin cậy; **không giả định một biến do client hoặc truy vấn có thể sửa đã tự trở thành identity không thể giả mạo**.

### 12.2. Kiểm soát drift quyền

Quyền có thể mở rộng ngoài ý định sau nhiều lần sửa lỗi production:

```text
Tuần 1: GRANT EXECUTE một procedure.
Tuần 2: lỗi permission denied khi thêm dynamic SQL.
Tuần 3: cấp SELECT toàn schema để chạy nhanh.
Tuần 4: thêm db_owner để migration thuận tiện.

Kết quả: app_runtime không còn theo least privilege.
```

Khi gặp lỗi permission denied, hãy xác định **quyền nào thực sự thiếu và vì sao**. Có thể cần sửa ownership chain, module signing, thiết kế definer hoặc tách procedure; không mặc định mở rộng quyền cho toàn database. Duy trì hạ tầng cấu hình quyền như code, review thay đổi GRANT/REVOKE và đo chênh lệch quyền giữa môi trường.

## 13. Kiểm thử quyền tối thiểu cho stored procedure

Kiểm thử cần sử dụng **đúng database principal có quyền tương đương production**. Test chạy dưới DBA/superuser thường bỏ qua vấn đề quan trọng nhất của bài.

### 13.1. Ma trận kiểm thử

| Trường hợp | Kỳ vọng |
| --- | --- |
| `app_runtime` gọi procedure được cấp quyền | Thành công nếu input/ngữ cảnh nghiệp vụ hợp lệ |
| `app_runtime` gọi procedure không được cấp quyền | Bị từ chối |
| `app_runtime` đọc trực tiếp bảng nội bộ không được cấp quyền | Bị từ chối |
| `app_runtime` thực hiện DDL như `ALTER TABLE` | Bị từ chối |
| Runtime sửa định nghĩa procedure có `DEFINER`/`OWNER` | Bị từ chối |
| SQL tĩnh trong procedure với giá trị có dấu nháy | Xử lý như giá trị, không biến thành cú pháp |
| Procedure tạo SQL động với sort ngoài allowlist | Từ chối trước khi chạy SQL động |
| Caller hợp lệ nhưng không có quyền với bản ghi khác tenant | Không đọc/ghi bản ghi ngoài quyền |
| Role `PUBLIC` hoặc role thừa có quyền gọi function nhạy cảm | Phát hiện và thu hồi quyền ngoài chính sách |
| PostgreSQL definer sở hữu function nhưng không phải superuser | Chỉ thực thi các quyền được cấp có giới hạn |
| Schema trong `search_path` bị người dùng khác ghi được | Không cho phép chi phối object resolution của definer |
| Procedure báo cáo có đầu vào khiến truy vấn rất tốn tài nguyên | Bị giới hạn bằng timeout/quota/range phù hợp |
| Job export lấy dữ liệu sau khi quyền người dùng bị thu hồi | Áp dụng chính sách quyền tại thời điểm truy cập kết quả |
| Triển khai migration mới | Không làm mở rộng quyền của runtime ngoài ý định |

### 13.2. Kiểm tra hiệu lực quyền, không chỉ kiểm tra GRANT trên giấy

Một tài khoản có thể được cấp quyền trực tiếp, qua role, qua schema, kế thừa từ role khác, ownership chain hoặc security context. Vì vậy, chỉ nhìn một dòng `GRANT EXECUTE` **không đủ** để chứng minh tài khoản không có quyền khác.

Ở môi trường kiểm thử, cần xác minh:

1. Đăng nhập hoặc giả lập chính xác `app_runtime`.
2. Gọi procedure được cho phép và so sánh kết quả với yêu cầu nghiệp vụ.
3. Thử thao tác không được cấp quyền **bằng lệnh an toàn/metadata phù hợp**, không chạy DDL phá hoại trên production.
4. Kiểm tra chủ sở hữu/definer thực sự khi procedure chạy.
5. Rà soát quyền trực tiếp và kế thừa trên bảng, schema, database, role và object nhạy cảm.
6. Với SQL động, xác định quyền của câu lệnh động được kiểm tra dưới security context nào.
7. Kiểm tra điều kiện tenant/ACL và quyền action bằng nhiều principal.
8. Quan sát thời gian chạy, connection pool, lock và query timeout cho input hợp lệ nhưng nặng.

Kết quả quan trọng nhất là **một principal bị giới hạn quyền thực sự không thể làm ngoài phạm vi**, chứ không chỉ là mã ứng dụng không tự gọi những thao tác đó trong bài test thông thường.

### 13.3. Kiểm thử injection và authorization phải tách riêng

Một procedure có thể được gọi bằng account có quyền tối thiểu mà vẫn bị SQL injection làm thay đổi truy vấn **trong tập quyền vốn có**. Ngược lại, một procedure có query hoàn toàn parameterized vẫn có thể đọc bản ghi người khác nếu không có quyền cấp đối tượng.

Do đó, cần ít nhất ba nhóm test độc lập:

- **Sink safety:** input không được nối thành cú pháp SQL; giá trị được bind; cấu trúc động từ allowlist.
- **Database least privilege:** DB principal không có quyền chạy procedure/bảng/thao tác ngoài danh sách được phép.
- **Business authorization:** end user có quyền với tài nguyên và hành động cụ thể, kể cả khi procedure đã được cấp `EXECUTE`.

Một test trả `403` không chứng minh câu SQL đã chống injection; một test binding thành công cũng không chứng minh quyền dữ liệu. **Mỗi thuộc tính bảo mật phải có bằng chứng riêng.**

## 14. Các quan niệm sai cần tránh

**“Chỉ cần cấp quyền EXECUTE cho app là đủ an toàn.”** Không. Phải xem procedure làm gì, quyền hiệu lực của body, logic authorization và các quyền khác của account.

**“Procedure chạy trong database nên tự động chống SQL injection.”** Không. Dynamic SQL nối chuỗi vẫn có thể làm dữ liệu thành cú pháp.

**“Cứ chạy `EXECUTE AS OWNER` hoặc `SECURITY DEFINER` là sửa được lỗi permission denied.”** Đó có thể là nâng quyền quá mức. Phải xem xét đúng owner/definer, search path, ACL và quyền cần thiết.

**“Tài khoản DB quyền ít thì không cần phân quyền Alice và Bob.”** Không. Một app login có thể phục vụ nhiều user; quyền DB không đủ phân biệt quyền trên từng bản ghi.

**“Chỉ cần REVOKE SELECT là caller không thể lấy dữ liệu bảng.”** Không nhất thiết. Nếu caller được chạy một procedure trả dữ liệu từ bảng thông qua security context thích hợp, họ vẫn nhận những dữ liệu procedure được phép trả. Phải giới hạn **khả năng của procedure**.

**“Đã giới hạn row count thì không còn rủi ro availability.”** Không. Truy vấn vẫn có thể phải sort/scan/lock nhiều dữ liệu trước khi trả một số dòng nhỏ.

**“Sanitizer làm cho giá trị gửi vào procedure đáng tin.”** Không. Sanitizer phụ thuộc ngữ cảnh; quyền truy cập và SQL binding là lớp khác.

**“Môi trường dev chạy thành công với admin nghĩa là prod sẽ an toàn.”** Không. Cần chạy test với principal bị giới hạn quyền, kiểm tra cả thao tác được phép và bị từ chối.

## 15. Tình huống thiết kế: đặt hàng và báo cáo doanh thu

Một ứng dụng bán hàng có ba tác vụ:

1. Khách hàng tra sản phẩm đã công bố.
2. Khách hàng tạo đơn hàng của chính mình.
3. Nhân viên tài chính xuất báo cáo doanh thu tổng hợp.

Thiết kế ban đầu dùng một `app_db_admin` có `db_owner`, gọi mọi stored procedure và đọc mọi bảng. Điều này **vượt xa nhu cầu của từng tác vụ**. Nếu endpoint báo cáo hoặc procedure có lỗi injection, tác động có thể lan sang cập nhật đơn hàng và quản trị schema.

Thiết kế giảm quyền có thể gồm:

| Thành phần | Vai trò/quyền dự kiến | Kiểm tra nghiệp vụ bổ sung |
| --- | --- | --- |
| API danh mục | `EXECUTE GetPublishedProducts` | Chỉ sản phẩm được công bố |
| API đặt hàng | `EXECUTE CreateOrder` qua role phù hợp | User đã xác thực, số lượng/tồn kho, owner đơn hàng |
| Worker báo cáo | `EXECUTE GetSalesSummary` | Chỉ người có quyền tài chính và phạm vi dữ liệu cho phép |
| Tài khoản triển khai | Quyền DDL cần cho migration | Không sử dụng trong request/runtime |
| Definer/owner được ủy quyền | Chỉ đọc/ghi những bảng mà các procedure nhất định cần | Không có quyền DB quản trị không liên quan |

**Câu hỏi khi thiết kế:**

1. Runtime có cần `SELECT` trực tiếp trên bảng đơn hàng không, hay chỉ cần `EXECUTE` procedure hẹp?
2. Procedure báo cáo chạy theo quyền `INVOKER` hay `DEFINER`? Nếu dùng `DEFINER`, role đó có thực sự chỉ cần `SELECT` trên nguồn doanh thu?
3. Nếu khách hàng thay `orderId`, đâu là kiểm tra ngăn đọc đơn hàng của người khác?
4. Nếu `sort=...` vào procedure báo cáo, nó được ánh xạ sang hằng số hay nối thành SQL động?
5. Khi thêm trường dữ liệu mới, migration có vô tình mở `GRANT SELECT` toàn schema cho account runtime không?
6. Ai có quyền thay đổi procedure hoặc hàm đặc quyền, và thay đổi đó có được review/audit không?
7. Nếu một query hợp lệ nhưng tốn tài nguyên, đâu là limit/timeout/quota và ai có thể hủy lệnh?

Một thiết kế đạt yêu cầu sẽ chứng minh **chức năng nghiệp vụ hoạt động với tập quyền tối thiểu**, đồng thời từ chối thao tác ngoài danh sách, giữ input tách khỏi cú pháp SQL, kiểm soát quyền người dùng đối với dữ liệu và giới hạn rủi ro vận hành.

## 16. Checklist review quyền database trước khi triển khai

Đối với mỗi dịch vụ dùng stored procedure, hãy xác định:

1. **Principal runtime nào thực sự đăng nhập database?** Nó có dùng chung với migration, báo cáo hoặc worker không?
2. **Danh sách procedure cần gọi là gì?** Có thể cấp `EXECUTE` theo object thay vì toàn schema/database không?
3. **Quyền trực tiếp trên bảng nào là cần thiết?** Có đang cấp dư vì ownership chain, dynamic SQL hoặc thiết kế definer chưa đúng không?
4. **Procedure chạy dưới security context nào?** Caller, owner, definer hay quyền từ module signing?
5. **Owner/definer có quyền gì?** Có superuser/admin/DDL/quyền file/OS thừa không?
6. **Runtime có thể sửa procedure/schema/object phụ trợ không?** Có khả năng giả mạo object qua `search_path`/schema không?
7. **Đầu vào procedure có vào SQL động không?** Giá trị được bind, identifier/keyword được chọn từ allowlist chưa?
8. **Authorization nghiệp vụ ở đâu?** Tenant, owner, ACL và action có kiểm tra bằng nguồn danh tính đáng tin cậy không?
9. **Có quyền cấp mặc định hoặc kế thừa ngoài ý định không?** Đã xem `PUBLIC`, role membership và grant cũ chưa?
10. **Test chạy bằng role runtime thật chưa?** Có thử quyền bị từ chối và các ca injection/over-authorized access không?
11. **Quyền có được quản lý qua migration và audit không?** Có kế hoạch thu hồi grant/credential không còn sử dụng không?
12. **Giới hạn availability và output safety ở đâu?** Có quota, timeout, giám sát, encoding và giới hạn dữ liệu được trả không?

Checklist này là **khung rà soát**, không thay thế việc đọc quyền hiện hành và thử nghiệm thực tế trên hệ quản trị đang dùng.

## 17. Ghi nhớ

**Least privilege database user giới hạn những thao tác mà tài khoản ứng dụng và security context của stored procedure thực sự có thể thực hiện.** Một ứng dụng chỉ cần gọi vài procedure hẹp không nên mặc định kết nối bằng tài khoản có quyền quản trị, `ALL PRIVILEGES` hoặc quyền đọc/ghi mọi bảng.

**Stored procedure không tự động chặn injection hoặc vượt quyền.** Phải dùng SQL tĩnh hoặc parameterization, kiểm soát cấu trúc SQL động qua allowlist, xác định quyền `INVOKER/DEFINER/OWNER` theo hệ quản trị và kiểm tra authorization của end user trên từng hành động/tài nguyên. Nếu nâng quyền qua procedure, hãy giới hạn **cả quyền của definer/owner lẫn khả năng của chính procedure**.

Nguyên tắc review cốt lõi: **“Nếu request hoặc procedure bị khai thác, tài khoản DB và context thực thi hiện tại có thể làm được những gì — và những quyền đó có thực sự cần cho nghiệp vụ này không?”**
