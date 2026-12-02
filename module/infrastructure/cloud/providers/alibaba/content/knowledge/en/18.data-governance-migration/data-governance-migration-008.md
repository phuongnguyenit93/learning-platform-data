# Duyệt thay đổi SQL và thực thi schema migration có kiểm soát trên Alibaba Cloud

> **Chương:** Quản trị và di chuyển dữ liệu  
> **Mô-đun:** `CLOUD_PROVIDERS_ALIBABA`  
> **Phạm vi:** Quản trị việc thay đổi cấu trúc cơ sở dữ liệu quan hệ phục vụ các ứng dụng Java/Spring Boot chạy trên Alibaba Cloud. Bài sử dụng **Alibaba Cloud Data Management (DMS)**, **ApsaraDB RDS for MySQL/PostgreSQL**, quy trình Git/CI/CD, **Flyway/Liquibase** và các phương pháp migration giảm rủi ro. Các nguồn RDS, OSS, ECS/ACK/SAE và hệ thống quan sát được đặt trong bối cảnh vận hành ứng dụng an toàn, mở rộng được và có chi phí kiểm soát.

## 1. Bài toán: một câu SQL có thể ảnh hưởng cả hệ thống

Nhóm phát triển cần đổi tên cột `customer_name` thành `buyer_name` trong bảng đơn hàng. Một developer chạy:

```sql
-- MINH HỌA RỦI RO; KHÔNG CHẠY TRÊN PRODUCTION.
ALTER TABLE orders
  CHANGE COLUMN customer_name buyer_name VARCHAR(200) NOT NULL;
```

Môi trường dev chỉ có vài trăm dòng nên câu lệnh hoàn thành nhanh. Nhưng production có hàng chục triệu đơn hàng, các phiên bản Spring Boot cũ vẫn sử dụng `customer_name`, các báo cáo chạy truy vấn trực tiếp và ứng dụng có traffic 24/7. Hậu quả có thể là:

- API của phiên bản cũ báo lỗi vì column không tồn tại.
- Một DDL đợi **metadata lock** khiến ghi/đọc xếp hàng.
- Rebuild table/index làm tăng CPU, I/O, dung lượng tạm và replication lag.
- Đang rollback app nhưng schema đã thay đổi và không thể “quay lại” tự động.
- Các job DataWorks/BI hoặc CDC/Data Transmission Service (DTS) phụ thuộc schema cũ bị lỗi.
- Người thực hiện không có change ticket, backup/restore plan hoặc bản ghi phê duyệt.

Một câu SQL hợp lệ về cú pháp **không đồng nghĩa** một thay đổi có thể thực thi an toàn trong sản xuất.

**Mục tiêu học tập:**

1. Phân biệt SQL review, change approval, SQL execution, migration versioning và recovery.
2. Hiểu vai trò của **Alibaba Cloud DMS** và những phần vẫn do RDS, CI/CD, Flyway/Liquibase và ứng dụng đảm nhiệm.
3. Thiết kế quy trình đề nghị → review → kiểm thử → phê duyệt → thực thi → kiểm chứng → audit.
4. Đọc rủi ro của DDL trên MySQL/PostgreSQL: locks, implicit commit, online DDL, table rewrite, indexes và replication.
5. Áp dụng **expand–backfill–contract** để thay schema không cắt đứt các phiên bản ứng dụng đang chạy.
6. Viết migration có thứ tự, tái lập được, không chứa secrets và không phụ thuộc thao tác SQL thủ công không ghi lịch sử.
7. Thiết kế preflight, backup/PITR, rollback, kill-switch về mặt vận hành và runbook cho sự cố.
8. Theo dõi SLO, performance, backup, bảo mật, quyền hạn và chi phí trong giai đoạn thay đổi.
9. Thực hành với dữ liệu giả lập trước khi dùng quy trình phù hợp lên môi trường thật.

**Giới hạn phiên bản:** DMS có những tính năng như quản lý instance/cơ sở dữ liệu, kiểm tra SQL, workflow thay đổi và audit tùy **edition, Region, engine, phiên bản dịch vụ, quyền và cấu hình tổ chức**. Tên menu, cấp kiểm soát SQL và hành vi DDL chính xác có thể thay đổi. Ví dụ trong bài là **quy trình kỹ thuật tham chiếu**, không khẳng định một nút Console hay OpenAPI có mặt ở mọi DMS account.

## 2. Bốn khái niệm phải phân biệt

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **SQL review** | Câu lệnh có hợp lệ, an toàn và đúng quy tắc không? | Phát hiện `DROP TABLE`, `UPDATE` thiếu `WHERE` |
| **Change approval** | Ai cho phép thay đổi, lúc nào và trên môi trường nào? | DBA, chủ sở hữu dữ liệu, SRE phê duyệt ticket |
| **Schema migration** | Làm thế nào đưa schema từ version cũ sang version mới có kiểm soát? | `V3__add_buyer_name.sql` |
| **Execution and verification** | Câu lệnh có thực thi thành công, dữ liệu và ứng dụng còn đúng không? | DDL status, locks, API 5xx, kiểm tra schema |

**SQL review** không thay thế **approval**, approval không bảo đảm DDL an toàn, và Flyway ghi migration thành công không chứng minh request nghiệp vụ hoạt động đúng.

### 2.1. SQL thuộc loại nào?

- **DDL:** `CREATE`, `ALTER`, `DROP`, `TRUNCATE`; thay cấu trúc, có thể lock/rewrite.
- **DML:** `INSERT`, `UPDATE`, `DELETE`; thay bản ghi, có thể phát sinh transaction/replication load.
- **DCL:** `GRANT`, `REVOKE`; thay quyền.
- **TCL:** `COMMIT`, `ROLLBACK`, `SAVEPOINT`; quản lý transaction theo engine.
- **Session/parameter:** `SET`, thay timeout/timezone/sql mode; có thể ảnh hưởng runtime và consistency.

Bài tập trung **DDL/schema migration**, nhưng quy trình duyệt phải nhận diện SQL dữ liệu và quyền vì một migration có thể chứa backfill DML hoặc tác động đến user/schema permissions.

### 2.2. Database schema khác application binary

Phiên bản Spring Boot được triển khai trên SAE/ACK/ECS có thể có nhiều replicas và đang rollout đồng thời. Schema RDS là tài nguyên chia sẻ. Nếu chỉ thay binary rồi thay schema theo kiểu “ngắt tất cả, đổi một lần” có thể không đáp ứng SLO. Cần thiết kế **compatibility window** giữa phiên bản code cũ/mới và schema trong vài đợt release.

## 3. Vị trí của DMS trong hệ sinh thái Alibaba Cloud

```mermaid
flowchart TD
    Dev["Developer / Git PR"] --> CI["CI validation\nSQL lint/tests"]
    CI --> Ticket["Change request / DMS workflow\nwhere supported"]
    Owner["Data owner / DBA / Security"] --> Ticket
    Ticket --> Gate{"Reviewed + approved?"}
    Gate -->|Không| Revise["Reject / revise"]
    Gate -->|Có| Exec["Controlled execution\nDMS or approved deploy path"]
    Exec --> RDS[("Alibaba Cloud RDS\nMySQL / PostgreSQL")]
    RDS --> App["Spring Boot apps\nECS / SAE / ACK"]
    RDS --> CDC["DTS / ETL / BI consumers"]
    Exec -. "Audit / run IDs" .-> Logs["Audit / monitoring\nDMS / SLS / CloudMonitor"]
    RDS -. "Backups / restore" .-> Recovery["RDS backups / PITR\nif configured"]
```

**DMS** là lớp quản lý và hỗ trợ điều phối kiểm soát thay đổi dữ liệu/SQL được sản phẩm cung cấp. **RDS** là nơi SQL thực sự tác động đến engine; **Flyway/Liquibase** là công cụ version hóa/thực thi migration trong quá trình phát hành; **DTS** phục vụ truyền/đồng bộ dữ liệu, không đồng nghĩa DMS và cũng không thay SQL review.

### 3.1. DMS không là “một bộ phận chịu mọi rủi ro”

Một thay đổi có thể được DMS xem là hợp lệ nhưng vẫn làm ứng dụng cũ hỏng vì code chưa tương thích. Review tĩnh không thể dự đoán hoàn toàn:

- Tải thực và phân bố dữ liệu.
- Metadata locks do transaction dài.
- Số lượng index và ảnh hưởng DDL tới replica.
- Schema dependencies ở application hoặc BI.
- Độ trễ CDC và RDS HA/failover.
- Việc rollback app tương tác với schema mới.

Vì vậy cần kết hợp rule-based review, test bằng dữ liệu đủ gần production, vận hành có giám sát và người phê duyệt hiểu nghiệp vụ.

### 3.2. Đừng giả định tự động hóa của DMS giống nhau ở mọi edition

Một số khả năng có thể mang tên SQL Review/SQL Audit, Database DevOps, Data Change, Schema Design hoặc Change Ticket tùy tài liệu sản phẩm hiện hành. Chỉ mô tả chức năng **khi đã xác minh DMS instance/engine đang dùng có hỗ trợ**. Không tự tạo payload OpenAPI từ tên màn hình, không khẳng định DMS tự có canary DDL/rollback DDL tự động.

## 4. Nguyên tắc kiểm soát thay đổi

Một thay đổi production đáng tin cần trả lời:

1. **Why:** lý do nghiệp vụ và kết quả mong muốn?
2. **What:** SQL/schema diff/data backfill nào?
3. **Where:** account, Region, VPC/RDS instance, DB/schema, environment nào?
4. **When:** maintenance/change window, dependencies và giờ cao điểm?
5. **Who:** tác giả, reviewer, approver, executor, on-call, owner?
6. **How:** kế hoạch thực thi, đo lường, stop conditions và rollback?
7. **Evidence:** test, backups, query plans, row estimates và approval?
8. **After:** cách xác minh consistency và thông báo downstream?

Tối thiểu, một change ticket phải truy ra được chính xác **bản SQL đã được duyệt**. Không duyệt một đoạn SQL rồi chạy một file khác chưa được review.

### 4.1. Các nguyên tắc “bất biến”

- **Không đổi trực tiếp production theo trí nhớ:** SQL phải có artifact/checksum và audit.
- **Không tự chạy câu lệnh nguy hiểm qua tài khoản root** nếu có identity hạn chế quyền.
- **Không dùng migration history như công cụ xóa log:** migration đã chạy phải giữ bất biến.
- **Không mở quyền rộng để sửa lỗi pipeline:** dùng least privilege.
- **Không đồng thời thay DB engine version, schema và runtime app nếu có thể tách**.
- **Không hứa rollback của DDL như rollback transaction** nếu engine không hỗ trợ.
- **Không bỏ qua người sử dụng downstream:** DTS, ETL, reporting, search và APIs.
- **Không chỉ kiểm tra lệnh trả success:** phải kiểm tra dữ liệu, SLO và quyền truy cập.

## 5. Thiết kế RACI và separation of duties

