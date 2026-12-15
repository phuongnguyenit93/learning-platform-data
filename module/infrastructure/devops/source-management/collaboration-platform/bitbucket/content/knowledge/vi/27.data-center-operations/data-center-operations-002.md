# Thiết kế cụm sẵn sàng cao và kiểm tra phụ thuộc dùng chung

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **High Availability (HA)**, failover và **Disaster Recovery (DR)**; xác định RTO, RPO và phạm vi lỗi cần bảo vệ.
2. Vẽ kiến trúc Bitbucket Data Center gồm application nodes, load balancer, database, shared home, search server và tùy chọn Bitbucket Mesh.
3. Phân biệt **local home**, **shared home** và **Mesh node home**; hiểu dữ liệu nào được lưu ở đâu và thành phần nào là shared dependency.
4. Thiết kế application cluster Active/Active, load balancing, sticky sessions, health checks, network segmentation, đồng bộ thời gian và kiểm soát phiên bản.
5. Kiểm tra HA của database, NFS/shared storage, OpenSearch, DNS/TLS, LDAP/SSO và các dịch vụ tích hợp.
6. Đánh giá Bitbucket Mesh như lớp lưu trữ Git phân tán, replicated; hiểu replication factor, số node tối thiểu và điều kiện multi-availability-zone.
7. Thiết lập monitoring, alerting, backup/restore và diễn tập failover theo các mục tiêu RTO/RPO.
8. Xây dựng ma trận kiểm thử lỗi, runbook vận hành và tiêu chí mở lại dịch vụ sau sự cố.

Bài học thuộc chương **Vận hành Data Center** của mô-đun **COLLABORATION_BITBUCKET**. Bitbucket Data Center phục vụ cộng tác Git cho nhiều nhóm phát triển. Khi người dùng clone, fetch, push, mở pull request hoặc duyệt code, hệ thống cần truy cập nhiều thành phần: application node, database, repository storage, search service, mạng nội bộ và hệ thống xác thực. Chỉ thêm application nodes không đủ tạo ra HA nếu database hoặc shared storage vẫn là điểm lỗi duy nhất.

> **Phạm vi phiên bản:** Các ví dụ và tên thành phần trong bài tham chiếu tài liệu Bitbucket Data Center **11.0**, được Atlassian phát hành ngày 8/12/2026. Một số phiên bản cũ dùng tên Elasticsearch thay cho OpenSearch, hoặc có giới hạn nền tảng khác. Trước khi triển khai, luôn đối chiếu trang Supported Platforms, upgrade notes và tài liệu đúng phiên bản đang chạy.

## 1. HA, failover và DR là ba khái niệm liên quan nhưng khác nhau

### 1.1. High Availability

**High Availability (HA)** là thiết kế giảm thời gian gián đoạn khi một thành phần hoặc một node gặp lỗi trong phạm vi hệ thống vẫn còn hoạt động. Ví dụ:

- Một application node dừng, load balancer chuyển request sang node khác.
- Một Mesh node mất kết nối, repository vẫn có replica ở node còn lại.
- Database primary gặp lỗi, cấu hình database HA chuyển vai trò sang standby/replica đã đồng bộ.
- Một search node dừng, cụm search hoặc load balancer tiếp tục phục vụ truy vấn.

HA thường hướng tới **khôi phục tự động hoặc có ít thao tác thủ công**, nhưng mức độ tự động tùy thuộc vào từng thành phần. HA không có nghĩa là mọi thao tác luôn thành công trong lúc failover; một số request đang chạy có thể phải retry.

### 1.2. Failover

**Failover** là hành động chuyển workload từ thành phần đang lỗi sang thành phần dự phòng. Failover có thể diễn ra:

- Trong cùng data center: chuyển request sang application node khác.
- Giữa các node Mesh: phục vụ repository từ replica khác.
- Trong database cluster: promote standby theo cơ chế database vendor.
- Sang site DR: đổi endpoint/DNS/load balancer để người dùng truy cập hệ thống standby.

Failover chỉ an toàn khi thành phần dự phòng có dữ liệu và cấu hình phù hợp. Một endpoint mới nhưng database hoặc repository data bị trễ không phải failover hoàn chỉnh.

### 1.3. Disaster Recovery

**Disaster Recovery (DR)** là kế hoạch khôi phục dịch vụ tại một vị trí hoặc môi trường thay thế khi site chính không thể tiếp tục hoạt động, ví dụ mất cả data center, lỗi nguồn điện diện rộng, storage hỏng hoặc sự cố mạng khu vực.

Một cụm nhiều application nodes trong cùng data center cung cấp khả năng chịu lỗi node, nhưng **không tự động bảo vệ khỏi mất toàn bộ data center**. DR cần bản sao dữ liệu ở vị trí độc lập, quy trình chuyển site và diễn tập định kỳ.

### 1.4. RTO và RPO

Hai mục tiêu cần được business owner và platform team thống nhất:

| Thuật ngữ | Ý nghĩa | Câu hỏi cần trả lời |
| --- | --- | --- |
| **RTO — Recovery Time Objective** | Thời gian tối đa chấp nhận để khôi phục dịch vụ sau sự cố | Bitbucket phải hoạt động lại trong bao lâu? |
| **RPO — Recovery Point Objective** | Mức dữ liệu tối đa có thể mất, đo bằng khoảng thời gian | Chấp nhận mất tối đa bao nhiêu phút/giờ thay đổi mới nhất? |
| **RCO — Recovery Cost Objective** | Chi phí chấp nhận cho phương án khôi phục | Có thể đầu tư bao nhiêu cho standby, replication và vận hành? |

Ví dụ mục tiêu nội bộ giả định:

```text
RTO = 60 phút
RPO = 5 phút
RCO = ngân sách hạ tầng và trực vận hành đã được phê duyệt
```

Đây chỉ là ví dụ. RTO/RPO không được suy ra từ số application nodes; phải đo qua backup, replication lag, database failover, DNS/LB cutover và thời gian xác minh sau khôi phục.

### 1.5. Ma trận phạm vi lỗi

| Sự cố | HA trong cùng site có thể xử lý? | Có thể cần DR? |
| --- | --- | --- |
| Một application node dừng | Có, nếu các node khác khỏe và shared dependencies còn hoạt động | Không nhất thiết |
| Load balancer đơn lẻ dừng | Chỉ khi có cặp LB/managed service HA | Nếu toàn bộ lớp ingress/site mất |
| Một Mesh node dừng | Có, nếu repository có replica hợp lệ ở node khác | Nếu mất cả Mesh cluster hoặc site |
| Database primary dừng | Có, nếu database HA được cấu hình và failover hoạt động | Nếu cả database cluster/site mất |
| NFS/shared home mất | Không nếu vẫn là shared dependency đơn | Có thể cần storage failover hoặc DR |
| OpenSearch dừng | Search bị ảnh hưởng; Git operations có thể vẫn hoạt động tùy cấu hình | Không nhất thiết |
| Mất toàn bộ data center | Không | Có |

## 2. Kiến trúc tham chiếu của Bitbucket Data Center

### 2.1. Các thành phần chính

Một triển khai Bitbucket Data Center điển hình gồm:

- **Load balancer:** nhận HTTP/HTTPS và SSH traffic, phân phối request tới application nodes.
- **Application nodes:** nhiều instance Bitbucket Data Center cùng version, cùng xử lý request.
- **Database:** cơ sở dữ liệu ngoài, dùng chung bởi tất cả application nodes.
- **Shared home:** hệ thống file dùng chung cho cấu hình và dữ liệu dùng chung của cụm.
- **Remote search server:** dịch vụ OpenSearch trong kiến trúc Bitbucket Data Center 11.0.
- **Bitbucket Mesh (tùy chọn):** cụm lưu trữ Git phân tán và replicated, giúp giảm phụ thuộc vào NFS cho Git repository data.

```mermaid
flowchart TB
    U["Developer / Git client / Browser"] --> LB["Load balancer<br/>HTTPS + SSH"]
    LB --> A1["Bitbucket app node 1"]
    LB --> A2["Bitbucket app node 2"]
    LB --> A3["Bitbucket app node 3"]
    A1 <--> DB[("Shared external database")]
    A2 <--> DB
    A3 <--> DB
    A1 <--> SH["Shared home<br/>config, plugins, attachments,<br/>other shared data"]
    A2 <--> SH
    A3 <--> SH
    A1 <--> S["Remote OpenSearch"]
    A2 <--> S
    A3 <--> S
    A1 <--> M1["Mesh node 1"]
    A2 <--> M2["Mesh node 2"]
    A3 <--> M3["Mesh node 3"]
    M1 <--> M2
    M2 <--> M3
    M1 <--> M3
```

Sơ đồ minh họa một cấu hình có Mesh. Nếu chưa dùng Mesh hoặc chưa chuyển hết repository sang Mesh, Git repository data vẫn có thể nằm trong shared home/NFS. Khi thiết kế, phải biết **repository nào đang ở storage nào**; không được mặc định bật Mesh đồng nghĩa toàn bộ dữ liệu đã rời shared home.

### 2.2. Application nodes hoạt động Active/Active

Trong cluster, tất cả application nodes đều hoạt động và xử lý request. Load balancer phân phối request tới các node khỏe. Bitbucket dùng Hazelcast cho một số chức năng phối hợp và cache invalidation giữa các node.

Khi một node bị loại khỏi cluster:

- Request mới được chuyển sang node khác.
- Session của người dùng có thể phải được thiết lập lại hoặc tiếp tục theo cơ chế affinity.
- Request đang chạy có thể lỗi và client cần retry.
- Node phục hồi phải đồng bộ trạng thái cluster và vượt qua health checks trước khi nhận traffic lại.

Tăng số application nodes tăng khả năng xử lý request đồng thời, nhưng không tự tăng khả năng chịu lỗi của database, NFS, OpenSearch hay Mesh.

### 2.3. Local home, shared home và Mesh node home

Ba loại home directory có mục đích khác nhau:

| Vị trí | Phạm vi | Dữ liệu điển hình |
| --- | --- | --- |
| **Local home** | Riêng từng Bitbucket application node | Logs, caches, temporary files |
| **Shared home** | Dùng chung bởi tất cả application nodes qua cùng mount path | Configuration, plugins, attachments, avatars và dữ liệu dùng chung; trong mô hình cũ còn chứa Git repositories |
| **Mesh node home** | Riêng từng Mesh node, không chia sẻ với application node hoặc Mesh node khác | Repository data và Mesh logs/state của node đó |

Trong mô hình NFS truyền thống, shared home cũng lưu Git repositories. Trong mô hình Mesh, Git repositories được chuyển sang các Mesh nodes; shared home vẫn cần cho những dữ liệu khác. Không mount cùng một Mesh node home vào nhiều Mesh nodes.

### 2.4. Vì sao shared dependencies quyết định HA?

Giả sử có ba application nodes nhưng cả ba cùng phụ thuộc:

- Một NFS server duy nhất.
- Một database primary không có standby.
- Một load balancer duy nhất.
- Một OpenSearch server duy nhất.

Khi một trong các dịch vụ đơn lẻ này dừng, nhiều application nodes vẫn còn process nhưng không thể hoàn thành đầy đủ request. Đây là **single point of failure (SPOF)** ở lớp phụ thuộc.

Vì vậy, thiết kế HA phải kiểm tra từng dependency, gồm cả đường mạng, DNS, TLS certificates, service discovery, authentication và backup.

## 3. Thiết kế application cluster

### 3.1. Tính nhất quán giữa các node

Các application nodes phải đáp ứng các điều kiện:

- Cùng phiên bản Bitbucket Data Center.
- Cùng OS, Java và application server version theo supported platforms.
- Cấu hình JVM và tài nguyên tương đương để tránh node chậm trở thành điểm nghẽn.
- Cùng timezone và đồng hồ được đồng bộ bằng NTP hoặc dịch vụ tương đương.
- Có quyền truy cập cùng shared home path và các dependencies cần thiết.
- Có thể giao tiếp với các node khác qua mạng cluster.

Không nâng version một node độc lập trong cluster production rồi để node khác ở version cũ, trừ khi đang thực hiện đúng quy trình rolling upgrade được Atlassian hỗ trợ.

### 3.2. Sizing và capacity khi mất một node

Không sizing cluster chỉ dựa trên tải trung bình. Phải tính tải khi một node bị loại khỏi pool:

1. Đo CPU, memory, heap, garbage collection, Git operations, concurrent HTTP requests và SSH sessions trong giờ cao điểm.
2. Xác định số node tối thiểu cần còn lại để đáp ứng traffic khi một node dừng.
3. Dự trù headroom cho các đợt clone/fetch lớn, code indexing, backup và hoạt động CI.
4. Kiểm tra database connection pool và NFS/Mesh throughput khi traffic chuyển sang node còn lại.
5. Kiểm thử autoscaling hoặc quy trình thêm node trong môi trường staging.

Ví dụ: nếu ba application nodes đang chạy gần 80% CPU mỗi node ở giờ cao điểm, mất một node sẽ đẩy hai node còn lại lên mức tải cao hơn nhiều. Cluster có redundancy về số node nhưng chưa chắc còn đủ capacity để phục vụ tải bình thường.

### 3.3. Cluster discovery và Hazelcast

Bitbucket nodes sử dụng Hazelcast để phối hợp cluster. Cổng Hazelcast mặc định là **5701**. Quy tắc mạng:

- Chỉ cho phép các application nodes đã được phê duyệt giao tiếp với Hazelcast port.
- Dùng firewall và network segmentation để ngăn client/public traffic truy cập cổng cluster.
- Không expose cổng Hazelcast qua load balancer internet-facing.
- Nếu dùng multicast discovery, network phải cho phép traffic multicast/UDP phù hợp; nếu không, cấu hình danh sách node/IP theo tài liệu.
- Kiểm tra firewall, route, DNS và packet loss giữa các node khi cluster membership thay đổi bất thường.

Hazelcast là kênh nội bộ của cluster. Không coi một node có thể truy cập web URL là bằng chứng rằng node đó đã join cluster đúng cách.

### 3.4. Đồng bộ thời gian và timezone

Đồng hồ lệch giữa nodes có thể gây vấn đề trong phối hợp cluster, log correlation, token expiry và chứng chỉ.

Checklist:

- Cùng timezone trên các application nodes.
- NTP/chrony/Windows Time hoặc dịch vụ đồng bộ tương đương được cấu hình ổn định.
- Kiểm tra offset giữa các node bằng monitoring, không chỉ xem cấu hình dịch vụ.
- Đồng bộ thời gian trên database, Mesh, OpenSearch, load balancer và các hệ thống liên quan.
- Cảnh báo khi clock offset vượt ngưỡng nội bộ.

### 3.5. Bảo vệ application nodes

- Chạy Bitbucket bằng dedicated service account.
- Không cài workload không liên quan lên application nodes.
- Quản lý secrets/certificates bằng quy trình có owner và rotation.
- Hạn chế inbound traffic vào node; người dùng truy cập qua load balancer.
- Bảo vệ file cấu hình, shared home và logs khỏi truy cập trái phép.
- Dùng cùng chính sách hardening, endpoint protection và patch level cho các nodes.

## 4. Load balancer và traffic ingress

### 4.1. Hai kiểu traffic cần hỗ trợ

Load balancer phải hỗ trợ:

| Protocol | Mục đích | Chế độ |
| --- | --- | --- |
| HTTP/HTTPS | Web UI, REST API, Git over HTTPS | HTTP mode / reverse proxy |
| SSH | Git clone/fetch/push qua SSH | TCP mode |

Không cấu hình chỉ HTTP nếu tổ chức cho phép Git over SSH. SSH traffic không được xử lý như HTTP request thông thường.

### 4.2. Session affinity (sticky sessions)

Bitbucket cluster sử dụng session affinity để một người dùng tiếp tục được phục vụ bởi cùng node trong thời gian session còn hiệu lực. Load balancer cần:

- Hỗ trợ sticky sessions.
- Giữ affinity nhất quán giữa các request trong một session.
- Loại node lỗi khỏi pool theo health check.
- Không phân phối traffic đến node đang startup, stopping hoặc error.
- Có cơ chế drain kết nối trước khi bảo trì node.

Sticky session không thay thế khả năng chịu lỗi. Nếu node đang giữ session dừng, client có thể cần đăng nhập lại hoặc retry thao tác.

### 4.3. TLS termination và proxy headers

Một cấu hình phổ biến là kết thúc HTTPS tại load balancer, sau đó dùng HTTP nội bộ tới application nodes trên mạng tin cậy. Nếu dùng mô hình này:

- Mã hóa TLS trên đường public/client → load balancer.
- Giới hạn network để chỉ load balancer được truy cập HTTP port nội bộ của Bitbucket.
- Cấu hình base URL/Proxy settings đúng để Bitbucket sinh URL HTTPS chính xác.
- Forward headers như host/proto/client IP theo cấu hình proxy được hỗ trợ.
- Không tin các forwarded headers từ client internet nếu load balancer chưa xóa/ghi lại.
- Quản lý certificate expiry, chain, hostname/SAN và rotation.

Nếu policy yêu cầu TLS end-to-end, cấu hình TLS cả trên đoạn load balancer → Bitbucket nodes và xác minh certificate trust. Chọn mô hình phù hợp với threat model và tài liệu phiên bản.

### 4.4. Health check endpoint

Bitbucket có endpoint trạng thái:

```text
GET /status
```

Khi ứng dụng hoạt động bình thường, endpoint trả HTTP 200 với nội dung:

```json
{"state":"RUNNING"}
```

Các trạng thái quan trọng:

| HTTP | State | Ý nghĩa |
| ---: | --- | --- |
| 200 | RUNNING | Node đang chạy bình thường |
| 500 | ERROR | Ứng dụng ở trạng thái lỗi |
| 503 | STARTING | Ứng dụng đang khởi động |
| 503 | STOPPING | Ứng dụng đang dừng |
| 200 | FIRST_RUN | Ứng dụng mới chạy lần đầu, chưa cấu hình xong |
| 404 | Không có response status hợp lệ | Web application có thể không deploy/start thành công |

Health check của load balancer nên dùng endpoint nhẹ này, không dùng một trang nặng hoặc thao tác clone repository làm probe quá thường xuyên.

Ví dụ kiểm tra thủ công từ mạng nội bộ:

```bash
curl -i http://bitbucket-node-1.internal:7990/status
```

Thay hostname và port theo cấu hình thực tế. Không expose endpoint quản trị hoặc status nội bộ ra internet nếu không có yêu cầu và kiểm soát phù hợp.

### 4.5. Tránh loại node vì một lần chậm

Atlassian khuyến nghị đợi **hai lần health check thất bại liên tiếp** trước khi loại node và cho các kết nối hiện tại một khoảng drain, ví dụ khoảng 30 giây, trước khi remove khỏi pool. Đây là gợi ý cấu hình, không phải ngưỡng bắt buộc cho mọi hệ thống.

Nếu probe quá nhạy:

- Một đợt GC pause ngắn có thể khiến node bị loại không cần thiết.
- Traffic bị dồn lên các node còn lại.
- Việc add/remove liên tục có thể làm cluster dao động.

Nếu probe quá lỏng:

- Node lỗi tiếp tục nhận traffic.
- Người dùng thấy lỗi 5xx, request timeout hoặc Git operation thất bại.

Chọn timeout, interval, failure threshold và drain period sau khi kiểm thử trong staging.

## 5. Database là shared dependency quan trọng

### 5.1. Vì sao database không thể thiếu?

Tất cả application nodes kết nối tới một database dùng chung. Database lưu các dữ liệu quản trị và cộng tác như:

- Người dùng, nhóm và quyền truy cập.
- Project/repository metadata.
- Pull requests, comments, reviewers và trạng thái review.
- Branch permissions, merge checks và cấu hình.
- Một số dữ liệu tích hợp và vận hành của ứng dụng.

Repository Git chứa objects/refs, nhưng database giữ nhiều metadata liên kết với repository. Chỉ sao lưu Git repositories mà không sao lưu database sẽ không khôi phục được đầy đủ trạng thái pull request, quyền và thông tin người dùng.

### 5.2. Dùng external database được hỗ trợ

Bitbucket Data Center production phải kết nối **external database** được liệt kê trong supported platforms của đúng phiên bản. Không dùng H2/HSQLDB bundled cho production Data Center.

Ví dụ nền tảng được tài liệu Bitbucket Data Center 11.0 liệt kê:

| Database | Phiên bản được hỗ trợ trong 11.0 |
| --- | --- |
| PostgreSQL | 16–18 |
| Microsoft SQL Server | 2019, 2022; release notes 11.0 bổ sung SQL Server 2025 |
| Oracle | 19c, 23ai |
| Azure Database for PostgreSQL Flexible Server | Một primary node |
| Amazon Aurora PostgreSQL-compatible | 16–17 theo cấu hình được Atlassian hỗ trợ |

Danh sách trên là ví dụ theo tài liệu 11.0, không phải cam kết hỗ trợ mọi biến thể/managed service. Kiểm tra supported platforms và hướng dẫn kết nối database trước khi cài đặt hoặc nâng cấp.

**MySQL không được Atlassian hỗ trợ cho Bitbucket Data Center** do nguy cơ deadlock khi tải cao. Không chọn MySQL cho cluster mới chỉ vì ứng dụng khác trong tổ chức đang sử dụng nó.

### 5.3. Database HA

Application cluster không tự cung cấp HA cho database. Cần cấu hình HA ở lớp database theo công nghệ được hỗ trợ:

- Primary/standby hoặc managed database multi-AZ.
- Replication health và lag monitoring.
- Cơ chế promote/failover có kiểm soát.
- Endpoint hoặc DNS/service name để ứng dụng kết nối tới primary hiện tại.
- Backup và point-in-time recovery.
- Giới hạn connection pool phù hợp với tổng số application nodes.

Atlassian nêu các cấu hình database HA cụ thể như Amazon RDS Multi-AZ và Amazon Aurora PostgreSQL-compatible theo mô hình **single writer** với standby/reader có thể được promote. Hướng dẫn cài đặt cũng cảnh báo không dùng một database cluster tùy ý; không suy ra rằng mọi cấu hình active-active hoặc multi-primary đều được hỗ trợ. Với on-premises, chỉ dùng topology primary/standby mà database vendor và Atlassian hỗ trợ cho phiên bản Bitbucket đang chạy.

### 5.4. Kiểm tra database dependency

| Kiểm tra | Bằng chứng cần có |
| --- | --- |
| Kết nối từ mọi application node | Mỗi node kết nối được tới DB endpoint/port được cấu hình |
| DNS và route | Hostname resolve đúng; không phụ thuộc một IP tĩnh dễ thay đổi |
| Authentication | Service account có quyền cần thiết; secret không hết hạn |
| Connection pool | Không cạn pool, không vượt max connections của DB |
| Replication | Standby/replica có trạng thái healthy và lag trong ngưỡng |
| Failover | Có thể promote theo runbook; application reconnect được |
| Backup | Có snapshot/dump và point-in-time recovery theo policy |
| Restore | Đã thử restore trên môi trường staging |

Bitbucket có thể dùng tới **80 database connections cho mỗi application node** theo cấu hình mặc định được tài liệu cài đặt nêu. Tính tổng số connections theo số node, pool settings và các clients khác; bảo đảm database `max_connections`/connection limits đủ headroom.

Không coi một TCP port mở là bằng chứng database sẵn sàng. Kiểm tra cần xác minh login, schema, query cơ bản, connection pool và khả năng reconnect.

### 5.5. Failover database cần kiểm thử như một thay đổi dịch vụ

Một bài diễn tập có kiểm soát:

1. Thực hiện trên staging với dữ liệu thử nghiệm.
2. Ghi lại primary, standby, replication lag và endpoint đang dùng.
3. Mô phỏng lỗi primary theo quy trình database vendor.
4. Xác nhận standby được promote đúng vai trò và endpoint được cập nhật.
5. Kiểm tra Bitbucket nodes reconnect; theo dõi DB pool, application logs và request failures.
6. Thực hiện các thao tác kiểm chứng: đọc repository, tạo branch, mở PR thử và thêm comment.
7. Kiểm tra database consistency, không chỉ HTTP status.
8. Ghi thời gian failover thực tế và dữ liệu bị ảnh hưởng.

Không tự kill database production để thử HA. Failover test phải có change window, owner, rollback plan và người theo dõi.

