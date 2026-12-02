# Nâng cấp engine và kiểm thử tính tương thích ứng dụng

Một hệ thống đơn hàng đang chạy **ApsaraDB RDS for MySQL 5.7** có thể hoạt động ổn định nhiều năm, nhưng đến lúc cần chuyển lên **MySQL 8.0 hoặc 8.4** để nhận bản vá bảo mật, cải thiện hiệu năng và tránh phụ thuộc vào phiên bản đã hết hỗ trợ. Đội vận hành thường hỏi: “Nút **Upgrade** trong Console có chạy thành công không?”. Câu hỏi quan trọng hơn là **ứng dụng có tiếp tục đọc, ghi, xử lý transaction, xác thực và đạt SLO sau khi engine đổi phiên bản không?** Một lệnh SQL cũ có thể đụng reserved word mới; collation hoặc mặc định `sql_mode` đổi; JDBC driver không tương thích với authentication protocol; extension PostgreSQL thiếu phiên bản trên máy đích; connection pool không tự nối lại khi primary/secondary switch.

**Nâng cấp database engine** là thay phiên bản phần mềm quản lý cơ sở dữ liệu, khác với tăng CPU/RAM hoặc đổi storage tier. Đây là thay đổi xuyên tầng: engine, parameter group, schema, SQL, driver, ORM, replication, proxy, network, backup, giám sát và kế hoạch khôi phục. Quy trình an toàn không kết thúc ở trạng thái RDS “Running” mà chỉ hoàn thành khi **kiểm thử dữ liệu và ứng dụng đạt**, có bằng chứng cutover, người chịu trách nhiệm, lịch giám sát và đường ứng phó sự cố.

Bài thuộc chương **Cơ sở dữ liệu quan hệ**, module **CLOUD_PROVIDERS_ALIBABA**. Module hướng dẫn xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản/RAM, VPC, ECS, OSS đến RDS/PolarDB, container ACK, serverless và tích hợp sự kiện; người học cần thiết kế an toàn, mở rộng, giám sát và kiểm soát chi phí. Tình huống xuyên suốt là API **Spring Boot đặt hàng** chạy trên ECS/ACK/SAE kết nối **RDS MySQL 5.7**, nâng lên 8.0 bằng hai con đường: **nâng trực tiếp nếu đủ điều kiện** hoặc **tạo RDS 8.0 mới và chuyển dữ liệu bằng Data Transmission Service (DTS)**.

> **Phạm vi và cảnh báo:** các hướng dẫn tham khảo tài liệu Alibaba Cloud đến **29/11/2026**. Hỗ trợ đường nâng, edition, disk, region và release thay đổi; **Console, precheck và tài liệu version/instance cụ thể** là nguồn quyết định khi triển khai. Mọi database name, ID, endpoint, tài khoản, số đo và kết quả kiểm thử đều mang tính minh họa. **Không chạy ALTER, upgrade, cutover, DTS migration hoặc restore lên production** chỉ dựa vào ví dụ của bài; việc thay đổi dữ liệu yêu cầu backup, chủ sở hữu và change approval.

## 1. Mục tiêu học tập

Sau khi học xong, người học có thể:

1. Phân biệt **major/minor/revision engine version**, instance specification, storage migration và schema migration.
2. Lập danh sách phụ thuộc **engine → SQL/schema → JDBC/ORM → application → proxy/replicas/DTS**.
3. So sánh các đường nâng cấp **RDS MySQL direct vs DTS**, **RDS PostgreSQL in-place/blue-green/zero-downtime/DTS** và đặc điểm riêng của **PolarDB**.
4. Thực hiện inventory và precheck **chỉ đọc** về version, table engines, SQL modes, collation, PostgreSQL extensions, replication, backup và quyền.
5. Kiểm thử **authentication, JDBC connectivity, transaction isolation, SQL semantics, migration scripts, stored procedures, triggers, encoding, timezone và performance**.
6. Thiết kế môi trường rehearsal bằng backup/restore hoặc migration vào instance **tách biệt**; tính **RPO/RTO** và thời gian đóng băng ghi.
7. Triển khai kế hoạch canary/blue-green và cutover có quy tắc **single writer**, không giả định rollback engine bằng một nút.
8. Dùng DTS full load/incremental sync/data verification đúng điều kiện, xử lý lag và chênh lệch dữ liệu.
9. Thiết lập quan sát RDS/PolarDB, API, CloudMonitor, Database Autonomy Service (DAS), SLS và cảnh báo kinh phí.
10. Hoàn thành lab thiết kế và báo cáo tương thích mà **không tạo/sửa dữ liệu production**.

## 2. Phân loại thay đổi trước khi chọn cách triển khai

| Thay đổi | Ví dụ | Tác động thường gặp |
|---|---|---|
| **Minor/patch** | AliSQL trong MySQL 8.0 thay bản build; AliPG cùng major | Bản vá lỗi/CVE, parameter, failover, kết nối ngắt ngắn |
| **Major version** | RDS MySQL 5.7 → 8.0; 8.0 → 8.4; PostgreSQL 14 → 16 | SQL/DDL/auth/plugin/API driver thay đổi; precheck, thử ứng dụng đầy đủ |
| **Revision/kernel** | PolarDB MySQL 8.0.1 kernel revision mới | Bản vá kernel, tính năng/optimizer; khả năng restart/failover |
| **Instance spec** | 2 vCPU/8 GiB → 4 vCPU/16 GiB | Thay capacity, có thể gây restart/switchover |
| **Storage type** | Local SSD → ESSD | Có thể đổi upgrade eligibility, throughput/latency/giá |
| **Schema migration** | Thêm `NOT NULL`, đổi index, sửa kiểu cột | Rủi ro lock/dữ liệu tương thích phiên bản app |
| **Database platform migration** | RDS MySQL → PolarDB for MySQL | Cần đánh giá compatibility, network, replication, pricing và cutover |

**Minor không đồng nghĩa thay đổi vô hại**; một bản vá có thể sửa optimizer hoặc hành vi truy vấn. **Major không chỉ là số lớn hơn**: protocol, SQL semantics, extension, replication và hành vi mặc định có thể khác.

### 2.1. Engine version khác client protocol version

Một Spring Boot service thường có:

- JDBC/MySQL Connector/J hoặc PostgreSQL JDBC driver trong application image.
- ORM Hibernate/JPA và Spring Data.
- Connection pool HikariCP, các thư viện Flyway/Liquibase.
- Database proxy hoặc read/write splitting layer.
- SQL statements của ứng dụng, stored procedures, triggers và scheduled jobs.

Engine có thể nâng cấp thành công trong RDS nhưng **ứng dụng vẫn lỗi** vì driver cũ không hiểu authentication/plugin, ORM dialect không phù hợp hoặc SQL mặc định thay đổi. Phải kiểm thử client với target engine **trước** ngày cutover.

## 3. Đặt thay đổi trong kiến trúc Alibaba Cloud

~~~mermaid
flowchart TB
  C["Web / Mobile client"] --> API["Spring Boot API on ECS / SAE / ACK"]
  API --> POOL["JDBC Driver + HikariCP + ORM"]
  POOL --> PROXY["RDS DB Proxy / Endpoint (nếu có)"]
  PROXY --> OLD["RDS MySQL 5.7: source"]
  OLD --> REPL["RDS secondary / read-only replicas"]
  OLD -. "DTS full + incremental sync" .-> NEW["RDS MySQL 8.0: target"]
  OLD -. "Backups / logs" .-> BACK["RDS Backup & PITR"]
  NEW -. "Metrics / slow query" .-> MON["CloudMonitor / DAS / SLS"]
  OLD -. "Metrics / slow query" .-> MON
  NEW --> VALID["Staging / canary & data verification"]
  VALID -. "Approved cutover" .-> POOL
~~~

Trong bản thiết kế, **source phải là authoritative writer** cho đến mốc cắt chuyển. DTS có thể đưa dữ liệu thay đổi sang target để giảm downtime; nhưng nếu đồng thời cho ứng dụng mới ghi vào target trong khi source tiếp tục nhận ghi, hệ thống có thể tạo **split brain**. Không dùng sơ đồ trên làm lệnh thao tác; đây là **mô hình trách nhiệm và đường dữ liệu**.

### Các phạm vi cần inventory

| Nhóm | Những gì phải ghi lại |
|---|---|
| Resource | Account/region, InstanceId, edition, disk, primary/secondary, read replicas |
| Engine | Current major/minor/patch; target version; ngày hỗ trợ cuối |
| Network | VPC, vSwitch, security group/whitelist, SSL/TLS, private endpoint |
| Users/auth | DB accounts/roles/grants, TLS CA, RAM/DTS roles, auth plugin |
| Schema | Tables, indexes, triggers, views, functions, procedures, events, partitions |
| Runtime | Java/Spring/Hibernate, JDBC driver, connection pool và retry |
| Data | Total size, hot tables, large blobs, binlog/WAL volume, transaction size |
| Operations | RPO/RTO, maintenance window, backup retention, cutover owner |
| Observability | QPS/TPS, p95, replication lag, deadlocks, slow SQL, resource usage |
| Cost | Source + target overlap, DTS tasks, storage/backup, bandwidth, test loads |

## 4. Vòng đời phiên bản: vì sao nâng cấp đúng lúc?

### 4.1. Security và support

Theo tài liệu **RDS MySQL Major engine version lifecycle** cập nhật tháng 10/2026, Alibaba Cloud có thể kéo dài thời gian hỗ trợ một số phiên bản sau khi cộng đồng MySQL đã kết thúc hỗ trợ. Nhưng hỗ trợ kéo dài **không bảo đảm mọi bản vá bảo mật upstream** và không phải lý do trì hoãn vô thời hạn.

Điều cần ghi vào hồ sơ:

1. **Community End-of-Life**.
2. **Alibaba Cloud RDS support timeline** của bản engine cụ thể.
3. Lộ trình nâng lên bản được RDS hỗ trợ, gồm intermediate versions.
4. Changelog những minor patches bắt buộc trước major.
5. Trách nhiệm kiểm thử và thay đổi của app owners.

MySQL 5.7 đã hết hỗ trợ cộng đồng trước năm 2026; theo bảng RDS cập nhật 10/2026, ngày kết thúc hỗ trợ RDS cho một số version vẫn có thể ở tương lai. **Ngày có dấu “estimated” có thể thay đổi**, nên phải đọc thông báo sản phẩm trước khi lập roadmap.

### 4.2. Minor và maintenance window

Theo hướng dẫn **RDS for MySQL minor version upgrade** cập nhật tháng 8/2026:

- Default của RDS MySQL là **auto minor engine upgrade** trong maintenance window, có thể chọn Manual theo điều kiện.
- Dù đặt Manual, bản có lỗi nghiêm trọng hoặc hết hạn/offline vẫn có thể bị hệ thống lên lịch nâng.
- Nâng minor có thể **primary/secondary switchover** và gây mất kết nối ngắn.
- **Không downgrade** về minor cũ sau upgrade; quá trình đang chạy không tự hủy ngang.
- Upgrade read-only instances trước primary theo logic của sản phẩm khi chúng quá cũ.

