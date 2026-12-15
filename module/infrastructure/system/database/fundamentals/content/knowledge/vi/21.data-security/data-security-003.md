# Quyền trên cơ sở dữ liệu, lược đồ, bảng và thao tác

Một ứng dụng quản lý khóa học có nhiều loại người dùng: học viên xem thông tin đăng ký của mình, nhân viên cập nhật trạng thái lớp, tác vụ nền nhập dữ liệu và quản trị viên thay đổi cấu trúc bảng. Nếu tất cả kết nối đều dùng một tài khoản có toàn quyền, một lỗi trong ứng dụng hoặc một câu SQL sai có thể gây ảnh hưởng đến toàn bộ cơ sở dữ liệu.

DBMS cung cấp **quyền (privileges)** để xác định vai trò nào được phép kết nối, nhìn thấy một lược đồ, đọc bảng, thêm hàng, sửa một số cột, gọi hàm hoặc thực hiện thao tác quản trị. Thiết kế quyền tốt giúp mỗi thành phần chỉ có đủ khả năng cần thiết cho công việc của nó.

Bài học thuộc chương **Bảo mật dữ liệu** của module **DATABASE_FUNDAMENTALS**. Nội dung dùng PostgreSQL làm ví dụ chính. Tên quyền, mô hình role và cách cấp quyền có thể khác giữa PostgreSQL, MySQL, SQL Server, Oracle Database và SQLite.

Sau bài học, bạn có thể:

- Phân biệt xác thực danh tính với phân quyền thao tác.
- Hiểu role đăng nhập, role nhóm, quyền sở hữu và nguyên tắc đặc quyền tối thiểu.
- Mô tả các lớp quyền ở database, schema, table, column, sequence và function.
- Dùng `GRANT`, `REVOKE`, `ALTER DEFAULT PRIVILEGES` và `SET ROLE`.
- Thiết kế các role đọc, ghi, sở hữu và migration theo trách nhiệm riêng.
- Hiểu vì sao quyền `USAGE` trên schema và quyền trên bảng phải được cấp riêng.
- Phân biệt quyền thao tác dữ liệu với quyền thay đổi cấu trúc và quyền quản trị.
- Kiểm tra quyền hiệu lực, xử lý `PUBLIC`, role membership, `search_path` và row-level security.
- Triển khai thay đổi quyền an toàn qua migration và xác minh bằng tài khoản thực tế.

## 1. Xác thực và phân quyền là hai việc khác nhau

**Xác thực (authentication)** trả lời câu hỏi: “Kết nối này là ai?”

Ví dụ: PostgreSQL xác minh tài khoản `app_runtime` bằng cơ chế xác thực được cấu hình như mật khẩu, chứng chỉ, LDAP, Kerberos hoặc phương thức phù hợp khác.

**Phân quyền (authorization)** trả lời câu hỏi: “Danh tính hoặc role này được phép làm gì?”

Ví dụ:

- `app_runtime` có được kết nối database `training_db` không?
- Role có được truy cập schema `app` không?
- Có được đọc bảng `app.enrollments` không?
- Có được sửa cột `status` không?
- Có được xóa hàng hay xóa cả bảng không?
- Có được tạo hàm, trigger hoặc bảng mới không?

Một kết nối xác thực thành công **không có nghĩa** nó được phép đọc mọi bảng. Ngược lại, được cấp quyền trên một bảng cũng không tự làm cho một người có thể đăng nhập vào máy chủ.

Có thể hình dung đường đi:

```mermaid
flowchart TD
    A["Client gửi thông tin kết nối"]
    B["Authentication: xác minh danh tính"]
    C["CONNECT: được vào database?"]
    D["USAGE: được truy cập schema?"]
    E["Privilege: được thao tác trên object?"]
    F["RLS/Policy: được thấy hoặc sửa hàng nào?"]
    G["Thực hiện thao tác"]
    X["Từ chối"]
    A --> B
    B -->|Thành công| C
    B -->|Thất bại| X
    C -->|Có| D
    C -->|Không| X
    D -->|Có| E
    D -->|Không| X
    E -->|Có| F
    E -->|Không| X
    F -->|Được phép| G
    F -->|Bị chặn| X
```

Sơ đồ này mô tả các lớp kiểm soát phổ biến. Một DBMS có thể kiểm tra thêm quyền trên sequence, function, view, row policy, quyền sở hữu và các cơ chế bảo mật khác tùy câu lệnh.

## 2. Role trong PostgreSQL: người dùng và nhóm quyền

Trong PostgreSQL, **role** là đối tượng trung tâm để quản lý danh tính và quyền. Một role có thể:

- Có thuộc tính `LOGIN` để được dùng làm danh tính kết nối.
- Không có `LOGIN` và đóng vai trò nhóm quyền.
- Sở hữu database, schema, bảng, sequence hoặc function.
- Được cấp quyền trực tiếp trên đối tượng.
- Là thành viên của role khác để nhận quyền theo membership.

PostgreSQL không tách hoàn toàn khái niệm “user” và “group” thành hai loại đối tượng khác nhau. Một user có thể được mô hình hóa bằng role có `LOGIN`; một group thường là role `NOLOGIN`.

Ví dụ:

```sql
CREATE ROLE app_reader NOLOGIN;
CREATE ROLE app_writer NOLOGIN;
CREATE ROLE app_owner NOLOGIN;

CREATE ROLE app_runtime LOGIN;
```

Ý nghĩa:

- `app_reader`: nhóm quyền đọc.
- `app_writer`: nhóm quyền ghi.
- `app_owner`: role sở hữu các đối tượng ứng dụng.
- `app_runtime`: danh tính mà ứng dụng dùng để kết nối.

Không cần tạo một tài khoản có quyền cao cho mỗi dịch vụ. Có thể cấp membership cho role đăng nhập:

```sql
GRANT app_reader TO app_runtime;
GRANT app_writer TO app_runtime;
```

Khi membership cho phép kế thừa quyền, `app_runtime` có thể dùng các quyền của hai role nhóm. Cách kế thừa và khả năng `SET ROLE` còn phụ thuộc thuộc tính role và tùy chọn membership của phiên bản PostgreSQL; cần kiểm tra chính sách đang dùng.

**Nguyên tắc:** role nhóm mô tả quyền cần thiết; role đăng nhập đại diện cho kết nối hoặc dịch vụ cụ thể. Cách tách này giúp thay đổi quyền mà không phải cấp từng quyền riêng cho mọi tài khoản.

## 3. Đặc quyền tối thiểu (least privilege)

