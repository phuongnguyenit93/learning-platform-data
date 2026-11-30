# Data Transmission Service và lựa chọn migration hoặc synchronization

## 1. Bối cảnh: chuyển cơ sở dữ liệu hay duy trì luồng dữ liệu?

Một nền tảng bán hàng viết bằng Spring Boot đang chạy trên máy chủ tự quản trị, lưu đơn hàng trong MySQL. Doanh nghiệp muốn chuyển ứng dụng sang Alibaba Cloud: frontend và API chạy trên ECS/ACK, dữ liệu giao dịch chuyển vào **ApsaraDB RDS for MySQL**, sau đó một số sự kiện đơn hàng cần được chuyển tiếp để phục vụ phân tích trên **AnalyticDB/MaxCompute**. Nhóm kỹ thuật cân nhắc dùng **Data Transmission Service (DTS)**, nhưng có ba mục tiêu **khác nhau**:

1. **Chuyển hẳn nguồn dữ liệu** từ MySQL cũ sang RDS mới, sau đó ứng dụng chỉ ghi RDS mới: đây là **data migration** có thời điểm chuyển đổi (cutover).
2. **Duy trì dữ liệu giữa hai hệ thống** trong thời gian dài để dự phòng, phân tích, chia tải báo cáo hoặc kết nối khu vực: đây là **data synchronization**.
3. **Nhận các thay đổi của cơ sở dữ liệu như một dòng sự kiện** để xử lý bất đồng bộ, cập nhật cache hay gửi sang hệ thống khác: đây là **change tracking / data subscription**.

Ba mục tiêu có thể dùng các thành phần DTS gần giống nhau nhưng **lifecycle, topology, trách nhiệm ứng dụng, cách tính phí và rủi ro tính nhất quán khác nhau**. Một migration task có incremental phase kéo dài trông giống đồng bộ liên tục; nó vẫn không tự biến thành một synchronization task quản trị lâu dài.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ RAM/VPC, ECS, OSS, RDS đến container, serverless và tích hợp sự kiện; chú trọng bảo mật, khả năng mở rộng, quan sát và chi phí. Bài thuộc chương **Quản trị và di chuyển dữ liệu**, tập trung vào **Data Transmission Service và lựa chọn migration hoặc synchronization** theo bài toán kiến trúc và vận hành thực tế.

Sau bài học, người học có thể:

- Phân biệt **data migration, one-way synchronization, two-way synchronization, change tracking** và **data verification** trong DTS.
- Chọn **schema + full + incremental** cho online migration, hiểu tình huống nào full-only hợp lý và tại sao không tách hai job full/incremental tùy tiện.
- Chuẩn bị nguồn MySQL cho CDC, binlog `ROW/FULL`, retention, khóa chính, quyền database và mạng.
- Thiết kế **precheck, initial load, CDC catch-up, quiesce writes, data verification, cutover, reverse path và rollback**.
- Nhận diện giới hạn của **hai chiều**, xử lý conflict, DDL, primary keys, idempotency, business invariants và eventual consistency.
- Theo dõi task state, latency, throughput, failure, source/target load và các khoản phí lâu dài.
- Thực hành một migration giữa hai RDS MySQL test databases và lập tiêu chí chấp nhận thay vì chỉ nhìn trạng thái “Completed”.

> **Phạm vi:** DTS hỗ trợ nhiều cơ sở dữ liệu và endpoint, nhưng hỗ trợ **source/target pair, data types, DDL/DML, migration/synchronization mode, region, access method, verification và phí** thay đổi theo liên kết cụ thể. Ví dụ chính dùng MySQL → RDS MySQL và RDS MySQL → RDS MySQL. Các thông số trích từ tài liệu Alibaba Cloud năm 2026; luôn xem giới hạn **trên trang cấu hình DTS đúng loại link** trước production. Không thử cấu hình hoặc dừng task ở môi trường production khi chưa có change approval.

## 2. Data Transmission Service là gì?

**Alibaba Cloud Data Transmission Service (DTS)** là dịch vụ hỗ trợ chuyển và đồng bộ dữ liệu giữa các hệ thống dữ liệu (đồng nhất hoặc không đồng nhất), bao gồm RDS/PolarDB và một số DB tự quản trị/on-premises/third-party cloud. DTS có thể thực hiện các giai đoạn:

- **Schema migration/synchronization:** tạo cấu trúc bảng, indexes, views và các đối tượng được link hỗ trợ; chuyển kiểu dữ liệu khi khác engine.
- **Full migration/synchronization:** đưa dữ liệu hiện có ở thời điểm khởi tạo sang đích.
- **Incremental migration/synchronization:** thu thay đổi từ transaction log (ví dụ MySQL binlog) và áp vào đích sau full load.
- **Change tracking:** cho người tiêu thụ nhận luồng thay đổi nguồn qua client/SDK/connector.
- **Data verification:** phát hiện khác biệt dữ liệu/sơ đồ theo phương thức và liên kết được hỗ trợ.

```mermaid
flowchart LR
    SRC["Nguồn: self-managed MySQL / RDS"]
    DTS["DTS collection + transfer + writer"]
    DEST["Đích: RDS / PolarDB / analytic engine"]
    APP["Spring Boot API / workers"]
    CT["Change tracking consumer"]
    VER["DTS Data Verification"]
    APP -->|"Đọc/ghi hiện tại"| SRC
    SRC -->|"Schema + Full + CDC"| DTS --> DEST
    SRC -. "Incremental events" .-> CT
    VER -. "Compare selected objects" .-> SRC
    VER -. "Compare selected objects" .-> DEST
```

DTS giúp giảm công sức tự viết extractor/replicator, nhưng **không tự chuyển toàn bộ ứng dụng, DNS, JDBC connection pool, secrets, business logic hoặc quy trình rollback**. Nó cũng không thay thế database backups, schema compatibility testing, data governance và high availability của database.

### 2.1. Những lớp khác vẫn phải có

| Lớp | DTS hỗ trợ | Trách nhiệm của nhóm vận hành |
|---|---|---|
Truyền dữ liệu | Extract, transfer, apply, retry theo task | Quyết định object scope/retention/topology |
Schema | Chuyển một số objects/DDL theo link | Kiểm type mapping, functions, triggers, compatibility |
Consistency | Data verification tùy link | Business invariants, source/target freeze và final reconciliation |
Application | Không thay JDBC config của ứng dụng | Release, pool drain, secrets, retry/idempotency |
Network | Kiểm connectivity, DTS CIDRs | VPC/whitelist/VPN/Express Connect, TLS, least privilege |
Security | Kết nối và options theo sản phẩm | Chống lộ DB credentials, audit, IAM, encryption |
Cost | Task instances theo billing | Task lifecycle, cross-region transfer, source/target compute |
Disaster recovery | Có thể là một thành phần replicate | RPO/RTO, restore, role promotion, DR drills |

## 3. So sánh migration, synchronization, change tracking và verification

| Tiêu chí | **Data migration** | **Data synchronization** | **Change tracking** | **Data verification** |
|---|---|---|---|---|
Mục tiêu chính | Chuyển nơi vận hành và cutover | Giữ hai hệ thống đồng bộ dài hạn | Phát luồng CDC cho consumer | Phát hiện sai khác dữ liệu |
Điểm kết thúc | **Có**; sau cutover nên kết thúc task | Thường chạy liên tục | Chạy khi consumers cần sự kiện | Theo chiến lược kiểm |
Full data ban đầu | Có thể chọn schema/full/incremental | Có schema/full/incremental tùy link | Thường tập trung incremental events | Full/incremental/schema verification tùy link |
Ghi vào đích | DTS apply trực tiếp | DTS apply trực tiếp | Consumer tự xử lý | Không nên thay dữ liệu như một writer ứng dụng |
Two-way | Không phải mô hình migration mặc định | Có hỗ trợ với link phù hợp | Nhiều consumers, không tự là two-way DB sync | Có thể kiểm tra link hai chiều |
Thay đổi objects khi đang chạy | Migration objects thường không sửa online | Có thể sửa sau full sync theo link | Có thể sửa tracked objects theo loại task | Chọn scope/mode theo khả năng |
Nhân tố nổi bật | Cutover/rollback | Replication lag, conflicts/DR | Consumer offsets, ACK, idempotency | Reconciliation/cost/impact |
Billing 2026 | Pay-as-you-go; tính incremental phase và network theo rule | Subscription/pay-as-you-go, Serverless cho loại hỗ trợ | Subscription/pay-as-you-go | Tính phí theo task/mode |

Theo FAQ DTS cập nhật **31/08/2026**, **migration tasks không được chuyển trực tiếp thành synchronization tasks** hoặc ngược lại. Muốn đổi mục tiêu vận hành, thiết kế **task loại mới** và kế hoạch chuyển có kiểm soát; không sửa tên task rồi kỳ vọng lifecycle thay đổi.

### 3.1. Migration có incremental phase không phải “một lần copy xong là dừng”

Nếu chọn **Schema + Full + Incremental**, DTS sau giai đoạn khởi tạo sẽ tiếp tục apply thay đổi, **không tự dừng incremental task**. Điều này cho phép ứng dụng tiếp tục ghi nguồn trong lúc chuẩn bị cutover, nhưng task vẫn có thể tiêu tốn phí khi chạy. Người vận hành phải quyết định **khi nào freeze writes, đợi catch-up, chuyển app và kết thúc task**.

### 3.2. Synchronization thiên về data flow dài hạn

Synchronization thường được dùng khi đích phải tiếp tục nhận thay đổi sau nhiều tuần/tháng:

- Cross-region reporting, near-real-time warehousing và query offload.
- Hệ thống standby/DR copy, với RPO/consistency requirements riêng.
- Data pipeline từ RDS sang analytic store, Tablestore hoặc target hỗ trợ.
- Hai hướng dữ liệu giữa hai cụm MySQL khi business partitioning giải quyết xung đột.

Alibaba Cloud mô tả synchronization hỗ trợ **mạng nội bộ ổn định**, **thay đổi synchronization objects online**, **hai chiều cho một số link** và các mode tính phí lâu dài. Không suy ra mọi source/target có toàn bộ features đó.

### 3.3. Change tracking dành cho người tiêu thụ sự kiện

Change tracking không nhất thiết có một database đích do DTS tự đồng bộ. DTS cung cấp dòng **INSERT/UPDATE/DELETE hoặc schema changes** theo khả năng nguồn; **consumer group** nhận qua SDK/Kafka client/Flink-DTS connector theo kênh và account hỗ trợ. Nếu muốn nghiệp vụ gửi webhook, cập nhật OSS hoặc invalidation cache, app vẫn phải **xử lý events, retry, deduplication và checkpoint**.

### 3.4. Verification không phải là backup hoặc sửa chữa tự động

Data verification phát hiện mismatch trên phạm vi được hỗ trợ. Một task kiểm tra mà báo "No differences" không có nghĩa mọi object/tables/rows đều đã được kiểm nếu mode chọn sampling hoặc những bảng thiếu PK bị skip. Đọc **coverage, sampling method, timestamp, supported link và actual checked objects** trước khi dùng nó làm căn cứ cutover.

## 4. Decision tree: chọn công cụ nào cho yêu cầu nào?

```mermaid
flowchart TD
    A["Yêu cầu liên quan dữ liệu"]
    B{"Muốn thay thế DB nguồn và cutover?"}
    C{"Muốn DB đích luôn nhận thay đổi?"}
    D{"Consumer muốn dòng sự kiện, tự xử lý?"}
    M["DTS Migration: Schema + Full + Incremental"]
    F["DTS Migration: Full-only, write freeze"]
    S["DTS Synchronization: one-way"]
    T["DTS Two-way Synchronization nếu hỗ trợ + conflict design"]
    SUB["DTS Change Tracking / subscription"]
    O["Backup/restore, ETL hoặc giải pháp khác"]
    A --> B
    B -- "Có" --> M
    B -- "Có, downtime được duyệt" --> F
    B -- "Không" --> C
    C -- "Có" --> S
    C -- "Cả hai bên đều ghi có kiểm soát" --> T
    C -- "Không" --> D
    D -- "Có" --> SUB
    D -- "Không" --> O
```

### 4.1. Ma trận các tình huống cụ thể

| Nhu cầu | Ưu tiên | Điều kiện tiên quyết |
|---|---|---|
MySQL on-prem → RDS rồi ngừng máy cũ | **Migration** | Connectivity, binlog, cutover, rollback |
RDS cũ → RDS mới để nâng version/cấu hình | **Migration** | Schema/SQL compatibility và blue-green release |
Copy DB nhỏ một lần vào dev/test khi có downtime | Full-only migration hoặc backup/restore | Source write freeze, masked data |
RDS → analytic engine để dashboard mới liên tục | **Synchronization one-way** | Supported link, data-type mapping, latency SLO |
Hai region cần cùng dữ liệu để DR | **Synchronization** + DR controls | RPO/RTO, conflict ownership, test promote |
Hai cụm MySQL đều nhận writes | Two-way sync **chỉ khi phù hợp** | Single-writer per key/partition và conflict policy |
Kafka/consumer cần stream CDC | **Change tracking** | Consumers, offsets, retry/idempotency, Kafka/SDK compatibility |
Kiểm tra sau migration | **Data verification** + business checks | Scope/PK/verification permissions |
Chỉ lưu một snapshot/backup phục hồi | OSS/RDS backup/PITR | DTS không thay backup |

**Không dùng two-way sync chỉ vì muốn “zero downtime” khi đổi DB.** Migration một chiều + quiesce writes ngắn + reverse failback được chuẩn bị thường có ít rủi ro split-brain hơn khi toàn bộ ứng dụng có một writer chủ đạo.

## 5. Kiến trúc một migration trực tuyến

```mermaid
flowchart TB
    CLIENT["Khách hàng"]
    APP["Spring Boot trên ECS/ACK<br/>đang kết nối SOURCE"]
    OLD["Source MySQL<br/>self-managed / RDS"]
    DTS["DTS migration instance<br/>Schema → Full → Incremental"]
    NEW["Destination RDS MySQL"]
    VERIFY["DTS Verification<br/>+ business consistency checks"]
    CUT["Cutover controller / release"]
    CLIENT --> APP --> OLD
    OLD -->|"Full snapshot + binlog CDC"| DTS --> NEW
    VERIFY -. "Compare" .-> OLD
    VERIFY -. "Compare" .-> NEW
    CUT -. "Freeze / drain / switch JDBC" .-> APP
    APP -. "Sau cutover" .-> NEW
```

**Điểm mấu chốt:** trước cutover, **source là writer duy nhất**; destination chỉ nhận updates từ DTS, không cho business apps tự ý ghi vào cùng bảng. Sau cutover, destination trở thành writer và source phải ở trạng thái phù hợp cho failback/rollback. Nếu cả hai nhận writes không điều phối, sự khác biệt có thể không hòa giải được.

