# Database listener

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định database listener, địa chỉ bind, port và giao thức mà hệ quản trị cơ sở dữ liệu cung cấp.
- Lập bản đồ đường kết nối từ ứng dụng, người quản trị, proxy và workload tới database.
- Đánh giá rủi ro listener public, bind trên mọi interface, IPv6, DNS và endpoint failover.
- Thiết kế network segmentation, private endpoint, firewall rule và allowlist theo nguồn truy cập.
- Cấu hình authentication, TLS, certificate verification và database account theo least privilege.
- Phân biệt listener ứng dụng, listener quản trị, replication, cluster, metrics và backup.
- Giám sát connection, authentication failure, thay đổi cấu hình và truy cập bất thường.
- Kiểm thử database listener trong phạm vi được phê duyệt bằng phương pháp an toàn, có kiểm soát.

## 1. Database listener là gì?

**Database listener** là thành phần lắng nghe kết nối mạng hoặc IPC để nhận yêu cầu từ client, ứng dụng hay dịch vụ quản trị. Listener có thể là process của database server, proxy, gateway hoặc endpoint do nền tảng cloud quản lý.

Khi một ứng dụng kết nối database, thông tin đích thường gồm hostname hoặc IP, port, giao thức và tùy chọn bảo mật. Listener tiếp nhận kết nối, thực hiện hoặc chuyển tiếp quá trình xác thực, sau đó cho phép session database được thiết lập theo policy.

Các hệ quản trị phổ biến có listener mặc định hoặc cấu hình thường gặp như:

| Hệ quản trị | Giao thức/kênh thường gặp | Port mặc định thường gặp |
|---|---|---:|
| PostgreSQL | PostgreSQL wire protocol qua TCP | 5432 |
| MySQL | MySQL protocol qua TCP | 3306 |
| MariaDB | MySQL-compatible protocol | 3306 |
| Microsoft SQL Server | TDS qua TCP | 1433 |
| Oracle Database | Oracle Net Listener | 1521 |
| MongoDB | MongoDB wire protocol | 27017 |
| Redis | RESP qua TCP | 6379 |
| Cassandra | CQL native transport | 9042 |

Port có thể thay đổi theo cấu hình, proxy, managed service hoặc triển khai nhiều instance. Không được coi port mặc định là bằng chứng chắc chắn cho loại dịch vụ hoặc trạng thái bảo mật.

Database listener là một phần của **data-store attack surface**. Nếu listener có thể tiếp cận từ mạng không phù hợp, thiếu xác thực hoặc cho phép client không đáng tin thiết lập session, dữ liệu và dịch vụ phụ thuộc có thể bị ảnh hưởng.

## 2. Vì sao database listener cần được kiểm kê?

Một hệ thống thường có nhiều listener hơn một endpoint database chính:

- Listener cho ứng dụng production.
- Listener read replica hoặc reporting.
- Listener quản trị và maintenance.
- Listener replication hoặc cluster.
- Listener metrics, health check và monitoring.
- Listener backup, restore hoặc data migration.
- Listener của proxy, connection pooler hoặc database gateway.
- Listener của managed database và private endpoint.
- Listener tạm thời trong staging, test hoặc disaster recovery.

Nếu chỉ kiểm tra port chính, tổ chức có thể bỏ sót listener quản trị, endpoint replica, cổng nội bộ hoặc dịch vụ phụ được expose ngoài dự kiến.

### 2.1. Inventory tối thiểu

| Trường | Nội dung |
|---|---|
| Listener ID | Mã định danh nội bộ |
| Database/service | Hệ quản trị và instance/cluster |
| Hostname/IP | Địa chỉ client sử dụng |
| Bind address | Interface mà process lắng nghe |
| Port/protocol | Port TCP/UDP hoặc IPC và giao thức |
| Environment | Production, staging, development hoặc DR |
| Owner | Nhóm chịu trách nhiệm |
| Network zone | Public, private, data, management hoặc isolated |
| Allowed sources | CIDR, workload identity hoặc principal |
| Authentication | Cơ chế xác thực client |
| TLS policy | TLS version, CA và client verification |
| Listener purpose | App, admin, replication, metrics hoặc proxy |
| Dependencies | Ứng dụng, proxy, replica và failover |
| Monitoring | Connection, authentication và configuration event |
| Evidence/review | Bằng chứng và ngày rà soát |

Inventory cần liên kết listener với database instance, network security group, firewall, DNS record, owner và consumer thực tế.

## 3. Database listener trong network attack surface

Listener là điểm tiếp nhận kết nối tới data store. Các thành phần liên quan thường gồm:

- Client application và workload identity.
- DNS resolver và service discovery.
- Firewall, router, security group và network ACL.
- VPN, private link hoặc private endpoint.
- Load balancer, proxy và connection pooler.
- Database listener và authentication layer.
- Database engine, replication và storage.
- Monitoring, backup và management plane.

~~~mermaid
flowchart LR
    A[Application workload] --> B[DNS / service discovery]
    B --> C[Firewall / network policy]
    C --> D[Private endpoint or proxy]
    D --> E[Database listener]
    E --> F[Authentication and TLS]
    F --> G[(Database engine)]
    H[Admin workstation] --> I[VPN / bastion]
    I --> C
    G --> J[Replication / backup]
    G --> K[Audit and monitoring]
~~~

Sơ đồ thể hiện một mô hình tham khảo. Có hệ thống client kết nối trực tiếp tới listener; có hệ thống bắt buộc đi qua proxy hoặc private endpoint. Cần ghi rõ nơi TLS được kết thúc và principal nào có thể mở session.

### 3.1. Câu hỏi lập bản đồ

