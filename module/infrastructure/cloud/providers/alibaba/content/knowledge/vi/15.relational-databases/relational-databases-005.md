# Read replica, read/write splitting và tính nhất quán khi đọc

## 1. Tại sao thêm replica vẫn có thể khiến người dùng thấy dữ liệu cũ?

Một ứng dụng đặt hàng bằng Spring Boot chạy trên ACK ghi trạng thái đơn hàng thành công vào **ApsaraDB RDS for MySQL**, sau đó gọi API lấy chi tiết đơn hàng. Khi chỉ có primary, thao tác thường trả dữ liệu mới. Nhóm vận hành thêm **read-only instance** và bật **read/write splitting** để giảm CPU của primary. Kết quả: đơn hàng vừa thanh toán thỉnh thoảng vẫn hiện `PENDING`, dù API cập nhật đã trả `200` và transaction đã commit.

Lỗi này không nhất thiết là mất dữ liệu. Primary đã commit, nhưng **replica có thể chưa apply transaction mới**; một truy vấn `SELECT` được gửi tới replica sẽ tạm đọc bản cũ. Đây là đánh đổi kinh điển khi **mở rộng năng lực đọc** qua asynchronous replication.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, tích hợp sự kiện; thực hành kiến trúc an toàn, mở rộng, giám sát và tối ưu chi phí. Bài thuộc chương **Cơ sở dữ liệu quan hệ** này tập trung vào **read replica, read/write splitting và tính nhất quán khi đọc**, ưu tiên ví dụ **ApsaraDB RDS for MySQL**, đối chiếu **PolarDB for MySQL** và nêu các khác biệt cần lưu ý với **RDS for PostgreSQL**.

Sau bài học, người học có thể:

- Phân biệt **HA standby**, **read-only replica**, **primary/RW node**, **database proxy endpoint** và bản sao backup.
- Thiết kế đường truy vấn **primary cho ghi / replica cho đọc**, nhận diện các trường hợp không được đưa sang replica.
- Mô tả **replication lag**, GTID, LSN, snapshot/transaction isolation và giới hạn của việc đo trễ bằng giây.
- Phân biệt **eventual consistency**, **read-your-writes/session consistency**, **global consistency**, **monotonic reads** và tính nhất quán trong transaction.
- Chọn chiến lược **proxy consistency level**, `/*FORCE_MASTER*/`, sticky-primary sau ghi hoặc tách datasource theo use case.
- Xử lý connection pool, transaction splitting, read weights, load balancing, replica failover và timeout.
- Đo stale reads bằng thử nghiệm trên môi trường test, quan sát proxy/replica lag, p99 latency và áp dụng runbook giảm sự cố.

> **Giới hạn phiên bản:** Các tính năng theo RDS edition, MySQL minor version, database proxy engine version, region và billing method. Ví dụ dùng tên endpoint/table giả định; trước production cần xác minh đúng product edition và các setting trong console. Không áp tài liệu MySQL cho PostgreSQL/SQL Server/PolarDB mà chưa đối chiếu cơ chế riêng.

## 2. Primary, standby và read replica khác nhau

```mermaid
flowchart TB
    APP["Spring Boot API / worker / reporting"]
    PROXY["RDS Database Proxy<br/>Read/Write endpoint"]
    PRIMARY["Primary RDS MySQL<br/>writes + critical reads"]
    STANDBY["HA standby<br/>failover, không phải read replica<br/>(HA Edition)"]
    RO1["Read-only instance #1"]
    RO2["Read-only instance #2"]
    SNAP["Backup / snapshot / PITR"]
    APP --> PROXY
    PROXY -->|"INSERT/UPDATE/DDL, critical SELECT"| PRIMARY
    PROXY -->|"SELECT phù hợp"| RO1
    PROXY -->|"SELECT phù hợp"| RO2
    PRIMARY -. "HA replication" .-> STANDBY
    PRIMARY -. "Binlog replication" .-> RO1
    PRIMARY -. "Binlog replication" .-> RO2
    PRIMARY -. "Backup policy" .-> SNAP
```

Sơ đồ đại diện **RDS MySQL High-availability Edition**. Trong **RDS Cluster Edition**, secondary nodes có thể được dùng cho read requests qua proxy theo tính năng của edition; không suy ra mọi standby ở mọi edition đều đọc được. Với **PolarDB**, RW node và RO nodes cùng sử dụng kiến trúc shared storage và cơ chế physical replication; không mô tả chúng như bản sao RDS MySQL binlog truyền thống.

| Thành phần | Vai trò | Có nhận ghi? | Có nhận đọc ứng dụng? | Dùng khi |
|---|---|---|---|---|
Primary / RW | Nơi commit thay đổi chính | **Có** | Có | Transaction, đọc cần mới nhất, DDL |
Standby trong RDS HA Edition | Dự phòng tự chuyển đổi khi primary lỗi | Không nhận ghi nghiệp vụ bình thường | **Không** theo kiến trúc HA Edition | High availability |
Read-only instance (RO) | Bản sao dữ liệu nhận updates từ primary | **Không** với giao dịch ứng dụng | Có | Scale workload đọc |
Cluster Edition readable secondary | Node phụ có thể phục vụ read theo edition/proxy | Ghi vẫn ở primary | Có khi chế độ hỗ trợ | Scale đọc trong cluster edition |
Database proxy | Endpoint trung gian phân loại/định tuyến request | Không tự lưu dữ liệu | Điều phối tới backend | Read/write split, pooling, consistency policies |
Backup / PITR | Điểm khôi phục dữ liệu theo lịch/binlogs | Không nhận traffic SQL trực tiếp | Sau restore | Phục hồi xóa nhầm, corruption, disaster recovery |

**Read replica không đồng nghĩa HA standby và không phải backup.** Replica thường sao chép cả lệnh xóa nhầm hoặc cập nhật sai. Nếu malware chạy `DELETE FROM orders` trên primary, replica cuối cùng cũng phản ánh thay đổi đó; cần backup, PITR, retention, binlog và kiểm thử restore riêng.

## 3. Cơ chế đồng bộ dữ liệu: commit không đồng nghĩa apply trên mọi replica

Với RDS for MySQL, read-only instances nhận thay đổi từ primary qua luồng replication dựa trên **binary log (binlog)**. Trình tự logic:

```mermaid
sequenceDiagram
    autonumber
    participant U as API / JDBC
    participant P as Primary MySQL
    participant LOG as Binlog / replication
    participant R as Read-only instance
    U->>P: UPDATE order_status = 'PAID'
    P->>P: Commit transaction
    P-->>U: COMMIT OK
    P->>LOG: Gửi transaction log
    LOG-->>R: Replica nhận log
    R->>R: Apply transaction
    U->>R: SELECT order_status
    Note over U,R: Nếu SELECT trước khi apply xong -> có thể thấy PENDING
```

Việc primary đã trả `COMMIT OK` chỉ khẳng định transaction đã commit theo semantics của primary và chính sách durability; **không mặc định** bảo đảm mọi read-only instance đã apply transaction. Replication lag có thể xuất hiện do:

- Transaction quá lớn, nhiều row updates, bulk delete/import.
- DDL tạo index, sửa schema hoặc lock ảnh hưởng apply.
- Primary tạo binlog nhanh hơn replica nhận/apply.
- Replica vCPU, memory, IOPS, throughput yếu hơn primary.
- Replica đang chạy truy vấn báo cáo quá nặng, disk/cache pressure hoặc lock.
- Network, replication worker, maintenance hoặc node availability.

Alibaba Cloud hướng dẫn theo dõi replica lag và lưu ý thông thường có thể nhỏ, nhưng **không được diễn giải bất kỳ giá trị “bình thường dưới 1 giây” như SLA đúng cho từng lần đọc**. Một stale read trong cửa sổ vài mili-giây đã đủ gây lỗi logic thanh toán.

### 3.1. Replication lag có hai khía cạnh

1. **Transport lag:** log chưa tới replica hoặc chưa được ghi/nhận đầy đủ.
2. **Apply lag:** log đã đến, nhưng SQL applier/replication worker chưa commit thay đổi vào bản sao.

Replica có thể nhận log nhanh mà vẫn áp dụng chậm. Vì vậy chỉ nhìn băng thông mạng không đủ kết luận dữ liệu đã mới.

### 3.2. GTID và thứ tự transaction

**Global Transaction Identifier (GTID)** gắn định danh cho transaction đã commit trong MySQL. Proxy RDS MySQL có hỗ trợ consistency levels từ những phiên bản xác định, có thể so sánh **GTID cần nhìn thấy** với `Executed_Gtid_Set` của read-only instance để chỉ chọn replica đã apply đủ transaction, hoặc chuyển đọc về primary khi chờ quá ngưỡng.

```text
Primary vừa commit transaction T=GTID-42.

Replica A:
  Executed_Gtid_Set có T     -> đủ điều kiện đọc T.

Replica B:
  Executed_Gtid_Set thiếu T  -> SELECT có thể trả dữ liệu cũ.

Database proxy theo session/global consistency:
  kiểm tra GTID tối thiểu -> đợi một khoảng -> hoặc dùng primary.
```

GTID là **vị trí áp dụng transaction**, không phải một đồng hồ “mọi thứ mới hơn X mili-giây”. Độ trễ đo bằng giây có thể bằng 0 theo độ phân giải metric trong khi một transaction rất mới chưa được apply. Với hệ thống quan trọng, đo **khả năng nhìn thấy bản ghi cụ thể** bên cạnh metric lag tổng.

### 3.3. PolarDB sử dụng LSN, không nên nhầm với RDS binlog

PolarDB for MySQL theo tài liệu năm 2026 dùng asynchronous physical replication giữa RW/RO nodes; database proxy có thể theo dõi **Log Sequence Number (LSN)** được RO node đã apply, so sánh với **Session LSN** hoặc latest primary LSN theo consistency level. Cơ chế implementation khác RDS MySQL GTID/binlog, dù hậu quả nghiệp vụ "commit rồi đọc từ RO quá sớm" tương tự.

## 4. Khi nào cần read replica, khi nào cần sửa bài toán khác?

| Tình huống | Read replica có phù hợp? | Lý do và thay thế cần xem |
|---|---|---|
Catalog sản phẩm 95% SELECT | **Có thể** | Đưa read-heavy queries sang RO để giải phóng primary |
Dashboard báo cáo chạy truy vấn lớn | **Có thể** | Tách query/reporting, giới hạn độ trễ và tải trên RO |
Primary quá tải vì INSERT/UPDATE | **Không trực tiếp** | Tối ưu write, batch, index, schema, sharding/scale-up |
Checkout yêu cầu trạng thái tức thời sau thanh toán | **Không để đọc tùy ý** | Route primary hoặc dùng consistency level đủ mạnh |
Một query SELECT chậm do thiếu index | **Không phải sửa gốc** | Index, query plan, pagination, cache, SQL profiling |
Hàng triệu kết nối DB ngắn | **Chưa chắc** | Database proxy connection pooling, app pool/capacity |
Lỗi AZ hoặc primary chết | Read replica **không thay** HA architecture | Standby/failover, endpoint, RTO/RPO và DR |
Xóa nhầm dữ liệu trên primary | **Không** | Backup, PITR, restore |
Search full-text/analytics nặng kéo dài | Có thể không tối ưu | OSS/analytic DB/search index/ETL tùy use case |
RDS PostgreSQL hoặc SQL Server | Có tính năng theo engine/edition | Phải đọc hướng dẫn riêng, không copy hints của MySQL |

