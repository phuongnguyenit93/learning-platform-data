# OceanBase và các bài toán dữ liệu quan hệ phân tán trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Trong chương **Cơ sở dữ liệu quan hệ** thuộc module **CLOUD_PROVIDERS_ALIBABA**, người học đã có bối cảnh ứng dụng chạy trên ECS, ACK hoặc serverless, kết nối qua VPC, lưu file trên OSS, dùng RAM và các công cụ giám sát để xây dựng dịch vụ an toàn và có khả năng mở rộng. Khi dữ liệu quan hệ tăng từ vài bảng nhỏ lên hàng tỷ dòng, số lượng giao dịch lớn và yêu cầu khôi phục sau sự cố ngày càng cao, câu hỏi không còn chỉ là “tăng CPU/RAM cho một MySQL instance” mà là **phân phối dữ liệu và giao dịch mà vẫn bảo vệ tính nhất quán**.

**OceanBase Database** là hệ quản trị cơ sở dữ liệu quan hệ phân tán theo kiến trúc **shared-nothing**, hỗ trợ SQL, giao dịch ACID, phân vùng dữ liệu, nhiều bản sao và đa tenant. OceanBase có chế độ tương thích **MySQL** hoặc **Oracle** theo tenant/edition và phiên bản. Nó hữu ích khi cần mở rộng theo chiều ngang, tính sẵn sàng cao và khối lượng OLTP lớn; nhưng không có nghĩa cứ chuyển sang OceanBase là mọi truy vấn tự nhanh hơn hoặc giảm chi phí.

Bài này trực tiếp giải quyết đề tài **“OceanBase và các bài toán dữ liệu quan hệ phân tán”**, gồm:

1. Nhận biết OceanBase Database, OceanBase Cloud và trạng thái kênh dịch vụ trên Alibaba Cloud.
2. Hiểu **OBServer, zone, cluster, tenant, resource unit, partition, tablet, log stream, leader/follower, ODP**.
3. Phân tích cơ chế replication, Paxos quorum, failover và giới hạn của tính sẵn sàng.
4. Thiết kế partition key, local/global index, transaction locality và SQL access patterns.
5. Phân biệt distributed transactions, MVCC, isolation level và tính nhất quán xuyên node.
6. So sánh OceanBase với MySQL/RDS/PolarDB và sharding ở ứng dụng.
7. Chọn tình huống thương mại điện tử, thanh toán, SaaS đa tenant hoặc HTAP phù hợp.
8. Kết nối ứng dụng Java/Spring Boot tới tenant, dùng VPC, authentication và connection pool an toàn.
9. Đánh giá mở rộng, hotspot, benchmark, giám sát, backup/PITR, migration và chi phí.
10. Thiết kế bài thực hành có SQL, đánh giá truy vấn, mô phỏng lỗi và kế hoạch rollback.

**Nguyên tắc:** OceanBase là công nghệ có nhiều bản phát hành. Các ví dụ SQL trong bài dành cho **MySQL-compatible tenant**, không phải Oracle mode; tên view, cú pháp index/partition và tính năng cụ thể phải kiểm tra theo phiên bản thực tế. Các số liệu IOPS, QPS, latencies, RPO/RTO, replicas và chi phí trong ví dụ học tập **không phải SLA hoặc quota của một SKU Alibaba Cloud cụ thể**.

## 2. Lưu ý năm 2026: kênh cung cấp OceanBase trên Alibaba Cloud đã thay đổi

Cần phân biệt:

- **OceanBase Database**: phần mềm và kiến trúc database phân tán do OceanBase phát triển.
- **OceanBase Cloud**: dịch vụ quản lý database cloud của OceanBase.
- **ApsaraDB for OceanBase**: tên dịch vụ được bán qua kênh database sản phẩm cũ của Alibaba Cloud; nhiều trang Help Center hiện gắn nhãn **Deprecated**.
- **Alibaba Cloud Marketplace**: kênh mà OceanBase Cloud được chuyển sang theo thông báo chính thức.

Theo thông báo **Service Update: ApsaraDB for OceanBase Moving to Alibaba Cloud Marketplace** ngày **30/12/2024**, lộ trình gồm:

| Mốc | Ý nghĩa theo thông báo |
| --- | --- |
| 01/10/2024 | Hai bên thống nhất định vị OceanBase Cloud thành sản phẩm Marketplace |
| 31/12/2024 | Bắt đầu public beta trên Marketplace |
| 30/03/2025 | Dự kiến chính thức đưa OceanBase Cloud lên Marketplace |
| Từ 01/04/2025 | Khách hàng mới không còn mua ApsaraDB for OceanBase qua cổng database sản phẩm cũ |
| Từ 01/01/2026 | Khách hàng hiện hữu không còn mua instance mới qua cổng cũ |
| Từ 01/01/2027 | Theo kế hoạch, ngừng gia hạn subscription và cập nhật version qua kênh cũ |
| 01/07/2027 | Theo kế hoạch, ngừng hoàn toàn dịch vụ ApsaraDB for OceanBase ở cổng cũ, gồm Console/support/ticket |

**Tại thời điểm biên soạn 29/11/2026**, không được hướng dẫn người học mặc định mua instance mới tại cổng ApsaraDB for OceanBase cũ. Khi muốn sử dụng dịch vụ quản lý, cần kiểm tra **OceanBase Cloud trên Alibaba Cloud Marketplace**, điều khoản nhà cung cấp, region, VPC connectivity, backup, SLA, giá và hỗ trợ thực tế. Một tài khoản đang sử dụng ApsaraDB for OceanBase cũ còn cần xem **kế hoạch chuyển kênh** trước các mốc năm 2027.

Nguồn chính thức: https://www.alibabacloud.com/en/notice/service_update_apsaradb_for_oceanbase_moving_to_alibaba_cloud_marketplace_435

**Phân biệt vòng đời:** Nhãn Deprecated của **kênh ApsaraDB for OceanBase cũ** không có nghĩa **công nghệ OceanBase Database đã ngừng phát triển**. Bài tiếp tục dạy kiến trúc và kỹ thuật dữ liệu OceanBase; phần mua dịch vụ/Console chỉ đưa ra quy trình xác minh thay vì hướng dẫn thao tác theo giao diện có thể không còn áp dụng.

## 3. Khi nào cơ sở dữ liệu quan hệ tập trung gặp giới hạn?

Một MySQL instance có thể đáp ứng rất nhiều workload. Trước khi chọn phân tán, phải chứng minh nút cổ chai hiện tại.

| Vấn đề | Có thể xử lý trước bằng MySQL/RDS? | Khi nào cân nhắc OceanBase? |
| --- | --- | --- |
| CPU cao do SQL thiếu index | Tối ưu query/index và caching | Chỉ khi đã tối ưu mà tải còn vượt năng lực |
| Storage tăng liên tục | Tăng dung lượng, archive, partition | Dữ liệu/throughput cần phân bố trên nhiều node |
| Nhiều giao dịch OLTP đồng thời | Connection pool, schema, scale-up, read replicas | Tải ghi và dữ liệu vượt mô hình một writer |
| Một bảng vài tỷ dòng | Partitioning, lifecycle hoặc archive | Muốn SQL trên dữ liệu phân tán với quản trị tập trung |
| HA khi máy chủ lỗi | Managed primary/standby và backup | Cần multi-zone quorum/scale-out nhất quán theo yêu cầu |
| SaaS nhiều khách hàng | Database/schema per tenant hoặc row-level tenancy | Nhiều tenant cần isolation + shared cluster resources |
| Truy vấn nghiệp vụ và tổng hợp | Read replica, ETL/warehouse | Cần HTAP trong giới hạn sản phẩm và workload cụ thể |
| Đọc từ nhiều region | Read replicas/CDN/cache | Khi thiết kế dữ liệu và tính nhất quán phân tán phù hợp |

**Điểm phân biệt:** Thêm read replica của một database tập trung giúp tăng **đọc**, nhưng không mặc nhiên tăng năng lực **ghi độc lập** vào cùng một bảng. OceanBase dùng phân vùng, phân phối dữ liệu và xử lý giao dịch xuyên node để hỗ trợ mở rộng theo chiều ngang. Tuy nhiên, nếu mọi giao dịch tranh chấp **cùng một row**, thêm node cũng không triệt tiêu hot-row contention.

### 3.1. Các giả định cần kiểm chứng

- Tỷ lệ đọc/ghi, TPS, p95/p99 latency, kích thước working set, độ lớn table/index.
- Có bao nhiêu truy vấn join/transaction thường xuyên qua nhiều shard?
- Các truy vấn có partition key rõ không?
- Tính nhất quán khi đọc/ghi cần strong consistency hay chấp nhận stale?
- Thời gian phục hồi và mất dữ liệu tối đa theo RTO/RPO mục tiêu?
- Team có năng lực vận hành distributed SQL, backup, migration và incident response?
- Chi phí tài nguyên tối thiểu của cluster/quorum có tương xứng giá trị?

Không dùng từ “phân tán” như một mục tiêu tự thân. Đo SLO/chi phí và so với các lựa chọn đơn giản hơn.

## 4. Kiến trúc tổng quan: shared-nothing OceanBase cluster

Một OceanBase cluster gồm nhiều **OBServer** chạy tiến trình **observer**, thường tổ chức thành **zones**. Mỗi server có CPU, RAM, đĩa local và thành phần SQL/transaction/storage. Dữ liệu được phân tán thành partitions/tablets và nhân bản dựa trên chính sách replication; **OceanBase Database Proxy (ODP/OBProxy)** giúp client tìm node phù hợp.

~~~mermaid
flowchart TD
    APP["Spring Boot / ECS / ACK workload"] --> ODP["OceanBase Database Proxy - ODP"]
    ODP --> A1
    ODP --> B1
    ODP --> C1
    subgraph ZONE_A["Zone A"]
      A1["OBServer A1 - SQL + transaction + storage"]
      A2["OBServer A2"]
    end
    subgraph ZONE_B["Zone B"]
      B1["OBServer B1"]
      B2["OBServer B2"]
    end
    subgraph ZONE_C["Zone C"]
      C1["OBServer C1"]
      C2["OBServer C2"]
    end
    A1 <-. "Log/replica consensus" .-> B1
    B1 <-. "Log/replica consensus" .-> C1
~~~

Sơ đồ là một **mô hình logic**, không phải cam kết mỗi loại managed instance có sáu node. Một cluster thực tế có thể có số zone/node, replica types và locality khác nhau tùy cấu hình/edition.

### 4.1. OBServer

Mỗi OBServer:
- Chạy SQL execution, transaction và storage engine.
- Chứa dữ liệu của các tablets/partitions được gán.
- Giữ logs và các trạng thái replicas của log streams.
- Có thể phục vụ reads/writes tùy vai trò leader, loại replica và mức consistency.
- Tham gia cân bằng tải, election và failover.

**Shared-nothing** nghĩa là mỗi node có tài nguyên cục bộ độc lập; không phải toàn bộ nodes cùng chia sẻ một cloud disk. Điều này cho phép mở rộng bằng phân phối dữ liệu và bổ sung nodes, nhưng network RPC, replication và rebalance là chi phí thật.

### 4.2. Zone

