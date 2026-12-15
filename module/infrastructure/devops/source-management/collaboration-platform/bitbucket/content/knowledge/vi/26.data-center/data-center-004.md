# Lựa chọn mô hình triển khai một nút hoặc cụm cho Bitbucket Data Center

Khi triển khai Bitbucket Data Center, nhóm cần quyết định chạy **một application node** hay **nhiều application node trong cluster**. Một nút có kiến trúc gọn, dễ vận hành và có thể phù hợp khi thời gian gián đoạn được chấp nhận. Cluster hỗ trợ **high availability (HA)** và tăng năng lực xử lý khi tải lớn, nhưng kéo theo load balancer, cơ sở dữ liệu dùng chung, shared home, search server, mạng liên nút và quy trình vận hành phức tạp hơn.

Quyết định này không chỉ là chọn số lượng máy. Cần nhìn toàn bộ hệ thống: **Git repositories, pull requests, code review, merge checks, build integrations, database, storage, search, network, backup và disaster recovery (DR)**. Thêm application node chỉ giải quyết một phần điểm nghẽn và điểm lỗi; các dịch vụ dùng chung vẫn có thể làm toàn hệ thống ngừng hoạt động.

Bài thuộc chương **Data Center** của mô-đun **COLLABORATION_BITBUCKET**. Nội dung áp dụng cho **Bitbucket Data Center tự quản lý** trên máy chủ hoặc hạ tầng cloud do tổ chức vận hành. Ví dụ kiến trúc tham chiếu tài liệu Atlassian Data Center **11.0** và tài liệu single-node **10.5**; luôn kiểm tra yêu cầu phần cứng, nền tảng, app tương thích và hướng dẫn đúng phiên bản đang triển khai.

> **Phạm vi:** “Một nút” ở đây là một Bitbucket Data Center application node chạy không cluster. “Cluster” là nhiều application nodes phối hợp, cùng sử dụng các dịch vụ dùng chung. **Bitbucket Mesh là thành phần lưu trữ Git phân tán riêng**, có thể được bổ sung theo nhu cầu; không phải tên khác của application cluster. HA và DR cũng là hai mục tiêu khác nhau.

**Lưu ý về CI/CD:** Bitbucket Data Center tích hợp với Bamboo, Jenkins hoặc CI server khác qua Application Links, plugin và REST API. Không lấy cấu hình `bitbucket-pipelines.yml` hay Cloud-hosted Pipelines runners làm yêu cầu của mô hình Data Center; đó là luồng sản phẩm Bitbucket Cloud.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích khác biệt giữa **single-node Data Center** và **multi-node cluster**.
2. Nhận diện các thành phần của mỗi kiến trúc: application node, load balancer, database, shared home, search server và Mesh.
3. Đánh giá nhu cầu theo số người dùng đồng thời, Git traffic, thời gian sẵn sàng, RTO/RPO và khả năng vận hành.
4. Hiểu những lợi ích và giới hạn của việc scale-up một nút so với scale-out nhiều nút.
5. Phân tích các điểm lỗi đơn còn lại trong cluster, nhất là load balancer, database, storage, search và network.
6. Phân biệt HA trong một site/region với DR khi mất cả site hoặc dữ liệu.
7. Nắm yêu cầu mạng và đồng bộ giữa các application nodes, bao gồm Hazelcast và NTP.
8. Giải thích shared home, local home, NFS và vai trò tùy chọn của Bitbucket Mesh.
9. Lập sizing/load test dựa trên số liệu thực tế thay vì chọn node theo cảm tính.
10. Ước lượng chi phí hạ tầng và công sức vận hành, không chỉ nhìn phí license.
11. Lập kế hoạch chuyển từ single-node sang cluster, kiểm thử failover và khôi phục.
12. Đưa ra quyết định kiến trúc có căn cứ, kèm các điều kiện cần hoàn thành trước production.

## 2. Các khái niệm cần phân biệt

| Thuật ngữ | Ý nghĩa | Vai trò trong quyết định |
| --- | --- | --- |
| **Single-node deployment** | Một application node chạy Bitbucket Data Center, kết nối database của instance. | Mô hình gọn, không có application-node failover. |
| **Application node** | Một máy/VM chạy Bitbucket Data Center web application. | Xử lý UI, Git-over-HTTP/SSH qua các thành phần mạng phù hợp, REST và request người dùng. |
| **Cluster** | Nhiều application nodes cùng phục vụ một Bitbucket instance. | Failover ở lớp application và tăng năng lực xử lý đồng thời. |
| **Load balancer (LB)** | Phân phối traffic tới application nodes. | Một thành phần bắt buộc trong topology cluster điển hình. |
| **External database** | Database ngoài mà Bitbucket đọc/ghi. Trong cluster, tất cả application nodes cùng dùng database này. | Metadata, trạng thái và dữ liệu nghiệp vụ; cần sizing và HA riêng. |
| **Shared home** | Thư mục dùng chung cho các application nodes, thường mount qua NFS. | Lưu repository data theo kiến trúc NFS truyền thống, cấu hình, attachments và plugins. |
| **Local home** | Thư mục riêng trên từng application node. | Logs, caches và temporary files; không thay thế shared home. |
| **Hazelcast** | Cơ chế giao tiếp/cache coordination giữa các application nodes. | Cần network ổn định, độ trễ thấp và giới hạn kết nối đúng node. |
| **Remote search server** | OpenSearch/search service riêng phục vụ tìm project, repository và code. | Cần được sizing và thiết kế HA theo yêu cầu search. |
| **Bitbucket Mesh** | Hệ thống lưu trữ Git phân tán, sao chép repository qua nhiều Mesh nodes. | Có thể tăng khả năng scale Git và giảm shared NFS thành điểm lỗi cho repository storage. |
| **HA** | Duy trì dịch vụ khi một thành phần lỗi trong phạm vi kiến trúc đã thiết kế. | Mục tiêu uptime và failover. |
| **DR** | Khôi phục sau thảm họa như mất site, mất vùng hoặc hỏng dữ liệu nghiêm trọng. | Cần backup/replication, runbook và môi trường phục hồi. |

**Không đồng nhất các khái niệm:** có cluster không có nghĩa mọi thành phần đều HA; có backup không có nghĩa failover tức thời; có nhiều Mesh nodes không tự tạo nhiều application nodes.

## 3. Mô hình một nút (single-node Data Center)

Bitbucket Data Center có thể chạy trên **một application node**, tương tự cách cài đặt Bitbucket Server trước đây nhưng dùng Data Center license. Atlassian mô tả mô hình này phù hợp khi tổ chức **chưa cần các lợi ích cluster như high availability và hiệu năng ở quy mô lớn**.

### Sơ đồ kiến trúc

```mermaid
flowchart TD
    U["Developer / Git client / REST client"] --> LB["DNS / reverse proxy / firewall tùy kiến trúc"]
    LB --> A["Một Bitbucket Data Center application node"]
    A --> DB[("Database")]
    A --> H[("Local home / repository data")]
    A --> S["Search component theo cấu hình phiên bản"]
    A --> CI["External CI / build integration"]
```

