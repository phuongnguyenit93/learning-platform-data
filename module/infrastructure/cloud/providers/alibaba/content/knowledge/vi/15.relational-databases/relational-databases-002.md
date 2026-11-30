# Chọn engine, phiên bản và cấu hình database instance trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học tìm hiểu cách xây dựng và vận hành ứng dụng Alibaba Cloud, từ tài khoản và phân quyền, mạng VPC/ECS/OSS tới cơ sở dữ liệu, container, serverless, tích hợp sự kiện, giám sát, bảo mật và kiểm soát chi phí. Bài thuộc chương **Cơ sở dữ liệu quan hệ** này hướng dẫn một quyết định có tác động lâu dài: **chọn đúng database engine, phiên bản và cấu hình ApsaraDB RDS instance trước khi đưa ứng dụng vào sử dụng**.

Ví dụ xuyên suốt là một **nền tảng học trực tuyến** viết bằng Spring Boot, lưu thông tin học viên, khóa học, đăng ký và thanh toán. API chạy trên ECS hoặc ACK, video/ảnh nằm trong OSS, còn dữ liệu có quan hệ và cần **giao dịch ACID** nằm trong database. Hệ thống yêu cầu dữ liệu không mất khi một node hỏng, database không mở công khai không cần thiết, có phục hồi tới mốc thời gian, hoạt động ổn định khi tải tăng và chi phí dự đoán được.

**ApsaraDB RDS** là dịch vụ cơ sở dữ liệu quan hệ được quản lý. Tùy engine/edition, Alibaba Cloud hỗ trợ nhiều nhiệm vụ nền tảng như cấp phát instance, thay thế phần cứng, sao lưu, failover, giám sát và nâng cấp. Tuy nhiên **dịch vụ quản lý không thay thế trách nhiệm của ứng dụng**: thiết kế schema, index, transaction, connection pool, quyền tài khoản, kiểm thử khôi phục và quản trị chi phí.

> **Nguyên tắc:** chọn database dựa trên **tương thích ứng dụng + mục tiêu RPO/RTO/SLO + tải thực tế + yêu cầu vùng dữ liệu + tổng chi phí**. Đừng chọn instance chỉ theo số vCPU hoặc mức giá thấp nhất; sai engine/major version/Region có thể phải di chuyển dữ liệu để sửa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **database engine**, **engine major/minor version**, **RDS instance**, **logical database**, **database account**, **primary/standby/read-only nodes** và **endpoint**.
2. So sánh **ApsaraDB RDS for MySQL, PostgreSQL, SQL Server và MariaDB**; biết khi nào cần đánh giá **PolarDB** hoặc tự quản trị DB trên ECS thay vì RDS.
3. Chọn phiên bản theo **vòng đời hỗ trợ, driver/JDBC/ORM, SQL syntax, extension, charset/collation, lộ trình nâng cấp và tương thích dữ liệu**.
4. So sánh **Basic**, **High-availability** và **Cluster Edition** theo engine/tính năng thực tế, tránh nhầm standby với read replica.
5. Chọn **Region/Zone**, VPC/vSwitch, endpoint, whitelist/security group và phương án kết nối riêng tư từ ECS/ACK.
6. Đánh giá **general-purpose, dedicated, CPU, RAM, max connections, IOPS, throughput, storage class và capacity**.
7. Thiết lập **backup/PITR**, bảo vệ dữ liệu, SSL/TLS, encryption, account quyền tối thiểu, maintenance window và parameter templates.
8. Lập dự toán chi phí **subscription, pay-as-you-go, serverless RCU** (nếu engine/Region hỗ trợ), backup/storage, read replicas, network và giám sát.
9. Thực hành tạo một RDS MySQL instance lab, cấu hình DB/account, kết nối private, chạy SQL, xem metrics và kiểm tra kế hoạch cleanup.
10. Thiết kế bảng lựa chọn có tiêu chí rõ ràng, dự đoán những thay đổi nào có thể resize trực tiếp và những thay đổi nào cần **migration**.

## 2. Những khái niệm phải phân biệt trước khi mua RDS

| Khái niệm | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| **Engine** | Phần mềm DBMS và tập chức năng SQL | MySQL, PostgreSQL, SQL Server, MariaDB |
| **Major version** | Dòng tính năng/tương thích lớn của engine | MySQL 8.0 và 8.4 là hai major khác nhau |
| **Minor/kernel version** | Bản vá, engine build và sửa lỗi theo dòng major | AliSQL minor version được RDS quản lý |
| **RDS instance** | Tài nguyên quản lý CPU/RAM, storage, network, HA, backup | `learning-db-prod` |
| **Logical database** | Không gian schema/dữ liệu nằm **bên trong** instance | `learning_app` |
| **Account/user** | Danh tính SQL xác thực và cấp quyền trong DB | `learning_app_user` |
| **Primary** | Node nhận write cho một kiến trúc primary-based | RDS primary của ứng dụng |
| **Standby/secondary** | Node dự phòng để failover, **không mặc định phục vụ read** | Secondary trong High-availability Edition |
| **Read-only instance/replica** | Tài nguyên phục vụ đọc theo engine/edition, có thể trễ | Analytics/dashboard read scaling |
| **Endpoint** | DNS hostname và port dùng để kết nối | `rm-...mysql.rds.aliyuncs.com:3306` |
| **VPC/vSwitch** | Mạng riêng và subnet ở một Zone | VPC của ECS/ACK, vSwitch đặt RDS |
| **Backup/PITR** | Bản dữ liệu + log để phục hồi | Khôi phục trước thao tác xóa nhầm |

**Không nhầm RDS instance với một database.** Một instance thường có thể chứa nhiều logical databases, nhưng chúng **chia sẻ** CPU/RAM/IO/điểm lỗi ở instance đó. Một instance HA có primary/standby cũng **không có nghĩa tự động thành hai primary có thể đồng thời ghi**.

### 2.1. RDS nằm ở đâu trong kiến trúc ứng dụng?

~~~mermaid
flowchart TB
  CLIENT["Web / Mobile"] --> GW["ALB/API Gateway"]
  GW --> APP["Spring Boot trên ECS/ACK"]
  APP -->|"Private endpoint + TLS + SQL account"| RDS["ApsaraDB RDS — Primary"]
  RDS -->|"Replication HA (engine/edition dependent)"| STANDBY["Standby / secondary"]
  RDS -->|"Read replication, nếu được hỗ trợ"| READ["Read-only instance(s)"]
  APP -->|"Object API"| OSS["OSS: videos, images, documents"]
  RDS --> BACKUP["Data backup + log/PITR"]
  MON["CloudMonitor / RDS metrics / audit"] -.-> APP
  MON -.-> RDS
~~~

**Phân tách trách nhiệm:** file lớn, media, object phục vụ CDN thuộc OSS; bản ghi học viên, đơn hàng, giao dịch và quan hệ thuộc RDS. Đừng lưu toàn bộ video vào BLOB của DB chỉ để đơn giản hóa thao tác upload; việc đó có thể tăng kích thước backup, I/O và chi phí không cần thiết.

### 2.2. Managed RDS, PolarDB hay DB tự quản trị trên ECS?

| Lựa chọn | Khi cân nhắc | Trách nhiệm/đổi lại |
| --- | --- | --- |
| **ApsaraDB RDS** | Ứng dụng SQL chuẩn, cần backup/HA, ít muốn quản trị OS/DB kernel | Chọn engine, edition, network, account, schema, tuning; có quota/tính năng theo edition |
| **PolarDB** | Cần đánh giá kiến trúc cloud-native, tách compute-storage, throughput/đọc lớn hoặc scale khác RDS | Mô hình billing/compatibility và vận hành riêng, không xem là “RDS chỉ đổi tên” |
| **DB trên ECS** | Cần plugin/quyền OS/custom build rất đặc thù mà RDS không hỗ trợ | Tự chịu HA, backup/PITR, patch, security, failover, scaling và monitoring |
| **Dịch vụ NoSQL** | Dữ liệu không cần mô hình quan hệ/SQL như workload document/key-value đặc thù | Thay đổi consistency, schema, transaction và query model |

**Quy tắc:** bắt đầu bằng **RDS** nếu muốn SQL managed service thông thường. Chỉ chuyển PolarDB hoặc self-managed khi có **yêu cầu đo được** vượt khả năng cấu hình RDS đang sẵn có.

## 3. Chọn engine theo tương thích và nghiệp vụ

### 3.1. Bốn engine RDS chính

Theo danh mục **ApsaraDB RDS** cập nhật năm 2026, dịch vụ hỗ trợ **MySQL, PostgreSQL, SQL Server và MariaDB**. Không phải mọi engine/major/edition xuất hiện ở mọi Region hoặc cùng mức giá.

| Engine | Phù hợp với | Năng lực thường được quan tâm | Lưu ý trước khi quyết định |
| --- | --- | --- | --- |
| **RDS MySQL** | Spring Boot/JPA, PHP, ứng dụng web/OLTP quen MySQL | InnoDB transaction, rộng hệ sinh thái MySQL, read-only scaling theo edition | Kiểm tra charset `utf8mb4`, collation, SQL mode, major version, edition |
| **RDS PostgreSQL** | Ứng dụng cần SQL phong phú, dữ liệu quan hệ phức tạp, JSONB, PostGIS nếu được hỗ trợ | CTE/window functions, JSONB, extension ecosystem, transactional DDL | Xác nhận **extension được RDS hỗ trợ**, collation, major version và engine privileges |
| **RDS SQL Server** | Hệ thống .NET/T-SQL, cần tương thích SQL Server, báo cáo/ERP dùng Microsoft stack | T-SQL, SQL Server features theo **Standard/Enterprise/Web**, HA theo edition | License, edition và phiên bản quyết định tính năng/giới hạn/chi phí |
| **RDS MariaDB** | Ứng dụng đã dùng MariaDB, cần tương thích cú pháp/phương thức driver hiện hành | SQL kiểu MariaDB, storage engines và ecosystem riêng | **Không giả định** MariaDB và MySQL 8.x tương thích hoàn toàn; kiểm tra drivers/migration |

### 3.2. Ma trận lựa chọn theo yêu cầu

| Yêu cầu thực tế | Gợi ý bắt đầu | Lý do |
| --- | --- | --- |
| Microservice Spring Boot với CRUD, join, transaction | MySQL hoặc PostgreSQL | Cả hai hỗ trợ SQL/ACID; chọn theo stack và kiến thức đội ngũ |
| Ứng dụng đang chạy PostgreSQL có JSONB/extension | PostgreSQL tương thích major | Tránh viết lại query/extension |
| Hệ thống .NET đã đầu tư T-SQL/stored procedures | SQL Server | Không thể chuyển sang MySQL/PostgreSQL chỉ bằng đổi JDBC URL |
| Hệ thống legacy MariaDB có tính năng riêng | MariaDB | Tránh sai khác giữa MariaDB và MySQL hiện đại |
| Phân tích số liệu đọc rất lớn, vượt một primary | RDS read scaling hoặc đánh giá PolarDB/analytics | Tách read queries và kiểm tra replica lag |
| Ứng dụng yêu cầu plugin DB tùy chỉnh không có trên managed service | Rà soát RDS support; nếu bắt buộc thì đánh giá ECS | RDS giới hạn quyền OS/superuser và extension |
| Dữ liệu media, tệp bài nộp kích thước lớn | OSS + RDS lưu metadata | Không ép DB trở thành object store |

