# Parameter group, charset, collation và múi giờ dữ liệu trên Alibaba Cloud RDS

> **Chương:** Cơ sở dữ liệu quan hệ  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Phạm vi:** Cấu hình và vận hành cơ sở dữ liệu quan hệ cho Java/Spring Boot trên Alibaba Cloud, chủ yếu lấy **ApsaraDB RDS for MySQL** làm ví dụ; đồng thời phân biệt một số điểm của **RDS for PostgreSQL**. Nội dung gắn với ECS/ACK/SAE, VPC, RAM, backup/HA, giám sát và kiểm soát chi phí.

## 1. Tình huống mở đầu: ứng dụng chạy được nhưng dữ liệu sai

Một hệ thống `order-service` dùng Spring Boot, RDS và OSS được triển khai ở môi trường staging và production. Sau một đợt nâng cấp:

- Người dùng nhập tên `Nguyễn Thị Hòa`, nhưng trong database xuất hiện ký tự `?` hoặc chuỗi `Nguyá»…`.
- Hai tài khoản `Minh` và `minh` không thể cùng tồn tại dù ở staging từng tạo được.
- Một hóa đơn có ngày lập `2026-11-29 09:00` hiển thị thành `16:00` ở giao diện.
- Ứng dụng đăng nhập được nhưng connection pool thường xuyên timeout, trong khi CPU database chưa cao.
- Người vận hành đổi tham số RDS bằng Console; một số kết nối đang mở lại cho thấy giá trị cũ.
- Sau failover/khôi phục vào instance khác, cách so sánh chuỗi hoặc hiển thị ngày giờ không còn giống trước.

Những vấn đề trên thường liên quan tới **nhiều lớp cấu hình**: parameter của engine, charset, collation, time zone, session driver, định dạng dữ liệu ứng dụng và quy trình thay đổi.

**Mục tiêu học tập:**

1. Phân biệt cấu hình engine/instance, parameter template/group, session variables, database/table/column defaults và client configuration.
2. Đọc, đánh giá và thay đổi tham số RDS có kiểm soát, biết rủi ro dynamic/static/restart/failover.
3. Thiết kế Unicode cho tên người Việt, emoji và dữ liệu đa ngôn ngữ bằng `utf8mb4` khi dùng MySQL tương thích.
4. Hiểu collation ảnh hưởng **so sánh, sắp xếp, lọc, GROUP BY, DISTINCT, UNIQUE và index**.
5. Phân biệt **thời điểm tuyệt đối (instant)**, **thời gian địa phương (local date-time)** và **múi giờ (time zone)**; chọn MySQL `TIMESTAMP`/`DATETIME` hoặc PostgreSQL `timestamptz` phù hợp.
6. Cấu hình Spring Boot/JDBC/Hibernate để tránh dịch chuyển giờ và mất dữ liệu Unicode.
7. Lập kế hoạch migration, backup, preflight, canary, rollback và kiểm thử trước/sau thay đổi.
8. Giám sát tác động tới query latency, locking, replication, capacity, chi phí và an toàn dữ liệu.

**Lưu ý:** Alibaba Cloud có nhiều engine, phiên bản, edition và Region. Tên tính năng giao diện (ví dụ **parameter settings**, **parameter templates**), tham số cho phép sửa, cách áp dụng, trạng thái pending, quyền, giới hạn và thời gian tác động có thể khác. Các ví dụ SQL được ghi rõ engine/version; không tự áp lên PostgreSQL hoặc MySQL phiên bản khác nếu chưa kiểm chứng.

## 2. Bốn lớp cấu hình cần tách biệt

Không nên gọi tất cả vấn đề về encoding/time zone là “tham số của RDS”. Hãy phân tầng:

| Lớp | Phạm vi | Ví dụ | Điều cần nhớ |
| --- | --- | --- | --- |
| **RDS instance / database engine** | Một instance hoặc nhóm đối tượng theo tính năng sản phẩm | `character_set_server`, `collation_server`, `max_connections`, `time_zone` | Có thể chịu cơ chế apply/restart riêng |
| **Database, table, column** | Default/schema và cột cụ thể | `CHARACTER SET utf8mb4`, `COLLATE utf8mb4_...` | Default mới không tự đổi mọi dữ liệu cũ |
| **Connection/session** | Từng JDBC connection | `@@session.time_zone`, `character_set_connection` | Connection pool có thể giữ trạng thái cũ |
| **Ứng dụng / API / UI** | Java types, serialization, validation, business rule | `Instant`, `LocalDateTime`, ISO 8601, timezone người dùng | Có thể biến đổi dữ liệu sai ngay cả khi DB đúng |

```mermaid
flowchart TD
    RDS["RDS engine/instance parameters"] --> DB["Database/schema defaults"]
    DB --> TABLE["Table and column metadata"]
    APP["Spring Boot Java types"] --> JDBC["JDBC driver + HikariCP session"]
    JDBC --> DB
    TABLE --> QUERY["Query compare / order / time values"]
    QUERY --> API["JSON API"]
    API --> UI["User timezone / locale"]
```

Ví dụ: thay `collation_server` có thể chỉ tác động **mặc định khi tạo object mới** hoặc một phần hành vi theo engine; nó không nhất thiết đổi collation hiện có của hàng trăm cột. Đổi `@@global.time_zone` cũng không đảm bảo mọi session trong connection pool đang sống nhận giá trị mới.

**Quy tắc vận hành:** luôn ghi rõ *tham số nào, phạm vi nào, engine version nào, thời điểm có hiệu lực nào, cách xác minh nào*.

## 3. Parameter group trong ngữ cảnh Alibaba Cloud RDS

Trong một số hệ sinh thái cloud, “parameter group” là bộ tham số gắn với DB instance. Trên Alibaba Cloud RDS, tài liệu và Console có thể dùng khái niệm **parameter configuration/settings** và **parameter template** (mẫu tham số); tên thao tác và khả năng áp mẫu thay đổi theo engine/version.

Không giả định Alibaba Cloud RDS cung cấp một đối tượng có toàn bộ hành vi giống “DB parameter group” của cloud provider khác. Cần phân biệt:

- **Default parameters:** giá trị mặc định do phiên bản engine/edition xác định.
- **Current/modified parameters:** giá trị đã đặt cho instance.
- **Parameter template** khi được hỗ trợ: nhóm thiết lập có thể dùng để tiêu chuẩn hóa nhiều instance theo cách thức mà dịch vụ cho phép.
- **Pending effective changes:** cấu hình đã lưu nhưng chưa thực sự có hiệu lực, có thể cần restart hoặc maintenance event.
- **Runtime variables:** giá trị engine trả về qua SQL, có thể khác kỳ vọng nếu session override hoặc chưa áp dụng.

### 3.1. Ví dụ danh mục tham số MySQL

| Tham số/nhóm | Vai trò | Rủi ro khi thay |
| --- | --- | --- |
| `character_set_server` | Charset mặc định engine cho đối tượng mới trong phạm vi được áp dụng | Không tự chuyển dữ liệu cũ; có thể lệch schema |
| `collation_server` | Collation mặc định cấp server | So sánh/DDL có thể khác giữa object và connection |
| `time_zone` | Time zone của server/session theo cách engine áp dụng | Hiển thị/ghi `TIMESTAMP` và hàm ngày giờ |
| `sql_mode` | Quy tắc chấp nhận và chuyển đổi dữ liệu SQL | Insert lỗi mới hoặc dữ liệu cũ không còn hợp lệ |
| `max_connections` | Số connection tối đa, theo hạn mức engine | Tăng connections chưa chắc tăng throughput |
| `wait_timeout` | Timeout idle session | HikariCP connections bị đóng nếu không cấu hình phù hợp |
| `max_allowed_packet` | Kích thước packet được hỗ trợ | Upload BLOB/SQL lớn lỗi; tăng quá mức có tác động memory |
| `innodb_*` | Bộ đệm, flushing, logging, durability... | Tác động performance/durability, không nên sửa thiếu căn cứ |

Danh sách là **ví dụ các biến của MySQL**, không cam kết mọi biến có thể chỉnh trong Alibaba Cloud RDS hoặc cùng cơ chế hiệu lực. Một số giá trị bị khóa/giới hạn bởi engine version, instance specification và nền tảng quản lý.

### 3.2. Dynamic, static và cơ chế apply

Khái niệm vận hành:

- **Dynamic:** tham số có thể áp dụng trong lúc engine đang chạy nếu dịch vụ và engine cho phép; có thể chỉ ảnh hưởng new sessions.
- **Static/restart-required:** cần restart engine/instance hoặc maintenance operation mới có hiệu lực.
- **Read-only/managed:** người dùng không được phép đổi trên managed instance.
- **Session-settable:** có thể `SET SESSION` với đủ quyền hoặc theo thiết kế, dù global parameter không sửa được.

**Không suy cơ chế apply chỉ từ tên tham số.** Xem Alibaba Cloud RDS Console/OpenAPI cho *effective time*, *restart requirement*, *parameter range* và *engine version*. Lên maintenance window nếu thay đổi có nguy cơ reset connections hoặc gây failover.

### 3.3. Parameter template và cấu hình chuẩn

Một thiết kế quản trị có thể duy trì:

```text
rds-mysql-prod-baseline/
  engine: MySQL
  major_version: approved_version
  charset_server: utf8mb4
  collation_server: approved_collation
  time_zone_policy: UTC
  sql_mode: reviewed_strict_mode
  change_ticket: CHG-2026-001
  owner: database-platform
```

