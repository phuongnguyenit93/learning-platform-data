# Lựa chọn ApsaraDB RDS, PolarDB và OceanBase trên Alibaba Cloud

> **Chương:** Cơ sở dữ liệu quan hệ
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Bối cảnh học tập:** Tìm hiểu xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và tích hợp sự kiện. Thực hành thiết kế hạ tầng an toàn, có khả năng mở rộng, giám sát và kiểm soát chi phí.

Khi xây dựng một hệ thống học trực tuyến bằng Spring Boot trên ECS hoặc ACK, dữ liệu khóa học, đơn hàng, tiến độ học viên và thanh toán cần được lưu trong cơ sở dữ liệu quan hệ. Alibaba Cloud có các lựa chọn đáng cân nhắc: **ApsaraDB RDS**, **PolarDB** và **OceanBase**. Cả ba đều xử lý dữ liệu dạng bảng và hỗ trợ giao dịch, nhưng khác nhau về **kiến trúc mở rộng, hệ sinh thái SQL, mô hình cung ứng, chi phí, khả năng vận hành và rủi ro chuyển đổi**.

Một lựa chọn tốt không phải sản phẩm có thông số marketing lớn nhất. Nó là phương án đáp ứng **tính đúng đắn giao dịch, tải thực tế, RPO/RTO, độ trễ, yêu cầu tương thích, nguồn lực vận hành và tổng chi phí sở hữu (TCO)** trong vòng đời dự kiến.

**Lưu ý thời điểm 29/11/2026:** tên **ApsaraDB for OceanBase** xuất hiện trong nhiều tài liệu cũ nhưng sản phẩm dưới kênh cơ sở dữ liệu trực tiếp của Alibaba Cloud đã được thông báo **ngừng bán mới và chuyển sang OceanBase Cloud trên Alibaba Cloud Marketplace**. Bài này phân biệt rõ năng lực **OceanBase Database** với **kênh mua và hỗ trợ dịch vụ**; không khuyến nghị người học mua mới qua cổng sản phẩm cũ.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vị trí của cơ sở dữ liệu quan hệ trong kiến trúc Spring Boot + ECS/ACK + OSS, khác với block/file/object storage.
2. Phân biệt **ApsaraDB RDS** là dịch vụ quản trị các engine phổ biến, **PolarDB** là họ cơ sở dữ liệu cloud-native, và **OceanBase** là cơ sở dữ liệu phân tán nhiều tenant có chế độ MySQL/Oracle.
3. Nhận diện các engine **MySQL, PostgreSQL, SQL Server, MariaDB** trong RDS; các biến thể **PolarDB for MySQL, PolarDB for PostgreSQL, PolarDB for PostgreSQL (Compatible with Oracle)** và **PolarDB for Xscale/PolarDB-X**.
4. Giải thích **primary/standby**, **read-only replica**, **compute–storage separation**, **shared storage**, **shared-nothing**, **sharding**, **tenant**, **quorum/Paxos** và **HTAP** ở mức dùng để ra quyết định.
5. Trình bày rủi ro **read replica lag** và các mức read consistency khi chia đọc/ghi.
6. Đánh giá yêu cầu **RPO/RTO, HA đa AZ, backup/PITR, DR đa Region, dữ liệu bền vững và failover của ứng dụng**, tránh nhầm HA với backup.
7. Chọn dịch vụ theo **engine compatibility, kích thước dữ liệu, QPS/TPS, tỉ lệ read/write, khả năng scale và tổ chức vận hành**.
8. Thiết kế kết nối private, firewall/whitelist, tài khoản database tối thiểu, TLS, encryption, secrets và quan sát SQL.
9. Lập kịch bản benchmark và migration, xác minh hiệu năng, consistency và rollback trước cutover.
10. Nhận biết thay đổi thương mại quan trọng của OceanBase Cloud qua **Alibaba Cloud Marketplace** từ 2025 đến 2027.

## 2. Cập nhật sản phẩm OceanBase bắt buộc biết trước khi chọn

Thông báo **“Service Update: ApsaraDB for OceanBase Moving to Alibaba Cloud Marketplace”**, công bố **30/12/2024**, mô tả việc chuyển OceanBase Cloud sang kênh Marketplace khi OceanBase hoạt động như nhà cung cấp độc lập. Lộ trình chính thức:

| Mốc | Tác động với **ApsaraDB for OceanBase ở kênh cũ** |
|---|---|
| **01/04/2025** | Khách hàng mới không thể mua qua cổng sản phẩm database Alibaba Cloud cũ; mua OceanBase Cloud qua Marketplace |
| **01/01/2026** | Khách hàng hiện hữu không thể mua **instance mới** qua cổng cũ |
| **01/01/2027** | Theo thông báo, ngừng gia hạn subscription và cập nhật version ở cổng cũ |
| **01/07/2027** | Theo lịch công bố, dừng hoàn toàn dịch vụ qua cổng cũ, gồm console, support và ticket |

Thông báo cũng nêu tùy chọn chuyển dịch vụ sang **OceanBase Cloud trên Marketplace** trong thời kỳ chuyển đổi, chủ yếu thay **console quản lý và nhà cung cấp dịch vụ**; các khách hàng hiện hữu nên liên hệ nhà cung cấp để xác định cách chuyển và trách nhiệm hỗ trợ cho hợp đồng của mình.

**Hệ quả cho bài học:**

- **Khách hàng mới:** khi cân nhắc OceanBase, đánh giá **OceanBase Cloud do OceanBase cung cấp trên Alibaba Cloud Marketplace**, điều kiện Region/SLA/contract/support thực tế; **không** làm theo hình ảnh console mua ApsaraDB for OceanBase legacy trong tài liệu cũ.
- **Khách hàng còn instance legacy:** không xây kế hoạch mới phụ thuộc kênh cũ sau 2027; kiểm trạng thái chuyển giao, backup, bảo mật, endpoint, quyền IAM và người chịu trách nhiệm sự cố trước mốc dừng.
- **Về kỹ thuật:** OceanBase Database vẫn có những năng lực phân tán, multi-tenancy, MySQL/Oracle compatibility; thay đổi ở đây là **kênh dịch vụ**, không phải kết luận công nghệ OceanBase đã ngừng tồn tại.
- **Về pháp lý/chi phí:** Marketplace có thể có quy trình billing, hợp đồng, account và SLA/support khác RDS/PolarDB tự quản lý bởi Alibaba Cloud. Phải xác minh chứ không mặc định cùng một chính sách.

