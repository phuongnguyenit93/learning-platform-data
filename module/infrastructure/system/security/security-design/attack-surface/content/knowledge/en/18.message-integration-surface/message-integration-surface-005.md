# Queue

Queue là cơ chế lưu giữ thông điệp hoặc công việc để producer có thể gửi dữ liệu và consumer xử lý vào thời điểm phù hợp. Queue giúp tách rời các thành phần, hấp thụ tải đột biến, điều phối tác vụ nền và cho phép retry khi một dịch vụ tạm thời không sẵn sàng. Queue có thể được triển khai trong message broker tự quản lý, dịch vụ cloud managed queue, hệ thống streaming hoặc nền tảng tích hợp.

Queue là một phần đáng kể của message và integration attack surface vì thông điệp có thể chứa dữ liệu nghiệp vụ, dữ liệu cá nhân, lệnh xử lý hoặc tham chiếu tới tài nguyên nội bộ. Producer có thể gửi payload độc hại; consumer có thể xử lý message với quyền cao; broker có thể bị truy cập từ mạng ngoài; và retry, replay hoặc dead-letter queue có thể giữ dữ liệu lâu hơn dự kiến. Nếu ACL, tenant boundary hoặc schema validation yếu, một principal có thể đọc queue của hệ thống khác, giả mạo message, gây poison message, làm cạn tài nguyên hoặc kích hoạt side effect lặp lại.

Trong quản lý attack surface, queue không chỉ là tên broker hay một port. Cần kiểm kê producer, consumer, queue/topic, routing key, subscription, credential, message schema, data classification, retention, retry policy, dead-letter path, network route và quyền quản trị. Phải hiểu ai được publish, ai được consume, ai được xem metadata, ai có thể purge hoặc replay, và message có thể đi tới những hệ thống nào.

Bài học này hướng dẫn cách thiết kế queue an toàn, bảo vệ broker và control plane, xác thực producer/consumer, phân quyền theo queue và tenant, bảo vệ nội dung message, xử lý serialization và schema evolution, thiết kế retry/DLQ/idempotency, kiểm soát replay và ordering, theo dõi backlog, đồng thời kiểm thử trong phạm vi được phê duyệt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của queue trong kiến trúc message integration và attack surface.
- Phân biệt queue, topic, pub/sub, stream và work queue.
- Lập inventory producer, consumer, broker, queue, subscription và routing.
- Thiết kế authentication và authorization riêng cho từng producer/consumer.
- Giới hạn quyền publish, consume, browse, purge, configure và administer.
- Bảo vệ message confidentiality, integrity và tenant isolation.
- Xác thực schema, content type và payload trước khi xử lý.
- Thiết kế retry, visibility timeout, dead-letter queue và poison-message handling.
- Dùng idempotency, deduplication và ordering phù hợp với nghiệp vụ.
- Kiểm soát replay, retention, message size và resource exhaustion.
- Giám sát broker, queue depth, consumer lag và thay đổi cấu hình.
- Kiểm thử queue security bằng dữ liệu và identity thử nghiệm trong scope được duyệt.

## 1. Queue trong kiến trúc message integration

Queue lưu thông điệp cho tới khi consumer nhận hoặc xử lý theo semantics của nền tảng. Producer và consumer không cần hoạt động cùng thời điểm. Broker hoặc queue service chịu trách nhiệm lưu, định tuyến, phân phối và áp dụng một số chính sách như retention, acknowledgment, visibility timeout hoặc delivery retry.

Luồng tham chiếu:

~~~mermaid
flowchart LR
    P[Producer service] -->|Publish message| B[Broker / Queue]
    B -->|Deliver / poll| C[Consumer worker]
    C -->|Acknowledge| B
    C --> D[Business service / data store]
    B --> DLQ[Dead-letter queue]
    DLQ --> R[Restricted review and replay]
    I[Identity and policy] --> P
    I --> B
    I --> C
    O[Logs, metrics and audit] <-->|Events and telemetry| B
~~~

Queue có thể là một tài nguyên logic nằm trong broker hoặc một dịch vụ cloud. Trong hệ thống phân tán, một thông điệp có thể đi qua nhiều queue, topic, stream, connector hoặc dead-letter path trước khi hoàn tất. Mỗi hop tạo thêm một điểm lưu dữ liệu, một identity và một ranh giới tin cậy.

### 1.1. Queue không chỉ là transport

Một message thường biểu diễn một yêu cầu nghiệp vụ: tạo hóa đơn, gửi email, xử lý file, cập nhật tồn kho, phát sự kiện hoặc đồng bộ dữ liệu. Consumer có thể thực hiện hành động có tác động thật. Vì vậy, message cần được xem như input không tin cậy cho tới khi xác minh nguồn, schema, quyền và trạng thái nghiệp vụ.

Không giả định message đến từ broker là an toàn. Broker bảo vệ transport và delivery theo cấu hình; producer có thể bị compromise, payload có thể bị thay đổi trước khi publish hoặc consumer có thể nhận message từ nguồn không được phép.

### 1.2. Các câu hỏi cần trả lời

- Producer nào được phép gửi vào queue?
- Consumer nào được phép nhận hoặc đọc message?
- Ai có thể xem, tạo, sửa hoặc xóa queue?
- Message chứa loại dữ liệu nào và được phân loại ra sao?
- Broker lưu message trong bao lâu và ở region nào?
- Message có được mã hóa khi truyền và khi lưu không?
- Có thể replay hoặc redrive message không; ai có quyền?
- Consumer có thể gây side effect nào?
- Retry và dead-letter policy xử lý message lỗi thế nào?
- Một tenant có thể đọc hoặc ảnh hưởng message của tenant khác không?
- Queue có đường truy cập public hoặc network path ngoài inventory không?

## 2. Queue, topic, pub/sub và stream

Các nền tảng dùng thuật ngữ khác nhau. Cần xác định semantics thật của broker thay vì suy luận từ tên resource.