### 5.1. Một sơ đồ task không thể thay thế hai luồng control/data

**Data plane:** dữ liệu tables/logs, throughput, retries, apply order. **Control plane:** tạo task, chọn objects, IAM, precheck, alerting, cutover approval, end/release. Phân tách hai mặt giúp oncall không nhầm “DB đã đồng bộ” với “được phép đổi toàn bộ traffic ứng dụng”.

### 5.2. Migration downtime gần zero vẫn có cửa sổ tạm dừng ghi

DTS giúp chuẩn bị full load và catch-up khi app đang hoạt động, giảm downtime so với copy offline. Tuy nhiên **thời điểm cắt writer** cần ngừng ghi trong một khoảng ngắn để xác nhận dữ liệu đã bắt kịp và thay connection; không nên quảng bá “zero downtime tuyệt đối” nếu ứng dụng, connection pool, cache/queue và DNS chưa được thiết kế cho điều đó.

## 6. Ba giai đoạn: Schema, Full và Incremental

| Giai đoạn | Đầu vào | Đầu ra | Cảnh báo |
|---|---|---|---|
**Schema** | Table/index/view/procedure definitions hỗ trợ | Object structure ở đích | Triggers, DEFINER/INVOKER, type mapping, unsupported objects |
**Full** | Dữ liệu lịch sử trong các bảng được chọn | Initial dataset | Tải đọc nguồn/ghi đích, snapshot consistency, tables thiếu PK |
**Incremental** | Binary logs/WAL/change stream | Các DML/DDL được link cho phép | Retention/log gap, lag, DDL incompatibility, không tự dừng |

### 6.1. Khi nào chọn Schema + Full?

Chỉ hợp khi ứng dụng có thể **dừng writes vào source** trong toàn bộ thời gian full copy, hoặc khi data là snapshot không đổi. Nếu source tiếp tục ghi, **full-only không đưa các thay đổi phát sinh sau thời điểm đọc sang đích**. Tài liệu DTS cảnh báo rõ phải ngừng ghi vào source khi dùng full-only để giữ tính nhất quán.

### 6.2. Khi nào chọn Schema + Full + Incremental?

Đây là lựa chọn phổ biến cho **online migration**:

1. DTS đồng bộ cấu trúc theo scope hỗ trợ.
2. DTS đọc data hiện có và ghi vào đích; nguồn vẫn nhận traffic bình thường theo hạn chế task.
3. DTS đọc binlog/CDC và bắt kịp những changes phát sinh khi full đang chạy.
4. Sau khi ổn định, app thực hiện **cutover** khi lag ~0 theo ngữ nghĩa task và full verification đạt.

### 6.3. Không làm full task trước rồi tạo incremental task tùy hứng

Nếu một full copy bắt đầu ở `T0`, kết thúc ở `T1`, bạn tạo **một incremental-only task mới tại `T2`**, giao dịch phát sinh trong khoảng `(T1,T2)` có thể **không được capture**. Các link DTS có cơ chế checkpoint/cutover tích hợp khi chọn full+incremental **trong một task**. Không tự ghép hai task nếu không có thiết kế liên kết log position và kiểm chứng gap.

### 6.4. Schema migration không đồng nghĩa migrate mọi security object

Tài liệu DTS cho dedicated cluster lưu ý schema migration có thể biến thuộc tính `DEFINER` sang `INVOKER` cho views/stored programs, và **không tự di chuyển user accounts/passwords/GRANT tương đương**. Lập inventory về users/roles, triggers, routines, events, functions, charset/collation và SQL mode; thử migration trên test trước. Với heterogeneous link (ví dụ Oracle → MySQL), type conversion còn nhiều khác biệt hơn.

## 7. MySQL CDC: binlog, event ordering và độ trễ

Với MySQL, DTS thu thay đổi từ **binary log** để áp vào đích. MySQL CDC không chỉ là đọc hàng đã update; các thông tin như **event ordering, transaction boundaries, before/after images, DDL statements** ảnh hưởng đến kết quả.

```mermaid
sequenceDiagram
    autonumber
    participant API as Spring Boot
    participant SRC as Source MySQL
    participant BIN as MySQL Binlog
    participant DTS as DTS incremental worker
    participant DST as Target RDS
    API->>SRC: UPDATE orders SET status='PAID'
    SRC->>SRC: Commit transaction
    SRC-->>API: Commit OK
    SRC->>BIN: Append row change
    DTS->>BIN: Read changed events / checkpoint
    BIN-->>DTS: Transaction log records
    DTS->>DST: Apply UPDATE/INSERT/DELETE
    DST-->>DTS: Commit result
    Note over API,DST: Tại một số thời điểm sau source commit, target còn có thể cũ
```

**Commit source xong không mặc định có strong read-after-write trên destination.** Trong khoảng replication lag, một `SELECT` trên đích có thể thấy trạng thái cũ; do đó không đổi production reads/writes sang đích khi incremental task chưa bắt kịp và verification chưa hoàn tất.

### 7.1. MySQL binlog prerequisites

Theo hướng dẫn DTS cho MySQL năm 2026, với link cần incremental CDC, thường phải có:

```ini
# Self-managed MySQL — ví dụ tham khảo, KHÔNG tự sửa production.
[mysqld]
log_bin=mysql_bin
binlog_format=ROW
binlog_row_image=FULL
server_id=2
```

- `log_bin` bật binary logging; trên ApsaraDB RDS for MySQL thường đã bật theo dịch vụ.
- `binlog_format=ROW` cho biến động ở cấp bản ghi.
- `binlog_row_image=FULL` cho hình ảnh cột cần thiết, thường bắt buộc qua precheck đối với link MySQL được mô tả.
- `server_id` phải unique theo topology khi self-managed.
- Trong self-managed dual-primary topology, `log_slave_updates` có thể phải bật để ghi các updates đã replicate.

**Không dùng `SET GLOBAL` hoặc sửa `my.cnf` trên production mà không xem tác động restart, replication cluster và rollback.** Param requirements còn phụ thuộc link/engine version, nên precheck DTS và guide chính thức của link là nguồn quyết định.

### 7.2. Kiểm tra trạng thái chỉ đọc, không thay cấu hình

```sql
-- Các lệnh chỉ đọc trên nguồn MySQL TEST hoặc nguồn có quyền giám sát.
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
SHOW VARIABLES LIKE 'server_id';
SHOW VARIABLES LIKE 'binlog_expire_logs_seconds';
SHOW MASTER STATUS;
```

Tên/khả năng của lệnh `SHOW MASTER STATUS` có thể thay đổi trên MySQL versions mới, MySQL 8.4+ và managed RDS. Dùng status command tương ứng hoặc RDS console, **không xin quyền SUPER/global admin chỉ để quan sát** nếu không được phê duyệt.

### 7.3. Binlog retention phải dài hơn outage/catch-up thực tế

Với nhiều DTS MySQL links, tài liệu khuyến nghị **RDS MySQL giữ local binlogs ít nhất 3 ngày, khuyến nghị 7 ngày**, còn self-managed MySQL **ít nhất 7 ngày**. Một số linked scenarios có điều kiện chặt hơn (ví dụ retention 7 ngày trong full+incremental). **Dùng mức lớn hơn theo guide của liên kết cụ thể**, không trừ quá mạnh chỉ để tiết kiệm disk.

Nếu DTS ngừng 2 ngày nhưng logs đã bị purge sau 1 ngày, DTS có thể mất vị trí nguồn và **không thể tự bắt kịp**. Tăng retention sau khi log đã bị xóa **không phục hồi lại các events đã mất**; cần khôi phục từ backup hoặc dựng lại task/full load theo quy trình.

### 7.4. Tables thiếu PK/UNIQUE gây khó khăn

Khi một bảng không có primary key/unique index, DTS có thể rất khó xác định duy nhất hàng nào cần update/delete hoặc verify; dễ trùng dữ liệu, full migration chậm, và incremental/full data verification có hạn chế. Ưu tiên thêm PK/UNIQUE có ý nghĩa trên source **trước migration** nếu được phép và test workload, hoặc xem feature dành cho no-PK tables của link, không giả định “DTS tự nhận diện row giống nhau”.

## 8. Topology lựa chọn: mạng, nguồn và đích

```mermaid
flowchart TB
    ONP["On-premises MySQL"]
    ECS["Self-managed MySQL trên ECS"]
    RDSA["ApsaraDB RDS / PolarDB A"]
    RDSB["ApsaraDB RDS / PolarDB B"]
    DTS["Data Transmission Service"]
    NET["VPN Gateway / Express Connect / CEN / DG<br/>hoặc public endpoint khi link cho phép"]
    ONP --> NET --> DTS
    ECS --> DTS
    RDSA --> DTS --> RDSB
```

| Access method | Khi dùng | Bảo mật và độ tin cậy |
|---|---|---|
**Alibaba Cloud Instance** | RDS/PolarDB endpoints có tích hợp | Ràng buộc region/account/RAM; kiểm tự động whitelist |
**ECS self-managed** | DB chạy trên máy ảo | SG/port/OS-level firewall, DB account |
**VPN Gateway/Express Connect/CEN** | Datacenter/private/connected cloud | Routing, BGP/CIDR, jitter và bandwidth |
**Database Gateway (DG)** | Self-managed database theo link có hỗ trợ | Kết nối và quyền phù hợp |
**Public IP** | Khi migration link hỗ trợ, không có private path | CIDR allowlist, TLS, Internet traffic/cost, exposure risk |

Tài liệu DTS phân biệt: **data synchronization thiên về internal network**, không cho phép mọi kết nối public như migration. Một link migration cross-region/cross-border có thể có yêu cầu đặc biệt về public endpoint hoặc CEN bandwidth. **Không suy từ việc migration thành công qua Internet rằng synchronization cũng sẽ dùng cùng access method**.

### 8.1. Network connection không thay quyền database

Ngay cả khi DTS test connectivity thành công tới hostname:3306, nó vẫn có thể thiếu quyền `SELECT`, replication log permissions, quyền CREATE TABLE/DDL trên đích hoặc key decryption. Ngược lại, có `SELECT`/`REPLICATION CLIENT` mà SG/whitelist chặn thì task không đọc được dữ liệu.

### 8.2. Cross-account không chỉ là nhập Account ID

Với những link có cross-account hỗ trợ, cần **RAM authorization/AssumeRole** để DTS nhìn thấy và thao tác resources theo scope, sau đó quyền database riêng. Ràng buộc nguồn/đích có thể khác tùy access method. Không dùng root credentials hoặc grant `AdministratorAccess` toàn account chỉ để vượt precheck; cấp role được tài liệu yêu cầu và kiểm audit.

## 9. Supported links: engine, edition và version là điều kiện bắt buộc

Hướng dẫn DTS có nhiều liên kết (source → destination) giữa **MySQL, PostgreSQL, SQL Server, Oracle, MongoDB, Redis/Tair, PolarDB, AnalyticDB, DataHub** và các engine khác, nhưng mỗi liên kết khác nhau về:

| Thuộc tính cần kiểm | Ví dụ câu hỏi |
|---|---|
Source database | MySQL self-managed, RDS, PolarDB hay PostgreSQL? |
Destination | RDS MySQL, PolarDB, AnalyticDB, Elasticsearch hay data lake sink? |
Database versions | Source MySQL 5.7 → target 8.0 có được hỗ trợ? |
Access method | Public, Alibaba Cloud Instance, ECS, CEN/DG/VPN? |
Link type | Migration, sync one-way/two-way, change tracking? |
Schema objects | Có hỗ trợ views, indexes, stored programs, foreign keys? |
DML | `INSERT/UPDATE/DELETE` đầy đủ hay chỉ subset? |
DDL | `CREATE/ALTER/DROP/TRUNCATE/RENAME` có support không? |
Data type | DECIMAL, JSON, GEOMETRY, binary, charset/collation? |
Cloud regions | Cùng hay khác region, cross-border? |
Verification | Full/incremental/schema có hỗ trợ loại link? |
Scale & cost | Instance class, full load limits, throughput, billing? |

**Không khẳng định DTS hỗ trợ một cặp nguồn-đích chỉ vì cả hai loại database có tên trong bảng sản phẩm.** Trước khi triển khai, mở **Migration scenarios / Synchronization scenarios** và guide cụ thể của cặp đó; ghi rõ link type và bản cập nhật.

### 9.1. Heterogeneous migration phải thử schema/data mapping

Ví dụ Oracle `NUMBER` có thể được ánh xạ sang MySQL `DECIMAL` theo DTS, nhưng cần kiểm:

- Precision/scale, giá trị rất lớn, NULL, collation/charset, timezone.
- Stored procedures, triggers, sequences, identity/auto_increment.
- SQL syntax, isolation/locking semantics và driver khác biệt.
- Constraints, foreign keys và cách apply DDL.
- Application queries/ORM đang phụ thuộc câu SQL đặc thù engine.

DTS di chuyển dữ liệu theo link được hỗ trợ nhưng **không tự sửa toàn bộ code SQL/ORM**. Khi heterogeneous, kế hoạch application compatibility testing là bắt buộc.

### 9.2. RDS và PolarDB không phải cùng kiểu node

RDS MySQL thường có primary/HA standby/read-only instances; PolarDB có RW/RO shared-storage architecture và cluster endpoints. DTS là **dịch vụ truyền dữ liệu giữa endpoints**, không tự quyết định kiến trúc HA, read/write splitting hoặc SQL routing trong database đích. Những thay đổi này phải được review ngoài DTS.

## 10. Chuẩn bị database account, RAM và secrets

DTS kết nối tới cả **source** và **destination** bằng database credentials; quyền cloud RAM để cấu hình task **khác** quyền MySQL `GRANT` dùng để đọc log/ghi data.

### 10.1. Ma trận quyền theo nhiệm vụ

| Principal | Nhu cầu | Điều tránh cấp |
|---|---|---|
**DTS operator/deployer** | Tạo/sửa task, chọn source/destination, chạy precheck, xem alarms | `AdministratorAccess` toàn account không cần |
**Source DB account** | `SELECT` object được chọn, quyền đọc binlog/metadata theo link | Database admin/DROP không có lý do |
**Destination DB account** | Schema/data write, apply DML/DDL theo link | Admin toàn DB khác; credential chung với app |
**App source writer** | Chỉ ghi source trước cutover | Tự ý ghi target trước chuyển đổi |
**App destination writer** | Ghi destination sau cutover | Dùng tài khoản DTS để chạy business API |
**Verification account** | Đọc source/target để đối soát | DROP/ALTER/GRANT không cần |
**Cross-account RAM role** | DTS nhận diện/operate instance được phê duyệt | PassRole/AssumeRole hoặc read secrets trên `*` |