Đây là **mẫu tài liệu nội bộ**, không phải cú pháp parameter template API. Nếu dịch vụ có khả năng tạo/apply templates, chuyển các mục hợp lệ vào tính năng thực tế. Không đưa một template vào hai engine major version nếu có tham số hoặc giá trị không tương thích.

## 4. Quy tắc ưu tiên: default server, session và schema

### 4.1. Kế thừa charset/collation của object MySQL

Khái niệm kế thừa thường gặp:

```text
Server defaults
  └── CREATE DATABASE ... [CHARACTER SET ... COLLATE ...]
         └── CREATE TABLE ... [DEFAULT CHARSET ... COLLATE ...]
                └── column VARCHAR/TEXT ... [CHARACTER SET ... COLLATE ...]
```

Một cột có khai báo charset/collation riêng có thể khác defaults của table. Khi tạo database/table mới mà không khai báo, engine dùng giá trị mặc định phù hợp. **Sau khi object tồn tại, thay default của cấp cha không tự động convert dữ liệu/cột cũ.**

Đặc biệt, MySQL có logic chọn default collation cho charset theo version, nên không đoán table collation chỉ từ cấu hình global.

### 4.2. Session variables trong connection pool

JDBC connection `A` có thể được tạo trước khi người vận hành đổi global time zone. Connection `B` tạo sau khi đổi. Kết quả `@@session.time_zone` có thể khác. Với pool như HikariCP:

- Xác định driver handshake và init SQL nếu dùng.
- Không `SET time_zone` tùy tiện trong một request rồi trả connection về pool mà không reset.
- Đọc runtime session từ **connection thực đang được dùng**.
- Khi cần bảo đảm chính sách đồng nhất, lên kế hoạch quay vòng/recreate connections sau thay đổi phù hợp.
- Kiểm tra transaction boundaries, reconnect behavior, HA failover và connection initialization.

### 4.3. Tham số nào có tác động tới dữ liệu hiện có?

| Thay đổi | Dữ liệu cũ tự được chuyển? | Công việc cần xem |
| --- | --- | --- |
| `character_set_server` | Thường không | Schema/table/column hiện hữu, client encoding |
| `collation_server` | Thường không | Collation từng column, index/uniqueness |
| Default của database | Không tự sửa cột đang tồn tại | DDL cho table/column nếu muốn chuẩn hóa |
| `@@session.time_zone` | Không rewrite instant đã lưu | Hiển thị và diễn giải insert/read timestamp |
| `sql_mode` | Không sửa giá trị cũ | DML/DDL bắt đầu bị reject hoặc chuyển đổi khác |
| `wait_timeout` | Không “fix” pool code | MaxLifetime, idle timeout, reconnect |
| Collation column qua `ALTER` | Có thể rebuild/đổi phép so sánh/index | Duplicate keys, locks, cost và rollback |

## 5. Quy trình thay đổi parameter an toàn trên RDS

Một thay đổi nhỏ vẫn có thể ảnh hưởng toàn bộ workload Spring Boot.

1. **Inventory:** ghi engine, major/minor version, Region, HA topology, read replicas và trạng thái backup.
2. **Baseline:** chụp giá trị parameter/template hiện tại, runtime `SHOW VARIABLES`, session JDBC, CPU/IOPS/latency/connections.
3. **Impact review:** xác định tham số dynamic/static, cần restart không, đối tượng nào bị ảnh hưởng, giá trị hợp lệ.
4. **Risk assessment:** kết nối đang hoạt động, transaction dài, background jobs, replication delay và maintenance window.
5. **Staging test:** clone/sandbox tương đương, lưu ý dữ liệu test không dùng PII thật khi chưa được phép.
6. **Backup/restore:** xác minh backup và phương án phục hồi, không chỉ thấy snapshot “thành công”.
7. **Approval:** người sở hữu dữ liệu, DBA/SRE và ứng dụng xác nhận thay đổi.
8. **Apply có kiểm soát:** qua Console/API/IaC/parameter template được hỗ trợ.
9. **Verify:** kiểm tra cả trạng thái RDS và runtime queries ở new/existing sessions.
10. **Observe:** 5xx, pool timeouts, slow SQL, replication, lock waits, data correctness, clock behavior.
11. **Rollback:** nếu cấu hình có thể đảo ngược thì trả về baseline và kiểm tra; nếu DDL chuyển đổi dữ liệu, rollback có thể cần restore/migration ngược có thiết kế.
12. **Audit:** lưu ticket, thời điểm UTC, người duyệt, giá trị trước/sau và bằng chứng test.

Không đồng thời thay engine version, instance type, charset, collation, timezone và JDBC driver trong một release nếu có thể tách: khi có sự cố, rất khó xác định nguyên nhân.

## 6. Charset là gì, khác collation ra sao?

**Character set (charset)** quyết định tập ký tự và cách biểu diễn bằng byte. **Collation** quy định cách hệ quản trị **so sánh và sắp xếp** các chuỗi thuộc charset đó.

Ví dụ:

- `utf8mb4` cho phép biểu diễn Unicode (bao gồm ký tự ngoài BMP như emoji) trong MySQL.
- Collation `utf8mb4_0900_ai_ci` (MySQL 8.0 hỗ trợ) sử dụng quy tắc so sánh không phân biệt dấu và không phân biệt hoa/thường theo semantics của nó.
- Collation kiểu `utf8mb4_bin` so sánh theo quy tắc nhị phân của collation đó; muốn so sánh **byte tuyệt đối** cần đánh giá kiểu binary/VARBINARY/BINARY hoặc hàm phù hợp, không đồng nhất mọi collation `_bin` với so sánh byte trực tiếp.

| Thành phần | Quyết định | Ví dụ ảnh hưởng |
| --- | --- | --- |
| Charset | Lưu được ký tự nào/cách encode | `😊` không lưu được trong một số charset cũ |
| Collation | Hai chuỗi có được coi bằng nhau, xếp thứ tự thế nào | `Hoa` và `Hòa` có thể bằng nhau ở collation accent-insensitive |
| Normalization | Dạng code points của Unicode | `é` composed và decomposed có thể khác byte |
| Application validation | Quy tắc username, locale, business identifiers | Email/username uniqueness, tìm kiếm không dấu |
| Binary comparison | Byte string có trùng tuyệt đối không | Hash/token/opaque identifier |

**Đừng nhầm collation và full-text search.** Collation điều khiển so sánh/sắp xếp SQL trong nhiều biểu thức, không tự cung cấp stemming, Vietnamese tokenization hoặc một search engine đầy đủ.

## 7. Vì sao MySQL thường chọn `utf8mb4`?

### 7.1. `utf8` trong MySQL không phải lúc nào cũng là UTF-8 đầy đủ

Ở các phiên bản MySQL liên quan, tên `utf8` lịch sử thường là alias của `utf8mb3` (biểu diễn tối đa 3 byte cho một ký tự Unicode), không thể chứa các ký tự 4 byte như nhiều emoji. Để bảo đảm Unicode đầy đủ, ưu tiên khai báo rõ **`utf8mb4`** trong MySQL khi version và workload tương thích.

```text
Data examples:
  Vietnamese: "Nguyễn Thị Hòa"
  Emoji:      "Đơn hàng đã giao ✅"
  Mixed:      "Sản phẩm số 2 — 新品"
```

**Lưu ý:** chỉ nói charset server đúng là chưa đủ. Cần kiểm tra charset column, table, connection/session, driver, API input/output, log và các hệ thống downstream.

### 7.2. Đơn vị ký tự và byte

```sql
-- MySQL; chạy trên database lab được phê duyệt
SELECT
  CHAR_LENGTH(_utf8mb4'Chào 😊') AS character_count,
  LENGTH(_utf8mb4'Chào 😊')      AS byte_count;
```

`CHAR_LENGTH` đếm ký tự theo semantics chuỗi MySQL; `LENGTH` đếm số byte. Một emoji có thể là nhiều code points tùy sequence/combining marks; không giả định một grapheme hiển thị luôn tương đương một ký tự SQL hoặc một ký tự Java.

### 7.3. Lưu ý về VARCHAR và index

`VARCHAR(255)` thường giới hạn theo số ký tự, nhưng bộ nhớ/index có thể bị chi phối bởi số byte thực. Với `utf8mb4`, một ký tự có thể chiếm đến 4 byte; quy tắc giới hạn index key phụ thuộc InnoDB row format/engine version. Khi đổi charset:

- Kiểm tra index key length và quy tắc prefix index.
- Kiểm tra tổng row size, varchar/text columns và generated indexes.
- Không tự rút username xuống 191 ký tự chỉ vì kinh nghiệm MySQL quá cũ; đánh giá đúng engine/version và schema hiện tại.
- Với tên người Việt, kiểm thử dấu, ký tự kết hợp, emoji và sorting thực tế.

## 8. Bộ lệnh chẩn đoán charset/collation MySQL

**Chỉ đọc metadata**, không sửa global parameter:

```sql
SELECT VERSION() AS mysql_version;

SHOW VARIABLES LIKE 'character_set%';
SHOW VARIABLES LIKE 'collation%';

SELECT
  @@character_set_server AS server_charset,
  @@collation_server AS server_collation,
  @@character_set_client AS client_charset,
  @@character_set_connection AS connection_charset,
  @@character_set_results AS results_charset,
  @@collation_connection AS connection_collation;

SELECT
  SCHEMA_NAME,
  DEFAULT_CHARACTER_SET_NAME,
  DEFAULT_COLLATION_NAME
FROM information_schema.SCHEMATA
WHERE SCHEMA_NAME = DATABASE();

SHOW CREATE TABLE customers;
SHOW FULL COLUMNS FROM customers;
```

