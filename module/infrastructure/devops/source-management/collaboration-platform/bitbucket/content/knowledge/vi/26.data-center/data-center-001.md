# Kiến trúc Bitbucket Data Center và trách nhiệm tự vận hành

## 1. Mục tiêu và bối cảnh

**Bitbucket Data Center** là phương án triển khai Bitbucket do tổ chức tự vận hành trên hạ tầng của mình hoặc môi trường cloud do tổ chức quản lý. Đội platform chịu trách nhiệm cung cấp ứng dụng Git, lưu trữ repository, database, search, network, bảo mật, sao lưu, phục hồi, giám sát và nâng cấp. Developer làm việc với **projects và repositories**, branch, pull request (PR), code review và các quy trình CI/CD đã được tổ chức cấu hình.

Khi tổ chức có nhiều người dùng, repository lớn hoặc yêu cầu sẵn sàng cao, một máy Bitbucket đơn lẻ có thể trở thành điểm lỗi và giới hạn tài nguyên. Data Center hỗ trợ triển khai **nhiều application nodes hoạt động đồng thời**, kết hợp load balancer và các dịch vụ dữ liệu dùng chung. Với hệ thống Git có tải lớn, **Bitbucket Mesh** có thể tách lưu trữ và xử lý Git sang một nhóm node chuyên dụng.

Bài thuộc chương **Data Center** của module **COLLABORATION_BITBUCKET**. Nội dung liên kết kiến thức về tổ chức cộng tác phát triển trên Bitbucket: repository Git, phân quyền, branch, pull request, code review, merge checks, webhook, runner và bảo mật. **Workspace là thuật ngữ của Bitbucket Cloud; trong Bitbucket Data Center, tổ chức thường quản lý projects và repositories.** Với Data Center, cần phân biệt các chức năng có sẵn trong sản phẩm tự quản lý với dịch vụ chỉ có trên Bitbucket Cloud; CI/CD thường được tích hợp qua hệ thống ngoài như Bamboo, Jenkins hoặc nền tảng build khác theo phiên bản và cấu hình.

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa Bitbucket Cloud, Bitbucket Server cũ và Bitbucket Data Center.
2. Đọc sơ đồ kiến trúc gồm application nodes, load balancer, database, shared home, Mesh và search server.
3. Phân biệt dữ liệu nằm trong **local home**, **shared home**, database và Mesh node homes.
4. Mô tả luồng HTTP/HTTPS, Git over SSH/HTTP, REST API, cluster communication và search.
5. Hiểu vai trò của Hazelcast, session affinity, NFS/shared storage, OpenSearch và external database.
6. Phân biệt **high availability (HA)**, **disaster recovery (DR)**, backup và failover.
7. Thiết kế backup nhất quán, khôi phục có kiểm thử và DR dựa trên RPO/RTO.
8. Xác định trách nhiệm của platform/SRE, DBA, storage/network, security, application admin và developer.
9. Lập kế hoạch capacity, monitoring, patching, app compatibility và upgrade.
10. Xây checklist vận hành an toàn và thực hành phân tích một sự cố giả lập.

> **Phạm vi và thời điểm tài liệu:** Bài tập trung vào Bitbucket **Data Center** tự quản lý, đối chiếu tài liệu Atlassian hiện hành đến **tháng 12/2026**. Tên node, project, repository, database, host và số liệu trong ví dụ là giả định. Hỗ trợ hệ điều hành, Java, database, OpenSearch, Mesh và storage thay đổi theo từng bản phát hành; luôn kiểm tra trang **Supported platforms** đúng version trước khi triển khai. Không áp dụng nguyên xi hướng dẫn Data Center cho Bitbucket Cloud hoặc Bitbucket Data Center phiên bản cũ.

## 2. Bitbucket Data Center là mô hình triển khai nào?

### 2.1. Cloud, Server và Data Center

| Mô hình | Ai vận hành hạ tầng? | Đặc điểm chính |
| --- | --- | --- |
| **Bitbucket Cloud** | Atlassian vận hành dịch vụ; khách hàng quản lý workspace, quyền, repository và cấu hình sử dụng. | Dùng dịch vụ SaaS, không tự triển khai application nodes, database hoặc shared home. |
| **Bitbucket Server** | Tổ chức tự cài đặt và vận hành một instance theo mô hình Server cũ. | Sản phẩm Server đã kết thúc hỗ trợ; không nên chọn một bản Server cũ cho triển khai mới. |
| **Bitbucket Data Center** | Tổ chức tự vận hành Bitbucket và các thành phần hạ tầng phụ trợ. | Có thể chạy một node hoặc cluster nhiều node; phù hợp yêu cầu kiểm soát hạ tầng, dữ liệu và tích hợp self-managed. |

**Data Center không đồng nghĩa bắt buộc phải có nhiều application nodes ngay từ ngày đầu.** Atlassian có hướng dẫn cài đặt một node Data Center cho tổ chức chưa cần HA/DR; khi cần tính sẵn sàng và khả năng mở rộng, có thể triển khai cluster. Multi-node clustering là một năng lực của Data Center.

### 2.2. Những điều Data Center chuyển về trách nhiệm tổ chức

Khi tự vận hành, tổ chức phải tự chịu trách nhiệm về:

- **Hạ tầng:** máy chủ/VM/container, CPU/RAM, network, DNS, load balancer, storage và database.
- **Dữ liệu:** repository objects, PR metadata, comments, users, groups, permissions, attachments, configuration và encrypted secrets.
- **Sẵn sàng:** cluster health, database failover, shared storage resilience, search service và DR.
- **Bảo mật:** TLS, firewall, identity integration, SSH, access controls, secrets, patching, audit và vulnerability response.
- **Vận hành:** monitoring, logs, alerting, capacity planning, backup, restore, upgrade và support procedures.
- **Hệ sinh thái:** compatibility của Marketplace apps, CI/CD integrations, webhook receivers, mail, identity providers và external services.
- **Kế hoạch sản phẩm:** licensing, supported platforms, upgrade path và chiến lược Cloud/Hybrid nếu phù hợp.

Các cách triển khai được Atlassian hướng dẫn gồm cài trên máy/VM riêng, Kubernetes bằng **official Helm charts**, AWS Quick Start và Azure reference templates. Phạm vi hỗ trợ cần phân biệt: Atlassian hỗ trợ vấn đề thuộc sản phẩm Bitbucket và template/chart của họ theo điều khoản, nhưng không tự chịu trách nhiệm vận hành hoặc hỗ trợ mọi vấn đề nền tảng Kubernetes, cloud account, network hay storage của tổ chức.

Atlassian cung cấp phần mềm, tài liệu, bản cập nhật và hỗ trợ theo subscription/điều khoản sản phẩm. Điều đó **không có nghĩa Atlassian vận hành database, NFS, load balancer, runner hoặc backup của tổ chức**.

### 2.3. Một node và cluster nhiều node

| Tiêu chí | Một application node | Cluster nhiều application nodes |
| --- | --- | --- |
| Thành phần ứng dụng | Một Bitbucket instance. | Nhiều instance cùng version, cùng tham gia xử lý request. |
| Điểm lỗi application | Node ứng dụng là điểm lỗi chính. | Load balancer có thể chuyển traffic sang node còn khỏe. |
| Capacity | Tăng bằng cách nâng tài nguyên máy, trong giới hạn của một node. | Có thể thêm application nodes để tăng năng lực xử lý đồng thời. |
| Data | Vẫn cần external database và home phù hợp cho môi trường production. | Các node dùng chung database và shared home; Mesh có thể quản lý Git repositories. |
| Vận hành | Ít thành phần hơn. | Cần quản lý cluster membership, Hazelcast, session affinity, shared services và rollout. |

**Một cluster không tự động loại bỏ mọi điểm lỗi.** Nếu database, shared filesystem, load balancer hoặc search service chỉ có một instance, các thành phần đó vẫn có thể làm giảm hoặc ngừng dịch vụ khi gặp sự cố. HA phải được thiết kế cho **toàn bộ chuỗi phụ thuộc**, không chỉ thêm application nodes.

## 3. Kiến trúc tổng thể

### 3.1. Sơ đồ tham chiếu

