# Replication endpoint

Replication endpoint là điểm kết nối mà một hệ thống dữ liệu sử dụng để gửi, nhận hoặc đồng bộ dữ liệu giữa các node, vùng triển khai hay nền tảng lưu trữ. Endpoint có thể là địa chỉ của primary, replica, standby, subscriber, change data capture (CDC) connector, log shipping receiver hoặc dịch vụ trung gian như message broker. Tùy công nghệ, luồng replication có thể do nguồn chủ động đẩy dữ liệu, đích chủ động kết nối để đọc log, hoặc đi qua một kênh quản lý riêng.

Replication giúp tăng khả năng sẵn sàng, mở rộng tải đọc, phục hồi sau thảm họa, phân phối dữ liệu gần người dùng và tích hợp hệ thống. Tuy nhiên, replication endpoint thường mang quyền đọc hoặc truyền một lượng lớn dữ liệu, đôi khi gần như toàn bộ dữ liệu của database. Nếu endpoint bị công khai, xác thực yếu, quyền replication quá rộng hoặc topology bị thay đổi trái phép, attacker có thể lấy dữ liệu, làm sai lệch bản sao, gây mất đồng bộ hoặc phá vỡ khả năng failover.

Trong quản lý data store attack surface, cần xem replication endpoint là một kênh dữ liệu đặc quyền. Kiểm kê không chỉ địa chỉ và port mà còn phải xác định nguồn và đích, danh tính workload, dữ liệu được sao chép, hướng truyền, quyền được cấp, mã hóa, network path, vị trí địa lý, chính sách retention và quy trình chuyển đổi vai trò. Một replica có thể ở mạng riêng nhưng vẫn là bản sao chứa dữ liệu nhạy cảm; một connector CDC có thể đọc log vượt quá nhu cầu nếu quyền và publication không được giới hạn.

Bài học này hướng dẫn cách phân loại replication topology, bảo vệ endpoint và identity, giới hạn network exposure, quản lý secret và certificate, kiểm soát CDC/log shipping, xử lý lag và failover, bảo vệ dữ liệu bản sao, theo dõi thay đổi và kiểm thử replication trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò và rủi ro của replication endpoint trong data store attack surface.
- Phân biệt primary-replica, synchronous/asynchronous replication, log shipping và CDC.
- Lập inventory endpoint, topology, port, source, destination và data scope.
- Thiết kế replication identity có quyền tối thiểu và vòng đời credential rõ ràng.
- Bảo vệ replication traffic bằng private networking, TLS và mTLS khi phù hợp.
- Giới hạn nguồn kết nối, egress và quyền quản trị replication topology.
- Kiểm soát replication slot, log retention, offset và schema evolution.
- Đánh giá replication lag, RPO/RTO, failover và nguy cơ split brain.
- Bảo vệ replica, broker, backup và dữ liệu xuyên vùng/đám mây.
- Thiết kế logging, alerting, reconciliation và kiểm thử có phạm vi.

## 1. Replication endpoint trong kiến trúc dữ liệu

Replication là quá trình duy trì một hoặc nhiều bản sao dữ liệu từ nguồn tới đích. Endpoint là một đầu kết nối của kênh này. Một hệ thống có thể có nhiều endpoint cho các mục đích khác nhau: đồng bộ standby, replica phục vụ truy vấn, disaster recovery, CDC pipeline, data warehouse hoặc sao chép xuyên vùng.

Luồng tham chiếu:

~~~mermaid
flowchart LR
    A[Primary data store] -->|WAL / binlog / change stream| R[Replication endpoint]
    R -->|TLS protected channel| B[Replica / standby]
    R --> C[CDC connector]
    C --> D[Message broker]
    D --> E[Analytics / downstream store]
    M[Control plane and topology config] --> A
    M --> B
    M --> C
    O[Logs, metrics and audit] <-->|Status and events| R
~~~

Trong thực tế, replication endpoint có thể nằm ở primary hoặc replica tùy giao thức. Ví dụ, replica có thể kết nối tới primary để kéo log; primary có thể gửi log tới receiver; CDC connector có thể kết nối tới database để đọc change stream rồi publish sang broker. Vì vậy, không suy luận hướng traffic chỉ từ tên node hoặc port.

### 1.1. Các câu hỏi cần trả lời

- Node hoặc service nào là nguồn dữ liệu có thẩm quyền?
- Endpoint nào lắng nghe, endpoint nào chủ động kết nối?
- Dữ liệu nào được sao chép: toàn database, schema, table, topic hay log segment?
- Kênh replication có một chiều hay hai chiều?
- Ai sở hữu identity dùng để kết nối?
- Replica có quyền ghi ngược về primary không?
- Traffic đi qua mạng, account, region hoặc provider nào?
- Dữ liệu trên đích được mã hóa và kiểm soát quyền như thế nào?
- Ai có thể thay đổi topology, endpoint, filter hoặc publication?
- Điều gì xảy ra khi endpoint mất kết nối, lag tăng hoặc failover?

### 1.2. Replication endpoint là kênh đặc quyền

Replication identity thường được cấp quyền đọc transaction log, change stream hoặc dữ liệu cần đồng bộ. Quyền này có thể rộng hơn một tài khoản ứng dụng thông thường. Nếu credential bị lộ, attacker có thể đọc dữ liệu với tốc độ lớn, tạo bản sao ngoài kiểm soát hoặc gây áp lực tài nguyên lên nguồn.

Do đó, replication endpoint cần được quản lý tương tự một data export interface có quyền cao: có owner, scope, network boundary, authentication, encryption, audit và quy trình thu hồi riêng.

## 2. Các mô hình replication

Hiểu đúng mô hình replication giúp xác định endpoint, quyền và failure behavior.