| Vai trò | Trách nhiệm | Không nên mặc định có |
| --- | --- | --- |
| Developer | Đề xuất migration, viết tests và schema contract | Quyền DDL production trực tiếp |
| Code reviewer | Review logic/compatibility/migration history | Quyền phê duyệt thay đổi nghiệp vụ một mình |
| DBA/platform DB | Đánh giá lock, index, RDS capacity, backup | Quyền thay đổi quyết định nghiệp vụ |
| Data owner | Xác nhận dữ liệu và rủi ro nghiệp vụ | Quyền tạo superuser |
| SRE/on-call | Chốt change window, guardrail và phục hồi | Quyền tự đổi schema ngoài ticket |
| Security/IAM | Kiểm tra role, audit, PII, policy | Quyền đọc toàn bộ PII |
| CI/CD executor | Chạy artifact approved qua đường được phép | Credential root hoặc DDL rộng toàn account |
| Auditor | Kiểm tra ai làm gì/khi nào | Quyền sửa/xóa audit log |

**Separation of duties:** với thay đổi có rủi ro cao, người viết SQL không nên là người duy nhất phê duyệt và thực thi. DMS workflow hoặc hệ thống phê duyệt của tổ chức phải hỗ trợ mô hình thực tế; nếu edition thiếu một cấp, bổ sung bước xác nhận bên ngoài có audit.

### 5.1. Khẩn cấp không có nghĩa bỏ kiểm soát

Emergency change có thể dùng quy trình nhanh, nhưng vẫn cần:

- Incident ID và người chịu trách nhiệm.
- Bản SQL có checksum.
- Phê duyệt khẩn qua kênh được công nhận.
- Backup/stop plan tương xứng.
- Audit và retrospective review sau incident.

Không trao quyền admin dài hạn cho mọi developer chỉ vì thỉnh thoảng có incident.

## 6. Mẫu change request dùng cho DMS/Git

```yaml
# MẪU NỘI BỘ, KHÔNG PHẢI PAYLOAD API DMS.
change_id: CHG-2026-1129-008
title: "Add nullable buyer_name to commerce.orders"
service: order-service
owner: commerce-platform
environment: production
account: "<approved-account-alias>"
region: "<actual-region>"
database_engine: "RDS MySQL"
instance: "<approved-rds-instance-id>"
database: commerce
artifact:
  git_commit: "<commit-sha>"
  sql_file: "V042__add_buyer_name.sql"
  sha256: "<approved-sql-sha256>"
classification: medium
expected_impact:
  table: orders
  estimated_rows: "<measured>"
  compatibility: expand-only, old app remains valid
  lock_risk: reviewed-for-engine-version
preflight:
  tests: passed-in-staging
  backup: validated
  dependency_inventory: completed
execution:
  window_utc: "<approved-start-and-end>"
  operator: "<service-or-human-identity>"
  timeout: "<approved-bound>"
  rollback_reference: "<runbook-link>"
approval:
  code_review: approved
  data_owner: approved
  dba: approved
  sre: approved
observability:
  api_5xx_threshold: "<agreed>"
  rds_lock_wait_threshold: "<agreed>"
  replication_lag_threshold: "<agreed>"
```

Cần lưu **ID và checksum của SQL thực thi**, không chỉ tên file. Tên migration và version hóa có ích nhưng không tự chứng minh bytes được chạy bằng bytes đã duyệt.

### 6.1. Khi nào phải mở ticket riêng?

Nên phân loại theo **blast radius và bất khả hồi phục**:

- Thêm column nullable, không có default phức tạp trên bảng nhỏ: có thể low/medium nếu đã kiểm chứng engine.
- Tạo index trên bảng lớn: có thể high do locks/IO và ảnh hưởng replica.
- Đổi loại cột, collation hoặc xoá column: high do rewrite/dữ liệu.
- Thay quyền truy cập production: high về security, kể cả SQL nhanh.
- Backfill hàng chục triệu rows: high về tải/consistency.
- Schema migration có liên quan nhiều services: cần coordinated release và change window.

Không phân loại rủi ro chỉ theo số dòng SQL. Một câu `DROP COLUMN` có thể nguy hiểm hơn hàng trăm câu `CREATE TABLE` trên schema test.

## 7. Phân loại SQL và quy tắc review tự động

Một policy kiểm tra SQL có thể dùng các nhóm:

| Nhóm | Ví dụ | Cách kiểm soát |
| --- | --- | --- |
| Destructive DDL | `DROP TABLE`, `TRUNCATE` | Cấm mặc định/approval đặc biệt |
| Destructive DML | `DELETE`, `UPDATE` không `WHERE` | Chặn hoặc yêu cầu giới hạn, review kế hoạch |
| Table rewrite | `ALTER COLUMN`/type/collation | Estimate time/IO/locks/replication |
| Index operations | Tạo/xóa unique/non-unique index | Query plan, duplicates, online capability |
| Privileges | `GRANT`/`REVOKE` | IAM/DB security review |
| Schema compatibility | Rename/drop/type narrowing | Consumer inventory, expand-contract |
| Full scans | DML backfill trên table lớn | Batching, index, throttle |
| Transaction scope | Migration trộn DDL và DML | Engine-specific commit/rollback behavior |
| Nondeterministic data | `NOW()`, timezone, implicit casts | Explicit business semantics |
| Sensitive content | Secret/PII trong SQL/log/comments | Redaction và quản trị secrets |

Đây là **khung rule**; tên rule cụ thể, engine parser, khả năng deny/warn và SQL review tính năng DMS phải đối chiếu với edition thật.

### 7.1. Tĩnh và động

**Static review:** đọc SQL text, cấu trúc DDL, tên schema, allowlist, chính sách đặt tên, thao tác nguy hiểm. Hữu ích nhưng không có dữ liệu runtime.

**Dynamic review/preflight:** kiểm tra database version, `SHOW CREATE TABLE`, statistics, locks, số rows, indexes, query plans, workload, replica và môi trường production hiện tại. Đây mới là nơi đánh giá tác động thực thi.

**Testing:** chạy migration trên staging có kích thước và schema tương tự, sau đó đo duration/locks/latency. Không biến staging test thành guarantee tuyệt đối cho production vì workload và phần cứng khác.

## 8. Checklist review trước khi approve

Một reviewer nên trả lời:

- SQL chạy trên **đúng engine/version** chưa?
- Schema/DB/table có tồn tại? Có bị khác code assumptions không?
- New column nullable hay NOT NULL? Default có làm rewrite không?
- Ràng buộc UNIQUE có duplicate theo collation mục tiêu không?
- Có foreign keys/triggers/views/stored procedures phụ thuộc không?
- Có **long-running transaction/metadata lock** trong giờ chạy?
- DDL có algorithm/lock option nào được engine hỗ trợ không?
- Có cần storage headroom cho table/index rebuild không?
- Read replicas/CDC/binlog/WAL có chịu được không?
- App cũ và app mới có cùng hoạt động với schema này không?
- Rollback có thực sự đảo ngược được và **mất dữ liệu gì**?
- Backup/PITR và restore test có đạt RPO/RTO không?
- Monitoring/abort criteria có người trực chịu trách nhiệm không?
- SQL review output có gắn cùng checksum với deployment artifact không?

### 8.1. Chấp thuận không tương đương “100% không có downtime”

Ngay cả DDL được báo `online` cũng có thể có pha lấy metadata lock hoặc tái xây dựng nội bộ. Nếu engine không hỗ trợ một thao tác online, không nên bỏ `LOCK=NONE` rồi chạy production trong lúc có traffic mà không đánh giá lại.

## 9. Quản lý schema bằng version control

Một dự án Spring Boot có thể lưu migration cùng source:

```text
order-service/
  src/main/java/...
  src/main/resources/
    db/migration/
      V001__create_orders.sql
      V002__add_order_status_index.sql
      V003__add_buyer_name_nullable.sql
      V004__create_buyer_name_index.sql
  docs/
    database-change-plan.md
    schema-contract.md
```

Với Flyway thông thường, tên `V<version>__<description>.sql` có ý nghĩa theo quy tắc công cụ/phiên bản. Với Liquibase, dùng changelog và changeset IDs. **Không sử dụng đồng thời cả hai tool thực thi trên một schema nếu chưa có thiết kế ownership rõ.**

### 9.1. Migration bất biến

Sau khi `V003` đã chạy trên một môi trường, không sửa nội dung file `V003` rồi “hy vọng” checksum tự đổi có lợi. Cần:

1. Tạo migration mới `V005` để điều chỉnh.
2. Giữ lịch sử kiểm chứng được.
3. Có review và CI tests.
4. Nếu buộc xử lý lỗi checksum/history, dùng quy trình maintenance có phê duyệt và hiểu tác động; không dùng repair tự động để che thất bại.

### 9.2. Mỗi migration một ý định rõ

Ví dụ `add_buyer_name_nullable` dễ đánh giá hơn file vừa rename cột, chuyển collation, xóa dữ liệu và thêm 10 indexes. Có thể group các thay đổi cần atomicity khi engine hỗ trợ, nhưng không trộn nhiều risk profiles làm tăng khó rollback.

## 10. Ví dụ Flyway trên Spring Boot

Spring Boot có thể tích hợp Flyway khi dự án thêm dependency và cấu hình phù hợp. Ví dụ property dành cho một ứng dụng **lab/staging**, với MySQL engine tương thích:

```properties
spring.datasource.url=${DB_JDBC_URL}
spring.datasource.username=${DB_USER}
spring.datasource.password=${DB_PASSWORD}

spring.flyway.enabled=true
spring.flyway.locations=classpath:db/migration

# Production phải có owner/chính sách execution duy nhất.
spring.jpa.hibernate.ddl-auto=validate
```

**Quan trọng:**

- Chạy Flyway lúc mỗi application replica khởi động không nhất thiết phù hợp production: có thể xung đột rollout, credentials DDL và thời gian startup. Nên có **migration job/pipeline riêng** khi phù hợp, app runtime chỉ có quyền đọc/ghi cần thiết.
- Flyway có history table và kiểm soát concurrency theo cơ chế của nó, nhưng không vì thế mà bỏ qua control plane review/RDS locks.
- Dialect/version của MySQL, MariaDB, PostgreSQL và dependency Flyway có thể khác; phải pin tool version.
- `ddl-auto=validate` giúp ứng dụng kiểm tra mapping JPA, không thay DDL migration hay xác minh business data.

### 10.1. Migration ví dụ thêm cột nullable

File `V003__add_buyer_name_nullable.sql`:

```sql
-- MySQL lab: cú pháp tối giản để minh họa.
-- Trên production cần preflight lock/algorithm theo đúng version.
ALTER TABLE orders
  ADD COLUMN buyer_name VARCHAR(200) NULL;
```

Điểm mạnh: cột cũ `customer_name` vẫn tồn tại; phiên bản app cũ không bị mất cột. Đây là bước **expand**. Sau đó cần rollout code tương thích, backfill và verification trước khi xóa cột cũ.

### 10.2. History table chỉ là một nguồn bằng chứng

Lưu thêm trong hệ thống change ticket:

- SQL SHA-256 đã review.
- Git SHA/artifact version.
- DB engine/version/instance.
- Thời điểm và người thực thi.
- Kết quả preflight và postflight.
- Metrics trước/sau và backup reference.
- Incident ID nếu cần.

Một dòng “success” trong Flyway history không chứng minh index được query planner dùng đúng hoặc downstream BI không lỗi.