Ví dụ tài liệu DTS MySQL migration có yêu cầu source `SELECT` và replication rights như `REPLICATION CLIENT`, `REPLICATION SLAVE`; target có quyền create/write những objects được chọn. **Đây không phải bộ GRANT tối thiểu đúng cho mọi DTS scenario**: xem guide đúng source/target/version. Một số precheck, schema objects và metadata cần thêm quyền ngoài `SELECT`.

### 10.2. MySQL account minh họa cho test

```sql
-- Ví dụ TEST - chạy bởi DBA có quyền và sau khi review guide đúng DTS link.
CREATE USER 'dts_source_lab'@'%' IDENTIFIED BY '<GENERATED_SECRET>';
GRANT SELECT ON shop_lab.* TO 'dts_source_lab'@'%';
GRANT REPLICATION CLIENT, REPLICATION SLAVE ON *.* TO 'dts_source_lab'@'%';

-- Tài khoản đích cần quyền write/schema theo link. Ví dụ scope test:
CREATE USER 'dts_target_lab'@'%' IDENTIFIED BY '<GENERATED_SECRET>';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, INDEX
ON shop_target_lab.* TO 'dts_target_lab'@'%';

SHOW GRANTS FOR 'dts_source_lab'@'%';
SHOW GRANTS FOR 'dts_target_lab'@'%';
```

**Cảnh báo:** đoạn SQL mang tính **minh họa**, không chứng minh precheck pass cho mọi task; một số schema migrations có thể cần `DROP`/`CREATE VIEW`/`TRIGGER`/global privileges theo guide. Ký hiệu `@'%'` thể hiện wildcard host và phải kết hợp **private network whitelist, TLS, hạn chế source IP/host**; trong production nên cụ thể hóa host nếu khả thi. Password phải tạo ngẫu nhiên và quản lý trong KMS Secrets Manager hoặc cơ chế được duyệt; không đặt giá trị thực vào Git, shell history hoặc tài liệu.

### 10.3. Khi nào quyền nhỏ không đủ?

Precheck có thể thất bại vì role source thiếu quyền đọc metadata hoặc binlog. Không vội cấp `GRANT ALL PRIVILEGES ON *.*`. Đọc **tên check và action thực cần**, điều chỉnh đúng privilege rồi chạy lại. Nếu link đòi global rights cho một số tính năng, cần đánh giá blast radius và dùng tài khoản **dedicated, time-bound** cho task; thu hồi sau cutover.

### 10.4. TLS và network allowlist

Theo DTS new console hướng dẫn tháng 10/2026, bước **Test Connectivity** có thể tự thêm **DTS server CIDRs** vào RDS whitelist/SG tùy access method. Hành vi này **không đồng nghĩa hoàn toàn không có security impact**; phải xem CIDR nào được mở, cần route nào, TLS/certificate verification và audit sau migration. Với on-prem/third-party cloud, có thể phải cấu hình thủ công firewall/Express Connect/VPN.

## 11. Preflight inventory trước khi tạo task

Trước khi mở DTS Console, nhóm kỹ thuật cần ghi:

| Hạng mục | Câu hỏi và evidence |
|---|---|
Database engine/versions | Exact source/target major, minor, charset, collation, SQL mode |
Source topology | Primary, HA, replicas, binlog retention, connection count |
Object inventory | Schemas/tables/views/triggers/routines/events, PK/UNIQUE |
Size & change rate | Total GB, hottest tables, binlog GB/day, peak TPS |
Workload constraints | DDL windows, long transactions, batch writes, large BLOB |
Network | VPC/SG/whitelist, source/destination RTT/bandwidth, TLS |
Credentials | RAM operator, DB source/target accounts, secret rotation |
Migration type | Schema/full/incremental hoặc synchronization |
Conflicts | Target đang có data? Table/PK collisions? |
Verification plan | Full, incremental, schema, business reconciliation |
Cutover plan | Maintenance window, write freeze, traffic routing, rollback |
Capacity | DTS class, target storage/IOPS, source load margin |
Risk/compliance | PII, encryption, region/cross-border, logging |
Cost | DTS instance billing, network, source+target running overlap |

### 11.1. Mục tiêu đo trước migration

Ví dụ baseline cần thu:

- Source RDS CPU/p95 SQL latency, buffer pool/disk IOPS và read QPS.
- Binlog generation MB/s peak, retention days và disk growth.
- Target RDS free capacity/IOPS/connection budget.
- App write TPS, longest transaction, idle/active database connections.
- Business KPIs: order count, paid orders, captured amount, inventory balances.
- Query schema compatibility, routines/triggers và database permissions.

DTS thường cần **đọc toàn bộ bảng** trong full phase, có thể tạo **metadata locks hoặc tăng load**; hãy chọn off-peak window, không coi full load là không ảnh hưởng ứng dụng.

### 11.2. Kiểm khả năng replay và restore

Migration không thay **backup/PITR**. Trước cutover, giữ backup đủ để khôi phục source nếu task/đích corrupt, thử restore trong test và biết thời gian thực tế. Với chiến lược rollback ngắn, retention backup/binlog phải bao phủ cả thời gian kiểm chứng sau cutover.

## 12. Task configuration và DTS precheck

### 12.1. Quy trình trong DTS new console

Tài liệu Alibaba Cloud **Configure a data migration task by using the new DTS console** (12/10/2026) mô tả flow:

1. Mở **DTS Console → Data Migration** hoặc DMS Data + AI → DTS → Data Migration.
2. Chọn **region** của task/destination như hướng dẫn.
3. Chọn **source database**: engine, access method, region, instance ID, DB account, network/encryption.
4. Chọn **destination database** tương tự; tuyệt đối xác minh account/instance đích trước khi save.
5. **Test Connectivity and Proceed**, xem DTS CIDRs/firewall changes.
6. Chọn **Task Stages** (Schema/Full/Incremental), **source objects**, target mapping và conflict mode.
7. Thiết lập **advanced options** được link hỗ trợ: ETL, DDL/DML type filters, retry, monitoring/data verification.
8. **Precheck** và xử lý từng failure/warning.
9. Chọn instance class/billing, review các thay đổi rồi start.
10. Quan sát schema/full/incremental progress và performance metrics; lập cutover khi pass.

Console có thể có **new UI và classic UI**, tên menu/parameters thay đổi. Không bấm Start trước khi đọc hết **Limits** ngay trên form và đối chiếu task đã chọn đúng project/instance; các default không thể áp đại trà.

### 12.2. Precheck không có nghĩa dữ liệu sẽ đúng ở mọi thời điểm

Precheck thường kiểm network, quyền, binlog, version/compatibility, object/PK, target state, conflict mode và giới hạn link. Nó không thể thay:

- **End-to-end business correctness** của order/payment/inventory.
- Test application queries/ORM sau khi đổi DB endpoint.
- Business reconciliation tại thời điểm writes quiesced.
- Thử rollback và client retry khi commit outcome bất định.
- SLO throughput/lag khi nguồn có peak load bất thường.

Nếu precheck có **warning**, cần hiểu và được chấp thuận, không chọn “Ignore” như thói quen.

### 12.3. Target conflict modes rủi ro thế nào?

Ví dụ migration object `shop.orders` sang destination đã có bảng `orders`:

| Mode/điều kiện | Hệ quả có thể | Hướng xử lý |
|---|---|---|
Precheck conflict và báo lỗi | Task không start cho đến khi giải quyết | Tạo schema sạch hoặc map tên |
Ignore conflict và tiếp tục | Rows trùng PK có thể bị skip; schema khác có thể fail | **Không dùng** để hợp nhất data tùy tiện |
Target đang có business writers | Writes DTS có thể overwrite/collision | Bắt buộc ownership/dual-write protocol riêng |
Mapping rename schema/table/column | Target không giống source 1:1 | Cần cập nhật verification và app SQL |

**DTS không phải công cụ merge arbitrary records có conflict resolution theo business rules cho migration một chiều.** Nếu target có dữ liệu lịch sử cần hợp nhất, thiết kế ETL/staging và unique-key mapping riêng; không bật “Ignore Errors and Proceed” rồi tin rằng hệ thống đã merge chính xác.

## 13. Full load: throughput và tính nhất quán của snapshot

### 13.1. Full phase làm gì?

DTS đọc các rows đã tồn tại từ source rồi ghi vào destination. Thời gian phụ thuộc:

- Total bytes, row count, object size, BLOB/TEXT.
- Indexes/PK và độ phân mảnh.
- Source read IOPS/buffer pool/CPU.
- Destination write throughput/IOPS/constraints.
- DTS link class và network RTT/bandwidth.
- Số tasks song song, long transactions và DDL.

Ví dụ một DB 500 GiB **không thể ước thời gian chỉ bằng size ÷ bandwidth Internet**, vì source scan, index creation, write amplification, target log flush và precheck đều có overhead.

### 13.2. Trong full+incremental, nguồn vẫn có writes

DTS kết hợp full load với change capture để đồng bộ những changes xảy ra trong lúc copy. Nhưng nguồn vẫn chịu tải:

```text
Tại thời điểm t:
  app source writes -> binlog growth
  DTS full scan -> source read I/O
  DTS destination load -> target writes

Sau full scan:
  DTS incremental apply backlog -> lag giảm dần
```

Nếu source tạo changes nhanh hơn DTS có thể apply, lag **không thể về 0** và binlog retention có thể bị vượt. Phải sizing theo **peak change rate** và chừa headroom, không chỉ tối ưu full copy throughput.

### 13.3. Schema/DDL trong full phase

Alibaba Cloud cảnh báo **không chạy DDL thay đổi tables trong schema/full migration** với nhiều MySQL links vì task có thể fail, metadata lock trên source có thể cản DDL. Do đó hãy:

1. Chốt **schema freeze window** cho objects đang migrate.
2. Hoãn các migration Flyway/Liquibase phá tương thích.
3. Không chạy `pt-online-schema-change` hoặc triggers tự thêm nếu link không hỗ trợ.
4. Nếu buộc đổi schema, tham khảo hướng dẫn **online DDL** được DTS hỗ trợ và test trước.

Tránh dùng một schema migration release không tương thích vào giữa full load và tuyên bố “DTS sẽ tự theo kịp DDL”.

### 13.4. Full-only và snapshot consistency

Nếu nguồn vẫn ghi trong full-only migration, row A có thể được copy lúc 09:00, row B lúc 10:00, làm dataset đích phản ánh **nhiều thời điểm khác nhau**. Nếu nghiệp vụ chấp nhận downtime, **quiesce writes trước khi full-only bắt đầu** và chỉ mở lại trên destination sau khi full verification pass.

## 14. Incremental capture: lag, log retention và apply errors

### 14.1. Lag có những thành phần nào?

```mermaid
flowchart LR
    SRC["Source commit + binlog"]
    COL["DTS collector"]
    CACHE["DTS transport/cache"]
    WR["DTS writer"]
    DEST["Destination commit"]
    SRC -->|"capture delay"| COL
    COL -->|"network delay"| CACHE
    CACHE -->|"apply backlog"| WR --> DEST
```

Lag có thể do:

- Source binlog chưa sẵn sàng hoặc transactions dài.
- Network RTT/bandwidth packet loss.
- DTS task class không đủ processing capacity.
- Destination locks/IOPS/CPU slow SQL constraints.
- Large rows/LOB, massive batch updates hoặc frequent DDL.
- Source/target failover và retry/backoff.

### 14.2. Ba loại đồng hồ không được nhầm

| Loại | Ý nghĩa | Hạn chế |
|---|---|---|
Task status `Running` | DTS process đang chạy | Không chứng minh lag thấp |
Incremental latency | Khoảng thời gian so source timestamp/last applied record | Có thể chịu ảnh hưởng heartbeat/clock/data activity |
Business visibility | Commit source T → query target thấy version mới | **Cần test riêng** theo business key |

Tài liệu **View incremental data migration status and performance** (22/09/2026) mô tả **Bandwidth MB/s**, **Migration Performance RPS**, **Migration Latency**, **Task Latency**, DDL count và Slow SQL. Dùng cả **lag + throughput + source/target load**, vì lag giảm khi hệ thống idle chưa chắc đủ capacity khi peak load quay lại.

### 14.3. Throughput và time-to-catch-up

```text
Giả định:
  Backlog incremental hiện tại: 120 GiB
  Source generates logs:          10 MiB/s
  DTS effective apply:            20 MiB/s

  Net catch-up capacity = 20 - 10 = 10 MiB/s
  Approx catch-up time  = 120 GiB / 10 MiB/s
                         ≈ 12.288 seconds ≈ 3,41 hours
```

Đây là mô hình **đơn giản hóa**, không phải DTS SLA: size binlog không bằng serialized rows sent hoặc target database write bytes 1:1; apply throughput biến đổi theo row type, parallelism, locks và SQL. Nếu **source change rate ≥ effective apply rate** trong peak, backlog có thể tăng vô hạn, không thể giải quyết bằng “đợi thêm 10 phút”.

### 14.4. Khi DTS task bị pause

Pause migration/sync không mặc định làm source ngừng ghi. Trong lúc pause, source tiếp tục tạo binlogs; khi resume, DTS cần các logs đó để catch up. Nếu pause vượt retention hoặc mất log, có thể phải **rebuild full task**. Migration và synchronization còn có **billing khác nhau khi pause**, nên không dùng pause như biện pháp không mất phí.

## 15. Data verification: kiểm chênh lệch trước và sau cutover

DTS có **data verification** ở những source/target links được hỗ trợ, gồm full, incremental và schema checks. Theo tài liệu cập nhật **12/10/2026**, có thể cấu hình trong **Advanced Settings** của migration/sync task hoặc task verification riêng theo mode.

### 15.1. Ba chiều cần kiểm

| Kiểm tra | Mục tiêu | Rủi ro |
|---|---|---|
**Schema verification** | Bảng, cột, type/constraints phù hợp | Có thể khác do mapping/unsupported objects |
**Full data verification** | Dataset hiện có ở hai bên tương đồng | Source thay đổi trong lúc kiểm, sample không bao hết |
**Incremental verification** | Các changes mới được apply chính xác | Không kiểm tra dữ liệu target sửa bằng writer ngoài DTS |

### 15.2. Hạn chế quan trọng của DTS verification năm 2026

