# Đánh giá tương thích schema trước khi chuyển dữ liệu trên Alibaba Cloud

## 1. Bối cảnh: chuyển được dữ liệu chưa chắc ứng dụng chạy đúng

Một nền tảng học tập vận hành trên **MySQL tự quản lý trong ECS/on-premises** muốn chuyển sang **ApsaraDB RDS for MySQL**, **PolarDB for MySQL** hoặc **RDS for PostgreSQL** để giảm công sức quản trị và tăng độ tin cậy. Nhóm kỹ thuật đã có công cụ sao chép bảng, nhưng ngay khi thử chuyển, phát hiện:

- Kiểu `DATETIME`, `TIMESTAMP` hoặc timezone cho kết quả khác.
- `VARCHAR` và collation thay đổi quy tắc so sánh, làm một cặp giá trị từng khác nhau trở thành trùng nhau.
- Index quá dài đối với đích; bảng hoặc key không thể tạo.
- Dữ liệu có `NULL`, số vượt miền hoặc text không hợp encoding đích.
- Foreign key, trigger, view, stored procedure, scheduled event và account/grant không thể tạo hay chạy như trước.
- API Spring Boot dùng một câu SQL có hàm/kiểu dữ liệu riêng engine cũ, gây lỗi dù schema table đã tạo thành công.
- Đồng bộ tăng dần bằng binlog/CDC thiếu một điều kiện quan trọng, hoặc trigger ở đích ghi thêm dữ liệu trùng.

Một công cụ migration báo **precheck 100%** không chứng minh toàn bộ **schema semantics, dữ liệu và ứng dụng** đều tương thích. Muốn giảm rủi ro phải thực hiện **schema compatibility assessment** trước khi sao chép dữ liệu thật.

Bài thuộc chương **Quản trị và di chuyển dữ liệu**, module **CLOUD_PROVIDERS_ALIBABA**. Toàn module hướng tới việc triển khai ứng dụng Alibaba Cloud trên ECS/ACK/SAE, sử dụng RAM/VPC/OSS/RDS/NoSQL, tích hợp sự kiện, bảo mật, mở rộng, giám sát và chi phí. Trong bối cảnh đó, schema assessment là điểm chặn chất lượng trước migration/cutover.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **schema, metadata, SQL compatibility, data compatibility, application compatibility**.
2. Lập inventory nguồn/đích, chọn tiêu chí Go/No-Go và định nghĩa acceptance criteria.
3. Phát hiện khác biệt **engine version, charset/collation, case sensitivity, data types, constraints, indexes, partitions, triggers, routines, views, grants và DDL**.
4. Đánh giá data quality trước migration, đặc biệt duplicate keys, nullability, datetime, decimals, text conversion.
5. Sử dụng đúng vai trò của **DTS Migration Assessment/Precheck**, **DMS Schema Synchronization/Versioning** và **ADAM** cho các trường hợp được hỗ trợ.
6. Hiểu mô hình **schema → full data → incremental CDC → verification → cutover**, bao gồm các giới hạn.
7. Tạo bảng issue/risk/remediation và baseline schema version có thể kiểm toán.
8. Thực hành kiểm tra MySQL nguồn bằng SQL đọc metadata, sinh script kiểm định và test chuyển một schema nhỏ vào RDS.
9. Kiểm thử SQL của **Spring Boot/JPA/Flyway/Liquibase** và chuẩn bị rollback an toàn.
10. Thiết lập guardrail RAM, quyền database, VPC/TLS, backup/PITR, downtime và chi phí.

## 2. Từ “schema tương thích” đến “migration đúng nghiệp vụ”

### 2.1. Phân loại mức tương thích

| Tầng | Cần đánh giá | Ví dụ |
| --- | --- | --- |
| **Kỹ thuật kết nối** | Network, DNS, TLS, database credentials | DTS kết nối RDS đích thành công |
| **Database engine** | MySQL 5.7/8.0, PostgreSQL, Oracle dialect, edition | Cú pháp `AUTO_INCREMENT` không có nghĩa tương đương trong mọi engine |
| **Schema object** | Tables, columns, constraints, indexes, views, routines, triggers, sequences, events | `SHOW CREATE TABLE` không chạy nguyên trên PostgreSQL |
| **Data semantics** | NULL, collation, timezone, precision, binary/string, generated values | Giá trị decimal mất chính xác do mapping sai |
| **SQL/API** | Queries, stored functions, pagination, ORM SQL generation | Driver/JPA dialect đổi SQL mà production chưa test |
| **Consistency/CDC** | Source logs, PK/unique key, DDL replication, ordering, conflicts | Table không có PK làm UPDATE khó đồng bộ |
| **Operational** | Backup, permissions, HA, monitoring, SLO, cost | Cutover đạt nhưng ứng dụng không reconnect tới endpoint |
| **Governance** | Sensitive data, audit, schema ownership, approval | Source có PII, assessment report lộ tên học viên |

### 2.2. DTS, DMS, ADAM không phải cùng một việc

| Công cụ | Vai trò chính | Không nên suy luận |
| --- | --- | --- |
| **Data Transmission Service (DTS)** | Schema migration, full data migration, incremental migration/CDC, verification theo scenario | DTS tự sửa mọi SQL/objects và xác nhận logic ứng dụng đúng |
| **DTS Migration Assessment** | Đánh giá một số tương thích schema như index length, stored procedures, dependent tables khi bật Schema Migration | Assessment result tự làm failed precheck, hoặc phủ kín mọi compatibility |
| **DTS Precheck** | Kiểm tra điều kiện để DTS task bắt đầu, permissions/connectivity/selected objects theo task | Precheck PASS = dữ liệu đúng, app chạy đúng, không có unsupported objects |
| **Data Management (DMS)** | Schema design, versioning, compare/synchronize/repair theo database types được hỗ trợ | Schema synchronization cũng chuyển row data |
| **Advanced Database & Application Migration (ADAM)** | Profile, đánh giá Oracle→target và SQL/object transformation theo supported scope | ADAM hỗ trợ mọi nguồn/đích và tự giải được tất cả logic PL/SQL |
| **Application tests** | Behavioral parity, transaction, reporting, ORM dialect, timezone/collation | Unit test pass = migration production không có rủi ro |

Theo hướng dẫn **Configure a data migration task by using the new DTS console** cập nhật **12/10/2026**, tùy chọn **Enable Migration Assessment** chỉ xuất hiện khi bật **Schema Migration**, làm precheck lâu hơn và tạo **Assessment Result**; kết quả assessment **không ảnh hưởng precheck pass/fail**. Vì vậy tổ chức phải biến các findings assessment thành **cổng Go/No-Go nội bộ**.

### 2.3. Các pha kiểm soát

~~~mermaid
flowchart TD
    REQ["Business RTO/RPO + target engine"] --> INV["Inventory source/target metadata and SQL"]
    INV --> ASSESS["Schema + SQL + data compatibility assessment"]
    ASSESS --> RISK{"Critical blockers?"}
    RISK -->|"Có"| FIX["Remediate DDL/data/app; test again"]
    FIX --> ASSESS
    RISK -->|"Không"| STAGE["Create target schema in isolated staging"]
    STAGE --> TEST["Dry run full data/CDC + verification"]
    TEST --> GO{"Acceptance criteria met?"}
    GO -->|"Không"| FIX
    GO -->|"Có"| CUT["Approved cutover window"]
    CUT --> MON["Post-cutover validation + monitoring"]
    MON --> RETIRE["Retire old path only after rollback window"]
~~~

### 2.4. Nguồn sự thật phải được xác định

Trước migration, ghi rõ:

- **Source-of-truth database** tại mỗi giai đoạn.
- **Destination** ban đầu có data chưa? Nếu có, vì sao?
- Cơ chế **single-writer** trong giai đoạn cutover; có hay không dual-write.
- Quá trình **CDC** có bắt kịp không; schema/DDL thay đổi trong lúc sync xử lý ra sao.
- Rollback có yêu cầu reverse CDC hay **new writes reconciliation** không.
- Các hệ thống bên ngoài (OSS object, event bus, search index) có phụ thuộc DB schema không.

Khi migration đang chạy, **không tự ghi business data vào destination** trừ khi được thiết kế/được DTS scenario cho phép: các thay đổi có thể bị overwrite hoặc tạo conflict.

## 3. Khảo sát và chốt phạm vi migration

### 3.1. Khởi tạo migration manifest

Lập inventory ít nhất:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| Source engine/version | MySQL 5.7.x self-managed trên ECS | Biết syntax, data type, DDL, binlog |
| Target engine/version | RDS MySQL 8.0 | Kiểm tra compatibility upgrade |
| Source region/network | On-premise qua VPN/CEN | Kết nối, RTT, băng thông |
| Target region/VPC | VPC riêng của learning-prod | Data residency/latency |
| Source schemas | learning, reporting | Chọn objects và scope |
| Objects | 120 tables, 12 views, 8 triggers | Dự toán effort |
| Data size | 400 GiB + binlogs | Dự báo migration runtime |
| Read/write rate | peak QPS/TPS và binlog GB/h | DTS capacity/CDC lag |
| Largest tables | submission, attendance, event_log | Batching/verification |
| Database accounts | source read/replication, target DDL/DML | Least privilege |
| Applications | Spring Boot, Java batch, BI dashboard | SQL compatibility và cutover |
| Data classification | PII, grades, payment references | Encryption, masking, retention |
| Constraints | RPO/RTO, max downtime, SLA | Chọn full vs incremental |
| Business owner | Product/DBA/SRE/Security | Decision authority |

**Không ghi mật khẩu hoặc AccessKey vào manifest**, chỉ tham chiếu secret names/approved vault.

### 3.2. Chọn đường di chuyển trước khi đánh giá

| Source → target | Kiểu tương thích trọng tâm | Hướng tiếp cận |
| --- | --- | --- |
| MySQL 5.7 → RDS MySQL 8.0 | MySQL version upgrade, collations, reserved words, SQL mode, index | DTS schema/data + application regression |
| MySQL → PolarDB for MySQL | Engine compatibility, edition/SQL semantics, proxy behavior | DTS + SQL/index/parameter checks |
| PostgreSQL self-managed → RDS PostgreSQL | Extensions, roles, collations, sequences, functions | DTS theo supported scenario + PG-native tests |
| Oracle → PolarDB for PostgreSQL (Oracle-compatible) | PL/SQL/package, types, sequences, synonyms, procedural logic | ADAM assessment/transformation + DTS dữ liệu |
| MySQL → PostgreSQL | `AUTO_INCREMENT`, `TINYINT`, enum/JSON, quote style, functions | Heterogeneous conversion plan, SQL tests |
| MySQL → MongoDB/NoSQL | Document/partition model, denormalization, query semantics | Data modeling project, không chỉ DDL translate |

Phạm vi DTS source/destination, engine versions và migration types phải tra từ **Migration scenarios** đúng thời điểm. Một trường hợp được hỗ trợ cho **full data** chưa chắc hỗ trợ **schema, incremental DDL hay validation** cùng mức.

### 3.3. Inventory object types, không chỉ tables

Các nhóm thường bỏ sót:

- Databases/schemas, tables, columns, primary/unique/check/foreign keys.
- Secondary/fulltext/spatial/functional indexes, partitions.
- Views, materialized views (engine-specific), triggers.
- Stored procedures, functions, packages, custom functions.
- Sequences, identity/auto-increment, event scheduler, scheduled jobs.
- Database roles/users/grants, DEFINER/security invoker.
- Character sets, collations, timezone, SQL modes, server parameters.
- Extensions/plugins, UDFs, custom data types, tablespaces.
- ORM-generated DDL, Flyway/Liquibase changelogs.
- Binlog/WAL/CDC settings, retention, replicas, backup.

**Chỉ chọn tables/columns trong DTS** có thể bỏ qua **views, triggers, stored procedures** theo hướng dẫn. Độ đầy đủ phải kiểm chứng dựa trên **object inventory**, không phải chỉ số lượng tables.

## 4. Chuẩn hóa metadata nguồn và đích

### 4.1. Lấy engine/version và các thiết lập MySQL

Chạy trên **database thử nghiệm hoặc nguồn được cấp quyền read-only**, không dùng account root:

~~~sql
-- MySQL source/target inventory, không thay đổi dữ liệu.
SELECT VERSION() AS mysql_version;

SHOW VARIABLES LIKE 'version_comment';
SHOW VARIABLES LIKE 'character_set_server';
SHOW VARIABLES LIKE 'collation_server';
SHOW VARIABLES LIKE 'lower_case_table_names';
SHOW VARIABLES LIKE 'sql_mode';
SHOW VARIABLES LIKE 'time_zone';
SHOW VARIABLES LIKE 'system_time_zone';
SHOW VARIABLES LIKE 'default_storage_engine';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
~~~

Khi nguồn MySQL tự quản lý và đích là RDS managed, một số server variables **không sửa được**; inventory giúp nhận diện gap, không phải đề nghị cố bật những parameter bị cấm.

### 4.2. Lấy table metadata

~~~sql
-- Thay tên schema bằng tên được duyệt.
SELECT TABLE_SCHEMA,
       TABLE_NAME,
       ENGINE,
       TABLE_COLLATION,
       TABLE_ROWS,
       DATA_LENGTH,
       INDEX_LENGTH
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'learning_lab'
  AND TABLE_TYPE = 'BASE TABLE'
ORDER BY TABLE_NAME;

SELECT TABLE_NAME, COLUMN_NAME, ORDINAL_POSITION,
       DATA_TYPE, COLUMN_TYPE, IS_NULLABLE,
       COLUMN_DEFAULT, EXTRA, CHARACTER_SET_NAME,
       COLLATION_NAME, GENERATION_EXPRESSION
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'learning_lab'
ORDER BY TABLE_NAME, ORDINAL_POSITION;
~~~