**Đặc quyền tối thiểu** nghĩa là mỗi role chỉ được cấp những quyền cần cho nhiệm vụ của nó, trong phạm vi và thời gian cần thiết.

Ví dụ một ứng dụng đọc danh sách khóa học không cần:

- `DROP TABLE`.
- `CREATE` schema.
- `TRUNCATE` bảng đăng ký.
- `UPDATE` trạng thái thanh toán.
- Quyền sở hữu database.
- Quyền superuser.

Nếu ứng dụng chỉ cần xem ba cột của một bảng, có thể giới hạn quyền ở mức cột hoặc cung cấp view chỉ chứa các trường được phép.

Bảng gợi ý:

| Thành phần | Nhu cầu | Role phù hợp |
| --- | --- | --- |
| API tra cứu | Đọc dữ liệu đã công bố. | `app_reader` |
| API cập nhật đăng ký | Đọc và sửa một số dữ liệu nghiệp vụ. | `app_writer` với quyền được giới hạn |
| Migration | Tạo/sửa bảng, chỉ mục, hàm. | `app_owner` hoặc role triển khai riêng |
| Tác vụ báo cáo | Đọc dữ liệu hoặc view tổng hợp. | Role đọc riêng cho báo cáo |
| Quản trị DB | Quản lý cấu hình, role, backup. | Role quản trị tách biệt, dùng có kiểm soát |

Không nên dùng chung một role superuser cho ứng dụng, migration và người quản trị. Superuser có thể bỏ qua nhiều kiểm soát quyền thông thường và gây hậu quả rộng nếu thông tin xác thực bị lộ.

## 4. Quyền được cấp ở những lớp nào?

Trong PostgreSQL, quyền được cấp trên nhiều loại đối tượng:

| Lớp đối tượng | Quyền hoặc khả năng tiêu biểu | Mục đích |
| --- | --- | --- |
| **Database** | `CONNECT`, `CREATE`, `TEMPORARY` | Kết nối, tạo schema hoặc tạo bảng tạm. |
| **Schema** | `USAGE`, `CREATE` | Tra cứu đối tượng hoặc tạo đối tượng trong schema. |
| **Table / view** | `SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER` | Đọc, ghi, xóa, tham chiếu hoặc tạo trigger. |
| **Column** | `SELECT`, `INSERT`, `UPDATE`, `REFERENCES` | Giới hạn thao tác ở một số cột. |
| **Sequence** | `USAGE`, `SELECT`, `UPDATE` | Lấy giá trị kế tiếp, đọc hoặc đặt giá trị sequence. |
| **Function / procedure** | `EXECUTE` | Gọi routine. |
| **Type / domain** | `USAGE` | Sử dụng kiểu dữ liệu do người dùng định nghĩa. |
| **Foreign data wrapper / server** | Các quyền riêng như `USAGE` | Dùng nguồn dữ liệu ngoài theo cấu hình. |

Quyền ở các lớp này **không tự động thay thế nhau**. Có quyền đọc bảng không đồng nghĩa có quyền tạo schema; có quyền `USAGE` trên schema không đồng nghĩa có quyền `SELECT` mọi bảng trong đó.

## 5. Quyền trên database

Một role thường cần quyền `CONNECT` để mở kết nối tới database.

```sql
GRANT CONNECT
ON DATABASE training_db
TO app_runtime;
```

Các quyền database phổ biến:

- `CONNECT`: cho phép kết nối.
- `CREATE`: cho phép tạo schema, publication và một số đối tượng database-level theo DBMS.
- `TEMPORARY` hoặc `TEMP`: cho phép tạo bảng tạm.

Ví dụ chỉ cấp quyền kết nối:

```sql
GRANT CONNECT ON DATABASE training_db TO app_runtime;
REVOKE CREATE ON DATABASE training_db FROM app_runtime;
```

Lệnh `REVOKE CREATE` chỉ có ý nghĩa nếu role đang có quyền đó trực tiếp, qua membership hoặc qua `PUBLIC`; cần kiểm tra quyền hiệu lực sau khi thay đổi.

### Database privilege không phải quyền đọc mọi bảng

Ngay cả khi `app_runtime` có `CONNECT`, nó vẫn cần quyền trên schema và đối tượng mà truy vấn sử dụng. Cấp `CONNECT` không làm role tự động đọc được `app.enrollments`.

PostgreSQL có các quyền mặc định trên database mới tạo, bao gồm các quyền liên quan `CONNECT` và `TEMPORARY` cho `PUBLIC` trong cấu hình thông thường. Vì vậy, khi cần giới hạn truy cập, phải xem cả quyền được cấp trực tiếp lẫn quyền đến từ `PUBLIC` và membership.

## 6. Quyền trên schema: USAGE và CREATE

Schema là không gian tên chứa bảng, view, sequence, function và các đối tượng khác.

Hai quyền quan trọng:

- `USAGE`: cho phép tra cứu/truy cập tên đối tượng trong schema, nếu role còn có quyền cần thiết trên chính đối tượng.
- `CREATE`: cho phép tạo đối tượng mới trong schema.

Ví dụ:

```sql
GRANT USAGE ON SCHEMA app TO app_reader;
GRANT USAGE ON SCHEMA app TO app_writer;
```

Để cho role triển khai tạo bảng:

```sql
GRANT USAGE, CREATE ON SCHEMA app TO app_owner;
```

`USAGE` trên schema không cấp quyền đọc bảng. Ví dụ role có `USAGE` nhưng không có `SELECT` trên `app.enrollments` vẫn không thể đọc bảng.

Tương tự, có `SELECT` trên bảng nhưng thiếu `USAGE` trên schema chứa bảng thì truy cập qua tên schema đó vẫn bị từ chối.

### Vì sao hạn chế CREATE trên schema dùng chung?

Nếu một role không đáng tin cậy có `CREATE` trên schema mà ứng dụng dùng trong `search_path`, nó có thể tạo đối tượng trùng tên để gây nhầm lẫn khi phân giải tên. Vì vậy:

- Chỉ role triển khai hoặc owner đáng tin cậy mới nên có `CREATE`.
- Role runtime thông thường chỉ cần `USAGE`.
- Không đặt schema do người dùng không tin cậy ghi được ở vị trí ưu tiên trong `search_path` của mã nhạy cảm.

## 7. Quyền trên bảng và view

Các quyền thao tác bảng thường gặp trong PostgreSQL:

| Quyền | Cho phép |
| --- | --- |
| `SELECT` | Đọc hàng/cột theo phạm vi quyền và chính sách khác. |
| `INSERT` | Thêm hàng. |
| `UPDATE` | Sửa hàng/cột. |
| `DELETE` | Xóa hàng. |
| `TRUNCATE` | Làm rỗng bảng. |
| `REFERENCES` | Tạo khóa ngoại tham chiếu bảng/cột. |
| `TRIGGER` | Tạo trigger trên bảng, nếu các điều kiện quyền khác được đáp ứng. |

