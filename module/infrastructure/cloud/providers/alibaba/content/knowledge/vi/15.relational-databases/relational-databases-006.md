# PolarDB và mô hình cluster cho workload quan hệ trên Alibaba Cloud

## 1. Bài toán: cơ sở dữ liệu quan hệ phải vừa xử lý giao dịch vừa mở rộng đọc

Nền tảng Orders có API tạo đơn hàng, cập nhật thanh toán, truy vấn lịch sử giao dịch và chạy báo cáo bán hàng. Khi lượng người dùng tăng, một máy chủ MySQL duy nhất bắt đầu gặp giới hạn: nhiều câu `SELECT` cạnh tranh CPU với `INSERT/UPDATE`, số kết nối tăng theo số Pod ACK, việc nâng cấp instance có rủi ro gián đoạn, trong khi sao lưu và phục hồi phải tuân theo mục tiêu RPO/RTO.

**Alibaba Cloud PolarDB** là nhóm cơ sở dữ liệu quan hệ cloud-native. Với **PolarDB for MySQL**, mô hình đặc trưng của **Cluster Edition** là **tách tầng tính toán khỏi lưu trữ (compute–storage separation)**, có **một primary node đọc/ghi và nhiều read-only nodes**, dùng **shared distributed storage** và **PolarProxy** để cân bằng tải, định tuyến SQL, áp dụng mức độ nhất quán đọc và hỗ trợ chuyển đổi khi node lỗi. Điều này giúp scale read capacity mà không cần mỗi read replica lưu một bản sao đầy đủ như nhiều mô hình replication truyền thống.

Trong chương **Cơ sở dữ liệu quan hệ** thuộc module **CLOUD_PROVIDERS_ALIBABA**, bài học liên hệ PolarDB với Spring Boot/API hoặc các ứng dụng trên ECS/ACK, VPC, RAM, OSS, database migration, quan sát, bảo mật và kiểm soát chi phí. Trọng tâm thực hành là **PolarDB for MySQL**, bởi các edition/engine PolarDB for PostgreSQL, PolarDB for Oracle-compatible và PolarDB-X có khả năng khác nhau; không áp dụng máy móc tên API, số node, replication hoặc read/write splitting của MySQL sang engine khác.

### 1.1. Mục tiêu học tập

Sau bài, học viên có thể:

1. Giải thích **cluster**, **primary/read-only compute nodes**, **shared storage** và **PolarProxy**.
2. Phân biệt PolarDB for MySQL **Standard Edition**, **Enterprise Cluster Edition**, **Serverless**, **Multi-master** và GDN ở mức kiến trúc phù hợp workload.
3. Lựa chọn **primary endpoint**, **cluster endpoint** và **custom/read-only endpoint**; hiểu tác động đến routing, consistency và connection pooling.
4. Thiết kế `session consistency`, `eventual consistency` hoặc `global consistency` theo yêu cầu đọc sau ghi, transaction và cross-session.
5. Xây dựng ứng dụng Orders kết nối database qua VPC, IP whitelist, TLS, account ít quyền và connection pool có giới hạn.
6. Chọn topology single-AZ/multi-AZ, xác định failover, capacity dự phòng và chiến lược DR liên Region.
7. Lập kế hoạch backup, PITR, khôi phục bảng/database, migration MySQL/RDS, giám sát, tối ưu truy vấn và FinOps.
8. Thực hiện bài lab có SQL, kiểm thử failover giả lập, read/write splitting và checklist nghiệm thu.

## 2. PolarDB khác MySQL trên một ECS hay RDS như thế nào?

Trên ECS tự quản, đội vận hành chịu trách nhiệm cài MySQL, OS, backup, replication, patching và giám sát. ApsaraDB RDS giảm nhiều công việc đó bằng dịch vụ managed database. PolarDB bổ sung một hướng kiến trúc cloud-native: **nhiều compute nodes cùng chia sẻ tầng lưu trữ phân tán**, làm rõ hai nhóm tài nguyên được mở rộng độc lập ở các edition hỗ trợ.

| Tiêu chí | MySQL trên ECS | ApsaraDB RDS for MySQL | PolarDB for MySQL |
| --- | --- | --- | --- |
| Ai quản trị OS/runtime | Đội vận hành | Alibaba Cloud quản lý phần dịch vụ | Alibaba Cloud quản lý phần dịch vụ |
| Kiểu kiến trúc chính | Một VM hoặc tự triển khai primary/replicas | Managed relational instance, replication tùy edition | Tách compute/storage, shared storage theo edition |
| Mở rộng đọc | Tự tạo và đồng bộ replica | Read-only instances/replicas theo edition | Thêm RO compute nodes, dùng PolarProxy định tuyến đọc |
| Định tuyến đọc/ghi | App/proxy tự thiết kế | Theo tính năng RDS/endpoint | Cluster endpoint với read/write splitting tích hợp |
| Độ trễ đồng bộ replica | Phụ thuộc replication, network, tải | Phụ thuộc RDS topology | Shared storage và đồng bộ metadata/redo vẫn có **replica lag** |
| Failover | Tự động hóa/đội vận hành | Theo RDS HA edition | Theo PolarDB HA mode và trạng thái node |
| Scaling storage | Disk/instance theo kiến trúc | RDS storage plans theo engine | PSL4/PSL5 có thể tăng theo usage; ESSD có quy tắc capacity riêng |
| Trường hợp hợp lý | Custom DB/OS, lab | Nhu cầu MySQL managed truyền thống | Tải quan hệ cần read scale, HA hoặc compute elasticity |

**Không đồng nghĩa PolarDB luôn tốt hơn RDS.** Với database nhỏ, tải ổn định, ngân sách hạn chế và ít yêu cầu mở rộng đọc, một RDS MySQL phù hợp có thể đơn giản và kinh tế. Với ứng dụng phụ thuộc phiên bản MySQL, plugin, stored procedure hoặc tính năng không tương thích, phải thử migration thật; “compatible” không phải cam kết mọi extension/cấu hình chạy giống nhau.

### 2.1. Các tên sản phẩm không nên trộn lẫn

- **PolarDB for MySQL:** engine tương thích MySQL; trọng tâm bài này.
- **PolarDB for PostgreSQL:** phiên bản/tính năng theo PostgreSQL, không dùng MySQL SQL hints, protocol hay giới hạn node.
- **PolarDB for Oracle:** cung cấp mức tương thích Oracle và đặc tính riêng theo dịch vụ; không coi là Oracle Database cài nguyên bản.
- **PolarDB-X:** distributed relational SQL/sharding với kiến trúc và giới hạn giao dịch riêng, không phải tên khác của một PolarDB MySQL Cluster Edition thông thường.
- **RDS for MySQL:** dịch vụ database managed khác; có đường migration hoặc đồng bộ bằng DTS.

## 3. Kiến trúc PolarDB for MySQL Cluster Edition

```mermaid
flowchart TD
    WEB["Orders API / ECS / ACK Pods"] --> EP["Cluster endpoint: hostname:3306"]
    EP --> PROXY["PolarProxy\nSQL routing, load balancing, consistency"]
    PROXY -->|Write/transaction| RW["Primary compute node\nRead + Write"]
    PROXY -->|Read eligible| RO1["Read-only compute node A"]
    PROXY -->|Read eligible| RO2["Read-only compute node B"]
    RW --> STORAGE[("Shared distributed storage\ndata pages + redo logs")]
    RO1 --> STORAGE
    RO2 --> STORAGE
```

### 3.1. Tầng compute

**Primary node (read/write)** xử lý transaction thay đổi dữ liệu và có thể xử lý đọc. **Read-only nodes** nhận truy vấn đọc, giúp phân bổ QPS/CPU; trong Cluster Edition, một read-only node đủ điều kiện có thể được promote thành primary khi primary lỗi. Các compute nodes dùng engine tương thích MySQL, có cấu hình CPU/memory và có thể được scale theo edition/quota.

Theo tài liệu FAQ tháng 10/2026, giới hạn tham khảo **Enterprise Edition tối đa 15 read-only nodes**, **Standard Edition tối đa 7** ở cấu hình được hỗ trợ; số node tối thiểu/tối đa và HA behavior thực tế phải xem edition, Region và thông tin trên trang mua. **Có một RO không đồng nghĩa chịu được lỗi cả Availability Zone**, vì AZ deployment là lựa chọn riêng.

### 3.2. Tầng shared storage

**Shared storage** chứa data files, redo logs và dữ liệu bền vững của cluster. Compute nodes truy cập cùng dữ liệu logic, không cần nhân đủ một bản database theo từng node đọc. Enterprise Cluster Edition có PolarStore với lưu trữ phân tán và mạng hiệu năng cao; Standard Edition có tùy chọn ESSD/cloud disk hoặc PolarStore theo điều kiện sản phẩm.

**Một copy logic không có nghĩa chỉ tồn tại đúng một bản vật lý.** Distributed storage có replica để bảo vệ trước lỗi thiết bị; khi bật HA đa AZ có thể tồn tại cả bản hot standby ở secondary zone. Tránh dùng phát biểu “không replication” để suy ra không có durability hoặc RO đọc ngay lập tức.

### 3.3. PolarProxy

**PolarProxy** nằm giữa ứng dụng và database compute nodes. Tùy endpoint/settings, proxy hỗ trợ:

- Định tuyến đọc/ghi và cân bằng tải giữa read-only nodes.
- Connection pooling ở session/transaction level.
- Consistency coordination: eventual, session, global theo chế độ/phiên bản.
- Bảo vệ quá tải và các tính năng proxy được edition hỗ trợ.
- Duy trì endpoint logic khi primary failover; kết nối đang mở vẫn có thể bị ngắt.