- Listener nào đang mở và process nào sở hữu socket?
- Listener bind trên loopback, private interface, public interface hay wildcard?
- Port có thể truy cập từ subnet hoặc Internet nào?
- IPv4 và IPv6 có policy giống nhau không?
- Có proxy, NAT, load balancer hoặc tunnel ở giữa không?
- Ứng dụng nào được phép kết nối?
- Quản trị viên truy cập qua đường nào?
- Replication, monitoring và backup dùng listener nào?
- Authentication và TLS có bắt buộc không?
- Có endpoint failover hoặc DNS alias cũ không?

## 4. Bind address và network interface

Bind address xác định địa chỉ/interface mà listener nhận kết nối.

Các trường hợp thường gặp:

- 127.0.0.1: chỉ lắng nghe loopback IPv4.
- ::1: chỉ lắng nghe loopback IPv6.
- Một private IP cụ thể: lắng nghe trên interface được chọn.
- 0.0.0.0: lắng nghe trên mọi interface IPv4.
- Địa chỉ :: lắng nghe trên mọi interface IPv6; hành vi dual-stack phụ thuộc hệ điều hành và cấu hình socket.

### 4.1. Bind trên mọi interface

Bind wildcard có thể cần cho container hoặc server có nhiều interface, nhưng làm tăng khả năng listener nhận kết nối qua interface không dự kiến. Firewall và network policy phải giới hạn nguồn thực sự.

Không mặc định 0.0.0.0 đồng nghĩa public Internet; khả năng truy cập còn phụ thuộc routing và firewall. Tuy nhiên, đây là cấu hình cần được kiểm tra kỹ.

### 4.2. Bind trên loopback

Loopback phù hợp khi client và database proxy cùng host hoặc khi chỉ cho phép local agent kết nối. Nếu ứng dụng ở node khác cần truy cập, cần dùng private interface hoặc proxy được thiết kế rõ.

### 4.3. IPv6

Một listener chỉ được kiểm tra IPv4 có thể vẫn nhận kết nối IPv6. Kiểm tra địa chỉ IPv6, route, firewall, security group và DNS AAAA. Không giả định policy IPv4 tự động áp dụng cho IPv6.

### 4.4. Bind address không thay thế firewall

Bind address giảm interface nhận kết nối nhưng không thể hiện đầy đủ đường đi mạng. Kết hợp bind policy với firewall, security group, network policy và kiểm tra từ các vùng nguồn hợp lệ.

## 5. Port và protocol exposure

Port là điểm định tuyến kết nối, không phải cơ chế bảo mật. Đổi port mặc định có thể giảm một số kết nối dò quét đơn giản nhưng không ngăn truy cập trái phép nếu listener vẫn mở.

### 5.1. Chỉ mở port cần thiết

- Chỉ cho phép nguồn ứng dụng và dịch vụ đã xác định.
- Không mở listener database tới toàn bộ mạng nội bộ nếu không cần.
- Tách port quản trị khỏi port ứng dụng khi nền tảng hỗ trợ.
- Không để cổng debug hoặc metrics không xác thực tiếp cận từ vùng không tin cậy.
- Xóa firewall rule tạm sau khi hoàn tất migration hoặc troubleshooting.

### 5.2. Không dựa vào port để xác định dịch vụ

Một port có thể được đổi hoặc dùng bởi proxy. Inventory cần xác minh process, protocol và service owner. Dùng dữ liệu cấu hình hoặc công cụ quản trị được phê duyệt để xác nhận.

### 5.3. TCP và Unix domain socket

Một số database hỗ trợ Unix domain socket hoặc named pipe ngoài TCP. Kênh local vẫn cần kiểm soát file permission, group membership và process access. Quyền truy cập socket có thể cho phép đăng nhập database theo cấu hình authentication local.

## 6. Network segmentation và firewall

Database thường chứa dữ liệu quan trọng nên cần nằm trong network zone có kiểm soát. Chỉ workload và người vận hành có lý do nghiệp vụ mới nên kết nối tới listener.

### 6.1. Phân vùng mạng

Một mô hình thường gặp:
- Public zone: frontend hoặc API gateway.
- Application zone: workload nghiệp vụ.
- Data zone: database và cache.
- Management zone: bastion, admin workstation và control tooling.
- Backup/replication zone: luồng sao lưu hoặc đồng bộ được giới hạn.

Mô hình thực tế phụ thuộc kiến trúc, nhưng phải có ranh giới rõ giữa client không tin cậy, workload ứng dụng và data store.

### 6.2. Firewall allowlist

Ưu tiên allowlist nguồn cụ thể thay vì mở rộng dải mạng tùy tiện. Rà soát cả inbound và outbound:
- Inbound tới database listener.
- Outbound từ database tới replica, backup, DNS, KMS hoặc monitoring.
- Traffic giữa database node trong cluster.
- Traffic từ proxy và connection pooler.

### 6.3. Stateful firewall và network ACL

Hiểu rõ khác biệt giữa security group stateful và network ACL stateless theo cloud provider. Khi thay đổi rule, kiểm tra cả chiều request và response, ephemeral port và route.

### 6.4. Egress control

Database server thường không cần kết nối Internet tùy ý. Giới hạn outbound giúp giảm nguy cơ exfiltration, tải công cụ hoặc truy cập dịch vụ metadata ngoài nhu cầu.

### 6.5. Network policy trong Kubernetes

Nếu database chạy trong Kubernetes hoặc client workload chạy trong cluster, NetworkPolicy hoặc cơ chế tương đương có thể giới hạn pod nào được kết nối tới listener. Cần xác minh CNI thực sự enforce policy và rule bao phủ cả ingress lẫn egress.

