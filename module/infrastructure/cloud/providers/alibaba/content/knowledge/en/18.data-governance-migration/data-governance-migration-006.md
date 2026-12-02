# Cutover database và phương án rollback dữ liệu trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **migration**, **synchronization**, **cutover**, **rollback**, **roll-forward**, **restore từ backup** và **disaster recovery** trong hệ thống dữ liệu.
2. Chọn giữa **offline migration** và **full + incremental migration** bằng **Data Transmission Service (DTS)**, đặt mục tiêu **RTO/RPO** và giới hạn gián đoạn ghi thực tế.
3. Thiết kế luồng **nguồn → đích** cùng **reverse migration** để có đường quay về sau khi ứng dụng đã tạo dữ liệu mới trên đích.
4. Áp dụng nguyên tắc **single-writer, write freeze, quiesce/drain, fencing**, xác minh replication lag, session đang ghi và điểm chuyển trách nhiệm trước khi thay endpoint.
5. Lập bảng kiểm tra **schema/data/permissions/constraints**, đối soát rows, tổng tiền và transaction ID, sử dụng **DTS Data Verification** đúng giới hạn.
6. Triển khai kế hoạch chuyển Spring Boot trên **ECS/ACK** sang RDS mới: secrets, JDBC/HikariCP, DNS, cache, background jobs, outbox, queue consumers và retry/idempotency.
7. Phân loại lỗi để chọn **rollback trước ghi**, **rollback sau ghi có reverse sync**, **roll-forward**, hoặc **PITR/restore** mà không ghi đè các giao dịch hợp lệ.
8. Tạo runbook có **go/no-go gates, người chịu trách nhiệm, giám sát, tiêu chí dừng, mốc thời gian, chi phí và checklist cleanup**.

## 1. Bối cảnh: chuyển database là chuyển quyền ghi, không chỉ đổi URL

Một ứng dụng thương mại điện tử thuộc module **CLOUD_PROVIDERS_ALIBABA** có API Spring Boot trên ECS hoặc ACK, RDS MySQL lưu đơn hàng, Tair/Redis cache catalog, OSS giữ ảnh, ALB làm điểm truy cập và EventBridge/Kafka/RocketMQ tiếp nhận sự kiện. Doanh nghiệp muốn chuyển một **MySQL tự quản trên ECS** sang **ApsaraDB RDS for MySQL**, hoặc chuyển RDS cũ sang RDS phiên bản/Region khác.

Vấn đề không phải chỉ copy hàng triệu rows và đổi chuỗi **jdbc:mysql://...**. Khi chạy thật, còn có:

- Transactions và connections đang dở trong thời điểm đổi đường ghi.
- Background jobs, cron, queue consumers, payment webhooks vẫn gọi DB cũ.
- Cache và read-only replicas mang giá trị cũ.
- Hai database có thể chênh nhau do replication delay hoặc thay đổi ngoài luồng.
- Một request có thể đã COMMIT nhưng app bị timeout khi đổi connection.
- Nếu đã nhận đơn hàng mới ở đích, **quay về nguồn cũ mà không đồng bộ ngược sẽ làm mất đơn hàng mới**.

Do đó phải coi cutover là việc **chuyển quyền làm nguồn dữ liệu ghi chính thức** qua một ranh giới được quan sát và có khả năng quay lại.

~~~mermaid
flowchart LR
    USER["User / API clients"] --> LB["ALB + Spring Boot API"]
    LB -->|"Trước cutover: chỉ ghi nguồn"| SRC["DB nguồn: ECS MySQL"]
    SRC -->|"DTS schema + full + incremental"| DEST["DB đích: RDS MySQL"]
    LB -. "Sau cutover: chỉ ghi đích" .-> DEST
    DEST -. "DTS reverse incremental sau cutover" .-> SRC
    SRC --> BACKUP["Source backup / binlog"]
    DEST --> DESTBACKUP["Destination RDS backup / PITR"]
~~~

**Sơ đồ chỉ minh họa.** Khi nguồn và đích đã có nhiều dữ liệu hoặc khác hệ quản trị, cách cấu hình DTS, reverse migration và data verification có thể khác. Không mặc định mọi cặp database hỗ trợ incremental hai chiều hay schema mapping tương thích.

### 1.1. Các thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa | Sai lầm dễ gặp |
| --- | --- | --- |
| **Data migration** | Sao chép schema và dữ liệu từ A sang B | Tưởng snapshot copy tự bắt các writes phát sinh |
| **Incremental migration/CDC** | Áp dụng changes sau full copy qua binlog/WAL tương ứng | Tưởng lag=0 một lần là toàn hệ đã chốt |
| **Cutover** | Chuyển luồng ứng dụng/đường ghi từ A sang B | Chỉ đổi hostname mà quên queues/workers |
| **Rollback ứng dụng** | Đổi lại code/config/traffic | Không đồng nghĩa rollback dữ liệu |
| **Data rollback** | Quay trạng thái/chủ sở hữu dữ liệu về mốc phù hợp | Khôi phục backup cũ rồi làm mất writes mới |
| **Reverse migration** | Đồng bộ thay đổi ở B về A sau cutover | Để A và B cùng nhận writes ứng dụng |
| **Roll-forward** | Sửa tại B để tiếp tục chạy B | Luôn phải quay A dù B đã ghi dữ liệu |
| **Restore/PITR** | Phục hồi bản DB ở thời điểm trước lỗi logic | Tưởng bản HA standby lưu dữ liệu trước DELETE |
| **RTO** | Khoảng thời gian gián đoạn tối đa được chấp nhận | Chỉ đo DTS task duration |
| **RPO** | Khoảng dữ liệu có thể mất tính theo thời gian | Mặc định bằng 0 khi DTS báo lag thấp |

### 1.2. Trạng thái trước và sau khi chuyển

~~~mermaid
stateDiagram-v2
    [*] --> SOURCE_ACTIVE
    SOURCE_ACTIVE: App writes Source\nDTS Source to Destination
    SOURCE_ACTIVE --> WRITE_FROZEN: Gate approve + freeze writes
    WRITE_FROZEN: No new app writes\nDrain old transactions
    WRITE_FROZEN --> SOURCE_ACTIVE: Abort trước cutover
    WRITE_FROZEN --> REVERSE_READY: Forward caught up + paused\nReverse sync Running
    REVERSE_READY --> DEST_ACTIVE: Change config + resume writes to Destination
    DEST_ACTIVE: Destination sole app writer\nReverse Destination to Source
    DEST_ACTIVE --> ROLLBACK_FREEZE: New destination fails validation
    ROLLBACK_FREEZE --> SOURCE_ACTIVE: Drain + reverse catch-up\nSwitch app back
    DEST_ACTIVE --> FINALIZED: Observation period passes
    FINALIZED: Destination permanent source of truth\nRetire reverse sync deliberately
~~~

Điều kiện xuyên suốt: **chỉ một database nhận writes từ ứng dụng tại một thời điểm**. Trong giai đoạn reverse sync, **DTS được phép ghi kỹ thuật vào nguồn cũ**, nhưng các business writers cũ vẫn phải bị chặn. Không nhầm “nguồn cũ có writes từ replication” với việc cho phép hai app cùng ghi hai nơi.

## 2. Chọn chiến lược di chuyển theo downtime và rủi ro

### 2.1. Offline migration: đơn giản nhưng downtime theo kích thước dữ liệu

~~~text
Stop application writes
  → Backup/export/copy schema + all data
  → Validate data
  → Change database endpoint
  → Start application writes on destination
~~~

Thích hợp khi database nhỏ, ứng dụng có bảo trì rõ và downtime cho phép (ví dụ lab hoặc hệ thống nội bộ). Nếu **chỉ chọn schema + full data migration trong DTS**, yêu cầu **không ghi thêm vào nguồn trong thời gian copy**, vì DTS không theo dõi changes xảy ra sau snapshot để giữ đích đồng bộ.

### 2.2. Online-assisted: full + incremental và một khoảng ngừng ghi ngắn

~~~text
App writes Source                 Source → Destination: schema/full
App continues writing Source      Source → Destination: incremental CDC
                                   ↓ replication lag thấp
Freeze/stop ALL app writes        Drain transactions; lag becomes 0
Pause forward DTS                 No app writes anywhere
Start reverse DTS                 Destination → Source incremental
Switch app endpoint               App starts writing Destination only
Observe/validate                 Reverse keeps Source recoverable
~~~

Phương án này giảm **thời gian ngừng ghi** vì copy hàng giờ/ngày có thể diễn ra trước cutover. Nhưng vẫn có **cutover window** cho drain, final catch-up, validation, reverse setup, endpoint switch và app warmup.

**Không gọi đây là zero-downtime mặc định.** Theo tài liệu DTS **Switch workloads (2026)**, quy trình chuẩn vẫn yêu cầu tạm ngừng application writes. Với ứng dụng phải 24/7 ghi liên tục, cần kiến trúc dual-write có conflict resolution, queue-first/inbox/outbox và distributed consistency được thiết kế riêng; DTS migration mặc định không cung cấp phép màu đó.

### 2.3. Bảng so sánh

| Tiêu chí | Offline full-only | DTS full + incremental | Dual-write hai app writers |
| --- | --- | --- | --- |
| Thời gian dừng ghi | Phụ thuộc copy + kiểm tra | Chủ yếu drain + catch-up + đổi endpoint | Có thể ít, nhưng cực phức tạp |
| Độ khó | Thấp–trung bình | Trung bình–cao | Rất cao |
| Chi phí | RDS/source, migration window | DTS incremental, reverse, verification, storage | Nhiều cơ chế consistency và vận hành |
| Điểm rủi ro | Dữ liệu phát sinh khi đang copy | Lag, writes lén, reverse not ready | Race/conflicts và double side effects |
| Rollback trước ghi trên đích | Đơn giản | Tương đối đơn giản | Khó |
| Rollback sau ghi trên đích | Cần copy ngược dữ liệu mới | Reverse incremental có kế hoạch | Xử lý conflict, ownership phức tạp |
| Phù hợp | Lab, bảo trì dài | Migration production điển hình | Chỉ khi có năng lực ứng dụng phân tán |

### 2.4. Cửa sổ cutover và SLO

Phân biệt:

\[
T_{\mathrm{cutover}}
 \approx T_{\mathrm{drain}}+
T_{\mathrm{catchup}}+
T_{\mathrm{reverse\_setup}}+
T_{\mathrm{switch}}+
T_{\mathrm{smoke}}.
\]

Đây là **mô hình lập kế hoạch**, không phải một công thức bảo đảm. Trong thực tế có thể chuẩn bị phần lớn reverse task trước giờ chuyển theo điều kiện sản phẩm, nhưng phải kiểm tra task chạy đúng offset và **không có hai chiều ghi xung đột**.

Ví dụ RTO mục tiêu **10 phút**: doanh nghiệp phải chọn lúc ít traffic, có một feature flag **write-maintenance mode**, chuẩn bị DB đích và secrets, test Hikari reconnect, đồng thời có tiêu chí **no-go** nếu DTS lag không ổn định. Không đo chỉ từ lúc bấm Switch tới lúc RDS báo Running.

## 3. Vai trò của DTS, DMS và RDS trong cutover

### 3.1. Data Transmission Service (DTS)

Alibaba Cloud DTS cung cấp các loại nhiệm vụ:

| Nhóm nhiệm vụ | Công dụng | Quan hệ với cutover |
| --- | --- | --- |
| **Schema Migration** | Chuyển định nghĩa tables/views/indexes/triggers theo khả năng từng engine | Chuẩn bị cấu trúc đích |
| **Full Data Migration** | Chuyển dữ liệu đã tồn tại | Seed toàn bộ dữ liệu |
| **Incremental Data Migration** | Chuyển các changes qua log sau giai đoạn full | Giữ đích bắt kịp nguồn khi nguồn còn nhận writes |
| **Data Synchronization** | Đồng bộ liên tục, có hỗ trợ hai chiều theo cặp nguồn–đích | Trường hợp vận hành sync lâu dài |
| **Data Verification** | Kiểm tra schema, full rows/fields, incremental changes | Gate chứng minh dữ liệu đúng |
| **Change Tracking** | Thu thập dữ liệu thay đổi để downstream xử lý | Hỗ trợ event pipeline, không tự thay cutover task |

**Migration** và **synchronization** là hai kiểu task khác nhau, không tự chuyển đổi qua lại. Trong bài này ưu tiên **DTS Data Migration** cho MySQL-to-MySQL vì tài liệu **Workload switchover procedure (2026)** có luồng rõ ràng: **pause forward migration → tạo reverse incremental migration → switch workloads**.

### 3.2. DMS không phải chức năng cutover tự động

**Data Management (DMS)** hỗ trợ quản lý schema, SQL changes, permission, data change tickets, audit và một số khả năng rollback SQL. DMS có thể dùng để:

- Phê duyệt DDL hoặc DML có rủi ro trong quá trình chuẩn bị.
- Tạo ticket thay đổi cấu hình/data dưới sự kiểm soát.
- Tra lịch sử thay đổi qua **Data Tracking** khi MySQL binlog còn.
- Sinh hoặc quản lý **rollback ticket** cho data change phù hợp.

**Rollback ticket của DMS** và **reverse migration của DTS** giải quyết hai vấn đề khác nhau: ticket sửa tập SQL/rows cụ thể; reverse DTS giúp **chuyển các thay đổi sau cutover từ DB mới về DB cũ** trong phạm vi và điều kiện task.

### 3.3. RDS backup/PITR là lớp bảo vệ độc lập

Đối với RDS MySQL, backup dữ liệu + log backup có thể phục hồi về **instance mới** hoặc mốc thời gian theo khả năng hiện hành. Backup hữu ích khi:

- Schema/data bị sửa sai và thay đổi đó đã được DTS replicate sang cả hai.
- Migration task bị hỏng, reverse lag quá lớn hoặc không thể áp dụng.
- Cần khôi phục một snapshot để forensic/reconciliation.

**PITR không phải lựa chọn mặc định để “quay lại DB cũ”** sau khi DB đích đã có hàng nghìn đơn hàng mới. Nếu khôi phục mốc cũ mà bỏ qua writes mới, dữ liệu hợp lệ sẽ mất. Phải chọn phục hồi có đối soát, merge hoặc compensation.

### 3.4. Các kiến trúc thường gặp

~~~mermaid
flowchart TB
    subgraph REGION["Alibaba Cloud Region"]
      APP["ALB + ECS/ACK Spring Boot"]
      OLD["Self-managed MySQL/ECS hoặc RDS cũ"]
      NEW["RDS MySQL mới"]
      DTS["DTS Migration Task"]
      VERIFY["DTS Data Verification"]
      APP -->|"Trước"| OLD
      OLD --> DTS
      DTS --> NEW
      VERIFY -. "Compare" .-> OLD
      VERIFY -. "Compare" .-> NEW
    end
    APP -. "Sau Cutover" .-> NEW
    NEW -. "Reverse DTS, incremental" .-> OLD
    NEW --> BAK["RDS Backup / PITR"]
~~~

Với **cross-account/cross-Region/self-managed/on-prem** phải xác minh supported database links, network access methods, RAM cross-account trust, log retention và phí truyền dữ liệu trước khi áp dụng.

## 4. Preflight: kiểm kê phụ thuộc trước khi copy dữ liệu

### 4.1. Inventory các đường đọc/ghi

Nhiều lần cutover thất bại vì team chỉ đổi cấu hình **orders-api** mà bỏ qua **invoice-worker** hoặc **cron reconciliation** vẫn ghi DB cũ.

| Thành phần | Đọc DB | Ghi DB | Cần thay/khóa gì khi cutover? |
| --- | --- | --- | --- |
| Spring Boot orders-api ECS/ACK | Có | Có | Secret/endpoint, Hikari pool, readiness |
| Payment webhook service | Có | Có | Ngừng nhận hoặc enqueue an toàn |
| Invoice/outbox worker | Có | Có | Pause/finish pending jobs, tránh double execute |
| Scheduler/CronJob | Có | Có | Freeze, đánh dấu epoch |
| Kafka/RocketMQ consumers | Có | Có | Pause consumption, quan sát offsets/DLQ |
| Admin console/DMS jobs | Có | Có | Change freeze, disable DDL/DML ngoại lệ |
| BI/report readers | Có | Không | Chuyển read-only endpoints sau khi kiểm tra |
| Cache Tair | Tùy | Tùy | Invalidate/version namespace, không coi cache là truth |
| Search index/ES sink | Có | Có | Rebuild/reconcile index khi cần |
| DTS source→destination | Có | Ghi đích | Hoàn tất và pause đúng thời điểm |
| DTS reverse destination→source | Có | Ghi nguồn | Chỉ bắt đầu khi cutover sequence cho phép |

**Mỗi writer cần một chủ sở hữu và cách chặn có thể kiểm chứng.** “Đã tắt traffic trên ALB” **không chặn** background workers, on-prem scripts, DB scheduled events hoặc người vận hành gõ SQL.

### 4.2. Phụ thuộc không nằm trong database

- **OSS**: media/object key references, metadata và lifecycle không nằm toàn bộ trong MySQL.
- **Tair/Redis**: session/cache namespace có thể chứa dữ liệu từ DB cũ.
- **Kafka/RocketMQ/EventBridge**: message backlog và consumer offsets có thể xử lý trễ sau cutover.
- **Function Compute/SAE/ACK**: các functions/container jobs ngoài cụm API có connection riêng.
- **KMS/Secrets Manager**: rotation và secret injection của endpoint mới.
- **PrivateLink/VPC/Security Groups**: app pods phải đi tới RDS đích qua private endpoint.
- **CloudMonitor/SLS/ARMS**: log và traces cần gắn database role/epoch để đối soát.
- **Data pipelines**: DTS CDC khác với các Flink/MaxCompute analytics sinks có replication lag riêng.