Sơ đồ minh họa các kết nối logic. Trong một deployment không cluster, topology chính xác của database, search và storage phụ thuộc phiên bản và cấu hình được hỗ trợ; không lấy sơ đồ này thay thế trang **Supported platforms**.

### Đặc điểm

- Một application node xử lý các request của người dùng và Git.
- Database và dữ liệu của instance được cấu hình theo hướng dẫn single-node.
- Không có application node thứ hai để tiếp tục nhận traffic khi node chính hỏng.
- Có thể scale-up bằng cách tăng CPU, RAM, tốc độ storage và cải thiện database trong giới hạn được hỗ trợ.
- Backup, monitoring, patching, restore và bảo trì tập trung hơn vì ít thành phần.
- Nếu máy hoặc hệ điều hành của application node ngừng hoạt động, người dùng thường mất quyền truy cập cho đến khi node được phục hồi hoặc chuyển sang máy khác theo runbook.

### Khi single-node hợp lý

- Môi trường development, test, staging hoặc proof of concept.
- Nhóm nhỏ, lưu lượng thấp và có thể chấp nhận maintenance window.
- Tổ chức muốn dùng các tính năng của Data Center license nhưng chưa cần cluster-specific benefits.
- Vẫn cần các tính năng Data Center-only như SAML SSO, Smart Mirroring hoặc rate limiting theo license/phiên bản.
- Hạ tầng và đội vận hành chưa sẵn sàng quản lý LB, shared storage, database HA và cluster networking.
- Có backup/restore đã kiểm thử, chấp nhận RTO dài hơn so với HA.

### Những gì single-node không cung cấp

- Không có application-node failover tự động.
- Không chia tải request qua nhiều application nodes.
- Bảo trì hoặc nâng cấp application node thường ảnh hưởng toàn bộ người dùng.
- Một node mạnh hơn vẫn là **một điểm lỗi đơn**.
- Reverse proxy hoặc backup không biến application thành cluster.

## 4. Mô hình cluster nhiều application nodes

Cluster Bitbucket Data Center gồm **nhiều application nodes cùng chạy một phiên bản Bitbucket**, một load balancer, database dùng chung, shared home và search service. Các node đều có thể xử lý request; người dùng thường được giữ trên cùng một node nhờ session affinity cho tới khi session kết thúc hoặc node bị loại khỏi cluster.

### Sơ đồ kiến trúc tham chiếu

```mermaid
flowchart TB
    U["Developers / Git clients / REST clients"] --> LB["Load balancer<br/>HTTP + TCP / SSH<br/>session affinity"]
    LB --> N1["Application node 1"]
    LB --> N2["Application node 2"]
    LB --> N3["Application node 3"]
    N1 <-->|"Cluster communication / Hazelcast"| N2
    N2 <-->|"Cluster communication / Hazelcast"| N3
    N1 <-->|"Cluster communication / Hazelcast"| N3
    N1 --> DB[("Shared external database")]
    N2 --> DB
    N3 --> DB
    N1 --> SH[("Shared home / NFS")]
    N2 --> SH
    N3 --> SH
    N1 --> OS["Remote OpenSearch"]
    N2 --> OS
    N3 --> OS
    CI["External CI / webhooks"] --> LB
```

### Thành phần chính

1. **Application nodes:** chạy cùng version Bitbucket Data Center, có cấu hình tương đương và đồng bộ thời gian.
2. **Load balancer:** chuyển HTTP(S) và SSH traffic tới các node khỏe; hỗ trợ sticky sessions.
3. **External database:** tất cả node dùng chung database được hỗ trợ.
4. **Shared home:** mount cùng một shared path trên các node; lưu repository data theo kiến trúc truyền thống, cấu hình và dữ liệu dùng chung.
5. **Remote search:** một remote connection từ cluster Bitbucket tới search server; search server có thể là standalone hoặc cluster phía sau load balancer.
6. **Cluster network:** các node giao tiếp qua mạng LAN độ trễ thấp; Hazelcast port mặc định là **5701**, cần firewall/network segmentation.
7. **Monitoring:** health checks giúp load balancer nhận biết node đang chạy, khởi động, dừng hoặc lỗi.

### Cluster mang lại điều gì?

- Khi một application node lỗi, load balancer có thể loại node đó và các node còn lại tiếp tục nhận traffic.
- Có thể tăng năng lực xử lý request đồng thời bằng cách thêm application nodes.
- Có thể thực hiện rolling upgrade cho **bug-fix update trong cùng feature release** theo quy trình được Atlassian hỗ trợ, giảm hoặc tránh downtime trong điều kiện phù hợp.
- Có thể scale số node theo số liệu tải và capacity planning.
- Các node và ứng dụng được đồng bộ theo cơ chế cluster; không cần người dùng chọn node thủ công.

Cluster không bảo đảm không gián đoạn trong mọi tình huống. Mất database, shared storage, load balancer, search service hoặc mạng liên nút có thể vẫn làm giảm hoặc ngừng dịch vụ.

## 5. So sánh single-node và cluster

| Tiêu chí | Single-node | Cluster |
| --- | --- | --- |
| **Application nodes** | Một node | Nhiều node hoạt động đồng thời |
| **HA ở lớp application** | Không có failover node | Có thể tiếp tục phục vụ khi một node lỗi |
| **Năng lực đồng thời** | Giới hạn bởi một node | Có thể tăng bằng cách thêm node |
| **Kiến trúc** | Ít thành phần hơn | LB, cluster network, shared DB, shared home, search |
| **Database** | Database của instance | Database dùng chung cho mọi node |
| **Storage** | Home/storage theo single-node topology | Shared home hoặc kiến trúc Git storage có Mesh |
| **Bảo trì application** | Thường ảnh hưởng toàn site | Có thể rolling upgrade cho trường hợp được hỗ trợ |
| **Điểm lỗi đơn** | Application node là SPOF; DB/storage cũng cần xét | Có thể giảm SPOF ở application; các shared services vẫn phải thiết kế HA |
| **Độ phức tạp vận hành** | Thấp hơn | Cao hơn rõ rệt |
| **Chi phí hạ tầng** | Ít máy/dịch vụ hơn | Tốn thêm LB, nodes, DB/storage/search HA, network và monitoring |
| **DR** | Backup/restore hoặc standby riêng | Vẫn cần DR plan; cluster không thay thế bản sao ở site khác |
| **Use case** | Nhóm nhỏ, tải thấp, downtime chấp nhận được | Dịch vụ quan trọng, tải lớn, yêu cầu uptime và scale |

### Cách đọc bảng

