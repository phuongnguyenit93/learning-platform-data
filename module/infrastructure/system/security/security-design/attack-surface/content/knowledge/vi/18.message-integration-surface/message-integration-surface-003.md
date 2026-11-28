# Message broker

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vai trò của message broker trong kiến trúc tích hợp bất đồng bộ.
- Xác định broker, cluster, listener, topic, queue, exchange, subscription và connector.
- Lập bản đồ luồng producer, broker, consumer và các ranh giới tin cậy.
- Đánh giá authentication, authorization, ACL và tenant isolation cho từng thao tác.
- Thiết kế TLS, certificate, secret và workload identity cho kết nối broker.
- Nhận diện rủi ro message injection, schema abuse, replay, duplicate, poison message và resource exhaustion.
- Bảo vệ persistence, retention, replication, dead-letter queue và admin interface.
- Giám sát message flow, quyền truy cập, thay đổi cấu hình và hành vi bất thường.
- Kiểm thử message broker trong phạm vi được phê duyệt bằng tài khoản và dữ liệu fixture.

## 1. Message broker là gì?

**Message broker** là thành phần trung gian nhận, lưu trữ hoặc định tuyến message giữa các ứng dụng và dịch vụ. Broker giúp producer gửi dữ liệu mà không cần biết consumer đang chạy ở đâu hoặc xử lý vào thời điểm nào.

Message broker thường hỗ trợ:
- Giao tiếp bất đồng bộ giữa service.
- Hàng đợi công việc và phân phối tải.
- Publish/subscribe theo topic hoặc routing key.
- Buffer khi consumer chậm hoặc tạm thời ngừng hoạt động.
- Retry, acknowledgement và dead-letter handling.
- Event streaming, lưu trữ log sự kiện và replay.
- Tích hợp hệ thống nội bộ, đối tác và nền tảng cloud.

Một số hệ thống phổ biến gồm Apache Kafka, RabbitMQ, ActiveMQ, Apache Pulsar, NATS, Redis Streams và dịch vụ messaging managed của cloud provider. Mỗi sản phẩm có mô hình queue, topic, partition, acknowledgement, retention, authorization và clustering riêng.

Broker không tự làm cho message đáng tin cậy. Message có thể đến từ client bị xâm nhập, producer lỗi, đối tác bên ngoài hoặc connector có quyền rộng. Consumer cần xác minh nguồn, schema, nội dung và quyền nghiệp vụ trước khi thực hiện hành động.

## 2. Vì sao message broker thuộc attack surface?

Broker thường kết nối nhiều hệ thống và có thể chứa dữ liệu nghiệp vụ, lệnh xử lý, thông tin định danh hoặc sự kiện bảo mật. Một quyền publish rộng có thể cho phép attacker đưa message giả vào luồng xử lý. Một quyền consume quá rộng có thể làm lộ dữ liệu của nhiều service hoặc tenant.

Các thành phần cần kiểm kê:
- Broker node, cluster và listener.
- Producer, consumer và service identity.
- Topic, queue, exchange, routing key và subscription.
- Schema registry và message converter.
- Connector, bridge, stream processor và integration runtime.
- Admin API, management UI và metrics endpoint.
- Replication, persistence, backup và storage.
- Dead-letter queue, retry queue và replay tool.
- Certificate, secret, token và KMS integration.
- Network route, firewall, DNS và load balancer.

### 2.1. Inventory tối thiểu

| Trường | Nội dung |
|---|---|
| Broker ID | Mã định danh broker hoặc cluster |
| Product/version | Sản phẩm, phiên bản và runtime |
| Environment | Production, staging, development hoặc DR |
| Owner | Nhóm vận hành và nhóm ứng dụng |
| Listener | Hostname, port và protocol |
| Network zone | Public, private, management hoặc isolated |
| Authentication | SASL, certificate, token, identity provider hoặc cơ chế khác |
| Authorization | ACL, role, policy và resource scope |
| Topics/queues | Tên, purpose, owner và classification |
| Producers/consumers | Workload identity và dependency |
| Data classification | Mức nhạy cảm của message |
| Retention | Thời gian lưu và chính sách xóa |
| Persistence/replication | Durability, replica và backup |
| Integrations | Connector, bridge, schema registry và webhook |
| Monitoring | Audit, message metrics và alert |
| Review | Evidence, exception và ngày rà soát |

Inventory cần bao phủ broker production, broker dùng cho tích hợp, cluster tạm, môi trường test và các endpoint quản trị.

## 3. Kiến trúc message flow và ranh giới tin cậy

Một luồng messaging cơ bản gồm producer gửi message, broker xác thực và kiểm tra quyền, broker lưu hoặc định tuyến message, consumer nhận và xử lý.

~~~mermaid
flowchart LR
    A[Producer workload] --> B[Authentication and TLS]
    B --> C[Broker listener]
    C --> D[Authorization and routing]
    D --> E[(Topic / Queue)]
    E --> F[Consumer identity]
    F --> G[Schema and message validation]
    G --> H[Business processing]
    E --> I[Retry / Dead-letter queue]
    C --> J[Audit and metrics]
    K[Admin / connector] --> L[Management plane]
    L --> C
~~~

Sơ đồ là mô hình khái niệm. Một số broker tách control plane, data plane, metadata service, schema registry và storage node. Cần xác định chính xác thành phần nào nhận kết nối từ client và thành phần nào có quyền quản trị cluster.

### 3.1. Ranh giới cần lập bản đồ

- Producer nội bộ và producer bên ngoài.
- Broker listener và network ingress.
- Broker node với nhau trong cluster.
- Consumer group hoặc subscription.
- Schema registry và message converter.
- Connector truy cập database, object storage hoặc SaaS.
- Admin interface và control plane.
- Persistence volume, replica và backup.
- Dead-letter queue và công cụ replay.
- Monitoring agent và audit pipeline.

### 3.2. Câu hỏi lập bản đồ