Đổi DB instance có thể làm **RDS read-only replicas, Database Proxy, triggers, scheduled events, stored procedures, SQL modes, collations, users, grants, extensions** hoạt động khác. Phải kiểm kê từng đối tượng thay vì nghĩ schema tables là toàn bộ hạ tầng.

## 5. Điều kiện kỹ thuật MySQL trước khi dùng DTS

### 5.1. Bảng preflight nguồn và đích

| Nhóm | Điều kiện cần xác minh | Nếu thiếu |
| --- | --- | --- |
| **Supported link** | MySQL engine/version, source/destination type, Region, access method được DTS hỗ trợ | Chọn luồng khác/đổi version |
| **Primary/unique keys** | Bảng có PK hoặc UNIQUE với key thực sự duy nhất | Full migration chậm, duplicate và verification bị giới hạn |
| **Binary logging** | MySQL nguồn incremental dùng **binlog_format=ROW**, **binlog_row_image=FULL** | DTS precheck fail/không đọc đầy đủ changes |
| **Binlog retention** | RDS MySQL giữ **ít nhất 3 ngày, khuyến nghị 7**; self-managed tối thiểu **7 ngày** theo DTS docs 2026 | Offset bị purge khi job lag/outage |
| **Database accounts** | Tài khoản DTS nguồn có quyền SELECT/replication; đích có schema/data write grants cần thiết | Auth/precheck errors |
| **Network** | Source/target private connectivity, IP whitelists/Security Groups | Test connectivity fail |
| **Schema compatibility** | SQL modes, charset/collation, case rules, timezone, data types, functions | Insert/compare sai |
| **Data quality** | NULL/duplicate, FK references, missing PK, oversized rows, corrupted columns | Copy/check fail |
| **Capacity** | Source read IOPS/CPU, target write IOPS/storage, bandwidth, binlog growth | Lag tăng hoặc ảnh hưởng OLTP |
| **Backup** | Valid full backup/log backup/PITR, ít nhất một restore drill | Không có đường cứu lỗi logic |
| **Application** | Hikari/JDBC, secrets, idempotency, read/write paths, pool sizing | App cutover lỗi dù DTS xong |
| **Monitoring** | DTS latency, errors, RDS CPU/QPS, API p95/5xx, order ledger watermark | Không biết có nên switch |
| **Change freeze** | DDL, DMS scripts, scheduled jobs/ETL và DB event writers | Schema diverge/dual writes |

**Giới hạn DTS tùy cặp nguồn/đích**, không dùng bảng trên để suy mọi cặp PostgreSQL/Oracle/SQL Server có binlog hoặc cùng quyền. Với PostgreSQL, cơ chế thay đổi thường là **WAL/logical replication**; nếu chuyển engine, cần kiểm tra type mapping và reverse link support riêng.

### 5.2. Kiểm tra MySQL cấu hình bằng câu lệnh chỉ đọc

Trên database lab hoặc tài khoản quản trị được phép:

~~~sql
-- Queries quan sát trước cutover, không sửa dữ liệu.
SELECT @@version AS mysql_version, @@version_comment AS edition;
SHOW GLOBAL VARIABLES LIKE 'binlog_format';
SHOW GLOBAL VARIABLES LIKE 'binlog_row_image';
SHOW GLOBAL VARIABLES LIKE 'log_bin';
SHOW GLOBAL VARIABLES LIKE 'time_zone';
SHOW GLOBAL VARIABLES LIKE 'lower_case_table_names';
SHOW GLOBAL VARIABLES LIKE 'sql_mode';

-- Kết nối hiện tại:
SHOW PROCESSLIST;

-- Số bản ghi của một tập dữ liệu nhỏ (không quét bảng lớn khi chưa được phép):
SELECT COUNT(*) AS row_count FROM shop_lab.orders_lab;
~~~

**SHOW PROCESSLIST** chỉ phản ánh các sessions tại thời điểm thực thi, có thể bị giới hạn theo grants; không phải chứng minh không ai có khả năng ghi trong tương lai. **Phải kết hợp stop writers + fencing + quan sát ổn định**.

**Không tự chỉnh binlog_format/binlog retention production** nếu chưa có change approval. Binlog mode/retention có thể yêu cầu restart hoặc tăng storage và tác động backup/PITR. Đánh giá chi phí và thời gian đủ để backlog không vượt retention.

### 5.3. Binlog retention và chênh lệch trong khi migration

Ví dụ:

~~~text
Source MySQL generates binlog ≈ 8 GiB/day
Task bị lỗi hoặc tạm dừng trong 5 ngày
Expected additional binlog ≈ 40 GiB

Nếu retention chỉ 3 ngày:
  Offset cũ có thể đã bị xóa
  → Incremental task có thể không resume được
  → Cần kiểm tra lại dữ liệu/migration plan thay vì bỏ qua gap
~~~

Một task DTS **Running** nhưng chậm kéo dài vẫn có thể chạm binlog retention, nhất là khi đích IOPS thấp. Cần xem **source binlog disk consumption, oldest retained log, DTS lag/offset và failed retries**; không chỉ nhìn % full migration.

### 5.4. DDL freeze và các đối tượng có side effects

Theo DTS MySQL limits, tránh chạy DDL thay đổi tables trong **schema/full migration**. DDL online qua một số công cụ dùng temporary tables có thể không được DTS hỗ trợ và gây mất dữ liệu/task fail ngay cả khi DB vẫn phục vụ bình thường.

Những vấn đề cần lập danh sách:

- **Triggers** có thể bị thực thi khi DTS apply changes và làm side effects lặp; DTS có quy trình riêng để migrate triggers ở thời điểm phù hợp.
- **Events/scheduled database jobs** trên đích có thể chạy song song với nguồn và tạo writes không mong muốn.
- **Stored procedures/views** có thể có **DEFINER/INVOKER** và grants khác.
- **Foreign keys** có thể ảnh hưởng thứ tự full import và cascade writes.
- **AUTO_INCREMENT** counters/sequence hiển thị không nhất thiết là giá trị lớn nhất khi cutover.
- **Collation/case sensitivity** có thể khiến unique conflicts trên đích.
- **Decimal precision, timezone, zero date, JSON** phải được soát vì ảnh hưởng nghiệp vụ.

Việc DTS có tùy chọn schema migration **không có nghĩa migrate tất cả database users, passwords, roles, events, triggers và security settings**. Xác minh bằng schema diff và test thực tế. Trong một số môi trường, **database account migration** là một tính năng/quy trình tách biệt.

### 5.5. Không ghi vào đích khi luồng nguồn→đích đang chạy

**Quy tắc:** Trong giai đoạn **source-active**, destination là **replica do DTS quản lý**, không phải DB cho người dùng trực tiếp ghi.

Nguyên nhân:

- Data được ghi riêng ở destination có thể bị **DTS incremental overwrite** khi nguồn cập nhật cùng PK.
- Full migration gặp PK conflict có thể **giữ row đích và bỏ row nguồn** trong một số chế độ, tạo sai lệch dữ liệu.
- DDL/drop table ở đích có thể làm task fail.
- Trùng ID, trigger và default values tạo state không thể phân biệt.

Khi tạo task, ưu tiên **Precheck and Report Errors** cho bảng đã tồn tại trên đích. **Ignore Errors and Proceed** là phương án phải kiểm tra rủi ro, không dùng chỉ để vượt precheck vì có thể gây data corruption.

### 5.6. Go/no-go của khâu chuẩn bị

**Không được cutover** nếu còn một trong các điều kiện:

- DTS precheck chưa qua hoặc còn alert ảnh hưởng consistency.
- Không chứng minh được toàn bộ business writers đã được kiểm kê.
- Chưa có backup/PITR phục hồi được hoặc chưa có kế hoạch dữ liệu sau cutover.
- Source binlog gần bị purge so với lag của task.
- Schema/primary key/user permissions của đích còn thiếu.
- Test application connection, transaction và payment webhook trên đích chưa đạt.
- Không có người trực giữ change window, kế hoạch dừng và rollback.

## 6. Data verification trước và sau cutover

### 6.1. Có ba lớp kiểm tra khác nhau

Theo **DTS Configure data verification (12/10/2026)**:

| Lớp | So sánh cái gì? | Điểm yếu nếu dùng riêng |
| --- | --- | --- |
| **Schema Verification** | Tên/kiểu/định nghĩa object được chọn | Schema giống nhau nhưng rows có thể lệch |
| **Full Data Verification** | Row count hoặc fields trên sample/rows | Có thể chưa kiểm hết mọi row nếu sampling |
| **Incremental Data Verification** | Dữ liệu được thay đổi qua DML trong migration/sync | Không kiểm mọi row cũ/đích bị sửa ngoài luồng |

**Đếm rows bằng COUNT(*) bằng nhau không chứng minh data bằng nhau.** Một row bị sửa giá và một row khác có giá bị đổi ngược có thể làm tổng amount bằng nhau; cần cả **row-level sample/full comparison** lẫn **business aggregates** ở thời điểm đối chiếu.

### 6.2. Thời điểm thích hợp để so sánh

Trong khi source vẫn có writes, hai truy vấn SELECT tại thời điểm khác nhau có thể trả khác kết quả dù DTS không lỗi. Để đánh giá chính xác:

1. Xác định **cutoff watermark** trên source (ví dụ transaction log position/time/monotonic event ID), không chỉ wall-clock.
2. Với online verification, hiểu điều kiện **incremental migration lag gần 0** và validation window.
3. Tại final freeze, chờ các transactions ghi nguồn đã drain.
4. Chờ DTS áp dụng hết changes; kiểm tra lag/offset ổn định theo docs.
5. Chạy **business invariants** trên cùng tập rows đã được chốt.
6. Kiểm tra không có source write ngoài luồng sau freeze.

Đối với hệ thống lớn, row-level comparison full scan trong thời gian freeze có thể quá chậm; chạy **schema/full verification trước**, dùng incremental verification liên tục, rồi trong cửa sổ ngắn thực hiện **targeted critical checks**, và sau switch tiếp tục reconciliation.

### 6.3. Một mẫu kiểm tra nghiệp vụ bằng SQL

Ví dụ schema **shop_lab.orders_lab** trên nguồn và đích, chỉ chạy trong môi trường lab:

~~~sql
-- Chạy riêng cùng câu SQL trên cả nguồn và đích
-- sau khi đã xác định cùng cutoff và không có writes mới.
SELECT
  COUNT(*) AS total_orders,
  COUNT(DISTINCT order_id) AS unique_orders,
  SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END) AS paid_orders,
  COALESCE(
    SUM(CASE WHEN status = 'PAID' THEN amount ELSE 0 END), 0
  ) AS gross_paid_amount,
  MAX(order_id) AS max_order_id
FROM shop_lab.orders_lab;

SELECT order_id, customer_id, status, amount, updated_at
FROM shop_lab.orders_lab
WHERE order_id IN (1001, 1002, 1003)
ORDER BY order_id;
~~~

**Chú ý:** Một payment row có thể chuyển trạng thái hoặc refund sau cutover; đây là phép đo **gross paid** theo điều kiện minh họa, không phải báo cáo kế toán đầy đủ. Phải định nghĩa rõ đơn vị tiền, timezone, refunds, canceled orders và source of truth.

### 6.4. Verification giới hạn theo PK và đối tượng

Tài liệu DTS 2026 nêu:

- Không verify một bảng **hơn 10.000 rows nhưng không có PK/unique index** theo hình thức áp dụng.
- **Incremental verification** không khả dụng nếu không có PK/unique phù hợp.
- Có các trường hợp không hỗ trợ **materialized views, multi-table merge, classic network**.
- Full verification tạo thêm **read load** lên cả source và destination; nên chạy ngoài giờ cao điểm.
- Verification chỉ phát hiện **đối tượng và phạm vi được chọn**, không bao trùm mọi bảng/ngoại vi.

Vì vậy **DTS task Green và COUNT(*) bằng nhau chưa phải chứng nhận nghiệp vụ**. Phải soát exclusions, failed comparisons, skipped tables và record identity.

### 6.5. Kết quả đối soát cần lưu gì?

| Trường | Ví dụ |
| --- | --- |
| Migration job ID | dts-shop-order-migration-lab |
| Cutoff marker | Source binlog file/position, GTID hoặc event watermark |
| Source/target schema version | shop_schema_v7 |
| Verified tables | orders, order_items, payments, outbox |
| Full verification | Complete, mismatch 0; ghi phương pháp |
| Incremental verification | Lag/offset tại thời điểm |
| Business aggregates | Paid orders, revenue, balance |
| Sample critical IDs | Order IDs trước/sau cutoff |
| Exceptions | Bảng bỏ qua, rows mismatch, manual fixes |
| Approver | DBA + application owner + data owner |

Trên môi trường thực, log/câu truy vấn đối soát không nên in đầy đủ PII, token hoặc dữ liệu thanh toán. Lưu **hash/aggregate/metadata** theo chính sách audit.

### 6.6. DTS verification có thể ảnh hưởng tải

Row-count verification có thể ít tốn phí hơn field-level; theo tài liệu verification billing, **Verify based on number of table rows** được miễn phí, còn **full-field row sampling** có tính phí theo khối lượng kiểm. Incremental verification cũng có thể bị tính phí **kể cả lúc tạm dừng** tùy loại task. Ngoài chi phí DTS, các SELECT kiểm tra có thể gây I/O trên RDS.

Một precheck/verification đầy đủ nên là **một phần lịch vận hành**, không phải “đọc toàn bộ 2 TB và COUNT(*) giữa giờ sale” không có giám sát.

## 7. Runbook cutover chuẩn: nguồn MySQL → RDS MySQL đích

Đây là runbook dựa trên **DTS Switch workloads / Workload switchover procedure (2026)**, dành cho luồng **Data Migration có schema + full + incremental**. Menu có thể khác giữa DTS console cũ/mới và DMS; luôn xác nhận task type và trạng thái thực.

### 7.1. Phân vai trong change window

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident/Change Commander** | Đưa quyết định go/no-go, giữ timeline, dừng khi vượt ngưỡng |
| **DBA nguồn** | Kiểm soát writers trên nguồn, binlog, active transactions, backup |
| **DBA đích** | Schema/permissions, tài nguyên RDS, reverse migration sink |
| **DTS operator** | Theo dõi forward task, pause, tạo reverse incremental, lag/errors |
| **Application owner** | Freeze API/jobs, thay endpoint/secret, Hikari reconnect, smoke |
| **Data/Finance owner** | Kiểm chứng doanh thu/đơn hàng, phê duyệt mismatch |
| **SRE/on-call** | CloudMonitor/SLS/APM, cảnh báo và traffic shaping |
| **Security owner** | Whitelist/RAM/credential review, audit sau cutover |

**Có một người có quyền ra lệnh GO duy nhất**, và một đường liên lạc khẩn cấp. Không cho từng nhóm tự đổi endpoint hoặc thực hiện reverse migration độc lập ngoài runbook.

### 7.2. Trạng thái trước khi bắt đầu

~~~text
SOURCE ACTIVE
  App writes          → SOURCE DB
  Forward DTS reads   → SOURCE DB
  Forward DTS writes  → DESTINATION DB
  Reverse DTS         → Not started
  App writes to DEST  → Forbidden
~~~

Điều kiện bắt đầu:

- DTS đã qua precheck, schema/full migration xong; **incremental migration Running**.
- Lag thấp ổn định (ví dụ docs gợi ý **dưới 5 giây** trước khi lên lịch).
- Source/binlog retention/backup đủ, destination RDS và app connectivity khỏe.
- Đã chạy DTS data verification hợp lệ, **không có data mismatch critical**.
- Reverse source/destination link có hỗ trợ và credential sẵn.
- Tất cả app writers có thể freeze trong cửa sổ được phê duyệt.

### 7.3. Phase A — Freeze ứng dụng và drain writes

**Không được chỉ chuyển DNS rồi mới dừng source writes.** Làm theo thứ tự:

1. Bật **write-maintenance mode**: chặn/queue có kiểm soát endpoints POST/PUT/PATCH/DELETE ảnh hưởng database; đọc có thể tiếp tục nếu business chấp nhận, nhưng đừng để các reads dùng transaction bắt đầu writes.
2. Tạm dừng **Kafka/RocketMQ consumers, scheduled jobs, background outbox publishers, FC event functions**, data imports và admin DML.
3. Đợi các requests đang chạy kết thúc hoặc quá deadline; xử lý transaction đang mở bằng rollback an toàn theo chính sách.
4. Dùng **SHOW PROCESSLIST** và metrics connections/active transactions để xem có session ghi nguồn không; kết quả bao gồm **DTS sessions** nên không nhầm DTS account với business writers.
5. Nếu có writers không kiểm soát được, áp dụng **fencing ở account/role hoặc network level** theo change plan; giữ quyền cần thiết cho DTS và DBA.
6. Ghi **cutover epoch/source watermark** và kiểm tra trong một khoảng ngắn rằng không có thêm business writes.

Ví dụ state được ghi vào biên bản:

~~~yaml
cutover:
  epoch: "migration-2026-11-29-001"
  old_writer: "source-mysql"
  business_writes_frozen: true
  all_consumer_groups_paused: true
  active_business_write_transactions: 0
  source_watermark: "GTID_OR_BINLOG_POSITION_PLACEHOLDER"
  operator: "approved-DBA"
~~~

**YAML này là biểu mẫu báo cáo**, không phải file cấu hình Alibaba Cloud hoặc script tự khóa DB. Không dùng tên placeholder làm mốc GTID thực.

### 7.4. Phase B — Chờ DTS forward bắt kịp

Theo **DTS Switch workloads (cập nhật 12/10/2026)**:

1. Chờ status **Incremental Data Migration** và latency gần **0 ms** sau khi đã freeze.
2. Tránh quyết định dựa trên một lần **0 ms thoáng qua**; tài liệu khuyên chờ **thêm 1–3 phút**, lag có thể dao động nhỏ.
3. Kiểm tra task vẫn **Running** trước khi thực hiện Pause, không có warnings/errors chưa xử lý.
4. Xác nhận source **không còn writes** và data verification/business aggregates khớp cutoff.
5. Ghi timestamp/offset/last applied marker; **đừng tạo writes giả lên production chỉ để làm latency graph đẹp** khi đã freeze.

**Lag=0 không phải bằng chứng end-to-end zero data loss.** Lag là số đo của DTS, không bao gồm mọi nguồn dữ liệu ở ngoài selected migration objects, writes không log được, queued messages hoặc data verification bị bỏ qua.

### 7.5. Phase C — Pause forward DTS ở đúng điểm

Sau khi đã freeze và lag bắt kịp:

- Trong DTS console chọn **Data Migration → task nguồn→đích → Pause** và đợi status **Paused**.
- Theo quy trình cutover, **không Resume task đã Pause** tùy tiện. Tài liệu cảnh báo restart/resume ở điểm này có thể gây data inconsistency khi luồng ghi đã đổi.
- Giữ application **stopped/frozen** tới khi reverse task sẵn sàng.
- Không thực hiện schema migration/full migration lại trên đích để “cho chắc”.
- Không cho application cùng lúc ghi source và destination.

**Cần phân biệt:** Một task đang chạy trước cutover bị tạm dừng vì lỗi khác có thể được resume theo runbook khắc phục DTS; nhưng **task forward đã pause làm mốc cutover** là một tình huống khác. Không trộn hai ngữ cảnh để thử Resume.

### 7.6. Phase D — Tạo reverse incremental DTS cho đường quay về

Tại thời điểm này:

~~~text
App business writes:    FROZEN
Forward SOURCE→DEST:    PAUSED
DESTINATION contents:   đã catch-up tới source cutoff
Reverse DEST→SOURCE:    chưa có, cần thiết lập
~~~

Theo tài liệu DTS, các bước:

1. Chuẩn bị **dedicated DTS reverse account**: database đích làm reverse source, database nguồn cũ làm reverse destination.
2. Khi tài liệu yêu cầu **re-enable write permissions trên nguồn**, chỉ khôi phục quyền cần cho **reverse DTS technical writer**, **không mở lại business writers**. Nếu chọn global read-only flag sẽ chặn cả DTS, cần thiết kế fencing theo account/role/connection path.
3. Tạo **reverse data migration task** với hướng **destination mới → source cũ**.
4. Trong **Migration Types**, **chỉ chọn Incremental Data Migration** theo hướng dẫn quy trình cutover MySQL phù hợp; source cũ đã có full baseline được giữ nguyên. Không chọn full migration ngược để tránh ghi đè dữ liệu và tiêu tốn thời gian.
5. Chọn đúng databases/tables, quyền, mapping/schema và kiểm tra **reverse incremental supported link**, log retention ở **destination mới**.
6. Chạy precheck và **Start** reverse task, chờ **Running**, không có warning critical.
7. Kiểm tra metrics/offset/latency, đặc biệt lúc chưa có event: một reverse task “Running” cần có khả năng thực sự replicate changes khi application bắt đầu ghi đích.

**Không giả định reverse incremental áp dụng được cho mọi cặp database, mọi schema transform hoặc migration cross-engine.** Nếu reverse link không hỗ trợ hoặc target schema không thể áp dụng, **NO-GO** cho cutover nếu yêu cầu rollback về nguồn trong thời gian ngắn là bắt buộc. Có thể đổi kế hoạch: tạo restore instance hoặc dùng thiết kế DB mới theo phương án roll-forward và chấp nhận RTO/RPO khác.

### 7.7. Phase E — Switch application to destination

Chỉ sau khi reverse task **Running**, người chỉ huy cho phép:

1. Thay **DB connection configuration/secret** sang **RDS destination internal endpoint**, version alias/config profile tương ứng.
2. Roll/update **Spring Boot workloads** trên ECS/ACK/SAE/Function Compute theo release plan; bảo đảm tất cả replicas/workers đọc cùng config epoch.
3. Đóng/refresh **HikariCP pools** còn socket cũ và mở fresh connections đến target.
4. Chạy **smoke test** bằng SQL/HTTP thao tác trên **schema lab/test records được phép**, không thử xóa hoặc tạo đơn thanh toán giả trong prod.
5. Chỉ mở **business write path** sau khi endpoint, permissions, health checks, monitoring và reverse sync đạt điều kiện.
6. Mở lại queue consumers/cron jobs từng nhóm, dùng rate limit/backpressure để không đẩy đột biến vào RDS mới.
7. Theo dõi **business RDS writes chỉ vào đích**, DTS reverse updates về nguồn, source app writers không được phép.

~~~text
DESTINATION ACTIVE
  App reads/writes    → DESTINATION RDS
  Forward DTS        → PAUSED / subsequently terminated deliberately
  Reverse DTS reads  → DESTINATION RDS
  Reverse DTS writes → SOURCE DB
  App writes to SRC  → FORBIDDEN, fenced
~~~

### 7.8. Phase F — Hypercare và xác nhận kết thúc

Trong khoảng quan sát (ví dụ **2–24 giờ tùy rủi ro**, không phải mặc định dịch vụ):

- SLO của **order creation, checkout, webhook, reconciliation, report jobs** ổn định.
- Không tăng HTTP 5xx, JDBC pool timeouts, database locks, deadlocks, replica lag.
- DTS reverse không mất log, có **reverse replication lag** trong giới hạn RPO.
- Hóa đơn/stock/order identifiers được đối soát tại đích.
- Không có writes ngoài luồng tới nguồn cũ (ngoài DTS technical writes).
- Secrets/TLS/certificates và RDS backups/PITR tại đích đã được kiểm chứng.

Sau khi chủ sở hữu dữ liệu phê duyệt, **Terminate/Release forward migration task** theo hướng dẫn để tránh task cũ bất ngờ ghi đè dữ liệu mới tại đích. Khi đã vượt rollback window và kết quả ổn định, mới **terminate reverse task**; đừng xóa nguồn cũ/backup trước thời điểm retention đã cam kết.

### 7.9. Bảng go/no-go giữa các phase

| Gate | PASS yêu cầu | NO-GO/điều kiện dừng |
| --- | --- | --- |
| **G0 Preflight** | Backup, DTS schema/full, privileges/network pass | Sai objects, thiếu binlog/PK |
| **G1 Before freeze** | Forward incremental healthy, low lag | Lag đang tăng/DB quá tải |
| **G2 After freeze** | 0 business writers/transactions, watermark | Còn worker/cron/webhook ghi nguồn |
| **G3 Final catch-up** | DTS lag ổn định 0 theo rule + validation | Mismatch/offset gap |
| **G4 Forward paused** | Task thật sự Paused, endpoint chưa đổi | Task failed hoặc còn writes |
| **G5 Reverse ready** | Reverse incremental Running và link supported | Reverse precheck fail, source fenced sai |
| **G6 Destination live** | Config epoch đồng bộ, smoke pass, Hikari healthy | Một API replica vẫn ghi nguồn |
| **G7 Hypercare** | RPS/latency/error/invariants/reverse lag trong SLO | Data loss, double write, payment inconsistency |

**Đừng lấy “migration 100%” làm điều kiện duy nhất để GO.** Full copy hoàn tất chỉ nói đích đã có snapshot ban đầu; incremental/verification/app state mới quyết định cutover.

## 8. Rollback dữ liệu: bốn kịch bản và quy trình an toàn

**Phải phân biệt:** Rollback code của Spring Boot là việc triển khai version cũ. **Rollback database** là khôi phục quyền ghi và dữ liệu đúng về một đích đã được xác định. Khi DB mới đã ghi dữ liệu hợp lệ, rollback **không thể chỉ đổi JDBC URL**.

### 8.1. Ma trận chọn chiến lược

| Tình huống | Dữ liệu nào đang là mới nhất? | Hướng xử lý |
| --- | --- | --- |
| **A. Trước freeze** | Source | Abort migration/change; app tiếp tục source |
| **B. Sau freeze, trước first write đích** | Source ≈ đích đã catch-up | Hủy cutover và trả app về source sau khi xác minh; xử lý task trạng thái thận trọng |
| **C. Đích đã ghi, reverse DTS khỏe/caught up** | Destination có writes mới; source đã nhận reverse | Freeze đích, final reverse catch-up + reconcile, chuyển app về source |
| **D. Đích đã ghi, reverse thiếu/mất log/mismatch** | Destination có dữ liệu quan trọng chưa chắc ở source | **Không rollback trực tiếp**; sửa đích (roll-forward) hoặc export/reconcile changes trước |
| **E. Lỗi logic đã replicate cả hai** | Source và đích cùng chứa dữ liệu sai | Restore/PITR tới instance mới + merge/compensation |
| **F. Mất Region/network lớn** | Phụ thuộc DR replication/backup và marker | DR runbook riêng, không áp nguyên DTS local rollback |

**Dùng quyết định dựa trên RPO/RTO và khả năng đối soát thực tế.** Nếu mất ngay một đơn hàng thanh toán là không chấp nhận, rollback khi reverse đang thiếu log không thể được hợp thức hóa chỉ vì “service sẽ lên nhanh”.

### 8.2. Trường hợp A — Abort trước cutover

Khi DTS precheck/full/incremental hoặc schema validation có vấn đề, app vẫn viết **nguồn**:

1. Không sửa JDBC URL của production.
2. Không cho writes vào đích.
3. Nếu đang freeze nhưng chưa đổi writer, xác nhận nguồn còn dữ liệu đúng và không có task gây ghi đè về nguồn.
4. Hủy hoặc trì hoãn change, mở lại writes **chỉ ở source** theo runbook đã được phê duyệt.
5. Điều tra DTS, sửa lỗi, lập lần migration/cutover mới; không ép sửa data đích trực tiếp trong khi forward vẫn chạy.

**Mục tiêu:** Không cần reverse sync khi chưa có writes từ đích, vì nguồn vẫn là source of truth. Nhưng nếu đã tạo reverse task và start thì phải kiểm tra/stop đúng task trước khi mở lại writes nguồn để tránh tình trạng hai luồng replication chạy đối nghịch.

### 8.3. Trường hợp B — Có freeze/forward paused nhưng chưa có writes đích

**Nếu đã pause luồng forward tại mốc cutover**, DTS docs cảnh báo không resume tùy tiện vì có thể gây inconsistency. Phương án:

1. Giữ business writes frozen.
2. Kiểm tra **chưa có bất kỳ writes trực tiếp từ app/worker vào destination**.
3. Kiểm tra reverse migration (nếu đã khởi tạo) không được phép ghi từ đích về nguồn trong lúc app chuẩn bị viết nguồn trở lại.
4. Xác nhận source còn đầy đủ data và schema đúng.
5. Chấm dứt trạng thái task phù hợp, mở lại app writes **source only**.
6. Nếu muốn thử cutover lại, lập migration task mới hoặc workflow theo tài liệu; **không dựa vào “Resume forward paused”** như phương pháp hợp lệ mặc định.

Lợi ích: Không cần sao chép data mới ở đích về vì chưa có business writes tại đó.

### 8.4. Trường hợp C — Rollback sau cutover với reverse DTS đang khỏe

Đây là **kịch bản rollback có điều kiện**, phải được diễn tập trước production.

~~~mermaid
sequenceDiagram
    participant CC as Change Commander
    participant APP as App / Workers
    participant NEW as RDS Destination
    participant REV as DTS Reverse
    participant OLD as Source DB
    CC->>APP: Freeze business writes
    APP-->>CC: All writers drained / fenced
    NEW->>REV: Final committed changes
    REV->>OLD: Apply reverse increments
    REV-->>CC: Lag zero / applied through cutoff
    CC->>OLD: Business reconciliation / check rows
    OLD-->>CC: Verification PASS
    CC->>REV: Stop/pause reverse task at final boundary
    CC->>APP: Change config to old source
    APP->>OLD: New app writes (single writer)
    APP-->>CC: Smoke + monitoring healthy
~~~

**Runbook chi tiết:**

1. Đưa application vào **write-maintenance mode** và chặn tạo writes mới tới destination.
2. Pause scheduled jobs, queue consumers, webhooks/FC triggers và các batch/ETL writers; drain in-flight transactions.
3. Xác nhận không còn business writes tới **destination** và ghi **destination cutoff marker**.
4. Chờ reverse DTS **Destination → Source** áp dụng xong thay đổi, latency ổn định gần **0**, không có error/offset gap.
5. So sánh các **critical business invariants** và sample row-level data giữa source cũ và destination ở cùng cutoff.
6. Xác nhận app credentials đến source được phép ghi nhưng đường dest writers vẫn bị chặn; sửa mọi source write ngoài luồng phát sinh sau switch nếu có.
7. **Dừng/pausing hoặc kết thúc reverse task có kiểm soát sau khi verified catch-up**, trước khi cho ứng dụng ghi source trở lại; tránh một reverse job cũ tiếp tục apply changes tới primary mới.
8. Chuyển application config/secret từ destination về source, restart/refresh connections, xác minh mọi replicas cùng **config epoch**.
9. Mở writes chỉ trên source, smoke test và đối soát orders/payments trước/sau mốc.
10. Giữ destination isolated, không tái bật old forward task; lập kế hoạch migration lại khi nguyên nhân đã xử lý.

**Vì sao cần dừng reverse task đúng điểm?** Nếu app quay về ghi source trong khi reverse task vẫn có delayed changes từ destination, reverse có thể overwrite rows mà app vừa ghi. Thứ tự an toàn là **freeze → drain → reverse catch-up → reconcile → chuyển ownership writer/định tuyến**, cùng kiểm soát lifecycle DTS theo tài liệu và change plan.

### 8.5. Trường hợp D — Reverse lag còn 30 giây hoặc có gaps

Giả sử 3.000 đơn mới đã được ghi ở RDS destination, nhưng reverse task fail do mất binlog. Người vận hành không thể bảo đảm mọi đơn đã về source cũ.

**Không được:**

- Đổi toàn bộ app về source chỉ để nhanh phục hồi API rồi bỏ qua 3.000 writes.
- Tiếp tục cho source và destination cùng nhận writes để “tự đồng bộ sau”.
- Xóa data đích/restore source backup cũ rồi coi sự cố đã xong.
- Nhấn Resume task cũ hoặc tạo full reverse migration đè dữ liệu mà không có kế hoạch.

**Các lựa chọn có kiểm soát:**

1. **Roll-forward tại destination:** Sửa connection/permission/SQL/schema/resource trên RDS mới, tránh di chuyển data khi đã có doanh thu mới. Thường ưu tiên nếu vấn đề là cấu hình app chứ không phải data corruption.
2. **Rebuild reverse link** nếu binlog còn và các điều kiện task hỗ trợ; có thể cần re-seed đối tượng hoặc task mới.
3. **Export/replay riêng các transactions mới** từ destination sang source theo event ID/PK/updated_at/ledger, sau đó so từng business invariant. Lưu ý updated_at không đủ khi có cập nhật backdated hoặc multi-row transaction.
4. **Tạm dừng checkout/write APIs**, tiếp tục read-only hoặc degraded mode nếu hệ thống kinh doanh cho phép.
5. **Restore dữ liệu vào staging instance** rồi merge/cherry-pick sau khi xác minh, không tự restore lên source production.

Quyết định cuối phải dựa vào khả năng đáp ứng **RPO (dữ liệu mất tối đa được phép)**, không chỉ RTO.

### 8.6. Trường hợp E — Lỗi logic đã đồng bộ cả hai DB

Ví dụ phát hiện deployment mới chạy UPDATE sai: **đánh dấu 10.000 orders là REFUNDED**. Reverse DTS đang chạy có thể chép cả lỗi đó về nguồn cũ, vì nó **không phân biệt dữ liệu đúng/sai theo nghiệp vụ**.

Quy trình:

1. Dừng writer hoặc cô lập luồng gây lỗi, giữ evidence.
2. Xác định **thời điểm/transaction IDs affected** và phạm vi bảng.
3. Kiểm tra RDS backup + log backup/PITR còn window trước lỗi.
4. **Restore vào instance mới/staging** ở thời điểm trước lỗi, không tự ghi đè DB đang phục vụ.
5. So sánh từng affected row và những giao dịch hợp lệ sau thời điểm lỗi.
6. Tạo **compensating SQL/data correction ticket** có review, transactional boundaries và rollback script.
7. Áp thay đổi có kiểm soát vào primary hiện hành và đồng bộ sang bản còn lại nếu cần; đối soát lại.

**DTS reverse migration không phải bộ máy undo SQL theo thời gian.** Nó replicate committed changes. Muốn undo lỗi logic phải dùng restore/PITR, DMS data tracking/rollback ticket phù hợp hoặc compensating business transactions.

### 8.7. Emergency rollback vs roll-forward decision

| Câu hỏi | Nếu Có | Nếu Không |
| --- | --- | --- |
| Destination data vẫn đúng, chỉ app config lỗi? | Ưu tiên sửa app/roll-forward | Xem data corruption |
| Có thể cô lập writes và khôi phục nhanh tại destination? | Giảm thời gian dừng, tránh đổi primary | Xét rollback source |
| Reverse DTS Running và offset catch-up? | Có thể rollback theo phase C | Không rollback ngay |
| Đã đối soát payment/order/inventory mới? | Có cơ sở chuyển quyền writer | Tiếp tục freeze |
| Source schema/app version còn compatible? | Đủ một điều kiện rollback | Phải có schema downgrade hoặc roll-forward |
| Source có capacity phục vụ load hiện tại? | Có thể chấp nhận rollback | Không nên switch vào DB không đủ tải |
| Backup/PITR và DR plan còn hợp lệ? | Có lớp bảo vệ bổ sung | No-go với thay đổi rủi ro |