**Zone** là đơn vị logic phục vụ fault isolation và bố trí replicas. Nó có thể tương ứng AZ/datacenter/rack tùy mô hình triển khai, không nên đồng nhất mọi zone với Alibaba Cloud AZ trong mọi edition.

Một cách bố trí ba zones:
- Zone A: bản sao leader của một số log streams.
- Zone B: followers của các log streams đó và leaders của streams khác.
- Zone C: followers hoặc leaders khác.
- Hệ thống cân bằng vị trí leadership theo policies/resource placement.

Nói “Zone A là primary cho mọi dữ liệu” có thể sai nếu tenant/primary_zone hoặc layout phân tán đặt leadership trên nhiều zones.

### 4.3. High-level request lifecycle

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant P as ODP
    participant S as OBServer / SQL coordinator
    participant L as Log stream leader
    participant F as Quorum replicas
    A->>P: SQL theo MySQL protocol
    P->>S: Route tới coordinator phù hợp
    S->>L: Thao tác đọc/ghi cho tablet liên quan
    L->>F: Ghi/persist transaction logs theo consensus
    F-->>L: Majority acknowledgements
    L-->>S: Kết quả theo transaction semantics
    S-->>P: SQL response
    P-->>A: Result/Commit hoặc error
~~~

**Đây là hình khái niệm:** một SQL read không nhất thiết đi qua mọi bước log replication, và một distributed transaction có thể sử dụng nhiều participants/2PC. Chi tiết phụ thuộc operation, isolation và version.

## 5. Multi-tenancy: tenant, resource unit và resource pool

**Tenant** là một database instance logic trong cluster OceanBase. Mỗi tenant có:
- Không gian databases/users/objects và permission boundary của tenant.
- CPU, memory, I/O và tài nguyên được cấp phát theo policy.
- Tài nguyên phân bố lên một tập resource units/nodes.
- Chế độ SQL compatibility được chọn khi tạo tenant.

OceanBase dùng resource units (còn gọi **UNIT**) đại diện một phần CPU/RAM/tài nguyên trên một node, và **resource pool** đại diện nhóm units cấp cho tenant. Tùy version, các thông số CPU/min/max, memory, IOPS, log disk và locality được quản trị qua cluster/tenant settings.

~~~mermaid
flowchart TD
    CL["OceanBase cluster"]
    CL --> SYS["sys tenant - metadata/quản trị"]
    CL --> T1["Tenant sales_mysql - MySQL mode"]
    CL --> T2["Tenant billing_mysql - MySQL mode"]
    CL --> T3["Tenant legacy_oracle - Oracle mode nếu edition hỗ trợ"]
    T1 --> U1["Resource pool CPU/RAM/I/O"]
    T2 --> U2["Resource pool CPU/RAM/I/O"]
    T3 --> U3["Resource pool CPU/RAM/I/O"]
~~~

### 5.1. Tenant khác database và schema

| Phạm vi | OceanBase MySQL-compatible | OceanBase Oracle-compatible |
| --- | --- | --- |
| Tenant | Instance logic, SQL mode/resource isolation | Instance logic, Oracle mode theo edition |
| Database/Schema | Có thể tạo database trong tenant | User và schema có quan hệ chặt theo Oracle model |
| User/permissions | Cấp theo user/database/table | Quản lý user/schema/roles tương thích |
| Tạo bảng | Trong database cụ thể | Trong schema phù hợp |
| Chia tài nguyên | Tenant/resource pool | Tenant/resource pool |

Một **tenant không phải một Kubernetes namespace**, cũng không phải một database/schema thuần MySQL. Tenant là ranh giới cấp tài nguyên và quản trị SQL logic.

### 5.2. Khi nào tách tenant?

- Một khách hàng SaaS có SLO/cost/isolation riêng.
- Khối nghiệp vụ billing cần tránh ảnh hưởng từ analytics của shopping.
- Môi trường test cần bị giới hạn CPU/RAM để không tranh production.
- Một ứng dụng cần Oracle-compatible tenant trong khi app khác dùng MySQL-compatible.

Tạo quá nhiều tenant cũng có overhead về memory tối thiểu, resource units, admin, backups và connections. Không tạo một tenant cho mỗi user cuối nếu không có lý do capacity/isolation cụ thể.

### 5.3. Cách lập tài nguyên

Giả sử cluster giả định có **3 zones**, mỗi zone có **4 nodes**. Một tenant được cấu hình resource units ở các zones cần phù hợp quorum/locality. Cấu hình resources không đơn giản là tổng tất cả CPU rồi chia đều: memory, unit placement, log disk và các giới hạn tối thiểu/quota có thể khiến cấp phát thất bại dù tổng CPU còn dư.

Trong managed OceanBase Cloud/Marketplace, quyền chỉnh tenant/unit có thể khác bản tự quản trị. Không tự khởi tạo tenant bằng lệnh sys admin tùy tiện trên dịch vụ managed; dùng Console/API có quyền.

## 6. Bản sao dữ liệu: leader, follower, Paxos và quorum

Một nguyên lý quan trọng của OceanBase là **consensus replication** cho các log streams chứa dữ liệu. Trong bố cục **3 full replicas** phổ biến, một nhóm bản sao có leader và followers. Khi commit yêu cầu phần lớn các bản sao ghi/persist log theo giao thức, dữ liệu có thể chịu lỗi một replica mà giữ quorum.

Với N là số replicas tham gia majority voting, quorum tổng quát:

\[
Q=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Ví dụ:

| Voting replicas N | Majority quorum Q | Có thể mất tối đa (theo lý thuyết quorum) |
| ---: | ---: | ---: |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

**Không nên lấy N=3 áp dụng cho mọi cluster/tenant.** OceanBase có nhiều mô hình replica và locality; chỉ các replica tham gia quorum theo topology thực tế mới quyết định fault tolerance.

### 6.1. Vai trò leader

- Writes và strong-consistency reads trên tablet/log stream thường cần leader theo cơ chế được tài liệu version mô tả.
- Leader phát log và nhận acknowledgements từ majority.
- Nếu leader lỗi, hệ thống bầu leader mới khi đủ điều kiện quorum/lease.
- Client có thể phải retry transaction hoặc reconnect khi đang failover.

Quorum giúp tránh **hai leaders cùng commit khác nhau** trong một điều kiện mạng bị partition theo giả định consensus, nhưng không loại bỏ mọi lỗi ứng dụng hoặc mọi khoảng gián đoạn khi đổi leader.

### 6.2. Failover và điều kiện mất quorum

Giả sử 3 voting replicas ở 3 failure domains độc lập A/B/C. Mất node A nhưng B/C còn hoạt động có thể bầu leader và tiếp tục ghi. Nếu mất cả A/B, chỉ C còn hoạt động và **không đủ 2/3 majority**; hệ thống không thể cứ tiếp tục commit an toàn như không có sự cố.

**Trade-off nhất quán/khả dụng trong network partition:** Khi thiếu quorum, ưu tiên không ghi sai thay vì cho phép commit trên minority và hợp nhất sau.

### 6.3. RPO/RTO: không suy luận quá mức

Một cơ chế majority replicated commit giúp bảo vệ dữ liệu đã commit theo semantics sản phẩm và cấu hình, nhưng câu “OceanBase luôn RPO=0 và RTO vài giây trong mọi lỗi” là quá rộng. Cần phân biệt:
- Failover nội bộ trong một cluster còn quorum.
- Disaster recovery của cả region.
- Mất đồng thời nhiều failure domains.
- Lỗi thao tác người dùng (DELETE sai), corruption logic.
- Disaster recovery tới cluster khác có độ trễ replication/backup.

RPO/RTO phải được xác định từ **SLA và bài test failover/restore thực tế** theo topology, service tier, network và workload. **Replication không thay backup.**

## 7. Partition, tablet, log stream: dữ liệu nằm ở đâu?

Một bảng SQL có thể được chia theo partitioning rule. Trong OceanBase hiện đại:

- **Table partition:** tập con logic của một bảng dựa trên partition key.
- **Tablet:** đơn vị lưu trữ vật lý logic cho data/index trong storage layer.
- **Log stream (LS):** nhóm tablets cùng đi theo replication/logging/failover semantics tương ứng.
- **Replica:** bản sao của log stream/tablets trên nodes theo locality.
- **Leader:** replica chịu trách nhiệm những thao tác nhất quán mạnh theo quy định.

~~~mermaid
flowchart TD
    TABLE["orders table"]
    TABLE --> P0["Partition 0"]
    TABLE --> P1["Partition 1"]
    TABLE --> P2["Partition 2"]
    TABLE --> P3["Partition 3"]
    P0 --> T0["Tablet 0"]
    P1 --> T1["Tablet 1"]
    P2 --> T2["Tablet 2"]
    P3 --> T3["Tablet 3"]
    T0 --> LS1["Log stream 1"]
    T1 --> LS1
    T2 --> LS2["Log stream 2"]
    T3 --> LS2
    LS1 --> REPL1["Consensus replicas qua zones"]
    LS2 --> REPL2["Consensus replicas qua zones"]
~~~

Sơ đồ chỉ minh họa quan hệ tổ chức; **một partition không nhất thiết có một log stream riêng** và số tablets/LS có thể khác theo version, index và kế hoạch cân bằng tải.

### 7.1. Phân vùng tự động không phải phép màu

Với một bảng không phân vùng, dữ liệu có thể chỉ có một partition/tablet. Thêm OBServers không tự làm một hot row trở thành hàng nghìn dòng độc lập để ghi đồng thời. Partitioning key tốt:
- Phân phối hàng và tải tương đối đều.
- Có mặt trong truy vấn phổ biến để hỗ trợ **partition pruning**.
- Giảm giao dịch phải đụng nhiều partitions.
- Không làm mất yêu cầu uniqueness/order/joins.
- Có thể tăng trưởng và bảo trì an toàn.

### 7.2. Các kiểu partitioning

| Kiểu | Ví dụ | Phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **HASH** | Theo numeric customer_id | Phân phối ID, point lookup/OLTP | Range scan theo thời gian không prune tốt |
| **KEY** | Theo chuỗi hoặc composite keys tùy version | Phân phối theo hash nội bộ | Không đoán được bucket chỉ từ modulus đơn giản |
| **RANGE** | Theo ngày/tháng hoặc ID range | Truy vấn time windows, drop/archive periods | Hot newest partition, skew |
| **LIST** | Theo khu vực/nhóm nghiệp vụ | Một tập category hữu hạn | Nhóm rất lớn hoặc khó đổi mapping |
| **Composite** | RANGE(date) + HASH(customer_id) | Kết hợp lifecycle và phân phối | Complexity và partition count tăng |

Trong **MySQL mode** một số bản phát hành OceanBase giới hạn HASH partition expression và data type; ví dụ sau dùng **BIGINT customer_id**, phù hợp hơn cho minh họa. Với key chuỗi, cân nhắc KEY partition và kiểm tra DDL theo version.

## 8. Ví dụ thiết kế bảng orders có HASH partition

Một hệ thống đơn hàng có các truy vấn:
- Lấy đơn của một khách hàng theo customer_id.
- Lấy đơn cụ thể theo customer_id + order_id.
- Đổi trạng thái một đơn trong transaction.
- Tổng hợp đơn theo tháng bằng pipeline/report riêng.

### 8.1. DDL MySQL-compatible tenant (minh họa)

~~~sql
-- Chỉ chạy trong database/tenant sandbox đã được cấp quyền.
-- Xác minh cú pháp chính xác với version OceanBase đang dùng.
CREATE TABLE orders (
    customer_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    created_at DATETIME(6) NOT NULL,
    order_status VARCHAR(24) NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    PRIMARY KEY (customer_id, order_id),
    KEY idx_customer_created (customer_id, created_at)
)
PARTITION BY HASH(customer_id) PARTITIONS 16;
~~~

Việc để **customer_id trong primary key** đáp ứng một nguyên tắc quan trọng với partitioned table và local uniqueness: partition key cần thuộc primary/unique key theo điều kiện của engine. Trên bản OceanBase có cú pháp local/global index riêng, cách khai báo **KEY** không có từ LOCAL có thể dùng mặc định local; phải xác minh với tài liệu version thực tế.

### 8.2. Truy vấn có partition pruning

~~~sql
-- Có customer_id: optimizer có cơ sở xác định partition đích.
SELECT order_id, order_status, total_amount
FROM orders
WHERE customer_id = 90123
  AND order_id = 700011;

-- Lấy các đơn gần nhất theo một customer_id.
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 90123
ORDER BY created_at DESC
LIMIT 20;
~~~

Với HASH(customer_id), xác định customer_id giúp giảm tập partitions phải scan. Tốc độ thực tế còn phụ thuộc index, thống kê, physical placement, cache và concurrency.

### 8.3. Truy vấn dễ scatter-gather

~~~sql
-- Không có customer_id trong predicate.
SELECT order_id, customer_id, order_status
FROM orders
WHERE order_id = 700011;

-- Báo cáo toàn hệ thống không giới hạn partition key.
SELECT currency, SUM(total_amount)
FROM orders
WHERE created_at >= '2026-11-01 00:00:00'
GROUP BY currency;
~~~

Có thể phải tra nhiều partitions, thực hiện distributed aggregation hoặc sử dụng **global index**. Nếu các truy vấn loại này rất thường xuyên, nên xem lại mô hình dữ liệu, chỉ mục, read model/ETL, hoặc thay partitioning strategy.

### 8.4. EXPLAIN và tính hiệu quả

~~~sql
EXPLAIN SELECT order_id, order_status
FROM orders
WHERE customer_id = 90123
  AND order_id = 700011;

EXPLAIN SELECT order_id, order_status
FROM orders
WHERE order_id = 700011;
~~~

Trong kế hoạch thực tế, kiểm tra **partition pruning**, số partitions, table/index scan, remote access, data exchange và estimated cost. Tên operator/cột EXPLAIN thay đổi theo phiên bản; đừng sao chép một plan mẫu rồi cho rằng mọi cluster phải giống nhau.

## 9. Local index, global index và bài toán uniqueness

Một câu hỏi khó trong distributed SQL là: **một khóa unique phải độc nhất ở đâu?**

### 9.1. Local index

Local index đi theo partitioning scheme của bảng chính. Nó thường:
- Có locality tốt cho truy vấn xác định partition.
- Thuận tiện khi thao tác partition hoặc rebalance.
- Có chi phí bảo trì thấp hơn global index trong nhiều workload.
- Với local **unique index**, cần điều kiện uniqueness bao hàm partition key theo quy tắc engine.

Ví dụ logic: bảng phân vùng theo customer_id, local unique trên (customer_id, order_id) phù hợp để bảo đảm một order_id không trùng **trong cùng customer_id**.

### 9.2. Global index

Global index có partitioning riêng, có thể định vị hàng theo cột **không chứa partition key của bảng chính**, nhưng phải trả chi phí:
- Index và bảng chính có thể nằm trên những nodes khác nhau.
- Mỗi ghi có thể cập nhật cả index ở partition khác.
- Thêm RPC và distributed transaction work.
- Dữ liệu index và bảng chính phải được quản lý nhất quán khi rebalance.
- Tạo/drop/rebuild index và backup cần capacity và migration plan.

~~~mermaid
flowchart LR
    Q["SELECT theo order_id, không biết customer_id"] --> G["Global index trên order_id"]
    G --> LOC["Tra vị trí dữ liệu gốc / primary key"]
    LOC --> BASE["orders partition theo customer_id"]
    BASE --> RES["Kết quả"]
~~~

Không tạo global index cho mọi cột “để chắc ăn”. Dùng truy vấn thực tế và EXPLAIN để cân nhắc.

### 9.3. Thiết kế global uniqueness

Nếu business yêu cầu **order_id duy nhất trên toàn hệ thống**, composite primary key (customer_id, order_id) tự nó **không ngăn** hai khách hàng khác nhau dùng cùng order_id. Phương án:
- Dùng ID generator phân phối có quy tắc uniqueness rõ ràng và kiểm tra va chạm.
- Dùng **global unique index** phù hợp nếu engine/version hỗ trợ và chi phí chấp nhận được.
- Tạo bảng mapping (order_id → customer_id) với global uniqueness và transaction nhất quán.
- Thiết kế API luôn cần customer_id khi thao tác order nếu đó là identity business.

Không nhầm “trùng order_id hiếm” với constraint được DB bảo đảm.

## 10. ODP / OBProxy và đường kết nối tới cluster

**OceanBase Database Proxy (ODP/OBProxy)** là lớp truy cập giúp nhận SQL, quản lý kết nối và định tuyến tới OBServer phù hợp. ODP có thể biết metadata phân bố dữ liệu và cố gắng route câu lệnh tới node có dữ liệu, giảm việc client tự biết leader của từng partition.

~~~mermaid
flowchart TD
    APP["Spring Boot / ECS / ACK"] --> VIP["ODP endpoint / load-balancer được quản lý"]
    VIP --> P1["ODP instance A"]
    VIP --> P2["ODP instance B"]
    P1 --> N1["OBServer node A"]
    P1 --> N2["OBServer node B"]
    P2 --> N2
    P2 --> N3["OBServer node C"]
~~~

### 10.1. ODP có giải quyết mọi routing không?

Không. ODP có thể cải thiện kết nối và lựa chọn node, nhưng:
- SQL thiếu partition key vẫn có thể truy cập nhiều partitions.
- Một join cross-partition vẫn có RPC/data exchange.
- Nếu client dùng các chức năng không tương thích routing optimization, hiệu quả khác nhau.
- Dữ liệu đã thay đổi leader, ODP có thể cần làm mới metadata.
- Một ODP đơn lẻ có thể thành điểm lỗi hoặc nghẽn nếu không có HA.
- Read consistency và leader/follower selection cần theo client/ODP/config của version.

### 10.2. Kết nối trực tiếp và qua proxy

| Đường kết nối | Ví dụ port trong triển khai tự quản trị | Lưu ý |
| --- | --- | --- |
| **ODP / OBProxy** | Thường 2883 | Có thể có port riêng/managed endpoint; nên dùng endpoint được cấp |
| **OBServer SQL** | Thường 2881 | Kết nối trực tiếp node, kém thuận tiện khi failover/scale |
| **Managed OceanBase Cloud** | Do instance/tenant endpoint công bố | Có thể dùng port khác, ví dụ 3306; **không hardcode 2883** |

Các con số 2881/2883 là **mặc định phổ biến trong tài liệu OceanBase tự triển khai**, không phải hằng số bắt buộc của mọi managed instance.

### 10.3. Tên đăng nhập tenant qua ODP

Với MySQL-compatible tenant, cú pháp thường gặp khi đi qua ODP:

~~~text
username@tenant#cluster

Ví dụ minh họa:
app_user@shop_tenant#ob_cluster
~~~

Với direct OBServer, có trường hợp dùng **username@tenant**. Provider cloud có thể cấp username hoặc endpoint theo mẫu khác; **lấy chính xác từ Console/connection information** thay vì tự ghép tên.

### 10.4. Định tuyến private

Để ứng dụng ACK/ECS cùng region kết nối OceanBase:
- Dùng endpoint private/VPC nếu nhà cung cấp hỗ trợ và đã liên kết đúng VPC.
- Cấu hình allowlist/Security Group/network ACL hợp lệ, không mở toàn Internet.
- Đảm bảo DNS tên endpoint resolve từ đúng vSwitch/VPC.
- Dùng TLS với CA/hostname validation theo kết nối được hỗ trợ.
- Cài retry/failover cho JDBC connection pool.
- Không nhúng password vào image hoặc URL/log.

## 11. Giao dịch phân tán: ACID không còn chỉ ở một node

OceanBase hỗ trợ transactions trên dữ liệu phân tán. Nhưng transaction chứa nhiều partitions/nodes có thể cần thêm coordination và round-trips so với thao tác chỉ trên một partition.

### 11.1. Từ SQL tới transaction participants

~~~mermaid
sequenceDiagram
    participant APP as Application
    participant SQL as SQL coordinator
    participant PA as Partition/LS A
    participant PB as Partition/LS B
    APP->>SQL: BEGIN / UPDATE A / UPDATE B / COMMIT
    SQL->>PA: Chuẩn bị thay đổi/transaction participant
    SQL->>PB: Chuẩn bị thay đổi/transaction participant
    SQL->>PA: Coordination theo distributed txn protocol
    SQL->>PB: Coordination theo distributed txn protocol
    PA-->>SQL: Trạng thái participant
    PB-->>SQL: Trạng thái participant
    SQL-->>APP: COMMIT hoặc lỗi theo semantics
~~~

OceanBase có transaction coordinator/participants, cơ chế **two-phase commit (2PC)** và log replicated để đảm bảo tính nguyên tử cho distributed transaction; chi tiết tối ưu và fast paths thay đổi theo version.

### 11.2. Tại sao locality quan trọng?

So sánh:
- **Transaction A:** update một order row tại một partition.
- **Transaction B:** update order, inventory và ledger ở ba partitions khác nhau.
- **Transaction C:** join nhiều bảng tại nhiều partitions, lọc không theo partition key.

Tổng latency có thể bị ảnh hưởng bởi SQL execution, RPC, leader resolution, log persistence, lock waits và commit coordination. Không có công thức cố định “transaction cross-partition chậm đúng 3 lần”; cần benchmark.

### 11.3. Thiết kế locality cho bảng liên quan

Ví dụ order và order_items cùng dùng customer_id làm partition key; truy vấn/transaction với customer_id có thể được prune trên cả hai. Tuy nhiên **partitioning key giống nhau chưa bảo đảm cùng physical node**: muốn tối ưu collocation cần kiểm tra **tablegroup, resource placement/locality** và version features, không chỉ DDL.

~~~sql
-- Chỉ minh họa logical grouping theo customer_id.
-- Bảng order_items nên dùng cùng partition dimension.
CREATE TABLE order_items (
    customer_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    line_no INT NOT NULL,
    sku_id BIGINT NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(18,2) NOT NULL,
    PRIMARY KEY (customer_id, order_id, line_no)
)
PARTITION BY HASH(customer_id) PARTITIONS 16;
~~~

Nếu inventory được phân vùng theo sku_id, một order chứa nhiều SKU có thể vẫn cần cross-partition transaction. Không nên “ép” inventory vào customer_id nếu sẽ gây dữ liệu SKU trùng và mất tính đúng đắn.

## 12. MVCC, consistency và isolation

**Multi-Version Concurrency Control (MVCC)** lưu nhiều phiên bản dữ liệu để hỗ trợ reads nhất quán trong môi trường đồng thời. OceanBase dùng **Global Timestamp Service (GTS)** ở mức tenant để tạo/điều phối timestamps theo cơ chế engine; transaction và SQL isolation được triển khai dựa trên timestamps, locks, logs và consensus.

### 12.1. Snapshot reads

Một transaction đọc ở timestamp T cần quan sát các phiên bản dữ liệu được phép theo consistency/isolation level tương ứng. Trong mô hình đơn giản:

\[
VisibleVersion(x,T)=\max\{v\mid commitTS(v)\le T\}
\]

Công thức chỉ minh họa nguyên lý snapshot; rule thực phụ thuộc transaction status, isolation level và cơ chế engine.

### 12.2. Isolation levels cần kiểm tra

Các khái niệm quan trọng:
- **Read Committed:** mỗi statement có thể có snapshot mới.
- **Repeatable Read:** transaction có thể giữ snapshot phù hợp trong phạm vi của transaction.
- **Serializable:** yêu cầu hành vi tuần tự hóa cao hơn, có thể tăng contention/retries.

Tính năng và mức mặc định **khác nhau theo MySQL/Oracle mode và version**. Không tự chọn Serializable rồi cho rằng “an toàn hơn mà không giảm performance”; phải đo lock waits, conflict, deadlock và retry.

### 12.3. Strong consistency vs follower reads

Những thao tác yêu cầu strong consistency có thể phải đến leader theo semantics của phiên bản. Một số cấu hình đọc replica/follower có thể hỗ trợ consistency khác hoặc read-only endpoints; **không giả định mọi follower read thấy write mới nhất**.

Với ứng dụng thanh toán/đơn hàng:
- Read-after-write của chính transaction cần nhất quán đúng.
- Các truy vấn báo cáo có thể cân nhắc stale nếu nghiệp vụ chấp nhận.
- Với retry, idempotency và transaction boundaries vẫn bắt buộc.

### 12.4. Multi-tenant không mặc nhiên là cross-tenant transaction

Một transaction bên trong một tenant có thể trải nhiều partitions của tenant đó. Nhưng hai tenants là hai database instances logic tách biệt; **không mặc định có một ACID transaction bao trùm hai tenants**. Khi chuyển tiền/đồng bộ đơn giữa tenants, cần xác minh khả năng cụ thể hoặc dùng saga/outbox/idempotency.

## 13. Chọn giữa OLTP, HTAP và phân tích chuyên dụng

OceanBase hỗ trợ khối lượng **OLTP** và các khả năng **HTAP** (Hybrid Transactional/Analytical Processing). Tuy nhiên HTAP không có nghĩa một cluster nhỏ có thể chịu mọi báo cáo OLAP không giới hạn.

### 13.1. OLTP

Đặc trưng:
- Transactions ngắn, concurrency cao.
- Lookup/update theo primary key/partition key.
- Nhiều writes nhỏ.
- SLO p95/p99 nghiêm ngặt.
- Contention ở hot rows/keys quan trọng.

Ví dụ: giỏ hàng, tạo đơn, thanh toán, cập nhật trạng thái, ví điểm thưởng.

### 13.2. HTAP

Đặc trưng:
- Trên dữ liệu giao dịch đang cập nhật, cần tổng hợp hoặc tính toán theo lô.
- Parallel execution/columnar/compression có thể hữu ích tùy edition/version.
- Query có thể chạm nhiều partitions, làm tăng CPU, RAM, I/O.
- Nên đánh giá isolation của tenant/resource pool/replicas cho reporting.

Ví dụ: dashboard doanh thu theo khu vực gần thời gian thực bên cạnh hệ thống bán hàng.

### 13.3. Khi nào vẫn cần data warehouse?

Nếu có nhiều năm dữ liệu lịch sử, các truy vấn join nặng, full table scans, machine learning trên hàng petabyte, cần đánh giá một warehouse/lakehouse riêng hoặc OSS-based analytics. OceanBase HTAP có thể giảm nhu cầu ETL trong một số bài toán nhưng không làm kho dữ liệu chuyên dụng trở nên vô ích.

| Yêu cầu | OceanBase phù hợp khi | Cân nhắc dịch vụ khác khi |
| --- | --- | --- |
| OLTP lớn | Distributed ACID và partition-aware queries | Workload vừa, RDS đơn giản hơn |
| Reporting gần realtime | HTAP giúp dùng dữ liệu giao dịch trực tiếp | Báo cáo nặng ảnh hưởng SLO giao dịch |
| Archive logs | Cần truy vấn SQL quan hệ | OSS/Lindorm/warehouse có thể kinh tế hơn |
| Document/graph chuyên biệt | Cần SQL relational joins | Data model chuyên biệt có ích hơn |
| Search toàn văn/vector | Tùy phiên bản/feature thực tế | Cần engine tối ưu search riêng |

## 14. Hotspots và ba loại scaling thường bị nhầm

### 14.1. Scale-up

Tăng CPU/RAM hoặc resources của tenant/instance. Lợi ích dễ dự đoán hơn, nhưng có giới hạn mỗi node, có thể ảnh hưởng đơn giá/quá trình thay cấu hình.

### 14.2. Scale-out

Thêm nodes/resource units và cho OceanBase **rebalance** data/log streams. Có thể tăng throughput tổng nếu workload được phân phối theo partitions, nhưng:
- Migration/rebalance tiêu tốn network, disk và CPU.
- Một vài bảng chưa phân vùng hoặc hot row không được chữa.
- Performance có thể dao động trong thời gian rebalance.
- Thêm nodes không nhất thiết đồng nghĩa mọi tenant tự được cấp thêm CPU.
- Quorum/locality và tài nguyên theo zone cần phù hợp.

### 14.3. Read scaling

Read traffic có thể phục vụ theo nhiều đường tùy leader/follower/consistency và ODP routing; không coi follower replica là read replica MySQL với semantics mặc định giống hệt.

### 14.4. Hot partition

Nếu phân vùng theo **merchant_id** và một merchant lớn nhận 60% đơn, partition đó có thể bị quá tải dù còn 15 partitions nhàn rỗi. Cân nhắc:
- Hash trên khóa có độ phân tán cao hơn.
- Composite key hoặc buckets theo chiến lược đọc/ghi.
- Split hot tenant/merchant nếu business cho phép.
- Partitioning theo nhiều chiều khi workload yêu cầu.
- Queue/batch cho hot updates và tránh một row counter duy nhất.
- Kiểm tra distribution histogram, p99 và leader CPU thay vì chỉ global average.

**Không thêm random suffix vào khóa để tránh hotspot mà không có mô hình đọc/merge/uniqueness rõ**; điều này có thể làm transaction và report phức tạp hơn.

## 15. Kết nối Spring Boot và JDBC tới OceanBase

Một ứng dụng Java trên **ECS/ACK** có thể kết nối tới **MySQL-compatible tenant** bằng JDBC theo MySQL protocol, với driver tương thích và cấu hình phù hợp. OceanBase cũng cung cấp connectors chính thức; cần kiểm thử phiên bản driver thực tế, JDBC feature compatibility và behavior khi failover.

### 15.1. Sơ đồ kết nối ứng dụng

~~~mermaid
flowchart TD
    LB["ALB / API Gateway"] --> APP1["Spring Boot Pod 1 trên ACK"]
    LB --> APP2["Spring Boot Pod 2 trên ACK"]
    APP1 --> ODP["OceanBase proxy/ODP endpoint private"]
    APP2 --> ODP
    ODP --> TENANT["MySQL-compatible tenant"]
    TENANT --> DATA["Partitions/LS replicas across zones"]
    APP1 --> OSS["OSS cho object/blob"]
    APP2 --> OSS
~~~

Payload lớn như ảnh/tệp tài liệu nên nằm ở **OSS**, DB giữ metadata và object key; không nhồi toàn bộ ảnh vào một VARCHAR/BLOB lớn rồi mong distributed SQL tự tối ưu.

### 15.2. Cấu hình Spring Boot mẫu

~~~yaml
# application.yaml - chỉ chứa cấu hình không bí mật
spring:
  datasource:
    url: "jdbc:mysql://ob-proxy.example.internal:2883/shop"
    driver-class-name: com.mysql.cj.jdbc.Driver
    hikari:
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 2000

  jpa:
    open-in-view: false

management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

**ob-proxy.example.internal** là hostname giả, **2883** là default phổ biến của ODP self-managed, **không phải managed endpoint cụ thể**. Trong OceanBase Cloud, phải dùng **endpoint và port do nhà cung cấp cấp**; có thể là cổng khác.

Thông tin xác thực từ **Kubernetes Secret/Secret Manager** hoặc một nguồn an toàn:

~~~text
SPRING_DATASOURCE_USERNAME=app_user@shop_tenant#ob_cluster
SPRING_DATASOURCE_PASSWORD=<provided-by-approved-secret-source>
~~~

Giá trị username là **mẫu phổ biến qua ODP**, không tự dùng nếu managed service đã cung cấp tên khác. **Không lưu password thật trong application.yaml, Java source, container image, Git repository hoặc log**.

### 15.3. TLS và connection-string security

Một ví dụ JDBC trong tài liệu công khai có thể dùng tùy chọn không bật SSL để thử nghiệm đơn giản. **Không sao chép cấu hình tắt TLS sang production**. Trong hệ thống thật:

- Dùng SSL/TLS nếu sản phẩm/endpoint hỗ trợ, bật hostname và CA validation thích hợp.
- Kiểm tra thời hạn cert và cơ chế rotation.
- Dùng private VPC address, không mở public DB port vô điều kiện.
- Giới hạn source IP/SG/CIDR và DB account permissions.
- Không đưa username/password vào query string của URL được ghi vào logs.
- Test reconnect sau failover và certificate change.

### 15.4. Connection pool phải tính toàn cluster ứng dụng

Nếu **20 Pods**, mỗi Pod Hikari pool max **12 connections**, mức kết nối tối đa lý thuyết ứng dụng có thể mở:

\[
Connections_{\max}=20\times12=240
\]

Chưa kể jobs, admin sessions, migrations, analytics và read workers. Một backend autoscale từ 20 lên 100 Pods có thể đẩy tối đa **1.200 connections** và làm ODP/tenant hết giới hạn hoặc tăng context switching.

Không tăng pool size tùy ý để “tăng throughput”: cần đo DB active sessions, wait events, transactions, CPU và p95. Giữ concurrency đầu vào trong giới hạn, có backpressure và retry đúng.

### 15.5. Retry failover đúng cách

Khi leader election hoặc node chuyển, JDBC connection có thể timeout, reset hoặc trả lỗi transaction. Ứng dụng cần:
1. Phân loại transient connection errors/serialization/deadlock.
2. Retry **toàn transaction** nếu an toàn, không chỉ retry một câu INSERT ở giữa.
3. Có exponential backoff + jitter và số lần tối đa.
4. Dùng idempotency key cho create order/payment.
5. Không retry giao dịch có side effect ngoài DB nếu không có outbox/saga.
6. Cập nhật trạng thái request/trace để tránh trả “thất bại” khi commit thực ra đã thành công.

## 16. Thiết kế transaction đơn hàng và idempotency

Giả sử API tạo đơn hàng và các dòng chi tiết. Nếu mạng ngắt sau khi COMMIT nhưng trước khi client nhận response, client sẽ gửi lại. Không thể chỉ nhìn timeout rồi kết luận transaction thất bại.

### 16.1. Transaction đơn giản trong cùng tenant

~~~sql
-- Ví dụ thao tác trên MySQL-compatible tenant và schema sandbox.
-- Application phải dùng transaction API/connection chứ không ghép nhiều
-- kết nối khác nhau cho một transaction.
START TRANSACTION;

INSERT INTO orders (
  customer_id, order_id, created_at, order_status, total_amount, currency
) VALUES (
  90123, 700011, CURRENT_TIMESTAMP(6), 'CREATED', 129.50, 'USD'
);

INSERT INTO order_items (
  customer_id, order_id, line_no, sku_id, quantity, unit_price
) VALUES (
  90123, 700011, 1, 100012, 1, 129.50
);

COMMIT;
~~~

Trong hệ thống thật, còn có nghiệp vụ inventory, payment, address, tax và business validation. Cần test handling của **rollback** khi một statement thất bại, isolation/deadlock và uniqueness.

### 16.2. Idempotency table cùng tenant

Một cấu trúc logic:

~~~sql
CREATE TABLE order_requests (
  customer_id BIGINT NOT NULL,
  request_id VARCHAR(64) NOT NULL,
  order_id BIGINT NOT NULL,
  created_at DATETIME(6) NOT NULL,
  PRIMARY KEY (customer_id, request_id)
)
PARTITION BY HASH(customer_id) PARTITIONS 16;
~~~

Khi nhận request:
- Check business idempotency key theo **customer_id + request_id**.
- Trong transaction, cố gắng INSERT record uniqueness trước khi tạo order.
- Nếu duplicate, đọc kết quả trước theo policy, không tạo order thứ hai.
- Nếu transaction timeout chưa rõ, query trạng thái bằng idempotency key và request trace.
- Một constraint DB tốt chống race tốt hơn cách **SELECT xem chưa có rồi INSERT** không khóa.

### 16.3. Vì sao cross-partition cần thận trọng?

Nếu payment ledger ở tenant khác hoặc external payment gateway, transaction SQL nói trên **không bao trùm** side effect ngoài DB. Cần:
- Transactional outbox trong cùng tenant khi khả thi.
- Worker gửi events theo at-least-once, consumer idempotent.
- Saga với compensating actions rõ.
- Không giữ DB transaction mở trong lúc chờ HTTP API bên ngoài nhiều giây.
- Không ghi “đã thanh toán” chỉ vì sự kiện gửi thành công nhưng chưa được xác nhận.

## 17. Ví dụ ledger và yêu cầu độ chính xác cao

Một ví điện tử phải bảo đảm:
- Tổng số dư và entries nhất quán theo nghiệp vụ.
- Transaction không mất hoặc lặp khi client retry.
- Có audit trail và cơ chế reconciliation.
- Không dùng floating point cho tiền.

### 17.1. Đề xuất schema khái niệm

~~~sql
-- Sandbox: lưu số tiền ở đơn vị nhỏ nhất hoặc DECIMAL phù hợp.
CREATE TABLE ledger_entries (
  account_id BIGINT NOT NULL,
  entry_id BIGINT NOT NULL,
  transfer_id VARCHAR(64) NOT NULL,
  amount_minor BIGINT NOT NULL,
  entry_type VARCHAR(12) NOT NULL,
  created_at DATETIME(6) NOT NULL,
  PRIMARY KEY (account_id, entry_id),
  KEY idx_account_transfer (account_id, transfer_id)
)
PARTITION BY HASH(account_id) PARTITIONS 32;
~~~

Nếu một transfer chuyển giữa account A và B thuộc **hai partitions khác nhau**, việc ghi hai ledger entries cần một distributed transaction hoặc thiết kế bù trừ có kiểm soát. Không thể tránh mọi cross-partition transaction bằng cách chia shard thủ công và cập nhật mỗi shard độc lập rồi gọi đó là chuyển tiền nguyên tử.

### 17.2. ACID trong một tenant không thay quy tắc kế toán

Một distributed ACID engine bảo vệ commit/rollback trong phạm vi giao dịch được hỗ trợ. Nhưng:
- Không tự bảo đảm tổng debit = tổng credit nếu ứng dụng không đặt constraint/logic.
- Không chống double charge ngoài DB nếu external gateway không idempotent.
- Không làm hết hot-account lock contention.
- Không tự sinh audit trail bất biến hoặc đáp ứng mọi quy định kế toán.
- Không bảo đảm dữ liệu backup đã được thử restore.

### 17.3. Hot account

Một tài khoản có hàng nghìn updates/giây tới **cùng một balance row** vẫn phải giải quyết contention dù partitions nằm trên nhiều servers. Các phương án phải xét nghiệp vụ: append-only ledger, batches, account-level queueing, optimistic concurrency, preaggregation, sharded counters cho số liệu không đòi exact realtime. **Không dùng eventual sharded counter thay số dư giao dịch chính xác** mà chưa chứng minh invariant được giữ.

## 18. Thiết kế SaaS: tenant của OceanBase hay tenant trong ứng dụng?

Giả sử nền tảng quản trị bán hàng phục vụ 3.000 cửa hàng. “Tenant” trong SaaS (shop/customer) và **OceanBase tenant** không bắt buộc là cùng cấp.

### 18.1. Ba kiến trúc

| Thiết kế | Cách làm | Ưu điểm | Chi phí/rủi ro |
| --- | --- | --- | --- |
| **Mỗi khách hàng một OceanBase tenant** | Một database instance logic/khách | Isolation và quota rõ | Rất nhiều tenants, overhead quản trị/giới hạn |
| **Nhiều khách hàng trong một OceanBase tenant** | Bảng có app_tenant_id/merchant_id | Hiệu quả tài nguyên và số lượng lớn | Cần kiểm soát row-level access nghiêm ngặt |
| **Hybrid** | Khách lớn tenant riêng, khách nhỏ shared | Cân bằng isolation và chi phí | Migration giữa tiers và monitoring phức tạp |

Không đồng nhất giới hạn tenants của một managed cluster cụ thể với số lượng ứng dụng SaaS customers. Thực tế có thể có **một OceanBase tenant chứa nhiều nghìn business tenants**.

### 18.2. Bảo vệ dữ liệu đa khách hàng

Trong một shared tenant:
- Mọi truy vấn nghiệp vụ phải có **app_tenant_id** hoặc ranh giới truy cập đúng.
- API không tin tenant ID trong request không được xác thực.
- Unique constraints và partitioning cần xét cả app_tenant_id.
- Không tạo global index/analytics endpoint làm lộ dữ liệu chéo.
- Dùng DB accounts/permissions khác nhau cho các service khi có thể.
- Audit truy vấn bất thường, thực hiện penetration/security tests.

### 18.3. Capacity isolation

Nếu một merchant tải 10 triệu rows trong batch, có thể tranh CPU/RAM/I/O với khách khác trên cùng OceanBase tenant. Các phương án:
- Queue/rate limit theo business tenant.
- Resource groups/quotas theo khả năng database/managed edition.
- Tách tenant OceanBase riêng cho khách hàng lớn.
- Tách worker analytics/batch ra khỏi OLTP hot path.
- Theo dõi usage và chargeback.

## 19. Chọn topology zones, locality và đọc/ghi

Một tenant cần cấu hình replicas và placements. Tùy OceanBase version, **locality** mô tả số/loại replicas phân bố giữa zones; **primary_zone** ảnh hưởng ưu tiên leadership.

### 19.1. Ví dụ bố trí ba zones

~~~text
Region: giả định R1
Zone A: replica thuộc nhóm 3F
Zone B: replica thuộc nhóm 3F
Zone C: replica thuộc nhóm 3F

Một log stream:
  leader:   Zone A
  follower: Zone B
  follower: Zone C
  majority: 2/3
~~~

Các log streams khác có thể có leaders ở zones khác, không phải toàn cluster luôn tập trung vào Zone A.

### 19.2. Khi lỗi một zone

Nếu 3 full voting replicas ở ba zones độc lập, có thể chịu một zone lỗi mà vẫn có quorum hai replicas còn lại. Nhưng failover có:
- Detection/election delays.
- Client reconnect/retry.
- Tạm tăng latency hoặc giảm headroom.
- Cân bằng tải sau sự cố.
- Giới hạn chịu lỗi tiếp theo khi còn hai replicas.

Cần test **availability SLO** bằng node/zone failure drills được nhà cung cấp cho phép; không tự phá zone hoặc xóa volume trên production để xác minh.

### 19.3. Cross-region không tự là multi-region active-active

Đặt replicas hoặc DR cluster ở region khác có thể ảnh hưởng RTT và commit latency. **Paxos quorum qua WAN** nếu dùng cần mạng ổn định và thiết kế đúng. Không biến một cluster 3-zone trong cùng region thành “DR đa region” chỉ bằng cách đổi tên zones.

Nếu muốn multi-region:
- Xem topology được OceanBase Cloud thực sự hỗ trợ.
- Đọc replication/DR mode và consistency semantics.
- Chọn RPO/RTO đã được kiểm chứng.
- Có failover/failback runbook và DNS/application routing.
- Đánh giá giá network cross-region và data residency.

## 20. Backup, restore và PITR: replication không thay backup

Replication bảo vệ khỏi một số lỗi node, **không bảo vệ khỏi mọi lỗi logic**. Nếu ứng dụng chạy câu DELETE sai và commit, thay đổi sai cũng được đồng bộ tới các replicas.

### 20.1. Cách backup theo OceanBase

Tài liệu OceanBase/ApsaraDB mô tả:
- **Data backup:** dữ liệu baseline/SSTable theo cơ chế phù hợp.
- **Log backup:** các log cần thiết để phục hồi theo thời điểm.
- **Physical backup/restore:** khôi phục trạng thái vật lý/cluster theo quy trình.
- **Logical backup/restore:** sao lưu ở mức database/table/schema trong các khả năng edition hỗ trợ.

**Lưu ý kênh managed:** Trang Help Center cũ ghi một số loại backup chỉ hỗ trợ **cluster instance hoặc serverless instance**, không áp dụng giống hệt với mọi **tenant instance**, và một số logic backup yêu cầu liên hệ hỗ trợ. Với OceanBase Cloud qua Marketplace cần kiểm tra **chính sách hiện hành của nhà cung cấp**, không áp dụng mọi nút Console và quota từ ApsaraDB cũ.

### 20.2. RPO/RTO là yêu cầu cần thử

| Ký hiệu | Ý nghĩa | Bài test |
| --- | --- | --- |
| **RPO** | Mất tối đa bao lâu dữ liệu được chấp nhận | Restore tới thời điểm gần nhất, đối chiếu record |
| **RTO** | Thời gian tối đa để khôi phục phục vụ | Tạo restore instance, chuyển kết nối, kiểm tra ứng dụng |
| **Retention** | Giữ backup/log bao lâu | Đọc policy và kiểm tra restore thời điểm cũ |
| **Backup success rate** | Tỷ lệ job backup hoàn tất | Alert backup bị lỗi/thiếu |
| **Restore integrity** | Dữ liệu và account/config có hoạt động? | Query checks, permission, application integration |

### 20.3. Ví dụ lịch phục hồi

Giả sử một đội đặt **RPO 5 phút** và **RTO 1 giờ**. Phải xác minh:
- Backup data + archived logs có thể restore tới thời điểm trong vòng 5 phút không?
- Copy backup cross-region có lag và phí riêng không?
- Phải khôi phục cả user permissions, stored procedures, schema và config gì?
- Cần cấp đủ compute/storage để restore một DB nhiều TiB trong dưới 1 giờ không?
- Ứng dụng có đường VPC/DNS/TLS tới restore endpoint không?
- Ai được phép quyết định point-in-time và cutover?

Các mục tiêu trên là **giả định nghiệp vụ**, không phải cam kết OceanBase đạt được.

### 20.4. Bài tập DELETE nhầm

Trong sandbox:
1. Tạo dataset và backup/restore point được phê duyệt.
2. Ghi log số lượng records và checksum logic.
3. Mô phỏng một DELETE trên **bảng test có giới hạn**.
4. Restore vào **instance/tenant test khác**, không ghi đè production.
5. So sánh data/schema/permissions.
6. Ghi thời gian và quyền thao tác.
7. Chỉ thực hiện cutover nếu kết quả phù hợp.

**Không chạy thử xóa bản ghi thật trên production** để chứng minh backup.

## 21. Migrate MySQL/Oracle tới OceanBase có kiểm soát

**Tương thích SQL không tương đương 100% drop-in replacement.** Một ứng dụng MySQL có thể dùng stored procedures, triggers, collations, transaction semantics, isolation defaults, partition syntax hoặc JDBC behavior không tương thích hoàn toàn với OceanBase mode/edition. Tương tự Oracle-compatible mode không bảo đảm mọi tính năng Oracle có sẵn.

### 21.1. Quy trình migration tổng quát

~~~mermaid
flowchart TD
    SRC["MySQL/Oracle source"] --> ASSESS["Compatibility assessment + schema audit"]
    ASSESS --> TARGET["Provision OceanBase target tenant và VPC"]
    TARGET --> SCHEMA["Schema/DDL migration"]
    SCHEMA --> FULL["Full data copy"]
    FULL --> INCR["Incremental CDC / synchronization"]
    INCR --> VERIFY["Data checksums/counts, SQL performance test"]
    VERIFY --> CUT{"Cutover gate pass?"}
    CUT -->|Không| HOLD["Giữ source, sửa lỗi và tiếp tục sync"]
    CUT -->|Có| QUIESCE["Tạm kiểm soát writes, giảm CDC lag"]
    QUIESCE --> SWITCH["Switch application endpoints/credentials"]
    SWITCH --> MON["Observe errors, latency, consistency"]
    MON --> END["Kết thúc sync và cleanup có kiểm soát"]
~~~

### 21.2. OceanBase Migration Service / data transmission

Tài liệu cho OceanBase mô tả **OMS/data transmission** hỗ trợ data migration và incremental synchronization giữa một số nguồn quan hệ. Trong kênh cũ Alibaba Cloud, giao diện **Data Transmission** có workflow tạo data source, cấp quyền, full migration, incremental sync, kiểm tra và cutover.

Trước khi chọn tool cần xác minh:
- Kênh OceanBase Cloud/Marketplace có hỗ trợ OMS tương ứng không.
- Nguồn và đích được hỗ trợ theo version/mode/region.
- Những DDL/columns/data types có tương thích không.
- Cơ chế log capture/CDC có cần bật binlog, quyền và retention không.
- Cần whitelist IP/VPC đường truyền giữa source và target.
- Task lỗi nhiều ngày có thể vượt log retention, không resume được.
- Phí, quota và tối đa số tasks/connections hiện hành.

### 21.3. Cắt chuyển an toàn

Một kế hoạch giảm downtime:
1. Freeze **schema changes** ở nguồn trong cửa sổ phù hợp.
2. Chạy full copy rồi CDC tới độ trễ nhỏ.
3. Tạm dừng/kiểm soát writes trên ứng dụng theo kịch bản.
4. Chờ incremental lag về gần 0 theo mục tiêu.
5. So record counts, key constraints và các tổng tiền critical.
6. Chuyển service discovery/JDBC connection theo rollout.
7. Smoke test đọc/ghi vào target và p95.
8. Theo dõi lỗi ứng dụng/SQL và canary cutover nếu architecture cho phép.
9. Duy trì rollback strategy có tính đến writes mới tại target.

**Cảnh báo:** Sau khi đã cho write vào target, quay lại source cũ không chỉ là đổi connection URL. Cần **reverse CDC, reconciliation, freeze hoặc compensating plan**. Không hứa “rollback tức thì” khi đã phát sinh dữ liệu mới ở đích.

### 21.4. Schema compatibility checklist

- Data types: DECIMAL, TIMESTAMP/DATETIME, timezone, JSON, TEXT/BLOB.
- Character set, collation, case sensitivity, index prefix/length.
- Auto increment, sequences và key generation strategy.
- Primary/unique keys và partition key constraints.
- Stored procedures/triggers/functions và permissions.
- Isolation defaults, locking, deadlocks, autocommit, transaction retries.
- Connection protocol, SSL/TLS, prepared statements và JDBC dialect.
- EXPLAIN/query plans, index usability, long-running joins.
- DDL online behavior và migration tool compatibility.
- CDC schema drift, checkpoints, error/replay behavior.

## 22. Sizing, khả năng mở rộng và chi phí

### 22.1. Ước lượng dung lượng thô

Giả sử:
- Logical user data + indexes theo ước lượng là **2 TiB**.
- Topology 3 full replicas cho toàn bộ phần dữ liệu cần nhân bản.
- Bỏ qua compression, log, temporary space, backup, compaction và metadata.

Dung lượng nhân bản lý thuyết:

\[
PhysicalReplicatedData_{\text{naive}}\approx2\ \text{TiB}\times3=6\ \text{TiB}
\]

**6 TiB không phải giá trị disk capacity/giá thật**. OceanBase có compression và storage engine riêng; log, compaction, reserve headroom, system tenants, backup và replica types có thể làm thay đổi nhu cầu. Cần dùng **managed storage metrics và capacity planning theo phiên bản**.

### 22.2. Headroom và failover capacity

Nếu 3 zones đều vận hành ở 95% CPU, khi một zone lỗi hai zones còn lại có thể không đủ sức xử lý traffic đã chuyển. Vì vậy không chỉ size cho normal peak, mà size cho **peak sau khi mất một failure domain** theo yêu cầu availability.

Một mô hình sơ bộ cho tải phân bổ đều:

\[
Utilization_{\text{survivors}}
\approx\frac{U\times N}{N-1}
\]

Với **N=3** zones và tải CPU ban đầu **U=60%**:

\[
Utilization_{\text{survivors}}\approx
\frac{0,60\times3}{2}=0,90=90\%
\]

Đây là mô hình giả định **tải phân đều và chuyển hoàn toàn**, không phải tính toán chuẩn của OceanBase: latency, quorum traffic, leader placement, CPU limits và rebalance còn ảnh hưởng. Kết quả cho thấy cần headroom và failure drills.

### 22.3. Tính giá thực tế

Tổng chi phí có thể gồm:

| Hạng mục | Điều cần tính |
| --- | --- |
| Compute/instances | Số nodes, CPU/RAM/tenant resources, billing mode |
| Storage | Data, indexes, logs, compression, replicas, reserve |
| Database proxy | ODP managed instance hoặc proxy nodes nếu tính riêng |
| Backup/restore | Capacity, backup log, archive/cross-region/retention |
| Network | VPC endpoints, cross-AZ/region egress, connectivity |
| Migration/OMS | Migration tasks, CDC, source/target double-run |
| Monitoring/diagnostics | Logs, metrics, auditing, retention |
| HA/DR | Secondary cluster/region và replication |
| Engineering | Schema design, migration, tuning, incident response |

**Không so giá OceanBase bằng “một node” với một RDS primary/standby** mà bỏ replicas, proxy, backup và DR. Ngược lại, đừng kết luận OceanBase đắt hơn nếu workload phải tốn nhiều sharding servers/proxies tự quản trị ở phương án khác.

### 22.4. Cost per transaction

Có thể dùng:

\[
CostPerMillionTxns=
\frac{TotalCost_{\text{period}}}
{SuccessfulCommittedTransactions/10^6}
\]

Nhưng chỉ có ý nghĩa khi SLO, tính nhất quán, khả năng phục hồi và data retention tương đương. Một cấu hình rẻ nhưng p99 timeout cao hoặc không thể restore không phải lựa chọn tối ưu.

## 23. Benchmark OceanBase theo workload thật

Benchmark phải giữ nguyên **SQL pattern, transaction boundaries, concurrency và dữ liệu thử đại diện**. Một benchmark SELECT 1 với QPS rất cao không đo được chi phí phân tán khi join và commit transaction nhiều partitions.

### 23.1. Các kịch bản nên benchmark

| Bài | Mẫu SQL | Metric quan trọng |
| --- | --- | --- |
| Point lookup | SELECT theo full partition + primary key | p50/p95/p99 latency, QPS |
| Point update | UPDATE row theo PK | TPS, commit latency |
| Multi-row single-partition txn | INSERT order + items cùng customer_id | TPS, lock waits |
| Cross-partition txn | UPDATE nhiều accounts/SKUs | Commit p95/p99, retries |
| Scatter query | SELECT thiếu partition predicate | CPU/RPC, scanned partitions |
| Reporting | GROUP BY/joins trên nhiều partitions | Memory, execution time, spill |
| Hot key | Rất nhiều updates cùng ID | Lock contention, saturation |
| Mixed workload | OLTP và batch/reporting đồng thời | SLO interference và tenant isolation |
| Failover test | Mất một node test hợp lệ | Reconnect time, errors, RPO/RTO |
| Rebalance | Scale out tenant/cluster sandbox | Migration latency, resource overhead |

### 23.2. Mô hình lượng tải

Giả sử 10.000 requests/giây, mỗi request tạo trung bình 2 SQL statements, trong đó 15% yêu cầu transaction cross-partition:

\[
StatementRate=10.000\times2=20.000\ \text{statements/s}
\]

Nếu 15% requests là cross-partition:

\[
CrossPartitionRequests=10.000\times0,15=1.500\ \text{req/s}
\]

**Không thể từ đây suy ra chính xác CPU hoặc số nodes cần mua**. Cần transaction sizes, RPCs, keys, lock contention, data locality, replica count, I/O và commit protocol. Các con số là ví dụ để lập benchmark workload.

### 23.3. Benchmark an toàn

1. Dùng **tenant/cluster sandbox** hoặc môi trường staging đã được cho phép.
2. Tạo dữ liệu thử, không dùng thông tin cá nhân/thanh toán thật.
3. Giới hạn test duration, concurrent clients, tổng DB writes và ngân sách.
4. Không chạy DELETE/TRUNCATE trên bảng production.
5. Đo baseline trước khi thay partition/index/scale.
6. Chỉ đổi một biến chính mỗi vòng (schema, node count, concurrency).
7. Quan sát cả proxy, OBServer, network, CPU, memory, disk, log/compaction và p99.
8. Ghi engine version, mode, topology, tenant resources, workload và ngày thử.
9. Kết thúc bằng kiểm thử integrity và cleanup dữ liệu thử.
10. Không khẳng định benchmark synthetic đạt QPS đó sẽ áp dụng cho application thật.

## 24. Monitoring, tracing và vận hành sự cố

### 24.1. Tối thiểu trên dashboard

**Application layer:**
- Request throughput, error rate, p95/p99.
- JDBC pool active/idle/pending, timeouts và new connection failures.
- Transaction commit retries, deadlocks và idempotency collisions.
- Business counters: đơn trùng, thanh toán lỗi, dữ liệu lệch.

**OceanBase/ODP:**
- Tenant CPU/memory/IOPS, disk usage và log disk headroom.
- SQL QPS/TPS, slow queries, latency percentiles.
- Transaction lock waits/conflicts/deadlocks.
- Partition/tablet skew, hot log stream leaders.
- Replication lag/state, leader elections, quorum health.
- ODP connections/latency/errors và route mismatch.
- Backup/restore status, CDC/migration lag.
- Compaction/memtable pressure và resource rebalance status.

**Infrastructure:**
- VPC latency, network errors, Security Group changes.
- Storage space, disk health, availability by zone.
- RAM/account changes, KMS/secret expiry.
- Provider service notices, Marketplace support and incident channels.

### 24.2. Ghi truy vết SQL

Trong Spring Boot, log nên có:
- Correlation/request ID, transaction ID nếu phù hợp.
- Query class hoặc fingerprint, không log thông tin nhạy cảm nguyên văn.
- Endpoint/tenant logic, pool metrics, error code.
- Duration và retry count.
- Partition key hiện diện/không (khi là metadata không nhạy cảm).
- Statement execution vs commit time.

Không log parameter chứa số thẻ, mật khẩu, token, thông tin định danh cá nhân hoặc dữ liệu khách hàng chỉ để debug.

### 24.3. Bảng triệu chứng

| Triệu chứng | Giả thuyết | Cách xác minh |
| --- | --- | --- |
| p99 tăng khi scale nodes | Rebalance, leader movement, cache cold | Rebalance events, node metrics |
| Một partition CPU cao | Hot key/skew | Top partitions, query key distribution |
| UPDATE bị lock wait | Contention ở row/transaction | Lock stats, transaction duration |
| Query theo order_id rất chậm | Thiếu customer_id/partition pruning | EXPLAIN, index access |
| DB tổng CPU thấp nhưng API chậm | ODP, network, pool exhaustion, locks | Pool metrics/ODP latencies |
| Failover gây 500/timeout | Connection stale, retry policy sai | Node election events, JDBC errors |
| Read sau write thấy giá trị cũ | Read consistency/replica routing/transaction | Isolation, read settings, topology |
| OLAP làm OLTP chậm | Cạnh tranh tenant resources | Tenant CPU/memory/I/O, query classes |
| Migrate xong dữ liệu lệch | CDC lag, DDL drift, lọc sai | Row counts/checksums, task logs |
| Backup pass nhưng restore fail | Thiếu logs/permissions/storage/quota | Restore drill và backup chain |
| DB 403/timed out | Network/allowlist/TLS/role/credential | VPC/endpoint, DNS, SQL auth |
| Storage tăng quá dự kiến | Logs, indexes, replicas, retention | Per-tenant storage breakdown |
| Connection tăng khi autoscale ACK | Nhiều Pods × pool size | Connections limit, Hikari metrics |
| Query timeout khi cross-zone | RTT/quorum/network | Network latency, leader locality |
| Old managed portal không mua mới được | Kênh ApsaraDB cũ đã chuyển | Kiểm tra Marketplace/nhà cung cấp |

### 24.4. Sơ đồ điều tra

~~~mermaid
flowchart TD
    A["Ứng dụng chậm hoặc giao dịch lỗi"] --> B{"Có thay đổi app/schema/cluster gần đây?"}
    B -->|Có| C["So sánh release, migration, rebalance events"]
    B -->|Không| D{"DB có đủ quorum/healthy replicas?"}
    C --> D
    D -->|Không| E["Failover runbook, provider incident"]
    D -->|Có| F{"Lỗi ở app pool/ODP/network?"}
    F -->|Có| G["Connection metrics, route, TLS, retry"]
    F -->|Không| H{"SQL/partition hot hoặc lock contention?"}
    H -->|Có| I["EXPLAIN, workload skew, index/transaction scope"]
    H -->|Không| J["Resource pressure, storage/log/compaction, downstream"]
    E --> K["Verify SLO/data integrity"]
    G --> K
    I --> K
    J --> K
~~~

## 25. Bài thực hành A: partitions và locality

**Môi trường:** Tenant MySQL-compatible **sandbox** trên OceanBase self-managed hoặc dịch vụ managed mà người học được cấp quyền. Không dùng quyền sys tenant của production.

### 25.1. Chuẩn bị

- Xác nhận provider/kênh và database version.
- Tạo một database sandbox, DB user hạn chế quyền.
- Ghi private endpoint/port, mode, tenant name.
- Có app/test client truy cập qua VPC/VPN được phép, không mở public broad CIDR.
- Ghi baseline quota/giá trước khi tạo resources.
- Có quyền tạo/drop **chỉ các bảng test** được cho phép.

### 25.2. Các bước

1. Tạo bảng **orders** với HASH(customer_id) PARTITIONS 16.
2. Tạo **order_items** tương ứng trong sandbox.
3. Seed dữ liệu test có customer_id phân bố đều.
4. Thử SELECT với đầy đủ customer_id, order_id.
5. Thử SELECT chỉ có order_id.
6. Chạy EXPLAIN hai truy vấn và ghi số partitions/scan/operators.
7. Thử UPDATE một đơn có transaction explicit, kiểm tra commit/rollback.
8. Thử query tổng hợp theo created_at toàn bảng.
9. Đo latency và CPU/IO cho mỗi loại.
10. Viết nhận xét: có phải index/query mới giải quyết scatter hay phải thay schema?

### 25.3. Kết quả cần nộp

| Test | Predicate | Số partition được scan | p95 latency | Nhận xét |
| --- | --- | --- | --- | --- |
| Point query | customer_id + order_id | ... | ... | ... |
| Lookup thiếu key | order_id | ... | ... | ... |
| Range by customer | customer_id + created_at | ... | ... | ... |
| Reporting | created_at | ... | ... | ... |

**Không điền trước số đo hoặc số partitions nếu chưa xem execution plan thực**. Điều kiện optimizer/plan cache và stats có thể làm kết quả khác mô tả lý thuyết.

## 26. Bài thực hành B: thiết kế và kiểm thử distributed transaction

### 26.1. Bài toán

Một đơn hàng cần tạo order, order_items và ghi một entry ledger cho tài khoản khác. Thiết kế transaction bảo vệ tính nhất quán, đồng thời giảm giao dịch qua nhiều partitions khi có thể.

### 26.2. Các câu hỏi phải trả lời

1. Bảng nào được partition theo customer_id và bảng nào theo account_id?
2. Có thể đảm bảo order và items cùng một partition/log stream không? Nếu không, cần kiểm tra gì?
3. Nếu ledger và orders ở hai partitions, commit coordinator cần làm gì?
4. Nếu client timeout sau COMMIT, làm sao tránh tạo đơn/ledger entry lần hai?
5. Nếu external payment gateway trả timeout, DB rollback có tự hủy khoản charge không?
6. Nếu một node mất, transaction in-flight có cần retry không?
7. Nếu isolation tăng lên Serializable, lock/conflict impact có gì?
8. Chứng minh invariant bằng truy vấn/audit nào?

### 26.3. Test có kiểm soát

- Chạy transaction với hai test accounts, trong một tenant.
- Mô phỏng một statement lỗi trước COMMIT, xác minh không có partial writes.
- Retry cùng idempotency key và xác minh không tạo duplicate.
- Đo p95 transaction duration ở single-partition và cross-partition cases.
- **Không chủ động kill node hoặc cắt mạng production**. Nếu muốn chaos/failover, chỉ thao tác trên sandbox và theo khả năng provider cho phép.

## 27. Bài thực hành C: migration và restore

### 27.1. Migration MySQL → OceanBase (sandbox)

1. Tạo schema MySQL nguồn và MySQL-compatible tenant đích.
2. Chuẩn bị 10.000 records giả, trong đó có NULL, Unicode, decimals và timestamps.
3. Chạy compatibility assessment cho DDL/data types.
4. Chạy schema + full data migration bằng công cụ được hỗ trợ.
5. Tạo writes mới ở source; quan sát incremental sync/CDC nếu môi trường hỗ trợ.
6. So row counts, keyed hashes hoặc business aggregate invariants.
7. Chuyển một ứng dụng test sang ODP/target endpoint.
8. Đo SQL plan/p95 và khả năng rollback.
9. Nếu rollback sau target writes, lập kế hoạch reverse sync/reconciliation trước.
10. Dọn resources theo chính sách sandbox, không xóa dữ liệu gốc không được phép.

### 27.2. Backup/restore drill

1. Có backup hợp lệ và kế hoạch restore của provider.
2. Chọn **restore target riêng**, đủ disk/quota và network.
3. Chọn point-in-time hoặc backup set được hỗ trợ.
4. Chạy restore, đo thời gian.
5. Kiểm tra users, schema, record count và test queries.
6. Kết nối app test tới restore target.
7. Ghi RPO/RTO đo được, không suy từ thông số quảng bá.
8. Đánh giá backup chain/retention và kế hoạch sự cố cả region.

## 28. Case study: nền tảng thương mại điện tử đa cửa hàng

### 28.1. Bối cảnh

Một công ty cung cấp API cho:
- **2.000 merchants**.
- **5 triệu đơn/ngày**, tăng mạnh vào giờ khuyến mãi.
- Spring Boot pods trên ACK, product media trên OSS.
- Phân tích doanh thu gần thời gian thực.
- Yêu cầu không tạo trùng đơn khi client retry.
- Kế hoạch chịu lỗi một AZ và có DR/restore.
- Muốn giảm tự quản trị sharding MySQL.

### 28.2. Lựa chọn kiến trúc

~~~mermaid
flowchart TD
    USER["Client mobile/web"] --> ALB["ALB"]
    ALB --> API["Spring Boot / ACK"]
    API --> ODP["ODP private endpoint"]
    ODP --> OB["OceanBase MySQL-compatible tenant"]
    OB --> P["orders/order_items partitions"]
    API --> OSS["OSS images / invoices"]
    OB --> CDC["CDC / OMS / analytics integration"]
    CDC --> REPORT["Reporting/warehouse nếu cần"]
    OB --> BK["Backup, logs, restore plan"]
~~~

**Quyết định thiết kế:**
1. Dữ liệu đơn hàng trong một/nhóm tenants phù hợp SLO/isolation.
2. Tables orders và items partition theo customer_id nếu pattern đọc theo customer.
3. Với merchant có hotspot, thử nghiệm thêm phân phối hoặc isolate tenant.
4. Dùng global index có chọn lọc cho order_id lookup khi thiếu customer_id.
5. Dùng idempotency table cho create-order retries.
6. Phân tách event delivery khỏi DB transaction bằng outbox.
7. Đặt ODP private endpoint qua VPC và TLS.
8. Quản trị capacity nhiều zones, budget và failover.
9. Dùng OMS migration với CDC và kế hoạch cutover/rollback.
10. Dùng backup/PITR và DR drill định kỳ.

### 28.3. Không bắt đầu bằng 1000 partitions vì “càng nhiều càng tốt”

Số lượng partition hợp lý phụ thuộc dữ liệu, nodes, stats, scheduling overhead, query plans, rebalancing và engine version. Quá ít partition có thể tạo hotspot; quá nhiều có thể tăng metadata, planning và maintenance cost. **Benchmark 16, 64, 128 hoặc cấu hình phù hợp trong sandbox** theo workload thật trước khi chọn.

### 28.4. Các chỉ số thành công

- Orders committed đúng; duplicate order rate gần 0 theo business invariant.
- p95/p99 create-order latency dưới SLO đã duyệt.
- Không còn full-partition scans bất ngờ trên hot API.
- DB/ODP còn headroom trong peak và failover.
- CDC lag và reporting freshness phù hợp.
- Backup success và restore tested theo RPO/RTO.
- Chi phí theo successful transaction và data volume chấp nhận được.

## 29. So sánh nhanh: RDS MySQL, PolarDB và OceanBase

| Tiêu chí | RDS MySQL | PolarDB for MySQL (tùy edition) | OceanBase Database |
| --- | --- | --- | --- |
| Kiến trúc cơ bản | Managed MySQL primary/standby và read replicas theo cấu hình | Cloud-native database, compute/storage theo kiến trúc PolarDB | Shared-nothing distributed SQL, replicas/partitions |
| Mở rộng reads | Read replicas | Read scaling theo cluster/edition | Phân phối workload và routing theo topology |
| Mở rộng writes | Thường tập trung vào writer, cần sharding nếu quá tải | Tùy product/edition; không tự khẳng định multi-writer | Writes trên nhiều partitions/leaders |
| ACID trên nhiều partitions | Một MySQL instance có transaction; cross-shard app phải điều phối | Theo transaction scope/edition | Distributed transactions trong tenant |
| Partition design | MySQL partitioning và app sharding | Tùy DB/feature | Partition/tablet/log stream là kiến trúc cốt lõi |
| Failure domains | Managed HA theo SKU | Cluster HA theo SKU | Quorum, zone placement và topology theo cấu hình |
| Vận hành | Đơn giản hơn cho workload vừa | Managed có khả năng mở rộng mạnh, tính năng đa dạng | Cần hiểu tenant, locality, ODP, partition và consensus |
| Vendor/channel 2026 | Alibaba Cloud service | Alibaba Cloud service | OceanBase Cloud qua Marketplace; ApsaraDB channel cũ đang rút |
| Khi cân nhắc | Đơn giản, MySQL tương thích cao | Scale/HA cloud-native theo feature phù hợp | Distributed OLTP, multi-tenancy, distributed ACID và HTAP phù hợp |

Không xếp hạng hiệu năng tuyệt đối giữa ba sản phẩm nếu thiếu version, instance specs, workload, region và kết quả benchmark. “Distributed SQL” có thể giải quyết nhiều vấn đề nhưng tăng độ phức tạp và footprint tối thiểu.

## 30. Các ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “OceanBase là một MySQL có thêm replicas” | Đây là distributed SQL engine có cluster/tenant/partition/consensus |
| “Nhiều nodes chắc chắn tăng tốc mọi truy vấn” | Phụ thuộc partition distribution, hotspots, locks và SQL plans |
| “Paxos 3 replicas luôn chịu được mọi loại sự cố” | Majority 2/3 chịu tối đa một voting replica lỗi trong nhóm |
| “Replication là backup” | DELETE/corruption logic cũng được nhân bản; cần backup/restore |
| “Zone luôn bằng Alibaba Cloud AZ” | Zone là logical placement/fault domain; mapping tùy deployment |
| “Tạo một tenant cho từng user SaaS là tối ưu” | Tenant có overhead và quotas; nhiều business tenants có thể chung tenant |
| “Partition key không ảnh hưởng SQL application” | Predicate thiếu key gây scatter, indexes/uniqueness bị ảnh hưởng |
| “Local unique(order_id) bảo đảm global uniqueness” | Nếu partition theo customer_id, phải xem rule local/global unique |
| “Global index miễn phí vì đã có nhiều node” | Tốn RPC, write amplification, storage và distributed coordination |
| “Chung HASH key là hai bảng ở cùng node” | Cần xem placement/tablegroup/partition topology thật |
| “Một transaction trên hai tenants luôn ACID” | Transaction support thường trong tenant, cross-tenant cần thiết kế riêng |
| “Follower read lúc nào cũng mới nhất” | Read consistency theo mode/config, không tự giả định strong |
| “ODP tự tối ưu tất cả SQL cross-partition” | ODP định tuyến, không thay schema/index/query design |
| “MySQL-compatible là không cần migration test” | DDL, SQL semantics, driver/permissions vẫn cần assessment |
| “Failover tự hồi phục mọi request” | Client pool/retry/idempotency vẫn quan trọng |
| “Backup job thành công là đã có DR” | Phải thử restore và application cutover theo RTO |
| “ApsaraDB for OceanBase mua mới trên cổng cũ như trước” | Theo thông báo, kênh cũ đang retired; mua OceanBase Cloud qua Marketplace |
| “OceanBase deprecated nghĩa công nghệ ngừng phát triển” | Nhãn Deprecated chỉ gắn với kênh sản phẩm ApsaraDB cũ |

## 31. Checklist quyết định trước production

- [ ] Đã đo workload thật: TPS/QPS, read/write ratio, p95/p99, data distribution.
- [ ] Có lý do rõ vì sao RDS/PolarDB/vertical scale không đủ.
- [ ] Đã kiểm tra kênh OceanBase Cloud/Marketplace, edition, region, SLA và chi phí.
- [ ] Không sử dụng quy trình mua mới ở ApsaraDB for OceanBase cũ trong năm 2026.
- [ ] Đã xác định OceanBase engine version và compatibility mode.
- [ ] Đã chọn topology zones/replica type/locality bảo đảm quorum theo yêu cầu.
- [ ] Đã thiết kế tenant resource pools, CPU/RAM/I/O và headroom khi failover.
- [ ] Đã review partition keys theo truy vấn phổ biến, skew và growth.
- [ ] Đã EXPLAIN các SQL hot path và kiểm tra partition pruning.
- [ ] Đã thiết kế primary/unique constraints và global index khi cần.
- [ ] Đã đo cross-partition transaction rate, locks và p99.
- [ ] Đã bảo vệ idempotency cho retry/timeout trong business transactions.
- [ ] Đã tách external side effects bằng outbox/saga khi cần.
- [ ] Có ODP/proxy HA, connection pool sizing và retry/backoff phù hợp.
- [ ] Ứng dụng ECS/ACK dùng endpoint private VPC/TLS và không chứa plaintext secret.
- [ ] Đã kiểm tra RAM, DB users, audit và least privilege theo tenant.
- [ ] Đã lên migration/CDC full+incremental và kiểm tra data consistency.
- [ ] Có cutover runbook và xác định rõ cách rollback sau writes ở target.
- [ ] Có backup/data+log retention, PITR và restore drills theo RPO/RTO.
- [ ] Có alerts cho quorum, leader election, node failure, disk/log disk, ODP.
- [ ] Có dashboard transaction/lock waits, SQL plan, partition hotspots và p99.
- [ ] Đã benchmark scale-out và sự kiện rebalance trong sandbox.
- [ ] Đã dự toán toàn bộ compute, replicas, backup, proxy, DR, migration, network.
- [ ] Có người chịu trách nhiệm vận hành, hỗ trợ, escalation và kiểm thử định kỳ.

## 32. Tài liệu tham khảo chính thức

**Kênh sản phẩm và quản lý trên Alibaba Cloud:**

1. [Alibaba Cloud service notice — ApsaraDB for OceanBase chuyển sang Marketplace](https://www.alibabacloud.com/en/notice/service_update_apsaradb_for_oceanbase_moving_to_alibaba_cloud_marketplace_435) — ngày 30/12/2024; timeline 2025–2027.
2. [Hướng dẫn đổi kênh quản lý OceanBase instances](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/oceanbase-switch-from-aliyun-official-website-channel-to-cloud-market) — mô tả migrate từ cổng sản phẩm cũ.
3. [ApsaraDB for OceanBase — Manage tenants](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/new-tenant) — tenant, resource unit và resource isolation; tài liệu legacy.
4. [ApsaraDB for OceanBase — Backup/restore](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/backup-and-restoration-overview) — data/log backup và restore; kiểm tra áp dụng theo managed edition.
5. [ApsaraDB for OceanBase — Migration overview](https://www.alibabacloud.com/help/en/apsaradb-for-oceanbase/latest/data-migration) — quy trình data transmission/OMS legacy.
6. [OceanBase Cloud Marketplace/channel](https://marketplace.alibabacloud.com/) — xác minh listing, điều khoản, giá, region và support hiện hành.

**Kiến trúc và phát triển OceanBase Database:**

7. [OceanBase Database architecture](https://docs.oceanbase.com/oceanbase-database/oceanbase-architecture) — shared-nothing, zone, tenant, OBServer, Paxos, log stream, transaction, GTS, ODP.
8. [OceanBase create table — MySQL mode](https://docs.oceanbase.com/oceanbase-database/V4.2.1-create-table-mysql-compatible-mode-develop) — PK và partitioning.
9. [OceanBase partitioned indexes](https://docs.oceanbase.com/oceanbase-database/V4.2.1-partitioned-index-mysql-compatible-mode) — local/global index và unique constraints.
10. [OceanBase partition operations](https://docs.oceanbase.com/oceanbase-database/V4.2.1-partition-operations-mysql-compatible-mode) — đổi partitioning scheme, add/drop/truncate partition.
11. [OceanBase Database Proxy](https://docs.oceanbase.com/odp) — ODP routing, connection management và HA.
12. [OceanBase Spring JDBC integration](https://docs.oceanbase.com/integrations-oceanbase-database/connect-to-oceanbase-by-using-spring-jdbc) — MySQL protocol, JDBC username/tenant/cluster và proxy port.

**Lưu ý phiên bản:** Tài liệu engine có thể đề cập **V5.0.1, V4.4.x hoặc V4.2.x**, trong khi managed service/Marketplace thực tế dùng phiên bản khác. **Không sao chép DDL hoặc một giới hạn tài nguyên từ version khác mà chưa thử trên tenant đích.** Tương tự, phần Console/giá của ApsaraDB for OceanBase cũ có thể không còn đúng cho OceanBase Cloud hiện tại.

**Kết luận:** OceanBase giải bài toán dữ liệu quan hệ phân tán bằng **shared-nothing cluster, phân vùng/tablet/log stream, multi-tenant resource isolation, Paxos quorum, distributed ACID và SQL compatibility**. Nhưng hiệu quả phụ thuộc thiết kế partition key, index locality, transaction boundaries, client retry, backup/restore và năng lực vận hành. Trong bối cảnh Alibaba Cloud năm 2026, cần đặc biệt phân biệt **công nghệ OceanBase** với **kênh ApsaraDB for OceanBase cũ đang được thay thế bằng OceanBase Cloud qua Marketplace**. Chỉ chọn OceanBase khi benchmark chứng minh lợi ích về quy mô, độ sẵn sàng, tính nhất quán và chi phí so với các phương án đơn giản hơn.