Bảng `customers` chỉ tồn tại nếu bạn tạo trong lab hoặc có quyền xem schema đó; thay bằng tên table thực tế được phép. Không đăng nhập production bằng admin chỉ để chạy truy vấn kiểm tra.

### 8.1. Liệt kê cột có collation

```sql
SELECT
  TABLE_SCHEMA,
  TABLE_NAME,
  COLUMN_NAME,
  DATA_TYPE,
  CHARACTER_SET_NAME,
  COLLATION_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
  AND CHARACTER_SET_NAME IS NOT NULL
ORDER BY TABLE_NAME, ORDINAL_POSITION;
```

Kết quả giúp tìm cột `latin1`, `utf8mb3` hoặc `utf8mb4` có collation khác baseline. Các cột numeric/datetime không có charset và collation nên sẽ không được liệt kê.

### 8.2. Kiểm tra connection

```sql
SELECT
  @@global.time_zone AS global_timezone,
  @@session.time_zone AS session_timezone,
  @@system_time_zone AS system_timezone,
  NOW(6) AS now_session,
  UTC_TIMESTAMP(6) AS now_utc;
```

`@@global.time_zone` có thể trả `SYSTEM` hoặc một giá trị cấu hình; không nhầm nó với thời điểm UTC thực. `NOW()` theo session time zone, còn `UTC_TIMESTAMP()` trả thời gian UTC theo engine. Cần lưu timestamp truy vấn và danh tính connection khi điều tra.

## 9. Chọn collation theo quy tắc nghiệp vụ

Một số hậu tố thường gặp trong MySQL:

- **`_ci`:** case-insensitive theo quy tắc collation.
- **`_cs`:** case-sensitive theo quy tắc collation.
- **`_ai`:** accent-insensitive.
- **`_as`:** accent-sensitive.
- **`_bin`:** binary-flavored collation theo semantics cụ thể của engine.
- **`0900`:** nhóm collation MySQL 8.0 dựa trên phiên bản Unicode Collation Algorithm tương ứng, **không có sẵn trên MySQL 5.7**.

Một ví dụ MySQL 8.0:

```sql
SELECT
  _utf8mb4'Minh' COLLATE utf8mb4_0900_ai_ci
    = _utf8mb4'minh' COLLATE utf8mb4_0900_ai_ci
      AS equal_ignore_case,

  _utf8mb4'Hoa' COLLATE utf8mb4_0900_ai_ci
    = _utf8mb4'Hòa' COLLATE utf8mb4_0900_ai_ci
      AS equal_ignore_accent;
```

Đây là thử nghiệm semantics **chỉ cho phiên bản hỗ trợ collation**. Không copy `utf8mb4_0900_ai_ci` vào MySQL 5.7 hoặc một engine khác. Nếu doanh nghiệp cần tiếng Việt và nhiều ngôn ngữ, chọn collation sau khi thử đủ từ, chữ hoa, dấu, ký tự kết hợp và phiên bản database thực.

### 9.1. Cái bẫy “không phân biệt dấu” với tên riêng

Một cột `display_name` dùng collation accent-insensitive có thể thuận tiện cho tìm kiếm gần đúng; nhưng một cột `username` dùng UNIQUE trên cùng collation có thể coi `Hoa`, `hoa`, `Hòa` là cùng giá trị.

Đây không chỉ là chuyện “sắp xếp đẹp”. **Collation có thể ảnh hưởng tính duy nhất và tính đúng đắn nghiệp vụ**. Tên hiển thị, mã định danh, username, email, SKU và token có thể cần quy tắc so sánh khác nhau.

### 9.2. Đừng dùng collation DB để tự định nghĩa danh tính

Một số quy tắc danh tính rất đặc thù:

- Email có phần domain thường được chuẩn hóa khác local-part; không tự lower-case toàn bộ mọi địa chỉ và coi luôn hợp lệ.
- Username có thể yêu cầu case-insensitive nhưng accent-sensitive.
- Mã SKU/transaction external ID có thể cần exact match.
- Tên người dùng để hiển thị có thể cần giữ nguyên Unicode và thứ tự sắp xếp theo locale của UI.

**Thiết kế tốt:** tách `display_value` gốc khỏi `normalized_key` do ứng dụng quản lý theo quy tắc được version hóa, nếu business identity cần cách normalize rõ ràng. Collation database vẫn cần thống nhất với UNIQUE/index được chọn.

## 10. Unique index và nguy cơ collision khi đổi collation

Giả sử bảng cũ cho phép hai giá trị `Minh` và `minh` vì collation phân biệt hoa/thường. Khi chuyển sang collation không phân biệt hoa/thường, chúng có thể trở thành **duplicate key** nếu cột có UNIQUE.

### 10.1. Dò va chạm trước migration

Với MySQL 8.0, nếu cột `username` có charset tương thích và collation mục tiêu `utf8mb4_0900_ai_ci`:

```sql
SELECT
  username COLLATE utf8mb4_0900_ai_ci AS normalized_cmp,
  COUNT(*) AS occurrences
FROM users
GROUP BY username COLLATE utf8mb4_0900_ai_ci
HAVING COUNT(*) > 1;
```

`users` là bảng minh họa. Truy vấn cần chạy trên bản sao/lab hoặc trong thời điểm được phép; với bảng lớn có thể tốn CPU và gây scan/sort. Cần kiểm tra cả trailing spaces, Unicode normalization, locale-specific characters và giá trị NULL theo business rule.

### 10.2. Thứ tự thay đổi đúng

1. Chốt collation mục tiêu và tính năng hỗ trợ theo engine.
2. Kiểm tra duplicates theo semantics mục tiêu.
3. Có quyết định nghiệp vụ cho các bản ghi trùng.
4. Chuẩn hóa dữ liệu theo policy và ghi audit mapping ID.
5. Backup và thử DDL trên clone/sandbox có dữ liệu tương đương.
6. Đánh giá tác động tới indexes, query plan và API.
7. Chỉ migrate khi không còn collision chưa xử lý.
8. Chạy lại uniqueness/ordering tests sau thay đổi.

Không `ALTER TABLE` production để “xem có lỗi duplicate không”; lỗi sau nhiều giờ rebuild có thể gây locking, latency và tốn tài nguyên.

## 11. Charset và collation ở cấp database/table/column

Các ví dụ dưới đây dành cho **MySQL 8.0 lab** và cần quyền DDL thích hợp.

### 11.1. Tạo bảng mới với collation khai báo rõ

```sql
CREATE TABLE lab_customers (
  id BIGINT PRIMARY KEY,
  display_name VARCHAR(200) NOT NULL,
  username VARCHAR(100) NOT NULL,
  created_at_utc DATETIME(6) NOT NULL,
  UNIQUE KEY uk_lab_customers_username (username)
)
DEFAULT CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;
```

Bảng sẽ dùng collation mục tiêu cho các cột text không override; điều này kéo theo UNIQUE behavior. Nếu username cần exact comparison, định nghĩa collation riêng cho cột hoặc thiết kế key riêng.

### 11.2. Thay default của database

```sql
-- Ví dụ; thay <lab_database> bằng tên được phê duyệt.
ALTER DATABASE lab_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
```

**Chú ý:** thay default database không convert tự động mọi table/column hiện có. Nó ảnh hưởng default khi tạo object mới theo luật engine. Cần kiểm tra `SHOW CREATE TABLE` và information_schema để biết các column cũ.

### 11.3. Chuyển một table hiện có

```sql
-- Chỉ là minh họa DDL. KHÔNG chạy trên production khi chưa có
-- backup, collision scan, kiểm thử locking/online DDL và rollback.
ALTER TABLE lab_customers
  CONVERT TO CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
```

Một `CONVERT TO CHARACTER SET` có thể rebuild table/index, thay đổi kiểu cột trong một số điều kiện, làm phát sinh lock, IO, replication lag và thậm chí lỗi unique collision. Khả năng online/in-place/instant của DDL phụ thuộc engine/version/operation cụ thể; **không hứa zero-downtime chỉ vì dùng managed RDS**.

### 11.4. Chọn collation ở cột cụ thể

```sql
-- Ví dụ thiết kế cho bảng mới, không bắt buộc collation toàn bảng.
CREATE TABLE lab_identifiers (
  id BIGINT PRIMARY KEY,
  display_name VARCHAR(200)
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci,
  external_code VARCHAR(80)
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_as_cs,
  UNIQUE KEY uk_external_code (external_code)
);
```

`utf8mb4_0900_as_cs` cũng là collation MySQL 8.0, cần kiểm tra danh sách được hỗ trợ và semantics thực. Nếu external code là token yêu cầu **byte-exact**, dùng `VARBINARY`/quy tắc dữ liệu phù hợp, không mặc định accent/case sensitive là byte identity.

## 12. Chẩn đoán lỗi mã hóa và mojibake

Nếu UI hiển thị `Nguyá»…`, có thể dữ liệu UTF-8 bị decode nhầm thành encoding khác **trước khi ghi** hoặc **khi đọc**. Khi bytes đã bị biến đổi sai và ghi thành chuỗi mới, đổi `character_set_server=utf8mb4` sẽ không tự phục hồi tên gốc.

### 12.1. Những điểm có thể gây lỗi

```mermaid
flowchart LR
    Browser["Browser UTF-8 input"] --> API["HTTP request/JSON"]
    API --> Java["Java Unicode String"]
    Java --> Driver["JDBC encoding"]
    Driver --> Session["MySQL session charset"]
    Session --> Column["Column charset/collation"]
    Column --> Read["Read through JDBC"]
    Read --> JSON["JSON response"]
    JSON --> UI["UI rendering"]
```