## 11. Liquibase: changelog và changeSet

Liquibase cũng phục vụ quản lý migration theo version history. Ví dụ **XML minh họa**:

```xml
<databaseChangeLog
    xmlns="http://www.liquibase.org/xml/ns/dbchangelog"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.liquibase.org/xml/ns/dbchangelog
        http://www.liquibase.org/xml/ns/dbchangelog/dbchangelog-latest.xsd">

    <changeSet id="add-buyer-name" author="commerce-platform">
        <addColumn tableName="orders">
            <column name="buyer_name" type="varchar(200)"/>
        </addColumn>
    </changeSet>
</databaseChangeLog>
```

Cú pháp/changelog version và hỗ trợ DDL phụ thuộc Liquibase version, DB driver và engine. File ví dụ cần project setup và testing đầy đủ trước khi chạy. **Không mặc định Liquibase tự sinh rollback an toàn cho mọi thay đổi**, đặc biệt khi xóa cột hoặc backfill có dữ liệu mới.

### 11.1. Nên chọn Flyway hay Liquibase?

| Tiêu chí | Flyway | Liquibase |
| --- | --- | --- |
| Khái niệm chính | Migration versions và SQL/scripts | Changelog/changesets và database abstraction |
| SQL tự viết | Phù hợp | Có thể dùng SQL/raw changesets |
| Change tracking | History/checksum | Change log/checksum |
| Rollback | Tùy edition/strategy, cần thiết kế | Có tính năng rollback cho một số changes, vẫn cần kiểm chứng |
| DB-specific DDL | Có thể viết trực tiếp theo engine | Abstract changes có thể khác SQL thực được sinh ra |
| Production approval | Vẫn cần | Vẫn cần |

Chọn một framework nhất quán với tổ chức và DMS/change workflow. Đừng chọn chỉ vì một tool “có rollback button”.

## 12. Đường thực thi migration: chọn một owner duy nhất

Có ít nhất ba cách vận hành:

1. DMS có workflow duyệt và thực thi SQL theo tính năng được hỗ trợ.
2. CI/CD được duyệt chạy Flyway/Liquibase qua một migration runner có quyền giới hạn.
3. DBA vận hành câu lệnh đã review qua công cụ chính thức theo ticket.

**Không để hai hệ thống cùng độc lập chạy một migration lên cùng database.** Nếu DMS nhận ticket duyệt còn CI/CD thực thi, DMS/approval phải gắn được **đúng artifact và kết quả CI**. Nếu DMS trực tiếp thực thi SQL, migration history của Flyway/Liquibase cần được đồng bộ bằng quy trình chuẩn, không sửa tay bảng history để “cho giống”.

### 12.1. Mô hình approval gate

```mermaid
flowchart TD
    PR["Git PR: SQL + code"] --> Static["SQL lint/static review"]
    Static --> Test["Staging migration + integration tests"]
    Test --> Ticket["DMS/change request"]
    Ticket --> Approve{"DBA + owner + on-call approval"}
    Approve -->|Reject| Revise["Revise PR/ticket"]
    Approve -->|Approve| Hash["Verify artifact checksum\nand target DB"]
    Hash --> Preflight["Backup/lock/replica preflight"]
    Preflight --> Window{"Window + guardrails OK?"}
    Window -->|No| Hold["Hold / reschedule"]
    Window -->|Yes| Run["Single migration executor"]
    Run --> Verify["Schema + app + CDC/BI verification"]
    Verify --> Close["Close ticket and archive evidence"]
```

### 12.2. Chống “TOCTOU” trong review

Time-of-check-to-time-of-use xảy ra khi SQL được review trên một state/schema, nhưng đến lúc chạy production đã thay đổi.

Cần preflight lại ngay trước execution:

- Target instance/DB đúng.
- Current schema signature/indexes đúng expected version.
- Không có migration khác vừa applied.
- SQL checksum khớp approved.
- Lock/replica/capacity state còn cho phép.
- Không có open incident ảnh hưởng thay đổi.

Nếu state không khớp, **dừng** và xin re-review, không ép chạy vì ticket đã approve tuần trước.

## 13. Alibaba Cloud RDS: preflight engine và topology

Trước khi sửa schema, ghi chính xác:

- RDS product/engine/version/edition/instance specification và Region.
- Primary/standby topology; có read-only instances hay database proxy không.
- VPC, connection endpoint và source application identity.
- Table size, row count ước lượng, index sizes, hot query patterns.
- Maximum connections, CPU, IOPS, disk/storage headroom.
- Backup/point-in-time recovery và retention được hỗ trợ/cấu hình thực.
- Engine-specific online DDL capability và lock algorithm.
- Read replicas, CDC/DTS tasks, BI views và schema-dependent jobs.
- Rollout hiện tại của Spring Boot: app old/new replicas cùng tồn tại không?

### 13.1. Metadata read-only MySQL

```sql
-- MySQL/RDS: chạy bằng tài khoản đủ quyền đọc metadata.
SELECT VERSION() AS version;

SELECT
  TABLE_SCHEMA,
  TABLE_NAME,
  ENGINE,
  TABLE_ROWS,
  DATA_LENGTH,
  INDEX_LENGTH
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = 'commerce'
  AND TABLE_NAME = 'orders';

SHOW CREATE TABLE commerce.orders;

SHOW INDEX FROM commerce.orders;
```

`TABLE_ROWS` có thể là **ước lượng** đối với InnoDB, không phải COUNT chính xác. Không chạy `SELECT COUNT(*)` quét bảng nóng hàng trăm triệu rows chỉ để lấy estimate khi chưa đánh giá tải.

### 13.2. MySQL session/transaction diagnostic

```sql
-- Các view có thể cần quyền và không phải bản RDS nào cũng expose đủ.
SELECT
  trx_id,
  trx_started,
  trx_state,
  trx_mysql_thread_id
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

Nếu hệ thống expose `performance_schema.metadata_locks` hoặc performance views tương ứng, DBA có thể xác định metadata lock contention. Không tự chạy `KILL CONNECTION` trên production khi chưa biết transaction đang xử lý; phải tuân quy trình incident/approval.

## 14. MySQL DDL: implicit commit và giới hạn rollback

Nhiều câu DDL trong MySQL thực hiện **implicit commit**; vì vậy:

```sql
-- Đây KHÔNG PHẢI cách bảo đảm ALTER TABLE rollback trên MySQL:
START TRANSACTION;
ALTER TABLE orders ADD COLUMN sample_flag TINYINT;
ROLLBACK;
```

Không được tưởng `ROLLBACK` hoàn tác `ALTER TABLE` chỉ vì đã viết `START TRANSACTION`. Một số engine/version hỗ trợ **atomic DDL** ở mức crash recovery của chính một DDL operation, nhưng điều đó **không đồng nghĩa transaction người dùng có thể rollback schema**.

### 14.1. Khi nào DDL làm lock?

- Pha đầu/cuối có thể cần metadata lock.
- DDL có thể chờ transaction đang giữ metadata.
- Các truy vấn mới có thể bị xếp hàng theo lock scheduling.
- Thao tác có thể rebuild data/index và tiêu thụ IO lâu.
- Failover/replication có thể tác động tới ứng dụng dù SQL syntax hợp lệ.

Không coi từ khóa `ONLINE` hoặc `LOCK=NONE` là một SLA zero-downtime. Phải kiểm chứng operation và engine version, bao gồm workload concurrency.

### 14.2. Rủi ro “chỉ một DDL nhưng treo cả hệ thống”

```mermaid
sequenceDiagram
    participant OldTx as Long transaction
    participant DB as MySQL RDS
    participant DDL as Schema migration
    participant API as New API requests
    OldTx->>DB: SELECT/UPDATE holds metadata context
    DDL->>DB: ALTER TABLE orders
    Note over DB: DDL waits metadata lock
    API->>DB: INSERT/SELECT orders
    Note over DB: Some requests may queue behind DDL
    DB-->>API: Timeout / high latency
```

Đây là một **kịch bản có thể xảy ra**, không mô tả toàn bộ chính sách khóa của mọi MySQL version. Cần đo transaction duration, pending metadata locks và API latency trước khi phát hành.

## 15. MySQL online DDL: INSTANT, INPLACE và COPY

InnoDB hỗ trợ các thuật toán DDL như **INSTANT**, **INPLACE** và **COPY** với phạm vi tùy phiên bản/operation.

| Cơ chế | Ý tưởng | Điều phải kiểm chứng |
| --- | --- | --- |
| INSTANT | Chỉ thay metadata cho một số operations | Version, cột/row format/giới hạn hỗ trợ |
| INPLACE | Thao tác theo đường được engine tối ưu, một số cần rebuild | Có concurrent DML không, lock level, IO |
| COPY | Tạo bảng/bản sao mới rồi chuyển đổi | Dung lượng và nguy cơ lock dài |
| External online schema change | Công cụ shadow table + copy/sync + cutover | Triggers/binlog/FK/replica và cutover metadata lock |

Ví dụ **chỉ trên MySQL version có hỗ trợ**:

```sql
-- KHÔNG chạy trước khi xác nhận ALGORITHM=INSTANT được hỗ trợ.
ALTER TABLE commerce.orders
  ADD COLUMN buyer_name VARCHAR(200) NULL,
  ALGORITHM=INSTANT;