`TABLE_ROWS` với InnoDB thường là **ước lượng**, không dùng như row count chính xác. Metadata size cũng có thể không cập nhật tức thời; dùng chúng để sizing sơ bộ và chọn bảng cần kiểm định sâu.

### 4.3. Các objects liên quan

~~~sql
-- Index composition và collation prefix lengths.
SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE,
       SEQ_IN_INDEX, COLUMN_NAME, SUB_PART, INDEX_TYPE
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA = 'learning_lab'
ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX;

-- Constraints và khóa tham chiếu.
SELECT CONSTRAINT_NAME, TABLE_NAME, CONSTRAINT_TYPE
FROM information_schema.TABLE_CONSTRAINTS
WHERE CONSTRAINT_SCHEMA = 'learning_lab';

SELECT TABLE_NAME, COLUMN_NAME, CONSTRAINT_NAME,
       REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME,
       ORDINAL_POSITION
FROM information_schema.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = 'learning_lab'
ORDER BY TABLE_NAME, CONSTRAINT_NAME, ORDINAL_POSITION;

-- Routines/triggers/events; quyền SELECT metadata phụ thuộc user.
SELECT ROUTINE_NAME, ROUTINE_TYPE
FROM information_schema.ROUTINES
WHERE ROUTINE_SCHEMA = 'learning_lab';

SELECT TRIGGER_NAME, EVENT_OBJECT_TABLE, ACTION_TIMING,
       EVENT_MANIPULATION, DEFINER
FROM information_schema.TRIGGERS
WHERE TRIGGER_SCHEMA = 'learning_lab';

SELECT EVENT_NAME, STATUS, TIME_ZONE
FROM information_schema.EVENTS
WHERE EVENT_SCHEMA = 'learning_lab';
~~~

Query trả về rỗng **không chứng minh object không tồn tại** nếu tài khoản thiếu quyền xem metadata. Phải đối chiếu quyền user, object counts và kết quả từ account inventory/DBA được cấp quyền.

### 4.4. Chụp DDL canonical

~~~sql
SHOW CREATE DATABASE learning_lab;
SHOW CREATE TABLE learning_lab.course;
SHOW CREATE TABLE learning_lab.submission;
SHOW CREATE VIEW learning_lab.v_recent_submission;
~~~

`SHOW CREATE VIEW` chỉ chạy nếu view tồn tại và user có quyền. Stored routines/triggers/events dùng `SHOW CREATE PROCEDURE/FUNCTION/TRIGGER/EVENT` theo MySQL. Cần chuẩn hóa auto-generated names, tablespace/DEFINER, engine options trước khi diff; diff text thô có thể báo sai vì thứ tự/format DDL khác nhau.

### 4.5. PostgreSQL tương đương

~~~sql
-- Chạy bằng psql hoặc client PostgreSQL có quyền.
SELECT current_setting('server_version') AS server_version;
SHOW server_encoding;
SHOW lc_collate;
SHOW TimeZone;
SHOW standard_conforming_strings;

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;

SELECT table_name, column_name, ordinal_position,
       data_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;
~~~

PostgreSQL metadata/DDL conventions khác MySQL; `SHOW CREATE TABLE` **không phải lệnh PostgreSQL chuẩn**. Sử dụng `pg_dump --schema-only` hoặc catalogs/`psql \d` trong môi trường có quyền phù hợp và so sánh kết quả được normalize.

## 5. Data types: “cùng tên” không chắc cùng semantics

### 5.1. Ma trận kiểm tra kiểu dữ liệu

| Nguồn | Đích hoặc rủi ro | Bài test cần có |
| --- | --- | --- |
| MySQL `TINYINT(1)` | Thường dùng cho boolean; JDBC/JPA có thể ánh xạ khác | true/false/NULL, schema constraints |
| MySQL `UNSIGNED BIGINT` | PostgreSQL `BIGINT` signed có thể không chứa hết miền | Max unsigned value và overflow |
| `DECIMAL(p,s)` | Precision/scale có thể thay do mapping | Amount lớn, fractional rounding |
| `FLOAT/DOUBLE` | Sai số nhị phân, order/aggregation khác | Tolerance, NaN/Infinity nếu engine cho phép |
| `DATETIME` | Không mang timezone; driver parse theo convention | DST, local time, historical values |
| `TIMESTAMP` | Có conversion timezone tùy engine/session | UTC round trip, boundary dates |
| `DATE` | Zero dates trong MySQL legacy có thể invalid ở đích | `0000-00-00`, date range |
| `VARCHAR/TEXT` | Encoding/collation khác có thể đổi bytes/unique | Unicode Vietnamese, emoji, accents |
| `BINARY/VARBINARY/BLOB` | Không tự chuyển thành text mà không đổi bytes | Hex/hash digest trước/sau |
| `JSON` | MySQL JSON vs PostgreSQL json/jsonb vs text | Duplicate keys, null, number, index/path ops |
| `ENUM/SET` | Không có mapping 1-1 sang mọi engine | Allowed values, sorting, invalid values |
| Geometry/spatial | SRID/index/function support thay đổi | Sample geometry + spatial queries |
| `AUTO_INCREMENT` / identity | Target sequence/identity & next value | Insert mới sau cutover, concurrent generation |
| Generated columns | SQL expressions/deterministic constraints khác | Values, DDL syntax, indexing |
| Default expressions | `CURRENT_TIMESTAMP`, functions, implicit defaults | Insert không truyền field |
| Nullability | Engine/driver xử lý NULL & empty string khác | Null/empty/whitespace và unique |

### 5.2. Ví dụ DECIMAL và overflow

Nếu source MySQL dùng:

~~~sql
CREATE TABLE invoice_demo (
  id BIGINT UNSIGNED NOT NULL PRIMARY KEY,
  total_amount DECIMAL(20,4) NOT NULL
);
~~~

Khi chuyển sang PostgreSQL, cần chọn target type sau khi phân tích miền: `BIGINT` signed không chứa giá trị tới **18.446.744.073.709.551.615** của MySQL unsigned BIGINT; PostgreSQL `BIGINT` tối đa **9.223.372.036.854.775.807**. Có thể cần `NUMERIC(20,0)` hoặc đổi key design, đồng thời sửa Java mapping/API.

Tương tự, tiền phải dùng `DECIMAL/NUMERIC` và `BigDecimal`; không tự đổi thành `DOUBLE` cho tiện di chuyển.

### 5.3. CHAR/VARCHAR và encoding

Nguồn `latin1` hoặc `utf8mb3` sang `utf8mb4` có thể **tăng bytes/index length** và làm lộ ký tự không decode được. Nếu collation chuyển từ case-sensitive sang case-insensitive, `CourseA` và `coursea` có thể trở thành cùng một giá trị đối với unique index. Nếu chuyển accent sensitivity, các chuỗi có dấu và không dấu cũng có thể xung đột theo collation.

**Không chạy `ALTER ... CONVERT TO CHARACTER SET` trên production để thử**: có thể rebuild table, lock, thay bytes/compare semantics và không dễ rollback.

### 5.4. JSON chuyển engine

MySQL `JSON_EXTRACT(...)` và PostgreSQL `jsonb_extract_path(...)` hoặc operators `->` / `->>` không đồng nhất API. Còn khác biệt về:

- Chấp nhận duplicate JSON keys và ordering.
- SQL NULL khác JSON null.
- Number precision/serialization.
- Generated/path indexes và optimizer.
- Cách JDBC bind JSON.

Đánh giá JSON là **schema + query + application behavior**, không chỉ table DDL.

## 6. Charset, collation, timezone và identifier case

### 6.1. Collation tạo lỗi khó phát hiện

Hai dữ liệu được coi là distinct trong source có thể collide ở destination:

~~~text
Source (case-sensitive): user_code = 'ABC' và 'abc' khác nhau.
Destination (case-insensitive): hai giá trị có thể so sánh bằng nhau.
Consequence: UNIQUE(user_code) có thể không tạo hoặc fail insert.
~~~

Kiểm tra **collation thực** của column và target, không đoán mọi MySQL 8.0 đều dùng một collation.

Với MySQL 5.7 → 8.0, `utf8mb4_0900_ai_ci` là collation MySQL 8.0; nếu đi ngược 8.0 → 5.7 không thể dùng collation này như cũ. Dữ liệu tiếng Việt, emoji và ký tự Unicode kết hợp cần regression tests cụ thể.

### 6.2. Timezone và boundary values

Chỉ ghi server timezone là chưa đủ. Phải so sánh:

- OS/system timezone, database session timezone.
- MySQL `TIMESTAMP` conversion vs `DATETIME` không gắn múi giờ.
- Java `Instant`, `OffsetDateTime`, `LocalDateTime` và JDBC timezone.
- Các mốc DST nếu nghiệp vụ có người dùng toàn cầu.
- Event scheduler/cron timezone và reports query windows.

Ví dụ một bài nộp vào **2026-11-29 00:05 giờ Việt Nam** tương ứng **2026-11-28 17:05 UTC**. Nếu tự coi `DATETIME` là UTC trong khi nguồn lưu local time, hệ thống có thể chuyển điểm nộp bài sang sai ngày.

**Khuyến nghị thiết kế:** lưu thời điểm bằng semantic UTC rõ ràng; lưu timezone logic riêng khi cần hiển thị. Migration phải bảo toàn nghĩa của dữ liệu lịch sử, không ép đổi timezone không kiểm soát.

### 6.3. Object names và case sensitivity

MySQL `lower_case_table_names` kết hợp filesystem/platform có thể khiến:

~~~text
Nguồn có tables: Course / course
Đích case-insensitive: tên bị xung đột
~~~

Ngoài ra SQL mapper của Java có thể gửi `SELECT * FROM Course` trong khi DDL đích tạo `course`. **Không tùy ý đổi `lower_case_table_names` trên MySQL 8.0 instance đã khởi tạo**; phải chọn strategy khi provision đích và test trên target engine.

DTS cung cấp tùy chọn **Capitalization of Object Names in Destination Instance** và **Object Name Mapping** ở những scenario hỗ trợ. Ghi mapping thành manifest và test ORM naming strategy/JDBC metadata lookup sau migration.

### 6.4. Reserved words, identifier quoting và SQL mode

Ví dụ MySQL legacy có column `rank`, `groups` hoặc `order` không quote đúng; một upgrade hoặc engine khác có thể xem tên là keyword.

- Liệt kê identifiers và so sánh danh sách reserved words của source/target version.
- Test SQL với backticks cho MySQL và double quotes cho PostgreSQL, không coi hai ký hiệu tương đương.
- So sánh `sql_mode` như strict mode, `ONLY_FULL_GROUP_BY`, zero-date handling.
- Kiểm tra application queries: `GROUP BY`, implicit casts, comparison of strings/numbers và pagination semantics.

Không dùng `SET sql_mode=''` trên production để che lỗi query mà chưa phân tích hậu quả correctness.

## 7. Keys, constraints và indexes: điều kiện cho cả migration lẫn CDC

### 7.1. Khóa chính và unique keys

Một bảng không có primary key (PK) có thể vẫn nhận full copy, nhưng incremental UPDATE/DELETE, conflict detection và row-level verification có thể kém tin cậy hoặc chậm tùy DTS scenario.

Theo tài liệu **DTS Migration scenarios** cập nhật **22/09/2026**, nên tránh UPDATE/DELETE thường xuyên trên bảng thiếu PK. Tài liệu **Configure data verification** cập nhật **12/10/2026** nêu DTS không kiểm tra một bảng **hơn 10.000 rows và không có PK/unique index**; incremental verification không hỗ trợ bảng thiếu cả PK lẫn unique constraint.

**Inventory bảng thiếu PK** trong MySQL:

~~~sql
SELECT t.TABLE_SCHEMA, t.TABLE_NAME
FROM information_schema.TABLES AS t
WHERE t.TABLE_SCHEMA = 'learning_lab'
  AND t.TABLE_TYPE = 'BASE TABLE'
  AND NOT EXISTS (
    SELECT 1
    FROM information_schema.TABLE_CONSTRAINTS AS c
    WHERE c.CONSTRAINT_SCHEMA = t.TABLE_SCHEMA
      AND c.TABLE_NAME = t.TABLE_NAME
      AND c.CONSTRAINT_TYPE = 'PRIMARY KEY'
  )
ORDER BY t.TABLE_NAME;
~~~

**Không thêm PK tự động chỉ để DTS pass**: key phải unique với dữ liệu đang tồn tại, đồng thời phù hợp logic Java và child foreign keys.

### 7.2. Kiểm tra duplicates trước khi thêm unique constraint

Ví dụ bảng `student_account` nguồn cho phép email chỉ khác chữ hoa/thường:

~~~sql
-- Kiểm tra trên bản sao lab, không tạo index trên production.
SELECT LOWER(TRIM(email)) AS normalized_email,
       COUNT(*) AS occurrence_count
FROM learning_lab.student_account
WHERE email IS NOT NULL
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1
ORDER BY occurrence_count DESC;
~~~

Mục tiêu là tìm các giá trị **có nguy cơ va chạm dưới một quy tắc normalization cụ thể**. Đây chưa phải mô phỏng chính xác mọi collation Unicode của đích; cần kiểm tra bằng **target engine/collation thật** và sample dữ liệu thử.

Không “sửa” bằng cách tự xóa các rows trùng; phải có business owner xác định row hợp lệ, reference repair và audit trail.

### 7.3. Index length và byte limits

Index trên `VARCHAR(255) utf8mb4` có thể dùng tới 4 bytes/ký tự, cộng multi-column key. Giới hạn kích thước index phụ thuộc **InnoDB row format, page size, engine version và cấu hình target**; mức 3072 bytes thường gặp trong những cấu hình hiện đại nhưng **không phải bất biến cho mọi version**.