Bất kỳ điểm nào có thể gây sai nếu decode/encode không đúng, có middleware chuyển mã hoặc dữ liệu đã hỏng từ thời kỳ trước.

### 12.2. Kiểm tra bytes mà không sửa dữ liệu

```sql
SELECT
  id,
  display_name,
  HEX(display_name) AS stored_hex,
  LENGTH(display_name) AS stored_bytes,
  CHAR_LENGTH(display_name) AS sql_characters
FROM lab_customers
WHERE id = 1;
```

So sánh với chuỗi đầu vào chuẩn do Java/HTTP ghi nhận an toàn (không lộ PII ra log chung). HEX giúp điều tra representation nhưng không tự chỉ ra nơi gây hỏng; cần đối chiếu pipeline nhập và phiên bản dữ liệu.

### 12.3. Không sửa mojibake bằng một phép CONVERT hàng loạt vô điều kiện

Có thể có dữ liệu hỏng một lần, hỏng hai lần, và dữ liệu đúng cùng tồn tại. Phương án:

1. Phân loại nguồn và khoảng thời gian hỏng.
2. Lấy sample và xác nhận byte origin hoặc bản backup.
3. Xây công cụ migration idempotent chỉ trên hàng đủ điều kiện.
4. Kiểm tra before/after, checksum và khả năng rollback.
5. Cập nhật bug xử lý encoding tại nguồn rồi mới backfill.

Không đổi column charset/collation chỉ để “chữa hiển thị” khi byte đã sai; rất dễ phá dữ liệu đang đúng.

## 13. Session charset và JDBC driver

MySQL có các biến như:

- `character_set_client`: cách server diễn giải bytes client gửi trong ngữ cảnh text protocol.
- `character_set_connection` và `collation_connection`: xử lý một số biểu thức/string literals.
- `character_set_results`: cách server trả kết quả text.
- Server/database/table/column charset: quy tắc lưu và schema.

Có thể xem:

```sql
SELECT
  @@character_set_client,
  @@character_set_connection,
  @@character_set_results,
  @@collation_connection;
```

Với ứng dụng Java, sử dụng **MySQL Connector/J phiên bản được hỗ trợ**, cấu hình datasource/connection phù hợp và để driver đàm phán Unicode đúng. Không tự chèn `SET NAMES latin1` hoặc sửa session encoding một cách ngẫu nhiên sau khi driver đã kết nối.

### 13.1. Có nên thêm `characterEncoding=UTF-8` vào JDBC URL?

Một số cấu hình Connector/J theo phiên bản có hỗ trợ tham số charset/connection handling khác nhau. Không copy một URL từ Java 8/MySQL 5.7 sang Java 21/MySQL 8.0 mà không kiểm tra Connector/J docs. **Ưu tiên bảo đảm column là utf8mb4, driver hiện đại tương thích và integration tests chứa ký tự 4 byte.**

### 13.2. SQL literal và prepared statement

Luôn dùng prepared statements/bind parameters qua JDBC/JPA; vừa tránh SQL injection, vừa tránh lỗi escape/quoting của Unicode và timestamp. Tránh nối SQL string bằng dữ liệu người dùng.

## 14. Múi giờ: ba loại dữ liệu không được nhầm

**Time zone** không chỉ là “cộng bảy giờ”. Có ít nhất ba loại khái niệm:

1. **Instant:** một thời điểm tuyệt đối trên trục UTC, ví dụ `2026-11-29T02:00:00Z`.
2. **Local date-time:** ngày và giờ theo lịch địa phương **chưa gắn zone/offset**, ví dụ `2026-11-29 09:00`.
3. **Zoned date-time:** local date-time kèm IANA zone, ví dụ `2026-11-29 09:00 Asia/Ho_Chi_Minh`, từ đó xác định instant khi quy tắc zone đủ rõ.

Thêm một loại đặc biệt: **LocalDate** cho ngày sinh, kỳ nghỉ, ngày giao dự kiến theo lịch, không nên tự biến thành instant lúc 00:00 UTC.

### 14.1. Ví dụ 09:00 tại Việt Nam

```text
Local business wall time: 2026-11-29 09:00
Zone:                     Asia/Ho_Chi_Minh
Offset ở thời điểm đó:    +07:00

Instant UTC:              2026-11-29T02:00:00Z
```

Với thị trường có daylight saving time, offset có thể đổi giữa các ngày. Không lưu `UTC+7` làm thay thế IANA zone cho mọi quốc gia. Cũng không giả định một thời gian địa phương luôn chỉ xác định đúng một instant; ở ngày chuyển DST, một local time có thể không tồn tại hoặc xảy ra hai lần.

### 14.2. Lưu gì theo nghiệp vụ?

| Bài toán | Dữ liệu nên giữ | Kiểu Java ví dụ |
| --- | --- | --- |
| Sự kiện “đã thanh toán lúc nào?” | Instant UTC | `Instant` |
| Hết hạn token | Instant UTC | `Instant` |
| Lịch cuộc họp lúc 09:00 Hà Nội | Local date-time + IANA zone | `LocalDateTime` + `ZoneId` |
| Lặp hàng ngày 09:00 theo địa phương | Local time + zone + recurrence rule | `LocalTime` + `ZoneId` |
| Ngày sinh | Local calendar date | `LocalDate` |
| Báo cáo cuối tháng theo thị trường | Time range tính từ zone thị trường rồi chuyển UTC | `ZonedDateTime` → `Instant` |

**Một số hóa đơn có “ngày lập” theo local calendar**, không phải chỉ timestamp; cần ghi rõ quy tắc nghiệp vụ.

## 15. MySQL `TIMESTAMP` và `DATETIME`

Hai kiểu dễ gây nhầm:

| Thuộc tính | MySQL `TIMESTAMP` | MySQL `DATETIME` |
| --- | --- | --- |
| Cách xử lý time zone | MySQL chuyển đổi theo session time zone khi ghi/đọc | Lưu các thành phần ngày/giờ, không tự diễn giải zone |
| Có lưu tên IANA zone? | Không | Không |
| Phù hợp | Instant trong phạm vi biểu diễn khi mapping đúng | Local date-time hoặc UTC-by-convention |
| Range | Bị giới hạn theo engine/version, truyền thống quanh 1970–2038 | Dải lịch lớn hơn trong MySQL |
| Sai lầm thường gặp | Đọc từ session zone khác thấy giờ “đổi” | Tưởng cột tự gắn UTC khi chưa có convention |

**Không coi `DATETIME` tự lưu UTC.** Nó lưu các thành phần thời gian được cung cấp; nếu app ở `Asia/Ho_Chi_Minh` ghi 09:00 mà hệ thống khác đọc là 09:00 UTC, kết quả lệch 7 giờ. Ngược lại, `TIMESTAMP` chuyển đổi dựa trên session time zone, nhưng driver/ORM có thể thêm quy tắc riêng khi mapping Java types.

### 15.1. Kiểm thử bằng hai session time zone

Ví dụ MySQL lab (một connection, thao tác có thứ tự):

```sql
CREATE TABLE lab_time (
  id INT PRIMARY KEY,
  ts_value TIMESTAMP(6) NOT NULL,
  dt_value DATETIME(6) NOT NULL
);

SET SESSION time_zone = '+00:00';

INSERT INTO lab_time(id, ts_value, dt_value)
VALUES (1, '2026-11-29 02:00:00', '2026-11-29 02:00:00');

SELECT id, ts_value, dt_value FROM lab_time;

SET SESSION time_zone = '+07:00';

SELECT id, ts_value, dt_value FROM lab_time;

-- Kết thúc lab nên đưa session về trạng thái ban đầu
-- hoặc đóng connection thay vì trả session đã sửa vào pool.
```

Kỳ vọng: `ts_value` được hiển thị dưới session `+07:00` khoảng `09:00`, còn `dt_value` giữ `02:00`. Điều này minh họa **MySQL session conversion**, không tự chứng minh cách Spring/JDBC serialize ra JSON. Test tiếp qua driver thật.

### 15.2. Giới hạn năm 2038

Với MySQL `TIMESTAMP`, dải thời gian có giới hạn hơn `DATETIME` và truyền thống không phù hợp để lưu các mốc nghiệp vụ xa tương lai (chẳng hạn hết hạn hợp đồng năm 2050) trên nhiều phiên bản. Cần xem **giới hạn chính xác theo engine/version**, chọn `DATETIME(6)` hoặc kiểu phù hợp với quy ước UTC khi lưu instant xa hơn dải của `TIMESTAMP`.

### 15.3. Độ chính xác fractional seconds

`TIMESTAMP(6)` và `DATETIME(6)` lưu phần microsecond theo MySQL. Java `Instant` có thể biểu diễn nanosecond; nếu lưu qua column chỉ đến microsecond, giá trị trả về có thể khác phần nanos. Test round-trip và không so sánh nanosecond tuyệt đối nếu database đã làm tròn/truncate theo driver/engine.

## 16. RDS MySQL time zone: server, global, session

Chạy:

```sql
SELECT
  @@global.time_zone AS global_tz,
  @@session.time_zone AS session_tz,
  @@system_time_zone AS system_tz,
  NOW(6) AS now_session,
  UTC_TIMESTAMP(6) AS now_utc;
```

- `@@global.time_zone` là giá trị mặc định liên quan tới new sessions tùy cơ chế engine.
- `@@session.time_zone` là giá trị của connection hiện tại.
- `@@system_time_zone` phản ánh system time zone theo engine, không phải nhất thiết business time zone.
- `NOW()` hiển thị theo session.
- `UTC_TIMESTAMP()` sử dụng UTC.