## 7. Public exposure và database không xác thực

Một database listener có thể bị phơi lộ do:
- Security group cho phép 0.0.0.0/0 hoặc ::/0.
- Database bind wildcard trên host có public IP.
- Kubernetes Service loại LoadBalancer hoặc NodePort không được giới hạn.
- Public IP được gắn vào managed database.
- Proxy hoặc bastion chuyển tiếp port rộng.
- Firewall rule tạm không được xóa.
- DNS công khai trỏ tới endpoint ngoài dự kiến.

### 7.1. Rủi ro

- Dò tìm phiên bản và loại database.
- Thử credential yếu hoặc credential bị tái sử dụng.
- Khai thác lỗi xác thực hoặc lỗ hổng dịch vụ.
- Đọc, sửa, xóa dữ liệu nếu có quyền.
- Tạo session làm cạn connection pool.
- Lạm dụng chức năng quản trị hoặc replication.
- Dùng database làm điểm pivot tới mạng nội bộ.

### 7.2. Không để listener phụ thuộc vào bí mật của hostname

Hostname khó đoán, port không mặc định hoặc IP không được công bố không thay thế network access control và authentication.

### 7.3. Xử lý public exposure

Khi phát hiện listener public ngoài ý muốn:
1. Ghi nhận endpoint, rule, owner, thời gian và nguồn phát hiện.
2. Xác định database, dữ liệu và account liên quan.
3. Bảo toàn audit, connection log và cấu hình.
4. Thu hẹp network access theo quy trình sự cố.
5. Kiểm tra authentication failure, session và query bất thường.
6. Xoay credential nếu có dấu hiệu bị lộ.
7. Kiểm tra replica, backup và downstream copy.
8. Sửa guardrail và kiểm thử lại từ các network zone.

## 8. Authentication cho database listener

TLS bảo vệ kênh truyền nhưng không thay thế xác thực client. Listener cần yêu cầu cơ chế authentication phù hợp với database và threat model.

Các cơ chế thường gặp:
- Password authentication.
- SCRAM hoặc cơ chế challenge-response tương đương.
- Certificate-based authentication.
- Kerberos hoặc integrated authentication.
- IAM/database token ngắn hạn theo provider.
- mTLS kết hợp database identity mapping.
- Unix socket peer authentication cho truy cập local.

### 8.1. Không dùng tài khoản dùng chung

Mỗi ứng dụng hoặc workload nên có database identity riêng. Tách account đọc, ghi, migration, reporting và quản trị. Credential riêng giúp giới hạn quyền và truy vết.

### 8.2. Password policy

Dùng secret ngẫu nhiên, đủ độ dài và duy nhất cho từng dịch vụ. Không lưu password trong source code, image, log hoặc file cấu hình không được bảo vệ. Dùng secret manager và rotation theo policy.

### 8.3. Default và anonymous account

Tắt hoặc thay đổi tài khoản mặc định không cần thiết. Xóa anonymous account nếu database hỗ trợ và không có lý do vận hành được phê duyệt. Không để database chấp nhận kết nối không xác thực chỉ vì listener nằm trong private subnet.

### 8.4. Brute-force và connection abuse

Giám sát authentication failure, account lockout, connection rate và nguồn kết nối. Rate limit hoặc firewall control cần cân bằng với khả năng phục hồi của ứng dụng và connection pool.

### 8.5. Authentication local

Cơ chế peer hoặc trust authentication dựa trên user/process local có thể phù hợp cho một số trường hợp, nhưng cần kiểm tra OS account, group và socket permission. Không mở rộng trust rule cho toàn bộ mạng.

## 9. Database account và authorization

Sau khi listener xác thực client, database engine áp dụng quyền của database principal.

Cần tách:
- Quyền kết nối database.
- Quyền đọc schema/table/view.
- Quyền ghi và thay đổi dữ liệu.
- Quyền tạo schema, function hoặc extension.
- Quyền quản trị user/role.
- Quyền backup, replication và maintenance.

### 9.1. Least privilege

Ứng dụng thông thường không nên dùng tài khoản superuser hoặc database owner. Cấp quyền trên schema/table cần thiết và tách quyền migration khỏi runtime account.

### 9.2. Quyền quản trị

Tài khoản DBA và cloud database administrator nên dùng danh tính cá nhân hoặc privileged access workflow, MFA và audit. Không nhúng credential DBA vào ứng dụng.

### 9.3. Role inheritance

Kiểm tra role membership, group, inherited privilege và quyền được cấp qua role khác. Một account có thể có quyền rộng hơn những gì thể hiện ở grant trực tiếp.

### 9.4. Service account lifecycle

Khi workload bị xóa hoặc thay đổi owner, thu hồi database identity và credential cũ. Định kỳ rà soát account không còn hoạt động.

## 10. TLS và mã hóa kết nối database

Kết nối database có thể mang dữ liệu cá nhân, token, query và kết quả truy vấn. Nếu đi qua mạng không tin cậy, TLS giúp bảo vệ confidentiality và integrity.

### 10.1. Bắt buộc TLS khi phù hợp

Cấu hình database listener và client để yêu cầu TLS trên các đường truyền cần bảo vệ. Không chỉ bật TLS phía server rồi cho client tùy ý kết nối plaintext nếu policy yêu cầu mã hóa bắt buộc.

### 10.2. Certificate verification

Client cần xác minh:
- Certificate chain tới CA tin cậy.
- Hostname/SAN khớp endpoint.
- Thời hạn chứng thư.
- Key usage và mục đích sử dụng.
- Certificate rotation và trust update.