| Mô hình | Cách phân phối thường gặp | Điểm cần kiểm soát |
|---|---|---|
| Work queue | Một message được một consumer trong nhóm xử lý | Consumer ownership, acknowledgment và retry |
| Competing consumers | Nhiều worker cùng lấy việc từ một queue | Concurrency, duplicate delivery và fairness |
| Pub/sub topic | Một message được fan-out tới nhiều subscription | Subscription ACL và data duplication |
| Event stream | Consumer đọc theo offset hoặc position | Offset access, retention và replay |
| Request/reply | Message yêu cầu và response liên kết correlation ID | Spoofing, reply queue và correlation |
| Delayed/scheduled queue | Message được giao sau một thời điểm | Schedule privilege và retention |
| Priority queue | Message được xử lý theo mức ưu tiên | Starvation và priority abuse |

Một số broker triển khai queue và topic trong cùng một abstraction; một số dịch vụ cloud cung cấp queue và pub/sub như sản phẩm riêng. Điều quan trọng là xác định message có thể được giao cho bao nhiêu consumer, có lưu lại để replay không và ai có thể đọc lại dữ liệu.

### 2.1. Queue so với event stream

Queue công việc thường hướng tới xử lý một lần theo delivery semantics, dù duplicate vẫn có thể xảy ra. Event stream thường giữ log trong một khoảng retention và cho phép nhiều consumer đọc độc lập theo offset. Nếu dùng stream như queue, phải hiểu consumer group và offset semantics. Nếu dùng queue như event log, cần xác minh khả năng replay, retention và ordering.

### 2.2. Delivery semantics

Các thuật ngữ phổ biến:

- At-most-once: message có thể bị mất nhưng không được giao lại theo semantics đó.
- At-least-once: message được giao lại khi chưa có xác nhận; duplicate có thể xảy ra.
- Exactly-once: nền tảng có thể cung cấp bảo đảm trong phạm vi cụ thể, nhưng không tự động bảo đảm side effect end-to-end ở database hoặc hệ thống ngoài.

Thiết kế consumer nên chịu được duplicate ngay cả khi broker cung cấp cơ chế exactly-once trong một phạm vi nhất định. Database transaction, API call hoặc email gửi ra ngoài có thể không nằm trong cùng transaction của broker.

## 3. Queue inventory và data flow

Một inventory đầy đủ cần kết nối logical resource với producer, consumer và dữ liệu được truyền.

Các trường nên ghi nhận:

| Nhóm | Thông tin |
|---|---|
| Asset | Broker/queue service, account/project, region, environment |
| Resource | Queue/topic/subscription, namespace/vhost, partition |
| Owner | Business owner, platform owner, on-call team |
| Producer | Service, workload identity, publish route |
| Consumer | Service, group, subscription, service account |
| Endpoint | DNS, IP, port, protocol, private/public exposure |
| Authorization | Publish, consume, browse, purge, configure, admin |
| Message | Schema, content type, classification, maximum size |
| Delivery | Ack mode, visibility timeout, retry, ordering |
| Failure path | DLQ, redrive, quarantine, replay |
| Retention | TTL, retention period, message expiration |
| Encryption | TLS, broker at-rest key, application-level encryption |
| Network | VPC/VNet, subnet, firewall, private endpoint, egress |
| Operations | Metrics, audit, backup, restore, change history |

Không ghi credential hoặc nội dung message thật vào inventory. Dùng principal ID, secret reference, schema version và metadata đã được giảm nhạy cảm.

### 3.1. Phát hiện queue ngoài inventory

Queue có thể được tạo bởi ứng dụng, IaC, operator, console cloud, deployment script hoặc developer trong môi trường thử nghiệm. Kiểm kê nên đối chiếu:

- Broker resource catalog và queue/topic listing.
- Cloud account/project inventory.
- Broker ACL, vhost, namespace và subscription.
- Application configuration và environment variables.
- IaC repository, Helm chart và deployment manifest.
- Producer/consumer connection logs.
- Network flow logs và DNS.
- Dead-letter resource, retry queue và scheduled queue.
- Audit events và resource creation history.

Queue không có owner hoặc không còn traffic chưa chắc có thể xóa ngay; nó có thể giữ message chờ xử lý hoặc phục vụ recovery. Xác minh backlog, retention, consumer và business dependency trước khi decommission.

### 3.2. Vẽ message flow

Với mỗi luồng, ghi producer, queue, consumer, data classification, side effect, retry path và downstream destination. Nếu message đi qua nhiều queue, ghi từng hop để xác định dữ liệu được nhân bản ở đâu và identity nào có thể truy cập.

## 4. Broker và network exposure

Broker là tài sản có mức ảnh hưởng cao vì nó có thể lưu message của nhiều dịch vụ và làm điểm trung chuyển tới nhiều backend. Không expose management port hoặc protocol listener ra Internet nếu không có use case rõ ràng.

### 4.1. Listener và protocol

Các giao thức phổ biến gồm AMQP, AMQP over TLS, MQTT, Kafka protocol, STOMP, JMS provider protocol và HTTPS API của managed queue. Mỗi listener có port, authentication mechanism và semantics riêng.

Cần kiểm kê:

- Listener address/interface.
- Protocol và phiên bản.
- TLS mode và certificate.
- Authentication mechanism.
- Management/admin port.
- Public/private endpoint.
- Source network và firewall rule.
- Client connection policy.
- Broker cluster node và inter-broker communication.

Không giả định broker chỉ lắng nghe một port. Management UI, metrics endpoint, inter-broker listener và client listener có thể có exposure khác nhau.

### 4.2. Private networking

Ưu tiên private endpoint, private subnet, VPC/VNet integration hoặc network peering có giới hạn. Chỉ cho phép producer/consumer cần thiết kết nối tới listener phù hợp. Hạn chế egress từ workload tới broker và từ broker tới external integration.

Private networking không thay thế authentication. Một workload nội bộ bị compromise vẫn có thể thử kết nối tới broker nếu policy mạng cho phép.

### 4.3. Broker management plane

Management UI/API có thể tạo queue, đổi ACL, xem payload, purge message hoặc thay cấu hình cluster. Đây là quyền đặc biệt.

- Không expose management plane qua public ingress.
- Dùng SSO/MFA hoặc strong authentication nếu nền tảng hỗ trợ.
- Tách read-only monitoring khỏi broker administrator.
- Hạn chế source network.
- Audit login, ACL changes, queue deletion và purge.
- Không dùng tài khoản admin chung cho ứng dụng.
- Quản lý break-glass access và credential rotation.

### 4.4. Inter-broker và cluster traffic

Broker cluster có thể dùng listener riêng cho replication, quorum, metadata hoặc controller traffic. Các luồng này cần network segmentation và authentication riêng. Không mở inter-broker port cho client network hoặc Internet.