- Ai được publish vào topic hoặc queue?
- Ai được consume, browse, list hoặc replay message?
- Producer có thể tự chọn topic hoặc routing key không?
- Consumer có thể đọc message của tenant khác không?
- Message có được xác thực nguồn hoặc kiểm tra schema không?
- Broker có lưu message nhạy cảm lâu hơn yêu cầu không?
- Ai có thể tạo topic, thay ACL hoặc xóa queue?
- Connector dùng credential nào và có quyền tới đâu?
- Retry và dead-letter có thể tạo vòng lặp không?
- Message được mã hóa ở đâu và log có chứa nội dung không?

## 4. Các mô hình messaging và điểm bảo mật

### 4.1. Queue

Queue lưu message để một hoặc nhiều consumer xử lý. Tùy hệ thống, một message thường được một consumer nhận và acknowledgement xác nhận hoàn tất.

Rủi ro gồm queue bị truy cập trái phép, consumer nhận message trùng, message bị giữ lại lâu hoặc queue bị làm đầy. Cần giới hạn quyền, độ dài queue, message size, retention và consumer concurrency.

### 4.2. Publish/subscribe

Producer publish message lên topic; nhiều subscriber có thể nhận cùng sự kiện. Topic thường đại diện cho loại sự kiện hoặc miền nghiệp vụ.

Một ACL topic quá rộng có thể cho phép producer giả mạo sự kiện hoặc consumer đọc dữ liệu không thuộc phạm vi. Cần tách quyền publish và subscribe theo service identity.

### 4.3. Event streaming

Hệ thống streaming có thể lưu message theo partition và retention, cho phép consumer đọc lại từ offset. Replay hữu ích cho phục hồi và phân tích nhưng cũng có thể làm một sự kiện nghiệp vụ được xử lý nhiều lần.

Cần kiểm soát quyền đọc offset, reset consumer position, retention, compacted topic và quyền replay.

### 4.4. Exchange và routing key

Một số broker định tuyến message qua exchange, routing key, binding hoặc header. Nếu producer có thể chọn routing key tùy ý, nó có thể gửi message tới queue ngoài dự kiến nếu policy không giới hạn.

Kiểm tra cả quyền publish vào exchange lẫn khả năng tạo binding, queue hoặc routing pattern.

### 4.5. Consumer group và subscription

Consumer group giúp chia tải và quản lý tiến độ. Quyền tham gia group, đọc partition, tạo subscription hoặc thay đổi offset cần được giới hạn để tránh consumer giả mạo hoặc đọc lại dữ liệu.

## 5. Listener, protocol và network exposure

Broker có thể mở nhiều listener cho client, cluster, replication, management, metrics hoặc giao thức tương thích.

Ví dụ port thường gặp, chỉ mang tính tham khảo:

| Hệ thống/giao thức | Port thường gặp |
|---|---:|
| Kafka plaintext hoặc TLS listener | 9092 hoặc cấu hình riêng |
| Kafka controller/quorum | 9093 hoặc cấu hình riêng |
| RabbitMQ AMQP | 5672 |
| RabbitMQ AMQP over TLS | 5671 |
| RabbitMQ management UI/API | 15672 |
| RabbitMQ management over TLS | 15671 |
| MQTT | 1883 |
| MQTT over TLS | 8883 |
| NATS client | 4222 |
| NATS monitoring | 8222 |
| Redis | 6379 |
| Pulsar broker binary protocol | 6650 |
| Pulsar HTTP service | 8080 |

Port mặc định có thể thay đổi theo phiên bản và triển khai. Không dùng port để kết luận service hoặc mức bảo mật.

### 5.1. Bind và interface

Xác định listener bind trên loopback, private interface, wildcard hay public interface. Bind wildcard có thể khiến listener nhận kết nối qua interface không dự kiến; firewall và network policy phải giới hạn nguồn.

Kiểm tra IPv4 và IPv6 riêng. Không giả định firewall IPv4 tự động bảo vệ endpoint IPv6.

### 5.2. Network segmentation

Tách client traffic, cluster traffic, management traffic và replication traffic khi kiến trúc hỗ trợ. Chỉ cho phép source workload hoặc subnet đã xác định.

### 5.3. Không expose management port ra Internet

Management UI/API có thể tạo user, thay ACL, tạo queue hoặc thay cấu hình. Chỉ cho phép truy cập từ management network hoặc privileged access gateway.

### 5.4. Egress control

Broker và connector thường không cần outbound Internet tùy ý. Giới hạn egress tới DNS, identity provider, schema registry, storage và endpoint tích hợp cần thiết.

## 6. Authentication cho producer, consumer và administrator

Authentication xác định principal đang kết nối broker. Các cơ chế có thể gồm:
- SASL/SCRAM hoặc cơ chế challenge-response.
- SASL/OAUTHBEARER hoặc token-based authentication.
- TLS client certificate.
- Kerberos hoặc integrated identity.
- Username/password qua secret manager.
- Cloud IAM hoặc workload identity.
- Credential do managed messaging service cấp.

### 6.1. Identity riêng cho từng workload

Mỗi producer, consumer, connector và admin tool nên dùng identity riêng. Không chia sẻ một credential toàn cluster giữa nhiều service vì sẽ khó giới hạn quyền và truy vết.

### 6.2. Credential ngắn hạn

Ưu tiên token hoặc credential được cấp tự động, có thời hạn và rotation. Nếu dùng password hoặc key tĩnh, cần secret manager, rotation, audit và quy trình thu hồi.

### 6.3. Authentication không phải authorization

Xác thực thành công chỉ xác định principal. Broker vẫn cần kiểm tra principal có quyền publish, consume, create, describe, alter hoặc delete resource cụ thể hay không.

### 6.4. Anonymous access

Tắt anonymous hoặc guest access nếu không có yêu cầu được phê duyệt. Nếu có endpoint public, cần policy giới hạn rất rõ về resource, action, rate và dữ liệu được phép trao đổi.

