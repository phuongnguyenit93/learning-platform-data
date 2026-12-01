# Read-only account: Dùng tài khoản database chỉ đọc để giới hạn tác động của injection

## 1. Vì sao tài khoản database chỉ đọc là một lớp phòng vệ quan trọng?

Một ứng dụng web thường truy cập cơ sở dữ liệu qua **database account** hoặc **database role**. Tài khoản ấy có thể được cấp những quyền khác nhau: đọc bảng, ghi bản ghi, xóa dữ liệu, thay đổi schema, chạy stored procedure, tạo đối tượng hoặc quản lý người dùng.

Giả sử hệ thống có một API báo cáo chỉ thực hiện:

```sql
SELECT id, status, created_at
FROM reporting.order_overview
WHERE id = ?;
```

Về nhu cầu nghiệp vụ, API **không cần** `INSERT`, `UPDATE`, `DELETE`, `DROP TABLE` hay quyền cấp phép cho tài khoản khác. Nếu nó kết nối bằng tài khoản quản trị hoặc tài khoản có toàn quyền với database, một lỗ hổng SQL injection có thể được khuếch đại thành tác động lớn hơn nhiều so với quyền mà API thực sự cần.

**Read-only account** trong bối cảnh này là **database principal được cấp một tập quyền chỉ đọc đủ để thực hiện các truy vấn hợp lệ**, không có các quyền sửa dữ liệu hoặc quản trị không cần thiết. Nó là một ứng dụng của nguyên tắc **least privilege** và **defense in depth**.

Bài thuộc chương **Database layer** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi — bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection — cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Nội dung bài này tập trung vào **giới hạn quyền ở database**, đặc biệt là **giảm tác động khi một lỗi injection hoặc lỗi lập trình khác vẫn lọt qua ứng dụng**.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích read-only account và sự khác nhau giữa **quyền database**, **read-only transaction**, **read replica** và một HTTP API chỉ cho phép đọc.
2. Hiểu vì sao tài khoản chỉ đọc **giảm blast radius** nhưng **không chữa SQL injection**.
3. Phân biệt quyền `SELECT` với các quyền `INSERT`, `UPDATE`, `DELETE`, `CREATE`, `ALTER`, `DROP`, `EXECUTE`, quyền file/network và quyền quản trị.
4. Thiết kế các database roles theo **use case, schema, view, column, row và tenant**.
5. Cấp quyền có kiểm soát trong PostgreSQL, MySQL và SQL Server; hiểu trường hợp SQLite không có database account nội tại.
6. Nhận diện **PUBLIC grants, role inheritance, default privileges, view ownership, SECURITY DEFINER và Row-Level Security (RLS)**.
7. Tách read/write connection pools, credentials và migration/admin roles.
8. Tạo kiểm thử tích cực/tiêu cực để chứng minh account chỉ có quyền cần thiết.
9. Vận hành qua secrets manager, rotation, audit, monitoring và quy trình review quyền định kỳ.
10. Kết hợp cơ chế này với prepared statements, typed queries, authorization, quotas và isolation.

## 2. Phân biệt ba mục tiêu bảo mật của database

Khi nói về rủi ro injection, cần phân biệt ba mục tiêu:

| Mục tiêu | Câu hỏi | Read-only account có tác dụng gì? |
| --- | --- | --- |
| **Confidentiality** — bí mật | Người dùng có đọc được dữ liệu không được phép? | Chỉ hạn chế phạm vi nếu quyền `SELECT`/view/row đã được giới hạn |
| **Integrity** — toàn vẹn | Người dùng có sửa hoặc xóa dữ liệu trái phép? | Giảm nguy cơ nếu account thật sự không có quyền ghi |
| **Availability** — khả dụng | Người dùng có làm DB hoặc API chậm, treo, quá tải? | **Không tự giải quyết**; truy vấn đọc vẫn có thể tốn CPU/I/O/locks |

Tài khoản chỉ đọc phù hợp nhất để **giảm khả năng thay đổi dữ liệu**. Nhưng nếu tài khoản ấy có thể `SELECT` mọi bảng nhạy cảm, một SQL injection vẫn có thể làm lộ dữ liệu. Và nếu một truy vấn `SELECT` vô tình quét hàng triệu dòng hoặc gây khóa/tải lớn, DB vẫn có thể bị ảnh hưởng hiệu năng.

**Không gọi một endpoint “an toàn trước SQL injection” chỉ vì kết nối dùng read-only account.** Phải xem cả prepared statements và quyền.

### 2.1. Tại sao đây là defense in depth, không phải phòng vệ duy nhất?

Phòng vệ chính cho SQL injection vẫn là **giữ dữ liệu tách khỏi cú pháp SQL** bằng parameterized queries/prepared statements, hoặc dùng typed query builders đúng cách. Read-only account giúp **giảm hậu quả** khi một đường code không tuân thủ nguyên tắc đó.

Một kiến trúc tốt có thể đồng thời:
- Validate input theo kiểu và nghiệp vụ.
- Dùng bind parameters cho giá trị.
- Allowlist những thành phần SQL không thể bind như tên cột/sort direction.
- Đảm bảo authorization theo principal/tenant/resource.
- Dùng database principal chỉ có quyền cần thiết.
- Áp dụng query/transaction timeouts, quotas và monitoring.

Mỗi lớp trả lời một câu hỏi khác nhau.

## 3. Điều gì thực sự định nghĩa một “read-only account”?

**Tên tài khoản không tạo quyền.** Một database user tên `readonly_user` vẫn có thể ghi nếu có các grants hoặc inherited privileges phù hợp.

Điều cần đánh giá là **effective privileges**:
- Direct grants cho tài khoản.
- Quyền được thừa hưởng qua role membership.
- Quyền của những nhóm/roles mặc định như `PUBLIC`.
- Quyền từ database/schema/table/view/column.
- Quyền gọi stored procedures/functions và side effects của chúng.
- Quyền tạo temporary objects, extensions, external connections hoặc truy cập file.
- Quyền từ ownership, superuser/admin, `BYPASSRLS`, `SECURITY DEFINER`, impersonation hoặc role switching.
- Những thay đổi do migrations, plugin hoặc policy ở môi trường chạy.

Không nên định nghĩa “read-only” chỉ bằng việc account **không được `GRANT UPDATE` trực tiếp**. Nó có thể được thừa hưởng từ một role khác, hoặc thông qua một routine có quyền cao hơn.

### 3.1. Một account chỉ đọc tốt trông như thế nào?

Ví dụ mô hình:

```text
svc_reporting        (login role)
    |
    +-- reporting_reader (non-login capability role)
            |
            +-- CONNECT tới database báo cáo
            +-- USAGE schema reporting
            +-- SELECT trên view báo cáo đã duyệt
            |
            +-- KHÔNG quyền DML/DDL/admin không cần thiết
```

Các quyền trên view đã duyệt được kiểm soát theo nhu cầu báo cáo, không tự áp `SELECT` lên mọi bảng trong database.

### 3.2. Tài khoản chỉ đọc phải được kiểm tra theo môi trường thật

Grants có thể khác giữa:
- Local development.
- Integration/staging.
- Production.
- Primary database và read replica.
- Database mới tạo từ backup.
- Tenant-specific schemas.
- Database sau migration.

Không suy quyền production chỉ từ một file cấu hình hoặc từ tên role trong code. Phải kiểm tra **effective permissions** trong đúng environment.

## 4. Những khái niệm dễ nhầm

| Cơ chế | Nó thực sự giới hạn gì? | Giới hạn |
| --- | --- | --- |
| **Read-only DB account/role** | Quyền DB principal được server cưỡng chế | Không ngăn mọi đọc trái quyền hoặc truy vấn tốn tài nguyên |
| **Read-only transaction** | Những thao tác được phép trong transaction cụ thể theo DB | Không thay user grants; có thể không áp cho transaction khác |
| **Read replica** | Môi trường replica phục vụ truy vấn đọc theo cơ chế DB | Không tự giải quyết quyền bảng/row; có thể có lag và giới hạn riêng |
| **HTTP GET endpoint** | Semantics của web API nếu code tuân thủ | Không cưỡng chế DB account không ghi |
| **SELECT-only SQL text** | Statement được ứng dụng định dùng | Nếu SQL injection đổi ý nghĩa, vẫn cần grants |
| **Application role “viewer”** | Quyền nghiệp vụ trong app | Không tự đổi database role privileges |
| **View** | Cách trình bày/giới hạn cột/hàng theo thiết kế | Owner rights, invoker/definer, RLS và functions cần review |
| **RLS** | Quy tắc được DB thực thi cho rows | Không thay object-level grants và authn/authz ứng dụng |

Một service có thể dùng đồng thời read-only account + transaction read-only + read replica. Đó là nhiều lớp, không phải một từ đồng nghĩa.

## 5. Threat model: lỗi injection đi qua service đọc dữ liệu

Giả sử ứng dụng có ba tác vụ:
1. Người dùng xem báo cáo doanh thu.
2. Người dùng tạo đơn hàng.
3. Admin quản lý schema/migrations.

Ba tác vụ này **không nên sử dụng cùng database credentials**.