- Nếu rủi ro lớn nhất là **một application node hỏng**, cluster có thể giải quyết ở lớp application.
- Nếu rủi ro lớn nhất là **mất cả site hoặc database**, chỉ thêm application nodes chưa đủ.
- Nếu vấn đề là **Git clone/fetch/push chậm do repository storage**, cần đo NFS/Git I/O và đánh giá Mesh hoặc storage trước khi chỉ tăng application nodes.
- Nếu hệ thống còn nhỏ và downtime có thể chấp nhận, cluster có thể tạo thêm chi phí và điểm cấu hình mà không đem lại lợi ích tương xứng.

## 6. Chọn theo nhu cầu nghiệp vụ và mức độ quan trọng

### 6.1. Thời gian sẵn sàng (availability)

Hãy hỏi:

- Nhóm có thể ngừng sử dụng Bitbucket bao lâu khi application node lỗi?
- Pull request, code review, merge và Git operations có phải hoạt động liên tục?
- Một đợt bảo trì có thể được lên lịch ngoài giờ không?
- Có SLA nội bộ hoặc hợp đồng yêu cầu uptime không?
- Khi node hỏng, ai nhận cảnh báo và có thể xử lý trong bao lâu?

Nếu downtime một vài giờ vẫn chấp nhận được và có restore runbook đáng tin cậy, single-node có thể phù hợp. Nếu việc mất quyền truy cập repository làm dừng phát hành hoặc ảnh hưởng nhiều nhóm, cần xem xét cluster và HA cho các dependency.

### 6.2. Tải và năng lực xử lý

Không chỉ đếm số tài khoản được cấp phép. Cần đo:

- Số người **đồng thời** truy cập UI, PR, diff và code browsing.
- Git clone/fetch/push đồng thời, kích thước repository và packfiles.
- Số PR mở, review activity, merge checks và REST API requests.
- Tần suất webhook, external CI build status updates và automation.
- Search/indexing workload.
- Kích thước Git repository, số lượng refs/objects và tốc độ tăng dữ liệu.
- CPU, RAM, JVM garbage collection, disk latency và database connections.

Nếu một node vẫn còn dư CPU/RAM nhưng NFS hoặc database đã chậm, thêm application node có thể làm áp lực lên shared dependency tăng hơn. Hãy xác định bottleneck trước khi scale-out.

### 6.3. Mục tiêu phục hồi

| Mục tiêu | Câu hỏi | Hàm ý kiến trúc |
| --- | --- | --- |
| **RTO** | Sau lỗi, bao lâu phải dùng lại được Bitbucket? | Failover node nhanh hay restore từ backup lâu hơn? |
| **RPO** | Chấp nhận mất tối đa bao nhiêu dữ liệu? | Snapshot, replication, backup và transaction recovery. |
| **Maintenance window** | Có được dừng dịch vụ để nâng cấp không? | Single-node thường cần downtime; cluster có thể rolling upgrade ở phạm vi hỗ trợ. |
| **Site failure** | Nếu cả data center/region mất thì sao? | DR site, backup ngoài vùng, replication và runbook. |

**HA và DR không thay thế nhau.** Cluster bảo vệ một số lỗi thành phần trong cùng deployment; DR xử lý tình huống toàn bộ deployment hoặc site không còn hoạt động.

## 7. Khi nào nên chọn single-node?

Single-node phù hợp khi phần lớn điều kiện sau đúng:

- Dịch vụ chưa có yêu cầu HA bắt buộc.
- Số người dùng đồng thời và Git workload nằm trong capacity của một máy.
- Downtime bảo trì và thời gian restore được nghiệp vụ chấp nhận.
- Đội vận hành có năng lực backup, restore, monitoring và patching một instance.
- Chưa có đủ hạ tầng cho database/storage/network cluster.
- Có thể scale-up trước khi phải scale-out.
- Chi phí/độ phức tạp của cluster cao hơn lợi ích uptime và capacity dự kiến.

### Ví dụ

Một nhóm phát triển nội bộ khoảng vài chục người, chủ yếu dùng Git và PR trong giờ hành chính. Tổ chức có thể lên lịch bảo trì cuối tuần, có backup hằng ngày và đã diễn tập restore. Nếu load test chứng minh một node xử lý ổn định tải đỉnh, single-node có thể là điểm khởi đầu hợp lý.

Con số “vài chục người” chỉ là tình huống minh họa, **không phải giới hạn người dùng được Atlassian công bố**. Quyết định phải dựa vào load profile thực tế.

### Cấu hình single-node cần được chuẩn bị

- Máy/VM riêng đáp ứng Supported platforms của đúng version.
- CPU/RAM/storage theo Git operations và user concurrency.
- Database được hỗ trợ, có backup, monitoring và kế hoạch phục hồi.
- Dung lượng đĩa cho repository, attachments, logs và tăng trưởng.
- Backup ngoài máy chủ và thử restore.
- Reverse proxy/firewall/TLS theo kiến trúc bảo mật.
- Monitoring application, JVM, OS, database và storage.
- Quy trình nâng cấp, rollback và thông báo downtime.

Single-node không có cluster không có nghĩa là có thể bỏ backup, HA database hoặc monitoring nếu nghiệp vụ cần chúng. Chỉ là **application layer** không có node failover.

## 8. Khi nào nên chọn cluster?

Cluster phù hợp khi một hoặc nhiều điều kiện quan trọng sau đúng:

- Bitbucket là hệ thống trọng yếu; application node hỏng không được khiến toàn bộ nhóm mất quyền truy cập.
- Tải đồng thời hoặc Git activity vượt khả năng scale-up hợp lý của một node.
- Có nhiều nhóm/đội phát triển, PR và automation hoạt động liên tục.
- Cần phân phối request và tăng capacity theo chiều ngang.
- Cần bảo trì ứng dụng với downtime thấp qua rolling upgrade ở phạm vi được hỗ trợ.
- Tổ chức có đội vận hành database, storage, network, load balancer và monitoring đủ năng lực.
- Có ngân sách và quy trình kiểm thử failover, backup, restore và DR.

### Ví dụ

Một tổ chức có nhiều nhóm sản phẩm, hàng trăm hoặc hàng nghìn người dùng được cấp quyền, nhiều automation và Git traffic cao. Bitbucket phục vụ review và phát hành trong nhiều múi giờ; một application node lỗi sẽ làm gián đoạn hoạt động của nhiều nhóm. Cluster có thể phù hợp, nhưng cần thiết kế cả database, storage, load balancer và search để mục tiêu HA có ý nghĩa.

Số người dùng trong ví dụ chỉ minh họa quy mô; không dùng như ngưỡng chính thức để bắt buộc cluster.

## 9. Những thành phần quyết định độ sẵn sàng của cluster

### 9.1. Application nodes

- Tất cả nodes phải chạy **cùng version Bitbucket Data Center**.
- Mỗi node là máy vật lý hoặc VM riêng, dành cho Bitbucket.
- Nên có cấu hình CPU/RAM tương đương để hiệu năng ổn định.
- Cần đồng bộ clock qua NTP và cùng timezone.
- Mạng liên node phải có bandwidth cao, latency thấp.
- Chỉ các cluster nodes được phép truy cập Hazelcast port mặc định **5701**; dùng firewall/network segmentation.
- Logs, cache và temporary files nằm ở local home của từng node; không chia sẻ local home giữa các nodes.