**Proxy không phải cache SQL và không giúp một câu query thiếu index tự trở nên nhanh.** Primary write contention, lock và RDS/network capacity vẫn là giới hạn nghiệp vụ.

### 3.4. Sự khác nhau giữa read scaling và write scaling

```text
Read QPS tăng:
  -> tối ưu index/query
  -> kiểm tra RO utilization/lag
  -> thêm read-only node (scale-out)
  -> PolarProxy phân bổ SELECT theo endpoint và consistency

Write TPS tăng:
  -> đo transaction/lock/redo, index/write amplification
  -> tối ưu schema, batch và truy vấn
  -> tăng cấu hình primary/cluster hoặc dùng serverless phù hợp
  -> cân nhắc kiến trúc sharding/multi-master chỉ khi có yêu cầu
```

Thêm RO **không biến một primary thành nhiều writers**. Multi-master là sản phẩm/edition và bài toán chuyên biệt; phải xác minh mô hình phân vùng dữ liệu, routing và compatibility riêng, không thêm RO rồi kết luận có multi-writer.

## 4. Chọn edition và mô hình cluster theo workload

| Mô hình | Ý nghĩa | Tình huống phù hợp | Điểm phải kiểm tra |
| --- | --- | --- | --- |
| **Standard Edition, một node** | Compute/storage tách lớp theo thiết kế Standard nhưng chỉ một compute node | Dev/test, hệ thống nhỏ nhạy chi phí | Một node có giới hạn HA; proxy không tự tạo failover node thứ hai |
| **Standard Edition, nhiều node** | Primary + read-only nodes, storage lựa chọn theo edition | Workload nhỏ–trung bình cần read scale | Giới hạn node, storage ESSD/PolarStore, HA features |
| **Enterprise Cluster Edition** | Primary + RO nodes trên shared PolarStore, PolarProxy | Production OLTP có tải đọc lớn, HA và throughput | Số RO, hot standby/AZ, storage class và giá |
| **Enterprise Multi-master** | Nhiều writer theo tính năng chuyên dụng | Workload có yêu cầu phân vùng hoặc nhiều điểm ghi | Không mặc định thay primary/RO; cần hiểu phạm vi transaction và giới hạn |
| **PolarDB Serverless** | Co giãn CPU/memory tính bằng PCU và số RO trong giới hạn | Tải biến động, môi trường theo mùa, workload thay đổi | PCU min/max, latency scaling, QoS, engine/Region support |
| **GDN (Global Database Network)** | Nối primary cluster với secondary clusters liên Region | Regional DR, local reads, geo-distribution | Cross-region lag, latency ghi, failover plan và phí |

**Quyết định khởi đầu:** hệ thống Orders hoạt động 24/7 với nhiều microservice, cần SLA và đọc/ghi tách tải, hãy khảo sát **Enterprise Cluster Edition với một primary và tối thiểu một read-only node**, chọn HA mode theo RPO/RTO. Nếu workload nhỏ ổn định, so sánh cả RDS MySQL và Standard Edition; nếu tải tăng giảm mạnh, benchmark Serverless.

### 4.1. Quy mô node không phải quy mô database

Một cluster có hai compute nodes không tự gấp đôi sức ghi. Compute node count ảnh hưởng read capacity/HA, còn storage usage phát sinh từ data pages, indexes, binlogs/redo/temporary files theo engine và edition. Hãy đo **read/write mix, p95 latency, CPU, active connections, IOPS và replication lag** trước khi mua node bổ sung.

### 4.2. Serverless: PCU không phải vCPU cố định

PolarDB Serverless cho phép cấu hình khoảng **PolarDB Capacity Unit (PCU)** tối thiểu/tối đa cho mỗi node, số RO nodes tối thiểu/tối đa và logic co giãn compute theo tải. Bản Serverless cluster theo tài liệu tạo mới tháng 10/2026 không hỗ trợ engine MySQL 5.6; availability GPU, CPU architecture và tính năng khác phụ thuộc edition.

Đừng giả định mọi fixed-spec cluster đều có cùng chính sách autoscaling. Theo tài liệu 2026, **auto scaling truyền thống** ở một số đường sản phẩm chủ yếu áp cho MySQL 5.6, trong khi các engine đời mới có chế độ **Serverless** hoặc **serverless cho fixed-spec clusters**. Các tính năng từ Database Autonomy Service (DAS) có điều kiện riêng, không nên trộn với autoscaling PCU.

## 5. Endpoint kết nối: primary, cluster và custom/read-only

Một ứng dụng không nên hardcode IP của một compute node. Sử dụng **hostname endpoint do PolarDB Console cấp**, thường qua private network trong VPC; mỗi endpoint có host và port (MySQL thường dùng `3306`).

| Endpoint | Chức năng | Khi nào dùng | Cạm bẫy |
| --- | --- | --- | --- |
| **Primary endpoint** | Kết nối primary node, xử lý đọc/ghi | Giao dịch cần route chắc chắn tới writer, migration/DBA | Đọc dồn vào primary; scaling RO không giảm tải |
| **Cluster endpoint — Read/Write** | Qua PolarProxy tự chia SQL writes/reads theo policy | **Đường kết nối mặc định hợp lý** cho API/OLTP | Read-after-write phụ thuộc consistency và session/transaction |
| **Custom cluster endpoint** | Chọn subset node, routing/consistency/pooling riêng | Tách reporting reads, BI, batch khỏi API | Bỏ sót RO nodes, config không phù hợp khiến lệch tải |
| **Read-only cluster endpoint** | Chỉ đưa query đến read-only nodes được cấu hình | Dashboard/reporting có thể chấp nhận lag | Không gửi DML/transactions cần write; không có primary fallback theo mode |

Theo tài liệu kết nối, **read-only endpoint chỉ chứa RO nodes**, không hỗ trợ endpoint read-only chỉ có primary. Cluster endpoint có thể có chế độ read/write hoặc read-only; hãy xem **Network and Endpoints** trong Console thay vì suy luận từ tên DNS.

### 5.1. Kiến trúc ví dụ: một API, hai nhóm workload

```text
Orders API (insert/update order, checkout)
  |
  +-- DB_CLUSTER_RW_HOST (PolarProxy read/write + session consistency)
  |      -> primary: writes/transactions
  |      -> RO A/B: eligible reads
  |
Reporting Job (nhiều truy vấn nặng, SLA khác)
  |
  +-- DB_REPORT_RO_HOST (custom read-only endpoint)
         -> RO B hoặc RO chuyên dụng
```

Phải cấu hình đúng **cluster endpoint scope và node list**; không có bảo đảm report read không làm ảnh hưởng API nếu vẫn dùng chung storage/IO/compute. Với báo cáo analytical nặng, cần xem index/IMCI hoặc hệ phân tích phù hợp thay vì chỉ mua RO.

### 5.2. Transaction và routing

Trong chế độ split, các lệnh **DML** (`INSERT`, `UPDATE`, `DELETE`), `SELECT ... FOR UPDATE` và các câu trong transaction thường được định tuyến đến primary theo quy tắc PolarProxy. Đừng mở một transaction rồi cố gắng ép một `SELECT` tới read-only node bằng hint để tối ưu nếu không hiểu semantics/engine.

Với một yêu cầu checkout gồm `INSERT order` và `UPDATE stock`, giữ cùng transaction trên writer. Việc tách SQL của **một transaction nghiệp vụ** sang nhiều connection/read-only nodes có thể làm mất ACID/consistency.

## 6. Read/write splitting và ba mức consistency thường dùng

### 6.1. Vì sao shared storage vẫn có độ trễ đọc?

Mặc dù compute nodes chia sẻ một bản dữ liệu logic, các RO nodes vẫn cần đồng bộ **redo/metadata và trạng thái replay**, có thể chậm hơn primary. Một `SELECT` ngay sau `INSERT` có thể nhìn thấy dữ liệu cũ nếu proxy định tuyến tới RO chưa bắt kịp.

```text
T0: Session A INSERT order=1001 -> primary COMMIT
T1: Session B SELECT order=1001 -> RO A chưa replay xong
T2: Session B thấy "not found"
T3: RO A bắt kịp -> SELECT mới nhìn thấy order
```

### 6.2. Bảng chọn consistency

| Mức | Cam kết và cơ chế | Phù hợp | Trade-off |
| --- | --- | --- | --- |
| **Eventual consistency** | RO phục vụ đọc không cần chờ trạng thái mới nhất; sau một thời gian sẽ theo kịp | Catalog công khai, dashboard chấp nhận trễ | Có thể đọc stale cả sau khi vừa ghi |
| **Session consistency** | Read-your-writes trong cùng session/connection khi dùng endpoint phù hợp | Phần lớn API OLTP | Cross-session chưa chắc thấy bản mới ngay |
| **Global consistency** | Đảm bảo dữ liệu mới nhất giữa sessions theo cơ chế proxy/replay | Quy trình cần cross-session read freshness | Có thể tăng chờ/áp lực primary |
| **Global consistency — high-performance mode** | Chế độ tối ưu do kernel hỗ trợ ở một số MySQL versions | Yêu cầu strong consistency với version/Region hỗ trợ | Phải kiểm tra version, semantics và benchmark |