~~~mermaid
flowchart TB
    USERS["Developer / Git client / Browser / CI"]
    DNS["DNS + TLS endpoint"]
    LB["Load balancer<br/>HTTP(S) + SSH/TCP<br/>session affinity"]
    subgraph APP["Bitbucket Data Center application cluster"]
      A1["Application node 1"]
      A2["Application node 2"]
      A3["Application node N"]
      HZ["Cluster communication<br/>Hazelcast"]
    end
    DB[("External database<br/>users, PRs, permissions,<br/>comments, metadata")]
    SH[("Shared home / NFS<br/>configuration, plugins,<br/>attachments and remaining data")]
    subgraph MESH["Optional Bitbucket Mesh tier"]
      M1["Mesh node 1"]
      M2["Mesh node 2"]
      M3["Mesh node N"]
    end
    SEARCH["Remote OpenSearch<br/>code / repository search index"]
    IDP["Identity provider / LDAP / SSO"]
    CI["External CI/CD<br/>Bamboo / Jenkins / other"]
    OBS["Monitoring / logs / alerting"]
    BACKUP["Backup / snapshot / DR site"]

    USERS --> DNS --> LB
    LB --> A1
    LB --> A2
    LB --> A3
    A1 <--> HZ
    A2 <--> HZ
    A3 <--> HZ
    A1 <--> DB
    A2 <--> DB
    A3 <--> DB
    A1 <--> SH
    A2 <--> SH
    A3 <--> SH
    A1 <--> M1
    A2 <--> M2
    A3 <--> M3
    M1 <--> M2
    M2 <--> M3
    A1 --> SEARCH
    A2 --> SEARCH
    A3 --> SEARCH
    A1 <--> IDP
    A2 <--> IDP
    A3 <--> IDP
    A1 <--> CI
    A2 <--> CI
    A3 <--> CI
    APP --> OBS
    DB --> BACKUP
    SH --> BACKUP
    MESH --> BACKUP
~~~

Đây là **sơ đồ khái niệm**, không phải topology duy nhất hoặc sơ đồ cổng mạng đầy đủ. Mesh là một tầng lưu trữ Git có thể triển khai khi cần; nếu không sử dụng Mesh, Git repositories được lưu trên shared home theo mô hình NFS. Khi dùng Mesh, shared home vẫn giữ các dữ liệu/cấu hình khác và chỉ những repositories đã được migrate mới nằm trong Mesh.

### 3.2. Nguyên tắc thiết kế mạng

- Chỉ **điểm vào của load balancer/reverse proxy** cần public URL cho người dùng (nếu tổ chức cho phép truy cập Internet).
- Application nodes, database, shared filesystem, Mesh và search server nên nằm trong mạng riêng.
- Chỉ cho phép cluster nodes kết nối tới cổng Hazelcast của các node Bitbucket; **5701 là cổng mặc định được tài liệu nêu**, không phải lý do mở cổng này ra Internet.
- Load balancer cần xử lý HTTP(S) cho web/API và TCP cho Git over SSH; session affinity hỗ trợ giữ session người dùng trên cùng node.
- Các thành phần nội bộ cần network băng thông cao và độ trễ thấp; cluster nodes thường được đặt trong cùng data center hoặc cùng cloud region.
- Đồng bộ thời gian trên các node bằng NTP hoặc cơ chế tương đương; cấu hình timezone thống nhất.

## 4. Application nodes và load balancer

### 4.1. Application node làm gì?

Mỗi Bitbucket application node chạy **cùng phiên bản Bitbucket Data Center**. Các node có thể là máy vật lý hoặc VM, được nối qua LAN tốc độ cao. Khi triển khai nhiều node:

1. Load balancer nhận request từ browser/Git client.
2. Load balancer chọn một node đang khỏe.
3. Node xử lý request và truy cập database, shared home, Mesh hoặc search service khi cần.
4. Các node trao đổi trạng thái cluster và cache invalidation qua Hazelcast.
5. Khi một node bị loại khỏi pool, các node còn lại tiếp tục nhận request nếu đủ capacity.

Các node nên có cấu hình tương tự để hiệu năng và hành vi ổn định. Cần đảm bảo cùng version, platform support, Java/runtime và đồng bộ đồng hồ theo yêu cầu của release đang chạy.

### 4.2. Local home và shared home

Mỗi application node có **local home** riêng; cluster có thêm **shared home** được mount tại cùng đường dẫn trên mọi node.

Chỉ thư mục **`shared`** bên trong Bitbucket home được mount dùng chung. Home root, logs, caches, temporary files và các thư mục runtime khác vẫn thuộc node tương ứng; không mount chung toàn bộ home của một node lên các node còn lại.

| Local home trên từng node | Shared home dùng chung |
| --- | --- |
| Logs của node | Cấu hình dùng chung |
| Cache và dữ liệu tạm | Data directory và các repository chưa chuyển sang Mesh |
| Temporary files | Attachments và avatars |
| Dữ liệu chỉ phục vụ runtime của node | Plugins và các dữ liệu dùng chung khác |

**Không đặt shared home vào một thư mục local riêng của từng node.** Nếu các node không nhìn thấy cùng shared home hoặc mount/permission khác nhau, dữ liệu có thể không đồng nhất hoặc node không khởi động/hoạt động đúng.

### 4.3. Load balancer

Bitbucket Data Center không đóng gói sẵn load balancer. Tổ chức chọn và vận hành thành phần này, ví dụ HAProxy hoặc load balancer của cloud provider, theo kiến trúc được hỗ trợ.

Load balancer cần:

- Có kết nối LAN tốc độ cao tới application nodes.
- Hỗ trợ **HTTP mode** cho web/API và **TCP mode** cho Git over SSH.
- Hỗ trợ **session affinity (sticky sessions)** theo cookie `BITBUCKETSESSIONID` hoặc cơ chế tương đương được tài liệu/version hỗ trợ.
- Có health checks đủ nhẹ và ổn định để phát hiện node không khỏe.
- Cho phép drain connection đang hoạt động trước khi loại node khỏi pool.
- Xử lý TLS termination và URL/proxy headers đúng để Bitbucket tạo redirect/callback chính xác.

Các cổng mặc định thường gặp trong tài liệu cài đặt:

| Luồng | Cổng phía load balancer | Cổng phía application node | Chế độ |
| --- | --- | --- | --- |
| HTTP web/API | 80 | 7990 | HTTP |
| HTTPS web/API | 443 | 7990 | HTTP phía sau LB nếu TLS terminate tại LB |
| Git over SSH | 7999 | 7999 | TCP |

Đây là **cổng mặc định tham khảo**, không phải firewall rule áp dụng cho mọi instance; kiểm tra `bitbucket.properties`, SSH configuration và topology thực tế.

Atlassian mô tả endpoint `/status` để health check node. Hướng dẫn cài đặt Bitbucket Data Center 11.0 nêu health check là HTTP GET định kỳ tới `/status`; node khỏe trả **200 OK**, còn phản hồi khác 200 (ví dụ 500 Internal Server Error) khiến load balancer không gửi traffic tới node đó. Cần dùng đúng base URL/context path và kiểm tra hành vi theo version thực tế; không hardcode JSON body nếu tài liệu version không yêu cầu.

### 4.4. Không coi một health check là toàn bộ health

HTTP status 200 từ application node chưa chắc database, NFS, Mesh hoặc OpenSearch đều khỏe. Nên kết hợp:

- Node health endpoint và trạng thái cluster membership.
- Database connection pool/latency.
- Shared home mount, read/write latency và capacity.
- Mesh node availability/replication health nếu sử dụng.
- Search service health và index freshness.
- Git clone/fetch/push synthetic checks có kiểm soát.
- Pipeline/PR workflow test theo lịch.

## 5. Database, shared home, Mesh và search

### 5.1. External database

Bitbucket Data Center production dùng **external database được hỗ trợ**. Database H2 đi kèm chỉ dành cho evaluation; **HSQLDB không được hỗ trợ**. Không dùng hai database này làm database production.

Database lưu các thông tin như:

- Users, groups, permissions và membership.
- Pull requests, comments, approvals, tasks và metadata.
- Project/repository configuration và các metadata vận hành.
- Các dữ liệu liên quan tích hợp, ứng dụng và lịch sử theo chức năng sản phẩm.

Repository Git objects là dữ liệu lưu trữ riêng trong shared home hoặc Mesh, không phải mọi nội dung repository đều nằm trong database. **Database và Git storage phải được backup/replicate nhất quán** để khi khôi phục, PR, comments, permissions và repository state khớp nhau.

Database được dùng chung bởi tất cả application nodes. **Atlassian không hỗ trợ mô hình clustered database tùy ý cho Bitbucket Data Center**; khi cần HA, hãy chọn mô hình primary/standby và failover theo cấu hình được Atlassian cùng nhà cung cấp database hỗ trợ, giữ một writer endpoint tại một thời điểm. Supported platforms 11.0 có liệt kê **Amazon Aurora PostgreSQL-compatible với một writer và không hoặc nhiều read replicas**; đây là cấu hình cụ thể được nêu, không phải cho phép triển khai active/active multi-writer database tùy ý.

Cần:

- Chọn đúng engine/version theo **Supported platforms** của release.
- Tính connection capacity theo số application nodes và cấu hình pool.
- Giám sát query latency, locks/deadlocks, replication lag, disk và backup.
- Bật HA/failover theo cấu hình single-writer được Bitbucket và nhà cung cấp DB hỗ trợ; kiểm tra replication lag và quy trình promote/rollback.
- Không tự triển khai database cluster hoặc driver không có trong danh sách hỗ trợ.