Không mở Hazelcast port ra Internet hoặc mạng người dùng chung. Cluster membership và cache communication cần được bảo vệ trong mạng tin cậy.

### 9.2. Load balancer

Load balancer không được bundle sẵn trong Bitbucket Data Center; tổ chức chọn và vận hành thành phần phù hợp.

Yêu cầu được Atlassian mô tả:

- Hỗ trợ **HTTP mode** cho web traffic.
- Hỗ trợ **TCP mode** cho SSH traffic.
- Có **session affinity/sticky sessions**.
- Kết nối tới application nodes qua LAN nhanh, độ trễ thấp.
- Health checks có thể loại node không khỏe khỏi backend pool.
- TLS termination và cấu hình proxy cần phù hợp với kiến trúc bảo mật.

Load balancer cũng có thể là SPOF nếu chỉ chạy một instance. Nếu mục tiêu là HA, hãy triển khai LB theo mô hình HA của nhà cung cấp, có health monitoring và kiểm tra failover VIP/DNS.

### 9.3. External shared database

Trong cluster, tất cả application nodes đọc/ghi cùng một database được hỗ trợ. Không dùng database HSQL/H2 nội bộ cho production Data Center cluster.

Cần đánh giá:

- Database version có nằm trong Supported platforms của version Bitbucket không.
- CPU, RAM, IOPS, storage growth và connection limits.
- Connection pool tổng của **tất cả application nodes**, không chỉ một node.
- Backup/restore, transaction logs và replication.
- HA/failover của database theo nền tảng được Atlassian hỗ trợ.
- Network latency từ từng application node tới database.

Nếu database là một máy duy nhất, nó vẫn có thể làm toàn bộ cluster ngừng hoạt động. Cluster application không tự làm database có HA.

### 9.4. Shared home và storage

Kiến trúc cluster truyền thống yêu cầu **high-performance shared file system** như SAN/NAS/file server, mount vào cùng đường dẫn trên tất cả application nodes.

Trong mô hình NFS truyền thống:

- Shared home chứa repository data, attachments, avatars, configuration và plugins theo cấu trúc phiên bản.
- Local home của mỗi node chứa logs, caches và temporary files.
- Tất cả nodes nhìn thấy shared home qua cùng mount point.
- Storage phải có I/O tốt, network ổn định và kế hoạch capacity.
- Cần backup và HA cho storage; NFS/file server duy nhất có thể là SPOF.

Atlassian nêu **NFSv3** là lựa chọn được hỗ trợ cho shared home truyền thống. Nếu đã chuyển **toàn bộ Git repositories sang Bitbucket Mesh**, hướng dẫn cài đặt cho phép cân nhắc NFSv4 cho shared home; hãy kiểm tra đúng version và điều kiện trong Supported platforms.

### 9.5. Remote search server

Bitbucket Data Center dùng remote search server cho project, repository và code search. Theo kiến trúc Atlassian, cluster Bitbucket có **một remote connection** tới search service; search server có thể là standalone hoặc cluster phía sau load balancer.

Nếu search server chỉ có một instance, search có thể bị gián đoạn khi instance đó lỗi. Atlassian lưu ý **core Bitbucket vẫn có thể hoạt động bình thường**; phần bị ảnh hưởng là tìm kiếm. Index được tạo từ database và repository content nên có thể xây dựng lại, nhưng với dữ liệu lớn, quá trình rebuild làm kết quả search chưa đầy đủ trong một khoảng thời gian. Hãy xác định search có nằm trong SLA nghiệp vụ không và thiết kế search cluster/monitoring tương ứng.

### 9.6. Cluster communication và Hazelcast

Hazelcast đồng bộ trạng thái/cache giữa các application nodes. Cần:

- Đảm bảo nodes có thể giao tiếp qua network path và ports được cấu hình.
- Chỉ cho phép các node hợp lệ truy cập port cluster.
- Giữ clocks đồng bộ.
- Không đặt nodes ở các vùng có latency cao như một cluster xuyên lục địa.
- Theo dõi node discovery, membership, connection errors và cache invalidation.

Nếu mạng liên node chập chờn, cluster có thể có lỗi phối hợp dù từng máy vẫn chạy. Mạng không phải một chi tiết phụ; nó là thành phần của kiến trúc cluster.

## 10. Bitbucket Mesh: tùy chọn cho Git storage và scale

**Bitbucket Mesh** là hệ thống lưu trữ Git phân tán, được thiết kế để tăng hiệu năng, khả năng mở rộng và resilience cho repository storage. Mesh đưa Git processing gần local disk hơn và sao chép repository qua nhiều Mesh nodes.

### Khi nào cân nhắc Mesh?

- Git repository storage trên NFS trở thành bottleneck.
- Clone/fetch/push và các thao tác Git có nhiều I/O nhỏ bị ảnh hưởng bởi latency NFS.
- Cần tăng capacity cho Git storage/processing theo chiều ngang.
- Muốn giảm shared NFS thành điểm lỗi đơn cho repository data.
- Có đủ năng lực vận hành Mesh nodes, storage, network và replication.

### Mesh khác application cluster thế nào?

| Thành phần | Application cluster | Bitbucket Mesh |
| --- | --- | --- |
| Chạy gì? | Bitbucket web/application nodes. | Dịch vụ Git repository storage/processing. |
| Mục tiêu | HA và scale request của Bitbucket application. | HA, scale và hiệu năng Git repository storage. |
| State chính | Application sessions, app processing và kết nối shared services. | Repository replicas và Git operations. |
| Có thay thế nhau không? | Không. | Không. |
| Có thể dùng riêng không? | Cluster application không cần Mesh trong mọi trường hợp. | Mesh có thể được dùng với một Bitbucket application node nếu có Data Center license và cấu hình hỗ trợ. |

### Số Mesh nodes

Atlassian mô tả triển khai Mesh với **tối thiểu ba Mesh nodes** để đáp ứng replication factor/quorum, có thể chịu lỗi một Mesh node mà vẫn duy trì write quorum theo thiết kế. Không áp dụng con số này cho application nodes: đây là yêu cầu riêng của Mesh.

### Những điểm cần chuẩn bị

- Mỗi Mesh node có home/storage riêng; không chia sẻ cùng một Mesh home.
- Đồng bộ thời gian và bảo đảm mạng tốc độ cao, latency thấp giữa các Mesh nodes và application nodes.
- Sizing CPU/RAM/disk theo số repository, Git workload và khả năng page cache.
- Theo dõi replication, health và trạng thái repository migration.
- Lập kế hoạch chuyển repository từ shared home sang Mesh theo hướng dẫn Atlassian.
- Backup và diễn tập phục hồi cả Git data lẫn cấu hình liên quan.

