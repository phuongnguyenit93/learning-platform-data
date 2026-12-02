# Topic

Topic là một điểm định tuyến và lưu trữ logic trong hệ thống messaging theo mô hình publish/subscribe. Producer gửi message tới topic; broker tiếp nhận, lưu hoặc phân phối message; consumer đăng ký nhận message theo subscription hoặc consumer group. Topic giúp các dịch vụ trao đổi dữ liệu bất đồng bộ và giảm phụ thuộc trực tiếp, nhưng cũng tạo ra bề mặt tấn công mới: ai có thể publish, ai có thể subscribe, dữ liệu được giữ bao lâu, consumer nào có thể replay, message được xác thực ra sao và topic có bị chia sẻ sai giữa tenant hoặc môi trường hay không.

**Topic** là tên hoặc tài nguyên logic đại diện cho một luồng message trong hệ thống pub/sub. Tùy nền tảng, topic có thể có partition, subscription, retention, compaction, schema, policy và ACL riêng. Trong một số broker, thuật ngữ topic có ý nghĩa khác; ví dụ RabbitMQ có topic exchange nhận routing key rồi định tuyến message tới queue, trong khi Kafka dùng topic làm log phân vùng được consumer đọc theo offset. Khi kiểm kê, cần ghi semantics thực tế của broker thay vì giả định mọi nền tảng vận hành giống nhau.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê topic giúp xác định dữ liệu nào đi qua hệ thống messaging, producer và consumer nào có quyền, message được route tới đâu, subscription nào lưu hoặc phát lại dữ liệu và ai có thể thay đổi cấu hình. Mục tiêu là giữ đúng ranh giới dữ liệu, ngăn publish/subscribe trái phép, giảm nguy cơ giả mạo hoặc phát lại message và kiểm soát vòng đời của dữ liệu trên broker cùng các hệ thống tích hợp.

## 1. Topic nằm ở đâu trong kiến trúc messaging?

Một hệ thống messaging thường có producer, broker, topic, subscription hoặc consumer group và consumer. Có thể có nhiều broker node, partition, replication, schema registry, connector, stream processor và dead-letter topic.

Các thành phần thường gặp:

- **Producer:** ứng dụng hoặc dịch vụ tạo và publish message.
- **Broker:** tiếp nhận, xác thực, lưu trữ và phân phối message.
- **Topic:** luồng message logic được producer ghi vào và consumer đọc theo policy.
- **Partition:** phần chia của topic để tăng throughput và khả năng song song; trong một số nền tảng thứ tự chỉ được bảo đảm trong từng partition.
- **Subscription:** cấu hình nhận message của một consumer hoặc nhóm consumer trong dịch vụ pub/sub.
- **Consumer group:** nhóm consumer phối hợp đọc topic; cơ chế phân phối và offset phụ thuộc broker.
- **Offset/cursor:** vị trí consumer đã đọc hoặc xác nhận trong luồng.
- **Schema registry:** nơi quản lý schema và compatibility của message.
- **Connector/bridge:** thành phần chuyển message giữa broker, database, cloud service hoặc hệ thống bên ngoài.
- **Dead-letter topic/queue:** nơi chuyển message không thể xử lý sau các lần thử theo policy.
- **Control plane:** API hoặc console để tạo topic, subscription, ACL, retention và cấu hình broker.

### Luồng khái niệm

~~~~mermaid
flowchart LR
    P["Producer"] --> A["Authentication / ACL"]
    A --> T["Topic / partitions"]
    T --> S["Subscription / consumer group"]
    S --> C["Consumer"]
    C --> D["Database / downstream service"]
    T --> R["Retention / replay"]
    C --> X["Retry / dead-letter topic"]
    G["Admin / IaC / control plane"] --> T
    G --> S
    SR["Schema registry"] -. "schema validation" .-> P
    SR -. "schema lookup" .-> C
    classDef identity fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef messaging fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef data fill:#eaf7ef,stroke:#43845a,color:#17452a
    class P,A,G identity
    class T,S,R,X,SR messaging
    class C,D data
~~~~

Đây là sơ đồ khái niệm. Nền tảng thực tế có thể gộp broker và topic, dùng queue thay cho subscription, hoặc quản lý schema theo cách khác. Inventory cần ghi rõ đường đi của message, nơi lưu, nơi kiểm tra quyền và những hệ thống nhận bản sao.

## 2. Topic và queue: phân biệt để kiểm kê đúng

Topic và queue đều là cấu trúc messaging nhưng semantics có thể khác:

| Mô hình | Cách phân phối phổ biến | Câu hỏi bảo mật |
|---|---|---|
| Pub/sub topic | Một message có thể được phân phối tới nhiều subscription | Ai được tạo subscription và nhận bản sao? |
| Work queue | Message thường được một consumer trong nhóm xử lý | Ai có thể đọc, acknowledge, retry hoặc xóa message? |
| Kafka-style topic | Message được ghi vào log có partition và consumer đọc theo offset | Ai có thể đọc từ offset cũ, thay đổi retention hoặc reset offset? |
| RabbitMQ topic exchange | Exchange match routing key với binding pattern rồi định tuyến tới queue | Ai có thể publish vào exchange và tạo binding pattern rộng? |
| Cloud Pub/Sub topic | Topic phân phối message tới các subscription được cấu hình | Ai có thể publish, subscribe, attach subscription hoặc export? |

Không nên chỉ dựa vào tên resource. Trong RabbitMQ, topic exchange không phải một log topic kiểu Kafka; dữ liệu được giữ ở queue đích theo queue policy. Với dịch vụ cloud, topic và subscription thường là hai tài nguyên IAM riêng. Sự khác biệt này ảnh hưởng trực tiếp tới retention, replay, quyền đọc và cách thu hồi dữ liệu.

## 3. Topic là một trust boundary

Topic thường kết nối nhiều ứng dụng không cùng vòng đời, owner hoặc mức tin cậy. Một producer có thể gửi message tới nhiều consumer mà không biết đầy đủ hệ thống nhận. Consumer có thể xử lý dữ liệu được tạo bởi một dịch vụ khác, hoặc một connector có thể chuyển message sang môi trường bên ngoài.