Một phương án **roll-forward** không phải thất bại: nếu RDS đích có dữ liệu mới và lỗi nằm ở config/driver, sửa tại đích có thể **an toàn hơn** việc chuyển ngược.

## 9. Fencing và một writer duy nhất: nguyên tắc chống split-brain

### 9.1. Không chỉ dựa vào cờ frontend maintenance

Frontend có thể không nhận POST nhưng:

- Queue consumer ở ACK vẫn ghi DB cũ.
- Spring @Scheduled job đang cập nhật inventory.
- Payment gateway retry webhook qua đường internal API.
- DMS operator chạy UPDATE trực tiếp.
- Batch/Flink CDC sink vẫn ghi nguồn.
- Outbox processor đang retry database transaction.

Vì vậy cần **nhiều lớp fencing**:

1. **Application layer:** write-maintenance flag, chặn routes ghi.
2. **Job layer:** pause consumers/cron/retries, ghi checkpoints/offsets.
3. **Connection/config layer:** tất cả pods/jobs dùng cùng config epoch và endpoint mới.
4. **Database privileges:** app credentials cũ không có quyền ghi ở DB cũ; tạo exception chỉ cho DTS technical writer khi reverse sync yêu cầu.
5. **Monitoring:** audit/log/DB connections phát hiện writer sai.

Không nên dùng **SET GLOBAL read_only=1** tùy tiện với RDS managed: có thể chặn chính DTS/DBA, đòi đặc quyền không có, và tác động ngoài dự kiến. Chọn phương án theo engine/permission architecture và change approval.

### 9.2. Config epoch / writer ownership

Một pattern ứng dụng:

~~~text
writer_epoch = "2026-11-29-cutover-01"
writer_database = "RDS_DESTINATION"

App startup:
  1. Read versioned config/secret from approved source
  2. Validate connected database identity/role (read-only health check)
  3. Enforce expected writer_epoch, fail closed if mismatch
  4. Expose metric DBWriterEpoch{service,db,epoch}
  5. Start accepting writes only when change commander enables gate
~~~

**Config epoch chỉ là biện pháp phụ trợ.** Nó không bảo đảm app/DB transaction atomic giữa hai database; phải kết hợp DB roles, network, request routing và tests. Thông tin DB identity/role phải được DBA thiết kế rõ, không chỉ nhìn hostname có thể thay bởi proxy.

### 9.3. Ngăn shadow traffic gây writes

Trong quá trình migration, có thể dùng **shadow reads** để thử truy vấn ở destination nhưng phải:

- Chỉ dùng SELECT an toàn và DB user read-only.
- Không chạy stored procedure có side effects trong đường shadow.
- Không phát event, email, payment, mutate cache theo kết quả shadow.
- Không dùng credentials sản xuất cho hệ thống load test ngoài phê duyệt.
- Khi so kết quả, tính độ trễ source→destination để tránh false mismatches.

**Dual-read có thể hữu ích; dual-write không tự an toàn.** Một ứng dụng ghi hai DB trong một HTTP request không có distributed transaction có thể commit DB A thành công nhưng DB B thất bại, tạo tình trạng divergence ngay lập tức.

### 9.4. Timeout và transaction chưa rõ kết quả

Trong lúc cutover/reconnect:

~~~mermaid
sequenceDiagram
    participant CL as Client
    participant API as Orders API
    participant DB as Current Writer DB
    CL->>API: POST /orders, Idempotency-Key=K
    API->>DB: BEGIN; INSERT order(K); COMMIT
    DB-->>DB: Commit succeeded
    Note over DB,API: TCP reset trước khi COMMIT response
    API-->>CL: Timeout / 503
    CL->>API: Retry same key K
    API->>DB: SELECT order WHERE idempotency_key=K
    DB-->>API: Existing order
    API-->>CL: Return existing order result
~~~

Nếu đã COMMIT nhưng ứng dụng nhận timeout, **retry INSERT mù** có thể gây double order/payment. Với Spring Boot cần:

- Idempotency key unique trong DB writer hiện tại.
- Unique constraint/correct transaction boundaries.
- Khi ambiguous commit: reconnect, query by key và đối soát trước khi retry.
- Dùng outbox/inbox và idempotency với **payment provider** cho external side effects.
- Sau cutover/rollback phải kiểm chứng idempotency records **đã migrated/reversed** đúng.

Đặc biệt không nên dùng **AUTO_INCREMENT MAX(id)** như bằng chứng tuyệt đối rằng không mất giao dịch: ID có thể có gaps do rollback, delete, allocation. Cần business transaction ID, logical event watermark và ledger reconciliation.

## 10. Chuyển ứng dụng Spring Boot / ACK / ECS sang DB mới

### 10.1. Không hardcode RDS IP

Trên Alibaba Cloud, ứng dụng nên dùng **RDS internal endpoint** qua VPC, ví dụ:

~~~text
OLD_DB_ENDPOINT = ecs-mysql-internal.example.local:3306
NEW_DB_ENDPOINT = rm-example.mysql.rds.aliyuncs.com:3306
DATABASE_NAME   = shopdb
~~~

Đây là **hostname giả định**. Trên RDS production, endpoint, port, TLS/CA phải lấy từ instance console, không copy ví dụ. Không gắn IP của primary node cố định, vì RDS HA/failover có thể đổi underlying IP và socket cũ.

### 10.2. Tách database profile khỏi artifact

Ứng dụng Spring Boot có một JAR/container image dùng được với database nguồn hoặc đích theo **versioned secret/config**:

~~~yaml
# Cấu hình LAB minh họa. Giá trị URL/login/password thật lấy từ
# secret provider/cấu hình triển khai được phê duyệt, không commit vào Git.
spring:
  datasource:
    url: jdbc:mysql://rm-example.mysql.rds.aliyuncs.com:3306/shopdb?connectTimeout=2000&socketTimeout=10000&sslMode=VERIFY_IDENTITY
    username: shop_app
    hikari:
      pool-name: shop-cutover-pool
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 1000
      max-lifetime: 1800000
      keepalive-time: 120000
  jpa:
    open-in-view: false
~~~

**Cần thiết lập CA/trust store để VERIFY_IDENTITY hoạt động thật**. Không tắt TLS hostname verification để chữa lỗi endpoint. Các timeouts ở JDBC URL dùng **milliseconds**, Hikari properties cũng là milliseconds trong ví dụ; chỉ là **baseline lab** để đo.

**Không dùng password trong URL/logs.** Cung cấp qua **KMS Secrets Manager, Kubernetes Secret/injected environment, RAM approved tooling** hoặc giải pháp bảo mật của doanh nghiệp; luân chuyển credentials sau cutover khi cần.

### 10.3. Connection pool phải được làm mới

Sau khi đổi config:

- Các **existing TCP sockets** trong HikariCP vẫn có thể trỏ tới old database.
- Chỉ đổi DNS/ConfigMap nhưng không restart/refresh Datasource **chưa chắc** làm pooled connections chuyển ngay.
- Trên ACK, **rolling update** có thể tạo khoảng giao thoa: pod cũ ghi nguồn và pod mới ghi đích **cùng lúc** nếu không giữ write freeze.
- Khi dừng writes, để transactions hoàn tất trước khi shutdown Pods.
- Dùng fresh connection/smoke SQL sau switch để kiểm tra endpoint, quyền và role của DB.

**Thứ tự khuyến nghị:** freeze all writes → stop/drain old writers → hoàn tất DTS gate → deploy new config → smoke → mở duy nhất writer đích. Không dùng canary **ghi thật** một phần vào RDS đích trong khi 90% còn ghi nguồn, trừ khi kiến trúc dual-writer đã được thiết kế/được phê duyệt riêng.

### 10.4. HikariCP timeout và retry semantics

| Cơ chế | Chức năng | Điều không giải quyết |
| --- | --- | --- |
| **connectTimeout** | Giới hạn thời gian mở TCP mới | Không hủy câu SQL đang chạy |
| **socketTimeout** | Giới hạn chờ socket read | Không là deadline nghiệp vụ cho cả transaction |
| **Hikari connectionTimeout** | Chờ borrow connection từ pool | Không sửa DNS/schema mismatch |
| **Hikari maxLifetime** | Thay pooled connections theo tuổi | Không buộc mọi connection cũ đóng ngay tại cutover |
| **DB statement timeout** | Giới hạn truy vấn DB | Không thay business retry strategy |
| **HTTP deadline** | Giới hạn user request latency | Không chắc hủy được transaction đã COMMIT |

**Không retry mọi SQLSTATE**: connection error trước khi gửi statement có thể retry an toàn; deadlock có thể cần retry **toàn transaction**, còn COMMIT timeout có **outcome không rõ**, phải query trạng thái qua business idempotency key.

### 10.5. Một phương án ứng dụng có khả năng đọc/ghi chọn lọc

Trong thời gian freeze:

~~~text
GET /catalog/products/123    → Có thể phục vụ cache/stale trong giới hạn
POST /orders                 → 503 Retry-After hoặc enqueue theo thiết kế
POST /payments/webhook       → Auth + durable intake, defer DB processing
PATCH /inventory             → Chặn/queue, không xác nhận thành công giả
Admin DML/DDL               → Bị khóa theo change window
Background outbox worker    → Pause và ghi checkpoint
~~~

Trả HTTP 503 có **Retry-After** khi phù hợp giúp client retry có điều kiện; nhưng phải tránh **payment provider retry storms** hoặc thậm chí mất event nếu đối tác chỉ retry trong một khoảng ngắn. Nếu cần nhận webhooks trong maintenance, dùng **durable queue/inbox** có idempotency và xác nhận chỉ sau khi đã lưu an toàn, không lưu vào bộ nhớ RAM tạm.

### 10.6. Cache Tair/Redis trong cutover

Redis cache có thể chứa serialized product/price/order snapshots từ database nguồn. Khi chuyển sang DB đích:

- Phân loại keys: **catalog cache**, **session**, **idempotency records**, **stock snapshots**.
- Với cache tái tạo được, cân nhắc **namespace/versioned keys** để tránh đọc bản cũ sau cutover.
- Invalidation sau DB commit phải trỏ đúng nguồn dữ liệu hiện hành.
- Không **FLUSHALL** cả Redis instance shared chỉ để cleanup migration.
- Với **session/idempotency keys** quan trọng, giữ continuity hoặc chủ động xử lý lại; xóa bừa có thể gây logout/đúp thanh toán.
- Không dùng cache để xác minh tính đúng của số tiền; đọc **RDS source-of-truth**.

Ví dụ:

~~~text
Trước: prod:shop:product:123:v7
Sau:   prod:shop:product:123:v8

API mới đọc namespace v8, cache miss → SELECT RDS mới.
Keys v7 hết hạn theo TTL thay vì FLUSHALL production.
~~~

### 10.7. Outbox, queues và consumers

Một **outbox event** có thể đã được ghi DB nguồn và pending publish ở Kafka. Nếu migration copy được outbox nhưng consumer không được chuyển đúng epoch, có thể:

- Producer cũ gửi event một lần, producer mới lại gửi trùng.
- Queue consumer xử lý payment event ở DB cũ sau khi API đã ghi DB mới.
- Outbox marker processed=true chưa được replicate ở thời điểm freeze.

Runbook:

1. Pause intake/consumers theo group, ghi **consumer offsets, in-flight IDs**.
2. Drain/commit database transactions.
3. Chờ DTS catch-up cả **outbox/inbox/idempotency tables**.
4. Chuyển worker config cùng API.
5. Resume với **idempotent consumer** và đối soát offsets/event IDs.
6. Dùng metrics backlog/lag, mở dần concurrency để không overload RDS.

**DTS không đồng bộ Kafka offsets, SLS cursors, OSS objects hoặc payment provider state** chỉ vì nó migrate MySQL tables. Chúng cần kế hoạch đồng bộ/kiểm chứng riêng.

### 10.8. Health checks, readiness và SQL smoke tests

Health checks:

- **Liveness**: process Spring Boot còn chạy, không restart vô hạn chỉ vì DB đang freeze.
- **Readiness**: theo service level, chỉ nhận writes khi đúng DB writer epoch và connection healthy; trong maintenance có thể bật read-only degradation.
- **DB identity probe**: xác minh database instance/role, schema version, expected account và network path; chỉ chạy SELECT an toàn.
- **Smoke tests**: GET catalog, tạo/dọn **test record có idempotency key** trong schema riêng nếu được phép; không chạy DML thử trên đơn hàng thật.

Theo dõi trong vòng đầu sau mở writes:

| Metric | Dấu hiệu bất thường |
| --- | --- |
| HTTP 5xx/409/503 | Lỗi kết nối/duplicate key/maintenance mode không đúng |
| Hikari active/pending | Pool exhausted hoặc reconnect storm |
| SQLSTATE 08xxx / access denied | Socket/network/credentials |
| RDS CPU/IOPS/locks | DB target quá tải/DDL index khác |
| Tair hit/miss | Cache namespace đã đổi nhưng không warm |
| Queue backlog | Consumers chưa chuyển hoặc throttling |
| Reverse DTS lag | RPO rollback đang tăng |
| Business ledger mismatch | Có nguy cơ data loss/double write |

## 11. Schema migration, version compatibility và DMS change governance

### 11.1. Database copy không thay schema compatibility testing

RDS đích có thể dùng MySQL minor version, charset, collation, timezone, SQL mode, default expression, trigger policy hoặc stored procedure khác nguồn. Migrations giữa engine khác nhau còn phát sinh type mapping:

| Thành phần | Rủi ro khi đổi DB | Bài test |
| --- | --- | --- |
| **VARCHAR/Collation** | So sánh case/accent/unique khác | Insert duplicate test và ORDER BY |
| **DECIMAL precision** | Làm tròn/overflow tiền | Sum/aggregate và boundary values |
| **TIMESTAMP/DATETIME** | Timezone/UTC conversion | Test theo timezone, DST nếu có |
| **AUTO_INCREMENT** | Counter chưa vượt IDs hiện có | Insert new lab row, unique key |
| **Foreign keys** | Cascade/delete side effects | Transaction suite |
| **Generated columns/indexes** | Optimizer/schema chưa tương thích | EXPLAIN và index scan |
| **Views/procedures/functions** | Definer/grants khác | Execute bằng app account |
| **Triggers/events** | Side effects phát sinh hai lần | Controlled DML smoke |
| **Partitions** | PK/index và range constraints khác | Query theo partition/retention |
| **Case of table names** | lower_case_table_names khác | App mapping on Linux/Windows |
| **Encryption** | TDE/client-side encryption policies | Read/write với test credentials |

Nếu schema đích yêu cầu version code mới, **rollback code cũ về DB nguồn** vẫn cần bảo đảm schema nguồn tương thích; nếu đã phá schema nguồn trong lúc migration, dữ liệu reverse có thể không áp được.

### 11.2. Expand–migrate–contract

Một chiến lược an toàn cho deploy cần dữ liệu/schema mới:

~~~mermaid
flowchart LR
    E["Expand schema\nthêm nullable column/index tương thích"] --> M["Migrate + verify data\nsource→destination"]
    M --> C["Cutover app version\nđọc/ghi schema mới"]
    C --> O["Observe + rollback window"]
    O --> K["Contract\nxóa column/schema cũ"]
~~~

**Expand:** thêm những thay đổi backward-compatible, không xóa column/đổi type cũ ngay.

**Migrate:** chạy DTS schema/full/incremental, kiểm tra data consistency, test code cũ và mới.

**Cutover:** chuyển app sang đích, monitor business correctness.

**Contract:** chỉ xóa schema cũ **sau khi đã hết rollback window** và xác nhận rollback code/data không còn cần.

Tuy nhiên **DTS không cho chạy mọi DDL ngay trong full/incremental task**; expand/contract phải lên lịch theo giới hạn connector và tạm dừng/đổi task nếu cần. Không coi expand phase là quyền sửa schema production tùy lúc.

### 11.3. DMS data change ticket và rollback SQL

**DMS Standard Data Change** hỗ trợ precheck/approval/execution và có thể tạo **rollback ticket**. Với một số thay đổi **UPDATE/DELETE**, DMS có thể tạo backup script trước khi chạy nếu bật backup đúng lúc; theo tài liệu, không mặc định mọi INSERT/TRUNCATE/DDL đều có automatic rollback data.

~~~text
DMS Data Change Ticket (lab)
  Proposed SQL           → UPDATE shop_lab.orders_lab ...
  Expected affected rows → 12 (example)
  Precheck               → PASS
  Approval               → DBA / Data owner
  Backup/rollback source → Pre-generated script or attachment
  Execute                → Monitor actual affected rows
  Rollback ticket        → Only if effect confirmed wrong
~~~

**Không tạo một rollback SQL “UPDATE toàn bảng về giá cũ”** mà không kiểm tra transactions hợp lệ xảy ra sau đó. Một correction script phải giới hạn affected IDs, điều kiện optimistic locking/version và có review.

### 11.4. DMS Data Tracking

**DMS Data Tracking** (đối với MySQL được hỗ trợ và binlog enabled) có thể truy xuất lịch sử changes trong **binlog retention window** và sinh rollback SQL cho những DML đã phát sinh.

Điểm giới hạn:

- Không có binlog hoặc retention đã hết thì không thể kỳ vọng khôi phục đủ lịch sử.
- Dữ liệu changes có thể liên quan nhiều bảng/transaction và phải giữ thứ tự đúng.
- Rollback SQL cho một row không tự hoàn trả side effects ở OSS/Kafka/payments.
- Kiểm tra generated SQL trên staging instance, không chạy mù trên production.