**Đừng đánh đồng maintenance window của RDS với lịch deploy application.** Hãy bảo đảm JDBC pool reconnect, client retry an toàn và thông báo vận hành để tránh sự cố xuất hiện như “RDS tự nhiên lỗi”.

## 5. RDS for MySQL: chọn đường major upgrade

Tài liệu **Upgrade the database version** của RDS MySQL cập nhật **02/11/2026** nêu hai nhóm:

1. **Direct upgrade trong Console** nếu edition/disk/engine/proxy/health đủ điều kiện.
2. **New RDS instance + Data Transmission Service (DTS)** nếu direct upgrade không được hỗ trợ hoặc cần môi trường đích riêng.

### 5.1. Upgrade path hỗ trợ

| Nguồn | Đích kế tiếp | Ghi chú |
|---|---|---|
| MySQL 5.5 | 5.6 | Các bản cũ, kiểm tra availability và điều kiện sản phẩm |
| MySQL 5.6 | 5.7 | Nâng tuần tự, cần special prechecks |
| MySQL 5.7 | 8.0 | SQL/client/collation/authentication thay đổi |
| MySQL 8.0 | 8.4 | Đường nâng được tài liệu RDS 2026 hỗ trợ |

**Không nâng nhảy từ 5.6 trực tiếp tới 8.0 bằng nút direct upgrade**. Khi có nhiều bước, mỗi lần cần precheck, backup, test và maintenance plan; không coi thao tác chain là một transaction có thể rollback.

### 5.2. Direct upgrade có điều kiện cụ thể

Các điều kiện nổi bật từ tài liệu 02/11/2026:

- **Serverless RDS MySQL không hỗ trợ direct major upgrade từ Console**; phải dùng DTS migration.
- Cluster Edition dùng **MySQL Group Replication (MGR)** không thể direct upgrade theo tài liệu.
- Các tables phải dùng **InnoDB**; một vài edition/disk có thêm hạn mức số bảng hoặc encryption.
- Instance phải ở trạng thái **Running**, primary/secondary khỏe, không có replication lag không chấp nhận được.
- **Database proxy** nếu có phải đạt **minimum minor version** cho path; tài liệu nêu **1.13.41+ cho 5.7→8.0** và **2.25.11+ cho 8.0→8.4**.
- Một số High-availability Edition với **premium performance local disk + TDE** phải dùng **DTS** do direct upgrade không hỗ trợ TDE, không thể vô hiệu hóa TDE đã bật.
- Instance family cũ bị ngừng có thể không eligible; xác nhận read-only instance spec/replica constraints.

**Không áp các điều kiện lên mọi RDS version/edition**. Lấy **Upgrade Check Report** của đúng instance để biết điều kiện nào đang chặn.

### 5.3. So sánh direct và DTS migration

| Tiêu chí | Direct Console upgrade | New target + DTS |
|---|---|---|
| Giữ nguyên instance/endpoint | Theo mode RDS direct | Đích có instance/endpoint riêng, cần switch |
| Nâng qua nhiều major một lần | Không; theo từng đường được hỗ trợ | Phụ thuộc compatibility của migration source/target |
| Rehearsal song song | Khó hơn, cần clone từ backup để test | Có thể test target trước cutover |
| Downtime | Switchover/upgrade window, tùy edition/disk | Thường phần đóng băng ghi + sync lag + switch |
| Rollback engine | **Không trực tiếp downgrade** | Có source cũ để quay traffic nếu data reconciliation phù hợp |
| Tổng phí | Chủ yếu phí RDS/backup/usage liên quan | Phải trả thêm target RDS + DTS + network/storage |
| Phù hợp | Đơn giản, precheck PASS, chịu được maintenance | Yêu cầu rehearsal, constraints direct hoặc giảm downtime |

**Đường DTS không mặc định an toàn hoặc “zero downtime”**. Nếu source/target có schema hoặc SQL không tương thích, DTS precheck fail, target thiếu grants, replication lag lớn, sequence/auto-increment sai hoặc cutover thiếu single-writer fence, vẫn có nguy cơ mất dữ liệu.

### 5.4. MySQL upgrade precheck

Đi theo **RDS Console → Instance → Major Version Upgrade → Upgrade Check → Create upgrade check report** khi được cấp quyền. Đọc blocking errors và warnings; xử lý thiếu InnoDB, replica delay, proxy, incompatible tables/parameters, instance type và đủ storage.

Trước major upgrade cần ghi **parameter templates/customization** vì template hệ thống có thể được thay bằng bản tương ứng trên target và **custom template có thể không được giữ**. Tránh dựa vào cấu hình chưa kiểm tra sau upgrade.

## 6. RDS PostgreSQL: không giống quy trình MySQL

Tài liệu RDS PostgreSQL **Major version upgrade** cập nhật **30/07/2026** mô tả bốn cách:

| Chế độ | Cơ chế | Ảnh hưởng vận hành | Điều cần hiểu |
|---|---|---|---|
| **In-place** | `pg_upgrade` trên instance hiện có | Có giai đoạn **read-only**; service interruption | Không có rollback về bản engine cũ bằng nút trực tiếp |
| **Blue-green** | Tạo RDS mới từ backup, `pg_upgrade` rồi switchover endpoint | Cần khoảng read-only; có môi trường thử riêng | Có tùy chọn giữ instance gốc và rollback theo điều kiện |
| **Zero-downtime** | Snapshot upgrade + **logical replication** catch-up | Ghi vẫn hoạt động phần lớn thời gian; final cutover có vài giây read-only | Không đồng nghĩa 0 giây ảnh hưởng; DDL bị hạn chế |
| **DTS migration** | New RDS target, full/incremental migration | Manual connection switch, verify data | Cần một task theo database khi có nhiều DB theo hướng dẫn |

### 6.1. Zero-downtime PostgreSQL có điều kiện

Theo hướng dẫn 20/08/2026:

- Source PostgreSQL **16 hoặc cũ hơn** theo sản phẩm tại thời điểm đó; dùng **cloud disk**, không phải mọi local disk/serverless/dedicated cluster eligible.
- `wal_level = logical` khi dùng logical replication; nếu không, precheck chặn.
- **DDL bị cấm** từ lúc bắt đầu tới khi switchover xong.
- Replication slot/pub/sub, lượng WAL, long transactions và sequence count ảnh hưởng đến lag/cutover.
- Đích tạo từ snapshot và `pg_upgrade`; source tiếp tục nhận updates tới giai đoạn cuối.
- Final switchover đặt source **read-only trong vài giây** tùy số sequences và transactions, nên “zero-downtime” là tên chế độ, không phải lời hứa tuyệt đối **0 giây chuyển trạng thái**.
- Một số DTS tasks/replication subscriptions cần **được tạo lại hoặc kiểm tra** sau nâng.

### 6.2. Extension và role

PostgreSQL phụ thuộc extension như `postgis`, `pg_stat_statements`, `pg_cron`, `pgvector` hoặc `pgaudit`. Bảng **Supported Extensions List** cập nhật 09/2026 có matrix theo **major/minor và edition**; một extension có thể không có cùng version trên target hoặc cần `shared_preload_libraries`.

Kiểm tra **extension installed version và available versions**, conversion functions, collation và authentication settings; không tự chạy `ALTER EXTENSION UPDATE` trên production chỉ vì target engine mới.

### 6.3. Không suy đoán về downgrade

`pg_upgrade`/in-place không có “undo” tương đương `git revert`. Blue-green giữ source có thể hỗ trợ quay traffic theo điều kiện, nhưng **sau khi target nhận ghi, dữ liệu mới không tự quay về source**. Phải có quyết định rollback dựa trên **RPO và đồng bộ ngược**; không chỉ đổi DNS rồi cho hai nhánh ghi song song.

## 7. PolarDB và RDS không dùng chung mọi upgrade API

**PolarDB for MySQL** có kernel, edition, database proxy và kiến trúc compute/storage tách biệt; engine/version có thể được công bố dưới dạng **MySQL-compatible 5.7 hoặc 8.0.1/8.0.2** với revision/build riêng. Không lấy lệnh RDS MySQL `UpgradeDBInstance...` hoặc các điều kiện disk/edition của RDS áp nguyên cho PolarDB.

- Kiểm tra **kernel version** trên PolarDB Console hoặc biến phiên bản do sản phẩm hỗ trợ.
- Đối chiếu **major/revision upgrade** trên đúng PolarDB edition và nguồn release notes.
- Với version/architecture migration, tài liệu hướng dẫn **tạo PolarDB target cluster** và đồng bộ dữ liệu theo phương án được hỗ trợ.
- MySQL compatibility không loại trừ khác biệt **JDBC driver, authentication, collation, SQL optimizer, proxy/session state, transaction behavior**.
- Nếu là PolarDB for PostgreSQL/Oracle-compatible engine, dùng tài liệu **sản phẩm và dialect riêng**; không coi PostgreSQL engine in-place của RDS áp dụng.

**Phân biệt ba hoạt động:** RDS major upgrade, PolarDB kernel/revision upgrade và migration từ RDS MySQL sang PolarDB có thể có các đường thực hiện/giá/HA hoàn toàn khác.

## 8. Kiểm kê read-only trước thay đổi: MySQL

Các câu lệnh sau **chỉ đọc** và dùng database user có quyền SELECT phù hợp. Dù `information_schema` không ghi dữ liệu, truy vấn trên hệ có hàng trăm nghìn bảng cũng có chi phí metadata; giới hạn điều tra ngoài giờ cao điểm.

~~~sql
-- Version, compatibility environment: SELECT/SHOW only.
SELECT VERSION() AS engine_version;
SHOW VARIABLES WHERE Variable_name IN (
  'version_comment',
  'sql_mode',
  'time_zone',
  'character_set_server',
  'collation_server',
  'collation_connection',
  'lower_case_table_names',
  'transaction_isolation',
  'default_authentication_plugin'
);

-- Kiểm tra table engines; direct major RDS yêu cầu InnoDB
-- theo những edition/path được tài liệu liệt kê.
SELECT TABLE_SCHEMA, ENGINE, COUNT(*) AS table_count
FROM information_schema.TABLES
WHERE TABLE_SCHEMA NOT IN ('mysql','information_schema',
                           'performance_schema','sys')
  AND TABLE_TYPE = 'BASE TABLE'
GROUP BY TABLE_SCHEMA, ENGINE
ORDER BY TABLE_SCHEMA, ENGINE;

-- Đếm bảng và dung lượng ước tính từng schema.
SELECT TABLE_SCHEMA,
       COUNT(*) AS tables,
       ROUND(SUM(DATA_LENGTH+INDEX_LENGTH)/1024/1024,1) AS estimated_mb
FROM information_schema.TABLES
WHERE TABLE_SCHEMA NOT IN ('mysql','information_schema',
                           'performance_schema','sys')
GROUP BY TABLE_SCHEMA
ORDER BY estimated_mb DESC;
~~~

**Lưu ý:** `SHOW VARIABLES WHERE Variable_name IN (...)` có thể không trả biến đã bị xóa ở một engine; đó là thông tin cần ghi, không phải luôn là lỗi query. `information_schema.TABLES.DATA_LENGTH` có thể là ước tính, không thay thế bảng dung lượng từ RDS Console.