Theo tài liệu cài đặt 11.0, Bitbucket có thể dùng tối đa **80 database connections trên mỗi application node theo cấu hình mặc định**. Đây là thông số cần xác minh trong bản cài đặt thực tế; DBA phải tính tổng connection demand theo số node, app/plugin và pool settings, rồi điều chỉnh database connection limit tương ứng.

Ví dụ trang **Supported platforms 11.0** cập nhật tháng 12/2026 liệt kê PostgreSQL 16–18, Microsoft SQL Server 2019/2022, Oracle 19c/23ai, Azure PostgreSQL Flexible Server (one primary) và Amazon Aurora PostgreSQL-compatible 16–17 (one writer, zero or more readers). Release notes 11.0 cũng thông báo hỗ trợ Microsoft SQL Server 2025; vì hai trang Atlassian có thể cập nhật lệch thời điểm, hãy kiểm tra version-specific notes và xác nhận compatibility hiện hành trước khi chọn. MySQL không được hỗ trợ cho Bitbucket Data Center theo tài liệu cài đặt. Đây là ví dụ theo **một version cụ thể**, không phải danh sách vĩnh viễn.

### 5.2. Shared home và hiệu năng storage

Shared home là một phụ thuộc quan trọng của cluster. Khi chưa dùng Mesh hoặc chưa migrate toàn bộ repositories, shared file system chứa Git repositories cùng các dữ liệu dùng chung. Vì nhiều node truy cập cùng dữ liệu, shared storage cần:

- I/O hiệu năng cao và ổn định.
- Độ trễ thấp, thông lượng cao giữa application nodes và storage.
- NFS mount/path/ownership/permissions nhất quán.
- Đủ dung lượng, inode và khả năng tăng trưởng.
- Backup/snapshot phù hợp để giữ tính toàn vẹn repository.
- HA cho storage endpoint và phương án phục hồi khi storage mất.

**NFS và Mesh có yêu cầu khác nhau theo trạng thái migration.** Nếu chưa dùng Mesh hoặc chưa migrate toàn bộ Git repositories, tài liệu 11.0 yêu cầu shared filesystem chuyên dụng, cùng data center, kết nối LAN tốc độ cao, NFS single mount point và NFS lock service. Nếu đã dùng Mesh và migrate toàn bộ Git repositories, trang Supported platforms 11.0 liệt kê NFSv3/NFSv4 trên dedicated Linux server; hướng dẫn cài đặt cũng mô tả các lựa chọn cloud như Amazon EFS, FSx for NetApp ONTAP NFS, FSx for OpenZFS hoặc FSx for Lustre trong điều kiện cụ thể. Đây là danh sách theo tài liệu/version cụ thể; kiểm tra Supported platforms và requirements trước khi chọn dịch vụ storage. Không lấy một hướng dẫn NFS cũ áp dụng cho mọi kiến trúc mới.

### 5.3. Bitbucket Mesh là gì?

**Bitbucket Mesh** là hệ thống lưu trữ Git phân tán, có replication và scale theo chiều ngang. Mesh đưa Git processing gần local storage hơn, giảm phụ thuộc vào độ trễ của NFS đối với thao tác Git nhỏ như đọc refs/objects.

Khi dùng Mesh:

- Repositories được quản lý bởi Mesh nodes thay vì nằm toàn bộ trên shared NFS.
- Repository replicas được phân bố trên nhiều Mesh nodes.
- Các replicas có thể phục vụ hoạt động đọc/ghi theo kiến trúc Mesh.
- Khi một Mesh node mất, các replica còn lại có thể tiếp tục phục vụ repository nếu cấu hình replication và capacity phù hợp.
- Node trở lại có thể đồng bộ/repair replicas theo cơ chế Mesh.
- Mesh cần CPU, RAM, disk IOPS, filesystem và network tốc độ cao; không nên chỉ tăng số node mà bỏ qua chất lượng tài nguyên mỗi node.

Mesh **không phải application node** và không thay database. Application nodes vẫn phục vụ web/API/PR; Mesh tập trung vào lưu trữ và xử lý Git repository.

### 5.4. Khi nào cân nhắc Mesh?

| Dấu hiệu | Cân nhắc |
| --- | --- |
| NFS latency cao khi clone/fetch/push hoặc thao tác refs/object. | Đo storage trước, rồi đánh giá Mesh. |
| Git traffic tăng nhanh, shared filesystem trở thành bottleneck. | Cân nhắc scale riêng tầng Git storage/processing. |
| Cần tăng khả năng chịu lỗi ở tầng repository storage. | Đánh giá replication và topology Mesh. |
| Instance nhỏ, tải thấp, shared storage còn đáp ứng tốt. | Không nhất thiết phải thêm Mesh nếu chi phí/vận hành không tương xứng. |

Trước khi bật Mesh, đánh giá supported version, network latency, storage/backup, replication topology, migration plan và năng lực vận hành. Nếu chỉ migrate một phần repositories, phải biết repository nào còn trên shared home và repository nào đã nằm trên Mesh.

### 5.5. Remote OpenSearch

Bitbucket Data Center cần **remote search server** cho code search và tìm kiếm project/repository. Tài liệu Bitbucket Data Center 11.0 mô tả remote **OpenSearch**; không được mặc định một search server cũ hoặc Elasticsearch bất kỳ đều được hỗ trợ. Hãy kiểm tra supported search server version theo release.

Một Bitbucket cluster có **một kết nối remote tới search service**; search service có thể là một node hoặc một cluster phía sau load balancer. Bitbucket kết nối tới OpenSearch qua REST API; bảo vệ endpoint bằng TLS/authentication và network rules theo hướng dẫn OpenSearch. Search index được xây dựng từ dữ liệu repository/database và có thể được rebuild khi cần.

Nếu search server unavailable hoặc index chưa đồng bộ:

- Chức năng search có thể bị ảnh hưởng hoặc kết quả không đầy đủ.
- Git clone/fetch/push và các chức năng cốt lõi khác có thể tiếp tục hoạt động tùy tình trạng các thành phần còn lại.
- Search index có thể cần thời gian để rebuild, đặc biệt ở instance lớn.

Search index không thay thế backup của repository/database; nó là dữ liệu có thể tái tạo từ các nguồn chính.

## 6. Luồng request và dữ liệu trong hệ thống

### 6.1. Browser và REST API

~~~text
Browser / REST client
  -> DNS / HTTPS endpoint
  -> Load balancer / reverse proxy
  -> Bitbucket application node
  -> Database / shared home / Mesh / OpenSearch
  -> Response qua load balancer về client
~~~

Browser và REST API thường đi qua HTTP(S) listener. Khi triển khai sau reverse proxy, Bitbucket cần biết base URL/proxy name/port/context path đúng để sinh redirect và link hợp lệ.

### 6.2. Git over SSH và Git over HTTP(S)

~~~text
Git client
  -> SSH/TCP hoặc HTTPS
  -> Load balancer
  -> Bitbucket application node
  -> Mesh hoặc shared Git storage
  -> Git response / packfile về client
~~~

Git over SSH cần TCP forwarding phù hợp; HTTPS Git dùng đường web/HTTP. **SSH Git transport không giống Hazelcast internode communication** và không nên mở cùng cổng cho mọi nguồn mạng.

### 6.3. PR, webhook và CI/CD

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant BB as Bitbucket DC
    participant Hook as Webhook receiver
    participant CI as Bamboo/Jenkins/CI
    participant Reviewer as Reviewer
    Dev->>BB: Push branch
    BB-->>Hook: PR/push event
    BB-->>CI: Trigger/poll/build integration
    Dev->>BB: Create pull request
    BB-->>Hook: Pull request event
    Hook->>CI: Request validation job (if configured)
    CI-->>BB: Build status / result
    Reviewer->>BB: Review and approve
    BB->>BB: Apply merge checks and branch policy
~~~

Bitbucket Data Center là Git collaboration server; **Bitbucket Pipelines là dịch vụ CI/CD của Bitbucket Cloud**. Trong Data Center, nhóm thường kết nối Bamboo, Jenkins hoặc hệ thống CI/CD ngoài qua Application Links, plugins, REST API và webhooks. Một số tích hợp/khả năng phụ thuộc version và app compatibility. Không copy YAML Pipelines Cloud sang Data Center rồi kỳ vọng Data Center tự chạy cùng dịch vụ.

### 6.4. Cluster communication

Application nodes trao đổi membership/cache invalidation và thông tin cluster qua Hazelcast. Theo tài liệu Atlassian, cổng Hazelcast mặc định là **5701**. Chỉ các node được phép trong cluster mới được kết nối; firewall và network segmentation phải ngăn client hoặc host không liên quan truy cập cổng này.