Các rủi ro:

- Producer không được phép publish vào topic nhạy cảm.
- Consumer đăng ký subscription hoặc consumer group ngoài phạm vi.
- Một topic dùng chung trộn dữ liệu nhiều tenant.
- Consumer tin payload hoặc header mà không xác minh.
- Message chứa credential, dữ liệu cá nhân hoặc thông tin nghiệp vụ vượt quá nhu cầu.
- Retention hoặc replay khiến dữ liệu đã xóa ở database vẫn tồn tại trên broker.
- Consumer group hoặc offset bị thay đổi làm message được xử lý lại.
- Dead-letter topic trở thành nơi lưu dữ liệu nhạy cảm không được bảo vệ.
- Connector hoặc bridge chuyển dữ liệu sang hệ thống không có cùng policy.
- Admin có quyền thay đổi ACL, retention hoặc schema mà không có review.

Topic phải được xem như một tài nguyên dữ liệu và một điểm vào của ứng dụng. Việc broker đã xác thực producer không đồng nghĩa consumer có thể tin mọi trường trong message; xác thực nguồn và xác minh nội dung là hai kiểm soát khác nhau.

## 4. Thiết kế tên topic và phân loại dữ liệu

Tên topic nên giúp nhận biết domain, ứng dụng, môi trường, mức dữ liệu và mục đích mà không tiết lộ thông tin bí mật. Quy ước tên không thay thế ACL, nhưng giúp phát hiện nhầm lẫn và quản lý inventory.

Ví dụ quy ước:

~~~~text
prod.billing.invoice-events.v1
staging.identity.audit-events.v2
prod.catalog.product-updates.v3
~~~~

Tên trên chỉ minh họa cấu trúc. Tránh đưa email, customer ID, token hoặc dữ liệu cá nhân vào tên topic.

### Thông tin cần ghi cho mỗi topic

- Domain hoặc bounded context sở hữu dữ liệu.
- Môi trường: development, test, staging hay production.
- Data classification: public, internal, confidential, restricted.
- Producer và consumer dự kiến.
- Schema và version.
- Retention, compaction hoặc expiry policy.
- Subscription, consumer group và DLQ liên quan.
- Tenant scope và quy tắc partition key.
- Owner, mục đích và thời hạn nếu là topic tạm.

### Phân loại trước khi tạo topic

Xác định message có chứa dữ liệu cá nhân, thông tin thanh toán, credential, audit event, dữ liệu định danh, dữ liệu nội bộ hay nội dung công khai. Phân loại cả header, key, metadata, schema field và payload. Một message có thể không chứa dữ liệu nhạy cảm trong body nhưng lại để lộ tenant, user hoặc loại giao dịch qua key và header.

## 5. Quyền publish và subscribe

Hai hành động cốt lõi là publish/write và subscribe/read. Cần phân biệt quyền sử dụng dữ liệu với quyền quản trị tài nguyên.

### Producer

Producer thường cần:

- Kết nối tới broker hoặc endpoint được phép.
- Xác thực bằng identity riêng.
- Quyền publish vào đúng topic hoặc exchange.
- Quyền sử dụng schema cần thiết nếu có schema registry.
- Quyền tạo message theo quota và policy.

Producer thông thường không cần quyền tạo/xóa topic, thay retention, đọc message hoặc quản trị broker.

### Consumer

Consumer thường cần:

- Quyền đọc đúng topic hoặc subscription.
- Quyền sử dụng consumer group/subscription tương ứng.
- Quyền acknowledge hoặc commit offset theo semantics broker.
- Quyền đọc schema cần thiết.
- Quyền ghi vào DLQ hoặc retry destination nếu được thiết kế.

Consumer không mặc nhiên cần quyền publish vào mọi topic hoặc thay đổi ACL.

### Tách quyền theo nhiệm vụ

| Vai trò | Quyền tối thiểu dự kiến | Quyền cần tránh nếu không có nhu cầu |
|---|---|---|
| Producer service | Write topic được chỉ định | Read toàn cluster, create/delete topic |
| Consumer service | Read topic/subscription và group cần thiết | Write topic khác, alter retention |
| Schema client | Read schema; đăng ký schema nếu được giao | Delete schema hoặc sửa policy toàn registry |
| Connector | Read/write đúng nguồn và đích | Admin toàn broker và mọi topic |
| Operator | Quản trị theo phạm vi được giao | Dùng identity ứng dụng có quyền admin |
| Auditor | Đọc metadata, ACL và audit log | Đọc payload nhạy cảm nếu không cần |

## 6. ACL theo broker và scope của quyền

Mỗi broker có mô hình authorization khác nhau. Inventory cần ghi cả principal, resource, operation, pattern và scope.

### Kafka-style broker

Các quyền thường gặp có thể gồm Read, Write, Describe, Create, Delete, Alter, AlterConfigs và các quyền quản trị cluster hoặc transactional ID. Consumer còn cần quyền trên consumer group; quyền topic Read riêng có thể chưa đủ để consumer hoạt động nếu group permission bị thiếu.

Điểm cần rà soát:

- ACL gắn cho topic cụ thể hay pattern rộng?
- Principal có wildcard resource hoặc prefix match không?
- Consumer group có scope theo ứng dụng không?
- Ai có thể tạo topic hoặc thay cấu hình?
- Ai có thể reset offset hoặc xóa topic?
- Quyền transactional ID và idempotent producer có được giới hạn không?
- Có ACL cho cluster resource hoặc delegation token quá rộng không?

### RabbitMQ

RabbitMQ thường dùng virtual host, user permissions và topic permissions. Permissions có thể phân biệt configure, write và read trên resource; topic permissions còn có thể giới hạn routing key hoặc binding key theo pattern.

Điểm cần rà soát:

- User chỉ truy cập virtual host cần thiết.
- Configure permission không cấp rộng cho producer thông thường.
- Write permission giới hạn exchange cần publish.
- Read permission giới hạn queue cần consume.
- Topic permission không dùng pattern quá rộng.
- Management plugin/API không mở cho ứng dụng thông thường.
- Federation, shovel và plugin có quyền riêng được kiểm soát.