**Rollback data migration ≠ rollback một DMS data change.** Khi cần quay cả database về phía nguồn, vẫn phải quản lý ownership và reverse sync, không chỉ chạy vài SQL undo.

### 11.5. Bảo vệ schema changes trong rollback window

Trong hypercare:

1. Freeze mọi destructive DDL: DROP/RENAME COLUMN, đổi PK, chuyển DECIMAL precision.
2. Giữ **source schema** có thể nhận reverse incremental changes.
3. Chặn app cũ không tương thích với schema đích nếu cần.
4. Ghi **schema_version** và migration ID vào dashboard.
5. Review mọi DMS ticket/CI migration trước khi thực hiện.
6. Nếu business buộc đổi schema, cập nhật reverse DTS compatibility và rollback plan trước.

## 12. Backup/PITR: khi nào dùng và cách không làm mất dữ liệu mới

### 12.1. Backup và replica phục vụ mục tiêu khác nhau

| Cơ chế | Giúp giải quyết | Không giải quyết |
| --- | --- | --- |
| **HA standby** | Node primary hỏng, failover | DELETE nhầm đã replicate |
| **DTS forward incremental** | Bắt changes từ source vào dest | Hợp nhất hai writers tự động |
| **DTS reverse incremental** | Đưa changes từ dest về source sau cutover | Undo business logic sai |
| **RDS data backup** | Khôi phục snapshot data lịch sử | Tự nhập changes sau backup |
| **RDS log backup/PITR** | Khôi phục tới thời điểm cụ thể trong retention | Tự reconcile writes sau thời điểm restore |
| **DMS Data Tracking** | Xác định các DML changes trong binlog và hỗ trợ rollback SQL | Full disaster recovery |
| **Cross-region backup/DR** | Phục hồi khi Region lỗi | Zero RPO/RTO mặc định |

### 12.2. Restore vào RDS instance mới

Theo tài liệu **Restore full data (RDS MySQL, 23/09/2026)**, tính năng restore dùng **data backup + log backup**, thường tạo **một RDS instance mới**, giữ nguyên instance gốc để phân tích/khôi phục có chọn lọc.

Quy trình khi phát hiện xóa dữ liệu sai:

1. Xác định **mốc hỏng** bằng audit/binlog/DMS tracking và mốc timezone chính xác.
2. Kiểm tra source/target backups và **PITR window** (cần full backup + log chain).
3. Tạo **restored instance mới** tại một mốc trước hỏng, trong account/Region được phép.
4. Kết nối bằng **read-only account**, kiểm tra schema, số rows, sample critical data.
5. Tính các changes hợp lệ sau mốc hỏng **không được xóa**.
6. Lập **merge/compensation plan** áp dụng vào DB writer hiện tại theo primary keys/business IDs.
7. Dùng DMS ticket/DBA review và giới hạn batch/transactions, có script phục hồi ngược.
8. Chạy reconciliation, xem queue/outbox/OSS side effects liên quan.

**PITR không có nghĩa bấm Restore sẽ tự “undo” một câu SQL trên current primary**. Nếu account đang có 500 đơn mới, việc trả database cả hệ về 10 phút trước có thể làm mất cả 500 đơn hợp lệ. Phải giữ nguyên production data cho đến khi đã có plan khôi phục.

### 12.3. Một timeline cho lỗi logic

~~~text
09:00  RDS destination bắt đầu phục vụ writes
09:15  API ghi 300 đơn hợp lệ
09:17  Job lỗi: UPDATE toàn bảng price = 0
09:18  Reverse DTS cũng chuyển dữ liệu sai về source cũ
09:20  DBA phát hiện, freeze updates

Restore mốc 09:16:
  Có snapshot đúng trước lỗi
  Nhưng thiếu đơn hợp lệ phát sinh 09:16–09:20
  → Phải merge các giao dịch hợp lệ và sửa rows bị UPDATE sai
  → Không thay luôn primary bằng snapshot 09:16 nếu RPO=0
~~~

Các số và thời gian **minh họa**, không phải kết quả của một lần khôi phục thực tế.

### 12.4. Phục hồi cả Region

Cặp source/target trong cùng Region, cùng VPC hoặc cùng account không đương nhiên chịu lỗi toàn Region. Khi yêu cầu DR:

- Thiết kế **cross-region backups**, replication/DR instances được hỗ trợ.
- Kiểm tra server-side encryption/KMS keys, account/RAM cross-Region và application stack tại Region B.
- Bảo đảm message queues/OSS/user uploads cũng có DR, không chỉ MySQL.
- Có DNS/ALB cutover và single-writer fencing ở Region A/B.
- Diễn tập failback vì dữ liệu có thể tiếp tục được tạo tại Region B.

**Không áp dụng nguyên reverse DTS task local vào DR cross-region** nếu supported links, latency và security không đáp ứng; đặt mục tiêu RPO/RTO theo thiết kế riêng.

## 13. Monitoring: đo cutover thành công bằng dữ liệu

### 13.1. Một dashboard phải nhìn từ DTS đến người dùng

~~~mermaid
flowchart LR
    DTS["DTS forward/reverse metrics"] --> OBS["Cutover observability dashboard"]
    SRC["Source DB CPU/IOPS/connections"] --> OBS
    DEST["RDS target CPU/IOPS/locks"] --> OBS
    APP["API 5xx/p95/Hikari"] --> OBS
    QUEUE["Kafka/RocketMQ backlog"] --> OBS
    BIZ["Order/Payment reconciliation"] --> OBS
    OBS --> CMDR["Change Commander: Go / No-Go / Rollback"]
~~~

| Tín hiệu | Trước cutover | Trong freeze/switch | Sau cutover |
| --- | --- | --- | --- |
| **DTS forward state** | Running; schema/full complete | Lag 0 ổn định → Paused | Không Resume ngoài plan |
| **DTS reverse state** | Chưa có | Được tạo và Running | Lag/errors trong giới hạn |
| **Source writes** | Có từ app | **0 business writes** | Chỉ DTS reverse technical writes |
| **Destination writes** | Chỉ DTS forward | Freeze; không app writes | Chỉ app business writers |
| **RDS CPU/IOPS** | Baseline | Không saturation | Không vượt capacity |
| **DB connections** | Baseline | Drain old writers | Mọi app pool chỉ tới target |
| **HTTP 5xx/503** | Theo baseline | Tăng có chủ đích trong maintenance | Trở về SLO |
| **HTTP p95/p99** | Baseline | Có thể gián đoạn | Trở về budget |
| **Queue backlog** | Bình thường | Tăng có giới hạn | Giảm có kiểm soát |
| **Business checksum/ledger** | Baseline verified | Khớp cutoff | Không double/missing order |
| **Backup/PITR** | Source verified | Không bị tắt | Target backup verified |

**Chỉ số nghiệp vụ là gate cuối**, vì một task DTS xanh hoặc API 200 không chứng minh số tiền, tồn kho và trạng thái webhook đã đúng.

### 13.2. RTO và RPO đo ở đâu?

**RTO vận hành của ứng dụng** nên đo từ **thời điểm request ghi đầu tiên không thể phục vụ do change** đến khi toàn bộ critical write workflows và SLO trở lại ổn định. Không chỉ lấy DTS pause duration.

\[
RTO_{\text{observed}}
  = t_{\text{critical service restored}} -
    t_{\text{first service interruption}}.
\]

**RPO dữ liệu** nên đo từ **latest business commit được xác nhận trước sự cố/cutover** đến latest durable transaction có mặt tại database được chọn sau phục hồi. Nếu có idempotency/correction, phải xét outcome từng transaction.

Ví dụ: 10:00:00 source bị freeze, 10:02:30 app bắt đầu ghi RDS đích và không có accepted writes bị mất. **Observed write interruption ≈ 150 giây**. RPO có thể thực tế gần 0 sau đối soát, nhưng **không gắn nhãn RPO=0** nếu chỉ mới thấy DTS latency 0.

### 13.3. Các chỉ số DTS cần xem

- **Schema/Full/Incremental phase status**, progress, failures.
- **Replication latency**, thời gian cuối bắt kịp, offsets/GTID khi có.
- Số records đã đọc/ghi, retry/error trend.
- **Binlog retention headroom** so với lag thực tế.
- **Data verification status**: Full/Incremental/Schema và mismatches.
- **Forward migration Paused** sau G4 và **reverse Running** trước G6.
- Lỗi permission/DDL/network/PK conflict khiến data gap.

Với DTS data verification, không có mismatch ở **sample** không có nghĩa tất cả fields trên mọi row đã được kiểm. Lưu phương pháp và tỷ lệ mẫu, không chỉ PASS/FAIL.

### 13.4. Business invariants quan trọng hơn một con số latency

Một bộ **cutover acceptance** cho shop:

~~~text
MUST:
  - Mọi order có HTTP success trước cutoff tồn tại tại new primary
  - Mỗi Idempotency-Key tạo tối đa 1 order
  - Không có duplicated successful payment capture
  - Inventory quantity không âm / không vượt constraint
  - Paid amount totals so với ledger có chênh lệch 0 ở cutoff
  - Không có background writer còn kết nối nguồn cũ
  - Reverse path healthy cho thời gian hypercare

SHOULD:
  - API p95 trong latency budget
  - Error rate trong error budget
  - Queue lag giảm về baseline
  - Cache warming không gây RDS overload
  - Report/BI chỉ đọc data đích phù hợp
~~~

Số liệu phải được mô tả bằng **cùng cutoff**. Một dashboard đo giờ 10:02 và RDS query đo giờ 10:03 khác nhau sẽ có thể lệch tự nhiên nếu application đã nhận writes mới.

### 13.5. Ngưỡng giả định cho change window

| Metric | Mức cảnh báo lab | Quyết định |
| --- | --- | --- |
| DTS forward lag trước freeze | Trên 5 giây liên tục | Chưa freeze / investigate |
| DTS lag sau freeze | Không về 0 trong budget | NO-GO |
| Reverse task trước switch | Không Running hoặc logs bị thiếu | NO-GO |
| Reverse lag hypercare | Trên RPO budget (ví dụ 15 giây) | Hold rollout, điều tra |
| HTTP 5xx sau mở writes | Trên 1% trong 5 phút (lab) | Stop rollout/consider rollback |
| Hikari pending connections | Tăng liên tục | Kiểm tra RDS connections/pool |
| Business mismatch | Bất kỳ confirmed missing paid order | Immediate stop + reconcile |
| Unexpected old DB writes | >0 từ business writer | Freeze/fence + incident |
| RDS CPU/IOPS | Vượt capacity baseline | Rate-limit/ramp traffic |

**Các ngưỡng trừ điều kiện DTS docs chỉ là ví dụ cho lab**; SLO production do chủ sở hữu ứng dụng xác định và được phê duyệt. Với payment/order, 1% error còn có thể là quá lớn; cần ngưỡng riêng.

### 13.6. Mẫu log sự kiện cutover

~~~json
{
  "change_id": "DB-MIG-2026-001",
  "phase": "DESTINATION_ACTIVE",
  "timestamp_utc": "2026-11-29T04:02:10Z",
  "writer_epoch": "cutover-01",
  "app_db_role": "DESTINATION",
  "dts_forward_state": "PAUSED",
  "dts_reverse_state": "RUNNING",
  "reverse_lag_ms": 500,
  "http_error_rate_percent": 0.1,
  "business_mismatch_count": 0,
  "decision": "CONTINUE_HYPERCARE"
}
~~~

**Đây là JSON minh họa**, không phải response từ một API Alibaba Cloud. Log không chứa database password, access token, card number hoặc PII.

### 13.7. Alerting và audit

Sử dụng **CloudMonitor**, **SLS/ARMS** và **ActionTrail** theo quyền/tính năng được cấp để đối chiếu:

- Ai tạo/pause/release DTS task, chỉnh RDS whitelist hoặc credentials.
- Ai deploy Spring Boot version mới.
- Khi nào traffic write enabled/disabled.
- Ai thực thi DMS data change/rollback tickets.
- Lỗi DTS/DB sau thay đổi.

**ActionTrail chủ yếu ghi các cloud API/control-plane actions**, không mặc định là nhật ký từng SQL UPDATE trong database. Để audit DML cần DB audit/SQL Explorer/DMS Data Tracking theo sản phẩm và retention.

## 14. Bảo mật: DTS kết nối DB qua mạng và tài khoản nào?

### 14.1. Ranh giới quyền

| Chủ thể | Quyền cần | Không nên cấp |
| --- | --- | --- |
| **DTS forward source account** | SELECT + replication metadata/log permissions theo MySQL | Full admin nếu không cần |
| **DTS forward destination account** | CREATE/ALTER/INSERT/UPDATE/DELETE theo selected objects/phase | RDS root/Grant Option toàn instance |
| **DTS reverse source account** | Read binlog tại RDS destination | Admin DB mọi schemas |
| **DTS reverse destination account** | Write các objects được rollback trên source cũ | Grant quyền cho business apps |
| **Spring Boot business user** | SQL theo business tables trên writer hiện hành | DDL/admin, source và destination đồng thời |
| **DTS operator RAM role** | Quản lý migration jobs theo resource group | AlibabaCloudFullAccess |
| **Data verification role** | Read comparison datasets cần kiểm | Export PII không giới hạn |
| **DBA/change commander** | Change approval và privileged break-glass | Dùng daily admin cho traffic ứng dụng |

**RAM role** quản lý API/service resource Alibaba Cloud; **database grants** quản lý truy cập bên trong MySQL/RDS. Một RAM permission cho DTS không tự động cấp SELECT/REPLICATION trên MySQL.

### 14.2. DTS server CIDRs và VPC

Trong **DTS new console**, khi kiểm tra connectivity cho RDS/ECS, công cụ có thể **tự thêm IP ranges của DTS servers vào RDS whitelist hoặc ECS security group**. Điều này cần được kiểm toán:

1. Chọn đúng source/destination Region, VPC, endpoint và access method.
2. Xác nhận có private network path hoặc mạng hybrid qua Express Connect/VPN theo kiến trúc.
3. Xem diff whitelist/SG do DTS thêm, chỉ giữ CIDRs cần thiết.
4. Dùng encrypted connection TLS khi supported; verify CA/hostname.
5. Lưu log thay đổi network và audit approvals.
6. Sau khi release tasks, rà soát và **thu hồi IP rules/DTS accounts không còn cần**.

Không mở **0.0.0.0/0** trên RDS/MySQL public endpoint như cách sửa nhanh khi precheck connectivity fail. Cross-region/cross-account có thể dùng access method khác hoặc Internet trong một số DTS modes; cần xem giá và threat model.

### 14.3. Temporary credentials và secrets

- Không ghi AccessKey/DB password vào README, SQL script, application.yml hoặc log terminal.
- Dùng RAM roles và KMS Secrets Manager/supported secret injection.
- Phân tách **source-app**, **dest-app**, **DTS-forward**, **DTS-reverse** accounts.
- Phân quyền tới đúng database/schema/tables, không dùng root.
- Xoay hoặc xóa accounts sau migration/rollback window; xóa credentials cũ theo retention/security policy.
- Không tự disable audit logging chỉ để tăng tốc full copy.

### 14.4. Data privacy khi đối soát

Full field verification có thể đọc/so sánh dữ liệu nhạy cảm. Khi làm lab, dùng **synthetic customers/orders**. Với production:

- Chỉ chọn trường/PK thực sự cần để chứng minh consistency.
- Đặt retention/tính phí verification reports theo policy.
- Không phát tán CSV chứa emails, phone numbers, payment data.
- Mã hóa dữ liệu và backup theo tiêu chuẩn công ty.
- Đối chiếu yêu cầu lưu trú dữ liệu theo Region/quốc gia nếu di chuyển cross-border.
- Audit quyền xem báo cáo, DMS SQL result và SLS logs.

## 15. Chi phí: migration không miễn phí vì full copy miễn phí

### 15.1. Các khoản phí DTS 2026

Theo **DTS Billable Items / Billing Overview (10/2026)**:

| Hoạt động | Mô hình tính phí cần nhớ |
| --- | --- |
| **Schema Migration** | DTS migration schema stage thường **không tính phí riêng** |
| **Full Data Migration** | DTS migration full stage thường **không tính phí riêng** |
| **Incremental Data Migration** | **Pay-as-you-go** theo instance class khi đang chạy |
| **Paused incremental migration** | Với **migration instance**, billing thường **dừng** khi paused |
| **Data Synchronization** | Khác migration; paused sync task có thể vẫn bị tính phí |
| **Reverse migration** | Một migration job thứ hai; incremental Running cũng phát sinh phí |
| **Data Verification row-count** | Chế độ row-count trong full verification thường miễn phí |
| **Full-field row sampling verification** | Tính phí theo dữ liệu được verify |
| **Incremental verification** | Có phí theo task; có loại vẫn tính khi pause |
| **DTS dedicated/serverless variant** | Quy tắc khác theo sản phẩm/billing plan |

**Không suy rằng đã copy dữ liệu xong là hết phí**: incremental job vẫn Running có thể bị tính phí ngay cả khi nguồn không phát thêm writes. Theo dõi forward task, reverse task và verification độc lập. Khi rollback window kết thúc, terminate/release đúng loại task sau phê duyệt.

### 15.2. Chi phí ngoài DTS

| Thành phần | Vì sao phát sinh |
| --- | --- |
| Hai database chạy song song | Source + RDS destination trong pre-cutover/hypercare |
| Source binlog retention tăng | Storage, I/O và backup/log management |
| RDS target HA + backups | Compute/storage/backup |
| Migration read/write load | Tăng IOPS/CPU/network trên source/target |
| Cross-Region/cross-account traffic | Data transfer theo route/Region/access method |
| SLS/CloudMonitor/DMS reports | Logs, query/retention, verification |
| Tair cache warming | Cache traffic và RDS fallback reads |
| Duplicate infrastructure trong rollback window | App cluster/old DB vẫn phải duy trì |
| PITR test staging instance | RDS compute/storage ngắn hạn |