## 7. High availability: cluster xử lý sự cố node như thế nào?

### 7.1. HA trong cùng vị trí triển khai

HA là khả năng duy trì mức dịch vụ chấp nhận được khi một thành phần bị lỗi. Trong Bitbucket Data Center:

- Application nodes chạy active/active; load balancer ngừng gửi request tới node không khỏe.
- Database cần một mô hình HA/failover được hỗ trợ với single-writer endpoint; không dùng active/active clustered database.
- Load balancer cần redundancy hoặc managed HA.
- Shared filesystem cần HA hoặc Mesh thay thế phần repository storage theo kiến trúc.
- Mesh cần đủ replicas/nodes để chịu lỗi theo replication policy.
- Search server có thể cluster phía sau load balancer nếu search availability quan trọng.
- DNS, identity provider, SMTP, CI và các tích hợp quan trọng cũng cần phương án dự phòng.

**HA không đồng nghĩa DR.** Cluster có thể chịu lỗi một application node trong cùng data center, nhưng không bảo vệ trước mất toàn bộ site, ransomware phá shared storage, sai thao tác xóa dữ liệu hoặc lỗi database lan truyền.

### 7.2. Single points of failure cần tìm

| Thành phần | Rủi ro nếu chỉ có một instance | Biện pháp |
| --- | --- | --- |
| Load balancer | Không còn endpoint truy cập nếu hỏng. | HA pair/managed load balancer, health checks, config backup. |
| Database | Toàn cluster không đọc/ghi metadata. | DB HA/replication và failover đã kiểm thử. |
| Shared home | Nhiều node cùng mất khả năng truy cập dữ liệu. | Storage HA, snapshots, restore và DR. |
| Mesh node/replica set | Repository có thể mất availability nếu thiếu replicas. | Thiết kế replica placement/capacity, theo dõi replication. |
| OpenSearch | Search degraded/unavailable. | Cluster/search service HA nếu yêu cầu; rebuild plan. |
| Identity provider | Người dùng không xác thực được. | IdP HA và tài khoản break-glass có kiểm soát. |
| DNS/network | Client không tìm được endpoint hoặc node không liên lạc. | DNS/network redundancy, change controls. |

### 7.3. Node failover và capacity dự phòng

Khi một application node bị loại khỏi load balancer, các node còn lại phải có đủ CPU/RAM/connection capacity để nhận thêm tải. Vì vậy sizing cluster không được dùng tổng công suất danh nghĩa mà phải tính **N-1 capacity** cho tình huống mất một node.

Khi một node hồi phục:

1. Xác nhận ứng dụng khởi động và health check đạt.
2. Kiểm tra node gia nhập cluster, thời gian đồng bộ và kết nối shared services.
3. Kiểm tra logs/JMX/metrics trước khi đưa lại vào pool.
4. Cho traffic quay lại theo drain/enable procedure.
5. Theo dõi latency/error rate sau khi node được phục hồi.

Không tự động đưa node lỗi lặp lại vào pool chỉ vì process đã chạy; cần hiểu nguyên nhân và kiểm tra trạng thái dữ liệu/phụ thuộc.

## 8. Disaster recovery, RPO/RTO và backup

### 8.1. HA khác DR như thế nào?

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **HA** | Nếu một node hoặc thành phần hỏng trong cùng site, dịch vụ còn chạy không? | Load balancer chuyển request từ application node lỗi sang node khác. |
| **DR** | Nếu toàn bộ site/region bị mất, có thể khôi phục ở địa điểm khác không? | Cold standby ở region khác với dữ liệu đã replicate. |
| **Backup** | Có bản dữ liệu độc lập để phục hồi khi xóa nhầm, corruption hoặc ransomware không? | Snapshot nhất quán, lưu offsite/immutable. |
| **Failover** | Chuyển workload từ primary sang standby khi nào và bằng cách nào? | Promote DB replica, bật standby Bitbucket, chuyển DNS/LB. |

Ba mục tiêu DR thường dùng:

- **RPO (Recovery Point Objective):** Mức dữ liệu tối đa có thể chấp nhận mất, tính theo thời gian.
- **RTO (Recovery Time Objective):** Thời gian tối đa để dịch vụ trở lại mức hoạt động đã định.
- **RCO (Recovery Cost Objective):** Chi phí có thể chấp nhận cho phương án phục hồi.

Ví dụ: RPO 15 phút và RTO 2 giờ là **mục tiêu giả định của doanh nghiệp**, không phải cam kết mặc định của Bitbucket Data Center. Phải kiểm tra replication lag và diễn tập thực tế để biết có đạt không.

### 8.2. Những dữ liệu cần backup nhất quán

Atlassian xác định các nguồn dữ liệu quan trọng:

1. **Bitbucket home/shared home:** repository data (nếu chưa dùng Mesh), attachments, plugins, cấu hình và dữ liệu dùng chung.
2. **Database:** PRs, comments, users, groups, permissions và metadata.
3. **Mesh node homes:** dữ liệu repository và Mesh logs khi Mesh đang quản lý Git repositories.
4. **Encryption/configuration material:** các khóa và dữ liệu cấu hình cần để giải mã secrets.

Các vị trí cần chú ý trong shared home theo tài liệu:

~~~text
${BITBUCKET_HOME}/shared/keys
${BITBUCKET_HOME}/shared/secured
${BITBUCKET_HOME}/shared/secrets-config.yaml
~~~

Mất các file khóa/cấu hình này có thể khiến Bitbucket không giải mã được secrets cần thiết sau restore. Không chỉ backup repository folder rồi cho rằng đã sao lưu toàn bộ trạng thái.

### 8.3. Snapshot phải nhất quán giữa filesystem và database

Nếu database snapshot ở thời điểm T1 nhưng shared home snapshot ở T2 trong lúc repository/PR thay đổi, bản restore có thể chứa các phần dữ liệu không tương ứng, dẫn tới lỗi hoặc mất dữ liệu.

Atlassian cung cấp các chiến lược:

| Phương án | Đặc điểm | Điều kiện/đánh đổi |
| --- | --- | --- |
| **Zero Downtime Backup** | Dùng snapshot nhất quán của database và block-level filesystem để giảm/loại downtime lúc backup. | Cần snapshot tools tương thích từ database và filesystem; thời điểm snapshot phải được phối hợp. |
| **DIY Backup** | Dùng công cụ snapshot/copy của vendor, khóa Bitbucket trong khoảng ngắn để tạo snapshot nhất quán. | Có downtime nhỏ; cần kiểm tra đúng quy trình và dữ liệu. |
| **Stop and snapshot** | Dừng toàn bộ application nodes, snapshot shared home và database. | Đơn giản hơn nhưng downtime dài hơn; phải bảo đảm mọi node đã dừng. |

**Không dùng rsync tùy tiện để copy live Git repository đang thay đổi sang DR.** Một repository có thể thay đổi trong khi transfer, tạo bản sao không nhất quán. Atlassian khuyến nghị công nghệ replication hỗ trợ atomic snapshot-level replication để bảo toàn tính toàn vẹn của Git repositories.

### 8.4. Tần suất và kiểm tra restore

Atlassian khuyến nghị tối thiểu:

- Backup **ít nhất hằng ngày**.
- Giữ backup **ít nhất một tháng**.
- Lưu backup ở **địa điểm ngoài site**.
- Thường xuyên restore vào **staging environment** để xác nhận backup dùng được.

Đây là khuyến nghị nền tảng; tổ chức có thể cần tần suất/retention cao hơn tùy dữ liệu, quy định và RPO. Một backup job xanh không chứng minh bản sao có thể khởi động Bitbucket; chỉ **restore test** mới kiểm tra được tính hữu dụng.

### 8.5. DR cold standby

Một mô hình Atlassian mô tả là **cold standby**:

- Standby Bitbucket application nodes và Mesh nodes không chạy liên tục.
- Shared file server và database replica ở standby có thể hoạt động để nhận replication.
- Search server có thể được đồng bộ hoặc rebuild khi failover tùy thiết kế.
- Khi primary site gặp thảm họa, nhóm thực hiện failover theo runbook đã diễn tập.

DR cần replicate:

- Shared home với snapshot consistency.
- Database với replication đủ đáp ứng RPO.
- Mỗi Mesh node home tương ứng nếu dùng Mesh.

Search index có thể tái tạo từ database và repository content; vì vậy có thể không cần replicate toàn bộ index nếu tổ chức chấp nhận thời gian rebuild.

### 8.6. Runbook failover cấp cao