Cấp quyền đọc:

```sql
GRANT SELECT
ON TABLE app.enrollments
TO app_reader;
```

Cấp quyền ghi:

```sql
GRANT INSERT, UPDATE, DELETE
ON TABLE app.enrollments
TO app_writer;
```

Cấp quyền riêng cho nhiều bảng trong schema:

```sql
GRANT SELECT
ON ALL TABLES IN SCHEMA app
TO app_reader;
```

```sql
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO app_writer;
```

Trong PostgreSQL, `ALL TABLES IN SCHEMA` bao gồm các bảng và view thuộc phạm vi cú pháp hỗ trợ; hãy kiểm tra loại đối tượng cụ thể và quyền cần thiết. Quyền bảng không cấp quyền sở hữu.

### SELECT không giống TRUNCATE

Một role có `DELETE` có thể xóa các hàng theo điều kiện; `TRUNCATE` là quyền riêng. Không nên cấp `TRUNCATE` cho ứng dụng nghiệp vụ nếu nó không cần làm rỗng toàn bộ bảng.

## 8. Quyền theo cột: giới hạn dữ liệu được đọc hoặc sửa

PostgreSQL hỗ trợ một số quyền ở mức cột, hữu ích khi role chỉ cần xem hoặc sửa một phần dữ liệu.

Ví dụ chỉ đọc mã khóa học và trạng thái:

```sql
GRANT SELECT (enrollment_id, course_code, status)
ON TABLE app.enrollments
TO app_reader;
```

Ví dụ role chỉ được cập nhật trạng thái:

```sql
GRANT UPDATE (status)
ON TABLE app.enrollments
TO app_status_editor;
```

Có thể giới hạn cột được chèn:

```sql
GRANT INSERT (student_id, course_code, status)
ON TABLE app.enrollments
TO app_enroller;
```

### Quyền bảng rộng có thể làm mất ý nghĩa giới hạn cột

Nếu role đã có `SELECT` ở cấp bảng, nó có thể đọc tất cả cột được quyền bảng cho phép; cấp thêm quyền chỉ đọc ba cột không thu hẹp quyền rộng đã có.

Tương tự, quyền `UPDATE` cấp ở cấp bảng cho phép cập nhật mọi cột phù hợp; quyền `UPDATE` theo cột không phải một lệnh từ chối các cột còn lại.

Muốn giới hạn theo cột, hãy kiểm tra toàn bộ đường cấp quyền: trực tiếp, qua role membership, `PUBLIC` và các quyền sở hữu.

### Khi nào dùng view?

Nếu API chỉ nên thấy một tập cột hoặc dữ liệu đã biến đổi, view có thể tạo giao diện dữ liệu rõ ràng:

```sql
CREATE VIEW app.public_enrollment_summary AS
SELECT enrollment_id, course_code, status
FROM app.enrollments;
```

Sau đó chỉ cấp quyền `SELECT` trên view cho role đọc, và không cấp quyền đọc bảng gốc nếu không cần. Cần thiết kế view, quyền owner/invoker và RLS đúng theo phiên bản PostgreSQL để tránh vô tình mở rộng quyền.

## 9. Quyền trên sequence

Sequence thường dùng để cấp giá trị tự tăng. PostgreSQL có ba quyền chính:

- `USAGE`: cho phép gọi `nextval` và một số thao tác liên quan.
- `SELECT`: cho phép đọc trạng thái sequence qua `currval`/`last_value` theo quy tắc.
- `UPDATE`: cho phép đặt giá trị hoặc gọi các thao tác cập nhật trạng thái như `setval`.

Ví dụ cấp quyền dùng sequence trong schema:

```sql
GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO app_writer;
```

Nếu ứng dụng gọi `nextval` trực tiếp hoặc dùng cột `serial`, quyền trên sequence có thể cần được cấp riêng; quyền `INSERT` trên bảng không tự động đồng nghĩa với quyền gọi mọi sequence.

Với cột `IDENTITY`, cơ chế cấp giá trị và kiểm tra quyền có khác biệt so với `serial`; hãy xác minh hành vi trên phiên bản PostgreSQL mục tiêu thay vì cấp quyền sequence rộng một cách máy móc.

**Không cấp `UPDATE` trên sequence nếu ứng dụng chỉ cần tạo mã mới.** Quyền đặt lại giá trị có thể làm sai lệch bộ sinh ID nếu bị sử dụng không đúng.

## 10. Quyền gọi function và procedure

Một role có thể cần gọi hàm tính toán, tra cứu hoặc thủ tục nghiệp vụ.

Ví dụ:

```sql
GRANT EXECUTE
ON FUNCTION app.calculate_fee(integer)
TO app_runtime;
```

Cấp quyền cho các function hiện có trong schema:

```sql
GRANT EXECUTE
ON ALL FUNCTIONS IN SCHEMA app
TO app_runtime;
```

PostgreSQL cũng có cú pháp cấp quyền cho routines, bao gồm procedure ở các phiên bản hỗ trợ. Khi routine có tham số trùng tên hoặc overload, chỉ rõ chữ ký kiểu dữ liệu để tránh cấp nhầm.

### Quyền EXECUTE không có nghĩa hàm chạy với mọi quyền của người gọi

Hàm PostgreSQL mặc định thường chạy theo quyền người gọi (`SECURITY INVOKER`). Hàm khai báo `SECURITY DEFINER` chạy với quyền của chủ sở hữu hàm, tạo ra ranh giới bảo mật đặc biệt cần review kỹ.

Một hàm `SECURITY DEFINER` có thể cung cấp thao tác được kiểm soát mà người gọi không được quyền truy cập trực tiếp bảng. Nhưng nếu hàm không kiểm tra đầu vào, dùng `search_path` không an toàn hoặc cấp `EXECUTE` quá rộng, nó có thể trở thành đường nâng quyền.

### Quyền EXECUTE mặc định cho PUBLIC

Trong PostgreSQL, function mới thường có quyền `EXECUTE` mặc định cho `PUBLIC`. Nếu cần kiểm soát chặt, cần xem xét thu hồi quyền này cho các function hiện có và cấu hình default privileges cho function được tạo trong tương lai.

Ví dụ:

```sql
REVOKE EXECUTE
ON ALL FUNCTIONS IN SCHEMA app
FROM PUBLIC;
```