Theo tài liệu PolarDB tháng 06/2026, **Session consistency** là lựa chọn khởi đầu phù hợp đa số trường hợp. Mức cao hơn không miễn phí về latency/CPU và có yêu cầu version. **Không bật Global trên mọi endpoint chỉ vì tên nghe an toàn hơn**: phải chứng minh có yêu cầu cross-session và đo chi phí hiệu năng.

### 6.3. Session consistency và connection pooling

Ví dụ request HTTP tạo đơn bằng DB connection X, rồi request HTTP khác đọc đơn qua DB connection Y từ application pool. **Đó là hai database sessions**; `session consistency` không cam kết rằng Y nhìn thấy ngay ghi của X. Khi endpoint/driver thay session, cần global consistency, force writer cho truy vấn quan trọng hoặc thiết kế response/API để không phụ thuộc đọc ngay.

Với truy vấn cần đặc biệt chính xác, tài liệu PolarDB có SQL hint `/* FORCE_MASTER */` để định tuyến về primary qua proxy. Hints là **công cụ có phạm vi**, không phải lý do bỏ consistency policy hoặc chuyển toàn bộ report queries sang writer.

```sql
-- Ví dụ read theo đơn hàng ngay sau một workflow ghi ở session khác.
/* FORCE_MASTER */ SELECT status, total_amount
FROM orders WHERE id = 1001;
```

Kiểm tra cú pháp hint và SQL driver của version PolarDB thật; trước Production cần kiểm thử execution plan, transaction và proxy mode.

## 7. Connection pooling: ứng dụng và PolarProxy là hai tầng khác nhau

Một ACK Deployment có 20 Pods, mỗi Pod mở pool 30 connections có thể tạo **600 client connections** tới database. Nếu proxy mở connection backend theo mỗi node/route, số session bên trong có thể cao hơn dự kiến và ảnh hưởng `max_connections`, memory hoặc thread contention.

PolarProxy có hai hình thức pooling:

| Kiểu | Khi nên cân nhắc | Hạn chế quan trọng |
| --- | --- | --- |
| **Không bật pool proxy** | Ứng dụng đã có pool bền vững với vài connections/Pod | Scale các app pools cần giới hạn tổng |
| **Session-level pool** | Nhiều connections ngắn, tiết kiệm handshake | Giảm tạo kết nối, **không** giảm concurrency hoạt động; idle backend connection vẫn chiếm slot |
| **Transaction-level pool** | Nhiều client connections đến serverless/PHP/lambda nhưng transaction ngắn | Session state, prepared statements, temporary tables, user variables có thể pin connection, giảm hiệu quả multiplex |

**Khuyến nghị:** nếu Spring Boot dùng HikariCP hoặc một app pool khác, mặc định khảo sát **không bật proxy pooling** rồi đo thực nghiệm. Tài liệu PolarDB tháng 07/2026 nêu proxy pool độc lập với app pool; không bật cả hai kiểu một cách thiếu kiểm chứng.

### 7.1. Công thức capacity ban đầu

```text
upper_bound_client_connections
  = replica_count × maximum_pool_size_per_replica
  + connections của admin/jobs/BI

20 Pods × 15 connection / Pod = 300 app connections
```

Đây là trần cấu hình, không phải số active queries. Khi Autoscaling tăng Pods, trần này tăng theo. Hãy đảm bảo database, proxy, network và query latency chịu được tình huống peak, đồng thời đặt connection timeout và circuit breaker; không để mọi Pod tái kết nối dồn dập sau failover.

## 8. Mẫu schema và giao dịch cho Orders

SQL dưới đây dùng MySQL 8-compatible syntax. Chỉ chạy trong database lab được phép.

```sql
CREATE DATABASE IF NOT EXISTS orders_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

USE orders_lab;

CREATE TABLE orders (
  id BIGINT NOT NULL PRIMARY KEY,
  customer_id BIGINT NOT NULL,
  status VARCHAR(24) NOT NULL,
  total_amount DECIMAL(18,2) NOT NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  updated_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
    ON UPDATE CURRENT_TIMESTAMP(6),
  KEY idx_customer_created (customer_id, created_at),
  KEY idx_status_created (status, created_at)
) ENGINE=InnoDB;

CREATE TABLE order_items (
  order_id BIGINT NOT NULL,
  line_no INT NOT NULL,
  sku_id BIGINT NOT NULL,
  quantity INT NOT NULL,
  unit_price DECIMAL(18,2) NOT NULL,
  PRIMARY KEY(order_id, line_no),
  KEY idx_sku_id(sku_id),
  CONSTRAINT fk_order_items_order
    FOREIGN KEY (order_id) REFERENCES orders(id)
) ENGINE=InnoDB;
```

### 8.1. Giao dịch tạo order

```sql
START TRANSACTION;

INSERT INTO orders (id, customer_id, status, total_amount)
VALUES (1001, 88, 'CREATED', 150000.00);

INSERT INTO order_items (order_id, line_no, sku_id, quantity, unit_price)
VALUES (1001, 1, 5001, 2, 75000.00);

COMMIT;

-- Dùng đúng session hoặc chỉ đọc từ writer khi cần tức thời.
SELECT id, status, total_amount FROM orders WHERE id=1001;
```

Nếu lỗi xảy ra giữa hai câu `INSERT` mà transaction `ROLLBACK`, không được tạo order rỗng còn items thiếu. Nếu client mất kết nối sau `COMMIT`, **không thể suy ra transaction thất bại**; ứng dụng phải có `orderId`/request idempotency key và kiểm tra trạng thái trước khi retry, tránh tạo đơn trùng. Failover database không thay thế retry logic an toàn của ứng dụng.

### 8.2. Query nặng và index

```sql
EXPLAIN
SELECT customer_id, COUNT(*) AS count_orders, SUM(total_amount) AS total
FROM orders
WHERE status = 'PAID'
  AND created_at >= '2026-11-01'
  AND created_at < '2026-12-01'
GROUP BY customer_id;
```

Kiểm tra `EXPLAIN`, cardinality/index, rows examined, scan và memory; không dựa vào RO scale-out để chữa query full scan trên hàng trăm triệu dòng. Báo cáo nặng có thể phù hợp chạy qua **custom read-only endpoint**, tính năng IMCI hoặc hệ OLAP riêng tùy nhu cầu consistency và latency.

## 9. VPC, IP whitelist, TLS và tài khoản database

```text
VPC orders-prod: 10.42.0.0/16
   |
   +-- ACK/ECS app subnet A: 10.42.0.0/24
   +-- ACK/ECS app subnet B: 10.42.1.0/24
   |
   +-- PolarDB private cluster endpoint: 3306
            |
            +-- DB app user (DML phù hợp)
            +-- read-only report user
            +-- restricted migration/admin user
```

**Địa chỉ trên là ví dụ**, không phải VPC/bucket/endpoint có thật. Ưu tiên dùng **private endpoint** khi ECS/ACK và PolarDB cùng VPC hoặc có network path được hỗ trợ; không yêu cầu IP public nếu ứng dụng ở trong cloud.

### 9.1. Bốn lớp quyền cần đồng thời đúng

| Lớp | Cần cấu hình | Lỗi phổ biến |
| --- | --- | --- |
| Networking | VPC/vSwitch, route, DNS và port 3306 | Pod không phân giải endpoint hoặc không có đường đi |
| Whitelist của PolarDB | Client IP/CIDR hoặc SG được cho phép | Network thông nhưng database từ chối nguồn IP |
| DB Account / GRANT | App user, report user, quyền theo schema | `Access denied for user`, thiếu SELECT/INSERT |
| Encryption / credential | TLS/SSL certificate, secret lifecycle, KMS/TDE theo nhu cầu | Password nhúng code, cert hết hạn, dữ liệu truyền không mã hóa |

**RAM** kiểm soát ai được tạo/xóa cluster, đổi whitelist/endpoint/backup qua Alibaba Cloud APIs; **MySQL account** kiểm soát ai được thực thi SQL trong database. Một RAM Role có quyền xem PolarDB Console **không tự có quyền SELECT trong MySQL**.

### 9.2. Quy trình cấu hình an toàn

1. Tạo PolarDB cluster trong Region/VPC phù hợp, chọn private network.
2. Từ ACK/ECS, xác định IP nguồn thực tế của connection (với Terway/VPC NAT cần kiểm chứng).
3. Tạo whitelist group giới hạn client IP/subnet hoặc security group đúng; **không dùng `0.0.0.0/0` cho Production**.
4. Tạo database account ít quyền cho ứng dụng, tách account migration/admin khỏi runtime.
5. Bật và kiểm tra SSL/TLS theo endpoint và policy; test CA verification và certificate rotation.
6. Lưu DB credentials trong secrets manager/Kubernetes Secret được mã hóa/quyền RBAC phù hợp; không commit YAML secret literal vào Git.
7. Kiểm tra audit, slow SQL, backup và alert trước khi mở traffic.

### 9.3. Lệnh kết nối thử từ bastion/ECS lab

```bash
# HOSTNAME do PolarDB Console cung cấp, không đoán IP.
# Không điền password thật trong tham số dòng lệnh.
mysql --host="REPLACE_WITH_PRIVATE_CLUSTER_ENDPOINT" \
      --port=3306 --user="orders_app" --password \
      --database="orders_lab"
```

Client sẽ hỏi password tương tác. Nếu tổ chức bật SSL bắt buộc, cần thêm `--ssl-mode=VERIFY_IDENTITY` và CA phù hợp với phiên bản MySQL client/PolarDB; đừng dùng TLS `DISABLED` chỉ để “đăng nhập cho được”. Không chạy MySQL client qua Internet public khi VPC connection đã đáp ứng nhu cầu.