**Thêm replica chỉ làm tăng read capacity khi các SELECT phù hợp thật sự được route tới đó.** Nếu client vẫn kết nối trực tiếp primary endpoint, thêm 3 replicas không làm primary nhận ít truy vấn hơn.

## 5. Hai cách triển khai read/write splitting

### 5.1. Dùng RDS database proxy — ít thay đổi application code

App chỉ cần **một proxy endpoint** được cấu hình `Read/Write`; proxy nhận truy vấn và route tới primary hoặc RO theo câu lệnh, transaction state, read weights, consistency mode và rules của sản phẩm.

```mermaid
flowchart LR
    API["Spring Boot HikariCP"]
    END["RDS Proxy Read/Write Endpoint"]
    M["Primary RDS MySQL"]
    R1["RO #1"]
    R2["RO #2"]
    API --> END
    END -->|"Writes / transaction/forced reads"| M
    END -->|"Eligible SELECT"| R1
    END -->|"Eligible SELECT"| R2
```

Ưu điểm: cấu hình routing tập trung, dễ thêm replica, cơ chế tự điều chỉnh khi replica unhealthy, consistency controls và features như connection pooling theo edition/version. Hạn chế: hành vi proxy với transactions, prepared statements, stored procedures, session variables hoặc temporary tables **không luôn giống “mọi SELECT sang replica”**; cần kiểm tra phiên bản proxy và tính năng. Proxy còn có chi phí riêng theo loại và capacity.

### 5.2. Ứng dụng tự tách writer/reader DataSource

App dùng **writer datasource** trỏ tới primary endpoint và **reader datasource** trỏ tới RO endpoint/readonly proxy endpoint. Service code quyết định đọc nào được stale và đọc nào phải vào primary.

```text
Write path:
  Controller -> OrderCommandService -> Writer DataSource -> Primary

Read path (có thể stale):
  Controller -> CatalogQueryService -> Reader DataSource -> RO/Read-only proxy

Read path (bắt buộc mới nhất):
  Controller -> OrderQueryService -> Writer DataSource -> Primary
```

Ưu điểm: kiểm soát rõ nghiệp vụ, tách pool/timeout, đặt policy read-after-write theo use case. Hạn chế: thêm code/connection pools, failover/replica selection, consistency tracking và testing. Nếu mọi nghiệp vụ cần read-after-write mạnh, app-level splitting vô ý có thể tạo nhiều lỗi hơn lợi ích.

### 5.3. Không cùng lúc routing hai lớp mà chưa kiểm soát

Nếu app vừa có `AbstractRoutingDataSource` (chọn reader khi `@Transactional(readOnly=true)`) **vừa** kết nối tới một **RDS Read/Write proxy**, có thể tạo routing khó hiểu: app nghĩ reader nhưng proxy lại gửi SELECT về primary vì global consistency hoặc transaction pinning. Quyết định một tầng routing chính, thêm exception rõ và đo thực tế backend requests.

## 6. Đọc gì được đi replica, đọc gì phải bám primary?

| SQL/tác vụ | Route ưu tiên | Vì sao |
|---|---|---|
`INSERT`, `UPDATE`, `DELETE`, DDL | Primary | Transaction ghi |
`SELECT` catalog không cần mới tới từng mili-giây | Replica | Read-heavy, chấp nhận eventual |
`SELECT` sau `UPDATE` trạng thái đặt hàng cần đúng tức thời | Primary hoặc proxy session/global đúng scope | Read-your-writes |
`SELECT ... FOR UPDATE` | Primary | Lock hàng phục vụ thao tác ghi/đảm bảo exclusivity |
`SELECT` trong một transaction có ghi | Primary theo rules hoặc consistency được test | Tránh đọc trạng thái cũ/sai transaction |
Read trên bảng dùng temporary/session state | Primary/connection pinned | Session objects không giống giữa backends |
Stored procedure, multi-statements, prepared statement phức tạp | Xem rules proxy | Có thể bị pin hoặc không route như SELECT bình thường |
DB migration/DDL | Primary, có change window | Tránh schema khác nhau trong lúc replica catch-up |
Audit xác nhận thanh toán, cấp quyền hoặc trừ tồn kho | Primary/strong path | Có thể làm sai quyết định nếu stale |
Reports thống kê lịch sử, pagination catalog | Replica với lag guardrail | Có thể chấp nhận dữ liệu trễ có giới hạn |

Tại primary, `SELECT` sau khi commit có thể đọc dữ liệu mới **theo transaction isolation và snapshot semantics đang áp dụng**. Nếu cùng một transaction `REPEATABLE READ` đã tạo snapshot trước đó, câu lệnh tiếp theo trong transaction có thể không thấy commit từ transaction khác; **route primary không tự vượt qua MVCC isolation**. Phải phân biệt “đọc primary” với “bỏ qua mọi quy tắc transaction”.

## 7. Các loại tính nhất quán mà ứng dụng cần hiểu

| Khái niệm | Bảo đảm mong muốn | Ví dụ |
|---|---|---|
**Eventual consistency** | Khi không có ghi mới và replication khỏe, replica cuối cùng sẽ bắt kịp primary | Catalog thay đổi có thể hiển thị chậm ít giây |
**Read-your-writes** | Sau khi user vừa ghi thành công, các lần đọc thuộc scope của user phải nhìn thấy ghi đó | Sau thanh toán, xem order mới ở trạng thái PAID |
**Session consistency** | Proxy bảo đảm trong **một DB session** nhìn được các writes thuộc session theo implementation | `UPDATE` + `SELECT` trên cùng session/proxy |
**Monotonic reads** | Một client không nên thấy dữ liệu quay ngược về version cũ sau khi đã đọc version mới | Refresh trang không từ PAID trở lại PENDING |
**Global consistency** | Truy vấn ở nhiều DB sessions nhìn các commits đạt điều kiện global của proxy | Request B đọc sau request A đã ghi |
**Strong / linearizable-style read** | Đọc phản ánh đúng các writes đã hoàn tất trước read trong phạm vi hệ thống được cam kết | Ledger balance, inventory allocation |
**Transaction isolation** | Cách các reads/writes bên trong transaction tương tác với transaction khác | REPEATABLE READ, READ COMMITTED |

**Không đồng nhất “session consistency” với “user session” trên web.** Một user có thể gọi API A và API B, hai HTTP request được HikariCP cấp **hai JDBC connections khác nhau**. Proxy chỉ theo dõi GTID trong từng **DB session**, không mặc định nối kết hai kết nối đó thành một session logic. Nếu yêu cầu read-after-write qua nhiều requests, phải dùng **global consistency**, route critical read sang primary hoặc truyền một consistency token/watermark theo cơ chế được thiết kế và hỗ trợ.

## 8. Consistency levels của RDS MySQL database proxy

Tài liệu Alibaba Cloud **27/10/2026** mô tả **ba mức** với database proxy RDS for MySQL: `Eventual`, `Session`, `Global`. Tính năng không áp dụng cho mọi đời engine: tài liệu yêu cầu **database proxy engine 2.25.1+**, RDS MySQL 5.7 minor version **20210630+** hoặc MySQL 8.0 minor version **20210930+**, endpoint ở chế độ **Read/Write (Read/Write Splitting)**.

| Mode | Proxy yêu cầu replica đã theo kịp gì? | Khi replica chưa theo kịp | Phù hợp |
|---|---|---|---|
**Eventual** (default theo tài liệu 2026) | Không yêu cầu GTID mới nhất trước mỗi read | Có thể trả giá trị cũ nếu lag | Catalog, báo cáo, analytics chấp nhận trễ |
**Session** | GTID commit mới nhất **của cùng DB session** | Đợi theo timeout; có thể fallback primary | Chuỗi ghi/đọc đi cùng connection/session |
**Global** | GTID commit mới nhất toàn cluster tại thời điểm kiểm tra | Đợi; có thể fallback primary, tăng tải primary | Đọc cần nhất quán **giữa nhiều DB sessions** |

### 8.1. Eventual: nhanh nhưng có cửa sổ dữ liệu cũ

```sql
-- Giả sử primary đã commit:
UPDATE orders SET status = 'PAID' WHERE id = 1001;

-- SELECT đi replica ngay sau commit có thể còn trạng thái PENDING.
SELECT status FROM orders WHERE id = 1001;
```

Không có nghĩa mọi SELECT đều chậm; nhiều lần replica đã theo kịp ngay trong vài mili-giây. Nhưng **độ hiếm của lỗi không thay thế consistency guarantee**, nhất là nghiệp vụ nhạy cảm với một lần đọc sai.

### 8.2. Session: bảo đảm read-your-writes trong cùng DB session

Proxy giữ GTID của transaction cuối cùng đã commit trong **DB connection/session** hiện tại, rồi tìm replica đã apply GTID đó. Nếu chưa có replica đủ điều kiện trong **read consistency timeout** (mặc định **10 ms** theo tài liệu), proxy có thể đưa SELECT sang primary.

```mermaid
flowchart TD
    W["Session S ghi, commit GTID T"]
    R["Session S gửi SELECT"]
    CHECK{"Có RO đã apply T?"}
    RO["Chọn RO phù hợp"]
    WAIT["Đợi theo consistency timeout"]
    P["Fallback đọc primary"]
    W --> R --> CHECK
    CHECK -- "Có" --> RO
    CHECK -- "Không" --> WAIT
    WAIT -->|"RO bắt kịp"| RO
    WAIT -->|"Hết thời gian"| P
```

**Bẫy connection pool:** write chạy trên JDBC connection X, một HTTP GET khác nhận connection Y. Proxy nhìn hai DB sessions khác nhau; **session consistency không bắt buộc Y nhìn thấy write của X**. Điều này khác với cảm nhận của người dùng rằng họ đang ở "cùng một phiên đăng nhập".

### 8.3. Global: bảo đảm cross-session có chi phí

Proxy kiểm tra GTID commit mới nhất toàn cluster trước read, rồi chỉ chọn replica đã áp dụng đủ vị trí đó; nếu chờ quá ngưỡng, đưa read về primary. Đây là lựa chọn cho luồng nghiệp vụ **request A ghi, request B đọc** qua nhiều kết nối.

Đánh đổi:

- Có thể tăng thời gian chờ đọc và latency p95/p99.
- Khi RO lag, **nhiều SELECT bị fallback sang primary**, làm CPU/IO primary tăng.
- Dù read/write split đã bật, tỷ lệ primary reads có thể cao hơn dự kiến.
- Không thay thế việc thiết kế transaction isolation, cache invalidation, ordering ở queue hoặc idempotency.

Nếu primary đã bận, bật Global cho toàn bộ SELECT có thể khiến nó quá tải, trong khi chỉ 5% queries cần mới nhất. Khi đó **hints/primary path cho truy vấn quan trọng** có thể tối ưu hơn.

### 8.4. Hai ngưỡng không được nhầm

Theo tài liệu RDS MySQL:

- **Latency threshold**: ngưỡng lag của RO để proxy loại nó khỏi phân phối thông thường; mặc định **30 giây** ở trường hợp tài liệu mô tả, có thể cấu hình cho Eventual/Session.
- **Read consistency timeout**: thời gian proxy đợi RO đạt GTID yêu cầu của Session/Global, mặc định **10 ms**.

Một RO có lag 100 ms **chưa vượt latency threshold 30 giây**, nhưng một read cần GTID mới có thể **vượt timeout 10 ms** và fallback về primary. Hai ngưỡng kiểm soát **hai bài toán khác nhau** và giá trị ví dụ không nên dùng như SLA.