### 3.3. Quy trình ra quyết định engine

~~~mermaid
flowchart TD
  START["Ứng dụng có engine hiện tại?"] --> OLD{"Có phụ thuộc SQL dialect, extensions, SP?"}
  OLD -->|"Có"| SAME["Ưu tiên cùng engine + major tương thích"]
  OLD -->|"Không / ứng dụng mới"| STACK["Kiểm tra stack, JDBC/ORM, kỹ năng đội ngũ"]
  STACK --> MSSQL{"Cần T-SQL / SQL Server features?"}
  MSSQL -->|"Có"| SQLS["RDS SQL Server"]
  MSSQL -->|"Không"| PG{"Cần PostgreSQL JSONB/extension/SQL đặc thù?"}
  PG -->|"Có"| POST["RDS PostgreSQL"]
  PG -->|"Không"| MYSQL["So sánh RDS MySQL và PostgreSQL bằng benchmark"]
  SAME --> VALIDATE["Kiểm tra Region, engine version, edition, quota, cost"]
  SQLS --> VALIDATE
  POST --> VALIDATE
  MYSQL --> VALIDATE
  VALIDATE --> POC["Chạy PoC migration, workload, backup/restore, failover"]
~~~

**Không dùng sở thích engine thay cho kiểm chứng.** Một đổi engine từ MySQL sang PostgreSQL có thể ảnh hưởng cách dùng `AUTO_INCREMENT`, `ON DUPLICATE KEY UPDATE`, timezone/date type, transaction isolation, JSON queries, reserved keywords, index và các migration scripts của Flyway/Liquibase.

### 3.4. Câu hỏi cần hỏi đội phát triển trước khi chọn

1. ORM/driver nào đang dùng? **Hibernate/JPA**, MyBatis, JDBC, EF Core hay stored procedures?
2. Có SQL vendor-specific hoặc extension/plugin được sử dụng không?
3. Khối lượng dữ liệu hiện tại, tăng trưởng mỗi ngày, tỷ lệ read/write, đỉnh TPS/QPS và connection count?
4. Có transaction nhiều bảng không, yêu cầu isolation/deadlock behavior như thế nào?
5. Có read-after-write consistency, index/search hoặc JSON/geo use case đặc biệt không?
6. RPO/RTO, p95 query latency và giai đoạn bảo trì chấp nhận được là bao nhiêu?
7. Có yêu cầu dữ liệu ở Region cụ thể, encryption/audit và retention pháp lý không?
8. Đội vận hành có khả năng debug slow SQL, schema migration và replication lag hay không?

## 4. Chọn major version, minor version và lộ trình nâng cấp

### 4.1. Major version là quyết định tương thích, không chỉ là “mới nhất”

Engine major có thể làm thay đổi cú pháp, optimizer, mặc định charset/collation, authentication plugin, kiểu dữ liệu, driver và phiên bản extension được hỗ trợ. Một lựa chọn chỉ dựa vào “mới nhất” có thể làm ứng dụng cũ lỗi, nhưng **chọn bản quá cũ chỉ vì quen** tạo rủi ro bảo mật và chi phí nâng cấp sau này.

**Ví dụ MySQL trong năm 2026:**

- Alibaba Cloud công bố **RDS for MySQL 8.4** có thể tạo từ **12/05/2026** (các edition Basic, High-availability, Cluster theo thông báo); **khả năng mua thực tế** vẫn phụ thuộc Region/storage/product type đang chọn.
- **MySQL 8.0** tiếp tục là lựa chọn phổ biến với hệ sinh thái đã kiểm thử; tuy nhiên **community EOL là 21/04/2026**, cần theo dõi chính sách extended support của RDS và roadmap nâng cấp.
- **MySQL 5.7** cộng đồng đã EOL năm 2023; Alibaba Cloud công bố extended support đến **21/10/2028 (dự kiến)**. Extended support không đồng nghĩa bảo đảm tất cả bản vá community.
- **MySQL 5.6** còn xuất hiện ở hệ thống legacy, nhưng đã EOL community và không phù hợp khởi tạo dự án mới trừ khi migration kế hoạch rõ.
- Tài liệu “create instance” ở một số trang có thể dùng ví dụ **MySQL 8.0** trong khi thông báo phát hành đã hỗ trợ **8.4**. **Màn hình chọn engine ở Region thực tế và công bố lifecycle mới nhất** là căn cứ cuối.

**Không ấn định “RDS MySQL 8.4 luôn được chọn ở mọi Region” hoặc “MySQL 8.0 hết dùng được từ tháng 4/2026”.** Đó là hai kết luận sai: hỗ trợ cloud và vòng đời community không hoàn toàn trùng nhau.

### 4.2. PostgreSQL, SQL Server và MariaDB

| Engine | Cách chọn major | Những điều phải kiểm tra |
| --- | --- | --- |
| PostgreSQL | Chọn major được RDS hỗ trợ tại Region, tương thích app/extension | Driver JDBC, PostGIS/extension allowlist, collation/locale, behavior của WAL/replication |
| SQL Server | Chọn phiên bản **và license edition** theo T-SQL/features hiện tại | SQL Server 2019/2022/2025 hoặc legacy theo trang hỗ trợ, SE/EE/Web restrictions, license billing |
| MariaDB | Chọn version có trong catalog RDS và được app kiểm thử | Các khác biệt MariaDB so với MySQL, driver SQL và replication/migration compatibility |
| MySQL | Ưu tiên major được hỗ trợ dài hạn nếu app mới; legacy có test/migration | `sql_mode`, authentication, charset/collation, InnoDB, driver Connector/J |

**Không lấy danh sách version PostgreSQL hoặc SQL Server trong một bài viết cũ làm giá trị cố định cho toàn bộ 2026.** Một engine version có thể không có ở Region, không có ở Basic/Cluster, hoặc chỉ có một số storage types. Ghi cả **major + minor/kernel + edition + Region** trong biên bản lựa chọn.

### 4.3. Major upgrade và minor upgrade khác nhau

| Loại | Mục tiêu | Nguy cơ | Cách triển khai |
| --- | --- | --- | --- |
| **Minor/kernel** | Vá lỗi ổn định, bảo mật, optimizer | Có thể có switchover/ngắt kết nối ngắn | Bảo trì theo window, test driver và connection retry |
| **Major** | Đổi phiên bản chức năng | Breaking changes, query plan, plugin/extension, schema migrations | Test compatibility, backup/restore, rehearsal và rollback/migration plan |
| **Engine change** | MySQL → PostgreSQL, v.v. | Khác SQL dialect, schema, types và stored procedures | **Data migration + application refactor**, không coi là resize |
| **Region change** | Đổi vị trí lưu dữ liệu | Endpoint/network, compliance, data copy/cutover | **Tạo instance đích và migrate** |
| **Edition downgrade** | Hạ cấp HA/Cluster | Nhiều cặp không được hỗ trợ trực tiếp | Đối chiếu matrix; thường cần tạo instance mới/migrate |

Theo tài liệu RDS MySQL, auto minor upgrade có thể được bật và chạy trong **maintenance window**; tác vụ có thể dẫn tới switchover. Trước thay đổi, kiểm tra **scheduled events**, đánh giá downtime và đảm bảo ứng dụng **retry/reconnect** an toàn.

### 4.4. Ma trận kiểm thử phiên bản cho Spring Boot

| Hạng mục | Test bắt buộc |
| --- | --- |
| JDBC driver/ORM | Kết nối, transaction, exception mapping, type mapping |
| Schema migrations | Flyway/Liquibase migrations từ bản cũ trên bản engine mới |
| Character sets | UTF-8 đa ngôn ngữ, emoji, collation/case sensitivity |
| Date/time | `TIMESTAMP`/`DATETIME`, UTC/time zones, daylight savings |
| SQL semantics | Unique constraints, upsert, locking, isolation, pagination |
| Query plans | Index use, EXPLAIN, slow query p95/p99, regression |
| Auth/TLS | Credential, driver authentication, CA verification, cert rotation |
| Failure handling | Failover, connection reset, timeouts, safe transaction retry |
| Rollback | Khôi phục dữ liệu và schema khi app release không tương thích |

**Lưu ý:** rollback binary ứng dụng không tự rollback schema/data. Với DDL không tương thích ngược, cần chiến lược expand–migrate–contract và phương án restore trên bản sao nếu xảy ra sự cố.

## 5. Chọn edition và mô hình High Availability

### 5.1. Basic, High-availability, Cluster không đồng nghĩa

ApsaraDB RDS có các product editions **tùy engine, Region, phiên bản và loại storage**. Với **RDS MySQL** có thể xem tổng quát:

| Edition | Cấu trúc thường gặp | Read scaling | Sử dụng |
| --- | --- | --- | --- |
| **Basic Edition** | Một DB node, **không có secondary nóng** | Không có read-only instances theo product edition | Lab/dev/test, workload có thể chấp nhận downtime kéo dài hơn |
| **High-availability Edition** | **1 primary + 1 standby**, automatic failover | Có thể thêm **read-only instances** theo điều kiện | OLTP production, cần tính sẵn sàng |
| **Cluster Edition** | **1 primary + nhiều secondary**, secondary có thể đọc theo tính năng | Readable secondary và nhiều read endpoints/giải pháp read scaling | Production read-heavy/HA ở cấu hình phù hợp |

**Standby trong HA Edition không phải read replica mở cho ứng dụng.** Nó phục vụ dự phòng và tự chuyển đổi primary khi lỗi. **Cluster Edition** và SQL Server/PostgreSQL editions có tập tính năng khác; không sao chép sơ đồ RDS MySQL sang mọi engine.

### 5.2. Mô hình primary–standby trong một Region

~~~mermaid
flowchart LR
  APP["ECS/ACK Spring Boot"] -->|"Dùng DNS endpoint + pool/reconnect"| DNS["RDS primary endpoint"]
  DNS --> P["Primary — Zone A"]
  P -->|"Semi-sync/async replication theo template"| S["Secondary standby — Zone B"]
  FAIL["Primary failure"] -.-> SWITCH["Automatic failover"]
  SWITCH -.-> S
  P --> BACKUP["Backup + log backup: recovery"]
  S -.->|"Thành primary sau switchover"| DNS
~~~

Với **Multi-Zone HA**, primary và standby có thể ở **hai Availability Zones khác nhau trong cùng Region** để giảm rủi ro sự cố một AZ. Còn deployment **Single-Zone HA** có thể có standby nhưng vẫn chịu sự cố Zone chung. Không có chuyện “bật HA” tự tạo DR cross-Region; nếu cần chịu mất cả Region phải thiết kế replication/backup/DR **liên Region** theo khả năng sản phẩm và RPO/RTO.