Chế độ chỉ mã hóa nhưng không xác minh hostname hoặc CA có thể không ngăn được kết nối tới server giả.

### 10.3. Client certificate và mTLS

Một số database hỗ trợ xác thực client bằng certificate. Cần ánh xạ certificate identity tới database role hoặc principal và giới hạn quyền. Certificate hợp lệ không tự cấp quyền quản trị.

### 10.4. TLS termination tại proxy

Nếu proxy kết thúc TLS rồi kết nối plaintext tới database, đoạn proxy-to-database không được TLS bảo vệ. Cần đánh giá trust boundary và bật re-encryption khi threat model yêu cầu.

### 10.5. Protocol và cipher

Dùng phiên bản TLS và cipher policy hiện đại được runtime hỗ trợ. Tắt SSL/TLS cũ và thuật toán lỗi thời theo baseline. Kiểm tra compatibility trước rollout.

## 11. DNS, hostname và service discovery

Ứng dụng thường dùng DNS name thay vì IP cố định. DNS giúp failover và service discovery nhưng cũng có thể tạo đường kết nối sai nếu record hoặc resolver bị cấu hình nhầm.

Cần kiểm tra:
- A/AAAA record và TTL.
- CNAME và alias.
- Split-horizon DNS.
- Search domain và resolver nội bộ.
- Endpoint read replica.
- Failover record.
- Private hosted zone.
- DNS record cũ sau khi database bị xóa hoặc di chuyển.

### 11.1. Hostname verification

TLS client cần xác minh hostname thực sự dùng để kết nối. Nếu DNS alias thay đổi, certificate SAN và client configuration phải cập nhật tương ứng.

### 11.2. DNS spoofing và routing

Trong threat model có mạng không tin cậy, đánh giá khả năng giả mạo DNS hoặc chuyển hướng traffic. TLS hostname verification và trust chain đúng giúp phát hiện kết nối tới endpoint giả, nhưng DNS và network vẫn cần được bảo vệ.

### 11.3. Endpoint failover

Failover endpoint có thể trỏ sang region, replica hoặc instance khác. Đảm bảo endpoint thay thế có cùng authentication, TLS, network allowlist và monitoring policy.

## 12. Database proxy và connection pooler

Proxy hoặc pooler có thể quản lý connection, multiplexing, routing và authentication.

Ví dụ:
- PgBouncer cho PostgreSQL.
- ProxySQL cho MySQL.
- Cloud database proxy hoặc managed connection gateway.
- TCP load balancer hoặc service mesh proxy.

### 12.1. Rủi ro proxy

- Proxy listener bị public hoặc bind quá rộng.
- Proxy có credential database dùng chung.
- Backend authentication bị bỏ qua do trust cấu hình sai.
- TLS chỉ được bật client-to-proxy.
- Admin console hoặc metrics port không được bảo vệ.
- Connection pool chia sẻ session state không đúng.
- Proxy log chứa query hoặc credential.

### 12.2. Tách client và backend identity

Khi proxy xác thực client rồi kết nối database bằng một account chung, database có thể không phân biệt được từng người dùng cuối. Cần giữ audit mapping giữa client identity, application identity và backend session.

### 12.3. Bảo vệ admin interface

Chỉ cho phép quản trị proxy từ management network. Không để cổng admin hoặc metrics có thể truy cập từ client application hoặc Internet.

## 13. Listener quản trị và cổng phụ

Database ecosystem có thể mở nhiều listener hoặc endpoint ngoài cổng truy vấn chính:

- Admin console hoặc management API.
- Metrics exporter và health endpoint.
- Replication hoặc cluster communication.
- Backup/restore service.
- Debug, profiling hoặc diagnostic interface.
- Database proxy admin port.
- Cloud control plane endpoint.

Các cổng này có thể tiết lộ thông tin hoặc cho phép thay đổi cấu hình. Mỗi listener cần owner, purpose, authentication và network policy riêng.

### 13.1. Metrics endpoint

Metrics có thể tiết lộ hostname, database name, version, query workload, connection count hoặc tenant label. Giới hạn nguồn scrape và không expose metrics không xác thực ra mạng public.

### 13.2. Health endpoint

Health check nên trả lượng thông tin tối thiểu. Không để endpoint health hiển thị connection string, credential, schema hoặc query lỗi chi tiết.

### 13.3. Debug endpoint

Tắt debug/profiling khi không cần. Nếu phải bật, giới hạn thời gian, nguồn truy cập và audit.

## 14. Replication, clustering và failover listener

Database cluster có thể dùng listener riêng cho replication, consensus, node membership hoặc inter-node traffic.

Rủi ro:
- Replication port mở rộng tới mạng không cần thiết.
- Node mới tham gia cluster không được xác minh đúng.
- Credential replication có quyền quá rộng.
- Traffic nội bộ không được mã hóa.
- Split-brain hoặc failover sai.
- Endpoint replica cho phép ghi ngoài policy.
- Log replication tiết lộ dữ liệu hoặc topology.

### 14.1. Tách luồng

Tách client traffic, management traffic và replication traffic khi kiến trúc hỗ trợ. Dùng firewall rule riêng cho node/member hợp lệ.

### 14.2. Xác thực node

Dùng certificate hoặc cơ chế identity riêng cho cluster member. Không chỉ tin IP vì IP có thể thay đổi hoặc bị tái sử dụng.

### 14.3. Read replica

Read replica thường vẫn chứa dữ liệu nhạy cảm. Áp dụng authentication, TLS, network policy và audit tương đương database nguồn. Không coi replica là bản sao ít quan trọng.

### 14.4. Failover

Khi failover, endpoint mới phải được kiểm tra certificate, policy, DNS, logging và access control. Kiểm thử failover định kỳ trong môi trường được phê duyệt.