Ví dụ:

~~~sql
-- Ý tưởng cấu trúc, phải tạo trên target lab để xác nhận giới hạn thật.
CREATE TABLE example_index (
  id BIGINT PRIMARY KEY,
  external_ref VARCHAR(1000) CHARACTER SET utf8mb4 NOT NULL,
  INDEX idx_external_ref (external_ref(191))
) ENGINE=InnoDB;
~~~

Dùng prefix index `external_ref(191)` làm giảm chiều dài index, nhưng **không bảo đảm unique toàn cột** nếu index chỉ so sánh prefix. Không thay UNIQUE full column bằng UNIQUE prefix mà không phân tích collision và query patterns.

Khi target có index length limitation, hướng xử lý có thể là:

- Sửa key length sau khi đo max thực.
- Dùng generated hash column để tra cứu, nhưng phải giữ collision check so sánh full value.
- Chọn representation ngắn/opaque ID phù hợp.
- Thay encoding hoặc index design nếu business cho phép.
- Xây table/index trên target test và so sánh query plans.

### 7.4. Foreign keys và thứ tự phụ thuộc

Một migration có thể thất bại khi child table được tạo/nạp dữ liệu trước parent. Tạo FK có thể kiểm tra dữ liệu hiện có và gây DDL locks. Cần dựng **dependency graph**:

~~~mermaid
flowchart LR
    COURSE["course"] --> ASSIGN["assignment"]
    STUDENT["student"] --> SUBMIT["submission"]
    ASSIGN --> SUBMIT
    SUBMIT --> GRADE["grade_audit"]
    STUDENT --> GRADE
~~~

Cần đánh giá:

- FK referencing table/column có tồn tại tại đích không.
- Data types, signedness, charset/collation và độ dài tương thích.
- `ON DELETE CASCADE`, `RESTRICT` và update behavior có giống không.
- Có orphan rows ở source dù DDL không khai báo FK không.
- Có FK cycles/self-references, application transaction ordering và bulk load impact không.

Kiểm tra orphan dữ liệu giả:

~~~sql
-- Chỉ dùng lab; trên bảng lớn cần xem index và EXPLAIN trước.
SELECT s.student_id, COUNT(*) AS missing_parent_refs
FROM learning_lab.submission AS s
LEFT JOIN learning_lab.student AS st
  ON st.id = s.student_id
WHERE st.id IS NULL
GROUP BY s.student_id
ORDER BY missing_parent_refs DESC
LIMIT 50;
~~~

Không bật/tắt `foreign_key_checks` tùy tiện để bỏ qua lỗi và coi migration thành công: có thể chuyển dữ liệu orphan, khiến logic ứng dụng sai. Nếu workflow cần hoãn FK creation cho bulk load, phải có bước **validate/recreate constraints** với kết quả định lượng.

### 7.5. CHECK, DEFAULT và generated columns

MySQL 5.7 và MySQL 8.0 khác nhau trong mức enforcement của CHECK constraints; PostgreSQL có semantics riêng. Nếu target bắt đầu thực thi một CHECK từng bị nguồn bỏ qua, INSERT/UPDATE có thể fail.

- Test `CHECK(score BETWEEN 0 AND 100)` trên target và dữ liệu lịch sử.
- Test default value khi INSERT bỏ trống column.
- Generated column: SQL expression, deterministic functions, stored/virtual behavior.
- Nullable unique keys: NULL handling có thể khác trong chuyển engine/công cụ verification.
- Foreign keys/constraints có thể trở thành nguyên nhân DDL failure sau khi schema auto-convert.

**Tạo DDL thành công không đảm bảo dữ liệu cũ thỏa constraints**; cần profile trước.

### 7.6. Partitioned tables và query compatibility

Một bảng phân vùng theo tháng có thể:

- Dùng partitioning syntax/engine khác.
- Có restrictions về unique indexes chứa partition key.
- Bị lệch dữ liệu khi chuyển dates/timezone.
- Gây query-plan regression nếu target không prune partitions tương đương.
- Cần thay retention job/partition maintenance.

Kiểm tra partition metadata:

~~~sql
SELECT TABLE_NAME, PARTITION_NAME,
       PARTITION_METHOD, PARTITION_EXPRESSION,
       PARTITION_DESCRIPTION
FROM information_schema.PARTITIONS
WHERE TABLE_SCHEMA = 'learning_lab'
  AND PARTITION_NAME IS NOT NULL
ORDER BY TABLE_NAME, PARTITION_ORDINAL_POSITION;
~~~

Không giả định DTS sẽ tự tạo mọi partition đúng target dialect hoặc tiếp tục đồng bộ mọi `ALTER TABLE PARTITION` trong CDC; kiểm tra supported DDL theo **migration scenario**.

## 8. Non-table objects: View, Trigger, Routine, Event và quyền

### 8.1. Vì sao các objects này dễ bị bỏ sót?

DTS hỗ trợ schema migration cho **một tập object tùy scenario**; khi chỉ chọn tables/columns, các objects khác như views/triggers/routines có thể không nằm trong Selected Objects. Nếu chỉ kiểm tra tables đã xuất hiện, migration có thể thiếu logic kiểm tra điểm, audit hay email notification được cài trong trigger/event scheduler.

| Object | Kiểm tra nguồn | Rủi ro tại đích |
| --- | --- | --- |
| View | View DDL, dependencies, DEFINER | Missing table, dialect functions, privilege |
| Trigger | Timing/event, source grants, side effects | Ghi trùng trong incremental replay |
| Procedure/function | SQL/PL dialect, cursors, exception handlers | Unsupported syntax/runtime behavior |
| Event scheduler | Frequency, timezone, enabled flag | Job chạy hai lần hoặc không chạy |
| Account/grant | Roles, DEFINER, access scopes | Migration account thiếu quyền; security drift |
| Sequence/identity | Current value, next ID | Duplicate ID sau cutover |
| Extension/UDF | Binary/runtime, superuser requirements | Managed RDS không cho cài extension tùy ý |
| Materialized view | Refresh jobs/indexing | Không tồn tại/khác engine |

### 8.2. Trigger là rủi ro dữ liệu, không chỉ DDL

Tài liệu **Configure trigger synchronization or migration** cập nhật **21/08/2026** cảnh báo: nếu trigger chạy ở destination trong lúc DTS full/incremental replication, **cùng một thay đổi nguồn có thể sinh side effect hai lần**.

~~~mermaid
sequenceDiagram
    participant APP as Source App
    participant SRC as Source MySQL
    participant DTS as Alibaba Cloud DTS
    participant DST as Target RDS
    APP->>SRC: INSERT submission
    SRC->>SRC: Trigger writes grade_audit
    SRC-->>DTS: Replicated row events
    DTS->>DST: Apply submission row
    Note over DST: Target trigger may fire here
    DST->>DST: Trigger writes duplicate audit row
    DTS->>DST: Apply source grade_audit row
    Note over DST: Conflict / duplicate / data divergence
~~~

**Cách xử lý phải theo target engine và DTS scenario**:

- Inventory source triggers, dependencies và side effects.
- Xem `Method to Migrate Triggers in Source Database`.
- Một số MySQL/MariaDB scenario cho **Automatically Migrate**, DTS thêm điều kiện để trigger đích **không chạy mặc định** trong giai đoạn replication.
- Một số engine nên dùng **Manual Migration**, kích hoạt trigger sau cutover khi đã ngừng apply dữ liệu và được kiểm thử.
- Không tự tạo trigger sớm ở destination để “đủ schema” nếu có nguy cơ double execution.

Theo DTS FAQ, thiếu quyền đọc metadata như `EVENT` hoặc `SELECT` trên `information_schema.TRIGGERS` có thể khiến trigger không được migrate. Cần kiểm tra privilege của account trong scope được duyệt và xác minh danh sách trigger tại target.

### 8.3. DEFINER/SECURITY INVOKER

MySQL view/procedure/trigger có thể chứa `DEFINER='root'@'%'`. Tài khoản này có thể không tồn tại trên RDS, hoặc không được phép có privilege cao tương đương.

Giải pháp:

1. Inventory DEFINER và quyền cần thiết.
2. Map sang service account target quyền tối thiểu.
3. Đổi definition/security mode khi hợp lệ và test.
4. Không tạo target root/superuser chỉ để schema DDL chạy.
5. Kiểm thử caller permissions của Spring Boot và batch jobs.

### 8.4. Stored routines / Oracle PL/SQL

Với heterogeneous migration từ Oracle, không đủ đổi tên `NUMBER` thành `DECIMAL`. Phải đánh giá:

- Packages, exception handling, cursor semantics.
- Functions/procedures giao tiếp với ứng dụng.
- Sequences và `NEXTVAL`/`CURRVAL`.
- Synonyms, cross-schema references, DB links.
- Transaction isolation và autonomous transactions.
- Scheduler jobs và logic thông báo.
- SQL dialect/optimizer hints, pagination/merge.

**ADAM** có thể đánh giá compatibility của objects/SQL và chuyển đổi một phần supported scope; những điểm không tương thích vẫn cần DBA/app team sửa, test. Không kỳ vọng ADAM tự thay thế toàn bộ nghiệp vụ Oracle.

### 8.5. Scheduler chạy hai nơi

Nếu source database có MySQL Event Scheduler hoặc Oracle DBMS_SCHEDULER job và target cũng được bật trước cutover, công việc hàng ngày có thể chạy **cả ở nguồn và đích**, tạo dữ liệu trùng hoặc gọi external API hai lần.

Đặt **scheduler ownership plan**:

~~~text
Before cutover: Source scheduler enabled, target scheduler disabled.
During CDC:     Target triggers/events reviewed; no duplicate side effects.
At cutover:     Freeze source writer and scheduler as approved.
After cutover:  Validate target, then enable target scheduler once.
Rollback:       Disable target scheduler before re-enabling source.
~~~

Không chỉ kiểm tra SQL tables; audit các job ngoài database như Airflow, Spring `@Scheduled`, EventBridge, SAE Jobs, cron trên ECS.

## 9. DDL portability, dialect và quyền quản trị

### 9.1. MySQL 5.7 → 8.0: các điểm hay thay đổi

- Reserved words, removed/changed syntax và `sql_mode`.
- Default charset/collation và case sensitivity.
- Removed/deprecated data types hoặc functions.
- Authentication plugins/JDBC driver compatibility.
- Index/partition behavior và generated columns.
- View/routine DEFINER permissions.
- Trigger/event privileges.
- Zero-date, implicit conversion và default value enforcement.
- MySQL JDBC Connector/J version, TLS và server timezone.
- Query execution plan/optimizer changes.

Không ép đổi toàn bộ DDL trước khi xác định target exact minor version và scope. Một migration **cùng engine** vẫn cần application regression.

### 9.2. DDL được auto-convert cần review

Một tool có thể chuyển:

~~~text
Oracle NUMBER(19,0)  →  Target NUMERIC(19,0) / BIGINT after range analysis
Oracle VARCHAR2(200) →  Target VARCHAR(...) with encoding/length analysis
Oracle DATE          →  Target DATE/TIMESTAMP (not 1:1 semantics by default)
MySQL AUTO_INCREMENT →  PostgreSQL identity/sequence strategy
~~~

Đây là **mappings cần đánh giá**, không phải rules universal. Ví dụ Oracle `DATE` chứa cả ngày và giờ, còn PostgreSQL `DATE` chỉ lưu ngày; nếu tự map Oracle DATE sang PostgreSQL DATE, phần giờ sẽ mất. Cần hiểu semantics từ ứng dụng và dữ liệu thật.

### 9.3. Changes nên áp dụng ở đâu?

| Phương án | Phù hợp khi | Trade-off |
| --- | --- | --- |
| Sửa DDL source trước migration | Thay đổi tương thích ngược, giảm nhiều chuyển đổi đích | Rủi ro ảnh hưởng production cũ |
| Chuyển schema sang target ở staging | Heterogeneous migration, cần test riêng | Cần mapping/CDC hỗ trợ |
| Transform qua DTS/ADAM | Scenario và object type hỗ trợ | Không bao phủ mọi SQL/business behavior |
| Dùng DMS Schema Synchronization | Cần đưa target schema tương đồng theo engine/scope | DDL có thể xóa column data; không chuyển row data |
| Điều chỉnh ứng dụng theo expand/contract | Cả phiên bản cũ và mới cần chạy song song | Tốn thời gian triển khai nhưng dễ rollback |

Ưu tiên cách **reversible, testable và được review**; không thay production source schema phá vỡ client chỉ vì target yêu cầu.

### 9.4. DDL drift trong lúc migration

Nếu schema source thay đổi sau khi assessment:

- Báo cáo compatibility có thể **stale**.
- DTS incremental DDL support **phụ thuộc scenario/operation**.
- Một ALTER COLUMN hoặc rename có thể gây CDC failure/difference.
- DMS Schema Version có thể phát hiện drift và cho compare.
- ADAM hỗ trợ so sánh lại source schema/metadata để nhận diện changes trong supported workflow.

**Thiết lập schema freeze hoặc change control** từ lúc chốt baseline đến cutover, hoặc quy định rõ quy trình đánh giá lại khi có DDL mới.

## 10. Data profiling trước khi thử nạp dữ liệu

### 10.1. Vì sao đánh giá schema cần nhìn vào dữ liệu thật?

DDL source `email VARCHAR(255) NOT NULL` không chứng minh mọi email có value chuẩn, không bị trùng khi đổi collation hoặc UTF-8 compatible. Một schema có CHECK không enforced trên nguồn có thể chứa rows vi phạm khi đích enforce.

Data profiling cần thực hiện **trên sample có kiểm soát hoặc snapshot test**, có quyền và tránh làm chậm source.

### 10.2. Bộ kiểm tra dữ liệu đại diện