```

Nếu engine từ chối `ALGORITHM=INSTANT`, đừng xóa tùy chọn rồi để fallback sang một thuật toán đắt trên production. Quay lại preflight, đo rủi ro và xin phê duyệt mới.

### 15.1. Khả năng online không giải quyết backward compatibility

Ngay cả khi ADD COLUMN diễn ra nhanh, việc **rename/drop** cột mà app cũ đang query vẫn gây lỗi. Phải thiết kế expand–backfill–contract; đây là bài toán **contract giữa code và schema**, không thuần túy DDL performance.

## 16. Công cụ online schema change ngoài engine

Trong hệ sinh thái MySQL, có các công cụ như `pt-online-schema-change` hoặc `gh-ost` dùng chiến lược bảng thay thế/sao chép dữ liệu và cutover phù hợp điều kiện cụ thể. Nhưng:

- Không mặc định được Alibaba Cloud RDS edition cho phép mọi thao tác/privilege cần thiết.
- Foreign keys, triggers, binary logging, GTID, replication topology, binlog retention có thể giới hạn cách chạy.
- Cần kiểm tra quyền, network, disk headroom và tương thích phiên bản.
- Cutover có thể vẫn cần metadata lock ngắn và tạo outage nếu lock kéo dài.
- Phải theo dõi write amplification, replica lag, CPU/IO, application errors.
- Nếu dùng DMS có tính năng **online change** riêng, phải xác minh cách nền tảng thực thi/khả năng hỗ trợ trước khi chọn công cụ khác.

**Không biến bài thực hành thành việc tự chạy external OSC trên production.** Chọn kỹ thuật theo runbook được tổ chức/DBA phê duyệt và test trên clone có tải tương tự.

### 16.1. Khi nào nên cân nhắc phương án khác?

Nếu table nhỏ và window rõ, native DDL có thể đủ đơn giản. Nếu table rất lớn, thời gian lock/rewrite vượt SLO thì cần xem online change, tách bảng, shadow data/migration app hoặc chấp nhận maintenance window. **Không mặc định OSC luôn tốt hơn**: chi phí phụ trợ và cutover có thể đáng kể.

## 17. PostgreSQL DDL và transactional semantics

RDS for PostgreSQL có những khác biệt quan trọng so với MySQL:

- Nhiều câu DDL có thể chạy trong transaction và rollback **nếu PostgreSQL hỗ trợ thao tác cụ thể**.
- Một số hoạt động như `CREATE INDEX CONCURRENTLY` **không được chạy bên trong transaction block**.
- `ALTER TABLE` có thể cần lock mạnh và giữ lock suốt transaction.
- Thao tác thay loại dữ liệu có thể rewrite table, làm tăng WAL/replication lag.
- PostgreSQL version có các tối ưu DDL khác nhau; không suy tất cả `ADD COLUMN DEFAULT` đều nhanh.
- Migration runner có thể mặc định nhóm statements trong transaction, gây lỗi với câu non-transactional.
- Extension/partition/view/function dependencies cần đánh giá thêm.

### 17.1. Index đồng thời (PostgreSQL)

```sql
-- PostgreSQL lab; chạy bằng công cụ ngoài transaction block.
CREATE INDEX CONCURRENTLY idx_orders_paid_at
ON commerce.orders (paid_at);
```

**Lưu ý:** tạo index concurrently có thể tốn nhiều thời gian/I/O hơn cách thường, có nhiều pha quét và phụ thuộc transactions khác. Nếu thất bại, có thể để lại **invalid index**, cần điều tra và cleanup theo PostgreSQL docs. Không coi từ `CONCURRENTLY` là bảo đảm không lock hoặc “luôn an toàn”.

### 17.2. Migration tool và non-transactional statements

Flyway/Liquibase có cách cấu hình transaction execution riêng theo phiên bản. Với PostgreSQL `CREATE INDEX CONCURRENTLY`, phải cấu hình để câu đó không bị bọc trong transaction, tách migration khi cần. Không copy cấu hình từ internet mà không kiểm tra Flyway version và edition.

### 17.3. PostgreSQL lock diagnostic

```sql
-- PostgreSQL read-only diagnostic; visibility phụ thuộc role.
SELECT
    pid,
    usename,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    left(query, 120) AS query_excerpt
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
```

Không công khai nguyên văn SQL chứa dữ liệu nhạy cảm/PII ra bảng theo dõi chung. Nếu query bị đợi lock, DBA có thể kết hợp `pg_locks`, `pg_stat_activity` và các công cụ engine được phép để phân tích. Không tự `pg_terminate_backend` trên production nếu chưa đánh giá hậu quả.

## 18. Expand–backfill–contract: chiến lược trọng tâm

Để đổi `orders.customer_name` thành `orders.buyer_name` mà không phá phiên bản ứng dụng cũ:

```mermaid
flowchart LR
    Old["Old app + old schema"] --> Expand["EXPAND\nADD buyer_name nullable"]
    Expand --> Compat["Compatible app\nread old/new + write both"]
    Compat --> Backfill["BACKFILL\nthrottle + checkpoint"]
    Backfill --> Verify["VERIFY\nconsistency + readers"]
    Verify --> Cut["CUTOVER\nread new field"]
    Cut --> Drain["Retire old app versions"]
    Drain --> Contract["CONTRACT\nDROP old column after window"]
```

**Phân biệt phase:**

- **Expand:** thay schema theo hướng tương thích.
- **Compatibility:** ứng dụng viết/đọc được cả cũ và mới, có cơ chế kiểm soát source of truth.
- **Backfill:** chuyển dữ liệu lịch sử có kiểm chứng.
- **Verify:** đo dữ liệu, quyền, query plans, CDC/BI compatibility.
- **Cutover:** đổi nguồn đọc chính sang cột mới.
- **Contract:** xóa cột cũ **chỉ sau khi mọi consumer không còn dùng**.

### 18.1. Vì sao không đổi tên ngay?

Trong rolling deployment, Spring Boot replicas của version N và N+1 có thể cùng nhận request. Nếu cột cũ bị xóa sớm, version N lỗi; nếu chỉ app mới viết cột mới, app cũ đọc dữ liệu mới có thể thiếu. Compatibility cần được thiết kế ở **cả read lẫn write path**.

### 18.2. Hình dung các phiên bản tương thích

| Schema / App | App N chỉ biết old | App N+1 dual-compatible | App N+2 chỉ biết new |
| --- | --- | --- | --- |
| Old-only column | PASS | Chỉ PASS nếu code có fallback và không ghi cột mới | FAIL |
| Old + new nullable | PASS | PASS nếu dual-write/fallback đúng | Có thể PASS sau backfill |
| New-only column | FAIL | Có thể FAIL nếu vẫn phụ thuộc old | PASS |

Điều kiện PASS là **theo contract và test thực tế**, không chỉ “query compile”.

## 19. Phase Expand: thêm cột mới không phá code cũ

Ví dụ MySQL lab:

```sql
ALTER TABLE commerce.orders
  ADD COLUMN buyer_name VARCHAR(200) NULL;
```

Preflight cần biết table size, row format, constraints và DDL algorithm. Không gắn `NOT NULL` hoặc `UNIQUE` ngay khi dữ liệu cũ chưa được điền, nếu điều đó khiến DDL nặng hoặc lỗi.

### 19.1. App N+1: read fallback

Pseudocode Java:

```java
// Pseudocode: OrderRecord/OrderDto và repository do dự án định nghĩa.
String effectiveBuyerName(OrderRecord row) {
    if (row.buyerName() != null) {
        return row.buyerName();
    }
    return row.customerName();
}
```

Fallback giúp data cũ chưa backfill vẫn hiển thị. Nhưng cần lưu ý bản mới và bản cũ có thể lệch do concurrent writes; không để fallback che conflict kéo dài.

### 19.2. App N+1: dual-write trong cùng transaction RDS

```java
// Pseudocode: domain transaction/repository abstractions.
@Transactional
public void updateBuyerName(long orderId, String newName) {
    orderRepository.updateBothNames(orderId, newName, newName);
}
```

Với hai cột trong **cùng RDS row/transaction**, có thể đảm bảo cùng commit khi SQL/update semantics đúng. Nếu một giá trị mới còn đồng bộ sang OSS/Redis/queue, không có transaction đa hệ thống mặc định; cần outbox/retry/idempotency.

### 19.3. Cạm bẫy khi old app vẫn ghi

App N chỉ update `customer_name`; app N+1 update cả hai. Trong thời gian cả hai cùng chạy, cột `buyer_name` có thể bị stale do app N tiếp tục ghi old-only. Không chỉ đơn giản backfill một lần rồi cắt:

- Đợi app N rút khỏi traffic/được thay thế hoặc
- Thiết kế DB trigger/CDC/dual-write strategy phù hợp và được review hoặc
- Dùng version/updated_at logic để reconciliation.

Trigger có rủi ro load và replication; chỉ sử dụng khi được DBA phê duyệt và test.

## 20. Backfill có kiểm soát: batch nhỏ, checkpoint và throttling

Một lệnh tưởng đơn giản:

```sql
-- KHÔNG chạy nguyên khối trên bảng lớn đang hot.
UPDATE commerce.orders
SET buyer_name = customer_name
WHERE buyer_name IS NULL;
```

Có thể khóa nhiều rows, phát sinh transaction log/binlog, tăng replica lag và ảnh hưởng request API.

### 20.1. Chiến lược batch theo khóa chính

Với bảng có primary key `id` tăng, chạy có checkpoint:

```sql
-- MySQL minh họa. Nên chọn khoảng ID từ checkpoint của job.
UPDATE commerce.orders
SET buyer_name = customer_name
WHERE id > :last_id
  AND id <= :upper_id
  AND buyer_name IS NULL;
```

`:last_id` và `:upper_id` là placeholders để ứng dụng/job bind theo API được hỗ trợ, **không phải cú pháp biến SQL gốc có thể gửi nguyên văn trong CLI MySQL**.

### 20.2. Thao tác một batch

1. Đọc checkpoint bền vững chứa `last_processed_id`, `run_id` và version.
2. Chọn khoảng ID có giới hạn, ví dụ tối đa vài nghìn rows theo đo lường.
3. Chạy update **idempotent** trong transaction có timeout phù hợp.
4. Đo affected rows, lock wait, CPU, binlog/replica lag và application p95.
5. Ghi checkpoint sau transaction thành công; nếu fail thì retry cùng batch.
6. Throttle hoặc dừng khi guardrail vượt ngưỡng.
7. Không nhảy qua các IDs mới được thêm nếu migration có yêu cầu dữ liệu phát sinh.
8. Sau quét toàn bảng, chạy reconciliation trong lúc dual-write vẫn hoạt động.

`WHERE buyer_name IS NULL` làm thao tác lặp dễ idempotent, nhưng **không tự xử lý** row đã điền rồi nhưng stale do old-only writer. Phải giải quyết điều kiện này trước cutover.

### 20.3. Tổng số rows không bằng tính đúng

`COUNT(buyer_name) = COUNT(customer_name)` chưa chứng minh các cặp bằng nhau. So sánh từng row theo collation/null semantics phù hợp, sample và checksum; không quét bảng nóng quá thường xuyên.

```sql
-- MySQL lab; dùng null-safe comparison để phát hiện khác nhau.
SELECT COUNT(*) AS mismatched_rows
FROM commerce.orders
WHERE NOT (buyer_name <=> customer_name);
```

`<=>` là null-safe equality của MySQL. Kết quả còn phụ thuộc collation text; nếu business cần byte-exact, dùng cách so sánh phù hợp và không lầm accent-insensitive với equality tuyệt đối. Trên bảng rất lớn, kiểm tra bằng batches và sampling để tránh full scan trong giờ cao điểm.

## 21. Phase Cutover: chuyển nguồn đọc sau khi dữ liệu đồng nhất

Chỉ cutover khi:

- Tất cả phiên bản app đang hoạt động có thể đọc cột mới.
- Old-only writers đã được rút hoặc có sync strategy.
- Backfill và mismatched checks đạt ngưỡng theo contract.
- Metrics mới ổn định: DB latency, locks, API 5xx, CDC lag, reporting.
- Feature flag/read path cho phép rollback nhanh nếu cần.
- Downstream DTS/ETL/BI đã nhận schema mới hoặc có view compatibility.

### 21.1. Feature flag rollout

Thay vì bật đọc `buyer_name` cho toàn bộ production ngay lập tức:

1. Bật cho 1% requests/tenant test nếu mô hình app cho phép.
2. So sánh result với cột cũ có sampling không lộ PII.
3. Tăng dần nếu consistency và latency đạt.
4. Chuyển default read path sang new.
5. Giữ dual-write một thời gian đủ để xác minh.
6. Chỉ ngừng viết cũ sau khi không còn consumer cũ.

**Không cố định tỷ lệ canary** nếu hệ thống không có routing/flag theo tenant hoặc app edition không hỗ trợ; thiết kế canary theo khả năng thật.

## 22. Phase Contract: xóa cột cũ sau khi deprecate

Câu lệnh destructive:

```sql
-- CHỈ trên lab hoặc production đã đáp ứng đủ prerequisites.
ALTER TABLE commerce.orders
  DROP COLUMN customer_name;