## 6. Shared home và NFS: điểm phụ thuộc thường bị đánh giá thấp

### 6.1. Shared home lưu dữ liệu gì?

Trong cluster, tất cả application nodes mount cùng shared home tại cùng đường dẫn tương đối dưới Bitbucket home. Shared home thường chứa:

- Configuration files.
- Plugins/apps đã cài.
- Attachments, avatars và các dữ liệu dùng chung.
- Encryption keys và secured configuration.
- Trong kiến trúc lưu repository kiểu truyền thống, Git repository data cũng nằm tại đây.

Local home của mỗi application node chứa logs, caches và temporary files. Không đặt dữ liệu cần chia sẻ giữa các nodes vào local home của một node.

### 6.2. Yêu cầu shared filesystem khi Git repositories còn nằm trên NFS

Nếu chưa dùng Bitbucket Mesh hoặc chưa migrate toàn bộ Git repositories sang Mesh, Atlassian yêu cầu shared file system có các đặc điểm:

- Storage hiệu năng cao, tối ưu I/O.
- File server chuyên dụng, tránh chạy thêm workload không liên quan.
- Nằm trong cùng physical data center với application nodes.
- Kết nối qua high-speed LAN; Atlassian nêu 10GbE hoặc Fibre Channel làm ví dụ tham chiếu.
- Tất cả nodes truy cập qua một NFS mount point nhất quán.
- NFS lock service được bật.
- Theo tài liệu hiện hành, NFSv3 là phiên bản được hỗ trợ trong mô hình này do các vấn đề hiệu năng đã biết.

Chỉ thư mục **shared home** được mount chung; các thư mục local home còn lại phải nằm trên storage riêng của từng application node.

NFS server là một dependency có thể ảnh hưởng đồng thời tới mọi application nodes. Nếu NFS dừng hoặc latency tăng cao, Git operations có thể chậm hoặc lỗi dù application processes vẫn đang chạy.

### 6.3. Khi đã chuyển toàn bộ Git repositories sang Mesh

Khi **tất cả** Git repositories đã được migrate sang Bitbucket Mesh, shared home vẫn cần cho dữ liệu không phải repository. Supported platforms 11.0 liệt kê thêm các lựa chọn filesystem cho shared home trong trạng thái này, gồm:

- NFSv3 hoặc NFSv4 trên Linux server chuyên dụng.
- Amazon EFS.
- Amazon FSx for NetApp ONTAP NFS.
- Amazon FSx for OpenZFS.
- Amazon FSx for Lustre.

Điều kiện quan trọng là đã migrate **toàn bộ** Git repositories khỏi shared home. Nếu còn repository trong NFS, không áp dụng các lựa chọn filesystem này chỉ dựa vào việc Mesh đã được cài.

### 6.4. Quyền truy cập và mount consistency

Các application nodes cần truy cập shared home với quyền và identity tương thích:

- Tạo service account phù hợp trên file server.
- Đảm bảo owner/permissions của thư mục shared nhất quán.
- UID/GID của user dịch vụ phải tương ứng trên NFS server và application nodes.
- Dùng cùng mount path trên mọi application node.
- Kiểm tra NFS mount sau reboot; tránh node khởi động Bitbucket trước khi shared home đã mount.
- Theo dõi NFS lock service, inode usage, free space, latency, throughput và IOPS.

Ví dụ lệnh kiểm tra trên Linux:

```bash
findmnt -T /var/atlassian/application-data/bitbucket/shared
df -h /var/atlassian/application-data/bitbucket/shared
df -i /var/atlassian/application-data/bitbucket/shared
mount | grep bitbucket
```

Đường dẫn ví dụ phải thay bằng shared home thực tế. Lệnh chỉ kiểm tra mount/dung lượng/inode; cần kiểm tra thêm quyền đọc/ghi bằng user dịch vụ trong môi trường phù hợp.

### 6.5. Kiểm tra shared home dependency

| Kiểm tra | Câu hỏi |
| --- | --- |
| Mount | Mọi application node có cùng mount point và filesystem không? |
| Read/write | Service account có thể đọc/ghi dữ liệu cần thiết không? |
| Ownership | UID/GID/permissions có nhất quán không? |
| NFS locks | Lock service hoạt động và không có stale lock bất thường? |
| Latency | NFS response time có tăng khi clone/fetch/PR activity cao? |
| Capacity | Dung lượng và inode còn đủ cho tăng trưởng? |
| Failover | File server/storage có redundant path hoặc standby theo thiết kế? |
| Restore | Snapshot có thể restore và Bitbucket đọc được dữ liệu sau restore? |

Không mount shared home bằng cách tạo một thư mục local cùng tên khi NFS mount thất bại. Node có thể khởi động với thư mục rỗng cục bộ và tạo ra trạng thái dữ liệu không nhất quán.

## 7. Bitbucket Mesh: lớp lưu trữ Git phân tán và replicated

### 7.1. Mesh giải quyết vấn đề gì?

Trong mô hình cũ, Git repositories được lưu trên shared NFS filesystem. Các thao tác truy cập refs và loose objects có thể nhạy cảm với latency của NFS. **Bitbucket Mesh** đưa Git processing gần local storage hơn và phân phối repository data qua nhiều Mesh nodes.

Đặc điểm chính:

- Distributed và horizontally scalable Git repository storage.
- Repository được replicate qua nhiều Mesh nodes.
- Các replica có thể phục vụ read/write traffic.
- Khi một Mesh node mất kết nối, repository vẫn có thể được phục vụ từ replica còn lại nếu replication và node health đáp ứng.
- Node trở lại có thể tự repair/rebalance replica theo cơ chế Mesh.

Mesh giúp giảm vai trò NFS trong việc lưu Git repositories; nó không thay thế database, shared home cho dữ liệu còn lại, load balancer hay OpenSearch.

### 7.2. Số node và replication factor

Để bắt đầu migrate Git repositories sang Mesh, tài liệu yêu cầu kết nối ít nhất **ba Mesh nodes** với Bitbucket Data Center. Replication factor mặc định cho repository là **3**.

Một Mesh node cần:

- Home directory riêng, không chia sẻ với application nodes hoặc Mesh nodes khác.
- CPU, memory, disk I/O và network đủ cho workload Git.
- NTP/time synchronization.
- Kết nối nhanh, latency thấp giữa Mesh nodes.
- Git version và platform nằm trong compatibility matrix.
- Kết nối gRPC từ Bitbucket application nodes.

Không dùng chung Mesh node home. Nếu hai Mesh nodes ghi vào cùng một home directory, dữ liệu và state của từng node có thể xung đột.

### 7.3. Mạng và gRPC

Bitbucket Data Center giao tiếp với Mesh qua gRPC. Ví dụ log startup của Mesh có thể hiển thị port **7777**, nhưng port có thể được tùy chỉnh trong cấu hình Mesh.

Quy tắc bảo vệ:

- Chỉ cho phép application nodes và Mesh nodes đã đăng ký truy cập đúng service ports.
- Không expose gRPC port ra public internet.
- Nếu network không hoàn toàn tin cậy, cấu hình TLS cho gRPC theo tài liệu.
- Quản lý certificate chain, private key và expiry.
- Theo dõi latency, packet loss, retransmits và connection errors giữa application ↔ Mesh và Mesh ↔ Mesh.

### 7.4. Availability zones cho Mesh

Mesh hỗ trợ phân bố repository replicas qua nhiều availability zones. Một repository có replication factor 3 có thể được lưu trên ba Mesh nodes; khi nodes được gán vào các zones khác nhau, dữ liệu có thể tiếp tục sẵn sàng khi một zone gặp sự cố.

Các điểm cần lưu ý theo tài liệu Atlassian:

- RTT giữa Mesh nodes và application nodes nên dưới **5 ms** khi dùng cấu hình availability-zone-aware.
- Cần nhiều hơn số Mesh nodes tối thiểu là ba để áp dụng mô hình AZ theo hướng dẫn.
- Việc phân bố application nodes qua nhiều availability zones chỉ được hỗ trợ sau khi tất cả Git repositories đã được migrate sang Mesh; độ trễ tới Mesh/database có thể ảnh hưởng performance.
- Replication/rebalancing khi thêm node hoặc thay đổi zone có thể chạy nền và mất thời gian.
- Zone được gán khi đăng ký node; thay đổi có thể yêu cầu xóa node khỏi cluster và đăng ký lại.
- Node đầu tiên được thêm vào một zone có thể nhận nhiều repository data để đạt replication factor; phải có đủ disk capacity.

Multi-AZ không tự động có nghĩa là DR toàn vùng. Cần đánh giá latency, chi phí cross-zone, database placement, shared home, OpenSearch và network path cùng lúc.

### 7.5. Khi nào Mesh chưa giải quyết được shared storage?

| Trạng thái | Git repository data | Shared home vẫn cần? |
| --- | --- | --- |
| Chưa cài Mesh | NFS/shared home | Có |
| Có Mesh nodes nhưng chưa migrate repository | Vẫn có thể nằm trên NFS | Có, và vẫn phải đáp ứng yêu cầu NFS cho repository data |
| Một phần repository đã migrate | Phân chia giữa Mesh và shared home | Có; NFS vẫn phải hỗ trợ repositories còn lại |
| Tất cả repositories đã migrate | Mesh nodes | Có, cho plugins/config/attachments và dữ liệu dùng chung khác |

### 7.6. Thêm hoặc loại bỏ Mesh node

Trước khi thêm node:

1. Kiểm tra version compatibility và platform requirements.
2. Provision riêng home directory và storage.
3. Xác nhận disk capacity, CPU, memory và network.
4. Đồng bộ thời gian.
5. Cấu hình gRPC/TLS và firewall.
6. Đăng ký node trong Administration → Git → Bitbucket Mesh.
7. Chờ node healthy và replication/rebalancing hoàn tất.

Trước khi loại bỏ node:

- Không xóa node đang giữ replica duy nhất của repository.
- Bảo đảm các node còn lại đủ disk để nhận dữ liệu.
- Tài liệu yêu cầu có hơn ba Mesh nodes để remove node; nếu cần thay thế, thêm node mới trước.
- Chờ trạng thái deleting/rebalancing hoàn tất.
- Xác minh repository replicas và Git operations sau khi node biến mất.

Không xóa thư mục Mesh home thủ công để thay cho thao tác remove node trong Bitbucket.

## 8. Search server và các dịch vụ tích hợp

### 8.1. Remote OpenSearch

Bitbucket Data Center 11.0 sử dụng **remote OpenSearch** cho code search. OpenSearch có thể là:

- Một search server độc lập.
- Một search cluster đặt sau load balancer.

Bitbucket chỉ có **một remote connection endpoint** tới search service cho cả cluster. Nếu OpenSearch triển khai nhiều nodes, load balancer hoặc endpoint phía search chịu trách nhiệm phân phối traffic.

Code search hữu ích cho việc tìm project, repository và nội dung code, nhưng không phải thành phần cốt lõi của Git transport. Nếu search server dừng, trải nghiệm tìm kiếm bị ảnh hưởng; clone/fetch/push có thể vẫn hoạt động nếu các dependencies khác khỏe.

### 8.2. HA và phục hồi search index

Để tăng availability:

- Triển khai OpenSearch theo kiến trúc cluster/managed service được hỗ trợ.
- Đặt search endpoint sau load balancer hoặc endpoint ổn định.
- Theo dõi cluster health, shard allocation, disk watermark, heap và indexing backlog.
- Kiểm tra TLS/authentication giữa Bitbucket và OpenSearch.
- Cấu hình timeout/retry theo khuyến nghị và kiểm tra behavior khi search node fail.

Search indexes có thể được xây dựng lại từ dữ liệu trong home directory và database. Vì vậy, theo tài liệu backup Bitbucket, không nhất thiết phải backup OpenSearch data directory như nguồn dữ liệu chính. Tuy nhiên, thời gian rebuild có thể kéo dài và ảnh hưởng tới code search.

### 8.3. External directories, LDAP/AD và SSO

Bitbucket có thể tích hợp LDAP/Active Directory hoặc hệ thống identity/SSO. Đây là dependency của luồng đăng nhập và quản lý user/group:

- Nếu directory service ngừng, người dùng mới có thể không đăng nhập hoặc không đồng bộ group được.
- User session hiện tại có thể vẫn tồn tại trong thời gian session còn hiệu lực; không coi điều đó là directory đang khỏe.
- Thay đổi group membership/permission có thể không được cập nhật đúng lúc.
- TLS certificate, DNS, service account và bind credentials của directory cần được giám sát.