Thu hồi quyền mặc định cho function mới do role owner tạo:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
```

Đây là thay đổi chính sách cần kiểm tra tác động tới ứng dụng và routine dùng chung trước khi triển khai.

## 11. Quyền sở hữu đối tượng khác với quyền thao tác

Một role có `SELECT`, `INSERT` hoặc `UPDATE` không trở thành chủ sở hữu bảng.

**Owner** có quyền kiểm soát đối tượng, bao gồm nhiều khả năng quản trị như thay đổi cấu trúc, đổi owner hoặc xóa đối tượng, ngoài các quyền thao tác dữ liệu thông thường. Superuser có quyền vượt qua nhiều kiểm tra quyền.

Ví dụ:

```sql
CREATE SCHEMA app AUTHORIZATION app_owner;
```

Có thể tạo bảng khi chuyển sang role sở hữu:

```sql
SET ROLE app_owner;

CREATE TABLE app.enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL,
    course_code VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL
);

RESET ROLE;
```

Các đối tượng được tạo khi role hiệu lực là `app_owner` sẽ thuộc quyền sở hữu của role đó (trừ các chi tiết riêng của đối tượng). Đây là cách giữ quyền sở hữu ổn định ngay cả khi migration được khởi chạy qua một tài khoản triển khai có membership.

Không nên để role runtime của ứng dụng sở hữu bảng chỉ vì nó cần `INSERT` hoặc `UPDATE`. Nếu runtime sở hữu bảng, việc giới hạn quyền DDL sẽ khó đạt được như mong muốn.

## 12. Tách role sở hữu, role migration và role runtime

Một mô hình thường dùng:

| Role | LOGIN? | Trách nhiệm |
| --- | --- | --- |
| `app_owner` | Không | Sở hữu schema và đối tượng ứng dụng. |
| `app_reader` | Không | Nhóm quyền đọc. |
| `app_writer` | Không | Nhóm quyền ghi được cho phép. |
| `app_runtime` | Có | Tài khoản kết nối ứng dụng, nhận membership reader/writer. |
| `migration_runner` | Có hoặc dùng qua cơ chế triển khai | Chạy migration với quyền cần thiết để chuyển sang owner. |
| `db_admin` | Có, được kiểm soát | Quản trị database, role, backup và vận hành. |

Các tài khoản triển khai có thể được cấp membership phù hợp để `SET ROLE app_owner` khi chạy migration. Không cần lưu mật khẩu của role owner `NOLOGIN`.

Tài khoản runtime nên dùng thông tin xác thực riêng, lưu trong secret manager hoặc cơ chế quản lý bí mật phù hợp. Không ghi mật khẩu thật vào migration, source code hoặc tài liệu SQL.

## 13. Ví dụ cấp quyền theo nguyên tắc tối thiểu

Giả sử schema `app` đã được tạo và bảng `app.enrollments` đã tồn tại. Các lệnh sau minh họa cấu hình role đọc và ghi:

```sql
-- Role nhóm, không dùng để đăng nhập trực tiếp.
CREATE ROLE app_reader NOLOGIN;
CREATE ROLE app_writer NOLOGIN;
CREATE ROLE app_owner NOLOGIN;

-- Role kết nối của ứng dụng.
CREATE ROLE app_runtime LOGIN;

-- Gắn nhóm quyền cho runtime.
GRANT app_reader TO app_runtime;
GRANT app_writer TO app_runtime;

-- Quyền kết nối database.
GRANT CONNECT ON DATABASE training_db TO app_runtime;

-- Quyền tra cứu schema.
GRANT USAGE ON SCHEMA app TO app_reader, app_writer;

-- Role đọc chỉ đọc bảng.
GRANT SELECT
ON ALL TABLES IN SCHEMA app
TO app_reader;

-- Role ghi được đọc và thay đổi dữ liệu.
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO app_writer;

-- Quyền sequence cho những luồng dùng sequence trực tiếp/serial.
GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO app_writer;
```

Ví dụ này cấp quyền ghi trên mọi bảng trong schema `app`, có thể rộng hơn nhu cầu của một ứng dụng thực tế. Với hệ thống có bảng audit, bảng thanh toán hoặc bảng nội bộ, nên cấp trên từng bảng cần thiết thay vì dùng `ALL TABLES`.

### Kiểm tra vai trò runtime

```sql
SELECT
    has_database_privilege('app_runtime', 'training_db', 'CONNECT')
        AS can_connect,
    has_schema_privilege('app_runtime', 'app', 'USAGE')
        AS can_use_schema,
    has_table_privilege('app_runtime', 'app.enrollments', 'SELECT')
        AS can_read_enrollments,
    has_table_privilege('app_runtime', 'app.enrollments', 'DELETE')
        AS can_delete_enrollments;
```

Kết quả kiểm tra quyền hiệu lực hữu ích hơn việc chỉ đọc các câu `GRANT` đã chạy, vì quyền có thể đến từ membership hoặc `PUBLIC`.

## 14. Quyền mặc định cho đối tượng được tạo trong tương lai

Một lệnh:

```sql
GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_reader;
```

chỉ áp dụng cho **các đối tượng đã tồn tại tại thời điểm chạy lệnh**. Bảng được tạo sau đó không tự động nhận quyền này.

PostgreSQL có `ALTER DEFAULT PRIVILEGES` để cấu hình quyền cho đối tượng mới được một role cụ thể tạo ra.

Ví dụ:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT ON TABLES TO app_reader;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLES TO app_writer;

ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
IN SCHEMA app
GRANT USAGE, SELECT ON SEQUENCES TO app_writer;
```

Từ thời điểm đó, bảng và sequence mới do `app_owner` tạo trong schema `app` sẽ nhận quyền tương ứng.

### Default privileges có ba giới hạn quan trọng

1. **Không hồi tố:** không tự cấp quyền cho các bảng đã tồn tại. Dùng `GRANT ON ALL TABLES` hoặc `ALL SEQUENCES` để xử lý đối tượng hiện có.
2. **Gắn với role tạo đối tượng:** nếu migration tạo bảng dưới role khác, default privileges của `app_owner` không tự áp dụng.
3. **Không phải quyền của schema:** vẫn cần cấp `USAGE` trên schema cho role sử dụng đối tượng.

### Default privileges của function và PUBLIC

PostgreSQL có mặc định cấp `EXECUTE` trên function mới cho `PUBLIC`. Nếu muốn chính sách chặt, cần cấu hình default privileges của đúng role tạo function:

```sql
ALTER DEFAULT PRIVILEGES
FOR ROLE app_owner
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
```