## 15. Managed database và private endpoint trên cloud

Managed database giảm trách nhiệm vận hành một số thành phần nhưng không loại bỏ cấu hình network và identity.

Các yếu tố cần kiểm tra:
- Public accessibility flag.
- VPC/VNet/subnet placement.
- Security group và firewall rule.
- Private endpoint hoặc private service connection.
- DNS zone và endpoint hostname.
- Database authentication và IAM integration.
- TLS enforcement.
- Backup, replica và cross-region configuration.
- Admin/control plane permissions.
- Provider maintenance và certificate rotation.

### 15.1. Private endpoint

Private endpoint cho phép client kết nối qua network private của provider hoặc tổ chức. Cần xác minh DNS phân giải đúng private IP và không có đường public thay thế ngoài ý muốn.

### 15.2. Public access exception

Nếu database cần public access cho đối tác, giới hạn source IP hoặc identity, yêu cầu TLS và authentication mạnh, ghi owner, mục đích và thời hạn review. Không mở public chỉ để tránh cấu hình VPN/private connectivity.

### 15.3. Cloud control plane khác data plane

Quyền sửa firewall, bật public access, đổi password hoặc xóa database thuộc control plane. Quyền truy vấn dữ liệu thuộc data plane. Cần audit cả hai.

## 16. Database trong Kubernetes

Database có thể chạy trong Pod, StatefulSet hoặc được truy cập từ workload trong cluster.

Cần xem xét:
- Service type ClusterIP, NodePort hoặc LoadBalancer.
- Service selector và EndpointSlice.
- NetworkPolicy ingress/egress.
- Headless service và DNS record.
- StatefulSet, persistent volume và storage class.
- Secret mount và service account.
- Sidecar proxy hoặc service mesh.
- Node placement và host networking.

### 16.1. Service exposure

Database nội bộ thường không cần NodePort hoặc LoadBalancer public. Ưu tiên ClusterIP hoặc private endpoint khi phù hợp, rồi giới hạn namespace và pod nguồn bằng NetworkPolicy.

### 16.2. StatefulSet và Pod identity

Đảm bảo mỗi database Pod có identity và volume phù hợp. Không chia sẻ credential quản trị giữa ứng dụng và database operator.

### 16.3. Service mesh

Nếu dùng mTLS service mesh, xác minh database client và database endpoint có được hỗ trợ đúng cách. Không mặc định mesh sidecar tự bảo vệ giao thức hoặc authentication của database.

### 16.4. NodePort và hostNetwork

Các cấu hình này có thể mở listener qua node IP hoặc host network. Chỉ sử dụng khi cần và giới hạn nguồn truy cập.

## 17. Một số hệ quản trị và cấu hình listener cần chú ý

Các ví dụ dưới đây là điểm rà soát, không phải hướng dẫn thay đổi trực tiếp production. Tên tham số và semantics có thể khác theo phiên bản.

### 17.1. PostgreSQL

Các điểm cần xem:
- listen_addresses: interface mà server lắng nghe.
- port: port TCP.
- pg_hba.conf: rule xác thực theo database, user, address và method.
- ssl: bật TLS.
- hostssl: rule yêu cầu SSL trong host-based authentication.
- password_encryption: cơ chế lưu verifier password.
- Role membership và quyền replication.

Không dùng rule rộng cho mọi database/user/address nếu không có lý do. Review thứ tự và phạm vi rule trong pg_hba.conf.

### 17.2. MySQL và MariaDB

Các điểm cần xem:
- bind_address: interface lắng nghe.
- port: TCP port.
- require_secure_transport: yêu cầu kết nối bảo mật nếu phiên bản hỗ trợ.
- tls_version: phiên bản TLS được phép.
- Account host pattern: phạm vi host được phép đăng nhập.
- User privilege và plugin authentication.

Không dùng account kiểu user cho mọi host nếu không cần. Phân biệt account local, subnet ứng dụng và account quản trị.

### 17.3. Microsoft SQL Server

Các điểm cần xem:
- TCP/IP protocol và port tĩnh/động.
- SQL Server Browser nếu được sử dụng.
- Windows Authentication hoặc SQL Authentication.
- Force Encryption và certificate configuration.
- Firewall rule cho instance và management.
- SQL Server Agent, DAC và endpoint phụ.

Không mở SQL Browser hoặc cổng quản trị tới mạng rộng nếu không cần.

### 17.4. MongoDB

Các điểm cần xem:
- net.bindIp hoặc cấu hình bind tương ứng.
- net.port.
- security.authorization.
- TLS mode và CA/certificate.
- Replica set authentication và keyfile/x.509.
- Role và database user.
- Monitoring/diagnostic endpoint.

Không chạy MongoDB với authorization tắt trên mạng có thể truy cập từ client không tin cậy.

### 17.5. Redis

Redis thường được dùng như cache hoặc data store nhưng có thể chứa session, token, queue và dữ liệu nhạy cảm.

Các điểm cần xem:
- bind và protected mode.
- Authentication/ACL user.
- TLS listener nếu được hỗ trợ.
- Command permission và dangerous administrative command.
- Replication credential.
- Sentinel/cluster bus và port phụ.
- Network allowlist.

Không expose Redis trực tiếp ra Internet. Giới hạn listener, yêu cầu authentication và TLS phù hợp, đồng thời phân biệt quyền cache thông thường với quyền quản trị.

### 17.6. Oracle Database

Các điểm cần xem:
- Oracle Net Listener và listener.ora.
- Port TCP và endpoint service name.
- TCPS/TLS và wallet/certificate.
- Listener administration.
- Registration của database service.
- Authentication và quyền DBA.
- RAC/cluster interconnect và node communication.

