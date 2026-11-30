# RDS high availability và cơ chế chuyển đổi khi có lỗi trên Alibaba Cloud

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích tính sẵn sàng cao (**High Availability – HA**) của **ApsaraDB RDS** và phân biệt **primary**, **secondary/standby**, **read-only instance**, **Cluster Edition**, **backup** và **disaster recovery (DR)**.
2. Chọn **Basic, High-availability hoặc Cluster Edition**, bố trí **single-zone/multi-zone** theo khả năng chịu lỗi và ngân sách của ứng dụng.
3. Mô tả đồng bộ dữ liệu **semi-synchronous/asynchronous**, cơ chế theo dõi lỗi, **automatic failover** và **manual primary/secondary switchover**.
4. Hiểu sự khác biệt giữa **RDS instance endpoint không đổi** và **kết nối TCP/JDBC đang tồn tại bị ngắt** khi vai trò primary thay đổi.
5. Thiết kế retry, **HikariCP connection pool**, timeout, idempotency và transaction handling trong ứng dụng **Spring Boot** để tiếp tục phục vụ khi RDS chuyển đổi.
6. Phân biệt **RTO/RPO, HA, multi-zone, cross-region DR, data backup, log backup và point-in-time recovery (PITR)**.
7. Sử dụng RDS console, CloudMonitor, switchover logs, database metrics và kiểm thử có kiểm soát để phát hiện và giảm gián đoạn.
8. Lập kế hoạch thí nghiệm manual switchover trên môi trường lab, có tiêu chí dừng, đo thời gian phục hồi, kiểm chứng dữ liệu và tính chi phí.

## 1. Bối cảnh: database Running chưa có nghĩa ứng dụng luôn kết nối được

Trong module **CLOUD_PROVIDERS_ALIBABA**, một website thương mại điện tử có API Spring Boot chạy trên ECS hoặc ACK, hình ảnh lưu OSS, request đi qua ALB và dữ liệu đơn hàng đặt trong **ApsaraDB RDS for MySQL/PostgreSQL**. Một nút database có thể gặp lỗi phần cứng, mất mạng, lỗi kernel, restart do vá bảo mật hoặc thay đổi cấu hình. Nếu chỉ chạy một DB node mà không có cơ chế dự phòng, website có thể ngừng xử lý thanh toán/đơn hàng cho đến khi DB phục hồi.

**High Availability (HA)** là thiết kế giảm gián đoạn dịch vụ khi một thành phần hỏng. Với RDS High-availability Edition, nền tảng quản lý **primary** và **secondary/standby**; dữ liệu được nhân bản theo mode hỗ trợ, hệ thống có thể đưa standby lên làm primary khi phát hiện lỗi. Tuy nhiên, HA không xóa bỏ mọi gián đoạn và **không thay thế backup, consistency ở ứng dụng hoặc disaster recovery liên Region**.

~~~mermaid
flowchart TB
    CLIENT["Client / Browser"] --> ALB["ALB / API Gateway"]
    ALB --> APP1["Spring Boot API - ECS/ACK AZ A"]
    ALB --> APP2["Spring Boot API - ECS/ACK AZ B"]
    APP1 --> ENDPOINT["RDS instance endpoint (DNS)"]
    APP2 --> ENDPOINT
    ENDPOINT --> PRIMARY["RDS Primary - Zone A\nĐọc và ghi"]
    PRIMARY --> REPL["Log replication\nsemi-sync hoặc async"]
    REPL --> STANDBY["RDS Secondary - Zone B\nStandby, không nhận SQL app"]
    HEALTH["RDS HA monitoring / failover"] -. "Promote khi primary lỗi" .-> STANDBY
    BACKUP["Data backup + log backup / PITR"] -. "Khôi phục lỗi logic" .-> PRIMARY
~~~

**Chú ý:** Đây là hình minh họa mô hình **High-availability Edition**, không phải mọi RDS edition hoặc mọi database engine đều có cùng topology. Nếu chọn **single-zone HA**, primary và standby có thể cùng AZ; lúc đó một sự cố toàn AZ vẫn có thể làm cả hai mất khả dụng.

### 1.1. HA giúp được điều gì?

- Giảm phụ thuộc vào một máy DB duy nhất khi hỏng node/hệ thống.
- Cho phép **automatic switchover** khi primary bị lỗi thuộc loại được RDS phát hiện.
- Hỗ trợ **planned maintenance** bằng chuyển vai trò trước/sau thay đổi khi sản phẩm và instance cho phép.
- Có thể bố trí primary và standby **khác AZ cùng Region** để giảm rủi ro mất một AZ.
- Giữ **logical database endpoint** của instance khi chuyển vai trò, giảm yêu cầu thay connection string thủ công.

### 1.2. HA không giúp được điều gì?

| Tình huống | HA có tự xử lý không? | Cần thêm gì? |
| --- | --- | --- |
| Primary node hỏng | Thường **có**, nếu HA và standby khỏe | Client reconnect + retry đúng |
| Mất cả Availability Zone | Có khả năng bảo vệ nếu cấu hình **multi-zone** | Test AZ failover và app đa AZ |
| Mất cả Region | **Không** đối với cặp primary/standby cùng Region | Cross-region DR, backup hoặc replication riêng |
| Xóa nhầm bảng bằng DROP TABLE | **Không**; lệnh có thể nhân sang standby | PITR/restore/backup độc lập |
| Ứng dụng gửi SQL sai phá dữ liệu | **Không** | Code review, migration, PITR, phân quyền |
| Database bị quá tải CPU/locks | Không tự giải quyết logic/queries | Tối ưu SQL, index, capacity |
| Kết nối TCP cũ khi switchover | Có thể đứt hoặc bị reset | Connection pool validation/reconnect |
| COMMIT thành công nhưng HTTP timeout | Không thể suy ra kết quả | Idempotency/reconciliation |
| Credential bị lộ | HA không chặn xóa/sửa trái phép | RAM, database grants, network, audit |
| Cần báo cáo đọc ở replica | HA secondary **không đọc được** | Read-only instance hoặc Cluster Edition |

**Nguyên tắc:** HA giải quyết **availability** ở hạ tầng DB, còn application consistency, recovery logic và compliance là các bài toán khác.

## 2. Chọn RDS edition phù hợp

### 2.1. Basic, High-availability và Cluster Edition

Theo tài liệu RDS MySQL 25/08/2026 và PostgreSQL/SQL Server năm 2026, các edition có đặc điểm khác nhau:

| Tiêu chí | **Basic Edition** | **High-availability Edition** | **Cluster Edition** |
| --- | --- | --- | --- |
| Kiến trúc | Một primary node, không có HA standby | Một primary + một standby | Primary và một/nhiều secondary tùy engine |
| Automatic primary/standby failover | **Không** theo kiểu cặp HA | **Có** | **Có** theo khả năng cluster |
| Standby có phục vụ ứng dụng? | Không có standby | **Không**: standby chuyên dự phòng | Một số secondary **đọc được** |
| Read scaling | Giới hạn | MySQL có thể gắn **read-only instances** riêng; tùy engine | Các readable secondary/RO endpoints theo engine |
| Mục tiêu thường gặp | Lab/dev, hệ thống ít quan trọng | Production OLTP cần tính sẵn sàng cao | Production cần HA và read scalability |
| Chi phí | Thường thấp hơn | Cao hơn Basic vì có HA | Tùy số node, disks và proxy |

**Không coi RDS High-availability standby là một read replica miễn phí.** Với RDS MySQL, standby **không thể kết nối và đọc trực tiếp**, dù có thể mua **read-only instance riêng** để mở rộng đọc. RDS SQL Server High-availability Edition cũng không cho application dùng standby làm read replica. Nếu cần secondary readable, kiểm tra **Cluster Edition** và tính năng engine cụ thể.

### 2.2. Đừng nhập nhằng giữa hai loại bản sao

~~~mermaid
flowchart LR
    PRIMARY["RDS MySQL Primary (RW)"] --> HA["HA Secondary\nStandby, không truy cập app"]
    PRIMARY --> RO1["Read-only Instance 1\nApplication SELECT"]
    PRIMARY --> RO2["Read-only Instance 2\nApplication SELECT"]
    APP["Application"] --> PRIMARY
    APP --> PROXY["Database Proxy\nRead/write splitting tùy cấu hình"]
    PROXY --> RO1
    PROXY --> RO2
~~~

**HA secondary** bảo vệ availability khi primary lỗi. **Read-only instances** chủ yếu tăng năng lực đọc và thường có **replication delay** riêng. Khi primary/secondary switchover, replication tới read-only instances có thể phải rebuild và **lag vài phút** theo tài liệu; đừng route truy vấn cần read-your-writes mạnh vào replica chưa bắt kịp.

### 2.3. Mỗi engine có khác biệt

- **RDS for MySQL:** High-availability Edition dùng một primary + secondary, có semi-sync/async; cho phép read-only instances riêng; MySQL Cluster Edition có các lựa chọn replication như MGR ở cấu hình tương thích.
- **RDS for PostgreSQL:** High-availability Edition có primary/standby; Cluster Edition có nhiều secondary readable và topology quản lý riêng. Cross-region DR có các sản phẩm/giải pháp riêng.
- **RDS for SQL Server:** High-availability Edition dùng primary/secondary, secondary không mở cho app; Cluster Edition có khả năng đọc trên secondary theo giới hạn engine/edition.
- **RDS for MariaDB:** Cần kiểm tra version/edition/topology theo bảng sản phẩm hiện hành, không copy nguyên mọi câu lệnh MySQL sang MariaDB.

Các giới hạn **engine version, minor engine version, disk type, Region và product edition** có thể khác nhau. Ví dụ lệnh SQL xác định primary ở MySQL không thể dùng nguyên trong PostgreSQL hoặc SQL Server.

### 2.4. Khi nào chọn HA thay vì Basic?

Với dữ liệu **đơn hàng, thanh toán, tồn kho**, nên đánh giá HA ngay từ thiết kế. Một cửa hàng có peak traffic cao không chỉ cần nhiều ECS sau ALB: nếu RDS Basic trở thành single point of failure, tăng API replicas không cứu được request ghi đơn hàng. Với bài lab hoặc dữ liệu có thể tái tạo, Basic giúp giảm chi phí nhưng người học phải nhận biết RTO và rủi ro.

## 3. Bố trí AZ: single-zone, multi-zone và giới hạn Region

### 3.1. Single-zone HA không giống multi-zone HA

| Kiến trúc | Primary | Secondary | Sự cố mà thiết kế bảo vệ tốt hơn |
| --- | --- | --- | --- |
| **Single-zone HA** | AZ A | AZ A | Một node/host trong AZ A bị hỏng |
| **Multi-zone HA** | AZ A | AZ B (cùng Region) | Sự cố node và **một AZ** trong điều kiện đáp ứng |
| **Cross-region DR** | Region A | Region B | Thảm họa Region A, yêu cầu failover riêng |

Theo tài liệu RDS MySQL High-availability Edition cập nhật **27/10/2026**, primary/secondary **có thể đặt cùng hoặc khác AZ**, nhưng **không đặt trực tiếp ở hai Region khác nhau trong một cặp HA**. Nếu mục tiêu là chịu được lỗi toàn Region, cần triển khai DR riêng.

~~~mermaid
flowchart TB
    subgraph REGION["Region Singapore"]
      subgraph ZA["AZ A"]
        APPA["API Pods/ECS-A"]
        DBP["RDS Primary"]
      end
      subgraph ZB["AZ B"]
        APPB["API Pods/ECS-B"]
        DBS["RDS Standby"]
      end
      DBP -- "Replication" --> DBS
      APPA --> EP["RDS endpoint"]
      APPB --> EP
      EP --> DBP
    end
    REGION -. "Cross-region backup / DR solution" .-> DR["Region Tokyo\nRDS DR / backups theo thiết kế"]
~~~

**Tránh nhầm RDS Multi-zone với Cross-region DR.** Multi-zone còn chia sẻ phạm vi quản trị/vùng địa lý **cùng Region**. Hệ thống phải có ứng dụng, networking, DNS, credentials và RDS DR ở Region khác mới có khả năng chuyển cả ứng dụng khi Region chính mất.

### 3.2. Application đa AZ cũng quan trọng

Nếu RDS HA ở AZ A/B nhưng Spring Boot chỉ có **một ECS ở AZ A**, lỗi AZ A vẫn làm API ngừng phục vụ dù DB đã failover sang AZ B. Cần:

1. ECS/ACK pods/ALB đặt ở nhiều AZ, cân bằng tài nguyên thực.
2. Connection tới **RDS internal endpoint** qua VPC, không hardcode private IP của node.
3. VPC, vSwitch, security group/whitelist, route và DNS đều hỗ trợ traffic từ AZ khác.
4. Capacity API đủ chịu lỗi mất một AZ theo SLO.
5. Application reconnect được tới DB tại vị trí primary mới.