```

Trước khi chạy:

- Code search và runtime query logs chứng minh app/cron/BI không dùng cột cũ.
- CDC/DTS mappings không phụ thuộc cột cũ.
- Views/triggers/stored procedures/indexes/foreign keys đã review.
- Data contract có owner và deprecation notice.
- Backup/PITR và khôi phục cột cũ có phương án rõ.
- Engine DDL algorithm/lock risk và table size đã đánh giá.
- Monitoring và người chịu trách nhiệm trực.

**Rollback app N về old-only sau Contract có thể không còn khả thi.** Giữ deployment compatibility window cho đến khi đã quyết định bỏ đường quay lại phiên bản cũ.

## 23. Thêm NOT NULL có kiểm soát

Một yêu cầu mới: `orders.currency` phải NOT NULL. Không nên gắn constraint ngay nếu dữ liệu cũ có NULL.

### 23.1. Quy trình

1. Thêm cột nullable nếu mới, không phá app cũ.
2. Deploy code viết non-null cho rows mới.
3. Backfill giá trị cũ **theo luật nghiệp vụ**, không gán tùy ý.
4. Kiểm tra `COUNT(*) WHERE currency IS NULL` và concurrent writer behavior.
5. Đảm bảo old writers không tiếp tục tạo NULL.
6. Tạo/áp constraint theo engine và cơ chế lock phù hợp.
7. Kiểm thử query planner, application mapping, ETL schema.
8. Giữ rollback reference.

MySQL lab:

```sql
-- Đọc dữ liệu kiểm chứng trước khi đổi constraint:
SELECT COUNT(*) AS missing_currency
FROM commerce.orders
WHERE currency IS NULL;
```

Không tự `UPDATE currency='VND'` nếu bảng có giao dịch đa tiền tệ. Quyết định backfill phải được data owner phê duyệt.

## 24. Thêm UNIQUE và vấn đề dữ liệu trùng

Ví dụ muốn `customers.username` duy nhất. Nếu collation case/accent-insensitive, `Minh` và `minh` hoặc `Hoa` và `Hòa` có thể được so bằng nhau tùy collation.

### 24.1. Kiểm tra duplicate theo semantics mục tiêu

```sql
-- MySQL lab, sử dụng collation chỉ khi engine hỗ trợ.
SELECT
  username COLLATE utf8mb4_0900_ai_ci AS normalized_username,
  COUNT(*) AS occurrences
FROM commerce.customers
GROUP BY username COLLATE utf8mb4_0900_ai_ci
HAVING COUNT(*) > 1;
```

`utf8mb4_0900_ai_ci` cần MySQL tương thích, không có trên MySQL 5.7. Nếu collation cột/engine khác, chọn phép so sánh mục tiêu đúng và test với dữ liệu tổng hợp.

### 24.2. Đừng tạo unique index trước khi giải quyết duplicates

1. Business quyết định dữ liệu nào giữ/merge/reject.
2. Viết migration data cleaning idempotent có audit.
3. Quét duplicates trên bản sao/staging đủ lớn.
4. Theo dõi concurrent writes để không tạo duplicates mới.
5. Khi dữ liệu sạch, chọn online index DDL supported.
6. Kiểm tra lock/replica/CDC và ứng dụng.
7. Sau tạo index, thử insert duplicate và verify đúng lỗi.

Không để DB tự chọn một row để xoá trong production khi chưa có quy tắc nghiệp vụ.

## 25. Đổi kiểu cột, charset và collation

Các thay đổi:

- `INT` → `BIGINT`.
- `VARCHAR(100)` → `VARCHAR(500)`.
- `latin1`/`utf8mb3` → `utf8mb4`.
- Accent/case-insensitive → sensitive collation.
- `DATETIME` → `TIMESTAMP`.
- `DECIMAL(10,2)` → `DECIMAL(20,4)`.

Đều cần kiểm tra:

1. Độ tương thích với bytes/dữ liệu hiện có.
2. Dạng giá trị từ Java/JDBC/Hibernate.
3. DB engine/version behavior (table rebuild, lock, defaults).
4. Unique collisions và index key length.
5. Precision/range/timezone semantics.
6. Query plans/ORDER BY/GROUP BY và downstream.
7. Khả năng rollback nếu giá trị mới vượt phạm vi kiểu cũ.

### 25.1. Ví dụ MySQL timestamp không tự có UTC semantics

`DATETIME` lưu các thành phần ngày giờ, không mang IANA zone; `TIMESTAMP` có chuyển đổi theo session timezone. Không thay type hàng loạt chỉ để “fix lệch 7 giờ” khi chưa xác định các giá trị lịch sử đang đại diện UTC hay local time. Cần migration có data interpretation rõ, tránh convert hai lần.

### 25.2. Vì sao thay collation làm thay đổi business behavior?

Một cột UNIQUE trước đây phân biệt hoa/thường có thể không còn phân biệt sau đổi collation; ngoài chuyện index rebuild, nó có thể làm **hai tài khoản đang tồn tại bị coi là trùng**. SQL review phải xem dữ liệu thật, không chỉ syntax.

## 26. Index migration: không thêm index vô tội vạ

Index có thể tăng tốc query nhưng cũng:

- Tốn storage và backup capacity.
- Làm INSERT/UPDATE/DELETE chậm hơn.
- Có thể tạo lock hoặc IO spike trong lúc build.
- Tăng CDC/replication overhead.
- Không được optimizer dùng nếu query filter/col order không phù hợp.
- Gây thêm write amplification khi backfill.

### 26.1. Preflight query plan

```sql
-- MySQL lab, query example:
EXPLAIN
SELECT id, paid_at
FROM commerce.orders
WHERE tenant_id = 'tenant-demo'
  AND status = 'PAID'
ORDER BY paid_at DESC
LIMIT 50;
```

Giá trị `tenant-demo` chỉ là synthetic. Sau khi tạo index, chạy lại `EXPLAIN` và so p95 latency/rows examined, không chỉ đo một query nhỏ khi cold cache.

### 26.2. MySQL online index minh họa

```sql
-- Chỉ áp dụng nếu phiên bản/DDL operation hỗ trợ.
ALTER TABLE commerce.orders
  ADD INDEX idx_orders_tenant_status_paid
  (tenant_id, status, paid_at),
  ALGORITHM=INPLACE,
  LOCK=NONE;
```

Nếu RDS/engine không hỗ trợ combo này, câu lệnh có thể bị từ chối; đó là **tín hiệu cần quay lại review**, không được bỏ option và chạy lâu trên production. Lock/IO vẫn có thể tồn tại ngay cả khi `LOCK=NONE` được chấp thuận.

### 26.3. Remove index cũng cần đo

Xóa index tưởng nhanh nhưng có thể làm query critical chuyển sang full scan, tăng CPU và chi phí. Trước `DROP INDEX`, đo usage/query plans, có đường rollback rebuild và phối hợp application traffic.

## 27. Multi-service schema ownership và dữ liệu dùng chung

Một database phục vụ nhiều microservices dễ gây “schema shared ownership”. Ví dụ:

```text
order-service (Spring Boot)
  reads/writes orders
payment-service
  reads order status for settlement
reporting-service
  SELECT orders.*
DTS/CDC
  extracts orders columns
DataWorks/BI
  maps paid_at and total_amount