## 10. Triển khai PolarDB for MySQL trên Console: từng quyết định và tác động

Tạo cluster phải dựa vào **workload và failure domain**, không chỉ chọn cấu hình rẻ nhất ở trang mua. Các tên mục Console có thể thay đổi, nhưng quy trình về mặt thiết kế như sau.

### 10.1. Bước 1 — Khảo sát workload và yêu cầu SLO

Trước khi tạo cluster, đo hoặc ước tính:

| Câu hỏi | Ví dụ Orders | Tác động |
| --- | --- | --- |
| Engine/version | MySQL 8.0-compatible | Giới hạn SQL, drivers, edition và migration |
| Tổng dữ liệu hiện tại | 250 GiB, tăng 20 GiB/tháng | Loại storage và backup retention |
| Read/write mix | 80% `SELECT`, 20% DML | Cân nhắc RO nodes, PolarProxy |
| Kết nối cực đại | 300 app connections | Proxy/app pool và số compute nodes |
| SLO p95 | API đọc đơn dưới ngưỡng nội bộ | Kiểm thử session consistency và cache |
| HA | Chịu được mất một node, cân nhắc mất AZ | RO failover, hot standby và placement |
| RPO/RTO | Do nghiệp vụ phê duyệt | Backup/PITR, GDN, restore drills |
| Ngân sách | Có budget và cảnh báo | Compute, storage, backup, DAS, network |

Số liệu trong bảng là giả định, **không phải mức cam kết PolarDB**. Đừng lấy claim marketing “scale theo giây” làm SLO ứng dụng nếu chưa đo thời gian warm-up connection, transaction backlog và query latency.

### 10.2. Bước 2 — Chọn engine, edition, billing và Region

Trong **PolarDB Console → Clusters → Create Cluster**, chọn **PolarDB for MySQL**, engine version, **Standard hoặc Enterprise/Cluster Edition**, billing **Subscription/Pay-as-you-go/Serverless** theo lựa chọn đang được hỗ trợ. Chọn Region gần ECS/ACK và dịch vụ phụ thuộc, xét dịch vụ HA/GDN và yêu cầu đặt dữ liệu.

**Không chọn Serverless chỉ vì job batch có tải đột biến**: cần đánh giá cả độ trễ scale-in/scale-out, mức PCU tối thiểu, trạng thái warm-up và độ nhạy cảm của workload với cold paths. Với workload 24/7, fixed spec có thể tiết kiệm hơn nếu utilization cao.

### 10.3. Bước 3 — Chọn topology node và HA mode

Với môi trường lab ngân sách nhỏ, chọn cấu hình được Console cung cấp và ghi rõ đó không phải Production HA. Với Production, ưu tiên có ít nhất **một RO node để node-level failover** và cân nhắc **dual-zone hot standby** hoặc chế độ HA nhiều AZ theo nhu cầu DR.

Phải xác định liệu chế độ mua có **compute standby trong secondary zone** hay chỉ hot standby storage. Hai lựa chọn đó khác nhau về thời gian phục hồi/capacity và chi phí. Hệ thống chỉ có RO trong một AZ không đồng nghĩa sẽ tự đứng dậy nhanh khi **toàn bộ AZ** mất.

### 10.4. Bước 4 — Network và account

Chọn VPC/vSwitch phù hợp, IP whitelist hoặc security group giới hạn, tạo database account riêng cho runtime. Dùng **private cluster endpoint** trong ACK/ECS khi có thể. Bật SSL/TLS và xác minh cấu hình certificate trên endpoint thực tế.

### 10.5. Bước 5 — Khởi tạo schema, backup và quan sát

Tạo database/schema bằng migration tool (Flyway/Liquibase hoặc quy trình DDL được tổ chức sử dụng), chọn backup retention, bật slow SQL/metrics/alerting, lập bộ lệnh kết nối và benchmark. Sau đó mới trỏ traffic ứng dụng vào endpoint.

## 11. High availability: failover node khác failover AZ

### 11.1. Failover primary trong cùng cụm

Khi primary compute node lỗi, PolarDB có thể chọn một read-only node phù hợp để trở thành primary. Endpoint logic tiếp tục được dùng, nhưng các **connections và transactions đang mở có thể bị ngắt** trong thời gian chuyển đổi.

Theo tài liệu PolarDB for MySQL cập nhật **15/09/2026**, failover có thể gây ngắt kết nối khoảng **20–30 giây** khi không bật hot standby read-only node, hoặc **5–10 giây** khi bật theo điều kiện sản phẩm. Trong trường hợp cực đoan, khoảng gián đoạn có thể tăng tới vài phút. Đây là **thông tin sản phẩm để lập kế hoạch**, không phải RTO mà mọi ứng dụng đều đạt được.

```mermaid
sequenceDiagram
    participant App as Orders API
    participant Proxy as PolarProxy endpoint
    participant P as Primary A
    participant R as Read-only B
    App->>Proxy: BEGIN; UPDATE orders...
    Proxy->>P: Giao dịch ghi
    Note over P: Primary gặp lỗi
    P--xProxy: Connection mất
    Proxy-->>App: Error / disconnect
    Note over Proxy,R: Chọn primary mới theo cơ chế PolarDB
    App->>App: Reconnect + xác minh kết quả transaction cũ
    App->>Proxy: Retry an toàn bằng request idempotency key
    Proxy->>R: R đã trở thành Primary mới
    R-->>App: Kết quả nghiệp vụ đã đối soát
```

**Điểm cốt lõi:** Khi TCP connection mất giữa `COMMIT`, ứng dụng **không chắc** transaction đã commit hay rollback. Không retry blindly một lệnh thanh toán hoặc `INSERT` với ID mới. Hãy dùng business key duy nhất, transaction idempotency/outbox, kiểm tra kết quả trước khi thực hiện lại.

### 11.2. Topology một AZ, hai AZ, ba AZ

| HA mode | Compute và storage | Phù hợp | Rủi ro/cost |
| --- | --- | --- | --- |
| **Single-AZ** | Compute và storage chính trong primary zone, không hot standby storage secondary AZ | Lab, dev/test hoặc workload chấp nhận AZ outage | Khi toàn AZ lỗi, phục hồi lâu hơn |
| **Dual-AZ hot standby storage** | Compute chính ở primary AZ, bản storage dự phòng ở secondary AZ | Production phổ biến cần dự phòng data center | Có phí storage replica; khi chuyển AZ có thể mất thời gian cấp compute |
| **Dual-AZ storage + compute standby** | Storage dự phòng và compute standby ở AZ thứ hai | Production yêu cầu capacity sau failover | Compute standby và storage tăng phí |
| **Three-AZ với logger node** | Cơ chế đồng bộ/replication giữa ba AZ theo sản phẩm | Tải giao dịch critical, yêu cầu HA/consistency cao | Region hỗ trợ hạn chế, cần kiểm chứng SLA và giá |

Theo tài liệu HA tháng **08/2026**, không phải Region nào cũng hỗ trợ mọi mode. Có thể chuyển đổi một số HA mode nhưng **không phải mọi hướng đều hỗ trợ**; chế độ ba AZ có giới hạn chuyển đổi đặc biệt. Cần chốt trước khi purchase hoặc thay kiến trúc.

### 11.3. Phân biệt lỗi node và lỗi AZ

```text
Node A (primary) lỗi, AZ vẫn khỏe:
  -> RO B đủ điều kiện trong cụm được promote, endpoint còn nhưng connection reset

AZ A mất toàn bộ:
  -> nếu không có secondary AZ/hot standby, cluster khó phục vụ từ AZ khác
  -> nếu dual-/three-AZ đúng mode, có thể failover theo cấu hình
  -> ứng dụng phải có capacity, route, DNS và kết nối dự phòng
```

**Không tự áp số liệu failover primary node cho mất AZ.** RTO/RPO ở cấp AZ phụ thuộc hot standby mode, replication mode, network và sự cố. Nếu có cross-zone automatic switchover, phải kiểm tra feature đã bật và làm rehearsal trong phạm vi được phép.

## 12. Global Database Network (GDN): mở rộng DR sang Region khác

**Global Database Network** kết nối một **primary cluster** với các **secondary clusters** ở Region khác theo cấu hình được hỗ trợ. Mỗi secondary có thể phục vụ local reads; writes thường được forward về primary cluster qua mạng liên Region. Replication thường mang tính **bất đồng bộ**, nên secondary có thể có độ trễ và không nên coi mọi Region đều có kết quả tức thời.

```mermaid
flowchart LR
    UA["App Region A"] --> EA["Cluster endpoint A"]
    UB["App Region B"] --> EB["Cluster endpoint B"]
    EA --> PA["GDN Primary Cluster, Region A\nRead + Write"]
    EB --> RB["GDN Secondary Cluster, Region B\nLocal Reads"]
    RB -. "Cross-region replication" .-> PA
    EB -->|"Writes forwarded to primary"| PA
```

**Ghi chú sơ đồ:** Mũi tên replication logic là từ **primary → secondary**; luồng ghi từ secondary endpoint **được chuyển về primary**, không phải hai clusters tùy ý tự ghi độc lập. Chi tiết traffic nội bộ/proxy khác theo version và GDN edition.

### 12.1. Khi nào cần GDN?

- Ứng dụng có người dùng ở nhiều Region, mong giảm độ trễ đọc bằng local secondary.
- Nhu cầu **regional disaster recovery** và điều phối primary switchover có kiểm soát.
- Chính sách tổ chức yêu cầu bản sao dữ liệu ở vị trí thứ hai theo khả năng và quy định được chấp thuận.