### 6.5. Administrator identity

Tách tài khoản quản trị khỏi identity ứng dụng. Dùng MFA hoặc privileged access workflow, audit và approval cho thao tác thay đổi ACL, listener, replication hoặc retention.

## 7. Authorization, ACL và resource scope

Authorization quyết định principal có thể thực hiện hành động nào trên resource nào.

Các hành động thường gặp:
- Connect: mở kết nối tới broker.
- Publish/Write: gửi message.
- Consume/Read: nhận message.
- Describe/List: xem metadata hoặc liệt kê resource.
- Create: tạo topic, queue, exchange hoặc subscription.
- Alter: thay cấu hình, binding, retention hoặc policy.
- Delete: xóa resource hoặc message theo khả năng broker.
- Manage/ClusterAdmin: thao tác quản trị rộng.

### 7.1. Phân quyền theo topic và queue

Cấp producer quyền ghi vào topic cần thiết; consumer quyền đọc topic và group/subscription cần thiết. Không cấp quyền wildcard trên toàn cluster nếu workload chỉ cần một tập resource.

### 7.2. Tách publish và consume

Một service chỉ phát sự kiện không cần quyền đọc mọi topic. Một consumer chỉ xử lý sự kiện cũng không cần quyền tạo hoặc xóa topic.

### 7.3. Tách quyền quản trị và vận hành

Tạo topic, đổi retention, thay ACL và xóa resource có tác động rộng. Tách các quyền này khỏi quyền publish/consume thường ngày.

### 7.4. Ví dụ policy khái niệm

~~~yaml
principal: billing-event-producer
resources:
  topics:
    - billing.invoice-created
actions:
  - connect
  - publish
deny:
  - consume
  - topic_create
  - topic_delete
  - cluster_admin
owner: billing-platform
review: approved
~~~

Đây là pseudo-policy để minh họa ý tưởng. Không phải syntax triển khai trực tiếp cho Kafka, RabbitMQ, Pulsar hoặc NATS. Cần dùng ACL model chính thức của broker và kiểm tra kết quả policy thực tế.

### 7.5. Kiểm tra wildcard và inheritance

Một pattern như billing wildcard có thể bao phủ nhiều topic hơn dự kiến. Rà soát wildcard, inherited role, default permission và quyền do group hoặc organization policy cấp.

## 8. Tenant isolation và phân tách dữ liệu

Trong môi trường multi-tenant, broker có thể dùng chung cluster cho nhiều khách hàng hoặc miền nghiệp vụ. Cần bảo đảm tenant không thể publish hoặc consume message của tenant khác.

Các mô hình có thể gồm:
- Cluster riêng theo tenant hoặc nhóm phân loại dữ liệu.
- Namespace/virtual host riêng.
- Topic hoặc queue prefix theo tenant.
- ACL theo principal và resource.
- Schema và encryption key tách biệt khi cần.
- Consumer identity được ràng buộc với tenant context.

### 8.1. Không tin tenant ID trong message

Tenant ID do producer gửi chỉ là dữ liệu đầu vào. Consumer cần xác minh nó khớp với identity, routing context hoặc quyền đã được xác thực.

### 8.2. Không chỉ dựa vào tên topic

Prefix tên topic giúp tổ chức nhưng không tạo ranh giới nếu ACL cho phép đọc hoặc ghi wildcard.

### 8.3. Cross-tenant event

Một số event được phép phục vụ nhiều tenant hoặc hệ thống tổng hợp. Phải có owner, mục đích, data minimization và policy rõ ràng; không dùng quyền admin để bypass cách ly.

## 9. TLS, certificate và bảo vệ đường truyền

Message có thể chứa dữ liệu cá nhân, giao dịch, token, lệnh xử lý hoặc event nội bộ. Dùng TLS cho client-to-broker và các đường cluster/replication khi threat model yêu cầu.

### 9.1. Client-to-broker TLS

Client xác minh certificate chain và hostname của broker. Không chỉ bật encryption mà bỏ qua certificate verification.

### 9.2. Broker-to-broker TLS

Cluster communication và replication cũng cần được bảo vệ. Một node hoặc peer giả mạo có thể ảnh hưởng metadata, partition hoặc message flow.

### 9.3. mTLS

mTLS giúp broker xác minh client certificate và client xác minh broker. Certificate identity cần được ánh xạ tới principal và ACL phù hợp.

### 9.4. Certificate lifecycle

Quản lý issuance, SAN, expiry, renewal, rotation và revocation. Không dùng một private key chung cho toàn bộ workload nếu có thể tách.

### 9.5. TLS termination tại proxy

Nếu proxy kết thúc TLS rồi chuyển plaintext tới broker, đoạn proxy-to-broker cần được đánh giá riêng. Có thể dùng re-encryption và xác minh certificate backend.

## 10. Message format, schema và validation

Broker thường vận chuyển message mà không hiểu đầy đủ semantics nghiệp vụ. Consumer là nơi cần kiểm tra schema, type, size và điều kiện nghiệp vụ trước khi thực hiện side effect.

### 10.1. Schema registry

Schema registry quản lý version và compatibility của message format. Cần kiểm soát ai được đăng ký schema, thay đổi compatibility mode hoặc xóa version.

### 10.2. Validation ở consumer

Consumer nên kiểm tra:
- Schema và version được hỗ trợ.
- Trường bắt buộc và kiểu dữ liệu.
- Kích thước và độ sâu cấu trúc.
- Enum và giá trị nằm trong miền hợp lệ.
- Timestamp, expiry và event type.
- Tenant context và authorization.
- Idempotency key hoặc event ID.
- Nội dung không vượt giới hạn nghiệp vụ.

### 10.3. Không tin producer

Producer có thể lỗi hoặc bị xâm nhập. Không bỏ qua validation chỉ vì message đến từ topic nội bộ hoặc service account hợp lệ.

### 10.4. Schema evolution