### 3.3. Phân biệt HA với zone migration

**Primary/secondary switchover** đổi vai trò giữa hai node đã có. **Migrate Zone** là thao tác thay đổi nơi đặt node hoặc topology theo khả năng dịch vụ; có thể tạo instance/node mới, copy dữ liệu và có cutover riêng. Không dùng “Switch Primary/Secondary” như thể nó tự chuyển toàn bộ node sang AZ khác khi thiết kế ban đầu là single-zone.

## 4. Đồng bộ dữ liệu giữa primary và standby

### 4.1. Hai mode trong RDS High-availability

RDS MySQL High-availability Edition hỗ trợ **semi-synchronous** và **asynchronous** replication tùy version, disk type và parameter template. Mode ảnh hưởng write latency và nguy cơ mất những transaction cuối khi primary hỏng.

~~~mermaid
sequenceDiagram
    participant App as Spring Boot
    participant P as Primary
    participant S as Secondary
    App->>P: COMMIT transaction
    P->>S: Send binary log
    alt Semi-synchronous
      S-->>P: Acknowledge log received
      P-->>App: COMMIT success
      Note over P,S: Secondary chưa nhất thiết replay/apply xong
    else Asynchronous
      P-->>App: COMMIT success trước khi S ack
      S-->>P: Nhận log sau đó
      Note over P,S: Primary hỏng sớm có thể mất transaction chưa replicate
    end
~~~

| Mode | Khi nào primary trả COMMIT thành công? | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| **Semi-synchronous** | Sau khi standby xác nhận **nhận log** theo semantics hỗ trợ | RPO thường tốt hơn async | Tăng write latency, phụ thuộc tình trạng standby/network |
| **Asynchronous** | Sau khi primary hoàn tất local transaction, replication diễn ra sau | Ghi nhanh và không chờ standby | Có replication lag và nguy cơ mất những ghi cuối |

**Lưu ý quan trọng theo RDS MySQL docs:** Default parameter template có thể dùng **semi-sync**, nhưng khi standby/network replication bị gián đoạn, RDS có thể **degrade về asynchronous** để primary tiếp tục phục vụ. Do đó không tuyên bố **RPO = 0 tuyệt đối** chỉ vì đang dùng HA hoặc semi-sync.

### 4.2. Semi-sync không đồng nghĩa standby đã replay đầy đủ

Standby có thể xác nhận đã **nhận** log trước khi hoàn tất replay lên storage engine. Trong điều kiện bình thường hệ thống duy trì trạng thái để failover, nhưng mức cam kết durability/consistency cần xem tài liệu engine và mode thực. Đừng dùng phép đo replication lag của read-only replica để đại diện trực tiếp cho trạng thái HA standby.

### 4.3. MGR và Cluster Edition là mô hình khác

Ở những cấu hình **RDS MySQL Cluster Edition** tương thích, **MySQL Group Replication (MGR)** có thể dùng quorum/majority acknowledgments giúp bảo vệ consistency theo cơ chế nhóm node. Đây **không phải** replication mode chung cho mọi High-availability Edition. Chỉ bật khi edition/version/Region hỗ trợ và đã đánh giá trade-off latency, complexity và chi phí.

### 4.4. Kiểm tra replication mode trên console

Với instance được phép xem:

**RDS Console → Instances → chọn Region/instance → Service Availability → Availability Information → Data Replication Mode**.

Nếu cần đổi mode, kiểm tra điều kiện engine/disk/phiên bản và quy trình change; việc chuyển có thể ảnh hưởng write latency hoặc mức bảo vệ dữ liệu. Tránh “thử” đổi replication mode production trong giờ cao điểm.

### 4.5. Phân biệt ba khái niệm liên quan dữ liệu

| Khái niệm | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **HA replication** | Giúp có standby cho failover | Primary MySQL → secondary MySQL cùng Region |
| **Read replica replication** | Giảm tải SELECT | Primary → read-only instance |
| **Backup/PITR** | Trở về phiên bản dữ liệu của quá khứ | Khôi phục trước khi chạy DELETE sai |

Nếu primary bị xóa dữ liệu bởi một lệnh SQL hợp lệ, HA replication sẽ giúp **replicate sự thay đổi xấu** sang secondary. Chỉ backup/PITR với retention được kiểm thử mới giúp phục hồi phiên bản trước thao tác sai.

## 5. Automatic failover: RDS phát hiện lỗi và chuyển vai trò ra sao?

### 5.1. Những sự kiện có thể kích hoạt chuyển đổi

Theo tài liệu **Primary/secondary switchover reasons (20/06/2026)**, RDS MySQL có thể chuyển đổi primary/standby do:

1. **Primary node failure:** tiến trình hoặc máy chủ chính không thể phục vụ theo điều kiện kiểm tra.
2. **Bảo mật/maintenance:** nền tảng áp dụng bản vá để giảm rủi ro; có thể chuyển đổi trong maintenance window.
3. **Emergency maintenance:** lỗi nghiêm trọng có thể yêu cầu chuyển đổi khẩn cấp, không nhất thiết chờ lịch bảo trì.
4. **Manual switchover:** người quản trị được cấp quyền thực hiện chuyển đổi chủ động, ví dụ kiểm thử HA hoặc giảm rủi ro trước một thay đổi.

Đây là các **nguyên nhân** chuyển đổi, không phải một lời hứa mọi dạng lỗi SQL, CPU cao hoặc deadlock ứng dụng đều kích hoạt automatic failover. Một database đang Running nhưng bị truy vấn xấu làm chậm toàn hệ thống thường cần xử lý performance, không chỉ dựa vào HA.

### 5.2. Chuỗi sự kiện khi primary hỏng

~~~mermaid
sequenceDiagram
    participant API as Spring Boot / HikariCP
    participant DNS as RDS instance endpoint
    participant OLD as Primary cũ
    participant STBY as Standby
    participant HA as RDS HA control
    API->>DNS: Connect to endpoint
    DNS-->>API: Route tới primary hiện tại
    API->>OLD: SELECT / INSERT / COMMIT
    Note over OLD: Primary gặp lỗi
    HA->>OLD: Detect failure
    HA->>STBY: Promote standby thành primary
    Note over API: SQL sessions cũ có thể đứt/reset/timeout
    HA-->>DNS: Endpoint được ánh xạ sang primary mới
    API->>DNS: Mở connection mới, resolve endpoint
    DNS-->>API: New primary (old standby)
    API->>STBY: Retry thao tác phù hợp
    STBY-->>API: Response
~~~

Thực tế HA controller có các bước health checks, quản lý storage/replication, promotion và rebuild standby phức tạp hơn sơ đồ. **Không có cam kết tất cả request được bảo toàn** trong thời điểm switchover. Hệ thống có thể phục hồi được endpoint nhưng các kết nối JDBC đang mở phải được xử lý.

### 5.3. Điều gì xảy ra với primary cũ?

Sau khi secondary trở thành **new primary**, primary cũ không được phép tiếp tục nhận ghi như primary song song trong trạng thái split-brain. RDS có quy trình khôi phục/rebuild node cũ thành standby hoặc cấu hình lại HA topology. Người dùng **không nên** tự định tuyến ứng dụng vào địa chỉ node cũ.

**Một thời điểm chỉ có một primary ghi** trong mô hình HA thông thường. Đừng tự xây một bộ DNS/IP thủ công cho phép hai DB nodes cùng nhận INSERT chỉ để “đảm bảo không gián đoạn”.

### 5.4. Chuyển đổi tự động có downtime không?

Theo tài liệu quản lý switchover RDS MySQL cập nhật **28/09/2026**, gián đoạn dịch vụ của một lần switchover thông thường **khoảng 15 giây hoặc ít hơn**, nhưng:

- Đây là **mốc điển hình được tài liệu nêu**, không phải upper bound tuyệt đối cho mọi failure.
- Sự cố nghiêm trọng có thể mất lâu hơn.
- Kết nối ứng dụng bị reset, DNS caching, connection pool validation và retry policy có thể làm **thời gian lỗi nhìn từ ứng dụng dài hơn** thời gian HA hoàn tất.
- Read-only instances có thể bị **replication lag vài phút** sau chuyển đổi.
- Một transaction dở dang có thể rollback hoặc có trạng thái commit chưa rõ với caller.

Ví dụ giả định:

~~~text
12:00:00  Primary bắt đầu gặp lỗi
12:00:03  HA xác định primary không khả dụng
12:00:11  Standby được promote, RDS endpoint hoạt động trở lại
12:00:12  Connection pool thử dùng connection TCP cũ -> lỗi
12:00:16  HikariCP tạo connection mới, SQL app chạy lại

Infrastructure failover: khoảng 11 giây
Application-observed outage: khoảng 16 giây
~~~

**Các timestamp trên là tình huống học tập**, không phải số đo hệ thống Alibaba Cloud hay cam kết SLA.

### 5.5. Endpoint không đổi, nhưng IP và session có thể thay

Một RDS High-availability instance có endpoint dạng:

~~~text
rm-example123.mysql.rds.aliyuncs.com:3306
~~~

Trong quá trình primary/secondary switchover:

- **RDS instance endpoint được giữ nguyên**, nên thường không phải chỉnh application database URL.
- **Underlying IP address có thể thay đổi**; không hardcode IP cũ trong Java, container image, /etc/hosts hoặc hệ thống DNS riêng.
- TCP socket đến primary cũ có thể bị reset, timeout hoặc giữ trạng thái lỗi.
- Session state, temporary tables, prepared statements, locks và **uncommitted transactions** có thể mất.
- Connection pool phải phát hiện các connection hỏng và tạo connection mới.

Sử dụng **DNS endpoint của RDS**, đúng VPC/private endpoint và port do console cung cấp. Không dựa vào việc endpoint không đổi để kết luận **mọi SQL request sẽ tự chạy tiếp**.

### 5.6. Endpoint khác với database proxy endpoint

| Endpoint | Đích | Khi phù hợp |
| --- | --- | --- |
| **RDS instance internal endpoint** | Primary theo topology HA | OLTP từ ECS/ACK cùng VPC, phương án đơn giản |
| **RDS public endpoint** | RDS qua địa chỉ công khai nếu mở | Chỉ khi cần và đã kiểm soát truy cập; tăng exposure |
| **Database proxy endpoint** | Lớp proxy trước RDS primary/read-only instances | Read/write splitting, quản lý connection, một số tính năng persistent connection |
| **Read-only instance endpoint** | Replica đọc riêng | Query không yêu cầu dữ liệu ngay sau write |

**Database proxy không thay thế hoàn toàn application retry và transaction logic.** Các tính năng proxy hỗ trợ liên quan đến edition, engine version, proxy type/version và storage type. Không tự chuyển production sang proxy vì nghĩ chắc chắn hết timeout, cần test workload và giới hạn.

## 6. Manual primary/secondary switchover: diễn tập và thay đổi có kế hoạch

### 6.1. Manual switchover dùng để làm gì?

Manual switchover chủ yếu dùng cho:

- **HA drill** xác minh Spring Boot reconnect và lỗi giao dịch.
- Kiểm tra tác động của chuyển vai trò giữa hai AZ.
- Chuyển đổi chủ động trong change window phù hợp với yêu cầu bảo trì hoặc vận hành.
- Đánh giá readiness của service khi primary hiện tại trở thành standby.

**Không làm manual switchover để tối ưu query chậm do thiếu index**: dữ liệu và SQL plan có thể vẫn chậm sau khi đổi node, đồng thời gây gián đoạn không cần thiết.

### 6.2. Điều kiện cần trước khi thao tác

1. Instance thuộc **High-availability/Cluster/Enterprise Edition** được hỗ trợ, không phải Basic.
2. Standby/replication/instance status đang khỏe theo console.
3. Chọn **Region, instance ID và môi trường** chính xác; có quyền RAM và change approval.
4. Có **backup gần nhất, log backup/PITR** và ít nhất một phương án khôi phục ứng dụng/transaction.
5. Ứng dụng có **retry đúng, idempotency**, pool validation và monitoring.
6. Đã thống nhất **maintenance window, người giám sát, tiêu chí dừng, rollback/cutover**.
7. Ghi lại baseline RDS CPU/QPS/latency, RDS endpoint, primary AZ, error rate ứng dụng và số connection.

### 6.3. Thao tác trong RDS console

Theo **Manage primary/secondary switchover (28/09/2026)**:

1. Vào **ApsaraDB RDS Console → Instances**.
2. Chọn đúng **Region**, mở **instance ID** được giao.
3. Vào **Service Availability**.
4. Trong **Availability Information**, chọn **Switch Primary/Secondary Instance**.
5. Chọn thời điểm chuyển đổi theo chính sách và xác nhận.
6. Theo dõi **Primary/Secondary Switching Logs**, instance status và hiệu năng ứng dụng.

