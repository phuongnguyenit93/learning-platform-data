# Mở rộng tài nguyên và thay đổi cấu hình database trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu học tập

Khi số học viên truy cập nền tảng tăng, API **Spring Boot** có thể gặp lỗi timeout khi truy vấn dữ liệu khóa học, tải báo cáo chậm, số kết nối đến database chạm ngưỡng, hoặc ổ đĩa database sắp đầy. Có nhiều phản ứng khác nhau: tăng CPU/RAM cho instance hiện có, tăng dung lượng lưu trữ, tạo read-only instance để chia tải truy vấn, thay loại ổ đĩa, điều chỉnh tham số hoặc chuyển sang kiến trúc phân tán.

**Không phải mọi dấu hiệu chậm đều được giải quyết bằng nâng cấu hình.** Nếu câu SQL thiếu index, transaction giữ lock quá lâu hoặc HikariCP tạo quá nhiều connections, thêm vCPU chỉ có thể khiến hóa đơn cao hơn mà độ trễ vẫn xấu. Mặt khác, nếu database thực sự thiếu CPU, bộ nhớ hay IOPS trong giờ cao điểm, tối ưu code mà không điều chỉnh năng lực vật lý có thể cũng không đáp ứng được SLO.

Bài thuộc chương **Cơ sở dữ liệu quan hệ** của module **CLOUD_PROVIDERS_ALIBABA**: tìm hiểu cách xây dựng và vận hành ứng dụng trên Alibaba Cloud từ RAM/VPC/ECS/OSS đến RDS, container, serverless, tích hợp sự kiện, bảo mật, mở rộng, giám sát và chi phí. Trọng tâm là **ApsaraDB RDS for MySQL**, đồng thời phân biệt những điều kiện của **RDS for PostgreSQL** và **PolarDB for MySQL** để tránh áp dụng một quy tắc cho mọi engine/edition.

Sau bài học, người học có thể:

1. Chẩn đoán CPU, RAM, IOPS, storage, connection và truy vấn trước khi scale.
2. So sánh **vertical scaling**, **storage expansion**, **read scaling** và các kiến trúc phân tán.
3. Chọn instance type, edition, storage type và thời điểm switchover phù hợp.
4. Mở rộng RDS MySQL/PostgreSQL an toàn, biết tác động downtime và endpoint.
5. Hiểu read-only instances, **database proxy**, replication lag và read-after-write consistency.
6. Phân biệt thay **instance specifications** với sửa **database engine parameters**.
7. Xem xét auto scaling bằng DAS, auto storage expansion, giới hạn serverless/PolarDB.
8. Chuẩn bị backup/PITR, runbook, rollback, RAM/IAM, ứng dụng Spring Boot tự kết nối lại.
9. Dự toán ngân sách và thực hành thay cấu hình trên môi trường test có kiểm soát.

## 2. Xác định nút thắt trước khi nâng cấu hình

### 2.1. Những tài nguyên chi phối hiệu năng

| Tài nguyên hoặc chỉ số | Triệu chứng khi bão hòa | Tăng cấu hình có giúp? | Kiểm chứng |
| --- | --- | --- | --- |
| **CPU utilization** | Query p95 tăng, CPU cao kéo dài | Có nếu CPU thực là nút thắt | CPU, execution time, slow SQL |
| **Available memory / buffer pool** | Page cache miss, disk reads tăng | Có thể; kiểm tra SQL và working set | Memory, InnoDB buffer pool, page reads |
| **Disk IOPS / throughput / latency** | Ghi/đọc bị chậm khi CPU còn dư | Có thể cần storage type/PL lớn hơn | IOPS, read/write latency, disk queue |
| **Storage used/free** | Ghi thất bại, cảnh báo hết dung lượng | Cần capacity expansion, cleanup | GiB used/free, binlog, temp files |
| **Active/max connections** | Too many connections / connection acquire timeout | Có thể nhưng thường cần pool tuning | Connections, Hikari wait, leak |
| **Lock wait / deadlock** | Transaction chậm, deadlock nhiều | Không phải biện pháp chính | Lock graph, transaction size, SQL |
| **Replication delay** | Replica trả dữ liệu cũ | Thêm read replica có thể làm nặng thêm lag | Replica delay, long transactions |
| **Network RTT/packet loss** | App timeout dù DB khỏe | Thường không | VPC, zone, DNS, TLS, network metrics |
| **Application retry storm** | Tải DB tăng khi gặp lỗi ngắn | Không; cần backoff và giới hạn retry | Logs, tracing, per-request retry |

Ví dụ: CPU MySQL 25%, disk IOPS chạm giới hạn, latency của truy vấn `SELECT` tăng. Tăng từ 4 lên 8 vCPU có thể không cải thiện đáng kể; nên kiểm tra **ESSD performance level, execution plan, index và truy vấn đọc lặp lại**.

### 2.2. Phân biệt các kiểu “hết tài nguyên”

~~~mermaid
flowchart TD
    A["API latency / error tăng"] --> B{"Database CPU cao kéo dài?"}
    B -->|"Có"| C["Slow SQL, index, lock, CPU saturation"]
    B -->|"Không"| D{"Disk IOPS/latency cao hoặc storage gần đầy?"}
    D -->|"Có"| E["Storage type, IOPS, binlog, capacity"]
    D -->|"Không"| F{"Connections/lock wait cao?"}
    F -->|"Có"| G["Hikari pool, transactions, max_connections"]
    F -->|"Không"| H["Network, application, downstream, cache"]
    C --> I["Tối ưu workload + chọn scale phù hợp"]
    E --> I
    G --> I
    H --> I
~~~

Mục tiêu là có **giả thuyết có thể đo** trước khi bấm Change Specifications. Nếu lỗi đến từ câu truy vấn chạy full table scan trên hàng trăm triệu dòng, thêm replica chỉ tăng số máy cùng thực hiện truy vấn kém hiệu quả.

### 2.3. Nhóm metric phải lấy làm baseline

Trước mỗi thay đổi, ghi trong tối thiểu một chu kỳ tải đại diện:

- CPU utilization p50/p95 và peak theo giờ.
- Memory usage/buffer pool hiệu quả, page reads.
- Disk used/free và **tốc độ tăng GiB/ngày**.
- Disk read/write IOPS, throughput, latency, queue.
- Connections active/max, new connections per second.
- Query QPS/TPS, slow SQL count, p95/p99 SQL latency.
- Lock wait, deadlocks, long-running transactions.
- Replica delay, network RTT, failover events.
- Spring Boot request p95/p99, HTTP 5xx, Hikari wait và GC.
- Cost hiện tại và budget còn lại.

Các metric có thể được xem qua **RDS Monitoring, Database Autonomy Service (DAS), CloudMonitor, performance insight/SQL insight** và APM phía ứng dụng theo edition/gói. Tên màn hình có thể đổi theo region và console version.

### 2.4. Ước lượng theo tăng trưởng

Ví dụ giả định:

~~~text
Dung lượng hiện tại:        180 GiB
Dữ liệu tăng trung bình:      4 GiB/ngày
Peak tăng dự kiến:            6 GiB/ngày
Ngưỡng cần giữ trống:        25% dung lượng
Dung lượng cấp hiện tại:    250 GiB

Sau 20 ngày ở tốc độ 6 GiB/ngày:
  used = 180 + 6 × 20 = 300 GiB
=> Đã vượt 250 GiB nếu không scale.

Muốn chỉ dùng <= 75% disk ở ngày thứ 20:
  capacity >= 300 / 0,75 = 400 GiB.
~~~

Đây chỉ là **capacity model**. Cần tính thêm binary logs, temporary tables, index rebuild, transaction logs và backup behavior theo engine. Không sử dụng giá trị 25% như ngưỡng mặc định Alibaba Cloud.

## 3. Bốn hướng mở rộng database

### 3.1. Scale up/down dọc (vertical scaling)

Thay instance type để có thêm hoặc bớt **vCPU, memory và năng lực kết nối/I/O** theo cấu hình được sản phẩm hỗ trợ.

- **Scale up:** khi CPU, memory hoặc connection throughput thực sự thiếu.
- **Scale down:** sau peak hoặc khi tối ưu workload làm giảm nhu cầu; phải đo headroom và tác động restart/switchover.
- **Ưu điểm:** không yêu cầu sharding dữ liệu, endpoint thường giữ nguyên, ít thay đổi schema.
- **Hạn chế:** có trần instance type, tăng chi phí, có thể có ngắt kết nối và không xử lý query/lock sai.

### 3.2. Storage expansion và điều chỉnh storage type

Tăng GiB, thay loại disk (ví dụ Standard SSD sang **Enterprise SSD / ESSD** khi hỗ trợ), chọn **ESSD PL** đáp ứng throughput/IOPS.

- **Capacity** và **performance** khác nhau: 1 TiB không mặc nhiên có IOPS vô hạn.
- Có thể mở rộng storage độc lập với CPU/RAM ở những cấu hình hỗ trợ.
- Thu hẹp storage (scale-in) bị hạn chế hơn mở rộng; không coi là thao tác đối xứng.
- Phải chú ý thời gian snapshot đang chạy, storage type và tác động network switchover.

### 3.3. Scale out theo read-only instances

Với hệ thống đọc nhiều hơn ghi, thêm **read-only instances** và điều hướng `SELECT` có thể giảm tải primary. Cần hiểu:

- Read-only không đồng nghĩa HA secondary/standby.
- **INSERT/UPDATE/DELETE** vẫn cần writer.
- Replication lag làm dữ liệu đọc có thể cũ.
- Có thể dùng database proxy hoặc routing thủ công trong Spring Boot.
- Số replica tăng có chi phí compute/storage/network và quản lý consistency.

### 3.4. Scale theo kiến trúc (horizontal data partitioning)

Khi writer đạt trần dù đã tối ưu SQL và nâng instance type, có thể xem xét:

- Tách dữ liệu theo tenant, course, thời gian hoặc business domain.
- Sharding / phân vùng logic nhiều database instances.
- Queue, batch, cache cho workload thích hợp.
- Chuyển workload đọc/phân tích sang kho riêng.
- Dùng **PolarDB** hoặc sản phẩm phù hợp khi cần kiến trúc storage/compute độc lập và read scaling.

**Sharding không phải bước nâng cấu hình một nút bấm**: phải thiết kế routing key, multi-shard transaction, unique IDs, migration, global queries và recovery.