Thay đổi schema có thể khiến consumer cũ hiểu sai dữ liệu hoặc bỏ qua field quan trọng. Dùng compatibility policy, versioning và contract test.

### 10.5. Serialization và deserialization

Tránh cơ chế deserialize object tùy ý từ message không tin cậy. Ưu tiên format có schema rõ như JSON, Avro hoặc Protobuf với parser được cập nhật và giới hạn kích thước/depth.

Không bật polymorphic deserialization hoặc nạp class tùy ý từ dữ liệu message nếu không có thiết kế an toàn được review.

## 11. Message injection và giả mạo sự kiện

Message injection xảy ra khi principal không được phép hoặc producer bị chiếm quyền gửi nội dung khiến consumer thực hiện hành động ngoài ý muốn.

Ví dụ:
- Gửi event giả xác nhận thanh toán.
- Gửi lệnh tạo hoặc hủy tài khoản.
- Giả mạo event cập nhật trạng thái đơn hàng.
- Gửi event mang tenant ID của tổ chức khác.
- Gửi payload khiến consumer gọi API hoặc truy vấn dữ liệu ngoài phạm vi.

Biện pháp:
- Authentication riêng cho producer.
- ACL publish theo topic/resource.
- Xác minh event origin và business authorization.
- Ký message hoặc dùng integrity mechanism khi cần bảo vệ nguồn xuyên qua nhiều broker.
- Validation schema và nghiệp vụ ở consumer.
- Idempotency và chống replay.
- Audit producer identity và event ID.

Chữ ký message không thay thế ACL. Nếu producer được phép ký bất kỳ payload nào, consumer vẫn cần kiểm tra quyền nghiệp vụ và nội dung.

## 12. Replay, duplicate và ordering

### 12.1. Replay

Một message có thể được gửi lại do retry, consumer restart, offset reset hoặc thao tác replay thủ công. Attacker cũng có thể cố phát lại event cũ nếu cơ chế xác thực và chống replay yếu.

Dùng event ID, timestamp/expiry, sequence hoặc nonce theo nhu cầu. Consumer cần xác định sự kiện đã xử lý hay chưa.

### 12.2. Duplicate delivery

Một số hệ thống bảo đảm at-least-once delivery, nghĩa là consumer có thể nhận lại message. Không giả định mỗi message chỉ được xử lý một lần.

Thiết kế handler idempotent để việc xử lý lặp không tạo thanh toán, chuyển trạng thái hoặc side effect trùng.

### 12.3. Exactly-once semantics

Một số broker hỗ trợ exactly-once trong phạm vi và điều kiện nhất định. Thuộc tính này không tự động bảo đảm side effect ở database hoặc dịch vụ bên ngoài chỉ xảy ra một lần. Cần hiểu transaction boundary, producer idempotence, consumer offset và integration.

### 12.4. Ordering

Ordering thường chỉ được đảm bảo trong phạm vi partition, queue hoặc key nhất định. Nếu business logic phụ thuộc thứ tự, phải thiết kế partition key, sequence và concurrency phù hợp.

### 12.5. Expiry và stale event

Message cũ có thể không còn hợp lệ khi được xử lý. Kiểm tra event timestamp, version, trạng thái hiện tại và deadline trước khi thực hiện side effect.

## 13. Poison message, retry và dead-letter queue

Poison message là message khiến consumer lỗi lặp lại hoặc không thể xử lý. Nếu retry vô hạn, nó có thể làm nghẽn queue hoặc gây tải lớn.

### 13.1. Retry policy

Đặt số lần retry, backoff, jitter và giới hạn thời gian. Phân biệt lỗi tạm thời với lỗi schema hoặc nghiệp vụ không thể tự khắc phục.

### 13.2. Dead-letter queue (DLQ)

DLQ lưu message không thể xử lý sau retry hoặc theo rule. DLQ có thể chứa payload nhạy cảm và message độc hại, vì vậy cần ACL, encryption, retention và owner riêng.

### 13.3. Re-drive và replay

Công cụ re-drive đưa message từ DLQ trở lại luồng xử lý. Cần approval, kiểm tra schema, loại bỏ message độc hại và xác nhận idempotency trước khi phát lại.

### 13.4. Tránh retry storm

Nếu downstream đang lỗi, retry liên tục có thể làm hệ thống sụp đổ rộng hơn. Dùng exponential backoff, circuit breaker, queue limit và monitoring.

### 13.5. Giới hạn DLQ

Đặt retention và capacity phù hợp. Cảnh báo khi DLQ tăng đột biến hoặc có message chứa loại dữ liệu không được phép. Không xóa DLQ trước khi bảo toàn bằng chứng nếu đang điều tra.

## 14. Resource exhaustion và message abuse

Broker có thể bị quá tải do:
- Message size quá lớn.
- Tốc độ publish cao.
- Consumer chậm hoặc không acknowledgement.
- Nhiều connection hoặc subscription.
- Queue/topic không có retention phù hợp.
- Partition hoặc routing key mất cân bằng.
- Retry và DLQ tăng liên tục.
- Message nén gây tốn CPU/memory khi giải nén.
- Payload có cấu trúc lồng sâu hoặc gây parser cost cao.

Biện pháp:
- Giới hạn message size và batch size.
- Giới hạn connection, producer rate và consumer concurrency.
- Quản lý quota theo principal/tenant.
- Đặt retention, queue length và disk watermark.
- Kiểm soát compression và decompression ratio.
- Theo dõi consumer lag và broker resource.
- Có backpressure và admission control.
- Test capacity bằng môi trường và tải được phê duyệt.

## 15. Persistence, retention và storage security

Broker có thể lưu message trên disk, log segment, journal hoặc storage managed. Dữ liệu lưu trữ có thể tồn tại sau khi consumer đã xử lý hoặc message đã hết hiệu lực theo nghiệp vụ.