## 9. PolarDB for MySQL: bốn consistency levels và LSN

PolarDB cung cấp **eventual**, **session**, **global** và **global consistency (high-performance mode)** trên cluster/endpoint phù hợp. Đây **không phải** chính sách RDS MySQL có thể copy nguyên xi.

| PolarDB level | Bảo đảm / cơ chế | Trade-off |
|---|---|---|
Eventual | Đọc RO ngay, không đợi LSN mới nhất | Stale reads có thể xảy ra |
Session | So **Session LSN** với LSN RO đã apply | Đọc sau ghi trong cùng DB session |
Global | So latest primary LSN trước read, chờ RO; timeout xử lý theo policy | Cross-session, có thể tăng primary load/latency |
Global high-performance | Tính năng riêng dùng cơ chế PolarTrans/CTS/RDMA theo điều kiện engine | Strong consistency ở RO khi hỗ trợ, cần xác minh version và cấu hình |

Theo tài liệu tháng 10/2026:

- Phải có ít nhất **một RO node** để giao diện cấu hình mức consistency xuất hiện.
- **Session consistency** thường được khuyến nghị cho nhiều workload vì cân bằng độ mới và hiệu năng.
- Với **Global consistency**, `ConsistTimeout` có đơn vị mili-giây (mặc định **20 ms**) và `ConsistTimeoutAction` có thể fallback primary hoặc trả lỗi timeout tùy policy.
- High-performance global mode có điều kiện theo **engine version/architecture**; ví dụ tài liệu nêu PolarDB for MySQL 5.7, 8.0.1, 8.0.2 khi cần strict strong consistency. Không khẳng định một cluster PolarDB bất kỳ sẽ có mode này.

```mermaid
flowchart LR
    APP["Client + connection pool"]
    END["PolarDB cluster endpoint<br/>Read/Write"]
    RW["RW primary node"]
    ROA["RO node A: applied LSN"]
    ROB["RO node B: applied LSN"]
    APP --> END
    END -->|"Writes / primary reads"| RW
    END -->|"Consistency-qualified reads"| ROA
    END -->|"Consistency-qualified reads"| ROB
    RW -. "Physical replication" .-> ROA
    RW -. "Physical replication" .-> ROB
```

Đối với yêu cầu **zero-lag ở thời điểm đọc** hoặc tính nhất quán có ràng buộc cao, tài liệu PolarDB nhắc dùng **primary endpoint** cho cả read/write nếu cluster mode đang dùng không bảo đảm yêu cầu đó. Đừng đồng nhất "replication thường mất vài mili-giây" với "sẽ không bao giờ đọc cũ".

## 10. Read weights, điều phối truy vấn và replica isolation

RDS MySQL proxy có **Read/Write** mode (write primary, eligible reads theo weights) và **Read-only** mode (chỉ phục vụ đọc, không nhận write). Khi dùng các RO để chạy báo cáo, Read-only proxy endpoint giúp tách đường traffic của reporting khỏi đường write của ứng dụng.

### 10.1. Weight không phải phần trăm cố định của mọi request

Giả sử primary có read weight `0`, hai read-only instances có weights `100` và `200`:

```text
Tổng RO weight: 100 + 200 = 300.
Nếu load balancer theo tỷ trọng thuần:
  RO-A: 100/300 ≈ 33,3% eligible reads
  RO-B: 200/300 ≈ 66,7% eligible reads

Tỷ lệ thực tế có thể khác do:
  - Transactions / forced primary reads
  - Replica health, replication lag, temporary removal
  - Active-request-aware routing và proxy engine version
  - SQL/connection state, session pinning, request duration
```

Alibaba Cloud tài liệu **16/09/2026** nêu custom read weight trong khoảng **0–10.000** và có **Automatic Distribution** hoặc **Custom**. Trong Custom, **RO mới có thể bắt đầu với weight 0**, cần thiết lập rõ trước khi mong đợi nó nhận read traffic.

### 10.2. Active-request-aware routing

Ở một số proxy versions mới (RDS MySQL 2.25.4+ theo tài liệu), có chế độ phân phối dựa trên tỷ lệ **active requests / node weight**, nhằm tránh dồn query vào node đang bận. Đây không phải round-robin số connections tuyệt đối. Do đó không nên khẳng định cứ 100 query thì chắc chắn RO-A nhận 33 và RO-B nhận 67.

### 10.3. Đặt weight 0 khi bảo trì

Với read-only instance cần nâng cấp:

1. Đánh giá còn đủ RO khác và primary capacity dự phòng.
2. Đặt weight của RO cần rút thành **0** theo console/API.
3. Theo dõi active sessions/requests, đồng bộ cấu hình và đợi drain phù hợp.
4. Rút instance theo quy trình chính thức; tránh xóa khi đang có truy vấn dài.
5. Sau sửa, thêm lại với weight nhỏ, theo dõi query errors/lag, rồi tăng từng bước.

**Tác động tới connections đang tồn tại phụ thuộc proxy minor version và protocol**, không được coi weight 0 là cưỡng bức ngắt mọi session cũ ngay lập tức. RDS documentation phiên bản 2.8.41+ có các quy tắc riêng khi rút RO; kiểm tra phiên bản và hướng dẫn khi làm production.

### 10.4. Điều gì xảy ra nếu RO chết?

| Proxy endpoint | RO gặp sự cố | Hành vi cần đánh giá |
|---|---|---|
Read/Write | Một RO lỗi | Proxy có thể route eligible reads sang RO khác hoặc primary |
Read/Write | Tất cả RO lỗi/vượt lag threshold | RDS MySQL có thể **fallback primary** để tiếp tục đọc |
Read-only | Không còn RO khỏe | Thường trả connection/query error thay vì chuyển sang primary |
Ứng dụng kết nối trực tiếp một RO | RO đó lỗi | App cần retry/alternate endpoint theo thiết kế |

Fallback primary giúp availability nhưng **tạo rủi ro thundering herd**: hàng nghìn report SELECT đổ về primary đúng lúc DB đang xử lý ghi. Dùng connection limits, read timeout, rate limiting, reporting quota và circuit breaker thích hợp, không chỉ bật read weights rồi bỏ qua failure test.

## 11. Hints để route một câu SQL cần dữ liệu mới

Với RDS MySQL database proxy và PolarDB endpoints có hỗ trợ SQL HINT, câu SQL:

```sql
/*FORCE_MASTER*/ SELECT id, status, updated_at
FROM orders
WHERE id = 1001;
```

buộc query chạy trên **primary/RW node**, hữu ích cho truy vấn quan trọng sau thao tác ghi. **Hint không phải cú pháp MySQL chuẩn chung** và chỉ có tác dụng khi đi qua đúng proxy/endpoint hỗ trợ. Nếu kết nối trực tiếp MySQL không có proxy hỗ trợ, comment có thể chỉ bị bỏ qua.

### 11.1. Các hint khác có rủi ro

| Hint | Tác dụng theo sản phẩm hỗ trợ | Cảnh báo |
|---|---|---|
`/*FORCE_MASTER*/` | Force một statement về primary | Primary load tăng; chỉ dùng query cần mạnh |
`/*FORCE_SLAVE*/` | Force read về replica | Có thể **bỏ qua consistency safeguards**, gây stale read |
`/*force_node='...'*/` | Route tới node ID xác định | Node lỗi/đổi có thể làm query fail |
`/*force_proxy_internal*/` | Ảnh hưởng nhiều statement trong session | Nguy cơ connection pinning và mất splitting |

**Không dùng FORCE_SLAVE cho quyết định thanh toán, inventory hoặc permission** chỉ để giảm CPU primary. Hints có ưu tiên routing cao và có thể vượt consistency/transaction rules như tài liệu PolarDB/RDS mô tả.

### 11.2. MySQL CLI cần giữ comments

Khi thử hint qua `mysql` CLI, tài liệu RDS MySQL lưu ý thêm option `-c` để giữ comment:

```bash
# Minh họa endpoint TEST và câu SQL chỉ đọc.
# -c giữ comments/hints trên CLI MySQL tương thích.
mysql -c \
  -h <RDS_PROXY_ENDPOINT> \
  -P 3306 \
  -u <READ_ONLY_TEST_USER> -p \
  -D app_test \
  -e "/*FORCE_MASTER*/ SELECT id, status FROM orders WHERE id=1001;"
```

Không đặt password trực tiếp trong command line hoặc lịch sử shell. **Không copy placeholder endpoint/user vào production**; dùng private VPC endpoint, TLS, credential qua secret manager/rotation phù hợp.

### 11.3. Hints có thể bị ORM/SQL parser xử lý

Hibernate/JPA, MyBatis, SQL builder hoặc proxy trung gian có thể rewrite/remove comments. Kiểm tra **câu SQL cuối cùng thật sự đến database** qua log an toàn và query behavior; không nghĩ việc viết comment trong repository là bảo đảm server đã nhận. Nếu cần độ tin cậy cao và khó xác minh hint, đường kết nối **writer datasource / primary endpoint** cho câu critical read có thể đơn giản hơn.

## 12. Transactions, locking và transaction splitting

Không phải mọi `SELECT` đều nằm ngoài transaction. Khi transaction có ghi, xử lý read qua một RO khác có thể vi phạm tính toàn vẹn: nó không thấy rows vừa cập nhật chưa commit, lock/temporary state khác, và snapshot isolation lệch.

### 12.1. Quy tắc an toàn cơ bản

- Một transaction cập nhật order/inventory nên dùng **primary connection** xuyên suốt.
- `SELECT ... FOR UPDATE` là locking read, phải chạy trên node có quyền và semantics lock phù hợp; không đưa vào RO.
- Một transaction đã ghi thì các reads tiếp theo **cần cùng transactional context**.
- Không tự mở writer transaction trên connection X rồi SELECT bằng reader connection Y và gọi đó là "cùng transaction".
- Một outer `@Transactional` trong Spring không bao trùm hai DataSources khác nhau theo nghĩa atomic commit, trừ khi có distributed transaction thực sự được thiết kế; tránh nhầm propagation với XA.

### 12.2. Transaction splitting của RDS MySQL proxy

RDS MySQL hỗ trợ **transaction splitting** để chuyển reads trước lần ghi đầu trong một transaction tới RO khi có điều kiện. Ví dụ theo tài liệu 2026:

```text
Trong một transaction với autocommit disabled:

SELECT product ...     -> Có thể route RO (trước ghi)
SELECT category ...    -> Có thể route RO
UPDATE order ...       -> Primary, transaction ghi bắt đầu
SELECT order ...       -> Primary
COMMIT                 -> Primary
```

**Tính năng này không bảo đảm global consistency.** Nếu giao dịch yêu cầu nhiều câu SELECT có dữ liệu mới nhất *trước* lần ghi, transaction splitting có thể làm sai kỳ vọng. Tài liệu RDS MySQL nêu khác biệt hỗ trợ transaction explicit/implicit tùy instance được tạo **trước hay sau 31/07/2024** và isolation/setting; phải xác minh trong môi trường thật, không suy ra "mọi BEGIN đều luôn primary" hay "mọi SELECT đầu đều RO".

### 12.3. PostgreSQL proxy không giống MySQL proxy

Theo tài liệu RDS for PostgreSQL 2026, transaction splitting khi bật proxy có quy tắc đặc thù: **explicit `BEGIN/START TRANSACTION` không được split**, và feature có thể được bật tự động, không có lựa chọn disable độc lập. Vì vậy một runbook giả định bật/tắt transaction splitting của MySQL **không được dùng** cho PostgreSQL. PostgreSQL còn có MVCC snapshots, replication status/functions và SQL features riêng.