Trong PostgreSQL, default privileges toàn cục và theo schema có cách kết hợp riêng; một lệnh `REVOKE` theo schema không thể loại bỏ quyền đã được cấp bởi default privileges toàn cục. Vì vậy, khi thu hồi quyền mặc định `PUBLIC`, hãy hiểu phạm vi cấu hình và kiểm tra bằng một function thử nghiệm được tạo dưới đúng role.

## 15. PUBLIC: quyền được chia sẻ cho mọi role

`PUBLIC` là nhóm đặc biệt đại diện cho mọi role trong database. Nếu quyền được cấp cho `PUBLIC`, mọi role có thể nhận quyền đó, trừ khi một cơ chế khác hạn chế.

Ví dụ:

```sql
GRANT CONNECT ON DATABASE training_db TO PUBLIC;
```

Lệnh trên cho phép mọi role nhận quyền `CONNECT` qua `PUBLIC`.

Muốn thu hồi:

```sql
REVOKE CONNECT ON DATABASE training_db FROM PUBLIC;
```

Sau đó cấp lại cho role cần thiết:

```sql
GRANT CONNECT ON DATABASE training_db TO app_runtime;
```

Không nên chạy thu hồi hàng loạt trên production mà chưa xác định công cụ quản trị, tác vụ nền và người dùng hợp lệ có đang dựa vào quyền `PUBLIC` hay không.

### Vì sao phải kiểm tra PUBLIC?

Một role có thể không được cấp `SELECT` trực tiếp, nhưng vẫn đọc được bảng vì quyền đã được cấp cho `PUBLIC`. Chỉ xem các quyền gắn trực tiếp với role không đủ để kết luận quyền hiệu lực.

## 16. GRANT OPTION và khả năng cấp lại quyền

Thông thường, role nhận quyền có thể sử dụng quyền đó nhưng không tự động được quyền cấp lại cho người khác.

Nếu cần cho phép cấp lại, có thể dùng `WITH GRANT OPTION`:

```sql
GRANT SELECT
ON TABLE app.enrollments
TO app_data_steward
WITH GRANT OPTION;
```

`app_data_steward` có thể cấp quyền `SELECT` đó cho role khác trong phạm vi được phép.

Quyền cấp lại tạo thêm một nhánh quản trị quyền. Khi thu hồi, cần xem các quyền được cấp tiếp từ grant option đó. PostgreSQL hỗ trợ `RESTRICT` và `CASCADE` trong `REVOKE`:

- `RESTRICT`: từ chối thu hồi nếu còn quyền phụ thuộc được cấp tiếp.
- `CASCADE`: thu hồi cả các quyền phụ thuộc được cấp qua grant option.

Ví dụ:

```sql
REVOKE SELECT
ON TABLE app.enrollments
FROM app_data_steward
RESTRICT;
```

Không cấp `WITH GRANT OPTION` cho role ứng dụng thông thường nếu không có yêu cầu quản trị rõ ràng.

## 17. REVOKE: thu hồi quyền và kiểm tra quyền kế thừa

`REVOKE` thu hồi một quyền đã được cấp:

```sql
REVOKE DELETE
ON TABLE app.enrollments
FROM app_writer;
```

Tuy nhiên, nếu `app_writer` vẫn là thành viên của một role khác có `DELETE`, hoặc `PUBLIC` được cấp quyền, role có thể vẫn thực hiện thao tác.

Quy trình thu hồi:

1. Xác định quyền đang có hiệu lực và nguồn cấp.
2. Thu hồi từ role trực tiếp nếu đó là nguồn.
3. Kiểm tra membership và quyền của `PUBLIC`.
4. Kiểm tra quyền sở hữu hoặc quyền quản trị có thể bỏ qua giới hạn.
5. Kiểm thử lại bằng đúng role đăng nhập/runtime.
6. Xác nhận ứng dụng và tác vụ hợp lệ vẫn hoạt động.

**REVOKE không phải lệnh từ chối tuyệt đối.** PostgreSQL chủ yếu dùng mô hình cấp quyền; không có một quyền `DENY` tổng quát để phủ định mọi đường cấp quyền như một số hệ quản trị khác.

## 18. Quyền trên schema và search_path

Trong PostgreSQL, `search_path` quy định schema nào được tìm khi truy vấn dùng tên đối tượng không ghi rõ schema.

Ví dụ:

```sql
SET search_path TO app, public;

SELECT *
FROM enrollments;
```

DBMS tìm đối tượng `enrollments` theo thứ tự schema trong `search_path`.

Điều này có thể gây nhầm lẫn nếu nhiều schema chứa đối tượng cùng tên. Với câu lệnh nhạy cảm hoặc migration, nên ghi rõ:

```sql
SELECT *
FROM app.enrollments;
```

### Rủi ro schema không đáng tin cậy

Nếu role không đáng tin cậy có `CREATE` trong schema xuất hiện trước schema tin cậy trong `search_path`, nó có thể tạo function hoặc đối tượng trùng tên để ảnh hưởng cách phân giải tên.

Các nguyên tắc:

- Không cấp `CREATE` trên schema dùng chung cho role runtime nếu không cần.
- Ưu tiên schema-qualified names trong SQL nhạy cảm.
- Cấu hình `search_path` có kiểm soát.
- Đặc biệt review function `SECURITY DEFINER`.
- Không đưa schema do người dùng không đáng tin cậy ghi được vào đường tìm kiếm của mã có quyền cao.

## 19. Quyền bảng không đồng nghĩa quyền trên từng hàng: giới thiệu RLS

Quyền `SELECT` trên bảng thường cho phép đọc các hàng mà truy vấn và các cơ chế khác không loại trừ. Nếu mỗi học viên chỉ được xem đăng ký của mình, quyền bảng đơn thuần chưa đủ.

PostgreSQL có **Row-Level Security (RLS)** để kiểm soát hàng nào được phép đọc hoặc thay đổi.

Ví dụ bật RLS:

```sql
ALTER TABLE app.enrollments
ENABLE ROW LEVEL SECURITY;
```

Một policy minh họa theo role:

```sql
CREATE POLICY enrollment_reader_policy
ON app.enrollments
FOR SELECT
TO app_reader
USING (true);
```

Policy trên cho phép role `app_reader` đọc các hàng mà policy áp dụng; nó không giới hạn từng học viên vì điều kiện là `true`. Policy thực tế cần điều kiện phù hợp với mô hình danh tính và tenant.

Một policy có thể dùng `USING` để xác định hàng hiện có được đọc/cập nhật/xóa, và `WITH CHECK` để xác định hàng mới hoặc hàng sau cập nhật có được chấp nhận hay không.

### Các điểm cần nhớ về RLS