### 3.5. Ma trận chọn phương án

| Tình huống | Hướng ưu tiên | Điều phải chứng minh |
| --- | --- | --- |
| CPU MySQL 90% giờ cao điểm | Tối ưu slow SQL; cân nhắc scale up | p95 và CPU giảm sau thay đổi |
| Buffer pool miss lớn, disk read nhiều | Index/working set và thêm RAM | Cache hit, read IOPS cải thiện |
| Storage còn 8%, tăng 5 GiB/ngày | Expand storage / auto expansion | Không gián đoạn ghi, cảnh báo hiệu quả |
| Báo cáo SELECT chiếm 70% CPU | Read replica + proxy/routing | Writer CPU giảm, lag đáp ứng SLA |
| Too many connections | Tune Hikari/pooling, DB proxy nếu hỗ trợ | Wait time/connection churn giảm |
| Một transaction giữ lock 60 giây | Fix transaction/SQL | Lock wait giảm |
| Nhiều tenant với writer bottleneck | Thiết kế phân vùng/sharding hoặc nền tảng khác | Mô hình nhất quán và data migration |
| Lượng truy cập thay đổi bất thường | DAS auto performance scaling nếu eligible | SLO, scale activities và billing |

## 4. RDS instance model và điều kiện thay cấu hình

### 4.1. Engine và edition rất quan trọng

Alibaba Cloud **ApsaraDB RDS** hỗ trợ các engine như **MySQL, PostgreSQL, SQL Server và MariaDB**, nhưng **không cùng một bảng thay đổi configuration**. Ngay trong MySQL còn phụ thuộc:

- **Basic, High-availability, Cluster, Enterprise edition** (theo engine/version).
- **Local disk, standard SSD, ESSD, premium-performance cloud disk**.
- **Subscription, pay-as-you-go hoặc serverless billing**.
- Region/zone và loại instance (dedicated/general-purpose/YiTian/legacy).
- Engine major/minor version, RDS read-only instances và backup status.

Không lấy thao tác dành cho MySQL High-availability ESSD áp dụng nguyên vào PostgreSQL Basic/local disk.

### 4.2. Trạng thái và order

Theo tài liệu **RDS MySQL Change configuration** cập nhật **18/08/2026**:

1. Instance thường phải đang **Running**.
2. Account không có unpaid renewal orders; phương thức **subscription/pay-as-you-go** được hỗ trợ ở trang hướng dẫn này. **Serverless** có workflow riêng.
3. Nếu instance legacy, có thể phải nâng sang instance type còn bán trước.
4. Một số thay đổi edition/product type/storage type bị giới hạn bởi zone hoặc engine version.
5. Sau khi submit change order, **không thể hủy đơn** theo hạn chế được tài liệu nêu. Phải review cấu hình mới và tác động trước khi confirm.
6. Không thực hiện DDL trong khoảng thay đổi cấu hình đang tiến hành theo cảnh báo.

Đừng tự động chạy job đổi cấu hình trong production nếu chưa có cửa sổ bảo trì, backup và người phê duyệt.

### 4.3. High-availability edition và Basic edition

**RDS Basic Edition** thường chỉ có một database node, **không có hot standby**. Khi thay cấu hình hoặc engine version, outage có thể dài hơn hẳn RDS High-availability/Cluster. Với ứng dụng cần availability cao, chọn edition phù hợp thay vì chỉ nâng CPU của Basic.

**High-availability/Cluster** có cơ chế primary/secondary và switchover được quản lý. Thay CPU/RAM/edition vẫn có thể gây **transient disconnection**, nên ứng dụng phải tự reconnect và thực hiện retry an toàn.

Không nhầm **standby node bảo đảm HA** với **read-only instance phục vụ scale-out truy vấn**; đây là vai trò khác nhau.

### 4.4. Endpoint và IP khi thay cấu hình

Với RDS MySQL/PostgreSQL theo workflow change specifications, **instance ID và connection endpoint không đổi**, nhưng **IP phía sau DNS có thể đổi** nếu instance di chuyển host/switchover.

~~~text
Application JDBC:
  jdbc:mysql://<rds-private-endpoint>:3306/learning

Không dùng:
  jdbc:mysql://<hard-coded-current-ip>:3306/learning
~~~

Tài liệu MySQL khuyến nghị Java có DNS cache TTL **60 giây hoặc ngắn hơn** khi cần theo kịp đổi VIP; đây là **khuyến nghị kết nối lại** chứ không phải một điều kiện luôn đủ. DNS TTL, driver, pool và network cần được kiểm tra thực tế.

## 5. Tác động downtime của scale và storage

### 5.1. Bảng tác động theo MySQL

| Thao tác | Tác động được tài liệu mô tả | Lưu ý |
| --- | --- | --- |
| Đổi instance type hoặc edition trên local disk | Có thể migration rồi switchover | Data volume ảnh hưởng thời gian migration |
| Đổi instance type trên cloud disk | Thường vài phút để xử lý, có switchover | Kết nối có thể gián đoạn ngắn |
| **Scale out storage trên standard SSD** | Có thể transient disconnection | Test, chọn low-traffic window |
| **Scale out storage trên ESSD / premium-performance disk** | Theo tài liệu, không có transient disconnection ở thao tác storage expansion thuần túy | Snapshot đang chạy có thể trì hoãn |
| **Scale in storage** khi được hỗ trợ | Có transient disconnection | Không hỗ trợ cho mọi storage type |
| Đổi thông số Basic Edition | Có thể outage dài vì không có standby | Tránh giờ phục vụ người dùng |

Tài liệu MySQL nêu switchover thường gây ngắt kết nối **khoảng 15 giây**, nhưng có thể lâu hơn do driver, connection recovery và workload; tài liệu giới hạn chung nêu mức/biến thiên khác. **Không đặt “15 giây” làm SLA**: phải đo và lập budget outage theo edition/engine thực.

### 5.2. Storage expansion không giống storage shrink

Một RDS MySQL instance có hỗ trợ scale down disk không có nghĩa mọi instance đều thu nhỏ được:

- **Standard SSD** có hạn chế scale-in.
- Một số High-availability/Basic + cloud disk có quy trình scale-in, nhưng phụ thuộc disk type/edition.
- Local disk scale-in có điều kiện.
- Khi shrink, cần xem used space, binlogs, temporary space, read-only replicas và downtime.
- **DELETE** rows không mặc định làm file dữ liệu co ngay; tái tổ chức bảng/`OPTIMIZE TABLE` có thể có lock/IO/space impact và phải đánh giá trước.

Trước khi giảm disk, không chỉ nhìn business table rows; database có logs, index, temporary files và backup-related local usage.

### 5.3. Instance endpoint còn nguyên không đồng nghĩa transaction còn nguyên

Khi switchover:

- Connections đang mở có thể lỗi.
- Một transaction chưa commit có thể rollback; kết quả của commit ngay trước timeout có thể **không rõ phía client**.
- Prepared statements/session variables/temp tables có thể cần được khởi tạo lại trên connection mới.
- Connection pool cần loại bỏ connections hỏng, không giữ socket cũ.
- Request API cần phân biệt **retry được** với **retry gây ghi trùng**.

Đối với thanh toán hoặc ghi điểm học viên, phải có **idempotency key** và database unique constraints, không tự retry một `INSERT` không idempotent chỉ vì thấy `Communications link failure`.

## 6. Thay đổi instance specifications trong RDS Console

### 6.1. Runbook trước khi bấm Apply

1. Chọn đúng **Alibaba Cloud account, region, RDS instance ID, engine, edition và billing method**.
2. Ghi baseline performance/cost, snapshot of parameters, DB version và endpoints.
3. Kiểm tra backlog replication và trạng thái read-only instances.
4. Xác nhận RDS **backup policy, log backup/PITR** và ít nhất một restore drill đã qua.
5. Kiểm tra RAM permissions và change approval; xác nhận không có unpaid order.
6. Chọn target CPU/RAM/storage/type đủ cho dự báo peak + headroom.
7. Đánh giá thời gian migration/switchover và khả năng rollback bằng instance cũ/backup.
8. Kiểm tra **Java DNS/reconnect, Hikari pool, retries** và không có long transaction khó ngắt.
9. Thông báo change window; đặt freeze DDL và batch jobs nếu rủi ro.
10. Chuẩn bị dashboard/alert và người phụ trách kiểm thử ứng dụng sau đổi.

### 6.2. Quy trình trên console MySQL

Theo menu RDS:

1. Mở **ApsaraDB RDS Console → Instances**.
2. Chọn region chính xác, mở instance.
3. Trong **Basic Information → Configuration Information**, chọn **Change Specifications / Change Configurations**.
4. Với subscription, chọn upgrade/downgrade và xem chênh lệch phí.
5. Chọn instance type/edition/storage capacity/storage type được hỗ trợ.
6. Chọn **Switch Time**: **Execute Immediately** hoặc **Switch Within Maintenance Window**, nếu workflow hiển thị lựa chọn này.
7. Review target specification và **Impacts**. Một số thay đổi storage thuần túy thực hiện ngay và không có tùy chọn maintenance window.
8. Xác nhận order/payment sau khi được phê duyệt. Vì không thể hủy order sau khi submit, đừng dùng production làm màn hình demo.
9. Theo dõi **Task List**, trạng thái Upgrading/Downgrading/Switching.
10. Khi hoàn tất, kiểm tra CPU/memory/storage đã thay, endpoint DNS, connections và SLO.

**Trong khi đang chờ switchover**, instance có thể vẫn ở trạng thái Upgrading/Downgrading, và các thao tác khác như renew/change spec/cross-zone migration có thể không thực hiện được.

### 6.3. Những việc cần kiểm tra sau đổi

~~~text
A. RDS instance status trở về Running
B. Target specification/storage hiện chính xác
C. Database endpoint vẫn resolve và nhận kết nối
D. Không có alert replication lag / storage / failed tasks
E. Spring Boot /actuator/health/readiness healthy
F. API GET + write test được cấp phép thành công
G. p95/p99, throughput, error rate trở lại SLO
H. Connection pool chấp nhận kết nối mới và loại bỏ kết nối lỗi
I. Cost/billing thực tế phản ánh cấu hình mới
J. Có báo cáo completion và evidence
~~~