Kiểm thử:

1. Đăng nhập bằng một test account được phép.
2. Xác minh group membership và quyền repository.
3. Mô phỏng directory unavailable trên staging.
4. Kiểm tra hành vi đăng nhập mới, session hiện tại và đồng bộ nhóm.
5. Khôi phục directory và xác nhận sync trở lại.

Không vô hiệu hóa authentication hoặc chuyển sang local admin account trong production chỉ để kiểm tra failover.

### 8.4. SMTP, Jira và tích hợp bên ngoài

Các tích hợp khác có thể không làm Git transport dừng nhưng vẫn ảnh hưởng quy trình nhóm:

| Dependency | Khi lỗi | Cần kiểm tra |
| --- | --- | --- |
| SMTP/mail relay | Notification email không gửi được | DNS, TLS, authentication, queue và retry |
| Jira/application links | Issue links, development panel hoặc liên kết ticket lỗi | Base URL, OAuth/app link, DNS và certificate |
| Webhook receiver | Event không được xử lý | DNS, TLS, delivery status, retry và receiver health |
| LDAP/AD/SSO | Login hoặc group sync bị ảnh hưởng | Bind account, TLS, DNS và directory availability |
| Proxy/CDN/WAF | Request bị chặn hoặc headers sai | Proxy rules, trusted headers, timeouts và TLS |
| Secret store | Service không lấy được secrets cần thiết | Credential, policy, network và key availability |

Xác định dependency nào nằm trên đường xử lý request chính, dependency nào chỉ ảnh hưởng chức năng phụ. Mục tiêu là biết **phạm vi suy giảm** và ưu tiên phục hồi hợp lý.

## 9. DNS, TLS, NTP và network segmentation

### 9.1. DNS

DNS ảnh hưởng tới URL người dùng, load balancer, database endpoint, OpenSearch, Mesh, LDAP và SMTP. Kiểm tra:

- Bitbucket base URL resolve tới load balancer đúng.
- Application nodes resolve được tất cả dependency hostnames.
- DNS TTL phù hợp với quy trình failover và cache behavior.
- Không hardcode IP thay đổi thường xuyên trong cấu hình.
- DNS resolver nội bộ có HA và monitoring.
- Reverse lookup nếu hệ thống tích hợp yêu cầu.

Nếu DNS failover được dùng để chuyển sang DR site, phải tính TTL, resolver cache và thời gian client cập nhật.

### 9.2. TLS certificates

Certificate hết hạn hoặc chain không tin cậy có thể làm hỏng kết nối HTTPS, LDAPS, SMTP TLS, OpenSearch hoặc gRPC Mesh. Theo dõi:

- Expiry date và cảnh báo trước hạn.
- Subject Alternative Names khớp hostname thực tế.
- Certificate chain/intermediate đầy đủ.
- Truststore của Java/application và các dịch vụ tích hợp.
- Quy trình rotation không làm tất cả nodes dùng certificate khác nhau ngoài kế hoạch.
- Private keys được lưu và backup an toàn.

Sau khi rotate certificate, xác minh từ từng application node tới dependency, không chỉ kiểm tra từ laptop quản trị.

### 9.3. Network path và firewall

Ma trận dưới đây mô tả **hướng giao tiếp**, không phải danh sách port cố định cho mọi cài đặt:

| Nguồn | Đích | Mục đích | Kiểm soát |
| --- | --- | --- | --- |
| Users/Git clients | Load balancer | HTTPS và SSH | Public ingress, TLS, WAF/rate limits theo policy |
| Load balancer | Application nodes | HTTP(S) và SSH/TCP forwarding | Chỉ LB được phép tới app listener |
| Application nodes | Application nodes | Hazelcast cluster communication | Default 5701; chỉ cluster nodes |
| Application nodes | Database | SQL connection | Chỉ app nodes và DB endpoints |
| Application nodes | Shared home | NFS | Chỉ app nodes, mount/lock policy đúng |
| Application nodes | OpenSearch endpoint | Search requests | Một remote endpoint từ Bitbucket cluster |
| Application nodes | Mesh nodes | gRPC | Port cấu hình; ví dụ startup log 7777 |
| Mesh nodes | Mesh nodes | Replication/cluster communication | Mạng nội bộ, latency thấp |
| Application/Mesh nodes | DNS/NTP | Name resolution/time sync | Resolver và time sources được quản trị |
| Application nodes | LDAP/SMTP/Jira/secret store | Integrations | Chỉ mở endpoint cần thiết, TLS/auth |

Không mở tất cả port giữa mọi subnet. Dùng allowlist theo source/destination/service, log denied traffic và review firewall changes trong change management.

### 9.4. Network isolation

Atlassian khuyến nghị mạng tốc độ cao, latency thấp giữa cluster nodes. Có thể tách network adapter/VLAN cho inter-server communication để traffic người dùng không làm nghẽn traffic cluster hoặc Mesh.

Trong staging, đo:

- Round-trip latency và jitter giữa application nodes.
- Latency từ application tới database, shared home, OpenSearch và Mesh.
- Packet loss, retransmits, connection resets.
- Throughput trong lúc clone/fetch/push lớn.
- DNS lookup time và TLS handshake time.

Chỉ ping thành công không chứng minh ứng dụng có thể sử dụng database, NFS hoặc gRPC; kiểm tra giao thức và service thực tế.

## 10. Monitoring và health checks theo từng lớp

### 10.1. Không chỉ giám sát URL người dùng

Một request tới trang đăng nhập thành công không chứng minh database, shared home, Mesh, OpenSearch và integrations đều khỏe. Thiết kế monitoring cần theo dõi cả:

- **Synthetic checks:** truy cập URL, đăng nhập bằng test account, đọc repository thử, clone/fetch/push vào repo kiểm thử theo lịch.
- **Application:** `/status`, HTTP 5xx, response time, thread pool, JVM heap, garbage collection, CPU, memory và disk.
- **Cluster:** node membership, Hazelcast connectivity, time drift và số node đang nhận traffic.
- **Database:** availability, connection count, pool wait, query latency, replication lag, storage và failover events.
- **Shared home:** mount state, NFS latency, locks, IOPS, throughput, free space và inode.
- **Mesh:** node health, replica count, replication/rebalance state, disk, gRPC errors và Git request latency.
- **OpenSearch:** cluster health, shard allocation, disk watermark, heap, indexing backlog và search latency.
- **Network:** packet loss, retransmits, DNS latency, TLS handshake, connection resets và route changes.
- **External services:** LDAP/SSO, SMTP, Jira links, webhook receivers và secret store.

### 10.2. Health check của load balancer

Với mỗi application node, ghi nhận:

| Metric | Cần theo dõi | Phản ứng |
| --- | --- | --- |
| `/status` | RUNNING/ERROR/STARTING/STOPPING | Chỉ đưa node RUNNING vào pool |
| HTTP 5xx | Tỷ lệ và xu hướng theo node | So với lỗi chung và lỗi riêng từng node |
| Response time | p95/p99 theo endpoint | Phân biệt app, DB, NFS và network latency |
| Active connections | Số request/session | Kiểm tra node mất cân bằng hoặc quá tải |
| JVM/GC | Heap, pause time, allocation pressure | Tìm node bị pause dài hoặc memory pressure |
| Cluster membership | Số node đang join | Điều tra node rời/vào lặp lại |

Không remove node chỉ vì một lần probe chậm. Dùng failure threshold, connection draining và cảnh báo theo xu hướng như phần load balancer.

### 10.3. Metric và log cho database

Theo dõi:

- Primary/standby role và thời điểm chuyển vai trò.
- Replication lag, WAL/log shipping backlog.
- Connections in use, max connections, pool wait time.
- Slow queries, lock waits, deadlocks và transaction failures.
- Disk usage, IOPS, latency và backup completion.
- Database errors trong application logs.

Nếu cả ba application nodes đồng loạt báo database timeout, hãy kiểm tra database/network trước khi restart tất cả application nodes.

### 10.4. Metric cho shared home/NFS

Theo dõi:

- Mount availability trên từng application node.
- NFS operation latency, retransmits và timeout.
- File lock errors, stale handles và permission denied.
- Read/write throughput và queue depth.
- Capacity, inode và growth rate.
- NFS server CPU, memory, network và disk health.

Một NFS mount còn hiện trong `findmnt` nhưng không trả lời I/O vẫn có thể làm application threads treo. Synthetic file read/write và NFS telemetry giúp phát hiện tình trạng này.

### 10.5. Metric cho Mesh

Theo dõi:

- Số Mesh nodes registered/enabled/healthy.
- Repository replication factor và replica placement.
- Node disk usage, inode, I/O latency.
- gRPC connection failures và certificate errors.
- Repository repair/rebalance jobs.
- Git clone/fetch/push success rate và latency.

Nếu Mesh node bị disable hoặc mất kết nối, xác định repository nào bị ảnh hưởng và số replica còn lại trước khi remove node hoặc thay đổi placement.

### 10.6. Metric cho OpenSearch

Theo dõi:

- Cluster health và trạng thái shard.
- Disk watermarks và heap pressure.
- Search query latency và error rate.
- Indexing backlog, indexing failures và rebuild progress.
- Kết nối từ Bitbucket tới endpoint remote.

Nếu code search hỏng nhưng Git clone/push vẫn chạy, cô lập vấn đề ở OpenSearch thay vì restart toàn bộ application cluster.

### 10.7. Dashboard theo dependency

Một dashboard hữu ích hiển thị:

| Nhóm | Trạng thái | Tín hiệu chính |
| --- | --- | --- |
| Application cluster | Healthy / Degraded / Down | Nodes active, `/status`, 5xx, latency |
| Load balancer | Healthy / Degraded / Down | Backend count, listener, TLS, connection errors |
| Database | Healthy / Degraded / Down | Primary, replication lag, connections, query latency |
| Shared home | Healthy / Degraded / Down | NFS mounts, I/O latency, capacity |
| Mesh | Healthy / Degraded / Down | Registered nodes, replicas, gRPC, storage |
| OpenSearch | Healthy / Degraded / Down | Cluster health, shards, indexing, search latency |
| Identity/integrations | Healthy / Degraded / Down | LDAP/SSO, SMTP, Jira, webhook |

Định nghĩa ngưỡng theo baseline thực tế. Không lấy một giá trị CPU hoặc latency chung trên internet làm SLA cho mọi repository/workload.

## 11. Backup nhất quán và khôi phục dữ liệu

### 11.1. Ba nguồn dữ liệu bắt buộc

Một backup đầy đủ cần capture nhất quán:

1. **Shared home** trên filesystem: repository data nếu còn lưu trên NFS, plugins, attachments, configuration và các file dùng chung.
2. **Database:** pull requests, comments, users, groups, permissions và metadata.
3. **Mỗi Mesh node home** nếu sử dụng Mesh để quản lý Git repositories.

Ngoài ra phải backup encryption keys và secured configuration trong shared home:

```text
BITBUCKET_HOME/shared/keys
BITBUCKET_HOME/shared/secured
BITBUCKET_HOME/shared/secrets-config.yaml
```

Mất các file này có thể khiến Bitbucket không giải mã được secrets đã lưu và không khởi động/hoạt động đúng sau restore.

### 11.2. Backup cần đồng bộ thời điểm

Database và filesystem chứa repository phải phản ánh một trạng thái tương thích. Nếu database snapshot lấy ở thời điểm T1 nhưng shared home snapshot lấy ở thời điểm T2 trong lúc repository/PR đang thay đổi, khi restore có thể xuất hiện inconsistency giữa Git repositories và metadata.

Các chiến lược phổ biến:

| Chiến lược | Đặc điểm | Điều kiện |
| --- | --- | --- |
| **Zero Downtime Backup** | Snapshot filesystem và database gần như cùng thời điểm, không cần lock Bitbucket trong suốt quá trình | Shared home dùng block-level atomic snapshots; database có atomic snapshot hoặc PITR tại cùng thời điểm |
| **DIY Backup** | Khóa/đóng băng Bitbucket trong khoảng ngắn để tạo snapshot nhất quán | Script snapshot filesystem/database theo vendor |
| **Offline snapshot** | Dừng toàn bộ Bitbucket nodes rồi snapshot shared home và database | Có maintenance window |