| Nhóm | Câu hỏi | Kỹ thuật |
| --- | --- | --- |
| Cardinality | Có duplicate business key? | GROUP BY / unique probe |
| Nullability | Có NULL trái target constraints? | COUNT NULL |
| Range | MAX/MIN có vượt type đích? | MIN/MAX, percentile |
| Length | Chuỗi có vượt VARCHAR/index limit? | CHAR_LENGTH/OCTET_LENGTH |
| Charset | Có ký tự invalid hoặc mojibake? | Round-trip samples, conversion |
| Time | Có zero dates, DST ambiguity, timezone mixing? | Range/date samples |
| Referential integrity | Có child rows không có parent? | LEFT JOIN orphan check |
| JSON | Có JSON malformed, null/missing/key khác? | JSON validation, path tests |
| Enumeration | Có enum values không còn hợp lệ? | DISTINCT, frequency |
| Precision | Số tiền có cần scale lớn hơn đích? | Decimal boundary tests |
| Sensitive | Có PII/regulated data không? | Discovery/classification/masking |
| Volume | Largest tables và change rate? | Metadata + sampled counts/log metrics |

### 10.3. SQL profile MySQL trên bảng lab

~~~sql
-- Các bảng giả định có columns id, email, score, created_at.
-- Đọc trên database test; production cần limit/index/EXPLAIN.

SELECT COUNT(*) AS total,
       SUM(email IS NULL) AS null_emails,
       MAX(CHAR_LENGTH(email)) AS max_chars,
       MAX(OCTET_LENGTH(email)) AS max_bytes
FROM learning_lab.student_account;

SELECT LOWER(TRIM(email)) AS candidate_key,
       COUNT(*) AS cnt
FROM learning_lab.student_account
WHERE email IS NOT NULL
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1
ORDER BY cnt DESC
LIMIT 100;

SELECT MIN(score) AS min_score,
       MAX(score) AS max_score,
       SUM(score < 0 OR score > 100) AS out_of_range
FROM learning_lab.submission;
~~~

Với hàng trăm triệu rows, `COUNT(*)`/aggregation có thể gây full scans; chạy trên **replica/snapshot**, chọn sampling/online profiling được phê duyệt, hoặc đặt budget/throttle.

### 10.4. Tính bytes và Unicode

`CHAR_LENGTH(text)` đo ký tự theo MySQL; `OCTET_LENGTH(text)` đo bytes. Một `VARCHAR(255)` utf8mb4 có thể chứa 255 ký tự nhưng sử dụng nhiều hơn 255 bytes.

Giới hạn index phụ thuộc **bytes** và có thể phụ thuộc collation/row format. Khi chuyển từ latin1 sang utf8mb4, tạo index trên target thật là bài test bắt buộc.

### 10.5. Profile data không thay data verification

Profiling nói “source có rủi ro gì”. Sau chuyển, **data verification** so sánh source/destination và phát hiện sai khác trong dữ liệu đã migrate. Hai kiểm tra khác nhau:

~~~text
Before migration: "Can this data fit target constraints and semantics?"
After migration:  "Did this data arrive correctly and remain consistent?"
~~~

Một schema được dựng thành công không đảm bảo toàn bộ dữ liệu có thể nạp; một full-data copy hoàn tất không đảm bảo ứng dụng xử lý đúng.

## 11. DTS: Migration Assessment khác Precheck như thế nào?

### 11.1. Các lựa chọn trên DTS Console 2026

Tài liệu **Configure a data migration task by using the new DTS console** cập nhật **12/10/2026** hướng dẫn:

1. Mở **DTS Console → Data Migration**, chọn region.
2. Chọn **Create Task**, dùng New Configuration Page nếu hiển thị.
3. Chọn source/target database types, access method, endpoints và credentials.
4. **Test Connectivity and Proceed**.
5. Trong **Migration Types** bật **Schema Migration**, cùng Full/Incremental nếu cần.
6. Chọn objects (database/schema/table/column) và object name mapping.
7. Bật **Enable Migration Assessment = Yes** khi lựa chọn hỗ trợ.
8. Review target table name conflict mode và capitalization.
9. Chọn Advanced Settings, throttling, monitoring, data verification.
10. **Save Task Settings and Precheck**, đọc **Assessment Result** và failures.
11. Nếu precheck và **nội bộ acceptance gates** pass, mới mua/start DTS instance.

Trường **Enable Migration Assessment** có thể không xuất hiện nếu không chọn Schema Migration; không phải setting toàn cục áp dụng cho mọi migration scenario.

### 11.2. Các mục assessment cụ thể

Theo DTS, Migration Assessment kiểm tra một số điều kiện như:

- **Index length** tương thích với đích hay không.
- **Stored procedures** và khả năng dựng object.
- **Dependent tables/objects**.
- Các đối tượng schema khác theo source/target scenario.

**Không suy luận assessment tự phân tích đầy đủ business SQL, JPA, PII, performance hay data quality**. Những việc đó nằm trong inventory/profiling, ADAM application assessment (khi phù hợp) và test.

### 11.3. Ba trạng thái đánh giá khác nhau

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| DTS **Precheck Failed** | Task chưa được phép start | Sửa check item, chạy lại |
| DTS **Precheck Passed nhưng Assessment có risks** | Công cụ cho phép start nhưng schema có vấn đề | **No-Go nội bộ** tới khi risk critical được giải quyết |
| **Precheck Passed + Assessment clean** | Điều kiện công cụ tốt | Vẫn chạy migration rehearsal và application tests |

Không bỏ qua warning chỉ để precheck lên 100%. Hướng dẫn DTS cảnh báo việc **Ignore** có thể dẫn tới inconsistent data. Mọi exception phải được duyệt, ghi owner và biện pháp kiểm chứng.

### 11.4. Conflict table mode đặc biệt nguy hiểm

DTS có:

- **Precheck and Report Errors**: nếu destination đã có cùng tên table, task có thể báo conflict.
- **Ignore Errors and Proceed**: bỏ qua conflict check.

Theo DTS, nếu source/destination có PK/unique trùng:

- Trong **full migration**, existing target record có thể được **giữ** và source record bị bỏ.
- Trong **incremental migration**, target record có thể bị **ghi đè** bởi source change.
- Schema khác nhau có thể tạo partial sync/failure.

Vì vậy **không dùng Ignore Errors and Proceed như cách “sửa lỗi nhanh”**. Có thể chọn clean target database được cấp quyền, hoặc object-name mapping, nhưng tránh DROP/TRUNCATE nếu chưa backup và được approve.

### 11.5. Source/Destination permissions

Ví dụ **RDS MySQL → RDS MySQL** ở DTS new console yêu cầu source account có **SELECT, REPLICATION CLIENT, REPLICATION SLAVE** trên scope cần; destination account có read/write permissions. Schema objects/trigger migration có thể yêu cầu quyền metadata bổ sung.

Quyền thực tế tùy engine/scenario; **không cấp SUPER/AdministratorAccess tùy tiện**. Kiểm tra đúng permissions từ tài liệu source/destination combination.

### 11.6. Mạng và firewall changes

Khi DTS Test Connectivity, công cụ có thể **thêm DTS server CIDR vào RDS whitelist hoặc ECS Security Group** theo access method. Đây là thay đổi security posture cần review:

- Source/destination VPC/region và VPN/CEN routing.
- DB accounts scoped, TLS, secret rotation.
- Whitelist rules được log và cleanup sau migration.
- Không mở database toàn Internet.
- Security review trước khi dùng external/on-prem endpoints.

### 11.7. Thứ tự di chuyển theo DTS

~~~mermaid
flowchart LR
    A["Schema Migration"] --> B["Full Data Migration"]
    B --> C["Incremental Data Migration / CDC"]
    C --> D["Data Verification"]
    D --> E["Lag near zero + approved cutover"]
~~~

Tài liệu DTS định nghĩa **Schema Migration**, **Full Data Migration**, **Incremental Data Migration** là ba loại. Với full-only, tránh source writes trong thời gian copy để không bị thiếu dữ liệu. Với near-zero downtime, chọn cả ba trong scenario hỗ trợ, nhưng **không cam kết zero downtime trong mọi trường hợp**: cutover vẫn cần writer freeze, lag catch-up, client reconnect và business validation.

Incremental migration **chạy liên tục** cho đến khi được stop/release; không mặc định task sẽ tự kết thúc.

## 12. DMS và ADAM: governance và heterogeneous conversion

### 12.1. DMS Schema Versioning

**Data Management (DMS)** lưu **schema versions** sau các DDL changes thực hiện qua DMS; versions có thể download/compare/restore theo workflow. Tài liệu **Manage schema versions** cập nhật **20/06/2026** lưu ý: nếu DDL được tạo **bên ngoài DMS**, cần **synchronize metadata** để DMS chụp baseline mới.

Trước migration:

1. Chụp source schema version.
2. Dùng DMS data dictionary/metadata để xem objects.
3. Lưu hash/diff/commit version của DDL trong migration ticket.
4. Chặn không kiểm soát schema drift.
5. Sau khi target schema tạo xong, chụp version đích và so sánh.

### 12.2. DMS Schema Synchronization không chuyển row data

Tài liệu DMS **Synchronize schemas** cập nhật **28/03/2026** nêu:

- So sánh schema của hai databases và **generate DDL** để làm đồng nhất.
- **Không chuyển row data**.
- Source có table, đích chưa có → có thể tạo table.
- Table có ở cả hai → có thể thêm/xóa fields theo difference.
- Đích có table mà source không có → DMS **không xóa table đích**.
- **Xóa column có thể xóa vĩnh viễn dữ liệu trong column** khi apply.

Workflow: **configure ticket → analyze schemas → approval → review SQL → execute**. Khi không bật destination execution capability, DMS có thể compare nhưng không execute.

**Hệ quả:** DMS Schema Synchronization là công cụ quản trị **DDL drift**, không thay DTS Full/Incremental Migration. Không bấm synchronize lên destination có data quan trọng trước khi đọc generated SQL.

### 12.3. DMS Schema Design và repair

- **Schema Design**: review DDL theo R&D standard và promote từ dev/test sang production có approval.
- **Repair table inconsistency**: compare table schema rồi đề xuất DDL đóng gap.
- **Schema Versioning**: lưu bản history và audit.
- **Schema Synchronization**: thực thi DDL phù hợp scope.
- DMS có thể hỗ trợ MySQL, PostgreSQL, SQL Server và các loại khác theo trang tính năng; mỗi workflow có supported types/permissions riêng.

Những công cụ này không giải quyết tự động câu SQL Spring Boot sử dụng không còn hợp lệ trên target engine.

### 12.4. ADAM: đánh giá Oracle và SQL compatibility

Theo **ADAM Overview** cập nhật **28/03/2026**, ADAM tập trung kịch bản **Oracle database → cloud** và cung cấp:

- Source database profiling/collection.
- Destination database recommendations.
- Target **object compatibility** và **SQL compatibility**.
- Mức độ có thể **automatically convert** và những điểm phải manual transform.
- Risk estimates, migration workload/cost estimates.
- Cloud migration plan, schema transformation/correction.

Tài liệu các workflow có thể nêu thêm các source versions khác nhau; dùng **scope mới nhất của chính ADAM feature** thay vì mặc định mọi engine đều được hỗ trợ. Ví dụ Oracle 11g → PolarDB Oracle-compatible có workflow đánh giá phù hợp hơn so với chỉ chạy DTS precheck.

### 12.5. Đọc Compatibility Score đúng cách

Giả sử ADAM báo:

~~~text
Schema objects scanned:       800
Compatible/direct+auto:       720
Manual/incompatible:           80
Object compatibility:          90%

SQL statements sampled:     2.000
Direct/convertible:         1.700
Incompatible:                300
SQL compatibility:            85%
~~~

**Tất cả số là minh họa**. 90% compatible không có nghĩa 90% production request chạy đúng: 1 procedure không tương thích có thể là payment/grade path cực kỳ quan trọng.

Đặt risk severity dựa vào **business criticality, call frequency, transformation effort và data impact**, không xếp theo count objects đơn thuần.

### 12.6. ADAM assessment data có giới hạn coverage

ADAM có thể phân tích SQL statements được thu thập từ database/log hoặc application assessment theo workflow. Một stored procedure hiếm chạy mỗi quý hoặc SQL chỉ phát sinh khi có sự cố có thể không xuất hiện trong sample.

Cần kết hợp:

- Static analysis repository/JPA native queries.
- Production query logs được phép thu thập/anonymize.
- Scheduled jobs/reporting queries.
- Regression/contract tests.
- Manual review những paths có rủi ro cao.

### 12.7. Phân biệt kết quả của các công cụ

~~~text
DTS Migration Assessment:
  "Schema elements supported for this DTS task?"

DTS Precheck:
  "Can the DTS task start under these technical conditions?"

DMS Compare:
  "What structural differences exist between two schema baselines?"

ADAM Assessment:
  "What object/SQL transformations may be needed for supported source/target?"

Application & data validation:
  "Will users and business operations behave correctly after migration?"
~~~

**Không có công cụ đơn lẻ trả lời thay được toàn bộ năm câu hỏi.**

## 13. Compatibility Matrix và xử lý những sai khác có rủi ro

### 13.1. Mỗi finding phải có owner, severity và bằng chứng