Không chỉ dựa vào một thông báo console “Succeeded”: ứng dụng có thể vẫn gặp DNS caching hoặc pool stale connections sau switchover.

## 7. Mở rộng read capacity bằng read-only instance và proxy

### 7.1. Primary, standby và read-only là ba chức năng khác nhau

~~~mermaid
flowchart LR
    APP["Spring Boot / JDBC clients"] --> PXY["RDS Database Proxy<br/>read/write endpoint"]
    PXY -->|"Writes + strong reads"| PRI[("Primary RDS MySQL")]
    PXY -->|"Eligible reads"| RO1[("Read-only instance A")]
    PXY -->|"Eligible reads"| RO2[("Read-only instance B")]
    PRI -. "HA sync/failover" .-> STBY[("Standby node")]
    PRI -. "Async replication" .-> RO1
    PRI -. "Async replication" .-> RO2
~~~

Sơ đồ mang tính logic: phương thức đồng bộ HA, replication và số node thay đổi theo edition. **Read-only instances phục vụ SELECT, không phải bản secondary hot standby**. Khi primary cần failover, cơ chế HA riêng mới điều phối writer; không tự giả định replica đọc sẽ được nâng thành writer.

### 7.2. Điều kiện phù hợp

Read-only instances hữu ích khi:

- Truy vấn đọc nhiều và chiếm CPU/I/O trên primary.
- Báo cáo hoặc dashboard có thể chấp nhận độ trễ dữ liệu theo SLA.
- Cần tách heavy SELECT/BI queries ra khỏi transaction write path.
- Ứng dụng có routing hoặc dùng database proxy hỗ trợ read/write splitting.

Không giúp đáng kể khi writer bị nghẽn bởi INSERT/UPDATE/DELETE, lock hoặc storage throughput viết.

### 7.3. Tạo read-only instance

Quy trình tổng quát:

1. Kiểm tra engine/edition/version hỗ trợ read-only.
2. Đánh giá storage/cấu hình của primary và dung lượng đọc.
3. Vào mục **Read-only Instances** trong RDS instance details hoặc tương đương.
4. Tạo read-only instance ở VPC/zone/instance type hợp lệ.
5. Chờ initial replication hoàn tất; kiểm tra độ trễ.
6. Xác minh network whitelist, RAM/DB account và monitoring.
7. Chỉ sau đó chuyển luồng đọc có thể chịu lag sang replica/proxy.
8. Benchmark writer latency và read replica lag sau chuyển tải.

### 7.4. RDS Database Proxy

**RDS for MySQL database proxy** hỗ trợ khi edition/version đáp ứng điều kiện, không hỗ trợ trên **RDS Basic Edition** theo tài liệu 09/10/2026. Khả năng gồm **read/write splitting, connection pooling, persistent connections, session consistency modes, SSL** theo cấu hình.

Thông thường luồng setup:

1. Có primary RDS và ít nhất một read-only instance.
2. Bật **Database Proxy** trong console.
3. Tạo proxy endpoint có **Read/Write attribute**.
4. Đặt read weights hoặc auto weights.
5. Chọn consistency level phù hợp.
6. Chuyển JDBC URL từ primary endpoint sang proxy endpoint khi đã kiểm thử.
7. Giám sát query routing, lag, proxy latency, writer CPU và cost.

Endpoint proxy là **hostname riêng**; không hard-code IP resolve ra. Thay endpoint của app có thể cần deployment/config update, khác với việc đổi instance spec giữ nguyên endpoint.

### 7.5. Read-after-write và replica lag

RDS read-only thường dùng replication **asynchronous**, do đó sau khi ghi có thể đọc thấy dữ liệu cũ:

~~~text
T0    API ghi điểm học viên = 95 vào Primary.
T0+5ms Replica chưa nhận/apply binlog mới.
T0+8ms API đọc điểm qua proxy → replica có thể trả điểm cũ.
T0+100ms Replica áp dụng thay đổi.
~~~

**Các mốc thời gian chỉ minh họa**, không phải SLA replication. Với nghiệp vụ cần dữ liệu mới nhất:

- Thực hiện read-after-write trên **primary endpoint**.
- Hoặc dùng consistency mode / force-master routing của proxy theo engine/version.
- Với RDS MySQL, các chế độ **session/global consistency** có thể chờ replica bắt kịp GTID, tăng latency và đôi khi chuyển tải về primary.
- Tránh đưa mọi SELECT về primary nếu mục đích là scale reads.

Tài liệu proxy có cơ chế hint `/*FORCE_MASTER*/` cho truy vấn cần strong read, nhưng chỉ dùng khi endpoint/proxy version hỗ trợ và kiểm thử ORM/SQL comments không bị lọc.

### 7.6. Read weights và ứng dụng

Ví dụ giả định primary weight 20, replica A 40, replica B 40 **không bảo đảm từng query phân bố đúng tỷ lệ cố định**: transaction, consistency, lag, health và proxy routing rules đều ảnh hưởng. Quan trọng là **đo query distribution và business consistency**, không chỉ đặt weight.

## 8. RDS PostgreSQL và PolarDB: không copy quy tắc MySQL

### 8.1. RDS for PostgreSQL

Theo hướng dẫn **Change instance specifications** cập nhật **10/10/2026**, PostgreSQL hỗ trợ thay edition, product type, storage type/capacity, instance type theo ràng buộc. Có thể có **transient connections** hoặc **restart**; downgrade instance type có thể restart primary. **Instance ID/endpoint** thường giữ nguyên.

Với read-only instances của PostgreSQL, tài liệu nhấn mạnh thứ tự khi đổi storage/instance type:

- **Mở rộng storage:** tăng read-only instances trước, rồi primary.
- **Thu nhỏ storage:** giảm primary trước, sau đó read-only instances.
- **Nâng instance type:** read-only trước, primary sau.
- **Hạ instance type:** primary trước, read-only sau.

Đây là **quy tắc được nêu cho PostgreSQL theo tài liệu tương ứng**, không phải trình tự mặc định cho tất cả các động cơ/database. Phải xác minh trên instance thực.

### 8.2. PolarDB for MySQL: shared storage và compute nodes

**PolarDB** có kiến trúc storage/compute tách biệt theo edition, cluster endpoint và các read-only nodes. Đối với PolarDB MySQL:

- Scale compute có thể tăng node specifications hoặc số read-only nodes theo model/edition.
- Shared storage khác với disk PV hoặc RDS local disk; quy tắc storage capacity phụ thuộc **subscription/pay-as-you-go và storage model**.
- Cluster/proxy endpoint có thể định tuyến đọc/ghi; cần kiểm tra consistency và auto-associate new read-only nodes vào custom endpoints.
- Những phiên bản PolarDB có **Serverless** có cơ chế elasticity khác với DAS auto scaling truyền thống.
- Không đánh đồng giới hạn PolarDB với RDS MySQL, kể cả khi SQL dialect tương tự.

Tài liệu PolarDB ngày **10/10/2026** lưu ý phương án DAS auto scaling truyền thống trong tài liệu đó hiện áp dụng cho **MySQL 5.6**, còn các edition khác cung cấp Serverless elasticity. Trước khi triển khai hãy kiểm tra đúng **version/series/edition**; trang DAS khác có thể mô tả phạm vi rộng hơn.

### 8.3. PolarDB đọc nhiều không tự giải quyết writer

Nếu primary write load đang bão hòa, thêm read-only nodes không làm `INSERT` nhanh lên. Có thể cần thay compute spec cho primary/cluster, tối ưu indexes/transactions hoặc xem xét mô hình dữ liệu. Auto scaling node count cũng không thay thế **read-after-write guarantees**.

## 9. Automatic performance scaling và tự mở rộng storage

### 9.1. DAS và auto scaling không phải một nút bấm chung

**Database Autonomy Service (DAS)** cung cấp nhiều khả năng quan sát, tối ưu và tự động hóa cho các RDS instances đủ điều kiện. Với **RDS for MySQL**, tài liệu **Configure performance auto scaling** ngày 21/08/2026 mô tả chính sách dựa vào CPU:

1. Theo dõi CPU utilization trong **observation window**.
2. Nếu mức sử dụng vượt **trigger threshold**, thực hiện scale up theo một bậc thông số instance type.
3. Có thể lặp theo chính sách cho đến **maximum specifications**.
4. Khi tải giảm, có thể scale down sau observation/stabilization theo điều kiện.
5. Việc nâng hạng có thể tăng thêm memory, IOPS và max connections theo instance class.

**Điều kiện và thuật toán khác nhau** giữa loại disk, instance type, edition và version. Scale tự động có thể phát sinh **switchover**, chi phí mới và độ trễ cung cấp tài nguyên. Không coi nó như HPA tăng Pod mà không gián đoạn connection.

### 9.2. Policy mô tả

~~~yaml
# Worksheet, KHÔNG phải DAS API payload.
rdsAutoPerformanceScaling:
  engine: "MySQL"
  enabled: true
  metric: "CPUUtilization"
  triggerPercent: 75
  observationMinutes: 5
  maxInstanceType: "<approved-target-class>"
  scaleDownEnabled: true
  protectPeakTime: true
  notify: ["database-operations"]
~~~

Các giá trị trên là **mẫu thảo luận**, không phải default của console. Kiểm tra điều kiện instance/region, DAS service-linked role, billing, max spec và khả năng scale-down trước khi bật.

### 9.3. Automatic storage expansion

Theo tài liệu cập nhật **09/10/2026**, RDS MySQL hỗ trợ tự tăng storage theo threshold khi dùng **cloud disk và edition phù hợp**:

- High-availability/Cluster Edition dùng cloud disk được hỗ trợ theo điều kiện.
- Một số Basic Edition cloud disk có đường cấu hình riêng qua DAS.
- Serverless RDS có cơ chế storage tự tăng riêng.
- Phải có account balance/quota và instance Running.
- Tăng dung lượng không sửa được data growth do bug, index/temp files hoặc binlogs.

Có thể đặt upper bound khi service hỗ trợ để **tránh chi phí không kiểm soát**. Không tin auto storage expansion sẽ cứu mọi instance đúng lúc khi mức tăng write đột ngột vượt ngưỡng dự đoán.

### 9.4. Dự báo và tự thực thi là hai chức năng khác nhau

Tính năng **prediction-based auto scaling** của RDS MySQL, theo tài liệu cập nhật **08/10/2026**, phân tích dữ liệu hiệu năng lịch sử rồi **đề xuất** scale-out; **không tự thay instance type**. Phải phân biệt:

| Loại | Hành vi | Quyền vận hành |
| --- | --- | --- |
| Prediction/recommendation | Tạo đề xuất nâng cấu hình | Operator xét và đặt order |
| Auto performance scaling | Thực thi theo policy | DAS role + policy guardrails |
| Scheduled scale | Thực thi theo thời điểm định trước | Kiểm tra overlap và maintenance |
| Storage auto expansion | Tăng GiB theo ngưỡng | Storage type/edition/ceiling/budget |

Chỉ bật tự động khi đã benchmark application reconnect, có alerts về **scale activities** và hệ thống downstream có khả năng chịu thay đổi.

## 10. Thay đổi database parameters thay vì chỉ nâng cấu hình máy

### 10.1. Phân biệt instance specification và engine parameter

| Loại thay đổi | Ví dụ | Tác động |
| --- | --- | --- |
| Instance specification | 4 vCPU/8GiB → 8 vCPU/16GiB | Có thể switchover/migration |
| Storage capacity | 250GiB → 400GiB | Phụ thuộc disk type |
| Storage type | Standard SSD → ESSD khi được hỗ trợ | Phụ thuộc edition/region |
| Engine parameter | `wait_timeout`, `max_connections` | Có thể dynamic hoặc restart |
| JDBC pool settings | Hikari max pool, maxLifetime | Thường chỉ restart/redeploy app |
| Proxy routing | Direct primary → RDS proxy endpoint | Đổi connection strategy, consistency |

**Thông số RDS không phải mọi tham số MySQL đều sửa được.** Theo tài liệu **Modify instance parameters** ngày 07/08/2026:

1. Vào RDS Instance → **Parameters**.
2. Chọn **Editable Parameters**, xem current value, valid range và cột **Force Restart**.
3. Chỉ chỉnh giá trị nằm trong khoảng cho phép.
4. Nhấn **Apply Changes**.
5. Một số thay đổi không cần restart nhưng **chỉ có hiệu lực trên kết nối mới**.
6. Một số parameter bắt buộc restart. Kiểm tra change impact và lên maintenance window.
7. Xem **Edit History**, lưu trước/sau và rollback plan.
8. Xác minh quy tắc đồng bộ parameters sang read-only instances.

Tài liệu MySQL nêu `SET GLOBAL` tùy tiện không được hỗ trợ cho tham số do RDS quản lý; không bỏ qua console/API để thay thông số ngoài phạm vi được cho phép.

### 10.2. Khi nào không nên tăng max_connections?

Một ứng dụng Spring Boot có 20 replicas, mỗi replica pool tối đa 20 connections. Upper bound ứng dụng có thể lên **400 connections**, chưa tính worker, dashboard và admin.

Tăng `max_connections` từ 500 lên 5000 không đồng nghĩa RDS có đủ CPU/RAM phục vụ 5000 queries đồng thời. Nhiều sessions có thể tăng memory, lock contention và context switching. Giải pháp tốt hơn có thể là:

- Giảm Hikari maximumPoolSize dựa theo DB throughput.
- Tối ưu query thời gian lâu và transaction giữ lock.
- Dùng database proxy/pooling nếu edition hỗ trợ.
- Giới hạn concurrency các batch jobs.
- Điều chỉnh backpressure tại API/queue, không để retry storm.
- Nâng instance type khi đã chứng minh thiếu resources.

### 10.3. Ví dụ thay wait_timeout có kiểm soát

1. Đo `Threads_connected`, idle sessions và app pool behavior.
2. Kiểm tra Hikari `maxLifetime`/`keepaliveTime` và TCP/network timeout.
3. Chọn `wait_timeout` hợp lệ theo RDS, không dùng giá trị tùy ý.
4. Xem có cần restart hay không.
5. Apply trong change window, theo dõi connection churn và lỗi socket.
6. Đóng/mở pool nếu tham số chỉ hiệu lực với sessions mới.
7. Ghi lại edit history và khả năng revert.

~~~yaml
# Change record, KHÔNG phải payload RDS parameter API.
parameterChange:
  instanceId: "<staging-instance-id>"
  parameter: "wait_timeout"
  oldValue: "<observed>"
  targetValue: "<approved>"
  needsRestart: "<verify-console>"
  validation:
    - "Hikari connection errors"
    - "Active DB connections"
    - "Spring Boot p95 latency"
~~~

### 10.4. Vấn đề không thể giải quyết bằng parameter

Truy vấn thiếu index, ORM N+1, long-running transactions, deadlocks, report full table scan và khóa giữ quá lâu cần **SQL/index/transaction redesign**. Nếu sửa server parameters trong lúc chuẩn bị schema migration lớn, rất khó xác định nguyên nhân các regression; hãy thay từng nhóm một và lưu baseline.

## 11. Spring Boot: reconnect an toàn sau RDS switchover

### 11.1. Những gì có thể xảy ra khi đổi cấu hình

~~~mermaid
sequenceDiagram
    participant API as Spring Boot API
    participant POOL as HikariCP
    participant DNS as RDS DNS
    participant OLD as Old RDS host
    participant NEW as New RDS host
    API->>POOL: Borrow JDBC connection
    POOL->>OLD: Transaction in progress
    Note over OLD,NEW: Configuration switchover
    OLD--xPOOL: Connection reset
    POOL->>DNS: Resolve stable RDS endpoint
    DNS-->>POOL: Updated target IP
    POOL->>NEW: New JDBC connection
    API->>POOL: Retry only safe operation
~~~

HikariCP/driver không tự retry business transaction theo cách bảo đảm an toàn. Một số transaction có thể rollback, nhưng client cũng có thể mất connection **sau khi commit thành công và trước khi nhận response**.

### 11.2. application.yml và HikariCP

~~~yaml
spring:
  datasource:
    url: "jdbc:mysql://${DB_HOST}:3306/learning?connectTimeout=5000&socketTimeout=10000"
    username: "${DB_USER}"
    password: "${DB_PASSWORD}"
    hikari:
      minimum-idle: 2
      maximum-pool-size: 10
      connection-timeout: 5000
      validation-timeout: 2000
      idle-timeout: 600000
      max-lifetime: 1700000
      keepalive-time: 120000

  jpa:
    open-in-view: false
~~~

**Đây là thông số minh họa**, chưa bật TLS bắt buộc hoặc trust-store validation. Khi triển khai thật, cấu hình MySQL Connector/J SSL mode, CA/trust store và DB credentials theo chính sách. Các đơn vị Hikari trên là **milliseconds**. `socketTimeout=10000` có thể quá thấp với report queries dài, phải chọn theo SLO và workload.

Điều kiện `keepaliveTime < maxLifetime` và DB `wait_timeout` cần nhất quán; nếu pool giữ connection lâu hơn server timeout, nó có thể phát lỗi khi cấp connection cũ.

### 11.3. Kế hoạch số connections

Giả định:

~~~text
API replicas:             12
API maximumPoolSize:      15
Worker replicas:           4
Worker maximumPoolSize:    8
Reserve admin/other:      30

Potential client connections:
  12 × 15 + 4 × 8 + 30 = 242.
~~~

Đây là **upper bound**, không phải số connections thường xuyên mở. Khi scale API từ 2 lên 12 replicas trong giờ thi, DB phải chịu connection churn và các request concurrent lớn hơn. Đừng scale API mà không theo dõi RDS max connections, CPU và query p95.

### 11.4. DNS caching

Tài liệu MySQL RDS khuyến nghị **Java DNS TTL 60 giây hoặc ngắn hơn** để ứng dụng nhận diện VIP mới sau instance switchover. `networkaddress.cache.ttl` là Java security property; tùy JDK và runtime phải cấu hình đúng `java.security` hoặc API Java Security rất sớm.

~~~text
# Ví dụ Java security properties, KHÔNG phải lệnh shell.
networkaddress.cache.ttl=60
networkaddress.cache.negative.ttl=10
~~~

Không khẳng định `-Dnetworkaddress.cache.ttl=60` chắc chắn có tác dụng, vì đây không phải system property thông thường. Tránh cache private IP hoặc cấu hình hosts tĩnh cho RDS. Kiểm thử actual driver, JVM image, DNS và connection pool trên staging.

Ví dụ kiểm tra DNS từ máy Linux/ECS **được cấp quyền trong mạng RDS** (không in mật khẩu):

~~~bash
# Thay bằng private endpoint của RDS test.
RDS_HOST="<rds-private-endpoint>"

# Quan sát DNS record trước và sau switchover.
nslookup "$RDS_HOST"

# Dành cho Linux có getent.
getent hosts "$RDS_HOST"
~~~

Kết quả DNS chỉ là một phép đo tại thời điểm chạy, **không chứng minh** mọi JDBC socket đã chuyển sang host mới. Cần đối chiếu Hikari metrics, application errors và request thử thực tế.

### 11.5. Retry đúng hoặc gây ghi trùng

Một transaction write có ba khả năng khi connection bị ngắt: chưa thực hiện; đã rollback; hoặc **đã commit nhưng client không biết**. Không retry `INSERT` ghi điểm học viên một cách mù quáng.

~~~sql
-- MySQL/RDS demo, chỉ chạy trên database test.
CREATE TABLE assignment_submission (
  submission_id BIGINT PRIMARY KEY AUTO_INCREMENT,
  idempotency_key VARCHAR(120) NOT NULL,
  student_id BIGINT NOT NULL,
  assignment_id BIGINT NOT NULL,
  object_key VARCHAR(512) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_submission_idempotency (idempotency_key)
);
~~~

API tạo idempotency key ổn định, sau lỗi có thể truy vấn key đó để xác định trạng thái. Với thao tác đọc an toàn có thể retry vài lần với exponential backoff/jitter; không retry vô hạn khi RDS đang failover.

### 11.6. Ví dụ JDBC read service

~~~java
package com.example.learning;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import java.util.List;

@Service
public class CourseCatalogService {
    private final JdbcTemplate jdbc;

    public CourseCatalogService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<String> findCourseTitles() {
        return jdbc.query(
            "SELECT title FROM course WHERE published = 1 ORDER BY id LIMIT 50",
            (rs, rowNum) -> rs.getString("title")
        );
    }
}
~~~