- Không hỗ trợ verification cho **Completed instances**.
- Không kiểm tra bảng **hơn 10.000 rows nếu thiếu primary key hoặc unique index** theo doc.
- Không làm incremental data verification nếu data không có PK/unique constraint.
- Không hỗ trợ verification cho task **multi-table merging**.
- Incremental verification không kiểm tra dữ liệu bị sửa **trực tiếp trên destination** ngoài DTS.
- Full verification có thể tạo **tải đọc lớn** lên source/target, nên chạy khi còn performance margin.
- Sample-based checks chỉ xác nhận coverage theo tỷ lệ/mode, không chứng minh toàn bộ rows bằng nhau.

Vì vậy, trước cutover hãy ghi **danh sách tables đã được kiểm**, phương pháp, timestamp, pass/fail, số records bị skip và những bảng cần business reconciliation thủ công. DTS status success không thay bảng chứng cứ này.

### 15.3. Business invariant checks

Một hệ thống đặt hàng cần kiểm thêm:

```sql
-- Chạy read-only trên source và target, ở thời điểm writes đã quiesced.
SELECT COUNT(*) AS total_orders FROM orders;

SELECT status, COUNT(*) AS cnt
FROM orders
GROUP BY status;

SELECT COALESCE(SUM(amount_vnd), 0) AS captured_amount
FROM orders
WHERE status = 'PAID';

SELECT MIN(id), MAX(id) FROM orders;
```

Đối với dữ liệu nhạy cảm, hạn chế in raw rows. Count/sum/hash có thể so sánh **theo partition/ID ranges** để tìm mismatch, nhưng **matching aggregates không chứng minh từng row đúng** vì hai lỗi có thể triệt tiêu nhau. Nếu cần correctness cao, dùng full row verification có quyền và resource budget phù hợp.

### 15.4. Reconciliation cần snapshot/watermark

Nếu source tiếp tục ghi trong lúc bạn chạy `COUNT(*)` ở hai DB, hai câu SQL có thể thấy **hai trạng thái thời gian khác nhau**, dẫn tới “khác nhau giả”. So sánh khi **đã quiesce writes và DTS lag về 0**, hoặc dùng consistent snapshot/source watermark được task/DB hỗ trợ. Đánh dấu thời điểm, isolation level, query version và dữ liệu đã kiểm.

## 16. Quy trình thực tế tạo một migration task MySQL → RDS

### 16.1. Phase 0 — thiết kế và backup

1. Xác định database/objects được migrate; lập inventory tất cả application writers/consumers.
2. Tạo **target RDS test/production** đúng version, storage/IOPS, private endpoint và encryption.
3. Đảm bảo backup/PITR nguồn hoạt động; test restore/snapshot nếu được phép.
4. Xem MySQL binlog settings/retention và cặp version được DTS hỗ trợ.
5. Lập cutover window, rollback plan và phân loại tables critical.

### 16.2. Phase 1 — cấu hình task

1. DTS Console, **Data Migration**, đúng region/account.
2. Source: self-managed/ECS/RDS, engine/version, network, database account.
3. Target: ApsaraDB RDS MySQL, endpoint/instance và user riêng cho DTS.
4. Chọn **Schema + Full + Incremental**, trừ khi có lý do duyệt khác.
5. Chọn objects, mapping và conflict mode với **target schema sạch**.
6. Bật alerts, verification khi link hỗ trợ.
7. Test connectivity, kiểm CIDRs và TLS.
8. Chạy precheck, sửa chính xác failures; chỉ start khi sẵn sàng.

### 16.3. Phase 2 — full + catch-up

1. Theo dõi schema creation, row/byte progress, slow SQL và source load.
2. Khi full hoàn tất, xác nhận incremental đang apply, **không tự dừng**.
3. Đo lag RPS/BPS và target CPU/IOPS, phát hiện DML/DDL unsupported.
4. Test ứng dụng bản mới **chỉ đọc** trên target test, không cho business writes vào target.
5. Chạy verification/reconciliation ở scope/phạm vi cho phép, kiểm schema/ORM/indexes.

### 16.4. Phase 3 — cutover và xác nhận

1. Chọn maintenance window/off-peak.
2. **Quiesce writes** từ API, batch, schedulers, queue consumers, database users.
3. Đợi DTS incremental **Undelayed/low lag ổn định** và xác minh không có write sessions nguồn.
4. Đối soát critical tables/transaction counts; backup trước cutover.
5. Thay application JDBC endpoint/secret và deploy theo phương án đã thử.
6. Xác minh API, errors, connection pools, transactions/idempotency.
7. Thiết lập reverse replication được hỗ trợ nếu cần failback; quản lý **single-writer invariant**.
8. Chỉ khi ổn định và hết rollback window mới kết thúc task và thu hồi DTS credentials.

**Tác vụ thay đổi task/app production cần người có quyền phê duyệt và runbook được thử trước**, không dùng lệnh trong bài để trực tiếp freeze hoặc switch nguồn đang phục vụ khách hàng.

## 17. Cutover runbook: chuyển writer mà không tạo split-brain

### 17.1. Trạng thái mong muốn trước cutover

```text
Source MySQL:
  App vẫn là writer chính.
  DTS đọc binlogs và gửi sang destination.

Destination RDS:
  Chỉ DTS ghi các objects đang migrate.
  Read-only testing có thể thực hiện với tài khoản riêng.

Cutover readiness gate:
  Schema/full phase hoàn tất.
  Incremental state healthy + low/undelayed latency.
  Verification/critical reconciliation đạt.
  App/queue/cron paths đã có phương án quiesce.
  Rollback reverse path đã được thiết kế và test.
```

### 17.2. Thứ tự hành động tham khảo

| Bước | Hành động | Bằng chứng / điều kiện |
|---|---|---|
1 | Đóng **new write admission** tại gateway/app hoặc chuyển sang maintenance mode | Không còn POST/PUT viết dữ liệu mới |
2 | Dừng cron, scheduled jobs, ETL writers và message consumers có side effects | Không còn background DML trên source |
3 | Chờ các transactions đang chạy commit/rollback, stop in-flight writers | DB active write sessions = 0 |
4 | Quan sát DTS incremental catch-up | Trạng thái Undelayed/low lag **ổn định** theo guide |
5 | Final verify các business keys/counters/schemas/CDC positions | Báo cáo có timestamp, table scope, signer |
6 | Sao lưu và lưu cutover checkpoint | Có khả năng khôi phục nguồn/đích |
7 | Tạm dừng/kết thúc chiều migration ban đầu theo runbook của link | Không phát sinh writer conflict |
8 | Chuyển JDBC endpoint/secrets/connection pools; mở traffic canary | API reads/writes đúng target |
9 | Mở dần writes trên destination với source ở chế độ không nhận business writes | Single writer được duy trì |
10 | Theo dõi business SLO, 5xx/p99, DB metrics, exception, replication | Quyết định tiếp tục hoặc failback |
11 | Kết thúc/release task sau hết rollback window; thu hồi privileges | Không có task/credentials thừa |

Tài liệu **Workload switchover procedure** DTS cập nhật **20/06/2026** hướng dẫn đợi trạng thái **Undelayed**, dừng application traffic/writes, xác nhận source không còn write sessions, và giữ ổn định ít nhất khoảng **một phút** trước khi pause. **Đây là trình tự hướng dẫn của link**, không phải bảo đảm rằng “một phút” là đủ cho mọi ứng dụng hoặc verification.

### 17.3. Quiesce writes khó hơn đổi DNS

Một hệ thống có thể có:

- HTTP API và GraphQL mutations.
- Batch import workers và Spring `@Scheduled` tasks.
- Kafka/Message Queue consumers còn retry messages.
- RDS stored procedures/events hoặc database triggers.
- ETL/DataWorks jobs ghi ngược dữ liệu.
- Mobile clients kết nối qua API cũ, long-running transactions.
- Admin scripts, backup restore, third-party integrations.

**Chỉ tắt nút "Place Order" trên frontend không đảm bảo source ngừng ghi.** Cần tìm toàn bộ write paths và có kiểm soát ở app/DB/network/account. Nếu hard read-only mode hoặc revoke SQL privileges được dùng, làm trong maintenance procedure và hiểu tác động tới DTS/internal jobs.

### 17.4. Kịch bản Spring Boot dưới load balancer

```mermaid
sequenceDiagram
    autonumber
    participant G as API Gateway/Ingress
    participant API as Spring Boot API Pods
    participant SRC as Source MySQL
    participant DTS as DTS
    participant DST as Destination RDS
    participant OPS as Release Controller
    OPS->>G: Bật trạng thái hạn chế writes
    OPS->>API: Dừng queue/cron writers và drain requests
    API->>SRC: Commit các transactions còn lại
    OPS->>DTS: Đợi incremental Undelayed ổn định
    DTS->>DST: Apply last pending transactions
    OPS->>SRC: Xác minh không còn new business writes
    OPS->>DST: Final consistency checks
    OPS->>API: Deploy endpoint/secret mới và refresh pools
    OPS->>G: Canary rồi mở traffic/write paths
    API->>DST: New transactions
```

Một số SDK/DB clients **pool connections** lâu, nên đổi environment variable mà không recreate Hikari datasource/Pods không chuyển ngay traffic. Khi chuyển, kiểm **đúng hostname/TLS identity/database/schema/account**, đóng kết nối cũ, readiness chỉ trả healthy khi có thể giao dịch với target mới. Không pin IP của DB endpoint.

### 17.5. Khi nào không nên thực hiện cutover?

Hủy/dời cửa sổ nếu:

- DTS task không healthy, source binlog retention còn quá ít so với backlog.
- Full/schema verification có critical mismatch chưa giải thích.
- Source còn writers không kiểm soát được.
- Target CPU/IOPS/space gần trần hoặc query compatibility tests fail.
- App vẫn dùng source IP literal/secret cũ chưa thể sửa.
- Reverse path/backup hoặc ownership/signer chưa rõ.
- Có DDL/large transaction đang chạy và lag tăng.
- Chưa có phương án phục hồi nếu target mất khả năng phục vụ.

### 17.6. Zero-downtime vs minimal-downtime

Online migration thường giúp giảm thời gian ngừng writes từ **thời gian sao chép hàng trăm GB** xuống **cửa sổ catch-up, verify và đổi ứng dụng**. Nhưng không tự đạt zero downtime: ngay cả khi vừa mở destination, user có thể bị 503 tạm thời vì application rollout, Hikari pool reconnect, cache state hoặc hidden write path. Cần benchmark và đặt **RTO/SLO cho migration cutover** thay vì dùng nhãn marketing.

## 18. Rollback/failback: phục hồi không được tạo hai writers

Một migration task một chiều **source → destination** không tự bảo đảm rollback sau khi destination bắt đầu nhận writes. Sau cutover, source đã **lạc hậu** nếu không có luồng reverse.

### 18.1. Ba mức rollback

| Phương án | Điều kiện | Hạn chế |
|---|---|---|
**Rollback trước khi mở destination writes** | Source vẫn giữ writer, destination chưa có new business writes | Dễ: tiếp tục source, sửa task/target |
**Failback với reverse DTS migration/sync** | Có link đích→nguồn, captures mới, consistency và ownership | Phức tạp: double-write, schema mapping, conflicts |
**Restore from backup/PITR** | Có backup và RPO/RTO được kiểm | Có thể mất changes sau backup, downtime lớn |

**Không tự chuyển ứng dụng về source ngay khi target có lỗi** nếu các writes mới ở target chưa được replicate về source. Nếu làm thế, đơn vừa thanh toán trên target có thể “biến mất” khỏi source sau rollback.

### 18.2. Reverse path phải được kiểm chứng

Tài liệu DTS cutover 2026 có kịch bản cấu hình **reverse incremental migration** destination → source như một phương án rollback. Tuy nhiên cần:

- Confirm link hỗ trợ chiều ngược, database versions, network và permissions.
- Có **source checkpoint/GTID** phù hợp; không assume chỉ bật incremental là đủ cho mọi tình huống.
- Không cho application business ghi **cả source và destination cùng một record**.
- Test update/delete, schema changes, out-of-order, primary key collisions.
- Đo lag reverse, verification và rollback cutoff.
- Khi hết rollback window, thu hồi reverse task và database credentials.

Với hệ thống có business requirements nghiêm ngặt, giữ source ở trạng thái **có thể áp reverse nhưng không nhận business writes** cho đến khi cần failback. Nếu tài liệu linked cutover yêu cầu tạm bật quyền write source cho DTS reverse, phải tách **DTS writer privilege** và **application writer privilege** rõ ràng.

### 18.3. Commit outcome uncertainty và idempotency

Giả sử API gửi transaction tới destination, DB commit rồi kết nối đứt trước khi HTTP response; app thấy timeout. **Không thể giả định transaction chưa commit** rồi retry tạo đơn hàng mới.

Thiết kế:

- **Idempotency key** của request/user/action với unique constraint ở destination.
- Khi response timeout, đọc **primary database đang được chọn** để xác minh business outcome.
- Dùng transactional outbox cho side effects gửi email/queue.
- Không retry `INSERT` có side effect vô hạn vì lỗi network tạm.
- Trong rollback, reconcile both DBs theo business keys và confirmed outcomes.

```sql
-- Dùng trên schema test; ví dụ tính duy nhất của thao tác đặt hàng.
CREATE TABLE order_requests (
    request_id VARCHAR(64) PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Primary key trong bảng không tự tạo entire idempotency protocol; app phải kiểm `request_id`, transaction boundaries và cách trả lại kết quả cũ khi duplicate requests.

### 18.4. Mẫu quyết định rollback

```text
Cutover checkpoint:
  source_writes_frozen_at:
  last_source_commit_position:
  dts_source_to_target_latency:
  full/incremental_verification_status:
  first_target_write_at:

If target fails before first target business write:
  return application to source (validated).

If target already accepted writes:
  check reverse sync health and coverage;
  freeze target business writes;
  verify source has caught up;
  then change routing once, without dual writers.
```

## 19. Data synchronization: lựa chọn đúng cho luồng dài hạn

### 19.1. One-way synchronization

```mermaid
flowchart LR
    APP["App writes RDS MySQL"]
    SRC["Source MySQL"]
    SYNC["DTS one-way synchronization"]
    TARGET["AnalyticDB / RDS report / PolarDB<br/>theo supported link"]
    BI["BI / reporting"]
    APP --> SRC --> SYNC --> TARGET --> BI