| Mô hình | Cách hoạt động | Điểm cần bảo vệ |
|---|---|---|
| Primary-replica | Một node nhận ghi; replica nhận thay đổi từ primary | Replication identity, log stream và promotion |
| Synchronous | Primary chờ xác nhận từ một hoặc nhiều replica theo policy | Availability, quorum và timeout |
| Asynchronous | Primary xác nhận ghi trước khi replica nhận đủ dữ liệu | Replication lag và data loss khi failover |
| Semi-synchronous | Primary chờ xác nhận ở mức trung gian | Semantics acknowledgment và timeout |
| Log shipping | Gửi transaction log hoặc WAL segment tới nơi nhận | Integrity, retention và replay |
| CDC | Đọc thay đổi từ log hoặc change stream rồi phát sự kiện | Offset, filter, schema và downstream identity |
| Multi-primary | Nhiều node có thể nhận ghi và đồng bộ hai chiều | Conflict resolution, loop và split brain |
| Cross-region replication | Sao chép giữa các vùng địa lý hoặc cloud region | Data residency, key management và network trust |

Không có mô hình nào tự động bảo đảm tính nhất quán, an toàn hoặc không mất dữ liệu. Cần xác định semantics cụ thể của engine, version và managed service.

### 2.1. Primary và replica

Primary thường là nơi nhận ghi chính. Replica có thể phục vụ đọc, dự phòng hoặc làm nguồn cho downstream pipeline. Replica có thể read-only theo cấu hình, nhưng không nên dựa vào giả định đó để bảo vệ dữ liệu: quyền quản trị hoặc cấu hình replication có thể thay đổi vai trò.

Cần ghi rõ:

- Primary hiện tại và cơ chế xác định primary.
- Replica nào được phép nhận log từ nguồn.
- Replica nào được phép phục vụ truy vấn ứng dụng.
- Replica có được promotion thành primary không.
- Ai được phép thực hiện promotion hoặc reparent.
- Khi primary thay đổi, endpoint và credential được cập nhật thế nào.

### 2.2. Synchronous và asynchronous

Synchronous replication có thể giảm nguy cơ mất dữ liệu đã xác nhận, nhưng phụ thuộc vào replica và quorum. Cấu hình chờ sai có thể làm giảm availability hoặc khiến ứng dụng ghi bị treo khi mạng chậm.

Asynchronous replication cải thiện khả năng phản hồi của primary nhưng replica có thể bị trễ. Nếu failover sang replica chưa nhận đủ log, các giao dịch gần nhất có thể bị mất theo RPO. Không quảng bá replica asynchronous như bản sao zero-loss nếu chưa có bằng chứng và semantics phù hợp.

### 2.3. Multi-primary và bidirectional

Multi-primary cho phép nhiều node nhận ghi, sau đó giải quyết xung đột. Mô hình này tăng tính linh hoạt nhưng phức tạp hơn về identity, conflict resolution, ordering và topology.

Rủi ro gồm:

- Replication loop gửi cùng thay đổi qua nhiều đường.
- Conflict resolution ghi đè dữ liệu hợp lệ.
- Hai node cùng được xem là primary sau phân vùng mạng.
- Transaction order khác nhau giữa các node.
- Quyền ghi replica vượt quá yêu cầu.
- Failover hoặc rejoin tạo duplicate event.

Chỉ dùng bidirectional replication khi ứng dụng có quy tắc conflict và fencing rõ ràng, được kiểm thử với network partition và recovery.

## 3. Inventory replication endpoint

Một inventory đầy đủ phải mô tả cả cấu hình logical và đường kết nối vật lý.

Các trường nên ghi nhận:

| Nhóm | Trường cần kiểm kê |
|---|---|
| Asset | Database/cluster ID, environment, owner, criticality |
| Topology | Primary, replica, standby, subscriber, broker, connector |
| Endpoint | DNS name, IP, port, protocol, listener và direction |
| Data scope | Database, schema, table, publication, topic, log range |
| Identity | Replication user, service account, workload identity |
| Authentication | Password, certificate, IAM token, client certificate |
| Authorization | Replication privilege, read scope, filter và publication |
| Network | VPC/VNet, subnet, firewall, security group, private link |
| Encryption | TLS version, certificate authority, at-rest key |
| Lifecycle | Lag threshold, retention, slot, offset, failover role |
| Compliance | Region, residency, classification, retention |
| Operations | Owner, change process, audit destination, last review |

Không ghi password, token hoặc private key vào inventory. Chỉ lưu secret reference, key identifier, certificate fingerprint hoặc metadata cần thiết để đối chiếu.

### 3.1. Phát hiện replication ngoài inventory

Replication có thể được cấu hình trực tiếp trong database, thông qua cloud console, operator, connector hoặc pipeline. Không chỉ dựa vào manifest ứng dụng.

Đối chiếu các nguồn có thẩm quyền:

- Database replication configuration và catalog.
- Replica/standby status.
- Replication slots, subscriptions và publications.
- CDC connector và broker configuration.
- Cloud managed database replication settings.
- DNS, private endpoint và firewall rules.
- IAM roles và service accounts.
- IaC repository và deployment history.
- Audit logs, network flow logs và database connection logs.

Replication không có owner hoặc không còn mục đích nghiệp vụ cần được điều tra trước khi tắt. Một endpoint cũ có thể vẫn là đường DR hoặc phục vụ một downstream job ít chạy.

## 4. Network exposure và trust boundary

Replication endpoint nên nằm trên network path được thiết kế riêng cho data movement. Nếu có thể, dùng private subnet, private endpoint, VPC/VNet peering được giới hạn, VPN hoặc dedicated connectivity. Không mở database replication port ra Internet chỉ để đơn giản hóa kết nối.

### 4.1. Ingress và egress

Xác định bên nào lắng nghe và bên nào khởi tạo kết nối. Nếu replica kéo log từ primary, firewall cần cho phép replica identity kết nối tới primary port. Nếu primary đẩy log tới receiver, cần kiểm soát chiều ngược lại.

Nguyên tắc:

- Allowlist source cụ thể, không dùng `0.0.0.0/0` hoặc dải rộng không có lý do.
- Chỉ mở protocol và port replication cần thiết.
- Giới hạn egress từ database/connector tới đích được phê duyệt.
- Tách replication traffic khỏi public application listener khi kiến trúc hỗ trợ.
- Rà soát route table, peering, transit gateway và shared network.
- Xác minh firewall stateful/stateless và return path.
- Kiểm soát DNS và thay đổi endpoint.
- Không dựa vào private IP như bằng chứng xác thực.

### 4.2. Segmentation