```

Nếu order-service tự rename cột, cả bốn đường khác có thể hỏng.

### 27.1. Data contract và consumer inventory

- Có owner chính của schema.
- Thống kê consumers theo query logs, repo search và lineage nếu có.
- Quy định public data contract cho CDC/views/BI.
- Thông báo deprecation và deadline.
- Đề xuất compatibility view/API hoặc versioned event schema.
- Kiểm thử contract ở staging với consumer code thực.

Đừng tin rằng DMS SQL review tự tìm được **mọi consumer** của một cột ở những service khác; cần inventory chủ động.

### 27.2. Không trói nhiều release vào một migration lớn

Thay đổi nên chia thành các deploy độc lập có thể monitor:

```text
Release A: ADD nullable field
Release B: Dual-compatible code
Release C: Backfill + verify
Release D: Read new field / deprecate old
Release E: Drop old field
```

Từng release có criteria để dừng/quay lại. Nếu phát hiện lỗi ở Release C, giữ schema mở rộng, rollback app feature flag và sửa backfill; không nhất thiết phải drop cột ngay.

## 28. DMS approval và sự khác biệt với rollback dữ liệu

DMS có thể hỗ trợ change request, review rules, execution và audit theo edition. Nhưng DMS không thể biến một câu SQL destructive thành thao tác không có hậu quả chỉ nhờ phê duyệt.

### 28.1. Approval phải có bằng chứng

Một ticket được chấp nhận nên trỏ đến:

- PR/SQL diff/commit SHA.
- Static review và engine compatibility.
- Staging test (schema/data/integration).
- Data owner sign-off.
- DBA lock/replication/capacity assessment.
- Backup restore point và drill result.
- Change window, executor và stop conditions.
- Expected postflight SQL và API SLO.
- Downstream notification và audit location.

### 28.2. Execution path phải minh bạch

- Nếu DMS chạy SQL: ghi ticket execution ID, SQL hash, result/log và error state.
- Nếu CI chạy Flyway/Liquibase: ghi pipeline ID, migration history version, SQL hash và DB target.
- Nếu DBA chạy thủ công theo ticket: kiểm chứng transcript đã redact secrets và đúng SQL.
- Tránh “hai nguồn lịch sử” mâu thuẫn; xác định hệ thống nào ghi **execution of record**, hệ thống nào ghi approval.

## 29. Backup, PITR và khả năng phục hồi

**Backup tồn tại** không đồng nghĩa **khôi phục an toàn trong RTO**. Trước change rủi ro cao:

1. Kiểm tra RDS backup/PITR capability theo engine/edition/retention.
2. Xác định điểm khôi phục hoặc backup mới nhất và khoảng mất dữ liệu.
3. Thử restore vào instance lab/cô lập với schema/data tương thích.
4. Đo thời gian restore, size, KMS/decryption và quyền app.
5. Tính phương án replay các giao dịch hợp lệ phát sinh sau backup.
6. Xác định ứng dụng cần switch endpoint/VPC/DNS thế nào nếu restore sang instance mới.
7. Có chiến lược đối với CDC/DTS offsets và downstream.
8. Không restore production về thời điểm cũ chỉ để “quay lại schema” nếu làm mất orders mới.

### 29.1. RPO và RTO theo nghiệp vụ

- **RPO**: lượng thời gian/dữ liệu tối đa chấp nhận mất khi khôi phục.
- **RTO**: thời gian tối đa từ sự cố đến khi dịch vụ trở lại mức phục vụ đủ điều kiện.
- Backup/PITR của RDS có feature/retention thực khác nhau theo sản phẩm, không tự giả định RPO=0.
- Dữ liệu thanh toán có thể cần reconciliation với provider/ledger; không được giải quyết bằng rollback dữ liệu đơn giản.

### 29.2. Rollback kế hoạch khác rollback câu SQL

| Trường hợp | Khả năng phục hồi thực tế |
| --- | --- |
| ADD nullable column | Giữ cột không dùng; rollback app feature path |
| Tạo index | Drop index khi không còn cần; vẫn phải đánh giá lock |
| Backfill cột mới từ cũ | Re-run idempotent/corrective update khi dữ liệu còn giữ |
| DROP old column | Cần backup, code compatibility; có thể mất thông tin |
| Type narrowing | Giá trị ngoài range có thể mất/truncate; khó hoàn tác |
| Schema rename trên app đang dùng | Reintroduce compatibility hoặc restore; cần kịch bản |
| DDL đã gây long lock | Cancel/terminate theo hướng dẫn engine có thể cần thời gian cleanup |

**Ưu tiên thiết kế không cần rollback DDL ngay:** với expand-only, có thể tắt feature/rollback app trong khi giữ schema mới vô hại. Điều đó an toàn hơn cố drop cột lúc incident đang diễn ra.

## 30. Preflight cuối trước giờ thay đổi

Ngay trước khi execute, on-call/DBA cần xác nhận:

- Change window còn hiệu lực và có người trực.
- DMS approval/ticket/SQL artifact checksum vẫn khớp.
- Git SHA đã build/test trên staging.
- Production RDS target/account/Region đúng.
- Schema hiện tại và migration version đúng expected.
- Không có major incident/DB maintenance đang diễn ra.
- Backup/PITR và restore plan sẵn.
- Resource headroom đủ (CPU/IO/storage).
- Replication/CDC trạng thái ổn định.
- Transactions dài/metadata locks đã kiểm tra.
- API p95/5xx/error baseline ghi lại.
- Không có backfill khác cạnh tranh với cùng table.
- Alerts và dashboard accessible theo đúng quyền.
- Stop conditions có thể quan sát, escalation owner online.

Nếu thiếu một mục critical, **hoãn** thay đổi thay vì chạy vội vì “ticket đã được duyệt”.

## 31. Guardrails và điều kiện dừng

Một migration cần xác định trước **ngưỡng dừng** theo sản phẩm/workload:

| Tín hiệu | Cảnh báo | Stop/rollback consideration |
| --- | --- | --- |
| API 5xx rate | Tăng vượt baseline | Vượt SLO threshold đã duyệt |
| DB p95 latency | Tăng liên tục | Suy giảm customer-facing nghiêm trọng |
| Metadata lock wait | Có query chờ | Lock wait kéo dài và backlog tăng |
| CPU/IOPS | Gần quota | DB ảnh hưởng OLTP |
| RDS free storage | Giảm nhanh | Có nguy cơ full disk/rebuild thất bại |
| Replica lag | Tăng khỏi budget | Read stale / DR risk |
| DTS/CDC lag | Tăng bất thường | Downstream delayed/inconsistent |
| Backfill errors | Retry nhiều/constraint failure | Dừng để không tiếp tục dữ liệu sai |
| App compatibility | Query unknown column | Dừng cutover, rollback code path |
| Audit drift | SQL hash khác approved | Dừng ngay, điều tra integrity |

Ngưỡng cụ thể cần định lượng theo RDS spec, SLO và load test. Không viết “CPU trên 80%” như một quy tắc áp dụng cho mọi workload.

### 31.1. Cancellation không phải nút “undo” tức thì

Khi online DDL/index build đang chạy, cancel/kill theo engine có thể cần rollback hoặc cleanup nội bộ, còn giữ tài nguyên trong một khoảng. Không khẳng định dừng SQL sẽ trả trạng thái về trước ngay. Runbook phải ghi engine-specific cancel semantics và người được phép thao tác.

## 32. Observability cho schema migration

```mermaid
flowchart LR
    Ticket["DMS / Change ticket"] --> Run["Migration execution"]
    Run --> RDS["RDS engine\nlocks/IO/replica"]
    RDS --> App["Spring Boot APIs\np95/5xx"]
    RDS --> ETL["DTS/CDC/ETL"]
    Run --> Log["Audit: SQL hash/run ID"]
    RDS -. "Metrics" .-> Monitor["CloudMonitor / SLS / ARMS"]
    App -. "Metrics" .-> Monitor
    ETL -. "Lag/error" .-> Monitor
    Monitor --> OnCall["On-call / incident response"]
```

Theo dõi ở ba lớp:

**Database:** DDL execution state, metadata locks, active transactions, CPU, memory, IO, disk, connections, slow queries, replica lag, failover.

**Application:** Spring Boot health, readiness, 4xx/5xx, p95/p99 latency, connection pool pending, transaction timeouts, business error/correctness.

**Downstream:** DTS CDC/schema mappings, ETL jobs, DLF metadata/schema, BI/reporting availability và data freshness.

### 32.1. Audit record mẫu

```json
{
  "changeId": "CHG-2026-1129-008",
  "runId": "migration-prod-042",
  "environment": "production",
  "databaseEngine": "RDS MySQL",
  "migrationFile": "V042__add_buyer_name.sql",
  "sqlSha256": "<approved-hash>",
  "appRelease": "<approved-git-sha>",
  "requestedAtUtc": "2026-11-29T01:00:00Z",
  "startedAtUtc": "2026-11-29T01:30:00Z",
  "finishedAtUtc": "2026-11-29T01:30:10Z",
  "status": "SUCCESS",
  "postflight": "PASS"
}
```

Đây là **audit schema tự thiết kế**, không phải output mặc định DMS. Không log full SQL nếu chứa PII/secrets; cần redact, lưu original artifact trong kho có kiểm soát và giữ integrity digest.

## 33. Runbook khi migration bị treo vì lock

### 33.1. Nhận diện

1. Xác định change ticket, target DB, migration version và SQL ID.
2. Kiểm tra MySQL metadata locks hoặc PostgreSQL lock waits bằng quyền đọc phù hợp.
3. Xem transactions dài, application p95/5xx và connection pool queue.
4. Phân biệt DDL đang thực thi IO-heavy với DDL **đợi lock**.
5. Kiểm tra read replicas và CDC lag.
6. Ghi timeline và snapshot metrics trước khi thao tác.

### 33.2. Quyết định can thiệp

- Có thể tiếp tục nếu nằm trong time/latency guardrail.
- Nếu vượt threshold: dùng cơ chế cancel/abort đã được review cho engine và product.
- Không kill transactions nghiệp vụ quan trọng khi chưa đánh giá commit/side effects.
- Nếu cần failover/restore, phải có DBA/SRE tham gia và kiểm tra RPO/RTO.
- Không chạy một DDL thứ hai để “sửa” khi câu đầu chưa rõ trạng thái.

### 33.3. Phục hồi sau khi dừng

1. Xác định DDL có hoàn tất một phần/đã commit không bằng metadata readback.
2. Kiểm tra migration history/ticket result có phù hợp runtime state không.
3. Kiểm tra application health, errors, read/write.
4. Kiểm tra hậu quả đối với replica, DTS/ETL.
5. Nếu schema khác expected, lập **corrective migration** và review; không sửa lịch sử tùy tiện.
6. Ghi root cause và tối ưu window/tool/backfill/queries.

## 34. Runbook khi schema mới làm application lỗi

Một release bị lỗi `Unknown column 'customer_name'` hoặc PostgreSQL tương đương.

### 34.1. Khoanh vùng

- Có phiên bản app cũ trong traffic không?
- Cột cũ có bị DROP/RENAME sớm không?
- Flyway/Liquibase history cho thấy step nào đã chạy?
- ORM/JPA mapping, SQL native queries và ETL/CDC có đang dùng schema cũ?
- Có database read replica chưa đồng bộ schema?
- Error phát sinh từ app, BI hay migration job?

### 34.2. Phục hồi ưu tiên

Nếu vẫn ở phase expand/compatibility, **rollback feature flag/app release** để dùng schema cũ và dừng contract. Nếu đã drop old column, cân nhắc tạo compatibility layer hoặc khôi phục có kiểm soát; đừng tự thêm cột rỗng rồi cho rằng dữ liệu cũ sẽ trở lại.

### 34.3. Rà soát release order

Một runbook nên liệt kê app versions được hỗ trợ ở từng schema state. Không rollback app về version trước compatibility window nếu nó chắc chắn truy cập cột đã xóa.

## 35. Khôi phục migration thất bại và history mismatch

Tình huống:

- SQL DDL đã có hiệu lực ở MySQL.
- Migration runner bị timeout/mất network trước khi ghi trạng thái success.
- Một lần chạy lại phát hiện table/column đã tồn tại hoặc báo checksum mismatch.

Đây là một **ambiguous outcome**. Không chạy lại mù và không xóa Flyway history.

### 35.1. Hướng xử lý

1. Đóng đường tự retry cho migration có outcome không rõ.
2. Đọc schema runtime từ engine.
3. Xem DMS/pipeline logs, start/end times và DB events.
4. Kiểm tra data/backfill stage nào đã commit.
5. So với approved SQL digest và desired schema.
6. Nhờ DBA/platform owner quyết định repair history theo procedure chính thức hoặc corrective migration.
7. Test lại application/CDC.
8. Lưu incident/ticket và bằng chứng quyết định.

**Idempotency của schema migration** không chỉ là thêm `IF NOT EXISTS` vào mọi câu. Một column có thể “tồn tại” nhưng type/default/collation/constraints sai; câu lệnh bỏ qua có thể che drift.

## 36. Schema drift giữa dev, staging và production

Drift xảy ra khi:

- Developer hotfix production bằng Console mà không commit migration.
- Staging chạy thêm migration thủ công.
- Một rollout thất bại để lại schema khác history.
- Flyway/Liquibase có versions/flags khác nhau.
- RDS engine versions có default collation/behavior khác.
- Một tenant database bỏ lỡ migration khi triển khai nhiều schema.

### 36.1. Drift detection

- So schema metadata: columns, types, nullability, indexes, constraints, charset/collation.
- So migration history/version/checksum.
- So DB engine/version và approved configuration.
- Kiểm tra views/functions/triggers và roles.
- Tìm thay đổi không có ticket/audit.
- So với expected schema contract trong repo.

Không tạo migration “đồng bộ” bằng cách drop/recreate mọi table; trước tiên xác định dữ liệu hiện có và các quan hệ phụ thuộc.

## 37. Bảo mật migration và quyền tối thiểu

Nguyên tắc:

1. **Runtime identity** của Spring Boot chỉ có DML tối thiểu; không có DDL/admin.
2. **Migration identity** chỉ có DDL cần thiết trên database/schema mục tiêu, có thể dùng credential ngắn hạn nếu cơ chế tích hợp hỗ trợ.
3. **Approver** không nhất thiết là **executor**.
4. DMS/RDS/RAM permissions hạn chế theo môi trường/owner.
5. Không đưa DB passwords/AccessKeys vào SQL migration file, Docker image, Git hoặc logs.
6. Các thay đổi `GRANT/REVOKE` có risk class riêng và security review.
7. DMS audit và RDS log/ActionTrail phải theo tính năng thực, retention và quyền truy cập.
8. Backup/PITR có mã hóa và phục hồi được bằng identity được phép.
9. Dữ liệu clone/staging có masking; không dùng PII production nguyên bản cho lab khi chưa được phép.
10. SQL execution qua đường private/VPC, TLS và network policy được quản lý.
11. Không cho phép migration job tùy ý chạy shell/SQL tải từ URL không tin cậy.
12. SQL review không thay prepared statements trong application; tránh SQL injection tại API.

### 37.1. Không lạm dụng SQL comment chứa thông tin nhạy cảm

SQL artifact thường đi qua CI logs, DMS review, audit và source control. Không đưa tài khoản khách hàng, access token, DB credentials, connection string có password hoặc full dữ liệu cá nhân vào comment để “minh họa”.

## 38. Di chuyển dữ liệu giữa RDS instances khác schema migration

**Schema migration** thay database schema của hệ thống hiện tại. **Database/data migration** có thể còn chuyển dữ liệu từ on-premise/ECS/RDS cũ sang RDS mới qua DTS, dump/restore, dual-write hoặc CDC.

Trong data migration:

- Có source/target và replication task.
- Schema source/target cần tương thích và được quản lý version.
- Cutover liên quan write freeze, catch-up lag, consistency checks, application endpoint switch.
- DTS hỗ trợ những kiểu task và DDL propagation khác nhau theo engine/version/topology.
- Migration schema trong lúc DTS đang replicating có thể tạo schema drift hoặc task failure.
- Cutover rollback khó hơn khi writes đã phát sinh trên target mới.

**Không đồng nhất DMS (Data Management) với DTS (Data Transmission Service).** Một hệ thống có thể sử dụng cả hai, nhưng mỗi dịch vụ có vai trò riêng và giới hạn phải kiểm tra.

### 38.1. Cutover database example

```text
Source RDS → DTS/CDC → Target RDS
    |                    |
 old app traffic      data catch-up / validation
    ↓                    ↓
 stop old writers → verify lag → switch app endpoint → observe
    ↓