### 5.3. HA không thay thế backup

| Sự cố | HA primary/standby | Backup/PITR |
| --- | --- | --- |
| Một primary node đột ngột lỗi | Giúp failover nếu replica khỏe | Phục hồi nếu failover không đủ |
| Bị xóa nhầm 10.000 records bằng câu SQL | Lỗi thường replicate sang standby | **PITR/restore** tới thời điểm trước thao tác |
| Schema migration sai làm hỏng dữ liệu | Có thể replicate sự cố | Restore/copy dữ liệu từ recovery point |
| Mất cả Region | Multi-Zone cùng Region vẫn có nguy cơ | Cần DR liên Region và bản copy độc lập |
| Mã độc/app overwrite dữ liệu | Không ngăn business-level corruption | Backup immutable/retention phù hợp |
| Client không reconnect sau failover | HA DB có thể chuyển primary | App phải xử lý DNS/retry, pool connection recycle |

### 5.4. Lập RPO/RTO và lựa chọn architecture

- **RPO (Recovery Point Objective)**: lượng dữ liệu cho phép mất, tính theo thời gian. RPO 5 phút nghĩa có thể mất tối đa khoảng 5 phút thay đổi trong kịch bản đã xác định.
- **RTO (Recovery Time Objective)**: thời gian mục tiêu để ứng dụng hoạt động lại.
- **SLO**: mức độ dịch vụ mục tiêu, ví dụ 99,9%/tháng cho API quan trọng.

Trước khi mua, xác định **sự cố cụ thể**: một node, một AZ, một Region, xóa nhầm bảng hay account bị khóa. Không thể tuyên bố một RDS HA Edition **đạt RPO=0 cho mọi sự cố**, vì replication mode, trạng thái standby và sự kiện bất thường có ảnh hưởng. Cần test failover và restore.

### 5.5. Đánh đổi giữa edition và thao tác thay đổi

- **Basic → HA/Cluster** có thể được hỗ trợ cho những combo engine/version/storage nhất định.
- **HA → Cluster** có thể được hỗ trợ với RDS MySQL tùy version/storage.
- **Cluster → Basic/HA** hoặc **HA → Basic** thường không hỗ trợ downgrade trực tiếp; phải tạo instance mới và migrate.
- **Đổi Zone/Region hoặc storage type** có thể yêu cầu migration và downtime hoặc có giới hạn không thể đảo ngược.
- Chọn edition production có khả năng phát triển 12–24 tháng; chi phí triển khai ban đầu thấp chưa chắc rẻ nếu sau đó phải migrate dữ liệu lớn.

## 6. Chọn instance type, CPU, RAM và capacity kết nối

### 6.1. General-purpose, Dedicated và các loại chuyên dụng

Tài liệu **RDS MySQL instance types** phân biệt **instance family**:

| Instance family | Đặc điểm | Phù hợp | Đánh đổi |
| --- | --- | --- | --- |
| **General-purpose** | Chia sẻ/multiplex một số tài nguyên phần cứng, cân bằng hiệu năng và giá | Dev/staging, tải OLTP trung bình, API chi phí nhạy | Không phải mọi mức IOPS/băng thông được bảo đảm như dedicated |
| **Dedicated** | Dành nhiều tài nguyên riêng cho instance, giảm ảnh hưởng từ workload cùng host | Transaction workload ổn định, p95 latency quan trọng | Giá thường cao hơn |
| **Dedicated host** | Dùng tài nguyên một máy chủ vật lý riêng theo sản phẩm hỗ trợ | Nhu cầu cô lập/hiệu năng cao đặc thù | Chi phí cao, có giới hạn version/storage/Region |

**Instance type** quy định tài nguyên như vCPU, RAM, giới hạn kết nối và I/O. Một số engine/edition có tên class riêng, ví dụ bắt đầu bằng `mysql.` hoặc `rds.mysql.`; không tự chuyển tên class giữa MySQL và PostgreSQL.

### 6.2. Sizing không chỉ là đếm số học viên

Thông số cần thu thập từ **load test** hoặc production monitoring:

| Chỉ số | Câu hỏi | Ảnh hưởng đến cấu hình |
| --- | --- | --- |
| Peak QPS/TPS | Bao nhiêu truy vấn/transaction mỗi giây khi cao điểm? | CPU, index, connection pool |
| Read/write ratio | 80% read hay write-heavy? | Read replicas, storage IOPS, DB schema |
| p95/p99 query latency | Truy vấn chậm ở CPU, lock hay I/O? | CPU/RAM/IOPS, index optimization |
| Working set size | Bao nhiêu dữ liệu/index thường được truy cập? | Buffer cache/RAM |
| Active sessions | Bao nhiêu kết nối SQL đồng thời thực sự đang chạy? | max connections và connection pooling |
| Transaction length | Có transaction giữ lock nhiều giây/phút? | Contention, RTO, deadlocks |
| Data + index + logs | Kích thước đang dùng và tốc độ tăng? | Storage capacity, backup/PITR |
| Burst profile | Tải có biến động mạnh theo giờ/lớp học? | Pay-as-you-go/serverless, scaling policy |
| Network latency | App với DB cùng VPC/Region hay khác khu vực? | Region, endpoint, TCP/TLS overhead |
| Availability/SLO | Bảo trì/failover được mất vài giây hay vài phút? | HA edition và app retry logic |

Không có công thức “1.000 người dùng = 1 vCPU”. 1.000 người đang xem video OSS/CDN có thể gây ít SQL hơn 100 người cùng ghi nhận thanh toán liên tục. **Query complexity, indexes và contention** mới là các yếu tố trực tiếp quan trọng.

### 6.3. Ví dụ ước lượng khởi đầu

Giả định ứng dụng học tập đã load test ở staging cho một schema và dataset gần production:

- Tải đỉnh **600 SQL queries/giây**.
- Trong đó **450 reads/giây**, **150 writes/giây**.
- p95 SQL latency mục tiêu **dưới 30 ms**; connection pool API tối đa **40 connections** trên mỗi app replica.
- Ba app replicas chạy đồng thời; database kỳ vọng có nhiều session nhưng không phải mọi session đều active.
- Dataset hiện tại **65 GiB** gồm tables/indexes; tăng **4 GiB/tháng**; cần kế hoạch 12 tháng.

Tính dung lượng dữ liệu thô sau 12 tháng:

\[
D_{12m}=65+4\times12=113\ \text{GiB}.
\]

Nếu dự trù **30% headroom** cho dữ liệu/index/log tạm thì khoảng:

\[
D_{\text{target}}=113\times1.30\approx147\ \text{GiB}.
\]

Đây là **ước lượng lập kế hoạch**, không phải yêu cầu chọn đúng 147 GiB: còn phụ thuộc retention, temporary tables, backup/log lưu ngoài quota dữ liệu, dung lượng tăng đột biến và granularity của loại storage. Chọn mức storage được console hỗ trợ **trên** mục tiêu và bật cảnh báo.

Với connection pool: **3 replicas × 40 = 120 connections cấu hình tiềm năng**. Thêm admin, migration, batch jobs và failover headroom; không lấy 120 làm “số QPS”. Nếu tăng app replicas lên 20 mà giữ pool 40, số kết nối tiềm năng thành **800**, có thể gây cạn `max_connections` và RAM dù CPU RDS chưa đầy.

**Thực hành sizing:** chọn một **instance thử** (ví dụ 2 vCPU/4 GiB hoặc 4 vCPU/16 GiB nếu combo engine/edition/Region cung cấp), chạy benchmark có độ dài đủ, ghi CPU, free memory, IOPS, active connections, p95 latency, locks, replication lag. **Không xem các số vCPU/RAM ví dụ là khuyến nghị production**.

### 6.4. Vì sao tăng vCPU không luôn chữa SQL chậm?

Nếu query scan hàng triệu rows vì thiếu index, tăng vCPU có thể chỉ giảm nhẹ latency. Nếu lock contention cao, nhiều CPU không giảm thời gian chờ transaction. Nếu storage IOPS bị giới hạn, CPU còn rảnh nhưng request bị treo I/O.

Checklist trước scale up:

1. Tìm **Top SQL** theo thời gian/tần suất qua RDS Performance Insight/SQL Explorer theo tính năng hỗ trợ.
2. Kiểm tra `EXPLAIN`, index, selectivity, full scans và query pattern.
3. Xem `Rows_examined`, slow query logs, temporary tables, sorts và lock waits.
4. Đo I/O latency/IOPS và storage throughput đạt trần hay chưa.
5. Đo kết nối sử dụng, failed connections, connection leaks.
6. Chạy benchmark sau chỉnh index/query; chỉ scale khi bottleneck tài nguyên được chứng minh.
7. Ưu tiên **read replicas** khi đọc chiếm ưu thế và chấp nhận replication lag; không chuyển transaction đọc-sau-ghi sang replica vô điều kiện.

## 7. Chọn storage: dung lượng, IOPS, latency và khả năng mở rộng

### 7.1. Các lớp storage của RDS

Theo tài liệu RDS 2026, tùy engine/edition/Region có thể chọn những nhóm sau:

| Storage type | Đặc điểm | Khi cân nhắc | Giới hạn cần xác minh |
| --- | --- | --- | --- |
| **Standard SSD** | Cloud disk SSD tiêu chuẩn, một số cấu hình legacy | Existing instances hoặc combo còn bán | Nhiều combo đã end-of-sale; tính năng/thay đổi không như ESSD |
| **ESSD** | Cloud disk phân tán, có mức hiệu năng **PL0/PL1/PL2/PL3** tùy engine | Hầu hết managed RDS linh hoạt | IOPS/throughput phụ thuộc cả **disk size + instance class** |
| **Premium ESSD / performance disk** | Bổ sung tối ưu I/O/burst/Buffer Pool Extension theo tính năng | DB nhiều query và IO biến động | Tính năng/giá không có ở mọi Region/edition |
| **Premium Local SSD** | Storage cục bộ hiệu năng cao với latency thấp | MySQL HA workload I/O đặc thù | Không hỗ trợ mọi edition, tính linh hoạt/đổi type khác cloud disk |
| **General-purpose cloud disk** | Một số engine/product type và tài liệu riêng | Theo workload và phiên bản sản phẩm | Check đúng engine edition, quota và performance characteristics |

**Đừng suy ra PL3 luôn nhanh hơn với mọi ứng dụng:** nếu query bị CPU/lock bound, tăng IOPS có thể không đổi p95. Cũng không thể mặc định đổi từ local SSD sang ESSD rồi quay lại dễ dàng; một số **storage type changes không đảo ngược trực tiếp**.

### 7.2. Ràng buộc hiệu năng storage