```mermaid
flowchart TD
    A["Untrusted HTTP query / body"] --> B["API parser + type validation"]
    B --> C{"Loại nghiệp vụ"}
    C -->|"Báo cáo đọc"| D["Reporting service"]
    C -->|"Tạo/sửa"| E["Write service"]
    D --> F["Read-only connection pool"]
    E --> G["Write connection pool riêng"]
    F --> H["SELECT approved views/tables"]
    G --> I["Bounded INSERT/UPDATE theo quyền"]
    J["Migration runner/DBA"] --> K["Admin credentials riêng"]
    K --> L["DDL vào maintenance window"]
    M["Prepared SQL + authz + quotas"] --> D
    M --> E
```

Nếu một đường truy vấn báo cáo có SQL injection, **database vẫn phải từ chối các thao tác ngoài quyền của reporting account**. Điều đó có thể ngăn ghi/xóa dữ liệu trong DB nhưng không tự bảo vệ các bảng mà account vẫn đọc được.

### 5.1. Tập quyền tối thiểu phụ thuộc business capability

Không có một “read-only role chung cho mọi dịch vụ” an toàn tuyệt đối.

Ví dụ:
- Trang public danh mục chỉ cần `SELECT` các sản phẩm đã publish.
- Dashboard nội bộ chỉ cần các cột thống kê tổng hợp.
- Dịch vụ billing cần xem invoices thuộc tenant hiện tại.
- Support staff có thể xem ticket metadata nhưng không được đọc secrets/tokens.
- Audit/report service có thể cần nhiều dữ liệu hơn nhưng phải được cấp đúng mục đích.

**Read-only account phải được ràng buộc với đúng tập dữ liệu**, không chỉ động từ `SELECT`.

## 6. SQL injection vẫn xảy ra trên account chỉ đọc

Một query sử dụng user input bằng cách nối chuỗi:

```python
# KHÔNG NÊN: tạo SQL bằng string concatenation.
sql = (
    "SELECT id, status FROM orders "
    "WHERE customer_ref = '" + customer_ref + "'"
)
cursor.execute(sql)
```

Nếu input chưa tin cậy được diễn giải như SQL syntax, ứng dụng có SQL injection ngay cả khi DB login không có quyền `UPDATE`.

Khác biệt là **tác động được giới hạn bởi quyền database**:
- `UPDATE`/`DELETE` các bảng bị cấm có thể thất bại.
- `SELECT` các bảng đã cấp quyền vẫn có thể chạy.
- Nếu account được phép xem PII/secrets, dữ liệu vẫn có thể bị lộ.
- Những truy vấn tốn CPU/I/O hoặc trì hoãn có thể còn ảnh hưởng availability.
- Một số routines/functions có side effects có thể vẫn được gọi nếu quyền cho phép.

**Đừng dừng ở “lệnh ghi bị permission denied” rồi coi lỗ hổng đã được xử lý.** Query injection và phạm vi đọc cần được sửa tận gốc.

## 7. Phòng vệ chính vẫn là parameterized queries

Ví dụ dùng Python với driver PostgreSQL `psycopg`:

```python
import os
import psycopg
from uuid import UUID

def get_order_status(order_id_text: str):
    # Xác định kiểu nghiệp vụ trước khi gọi DB.
    order_id = UUID(order_id_text)

    # REPORTING_READ_DSN dùng credentials thuộc DB read role.
    # Secret được cung cấp qua secret manager/runtime config.
    with psycopg.connect(os.environ["REPORTING_READ_DSN"]) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, status
                FROM reporting.order_overview
                WHERE id = %s
                """,
                (order_id,),
            )
            return cur.fetchone()
```

Tại đây:
- `UUID` kiểm tra ID theo data type.
- `%s` và tuple arguments là **parameter binding của driver**.
- SQL statement do developer quyết định.
- Database connection dùng **credentials chỉ đọc**.
- Service vẫn phải **authorization theo principal/tenant/resource** trước khi trả kết quả.

Với các driver khác, placeholder syntax thay đổi: `?`, `$1`, `@p1` hoặc dạng tên. Không nối các chuỗi placeholder theo input.

### 7.1. Không bind được tên bảng/cột theo cách bind values

Nếu cho user chọn sort field, đừng ghép raw string:

```python
# KHÔNG NÊN:
sql = "SELECT ... ORDER BY " + user_sort
```

Thay bằng **allowlist**:

```python
SORT_COLUMNS = {
    "created": "created_at",
    "status": "status",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}

def build_order_clause(sort_key: str, direction: str) -> str:
    column = SORT_COLUMNS.get(sort_key)
    sql_direction = SORT_DIRECTIONS.get(direction)

    if column is None or sql_direction is None:
        raise ValueError("Unsupported sorting")

    return "ORDER BY " + column + " " + sql_direction
```

Đây chỉ là code dựng **một mảnh cú pháp từ các literal do server quy định**. Dữ liệu của người dùng không được đi vào SQL source. Nếu SQL composer/ORM có API expression/identifier an toàn, ưu tiên API đó.

### 7.2. Read-only account là một lớp bổ sung

Hàm có prepared statements vẫn nên dùng tài khoản đúng quyền. Ngược lại, tài khoản read-only không thay thế prepared statements. Khi một lớp xảy ra lỗi, lớp còn lại giúp giảm hậu quả.

## 8. Cấp quyền theo database → schema → object

Một hệ quản trị quan hệ có thể chia quyền thành nhiều tầng:

```text
Database
  ├─ Schemas / namespaces
  │    ├─ Tables
  │    ├─ Views
  │    ├─ Sequences
  │    └─ Functions / procedures
  └─ Administrative and server-level capabilities
```

**Quyền chỉ đọc hữu ích nhất khi object set rõ ràng.** Một account được phép `SELECT` mọi bảng trong DB có thể thấy cả password hashes, token tables, audit logs hoặc dữ liệu của tenant khác.

Nên ưu tiên:
1. Xác định query/report endpoints.
2. Xác định bảng/view/cột thực sự cần.
3. Không dùng `SELECT *` cho report nếu chỉ cần vài cột.
4. Tạo views hoặc reporting tables có dữ liệu đã lựa chọn khi phù hợp.
5. Cấp `SELECT` theo **object set đã duyệt**.
6. Hạn chế quyền ở các schema nhạy cảm khác.
7. Test hành vi khi schema thay đổi.
8. Thực thi row/tenant controls.

### 8.1. Column-level và view-level grants

Một report có thể chỉ cần `order_id`, `status` và `created_at`, không cần địa chỉ giao hàng, email hay billing details.

Một view được thiết kế rõ:

```sql
CREATE VIEW reporting.order_overview AS
SELECT
    id,
    status,
    created_at
FROM app.orders;
```

Đây là DDL do migration/admin chạy, **không phải reporting account**. Khi report role chỉ có quyền đọc view và không có quyền trực tiếp tới base table, bề mặt dữ liệu có thể giảm đáng kể.

**Lưu ý:** view có ngữ nghĩa quyền của **view owner/invoker**, khác giữa DB và phiên bản. Trong PostgreSQL, view mặc định liên quan quyền của view owner đối với underlying tables; `security_invoker` views là tùy chọn từ PostgreSQL 15, thay đổi cách áp quyền/RLS. Trong MySQL, `SQL SECURITY DEFINER/INVOKER` cũng cần review. Không giả định “view luôn an toàn theo quyền caller” trên mọi hệ DB.

### 8.2. Column projection không tự là row-level authorization

View chỉ chọn vài cột nhưng vẫn có thể trả **mọi dòng** nếu không có row-scoping policy. Nếu tenant A và tenant B cùng dùng role, cần kiểm tra tenant ID/owner ở service và/hoặc DB RLS được thiết kế đúng.

## 9. PostgreSQL: mô hình login role và capability role

PostgreSQL quản lý quyền thông qua **roles**; role có thể có `LOGIN` hoặc `NOLOGIN`. Một thiết kế thuận tiện là tách:

- **Capability role:** chứa tập GRANT read đã duyệt, không tự đăng nhập.
- **Service login role:** ứng dụng kết nối bằng credentials riêng, chỉ thuộc capability role phù hợp.
- **Migration/admin role:** sở hữu schema và có quyền DDL, dùng ngoài luồng request.

### 9.1. Ví dụ grants hẹp trên một view đã duyệt

Các câu lệnh sau là **minh họa cho môi trường mới hoặc migration đã được review**. Không chạy nguyên xi trên production; tên role, schema và ownership phải phù hợp hệ thống thật.

```sql
-- Chạy với principal quản trị có quyền cần thiết.
CREATE ROLE reporting_reader NOLOGIN;

-- Login role được provisioning và nạp credentials qua secret manager.
-- Không viết password thật trong migration/source code.
CREATE ROLE svc_reporting LOGIN;

GRANT reporting_reader TO svc_reporting;

GRANT CONNECT ON DATABASE appdb
    TO reporting_reader;

GRANT USAGE ON SCHEMA reporting
    TO reporting_reader;

GRANT SELECT ON TABLE reporting.order_overview
    TO reporting_reader;
```