### 12.4. `@Transactional(readOnly=true)` không tự tạo RDS read routing

Trong Spring:

```java
@Transactional(readOnly = true)
public Product getProduct(long id) {
    return productRepository.findById(id).orElseThrow();
}
```

Annotation cung cấp **transaction metadata/hint cho framework/driver**, nhưng **không tự tạo replica, không tự bật RDS proxy, không tự chọn reader endpoint**. Nếu chỉ có một `DataSource` trỏ primary, câu SELECT vẫn ở primary; nếu trỏ proxy endpoint, routing do proxy quyết định theo SQL/transaction state. Nếu dùng dynamic `AbstractRoutingDataSource`, cần cẩn thận thời điểm Spring transaction manager lấy connection so với thời điểm chọn route.

## 13. Tích hợp Spring Boot/JDBC: một proxy datasource hay hai datasources?

### 13.1. Cách A — một datasource trỏ RDS Read/Write proxy

Với database proxy của RDS for MySQL đã được cấu hình routing và consistency, Spring Boot có thể dùng một JDBC URL:

```yaml
# application.yml — placeholder, KHÔNG sử dụng trực tiếp.
spring:
  datasource:
    url: jdbc:mysql://<RDS_PROXY_ENDPOINT>:3306/app_db?sslMode=VERIFY_IDENTITY
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 3000
      max-lifetime: 1800000
```

**Đây là mẫu cấu hình minh họa**, cần xác minh TLS CA/truststore, hostname/driver version và `sslMode` mà JDBC driver hỗ trợ. Không đặt plaintext password trong repository; `DB_PASSWORD` nên được injection từ KMS Secrets Manager hoặc cơ chế secret management được phê duyệt, có rotation/refresh kết nối. Kết nối phải dùng **DNS của proxy endpoint**, không pin IP hiện tại.

Ưu điểm: app không phải tự cân bằng replicas; nhất quán quyết định bằng **consistency level của RDS proxy** và các critical reads có thể dùng writer path/hints. Nhược điểm: một nguồn config sai (eventual thay vì session/global) tác động tới nhiều endpoints; phải test consistency ở cả MyBatis/JPA và JDBC drivers.

### 13.2. Cách B — writer và reader DataSource rõ ràng

Nếu cần phân loại nghiệp vụ chặt và muốn có đường đọc primary không phụ thuộc hint SQL, cấu hình **hai pools riêng**:

```yaml
# application.yml — config tham khảo cho bean tùy biến.
app:
  database:
    writer:
      jdbc-url: jdbc:mysql://<PRIMARY_ENDPOINT>:3306/app_db
      username: ${WRITER_DB_USER}
      password: ${WRITER_DB_PASSWORD}
      maximum-pool-size: 12
    reader:
      jdbc-url: jdbc:mysql://<READ_ONLY_PROXY_ENDPOINT>:3306/app_db
      username: ${READER_DB_USER}
      password: ${READER_DB_PASSWORD}
      maximum-pool-size: 16
```

Spring Boot **không tự tạo hai DataSources** từ các key `app.database.*` ở trên. Muốn dùng cần cấu hình bean `@ConfigurationProperties`/HikariDataSource và hai `JdbcTemplate` hoặc framework repository được cấu hình tách biệt. Bảo mật TLS/truststore vẫn cần cấu hình. Đừng quên app pool size trên nhiều replica:

```text
12 writer connections/pod × 10 API pods = 120 writer connections
16 reader connections/pod × 10 API pods = 160 reader connections

Tổng không bao gồm worker/job hoặc các kết nối backend proxy khác.
```

Connection pools là giới hạn **mỗi process**, không phải toàn cluster. Nếu HPA tăng từ 3 lên 30 Pods, số connections lý thuyết cũng tăng gấp 10. RDS proxy connection pooling có thể giảm một phần áp lực nhưng không thay thế budget kết nối và giới hạn transaction concurrency.

### 13.3. Java minh họa chọn đường đọc theo nghiệp vụ

```java
// PSEUDOCODE về kiến trúc — minh họa wiring JDBC khi đã có hai JdbcTemplate.
// Không phải nguyên một file Spring Boot build được ngay.
@Service
public class OrderQueryService {
    private final JdbcTemplate writerJdbc;
    private final JdbcTemplate readerJdbc;

    public OrderQueryService(
            @Qualifier("writerJdbcTemplate") JdbcTemplate writerJdbc,
            @Qualifier("readerJdbcTemplate") JdbcTemplate readerJdbc) {
        this.writerJdbc = writerJdbc;
        this.readerJdbc = readerJdbc;
    }

    // Client cần thấy giao dịch vừa commit: đọc từ primary.
    public OrderSummary findForCheckoutConfirmation(long orderId) {
        return queryOrder(writerJdbc, orderId);
    }

    // Danh sách báo cáo chấp nhận stale data: offload sang replica.
    public OrderSummary findForHistoricalReport(long orderId) {
        return queryOrder(readerJdbc, orderId);
    }

    private OrderSummary queryOrder(JdbcTemplate jdbc, long orderId) {
        return jdbc.queryForObject(
            "SELECT id, status, updated_at FROM orders WHERE id = ?",
            (rs, rowNum) -> new OrderSummary(
                rs.getLong("id"),
                rs.getString("status"),
                rs.getTimestamp("updated_at").toInstant()),
            orderId);
    }
}
```

Trong code production phải định nghĩa `OrderSummary`, xử lý zero/multiple rows, các bean datasource/transaction managers, pool lifecycle và retry policy. Pseudocode cố tình **không** đặt annotation `@Transactional(readOnly=true)` rồi giả định nó tự chọn đúng reader; lựa chọn `JdbcTemplate` là **rõ ràng ngay ở method**.

### 13.4. Transaction writer phải thống nhất một datasource

Ví dụ nghiệp vụ tạo đơn trừ tồn kho:

```java
// PSEUDOCODE; transactionManager phải được cấu hình gắn writer DataSource.
@Transactional(transactionManager = "writerTxManager")
public long placeOrder(Checkout checkout) {
    inventoryWriter.reserve(checkout.productId(), checkout.quantity());
    return orderWriter.insertOrder(checkout);
}
```

**Không gọi reader JDBC** trong transaction này để xác nhận tồn kho sau khi giảm, vì reader dùng **một connection khác** và không nằm trong transaction writer. Tất cả điều kiện invariants/locking reads phải dùng primary trong transaction đó. `@Transactional(readOnly=true)` cũng không mặc định cưỡng chế DB user chỉ đọc; dùng tài khoản read-only và resource policy phù hợp để phòng vệ lớp thứ hai.

### 13.5. Dynamic routing và transaction interceptors có bẫy thời điểm

Một implementation `AbstractRoutingDataSource.determineCurrentLookupKey()` dựa vào `TransactionSynchronizationManager.isCurrentTransactionReadOnly()` **không phải lúc nào cũng chọn đúng route**, vì transaction manager có thể lấy JDBC connection **trước** khi read-only flag được set theo sequence nội bộ. Self-invocation cũng có thể bỏ qua Spring AOP proxy, khiến annotation không có hiệu lực.

Cách an toàn:

- Tách service/repository theo writer/reader beans.
- Hoặc dùng routing annotation/aspect **chạy trước transaction interceptor** với cấu hình order được kiểm chứng.
- Hoặc dùng middleware DB proxy và tận dụng consistency mode, không tự dynamic route.

Luôn viết **integration test kết nối RDS test thật** xác định backend của một câu `SELECT`, không chỉ unit test rằng annotation tồn tại.

## 14. Read-after-write trong luồng HTTP và chiến lược ứng dụng

### 14.1. Ba tình huống khác nhau

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API Pod A
    participant B as API Pod B
    participant P as Primary
    participant R as Replica
    C->>A: POST /orders/1001/pay
    A->>P: UPDATE status=PAID, COMMIT
    P-->>A: Success
    A-->>C: 200 PAID
    C->>B: GET /orders/1001
    B->>R: SELECT status
    R-->>B: PENDING (nếu lag)
    B-->>C: 200 PENDING
```

Tình huống cần phân biệt:

1. **Cùng JDBC transaction/connection:** có thể dùng session semantics hoặc writer transaction; query sau write trong cùng transaction nên đi primary.
2. **Hai JDBC sessions khác nhau trên cùng Pod:** session consistency của proxy **không** tự giữ read-your-writes qua connection pool.
3. **Hai HTTP requests qua hai Pods:** ngoài DB sessions khác nhau, còn có cache nội bộ hoặc distributed cache cần invalidation; phải thiết kế consistency ở **mức nghiệp vụ**.

### 14.2. Chiến lược A — strong reads trên primary

Với `GET /orders/{id}` ngay sau thanh toán, route primary bằng writer DataSource hoặc `/*FORCE_MASTER*/` qua RDS proxy nếu được hỗ trợ. Khi mọi critical read dùng primary, bạn có thể vẫn đưa catalog/reporting sang RO để hưởng read scaling.

Ưu điểm: dễ hiểu, giảm nguy cơ stale trong phạm vi primary+transaction isolation phù hợp. Nhược: tăng tải primary, phải phân loại endpoints; không bảo đảm cache ngoài DB đã cập nhật.

### 14.3. Chiến lược B — session/global consistency ở proxy

RDS MySQL `Session` giúp trong cùng DB session, `Global` giúp xuyên sessions theo guarantee của proxy. PolarDB cũng có các levels riêng. Cần đo **read latency p99, primary fallback ratio và áp lực write** trước khi bật level mạnh cho toàn bộ queries.

Ưu điểm: ít sửa app. Nhược: consistency mode có chi phí đợi/route primary; một số SQL/transaction states vẫn cần xét riêng.

### 14.4. Chiến lược C — sticky-primary có thời hạn sau ghi

Ứng dụng có thể lưu một **freshness hint** ngắn hạn trong context của user hoặc token/cookie đã ký:

```text
POST /orders
  -> COMMIT trên primary
  -> API trả response kèm dấu hiệu "write vừa hoàn tất"

GET /orders sau đó (trong TTL ngắn)
  -> kiểm tra hint được ký và có scope cho chính user/resource
  -> chọn primary cho read nhạy cảm

Sau TTL / khi replica đã bắt kịp
  -> có thể chọn reader cho non-critical reads
```

**TTL không phải chứng minh replica đã bắt kịp.** Nếu dùng TTL 2 giây mà replication lag 10 giây, GET sau 3 giây vẫn stale. Với nghiệp vụ bắt buộc đúng, không nên dựa duy nhất vào “ngủ 2 giây rồi đọc RO”. Sticky-primary là **tối ưu trải nghiệm** với dữ liệu chấp nhận trễ có giới hạn; strict correctness cần primary/GTID watermark hoặc mechanism tương đương.

### 14.5. Chiến lược D — watermark theo version/GTID có kiểm tra

Ứng dụng có thể lưu `version` tăng đơn điệu trong row/entity hoặc phát consistency token. Khi đọc, yêu cầu result `version >= minimumExpectedVersion`; nếu RO trả thấp hơn, fallback primary hoặc đợi có deadline.

```text
Client giữ minVersion = 42 cho order 1001.
Replica trả order version 41:
  -> Không trả stale như thành công.
  -> Retry bounded/fallback primary, hoặc trả 202 PENDING theo nghiệp vụ.

Replica trả version >= 42:
  -> Đáp ứng read-your-writes cho đúng object/version này.