### 8.1. SQL/connection traps của MySQL 5.7 → 8.0/8.4

| Nhóm thay đổi | Triệu chứng ứng dụng | Cách kiểm tra |
|---|---|---|
| Reserved keywords | `SQLSyntaxErrorException` ở cột/bảng tên `rank`, `window` | Scan SQL, migrate identifiers/quote đúng quy định |
| `sql_mode`/strictness | INSERT lỗi hoặc giá trị trước đây bị ép kiểu | So settings và test dữ liệu biên |
| Collation | `Illegal mix of collations`, lọc/sort tiếng Việt khác | Audit column/database/connection collation |
| Auth plugin / TLS | JDBC auth handshake fail, SSL errors | Driver version, user plugin, certificate/TrustStore |
| Charset | Ký tự Unicode/emoji bị lỗi | Test `utf8mb4`, end-to-end encoding |
| Query optimizer | Query plan và latency thay đổi | EXPLAIN/slow SQL/Performance Insights/DAS |
| Collation/unique | Unique constraint phát hiện trùng mới | Test dữ liệu thật với indexes |
| DDL/metadata | Query dùng hàm/kiểu cũ hoặc implicit conversion | Test migrations và stored routines |
| Timezone | Timestamp và timezone lệch | UTC boundaries, JVM timezone, DB server/session |
| Connector/ORM | `CommunicationsException`, dialect mismatch | HikariCP/JDBC/Hibernate upgrade matrix |

**Không chạy hàng loạt `ALTER TABLE CONVERT TO CHARACTER SET...` trực tiếp trên production để “sửa collation”**. Lệnh có thể rebuild bảng, lock hoặc thay uniqueness/sort semantics. Hãy phân tích dataset, DDL size, plan migration trong staging và phê duyệt riêng.

### 8.2. Kiểm tra collation và routine inventory

~~~sql
-- Read-only: xem những bảng/cột dùng collations khác nhau.
SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_COLLATION
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'orders'
  AND TABLE_TYPE = 'BASE TABLE';

SELECT TABLE_NAME, COLUMN_NAME, CHARACTER_SET_NAME, COLLATION_NAME
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = 'orders'
  AND CHARACTER_SET_NAME IS NOT NULL;

-- Inventory thay đổi schema có thể cần kiểm thử.
SELECT ROUTINE_SCHEMA, ROUTINE_TYPE, COUNT(*) AS total
FROM information_schema.ROUTINES
WHERE ROUTINE_SCHEMA = 'orders'
GROUP BY ROUTINE_SCHEMA, ROUTINE_TYPE;

SELECT TRIGGER_SCHEMA, COUNT(*) AS triggers
FROM information_schema.TRIGGERS
WHERE TRIGGER_SCHEMA = 'orders'
GROUP BY TRIGGER_SCHEMA;
~~~

Có thể một RDS MySQL 5.7 dùng `utf8mb4_general_ci` trong các cột cũ, trong khi mặc định MySQL 8.0 liên quan `utf8mb4_0900_ai_ci` trong một số tình huống. **Không kết luận tất cả table collation tự đổi chỉ vì nâng engine**. Phải kiểm tra bằng `information_schema` trên target, và dùng explicit collation khi logic so sánh yêu cầu.

## 9. Kiểm kê read-only trước thay đổi: PostgreSQL

~~~sql
-- PostgreSQL, có thể chạy bằng psql hoặc client có quyền.
SELECT version();
SHOW server_version;
SHOW server_version_num;
SHOW client_encoding;
SHOW TimeZone;
SHOW default_transaction_isolation;
SHOW wal_level;
SHOW max_wal_senders;

-- Extension hiện có, chú ý version và schema.
SELECT e.extname,
       e.extversion,
       n.nspname AS schema
FROM pg_extension e
JOIN pg_namespace n ON n.oid = e.extnamespace
ORDER BY e.extname;

-- Danh sách extension được engine hiện tại cung cấp.
SELECT name, default_version, installed_version
FROM pg_available_extensions
ORDER BY name;

-- Có replication slots / subscriptions không?
SELECT slot_name, slot_type, active
FROM pg_replication_slots;
SELECT subname, subenabled FROM pg_subscription;
~~~

Những câu truy vấn này không tự thay cấu hình. `pg_subscription` có thể cần quyền phù hợp; `permission denied` khác kết quả không có subscription. Trước mở bản quyền đọc nhạy cảm, hãy xin role giám sát có phạm vi thích hợp.

### 9.1. PostgreSQL compatibility checklist

- **SQL dialect:** reserved words, function behavior, casting, grouping, JSON/JSONB semantics, query planner.
- **Collation/locale:** ICU/libc version, text comparison và index correctness.
- **Extensions:** compatibility của `postgis`, `pg_cron`, `pg_stat_statements`, `pgaudit`... theo edition/major.
- **Driver:** PostgreSQL JDBC version, server-side prepared statements, SSL/TLS, SCRAM.
- **Auth:** role/login, grants/default privileges, `pg_hba.conf` do managed service kiểm soát.
- **Schema:** foreign keys, identity/sequences, materialized views, partitioning, triggers.
- **Replication:** logical slots/publications/subscriptions, DDL freeze, WAL growth, replication lag.
- **Queries:** EXPLAIN (không ANALYZE khi chưa cho phép), benchmark thực tế trên cloned dataset.
- **Security:** extensions requiring privileged operations có thể bị RDS hạn chế dù chạy trên self-managed PostgreSQL thì dùng được.

**Extension có trong danh sách available chưa chắc được phép CREATE trong edition đang dùng.** RDS giới hạn một số extensions vì bảo mật, và các extension cần `shared_preload_libraries` có thể đòi restart. Đối chiếu bảng supported extensions của đúng **target**.

## 10. Kiểm thử ứng dụng: vượt ra ngoài “kết nối được”

### 10.1. Test pyramid cho database upgrade

~~~mermaid
flowchart TD
  A["Static compatibility inventory"] --> B["Unit SQL / ORM migration tests"]
  B --> C["Integration tests against target RDS clone"]
  C --> D["Data reconciliation + property checks"]
  D --> E["Load / latency / failover tests"]
  E --> F["Canary/read-only verification"]
  F --> G["Approved production cutover"]
~~~

| Mức | Mục tiêu | Ví dụ assertion |
|---|---|---|
| **Static** | Scan SQL, config, driver, functions, reserved words | Không có unsupported API/SQL rõ ràng |
| **Unit** | Repository/ORM SQL generation | Pagination, nulls, timestamp, JSON mapping |
| **Integration** | App kết nối target engine thật | JDBC auth/TLS, CRUD, transactions |
| **Data** | Đủ rows và hash/manifest hợp lệ | Count + business aggregates + samples |
| **Performance** | Latency/throughput tương đương hoặc tốt hơn | p95 read/write, deadlock, slow queries |
| **Failure** | Reconnect và retry sau failover | Không double-charge, no lost confirmation |
| **Security** | Least privilege/PII/secret access | Read/write role được tách, audit hoạt động |
| **Cutover rehearsal** | Đo downtime/lag/rollback decision | Đạt RTO/RPO, health gates |

### 10.2. Spring Boot, JDBC và connection pool

Một ứng dụng Java có thể chạy ổn trên MySQL 5.7 với driver cũ nhưng bị từ chối khi nói chuyện với MySQL 8.0 hoặc 8.4. Cần cập nhật **Connector/J** theo compatibility table, **Hibernate dialect**, Spring Boot JDBC dependencies và kiểm tra TLS/auth.

~~~properties
# Application test environment only. Khai báo qua secret manager/env.
# Không dùng password thật hoặc hardcode credential production.
spring.datasource.url=jdbc:mysql://db-test.example.invalid:3306/orders?useUnicode=true&characterEncoding=utf8
spring.datasource.username=orders_read_test
spring.datasource.password=${DB_PASSWORD}

# Những giá trị dưới đây là ví dụ cho bài test, không phải tuning mặc định.
spring.datasource.hikari.maximum-pool-size=10
spring.datasource.hikari.minimum-idle=2
spring.datasource.hikari.connection-timeout=5000
spring.datasource.hikari.validation-timeout=3000
~~~

**TLS:** trong production cần cấu hình `sslMode=VERIFY_IDENTITY`/trust store theo driver và CA của RDS khi chính sách yêu cầu; không bỏ `verifyServerCertificate` để “chữa” lỗi TLS. `spring.datasource.password` trong tệp này là placeholder minh họa: thực tế đưa secrets qua deployment secret/credential provider có bảo vệ, và không commit tệp chứa mật khẩu.

### 10.3. Một bộ integration test tối thiểu

1. **Khởi tạo connection pool** và thực hiện SELECT 1/health check.
2. **Transaction atomicity:** tạo order + order_items, rollback khi step thất bại.
3. **Isolation:** test concurrent writes/unique constraints; tránh double payment.
4. **Unicode:** tên tiếng Việt có dấu, emoji, case folding, trim/trailing spaces.
5. **Time:** UTC/local timezone, DST trong dữ liệu quốc tế, fractional timestamp precision.
6. **Pagination/sort:** ORDER BY có tie-breaker, collation và LIMIT/OFFSET ổn định.
7. **Schema migrations:** Flyway/Liquibase chạy trên target clone; không mang schema lock tới production vô ý.
8. **Long transactions/deadlocks:** job concurrent vẫn hoạt động dưới tải gần thật.
9. **Prepared statements/JSON:** ORM generated SQL không vướng dialect mới.
10. **Failover:** thử connection recycle và retry idempotent trong staging.
11. **Read-only replicas:** đọc nhất quán theo mô hình, không kiểm chứng một order vừa ghi qua replica bị lag nếu không chấp nhận stale reads.
12. **Performance budget:** p95/p99, CPU, slow queries, buffer hit và connection count trong range đã duyệt.

**Một health endpoint trả 200 không chứng minh transaction và dữ liệu vẫn đúng.** Tối thiểu cần smoke test **read + write + rollback**, chạy trên instance **test được phép ghi**, không phải production trước cutover.

## 11. Backup, PITR và khả năng khôi phục

### 11.1. RPO/RTO khác nhau thế nào?

- **RPO (Recovery Point Objective):** tối đa được mất bao nhiêu dữ liệu nếu lỗi xảy ra.
- **RTO (Recovery Time Objective):** bao lâu để khôi phục ứng dụng về khả dụng.
- **Maintenance downtime:** thời gian API không thể phục vụ vì switchover/DDL freeze, phải đo riêng.

Ví dụ đơn hàng cần RPO **không quá 1 phút** và RTO **không quá 10 phút**. Bản backup cách đây 12 giờ không đủ nếu không có incremental logs hoặc replication hợp lệ.

### 11.2. Backup trên RDS

Theo tài liệu RDS **Backup and restoration** 2026, khôi phục từ **backup set** hoặc **point-in-time recovery** thường tạo **instance mới/clone**, không ghi đè trực tiếp source. PITR cần backup logs/binlogs/WAL theo engine và edition. Sao lưu trước upgrade phải **kiểm tra có thể restore và đọc được dữ liệu**, không chỉ xem nút Backup success.