**Chính sách khuyến nghị cho nhiều hệ thống phân tán:** thống nhất dùng **UTC cho event instants** ở app, database connections, logs và API payload khi khả thi; chỉ đổi sang zone người dùng ở presentation/business layer. Đây là quy ước thiết kế, không có nghĩa mọi field ngày giờ đều phải là UTC instant (ví dụ ngày sinh/lịch lặp địa phương).

### 16.1. Thiết lập session cho pool

Ví dụ session SQL dành cho MySQL:

```sql
SET SESSION time_zone = '+00:00';
```

Có thể triển khai thông qua connection initialization của HikariCP khi phù hợp, nhưng phải kiểm tra driver, connection reuse/failover và quyền. Offset `+00:00` tránh phụ thuộc named time zone tables cho lệnh này; khi cần tính ngày giờ theo IANA zone (DST), thực hiện trong Java với `ZoneId` và phiên bản timezone database phù hợp.

### 16.2. Không sửa session per request một cách ngẫu nhiên

Giả sử request A đặt `+07:00` để chạy một query và trả connection cho pool. Request B có thể mượn cùng connection, tưởng nó đang UTC rồi lưu sai `TIMESTAMP`. Nếu cần xử lý timezone theo user:

1. Giữ JDBC session ở UTC nhất quán.
2. Truy vấn theo instant UTC.
3. Chuyển zone trong Java khi tạo response/lịch.
4. Nếu buộc thay session, phải đảm bảo reset qua cơ chế được kiểm chứng ngay cả khi exception; thiết kế này phức tạp hơn.

## 17. Java time API: chọn kiểu theo ý nghĩa

### 17.1. Các loại thường dùng

| Java type | Ý nghĩa | Không nên dùng thay |
| --- | --- | --- |
| `Instant` | Mốc UTC tuyệt đối | Ngày sinh/lịch địa phương chưa gắn zone |
| `OffsetDateTime` | Local date-time kèm offset | Zone đầy đủ với quy tắc DST trong tương lai |
| `ZonedDateTime` | Local date-time kèm `ZoneId` | Kiểu DB lưu zone nếu DB không lưu metadata |
| `LocalDateTime` | Ngày giờ lịch chưa gắn zone | Instant nếu không có convention |
| `LocalDate` | Ngày theo lịch | Timestamp của một event |
| `LocalTime` | Giờ trong ngày | Thời điểm tuyệt đối |

### 17.2. Chuyển đổi ở presentation layer

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public final class TimePresentation {
    public static ZonedDateTime viewInVietnam(Instant eventTime) {
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        return eventTime.atZone(zone);
    }
}
```

Nếu client ở New York, dùng `ZoneId.of("America/New_York")` và quy tắc DST của thời điểm cụ thể. Không hardcode `plusHours(7)` hoặc `minusHours(5)` cho mọi thị trường.

### 17.3. JSON API

Ưu tiên truyền instant rõ offset/zone qua ISO 8601, ví dụ:

```json
{
  "orderId": "o-001",
  "paidAt": "2026-11-29T02:00:00Z",
  "scheduledLocal": "2026-12-01T09:00:00",
  "scheduledZone": "Asia/Ho_Chi_Minh",
  "invoiceDate": "2026-11-29"
}
```

Một chuỗi `2026-11-29T09:00:00` không có suffix offset/zone là **LocalDateTime**, không được client tự coi là UTC. Khi có business schedule, có thể lưu thêm zone ID; nếu chỉ lưu `+07:00` sẽ mất quy tắc DST cho các ngày khác.

## 18. Spring Boot, Hibernate/JPA và Connector/J

### 18.1. Cấu hình tham khảo

```properties
spring.datasource.url=¤{DB_JDBC_URL}
spring.datasource.username=¤{DB_USER}
spring.datasource.password=¤{DB_PASSWORD}

spring.datasource.hikari.maximum-pool-size=8
spring.datasource.hikari.connection-timeout=3000

# MySQL: đặt time_zone ở mỗi connection mới, nếu đường JDBC áp dụng được.
spring.datasource.hikari.connection-init-sql=SET time_zone = '+00:00'

# Chỉ dùng khi version Hibernate đang chạy hỗ trợ semantics mong muốn.
spring.jpa.properties.hibernate.jdbc.time_zone=UTC

# Để Flyway/Liquibase quản lý schema thay vì tự đổi trong runtime production.
spring.jpa.hibernate.ddl-auto=validate
```

**Không hiểu đây là cấu hình copy/paste production:** driver version, Hibernate version, database engine và cách mapping Java `Instant/OffsetDateTime` thay đổi. `hibernate.jdbc.time_zone` là một phần của câu chuyện JDBC temporal binding; nó **không thay thế** kiểm soát session time zone, domain type và round-trip tests. Nếu dùng PostgreSQL, không dùng MySQL-specific init SQL mà chưa điều chỉnh cú pháp/behavior.

### 18.2. JDBC driver time-zone settings

MySQL Connector/J có những lựa chọn cấu hình time zone (ví dụ các property `connectionTimeZone`, `forceConnectionTimeZoneToSession`, `preserveInstants` ở các phiên bản tương ứng). Các tên và semantics cần đọc theo **Connector/J version đang sử dụng**. Không cộng nhiều property từ những blog khác nhau rồi tin mọi giá trị sẽ tương thích.

Một quy trình xác minh:

1. Chốt chính xác Connector/J phiên bản.
2. Chốt cột DB là `TIMESTAMP(6)` hay `DATETIME(6)`.
3. Chốt Java type là `Instant` hay `LocalDateTime`.
4. Kiểm tra `@@session.time_zone` qua đúng datasource/connection.
5. Ghi một mốc có UTC rõ, đọc lại trên cùng connection và connection mới.
6. Kiểm tra từ client MySQL khác với session `+07:00`.
7. Sau failover/pool reconnect, chạy lại.

### 18.3. Ví dụ Entity cho event instant

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    private Long id;

    @Column(name = "paid_at_utc")
    private Instant paidAtUtc;

    // Getter/setter/constructors lược bỏ để tập trung vào mapping.
}
```

Class minh họa JPA, **không phải migration DDL hoặc bảo đảm Hibernate mapping xuống một SQL type duy nhất**. Engine/dialect và Hibernate version có thể chọn JDBC type khác nhau. Production phải dùng migration schema rõ ràng và round-trip test trước khi quyết định column type.

### 18.4. UTC không phải JVM default timezone

Trong Java:

```java
Instant now = Instant.now(); // instant, độc lập với display zone
```

Nhưng `LocalDateTime.now()` dựa vào system default zone của JVM. Một container ở UTC và một laptop ở `Asia/Ho_Chi_Minh` có thể tạo hai local values khác nhau cho cùng instant. Nếu muốn local schedule, phải chỉ định `Clock` và `ZoneId` rõ ràng.

## 19. Bài học từ PostgreSQL: không copy cấu hình MySQL

**RDS for PostgreSQL** có cơ chế khác:

- PostgreSQL dùng **database encoding** (thường chọn UTF8) và collation/locale theo database/cột/biểu thức tùy khả năng.
- Encoding của một database được xác định lúc tạo và không đơn giản đổi mọi dữ liệu bằng MySQL `ALTER DATABASE CHARACTER SET`.
- Client có `client_encoding`.
- `timestamp without time zone` lưu local date-time, không tự lưu zone.
- `timestamp with time zone` (viết tắt `timestamptz`) biểu diễn instant, hiển thị theo session `TimeZone`; nó **không lưu nguyên tên IANA zone của input**.
- PostgreSQL có cơ chế locale provider/collation, có thể liên quan ICU và version. Thay đổi collation version có thể cần xem xét rebuild indexes theo hướng dẫn engine.

### 19.1. SQL kiểm tra PostgreSQL

```sql
-- PostgreSQL, không phải MySQL
SHOW server_encoding;
SHOW client_encoding;
SHOW TimeZone;

SELECT
  current_setting('TimeZone') AS session_tz,
  now() AS instant_in_session_zone,
  now() AT TIME ZONE 'UTC' AS utc_wall_clock;

SELECT datname, datcollate, datctype
FROM pg_database
WHERE datname = current_database();
```

Một số câu truy vấn metadata phụ thuộc PostgreSQL version; chạy với quyền đọc phù hợp.

### 19.2. Kiểm thử timestamp trên PostgreSQL

```sql
-- PostgreSQL lab
CREATE TABLE lab_pg_time (
  id integer PRIMARY KEY,
  instant_at timestamptz NOT NULL,
  local_at timestamp without time zone NOT NULL
);

SET TIME ZONE 'UTC';
INSERT INTO lab_pg_time VALUES (
  1,
  '2026-11-29 02:00:00+00',
  '2026-11-29 02:00:00'
);

SET TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT * FROM lab_pg_time;
```

Kỳ vọng `instant_at` hiển thị theo zone `Asia/Ho_Chi_Minh`, còn `local_at` vẫn là `02:00`. Đừng dùng `timestamptz` rồi giả định nó lưu lại chuỗi timezone mà user nhập; nếu cần giữ IANA zone cho lịch kinh doanh, lưu thêm column `zone_id`.

### 19.3. Collation trong PostgreSQL

Có thể tồn tại khác biệt giữa database default collation, column collation, ICU provider và libc locale; không phải một map 1–1 với `utf8mb4_0900_ai_ci`. Một số collation hỗ trợ các đặc tính khác hoặc nondeterministic comparisons theo phiên bản. Khi migration giữa MySQL và PostgreSQL, phải test lại **ORDER BY, LIKE/ILIKE, UNIQUE, case folding, accent handling và index behavior** theo đúng DB engine.