```

Cần thiết kế version generation và monotonicity chuẩn, tránh dùng `updated_at` có độ phân giải thấp hoặc clock skew như chứng cứ tuyệt đối. Một phiên bản của **một order** không chứng minh mọi bảng liên quan trong transaction đã đồng bộ trừ khi schema/transaction semantics tương thích. Nếu dùng trực tiếp GTID consistency token, cần backend/proxy/driver API hỗ trợ, không giả định mọi SDK của Alibaba tự expose GTID cho mỗi HTTP write.

### 14.6. Monotonic reads và cache

Ngay cả khi proxy Global, một Redis cache TTL 30 giây có thể trả order `PENDING` sau khi DB đã `PAID`. Nếu client từng thấy `PAID` rồi request mới trả `PENDING` từ cache, đó là **monotonic read violation ở tầng ứng dụng** chứ không chỉ replica lag.

Biện pháp:

- Cache invalidate/update sau transaction commit (tránh trước commit rồi rollback).
- Dùng outbox/event-driven invalidation để giảm cửa sổ cache sai khi cần.
- Cache keys/values có entity version và kiểm version tối thiểu.
- Không để read replica cập nhật cache bằng bản cũ đè dữ liệu mới.
- Phân loại dữ liệu: catalog chấp nhận eventual, thanh toán/balance cần strict path.

## 15. Đo replica lag và đọc dữ liệu đã cập nhật

### 15.1. Metric trong Alibaba RDS

Với RDS MySQL, có thể xem tình trạng replication và latency trong **RDS console/read-only instance detail** hoặc CloudMonitor nếu account/edition có metric tương ứng. Các metric hữu ích:

| Metric | Nguồn | Giá trị sử dụng |
|---|---|---|
Replica synchronization latency | RDS/CloudMonitor | Nhận biết RO đang theo sau primary |
Replica CPU, memory, IOPS, disk throughput | RDS/CloudMonitor | Tìm nguyên nhân apply chậm |
Binlog generation/replication status | RDS và MySQL status nếu có quyền | Xem backlog transport/apply |
Primary CPU/QPS/TPS | RDS/CloudMonitor | Phát hiện fallback reads làm primary quá tải |
Proxy read/write QPS, active connections | RDS database proxy metrics | Xác minh read traffic đã offload |
Read weight/RO health | RDS proxy endpoint | Tìm RO bị loại khỏi routing |
Query p95/p99/slow SQL | DAS/ARMS/app metrics | Phân biệt lag với SQL chậm |
Business stale-read mismatch | App-level test/counters | Kiểm chứng read-your-writes theo entity |
DB connection errors/reconnect time | JDBC Hikari/driver metrics | Theo dõi failover/proxy cutover |

Tùy MySQL version và privilege, một số SQL diagnostics như `SHOW REPLICA STATUS` hoặc `SHOW SLAVE STATUS` có thể bị hạn chế trên managed RDS. Không cấp SUPER/DB admin chỉ để lấy metric nếu console có dữ liệu tương đương.

### 15.2. MySQL replication status

```sql
-- Chỉ chạy trên read-only test instance nếu được cấp quyền.
SHOW REPLICA STATUS;