Checklist:

- Policy backup có active không? Full backups và log retention đủ chưa?
- Latest successful backup timestamp, backup chain và log gap.
- Clone restore rehearsal hoàn tất ở đúng engine/version được hỗ trợ không?
- Tables/rows/constraints/grants và key management còn đúng không?
- Có đủ thời gian/dung lượng/budget cho restore target không?
- TDE/KMS encryption key có khả dụng và quyền decrypt hợp lệ không?
- Khi cần rollback sau cutover, data changes trên target có được sao chép ngược hay phải chịu RPO?

**Snapshot/backup không thay thế rollback button.** Khi engine major đã nâng và ứng dụng ghi dữ liệu mới, muốn quay về phiên bản cũ có thể phải **restore backup vào instance khác** và thực hiện recovery/migration **có thể mất những ghi sau mốc sao lưu** nếu không có đường đồng bộ ngược.

## 12. Chọn đường nâng cấp theo downtime và rollback

~~~mermaid
flowchart TD
  S{"Nâng major hay minor?"}
  S -->|"Minor"| M["Đọc maintenance window + reconnect; test patch"]
  S -->|"Major"| E{"RDS engine/edition cho phép direct?"}
  E -->|"Không"| DTS["New target + DTS/replication"]
  E -->|"Có"| R{"Downtime và rollback tolerance?"}
  R -->|"Chịu interruption; precheck PASS"| DIRECT["Direct/in-place upgrade"]
  R -->|"Muốn rehearsal/giữ source"| BG["Blue-green hoặc new target + DTS"]
  R -->|"Rất thấp, PostgreSQL đủ điều kiện"| ZERO["PG zero-downtime mode + short read-only cutover"]
  DIRECT --> TEST["App tests + data verification"]
  BG --> TEST
  ZERO --> TEST
  DTS --> TEST
  TEST --> CUT["Change approval / cutover / monitoring"]
~~~

### 12.1. Ma trận quyết định

| Tiêu chí | Direct/in-place | Blue-green managed | New target + DTS |
|---|---|---|---|
| Cần source/target cùng tồn tại để rehearsal | Không mặc định; phải clone riêng | Có theo quy trình | Có |
| Endpoint thay đổi | Có thể không | PG mode có thể auto switch original address | Cần đổi endpoint/connection routing |
| Time read-only | Có thể phút/switchover ngắn theo mode | Có giai đoạn read-only/cutover | Do write fence và sync lag kiểm soát |
| Rollback source | Không direct downgrade | Có điều kiện trước/sau cutover | Source còn nếu giữ, nhưng data divergence là rủi ro |
| Data validation | Phải làm ngoài workflow | Staging tests/verification | DTS data verification có điều kiện |
| Chi phí overlap | Ít hơn (nhưng backup vẫn tính) | New RDS instance tính phí | New RDS + DTS tasks/traffic |
| Instance support | Phụ thuộc engine, edition/disk | Theo engine/edition | Phụ thuộc DTS source/target matrix |

Một số **RDS PostgreSQL zero-downtime mode** được giới thiệu không thu phí **thao tác nâng** nhưng vẫn có thể phát sinh **instance và storage/billing liên quan** theo hình thức triển khai. Bảng này là khung chọn đường; **không suy diễn mọi hình thức blue-green/zero-downtime đều có cho MySQL**.

## 13. Chuẩn bị migration bằng DTS: full + incremental + verification

### 13.1. Các giai đoạn

~~~mermaid
sequenceDiagram
    participant App as Application (source writer)
    participant S as RDS source 5.7
    participant DTS as DTS migration task
    participant T as RDS target 8.0
    App->>S: Reads / writes bình thường
    DTS->>S: Full schema/data load
    DTS->>T: Restore base data
    loop Incremental replication
      S->>DTS: Binlog/CDC changes
      DTS->>T: Apply changes, measure latency
    end
    Note over T: Kiểm chứng target, drivers, schema, performance
    App->>S: Stop/fence writes tại cutover
    S-->>DTS: Final changes
    DTS->>T: Catch up đến checkpoint
    Note over DTS,T: Verify lag & consistency
    App->>T: Single-writer switch
    App->>T: Post-cutover monitoring
~~~

DTS thường cần **privileges trên source/target**, log retention, networking và nguồn dữ liệu được hỗ trợ. **Tạo task với Full Data Migration + Incremental Data Migration** khi kịch bản cần giảm downtime; DTS chỉ chuyển các đối tượng/tính năng được chọn và hỗ trợ, không mặc nhiên copy toàn bộ **RAM/network/parameter templates/SSL settings/DB user secrets**.

### 13.2. Data verification có giới hạn

Tài liệu **DTS Configure data verification** cập nhật **12/10/2026** nhấn mạnh:

- Có **full verification** và **incremental verification** theo mode.
- Với các bảng lớn **không có primary key hoặc unique index**, DTS có thể không verify; **incremental verification đòi key phù hợp**.
- Verification **đọc dữ liệu trên cả source và target**, có thể tăng CPU/IO và ảnh hưởng ứng dụng. Đánh giá tải, lên lịch off-peak hoặc dùng clone theo quy trình được duyệt; không chạy kiểm tra toàn bảng dung lượng lớn giữa giờ cao điểm chỉ để chốt báo cáo.
- DTS không hỗ trợ verification trong một số topology/mode; báo cáo “success” chỉ bao phủ **đối tượng được verify**.
- Full verification thường bắt đầu sau khi full load hoàn tất và incremental latency đạt điều kiện.
- Nếu source/target còn ghi ngoài phạm vi migration, so sánh có thể bị nhiễu.

**Không thay quy trình tính đúng dữ liệu nghiệp vụ bằng duy nhất row count.** Cần đối chiếu **checksum/aggregate/uniqueness/foreign key/financial totals**, thiết kế cùng snapshot hoặc sau khi replication catch-up để tránh kết quả sai do snapshot khác nhau.

### 13.3. Cần đóng băng gì tại cutover?

- **Source writes** từ app, jobs, webhooks, queues và admin scripts.
- **DDL migrations** và thay đổi schema trên cả hai phía.
- Các **DTS tasks liên quan** có thể tạo xung đột hoặc replication slots ngoài kế hoạch.
- **Read-only replica traffic** và proxy routing để tránh request đi sai primary.
- Các tác vụ batch không idempotent hoặc transaction dài còn mở.

Sau khi xác nhận write fence, cần chờ **replication lag → near zero/zero theo công cụ**, đối chiếu checkpoint/GTID/LSN (tùy engine), chuyển endpoint hoặc alias, kiểm tra write ở target và duy trì source read-only theo kế hoạch retention. **Không cho cả hai DB nhận writes độc lập** nếu chưa có thiết kế multi-writer conflict resolution thực sự.

## 14. Rehearsal: tạo môi trường tương thích trước ngày triển khai

**Rehearsal không phải chạy thử trực tiếp trên production rồi xem có lỗi không.** Phải có một **clone từ backup/restore hoặc migration target** có engine mới, cấu hình và dữ liệu **gần thực tế nhưng được phân quyền phù hợp**. Ưu tiên dùng dữ liệu đã **mask/tokenize thông tin nhạy cảm**; nếu restore dữ liệu production thật, account/region/role và log retention của test phải tuân theo chính sách dữ liệu như production.

### 14.1. Những gì phải giữ giống production

| Phần tử | Yêu cầu mức độ tương đương |
|---|---|
| Engine | Đúng major/minor/patch target |
| Edition/disk | Tương đồng nếu performance/behavior phụ thuộc tier |
| Parameter group | `sql_mode`, timezone, collation, max_connections, SSL, WAL/binlog |
| Schema | Toàn bộ DDL, triggers, routines, extensions và indexes |
| Data | Kích thước/histogram lớn và giá trị biên; masking hợp lệ |
| Client | Cùng Docker image, JDBC/ORM, JDK, connection pool |
| Network | VPC/routing/TLS/whitelist/proxy gần thật |
| Traffic | Read/write mix, peak concurrency và long transactions |
| Observability | Slow query logs/CloudMonitor/DAS, application traces |
| Backup | Restore thử cả data và permission, không chỉ schema |

**Nếu clone chỉ có 100 bản ghi giả**, nó có thể giúp tìm SQL syntax errors nhưng **không giúp đo ảnh hưởng optimizer, index/cardinality và replication lag** ở quy mô 100 triệu rows.

### 14.2. Bốn lần chạy thử được khuyến nghị

1. **Functional rehearsal:** test CRUD, login, thanh toán, optimistic lock, isolation, job/trigger.
2. **Data rehearsal:** restore/full+incremental vào target, kiểm tra rows, checksums, totals, views.
3. **Performance rehearsal:** replay có giới hạn read/write traffic, đo p95/p99, buffer, deadlocks.
4. **Failure/cutover rehearsal:** mô phỏng freeze writes, đổi endpoint, forced reconnect và tình huống chuyển hướng ngược khi target chưa nhận writes.

Ghi **thời gian chạy, thời điểm UTC, owner, engine build, dataset fingerprint, test failures và kết quả remediation**. Một lần chạy tốt nhưng sau đó JDBC dependency hay parameter template đổi thì phải chạy lại phần tương ứng.

## 15. Runbook A — Nâng RDS MySQL trực tiếp trong Console

**Chỉ dùng khi instance đáp ứng đường direct upgrade cụ thể**, downtime đã được duyệt và operator có quyền hợp lệ. Runbook mô tả trình tự, **không phải yêu cầu thực thi**.

### A1. Trước change window

1. Xác nhận đúng **account/region/InstanceId**, engine, source/target, HA edition, disk, read-only replicas, proxy và TDE.
2. Chạy **Major Version Upgrade Check Report** và đưa mọi blocking items về PASS; ghi warnings được duyệt.
3. Đối chiếu runtime/app compatibility, SQL collation, JDBC, Hibernate, stored procedures và định dạng dữ liệu.
4. Ghi **parameter template và các parameter custom**, vì một số tham số cũ có thể bị loại trên target.
5. Xác nhận **RDS Backup & Restoration** có backup gần nhất, log backup/PITR và **thử restore ra clone**.
6. Đặt **maintenance window**, thông báo user và các đội phụ thuộc, chuẩn bị ứng dụng graceful degradation/retry.
7. Kiểm tra **storage headroom** và log retention theo hướng dẫn của instance; không để hết disk trong upgrade.
8. Đặt freeze cho schema migrations, batch writers và các release app không liên quan.

### A2. Trong change window

- Tạm dừng batch/DDL không tương thích và xác nhận các connection pools có cơ chế reconnect.
- Trên **RDS Console → Major Version Upgrade**, chọn target và report thành công, kích hoạt chỉ khi **change approval đã cấp**.
- Theo dõi task state, primary/secondary switchover, read-only replicas và connection errors.
- **Không khởi chạy thêm restart/resize/migration** khi trạng thái engine đang Upgrading.
- Kiểm tra engine version và health sau khi task báo Completed. Một số mode có khoảng **ngắt kết nối rất ngắn**; không bảo đảm giá trị gián đoạn cố định trong mọi workload.