## 20. Múi giờ khi phân tích, báo cáo và truy vấn theo ngày

Giả sử người dùng hỏi: “Đơn hàng của ngày 29/11 theo giờ Việt Nam”.

Sai lầm phổ biến:

```sql
-- KHÔNG mặc định đúng nếu created_at_utc được lưu theo UTC
WHERE DATE(created_at_utc) = '2026-11-29'
```

Câu trên chọn ngày theo các thành phần timestamp trong DB/session chứ không theo lịch `Asia/Ho_Chi_Minh` nếu không chuyển đổi. Nó còn có thể làm mất lợi thế index trên column do bọc hàm.

### 20.1. Tính khoảng UTC trong Java rồi query range

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

LocalDate businessDate = LocalDate.of(2026, 11, 29);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = businessDate.atStartOfDay(zone).toInstant();
Instant end = businessDate.plusDays(1).atStartOfDay(zone).toInstant();
```

Sau đó dùng query:

```sql
-- Phần :startUtc và :endUtc do Java bind theo mapping đã kiểm chứng.
SELECT id, created_at_utc
FROM orders
WHERE created_at_utc >= :startUtc
  AND created_at_utc <  :endUtc;
```

Cách dùng **half-open interval** tránh lẫn milliseconds/microseconds và hoạt động tốt với index khi query planner dùng được. Ngày có DST có thể dài 23/25 giờ; tính start và end bằng `ZoneId` thay vì luôn cộng đúng 24 giờ.

### 20.2. Chọn zone cho báo cáo

Cần định nghĩa “ngày” thuộc timezone nào: của user, tenant, cửa hàng, quốc gia, RDS server hay UTC. Ví dụ invoice date theo luật/contract có thể là local date của merchant. Quy tắc này là quyết định nghiệp vụ, không tự lấy `@@system_time_zone` làm chuẩn.

## 21. Kế hoạch migration trên một hệ thống đang phục vụ thật

Thay charset, collation hoặc temporal model có thể cần thay **dữ liệu và code cùng nhau**. Chỉ dùng parameter UI không đủ.

### 21.1. Phase 0 — Khảo sát

- Liệt kê engine versions, tables, collations, indexes và unique constraints.
- Đo row count/size và lưu lượng đọc/ghi.
- Phân loại cột text/identity/search và cột temporal theo ý nghĩa.
- Kiểm tra sample Unicode Việt, emoji, Unicode normalization và duplicate collision.
- Xác định nguồn dữ liệu có mojibake/invalid dates.
- Xem backup/PITR và mục tiêu RPO/RTO được cấu hình, không chỉ ước lượng.
- Xem read replicas, downstream ETL/CDC/search và các stored procedures.
- Thống kê câu SQL ảnh hưởng bởi collation hoặc `DATE()`.

### 21.2. Phase 1 — Chốt đích

Ví dụ tiêu chuẩn:

```text
Database engine: approved RDS MySQL version
New text columns: CHARACTER SET utf8mb4
New text collation: selected per business semantics
Event timestamps: UTC instants with explicit Java mapping
Business local schedule: LocalDateTime + IANA ZoneId
Connection session time_zone: +00:00
Change control: reviewed, tested, rollback plan
```

Không chọn một collation chung cho mọi cột mà không xét code/token/username/display_name. Cần ghi rõ semantics của từng cột business-critical.

### 21.3. Phase 2 — Preflight và backup

- Tạo restore point/backup hợp lệ.
- Thử restore vào môi trường cô lập; xác nhận data và query có thể chạy.
- Dò collisions theo collation đích và giải quyết có phê duyệt.
- Chạy thử DDL trên instance/clone có dữ liệu đủ lớn để ước lượng lock/time/IO.
- Xác định maintenance window nếu DDL không thể online an toàn.
- Review replica lag/binlog/CDC consumer compatibility.
- Đặt giới hạn dừng theo 5xx, p95, lock waits, CPU/IOPS, replication lag.

### 21.4. Phase 3 — App/schema rollout tương thích

- Nếu cần thay temporal type, xem xét thêm cột mới thay vì đổi trực tiếp.
- Viết cả cột cũ/mới có kiểm soát hoặc thực hiện backfill qua job idempotent.
- Đọc theo cột mới khi dữ liệu đã đối chiếu đủ.
- Test với code versions chạy đồng thời trong rolling/canary deployment.
- Không đổi timezone kết nối cùng lúc với mass update timestamp khi chưa xác định dữ liệu lịch sử đã được diễn giải ra sao.
- Sau khi ổn định, xóa cột cũ ở giai đoạn contract riêng.

### 21.5. Phase 4 — Cutover, quan sát, rollback

- Chốt mốc UTC của thay đổi và parameter snapshot.
- Verify schema metadata và session variables từ application instances.
- So sánh dữ liệu checksum/sample và query uniqueness/order.
- Theo dõi error, slow query, connection, locking, replica lag.
- Rollback code/config trước nếu cần; rollback DDL/dữ liệu phải theo chiến lược riêng.
- Không restore database cũ vô điều kiện nếu sẽ làm mất các transaction hợp lệ phát sinh sau cutover.

## 22. Các chỉ số vận hành sau đổi charset/collation

Tác động có thể không xuất hiện dưới dạng SQL exception ngay lập tức. Theo dõi:

| Nhóm | Tín hiệu | Vì sao |
| --- | --- | --- |
| API | 4xx/5xx, validation errors, p95/p99 | Dữ liệu cũ và mới có thể bị diễn giải khác |
| SQL | Slow query count, latency, rows examined | Collation/index/query plan thay đổi |
| Locks | Metadata locks, row lock waits/deadlocks | DDL/rebuild và migration |
| Compute | CPU, memory, buffer pool hit, IO | Conversion/index rebuild có thể nặng |
| Connections | Active connections, pool timeout | Restart/apply parameter có thể cắt connections |
| Replication | Replica lag, binlog/CDC errors | DDL hoặc data backfill phát sinh tải |
| Data | Unicode failures, duplicate key, timestamp drift | Tính đúng đắn dữ liệu |
| HA | Failover/reconnect behavior | Session time zone và driver config sau reconnect |
| Billing | IOPS/storage/backup/instance-upsize | Migration có thể cần capacity tạm |

### 22.1. Query plan sau khi đổi collation

Nếu cột `VARCHAR` dùng collation khác với literal/parameter hoặc query áp phép chuyển collation/cast không phù hợp, optimizer có thể chọn plan kém hơn. So sánh `EXPLAIN` trước/sau cho truy vấn nghiệp vụ quan trọng. Không suy rằng chuyển từ accent-insensitive sang case-sensitive luôn tăng hoặc giảm hiệu năng; cần đo với index và data distribution thật.

### 22.2. Tác động tới read replicas và failover

Mỗi reader/replica phải có behavior parameter tương thích với topology được RDS hỗ trợ; kiểm tra chính sách propagate settings, replication DDL và session init riêng. Nếu app dùng read/write splitting, cùng một câu SQL sắp xếp/filter có thể gây khác biệt nếu môi trường không đồng nhất. Failover tạo connections mới, vì vậy driver/session config phải được thử khi primary chuyển.

## 23. Bảo mật, phân quyền và audit

Dù chủ đề chính là charset/timezone, cách thay parameter có thể ảnh hưởng bảo mật:

- Quyền thay RDS parameters, restart, clone/backup phải hạn chế theo vai trò.
- Người phát triển thường chỉ cần quyền đọc diagnostic SQL trên staging, không cần admin RDS production.
- Audit thay đổi qua cơ chế quản trị Alibaba Cloud phù hợp, lưu ticket và thời điểm UTC.
- Không log full JDBC URL có password hoặc DB credentials.
- Không đưa PII Unicode raw vào bug report/tracing chung; dùng dữ liệu giả/synthetic.
- RDS truy cập private VPC, TLS và user SQL least privilege.
- DDL/migration role nên tách runtime app user; app không cần `ALTER` production.
- Trước khi xuất dump/restore để test collation, áp data masking và retention policy.
- Nếu lưu lịch giao dịch, time zone và timestamp sai có thể tạo hậu quả pháp lý; cần traceable corrections thay vì sửa lặng lẽ.

### 23.1. Chi phí không chỉ là parameter “miễn phí”

Đổi tham số bằng Console có thể không trực tiếp tạo một loại phí mới, nhưng quá trình migration/kiểm thử có thể tiêu thụ:

- RDS compute/IOPS khi rebuild indexes.
- Dung lượng/bản sao tables, temporary files, binlog và backups.
- Thời gian chạy clone/staging instance.
- Replica lag và nhu cầu tạm nâng spec.
- Network/egress nếu xuất/import dữ liệu hoặc dùng ETL bên ngoài.
- Monitoring/log storage.
- Độ gián đoạn kinh doanh nếu locking/incorrect results.

Dự toán theo đúng pricing Region/instance type/edition hiện hành thay vì khẳng định một mức giá cố định.

## 24. Lab 1 — Lấy baseline parameter và schema

**Điều kiện:** RDS MySQL lab được cấp quyền, hoặc MySQL 8.0 sandbox độc lập với dữ liệu giả. Không thực hiện thay đổi global parameter/DDL trên production. Nếu không có quyền truy cập RDS thật, có thể chạy SQL read-only trên môi trường MySQL sandbox tương thích nhưng phải ghi rõ khác biệt với Alibaba Cloud managed behavior.

### 24.1. Ghi thông tin môi trường

```text
Environment: staging-lab
RDS engine/version: <actual observed>
Region: <actual observed>
DB name: <approved lab schema>
Application version: <Git SHA/build ID>
Driver version: <Connector/J version>
Timezone policy: UTC for instants
Collation policy: approved per business column
```

### 24.2. Chạy các truy vấn đọc

```sql
SELECT VERSION();
SHOW VARIABLES LIKE 'character_set%';
SHOW VARIABLES LIKE 'collation%';