Có thể tách vùng mạng theo vai trò:

- Database primary.
- Database replica/standby.
- CDC connector.
- Message broker.
- Analytics/data warehouse.
- Management plane.
- Backup và disaster recovery.

Chỉ mở luồng giữa các vùng khi có dependency cụ thể. Ví dụ, analytics consumer có thể đọc topic CDC từ broker thay vì truy cập trực tiếp database production. Tách vùng giúp giới hạn tác động nếu connector hoặc downstream bị xâm nhập.

### 4.3. Private endpoint không thay authentication

Private connectivity chỉ giảm khả năng tiếp cận từ bên ngoài. Một workload đã vào VPC/VNet vẫn có thể bị compromise. Replication endpoint cần xác thực riêng, authorization theo identity và mã hóa traffic theo threat model.

## 5. Replication identity và quyền tối thiểu

Replication user/service identity là tài khoản có quyền truy cập vào kênh dữ liệu. Không dùng tài khoản database administrator, owner của schema hoặc tài khoản ứng dụng dùng chung cho replication.

### 5.1. Tách identity theo mục đích

Tạo identity riêng cho:

- Database primary-replica replication.
- CDC connector.
- Log shipping receiver.
- Cross-region standby.
- Backup/restore pipeline.
- Monitoring và health checks.

Tách theo environment, cluster hoặc tenant khi cần để một credential bị lộ không ảnh hưởng toàn bộ data estate.

### 5.2. Giới hạn quyền

Chỉ cấp quyền cần để đọc log hoặc dữ liệu thuộc scope. Tùy engine, quyền có thể là replication privilege, quyền đọc publication/change stream, quyền truy cập schema/table hoặc quyền dùng replication slot.

Không cấp mặc định:

- Superuser hoặc database administrator.
- CREATE/DROP database.
- DDL trên schema không liên quan.
- Quyền ghi business table nếu connector chỉ cần đọc.
- Quyền quản lý user/role.
- Quyền tạo replication trên mọi database nếu chỉ cần một nguồn.
- Quyền thay đổi cấu hình server hoặc extension.

Với CDC, filter ở connector không nhất thiết là security boundary. Nếu identity có thể đọc toàn bộ transaction log, việc chỉ chọn vài table ở downstream không ngăn connector hoặc credential bị lạm dụng để lấy dữ liệu rộng hơn. Hạn chế quyền ở source khi engine hỗ trợ và xác minh bằng test.

### 5.3. Ví dụ vai trò PostgreSQL

Một ví dụ minh họa về role riêng cho streaming replication:

~~~sql
CREATE ROLE replication_agent
  WITH LOGIN REPLICATION
  PASSWORD '<managed-secret>';
~~~

Ví dụ chỉ minh họa loại quyền; không dùng password literal trong script production. Secret cần được cấp từ secret manager hoặc cơ chế credential được quản lý, có rotation và audit. Cần kết hợp `pg_hba.conf`/host-based access policy, TLS, source allowlist và giới hạn quyền theo database/version. Không cấp role này cho người dùng ứng dụng.

Cấu hình truy cập cần chỉ rõ source network và yêu cầu TLS theo phiên bản PostgreSQL. Kiểm tra behavior thực tế của server, client và managed service; không sao chép một dòng cấu hình mà không xác minh.

## 6. Authentication, TLS và mTLS

Replication thường truyền dữ liệu nhạy cảm với khối lượng lớn. Kênh kết nối cần xác minh cả server lẫn client theo mô hình tin cậy.

### 6.1. TLS

TLS bảo vệ confidentiality và integrity khi dữ liệu truyền qua network. Cần:

- Bật TLS cho replication connection.
- Xác minh certificate chain và hostname của server.
- Dùng CA được quản lý và có quy trình rotation.
- Không tắt certificate validation để khắc phục lỗi kết nối.
- Đặt protocol/cipher theo baseline được phê duyệt.
- Theo dõi certificate expiry và handshake failure.
- Xác định TLS termination point và hop nào còn plaintext.

Chỉ bật encryption mà không xác minh certificate có thể khiến client kết nối tới server giả mạo. Với replication, hậu quả có thể là dữ liệu bị thu thập hoặc luồng đồng bộ bị chuyển hướng.

### 6.2. Mutual TLS

mTLS xác thực client certificate ở tầng kết nối. Nó hữu ích cho database replication, CDC connector hoặc workload-to-workload traffic khi nền tảng hỗ trợ.

Cần quản lý:

- CA/trust bundle.
- Subject/SAN mapping tới workload identity.
- Certificate issuance và renewal.
- Rotation có overlap để tránh downtime.
- Revocation hoặc xử lý certificate compromise.
- Authorization sau khi client được xác thực.
- Audit thay đổi trust store và certificate policy.

mTLS không thay thế quyền database. Một certificate hợp lệ vẫn cần được ánh xạ tới identity có quyền đúng scope.

### 6.3. Managed service authentication

Managed database có thể hỗ trợ IAM database authentication, token ngắn hạn hoặc private service integration. Cần xác minh quyền token chỉ cho đúng database/user/action và thời hạn đủ ngắn. Không để connector giữ access key dài hạn khi có thể dùng workload identity hoặc credential rotation tự động.

## 7. Secret và credential lifecycle

Replication credential có thể được lưu trong database configuration, connector configuration, Kubernetes Secret, cloud secret manager hoặc service deployment. Cần hạn chế ai có thể đọc và nơi credential xuất hiện.

Nguyên tắc:

- Dùng secret manager hoặc workload identity theo khả năng nền tảng.
- Mỗi replication channel có credential riêng.
- Không hardcode credential trong source code, Docker image, Helm values hoặc CI log.
- Hạn chế quyền đọc secret theo service account.
- Mask credential trong log, error message và configuration export.
- Rotate định kỳ và khi có dấu hiệu compromise.
- Hỗ trợ overlap giữa credential cũ/mới để tránh mất đồng bộ.
- Thu hồi credential và xác minh kết nối cũ bị chấm dứt.
- Audit secret read, update và access policy.

Rotation cần được thực hiện theo thứ tự phù hợp với engine: cấp credential mới, cập nhật consumer/source, xác minh replication ổn định, rồi thu hồi credential cũ. Không thu hồi ngay khi chưa biết có replica hoặc connector nào còn sử dụng.