Cần kiểm soát:
- Encryption at rest.
- Disk permission và volume access.
- Retention và compaction.
- Snapshot, backup và restore.
- Segment/journal cleanup.
- Data deletion và legal hold.
- Storage capacity và disk watermark.
- Access tới log file và data directory.

### 15.1. Retention

Đặt retention theo mục đích nghiệp vụ và classification. Không giữ message chứa dữ liệu nhạy cảm vô thời hạn chỉ vì broker có khả năng lưu lâu.

### 15.2. Compaction

Log compaction có thể giữ bản ghi mới nhất theo key, nhưng không nên coi compaction là cơ chế xóa an toàn ngay lập tức. Segment cũ, replica và backup có thể vẫn tồn tại.

### 15.3. Backup và restore

Backup cần encryption, access control và tách quyền khỏi workload thường. Kiểm thử restore để bảo đảm message, metadata, ACL và schema có thể được phục hồi đúng.

### 15.4. Data residency

Replication và backup có thể chuyển message sang region hoặc account khác. Kiểm tra vị trí dữ liệu, hợp đồng và yêu cầu pháp lý.

## 16. Replication, clustering và metadata plane

Cluster có thể gồm broker node, controller, metadata service, quorum hoặc coordination component.

Rủi ro:
- Listener nội bộ bị expose.
- Node giả tham gia cluster.
- Replication traffic không được mã hóa.
- Controller/admin credential bị lộ.
- Quorum hoặc metadata bị thay đổi.
- Replica lag làm mất dữ liệu mới nhất khi failover.
- Cluster reconfiguration ngoài quy trình.

Biện pháp:
- Tách client listener và inter-broker/controller listener.
- Xác thực peer và mã hóa traffic nội bộ.
- Giới hạn nguồn node theo allowlist.
- Bảo vệ metadata store và quorum.
- Audit thao tác thay đổi membership và partition.
- Kiểm thử failover và recovery.
- Bảo vệ backup metadata cùng ACL.

## 17. Connector, bridge và integration runtime

Connector có thể đọc từ database, object storage, SaaS hoặc API rồi publish vào broker; hoặc consume message rồi ghi tới hệ thống khác.

Connector làm tăng attack surface vì thường có credential tới nhiều hệ thống.

### 17.1. Credential scope

Mỗi connector dùng identity riêng. Chỉ cấp quyền trên topic, table, bucket hoặc API cần thiết. Không dùng credential admin của broker hoặc database cho connector thông thường.

### 17.2. Plugin và transform

Plugin, message transform, custom serializer và script có thể chạy code trong tiến trình đặc quyền. Chỉ cài từ nguồn tin cậy, pin version, review dependency và giới hạn quyền filesystem/network.

### 17.3. Data mapping

Kiểm tra mapping field, masking và classification. Connector không nên vô tình publish secret, password, token hoặc dữ liệu cá nhân không cần thiết.

### 17.4. Retry và dead-letter ở connector

Connector có thể có retry, offset và DLQ riêng. Theo dõi cả trạng thái connector và broker để tránh message bị mất, nhân đôi hoặc gửi vòng lặp.

### 17.5. Bridge và external integration

Bridge tới broker đối tác hoặc cloud service cần xác minh peer, TLS, authentication, ACL và data transfer scope. Không mở trust rộng giữa hai cluster chỉ vì có kết nối mạng.

## 18. Admin interface, schema registry và management API

Management plane có thể tạo topic/queue, thay ACL, thay retention, xóa dữ liệu hoặc cấu hình connector.

Các điểm cần bảo vệ:
- Web management UI.
- Admin API và CLI endpoint.
- Schema registry.
- Controller/quorum interface.
- Metrics và diagnostic endpoint.
- Connector management API.
- Backup/restore interface.

### 18.1. Tách management network

Chỉ cho phép admin từ management subnet, VPN hoặc privileged access gateway. Không chia sẻ admin endpoint với client application.

### 18.2. MFA và audit

Dùng danh tính cá nhân, MFA và approval cho thay đổi nhạy cảm. Ghi lại ai thay ACL, listener, retention, schema compatibility, connector và cluster membership.

### 18.3. Schema registry

Giới hạn ai được đăng ký, sửa hoặc xóa schema. Schema độc hại hoặc không tương thích có thể phá vỡ consumer và gây lỗi hàng loạt.

### 18.4. Metrics

Metrics có thể tiết lộ topic name, consumer group, tenant, message rate và topology. Giới hạn quyền scrape và bảo vệ dashboard.

## 19. Webhook, bridge và message-to-action

Một số hệ thống chuyển message thành webhook, email, payment request, job hoặc lệnh điều khiển. Đây là ranh giới từ dữ liệu sang hành động.

Cần kiểm tra:
- Message có được xác thực nguồn không?
- Consumer có kiểm tra authorization theo từng action không?
- URL hoặc destination có thể bị producer kiểm soát không?
- Có nguy cơ SSRF khi consumer gọi URL trong payload không?
- Có allowlist destination và egress control không?
- Có rate limit và idempotency không?
- Có audit correlation từ message tới action không?

Không cho payload không tin cậy chỉ định URL tùy ý, command, file path hoặc tên service mà consumer sẽ truy cập. Nếu nghiệp vụ cần destination động, validate theo allowlist và policy server-side.

## 20. Message confidentiality và data minimization

Message có thể được lưu trên broker, replica, DLQ, log, tracing, backup và consumer cache. Cần kiểm tra toàn bộ vòng đời dữ liệu.

Biện pháp:
- Chỉ đưa field cần thiết vào message.
- Tránh password, access token và private key.
- Dùng reference tới secret manager thay vì nhúng secret.
- Mã hóa đường truyền và storage.
- Mask payload trong log và tracing.
- Giới hạn consumer theo data classification.
- Đặt retention và deletion policy.
- Phân loại DLQ và backup như dữ liệu gốc.
- Xem xét payload encryption end-to-end khi broker không nên đọc plaintext.