Khi switchover đang diễn ra, một số thao tác như quản lý database/account hoặc chỉnh network type có thể không thực hiện được. **Không liên tiếp bấm chuyển đổi** nếu đang thấy service delay; kiểm tra event/log trước.

Với **Cluster Edition**, một số thao tác cũng có thể thực hiện từ topology management. Các tên menu có thể thay đổi theo engine/console, nên cần xác minh trên instance thật.

### 6.4. Có thể tạm tắt automatic switchover không?

RDS MySQL cho phép **temporarily disable automatic switchover** trong một số trường hợp đặc biệt, chẳng hạn chiến dịch bán hàng lớn muốn tránh chuyển đổi không dự kiến. Tuy nhiên việc này **làm tăng nguy cơ downtime nếu primary hỏng**. Chỉ dùng với:

- Quyết định được phê duyệt và ghi rõ rủi ro.
- Thời gian hiệu lực ngắn, có cảnh báo và người chịu trách nhiệm.
- Kế hoạch **bật lại** và kiểm tra trạng thái.
- Không dùng như “cách tối ưu HA” thường trực.

Với một service cần uptime liên tục, ưu tiên làm ứng dụng **chịu được switchover** hơn là tắt khả năng tự chữa lỗi.

## 7. Spring Boot và JDBC: thiết kế chịu được failover

### 7.1. Connection pool không phải phép màu

Trong Spring Boot, **HikariCP** thường quản lý database connections. Pool giảm chi phí mở socket, nhưng connections đang trỏ vào old primary có thể không còn dùng được sau switchover.

Khi dùng một connection hỏng, ứng dụng có thể gặp:

~~~text
Communications link failure
SQLTransientConnectionException
Connection is not available, request timed out
Connection reset
Read timed out
SQLSTATE 08xxx
~~~

Các mã lỗi cụ thể phụ thuộc MySQL Connector/J, PostgreSQL JDBC, SQL Server driver và vị trí lỗi. **Không retry mọi SQLException** vì có những lỗi không thể sửa bằng retry như SQL syntax error, authorization error hoặc constraint violation.

### 7.2. Cấu hình datasource minh họa với RDS MySQL

Giả sử RDS internal endpoint, ứng dụng trong VPC hợp lệ; thông tin đăng nhập được cung cấp từ **Secret/KMS/secure environment mechanism**, không ghi cố định vào Git.

~~~yaml
# application.yml minh họa cho Spring Boot + MySQL Connector/J.
# Thay endpoint, database và credentials bằng cấu hình bảo mật thực tế.
spring:
  datasource:
    url: jdbc:mysql://rm-example123.mysql.rds.aliyuncs.com:3306/shopdb?connectTimeout=2000&socketTimeout=60000&tcpKeepAlive=true
    username: shop_app
    hikari:
      pool-name: shop-rds-pool
      maximum-pool-size: 10
      minimum-idle: 2
      connection-timeout: 3000
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1800000
      keepalive-time: 120000
  jpa:
    open-in-view: false
~~~

**Chú ý quan trọng:**

- Mật khẩu không được khai báo trong ví dụ; phải cấp qua **Secret manager/biến môi trường bảo mật/credential provider** phù hợp.
- **connectTimeout/socketTimeout** của **MySQL Connector/J** dùng đơn vị **milliseconds**, còn các giá trị Hikari minh họa cũng theo milliseconds.
- **connectTimeout** kiểm soát thiết lập kết nối, **socketTimeout** kiểm soát thời gian chờ đọc socket; chúng không tự đặt deadline nghiệp vụ cho toàn transaction.
- Các số **2s, 60s, pool size 10** là **cấu hình lab** để bắt đầu đo, không phải mặc định hoặc khuyến nghị cứng cho mọi OLTP.
- **maxLifetime** nên nhỏ hơn vòng đời kết nối mà database/network chủ động đóng, để pool thay kết nối trước khi bị đóng bất ngờ; tính toán dựa trên cấu hình RDS thật.
- Nếu bật TLS, cấu hình Connector/J **sslMode** và trust verification theo chính sách an toàn; không dùng chế độ bỏ kiểm chứng certificate để sửa lỗi failover.

### 7.3. Vì sao timeout của pool quan trọng?

Ví dụ:

~~~text
HTTP request timeout:     5 giây
Hikari connectionTimeout: 3 giây
JDBC connectTimeout:      2 giây
JDBC socketTimeout:      60 giây
~~~

Nếu SQL socket read thực sự bị treo đến **60 giây**, request HTTP đã timeout trước đó; thread JDBC vẫn có thể bị chiếm tài nguyên trừ khi application xử lý cancellation/deadline. Cần phối hợp:

- HTTP server request timeout/API gateway timeout.
- HikariCP connection acquisition timeout.
- JDBC connect/socket timeout.
- Database statement/query/transaction timeout.
- Deadline tổng và khả năng hủy request.

Không giải quyết HA chỉ bằng cách tăng **connectionTimeout** lên một phút, vì lúc RDS mất kết nối, web threads có thể bị giữ và làm toàn bộ API tắc nghẽn.

### 7.4. Pool validation và DNS sau chuyển đổi

HikariCP có thể loại bỏ connections đã chết khi trả về hoặc trong quá trình borrow/validation; database driver thường có cơ chế **Connection.isValid()**. Tuy nhiên:

- Kết nối đang nằm trong transaction có thể fail giữa câu SQL.
- Pool có thể mất thời gian mới phát hiện tất cả socket cũ.
- JVM DNS cache, resolver cache, OS network path và DNS changes có thể ảnh hưởng reconnect.
- RDS endpoint giữ nguyên tên nhưng private IP underlying có thể thay.
- Một pool quá lớn có thể tạo **connection storm** vào new primary khi toàn bộ API replicas reconnect đồng thời.

**Không hardcode IP RDS**; không tắt DNS caching toàn bộ bằng các thủ thuật cực đoan. Theo dõi **DNS resolution behavior** của JVM/driver và dùng endpoint chính thức; kiểm thử trên môi trường gần production.

### 7.5. Một request cần biết khi nào nên retry

| Loại lỗi | Có thể retry? | Điều kiện |
| --- | --- | --- |
| Cannot connect / SQLSTATE connection exception | Có thể | Có giới hạn, backoff/jitter, deadline |
| Connection reset trước khi gửi SQL | Thường có thể | Retry trên connection mới |
| Deadlock/serialization failure | Có thể retry **toàn transaction** | Logic đã idempotent và giới hạn số lần |
| Duplicate key/unique constraint | Không retry mù | Xác định request trùng/idempotency |
| Authentication/permission denied | Không | Sửa credential/grant |
| Syntax error/schema mismatch | Không | Sửa ứng dụng/migration |
| Timeout sau khi COMMIT có thể đã xảy ra | **Trạng thái chưa rõ** | Query idempotency record/DB state trước khi retry |

### 7.6. Điểm khó nhất: COMMIT outcome không chắc chắn

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Spring Boot
    participant DB as RDS Primary
    C->>API: POST /orders (idempotency-key=K)
    API->>DB: BEGIN + INSERT order(K)
    API->>DB: COMMIT
    DB-->>DB: Commit thành công
    Note over DB,API: Network/failover làm mất COMMIT response
    API-->>C: Timeout / 503
    C->>API: Retry POST /orders (K)
    API->>DB: SELECT order WHERE idempotency_key=K
    DB-->>API: Order đã tồn tại
    API-->>C: Trả cùng kết quả, không tạo order thứ hai
~~~

Nếu transaction **đã commit** rồi TCP reset trước khi application nhận ACK, việc retry **INSERT một order mới** có thể tạo duplicate order, duplicate payment hoặc duplicate invoice. Đây là lỗi nghiệp vụ nghiêm trọng hơn một HTTP 500.

Thiết kế idempotency ở DB:

~~~sql
-- DDL minh họa; chạy chỉ trên database lab.
CREATE TABLE orders_lab (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  customer_id BIGINT NOT NULL,
  idempotency_key VARCHAR(100) NOT NULL,
  status VARCHAR(30) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_orders_lab_idempotency (idempotency_key)
);
~~~

Flow an toàn:

1. Caller gửi **idempotency key** duy nhất cho một ý định tạo đơn.
2. Trong DB transaction, ghi key và dữ liệu order dưới **unique constraint**.
3. Nếu connection lost trước khi có kết quả COMMIT, **reconnect** rồi đọc lại theo key.
4. Nếu bản ghi đã tồn tại, trả **cùng kết quả** thay vì tạo bản mới.
5. Nếu chưa tồn tại, cân nhắc retry **toàn bộ transaction** với giới hạn, xử lý concurrent requests cùng key.
6. Với external payment, cần idempotency với **payment provider** hoặc outbox/saga; unique key ở DB **không đủ** để chống double-charge khi đã gọi external API trước khi commit.

Không cho rằng một thư viện retry tự biết SQL nào đã commit. **Ứng dụng chịu trách nhiệm kiểm soát side effects**.

### 7.7. Transaction boundaries, rollback và retry

Ví dụ không nên:

~~~text
BEGIN
UPDATE stock ...       -- success
DB connection reset
Retry riêng UPDATE ... -- Có thể chạy trong transaction khác hoặc double-decrement
COMMIT
~~~

Thay vào đó, nếu failure thuộc loại có thể retry:

- Để transaction lỗi **rollback** hoặc xác định kết quả.
- Mở một connection/transaction mới.
- Retry **toàn bộ đơn vị nghiệp vụ** được thiết kế idempotent.
- Dùng unique key/optimistic lock hoặc DB constraint để không mất consistency.
- Giới hạn retries và có backoff với jitter.
- Chuyển sang trạng thái **PENDING_RECONCILIATION** nếu COMMIT outcome không rõ.

Khi một Spring method có **@Transactional**, việc gọi lại nội bộ trong cùng object hoặc gắn @Retryable không đúng thứ tự AOP có thể làm transaction boundary khác dự kiến. Test integration bằng lỗi mạng/switchover thật trên môi trường lab; không chỉ unit-test exception giả.

### 7.8. Spring Boot readiness và overload khi failover

Nếu toàn bộ API pods coi **DB unavailable** là lý do liveness fail, Kubernetes có thể restart mọi Pod trong khi DB đang failover 15 giây. Điều này làm hệ thống phục hồi chậm thêm, gây connection storm. Khuyến nghị:

- **Liveness** đo tiến trình API có sống/không deadlock, không phụ thuộc trực tiếp mọi external dependency.
- **Readiness** phản ánh có đủ điều kiện xử lý request thiết yếu không; cân nhắc tránh gây thundering herd khi DB phục hồi.
- Circuit breaker cho những endpoint tùy chọn; trả **503 Retry-After** hoặc kết quả graceful nếu DB không khả dụng.
- Hạn chế concurrent reconnect attempts, jitter và request queue.
- Giám sát error budget, p95/p99 và số connections trở lại sau switchover.

**ALB/ACK HA và RDS HA phải cùng được thiết kế.** Dù backend pods còn Running, database failover vẫn có thể làm một số request trả 500/503 trong thời gian chuyển đổi.

## 8. Database Proxy và persistent connections: cải thiện nhưng có giới hạn

### 8.1. Vì sao cần một proxy?

**RDS for MySQL Database Proxy** là lớp trung gian với endpoint riêng, giúp quản lý front-end client connections và back-end DB connections. Tùy edition, engine/minor version, proxy type và cấu hình, proxy có thể cung cấp **read/write splitting, connection pooling và persistent connections** khi primary/secondary chuyển đổi.

~~~mermaid
flowchart TB
    API["Spring Boot app / HikariCP"] --> FRONT["RDS Database Proxy endpoint"]
    FRONT --> PROXY["Proxy frontend connection state"]
    PROXY --> PRIM["Primary RDS - RW"]
    PROXY --> READ["Read-only instances - RO"]
    PRIM --> STANDBY["HA standby - không nhận traffic app"]
    PROXY -. "Backend reconnect khi failover" .-> STANDBY
~~~

**Proxy không tạo một database backup và không phải HA standby.** Nó là một thành phần kết nối, có cấu hình/quota/chi phí riêng và vẫn phải được đo theo workload.

### 8.2. Persistent connections giữ cái gì?

Theo tài liệu **Configure persistent connections (12/10/2026)**, khi hỗ trợ, database proxy có thể **giữ front-end connection tới ứng dụng**, trong khi kết nối từ proxy tới old primary bị ngắt và được thiết lập lại tới new primary.

Trong một planned switchover:

1. Proxy bắt đầu chặn một số request mới trong thời gian chuyển đổi.
2. Chuyển backend connection sang primary mới.
3. Khôi phục các phần session state có thể hỗ trợ.
4. Client có thể tiếp tục dùng connection đến proxy nếu phiên làm việc đủ điều kiện.

Nhưng **proxy không thể giữ mọi transaction và session**. Các trường hợp bị giới hạn gồm:

- **Uncommitted transactions:** có thể bị ngắt/rollback.
- Result set đang trả dở, chưa gửi xong cho client.
- Sessions dùng temporary tables hoặc một số thao tác **LOAD DATA** / **CHANGE USER**.
- Binary log subscriptions hoặc session state đặc thù.
- Một số functions/cached values như **LAST_INSERT_ID(), ROW_COUNT()** có thể không giữ nghĩa như dự kiến.

**Cực kỳ quan trọng:** Khi **unplanned failover**, proxy không thể xác định chắc chắn **write request đã commit chưa**, nên persistent connection của **write requests không được bảo đảm**. Read requests có thể được phục hồi/chuyển tiếp nếu đáp ứng điều kiện. **Vì vậy vẫn cần idempotency và application error handling**.

### 8.3. General-purpose proxy và dedicated proxy

Theo tài liệu MySQL 2026:

| Loại database proxy | Persistent connections khi planned switchover | Khi unplanned failover |
| --- | --- | --- |
| **General-purpose proxy** | Có trong điều kiện engine/version hỗ trợ | **Không** có cùng đảm bảo persistent failover |
| **Dedicated proxy** | Có nếu đáp ứng | Hỗ trợ persistent connections ở các phiên bản/edition được nêu |

Persistent connections cho failover với dedicated proxy yêu cầu **proxy version 2.9.1 trở lên** và MySQL/edition/storage phù hợp. Planned switchovers có phạm vi hỗ trợ rộng hơn nhưng không áp dụng cho mọi engine/version. **Không tự coi proxy Basic/General-purpose là dedicated proxy có cùng tính năng**. Kiểm tra **Database Proxy → Persistent Connection** trong console; không thấy mục này có thể do instance chưa đủ điều kiện.

### 8.4. Read/write splitting và consistency

Nếu bật **read/write splitting**, proxy có thể route SELECT tới read-only instances:

- Read-after-write có thể nhận dữ liệu cũ nếu replica lag.
- Một transaction thường cần route phù hợp tới primary để giữ consistency.
- Khi primary failover, read-only replicas có thể tụt replication progress.
- SQL dùng session variables, temporary tables, stored procedures hoặc locking có thể ảnh hưởng tính đúng đắn của tách đọc/ghi.

Với trang **đặt hàng/thanh toán**, ưu tiên consistency cho các truy vấn kiểm tra đơn hàng ngay sau ghi. Không đưa toàn bộ SELECT đến read replica chỉ vì CPU primary cao; cần phân loại query theo **staleness tolerance**.

### 8.5. Cách đánh giá có nên dùng proxy

1. Kiểm tra edition, engine version, proxy version/type và tính năng đang available.
2. Đo baseline direct RDS endpoint: p95 latency, reconnect duration, SQL error count.
3. Bật database proxy trong lab, dùng **proxy endpoint** và thử cùng bộ request.
4. Diễn tập planned switchover khi không có transaction và khi có transaction in-flight.
5. Đo số read/write requests lỗi, transaction recovery, session state và chi phí.
6. Với dedicated proxy, thử workload tương thích với **persistent failover** theo hướng dẫn, **không mô phỏng phá primary bằng thao tác không được hỗ trợ**.
7. Chọn proxy nếu lợi ích về availability/read scaling/capacity vượt chi phí và complexity.

## 9. Đánh giá RPO, RTO và mức độ mất dữ liệu

### 9.1. Hai mục tiêu khác nhau

- **Recovery Time Objective (RTO):** thời gian tối đa chấp nhận để dịch vụ trở lại sau một sự cố.
- **Recovery Point Objective (RPO):** khoảng thời gian dữ liệu có thể bị mất so với thời điểm sự cố.

Ví dụ:

~~~text
12:00:00  Primary bị lỗi
11:59:58  Transaction cuối được standby xác nhận có dữ liệu
12:00:15  RDS new primary đã hoạt động
12:00:23  Spring Boot API reconnect và trả 200 ổn định

Observed DB promotion/recovery: ~15 giây
Observed app recovery:         ~23 giây
Potential last-write gap:       ~2 giây
~~~

**Đây là dữ liệu giả định để giải thích phép đo**, không phải RPO/RTO SLA của Alibaba Cloud. Trong tình huống semi-sync khỏe, mất mát có thể thấp hơn; khi mode degrade async hoặc lỗi nghiêm trọng, cần điều tra thời điểm commit và trạng thái replication.

### 9.2. Công thức đo availability và downtime

Một phép đo khả năng sẵn sàng theo thời gian quan sát:

\[
\text{Availability (\%)} =
  \frac{T_{\text{total}}-T_{\text{unavailable}}}{T_{\text{total}}}\times100\%.
\]

Ví dụ tháng 30 ngày có **43.200 phút**, tổng gián đoạn ứng dụng **20 phút**:

\[
\text{Observed availability} =
  \frac{43{,}200-20}{43{,}200}\times100\%
  \approx99.9537\%.
\]

Con số quan sát này **không tự tương đương SLA của RDS** vì còn bao gồm ALB, app, DNS, code lỗi, bảo trì và chính sách loại trừ SLA. Khi báo cáo RTO/RPO thực tế nên tách:

| Đại lượng | Cách đo |
| --- | --- |
| **Time to detect** | Từ lúc lỗi xảy ra đến khi monitor/controller phát hiện |
| **Time to promote** | Từ lúc phát hiện đến khi new primary sẵn sàng |
| **Time to reconnect** | Từ lúc endpoint sẵn sàng đến khi pool tạo connection tốt |
| **Application outage** | Từ request lỗi đầu tiên đến khi SLO phục hồi ổn định |
| **Last committed record observed** | Xác minh dữ liệu quan trọng sau failover |
| **RPO actual** | Khoảng cách với mốc dữ liệu trước sự cố theo nghiệp vụ |

Đặc biệt, **RPO đo bằng kết quả transaction**, không chỉ nhìn thông báo “Failover completed”. Nếu có payment/order ở thời điểm chuyển đổi, cần đối soát trạng thái bằng idempotency key và transaction audit.

### 9.3. SLO của API có thể khác DB HA thời gian chuyển đổi

Một RDS có thể promote thành công trong vài giây nhưng web vẫn lỗi thêm vì:

- DNS/IP caching trong JVM hoặc network.
- Pool còn chứa stale connections.
- Hàng nghìn API workers reconnect đồng loạt tạo kết nối quá mức.
- Các retries không có jitter gây thundering herd.
- App readiness sai hoặc Pod restart không cần thiết.
- Read replica lag khiến kiểm tra dữ liệu không nhất quán.
- Background queue chưa được drain và cache chưa được warm.

**Thiết kế/đo SLO ở phía người dùng cuối** thay vì chỉ đo trạng thái console RDS.

### 9.4. Khi nào HA chưa đủ cho RPO/RTO?

| Mục tiêu nghiệp vụ | Giải pháp cân nhắc |
| --- | --- |
| Chịu lỗi một DB node | RDS High-availability/Cluster Edition |
| Chịu lỗi một AZ | **Multi-zone** RDS và app/ALB đa AZ |
| Chịu lỗi một Region | **Cross-region DR** riêng, backup/replication được hỗ trợ |
| Khôi phục trước DELETE/DROP nhầm | PITR/log backup và kiểm thử restore |
| Giữ DB write request không trùng sau reconnect | Idempotency/unique constraints/transaction recovery |
| RPO thực sự bằng 0 cho mọi transaction | Kiểm tra kiến trúc durability và transaction/consensus chuyên biệt; không suy từ HA semi-sync |

## 10. Backup, PITR và cross-region disaster recovery

### 10.1. Backup khác HA standby

**HA secondary** nhận thay đổi của primary gần thời gian thực nhằm chuyển đổi nhanh khi node hỏng. Nếu ứng dụng chạy nhầm:

~~~sql
-- LỆNH NGUY HIỂM; KHÔNG CHẠY TRÊN DB THẬT.
-- DELETE FROM orders;
~~~

thì thay đổi này **có thể được replicate tới standby**. Không thể “chuyển sang secondary” để phục hồi hàng đã xóa nhầm.

**Backup** giữ bản dữ liệu ở thời điểm trước đó. Với RDS MySQL, **data backup** kết hợp **log backup/binlog** có thể cho phép **point-in-time recovery (PITR)** vào thời điểm trước khi xảy ra lỗi logic, khi nằm trong retention window.

### 10.2. Data backup, log backup và PITR

| Cơ chế | Phạm vi khôi phục | Yêu cầu |
| --- | --- | --- |
| **Data backup** | Một snapshot/backup set tại thời điểm tạo | Backup hoàn tất và còn retention |
| **Log backup** | Các giao dịch/thay đổi từ thời điểm backup | Có log chain liên tục và full backup gốc |
| **Point-in-time recovery** | Khôi phục tới thời điểm cụ thể trong cửa sổ hợp lệ | Full backup trước mốc và logs liên tục |
| **Cross-region backup** | Bản sao backup được lưu Region khác | Bật feature, chọn Region và retention |
| **DTS/DR replication** | Dữ liệu cập nhật sang DB ở địa điểm khác | Nhiều thành phần cấu hình, replication lag và cutover riêng |

Theo RDS MySQL **Configure a point-in-time recovery policy (08/06/2026)**, MySQL PITR có **Log Backup Retention Period** được hỗ trợ và backup dependency được quản lý để khôi phục trong cửa sổ tương ứng. Các instance cũ/mới và Region có lộ trình rollout tính năng khác nhau; xác minh tại console.

**Không xóa log backup** khi chưa biết RPO/retention. Nếu log backup bị tắt, thường chỉ còn khả năng restore tại các **data backup points**, không chọn được thời điểm bất kỳ giữa hai lần backup.

### 10.3. Quy trình cứu dữ liệu bị xóa nhầm

Giả sử thao tác lỗi lúc **15:02 UTC**:

1. Xác định thời điểm xảy ra và **ngừng các thao tác sửa/xóa tiếp theo** nếu có thể.
2. Kiểm tra retention và PITR có chứa **15:01:59 UTC** hay không.
3. Restore vào một **RDS instance mới/temporary/clone** theo khả năng engine/edition.
4. Dùng DB role chỉ đọc để kiểm tra record, schema, dữ liệu trước khi lỗi.
5. Chỉ migrate **bảng/dòng cần khôi phục** về hệ thống chính theo thủ tục dữ liệu, tránh ghi đè những giao dịch hợp lệ xảy ra sau 15:02.
6. Đối soát khóa chính/foreign keys, ledger/payment và audit logs.
7. Ghi postmortem và điều chỉnh quyền DELETE/schema migration.

**Không mặc định PITR sẽ khôi phục trực tiếp lên chính RDS primary đang phục vụ**. Nhiều luồng restore tạo **new instance** để bảo vệ dữ liệu hiện hành; việc copy lại cần quy trình riêng và có thể phát sinh phí.

### 10.4. Multi-zone HA và cross-region DR

~~~mermaid
flowchart TB
    subgraph R1["Region A: Production"]
      APP["ALB + ECS/ACK"]
      P["RDS Primary AZ A"]
      S["RDS Standby AZ B"]
      APP --> P
      P --> S
    end
    subgraph R2["Region B: Disaster Recovery"]
      APP2["Standby application stack"]
      DB2["RDS DR instance / restored DB"]
      APP2 --> DB2
    end
    P -. "DTS / DR data sync nếu hỗ trợ" .-> DB2
    P -. "Cross-region backup" .-> B["Backup storage in Region B"]
    B -. "Restore" .-> DB2
~~~

Hai chiến lược thường gặp:

**Cross-region backup:**

- Backup RDS tại Region A được sao chép sang Region B theo tính năng hỗ trợ.
- Khi Region A không khả dụng, tạo/khôi phục RDS mới ở Region B.
- RTO có thể dài hơn vì phải restore database và dựng ứng dụng.
- Phù hợp với workload chấp nhận dữ liệu cũ theo chu kỳ backup/retention.

**Cross-region synchronization/DR:**

- Dùng **DTS** hoặc tính năng DR/GAD tùy RDS engine và edition để có instance đích được đồng bộ liên tục.
- Có thể giảm thời gian chuẩn bị dữ liệu nhưng vẫn có **lag**, nguy cơ mất write mới chưa được replicate.
- Kích hoạt DR có thể cần chuyển endpoint/DNS và **fencing old primary**; không mặc định automatic như local HA.
- Phải thiết kế **failback** vì Region B có thể có dữ liệu mới mà Region A chưa có.