Cần lưu ý:
- `GRANT CONNECT` cho phép kết nối DB, **không tự cho phép đọc bảng**.
- `USAGE` trên schema giúp truy cập object names theo quyền object.
- `GRANT SELECT` ở đúng view là quyền đọc cụ thể.
- `svc_reporting` phải **thực sự nhận effective privileges** từ membership theo chính sách inheritance/role settings.
- Một role khác mà `svc_reporting` thuộc về có thể cấp thêm quyền; phải audit toàn bộ membership.
- Role được dùng cho reporting **không nên có thuộc tính SUPERUSER, CREATEDB, CREATEROLE, REPLICATION hoặc BYPASSRLS**.
- Không cấp quyền ghi, DDL, quyền cài extension hoặc điều khiển server.

**Chú ý phiên bản:** role membership/inheritance options của PostgreSQL có thay đổi chi tiết qua phiên bản; hãy xác minh effective privileges trên server đang triển khai thay vì chỉ đọc lời giải thích của `GRANT role`.

### 9.2. Vì sao không dùng `GRANT SELECT ON ALL TABLES IN SCHEMA app` ngay?

Câu lệnh:

```sql
-- Không nên dùng mặc định nếu schema chứa nhiều bảng riêng tư.
GRANT SELECT ON ALL TABLES IN SCHEMA app
    TO reporting_reader;
```

có thể cấp quyền trên **mọi bảng/view hiện có trong schema** (theo ngữ nghĩa quyền của DB), bao gồm những bảng không cần cho báo cáo. Nó không tự áp cho mọi bảng tương lai; default privileges là cơ chế khác.

Nếu thực sự cần tất cả dữ liệu trong một schema **chỉ dành cho báo cáo, đã được phân loại**, cấp quyền theo schema có thể hợp lý. Nhưng phải định nghĩa ranh giới schema và kiểm tra khi thêm object mới.

### 9.3. Quyền trên objects mới

PostgreSQL có cơ chế `ALTER DEFAULT PRIVILEGES` để quy định grants cho objects được tạo sau này bởi **một owner role cụ thể**.

Ví dụ:

```sql
-- CHỈ dùng nếu policy cho phép tự cấp đọc tất cả bảng mới
-- do migration_owner tạo trong schema reporting.
ALTER DEFAULT PRIVILEGES
    FOR ROLE migration_owner
    IN SCHEMA reporting
GRANT SELECT ON TABLES TO reporting_reader;
```

Rủi ro: khi ai đó vô tình tạo bảng mới có dữ liệu nhạy cảm trong `reporting`, account báo cáo có thể được cấp quyền đọc ngay. Vì thế:
- Với schema có mixed-sensitivity, ưu tiên **explicit GRANT per object**.
- Nếu dùng default grants, gắn với owner/schema đúng và có regression tests.
- Hãy nhớ `ALTER DEFAULT PRIVILEGES` có phạm vi **future objects** theo role tạo object; nó không retroactively cấp quyền cho mọi bảng cũ.

## 10. PostgreSQL: effective privilege không chỉ là các GRANT trực tiếp

Một account có thể có thêm quyền qua:
- Role membership.
- `PUBLIC` privileges.
- Object ownership.
- `SECURITY DEFINER` functions.
- Privileged predefined roles.
- RLS bypass attributes.
- Future default grants.
- DDL/manual grants từ DBA hoặc migrations.

### 10.1. Đánh giá bằng các privilege functions

Ví dụ SQL audit với tên object đã biết:

```sql
SELECT
  has_database_privilege(
    'svc_reporting',
    'appdb',
    'CONNECT'
  ) AS can_connect,
  has_schema_privilege(
    'svc_reporting',
    'reporting',
    'USAGE'
  ) AS can_use_reporting_schema,
  has_table_privilege(
    'svc_reporting',
    'reporting.order_overview',
    'SELECT'
  ) AS can_read_overview,
  has_table_privilege(
    'svc_reporting',
    'reporting.order_overview',
    'UPDATE'
  ) AS can_update_overview;
```

Đây là **một vài câu hỏi**, không phải kiểm toán toàn bộ quyền của role. Nó không tự liệt kê mọi bảng có thể đọc hoặc mọi function mà role có thể gọi.

Cần kiểm tra thêm:
- Membership chains, role attributes.
- Direct grants/inherited grants/public grants.
- Schema usage, function execution.
- Base table access hoặc sensitive schemas.
- Ability to assume a more powerful role.
- RLS behavior thực tế của các bảng.
- Quyền được grant ở mức database/server.

### 10.2. `PUBLIC` có thể cấp quyền mà bạn không nhìn thấy ở user

Trong PostgreSQL, `PUBLIC` là nhóm đặc biệt bao gồm các roles theo ngữ nghĩa permission. Một số quyền mặc định hoặc các grants cũ có thể được cấp qua `PUBLIC`, ví dụ quyền thực thi functions tùy cấu hình.

Không đủ để chạy:

```sql
REVOKE UPDATE ON reporting.order_overview
FROM svc_reporting;
```

rồi kết luận account không thể ghi: nó vẫn có thể thừa hưởng quyền từ role khác hoặc có quyền qua ownership.

Ngoài ra, `REVOKE` một quyền trực tiếp **không loại** quyền tương tự được cấp qua role khác hoặc `PUBLIC`. Chính sách phải xem **effective privilege graph**.

### 10.3. Không REVOKE toàn cục một cách mù quáng

Các lệnh `REVOKE ... FROM PUBLIC` trên database/schema/functions có thể ảnh hưởng nhiều ứng dụng. Hãy:
1. Đo quyền hiện tại.
2. Xác định service phụ thuộc.
3. Lập kế hoạch migration và rollback.
4. Giới hạn sửa đổi theo object/schema chính xác.
5. Test staging trước production.
6. Tránh làm gãy ứng dụng hiện có.

**Least privilege không có nghĩa chạy một script REVOKE hàng loạt mà chưa hiểu phụ thuộc.**

## 11. PostgreSQL: SELECT chưa chắc thuần đọc theo mọi đường

Một nhầm lẫn nguy hiểm:

> “Mọi câu lệnh bắt đầu bằng `SELECT` đều không có side effects.”

Trong nhiều hệ quản trị database, một query có thể gọi **functions**. Một function có thể đọc dữ liệu, tiêu tốn thời gian, dùng quyền cao hơn hoặc, nếu được định nghĩa/cấp quyền phù hợp, tạo side effects.

Trong PostgreSQL, cần xem:
- Quyền `EXECUTE` trên functions.
- Functions được đánh dấu `SECURITY DEFINER`.
- Privileged functions/extensions.
- Những predefined roles cho quyền đọc file, thực thi chương trình hoặc những khả năng đặc biệt.
- Ownership và search path trong các functions.
- Các routines do application tạo có ghi dữ liệu hoặc kết nối hệ thống bên ngoài.

**Read-only transaction** có thể hạn chế một số kiểu ghi trong DB, nhưng không tự bảo đảm mọi routine ngoài DB là side-effect-free và không thay kiểm soát quyền của function.

### 11.1. `SECURITY DEFINER` cần review đặc biệt

Một `SECURITY DEFINER` function có thể thực thi với quyền của **function owner**, thay vì các quyền thông thường của caller ở những thao tác bên trong function.

Điều này có mục đích hợp lệ: tạo một API database hẹp. Nhưng nếu function quá tổng quát hoặc có lỗi SQL injection, một caller chỉ đọc có thể tiếp cận quyền vượt ngoài tập `SELECT` trực tiếp.

Kiểm tra:
- Function owner có quyền nào?
- Caller có `EXECUTE` không?
- Function có ghép dynamic SQL không?
- Search path có bị ảnh hưởng bởi caller không?
- Input types và authorization có được xác nhận không?
- Có side effects và khả năng gọi functions khác không?
- Function có được gọi qua view/triggers hoặc SQL statements khác không?

**Không mặc định mọi `SECURITY DEFINER` đều nguy hiểm**, nhưng phải có threat model và test.

### 11.2. Default function EXECUTE và `PUBLIC`

Trong PostgreSQL, một số function privileges có mặc định liên quan `PUBLIC`. Với các functions nhạy cảm do ứng dụng tạo, cần xem quyền `EXECUTE` ngay tại lúc provisioning/migration.

Ví dụ policy quản lý bởi DBA:

```sql
-- Minh họa trên đúng function đã được review.
REVOKE EXECUTE ON FUNCTION
    admin.rotate_sensitive_setting()
FROM PUBLIC;
```

Cú pháp function identity thực tế có thể cần **kiểu tham số** để xác định đúng overload. Câu lệnh chỉ là minh họa **thu hẹp quyền function cụ thể**, không phải khuyến nghị revoke bừa bãi mọi functions.

### 11.3. Functions, routines và network/file access

Một account bị cấm DML vẫn có thể tạo tác động nếu được cấp quyền:
- Chạy stored procedure có quyền cao hơn.
- Đọc file/server-side resources qua chức năng đặc quyền.
- Gọi external language extension hoặc network-enabled UDF.
- Thực hiện những phép tính/truy vấn tiêu tốn CPU/I/O.
- Gọi functions có side effects ngoài transaction.

**Tên `SELECT` không đủ để suy ra “không tác động hệ thống”.** Cần giới hạn cả **capability surface**.

## 12. PostgreSQL: RLS cho dữ liệu nhiều tenant

Tài khoản chỉ đọc không tự hạn chế **hàng nào** được đọc. Nếu bảng chứa records của nhiều tenant, một SQL injection trong service query có thể truy cập rows của tenant khác khi account có quyền `SELECT` toàn bảng.