Mesh không thay thế database, load balancer, application cluster hoặc backup. Nó giải quyết một phần bài toán **Git repository storage**.

## 11. HA và DR: tránh nhầm mục tiêu

| Kịch bản lỗi | Single-node | Cluster chỉ có nhiều app nodes | Cluster với dependency HA và DR |
| --- | --- | --- | --- |
| Một application node lỗi | Toàn app dừng cho tới khi phục hồi | LB có thể chuyển traffic sang node còn lại | LB loại node; node còn lại tiếp tục phục vụ |
| Load balancer lỗi | Nếu có LB riêng, tùy cấu hình | Có thể vẫn là SPOF | LB pair/managed HA có thể failover |
| Database lỗi | Dịch vụ bị ảnh hưởng | Tất cả app nodes cùng bị ảnh hưởng | DB HA có thể failover theo thiết kế |
| Shared storage lỗi | Repository/data có thể không truy cập được | Shared home có thể là SPOF | Redundant storage hoặc Mesh cho Git data, vẫn cần HA cho phần shared còn lại |
| Search server lỗi | Search bị ảnh hưởng | Search vẫn có thể là SPOF | Search cluster/service HA theo nhu cầu |
| Mất cả data center/region | Cần DR site/restore | Cluster cùng site cũng có thể mất | DR deployment và bản sao dữ liệu ngoài site |
| Xóa nhầm dữ liệu | Cần backup/restore | Cluster có thể nhân bản trạng thái xóa | Backup bất biến/khôi phục point-in-time theo kế hoạch |

### Một ví dụ về HA chưa đầy đủ

Tổ chức triển khai ba application nodes, nhưng:

- Chỉ có một load balancer.
- Chỉ có một database instance.
- Chỉ có một NFS server.
- Chỉ có một search server.

Nếu NFS server hỏng, repository data có thể không truy cập được trên cả ba application nodes. Vì vậy, số application nodes không phải chỉ số đủ để tuyên bố “hệ thống HA hoàn chỉnh”.

### DR cần gì?

- Backup Git repositories và dữ liệu dùng chung.
- Database backup/transaction recovery theo mục tiêu RPO.
- Bản sao cấu hình, keys/certificates, app compatibility và secret references.
- Môi trường DR hoặc quy trình tái tạo hạ tầng.
- Runbook DNS, load balancer, storage, database và search failover.
- Kiểm thử restore định kỳ và đo thời gian đạt RTO.

## 12. Sizing và đo tải trước khi quyết định

Không chọn cluster chỉ vì số người dùng được cấp license cao. Cần đo **workload thực tế** và xác định bottleneck.

### Dữ liệu cần thu thập

| Nhóm | Số liệu |
| --- | --- |
| **Users** | Active users, concurrent sessions, peak hour, geography. |
| **Git** | Clone/fetch/push per minute, repo sizes, pack generation, LFS usage nếu có. |
| **PR/review** | Open PR count, diff size, comments, approvals, merge frequency. |
| **API/integrations** | REST request rate, webhook volume, external CI build status updates. |
| **Application** | CPU, memory, JVM heap, garbage collection pause, thread pools, response latency. |
| **Database** | CPU, memory, IOPS, query latency, connections, locks and replication lag. |
| **Storage** | NFS latency/throughput, IOPS, disk capacity, inode usage, shared-home growth. |
| **Search** | Indexing lag, query latency, heap, shard/cluster health. |
| **Network** | Application-to-DB latency, app-to-shared-home throughput, Hazelcast traffic and packet loss. |

### Scale-up trước hay scale-out?

- Nếu CPU/RAM trên một node còn thiếu nhưng storage/database khỏe, scale-up có thể là bước đầu.
- Nếu một node đã đạt giới hạn hợp lý và request concurrency tiếp tục tăng, đánh giá cluster.
- Nếu NFS latency cao, xử lý storage hoặc đánh giá Mesh trước khi thêm application nodes.
- Nếu DB connections/locks/queries là bottleneck, tối ưu DB và connection capacity.
- Nếu code search chậm, xem search server/indexing thay vì chỉ thêm app nodes.

### Load test phải phản ánh workload

Tạo kịch bản kiểm thử gồm:

1. Nhiều Git clone/fetch/push đồng thời với repository có kích thước đại diện.
2. Người dùng mở PR, đọc diff, review và comment.
3. REST clients và webhook tạo tải nền.
4. Tác vụ indexing/search chạy cùng tải bình thường.
5. Một node được loại khỏi LB trong lúc test để quan sát failover.
6. Đo latency, error rate và thời gian phục hồi trước/sau khi thêm node.

Không dùng một bài test chỉ gửi HTTP GET liên tục rồi kết luận Git service đã đủ capacity.

## 13. Chi phí và licensing

Atlassian mô tả Data Center license theo **số lượng người dùng trong cluster**, không phải số application nodes. Điều đó có nghĩa thêm application nodes không tự làm tăng user tier chỉ vì số máy tăng; tuy nhiên, **không có nghĩa cluster miễn phí**.

### Chi phí cần tính

- Application node compute, OS, storage và network.
- Load balancer và HA pair.
- Database service, replica/standby và backup.
- Shared home/NFS hoặc Mesh nodes và disk.
- Remote search/OpenSearch và HA nếu cần.
- Monitoring, logging, secrets management và security controls.
- Backup storage, DR environment và diễn tập.
- Kỹ năng vận hành, on-call, patching và capacity planning.
- Marketplace apps có license/compatibility riêng.

### Single-node vẫn có thể là Data Center

Single-node deployment vẫn có thể dùng **Data Center license** và các tính năng Data Center-only mà license đó cho phép, nhưng không có lợi ích HA/scale của cluster. Đừng nhầm “một node” với “Cloud” hoặc cho rằng phải có nhiều node mới được gọi là Data Center.

Trước khi mua mới hoặc đầu tư dài hạn, xác minh **quyền sử dụng, phiên bản được hỗ trợ, vòng đời sản phẩm và chính sách thương mại hiện hành** với Atlassian. Các quyền và giá có thể thay đổi theo thời gian.

## 14. Ma trận quyết định

Chấm từng tiêu chí từ 1 đến 5, trong đó 1 là thấp và 5 là rất cao. Đây là công cụ thảo luận nội bộ, không phải công thức sizing chính thức của Atlassian.

| Tiêu chí | Điểm thấp thường gợi ý | Điểm cao thường gợi ý |
| --- | --- | --- |
| Mức độ quan trọng của Bitbucket | Single-node có thể đủ | Xem xét cluster và HA dependencies |
| Chấp nhận downtime | Single-node có thể phù hợp | Cluster/HA đáng xem xét |
| Git concurrency | Scale-up trước | Đo và đánh giá scale-out/Mesh |
| Tăng trưởng người dùng/traffic | Dễ dự báo, tải nhỏ | Cần capacity mở rộng |
| Năng lực vận hành | Single-node dễ quản lý hơn | Cần đội DB/storage/network/on-call |
| Ngân sách hạ tầng | Ít thành phần | Đủ cho LB, DB, storage, search và DR |
| RPO/RTO | Có thể restore từ backup | Cần HA/replication và DR rõ ràng |
| Yêu cầu bảo trì | Có maintenance window | Rolling upgrade/failover có giá trị |