Ví dụ cần schema/index phù hợp và Spring JDBC dependency; **không bao gồm retry logic**. Khi thêm retry, phân biệt transient disconnect với constraint violation, lock timeout, auth failure và SQL syntax error.

## 12. Spring Boot read/write routing và consistency

### 12.1. Hai mô hình

**Mô hình A — proxy endpoint:** app dùng một JDBC URL tới RDS Database Proxy để tách queries theo quy tắc proxy; ưu điểm ít code, nhưng cần hiểu SQL/session behavior và consistency.

**Mô hình B — writer và reader datasources:** app mở hai pools và chọn datasource phù hợp theo nghiệp vụ. Ưu điểm chủ động, nhưng quản trị transaction consistency và routing phức tạp hơn.

**`@Transactional(readOnly=true)` không tự route query sang RDS read-only** nếu chưa cấu hình routing datasource/proxy. Annotation này chỉ khai báo transaction hint có ngữ nghĩa tùy ORM/driver.

### 12.2. Hai JDBC endpoints (pseudo-config)

~~~yaml
# Mẫu thiết kế, không tự khởi tạo 2 Spring DataSources.
app:
  database:
    writer:
      jdbcUrl: "jdbc:mysql://${RDS_WRITER_HOST}:3306/learning"
    reader:
      jdbcUrl: "jdbc:mysql://${RDS_READER_HOST}:3306/learning"
    maxPoolWriter: 8
    maxPoolReader: 6
~~~

~~~text
POST /api/submissions -> writerDataSource (transaction)
GET /api/catalog -> readerDataSource (chấp nhận lag)
GET /api/submissions/{id} ngay sau POST -> writerDataSource
~~~

Nếu cần read-your-writes, dùng primary hoặc consistency mode/hint được proxy hỗ trợ. Không tự routing SQL chỉ bằng tìm chuỗi `SELECT`, vì có session/transaction semantics, CTE, functions, lock hints và prepared statements.

### 12.3. Những rủi ro của replica

- Replication lag có thể làm API thấy dữ liệu cũ.
- Read-only instances cũng có giới hạn connections và CPU riêng.
- Một long-running SELECT trên replica có thể làm replication apply chậm.
- Proxy read weights không phải bảo đảm phân phối đều từng query.
- Khi replica unhealthy, proxy có thể fail back sang primary theo chế độ; primary CPU tăng.
- Với strong/global consistency mode, proxy có thể phải chờ GTID hoặc định tuyến về primary, tăng latency.
- RDS MySQL-specific `/*FORCE_MASTER*/` hint chỉ dùng khi proxy/version hỗ trợ và đã test.

## 13. Backup, PITR và rollback trước khi mở rộng database

### 13.1. Tại sao phải kiểm tra backup dù RDS nói không mất dữ liệu?

Tài liệu đổi thông số RDS cho biết dữ liệu được giữ sau thay đổi thông số được hỗ trợ, nhưng không vì vậy bỏ qua backup. Sự cố có thể đến từ **DDL khác đang chạy, dữ liệu bị ghi sai, credential bị thay, ứng dụng rollback không tương thích schema hoặc đổi cấu hình gây gián đoạn kéo dài**.

**Ba loại phục hồi khác nhau:**

| Mục tiêu | Cách thực hiện | Giới hạn |
| --- | --- | --- |
| Quay lại CPU/RAM cũ | Đặt lệnh change specification mới nếu được hỗ trợ | Có thể phải switchover, phát sinh phí |
| Quay lại parameter cũ | Chỉnh giá trị trước đổi và Apply | Có thể cần restart, không đảo ngược transaction |
| Khôi phục dữ liệu | RDS backup/PITR tới recovery point | Có thể cần instance mới, mất thay đổi sau mốc đó |

**Rollback spec không phải rollback dữ liệu**, và restore database không tự undo những side effects trong OSS, cache hay queue.

### 13.2. Data backup và log backup

Với RDS MySQL khi edition/version hỗ trợ:

- **Full/data backup** giữ một điểm dữ liệu của RDS.
- **Log backup/binlog retention** hỗ trợ phục hồi giữa các điểm backup tới thời gian nằm trong recovery window.
- **Point-in-Time Recovery (PITR)** cần chuỗi backup/log đầy đủ phù hợp engine và khoảng retention.
- **Read-only replica** không phải backup: nó có thể nhận dữ liệu bị xóa/sửa sai từ primary.
- **HA standby** giúp continuity/failover, không thay thế điểm phục hồi độc lập.

Trước thay cấu hình, xem **last successful backup, restore window và free storage**, không chỉ check một checkbox “Backup enabled”.

### 13.3. Kiểm thử restore trước production

1. Chọn RDS instance lab và recovery point hợp lệ.
2. Khởi tạo **RDS instance mới từ backup/PITR** trong VPC/region phù hợp.
3. Dùng credentials test và Security Group chỉ cho nguồn được duyệt.
4. Kiểm tra schema migrations, số rows, checksums và truy vấn đại diện.
5. Nếu RDS tham chiếu OSS, kiểm chứng object keys và thời điểm đồng bộ.
6. Đo thời gian restore và phần công việc thủ công.
7. Không trỏ production API tới instance phục hồi khi chưa có approval/cutover plan.

**RPO/RTO thực tế** phải gồm backup chain, tạo instance, apply logs, security setup, validation và cập nhật endpoint trong ứng dụng.

### 13.4. Backup và thay cấu hình đồng thời

Khi snapshot đang được tạo, một số tác vụ scale storage trên cloud disk có thể **đợi snapshot hoàn tất**. Nếu DDL dài, replication lag hoặc backup job đang hoạt động, tổng thời gian change có thể khác dự báo.

Nên bố trí:

~~~text
T-60m:  Check last successful backup, restore policy, approvals.
T-30m:  Capture performance baseline, storage/free and replica lag.
T-15m:  Freeze heavy DDL, risky batch jobs and schema migrations.
T0:     Submit approved spec change / parameter change.
T+?:    Observe task status, switchover, reconnect and DNS.
T+10m:  Check Spring Boot API, replica lag, RDS health and 5xx.
T+30m:  Review SLO/cost and decide completion/rollback strategy.
~~~

Các mốc là **cửa sổ vận hành minh họa**, không phải thời lượng Alibaba Cloud cam kết.

## 14. Bảo mật, RAM và thay cấu hình database có kiểm soát

### 14.1. Quyền thay đổi cấu hình khác quyền đọc dữ liệu

Một tài khoản CI/CD chỉ cần deploy Spring Boot không nhất thiết phải có quyền đổi RDS instance type. Một DBA được phép sửa engine parameter không nhất thiết được cấp quyền RAM AdministratorAccess.

| Danh tính | Quyền phù hợp | Không cấp mặc định |
| --- | --- | --- |
| Platform operator | Xem instance, thực hiện approved change orders | Xóa mọi instance/backup |
| DBA | Xem SQL/metrics, sửa engine parameters theo role | IAM admin toàn account |
| App deployer | Quản lý app/JDBC config trong scope | Thay RDS CPU/RAM tùy ý |
| Security auditor | Xem config changes, audit và policies | Dữ liệu PII và SQL write access |
| Budget owner | Phê duyệt spec/dung lượng/chi phí | Database superuser |
| DR operator | Restore từ backup tới environment được duyệt | Xóa/ghi đè production không approval |

Các API như `ModifyDBInstanceSpec` có thể có **tác động vận hành và hóa đơn**; nên hạn chế theo RAM resource/action/region mà sản phẩm hỗ trợ. Dùng MFA, approval, logging, alert cho những thao tác cấu hình nguy hiểm.

### 14.2. VPC, TLS và whitelist

- Dùng **RDS private endpoint** và mạng riêng VPC khi ứng dụng cùng vùng.
- Security Group/IP whitelist chỉ cho nguồn tin cậy từ SAE/ACK/ECS.
- Không mở `0.0.0.0/0` để “fix kết nối”.
- Cấu hình MySQL Connector/J TLS, CA trust và certificate hostname validation theo engine.
- Proxy endpoint có thể có chính sách và SSL behavior riêng, phải kiểm chứng.
- Không ghi fixed IP của RDS vào Java config hay DNS hosts file.

### 14.3. KMS, secrets và audit

- DB password lưu ở Secrets Manager/secret injection bảo mật, không commit Git.
- Giới hạn quyền đọc/rotation DB secret, phân biệt staging và production.
- Disk/database encryption sử dụng key lifecycle theo edition và chính sách; backup phải còn key để restore.
- Ghi lại operator, change ticket, instance ID, before/after config, task ID và timestamps.
- Không log SQL containing sensitive data hoặc JDBC URL có mật khẩu.
- Với data layer có thông tin học viên, áp dụng retention và access audit theo chính sách nội bộ.

## 15. Dự toán chi phí và lợi ích sau scale

### 15.1. Các hạng mục có thể đổi phí

| Thành phần | Cách chi phí có thể tăng |
| --- | --- |
| Primary instance | Instance type CPU/RAM/edition/product type mới |
| Storage | GiB nhiều hơn, ESSD performance level/type |
| Read-only instances | Một hoặc nhiều node đọc thêm |
| Database proxy | Proxy capacity/billing theo tính năng |
| Backup/PITR | Storage/log backup, long retention, restore drills |
| Network | Egress/cross-region, application connectivity |
| Monitoring | DAS nâng cao, SQL insight/tracing theo gói |
| Migration test | Chạy song song instance cũ/mới, dữ liệu test |

Theo **Billing rules for configuration changes** cập nhật **24/07/2026**:

- **Pay-as-you-go:** áp dụng giá cấu hình mới sau khi thay đổi có hiệu lực, theo billing method.
- **Subscription:** upgrade tạo khoản chênh lệch cho thời gian subscription còn lại; downgrade theo chính sách hoàn chênh lệch.
- Giá thực tế phụ thuộc region, engine, edition, promotion, coupon và thời gian sử dụng.

### 15.2. Bài tính giả định

~~~text
BEFORE (USD / tháng, số giả định):
  Primary RDS       350
  Read-only RDS     200
  DB proxy           50
  Backup             25
  Total             625

AFTER (USD / tháng, số giả định):
  Primary RDS       600
  Read-only RDS     200
  DB proxy           50
  Backup             35
  Total             885

Delta = 885 - 625 = 260 USD/tháng
Relative increase = 260 / 625 × 100 = 41.6%
~~~