PostgreSQL cung cấp **Row-Level Security (RLS)**, cho phép gắn policy với bảng.

Ví dụ minh họa:

```sql
-- Chạy bằng owner/admin trong môi trường thiết kế phù hợp.
ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_visible_to_tenant
ON app.orders
FOR SELECT
TO tenant_reader
USING (tenant_id = current_setting('app.tenant_id', true));
```

**Cảnh báo quan trọng:** đây là ví dụ policy shape, **không phải thiết kế tenant isolation hoàn chỉnh**. `current_setting('app.tenant_id')` đọc một custom session setting; nếu caller bị SQL injection có khả năng thay đổi giá trị đó bằng SQL hoặc role settings, nó **không là danh tính tin cậy tuyệt đối**. Cần kiểm soát chặt việc thiết lập tenant context, role permissions, query paths và transaction boundaries.

Một mô hình mạnh hơn có thể dùng:
- Database role/identity riêng theo tenant hoặc workload.
- Bảng và policy dựa trên principal mà caller không tự giả mạo được.
- RLS gắn với trusted server-side auth context được quản lý đúng.
- Resource-level authorization trong application service.
- View/repository scoping và negative tests với hai tenants.

### 12.1. Ownership và bypass RLS

Trên PostgreSQL:
- Superusers và roles có `BYPASSRLS` có thể bypass RLS.
- Table owner thường có behavior đặc biệt đối với RLS, có thể cần `FORCE ROW LEVEL SECURITY` nếu owner cũng phải chịu policy.
- `SECURITY DEFINER` functions và views với quyền owner cần review riêng.
- Một policy viết đúng nhưng account sở hữu table hoặc có quyền bypass có thể làm boundary không được cưỡng chế như mong đợi.

Đừng cấp `BYPASSRLS`, superuser hoặc table ownership không cần thiết cho reporting login. **Test bằng chính effective role** của ứng dụng, không chỉ test bằng admin.

### 12.2. Không dùng RLS để bỏ quyền object-level

RLS lọc rows theo policy; account vẫn cần `SELECT` trên object theo DB privilege model. Kết hợp object-level grants và row-level policy giúp giảm cả **bề mặt bảng** lẫn **bề mặt dữ liệu bên trong bảng**.

## 13. PostgreSQL: view ownership và `security_invoker`

View là công cụ tốt để chỉ trả những cột cần cho report, nhưng bảo mật phụ thuộc cách database đánh giá quyền.

Trong PostgreSQL, view thông thường được kiểm tra underlying-table privileges theo view owner ở các ngữ cảnh tương ứng. PostgreSQL 15+ hỗ trợ tùy chọn `security_invoker` để dùng quyền người gọi cho underlying references.

Ví dụ:

```sql
-- PostgreSQL 15+ minh họa cú pháp, không áp chung mọi version.
CREATE VIEW reporting.order_overview_invoker
WITH (security_invoker = true) AS
SELECT id, status, created_at
FROM app.orders;
```

Với view `security_invoker`, caller có thể cần quyền underlying tables; vậy không còn phù hợp nếu mục tiêu là **chỉ cho đọc view, cấm direct table access**. Không có cấu hình view nào đồng thời thỏa mọi yêu cầu một cách tự động.

**Cách chọn đúng:**
- Xác định nên dùng owner-rights view hay invoker-rights view.
- Đánh giá view owner privileges, RLS context và underlying tables.
- Không để view vô tình vượt tenant policy.
- Dùng dedicated low-privilege view owner khi phù hợp.
- Test quyền direct table vs view, row filtering và các functions được gọi.
- Với dữ liệu cực nhạy cảm, cân nhắc materialized/reporting tables được dựng theo policy riêng thay vì mở trực tiếp base tables.

View không thay authorization của service.

## 14. PostgreSQL: read-only transaction có ích nhưng là lớp khác

PostgreSQL cho phép đặt một transaction read-only:

```sql
BEGIN TRANSACTION READ ONLY;

SELECT id, status
FROM reporting.order_overview
WHERE id = $1;

COMMIT;
```

Đây là **transaction mode**, không phải GRANT. Một account có quyền ghi ở transaction khác vẫn có thể ghi khi transaction mode thay đổi theo quyền/cấu hình. Cài đặt session default read-only có thể hỗ trợ tránh thao tác ghi ngoài ý định, nhưng **không thay cách cấp quyền**.

### 14.1. Vì sao không chỉ dùng `default_transaction_read_only`?

Một session setting có thể được thay đổi ở những ngữ cảnh cho phép. Nếu kết nối vẫn dùng quyền ghi rộng, một SQL injection hoặc code path khác có thể thoát khỏi kỳ vọng “mặc định read-only” theo khả năng DB/runtime.

**Database authorization từ role grants** là ranh giới chính khi mục tiêu là ngăn read endpoint ghi các bảng nghiệp vụ.

### 14.2. Read-only transaction không thay query budget

`SELECT` vẫn có thể:
- Quét bảng lớn.
- Thực hiện joins hoặc sort tốn RAM.
- Gây lock/wait contention tùy isolation level và statement.
- Gọi functions hoặc xử lý dữ liệu lớn.
- Giữ transaction mở quá lâu và cản trở vacuum/maintenance trong vài hệ DB.

Cần statement timeout, idle transaction timeout, pool limits và resource management riêng.

## 15. Tách read pool và write pool

Một service thực tế có thể cần cả đọc lẫn ghi. Lỗi thường gặp là dùng **một connection pool có quyền ghi** cho tất cả routes vì dễ cấu hình.

Thay vào đó:

```text
GET /reports      -> REPORTING_READ_DSN -> reporting_reader
GET /orders/:id    -> READ_DSN          -> scoped_reader
POST /orders       -> WRITE_DSN         -> order_writer
PATCH /orders/:id  -> WRITE_DSN         -> order_writer
DB migrations      -> MIGRATION_DSN     -> schema_owner
```

Lưu ý GET/POST ở đây chỉ biểu thị ý định routing; **HTTP method không xác định database permission**. Một POST tìm kiếm cũng có thể là read-only, còn GET được thiết kế sai vẫn có thể gây side effect. Quyền phải phân theo **business operation**, không chỉ method.

### 15.1. Quy tắc vận hành pool

- Mỗi pool dùng **separate credentials**.
- Connection factory cho read endpoints không tự fallback sang write pool khi hết connection.
- Không log DSN có password.
- Không dùng admin credentials trong application process.
- Không ghi write credentials vào frontend/config client.
- Pool có max connections và query timeout theo workload.
- Đặt application name/connection tags không chứa PII.
- Khi mất read replica, quyết định failover có kiểm soát — không tự rơi về admin/write credentials.
- Test route mapping tới đúng pool qua connection identity.

### 15.2. Một service có quyền ghi vẫn cần ranh giới nội bộ

Nếu read/write credentials đều hiện diện trong **cùng process**, một lỗ hổng nghiêm trọng như arbitrary code execution có thể tiếp cận cả hai. Tách pool giảm **accidental usage và injection blast radius tại từng connection**, nhưng không tương đương isolation giữa tiến trình.

Với workload nhạy cảm, có thể dùng services riêng hoặc credential broker để tiến trình báo cáo **không bao giờ nhận write secret**.

## 16. Secrets và session configuration

Read-only account vẫn là credential có giá trị: nó có thể đọc dữ liệu quan trọng.

Nên:
- Provision credentials qua secret manager hoặc hệ thống identity tương ứng.
- Rotate định kỳ và khi nghi lộ.
- Dùng TLS cho DB connections khi phù hợp.
- Không lưu password trong git/migrations.
- Không log connection strings.
- Tách credentials theo service/environment.
- Không dùng credential cá nhân của DBA trong automation.
- Hạn connection sources/network access.
- Đặt session defaults phù hợp mà không coi chúng thay GRANT.
- Thu hồi credentials khi service bị xóa hoặc mất quyền.

**Read-only không có nghĩa “secret này không quan trọng”.**

### 16.1. Role elevation và `SET ROLE`

Một login role có thể được cấp quyền thành viên của những roles khác. Một số DB hỗ trợ chuyển role hoặc impersonation theo rule riêng. Nếu read login có thể chuyển sang một writer/admin role, mục tiêu least privilege có thể thất bại.

Cần kiểm tra **effective role membership và khả năng assume role**, không chỉ câu lệnh `GRANT SELECT` trên một view.

## 17. MySQL: role đọc hẹp theo đối tượng

MySQL có account/role privileges khác PostgreSQL, nhưng nguyên tắc vẫn là **không cấp nhiều hơn những objects mà report cần**.

Ví dụ minh họa cho MySQL 8.0 với login account đã được provisioning:

```sql
-- Do DBA chạy; reporting view đã tồn tại.
CREATE ROLE 'reporting_reader';

GRANT SELECT
ON appdb.order_overview
TO 'reporting_reader';

GRANT 'reporting_reader'
TO 'svc_reporting'@'apphost';

SET DEFAULT ROLE 'reporting_reader'
TO 'svc_reporting'@'apphost';
```