## 8. Replication scope và data filtering

Replication có thể sao chép toàn bộ database, một tập schema/table, một publication, một transaction log hoặc các event đã lọc. Scope càng rộng, tác động khi endpoint bị lạm dụng càng lớn.

### 8.1. Giới hạn data scope

- Chỉ sao chép database/schema/table cần thiết.
- Loại bỏ cột secret hoặc dữ liệu cá nhân không cần cho downstream.
- Tách CDC publication theo mục đích và consumer.
- Không sao chép bảng quản trị hoặc credential store nếu không cần.
- Xác định cách xử lý DDL và schema changes.
- Rà soát filter sau khi thêm table hoặc column mới.
- Xác minh quyền source phù hợp với data scope.

Filter downstream có thể không đủ nếu replication identity vẫn có quyền đọc rộng. Hãy áp dụng least privilege ở source, connector và broker.

### 8.2. Data classification

Replica là một bản sao dữ liệu và phải kế thừa classification phù hợp với dữ liệu nguồn. Một replica được đặt trong analytics hoặc DR không trở thành dữ liệu công khai. Áp dụng retention, encryption, access control và audit tương ứng.

### 8.3. Masking và tokenization

Nếu downstream chỉ cần phân tích, cân nhắc masking, pseudonymization hoặc tokenization trước khi dữ liệu rời vùng nhạy cảm. Xác định nơi transformation diễn ra và ai có thể truy cập dữ liệu trước/sau biến đổi. Masking ở dashboard không bảo vệ bản dữ liệu thô được lưu trong broker hoặc warehouse.

## 9. Replication slots, log retention và tài nguyên

Một số engine giữ transaction log cho tới khi replica hoặc consumer xác nhận đã đọc. PostgreSQL replication slot có thể giữ WAL; CDC connector có thể duy trì offset hoặc checkpoint; MySQL binlog retention có thể cần đủ dài cho consumer bị gián đoạn.

Nếu consumer dừng hoặc offset không tiến triển, log có thể tích tụ và chiếm dung lượng. Điều này có thể làm đầy disk của primary, gây ảnh hưởng toàn bộ database.

Cần:

- Inventory replication slot, subscription và consumer offset.
- Gắn owner và mục đích cho từng slot/consumer.
- Theo dõi retained log bytes và age.
- Đặt retention/quota theo RPO, outage window và capacity.
- Cảnh báo slot inactive hoặc consumer lag tăng.
- Có quy trình xử lý slot orphan và consumer không còn owner.
- Không xóa slot hoặc log đang được consumer hợp lệ sử dụng.
- Kiểm tra disk capacity và behavior khi retention limit đạt ngưỡng.

Không dùng việc xóa slot như thao tác cleanup tùy tiện. Có thể làm replica/consumer không thể tiếp tục từ vị trí cũ và phải reinitialize hoặc mất khả năng đồng bộ.

## 10. CDC connector và message broker

CDC connector đọc thay đổi từ database log hoặc change stream rồi gửi tới broker, data lake hoặc warehouse. Connector là workload có quyền đọc dữ liệu và thường có credential tới cả source lẫn destination.

### 10.1. Connector identity

Dùng identity riêng cho mỗi connector, giới hạn source database và publication. Destination credential chỉ cho phép publish tới topic/stream cần thiết. Không dùng broker administrator hoặc database superuser.

### 10.2. Broker boundary

- Tách topic theo data domain và classification.
- Áp dụng ACL cho producer/consumer.
- Mã hóa kết nối bằng TLS và mTLS khi phù hợp.
- Kiểm soát schema registry và quyền publish schema.
- Đặt retention và compaction phù hợp.
- Bảo vệ dead-letter topic vì payload có thể chứa dữ liệu nhạy cảm.
- Theo dõi consumer group và quyền đọc.
- Không để mọi consumer có quyền đọc toàn bộ topic.

### 10.3. Offset và checkpoint

Offset xác định vị trí consumer đã xử lý. Nếu offset bị sửa, reset hoặc rollback, connector có thể phát lại dữ liệu, bỏ qua thay đổi hoặc tạo duplicate event.

Cần:

- Hạn chế quyền sửa offset/checkpoint.
- Lưu checkpoint bền vững và có backup phù hợp.
- Audit thao tác reset/replay.
- Thiết kế downstream idempotent.
- Xác định semantics exactly-once/at-least-once theo engine; không giả định transport bảo đảm exactly-once end-to-end.
- Đối chiếu offset với source log position và downstream watermark.

### 10.4. Schema evolution

Schema registry và CDC event schema cần kiểm soát compatibility. Thay đổi field có thể vô tình đưa thêm dữ liệu nhạy cảm vào event. Review schema changes, data classification và consumer compatibility trước khi publish. Không tự động cho phép mọi schema mới nếu chưa được đánh giá.

## 11. Endpoint discovery và topology management

Replication endpoint có thể được cấu hình bằng hostname, service discovery, cloud endpoint, DNS alias hoặc failover record. Thay đổi DNS hoặc topology có thể chuyển replication traffic sang node khác.

Cần:

- Dùng endpoint name do platform quản lý.
- Hạn chế ai có quyền thay DNS, private endpoint và routing.
- Xác minh TLS hostname sau failover.
- Theo dõi IP/region/ASN hoặc cloud resource identity khi cần.
- Không lấy endpoint từ input không tin cậy.
- Kiểm tra DNS TTL và cache behavior.
- Xác định cách client xử lý endpoint rotation.
- Ghi lại source/destination sau mỗi topology change.

Không pin IP vĩnh viễn nếu dịch vụ dùng managed failover hoặc endpoint động; cũng không tin DNS đơn thuần. Kết hợp endpoint discovery với certificate validation, identity và policy mạng.

## 12. Cross-region và cross-cloud replication

Replication xuyên region hoặc provider có thể tăng resilience nhưng mở rộng trust boundary và phạm vi pháp lý. Dữ liệu có thể đi qua network backbone, peering, VPN hoặc public endpoint được bảo vệ bằng TLS.

Trước khi triển khai, xác định:

- Data classification và residency requirements.
- Region/account/project nguồn và đích.
- Chủ thể kiểm soát key và quyền giải mã.
- Network route và encryption in transit.
- Encryption at rest ở replica.
- Access role của cloud controller và replication service.
- Retention, backup và deletion ở vùng đích.
- Quy trình failover và failback.
- Cơ chế kiểm tra dữ liệu được sao chép đầy đủ và đúng.

Cross-region replica có thể tiếp tục lưu dữ liệu sau khi nguồn đã xóa. Cần có quy trình propagation deletion, retention và legal hold cho bản sao. Không mặc định xóa ở primary sẽ xóa ngay replica, backup hoặc downstream store.

### 12.1. Key management

Nếu nguồn và đích dùng key khác nhau, xác định ai có thể decrypt ở mỗi region. Ưu tiên key riêng theo environment/data domain và giới hạn quyền decrypt. Key rotation cần tính tới dữ liệu cũ, snapshot, backup và khả năng restore.

### 12.2. Network cost và availability

Cross-region replication có thể bị ảnh hưởng bởi latency, packet loss, bandwidth quota và provider maintenance. Cần đo throughput, lag và failover behavior. Không mở rộng firewall quá mức để xử lý một sự cố kết nối tạm thời.

## 13. Replication lag và consistency

Replication lag là độ trễ giữa thay đổi ở nguồn và thời điểm thay đổi đó có thể đọc được ở đích. Lag có thể được đo theo thời gian, log position, byte backlog, transaction count hoặc consumer offset.

### 13.1. Nguyên nhân lag

- Network latency hoặc bandwidth giới hạn.
- Replica CPU/disk chậm.
- Long-running transaction.
- Consumer xử lý event chậm.
- Broker throttling hoặc partition imbalance.
- Schema change hoặc DDL blocking.
- Replication slot giữ log.
- Batch size và parallelism chưa phù hợp.
- Failover hoặc reconnect.

### 13.2. Tác động

- Replica đọc dữ liệu cũ.
- Báo cáo và analytics trễ.
- Failover có thể mất giao dịch gần nhất trong asynchronous replication.
- Consumer phát lại hoặc bỏ sót event nếu checkpoint sai.
- Log retention tăng và disk có thể đầy.
- Ứng dụng đọc-after-write từ replica có thể thấy dữ liệu chưa cập nhật.

### 13.3. Đặt ngưỡng và cảnh báo

Đặt lag threshold theo yêu cầu nghiệp vụ, RPO và tốc độ phát sinh dữ liệu. Cần phân biệt lag tạm thời với backlog kéo dài, và alert theo xu hướng/age chứ không chỉ một sample. Cảnh báo cần có owner, runbook và cách xác định nguồn gây lag.

Không tự động promote replica chỉ vì lag thấp tại một thời điểm. Promotion cần fencing và quy trình xác nhận không có primary khác đang nhận ghi.

## 14. Failover, promotion và split brain

Failover chuyển vai trò primary sang replica hoặc standby khi nguồn chính không còn phục vụ. Đây là thao tác có tác động cao vì có thể thay đổi endpoint, quyền ghi và topology.

### 14.1. Promotion

Trước khi promote, cần xác định:

- Primary cũ đã bị fencing hoặc không thể tiếp tục nhận ghi chưa?
- Replica đã nhận đủ log theo RPO chưa?
- Replica có đúng timeline/cluster lineage không?
- Ai có quyền phê duyệt và thực hiện promotion?
- Client sẽ chuyển tới endpoint nào?
- Credential và ACL có cần thay đổi không?
- Downstream CDC/backup/monitoring cần reconfigure ra sao?

### 14.2. Split brain

Split brain xảy ra khi nhiều node cùng được xem là primary và nhận ghi độc lập. Khi kết nối được khôi phục, dữ liệu có thể xung đột hoặc mất thay đổi.

Biện pháp:

- Dùng quorum/consensus hoặc failover manager có fencing phù hợp.
- Chỉ định một nguồn có thẩm quyền tại một thời điểm.
- Ngăn primary cũ tiếp tục nhận ghi sau promotion.
- Xác minh lease/epoch/term hoặc cơ chế fencing của nền tảng.
- Không chỉ dựa vào DNS switch để ngăn ghi ở primary cũ.
- Có quy trình reconcile trước khi node cũ rejoin.
- Kiểm thử network partition và recovery.

### 14.3. Failback

Failback đưa hệ thống về topology ưu tiên sau khi sự cố kết thúc. Không đơn giản đổi DNS về primary cũ. Cần đồng bộ lại node cũ, xác định lineage và đảm bảo không có hai writer. Kiểm tra downstream consumers và checkpoint trước khi chuyển lại.

## 15. Data integrity và replay

Replication cần đảm bảo dữ liệu ở đích phản ánh đúng thay đổi nguồn theo semantics được thiết kế. Integrity có thể bị ảnh hưởng bởi log corruption, incomplete transfer, duplicate delivery, schema mismatch, offset manipulation hoặc sai thứ tự.

Kiểm soát:

- Dùng protocol và implementation được hỗ trợ.
- Xác minh checksum hoặc integrity mechanism nếu engine cung cấp.
- Theo dõi log sequence/position và checkpoint.
- Thiết kế idempotent consumer.
- Ghi nhận duplicate, gap và out-of-order event.
- Đối chiếu row count, checksum hoặc consistency sample theo cách không gây tải quá mức.
- Bảo vệ checkpoint và replication metadata khỏi sửa trái phép.
- Audit thao tác replay, rewind và reinitialize.

Không dùng một lần row count bằng nhau để chứng minh mọi dữ liệu nhất quán. Cần hiểu transaction boundary, snapshot, replication position và thời điểm đối chiếu.

## 16. Replica access và quyền ứng dụng

Replica thường được dùng để scale read workload. Việc chỉ đọc không làm dữ liệu trở nên ít nhạy cảm hơn. Replica có thể chứa cùng PII, credential hash, financial record hoặc secret như primary.

Cần:

- Áp dụng authentication và authorization tương đương với nguồn.
- Không cấp quyền đọc replica rộng hơn primary mà không có lý do.
- Tách read-only application identity khỏi replication identity.
- Kiểm soát query access, export và bulk download.
- Giới hạn network reachability theo workload.
- Audit truy cập và thay đổi role.
- Không dùng replica làm nơi bỏ qua row-level security hoặc tenant filter.
- Xem xét masking/tokenization nếu replica phục vụ analytics.

Nếu ứng dụng đọc từ replica, vẫn phải áp dụng tenant isolation và authorization theo resource. Replica không phải vùng dữ liệu tin cậy thấp hơn.

## 17. Encryption at rest và bản sao

Encryption at rest cần áp dụng cho primary, replica, log archive, broker, snapshot và backup theo classification. Nếu replica được mã hóa bằng key khác, cần quản lý quyền decrypt và recovery.

Kiểm tra:

- Storage encryption status.
- KMS/HSM key policy.
- Key owner và rotation.
- Snapshot/backup encryption.
- Temporary staging và log file.
- Broker disk và dead-letter storage.
- Export file và diagnostic bundle.
- Restore path và quyền truy cập sau restore.

Encryption at rest không ngăn người dùng có quyền hợp lệ đọc dữ liệu qua database hoặc connector. Cần kiểm soát identity, authorization và audit cùng lúc.

## 18. Replication và backup/DR không giống nhau

Replication giữ bản sao gần nguồn và thường sao chép cả thay đổi sai hoặc xóa nhầm. Backup cung cấp điểm khôi phục lịch sử và có thể giữ dữ liệu độc lập với thay đổi hiện tại.

| Khả năng | Replication | Backup |
|---|---|---|
| Mục tiêu | Availability, read scaling, data movement | Recovery từ mất dữ liệu/sự cố |
| Độ trễ | Thường thấp hoặc liên tục | Theo lịch hoặc policy |
| Lỗi logic bị sao chép | Có thể | Có thể chọn điểm trước lỗi |
| Ransomware/xóa nhầm | Có thể lan sang replica | Có thể phục hồi nếu backup bất biến và tách quyền |
| Retention | Theo log và replica lifecycle | Theo backup policy |
| Quyền truy cập | Replication/service identity và reader | Backup/restore identity |

Không coi replica là backup độc lập. Backup cần được bảo vệ bằng identity, account/project và retention riêng; restore test cần kiểm tra cả dữ liệu lẫn quyền.

## 19. Managed database và cloud replication

Managed database có thể cung cấp read replica, cross-region replica, global database, CDC export hoặc service-native replication. Provider có thể quản lý một phần network và replication channel, nhưng customer vẫn cần kiểm soát identity, endpoint exposure, IAM, key, data scope và access tới replica.

Rà soát:

- Public accessibility của primary và replica.
- Private endpoint/VPC integration.
- Security group hoặc firewall rule.
- IAM role của replication service.
- Cross-account resource policy.
- KMS key access tại region đích.
- Replica endpoint DNS và certificate.
- Snapshot/backup retention.
- CDC export destination và broker ACL.
- Cloud audit log và service event.
- Provider failover semantics và RPO/RTO.

Không giả định managed service đồng nghĩa replication channel hoàn toàn vô hình hoặc không cần kiểm kê. Ghi rõ phần provider quản lý và phần tổ chức chịu trách nhiệm.

## 20. Kubernetes và containerized replication

Replication workload có thể chạy trong StatefulSet, operator, sidecar, CDC connector Deployment hoặc job. Cần quản lý endpoint và credential cùng lifecycle của workload.

Kiểm soát:

- Chạy container bằng non-root identity khi có thể.
- Dùng service account riêng cho connector.
- Không mount secret vào mọi container trong Pod.
- Hạn chế RBAC đọc Secret và sửa ConfigMap.
- Dùng NetworkPolicy cho ingress/egress replication.
- Giới hạn egress tới database/broker endpoint cụ thể.
- Quản lý certificate bằng secret/certificate controller có kiểm soát.
- Đặt resource request/limit để connector không gây cạn tài nguyên node.
- Bảo vệ persistent volume và checkpoint.
- Audit thay đổi image, config, endpoint và identity.

Không lưu credential trong image, command-line argument hoặc log startup. Khi connector bị xâm nhập, quyền của service account và network egress quyết định phạm vi tác động.

## 21. Logging, audit và monitoring

Replication cần telemetry để phát hiện thay đổi topology, credential misuse, lag và data movement bất thường.

Các sự kiện nên ghi:

- Replication connection established/failed.
- Authentication failure và certificate validation error.
- Replication user/role changes.
- Publication, subscription, slot và filter changes.
- Endpoint, DNS, firewall và route changes.
- Replica promotion/demotion/rejoin.
- Offset reset, replay, snapshot và reinitialization.
- Consumer group/ACL/schema changes.
- Cross-region replication configuration.
- Backup/restore và key policy changes.

Không ghi raw password, token, private key hoặc payload nhạy cảm vào log. Có thể ghi principal, source/destination reference, database ID, replication channel, event type, position/offset đã giảm nhạy cảm và correlation ID.

### 21.1. Metrics hữu ích

| Chỉ số | Mục đích |
|---|---|
| Replication lag | Độ trễ nguồn-đích theo thời gian hoặc log position |
| Replication throughput | Tốc độ truyền log/event |
| Connection state | Kết nối đang hoạt động, lỗi hoặc reconnect |
| Slot retained bytes | Dung lượng log bị giữ bởi slot |
| Consumer offset age | Tuổi checkpoint/offset gần nhất |
| Replica apply rate | Tốc độ áp dụng thay đổi ở đích |
| Failed authentication | Phát hiện credential hoặc caller bất thường |
| TLS handshake failures | Lỗi certificate/trust |
| Endpoint configuration drift | Thay đổi endpoint ngoài baseline |
| Replication privilege changes | Quyền identity bị mở rộng |
| Cross-region transfer volume | Khối lượng dữ liệu rời vùng |
| Disk capacity and log retention | Nguy cơ đầy disk do backlog |
| Failover/promotion events | Thay đổi vai trò node |
| Data consistency checks | Sai lệch checksum/position theo policy |

