# Phối hợp migration ứng dụng với pipeline chuyển database trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu bài học

Trong module `CLOUD_PROVIDERS_ALIBABA`, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, phân quyền, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và tích hợp sự kiện. Khi chuyển một ứng dụng Java/Spring Boot từ trung tâm dữ liệu hoặc cloud khác lên Alibaba Cloud, việc tạo ECS/ACK và triển khai container thường nhanh hơn nhiều so với việc di chuyển database đang được sử dụng liên tục. Nếu pipeline triển khai ứng dụng và pipeline chuyển database không phối hợp, hệ thống có thể bị **split-brain**, đọc dữ liệu cũ, ghi vào sai cơ sở dữ liệu hoặc làm hỏng đồng bộ theo thời gian thực.

Bài học thuộc chương **Di chuyển hệ thống lên Alibaba Cloud**, tập trung trực tiếp vào chủ đề **“Phối hợp migration ứng dụng với pipeline chuyển database”**. Mục tiêu là biến hai dòng công việc độc lập thành **một quá trình migration có checkpoints, quyết định go/no-go và khả năng khôi phục**.

Sau bài học, người học có thể:

1. Tách rõ **application delivery pipeline** và **database migration/data replication pipeline**, đồng thời xây timeline phụ thuộc.
2. Chọn **offline migration** hay **near-zero-downtime migration** bằng Alibaba Cloud **Data Transmission Service (DTS)**, hiểu schema/full/incremental và điểm dừng cutover.
3. Thiết kế **database schema compatibility** cho nhiều phiên bản ứng dụng bằng nguyên tắc **expand–migrate–contract**, tránh tự ý chạy DDL trong lúc DTS schema/full migration.
4. Kết nối **ECS/ACK ↔ RDS/PolarDB** qua VPC/VPN/Express Connect thích hợp, dùng RAM, database accounts và Secrets Manager an toàn.
5. Định nghĩa **CDC lag, verification, write fencing, draining, cutover và rollback** thành các gate cụ thể.
6. Chống ghi trùng, mất sự kiện và sai lệch **RDS ↔ OSS ↔ queue** khi dịch chuyển traffic từ ứng dụng cũ sang ứng dụng mới.
7. Tổ chức rehearsal, theo dõi **DTS/ARMS/SLS/CloudMonitor**, lập runbook và tính chi phí giai đoạn hai môi trường cùng tồn tại.

**Tình huống xuyên suốt:** `order-platform` là ứng dụng Spring Boot trên VM on-premises, dùng MySQL tự quản, lưu hóa đơn và phát sự kiện sau khi đơn hàng được tạo. Nhóm muốn chuyển API lên **ACK**, background worker lên **ECS**, database sang **ApsaraDB RDS for MySQL**, object sang **OSS**, secrets sang **KMS/Secrets Manager**, và chuyển traffic qua **ALB/DNS**. Database vẫn có hàng nghìn giao dịch mỗi phút; migration phải giữ giao dịch hợp lệ, audit được và có thời gian gián đoạn ghi ngắn nhất có thể.

> **Phạm vi và độ an toàn:** ví dụ dùng MySQL → RDS MySQL để học toàn diện; cặp nguồn/đích khác (PostgreSQL, SQL Server, Oracle, PolarDB...) có loại log, privilege, data type, giới hạn DTS và công cụ kiểm chứng khác nhau. Không thử cutover, stop DTS, thay DNS hay cấu hình writer production khi chưa có phê duyệt. ID, tài khoản, region, thời gian, lệnh và tiêu chí nghiệm thu ở đây là mẫu; chỉ được coi là kết quả thật khi có bằng chứng từ môi trường được phép.

## 2. Migration là hai pipeline cùng một trạng thái nghiệp vụ

### 2.1. Vì sao deploy thành công không có nghĩa migration hoàn thành?

Một pipeline CI/CD có thể báo `Deployment Available` vì Pod mới chạy bình thường, nhưng application còn nối đến MySQL nguồn. Ngược lại, DTS có thể báo **full migration completed** trong khi ứng dụng vẫn ghi MySQL cũ và **incremental changes đang tồn đọng**. Chỉ khi **cả ứng dụng lẫn database đang sử dụng đúng nguồn dữ liệu có thẩm quyền** và các invariants nghiệp vụ được kiểm tra, migration mới có thể nghiệm thu.

```mermaid
flowchart LR
  SRC["Code + Git release"] --> CI["CI: build, test, scan"]
  CI --> ACR["ACR immutable image digest"]
  ACR --> CD["ACK/ECS deploy (chưa nhận traffic ghi)"]
  CD --> GATE["Migration release gate"]
  DBSRC["MySQL source"] --> DTS["DTS schema + full + CDC"]
  DTS --> RDS["RDS destination (passive)"]
  RDS --> VERIFY["Data verification + lag health"]
  VERIFY --> GATE
  GATE --> CUT{"Cutover approved?"}
  CUT -->|No| STANDBY["Tiếp tục replication, sửa lỗi"]
  CUT -->|Yes| FENCE["Freeze source writes + drain"]
  FENCE --> SYNC["CDC catch-up + final verify"]
  SYNC --> SWITCH["Switch app config + traffic"]
  SWITCH --> NEW["RDS becomes sole writable authority"]
  NEW --> HYPER["Observe + reconcile + close"]
```

Ở đây **deployment pipeline** bảo đảm version ứng dụng sẵn sàng, còn **data pipeline** bảo đảm database đích đạt điểm khôi phục đủ mới và đúng schema. **Cutover coordinator** (quy trình con người và/hoặc automation có kiểm soát) là phần nối hai pipeline; không để mỗi pipeline tự quyết thời điểm switch.

### 2.2. Ba “nguồn sự thật” phải đồng bộ

| Lớp | Nguồn mong muốn | Nguồn thực tế | Bằng chứng |
| --- | --- | --- | --- |
| **Application** | Git SHA, image digest ACR, profile và endpoint DB dự kiến | Pods/ECS đang chạy version nào, đang nối DB nào | CI release, ARMS traces, app health và connection audit |
| **Database** | Schema version, danh sách bảng, recovery checkpoint | Rows và change events đã áp dụng trên RDS | DTS progress/latency, verification results, SQL business checks |
| **Traffic/writer** | Chỉ một môi trường được phép tạo side effects | ALB/DNS route, queue consumer và transaction thực tế | Traffic logs, write gate, DB audit, broker offsets |

**Nguyên tắc một writer:** trong cutover nguồn → đích một chiều, tại mỗi thời điểm chỉ một database được quyền nhận business writes **cho cùng tập dữ liệu**. Không khởi chạy app cũ và mới cùng ghi hai database độc lập, trừ khi đã thiết kế quy trình đồng bộ hai chiều và giải quyết xung đột riêng, được kiểm thử rõ ràng.

## 3. Chọn chiến lược di chuyển theo RTO/RPO và mức độ thay đổi

### 3.1. Offline và near-zero-downtime migration

| Phương án | Database pipeline | Application pipeline | Ưu điểm | Nhược điểm |
| --- | --- | --- | --- | --- |
| **Offline / maintenance window** | DTS schema + full, nguồn ngừng ghi suốt quá trình | Deploy app mới khi full restore hoàn tất | Đơn giản về ownership và log | Gián đoạn ghi lâu bằng thời gian copy + verify + switch |
| **Full + incremental CDC** | DTS schema + full + incremental, nguồn tiếp tục ghi phần lớn thời gian | App mới chạy thử read-only, cutover khi lag giảm | Hạn chế cửa sổ ngừng ghi | Phải theo dõi log, lag, DDL, checkpoint và kiểm soát switch |
| **Read replica / backup restore** | Clone/restore + replication theo dịch vụ/engine | Tùy chiến lược cutover | Có thể phù hợp một số bài toán | Không phải nguồn nào cũng tương thích; điểm khôi phục và network khác |
| **Refactor từng domain** | Migrate theo database/table/domain được chia ownership | Route dần từng chức năng | Giảm blast radius một lần | Rủi ro distributed transaction, cross-domain join và dual writer |
| **Blue/green app trên cùng DB** | Không nhất thiết migrate dữ liệu | Chỉ chuyển traffic giữa app versions | Thích hợp app release | **Không thay thế** quá trình chuyển database vật lý |

Với hệ thống đang có lưu lượng ghi liên tục, **DTS schema + full + incremental** thường là lựa chọn để giảm downtime; Alibaba Cloud mô tả hướng này là near-zero/zero-downtime theo điều kiện sản phẩm. **Không hứa tuyệt đối “0 giây gián đoạn”** trước khi đo cửa sổ dừng ghi, TCP reconnects, cache invalidation và thời gian kiểm chứng.

### 3.2. Câu hỏi quyết định ban đầu

- **RTO/RPO:** doanh nghiệp cho phép tối đa bao lâu ngừng ghi, và mất bao nhiêu giao dịch?
- **Data volume & change rate:** DB bao nhiêu GB/TB; binlog bao nhiêu GB/giờ; peak write transactions/s?
- **Schema drift:** source có stored procedures, triggers, DEFINER, collation, charset, partition/index và SQL vendor-specific không?
- **Connectivity:** on-prem → Alibaba qua VPN Gateway/Express Connect/Smart Access Gateway hay Internet? RTT và egress có phù hợp?
- **Application compatibility:** JDK, MySQL driver, TLS, transaction isolation, timeout, connection pool và JDBC URL đã thử?
- **Shared data:** một MySQL source còn phục vụ ứng dụng khác không thể cutover cùng lúc?
- **Rollback horizon:** cho phép chuyển trở lại source sau bao lâu và bằng cơ chế đồng bộ nào?
- **Compliance:** resident region, KMS key, account, private network và retention có được phê duyệt?