### A3. Sau upgrade

1. Xác minh version/patch, parameter values và instance endpoints.
2. Smoke test read-only trước; sau đó thực hiện **write test ở môi trường đã được phép** và check rollback behavior của transaction.
3. Kiểm tra data correctness (đếm, aggregates, business invariants), replication lag và read replicas.
4. Chạy regression suite, p95/p99 và so baseline, kiểm tra slow SQL/query plans.
5. Theo dõi ứng dụng, JDBC errors, pool exhaustion, SLS/CloudMonitor và DAS trong cửa sổ quan sát đã duyệt.
6. Đóng change ticket chỉ khi tất cả tiêu chí PASS; cập nhật inventory, driver support và hướng dẫn ứng phó.

**Nếu phát sinh lỗi sau nâng trực tiếp, không thử “downgrade MySQL engine” tại Console**: RDS không hỗ trợ direct rollback major. Dùng kế hoạch phục hồi đã chuẩn bị: restore nguồn dữ liệu vào instance tương thích và chuyển workload theo RPO, hoặc fix application forward nếu an toàn hơn.

## 16. Runbook B — MySQL new target + DTS và blue-green ứng dụng

Con đường này thường được chọn khi **RDS serverless/TDE/instance restrictions không cho direct upgrade**, cần rehearsal ở target hoặc muốn giảm giai đoạn đóng băng ghi.

### B1. Chuẩn bị target

1. Tạo **RDS MySQL 8.0 target instance** ở region/VPC/zone phù hợp, database version và instance spec được DTS hỗ trợ.
2. Thiết lập network whitelist/security groups, TLS CA, RAM/DB credentials đúng nguyên tắc tối thiểu.
3. Chuẩn bị schema migration/DDL và DB parameter compatibility trước khi đồng bộ.
4. Xác nhận quota storage và target đủ capacity cho full data + binlogs + future growth.
5. Tạo DTS **full data + incremental migration** bằng phương pháp do tài liệu engine/source/target hỗ trợ.
6. Chạy **DTS precheck**, xử lý source privileges, binlog retention, lack of primary keys, charset và object compatibility.

### B2. Đồng bộ và kiểm chứng

~~~mermaid
flowchart LR
  APP["Orders API"] -->|"writer"| SRC["Source MySQL 5.7"]
  SRC -->|"Full + incremental CDC"| DTS["DTS"]
  DTS --> TGT["Target MySQL 8.0"]
  TGT --> APPTEST["App vNext / compatibility tests"]
  SRC --> SNAP["Backup / PITR"]
  TGT -. "Data verification" .-> SRC
~~~

Trong pha migration, **ứng dụng production vẫn chỉ ghi source**. Test target nên sử dụng **account read-only** hoặc fixture riêng để không ảnh hưởng đến state đồng bộ. **Không ghi test transaction vào bảng đang là đích replication**; nếu cần integration writes, dùng một target clone riêng từ target hoặc tách database test không thuộc migration.

### B3. Checklist cutover có người giám sát

| Mốc | Hành động | Bằng chứng |
|---|---|---|
| T-60 phút | Thông báo, dừng schema changes, xác nhận target health | Change ticket + dashboards |
| T-15 phút | Tạm dừng noncritical writers/batch | Queue drain, app jobs paused |
| T0 | **Write fence** tất cả production writers vào source | Source không còn transaction mới ngoài replication |
| T+ | DTS incremental catch-up và final verification | Replication delay zero hoặc ngưỡng đã duyệt |
| T+ | Đổi endpoint/secret config/connection routing | New target version, TLS, user/role PASS |
| T+ | Recycle JDBC pools theo runbook, enable writer trên target | Read/write/transaction smoke PASS |
| T+ | Monitor theo SLO và data invariants | Error rate, p95, queries, totals PASS |
| T+ quan sát | Giữ source read-only và backup theo retention | Không dual writes, clear restore owner |

Không coi **DNS TTL = 60s** là chắc mọi client đổi endpoint trong 60s; JVM DNS caching, JDBC pool và proxy có thể giữ kết nối lâu hơn. Dùng **connection draining/recycle có kế hoạch**, xác nhận địa chỉ thực client đang kết nối và bảo đảm một writer tại mỗi thời điểm.

### B4. Dữ liệu sau cutover

Nếu target đã nhận đơn hàng mới, source cũ **không tự có** các đơn này. Muốn traffic rollback tới source, cần:

- **Quyết định dừng nhận ghi** và chọn thời điểm khôi phục.
- Đánh giá khả năng reverse migration/replication **đúng version và data types**. DTS không hỗ trợ mọi đường ngược.
- Nếu không có reverse sync đáng tin, phải chấp nhận **RPO mất những ghi sau cutover** hoặc **roll forward** bằng bản vá app.
- Lưu source trong thời gian được phê duyệt, không xóa ngay vì mục tiêu tiết kiệm.

Không triển khai “rollback” bằng cách đổi URL lại source khi target đã nhận dữ liệu quan trọng mà không có quy trình reconcile.

## 17. Runbook C — RDS PostgreSQL và đặc thù logical replication

### C1. Chọn phương thức

- **In-place** khi các điều kiện hỗ trợ đúng, downtime read-only chấp nhận được và không yêu cầu giữ old primary làm rollback đơn giản.
- **Blue-green** khi muốn **bản target riêng** để xác minh và cơ chế endpoint switchover có hỗ trợ.
- **Zero-downtime** khi không thể chấp nhận nhiều phút read-only, đáp ứng `wal_level=logical`, storage/edition và giới hạn DDL.
- **DTS** khi các mode managed không phù hợp hoặc cần data verification/service migration riêng.

Theo tài liệu PostgreSQL, đối với **blue-green**, target được tạo từ backup/source và có chi phí instance riêng; switchover có thể chuyển **original endpoint** sang target. **Zero-downtime** dùng logical replication và cấm DDL trong thời gian upgrade. Không suy ra cả hai có cùng rollback mechanics.

### C2. PostgreSQL precheck tập trung vào dữ liệu

| Vấn đề | Tại sao ảnh hưởng | Cách xác minh |
|---|---|---|
| Extension | Version target hoặc preloading không hỗ trợ | `pg_extension`, supported extension list |
| `wal_level` | Logical replication không chạy nếu sai | `SHOW wal_level;` |
| Long transactions | Tăng WAL backlog/lag | `pg_stat_activity` theo quyền |
| Sequences/identity | Sequence sync tại cutover có thể tăng thời gian read-only | Inventory `pg_sequences` |
| Replication slots | Slot xung đột/tăng WAL; upgrade có thể làm mất slot | `pg_replication_slots` |
| Subscriptions/publications | Không luôn được preserve | `pg_subscription`, `pg_publication` |
| DDL | DDL không được phép trong zero-downtime window | Freeze Flyway/Liquibase và DBA changes |
| Parameter changes | Một số values bị xóa/reset theo major | Export danh sách trước |
| Table primary key | Logical replication/DTS verification cần key phù hợp | Inventory PK |
| Locale/collation | Sắp xếp và index behavior có thể khác | Test text queries và index plans |

### C3. SQL kiểm tra an toàn cho PostgreSQL

~~~sql
-- Read-only inventory; giới hạn ở database mà operator được phép xem.
SELECT current_database(), current_user;
SELECT version();

-- Chỉ đếm metadata, không quét dữ liệu bảng.
SELECT schemaname, COUNT(*) AS user_tables
FROM pg_tables
WHERE schemaname NOT IN ('pg_catalog','information_schema')
GROUP BY schemaname
ORDER BY schemaname;

-- DDL cần inventory trước upgrade.
SELECT n.nspname AS schema_name,
       c.relkind,
       COUNT(*) AS objects
FROM pg_class c
JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname NOT IN ('pg_catalog','information_schema')
GROUP BY n.nspname,c.relkind
ORDER BY n.nspname,c.relkind;

-- Chỉ xem trạng thái, không đổi extension.
SELECT extname, extversion
FROM pg_extension
ORDER BY extname;

-- Số sequence (không cần nextval và không thay giá trị).
SELECT COUNT(*) AS sequence_count FROM pg_sequences;
~~~

Không gọi `nextval` chỉ để xem trạng thái sequence; nó **thay đổi sequence state**. Nếu cần xem `last_value`, yêu cầu quyền và hiểu semantics cache/transaction. Với inventory lớn, query metadata nên chạy off-peak.

### C4. Những điều không được làm trong zero-downtime mode

- Không chạy Flyway/Liquibase thay DDL trên source sau khi zero-downtime bắt đầu nếu tài liệu cấm.
- Không bỏ qua WAL storage/replication slot monitoring.
- Không giả định “số row equal” là đủ nếu sequence, grant và extension khác.
- Không thay `wal_level` khi chưa hiểu restart/replication policy.
- Không cho multiple writers cùng cập nhật target.
- Không bỏ qua cutover read-only window khi công bố RTO.

## 18. Rollback, roll-forward và điểm quyết định dừng

### 18.1. Ba lựa chọn khi gặp sự cố

| Tình huống | Phương án |
|---|---|
| Lỗi driver/ORM nhưng DB engine và dữ liệu OK | **Roll forward app**: hotfix driver, SQL, config hoặc rollback app version nếu backward compatible |
| Đã nâng **in-place major**, dữ liệu chưa bị phá | Fix app hoặc **restore/migrate vào instance khác**; engine không downgrade trực tiếp |
| Đã cutover sang new target và **chưa nhận ghi** | Có thể trả traffic về source nếu có bằng chứng source intact và mọi clients/queues đã dừng |
| Target **đã nhận ghi** | Phải reconcile/reverse sync/khôi phục transaction, hoặc chấp nhận RPO theo phê duyệt |
| Data corruption thực sự | Freeze writes, phân tích backup/PITR và restore vào môi trường cô lập, xác minh trước khi switch |

### 18.2. Decision tree

~~~mermaid
flowchart TD
  A["Post-upgrade alert"] --> B{"Có dữ liệu sai/mất?"}
  B -->|"Có"| F["Stop writes + forensic + restore validation"]
  B -->|"Không"| C{"Chỉ app/client incompatibility?"}
  C -->|"Có"| FIX["Fix driver/SQL/config or app rollback"]
  C -->|"Không"| D{"Đã cutover, target đã nhận writes?"}
  D -->|"Chưa"| REV["Check source, return traffic nếu đủ điều kiện"]
  D -->|"Rồi"| PLAN["RPO review, reverse sync nếu supported, data reconciliation"]
  F --> OWNER["Incident commander + DBA decision"]
  FIX --> OWNER
  REV --> OWNER
  PLAN --> OWNER
~~~

**Chỉ nhân sự được phân quyền mới quyết định revert traffic hoặc restore.** Một người nhìn HTTP 500 và tự đổi DNS về source có thể làm mất orders vừa được ghi ở target.

### 18.3. Rollback window và business RPO

- **T0**: bắt đầu cutover; target chưa có user writes.
- **T1**: target bắt đầu ghi mới.
- **T2**: phát hiện lỗi nghiêm trọng.