### Quy tắc ra quyết định

- Nếu **downtime được chấp nhận**, tải còn thấp và restore đã kiểm thử, chọn single-node có thể hợp lý.
- Nếu **application uptime** là yêu cầu cứng, cluster application là hướng cần đánh giá.
- Nếu yêu cầu HA bao gồm toàn hệ thống, phải thiết kế LB, database, storage, search và network tương ứng.
- Nếu Git storage là bottleneck, đánh giá Mesh.
- Nếu cần khôi phục khi mất cả vùng, bổ sung DR; không chỉ tăng số nodes trong cùng site.

Không lấy tổng điểm đơn thuần để quyết định. Một tiêu chí bắt buộc như RTO 15 phút có thể quan trọng hơn nhiều tiêu chí thấp khác.

## 15. Lộ trình chuyển từ single-node sang cluster

Atlassian khuyến nghị thử quy trình cluster trong **staging environment** trước khi chuyển production. Việc thêm node cần chuẩn bị hạ tầng và kiểm thử đồng bộ, không chỉ cài thêm Bitbucket trên máy thứ hai.

### Giai đoạn 1 — Đánh giá hiện trạng

- Ghi lại version, build number, license và supported platform.
- Đo peak load, Git operations, PR/review traffic, CPU/RAM, DB và storage.
- Kiểm tra Marketplace apps có bản tương thích Data Center.
- Kiểm kê repository data, attachments, plugins, config và external integrations.
- Xác định RTO/RPO và maintenance window.

### Giai đoạn 2 — Chuẩn bị hạ tầng

- Provision các application nodes riêng, cùng version/OS/Java theo Supported platforms.
- Provision external database dùng chung, capacity và backup/HA.
- Chuẩn bị shared home có hiệu năng I/O phù hợp, mount cùng path.
- Chuẩn bị remote search server và cấu hình kết nối.
- Provision load balancer hỗ trợ HTTP, TCP/SSH và sticky sessions.
- Thiết lập firewall chỉ cho phép cluster nodes giao tiếp qua Hazelcast và các cổng cần thiết.
- Đồng bộ NTP/timezone.

### Giai đoạn 3 — Cấu hình và staging

- Thực hiện theo hướng dẫn cài đặt cluster của đúng version.
- Xác minh mỗi node nhìn thấy cùng shared home.
- Kiểm tra database connection, search connectivity và cluster membership.
- Kiểm tra load balancer route và session affinity.
- Test Git HTTPS/SSH, UI, REST, PR, code review và webhook.
- Test failover khi một application node được loại khỏi LB.
- Theo dõi logs và health checks.

### Giai đoạn 4 — Cutover

- Đóng băng thay đổi hoặc áp dụng quy trình đồng bộ dữ liệu theo kế hoạch.
- Backup và xác minh trạng thái single-node trước cutover.
- Chuyển DNS/LB theo change window.
- Theo dõi error rate, latency, Git traffic, DB, NFS, search và node health.
- Có rollback plan rõ ràng về endpoint cũ và dữ liệu phát sinh sau cutover.

### Giai đoạn 5 — Ổn định và tối ưu

- So sánh hiệu năng trước/sau.
- Đánh giá số node theo tải thật, tránh cấp thừa.
- Thiết lập alert cho node down, database latency, storage I/O, search health và cluster communication.
- Diễn tập node failure và restore.
- Nếu Git storage là bottleneck, đánh giá Mesh như một thay đổi kiến trúc riêng.

## 16. Vận hành cluster: scale, failover và nâng cấp

### Thêm/bớt application nodes

- Thêm node theo hướng dẫn Atlassian và capacity plan.
- Dùng cấu hình tương đương, cùng version và đồng bộ thời gian.
- Đưa node vào LB sau khi health check pass.
- Kiểm tra cluster membership, logs và tải phân phối.
- Khi gỡ node, drain traffic và cho phép request đang chạy hoàn tất theo cấu hình LB.
- Theo dõi capacity còn lại sau khi mất một node.

Nếu cluster chỉ vừa đủ capacity khi tất cả nodes đều hoạt động, mất một node có thể khiến các node còn lại quá tải. Cần **N+1 capacity** hoặc mục tiêu chịu lỗi tương ứng.

### Rolling upgrade

Cluster hỗ trợ rolling upgrade trong phạm vi phiên bản được Atlassian cho phép, đặc biệt là bug-fix update trong cùng feature release. Trước mỗi lần nâng cấp:

1. Đọc upgrade notes và supported platforms.
2. Kiểm tra app compatibility và database requirements.
3. Backup database, shared home và cấu hình.
4. Kiểm tra cluster health và dung lượng dự phòng.
5. Thực hiện theo trình tự rolling upgrade chính thức.
6. Kiểm tra từng node, logs, Git operations và PR.
7. Không tự suy ra mọi major/minor upgrade đều có thể làm không downtime.

### Theo dõi sức khỏe

| Thành phần | Chỉ số/kiểm tra |
| --- | --- |
| Application node | `/status`, CPU, RAM, JVM, GC, thread pools, logs |
| Load balancer | Backend health, active sessions, HTTP/TCP errors |
| Database | Connections, query latency, locks, replication/backup |
| Shared home | NFS latency, IOPS, mount health, capacity |
| Hazelcast | Node membership, port connectivity, discovery |
| Search | Cluster health, indexing lag, query latency |
| Mesh (nếu dùng) | Node health, replication, repository availability |
| Network | Packet loss, latency, bandwidth, NTP drift |

Trong tài liệu Atlassian, endpoint `/status` có thể dùng cho health check; status `200` với `{"state":"RUNNING"}` cho biết ứng dụng đang chạy bình thường. Cần cấu hình health check theo đúng version và không dựa vào endpoint này làm kiểm tra duy nhất cho Git, database và search.

## 17. Tình huống sự cố và cách phân loại