Khi các câu trả lời chưa rõ, ưu tiên **assessment/rehearsal**, không kích hoạt DTS production để “đo thử” trên dữ liệu quan trọng.

## 4. Inventory, dependency graph và ownership

### 4.1. Dựng bản đồ phụ thuộc thật

```mermaid
flowchart TD
  USER["Client"] --> GATE["DNS / ALB / gateway"]
  GATE --> APPOLD["Ứng dụng cũ on-prem"]
  GATE --> APPNEW["Ứng dụng mới ACK/ECS"]
  APPOLD --> DBOLD["MySQL nguồn — writer trước cutover"]
  APPNEW --> DBNEW["RDS MySQL đích — writer sau cutover"]
  DBOLD --> DTS["DTS full + incremental"]
  DTS --> DBNEW
  APPOLD --> OBJOLD["File/object source"]
  APPNEW --> OSS["OSS target"]
  APPNEW --> Q["Queue + workers"]
  APPOLD --> Q
  APPNEW --> SECRET["RAM/KMS/Secrets"]
  APPNEW --> NET["VPC/SG/DNS"]
  APPNEW --> OBS["ARMS/SLS/CloudMonitor"]
```

**Sơ đồ không ngụ ý** hai application cùng thực hiện writes. Trong giai đoạn thử, app mới chỉ đọc hoặc chạy shadow traffic không có side effects, còn app cũ vẫn là writer. Sau cutover, app cũ phải bị khóa writes và ngừng tiêu thụ event tạo side effects trước khi app mới bắt đầu.

### 4.2. Inventory cấp tài nguyên và dữ liệu

| Phần | Ghi tối thiểu | Người phụ trách |
| --- | --- | --- |
| DB nguồn | Engine/version, size, peak TPS, binlog, PK, schema, backup | DBA |
| RDS đích | Instance/region/edition, storage/quota, charset, backup, read/write endpoint | Cloud DBA |
| DTS | Instance ID, source/destination type, object list, migration stages, latency, alerts | Migration operator |
| App | Git SHA, image digest, schema contract, config vars, deployment revisions | App owner |
| Network | VPC/vSwitch, VPN/Express Connect, SG/whitelist, DNS/TLS, endpoints | Network/SRE |
| Identity | RAM role, DB accounts, DTS privileges, ACK RRSA/Secrets Manager | Security |
| OSS & queue | Object keys, business IDs, event IDs, DLQ, consumer offsets | Data/app owner |
| Traffic | ALB/SLB/DNS, health checks, rate, writes/read routing | SRE |
| Quality | Baseline counts, checksums, sample queries, invariants, acceptance criteria | QA/business owner |
| Recovery | Source backups, RDS backup/PITR, cutover rollback plan | Incident commander |

Không chỉ đếm bảng trong MySQL. Kiểm tra **stored routines, triggers, views, users/grants, scheduled jobs, schema migrations, application queries, foreign-key behavior** và file/object references: đây là các nguồn khác biệt thường chỉ xuất hiện sau khi app đã switch.

### 4.3. Ai được quyền quyết định điều gì?

- **App owner:** compatibility, feature flags, startup health, version promotion và business smoke tests.
- **DBA/data owner:** database schema, DTS permission, lag, verification, checkpoint và ranh giới dữ liệu.
- **Platform/SRE:** ACK/ECS/VPC, ALB/DNS, traffic switch, incident command, rollback.
- **Security:** RAM/DB accounts, TLS, data residency, audit, secret rotation.
- **Release/change manager:** window, approvals, owner trực, thời điểm go/no-go.
- **Business validator:** xác nhận đơn hàng, hóa đơn, thanh toán và event state sau cutover.

**Một quyết định chuyển writer** phải có chữ ký/approval của cả **app và data owner**, vì “DTS healthy” và “app healthy” đều là điều kiện cần nhưng chưa đủ.

## 5. Chuẩn bị schema theo nguyên tắc expand–migrate–contract

### 5.1. Vấn đề khi app mới yêu cầu schema mới

Giả sử ứng dụng cũ dùng `orders.total_amount` (DECIMAL) còn phiên bản mới muốn thêm `orders.currency_code` và đổi logic tính tiền. Nếu deploy app mới trước khi RDS đích có field đó, app khởi động hoặc ghi có thể lỗi. Nếu tự động xóa `total_amount` ngay, ứng dụng cũ không còn tương thích và rollback trở nên khó.

Áp dụng **expand–migrate–contract**:

1. **Expand:** bổ sung cột/bảng/index **tương thích ngược** tại nguồn theo quy trình DDL trước khi mở DTS, hoặc ở một maintenance phase tương thích được phê duyệt. Tránh chỉnh schema trong lúc DTS schema/full migration nếu scenario cấm.
2. **Migrate:** chuyển schema/data và chạy ứng dụng mới phiên bản tương thích cả hai schema hoặc read-only để xác minh.
3. **Switch:** đổi writer từ source sang destination sau khi CDC caught up, validation pass.
4. **Contract:** sau hypercare/rollback horizon, loại field cũ theo migration độc lập, đã có backup và test.

Ví dụ một thay đổi *expand* minh họa (chỉ làm trên DB test/đúng change window):

```sql
-- Chỉ minh họa DDL có kiểm soát; cần đánh giá lock/online DDL
-- và tương thích MySQL/RDS theo schema thực tế.
ALTER TABLE orders
  ADD COLUMN currency_code CHAR(3) NULL;

-- Backfill theo batch nhỏ, idempotent, đã đo tải;
-- không chạy update toàn bảng vô giới hạn trên production.
UPDATE orders
SET currency_code = 'VND'
WHERE order_id BETWEEN 1 AND 10000
  AND currency_code IS NULL;
```

**Không chạy ALTER TABLE vào giữa DTS schema/full migration** chỉ vì PR đã merge. Freeze kế hoạch DDL theo từng giai đoạn. Với online schema tools hoặc triggers, kiểm tra hạn chế của đúng DTS migration scenario; không giả định mọi DDL được incremental migration xử lý an toàn.

### 5.2. Ma trận tương thích ứng dụng/schema

| App version | Schema V1 | Schema V1+expanded | Schema V2 (contracted) |
| --- | --- | --- | --- |
| `order-api-old` | OK | Thường OK nếu DDL backward compatible | Có thể FAIL |
| `order-api-migration` | Cần kiểm tra | OK, hỗ trợ đọc cột null/backfill | Có thể OK |
| `order-api-new` | Có thể FAIL | OK nếu hỗ trợ giá trị chưa backfill | OK |
| Rollback về old version | Có thể | Có thể | Nguy hiểm nếu field cũ đã xóa |

Cần test CRUD/SQL migrations trên **database tương thích source/target**. Đặc biệt xác minh MySQL collation, timezone, sql_mode, default transaction isolation, JSON/ENUM/DECIMAL, foreign keys, auto_increment, index/query plans và SQL permission.

### 5.3. Flyway/Liquibase và DTS không nên cùng sửa schema

Nếu ứng dụng Spring Boot có **Flyway hoặc Liquibase auto-migrate khi startup**, việc deploy nhiều Pod ACK có thể phát động DDL lúc DTS đang copy schema/full data. Thiết kế:

- Có **schema migration owner** trong release pipeline, không cho mọi Pod chạy DDL tự động trong giai đoạn migration.
- Các bước expand DDL được chạy **trước khi cấu hình DTS**, sau khi xác minh workload lock/compatibility.
- Giữ schema ổn định qua schema/full migration; với incremental DDL hãy kiểm tra support/limitations.
- Tại cutover, trước khi bật app mới, kiểm tra **schema version và các required objects**.
- Chạy contract DDL **sau** khi đã hết thời hạn rollback, theo một release riêng.

**DTS chuyển cấu trúc và dữ liệu**, còn công cụ schema migration của ứng dụng quản lý tiến hóa schema theo release. Không để hai bên đồng thời tự động “sửa” cùng một bảng.

## 6. Data Transmission Service: ba giai đoạn và ràng buộc

### 6.1. DTS thực hiện điều gì?

| DTS stage | Đầu vào | Đầu ra | Rủi ro |
| --- | --- | --- | --- |
| **Schema migration** | Tables, views, routines, indexes... theo support | DDL/objects tương thích trên RDS | Chuyển đổi DEFINER/INVOKER, object không được hỗ trợ |
| **Full data migration** | Dữ liệu hiện tại trong tables được chọn | Bản dữ liệu nền ở destination | Tăng read IO source, write IO target, table fragmentation |
| **Incremental data migration** | MySQL binary logs/CDC | DML/DDL được hỗ trợ sau điểm bắt đầu đến gần thời gian thật | Lag, binlog retention, unsupported changes, target conflicts |