### Cloud pub/sub service

IAM có thể tách quyền publish topic, consume subscription, attach subscription, create subscription, update policy và quản trị project. Kiểm tra cả policy ở topic, subscription, project và organization; quyền kế thừa từ cấp cao hơn có thể rộng hơn policy cục bộ.

Không giả định tên role hoặc operation giống nhau giữa các provider. Dùng permission model của dịch vụ cụ thể và xác minh effective access sau khi tính cả policy kế thừa.

## 7. Wildcard, prefix và quyền subscription rộng

Wildcard và pattern tiện cho vận hành nhưng có thể vô tình mở quyền trên topic mới hoặc topic thuộc domain khác.

Các mẫu cần review:

- Quyền publish vào mọi topic trong cluster.
- Quyền subscribe mọi topic theo prefix chung.
- RabbitMQ topic permission dùng pattern khớp routing key quá rộng.
- IAM role có thể consume mọi subscription trong project.
- Group hoặc service identity dùng chung giữa nhiều môi trường.
- Quyền create subscription cho phép tạo bản sao message mới ngoài inventory.

### Biện pháp

- Ưu tiên ACL theo topic hoặc subscription cụ thể.
- Nếu dùng prefix, tách prefix theo ứng dụng, môi trường và domain.
- Kiểm tra quyền hiệu lực đối với topic được tạo trong tương lai.
- Hạn chế quyền tạo subscription và binding.
- Không dùng cùng principal cho dev, staging và production.
- Ghi nhận ngoại lệ wildcard với owner, lý do và expiry.

Quyền tạo subscription có thể quan trọng ngang quyền đọc subscription. Trong hệ thống pub/sub, một consumer được phép tạo subscription mới có thể tạo một bản sao message độc lập và kéo dài thời gian lưu dữ liệu.

## 8. Tenant isolation và partition key

Một topic có thể chứa message của nhiều tenant để giảm chi phí hoặc đơn giản hóa vận hành. Khi đó, tenant isolation phải được thực thi xuyên suốt producer, broker, subscription, consumer và downstream storage.

Các rủi ro:

- Producer gửi tenant ID tùy ý trong payload hoặc header.
- Consumer đọc topic chung nhưng không lọc tenant đúng cách.
- Partition key không chứa tenant context hoặc có thể bị giả mạo.
- Consumer group dùng chung làm lộ dữ liệu qua log, cache hoặc xử lý lỗi.
- Một tenant có thể tạo lượng message lớn làm ảnh hưởng tenant khác.
- DLQ hoặc replay topic làm mất tenant boundary.

### Kiểm soát

- Xác định tenant từ identity đã xác thực ở producer hoặc gateway.
- Không tin tenant ID do client gửi nếu chưa kiểm tra membership.
- Chọn partition key phù hợp với ordering, throughput và tenant fairness.
- Consumer xác minh tenant ownership trước khi xử lý hoặc ghi dữ liệu.
- Dùng ACL theo topic/subscription khi cần isolation mạnh.
- Tách topic hoặc broker cho tenant có yêu cầu dữ liệu, residency hoặc blast radius khác biệt.
- Áp dụng quota theo tenant và giám sát skew/hot partition.
- Giữ tenant context qua retry, DLQ, replay và connector.

Partition key giúp quyết định phân phối message giữa partition; nó không phải cơ chế authorization. Dữ liệu có cùng partition key không tự động được bảo vệ khỏi consumer không được phép.

## 9. Message payload, header và nguồn dữ liệu không tin cậy

Broker chuyển tiếp message nhưng không nhất thiết hiểu nội dung hoặc xác nhận mọi trường là đúng. Consumer cần xử lý message như input từ một trust boundary, kể cả khi producer đã được xác thực.

Các thành phần message:

- Key hoặc partition key.
- Payload/body.
- Headers hoặc attributes.
- Timestamp.
- Schema ID/version.
- Correlation ID và trace context.
- Producer metadata hoặc identity context nếu broker hỗ trợ.

### Kiểm soát payload

- Validate schema, type, length, range và required field.
- Kiểm tra business invariant ở consumer.
- Không thực thi command, expression hoặc template lấy từ payload.
- Không dùng payload làm tên file, SQL fragment, shell argument hoặc URL đích mà thiếu validation.
- Giới hạn kích thước message và độ sâu cấu trúc.
- Xác định cách xử lý field lạ, field thiếu và version không hỗ trợ.
- Encode dữ liệu đúng context khi ghi vào downstream system.

### Kiểm soát header

- Coi routing hint, tenant ID, role, source name và correlation metadata là dữ liệu không tin cậy trừ khi được xác minh.
- Giới hạn số lượng, độ dài và charset của header.
- Không đưa token hoặc secret vào header nếu không cần.
- Không cho client điều khiển header nội bộ dùng để chọn privileged route.
- Ghi nhận metadata cần thiết mà không log payload nhạy cảm.

Authentication của kết nối broker xác định principal được phép publish. Nó không nhất thiết tạo chữ ký bất biến trên từng message để downstream chứng minh ai là người tạo. Nếu cần end-to-end provenance qua nhiều broker hoặc bridge, cân nhắc chữ ký message hoặc cơ chế integrity ở tầng ứng dụng.

## 10. Schema registry và schema evolution

Schema giúp producer và consumer hiểu cấu trúc message. Schema registry có thể quản lý version, compatibility và schema ID. Tuy nhiên, schema hợp lệ không chứng minh dữ liệu đúng nghiệp vụ hoặc người gửi được phép thực hiện hành động.

Các điểm cần kiểm tra:

- Ai được register, update, delete hoặc set compatibility policy?
- Schema subject được đặt tên và phân tách theo topic ra sao?
- Có thể đăng ký schema mới làm consumer cũ xử lý sai không?
- Compatibility là backward, forward hay full theo policy?
- Có schema field nhạy cảm hoặc field không còn được phép phát hành không?
- Consumer có từ chối schema version không hỗ trợ không?
- Schema registry endpoint có xác thực và TLS không?
- Có audit cho thay đổi schema và compatibility policy không?

### Biện pháp