**Đây không phải giá Alibaba Cloud hiện hành**, chỉ là bài tập FinOps. Khi nâng read-only instances theo primary, chi phí có thể cao hơn. Không dùng bảng này để tạo đơn mua thực tế.

### 15.3. Đo giá trị theo kết quả

Chi phí tăng không hẳn là thất bại nếu hệ thống giữ SLO khi số học viên tăng gấp đôi. Nên đo:

- Cost / 1.000 API requests thành công.
- Cost / 1.000 transactions ghi RDS.
- Query p95/p99 latency tại throughput thực.
- DB connections và CPU headroom khi HPA/SAE scale.
- Error budget consumed trong cửa sổ change.
- Storage headroom tại mốc 30/90 ngày và chi phí backup.
- Savings khi scale down theo giờ thấp điểm.

**Không kết luận “scale thành công” chỉ vì CPU giảm**. Một instance lớn có thể vẫn xử lý truy vấn kém và cost per transaction tăng.

## 16. Maintenance window, failover và phối hợp thay đổi

### 16.1. Một change window an toàn

1. Xác định chính xác engine/instance ID/region/edition.
2. Review change type và tác động Basic vs High-availability.
3. Snapshot current metrics/configuration và kiểm tra backup.
4. Thông báo nhóm ứng dụng, DBA, SRE và support.
5. Tạm hoãn DDL lớn, backup jobs xung đột hoặc batch load lớn nếu cần.
6. Chuẩn bị phê duyệt và kịch bản rollback/failover.
7. Chọn **Switch Within Maintenance Window** khi workflow cho phép.
8. Theo dõi task logs/metrics và ứng dụng realtime.
9. Kiểm thử web API read/write, replica delay và RDS health.
10. Ghi completion report, cost delta và các lesson learned.

### 16.2. Health checks và Hikari trong lúc switchover

- **Liveness:** không nên khiến tất cả API pods/SAE instances restart vì RDS mất kết nối trong vài giây.
- **Readiness:** thiết kế phản ánh khả năng phục vụ, tránh flapping khi failover ngắn.
- **Retry:** giới hạn số lần và exponential backoff/jitter; phân biệt đọc với ghi.
- **Pool:** connection validation, eviction of broken connections và DNS refresh.
- **Batch:** job dài có thể phải pause/checkpoint khi change.
- **Monitoring:** theo dõi 5xx/p95 trước, trong và sau thay đổi.
- **Circuit breaker:** giảm tải nếu DB tạm lỗi, nhưng không che mất sự cố thật.

### 16.3. Không thực hiện đồng thời quá nhiều thay đổi

Một lần nâng instance type + sửa `max_connections` + đổi proxy endpoint + nâng Spring Boot phiên bản lớn làm khó xác định nguyên nhân lỗi. Tách các change sets, đo baseline giữa các lần, nhất là khi có schema migration ảnh hưởng tính tương thích ngược.

### 16.4. Vì sao “endpoint không đổi” vẫn có lỗi?

Khi switchover, hostname có thể resolve tới IP mới nhưng:

- JVM DNS cache còn giữ IP cũ.
- Pool có nhiều TCP sockets cũ.
- NAT/network path có connection tracking cũ.
- Database session variables/prepared statements cần thiết lập lại.
- Một số clients reconnect quá nhanh gây connection spike.

Đo thời gian phục hồi **từ góc nhìn Spring Boot**, không chỉ thời gian instance chuyển sang trạng thái Running.

## 17. Bài thực hành A: nâng cấu hình RDS MySQL trong môi trường test

### 17.1. Mục tiêu và điều kiện

Bài lab thiết kế cho **RDS MySQL instance thử nghiệm** do người học được cấp quyền. Không thay cấu hình production, không dùng dữ liệu học viên thật.

| Thành phần | Giá trị ví dụ |
| --- | --- |
| Engine | RDS MySQL edition/instance class hỗ trợ change |
| Billing | Pay-as-you-go test với budget cap |
| Region/VPC | Region hỗ trợ, private VPC với Spring Boot lab |
| Initial specs | Một instance type nhỏ có hỗ trợ change |
| Target specs | Một instance type tăng CPU/RAM hợp lệ |
| Database | learning_lab |
| Client | Spring Boot + Hikari hoặc mysql CLI đã được cấp quyền |
| Storage | Đủ dung lượng và backup để thử, không dùng dữ liệu thật |
| Metrics | CPU, disk IOPS, connections, p95 SQL/API, 5xx |
| Safety | Backup + restore plan, quota, approval, cleanup |

### 17.2. Bước A1 — Chuẩn bị dữ liệu và SQL baseline

Chỉ chạy trên **database lab**:

~~~sql
CREATE TABLE course (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    title VARCHAR(255) NOT NULL,
    published BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_course_published_id ON course(published, id);

INSERT INTO course(title, published)
VALUES ('Spring Boot Foundations', TRUE),
       ('Alibaba Cloud Basics', TRUE),
       ('Database Operations', TRUE);

SELECT id, title FROM course
WHERE published = TRUE ORDER BY id LIMIT 20;

EXPLAIN SELECT id, title FROM course
WHERE published = TRUE ORDER BY id LIMIT 20;
~~~

SQL minh họa dữ liệu giả. Index có thể chưa cần cho 3 rows nhưng hữu ích để giảng dạy; không dùng `EXPLAIN` của một dataset nhỏ kết luận performance sẽ tốt ở production.

### 17.3. Bước A2 — Đo baseline

Trong 10–30 phút ở tải thử hợp lệ:

1. Ghi CPU/RAM/disk IOPS và memory used/free.
2. Ghi `Threads_connected`, slow SQL, query p95.
3. Ghi HTTP p95/p99 của `GET /api/courses`.
4. Ghi RDS instance spec/current cost.
5. Kiểm tra backup và khoảng PITR khả dụng.
6. Xác nhận tài khoản, region, instance ID bằng người vận hành.

### 17.4. Bước A3 — Nâng cấu hình

1. Mở **RDS Console → Instances → đúng instance test**.
2. Chọn **Change Specifications**.
3. Chọn target type tăng CPU/RAM hợp lệ, không đổi edition/storage nếu chưa cần.
4. Đọc impact/restrictions, chọn switch time nếu workflow hỗ trợ.
5. Xác nhận order sau khi review budget/phê duyệt.
6. Theo dõi task state; không submit lần nữa khi instance đang Updating/Switching.
7. Ghi start/end time, connection resets/5xx ở Spring Boot.
8. Sau Running, kiểm tra spec mới và endpoint DNS.

### 17.5. Bước A4 — Kiểm chứng sau thay

~~~text
A. Instance Running và target specification khớp order?
B. DB endpoint DNS resolve đúng, không hard-code IP?
C. Spring Boot readiness và GET /api/courses thành công?
D. Một INSERT test với idempotency key hoạt động?
E. Connection pool loại bỏ sockets cũ?
F. Replica lag (nếu có) trong giới hạn?
G. p95/p99 ở cùng tải so sánh với baseline?
H. CPU/RAM/IOPS có headroom và không có lỗi mới?
I. Chi phí sau change trong budget?
~~~

Nếu mục tiêu không đạt, không tự hạ cấu hình ngay lập tức: điều tra SQL, pool và metrics; đánh giá rollback order mới có gây thêm ngắt kết nối hay không.

## 18. Bài thực hành B: thêm read-only instance và kiểm tra read-after-write

### 18.1. Bối cảnh

Lớp học có API truy vấn danh mục khóa học và API nộp bài. Khi nhiều học viên cùng truy cập danh mục, `SELECT` có thể chiếm phần lớn tài nguyên primary RDS. Bài lab minh họa việc **thêm read-only instance** và chuyển truy vấn đọc có thể chịu lag sang replica hoặc database proxy.

**Điều kiện:** chỉ dùng RDS MySQL test, edition/version hỗ trợ read-only instances và proxy. Phải có ngân sách, quyền RAM và VPC/private endpoint phù hợp. Không kết nối tới dữ liệu thực của học viên.

### 18.2. Bước B1 — Baseline primary

1. Đo read QPS, write TPS, slow SQL và CPU primary.
2. Lấy query plan cho `SELECT course ...`, xác nhận index đã hợp lý.
3. Ghi tỉ lệ đọc/ghi và mục tiêu giảm tải primary.
4. Xác nhận app đang dùng **writer endpoint**, không có hard-coded IP.
5. Ghi JDBC pool sizes và số ứng dụng/worker instances.
6. Kiểm tra backup/PITR, RDS instance health.

### 18.3. Bước B2 — Tạo read-only instance

1. Vào RDS Console → instance MySQL test.
2. Trong mục **Read-only Instances**, chọn tạo instance phù hợp với primary.
3. Chọn cấu hình storage, instance type, zone và network đúng hỗ trợ.
4. Tạo instance sau khi duyệt giá/chi phí.
5. Đợi synchronization hoạt động, xem replication delay metric.
6. Kiểm tra account/permission và endpoint đọc.
7. Chạy một số SELECT không ảnh hưởng dữ liệu trên replica.
8. Không chuyển traffic trước khi initial sync/health được xác minh.

**Phải phân biệt:** instance read-only không phải standby HA. Nó có chức năng phân tải và chịu **replication lag**.

### 18.4. Bước B3 — Cấu hình database proxy

Nếu edition/engine version đủ điều kiện:

1. Bật **Database Proxy**.
2. Thiết lập endpoint loại Read/Write, chọn read-only instances.
3. Cấu hình read weights hoặc system-assigned weights.
4. Đặt consistency mode theo nhu cầu nghiệp vụ; kiểm tra session consistency có được hỗ trợ không.
5. Đổi JDBC URL staging từ primary endpoint sang proxy endpoint.
6. Khởi động/redeploy app test sau config change theo quy trình.
7. Ghi QPS phân phối giữa primary/replica và replication lag.
8. Test failover của read-only instance **chỉ bằng phương pháp được phép**, không xóa dữ liệu hoặc cố tình phá primary.

### 18.5. Bước B4 — Test nhất quán nghiệp vụ

~~~sql
-- Chỉ chạy trên RDS lab schema.
CREATE TABLE student_score (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  student_id BIGINT NOT NULL,
  assignment_id BIGINT NOT NULL,
  score INT NOT NULL,
  UNIQUE KEY uk_student_assignment(student_id, assignment_id)
);

INSERT INTO student_score(student_id, assignment_id, score)
VALUES (42, 101, 95);

SELECT score FROM student_score
WHERE student_id = 42 AND assignment_id = 101;
~~~

Thực hiện **đọc ngay sau khi ghi** qua writer endpoint và qua replica/proxy trong cửa sổ test. Nếu đôi khi replica chưa thấy điểm 95, đó là dấu hiệu cần xử lý **read-after-write**; không phải nhất thiết lỗi replication nếu lag nằm trong SLA được thiết kế.

Lặp lại với writer-only read path hoặc consistency mode được proxy hỗ trợ; đo latency penalty và primary CPU.

### 18.6. Bước B5 — So sánh kết quả

| Phép đo | Trước khi thêm replica | Sau khi thêm replica | Kỳ vọng cần xác minh |
| --- | --- | --- | --- |
| Primary CPU | Đo thực tế | Đo thực tế | Giảm nếu read-heavy bottleneck |
| Primary write latency p95 | Đo thực tế | Đo thực tế | Không suy giảm |
| Reader CPU/QPS | Không có | Đo thực tế | Xác nhận thực sự nhận đọc |
| Replication lag | Không có | Đo thực tế | Trong SLA đã xác định |
| JDBC/Proxy errors | Đo thực tế | Đo thực tế | Không tăng bất thường |
| Read-after-write correctness | Đúng trên writer | Phải có phương án strong reads | Không trả điểm cũ khi nghiệp vụ không cho phép |
| Cost/1.000 API queries | Tính thử | Tính lại | Phân tích lợi ích và phí replica/proxy |

**Không tự điền số benchmark** nếu chưa chạy lab. Mỗi phép đo phải có timestamp, version, request rate và data distribution để so sánh công bằng.

## 19. Bài thực hành C: sửa parameter và kiểm tra connection pool

### 19.1. Mục tiêu

Minh họa rằng **thay một database parameter có thể tác động tới JDBC sessions**, ngay cả khi không đổi CPU/RAM. Dùng instance test và một parameter được console cho phép sửa, không chọn ngẫu nhiên tham số có nguy cơ restart production.

### 19.2. Quy trình

1. Ghi current RDS `wait_timeout`, Hikari `maxLifetime` và `idleTimeout`.
2. Kiểm tra **Editable Parameters**, valid range và Force Restart.
3. Chọn target value được DBA duyệt cho lab.
4. Apply Changes và theo dõi RDS task status.
5. Nếu tham số chỉ áp dụng cho sessions mới, tạo connections mới bằng app lab.
6. Gửi request đều đặn, theo dõi connection validation errors.
7. Thay Hikari settings khi có căn cứ, không tăng pool vô hạn.
8. Khôi phục parameter cũ theo change record và kiểm tra lại.

### 19.3. Kịch bản kiểm thử tiêu cực

| Tình huống | Kỳ vọng |
| --- | --- |
| Parameter ngoài valid range | Console/API từ chối; không force |
| Không bấm Apply Changes | Running value chưa đổi |
| Force Restart required | Có maintenance impact, không tự xử lý production |
| Idle DB session hết hạn | Pool tạo connection mới, không liên tục trả lỗi cũ |
| Hikari maximumPoolSize quá lớn | DB connection count/lock contention tăng |
| DNS trỏ IP mới sau RDS switch | Driver/pool reconnect qua endpoint |
| Một transaction write mất response | API không blind retry tạo duplicate |
| Read replica lag sau DDL lớn | Chuyển critical reads về primary hoặc dùng consistency mode |

**Mục tiêu học là kỹ năng phân biệt nguyên nhân**, không phải tạo lỗi bằng cách ngắt máy chủ production.

## 20. Xử lý sự cố khi scale RDS

### 20.1. Ma trận lỗi

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra đầu tiên |
| --- | --- | --- |
| Không thấy Change Specifications | Instance không Running, unpaid order, legacy/unsupported type | RDS status, billing, edition |
| `OperationDenied.DBInstanceStatus` | Đang có operation/migration/switchover | Task List, Running status |
| Change order không cancel được | Giới hạn quy trình order | Approval trước submit, support path |
| Application lỗi ngay khi switchover | JDBC sockets cũ, DNS cache, transaction rollback | Hikari metrics, JVM DNS, driver version |
| JDBC Communications link failure | Connection reset/host switch/network | RDS task, TCP/DNS, reconnect |
| `Too many connections` | Tổng pools của API/jobs > DB limit | Connection metrics, pool sizes |
| CPU vẫn cao sau upgrade | Truy vấn kém, full scan, lock/wait | Slow SQL, EXPLAIN, p95 |
| Disk expansion chưa thực hiện | Snapshot đang chạy hoặc storage/type restriction | Snapshot jobs, Task List |
| Storage scale-in không có | Disk type/edition không hỗ trợ | Configuration limitations |
| Database vẫn gần đầy | Binlogs/temporary files/index growth | Storage usage categories, cleanup plan |
| RDS read-only lag cao | Long transaction, DDL, write burst, read replica I/O | Replica delay, binlog apply, slow SQL |
| Read-after-write trả dữ liệu cũ | Proxy gửi SELECT tới replica đang lag | Strong reads/writer routing |
| Proxy không bật được | Basic Edition hoặc minor version không đủ | Proxy prerequisites |
| App throughput không tăng khi thêm replica | Workload write-heavy hoặc app vẫn dùng writer URL | Query routing, per-node QPS |
| Parameter sửa nhưng không hiệu lực | Chưa Apply hoặc chỉ áp dụng new connections | Edit history, restart requirement |
| Parameter đổi gây restart | Force Restart flag bị bỏ qua | Change window/console |
| Billing tăng bất ngờ | Spec mới, read-only, proxy, storage auto expansion | Billing itemization |
| PolarDB storage scale-in bị từ chối | Billing/serverless/storage mode không hỗ trợ | PolarDB-specific docs |
| Restore backup thiếu dữ liệu | PITR logs/retention hoặc wrong recovery point | Backup chain, restore window |
| RDS IP whitelist không hợp lệ | Caller VPC/SG/source IP khác kỳ vọng | Network route, security, actual source |

### 20.2. Runbook theo tầng

~~~mermaid
flowchart TD
    START["RDS hoặc Spring Boot báo lỗi"] --> STATUS{"RDS Running / đang Switching?"}
    STATUS -->|"Đang switching"| WAIT["Task list + maintenance window + app reconnect"]
    STATUS -->|"Running"| NET{"JDBC TCP/DNS thông?"}
    NET -->|"Không"| ROUTE["Endpoint hostname, DNS TTL, VPC, SG, whitelist"]
    NET -->|"Có"| AUTH{"DB login thành công?"}
    AUTH -->|"Không"| SECRET["DB account/credential/TLS/privileges"]
    AUTH -->|"Có"| PERF{"SQL chậm hay replica lag?"}
    PERF -->|"SQL chậm"| SQL["Slow queries, EXPLAIN, CPU/IOPS/locks"]
    PERF -->|"Replica lag"| REP["Replication delay/consistency/routing"]
    SQL --> CHANGE["Tối ưu + scale phù hợp"]
    REP --> CHANGE
~~~

Đừng sửa RAM permissions khi ứng dụng đang có lỗi SQL lock; đừng scale instance chỉ vì Spring Boot không resolve hostname. Phân loại lỗi **mạng → xác thực → kết nối → SQL/replication** theo evidence.

### 20.3. Thu thập chứng cứ để mở support case

Ghi:

- Region/instance ID, engine/edition, storage type, subscription mode.
- Change task ID, start/end times và trạng thái.
- Logs RDS (không lộ secrets), CloudMonitor/DAS screenshots hoặc metrics.
- App logs và trace IDs quanh switchover.
- SQL error codes, Hikari connection pool metrics.
- DNS resolved endpoint, network path, driver/JDK versions.
- Replica lag trước/sau, storage free và disk IOPS.
- Business impact: 5xx rate, peak p95, failed transactions, RPO/RTO.

Không gửi full JDBC password, raw production data hay private tokens vào ticket chưa được bảo vệ.

## 21. Các sai lầm thường gặp

**“CPU 90% thì chỉ cần nâng vCPU.”** Không luôn đúng: full table scan, N+1 queries hoặc lock contention có thể vẫn tồn tại.

**“Tăng instance type là đổi endpoint.”** Với workflow change specifications RDS MySQL/PostgreSQL, endpoint thường giữ nguyên nhưng resolved IP có thể đổi.

**“RDS scale không làm mất kết nối vì là managed.”** Sai: switchover và restart vẫn có thể gây transient disconnection.

**“Storage tăng luôn không gián đoạn.”** Phụ thuộc storage type: standard SSD MySQL có thể transient; ESSD expansion có điều kiện khác.

**“Giảm storage xuống cỡ cũ là việc dễ dàng.”** Không; scale-in bị giới hạn theo disk type/edition và có thể gây downtime.

**“READ replica là backup.”** Sai. Dữ liệu xóa/ghi sai có thể được replicate. Cần RDS backup/PITR độc lập.

**“Thêm read replica tăng write throughput.”** Không. INSERT/UPDATE/DELETE vẫn ghi trên primary.

**“Replica luôn trả dữ liệu mới nhất.”** Không, do asynchronous replication lag; cần writer/consistency routing cho read-after-write.

**“Bật database proxy thì mọi SELECT luôn nhanh hơn.”** Không; có network/proxy overhead, read weights và consistency modes.

**“`@Transactional(readOnly=true)` tự route Spring query tới replica.”** Không khi chưa cấu hình routing/proxy.

**“SET GLOBAL như MySQL tự quản lý là cách sửa RDS parameter.”** RDS MySQL chỉ cho phép parameters được console/API hỗ trợ.

**“Hạ quota max_connections chữa được lỗi Too many connections.”** Cần tính pools, concurrency, RAM, proxy và queries; tùy tình huống không phải tăng/hạ một số cố định.

**“DNS hostname giống trước nên client không cần reconnect.”** Connection cũ có thể bị ngắt, VIP/IP có thể đổi.

**“Retry mọi transaction lỗi là an toàn.”** Sai, commit có thể đã thành công trước khi client mất response.

**“Auto performance scaling không làm phát sinh downtime/chi phí.”** Không, có điều kiện switchover và billable instance spec.

**“DAS prediction là auto scale đã chạy.”** Không, prediction-based advisory feature chỉ gợi ý theo tài liệu 2026.

**“Sao lưu MySQL cùng ứng dụng Spring Boot JAR là đủ.”** Không. Database backup/PITR là workflow riêng.

**“Nâng primary tự nâng read-only nodes.”** Không; có những engine/edition yêu cầu thay read-only instances riêng, đúng trình tự.

**“PolarDB và RDS MySQL luôn dùng cùng bảng giới hạn.”** Không, architecture/billing/auto scaling/storage model khác nhau.

## 22. Checklist production và câu hỏi ôn tập

### 22.1. Checklist trước khi đổi database

- [ ] Xác nhận đúng Alibaba Cloud account, region, RDS/PolarDB instance ID và environment.
- [ ] Ghi engine, major/minor version, edition, disk/storage type, billing method.
- [ ] Đã xác định bottleneck qua CPU, memory, IOPS, storage, connections, locks và slow SQL.
- [ ] Có baseline SQL/API p95/p99, 5xx, RDS QPS, replication lag và billing.
- [ ] Đã tối ưu index/query/pool có tác động rõ trước khi mua thêm compute.
- [ ] Target spec nằm trong bảng hỗ trợ và có headroom cho peak/growth.
- [ ] Có bản backup thành công, PITR window và restore drill gần đây.
- [ ] Đã đánh giá impact Basic vs HA/Cluster, local disk vs standard SSD vs ESSD.
- [ ] Đã sắp xếp read-only instances đúng storage/instance upgrade order theo engine.
- [ ] Có maintenance window, approval và cảnh báo cho switchover.
- [ ] Không submit change order khi đang có task xung đột.
- [ ] Application dùng RDS hostname, không hard-code IP; JVM DNS TTL phù hợp.
- [ ] HikariCP và driver tự loại bỏ sockets lỗi; pool không vượt DB connection budget.
- [ ] Write APIs có idempotency key và không retry mù khi commit uncertain.
- [ ] Read/write proxy hoặc routing được kiểm thử với read-after-write.
- [ ] Database parameters chỉ sửa qua console/API hỗ trợ và có record before/after.
- [ ] Auto scaling, auto storage expansion có max caps, alerts và budget.
- [ ] RAM/database accounts, VPC/SG/whitelist và TLS vẫn theo least privilege.
- [ ] Chi phí instance, replicas, proxy, backup, storage sau đổi được dự toán.
- [ ] Có runbook dừng/rollback, chủ sở hữu và acceptance criteria.
- [ ] Sau change, xác minh RDS Running, application healthy, business tests và SLO.
- [ ] Có tài liệu kết quả và cập nhật threshold/forecast cho lần mở rộng sau.

### 22.2. Câu hỏi tự đánh giá

1. Khi API chậm, vì sao chưa nên nâng CPU ngay?
2. Phân biệt vertical scaling, storage expansion và read scaling.
3. Tại sao storage GiB lớn hơn không bảo đảm IOPS đủ cao?
4. Basic Edition có điểm yếu gì khi change configurations?
5. Instance ID/hostname và IP của RDS thay đổi thế nào khi switchover?
6. Vì sao nên giảm Java DNS cache TTL khi RDS đổi VIP?
7. Storage expansion trên standard SSD và ESSD có thể khác nhau thế nào?
8. Khi nào storage scale-in bị từ chối?
9. Tại sao thêm read-only instance không tăng write throughput?
10. Read-only node khác HA standby như thế nào?
11. Vì sao read-after-write có thể trả dữ liệu cũ trên replica?
12. RDS Database Proxy giúp gì và yêu cầu edition nào với MySQL?
13. Vì sao `@Transactional(readOnly=true)` không tự quyết định JDBC endpoint?
14. DAS auto performance scaling và prediction advisory khác nhau thế nào?
15. Tại sao auto storage expansion vẫn cần alerts và cost cap?
16. Engine parameters khác instance specifications như thế nào?
17. Vì sao RDS MySQL không cho sửa mọi parameter bằng `SET GLOBAL`?
18. Thay parameter dynamic có thể vẫn cần reconnect vì sao?
19. Vì sao tăng max_connections có thể làm DB tệ hơn?
20. RDS switchover gây rủi ro nào cho một POST nộp bài?
21. Retry với idempotency key giúp gì?
22. Vì sao PITR không giống read replica và standby?
23. Rollback spec có rollback giao dịch dữ liệu không?
24. Chi phí thêm read-only node/proxy có thể làm thay đổi cost per query như thế nào?
25. Vì sao không copy nguyên quy tắc scale MySQL sang PolarDB/PostgreSQL?

**Gợi ý:** (1) Query/index/IOPS/lock/network có thể là bottleneck. (2) Tăng năng lực node, tăng GiB/disk, thêm nơi xử lý SELECT. (3) Storage performance level có giới hạn riêng. (4) Thiếu standby, outage dài hơn. (5) Hostname/ID thường không đổi, resolved IP có thể đổi. (6) JVM kịp thấy IP mới. (7) Standard SSD có thể transient; ESSD expand thường không theo tài liệu MySQL. (8) Disk type/edition và used space không phù hợp. (9) Primary vẫn là writer. (10) Replica phục vụ reads; standby phục vụ HA. (11) Async replication lag. (12) Read/write splitting/pooling, RDS MySQL HA/Cluster đủ version. (13) Cần routing datasource/proxy. (14) Auto thực thi, prediction gợi ý. (15) Dữ liệu runaway có thể gây phí. (16) CPU/RAM/storage khác engine tuning. (17) Managed RDS giới hạn những parameters expose. (18) Session cũ giữ giá trị cũ. (19) RAM/concurrency contention. (20) Commit uncertain, duplicate write. (21) Chống tác dụng lặp. (22) Recovery point độc lập. (23) Không. (24) Tăng phí và giảm latency có thể bù nhau; cần đo. (25) Các engine có giới hạn và kiến trúc khác.

## 23. Tài liệu Alibaba Cloud chính thức tham khảo

Tài liệu và khả năng thay đổi theo region, engine version, instance edition, storage type và thời điểm. Các nguồn tham khảo dưới đây được đối chiếu theo tài liệu năm **2026**:

- [RDS: How to scale an RDS instance](https://www.alibabacloud.com/help/en/rds/support/how-do-i-scale-an-apsaradb-rds-instance) — manual scaling, performance auto scaling, automatic storage expansion; cập nhật 25/08/2026.
- [RDS MySQL: Change configuration](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/change-the-specifications-of-an-apsaradb-rds-for-mysql-instance) — change order, CPU/RAM/storage/edition, impact và endpoint; cập nhật 18/08/2026.
- [RDS MySQL: Configuration items](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configuration-items-for-an-apsaradb-rds-for-mysql-instance) — loại thay đổi và restrictions; cập nhật 28/03/2026.
- [RDS PostgreSQL: Change instance specifications](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/change-the-specifications-of-an-apsaradb-rds-for-postgresql-instance) — tác động, read-only ordering, edition/storage; cập nhật 10/10/2026.
- [RDS MySQL: Modify instance parameters](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/modify-the-parameters-of-an-apsaradb-rds-for-mysql-instance) — parameter edit/apply/restart; cập nhật 07/08/2026.
- [RDS MySQL: Configure automatic performance scaling](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/enable-the-automatic-scale-up-feature-for-an-apsaradb-rds-for-mysql-instance) — DAS observation/CPU trigger/scale-down; cập nhật 21/08/2026.
- [RDS MySQL: Automatic storage expansion](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-automatic-storage-expansion-for-an-apsaradb-rds-for-mysql-instance) — eligibility, cloud disk, không restart; cập nhật 09/10/2026.
- [RDS MySQL: Prediction-based scaling](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-prediction-based-auto-scaling-feature-for-an-apsaradb-rds-for-mysql-instance) — advisory không tự mở rộng; cập nhật 08/10/2026.
- [RDS MySQL: Create read-only instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/create-a-read-only-apsaradb-rds-for-mysql-instance) — replica creation, lag và prerequisites.
- [RDS MySQL: Use read/write splitting](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-read-writing-splitting) — read replica và database proxy; cập nhật 31/08/2026.
- [RDS MySQL: Enable database proxy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/enable-and-configure-the-dedicated-proxy-feature-for-an-apsaradb-rds-for-mysql-instance) — HA/Cluster prerequisite, proxy pooling/SSL; cập nhật 09/10/2026.
- [RDS MySQL: Configure consistency levels](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-consistency-levels) — GTID and session/global consistency.
- [RDS MySQL: Database proxy FAQ](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/faq-about-database-proxies) — proxy DNS, FORCE_MASTER, replication lag.
- [RDS MySQL: Billing rules for configuration changes](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/specification-changes) — pay-as-you-go và subscription upgrade/downgrade; cập nhật 24/07/2026.
- [PolarDB MySQL: Elastic auto scaling](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/automatic-configuration-changes-auto-scaling) — điều kiện MySQL 5.6, cluster node scaling và Serverless; cập nhật 10/10/2026.
- [PolarDB MySQL: Manually scale storage capacity](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/manually-scale-up-the-storage-capacity-of-a-cluster-1) — storage billing/model restrictions; cập nhật 17/04/2026.
- [Spring Boot: Data access and JDBC configuration](https://docs.spring.io/spring-boot/reference/data/sql.html) — DataSource, Hikari và JDBC.
- [HikariCP configuration README](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby) — connection timeout, maxLifetime và keepalive.

**Kết luận:** **Mở rộng tài nguyên và thay đổi cấu hình database** trên Alibaba Cloud phải xuất phát từ **metrics và truy vấn thực**, không từ cảm giác thiếu CPU. Với RDS, tăng CPU/RAM, mở rộng disk, thêm read-only instances, bật DAS auto scaling và chỉnh engine parameters đều có điều kiện riêng, rủi ro switchover/replication lag và tác động billing khác nhau. Thiết kế an toàn phải chuẩn bị **backup/PITR, maintenance window, RAM/VPC, Java DNS refresh, connection pools, idempotency và phép đo SLO/cost sau change**. Làm đúng các bước này giúp ứng dụng Spring Boot trên ECS, ACK hoặc SAE mở rộng ổn định mà vẫn kiểm soát được dữ liệu, tính sẵn sàng và chi phí trên Alibaba Cloud.