**Không lấy hostname/account pattern trên làm mẫu production.** MySQL account identities gồm phần user/host theo cấu hình và ràng buộc mạng; phải dùng account đã được tạo đúng, TLS và network controls phù hợp.

### 17.1. Vì sao cần xem enabled/default roles?

Một role membership không tự cho biết role đó có **đang active trong session** hay không trong mọi cấu hình. MySQL hỗ trợ default roles và role activation.

Cần test bằng session kết nối thực tế:
- `CURRENT_USER()` và active roles theo API/phiên bản.
- `SHOW GRANTS` cho account/role.
- Một truy vấn SELECT được phép.
- Truy vấn ngoài scope bị từ chối.
- DML/DDL bị từ chối.
- Stored routines không cho phép nâng quyền trái ý định.

### 17.2. Không cấp các quyền ngoài SELECT nếu không cần

Cẩn trọng với:
- `INSERT`/`UPDATE`/`DELETE`.
- `CREATE`/`ALTER`/`DROP`.
- `EXECUTE` trên routines.
- `FILE` và quyền truy cập server-side file.
- Quyền quản trị, replication hoặc user management.
- `CREATE TEMPORARY TABLES` nếu mô hình thực sự cấm tạo đối tượng tạm.
- Quyền rộng trên `*.*` hoặc toàn schema không được phân loại.

Không suy rằng mọi phiên bản MySQL/MariaDB có cùng mô hình role, view definer và administrative privileges. Xác minh tài liệu/khả năng của engine đang dùng.

### 17.3. View `SQL SECURITY DEFINER` và `INVOKER`

MySQL views hoặc routines có thể liên quan **DEFINER** và **INVOKER**. Nếu report login chỉ có quyền SELECT view nhưng view/routine chạy bằng quyền owner có scope quá rộng, có thể xuất hiện rò dữ liệu hoặc side effect.

Review:
- Definer account có còn tồn tại và có đúng quyền?
- View có trả PII không cần thiết không?
- Row/tenant filtering có đủ không?
- Một routine có ghi dữ liệu không?
- Có dynamic SQL hoặc quyền server-level được sử dụng không?

## 18. SQL Server: `db_datareader` không phải luôn là least privilege

Trong Microsoft SQL Server, một database role có sẵn như `db_datareader` có thể cho quyền đọc rộng trên các user tables/views theo semantics của SQL Server. Điều này thuận tiện nhưng **có thể quá rộng** cho một API chỉ cần vài trường báo cáo.

Ví dụ grants hẹp:

```sql
-- Trong đúng database, sau khi DBA đã tạo login/user.
CREATE ROLE reporting_reader;

GRANT SELECT ON OBJECT::reporting.order_overview
TO reporting_reader;

ALTER ROLE reporting_reader
ADD MEMBER svc_reporting;
```

SQL Server phân biệt server login và database user; cú pháp `CREATE USER ... FOR LOGIN ...` và mapping credentials cần được provisioning theo môi trường. Không dùng application account làm `db_owner` hoặc `sysadmin`.

### 18.1. Kiểm tra cả database/server-level privileges

Một account có thể bị cấp thêm quyền từ:
- Fixed database roles.
- Fixed server roles.
- Ownership chaining.
- `EXECUTE AS`/impersonation.
- Stored procedures được cấp `EXECUTE`.
- Cross-database access/linked server.
- Các features đặc quyền do SQL Server instance bật.

**Chỉ thấy `GRANT SELECT` trên một view không đủ** để kết luận toàn bộ account chỉ đọc.

### 18.2. `db_denydatawriter` không phải giải pháp tổng thể

Một fixed role có khả năng hạn chế write operations có thể hữu ích ở một số bối cảnh, nhưng không có nghĩa account chỉ đọc đúng **tập dữ liệu**. Nếu đồng thời nằm trong `db_datareader`, nó vẫn có quyền xem rộng. Ngoài ra, DDL, execute/impersonation và các đặc quyền khác còn cần review.

Thiết kế ưu tiên là **grant chính xác theo nhu cầu**, không chỉ kết hợp hai fixed roles rồi gọi là least privilege.

## 19. SQLite: không có database account như server RDBMS

SQLite thường chạy dưới dạng **embedded database library** đọc/ghi một database file. Nó **không có hệ thống user/login/GRANT kiểu PostgreSQL hay SQL Server**.

Vì vậy không thể làm:

```sql
-- KHÔNG phải cú pháp SQLite:
CREATE USER reporting_ro;
GRANT SELECT ON orders TO reporting_ro;
```

Để tạo một luồng chỉ đọc, ứng dụng có thể:
- Mở database bằng **read-only connection mode** phù hợp.
- Đặt file permissions theo OS.
- Cô lập process/service chứa database file.
- Dùng application authorization.
- Hạn SQL statements/extensions và resource consumption.

Ví dụ Python:

```python
import sqlite3

conn = sqlite3.connect(
    "file:/srv/app/data/reporting.db?mode=ro",
    uri=True,
)

try:
    rows = conn.execute(
        "SELECT id, status FROM orders WHERE id = ?",
        ("O-42",),
    ).fetchall()
finally:
    conn.close()
```

`mode=ro` yêu cầu mở database theo chế độ read-only của SQLite. Nó **không tạo database principal**, không phân quyền theo bảng hoặc tenant và không thay kiểm soát quyền file ở OS.

### 19.1. Những lưu ý SQLite

- `PRAGMA query_only` có thể hạn chế thay đổi DB qua connection, nhưng không phải cơ chế cấp quyền user/server giống GRANT.
- SQLite URI options có semantics cụ thể; không dùng `immutable=1` như “bật bảo mật” cho file có thể thay đổi — tùy chọn đó là một **giả định về tính bất biến** và có thể gây kết quả sai nếu file thực tế thay đổi.
- Extension loading, application-defined SQL functions và file permissions phải được kiểm soát.
- Nếu nhiều tenants dùng chung file, app phải tự thực thi row-level authorization.
- Không để HTTP client cung cấp raw database filename, URI query options hoặc extension paths.

## 20. Khi nào read replica bổ trợ read-only account?

Một read replica có thể giảm tải primary và giúp bảo vệ integrity nếu replica không nhận các writes thông thường trong chế độ hoạt động. Nhưng:

- Replica không tự giới hạn **SELECT permissions**.
- Replication lag có thể khiến kết quả stale.
- Failover có thể thay đổi vai trò node.
- Session functions/temp objects có behavior DB-specific.
- Truy vấn nặng vẫn có thể làm replica quá tải.
- Quá nhiều replica connections cũng tạo resource pressure.
- Nếu ứng dụng tự fallback sang primary với write credentials, lớp read-only bị suy yếu.

**Read-only account bảo vệ principal privileges. Read replica bảo vệ topology và workload isolation.** Dùng cả hai khi phù hợp, không thay thế lẫn nhau.

### 20.1. “Đọc từ replica” khác “không có quyền ghi”

Không nên chứng minh tài khoản chỉ đọc bằng việc nói “chúng tôi connect tới read replica”. Một ngày nào đó failover/replication reconfiguration có thể cho connection này đi tới primary. **Grant permissions vẫn cần đúng** ở principal tương ứng.

## 21. Ma trận quyền theo workload

Trước khi tạo tài khoản, hãy lập một **permission matrix** dựa trên nhu cầu nghiệp vụ thay vì cấp quyền theo sự thuận tiện.

| Workload | Phạm vi đọc/ghi thật sự | Quyền thích hợp | Quyền không cần |
| --- | --- | --- | --- |
| Public catalog | Sản phẩm đã publish | `SELECT` scoped view | Private products, DML, admin |
| Reporting API | Trạng thái/tổng hợp đơn hàng | `SELECT` reporting views | Raw secrets, write orders, DDL |
| Customer dashboard | Dữ liệu của principal/tenant | `SELECT` + row/tenant controls | SELECT mọi tenant |
| Search indexing | Các cột dùng để index | Read grants theo object | Manage users/roles |
| Order creation | Ghi đơn theo business rules | Bounded DML account | Superuser, schema migrations |
| Audit export | Audit records được phép xem | Limited SELECT/export scope | Đọc thông tin không liên quan |
| Schema migration | Đổi cấu trúc bảng/schema | DDL owner riêng, chạy theo job | Application request credential |
| Backup/restore | Backup được cấp quyền | Quyền backup chuyên biệt | Public web runtime access |

Cần xác định **database principal nào thực hiện từng tác vụ**. Một endpoint HTTP `GET` không tự bảo đảm chỉ đọc; một request `POST` đôi khi chỉ chạy truy vấn tìm kiếm. Gán credentials theo **business capability và thao tác thực tế**, không theo tên method.

### 21.1. Dữ liệu tổng hợp cũng có thể nhạy cảm

Báo cáo chỉ có count/sum có thể làm lộ thông tin qua nhóm dữ liệu nhỏ, phép lọc quá linh hoạt hoặc so sánh kết quả nhiều lần. Vì vậy:
- Hạn chế tập filter/sort/group được cung cấp.
- Chỉ cấp dữ liệu cần thiết.
- Áp tenant scoping.
- Giới hạn result size và số truy vấn.
- Khi cần, áp suppression/aggregation threshold để bảo vệ nhóm quá nhỏ.

Một view tổng hợp giảm bề mặt dữ liệu nhưng không tự là **privacy guarantee**.