- Chỉ producer owner hoặc pipeline được phê duyệt mới đăng ký schema.
- Review thay đổi schema như thay đổi API contract.
- Dùng compatibility policy phù hợp với rollout và replay.
- Version hóa schema và lưu owner.
- Không xóa schema đang được message cũ tham chiếu nếu chưa đánh giá.
- Validate business rule ở consumer, không chỉ validate schema.
- Kiểm soát dữ liệu nhạy cảm trong field, example và documentation.

Schema evolution cần xét message tồn tại trong retention dài hạn. Consumer mới có thể phải đọc message cũ; consumer cũ có thể nhận message mới. Chính sách compatibility cần phù hợp cả hai chiều mà hệ thống hỗ trợ.

## 11. Retention, compaction và data lifecycle

Topic có thể giữ message theo thời gian, dung lượng, số lượng hoặc chính sách compaction. Dữ liệu đã được xử lý có thể vẫn còn trên broker, replica, snapshot, backup hoặc subscription độc lập.

Các khái niệm:

- **Retention by time:** giữ message trong khoảng thời gian cấu hình.
- **Retention by size:** giữ tới khi đạt giới hạn dung lượng.
- **Log compaction:** giữ bản ghi mới nhất theo key theo semantics của broker, không nhất thiết xóa mọi bản sao ngay lập tức.
- **Message TTL/expiry:** hết hạn theo thời gian hoặc policy.
- **Subscription retention:** thời gian message được giữ cho subscription chưa xử lý.
- **Archive/export:** bản sao chuyển tới object storage hoặc hệ thống phân tích.

### Rủi ro

- Dữ liệu cá nhân vẫn tồn tại sau khi user yêu cầu xóa.
- Message cũ chứa credential hoặc dữ liệu nhạy cảm tiếp tục được replay.
- Compaction bị hiểu nhầm là xóa ngay mọi bản cũ.
- Subscription mới nhận được lịch sử message cũ ngoài dự kiến.
- Retention dài hơn data policy hoặc hợp đồng.
- Backup/replica giữ dữ liệu sau khi topic đã bị xóa.

### Kiểm soát

- Phân loại dữ liệu trước khi đặt retention.
- Đặt retention theo mục đích và nghĩa vụ lưu trữ.
- Không đưa secret dài hạn vào message.
- Có quy trình xóa hoặc crypto-erasure phù hợp với kiến trúc.
- Xác định mọi bản sao: partition replica, subscription, DLQ, archive và backup.
- Kiểm thử hành vi compaction/expiry theo broker cụ thể.
- Ghi nhận thời hạn, owner và cách xác minh dữ liệu đã hết vòng đời.

Xóa topic không nhất thiết xóa ngay mọi bản sao trong backup hoặc archive. Data lifecycle cần mô tả cả thời gian tồn tại và quy trình xóa ở từng lớp.

## 12. Replay, offset và xử lý message nhiều lần

Replay là khả năng đọc lại message cũ. Trong Kafka-style broker, consumer có thể reset offset hoặc dùng group mới để đọc lại log trong phạm vi retention. Trong cloud pub/sub, subscription có thể hỗ trợ seek hoặc replay theo snapshot/time. Trong queue broker, message có thể được redeliver sau timeout hoặc negative acknowledgment.

Rủi ro:

- Message cũ được xử lý lại sau khi quyền hoặc trạng thái nghiệp vụ đã thay đổi.
- Replay tạo giao dịch trùng, gửi thông báo lặp hoặc cập nhật dữ liệu sai.
- Người có quyền reset offset có thể kích hoạt xử lý hàng loạt.
- Subscription mới có thể nhận lịch sử message chứa dữ liệu nhạy cảm.
- Replay bypass kiểm tra đã áp dụng ở phiên bản consumer cũ.

### Kiểm soát

- Giới hạn quyền reset offset, seek hoặc tạo subscription replay.
- Gắn replay với change/incident ticket và phạm vi thời gian.
- Consumer phải idempotent hoặc có deduplication cho thao tác không thể lặp.
- Xác minh authorization và business state ở thời điểm xử lý.
- Dùng replay topic hoặc môi trường kiểm thử khi cần thử logic.
- Theo dõi tốc độ replay, lag và downstream side effect.
- Ghi lại ai khởi tạo replay, topic, group/subscription và offset/time range.

Idempotency key cần được tạo và kiểm tra ở tầng ứng dụng theo business event. Broker delivery semantics như at-least-once hoặc exactly-once không tự bảo đảm mọi side effect ở database và hệ thống ngoài chỉ xảy ra một lần.

## 13. Consumer group, subscription và offset

Consumer group hoặc subscription là một ranh giới quan trọng vì nó xác định ai nhận message, cách phân phối và trạng thái đọc.

Các câu hỏi:

- Consumer group/subscription nào được phép đọc topic?
- Group ID có được dùng chung giữa ứng dụng hoặc môi trường không?
- Ai có thể tạo subscription mới?
- Ai có thể thay đổi filter, retry policy hoặc ack deadline?
- Ai có thể reset offset, seek hoặc xóa subscription?
- Consumer có quyền commit offset cho group nào?
- Subscription có lưu message độc lập sau khi consumer dừng không?
- Có subscription không còn owner nhưng vẫn tích lũy dữ liệu không?

### Biện pháp

- Dùng group/subscription riêng theo ứng dụng và môi trường.
- Giới hạn quyền đọc và quản trị group/subscription.
- Đặt owner và lifecycle cho từng subscription.
- Hạn chế quyền replay hoặc seek.
- Theo dõi consumer lag, unacked message và subscription không hoạt động.
- Xác định hành vi khi consumer mất kết nối hoặc xử lý quá thời hạn.

Một consumer group dùng chung có thể gây xung đột offset hoặc phân phối message ngoài dự kiến. Không dùng cùng group ID cho hai ứng dụng cần độc lập xử lý toàn bộ message nếu broker semantics chỉ phân phối mỗi message cho một consumer trong group.

## 14. Ordering, partition và message routing

Một số hệ thống chỉ bảo đảm thứ tự trong partition hoặc queue; các message ở partition khác có thể được xử lý song song và hoàn thành theo thứ tự khác. Partition key hoặc routing key ảnh hưởng nơi message được phân phối.