- RLS bổ sung lớp lọc hàng; role vẫn cần quyền SQL thông thường trên bảng.
- Khi bật RLS mà không có policy áp dụng, hành vi mặc định là từ chối hàng đối với các role bị RLS kiểm soát.
- Chủ sở hữu bảng thường bỏ qua RLS, trừ khi bật `FORCE ROW LEVEL SECURITY`.
- Superuser và role có thuộc tính `BYPASSRLS` bỏ qua RLS.
- Nếu ứng dụng dùng chung một database login cho nhiều người, `current_user` thường là cùng một role; không thể dùng nó như danh tính riêng của từng học viên.

Không lấy một biến session do client tùy ý đặt làm bằng chứng danh tính nếu client có thể chạy SQL tùy ý. RLS chỉ an toàn khi danh tính hoặc tenant context được thiết lập và bảo vệ bởi một đường tin cậy.

## 20. Quyền tạo bảng, trigger, khóa ngoại và thao tác DDL

Một số quyền ít được chú ý nhưng quan trọng:

- `CREATE` trên schema cho phép tạo bảng, view, sequence và đối tượng hỗ trợ trong schema.
- `REFERENCES` cho phép tạo khóa ngoại tham chiếu bảng/cột.
- `TRIGGER` cho phép tạo trigger trên bảng, khi các điều kiện khác được đáp ứng.
- `TRUNCATE` cho phép làm rỗng bảng.
- Quyền sở hữu thường cần thiết cho các thao tác như `ALTER TABLE`, `DROP TABLE` và thay đổi cấu trúc quan trọng.

Ví dụ:

```sql
GRANT REFERENCES
ON TABLE app.students
TO app_schema_migrator;

GRANT TRIGGER
ON TABLE app.enrollments
TO app_trigger_manager;
```

Không cấp các quyền này cho role runtime chỉ vì nó cần thêm hoặc sửa hàng.

### DDL và DML

| Nhóm | Ví dụ | Quyền tiêu biểu |
| --- | --- | --- |
| DML | `SELECT`, `INSERT`, `UPDATE`, `DELETE` | Quyền thao tác dữ liệu trên bảng/view. |
| DDL | `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE` | Quyền tạo trong schema và quyền sở hữu/quản trị đối tượng. |
| Quản trị dữ liệu | `TRUNCATE`, quản lý sequence | Quyền riêng tương ứng. |
| Routine | `CALL`, `SELECT function()` | `EXECUTE` trên routine. |

Có quyền `UPDATE` không đồng nghĩa có quyền `ALTER TABLE`; có quyền `DELETE` không đồng nghĩa có quyền `DROP TABLE`.

## 21. Kiểm tra quyền hiệu lực trong PostgreSQL

PostgreSQL có các hàm kiểm tra quyền, hữu ích trong migration và điều tra lỗi.

Ví dụ:

```sql
SELECT
    has_database_privilege(
        'app_runtime', 'training_db', 'CONNECT'
    ) AS can_connect,
    has_schema_privilege(
        'app_runtime', 'app', 'USAGE'
    ) AS can_use_schema,
    has_table_privilege(
        'app_runtime', 'app.enrollments', 'SELECT'
    ) AS can_select_table,
    has_table_privilege(
        'app_runtime', 'app.enrollments', 'DELETE'
    ) AS can_delete_table;
```

Kiểm tra quyền cột:

```sql
SELECT
    has_column_privilege(
        'app_runtime', 'app.enrollments', 'status', 'UPDATE'
    ) AS can_update_status,
    has_column_privilege(
        'app_runtime', 'app.enrollments', 'student_id', 'UPDATE'
    ) AS can_update_student_id;
```

Kiểm tra sequence:

```sql
SELECT has_sequence_privilege(
    'app_runtime',
    'app.enrollments_enrollment_id_seq',
    'USAGE'
);
```

Tên sequence thực tế phụ thuộc cách tạo schema/table và quy tắc đặt tên. Có thể tra cứu bằng catalog thay vì đoán tên.

### Công cụ psql

Trong `psql`, một số lệnh tiện ích:

- `\du`: liệt kê role và thuộc tính.
- `\dn+`: xem schema và quyền.
- `\dp`: xem quyền trên bảng/view/sequence.
- `\ddp`: xem default privileges.
- `\z`: bí danh hiển thị quyền đối tượng tương tự `\dp`.

Khi cần điều tra sâu, xem `pg_roles`, `pg_auth_members`, `information_schema` và các hàm `has_*_privilege`. Một danh sách `GRANT` đơn lẻ không phản ánh toàn bộ quyền hiệu lực do membership, `PUBLIC` và owner.

## 22. Kiểm thử bằng role thực tế

Sau khi cấp quyền, hãy kiểm thử bằng role ứng dụng hoặc chuyển role trong phiên thử nghiệm:

```sql
SET ROLE app_runtime;

SELECT enrollment_id, course_code, status
FROM app.enrollments;

RESET ROLE;
```

Thử một thao tác không được phép trong môi trường kiểm thử:

```sql
SET ROLE app_runtime;

DROP TABLE app.enrollments;

RESET ROLE;
```

Nếu role không sở hữu bảng và không có quyền quản trị cần thiết, thao tác DDL phải bị từ chối. Không dùng bảng production để thử các câu lệnh phá hủy; hãy dùng database kiểm thử.

Kiểm tra cả thao tác được phép và không được phép:

| Thao tác | Kết quả mong muốn với role đọc |
| --- | --- |
| `CONNECT` database | Được phép nếu được cấp. |
| `SELECT` bảng đã cấp quyền | Thành công. |
| `INSERT` bảng | Bị từ chối nếu không có quyền. |
| `UPDATE` bảng | Bị từ chối nếu không có quyền. |
| `DELETE` bảng | Bị từ chối nếu không có quyền. |
| `CREATE TABLE` trong schema | Bị từ chối nếu không có `CREATE`. |
| `DROP TABLE` | Bị từ chối nếu không phải owner/đủ quyền. |

Kiểm thử dưới đúng role giúp phát hiện quyền đến từ membership hoặc `PUBLIC` mà script cấp quyền không thể hiện rõ.

## 23. Quản lý quyền qua migration

Quyền là một phần của cấu hình schema và cần được quản lý trong version control.

Một migration cấp quyền nên:

1. Tạo role nhóm nếu chưa có theo quy trình quản trị.
2. Cấp quyền database và schema.
3. Cấp quyền trên bảng, view, sequence và routine hiện có.
4. Cấu hình default privileges cho role tạo đối tượng.
5. Thu hồi quyền rộng không cần thiết sau khi xác minh phụ thuộc.
6. Kiểm thử bằng role runtime.
7. Ghi lại lý do của từng quyền nhạy cảm.