Bảo vệ listener administration và endpoint quản trị tách biệt với client connection.

## 18. Connection pooling và giới hạn kết nối

Một listener có thể bị quá tải bởi quá nhiều connection hoặc session lâu dài. Connection pool giúp tái sử dụng kết nối nhưng có thể tạo điểm tập trung tài nguyên.

Cần kiểm soát:
- Maximum connection per application/service.
- Pool size và queue length.
- Connection timeout và idle timeout.
- Statement timeout và transaction timeout.
- Retry/backoff khi database unavailable.
- Connection leak và session cleanup.
- Fairness giữa tenant hoặc workload.
- Giới hạn admin và monitoring session.

### 18.1. Connection exhaustion

Một client lỗi hoặc bị lạm dụng có thể tạo nhiều connection khiến ứng dụng hợp lệ không kết nối được. Dùng rate control, pool limit và alert theo baseline.

### 18.2. Retry storm

Khi database chậm hoặc failover, nhiều client có thể retry đồng thời. Dùng exponential backoff, jitter, circuit breaker và giới hạn retry để giảm tải dồn.

### 18.3. Session timeout

Đặt idle/session timeout phù hợp với ứng dụng. Không đóng session hợp lệ quá sớm, nhưng tránh để session không hoạt động chiếm tài nguyên vô thời hạn.

## 19. Logging, audit và phát hiện bất thường

Listener và database engine cung cấp nhiều loại telemetry:

- Connection accept/reject.
- Authentication success/failure.
- Client address và database user.
- TLS version hoặc certificate identity nếu có.
- Connection count, duration và idle session.
- Query audit theo policy.
- Privilege change và account lifecycle.
- Configuration change.
- Listener start/stop hoặc port change.
- Replication, failover và cluster event.

### 19.1. Tín hiệu cần theo dõi

- Listener bắt đầu bind trên interface mới.
- Public firewall rule hoặc security group thay đổi.
- Authentication failure tăng từ một nguồn.
- Một account kết nối từ subnet hoặc workload lạ.
- Connection count tăng bất thường.
- Admin account đăng nhập ngoài lịch.
- TLS bị hạ cấp hoặc client bỏ xác minh certificate.
- Replica hoặc cluster member mới xuất hiện.
- Audit logging bị tắt.
- Database proxy mở thêm port hoặc đổi backend.

### 19.2. Bảo vệ log

Không ghi password, token hoặc connection string đầy đủ. Query log có thể chứa dữ liệu cá nhân hoặc bí mật nghiệp vụ; cần masking, access control và retention.

### 19.3. Đồng bộ thời gian

Đồng bộ clock giữa app, proxy, database và network device để correlation event chính xác. Ghi timestamp theo chuẩn nhất quán và giữ timezone rõ ràng.

## 20. Quản lý cấu hình và thay đổi listener

Thay đổi bind address, port, firewall, certificate hoặc authentication có thể làm thay đổi attack surface và gây gián đoạn.

Quy trình thay đổi nên có:
- Request và lý do nghiệp vụ.
- Owner và người phê duyệt.
- Listener/endpoint bị ảnh hưởng.
- Source CIDR và service identity.
- TLS/authentication requirement.
- Impact tới client, replica và monitoring.
- Rollback plan.
- Validation sau triển khai.
- Expiry của exception hoặc firewall rule tạm.

Dùng configuration management hoặc infrastructure as code khi phù hợp. Review drift giữa cấu hình mong muốn và cấu hình đang chạy.

## 21. Ứng phó khi database listener bị phơi lộ hoặc xâm nhập

### Bước 1: Xác nhận endpoint

Ghi database, hostname/IP, port, protocol, owner, cloud account, network path và thời gian phát hiện.

### Bước 2: Bảo toàn bằng chứng

Thu thập firewall/security group, listener config, authentication log, connection log, database audit, proxy log và change history. Bảo vệ dữ liệu bằng chứng khỏi sửa/xóa.

### Bước 3: Containment

Theo incident commander:
- Thu hẹp network access hoặc tạm đóng listener bị phơi lộ.
- Chặn source không được phép.
- Thu hồi session và credential có nguy cơ bị lộ.
- Hạn chế quyền quản trị hoặc proxy.
- Cô lập replica hoặc endpoint phụ nếu liên quan.
- Không xóa log hoặc database trước khi đánh giá tác động.

### Bước 4: Đánh giá truy cập

Xác định principal, source IP, session, database, object và query có thể bị ảnh hưởng. Kiểm tra dữ liệu đọc/ghi/xóa, privilege escalation và dấu hiệu exfiltration.

### Bước 5: Khắc phục

- Sửa bind address và firewall rule.
- Bật authentication và TLS policy.
- Thu hẹp database role và service account.
- Xoay credential/certificate.
- Cập nhật proxy, DNS và endpoint failover.
- Bật logging/alert còn thiếu.
- Vá database engine hoặc proxy nếu cần.

### Bước 6: Phục hồi

Kiểm tra kết nối của workload hợp lệ, replication, backup và failover. Xác nhận listener chỉ nhận nguồn được phê duyệt.

### Bước 7: Rút kinh nghiệm

Cập nhật inventory, network diagram, owner, baseline và quy trình review firewall. Thêm kiểm tra tự động để phát hiện listener public hoặc bind drift.

## 22. Quy trình kiểm thử database listener có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi hostname/IP, port, database, environment, source network, principal test, thời gian và thao tác được phép. Không dò quét hoặc thử đăng nhập trên database ngoài phạm vi.