TLS chỉ bảo vệ khi truyền. Encryption at rest bảo vệ storage theo mô hình key; cả hai không thay thế ACL và kiểm soát principal.

## 21. Logging, audit và monitoring

Cần kết hợp broker audit, client telemetry, connector log và consumer processing metrics.

### 21.1. Sự kiện nên thu thập

- Authentication success/failure.
- Principal connect/disconnect.
- Publish, consume và administrative operation theo policy.
- ACL, user, role và listener change.
- Topic/queue create, delete và alter.
- Consumer group/subscription change.
- Offset reset hoặc replay.
- DLQ và retry volume.
- Connector state và credential rotation.
- Replication, leader election và failover.
- Storage, disk watermark và retention cleanup.

### 21.2. Tín hiệu bất thường

- Producer mới publish vào topic nhạy cảm.
- Consumer lạ đọc topic hoặc group không thuộc workload.
- Tăng đột biến message rate hoặc message size.
- Nhiều authentication failure.
- ACL wildcard hoặc admin role mới được cấp.
- Offset reset hoặc replay ngoài lịch.
- DLQ tăng nhanh.
- Consumer lag kéo dài hoặc queue backlog tăng.
- Connector thay đổi destination hoặc credential.
- Broker listener hoặc management port mở mới.
- Audit logging bị tắt.

### 21.3. Bảo vệ log

Không ghi password, token, private key hoặc signed URL đầy đủ. Payload log cần masking theo classification. Hạn chế quyền đọc log vì message metadata cũng có thể nhạy cảm.

### 21.4. Correlation

Dùng event ID, trace ID, producer identity và consumer identity để nối một message với hành động downstream. Đồng bộ thời gian giữa broker, producer, consumer và hệ thống đích.

## 22. Quản lý thay đổi và cấu hình an toàn

Thay đổi broker có thể ảnh hưởng toàn bộ hệ thống tích hợp. Mỗi thay đổi cần owner, lý do, phạm vi và rollback plan.

Các thay đổi nhạy cảm:
- Listener, bind address và port.
- Authentication mechanism và certificate.
- ACL, role và tenant mapping.
- Topic/queue, partition và routing.
- Retention, compaction và DLQ policy.
- Replication và cluster membership.
- Schema compatibility.
- Connector, plugin và transform.
- Management endpoint và audit configuration.

Dùng infrastructure as code hoặc configuration management khi phù hợp. Theo dõi drift giữa baseline và cấu hình đang chạy. Exception cần người phê duyệt, thời hạn và bằng chứng.

## 23. Ứng phó sự cố message broker

Khi nghi ngờ broker bị truy cập trái phép, message bị giả mạo hoặc dữ liệu bị lộ:

### Bước 1: Xác nhận phạm vi

Ghi cluster, node, listener, topic/queue, principal, producer/consumer, connector, thời gian và alert liên quan.

### Bước 2: Bảo toàn bằng chứng

Thu thập broker audit, authentication log, ACL snapshot, topic metadata, connector configuration, consumer offset, DLQ và network event. Hạn chế thao tác làm mất message hoặc metadata cần điều tra.

### Bước 3: Containment

Theo incident commander:
- Thu hồi hoặc disable principal bị xâm phạm.
- Thu hẹp ACL hoặc network access.
- Tạm dừng producer/connector có dấu hiệu bị lạm dụng.
- Cô lập management endpoint nếu cần.
- Chặn destination outbound không hợp lệ.
- Bảo toàn message và offset liên quan.

### Bước 4: Đánh giá tác động

Xác định message nào được publish, consume, replay, sửa hoặc xóa. Xác định consumer đã thực hiện side effect nào, dữ liệu nào bị chuyển tiếp và tenant nào bị ảnh hưởng.

### Bước 5: Khắc phục

- Xoay credential, token và certificate.
- Sửa ACL, topic/queue policy và tenant mapping.
- Xác minh schema, producer và consumer.
- Khôi phục message hoặc offset từ nguồn tin cậy nếu cần.
- Xóa hoặc cách ly message độc hại theo quy trình.
- Vá broker, plugin và connector.
- Cập nhật monitoring và alert.

### Bước 6: Phục hồi

Chạy lại message đã được xác minh theo kế hoạch idempotency. Kiểm tra consumer lag, DLQ, replication và downstream consistency.

### Bước 7: Rút kinh nghiệm

Cập nhật inventory, trust map, access review, retention, replay procedure và policy-as-code. Thêm kiểm thử ngăn tái diễn.

## 24. Quy trình kiểm thử message broker có kiểm soát

### Bước 1: Xác nhận phạm vi

Ghi broker/cluster, environment, listener, topic/queue, principal test, producer/consumer fixture và thao tác được phép. Không publish payload phá hoại hoặc flood production.

### Bước 2: Thu thập cấu hình

Lấy listener, TLS, authentication, ACL, topic/queue metadata, retention, replication, connector và management endpoint. Ưu tiên quyền read-only.

### Bước 3: Kiểm tra network exposure

Xác minh client listener chỉ nhận nguồn được phép; management, cluster và replication port không bị expose ngoài phạm vi. Kiểm tra IPv4/IPv6 và private route.

### Bước 4: Kiểm tra authentication

Dùng principal test riêng để xác nhận client hợp lệ kết nối được và principal không hợp lệ bị từ chối. Không dùng credential thật của người khác.

### Bước 5: Kiểm tra authorization

Xác nhận producer chỉ publish vào resource được cấp; consumer chỉ consume topic/queue cần thiết; thao tác admin bị từ chối với identity ứng dụng.

### Bước 6: Kiểm tra tenant isolation

Dùng hai tenant fixture xác nhận producer/consumer của tenant A không thể đọc hoặc ghi resource của tenant B.

### Bước 7: Kiểm tra TLS

Xác minh certificate chain, hostname, TLS policy và mTLS nếu có. Kiểm tra cả client-to-broker và broker-to-broker.