Các rủi ro:

- Partition key do client kiểm soát làm lệch tải hoặc tạo hot partition.
- Consumer xử lý song song làm thay đổi thứ tự nghiệp vụ.
- Routing key rộng khiến message tới nhiều queue ngoài dự kiến.
- Binding pattern mới tạo thêm đường phân phối dữ liệu.
- Retry làm message mới được xử lý trước message cũ.

Biện pháp:

- Chọn partition key từ thuộc tính nghiệp vụ đã xác thực.
- Xác định phạm vi ordering cần thiết, ví dụ theo account hoặc aggregate.
- Không giả định ordering toàn topic nếu broker không bảo đảm.
- Kiểm soát routing key và binding pattern.
- Dùng sequence/version hoặc state transition validation khi thứ tự quan trọng.
- Giám sát partition skew, consumer lag và routing fan-out.

## 15. Retry, poison message và dead-letter topic

Message có thể thất bại do lỗi tạm thời, schema không tương thích, dependency unavailable hoặc dữ liệu không hợp lệ. Retry giúp xử lý lỗi tạm thời nhưng có thể tạo vòng lặp, tải tăng hoặc message được xử lý nhiều lần.

Dead-letter topic/queue lưu message không xử lý được sau số lần thử hoặc theo policy. Đây vẫn là dữ liệu nhạy cảm và có thể là nơi giữ payload độc hại.

### Rủi ro

- Retry vô hạn gây quá tải consumer và downstream.
- Poison message lặp lại liên tục chiếm tài nguyên.
- DLQ có ACL rộng hơn topic gốc.
- Operator đọc DLQ có thể thấy dữ liệu vượt quá nhiệm vụ.
- DLQ message được replay mà không qua validation mới.
- Retry topic làm mất tenant context hoặc traceability.
- Message bị lỗi có thể chứa payload lớn hoặc dữ liệu nhạy cảm.

### Kiểm soát

- Giới hạn retry count, backoff và thời gian tối đa.
- Tách lỗi tạm thời khỏi lỗi vĩnh viễn/schema-invalid.
- Giới hạn kích thước và retention của DLQ.
- Dùng ACL riêng cho producer/consumer/operator DLQ.
- Không ghi raw payload vào log lỗi.
- Lưu failure reason và correlation ID tối thiểu.
- Có quy trình review, sửa dữ liệu và replay được phê duyệt.
- Xác minh DLQ cùng data classification và retention với topic nguồn.

DLQ không phải vùng lưu trữ ít nhạy cảm hơn. Message ở DLQ thường chứa cùng dữ liệu như message gốc, đôi khi kèm stack trace hoặc metadata chẩn đoán bổ sung.

## 16. Message size, throughput và resource exhaustion

Broker và consumer thường có giới hạn message size, request size, batch size, connection, partition, subscription và throughput. Cấu hình quá rộng hoặc không có quota có thể dẫn tới cạn memory, disk, CPU, network hoặc consumer worker.

Các điểm cần kiểm tra:

- Maximum message size và batch size.
- Producer request rate và byte rate.
- Consumer concurrency và prefetch.
- Số partition, subscription, group và connection.
- Retention dung lượng và tốc độ tăng disk.
- Retry rate, DLQ growth và unacked message.
- Quota theo principal, tenant hoặc project.
- Compression ratio và chi phí giải nén.
- Backpressure, timeout và circuit breaker.

Biện pháp:

- Đặt giới hạn message size và batch theo nhu cầu.
- Áp dụng quota theo producer/tenant.
- Giới hạn connection và consumer concurrency.
- Theo dõi disk watermark, memory, network và lag.
- Có backpressure và bounded retry.
- Không cho phép producer tự tạo vô hạn topic/subscription.
- Kiểm thử tải trong môi trường riêng với ngưỡng rõ ràng.

Compression có thể giảm băng thông nhưng message có tỷ lệ nén bất thường vẫn có thể tiêu thụ nhiều tài nguyên khi giải nén. Cần giới hạn cả compressed size và expanded size nếu hệ thống hỗ trợ.

## 17. TLS, authentication và network boundary

Broker thường tập trung nhiều luồng dữ liệu giữa các service. Bảo vệ kết nối cần bao phủ client-to-broker, broker-to-broker, replication, connector, schema registry và management endpoint.

### TLS

- Dùng TLS cho kết nối qua mạng không tin cậy hoặc theo policy hệ thống.
- Xác minh certificate và hostname; không tắt validation để khắc phục lỗi.
- Quản lý rotation và expiry.
- Dùng mTLS nếu cần xác thực client bằng certificate.
- Bảo vệ private key và trust store.
- Kiểm tra inter-broker, replication và connector traffic cũng được mã hóa.

### Authentication

Các cơ chế có thể gồm SASL, SCRAM, OAuth/OIDC, client certificate, cloud IAM hoặc cơ chế identity riêng của provider. Chọn cơ chế hỗ trợ identity riêng theo workload và khả năng thu hồi.

### Network

- Đặt broker trong private subnet hoặc network segment được kiểm soát.
- Không expose broker listener ra Internet nếu không có kiến trúc và policy rõ.
- Giới hạn source theo workload hoặc gateway.
- Tách listener client, inter-broker, controller và management nếu nền tảng hỗ trợ.
- Kiểm soát DNS, peering, VPN và private endpoint.
- Hạn chế egress từ broker và connector.
- Ghi flow log và phát hiện client source mới.

Private network không thay thế authentication hoặc ACL. Workload trong cùng VPC/VNet vẫn có thể bị xâm nhập hoặc bị cấu hình sai.

## 18. Encryption at rest, key management và backup

Message có thể chứa dữ liệu nhạy cảm trong log segment, queue storage, snapshot, replica hoặc backup. Encryption at rest giúp giảm rủi ro khi media hoặc snapshot bị truy cập trái phép, nhưng không bảo vệ khỏi principal được phép đọc dữ liệu ở tầng ứng dụng.

Kiểm tra:

- Broker có mã hóa disk/storage không?
- Encryption key do provider quản lý hay customer-managed?
- Ai có quyền dùng, rotate hoặc disable key?
- Replica và inter-region copy có cùng mức bảo vệ không?
- Snapshot/backup được lưu ở account hoặc project nào?
- Có thể khôi phục backup mà không bỏ qua access policy không?
- Key rotation ảnh hưởng consumer và broker ra sao?

Nếu cần bảo vệ end-to-end khỏi broker operator hoặc intermediary, có thể mã hóa payload ở tầng ứng dụng. Khi đó cần quản lý key, rotation, recipient authorization, metadata leakage và khả năng tìm kiếm/processing trên ciphertext.

## 19. Connector, bridge, mirror và integration account

Connector mở rộng đường đi của message ra ngoài broker. Ví dụ connector có thể đọc topic rồi ghi vào database, object storage, data warehouse, search index hoặc một broker khác.

Rủi ro:

- Connector có quyền đọc quá nhiều topic.
- Sink ghi dữ liệu vào bucket hoặc database có policy yếu hơn.
- Source connector đưa dữ liệu từ bên ngoài vào topic nội bộ mà thiếu validation.
- Mirror/replication chuyển message sang region/account khác.
- Secret connector được lưu trong config hoặc log.
- Connector plugin hoặc transform code chạy với quyền rộng.
- Retry/DLQ của connector tạo bản sao không được kiểm kê.

Kiểm soát:

- Identity riêng cho từng connector.
- ACL giới hạn topic nguồn, topic đích và consumer group.
- Credential lưu trong secret manager.
- Egress allowlist và destination inventory.
- Review plugin, transform và connector version.
- Validate schema và data classification khi qua trust boundary.
- Kiểm soát data residency và cross-account transfer.
- Audit thay đổi connector config và secret reference.
- Xác minh delete/retention policy ở destination.

## 20. Control plane và quản trị topic

Người có quyền quản trị topic có thể thay đổi retention, partition, replication, schema association, ACL, subscription, routing hoặc xóa tài nguyên. Đây là quyền có thể ảnh hưởng cả tính bảo mật lẫn tính sẵn sàng.

Các quyền cần kiểm kê:

- Create/delete topic hoặc queue.
- Alter partition, retention, compaction và config.
- Tạo/xóa subscription hoặc consumer group.
- Reset offset, seek hoặc replay.
- Sửa ACL, IAM policy và broker user.
- Đăng ký/xóa schema hoặc thay compatibility policy.
- Quản lý connector, bridge, mirror và plugin.
- Thay đổi listener, TLS, certificate hoặc network policy.
- Đọc payload, export hoặc snapshot.

### Kiểm soát

- Tách quyền read-only, publish/consume và admin.
- Dùng identity cá nhân hoặc service principal riêng.
- Áp dụng least privilege và JIT cho thay đổi nhạy cảm.
- Quản lý cấu hình bằng IaC/GitOps có review.
- Tách người tạo và người phê duyệt khi tác động lớn.
- Ghi audit trước/sau thay đổi.
- Có baseline, drift detection và rollback.
- Hạn chế console/management API khỏi mạng và principal không cần thiết.

## 21. Logging, monitoring và phát hiện bất thường

Broker telemetry cần cho biết ai kết nối, principal nào publish/consume, topic nào được sử dụng, consumer lag ra sao và cấu hình nào đã thay đổi. Không nên log raw message body nếu payload có thể chứa dữ liệu cá nhân hoặc credential.

### Metadata nên ghi

- Timestamp, cluster, broker và environment.
- Principal/client ID và source network.
- Topic, partition, subscription hoặc consumer group.
- Operation: publish, consume, create, alter, delete, replay hoặc admin.
- Message count/bytes và status.
- Schema ID/version nếu có.
- Consumer lag, ack/nack, retry và DLQ count.
- Retention, offset và configuration change.
- Connector source/destination và identity.
- Correlation ID hoặc trace ID đã được làm sạch.

### Cảnh báo

- Principal mới publish hoặc subscribe topic nhạy cảm.
- Consumer group/subscription mới xuất hiện ngoài change window.
- ACL, IAM policy hoặc wildcard pattern được mở rộng.
- Retention tăng hoặc compaction bị tắt ngoài dự kiến.
- Offset reset, replay hoặc export message bất thường.
- DLQ growth, retry loop hoặc consumer lag tăng mạnh.
- Producer tạo message size/rate bất thường.
- Connector thêm destination hoặc bật egress mới.
- Broker listener hoặc management endpoint trở nên public.
- Schema compatibility policy hoặc schema field nhạy cảm thay đổi.

Log nên ưu tiên metadata và access decision. Nếu cần sample payload để điều tra, phải dùng dữ liệu được phép, masking và retention ngắn.

## 22. Inventory cho topic và subscription

Một inventory tốt phải nối topic với producer, consumer, quyền, dữ liệu và downstream integration.

| Trường | Nội dung cần ghi |
|---|---|
| Topic ID/name | Tên chính xác và broker resource ID |
| Broker/cluster | Provider, cluster, region và environment |
| Semantics | Log topic, pub/sub topic, exchange hoặc queue-backed routing |
| Owner/domain | Nhóm chịu trách nhiệm và bounded context |
| Data classification | Public, internal, confidential, restricted |
| Producer | Principal, service, version và source |
| Consumer | Principal, application, group/subscription |
| ACL/IAM | Publish, read, describe, create, alter, delete và admin scope |
| Partition/routing | Partition count, key, routing key và ordering |
| Schema | Registry, subject, version và compatibility |
| Retention | Time, size, compaction, expiry và archive |
| Replay | Offset/seek/snapshot policy và người được phép |
| Retry/DLQ | Destination, retention, ACL và owner |
| Tenant boundary | Tenant context, key và isolation mechanism |
| Connector | Source/destination, identity và egress |
| Encryption | TLS, at rest, key management và backup |
| Quota | Message size/rate, connection, disk và subscription limits |
| Monitoring | Audit, lag, retry, DLQ, alert và review date |

### Nguồn khám phá