### 12.2. Khi nào GDN không giải quyết bài toán?

- **Không biến mọi Region thành multi-writer**: writes forwarded về primary có RTT liên Region.
- **Không thay backup bất biến**: lỗi `DELETE FROM orders` ở primary có thể được replicate.
- **Không bảo đảm zero data loss trên mọi kịch bản**: async replication có lag, cần RPO được phê duyệt.
- **Không tự xử lý API/network failover của ứng dụng**: có thể cần global domain, routing/circuit breaker và runbook.

Tài liệu tháng 10/2026 nêu GDN MySQL có điều kiện **Enterprise Cluster Edition**, engine/minor version, RO nodes và danh sách Region hỗ trợ; một số giới hạn như restore database/table trong GDN có ràng buộc. **Đừng tạo GDN chỉ bằng cách nối hai bất kỳ PolarDB Standard clusters** rồi giả định tương thích.

### 12.3. Runbook chuyển Region

1. Theo dõi lag, kích thước dữ liệu và trạng thái primary/secondary.
2. Trước switchover có chủ đích, hạn chế writes và chờ replication bắt kịp theo quy trình sản phẩm.
3. Đảm bảo security/network và app endpoints của Region đích có thể nhận traffic.
4. Thực hiện switchover bằng **GDN Console/API**, không đổi database thành multi-writer thủ công.
5. Kiểm tra DNS/global endpoint, connection reset, business idempotency và missing writes.
6. Đối soát dữ liệu, cập nhật trạng thái và thử phương án trở về sau khi hệ thống ổn định.

## 13. Scale cluster: read-only nodes, tăng cấu hình, Serverless và tối ưu truy vấn

### 13.1. Scale read bằng RO nodes

Khi RO CPU/active queries cao, thêm read-only node qua PolarDB Console theo quota/edition. PolarProxy có thể phân bổ các truy vấn đọc đủ điều kiện tới node mới nếu endpoint chọn node đó. Đánh giá:

- **Node count và specs**, trước/sau theo metric per node.
- Consistency policy: global consistency hoặc transaction load có thể ép nhiều reads về primary.
- Connection distribution: proxy/client pool có thể làm traffic không đều.
- Long-running queries, full scans, hot rows và lock contention vẫn có thể giới hạn.
- Cost: thêm RO node tăng phí compute, không nhất thiết tăng dung lượng data copy ở Enterprise shared storage.

### 13.2. Scale write không chỉ bằng thêm RO

Khi primary CPU cao do `INSERT/UPDATE`, xem slow SQL, index write amplification, transaction length, locks/deadlocks, batch size và connections. Có thể tăng cấu hình compute nodes hoặc chuyển lên tier cao hơn; Serverless/fixed-spec dynamic adjustment có giới hạn theo edition. Chỉ khảo sát multi-master/sharding khi workload có yêu cầu write scale vượt một primary và đội có năng lực vận hành logic phân vùng.

### 13.3. Serverless cần đặt min/max hợp lý

Ví dụ cấu hình giả định:

```text
Workload: Checkout API + nightly reports
Primary PCU range:  2 .. 16   (chỉ minh họa, kiểm tra console)
RO node count:      1 .. 3    (tùy edition và quota)
Scale trigger:      do nền tảng quyết định theo CPU/workload
Observation:        p95 checkout, CPU/PCU, slow SQL, cost, lag
```

Đừng gán các giá trị này là cấu hình universal. Serverless có giới hạn PCU step, billing, node scaling và minimum capacity theo engine/Region; doanh nghiệp cần load test spike và đo p95 trước/sau scale.

### 13.4. Những cách scale không đòi thêm node

| Vấn đề | Hướng xử lý trước |
| --- | --- |
| Query full scan | Tạo index theo selectivity và kế hoạch truy vấn |
| Giao dịch khóa bảng/hàng lâu | Giảm transaction duration, thiết kế concurrency |
| Nhiều connections idle | Giảm app pool, xem proxy pooling theo profile |
| Report query lớn | Custom read-only endpoint/IMCI/OLAP |
| Bảng chứa lịch sử vô hạn | Partition/archive/OSS phù hợp nghiệp vụ |
| Mất dữ liệu do cache stale | Sửa consistency và invalidation, không mua thêm RO |
| RDS connection burst khi ACK scale-out | Backpressure, pool limit và health probes |

## 14. Backup, PITR và restore: shared storage không thay backup

Storage replicated cung cấp durability và HA ở lớp hạ tầng, nhưng **người dùng vẫn có thể xóa bảng hoặc ghi sai giá trị trên mọi node**. Cần backup và kế hoạch phục hồi độc lập khỏi node failover.

Theo tài liệu PolarDB for MySQL cập nhật **12/10/2026**:

- **Data backup** là snapshot dữ liệu cluster tại một thời điểm.
- **Physical log backup** ghi thay đổi tăng dần sau snapshot.
- Tổ hợp backup + redo/log trong thời hạn lưu giữ cho phép **Point-in-Time Recovery (PITR)**.
- Có các workflow khôi phục **toàn cluster**, **database/table** theo edition/version với tác động khác nhau; kiểm tra thật trước khi chọn.
- Chi phí backup files có thể phát sinh khi vượt mức miễn phí/retention hoặc tính năng đặc biệt; backup có thể được giữ trong recycle bin sau khi giải phóng cluster theo lựa chọn.

### 14.1. Phân biệt các kiểu khôi phục

| Tình huống | Phương án | Chú ý |
| --- | --- | --- |
| Cluster bị lỗi hoặc cần trở về thời điểm T | Cluster PITR/restore từ backup set theo sản phẩm | Có thể tạo cluster mới hoặc khôi phục current theo workflow cụ thể, kiểm tra endpoint |
| Một bảng `orders` bị xóa nhầm | Database/table restore tới T trước sự cố | Không ghi đè mọi bảng nếu chỉ một bảng lỗi |
| Dữ liệu một hàng bị cập nhật sai | Restore bảng vào tên tạm, đối chiếu và merge theo nghiệp vụ | Không khôi phục toàn DB nếu có giao dịch hợp lệ mới |
| Sự cố AZ | HA failover nếu topology hỗ trợ | Failover không sửa thao tác `DELETE` sai |
| Sự cố cả Region | GDN/DR + backup độc lập | Lag/RPO và thủ tục chuyển traffic |

**Cẩn trọng:** khi restore database/table, có thể cần tạo node tạm, thời gian và chi phí phụ trợ; khi dùng GDN, một số phương thức restore database/table **không hỗ trợ trực tiếp**. Đừng lập runbook mà chưa đọc limitation của cluster thật.

### 14.2. RPO và RTO

```text
RPO = lượng dữ liệu tối đa được phép mất (thời gian)
RTO = thời gian tối đa chấp nhận từ lúc lỗi đến khi phục vụ lại

Ví dụ yêu cầu nghiệp vụ:
  RPO <= 5 phút
  RTO <= 30 phút
```

Đây là **yêu cầu mẫu**, không phải SLA PolarDB. Cần đối chiếu backup log retention, replication lag, failover mode, thời gian restore test và thủ tục cutover để chứng minh có thể đạt. Tăng backup frequency mà không test restore chưa đảm bảo RTO.

### 14.3. Diễn tập PITR trong lab

1. Tạo bảng test và ghi dữ liệu, ghi lại thời điểm T0.
2. Gây thay đổi sai có kiểm soát ở T1 (chỉ bảng lab), xác minh query nhìn thấy dữ liệu sai.
3. Dùng Console **Backup and Restoration** để chọn snapshot/log timestamp trước T1 theo chế độ hỗ trợ.
4. Khôi phục vào môi trường/bảng tạm khi có thể, so checksum/row count và dữ liệu.
5. Chọn cách đưa dữ liệu hợp lệ trở lại mà không làm mất giao dịch khác sau T0.
6. Ghi RTO thực đo, kết quả, chi phí snapshot/restore và quyền thực hiện.

Không dùng `DROP DATABASE` trên Production làm bài test. Trước khi phục hồi toàn cluster, cần người duyệt và kế hoạch rollback SQL/ứng dụng.

## 15. Migration từ RDS MySQL hoặc MySQL tự quản lên PolarDB

Alibaba Cloud hỗ trợ đường **RDS MySQL → PolarDB MySQL** qua tính năng upgrade/migration và **Data Transmission Service (DTS)** cho schema/full/incremental synchronization theo cấu hình.

```mermaid
flowchart LR
    SRC["RDS MySQL / self-managed MySQL"] -->|"Schema + full sync"| DTS["DTS migration task"]
    SRC -->|"Incremental binlog/CDC"| DTS
    DTS --> DST["PolarDB for MySQL cluster"]
    TEST["App compatibility + data validation"] --> DST
    DST --> CUT{"Cutover approved?"}
    CUT -->|Có| APP["Orders API -> PolarDB endpoint"]
```

### 15.1. Những bước cần làm trước cutover

1. **Compatibility assessment:** MySQL version, collations, character set, storage engine, triggers, stored procedures, events, SQL mode, transaction isolation, `binlog`, JSON/DDL và driver.
2. **Chọn target topology:** Enterprise/Standard, compute, storage, AZ HA, VPC/whitelist và endpoint.
3. **Thiết lập DTS:** schema migration, full data migration, incremental sync theo phương án và hỗ trợ sản phẩm. Với on-prem, cấu hình network/VPN/Express Connect/CEN, source binlog và quyền account.
4. **Đo tác động:** full copy tiêu tốn I/O/CPU/network và có thể làm nguồn bị slow queries; giới hạn tốc độ DTS khi cần.
5. **Chạy song song và test:** so row counts, checksum, sample queries, transaction latency, write consistency, user grants và output nghiệp vụ.
6. **Cutover có phê duyệt:** dừng/giảm writes tại nguồn, đợi DTS lag về mức yêu cầu, điều chỉnh read/write roles và chuyển app endpoint.
7. **Giám sát sau chuyển:** errors, latency, deadlocks, 5xx, replication/migration status và data consistency. Chỉ đóng source sau rollback window đã thống nhất.