```

**One-way sync** phù hợp khi source tiếp tục là writer có thẩm quyền còn destination phục vụ workload đọc, analytics, search hoặc DR. Khác migration, **không có bước bắt buộc đổi app writer sang destination**, và task thường tiếp tục chạy để giữ dữ liệu theo kịp.

### 19.2. Khi nào nên chọn synchronization thay vì giữ migration incremental mãi?

| Yêu cầu | Vì sao sync thường phù hợp hơn |
|---|---|
Thêm/bỏ tables đang đồng bộ sau initial setup | Sync có feature online modify objects theo link |
Đồng bộ lâu dài nhiều tháng | Lifecycle/billing/monitoring tập trung cho steady-state |
Muốn two-way giữa compatible databases | DTS migration task không hỗ trợ mô hình đó |
Offload reporting theo giờ/phút | Sync bảo đảm nguồn dữ liệu đích tiếp tục được làm mới |
Data governance ETL/filter | Tính năng link có thể hỗ trợ mapping/filter và ETL |
DR theo region | Sync có thể là thành phần replication, kèm DR plan |

**DTS đồng bộ ≠ database HA cluster**: một backup system cần RPO/RTO, fencing, promotion, DNS/connection routing, recovery automation và kiểm tra consistency. Nếu write ở primary chết và replica sync có lag vài giây, promoting replica có thể mất những writes mới nhất; sync alone không cam kết RPO=0.

### 19.3. Bắt đầu sync cũng có Schema/Full/Incremental phases

Một synchronization task MySQL → RDS/analytic target cũng có thể khởi tạo schema, full data và bắt đầu incremental, không nhất thiết chỉ chạy CDC từ “thời điểm bấm Start”. Nếu chọn incremental-only trên destination rỗng, các bản ghi lịch sử không tự xuất hiện. Đọc target/source mapping và initialization mode theo scenario.

### 19.4. Online object modification khác schema migration

Theo FAQ, synchronization có thể **thêm/bỏ objects sau khi full synchronization hoàn tất và incremental bắt đầu** theo link. Nhưng:

- Không tự đưa historical rows của bảng mới vào đích nếu thao tác add không chạy initialization cần thiết.
- Thay column mapping/filter có thể cần rebuild/backfill.
- DDL event support khác nhau theo source/target.
- Đối với multi-table merging hoặc conflict mode, có giới hạn riêng.

Không tự mở wildcard sync cho mọi bảng mới chứa PII mà chưa có data classification và quyền truy cập.

## 20. Two-way synchronization: tránh split-brain và xung đột

### 20.1. Mô hình hai chiều

```mermaid
flowchart LR
    A["MySQL A"]
    FOR["DTS forward A → B"]
    B["MySQL B"]
    REV["DTS reverse B → A"]
    A --> FOR --> B
    B --> REV --> A
```

Two-way sync có thể được dùng trong một số cặp MySQL-compatible DB để phục vụ active-active workload, nhưng **không tự biến hai MySQL instances thành một serializable distributed database**. Khi cùng hàng được sửa ở cả A và B gần đồng thời, thứ tự áp dụng từ A sang B và B sang A khác nhau có thể làm **conflict**.

### 20.2. Các xung đột phổ biến

| Tình huống | Ví dụ | Rủi ro |
|---|---|---|
INSERT same PK | Cả hai DC tạo `order_id=1001` | Duplicate PK/conflict |
UPDATE same row | A cập nhật status `PAID`, B cập nhật `CANCELLED` | Lost update/tính nhất quán |
UPDATE missing row | A xóa row, B sửa cùng row | Apply failure hoặc skip |
DELETE/INSERT race | A delete, B recreate cùng key | Không nhất quán lịch sử |
Auto-increment collision | Cả hai DB phát sinh ID trong cùng space | Conflict khi replicate |
DDL cùng lúc | A/B thay schema khác nhau | Version drift/task failure |
FK cascading | Source cascade không tạo binlog events như expected | Related data inconsistency |

### 20.3. Nguyên tắc tốt: single owner cho từng record hoặc partition

Chia dữ liệu theo business ownership:

```text
Region A writes:
  orders with region_id='A'

Region B writes:
  orders with region_id='B'

Both sides replicate data to each other for read.
Each order row has exactly ONE business writer at a time.
```

Có thể dùng **disjoint ID ranges, globally unique IDs, tenant/home-region routing** để giảm collision. Tuy nhiên split key ranges không tự xử lý **shared inventory counter, account balance hoặc cùng một customer profile** có thể bị ghi ở hai nơi. Các loại dữ liệu này cần transaction coordination hoặc một canonical writer riêng.

### 20.4. Conflict policy trong DTS không tự giải quyết nghiệp vụ

DTS có **conflict detection/resolution policy** theo link; ví dụ cùng PK INSERT hai bên, missing UPDATE hoặc đổi dữ liệu chồng nhau. Một policy như ignore/overwrite có thể giữ sync chạy nhưng làm mất business update hợp lệ. Phải:

1. Xác định loại conflict và dữ liệu có thể bị mất.
2. Chọn ownership policy ở ứng dụng trước.
3. Chọn DTS conflict mode phù hợp business policy, được xác nhận bởi DBA/data owner.
4. Test same-key INSERT/UPDATE/DELETE giữa hai clusters và xác minh kết quả.
5. Cảnh báo conflict events; có thủ tục reconcile.

### 20.5. Chặn vòng lặp replicate

Two-way synchronization cần nhận diện bản ghi do chính DTS áp từ phía bên kia để không gửi ngược vô hạn. Hướng dẫn MySQL của Alibaba mô tả DTS có thể tạo một database tên `dts` trên các đích của forward/reverse tasks để **ngăn circular replication**. **Không tự xóa/sửa database này** khi task đang chạy. Đồng thời kiểm các topology native replication có thể bị ảnh hưởng bởi internal DTS objects.

### 20.6. RPO và consistency của read ở hai region

Ngay cả với zero-conflict, nếu A vừa commit rồi user ở B đọc trước khi DTS apply, B có thể trả bản cũ. Đây là **eventual consistency cross-region**; nếu nghiệp vụ yêu cầu read-your-writes, cần:

- Route reads sau ghi về owner region hoặc primary.
- Mang consistency version/watermark token rồi chờ/fallback.
- Không dùng hai-way eventual replication để quyết định trừ tồn kho/số dư chung mà không có coordination.
- Kiểm latency p95/p99 và log retention dưới network outage.

## 21. Change tracking: phát CDC cho consumers mà không có một DB đích cố định

### 21.1. Khi nào dùng change tracking?

- Invalidate/update Tair cache khi RDS order thay đổi.
- Đưa change events vào pipeline kiểm tra fraud hoặc gửi analytics.
- Đồng bộ chỉ số vào một hệ thống bespoke consumer.
- Fan-out theo **consumer groups** để nhiều downstream systems đọc cùng nguồn.
- Tích hợp Flink-DTS connector hoặc Kafka client theo mode được hỗ trợ.

```mermaid
flowchart LR
    SRC["RDS MySQL binlog"]
    CH["DTS change tracking channel"]
    CG1["Consumer Group A: cache updater"]
    CG2["Consumer Group B: audit event processor"]
    CG3["Consumer Group C: analytics stream"]
    RED["Tair cache"]
    AUD["Audit store"]
    BI["Lake/BI pipeline"]
    SRC --> CH
    CH --> CG1 --> RED
    CH --> CG2 --> AUD
    CH --> CG3 --> BI
```

Một DTS **change tracking task** có nguồn, tracked objects và consumer network/config; **consumer code** phải hiểu event schema và xử lý commit/ACK. DTS không mặc định chạy những business transformations của app.

### 21.2. Change tracking không tự exactly-once side effect

Nếu consumer nhận event `order PAID`, cập nhật cache, rồi crash trước ACK, DTS/SDK có thể gửi lại event. Vì vậy:

- Dùng **event_id/source commit identifier** cho deduplication.
- Xác nhận ACK **sau khi** side effect an toàn/được commit.
- Có dead-letter/quarantine cho event không parse được.
- Lưu consumer offset và idempotent target writes.
- Monitor consumer lag và backlog; không chỉ task state.

Theo DTS FAQ, consumer SDK có thể **gửi duplicate messages sau restart** do ACK/offset persistence semantics; không xây handler gửi tiền/email giả định “mỗi event luôn chỉ đến đúng một lần”.

### 21.3. Subscription và read-only sources

Theo tài liệu ngày **22/09/2026**, DTS change tracking hỗ trợ RDS MySQL với binlog requirements và consumer network thường cấu hình VPC. Một read-only instance chỉ dùng được nếu nó **thực sự lưu transaction logs cần thiết**. Không suy từ “read-only RDS” rằng mọi replica đều có change stream truy cập được.

### 21.4. Consumer retention và downstream SLA

Một task change tracking có retention/window được dịch vụ hỗ trợ nhưng không phải kho log vô hạn. Consumer ngừng vài ngày có thể mất cơ hội đọc offset cũ tùy retention. Cần:

- Alert consumer lag so với retention budget.
- Có cơ chế bootstrap/snapshot lại state nếu offset quá cũ.
- Dự báo DLQ size/retry policy.
- Khi mở consumer group mới, xác định bắt đầu từ điểm nào và cần full snapshot không.

## 22. Filtering, object mapping và ETL trong DTS

DTS hỗ trợ một số thao tác như:

- Map **database/schema name**, **table name** và **column name**.
- Filter rows theo điều kiện SQL ở link hỗ trợ.
- Chọn DML operations được replicate (chẳng hạn chỉ INSERT).
- ETL đơn giản hoặc data masking theo tính năng/source-target pair.
- Chọn subset các objects, thêm/bỏ sync objects.

### 22.1. Filtering có thể làm dataset đích không còn tương đương nguồn

Giả sử dùng điều kiện `status='PAID'` để chuyển đơn sang reporting store. Khi row từ `PAID` đổi thành `REFUNDED`, việc target giữ/xóa/upsert row phụ thuộc **cách DTS filter changes** trên link. Nếu chỉ replicate INSERT hoặc áp WHERE sai, target có thể mãi giữ trạng thái PAID. Hãy test transitions **in/out of filter**:

```text
NEW -> PAID -> REFUNDED
  Giai đoạn nào được target có row?
  Khi status rời filter, target nhận UPDATE/DELETE hay không?
  Khi status trở lại filter, target có insert/upsert không?