Theo dõi theo channel, source, destination, environment và region. Baseline thay đổi khi có bulk load, schema migration hoặc maintenance; đối chiếu change record trước khi kết luận sự cố.

## 22. Ví dụ: PostgreSQL primary và read replica

Một ứng dụng giao dịch chạy PostgreSQL primary trong private subnet. Một read replica ở vùng khác phục vụ báo cáo. Một CDC connector đọc một số thay đổi nghiệp vụ để gửi tới broker analytics.

| Thành phần | Vai trò | Kiểm soát |
|---|---|---|
| Primary | Nguồn ghi có thẩm quyền | Private listener, TLS, database auth và audit |
| Read replica | Read-only workload/reporting | Identity đọc riêng, private endpoint, at-rest encryption |
| Replication channel | Truyền WAL từ primary | Replication role riêng, TLS, source allowlist |
| CDC connector | Đọc publication/log scope được duyệt | Connector identity, quyền tối thiểu và secret rotation |
| Broker | Phân phối event downstream | Topic ACL, TLS, schema governance |
| Analytics store | Lưu dữ liệu phân tích | Classification, retention và key riêng |
| Failover manager | Điều phối promotion | Quorum/fencing, privileged access và audit |

Quy trình tham chiếu:

1. Platform team tạo replication role và giới hạn source network.
2. Replica kết nối tới endpoint primary bằng TLS và credential riêng.
3. Primary chỉ cấp quyền replication cần thiết cho channel đó.
4. Replica lưu dữ liệu bằng key được quản lý ở region đích.
5. CDC connector chỉ đọc publication cần thiết và publish vào topic được allowlist.
6. Monitoring theo dõi lag, slot retention, connection và disk capacity.
7. Khi failover, hệ thống xác minh primary cũ đã được fencing trước khi promote replica.
8. Sau recovery, topology và downstream offset được đối chiếu trước khi rejoin node cũ.

Nếu CDC connector bị compromise, quyền source và topic ACL giới hạn dữ liệu có thể đọc và nơi có thể publish. Nếu replica bị lộ, dữ liệu vẫn được xem là bản sao nhạy cảm và phải được xử lý theo incident response.

## 23. Mẫu hồ sơ kiểm soát replication endpoint

YAML sau minh họa inventory cho một replication channel. Các giá trị cần thay bằng cấu hình thực tế đã xác minh.

~~~yaml
replication_endpoint:
  id: orders-primary-to-reporting
  owner: data-platform-team
  environment: production
  topology:
    mode: primary_replica
    direction: primary_to_replica
    source:
      asset_id: orders-primary
      region: region-a
      endpoint_ref: secretless-private-dns-reference
    destination:
      asset_id: orders-reporting-replica
      region: region-b
      endpoint_ref: private-replica-reference
  data_scope:
    database: orders
    schemas:
      - reporting_publication
    sensitive_columns_excluded: policy_defined
    classification: confidential
  identity:
    principal: orders_replication_agent
    credential_source: managed_secret_or_workload_identity
    admin_privilege: false
    rotation: required
  network:
    private_connectivity: required
    source_allowlist: explicit
    destination_allowlist: explicit
    public_ingress: forbidden
    egress_scope: replication_targets_only
  transport:
    tls: required
    server_certificate_validation: required
    mutual_tls: policy_defined
  lifecycle:
    lag_threshold: policy_defined
    log_retention: policy_defined
    failover_fencing: required
    orphan_slot_review: required
    deletion_propagation: required
  destination_controls:
    encryption_at_rest: required
    access_policy: least_privilege
    backup_retention: policy_defined
  audit:
    connection_events: true
    topology_changes: true
    privilege_changes: true
    offset_reset_events: true
    log_secrets_or_payloads: false
  review:
    last_verified: "2026-11-28"
    test_suite: replication-endpoint-security
~~~

Các trường như `endpoint_ref`, `data_scope` và `failover_fencing` là metadata kiểm soát tham chiếu, không phải schema chung của database engine. Cần ánh xạ chúng sang cấu hình database, IAM, firewall, secret manager và orchestration cụ thể.

## 24. Kiểm thử replication endpoint trong phạm vi được duyệt

Kiểm thử dùng database, replica, connector, identity và dữ liệu tổng hợp được cấp. Không thử kết nối tới endpoint production ngoài scope, không reset offset, drop slot, promote node hoặc tạo network partition trên hệ thống thật nếu chưa có kế hoạch được phê duyệt.

### 24.1. Inventory và network path

- Liệt kê source, destination, listener, port, protocol và direction.
- Đối chiếu endpoint DNS/IP với inventory và cloud resource.
- Xác minh endpoint không public ngoài policy.
- Kiểm tra source allowlist và egress restriction.
- Xác minh replica/connector chỉ kết nối tới đích được phê duyệt.
- Kiểm tra private endpoint, route, peering và firewall.

### 24.2. Authentication và authorization

- Kết nối bằng replication identity được cấp và xác minh đúng scope.
- Identity ứng dụng thông thường không được dùng quyền replication.
- Credential sai hoặc hết hạn phải bị từ chối.
- Certificate sai hostname, hết hạn hoặc không tin cậy phải bị từ chối.
- Xác minh connector không đọc database/schema/table ngoài scope.
- Kiểm tra identity không có quyền quản trị hoặc ghi business data nếu không cần.
- Kiểm tra rotation không để credential cũ tồn tại ngoài thời gian overlap.

### 24.3. Encryption và data scope

- Xác minh TLS được sử dụng trên mọi hop cần bảo vệ.
- Kiểm tra certificate validation và trust chain.
- Đối chiếu publication/filter với data classification.
- Xác minh cột nhạy cảm bị loại hoặc masking đúng policy.
- Kiểm tra replica, broker và downstream storage có encryption at rest.
- Xác minh key policy chỉ cấp decrypt cho workload cần thiết.

### 24.4. Lag, retention và recovery

- Mô phỏng consumer chậm trong môi trường test.
- Theo dõi lag, slot retained bytes và disk capacity.
- Xác minh cảnh báo và runbook hoạt động.
- Kiểm tra reconnect và resume từ checkpoint.
- Xác minh replay không tạo side effect không mong muốn.
- Kiểm thử failover/failback theo runbook và fencing trong môi trường tách biệt.
- Đối chiếu dữ liệu sau recovery theo consistency method được duyệt.