**Schema + full mà không incremental:** nếu source tiếp tục ghi trong giai đoạn copy, destination có thể thiếu các thay đổi đó. Vì vậy offline strategy cần **ngừng source writes trước full migration**. **Schema + full + incremental:** source có thể phục vụ writes phần lớn thời gian, nhưng **cutover vẫn phải phối hợp để ngừng writers, đợi CDC catch-up và chuyển ownership**. Xem [hướng dẫn DTS qua kết nối VPN/Express Connect](https://www.alibabacloud.com/help/en/dts/user-guide/migrate-data-from-a-self-managed-mysql-database-connected-over-express-connect-vpn-gateway-or-smart-access-gateway-to-an-apsaradb-rds-for-mysql-instance).

Tài liệu DTS nhấn mạnh **incremental migration chạy liên tục, không tự kết thúc**. Khi RDS đã là writer mới, phải xử lý/terminate task đúng thời điểm và quyền, nếu không một task nguồn → đích bị resume có thể ghi đè dữ liệu mới ở destination. Xem [DTS migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios).

### 6.2. Chuẩn bị MySQL CDC

Các yêu cầu tiêu biểu cho MySQL migration:

- `binlog_format = ROW` và `binlog_row_image = FULL` cho incremental migration theo scenario.
- Duy trì **binlog retention** đủ che phủ thời gian full copy, network incidents và retry; các hướng dẫn MySQL DTS thường yêu cầu **≥ 7 ngày** đối với self-managed source, RDS source có thông số tối thiểu cụ thể theo liên kết. Không lấy 7 ngày làm cấu hình mặc định cho mọi engine.
- Tables cần **PRIMARY KEY hoặc UNIQUE constraint** hợp lệ để tránh duplicate và hỗ trợ verification; bảng không key có nguy cơ bị bỏ qua hoặc kiểm tra không đầy đủ.
- Tính toán throughput theo **binlog toàn source instance**, không chỉ các bảng được chọn, vì DTS có thể phải kéo log của toàn database server.
- DDL có thể gây DTS failure hoặc inconsistency trong schema/full stage; rà soát foreign-key cascades, triggers, routines và online schema change.
- Destination có **available storage > source used space** và buffer cho growth, index/temp tables; kiểm tra editions/versions tương thích.

Ví dụ truy vấn **chỉ đọc** ở nguồn MySQL đã được phép:

```sql
SELECT @@version AS mysql_version;
SELECT @@global.log_bin AS binlog_enabled;
SELECT @@global.binlog_format AS binlog_format;
SELECT @@global.binlog_row_image AS binlog_row_image;

SELECT table_schema, table_name
FROM information_schema.tables
WHERE table_schema = 'orders_db'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;

SELECT table_schema, table_name, constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'orders_db'
  AND constraint_type IN ('PRIMARY KEY','UNIQUE')
ORDER BY table_name, constraint_type;
```

Truy vấn constraints ở trên **không tự chứng minh mọi table đều có key đủ tốt**; phải đối chiếu từng table. Quyền xem server variables/information_schema phụ thuộc account; log position/GTID cần công cụ phù hợp MySQL version và được lưu trong migration evidence.

### 6.3. Những giới hạn không được bỏ qua

- **Views/stored procedures:** cách DTS chuyển security context như `DEFINER → INVOKER` có thể khiến routine cần cấp lại privileges.
- **MySQL users/grants:** **không giả định DTS di chuyển database accounts và user privileges**; quản lý destination users/RAM/Secrets riêng.
- **Floating-point, collation, timezone, charset:** phải kiểm thử row-level/canonical data equality; `utf8mb4` cho Unicode 4 byte, emoji.
- **Foreign-key cascade/trigger:** một số loại thay đổi không được ghi vào binlog như DML trực tiếp và có nguy cơ inconsistency khi DTS kiểm tra constraints.
- **Unsupported DDL/online schema changes:** không thực thi các thao tác này trong migration khi scenario docs cấm.
- **Large transaction/very high binlog volume:** có thể làm incremental lag không bắt kịp, nhất là đường mạng cross-region.
- **Conflicting destination rows:** “ignore precheck” có thể cho full sync bỏ qua row đích, incremental overwrite row đích, gây inconsistency.
- **Rollback sau khi target nhận ghi:** DTS một chiều **không tự tạo đường đồng bộ ngược**.

Giới hạn phải tra theo **đúng cặp nguồn/đích, version/edition và access method**. Một thông số được hỗ trợ cho MySQL không đồng nghĩa hỗ trợ PostgreSQL hoặc SQL Server.

## 7. Network, tài khoản và bảo mật đường migration

### 7.1. Kết nối on-prem vào VPC

Một đường đi hợp lý:

```mermaid
flowchart LR
  DC["On-prem MySQL"] <-->|"VPN Gateway / Express Connect"| VPC["Alibaba Cloud VPC"]
  VPC --> DTS["DTS migration workers"]
  DTS --> RDS["ApsaraDB RDS private endpoint"]
  APP["ACK/ECS in VPC"] --> RDS
  SECRETS["RAM/KMS/Secrets Manager"] -.-> APP
```

Tuỳ kịch bản DTS có thể truy cập source qua **VPN Gateway, Express Connect, Smart Access Gateway hoặc access method khác**. Chọn hướng đáp ứng residency, latency, bandwidth và yêu cầu sản phẩm; **không mở MySQL public cho 0.0.0.0/0** chỉ để kiểm tra kết nối. Nếu phải dùng public endpoint theo hướng dẫn particular scenario, giới hạn IP/port và TLS, ghi exception có thời hạn.

### 7.2. Kiểm tra network và access

| Thành phần | Cần xác minh | Dấu hiệu lỗi |
| --- | --- | --- |
| On-prem network | CIDR không trùng, route/VPN/Express Connect, firewall egress | DTS `ConnectivityTestFailed` |
| Source MySQL | Host:port, bind address, account SELECT/REPLICATION, binlog | Access denied, precheck failed |
| Destination RDS | Region/VPC/vSwitch, read/write endpoint, allowlist, TLS | Connection timed out/refused |
| ACK/ECS app | Endpoint DNS/private access, Security Group, driver TLS | `Communications link failure` |
| DTS workers | IP whitelist, credential scope, task class/quota | Task paused/failed, incremental lag |
| Security | RAM role, Secrets Manager, password rotation, ActionTrail | Thao tác bị từ chối hoặc credentials lộ |

**Không dùng credential DTS làm credential của application.** DTS migration user có quyền đọc/replication ở source và ghi ở destination; ứng dụng có account riêng với quyền CRUD cần thiết, không có quyền sửa schema nếu không phải job migration. Rotation mật khẩu/đổi IP trong lúc DTS chạy có thể làm task mất kết nối; lên lịch với migration owner.

### 7.3. Chặn exfiltration trong giai đoạn song song

Khi source và target cùng tồn tại, dữ liệu nhạy cảm có mặt ở **hai vị trí**. Cần:

- TLS cho kết nối DB nếu endpoint hỗ trợ, mã hóa RDS/backup bằng KMS phù hợp.
- Phân quyền RAM, database roles, whitelist/VPC và lưu credentials bằng secret backend.
- Audit ai tạo DTS task, đổi mapping, xem dữ liệu/verification results, tạo RDS backup và release task.
- Kiểm soát retention và thời điểm **retire source** sau rollback horizon; không xóa source quá sớm.
- Không dùng full dataset chứa PII cho staging test trừ khi có phê duyệt/masking.

## 8. Pipeline database: thiết kế từng phase, checkpoint và gate

### 8.1. Tạo một migration run ID

Mỗi lần chạy (rehearsal và production) phải có một **migration_run_id** ổn định, liên kết vào cả pipeline app, DTS task, dashboard và ticket.

```yaml
# Schema vận hành nội bộ minh họa; KHÔNG phải DTS API.
migration_run_id: MIG-ORDER-2026-11-29
source: self-managed-mysql-orders
target: rds-mysql-orders-ap-southeast-1
source_schema_version: 2026.11.15
target_schema_expected: 2026.11.15
source_writer: order-platform-old
destination_writer: none_before_cutover
dts:
  task_id: <actual-dts-task-id>
  stages: [schema, full, incremental]
  require_precheck_pass: true
application:
  image_digest: <approved-acr-sha256>
  deployment_namespace: order-production
  target_db_profile: rds
  desired_git_revision: <git-sha>
decision:
  cutover_window_utc: <approved-window>
  max_cdc_lag_seconds: 10
  required_consecutive_checks: 3
  write_freeze_timeout_seconds: 300
  rollback_policy: <approved-plan>
```

Ngưỡng **10 giây**, số checks và timeout là **giá trị đào tạo**, không phải cam kết của DTS. Khi muốn RPO thật chặt, cần **replay position/transaction consistency** cùng bằng chứng quiesce writes; metric lag một mình không đủ.

### 8.2. State machine

```mermaid
stateDiagram-v2
  [*] --> ASSESS
  ASSESS --> PREPARED: inventory + compatibility approved
  PREPARED --> PRECHECK: network + accounts + backup ready
  PRECHECK --> SCHEMA_FULL: DTS precheck passed
  SCHEMA_FULL --> CATCHING_UP: full copied, incremental active
  CATCHING_UP --> READY: lag + validation within limits
  READY --> WRITES_FROZEN: release approval + source fenced
  WRITES_FROZEN --> FINAL_VALIDATED: CDC caught up + last checks
  FINAL_VALIDATED --> TARGET_WRITER: stop/release old-direction DTS + switch
  TARGET_WRITER --> HYPERCARE: smoke + reconciliation
  HYPERCARE --> CLOSED: SLO + data signed off
  PRECHECK --> BLOCKED: failure
  SCHEMA_FULL --> BLOCKED: failure
  CATCHING_UP --> BLOCKED: lag/error
  READY --> BLOCKED: no-go
  WRITES_FROZEN --> ABORT_PRE_SWITCH: timeout/failure
  FINAL_VALIDATED --> ABORT_PRE_SWITCH: validation failure
  ABORT_PRE_SWITCH --> CATCHING_UP: old writer restored safely
```

**Chú ý:** các trạng thái là **quy trình nội bộ**, không phải tên status chính thức trong DTS API. Bước dừng/release DTS source→target nên được xác định **trước khi bật target writer**, vì DTS migration task có thể auto-resume sau lỗi và ghi đè dữ liệu mới ở đích nếu tiếp tục hoạt động. Không bấm nút “Finish”/“Release” tùy tiện khi còn cần catch-up.

### 8.3. Data pipeline stage gates

| Gate | Chứng cứ cần có | Nếu fail |
| --- | --- | --- |
| **D0 — Prepared** | Inventory, versions, source backup, RDS capacity, credentials, network | Không tạo migration task |
| **D1 — DTS precheck** | Precheck hoàn tất; cảnh báo được giải thích, không ignore nguy hiểm | Sửa source/destination và chạy lại |
| **D2 — Schema** | Bảng/index/views/routines theo support, permissions, schema version | Chặn full/cutover |
| **D3 — Full data** | Full copy complete, no fatal errors; IO/CPU ổn định | Giảm tải/điều chỉnh class |
| **D4 — CDC healthy** | Incremental running, lag ổn định, binlog còn retention | Giữ source writer; không cutover |
| **D5 — Verification** | DTS verification và app-level checks theo checkpoint, exceptions documented | Điều tra diff |
| **D6 — Final catch-up** | Source writes fenced, in-flight drained, CDC at cutoff position | Tiếp tục freeze hoặc abort |
| **D7 — Target owner** | Old task không thể ghi đè target, app target profile activated | Bật target write có kiểm soát |

## 9. Phối hợp CI/CD của ứng dụng với pipeline DTS

### 9.1. Phân công CI và migration orchestration

**CI build/test:**

- Compile Java 21/Spring Boot, unit & integration tests, database contract tests, SQL compatibility checks.
- Build container image, scan dependency và push ACR bằng digest bất biến.
- Kiểm tra HCL/ROS/Kubernetes manifests/feature flags và data migration plan.
- Tạo deployment PR; **không tự động chạy cutover DB** chỉ vì code merge.

**CD/ACK deploy:**

- Triển khai app version tương thích vào ACK với **write gate đóng** hoặc route chỉ cho phép đọc.
- Thử health, RDS connectivity, schema validation, queries trên target theo test identity.
- Không cho migration runner và mỗi Pod đồng thời chạy Flyway migration.

**DTS pipeline:**

- Precheck, schema/full migration, incremental replication, monitoring và verification.
- Cung cấp task status, checkpoint/lag, warnings và link đến kết quả kiểm tra.

**Coordinator:**

- Chỉ khi app và DB đều đạt gates, nhận phê duyệt rồi freeze/drain/switch.
- Ghi lại **exact target DB endpoint, application release ID, migration task IDs**.
- Có thao tác no-go/abort độc lập với tác vụ deploy.

### 9.2. Pipeline pseudo-YAML có gate rõ ràng

```yaml
# ĐÂY LÀ PSEUDOCODE (không chạy được trên GitHub/GitLab/Alibaba CI).
pipeline: order-platform-migration
stages:
  - code_tests_and_image_build
  - application_schema_contract_tests
  - provision_target_rds_and_network
  - dts_precheck_and_schema_full
  - dts_incremental_and_data_verification
  - deploy_target_application_read_only
  - approval_gate
  - freeze_old_writers
  - wait_for_cdc_cutoff_and_final_verification
  - stop_old_direction_replication
  - promote_target_database_writer
  - switch_routing_and_consumers
  - business_smoke_and_hypercare

gates:
  approval_gate:
    approvals_required: [app-owner, database-owner, sre, security]
  freeze_old_writers:
    required: [api_write_gate_closed, scheduled_jobs_stopped,
               queue_consumers_fenced, inflight_transactions_drained]
  wait_for_cdc_cutoff_and_final_verification:
    required: [incremental_healthy, caught_up_to_cutoff, checks_pass]
  promote_target_database_writer:
    required: [old_dts_write_path_disabled, target_app_config_verified]
on_failure:
  before_target_writes: abort_and_resume_source
  after_target_writes: incident_and_data_reconciliation
```

Mục `on_failure` nhấn mạnh **rollback trước cutover và sau cutover không giống nhau**. Không viết `on_failure: terraform destroy` hoặc `switch_back_source` vô điều kiện.

### 9.3. Không cho pipeline deployment tự quyết source of truth

Cấu hình environment phải là một **migration-controlled release input**:

- `DB_MODE=SOURCE_WRITER` trước cutover.
- `DB_MODE=TARGET_READONLY_TEST` trong canary/verification; test account không ghi business rows.
- `DB_MODE=TARGET_WRITER` chỉ sau khi source bị fence, replication cũ ngừng tác động, các gate pass.
- `DB_MODE=READ_ONLY_DEGRADED` nếu phải duy trì tra cứu trong tình huống khẩn cấp.

Các tên mode trên là **gợi ý thiết kế**, không phải biến có sẵn trong Spring Boot hoặc Alibaba Cloud. Cần một **feature/config service hoặc deployment orchestration** bảo đảm toàn bộ instances nhìn cùng quyết định, có TTL, audit, lock/fencing token và rollback procedure.

## 10. Spring Boot: kết nối RDS và giữ schema tương thích

### 10.1. Cấu hình bằng secrets, không hardcode endpoint/password

Ví dụ `application.yaml` cho bản app **sau cutover**; placeholder `${...}` ở YAML sẽ được chuyển thành cú pháp Spring environment variable khi dùng thực tế:

```yaml
spring:
  datasource:
    url: ${ORDERS_JDBC_URL}
    username: ${ORDERS_DB_USERNAME}
    password: ${ORDERS_DB_PASSWORD}
    hikari:
      maximum-pool-size: 20
      minimum-idle: 4
      connection-timeout: 3000
      validation-timeout: 2000
      idle-timeout: 600000
      max-lifetime: 1800000
  jpa:
    hibernate:
      ddl-auto: validate
    open-in-view: false
  flyway:
    enabled: false  # Giai đoạn migration: DDL owner là pipeline DBA riêng

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  health:
    probes:
      enabled: true
```

**Các giá trị Hikari chỉ là ví dụ**, phải đo theo RDS max connections và tổng số Pods. `ddl-auto: validate` không tạo schema nhưng có thể làm app startup fail nếu schema chưa tương thích — phù hợp làm migration gate trên canary đã kiểm tra. Không expose Actuator ra Internet hoặc dùng database credential trong Git/ConfigMap. Trên ACK, có thể cấp secrets qua KMS Secrets Manager/External Secrets/RRSA integration theo thành phần và quyền hỗ trợ; trên ECS dùng RAM role/STS được phê duyệt.

### 10.2. Java code: write gate có kiểm soát

Ví dụ mô tả một chốt chặn tại tầng nghiệp vụ:

```java
package example.migration;

import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public final class MigrationWriteGate {
    public enum Mode {
        SOURCE_WRITER,
        TARGET_READONLY_TEST,
        TARGET_WRITER,
        READ_ONLY_DEGRADED
    }

    // Trong production phải lấy từ distributed configuration/
    // migration coordinator có audit và refresh semantics.
    private volatile Mode mode = Mode.TARGET_READONLY_TEST;

    public void requireTargetWriteAllowed() {
        if (mode != Mode.TARGET_WRITER) {
            throw new ResponseStatusException(
                HttpStatus.SERVICE_UNAVAILABLE,
                "Writes temporarily unavailable during migration"
            );
        }
    }

    public void updateFromApprovedCoordinator(Mode approvedMode) {
        this.mode = approvedMode;
    }
}
```

**Đây không phải cơ chế fencing hoàn chỉnh.** Một biến `volatile` trong từng Pod không bảo đảm global consistency. Production cần coordinator/lease hoặc một nguồn cấu hình phân tán đã được kiểm thử, và **fence cả database permissions hoặc routing** để ngăn Pod cũ còn sống ghi sai nguồn. Không cho mọi người dùng tự gọi `updateFromApprovedCoordinator` qua HTTP.

**Độ an toàn cần kiểm chứng ở tất cả write paths**, không chỉ `POST /orders`: scheduled jobs, asynchronous consumers, admin scripts, batch imports, migration tools, retry workers, cron và các services khác dùng source DB.

### 10.3. Connection pooling khi switch endpoint

Không chỉ sửa một ConfigMap rồi cho rằng mọi JDBC connections đã chuyển:

1. Cấu hình RDS private endpoint đúng region/VPC, TLS/driver settings và tài khoản mới.
2. Restart/rolling deploy Pods/worker theo kế hoạch để tạo pool mới; quan sát app startup/readiness.
3. Đóng hoặc loại bỏ pool cũ; đợi in-flight transactions hoàn thành hoặc abort đúng cách.
4. Giảm DNS TTL trước maintenance window nếu kiến trúc dùng alias, nhưng **DNS TTL không tự đóng TCP connection đã mở**.
5. Kiểm tra query log/session tags hoặc database identity bằng truy vấn chỉ đọc để biết ứng dụng đang nối **đúng DB**, không chỉ ping thành công.

Ví dụ identity check **chỉ đọc**, chạy trên connection đã xác thực:

```sql
SELECT DATABASE() AS active_schema,
       @@hostname AS database_host,
       @@version AS database_version,
       @@session.transaction_isolation AS isolation_level;
```

Truy vấn `@@session.transaction_isolation` tùy MySQL version; một số phiên bản dùng tên biến khác. Đối chiếu endpoint/instance ID qua console hoặc metadata đã xác thực, không dựa vào hostname đơn thuần để làm bảo đảm chống nhầm môi trường.

## 11. Data verification phải vượt qua row count

### 11.1. DTS verification có giới hạn

Alibaba Cloud DTS cung cấp **schema verification, full data verification và incremental data verification** ở các link được hỗ trợ. Không phải mọi migration topology đều dùng được:

- Bảng không có PK/UNIQUE có thể **không được incremental verification**; bảng lớn thiếu key có thể bị bỏ qua.
- Incremental verification chỉ kiểm tra **những thay đổi thuộc luồng** chứ không tự phát hiện chỉnh sửa thủ công ngoài luồng ở target.
- Một số tính năng như multi-table merging, classic network hoặc trạng thái task completed có giới hạn.
- Verification tiêu thụ tài nguyên đọc của cả source và target; cần chọn thời gian/tốc độ phù hợp.
- Kết quả có thể xuất hiện chậm theo checkpoint; phải quan sát trạng thái job và các inconsistencies.

Vì vậy **“DTS verification PASSED” không thay** các phép kiểm tra schema/SQL nghiệp vụ, integrity cross-system và smoke tests. Xem [giới hạn kiểm tra dữ liệu của DTS](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification).

### 11.2. Kiểm tra dữ liệu theo nhiều lớp

| Lớp kiểm tra | Cách làm | Giới hạn |
| --- | --- | --- |
| **Schema** | Tables/columns/index/FK/constraints, charset, routines, grants | Có thể khác nhau hợp lệ tùy tính năng |
| **Volume** | Row counts, table bytes, min/max IDs, date windows | Counts bằng nhau không chứng minh rows giống nhau |
| **Row-level** | So sánh theo PK và canonical values/hash theo batch | Cần snapshot/checkpoint phù hợp và collation/encoding thống nhất |
| **Referential** | FK và orphan references | Có thể bị ảnh hưởng bởi trigger/cascade |
| **Business** | Số đơn, tổng tiền, trạng thái thanh toán, invoice matches | Cần domain owner |
| **Cross-system** | RDS row ↔ OSS object ↔ event ID/queue offset | Không có một DTS task bao phủ mọi hệ thống |
| **Read path** | Shadow reads A/B trên data giống nhau, diff kết quả | Không được tạo writes/side effects |
| **Post-switch** | New writes, retries, rollback/compensating actions | Phải có testing test tenant hoặc marker |

### 11.3. SQL đối chiếu cơ bản

Chạy trên **cả hai DB** tại các thời điểm/checkpoints tương đương:

```sql
SELECT COUNT(*) AS row_count,
       MIN(order_id) AS min_id,
       MAX(order_id) AS max_id
FROM orders;

SELECT order_status,
       COUNT(*) AS rows_per_status,
       SUM(total_amount) AS amount_per_status
FROM orders
GROUP BY order_status
ORDER BY order_status;

SELECT DATE(created_at) AS day_utc,
       COUNT(*) AS orders_count,
       SUM(total_amount) AS total_amount
FROM orders
WHERE created_at >= '2026-11-01'
  AND created_at < '2026-12-01'
GROUP BY DATE(created_at)
ORDER BY day_utc;
```

**Đây là bộ checks sơ bộ**: query có thể quét nhiều rows và tăng load; tiền tệ/NULL/rounding/timezone cần được xử lý chính xác. Khi source đang ghi và target nhận CDC trễ, counts có thể khác **một cách hợp lý**. Đối chiếu theo **cutoff/checkpoint đã xác định**, không dùng hai truy vấn tại thời điểm bất kỳ rồi báo sai.

### 11.4. Checksum có chứng cứ

Đối với bảng lớn, lấy chunks ổn định theo primary key hoặc timestamp, query dưới cùng điều kiện snapshot/transaction semantics và tạo hash trên **canonical serialization** ngoài DB:

```text
For each stable PK range:
    source_rows = read_source_same_checkpoint(range)
    target_rows = read_target_after_cdc_caught_up(range)
    sort by primary_key
    normalize types, NULL, DECIMAL, timestamp, timezone, collation
    compare row-level canonical hash + record count
    if mismatch:
        record PK range and sample keys, do not leak PII

Verification manifest:
    migration_run_id
    source_checkpoint / cutoff
    target_applied_checkpoint
    schema_version
    table, PK range, count, hash algorithm
    mismatch_count and approved exceptions
```

Hash **không thay tính nhất quán của snapshot**; nếu source/target được đọc ở những snapshot khác nhau thì diff có thể do giao dịch mới. Không dùng `CHECKSUM TABLE` một cách mù quáng trên DB lớn, vì có thể tốn tài nguyên và không phản ánh đúng toàn bộ ý nghĩa nghiệp vụ.

## 12. Shadow traffic, dark launch và rủi ro dual-write

### 12.1. Shadow reads có ích khi nào?

Trước cutover, app mới có thể nhận **bản sao của một số request đọc** hoặc chạy truy vấn kiểm chứng RDS đích, rồi so sánh response với ứng dụng cũ mà **không trả kết quả tới người dùng**.

Điều kiện:

- Target đã hoàn tất full migration, CDC lag đủ thấp.
- Request chỉ đọc, không gây side effects, không thực hiện `SELECT ... FOR UPDATE` hoặc trigger ngoài ý muốn.
- Dữ liệu PII của shadow traffic được bảo vệ bằng TLS, masking và retention phù hợp.
- So sánh có thể bỏ qua các field nondeterministic như request ID/time hiện tại, nhưng không bỏ qua business invariants.
- Queries được giới hạn tốc độ để không làm chậm RDS target và DTS replication.

Shadow test không xác nhận write path, transaction semantics hoặc concurrency under real load; cần thử write sau switch trong **canary cohort được phép**.

### 12.2. Vì sao không bật dual-write đơn giản?

Giả sử order-api gửi `INSERT` tới source rồi tới target. Source commit thành công nhưng target timeout; một retry có thể tạo dữ liệu trùng, thiếu hoặc out-of-order. Application-level dual-write cần distributed transaction/compensation/idempotency, xử lý conflict và monitoring phức tạp.

**Không khuyến nghị dual-write “để an toàn”** như lựa chọn mặc định khi dùng DTS một chiều. DTS đã xử lý replication source → destination trong giai đoạn chuẩn bị, và app nên chỉ có **một authoritative writer**.

Nếu business buộc phải hoạt động đồng thời trên hai DB:

- Chọn **DTS data synchronization** hoặc topology hỗ trợ hai chiều theo đúng cặp source/target và giới hạn.
- Định nghĩa conflict resolution, key allocation, replication loops, DDL ownership và transaction semantics.
- Kiểm thử split-brain, latency và failback riêng.
- Không coi một task DTS **migration** tương đương một pipeline **two-way sync**.

### 12.3. API side effects bên ngoài database

Đơn hàng có thể tạo payment charge, file OSS hoặc event trước/sau DB commit. Trong cutover:

1. Pause/fence **job và queue consumer** thuộc nguồn để không chạy song song với bản mới.
2. Gắn **idempotency key** cho payment/invoice/shipment, lưu ledger; không retry POST external nếu chưa biết outcome.
3. Dùng **transactional outbox** để liên kết DB commit và publish event; kiểm tra outbox rows được copy/caught up.
4. Kiểm tra OSS object keys và versioning/checksum khi chuyển bucket/region, vì DTS chỉ chuyển database objects được chọn.
5. Sau switch, chạy đối soát DB ↔ OSS ↔ queue, xử lý backlog và DLQ.

**DTS không tự di chuyển session state, cache, object files, queue offsets hay credentials.** Đây là phần application migration cần được quản lý riêng.

## 13. Cutover: quy trình một writer, có checkpoint rõ

### 13.1. Kịch bản diễn tập trước khi mở production

Giả sử đã đo rằng full data migration cần khoảng 10 giờ và CDC bắt kịp trong 2 phút khi nguồn dừng writes. **Không tự quyết window 2 phút**: RDS warm-up, DNS/client pool, drains, validation và rollback cũng tốn thời gian. Cutover plan phải đủ thời gian cho các cổng quyết định.

| Cổng | Phụ trách | Go khi |
| --- | --- | --- |
| T-24h | DBA + SRE | Backup test pass; binlog retention, RDS capacity, DTS healthy |
| T-2h | App + QA | App image/digest chuẩn, schema contract, read-only smoke pass |
| T-30m | All owners | DTS lag ổn, verification pass, incident rollback rehearsed |
| T0 | Incident commander | Maintenance/write-gate activated |
| T+? | DBA | Source writes fenced, in-flight drained, CDC caught up to cutoff |
| T+? | DBA + QA | Final verification và target read-only checks pass |
| T+? | SRE + DBA | Old-direction DTS cannot overwrite destination |
| T+? | Release | Destination becomes sole writer, route moved |
| T+? | Business owner | Create/read/update and cross-system invariants pass |
| T+30m+ | SRE | Hypercare SLO stable, no unexpected old writes |

### 13.2. Runbook từng bước

1. **Xác nhận phê duyệt:** incident/change ID, người có quyền stop, timeline, RTO/RPO, rollback budget.
2. **Chốt release:** lock Git SHA, ACR digest, RDS instance ID và DTS task ID; không cho CI thay DB endpoint giữa cutover.
3. **Kiểm tra backup:** backup nguồn có thể restore, RDS backup/PITR theo yêu cầu, credentials KMS hoạt động.
4. **Ngừng schema changes:** freeze Flyway/Liquibase/DDL và batch changes không kiểm soát.
5. **Đóng write gate nguồn:** trả response maintenance/retryable error cho writes mới, giữ reads nếu policy cho phép.
6. **Dừng background side effects:** cron, scheduled jobs, worker ECS, queue consumers, batch import và external integrations; ghi offsets.
7. **Drain in-flight:** đợi transactions đang chạy commit/rollback theo timeout, kiểm tra DB connection sessions và queue publishers.
8. **Chốt cutoff:** ghi timestamp UTC và binlog/GTID checkpoint nếu tooling hỗ trợ; xác nhận **source không còn active writers**.
9. **Đợi DTS catch-up:** incremental healthy và applied position đạt cutoff; đo lag/throughput, không chỉ nhìn “0 sec” một lần.
10. **Final verification:** DTS checks + row/business checks trong phạm vi, so schema/permissions/OSS/queue references.
11. **Go/no-go cuối:** nếu không đạt deadline, **không** bật target writes; có thể mở lại source writes sau khi chắc source vẫn authoritative.
12. **Chặn old-direction DTS tác động RDS đích:** terminate/release task theo hướng dẫn **sau khi confirmed caught-up**, hoặc dùng cơ chế revoke DTS write privileges nếu phù hợp runbook; xác minh task không có khả năng auto-resume ghi đè.
13. **Activate target writer:** đổi DB profile/secret/endpoint, redeploy/refresh pools có kiểm soát, xác minh RDS đúng writer.
14. **Chuyển traffic:** cập nhật ALB/DNS/gateway theo change plan; ưu tiên canary cohort có kiểm soát, không cho old and new cùng ghi.
15. **Bật consumer/worker mới:** theo thứ tự dependencies, fencing old consumers và idempotency validation.
16. **Smoke test:** tạo một đơn thử có marker, đọc lại trên RDS, kiểm tra invoice/OSS và event ID; không chạm thanh toán thật.
17. **Hypercare:** giám sát data errors/5xx/p95, RDS load, connection count, queue lag, old DB unexpected writes và chi phí.
18. **Sign-off:** ghi decision, actual timeline, RPO/RTO, diff exceptions, link evidence và người xác nhận.
19. **Giữ source read-only:** trong rollback horizon đã duyệt, không tự hủy dữ liệu và không cho legacy job ghi trở lại.
20. **Decommission có kế hoạch:** chỉ sau khi đã có backup, DR và audit retention hợp lệ, không để DTS/VM/bandwidth chạy tính phí mãi.

**Tuyệt đối không bật target writer khi task DTS source→target vẫn có thể tự resume và overwrite**, nếu chưa có cơ chế được phê duyệt bảo đảm không có write conflict. Đây là điểm dữ liệu rất quan trọng trong [hướng dẫn DTS MySQL hiện hành](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/migrate-data-from-a-self-managed-mysql-database-to-an-apsaradb-rds-for-mysql-instance).

### 13.3. Đo RTO/RPO và cửa sổ ngừng ghi

```text
T0   Source write gate CLOSED
T1   Last source transaction committed
T2   DTS destination caught up to cutoff
T3   Old-direction DTS cannot write destination
T4   Target write gate OPEN; first new transaction committed
T5   All API/queue/business smoke checks PASS

Write unavailability = T4 - T0
Business recovery time = T5 - incident/start-of-maintenance reference
Observed data loss = source committed events absent from target at cutoff

Có thể near-zero data loss nhưng vẫn có write interruption;
"lag = 0" tức thời không tự chứng minh RPO = 0.
```

Nếu SLO cho phép 5 phút gián đoạn ghi mà việc freeze đã 8 phút và chưa đạt verification, cần dùng stop conditions đã được thống nhất. Không tiếp tục chỉ vì “đã đợi 8 phút rồi”.

## 14. Rollback trước và sau khi database đích đã nhận ghi

### 14.1. Phân biệt ba giai đoạn

| Thời điểm | Source of truth | Cách rollback | Điều cấm |
| --- | --- | --- | --- |
| **Trước freeze** | MySQL nguồn | Hủy release app đích, DTS tiếp tục hoặc dừng theo quy trình | Không làm hỏng nguồn vì thử nghiệm |
| **Sau freeze, trước target writes** | MySQL nguồn (đã ngừng ghi) | Abort cutover, bật lại source writers/consumers nếu an toàn | Không mở writes trên hai DB |
| **Sau target đã có giao dịch mới** | RDS đích | Cần **migrate ngược/reconcile dữ liệu mới** theo kế hoạch hoặc fix-forward | **Không trỏ app về source cũ ngay** vì source không có giao dịch mới |

Một lỗi phổ biến: deployment mới trên ACK hoạt động nhưng gặp bug logic sau 15 phút; nhóm đổi JDBC URL về source MySQL để “rollback”. Nếu RDS đã nhận đơn hàng, **source cũ bị thiếu các đơn** đó. Thao tác này có thể tạo hai lịch sử dữ liệu và vi phạm thanh toán.

### 14.2. Khi nào có thể failback?

Chỉ khi đã:

1. Xác định **dữ liệu nào được ghi vào RDS sau switch**, giữ RDS làm nguồn chuẩn cho tới khi đồng bộ xong.
2. Lập **reverse migration/synchronization** được hỗ trợ giữa đúng source/destination versions/topologies hoặc export/import có integrity.
3. Dừng writes và side effects có kiểm soát, đối chiếu GTID/checkpoints và tất cả business rows.
4. Chứng minh source cũ đã nhận **mọi giao dịch target committed**, không có conflict.
5. Review lại routing/app schema compatibility, idempotency/queue offsets, rồi cutover ngược như một migration mới.

DTS có sản phẩm **data synchronization** và một số topology hỗ trợ **two-way synchronization**, nhưng **không mặc định** migration task ban đầu có thể tự đảo chiều. Phương án **fix-forward** sửa bug app nhưng giữ RDS làm writer mới thường ít nguy cơ hơn khi vấn đề chỉ là application release.

### 14.3. Emergency mode khi target DB gặp sự cố

Có thể chuyển ứng dụng về **READ_ONLY_DEGRADED** để giữ tra cứu và tránh phát sinh giao dịch sai trong khi DBA xử lý RDS. Nếu vấn đề là RDS HA failover trong cùng service, ưu tiên cơ chế HA/RDS endpoint được hỗ trợ, không tự chuyển sang nguồn cũ bị stale.

## 15. Quan sát CDC và sức khỏe hệ thống trong hai môi trường

### 15.1. Những metric phải theo dõi

| Lớp | Metric quan trọng | Cảnh báo/thao tác |
| --- | --- | --- |
| DTS | Task state, schema/full progress, incremental latency, throughput, errors, retry/backlog | Lag tăng liên tục → không cutover, kiểm tra binlog/target IO |
| Source MySQL | Binlog retention, disk, CPU, IO, replication permission, locks, long transactions | Rủi ro log purge / full migration ảnh hưởng app |
| Destination RDS | CPU, memory, IOPS, storage, connection count, slow queries, lock waits | Không nhận app writes nếu near saturation |
| Application | HTTP 5xx, p95/p99, readiness, restart, JDBC pool active/pending | Canary/read smoke/route errors |
| Network | VPN/Express Connect RTT, packet loss, throughput, NAT/SG errors | DTS/source connectivity và cross-region latency |
| Cross-system | OSS object mismatches, outbox backlog, duplicate events, DLQ, payment ledger | Không nghiệm thu chỉ bằng DB row count |
| Security | Failed DB authentication, IAM/RAM denials, KMS access, audit | Không mở public quyền rộng để chữa tạm |
| Cost | DTS instance/runtime, duplicate RDS/ECS/ACK, VPN/egress, logs | Cleanup đúng thời hạn sau hypercare |

**DTS latency** cần được đo theo **window và sự ổn định**. Một giá trị 0 có thể xuất hiện khi không có source writes hoặc measurement lag; kiểm tra replay position, task state và known test transaction để chứng minh pipeline còn sống.

### 15.2. Các điều kiện no-go mẫu

- DTS task **FAILED/PAUSED**, không chắc trạng thái replication.
- Binlog gần purge trước khi task bắt kịp; thiếu retention hoặc source outbound bandwidth.
- CDC lag vượt mục tiêu trong nhiều cửa sổ liên tiếp hoặc chưa biết cutoff position.
- Full/verification có mismatch **chưa được data owner chấp nhận**.
- App version chưa qua compatibility tests, target JDBC/TLS/privileges chưa đạt.
- HikariCP/RDS CPU/IOPS trên ngưỡng hoặc destination quá ít storage.
- Chưa khóa được source writers (API, cron, ECS workers, queue consumers).
- DTS có thể resume và overwrite RDS khi target bắt đầu ghi.
- Không có backup/rollback owner hoặc mất telemetry trong cutover.
- Business read/write reconciliation thất bại với các đối tượng trọng yếu.

Các ngưỡng phải được cấu hình theo tải đo thật. **Tự động hóa no-go** có thể chặn pipeline, nhưng quyết định **go** production vẫn cần người chịu trách nhiệm trong change process.

### 15.3. Dashboard timeline minh họa

```json
{
  "migration_run_id": "MIG-ORDER-2026-11-29",
  "recorded_at_utc": "2026-11-29T10:52:00Z",
  "phase": "CATCHING_UP",
  "dts_task_state": "RUNNING",
  "full_copy_complete": true,
  "cdc_lag_seconds": 4,
  "source_writes_enabled": true,
  "target_writes_enabled": false,
  "schema_check": "PASS",
  "business_checksum": "PENDING_FINAL_CUTOFF",
  "app_git_sha": "example-sha",
  "target_rds_connections": 8,
  "decision": "HOLD"
}
```

Status strings trong JSON là **schema báo cáo nội bộ**, không phải response thực tế của DTS API. Log `migration_run_id` và các reference IDs đã được phép trong SLS/ARMS, không ghi passwords, dữ liệu cá nhân hoặc nội dung hàng.

## 16. Phòng tránh schema/transaction issues khi chạy song song

### 16.1. Chọn thời điểm DDL

Một lịch đề xuất:

| Giai đoạn | Application changes | Database changes |
| --- | --- | --- |
| T-2 tuần | App old + expanded-compatible code | Expand schema, backfill/validate, freeze schema design |
| T-1 tuần | Deploy app new trên staging/read-only | DTS rehearsal schema/full/incremental |
| T-48h | Freeze release candidate | Không chạy DDL nguồn làm hỏng task, kiểm tra binlog |
| T-0 cutover | Write gate, routing and profile switch | Chỉ data catch-up/verification, không DDL |
| T+hypercare | Quan sát app new, bugfix compatible | Data reconciliations và backup |
| T+rollback horizon | Remove old code/feature flag khi đã duyệt | Contract DDL trên RDS theo change riêng |

**Không đồng thời làm một migration dữ liệu lớn và thay đổi engine/major version/schemas sâu** nếu chưa có thời gian rehearsal. Giảm biến số giúp debug dễ hơn. Có thể thực hiện nâng cấp sau khi source→RDS cutover ổn định.

### 16.2. SQL behavior cần test ở app

- MySQL **SQL mode**, collation, timezone, transaction isolation và JDBC driver behavior.
- Precision `DECIMAL`/`FLOAT`; timestamp/timezone; sort/compare Unicode.
- **AUTO_INCREMENT** seed, sequence/key allocation, generated IDs.
- Default values/NOT NULL and triggers, stored procedures và security INVOKER.
- Hibernate mapping/JPA dialect, native SQL, batch insert, lock behavior.
- Charset `utf8mb4` khi có Unicode 4 byte.
- Read/write timeouts và DNS/certificates; **RDS account grants**.
- Long transactions; streaming cursors/pagination và query performance.

Chạy **integration tests đối với RDS staging** hoặc clone cùng engine/config, không chỉ H2 in-memory test vì behavior có thể khác.

### 16.3. Kế hoạch xử lý dữ liệu bị sai lệch

Khi verification báo mismatch:

1. Xác định table/PK range và loại khác nhau: missing row, extra row, field mismatch, schema mismatch.
2. Kiểm tra **đã cùng checkpoint chưa** và source còn writes không.
3. Đọc DTS warnings/conflicting tables, key constraints, DDL history và binlog retention.
4. Phân biệt data migration error với application writing accidentally to target.
5. Chọn **resync được hỗ trợ** hoặc reconcile theo batch có audit, tránh update thủ công không kiểm soát.
6. Chạy lại verification, ghi evidence và chờ owner phê duyệt.

Không xóa destination tables/restart full migration tùy tiện khi còn khả năng RDS đã nhận writes mới.

## 17. Cost, capacity và bài toán hai hệ thống cùng tồn tại

### 17.1. Những khoản phí xuất hiện tạm thời

Trong nhiều ngày/tuần, bạn có thể cùng lúc trả:

- MySQL on-prem/old-cloud/ECS source.
- RDS MySQL destination, storage, backup, replica/HA.
- DTS task, nhất là **incremental data migration**/verification theo billing method.
- VPN Gateway/Express Connect/Smart Access Gateway và Internet/network egress.
- ACK cluster/nodes, ECS workers, ALB/NAT/EIP, ACR storage.
- OSS copy/replication, SLS/ARMS metrics và log retention.
- Staging/rehearsal instances, load tests và chi phí nhân công/on-call.

Theo tài liệu DTS MySQL, một số scenario tính phí chủ yếu cho **incremental migration và data verification**, trong khi schema/full stage có thể không tính phí task riêng theo điều kiện; **không coi đây là chính sách giá chung cho mọi DTS link/edition/region**. Luôn kiểm tra product billing với hợp đồng thực tế.

### 17.2. Dự báo thời gian full copy và backlog

```text
effective_copy_MiB_per_sec =
  min(source_read_rate, network_throughput,
      target_write_rate, DTS_task_capacity)

estimated_full_copy_hours ≈
  source_data_MiB / effective_copy_MiB_per_sec / 3600

incremental_backlog_growth_per_hour ≈
  source_change_bytes_per_hour
  - target_apply_bytes_per_hour
# Nếu growth > 0 trong thời gian dài: CDC không bắt kịp.

cutover_time_budget =
  write_freeze_and_drain
  + cdc_catchup
  + final_verification
  + switch_and_pool_refresh
  + business_smoke_checks
  + contingency
```

Ví dụ 500 GiB dữ liệu ở **thông lượng hiệu dụng 40 MiB/s giả định** cần khoảng `500×1024/(40×3600) ≈ 3,56 giờ` lý thuyết, **chưa gồm schema, locks, index/write amplification, retry và độ biến thiên**. Cần lấy kết quả rehearsal làm đầu vào. Nếu binlog source tăng 20 GB/giờ và DTS chỉ apply tương đương 15 GB/giờ, backlog tiếp tục phình, dù full copy đã hoàn tất.

### 17.3. TCO của migration

```text
migration_TCO =
    overlapping_source_and_target_runtime
  + DTS_task_and_data_verification
  + network_connectivity_and_transfer
  + backup_DR_and_rehearsal_storage
  + release_and_database_engineering_time
  + cutover_window_business_impact
  + rollback_contingency
  + eventual_source_decommission
```

Đặt **budget alerts và thời hạn cleanup**, nhưng **không xóa source backup/DTS logs trước khi hết rollback/audit window**. Cost optimization phải đến sau việc bảo toàn dữ liệu.

## 18. Runbook xử lý lỗi thường gặp

| Dấu hiệu | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| DTS precheck fail binlog format | `STATEMENT`/`MIXED`, row image không FULL | Sửa theo DBA approval, chạy lại precheck |
| DTS source connection timeout | VPN/Express Connect/DTS IP whitelist sai | Kiểm tra route, firewall, TLS, đúng account/region |
| DTS full copy chậm | Source IO/CPU, bandwidth, destination locks/IOPS | Đo source/target load, giảm contention, chọn giờ ít tải |
| DTS incremental lag tăng | Write burst, target saturated, long transaction/log volume | Scale phù hợp, giải quyết bottleneck, không cutover |
| DTS báo conflict ở target | Bảng/row đã tồn tại, precheck bị ignore | Đối chiếu ownership, không overwrite dữ liệu target |
| Unicode/decimal diff | Charset, collation, precision, timezone | Test canonical values, sửa conversion plan |
| App canary lỗi startup | Hibernate validate schema mismatch, secret/driver sai | Không mở writer, sửa schema compat/creds |
| App đang nối nhầm source | Pool connections cũ, DNS TTL, env chưa được cập nhật | Drain, restart/refresh, audit DB identity |
| Cutover mà old workers vẫn ghi | Scheduler/queue consumer chưa fence | Ngừng writers, điều tra diverged rows/events |
| Verification không bao phủ bảng | Thiếu PK/UNIQUE hoặc DTS unsupported link | Bổ sung business checks, ghi coverage gap |
| Lag báo 0 nhưng target thiếu một giao dịch | Không có cutoff/GTID evidence, task paused/stale | Freeze lại, kiểm tra checkpoint & data |
| Sau switch dữ liệu bị DTS ghi đè | Old-direction task resumed | Dừng đường DTS, khóa target, điều tra restore/reconcile |
| Client vẫn dùng source | DNS/TCP pool/old pods/legacy scripts | Kiểm tra traffic, sessions, old source writes |
| API tạo order trùng | Timeout/retry, dual writer hoặc queue replay | Idempotency, dedupe, source-of-truth reconciliation |
| Hóa đơn OSS thiếu | Object migration chưa đồng bộ với DB references | Đối chiếu version IDs, copy lại có checksum |
| RDS QPS tăng cao sau switch | Query plan/index/connection pooling khác | EXPLAIN, slow query, scale/optimize |
| Muốn rollback ngay sang source sau 1 giờ | Destination đã nhận writes mới | Dùng reverse sync được hỗ trợ hoặc fix-forward |
| Chi phí migration không giảm | DTS/old ECS/RDS/network chưa decommission | Review owner, rollback window, cleanup có phê duyệt |

### 18.1. Runbook khi CDC lag không giảm trước cutover

1. Xem DTS task state, errors, source log position và target apply latency.
2. Kiểm tra source binlog retention/size/transaction burst, target CPU/IOPS/locks, mạng và DTS task specification.
3. Xác minh source đang còn nhận writes hay đã freeze, worker nào phát writes.
4. Nếu có writer không được khai báo, **không tự bật target writer**, tìm và fence writer đó.
5. Kiểm tra các DDL/trigger/foreign-key operations đang diễn ra.
6. Nếu không đạt thời hạn, tuyên bố **no-go**, trả source về trạng thái chính thức theo runbook và đặt lịch mới.
7. Lưu evidence, không chạy manual SQL copy ngoài quy trình để “lấp tạm” mà không có checkpoints.

### 18.2. Runbook khi app mới lỗi sau khi nhận writes

1. Ngừng promotion/release mới, xác định RDS hiện đang là authoritative writer.
2. Bật mức degraded hoặc stop offending endpoint/worker, tránh tạo thêm side effects.
3. Kiểm tra app release, RDS queries/schema/permissions, network, queue, OSS.
4. Nếu là application bug, **fix-forward hoặc rollback application version** với schema compatible, **giữ RDS writer**.
5. Nếu buộc phải quay về source, lập **reverse data reconciliation/migration** được phê duyệt, backup target trước.
6. Không mở old source writes khi chưa chuyển hết committed data, ghi kết quả và kiểm tra không có dual writers.

## 19. Quy trình diễn tập trên staging trước production

### 19.1. Lab topology

Chuẩn bị:

- MySQL source **staging** trên VM/ECS riêng có dữ liệu giả, primary keys và binlog.
- RDS MySQL destination staging đúng engine/version, storage/quota đủ.
- Kết nối VPC/VPN theo topology lab, whitelist/TLS đúng.
- DTS task schema/full/incremental với object `orders_db` hoặc subset.
- Spring Boot order-api image trên ACK hoặc ECS staging, với profile source và target, write gate thử nghiệm.
- OSS bucket test, queue/event stub và test client; monitoring ARMS/SLS/CloudMonitor khi có quyền.
- Git repo chứa config release, migration run ID, SQL checks và runbook được review.

**Không chạy lab trên source có data thật** hoặc sử dụng `DELETE/DROP` production để tạo tình huống.

### 19.2. Các bước rehearsal

1. Tạo 1.000–10.000 rows giả lập ở source, ghi business IDs và schema version.
2. Bật đúng binlog settings trên MySQL staging, ghi quyền source/destination và test connectivity.
3. Tạo DTS task: schema + full + incremental, chạy precheck và không ignore error quan trọng.
4. Khi full đang chạy, tiếp tục insert/update vài rows nguồn; chứng minh incremental catch-up sau full.
5. Deploy app trên ACK/ECS staging với **target read-only mode**, kiểm tra schema/query results.
6. So sánh row counts/aggregate và sampled rows theo checkpoint, ghi lag trend.
7. Chạy một giao dịch đọc shadow có marker, chứng minh không phát side effects.
8. Freeze source writes (API/cron/consumer) và drain transactions; lưu cutoff.
9. Chờ DTS apply đến cutoff, chạy final verification và đọc dữ liệu liên kết.
10. **Ngăn DTS task cũ có thể ghi tiếp vào target** theo runbook đã duyệt.
11. Chuyển app staging sang RDS writer, chạy một order thử có idempotency key.
12. Xác minh row được ghi ở RDS mà **source không còn nhận writes mới**.
13. Thử một rollback *chỉ app version* để chứng minh có thể sửa bug mà không trả DB về source.
14. Ghi timestamp, RTO/RPO thực đo, verification coverage, chi phí và cleanup.
15. Khôi phục lab về trạng thái ban đầu/giải phóng tài nguyên thử nghiệm sau evidence retention.

**Chỉ chạy trên môi trường được cho phép**, và không “thử failback” bằng cách kích hoạt cả hai writer. Với rehearsal failback, thiết kế riêng một luồng đồng bộ ngược/reconciliation với data giả và kiểm chứng conflict.

### 19.3. Mẫu bảng kết quả

| Mốc | Giá trị ví dụ | Evidence |
| --- | --- | --- |
| Precheck pass | 09:10 UTC | DTS precheck report |
| Full migration completed | 10:55 UTC | DTS task detail |
| CDC stable under writes | 10:57 UTC, p95 lag 4s | Lag time series |
| Source write freeze | 11:00 UTC | Feature flag + DB audit |
| Last source commit | 11:00:07 UTC | Transaction/audit marker |
| Target caught up | 11:01:10 UTC | Cutoff position + verification |
| Old DTS no longer writes target | 11:02 UTC | Task stopped/released & access check |
| Target first write | 11:04 UTC | App trace + row identity |
| Business smoke pass | 11:07 UTC | QA/finance checks |
| Hypercare started | 11:07 UTC | SLO/dashboard |

Các mốc hoàn toàn **giả lập**. Trong ví dụ, cửa sổ ngừng ghi từ 11:00 đến 11:04 là khoảng **4 phút**, không phải “zero downtime”. Nếu đơn hàng được kiểm tra tới 11:07 thì **business validation** kéo dài hơn cửa sổ ngừng ghi; báo cáo cần công bố cả hai.

## 20. Tiêu chí nghiệm thu và checklist vận hành

### 20.1. Checklist trước cutover

- [ ] Source/target account, region, versions, VPC/network, IAM/DB users và credentials được xác minh.
- [ ] Source backups restore được; RDS backup/PITR và KMS access hoạt động.
- [ ] PK/UNIQUE coverage, binlog ROW/FULL và retention phù hợp scenario.
- [ ] Schema plan expand–migrate–contract; Flyway/Liquibase/DDL ownership rõ.
- [ ] DTS precheck/schema/full/incremental/verification có kết quả và người review.
- [ ] App release image digest đã pin; integration tests với RDS đích pass.
- [ ] Read-only shadow test, target load/performance và Unicode/timezone checks pass.
- [ ] Source writers inventory đầy đủ (API, cron, worker, consumer, scripts).
- [ ] Stop conditions/cutover window/on-call/rollback plan được duyệt.
- [ ] Old-direction DTS task termination step và quyền được định nghĩa.
- [ ] Có dashboards DTS lag, RDS health, app SLO và business reconciliation.

### 20.2. Checklist trong và sau cutover

- [ ] Source write gate đóng, transactions drained, background workers/consumers fenced.
- [ ] Đã lưu cutoff position/time, không có unexpected source writes.
- [ ] DTS caught up to cutoff và final data verification pass.
- [ ] Old-direction DTS không thể overwrite target sau khi target bắt đầu ghi.
- [ ] App/worker connections thật trỏ tới RDS, không có pool cũ dùng source.
- [ ] Chỉ RDS destination được nhận writes cho cùng dữ liệu.
- [ ] Smoke tests CRUD/OSS/queue/idempotency pass, business owner sign-off.
- [ ] 5xx/p95/RDS CPU/IOPS/connection pool trong ngưỡng, alert routing đúng.
- [ ] Nếu rollback app version, schema vẫn backward compatible và DB writer không đổi.
- [ ] Giữ source backup/read-only theo rollback horizon; không prematurely decommission.
- [ ] DTS/duplicate infra/cost được dọn theo approval sau hypercare.
- [ ] Lưu runbook, timeline, actual RTO/RPO, mismatches và postmortem action items.

### 20.3. Thế nào là hoàn thành?

**Hoàn thành về kỹ thuật** khi tất cả write paths của ứng dụng và workers hoạt động với **đúng RDS destination**; source không còn nhận business writes; DTS task nguồn→đích không còn khả năng gây conflict; schema/data/business checks đạt; hệ thống đạt SLO theo cửa sổ hypercare.

**Hoàn thành về vận hành** khi có dữ liệu/backup và failback plan hợp lý cho giai đoạn mới, on-call biết xử lý lỗi RDS/ACK/VPC, audit đúng, chi phí hai môi trường được quản lý, và source được retire theo retention policy thay vì xóa ngay.

**Không đạt** nếu chỉ có `kubectl rollout status=success` hoặc DTS `FULL_COMPLETED` mà chưa chứng minh authoritative writer, final CDC checkpoint và business invariants.

## 21. Câu hỏi ôn tập

1. Vì sao DTS full migration completed chưa đủ để chuyển ứng dụng đang ghi sang RDS?
2. Khác nhau giữa **schema + full** và **schema + full + incremental** về downtime và dữ liệu mới là gì?
3. Vì sao cần `binlog_format=ROW` và `binlog_row_image=FULL` trong MySQL DTS incremental theo scenario?
4. Nếu có một bảng lớn không có PK, rủi ro migration và data verification nào xuất hiện?
5. Vì sao deploy Spring Boot trước khi schema migration hoàn tất có thể khiến app fail startup?
6. Phương pháp expand–migrate–contract hỗ trợ rollback app như thế nào?
7. Hai Pod ACK có pool cũ/new khác nhau có thể dẫn đến split-brain ra sao?
8. Tại sao “CDC lag = 0” một lần không phải bằng chứng mọi source commit đã có ở target?
9. Khi nào phải dừng DTS nguồn→đích so với thời điểm bật RDS target writer?
10. Vì sao không bật application dual-write đơn giản thay cho CDC?
11. RDS rows đã khớp nhưng OSS invoice object thiếu: migration có hoàn thành không?
12. Sau khi target đã nhận writes, vì sao đổi endpoint về source ngay không phải rollback an toàn?
13. Những dấu hiệu nào buộc phải tuyên bố no-go dù gần hết change window?
14. DTS migration và DTS data synchronization khác nhau ở mục tiêu và khả năng quản lý đồng bộ?
15. Làm thế nào tính **observed write unavailability** và **business RTO** riêng?
16. Những khoản TCO nào xuất hiện do phải duy trì source và target đồng thời?

## 22. Tài liệu tham khảo chính thức

- [Alibaba Cloud DTS — Migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios): schema/full/incremental, loại database và giới hạn các kết nối.
- [Alibaba Cloud RDS — Migrate self-managed MySQL to RDS MySQL](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/migrate-data-from-a-self-managed-mysql-database-to-an-apsaradb-rds-for-mysql-instance): phương án, binlog, DTS precheck, verification và cutover.
- [Alibaba Cloud DTS — MySQL through Express Connect/VPN/SAG](https://www.alibabacloud.com/help/en/dts/user-guide/migrate-data-from-a-self-managed-mysql-database-connected-over-express-connect-vpn-gateway-or-smart-access-gateway-to-an-apsaradb-rds-for-mysql-instance): private connectivity và chọn migration stages.
- [Alibaba Cloud DTS — MySQL migration precautions](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-migrating-data-from-a-mysql-database): binlog retention, PK, DDL, supported operations.
- [Alibaba Cloud DTS — Configure data migration task (new console)](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-migration-task-using-the-new-dts-console): connectivity, selection, precheck, instance class.
- [Alibaba Cloud DTS — Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification): schema/full/incremental verification, limitations và performance considerations.
- [Alibaba Cloud DTS — View data verification details](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details): kết quả và trạng thái inconsistencies theo checkpoint.
- [Alibaba Cloud DMS — Migration solutions](https://www.alibabacloud.com/help/en/dms/overview-of-data-migration-solutions): lựa chọn chiến lược di chuyển dữ liệu.
- [Alibaba Cloud DTS — Data migration issues FAQ](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues): conflict handling, existing destination rows, migration failures.
- [Alibaba Cloud DTS — Migration billing overview](https://www.alibabacloud.com/help/en/dts/product-overview/billing-overview): kiểm tra phí theo scenario/region.
- [ApsaraDB RDS for MySQL — Connection and security](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/user-guide/connect-to-an-apsaradb-rds-for-mysql-instance): VPC endpoint, whitelist, SSL và database account.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): environment variables, profiles và bảo mật config.
- [Flyway — Migrations](https://documentation.red-gate.com/fd/migrations-184127470.html): schema versioning và kiểm soát thời điểm áp dụng migration.
- [Alibaba Cloud — CloudMonitor](https://www.alibabacloud.com/help/en/cms/product-overview/what-is-cloudmonitor): metrics/alerts cho ECS, RDS, network và các thành phần cloud.

*Bài học biên soạn cho module `CLOUD_PROVIDERS_ALIBABA`, tham khảo tài liệu đến **29/11/2026**. Khi triển khai production phải đối chiếu cụ thể engine/version, DTS link/edition, region/account/network access method, phí thực tế, CDC/DDL limitations, quyền và quy trình rollback. Đây là bước viết nội dung kiến thức; Content QA học thuật và kiểm thử triển khai độc lập là những bước riêng.*