## 22. Confidentiality: quyền đọc rộng vẫn có thể lộ bí mật

Một tài khoản không có `UPDATE`/`DELETE` nhưng được `SELECT` bảng chứa API keys, password hashes, PII và hóa đơn của mọi tenant vẫn có quyền đọc quá rộng đối với một API báo cáo.

Với một lỗi SQL injection:
- Các dữ liệu nằm trong quyền SELECT vẫn có thể bị truy vấn.
- Thông tin có thể lộ qua nội dung response, error hoặc side channels.
- Hạn quyền ghi không giảm được toàn bộ tác động bí mật.

**Phòng vệ theo nhiều lớp:**
1. Prepared statements ngăn dữ liệu thành SQL syntax.
2. Scope `SELECT` vào views/tables cần thiết.
3. Không cấp reporting role quyền đọc secret tables.
4. Row-level/tenant-level authorization.
5. Cấu hình views theo semantics owner/invoker phù hợp.
6. Output field filtering và hạn export size.
7. Audit access và dữ liệu trả về.

Không xếp SQL injection là “không nghiêm trọng” chỉ vì account chỉ đọc.

## 23. Availability: `SELECT` vẫn có thể làm nghẽn database

Những câu lệnh chỉ đọc có thể:
- Full table scan các bảng lớn.
- Join nhiều bảng không có indexes phù hợp.
- Sort, aggregate, regex hoặc xử lý JSON nặng.
- Tạo result sets rất lớn.
- Giữ transaction/snapshot lâu.
- Mở quá nhiều DB connections.
- Gây lock/wait contention tùy engine/isolation.
- Gọi functions được cấp quyền tiêu tốn thời gian.

### 23.1. Giới hạn tài nguyên thực thi

Cần kết hợp:
- **Statement timeout** ở DB.
- **Transaction/idle transaction timeout**.
- **Pagination** và maximum page size.
- **Result byte/row limits**.
- **Connection pool size** và queue admission.
- **Rate limit** theo principal/tenant.
- **Query cost/plan review** cho search/report endpoints.
- **Cancellation** từ application/driver tới DB.
- **Retry budget** tránh tăng tải khi DB lỗi.
- **Read replica/warehouse** khi phù hợp.

Một read-only transaction kéo dài có thể ảnh hưởng maintenance hoặc MVCC cleanup trong một số DB. Vì vậy **đóng transaction ngay khi không cần**.

### 23.2. HTTP timeout không tự dừng truy vấn DB

Nếu gateway đã timeout nhưng driver không cancel statement, query có thể vẫn chiếm DB CPU. Hãy test cancellation thực tế, không chỉ đặt một timer ở client. Timeout phải xuất hiện ở đúng **database execution boundary**.

## 24. Functions và procedures: rà soát quyền có side effects

Một account có quyền `SELECT` hạn chế nhưng vẫn `EXECUTE` được một stored procedure đặc quyền có thể gây tác động ngoài dự kiến. Đặc biệt cần kiểm tra:
- PostgreSQL `SECURITY DEFINER` functions.
- MySQL `SQL SECURITY DEFINER` routines.
- SQL Server `EXECUTE AS` hoặc ownership chaining.
- Extensions/custom functions có quyền file/network/process.
- Routines với dynamic SQL.
- Các operations server-level đặc biệt.

**Không phải mọi function đều có side effects**, và không phải mọi database mặc định cho read role gọi các capabilities đó. Tuy nhiên, việc chỉ nhìn permissions trên bảng **bỏ sót một đường thực thi quan trọng**.

### 24.1. Rà soát function-level grants

Đối với mọi routine mà reporting account có thể gọi:
1. Xác định owner/definer.
2. Xác định function có đọc, ghi hoặc gọi API ngoài không.
3. Kiểm tra dynamic SQL có dùng parameter binding không.
4. Xác định search path/identifier resolution.
5. Review EXECUTE grants và PUBLIC access.
6. Giới hạn quyền của function owner.
7. Kiểm thử không có side effect ngoài business contract.

Một routine read-only được review kỹ có thể là **API database hẹp** hữu ích. Một routine tổng quát dùng quyền owner để làm nhiều việc có thể làm vô hiệu mục tiêu least privilege.

## 25. Temporary objects, server files và đặc quyền ít chú ý

Một số DB cho phép tạo temporary tables hoặc temporary objects theo quy tắc riêng. Một số capabilities khác mở quyền đọc file trên server, quản lý extensions, liên kết database ngoài hoặc truy cập mạng.

Vì vậy phải phân biệt:
- **Không được sửa dữ liệu nghiệp vụ**.
- **Không được tạo bất cứ object nào**.
- **Không được làm thay đổi trạng thái ngoài DB**.

Đây là ba policy có mức chặt khác nhau. Một account được gọi “read-only” trong sản phẩm có thể chỉ đáp ứng điều đầu tiên.

Nếu hệ thống yêu cầu cấm mọi thay đổi:
- Kiểm tra `TEMP`/CREATE privileges theo engine.
- Không cấp file/server-level capabilities.
- Kiểm tra extensions và EXECUTE.
- Dùng OS/process/container isolation khi cần.
- Đặt query resource quotas.
- Viết policy với phạm vi chính xác, không tuyên bố chung rằng `SELECT` không thể có side effect.

## 26. Row-level isolation và tenant identity

Một bảng nhiều tenant có thể chứa:

```text
order_id   tenant_id   status
O-1        tenant-A    PAID
O-2        tenant-B    NEW
```

Reporting role được phép `SELECT` bảng này không tự biết request đến từ tenant A hay B. Nếu user A có thể thay WHERE clause bằng SQL injection, việc lọc tenant hoàn toàn ở query text có thể bị bypass.

**Cần kết hợp:**
- Authentication: principal thật từ session/token hợp lệ.
- Authorization: action/resource/tenant được xét từ trusted metadata.
- Parameterized query: ngăn input thay SQL syntax.
- RLS nếu phù hợp: DB-level row policy.
- Role/pool isolation: account không bypass RLS và context không bị giả mạo.
- Regression tests: tenant A không truy cập records B.

### 26.1. Custom session variable có phải trusted tenant identity?

Một số ứng dụng thiết lập `app.tenant_id` cho PostgreSQL session và để RLS đọc qua `current_setting`. Cách làm này có thể hữu ích nếu ứng dụng kiểm soát transaction context, nhưng một **custom GUC** có thể bị thay đổi qua những SQL paths mà caller được phép thực thi.

Nếu SQL injection cho phép chạy các câu lệnh thay đổi session settings, một policy chỉ dựa vào giá trị tự ghi có thể bị vượt qua.

**Bài học:** không coi session variable do SQL caller có thể thay là principal không thể giả mạo. Kết hợp role-level restrictions, RLS, trusted server identity và parameterization.

### 26.2. Session state và connection pool

Khi connection pool được dùng bởi nhiều tenants:
- Set tenant context trong đúng transaction.
- Reset/rollback khi trả connection vào pool.
- Không để request sau thừa hưởng role/search path/tenant setting.
- Không tái sử dụng connection đồng thời giữa tenants.
- Test cả error path và concurrent requests.
- Với PostgreSQL `SET LOCAL`, hiểu nó giới hạn lifetime theo transaction nhưng **không tự biến giá trị thành credential chống giả mạo**.

## 27. Migration và privilege drift

Một account được cấp quyền đúng hôm nay có thể có quyền quá rộng sau vài migrations.

Nguồn privilege creep thường gặp:
- DBA grant thêm role để sửa lỗi tạm thời.
- Một migration cấp `SELECT ON ALL TABLES` quá rộng.
- `ALTER DEFAULT PRIVILEGES` tự cấp quyền cho bảng nhạy cảm mới.
- Một view owner đổi thành role có nhiều quyền hơn.
- A function mới được PUBLIC EXECUTE.
- Login bị thêm vào writer role.
- Một schema vốn dành cho report trở thành nơi chứa PII.

### 27.1. Quy trình thay đổi grants

1. Nêu business reason cho từng object mới.
2. Review data sensitivity và tenant scope.
3. Migration tạo/sửa view hoặc bảng.
4. Explicit GRANT vào capability role đã duyệt.
5. So sánh default/PUBLIC grants, role inheritance và ownership.
6. Test login read-only thật ở staging.
7. Test DML/DDL/sensitive SELECT bị từ chối.
8. Benchmark query plan/resource budgets.
9. Deploy và theo dõi permission errors.
10. Ghi nhận thay đổi trong permission manifest/IaC.

Không sửa quyền production bằng thao tác thủ công rồi quên đưa vào source-controlled migrations.

## 28. Kiểm thử theo effective login, không theo tên role

Một test tốt phải chứng minh **tài khoản dịch vụ thật sự được phép đúng các truy vấn cần và bị từ chối các quyền không cần**.

### 28.1. Positive tests trước

Ví dụ trên PostgreSQL staging:

```sql
SELECT id, status, created_at
FROM reporting.order_overview
LIMIT 1;
```

Kỳ vọng: đăng nhập thành công, schema/view accessible và query chạy dù bảng có thể trống.

Nếu account không thể connect hoặc schema/view không tồn tại, negative tests “đều lỗi” không chứng minh least privilege.

### 28.2. Negative tests trên sandbox/test DB