~~~text
1. Incident commander tuyên bố disaster/failover theo tiêu chí đã duyệt.
2. Ngăn primary và standby cùng ghi dữ liệu (split-brain prevention).
3. Xác nhận database và filesystem/Mesh replicas đạt consistency checkpoint.
4. Promote database standby theo runbook DBA.
5. Khởi động Bitbucket standby nodes và Mesh theo đúng thứ tự phụ thuộc.
6. Xác minh cluster, storage, authentication, repository read/write và search.
7. Chuyển DNS/load balancer sang standby endpoint.
8. Kiểm tra Git clone/fetch/push, PR metadata, permissions, CI/webhooks.
9. Ghi RPO thực tế, RTO thực tế, dữ liệu bị mất/khác biệt và quyết định tiếp theo.
10. Không bật lại primary cho ghi cho tới khi có kế hoạch failback rõ ràng.
~~~

Failback về primary là một thay đổi dữ liệu khác, không đơn giản đổi DNS trở lại. Cần đồng bộ ngược, backup trạng thái standby, kiểm tra database/Mesh homes và chọn cutover window.

## 9. Bảo mật trong mô hình tự vận hành

### 9.1. Network segmentation

Thiết kế vùng mạng theo chức năng:

| Vùng | Thành phần | Quy tắc |
| --- | --- | --- |
| **User edge** | DNS, WAF/reverse proxy/load balancer. | Public entrypoint theo chính sách; TLS và rate controls. |
| **Application** | Bitbucket application nodes. | Chỉ nhận traffic từ load balancer và dịch vụ được phép. |
| **Cluster** | Hazelcast/internode communication. | Chỉ các cluster nodes; không expose Internet. |
| **Data** | Database, shared storage, Mesh. | Chỉ app/Mesh/backup hosts theo port và identity cần thiết. |
| **Search** | OpenSearch. | Chỉ Bitbucket cluster và admin/monitoring hosts được phép. |
| **Management** | SSH/admin/monitoring/backup. | Bastion, MFA/privileged access, audit. |

### 9.2. TLS, reverse proxy và Git transport

- Bảo vệ browser/API traffic bằng HTTPS/TLS.
- Nếu TLS terminate tại reverse proxy/load balancer, cấu hình proxy headers, base URL và redirect chính xác.
- Chặn truy cập trực tiếp vào application listener từ Internet nếu chỉ cho phép qua proxy.
- Git over SSH là một đường transport riêng; quản lý SSH host keys, user keys, access keys và firewall.
- Không coi HTTPS cho UI là đã bảo vệ SSH Git transport hoặc kết nối internode.
- Cấu hình TLS/mTLS tới database, search, storage hoặc service khác theo hỗ trợ và chính sách.

### 9.3. Identity, quyền và secrets

- Kết nối LDAP/Active Directory/SSO theo supported configuration và có owner.
- Áp dụng least privilege cho global/project/repository permissions và admin roles.
- Bảo vệ personal HTTP access tokens, project/repository HTTP access tokens, SSH keys và webhook secrets.
- Không dùng tài khoản cá nhân làm service identity lâu dài cho CI hoặc integration.
- Giữ secret trong secret manager hoặc secured configuration; tránh commit vào repository, logs hoặc artifacts.
- Backup encryption keys/configuration cùng dữ liệu cần khôi phục.
- Có break-glass account được kiểm soát, theo dõi và thử quy trình recovery.

### 9.4. App và plugin compatibility

Marketplace apps mở rộng chức năng nhưng có thể truy cập dữ liệu, chạy code hoặc thay đổi workflow. Trước khi cài/nâng cấp:

1. Xác nhận app tương thích với **phiên bản Bitbucket Data Center** cụ thể.
2. Xác định vendor, quyền, dữ liệu đọc/ghi và các dịch vụ ngoài.
3. Kiểm tra tác động hiệu năng/HA, shared storage, database và upgrade.
4. Thử ở staging với dữ liệu đại diện.
5. Ghi owner, license, version, support contact và cách rollback.

Không giả định app Marketplace Cloud tương thích với Data Center; cần đúng bản Data Center-compatible nếu có.

### 9.5. Patch, vulnerability và audit

Đội vận hành cần theo dõi security advisories, release notes và end-of-support announcements. Kế hoạch vá phải bao gồm:

- Bitbucket application version và dependencies/runtime.
- Operating system, Java, Git và container/Helm image nếu dùng.
- Database engine/driver, OpenSearch, Mesh và external components.
- Marketplace apps và custom plugins.
- Reverse proxy, load balancer, SSH, TLS certificates và secrets.
- Runner/CI integrations và webhook receivers.

Audit log của Bitbucket hỗ trợ điều tra một số hoạt động quản trị, nhưng không thay thế logs của database, operating system, reverse proxy, CI, cloud IAM, Mesh và storage. Thiết kế correlation IDs/time sync để điều tra xuyên hệ thống.

## 10. Capacity planning và hiệu năng

### 10.1. Đo workload trước khi chọn số node

Không chọn số application nodes chỉ theo tổng số tài khoản. Thu thập:

- Active users đồng thời và giờ cao điểm.
- Số repositories, kích thước repo, số refs/branches/tags.
- Tần suất clone/fetch/push và kích thước packfiles.
- Git LFS traffic nếu sử dụng.
- Số PR, diff size, comments, code review và REST API calls.
- CI polling/webhook volume và số build agents.
- App/plugin workload, search indexing và code search queries.
- Growth rate theo tháng/quý, data retention và backup window.

### 10.2. Tăng application nodes hay Mesh?

| Bottleneck đo được | Thành phần cần xem xét |
| --- | --- |
| Web/API, PR UI, REST, request concurrency | Application nodes, JVM, load balancer, session affinity. |
| Git object access, clone/fetch/push latency | Mesh, local disk IOPS, CPU/RAM và network. |
| Database latency/locks/connections | DB sizing, query health, connection pool, replication. |
| NFS latency hoặc throughput | Shared storage, NFS configuration, migration status sang Mesh. |
| Search chậm/index lag | OpenSearch nodes, shard/index health, CPU/RAM/disk. |
| Pipeline trigger/status callback chậm | CI service, webhook receiver, API rate/latency. |

Thêm application nodes không nhất thiết giải quyết bottleneck Git storage, database hoặc search. Mỗi tầng phải được đo độc lập.

### 10.3. Platform support là một phần của capacity plan

Bitbucket Data Center **11.0 được phát hành ngày 8/12/2026** và là platform release. Trang **Supported platforms** của 11.0 liệt kê Java 25, database versions cụ thể và OpenSearch 2.x/3.x; release notes cũng nêu Java 21 bị loại khỏi danh sách hỗ trợ. Đây là ví dụ cho version đó, không phải cam kết tương thích cho các bản khác. Trước khi cấp tài nguyên hoặc nâng cấp:

1. Chốt version Bitbucket mục tiêu.
2. Đối chiếu OS, Java, database, driver, Mesh, OpenSearch, Git client và storage.
3. Kiểm tra app compatibility và plugin dependencies.
4. Kiểm tra cloud service limits, network throughput và IOPS.
5. Chạy load test theo profile gần thực tế.

### 10.4. Năng lực dự phòng

Nếu cluster có N application nodes, sizing cần chứng minh còn đủ công suất khi mất một node hoặc khi một node đang được nâng cấp. Tương tự, Mesh replication và DB failover phải còn đủ năng lực khi một node/replica không hoạt động. Đừng đặt capacity vừa đủ cho tình trạng bình thường mà không có headroom.

## 11. Monitoring, logs và vận hành hằng ngày

### 11.1. Những lớp cần giám sát

| Lớp | Chỉ số/health cần theo dõi |
| --- | --- |
| **Load balancer** | Backend health, connection count, latency, 4xx/5xx, TLS expiry. |
| **Application node** | JVM heap/GC, CPU/RAM, thread pools, request latency, errors, node membership. |
| **Database** | Connections, query latency, locks/deadlocks, replication lag, disk, backups. |
| **Shared storage** | Mount state, IOPS, latency, throughput, inode/disk, NFS errors. |
| **Mesh** | Node availability, replica health, disk/CPU/RAM, Git operation latency. |
| **OpenSearch** | Cluster health, indexing lag, disk/shards, query latency, rebuild status. |
| **Pipelines/CI** | Webhook delivery, queue delay, build status callbacks, credential expiry. |
| **Security** | Login failures, admin changes, access anomalies, app changes, vulnerability advisories. |
| **Backup/DR** | Last successful snapshot, replication lag, restore test, RPO/RTO evidence. |

### 11.2. JMX và application metrics

Bitbucket Data Center hỗ trợ JMX metrics để giám sát JVM/application. Có thể dùng JMX exporter với Prometheus hoặc APM khác theo cấu hình. Từ Bitbucket 8 trở lên, Git operations được xử lý qua Mesh sidecar theo kiến trúc tài liệu; vì vậy để theo dõi đầy đủ cần xem **cả application process và Mesh sidecar/process** khi có liên quan.

JMX là một giao diện quản trị/monitoring nhạy cảm. Nếu bật remote JMX:

- Bật authentication và bảo vệ password file.
- Giới hạn network access vào monitoring hosts.
- Dùng TLS khi phù hợp.
- Không public JMX port ra Internet.
- Bảo vệ metrics endpoint vì metadata có thể tiết lộ thông tin hạ tầng.

### 11.3. Log và correlation

Tập trung logs có kiểm soát từ:

- Bitbucket application nodes.
- Mesh nodes.
- Reverse proxy/load balancer.
- Database và OpenSearch.
- OS/kernel, filesystem/NFS và network.
- CI server/webhook receiver.
- Identity provider và privileged access.

Đồng bộ thời gian là điều kiện quan trọng để ghép timeline. Không gửi log chứa access tokens, credentials, personal data hoặc source snippets tới hệ thống observability chưa được phê duyệt.

### 11.4. Operational runbooks

Tối thiểu cần runbook cho:

1. Application node không khỏe/không gia nhập cluster.
2. Hazelcast cluster membership/latency bất thường.
3. Load balancer mất backend hoặc TLS certificate sắp hết hạn.
4. Database failover, connection pool cạn hoặc query chậm.
5. Shared home/NFS mount lỗi hoặc storage gần đầy.
6. Mesh node mất kết nối/replica unhealthy.
7. OpenSearch down hoặc index cần rebuild.
8. Webhook/CI integration không nhận sự kiện.
9. Restore backup và DR failover/failback.
10. Upgrade/rollback và app compatibility issue.

## 12. Nâng cấp, thay đổi và tương thích

### 12.1. Trước khi upgrade

1. Xác định version hiện tại và version đích.
2. Kiểm tra **Supported platforms**, end-of-support announcements và version-specific upgrade notes.
3. Kiểm tra Java, Git, database, OpenSearch, Mesh và hệ điều hành.
4. Kiểm tra Marketplace apps/custom plugins tương thích.
5. Xem Support Tools/Log analyzer và xử lý vấn đề tồn đọng.
6. Backup đầy đủ database, shared home, Mesh homes và encryption/configuration keys.
7. Restore thử backup trong staging.
8. Kiểm thử upgrade trên staging có dữ liệu/app representative.
9. Lập change window, owner, rollback criteria và thông báo người dùng.

### 12.2. Rolling upgrade có giới hạn

Atlassian hỗ trợ **rolling upgrade không downtime** cho một số **bug-fix updates** trên multi-node Data Center cluster. Quy trình nâng từng node trong khi các node còn lại phục vụ người dùng, thông qua upgrade mode và điều kiện phù hợp.

**Không áp dụng rolling upgrade cho mọi loại upgrade.** Feature/platform/major upgrades có thể cần downtime và migration steps. Hãy theo đúng upgrade guide của version đích; không suy từ ví dụ bug-fix upgrade rằng nâng major version cũng không gián đoạn.

### 12.3. Marketplace apps và custom integrations

Upgrade Bitbucket có thể ảnh hưởng API behavior, plugin compatibility, bundled libraries, Java/runtime và các tích hợp. Ví dụ, Bitbucket 11.0 là platform release trên Atlassian Data Center Platform 9, yêu cầu Java 25 và có thay đổi về cách app đóng gói dependencies; app dựa vào runtime plugin transformation có thể bị vô hiệu hóa khi nâng cấp. Cần:

- Inventory tất cả apps và custom plugins.
- Kiểm tra phiên bản tương thích trong Atlassian Marketplace/vendor docs.
- Thử PR, clone, search, webhook, CI, authentication và custom REST integrations trên staging.
- Gỡ hoặc nâng cấp app không tương thích theo change plan.
- Giữ bản backup và rollback plan cho app/configuration.

### 12.4. Thay đổi kiến trúc

Các thay đổi như chuyển Git repositories sang Mesh, đổi NFS, đổi database, thay reverse proxy hoặc di chuyển data center cần dự án riêng:

- Dependency map và inventory dữ liệu.
- Performance baseline trước/sau.
- Data consistency và replication plan.
- Backup/restore/failback.
- Security review và network rules.
- Staging migration rehearsal.
- Maintenance window, owner và rollback criteria.

Không thay nhiều tầng hạ tầng cùng một change nếu không thể xác định nguyên nhân khi có sự cố.

## 13. Tích hợp hệ thống trong môi trường Data Center

### 13.1. Identity và user directory

Bitbucket Data Center có thể tích hợp identity provider/directory theo cấu hình được hỗ trợ. Tổ chức phải quản lý:

- User/group provisioning và deprovisioning.
- SSO/LDAP/AD connectivity, certificates và failover.
- Quyền admin và break-glass.
- Đồng bộ group, nested groups và mapping.
- Audit khi user/group/permissions thay đổi.

Identity provider down có thể khiến đăng nhập mới bị ảnh hưởng dù application cluster vẫn khỏe; đây là một dependency riêng.

### 13.2. CI/CD và build agents

Bitbucket Data Center tích hợp với Bamboo, Jenkins và các hệ thống CI khác thông qua plugin, Application Links, webhook hoặc REST API. Platform team phải kiểm soát:

- Credential/service identity dùng bởi CI.
- Network path từ CI tới Bitbucket và artifact registry.
- Webhook signing/validation và retry/idempotency.
- Build status callback đúng commit SHA.
- Runner/agent host isolation, patching và cleanup.
- Secrets injection, log redaction và permission boundaries.

**Không nhầm Bitbucket Cloud Pipelines với CI built-in của Data Center.** Nếu tổ chức dùng một CI service bên ngoài, service đó có vòng đời, license, backup và trách nhiệm vận hành riêng.

### 13.3. Webhooks, REST API và external services

Webhook receiver có thể xử lý PR events, push events hoặc build events. Khi vận hành:

- Chỉ đăng ký event cần thiết.
- Dùng HTTPS và secret/signature validation theo tài liệu.
- Xác minh payload, repository, event type và duplicate deliveries.
- Giới hạn quyền API của bot/receiver.
- Ghi audit và không log credential.
- Có retry/backoff và dead-letter/reconciliation plan.

External integrations như Jira, artifact registries, secret managers, email, security scanners hoặc code quality tools phải được ghi trong service catalog, có owner và quy trình offboarding.

## 14. Ma trận trách nhiệm tự vận hành

| Nhóm | Trách nhiệm chính | Bằng chứng cần giữ |
| --- | --- | --- |
| **Platform/Infrastructure** | VM/container, OS, app nodes, load balancer, DNS, cluster network, storage connectivity. | Topology, config version, capacity, change tickets, node health. |
| **Database team** | DB engine/version, HA, backup, restore, connection pool, replication, query health. | DB support matrix, backup/restore evidence, failover test. |
| **Storage/Mesh team** | Shared home/NFS, Mesh nodes, disk, IOPS, replica health, snapshots. | Storage map, replica status, capacity and restore evidence. |
| **Security/IAM** | TLS, IdP, admin access, firewall, vulnerability response, secrets, audit. | Access reviews, security findings, certificates, incident reports. |
| **Bitbucket application admin** | Projects/repos, permissions, branch policies, apps, settings, upgrade compatibility. | App inventory, config export, admin audit and release notes. |
| **CI/CD owner** | Bamboo/Jenkins/other CI, webhooks, runners, build agents, secrets and callbacks. | Pipeline logs, runner inventory, integration tests, credential rotation. |
| **SRE/Operations** | SLO, monitoring, alerting, incident coordination, runbooks, DR exercises. | Dashboards, alerts, postmortems, RTO/RPO exercise results. |
| **Developer/team owner** | Repo ownership, PR workflow, code review, branch discipline and release readiness. | CODEOWNERS/reviewer mapping, PR approvals, build status and release record. |
| **Vendor/app owner** | Marketplace app support, license, compatibility, vendor incidents. | Vendor SLA, app compatibility matrix, renewals and exit plan. |

Một hệ thống có thể có một người đảm nhiệm nhiều vai trò ở quy mô nhỏ; điều quan trọng là **mọi trách nhiệm đều có owner**, không có vùng “ai cũng nghĩ đội khác làm”.

## 15. Licensing, product lifecycle và kế hoạch dài hạn

### 15.1. Cập nhật chính sách Data Center của Atlassian

Atlassian công bố lộ trình kết thúc vòng đời cho nhiều sản phẩm Data Center vào **28/03/2029**. Tuy nhiên, trang chính thức nêu rõ **Bitbucket Data Center và Bamboo Data Center là ngoại lệ: hai sản phẩm này sẽ không kết thúc vòng đời vào mốc 2029**. Khách hàng Bitbucket/Bamboo Data Center hiện hữu có thể chọn renew sang **Bitbucket Hybrid License** khi subscription hiện tại kết thúc, cho phép sử dụng Bitbucket Data Center, Bamboo Data Center và Bitbucket Cloud; môi trường Data Center đang chạy vẫn được giữ nguyên và không cần chuyển dữ liệu chỉ để đổi license. Điều kiện eligibility và điều khoản renewal cần xác minh với Atlassian account representative. Tổ chức cần:

1. Xác minh subscription hiện tại và điều kiện khách hàng hiện hữu.
2. Trao đổi với Atlassian account representative về Hybrid License và điều khoản thực tế.
3. Đánh giá khả năng tiếp tục self-managed repositories/build environments.
4. Xem xét Cloud để sử dụng các năng lực mới và kết nối giữa Cloud/Data Center khi phù hợp.
5. Lập roadmap về license, support, apps, integrations, compliance và kỹ năng vận hành.

**Không áp dụng mốc EOL chung của Jira/Confluence Data Center cho Bitbucket Data Center.** Cũng không suy rằng ngoại lệ này miễn tổ chức khỏi việc quản lý subscription, security updates, app compatibility và supported platforms.

### 15.2. Cloud, Data Center hay Hybrid?

| Cân nhắc | Data Center self-managed | Bitbucket Cloud | Hybrid |
| --- | --- | --- | --- |
| Hạ tầng | Tổ chức tự vận hành. | Atlassian vận hành dịch vụ. | Kết hợp hai mô hình theo nhu cầu. |
| Kiểm soát môi trường | Cao, nhưng kéo theo trách nhiệm vận hành. | Cấu hình trong giới hạn dịch vụ Cloud. | Có thể giữ repositories/build environments cần self-managed. |
| HA/backup | Tổ chức thiết kế và kiểm thử. | Theo dịch vụ Atlassian và cam kết dịch vụ. | Mỗi phần có mô hình vận hành riêng. |
| Tích hợp | App/plugin và hệ thống tự quản lý. | Cloud apps/connectors và dịch vụ SaaS. | Cần quản lý identity, data flow và integration boundary. |
| Năng lực mới | Phụ thuộc release Data Center và app support. | Nhận tính năng Cloud theo roadmap. | Có thể tiếp cận Cloud features song song self-managed. |

Đây là khung đánh giá, không phải kết luận Cloud hoặc Data Center luôn tốt hơn. Chọn mô hình theo data residency, regulatory requirements, network, integration, availability, total cost, support và năng lực đội vận hành.

## 16. Tình huống thực tế: mất một application node hay mất cả storage?

### 16.1. Bối cảnh

Tổ chức giả định vận hành:

~~~text
Bitbucket Data Center: 11.0 (ví dụ)
Application nodes: bb-app-01, bb-app-02, bb-app-03
Load balancer: bb-lb.internal.example
Database: PostgreSQL primary/standby (single writer)
Shared home: NFS storage
Mesh: enabled for selected repositories
Search: remote OpenSearch cluster
CI: Jenkins
~~~

### 16.2. Sự cố A — application node 02 bị dừng

**Dấu hiệu:** Health check của bb-app-02 fail; load balancer ngừng gửi request đến node đó; người dùng vẫn truy cập Bitbucket.

**Phân tích:**

1. Xác minh các node còn lại vẫn ở cluster và cùng version.
2. Xác minh DB, shared home, Mesh và OpenSearch vẫn hoạt động.
3. Kiểm tra load balancer connection drain/health check.
4. Kiểm tra capacity còn lại có chịu tải được không.
5. Xem logs/JVM/GC/network của node lỗi.

**Khắc phục:** Sửa node trong isolation, kiểm tra local home/config/clock/cluster membership rồi mới đưa lại vào pool. Không cần failover sang DR site nếu sự cố chỉ nằm ở một application node và HA hoạt động đúng.

### 16.3. Sự cố B — shared storage bị mất kết nối

**Dấu hiệu:** Nhiều application nodes báo lỗi filesystem; repository chưa migrate sang Mesh không truy cập được; một số request có thể fail dù app process vẫn chạy.

**Phân tích:**

1. Kiểm tra NFS server, mount state, network và file locks.
2. Xác định repositories nào đang nằm trong shared home và repositories nào ở Mesh.
3. Kiểm tra DB còn khỏe nhưng không kết luận dữ liệu toàn vẹn chỉ vì database hoạt động.
4. Dừng thao tác ghi nếu có nguy cơ corruption theo runbook.
5. Kiểm tra snapshot/replica consistency trước khi restore.

**Khắc phục:** Khôi phục storage theo quy trình, xác minh repository integrity và các dịch vụ liên quan. Không dùng rsync trên dữ liệu Git đang ghi để tạo bản sao tạm.

### 16.4. Sự cố C — mất toàn bộ primary site

**Dấu hiệu:** Application nodes, database hoặc shared storage không còn truy cập được do sự cố data center.

**Phân tích:** Đây là DR scenario. HA trong cùng site không giải quyết được. Incident commander kích hoạt cold standby theo RTO/RPO, xác minh consistency của DB/shared home/Mesh homes, khởi động standby và chuyển endpoint.

### 16.5. Bài học

| Sự cố | Lớp xử lý | Không nên làm |
| --- | --- | --- |
| Mất một app node | HA/load balancer. | Khởi động cả DR site khi không cần. |
| Mất shared storage | Storage HA/restore. | Coi DB backup riêng là đủ. |
| Mất một Mesh node | Mesh replica health/capacity. | Xóa hoặc rebuild repository thủ công khi chưa kiểm tra replicas. |
| Mất search server | Search HA/rebuild index. | Restore search index thay cho repository/database. |
| Mất cả site | DR failover. | Bật primary và standby cùng ghi dữ liệu. |

## 17. Bài thực hành: thiết kế một Bitbucket Data Center lab

### 17.1. Mục tiêu và phạm vi

Thiết kế một kiến trúc lab cho tổ chức giả định có:

~~~text
Project / business unit: engineering
Developers: 120
Repositories: 350
Source data: 2 TB (giả định)
CI: Jenkins
Database: supported external PostgreSQL
Availability target: 99.9% (mục tiêu giả định)
RPO target: 15 minutes (giả định)
RTO target: 2 hours (giả định)
Deployment: Bitbucket Data Center
~~~

Đây là **bài thiết kế**, không yêu cầu cài production. Không sử dụng thông tin nội bộ hoặc license key thật. Nếu có môi trường sandbox được cấp phép, chỉ thao tác theo quyền và change window của lab.

### Phần A — Vẽ kiến trúc

1. Vẽ load balancer/reverse proxy và DNS endpoint.
2. Chọn số application nodes ban đầu và lý do.
3. Chọn external database và mô tả HA/backup.
4. Chọn shared home filesystem.
5. Quyết định có dùng Mesh hay không; giải thích dữ liệu Git nằm ở đâu.
6. Chọn remote OpenSearch và phương án HA/rebuild.
7. Vẽ network boundaries: user edge, application, cluster, data, management.
8. Đánh dấu các điểm có thể là single point of failure.

### Phần B — Data mapping

Hoàn thành bảng:

| Dữ liệu | Vị trí | Backup? | DR replication? | Owner |
| --- | --- | --- | --- | --- |
| Repository Git chưa migrate | Shared home | Có | Có | Storage/platform |
| Repository Git đã migrate | Mesh node homes | Có | Có | Mesh/platform |
| PR/comments/users/permissions | Database | Có | Có | DBA |
| Plugins/config/attachments | Shared home | Có | Có | Bitbucket admin |
| Encryption keys/config | Shared home secure paths | Có, bảo vệ nghiêm ngặt | Có | Security/platform |
| Search index | OpenSearch | Tùy chiến lược; có thể rebuild | Optional | Search/platform |
| Node logs/cache/temp | Local home | Theo log policy | Không phải dữ liệu source chính | Operations |

### Phần C — Đặt mục tiêu HA/DR

1. Phân biệt HA trong cùng site và DR site khác vùng.
2. Xác định RPO/RTO theo business impact.
3. Đề xuất DB replication, shared home snapshot replication và Mesh home replication.
4. Chọn backup strategy (Zero Downtime Backup hoặc DIY) phù hợp filesystem/database.
5. Định nghĩa failover/failback, người được quyền tuyên bố disaster và cách tránh split-brain.
6. Đặt lịch restore test và DR exercise.

### Phần D — Security và operational ownership

1. Liệt kê các port/flow cần thiết, đặc biệt HTTP(S), SSH/TCP, DB, NFS, Hazelcast và OpenSearch.
2. Chỉ định ai quản lý TLS, IdP, secrets, admin access và patching.
3. Đặt monitoring cho app, DB, NFS, Mesh, search và CI.
4. Lập runbook cho app node failure, database failover, storage outage và site disaster.
5. Xác định Marketplace app compatibility và upgrade gates.

### Phần E — Kiểm thử giả lập