| Triệu chứng | Có thể là | Hướng điều tra |
| --- | --- | --- |
| Single-node ngừng truy cập hoàn toàn | Application host/process lỗi | OS, JVM, disk, logs, database connectivity; khôi phục hoặc restore theo runbook. |
| Một cluster node lỗi nhưng người dùng vẫn truy cập | LB loại node và các node còn lại phục vụ | Kiểm tra node logs, LB health, capacity còn lại. |
| Cả cluster không xử lý request dù các app process còn chạy | Shared DB, shared home, LB hoặc network lỗi | Kiểm tra dependencies dùng chung trước khi restart mọi node. |
| Git clone/fetch chậm, UI vẫn phản hồi | NFS/storage hoặc Git processing bottleneck | Đo storage latency, repository size, Mesh suitability. |
| PR/code search chậm nhưng Git vẫn dùng được | Search server/indexing | Search health, indexing lag, heap, network. |
| Node liên tục rời/rejoin cluster | Hazelcast network, clock drift, firewall hoặc resource pressure | Node membership, NTP, port 5701, packet loss và logs. |
| Thêm node nhưng throughput không tăng | DB/NFS/search bottleneck hoặc LB không phân phối đúng | Profile toàn stack, check sticky sessions và backend pool. |
| Một node nhận quá nhiều request | Session affinity hoặc LB policy | Kiểm tra session distribution và connection persistence. |
| Failover xong nhưng latency tăng mạnh | Capacity còn lại không đủ | Load test theo N-1 capacity, tăng node/resource hoặc giảm tải. |
| Shared home mất mount | Storage/network/NFS | Kiểm tra mount trên từng node; tránh tự mount nhầm thư mục local. |
| Mesh node down | Replication/quorum/capacity | Mesh health, replicas, write quorum và repair status. |
| Nâng cấp làm app Marketplace lỗi | App không tương thích version | Kiểm tra Data Center compatible app và vendor support. |

### Trình tự điều tra

1. Xác định phạm vi: một user, một node, một service hay toàn bộ instance.
2. Ghi thời điểm, request ID, node ID và triệu chứng.
3. Kiểm tra load balancer và `/status` từng application node.
4. Kiểm tra database và shared storage.
5. Kiểm tra Hazelcast/cluster membership và network.
6. Kiểm tra search/Mesh nếu triệu chứng liên quan.
7. Xem logs trước khi restart; giữ lại bằng chứng phục vụ root-cause analysis.
8. Thực hiện failover/restore theo runbook đã duyệt.
9. Kiểm tra Git clone/push, PR, review, webhooks và external CI sau khôi phục.

Không restart tất cả application nodes cùng lúc khi chưa hiểu nguyên nhân. Hành động đó có thể làm mất khả năng thu thập logs hoặc tăng tải lên shared dependencies.

## 18. Bảo mật và app compatibility trong từng mô hình

Single-node hay cluster đều cần các lớp bảo mật giống nhau:

- Chạy Bitbucket bằng dedicated service account.
- Hạn chế quyền OS và quyền truy cập file system.
- TLS cho traffic client; bảo vệ traffic nội bộ theo threat model.
- Firewall phân tách user traffic, DB, shared storage, search và cluster communication.
- Chỉ cho phép node hợp lệ truy cập Hazelcast.
- Quản lý secrets, SSH keys, deploy keys và tokens bằng secret management.
- Kiểm soát repository permissions, branch restrictions, merge checks và PR approvals.
- Audit admin actions, app installation và thay đổi cấu hình.
- Backup được mã hóa, kiểm tra quyền đọc và retention.
- Marketplace apps phải có bản **Data Center compatible** cho version đang chạy.

Trong cluster, bề mặt mạng lớn hơn: thêm các node và dịch vụ nội bộ cần bảo vệ. Không mở DB, NFS, OpenSearch hoặc Hazelcast trực tiếp ra Internet chỉ để đơn giản hóa kết nối.

## 19. Ba kịch bản chọn kiến trúc

### Kịch bản A — Nhóm nội bộ, downtime chấp nhận được

- Tải thấp, Git operations không nhiều.
- Có thể bảo trì ngoài giờ.
- Có backup hằng ngày và restore test.
- Chưa có đội vận hành database/storage cluster.

**Đề xuất thảo luận:** Bắt đầu bằng single-node Data Center, đo tải và thiết lập ngưỡng chuyển đổi. Chỉ scale-up trong supported limits; lên kế hoạch cluster nếu yêu cầu uptime hoặc tải thay đổi.

### Kịch bản B — Nhiều nhóm phát triển, Bitbucket là hệ thống trọng yếu

- PR/review và Git traffic liên tục.
- Application node lỗi làm nhiều nhóm ngừng làm việc.
- Có đội vận hành và ngân sách cho LB, DB, shared storage, search.
- Có yêu cầu failover ở application layer.

**Đề xuất thảo luận:** Cluster nhiều application nodes, LB HA, database HA và storage HA; kiểm thử node failure, N-1 capacity và backup/DR.

### Kịch bản C — Cluster đã có nhưng Git traffic là bottleneck

- UI/PR ổn định nhưng clone/fetch/push chậm.
- NFS latency hoặc random I/O cao.
- Thêm application nodes không cải thiện throughput.

**Đề xuất thảo luận:** Đo Git storage path, đánh giá Bitbucket Mesh, storage/network và repository distribution. Mesh là thay đổi storage riêng; không thay thế application cluster hoặc DB HA.

## 20. Bài thực hành

**Bối cảnh giả định:** Công ty `acme-dev` có repository lớn, 4 nhóm sản phẩm, khoảng 300 người dùng được cấp quyền và nhiều automation. Mỗi ngày có các đợt review và release; đội vận hành có kinh nghiệm Linux/DB nhưng chưa từng chạy Bitbucket cluster.

### Phần A — Chọn mô hình

Các yêu cầu:

- Mục tiêu availability nội bộ: 99,9%.
- RTO khi application node hỏng: 15 phút.
- RPO cho Git changes: 15 phút.
- Git clone/fetch tăng nhanh trong giờ cao điểm.
- Có thể bố trí load balancer và external database HA.
- Shared storage hiện tại có latency cao.

Hãy trả lời:

1. Single-node có đáp ứng failover application trong 15 phút mà không restore không?
2. Cluster application giải quyết phần nào của yêu cầu?
3. Các SPOF nào vẫn còn nếu chỉ thêm ba application nodes?
4. Cần xem xét Mesh trong điều kiện nào?
5. Những bài test nào phải pass trước production?

### Phần B — Phân loại SPOF

Cho topology:

```text
Load balancer: 1 instance
Application nodes: 3
Database: 1 primary, không standby
Shared NFS: 1 server
Search server: 1 instance
Mesh: không dùng
```

Hãy liệt kê các thành phần vẫn là SPOF và đề xuất cách giảm rủi ro theo mức ưu tiên. Ghi rõ thay đổi nào cần HA/replication, thay đổi nào chỉ cần backup/restore và những kiểm tra nào phải được thực hiện.

### Phần C — Sizing theo bottleneck

Một load test cho kết quả giả định:

| Metric | Quan sát |
| --- | --- |
| Application CPU | Trung bình 45%, peak 80% |
| JVM heap | Peak 75%, GC pause tăng khi tải cao |
| Database query latency | Bình thường |
| NFS metadata latency | Tăng mạnh trong giờ cao điểm |
| Search latency | Ổn định |
| Git clone/fetch | Chậm, nhất là repository có nhiều objects nhỏ |

Hãy chọn hành động ưu tiên: thêm application node, tăng CPU/RAM, cải thiện NFS, hay đánh giá Mesh. Giải thích bằng số liệu và đề xuất test xác nhận sau thay đổi.

### Phần D — Thiết kế cutover