Với RDS PostgreSQL, tài liệu năm 2026 nêu các tùy chọn DR chuyên biệt, bao gồm triển khai Region khác, nhưng workflow và giới hạn không hoàn toàn giống MySQL. **Không áp dụng nguyên câu lệnh console MySQL cho PostgreSQL/SQL Server**.

### 10.5. Một timeline DR giả định

~~~text
14:00  Region A ngừng phục vụ
13:59  Thời điểm cuối RDS DR Region B đã replicate
14:05  Incident commander xác nhận tình trạng Region A
14:15  Ngừng writer A (nếu còn), xác minh consistency ở B
14:25  API/ALB/DNS chuyển sang Region B
14:30  Các luồng tạo đơn hàng ở B hoạt động trở lại

Potential RPO: ~1 phút nếu đã xác nhận bản sao tới 13:59
Observed DR RTO: 30 phút, bao gồm application cutover
~~~

Đây là **ví dụ giả định**, không phải cam kết RDS DR. Khi failover/failback, phải có **single-writer policy**, kiểm tra trạng thái RDS, ứng dụng, RDS users/privileges, TLS, whitelist, backup và các object OSS liên quan.

### 10.6. RTO/RPO và chi phí backup

Cửa sổ PITR dài hơn, nhiều full backups và cross-region backup có thể tăng **backup storage và data transfer charges**. RDS MySQL cross-region backup thường **không bật mặc định**; cần chủ động cấu hình nếu mục tiêu là phòng mất toàn Region. Tính phí theo storage, Region và loại backup, không suy rằng HA instance fee bao gồm DR miễn phí.

## 11. Network, danh tính và security khi primary chuyển AZ

### 11.1. Kết nối qua VPC và whitelist

Một ứng dụng Spring Boot chạy trong VPC cần:

- **RDS internal endpoint** tương thích VPC/network reachability.
- RDS **IP whitelist** hoặc security group policy theo sản phẩm, chỉ cho ECS/ACK nodes/Pod CIDRs hoặc nguồn được phép.
- Đúng DB port (MySQL thường **3306**, PostgreSQL thường **5432**, SQL Server thường **1433**, trừ khi thay port).
- Route, DNS, network ACL, SG outbound từ workload tới endpoint.
- TLS khi yêu cầu mã hóa kết nối; certificate/CA chain và hostname verification.

**Không mở 0.0.0.0/0 trên whitelist RDS** để sửa lỗi reconnect, đặc biệt nếu đã có public endpoint. HA cần network path đúng tới **new primary**, không cần cấp quyền truy cập cho mọi host Internet.

### 11.2. Database user, RAM role và ứng dụng

**RAM** quản lý ai được thao tác với **RDS resource/API** như tạo/sửa/backup/switchover. **Database accounts** quản lý ai có quyền chạy SELECT/INSERT/UPDATE/DELETE bên trong DB. Một ECS instance RAM role không tự biến thành database admin.

| Identity | Quyền nên có | Không nên có |
| --- | --- | --- |
| **Shop API DB user** | SELECT/INSERT/UPDATE trên các bảng cần thiết | SUPER, DROP SCHEMA, global admin |
| **Migration job** | DDL có kiểm soát, trong release window | Chạy tự động mỗi API replica startup |
| **Read-only reporting account** | SELECT trên schema/reporting cần thiết | INSERT/DELETE hoặc quyền ghi không cần |
| **Platform operator RAM role** | RDS read/monitor, manual switchover sau approval | FullAccess cho toàn account không cần |
| **Backup/DR automation role** | Quyền backup, restore, DR theo scope | Quyền xóa backup/instance không được phép |

Mật khẩu DB không nên hardcode trong source/manifest. Sử dụng **KMS Secrets Manager** hoặc cơ chế secrets được doanh nghiệp phê duyệt, rotate phù hợp với connection pools. **Đổi password/rotating credentials** cũng có thể khiến các connection mới lỗi; cần tách sự cố xác thực với lỗi failover.

### 11.3. TLS sau switchover

RDS giữ logical endpoint, nhưng application vẫn cần verify certificate. Nếu dùng Java JDBC:

- Dùng cấu hình SSL/TLS phù hợp của driver và RDS.
- Kiểm tra CA trust/hostname, đặc biệt nếu thay endpoint sau DR cross-region.
- Không dùng **trustServerCertificate=true** hoặc tắt verify TLS chỉ để khắc phục lỗi connect.
- Theo dõi certificate expiry/rotation và test trước production deployment.

Nếu cùng lúc đổi endpoint, CA certificate và switchover, debug rất khó. Thực hiện từng thay đổi có quan sát và rollback.

## 12. Giám sát HA và vận hành có kiểm soát

### 12.1. Theo dõi cả RDS và ứng dụng

RDS Console, **CloudMonitor**, performance diagnostics, SQL Explorer/slow query logs và **Service Availability → Primary/Secondary Switching Logs** cung cấp nhiều góc nhìn khác nhau. **Không dựa duy nhất vào trạng thái Running**: RDS Running có thể phục vụ, nhưng application vẫn mất kết nối do pool hoặc whitelist, hoặc hiệu năng SQL đang suy giảm nghiêm trọng.

| Tín hiệu | Nơi quan sát | Câu hỏi |
| --- | --- | --- |
| **Primary/secondary role và AZ** | RDS Basic Information / Service Availability | Primary hiện ở AZ nào, standby khỏe không? |
| **Switchover event/log/time** | Primary/Secondary Switching Logs | Có chuyển đổi, nguyên nhân và thời gian? |
| **Data replication mode** | Service Availability | Semi-sync, async hoặc mode khác đang thực sự dùng? |
| **CPU utilization** | RDS monitoring / CloudMonitor | DB có CPU saturation không? |
| **Active/current connections** | RDS metrics, DB monitoring | Reconnect storm hoặc pool leak? |
| **Disk usage/IOPS/IO latency** | RDS storage metrics | Hệ thống có nghẽn I/O hoặc hết dung lượng? |
| **QPS/TPS và slow SQL** | Performance monitoring/SQL diagnostics | Chậm do query, lock hay failover? |
| **InnoDB lock/deadlock metrics** | MySQL monitoring | Transaction contention? |
| **Read-only instance replication delay** | RDS metrics | Report/read path có đọc dữ liệu cũ? |
| **HTTP 5xx, p95/p99** | ALB/SLS/APM | Người dùng bị lỗi bao lâu? |
| **Hikari active/idle/pending connections** | Spring Boot Actuator/Micrometer | Pool hết hoặc không tái tạo connection? |
| **Timeout/retry/idempotency outcomes** | App logs/RDS audit | Có double order hoặc transaction ambiguous? |
| **Backup/PITR availability** | Backup and Restoration | Có dữ liệu để phục hồi lỗi logic không? |

Trong môi trường nhiều Region, thêm metric **DR replication delay, last committed watermark, cross-region backup age** và trạng thái ứng dụng dự phòng. Không trộn metric HA standby với read-only instance delay.

### 12.2. Chuỗi cảnh báo gợi ý

| Cảnh báo | Mức ưu tiên ví dụ | Hành động |
| --- | --- | --- |
| **RDS switchover event** | Thông báo/Incident tùy thời điểm | Kiểm tra nguyên nhân, API errors, RDS endpoint |
| **Database connectivity error tăng nhanh** | High | Xem RDS HA, whitelist, pool, DNS |
| **Hikari pending connections kéo dài** | High | Kiểm tra connection storm, DB CPU/QPS |
| **RDS storage gần hết** | High | Mở rộng dung lượng, dọn dữ liệu theo policy |
| **Read replica lag vượt SLO** | Medium/High | Route critical reads về primary |
| **API 5xx > error budget** | High | Incident + rollback/retry policy |
| **Không có backup/PITR hợp lệ** | Critical với DB quan trọng | Dừng thay đổi rủi ro, phục hồi backup policy |
| **Cross-region DR lag vượt RPO** | High/Critical | Điều tra replication và đánh giá failover readiness |

Các ngưỡng **phải đặt theo SLO, workload, engine và baseline**, không có một ngưỡng CPU/QPS phù hợp cho mọi instance.

### 12.3. RDS maintenance window

Alibaba Cloud RDS thực hiện bảo trì định kỳ để đảm bảo ổn định. Theo tài liệu **Set a maintenance window (21/06/2026)**, default maintenance window được nêu là **02:00–06:00** trên giao diện theo quy tắc thời gian tương ứng; người vận hành phải xác nhận **timezone hiển thị ở console** trước khi lên lịch với team Việt Nam.

Trong maintenance window, có thể xảy ra **một hoặc hai lần switchover** tùy thay đổi. Chọn giờ ít traffic, nhưng đừng giả định bảo trì sẽ không bao giờ ảnh hưởng ứng dụng:

1. Chọn maintenance window phù hợp hành vi người dùng.
2. Đảm bảo cảnh báo gửi tới đúng account contact/on-call.
3. Đo health checks, connection retry và API metrics xuyên khoảng bảo trì.
4. Tránh triển khai schema migration/ứng dụng lớn trùng window.
5. Có khả năng rollback ứng dụng hoặc tạm chuyển lưu lượng không quan trọng.

### 12.4. HA standby hỏng cũng có thể ảnh hưởng primary

Theo **RDS MySQL High-availability Edition (27/10/2026)**, khi secondary hỏng, RDS có thể tạo backup mới từ primary để dựng lại standby. Trong một giai đoạn backup, hệ thống có thể áp dụng **FTWRL (FLUSH TABLES WITH READ LOCK)** lên primary trong thời gian ngắn, thông thường không quá **5 giây** theo tài liệu, khiến primary tạm thời chỉ đọc.

Điều này giải thích một tình huống: **không có full switchover**, nhưng application ghi nhận lỗi write hoặc tăng latency ngắn khi RDS đang khôi phục secondary. Đừng xem mọi write timeout là bằng chứng primary đã chuyển vai trò; xem event, backup và HA topology.

### 12.5. Runbook sau một automatic failover

1. Xác nhận event **automatic failover** ở RDS và thời gian thực tế.
2. Ghi **old/new primary AZ**, trạng thái standby/rebuild và replication mode.
3. Xác nhận **RDS endpoint không đổi**, application đang dùng endpoint chứ không dùng IP cũ.
4. Kiểm tra HikariCP đã tạo được connection mới, error rate giảm và backend readiness đạt.
5. Chạy một **đọc/ghi test không gây side effect** hoặc transaction idempotent trên DB lab/schema chuyên dụng.
6. Đối soát các giao dịch vừa diễn ra trước lúc lỗi: orders/payments/invoices với idempotency keys.
7. Kiểm tra read-only instance lag và tạm route critical reads về primary nếu cần.
8. Đảm bảo PITR/backup và HA standby đang khỏe; nếu failover làm giảm mức redundancy, theo dõi rebuild.
9. Ghi incident timeline, **actual application outage**, số transaction cần reconcile và nguyên nhân.
10. Không tự promote/migrate thêm nếu hệ thống đã ổn và chưa có kế hoạch được phê duyệt.

## 13. Chẩn đoán khi HA đã chuyển nhưng ứng dụng vẫn lỗi

### 13.1. Bảng triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách xử lý đầu tiên |
| --- | --- | --- |
| RDS status Running, API vẫn Connection reset | Pool còn stale sockets | Xem JDBC errors, Hikari metrics, thử connection mới |
| DB endpoint tên không đổi nhưng kết nối fail | Underlying IP thay, DNS cache hoặc network | Resolve endpoint, kiểm tra IP cache, SG/whitelist |
| RDS Basic không có nút switch | Không có standby | Kiểm tra edition, không tìm hidden API |
| Primary/secondary switch bị từ chối | Instance status/edition/quyền không phù hợp | Service Availability, role RAM, state |
| Switchover lâu hơn dự kiến | Severe failure hoặc backlog/recovery | Event/log và Alibaba Cloud Support nếu cần |
| Sau failover SELECT thấy dữ liệu cũ | Read replica lag hoặc proxy routing | Đọc primary, kiểm tra replication delay |
| Hikari pending connections tăng | Pool quá nhỏ, DB hết connections, reconnect storm | Pool metrics, RDS connection count |
| MySQL Too many connections | Quá nhiều pods/instances × pool size | Giới hạn pool, HPA, số FC instances |
| SQL timeout 60 giây sau DB hồi phục | Stale socket/read timeout | JDBC socketTimeout, validation, retry budget |
| API trả 500 cho duplicate key sau retry | Request trước có thể đã COMMIT | Kiểm tra idempotency key, trả kết quả cũ |
| Double charge sau failover | Payment side effect không idempotent | Payment provider reconciliation, outbox/saga |
| Database Proxy vẫn ngắt write requests | Unplanned failover không bảo đảm writes | Kiểm tra proxy limits, transaction logic |
| RDS đã Running nhưng CPU 100% | Slow SQL, lock contention, thundering herd | SQL diagnostics, traffic protection |
| Insert bị chặn vài giây khi secondary lỗi | Backup/rebuild standby, FTWRL ngắn | RDS HA/backup events |
| TLS handshake error sau DR | Sai hostname/CA/endpoint Region B | Cert trust, DNS, JDBC sslMode |
| PITR không chọn được mốc mong muốn | Log backup tắt hoặc retention thiếu | Backup/PITR policy, backup chain |
| Mất Region dù đã đặt multi-zone | Cả primary/standby vẫn trong cùng Region | Kích hoạt kế hoạch cross-region DR |
| Manual failover chưa xác nhận thành công | Task còn Running hoặc logs chưa cập nhật | Theo dõi Service Availability, không lặp lệnh |