| Chỉ số | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| Storage capacity | GiB/TiB | Dung lượng data/index/log theo quota instance |
| Random IOPS | operations/second | Khả năng xử lý thao tác đọc ghi nhỏ |
| Throughput | MiB/s | Hiệu năng đọc ghi tuần tự và payload lớn |
| I/O latency | ms/µs | Thời gian hoàn tất một I/O |
| Burst credits | Theo sản phẩm | Có thể giúp tải ngắn hạn nhưng không bảo đảm bền vững |
| Auto expansion | Có điều kiện | Tăng dung lượng khi còn ít free space |
| Encryption at rest | Theo engine/storage/edition | Bảo vệ dữ liệu khi lưu nhưng cần quản lý KMS/key |

Ví dụ database chạy 5.000 random IOPS, mỗi I/O trung bình 8 KiB:

\[
\text{Bandwidth}\approx 5000\times8/1024 \approx39.1\ \text{MiB/s}.
\]

Đây là chuyển đổi đơn vị lý thuyết, **không phải throughput được đảm bảo** của instance đã mua. Performance ceiling thực là kết quả của **DB engine + instance class + storage type/capacity + workload pattern**.

### 7.3. Storage auto-scaling và cảnh báo

RDS có các cơ chế **automatic storage expansion** cho những combo MySQL/PostgreSQL phù hợp. Với RDS PostgreSQL cloud disk, tài liệu nêu khi free space dưới threshold thì tăng capacity theo rule đã cấu hình.

Những điều phải hiểu:

- **Auto-expand không đồng nghĩa auto-shrink**. Storage đã mở rộng thường **không tự giảm** khi ứng dụng xóa dữ liệu; muốn giảm phải theo procedure được hỗ trợ hoặc migrate.
- Thiết lập **maximum storage capacity** và budget alert, tránh chi phí tăng không kiểm soát.
- Giữ headroom cho **WAL/binlog, temporary operations, index rebuild, ALTER TABLE**.
- Nếu PostgreSQL hết đĩa do **inactive replication slots giữ WAL**, tăng disk là giải pháp tạm; phải xử lý nguyên nhân WAL retention.
- Một số thay đổi storage/instance spec gây I/O jitter, switchover hoặc restart; đặt maintenance window và test.

### 7.4. Chọn storage cho ba nhóm nghiệp vụ

| Workload | Hướng chọn khởi đầu | Kiểm chứng |
| --- | --- | --- |
| DB lab, ghi ít | ESSD level thấp được hỗ trợ, dung lượng tối thiểu hợp lệ | Kiểm tra bill và baseline query |
| OLTP production, 80% reads | ESSD phù hợp, RAM cho buffer cache, HA, scale read khi cần | p95 latency, cache hit, lag, replication |
| Payment/write-heavy | Dedicated + ESSD/performance class được kiểm chứng | Log flush latency, fsync, deadlock, p99 |
| Reporting bulk scans | Phân tách reporting/read replicas/analytics nếu phù hợp | Tránh cạnh tranh I/O với primary OLTP |
| Lưu video và file lớn | OSS, DB lưu URL/key và business metadata | Không mua DB disk quá lớn vì media blobs |

## 8. Region, Zone, VPC và endpoint là quyết định kiến trúc

### 8.1. Chọn Region

Region ảnh hưởng:

- **Vị trí dữ liệu, tuân thủ, latency và pricing**.
- Khả năng app ECS/ACK kết nối **private** với RDS.
- Sẵn có của engine version, edition, storage, class, serverless, HA multi-zone.
- Disaster recovery liên Region và chi phí replication/network.
- Tính năng kết nối đến OSS, SMQ, Function Compute hoặc dịch vụ khác.

**Region của RDS không thay đổi trực tiếp sau khi tạo.** Nếu cần chuyển Region, lên kế hoạch tạo instance đích và **data migration** (DTS/logical dump/restore/replication theo engine) cùng thời điểm cutover. Không xem đổi **Zone trong một Region** là đổi Region.

### 8.2. Zone và high availability

Với RDS High-availability Edition, cân nhắc **Multi-Zone deployment** để primary và standby ở hai AZ khác nhau. Trong một Region:

- **Primary Zone** nên gần app khi yêu cầu latency nhạy.
- **Secondary Zone** khác AZ để giảm lỗi chung về nguồn điện/hạ tầng.
- Nếu chỉ chọn một Zone, tính sẵn sàng trước lỗi cả Zone kém hơn.
- Cần dự trù độ trễ replication liên Zone và khả năng network quality.
- Các điều kiện đa Zone phụ thuộc engine/edition/storage; kiểm tra Console trước khi đặt RPO/RTO.

**Không phải Multi-Zone là multi-region.** Vẫn cần backup/offsite DR nếu yêu cầu chịu lỗi toàn Region.

### 8.3. VPC/vSwitch và đường private

~~~mermaid
flowchart LR
  INTERNET["Internet clients"] --> ALB["ALB/WAF + public HTTPS"]
  ALB --> APP["ECS/ACK app — private VPC"]
  APP -->|"Private hostname:3306, TLS, DB credentials"| RDS["RDS primary — same VPC/Region"]
  RDS --> STANDBY["Standby in secondary Zone"]
  ADMIN["Operator / DBA"] --> BASTION["VPN/Bastion/DMS được phép"]
  BASTION -->|"Authorized DB connection"| RDS
  RDS --> BACKUP["RDS backup/PITR"]
~~~

Thiết lập thông thường:

1. App và RDS ở **cùng Region, cùng VPC** để kết nối private thuận tiện theo hướng dẫn RDS.
2. Chọn **vSwitch** ở Zone hợp lệ, đủ IP/capacity; app có thể nằm trên nhiều vSwitch/Zone cùng VPC.
3. Ứng dụng kết nối qua **internal endpoint DNS**, không hardcode IP backend RDS vì failover/switchover có thể đổi địa chỉ đích.
4. **IP whitelist** hoặc **security group association** của RDS phải cho phép đúng nguồn. RDS MySQL có thể dùng cả hai cơ chế; việc mở một danh sách quá rộng cũng tăng phạm vi có thể kết nối.
5. Database user/password và quyền SQL là lớp bảo vệ **khác** network whitelist; phải thỏa cả hai.
6. Không cấp public endpoint chỉ để tiện debug; sử dụng **DMS, VPN hoặc bastion host được ủy quyền**.
7. Nếu app ở VPC/Region khác, phải thiết kế đường mạng kết nối (CEN/peering/private link theo sản phẩm) hoặc public endpoint có bảo vệ; **không suy ra private endpoint có thể truy cập từ bất cứ VPC nào**.

### 8.4. Private endpoint không tự cấp quyền DB

| Điều kiện | Nếu không thỏa |
| --- | --- |
| DNS hostname/port chính xác | Unknown host hoặc connect wrong instance |
| Route VPC và Region | Timeout/no route |
| Source IP nằm trong RDS whitelist hoặc SG liên kết | Connection bị từ chối |
| SQL username/password hợp lệ | Access denied/authentication failed |
| User có GRANT trên database/table | Query báo permission denied |
| TLS/CA mode phù hợp | TLS handshake/certificate validation fail |
| Database instance ở trạng thái Running | Không có listener hoặc connection error |

**Bảo mật theo lớp:** VPC hạn chế đường truy cập, whitelist/SG xác định máy nguồn, SQL account giới hạn quyền thực thi, TLS bảo vệ đường truyền và audit giúp điều tra hành vi.

### 8.5. Về public endpoint

Public endpoint cho phép client Internet truy cập DB nếu được cấp mạng và SQL credentials. Trong lab, việc mở public endpoint ngắn hạn đôi khi cần để thử từ laptop, nhưng nên:

- Chỉ whitelist IP công cộng **cụ thể** của máy quản trị/VPN, có thời hạn.
- Không sử dụng `0.0.0.0/0`.
- Bật SSL/TLS và verify CA khi hỗ trợ.
- Không dùng tài khoản root/high-privilege cho ứng dụng.
- Thu hồi public endpoint/quyền tạm ngay sau lab.

**Mặc định không nên public database production.** Web clients không kết nối trực tiếp RDS; thông qua backend API kiểm tra quyền.

## 9. SQL accounts, network access, TLS và encryption

### 9.1. Phân tách RAM và database accounts

| Loại quyền | Dùng để làm gì | Ai nên có |
| --- | --- | --- |
| **RAM** | Tạo/xóa RDS instance, đổi cấu hình, backup, monitor | Cloud operator/provisioning CI với quyền tối thiểu |
| **RDS privileged account** | Quản lý DB users, schema, một số tác vụ admin trong giới hạn RDS | DBA hoặc automation migration được phê duyệt |
| **RDS standard account** | Kết nối và query theo grants | Backend service, ETL, read-only report |
| **DMS policy/approval** | Truy vấn/DDL qua công cụ quản trị | Người được duyệt, theo audit |
| **ECS/ACK service identity** | Lấy secrets và gọi cloud API | Execution role; không thay trực tiếp username/password SQL |

**RAM principal có quyền `rds:DescribeDBInstances` không tự biến thành SQL user có quyền `SELECT`**. Ngược lại, SQL account được phép truy vấn DB không cần có quyền tạo/xóa RDS resource trong Cloud Console.

### 9.2. Account design cho Spring Boot

Một chiến lược:

- **`learning_app`**: quyền `SELECT/INSERT/UPDATE/DELETE` trên database riêng, không có `DROP DATABASE`.
- **`learning_migration`**: quyền DDL cần thiết cho Flyway/Liquibase, dùng trong release pipeline được audit.
- **`learning_reporting`**: chỉ `SELECT` trên schema/views được phép, cho báo cáo.
- **`dba_admin`**: account admin giữ trong kho secrets và yêu cầu MFA/quy trình phê duyệt ngoài ứng dụng.

Ví dụ SQL MySQL **chỉ là định hướng** khi thực hành lab: việc tạo account/GRANT có thể được thực hiện qua RDS Console, và quyền thực tế tùy loại RDS account.

~~~sql
-- Chỉ chạy trong database/instance lab được ủy quyền.
CREATE DATABASE IF NOT EXISTS learning_app
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

-- Ví dụ DBA tạo account riêng; mật khẩu thật phải tạo an toàn,
-- không đưa vào source code, tutorial hoặc log.
-- Account có thể được tạo/ủy quyền qua RDS Console thay vì SQL trực tiếp.
CREATE USER 'learning_app_user'@'%' IDENTIFIED BY 'REPLACE_WITH_SECURE_SECRET';
GRANT SELECT, INSERT, UPDATE, DELETE
  ON learning_app.* TO 'learning_app_user'@'%';
~~~

`'%'` ở MySQL host part nghĩa là user SQL có thể xác thực từ các host phù hợp **sau khi các lớp mạng whitelist/SG cho phép**; trong production, có thể giới hạn host theo yêu cầu hoặc dùng cơ chế RDS account management được hỗ trợ. **Không đưa mật khẩu ví dụ vào production**. DDL `CREATE USER` và `GRANT` cần tài khoản có quyền thích hợp; trên một số RDS edition, Console cung cấp workflow quản lý chuẩn.