**Đừng thiết lập cả source và target cùng chấp nhận writes độc lập** trong lúc sync một chiều, vì dễ phát sinh split-brain và mất tính nhất quán. Sau cutover, rollback sang source cần reverse replication hoặc chiến lược đồng bộ dữ liệu mới, không chỉ đổi lại hostname.

### 15.2. Các rủi ro migration phổ biến

| Rủi ro | Biện pháp |
| --- | --- |
| DTS lag cao | Giới hạn tốc độ full copy, tăng capacity, giải quyết source slow SQL |
| Schema không tương thích | Thử DDL, collation và SQL mode trên Staging |
| Source có bảng không PK | Bổ sung PK khi hợp lý, kiểm tra CDC behavior |
| Cutover còn writes trên source | Freeze writes và xác minh final catch-up |
| Target endpoint chưa whitelist app | Kiểm tra connectivity/TLS trước go-live |
| Report dùng read-only endpoint gây stale read | Đặt consistency phù hợp và chạy bài test read-after-write |
| Rollback sau target đã nhận writes mới | Cần reverse sync/reconciliation, có quyết định RPO |

Tài liệu DTS tháng 09/2026 có cảnh báo về **foreign-key cascade/constraint checks** khi schema/full/incremental phases trong một số kiểu sync; cần kiểm tra đặc tính DTS job được sử dụng thay vì cam kết migration “zero downtime” tuyệt đối.

## 16. Monitoring và tối ưu hiệu năng: nhìn primary, RO và proxy riêng

Đo mỗi `CPU 30%` toàn cluster là chưa đủ. Cần biết primary có đang bị write lock, RO có bị CPU spike, proxy có overload và application pool có quá nhiều connections hay không. **PolarDB Console → Performance Monitoring** hiển thị thông tin theo cluster, **Database Proxy** và **compute node**; **Database Autonomy Service (DAS)** cung cấp slow SQL, Performance Insight và phân tích SQL theo quyền/tính năng hỗ trợ.

### 16.1. Nhóm metric quan trọng

| Thành phần | Metric/điểm đo | Dấu hiệu bất thường | Câu hỏi điều tra |
| --- | --- | --- | --- |
| Primary | CPU, active sessions, transactions/s, row locks/deadlocks | CPU cao, writes chậm, lock wait tăng | SQL nào khóa hàng? Có index write amplification? |
| Read-only nodes | CPU/QPS, latency, replay/replication lag | RO A 90% còn RO B 10% | Proxy endpoint có chọn cả hai? Connection distribution? |
| PolarProxy | Client/backend connections, throughput, routing | Connections tăng vọt, errors sau scale ACK | Pool config, node weights, consistency level? |
| Storage | Used bytes, IOPS, throughput, read/write latency | I/O bottleneck, temp files tăng | Index/scan, storage class/PL, query design? |
| SQL | Slow queries, rows examined, plan, p95/p99 | Scan nhiều, filesort/temp table | Có composite index? Cardinality thay đổi? |
| HA | Node state, failover events, endpoint changes | Kết nối reset, node role đổi | App có reconnect và idempotency? |
| Backup | Latest snapshot/log backup, retention, restore job | Backup gap hoặc PITR window ngắn | Có đáp ứng RPO và diễn tập restore? |
| Security | Failed login, whitelist/role changes, TLS expiry | Authentication errors | RAM/DB privileges, cert rotation? |
| Cost | Compute node-hours, storage byte-hours, backup/traffic | Budget tăng theo RO/HA | Node idle, retention/capacity, GDN fees? |

### 16.2. Lệnh SQL chẩn đoán

```sql
SELECT VERSION() AS mysql_compatible_version;
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW GLOBAL STATUS LIKE 'Questions';
SHOW GLOBAL STATUS LIKE 'Com_select';
SHOW GLOBAL STATUS LIKE 'Com_insert';
SHOW GLOBAL STATUS LIKE 'Innodb_row_lock%';
SHOW VARIABLES LIKE 'max_connections';
SHOW FULL PROCESSLIST;
```

Chỉ chạy bằng account có quyền quan sát. `SHOW FULL PROCESSLIST` có thể hiển thị SQL/tên người dùng nhạy cảm; hạn chế xuất log ra nơi công khai. Các biến engine có thể khác theo phiên bản, vì vậy cần đối chiếu Console metrics và tài liệu.

### 16.3. Quy trình tối ưu slow SQL

1. Xem top SQL templates theo **total execution time**, frequency, p95 và số hàng quét.
2. Chọn một template, chạy `EXPLAIN` trong môi trường an toàn; xác nhận index usage và join order.
3. Tối ưu query, composite index, pagination hoặc transaction scope; tránh đổi global parameter để che slow SQL.
4. Đo lại CPU/IO/latency trước–sau và ảnh hưởng tới writes do tạo index.
5. Mới cân nhắc thêm RO/tăng PCU hoặc chuyển storage performance tier nếu còn bottleneck.

Tài liệu Slow SQL tháng 09/2026 lưu ý log câu lệnh dài có thể bị cắt; với SQL lớn cần xem query digest và mã nguồn tương ứng.

## 17. Ứng dụng Spring Boot/ACK kết nối PolarDB an toàn

Mẫu Spring Boot sử dụng MySQL Connector/J và HikariCP. **Đây là cấu hình minh họa**, chưa có TLS truststore hoàn chỉnh và chưa được benchmark:

```yaml
spring:
  datasource:
    url: jdbc:mysql://${POLARDB_CLUSTER_RW_HOST}:3306/orders_lab?connectTimeout=5000&socketTimeout=15000
    username: ${POLARDB_APP_USERNAME}
    password: ${POLARDB_APP_PASSWORD}
    hikari:
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 5000
      validation-timeout: 3000
      max-lifetime: 1500000
  jpa:
    open-in-view: false
```

Đọc các biến từ runtime secret/config đã phê duyệt; không commit password vào Git. Bật **SSL/TLS và xác minh CA/hostname** theo MySQL Connector/J, phiên bản PolarDB và policy của tổ chức. URI ví dụ không tự bật xác minh chứng chỉ.

### 17.1. Tính tổng kết nối theo replicas

Nếu ACK có tối đa 25 replicas, `maximum-pool-size=12` thì mức trần ứng dụng khoảng **300 connections**, chưa kể admin/reporting/jobs. Tính theo **maxReplicas** của HPA chứ không chỉ số Pod hiện tại. Sau primary failover, nhiều Pod có thể reconnect cùng lúc; dùng backoff/jitter và connection readiness để tránh thundering herd.

### 17.2. Read-after-write qua nhiều HTTP requests

Request `POST /orders` có thể đến Pod A, request `GET /orders/1001` kế tiếp đến Pod B qua connection khác. Với **Session Consistency**, hai requests như vậy không nhất thiết là cùng database session.

- Nếu nghiệp vụ yêu cầu tức thời, dùng **Global Consistency** trên endpoint phù hợp hoặc route truy vấn tới writer.
- Nếu chấp nhận eventual consistency, công bố rõ trạng thái bất đồng bộ và cho client polling với deadline.
- Có thể trả ngay dữ liệu đã commit từ response POST thay vì gọi thêm một SELECT từ RO.
- Dùng order version/revision để phát hiện stale response nếu workflow phức tạp.

**Không dùng `sleep 100ms` cố định sau mỗi write** để chữa replica lag; tải và thời gian replay biến động.

### 17.3. Failover và retry giao dịch

```text
1. POST /orders mang orderId hoặc idempotencyKey cố định.
2. App BEGIN; INSERT với UNIQUE(orderId/idempotencyKey); COMMIT.
3. Nếu mất connection giữa COMMIT:
   - reconnect với backoff,
   - SELECT theo key nghiệp vụ xác nhận transaction trước đó,
   - đã có bản hợp lệ: trả kết quả cũ,
   - chưa có: retry có điều kiện với cùng key, không tạo ID mới.
4. Nếu có payment/email side effects: reconcile riêng, tránh gọi lặp.
```

Trong Spring, retry phải có transaction boundary phù hợp; không tái sử dụng JDBC Connection đã hỏng. Đừng retry toàn bộ transaction có side effect ngoài database nếu downstream không có idempotency.

### 17.4. Tách reporting

Với query phân tích dài, dùng **custom read-only endpoint** cho batch/reporting và pool riêng, query timeout, lịch chạy ngoài giờ cao điểm. Nếu report vẫn cạnh tranh storage IO, đánh giá IMCI, data warehouse hoặc precomputed aggregates thay vì chỉ thêm RO node.

## 18. Bảo mật: TLS, TDE, RAM và audit

### 18.1. SSL/TLS connection

Theo tài liệu PolarDB for MySQL cập nhật tháng 08/2026:

- Có giới hạn SSL theo **endpoint**; một cluster có thể chỉ hỗ trợ mã hóa cho **một endpoint tại một thời điểm** theo phiên bản.
- Certificate phải được gia hạn/rotate trước khi hết hạn; ứng dụng cập nhật CA/truststore đúng lịch.
- Bật/tắt TLS hoặc đổi certificate/endpoint có thể **restart cluster** và gây gián đoạn tạm thời.
- TLS có overhead, nhưng không được tắt verification chỉ vì muốn tối ưu latency.

### 18.2. Transparent Data Encryption (TDE)

**TDE** mã hóa data files khi lưu ở storage; **không thay TLS khi truyền dữ liệu**. Theo tài liệu năm 2026:

- Chọn service-managed key hoặc custom key trong **Key Management Service (KMS)** theo edition.
- Bật TDE là hành động **không thể tắt lại** theo giới hạn sản phẩm và cần cluster restart.
- Custom KMS key bị vô hiệu hóa hoặc mất có thể gây mất khả năng truy cập database khi restart.
- Serverless, GDN và engine versions có ràng buộc riêng; phải xem compatibility trước.

Không thử phá KMS key trên cluster có dữ liệu thật. Có runbook rotation, backup và restore test trước khi bật TDE.

### 18.3. Tách quyền theo trách nhiệm

| Vai trò | Quyền phù hợp | Quyền hạn chế |
| --- | --- | --- |
| Platform/SRE | Cluster topology, backup, endpoints theo approval | Xóa cluster hoặc hạ retention không review |
| DB admin | DDL/migration/account grants theo quy trình | Nhúng admin credential vào ứng dụng |
| Orders API | DML theo schema nghiệp vụ | DROP/GRANT trên toàn database |
| Reporting worker | SELECT qua custom RO endpoint | DML/DB administration |
| DTS/migration account | Đọc nguồn, ghi đích đúng scope | Giữ quyền mạnh sau cutover |
| Auditor | Đọc log/trạng thái backup và cấu hình | Sửa/xóa business data |

**RAM** giới hạn thao tác quản lý cloud; **SQL GRANT** giới hạn query trong database. Ghi audit thay đổi whitelist, endpoint, backup, account và encryption. Log SQL có thể chứa dữ liệu cá nhân, nên bảo vệ retention/quyền đọc.

## 19. FinOps: nhìn toàn bộ phí PolarDB và dịch vụ liên quan

| Nhóm | Phát sinh từ | Cách quản trị |
| --- | --- | --- |
| Compute nodes | Primary/RO node specifications và runtime | Right-size, đo read load trước khi thêm RO |
| Serverless compute | PCU × thời gian × mode được chọn | Đặt min/max hợp lý, xem billing thực tế |
| Storage | PSL4/PSL5 usage hoặc ESSD provisioned capacity | Theo dõi data/index/temp/log và loại storage |
| HA hot standby | Storage replica và compute standby theo topology | Mua theo RPO/RTO, không chọn chỉ vì giá |
| Backup | Snapshots/log retention vượt quota, restore temporary resources | Xem retention/cost/cleanup |
| GDN | Secondary cluster và inter-region bandwidth | Có regional DR/local read requirement mới dùng |
| DTS | Migration task/incremental synchronization | Tính thời gian chạy song song hai database |
| Monitoring/audit | DAS/SQL audit/CloudMonitor/SLS | Giữ log đủ cho forensic, tránh thừa |
| Application/network | ECS/ACK, VPC/NAT và traffic theo dịch vụ | Cost allocation theo app/env/owner |

**Storage có cơ chế billing khác nhau:** PSL4/PSL5 Enterprise có thể tính theo dữ liệu thực sử dụng và thời gian; ESSD Standard tùy cấu hình có capacity provisioned và hạn mức auto scale. Bật dual-AZ hot standby có thể tăng storage costs; thêm compute standby cũng có thể có phí riêng. Không dùng một đơn giá GiB cho mọi Region/edition.

```text
Cost_month ≈
  sum(compute_node_hours × node_unit_price)
  + sum(serverless_PCU_seconds × PCU_unit_price)  [nếu có]
  + storage_billable_GB_hours × storage_rate
  + HA_standby + backups + DTS + GDN/network + monitoring
```

Ví dụ một primary và hai RO hoạt động 24/7 trong 30 ngày tương đương **3 × 720 = 2.160 node-hours** nếu đủ tháng, trước discount và giá từng node. Con số này không phải dự toán hóa đơn: phải tra bảng giá hiện hành của Region, loại node, storage, HA và retention.

## 20. Khắc phục sự cố theo từng lớp

### 20.1. Đường điều tra khi Orders API báo lỗi database

```text
Orders API lỗi kết nối?
  -> Hostname private cluster endpoint/port đúng không?
  -> DNS/VPC/vSwitch/route có thông không?
  -> PolarDB whitelist có đúng source IP/SG không?
  -> TLS CA/hostname certificate còn hợp lệ không?
  -> MySQL account/password/grants đúng không?
  -> Proxy và database nodes có Running không?
  -> App pool max/connection timeout và concurrency?
  -> SQL/transaction/lock có lỗi riêng?
```

| Triệu chứng | Giả thuyết | Cách xác minh |
| --- | --- | --- |
| `Communications link failure` | DNS, network, TLS, failover hoặc proxy | DNS/TCP, Console node/events, logs ứng dụng |
| `Access denied for user` | DB credential/grants, client host | Account, whitelist, role; không dùng admin password để chữa |
| `Too many connections` | ACK tăng Pods, pool quá lớn, backend limit | Replicas × pool, Threads_connected, proxy metrics |
| Read sau write không thấy order | Eventual/session khác connection | Endpoint mode và consistency, SQL routing |
| Report vẫn chậm sau khi thêm RO | Query plan kém, thiếu index, storage IO chung | DAS Slow SQL, `EXPLAIN`, per-node CPU |
| RO A cao hơn RO B | Proxy endpoint không chọn B, session routing lệch | Custom endpoint node list, per-node QPS |
| Primary CPU 100% | Write-heavy/locks/transactions hoặc reads về primary | Lock waits, query templates, proxy mode |
| App error sau failover | Transaction/connection cũ mất, không reconnect | Failover events, pool health, retry logs |
| Restore thiếu dữ liệu | Backup/log retention thiếu hoặc sai timestamp | Backup catalog, PITR window, restore runbook |
| DTS lag cao | Source load/missing PK/target IOPS/network | DTS task details và data validation |
| Phí tăng bất thường | RO/HA/GDN/backup, storage growth | Bill theo loại tài nguyên, tags và retention |

### 20.2. Phép thử connectivity chỉ đọc

```bash
# Thực hiện từ ECS/bastion lab có quyền, thay hostname thực.
getent hosts REPLACE_WITH_PRIVATE_CLUSTER_ENDPOINT
nc -zv REPLACE_WITH_PRIVATE_CLUSTER_ENDPOINT 3306
```

```sql
SELECT NOW(6) AS observed_time;
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
```

DNS/TCP thành công chưa chứng minh SQL permission/TLS hoặc workload correctness. **Không mở whitelist `0.0.0.0/0` trên Production** chỉ vì một kết nối thất bại; xác định source IP và route, tách network errors khỏi MySQL auth errors.

## 21. Bài thực hành: chọn PolarDB cluster và kiểm chứng read/write

### 21.1. Môi trường lab

Tạo **PolarDB for MySQL cluster lab** được phép, cùng VPC với ECS hoặc ACK workload lab, có database `orders_lab` và dữ liệu giả lập. Nếu quyền/budget hỗ trợ, dùng một cấu hình có ít nhất một read-only node để quan sát read/write splitting. Bật budget alert và ghi lại edition/HA mode trước khi tạo.

**Nếu không có quota hoặc ngân sách, nộp bản thiết kế/SQL/runbook với expected results; không trình bày như đã chạy thật.**

Giả định ban đầu:

```text
Workload read/write mix: 70% SELECT, 30% DML
Peak connections:       200–400 app clients
Orders API replicas:    4 hiện tại, HPA max 20
Cluster:                PolarDB for MySQL
Primary node:           một writer
Read-only node(s):      từ 1 nếu edition/quota cho phép
Application endpoint:   private cluster endpoint, RW + session consistency
Report endpoint:        custom RO nếu cần tách tải
Data:                   hoàn toàn giả lập
```

### 21.2. Nhiệm vụ

1. **Phân tích workload:** chọn Standard/Enterprise/Serverless, số RO và HA mode, có bảng chi phí/risks.
2. **Sơ đồ cluster:** vẽ primary, RO nodes, PolarProxy, shared storage, VPC, HA zones và ứng dụng.
3. **Kết nối:** lấy cluster endpoint private, cấu hình whitelist, account ít quyền và TLS theo chính sách.
4. **Kiểm tra consistency:** chọn Session cho Orders API, Eventual cho báo cáo khi được phép; mô tả tình huống cross-session.
5. **Tạo schema:** chạy SQL bảng `orders` và `order_items` của bài, tạo ít nhất hai orders giả lập.
6. **Transaction:** thử COMMIT/ROLLBACK trên lab; xác minh order không bị lưu nửa chừng.
7. **Đọc/ghi:** chạy có giới hạn concurrency, đo CPU/QPS ở primary và RO, p95 latency.
8. **Scale read:** nếu đủ quota, thêm RO, kiểm tra endpoint node list và metric trước/sau.
9. **Tối ưu SQL:** dùng `EXPLAIN` cho query báo cáo, thử index và so sánh plan trên lab.
10. **Failover plan:** thiết kế primary switchover/reconnect, idempotency; nếu test thật phải có maintenance window.
11. **Backup/PITR:** restore data test tại một timestamp, so nội dung/row count và đo thời gian.
12. **Migration design:** viết kế hoạch DTS từ RDS MySQL, bao gồm source freeze, lag, cutover và rollback data.
13. **FinOps:** phân biệt phí primary/RO, storage, standby, backup, DTS, GDN và network.