| ID | Đối tượng | Sai khác | Mức độ | Phương án xử lý | Acceptance evidence |
| --- | --- | --- | --- | --- | --- |
| SC-01 | `student_account.email` | Collation đích làm trùng unique email | P0 | Business owner quyết định canonical key | Target unique test, reconciliation |
| SC-02 | `submission.id` | Unsigned BIGINT vượt miền signed target | P0 | Chọn NUMERIC/ID mapping hợp lệ | Boundary insert/select |
| SC-03 | `grade_audit_trigger` | Trigger đích có thể ghi trùng trong CDC | P0 | Hoãn kích hoạt, kiểm thử replay | Duplicate count = 0 |
| SC-04 | `v_student_summary` | DEFINER không tồn tại | P1 | Map target service account least-privilege | View executes under app role |
| SC-05 | `idx_course_code` | Prefix/index length không tạo được | P1 | Redesign index/length + query plan | CREATE INDEX + EXPLAIN |
| SC-06 | Report SQL | MySQL function không tồn tại trên PostgreSQL | P1 | Rewrite native SQL/JPA mapping | Integration test parity |
| SC-07 | `event_log` | Thiếu PK cho incremental verification | P1 | Add stable key hoặc manual validation | DTS/validation coverage |
| SC-08 | Event scheduler | Chạy cả hai source/target | P0 | Single owner/cutover sequencing | One execution per logical run |

**Đây là findings giả định**, không phải vấn đề thực tế của một môi trường đã được kiểm tra.

### 13.2. Mức rủi ro không dựa vào số lượng objects

- **P0 / No-Go:** nguy cơ mất/sai dữ liệu, sai định danh, điểm thi/học phí, CDC/constraints không đáng tin.
- **P1 / No-Go trừ khi có phương án đã duyệt:** core API lỗi hoặc rollback không khả thi.
- **P2 / Có thể chấp nhận có điều kiện:** batch/report không thiết yếu có workaround, owner và deadline.
- **P3 / Theo dõi:** chênh lệch metadata/format không đổi business semantics, đã xác minh.
- **Unknown:** chưa test, không được tính là compatible.

ADAM có thể báo 97% objects compatible, nhưng 3% còn lại có thể là procedure tính điểm cuối kỳ; vẫn **No-Go**.

### 13.3. Định nghĩa “resolved”

Một issue chỉ chuyển sang Resolved khi có đủ:

1. Source DDL và target DDL/transform version.
2. Commit/ticket, reviewer và business owner.
3. Bằng chứng target DDL tạo thành công.
4. Target data tests với edge values.
5. Application SQL/integration tests và business behavior.
6. Kế hoạch rollback và quyền áp dụng change.
7. DTS assessment/precheck hoặc ADAM/DMS result được cập nhật nếu liên quan.

Không dùng việc “DTS precheck PASSED” để đánh dấu toàn bộ P0 findings resolved.

## 14. Migration rehearsal: diễn tập trong môi trường cách ly

### 14.1. Một rehearsal end-to-end

~~~mermaid
flowchart TD
    SRC["Source metadata + anonymized snapshot"] --> INVENTORY["Inventory, schema baseline"]
    INVENTORY --> ASSESS["DTS / DMS / ADAM assessment"]
    ASSESS --> REM{"Blockers?"}
    REM -->|"Có"| FIX["Correct DDL, data, app code"]
    FIX --> ASSESS
    REM -->|"Không"| DDL["Create target schema staging"]
    DDL --> FULL["Full migration rehearsal"]
    FULL --> CDC["Incremental CDC if supported"]
    CDC --> VERIFY["Schema + data verification"]
    VERIFY --> APP["Spring Boot regression/performance"]
    APP --> GATE{"Go/No-Go review"}
    GATE -->|"No-Go"| FIX
    GATE -->|"Go"| RUNBOOK["Cutover + rollback runbook"]
~~~

Phải thử **cả objects, data semantics, connection và application**, không chỉ kiểm tra target có tables.

### 14.2. Dữ liệu và workload đại diện

Đảm bảo sample có:

- Largest tables và primary key ranges.
- Unicode tiếng Việt, emoji, combining characters, long indexed strings.
- Empty string, SQL NULL và JSON null.
- Max/min integer, decimal scales, unsigned limits.
- Timezone boundaries, zero/legacy dates (nếu nguồn có), lịch sử DST.
- FK chains, orphan references, partial unique duplicates theo normalization.
- Stored objects và batch jobs quan trọng.
- DML rate thực tế, DDL freeze, binlog/CDC lag.

Với dữ liệu nhạy cảm, dùng **masked/synthetic dataset** giữ distribution và edge cases cần kiểm tra. Không đưa student PII thật lên tài khoản staging không đủ quyền.

### 14.3. Kiểm soát schema drift trong rehearsal

~~~text
T0: Source schema v17 assessed.
T1: Target schema built from v17 + approved transforms.
T2: Full copy starts, schema freeze maintained.
T3: CDC catches up if selected.
T4: Target data and app tests run against frozen baseline.
Any source DDL after T0 -> re-assess affected objects and rerun tests.
~~~

Nếu không thể freeze source DDL, cần mechanism kiểm soát thay đổi, metadata comparison và quy trình update migration plan. Không dùng report của tuần trước để khẳng định cutover hôm nay an toàn.

### 14.4. Kế hoạch timing

Tốc độ full migration phụ thuộc DTS instance class, bandwidth, IOPS, row size, indexes, source load và target spec.

Ví dụ **giả định**:

~~~text
Source data            = 400 GiB
Estimated effective transfer = 40 MiB/s
Estimated theoretical time   = 400 × 1024 / 40 = 10.240 seconds
                             ≈ 2,84 hours
~~~

Đây là **lower-bound chuyển bytes**, không bao gồm schema creation, row transformations, network protocol, transaction overhead, throttling, CDC catch-up, checksums hay application testing. Không hứa downtime 2,84 giờ dựa vào phép chia này.

## 15. Phân biệt schema compare và data verification

### 15.1. Schema diff có ngữ nghĩa

Kiểm tra:

- Table/column names và identifier capitalization.
- Types, precision, scale, nullability, defaults.
- Charset/collation/engine/partitions.
- PK, unique, FK, CHECK, index column order/length.
- View, routine, trigger, event, sequence, DEF/INVOKER.
- Grants, extensions, server/session settings ảnh hưởng semantic.
- Schema version theo Flyway/Liquibase/DMS.

Text DDL có thể khác do format/tên constraints tự sinh nhưng semantics giống nhau; ngược lại cùng text column type không bảo đảm target charset/timezone giống nguồn. Kết hợp **DMS compare** với metadata query và target behavior tests.

### 15.2. Data verification sau full copy

| Kiểm tra | Tại sao | Rủi ro |
| --- | --- | --- |
| Row count theo bảng/PK ranges | Tìm thiếu/thừa rows | Equal counts chưa đủ |
| PK sets / unique coverage | Tìm missing IDs | Cần indexed sampling |
| Hash/checksum canonical | Tìm thay đổi giá trị | Raw JSON/time representation khác nhau |
| MIN/MAX/SUM aggregates | Bắt numeric/time drift | Float rounding |
| FK/orphan/nullable constraints | Bảo toàn quan hệ | Disable FK có thể che lỗi |
| Triggers/procedures results | Business side effects | Replay tạo trùng |
| CDC offset + lag | Convergence của incremental | Source còn writes làm kết quả khác |
| Application regression | Query/transaction behavior | Compile pass chưa đủ |
| Identity next values | Tránh key collision sau cutover | Sequence thấp hơn MAX(id) |

### 15.3. SQL đối chiếu bằng cùng một boundary

~~~sql
-- Chạy riêng trên source và destination, chỉ trên lab/snapshot được cấp quyền.
SELECT COUNT(*) AS rows_total,
       MIN(id) AS min_id,
       MAX(id) AS max_id
FROM learning_lab.course;

SELECT student_id,
       COUNT(*) AS submissions
FROM learning_lab.submission
WHERE created_at >= '2026-11-01 00:00:00'
  AND created_at <  '2026-12-01 00:00:00'
GROUP BY student_id
ORDER BY student_id;
~~~

Phải thống nhất cách diễn giải timezone, isolation/snapshot boundary và filter. Một truy vấn COUNT trên InnoDB rất lớn có thể scan nhiều dữ liệu; chạy tại test/replica với budget cho phép.

### 15.4. Vì sao đếm rows không đủ?

~~~text
Source PKs      = [1, 2, 3, 4], COUNT=4
Destination PKs = [1, 2, 3, 5], COUNT=4

Counts equal, but one row missing and one extra.
~~~

Bổ sung checksums/hashes theo canonical serialization, PK anti-join trên exported snapshots hoặc công cụ **DTS Data Verification** nếu scenario hỗ trợ.

### 15.5. Điều kiện DTS Data Verification

Theo **Configure data verification** cập nhật 12/10/2026:

- Có **full** và **incremental data verification** theo cấu hình.
- Bảng >10.000 rows không có PK/unique index có thể không được kiểm tra.
- Incremental verification không hoạt động với bảng thiếu cả PK và unique constraints.
- Multi-table merging/classic network có limitations riêng.
- Full verification có thể tạo load vì quét bảng lớn; theo dõi slow queries.
- Schema verification/row differences cần đọc reports, không chỉ success status.
- Khi CDC lag, so sánh giữa source/destination có thể sai khác tạm thời.

### 15.6. Canonicalization trước khi hash

Cần định nghĩa:

1. Decimal giữ precision/scale theo logic, tránh float.
2. Instant đổi về UTC theo **source time semantics** được xác nhận.
3. `NULL` khác empty string và JSON null.
4. Binary BLOB so bytes, không so hiển thị text.
5. Stable column ordering và primary-key ordering.
6. Unicode normalization chỉ khi business yêu cầu, không tự thay giá trị.
7. JSON key order/number representation phải được chuẩn hóa hợp lý.
8. Generated columns/identity được kiểm tra theo target engine behavior.

Hash text `2026-11-29 00:00:00` và `2026-11-28T17:00:00Z` có thể khác dù cùng một thời điểm. Nhưng nếu source DATETIME là local time không xác định timezone, **không được tự suy luận hai giá trị tương đương**.

## 16. Spring Boot, JDBC và migration versioning

### 16.1. Tránh tự sửa schema bằng Hibernate trong lúc DTS chạy

Cấu hình sau **nguy hiểm** nếu dùng production:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: update
~~~

Nó có thể tự tạo/sửa schema tại target, lệch với DTS snapshot. Thay vào đó, dùng Flyway/Liquibase hoặc DMS reviewed DDL; để ứng dụng validation:

~~~yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
~~~

`validate` chỉ kiểm tra một phần mapping từ entity đến schema, không thay test constraints, triggers, collations hoặc native SQL.

### 16.2. Định nghĩa một DDL owner

Trước di chuyển, chọn rõ:

- DMS Schema Design/ticket hay Flyway/Liquibase changelog nào là authoritative?
- Source schema version gắn với commit nào?
- Target có transforms khác source không?
- DTS có được phép tạo tables hay target đã pre-create DDL?
- Ai được ALTER source/target khi CDC active?
- Khi nào mở lại DDL changes sau cutover?

**Không để app tự chạy migration script ở cả source và target** khi database có DTS task đang dùng schema snapshot cũ.

### 16.3. Các đường ứng dụng cần test

| API/batch path | Rủi ro compatibility |
| --- | --- |
| User registration/login | Unique email, collations, case sensitivity |
| Course listing | Sort order, pagination, indexes |
| Assignment submission | PK/FK, generated ID, transaction |
| Grade calculation | DECIMAL rounding, stored routines |
| Reporting | GROUP BY, dates, timezone, functions |
| File/OSS metadata | Binary/object key encoding, referential links |
| Event consumer | Idempotency, CDC/event ordering |
| Scheduled Java jobs | Single scheduler owner, timezone |
| Migration runner | DDL drift, schema version lock |
| Java native queries | Engine-specific JSON/functions/hints |

### 16.4. Java data models

~~~java
package com.example.learning.migration;

import java.math.BigDecimal;
import java.time.Instant;

public record SubmissionProjection(
    long submissionId,
    BigDecimal weightedScore,
    Instant submittedAt
) {}
~~~

Đây là Java 17+ illustrative record. Nếu nguồn lưu MySQL `DATETIME` local time chưa có timezone semantics rõ, không tự ánh xạ thẳng sang `Instant` và coi tương đương; phải định nghĩa transformation trước.

Các khác biệt quan trọng khác: MySQL unsigned numbers, JDBC `TINYINT(1)` mapping, JSON/byte arrays, `isolation` và auto-generated keys.

### 16.5. Expand/contract cho ứng dụng đang hoạt động

Nếu đổi `student_name` sang `display_name`:

1. **Expand:** tạo field mới và cho code tạm hiểu cả hai fields.
2. Backfill bằng batch idempotent, so sánh dữ liệu.
3. Cập nhật code và DTS mappings theo scenario supported.
4. Tắt ghi field cũ sau khi mọi writers đã migrate.
5. **Contract:** bỏ field cũ sau rollback window.

Không drop field production đang được app cũ hoặc DTS incremental task tham chiếu. Xử lý DDL drift và schema version đồng bộ giữa các tầng.

## 17. Cutover và rollback: dùng assessment làm cổng quyết định

### 17.1. Tiêu chí Go/No-Go

~~~yaml
# Ví dụ phiếu phê duyệt; KHÔNG phải DTS API schema.
goNoGo:
  sourceEngine: "MySQL 5.7"
  targetEngine: "RDS MySQL 8.0"
  sourceSchemaVersion: "learning-v17"
  assessment:
    criticalOpenFindings: 0
    majorUnmitigatedFindings: 0
    requiredObjectsVerified: true
    requiredSqlPathsTested: true
  data:
    keySetAndRowChecksPassed: true
    unexplainedDifferences: 0
    targetConstraintTestsPassed: true
  cdc:
    incrementalEnabled: true
    sourceDdlFreezeActive: true
    latencyWithinSlo: true
  application:
    coreFlowsPassed: true
    databaseTlsConfigured: true
    jdbcReconnectVerified: true
  operations:
    sourceBackupVerified: true
    targetBackupVerified: true
    cutoverRunbookApproved: true
    rollbackPlanApproved: true
    budgetApproved: true