### 15.3. Mô hình chi phí và lịch hủy

\[
\begin{aligned}
C_{\mathrm{migration}} &=
 C_{\mathrm{DTS\ forward\ incremental}}
 + C_{\mathrm{DTS\ reverse\ incremental}}\\
 &\quad + C_{\mathrm{verification}}
 + C_{\mathrm{source\ and\ target\ overlap}}\\
 &\quad + C_{\mathrm{backups/restore}}
 + C_{\mathrm{network/logs}}.
\end{aligned}
\]

Đây là mô hình chi phí, **không phải bảng giá**. Đơn giá theo instance class/Region/đường truyền và purchase page hiện hành. Nếu reverse migration chạy 7 ngày sau cutover, tính cả 7 ngày đó vào TCO; không nhầm đó là một chức năng rollback miễn phí.

### 15.4. Cleanup có điều kiện

Chỉ sau khi chủ sở hữu xác nhận **destination ổn định** và rollback window kết thúc:

1. Snapshot/backup và xác minh RDS target recovery.
2. Terminate/release DTS forward và reverse tasks **đúng trạng thái**, kiểm tra cost/billing.
3. Hủy data verification tasks không còn cần, theo policy.
4. Thu hồi DTS database accounts/temporary passwords.
5. Gỡ whitelist/SG rules cấp riêng cho DTS nếu không có task khác dùng.
6. Retain source database theo agreed rollback/data retention period; **không tự xóa** source shared.
7. Xác nhận monitoring dashboards và alerts đã chuyển target instance.
8. Đóng DMS ticket, cập nhật runbook/CMDB và sở hữu dữ liệu.

**Cleanup là một change riêng**, không gộp với thời điểm mở write traffic đầu tiên để tránh mất đường rollback quá sớm.

## 16. Troubleshooting: vì sao cutover thất bại?

### 16.1. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Phản ứng đầu tiên |
| --- | --- | --- |
| DTS precheck fail connection | VPC route, RDS whitelist, SG, auth, TLS | Test connectivity, inspect exact CIDR/credential |
| DTS precheck fail binlog | binlog_format/row_image/retention không đúng | Xem config, có approval mới sửa |
| Full migration rất chậm | Thiếu PK, source IOPS/network, large table | Đo CPU/IOPS, điều chỉnh DTS throttling/class |
| Source production CPU tăng khi full copy | DTS SELECT scans và metadata locks | Throttle task, chuyển off-peak, tối ưu PK |
| Full-only copy xong nhưng đích thiếu rows | App vẫn ghi source trong copy | Không cutover; migration lại có incremental |
| Destination có duplicate keys | Đích có dữ liệu cũ, conflict mode | Data verification và conflict strategy |
| Forward task Running nhưng lag tăng | Destination write capacity/binary logs/network | RDS IOPS/locks, DTS logs, latency |
| Binlog cũ đã bị xóa | Retention ngắn hơn task outage | Dừng cutover, đánh giá re-seed |
| DTS báo lag 0 nhưng tables lệch | Bảng bỏ sót, out-of-band writes, invalid DDL, missed log | Inspect selected objects, verification, source watermark |
| Có new write sessions sau freeze | Cron/worker/webhook/DMS chưa dừng | Block writer, drain và kiểm tra lại |
| Forward task đã Paused rồi operator bấm Resume | Thứ tự cutover bị phá | Freeze, incident, đánh giá consistency trước mọi hành động |
| Reverse DTS precheck fail | Destination binlog/permissions/link không hỗ trợ | NO-GO; sửa quyền hoặc đổi rollback strategy |
| Reverse DTS Running nhưng chưa có changes | Chưa có writes ở destination, metrics không rõ | Kiểm tra task role/state; test có kiểm soát |
| Spring Boot vẫn nối source | Config epoch/pool cũ/Pod chưa restart | Kiểm tra deployment, secret versions, stale sockets |
| ACK rollout tạo hai app DB writers | Rolling update thiếu freeze | Chặn business writes ngay, fence source |
| HTTP 500 sau switch | Schema/grants/SQL mode/index/cert | App logs/JDBC SQLSTATE/RDS metrics |
| TLS hostname verify lỗi | CA/endpoint khác | Update trust store, không disable TLS |
| Payment duplicate sau retry | COMMIT ambiguous, thiếu idempotency | Reconcile key/ledger, freeze side effect |
| Queue backlog nổ sau cutover | Consumers resume không giới hạn | Throttle, Hikari pool/RDS max connections |
| Tair cache còn data từ DB cũ | Cache namespace/invalidation lỗi | Versioned cache/targeted invalidation |
| Destination writes mới không về source | Reverse task lag/fail, source DDL mismatch | Stop rollback, fix reverse/reconcile |
| Source vẫn có app writes sau switch | Old worker/service account chưa fenced | Stop/fence, đối soát divergence |
| Restore snapshot làm mất đơn mới | PITR mốc cũ được dùng như production | Restore riêng, merge valid recent writes |
| Rollback code lỗi dù DB source đúng | Old app không tương thích schema hiện tại | Roll-forward hoặc schema compatibility plan |
| DTS costs không dừng | Incremental/reverse task chưa terminate | Kiểm tra DTS billing và task lifecycle |
| Không thấy Data Verification sau Completed | DTS có giới hạn task verification theo status | Tạo/duy trì validation đúng giai đoạn; manual reconciliation |

### 16.2. Cây quyết định xử lý

~~~mermaid
flowchart TD
    START["Cutover / application issue"] --> PHASE{"Đích đã có business writes?"}
    PHASE -- "Chưa" --> EARLY["Abort change, giữ source writer\nKiểm tra tasks trước mở writes"]
    PHASE -- "Có" --> CORRUPT{"Đích có dữ liệu chính xác?"}
    CORRUPT -- "Có" --> FIX{"Có thể sửa config/app ở đích?"}
    FIX -- "Có" --> FORWARD["Roll-forward, không đổi writer"]
    FIX -- "Không" --> REVERSE{"Reverse healthy và caught-up?"}
    REVERSE -- "Có" --> BACK["Freeze -> reconcile -> stop reverse\nSwitch source -> resume"]
    REVERSE -- "Không" --> HOLD["Giữ freeze -> repair/replay changes\nKHÔNG rollback mù"]
    CORRUPT -- "Không" --> PITR["Preserve evidence, PITR staging\nSelective recovery/reconciliation"]
~~~

**Quan trọng:** Quyết định rollback không phụ thuộc duy nhất vào error rate. Với dữ liệu đơn hàng/thanh toán, **một confirmed missing paid order** đã đủ để dừng cutover và bắt đầu incident.

### 16.3. DTS lỗi do schema/DDL

Nếu lúc đang full migration, DBA chạy **ALTER TABLE orders ADD UNIQUE KEY...**, DTS có thể fail hoặc bị metadata lock kéo dài. Không sửa bằng việc bỏ qua precheck:

1. Dừng mọi DDL khác; kiểm tra trạng thái transaction và locks trên source.
2. Xem DTS log/changelog và object mapping.
3. Xác định schema thực trên hai bên còn compatible không.
4. Sửa theo hướng dẫn DTS cho task type, hoặc lập task mới nếu migration object/structure không sửa được in-place.
5. Full/incremental/data verification lại những tables bị ảnh hưởng.
6. Chỉ cutover sau khi chứng minh dữ liệu khớp và reverse link tiếp tục hỗ trợ.

Tài liệu DTS có các quy trình riêng cho **events/triggers**. Không tự copy triggers sang đích quá sớm: một trigger chạy trên đích lúc DTS apply data có thể gây side effects/inconsistency.

### 16.4. DTS task bị release hoặc nguồn binlog không còn

Nếu task đã bị **Release** và source tiếp tục ghi một thời gian, tạo lại một incremental-only task **không bảo đảm bắt được toàn bộ changes bị bỏ lỡ**. Theo DTS FAQ, có trường hợp phải:

- Reconfigure **schema + full + incremental** từ đầu.
- Đặt lại destination tables trong phạm vi cho phép hoặc dùng object name mapping.
- Dùng backup/binlog/external logs để tự đối soát những thay đổi quan trọng.
- Chạy data verification trước khi cutover.

**Không xóa/recreate task ngay** khi thấy lỗi mà không lưu task ID, source offset, affected tables và forensic evidence; hành động release có thể làm mất đường resume thuận tiện.

### 16.5. Khi DTS data verification phát hiện mismatch

Một trường hợp:

~~~text
Full row count:
  Source orders = 100,000
  Dest orders   = 100,000
Incremental verification:
  12 records mismatched

Possible reasons:
  - 12 amounts differ
  - Destination app wrote outside DTS
  - Triggers or mapping changed values
  - Objects excluded from task
~~~

Quy trình:

1. Xem **View Verification Details** và downloaded report nếu có.
2. Xác định thời điểm source/dest observation có cùng watermark không.
3. Phân loại **missing row, mismatched field, extra row, schema mismatch**.
4. Ghi danh sách PKs và transaction IDs, so business ledger.
5. Không auto-execute **DELETE/UPDATE revised SQL** từ report khi chưa review.
6. Sửa nguồn đúng theo business truth; để DTS apply changes theo task khi supported hoặc sửa đích có kiểm soát sau khi task logic đã dừng.
7. Chạy verification lại và lưu kết quả.

**Incremental verification** thường chỉ kiểm tra dữ liệu thay đổi qua luồng incremental, không nhất thiết bắt được những rows bị sửa thủ công ở destination; cần thêm full verification/manual audit.

### 16.6. Cutover tới RDS mới nhưng pool quá nhiều connections

Giả sử:

~~~text
Spring Boot replicas = 30
Hikari maxPoolSize per replica = 20
Potential application connections = 600
DTS reverse + monitor + admin + batch = more connections
~~~

Sáu trăm connections là **upper bound của pool**, không phải luôn dùng hết. Khi rollout tất cả pods đồng thời, connection storm cộng thêm read replicas/proxy/new transactions có thể chạm RDS max connections.

Giải pháp:

- Giới hạn và stagger pool warmup.
- Rate limit queue consumers và webhook retries.
- So SQL execution time, lock contention, thread pool.
- Đặt deadline/connection acquisition timeout hợp lý.
- Tăng RDS spec/connection limits khi có evidence và budget.
- Không tăng đồng loạt Hikari maxPoolSize ở mọi pod khi đã chạm giới hạn.

### 16.7. Đã chuyển sang đích nhưng dữ liệu hiển thị vẫn từ nguồn

Nguyên nhân:

- Tair cache có keys chưa invalidated/versioned.
- RDS Database Proxy/read-only endpoint vẫn kết nối old cluster.
- Reporting service/DMS scheduled query chưa đổi endpoint.
- Spring Boot application properties chưa được redeploy ở mọi environment.
- DNS resolver/JVM cache, connection pool giữ socket cũ.
- BI/MaxCompute/Flink pipeline có source/sink cũ hoặc lag.

Kiểm tra data lineage và metrics theo **writer_epoch + database instance identity**, không xóa cache/dữ liệu trước khi xác định nguồn.

### 16.8. Cách xử lý khẩn cấp khi reverse không sẵn

Nếu đã ghi vào destination, reverse task fail và source chưa có các writes đó:

1. **Dừng writes**, lưu timestamp/transaction watermark và reverse error.
2. Không switch về source ngay.
3. Ưu tiên sửa vấn đề tại destination để tiếp tục dịch vụ nếu dữ liệu đúng.
4. Nếu không thể, xuất **phạm vi changed data**/transaction log ở đích, đối soát unique IDs và kiểm chứng khả năng replay về nguồn.
5. Tạo staging/correction plan, kiểm tra FK/transaction ordering.
6. Chỉ sau khi source đã có **toàn bộ accepted writes** và app schema tương thích mới được đổi writer.
7. Nếu vẫn thiếu, truyền đạt **data-loss risk** cho change commander/owner; không tuyên bố rollback PASS.

**Sự cố do cutover có thể cần roll-forward/DR hơn là rollback.** Điều quan trọng là dữ liệu đúng, không phải tuân theo một tên phương án.

## 17. Case study: RDS migration trong đợt sale

### 17.1. Bài toán thực tế

Một website nhận **200 orders/phút** ở giờ cao điểm, dữ liệu MySQL 600 GiB trên ECS, muốn chuyển sang RDS MySQL HA multi-zone. Mục tiêu:

- **Write interruption** không vượt **5 phút** trong maintenance window.
- Không mất bất kỳ accepted paid order.
- API p95 sau cutover không quá 1,5× baseline quá lâu.
- Reverse replication phục vụ rollback trong **24 giờ** nếu source còn tương thích.
- Không phát sinh double invoice/payment.

**Các con số là tình huống giả định**, không phải SLA Alibaba Cloud. Để đạt RTO 5 phút, reverse task precheck và app config phải được chuẩn bị/diễn tập rất kỹ, đồng thời thời gian thật vẫn phụ thuộc DTS/RDS/source load.

### 17.2. Timeline mẫu

| Thời gian (giả định) | Sự kiện | Gate |
| --- | --- | --- |
| T−14 ngày | RDS target + source backups/PITR + application compatibility test | G0 |
| T−7 ngày | DTS schema/full/incremental Running | G0 |
| T−2 ngày | Full verification/schema comparison, reverse link preflight | G1 |
| T−1 ngày | Rehearsal freeze/switch/rollback trên lab | G1 |
| 02:00:00 | Enable maintenance, pause consumers/cron | G2 |
| 02:00:40 | Không còn active business writes | G2 |
| 02:01:10 | DTS lag về 0, tiếp tục quan sát | G3 |
| 02:02:10 | Forward Paused, final data invariants PASS | G4 |
| 02:03:00 | Reverse incremental Running | G5 |
| 02:03:35 | Deploy new DB config, smoke | G6 |
| 02:04:00 | Open writes on RDS target | G6 |
| 02:05:00 | Verify order/payment, reverse lag healthy | G7 |
| T+24 giờ | End rollback window, cleanup theo approval | G7 |

Theo ví dụ, **write interruption** từ **02:00:00 đến 02:04:00 = 4 phút**. Tuy nhiên phần xác minh hậu cutover vẫn tiếp tục; **không gọi API đã ổn định nếu payment webhook/invoice jobs chưa được mở và kiểm chứng**. Nếu reverse setup thực tế mất 10 phút, mục tiêu 5 phút **không đạt**; phải chọn kế hoạch khác hoặc tăng downtime budget.

### 17.3. Khi nào kế hoạch phải dừng?

Giả sử 02:01:10 DTS báo lag 0 nhưng ở 02:01:25 lại hiện **1.200 records pending** do một queue writer quên pause:

- **G2 FAIL:** còn business writers.
- Không pause forward để thực hiện cutover.
- Dừng/fence writer và ghi incident.
- Chờ lag về 0 ổn định và xác nhận dữ liệu.
- Nếu vượt change window, **abort**, phục hồi writes nguồn và lập lại lịch.

**Không “bù 1.200 records sau”** nếu đó là đơn hàng/payment không thể mất, trừ khi có một durable replay/reconciliation mechanism được thiết kế từ trước.

### 17.4. Rollback khi đích đã ghi 3.000 đơn

Giả định RDS mới gặp lỗi kết nối ứng dụng sau 4 giờ. Reverse DTS healthy:

~~~text
Destination accepted writes since cutover: 3,000 orders
Reverse DTS applied changes to old source: 3,000 orders
Observed lag after freeze: 0 ms stable
Business comparison: no missing/duplicate paid orders

→ Candidate for rollback with source ownership fencing
→ Stop reverse at final boundary before resuming old source app writes
→ Monitor old source capacity and schema compatibility
~~~

Nếu reverse chỉ áp dụng **2.994** đơn và sáu đơn cuối không tìm thấy, **rollback NO-GO** cho đến khi reconciliation thành công hoặc data owner phê duyệt phương án khác với tác động đã được công bố.

### 17.5. Những con số phải có trong postmortem

| Trường | Dữ liệu cần thu |
| --- | --- |
| Planned/observed write downtime | Phút/giây có timestamp |
| Source data size / table count | GB/TB, tables, PK coverage |
| Full migration duration / rate | Thời gian, MB/s/rows/s |
| Forward lag peak/median | Giây và thời điểm |
| Last valid source transaction | Business watermark/GTID |
| Reverse task state/lag | Running/failed + catch-up |
| 5xx, p95/p99, timeouts | Theo endpoint/action |
| Orders created/paid/refunded | So ledger ở cùng cutoff |
| Database CPU/IOPS/connections | Source + dest |
| Schema mismatch/DDL issues | Chi tiết + owner |
| DTS/RDS/verification cost | Chi phí thật |
| Rolled back/forward or finalized | Quyết định và lý do |

## 18. Bài thực hành: cutover MySQL lab sang ApsaraDB RDS và thử rollback

**Phạm vi:** Chỉ thao tác trên **source/destination databases lab thuộc quyền quản lý**, không chạy lên production hay database shared. Nếu không có account/RAM approval/budget, hoàn thành các bước bằng **sơ đồ, bản cấu hình và bảng quan sát giả lập**, không cần mua DTS/RDS.

### 18.1. Bối cảnh

Có:

- **Source:** MySQL chạy trên ECS lab hoặc một RDS MySQL lab cũ.
- **Destination:** RDS MySQL lab mới, engine/version được DTS hỗ trợ.
- **Application:** Spring Boot orders-api lab trên ECS/ACK; có background worker và cache giả.
- **DTS:** một task forward **Schema + Full + Incremental Data Migration**, sau đó một task reverse **Incremental only**.
- **Monitoring:** RDS metrics, DTS task metrics, Spring Boot/Hikari metrics và SQL queries.