rollback decision depends on where new writes occurred
```

Đừng hứa reverse cutover đơn giản nếu đã có ghi mới trên target mà source không nhận ngược; cần reconcile hoặc reverse replication được thiết kế từ trước.

## 39. Hiệu năng, replica và tác động chi phí

Chi phí schema migration không chỉ là câu SQL “miễn phí”.

| Hạng mục | Tại sao phát sinh tải/phí |
| --- | --- |
| RDS CPU/IOPS | Index/table scan, rebuild và backfill |
| Disk headroom | Shadow tables, temporary files, indexes |
| Binlog/WAL | DDL/data updates và replication |
| Read replicas | Replay changes, replica lag, read latency |
| DTS/CDC | Capture/sync data và schema change events |
| Application | Connection retries/timeouts và lost throughput |
| ETL/BI | Pipeline fail/rerun do schema mismatch |
| Clone/staging | Test trên instance tương đương |
| Backup/restore | Snapshot, retention và test restore |
| CloudMonitor/SLS/ARMS | Logs/metrics/traces lưu trữ |
| Human incident cost | On-call, downtime và business impact |

Đơn giá và loại phí phụ thuộc RDS/edition/Region, công cụ, data volume và billing model. Không sử dụng giá cố định không có căn cứ.

### 39.1. Ví dụ backfill resource estimate

Giả sử bảng có **20 triệu rows**, batch tối đa **5.000 rows**, tốc độ bền vững đo được là **4 batch/phút**:

```text
Number of batches = 20,000,000 / 5,000 = 4,000
Baseline elapsed  = 4,000 / 4 = 1,000 minutes
                  ≈ 16 hours 40 minutes
```

Đây là ước lượng theo throughput giả định; thực tế còn tải OLTP, retries, I/O skew, index updates, replica lag, maintenance và thời gian kiểm chứng. Với 20 triệu rows, việc “xong trong vài phút” là giả định rất nguy hiểm nếu chưa đo.

### 39.2. Tăng spec tạm thời có đáng không?

Có thể xem tạm tăng RDS storage/compute/IOPS nếu dịch vụ, chi phí và maintenance window cho phép. Nhưng nâng spec có thể gây restart/failover theo operation, và không sửa được metadata lock vì transaction dài. Ưu tiên phân tích bottleneck trước khi chi tiền.

## 40. Lab 1 — Duyệt SQL thay đổi qua checklist/ticket

**Môi trường:** tài khoản staging/lab được cấp quyền, không dùng production hoặc thông tin khách hàng. Nếu không có DMS edition hỗ trợ workflow, mô phỏng phần ticket/approval qua tài liệu review nhưng **không khẳng định đã kiểm thử DMS thật**.

### 40.1. Đề bài

Có ba đề xuất:

```sql
-- Change A: expand
ALTER TABLE lab_orders
ADD COLUMN buyer_name VARCHAR(200) NULL;

-- Change B: risky
ALTER TABLE lab_orders
DROP COLUMN customer_name;