Không nên để mỗi lần deploy ứng dụng lại chạy một loạt `GRANT ALL` không kiểm soát. Migration cần có thể review, chạy lặp an toàn theo thiết kế và có phương án rollback.

### Quyền mặc định phụ thuộc người tạo đối tượng

Nếu migration kết nối bằng `migration_runner` nhưng tạo bảng khi role hiệu lực vẫn là `migration_runner`, default privileges của `app_owner` không áp dụng.

Có thể chạy:

```sql
SET ROLE app_owner;

CREATE TABLE app.audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type TEXT NOT NULL
);

RESET ROLE;
```

Bảng được tạo dưới owner dự kiến, và default privileges của `app_owner` được áp dụng. Đây là lý do nên chuẩn hóa role hiệu lực khi chạy migration.

## 24. Các lỗi phân quyền thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng superuser cho ứng dụng | Một lỗi có thể ảnh hưởng toàn database/server. | Dùng role runtime giới hạn. |
| Cấp `CONNECT` rồi nghĩ đã đủ | Truy vấn vẫn bị từ chối do thiếu quyền schema/table. | Kiểm tra từng lớp quyền. |
| Có `USAGE` schema nhưng không có `SELECT` | Không đọc được bảng. | Cấp quyền đối tượng cần thiết. |
| Cấp `SELECT` bảng nhưng quên schema `USAGE` | Không truy cập được tên đối tượng qua schema. | Cấp cả hai đúng phạm vi. |
| Cấp `ALL PRIVILEGES` cho mọi role | Quyền rộng hơn nhu cầu. | Cấp từng quyền cụ thể. |
| Chỉ `GRANT ON ALL TABLES` một lần | Bảng mới không nhận quyền tự động. | Cấu hình default privileges. |
| Default privileges đặt cho sai owner | Bảng tạo bởi role khác không nhận quyền. | Chuẩn hóa `SET ROLE` khi migration. |
| Quên quyền sequence | `nextval` hoặc thao tác sequence bị từ chối. | Cấp quyền sequence phù hợp khi cần. |
| Dùng `REVOKE` nhưng quên membership | Role vẫn có quyền qua role khác. | Kiểm tra quyền hiệu lực và role membership. |
| Bỏ qua `PUBLIC` | Mọi role có thể nhận quyền ngoài dự kiến. | Audit quyền của `PUBLIC`. |
| Cho runtime `CREATE` trên schema | Có thể tạo đối tượng gây shadowing trong `search_path`. | Chỉ cấp cho role tin cậy. |
| Cho runtime sở hữu bảng | Runtime có khả năng DDL/quản trị quá rộng. | Tách owner và runtime. |
| Nghĩ `UPDATE` đồng nghĩa `ALTER TABLE` | DML không cấp DDL. | Cấp quyền sở hữu/migration riêng. |
| Nghĩ quyền bảng giới hạn hàng | Người dùng có thể đọc nhiều hàng hơn dự kiến. | Thiết kế RLS hoặc view phù hợp. |
| Dùng `SECURITY DEFINER` thiếu kiểm tra | Có thể tạo đường nâng quyền. | Review owner, `search_path`, quyền EXECUTE và đầu vào. |
| Chỉ kiểm tra file migration | Bỏ sót quyền kế thừa và quyền mặc định. | Kiểm thử bằng role thật và hàm `has_*_privilege`. |

## 25. Quy trình thiết kế ma trận quyền

Trước khi cấp quyền, lập ma trận theo tác nhân và thao tác.

Ví dụ:

| Tác nhân | Database | Schema | Bảng enrollments | Sequence | DDL |
| --- | --- | --- | --- | --- | --- |
| API đọc | CONNECT | USAGE | SELECT | Không nếu không dùng trực tiếp | Không |
| API ghi | CONNECT | USAGE | SELECT, INSERT, UPDATE theo nhu cầu | USAGE nếu gọi sequence cần thiết | Không |
| Migration | CONNECT | USAGE, CREATE | Quyền owner/migration cần thiết | Quản lý đối tượng | Có trong phạm vi schema |
| Báo cáo | CONNECT | USAGE | SELECT trên view/bảng được duyệt | Không | Không |
| Quản trị DB | Theo chính sách quản trị | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ |

Sau đó:

1. Xác định role đăng nhập cho từng dịch vụ/người dùng.
2. Tạo role nhóm theo nhiệm vụ.
3. Gán membership có chủ đích.
4. Cấp quyền database, schema và đối tượng.
5. Cấp quyền cột hoặc dùng view khi cần giới hạn dữ liệu.
6. Cấu hình default privileges cho owner.
7. Xem xét RLS nếu cần giới hạn theo hàng.
8. Kiểm tra `PUBLIC`, owner, superuser và role có quyền bỏ qua RLS.
9. Kiểm thử cả đường cho phép và đường phải từ chối.
10. Theo dõi và rà soát quyền định kỳ.

### Checklist trước khi đưa quyền lên production

- [ ] Ứng dụng dùng role runtime riêng, không dùng superuser.
- [ ] Role owner không cần đăng nhập thường xuyên.
- [ ] Đã phân biệt authentication và authorization.
- [ ] Đã cấp `CONNECT` đúng database.
- [ ] Đã cấp `USAGE` trên schema cần thiết.
- [ ] Đã cấp đúng quyền table/view/column.
- [ ] Đã kiểm tra sequence và routine.
- [ ] Đã giới hạn `CREATE`, `TRUNCATE`, `REFERENCES`, `TRIGGER` và DDL.
- [ ] Đã cấu hình default privileges cho đúng role tạo đối tượng.
- [ ] Đã kiểm tra quyền đến từ `PUBLIC` và membership.
- [ ] Đã xem xét RLS nếu cần giới hạn hàng.
- [ ] Đã review `SECURITY DEFINER` và `search_path`.
- [ ] Đã kiểm thử bằng role runtime thật.
- [ ] Đã lưu migration và lý do cấp quyền trong version control.

## 26. Khác biệt giữa các hệ quản trị

Mô hình role và quyền có cùng mục tiêu nhưng không hoàn toàn giống nhau:

| DBMS | Đặc điểm cần chú ý |
| --- | --- |
| **PostgreSQL** | Role có hoặc không có `LOGIN`; quyền database/schema/table/column/sequence/function; membership; default privileges; RLS. |
| **MySQL** | Có user account và role; quyền global, database, table, column, routine; role cần được gán và kích hoạt theo cấu hình/session. |
| **SQL Server** | Có login ở cấp server, database user và database role; hỗ trợ `GRANT`, `DENY`, `REVOKE`; ownership và schema permissions có mô hình riêng. |
| **Oracle Database** | Có user, system privileges, object privileges và role; quyền hệ thống như tạo session khác với quyền trên từng object. |
| **SQLite** | Không có mô hình role và GRANT/REVOKE tích hợp như DBMS server; kiểm soát truy cập thường dựa vào quyền file, tiến trình và tầng ứng dụng. |