### Bước 8: Kiểm tra message handling

Dùng fixture hợp lệ, schema sai và message trùng có kích thước nhỏ. Xác nhận consumer validate, idempotency và DLQ theo policy. Không đưa payload khai thác vào production.

### Bước 9: Kiểm tra retention và replay

Xác minh retention, offset và replay permission bằng topic test. Không reset offset hoặc xóa message production để thử.

### Bước 10: Kiểm tra monitoring

Tạo event test được phê duyệt để xác nhận audit, metrics, alert và correlation ID. Kiểm tra log không lưu secret hoặc payload nhạy cảm.

### Bước 11: Ghi bằng chứng

Ghi broker, principal test, resource, event ID, thời điểm, kết quả và owner. Che token, password, certificate private key và nội dung nhạy cảm.

## 25. Ví dụ lệnh kiểm tra read-only

Các lệnh dưới đây minh họa việc xem trạng thái và cấu hình trong môi trường được phê duyệt. Cú pháp phụ thuộc phiên bản và cách triển khai.

Kiểm tra trạng thái RabbitMQ node:

~~~bash
rabbitmq-diagnostics status
~~~

Liệt kê listener RabbitMQ:

~~~bash
rabbitmq-diagnostics listeners
~~~

Liệt kê user RabbitMQ:

~~~bash
rabbitmqctl list_users
~~~

Liệt kê vhost và permission metadata RabbitMQ:

~~~bash
rabbitmqctl list_vhosts
rabbitmqctl list_permissions
~~~

Liệt kê topic metadata Kafka bằng công cụ client được cấu hình read-only:

~~~bash
kafka-topics.sh --bootstrap-server broker.internal.example:9092 --list --command-config client.properties
~~~

Liệt kê consumer group Kafka:

~~~bash
kafka-consumer-groups.sh --bootstrap-server broker.internal.example:9092 --list --command-config client.properties
~~~

Kiểm tra Service trong namespace Kubernetes được phép:

~~~bash
kubectl get services,endpoints,endpointslices -n messaging
~~~

Các lệnh có thể yêu cầu quyền quản trị hoặc tiết lộ tên user, vhost, topic và topology. Dùng principal read-only, che thông tin nhạy cảm và không chạy lệnh thay đổi như delete, purge, reset-offset hoặc policy update trong bước kiểm kê.

## 26. Ví dụ thực tế: event thanh toán qua Kafka

Một nền tảng thương mại điện tử dùng Kafka để truyền event từ order service tới payment worker, notification service và analytics.

Quy trình đánh giá:

1. **Lập bản đồ:** xác định producer, broker cluster, topic, consumer group, schema registry và downstream system.
2. **Identity:** order service có principal riêng chỉ được publish vào topic order event.
3. **Consumer:** payment worker chỉ đọc topic cần thiết; analytics không được đọc topic chứa dữ liệu thanh toán nhạy cảm nếu không có mục đích.
4. **Network:** client listener và inter-broker listener được tách; management endpoint chỉ truy cập từ management network.
5. **TLS:** client và broker xác minh certificate; broker-to-broker traffic được mã hóa.
6. **Schema:** event có version, event ID, order ID và trường cần thiết; consumer validate trước khi xử lý.
7. **Replay:** payment worker dùng idempotency key để tránh xử lý thanh toán lặp.
8. **Retry/DLQ:** lỗi tạm thời được retry có giới hạn; poison message chuyển vào DLQ có ACL và retention riêng.
9. **Data minimization:** event không chứa card number hoặc secret; dữ liệu nhạy cảm được xử lý qua hệ thống chuyên trách.
10. **Monitoring:** cảnh báo producer lạ, ACL change, consumer lag, replay và DLQ tăng.
11. **Incident response:** nếu credential producer bị lộ, thu hồi principal, xác định event đã phát và đối chiếu giao dịch downstream.
12. **Kiểm thử:** dùng topic và tài khoản fixture để xác nhận producer/consumer không truy cập topic ngoài phạm vi.

Kết quả mong muốn là message chỉ được phát và nhận bởi workload có quyền, consumer xác minh dữ liệu trước side effect và luồng sự kiện có thể truy vết.

## 27. Mẫu inventory cho message broker

Ví dụ metadata minh họa:

~~~yaml
broker_id: PAYMENT-EVENTS-01
product: kafka
environment: production
owner: messaging-platform
cluster:
  nodes: managed_cluster
  client_listener: private_tls
  inter_broker_listener: private_mtls
  management_access: management_network_only
authentication:
  mechanism: workload_identity_or_sasl
  anonymous_access: disabled
authorization:
  model: topic_and_group_acl
  wildcard_permissions: prohibited_without_exception
resources:
  - name: payment.authorization-requested
    classification: confidential
    producers:
      - order-service
    consumers:
      - payment-worker
    retention: approved-policy
    schema: payment-event-v2
message_controls:
  max_size: enforced
  schema_validation: required
  idempotency: required_for_side_effects
  replay: privileged_and_audited
  dead_letter_queue: restricted
transport:
  client_tls: required
  hostname_verification: required
  broker_tls: required
storage:
  encryption_at_rest: enabled
  replication: approved
  backup: monitored
monitoring:
  auth_audit: enabled
  acl_changes: alerted
  consumer_lag: monitored
  dlq_volume: alerted
review:
  owner: messaging-platform
  date: "2027-05-01"
~~~

Các giá trị chỉ mang tính minh họa. Inventory thật cần phản ánh ACL, identity, retention, protocol và cấu hình của broker thực tế.

## 28. Những sai lầm thường gặp

**Cho rằng broker nội bộ là đáng tin:** workload nội bộ vẫn có thể bị xâm nhập; producer và consumer cần identity riêng.

**Dùng một credential toàn cluster:** khó giới hạn quyền và điều tra nguồn message.

**Cấp wildcard ACL:** producer hoặc consumer có thể tác động nhiều topic/queue hơn cần thiết.