Quay về source tại T2 mà không chuyển các transaction từ T1 đến T2 có thể **mất một khoảng dữ liệu**. RPO cần xét **số giao dịch và giá trị tài chính**, không chỉ phút. Cần xác nhận đường reverse replication **thực sự hỗ trợ semantics/DDL/collation của target**; có khi chỉ còn hướng **roll-forward + hotfix**.

## 19. Kiểm thử ứng dụng nâng cao: driver, SQL và ORM

### 19.1. JDBC và Spring Boot

| Thành phần | Điều phải kiểm tra |
|---|---|
| MySQL Connector/J | Release compatible với MySQL 8.0/8.4, auth plugin, TLS |
| PostgreSQL JDBC | Server major support, SCRAM/TLS, prepared statements |
| Spring Boot | Managed dependencies và datasource auto-config |
| Hibernate/JPA | Dialect SQL generated, identity/sequences, pagination |
| HikariCP | Max pool size, maxLifetime/idleTimeout, keepalive, connection validation |
| Flyway/Liquibase | Supported engine version, migration checksum/state |
| JDBC timezone | UTC/storage semantics của Timestamp/OffsetDateTime |
| Application retries | Transient vs permanent errors, idempotency |
| Secrets/RAM | Auth/permission không dựa credential cũ trong image |

**Không có một “minimum JDBC version” áp cho mọi RDS/PolarDB/Java runtime.** Dùng **driver support matrix** của exact target cùng bản Spring Boot. Một tài liệu PolarDB MySQL 8.0 khuyến nghị MySQL Connector/J **8.0 trở lên** trong kịch bản migration từ MySQL 5.7, nhưng đây là điều kiện tham khảo theo sản phẩm, không chứng nhận mọi patch driver đều hợp lệ.

### 19.2. Test transaction và tính đúng dữ liệu

Dùng test database tách biệt, có dữ liệu giả. Các trường hợp đáng kiểm tra:

1. Tạo order và order_items trong **cùng transaction**, rollback nếu step thứ hai fail.
2. Hai requests cùng đặt một item khi tồn kho gần 0: optimistic lock/unique invariant.
3. Xác nhận decimal/money không mất precision, không dùng floating-point khi tính giá.
4. JWT/session user có quyền khác nhau không vô tình xem data tenant khác.
5. Một retry sau network timeout không tạo **hai invoices**.
6. Isolation READ COMMITTED/REPEATABLE READ khác nhau theo engine có làm anomaly?
7. Index planner có dùng đúng index trên query có filter/sort tiếng Việt?
8. UPDATE với điều kiện JSON hoặc timestamp vẫn xử lý đúng dữ liệu biên.
9. Connection pool không giữ stale connections sau failover/restart.
10. Schema migration mở rộng/thu hẹp tương thích app version cũ mới trong giai đoạn canary.

### 19.3. Backward-compatible schema migration

Nếu deploy app mới trước DB engine upgrade, dùng **expand–migrate–contract**:

- **Expand:** thêm cột/table mới tương thích cả app cũ và mới.
- **Migrate:** backfill có kiểm soát, tránh lock lớn, giữ dual-read khi cần.
- **Switch:** app sử dụng schema mới sau khi data validation PASS.
- **Contract:** xóa cột/constraint cũ chỉ sau khi **rollback window** đóng.

Không chạy migration phá hủy bảng cũ ngay khi DB target lên phiên bản mới; nó có thể làm app rollback không được dù engine chạy tốt.

## 20. Benchmark hiệu năng và phát hiện query plan regression

### 20.1. Chọn mẫu truy vấn đại diện

- Top SQL theo tổng **latency**, QPS và thời gian CPU.
- Top SQL theo **rows examined / rows returned** lớn.
- Transaction write-heavy, locking và deadlock-sensitive.
- Batch reports, GROUP BY/JOIN phức tạp, sort/collation.
- Long-running transactions, bulk insert/upsert, range scans.
- Queries theo user locale/tenant và dữ liệu lệch phân bố.

**Đừng chỉ so SELECT 1 hoặc TPS benchmark tổng hợp.** Optimizer mới có thể xử lý một query tốt hơn và một query khác tệ hơn nhiều.

### 20.2. Đo trước/sau

| Metric | Baseline | Target | Gate gợi ý |
|---|---|---|---|
| p50/p95/p99 API latency | Ghi giá trị thực | Ghi từ replay | Không vượt SLO đã duyệt |
| DB CPU/Memory | CloudMonitor/DAS | Cùng load level | Không saturate |
| QPS/TPS | Theo giờ tải | So tương đương | Đủ throughput |
| Slow SQL count | Theo cùng threshold | Target | Không có regression nghiêm trọng |
| Lock wait/deadlocks | Baseline | Target | Không tăng bất thường |
| IOPS/latency EBS | Theo disk tier | Target | Không vượt quota/disk cap |
| Connection count | Pool stats + RDS | Target | Không quá max_connections |
| Replica/DTS lag | Khi chạy | Trong migration | Về gần zero trước cutover |
| Error rate | API + DB codes | Post-upgrade | Dưới error budget |
| RPO/RTO | Rehearsal | Production plan | Đủ giới hạn nghiệp vụ |

### 20.3. Giải thích EXPLAIN

~~~sql
-- Chỉ ví dụ MySQL, SELECT/EXPLAIN trên bảng test đã cho phép.
EXPLAIN SELECT id, status
FROM orders
WHERE customer_id = 101
ORDER BY created_at DESC
LIMIT 20;
~~~

~~~sql
-- PostgreSQL: EXPLAIN không ANALYZE, không thực thi truy vấn bên dưới.
EXPLAIN
SELECT id, status
FROM orders
WHERE customer_id = 101
ORDER BY created_at DESC
LIMIT 20;
~~~

Không mặc định `EXPLAIN ANALYZE` là read-only: nó **thực thi query**, có thể tốn I/O lớn và với DML có thể **thực sự ghi dữ liệu**. Với database production, chỉ dùng EXPLAIN thường hoặc **replay trên clone** có change approval.

### 20.4. Optimizer và statistics

Sau nâng engine, query plans thay đổi vì optimizer và statistics; có thể phải cập nhật index, SQL hints hoặc parameter. **Không chạy ANALYZE/OPTIMIZE/REINDEX trên production theo phản xạ**: các tác vụ thay statistics/disk/index và có thể gây load/lock. Trước hết phân tích slow SQL, query plans trên clone, rồi xin kế hoạch thay đổi riêng.

## 21. Quan sát và cảnh báo trước–trong–sau nâng cấp

### 21.1. Một dashboard chung

~~~mermaid
flowchart LR
  APP["Spring Boot: requests/errors/p95"] --> OBS["Dashboards / SLO alerts"]
  DB["RDS/PolarDB: QPS/TPS/CPU/IOPS"] --> OBS
  DTS["DTS: latency/task status/checkpoints"] --> OBS
  LOG["DAS slow SQL / CloudMonitor / SLS"] --> OBS
  OBS --> GATE["Go/No-Go decision + incident ticket"]
~~~

Trong 24–72 giờ đầu sau cutover (hoặc khoảng quan sát được business phê duyệt), đánh giá:

- **Application 5xx**, connection reset, SQLState, JWT/auth failures và circuit breakers.
- **DB connections**, active sessions, lock waits, deadlocks, CPU/memory, storage IO và free space.
- **Read-only replicas**, replication delay, primary/secondary state và endpoint health.
- **Slow SQL fingerprint**, query plan regression, DB proxy/parameter changes.
- **Data integrity:** order total, invoice count, pending transaction invariants.
- **Backup & log backups:** đã chạy lại sau nâng và tiếp tục đáp ứng restore policy.
- **Costs:** RDS new instance, DTS, backup, SLS và overlap resources.

### 21.2. Các nguồn dữ liệu Alibaba Cloud

| Nguồn | Phù hợp để giám sát |
|---|---|
| **RDS Console** | Instance status, version, tasks, backup, failover |
| **CloudMonitor** | CPU, connections, disk/IOPS, alerts và notification |
| **Database Autonomy Service (DAS)** | Slow query, SQL diagnosis và performance analysis |
| **DTS Console** | Full/incremental task state, data verification, migration delay |
| **ActionTrail** | Thao tác quản trị RDS/DTS được hỗ trợ và actor |
| **SLS** | Application logs, query/metrics logs theo cấu hình |
| **ARMS** | Java app traces, p95 endpoint và dependency errors nếu triển khai |

**Không coi Console status = Running là kết quả cuối.** Một database Running vẫn có thể trả kết quả sai vì collation hoặc JDBC pool timeout.

### 21.3. Lập alerts và exit gates

| Severity | Điều kiện mẫu | Hành động |
|---|---|---|
| **P0** | Số orders ghi nhận sai, mất dữ liệu, unauthorized access | Freeze writes, incident commander, đánh giá recovery |
| **P1** | HTTP 5xx tăng mạnh, deadlocks/connection failures lan rộng | Dừng traffic/canary, so options roll-forward/rollback |
| **P2** | p95 tăng, slow SQL mới nhưng chưa vượt error budget | Triage plan/parameter/index, giữ quan sát |
| **P3** | Backup trễ hoặc cost overlap cao hơn dự tính | Remediation plan và chủ sở hữu |
| **Info** | Upgrade task completed, version changed | Chạy post-check và lưu bằng chứng |

Ngưỡng thực cần lấy từ **SLO/error budget** và baseline theo traffic thực; không sử dụng một ngưỡng CPU chung để quyết định đã an toàn.

## 22. Bảo mật và quyền khi nâng engine

### 22.1. RAM, DB user và network là ba lớp khác nhau

- **RAM** quyết định ai được gọi Alibaba Cloud API để tạo/nâng RDS, tạo DTS task, restore backup hoặc đổi instance.
- **Database accounts/grants** quyết định ứng dụng được SELECT/INSERT/UPDATE trên schema nào.
- **VPC, vSwitch, RDS whitelist, security group, TLS và KMS** quyết định đường kết nối và mã hóa.

Một operator có quyền `rds:ModifyDBInstanceSpec` hoặc nâng engine không tự có quyền đọc bảng khách hàng trong database. Ngược lại, app DB user có quyền DELETE orders không có quyền thay phiên bản engine.

### 22.2. Data masking và secrets trong rehearsal

- Tách **test account**, VPC và tài khoản DB dùng cho staging khỏi production.
- Mask PII, token hóa số tài khoản/định danh, kiểm tra phạm vi export.
- Không ghi connection string kèm password vào CloudMonitor/SLS/ticket.
- Dùng Secrets Manager/KMS, RAM role STS và secret rotation khi cần.
- Chỉ cấp DTS migration role những quyền cần thiết và thu hồi sau migration.
- Kiểm tra **TDE/KMS keys** có thể giải mã target clone/backup nếu storage encryption có mặt.
- Gắn audit trail cho **CreateUpgradeCheck, UpgradeDBInstance, CreateMigrationTask, Cutover** tùy API events được ActionTrail hỗ trợ.

### 22.3. Không kết thúc bằng việc hủy nguồn ngay