Zero Downtime Backup yêu cầu shared home filesystem hỗ trợ atomic block-level snapshots và database có thể snapshot hoặc khôi phục về cùng thời điểm. Không thể coi một lệnh copy file thông thường là backup nhất quán.

### 11.3. Không dùng rsync để replicate Git repository đang hoạt động

Atlassian cảnh báo phương pháp như **rsync** không đảm bảo tính toàn vẹn khi repository có thể thay đổi trong lúc copy. Một repository có thể được ghi giữa chừng, khiến bản sao nhận một tập file không cùng trạng thái.

Với DR replication:

- Dùng filesystem atomic snapshots hoặc công nghệ replication đảm bảo snapshot consistency.
- Database replication/PITR phải đáp ứng RPO.
- Nếu dùng Mesh, mỗi Mesh node home cũng cần cơ chế replication/snapshot tương ứng.
- Kiểm tra backup có thể restore, không chỉ kiểm tra job copy báo thành công.

### 11.4. Tần suất và retention

Atlassian khuyến nghị tối thiểu:

- Backup ít nhất hàng ngày.
- Retain backup ít nhất một tháng.
- Lưu backup ở vị trí offsite.
- Thường xuyên restore thử trong staging để xác minh backup thực sự dùng được.

Tổ chức có RPO thấp hơn cần tăng tần suất snapshot/replication theo yêu cầu và khả năng database/storage.

### 11.5. OpenSearch có cần backup?

OpenSearch index được tạo từ repository content và database metadata. Theo tài liệu Atlassian, index có thể được xây dựng lại từ nguồn dữ liệu này nên không phải nguồn dữ liệu cốt lõi bắt buộc để khôi phục toàn bộ Bitbucket.

Tuy nhiên, rebuild index trên repository lớn có thể tốn thời gian. Có thể chọn:

- Không replicate index; chấp nhận code search bị suy giảm trong thời gian rebuild.
- Backup/restore index theo tần suất thấp.
- Snapshot thường xuyên hơn nếu thời gian khôi phục search là yêu cầu business.

Quyết định này ảnh hưởng thời gian khôi phục chức năng search, không thay đổi yêu cầu backup shared home/database/Mesh.

### 11.6. Kiểm tra backup

Mỗi lần diễn tập restore cần xác minh:

- Bitbucket start thành công.
- Database schema/data đúng và không có lỗi kết nối.
- Repositories có thể browse/clone/fetch.
- Pull requests, comments, users, groups và permissions tồn tại.
- Attachments, avatars, plugins và cấu hình cần thiết hoạt động.
- Encryption keys/secrets giải mã được.
- Mesh nodes được kết nối và repository replicas healthy.
- Search index hoạt động hoặc rebuild theo kế hoạch.
- Application links, webhook và SMTP được trỏ tới môi trường test, không gửi nhầm event ra production.

## 12. Disaster Recovery giữa hai site

### 12.1. Chọn mô hình standby

Một phương án DR thường dùng là **cold standby**:

- Site primary đang phục vụ người dùng.
- Site standby được provision sẵn nhưng Bitbucket application/Mesh chưa chạy.
- Shared home, database và từng Mesh home được replicate tới standby.
- Khi primary mất, operator dừng/khóa đường ghi từ primary, promote dữ liệu standby rồi khởi động standby.

Cold standby giảm chi phí vận hành nhưng RTO có thể dài hơn do phải thực hiện các bước thủ công. Warm/hot standby có thể giảm RTO nhưng phức tạp hơn và cần xác minh mô hình được Atlassian hỗ trợ cho phiên bản đang chạy.

### 12.2. Thành phần phải được replicate

| Thành phần | DR requirement | Lưu ý |
| --- | --- | --- |
| Shared home | Atomic snapshot-level replication tới standby | Bao gồm config, plugins, attachments, keys/secrets và dữ liệu không nằm trong Mesh |
| Database | Replication/PITR tới standby | Phải đạt RPO và có quy trình promote |
| Mesh node homes | Replicate home directory của từng Mesh node | Giữ integrity của Git repository data |
| OpenSearch | Tùy chọn snapshot/replication | Index có thể rebuild; không phải nguồn dữ liệu cốt lõi |
| Application nodes | Provision sẵn cùng version/config hoặc triển khai theo runbook | Standby không được chạy song song với primary trong mô hình cold standby |
| Load balancer/DNS | Chuẩn bị endpoint/cutover | Cần quyền thay đổi và TTL phù hợp |
| Certificates/secrets | Backup và có thể sử dụng tại standby | Đảm bảo hostname, trust chain và key permissions |

DR chỉ đạt nếu cả ba nguồn dữ liệu chính — shared home, database và Mesh node homes (nếu dùng Mesh) — có thể khôi phục về trạng thái tương thích.

### 12.3. Replicate filesystem đúng cách

Bitbucket yêu cầu công nghệ replication giữ được integrity của Git repositories trên disk. Snapshot cấp block/atomic là phương án phù hợp vì mọi file trong snapshot phản ánh cùng một thời điểm.

**Không dùng rsync để sao chép trực tiếp một repository đang được ghi** như phương án DR. Repository có thể thay đổi giữa lúc transfer, làm bản sao bị inconsistent.

Lập lịch snapshot/replication theo RPO. Ví dụ nếu RPO mục tiêu là 5 phút, interval và thời gian hoàn tất replication phải đáp ứng được mục tiêu đó trong điều kiện tải thực tế; chỉ đặt cron mỗi 5 phút chưa chứng minh RPO 5 phút.

### 12.4. Database replication và RPO

Database vendor cung cấp các cách replication khác nhau. Khi chọn:

- Đo replication lag và cảnh báo khi vượt RPO.
- Xác định sync/async replication và nguy cơ mất transaction gần nhất.
- Kiểm tra cách promote standby thành writable primary.
- Ngăn primary cũ tiếp tục ghi sau khi promote standby.
- Xác minh endpoint/JDBC URL ở standby.
- Thực hiện kiểm tra dữ liệu sau failover.

Không coi standby database đã online là bằng chứng nó có đầy đủ các transaction mới nhất.

### 12.5. Cấu hình standby không được kết nối nhầm production

Trong cold standby, không khởi động Bitbucket/Mesh ở site DR trước khi thực hiện failover hoặc một bài test đã cô lập hoàn toàn. Shared home được replicate từ primary có thể chứa `bitbucket.properties` trỏ tới:

- Database primary.
- Search server primary.
- Hazelcast members của cluster primary.
- Mesh nodes ở site primary.
- Mail server, Jira và webhook receivers production.

Trước khi start standby, cập nhật các endpoint/config cần thiết để trỏ tới standby. Theo runbook DR của Bitbucket, đặt `disaster.recovery=true` trong `bitbucket.properties` của standby cùng với JDBC URL, search endpoint và Hazelcast member list phù hợp. Không để standby vô tình ghi vào database hoặc storage primary.

### 12.6. Quy trình failover cấp cao

```mermaid
flowchart TD
    A["Declare disaster<br/>incident commander"] --> B["Fence primary<br/>ngăn mọi write mới"]
    B --> C["Pause replication<br/>chốt replication point"]
    C --> D["Promote standby database"]
    D --> E["Promote shared home<br/>và Mesh homes"]
    E --> F["Cập nhật standby config<br/>DB, Search, Mesh, cluster"]
    F --> G["Start Mesh nodes"]
    G --> H["Start một Bitbucket app node"]
    H --> I["Integrity / health checks"]
    I --> J{"Core validation PASS?"}
    J -- "No" --> K["Giữ site cô lập<br/>điều tra hoặc restore"]
    J -- "Yes" --> L["Start remaining app nodes"]
    L --> M["Cut over LB / DNS"]
    M --> N["Smoke tests và thông báo<br/>dịch vụ phục hồi"]
```

Đây là trình tự khái quát. Lệnh promote/snapshot phụ thuộc database và filesystem vendor. Phải dùng runbook đã được kiểm thử cho đúng môi trường.

### 12.7. Những bước xác minh trước khi mở traffic

1. Primary đã bị fence; không thể tiếp tục nhận writes.
2. Standby database đã được promote và writable.
3. Shared home và Mesh homes đã được promote từ snapshot/replication point đã chốt.
4. Mesh nodes standby đã khởi động và endpoint được cập nhật đúng.
5. `bitbucket.properties` trỏ đúng DB, OpenSearch, Mesh và Hazelcast members standby.
6. Start một application node và xem logs.
7. Chạy integrity checks theo hướng dẫn Bitbucket Data Center.
8. Kiểm tra repository browse/clone/fetch/push trên repo thử.
9. Kiểm tra PR, comments, users, groups, permissions và attachments.
10. Start các application nodes còn lại và xác minh cluster membership.
11. Chuyển load balancer/DNS/proxy tới site standby.
12. Theo dõi error rate, latency, Mesh replicas, database connections và webhook/email integrations.

Trong `bitbucket.properties`, runbook DR yêu cầu ít nhất kiểm tra các thuộc tính phù hợp với standby:

```properties
disaster.recovery=true
jdbc.url=<STANDBY_DATABASE_URL>
plugin.search.config.baseurl=<STANDBY_OPENSEARCH_URL>
hazelcast.network.tcpip.members=<STANDBY_CLUSTER_NODE_ADDRESSES>
```

Đây là mẫu minh họa, không phải giá trị cấu hình có thể copy nguyên trạng. Cập nhật URL/IP theo standby thực tế; nếu dùng Mesh, cập nhật Mesh node URLs trong database/administrative procedure theo hướng dẫn DR trước khi mở traffic.

### 12.8. Failback về primary

Không đơn giản bật lại primary sau khi DR đã nhận writes. Trong thời gian standby hoạt động, dữ liệu có thể đã thay đổi. Có hai hướng phổ biến:

- Lên maintenance window, backup đầy đủ standby shared home/database/Mesh homes, rồi restore sang primary.
- Đảo vai trò replication để standby trở thành nguồn mới và primary cũ làm standby; sau khi đồng bộ xong mới cut back.

Trước failback:

- Chốt nguồn dữ liệu authoritative.
- Xác nhận không có hai site cùng nhận writes.
- Đồng bộ database, shared home và từng Mesh home.
- Cập nhật application links, DNS, certificates, mail và search endpoints.
- Test trên site nhận traffic trước khi chuyển người dùng.

## 13. Runbook xử lý sự cố theo loại dependency

### 13.1. Application node lỗi

1. Xem `/status`, application logs và cluster membership.
2. Kiểm tra CPU, memory, JVM heap, GC pauses và disk.
3. Xác nhận load balancer đã ngừng gửi traffic tới node.
4. Kiểm tra Hazelcast connectivity và network.
5. Khởi động lại node theo quy trình khi đã hiểu nguyên nhân.
6. Chờ node join cluster và vượt health check.
7. Đưa node trở lại pool và theo dõi error rate.

Không restart tất cả nodes cùng lúc nếu chỉ một node bị lỗi; điều đó có thể làm mất toàn bộ application capacity.

### 13.2. Load balancer lỗi

1. Kiểm tra listener HTTP/HTTPS và TCP/SSH.
2. Xác định LB active/standby hoặc managed service health.
3. Chuyển VIP/DNS theo runbook của LB.
4. Kiểm tra sticky sessions và backend health.
5. Kiểm tra TLS certificate/headers/base URL.
6. Smoke test web UI, REST API, Git over HTTPS và Git over SSH.

### 13.3. Database lỗi

1. Kiểm tra primary status, replication lag và database logs.
2. Xác định lỗi do DB, network, DNS, credentials hay connection pool.
3. Nếu cần failover, thực hiện promote theo database vendor và incident commander.
4. Xác nhận endpoint/JDBC connection mới.
5. Theo dõi application reconnect và database connection pool.
6. Kiểm tra thao tác repository/PR sau khi DB ổn định.

Không restore database backup cũ chỉ để xử lý một lỗi kết nối tạm thời; restore có thể làm mất metadata mới.

### 13.4. Shared home/NFS lỗi