-- Trên các phiên bản/compatibility mode cũ:
SHOW SLAVE STATUS;
```

Các trường như `Seconds_Behind_Source`/`Seconds_Behind_Master`, `Replica_IO_Running`/`Slave_IO_Running`, `Replica_SQL_Running`/`Slave_SQL_Running` và trạng thái apply cho biết replication có hoạt động không. **Một số trường có thể NULL/không có** tùy engine, permission, managed service, hoặc replication mode. Không suy duy nhất từ một chỉ số là “dữ liệu chắc chắn mới” ở cấp từng transaction.

### 15.3. Đo thời gian thấy bản ghi bằng thử nghiệm test

Trong test database, ta có thể tạo một bảng mô phỏng event marker:

```sql
CREATE TABLE IF NOT EXISTS replica_probe (
    probe_id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;
```

Quy trình:

1. Qua **primary endpoint**, tạo marker với `probe_id` riêng của test (tránh đụng dữ liệu người khác).
2. Commit, ghi thời gian đo bởi cùng một client monotonic clock.
3. Lặp `SELECT version` qua **read-only endpoint** có timeout và backoff nhỏ; đếm số lần đọc còn cũ cho tới khi thấy version mới.
4. Ghi elapsed time **sau commit → replica nhìn thấy version**; đo p50/p95/p99 qua nhiều lần, lúc bình thường và lúc cao tải.
5. Lặp test qua RDS proxy ở Eventual/Session/Global, tách **same JDBC session** và **different JDBC sessions**.
6. Đối chiếu metric CloudMonitor và CPU/QPS primary; đo hiệu năng/chi phí consistency mạnh.

Ví dụ SQL test minh họa, chỉ dùng trong database riêng:

```sql
-- Thực hiện trên PRIMARY TEST endpoint và COMMIT.
INSERT INTO replica_probe(probe_id, version)
VALUES (90001, 1)
ON DUPLICATE KEY UPDATE
    version = VALUES(version),
    updated_at = CURRENT_TIMESTAMP(6);

-- Trên READ-ONLY TEST endpoint:
SELECT version, updated_at
FROM replica_probe
WHERE probe_id = 90001;
```

**Không** chạy write stress trên production hoặc dùng cùng một `probe_id` qua nhiều test workers nếu không quản lý isolation. Để đo thực sự **mức trễ**, nên dùng nhiều probe IDs và thời gian ghi/đọc do một process đo monotonic, không dùng timestamp server ở hai machines khác nhau làm thước đo trực tiếp nếu chưa đồng bộ clock.

### 15.4. Không dùng `sleep` cố định như một consistency guarantee

```text
Bad:
  write(); Thread.sleep(1000); reader.select();

Why:
  replica có thể lag >1s khi có DDL/IO pressure,
  hoặc sau một đợt failover,
  nên "đợi một giây" không bảo đảm correctness.

Better:
  writer.readCritical();
  hoặc proxy global consistency,
  hoặc poll có kiểm tra version và deadline/fallback.
```

## 16. Failover, replica lag và tính sẵn sàng khi routing đọc

Read replica có thể lỗi độc lập, bị lag quá threshold hoặc tạm không đáp ứng khi bảo trì. Database proxy ở `Read/Write` có thể đưa read về primary để dịch vụ tiếp tục, nhưng phải tính **khả năng chịu tải** và chất lượng dữ liệu khi fallback.

### 16.1. Các trường hợp và hành động

| Sự kiện | Kết quả có thể xảy ra | Ứng dụng cần làm |
|---|---|---|
Một RO chết | Proxy chọn RO khác hoặc primary | Retry bounded, metric RO health |
Tất cả RO lag/vượt threshold | Read/Write proxy fallback primary | Giới hạn heavy queries, cảnh báo CPU primary |
Read-only proxy mất RO | Không còn backend đọc | Có phương án chuyển reporting endpoint nếu được phép |
Primary failover HA | Kết nối tạm rớt, role primary thay đổi | JDBC reconnect, retry an toàn, không pin IP |
Transaction đang chạy khi failover | Thất bại hoặc trạng thái commit chưa rõ với client | Xác minh idempotency/transaction outcome |
RO lag tăng khi chạy DDL lớn | Freshness giảm, proxy fallback, report stale | Lên lịch DDL, theo dõi lag/IO |
Connection pool giữ backend cũ | Query errors, stale DNS/connection behavior | Pool validation, reconnect backoff |
Thêm replica mới | Initial sync có thể lâu, chưa sẵn sàng nhận tải | Chỉ tăng weight sau replica healthy |

### 16.2. Commit outcome uncertainty

Nếu client gửi `COMMIT` rồi connection rớt, không thể tự kết luận transaction **chưa commit**. Retry `POST /orders` không idempotent có thể tạo hai đơn hoặc trừ tồn kho hai lần.

Thiết kế:

- Dùng **idempotency key** duy nhất theo yêu cầu nghiệp vụ và unique constraint.
- Khi timeout sau ghi, tra lại bằng **primary strong read** trước khi retry side effect.
- Đặt timeout/retry riêng cho SELECT idempotent và DML có side effect.
- Với message consumers, dùng outbox, deduplication, xác nhận transaction states.

Replica chỉ giải quyết năng lực đọc, **không** giải quyết exactly-once business semantics khi mạng/failover.

### 16.3. Recovery sau failover không nên phụ thuộc IP

RDS proxy endpoint và primary endpoint là **DNS names** do cloud quản lý. Không pin IP từ một lần `nslookup` vào app config; địa chỉ có thể đổi khi maintenance/failover. Dùng driver hỗ trợ reconnect và TLS hostname validation. Khi pool connection bị lỗi, cho HikariCP loại/đổi connection theo cấu hình hợp lý, tránh vòng retry đồng loạt không backoff.

## 17. An toàn dữ liệu và phân quyền ở kiến trúc tách đọc/ghi

### 17.1. Vai trò account database

Tách account theo nhu cầu ứng dụng:

| DB principal | Quyền gợi ý | Không nên có |
|---|---|---|
Application writer | SELECT/INSERT/UPDATE/DELETE có giới hạn schema | SUPER, CREATE USER, DROP database không cần |
Application reader | SELECT trên bảng/view cần đọc | INSERT, UPDATE, DELETE, DDL |
Schema migration | ALTER/CREATE/DROP theo quy trình deploy | Dùng cho request runtime thường xuyên |
Reporting reader | SELECT trên view/tập bảng báo cáo | Quyền đọc mọi bảng PII nếu không cần |
Backup/maintenance | Quyền backup và monitoring cụ thể | Dùng lại thông tin xác thực cho API |

Một endpoint proxy ở chế độ Read-only có thể từ chối writes, nhưng **DB user chỉ đọc vẫn cần** để tăng phòng vệ. SQL injection trong một report query không nên biến thành UPDATE permission. Không nhầm RAM policy quản trị RDS (cloud API) với MySQL `GRANT` của database user.

### 17.2. Kết nối private và TLS

- App trên ECS/ACK nên dùng **RDS private endpoint** trong VPC hoặc liên kết mạng được hỗ trợ; giới hạn nguồn IP/SG/whitelist của RDS.
- Bật và **xác minh TLS certificate** theo MySQL connector/version; không dùng `useSSL=false` để chữa handshake lỗi mà chưa hiểu nguyên nhân.
- DB password/connection string phải ở KMS Secrets Manager hoặc cơ chế secret tương đương, không commit trong `application.yml` thật.
- Phân quyền cho read/write DB accounts tách biệt; rotate credentials và cập nhật connection pool theo runbook.
- Kết nối đến proxy không thay thế business authorization ở Spring Boot: người dùng A không tự có quyền xem order B.

### 17.3. Replica có thể chứa dữ liệu nhạy cảm giống primary

Read-only replica thường giữ bản sao của dữ liệu, kể cả thông tin khách hàng. Điều này làm tăng **số vị trí có dữ liệu** và các principal/network endpoint có khả năng đọc. Tăng read scale phải đi kèm kiểm soát truy cập, audit, encryption at rest/TDE theo dịch vụ, backup policy, retention và yêu cầu residency.

### 17.4. Không chạy DDL không kiểm soát qua proxy

Schema migration phải đi qua writer/primary phù hợp, được orchestration theo deployment, có version compatibility giữa code cũ/mới. Khi RO chưa apply DDL, SELECT dùng column mới có thể lỗi dù primary đã thay schema. Với migration phức tạp, dùng **expand → backfill → switch → contract**, kiểm soát replication lag và rollback thay vì đổi schema phá tương thích ngay trước rolling deployment.

## 18. SLO và chiến lược điều khiển khi replica lag tăng

### 18.1. Đặt mục tiêu theo từng nhóm câu lệnh

Một SLO duy nhất “mọi SELECT latency dưới 100 ms” không đủ để xác định đọc có đúng hay không. Nên tách ít nhất hai chiều:

| Workload | Freshness SLO | Latency SLO | Chính sách |
|---|---|---|---|
Trang catalog | Chấp nhận vài giây tùy nghiệp vụ | p95/p99 thấp | Eventual RO + CDN/cache |
Order vừa thanh toán | Không được hiện trạng thái trước commit khi request mới bắt đầu | p99 theo API checkout | Primary read hoặc global/session trong đúng scope |
Số dư ví/ledger | Phải đáp ứng correctness tài chính | Không đánh đổi correctness lấy latency | Strong primary/transactional path |
Dashboard vận hành | Ví dụ chấp nhận 5–15 giây | Report chạy vài giây | RO với lag threshold và nhãn “dữ liệu tới thời điểm” |
BI/report lịch sử | Theo lịch ETL | Phút | Replica chuyên reporting hoặc analytic store |
Xác minh thay đổi phân quyền | Không dùng bản phân quyền cũ sau revoke | p99 theo auth SLO | Primary/strong read; kiểm cache |

Các ngưỡng trong bảng là **ví dụ cần chủ nghiệp vụ phê duyệt**, không phải cam kết của Alibaba Cloud. Freshness SLO phải nói rõ **entity/event nào** phải nhìn thấy, không chỉ con số trung bình replication lag.

### 18.2. Graceful degradation khi read-only lag

Một hệ thống có thể chọn:

1. Chấp nhận stale catalog trong vài giây và gắn `asOf` timestamp lên dashboard.
2. Tạm thời chuyển **chỉ critical reads** về primary.
3. Đối với report nặng, trả `202 Accepted` và đưa truy vấn vào job queue khi RO lag cao; không đẩy mọi BI query về primary.
4. Tạm giảm số request/connection tới primary bằng rate limit, circuit breaker.
5. Bật chế độ degraded với thông báo UI nếu dữ liệu đang chậm cập nhật, thay vì hiển thị thông tin tưởng là realtime.

### 18.3. Circuit breaker theo read route

Nếu reader datasource lỗi, app có thể fallback primary **cho những queries được phép**. Nhưng fallback phải giới hạn:

```text
Critical order read:
  reader error / stale version -> primary (bounded retry)

Heavy reporting:
  reader error -> 503/202/report delayed
  Không auto fallback 100 query lớn sang primary.

Catalog lightweight:
  reader error -> cache stale có kiểm soát,
  hoặc primary khi đủ budget và SLO cho phép.
```

Đây là **routing policy theo use case**, không phải "catch Exception rồi gọi writer DB với mọi SELECT". Nếu reporter khiến primary quá tải, nó còn làm transaction checkout chậm hoặc thất bại.

## 19. Capacity planning và tổng chi phí read scale

Thêm RO tốn phí compute/storage, network theo cấu hình và có thể tốn thêm database proxy. Một **RDS read-only instance** thường có CPU, RAM và storage riêng; không nên chỉ so giá instance primary với tổng number of replicas.

| Chi phí / tài nguyên | Vì sao phát sinh? | Cách tối ưu |
|---|---|---|
RDS read-only instance | Compute/RAM và storage per replica | Chọn size theo query/replication load |
RDS database proxy | Proxy instances/vCPU hoặc tier theo billing | Sizing theo connections/QPS, tránh quá nhỏ |
Primary fallback load | Consistency mode mạnh hoặc RO lag | Critical hints theo query, nâng RO/apply |
Connection pools | Nhiều Spring Boot Pods × pool size | Giới hạn pools và DB max connections |
Cross-zone/network | App↔DB/proxy/replica trong zone khác theo billing | AZ routing/nearest access khi có hỗ trợ |
Monitoring/DAS/SLS | Slow query, logs, traces, metrics | Retention và sampling phù hợp |
Backups/PITR | Backup/binary logs của primary và chính sách storage | RPO/RTO và retention hợp lý |
Replication/DDL operations | IO/CPU khi replica catch-up | Giảm large transactions, tối ưu schema |
Operational overhead | Thay weights, failover drill, testing | IaC/runbooks, cảnh báo và review quyền |

### 19.1. Bài toán throughput đơn giản

Giả định **tất cả số liệu chỉ là bài học**, không phải benchmark RDS:

```text
Primary hiện tại:
  1.500 write TPS
  4.500 read QPS
  Primary CPU ~85% trong peak

Mục tiêu offload 70% eligible reads:
  4.500 × 70% = 3.150 read QPS đi replica
  4.500 × 30% = 1.350 read QPS vẫn vào primary

Nếu dùng hai replicas tương đương:
  ~1.575 eligible read QPS / replica (ước lượng thô)
```

Phép tính phải điều chỉnh bởi **transaction reads bị pin**, queries forced primary, global fallback, different query cost, weights, cache hit và SQL execution time. 1.000 truy vấn báo cáo quét 10 triệu rows có thể nặng hơn 10.000 SELECT theo primary key. **QPS không tự đủ để sizing** CPU/IO.

### 19.2. Khi consistency mode làm mất lợi ích read scale

Nếu bật Global, replica lag thường xuyên và 60% SELECT fallback về primary, tổng CPU của primary có thể vẫn cao gần mức trước splitting. Trước khi mua thêm RO:

- Đo phân bố latency/GTID wait, primary fallback ratio.
- Xem RO apply bottleneck có phải IOPS/CPU/DDL không.
- Xem tỉ lệ critical reads thật sự cần global.
- Cân nhắc session consistency/primary hints cho nhóm nhỏ và eventual cho nhóm khác.
- Tối ưu SQL, cache hoặc báo cáo bất đồng bộ trước khi chỉ tăng phần cứng.

### 19.3. RDS và PolarDB có bảng giá/kiến trúc khác nhau

Không lập một spreadsheet chi phí dựa trên giả định “1 RO luôn bằng 100% chi phí primary”. PolarDB shared-storage và RDS read-only instances có cách định giá/khả năng scale khác. Lấy **pricing calculator của đúng product/edition/region**, kiểm tra proxy fee, RO capacity, backup, node storage và discount ở ngày triển khai.

## 20. Runbook bật RDS MySQL read/write splitting an toàn

### 20.1. Trước khi thay đổi

1. **Kiểm tra edition:** RDS High-availability hoặc Cluster Edition được hỗ trợ; Basic Edition không hỗ trợ database proxy trong phạm vi tài liệu 2026.
2. **Kiểm tra version:** RDS MySQL minor engine, database proxy engine và các tính năng consistency/transaction splitting theo release notes.
3. **Đo baseline:** primary/RO CPU, IOPS, memory, QPS/TPS, slow queries, active connections, app p95/p99, error rate.
4. **Xác định critical reads:** order, payment, inventory, identity/authorization, session-related queries; lựa chọn primary/consistency policy rõ.
5. **Chọn RO:** tạo ít nhất một RO (High-availability Edition), xác minh region/zone, storage class, vSwitch/IP, replica lag và kích thước đúng. Tài liệu tạo RDS MySQL RO cho HA Edition nêu giới hạn **tối đa 10 read-only instances** mỗi primary trong điều kiện đó; không áp cho mọi cluster engine khác.
6. **Kiểm soát truy cập:** database account, RDS IP whitelist/security group, TLS, KMS secrets và connectivity từ ACK/ECS.
7. **Lập rollback:** cấu hình DNS/connection strings cũ, pool retry, RTO chấp nhận và giờ maintenance; một số thao tác disable splitting có thể gây transient disconnect.

### 20.2. Tạo và bật proxy

Trong **RDS Console**:

1. Mở **Instances**, chọn region và RDS for MySQL instance đúng.
2. Trong **Read-only Instances**, tạo RO nếu edition yêu cầu; đợi initial sync và trạng thái healthy.
3. Mở **Database Proxy**, enable database proxy theo instance spec và edition.
4. Chọn proxy endpoint với **Read/Write (Read/Write Splitting)**.
5. Cấu hình **read weights** system-assigned hoặc custom; nếu custom, kiểm RO mới không bị weight 0 ngoài ý muốn.
6. Cấu hình **consistency level**: Eventual/Session/Global theo dữ liệu và yêu cầu RTO/latency.
7. Thiết lập **latency threshold**, consistency timeout và transaction splitting theo phiên bản khi cần.
8. Kiểm tra DNS endpoint, SSL và quyền đăng nhập; thử query với account least privilege.

**Quan trọng:** tên menu thay đổi theo sản phẩm/console; không giả định có consistency level selector trên mọi RDS MySQL instance. Nếu không có, kiểm edition, MySQL minor version và proxy engine. Không chuyển production chỉ vì proxy endpoint đã được tạo; phải thử behavior dưới tải.

### 20.3. Canary ứng dụng

```mermaid
flowchart TD
    BASE["Đo primary-only baseline"]
    RO["Tạo RO và kiểm replication"]
    PR["Enable proxy & consistency"]
    TEST["Integration tests: write/critical read/report"]
    CAN["Canary 1-5% API traffic qua proxy"]
    OK{"Lag, 5xx, p99 và freshness đạt SLO?"}
    EXP["Mở rộng traffic theo pha"]
    RB["Chuyển canary về endpoint cũ + điều tra"]
    BASE --> RO --> PR --> TEST --> CAN --> OK
    OK -- "Đạt" --> EXP
    OK -- "Không" --> RB --> TEST
```

Hãy giữ một đường direct primary endpoint **trong ứng dụng test/operational tool được bảo vệ** để so sánh kết quả và khôi phục routing khi cần. Không công khai primary endpoint hoặc cấp tài khoản DB admin cho canary user.

### 20.4. Thay đổi read weights khi đã có traffic

Mỗi lần chỉnh weight, ghi:

- Before/after weights và version proxy.
- RO lag/capacity của từng node.
- Proxy read distribution và primary fallback.
- DB connections/active transactions.
- App latency p95/p99, 5xx, staleness tests.

Nếu một RO bị quá tải, giảm weight từ từ; đừng route hết sang primary mà không có ngân sách CPU. Đối với ROI/cost, tiếp tục đo sau vài ngày đủ chu kỳ tải, không kết luận từ 5 phút canary duy nhất.

### 20.5. Rollback không đồng nghĩa tắt proxy ngay

Trong sự cố, thường **ứng dụng chuyển lại primary endpoint hoặc policy dùng primary cho critical reads** có thể nhanh/ít rủi ro hơn disable proxy ngay lập tức. Một số shared-proxy modes có thể gây disconnection khi disable. Chọn chiến lược đã thử, làm trong change window nếu có thể và xác minh transaction state/idempotency.

## 21. Chẩn đoán khi số liệu đọc không như mong đợi

| Triệu chứng | Nguyên nhân có thể | Điều tra / xử lý |
|---|---|---|
Sau `POST /orders`, `GET` trả status cũ | RO lag, Eventual mode, hai DB sessions | Primary/Global path hoặc watermark; đo lag |
Session consistency vẫn stale qua hai HTTP requests | Hikari cấp connection khác nhau | Global hoặc critical read primary |
Đã tạo RO nhưng primary CPU không giảm | App vẫn trỏ primary endpoint, SQL bị pin/transaction reads | Check JDBC URL, proxy routing và read weights |
RO CPU rất thấp | Weight 0, không có eligible SELECT, app chỉ dùng primary | Proxy config, transaction mode |
Primary CPU tăng sau bật Global | GTID waits / fallback khi RO lag | Đo consistency timeout, RO lag, primary read QPS |
Query p99 chậm sau proxy | Consistency waits, proxy capacity, extra hop | Proxy metrics, timeout, optimize routing |
Read-only endpoint không nhận write | Đúng đặc tính read-only proxy | Dùng writer path, đừng nới quyền RO |
`SELECT FOR UPDATE` lỗi/không lock | Query đi nhầm RO | Buộc primary và transaction boundary |
Report SELECT bị timeout | RO quá tải hoặc slow query/no index | EXPLAIN, query tuning, RO capacity |
Thêm RO nhưng một node nhận gần hết traffic | Weight, active-request algorithm, connections, pinned sessions | Xem proxy engine/mode và distribution |
RO lag tăng sau DDL | Large transaction/index build, apply backlog | Bảo trì schema, đo apply rate |
RO lag metrics thấp nhưng read-after-write vẫn stale | Độ phân giải metric/transaction thời điểm sát nhau | Dùng marker version/GTID-level check |
`/*FORCE_MASTER*/` không có tác dụng | Không qua đúng proxy hoặc comment bị driver/CLI loại | Kiểm proxy endpoint, `mysql -c`, SQL thực gửi |
Reader DataSource dùng sai transaction | Routing interceptor order/AOP, mix DataSources | Explicit service split; integration tests |
Connection lỗi sau failover | Pool giữ stale connections, DNS/IP pinning | Reconnect/backoff/TLS endpoint |
Ngày deploy mới xuất hiện lỗi column unknown trên RO | DDL chưa apply hết, routing quá sớm | Kiểm schema sync, expand/contract migration |
Proxy read-only mất RO, API report lỗi | Không có backend đọc; thiếu degraded path | 202/report delay, circuit breaker |
Lỗi SSL certificate | Wrong hostname/CA/driver SSL config | Sửa TLS trust, không disable verification bừa bãi |

### 21.1. Thứ tự xác định lỗi stale read

```mermaid
flowchart TD
    A["API trả dữ liệu cũ"]
    B{"Primary direct endpoint có dữ liệu mới?"}
    C["Kiểm transaction commit, cache, write failure"]
    D{"Read đi RO/proxy hay primary?"}
    E["Xem JDBC URL, hints, proxy weights"]
    F{"RO đã apply transaction chưa?"}
    G["Xem lag, GTID, replication status"]
    H{"Session/global consistency có đúng scope?"}
    I["Xem connection pool, session, fallback"]
    J["Kiểm cache/CDN, MVCC isolation, client stale state"]
    A --> B
    B -- "Không" --> C
    B -- "Có" --> D
    D -- "Không rõ" --> E
    D -- "RO" --> F
    D -- "Primary" --> J
    F -- "Chưa" --> G
    F -- "Rồi" --> H
    G --> H
    H --> I
    I --> J
```

Không chữa mọi stale read bằng cách **tăng sleep trong API**. Nếu lỗi đến từ cache sai, route primary vẫn có thể bị cache che khuất. Nếu write chưa commit hoặc transaction rollback, đọc primary cũng không thể thấy thay đổi không tồn tại.

### 21.2. Cảnh báo gợi ý cho production

- **Replica lag** > ngưỡng freshness SLO của nhóm reports trong thời gian có ý nghĩa; phân biệt p95/p99 và độ phân giải metric.
- **Primary read QPS tăng đột ngột** sau chuyển consistency mode, trong khi proxy fallback ratio tăng.
- **RO unavailable / replication stopped**, proxy read weights thay đổi ngoài change window.
- **Critical stale-read mismatch** (version đọc thấp hơn expected) > 0, theo phân loại nghiệp vụ.
- **App p99 + DB p99** tăng cùng lúc khi replica query load/IO gần trần.
- **Connection errors** tăng trong failover và retry storm.
- **Cost proxy/RO** tăng nhưng tỷ lệ read offload thấp.

Đặt alert theo metrics có thật của account/engine/version; nếu hệ thống không expose fallback ratio trực tiếp, ước lượng bằng app queries/primary metrics cùng khung thời gian và ghi mức bất định.

## 22. Bài thực hành: mở rộng đọc mà không làm sai trạng thái đơn hàng

### 22.1. Bối cảnh và mục tiêu

Một đội thương mại điện tử có **Spring Boot order-api** chạy trên ACK/ECS, dùng **ApsaraDB RDS for MySQL** trong account **test**. Catalog có 85% request đọc, nhưng checkout và order confirmation yêu cầu **read-after-write**. Đội dự kiến thêm RO instances, bật database proxy và quan sát hiệu quả.

Yêu cầu bài thực hành:

- Tách **read-heavy eventual workloads** khỏi **critical reads phải thấy commit**.
- Xác minh một query gửi vào RO có thể stale mà không hiểu nhầm thành mất dữ liệu.
- So sánh Eventual/Session/Global khi engine/proxy hỗ trợ, với **same DB session** và **different JDBC sessions**.
- Đo CPU/QPS primary, query latency, replica lag, fallback và response correctness.
- Xác minh fallback/rollback, tài khoản read-only và schema migration safety.

**Môi trường:** chỉ dùng RDS/OSS/ACK thuộc **account test**, dữ liệu giả, quyền được phê duyệt. Tạo RO và proxy có thể phát sinh phí. **Không tắt hoặc chỉnh consistency của production để làm bài test**, không chạy transaction nặng/DDL cố tình gây lag trên RDS dùng chung và không xóa dữ liệu thật.

### 22.2. Chuẩn bị

| Tài nguyên | Cấu hình / yêu cầu | Lưu ý |
|---|---|---|
RDS MySQL primary | High-availability Edition hoặc edition hỗ trợ proxy | Kiểm engine/version, private endpoint |
RO #1, RO #2 | Ít nhất một, thêm hai nếu có ngân sách | Cùng điều kiện storage/edition, replica healthy |
RDS database proxy | Read/Write endpoint, metrics bật | Xác minh consistency levels được hỗ trợ |
ACK/ECS app | Spring Boot test, HikariCP | Tách namespace/role và credentials |
Database schema | `app_test`, bảng orders/replica_probe | Chỉ test data |
DB users | Writer và read-only/report account | TLS, MySQL GRANT phù hợp |
Metrics | CloudMonitor/RDS proxy + app latency logs | Không log password hoặc dữ liệu khách |
SLO thử nghiệm | Critical read phải thấy version mới, p99 latency theo mục tiêu giả định | Được ghi lại trước khi test |

### 22.3. Tạo dữ liệu test

Ví dụ schema đơn giản:

```sql
-- Chạy trên PRIMARY TEST, qua tài khoản/schema được phép.
CREATE TABLE IF NOT EXISTS orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL,
    updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;

INSERT INTO orders(id, status, version)
VALUES (1001, 'PENDING', 1)
ON DUPLICATE KEY UPDATE
    status = VALUES(status),
    version = VALUES(version);

-- Câu ghi chỉ chạy trên PRIMARY TEST:
UPDATE orders
SET status = 'PAID', version = version + 1
WHERE id = 1001;

-- Sau commit: SELECT trên primary; ghi version thực tế.
SELECT id, status, version FROM orders WHERE id = 1001;
```

Đây là thí nghiệm mức cơ sở, không có giao dịch thanh toán thật. Nếu nhiều người cùng làm lab, tạo `id` riêng từng người hoặc thêm namespace/test run ID để không ghi đè dữ liệu.

### 22.4. Thí nghiệm A — đọc Eventual có thể stale

1. Bật proxy read/write splitting ở **Eventual** trong môi trường test.
2. Dùng một kết nối writer commit `version=N`.
3. Ngay sau commit, dùng **connection khác** qua read-only endpoint hoặc proxy eventual để `SELECT version` nhiều lần trong một deadline nhỏ.
4. Ghi đọc nào thấy `N-1`, đọc nào thấy `N`; nếu không tái hiện stale, **không** có nghĩa eventual đã có strong guarantee.
5. Đối chiếu lag metrics; tăng tải chỉ trong mức quota/permission được cho phép.

### 22.5. Thí nghiệm B — session consistency không xuyên connection pool

1. Cấu hình RDS MySQL proxy `Session` nếu version hỗ trợ.
2. Trên **cùng JDBC connection**, commit một write và đọc tiếp; xác nhận đọc thấy transaction vừa commit.
3. Trên **hai JDBC connections khác nhau**, thực hiện write rồi read; quan sát behavior. Việc kết quả thường đúng không có nghĩa proxy đang đảm bảo giữa sessions.
4. Bật `Global` trên **proxy test** rồi lặp lại; đo độ mới của kết quả và read latency/fallback.
5. Ghi khác biệt giữa consistency guarantee của proxy và sự trùng hợp do replica đã kịp đồng bộ.

**Không kết luận một hệ thống “globally consistent” chỉ vì chạy 10 request thành công.** Các phép thử cần xác minh config/version và chạy lặp dưới biến động tải được kiểm soát.

### 22.6. Thí nghiệm C — đọc critical qua primary

Trên đường API checkout, sau khi writer transaction commit:

```sql
-- Query quan trọng qua RDS MySQL proxy có hỗ trợ HINT:
/*FORCE_MASTER*/ SELECT status, version
FROM orders
WHERE id = 1001;
```

So sánh kết quả với reader data source. Không dùng `FORCE_MASTER` cho toàn bộ hàng nghìn catalog SELECT nếu chỉ order confirmation cần bảo đảm mới.

### 22.7. Thí nghiệm D — read weights và read-only account

1. Đặt custom read weights `RO1=100`, `RO2=100`; primary weight `0` cho eligible reads, quan sát QPS distribution.
2. Nếu RO2 lớn gấp đôi RO1, thử weights `RO1=100`, `RO2=200`; giải thích vì sao tỷ lệ thực không nhất thiết đúng 1:2 tuyệt đối.
3. Thử SELECT bằng read-only DB account; xác nhận thành công trên reader path.
4. Thử `UPDATE` hoặc `DELETE` trong **schema test bằng read-only account**; kỳ vọng **permission denied**. Không cấp write để “sửa test”.
5. Đặt weight RO2 về 0, đợi drain/sessions theo version và kiểm read distribution trước khi rút RO2 khỏi endpoint test.

### 22.8. Thí nghiệm E — sự cố RO không làm primary quá tải

Thay vì cố ý tắt một instance production, trên **lab** với quyền phù hợp:

1. Giảm weight hoặc tháo RO test khỏi proxy theo quy trình hỗ trợ.
2. Đo read QPS và primary CPU khi số RO khỏe giảm.
3. Xác minh critical reads vẫn đúng.
4. Thử giới hạn/reporting quota hoặc circuit breaker cho queries nặng, tránh dồn toàn bộ report về primary.
5. Quay lại cấu hình ban đầu và xác minh system ổn định.

### 22.9. Bảng kết quả nộp bài

| Kịch bản | Evidence | Kỳ vọng |
|---|---|---|
Primary write commit | DB log/test marker version, request ID | Version mới tồn tại trên primary |
Eventual RO read | Time to see version, stale count | Có thể stale; hiểu cơ chế lag |
Same-session read | Một connection, proxy Session mode | Read-your-writes đúng trong session |
Cross-session read | Hai connections, proxy Session vs Global | Phân biệt guarantee khác nhau |
Forced primary | `FORCE_MASTER` qua proxy | Query trả committed data phù hợp |
Weight change | Before/after metrics RO QPS/active | Có thay đổi phân phối theo cấu hình |
Replica unhealthy | Primary fallback/load; report status | Dịch vụ không gây overload không kiểm soát |
DB reader account | Thử SELECT và UPDATE/DELETE | SELECT được phép, write bị deny |
Schema compatibility | DDL deployment plan và RO lag | Không phát hành code phụ thuộc schema chưa apply |
Cost | RDS RO + proxy + connections + logs | Có dự báo tháng và guardrail |

### 22.10. Đánh giá thành công

Bài lab **đạt** khi người học giải thích được rằng:

- **Mở rộng đọc không trực tiếp mở rộng ghi**.
- **Commit trên primary** không mặc định xuất hiện tức thời trên mọi RO.
- **Session consistency** chỉ bảo đảm theo **DB session**, không phải theo tài khoản đăng nhập website.
- **Global consistency** có trade-off về latency/fallback/primary load.
- **Critical reads** có đường đảm bảo đúng ngay cả khi replica lag.
- Replica bị loại hoặc lag không làm các report queries vô hạn phá primary.
- Credentials/ACL và backup/DR không bị xem nhẹ khi thêm bản sao dữ liệu.

## 23. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
“Standby của RDS High-availability Edition chính là read replica.” | Standby HA dùng để failover; read-only instance riêng giúp scale đọc. |
“Có RO là mọi SELECT tự sang RO.” | App phải dùng đúng proxy/read-only endpoint và queries đủ điều kiện. |
“Read replica là bản backup chống xóa nhầm.” | Replica thường sao chép cả xóa/sửa sai; cần backup/PITR. |
“Read-only instance xử lý được INSERT.” | Writes chạy primary; RO account/endpoint phải bảo vệ. |
“Commit OK nghĩa là RO đã apply rồi.” | Replication bất đồng bộ, lag có thể còn. |
“Lag metric bằng 0 tức là không bao giờ stale.” | Độ phân giải metric và thời điểm transaction khác nhau. |
“Replica nhanh hơn primary vì chỉ đọc.” | Phụ thuộc size, IOPS/CPU, cache, query plan và backlog. |
“Session consistency giữ đúng cho mọi HTTP request của một user.” | Scope là **DB connection/session**, connection pool có thể đổi connection. |
“Global consistency miễn phí về latency.” | Có GTID/LSN check, waits, fallback và primary load. |
“PolarDB và RDS MySQL đồng bộ giống hệt.” | PolarDB LSN/physical replication và modes riêng; RDS MySQL binlog/GTID. |
“Bật proxy là giải quyết write bottleneck.” | Mọi writes vẫn ở primary/RW node. |
“Weight 100 và 200 luôn đúng 1:2 trong từng giây.” | Active request routing, session pinning, lag, transaction và SQL cost làm khác. |
“Primary weight 0 là không có SELECT nào tới primary.” | Critical hints, transaction và fallback vẫn có thể route primary. |
“Read-only proxy luôn fallback primary khi RO chết.” | Read-only endpoint không nhận writes và có thể lỗi khi hết RO. |
“Mọi SELECT trong transaction đều về RO nếu bật transaction splitting.” | Routing tùy thứ tự write, isolation, explicit/implicit và version. |
“`@Transactional(readOnly=true)` sẽ tự chọn reader datasource.” | Annotation không tự cấu hình RDS routing. |
“Dynamic DataSource chỉ cần check read-only flag trong Spring.” | Thời điểm lấy connection/AOP interceptor có thể chọn route sai. |
“`FORCE_MASTER` là cú pháp portable cho mọi MySQL server.” | Hint phụ thuộc proxy/endpoint hỗ trợ; client có thể strip comment. |
“`FORCE_SLAVE` luôn an toàn vì chỉ là SELECT.” | Có thể bỏ qua consistency requirements và đọc stale. |
“Đặt `Thread.sleep(1000)` sau write là strong consistency.” | Lag có thể vượt thời gian ngủ tùy tải/sự cố. |
“Đọc primary luôn bỏ qua mọi MVCC snapshot.” | Transaction isolation vẫn áp dụng; không có magic bypass. |
“Proxy Global sửa cả cache stale.” | Cache ngoài DB cần version/invalidation riêng. |
“Rút RO có weight 0 luôn ngắt tất cả sessions ngay.” | Depends on proxy version và connection behavior. |
“Connection rớt trước response commit là transaction chắc rollback.” | Commit outcome có thể bất định; cần idempotency và xác minh trên primary. |
“DB user được RAM quyền đọc là đủ.” | Cloud IAM và MySQL `GRANT` là hai tầng phân quyền khác nhau. |
“Thêm replica không cần rà soát dữ liệu cá nhân.” | RO chứa bản sao dữ liệu nhạy cảm; cần TLS, encryption, ACL, audit. |

## 24. Câu hỏi ôn tập

1. Phân biệt primary, HA standby, read-only instance và database proxy trong RDS MySQL.
2. Vì sao một replica nhận binlog nhanh vẫn có thể trả dữ liệu cũ?
3. Replication lag khác gì với end-to-end HTTP request latency?
4. GTID của MySQL và LSN của PolarDB được dùng trong consistency checks như thế nào?
5. Khi nào read replica giảm CPU primary, khi nào nó không giải quyết bottleneck?
6. So sánh app-level dual datasource và RDS database proxy.
7. Phân biệt Eventual, Session, Global consistency về guarantee và cost.
8. Vì sao session consistency không tự bảo đảm read-after-write qua hai HTTP requests nhận hai JDBC connections khác nhau?
9. Một trang catalog và trang xác nhận thanh toán nên dùng consistency policy nào? Giải thích trade-off.
10. RDS MySQL `latency threshold` và `read consistency timeout` giải quyết hai vấn đề khác nhau gì?
11. Tại sao bật Global consistency có thể làm primary CPU tăng?
12. PolarDB có thêm mode nào so với RDS MySQL và cần kiểm điều kiện gì?
13. Read weights 100/200 không đảm bảo tỷ lệ 1:2 chính xác vì sao?
14. Trường hợp nào `Read-only` proxy endpoint sẽ trả lỗi thay vì fallback primary?
15. `/*FORCE_MASTER*/` có tác dụng gì? Vì sao phải kiểm endpoint/driver và comment retention?
16. Vì sao không dùng `/*FORCE_SLAVE*/` để xác minh inventory sau khi trừ tồn kho?
17. Read trong transaction có ghi nên dùng connection nào để giữ semantics?
18. Transaction splitting đọc câu SELECT trước lần ghi đầu vào đâu, và giới hạn version/isolation là gì?
19. Vì sao `@Transactional(readOnly=true)` không đủ để tự động bật replica routing?
20. Với Spring Boot nhiều Pods, tính tổng số JDBC connections theo pool-size như thế nào?
21. Cache có thể khiến user thấy PENDING sau PAID dù RDS Global consistency đúng không? Tại sao?
22. Làm sao dùng entity version để phát hiện stale read trên RO có chọn lọc?
23. Vì sao dùng sleep cố định sau write không đáp ứng strong read correctness?
24. Làm thế nào đo thời gian replica nhìn thấy một transaction vừa commit mà không dùng dữ liệu production?
25. Khi xóa RO đang có queries, cần xét weight/session drain/proxy version thế nào?
26. Nếu primary failover giữa COMMIT và HTTP response, làm gì để tránh double charge/order duplicate?
27. Khi RO lag làm mọi read fallback primary, chính sách nào bảo vệ primary khỏi reporting overload?
28. Vì sao thêm RO cũng phải kiểm data privacy, least-privilege account và TLS?
29. Mô tả cách triển khai canary read/write split với kiểm thử Eventual/Session/Global và rollback.
30. Chọn metrics nào để chứng minh read scaling **có hiệu quả và không làm sai nghiệp vụ**?

## 25. Tài liệu tham khảo chính thức

Các nguồn sau được đối chiếu theo tài liệu Alibaba Cloud năm **2026**, ưu tiên RDS MySQL và PolarDB; triển khai thực tế phải xem lại **engine/edition, database proxy minor version, region, quota, hỗ trợ feature và giá**:

### ApsaraDB RDS for MySQL

- [RDS MySQL — Overview of read-only instances](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/mysql-read-only-instance/)
- [RDS MySQL — Create a read-only instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-a-read-only-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Use read/write splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-read-writing-splitting)
- [RDS MySQL — Introduction to read/write splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/what-is-read-or-write-splitting)
- [RDS MySQL — Enable and configure database proxy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/enable-and-configure-the-dedicated-proxy-feature-for-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Configure read/write attributes and weights](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-read-write-attributes-and-read-weights)
- [RDS MySQL — Configure a consistency level](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-consistency-levels)
- [RDS MySQL — Execute SQL hints](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/execute-hints-on-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Use transaction splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-transaction-splitting-feature-on-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Database proxy usage notes](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/usage-notes-for-database-proxies)
- [RDS MySQL — Database proxy FAQs](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/faq-about-database-proxies)
- [RDS MySQL — Solve synchronization latency](https://www.alibabacloud.com/help/en/rds/support/what-do-i-do-if-my-read-only-apsaradb-rds-for-mysql-instance-synchronizes-data-from-its-primary-instance-at-a-latency)
- [RDS MySQL — Ensure timeliness after write](https://www.alibabacloud.com/help/en/rds/support/how-do-i-ensure-the-timeliness-of-reading-data-on-an-apsaradb-rds-for-mysql-instance-when-the-read-or-write-splitting-feature-is-enabled)

### PolarDB for MySQL và RDS PostgreSQL

- [PolarDB MySQL — Read/write splitting](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/read-or-write-splitting-2)
- [PolarDB MySQL — Consistency levels](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/consistency-levels)
- [PolarDB MySQL — SQL HINT syntax](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/hints)
- [PolarDB MySQL — Database proxy FAQ](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/faq-about-polarproxy)
- [RDS PostgreSQL — Read/write splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/what-is-read-write-separation)
- [RDS PostgreSQL — Transaction splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/transaction-split)
- [RDS PostgreSQL — Database proxy usage notes](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/database-agent-considerations)

### Ứng dụng và transaction

- [Spring Framework — Transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Framework — AbstractRoutingDataSource](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/jdbc/datasource/lookup/AbstractRoutingDataSource.html)
- [MySQL — InnoDB transaction isolation levels](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html)

**Thời điểm đối chiếu:** tháng 11/2026. Tài liệu RDS Consistency Levels cập nhật **27/10/2026**, Read Weights **16/09/2026**, PolarDB Consistency Levels **12/10/2026**, RDS proxy enable **09/10/2026**. Các ngưỡng latency/timeout/minor version trong bài cần được xác minh lại ở đúng instance/proxy; chúng **không phải cam kết đồng bộ mọi replica trong một số mili-giây cố định**.

**Kết luận:** Read replica tăng năng lực xử lý **đọc**, database proxy giúp thực hiện **read/write splitting**, nhưng không tự biến asynchronous replication thành strong consistency. Thiết kế đúng phải xác định **SELECT nào chấp nhận stale và SELECT nào phải thấy commit**, chọn proxy consistency hoặc writer path tương ứng, kiểm transaction/connection pool, đo replication apply lag và read-after-write bằng version, kiểm failover và bảo vệ primary khi cần fallback. Một hệ thống chỉ thực sự mở rộng tốt khi **giảm tải đọc mà vẫn giữ đúng dữ liệu nghiệp vụ và đạt SLO**.