### 9.3. TLS/SSL và identity verification

RDS MySQL có SSL encryption để bảo vệ dữ liệu **in transit**; tài liệu cập nhật 2026 nêu tính năng SSL có thể **không bật sẵn**. Theo engine/edition/minor version, có thể bật và yêu cầu client dùng SSL.

**Những mức kiểm tra cần phân biệt:**

- **Encrypted connection**: traffic được mã hóa, nhưng client chưa chắc đã verify đúng server identity.
- **Verify CA**: certificate chain phải hợp lệ với CA được trust.
- **Verify hostname/identity**: certificate cũng phải khớp hostname mong đợi.
- **Force SSL trên RDS**: server từ chối non-TLS clients khi cấu hình/tính năng hỗ trợ.

Ví dụ kết nối MySQL CLI **chỉ sau khi đã bật SSL và tải đúng CA**:

~~~bash
# Không đưa password vào tham số -pPASSWORD hoặc history.
mysql \
  --host="<RDS_PRIVATE_ENDPOINT>" \
  --port=3306 \
  --user="learning_app_user" \
  --password \
  --ssl-mode=VERIFY_IDENTITY \
  --ssl-ca="/path/to/rds-ca.pem" \
  learning_app
~~~

Lệnh trên dùng cú pháp MySQL client có hỗ trợ `--ssl-mode`; chọn client version phù hợp. Nếu self-signed chain hoặc hostname/CA sai sẽ báo lỗi; **không tắt verify để giấu lỗi trong production**. RDS MySQL hỗ trợ cưỡng bức SSL ở một số major/minor/edition; **kiểm tra support matrix trên Console** trước khi bật vì client không hỗ trợ có thể mất kết nối.

### 9.4. Mã hóa dữ liệu lưu trữ

- **Cloud disk encryption** hoặc TDE (Transparent Data Encryption) theo engine/edition/Region bảo vệ dữ liệu **at rest**.
- **KMS** có thể quản lý encryption keys; kiểm tra key access/rotation và ảnh hưởng restore.
- Encryption không tự thay cho **SQL privileges, input validation, masking, audit và backup**.
- Khi bật encryption sau khi chạy production, phải đọc kỹ downtime, khả năng rollback và chi phí.
- Không giả định mọi storage/engine hỗ trợ cùng một lựa chọn KMS/TDE.

### 9.5. Whitelist/SG cấu hình quá rộng

Theo RDS MySQL, các IP hoặc CIDR trong whitelist và các ECS gắn vào security group được liên kết có thể **cùng được cho phép**. Vì vậy không nên vừa đặt `10.0.0.0/8` quá rộng vừa dùng SG với kỳ vọng SG sẽ thu hẹp nguồn.

Chọn một phạm vi truy cập tối thiểu, ví dụ app ECS private IP cụ thể hoặc SG chứa đúng app nodes. **`0.0.0.0/0` mở nguồn kết nối rất rộng** — không phù hợp production. Định kỳ audit danh sách sau thay node pool hoặc migration.

## 10. Database parameters, charset, connection pool và bảo trì

### 10.1. Parameter groups/templates

Một RDS instance có cấu hình tham số DBMS. Với MySQL có thể gặp:

| Parameter/khái niệm | Tác động | Cách lựa chọn |
| --- | --- | --- |
| `character_set_server` | Charset mặc định database | Ưu tiên UTF-8 phù hợp, kiểm tra `utf8mb4` |
| `collation_server` | Sort/compare behavior | Cân nhắc Unicode, case sensitivity và migration |
| `time_zone` | Hiển thị/ghi thời gian | Ưu tiên UTC với app quốc tế, kiểm tra JDBC mapping |
| `max_connections` | Trần kết nối SQL | Chọn theo instance memory/limit và tổng app pool |
| `innodb_buffer_pool_size` | Cache table/index trong MySQL | Quan sát hit rate, memory pressure; RDS có auto parameters theo class |
| `slow_query_log` / threshold | Thu thập slow SQL | Bật theo tính năng/chi phí log, tránh PII |
| `binlog_format`/retention | CDC, replication, PITR | Đừng tự tắt log ảnh hưởng backup/HA |
| `transaction_isolation` | Dirty/non-repeatable/phantom behavior | Thống nhất với nghiệp vụ và transaction tests |

**Không copy một bộ `my.cnf` từ ECS tự quản lý vào RDS rồi kỳ vọng tất cả parameters có thể đổi.** Managed RDS có danh sách read-only, giới hạn giá trị và tham số cần restart/switchover. Tạo **parameter template** có tên/version, kiểm thử staging, lên kế hoạch maintenance cho thay đổi nhạy cảm.

### 10.2. Charset và collation

Với ứng dụng học tiếng Việt/đa ngôn ngữ, cần kiểm tra cả:

1. Charset của database/tables/columns.
2. Charset kết nối từ Connector/J.
3. Collation điều khiển compare/sort/unique behavior.
4. Driver/ORM và SQL migrations xử lý Unicode/emoji.

Ví dụ `utf8mb4` lưu được ký tự Unicode gồm emoji. **`utf8mb4_unicode_ci` không tương đương mọi collation mới của MySQL 8.0/8.4**, nên không tự đổi collation mặc định giữa major versions mà không kiểm thử unique constraints và search.

### 10.3. Spring Boot connection pool

Spring Boot thường dùng HikariCP khi có JDBC/JPA. Ví dụ cấu hình **có tính minh họa**, giữ secret qua biến môi trường/secret injection:

~~~properties
# application.properties -- KHÔNG đặt password trong repo.
spring.datasource.url=jdbc:mysql://db.example.internal:3306/learning_app?serverTimezone=UTC
spring.datasource.username=learning_app_user

# Cấp SPRING_DATASOURCE_PASSWORD bằng secret injection ở runtime.
spring.datasource.hikari.maximum-pool-size=10
spring.datasource.hikari.minimum-idle=2
spring.datasource.hikari.connection-timeout=3000
spring.datasource.hikari.validation-timeout=1000
spring.datasource.hikari.max-lifetime=1500000
~~~

Thay `db.example.internal` bằng **private endpoint RDS thật**; thông số pool là **giá trị khởi đầu lab**, không phải best practice cố định. Mức `maximum-pool-size=10` với 10 app replicas cho phép tối đa 100 connections cấu hình từ app, chưa kể batch/ops. Đo active connection, waiting threads và p95 latency trước khi tăng.

**TLS:** mẫu JDBC trên **chưa chứng minh kết nối đã bật TLS/verify CA**. Production phải thêm cấu hình Connector/J `sslMode=VERIFY_IDENTITY` và trust store/CA phù hợp với driver và chứng chỉ RDS hiện hành. Không dùng URL ví dụ đó như cấu hình production hoàn chỉnh.

### 10.4. Retry/timeout khi HA failover

Khi primary switch, connection đang mở có thể bị reset hoặc timeout. Để giảm lỗi:

- Dùng **RDS DNS endpoint**, không dùng IP cứng của primary.
- Cấu hình driver connection timeout, socket timeout và connection validation.
- Pool phải **loại kết nối chết**, lấy connection mới và không cache DNS sai chính sách.
- Retry transaction **có giới hạn** với exponential backoff và **idempotency key**.
- **Không retry mọi SQL write** mù quáng: nếu response timeout sau commit, retry có thể tạo thanh toán/đơn hàng trùng. Dùng unique key/business transaction identity.
- Thiết kế outbox/deduplication cho side effects ngoài DB.
- Theo dõi failover event, application error rate và thời gian khôi phục.

### 10.5. Maintenance window và major version lifecycle

Cài **maintenance window** ngoài giờ cao điểm và theo dõi planned events/notifications. Minor upgrade, instance resize, storage migration hoặc HA switchover có thể gây gián đoạn ngắn tùy thao tác. Đánh giá:

- Bao nhiêu giây/phút gián đoạn mà API chịu được?
- Client có retry và reconnect đúng không?
- Scheduled events có trùng batch job hoặc kỳ thi trực tuyến không?
- Đã có snapshot/backup test và rollback plan chưa?
- PostgreSQL extension/driver và SQL Server license feature có tương thích sau upgrade không?

Không nhầm maintenance window là “đảm bảo không downtime” — nó chỉ là **khoảng thời gian dự kiến triển khai tác vụ**; cần sẵn sàng cho failover bất ngờ ngoài window.

## 11. Backup, PITR và kế hoạch phục hồi dữ liệu

### 11.1. Data backup khác log backup

| Cơ chế | Nội dung | Dùng khi | Giới hạn |
| --- | --- | --- | --- |
| **Data backup / full backup** | Snapshot/bản sao trạng thái tại một mốc | Restore toàn instance/database theo phương án hỗ trợ | Không tự phục hồi mọi thay đổi giữa hai bản backup |
| **Log backup** | Binlog/WAL/transaction logs theo engine | Replay thay đổi sau bản full, phục vụ PITR | Phải có chuỗi log liên tục và thời gian giữ đủ |
| **PITR** | Phục hồi về một mốc trong recovery window | Xóa nhầm table/records, release lỗi | Có yêu cầu Region/edition/storage và policy riêng |
| **HA standby** | Bản dữ liệu được replication liên tục | Failover khi primary lỗi | Lỗi SQL logic thường replicate sang standby |
| **Offsite/long-term backup** | Bản lưu theo chiến lược DR/retention | Chịu lỗi Region, luật giữ dữ liệu, audit | Tốn storage/egress, phải thử restore |

Theo tài liệu RDS MySQL cập nhật 2026, **data backup mặc định bật và không thể tắt**. Log backup cũng thường được bật để hỗ trợ khôi phục theo thời điểm, nhưng **chính sách/retention cụ thể phụ thuộc engine và instance**. Enhanced PITR được triển khai theo Region và có những điều kiện khác với log backups thông thường.

### 11.2. Tại sao giữ backup 7 ngày chưa chắc đủ?

Nếu phát hiện một lỗi nghiệp vụ sau **12 ngày** trong khi chỉ giữ được recovery window 7 ngày, hệ thống có thể **không khôi phục trực tiếp** mốc trước lỗi. Với nhiều loại dữ liệu cần retention 30/90 ngày hoặc nhiều năm, hãy xác định:

- Thời gian tối đa từ lúc lỗi đến lúc phát hiện (detection lag).
- RPO/RTO cho mỗi lớp dữ liệu (giao dịch thanh toán khác log analytics).
- Khoảng thời gian và tần suất restore thử nghiệm.
- Backup sau **instance release** có được giữ theo policy không?
- Cần lưu bản ngoài Region/tài khoản hay không?
- Ai có quyền xóa backup và thay retention?

**Backup có tồn tại không đồng nghĩa restore thành công.** Cần test restore vào **instance lab mới** và kiểm tra checksum/row counts/query nghiệp vụ, không chỉ nhìn trạng thái “Backup succeeded”.

### 11.3. Runbook phục hồi một thao tác DELETE sai

Giả sử lúc 14:35 có câu lệnh làm mất records ghi danh khóa học. Phát hiện lúc 14:42.