## 5. Producer identity và publish authorization

Producer là nguồn tạo message. Khi producer bị compromise, attacker có thể gửi payload giả, kích hoạt hành động nghiệp vụ, làm đầy queue hoặc đưa message độc hại tới consumer có quyền cao.

### 5.1. Identity riêng cho producer

Dùng workload identity hoặc service account riêng theo ứng dụng, environment và data domain. Tránh dùng chung một broker credential cho toàn bộ microservices.

Identity cần được liên kết với:

- Service/workload cụ thể.
- Environment và namespace.
- Queue/topic được phép publish.
- Protocol và listener.
- Credential source và rotation.
- Owner và mục đích nghiệp vụ.

### 5.2. Publish-only permission

Producer thường chỉ cần publish vào một tập queue/topic. Không cấp quyền consume, browse, purge, configure hoặc admin nếu không cần.

Ví dụ ma trận quyền:

| Principal | Publish | Consume | Browse | Purge/configure |
|---|---:|---:|---:|---:|
| order-api-producer | Có, queue orders.created | Không | Không | Không |
| invoice-worker | Không hoặc theo workflow | Có, queue invoice.jobs | Không | Không |
| monitoring-agent | Không | Không | Metrics/read-only status | Không |
| broker-admin | Theo nhiệm vụ quản trị | Theo nhiệm vụ | Có kiểm soát | Privileged, audited |

Tên quyền thực tế phụ thuộc broker. Cần map permission của provider vào các hành động tương đương và kiểm tra inheritance ở vhost, namespace, project hoặc account.

### 5.3. Xác minh nguồn message

Không dùng trường producer_name trong payload làm bằng chứng danh tính. Broker authentication xác minh client connection; nếu cần xác minh event origin end-to-end qua nhiều broker, cân nhắc signed message hoặc provenance metadata được bảo vệ.

Chữ ký message cần có key management, key ID, rotation và chống replay phù hợp. Không tự thiết kế thuật toán mật mã; dùng thư viện và format đã được đánh giá.

## 6. Consumer identity và consume authorization

Consumer có thể thực thi hành động quan trọng như cập nhật database, chuyển tiền, cấp quyền, gửi email hoặc xử lý file. Consumer identity cần được giới hạn quyền trên cả broker lẫn downstream system.

### 6.1. Consume-only permission

Consumer chỉ nên đọc queue/topic cần thiết. Không mặc định consumer có thể publish vào mọi queue, tạo queue mới hoặc xem toàn bộ broker. Nếu consumer cần gửi response hoặc retry, cấp quyền riêng cho destination tương ứng.

### 6.2. Downstream privilege

Một message không được phép nâng quyền của consumer. Ví dụ, consumer có quyền ghi đơn hàng không nên nhận một message bất kỳ rồi dùng field tenant_id hoặc account_id do producer gửi để ghi vào tenant khác.

Consumer cần:

1. Xác thực message theo contract và provenance.
2. Kiểm tra schema và version.
3. Xác định tenant/resource từ nguồn dữ liệu tin cậy hoặc signed context.
4. Kiểm tra quyền nghiệp vụ cho hành động.
5. Áp dụng validation và idempotency.
6. Ghi audit event.
7. Acknowledge chỉ khi trạng thái xử lý đạt điều kiện đã định.

### 6.3. Tách consumer theo trust level

Không dùng một worker có quyền đọc toàn bộ queue và truy cập mọi hệ thống nếu chỉ cần xử lý một domain. Tách consumer theo queue, data classification và downstream permission để giới hạn blast radius.

## 7. Queue ACL và tenant isolation

Queue naming convention không phải security boundary. Một queue có tên tenant-A không tự ngăn tenant-B truy cập. Cần authorization ở broker và kiểm tra tenant ở ứng dụng.

Các mô hình isolation:

- Broker/vhost/namespace riêng cho tenant.
- Queue/topic riêng với ACL theo tenant.
- Shared queue với tenant context được xác thực và policy ở consumer.
- Dedicated account/project cho workload có mức nhạy cảm cao.

Mô hình phù hợp phụ thuộc số tenant, throughput, chi phí vận hành và khả năng broker. Dù chọn mô hình nào, cần kiểm thử truy cập chéo tenant.

### 7.1. Tránh tin tenant ID trong message

Producer có thể gửi tenant_id trong body hoặc header. Consumer không nên dùng giá trị này như authority duy nhất. Ràng buộc tenant với producer identity, resource record hoặc signed event context. Nếu một producer được phép publish cho nhiều tenant, phải kiểm tra quyền tạo message cho tenant cụ thể.

### 7.2. Cross-tenant fan-out

Một topic có thể phát message tới nhiều subscription. Kiểm tra subscription filter và ACL để đảm bảo consumer của tenant A không nhận message tenant B. Filter ở broker cần được đánh giá cùng semantics và khả năng bypass; consumer vẫn cần xác minh tenant.

### 7.3. Queue creation và resource naming

Chỉ cho phép service hoặc platform role tạo queue theo namespace/prefix được cấp. Hạn chế wildcard ACL như quyền đọc/ghi mọi queue. Kiểm tra default permission của queue mới và policy inheritance.

## 8. Message confidentiality và integrity

Message có thể chứa dữ liệu cá nhân, thông tin tài chính, token, thông tin định danh hoặc payload nội bộ. Bảo vệ cần bao phủ producer-to-broker, broker storage, broker-to-consumer, DLQ, backup và log.

### 8.1. Encryption in transit

- Dùng TLS cho client-broker connection.
- Xác minh certificate chain và hostname.
- Dùng mTLS khi cần xác thực workload ở tầng kết nối.
- Quản lý CA và certificate rotation.
- Không tắt certificate verification để khắc phục lỗi.
- Bảo vệ inter-broker traffic.
- Kiểm tra TLS tới downstream connector và cloud service.

### 8.2. Encryption at rest

Managed broker hoặc self-managed broker có thể mã hóa disk, volume hoặc message storage bằng key do provider quản lý hoặc customer-managed key. Xác minh scope encryption, key policy, rotation, snapshot và backup.

Encryption at rest không ngăn principal có quyền consume đọc message. Cần ACL và audit.

### 8.3. Application-level encryption