Mục tiêu:

| Tiêu chí | Yêu cầu bài lab |
| --- | --- |
| Cutover correctness | Không mất accepted orders |
| Idempotency | Cùng key không tạo 2 orders |
| Single-writer | Không có writes app đồng thời trên hai DB |
| Source/dest comparison | Row count và aggregate đúng theo cutoff |
| Reverse task | Running trước khi app bắt đầu ghi đích |
| Rollback | Mọi post-cutover accepted writes tồn tại ở source trước mở lại |
| Security | VPC/private path, least privilege, TLS khi cần |
| Recovery | Có backup/PITR hoặc plan tương đương |
| Billing | Có dự toán DTS+RDS+verification+reverse overlap |
| Observability | Có timeline, logs, metrics, quyết định từng gate |

Các số mục tiêu chỉ phục vụ lab, **không phải SLA hoặc default của Alibaba Cloud**.

### 18.2. Nhiệm vụ A — Tạo schema lab với business key ổn định

Để minh họa idempotency và verification, trên **source DB lab được cấp quyền**:

~~~sql
-- Chỉ thực thi trên DATABASE LAB, không chạy trên production.
CREATE DATABASE IF NOT EXISTS shop_cutover_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE shop_cutover_lab;

CREATE TABLE orders_lab (
  order_id BIGINT NOT NULL AUTO_INCREMENT,
  idempotency_key VARCHAR(100) NOT NULL,
  customer_id BIGINT NOT NULL,
  status VARCHAR(20) NOT NULL,
  amount DECIMAL(14, 2) NOT NULL,
  currency CHAR(3) NOT NULL DEFAULT 'VND',
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (order_id),
  UNIQUE KEY uk_orders_idempotency (idempotency_key)
) ENGINE=InnoDB;

CREATE TABLE order_items_lab (
  item_id BIGINT NOT NULL AUTO_INCREMENT,
  order_id BIGINT NOT NULL,
  sku VARCHAR(100) NOT NULL,
  quantity INT NOT NULL,
  unit_price DECIMAL(14, 2) NOT NULL,
  PRIMARY KEY (item_id),
  KEY idx_items_order_id (order_id),
  CONSTRAINT fk_items_orders_lab FOREIGN KEY (order_id)
    REFERENCES orders_lab (order_id)
) ENGINE=InnoDB;

CREATE TABLE payment_events_lab (
  payment_event_id BIGINT NOT NULL AUTO_INCREMENT,
  event_key VARCHAR(120) NOT NULL,
  order_id BIGINT NOT NULL,
  amount DECIMAL(14, 2) NOT NULL,
  event_type VARCHAR(40) NOT NULL,
  PRIMARY KEY (payment_event_id),
  UNIQUE KEY uk_payment_event_key (event_key)
) ENGINE=InnoDB;
~~~

**Thiết kế này minh họa**, chưa có mọi ràng buộc nghiệp vụ, không phải schema thanh toán production. Mỗi bảng có PK/unique để thuận tiện **DTS incremental verification**; các events có **event_key** riêng để chống double processing.

### 18.3. Nhiệm vụ B — Tạo dữ liệu giả và xác minh invariant

~~~sql
-- Chỉ chạy trong database LAB đã được tạo ở bước A.
USE shop_cutover_lab;

INSERT INTO orders_lab
  (idempotency_key, customer_id, status, amount, currency)
VALUES
  ('CUTOVER-001', 101, 'PAID', 250000.00, 'VND'),
  ('CUTOVER-002', 102, 'PAID', 180000.00, 'VND'),
  ('CUTOVER-003', 103, 'PENDING', 120000.00, 'VND');

INSERT INTO order_items_lab (order_id, sku, quantity, unit_price)
SELECT order_id, 'SKU-001', 1, amount
FROM orders_lab;

INSERT INTO payment_events_lab
  (event_key, order_id, amount, event_type)
SELECT CONCAT('PAY-', idempotency_key), order_id, amount, 'CAPTURE'
FROM orders_lab WHERE status = 'PAID';

-- Truy vấn đối soát, dùng trên source và destination.
SELECT COUNT(*) AS orders_count,
       COUNT(DISTINCT idempotency_key) AS unique_requests,
       COALESCE(SUM(CASE WHEN status='PAID'
                         THEN amount ELSE 0 END), 0) AS paid_amount
FROM orders_lab;

SELECT COUNT(*) AS items_count FROM order_items_lab;
SELECT COUNT(*) AS payments_count FROM payment_events_lab;
~~~

Expected baseline từ ba orders:

~~~text
orders_count       = 3
unique_requests    = 3
paid_amount        = 430000.00 VND
items_count        = 3
payments_count     = 2
~~~

**Không giả định dòng auto_increment luôn nhận order_id = 1,2,3** nếu bảng lab đã có dữ liệu. Chỉ so số/count/IDs đã quan sát thực. Nếu lặp script sẽ gặp unique constraint, không bỏ qua bằng cách DELETE dữ liệu ngoài lab.

### 18.4. Nhiệm vụ C — Kiểm tra migration prerequisites

Trên source và destination lab, ghi:

~~~sql
SELECT @@version, @@time_zone, @@sql_mode;
SHOW GLOBAL VARIABLES LIKE 'binlog_format';
SHOW GLOBAL VARIABLES LIKE 'binlog_row_image';
SHOW GLOBAL VARIABLES LIKE 'log_bin';
SHOW PROCESSLIST;
~~~

Điền bảng:

| Điều kiện | Source | Destination | Đạt? |
| --- | --- | --- | --- |
| Engine / version | ... | ... | ... |
| Charset/collation | ... | ... | ... |
| PK/unique keys | 3/3 tables | Chưa copy | ... |
| Binlog ROW + FULL | ... | Dùng cho reverse | ... |
| Binlog retention | ... | ... | ... |
| DTS source account grants | ... | Reverse source grants | ... |
| DTS destination grants | ... | Forward destination grants | ... |
| Network VPC/whitelist | ... | ... | ... |
| Data backup/PITR | ... | ... | ... |
| SQL app user permissions | ... | ... | ... |

Nếu binlog/engine không phù hợp, **không bypass precheck**. Ghi blocker hoặc kế hoạch xin DBA thay đổi.

### 18.5. Nhiệm vụ D — Tạo DTS forward task

Từ **DTS console → Data Migration → Create Task** hoặc lối đi DMS tương ứng:

1. Chọn đúng Region cho DTS task.
2. Chọn **MySQL source** (ECS self-managed/RDS lab) và **RDS MySQL destination**.
3. Cấu hình account/endpoint/access method/TLS đúng loại.
4. Chạy **Test Connectivity**; review whitelist/SG rules DTS thêm.
5. Chọn **Schema Migration + Full Data Migration + Incremental Data Migration**.
6. Chọn đúng **shop_cutover_lab** và các bảng, không chọn schema production khác.
7. Chọn conflict handling an toàn **Precheck and Report Errors**; không Ignore Errors vô điều kiện.
8. Chạy **Precheck** đến khi PASS, phân loại warnings.
9. Chọn instance class/billing method và **Start** task khi được phép.
10. Theo dõi từng phase: schema → full → incremental.

Đối với migration MySQL cặp khác hoặc engine khác, menu/options có thể khác. **Đọc phần Limits trong trang cấu hình DTS của chính task**, không sử dụng blind-copy lệnh/setting từ bài học.

### 18.6. Nhiệm vụ E — Thử incremental CDC trước freeze

Khi task đã ở **Incremental Data Migration**:

~~~sql
-- Trên SOURCE lab khi còn là writer chính:
START TRANSACTION;
INSERT INTO shop_cutover_lab.orders_lab
  (idempotency_key, customer_id, status, amount, currency)
VALUES
  ('CUTOVER-004', 104, 'PAID', 150000.00, 'VND');

INSERT INTO shop_cutover_lab.order_items_lab
  (order_id, sku, quantity, unit_price)
SELECT order_id, 'SKU-004', 1, amount
FROM shop_cutover_lab.orders_lab
WHERE idempotency_key = 'CUTOVER-004';

INSERT INTO shop_cutover_lab.payment_events_lab
  (event_key, order_id, amount, event_type)
SELECT 'PAY-CUTOVER-004', order_id, amount, 'CAPTURE'
FROM shop_cutover_lab.orders_lab
WHERE idempotency_key = 'CUTOVER-004';
COMMIT;
~~~

Trong DTS console:

1. Ghi latency/phase/offset trước INSERT.
2. Sau INSERT, chờ row với key **CUTOVER-004** xuất hiện trên **destination**.
3. Kiểm tra đúng amount, currency, status.
4. Ghi thời gian từ source COMMIT đến dest visibility (một quan sát lab, không là SLA).
5. Khi DTS lag tăng, thử giới hạn throughput/quan sát RDS CPU trong môi trường lab, không tạo tải lớn.

**Expected paid amount sau E:** 430000 + 150000 = **580000 VND**. Có thể xuất hiện trễ ở destination do incremental lag; chỉ so tại điểm sync hợp lệ.

### 18.7. Nhiệm vụ F — Freeze/Drain và final verification

Ở môi trường **lab**, ngừng API/mock consumers:

1. Bật write-maintenance.
2. Dừng tạo SQL INSERT/UPDATE/DELETE vào nguồn.
3. SHOW PROCESSLIST, đợi business write transactions = 0.
4. Ghi cutoff key **CUTOVER-004**, rows total và paid amount.
5. Chờ DTS incremental lag về 0 ổn định theo hướng dẫn.
6. Chạy source/dest comparison và lưu query result screenshots/redacted logs.
7. Nếu mismatch, đặt **NO-GO** và điều tra; không tạm bỏ qua.

Khi PASS, trên DTS console **Pause forward migration** theo quy trình cutover. **Không tự Resume** task này khi đã dùng nó làm ranh giới chuyển ownership.

### 18.8. Nhiệm vụ G — Reverse incremental trước khi mở writes đích

1. App vẫn **frozen**.
2. Thiết lập reverse DTS từ **RDS đích → nguồn cũ**, chỉ **Incremental Data Migration**.
3. Giữ nguyên baseline data ở nguồn; không chạy full reverse migration.
4. Cho phép kỹ thuật **DTS reverse** ghi vào source, nhưng giữ app source writes bị fence.
5. Test connectivity/precheck, start và chờ Reverse task **Running**.
6. Nếu link không được hỗ trợ, kết luận **NO-GO nếu rollback là yêu cầu bắt buộc**, trình bày phương án khác.

Sau đó mới được mở đường ghi ứng dụng sang RDS đích.

### 18.9. Nhiệm vụ H — Chuyển config, smoke và dữ liệu sau cutover

Trên Spring Boot lab:

1. Đổi URL datasource/secret sang RDS destination.
2. Khởi động lại connection pool/Pod mới khi writes vẫn frozen.
3. Thử SELECT để xác nhận đúng target.
4. Mở writes ở đích, chỉ một app writer epoch.
5. Chạy:

~~~sql
-- Chạy trên DESTINATION lab sau khi GO, không chạy trên nguồn cũ.
START TRANSACTION;
INSERT INTO shop_cutover_lab.orders_lab
  (idempotency_key, customer_id, status, amount, currency)
VALUES
  ('CUTOVER-POST-001', 201, 'PAID', 75000.00, 'VND');

INSERT INTO shop_cutover_lab.order_items_lab
  (order_id, sku, quantity, unit_price)
SELECT order_id, 'SKU-POST-001', 1, amount
FROM shop_cutover_lab.orders_lab
WHERE idempotency_key = 'CUTOVER-POST-001';

INSERT INTO shop_cutover_lab.payment_events_lab
  (event_key, order_id, amount, event_type)
SELECT 'PAY-CUTOVER-POST-001', order_id, amount, 'CAPTURE'
FROM shop_cutover_lab.orders_lab
WHERE idempotency_key = 'CUTOVER-POST-001';
COMMIT;
~~~

6. Chờ reverse DTS apply change về source cũ.
7. Đối chiếu **CUTOVER-POST-001** hiện diện ở cả hai DB sau khi reverse caught-up.
8. Kiểm tra không có app business session ghi source.
9. Kiểm tra RDS backup/PITR tại đích.

**Expected paid amount:** 580000 + 75000 = **655000 VND** khi tất cả writes đã được đồng bộ. Bài lab có thể nêu thêm thời gian reverse propagation và số errors.

### 18.10. Nhiệm vụ I — Thử rollback có dữ liệu mới ở đích

**Chỉ trên lab và có approval**:

1. Mô phỏng lỗi ứng dụng không tương thích ở đích (ví dụ mock readiness fail), không phá RDS.
2. Đặt đích về **write-maintenance mode**.
3. Đợi in-flight transactions drain, xác nhận không còn business write ở đích.
4. Chờ reverse DTS lag=0/không có error và source chứa **CUTOVER-POST-001**.
5. So aggregate cả hai: 5 orders, paid amount 655000 VND.
6. Tại boundary, kết thúc/pause reverse task có kiểm soát để không còn writes từ đích đè lên source.
7. Đổi app datasource về nguồn; xác minh config epoch và single-writer.
8. Mở writes nguồn; thử một POST với **idempotency key mới**.
9. Đo app recovery, mọi business invariant; ghi rõ task không được Resume.

**Nếu source thiếu CUTOVER-POST-001 hoặc không hợp schema, rollback không đạt**. Phải sửa/replay/reconcile trước khi mở writes, hoặc chọn roll-forward đích.

### 18.11. Nhiệm vụ J — Đánh giá rollback khi reverse bị lỗi

Chỉ **mô phỏng trên giấy** tình huống reverse task bị mất log hoặc fail, không cố ý xóa binlog trên cloud thật:

~~~text
Destination created:
  CUTOVER-POST-001
  CUTOVER-POST-002
  CUTOVER-POST-003

Source after reverse:
  CUTOVER-POST-001
  CUTOVER-POST-002
  (missing CUTOVER-POST-003)
~~~

Người học trả lời:

- Có thể đổi app về source và tuyên bố rollback thành công không?
- Cần export/replay/correct data nào, lấy business IDs từ đâu?
- Nếu writes mới tại đích vẫn tiếp tục thì RPO có bị phá không?
- Vì sao giải pháp sửa RDS đích **roll-forward** có thể hợp lý hơn?
- Bằng chứng nào đủ để DBA ký GO rollback?

**Đáp án định hướng:** Không switch khi source còn missing accepted writes. Dừng writes, tìm nguyên nhân lag/gap, khôi phục/reconcile toàn bộ transaction hợp lệ, xác minh rồi mới cân nhắc rollback.

### 18.12. Nhiệm vụ K — Simulate restore từ PITR trên giấy

Tạo tình huống: có job UPDATE sai bảng vào **10:10**, tiếp theo ứng dụng hợp lệ tạo thêm 50 orders. Hãy thiết kế:

1. Timestamp/transaction ID phát sinh lỗi.
2. Backup/log retention và RDS instance mới để PITR về trước 10:10.
3. Cách kiểm tra source-of-truth/restore rows.
4. Cách bảo toàn 50 orders hợp lệ sau lỗi.
5. DMS Data Tracking hoặc correction SQL có review.
6. Chi phí restore instance và cleanup.

Không thực hiện **UPDATE sai thật** hoặc restore overwrite DB đang phục vụ để hoàn thành bài học.

### 18.13. Nhiệm vụ L — Báo cáo metrics và chi phí

| Metric | Trước cutover | Freeze | Destination active | Sau rollback |
| --- | --- | --- | --- | --- |
| Business writer DB | Source | None | Destination | Source |
| DTS forward state | Running | Paused | Paused/terminated | Not resumed |
| DTS reverse state | None | Running | Running | Paused/terminated after catch-up |
| RDS connection count | Điền | Điền | Điền | Điền |
| DTS lag (ms) | Điền | Điền | Điền | Điền |
| Orders count | 4 | 4 | 5 | 5 |
| Paid amount VND | 580000 | 580000 | 655000 | 655000 |
| Order items count | 4 | 4 | 5 | 5 |
| Payment events count | 3 | 3 | 4 | 4 |
| Hikari pending | Điền | Điền | Điền | Điền |
| HTTP 5xx/503 | Điền | Điền | Điền | Điền |
| Reverse data mismatch | N/A | N/A | 0 sau catch-up | 0 |
| Task/billing owner | Điền | Điền | Điền | Điền |

**Bảng số orders và amount là expectation khi script lab chạy đúng một lần.** Nếu key đã tồn tại từ lần test trước, cần đánh giá lại baseline, không tự DELETE dữ liệu ngoài phạm vi lab.

### 18.14. Checklist kết thúc lab

- [ ] Tạo được schema MySQL lab với PK/unique và seed data giả.
- [ ] Mô tả đúng nguồn/đích và các database writers.
- [ ] DTS forward schema/full/incremental precheck PASS hoặc có kế hoạch thay thế nếu không có cloud.
- [ ] Đo source/dest comparison và nêu giới hạn verification.
- [ ] Freeze toàn bộ business writes trước khi pause DTS.
- [ ] Reverse migration incremental Running trước khi app ghi đích.
- [ ] Spring Boot kết nối được tới RDS đích bằng credentials phù hợp.
- [ ] Không có double writes, duplicate orders hay missing accepted payment.
- [ ] Rollback chỉ sau reverse caught-up + data reconciliation.
- [ ] Hiểu khi nào chọn roll-forward hoặc PITR thay vì rollback mù.
- [ ] Có RTO/RPO đo thực tế/giả định được đánh dấu rõ.
- [ ] Tính phí DTS reverse/verification và hủy resources có ownership rõ.