### 13.2. Quy trình phân tầng

~~~mermaid
flowchart TD
    START["Spring Boot /orders lỗi DB"] --> N{"DNS + VPC network tới RDS OK?"}
    N -- "Không" --> NET["Endpoint, SG/whitelist, VPC, DNS"]
    N -- "Có" --> R{"RDS instance / HA status OK?"}
    R -- "Không" --> HA["Service Availability / switchover logs"]
    R -- "Có" --> C{"JDBC/Hikari tạo connection mới được?"}
    C -- "Không" --> POOL["Pool, stale socket, TLS, DB connections"]
    C -- "Có" --> SQL{"SQL và transaction logic OK?"}
    SQL -- "Không" --> TX["Deadlock, COMMIT ambiguity, retries"]
    SQL -- "Có" --> SLO["Phân tích SQL latency, downstream và app SLO"]
~~~

**Không chữa lỗi bằng một thay đổi bảo mật rủi ro**, ví dụ mở public RDS endpoint/whitelist toàn Internet hoặc tắt TLS chỉ để test. Chẩn đoán theo bước, có log và thử với user lab được cấp quyền.

### 13.3. Những lệnh chỉ đọc phục vụ điều tra

Trên máy ứng dụng Linux/ECS được phép:

~~~bash
# Không sử dụng IP hardcode; endpoint lấy từ RDS console.
getent hosts rm-example123.mysql.rds.aliyuncs.com
nc -vz rm-example123.mysql.rds.aliyuncs.com 3306
date -u
~~~

Trong MySQL lab bằng tài khoản chỉ đọc có đủ quyền:

~~~sql
SELECT NOW() AS server_time, @@hostname AS db_host, @@version AS engine_version;
SHOW GLOBAL STATUS LIKE 'Threads_connected';
SHOW GLOBAL STATUS LIKE 'Threads_running';
SHOW GLOBAL VARIABLES LIKE 'read_only';
~~~

**Không mặc định @@hostname hoặc server_id là định danh API stable qua switchover.** Chúng chỉ giúp so sánh backend trước/sau theo cơ chế engine. Việc xem **read_only** cũng không phải phép xác minh duy nhất về role: engine, grants, super privileges và managed failover có thể có semantics khác; ưu tiên **Service Availability/instance topology**.

### 13.4. Phân biệt 3 dạng lỗi DB phổ biến

**Connection error:** không thể thiết lập/duy trì TCP hoặc authentication; thường liên quan failover, network, DNS, TLS, limits hoặc credential.

**SQL execution error:** DB nhận request nhưng SQL lỗi, ví dụ deadlock, duplicate key, permission, syntax; có thể retry một số trường hợp nhưng không phải tất cả.

**Slow query/lock wait:** DB trả kết quả chậm do index, I/O, transaction contention, lock; HA không tự chữa tối ưu query.

Biện pháp xử lý của ba nhóm khác nhau. Luôn ghi **SQLSTATE/vendor code**, requestId, duration và DB instance/transaction correlation khi có thể, nhưng **không log raw SQL chứa PII/password/payment data**.

## 14. Kịch bản thực tế: thương mại điện tử trong đợt sale

### 14.1. Kiến trúc đề xuất

Một ứng dụng Spring Boot có các luồng **catalog read, order checkout, payment webhook**.

~~~mermaid
flowchart TB
    USER["Client"] --> ALB["ALB HTTPS"]
    ALB --> API1["Shop API AZ A"]
    ALB --> API2["Shop API AZ B"]
    API1 --> DB["RDS MySQL internal endpoint"]
    API2 --> DB
    DB --> P["Primary AZ A"]
    P --> S["Secondary AZ B"]
    P --> RO["Read-only instance cho catalog/báo cáo"]
    API1 --> OSS["OSS product images"]
    API2 --> OSS
    MON["CloudMonitor / SLS / Application metrics"] -. "Theo dõi" .-> DB
    BACKUP["RDS backup + PITR / Cross-region DR"] -. "Phục hồi" .-> DB
~~~

**Orders/checkout** cần transaction consistency và idempotency. **Catalog** có thể chấp nhận đọc dữ liệu trễ trong thời gian ngắn nên có thể dùng read-only instance hoặc cache. **Payment webhook** phải xác minh chữ ký, xử lý idempotent và đối soát khi DB failover.

### 14.2. Tình huống sự cố lúc traffic cao

~~~text
10:00:00  API ghi nhận 1.000 requests/s
10:00:03  RDS primary AZ A mất khả dụng
10:00:06  API connection errors tăng
10:00:15  HA promote secondary AZ B thành primary
10:00:19  App pools reconnect, requests mới bắt đầu thành công
10:00:26  Retry backlog giảm, API p95 trở về baseline
~~~

Các mốc **hoàn toàn giả định**. Nếu load cao và số API replicas lớn, reconnect storm có thể kéo dài. Cần:

- Rate limit và circuit breaker tại API.
- Retry ngắn với **exponential backoff/jitter**.
- HikariCP max pool size phù hợp tổng số API replicas.
- Idempotency để không tạo đơn/phí trùng.
- Monitoring tách DB recovery khỏi application recovery.
- Outbox/queue để giảm side effects ngoài transaction khi có lỗi.

### 14.3. Tại sao HA thôi chưa đủ khi sale?

HA có thể khôi phục primary, nhưng nếu toàn bộ API đẩy đồng thời các SQL retry về new primary, DB có thể ngay lập tức đạt max connections/CPU và mất ổn định trở lại. Bảo vệ:

| Biện pháp | Mục tiêu |
| --- | --- |
| **Max pool size × số API replicas** | Giữ tổng DB connections dưới budget |
| **Backoff có jitter** | Tránh đồng loạt reconnect/retry |
| **Idempotency key** | Tránh duplicate order/payment |
| **Read/write separation** | Giảm tải đọc không critical ở primary |
| **Query optimization** | Tránh lock contention và full table scans |
| **Queue cho việc không cần sync** | Không bắt user chờ nhiều bước ngoài DB |
| **Graceful degradation** | Catalog có thể hoạt động ở mức hạn chế khi checkout tạm lỗi |
| **Traffic shaping** | Hạn chế request ồ ạt sau khi backend hồi phục |

## 15. Chi phí và những đánh đổi kiến trúc

### 15.1. Tính HA theo tổng chi phí hệ thống

RDS edition/disk/instance class/backup policy ảnh hưởng hóa đơn:

| Hạng mục | Khi phát sinh | Lưu ý |
| --- | --- | --- |
| **RDS HA instance** | Compute/storage theo class và Region | Tài nguyên standby được bao gồm theo mô hình edition, giá khác Basic |
| **Multi-zone deployment** | Đặt primary/standby ở hai AZ | Theo tài liệu product có thể không thu phụ phí riêng cho lựa chọn multi-zone, kiểm tra giá hiện hành |
| **Cluster/read-only instances** | Khi cần read scaling | Bổ sung node/compute/storage tùy engine |
| **Database Proxy** | Dedicated capacity/proxy theo loại | General-purpose có thể free theo điều kiện, dedicated có phí |
| **Backup storage** | Vượt quota miễn phí/retention lớn | PITR dài giữ thêm full/log backups |
| **Cross-region backup/DR** | Bản sao khác Region, DTS/DR solution | Storage, replication, network transfer và instance đích |
| **CloudMonitor/SLS** | Logs, query analysis, retention | Không ghi vô hạn dữ liệu nhạy cảm |
| **App HA đa AZ** | ECS/ACK/ALB/network | Database HA không bao gồm phí tầng ứng dụng |

**Không chốt đơn giá trong một bài học dài hạn.** Bảng giá Alibaba Cloud khác Region, engine, storage type, subscription và discount. Tính tổng chi phí theo cấu hình thực và giữ owner/budget alerts.

### 15.2. Bài toán minh họa

Giả sử:

- Basic Edition: **C_basic**/tháng.
- High-availability Edition: **C_ha**/tháng.
- Read-only instance: **C_ro**/tháng.
- Database Proxy: **C_proxy**/tháng.
- Backup bổ sung: **C_backup**/tháng.
- Cross-region DR: **C_dr**/tháng.

Mô hình chi phí:

\[
C_{\text{total}} = C_{\text{ha}} + C_{\text{ro}} + C_{\text{proxy}}
 + C_{\text{backup}} + C_{\text{dr}}
 + C_{\text{app HA/monitoring}}.
\]

Đây là biểu thức minh họa, không phải biểu phí chính thức. Nếu RTO/RPO của đơn hàng không cho phép nhiều giờ downtime, sự khác biệt giữa **C_basic và C_ha** phải được so với **tổn thất kinh doanh khi DB ngừng hoạt động**, không chỉ so giá máy chủ.

### 15.3. Tránh chi phí không cần thiết

1. Chọn **High-availability Edition** khi cần HA; không mặc định thêm nhiều read-only instances nếu không có tải đọc.
2. Dùng **multi-zone** nếu mục tiêu chịu lỗi AZ và feature/Region hỗ trợ.
3. Tạo RDS DR cross-region nếu RPO/RTO thực sự yêu cầu; không luôn trả phí standby nóng cho môi trường dễ khôi phục.
4. Chọn backup retention dựa trên compliance và restore test, tránh giữ quá lâu hoặc xóa quá sớm.
5. Chỉ bật database proxy nếu có benefit thực và hiểu phí của proxy type.
6. Chọn instance class theo CPU/connection/IOPS baseline; scale lên khi có evidence, không coi HA là cách tăng throughput.
7. Dùng resource group/tag owner/project/costcenter và cảnh báo billing.

## 16. Bài thực hành: diễn tập chuyển đổi primary/secondary và đo phục hồi ứng dụng

### 16.1. Bối cảnh và phạm vi

Team thương mại điện tử có một dịch vụ **orders-api** trên Spring Boot, chạy hai ECS hoặc hai ACK Pods ở hai AZ và sử dụng **RDS for MySQL High-availability Edition**. Ứng dụng lưu đơn hàng vào bảng **orders_lab**, có endpoint:

~~~text
GET  /health/ready
GET  /orders/{orderId}
POST /orders  (Idempotency-Key request header)
~~~

Yêu cầu:

- **HA topology:** primary và standby khác AZ trong cùng Region nếu sản phẩm/Region hỗ trợ.
- **RDS endpoint:** chỉ sử dụng internal connection string, không IP hardcode.
- **Database correctness:** retry không tạo duplicate order, payment hoặc invoice.
- **RTO mục tiêu của API:** ví dụ **60 giây** (chỉ là mục tiêu lab).
- **RPO:** cần xác minh mọi đơn hàng đã trả thành công có mặt sau drill; không tự cho là zero.
- **Observability:** ghi requestId, transaction/idempotency key, SQLSTATE, p95, pool state, switchover logs.
- **An toàn:** không tắt node/host/network production; chỉ dùng **manual switchover được dịch vụ hỗ trợ** trên RDS lab có approval.

Nếu không có quyền hoặc tài khoản lab, hoàn thành bằng **sơ đồ, SQL/pseudocode, bảng đo dự kiến và runbook**. Không bắt buộc thực hiện chuyển đổi thật để đạt mục tiêu học tập.

### 16.2. Nhiệm vụ A – Xác nhận topology và edition

Trong RDS Console:

1. Ghi **Region**, **instance ID** và database engine/version.
2. Kiểm tra **Type and Edition** phải là High-availability Edition; nếu Basic, **không được thử switchover**.
3. Trong **Service Availability**, ghi primary/secondary AZ và replication mode.
4. Kiểm tra **instance internal endpoint** và port.
5. Kiểm tra automatic failover đang Enabled theo chính sách.
6. Xác minh backup và PITR trong **Backup and Restoration**.
7. Kiểm tra quyền RAM thực hiện manual switchover, lịch maintenance và owner.