1. Xác định node nào mất mount hoặc I/O timeout.
2. Kiểm tra NFS server, network path, lock service, capacity và permissions.
3. Tránh restart application nodes hàng loạt khi filesystem vẫn không truy cập được.
4. Nếu có storage failover, chuyển theo vendor runbook.
5. Xác minh shared home mount đúng path trên mọi node.
6. Chạy kiểm tra read/write bằng service account và health check.
7. Kiểm tra repository/attachments/config trước khi mở lại traffic.

Không tạo thư mục local thay thế mount NFS đang mất.

### 13.5. Mesh node lỗi

1. Xác định node state, disk, home directory, gRPC logs và network.
2. Kiểm tra replication factor và replica placement của repository bị ảnh hưởng.
3. Không remove node nếu số node còn lại không đủ giữ dữ liệu/replicas.
4. Nếu thay thế node, provision node mới và đăng ký theo quy trình.
5. Chờ replication/rebalance hoàn tất.
6. Xác minh clone/fetch/push trên repository đã được lưu trữ qua Mesh.

### 13.6. OpenSearch lỗi

1. Xác minh application nodes còn kết nối endpoint remote.
2. Kiểm tra cluster health, shards, disk watermark và indexing backlog.
3. Nếu OpenSearch offline, thông báo chức năng code search bị suy giảm.
4. Khôi phục search cluster hoặc rebuild index theo hướng dẫn.
5. Xác nhận kết quả tìm kiếm đầy đủ trước khi đóng incident.

Không restart toàn bộ Bitbucket cluster chỉ vì OpenSearch đang rebuild index.

### 13.7. LDAP/SSO/DNS/TLS lỗi

- Kiểm tra resolver, route, certificate chain và expiry.
- Kiểm tra service account/bind credentials và policy.
- Xác định phạm vi: login mới, group sync, Git operations hay toàn bộ HTTP.
- Khôi phục dependency tại nguồn.
- Xác minh user login, group/permission và application links.

Không tắt TLS validation hoặc bypass authentication như một workaround không được phê duyệt.

## 14. Bảo trì, thêm node và nâng cấp cluster

### 14.1. Thêm application node

Trước khi provision:

1. Kiểm tra capacity và lý do cần thêm node.
2. Dùng configuration management hoặc VM image đã được chuẩn hóa.
3. Đảm bảo cùng OS, Java, Bitbucket version, timezone và JVM settings.
4. Mount đúng shared home tại cùng path.
5. Mở đúng firewall rules cho Hazelcast và dependencies.
6. Cài Bitbucket theo cùng cấu hình và start node.
7. Kiểm tra Administration → Settings → Clustering để xác nhận node đã join.
8. Kiểm tra logs trên node mới và các node hiện hữu.
9. Chỉ đưa node vào load balancer sau khi health check đạt.

Không cho node mới nhận traffic chỉ vì process đã start; cần xác minh cluster membership và truy cập shared dependencies.

### 14.2. Loại bỏ hoặc bảo trì application node

1. Drain traffic từ load balancer.
2. Chờ các request/kết nối hiện tại hoàn tất theo drain policy.
3. Xác nhận cluster còn đủ capacity.
4. Stop node theo quy trình.
5. Kiểm tra cluster membership và health trên các node còn lại.
6. Bảo trì/patch node.
7. Start node, xác nhận join cluster rồi mới đưa trở lại pool.

Không shutdown nhiều nodes cùng lúc khi cluster không còn đủ capacity hoặc đang có sự cố dependency.

### 14.3. Rolling upgrade và downtime

Bitbucket Data Center có thể hỗ trợ **upgrade không downtime cho bug-fix update trong cùng feature release** theo hướng dẫn tương ứng. Nâng cấp major/minor hoặc platform release thường cần maintenance window và downtime.

Trước mọi upgrade:

- Xác định upgrade path và đọc version-specific notes.
- Kiểm tra supported platforms, Java, database, Git và OpenSearch.
- Kiểm tra Marketplace apps và in-house apps tương thích.
- Chạy Support Tools/Log Analyzer để tìm lỗi tồn tại.
- Tạo full backup shared home, database và Mesh homes nếu dùng Mesh.
- Thử upgrade trên staging clone.
- Chuẩn bị rollback/restore plan và thông báo người dùng.

### 14.4. Lưu ý riêng cho Bitbucket Data Center 11.0

Bitbucket Data Center 11.0 là **platform release** có thay đổi tương thích app:

- Yêu cầu Java 25.
- Release notes bổ sung Microsoft SQL Server 2025 vào supported platforms.
- Java 21 bị loại khỏi supported platforms của 11.0.
- App dựa vào runtime plugin transformation cần được chuyển sang transformerless format.
- App dùng các library không còn được Bitbucket export có thể phải bundle dependency.
- Các app không tương thích có thể bị disable khi upgrade.
- 11.0 bổ sung khả năng import/export repositories trên Mesh clusters.

Không nâng cấp trực tiếp production chỉ vì installer chạy được. Kiểm tra app compatibility và thử các tích hợp quan trọng trên staging trước.

### 14.5. Quy trình nâng cấp major/minor

1. Thông báo maintenance window và freeze thay đổi phù hợp.
2. Chụp backup đầy đủ theo chiến lược đã chọn.
3. Dừng tất cả application nodes theo hướng dẫn.
4. Chặn traffic từ load balancer trong lúc nâng cấp.
5. Cài phiên bản mới vào installation directory mới và trỏ tới home hiện tại theo hướng dẫn.
6. Áp dụng các customization/config đã được review.
7. Start từng node một; không start tất cả cùng lúc.
8. Kiểm tra cluster connectivity, DB, shared home, Mesh và OpenSearch.
9. Kiểm tra apps, authentication, Git operations, PRs và pipelines.
10. Mở lại traffic khi smoke tests và owner sign-off đạt.

Không trộn upgrade application version với database migration, storage migration và thay đổi network lớn trong cùng một cửa sổ nếu chưa có kế hoạch riêng cho từng thay đổi.

## 15. Kiểm thử HA và failover có kiểm soát

### 15.1. Nguyên tắc kiểm thử

Kiểm thử HA cần có:

- Staging environment có topology gần production.
- Người phụ trách và change window.
- Tải nền đại diện cho workload thực.
- Metrics/logs được thu thập trước, trong và sau thử nghiệm.
- Tiêu chí pass/fail, giới hạn tác động và rollback.
- Không đưa lỗi cố ý vào production nếu chưa có chương trình resilience testing được phê duyệt.

### 15.2. Ma trận failure tests

| Thành phần được thử | Kịch bản | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| Application node | Stop một node | LB loại node; nodes còn lại phục vụ request | `/status`, 5xx, cluster membership |
| Load balancer | Chuyển active sang standby | URL và SSH endpoint tiếp tục hoạt động | HTTPS, SSH clone/fetch |
| Database | Failover primary trong staging | Bitbucket reconnect; metadata còn nhất quán | DB role, app logs, PR test |
| Shared home | Giả lập storage path unavailable | Alert xuất hiện; node không ghi vào local fallback | NFS metrics, application logs |
| Mesh | Disable một node | Repository còn replica và tiếp tục đọc/ghi | Replica health, clone/push test |
| OpenSearch | Dừng search endpoint | Code search suy giảm; Git transport vẫn chạy | Search errors, Git operation tests |
| LDAP/SSO | Directory unavailable | Phạm vi login/group sync được nhận diện | Auth logs, test user |
| DNS/TLS | Dùng resolver/cert test không hợp lệ | Alert và lỗi được phát hiện; không bypass TLS | DNS/TLS checks |
| DR site | Failover diễn tập | Standby khôi phục trong RTO/RPO đã định | Timeline, data verification |

### 15.3. Kiểm thử mất application node

1. Chạy clone/fetch/push test trên repository sandbox.
2. Ghi lại active nodes, latency và HTTP/Git success rate.
3. Drain/stop một node trong staging.
4. Xác minh LB không gửi request mới tới node đã dừng.
5. Kiểm tra user session, clone/fetch/push và PR view.
6. Start lại node, chờ join cluster.
7. Xác minh node chỉ được nhận traffic sau khi health check đạt.

### 15.4. Kiểm thử Mesh replica

1. Chọn repository sandbox đã được lưu trên Mesh.
2. Xác minh replication factor và replica placement trước test.
3. Disable một Mesh node theo hướng dẫn.
4. Kiểm tra clone/fetch/push và logs.
5. Xác minh repository vẫn có đủ replica phục vụ.
6. Enable/recover node.
7. Chờ repair/rebalance hoàn tất và xác minh replica state.

Không xóa home directory hoặc power off nhiều Mesh nodes cùng lúc để thử failover.

### 15.5. Kiểm thử database failover

1. Ghi primary/standby, replication lag và connection pool baseline.
2. Thực hiện failover theo quy trình của database vendor trong staging.
3. Kiểm tra application reconnect và các request đang chạy.
4. Tạo repository test branch, mở PR và thêm comment.
5. Xác minh dữ liệu xuất hiện sau reconnect.
6. Kiểm tra không có split-brain hoặc hai writable primaries.
7. Ghi thời gian gián đoạn và transaction loss nếu có.

### 15.6. Kiểm thử DR

DR test phải cô lập standby khỏi production. Trước khi start standby:

- Pause replication theo kế hoạch.
- Promote database standby.
- Promote shared home và từng Mesh home.
- Cập nhật standby `bitbucket.properties` để không trỏ về production.
- Đặt `disaster.recovery=true` và kiểm tra JDBC/search/Hazelcast/Mesh endpoints của site test.
- Chuyển endpoint search, Hazelcast, Mesh và integrations sang standby.
- Ngăn webhook/email/application links gửi event thật tới hệ thống production nếu bài test có thể tạo side effects.

Atlassian cảnh báo việc test standby không cô lập có thể làm hỏng replication hoặc ghi dữ liệu vào production. Integrity checker cũng có thể sửa trạng thái PR và gây side effects tới Jira/email. Vì vậy, cần có môi trường cô lập và dữ liệu test.

### 15.7. Đo kết quả so với RTO/RPO

Ghi timestamp:

| Mốc | Thời điểm |
| --- | --- |
| Sự cố được phát hiện | T0 |
| Incident commander tuyên bố failover | T1 |
| Primary được fence | T2 |
| Database và storage standby được promote | T3 |
| Bitbucket app start và health checks đạt | T4 |
| Smoke tests hoàn tất | T5 |
| Người dùng được mở lại traffic | T6 |

Tính:

- **RTO thực tế:** T6 − T0 (hoặc mốc business đã thống nhất).
- **RPO thực tế:** chênh lệch giữa thời điểm dữ liệu mới nhất ở standby và thời điểm sự cố.

Nếu vượt mục tiêu, mở action items cho replication interval, network, automation, backup/restore và runbook.

## 16. Case study: thiết kế HA cho nhóm phát triển nhiều dự án

### 16.1. Bối cảnh giả định

Một doanh nghiệp có 1.200 developer sử dụng Bitbucket Data Center cho nhiều sản phẩm. Hệ thống phục vụ Git clone/fetch/push, pull requests, code review, Jira integration và CI runners.

Yêu cầu business giả định:

```text
RTO mục tiêu: 60 phút cho sự cố mất site
RPO mục tiêu: 5 phút cho Git và metadata
HA trong site: chịu lỗi một application node và một Mesh node
DR: có standby tại site thứ hai
Search: có thể suy giảm trong lúc rebuild index
```

Các mục tiêu trên là ví dụ để lập kế hoạch. Chủ hệ thống phải xác nhận bằng capacity planning, replication testing và business impact analysis.

### 16.2. Kiến trúc được đề xuất

| Lớp | Thiết kế giả định | Lý do |
| --- | --- | --- |
| Load balancer | Cặp LB active/standby, hỗ trợ HTTPS và SSH/TCP | Tránh ingress là SPOF |
| Application | 3 Bitbucket application nodes Active/Active | Mất một node vẫn còn hai node |
| Database | External PostgreSQL HA primary/standby | Bảo vệ metadata và PR state |
| Shared home | Dedicated NFS shared home, snapshot-capable | Lưu config, plugins, attachments, keys/secrets |
| Mesh | 3 Mesh nodes, replication factor 3 | Phân tán Git repositories và chịu lỗi node |
| Search | Remote OpenSearch cluster sau endpoint ổn định | Code search có HA |
| Network | VLAN riêng cho app↔app, app↔Mesh và storage | Giảm contention, giới hạn blast radius |
| DR | Cold standby ở site thứ hai, replicate DB/shared home/Mesh homes | Khôi phục khi mất toàn bộ site |