Lập kế hoạch chuyển single-node sang cluster gồm:

- Backup và rollback point.
- Supported platforms và app compatibility.
- Database/shared home/search/LB.
- Node configuration, NTP và Hazelcast.
- Git HTTPS/SSH, PR, review, webhook và external CI tests.
- Failover một node và N-1 capacity.
- Monitoring, RTO/RPO và phê duyệt cutover.

### Phần E — Câu hỏi tự kiểm tra

1. Single-node Data Center có phải Cloud không?
2. Một application node lỗi trong single-node có node khác nhận traffic không?
3. Cluster có bao nhiêu loại dependency dùng chung?
4. Vì sao ba application nodes vẫn có thể ngừng cùng lúc?
5. Load balancer phải hỗ trợ những traffic modes nào?
6. Shared home khác local home ra sao?
7. Hazelcast port mặc định được tài liệu nêu là gì?
8. Tại sao clocks phải đồng bộ?
9. Search server có nhất thiết phải là cluster không?
10. Bitbucket Mesh giải quyết bottleneck nào?
11. Mesh tối thiểu cần bao nhiêu nodes để đáp ứng replication/quorum theo hướng dẫn?
12. Cluster có thay thế DR site không?
13. License Data Center tính theo node hay user tier?
14. Vì sao phải load test khi một application node đã bị loại khỏi LB?
15. Khi nào nên chọn single-node?

**Gợi ý:** (1) không, vẫn là Data Center license; (2) không; (3) DB/shared home/search và LB tùy kiến trúc; (4) shared dependencies có thể là SPOF; (5) HTTP và TCP/SSH; (6) shared home dùng chung dữ liệu, local home chứa logs/cache/temp; (7) 5701; (8) cluster communication và trạng thái có thể gặp lỗi nếu lệch giờ; (9) không, có thể standalone nhưng cần đánh giá SPOF; (10) Git storage/processing; (11) 3 Mesh nodes theo replication/quorum; (12) không; (13) user count; (14) để kiểm chứng N-1 capacity; (15) khi tải thấp và downtime chấp nhận được.

## 21. Checklist trước khi quyết định production

- [ ] Đã phân biệt single-node, application cluster và Bitbucket Mesh.
- [ ] Đã xác định SLA, RTO, RPO và maintenance window.
- [ ] Đã đo concurrent users, Git operations, PR/review và REST/webhook traffic.
- [ ] Đã kiểm tra Supported platforms của đúng version.
- [ ] Đã xác định bottleneck là application, database, storage, search hay network.
- [ ] Nếu single-node, downtime và restore time đã được nghiệp vụ chấp nhận.
- [ ] Nếu cluster, application nodes cùng version và cấu hình tương đương.
- [ ] Load balancer hỗ trợ HTTP, TCP/SSH và sticky sessions.
- [ ] Database dùng loại/version được hỗ trợ và có capacity cho tổng connections.
- [ ] Shared home có mount point nhất quán, storage performance và HA phù hợp.
- [ ] Search server có monitoring và HA theo yêu cầu.
- [ ] Hazelcast/network chỉ cho phép các cluster nodes hợp lệ.
- [ ] NTP và timezone đồng bộ.
- [ ] Mesh được đánh giá khi Git storage là bottleneck, không dùng thay application cluster.
- [ ] Database, LB, storage và search SPOF đã được nhận diện và xử lý theo SLA.
- [ ] Có backup, restore test và DR runbook.
- [ ] Marketplace apps tương thích Data Center version.
- [ ] External CI, webhooks, SSH/HTTPS Git và build status integrations đã được test.
- [ ] Đã load test cả trạng thái bình thường và N-1.
- [ ] Có owner, on-call, monitoring và quy trình upgrade/rollback.
- [ ] Có phê duyệt kiến trúc, chi phí hạ tầng và kế hoạch tăng trưởng.

## 22. Tài liệu Atlassian tham khảo

1. [Install Bitbucket Data Center — 11.0](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html): hướng dẫn cài đặt single-node hoặc cluster, các thành phần và yêu cầu trước khi bắt đầu.
2. [Running Bitbucket Data Center on a single node](https://confluence.atlassian.com/bitbucketserver/running-bitbucket-data-center-on-a-single-node-996641203.html): lợi ích và giới hạn của non-clustered Data Center.
3. [Clustering with Bitbucket — 11.0](https://confluence.atlassian.com/bitbucketserver/clustering-with-bitbucket-776640164.html): HA, failover, capacity, architecture, licensing, shared home, Hazelcast, DB, storage và search.
4. [Bitbucket Data Center requirements — 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-requirements-913477100.html): yêu cầu application nodes, LB, external database, shared file system và network.
5. [Set up a Bitbucket Data Center cluster — 11.0](https://confluence.atlassian.com/bitbucketserver/set-up-a-bitbucket-data-center-cluster-996641208.html): quy trình cài cluster và khuyến nghị staging.
6. [Bitbucket Mesh](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-1128304351.html): Git storage phân tán, replication, performance và resilience.
7. [Set up and configure Mesh nodes](https://confluence.atlassian.com/bitbucketserver/set-up-and-configure-mesh-nodes-1128304356.html): prerequisites và triển khai Mesh.
8. [Bitbucket Mesh whitepaper](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-whitepaper-1822591866.html): kiến trúc Mesh và cơ sở replication/quorum.
9. [Supported platforms — 11.0](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html): phần cứng, OS, Java, database và các thành phần được hỗ trợ.
10. [Disaster recovery guide for Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html): backup, replication và phục hồi khi mất site.
11. [Adding and removing Data Center nodes](https://confluence.atlassian.com/bitbucketserver/adding-and-removing-data-center-nodes-776640178.html): scale cluster và quản lý node.
12. [Bitbucket Data Center load profiles](https://confluence.atlassian.com/enterprise/bitbucket-data-center-load-profiles-962360410.html): tham khảo sizing và workload profile.
13. [Integrate your CI/CD pipeline — Data Center](https://confluence.atlassian.com/bitbucketserver103/integrate-your-ci-cd-pipeline-1822722435.html): tích hợp Bitbucket Data Center với Bamboo, Jenkins và CI server khác.

## Tổng kết

Chọn **single-node** khi tải còn nằm trong khả năng một máy, downtime được chấp nhận và tổ chức có backup/restore đáng tin cậy. Chọn **cluster** khi cần HA ở application layer, năng lực xử lý đồng thời lớn hơn hoặc bảo trì ít downtime; nhưng phải đầu tư load balancer, database dùng chung, shared home, search, network và vận hành tương ứng. Nếu Git storage là bottleneck, đánh giá **Bitbucket Mesh** như một lớp riêng. Cuối cùng, hãy phân biệt HA với DR: nhiều application nodes không tự bảo vệ trước mất database, storage hay cả data center. Quyết định tốt phải dựa trên **SLA, số liệu tải, điểm lỗi đơn, khả năng vận hành, chi phí và kết quả diễn tập failover/restore**.