- Broker topic/queue/subscription inventory API.
- ACL, IAM, principal và service account configuration.
- Producer/consumer application configuration.
- Schema registry và compatibility policy.
- Connector, bridge, mirror và stream processor configuration.
- Network listener, firewall, security group và flow log.
- Retention, compaction, snapshot và backup configuration.
- Consumer lag, offset, retry và DLQ telemetry.
- IaC/GitOps repository và deployment audit.
- Data catalog, service catalog và owner mapping.

Đối chiếu desired state, actual broker state và runtime traffic. Một topic có thể được tạo thủ công ngoài IaC; một consumer có thể dùng credential chia sẻ; một subscription không còn owner vẫn có thể lưu message.

## 23. Kiểm thử topic có kiểm soát

Kiểm thử chỉ thực hiện trên cluster, topic, subscription, identity và môi trường được phê duyệt. Dùng message giả lập, tenant thử nghiệm và namespace riêng. Không publish dữ liệu nhạy cảm, reset offset production, xóa topic hoặc tạo tải lớn ngoài phạm vi.

Các bước xác minh:

1. Đối chiếu topic, owner, classification và producer/consumer với inventory.
2. Xác minh producer chỉ publish vào topic được cấp.
3. Xác minh consumer chỉ đọc topic/subscription và group được phép.
4. Kiểm tra principal không có quyền admin hoặc create subscription ngoài nhu cầu.
5. Kiểm tra wildcard ACL, prefix pattern và policy kế thừa.
6. Dùng hai tenant thử để xác minh message không bị trộn hoặc route sai.
7. Gửi message schema hợp lệ và không hợp lệ trong môi trường test để xác minh validation.
8. Xác minh payload/header không được tin cậy làm quyền hoặc route thay đổi.
9. Kiểm tra TTL, retention, compaction và replay theo policy.
10. Kiểm tra retry, DLQ và replay không bỏ qua validation/idempotency.
11. Đối chiếu TLS, authentication, ACL, network source và connector destination.
12. Kiểm tra audit, alert và quy trình thu hồi identity.

### Tiêu chí hoàn tất

- Topic có owner, purpose và data classification.
- Producer/consumer được xác định bằng identity riêng.
- ACL và IAM giới hạn đúng resource, operation và scope.
- Subscription/group, replay và offset được quản lý.
- Tenant context và schema được xác minh.
- Retention, DLQ, archive và backup có lifecycle rõ.
- Connector chỉ chuyển dữ liệu tới destination được duyệt.
- Broker endpoint và control plane được bảo vệ.
- Audit đủ để truy nguyên publish, consume và thay đổi cấu hình.

## 24. Lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Biện pháp |
|---|---|---|
| Mọi service dùng chung broker credential | Một workload compromise ảnh hưởng nhiều topic | Identity riêng theo producer/consumer |
| ACL wildcard trên toàn cluster | Đọc/ghi topic ngoài nhiệm vụ | ACL theo topic/group và scope cụ thể |
| Topic dùng chung nhiều tenant không có enforcement | Rò rỉ dữ liệu chéo tenant | Tenant context được xác minh, ACL hoặc tách topic |
| Consumer được phép tạo subscription tùy ý | Tạo bản sao message và kéo dài retention | Hạn chế create/attach subscription |
| Retention quá dài hoặc không có owner | Dữ liệu nhạy cảm tồn tại ngoài mục đích | TTL/retention theo classification và review |
| Replay/offset reset không audit | Xử lý lại sự kiện hoặc lộ dữ liệu cũ | JIT, approval và replay audit |
| DLQ có quyền rộng và retention vô hạn | Payload lỗi trở thành kho dữ liệu nhạy cảm | ACL, retention và quy trình xử lý riêng |
| Tin tenant ID hoặc routing key trong payload | Consumer xử lý sai tenant hoặc route | Xác minh context từ identity đáng tin |
| Schema registry cho phép mọi producer xóa/sửa schema | Consumer không tương thích hoặc message sai | Tách read/register/admin và compatibility review |
| Connector có quyền toàn broker | Dữ liệu bị xuất tới destination ngoài dự kiến | Identity riêng và source/destination allowlist |
| Message size/rate không giới hạn | Cạn disk, memory hoặc worker | Quota, bounded retry và backpressure |
| Xóa topic nhưng bỏ sót backup/subscription | Dữ liệu vẫn tồn tại | Inventory bản sao và data deletion workflow |

## 25. Ưu tiên rủi ro

Đánh giá dựa trên độ nhạy cảm dữ liệu, khả năng publish/subscribe, scope ACL, retention và downstream effect.

| Tình huống | Tác động tiềm tàng | Ưu tiên |
|---|---|---|
| Principal không xác thực hoặc public có thể đọc topic chứa dữ liệu restricted | Rò rỉ dữ liệu diện rộng | Rất cao |
| Producer/consumer dùng chung identity admin | Một workload có thể kiểm soát nhiều topic | Rất cao |
| Topic đa tenant không kiểm tra tenant context | Rò rỉ hoặc ghi sai dữ liệu giữa tổ chức | Cao |
| Consumer có quyền replay/reset offset trên topic nhạy cảm | Xử lý lại sự kiện hoặc truy cập lịch sử | Cao |
| Connector xuất dữ liệu sang account/region chưa duyệt | Vi phạm ranh giới dữ liệu và residency | Cao |
| DLQ giữ payload nhạy cảm nhưng không có ACL/retention | Rò rỉ qua luồng lỗi | Cao |
| Topic public event có schema, ACL và retention rõ | Phạm vi có thể chấp nhận theo thiết kế | Theo dõi |
| Topic thử nghiệm không có owner nhưng không chứa dữ liệu thật | Rủi ro vận hành và drift | Rà soát, thu hồi |

Không xếp hạng chỉ dựa trên tên topic hoặc số lượng consumer. Cần biết message chứa gì, ai có thể đọc/ghi, dữ liệu đi tới đâu và có thể được replay trong thời gian bao lâu.

## 26. Quản lý thay đổi và vòng đời topic

Topic thay đổi khi thêm producer/consumer, đổi schema, partition, retention, subscription, ACL hoặc connector. Mỗi thay đổi có thể mở rộng người nhận hoặc thời gian lưu dữ liệu.