Một câu `GRANT` của PostgreSQL không nhất thiết chạy nguyên vẹn ở MySQL, SQL Server hay Oracle. Khi triển khai, hãy kiểm tra tài liệu chính thức và phiên bản DBMS đích.

## 27. Bài tập tự kiểm tra

### Bài 1 — Authentication và authorization

Một tài khoản kết nối database thành công nhưng không đọc được bảng `app.enrollments`. Vấn đề có nhất thiết nằm ở xác thực không?

**Gợi ý:** Không. Xác thực đã thành công; cần kiểm tra `CONNECT`, `USAGE` trên schema và quyền `SELECT` trên bảng.

### Bài 2 — Role nhóm

Vì sao nên tạo `app_reader NOLOGIN` rồi cấp role này cho `app_runtime` thay vì cấp từng quyền trực tiếp cho mọi tài khoản ứng dụng?

**Gợi ý:** Role nhóm tập trung quyền theo nhiệm vụ, giúp cấp/thu hồi và kiểm toán nhất quán cho nhiều role đăng nhập.

### Bài 3 — Quyền schema

Một role có `SELECT` trên bảng nhưng không có `USAGE` trên schema chứa bảng. Truy cập qua tên `app.enrollments` có thành công không?

**Gợi ý:** Không. Cần `USAGE` trên schema và quyền đọc đối tượng.

### Bài 4 — Quyền cột

Role có `UPDATE(status)` nhưng không có quyền cập nhật `student_id`. Nó có thể đổi trạng thái đăng ký không?

**Gợi ý:** Có, nếu có các quyền cần thiết khác; quyền cột cho phép cập nhật cột được nêu, không tự cấp quyền trên cột còn lại.

### Bài 5 — Quyền bảng rộng

Một role có `SELECT` trên toàn bảng và sau đó chỉ được cấp `SELECT` trên ba cột. Ba cột đó có trở thành giới hạn tối đa không?

**Gợi ý:** Không. Quyền bảng rộng vẫn cho phép đọc toàn bộ cột theo quyền đó. Cần thu hồi quyền rộng hoặc dùng view/role khác.

### Bài 6 — Sequence

Ứng dụng gọi `nextval` trực tiếp nhưng bị từ chối dù có `INSERT` trên bảng. Nên kiểm tra gì?

**Gợi ý:** Kiểm tra quyền `USAGE` trên sequence tương ứng và quyền schema chứa sequence. Cách xử lý identity và serial có thể khác.

### Bài 7 — Default privileges

Bạn chạy `GRANT SELECT ON ALL TABLES IN SCHEMA app TO app_reader`, sau đó tạo bảng mới. Vì sao role đọc không tự có quyền trên bảng mới?

**Gợi ý:** Lệnh `ON ALL TABLES` chỉ áp dụng đối tượng hiện có tại thời điểm chạy. Cấu hình `ALTER DEFAULT PRIVILEGES` cho đúng role tạo bảng.

### Bài 8 — Owner và runtime

Một ứng dụng chỉ cần cập nhật trạng thái đăng ký. Có nên cho `app_runtime` sở hữu bảng không?

**Gợi ý:** Không cần. Cấp `UPDATE` trên cột/bảng cần thiết; để role owner hoặc migration quản lý DDL.

### Bài 9 — PUBLIC

Một role không có `SELECT` trực tiếp nhưng vẫn đọc được bảng. Một nguyên nhân có thể là gì?

**Gợi ý:** Quyền được cấp qua `PUBLIC` hoặc role membership. Kiểm tra quyền hiệu lực thay vì chỉ xem GRANT trực tiếp.

### Bài 10 — REVOKE

Bạn thu hồi `DELETE` từ `app_writer` nhưng ứng dụng vẫn xóa được hàng. Cần kiểm tra gì?

**Gợi ý:** Kiểm tra membership trong role khác, quyền của `PUBLIC`, quyền cấp trực tiếp khác và quyền sở hữu.

### Bài 11 — RLS

Role có `SELECT` trên bảng và RLS được bật, nhưng chỉ nhìn thấy một số hàng. Vì sao?

**Gợi ý:** Quyền bảng cho phép truy vấn; RLS policy tiếp tục lọc hàng. Cần xem role, policy, owner và quyền `BYPASSRLS`.

### Bài 12 — Quyền DDL

Role có `INSERT`, `UPDATE`, `DELETE` nhưng không tạo được bảng mới. Điều này có phải lỗi không?

**Gợi ý:** Không. DML trên bảng hiện có khác quyền `CREATE` trên schema và quyền cần thiết ở database.

### Bài 13 — SECURITY DEFINER

Một function `SECURITY DEFINER` được cấp `EXECUTE` cho mọi người dùng. Cần review điều gì?

**Gợi ý:** Chủ sở hữu hàm, quyền của hàm, kiểm tra đầu vào, `search_path`, đối tượng được tham chiếu và liệu người gọi có thể lợi dụng hàm để thao tác ngoài phạm vi dự kiến.

### Bài 14 — Kiểm thử quyền

Sau migration, cách nào đáng tin cậy hơn: đọc các câu `GRANT` hay đăng nhập/chuyển sang role runtime và thử các thao tác?

**Gợi ý:** Kết hợp cả hai, nhưng kiểm thử bằng role runtime cùng các hàm `has_*_privilege` giúp xác minh quyền hiệu lực qua membership và `PUBLIC`.

---

**Ghi nhớ:** Quyền trên database, schema, bảng, cột, sequence và routine là các lớp riêng. Một role cần đúng quyền ở từng lớp để thực hiện công việc; quyền `CONNECT` không tự cấp quyền đọc bảng, `USAGE` trên schema không tự cấp `SELECT`, và quyền DML không đồng nghĩa quyền sở hữu hay DDL. Hãy tách role runtime khỏi owner/migration, cấp quyền theo nhiệm vụ, cấu hình default privileges cho đúng role tạo đối tượng, kiểm tra `PUBLIC` và membership, rồi xác minh bằng tài khoản thực tế. Nguyên tắc đặc quyền tối thiểu giúp giảm phạm vi ảnh hưởng khi một tài khoản hoặc ứng dụng bị lỗi hay bị xâm nhập.