Với payload nhạy cảm, có thể mã hóa một phần hoặc toàn bộ nội dung ở producer trước khi publish. Consumer được ủy quyền mới có key giải mã. Cách này giảm số thành phần có thể đọc plaintext nhưng làm phức tạp search, filtering, schema validation và key rotation.

Không mã hóa mù quáng metadata cần cho routing. Phân biệt metadata tối thiểu để broker định tuyến với payload nghiệp vụ; không đưa PII hoặc secret vào routing key nếu không cần.

### 8.4. Integrity và provenance

TLS bảo vệ kết nối, nhưng không chứng minh event vẫn nguyên vẹn qua mọi hop sau khi được lưu hoặc chuyển tiếp. Với workflow yêu cầu provenance, dùng signed event hoặc integrity tag theo thiết kế đã được review. Ràng buộc chữ ký với message ID, event type, schema version, issuer và thời gian; có chính sách chống replay.

## 9. Message schema và input validation

Message là input không tin cậy. Consumer cần kiểm tra schema, field, type, kích thước, encoding và business invariants trước khi thực hiện side effect.

### 9.1. Schema contract

Mỗi event nên có contract được quản lý:

- Event type/name.
- Schema version.
- Message ID.
- Producer/service identity reference.
- Created timestamp.
- Correlation/causation ID nếu cần.
- Tenant/resource reference theo policy.
- Payload schema.
- Content type/encoding.
- Idempotency key nếu nghiệp vụ yêu cầu.

Không dựa vào timestamp hoặc producer_name trong body để xác minh danh tính. Đây là metadata hỗ trợ xử lý và truy vết, cần được ràng buộc với broker identity hoặc chữ ký.

### 9.2. Validation

Consumer cần:

- Từ chối schema không hỗ trợ.
- Giới hạn message size và nesting depth.
- Kiểm tra type, range, required field và enum.
- Chuẩn hóa encoding.
- Kiểm tra identifier và reference theo allowlist.
- Không thực thi expression, template hoặc code trong payload.
- Kiểm tra URL/path nếu message chứa destination.
- Áp dụng validation nghiệp vụ trước khi ghi dữ liệu.
- Tránh log toàn bộ payload khi validation thất bại.

### 9.3. Deserialization risk

Không deserialize object format có thể khởi tạo class tùy ý hoặc thực thi gadget chain từ dữ liệu không tin cậy. Ưu tiên format dữ liệu có schema rõ ràng như JSON với validation, Avro/Protobuf hoặc format được kiểm soát. Nếu dùng native object serialization, đánh giá kỹ type allowlist và rủi ro gadget.

Schema registry giúp quản lý version và compatibility, nhưng không tự xác thực producer hoặc bảo đảm payload an toàn. Consumer vẫn phải validate và authorize.

## 10. Routing key, header và metadata

Routing key, topic name, partition key và message header có thể điều khiển nơi message được chuyển tới. Nếu client được phép đặt giá trị tùy ý, có thể xảy ra routing tới queue không dự kiến hoặc gây hot partition.

Cần:

- Dùng routing key theo allowlist hoặc mapping phía server.
- Không để payload chọn broker hostname hoặc queue tùy ý.
- Chuẩn hóa header trùng lặp và giới hạn độ dài.
- Không đặt token, password hoặc PII trong header.
- Kiểm tra partition key để tránh hot partition hoặc tenant starvation.
- Ràng buộc reply-to destination vào danh sách được phép.
- Không tin correlation ID như một cơ chế authorization.
- Audit thay đổi exchange, binding, subscription và route.

Với request/reply pattern, reply queue có thể trở thành điểm nhận dữ liệu. Xác minh caller chỉ consume reply của chính request/session được ủy quyền và không thể đặt reply-to tới endpoint tùy ý.

## 11. Retry, acknowledgment và delivery

Queue thường hỗ trợ acknowledgment hoặc delete/visibility semantics để biết message đã được xử lý. Thiết kế sai có thể làm mất message, xử lý lặp hoặc tạo vòng retry không giới hạn.

### 11.1. Acknowledgment

Với explicit ack, consumer chỉ acknowledge sau khi xử lý đạt điều kiện đã định. Nếu ack trước khi commit dữ liệu, process crash có thể làm mất message. Nếu commit xong nhưng ack thất bại, broker có thể giao lại và tạo duplicate.

Cần xác định thứ tự:

1. Receive message.
2. Validate và authorize.
3. Kiểm tra idempotency.
4. Thực hiện transaction hoặc side effect.
5. Ghi kết quả xử lý.
6. Acknowledge theo semantics của broker.

Nếu database và broker không chia sẻ transaction, dùng inbox/outbox pattern hoặc idempotent processing để quản lý failure window.

### 11.2. Visibility timeout và lease

Một số managed queue dùng visibility timeout: sau khi consumer nhận message, message tạm thời không hiển thị cho consumer khác. Nếu xử lý lâu hơn timeout, message có thể xuất hiện lại và bị xử lý đồng thời.

Đặt timeout theo processing duration, có heartbeat/extension nếu provider hỗ trợ, và bảo đảm consumer có idempotency. Không tăng timeout quá lớn để che giấu worker bị treo; cần theo dõi processing age.

### 11.3. Retry policy

Retry chỉ phù hợp với lỗi tạm thời. Phân loại:

- Transient network/service error.
- Throttling/rate limit.
- Dependency unavailable.
- Validation/schema error.
- Authorization failure.
- Permanent business rejection.
- Poison message hoặc payload không thể xử lý.

Dùng exponential backoff có jitter, giới hạn số lần retry và tổng thời gian. Không retry vô hạn lỗi validation hoặc authorization.

### 11.4. Retry amplification

Khi dependency downstream lỗi, nhiều consumer có thể retry cùng lúc và tạo tải lớn hơn. Dùng backoff, concurrency limit, circuit breaker, queue depth alert và load shedding. Xác định behavior khi retry queue bị đầy hoặc broker không thể nhận thêm message.

## 12. Dead-letter queue và poison message

Dead-letter queue (DLQ) giữ message không thể xử lý sau số lần retry hoặc theo policy. DLQ giúp tách message lỗi khỏi luồng chính, nhưng có thể trở thành kho dữ liệu nhạy cảm và điểm replay nguy hiểm.

### 12.1. DLQ security