### Bước 2: Thu thập cấu hình

Lấy listener config, bind address, port, firewall/security group, DNS, proxy, authentication và TLS policy. Ưu tiên quyền read-only.

### Bước 3: Kiểm tra socket trên host

Xác minh process sở hữu listener, địa chỉ bind và port. So sánh với inventory và cấu hình mong muốn.

### Bước 4: Kiểm tra đường mạng

Từ các source network được phê duyệt, xác minh:
- Workload hợp lệ kết nối được.
- Network không được phép không tiếp cận listener.
- IPv4 và IPv6 tuân theo policy.
- Public path không tồn tại ngoài exception.

### Bước 5: Kiểm tra authentication

Dùng account test riêng để xác minh kết nối hợp lệ và account không được phép bị từ chối. Không thử password mặc định hoặc credential của người khác.

### Bước 6: Kiểm tra TLS

Xác minh client yêu cầu TLS, certificate chain và hostname đúng, client không chấp nhận certificate không tin cậy. Kiểm tra cả đường client-to-proxy và proxy-to-database.

### Bước 7: Kiểm tra quyền database

Dùng account test để xác nhận chỉ có thể truy cập database/schema/table được cấp. Không thực hiện thao tác phá hủy hoặc thay đổi dữ liệu production.

### Bước 8: Kiểm tra listener phụ

Rà soát admin, metrics, replication, cluster, backup và debug endpoint. Xác minh owner, authentication và network scope.

### Bước 9: Kiểm tra monitoring

Tạo kết nối test và một lần xác thực thất bại được phê duyệt để xác minh log/alert. Không tạo lượng lớn lỗi đăng nhập hoặc connection flood.

### Bước 10: Ghi bằng chứng

Ghi listener ID, source zone, thời điểm, principal test, TLS result, status và owner. Che credential, connection string và dữ liệu nhạy cảm.

## 23. Ví dụ lệnh kiểm tra read-only

Các lệnh sau minh họa việc kiểm tra listener và cấu hình trong môi trường được phê duyệt. Chúng không thay thế đánh giá policy hoặc authorization.

Trên Linux, xem TCP listener và process:

~~~bash
ss -lntp
~~~

Lọc port PostgreSQL thường gặp:

~~~bash
ss -lntp | grep ':5432'
~~~

Trên Windows PowerShell, xem TCP listener:

~~~powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Xác định process theo PID trên Windows:

~~~powershell
Get-Process -Id 1234
~~~

Kiểm tra PostgreSQL readiness từ client được phép:

~~~bash
pg_isready -h db.internal.example -p 5432
~~~

Kiểm tra kết nối MySQL bằng client với account test:

~~~bash
mysqladmin --host=db.internal.example --port=3306 --user=healthcheck --connect-timeout=3 ping
~~~

Xem Kubernetes Service trong namespace được phép kiểm tra:

~~~bash
kubectl get services,endpoints,endpointslices -n application-namespace
~~~

Các lệnh cần quyền phù hợp và output có thể tiết lộ địa chỉ, process hoặc topology. Che dữ liệu nhạy cảm trước khi lưu báo cáo. Không dùng lệnh này để dò quét phạm vi ngoài phê duyệt.

## 24. Ví dụ thực tế: ứng dụng kết nối PostgreSQL private endpoint

Một ứng dụng web chạy trong application subnet và truy cập PostgreSQL managed database qua private endpoint. DBA kết nối qua VPN và bastion. Database có read replica phục vụ reporting.

Quy trình đánh giá:

1. **Lập bản đồ:** xác định app subnet, private DNS, private endpoint, database primary, replica, bastion và firewall.
2. **Listener:** xác minh database không có public accessibility ngoài exception; listener chỉ nhận nguồn application, bastion và replication cần thiết.
3. **DNS:** xác nhận hostname phân giải tới private address từ workload và không có record cũ.
4. **Authentication:** app dùng database role riêng; DBA dùng danh tính cá nhân và MFA qua đường quản trị.
5. **TLS:** client xác minh CA và hostname; replica và proxy cũng dùng policy tương đương.
6. **Authorization:** app role chỉ có quyền trên schema cần thiết; reporting role chỉ đọc dữ liệu được cấp.
7. **Network:** firewall tách app, management và replication traffic.
8. **Monitoring:** ghi connection, authentication failure, admin activity và listener configuration change.
9. **Failover:** kiểm thử endpoint mới vẫn dùng private DNS, certificate và policy đúng.
10. **Evidence:** ghi listener inventory, source allowlist, certificate fingerprint và kết quả kết nối test.

Kết quả mong muốn là database chỉ nhận kết nối từ workload và người vận hành hợp lệ, mọi session được xác thực, traffic được bảo vệ và endpoint failover duy trì cùng baseline.

## 25. Mẫu inventory cho database listener

Ví dụ metadata minh họa:

~~~yaml
listener_id: CUSTOMER-DB-PRIMARY-01
database:
  engine: postgresql
  instance: customer-primary
  environment: production
network:
  hostname: db.internal.example
  port: 5432
  protocol: tcp
  bind_address: private_interface
  exposure: private_endpoint
  allowed_sources:
    - application-subnet
    - approved-bastion
    - replication-subnet
authentication:
  method: individual_service_roles
  default_accounts_reviewed: true
  least_privilege: enforced
tls:
  required: true
  hostname_verification: required
  trusted_ca: approved-database-ca
  client_certificate: as_required
purpose:
  application: enabled
  administration: bastion_only
  replication: restricted
monitoring:
  connection_events: enabled
  authentication_failures: enabled
  configuration_changes: enabled
  listener_drift: monitored