**Tiêu chí đạt:** Báo cáo có **sơ đồ kiến trúc, bảng preflight, runbook GO/NO-GO, SQL/data verification, timeline, rollback decision, quan sát RTO/RPO, ma trận quyền và cost estimate**. Nếu là mô phỏng, phải ghi rõ chưa thực hiện live migration.

## 19. Câu hỏi tự kiểm tra

**1. Vì sao cutover database không chỉ là thay JDBC connection string?**

Vì còn writers nền, transactions đang chạy, CDC lag, data verification, cache, queues, credentials, connection pools và data ownership. Chỉ đổi URL có thể để hai app cùng ghi hai DB hoặc làm mất writes chưa replicate.

**2. Chọn các loại migration DTS nào để giảm downtime?**

Trong mô hình MySQL thông thường: **Schema Migration + Full Data Migration + Incremental Data Migration**. Sau khi full copy xong, incremental tiếp tục áp changes trong khi nguồn còn phục vụ.

**3. Nếu chỉ chọn Full Data Migration, có thể tiếp tục ghi nguồn trong lúc copy không?**

Không nếu cần consistency mà không có cơ chế ghi lại changes. Dữ liệu ghi trong quá trình copy có thể không có ở đích. Phải freeze trước full-only migration.

**4. DTS Data Migration và DTS Data Synchronization có hoàn toàn giống nhau không?**

Không. Hai loại task có mục tiêu, khả năng thay objects và billing/lifecycle khác nhau. Data migration không tự chuyển thành data synchronization.

**5. Trong preflight MySQL, vì sao cần binlog_format=ROW và binlog_row_image=FULL?**

Để DTS incremental migration đọc đủ row-level changes theo yêu cầu connector; thiếu có thể làm precheck fail hoặc data gaps.

**6. DTS khuyến nghị giữ MySQL binlog bao lâu?**

Theo giới hạn MySQL source 2026: **RDS MySQL ít nhất 3 ngày, khuyến nghị 7 ngày; self-managed MySQL ít nhất 7 ngày**. Cần tăng nếu outage/backlog vượt window.

**7. Tại sao bảng thiếu PK/unique khó migrate/verify?**

Khó chia chunk/định danh rows; DTS có thể copy chậm, trùng records hoặc bỏ incremental verification/full verification trên bảng lớn.

**8. Có thể chạy DDL trên nguồn trong schema/full migration không?**

Không nên. DDL thay cấu trúc trong giai đoạn đó có thể gây DTS task failure/metadata lock và schema mismatch.

**9. Có được ghi vào destination khi forward DTS vẫn đang chạy không?**

Không đối với selected migration objects nếu chưa cutover. Writes ở destination có thể bị DTS overwrite hoặc tạo PK conflicts/data divergence.

**10. Trước khi freeze, lag dưới 5 giây có đủ để mở writes trên đích không?**

Chưa. Phải freeze toàn bộ app writers, drain transactions, chờ DTS catch-up ổn định gần 0, pause forward và bảo đảm reverse path Running, sau đó mới switch.

**11. Vì sao phải kiểm tra SHOW PROCESSLIST sau stop application?**

Để phát hiện sessions/transactions có thể còn chạy hoặc writer ngoài luồng. Tuy nhiên đây chỉ là snapshot; cần kết hợp fencing/monitoring và phân biệt DTS sessions.

**12. Vì sao không Resume forward migration đã Paused làm mốc cutover?**

Theo tài liệu DTS, resume task ở trạng thái này có thể gây data inconsistency khi writer ownership đã đổi. Cần tuân quy trình cutover và xử lý task cũ riêng.

**13. Trong quy trình reverse migration sau cutover MySQL, chọn loại migration nào?**

**Chỉ Incremental Data Migration** cho hướng đích mới → nguồn cũ, sau khi xác nhận baseline nguồn vẫn hợp lệ và link/connector hỗ trợ.

**14. Đã cho reverse DTS ghi vào nguồn cũ thì có thể cho ứng dụng cũ ghi nguồn không?**

Không. DTS reverse là **technical replication writer** được kiểm soát; chỉ database đích được business apps ghi trong giai đoạn destination-active.

**15. Rollback trước khi đích nhận business write khác rollback sau khi đã nhận business write ra sao?**

Trước write, source vẫn có bản dữ liệu chính thức và thường có thể abort đơn giản. Sau write, phải đưa tất cả changes từ destination về source và reconcile, hoặc chọn roll-forward.

**16. Reverse DTS Running có đủ chứng minh rollback an toàn không?**

Không. Cần chứng minh reverse applied đầy đủ tới cutoff, không có errors/lag gaps, dữ liệu và business invariants khớp, source schema/app vẫn compatible và không có dual writes.

**17. Nếu reverse DTS thiếu sáu orders mới nhưng app cần rollback ngay, phải làm gì?**

**Không rollback mù**. Freeze writes, sửa reverse/replay/đối soát missing transactions hoặc roll-forward destination; chỉ mở source khi RPO/data owner cho phép.

**18. Có phải backup/PITR sẽ tự undo mọi lỗi dữ liệu xảy ra sau cutover?**

Không. PITR khôi phục DB về một thời điểm, có thể bỏ mất writes hợp lệ xảy ra sau thời điểm đó. Nên restore staging/new instance rồi merge/correction.

**19. DMS rollback ticket và DTS reverse migration khác nhau gì?**

DMS rollback ticket hỗ trợ hoàn tác một số SQL data changes; DTS reverse migration áp incremental changes từ DB đích mới về nguồn cũ khi cutover theo kiến trúc hỗ trợ.

**20. Vì sao hai bảng COUNT(*) bằng nhau vẫn chưa chứng minh dữ liệu khớp?**

Rows có thể khác nội dung, sai amount/status, hoặc một row thiếu và một row thừa. Cần field-level/PK comparison và business invariants.

**21. DTS Data Verification có kiểm được mọi bảng không PK không?**

Không. Một số kiểu verification bỏ qua tables lớn thiếu PK/unique (ví dụ trên 10.000 rows) và incremental verification yêu cầu unique key.

**22. Incremental verification có bắt mọi update thủ công trên đích không?**

Không nhất thiết. Tài liệu nêu incremental verification chủ yếu theo changes của incremental task; destination writes ngoài luồng phải có kiểm tra khác.

**23. Vì sao không dùng một lần DTS lag=0 làm điều kiện GO?**

Lag có thể thoáng qua, một số writes không thuộc selected objects, còn sessions/queue chưa drain hoặc verification chưa xong. Chờ ổn định và đối chiếu cutoff.

**24. Với Spring Boot trên ACK, rolling update có thể gây dual writers như thế nào?**

Pod cũ còn kết nối DB nguồn trong khi pod mới đã ghi DB đích. Phải freeze writes, drain old Pods và bảo đảm writer epoch đồng bộ trước mở writes.

**25. HikariCP sẽ tự chuyển mọi connection hiện có sau khi DNS đổi chứ?**

Không. Socket cũ vẫn có thể mở hoặc stale; cần refresh/recreate connection pools và validate DB identity, network/TLS.

**26. Một COMMIT timeout khi cutover có nghĩa transaction chắc chắn rollback không?**

Không. COMMIT có thể đã thành công nhưng response mất. Dùng idempotency key và query outcome để tránh tạo đơn/charge trùng.

**27. Vì sao cần pause Kafka/RocketMQ consumers và cron jobs khi freeze?**

Vì các background writers có thể tiếp tục ghi DB cũ sau khi HTTP API đã dừng. Chúng còn phải resume theo config/offset đúng để tránh duplicate side effects.

**28. Reverse data migration có tự undo UPDATE sai gây corruption không?**

Không. Nó replicate committed changes, kể cả changes sai. Muốn sửa logic cần DMS tracking, correction hoặc PITR/restore với merge.

**29. Điểm khác nhau giữa RTO và RPO?**

RTO là thời gian dịch vụ được phép ngừng; RPO là mức dữ liệu được phép mất. RTO ngắn không biện minh cho mất accepted paid orders khi RPO yêu cầu 0.

**30. Vì sao rollback window có chi phí dù công việc copy đã hoàn tất?**

Vì cần giữ source/target đồng thời, DTS reverse incremental running, backups, verification, network và monitoring; migration incremental có tính phí theo task.

**31. DTS schema/full migration có tính phí giống incremental không?**

Theo billing DTS migration 2026, schema/full thường miễn phí riêng; incremental migration pay-as-you-go khi running. Đồng bộ (synchronization) và verification có quy tắc khác.

**32. Có thể xóa mọi DTS whitelist rules ngay khi mở traffic trên đích không?**

Không nếu reverse task còn cần kết nối. Thu hồi theo owner/lifecycle sau khi reverse/verification đã kết thúc và được phê duyệt.

**33. Tại sao cần giữ old schema backward compatible trong hypercare?**

Rollback code/data về source cũ có thể thất bại nếu thay đổi destructive DDL đã làm source không nhận được reverse updates hoặc app cũ không còn hiểu schema.

**34. Có nên dùng MAX(order_id) làm mốc chứng minh không mất thanh toán không?**

Không đủ. AUTO_INCREMENT có gaps và có thể không phản ánh toàn bộ transactions; dùng idempotency IDs/ledger entries và data verification.

**35. Nếu chỉ lỗi secret/certificate của DB mới, ưu tiên rollback dữ liệu hay roll-forward?**

Nếu data ở đích đúng và có thể sửa nhanh, **roll-forward config/TLS** thường ít rủi ro hơn chuyển hàng nghìn new writes ngược về source.

**36. Cutover thành công có nghĩa được xóa source DB ngay không?**

Không. Cần hypercare, hết rollback/retention window, backup restore test, chấm dứt DTS reverse, security/billing cleanup theo approval.

## 20. Thuật ngữ

| Thuật ngữ | Giải nghĩa |
| --- | --- |
| **Cutover** | Thời điểm/quy trình chuyển business writes sang database mới |
| **Rollback** | Khôi phục trạng thái/direction khi thay đổi thất bại |
| **Roll-forward** | Sửa lỗi tại đích mới để tiếp tục dùng đích |
| **Source / Destination** | Database nguồn / database đích của migration |
| **Single Writer** | Chỉ một primary/đích được business application ghi |
| **Write Freeze** | Chặn ghi mới trong maintenance window |
| **Quiesce/Drain** | Đợi requests/transactions đã bắt đầu kết thúc |
| **Fencing** | Kỹ thuật ngăn writer cũ gây side effects |
| **Split-brain** | Hai nơi đồng thời được coi là writer hợp lệ |
| **Change Window** | Khoảng thời gian được phê duyệt để triển khai |
| **Change Commander** | Người điều phối GO/NO-GO/rollback |
| **DTS** | Alibaba Cloud Data Transmission Service |
| **DMS** | Alibaba Cloud Data Management Service |
| **Schema Migration** | Di chuyển definitions/metadata được hỗ trợ |
| **Full Data Migration** | Sao chép dữ liệu lịch sử ban đầu |
| **Incremental Migration** | Sao chép changes từ log nguồn theo thời gian |
| **Reverse Migration** | Sao chép data mới từ đích về nguồn cũ |
| **CDC** | Change Data Capture, đọc thay đổi database |
| **MySQL Binlog** | Binary log ghi các thay đổi của MySQL |
| **binlog_format ROW** | Dạng ghi binary log theo row changes |
| **binlog_row_image FULL** | Ghi hình ảnh row theo cấu hình DTS yêu cầu |
| **GTID/Offset** | Marker vị trí transaction/log trong DB |
| **Replication Lag** | Độ trễ giữa committed changes và nơi nhận |
| **Watermark/Cutoff** | Mốc xác định phạm vi giao dịch cần đối soát |
| **Precheck** | Kiểm tra điều kiện DTS trước khi chạy |
| **Data Verification** | Kiểm tra chênh lệch schema/dữ liệu |
| **Business Invariant** | Điều kiện nghiệp vụ phải luôn đúng |
| **Idempotency Key** | Khóa chống xử lý trùng ý định nghiệp vụ |
| **Ambiguous Commit** | COMMIT có thể thành công nhưng response mất |
| **Outbox/Inbox** | Bản ghi sự kiện/đầu vào giúp xử lý event nhất quán |
| **HikariCP** | JDBC connection pool phổ biến trong Spring Boot |
| **RDS Internal Endpoint** | Hostname RDS dùng trong mạng private |
| **VPC/vSwitch/SG** | Mạng riêng, subnet và nhóm bảo mật |
| **RPO** | Recovery Point Objective: mức mất dữ liệu chấp nhận |
| **RTO** | Recovery Time Objective: thời gian phục hồi chấp nhận |
| **PITR** | Point-in-Time Recovery: khôi phục tới thời điểm cụ thể |
| **Data Tracking** | DMS truy vết DML qua binlog trong window hỗ trợ |
| **Rollback Ticket** | DMS ticket có SQL/script phục hồi thay đổi |
| **Hypercare** | Giai đoạn giám sát chặt sau cutover |
| **CloudMonitor/SLS/ARMS** | Metrics, logs và application performance |
| **ActionTrail** | Ghi lại cloud control-plane API actions |
| **Source of Truth** | Nguồn dữ liệu được công nhận là chính thức |
| **Schema Evolution** | Thay đổi cấu trúc dữ liệu theo thời gian |
| **Dual Write** | Application ghi hai database, cần consistency thiết kế |
| **DR** | Disaster Recovery, phục hồi sau thảm họa |

## Tài liệu tham khảo chính thức

Các liên kết dưới đây thuộc **Alibaba Cloud Documentation Center**, ưu tiên bài được cập nhật trong **năm 2026**. Phạm vi được minh họa chủ yếu là **MySQL-to-MySQL DTS Data Migration**. Với PostgreSQL/SQL Server/Oracle hoặc engine khác, cần kiểm tra **supported links, version, privileges, schema mapping, replication mechanism và reverse capabilities** riêng. Quy trình console, instance class, giá và khả năng verification có thể thay đổi theo Region.

1. [DTS – Workload switchover procedure (20/06/2026)](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1).
2. [DTS – Switch workloads and rollback solution (12/10/2026)](https://www.alibabacloud.com/help/en/dts/use-cases/switch-workloads-to-the-destination-database).
3. [DTS – Configure data migration in new console](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-migration-task-using-the-new-dts-console).
4. [DTS – Create data migration in previous console](https://www.alibabacloud.com/help/en/dts/getting-started/create-a-data-migration-task).
5. [DTS – Data migration guide and stages](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task).
6. [DTS – Supported data migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios).
7. [DTS – MySQL source precautions and limits](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-migrating-data-from-a-mysql-database).
8. [DTS – Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification).
9. [DTS – View data verification details](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details).
10. [DTS – What is data verification](https://www.alibabacloud.com/help/en/dts/user-guide/what-is-data-verification).
11. [DTS – Troubleshoot data verification problems](https://www.alibabacloud.com/help/en/dts/support/data-validation-problem-set).
12. [DTS – Data migration issues and troubleshooting](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues).
13. [DTS – Migration and synchronization share the same source](https://www.alibabacloud.com/help/en/dts/support/data-synchronization-and-migration-share-the-same-source).
14. [DTS – Enable throttling for data migration](https://www.alibabacloud.com/help/en/dts/user-guide/enable-throttling-for-data-migration).
15. [DTS – Stop an incremental data migration task](https://www.alibabacloud.com/help/en/dts/user-guide/stop-a-data-migration-task).
16. [DTS – Reconfigure or reset a task](https://www.alibabacloud.com/help/en/dts/user-guide/reset-a-dts-instance).
17. [DTS – Configure triggers migration](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-or-migrate-triggers-from-the-source-database).
18. [DTS – Synchronize or migrate database events](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-or-migrate-events-from-the-source-database).
19. [DTS – Billable items (12/10/2026)](https://www.alibabacloud.com/help/en/dts/product-overview/billable-items).
20. [DTS – Billing overview](https://www.alibabacloud.com/help/en/dts/product-overview/billing-overview).
21. [DTS – Billing methods](https://www.alibabacloud.com/help/en/dts/product-overview/billing-methods).
22. [DTS – Data verification billing](https://www.alibabacloud.com/help/en/dts/user-guide/billing-method-of-data-verification).
23. [ApsaraDB RDS MySQL – Restore full data to a new instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance).
24. [DMS – Standard data change and rollback ticket](https://www.alibabacloud.com/help/en/dms/change-regular-data).
25. [DMS – Data tracking through MySQL binlog](https://www.alibabacloud.com/help/en/dms/data-tracking).
26. [DMS – Overview of data migration solutions](https://www.alibabacloud.com/help/en/dms/overview-of-data-migration-solutions).
27. [DTS – Configure a migration task in a dedicated cluster](https://www.alibabacloud.com/help/en/dts/user-guide/configure-a-data-migration-task).
28. [DTS – Database connectivity troubleshooting](https://www.alibabacloud.com/help/en/dts/support/database-connection-issues).

**Ghi nhớ:** **Cutover thành công khi quyền business write đã chuyển đúng một nơi, dữ liệu được đối soát và ứng dụng phục vụ đúng nghiệp vụ—not chỉ khi DTS báo Complete hay RDS Running.** Trước khi chuyển, cần **full + incremental, precheck, data verification, write freeze và drain**; tại thời điểm chuyển phải **pause forward đúng mốc, start reverse incremental, đổi app config có kiểm soát**; sau chuyển cần **monitor reverse lag, payment/order invariants và chi phí**. Khi rollback, **không đưa ứng dụng về nguồn cũ nếu chưa chứng minh mọi accepted writes trên đích đã về đầy đủ**. Với lỗi logic, dùng **PITR/DMS correction có chọn lọc**, không xóa dữ liệu hợp lệ mới phát sinh.