- Áp dụng ACL riêng; chỉ role điều tra/repair được đọc.
- Mã hóa at rest và in transit.
- Đặt retention và purge policy.
- Mask payload trong dashboard và log.
- Ghi lý do dead-letter và số lần delivery.
- Giới hạn export/download.
- Audit read, delete, redrive và replay.
- Không cho producer thông thường publish trực tiếp vào DLQ nếu không cần.

### 12.2. Poison message

Poison message là message liên tục làm consumer lỗi hoặc crash. Một message có thể gây CPU/memory exhaustion, parser crash, transaction rollback hoặc kích hoạt retry loop.

Xử lý:

1. Giới hạn kích thước và độ phức tạp payload.
2. Validate schema trước business logic.
3. Phân biệt lỗi tạm thời và lỗi vĩnh viễn.
4. Giới hạn delivery count.
5. Đưa message lỗi vào quarantine/DLQ.
6. Lưu metadata điều tra đã giảm nhạy cảm.
7. Sửa producer/schema/consumer rồi mới redrive có kiểm soát.

Không tự động replay toàn bộ DLQ vào production khi chưa phân loại nguyên nhân. Một message độc hại có thể tiếp tục làm sập consumer hoặc tạo side effect lặp.

## 13. Idempotency và duplicate processing

At-least-once delivery có thể tạo duplicate. Consumer cần idempotency khi hành động có side effect như thanh toán, tạo đơn, cấp quyền hoặc gửi thông báo.

Các phương pháp:

- Message ID duy nhất và ổn định.
- Idempotency key theo business operation.
- Inbox table hoặc processed-message ledger.
- Unique constraint ở database.
- Transactional outbox/inbox pattern.
- Upsert hoặc state transition có điều kiện.
- Deduplication window theo yêu cầu nghiệp vụ.

Không dùng timestamp đơn lẻ làm idempotency key. Key cần gắn với thao tác nghiệp vụ và được lưu bền vững đủ lâu để xử lý retry/replay.

Nếu consumer gọi external API, kiểm tra API đó hỗ trợ idempotency key hay không. Nếu không, cần workflow reconciliation để phát hiện side effect có thể đã hoàn tất dù response bị mất.

## 14. Ordering, partitioning và fairness

Một số hệ thống chỉ bảo đảm thứ tự trong một queue, partition, message group hoặc session key. Không giả định thứ tự toàn cục nếu broker không cam kết.

Cần xác định:

- Ordering scope: queue, partition, key hoặc session.
- Producer concurrency và sequence.
- Consumer parallelism.
- Redelivery và retry có làm đổi thứ tự không.
- Partition key có thể bị attacker kiểm soát không.
- Một tenant có thể tạo hot partition hoặc chiếm tài nguyên không.
- Priority queue có thể gây starvation không.

Nếu nghiệp vụ cần thứ tự, dùng sequence/version ở domain object và kiểm tra tại consumer. Không dựa hoàn toàn vào thứ tự broker cho invariant nghiệp vụ quan trọng.

## 15. Replay, redrive và message retention

Replay có thể khôi phục dữ liệu hoặc xử lý lại event sau khi consumer được sửa. Nhưng replay cũng có thể lặp side effect, tái kích hoạt workflow cũ hoặc gửi dữ liệu tới consumer không còn được phép.

Cần kiểm soát:

- Ai có quyền replay/redrive.
- Nguồn message và thời gian được phép replay.
- Có thể chọn subset theo event ID/time range không.
- Consumer có idempotent không.
- Message có schema cũ hoặc dữ liệu nhạy cảm đã hết hạn không.
- Downstream destination có còn hợp lệ không.
- Có approval và audit cho replay lớn không.
- Replay rate/concurrency có giới hạn không.

Retention cần theo business purpose, legal requirement và data classification. TTL không chỉ là chi phí lưu trữ; nó ảnh hưởng khả năng replay và lượng dữ liệu có thể bị lộ nếu broker bị compromise.

## 16. Message size và resource exhaustion

Attacker có thể gửi message lớn, message có cấu trúc lồng sâu, số lượng cao hoặc payload khiến consumer tốn CPU/memory. Queue backlog có thể làm tăng disk, storage cost và thời gian phục hồi.

Kiểm soát:

- Giới hạn message size ở broker và producer.
- Giới hạn batch size và publish rate.
- Giới hạn consumer concurrency và prefetch.
- Giới hạn nesting depth và decompressed size.
- Không giải nén archive hoặc payload không giới hạn.
- Dùng quota theo principal, tenant và queue.
- Giám sát queue depth, oldest message age và storage usage.
- Thiết kế backpressure và load shedding.
- Cảnh báo khi producer rate vượt baseline.
- Có policy khi queue đạt capacity.

Nếu payload lớn, cân nhắc lưu object trong object storage với quyền truy cập riêng và gửi reference đã xác thực qua queue. Reference phải được kiểm tra owner, tenant, expiry và quyền tải; không gửi signed URL dài hạn hoặc credential trong message.

## 17. Queue và SSRF/command injection ở consumer

Consumer có thể sử dụng dữ liệu message để gọi URL, truy cập file, chạy lệnh hoặc chọn integration. Nếu payload điều khiển destination hoặc command, consumer có thể trở thành confused deputy với quyền mạng và hệ thống rộng.

Rủi ro:

- URL/callback target do message cung cấp.
- File path hoặc object key không được kiểm tra.
- Shell command được ghép từ payload.
- Template/expression được đánh giá từ message.
- Routing tới private IP hoặc cloud metadata endpoint.
- Dynamic plugin/integration được chọn từ message.
- Redirect từ upstream sang destination ngoài allowlist.

Biện pháp:

- Dùng destination registry/allowlist phía server.
- Không shell out với dữ liệu message; nếu bắt buộc, dùng API an toàn và argument binding.
- Chuẩn hóa path và ngăn traversal.
- Giới hạn egress của consumer.
- Chặn metadata endpoint và private ranges không được phép.
- Xác minh object ownership trước khi tải file.
- Giới hạn redirect, timeout và response size.
- Không để message thay đổi credential hoặc identity của consumer.

## 18. Queue administration và configuration security

Control plane quản lý queue, binding, subscription, retention, encryption, ACL và broker cluster. Người có quyền quản trị có thể đọc dữ liệu, xóa message, thay routing hoặc mở listener.