SELECT
  @@global.time_zone,
  @@session.time_zone,
  @@system_time_zone,
  NOW(6),
  UTC_TIMESTAMP(6);

SELECT
  SCHEMA_NAME,
  DEFAULT_CHARACTER_SET_NAME,
  DEFAULT_COLLATION_NAME
FROM information_schema.SCHEMATA
WHERE SCHEMA_NAME = DATABASE();
```

Kỳ vọng: người học chỉ ra **server/database/session** khác nhau ở đâu; không chép giá trị `SYSTEM` rồi kết luận mọi timestamp đang lưu “theo system time zone”.

### 24.3. Kiểm tra RDS configuration

Trong Console/API theo quyền hợp lệ:

1. Xem cấu hình parameter/template hiện tại của RDS instance.
2. Ghi những tham số có thể xem/sửa, effective value, default và restart requirement khi thông tin được hiển thị.
3. Đối chiếu với `SHOW VARIABLES` trên connection thực.
4. **Không sửa global parameter** trong lab nếu không có phạm vi phê duyệt và rollback.
5. Đánh giá rủi ro nếu `character_set_server` đổi nhưng schema cũ vẫn là `latin1`.

## 25. Lab 2 — Unicode, collation và UNIQUE

**Chỉ chạy trên database/table lab MySQL 8.0 cho phép DDL**; tránh dữ liệu thật.

### 25.1. Tạo bảng mẫu

```sql
CREATE TABLE lab_people (
  id INT PRIMARY KEY,
  display_name VARCHAR(200) NOT NULL,
  username VARCHAR(100) NOT NULL,
  UNIQUE KEY uk_lab_username (username)
)
DEFAULT CHARACTER SET utf8mb4
COLLATE utf8mb4_0900_ai_ci;

INSERT INTO lab_people (id, display_name, username)
VALUES (1, 'Nguyễn Thị Hòa 😊', 'Minh');

SELECT
  id, display_name, username,
  CHAR_LENGTH(display_name) AS char_len,
  LENGTH(display_name) AS byte_len,
  HEX(display_name) AS bytes_hex
FROM lab_people;
```

### 25.2. Thử sự khác nhau về equality

```sql
SELECT
  _utf8mb4'Minh' COLLATE utf8mb4_0900_ai_ci
    = _utf8mb4'minh' COLLATE utf8mb4_0900_ai_ci AS eq_case,

  _utf8mb4'Hoa' COLLATE utf8mb4_0900_ai_ci
    = _utf8mb4'Hòa' COLLATE utf8mb4_0900_ai_ci AS eq_accent;
```

Sau đó thử insert `username='minh'`:

```sql
-- Dự kiến bị UNIQUE từ chối dưới collation case-insensitive.
INSERT INTO lab_people (id, display_name, username)
VALUES (2, 'Người thử 2', 'minh');
```

**Không coi lỗi unique là bug của database.** Nó biểu diễn semantics của collation đã chọn; quyết định business phải có chủ đích. Nếu lab engine không hỗ trợ `0900`, không thay tên collation ngẫu nhiên mà hãy chọn bản tương thích, ghi rõ sự khác biệt và kiểm tra kết quả lại.

### 25.3. Kết quả cần ghi

| Test | Kết quả mong đợi |
| --- | --- |
| Unicode Việt và emoji | Không bị `?`/mojibake |
| `LENGTH` vs `CHAR_LENGTH` | Có thể khác nhau do đa byte |
| Case-insensitive comparison | `Minh` và `minh` so sánh bằng nhau ở collation ví dụ |
| Accent-insensitive comparison | `Hoa` và `Hòa` có thể bằng nhau ở collation ví dụ |
| UNIQUE username | Từ chối giá trị khác chỉ bởi hoa/thường theo collation |
| HEX | Cho phép đối chiếu byte lưu |
| Metadata table/columns | Thể hiện utf8mb4 và collation đã tạo |

## 26. Lab 3 — Session time zone và Spring Boot round-trip

### 26.1. MySQL lab

```sql
CREATE TABLE lab_events (
  id INT PRIMARY KEY,
  occurred_ts TIMESTAMP(6) NOT NULL,
  occurred_dt DATETIME(6) NOT NULL
);

SET SESSION time_zone = '+00:00';

INSERT INTO lab_events VALUES (
  1,
  '2026-11-29 02:00:00.000000',
  '2026-11-29 02:00:00.000000'
);

SELECT @@session.time_zone, occurred_ts, occurred_dt
FROM lab_events;

SET SESSION time_zone = '+07:00';