Sau khi migrate toàn bộ Git repositories sang Mesh, shared home vẫn giữ non-Git data. Do đó NFS/shared home vẫn cần HA và backup; Mesh không loại bỏ dependency này.

### 16.3. Failure scenario A — Một application node dừng

**Quan sát:** node 2 trả 503 và không còn heartbeat cluster.

Phản ứng:

1. LB đợi hai lần probe thất bại liên tiếp rồi loại node 2.
2. Node 1 và node 3 tiếp tục nhận request.
3. Monitoring cảnh báo capacity giảm và tải trên hai node còn lại tăng.
4. Operator kiểm tra logs, JVM, host health và Hazelcast.
5. Khi nguyên nhân được khắc phục, node 2 được start lại, join cluster và vượt health check.
6. LB đưa node 2 trở lại pool.

**Tiêu chí đạt:** Git operations tiếp tục, error rate nằm trong ngưỡng chấp nhận, node phục hồi mà không làm gián đoạn toàn cụm.

### 16.4. Failure scenario B — Một Mesh node dừng

**Quan sát:** Mesh node 3 mất network connection.

Phản ứng:

1. Kiểm tra replica placement và replication factor của repository.
2. Xác nhận repository có replica trên Mesh node 1/2.
3. Chạy clone/fetch/push test trên repository sandbox.
4. Khôi phục network hoặc provision node thay thế.
5. Chờ Mesh repair/rebalance.
6. Kiểm tra replica health trước khi kết thúc incident.

**Tiêu chí đạt:** Git repository vẫn phục vụ được từ replica khác; không remove node khi chưa đủ disk/capacity cho replicas.

### 16.5. Failure scenario C — Database primary failover

**Quan sát:** application nodes đồng loạt báo DB connection errors.

Phản ứng:

1. Database team xác nhận primary lỗi và standby replication lag.
2. Incident commander quyết định promote standby.
3. Endpoint/connection routing được cập nhật theo cơ chế database.
4. Bitbucket nodes reconnect; DB connection pool trở lại trạng thái bình thường.
5. Operator tạo PR thử, comment và kiểm tra quyền.
6. Database team kiểm tra consistency và transaction loss.

**Tiêu chí đạt:** Bitbucket truy cập DB primary mới, PR metadata hoạt động và không có split-brain.

### 16.6. Failure scenario D — OpenSearch không khả dụng

**Quan sát:** code search lỗi, nhưng Git clone/push vẫn hoạt động.

Phản ứng:

1. Xác nhận application nodes vẫn truy cập DB, shared home/Mesh.
2. Kiểm tra OpenSearch cluster health, shard, disk và TLS.
3. Thông báo code search đang suy giảm.
4. Khôi phục OpenSearch hoặc rebuild index.
5. Kiểm tra search results đầy đủ trước khi đóng incident.

**Tiêu chí đạt:** Git core operations tiếp tục; search phục hồi sau khi index ổn định.

### 16.7. Failure scenario E — Mất toàn bộ site primary

**Quan sát:** mất điện và network tại data center chính.

Phản ứng:

1. Incident commander tuyên bố DR.
2. Fence primary để không có hai site cùng nhận writes.
3. Chốt replication point và ghi RPO thực tế.
4. Promote standby database, shared home và Mesh homes.
5. Cập nhật cấu hình standby và start Mesh.
6. Start một Bitbucket application node, chạy integrity checks và smoke tests.
7. Start các app nodes còn lại.
8. Chuyển DNS/LB tới site DR.
9. Theo dõi Git operations, PRs, permissions, integrations và webhook.

**Tiêu chí đạt:** người dùng có thể truy cập repository và PRs; dữ liệu nằm trong RPO; thời gian phục hồi nằm trong RTO hoặc có deviation được incident commander chấp thuận.

### 16.8. Bài học rút ra

- Ba application nodes không thay thế HA cho DB/NFS/LB.
- Mesh giúp repository storage chịu lỗi node, nhưng shared home vẫn còn.
- Search có thể được phục hồi sau core Bitbucket vì index có thể rebuild.
- Backup phải đồng bộ shared home, DB và Mesh homes.
- DR test phải cô lập standby để tránh ghi nhầm production.
- Mọi failover cần có owner, timestamp, evidence và post-incident review.

## 17. Bài thực hành: kiểm tra phụ thuộc dùng chung trong staging

**Môi trường:** Một Bitbucket Data Center staging instance do giảng viên/administrator cung cấp. Học viên chỉ đọc cấu hình và chạy health checks được phê duyệt. Không dừng production node, database, NFS hoặc Mesh node trong bài lab.

### Phần A — Vẽ topology

1. Xác định số application nodes và load balancer endpoint.
2. Xác định database vendor/HA mode.
3. Xác định shared home path và filesystem type.
4. Xác định Git repositories nằm trên NFS, Mesh hay kết hợp.
5. Xác định OpenSearch endpoint.
6. Xác định LDAP/SSO, SMTP, Jira, webhook và secret store.
7. Vẽ sơ đồ data flow và network zones.

### Phần B — Kiểm tra application cluster

Chạy các kiểm tra read-only:

```bash
curl -i https://bitbucket.example.internal/status
date -u
timedatectl status
```

Học viên ghi:

- HTTP status và state của endpoint.
- Node nào nhận request (nếu LB/log cho phép xác định).
- Timezone và NTP sync của từng node.
- Cluster membership từ Administration → Settings → Clustering.
- Hazelcast connectivity theo firewall/network policy.

Không dùng các lệnh trên để suy ra mọi dependency đều khỏe; đây chỉ là bước kiểm tra ban đầu.

### Phần C — Kiểm tra shared home

Trên mỗi application node, administrator có thể chạy:

```bash
findmnt -T /var/atlassian/application-data/bitbucket/shared
df -h /var/atlassian/application-data/bitbucket/shared
df -i /var/atlassian/application-data/bitbucket/shared
```

Thay path bằng shared home thực tế. Học viên ghi:

- Filesystem/mount options.
- NFS version và lock service status.
- UID/GID/ownership của service account.
- Free space/inodes.
- Latency và error metrics từ NFS monitoring.

### Phần D — Kiểm tra Mesh (nếu triển khai)

1. Mở Administration → Git → Bitbucket Mesh.
2. Ghi số node registered/enabled.
3. Ghi version và health state.
4. Kiểm tra replication factor/replica state.
5. Ghi network latency giữa app và Mesh.
6. Kiểm tra gRPC TLS/certificate expiry.
7. Xác định repository sandbox đang nằm trên Mesh hay NFS.

Nếu staging chưa có Mesh, học viên mô tả cách Mesh thay đổi kiến trúc và điều kiện cần có trước khi migrate.

### Phần E — Kiểm tra database và search

- Xác định database version có trong supported platforms.
- Kiểm tra primary/standby status và replication lag từ database monitoring.
- Xem application logs cho connection pool/timeout.
- Kiểm tra OpenSearch endpoint, cluster health, shards và indexing backlog.
- Xác minh search failure có ảnh hưởng Git clone/push hay chỉ ảnh hưởng code search.

Không chạy promote, restart hoặc xóa index trong bài lab.

### Phần F — Thiết kế một failure test

Chọn một kịch bản staging:

- Dừng một application node.
- Disable một Mesh node.
- Chuyển database primary theo quy trình staging.
- Mô phỏng OpenSearch unavailable.

Viết trước:

1. Mục tiêu test.
2. Phạm vi ảnh hưởng.
3. Owner và người quan sát.
4. Metrics/logs cần thu thập.
5. Expected result.
6. Stop condition.
7. Rollback/recovery plan.
8. Cách xác nhận dữ liệu và dịch vụ sau test.

Chỉ thực hiện sau khi staging owner phê duyệt. Nếu không có quyền hoặc staging không hỗ trợ, hoàn thành bằng mô phỏng trên sơ đồ.

### Phần G — Thiết kế backup/DR

Học viên tạo bảng:

| Data source | Backup method | Replication target | RPO | Restore evidence |
| --- | --- | --- | --- | --- |
| Shared home | Atomic snapshot/approved backup | Standby file server | `<TARGET>` | `<RESTORE TEST>` |
| Database | Snapshot/PITR/replication | Standby DB | `<TARGET>` | `<RESTORE TEST>` |
| Mesh node 1 home | Atomic snapshot replication | Standby Mesh 1 | `<TARGET>` | `<RESTORE TEST>` |
| Mesh node 2 home | Atomic snapshot replication | Standby Mesh 2 | `<TARGET>` | `<RESTORE TEST>` |
| Mesh node 3 home | Atomic snapshot replication | Standby Mesh 3 | `<TARGET>` | `<RESTORE TEST>` |
| OpenSearch | Optional snapshot/rebuild | Standby search | `<TARGET>` | `<REINDEX TEST>` |

Điền `N/A` nếu hệ thống không dùng Mesh hoặc OpenSearch snapshot. Không ghi PASS nếu chưa có bằng chứng restore.

### Phần H — Báo cáo lab

```text
LAB: Bitbucket Data Center HA dependency review
BITBUCKET_VERSION: <OBSERVED_VERSION>
APP_NODES: <COUNT_AND_STATUS>
LOAD_BALANCER: <TYPE_AND_HEALTH>
DATABASE: <VENDOR_VERSION_HA_MODE>
SHARED_HOME: <FILESYSTEM_NFS_VERSION_AND_HEALTH>
MESH: <NODE_COUNT_REPLICATION_STATE_OR_NA>
SEARCH: <OPENSEARCH_VERSION_AND_HEALTH>
IDENTITY: <LDAP_SSO_HEALTH>
NETWORK: <LATENCY_FIREWALL_DNS_NTP>
BACKUP: <SHARED_HOME_DB_MESH_KEYS_STATUS>
DR: <RTO_RPO_AND_LAST_RESTORE_TEST>
FAILURE_TEST: <SIMULATED_OR_APPROVED_TEST_RESULT>
OPEN_RISKS: <LIST>
ACTION_OWNERS: <ROLE_AND_DUE_DATE>
```

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng đạt |
| --- | --- |
| **Architecture** | Vẽ đúng app/LB/DB/shared home/OpenSearch/Mesh |
| **Shared dependencies** | Xác định được SPOF và failure domains |
| **Storage** | Phân biệt local home, shared home và Mesh home |
| **Network** | Có ma trận source/destination và firewall scope |
| **Database** | Có HA/replication evidence và failover plan |
| **Monitoring** | Có metrics cho app, DB, NFS, Mesh, OpenSearch |
| **Backup** | Shared home, DB, Mesh homes và keys được bảo vệ nhất quán |
| **DR** | RTO/RPO, replication và failover runbook rõ ràng |
| **Testing** | Failure test có expected result, stop condition và rollback |
| **Safety** | Không gây lỗi production; mọi thao tác có owner/approval |

## 18. Checklist thiết kế và vận hành HA

### 18.1. Trước khi đưa cluster vào production

- [ ] Đã xác định RTO/RPO/RCO và phạm vi lỗi cần chịu đựng?
- [ ] Đã kiểm tra supported platforms đúng version Bitbucket?
- [ ] Các application nodes chạy cùng version và cấu hình tương thích?
- [ ] Đã có load balancer HA, hỗ trợ HTTP/HTTPS và SSH/TCP?
- [ ] Sticky sessions, health check và connection draining đã được thử?
- [ ] Database external được hỗ trợ và có HA/backup?
- [ ] Shared home có filesystem/NFS phù hợp, single mount path và lock service?
- [ ] Đã phân biệt local home, shared home và Mesh node home?
- [ ] Nếu dùng Mesh, có ít nhất ba nodes và replication factor/placement phù hợp?
- [ ] OpenSearch endpoint và kế hoạch HA/rebuild đã rõ?
- [ ] DNS, NTP, TLS, firewall và network segmentation đã được kiểm tra?
- [ ] LDAP/SSO, SMTP, Jira, webhook và secret store có health/owner?
- [ ] Monitoring và alerting bao phủ từng dependency?
- [ ] Backup bao gồm shared home, database, Mesh homes và encryption keys?
- [ ] Restore/DR đã được diễn tập trong môi trường cô lập?

### 18.2. Trong vận hành thường ngày