### 18.1. RBAC và privileged access

- Tách broker admin, queue owner, operator, monitoring và application role.
- Dùng SSO/MFA cho management plane nếu hỗ trợ.
- Giới hạn create/delete/purge/configure theo namespace/vhost/project.
- Dùng just-in-time privilege cho thao tác nhạy cảm.
- Audit role assignment và permission changes.
- Quản lý break-glass access và review sau sử dụng.
- Không dùng admin credential trong ứng dụng.

### 18.2. Infrastructure as Code

Quản lý queue, ACL, retention, DLQ và network policy bằng IaC giúp review và drift detection. Pipeline chỉ nên có quyền trên resource/environment được giao.

Review các thay đổi:

- Public/private endpoint.
- Queue/topic creation và deletion.
- Producer/consumer ACL.
- DLQ/redrive policy.
- Retention, encryption và key.
- Broker version và listener.
- Cross-account subscription.
- IAM role và secret reference.

Không để pull request từ nguồn không tin cậy chạy pipeline với quyền production.

### 18.3. Default configuration

Tắt anonymous access, guest/default credential và management listener không cần thiết. Xác minh quyền mặc định của queue mới, policy inheritance và behavior khi queue được tạo động. Không giả định resource mới tự động kế thừa policy an toàn.

## 19. Cloud managed queue và integration

Managed queue giảm gánh nặng vận hành broker nhưng không loại bỏ trách nhiệm về identity, data scope, network, retention và consumer logic.

Cần kiểm tra:

- Resource policy và IAM role.
- Public endpoint hoặc private endpoint.
- Queue URL/ARN/resource identifier.
- Server-side encryption và KMS key policy.
- Producer send permission và consumer receive/delete permission.
- Visibility timeout, retention và redrive policy.
- Cross-account access và subscription policy.
- Dead-letter queue ACL.
- Cloud audit trail và data event logging.
- VPC endpoint policy và DNS.
- Service quota và throttling behavior.

Không cấp quyền wildcard trên mọi queue nếu workload chỉ cần một queue. Với cloud queue, quyền receive và delete thường khác nhau; quyền quản trị resource cũng khác quyền gửi/nhận message.

### 19.1. Cross-account và cross-project

Cross-account subscription hoặc queue policy cần xác định cả principal bên gửi, principal bên nhận và resource owner. Kiểm tra trust policy, external ID nếu áp dụng, resource policy và khả năng một account khác publish hoặc consume ngoài ý muốn.

### 19.2. KMS và encryption

Khi dùng customer-managed key, producer/consumer hoặc service principal có thể cần quyền encrypt/decrypt theo semantics của provider. Giới hạn key policy theo resource và service. Không cấp decrypt rộng chỉ để sửa lỗi permission; xác định principal và operation thực sự cần.

## 20. Kubernetes và containerized consumers

Producer/consumer có thể chạy trong Deployment, StatefulSet, Job hoặc serverless worker. Queue credential và network egress cần gắn với workload identity.

Kiểm soát:

- Service account riêng cho từng workload.
- Workload identity thay cho access key dài hạn nếu hỗ trợ.
- Secret chỉ mount vào container cần dùng.
- RBAC hạn chế đọc Secret và sửa ConfigMap.
- NetworkPolicy giới hạn egress tới broker và dependency.
- Container non-root, filesystem read-only khi phù hợp.
- Resource requests/limits và concurrency limit.
- Graceful shutdown để không mất message đang xử lý.
- Checkpoint và local spool được bảo vệ.
- Image được scan, pin và cập nhật theo policy.
- Audit thay đổi queue name, endpoint, credential và consumer group.

Không ghi message payload hoặc credential vào stdout/stderr nếu log collector chuyển dữ liệu sang hệ thống khác. Khi worker bị compromise, giới hạn quyền broker và downstream để tránh lan sang queue khác.

## 21. Message schema registry và software supply chain

Schema registry, serializer, deserializer, connector plugin và broker extension là một phần của integration attack surface.

Cần:

- Chỉ tin schema registry endpoint được cấu hình.
- Xác thực client khi truy cập schema.
- Hạn chế quyền publish schema mới.
- Review compatibility và data classification.
- Pin version serializer/deserializer và connector.
- Scan dependency và image.
- Kiểm soát plugin được cài vào broker/worker.
- Không tải plugin hoặc schema từ URL do message chỉ định.
- Audit schema deletion, compatibility override và version rollback.
- Kiểm thử consumer với schema cũ, mới và malformed.

Schema compatibility không đồng nghĩa security compatibility. Một field mới có thể làm lộ dữ liệu hoặc kích hoạt logic nguy hiểm dù schema vẫn tương thích kỹ thuật.

## 22. Logging, audit và monitoring

Queue observability cần cho biết message đang đi đâu, ai publish/consume và consumer xử lý thế nào mà không lưu payload nhạy cảm ngoài mục đích.

Nên ghi:

- Broker, queue/topic, subscription và environment.
- Producer/consumer principal reference.
- Message ID, correlation ID và schema version.
- Publish/delivery/ack/retry/dead-letter result.
- Queue depth và oldest message age.
- Consumer lag, processing duration và error category.
- ACL/configuration change.
- Purge, replay, redrive và retention change.
- TLS/authentication failure.
- Resource creation/deletion và admin activity.

Không ghi mặc định:

- Password, token, API key hoặc private key.
- Full message body.
- PII, payment data hoặc secret.
- Signed URL/callback credential.
- Payload nhạy cảm trong exception hoặc DLQ dashboard.

Dùng masking, sampling, structured logging và access control. Nếu cần lưu payload phục vụ điều tra, phải có policy, encryption, retention và quyền truy cập riêng.

### 22.1. Metrics hữu ích

| Chỉ số | Ý nghĩa |
|---|---|
| Queue depth | Số message đang chờ |
| Oldest message age | Tuổi message lâu nhất chưa xử lý |
| Publish rate | Tốc độ producer gửi message |
| Delivery/consume rate | Tốc độ consumer nhận và xử lý |
| Consumer lag | Khoảng cách giữa message được tạo và xử lý |
| Redelivery count | Số lần message được giao lại |
| DLQ ingress rate | Tốc độ message chuyển vào DLQ |
| Processing error rate | Tỷ lệ lỗi theo consumer/event type |
| Ack latency | Thời gian từ nhận tới xác nhận |
| Broker storage usage | Dung lượng lưu message |
| Connection/auth failures | Lỗi kết nối hoặc xác thực |
| Quota/throttle events | Số request bị giới hạn |
| Replay/redrive volume | Khối lượng xử lý lại |
| ACL/config drift | Thay đổi policy ngoài baseline |