SELECT @@session.time_zone, occurred_ts, occurred_dt
FROM lab_events;
```

Kỳ vọng: phần hiển thị `TIMESTAMP` thay theo session offset, `DATETIME` không đổi. Đây là demo engine, **không phải toàn bộ hành vi JDBC driver**.

### 26.2. Spring Boot integration test

Tạo test lưu một `Instant.parse("2026-11-29T02:00:00Z")` rồi đọc lại sau khi kết nối MySQL bằng datasource cấu hình UTC. Kiểm tra:

1. Giá trị epoch hoặc instant trả về khớp ở độ chính xác hỗ trợ.
2. Connection session time zone đúng, kể cả sau reconnect/pool replacement.
3. JSON API trả `Z` hoặc offset rõ.
4. UI hiển thị `09:00` khi chọn `Asia/Ho_Chi_Minh`.
5. Query báo cáo theo local date dùng UTC boundary, không bọc `DATE(utc_col)` một cách tùy tiện.
6. Đổi timezone JVM/container trong lab và xác minh app vẫn giữ instant.
7. Mô phỏng một lịch ở `America/New_York` qua ngày chuyển DST; không dùng fixed offset.
8. Kiểm tra error path, JDBC reconnect và transaction retry.

### 26.3. Không phá connection pool

Sau khi `SET SESSION time_zone = '+07:00'` trong lab SQL client, đóng client hoặc khôi phục giá trị trước khi sử dụng lại. **Không chạy lệnh trên connection mượn từ HikariCP rồi trả pool khi chưa reset**, vì test sau có thể nhận session bị nhiễm.

## 27. Lab 4 — Thử thay parameter và kịch bản rollback

Nếu lab RDS cho phép đổi một tham số **không gây rủi ro nghiêm trọng** và đội vận hành phê duyệt:

1. Chọn tham số từ allowlist lab có document về dynamic/static behavior.
2. Lưu value hiện tại, RDS operation/event ID và timestamp UTC.
3. Đọc runtime values từ connection cũ/new session.
4. Apply giá trị theo Console/API chính thức, không dùng superuser SQL nếu managed service không cho.
5. Đọc trạng thái parameter pending/effective và events.
6. Nếu cần restart, thực hiện trong maintenance window **chỉ trên lab**, có phương án reconnect/recovery.
7. Đo application success, RDS connections và query latency.
8. Rollback value về baseline; xác minh lại server/session/app.
9. Ghi toàn bộ khác biệt giữa expected và actual.

Không bắt buộc gây restart/failover trong bài lab nếu môi trường không được phép. Mục tiêu là hiểu vòng đời thay đổi và bằng chứng, không phải tạo disruption.

## 28. Những sự cố thường gặp và hướng xử lý

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra trước |
| --- | --- | --- |
| Emoji thành `?` | Cột/connection dùng charset không hỗ trợ, conversion sai | Schema, connection charset, input bytes |
| Chuỗi `Nguyá»…` | UTF-8 decode nhầm hoặc dữ liệu đã hỏng | `HEX`, pipeline nhập/xuất, backup |
| `Unknown collation: utf8mb4_0900_ai_ci` | MySQL engine không hỗ trợ collation đó | `SELECT VERSION()`, danh sách collations |
| UNIQUE lỗi sau đổi collation | Các giá trị trước đây khác nhau nay so sánh bằng | Collision scan, business rule |
| `ORDER BY` khác staging | Collation/engine version/locale hoặc dữ liệu khác | Column metadata và query plan |
| Query chậm sau conversion | Index/DDL plan/charset/collation thay đổi | `EXPLAIN`, slow query, CPU/IO |
| Java hiển thị lệch 7 giờ | Session timezone/driver/Java type conversion | `@@session.time_zone`, API payload, round-trip |
| `TIMESTAMP` đổi giờ khi `SET time_zone` | MySQL chuyển đổi theo session | Phân biệt instant với DATETIME |
| Hóa đơn 2050 không lưu được | MySQL TIMESTAMP range có giới hạn | Dùng type phù hợp trong engine/version |
| App restart sau đổi parameter | Parameter apply cần restart/HA event | RDS operation events, JDBC reconnect |
| Session cũ khác session mới | Global/session value, HikariCP pool reuse | So sánh query từng connection |
| RDS kết nối lỗi sau scale | Too many connections hoặc timeout | max_connections, Hikari pool × replicas |
| Báo cáo sai ngày | Lấy ngày UTC thay vì local business zone | Tính start/end UTC theo ZoneId |
| DST gặp giờ trùng/không tồn tại | LocalDateTime thiếu zone/resolution policy | IANA zone, business disambiguation |
| Replica cho kết quả khác | Config/schema/version drift | Parameter snapshot, column metadata, replication state |
| DDL làm API timeout | Metadata lock/index rebuild | Lock waits, online DDL strategy, rollback |
| Restore lên DB mới sai Unicode | Dump/import encoding hoặc collation khác | Dump metadata, target version, parser flags |
| Ứng dụng “sửa” bằng đổi server charset nhưng vẫn lỗi | Dữ liệu hiện có đã corrupt | Root cause + controlled backfill |

### 28.1. Quy trình phân loại nhanh

1. Xác nhận **engine, version, Region, instance ID và deployment version**.
2. Hỏi lỗi nằm ở **lưu ký tự**, **so sánh/sắp xếp**, **giờ hiển thị**, hay **hiệu năng/kết nối**?
3. Nếu ký tự: xem input/API JSON, JDBC charset, column metadata, HEX stored bytes.
4. Nếu collation: kiểm tra collation column và biểu thức; scan unique collisions.
5. Nếu giờ: xác định Java domain type, session time_zone, JSON offset và business zone.
6. Nếu sau thay parameter: kiểm tra effective/restart/session drift, control plane events.
7. Đối chiếu production với staging bằng query read-only có thông tin version.
8. Sửa nguyên nhân nhỏ nhất, chạy round-trip tests, tránh mass update khi chưa có backup.
9. Ghi quyết định và kết quả để ứng dụng khác không lặp lại lỗi.

## 29. Checklist production

- [ ] Ghi chính xác Alibaba Cloud RDS engine/version/edition/Region và owner.
- [ ] Có baseline parameter configuration/template và kế hoạch backup/restore.
- [ ] Parameter nào dynamic/static/managed đã được kiểm chứng theo phiên bản.
- [ ] Không đổi charset/timezone/global variables không qua change approval.
- [ ] Có chiến lược UTF-8 phù hợp; với MySQL dùng utf8mb4 khi tương thích.
- [ ] Charset/collation của database/table/column đã được inventory, không chỉ kiểm tra server defaults.
- [ ] Collation được chọn theo semantics display/username/email/SKU/identifier.
- [ ] Unique collision scan hoàn tất trước khi convert cột có index.
- [ ] Query ORDER BY/GROUP BY/DISTINCT/LIKE và index được test sau collation change.
- [ ] Có test tên tiếng Việt, emoji, dấu kết hợp và dữ liệu đa ngôn ngữ.
- [ ] Không còn mojibake mới; dữ liệu cũ cần backfill có audit/rollback.
- [ ] JDBC driver và Hibernate version/temporal mapping được chốt.
- [ ] Connection pool session timezone được kiểm chứng là UTC cho event instants.
- [ ] Không dùng `LocalDateTime` để diễn đạt instant nếu không có convention rõ.
- [ ] Business local schedule lưu zone ID khi cần DST/locale.
- [ ] API JSON gửi offset/zone rõ; không dùng timezone mặc định của JVM vô ý.
- [ ] Báo cáo theo ngày dùng boundary từ business zone, query range sargable.
- [ ] Các cột `TIMESTAMP` có range/precision phù hợp với nghiệp vụ.
- [ ] Có test restart/reconnect/failover và khác biệt existing/new sessions.
- [ ] Migration DDL có dự toán locking, IO, storage, replica lag và rollback.
- [ ] RDS role/runtime app không có DDL/admin quyền ngoài nhu cầu.
- [ ] Dashboard slow SQL, connections, lock waits, replication, data correctness đã sẵn.
- [ ] Không để secret hoặc dữ liệu cá nhân xuất hiện trong logs/bản sao lab.
- [ ] Có runbook xử lý sai charset, collation conflict và time zone drift.
- [ ] Chi phí clone/test/backup/index rebuild được tính theo đúng Region/gói.

## 30. Câu hỏi ôn tập và đồ án

1. Parameter group/template khác runtime `SHOW VARIABLES` như thế nào?
2. Vì sao thay `character_set_server` không tự chuyển column cũ?
3. Khi nào một parameter cần restart và tại sao connection pool có thể giữ session cũ?
4. Charset khác collation ở khía cạnh nào?
5. Vì sao MySQL `utf8` có thể không lưu đầy đủ emoji?
6. `LENGTH` và `CHAR_LENGTH` khác nhau thế nào?
7. `_ai_ci` có thể ảnh hưởng UNIQUE như thế nào đối với `Hoa`/`Hòa`?
8. Khi nào nên dùng collation khác nhau cho display_name và external_code?
9. Tại sao không nên chuyển toàn bộ table sang collation khác mà chưa scan collisions?
10. `ALTER DATABASE ... COLLATE` có chuyển tất cả row hiện có không?
11. Làm sao phân biệt dữ liệu bị mojibake khi ghi với lỗi hiển thị khi đọc?
12. Tại sao một câu `CONVERT` hàng loạt có thể làm dữ liệu đang đúng bị hỏng?
13. Instant khác LocalDateTime và ZonedDateTime ở điểm nào?
14. MySQL `TIMESTAMP` và `DATETIME` phản ứng khác nhau khi `SET time_zone` như thế nào?
15. Vì sao cần cân nhắc range của MySQL TIMESTAMP cho hợp đồng năm 2050?
16. `@@global.time_zone` và `@@session.time_zone` khác nhau như thế nào?
17. Vì sao đổi session time zone ở một request có thể “nhiễm” HikariCP pool?
18. Vì sao chỉ đặt `hibernate.jdbc.time_zone=UTC` chưa đủ để bảo đảm mọi mapping đúng?
19. Với PostgreSQL, `timestamptz` có lưu tên IANA zone của input không?
20. Tại sao query báo cáo ngày địa phương nên tính half-open UTC range thay vì `DATE(utc_column)`?
21. Vì sao một ngày chuyển DST có thể không dài đúng 24 giờ?
22. Collation/charset migration có thể ảnh hưởng performance/index/replication thế nào?
23. Khi restore RDS sang Region khác, cần kiểm tra parameter/schema/session nhất quán nào?
24. Chi phí nào phát sinh khi thử conversion trên clone RDS?
25. Điều kiện nào cho thấy thay parameter đã thành công ở cả control plane và runtime?

**Đồ án:** Một nền tảng đặt hàng Java/Spring Boot chạy qua ECS/ACK/SAE trên Alibaba Cloud, metadata ở RDS MySQL, chứng từ ở OSS. Khách hàng nhập tên tiếng Việt và emoji, đăng ký tài khoản qua username, giao dịch phục vụ nhiều thị trường. Production đang có mix `latin1`/`utf8mb3`/`utf8mb4` và nhiều connection timezone không thống nhất. Hãy xây:

1. Inventory SQL cho engine/parameter/database/table/column/session.
2. Chính sách charset/collation cụ thể cho display_name, username, SKU và external ID.
3. Collision scan trước khi tạo lại unique indexes.
4. Phương án xử lý dữ liệu mojibake nhưng không làm hỏng dữ liệu đúng.
5. Chiến lược lưu event instant, business local schedule và invoice date.
6. Mapping Java time types, JDBC/Hibernate configuration và tests.
7. Migration roadmap theo phase với backup/restore, canary, observability.
8. Tác động tới RDS HA/replica, API latency, lock waits và chi phí.
9. Cách đối chiếu timezone khi hiển thị đơn hàng theo Việt Nam và New York.
10. Runbook rollback khi DDL/parameter apply làm API lỗi.

**Tiêu chí đạt:** người học phân biệt được **default và effective config**, **encoding và comparison**, **instant và local time**, chứng minh bằng SQL/JDBC tests và có quy trình thay đổi an toàn, không làm mất dữ liệu hoặc nới quyền truy cập bất hợp lý.

## 31. Tài liệu chính thức cần đối chiếu

Trước khi làm trên production, ưu tiên tài liệu theo đúng **Alibaba Cloud RDS engine/version/edition/Region**:

- **Alibaba Cloud ApsaraDB RDS for MySQL — Parameters / Parameter Templates:** chỉnh tham số, apply, restart requirement, defaults, giới hạn và audit.
- **Alibaba Cloud RDS for PostgreSQL — Parameters / Configuration:** các tham số runtime, restart và database encoding/locale.
- **Alibaba Cloud RDS Backup/Restore/High Availability:** backup, PITR, clone, read replicas, failover và maintenance windows.
- **MySQL Reference Manual — Character Sets and Collations:** utf8mb3/utf8mb4, defaults, column/table/database metadata, Unicode collations.
- **MySQL Reference Manual — Date and Time Types / Time Zone Support:** TIMESTAMP, DATETIME, time_zone variables, UTC_TIMESTAMP và ranges.
- **MySQL Connector/J Reference:** connection-time-zone properties, encoding, session initialization, Java time mappings.
- **PostgreSQL Documentation — Collation Support / Data Types / Date-Time Functions:** encoding, timestamptz, locales, ICU, timezone config.
- **Spring Boot / Hibernate / HikariCP Documentation:** datasource, connection initialization, JDBC time zone, schema migration và validation.
- **Java SE java.time API:** Instant, LocalDate, LocalDateTime, ZoneId, ZonedDateTime, Clock.
- **Alibaba Cloud CloudMonitor / ActionTrail:** RDS resource monitoring, alarms, configuration changes và audit.

**Nguyên tắc cuối cùng:** parameter của RDS đặt một phần **mặc định hành vi engine**, charset quyết định **biểu diễn ký tự**, collation quyết định **so sánh và tính duy nhất**, còn timezone và Java types quyết định **cách hiểu thời điểm**. Mọi thay đổi phải được kiểm chứng từ SQL engine qua JDBC đến API/nghiệp vụ; một cấu hình “đã lưu” trong Console chưa phải bằng chứng dữ liệu sẽ đúng ở mọi connection.