~~~

Các giá trị `true` là **điều kiện kỳ vọng**, không phải xác nhận hệ thống đã pass. Chỉ cập nhật khi có report, timestamp, log và người chịu trách nhiệm.

### 17.2. Runbook near-zero downtime dạng tham khảo

1. Ghi nhận source/destination instance IDs, regions, VPCs, schema versions và chủ sở hữu.
2. Xác nhận DTS Schema/Full/Incremental migration hỗ trợ cho đúng scenario đã chọn.
3. Kiểm tra latest successful source backup, log retention/PITR và restore drill.
4. Xác nhận target schema đã qua assessment, không còn P0/P1 chưa xử lý.
5. Đợi full data migration và target verification đạt chuẩn.
6. Theo dõi CDC replication lag, binlog retention, error reports và DDL drift.
7. Đưa ứng dụng vào write fence/maintenance trong khoảng cutover đã duyệt.
8. Tạm ngừng các batch/event writers không thuộc app API nếu vẫn ghi nguồn.
9. Đợi incremental replay bắt kịp final source position.
10. Chạy last-key-set/checksum/business validation ở snapshot boundary thống nhất.
11. Đảm bảo target triggers/events không tạo side effects trùng với DTS.
12. Đổi target JDBC endpoint, secret/config, kiểm tra TLS và Hikari connections.
13. Chạy canary read/write và queries quan trọng; chỉ bật target writer khi không còn source writers.
14. Mở traffic theo kế hoạch, giám sát errors/latency và consistency.
15. Ghi final cutover timestamp, DTS task state, schema version và rollback deadline.
16. Chỉ retire source/replication/temporary access sau khi hết rollback window và đủ evidence.

Thứ tự chính xác của bước xử lý trigger, stop CDC và mở writer **phụ thuộc DTS scenario**. Runbook phải được diễn tập trên staging, không sao chép máy móc và bật trigger đích khi incremental replay còn có thể làm side effects.

### 17.3. Khi nào rollback còn đơn giản?

**Trước khi target nhận ghi business:** Có thể chuyển app trở lại source nếu source còn nguyên vẹn và được giữ là source of truth; cần xác minh những side effects phát sinh ở đích.

**Sau khi target đã nhận ghi:** Source có thể bị stale. Muốn failback cần reverse replication, export/reconcile target-only writes hoặc business chấp nhận mức mất dữ liệu được phê duyệt. **Không trỏ ứng dụng trở lại source cũ ngay lập tức**, có thể gây split-brain.

### 17.4. Phân biệt ba loại rollback

| Rollback | Cách làm | Rủi ro |
| --- | --- | --- |
| DDL plan | Tạo bản mới hoặc revert ALTER khi an toàn | DROP column/index có data loss |
| App binary/config | Deploy version trước, đổi JDBC endpoint | DB schema target có thể không tương thích version cũ |
| Business data | Restore/PITR/reverse CDC/reconciliation | RPO, thời gian khôi phục, side effects ngoài DB |

Một kế hoạch rollback có tính thực thi phải chỉ ra **ai làm, ở đâu, khi nào, bằng evidence gì và RPO/RTO chấp nhận được**.

## 18. Bài thực hành A: phát hiện xung đột collation MySQL trước migration

### 18.1. Mục tiêu

Tạo một tình huống hai emails khác nhau theo source collation nhưng trùng theo target collation. Bài lab dùng **MySQL test source** và **RDS MySQL 8.0 test target** đã được cấp quyền; không chạy trên production.

Mục tiêu không phải ép hai giá trị trở thành trùng, mà là **chứng minh sao chép đúng dữ liệu vẫn có thể fail UNIQUE ở đích khi schema semantics thay đổi**.

### 18.2. Chuẩn bị

| Thành phần | Giả định |
| --- | --- |
| Source | MySQL 5.7 test hoặc MySQL compatible test |
| Target | RDS MySQL 8.0 test |
| Database | migration_lab |
| Charset | utf8mb4 |
| Source collation | utf8mb4_bin |
| Candidate target collation | utf8mb4_0900_ai_ci |
| Dữ liệu | Email giả, không phải người dùng thật |
| Quyền | Read metadata và DDL/DML trong schema lab |
| Safety | Backup test, rate limit, explicit cleanup |

### 18.3. Bước A1 — Tạo schema nguồn

~~~sql
-- Chỉ chạy trên MySQL nguồn LAB.
CREATE DATABASE migration_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;

CREATE TABLE migration_lab.student_account (
  id BIGINT NOT NULL PRIMARY KEY,
  email VARCHAR(128)
    CHARACTER SET utf8mb4 COLLATE utf8mb4_bin
    NOT NULL,
  display_name VARCHAR(100),
  UNIQUE KEY uk_student_email (email)
) ENGINE=InnoDB;

INSERT INTO migration_lab.student_account (id,email,display_name)
VALUES (1,'StudentA@example.com','Student A'),
       (2,'studenta@example.com','Student B');

SHOW CREATE TABLE migration_lab.student_account;

SELECT id,email FROM migration_lab.student_account ORDER BY id;
~~~

Hai emails khác chữ hoa/thường được phép dưới binary collation trong ví dụ. Không coi điều đó tự động là chính sách account identifier tốt; mục tiêu là phát hiện **semantic drift**.

### 18.4. Bước A2 — Thử target collation trong bảng tạm

~~~sql
-- Chỉ chạy trên RDS MySQL 8.0 TARGET LAB; không dùng production.
CREATE DATABASE IF NOT EXISTS migration_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE TABLE migration_lab.email_probe (
  id BIGINT NOT NULL PRIMARY KEY,
  email VARCHAR(128)
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci
    NOT NULL
) ENGINE=InnoDB;

INSERT INTO migration_lab.email_probe (id,email)
VALUES (1,'StudentA@example.com'),
       (2,'studenta@example.com');

SELECT email, COUNT(*) AS n
FROM migration_lab.email_probe
GROUP BY email
HAVING COUNT(*) > 1;

-- Dự kiến bị từ chối vì hai giá trị trùng dưới target collation.
ALTER TABLE migration_lab.email_probe
ADD UNIQUE INDEX uk_email (email);
~~~

Lệnh ALTER cuối **được kỳ vọng báo duplicate-key error trong lab**. Đó là bằng chứng cần issue SC-01, không phải lý do cho phép DTS ignore conflict. Không tự xóa một trong hai records; business owner quyết định canonical identifier hoặc giữ collation tương thích ở target.

### 18.5. Bước A3 — Khắc phục an toàn

Các lựa chọn có thể được review:

- **Giữ collation case-sensitive** ở target khi business cần phân biệt hai emails.
- **Normalize và hợp nhất** theo policy nghiệp vụ với backfill/ownership và audit.
- **Tách immutable account ID** khỏi email và điều chỉnh quy tắc unique nếu được chấp thuận.
- Thay đổi API login để xử lý normalization nhất quán, test security/non-regression.

Cần so sánh `SELECT`, `ORDER BY`, unique index, API login, export/import và data verification trước Go.

### 18.6. Bước A4 — Ghi báo cáo

~~~yaml
# Báo cáo lab, KHÔNG phải SQL/DTS API.
labA:
  findingId: SC-01
  sourceCollation: "utf8mb4_bin"
  targetCandidateCollation: "utf8mb4_0900_ai_ci"
  sourceDistinct: true
  targetUniqueIndexConflict: true
  remediation: "<document business-approved decision>"
  postFixRegressionPassed: "<measured result>"
  evidence: "<DDL + query output + error code>"
~~~

Không đánh dấu remediation done khi chưa có SQL và business tests xác nhận.

## 19. Bài thực hành B: inventory, schema diff và DTS Migration Assessment

### 19.1. Mục tiêu

So sánh schema nguồn với target trước khi nạp rows. Thực hành kết hợp **metadata SQL**, **DMS Schema Comparison** và **DTS assessment** theo supported scenario.

### 19.2. Bước B1 — Inventory objects

Trên source MySQL test, chạy SQL ở mục 4 và ghi:

- Engine/version và `sql_mode`, `lower_case_table_names`.
- Charset/collation của database/tables/columns.
- Bảng thiếu PK, indexes và FK chains.
- Views, triggers, procedures, functions, scheduled events.
- Số tables và metadata size.
- Ngày giờ snapshot/baseline.

Ví dụ bảng source:

~~~text
migration_lab
  course                PK(id), UNIQUE(course_code)
  student_account       PK(id), UNIQUE(email)
  assignment            PK(id), FK(course_id)
  submission            PK(id), FK(assignment_id, student_id)
  v_recent_submission   VIEW
  tr_submission_audit   TRIGGER
~~~

Đây là inventory minh họa; chỉ đánh dấu object exists khi thực tế truy vấn trả về.

### 19.3. Bước B2 — Dump cấu trúc để diff (tùy môi trường)

~~~bash
# Chỉ trên máy LAB với mysql-client có quyền và không chứa credential inline.
# -p yêu cầu nhập password tương tác, tránh lộ password vào command line.
mysqldump -h "<source-lab-host>" -u "<readonly-metadata-user>" -p \
  --no-data --routines --triggers --events \
  migration_lab > migration_lab_schema_source.sql
~~~

Lệnh là **tài liệu thực hành**, không phải một thao tác đã chạy. `mysqldump` có thể cần quyền bổ sung và vẫn phải kiểm soát sensitive metadata, DEFINER, routine definitions, GTID settings và compatibility tool version. Với production lớn, dùng approved snapshot/backup/metadata export và tránh đặt tải không cần thiết lên source.

### 19.4. Bước B3 — DMS compare/synchronization

1. Đăng nhập DMS V5.0 bằng account được cấp quyền.
2. Chọn **Database Development → Schema Change → Schema Synchronization**, nếu source/target type được hỗ trợ.
3. Chọn source baseline và target database.
4. Chỉ chạy phần **Analyze Schemas/Preview DDL** ở lab.
5. Xuất/ghi differences, phân loại critical vs formatting.
6. Review generated SQL, đặc biệt **DROP COLUMN** có thể xóa dữ liệu.
7. Chỉ approve/execute trên target test khi đã có backup và authorization.
8. Chụp DMS Schema Version sau khi sửa và compare lại.

**Schema Synchronization không chuyển row data**. Không coi "schema synchronized" là đã migrate dữ liệu thành công.

### 19.5. Bước B4 — DTS assessment/precheck

1. Mở DTS → Data Migration → Create Task ở new console.
2. Chọn MySQL test source, RDS MySQL test target, scopes/credentials đúng.
3. Test Connectivity, review whitelist changes.
4. Chọn **Schema Migration** cùng các migration types cần thực hiện.
5. Chọn objects ở database-level nếu cần cả view/trigger/routine theo scenario, không chỉ tables.
6. Bật **Enable Migration Assessment = Yes**.
7. Chọn **Precheck and Report Errors** khi target có khả năng conflict.
8. Run precheck, mở **Assessment Result** và liệt kê incompatibilities.
9. Không mua/start migration production chỉ vì precheck PASS.
10. Đưa findings vào Compatibility Matrix và sửa/kiểm thử trong staging.

### 19.6. Bước B5 — Thu evidence

| Artifact | Cần chứa |
| --- | --- |
| Source/target DDL | Version, normalized object list, creation order |
| Metadata diff | Data types, collations, indexes, FK, routines, permissions |
| DTS Assessment Result | Index length/dependency/routine findings theo scenario |
| DTS Precheck | Errors/warnings và remediation log |
| DMS preview SQL | DDL dự kiến execute, reviewer approval |
| Risk register | Owner, severity, resolution, evidence |
| SQL test evidence | Target DDL/test queries và kết quả |
| Decision | Go/No-Go, date/time, approver |

### 19.7. Điều kiện hoàn thành lab

Bài lab chỉ PASS khi:

- DDL critical tables đã tạo trong target test.
- Không có P0/P1 unresolved theo acceptance criteria.
- Không mất objects quan trọng do scope selection.
- Không có target table collision bị bỏ qua tùy tiện.
- Kết quả precheck và assessment được **đọc riêng**.
- App JDBC/ORM test có kế hoạch trong rehearsal tiếp theo.

## 20. Bài thực hành C: SQL/application compatibility và diễn tập dữ liệu

### 20.1. Tạo schema và dữ liệu demo

~~~sql
-- Chỉ trên MySQL LAB, sau khi đã được quyền CREATE.
CREATE TABLE migration_lab.course (
  id BIGINT NOT NULL PRIMARY KEY,
  course_code VARCHAR(50) NOT NULL,
  title VARCHAR(255) NOT NULL,
  created_at DATETIME NOT NULL,
  UNIQUE KEY uk_course_code (course_code)
) ENGINE=InnoDB;

CREATE TABLE migration_lab.assignment (
  id BIGINT NOT NULL PRIMARY KEY,
  course_id BIGINT NOT NULL,
  deadline_at DATETIME NOT NULL,
  CONSTRAINT fk_assignment_course FOREIGN KEY (course_id)
    REFERENCES migration_lab.course(id)
) ENGINE=InnoDB;

INSERT INTO migration_lab.course
VALUES (101,'CLOUD101','Alibaba Cloud Basics','2026-11-29 09:00:00');

INSERT INTO migration_lab.assignment
VALUES (201,101,'2026-12-01 18:00:00');
~~~

Các dates là dữ liệu demo; phải định nghĩa chúng là **UTC hay local time** trước khi chuyển sang engine khác. Không coi `DATETIME` mặc định UTC.

### 20.2. Chạy thử schema-only

1. Dùng approved DDL plan để tạo schema target test.
2. Đối chiếu PK/FK/index và column metadata.
3. Kiểm tra unique code, nullability, default và timezone.
4. Nếu test heterogeneous target, viết lại DDL đúng dialect trước khi chạy.
5. Ghi objects không tự chuyển được vào risk register.