| Kịch bản | Câu hỏi | Kết quả cần chứng minh |
| --- | --- | --- |
| App node down | LB có loại node lỗi? | Node còn lại phục vụ request, alert được tạo. |
| DB failover | DB replica có dữ liệu đủ mới? | Application reconnect và kiểm tra PR metadata. |
| NFS unavailable | Repo chưa migrate có bị ảnh hưởng? | Có recovery/consistency plan. |
| Mesh node down | Replica còn lại có phục vụ repo? | Git read/write theo policy và replica repair. |
| OpenSearch down | Chức năng nào bị ảnh hưởng? | Search degraded, core Git/PR behavior được kiểm tra riêng. |
| Primary site down | Standby có đủ dữ liệu? | RPO/RTO được đo qua diễn tập. |

Không cố ý tắt database, filesystem hoặc application node production để làm bài. Có thể dùng sơ đồ, test environment hoặc tabletop exercise; ghi **EXPECTED ONLY** nếu chưa thực hiện.

### Phần F — Mẫu báo cáo

~~~text
Bitbucket version / supported platform matrix: ...
Deployment model: single node / cluster / Kubernetes / cloud template
Application nodes and N-1 capacity: ...
Load balancer / TLS / SSH traffic: ...
Database engine/version/HA owner: ...
Shared home filesystem / NFS version: ...
Mesh enabled / repositories migrated: ...
Remote search engine/version/HA: ...
Network segmentation / Hazelcast access: ...
CI/CD integration and service owners: ...
Backup strategy and protected data sources: ...
Encryption keys/configuration backed up: PASS / FAIL / NOT RUN
Restore test date/result: ...
DR design / RPO / RTO: ...
Monitoring/JMX/alerts: ...
Marketplace app compatibility: ...
Upgrade plan / rollback criteria: ...
Licensing / Hybrid strategy review: ...
Single points of failure: ...
Risks / owner / remediation due date: ...
Final decision: ready for lab / redesign required / blocked
~~~

### Phần G — Tiêu chí hoàn thành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Architecture** | Đúng application nodes, LB, database, shared home, Mesh và search. |
| **Data mapping** | Xác định chính xác vị trí dữ liệu và thành phần cần backup. |
| **Network** | Phân biệt traffic user, Git, cluster, database, storage và search. |
| **HA/DR** | Không nhầm node failover với site disaster recovery. |
| **Backup** | Có snapshot nhất quán, encryption keys và restore test. |
| **Security** | Network segmentation, TLS, secrets và app compatibility có owner. |
| **Operations** | Có monitoring, runbooks, upgrade plan và RACI. |
| **Lifecycle** | Hiểu chính sách riêng của Bitbucket/Bamboo Data Center và Hybrid License. |
| **Evidence** | Phân biệt kết quả thực tế với EXPECTED ONLY/NOT RUN. |

## 18. Checklist tự vận hành trước khi đưa vào production

- [ ] Chốt đúng Bitbucket Data Center version và **Supported platforms**.
- [ ] Chọn single node hay cluster theo HA/capacity; không dùng cluster chỉ vì tên Data Center.
- [ ] Nếu cluster, mọi application nodes chạy cùng version và đồng bộ clock/timezone.
- [ ] Load balancer hỗ trợ HTTP(S), TCP SSH, sticky sessions và health checks.
- [ ] Chỉ endpoint cần thiết public; app/database/storage/Mesh/search/Hazelcast ở network riêng.
- [ ] Hazelcast port chỉ cho cluster nodes được phép truy cập.
- [ ] External database được hỗ trợ, sizing connections và có HA/backup.
- [ ] Shared home được mount cùng path/permissions và có I/O capacity phù hợp.
- [ ] Nếu dùng Mesh, có migration inventory, node capacity, replica health và Mesh backup/DR.
- [ ] Nếu chưa migrate toàn bộ repositories, shared home vẫn được backup như Git data source.
- [ ] Remote OpenSearch đúng version hỗ trợ, có monitoring và rebuild procedure.
- [ ] Local home/shared home/database/Mesh home được phân biệt trong data map.
- [ ] Encryption keys/configuration files được backup cùng dữ liệu.
- [ ] Snapshot filesystem và database nhất quán; không rsync live Git data tùy tiện.
- [ ] Backup lưu offsite, retention theo policy và restore test định kỳ.
- [ ] RPO/RTO có owner và được diễn tập.
- [ ] TLS/reverse proxy/SSH/IdP/secrets được kiểm soát.
- [ ] Marketplace apps/plugins tương thích đúng version.
- [ ] CI/CD/webhook/runner có service owner, secret policy và audit.
- [ ] Monitoring bao gồm app, DB, NFS, Mesh, search, LB, CI và security events.
- [ ] Upgrade plan có staging test, backup, rollback criteria và maintenance window.
- [ ] Có incident runbooks cho node failure, DB/storage/search outage và DR.
- [ ] Có RACI rõ ràng cho platform, DBA, storage, security, app admin, CI và SRE.
- [ ] Licensing/Hybrid strategy được rà soát theo hợp đồng hiện hành.

## 19. Ghi nhớ

- **Bitbucket Data Center là mô hình self-managed**: tổ chức vận hành application, database, storage, network, search, backup, security, monitoring và upgrade.
- Có thể chạy **một application node** hoặc **cluster nhiều node**; cluster active/active hỗ trợ HA và scale ứng dụng.
- Kiến trúc cluster thường gồm **load balancer, application nodes, external database, shared home và remote search**; Bitbucket Mesh có thể tách Git repository storage thành tầng phân tán/replicated.
- **Local home** chứa logs/cache/temp; **shared home** giữ cấu hình/plugins/attachments và repositories chưa migrate; **Mesh node homes** giữ repositories đã migrate; database giữ PR/users/permissions/metadata.
- Load balancer cần HTTP(S), TCP SSH và sticky sessions; application nodes cần cùng version, đồng bộ thời gian và network tốc độ cao.
- **Hazelcast** phục vụ cluster communication; cổng mặc định 5701 phải chỉ mở cho node được phép.
- Bitbucket Data Center cần external database và remote search server đúng phiên bản hỗ trợ; search index có thể rebuild nhưng database/Git storage là dữ liệu chính.
- **HA không phải DR**: app cluster không tự bảo vệ toàn bộ site hoặc backup corruption. DR cần replication nhất quán của shared home, database và Mesh homes nếu dùng.
- Backup phải gồm encryption keys/configuration; restore test là bằng chứng quan trọng hơn việc chỉ có backup job xanh.
- Rolling upgrade không downtime chỉ áp dụng cho một số bug-fix updates trên multi-node cluster; major/feature upgrades cần quy trình riêng.
- Bitbucket Data Center và Bamboo Data Center là ngoại lệ trong thông báo EOL chung của Atlassian: chúng **không kết thúc vòng đời năm 2029**; khách hàng hiện hữu có lộ trình Bitbucket Hybrid License theo điều khoản Atlassian.
- Self-managed chỉ có hiệu quả khi mỗi thành phần có **owner, monitoring, runbook, backup/restore và kế hoạch lifecycle** rõ ràng.

## Tài liệu tham khảo chính thức

- [Atlassian — Install Bitbucket Data Center (11.0)](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html)
- [Atlassian — Supported platforms (Bitbucket Data Center 11.0)](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html)
- [Atlassian — Bitbucket Data Center requirements](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-requirements-913477100.html)
- [Atlassian — Clustering with Bitbucket](https://confluence.atlassian.com/bitbucketserver/clustering-with-bitbucket-776640164.html)
- [Atlassian — Bitbucket Mesh](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-1216582989.html)
- [Atlassian — Set up and configure Mesh nodes](https://confluence.atlassian.com/bitbucketserver/set-up-and-configure-mesh-nodes-1188783367.html)
- [Atlassian — Install and configure remote OpenSearch (11.0)](https://confluence.atlassian.com/bitbucketserver/install-and-configure-a-remote-opensearch-server-1115664379.html)
- [Atlassian — Data recovery and backups](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html)
- [Atlassian — HTTP access tokens (Bitbucket Data Center 11.0)](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html)
- [Atlassian — Disaster recovery guide for Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html)
- [Atlassian — Upgrade Bitbucket Data Center (11.0)](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html)
- [Atlassian — Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html)
- [Atlassian — Upgrade Bitbucket without downtime (10.5)](https://confluence.atlassian.com/bitbucketserver/upgrade-bitbucket-without-downtime-1038780379.html)
- [Atlassian — Monitor application performance](https://confluence.atlassian.com/bitbucketserver/monitor-application-performance-1167692894.html)
- [Atlassian — Proxy and secure Bitbucket](https://confluence.atlassian.com/bitbucketserver/proxy-and-secure-bitbucket-1680279253.html)
- [Atlassian — High availability for Bitbucket](https://confluence.atlassian.com/bitbucketserver/high-availability-for-bitbucket-776640137.html)
- [Atlassian — Data Center End of Life and Bitbucket Hybrid License](https://www.atlassian.com/licensing/data-center-end-of-life)