Khi dùng new target migration, bản source cũ nên được **giữ read-only** trong rollback window với TTL/owner/chi phí đã được phê duyệt. Sau khi hết cửa sổ và có data verification, backup target/restore test, mới lập phiếu release source. **Release RDS có thể làm mất dữ liệu không thể phục hồi tùy backup policy**.

## 23. Chi phí của nâng cấp engine và giai đoạn song song

### 23.1. TCO thay đổi trong migration

| Hạng mục | Khi phát sinh | Cần kiểm soát |
|---|---|---|
| **RDS source** | Vẫn chạy để phục vụ traffic và rollback window | Retention, backup, target release date |
| **RDS target** | New instance tạo trước cutover | Compute + storage + backup, edition/region |
| **DTS migration/sync** | Full/incremental migration và verification theo SKU | Task duration, băng thông, capacity, billing |
| **EBS/ESSD & backup** | Data/log storage, PITR/backup retention | Headroom, phí GB-month, restore testing |
| **Network** | Cross-region/VPC migration, NAT/CEN nếu có | Route/egress/latency/cost |
| **DAS/SLS/ARMS** | Logging, profiling, APM và test metrics | Log volume, retention, indexes |
| **Application test environment** | ECS/SAE/ACK clones, test users | Time-to-live và cleanup owner |
| **Staff time** | DBA/SRE/app engineers, security/QA | Change/rehearsal/incident review |
| **Business risk** | Downtime hoặc sai dữ liệu | RTO/RPO, freeze writes, fallback |

### 23.2. Công thức ước lượng

\[
C_{\mathrm{migration}}=
C_{\mathrm{source\ overlap}}
+C_{\mathrm{target\ overlap}}
+C_{\mathrm{DTS}}
+C_{\mathrm{backup\ and\ storage}}
+C_{\mathrm{network}}
+C_{\mathrm{observability}}
+C_{\mathrm{testing}}
\]

Trong đó source/target overlap thường quan trọng nhất khi migration kéo dài nhiều ngày. Giá DTS theo task/synchronization model, bản full/incremental và region; **không gán một giá USD/h chung cho tất cả DTS**. Một số upgrade mode PostgreSQL ghi **thao tác nâng miễn phí**, nhưng **new instance hoặc storage dùng trong quá trình vẫn có thể được tính phí** theo sản phẩm.

### 23.3. Ví dụ budget theo ngày, không giả đơn giá

Giả sử:

- Source RDS MySQL 5.7 tồn tại 14 ngày trong giai đoạn thử.
- Target RDS 8.0 được tạo ngày 1, giữ ít nhất đến ngày 21 để theo dõi.
- DTS full + incremental chạy 7 ngày.
- SLS/ARMS bật thêm một bộ dashboard trong 21 ngày.

Dự toán **RDS target: 21 ngày**, **RDS source: ít nhất 14 ngày**, **DTS: 7 ngày** cộng các phí cố định. Nếu cutover lùi 7 ngày, **target + DTS + source overlap** có thể tăng. Đặt alert/tag để không quên target hoặc task test đang chạy.

## 24. Lab 1 — Kiểm toán tương thích không thay dữ liệu

**Bối cảnh giả định:** orders API Spring Boot 3.x kết nối **RDS MySQL 5.7 HA Edition**, dùng InnoDB, 400 GiB dữ liệu, 120 bảng, 2 read replicas, database proxy. Đội muốn nâng **MySQL 8.0**.

**Mục tiêu:** tạo báo cáo pre-upgrade mà không gọi API nâng engine.

### 24.1. Dữ liệu đầu vào

| Trường | Giá trị giả định |
|---|---|
| Region | China (Hong Kong) hoặc Singapore tùy bài lab; **chọn một và giữ nhất quán** |
| Engine | RDS MySQL 5.7 → 8.0 |
| Edition | High-availability, ESSD |
| Data | 400 GiB, 120 tables, 2 read replicas |
| JDBC | Connector/J 5.x (cần kiểm tra/upgrade) |
| ORM | Hibernate (pin version theo Spring Boot) |
| SQL mode | Có strict/sql_mode custom |
| Collation | Một số bảng `utf8mb4_general_ci` |
| Proxy | Cần kiểm tra đáp ứng minimum minor 1.13.41 |
| RPO | ≤60 giây (giả định) |
| RTO | ≤15 phút (giả định) |
| Maintenance | Có 30 phút được phê duyệt |
| Testing | Có thể tạo clone staging từ backup |

Không tự tuyên bố **JDBC 5.x luôn thất bại**: hãy xác định bản build, TLS/auth và support matrix của target thực.

### 24.2. Chạy read-only inventory

Sử dụng những câu SELECT/SHOW ở mục 8 và phiên bản Console được cấp phép. Không chạy DDL/DML trên production, không export dữ liệu nhạy cảm vào file học tập. Ghi:

~~~text
InstanceId / Region / Edition / Disk / DB Proxy:
Source version & minor build:
Target version:
RDS MySQL Major Version Upgrade Check Report:
Table engines:
Character sets / collations:
SQL modes:
Read-only replicas & replication lag:
JDBC/Hibernate/Spring Boot versions:
Backup set ID & PITR retention:
Latest successful restore drill:
Security/TDE/KMS status:
Proposed upgrade path: Direct or DTS
Test owner / Cutover owner:
Blocking errors:
Go/No-Go:
~~~

### 24.3. Đánh giá kết quả giả lập

~~~text
Precheck: 3 PASS, 2 WARN, 1 BLOCKER

PASS: Table engines all InnoDB
PASS: Instance Running; replicas healthy
PASS: Disk family supports selected path
WARN: Driver Connector/J older than target support matrix
WARN: utf8mb4_general_ci in selected tables
BLOCKER: DB proxy minor version lower than required threshold

Decision: NO-GO
Actions: upgrade/test proxy first; update driver; test collation;
         run full integration suite on RDS 8.0 clone; rerun precheck.
~~~

Các trạng thái này **là ví dụ giáo dục**, không phải output thật từ Console. Không giải quyết blocker bằng cách tắt proxy trên production thiếu kế hoạch; cần làm theo quy trình được sản phẩm hỗ trợ.

### 24.4. Chứng cứ hoàn thành

1. Inventory 10+ cấu phần hệ thống.
2. Matrix version của engine/proxy/JDBC/ORM.
3. Backup và restore evidence.
4. Danh sách SQL/connection risks và test cases.
5. Kịch bản direct vs DTS được lựa chọn có lý do.
6. Go/No-Go rõ ràng với owner, không phải một câu “nên nâng”.

## 25. Lab 2 — Tabletop blue-green, DTS và rollback

**Bối cảnh:** RDS MySQL source hoạt động bình thường; target 8.0 đã được cấp phép; DTS full migration xong và incremental lag khoảng **6 giây**, chưa có ứng dụng nào ghi vào target.

### 25.1. Lập kế hoạch bước cuối

Chọn **tối đa 15 phút** cho downtime theo giả định. Hãy điền:

| Mốc | Action | Health gate | Owner |
|---|---|---|---|
| Trước T0 | Pause cron/queue/source writers | No new transactions | App team |
| T0 | Read-only/write fence source | Source write QPS ~0 | DBA |
| T+ | DTS catch-up | Lag về zero | DBA |
| T+ | Data verification + business totals | Consistent | QA/DBA |
| T+ | Switch connection routing/secret | New endpoint + TLS passes | SRE |
| T+ | Smoke GET/POST/transaction | No duplicate charges | App team |
| T+ | Monitor errors, p95, slow SQL | Within baseline | SRE |
| Quan sát | Source read-only/backup kept | Rollback policy valid | DBA |

### 25.2. Ba tình huống giả định

**Tình huống 1: target driver lỗi trước write cutover.** Có thể tiếp tục dùng source, dừng thay đổi, sửa driver và rerun rehearsal. Không cần tạo hai writers.

**Tình huống 2: sau cutover target nhận 300 đơn mới, app gặp lỗi collation.** Không được lập tức đổi URL về source; cần xác định **300 đơn đã được ghi ở đâu**, cách reconcile và phê duyệt RPO. Ưu tiên fix app/query forward nếu có thể.

**Tình huống 3: DTS báo data verification PASS nhưng bảng audit_logs 200.000 rows không có PK/unique index.** Verification có thể đã **không bao gồm bảng đó**. Cần đọc task report, bổ sung reconciliation độc lập bằng dữ liệu/manifest hợp lệ. Không gọi “100% dữ liệu đúng” nếu task không verify được.

### 25.3. Report mẫu

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Lesson: Nâng cấp engine và kiểm thử tính tương thích ứng dụng
Source RDS InstanceId / engine version:
Target RDS InstanceId / engine version:
Region / VPC / Edition / Disk / Proxy:
Upgrade mode: Direct / Blue-green / Zero-downtime / DTS
Prerequisites and upgrade check report:
JDBC/ORM/SQL compatibility test suite:
Extension/collation/sql_mode inventory:
Data volume / key tables / validation coverage:
DTS full and incremental status / lag:
Backup/PITR retention and restore drill:
RPO / RTO / maintenance window:
Write fence method and single-writer owner:
Connection routing/TTL/pool restart plan:
Post-cutover p95/error QPS/slow query:
Rollback decision point and data reconciliation:
Costs: Source + target overlap, DTS, backup, monitoring:
Security/RAM/DB grants/TLS audit:
Change ticket, reviewers and Go/No-Go:
~~~

**Tiêu chí đạt:** chọn đúng upgrade mode, có bằng chứng kiểm thử application/database, tính được các ảnh hưởng downtime, biết **không downgrade in-place**, có cách xử lý writes sau cutover, không phát sinh thay đổi production.

## 26. Troubleshooting: lỗi thường gặp và cách cô lập

| Triệu chứng | Nhóm nguyên nhân | Kiểm tra |
|---|---|---|
| Direct upgrade option không hiện | Edition/disk/serverless/path không hỗ trợ | RDS upgrade matrix, instance status |
| Precheck bị chặn | Proxy version, TDE, non-InnoDB, replica lag, unsupported instance | Check report chi tiết |
| JDBC authentication fail | Driver quá cũ, auth plugin, SSL/TLS, credential | Target driver support matrix và CA |
| `CommunicationsException` ngay sau failover | Pool giữ stale connections, DNS/proxy caching | Recycle pool, connect/retry config |
| SQL syntax lỗi sau major | Reserved word hoặc removed function | Scan SQL/ORM, run integration suite |
| `Illegal mix of collations` | Collation server/table/connection khác | Information_schema + collation vars |
| Timestamp khác | Timezone/JVM session encoding | UTC and session settings |
| Query chậm sau upgrade | Optimizer/statistics/index/parameter | EXPLAIN, DAS, slow SQL |
| RDS Running nhưng API 5xx | App config/driver/RAM/TLS/DB permissions | Request logs, SQLState, RDS metrics |
| DTS incremental lag tăng | Source write rate quá cao, target I/O, network, long transactions | DTS metrics, disk/CPU/slow logs |
| DTS verification bỏ sót bảng | Thiếu primary/unique index hoặc unsupported topology | Task report coverage, independent checks |
| PG zero-downtime precheck fail | `wal_level` sai, extension/DDL/slot/instance constraints | PG check report |
| PG migration cutover lâu | Sequence count, WAL/transactions, replica slots | Source activity, upgrade report |
| Read replica trả dữ liệu cũ | Replica lag, app query routed to replica | Replica metrics, read/write endpoints |
| Target write OK nhưng source rollback thiếu data | Target đã ghi sau cutover, không reverse sync | Incident data reconciliation, RPO |
| Backup restore không chạy | Log backup/retention/KMS permissions | Backup Console + restore rehearsal |
| Bill tăng sau migration | Source+target+new DTS/test resources chạy đồng thời | Billing/FinOps tags và retention |
| RDS version tăng nhưng extension thiếu | Target edition không hỗ trợ, preload requirement | Extension matrix, parameters |
| 403 trên OpenAPI | RAM role thiếu quyền | ActionTrail/API request ID |
| SQL permission denied | DB user/grant thiếu | Grants, DB role, not RAM |