### 20.3. Chạy full data + incremental theo scenario

- Chỉ bật DTS task trên **dữ liệu giả và instance test**.
- Nếu vẫn ghi source trong full copy, phải bật incremental migration được hỗ trợ.
- Ghi sync lag, source/target CPU, network, task errors.
- Không ghi trực tiếp destination từ app trong khi DTS là writer.
- Với DDL source thay đổi, xem operation có được DTS incremental DDL hỗ trợ không.
- Nếu có table thiếu PK, hiểu limitation verification và bổ sung data checks.

### 20.4. Xác minh sau copy

~~~sql
-- Chạy riêng trên source và target test.
SELECT COUNT(*) AS count_course,
       MIN(id) AS min_id,
       MAX(id) AS max_id
FROM migration_lab.course;

SELECT a.id, a.course_id, c.course_code, a.deadline_at
FROM migration_lab.assignment AS a
JOIN migration_lab.course AS c ON c.id = a.course_id
ORDER BY a.id;
~~~

Đồng thời kiểm tra:

- Primary/foreign key semantics.
- Indexes được sử dụng bởi query representative.
- Insert mới không collide identity/sequence.
- Connection pool/driver trên target.
- SQL plans và p95/p99 trên test load.
- Các edge values của JSON, DECIMAL, timezone và collations.

### 20.5. Tích hợp Spring Boot

Ví dụ cấu hình test:

~~~yaml
spring:
  datasource:
    url: "jdbc:mysql://db-target-lab.internal:3306/migration_lab"
    username: "migration_validation_user"
    # Password được inject từ secret store/environment, không commit.
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Địa chỉ `db-target-lab.internal` chỉ là placeholder, không phải hostname RDS thật. Không đưa password vào YAML ví dụ, tránh cắt/paste với credential production. Để chạy application thật, cần correct target endpoint, TLS, credentials và dependency.

Test:

1. Spring context khởi động và validate entity mapping.
2. `GET /courses/101` trả dữ liệu đúng.
3. Transaction tạo assignment có FK và ID đúng.
4. Query danh mục có sort/pagination/Unicode đúng.
5. Report query dùng date window và decimal đúng.
6. Restart/app reconnect tới target endpoint.
7. App 4xx/5xx, latency, slow SQL không vượt budget.

### 20.6. Chạy negative tests

| Tình huống | Kỳ vọng |
| --- | --- |
| Target collation không tạo được UNIQUE | Issue P0/P1, không ignore |
| Target thiếu view | API/report test fail, sửa DDL |
| Target trigger active trong CDC gây duplicate | Dừng/kiểm tra trigger strategy, reconcile |
| Source có DDL mới sau baseline | Re-assessment bắt buộc |
| DTS precheck PASS nhưng Assessment risk | Internal Go/No-Go vẫn có thể NO-GO |
| Incremental lag chưa bằng ngưỡng | Chưa cutover |
| Source/target COUNT giống, PK lệch | Data validation fail |
| DB credentials thiếu quyền metadata | Điều chỉnh least privilege, rerun |
| App JPA update tự sửa schema | Tắt auto-update, restore baseline |
| Target đã nhận writes rồi failback | Cần reverse/reconcile, không split-brain |

**Các bài tập này không yêu cầu làm hỏng dữ liệu hay tự động đổi production.** Thực hiện trong môi trường được cấp quyền, có backup, quota, rollback và owner.

## 21. Troubleshooting schema migration và DTS assessment

### 21.1. Bảng nguyên nhân và bước kiểm tra

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra/khắc phục |
| --- | --- | --- |
| DTS Test Connectivity failed | VPC, RDS whitelist, TLS, DNS hoặc account | DTS network path, SG/CIDRs, correct endpoint |
| DDL `CREATE TABLE` fail | Unsupported charset/collation/index length/reserved name | Target engine version, exact SQL error, DDL transform |
| Unique constraint fail khi nạp | Collation/normalization hoặc duplicate data | Target collation, profiling duplicate keys |
| Table tồn tại nhưng DTS precheck conflict | Destination có same table name | Object mapping, clean target được approve, không ignore tùy tiện |
| Precheck PASS nhưng schema không giống | Assessment không phải precheck, sai object scope | Enable Migration Assessment và inventory diff |
| Views/triggers/procedures bị thiếu | Selected Objects chỉ bao gồm tables/columns | Rà scope và source metadata privileges |
| Trigger definition không hiện | Source account không có quyền xem metadata | `EVENT`/`information_schema.TRIGGERS` theo DTS guidance |
| Trigger tạo duplicate rows | Trigger target chạy trong CDC replay | Disable/auto migration strategy đúng scenario |
| `DEFINER` user không tồn tại | Managed RDS không có source superuser | Remap roles/DEFINER và test permissions |
| Missing primary key | DTS UPDATE/DELETE/verification gặp giới hạn | Add stable PK nếu hợp lệ, manual validation |
| Source/target count bằng nhau nhưng API sai | Collation/timezone/decimal/index/JSON khác | Business regression + canonical value comparison |
| Data Verification bỏ qua table lớn | >10.000 rows thiếu PK/unique index | Đọc verification coverage, bổ sung validation |
| DDL đổi trong lúc CDC chạy | Unsupported incremental DDL/metadata drift | Schema freeze, DTS supported ops, reassess |
| DTS incremental lag tăng | High binlog write rate, DDL, resource/network bottleneck | Log volume, DTS task class, throttling, source load |
| Destination row thay đổi bất ngờ | App khác ghi target trong migration | Single-writer fencing, audit target writers |
| Verification discrepancy tạm thời | Source còn writes, CDC chưa catch up | Compare cùng snapshot/offset |
| MySQL → PostgreSQL SQL errors | Dialect, casting, identity/JSON functions khác | ADAM/SQL rewrite, integration test |
| Spring Boot JPA tự ALTER target | `ddl-auto=update` hoặc Flyway chạy không điều phối | Tắt auto-DDL, quản lý schema owner |
| API connection error sau switch | Driver, DNS, pool stale, TLS mismatch | JDBC URL/SSL, pool metrics, target endpoint |
| Report chạy hai lần | Source/target scheduler cùng bật | Single scheduler ownership, idempotency |
| Storage/fee tăng bất ngờ | DTS runtime, verification, dual environments, backups | Billing, terminate/release unused task |
| Schema comparison bỏ sót changes | Metadata DMS chưa sync sau outside-DDL | Synchronize DMS dictionary, capture new schema version |

### 21.2. Rủi ro cụ thể từ online DDL tools

Hướng dẫn DTS new console ngày 12/10/2026 nêu tùy chọn xử lý **temporary tables** khi nguồn dùng **DMS Online DDL hoặc gh-ost**. Tài liệu đó cảnh báo công cụ **pt-online-schema-change** không được hỗ trợ trong workflow liên quan và có thể làm DTS task fail.

Không suy luận mọi hình thức online DDL đều transparent với CDC:

1. Inventory tool tạo shadow tables/triggers ở source.
2. Đọc cụ thể **DTS Advanced Settings** cho online DDL methods.
3. Freeze hoặc điều phối migration scripts trong CDC window.
4. Kiểm tra schema diff sau từng ALTER được phép.
5. Tránh chọn option “Copy temporary table” mà chưa hiểu write volume, latency và duplicate side effects.

### 21.3. Đọc một error theo tầng

~~~mermaid
flowchart TD
    START["Schema migration issue"] --> CONNECT{"DTS connects both ends?"}
    CONNECT -->|"No"| NET["VPC, whitelist, TLS, permissions"]
    CONNECT -->|"Yes"| DDL{"Target DDL creates?"}
    DDL -->|"No"| SCHEMA["Type/index/collation/definer/dependency"]
    DDL -->|"Yes"| FULL{"Full rows copied and verified?"}
    FULL -->|"No"| DATA["PK collision, conversion, NULL/FK, capacity"]
    FULL -->|"Yes"| CDC{"Incremental lag near zero and complete?"}
    CDC -->|"No"| LOGS["Binlog/WAL, source load, unsupported DDL"]
    CDC -->|"Yes"| APP["Application SQL and business parity"]
    NET --> RETEST["Fix, rerun assessment/precheck"]
    SCHEMA --> RETEST
    DATA --> RETEST
    LOGS --> RETEST
    APP --> GO{"Go/No-Go"}
~~~

Một lỗi `Access denied` không nên được chữa bằng nâng RDS CPU. Một `index too long` không thể sửa bằng thay network whitelist. Phân loại lỗi dựa trên **evidence**.

### 21.4. DTS Precheck warning không phải chỉ để bấm Ignore

Tài liệu DTS cho phép bỏ qua **một số alert có thể ignore** sau khi xác nhận chi tiết, nhưng cảnh báo có thể dẫn đến data inconsistency. Quy trình vận hành:

- Mở **View Details** của từng failed/warning item.
- Liên kết với issue ID, owner và risk category.
- Ưu tiên fix; nếu chấp nhận exception phải ghi điều kiện, kiểm thử bổ sung, deadline.
- Chạy lại precheck và assessment khi thay config.
- Ghi exact task ID, source/target engine, timestamp, affected objects.
- Không dùng policy tự động click Ignore với mọi warning.

### 21.5. Khi cần Alibaba Cloud Support

Chuẩn bị:

~~~yaml
# Support case metadata example; redact sensitive content.
issue:
  service: "DTS / DMS / ADAM"
  taskId: "<redacted-task-id>"
  region: "<region>"
  source: "MySQL version and source type"
  target: "RDS MySQL version and edition"
  selectedMigrationTypes:
    - "Schema Migration"
    - "Full Data Migration"
    - "Incremental Data Migration"
  object: "<schema.table or routine>"
  problem:
    exactErrorCode: "<code>"
    sanitizedDdl: "<approved extract>"
    precheckItem: "<item>"
    assessmentItem: "<item>"
  timestamps:
    firstFailureUtc: "<observed>"
  validation:
    sourceObjectPresent: true
    targetObjectPresent: false
  businessImpact: "<summary>"
~~~

Không gửi database passwords, RAM AccessKeys, raw PII, production rows hay full private connection strings vào support case thiếu kiểm soát.

## 22. Tính chi phí và thời gian cho compatibility assessment

### 22.1. Thành phần chi phí

| Khoản | Vì sao phát sinh |
| --- | --- |
| Source assessment | SQL metadata scans, DBA time, profiling trên replica/snapshot |
| DTS migration instance | Full/Incremental task runtime và instance class |
| DMS/ADAM workflow | Tool availability/feature pricing theo tài khoản và thời điểm |
| Target RDS/PolarDB | Instance compute/storage dù chưa có traffic production |
| Network | DTS transfer bandwidth, VPN/CEN/cross-region egress |
| Backup/PITR | Data/log backups và restore drills |
| Staging | Test instance, sample data, extra app environments |
| Rehearsal | Nhiều lần copy, checksum, load test |
| Application changes | Java dialect/DAO/ORM tests, deploy/rollback |
| Observability | SLS/CloudMonitor/ARMS logs/traces và retention |
| Rollback window | Duy trì source và target cùng lúc |
| Security/compliance | Sanitization, audit, access review |

**Đừng chỉ dự toán tiền DTS transfer.** Phần tốn effort nhất của heterogeneous migration có thể là rewriting SQL/procedures và kiểm chứng business behavior.

### 22.2. Bài tính thời gian lý thuyết

Giả sử **không phải thông số Alibaba Cloud cam kết**:

~~~text
Data to migrate             = 600 GiB
Measured transfer throughput = 30 MiB/s

Baseline bytes-only time     = 600 × 1024 / 30
                             = 20.480 seconds
                             ≈ 5,69 hours

Practical total also includes:
  - metadata collection and schema creation,
  - indexes and constraints,
  - transformations and full data application,
  - source/target disk IOPS and CPU limits,
  - CDC catch-up,
  - verification and user acceptance tests.
~~~

Nếu binlog thay đổi nhanh hơn DTS có thể apply, lag tăng dù full copy gần hoàn tất. Cần đo **steady-state incremental apply throughput** và business write-rate peak, không chỉ tổng GiB.

### 22.3. Băng thông, log churn và batch DML

Theo DTS Migration scenarios ngày 22/09/2026, có các hạn chế/khuyến nghị theo supported workflow về source bandwidth, RTT, log volume, large transactions và high-frequency DDL. Các giá trị trong tài liệu chỉ áp dụng khi **scenario/version đáp ứng**; phải tra trang hướng dẫn của cặp nguồn/đích.

Những điểm cần đánh giá:

- Log generation rate của **toàn database** có thể lớn hơn nhiều logs của các tables được chọn.
- Một migration chỉ chọn vài bảng không có nghĩa DTS chỉ đọc đúng binlog của những bảng đó.
- Batch UPDATE trên BLOB/TEXT lớn có thể làm log backlog.
- DDL liên tục có thể gây độ trễ/failed tasks.
- Transaction cực lớn khó replay/verify.
- Throttle full data QPS/RPS/MBps khi source không chịu được.

Không dùng vài giờ transfer lý thuyết để cam kết RTO/RPO hay downtime.

### 22.4. Cách tối ưu effort

- Inventory và profile sớm để phát hiện P0 trước khi tạo task tốn phí.
- Nhóm objects theo dependency và business criticality.
- Reuse **transformation rules** khi đã review và có regression tests.
- Tách **schema-only rehearsal** khỏi full-data rehearsal cho vòng lặp nhanh.
- Dùng anonymized representative sample cho các tests ban đầu.
- Chỉ chạy full 600 GiB rehearsal khi schema/app fixes đã ổn định.
- Theo dõi task class và stop/release resources không còn dùng, đúng workflow DTS.
- Tránh cleanup sớm nguồn/backup vì tiết kiệm ngắn hạn làm tăng risk rollback.