| Giai đoạn | Việc cần làm |
|---|---|
| Yêu cầu | Ghi purpose, owner, data class, producer, consumer và throughput |
| Thiết kế | Chọn topic/partition, key, schema, ACL, retention và DLQ |
| Review | Kiểm tra tenant isolation, replay, downstream destination và data lifecycle |
| Triển khai | Tạo topic/subscription qua IaC hoặc control plane có audit |
| Xác minh | Test publish/subscribe, ACL, schema, retention và routing |
| Vận hành | Theo dõi lag, quota, retry, DLQ, retention và ACL drift |
| Thay đổi | Version schema, review consumer compatibility và policy |
| Thu hồi | Dừng producer/consumer, xóa subscription, xử lý bản sao và thu hồi credential |

Topic tạm thời cần owner và expiry. Trước khi xóa, xác định consumer phụ thuộc, message chưa xử lý, DLQ, archive, snapshot và yêu cầu lưu trữ. Việc xóa resource cần đi cùng quy trình data lifecycle và kiểm chứng các bản sao.

## 27. Ví dụ áp dụng: topic sự kiện hóa đơn

Một nền tảng thanh toán phát sự kiện hóa đơn tới billing service, notification service và data warehouse. Ban đầu, các service dùng chung một broker principal có quyền publish và consume nhiều topic. Message chứa tenant ID, customer email, invoice amount và một số metadata thanh toán.

Nhóm rà soát phát hiện một consumer thử nghiệm có thể tạo subscription mới và đọc lịch sử message; DLQ cũng giữ payload không giới hạn. Một connector khác xuất toàn bộ topic sang môi trường analytics dùng chung.

Nhóm thiết kế lại:

| Thành phần | Thiết kế | Kiểm soát |
|---|---|---|
| Topic | Topic riêng cho invoice events theo môi trường | Owner và data classification |
| Producer | Billing API có identity riêng | Chỉ Write vào topic invoice |
| Billing consumer | Identity riêng | Read topic và group billing |
| Notification consumer | Subscription riêng | Chỉ nhận field cần thiết hoặc event đã lọc |
| Analytics connector | Principal riêng | Chỉ đọc topic đã phê duyệt, destination được duyệt |
| DLQ | DLQ riêng theo domain | ACL, retention và operator workflow |
| Schema | Versioned schema và compatibility review | Tách quyền register và admin |
| Tenant context | Được xác định từ authenticated request | Consumer xác minh tenant trước khi ghi |
| Retention/replay | Theo mục đích nghiệp vụ | Replay có ticket, scope và audit |

Nhóm loại bỏ credential dùng chung, hạn chế quyền tạo subscription và chỉ cấp quyền replay cho operator theo JIT. Notification consumer nhận representation tối thiểu, không cần toàn bộ dữ liệu hóa đơn. Connector analytics chỉ xuất các field được phê duyệt và giữ đúng region/data policy.

Kiểm thử staging dùng hai tenant giả lập và message có schema version khác nhau. Nhóm xác minh consumer không được cấp quyền không thể subscribe, notification không nhận field không cần thiết, replay tạo audit event, DLQ không mở rộng quyền đọc và connector không thể đọc topic khác. Họ cũng kiểm tra retention và xóa subscription khi ứng dụng ngừng hoạt động.

Ví dụ cho thấy topic là điểm trung chuyển dữ liệu có nhiều bản sao và nhiều consumer. Bảo vệ topic cần kết hợp identity, ACL, schema, data minimization, retention, replay và kiểm soát destination.

## 28. Chỉ số theo dõi

Các chỉ số hữu ích:

- Số topic, queue, subscription và consumer group theo cluster/environment.
- Tỷ lệ topic có owner và data classification.
- Số principal có quyền wildcard hoặc admin.
- Số producer/consumer dùng credential chia sẻ.
- Số subscription mới và subscription không còn owner.
- Consumer lag, unacked message và offset reset/replay event.
- Retention duration và dung lượng message theo classification.
- DLQ volume, retry rate và thời gian xử lý message lỗi.
- Message size, publish rate, connection và partition skew.
- Số connector/destination mới và dữ liệu cross-account/region.
- Số schema change, compatibility failure và ACL drift.
- Thời gian thu hồi quyền khi service bị decommission.

Định nghĩa rõ mẫu số và nguồn telemetry. Hit rate hoặc throughput cao không chứng minh topic an toàn; cần theo dõi cả quyền, dữ liệu, retention, replay và downstream flow.

## 29. Danh sách tự kiểm tra

Trước khi coi topic đã được quản lý, hãy kiểm tra:

1. Đã xác định broker, topic semantics, partition, subscription và consumer group chưa?
2. Mỗi topic có owner, purpose, environment và data classification không?
3. Producer và consumer có identity riêng và quyền đúng scope không?
4. ACL/IAM có wildcard, prefix hoặc quyền create subscription quá rộng không?
5. Tenant context và partition/routing key có được xác minh từ nguồn đáng tin không?
6. Payload, header, schema version và business invariant có được validate không?
7. Schema registry có authentication, compatibility policy và audit không?
8. Retention, compaction, subscription retention, archive và backup có lifecycle rõ không?
9. Replay, offset reset, seek và tạo subscription lịch sử có approval/audit không?
10. Consumer có idempotency, deduplication và xử lý thứ tự phù hợp không?
11. Retry, poison message và DLQ có giới hạn, ACL và retention riêng không?
12. Message size, rate, quota, partition skew và backpressure có được kiểm soát không?
13. TLS, authentication, network segmentation và encryption at rest có phù hợp không?
14. Connector, bridge, mirror và downstream destination có owner và allowlist không?
15. Control-plane change, audit log, alert và quy trình thu hồi có thể truy nguyên không?

Nếu chưa thể trả lời, hãy ghi rõ topic, broker, producer, consumer, data class, ACL, retention, replay path và người chịu trách nhiệm xác minh. Một topic inventory hữu ích phải cho biết ai có thể publish hoặc nhận message, message chứa dữ liệu gì, được giữ và phát lại trong bao lâu, đi tới hệ thống nào và cách thu hồi quyền cũng như dữ liệu khi integration kết thúc.