Lập bảng:

| Trường | Giá trị cần ghi |
| --- | --- |
| RDS instance / Region | Từ console |
| Engine / major/minor version | Từ console |
| Edition | Basic/High-availability/Cluster |
| Primary AZ / Secondary AZ | A/B |
| Replication mode | Semi-sync/Async/... |
| Endpoint/port | DNS name, không sao chép password |
| Backup/PITR window | Thời điểm restore hợp lệ |
| Switchover permission | RAM role được phép |
| App deployment | Số replicas, AZ, Service |
| DB pool size | Hikari maxPoolSize × replicas |

### 16.3. Nhiệm vụ B – Kiểm tra ứng dụng trước failover

Spring Boot cần có:

- Mỗi request **Idempotency-Key** hoặc một business key duy nhất.
- Transaction boundaries rõ ràng, unique constraint DB và retry có backoff.
- HikariCP metrics với **active, idle, pending connections**.
- Health endpoints không khởi động lại Pod vô cớ chỉ vì mất DB ngắn.
- Timeout từng hop và DLQ nếu workflow có event xử lý bất đồng bộ.

Trong MySQL lab:

~~~sql
CREATE TABLE orders_lab (
  order_id BIGINT PRIMARY KEY AUTO_INCREMENT,
  idempotency_key VARCHAR(100) NOT NULL,
  customer_id BIGINT NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  status VARCHAR(30) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_orders_lab_idempotency (idempotency_key)
);

-- Chạy bằng tài khoản lab; không dùng dữ liệu thanh toán thật.
INSERT INTO orders_lab (idempotency_key, customer_id, amount, status)
VALUES ('LAB-ORDER-001', 101, 250000.00, 'CREATED');

SELECT order_id, idempotency_key, amount, status
FROM orders_lab
WHERE idempotency_key = 'LAB-ORDER-001';
~~~

Với request lần hai dùng **LAB-ORDER-001**, API nên trả lại đơn đã tạo/response idempotent theo policy, không tạo record mới. Có thể thiết kế **INSERT ... ON DUPLICATE KEY** hoặc cách khác, nhưng phải kiểm tra payload/tenant phù hợp: **cùng key nhưng payload khác** không được im lặng chấp nhận như cùng một yêu cầu.

### 16.4. Nhiệm vụ C – Thu thập baseline

Trước diễn tập ít nhất vài phút:

1. Gửi traffic **đọc** ở tốc độ thấp, ổn định và có quyền.
2. Gửi **một số POST** với idempotency key duy nhất.
3. Ghi thời gian response, status và request ID.
4. Ghi Hikari pool active/idle/pending và RDS connections.
5. Ghi p50/p95/p99 SQL và API latency, số 5xx/connection errors.
6. Chụp trạng thái RDS **primary AZ / secondary AZ**, replication mode và backup readiness.

Bảng mẫu:

| Metric | Trước failover | Trong failover | Sau failover |
| --- | --- | --- | --- |
| HTTP success rate | Điền | Điền | Điền |
| HTTP 5xx/timeout | Điền | Điền | Điền |
| API p95 latency | Điền | Điền | Điền |
| JDBC connection errors | Điền | Điền | Điền |
| Hikari active/pending | Điền | Điền | Điền |
| RDS active connections | Điền | Điền | Điền |
| Database primary AZ | Điền | Điền | Điền |
| Last valid order ID | Điền | Điền | Điền |
| SQL read-only flag | Nếu kiểm tra | Nếu kiểm tra | Nếu kiểm tra |

Các metric khác nhau cần cùng clock hoặc hệ thống timestamp đồng bộ để lập timeline chính xác. Với nhiều ECS/Pod, đồng bộ NTP giúp đối chiếu logs, nhưng không thay distributed tracing.

### 16.5. Nhiệm vụ D – Manual switchover an toàn

**Chỉ thực hiện khi đã được phép và instance là lab.** Không thay đổi trực tiếp trạng thái máy chủ, không kill RDS database daemon và không sử dụng thao tác phá hỏng hạ tầng.

1. Xác nhận application healthy, backups ready, owner/on-call theo dõi.
2. Trong console vào **Service Availability → Switch Primary/Secondary Instance**.
3. Đọc cảnh báo gián đoạn và chọn thời gian theo change plan.
4. Xác nhận **đúng instance lab** rồi thực hiện.
5. Theo dõi **Primary/Secondary Switching Logs** và instance status.
6. Không tiếp tục thay đổi cấu hình, không thực hiện switchover thứ hai khi hệ thống chưa ổn.
7. Ghi thời điểm request bắt đầu lỗi, thời điểm primary mới phục vụ và thời điểm HTTP/API ổn định.
8. Kiểm tra primary/secondary AZ đã đổi và DB endpoint **vẫn là DNS name cũ**.

**Tiêu chí dừng:** có mất dữ liệu bất thường, lượng 5xx không giảm trong window, DB không hồi phục, ứng dụng tạo đơn trùng hoặc proxy/pool không reconnect. Dừng load test, bảo vệ dữ liệu và dùng runbook incident/support.

### 16.6. Nhiệm vụ E – Đo kết quả chính xác

Sau chuyển đổi:

- Dùng **RDS console** xác minh primary/secondary roles và trạng thái instance.
- Dùng **fresh JDBC connections** xác nhận SELECT/INSERT lab hoạt động.
- Kiểm tra **HikariCP pending** trở lại baseline và không có stale socket liên tục.
- Chạy lại POST với **idempotency key cũ**, bảo đảm không tạo đơn trùng.
- Đối chiếu tất cả request được ghi nhận thành công trước failover với rows trong database.
- Ghi các request thất bại cần client retry hoặc reconciliation, không che lỗi.
- So sánh RTO/RPO với mục tiêu, giải thích nguyên nhân nếu lệch.

Ví dụ dữ liệu giả định:

| Mốc | Thời điểm |
| --- | --- |
| Bắt đầu manual switchover | 11:00:00 |
| HTTP database errors đầu tiên | 11:00:01 |
| RDS event kết thúc | 11:00:12 |
| Fresh JDBC connection thành công | 11:00:15 |
| HTTP API ổn định | 11:00:19 |
| Giao dịch cần reconciliation | 2 requests có COMMIT outcome chưa rõ |

Tính **application-observed outage** là khoảng **18 giây** theo giả định 11:00:01→11:00:19, không lấy thời gian RDS event hoàn tất rồi gọi đó là RTO toàn hệ thống. **Hai request cần reconciliation** phải được đối chiếu theo idempotency key; không tự coi chúng thất bại hoặc thành công khi chưa kiểm tra.

### 16.7. Nhiệm vụ F – So sánh direct endpoint và database proxy

Khi instance hỗ trợ và có phê duyệt:

1. Chạy bài lab với RDS **direct internal endpoint**.
2. Bật **database proxy** loại/phiên bản được hỗ trợ trên instance lab.
3. Đổi app sang **proxy endpoint** bằng cấu hình bí mật/secret đã quản lý.
4. Chạy lại planned switchover theo quy trình phê duyệt.
5. Đo số connection resets, p95, read requests thành công, write requests không rõ kết quả.
6. Kiểm tra có session sử dụng temporary tables, large result sets hoặc transactions không.
7. So chi phí proxy với lợi ích thực; xác định proxy có phải **general-purpose** hay **dedicated**.

**Không kỳ vọng proxy bảo toàn write transaction qua unplanned failover.** Nếu persistent connection được báo hoạt động nhưng COMMIT outcome mơ hồ, ứng dụng vẫn phải áp dụng idempotency/reconciliation.

### 16.8. Nhiệm vụ G – Mô phỏng lỗi xóa dữ liệu và PITR trên giấy

Một người vận hành xóa nhầm các đơn lab lúc **15:02**. Hãy mô tả:

1. Tại sao HA secondary không thể phục hồi “bản trước DELETE”?
2. Backup/PITR policy có giữ full backup và logs trước 15:02 không?
3. Sẽ restore vào instance nào, thời điểm nào (ví dụ **15:01:59**)?
4. Làm sao chỉ copy lại dữ liệu cần cứu mà không ghi đè đơn được tạo sau 15:02?
5. Nếu cả Region mất, liệu backup chỉ cùng Region có đủ không?
6. Cần thêm cross-region backup/DTS/DR ở Region nào?

Nếu có lab thật, chỉ thử **restore bản dữ liệu giả vào instance mới** khi được phê duyệt, không xóa schema production để “kiểm thử”.

### 16.9. Nhiệm vụ H – Dự toán chi phí

So sánh:

| Kiến trúc | Khả năng chịu lỗi | Chi phí cần dự toán |
| --- | --- | --- |
| RDS Basic + app đa AZ | DB vẫn là một điểm lỗi | DB Basic + app HA |
| RDS HA single-zone + app đa AZ | Node failover, không chịu lỗi toàn AZ | RDS HA + app HA |
| RDS HA multi-zone + app đa AZ | Bảo vệ node/AZ tốt hơn | RDS HA + app HA, network |
| RDS Cluster + read scaling | HA và read capacity tùy engine | Thêm node/read capacity/proxy |
| RDS HA multi-zone + cross-region backup | Có bản backup khác Region | RDS HA + backup storage/transfer |
| RDS HA + DR instance Region khác | RPO/RTO có thể tốt hơn nếu sync phù hợp | RDS HA + DR compute/storage/network |

Kết luận dựa trên **giá và quota thực tế** ở Region của account, không dùng con số ước lượng như bảng giá chính thức.

### Tiêu chí hoàn thành

Người học nộp:

- Sơ đồ primary/secondary/RDS endpoint và toàn bộ API/ALB/VPC.
- Bảng edition, replication mode, AZ, backup/PITR, permission scope.
- Cấu hình HikariCP/timeouts và strategy idempotency.
- Kết quả hoặc kế hoạch thử manual switchover với timeline.
- Đo **actual API downtime** và đối chiếu giao dịch trước/sau.
- Bảng lỗi connection, read replica lag, RTO/RPO và phương án xử lý.
- Phân tích Database Proxy, PITR/DR và chi phí.
- Runbook rollback/reconciliation, người chịu trách nhiệm và phần nào **chưa được kiểm thử**.

## 17. Bảng quyết định kiến trúc

| Yêu cầu | Nên bắt đầu từ | Không nên kỳ vọng |
| --- | --- | --- |
| Website nhỏ để học | RDS Basic với backup | Có automatic primary/standby failover |
| OLTP production cần HA | RDS High-availability multi-zone | 0 giây downtime tuyệt đối |
| Tăng khả năng đọc | Read-only instance/Cluster Edition | HA standby cho app SELECT |
| Chịu lỗi toàn AZ | DB và app đa AZ | Chỉ thêm ALB đủ đảm bảo |
| Chịu lỗi toàn Region | Cross-region DR/backup | Multi-zone cùng Region |
| Giảm connection errors khi planned switchover | Hikari reconnect, proxy phù hợp | Proxy bảo toàn mọi transaction |
| Bảo vệ trước DELETE/DROP nhầm | Backup, PITR, least-privilege | HA replication tự giữ dữ liệu cũ |
| Bảo vệ payment/order sau retry | Unique key, idempotency, outbox | Retry mọi INSERT là an toàn |
| RDS CPU cao | SQL tuning, index, capacity/read scaling | Thay secondary thành primary chữa query xấu |
| App vẫn lỗi sau RDS Running | Pool/DNS/driver/backend metrics | Endpoint không đổi nghĩa socket cũ còn sống |
| Bảo vệ ngân sách | Đo chi phí HA/backup/DR/proxy | DR nóng miễn phí theo RDS HA |

## 18. Câu hỏi tự kiểm tra

**1. ApsaraDB RDS High-availability Edition có bao nhiêu node và node nào phục vụ ứng dụng?**

Mô hình điển hình là **một primary và một standby**. Ứng dụng truy cập primary; standby dùng để dự phòng và không nhận trực tiếp SQL traffic ứng dụng.

**2. RDS Basic Edition có thể manual primary/secondary switchover không?**

Không theo cơ chế HA vì Basic không có secondary node. Muốn tính năng này phải chọn edition có hỗ trợ.

**3. High-availability Edition secondary có phải read-only instance để chạy báo cáo không?**

Không. HA secondary không cho ứng dụng truy cập trực tiếp; read-only instance là tài nguyên riêng hoặc có thể dùng secondary readable trong Cluster Edition theo engine.

**4. Một cặp primary/secondary multi-zone có chịu được mất toàn Region không?**

Không. Chúng vẫn cùng Region; cần thiết kế cross-region DR/backup và ứng dụng dự phòng.

**5. Multi-zone khác single-zone High-availability ở đâu?**