1. **Ngừng tác động gây lỗi**: chặn job hoặc deployment tương ứng; thu thập ID transaction/timestamp theo timezone chuẩn, ghi lại ảnh hưởng.
2. Xác định recovery window của instance, có log chain bao phủ **trước 14:35** không.
3. **Không restore đè production vội.** Tạo instance phục hồi hoặc bản sao tách biệt theo workflow hỗ trợ.
4. Chọn restore point **trước thao tác xóa**, tính tới độ phân giải thời gian và transaction commit.
5. Kiểm tra schema, số rows, foreign keys, business consistency và audit data.
6. Chọn cách phục hồi an toàn: **copy lại rows bị xóa**, hoặc cutover sang instance mới nếu toàn bộ DB bị lỗi; cân nhắc những giao dịch hợp lệ sau 14:35.
7. Đối soát external side effects như OSS objects, email, thanh toán; **PITR DB không đảo ngược giao dịch ngoài DB**.
8. Ghi thời gian phục hồi, data loss và cập nhật test/runbook.

Ví dụ nếu phải chọn giữa hai mốc 14:34:59 và 14:35:01, phải biết **thời gian database timezone, đồng bộ clock và transaction time**; đừng restore theo giờ laptop rồi vô tình làm mất giao dịch hợp lệ.

### 11.4. Kiểm thử backup phải là một yêu cầu của cấu hình instance

| Tiêu chí | Mục tiêu thử nghiệm |
| --- | --- |
| Restore được file/instance | Có thể truy cập bản phục hồi qua endpoint riêng |
| Data integrity | Có thể truy vấn sample records, khóa ngoại hợp lệ |
| Recovery window | Có điểm backup/log đáp ứng RPO yêu cầu |
| Recovery duration | RTO thực tế đo được, không chỉ ước lượng |
| SQL/application compatibility | JDBC/ORM/migrations vẫn chạy trên restored DB |
| Encryption keys | KMS permissions cho restore đầy đủ |
| Network | Instance khôi phục trong VPC/vSwitch phù hợp |
| Billing | Có kế hoạch xóa instance restore, storage/backup thừa |

## 12. Chọn billing method và ước lượng tổng chi phí

### 12.1. Subscription, Pay-as-you-go và Serverless

| Billing method | Cơ chế | Phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **Subscription** | Trả trước theo kỳ, được giảm giá theo cam kết | Production chạy ổn định dài hạn | Khó linh hoạt khi cần giải phóng sớm |
| **Pay-as-you-go** | Trả theo thời gian/tài nguyên sử dụng, có thể release | Lab, dev/test, tải ngắn hạn, chưa rõ sizing | Nếu quên cleanup vẫn bị tính phí |
| **Serverless RCU** | Tài nguyên compute tự co giãn theo RDS Capacity Units khi engine/Region hỗ trợ | Tải dao động/không đều, muốn giảm chi phí nhàn rỗi | Cần hiểu min/max RCU, scaling latency, storage/backup không miễn phí |

**Chú ý nguồn tài liệu:** trang Billing Overview mô tả lựa chọn billing nói chung, trong khi trang **PostgreSQL Serverless** năm 2026 cũng mô tả instance RCU. Vì vậy **không suy từ bảng conversion giữa billing modes của MySQL rằng PostgreSQL không có serverless**. Các khả năng **mua và chuyển đổi** phụ thuộc engine/Region/edition khác nhau; kiểm tra Console chính xác theo combo cần mua.

### 12.2. Chi phí đầy đủ của một RDS instance

\[
C_{\text{monthly}} =
C_{\text{compute/RCU}}
+ C_{\text{data storage}}
+ C_{\text{backup excess}}
+ C_{\text{read replicas/proxy}}
+ C_{\text{traffic}}
+ C_{\text{security/monitoring}}
+ C_{\text{operations}}.
\]

Mô hình này **không phải công thức tính tiền chính thức cho mọi SKU**; các khoản compute/storage có thể được bao gồm theo đơn vị khác tùy billing method. Cần đối chiếu Pricing Calculator/Cost Center bằng **engine + edition + Region/Zone + instance type + storage + billing option**.

Ví dụ **giả định, không phải bảng giá Alibaba Cloud**:

- Một instance pay-as-you-go có giá compute quy đổi **0,20 USD/giờ**.
- Chạy liên tục **30 ngày × 24 giờ = 720 giờ**.
- Chi phí compute giả định `720 × 0,20 = 144 USD`.
- Data storage giả định 100 GiB × 0,10 USD/GiB-tháng = **10 USD/tháng**.
- Trước backup excess/egress/monitoring/read replicas, tổng giả định là **154 USD/tháng**.

Nếu thêm một read-only instance với compute/storage riêng thì **không thể mặc định chi phí chỉ còn 154 USD**. Nếu đổi sang HA, chính sách tính phí của SKU HA có thể đã bao gồm standby; không nhân đôi compute **nếu đơn giá HA đã tính toàn bộ cặp node**.

### 12.3. Những khoản thường bị bỏ sót

- **Storage auto-expansion** có thể làm dung lượng và hóa đơn tăng, không tự thu nhỏ.
- **Backup retention dài/extra log backups** vượt quota miễn phí có phí.
- **Public outbound traffic**, cross-region replication, DTS data movement và NAT có thể tạo phí riêng.
- **RDS read-only instances, proxies, dedicated network/security services** theo cấu hình.
- **DMS advanced functions**, audit logs, SLS, CloudMonitor tích hợp nếu chọn dịch vụ phát sinh phí.
- **Serverless min RCUs/paused behavior** tùy engine; không suy “idle luôn miễn phí”.
- **Subscription** có cam kết thời hạn, thay đổi/downsize và refund có điều kiện.

### 12.4. Cost governance

1. Gắn tag `project=learning-platform`, `environment=lab|staging|prod`, `owner=<team>` theo policy.
2. Đặt budget và cost anomaly alerts; theo dõi **chi phí trên transaction hoặc học viên hoạt động**, không chỉ bill từng instance.
3. Đánh giá báo cáo CPU/memory/IOPS thường xuyên để phát hiện overprovisioning.
4. Tách môi trường dev/test khỏi production; **không reuse production RDS cho lab** để tiết kiệm.
5. Dùng read replica chỉ khi có workload đọc rõ và dữ liệu trễ chấp nhận được.
6. Cấu hình backup/retention theo RPO/RTO và pháp lý, không giảm tùy tiện để tiết kiệm.
7. Kiểm tra các instance/backup còn lại sau migration hoặc sau khi release.
8. Có lịch kiểm tra **version EOL** và nhu cầu nâng cấp để tránh chi phí migration gấp.

## 13. Thực hành: chọn và tạo RDS MySQL lab với private connection

### 13.1. Mục tiêu và phạm vi an toàn

Lab minh họa **RDS MySQL** vì dễ nối với Spring Boot. Không nhất thiết chọn MySQL nếu ứng dụng thật cần PostgreSQL/SQL Server/MariaDB.

| Thành phần | Giá trị ví dụ | Ghi chú |
| --- | --- | --- |
| Environment | `lab` | Không dùng dữ liệu khách hàng |
| Region | **Singapore** `ap-southeast-1` nếu tài khoản hỗ trợ SKU | App ECS/ACK và RDS trong cùng Region/VPC |
| Engine | **MySQL 8.0 hoặc 8.4** | Chọn bản hiện có và kiểm thử driver |
| Edition | **Basic** cho lab ít quan trọng | **Không** dùng Basic làm mẫu HA production |
| Billing | **Pay-as-you-go** | Đặt reminder cleanup và budget |
| Storage | ESSD được combo hỗ trợ | Dung lượng tối thiểu theo Console, ví dụ 20 GiB |
| Primary Zone | Một Zone có vSwitch | Không giả vờ Basic có standby |
| VPC | `learning-lab-vpc` | VPC riêng hoặc VPC lab đã được duyệt |
| DB instance name | `learning-rds-lab` | Resource display name, không phải endpoint DNS |
| Logical database | `learning_app` | UTF-8/utf8mb4 |
| Account | `learning_app_user` | Chỉ quyền DML trên DB lab |
| Access | **Private endpoint**, whitelist một app ECS IP/SG | Không mở `0.0.0.0/0` |
| Backup | Default data backup, kiểm tra log/PITR khả dụng | Không tự kết luận có PITR trước backup đầu |

Nếu muốn kiểm thử failover thật, tạo **một lab khác bằng HA Edition** có budget và quota phù hợp, không dùng Basic rồi báo đã thử primary/standby.

### 13.2. Bước 1 — Tạo RDS instance qua Console

1. Đăng nhập với **RAM principal đã được ủy quyền** vào ApsaraDB RDS Console → Instances → Create Instance.
2. Chọn **Billing Method = Pay-as-you-go**; xác minh Region và pricing thực.
3. Chọn **Database Engine = MySQL**, **Major Version = 8.0/8.4** theo console và driver tests.
4. Chọn **Edition = Basic** cho lab; ghi lại vì sao production nên dùng HA nếu SLO yêu cầu.
5. Chọn instance family/type giá phù hợp và storage ESSD, capacity được hỗ trợ; không đoán mặc định.
6. Chọn **VPC**, vSwitch/Zone cùng Region với app, đặt network type là VPC.
7. Xem những tùy chọn backup/encryption/storage/maintenance/parameter group hiện có.
8. Gắn tags/instance display name; rà soát toàn bộ purchase summary **trước khi xác nhận tạo**.
9. Sau provisioning, xem **Basic Information**: Instance ID, Engine/Version, Edition, Zone, class, storage, private endpoint, status Running.

**Bước tạo instance là hành động phát sinh chi phí.** Bài này cung cấp quy trình, không tự mua hay thao tác tài khoản Alibaba Cloud. Không thực hiện ngoài môi trường/tài khoản lab được phê duyệt.

### 13.3. Bước 2 — Tạo logical DB và account

Trong instance → **Databases** và **Accounts**:

1. Tạo `learning_app` với charset/collation được chọn theo schema/driver.
2. Tạo standard account `learning_app_user` và mật khẩu mạnh từ secrets manager/vault.
3. Grant **DML** trên `learning_app`; tách account migrations nếu cần DDL.
4. Không dùng account root/high-privilege làm database user trong Spring Boot.
5. Ghi nhận **instance ID, DB name, username, endpoint, port** trong secret/config registry, không log password.

### 13.4. Bước 3 — Cấu hình whitelist hoặc security group

- Chọn một ECS lab ở **cùng VPC/Region** có thể chạy `mysql` CLI.
- Trong RDS → **Whitelist and SecGroup**, thêm **private IP cụ thể** của ECS hoặc một security group phù hợp nếu engine/Region/edition hỗ trợ.
- **Không** thêm cả CIDR quá rộng và SG rồi nghĩ SG sẽ thu hẹp whitelist.
- Nếu bật SSL/TLS, tải CA certificate phù hợp, đặt client dùng TLS.
- Test đường mạng bằng DNS và TCP port trước khi thử password:

~~~bash
# Chạy TỪ ECS lab được phép kết nối, không chạy từ Internet tùy tiện.
getent hosts "<RDS_PRIVATE_ENDPOINT>"

# Chỉ kiểm tra TCP; công cụ nc có thể chưa có trên image ECS.
nc -vz "<RDS_PRIVATE_ENDPOINT>" 3306

# SSL mode/certificate phải khớp với RDS đã bật.
mysql -h "<RDS_PRIVATE_ENDPOINT>" -P 3306 \
  -u "learning_app_user" -p \
  --ssl-mode=VERIFY_IDENTITY \
  --ssl-ca="/path/to/rds-ca.pem" \
  learning_app
~~~

**Không đặt password ngay sau `-p`** vì dễ lộ trong shell history/process list. Nếu chưa bật TLS hoặc CA đúng, kết nối `VERIFY_IDENTITY` sẽ thất bại; xử lý cấu hình trước, không bỏ xác minh trong production.

### 13.5. Bước 4 — Tạo schema mẫu và chạy transaction

Sau khi có **quyền DDL qua account migration/admin được ủy quyền**, chạy script SQL chỉ trong `learning_app`:

~~~sql
-- CHỈ chạy trong database lab learning_app.
USE learning_app;

CREATE TABLE IF NOT EXISTS learners (
    learner_id BIGINT NOT NULL AUTO_INCREMENT,
    email VARCHAR(190) NOT NULL,
    display_name VARCHAR(150) NOT NULL,
    created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (learner_id),
    UNIQUE KEY uq_learners_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS courses (
    course_id BIGINT NOT NULL AUTO_INCREMENT,
    slug VARCHAR(120) NOT NULL,
    title VARCHAR(200) NOT NULL,
    PRIMARY KEY (course_id),
    UNIQUE KEY uq_courses_slug (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS enrollments (
    learner_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (learner_id, course_id),
    CONSTRAINT fk_enroll_learner FOREIGN KEY (learner_id)
        REFERENCES learners (learner_id),
    CONSTRAINT fk_enroll_course FOREIGN KEY (course_id)
        REFERENCES courses (course_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

START TRANSACTION;

INSERT INTO learners (email, display_name)
VALUES ('student-lab@example.invalid', 'Học viên lab');

INSERT INTO courses (slug, title)
VALUES ('cloud-rds-basics', 'Alibaba Cloud RDS cơ bản');

INSERT INTO enrollments (learner_id, course_id)
SELECT l.learner_id, c.course_id
FROM learners l
JOIN courses c
WHERE l.email = 'student-lab@example.invalid'
  AND c.slug = 'cloud-rds-basics';

COMMIT;

SELECT l.email, c.title, e.enrolled_at
FROM enrollments e
JOIN learners l ON l.learner_id = e.learner_id
JOIN courses c ON c.course_id = e.course_id
WHERE l.email = 'student-lab@example.invalid';

EXPLAIN SELECT learner_id
FROM learners
WHERE email = 'student-lab@example.invalid';

SELECT VERSION() AS engine_version;
~~~

**Script dành cho DB lab mới/trống.** Nếu chạy lần hai, `UNIQUE` sẽ ngăn insert dữ liệu mẫu trùng; đó là kết quả mong đợi của ràng buộc uniqueness, không phải lỗi RDS. App runtime account chỉ có DML thì **không có quyền chạy `CREATE TABLE`**; dùng account migration riêng cho DDL.

### 13.6. Bước 5 — Kết nối từ Spring Boot

Thiết lập JDBC `jdbc:mysql://<RDS_PRIVATE_ENDPOINT>:3306/learning_app`, username `learning_app_user` và password từ secret injection. Cấu hình TLS đúng theo CA/driver, Hikari connection pool nhỏ cho lab (ví dụ max 10), timezone UTC.

Test:

1. GET API đọc learner đã có.
2. POST tạo enrollment trong transaction.
3. Kiểm tra unique key ngăn duplicate enrollment.
4. Xem slow SQL/EXPLAIN, dùng query parameters tránh SQL injection.
5. Nếu mô phỏng connection drop, app phải phục hồi kết nối và không tạo duplicate write.
6. Đừng ghi raw SQL có email/PII vào log production khi không được phép.

### 13.7. Bước 6 — Đọc metrics và backup

Trong RDS Console, ghi nhận:

| Metric/thành phần | Giá trị cần đọc thực |
| --- | --- |
| CPU utilization | CPU khi không tải và khi chạy SQL test |
| Memory/freeable memory | Có buffer/cache pressure không |
| Active connections | Số kết nối thực của CLI + Spring Boot |
| IOPS/throughput/storage usage | Có gần trần class/storage không |
| Slow SQL | Có full scan ngoài mong muốn không |
| Backup strategy | Chu kỳ data backup, retention, log/PITR có sẵn không |
| SSL/whitelist | Endpoint có được bảo vệ theo cấu hình đã chọn không |
| Bill | Compute, data storage, backup/storage phát sinh |

**Không thử xóa bảng để kiểm tra PITR trên RDS dùng chung**. Nếu muốn thử restore, tạo **instance lab khác** từ backup/recovery point sau khi đã được duyệt chi phí, so sánh rows và xóa đúng instance test khi xong.

### 13.8. Bước 7 — Cleanup có kiểm soát

Kết thúc bằng:

1. Tắt client Spring Boot/worker lab; ghi lại thông tin cần giữ như script và kết quả kiểm thử **không nhạy cảm**.
2. Xác định RDS chỉ thuộc lab và không chứa dữ liệu dùng chung.
3. Xem chính sách backup sau release và yêu cầu giữ dữ liệu; **không tự release** nếu cần restore sau.
4. Nếu đã được cho phép, release instance pay-as-you-go lab đúng ID.
5. Kiểm tra các **restore instances, read-only instances, proxies, retained backups, log services và DTS tasks** còn phí.
6. Xem Billing/Cost Center sau cleanup; xóa rule/secret tạm theo policy nhưng **không xóa shared VPC/vSwitch**.
7. Ghi tổng chi phí và bài học sizing.

## 14. Ma trận lựa chọn: ba kịch bản kiến trúc

### 14.1. Dev/test với chi phí thấp

| Tiêu chí | Lựa chọn |
| --- | --- |
| Engine | MySQL hoặc PostgreSQL theo ứng dụng |
| Version | Major được hỗ trợ và driver kiểm thử |
| Edition | **Basic** nếu chấp nhận downtime |
| Class | General-purpose nhỏ nhất đáp ứng bài test |
| Storage | ESSD level thấp được hỗ trợ, dung lượng đủ |
| Region | Cùng môi trường app, không vi phạm yêu cầu dữ liệu |
| Network | Private VPC, whitelist một ECS lab |
| Billing | Pay-as-you-go, budget alert và cleanup |
| Backup | Default policy, test restore nếu cần |
| **Không nên kỳ vọng** | Production HA hoặc DR chỉ với Basic |

### 14.2. Production OLTP cho nền tảng học tập

| Tiêu chí | Lựa chọn đề xuất để đánh giá |
| --- | --- |
| Engine | MySQL/PostgreSQL tùy schema, team và compatibility |
| Major | Bản được RDS hỗ trợ dài hạn, driver đã test |
| Edition | **High-availability**, cân nhắc Multi-Zone |
| Class | Dedicated hoặc general-purpose theo benchmark |
| Storage | ESSD/Performance phù hợp measured IOPS/latency |
| Region | Cùng Region app, tuân thủ data residency |
| Network | Private endpoint, SG/whitelist chặt, TLS |
| Accounts | Runtime DML, migration DDL, DBA tách riêng |
| Backup | Data+log/PITR phù hợp RPO, định kỳ restore drill |
| Billing | Subscription nếu tải ổn định dài hạn và tính toán hiệu quả |
| Observability | CPU, connections, slow SQL, storage, failover, backup |

### 14.3. SaaS tải bùng nổ theo mùa thi

| Tiêu chí | Cần kiểm chứng |
| --- | --- |
| Engine | Cùng engine ứng dụng hoặc so sánh migration cost |
| Load | Burst ratio, max QPS, time-to-scale, DB connections |
| Billing | **Serverless RCU** nếu combo engine/Region/edition có hỗ trợ |
| HA | Serverless architecture và recovery/failover matrix tương ứng |
| Scaling | Min/max RCUs, cold/pause behavior, auto-storage expansion |
| Cost | RCU-hours, storage, backup, log, network, idle baseline |
| App | Pool/retry điều chỉnh theo scaling, timeout, duplicate writes |
| Guardrails | Max budget, connection cap, alarms khi RCU/IOPS tăng |
| Fallback | Resize fixed-class hoặc chuyển kiến trúc khi latency/SLO không đạt |

**Không chọn serverless chỉ vì tên “serverless”.** Cần PoC về độ trễ scale-up, mức hoạt động tối thiểu, billing và khả năng chịu tải write-heavy.

## 15. Troubleshooting và tiêu chí giám sát production

### 15.1. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra |
| --- | --- | --- |
| App không kết nối được RDS | VPC/Region khác, sai endpoint/port, RDS chưa Running | DNS, route, RDS Basic Information |
| Connection timeout dù credential đúng | Whitelist/SG chặn hoặc network route lỗi | Private ECS IP, firewall/SG, TCP test |
| `Access denied for user` | Username/password/host grant sai | SQL account, RDS account grants, secret rotation |
| TLS certificate verification fail | CA sai, hostname không khớp, cert hết hạn | CA download và connection string |
| Connection quá nhiều | App pool × replica lớn, connection leak | Active sessions, max connections, Hikari metrics |
| CPU 90% nhưng QPS thấp | Query xấu, lock/contention, full scans | Slow SQL, EXPLAIN, query plan |
| Disk full dù data tables không lớn | Binlog/WAL, replication slots, temp tables, index | Storage metrics, log management và auto-expansion |
| Query p95 tăng sau upgrade | Query optimizer/collation/SQL mode đổi | Benchmark diff, EXPLAIN, minor/major version |
| Replica lag cao | Write load, slow replica hoặc network | Replication delay metric và query routing |
| Failover làm app lỗi | Connection pool giữ connection cũ, không retry an toàn | DNS, connection validation, logs |
| HA không phục hồi bảng bị xóa nhầm | Lỗi logic đã replicate | PITR restore từ recovery point |
| Không restore được đúng mốc | Không có log chain/retention phù hợp | Backup strategy, PITR availability |
| RDS SQL Server thiếu feature | License edition hoặc version không hỗ trợ | SQL Server support matrix |
| PostgreSQL extension không tạo được | RDS không cung cấp extension/quyền superuser | Supported extensions list |
| Không tạo được SKU đã chọn | Region/Zone thiếu capacity hoặc combo không hỗ trợ | Trang mua và quota, chọn class/Zone khác |
| Storage auto-expand tăng bill | Threshold và max capacity quá rộng | Storage history, alert và retention |
| Public endpoint bị dò quét | Whitelist quá rộng, lộ credential | Thu hẹp IP, TLS, rotate secret, audit |
| Resize/upgrade gây gián đoạn | Thiếu maintenance plan, switchover/restart | Scheduled event, app retry, rollout window |

### 15.2. Dashboard tối thiểu

| Lớp | Metric | Câu hỏi vận hành |
| --- | --- | --- |
| DB availability | Instance Running, endpoint checks, failover events | DB có phục vụ giao dịch không? |
| Compute | CPU, free memory | Bottleneck tài nguyên hay query? |
| Connections | Connections, failed connections, pool wait | Có cạn connection slot không? |
| SQL | Slow query count, p95/p99 latency, deadlocks, transaction duration | Schema/index cần tối ưu ở đâu? |
| Storage | Capacity used/free, IOPS, throughput, latency | Đầy đĩa hoặc I/O throttle? |
| Replication | Standby/replica health và lag theo hỗ trợ | Read replica còn đủ mới không? |
| Backup | Last successful data/log backup, recovery window | Có restore được không? |
| Security | Login failures, whitelist/SG changes, account grants | Có truy cập trái phép không? |
| Cost | Instance, backup, storage, read replicas, network | Chi phí theo workload có hợp lý không? |
| Release | Engine version, maintenance/scheduled events | Có impending EOL/upgrade risk không? |

Có thể dùng **RDS Monitoring, CloudMonitor, Database Autonomy Service (DAS), DMS, SLS/ActionTrail** tùy tính năng có ở engine và Region. Không suy rằng mọi metric đều tự có sẵn; cần bật hoặc kết nối collector/exporter phù hợp.

## 16. Bài tập tình huống và tổng kết

### 16.1. Bài toán quyết định cho nền tảng giáo dục

Một hệ thống Spring Boot hiện dùng **MySQL 5.7** tự quản lý trên ECS. Có 150 GiB data, 60 GiB indexes, 8 app replicas mỗi replica pool 20 connections. Đỉnh tải 1.200 queries/giây, trong đó 75% read. SLO ứng dụng yêu cầu phục vụ khi một AZ lỗi; yêu cầu phục hồi thao tác xóa nhầm trong vòng 60 phút với RPO nghiệp vụ tối đa 5 phút. Doanh nghiệp cần giảm thời gian vận hành database thủ công.

**Nhiệm vụ:**

1. Chọn **RDS MySQL** hay chuyển engine; nêu tác động đến SQL dialect, JDBC và migration.
2. So sánh **MySQL 8.0 và 8.4** theo tương thích, EOL/community lifecycle, extension/kernel và khả năng mua trên Region.
3. Chọn **HA Multi-Zone** thay vì Basic, giải thích vì sao standby không tự phục vụ read.
4. Cân nhắc read-only instance vì tỷ lệ read 75%, nhưng nêu dữ liệu nào bắt buộc đọc primary.
5. Đề xuất instance type/storage bắt đầu từ benchmark và working-set, không chỉ theo 1.200 QPS.
6. Dự tính dữ liệu 12 tháng nếu tăng 5 GiB/tháng, cộng headroom cho index, logs và migration.
7. Tính **8 × 20 = 160** kết nối tiềm năng và lượng pool bổ sung cần tính.
8. Thiết kế Region/VPC/vSwitch và private endpoint từ ECS/ACK, tránh public DB.
9. Phân quyền DB account runtime/DDL/reporting và RAM operator; bật TLS và giám sát.
10. Lập backup full+log/PITR, test restore tới một điểm trước lỗi logic.
11. Trình bày quy trình nâng cấp/migration từ MySQL 5.7 sang bản hỗ trợ mới, đảm bảo rollback và đối soát dữ liệu.
12. Lập bảng cost gồm HA, ESSD, backup, optional replica, network và monitoring.
13. Đưa ra ba chỉ số chứng minh lựa chọn đúng sau 30 ngày: p95 query latency, failover recovery time, cost per 1.000 transactions.
14. Mô phỏng RDS primary switchover ở staging và kiểm tra application reconnect/idempotency.

### 16.2. Tiêu chí đạt

| Tiêu chí | Bằng chứng |
| --- | --- |
| Engine | Tương thích SQL/driver và extension được kiểm thử |
| Version | Có kế hoạch EOL/major migration và rollback |
| Edition | Hiểu Basic/HA/Cluster, standby không nhầm replica |
| Region/Zone | Đáp ứng data residency và multi-Zone HA |
| Resources | CPU/RAM/IOPS/storage dựa trên load test |
| Security | Private network, whitelist/SG, SQL grants và TLS |
| Backup | Recovery window/PITR và restore drill đạt mục tiêu |
| Connection handling | Pool/reconnect/idempotency đúng khi failover |
| Cost | Có compute, storage, backup, network, replicas và alarms |
| Operations | Metrics, maintenance window, ownership và runbook |
| Lab | Tạo DB/account/schema/query được trên RDS lab |
| Safety | Không thử xóa dữ liệu hoặc failover trên DB dùng chung |

### 16.3. Câu hỏi tự kiểm tra

1. Engine, major version và RDS instance khác nhau thế nào?
2. Một RDS instance có thể chứa nhiều logical databases không?
3. ApsaraDB RDS hỗ trợ bốn engine nào theo danh mục năm 2026?
4. Vì sao MySQL và MariaDB không nên coi là thay thế hoàn toàn chỉ bằng đổi URL?
5. MySQL 8.4 có được RDS công bố hỗ trợ trong năm 2026 không?
6. MySQL 5.7 community EOL có đồng nghĩa RDS lập tức ngừng hoạt động không?
7. Vì sao không nên chọn Basic Edition cho ứng dụng có yêu cầu failover chặt?
8. Standby trong High-availability Edition có phục vụ read queries của app không?
9. Multi-Zone HA và cross-Region DR khác nhau thế nào?
10. Khi RDS primary failover, app có cần xử lý connection reset không?
11. Vì sao 10 app replicas với pool 40 có thể làm RDS tăng đến 400 connections?
12. Có nên scale CPU trước khi xem EXPLAIN và slow SQL không?
13. ESSD PL3 có luôn cải thiện một query đang chờ lock không?
14. RDS internal endpoint có bỏ qua IP whitelist và SQL permissions không?
15. Vì sao không nên cấp public access `0.0.0.0/0` cho RDS?
16. RAM account admin có tự là SQL admin không?
17. Vì sao HA không khôi phục được một lệnh DELETE sai đã replicate?
18. Data backup và log backup phối hợp để tạo PITR như thế nào?
19. Storage auto-expansion có tự động giảm dung lượng khi xóa nhiều rows không?
20. Billing Pay-as-you-go khác Subscription và Serverless RCU ở điểm nào?
21. Vì sao serverless availability phải kiểm tra theo engine/Region?
22. Khi nâng cấp major version, rollback app có khôi phục DB schema tự động không?

**Định hướng đáp án:** (1) phần mềm/phiên bản/tài nguyên quản lý; (2) có, dùng chung instance resources; (3) MySQL, PostgreSQL, SQL Server, MariaDB; (4) dialect/features có khác; (5) có từ tháng 5/2026; (6) không, có RDS extended support với giới hạn; (7) single node không có hot standby; (8) không trong HA chuẩn; (9) khác fault domain Region; (10) có; (11) pool cộng dồn; (12) không; (13) không; (14) không; (15) mở rộng bề mặt tấn công; (16) không; (17) lỗi logic replicate; (18) data snapshot + continuous logs; (19) không; (20) cam kết thời hạn/tính theo usage/tính theo RCU; (21) matrix khác nhau; (22) không.

### 16.4. Tổng kết

**Chọn database instance đúng nghĩa là thiết kế một hệ thống dữ liệu có thể vận hành lâu dài.** Cần đánh giá **engine và SQL compatibility**, major/minor lifecycle, HA edition, Region/VPC, storage/instance class, SQL account và TLS, backup/PITR, scaling và tổng chi phí. Với nền tảng học trực tuyến, RDS quản lý transaction còn OSS lưu media; ứng dụng Spring Boot dùng private endpoint, pool kết nối phù hợp và retry an toàn khi failover.

**Một instance tạo thành công chưa chứng minh kiến trúc thành công.** Chỉ khi đã chạy load test, phục hồi backup trên môi trường khác, xác minh failover/reconnect, đo chi phí và diễn tập nâng cấp thì mới đủ bằng chứng đưa cấu hình đó vào production.

### 16.5. Tài liệu chính thức Alibaba Cloud để đối chiếu

- [ApsaraDB RDS — Product overview and supported engines](https://www.alibabacloud.com/help/en/rds/)
- [ApsaraDB RDS — Getting started, engine/version overview](https://www.alibabacloud.com/help/en/rds/getting-started)
- [RDS MySQL — Create an instance and select edition/Region/network](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-an-apsaradb-rds-for-mysql-instance-1)
- [RDS PostgreSQL — Create an instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/create-an-apsaradb-rds-for-postgresql-instance)
- [RDS SQL Server — Create an instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-sql-server/create-an-apsaradb-rds-for-sql-server-instance-1)
- [RDS MariaDB — Product introduction](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mariadb/what-is-apsaradb-rds-for-mariadb)
- [RDS MySQL — Editions and upgrade paths](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/product-editions/)
- [RDS MySQL — High-availability Edition and primary/secondary](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition)
- [RDS MySQL — 8.4 release notice (May 2026)](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/apsaradb-rds-for-mysql-supports-mysql-8-4)
- [RDS MySQL — Major version lifecycle](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/major-version-lifecycle-description)
- [RDS MySQL — Storage types](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/storage-types-for-apsaradb-rds-for-mysql/)
- [RDS — Storage type selection](https://www.alibabacloud.com/help/en/rds/product-overview/storage-types)
- [RDS MySQL — Instance types, CPU/RAM/IOPS/connections](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/specifications-2/)
- [RDS MySQL — Whitelist configuration](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-an-ip-address-whitelist-for-an-apsaradb-rds-for-mysql-instance)
- [RDS MySQL — Security group integration](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-security-group)
- [RDS MySQL — SSL/TLS encryption](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-a-cloud-certificate-to-enable-ssl-encryption)
- [RDS MySQL — Backup guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-guide)
- [RDS MySQL — Configure PITR policy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection)
- [RDS MySQL — Minor engine version upgrades](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/update-the-minor-engine-version-of-an-apsaradb-rds-for-mysql-instance)
- [RDS PostgreSQL — Serverless instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/create-a-serverless-apsaradb-rds-for-postgresql-instance)
- [RDS PostgreSQL — Automatic storage expansion](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/configure-automatic-storage-expansion-for-an-apsaradb-rds-for-postgresql-instance)
- [RDS — Billing overview](https://www.alibabacloud.com/help/en/rds/product-overview/billing-overview)
- [RDS — Scaling instance capacity](https://www.alibabacloud.com/help/en/rds/support/how-do-i-scale-an-apsaradb-rds-instance)