### 24.5. Audit và configuration drift

- Xác minh thay đổi endpoint, role, slot, publication và ACL được ghi nhận.
- Kiểm tra secret không xuất hiện trong log hoặc config export.
- Đối chiếu database catalog với IaC/cloud inventory.
- Phát hiện slot/connector không có owner.
- Xác minh promotion và offset reset có actor/approval.
- Kiểm tra quyền operator và cloud IAM có đúng least privilege.

### 24.6. Điều kiện dừng

Dừng kiểm thử nếu endpoint thuộc hệ thống ngoài scope, có dữ liệu thật không được phép, thao tác có nguy cơ làm mất log hoặc dữ liệu, replica bị promote ngoài kế hoạch, hoặc network/lag impact vượt ngưỡng. Ghi channel ID, environment, identity, source/destination reference, thời điểm và kết quả; không ghi credential hoặc payload. Báo đầu mối theo Rules of Engagement.

## 25. Sai lầm thường gặp

**Dùng tài khoản admin cho replication.** Credential bị lộ có thể cho phép thay đổi hoặc xóa dữ liệu nguồn. Tạo identity riêng với quyền replication tối thiểu.

**Cho rằng replica chỉ là bản sao phụ nên ít nhạy cảm.** Replica thường chứa cùng dữ liệu với primary. Áp dụng classification, encryption, authorization và retention tương đương.

**Mở replication port ra Internet.** Endpoint trở thành đường truy cập trực tiếp tới data store. Ưu tiên private connectivity và allowlist source cụ thể.

**Chỉ mã hóa traffic mà không xác minh certificate.** Client có thể kết nối tới endpoint giả mạo. Xác minh chain và hostname, dùng mTLS khi phù hợp.

**Chỉ filter dữ liệu ở downstream.** Connector có thể vẫn có quyền đọc log rộng. Giới hạn quyền và publication ngay tại source khi engine hỗ trợ.

**Dùng chung credential giữa nhiều replica/connector.** Khó thu hồi riêng và mở rộng blast radius. Tách identity theo channel và environment.

**Không theo dõi replication slot hoặc offset.** Consumer dừng có thể làm log tích tụ và đầy disk. Theo dõi retention, age và owner.

**Xóa slot để giải phóng dung lượng mà không kiểm tra.** Replica có thể không tiếp tục đồng bộ từ vị trí cũ. Đánh giá consumer và recovery plan trước khi cleanup.

**Coi lag thấp là bảo đảm không mất dữ liệu.** Lag tại một thời điểm không chứng minh durability hoặc consistency. Đánh giá RPO, commit semantics và failover behavior.

**Promote replica khi primary cũ chưa được fencing.** Hai writer có thể tạo split brain. Xác minh một nguồn có thẩm quyền trước promotion.

**Dùng DNS switch như cơ chế fencing.** Primary cũ có thể vẫn nhận ghi qua endpoint khác. Cần fencing ở tầng database, compute hoặc control plane.

**Không kiểm tra downstream khi failover.** CDC offset, broker topic và consumer có thể tiếp tục theo topology cũ. Có runbook cho toàn bộ pipeline.

**Bỏ qua data residency của replica.** Dữ liệu có thể được sao chép sang region không phù hợp. Đánh giá region, key, retention và legal requirements.

**Coi replication là backup.** Lỗi logic và xóa nhầm có thể được sao chép. Duy trì backup độc lập, bất biến và có restore test.

**Không audit thay đổi endpoint và role.** Attacker có thể đổi đích hoặc mở rộng quyền mà không bị phát hiện. Ghi nhận control-plane và database configuration changes.

## 26. Quy trình rà soát replication endpoint

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê database cluster, primary, replica, standby, CDC connector, broker và log shipping receiver.
2. Ghi source/destination, DNS, IP, port, protocol, direction, network zone và owner.
3. Phân loại replication mode, sync semantics, data scope, region và business purpose.
4. Xác định identity, credential source, replication privilege và quyền downstream.
5. Kiểm tra public/private exposure, firewall, egress, route, peering và private endpoint.
6. Xác minh TLS, certificate hostname, mTLS và key lifecycle.
7. Đối chiếu publication/filter với data classification và tenant boundary.
8. Rà soát replication slot, log retention, offset, checkpoint và disk capacity.
9. Kiểm tra lag, RPO/RTO, promotion, fencing, split brain và failback.
10. Đánh giá encryption at rest, backup, snapshot, residency và deletion propagation.
11. Rà soát RBAC/IAM, secret access, connector image/config và control plane.
12. Kiểm tra logging, alert, audit, owner và drift detection.
13. Thực hiện controlled tests bằng identity và dữ liệu thử nghiệm trong scope được duyệt.
14. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục.
15. Cập nhật attack surface inventory khi endpoint, topology, data scope hoặc region thay đổi.

Mỗi replication channel cần có owner, purpose, source/destination, data scope, identity, network path, encryption, retention, lag threshold, failover procedure và evidence. Khi inventory này được đối chiếu với database catalog, cloud resource, IAM và telemetry, tổ chức có thể phát hiện kênh dữ liệu ngoài kiểm soát và giới hạn tác động khi credential hoặc endpoint bị xâm nhập.

## Kết luận

Replication endpoint là một kênh dữ liệu đặc quyền vì nó có thể truyền log hoặc bản sao của lượng lớn dữ liệu nhạy cảm. Bảo vệ endpoint cần kiểm kê đúng topology và hướng kết nối; dùng identity riêng với quyền tối thiểu; giới hạn network ingress/egress; xác minh TLS và certificate; quản lý secret, slot, offset và data scope; mã hóa và kiểm soát replica như dữ liệu nguồn; đồng thời thiết kế lag monitoring, fencing, failover và recovery rõ ràng. Replication không thay thế backup, và private network không thay thế authentication. Khi endpoint, identity, data scope, region và control-plane changes được theo dõi xuyên suốt, tổ chức có thể giảm nguy cơ rò rỉ dữ liệu, sai lệch bản sao và gián đoạn do topology bị thay đổi trái phép.