Kiểm tra:
- SELECT bảng secret/private ngoài phạm vi bị từ chối.
- INSERT/UPDATE/DELETE trên business table bị từ chối.
- CREATE/ALTER/DROP bị từ chối.
- Không chuyển sang writer/admin role.
- Không có EXECUTE trên routine side effects ngoài policy.
- Không có đặc quyền file/extension/server không cần.
- Tenant isolation và RLS không bị bypass.
- Quyền không đổi sau reconnect/failover.

**Không chạy thử các câu lệnh phá hủy trên production.** Nếu cấu hình sai và query bất ngờ thành công, kết quả có thể làm thay đổi dữ liệu thật.

### 28.3. Lỗi “view không updateable” không chứng minh permission

Một phép `UPDATE` trên view không updateable có thể bị từ chối do **view semantics**, dù account vẫn có quyền `UPDATE` trên bảng khác. Cần kiểm tra **privilege graph** và DML trên representative business objects ở môi trường test.

## 29. Python pytest: xác minh quyền đọc và quyền bị từ chối

Ví dụ sau dùng `psycopg` trên test PostgreSQL. Schema test gồm view `reporting.order_overview` và bảng `app.private_keys` mà account báo cáo không được đọc.

```python
import os
import pytest
import psycopg
from psycopg import errors

@pytest.fixture
def read_conn():
    with psycopg.connect(
        os.environ["TEST_REPORTING_READ_DSN"]
    ) as conn:
        yield conn

def test_can_read_approved_view(read_conn):
    with read_conn.cursor() as cur:
        cur.execute(
            "SELECT id, status FROM reporting.order_overview LIMIT 1"
        )
        cur.fetchall()

def test_cannot_read_private_table(read_conn):
    with read_conn.cursor() as cur:
        with pytest.raises(errors.InsufficientPrivilege):
            cur.execute(
                "SELECT id FROM app.private_keys LIMIT 1"
            )
    read_conn.rollback()

def test_cannot_update_business_table(read_conn):
    with read_conn.cursor() as cur:
        with pytest.raises(errors.InsufficientPrivilege):
            cur.execute(
                "UPDATE app.orders SET status = %s WHERE id = %s",
                ("PAID", "00000000-0000-0000-0000-000000000000"),
            )
    read_conn.rollback()
```

**Điều kiện quan trọng:**
- Chỉ chạy trên **database test** có dữ liệu giả và quyền thực tế tương đương production.
- Nếu object không tồn tại, lỗi `UndefinedTable` khác `InsufficientPrivilege`; test phải fail, không được “pass vì có lỗi”.
- Sau một lỗi statement, PostgreSQL transaction có thể cần rollback.
- Nếu test update bất ngờ chạy vì account được cấp quyền quá rộng, nó có thể sửa dữ liệu trong sandbox — không thử trên production.
- Nếu RLS ẩn rows thay vì raise lỗi, assert **không trả dữ liệu trái quyền** theo policy, không đòi mọi unauthorized read thành SQLSTATE 42501.
- DDL/role changes nên kiểm tra kết hợp grants/catalog và sandbox tests, không phá schema thật.

### 29.1. Kiểm tra SQLSTATE và identity

PostgreSQL error `42501` là `insufficient_privilege` cho nhiều trường hợp. Dùng exception class/SQLSTATE phù hợp thay vì so khớp error message phụ thuộc locale.

Để nhận biết login/session context:

```sql
SELECT current_user, session_user, current_database();
```

Các giá trị này không tự liệt kê hết effective grants. Với role switching, `current_user` và `session_user` có thể khác. Kiểm tra đúng query session/runtime, không lộ thông tin internal identity ra API công khai.

## 30. Read/write pool: kiểm soát fallback và chia sẻ process

Ví dụ các secret/config keys:

```text
REPORTING_READ_DSN -> svc_reporting  -> SELECT approved views
ORDER_WRITE_DSN    -> svc_orders     -> bounded DML
MIGRATION_DSN      -> migration_job  -> schema DDL only when deployed
```

Một read endpoint không nên tự fallback sang write connection khi read pool hết capacity, vì điều đó **thay đổi permission boundary** trong lúc lỗi.

### 30.1. Nếu process giữ cả read và write credentials

Một service có hai pools vẫn có write credential trong cùng process. SQL injection trong **một read connection** bị giới hạn bởi read role, nhưng **arbitrary code execution** trong process có thể truy cập writer secret. Hai mối đe dọa khác nhau.

Nếu muốn blast radius thấp hơn, tách service hoặc process để reporting component không nhận write credential từ đầu.

### 30.2. Fail-closed khi identity không đúng

Có thể kiểm tra khi khởi tạo read pool:
- Kết nối dùng đúng service login.
- Positive SELECT test thành công.
- Writer/admin memberships không xuất hiện.
- Không có RLS bypass.
- Endpoint chỉ lấy connection từ read pool.
- Session state được reset khi trả connection.

Nếu mismatch, dừng pool hoặc service thay vì tiếp tục với credential đặc quyền rộng. Vẫn phải audit định kỳ vì quyền có thể thay đổi sau startup.

## 31. Monitoring, audit và cảnh báo

| Chỉ số | Giá trị quan sát | Lưu ý |
| --- | --- | --- |
| Permission denied count | Phát hiện thao tác ngoài scope | Có thể là migration lỗi hoặc abuse |
| Query p95/p99 latency | Phát hiện SELECT nặng | Chưa đủ chứng minh injection |
| Statement timeout count | Query vượt resource budget | Cần phân biệt truy vấn hợp lệ |
| Rows/bytes returned | Phát hiện export bất thường | Không log dữ liệu thô |
| Connections by role/pool | Phát hiện pool pressure | Xác minh principal runtime |
| Role membership/grant changes | Nhận biết privilege drift | Có change approval |
| Sensitive view/table access | Quan sát vượt phạm vi | Tùy audit capability |
| Tenant authz failures | Phát hiện cross-tenant attempts | Không lộ PII |
| Replica lag/failover | Bảo đảm routing/consistency | Không tự thay role |
| Function EXECUTE usage | Review special capabilities | Không log raw secrets |

Logging an toàn nên ghi:
- Correlation/request ID.
- Operation name.
- DB login/role identifier không chứa secret.
- SQL template fingerprint.
- Query duration và row count.
- Error class/SQLSTATE.
- Tenant/principal ID theo policy.
- Event cấp/revoke quyền.

**Không log password, DSN chứa credentials, raw SQL parameters nhạy cảm hoặc toàn bộ report data.**

## 32. Incident response khi SQL injection nằm trên read role

Nếu phát hiện injectable query ở báo cáo:

1. Khoanh vùng endpoint/query và khoảng thời gian.
2. Fix SQL construction bằng parameterization/identifier allowlist.
3. Kiểm tra login role/role inheritance/PUBLIC grants/ownership.
4. Xác định tables/views/columns có thể đọc.
5. Đánh giá confidential data exposure và cross-tenant leakage.
6. Kiểm tra functions/routines/side effects và extra capabilities.
7. Kiểm tra statement latency, CPU, locks và query volume.
8. Rotate secret nếu có nguy cơ lộ credential.
9. Chạy tests cho read-only permissions, authorization và injection regression.
10. Ghi nhận timeline, dữ liệu ảnh hưởng, root cause và remedial controls.

Không kết luận **“không bị ảnh hưởng vì không có quyền UPDATE”**. Một SQL injection trên `SELECT` vẫn có thể tác động confidentiality/availability.

## 33. Case study: báo cáo đơn hàng đa tenant

Một hệ thống có:
- Tenant A và B.
- Reporting API đọc đơn hàng.
- Order API tạo/cập nhật đơn.
- Migration job quản lý schema.

### 33.1. Thiết kế yếu

```text
web-service
  └─ DATABASE_URL trỏ tới account gần như admin
       ├─ GET /reports
       ├─ POST /orders
       └─ PATCH /orders/:id
```

Trong `GET /reports`, một developer dùng raw request filter để ghép SQL. Đây là **SQL injection** và việc dùng admin account làm hậu quả nghiêm trọng hơn.

### 33.2. Thiết kế mục tiêu

```mermaid
flowchart TD
    A["User request"] --> B["Authn + tenant resolution"]
    B --> C{"Operation?"}
    C -->|"Report"| D["Reporting API"]
    C -->|"Order update"| E["Write API"]
    D --> F["Read pool: svc_reporting"]
    E --> G["Write pool: svc_orders"]
    F --> H["Scoped SELECT view + authz/RLS"]
    G --> I["Bounded DML privileges"]
    J["Migration runner"] --> K["Schema owner (DDL)"]
    L["Prepared SQL + query budgets"] --> D
    L --> E
```

Nguyên tắc:
- Read credentials chỉ có `SELECT` approved view.
- Write credentials không có quyền DDL/admin.
- Migration credentials không được cấp cho web runtime.
- SQL values dùng bind parameters.
- Dynamic sort field/direction có allowlist.
- Tenant ID được lấy từ principal trusted.
- RLS nếu dùng phải kiểm tra owner/bypass và session context.
- Statement timeout, pagination, result limits.
- Không expose PII columns không cần.
- Pool role identity, permission drift và failover được giám sát.

### 33.3. Repository minh họa