Multi-zone đặt primary/secondary ở hai AZ khác nhau trong cùng Region, giúp giảm rủi ro mất cả AZ. Single-zone HA bảo vệ tốt hơn trước lỗi node nhưng cùng chịu rủi ro AZ.

**6. Vì sao semi-synchronous replication không bảo đảm RPO bằng 0 trong mọi tình huống?**

Standby xác nhận nhận log nhưng không nhất thiết replay hoàn tất; khi standby hoặc network gặp lỗi, RDS MySQL có thể degrade về asynchronous. Mức dữ liệu an toàn phụ thuộc thời điểm failure và replication state.

**7. Nếu primary hỏng, application có phải đổi RDS instance endpoint không?**

Trong primary/secondary switchover của cùng RDS instance, **endpoint không đổi**. Tuy nhiên underlying IP có thể thay và JDBC connections cũ có thể bị reset.

**8. Vì sao HikariCP vẫn cần logic reconnect dù RDS tự failover?**

Các sockets tới old primary có thể hỏng; pool phải phát hiện/loại connection cũ và tạo connection mới, trong khi transaction đang chạy phải xử lý riêng.

**9. Mốc 15 giây trong tài liệu RDS MySQL là gì?**

Một thời gian gián đoạn **điển hình** của primary/secondary switchover, không phải upper bound tuyệt đối hoặc cam kết ứng dụng web luôn phục hồi trong 15 giây.

**10. COMMIT gửi đi nhưng connection bị reset trước response: có thể retry INSERT ngay không?**

Không nên. COMMIT có thể đã thành công; cần **idempotency key/unique constraint**, reconnect và truy vấn trạng thái trước khi tái thực hiện transaction.

**11. Database Proxy persistent connections có bảo vệ mọi SQL write qua unplanned failover không?**

Không. Proxy không biết chắc write request đã thành công hay chưa; transaction in-flight và một số session features không thể duy trì. Application vẫn phải xử lý lỗi nghiệp vụ.

**12. General-purpose proxy và dedicated proxy hỗ trợ persistent failover giống nhau không?**

Không. Theo tài liệu MySQL hiện hành, dedicated proxy với điều kiện engine/version tương ứng mới hỗ trợ persistent connections cho cả unplanned failover; general-purpose chủ yếu hỗ trợ planned switchover.

**13. Vì sao ứng dụng có thể lỗi lâu hơn RDS HA downtime?**

Do DNS cache, stale sockets, connection pool validation, connection storms, retries sai, readiness hoặc read replica lag.

**14. Nếu chỉ xóa nhầm bảng, có thể chuyển sang HA standby để có dữ liệu cũ không?**

Không. Thay đổi xấu có thể được replicate. Dùng **PITR/backups**, restore vào instance riêng rồi phục hồi có chọn lọc.

**15. Muốn PITR tới thời điểm giữa hai full backups cần gì?**

Full backup gốc còn hợp lệ và chuỗi **transaction log/binlog backups** liên tục phủ tới thời điểm mong muốn, theo khả năng engine/feature.

**16. RTO và RPO khác nhau thế nào?**

RTO là thời gian phục hồi dịch vụ cho phép; RPO là mức mất dữ liệu cho phép tính theo thời gian. Failover nhanh không tự bảo đảm RPO zero.

**17. Vì sao read-only instance có thể trả dữ liệu cũ sau switchover?**

Vì replication tới read-only replica có thể bị gián đoạn/rebuild sau primary role change và phát sinh lag; những query yêu cầu dữ liệu mới cần route tới primary hoặc kiểm tra watermark.

**18. Nếu 20 API pods, mỗi pod có Hikari maxPoolSize=20, tổng DB connections tiềm năng là bao nhiêu?**

Khoảng **400 connections** riêng từ pool API, chưa tính monitoring, background tasks hoặc ứng dụng khác. Đây là upper bound, không phải luôn có 400 connections đang dùng.

**19. Tại sao không đặt liveness của mọi Pod phụ thuộc trực tiếp vào RDS?**

Một gián đoạn DB ngắn có thể làm toàn bộ Pod restart, tạo reconnect storm và kéo dài application downtime. Liveness nên đo sức khỏe tiến trình, readiness đánh giá khả năng phục vụ.

**20. Nếu primary ở AZ A và standby ở AZ B, có nên đặt toàn bộ API chỉ ở AZ A?**

Không nếu mục tiêu là chịu lỗi AZ. Khi AZ A mất, API cũng có thể ngừng hoạt động dù standby DB lên primary.

**21. Backup default trong cùng Region có đủ DR toàn Region không?**

Không nên giả định. Cần bật cross-region backup hoặc DR replication phù hợp và thử phục hồi ở Region khác.

**22. Vì sao cần ghi lại cả RDS Switching Logs lẫn HTTP 5xx?**

Switching Logs đo sự kiện HA ở database; HTTP 5xx/p95 phản ánh tác động thật tới người dùng. Hai thời gian có thể khác nhau.

**23. Có nên tắt automatic switchover thường trực để tránh gián đoạn 15 giây?**

Không. Tắt tự động làm primary failure gây downtime lớn hơn; chỉ cân nhắc rất ngắn trong trường hợp đặc biệt được phê duyệt và phải bật lại.

**24. RDS HA có giúp tăng CPU hoặc IOPS cho truy vấn trên primary không?**

Không trực tiếp. Hệ thống cần tối ưu query/index/instance class, read scaling hoặc phân vùng workload.

**25. Sau khi failback từ Region B về Region A, điều quan trọng nhất là gì?**

Đảm bảo chỉ có **một writer hợp lệ**, đối soát các giao dịch phát sinh ở B, đồng bộ dữ liệu về A và xác minh trước khi chuyển traffic. Không bật hai primary ghi cùng tập dữ liệu.

## 19. Thuật ngữ cần nhớ

| Thuật ngữ | Giải nghĩa |
| --- | --- |
| **ApsaraDB RDS** | Dịch vụ cơ sở dữ liệu quan hệ được Alibaba Cloud quản lý |
| **High Availability (HA)** | Thiết kế giảm gián đoạn khi một thành phần bị lỗi |
| **Basic Edition** | Edition RDS có một primary, không có standby HA |
| **High-availability Edition** | Edition RDS có primary và standby tự chuyển đổi theo khả năng hỗ trợ |
| **Cluster Edition** | Edition có cluster primary/secondary và read scalability tùy engine |
| **Primary** | Node nhận đọc/ghi chính của ứng dụng |
| **Secondary/Standby** | Node dự phòng cho primary trong HA |
| **Read-only Instance** | Instance phục vụ đọc, khác với HA standby |
| **Availability Zone (AZ)** | Phạm vi cách ly hạ tầng bên trong một Region |
| **Multi-zone** | Primary và standby đặt khác AZ cùng Region |
| **Automatic Failover** | Chuyển primary tự động khi RDS phát hiện lỗi phù hợp |
| **Manual Switchover** | Người quản trị chủ động đổi vai trò primary/secondary |
| **Promotion** | Đưa standby lên primary |
| **Endpoint** | Tên DNS/port logic để ứng dụng kết nối RDS |
| **Semi-synchronous replication** | Primary chờ standby xác nhận nhận log theo semantics mode |
| **Asynchronous replication** | Primary không chờ standby trước khi trả kết quả commit |
| **MGR** | MySQL Group Replication, nhóm node dùng cơ chế đồng thuận theo edition |
| **Replication lag** | Độ trễ dữ liệu từ primary sang replica |
| **Database Proxy** | Lớp trung gian kết nối/read-write routing giữa app và RDS |
| **Persistent Connection** | Tính năng proxy giữ kết nối client qua một số sự kiện chuyển đổi |
| **JDBC** | Java Database Connectivity API |
| **HikariCP** | Connection pool phổ biến trong Spring Boot |
| **Stale Connection** | Connection TCP đã hỏng nhưng pool/ứng dụng chưa phát hiện |
| **SQLSTATE** | Mã lớp lỗi SQL hỗ trợ phân loại retry |
| **Idempotency Key** | Khóa giúp xử lý request lặp lại mà không tạo side effect trùng |
| **Ambiguous Commit** | COMMIT có thể đã thành công nhưng caller không nhận được phản hồi |
| **RTO** | Recovery Time Objective, thời gian phục hồi chấp nhận |
| **RPO** | Recovery Point Objective, mức mất dữ liệu chấp nhận |
| **PITR** | Point-in-Time Recovery, khôi phục tới một thời điểm cụ thể |
| **Binlog/Log Backup** | Transaction logs dùng cho replication và PITR theo engine |
| **DTS** | Data Transmission Service, đồng bộ/di chuyển dữ liệu |
| **Cross-region DR** | Kế hoạch phục hồi hoạt động khi cả Region bị gián đoạn |
| **Read-after-write consistency** | Khả năng đọc được ghi mới ngay, read replica lag có thể vi phạm |
| **Split-brain** | Hai nơi cùng nhận ghi khi chỉ một nơi nên là primary |
| **Circuit Breaker/Backoff** | Cơ chế hạn chế request/retry khi dependency lỗi |
| **CloudMonitor** | Dịch vụ metric/alerting của Alibaba Cloud |
| **SLS** | Simple Log Service, lưu/tra cứu logs |
| **FTWRL** | MySQL FLUSH TABLES WITH READ LOCK, khóa ghi tạm thời |
| **Maintenance Window** | Khoảng thời gian lập lịch bảo trì RDS |

## Tài liệu tham khảo chính thức

Các nguồn **Alibaba Cloud Documentation Center** sau được đối chiếu theo nội dung cập nhật **đến tháng 11/2026**. Các thông số giới hạn, menu, edition, giá và tính năng có thể thay đổi theo **Region, engine version, minor version và disk type**. Khi thực hiện thay đổi production cần xác minh trên console của chính instance.

1. [RDS MySQL – High-availability Edition: topology, standby và replication](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-high-availability-edition).
2. [RDS MySQL – Basic, High-availability và Cluster Editions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/product-editions).
3. [RDS MySQL – Manage primary/secondary switchover](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/switch-workloads-over-between-primary-and-secondary-apsaradb-rds-for-mysql-instances).
4. [RDS MySQL – Reasons for primary/secondary switchovers](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/reasons-for-primary-or-secondary-switchovers).
5. [RDS MySQL – Query and change data replication mode](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/change-the-data-replication-mode-of-an-apsaradb-rds-for-mysql-instance).
6. [RDS MySQL – View/change internal and public endpoints](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/view-and-change-the-internal-and-public-endpoints-and-port-numbers-of-an-apsaradb-rds-for-mysql-instance).
7. [RDS MySQL – High availability architecture guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/build-a-high-availability-architecture).
8. [RDS MySQL – Multi-zone và instance disaster recovery](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/instance-disaster-recovery).
9. [RDS MySQL – Configure persistent connections in database proxy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-persistent-connection-feature).
10. [RDS MySQL – Dedicated proxy and unplanned failover](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/the-dedicated-database-proxy-supports-persistent-connections-during-a-passive-primary-secondary-switchover).
11. [RDS MySQL – Enable and configure database proxy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/enable-and-configure-the-dedicated-proxy-feature-for-an-apsaradb-rds-for-mysql-instance).
12. [RDS MySQL – Set maintenance window](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/set-the-maintenance-window-of-an-apsaradb-rds-for-mysql-instance).
13. [RDS MySQL – Backup guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-guide).
14. [RDS MySQL – Automatic/manual full backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/full-backup).
15. [RDS MySQL – Point-in-time recovery policy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection).
16. [RDS MySQL – Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance).
17. [RDS MySQL – Cross-region backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-cross-region-backup-feature-of-an-apsaradb-rds-for-mysql-instance).
18. [RDS – HA and disaster recovery design](https://www.alibabacloud.com/help/en/rds/product-overview/high-availability-and-disaster-recovery).
19. [RDS PostgreSQL – High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/rds-high-availability-edition).
20. [RDS PostgreSQL – Cluster Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/rds-cluster-edition).
21. [RDS PostgreSQL – DR solutions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/disaster-recovery-scheme/).
22. [RDS SQL Server – High-availability Edition](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-sql-server/rds-high-availability-edition).
23. [RDS SQL Server – Editions overview](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-sql-server/product-editions/).

**Ghi nhớ:** **High-availability Edition tự phục hồi khi node lỗi, nhưng không bảo toàn các JDBC sessions đang mở, không tự bảo đảm zero-data-loss và không phục hồi DELETE sai.** Thiết kế đáng tin cậy phải kết hợp **RDS multi-zone, endpoint DNS chính thức, reconnect/timeout đúng, idempotent transaction, CloudMonitor/SLS, backup/PITR và DR liên Region khi cần**. Đo **application downtime và tính toàn vẹn giao dịch** trong diễn tập thay vì chỉ nhìn trạng thái RDS Running.