## 23. Những hiểu nhầm thường gặp

**“Cả hai đều MySQL nên schema chắc chắn tương thích.”** Không. Engine version, collation, SQL mode, index limit và JDBC driver vẫn có khác biệt.

**“DTS Precheck 100% nghĩa là app và dữ liệu đúng.”** Không. Precheck là cổng kỹ thuật để start task; app/business SQL cần test độc lập.

**“Migration Assessment có risk thì precheck tự fail.”** Theo DTS 2026, kết quả assessment **không ảnh hưởng** precheck pass/fail. Tổ chức phải tự đặt Go/No-Go.

**“DMS Schema Synchronization chuyển cả rows.”** Không. Nó chỉ dùng DDL, không di chuyển dữ liệu.

**“DMS schema compare sẽ không bao giờ xóa dữ liệu.”** Generated DDL có thể DROP COLUMN và xóa column data. Phải đọc trước khi execute.

**“ADAM hỗ trợ mọi database và mọi câu SQL.”** Không. Scope nguồn/đích và tính năng thay đổi theo workflow; có manual transformation points.

**“Một bảng tạo được DDL là mọi rows sẽ nạp được.”** Không nếu dữ liệu vi phạm unique/FK/CHECK/charset/range.

**“COUNT source bằng COUNT target là migration chính xác.”** Không. Có thể thiếu và thừa rows bù nhau; cần PK/key verification.

**“NULL, empty string và JSON null giống nhau.”** Không. Semantics khác theo engine/driver.

**“MySQL VARCHAR(255) luôn chiếm tối đa 255 bytes.”** Không với utf8mb4; index byte length cần tính riêng.

**“Chuyển Oracle DATE sang PostgreSQL DATE luôn giữ nguyên giờ.”** Không. Oracle DATE có giờ, PostgreSQL DATE chỉ lưu ngày.

**“MySQL unsigned BIGINT luôn vừa PostgreSQL BIGINT.”** Không. Miền unsigned lớn hơn signed 64-bit.

**“Mọi DATETIME luôn được hiểu là UTC.”** Không. Cần xác định source timezone convention.

**“Giữ tên table chữ hoa/chữ thường không gây lỗi.”** Có thể gây collision trên hệ thống/target khác case sensitivity.

**“Chọn tables trong DTS thì views/triggers/procedures cũng tự đầy đủ.”** Không bảo đảm. Object selection scope quan trọng.

**“Migrate trigger sớm thì mọi audit đều chạy đúng.”** Không. Trigger đích có thể nhân đôi side effects trong CDC.

**“Read-only replica là backup dùng để rollback data.”** Không. Sai/xóa dữ liệu có thể replicate; cần backup/PITR.

**“Không có PK cũng có thể data verify mọi bảng.”** DTS có limitation cho bảng lớn và incremental verification.

**“Bật Ignore Errors and Proceed không ảnh hưởng data.”** Có thể tạo conflict, skips hoặc overwrite tùy pha.

**“Full migration một lần là zero-downtime cho hệ thống vẫn ghi liên tục.”** Không. Cần incremental CDC/snapshot boundary phù hợp.

**“DTS incremental migration tự kết thúc ngay khi lag = 0.”** Theo docs, task chạy liên tục cho đến khi được stop/release theo workflow.

**“Thay schema nguồn khi DTS chạy không cần thông báo.”** Không. DDL support phụ thuộc scenario và baseline có thể stale.

**“Hibernate ddl-auto=update sẽ giúp target tương thích.”** Không. Có thể làm schema drift ngoài kiểm soát và phá migration.

**“Sau cutover, trỏ lại source là rollback đơn giản.”** Không khi target đã có writes mới; cần reconciliation/reverse sync.

**“Migration đã xong thì có thể xóa source và backups ngay.”** Không, cần kết thúc rollback window, retention và approval.

## 24. Checklist production, bài tập ôn tập và tiêu chí đánh giá

### 24.1. Checklist đánh giá trước migration

- [ ] Xác định source/target engine, exact versions, edition, region và supported DTS scenario.
- [ ] Có mục tiêu RPO/RTO và downtime budget được business approve.
- [ ] Có source/destination schema inventory, object counts và data classification.
- [ ] Đã thu `SHOW CREATE`/metadata tương ứng, version/hashes và dấu thời gian.
- [ ] Charset/collation, case sensitivity và SQL mode được so sánh.
- [ ] Data types/precision/unsigned/JSON/temporal được test với edge values.
- [ ] PK/unique/FK/CHECK/generated columns và index byte length đã được kiểm tra.
- [ ] Partitioning/schema engine options và thứ tự dependencies có kế hoạch.
- [ ] Views/triggers/routines/events/DEFINER/roles được đưa vào scope hoặc manual plan.
- [ ] Source/target metadata permissions không che giấu objects.
- [ ] Dữ liệu orphan, duplicate, NULL, out-of-range, invalid charset được profile.
- [ ] DDL sources của Flyway/Liquibase/DMS được thống nhất một owner.
- [ ] DTS Migration Assessment được bật khi được hỗ trợ và findings được review.
- [ ] DTS Precheck warnings/failures được xử lý riêng, không ignore hàng loạt.
- [ ] Nếu dùng DMS Schema Synchronization, generated DROP/ALTER đã được approve.
- [ ] Nếu dùng ADAM, source/target đúng supported scope và SQL coverage đã được đánh giá.
- [ ] Có compatibility matrix với severity, owner, remediation và evidence.
- [ ] Có test Java Spring Boot/JPA/JDBC dialect trên target staging.
- [ ] Có backup/PITR/restore drill và rollback window đã duyệt.
- [ ] Có network VPC/whitelist/TLS, RAM/database least privilege, secrets và audit.
- [ ] Có source/target single-writer/fencing plan và coordinator cho schedulers/triggers.
- [ ] Có full/CDC rehearsal, data verification với PK ranges và business consistency.
- [ ] Có capacity/billing estimate cho DTS, RDS, backups, target app, mạng và observability.
- [ ] Có cutover/rollback runbook với owner, SLA, Go/No-Go và monitoring.

### 24.2. Câu hỏi tự đánh giá

1. Schema compatibility khác data compatibility và application SQL compatibility ở điểm nào?
2. DTS Migration Assessment và Precheck có cùng tiêu chí/đầu ra không?
3. Vì sao Assessment báo vấn đề nhưng Precheck vẫn có thể pass?
4. DMS Schema Synchronization có chuyển dữ liệu hàng không? Có thể làm mất dữ liệu nào?
5. Khi nào cần ADAM thay vì chỉ chạy DTS?
6. Tại sao đánh giá source objects phải bao gồm triggers, views, routines và events?
7. `UNSIGNED BIGINT` khi chuyển sang PostgreSQL có rủi ro gì?
8. Vì sao một cặp emails khác nhau ở source có thể trùng ở target?
9. `VARCHAR(255)` và 255 bytes có giống nhau không?
10. Zero date và DATETIME timezone tạo rủi ro nào?
11. Tại sao object name case ảnh hưởng migration?
12. Index prefix được dùng để giảm byte length có đánh đổi gì?
13. Khi nào FK tạo lỗi migration dù table DDL đã tạo thành công?
14. Trigger đích có thể làm sai CDC như thế nào?
15. Nếu migration account không thấy triggers, có những nguyên nhân nào?
16. Vì sao không nên sửa `ddl-auto=update` trong production?
17. DTS Full Data Migration và Incremental Data Migration khác nhau thế nào?
18. Vì sao CDC lag = 0 không đồng nghĩa ứng dụng có thể cutover không kiểm thử?
19. Bảng không có PK gặp limitation verification gì?
20. Tại sao COUNT bằng nhau vẫn có thể sai dữ liệu?
21. Hash source/target timestamps cần chú ý gì?
22. Khi nào có thể rollback chỉ bằng đổi JDBC URL?
23. Tại sao failback sau target writes mới cần reconciliation?
24. Khi nào một issue “Compatible” vẫn là P0?
25. Bằng chứng gì phải có trước khi đánh dấu Go trong phiếu duyệt?

**Gợi ý trả lời:** (1) Cấu trúc/semantics, nội dung dữ liệu, hành vi SQL ứng dụng. (2) Không; assessment kiểm tra risk/compatibility, precheck điều kiện task. (3) Findings không chặn precheck theo DTS 2026. (4) Không chuyển rows; DROP COLUMN có thể xóa dữ liệu. (5) Heterogeneous Oracle/object/SQL transformation theo scope. (6) Đây là logic/bảo mật phụ thuộc schema. (7) Signed 64-bit không chứa hết unsigned. (8) Collation/normalization khác. (9) Không với multibyte. (10) Date/time bị đổi nghĩa/range. (11) Case sensitivity của target có thể khác. (12) Prefix collision/uniqueness. (13) Orphan hoặc type/index mismatch. (14) Duplicate side effects. (15) Thiếu quyền metadata hoặc object selection. (16) Schema drift ngoài kiểm soát. (17) Snapshot hiện có vs thay đổi liên tục. (18) Còn verification, write fence, app tests. (19) Table >10k không PK/unique có thể bị skip; incremental cần key. (20) Missing/extra rows cân nhau. (21) Canonical timezone/serialization. (22) Trước target-only writes, trong runbook an toàn. (23) Source stale/split-brain. (24) Business-critical procedure có thể nằm trong số ít lỗi. (25) Signed findings, data verification, app tests, backup/rollback, approvals.

## 25. Tài liệu chính thức Alibaba Cloud tham khảo

Những trang dưới đây được đối chiếu theo tài liệu **2026**. Trước khi thực hiện thật, kiểm tra phiên bản/edition/region và trang giới hạn dành riêng cho **source → destination** của bạn.

### 25.1. Data Transmission Service (DTS)

- [DTS: Migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios) — loại migration, schema/full/incremental, supported scenarios; cập nhật 22/09/2026.
- [DTS: Configure a data migration task by using the new DTS console](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-migration-task-using-the-new-dts-console) — Enable Migration Assessment, object scopes, name conflicts, precheck, advanced settings; cập nhật 12/10/2026.
- [DTS: Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification) — full/incremental/schema verification, limitations và coverage; cập nhật 12/10/2026.
- [DTS: View data verification details](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details) — result/check details, mismatches và checks.
- [DTS: Configure trigger synchronization or migration](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-or-migrate-triggers-from-the-source-database) — trigger side effects, auto/manual approaches; cập nhật 21/08/2026.
- [DTS: Data migration issues](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues) — quyền metadata trigger, DDL và conflicting tables.
- [DTS: Data synchronization and migration share the same source](https://www.alibabacloud.com/help/en/dts/support/data-synchronization-and-migration-share-the-same-source) — destination writers, source impact và risk.
- [DTS: FAQ](https://www.alibabacloud.com/help/en/dts/faq) — precheck, copy, verification và consistency.

### 25.2. Data Management (DMS)

- [DMS: Overview](https://www.alibabacloud.com/help/en/dms/overview-13) — schema management, sync và lifecycle.
- [DMS: Synchronize schemas](https://www.alibabacloud.com/help/en/dms/synchronize-schemas) — DDL compare/sync, không chuyển row data, generated SQL risk; cập nhật 28/03/2026.
- [DMS: Manage schema versions](https://www.alibabacloud.com/help/en/dms/manage-schema-versions) — schema history, outside-DDL metadata sync; cập nhật 20/06/2026.
- [DMS: Design schemas](https://www.alibabacloud.com/help/en/dms/design-schemas) — R&D standards, review, approval và promotion; cập nhật 28/02/2026.
- [DMS: Repair table schema inconsistency](https://www.alibabacloud.com/help/en/dms/repair-table-inconsistency) — compare table gaps và review remediation DDL; cập nhật 30/03/2026.

### 25.3. Advanced Database & Application Migration (ADAM)

- [ADAM overview](https://www.alibabacloud.com/help/en/dts/user-guide/adam-overview) — Oracle-focused assessment, target recommendation, schema transformation; cập nhật 28/03/2026.
- [ADAM: Destination database recommendations](https://www.alibabacloud.com/help/en/dts/user-guide/select-a-destination-database) — object/SQL compatibility score và recommended targets; cập nhật 30/03/2026.
- [ADAM: Database assessment and analysis](https://www.alibabacloud.com/help/en/dts/user-guide/evaluate-a-database) — object & SQL compatibility, risks, workload; cập nhật 07/05/2026.
- [ADAM: Online transformation and migration](https://www.alibabacloud.com/help/en/dts/user-guide/database-transformation-and-migration) — migration plans, precheck, schema transformation, source drift và DTS data phase; cập nhật 24/08/2026.

### 25.4. Application migration

- [Spring Boot SQL databases](https://docs.spring.io/spring-boot/reference/data/sql.html) — DataSource/JDBC/JPA.
- [Hibernate ORM schema tooling](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — schema validation và ORM mapping.
- [Flyway documentation](https://documentation.red-gate.com/fd) — versioned SQL migrations.

**Kết luận:** **Đánh giá tương thích schema trước khi chuyển dữ liệu** là một quy trình quyết định chất lượng migration, không phải chỉ thao tác chạy DTS precheck. Một phương án tốt phải chứng minh **metadata/DDL hợp lệ, data types và collations đúng ngữ nghĩa, keys/constraints và stored logic được bảo toàn, SQL Spring Boot tương thích, CDC/verification hoạt động và có cutover/rollback rõ ràng**. Kết hợp DTS Migration Assessment, DMS Schema Versioning/Synchronization, ADAM (khi phù hợp), data profiling và rehearsal cùng security/FinOps guardrails sẽ giúp chuyển nền tảng học tập lên Alibaba Cloud an toàn, có thể kiểm toán và vận hành ổn định.