-- Change C: bad DML, dangerous without constraint
DELETE FROM lab_orders;
```

### 40.2. Yêu cầu

1. Phân loại DDL/DML và độ rủi ro.
2. Với Change A, kiểm tra database engine, size, online DDL support, old app compatibility.
3. Với Change B, chứng minh consumer inventory, backfill/verification/cutover đã xong chưa.
4. Với Change C, **không thực thi**; giải thích thiếu phạm vi và cách thiết kế archive/deletion nếu nghiệp vụ thật sự cần.
5. Tạo một change request có hash SQL, rollback, DBA/data owner approval.
6. Nếu có quyền DMS SQL review thật, đưa SQL qua đường kiểm tra được hỗ trợ; ghi response/rule, không giả lập output.
7. Phân biệt kết quả static review với staging runtime test.

### 40.3. Tiêu chí đạt

Học viên biết từ chối câu SQL không đáp ứng stop/rollback/scope policy dù cú pháp hợp lệ.

## 41. Lab 2 — Flyway hoặc Liquibase trên database lab

**Mục tiêu:** tạo migration history tái lập được, không phụ thuộc lệnh nhập tay.

### 41.1. Chuẩn bị

Một database MySQL test mới, không có dữ liệu thật, cấp quyền chỉ trên schema lab. Sử dụng **một** framework Flyway hoặc Liquibase theo lựa chọn dự án.

Migration đầu tạo bảng:

```sql
-- V001__create_lab_orders.sql (MySQL lab)
CREATE TABLE lab_orders (
    id BIGINT PRIMARY KEY,
    customer_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at_utc DATETIME(6) NOT NULL
) CHARACTER SET utf8mb4;
```

Thêm dữ liệu giả và migration thứ hai:

```sql
-- V002__add_buyer_name_nullable.sql
ALTER TABLE lab_orders
ADD COLUMN buyer_name VARCHAR(200) NULL;
```

### 41.2. Kiểm chứng

- Lần chạy đầu tạo table và migration history.
- Lần chạy thứ hai không áp cùng migration nếu already applied.
- Kiểm tra column metadata và JPA validation.
- Sửa file V001 sau khi đã chạy → quan sát tool báo checksum mismatch theo version.
- Không chạy repair tùy tiện để “fix bài lab”; quay về bản migration bất biến và tạo new version.
- Ghi DMS/change-ticket artifact checksum nếu tích hợp.
- Dọn schema/resource lab sau test.

## 42. Lab 3 — Expand–backfill–contract không gián đoạn ứng dụng

Tạo hai phiên bản ứng dụng giả:

- App N: chỉ đọc/ghi `customer_name`.
- App N+1: đọc fallback, dual-write `customer_name` và `buyer_name`.

### 42.1. Kịch bản

1. Tạo bảng lab 10.000 rows synthetic.
2. Áp `ADD buyer_name NULL`.
3. Chạy app N và N+1 cùng lúc, xác minh cả hai hoạt động.
4. Backfill bằng batches và checkpoint (không chạy UPDATE full-table nóng).
5. Mô phỏng app N cập nhật một row sau khi batch đã chạy, ghi nhận mismatch.
6. Thiết kế cách loại bỏ old-only writers hoặc reconciliation hợp lệ.
7. Khi data đồng nhất, bật read-new feature flag.
8. Test rollback app về dual-compatible version mà không drop new column.
9. Giả lập giai đoạn contract **chỉ trên lab**, sau khi đã gỡ old app.
10. Ghi những trường hợp rollback old-only app sẽ không còn được hỗ trợ.

### 42.2. Bằng chứng

| Phase | Kiểm chứng |
| --- | --- |
| Expand | App N không lỗi column |
| Dual mode | App N+1 ghi hai cột đúng |
| Backfill | Không lost updates, checkpoint retry hợp lệ |
| Cutover | Đọc new column ra kết quả đúng |
| Contract | Không còn consumer cũ |
| Rollback | Code rollback trong compatibility window |
| Observability | Không tăng 5xx, p95, lock waits bất thường |

## 43. Lab 4 — Phát hiện lock và đánh giá online DDL

**Không thử chặn lock trên RDS production.** Có thể dùng MySQL/PostgreSQL sandbox hoặc RDS test instance được cấp quyền với transaction/data giả.

### 43.1. MySQL

1. Tạo bảng `lab_orders` đủ lớn để đo duration theo khả năng máy.
2. Mở một transaction thử giữ lock liên quan theo kịch bản được duyệt.
3. Thử DDL trên một connection khác và quan sát `metadata lock wait` nếu xảy ra.
4. Dùng query read-only/metrics phù hợp để xác minh nguyên nhân.
5. Dừng thử nghiệm, cleanup transaction theo quy trình lab.
6. Đối chiếu khả năng native DDL `INSTANT`/`INPLACE` trên phiên bản thực; ghi Unsupported nếu không có.
7. Đánh giá tác động SQL timeout, API latency, replication.

### 43.2. PostgreSQL

1. Tạo bảng và dữ liệu giả.
2. Thử `CREATE INDEX` so với `CREATE INDEX CONCURRENTLY` trên lab và đo load.
3. Kiểm tra yêu cầu chạy ngoài transaction block.
4. Kiểm tra `pg_stat_activity` / locks bằng quyền được cấp.
5. Nếu test thất bại, xem invalid index và cleanup theo tài liệu PostgreSQL.
6. Không sử dụng những kết quả này làm cam kết zero-downtime cho production.

## 44. Lab 5 — Diễn tập incident và khôi phục an toàn

Tình huống giả: migration được approve nhưng metadata lock kéo dài, p95 latency tăng, một số Spring Boot requests timeout.

**Các bước:**

1. Ghi change ticket/run ID, engine và approved SQL hash.
2. Xác minh câu SQL đang chờ lock hay đang rebuild IO-heavy.
3. Kiểm tra 5xx, connection pool, replica lag và on-call owner.
4. Theo dõi abort threshold đã định trước.
5. Thực hiện giả lập quyết định tiếp tục/dừng/escalate trên giấy hoặc lab.
6. Sau khi dừng, đọc lại schema engine, đối chiếu migration history.
7. Nếu schema mới đã tồn tại nhưng tool báo failed, mô tả xử lý ambiguous outcome.
8. Chọn rollback app feature flag hay corrective migration, giải thích không nên restore DB tùy tiện.
9. Viết postmortem, corrective actions, thay đổi SQL review/checklist.
10. Ghi cost impact (RDS load, retries, operator time), không chỉ thời lượng DDL.

## 45. Ma trận nghiệm thu

| Hạng mục | Tiêu chí thành công |
| --- | --- |
| Đề bài | Đúng business intent, owner, database target |
| SQL review | Có result/rule theo engine và edition thật |
| Approval | Đủ reviewer/DBA/data owner và ticket |
| Artifact integrity | SQL checksum khớp bản được duyệt |
| Preflight | Backup, schema, engine, locks, load, replicas |
| Compatibility | Old/new app test trên expanded schema |
| Execution ownership | Một runner xác định, không double execution |
| Migration history | Trạng thái/checksum có thể tái lập |
| Backfill | Checkpoint, batch, idempotent, không lost update |
| Data correctness | Counts, consistency, business reconciliation |
| Index/DDL | Lock/time/IO trong guardrail |
| Observability | 5xx, p95, DB locks, CDC/replica lag |
| Rollback | Kế hoạch khả thi theo từng phase |
| Security | RAM/DB migration role least privilege |
| Cost | Compute/IO/storage/backups/operational impact |
| Audit | Before/after schema, approval/execution logs |
| Cleanup | Không để lại tài nguyên test/credentials thừa |

## 46. Production checklist

- [ ] Có người sở hữu schema và change ticket cho mọi DDL production.
- [ ] SQL artifact có Git commit và checksum, khớp bản reviewer phê duyệt.
- [ ] DMS edition/Region/engine workflow được xác minh, không đoán API/menu.
- [ ] Change class low/medium/high theo data loss/lock/consumers.
- [ ] Code review, SQL static review và staging test đã PASS.
- [ ] Phân định developer, DBA, data owner, executor, auditor.
- [ ] Không có tài khoản app runtime với quyền DDL ngoài nhu cầu.
- [ ] Target account/Region/RDS instance/database được xác minh.
- [ ] Engine/version/DDL algorithm được kiểm tra theo operation.
- [ ] RDS backups/PITR/restore plan đã có bằng chứng.
- [ ] Có inventory schema, indexes, constraints, views, triggers.
- [ ] Có inventory code consumers, CDC/DTS và ETL/BI dependencies.
- [ ] Có compatibility matrix app N/N+1/N+2 với schema states.
- [ ] Với rename/drop/type change, có expand–backfill–contract plan.
- [ ] Backfill có checkpoint/idempotency/rate limit và người giám sát.
- [ ] Duplicates/NULLs/collation collisions đã scan trước constraint.
- [ ] Có kiểm tra metadata locks/long transactions trước window.
- [ ] Có headroom RDS CPU/IOPS/free storage/connection budget.
- [ ] Có ngưỡng abort p95/5xx/locks/replica lag/disk rõ ràng.
- [ ] Không chạy hai migration executors song song lên cùng schema.
- [ ] CI/Flyway/Liquibase và DMS execution ownership không xung đột.
- [ ] Có monitoring application, RDS và DTS/ETL/downstream.
- [ ] Có audit timestamp UTC, ticket ID, SQL hash và execution result.
- [ ] Không dùng SQL destructive trực tiếp thiếu approval/scope.
- [ ] Rollback không dựa vào `ROLLBACK` cho MySQL DDL.
- [ ] Nếu PostgreSQL cần concurrent index, có transaction policy phù hợp.
- [ ] App rollback compatibility được thử trước Contract phase.
- [ ] Cost estimate cho clone, index rebuild, backfill, replication và logs.
- [ ] Có kế hoạch xử lý migration history drift/ambiguous outcome.
- [ ] Schema drift giữa dev/staging/prod được phát hiện định kỳ.
- [ ] Đã thông báo owner/consumer trước cutover và deprecation.
- [ ] Có postflight schema+data+API+CDC/BI verification.
- [ ] Có runbook incident, on-call và rollback/corrective migration.
- [ ] Đã dọn tài nguyên lab và không chạm file/status bài khác.

## 47. Câu hỏi ôn tập

1. SQL review, approval và migration execution khác nhau thế nào?
2. DMS khác RDS và DTS như thế nào?
3. Vì sao SQL hợp lệ chưa chắc an toàn trên bảng hàng trăm triệu rows?
4. Thế nào là separation of duties trong database change?
5. Một change ticket phải gắn những thông tin gì để kiểm chứng artifact?
6. Vì sao SQL checksum phải khớp giữa PR, ticket và executor?
7. Static SQL review khác runtime preflight ở điểm nào?
8. Kể tên những tác động có thể có của DDL tới RDS read replicas/CDC.
9. MySQL DDL implicit commit gây rủi ro gì cho rollback?
10. Atomic DDL nghĩa là có thể `ROLLBACK` một `ALTER TABLE` không?
11. Metadata lock có thể khiến API timeout khi DDL còn đợi lock như thế nào?
12. `ALGORITHM=INSTANT`, `INPLACE` và `COPY` khác nhau ở mức khái niệm?
13. Vì sao `LOCK=NONE` không tương đương zero-downtime SLA?
14. Khi nào phải dùng online schema change tool bên ngoài? Rủi ro?
15. PostgreSQL `CREATE INDEX CONCURRENTLY` có được chạy trong transaction block không?
16. Một migration tạo index concurrently thất bại có thể để lại trạng thái gì?
17. Quy trình expand–backfill–contract giải quyết vấn đề nào?
18. Vì sao app old-only vẫn ghi có thể làm cột mới stale sau backfill?
19. Batching theo primary key có lợi gì và vẫn thiếu điều kiện gì?
20. Khi nào nên rollback feature flag thay vì rollback DDL?
21. Vì sao thêm NOT NULL trước backfill có thể thất bại?
22. Collation ảnh hưởng UNIQUE và migration dữ liệu như thế nào?
23. Đổi DATETIME sang TIMESTAMP có thể gây sai giờ vì sao?
24. Vì sao migration history success chưa đủ chứng minh app khỏe?
25. Làm sao xác định drift giữa actual schema và expected migration history?
26. Thế nào là ambiguous outcome khi network timeout sau ALTER TABLE?
27. Vì sao không tự sửa bảng Flyway history để “fix” schema drift?
28. Vì sao có backup không đồng nghĩa restore đạt RTO?
29. Khi nào PITR có thể làm mất transaction hợp lệ mới phát sinh?
30. Lập trình viên có nên có quyền DDL production trong runtime app không?
31. DDL/index migration gây những khoản chi phí nào ngoài tiền execution?
32. Khi nào backfill 20 triệu rows cần throttle?
33. Tại sao DTS migration/cutover không đồng nghĩa schema migration?
34. Thế nào là điều kiện dừng migration và ai chịu trách nhiệm?
35. Vì sao cần kiểm tra ETL/BI sau schema change dù API vẫn chạy?
36. Khi nào có thể xóa cột cũ một cách an toàn?
37. Quy tắc xử lý emergency change nào không nên bị bỏ qua?
38. Tại sao rollback code N không luôn khả thi sau Contract phase?
39. Cần bằng chứng gì để chứng minh change đã hoàn tất?
40. Làm sao phối hợp DMS ticket và CI Flyway mà không chạy đôi SQL?

## 48. Đồ án thực hành tổng hợp

**Bối cảnh:** ứng dụng `order-service` Spring Boot chạy trên Alibaba Cloud SAE/ACK/ECS, database RDS MySQL có 20 triệu đơn hàng, read replicas và DTS/ETL phục vụ BI. Nhóm muốn đổi `customer_name` → `buyer_name`, thêm index truy vấn mới và không được làm hỏng API giao dịch.

**Yêu cầu:**

1. Lập data contract/schema ownership và dependency map (API, RDS, DTS, DataWorks/BI).
2. Viết DMS/change ticket: SQL hash, business owner, DBA, risk, window, stop conditions.
3. Viết Flyway hoặc Liquibase migration giai đoạn Expand có tests.
4. Vẽ compatibility matrix của app N/N+1/N+2.
5. Thiết kế dual-write, read-fallback và feature flag.
6. Viết kế hoạch backfill theo batches, checkpoint, retries và reconciliation.
7. Chứng minh xử lý được old-only writer và không có lost updates.
8. Đo lock/IO/storage/replica lag và xác nhận online DDL theo engine version.
9. Có kịch bản cutover và deprecate old column an toàn.
10. Viết query kiểm tra data consistency và uniqueness/collation.
11. Mô hình DMS approval vs CI execution không double-run.
12. Thiết kế abort/rollback ưu tiên application rollback trước destructive DDL.
13. Lập backup/PITR restore drill và phân tích RPO/RTO.
14. Thiết kế metrics, alert routing, audit và incident runbook.
15. Dự toán resource-time, write amplification, backup/clone và chi phí DB.
16. Nêu rõ điều kiện cuối cùng mới cho phép `DROP COLUMN customer_name`.

**Tiêu chí đạt:** mọi thay đổi có approval và SQL artifact tái lập; app old/new chạy được trên expanded schema; backfill có giới hạn và được kiểm chứng; quyền thực thi là tối thiểu; cutover có đường phục hồi; dữ liệu/latency/downstream không bị xem nhẹ.

## 49. Tài liệu chính thức cần đối chiếu

Trước khi áp dụng trên Alibaba Cloud production, hãy kiểm tra tài liệu đúng **dịch vụ, engine/version, edition, Region và thời điểm**:

- **Alibaba Cloud Data Management (DMS):** quản lý database instance, SQL review/SQL audit, schema design/data change approval, execution workflows, security rules và audit theo edition.
- **Alibaba Cloud ApsaraDB RDS for MySQL:** supported engine versions, online DDL, backup/PITR, HA/failover, read replicas, performance/lock monitoring.
- **Alibaba Cloud RDS for PostgreSQL:** DDL/locks, concurrent indexes, backups, replicas, configuration and audit.
- **Alibaba Cloud Data Transmission Service (DTS):** CDC/DDL propagation support, schema evolution và cutover data migration.
- **Alibaba Cloud CloudMonitor / Simple Log Service / ARMS / ActionTrail:** metrics, application traces, audit và alerting.
- **Alibaba Cloud RAM/VPC/KMS:** least privilege, secure connectivity, secrets và encryption.
- **MySQL Reference Manual:** implicit commit, InnoDB online DDL, metadata locking, index and constraint handling.
- **PostgreSQL Documentation:** explicit locking, ALTER TABLE, CREATE INDEX CONCURRENTLY, pg_stat_activity và pg_locks.
- **Flyway Documentation:** migrations, schema history, checksums, transactions, repair/validate semantics theo version.
- **Liquibase Documentation:** changelogs, changesets, preconditions, rollback và lock mechanisms.
- **Spring Boot / Spring Data JPA / Hibernate:** deployment compatibility, migration integration, entity mapping, transaction boundaries.
- **Operational SRE practices:** change management, error budgets, incident response, backup/restore drills và monitoring.

**Nguyên tắc cuối cùng:** **SQL có thể chạy được không phải bằng chứng thay đổi an toàn.** Một schema migration production chỉ được coi hoàn thành khi câu SQL đã được review/phê duyệt và thực thi đúng artifact; dữ liệu/ứng dụng/consumers vẫn chính xác; có bằng chứng về locks, performance, backup và đường phục hồi. Trên Alibaba Cloud, DMS hỗ trợ quản trị thay đổi theo edition, RDS thực thi DDL, còn đội ứng dụng chịu trách nhiệm compatibility, tính đúng đắn nghiệp vụ và vận hành có kiểm soát.