```python
from uuid import UUID

class OrderReportingRepository:
    def __init__(self, read_pool):
        self.read_pool = read_pool

    def find_visible_order(self, principal, order_id_text):
        order_id = UUID(order_id_text)
        tenant_id = principal.verified_tenant_id

        # Principal/tenant phải được xác thực trước khi gọi.
        if not principal.may_read_orders:
            raise PermissionError("Order read denied")

        with self.read_pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, status
                    FROM reporting.order_overview
                    WHERE id = %s AND tenant_id = %s
                    """,
                    (order_id, tenant_id),
                )
                return cur.fetchone()
```

**Caveats:**
- `verified_tenant_id` và `may_read_orders` là thuộc tính của **trusted server principal**, không được nhận thẳng từ JSON request.
- Policy thực tế có thể cần kiểm tra quyền **từng order** và state, không chỉ role chung.
- View phải có `tenant_id` để filter; API response không nhất thiết expose cột này.
- Query có bind parameters nhưng **không tự chống arbitrary SELECT** nếu code path khác vẫn injectable.
- Read pool phải được gắn với đúng DB login; kiểm tra bằng integration tests.
- RLS giúp củng cố nếu threat model cần chống query filter bị thay.

### 33.4. Kiểm thử case study

1. Reporting SELECT view hợp lệ.
2. Reporting không SELECT secret table.
3. Reporting không INSERT/UPDATE/DELETE business tables.
4. Không có quyền DDL/role switching.
5. Tenant A không đọc được order của B.
6. Dynamic sorting chỉ từ allowlist.
7. Không rò PII columns khi view thay đổi.
8. Query limits hoạt động.
9. Credentials rotation và failover giữ đúng read role.
10. Nested functions/views không tạo privilege escalation.

## 34. Những hiểu lầm thường gặp

**“Tên user là readonly thì chắc chắn chỉ đọc.”** — Không đúng. Effective privilege graph và role membership mới quyết định.

**“Bỏ UPDATE là hết SQL injection.”** — Không đúng. Injection vẫn có thể đọc dữ liệu trái quyền hoặc gây DoS.

**“Read-only transaction thay DB user grants.”** — Không đúng. Transaction mode khác authorization.

**“Read replica thay read-only account.”** — Không đúng. Replica/topology khác principal privileges.

**“SELECT toàn schema là least privilege.”** — Chỉ phù hợp nếu toàn bộ schema đã được thiết kế theo đúng data classification; không nên mặc định.

**“View luôn chạy với quyền caller.”** — Phụ thuộc owner/definer/invoker và DB/version.

**“RLS luôn cưỡng chế cho cả admin/table owner.”** — Không đúng trên nhiều cấu hình; review bypass/owner semantics.

**“Custom session tenant ID không thể bị giả mạo.”** — Không đúng nếu SQL caller có thể set biến đó.

**“SELECT không bao giờ gây side effect.”** — Function/extension capabilities và resource consumption cần review.

**“REVOKE trên login là đủ.”** — Không nếu role khác/PUBLIC/ownership vẫn cấp quyền.

**“Không có DML thì account không thể tạo object tạm.”** — Không tự đúng, cần xem quyền TEMP/CREATE theo DB.

**“Test UPDATE một non-updatable view bị lỗi nghĩa là role chỉ đọc.”** — Không chứng minh quyền trên các objects khác.

**“SQLite có READONLY user và GRANT như PostgreSQL.”** — Không đúng; dùng OS/connection-level controls.

**“DB permission denied là một SQL injection fix.”** — Không đúng; query construction vẫn phải sửa.

## 35. Checklist review: read-only account

1. Workload chỉ cần những queries/objects nào?
2. Runtime DB engine/version là gì?
3. Login/role thực tế được dùng ở production là ai?
4. Login có trực tiếp/inherited/PUBLIC grants nào?
5. Có SUPERUSER/admin/BYPASSRLS/ownership không cần không?
6. CONNECT/USAGE/SELECT đã scope đúng database/schema/view/table?
7. Có SELECT trên secret tables/PII columns ngoài mục đích không?
8. View owner/definer/invoker và RLS semantics đã review chưa?
9. Functions/routines nào được EXECUTE?
10. Có quyền tạo objects, file/network/extension/admin capabilities không?
11. Có thể chuyển sang writer/admin role không?
12. Default privileges có mở rộng quyền khi tạo bảng mới không?
13. SQL values đã parameterized?
14. Dynamic identifiers/sort đã allowlist?
15. Tenant ID có đến từ trusted principal không?
16. RLS có bypass hoặc writable tenant-context risk không?
17. Authorization xét subject/action/resource/tenant?
18. Read/write/migration credentials và pools đã tách?
19. Reporting process có cần giữ write secret không?
20. Secrets được lưu/rotate/TLS/network policy đúng chưa?
21. Có fail-closed nếu role/failover/pool mismatch?
22. Statement timeout, result/page, connection/rate limits đã có?
23. Transaction/session state có được reset?
24. Positive SELECT test chạy bằng login thật?
25. Negative tests với sensitive SELECT, DML/DDL/EXECUTE được chạy trên sandbox?
26. Cross-tenant tests có kiểm tra data leakage không?
27. Permission manifest/grant drift được audit định kỳ?
28. Logs có tránh raw credentials/PII?
29. Có incident plan cho injection dù chỉ đọc?
30. Khi nâng DB version/schema, có regression tests?

Không kết luận “an toàn” chỉ vì ứng dụng kết nối bằng một user có tên `readonly`. **Phải chứng minh account có thể làm những gì và bị từ chối những gì**.

## 36. Câu hỏi tự đánh giá

1. Read-only account và read-only transaction khác nhau thế nào?
2. Vì sao read replica không thay DB privilege scoping?
3. Nếu account có SELECT trên secret table, rủi ro injection nào vẫn còn?
4. Vì sao SQL parameterization vẫn bắt buộc khi account chỉ đọc?
5. Role inheritance và PUBLIC ảnh hưởng quyền thực tế ra sao?
6. `GRANT CONNECT` có cho quyền đọc mọi bảng không?
7. Vì sao `SELECT ON ALL TABLES` có thể quá rộng?
8. PostgreSQL default privileges áp cho objects hiện có hay tương lai?
9. Vì sao stored function EXECUTE cần review?
10. `SECURITY DEFINER` có thể đổi quyền thực thi thế nào?
11. Tại sao view owner semantics ảnh hưởng RLS?
12. RLS có thay object-level `SELECT` không?
13. Vì sao writable tenant session variable không tự là trusted principal?
14. Vì sao nên phân read và write pools/credentials?
15. Trong cùng process có cả hai secrets, isolation đã đầy đủ chưa?
16. SQL Server `db_datareader` có thể quá rộng khi nào?
17. MySQL active/default roles cần test ra sao?
18. SQLite có GRANT theo DB user không?
19. `SELECT` có thể ảnh hưởng availability bằng những cách nào?
20. Statement timeout khác HTTP timeout ra sao?
21. Có nên kiểm thử DELETE/DROP trên production không?
22. Vì sao negative tests cần có positive SELECT test?
23. Lỗi “view không updateable” có đủ để chứng minh deny DML không?
24. Có thể phát hiện privilege drift qua những chỉ số gì?
25. Khi role được thêm vào group writer, test nào phát hiện?
26. Một báo cáo tổng hợp có thể vẫn làm lộ data cá nhân không?
27. Khi xảy ra SQL injection chỉ đọc, phải kiểm tra confidentiality thế nào?
28. Những đảm bảo nào còn thiếu khi DB role đã least privilege?

## 37. Tổng kết

**Read-only account** là kiểm soát **least privilege tại database layer**, nhằm giới hạn một workload đọc dữ liệu vào những quyền cần thiết và ngăn nó có các quyền ghi/quản trị không liên quan. Giá trị quan trọng nhất là **giảm blast radius**, đặc biệt đối với toàn vẹn dữ liệu khi một lỗi SQL injection hoặc lập trình vẫn tồn tại.

Tuy nhiên, nó **không ngăn SQL injection, không bảo vệ mọi dữ liệu mà account được SELECT, không thay resource/tenant authorization và không loại bỏ query DoS**. Cần kiểm soát cả roles inherited/PUBLIC, owner/definer functions, view semantics, RLS bypass, pool session state và special capabilities.

Để triển khai:
- Dùng **prepared statements** cho values và allowlist cho dynamic SQL identifiers.
- Cấp **SELECT theo object/view/column** được phân loại thay vì toàn database.
- Tách **read, write và migration credentials**.
- Đặt **tenant/resource authorization** và RLS đúng threat model.
- Giới hạn **query duration, result size, concurrency, pagination**.
- Kiểm thử bằng **service login thật**, gồm positive SELECT và negative permissions trong sandbox.
- Audit grants, secrets, migrations, failover và permission drift liên tục theo quy trình.

Câu hỏi quan trọng nhất khi code review: **“Nếu một request vẫn tìm được đường thực thi SQL không mong muốn, database principal ấy có thể đọc những dữ liệu nào, gọi những routines nào, thay đổi những đối tượng nào — và chúng ta đã kiểm chứng rằng mọi khả năng ngoài nhu cầu nghiệp vụ đều bị DB từ chối chưa?”**