Đặt ngưỡng theo SLO và business workload. Queue depth cao có thể là batch bình thường; oldest message age và consumer lag thường giúp phân biệt backlog nguy hiểm với tải tăng có kiểm soát.

## 23. Ví dụ: xử lý đơn hàng bất đồng bộ

Một order API nhận request từ người dùng, ghi đơn hàng vào database và phát event orders.created. Một inventory worker consume event để giữ hàng; một notification worker gửi email. Mỗi worker có quyền riêng và retry policy khác nhau.

| Thành phần | Quyền | Kiểm soát |
|---|---|---|
| order-api | Publish orders.created | Identity riêng, schema validation, quota |
| orders-created queue/topic | Lưu event đơn hàng | TLS, encryption at rest, retention |
| inventory-worker | Consume event, cập nhật inventory | Consume-only broker permission, database role riêng |
| notification-worker | Consume event, gửi notification | Không có quyền inventory |
| inventory DLQ | Giữ message lỗi | ACL riêng, retention và audit |
| notification DLQ | Giữ message lỗi | Tách quyền, masking payload |
| replay operator | Redrive sau khi sửa lỗi | Approval, rate limit và audit |

Luồng tham chiếu:

1. API xác thực user và kiểm tra quyền tạo đơn.
2. API ghi đơn và outbox event trong transaction phù hợp.
3. Publisher đọc outbox và gửi event có message ID ổn định.
4. Broker xác thực producer và kiểm tra publish permission.
5. Inventory worker consume, validate schema và kiểm tra event ID đã xử lý chưa.
6. Worker thực hiện giữ hàng idempotent rồi acknowledge.
7. Notification worker chỉ dùng event cần thiết để gửi email; không có quyền đọc database inventory.
8. Message lỗi vượt retry budget được chuyển vào DLQ.
9. Operator điều tra bằng metadata đã masking, sửa nguyên nhân và redrive có kiểm soát.

Nếu notification worker bị compromise, ACL ngăn nó đọc queue khác và downstream permission không cho phép sửa inventory. Nếu event bị gửi lại, idempotency ngăn giữ hàng hai lần.

## 24. Mẫu hồ sơ kiểm soát queue

YAML sau minh họa inventory cho một queue xử lý công việc. Các giá trị cần thay bằng cấu hình đã xác minh.

~~~yaml
message_queue:
  id: orders-created
  owner: commerce-platform-team
  environment: production
  broker:
    type: managed_or_self_hosted
    endpoint_ref: private-broker-endpoint
    public_access: forbidden
    tls: required
    encryption_at_rest: required
  resource:
    kind: queue_or_topic
    name: orders.created
    namespace_or_vhost: commerce
    retention: policy_defined
    max_message_size: policy_defined
    ordering_scope: policy_defined
  producers:
    - principal: order-api
      permission: publish_only
      schema: orders-created-v1
  consumers:
    - principal: inventory-worker
      permission: consume_only
      downstream_scope: inventory-reservation
    - principal: notification-worker
      permission: consume_only
      downstream_scope: notification-send
  message:
    classification: confidential
    schema_validation: required
    producer_provenance: verified
    tenant_binding: required
    log_payload: false
  delivery:
    acknowledgement: after_durable_processing
    retry_limit: policy_defined
    backoff: exponential_with_jitter
    idempotency: required
    poison_message_handling: dead_letter
  dead_letter:
    resource: orders-created-dlq
    access: restricted
    retention: policy_defined
    replay: approval_and_audit
  network:
    private_connectivity: required
    producer_allowlist: explicit
    consumer_allowlist: explicit
  administration:
    queue_admin: privileged_role_only
    purge_permission: restricted
    config_as_code: required
    audit_changes: true
  review:
    last_verified: "2026-11-28"
    test_suite: queue-security
~~~

Các trường như endpoint_ref, downstream_scope và producer_provenance là metadata kiểm soát tham chiếu, không phải schema chuẩn của một broker. Cần ánh xạ sang IAM, ACL, resource policy, broker config và application logic tương ứng.

## 25. Kiểm thử queue trong phạm vi được duyệt

Kiểm thử dùng broker, queue, producer/consumer identity và message tổng hợp được cấp. Không publish payload thử nghiệm vào queue production hoặc partner nếu chưa có scope rõ ràng; không purge, replay hoặc redrive dữ liệu thật khi chưa có kế hoạch được phê duyệt.

### 25.1. Inventory và network

- Liệt kê broker listener, queue/topic, subscription và DLQ.
- Xác minh public/private exposure theo baseline.
- Kiểm tra management port và metrics endpoint.
- Xác minh producer/consumer chỉ kết nối qua network path được phép.
- Kiểm tra TLS certificate và hostname.
- Đối chiếu resource cloud, DNS và firewall.

### 25.2. Authentication và authorization

- Producer hợp lệ chỉ publish vào queue được cấp.
- Producer không có quyền consume hoặc purge.
- Consumer chỉ đọc queue/topic cần thiết.
- Consumer không thể quản trị broker hoặc đọc queue khác.
- Identity hết hạn hoặc sai certificate bị từ chối.
- Cross-account/cross-tenant access bị từ chối ngoài policy.
- Kiểm tra quyền tạo queue mới và thay đổi ACL.

### 25.3. Message validation và tenant isolation

- Message sai schema/version phải bị từ chối hoặc quarantine.
- Payload vượt size limit bị từ chối.
- Header/routing key không hợp lệ không chuyển tới destination ngoài allowlist.
- Tenant ID bị thay đổi không cho phép truy cập tenant khác.
- URL/path trong payload không tạo SSRF hoặc traversal.
- Deserialization không thực thi type/class không được phép.
- Secret/PII không xuất hiện trong log hoặc dashboard.

### 25.4. Delivery, retry và DLQ