Nguồn: [Thông báo chính thức Alibaba Cloud ngày 30/12/2024](https://www.alibabacloud.com/en/notice/service_update_apsaradb_for_oceanbase_moving_to_alibaba_cloud_marketplace_435) và [Hướng dẫn chuyển kênh OceanBase](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/oceanbase-switch-from-aliyun-official-website-channel-to-cloud-market). Các tài liệu OceanBase legacy được gắn nhãn **Deprecated** vẫn hữu ích khi nghiên cứu khái niệm, nhưng **không dùng làm bằng chứng còn có thể mua ở kênh cũ**.

## 3. Câu hỏi lựa chọn bắt đầu từ workload, không từ nhãn sản phẩm

Giả sử một nền tảng học trực tuyến có:

- 200.000 người dùng đăng ký, tăng theo mùa tuyển sinh.
- API Spring Boot/ACK phục vụ tìm khóa học, xem bài học và thanh toán.
- Dữ liệu cần giao dịch nhất quán: enrollments, payments, course progress.
- Tải cơ sở 500 request/giây, đỉnh 3.000 request/giây, nhưng chỉ một phần request chạm database.
- Dữ liệu quan hệ ban đầu 100 GiB, tăng dần lên 1 TiB qua nhiều năm.
- 80% câu SQL là đọc, 20% ghi; có một số báo cáo nặng.
- RPO tối đa 15 phút và RTO mục tiêu 30 phút (*các giá trị **giả định** để luyện thiết kế, không phải SLA của sản phẩm*).

**Không thể chọn database chỉ từ “3.000 request/giây”.** Cần đo số SQL mỗi HTTP request, cardinality, chỉ mục, transaction duration, concurrency, IOPS, network round-trips, bộ nhớ buffer và truy vấn khó nhất. Một `SELECT` theo primary key rất khác truy vấn `JOIN` 8 bảng và `GROUP BY` trên hàng chục triệu dòng.

Bản câu hỏi đầu vào tối thiểu:

| Nhóm yêu cầu | Câu hỏi cần có bằng chứng |
|---|---|
| Hệ sinh thái | App đang dùng MySQL, PostgreSQL, SQL Server, MariaDB hay Oracle? Driver/extension/procedure nào? |
| Tính đúng đắn | Có cần ACID, unique constraint, foreign key, consistent read sau write hay transaction phân tán? |
| Tải | TPS, QPS, P95/P99 SQL latency, connection count, read/write mix, transaction hot spots? |
| Dung lượng | Data + index + logs + backup hôm nay, tốc độ tăng và retention? |
| Mở rộng | Chỉ cần tăng vCPU/RO replicas hay thực sự cần sharding và phân tán write? |
| Sẵn sàng | Mất một AZ có chấp nhận được? RPO/RTO cụ thể? Mô hình DR Region khác? |
| Di chuyển | Có phải giữ JDBC/SQL semantics, ORM, charset, timezone, collation, triggers, stored procedures? |
| Bảo mật | VPC/private endpoint, encryption/TLS, phân quyền, audit, residency, KMS và secrets? |
| Chi phí | Budget theo tháng, chi phí backup, proxy, replica, traffic, tool migration và nhân công? |
| Vận hành | Đội có chuyên gia phân tán/DBA không? Ai chịu trách nhiệm incident/vendor support? |

## 4. Thuật ngữ nền tảng cần hiểu

### 4.1. OLTP, OLAP và HTAP

- **OLTP (Online Transaction Processing):** rất nhiều giao dịch ngắn, nhỏ, có insert/update và yêu cầu đúng đắn. Ví dụ ghi enrollment, trừ suất đăng ký, thanh toán.
- **OLAP (Online Analytical Processing):** quét/aggregate dữ liệu lớn, tính KPI, cohort, doanh thu, báo cáo nhiều tháng.
- **HTAP (Hybrid Transactional/Analytical Processing):** phục vụ đồng thời giao dịch và phân tích với kiến trúc/tính năng tối ưu cho hai lớp tải, không cần duy trì hai nguồn dữ liệu hoàn toàn độc lập cho mọi trường hợp.

**Nói một sản phẩm hỗ trợ HTAP không có nghĩa mọi truy vấn BI đều nên chạy chung với OLTP.** Cần benchmark mức ảnh hưởng CPU/memory/I/O, cô lập workload, consistency và giá. Có thể tách dữ liệu sang AnalyticDB, data warehouse hoặc pipeline nếu SLO và quy mô yêu cầu.

### 4.2. Scale-up, read scale-out và write scale-out

| Kiểu mở rộng | Mô hình | Điểm mạnh | Giới hạn |
|---|---|---|---|
| **Scale up (vertical)** | Tăng CPU/RAM/IOPS của một writer | Dễ cho ứng dụng hiện hữu | Trần cấu hình, thay đổi có thể gây gián đoạn |
| **Read scale-out** | Thêm read replicas/RO compute nodes | Giảm áp lực SELECT | Không trực tiếp tăng write throughput, có thể đọc chậm dữ liệu |
| **Write scale-out/distributed** | Phân chia dữ liệu/transaction qua nhiều shard/nodes | Tăng năng lực ghi và dữ liệu trên nhiều node | Cross-shard transaction/joins, partition hot spot, vận hành phức tạp |
| **Cache/queue/denormalization** | Giảm/tách request đến DB | Rẻ và ít thay đổi DB hơn trong nhiều tình huống | Cần invalidation, consistency và idempotency |

**Đừng chọn database phân tán chỉ vì “sau này sẽ lớn”.** Thử index, query tuning, cache, connection pooling, async processing và read replicas trước khi trả chi phí phức tạp cho distributed write.

### 4.3. Primary, standby và read-only

- **Primary/writer:** nơi nhận transactions ghi.
- **Standby/secondary dành HA:** replica để failover; **không mặc định mở đọc**.
- **Read-only instance/node:** thành phần phục vụ SELECT từ ứng dụng; có thể tính phí riêng và có rủi ro lag.
- **Cluster endpoint/proxy:** điểm kết nối logic để điều phối read/write, health và failover; không mặc định **mọi** sản phẩm/edition đều có chức năng giống nhau.
- **PITR (Point-in-Time Recovery):** phục hồi đến một thời điểm trong phạm vi backup logs được giữ; khác replica HA.

Trong ApsaraDB RDS for MySQL High-availability Edition, **secondary chỉ làm standby và không phục vụ đọc**. Muốn scale đọc có thể thêm read-only instances hoặc chọn Cluster Edition được hỗ trợ. Với PolarDB for MySQL, cluster shared-storage thường có writer và nhiều read-only nodes sau proxy. Với OceanBase phân tán, dữ liệu được partition và sao chép theo node/tenant; không áp cùng thuật ngữ “một standby của RDS” cho mọi tổ hợp.

## 5. ApsaraDB RDS — lựa chọn managed SQL phổ biến

**ApsaraDB RDS** cung cấp database managed dựa trên các hệ phổ biến:

- **RDS for MySQL**.
- **RDS for PostgreSQL**.
- **RDS for SQL Server**.
- **RDS for MariaDB**.

Alibaba Cloud quản lý hạ tầng nền, patching theo quy trình dịch vụ, backup, một số cơ chế HA và monitoring. Ứng dụng vẫn chịu trách nhiệm **schema, query, index, database users, sự đúng đắn transaction, secrets và khôi phục dữ liệu nghiệp vụ**.

### 5.1. RDS MySQL Basic, High-availability và Cluster Edition

| Edition | Topology | Secondary có đọc được? | Phù hợp |
|---|---|---|---|
| **Basic** | Một node DB | Không có | Lab, dev/test, dự án nhỏ **không yêu cầu HA cao** |
| **High-availability (HA)** | Primary + secondary cho automatic failover | **Không**; cần read-only instance riêng nếu muốn scale đọc | API production phổ biến cần HA |
| **Cluster Edition** | Primary + nhiều secondaries hỗ trợ đọc/failover theo phiên bản | Có thể đọc từ secondary được hỗ trợ | Workload vừa cần HA vừa nhiều read traffic |

Không lấy định nghĩa Cluster Edition của MySQL áp tự động cho PostgreSQL/SQL Server/MariaDB; kiểm chính xác **engine + version + Edition + Region**. Một số tính năng read replicas/serverless chỉ có ở tổ hợp nhất định. Cần nhớ rằng Basic **không có hot standby**; sự cố node hoặc bảo trì có thể gây gián đoạn dài hơn HA Edition.

### 5.2. Khi RDS có lợi thế

1. Ứng dụng đã viết cho một engine phổ biến và muốn **ít thay đổi SQL/JDBC/ORM nhất**.
2. Workload OLTP vừa/nhỏ đến lớn nhưng **chưa có bằng chứng cần distributed write**.
3. Team muốn cơ chế backup/PITR/maintenance quen thuộc, chi phí và vận hành rõ.
4. Có yêu cầu **SQL Server** hoặc **MariaDB** mà PolarDB/OceanBase không cung cấp cùng engine native.
5. Cần triển khai nhanh cho Spring Boot microservice với một database riêng và yêu cầu scale-up/read replicas thông thường.

### 5.3. Giới hạn và câu hỏi cần kiểm

- Một writer trên phần lớn kiến trúc primary/secondary; read replicas không tăng số writers.
- Tính năng và phí khác giữa Basic, HA, Cluster, Serverless, dedicated/general-purpose và storage type.
- Scale compute/storage đôi khi có maintenance/cutover/connection reset; app phải retry an toàn.
- RDS không cho quyền OS root như database tự quản lý trên ECS; extension/plugin/parameter có giới hạn.
- Tạo **read-only instance** không có nghĩa write queries trên app tự chuyển đúng nơi; cần proxy/endpoint và consistency policy.
- Cần kiểm whitelist/SG/VPC, vì RDS ở VPC private mặc định không đồng nghĩa mọi ECS trong VPC được phép truy cập.

Tài liệu: [RDS overview](https://www.alibabacloud.com/help/en/rds/product-overview/what-is-apsaradb-rds-what-is-apsaradb-rds), [RDS Editions](https://www.alibabacloud.com/help/en/rds/product-overview/product-editions), [RDS MySQL HA](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition).

## 6. PolarDB — họ cơ sở dữ liệu cloud-native, không phải một engine duy nhất

PolarDB là họ dịch vụ cloud-native có khả năng tương thích với nhiều hệ sinh thái. Kiến trúc khác nhau **giữa các sản phẩm con**:

| Sản phẩm | Mô hình chính | Tương thích | Ý tưởng sử dụng |
|---|---|---|---|
| **PolarDB for MySQL** | Tách compute/storage, nhiều compute nodes dùng shared distributed storage | Hệ sinh thái MySQL | OLTP có nhiều SELECT, cần scale RO nhanh và storage lớn |
| **PolarDB for PostgreSQL** | Shared storage ở triển khai centralized; có edition distributed riêng | PostgreSQL | PostgreSQL workloads, extension/SQL nâng cao, nhu cầu compute read elasticity |
| **PolarDB for PostgreSQL (Compatible with Oracle)** | Nền PostgreSQL với Oracle compatibility layer | Tương thích **cao** với cú pháp Oracle, không phải Oracle Database nguyên bản | Di chuyển ứng dụng/SQL từ Oracle có assessment |
| **PolarDB for Xscale (PolarDB-X)** | **Shared-nothing**/distributed option, các node phân mảnh dữ liệu | MySQL ecosystem, mức tương thích theo edition | Dữ liệu/tải ghi lớn cần mở rộng ngang |

**Điểm dễ nhầm:** PolarDB for MySQL shared-storage **không đồng nghĩa** PolarDB-X shared-nothing. Hai kiến trúc phục vụ hai mục tiêu khác nhau; cần gọi đúng **engine, edition và deployment topology** khi so sánh với OceanBase.

### 6.1. Shared-storage: tách compute và storage

```mermaid
flowchart TB
    App["Spring Boot / ACK\nJDBC pool"] --> PX["PolarDB cluster endpoint\nPolarProxy"]
    PX --> RW["Writer node\nRead/Write"]
    PX --> RO1["Read-only node A"]
    PX --> RO2["Read-only node B"]
    RW --> DS[("Shared distributed storage\nData + indexes")]
    RO1 --> DS
    RO2 --> DS
    MB["Metrics / backup / failover"] -.-> RW
    MB -.-> RO1
    MB -.-> RO2
```

Trong PolarDB for MySQL, database proxy có thể tự phân tách đọc/ghi theo mode và consistency settings. Tăng read-only nodes giúp phân tán SELECT mà không phải lưu một bản physical data copy độc lập cho **mỗi** compute node như mô hình replication thông thường. **Không nói “không có replication”**: storage nội bộ và data consistency vẫn được dịch vụ quản lý.

### 6.2. Khi PolarDB phù hợp

- Workload MySQL/PostgreSQL **đọc nhiều**, tăng đột biến, cần thêm compute đọc/đổi cấu hình nhanh.
- Database lớn, storage tăng và muốn tách tốc độ tăng data khỏi compute.
- Yêu cầu database proxy/read/write splitting, session/global consistency tùy engine/version.
- Cần tối ưu availability/elasticity cho workload production, có chấp nhận công cụ và mô hình tính phí PolarDB.
- Muốn đánh giá chuyển từ RDS MySQL/PostgreSQL khi workload vượt ngưỡng của phiên bản RDS hiện dùng.

### 6.3. Không hiểu “100% compatibility” là không phải test

Tài liệu quảng bá compatibility cao với MySQL/PostgreSQL; nhưng migration vẫn phải thử:

- JDBC driver/version, `sql_mode`, charset/collation, timezone.
- Foreign keys, generated columns, JSON, window functions, CTE, triggers, stored routines, stored functions.
- ORM dialect, migration scripts Flyway/Liquibase, read-after-write semantics.
- Extension PostgreSQL, stored procedures đặc thù Oracle, PL/SQL packages và client protocol.
- Quyền quản lý, parameter groups, binlog/CDC, replication limitations.
- Hiệu năng của **SQL thực tế** và khả năng hiểu execution plan/optimizer.

PolarDB for PostgreSQL tương thích Oracle **không phải** lựa chọn thay thế plug-and-play cho mọi ứng dụng Oracle; dùng compatibility assessment và POC với stored procedures/packages trước.

### 6.4. PolarDB-X là lựa chọn phân tán riêng

**PolarDB for Xscale / PolarDB-X** có kiến trúc phân tán/shared-nothing, phân vùng dữ liệu, scale-out qua data nodes, hỗ trợ distributed transactions và HTAP. Tài liệu 2026 mô tả cả dạng Standard (centralized) và Enterprise (distributed) với mức MySQL compatibility khác nhau.

Một ứng dụng chỉ cần 200 GiB và vài trăm TPS không nên tự chọn PolarDB-X vì tên “distributed”. Khi business cần multi-terabyte/PB, write scale-out, massive transactions hoặc analytics kết hợp, hãy **đánh giá đồng thời PolarDB-X và OceanBase**, quan sát partition strategy, cross-shard queries, consistency, failover và chi phí.

Nguồn: [PolarDB product overview](https://www.alibabacloud.com/help/en/polardb/product-introduction), [PolarDB Quick Start cập nhật 10/2026](https://www.alibabacloud.com/help/en/polardb/getting-started), [PolarDB-X architecture](https://www.alibabacloud.com/help/en/polardb/polardb-for-xscale/what-is-polardb-for-xscale).

## 7. OceanBase Database và OceanBase Cloud — distributed, multi-tenant

**OceanBase Database** được thiết kế theo mô hình cơ sở dữ liệu quan hệ phân tán, dữ liệu chia partition và nhiều replicas để hỗ trợ transaction consistency, HA và scale-out. Sản phẩm hỗ trợ **MySQL mode** và **Oracle mode**. Khái niệm quản lý trọng tâm là **cluster và tenant**.

### 7.1. Shared-nothing, partition và Paxos

```mermaid
flowchart TB
    API["Spring Boot / SDK / JDBC"] --> Proxy["OceanBase Proxy (OBProxy)\nendpoint đến tenant"]
    Proxy --> T["Tenant: course_service\nMySQL-mode / Oracle-mode"]
    subgraph Nodes["Distributed cluster, multi-zone theo deployment"]
      N1["OBServer A\nPartition P1 leader / replicas"]
      N2["OBServer B\nPartition P2 leader / replicas"]
      N3["OBServer C\nReplicas / quorum"]
    end
    T --> N1
    T --> N2
    T --> N3
    N1 <-->|"Log replication / quorum\nPaxos"| N2
    N2 <-->|"Log replication / quorum\nPaxos"| N3
```

Sơ đồ chỉ minh họa: placement, replica count, leader và quorum thực tế phụ thuộc bản OceanBase, deployment mode, zones và partition/table policy. Không mặc định mọi instance có ba AZ hoặc RPO=0 cho mọi lỗi/Region.

- **Partition:** chia bảng/dữ liệu theo key hoặc quy hoạch của engine; giúp phân phối tải và lưu trữ.
- **Replica:** bản dữ liệu/log để đảm bảo tính khả dụng/nhất quán; consensus theo Paxos trong kiến trúc phù hợp.
- **Tenant:** đơn vị cô lập tài nguyên logic, có CPU/memory/I/O và cơ sở dữ liệu riêng, thường dùng để chia nhiều ứng dụng/khách hàng trong một cluster.
- **OBServer/OBProxy:** các thành phần dịch vụ cơ sở dữ liệu và điểm kết nối, không phải Kubernetes Pod của ứng dụng.
- **MySQL/Oracle mode:** cách tương thích SQL/protocol, **không** được hiểu là chạy native MySQL Server hoặc Oracle Database.

### 7.2. Khi OceanBase đáng đánh giá

1. Dữ liệu lớn, nhiều giao dịch đồng thời, cần **scale-out cả storage lẫn write throughput** qua nhiều nodes.
2. Hệ thống muốn phân tách nhiều tenants theo tài nguyên, có yêu cầu tổ chức dữ liệu và kiểm soát noisy neighbor.
3. Workload OLTP có báo cáo/analytics cần HTAP trong cùng nền tảng; phải đo ảnh hưởng giữa workloads.
4. Ứng dụng MySQL/Oracle có yêu cầu cao về transaction/availability và chấp nhận **đánh giá compatibility chuyên sâu**.
5. Đội có năng lực DBA/đối tác hỗ trợ, và **kênh OceanBase Cloud Marketplace**, hợp đồng, Region/SLA được xác minh.

### 7.3. Phức tạp và chi phí bị đánh giá thiếu

- Partition key sai tạo **hot partition/hot tenant**, distributed joins và cross-partition transactions đắt hơn.
- Tenant có tài nguyên tối thiểu/quota riêng, allocation không cân xứng gây lãng phí hoặc ảnh hưởng workload khác.
- Thay engine không loại bỏ SQL tuning, index design, connection pooling, transaction duration và data access patterns.
- MySQL mode **không** hứa mọi behavior của một MySQL version đều giống; Oracle mode **không** cam kết mọi PL/SQL package, feature và license/application contract.
- Phải đánh giá **API/console vận hành, vendor SLA, ticket support, billing, key management, backup/PITR và khả năng export** của OceanBase Cloud Marketplace hiện hành.
- Trước khi gọi bất kỳ lệnh tạo instance nào cho người dùng mới, kiểm sản phẩm Marketplace đang cung ứng tại Region thực tế; tài liệu `ApsaraDB for OceanBase (Deprecated)` chỉ dùng làm tham khảo kỹ thuật.

Nguồn: [OceanBase Database features](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/product-introduction-features), [OceanBase cluster và tenant](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/user-guide-overview), [Thông báo chuyển Marketplace](https://www.alibabacloud.com/en/notice/service_update_apsaradb_for_oceanbase_moving_to_alibaba_cloud_marketplace_435).

## 8. Bảng so sánh để ra quyết định

| Tiêu chí | **ApsaraDB RDS** | **PolarDB** | **OceanBase Database / OceanBase Cloud** |
|---|---|---|---|
| Bản chất | Managed database trên engines phổ biến | Cloud-native family, nhiều engines/topologies | Distributed relational DB, nhiều tenants |
| SQL ecosystem | MySQL, PostgreSQL, SQL Server, MariaDB | MySQL, PostgreSQL, Oracle-compatible; Xscale MySQL ecosystem | MySQL mode, Oracle mode |
| Kiến trúc phổ biến | Primary/standby, RO instances/Cluster Edition theo engine | Shared-storage + proxy cho MySQL/PG centralized; Xscale distributed | Shared-nothing/distributed partitions + replicas + tenants |
| Mở rộng đọc | RO instances/Cluster secondaries tùy edition | Thêm RO compute nodes/proxy; thêm các dạng distributed | Phân phối replicas/tenant và scale-out theo cấu hình |
| Mở rộng ghi | Chủ yếu scale-up writer/thiết kế app shard | MySQL/PG centralized chủ yếu writer; Xscale distributed cho scale-out | Distributed write/transaction theo partition và cluster |
| HA | HA/Cluster Edition, failover, cấu hình multi-AZ | Multi-node, HA multi-AZ theo edition | Quorum/replica/deployment mode theo instance |
| Khả năng di chuyển | Dễ cho workload cùng engine native | Tốt khi cùng hệ sinh thái nhưng cần test | Cần đánh giá MySQL/Oracle mode và distributed semantics |
| Phức tạp vận hành | Thấp–trung bình | Trung bình; proxy/consistency và nhiều edition | Cao hơn khi partition, tenant, distributed SQL; vendor support riêng |
| Chi phí | Instance compute/storage, backups, read-only, proxy, requests/add-ons | Compute nodes, storage, backups, proxy/SQL Explorer/add-ons | Theo offer/contract OceanBase Marketplace, cluster/tenant/storage/backup/ops |
| Đề xuất khởi đầu | **Mặc định tốt cho OLTP vừa và quen engine** | **Đọc nhiều/elasticity/data lớn với ecosystem phù hợp** | **Scale phân tán thật sự và có POC/vendor plan** |
| Cảnh báo 2026 | Chọn đúng edition, không lấy Basic cho HA nghiêm ngặt | Phân biệt centralized PolarDB với PolarDB-X | **Legacy channel deprecated, chuyển Marketplace** |

Không thể khẳng định một lựa chọn có **latency thấp nhất hoặc TCO thấp nhất** trên mọi workload. Kết luận hợp lệ phải dựa trên **benchmark cùng dataset và yêu cầu**, giá theo Region/edition và rủi ro vận hành.

## 9. Cây quyết định nhanh

```mermaid
flowchart TD
    A["Có database engine/protocol bắt buộc?"] --> B{"Cần native SQL Server\nhoặc MariaDB?"}
    B -->|"Có"| R["ApsaraDB RDS engine tương ứng"]
    B -->|"Không"| C{"MySQL / PostgreSQL / Oracle?"}
    C -->|"PG, không phân tán ghi"| D{"Mở rộng đọc + storage\nhoặc cloud-native elasticity?"}
    D -->|"Chưa cần"| RP["RDS for PostgreSQL"]
    D -->|"Cần"| PP["PolarDB for PostgreSQL"]
    C -->|"MySQL"| E{"Cần scale-out write\ntrên nhiều shards/nodes?"}
    E -->|"Không"| F{"RDS edition đã đáp ứng\nSLO và tải?"}
    F -->|"Có"| RM["RDS for MySQL HA/Cluster"]
    F -->|"Không, cần read elasticity"| PM["PolarDB for MySQL"]
    E -->|"Có"| DIST["POC PolarDB-X và OceanBase"]
    C -->|"Oracle cần giảm phụ thuộc"| ORA["Đánh giá PolarDB PG Oracle-compatible\nvà OceanBase Oracle mode"]
    R --> Z["Benchmark + HA/PITR + Security\n+ TCO + migration tests"]
    RP --> Z
    PP --> Z
    RM --> Z
    PM --> Z
    DIST --> Z
    ORA --> Z
```

Nếu workload là batch analytics thuần túy, điều kiện đặt ra có thể khiến **cả ba không phải lựa chọn tốt nhất**; xem data warehouse/OLAP như AnalyticDB hoặc MaxCompute theo bài toán. Bài này giới hạn vào relational transactional databases.

## 10. Ba tình huống điển hình

### 10.1. Nhóm A: LMS/API mới, 100 GiB, PostgreSQL, tải vừa

Yêu cầu: giao dịch ACID, vài nghìn SQL/giây giờ cao điểm, hai AZ, query tối ưu bằng index; không cần phân tán write.

**Ứng viên ban đầu:** RDS for PostgreSQL với edition HA phù hợp. Lợi ích: native PG ecosystem, migration/tooling quen, vận hành gọn. **Bước tiếp:** benchmark, kiểm RPO/RTO, backup/PITR, lập kế hoạch read replicas nếu tăng tải.

Không chọn OceanBase chỉ vì yêu cầu có “2 AZ”; RDS HA đáp ứng được nhiều bài toán cơ bản hơn mà không cần đưa partition/tenant vào kiến trúc ứng dụng.

### 10.2. Nhóm B: ứng dụng MySQL, 2 TiB, đọc tăng 10 lần theo mùa

Yêu cầu: đọc hồ sơ/khóa học nhiều, ghi enrollment tập trung một writer; cần thay đổi read capacity nhanh, latency ổn định.

**Ứng viên:** PolarDB for MySQL (shared storage + proxy + RO nodes) so với RDS MySQL HA/Cluster + read-only. Làm POC để đo query routing, read-after-write, session consistency, chi phí proxy/compute/storage và thời gian scale.

Nếu dữ liệu 2 TiB nhưng write throughput vẫn ở mức một writer xử lý tốt, **chưa có lý do bắt buộc** chọn distributed sharding.

### 10.3. Nhóm C: thanh toán/đơn hàng lớn, lượng ghi tăng và có hot partitions

Yêu cầu: TB–PB dữ liệu nhiều tenants, high write TPS, transaction phân tán, nhiều báo cáo gần thời gian thực.

**Ứng viên:** PolarDB-X Distributed Edition và OceanBase Cloud (Marketplace). Xác định partition key theo tenant/order/customer, tải transaction cross-shard, hot keys, DDL compatibility, throughput, recovery, chi phí cluster/tenant và SLA.

Không mặc định “OceanBase/PolarDB-X luôn nhanh hơn RDS” vì distributed transaction trên workload nhỏ hoặc nhiều cross-shard joins có thể tốn overhead. Chỉ chọn khi **kết quả POC và yêu cầu phân tán** làm rõ lợi ích.

## 11. Kiến trúc triển khai Spring Boot an toàn

```mermaid
flowchart TB
    Client["Web / Mobile HTTPS"] --> ALB["ALB / Ingress"]
    ALB --> AppA["Spring Boot API\nACK/ECS AZ-A"]
    ALB --> AppB["Spring Boot API\nACK/ECS AZ-B"]
    AppA --> Pool["JDBC HikariCP\nretry, timeout, TLS"]
    AppB --> Pool
    Pool --> Endpoint["Private DB endpoint\nPrimary / cluster endpoint"]
    Endpoint --> DB[("Chọn một trong:\nRDS HA/Cluster\nPolarDB cluster\nOceanBase tenant")]
    DB --> Backups["Backups + PITR + restore drill"]
    DB --> Metrics["CloudMonitor / DAS / SQL audit\nslow queries + connections"]
    AppA --> OSS["OSS: files/media\nkhông lưu BLOB lớn mặc định"]
    AppB --> OSS
    Secret["Secrets manager / KMS\nRAM role for retrieval"] -.-> AppA
    Secret -.-> AppB
```

**Không thể gắn cả ba loại database vào cùng một endpoint chỉ bằng đổi một chuỗi JDBC.** Sơ đồ là phương án thay thế nhau khi lựa chọn. JDBC URL, dialect và protocol khác theo engine/mode, còn schema migration phải được thử riêng.

### 11.1. Phân lớp quyền

- **RAM:** ai có thể tạo/sửa/xóa instance/cluster, backup, whitelist, monitoring, KMS.
- **Database accounts:** username và grants SQL để `SELECT/INSERT/UPDATE/DELETE` trong schema tương ứng.
- **VPC/whitelist/security groups:** nguồn mạng nào có thể kết nối DB.
- **TLS và KMS/TDE:** bảo vệ dữ liệu truyền trên mạng và lưu trữ.
- **Application authorization:** người dùng khóa học nào được đọc thông tin nào; không do RAM hay DBA tự giải quyết.

Cấp RAM `AliyunRDSFullAccess` cho Pod **không đồng nghĩa** Pod có SQL `SELECT` permission; ngược lại database account với quyền `SELECT` không tự cho phép sửa cấu hình cloud backup bằng API.

### 11.2. HA, multi-AZ và DR không tự là một

Một instance HA có thể failover trong một Region; các thứ cần kiểm thêm:

1. Chính xác **Zone của primary/secondary** và liệu edition có multi-AZ không.
2. RPO cho lỗi node, AZ và Region; synchronous/semi-synchronous/asynchronous replication khác nhau.
3. Endpoint/connection reset và thời gian DNS/proxy failover; JDBC pool retry/idempotency.
4. Backup và log retention để PITR khi xóa nhầm/schema sai.
5. Cross-region backup/replica/DR khi mất Region; chủ động chọn theo SLO.
6. Ứng dụng stateless và đủ node khác AZ để vẫn gọi database.

**Replication sẽ sao chép cả dữ liệu xóa nhầm hoặc SQL sai**; replica HA không thay thế backup/PITR. RPO=0 hoặc SLA 99.99% nêu trong một trang marketing không được sử dụng làm cam kết cho mọi edition, Zone, trường hợp mất Region và hợp đồng.

## 12. Read/write splitting và consistency: chỗ dễ mắc lỗi nghiệp vụ

### 12.1. Transaction nhất quán quan trọng hơn độ trễ đọc

Ví dụ ứng dụng:

```sql
-- Ví dụ SQL dùng cú pháp MySQL-family, bảng tạo ở lab.
START TRANSACTION;

INSERT INTO enrollments (student_id, course_id, status)
VALUES (1001, 9001, 'ENROLLED');

COMMIT;

-- Nếu SELECT này đi qua một read-only replica còn lag,
-- record mới có thể chưa xuất hiện ngay.
SELECT status
FROM enrollments
WHERE student_id = 1001 AND course_id = 9001;
```

Nếu `INSERT` thành công nhưng `SELECT` ngay sau đó được gửi đến replica asynchronous chưa kịp áp dụng log, UI có thể báo học viên “chưa đăng ký”. Đây là lỗi **consistency/routing**, không nhất thiết mất transaction.

### 12.2. PolarDB proxy có các mức consistency

PolarDB for MySQL với RO nodes hỗ trợ các mức như **eventual**, **session**, **global** và một mode global hiệu năng cao theo phiên bản. Trong mô hình phù hợp:

- **Eventual:** throughput đọc cao, có thể stale read.
- **Session:** cùng session có thể đọc lại ghi của chính mình; phải hiểu pooling/session semantics.
- **Global:** tăng mức bảo đảm các read khác session nhưng có thể tăng độ trễ, chờ RO theo kịp.
- **Primary endpoint:** gửi query tới primary khi cần hành vi đơn giản/dễ dự đoán, có giới hạn năng lực writer.

Không áp dụng tên và mức guarantee này nguyên xi cho RDS proxy hoặc OceanBase; xem tài liệu engine/edition cụ thể.

### 12.3. Chiến lược trong Spring Boot

1. Với thao tác có tính giao dịch (đăng ký khóa học, thanh toán, đối soát), giữ read-after-write trong **cùng transaction/session** hoặc dùng writer endpoint nếu thiết kế yêu cầu.
2. Với trang danh sách khóa học, chấp nhận vài giây stale data nếu đã thỏa thuận consistency.
3. Không bật read/write splitting cho toàn bộ SQL mà không kiểm stored procedures, temp tables, session variables, locks, transactions, multi-statement batch và JDBC pool behavior.
4. Đo **replica lag**, stale-read rate và query routing metrics. Khi lag vượt SLO, ưu tiên writer hoặc chặn traffic theo policy.
5. Đánh giá có cần session stickiness, retry idempotent hay read consistency mode cao hơn.

Nguồn: [PolarDB for MySQL consistency levels](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/consistency-levels) và [PolarDB read/write splitting](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/read-or-write-splitting-2).
## 13. Quy hoạch sizing từ SQL workload thực tế

### 13.1. Thu thập baseline trước khi mua

Để chọn đúng dịch vụ và instance type, thu thập ít nhất:

| Chỉ số | Cách diễn giải | Tác động tới lựa chọn |
|---|---|---|
| `QPS`, `TPS` | SQL requests và transactions/giây, riêng peak P95/P99 | Khả năng CPU/transaction engine |
| `p95/p99 query latency` | Độ trễ SQL tại tải mục tiêu, phân loại query type | Chọn instance, index, proxy và topology |
| Active connections | Số kết nối thực thi, idle vs active, connection churn | HikariCP/DB connection capacity/proxy |
| CPU, memory, buffer/cache hit | CPU saturate, working set có nằm trong RAM? | Scale compute; index/cache tuning |
| Read/write ratio | Tỉ lệ SQL theo load và transaction, không chỉ HTTP requests | Read-only nodes hay scale writer |
| Storage/IOPS/throughput | Data + indexes + WAL/binlog/temp + tốc độ tăng | Disk/storage tier và I/O limits |
| Lock waits/deadlocks | Transaction contention, long-running transaction | Transaction/schema/query redesign |
| Replica lag | Mức trễ khi đọc/HA và mức ảnh hưởng business | Consistency mode, traffic routing |
| Backup size & recovery speed | Full backup time, binlog/log retention, restore duration | RPO/RTO và storage cost |
| Growth forecast | Dữ liệu 12–36 tháng, retention và số tenants | Giới hạn kiến trúc/scale path |

**Không lấy giá trị demo 100 GiB/3.000 request/s làm dự toán sản phẩm thật.** Lấy metrics từ môi trường đang chạy hoặc thử load với dataset đại diện, kể cả bảng hot, lock contention, batch writes và concurrency.

### 13.2. Đừng so chi phí bằng cùng số vCPU rồi kết luận

RDS, PolarDB và OceanBase có kiến trúc khác nhau. “8 vCPU, 32 GiB” chưa chắc cùng hiệu năng vì:

- Engine optimizer, index, compression, cache, concurrency và MVCC khác nhau.
- Read/write proxy, distributed transaction và network hops thay đổi latency.
- Storage tách compute, local SSD/ESSD hoặc multi-replica architecture có throughput/billing khác.
- Thêm RO node chỉ xử lý một phần SQL, không giảm write pressure như nhau.
- Distributed query tiêu thụ tài nguyên trên nhiều nodes, không đơn giản chia đều hóa đơn theo tổng vCPU.
- Khả năng hỗ trợ hiệu năng phụ thuộc loại instance/family/edition và vùng sẵn sàng.

Để so sánh công bằng, đo **cost per successful business transaction** khi đáp ứng cùng SLO, dữ liệu, HA/backup và mức concurrency; không chỉ lấy tổng số core hoặc giá storage/GiB.

## 14. Khả năng sẵn sàng: HA, backup, PITR và DR theo lỗi cụ thể

### 14.1. Bốn nhóm sự cố cần thiết kế riêng

| Sự cố | Chỉ có HA replica đủ không? | Biện pháp |
|---|---|---|
| Mất một node DB | Thường có thể failover nếu edition/topology phù hợp | HA multi-node, connection retry, health |
| Mất một AZ | Chỉ nếu dữ liệu/node/endpoint thực sự đa AZ và Region còn khỏe | Multi-AZ HA, network/app multi-AZ, diễn tập |
| Xóa nhầm dữ liệu hoặc deployment sai schema | **Không**, replication có thể nhân bản lỗi | Backup/PITR, audit, restore sang DB mới và reconciliation |
| Mất toàn Region/vấn đề tài khoản | Thường **không** với replica nội Region | Cross-region backup/DR, kiểm dữ liệu và network/IAM ở Region đích |

Mô hình **RPO** và **RTO**:

- **RPO**: mất tối đa bao nhiêu phút dữ liệu khi khôi phục.
- **RTO**: mất tối đa bao lâu trước khi dịch vụ hoạt động lại theo tiêu chuẩn nghiệp vụ.
- **RPO=0 trong một topology** không đồng nghĩa chống được xóa nhầm hoặc toàn Region lỗi.
- **Failover thành công** không đồng nghĩa JDBC pool kết nối lại tức thời; application retry, DNS cache, transaction in-flight vẫn cần xử lý.

### 14.2. Bài toán tính RPO

Giả sử mục tiêu **RPO=15 phút**, backup full lúc 00:00, log backup liên tục nhưng retention và khoảng gián đoạn có thể xảy ra. Nếu sự cố ghi sai toàn bảng lúc 14:10, cần chọn **thời điểm khôi phục trước câu lệnh sai**, tái lập các transaction hợp lệ sau đó bằng reconciliation/CDC nếu business đòi hỏi.

**Không rollback thẳng production database theo cảm tính.** Với sự cố logical corruption:

1. Giữ nguyên evidence/backup hiện tại.
2. Xác định incident timeline và ranh giới dữ liệu sai.
3. Restore vào **instance/database mới** tại mốc được phê duyệt.
4. Kiểm transaction invariants, application compatibility và dữ liệu ngoài database (OSS/queue).
5. Lựa chọn selective data repair, cutover hoặc PITR theo kế hoạch.
6. Đo thời gian thực tế và ghi lại RPO/RTO đạt được.

Với OceanBase legacy, tài liệu backup/restore năm 2026 ghi có **giới hạn tính năng theo loại cluster/tenant instance**; với OceanBase Cloud trên Marketplace phải kiểm backup/PITR ngay trong offer/hợp đồng mới, **không** tự áp chức năng của ApsaraDB legacy. Nguồn: [OceanBase backup and restore overview](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/backup-and-restoration-overview).

## 15. Kiểm soát TCO và chi phí vận hành

### 15.1. Mô hình hóa toàn bộ chi phí

Một mô hình so sánh có thể dùng:

```text
Monthly TCO =
    Primary/Writer Compute
  + Standby/Read-only/Distributed Compute
  + Database Data/Log/Temp Storage
  + Backup and PITR Retention
  + Proxy / SQL Audit / Performance Analytics
  + Network and Cross-region Replication
  + Migration / DTS / OMS / Data Validation
  + Monitoring / SLS / KMS / Secrets
  + DBA/Platform Operations and Vendor Support
  + Downtime Risk and Change-management Cost
```

**RDS:** billing có thể gồm subscription, pay-as-you-go hoặc Serverless cho tổ hợp phiên bản hỗ trợ; compute/storage, read-only instances, backup và tính năng thêm có cách tính riêng.

**PolarDB:** nhiều phiên bản tách compute nodes và storage, tính backup lưu vượt free quota, SQL Explorer/audit, network, GDN, option serverless theo loại cluster; Subscription thường áp vào compute chứ không toàn bộ chi phí.

**OceanBase Cloud trên Marketplace:** chi phí phụ thuộc **offer, cluster/tenant sizes, billing, deployment mode, SLA, backups, OMS và hỗ trợ** do marketplace/vendor công bố. Không dùng bảng giá legacy ApsaraDB OceanBase làm báo giá cho hợp đồng mới.

### 15.2. Ví dụ định lượng — hoàn toàn giả định

Giả sử một phương án lab có các phần chi phí **do đội tự nhập từ calculator**:

| Hạng mục | Phương án A (USD/tháng giả định) | Phương án B (USD/tháng giả định) |
|---|---:|---:|
| Writer/compute | 180 | 240 |
| HA/RO compute | 120 | 110 |
| Data + logs | 75 | 60 |
| Backup + audit | 30 | 45 |
| Network/monitoring | 35 | 35 |
| **Tổng** | **440** | **490** |

Nếu B đắt hơn 50 USD/tháng nhưng xử lý thêm được một khối lượng request mà A không đáp ứng, **B có thể tối ưu TCO tính trên giao dịch thành công**. Nếu hai phương án đều thỏa SLO và B không đem lại lợi ích vận hành, A có thể hợp lý hơn.

**Những số trên không phải đơn giá Alibaba Cloud năm 2026**. Trước khi mua, lấy Region, instance specification, storage category, retention và quantity từ [Pricing/Billing Console](https://www.alibabacloud.com/pricing) hoặc báo giá OceanBase Cloud Marketplace tại thời điểm quyết định. Cần tính giá **3 tình huống**: bình thường, peak x3, và DR/backup restore.

### 15.3. Một số khoản dễ bị quên

- RDS read-only instance vẫn tính phí dù read weight đặt **0**.
- PolarDB thêm RO node làm tăng compute fees; storage và backup retention tiếp tục có phí.
- OceanBase cần phân bổ resources/tenant dù workload không luôn sử dụng hết.
- Cross-region DR có thể tốn replication/backup storage và băng thông.
- SQL Audit/DAS/SQL Explorer/SLS logs giữ quá lâu có thể tốn đáng kể.
- ACK/ECS node pools, NAT/PrivateLink/CEN/peering và network egress liên vùng.
- Backup/PITR test tạo database recovery mới; phí phát sinh cho tới khi được cleanup.
- Data migration kéo dài với full load + incremental sync và song song hai databases có thể nhân đôi chi phí tạm thời.

## 16. Thiết kế kết nối riêng, quyền SQL và bí mật

### 16.1. Nguyên tắc mạng cho ECS/ACK

Với lab RDS MySQL trong cùng Region/VPC:

1. Tạo instance DB với **network type VPC**, chọn VPC cùng ứng dụng nếu muốn kết nối private đơn giản.
2. Dùng **internal endpoint** của DB. Tránh public endpoint khi backend nằm trong cùng VPC.
3. Cấp phép **IP whitelist hoặc security group liên kết** theo tính năng engine/edition. Không thêm `0.0.0.0/0` chỉ vì kết nối đầu tiên lỗi.
4. Nếu ACK Pods có IP từ pod vSwitch/CNI, xác định **source IP thực** tới DB, không mặc định chính là IP ECS node. Cấu hình whitelist/SG theo kiến trúc CNI và kết quả thử kết nối.
5. Giới hạn egress từ app tới DB port, dùng TLS và kiểm certificate để bảo vệ data transit.
6. Khi kết nối từ VPC/Region/account khác, thiết kế VPC peering/CEN và routing/security rõ ràng, không mở DB public theo thói quen.

**Whitelist/SG cho phép network access, không cấp SQL permissions.** Ứng dụng vẫn phải có database user/pass (hoặc cơ chế auth khác hỗ trợ) và quyền tối thiểu.

### 16.2. Cấp user database đúng nghiệp vụ

Trên MySQL-compatible engine, ví dụ minh họa:

```sql
-- Chạy bởi DBA đã được ủy quyền trên DATABASE LAB, không dùng prod.
CREATE DATABASE IF NOT EXISTS course_lab
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Chỉ tạo account lab; cú pháp host/user cần điều chỉnh theo engine/managed service.
CREATE USER 'course_app'@'%' IDENTIFIED BY 'REPLACE_WITH_RANDOM_SECRET_FROM_MANAGER';

GRANT SELECT, INSERT, UPDATE, DELETE
ON course_lab.*
TO 'course_app'@'%';

-- Một user riêng cho migration DDL nên được quản trị độc lập,
-- KHÔNG cấp CREATE/DROP/ALTER cho runtime user theo mặc định.
SHOW GRANTS FOR 'course_app'@'%';
```

**Bảo mật:** chuỗi trong câu `CREATE USER` chỉ là placeholder, **không** lưu password SQL thật trong Git, ticket hoặc history shell. Trong managed RDS, khởi tạo accounts có thể thực hiện qua console theo loại standard/privileged account; không mặc định user app được quyền `CREATE USER`.

`'course_app'@'%'` là giới hạn host của user MySQL, **không thay** mạng private, RDS whitelist hoặc TLS. Với production, cân nhắc hạn chế host nếu mô hình kết nối có IP ổn định và khả thi, dùng strong password/rotation.

### 16.3. TLS và quản lý secrets

- Bật TLS/SSL trên DB engine theo hướng dẫn, cấu hình client verify certificate/hostname khi cần.
- Nếu có CA/client cert, phân phối qua cơ chế bảo mật đã duyệt; không kiểm TLS bằng cách `trustServerCertificate=true` lâu dài trên production.
- Lưu credential trong hệ quản lý secrets/KMS, cấp quyền RAM tối thiểu cho ECS/ACK role hoặc RRSA, không dùng AccessKey root.
- Không nhúng password trong image container, `application.yml` đã commit, docker args hay `kubectl describe`-visible environment log.
- Tách account migration schema, runtime reader/writer và reporting reader.
- Bật audit đối với DDL/xóa dữ liệu và quản lý retention/redaction.

## 17. Lab A — Bắt đầu bằng ApsaraDB RDS for MySQL

**Mục tiêu:** tạo một database MySQL managed trong VPC lab, kết nối từ ECS/ACK, ghi/đọc dữ liệu bằng SQL, đo latency và xác định lý do RDS là baseline so sánh.

**An toàn:** dùng account/Region lab đã được phê duyệt, dữ liệu giả, ngân sách kiểm soát. **RDS Basic Edition chỉ thích hợp làm lab** hoặc môi trường không có yêu cầu HA nghiêm ngặt; nếu muốn kiểm HA thì chọn High-availability Edition, phát sinh chi phí tương ứng.

### 17.1. Điều kiện tiên quyết

- Một VPC lab có app subnet và DB subnet trong Region hỗ trợ RDS MySQL.
- ECS lab hoặc Pod ACK có quyền kết nối mạng tới private endpoint DB.
- RAM role/operator được cấp quyền tạo/lấy thông tin RDS, database/account và whitelist theo nhu cầu.
- Kho secrets/truy cập có kiểm soát; không dùng root AccessKey.
- Budget, lịch xóa RDS/backup/endpoint sau bài tập.
- Khả năng dùng CLI `mysql` hoặc DMS trên account được cấp phép.

### 17.2. Tạo instance bằng console

Trong **ApsaraDB RDS console → Instances → Create Instance**:

1. Chọn **Engine = MySQL**, chọn version và edition được hỗ trợ trong Region.
2. Với lab nhỏ, chọn Basic để giảm phí nhưng ghi rõ **không có hot standby**; với thử HA chọn HA Edition.
3. Chọn billing **pay-as-you-go** nếu bài tập ngắn hạn, storage type/spec đủ cho dataset giả.
4. Chọn **VPC**, vSwitch và Zone hợp lệ; kiểm kết nối private từ ECS/ACK.
5. Đặt tên/tag phục vụ audit, ví dụ `project=learning-lab`.
6. **Không cấp public endpoint** trừ khi có yêu cầu được phê duyệt và kiểm soát chặt.
7. Kiểm **backup policy**, retention, encryption/TLS và quyền quản trị DB.
8. Xác nhận tạo instance và ghi **instance ID, Region, edition, engine/version, vSwitch, private endpoint** (không ghi credentials).

Giao diện console có thể thay đổi; dùng [RDS MySQL instance creation](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-an-apsaradb-rds-for-mysql-instance-1) làm hướng dẫn thao tác mới.

### 17.3. Tạo database/account và whitelist

- Trong RDS console, tạo schema `course_lab` và account `course_app`, chỉ cấp quyền đọc/ghi trên schema lab.
- Whitelist chỉ các nguồn private thực tế từ app. Với ECS có SG được quản lý, có thể liên kết SG theo tính năng RDS MySQL; nhớ SG này cho phép **mọi ECS trong SG** theo policy, không chỉ một máy.
- Dùng internal endpoint và port thực từ console. Nếu DB dùng SSL mode yêu cầu CA, tải CA từ nguồn chính thức theo Region/instance.

**Không mặc định app ACK có thể kết nối chỉ vì “cùng Region”.** Cần cùng mạng có route, source IP được whitelist và database account.

### 17.4. Kiểm kết nối bằng MySQL client

Từ ECS **có quyền trong VPC lab**:

```bash
# Đặt hostname, username thật của lab. -p sẽ nhắc mật khẩu an toàn hơn -pPASSWORD.
# --ssl-mode=VERIFY_IDENTITY cần CA trust hợp lệ/hostname chính xác theo cấu hình.
mysql \
  --host=<RDS_PRIVATE_ENDPOINT> \
  --port=3306 \
  --user=course_app \
  --password \
  --ssl-mode=VERIFY_IDENTITY \
  --ssl-ca=<PATH_TO_APPROVED_CA_CERTIFICATE> \
  course_lab
```

Nếu chưa triển khai TLS/CA đúng, **không bỏ verify trong production để cho kết nối thành công**; hoàn tất cấu hình TLS/hostname trước. Với lab sử dụng DMS thay CLI, vẫn kiểm network, DB account và audit.

Chạy các câu truy vấn kiểm tra:

```sql
SELECT DATABASE(), CURRENT_USER(), NOW();

CREATE TABLE IF NOT EXISTS enrollments (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  student_id BIGINT NOT NULL,
  course_id BIGINT NOT NULL,
  status VARCHAR(24) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_student_course (student_id, course_id),
  INDEX idx_course_status (course_id, status)
);

START TRANSACTION;
INSERT INTO enrollments (student_id, course_id, status)
VALUES (1001, 9001, 'ENROLLED');
COMMIT;

SELECT id, student_id, course_id, status
FROM enrollments
WHERE student_id = 1001 AND course_id = 9001;
```

**Lưu ý:** runtime `course_app` ở mục 16 chỉ có DML, **không có quyền CREATE TABLE**. Vì vậy block `CREATE TABLE` phải chạy qua **tài khoản migration/DBA riêng** trên database lab, sau đó dùng `course_app` để chạy các lệnh INSERT/SELECT. Không cấp DDL cho runtime chỉ để copy hết block SQL.

### 17.5. Kiểm hiệu năng và backup

- Ghi execution plan cho SELECT có filter, kiểm index đang được sử dụng.
- Chạy kiểm thử concurrency nhỏ bằng test framework được phê duyệt; không tấn công hoặc stress account production.
- Đo CPU, connections, slow SQL và disk metrics trong RDS/DAS/CloudMonitor.
- Tạo snapshot/backup theo feature RDS phù hợp, kiểm retention và thử **restore sang instance lab mới**, không overwrite DB gốc.
- Ghi thời gian từ lúc restore đến khi SQL/ứng dụng đọc đúng dữ liệu để có RTO quan sát được.
- Giải phóng RDS lab và tài nguyên liên quan khi được phép; xác nhận chính sách giữ backup sau delete.

**Tiêu chí đạt:** kết nối private + TLS hợp lệ, SQL grants hẹp, sample data đúng, backup/restore có kiểm chứng và biết khác nhau giữa Basic/HA.

## 18. Tích hợp Spring Boot/JDBC: cấu hình theo engine

### 18.1. Dùng environment/secrets thay vì mật khẩu cứng

Một cấu hình Spring Boot **tham khảo** dùng các biến môi trường/secret provider:

```yaml
spring:
  application:
    name: course-api
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_APP_USERNAME}
    password: ${DB_APP_PASSWORD}
    hikari:
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 1000
      max-lifetime: 1500000
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

Các pool parameters chỉ là **mốc lab**, phải đo theo instance max connections, số Pod/ECS, transaction duration và connection reuse. Ví dụ 30 Pods × 12 connections = **360 kết nối tối đa dự kiến cho riêng workload này**; còn phải tính ứng dụng khác, read-only pools, DBA/DMS, jobs và connections dự phòng.

**Không** bật `ddl-auto: update` trên production với database có schema quản trị chặt; migration DDL nên qua Flyway/Liquibase và quy trình change. Biến `DB_APP_PASSWORD` phải được cung cấp bằng secret store phù hợp, không đưa literal vào Helm values/Git.

### 18.2. Ví dụ connection URL theo engine

| Engine/mode | URL hình thức | Lưu ý |
|---|---|---|
| RDS MySQL | `jdbc:mysql://<RDS_HOST>:3306/course_lab` | MySQL JDBC driver, CA/TLS, charset/timezone |
| PolarDB for MySQL | `jdbc:mysql://<POLARDB_CLUSTER_ENDPOINT>:3306/course_lab` | Cluster endpoint/consistency/proxy mode phải chọn đúng |
| RDS PostgreSQL | `jdbc:postgresql://<PG_HOST>:5432/course_lab` | PostgreSQL JDBC driver, schema/search_path, SSL |
| PolarDB for PostgreSQL | `jdbc:postgresql://<POLARDB_PG_ENDPOINT>:5432/course_lab` | Kiểm extension/driver/engine version |
| OceanBase MySQL mode | JDBC URL dạng MySQL protocol tới endpoint OceanBase tenant/OBProxy | User/tenant syntax, version, mode và vendor driver requirements |
| OceanBase Oracle mode | Oracle-compatible connection theo driver/protocol nhà cung cấp hướng dẫn | Không mặc định dùng URL MySQL hoặc có đầy đủ Oracle native behavior |
| RDS SQL Server | `jdbc:sqlserver://<SQL_HOST>:1433;databaseName=course_lab` | Microsoft JDBC, encrypt/certificate và SQL Server semantics |

**Chỉ là dạng URL**, không phải endpoint hay port cam kết của mọi offer/version. Lấy host, port, user format và CA thật từ **console sản phẩm đang chạy**. Với OceanBase Marketplace, kiểm tài liệu kết nối của **nhà cung cấp OceanBase Cloud**, không sao chép host/ARN legacy.

### 18.3. Application-level safeguards

- Thiết lập connection timeout/retry cho **connection establishment** riêng với SQL query timeout.
- Chỉ retry các transaction **idempotent hoặc có token chống lặp**; nếu mất kết nối ngay sau COMMIT, trạng thái transaction có thể không rõ ràng.
- Kiểm **unique constraints**, optimistic locking và idempotency key cho thanh toán/enrollment.
- Không ghi AccessKey/password/SQL parameter nhạy cảm vào application logs.
- Sử dụng pool metrics Hikari (active/idle/pending) để phân biệt database bottleneck và app pool bottleneck.
- Với các transaction cần ngay lập tức thấy ghi mới, kiểm đường read consistency thay vì cứ tăng số RO nodes.
- Khi failover database, ứng dụng có thể cần tái kết nối, invalidate socket cũ và retry với backoff. Tránh giữ transaction nhiều phút.

## 19. Lab B — POC PolarDB for MySQL với workload đọc nhiều

**Mục tiêu:** so sánh RDS MySQL baseline với PolarDB for MySQL **trên cùng schema, dataset và traffic**, không áp dụng cho production data.

### 19.1. Chuẩn bị

- Region hỗ trợ PolarDB for MySQL engine/edition đang cân nhắc.
- Một PolarDB cluster lab, **writer + ít nhất một read-only node** nếu muốn thử read/write splitting.
- Cluster endpoint/PolarProxy cấu hình mode read/write phù hợp; private network giống app.
- Database `course_lab` và user chỉ có quyền theo bài lab.
- Dataset giống RDS: tables, row counts, indexes, charset và SQL case.
- Công cụ benchmark đã được tổ chức phê duyệt; kiểm duration/concurrency, không vượt quota/chi phí.

### 19.2. Chạy POC từng biến một

1. Với connection tới primary/writer endpoint, chạy workload giống RDS, ghi TPS/latency/errors.
2. Kết nối tới **cluster endpoint** có read/write splitting, gửi workload 80% read/20% write; đo P95/P99 và load các nodes.
3. Đọc ngay record vừa INSERT, thử **session consistency** và so với eventual; quan sát dưới connection pooling nhiều sessions.
4. Tăng một RO compute node trong lab khi sản phẩm/edition hỗ trợ; ghi time-to-ready, độ trễ và chi phí thay đổi.
5. Chạy một query JOIN/aggregate tiêu biểu để xem optimizer, temp, sort và I/O.
6. Kiểm backup/PITR và restore drill ở PolarDB lab, không chỉ test query.
7. Ghi mọi phần khác biệt: syntax, collation, trace, parameter, proxy behavior, transaction retry.
8. Dọn RO nodes/cluster lab theo policy, vì storage/backup và compute có phí riêng.

### 19.3. Checklist so sánh

| Tiêu chí | RDS MySQL baseline | PolarDB POC | Cách kết luận |
|---|---|---|---|
| P95 SELECT / UPDATE | Đo từ RDS | Đo cùng workload | Cùng SLA/network/dataset |
| Peak TPS | Đo | Đo | Không dùng số brochure |
| Read-after-write | Test | Test per consistency mode | Có đạt correctness? |
| Failover/connection recovery | Test an toàn | Test an toàn | RTO app và retry |
| Time to scale RO | Đo | Đo | Biến động trong giờ cao điểm |
| Storage growth và backup | Bill/metrics | Bill/metrics | TCO 12–36 tháng |
| SQL compatibility | Baseline | Chạy migration tests | Tính cả procedure/ORM |
| Team ops | Có quy trình | Có quy trình | Ai xử lý sự cố? |

**Bài tập không bắt buộc tạo server thật khi không có ngân sách**: có thể dùng thiết kế POC và bảng kết quả dự kiến (ghi rõ “chưa đo”), không được giả số benchmark rồi ghi thành số thực.
## 20. Lab C — Đánh giá OceanBase Cloud trong Marketplace, không mua legacy

**Mục tiêu:** học cơ chế chọn distributed relational database mà **không hướng dẫn mua mới qua kênh ApsaraDB for OceanBase đã deprecated**.

### 20.1. Phần nghiên cứu bắt buộc trước POC

1. Tìm offer **OceanBase Cloud** hiện hành trên Alibaba Cloud Marketplace theo account/Region của tổ chức.
2. Xác nhận service provider, điều kiện hợp đồng, SLA, support channel, loại deployment, billing, backup/restore, KMS/secret, network và Region coverage.
3. Kiểm yêu cầu **MySQL mode hay Oracle mode**, JDBC driver/connection endpoint/tenant user format theo OceanBase Cloud hiện hành.
4. Xác định **cluster vs tenant** và unit resource: nếu phân tách nhiều ứng dụng/khách hàng, mỗi tenant cần CPU/memory/I/O/billing plan cụ thể.
5. Kiểm cách phân vùng bảng/primary key. Benchmark cả **single-partition**, **cross-partition** và **hot-partition** workloads.
6. Xác định công cụ migration **OMS/DTS** hỗ trợ cặp nguồn/đích và engine versions hiện hành; không tự suy từ hướng dẫn legacy.
7. Đánh giá RPO/RTO multi-zone, replicas/quorum và kịch bản Region outage.
8. Lập kế hoạch export/offboarding tránh vendor lock-in nếu thay đổi sản phẩm/hợp đồng.

**Không tự thực hiện purchase** trong bài; quy trình sản phẩm mới cần sự chấp thuận thương mại và bảo mật. Nếu công ty đang có OceanBase legacy, ưu tiên kế hoạch chuyển kênh trước **01/07/2027**.

### 20.2. Bài benchmark phân tán cần có dữ liệu gì?

Ví dụ bảng `orders` với partitioning theo `tenant_id` hoặc `order_id` — tùy engine, không giả định một cú pháp partition chung cho tất cả biến thể:

- **Point lookup:** `WHERE tenant_id=? AND order_id=?`.
- **Local update:** ghi một giao dịch trong một partition.
- **Cross-tenant/report:** tổng hợp theo nhiều tenants/partitions.
- **Cross-partition transaction:** ghi nhiều bảng/partition và đánh giá commit latency.
- **Hot key:** nhiều writers cập nhật cùng một tài khoản/tồn kho.
- **Scale-out:** thêm resources/tenant units theo điều kiện sản phẩm, ghi thời gian rebalance.
- **Node loss/failover:** chỉ thử trên lab được vendor hỗ trợ với quy trình chấp thuận, không cố ý làm hỏng cluster dịch vụ thật.

Khi so OceanBase với PolarDB-X, phải so **cùng logic partition, consistency guarantee, data size, failover scope và số resources thực tế**, không so query cơ bản trên một bảng 10.000 rows rồi kết luận sản phẩm phân tán hơn là luôn nhanh hơn.

## 21. Chuyển đổi và migration: giữ tính đúng đắn trước tốc độ

### 21.1. Những con đường thường gặp

| Nguồn | Đích ứng viên | Công cụ/cách đi |
|---|---|---|
| Self-managed MySQL → RDS MySQL | Giữ MySQL | Full data import + binary log incremental qua DTS/engine tool theo hỗ trợ |
| RDS MySQL → PolarDB for MySQL | Giữ hệ sinh thái MySQL | Migration/upgrade procedure chính thức, DTS/clone path tùy edition |
| RDS PostgreSQL → PolarDB for PostgreSQL | Giữ PG ecosystem | Schema compatibility, full/incremental tool được hỗ trợ |
| Oracle → PolarDB PG Oracle-compatible | Chuyển Oracle syntax | Compatibility assessment, schema/procedure conversion và thử nghiệm |
| MySQL/Oracle → OceanBase Cloud | Distributed/compatible mode | OceanBase OMS hoặc DTS theo **matrix hỗ trợ hiện hành**, vendor migration plan |
| RDS MySQL → PolarDB-X | MySQL sang distributed | DTS và đánh giá partition/distributed SQL |

Tài liệu **Data Transmission Service (DTS)** thường xuyên thay đổi matrix nguồn/đích và tính năng full load/incremental/CDC; kiểm [supported database types](https://www.alibabacloud.com/help/en/dts/product-overview/supported-databases/) trước khi thiết kế. OMS của OceanBase có phiên bản/loại task riêng; không mặc định mọi case cross-version/cross-cloud đều hỗ trợ.

### 21.2. Quy trình chuẩn từ assessment đến cutover

```mermaid
flowchart TD
    A["Inventory source DB\nengine, schema, data, SPs, jobs"] --> B["Compatibility assessment\nSQL dialect, types, drivers, extensions"]
    B --> C["Create destination lab\nprivate VPC, IAM, TLS, backups"]
    C --> D["Schema migration\nindexes, constraints, permissions"]
    D --> E["Full data load\nchecksums and row counts"]
    E --> F["Incremental sync / CDC\nmonitor lag and DDL"]
    F --> G["Shadow reads / integration tests\nlatency + business invariants"]
    G --> H{"Data checksum/lag/\nSLO acceptable?"}
    H -->|"No"| I["Investigate and repeat POC"]
    I --> E
    H -->|"Yes"| J["Cutover window\npause writes / drain + final sync"]
    J --> K["Switch endpoint/config\ncanary traffic"]
    K --> L{"Smoke, error rate,\nconsistency PASS?"}
    L -->|"No"| M["Rollback strategy\nreconcile writes, avoid silent data loss"]
    L -->|"Yes"| N["Observe + close\nkeep source read-only per retention"]
```

### 21.3. Những thứ phải xác minh khi chuyển engine

- **Schema:** data types, nullability, default values, identity/auto-increment/sequence, indexes, foreign keys, case sensitivity.
- **SQL dialect:** JSON, window functions, CTE, upsert semantics, DDL syntax, stored procedures/functions, triggers.
- **Encoding/timezone:** UTF8MB4, timezone, locale, collation và thứ tự sort.
- **Transaction:** isolation level, lock waits, deadlocks, retry/commit semantics, XA/distributed transactions khi cần.
- **Data transfer:** row counts, checksums theo phân đoạn, primary keys, duplicate detection, large BLOBs.
- **CDC:** binlog/WAL/log retention, replication lag, DDL compatibility, out-of-order events và data type casts.
- **Application:** JDBC driver, ORM dialect, HikariCP, TLS, secrets, read/write splitting, health checks.
- **Operational:** backups/PITR, encryption/KMS, Region/SLA, audit, monitoring, incident escalation.
- **Business:** idempotency, reconciliation, invoices/payments correctness, cross-service events.

**Không chỉ so COUNT(*).** Hai bảng có cùng số dòng có thể vẫn mất hoặc sai dữ liệu. Với dữ liệu quan trọng, đối chiếu checksum/hashes theo partition/ranges và invariants nghiệp vụ, cộng với sampling kiểm nội dung và uniqueness.

### 21.4. Cutover và rollback dữ liệu không đơn giản

Trước cutover:

1. Đảm bảo full + incremental sync bắt kịp và không có unhandled DDL.
2. Chọn cửa sổ giảm traffic, tạm dừng writers hoặc chuyển trạng thái read-only theo runbook.
3. Ghi **last source transaction/log position** và source/target checksums.
4. Đổi endpoint/secrets bằng config versioned, restart/reload app theo chiến lược rolling.
5. Gửi smoke requests và kiểm paid transaction/enrollment invariants.
6. Theo dõi error budget/latency/locks/replica lag sau cutover.
7. Giữ nguồn ở chế độ bảo toàn phù hợp theo thời hạn đã duyệt, không xóa ngay để giảm phí.

Nếu target đã nhận **writes mới** rồi quay ngược sang source cũ, những writes đó **không tự quay về source**. Phải có kế hoạch reverse sync, outbox replay, transaction idempotency hoặc chọn biện pháp khôi phục có phê duyệt; không chỉ sửa DNS rồi coi là rollback.

## 22. Giám sát và vận hành theo từng dịch vụ

| Metric hoặc sự kiện | Tại sao quan trọng? | RDS / PolarDB / OceanBase cần chú ý |
|---|---|---|
| CPU, memory, working set | Saturation, OOM, buffer misses | Instance/node/tenant scope khác nhau |
| QPS/TPS, p95/p99 SQL latency | Hiệu năng người dùng thực | Gắn SQL fingerprint và query class |
| Active connections/pool wait | Connection storms, pool exhaustion | Primary/proxy/tenant connection limit |
| Slow SQL/plan changes | Index, optimizer và biến động statistics | DAS/SQL Explorer/OceanBase SQL diagnostics |
| Locks/deadlocks | Transaction contention | Long transaction, hotspot/cross-partition |
| Read replica lag/consistency waits | Stale read hoặc read blocked | RDS RO, PolarDB proxy, OceanBase replicas theo mode |
| Storage fullness, IOPS, latency | Nguy cơ throttling/không ghi được | Data/log/temp/backup có cách tính khác |
| Backup/log gaps, restore age | RPO thực tế có đạt không? | Backup jobs + PITR logs |
| HA failover and endpoint changes | App có reconnect được không? | Failover timeline và JDBC errors |
| Security/audit | DDL grants, public endpoint, whitelist changes | RAM/DB roles, ActionTrail, SQL audit |
| Billing spikes | Scale/RO/backup/proxy/tenant allocation | Cost Center + Marketplace invoice |

### 22.1. Dashboard tối thiểu để chọn sản phẩm

Đối với một POC, tạo bảng theo time window:

```text
Workload: course-api [git commit, schema version, load profile]
Product/Edition: [RDS MySQL HA / PolarDB MySQL / OceanBase Cloud]
Region/AZ/VPC: [lab]
Instance/Cluster configuration: [CPU/RAM/node count/storage class]
Database dataset: [row counts, data GiB, index GiB]
Peak TPS / QPS: [...]
SQL p50 / p95 / p99: [...]
Connection pool wait p95: [...]
Read-after-write correctness: PASS/FAIL
RPO (measured/assumed): [...]
RTO restore/failover (measured): [...]
Monthly compute/storage/backup/network cost: [...]
Compatibility blockers: [...]
Operator and support owner: [...]
Decision / next test: [...]
```

**Không đưa user data, IP private, secret, connection credentials hoặc toàn SQL có PII vào báo cáo public.**

## 23. Troubleshooting: chọn đúng lớp lỗi trước khi đổi database

| Triệu chứng | Lớp lỗi khả dĩ | Chẩn đoán |
|---|---|---|
| JDBC timeout khi vừa tạo RDS | VPC/route/whitelist/SG | Kiểm Region, same-VPC/private endpoint, source IP và port |
| `Access denied for user` | Database account/grants | User/host/password/schema/role; không cấp RAM admin để sửa |
| Có RAM quyền RDS nhưng không chạy SELECT | Khác quyền cloud và SQL | Tạo database user với grants đúng |
| SQL báo syntax error sau migration | Compatibility/driver/version | So DDL, dialect, function/procedure, charset |
| SELECT sau INSERT không thấy dữ liệu | Read replica lag/proxy mode | Kiểm read consistency, writer route, transaction/session |
| RDS HA secondaries không đọc được | Hiểu nhầm standby vs RO | Dùng read-only instance hoặc Cluster Edition phù hợp |
| PolarDB RO nodes idle dù SELECT nhiều | Cluster endpoint/proxy/transaction routing | Kiểm connection endpoint và read/write mode |
| CPU thấp nhưng p99 latency tăng | Locks/IOPS/network/connection pool | Slow SQL, lock waits, disk latency, pool pending |
| Sau scale-out DB, ứng dụng vẫn chậm | Query plan/hot row/partition | Benchmark SQL và indexes, không chỉ tăng nodes |
| OceanBase một partition nóng | Partition key/data skew | Kiểm distribution, partition policy, node/tenant load |
| OceanBase MySQL/Oracle mode lỗi procedure | Tính tương thích không hoàn toàn | Porting tests, SQL compatibility assessment |
| OceanBase không thấy nút mua legacy | Kênh sản phẩm đã retired cho đơn hàng mới | Dùng OceanBase Cloud Marketplace, kiểm hợp đồng |
| Restore database thành công nhưng API lỗi | Schema/app version, data ngoài DB | Kiểm Flyway/schema, OSS/events và network |
| Sau failover, app giữ connection cũ | Pool stale socket/DNS cache | Connection validation, safe retry/backoff |
| Đột biến 403 khi app đọc OSS từ Pod | RAM/OSS, không nhất thiết DB | Kiểm RRSA/STS/bucket policy riêng |
| DB quá tải do hơn 1.000 Pod connections | Pool sizing / node count | Tính total maximum Hikari connections |
| Chuyển sang PolarDB chi phí tăng | Thêm RO nodes/backup/SQL Explorer | Billing breakdown và quyền add-ons |
| OceanBase tenant nghẽn dù cluster còn tài nguyên | Tenant resource limits/hotspots | Tenant quotas, cross-partition query |
| DTS/OMS lag không về 0 trước cutover | Source write rate, logs/network/DDL | Kiểm task errors, throughput, data validation |

**Không coi chuyển từ RDS sang PolarDB/OceanBase là bản vá cho một SQL thiếu index.** Phân tích execution plan và cardinality trước.

## 24. Ma trận kiểm thử lựa chọn database

| Test | Trường hợp | Kết quả cần chứng minh |
|---|---|---|
| T1 | App MySQL thông thường, ít dữ liệu và tải vừa | RDS MySQL HA đáp ứng SLO, không cần phân tán |
| T2 | App bắt buộc SQL Server | RDS SQL Server là ứng viên native, không coi PolarDB MySQL thay thế |
| T3 | RDS Basic bị mất node | Không có hot standby như HA Edition |
| T4 | RDS HA secondary được đem phục vụ SELECT trực tiếp | Không hợp lệ với RDS MySQL HA; cần RO instance/Cluster |
| T5 | PolarDB MySQL cluster chỉ có writer, không có RO node | Không giả định có read split ra RO |
| T6 | PolarDB RO under heavy reads | Đo throughput tăng và cost compute tăng |
| T7 | Transaction vừa COMMIT nhưng read đi RO lag | Có thể stale; cần consistency policy |
| T8 | PolarDB for PostgreSQL chứa extension quan trọng | Kiểm extension compatibility trước khi chọn |
| T9 | PolarDB PG Oracle-compatible nhận PL/SQL đặc thù | Cần POC, không suy 100% native Oracle |
| T10 | PolarDB-X distributed workload ít write, nhiều cross-shard joins | Đo overhead thay vì dựa nhãn scale |
| T11 | OceanBase MySQL tenant được cấp ít CPU | Tenant limit có thể nghẽn dù cluster còn tài nguyên |
| T12 | OceanBase partition key tạo hot partition | Phân bố tải không đồng đều, cần redesign |
| T13 | OceanBase Cloud tìm qua database portal legacy 2026 | Không dùng kênh mua cũ; kiểm Marketplace |
| T14 | OceanBase legacy chưa có chuyển kênh sau 2026 | Cần kế hoạch trước lịch 2027 |
| T15 | RDS private endpoint, whitelist thiếu IP ứng dụng | Kết nối bị từ chối/timed out |
| T16 | DB user chỉ có SELECT, thử DELETE | Bị từ chối theo SQL grants |
| T17 | RAM user có quyền quản trị RDS nhưng DB user không có | Không tự có quyền truy vấn SQL |
| T18 | Database HA failover trong lab có phê duyệt | App reconnect/retry và RTO đo được |
| T19 | Xóa nhầm dữ liệu rồi replica đồng bộ | Replica không phải backup; PITR phục hồi |
| T20 | Restore PITR vào DB mới | Kiểm schema, row hashes và ứng dụng |
| T21 | Migrate MySQL → PolarDB, count rows bằng nhau | Chưa đủ; test checksum + data invariants |
| T22 | Đổi DB endpoint, target đã nhận writes mới rồi rollback | Cần reverse sync/reconciliation |
| T23 | 30 Pods với Hikari max=12 | Tính đủ capacity tối đa ~360 connections |
| T24 | SQL query p99 vượt SLO trên cả 3 dịch vụ | Query tuning có thể là đáp án, không chọn tên sản phẩm |
| T25 | Region mới thiếu một edition/storage type | Không ghi khả dụng trước khi kiểm console/docs |
| T26 | Price per vCPU rẻ nhưng p95 SQL chậm | So TCO trên giao dịch thành công |
| T27 | Cross-region DR được chọn | Thử khôi phục DB, VPC/network, IAM, application |
| T28 | Backup tồn tại nhưng chưa restore test | Chưa chứng minh RTO/khả năng khôi phục |
| T29 | Database dùng nhiều mã hóa/cert/secret | Kiểm TLS, KMS, rotation và scoped access |
| T30 | Workload báo cáo nặng ảnh hưởng OLTP | Thử read replica/HTAP/warehouse và kiểm isolation |

**Các test T3/T18/T19/T22/T27 chỉ chạy trên môi trường lab được cấp phép**, không gây mất node, xóa bảng hoặc chuyển đổi production để “chứng minh”.

## 25. Bài tập tình huống tổng hợp — ra quyết định có bằng chứng

**Bối cảnh:** một nền tảng quản lý đào tạo có 600.000 học viên, lưu enrollment/progress/invoice trong MySQL 8.0, khối dữ liệu 800 GiB, tăng 20% mỗi năm. Ứng dụng chạy Spring Boot trên ACK, file tài liệu nằm trên OSS. Mỗi ngày có giờ cao điểm 10 lần lưu lượng bình thường, trong đó nhiều yêu cầu đọc danh sách khóa học, còn thanh toán cần transaction chính xác. Đội kỹ thuật gồm bốn backend developers và một platform operator; chưa có DBA chuyên sâu về partition/sharding.

### 25.1. Quy trình lựa chọn

1. **Baseline:** thu thập QPS/TPS/P95/P99/replica lag hiện tại và thống kê top SQL hot queries.
2. **Đánh giá RDS MySQL HA/Cluster:** có đủ throughput và RPO/RTO không? Cần read-only instances không?
3. **Đánh giá PolarDB for MySQL:** triển khai POC shared-storage + 1–2 RO nodes, thử session/global consistency và scale theo peak.
4. **Đánh giá PolarDB-X/OceanBase:** chỉ đưa vào shortlist nếu có yêu cầu scale write thật hoặc multi-tenant phân tán; cần partition-key assessment.
5. **Nếu xét OceanBase:** kiểm marketplace offer, provider support, SLA, Region và roadmap 2027; không tạo kế hoạch mua mới ở cổng ApsaraDB OceanBase legacy.
6. **Thiết kế private network:** ACK pod egress, DB whitelist, TLS, secrets, RAM/DB grants.
7. **Migration:** compatibility test với Flyway, Hibernate và các transactions thực tế; test CDC/dual-run và rollback kế hoạch.
8. **Benchmark:** tải bình thường, peak x10 và failover, so cùng dataset/constraints, đủ thời gian warm-up.
9. **TCO:** tính compute/RO/storage/backup/proxy/egress/ops/migration trong 12–36 tháng.
10. **Quyết định:** chọn phương án đơn giản nhất đáp ứng SLO, ghi rõ điều kiện cần nâng cấp trong 6–12 tháng.

### 25.2. Mẫu decision scorecard

Tổ chức định trọng số tùy ưu tiên, ví dụ:

| Tiêu chí | Trọng số tham khảo | RDS | PolarDB | OceanBase Cloud |
|---|---:|---|---|---|
| Compatibility MySQL/ORM | 25% | Đo từ test | Đo từ test | Đo từ test |
| P95/P99 latency & TPS | 25% | Benchmark | Benchmark | Benchmark |
| HA/PITR/RPO/RTO | 20% | Kiểm edition | Kiểm topology | Kiểm offer/tenant/replica |
| TCO 3 năm | 20% | Báo giá + Ops | Báo giá + Ops | Marketplace + support |
| Team expertise/migration | 10% | Ước lượng | Ước lượng | Ước lượng |

Điểm số không được tự điền theo danh tiếng sản phẩm. Dùng kết quả có nguồn và ghi **“Chưa thử”** nếu thiếu bằng chứng. Với workload giả định này, **RDS MySQL HA/Cluster hoặc PolarDB MySQL** là shortlist hợp lý trước khi triển khai thử nghiệm phân tán.

### 25.3. Nội dung báo cáo đề xuất

```text
Decision ID / date:
Workload: course-api / Spring Boot
Current engine: MySQL 8.0 / schema version
Data & growth: 800 GiB / 20% per year (hypothetical)
Business SLO: RPO=..., RTO=..., p95 SQL=..., error budget=...
Peak read/write/TPS, concurrency:
Candidate engines + edition/Region:
Connection mode: VPC/private/TLS/whitelist
SQL compatibility: PASS/FAIL / blockers
Read consistency: eventual/session/global/primary as tested
HA and restore drill: measured RTO/RPO
Benchmarks: workload, tool, dataset, p95/p99, throughput
TCO: compute, storage, backups, proxy, network, migration, support
Security: RAM/database roles, KMS, secrets, audit
Vendor/channel: OceanBase Cloud Marketplace vs deprecated legacy
Decision and rationale:
Rollback/exit strategy:
Owner / next review:
```

## 26. Câu hỏi tự kiểm tra

1. **ApsaraDB RDS hỗ trợ native những engine nào?** MySQL, PostgreSQL, SQL Server và MariaDB theo dịch vụ/Region.
2. **RDS MySQL Basic khác HA Edition ở đâu?** Basic có một node, không có hot standby; HA có primary/secondary cho failover.
3. **Secondary của RDS MySQL HA có phục vụ SELECT trực tiếp không?** Không; dùng read-only instance riêng hoặc edition thích hợp.
4. **PolarDB for MySQL thường mở rộng đọc như thế nào?** Thêm read-only compute nodes sau cluster endpoint/proxy và shared storage.
5. **PolarDB for MySQL centralized có tự phân tán write trên nhiều shards không?** Không; đó là bài toán khác, xem PolarDB-X/distributed.
6. **PolarDB-X và OceanBase có cùng công nghệ engine không?** Không. Cả hai có phân tán nhưng khác kiến trúc/SQL semantics và vendor model.
7. **OceanBase có những compatibility modes chính nào?** MySQL và Oracle; cần test mức độ tương thích thực tế.
8. **Tenant trong OceanBase là gì?** Đơn vị cô lập logic tài nguyên/database trong cluster, không đơn giản là một user SQL.
9. **Có thể mua mới ApsaraDB for OceanBase từ database portal cũ năm 2026 không?** Không theo lộ trình đã công bố; xét OceanBase Cloud qua Marketplace.
10. **Mốc nào ApsaraDB for OceanBase ở kênh cũ được thông báo dừng hoàn toàn?** Ngày **01/07/2027**.
11. **Read replica có thay thế backup khi xóa nhầm dữ liệu không?** Không; lỗi cũng có thể được replicate, cần backup/PITR.
12. **PITR khác failover ở đâu?** PITR phục hồi tại mốc lịch sử; failover đưa dịch vụ hoạt động qua node khác.
13. **Vì sao connection count của Spring Boot không chỉ bằng số backend endpoints?** Mỗi Pod/instance có pool riêng, cần nhân tổng số replicas/pool size.
14. **Cấp RAM RDS FullAccess cho Pod có cấp quyền SELECT trong database không?** Không; cloud IAM khác SQL grants.
15. **Đã ở cùng VPC thì tự connect RDS được chưa?** Chưa; còn whitelist/SG, route, user/password, TLS và endpoint.
16. **Một query SELECT sau INSERT đọc từ RO có chắc thấy row mới ngay không?** Không nếu replica lag; cần consistency policy.
17. **Tại sao chọn database theo giá/vCPU dễ sai?** Kiến trúc engine, IOPS, cache, query plans và concurrency khác nhau.
18. **Có thể tin câu marketing “100% compatible” mà bỏ qua migration tests không?** Không; phải kiểm engine version, SQL dialect, procedures, ORM và data correctness.
19. **Một database distributed có nhất thiết nhanh hơn RDS cho mọi ứng dụng nhỏ không?** Không; cross-shard overhead có thể làm chậm.
20. **Khi đã ghi dữ liệu ở target sau cutover, có thể đổi endpoint về source để rollback không?** Không an toàn nếu chưa có reverse sync hoặc reconciliation.
21. **OceanBase legacy docs ghi Deprecated có nghĩa OceanBase Database ngừng tồn tại?** Không; thay đổi kênh mua/hỗ trợ, OceanBase Cloud vẫn được cung ứng theo Marketplace.
22. **Khi nào cần đánh giá data warehouse thay vì cả ba RDBMS?** Khi workload chủ yếu là analytics/OLAP quét lớn và cần tách khỏi transaction serving.

## 27. Tài liệu tham khảo chính thức (đối chiếu đến 29/11/2026)

Các liên kết được chọn để người học kiểm chứng những khẳng định quan trọng. Trước khi triển khai production, cần kiểm lại nội dung engine/Region/edition và thông báo thương mại hiện hành:

1. [ApsaraDB RDS — Product overview](https://www.alibabacloud.com/help/en/rds/product-overview/what-is-apsaradb-rds-what-is-apsaradb-rds): engines MySQL, PostgreSQL, SQL Server, MariaDB; vận hành managed.
2. [ApsaraDB RDS — Editions](https://www.alibabacloud.com/help/en/rds/product-overview/product-editions): Basic vs HA vs Cluster, secondary readable.
3. [ApsaraDB RDS — RDS MySQL High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition): primary/secondary và automatic failover.
4. [ApsaraDB RDS — Billing overview](https://www.alibabacloud.com/help/en/rds/product-overview/billing-overview): subscription, pay-as-you-go, serverless theo sản phẩm.
5. [ApsaraDB RDS — Create a MySQL instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-an-apsaradb-rds-for-mysql-instance-1): engine/version, VPC, vSwitch và storage.
6. [ApsaraDB RDS — Connect using CLI](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-a-client-or-cli-to-connect-to-an-apsaradb-rds-for-mysql-instance): private endpoint, whitelist, MySQL client.
7. [ApsaraDB RDS — Security group](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-security-group): liên kết ECS SG với RDS, giới hạn kết nối.
8. [PolarDB — Product overview](https://www.alibabacloud.com/help/en/polardb/product-introduction): MySQL/PostgreSQL/Oracle-compatible, PolarDB-X và kiến trúc.
9. [PolarDB — Quick Start 2026](https://www.alibabacloud.com/help/en/polardb/getting-started): phiên bản và trường hợp sử dụng.
10. [PolarDB — MySQL cluster endpoints](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/connection-connection-endpoints): primary vs cluster endpoint.
11. [PolarDB — MySQL consistency levels](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/consistency-levels): eventual/session/global.
12. [PolarDB — PolarDB-X overview](https://www.alibabacloud.com/help/en/polardb/polardb-for-xscale/what-is-polardb-for-xscale): distributed/shared-nothing kiến trúc và write scale-out.
13. [PolarDB — Billable items](https://www.alibabacloud.com/help/en/polardb/polardb-for-postgresql/billable-items-3): compute, storage, backup, audit.
14. [OceanBase — ApsaraDB for OceanBase migration notice (30/12/2024)](https://www.alibabacloud.com/en/notice/service_update_apsaradb_for_oceanbase_moving_to_alibaba_cloud_marketplace_435): timeline chuyển sang Marketplace và dừng kênh cũ 2027.
15. [OceanBase — Channel migration guide](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/oceanbase-switch-from-aliyun-official-website-channel-to-cloud-market): thay đổi quản lý và hỗ trợ.
16. [OceanBase — Database features (legacy technical docs)](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/product-introduction-features): distributed transactions, replicas/Paxos, HTAP, multi-tenant, SQL compatibility.
17. [OceanBase — Tenant architecture](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/new-tenant): tenant isolation, CPU/memory/I/O.
18. [OceanBase — Backup overview (legacy technical docs)](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/backup-and-restoration-overview): backup/restore và giới hạn theo instance type.
19. [Alibaba Cloud DTS — Supported databases and tasks](https://www.alibabacloud.com/help/en/dts/product-overview/supported-databases/): kiểm matrix migration/sync và data validation.
20. [Alibaba Cloud DTS — Feature updates 2026](https://www.alibabacloud.com/help/en/dts/product-overview/2026): thay đổi links/engine versions.
21. [Alibaba Cloud — Pricing](https://www.alibabacloud.com/pricing): ước tính theo Region/SKU, không thay báo giá OceanBase Cloud Marketplace.

**Ghi nhớ:** **RDS** thường là điểm khởi đầu gọn và hiệu quả khi ứng dụng cần engine SQL quen thuộc cùng HA/PITR; **PolarDB** phù hợp khi cần cloud-native elasticity, shared-storage/read scaling hoặc một biến thể distributed cụ thể; **OceanBase Cloud** đáng đánh giá khi bài toán cần distributed write/multi-tenancy/HTAP và có nguồn lực đánh giá tương thích, vận hành, chi phí cùng kênh Marketplace. Không chọn chỉ bằng nhãn “cloud-native” hoặc “distributed”: phải dựa trên **workload đo được, tính đúng đắn dữ liệu, RPO/RTO, khả năng vận hành và tổng chi phí sở hữu**.