```

Không áp business filter phức tạp rồi dùng verification mặc định (vốn giả định dữ liệu tương đương) để kết luận target sai. Nếu cần full historical state, tốt hơn đồng bộ raw/canonical vào storage được kiểm và xây curated dataset bằng engine ETL.

### 22.2. Mapping names không sửa mọi SQL application

Nếu source `shop.orders` được map thành target `commerce.order_events`, các câu SQL của ứng dụng Spring Boot vẫn truy vấn `shop.orders` cho đến khi code/ORM/config được sửa. Migration mapping **không tự rewrite repositories, stored procedures, dashboards hoặc transaction semantics**.

### 22.3. Schema evolution/DDL cần kế hoạch

- Kiểm supported DDL/DML operations **cho đúng link**.
- Trong schema/full phases, freeze DDL theo cảnh báo DTS.
- Khi sync lâu dài, lập **expand-contract migrations** cho app cũ/mới.
- Xử lý triggers, FKs, generated/invisible columns và collation.
- Dùng DMS online DDL hoặc cách được DTS hướng dẫn, không tự chạy `pt-online-schema-change` nếu link cảnh báo.

### 22.4. Data governance khi sync đến analytics

Một task RDS → analytics có thể tạo **bản sao PII** ở đích. Phải phân quyền theo dữ liệu, có data classification, retention, GDPR/compliance theo phạm vi hoạt động và không đưa plaintext credentials vào ETL logs. DTS filter/masking features cần kiểm coverage; không dựa vào mapping để thay encryption hoặc data consent.

## 23. Spring Boot khi chuyển database endpoint: điều gì phải thay?

### 23.1. Config và connection pool

```yaml
# application.yml minh họa; KHÔNG chứa thông tin xác thực thật.
spring:
  datasource:
    url: ${JDBC_DATABASE_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 3000
      validation-timeout: 2000
      max-lifetime: 1800000
```

**Biến môi trường là reference/injection mechanism**, không phải nơi nên lưu secret dài hạn trong Git/IaC. Trong production, lấy DB credentials từ KMS Secrets Manager hoặc cơ chế được duyệt, bảo vệ TLS và least-privilege DB account. JDBC URL dùng đúng **destination RDS endpoint DNS** và SSL options tương thích MySQL Connector/J, không pin IP.

### 23.2. Deploy/rollout an toàn

1. Đưa URL/secret đích vào config version/secret manager được quản lý.
2. Test application startup/Actuator readiness với database đích ở môi trường test.
3. Nếu database cutover là **all-or-nothing** vì business invariants, tránh rolling rollout mà một số Pods ghi source và Pods khác ghi target cùng lúc.
4. Chỉ sau khi writes nguồn frozen và data verified, chuyển **toàn bộ write path** theo release sequence.
5. Drain in-flight transactions trước khi Pod shutdown; dùng timeout/retry có giới hạn.
6. Kiểm connection pools, long-running transactions và retry after commit uncertainty.

Một Blue/Green deployment hữu ích để test schema/queries trên target **bằng read-only credentials trước cutover**, nhưng đừng mở Green write traffic sớm trong lúc Blue vẫn ghi source nếu không có dual-write protocol đã thiết kế.

### 23.3. Flyway/Liquibase và ORM

Khi triển khai version mới, startup migration runner (Flyway/Liquibase) có thể vô tình chạy `ALTER TABLE` trên destination hoặc source **trong lúc DTS full migration**. Nên:

- Disable tự động schema migrations ở canary/read-only validation khi chưa được phép.
- Chạy DDL theo release plan tương thích và đúng phase.
- Kiểm Hibernate `ddl-auto` không vô ý sửa schema.
- Test stored procedures, charset/timezones, isolation level, SQL modes.
- Tránh dùng DTS database account làm app user hoặc ngược lại.

### 23.4. Cấu hình cutover như feature flag có ranh giới

Một số hệ thống dùng dynamic config để chọn source/destination endpoint. Cẩn thận:

```text
phase=BEFORE_CUTOVER
  business_writes: source only
  target: DTS only

phase=CUTOVER_FREEZE
  business_writes: paused / queued with bounds
  DTS: catch-up + final verify

phase=AFTER_CUTOVER
  business_writes: destination only
  source: failback standby/read-only according to plan
```

Không cho từng request tự chọn DB theo random flag/traffic split nếu cả hai databases không đồng bộ transactionally; đó là một dạng dual-write/split-brain không kiểm soát.

## 24. Năng lực xử lý: sizing DTS, log volume và hiệu năng đích

### 24.1. DTS không làm nguồn/đích miễn phí

DTS tiêu thụ tài nguyên của:

- **Source DB:** full table scans, metadata locks, binary log generation, transaction log retention, network.
- **DTS infrastructure:** collector, transport/cache, writer resources, retries.
- **Destination DB:** inserts, updates, deletes, index maintenance, redo/binlog, constraint/index checks.
- **Network:** bandwidth và RTT giữa các vùng hoặc on-premises, VPN/CEN/public.

Nếu target nhỏ hơn source và bị giới hạn IOPS, DTS có thể copy rất chậm dù instance class lớn. Nếu source có long-running transactions và table scan bị nghẽn, tăng DTS spec cũng không tự giải quyết.

### 24.2. Sizing theo đồng thời full data và CDC backlog

```text
Ví dụ lab giả định:

Total existing source data:          800 GiB
Full-load effective throughput:      40 MiB/s
  Theo phép chia thô:
  800 × 1024 / 40 / 3600 ≈ 5,69 giờ

Source change log generated:         15 MiB/s
Incremental apply during catch-up:   30 MiB/s
Net backlog reduction:               15 MiB/s

Nếu full phase tạo backlog tương đương 15 MiB/s × 5,69 giờ:
  backlog rough ≈ 300 GiB (mô hình lý thuyết)
  catch-up time ≈ 300 × 1024 / 15 / 3600 ≈ 5,69 giờ
```

**Không dùng hai kết quả này làm thời gian DTS cam kết.** Dataset bytes, MySQL binlog bytes, DTS RPS và destination write bytes **không có tỉ lệ 1:1**; full/incremental có thể chạy song song, throttling, compression/transaction complexity và bandwidth khác nhau. Ví dụ nhằm chứng minh phải đo **full load capacity và peak change rate** đồng thời.

### 24.3. Hạn chế nguồn log và cross-region

Tài liệu DTS migration scenarios tháng **09/2026** có những yêu cầu khuyến nghị/giới hạn nguồn như:

- Nguồn có bandwidth đủ, ví dụ **≥100 Mb/s** trong scenario guide đó.
- Để đồng bộ tối ưu, network RTT tới DTS nên thấp.
- Peak binlog/log volume phải nằm trong capacity của link (tài liệu mô tả ngưỡng nguồn như log dưới 1 TB/ngày ở tình huống tương ứng).
- Large transactions, BLOB và DDL tần suất cao có thể làm lag.
- Cross-region/cross-border có giới hạn bandwidth theo guide và có thể cần **Cloud Enterprise Network (CEN)** để tăng capacity.

Những giá trị này **không phải giới hạn chung cho mọi DTS link**, cần xem trang tương ứng cho source engine/region/spec. Không đặt global bandwidth số cố định cho toàn bộ kiến trúc chỉ dựa trên một migration example.

### 24.4. PK, indexes và constraints tác động target write

Index giúp query và verification nhưng mỗi INSERT/UPDATE trong full/incremental phải cập nhật indexes. Đôi khi load target với indexes đầy đủ chậm hơn tạo lại index sau import, nhưng **không tự bỏ indexes/foreign keys** để tăng tốc khi dữ liệu đang được phục vụ hoặc cần continuity; làm theo DTS/source-target supported schema plan và business integrity constraints.

### 24.5. Nhiều task dùng chung source

Một RDS có thể đồng thời phục vụ:

- DTS migration sang RDS mới.
- DTS sync sang AnalyticDB.
- DTS change tracking cho cache.
- Application queries và batch jobs.

Mỗi task thêm pressure lên source/binlog/network. Binlog được tạo cho **toàn bộ database** theo thiết kế; một link chọn vài bảng chưa chắc loại hết áp lực đọc log từ những bảng không chọn. Xem tổng task topology và event rates trước khi tạo nhiều tasks “độc lập”.

## 25. Giám sát, alerting và SLO truyền dữ liệu

### 25.1. Không chỉ giám sát "Running"

| Metric / trạng thái | Nguồn | Ý nghĩa |
|---|---|---|
DTS task state | DTS Console | Running, failed, paused, migrating/sync stages |
Full data progress | DTS migration/sync | Rows/objects progress, estimated count |
Incremental latency | DTS performance monitoring | Source→target backlog theo task timestamp |
Bandwidth/BPS | DTS link topology | Data transfer MB/s |
RPS | DTS writer/performance | Number of rows transferred per second |
Slow SQL count | DTS diagnostics/target DB | Apply blocked by slow target operations |
DDL operations | DTS metrics | Schema changes ảnh hưởng link |
Source binlog retention remaining | MySQL/RDS monitor | Thời gian còn để catch up trước mất logs |
Source CPU/IOPS/QPS | CloudMonitor/RDS/DAS | Full scan/CDC gây ảnh hưởng ứng dụng |
Destination CPU/IOPS/storage | CloudMonitor/RDS/DAS | Capacity apply/read after cutover |
Verification mismatch | DTS Data Verification | Rows/fields/schemas chưa phù hợp |
Business reconciliation | App/scripts được phê duyệt | Paid order amounts, inventory, ledger |
App p95/p99/5xx | ARMS/SLS/Ingress | Chất lượng thực tế sau switch |
Reverse sync lag (nếu có) | DTS reverse task | Failback window và dữ liệu cần khôi phục |
Task fee/usage | Billing/Cost Management | Incremental task không kết thúc, phát sinh phí |

### 25.2. Freshness SLO phải quy định scope

```text
Business event committed at source T0.
Target row visible at T1 after DTS applies it.

End-to-end visibility lag = T1 - T0.

Example SLO for read-only analytics:
  p99 lag <= 5 minutes during normal load.

Example cutover gate:
  no source writes + DTS incremental undelayed/stable
  + final business reconciliation pass.
```

Mốc 5 phút chỉ là **minh họa yêu cầu nghiệp vụ**, không phải SLA của DTS. Mỗi link có dashboard latency riêng; trong lúc nguồn không có event mới, heartbeat/timestamp metrics có thể gây hiểu lầm. Đo **bằng marker version/transaction** nếu cần xác nhận dữ liệu cụ thể đã xuất hiện.

### 25.3. Cảnh báo hành động

- Task status chuyển **Failed / Paused** ngoài window đã duyệt.
- Incremental lag tăng liên tục và **time-to-binlog-expiry** thấp.
- Full phase progress đứng yên kèm source/target CPU/IOPS cao.
- Target disk free space xuống dưới headroom được duyệt.
- Verification mismatch ở bảng critical.
- Missing PK/unique tables không được verify nhưng người vận hành coi đã pass.
- DTS task vẫn chạy tính phí sau cutoff/closeout đã phê duyệt.
- Unauthorized writes xuất hiện tại destination khi DTS còn sở hữu nó.
- Lag reverse task tăng trong rollback window.

### 25.4. Thiết kế dashboard theo run

Dashboard nên có task ID/type, source/target IDs (được masking phù hợp), current phase, startedAt, last successful checkpoint, source/target latency, full progress, verify status, incident owner và next action. Giới hạn log thông tin kết nối: không in **DB password, AccessKeySecret, JDBC URL có credentials hoặc PII**.

## 26. Billing và kiểm soát chi phí DTS

Tài liệu DTS **Billing overview (28/03/2026)** và **Billing methods (28/07/2026)** mô tả các nhóm phí khác nhau:

| DTS feature | Billing được nêu trong docs | Cần quản trị |
|---|---|---|
**Data migration** | Pay-as-you-go; instance configuration fee trong **incremental phase** + Internet traffic khi áp dụng | Dừng/kết thúc task sau cutover |
**Data synchronization** | Pay-as-you-go hoặc subscription, Serverless theo phiên bản/instance được hỗ trợ | Fee có thể tiếp tục **khi paused** |
**Change tracking** | Subscription/pay-as-you-go; instance và data transfer/traffic tùy mode | Consumer groups, retention, unused tasks |
**Data verification** | Pay-as-you-go theo task/mode khi có hỗ trợ | Verification resource use và billing |
**Dedicated cluster** | Model tính phí riêng | Không dùng cho nhu cầu nhỏ nếu không cần |

**Không khẳng định toàn bộ migration là miễn phí:** schema/full migration thường không tính **instance configuration fee** trong mode tài liệu mô tả, nhưng incremental phase có thể tính phí, **network/Internet traffic** có thể tính, và source/target DB/compute vẫn phát sinh phí. Thực tế phí còn tùy free trials, instance class, region và giá hiện hành.

### 26.1. Sai lầm phí phổ biến

1. Incremental migration đã xong business cutover nhưng vẫn chạy **nhiều tuần** không ai đóng.
2. Sync task paused vẫn bị tính phí theo pay-as-you-go.
3. Chuyển long-lived sync sang migration để “rẻ hơn” nhưng mất feature quản lý object/monitoring.
4. Không dự báo **Internet traffic**, đặc biệt cross-region/third-party endpoints.
5. Target RDS mới tạo sớm và chạy song song source RDS lâu hơn dự kiến.
6. Multiple DTS tasks cùng source gây tăng binlog/log retention, IOPS và storage.
7. Verification task quét data lớn làm tăng read load hoặc phí theo mode.

### 26.2. So sánh hai chiến lược có cùng dữ liệu

```text
Scenario A: One-time migration
  3 days initial + incremental catch-up
  1 cutover window
  2 days rollback observation (reverse path nếu được duyệt)
  then close DTS migration tasks.

Scenario B: Long-term data synchronization
  Schema/full initialization once
  Incremental sync 24/7 for 12 months
  Regular changes to object scope and monitoring
  recurring DTS charges + target DB/analytics resource charges.
```

Muốn chọn subscription hay pay-as-you-go cho sync, so sánh **thời hạn sử dụng, dự báo workload, quyền đổi/thuê instance và chính sách cam kết trả trước**. Không suy “subscription luôn rẻ hơn” nếu sử dụng ngắn hoặc có nhu cầu hạ cấu hình thường xuyên.

### 26.3. Budget guardrail

Đặt task owner, expiry/reminder trong change ticket hoặc infrastructure inventory, budget alerts cho DTS/RDS/network, và **post-migration cleanup checklist**. Sau khi kết thúc, thu hồi whitelist CIDRs không còn cần, rotate/revoke DB task credentials, xóa resource groups/tags test và xác minh billing mới.

## 27. Bảo mật và quản trị dữ liệu trong quá trình truyền

### 27.1. Encryption và least privilege xuyên đường dữ liệu

Một task đúng mạng vẫn có thể nguy hiểm nếu:

- Source credentials lưu plaintext trong IaC/Git.
- DTS operator dùng root Alibaba Cloud account.
- Whitelist mở `0.0.0.0/0` thay vì DTS CIDRs/private routing.
- Target DB không có TLS hoặc certificates không được kiểm.
- Dữ liệu nhạy cảm bị chuyển sang region/analytics tenant không có phê duyệt.
- Logging chứa raw PII hoặc SQL params nhạy cảm.

Áp **RAM role least privilege**, dedicated DB accounts, credential rotation, TLS theo engine/access method, OSS/KMS encryption nếu có intermediate data/snapshot; audit ActionTrail/DTS/RDS logs theo khả năng.

### 27.2. Source và destination đều là kho dữ liệu cần quản trị

Trong giai đoạn migration dài, cùng một bảng PII xuất hiện ở **hai database instances**. Vì vậy:

- Có owner cho cả hai nơi và retention/backup đúng quy định.
- Không dùng target RDS như playground công khai để developers xem production data.
- Data masking cho dev/test; không tự copy live customer database vào test account.
- Khi chuyển dữ liệu xuyên region/country, kiểm **data residency / legal/contractual constraints**.
- Định nghĩa lịch **decommission source** sau hết rollback window và thời gian giữ backup.

### 27.3. DDL, triggers và foreign-key cascades là rủi ro correctness

Với một số MySQL links, DTS **vô hiệu hóa foreign key checks/cascade operations ở phiên apply** hoặc không capture những thay đổi **không tạo binlog events**. Một cập nhật source do cascade/backup restore có thể không được reflect như mong đợi; behavior tùy scenario. Trước khi tin rằng mọi table liên quan đã sync:

1. Inventorize FKs, triggers, stored functions và out-of-band writers.
2. Xem link-specific DDL/DML/constraint limitations.
3. Test parent-child update/delete và compare child rows.
4. Không xóa FK constraints ở target ngoài change plan.
5. Sau migration, kiểm relational integrity cùng business logic.

### 27.4. Đừng lẫn Cloud RAM với SQL grants

RAM role có thể tạo DTS task nhưng chưa chắc có quyền SELECT MySQL tables; DB user có SELECT lại không có quyền tạo task qua Alibaba API. Cần kiểm riêng:

```text
Cloud control plane:
  RAM identity -> DTS API / RDS instance descriptors

Database data plane:
  DTS DB account -> MySQL SELECT/binlog/DDL/DML

Network:
  DTS service CIDRs / VPN/CEN/SG/whitelist -> DB port
```

### 27.5. Cấm ép bỏ precheck bằng quyền quá rộng

Nếu precheck fail vì binlog disabled, **GRANT ALL** không bật binary logging. Nếu table không có PK, mở RAM admin không thêm uniqueness. Nếu network bị chặn, disable TLS hoặc public DB không phải phương án mặc định. Giải quyết theo **lớp nguyên nhân** thay vì mở rộng toàn bộ quyền.

## 28. Runbook điều tra DTS: trạng thái task, dữ liệu và kết nối

### 28.1. Cây quyết định từ symptom đến layer

```mermaid
flowchart TD
    A["DTS task không đạt SLO"]
    B{"Precheck / connection thành công?"}
    C["Check RAM, MySQL GRANT, SG/VPC/DTS CIDR, TLS"]
    D{"Schema / Full phase hoàn tất?"}
    E["Check locks, PK/UNIQUE, DDL, source/target capacity"]
    F{"Incremental latency thấp và ổn định?"}
    G["Check binlog availability, apply RPS, target slow SQL, network"]
    H{"Verification critical tables pass?"}
    I["Check conflicts, writes ngoài DTS, mapping, event gaps"]
    J["Cutover checklist / business reconciliation"]
    A --> B
    B -- "Không" --> C
    B -- "Có" --> D
    D -- "Không" --> E
    D -- "Có" --> F
    F -- "Không" --> G
    F -- "Có" --> H
    H -- "Không" --> I
    H -- "Có" --> J
```

### 28.2. Bảng lỗi và xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xác minh và xử lý |
|---|---|---|
Precheck **Source Connection Failed** | VPC/SG/whitelist/DNS/port/TLS | Test connectivity, DTS CIDRs, source endpoint, TLS |
Precheck **Destination Failed** | Sai password, account thiếu quyền, target network | Xem DB grants, target status, SG |
Precheck binlog fail | `log_bin` off, `binlog_format` sai, `binlog_row_image` không FULL | `SHOW VARIABLES` / RDS config; sửa qua DBA |
Migration chỉ dừng ở Preparing | DTS đang traverse source objects/metadata | Đo source size, table count, chờ đúng phase; xem diagnostics |
Schema migration lỗi | DDL unsupported, missing privileges, type mismatch | Chọn object scope và mapping, xem task log |
Full phase chậm bất thường | Source scans, PK thiếu, target IOPS/CPU bottleneck | Slow SQL, system metrics, DTS spec |
Incremental lag tăng | Source binlog MB/s > apply capacity | DTS BPS/RPS, network, target CPU/IOPS, large transactions |
Incremental task không tự dừng | Bình thường khi chọn incremental | Chỉ kết thúc theo cutover/owner approval |
Task fail sau pause dài | Binary logs đã purge/retention thiếu | Log availability; rebuild task nếu mất gap |
Target thiếu rows lịch sử | Chỉ chọn incremental, bỏ full | Reconfigure/full migration và reconcile |
Target khác source | Target có writers khác, conflicting PK, DDL/mapping | Check target audit, conflict mode, verification |
Verification pass nhưng bảng thiếu PK bị bỏ | Unsupported table coverage | Đọc verification details, tự đối soát bảng đó |
Verification phát hiện schema khác | Mapping/triggers, collations, DDL trong task | Review source/target schema và map |
Task Running nhưng target stale | Apply lag, task stalled không báo fail, source idle/heartbeat | Marker transaction test và metrics |
Duplicate rows ở target | PK thiếu, retry/mapping, conflicting inserts | Unique constraints, exactly-once option nếu link hỗ trợ |
Two-way conflict | Hai bên ghi cùng PK hoặc cùng row | Business ownership policy, DTS conflict logs |
Flink consumer nhận event lặp | At-least-once/offset ACK/restart | Dedup/event_id, idempotent sink |
API 500 sau cutover | JDBC URL/SSL/schema/credentials sai | Hikari pool, Spring Boot logs, target permissions |
App tạo hai đơn sau timeout | Retry side-effect không idempotent | Business idempotency key + strong DB outcome check |
Source còn writes sau cutover | Một cron/worker/admin app chưa quiesced | DB audit, freeze, reconcile hai DB trước failback |
Chi phí DTS vẫn tăng | Incremental migration/sync vẫn chạy hoặc sync paused | DTS task inventory, Billing và closeout |
Client đọc source cũ | Hikari DNS/pool connection còn tồn tại | Rolling restart/recreate pools và single-writer gate |

### 28.3. Quy trình khi DTS lag tăng đột ngột

1. Xác định **task class và thời điểm**: migration hay sync, đang full hay incremental?
2. Xem **Bandwidth, RPS, task latency** qua DTS Performance Monitoring.
3. So source binlog generation MB/s và target apply capacity, cảnh báo log retention.
4. Xem target **slow SQL/locks/indexes**; có DDL hoặc big transaction gần thời điểm lag tăng không?
5. Nếu source vẫn khỏe nhưng DTS apply chậm, xem network, instance spec, retry/backoff và quota.
6. Tạm giảm bulk DML/jobs tại source nếu được phép và không ảnh hưởng giao dịch quan trọng.
7. Không cutover khi lag còn cao hoặc khó giải thích; kiểm lại data verification sau khi catch up.
8. Khi mở rộng DTS instance spec, đo trước/sau RPS/lag và target IO, không chỉ tăng spec để báo “đã xử lý”.

### 28.4. Nếu mất binlog không được tự resume bừa bãi

Một số task có thể resume nhưng source logs đã bị purge, tạo **gap trong dữ liệu**. Nếu task fail do missing binary log:

- Không xóa source/target DB tables ngay.
- Ghi task checkpoint và phạm vi logs bị thiếu.
- So sánh trạng thái database, query mismatches, backup khả dụng.
- Chọn restore/backfill/full rebuild đúng theo DTS guide cho link.
- Chỉ tạo task mới sau khi xử lý **duplicate/conflict ở destination**.
- Không kết luận successful restart = mọi dữ liệu đã được lấp gap.

### 28.5. Khi có DDL/foreign key mismatch

Đối với MySQL:

- Kiểm schema hash/DDL definitions và timestamp thay đổi.
- Kiểm triggers/cascading operations không xuất hiện đầy đủ trong binlog.
- Xem charset `utf8mb4`, collation, generated/invisible columns, index type.
- Nếu target khác engine, kiểm data type mapping (decimal precision, JSON, BLOB, timezone).
- Khắc phục trên **test hoặc maintenance window**, sau đó chạy verification lại.

## 29. Bài thực hành tổng hợp: migration RDS MySQL và lựa chọn sync

### 29.1. Bối cảnh lab

Một team có một **RDS MySQL nguồn test** `shop_source_lab` và một **RDS MySQL đích test** `shop_target_lab` trên Alibaba Cloud. Ứng dụng Spring Boot phục vụ API đơn hàng, có bảng `orders` và `order_items`; muốn mô phỏng chuyển ứng dụng sang RDS mới. Sau đó team phải **đề xuất** một synchronization task khác cho reporting, nhưng không nhất thiết tạo và chạy dịch vụ dài hạn.

**Chỉ lab account có quyền, data giả, chi phí được duyệt.** Không thay DTS tasks production, không đổi cấu hình binlog của database shared, không mở public IP/whitelist rộng, không chạy load test quá quota, không gửi dữ liệu khách hàng thật sang account thử nghiệm. Các mã tài nguyên có hậu tố `_lab` chỉ là ví dụ.

### 29.2. Tài nguyên và quyền

| Tài nguyên | Cấu hình lab đề xuất | Guardrail |
|---|---|---|
Source | RDS MySQL test, vài nghìn rows | Backup, binlog retention |
Destination | RDS MySQL test, schema sạch | RDS IOPS/storage đủ |
DTS task | Schema + Full + Incremental | Pay-as-you-go, budget alert |
Data verification | Full + incremental nếu link hỗ trợ | Đo load và coverage |
App | Spring Boot test / ECS hoặc ACK test | Config endpoint qua secret refs |
Accounts | Dedicated DTS source/target + app read/write | Least privilege, không dùng root |
Network | Same region/private routes nếu có thể | SG/CIDR review, TLS |
Metrics | DTS, CloudMonitor/RDS, Spring Boot/SLS | Không log password/PII |
Rollback | Snapshot/backup trước cutover | Không xóa source ngay |

### 29.3. Schema và fixture mẫu

```sql
-- Chỉ chạy trong SOURCE TEST database do lab sở hữu.
CREATE TABLE IF NOT EXISTS orders (
    order_id BIGINT PRIMARY KEY,
    request_id VARCHAR(64) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    amount_vnd DECIMAL(18,2) NOT NULL,
    updated_at DATETIME(3) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS order_items (
    item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INT NOT NULL,
    unit_price_vnd DECIMAL(18,2) NOT NULL,
    KEY idx_order_id(order_id)
) ENGINE=InnoDB;

INSERT INTO orders(order_id, request_id, status, amount_vnd, updated_at)
VALUES
    (1001, 'lab-request-1001', 'NEW', 100000.00, NOW(3)),
    (1002, 'lab-request-1002', 'PAID', 200000.00, NOW(3));

INSERT INTO order_items(item_id, order_id, sku, quantity, unit_price_vnd)
VALUES
    (5001, 1001, 'sku-a', 1, 100000.00),
    (5002, 1002, 'sku-b', 2, 100000.00);
```

**Đây là fixture rất nhỏ cho thực hành**, chưa có foreign key trong `order_items` để tránh ràng buộc apply làm khó demo; production schema cần constraints theo business invariant. Nếu chạy lại các INSERT trên một DB chưa reset fixture, sẽ bị lỗi PK; reset/cleanup chỉ đúng schema test theo quyền và runbook.

### 29.4. Task A — migration

1. Kiểm source/target MySQL version/region/access type và bảng dữ liệu test.
2. Xác minh binlog config qua read-only SQL và RDS console; bảo đảm retention theo guide.
3. Tạo DTS migration task, chọn đúng hai instances và database accounts.
4. Chọn **Schema, Full, Incremental**, select `orders` và `order_items`.
5. Trên target, không cho app nào ghi vào hai bảng; precheck và start.
6. Theo dõi schema/full progress. Sau full, tiếp tục đọc incremental latency.
7. Trong khi migration đang chạy, tạo một update tại source:

```sql
-- Chạy trên SOURCE TEST, sau initial full load hoặc khi demo CDC.
UPDATE orders
SET status = 'PAID', updated_at = NOW(3)
WHERE order_id = 1001;
```

8. Sau khi DTS catch-up, kiểm target có `order_id=1001` ở trạng thái `PAID`; ghi lại source update timestamp, target visible timestamp, lag.
9. Chạy data verification nếu link hỗ trợ; ghi coverage/row differences, đồng thời chạy critical aggregate checks.
10. Quiesce writes nguồn trong lab, đợi incremental Undelayed, lưu checkpoint.
11. Đổi Spring Boot test JDBC endpoint sang target bằng cấu hình/secret được duyệt, redeploy app test hoặc refresh pool đúng cách.
12. Thử API GET/POST test mới; xác minh target đang là writer duy nhất và source không nhận business writes.
13. Rollback drill theo **test plan**: không đổi lại source nếu destination đã có writes mà chưa bảo đảm reverse copy; có thể simulate rollback **trước first target write** nếu muốn lab đơn giản.
14. Đóng DTS task sau khi kết thúc test/recovery window; kiểm billing và revoke credentials.

### 29.5. Task B — mô hình hóa synchronization cho analytics

Đề bài: sau migration, doanh nghiệp muốn **RDS MySQL mới → analytic store** đồng bộ đơn hàng với độ trễ p99 tối đa **5 phút**. Hãy đề xuất:

- **DTS one-way synchronization** nếu liên kết RDS MySQL → target analytic đã được product hỗ trợ.
- Schema/full initialization và incremental CDC, retention, PK và data filters.
- Mapping `shop.orders` → curated reporting objects; xem tính tương thích data types.
- **Không** cho analytics target trở thành writer cho giao dịch order.
- Xử lý row update/refund và duplicate events đúng semantics.
- Verification, lag alerts, target query SLA và cost hàng tháng.

Nếu mục đích chỉ là **event stream để tự cập nhật Tair cache hoặc tính toán nghiệp vụ**, học viên phải giải thích vì sao **DTS Change Tracking** có thể phù hợp hơn DB-to-DB synchronization. Nếu đích là DLF-managed OSS data lake, cần thêm Flink/DataWorks/table format; **DTS không tự thay toàn bộ lakehouse ETL**.

### 29.6. Bài toán two-way sync có xung đột

Giả sử MySQL A/B đều có:

```text
Row order_id=1001:
  A: status=PAID
  B: status=CANCELLED
```

Học viên cần:

1. Nêu vì sao transaction ordering chỉ theo từng DB không quyết định business outcome toàn cầu.
2. Chọn home-region/single-writer ownership rule cho `order_id`.
3. Phân biệt **business conflict resolution** với DTS technical conflict mode.
4. Tạo test cases simultaneous INSERT, UPDATE, DELETE, auto-increment collision.
5. Đề xuất cutover sang single-writer nếu yêu cầu correctness không thể thỏa active-active.

Không buộc học viên triển khai two-way ở account test khi link không hỗ trợ hoặc không đủ quyền/chi phí; một bản thiết kế và test matrix có lý giải là đủ.

### 29.7. Positive và negative validation matrix

| Test | Hành động | Kỳ vọng |
|---|---|---|
Schema success | DTS tạo tables ở target | Schema phù hợp trong scope supported |
Full data | Source fixture có 2 orders, 2 items | Target có cùng records sau full |
Incremental update | UPDATE source status NEW → PAID | Target nhìn thấy update sau lag |
Migration target writer deny | Không cấp app writes tới target trước cutover | Không có business side effects ở target |
Data verification | Kiểm full/incremental và metadata | Coverage được ghi, critical mismatch = 0 |
Binlog requirements | Kiểm `ROW/FULL` và retention | Precheck PASS, không tự sửa prod |
Network negative | Thử scope/role test thiếu quyền hợp lệ | Task bị từ chối đúng lớp, không mở rộng IAM tùy tiện |
Cutover quiesce | Tắt các write paths và đợi catch-up | Source business writes = 0 |
Target app | Spring Boot mở kết nối RDS target | API đọc/ghi đúng schema và transaction |
Retry idempotency | Retry same request ID | Không tạo duplicate orders |
Rollback | Quay về source trước target writes hoặc qua reverse có kiểm | Không mất writes/split-brain |
Cost cleanup | End DTS lab task | Không còn incremental task tính phí ngoài ý muốn |

### 29.8. Mẫu báo cáo cần nộp

```text
Project / owner / test environment:
Source DB engine, version, region:
Target DB engine, version, region:
DTS task ID, type, link class, billing:
Objects included / excluded:
Schema & data type mapping notes:
Binlog ROW/FULL and retention:
Precheck PASS / warnings:
Full data rows/bytes/time:
Incremental initial lag / peak / pre-cutover lag:
Target RDS CPU/IOPS/storage:
Verification mode, coverage, mismatch count:
Business reconciliation amounts:
Cutover freeze start/end, JDBC URL host change:
Rollback/failback tested? constraints:
Security/audit: RAM, MySQL grants, whitelist, TLS:
Estimated recurring DTS and RDS charges:
Cleanup/revocation evidence:
```

**Một báo cáo chỉ ghi “DTS Completed” chưa đạt** nếu không chứng minh nguồn/đích nhất quán theo scope nghiệp vụ, app thật sự dùng endpoint mới, không có double writes và tài khoản/task thừa đã được xử lý.

## 30. Những nhầm lẫn phổ biến về DTS

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
“DTS migration và synchronization là hai tên cho cùng một task.” | Có mục tiêu/lifecycle/features/billing khác nhau, không convert trực tiếp. |
“Migration chọn incremental thì task sẽ tự dừng khi đuổi kịp.” | Incremental chạy liên tục tới khi operator kết thúc/terminate theo quy trình. |
“Schema+Full-only cho phép nguồn tiếp tục ghi không sao.” | Full-only không capture changes sau snapshot; cần quiesce writes. |
“Chỉ cần chạy full rồi tạo incremental sau là không mất event.” | Có thể có gap giữa full và thời điểm incremental bắt đầu. |
“DTS tự di chuyển users/passwords và mọi stored procedures.” | Schema scope khác nhau theo link; SQL accounts/grants cần xử lý riêng. |
“Cứ có hai database được hỗ trợ thì có two-way sync.” | Hỗ trợ theo **specific source-target link/versions**, không mặc định. |
“Data sync lâu dài nên dùng migration task vô hạn vì không khác gì.” | Synchronization có feature online object modifications, two-way và billing riêng. |
“Change tracking tự apply vào RDS đích.” | Consumer/connector phải nhận events và xử lý side effects. |
“Data verification PASS tức mọi bảng và mọi row được so sánh 100%.” | Scope/method/support/PK/coverage có giới hạn; xem report chi tiết. |
“DTS precheck PASS chắc chắn migration hoàn thành chính xác.” | Precheck không thay performance, final verification và business checks. |
“Không có primary key cũng không sao.” | Dễ duplicate/update ambiguity, verification và full scan có hạn chế. |
“Source MySQL bật binlog là đủ.” | Còn `ROW`, `FULL`, retention, privileges, source/target compatibility. |
“Binlog retention 1 ngày luôn đủ.” | Pause/lag/full load có thể dài hơn; theo guide từng link. |
“Tăng retention sau khi log bị purge sẽ tự khôi phục dữ liệu.” | Log events đã mất không tự xuất hiện lại. |
“Lag báo 0 giây nghĩa mọi critical row đã được đối chiếu.” | Cần marker/verification và kiểm scope/clock/heartbeat. |
“Task Running nghĩa target đã sẵn sàng làm writer.” | Có thể còn lag, full phase, schema mismatches hoặc testing chưa pass. |
“Có DTS thì không cần tạm ngừng writes lúc cutover.” | Quiesce writers để tránh split-brain và final reconcile. |
“Đổi JDBC URL là hoàn thành migration.” | Connection pools, cron/jobs, background writers, secret/TLS còn cần đổi. |
“Rollback chỉ cần đổi hostname về source.” | Nếu target đã nhận writes, source có thể lạc hậu; cần reverse/failback/reconcile. |
“Reverse incremental có thể tạo ở bất kỳ thời điểm nào mà không cần checkpoint.” | Cần link supported, trạng thái nguồn/đích và log positions đúng. |
“Two-way đồng nghĩa database ACID toàn cầu.” | Concurrent writes cùng row có thể conflict; cần ownership/concurrency design. |
“DTS conflict ignore là business rule phù hợp mọi đơn hàng.” | Có thể bỏ mất updates, cần xử lý nghiệp vụ theo source of truth. |
“Tách ID ranges giải quyết mọi conflict.” | Shared counters/balance/profile vẫn có thể update chồng nhau. |
“Schema mapping đổi tên table tự sửa ORM code.” | App SQL/queries/config vẫn phải thay. |
“Filter chỉ chuyển PAID rows luôn đúng sau refund.” | Records chuyển ra khỏi filter cần delete/update semantics phù hợp. |
“DTS hỗ trợ DDL nên có thể chạy mọi online DDL tool.” | Supported DDL khác theo link; một số pt-online-schema-change flows không được hỗ trợ. |
“Data sync vào analytics không cần dữ liệu gốc được bảo mật.” | Bản sao dữ liệu cần IAM, encryption, retention và classification. |
“RDS private endpoint đã cho DTS đủ quyền.” | Cloud RAM, database GRANT và network là ba lớp độc lập. |
“Mở `0.0.0.0/0` và cấp DBA là cách sửa precheck nhanh.” | Tăng rủi ro, thường không chữa lỗi binlog/mapping. |
“Full migration free nghĩa toàn bộ dự án không phát sinh phí.” | Incremental/DTS traffic, source/target RDS, logs, network còn tính phí. |
“Pause sync thì không bị tính phí.” | Pay-as-you-go sync có thể vẫn tính phí khi paused. |
“Task đã không cần mà vẫn chạy không ảnh hưởng gì.” | Có thể phát sinh phí và giữ credentials/network access thừa. |
“DTS tự thay database backup/PITR.” | DTS là truyền dữ liệu, không thay restore point độc lập. |
“Mất kết nối sau COMMIT chứng minh transaction rollback.” | Commit outcome bất định; cần idempotency và xác minh. |
“MySQL CDC đảm bảo every external side effect exactly-once.” | Consumer/sink cần idempotency, ACK/offset handling. |
“Row count bằng nhau là dữ liệu chính xác.” | Có thể sai content, amount, FK, state transition và ordering. |
“Source và target có cùng schema nên app chắc chắn chạy.” | Connection/TLS, SQL mode, collations, query plans và transactions vẫn khác. |
“DTS không thể tạo tải đáng kể.” | Full scan, apply indexes và verification ảnh hưởng source/target CPU/IOPS. |

## 31. Câu hỏi ôn tập

1. DTS hỗ trợ những nhóm chức năng nào và trách nhiệm nào vẫn thuộc ứng dụng/DBA?
2. Phân biệt migration, synchronization, change tracking và data verification theo mục tiêu, lifecycle và đối tượng đích.
3. Khi nào nên dùng full-only migration và phải dừng writes của nguồn lúc nào?
4. Vì sao online migration thường cần chọn **Schema + Full + Incremental** ngay từ đầu?
5. Điều gì có thể mất nếu chạy full task T0–T1 rồi mới tạo một incremental task tại T2?
6. DTS incremental migration có tự dừng khi lag bằng 0 không? Vì sao điều này liên quan đến billing?
7. Một nguồn RDS MySQL đang phục vụ đơn hàng muốn đồng bộ sang AnalyticDB trong 12 tháng: chọn migration hay synchronization? Giải thích.
8. Nếu chỉ muốn chuyển CDC cho một consumer cập nhật cache, khi nào change tracking phù hợp hơn direct sync?
9. Data migration task có đổi trực tiếp thành data synchronization task được không?
10. Hãy vẽ data flow MySQL binlog → DTS collector → writer → destination.
11. Ba yêu cầu `log_bin`, `binlog_format=ROW`, `binlog_row_image=FULL` có ý nghĩa gì?
12. Vì sao binlog retention phải dài hơn thời gian pause/outage/catch-up?
13. Nếu binlog đã purge một đoạn quan trọng, tăng retention lúc đó có chữa được không?
14. Tại sao bảng không có PK/UNIQUE gây rủi ro duplicate và verification coverage?
15. Trong cặp RDS MySQL → RDS MySQL, bạn sẽ xác định quyền source/target account thế nào?
16. Phân biệt RAM DTS operator, database user và network permission.
17. Vì sao test connectivity không chứng minh source DB account có đủ quyền CDC?
18. Cần kiểm điều gì khi DTS tự thêm CIDR vào RDS whitelist?
19. Heterogeneous Oracle → MySQL cần review những data type/DDL/SQL semantics nào?
20. Source DDL trong schema/full migration có thể làm task lỗi thế nào?
21. “Ignore Errors and Proceed” với target table đã có records tiềm ẩn rủi ro gì?
22. Full load 800 GiB với thông lượng 40 MiB/s mất khoảng bao lâu theo mô hình đơn giản và vì sao thực tế khác?
23. Nếu source tạo binlog 20 MiB/s nhưng target chỉ apply 15 MiB/s, lag sẽ diễn biến thế nào?
24. Những metric BPS, RPS, migration lag và target slow SQL giúp phân loại bottleneck ra sao?
25. Vì sao DTS task Running không thể là điều kiện cutover duy nhất?
26. So sánh full data verification với incremental verification; giới hạn của tables thiếu PK là gì?
27. Business reconciliation cần kiểm gì ngoài `COUNT(*)`?
28. Vì sao so sánh rows trong lúc source vẫn ghi có thể tạo mismatch giả?
29. Liệt kê tất cả các write paths ứng dụng cần quiesce trước cutover.
30. Tại sao một vài Pods Spring Boot còn JDBC connections source sau khi environment variable đã thay?
31. Khi nào nên tạm dừng/terminate chiều migration đầu để mở destination writer?
32. Nếu cutover gặp lỗi sau khi target nhận 10 đơn mới, có thể quay về source bằng cách đổi URL không? Cần gì trước?
33. Khi nào reverse DTS task phù hợp để chuẩn bị failback?
34. Vì sao single-writer invariant quan trọng hơn “hai DB đều đang online”?
35. Two-way sync có thể conflict ở INSERT/UPDATE/DELETE như thế nào?
36. Một policy “ignore conflict” có thể làm mất cập nhật hợp lệ ra sao?
37. Vì sao disjoint ID ranges không giải quyết vấn đề account balance cùng được sửa ở hai region?
38. Tại sao data synchronization không tự thay database HA/PITR?
39. Trong change tracking, vì sao một consumer có thể nhận duplicate messages sau restart?
40. Consumer phải ACK trước hay sau khi ghi side effect? Điều gì cần bảo đảm?
41. Filter chỉ đồng bộ status PAID có thể sai sau refund như thế nào?
42. Khi một task sync bị pause, vì sao có thể vẫn bị tính phí và tăng backlog?
43. Một database source có 3 DTS tasks đồng thời làm ảnh hưởng performance ra sao?
44. Tại sao không nên dùng root/AdministratorAccess cho từng task DTS?
45. Bạn sẽ kiểm soát dữ liệu cá nhân khi chuyển sang analytics/region khác bằng những bước nào?
46. Những thành phần cost nào thường bị bỏ qua khi chỉ nhìn phí DTS instance?
47. Hãy xây runbook cho lỗi incremental migration sau khi MySQL logs bị purge.
48. Đề xuất alert cho migration task trong 24 giờ trước cutover.
49. Thiết kế một test xác nhận Spring Boot không tạo đơn trùng khi database commit rồi connection timeout.
50. Hãy viết kế hoạch go/no-go cho cutover dựa trên verification, lag, quiesce, rollback và target capacity.

## 32. Tài liệu tham khảo chính thức

Các tài liệu Alibaba Cloud DTS dưới đây được đối chiếu theo **tháng 11/2026**. Chỉ sử dụng thông số chính xác cho **source-target link, region, engine, minor version, instance class và network access method** của hệ thống thật.

### Tổng quan, lựa chọn migration/synchronization và task configuration

- [DTS — FAQ: Differences between migration and synchronization](https://www.alibabacloud.com/help/en/dts/faq)
- [DTS — Migration scenarios and supported links](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios)
- [DTS — Getting started: Data migration guide](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task)
- [DTS — Configure a migration task in the new DTS console](https://www.alibabacloud.com/help/en/dts/getting-started/configure-a-data-migration-task-using-the-new-dts-console)
- [DTS — Configure a data migration task in a dedicated cluster](https://www.alibabacloud.com/help/en/dts/user-guide/configure-a-data-migration-task)
- [DTS — Migration issues and FAQ](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues)
- [DTS — Source and destination synchronization limitations](https://www.alibabacloud.com/help/en/dts/support/data-synchronization-and-migration-share-the-same-source)

### MySQL binlog, restrictions, synchronization và two-way conflicts

- [DTS — Source database binary log checks](https://www.alibabacloud.com/help/en/dts/user-guide/precheck-on-the-binary-logging-of-the-source-database)
- [DTS — Prepare MySQL accounts and binary logging](https://www.alibabacloud.com/help/en/dts/user-guide/create-an-account-for-a-self-managed-mysql-database-and-configure-binary-logging)
- [DTS — Considerations and limits for migrating from MySQL](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-migrating-data-from-a-mysql-database)
- [DTS — Considerations and limits for synchronizing from MySQL](https://www.alibabacloud.com/help/en/dts/user-guide/precautions-and-limits-for-synchronizing-data-from-a-mysql-database)
- [DTS — Prepare database accounts for synchronization](https://www.alibabacloud.com/help/en/dts/user-guide/prepare-the-database-accounts-for-data-synchronization)
- [DTS — Two-way synchronization between MySQL instances](https://www.alibabacloud.com/help/en/dts/user-guide/configure-two-way-data-synchronization-between-mysql-instances)
- [DTS — Conflict resolution policy](https://www.alibabacloud.com/help/en/dts/user-guide/configure-a-conflict-resolution-policy)
- [DTS — Synchronize an entire instance (limited canary feature)](https://www.alibabacloud.com/help/en/dts/user-guide/synchronize-entire-instance)

### Verification, cutover, monitoring và stop task

- [DTS — Configure data verification](https://www.alibabacloud.com/help/en/dts/user-guide/enable-data-verification)
- [DTS — View data verification results](https://www.alibabacloud.com/help/en/dts/user-guide/view-data-verification-details)
- [DTS — Data verification issues](https://www.alibabacloud.com/help/en/dts/support/data-validation-problem-set)
- [DTS — Workload switchover and rollback procedure](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1)
- [DTS — Stop a data migration task](https://www.alibabacloud.com/help/en/dts/user-guide/stop-a-data-migration-task)
- [DTS — Monitor incremental migration status and performance](https://www.alibabacloud.com/help/en/dts/user-guide/view-the-connection-status-and-performance-of-incremental-data-migration)

### Change tracking và billing

- [DTS — Get started with change tracking](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-change-tracking-task)
- [DTS — Create an RDS MySQL change tracking task](https://www.alibabacloud.com/help/en/dts/user-guide/track-data-changes-from-an-apsaradb-rds-for-mysql-instance)
- [DTS — Manage consumer groups](https://www.alibabacloud.com/help/en/dts/user-guide/manage-consumer-groups)
- [DTS — Troubleshoot change tracking tasks](https://www.alibabacloud.com/help/en/dts/user-guide/troubleshoot-issues-in-change-tracking-tasks)
- [DTS — Billing overview](https://www.alibabacloud.com/help/en/dts/product-overview/billing-overview)
- [DTS — Billing methods](https://www.alibabacloud.com/help/en/dts/product-overview/billing-methods)
- [DTS — Change the billing method](https://www.alibabacloud.com/help/en/dts/product-overview/change-the-billing-method)

**Ngày đối chiếu:** 29/11/2026. Một số mốc cập nhật quan trọng: DTS FAQ **31/08/2026**, migration scenarios **22/09/2026**, new-console migration guide **12/10/2026**, verification **12/10/2026**, switchover procedure **20/06/2026**, two-way MySQL **22/09/2026**, MySQL synchronization limitations **13/10/2026**, change tracking MySQL **22/09/2026**, billing methods **28/07/2026**. Tài liệu có thể thay đổi; kiểm lại releases/linked task limitations trước khi mở production changes.

**Kết luận:** **Migration** phù hợp với một điểm chuyển nguồn dữ liệu và cần quy trình **schema/full/incremental → verify → quiesce writes → cutover → rollback window → close task**. **Synchronization** phù hợp luồng dữ liệu dài hạn và đòi hỏi quản lý lag, tài nguyên, quyền, data ownership và nếu hai chiều thì cả conflict policy. **Change tracking** cung cấp sự kiện cho consumer nhưng yêu cầu tự xử lý deduplication/offset/idempotency. DTS giảm công sức truyền dữ liệu, song kiến trúc chỉ an toàn khi **không tạo hai writers không điều phối, có kiểm chứng nghiệp vụ, có phương án failback và theo dõi chi phí/vòng đời task**.