- [ ] `/status` của từng application node ở trạng thái RUNNING?
- [ ] Số cluster nodes active đúng?
- [ ] Load balancer backend health và traffic distribution bình thường?
- [ ] Database primary/replication lag/connection pool nằm trong ngưỡng?
- [ ] Shared home/NFS mount, lock, latency, capacity và inode ổn định?
- [ ] Mesh nodes và repository replicas healthy?
- [ ] OpenSearch cluster/shards/indexing backlog bình thường?
- [ ] NTP/time drift trong ngưỡng?
- [ ] TLS certificates còn hạn đủ lâu để rotation có kế hoạch?
- [ ] DNS và external integrations hoạt động?
- [ ] Backup job thành công và có restore evidence gần đây?
- [ ] Alerts, logs và runbooks có owner chịu trách nhiệm?

### 18.3. Trước khi thực hiện failover hoặc maintenance

- [ ] Có incident/change owner và người phê duyệt?
- [ ] Đã ghi rõ phạm vi, thời gian, stop condition và rollback?
- [ ] Có baseline metrics/logs trước thao tác?
- [ ] Đã xác minh standby/replicas đủ khỏe và replication lag phù hợp?
- [ ] Đã fence primary trước khi promote standby?
- [ ] Đã xác định đúng thứ tự database, shared home, Mesh và application startup?
- [ ] Standby không còn trỏ tới production endpoints?
- [ ] Có test Git, PR, permission, search và integration sau failover?
- [ ] DNS/LB cutover có thể đảo ngược?
- [ ] Có thông báo người dùng và post-incident review?

## 19. Câu hỏi tự kiểm tra

**1. High Availability (HA) là gì?**  
Là thiết kế giảm gián đoạn bằng redundancy, monitoring và failover khi một thành phần/node gặp lỗi.

**2. HA khác Disaster Recovery (DR) thế nào?**  
HA thường chịu lỗi trong cùng site; DR khôi phục dịch vụ tại site/môi trường thay thế khi site chính không thể hoạt động.

**3. RTO là gì?**  
Thời gian tối đa chấp nhận để khôi phục dịch vụ sau sự cố.

**4. RPO là gì?**  
Mức dữ liệu tối đa có thể mất, tính theo khoảng thời gian từ lần dữ liệu mới nhất được bảo vệ tới sự cố.

**5. Vì sao ba application nodes chưa đủ tạo HA?**  
Vì chúng có thể cùng phụ thuộc một database, NFS, load balancer hoặc search server đơn lẻ.

**6. Bitbucket Data Center cluster gồm những thành phần chính nào?**  
Load balancer, application nodes, external database, shared home, remote search server và tùy chọn Bitbucket Mesh.

**7. Local home khác shared home ở đâu?**  
Local home riêng từng application node, chứa logs/cache/temp; shared home được mount chung cho toàn cluster và chứa cấu hình/dữ liệu dùng chung.

**8. Mesh node home có được chia sẻ giữa các nodes không?**  
Không. Mỗi Mesh node cần home directory riêng, không dùng chung với application nodes hoặc Mesh nodes khác.

**9. Hazelcast port mặc định là gì?**  
`5701`; chỉ cho phép các cluster nodes được phê duyệt truy cập qua firewall/network segmentation.

**10. Vì sao cần NTP và cùng timezone?**  
Để cluster coordination, log correlation, token/certificate validity và vận hành nhất quán.

**11. Load balancer cần hỗ trợ loại traffic nào?**  
HTTP/HTTPS cho web/API/Git over HTTPS và TCP mode cho Git over SSH.

**12. Sticky sessions có tác dụng gì?**  
Giữ các request của một session đi tới cùng application node trong thời gian session còn hiệu lực.

**13. Health check endpoint của Bitbucket là gì?**  
`/status`; trạng thái RUNNING trả HTTP 200 với state `RUNNING`.

**14. Vì sao không dùng endpoint nặng làm health check thường xuyên?**  
Vì probe có thể tạo thêm tải và làm node bị đánh giá lỗi do thao tác tốn thời gian.

**15. Khi nào shared home vẫn cần NFS?**  
Luôn cần shared home cho dữ liệu dùng chung; nếu Git repositories còn nằm trong shared home, NFS phải đáp ứng các yêu cầu lưu repository. Khi tất cả repos đã migrate sang Mesh, shared home vẫn chứa non-Git data.

**16. NFS cần đặc điểm gì trong mô hình Git repository truyền thống?**  
Storage hiệu năng cao, dedicated file server, cùng data center, high-speed LAN, một NFS mount point và NFS lock service.

**17. Mesh thay thế hoàn toàn shared home không?**  
Không. Mesh thay thế nơi lưu Git repositories; shared home vẫn cần cho config, plugins, attachments, keys và dữ liệu dùng chung.

**18. Cần bao nhiêu Mesh nodes để bắt đầu migrate repositories?**  
Tài liệu yêu cầu ít nhất ba Mesh nodes được kết nối; replication factor mặc định là 3.

**19. Bitbucket Data Center giao tiếp với Mesh qua giao thức nào?**  
gRPC; port có thể tùy chỉnh, ví dụ log startup hiển thị 7777.

**20. Vì sao phải giới hạn gRPC port?**  
Vì đây là giao tiếp nội bộ giữa Bitbucket và Mesh, không nên expose ra public internet.

**21. Bitbucket Data Center 11.0 dùng search server nào?**  
Remote OpenSearch; một endpoint remote được Bitbucket cluster sử dụng, có thể là standalone hoặc cluster sau load balancer.

**22. Nếu OpenSearch dừng thì Git clone/push có nhất thiết dừng không?**  
Không nhất thiết. Code search bị ảnh hưởng; core Git functionality có thể tiếp tục nếu DB, storage và application còn khỏe.

**23. Vì sao cần backup shared home, database và Mesh node homes?**  
Ba nguồn này giữ repository data, configuration, plugin/attachments, pull request metadata, users/permissions và Mesh repository data; phải restore nhất quán.

**24. Những file encryption nào trong shared home cần backup?**  
`shared/keys`, `shared/secured` và `shared/secrets-config.yaml` theo tài liệu backup.

**25. Zero Downtime Backup cần điều kiện gì?**  
Shared home filesystem hỗ trợ atomic block-level snapshots và database có atomic snapshot hoặc PITR tại cùng thời điểm.

**26. Vì sao không dùng rsync để replicate repository đang hoạt động?**  
Repository có thể thay đổi trong lúc copy, khiến bản sao chứa tập file không cùng trạng thái và có nguy cơ corruption.

**27. OpenSearch index có bắt buộc phải backup như database không?**  
Không nhất thiết; index có thể rebuild từ repository content và database, nhưng rebuild có thể làm code search suy giảm trong thời gian dài.

**28. Vì sao DR standby phải được cô lập khi diễn tập?**  
Để tránh ghi dữ liệu vào production, làm hỏng replication hoặc gửi webhook/email/Jira side effects tới hệ thống thật.

**29. Trước khi promote standby cần làm gì với primary?**  
Fence primary, bảo đảm không còn nhận writes, rồi mới promote database/storage standby để tránh split-brain.

**30. Khi nào có thể mở lại traffic sau failover?**  
Khi DB/storage/Mesh đã được promote, config trỏ đúng standby, integrity/health checks đạt, Git/PR smoke tests thành công và LB/DNS được chuyển theo kế hoạch.

**31. Vì sao phải kiểm tra app compatibility trước khi nâng cấp 11.0?**  
11.0 là platform release, yêu cầu Java 25 và có thay đổi plugin packaging/runtime transformation; app không tương thích có thể bị disable hoặc cần cập nhật.

**32. Có thể rolling upgrade mọi major/minor release không downtime không?**  
Không. Hướng dẫn Bitbucket nêu bug-fix update trong cùng feature release có thể upgrade không downtime; major/minor upgrade cần downtime theo quy trình.

**33. Vì sao không start tất cả application nodes cùng lúc sau upgrade?**  
Atlassian khuyến nghị start từng node một để tránh lỗi cluster startup và kiểm tra kết nối giữa các nodes.

**34. Nếu Mesh node dừng, điều gì cần kiểm tra trước khi remove?**  
Replica placement, số Mesh nodes còn lại, disk capacity và repository availability; phải bảo đảm dữ liệu được replicate sang nodes còn lại.

**35. Khi nào cần liên hệ Atlassian Support?**  
Khi có vấn đề product-specific không thể xác định qua logs/runbook, cần xử lý internal refs/data, hoặc sự cố ảnh hưởng integrity/availability ngoài khả năng vận hành nội bộ.

**36. Bitbucket Data Center có hỗ trợ mọi loại clustered database hoặc multi-primary không?**  
Không. Tài liệu cài đặt cảnh báo không dùng database cluster tùy ý; chỉ áp dụng topology HA được Atlassian ghi rõ như RDS Multi-AZ hoặc Aurora PostgreSQL single-writer, và xác minh supported platform của phiên bản.

**37. Vì sao phải tính database connections theo số application nodes?**  
Bitbucket có thể dùng tới 80 connections mỗi application node theo mặc định; tổng pool của cluster có thể vượt giới hạn mặc định của database nếu không được sizing.

**38. Cờ DR nào cần cấu hình trên standby theo runbook Bitbucket?**  
`disaster.recovery=true` trong `bitbucket.properties`, cùng endpoint DB, search, Hazelcast và Mesh của site standby.

## Tài liệu tham khảo

1. [Clustering with Bitbucket — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/clustering-with-bitbucket-776640164.html) — Cấu trúc cluster, local/shared home, database, load balancer, Hazelcast và search.
2. [Bitbucket Data Center requirements — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-requirements-913477100.html) — Yêu cầu application nodes, database, shared file system, load balancer và search.
3. [Install Bitbucket Data Center — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html) — Shared filesystem/NFS và cấu hình hạ tầng.
4. [Supported platforms — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html) — Java, database, OS và filesystem được hỗ trợ.
5. [Bitbucket Mesh — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-1128304351.html) — Distributed repository storage, replication và resilience.
6. [Set up and configure Mesh nodes — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/set-up-and-configure-mesh-nodes-1128304356.html) — Mesh prerequisites, home directory, gRPC/TLS và registration.
7. [Bitbucket Mesh availability zones — Atlassian Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-availability-zones-1456341865.html) — Hướng dẫn AZ hiện được tài liệu hóa ở trang 10.5; xác minh lại điều kiện hỗ trợ khi triển khai phiên bản mới hơn.
8. [High availability for Bitbucket — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/high-availability-for-bitbucket-776640137.html) — HA principles, redundancy và failover.
9. [Data recovery and backups — Atlassian Data Center](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html) — Backup consistency, shared home, database, Mesh homes và encryption keys.
10. [Bitbucket zero downtime backup — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-zero-downtime-backup-829920023.html) — Atomic snapshots và điều kiện backup không downtime.
11. [Disaster recovery guide for Bitbucket Data Center — Atlassian 11.0](https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html) — Replication, cold standby, DR testing, failover và failback.
12. [Bitbucket Data Center upgrade guide — Atlassian 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html) — Upgrade path, downtime, backup và cluster startup.
13. [Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html) — Java 25, SQL Server 2025, platform changes và Mesh import/export.
14. [Configuration properties — Atlassian Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-config-properties-776640155.html) — Database connection pool, maximum connections và các cấu hình runtime.

## Tóm tắt

**HA của Bitbucket Data Center phải được thiết kế theo toàn bộ dependency chain.** Application nodes Active/Active và load balancer chỉ bảo vệ lớp ứng dụng; database, shared home/NFS, Mesh, OpenSearch, DNS, TLS, NTP và identity services cũng cần monitoring, redundancy và quy trình khôi phục phù hợp. Trong kiến trúc có Mesh, Git repositories được lưu trên các Mesh nodes với replication, nhưng shared home vẫn cần cho dữ liệu dùng chung và encryption keys. Backup phải capture nhất quán **shared home, database và từng Mesh node home**; không dùng rsync để sao chép repository đang hoạt động. DR cần standby ở site khác, atomic snapshot/replication, fence primary trước khi promote và kiểm tra integrity trước khi chuyển DNS/LB. Cuối cùng, đo RTO/RPO bằng diễn tập thực tế, bảo trì cluster theo quy trình version-specific và chỉ mở lại traffic khi application, database, storage, Mesh, search và các integrations đã được xác minh.