### 21.3. Kiểm tra read-after-write giữa hai sessions

Session A qua cluster endpoint:

```sql
INSERT INTO orders (id, customer_id, status, total_amount)
VALUES (2001, 99, 'CREATED', 39000.00);
COMMIT;
```

Session B **mở connection khác** qua cluster endpoint:

```sql
SELECT id, status FROM orders WHERE id=2001;
```

Kết quả có thể khác khi dùng **Eventual Consistency** nếu RO chưa replay, trong khi Session Consistency chỉ bảo vệ read-your-writes **trong cùng session**. Để chứng minh, cần biết truy vấn thực tế đã đi qua RO hay chưa bằng proxy/metrics; một SELECT nhìn thấy dữ liệu đúng không chứng minh hệ thống sẽ không stale trong mọi tình huống.

### 21.4. Ma trận nghiệm thu

| Mã | Thao tác | Điều kiện đạt |
| --- | --- | --- |
| T01 | Chọn edition/RO | Có lý do theo tải, HA, chi phí và limits Region |
| T02 | Network private | ECS/ACK kết nối, whitelist đúng, không mở toàn Internet |
| T03 | DB accounts | Runtime không có DROP/GRANT admin |
| T04 | Transaction Orders | COMMIT/ROLLBACK nhất quán trên hai bảng |
| T05 | Cluster endpoint | Routing read/write theo PolarProxy đúng cấu hình |
| T06 | Cross-session read | Phân biệt Session vs Eventual vs Global consistency |
| T07 | RO scale | Có metric per-node trước/sau, không hứa performance khi chưa test |
| T08 | Slow SQL | `EXPLAIN` trước/sau index và kiểm tra regression |
| T09 | Failover | Có reconnect, idempotency và RTO mục tiêu |
| T10 | Backup/PITR | Restore dữ liệu lab đúng timestamp |
| T11 | DTS design | Có incremental lag, source freeze, cutover và rollback |
| T12 | TLS/TDE security | Certificate/KMS lifecycle rõ, account và whitelist phù hợp |
| T13 | AZ HA | Không nhầm node failover với mất cả AZ |
| T14 | Cost | Compute/storage/standby/backup/other phân biệt |
| T15 | Cleanup | Không còn phí ngoài resource retention được phê duyệt |

### 21.5. Biểu mẫu báo cáo

```text
Cluster ID / Region / Edition / MySQL version:
Primary + RO nodes / AZ / HA mode:
RPO / RTO requirements:
Private endpoint / proxy routing / consistency:
App max replicas × max pool size = connections upper bound:
Benchmark read QPS / write TPS / p95 latency / slow query:
Read-only load distribution:
Backup retention and restore test results:
Failover/reconnect evidence:
Expected cost by category:
Remaining risks / go-no-go decision:
```

Không đưa password, AccessKey, hóa đơn thật hoặc signed credentials vào bài nộp. Cleanup cluster chỉ sau khi kiểm tra dữ liệu, retention, snapshot và phí tài nguyên còn lại.

## 22. Cây quyết định và checklist Production

### 22.1. Chọn sản phẩm theo workload

```mermaid
flowchart TD
    A["Relational workload"] --> B{"Managed MySQL, tải nhỏ và ổn định?"}
    B -->|Có| C["So sánh RDS MySQL / PolarDB Standard"]
    B -->|Không| D{"Tải đọc lớn hoặc cần compute/storage elasticity?"}
    D -->|Có| E["PolarDB Enterprise Cluster Edition"]
    D -->|Không| C
    E --> F{"Tải tăng giảm mạnh?"}
    F -->|Có| S["Kiểm thử PolarDB Serverless / PCU"]
    F -->|Không| N["Primary + RO fixed-spec"]
    E --> H{"Mức HA cần tới đâu?"}
    H -->|Node| X["RO failover + reconnect"]
    H -->|AZ| Y["HA mode dual-/three-AZ"]
    H -->|Region| Z["GDN + backup + regional DR runbook"]
```

Các lựa chọn không loại trừ nhau: Enterprise Cluster Edition có thể kết hợp HA đa AZ và GDN khi sản phẩm/Region/version cho phép. Chọn cuối cùng bằng benchmark, compatibility, RPO/RTO, quyền và báo giá thực tế.

### 22.2. Checklist

- [ ] MySQL/PolarDB compatibility, charset, collation, SQL mode, driver đã được kiểm thử.
- [ ] Chọn đúng Standard/Enterprise/Serverless/Multi-master; không nhầm PolarDB-X với Cluster Edition.
- [ ] Có sơ đồ primary, RO, shared storage, proxy và vùng lỗi.
- [ ] Endpoint là hostname của PolarDB, dùng private VPC, whitelist và DB account ít quyền.
- [ ] Chọn session/eventual/global consistency theo hành vi same-session và cross-session.
- [ ] Transactions không bị chia sai connection; retries có business idempotency.
- [ ] App/proxy connection pools tính theo ACK HPA maxReplicas và backend limits.
- [ ] Read scale không được dùng thay cho tối ưu SQL/primary write contention.
- [ ] Có failover/reconnect/backoff và biết các connection đang mở có thể bị reset.
- [ ] Phân biệt node-level HA với AZ HA và regional GDN DR.
- [ ] Có snapshot/log retention/PITR và **restore drill đã xác minh**, không chỉ shared storage.
- [ ] TLS/CA rotation, TDE/KMS key lifecycle và DB/RAM permission có owner.
- [ ] Giám sát primary/RO/proxy, slow SQL, storage, failover, backup và cost.
- [ ] Migration DTS có compatibility test, incremental lag checkpoint, cutover và rollback plan.
- [ ] Storage billing phù hợp PSL4/PSL5/ESSD, đã tính HA standby/backup/GDN.
- [ ] Có quyết định dựa trên workload và SLO, không mặc định bật mọi tính năng đắt nhất.

## 23. Tài liệu Alibaba Cloud tham khảo

Đối chiếu các nguồn chính thức dưới đây tại thời điểm triển khai thực tế. Những thông số version, edition, node limit, HA mode và giá có thể khác theo Region và thay đổi theo thời gian:

- [PolarDB — Product introduction](https://www.alibabacloud.com/help/en/polardb/product-introduction) — compute/storage separation và các engine.
- [PolarDB for MySQL — Enterprise editions](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/enterprise-edition-product-series) — Cluster Edition, primary/RO và PolarStore.
- [PolarDB for MySQL — Standard Edition](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/what-is-polardb-for-mysql-standard-edition) — Standard cluster architecture.
- [PolarDB for MySQL — Connection endpoints](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connection-connection-endpoints) — primary/cluster/custom/read-only endpoints.
- [PolarDB for MySQL — Read/write splitting](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/read-or-write-splitting-2) — PolarProxy SQL routing.
- [PolarDB for MySQL — Consistency levels](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/consistency-levels) — eventual/session/global (06/2026).
- [PolarDB for MySQL — Connection pools](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connection-pools) — session/transaction pooling (07/2026).
- [PolarDB for MySQL — Connect to database](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connect-to-polardb/) — VPC, whitelist, account (09/2026).
- [PolarDB for MySQL — Automatic/manual failover](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/automatic-failover-and-manual-failover) — ngắt kết nối khi failover (09/2026).
- [PolarDB for MySQL — High availability modes](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/cluster-hot-standby) — single-/dual-/three-AZ (08/2026).
- [PolarDB for MySQL — Cross-zone automatic switchover](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/automatic-zone-switching) — điều kiện chuyển AZ.
- [PolarDB for MySQL — GDN](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/global-database-network/) — regional DR và local reads.
- [PolarDB for MySQL — Create Serverless cluster](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/create-a-serverless-cluster) — PCU và co giãn RO (10/2026).
- [PolarDB for MySQL — Backup and recovery](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/backup-and-restoration) — snapshot, redo logs và PITR (10/2026).
- [PolarDB for MySQL — Database/table PITR](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/database-and-table-restoration-restore-data-to-a-previous-point-in-time) — yêu cầu restore theo phạm vi (10/2026).
- [PolarDB for MySQL — RDS migration](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/upgrade-steps-for-rds-mysql-to-polardb-mysql) — DTS và kiểm thử migration.
- [PolarDB for MySQL — Performance monitoring](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/view-performance-monitoring-data) — cluster/proxy/node metrics (06/2026).
- [PolarDB for MySQL — Slow SQL](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/slow-sql-query) — DAS diagnostics (09/2026).
- [PolarDB for MySQL — SSL encryption](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/configure-ssl-encryption) — TLS certificate lifecycle (08/2026).
- [PolarDB for MySQL — TDE](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/configure-tde-for-a-polardb-for-mysql-cluster) — KMS và encryption at rest (08/2026).
- [PolarDB for MySQL — Storage billing](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/storage-space) — PSL4/PSL5/ESSD và HA costs.

**Lưu ý cuối:** Các Cluster ID, CIDR, số node, dữ liệu Orders, endpoint và PCU trong bài là giả định học tập. PolarDB là managed database nhưng không loại bỏ trách nhiệm thiết kế transaction, security, backup, retry/idempotency và diễn tập phục hồi. **Shared storage và failover không tự bảo đảm ứng dụng đạt RPO/RTO hoặc đọc ngay dữ liệu vừa ghi từ một database session khác.**