- Kiểm tra duplicate delivery và idempotency.
- Mô phỏng consumer crash trước/sau acknowledgment trong môi trường test.
- Xác minh visibility timeout và lease behavior.
- Lỗi tạm thời retry theo backoff và giới hạn.
- Poison message chuyển vào DLQ sau ngưỡng.
- DLQ chỉ principal được phép mới đọc/redrive.
- Replay không tạo side effect trùng.
- Kiểm tra retention và purge theo policy.

### 25.5. Resource exhaustion và operations

- Kiểm tra publish rate, concurrency và quota trong giới hạn test.
- Xác minh queue depth/oldest age alert.
- Kiểm tra backpressure khi consumer chậm.
- Xác minh broker storage quota và disk alert.
- Kiểm tra role không được phép không thể purge hoặc xóa queue.
- Xác minh audit ghi nhận replay, redrive, ACL và config change.
- Kiểm tra IaC drift và pipeline permission.

### 25.6. Điều kiện dừng

Dừng kiểm thử nếu message tới consumer hoặc queue ngoài scope, payload có dữ liệu thật không được phép, side effect nghiệp vụ xảy ra ngoài dự kiến, queue backlog tăng vượt ngưỡng hoặc broker bị suy giảm. Ghi broker/queue ID, principal, message ID thử nghiệm, thời điểm và kết quả; không ghi credential hoặc full payload. Báo đầu mối theo Rules of Engagement.

## 26. Sai lầm thường gặp

**Dùng chung credential cho mọi producer và consumer.** Một workload bị compromise có thể đọc hoặc gửi vào nhiều queue. Tách identity và ACL theo chức năng.

**Cho rằng message từ broker là đáng tin.** Producer có thể bị compromise và payload vẫn là input không tin cậy. Validate, authenticate provenance và authorize business action.

**Coi queue name là ranh giới tenant.** Tên queue không ngăn truy cập. Dùng ACL và tenant binding ở consumer.

**Cấp quyền admin cho worker.** Consumer chỉ cần nhận message nhưng có thể purge hoặc cấu hình broker. Giới hạn quyền theo hành động.

**Không xác thực schema hoặc deserialize object tùy ý.** Payload có thể làm crash hoặc thực thi logic không mong muốn. Dùng schema rõ ràng và validation.

**Retry vô hạn.** Poison message có thể tạo vòng lặp và làm đầy broker. Giới hạn retry, backoff và DLQ.

**Acknowledge trước khi commit side effect.** Process crash có thể làm mất công việc. Xác định ack order và dùng inbox/outbox khi phù hợp.

**Giả định exactly-once end-to-end.** Side effect ở database hoặc external API có thể lặp. Thiết kế idempotency và reconciliation.

**Replay toàn bộ DLQ mà không điều tra.** Message lỗi có thể tiếp tục gây sự cố hoặc lặp side effect. Phân loại, sửa nguyên nhân và redrive có kiểm soát.

**Không giới hạn message size và publish rate.** Payload lớn hoặc flood có thể làm cạn storage và CPU. Áp quota, backpressure và size limit.

**Đưa token hoặc PII vào message header/log.** Dữ liệu có thể xuất hiện trong nhiều hệ thống quan sát. Mask và tối thiểu hóa metadata.

**Cho consumer chọn URL hoặc command từ payload.** Worker có thể trở thành SSRF hoặc command execution path. Dùng allowlist và API an toàn.

**Không bảo vệ DLQ.** DLQ có thể chứa payload nhạy cảm và dữ liệu lỗi. Dùng ACL, retention và audit riêng.

**Bỏ qua management plane.** Kẻ có quyền admin có thể đọc, xóa hoặc định tuyến message. Bảo vệ SSO/MFA, RBAC và change audit.

**Coi managed queue là tự động an toàn.** IAM, resource policy, KMS, network endpoint và consumer logic vẫn cần được kiểm soát.

## 27. Quy trình rà soát queue

Một vòng rà soát có thể thực hiện theo trình tự:

1. Liệt kê broker, queue/topic, subscription, DLQ, retry queue và scheduled queue.
2. Ghi owner, producer, consumer, environment, region và business purpose.
3. Vẽ data flow từ producer tới consumer và các downstream side effect.
4. Phân loại message data, schema, size, retention và encryption.
5. Rà soát listener, public/private endpoint, network path và TLS.
6. Kiểm tra producer/consumer identity, ACL, resource policy và cross-account trust.
7. Xác minh tenant isolation, routing key, reply-to và header trust.
8. Kiểm tra schema validation, deserialization, URL/path handling và payload limits.
9. Đánh giá ack, visibility timeout, retry, backoff, DLQ, idempotency và ordering.
10. Kiểm tra replay/redrive, retention, purge và quyền quản trị.
11. Rà soát KMS, secret, IaC pipeline, broker plugin và schema registry.
12. Kiểm tra metrics, logs, audit, backlog alert và resource quota.
13. Thực hiện controlled tests với identity và message tổng hợp trong scope được duyệt.
14. Ghi phát hiện, bằng chứng, Owner, mức ưu tiên và thời hạn khắc phục.
15. Cập nhật attack surface inventory khi producer, consumer, queue, route hoặc data scope thay đổi.

Mỗi queue cần có owner, purpose, producer/consumer identity, ACL, data classification, schema, network exposure, retention, retry/DLQ policy, idempotency behavior và evidence kiểm thử. Khi inventory được đối chiếu với broker configuration, cloud IAM, application code và telemetry, tổ chức có thể phát hiện queue ngoài kiểm soát, ngăn truy cập chéo tenant và giảm tác động của message độc hại hoặc backlog bất thường.

## Kết luận

Queue giúp các dịch vụ giao tiếp bất đồng bộ nhưng cũng tạo ra kênh lưu trữ và phân phối dữ liệu có thể kích hoạt side effect ở consumer. Bảo vệ queue cần kiểm kê producer, consumer, broker, resource, routing và data flow; dùng identity riêng với publish/consume permission tối thiểu; giới hạn network exposure; bảo vệ message bằng TLS, encryption at rest và validation; áp dụng tenant isolation; thiết kế retry, acknowledgment, DLQ và idempotency; đồng thời kiểm soát replay, retention, message size và quyền quản trị. Message cần được xử lý như input không tin cậy ngay cả khi đã qua broker. Khi queue inventory được duy trì cùng ACL, schema, failure path và telemetry, tổ chức có thể giảm rò rỉ dữ liệu, xử lý lặp, poison message và lạm dụng integration surface.