### Chuỗi điều tra nhanh

1. **App có kết nối được endpoint mới không?** DNS/VPC/TLS/driver/auth.
2. **Engine target healthy không?** Instance status, primary, proxy, connection errors.
3. **Có thể đọc/ghi một transaction trong test context không?** Correctness.
4. **Có dữ liệu chưa được đồng bộ không?** Lag, data verification, business totals.
5. **Có query regression không?** Slow SQL, EXPLAIN, CPU/IOPS.
6. **Có failed backup hoặc nguy cơ rollback không?** PITR/restore drill.
7. **Đã vượt quota/cost chưa?** RDS/DTS/monitoring resource usage.

Không sử dụng “restart database cho nhanh” như bước mặc định; restart trong lúc cutover/repl lag có thể khiến sự cố nặng hơn.

## 27. Những ngộ nhận phải loại bỏ

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Console báo Upgrade completed nghĩa app chắc chắn tương thích.” | Cần kiểm tra driver, SQL, ORM, data và business SLO. |
| “Minor version không ảnh hưởng connection.” | Có thể switchover, ngắt kết nối và thay query optimizer. |
| “MySQL từ 5.6 có thể nâng trực tiếp lên 8.0.” | Direct major cần đi từng đường hỗ trợ; không nhảy phiên bản. |
| “RDS MySQL serverless cũng có direct major upgrade.” | Tài liệu 11/2026 yêu cầu DTS migration. |
| “MySQL 8.0 chuyển 8.4 chỉ là patch update.” | Là major path, vẫn cần compatibility suite. |
| “Một nút downgrade đảo ngược direct upgrade.” | RDS không hỗ trợ trực tiếp downgrade major/minor. |
| “Blue-green cho phép chuyển source về bất kỳ lúc nào.” | Sau target writes phải reconcile dữ liệu mới, không dual write. |
| “PostgreSQL zero-downtime không gián đoạn một giây nào.” | Final switchover có giai đoạn read-only ngắn, DDL bị hạn chế. |
| “PG extension nào self-managed cũng có trên RDS.” | Kiểm tra edition, version và quyền của managed service. |
| “DTS verification success là chắc chắn mọi bảng 100% khớp.” | Có giới hạn coverage, đặc biệt bảng thiếu PK/unique index. |
| “Backup job success bảo đảm restore được.” | Cần kiểm chứng restore và dữ liệu/grants/keys thực. |
| “Một JDBC SELECT 1 pass là đủ.” | Cần transaction, Unicode, SQL semantics và performance. |
| “Đổi endpoint TTL thấp là mọi JDBC client chuyển ngay.” | Connection pool/DNS/proxy caching và service discovery ảnh hưởng. |
| “Có RDS HA là khỏi chuẩn bị downtime.” | Failover/upgrade có thể ngắt kết nối; app phải retry. |
| “Nâng xong có thể xóa source để tiết kiệm ngay.” | Cần rollback window, data verification, backup và phê duyệt. |
| “TDE encryption là vấn đề chỉ của DBA.” | Key/role/backup restore ảnh hưởng RPO/RTO và upgrade path. |
| “Nâng engine cũng tự sửa schema và app SQL.” | Schema/code compatibility thuộc trách nhiệm team. |
| “Rollback ứng dụng cũng rollback thay đổi dữ liệu.” | App rollback không đảo ngược writes/DDL. |

## 28. Câu hỏi tự đánh giá

1. Major, minor và revision engine upgrade khác nhau thế nào?
2. Vì sao upgrade 5.7→8.0 phải kiểm thử JDBC driver và collation?
3. Khi nào chọn RDS MySQL direct và khi nào dùng target mới + DTS?
4. Vì sao không thể direct upgrade MySQL 5.6→8.0?
5. MySQL serverless instance có được direct major trong Console theo tài liệu 11/2026 không?
6. Trong RDS MySQL HA local disk, TDE ảnh hưởng lựa chọn đường nâng thế nào?
7. Hai minimum database proxy versions cho 5.7→8.0 và 8.0→8.4 là gì theo tài liệu?
8. Vì sao precheck PASS không chứng minh API checkout transaction đã đúng?
9. Tại sao một index query chạy nhanh trên 5.7 có thể chậm sau 8.0?
10. SQL query nào đọc version, collation và table engines mà không ghi dữ liệu?
11. Với PostgreSQL, khi nào chọn in-place, blue-green, zero-downtime và DTS?
12. Vì sao PostgreSQL zero-downtime cần `wal_level=logical` và freeze DDL?
13. Vì sao PG sequences và replication slots cần kiểm kê trước cutover?
14. Tại sao extensions PostgreSQL phải đối chiếu supported list theo major/minor/edition?
15. Một backup thành công nhưng restore fail do KMS, có đáp ứng RTO không?
16. Vì sao migration blue-green phải có **single writer**?
17. Target đã nhận 500 đơn mới. Có thể trả traffic ngay về source cũ không?
18. DTS full data migration xong nhưng incremental lag 20 phút. Có nên cutover không?
19. Một bảng lớn không có PK bị DTS bỏ qua trong verification; báo cáo có ý nghĩa gì?
20. Mục đích của JDBC pool reconnect sau primary/secondary switchover?
21. Vì sao phải đo p95 API và slow SQL thay vì chỉ xem DB Running?
22. Liệt kê 5 phí có thể tăng trong thời gian source+target cùng tồn tại.
23. App rollback version cũ có an toàn sau schema migration phá hủy không?
24. Với data residency/RAM least privilege, staging clone cần những kiểm soát gì?
25. Nêu điều kiện Go/No-Go để thay đổi production được phê duyệt.

## 29. Tài liệu chính thức Alibaba Cloud và phương pháp kiểm chứng

Các nguồn dưới đây được đối chiếu trong năm **2026**. Nội dung sản phẩm có thể thay đổi; trước khi nâng thật phải chọn đúng **engine, major/minor, edition, storage type, region** và dùng **upgrade check của chính instance**. Các link sau là tài liệu tham khảo, **không phải lời phê duyệt chạy thay đổi**.

1. [RDS MySQL — Major version upgrade](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/upgrade-the-major-engine-version-of-an-apsaradb-rds-for-mysql-instance): direct/DTS, path 5.7→8.0→8.4, TDE/edition/proxy và downtime; cập nhật 02/11/2026.
2. [RDS MySQL — Major upgrade check report](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/interpretation-of-rds-mysql-major-version-upgrade-check-report): lỗi tiền kiểm và điều kiện sửa; 07/2026.
3. [RDS MySQL — Minor engine version upgrade](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/update-the-minor-engine-version-of-an-apsaradb-rds-for-mysql-instance): tự động/thủ công, maintenance, không downgrade minor; 08/2026.
4. [RDS MySQL — Major version lifecycle](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/major-version-lifecycle-description): community EOL và RDS extended support; 10/2026.
5. [RDS MySQL — Character sets and collations](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/description-of-rds-mysql-character-set): charset/collation behavior.
6. [RDS MySQL — Modify character set and collation parameters](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/modify-the-character-set-server-and-collation-server-parameters): versions, server settings và collation constraints.
7. [RDS MySQL — RDS-specific reserved words](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/reserved-keywords-of-an-apsaradb-rds-for-mysql-instance): identifiers/SQL compatibility.
8. [RDS PostgreSQL — Major version upgrade options](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/upgrade-the-major-engine-version-of-an-apsaradb-rds-for-postgresql-instance): in-place, blue-green, zero-downtime, DTS.
9. [RDS PostgreSQL — In-place upgrade](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/upgrade-major-engine-version-in-local-upgrade-mode): pg_upgrade prerequisites.
10. [RDS PostgreSQL — Blue-green deployment](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/upgrade-major-engine-version-in-blue-green-deployment-mode): source/target, switchover, billing.
11. [RDS PostgreSQL — Zero-downtime mode](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/upgrade-major-engine-version-in-zero-downtime-mode): logical replication, WAL, DDL freeze, short cutover.
12. [RDS PostgreSQL — Major upgrade precheck report](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/introduction-to-the-check-report-of-a-major-engine-version-upgrade-for-an-apsaradb-rds-for-postgresql-instance): warnings/errors và blocking issues.
13. [RDS PostgreSQL — Supported extensions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/extensions-supported-by-apsaradb-rds-for-postgresql): plugin matrix theo major/minor/edition, 09/2026.
14. [RDS PostgreSQL — Extension management](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/manage-plug-ins): preloading, console extensions, restart risk.
15. [PolarDB for MySQL — Engine versions](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/engine-versions): version/kernels, compatibility và release notes.
16. [PolarDB for MySQL — Cross-cluster version upgrade](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/procedure): migration/new target cluster.
17. [PolarDB — Compatibility MySQL 5.7 to PolarDB 8.0](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/considerations-for-data-migration-from-mysql-5-7-databases-to-polardb-for-mysql-8-0-clusters): driver minimums và behavior.
18. [DTS — Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification): full/incremental verification và giới hạn PK/unique, 10/2026.
19. [RDS — Backup and restoration](https://www.alibabacloud.com/help/en/rds/support/backup-and-restoration-4): full backup, log backup, PITR và restore clone.
20. [RDS MySQL — Backup and restore how-to](https://www.alibabacloud.com/help/en/rds/support/how-to-back-up-and-restore-the-database-of-an): restore target rồi kiểm chứng dữ liệu.
21. [RDS MySQL — Software upgrade and maintenance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/software-upgrade): soft restart/maintenance và connection interruptions.
22. [RDS PostgreSQL — Terraform major upgrade](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/upgrade-the-database-version-of-an-apsaradb-rds-for-postgresql-instance): dùng IaC đúng resource, tránh drift.

**Kết luận:** nâng engine database không thành công chỉ vì phiên bản trong Console tăng. Một kế hoạch đáng tin cậy đòi hỏi **inventory engine và clients**, **đường nâng được hỗ trợ**, **precheck**, **backup và thử restore**, **application/SQL/ORM compatibility tests**, **data verification**, **single-writer cutover**, **SLO metrics**, **RPO/RTO và rollback strategy** rõ ràng. Với FC/SAE/ECS/ACK kết nối RDS hoặc PolarDB, người học phải đánh giá **toàn bộ hành trình một transaction** trước khi cho traffic production đi qua database version mới.