owner: data-platform
review_date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Inventory thật phải phản ánh cấu hình, principal, network path và policy đã được owner xác nhận.

## 26. Những sai lầm thường gặp

**Cho rằng private subnet là đủ:** workload bị xâm nhập hoặc rule nội bộ quá rộng vẫn có thể truy cập database.

**Bind wildcard mà không review:** listener có thể nhận kết nối qua interface ngoài dự kiến.

**Chỉ kiểm tra IPv4:** IPv6 có thể tạo đường truy cập chưa được bảo vệ.

**Đổi port để thay authorization:** port không phải cơ chế xác thực hoặc kiểm soát quyền.

**Mở database cho toàn bộ VPC:** allowlist cần dựa trên workload và source thực tế.

**Dùng tài khoản superuser trong ứng dụng:** làm tăng tác động khi credential bị lộ.

**Tắt TLS vì traffic nội bộ:** mạng nội bộ vẫn có thể bị nghe lén hoặc chuyển hướng.

**Chỉ mã hóa mà không verify certificate:** client có thể kết nối tới server giả.

**Tin proxy mà bỏ qua backend hop:** đoạn proxy-to-database có thể không được mã hóa hoặc xác thực.

**Quên listener phụ:** admin, metrics, replication và debug port có thể mở đường quản trị.

**Không kiểm tra DNS failover:** endpoint thay thế có thể thiếu certificate, firewall hoặc logging.

**Bật public access tạm rồi quên:** exception cần owner, expiry và giám sát.

**Chỉ bật control-plane audit:** không đủ để biết ai đã kết nối hoặc đọc dữ liệu.

**Cho rằng read replica ít nhạy cảm:** replica thường chứa dữ liệu tương tự primary và cần bảo vệ tương đương.

## 27. Checklist rà soát database listener

- [ ] Đã kiểm kê listener chính, replica, admin, metrics, replication và proxy.
- [ ] Mỗi listener có hostname/IP, port, protocol, owner và purpose.
- [ ] Bind address chỉ gồm interface cần thiết.
- [ ] IPv4 và IPv6 được kiểm tra riêng.
- [ ] Public exposure được chặn hoặc có exception được phê duyệt.
- [ ] Firewall/security group dùng allowlist nguồn cụ thể.
- [ ] App, management, replication và backup traffic được phân tách.
- [ ] DNS, CNAME, private zone và failover endpoint được rà soát.
- [ ] Authentication bắt buộc và account mặc định được xử lý.
- [ ] Workload dùng database identity riêng và least privilege.
- [ ] Không dùng superuser trong ứng dụng thông thường.
- [ ] TLS được yêu cầu theo policy.
- [ ] Client xác minh certificate chain và hostname.
- [ ] Proxy-to-database hop được bảo vệ.
- [ ] Admin và metrics listener có authentication và network scope riêng.
- [ ] Replication node và credential được xác minh.
- [ ] Connection pool, rate và timeout có giới hạn.
- [ ] Managed database public access và private endpoint được kiểm tra.
- [ ] Kubernetes Service và NetworkPolicy không expose listener ngoài ý muốn.
- [ ] Connection, authentication và configuration event được ghi nhận.
- [ ] Log không chứa password, token hoặc connection string đầy đủ.
- [ ] Có cảnh báo cho listener mới, bind drift và public rule change.
- [ ] Có quy trình ứng phó khi listener bị phơi lộ.
- [ ] Kiểm thử từ nguồn hợp lệ và không hợp lệ đã được ghi bằng chứng.
- [ ] Owner, exception expiry và lịch review được cập nhật.

## 28. Kết luận

Database listener là điểm tiếp nhận kết nối tới data store và có ảnh hưởng trực tiếp tới khả năng bảo vệ dữ liệu. Attack surface gồm bind address, port, IPv4/IPv6, DNS, firewall, private endpoint, proxy, authentication, TLS, database role, listener quản trị, replication và monitoring.

Thiết kế an toàn cần chỉ mở listener cho workload và người vận hành có nhu cầu, dùng allowlist và segmentation rõ ràng, yêu cầu authentication, xác minh TLS ở cả client và các hop trung gian, đồng thời tách quyền ứng dụng khỏi quyền quản trị. Inventory và giám sát cần bao phủ cả listener phụ, endpoint failover và data-plane connection event. Kiểm thử từ nhiều network zone bằng principal riêng giúp xác nhận đường truy cập thực tế khớp với policy.

## Thuật ngữ cần nhớ

- **Database listener:** thành phần lắng nghe kết nối tới database.
- **Bind address:** địa chỉ/interface mà process lắng nghe.
- **Wildcard bind:** cấu hình lắng nghe trên mọi interface phù hợp.
- **Network segmentation:** phân chia mạng thành vùng có quyền truy cập khác nhau.
- **Private endpoint:** endpoint truy cập dịch vụ qua network private.
- **Database proxy:** thành phần trung gian nhận và chuyển tiếp kết nối database.
- **Connection pooler:** thành phần quản lý và tái sử dụng database connection.
- **mTLS:** mutual TLS, cơ chế xác thực hai chiều bằng certificate.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.
- **Replication listener:** listener phục vụ đồng bộ dữ liệu giữa database node.
- **Failover endpoint:** endpoint dùng khi chuyển dịch vụ sang instance/region dự phòng.
- **Data plane:** mặt phẳng thực hiện kết nối và truy vấn dữ liệu.
- **Control plane:** mặt phẳng quản lý cấu hình, quyền và tài nguyên.
- **Connection exhaustion:** tình trạng cạn số lượng connection khả dụng.
- **NetworkPolicy:** policy Kubernetes giới hạn traffic tới/từ Pod.