**Chỉ bật TLS mà bỏ xác minh certificate:** client có thể kết nối tới broker giả.

**Tin tenant ID trong payload:** consumer cần xác minh tenant context từ nguồn tin cậy.

**Cho consumer thực thi nội dung message tùy ý:** message có thể gây SSRF, command execution hoặc truy cập tài nguyên ngoài phạm vi.

**Deserialize object tùy ý:** parser hoặc class loading không an toàn có thể dẫn tới thực thi code hoặc lỗi tài nguyên.

**Không chống replay và duplicate:** consumer có thể thực hiện side effect nhiều lần.

**Retry vô hạn:** poison message có thể làm nghẽn queue và downstream.

**DLQ không được bảo vệ:** DLQ có thể chứa payload nhạy cảm hoặc độc hại.

**Giữ message vô thời hạn:** tăng chi phí và mở rộng thời gian phơi lộ dữ liệu.

**Không bảo vệ management interface:** attacker có thể tạo user, thay ACL hoặc xóa topic.

**Không kiểm soát connector:** connector thường có quyền tới nhiều hệ thống và có thể trở thành đường di chuyển ngang.

**Không giám sát offset reset và replay:** dữ liệu cũ có thể được xử lý lại mà không được phát hiện.

**Log toàn bộ payload:** log và tracing có thể trở thành nơi rò rỉ dữ liệu.

## 29. Checklist rà soát message broker

- [ ] Đã kiểm kê broker, cluster, listener và phiên bản.
- [ ] Đã lập bản đồ producer, consumer, connector và downstream.
- [ ] Client, cluster, replication và management listener được tách rõ.
- [ ] Network exposure giới hạn theo source và purpose.
- [ ] IPv4, IPv6 và DNS endpoint được rà soát.
- [ ] Management UI/API chỉ truy cập từ management network.
- [ ] Mỗi producer, consumer và connector có identity riêng.
- [ ] Anonymous access bị tắt hoặc có exception được phê duyệt.
- [ ] Authentication dùng cơ chế mạnh và credential được rotation.
- [ ] ACL giới hạn action trên topic, queue, exchange, group và resource.
- [ ] Quyền publish, consume, create, alter và delete được tách.
- [ ] Tenant isolation được kiểm tra bằng principal fixture.
- [ ] TLS và certificate verification được yêu cầu theo policy.
- [ ] Broker-to-broker và replication traffic được bảo vệ.
- [ ] Schema registry có access control và compatibility policy.
- [ ] Consumer validate schema, size, type, tenant và business rule.
- [ ] Deserialization không nạp object/class tùy ý.
- [ ] Replay, duplicate và idempotency được xử lý.
- [ ] Retry có giới hạn, backoff và DLQ riêng.
- [ ] Message size, rate, quota và connection có giới hạn.
- [ ] Retention, compaction, backup và deletion đáp ứng classification.
- [ ] Connector/plugin được kiểm soát version, source và credential.
- [ ] Webhook hoặc message-to-action có allowlist destination và authorization.
- [ ] Audit ghi authentication, ACL, admin và message operation phù hợp.
- [ ] Log và tracing không lưu secret hoặc payload nhạy cảm đầy đủ.
- [ ] Có cảnh báo cho ACL change, producer/consumer lạ, replay và DLQ spike.
- [ ] Có quy trình ứng phó broker compromise và message injection.
- [ ] Owner, exception expiry và lịch review được cập nhật.

## 30. Kết luận

Message broker là điểm tích hợp trung tâm, nối producer, consumer, connector và nhiều miền dữ liệu. Attack surface gồm listener, protocol, identity, ACL, topic/queue, schema registry, message payload, replay, retry, DLQ, persistence, replication và management plane. Một quyền publish hoặc consume quá rộng có thể làm giả sự kiện, lộ dữ liệu hoặc kích hoạt hành động nghiệp vụ ngoài ý muốn.

Thiết kế an toàn cần xác thực riêng từng workload, giới hạn quyền theo resource và tenant, bảo vệ kết nối bằng TLS, validate message ở consumer và thiết kế idempotency cùng replay control. Broker, connector, DLQ, schema registry và management interface đều cần inventory, audit và owner. Kiểm thử bằng fixture giúp xác nhận producer chỉ publish, consumer chỉ consume đúng phạm vi và message không tin cậy không tạo side effect ngoài policy.

## Thuật ngữ cần nhớ

- **Message broker:** thành phần trung gian nhận, lưu hoặc định tuyến message.
- **Producer:** workload gửi message vào broker.
- **Consumer:** workload nhận và xử lý message.
- **Topic:** kênh logic để publish/subscribe hoặc lưu event.
- **Queue:** hàng đợi lưu message chờ consumer xử lý.
- **Exchange:** thành phần định tuyến message trong một số broker.
- **Routing key:** giá trị dùng để định tuyến message.
- **Consumer group:** nhóm consumer phối hợp đọc message hoặc partition.
- **ACL:** Access Control List, quy tắc giới hạn principal và action trên resource.
- **Schema registry:** dịch vụ quản lý schema và compatibility của message.
- **Replay:** đọc và xử lý lại message đã lưu.
- **Idempotency:** thuộc tính xử lý lặp mà không tạo side effect trùng.
- **Poison message:** message liên tục gây lỗi khi consumer xử lý.
- **DLQ:** Dead-letter queue, nơi lưu message không thể xử lý theo policy.
- **Consumer lag:** độ trễ hoặc lượng message consumer chưa xử lý.
- **Backpressure:** cơ chế điều tiết producer/consumer khi hệ thống quá tải.
- **mTLS:** mutual TLS, xác thực hai chiều bằng certificate.
- **Connector:** thành phần chuyển dữ liệu giữa broker và hệ thống khác.
- **Control plane:** mặt phẳng quản trị cấu hình và tài nguyên.
- **Data plane:** mặt phẳng truyền và xử lý message.

