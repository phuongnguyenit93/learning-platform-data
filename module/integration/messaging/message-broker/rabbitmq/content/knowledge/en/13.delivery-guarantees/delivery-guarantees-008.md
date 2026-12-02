# Phân biệt sao lưu, sao chép và bảo đảm không mất dữ liệu trong RabbitMQ

## 1. Mục tiêu bài học

Một đội vận hành thông báo: “RabbitMQ của chúng ta có ba node, đã bật persistent message và mỗi đêm sao lưu definitions, nên chắc chắn không thể mất một đơn hàng nào.” Phát biểu này có ít nhất ba nhầm lẫn:

1. **Ba node trong cluster** không có nghĩa tất cả **message của mọi queue** được lưu trên cả ba node.
2. **Sao lưu definitions** giữ thông tin vhost, exchange, queue, binding, user và policy; **không giữ nội dung message**.
3. **Persistent message** không tự bảo đảm publisher biết broker đã nhận, message được route đúng queue hoặc consumer đã xử lý an toàn.

Trong một hệ thống phân tán, **sao lưu (backup)**, **sao chép (replication)** và **bảo đảm giao nhận / không làm mất sự kiện nghiệp vụ (delivery safety)** giải quyết **những loại rủi ro khác nhau**. Một thiết kế an toàn cần kết hợp chúng, không lấy một cơ chế để thay thế cả ba.

Bài thuộc chương **Bảo đảm giao nhận** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Nội dung áp dụng cho kiến trúc nhắn tin bất đồng bộ dựa trên exchange, queue, binding, routing và Java/Spring AMQP, có publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài này, bạn có thể:

1. Phân biệt **definitions backup**, **message-store backup**, **quorum replication** và **delivery guarantees**.
2. Chỉ ra chính xác cái gì được sao lưu và **không** được sao lưu bằng `rabbitmqctl export_definitions`.
3. Giải thích vì sao một cluster RabbitMQ không tự động biến **classic queue** thành queue có bản sao dữ liệu.
4. Phân tích điều kiện độ an toàn của **quorum queue** và giới hạn chịu lỗi của cấu hình 3/5 thành viên.
5. Thiết kế đường đi của event từ **transactional outbox → publisher confirm → durable/replicated queue → consumer manual ACK → idempotent database transaction**.
6. Phân biệt mất message thực sự với message **Unacked, unroutable, expired, dead-lettered** hoặc đã được consumer khác xử lý.
7. Xác định **RPO, RTO**, rủi ro khi restore snapshot và cách kiểm tra khả năng khôi phục.
8. Viết ví dụ Java và Spring AMQP liên quan đến publisher confirms, mandatory returns và manual acknowledgements.
9. Tạo checklist kiểm thử sự cố node, connection, backup/restore và đối soát dữ liệu nghiệp vụ.

> **Ranh giới bảo đảm:** “Không mất dữ liệu” phải luôn đi kèm **loại dữ liệu, điểm xác nhận, mô hình lỗi, số node còn tồn tại và thời gian khôi phục**. Không có cờ cấu hình RabbitMQ nào bảo đảm tuyệt đối trước mọi hình thức mất điện toàn khu vực, xóa nhầm, lỗi ứng dụng, sai routing, hư hại toàn bộ storage hoặc thao tác phục hồi sai.

---

## 2. Ba khái niệm: khác nhau từ mục tiêu đến thời điểm tác dụng

### 2.1. Sao lưu (backup) là bản chụp để phục hồi về một thời điểm

**Backup** là bản dữ liệu được cất giữ nhằm **khôi phục lại sau sự cố**. Nó có thể là bản export topology, bản sao cold của thư mục dữ liệu node, hoặc nguồn sự kiện được giữ trong hệ thống nghiệp vụ.

Ví dụ:

- 01:00 hằng ngày export definitions thành JSON rồi lưu vào kho backup bảo mật.
- Trước đợt nâng cấp, dừng broker/node theo runbook và chụp một bản lưu trữ **nhất quán**.
- Database của Order Service lưu bảng **outbox** để có thể tái phát lại event chưa xác nhận.

**Backup có mốc thời gian**; khôi phục bản cũ có thể khiến các thay đổi xảy ra sau mốc đó biến mất. Đó là vấn đề **RPO**, không được giải quyết chỉ bằng việc backup “đã chạy thành công”.

### 2.2. Sao chép (replication) giữ nhiều bản gần thời gian thực

**Replication** giữ dữ liệu trên nhiều node/replica để chịu lỗi của một số node. Ví dụ, một **quorum queue** có ba thành viên trên ba node, sử dụng thuật toán đồng thuận Raft.

Khi một node gặp sự cố mà phần **đa số** thành viên vẫn tồn tại và có thể phối hợp, queue có khả năng bầu leader mới và tiếp tục phục vụ sau một khoảng gián đoạn.

**Replication không phải backup:** nếu người dùng có quyền xóa nhầm queue, purge message hoặc một logic nghiệp vụ ACK message quá sớm, trạng thái thay đổi đó có thể được phản ánh nhất quán trên các replica. Bạn không thể dựa vào replica cùng cluster như một “bản chụp của hôm qua”.

### 2.3. Bảo đảm giao nhận là hợp đồng xuyên suốt ứng dụng–broker

**Delivery safety** là cách thiết kế để hạn chế mất message trên đường đi và để có thể **phát hiện, retry, đối soát** khi bất định.

Các mảnh ghép thường gồm:

- Publisher giữ event trong nguồn dữ liệu bền vững (transactional outbox).
- Publisher chọn đúng exchange, routing key, binding; kiểm soát `mandatory` returns.
- Broker ghi nhận message vào queue durable hoặc replicated theo queue type.
- Publisher chờ `publisher confirm` và phân biệt ACK, NACK, return, timeout.
- Consumer dùng manual acknowledgement, chỉ ACK sau khi nghiệp vụ hoàn thành.
- Consumer xử lý lại event theo cách **idempotent**, vì duplicate vẫn có thể xảy ra.
- Retry/DLX/DLQ được thiết kế không tự làm mất dữ liệu khi lỗi.
- Backup/DR và observability bảo vệ trước sự cố lớn và sai sót vận hành.

### 2.4. Bảng so sánh nền tảng

| Câu hỏi | Backup | Replication | Delivery safety |
| --- | --- | --- | --- |
| Mục tiêu chính | Phục hồi dữ liệu/cấu hình về một bản đã lưu | Duy trì dữ liệu/khả dụng khi node hỏng | Tránh bỏ sót sự kiện giữa publisher, broker, consumer |
| Hoạt động khi nào? | Theo lịch, snapshot/cold copy, diễn tập restore | Liên tục khi queue hoạt động | Trong từng lần publish, enqueue, deliver và ACK |
| Chống lỗi node đơn lẻ? | Chỉ **sau khi restore** | Có nếu queue type/đa số phù hợp | Giảm loss khi kết hợp persistence + confirms |
| Chống xóa nhầm? | Có thể nếu backup **trước khi xóa** và vẫn còn | **Không**: xóa có thể phản ánh trên replica | Có thể tái tạo từ nguồn event nếu còn dữ liệu |
| Chống publisher mất kết nối? | Không trực tiếp | Không trực tiếp | Confirms, trạng thái UNKNOWN, outbox, retry |
| Chống consumer ACK sớm? | Không trực tiếp | **Không** | Manual ACK sau commit và idempotency |
| Giữ lịch sử message đã tiêu thụ? | Chỉ nếu có bản lưu phù hợp; không mặc định | Queue thường bỏ message sau ACK | Cần event store/audit log riêng nếu cần replay lịch sử |
| Độ trễ và chi phí | Storage + thời gian restore | Ghi/replicate/network/quorum overhead | Confirm latency, extra state, retry/DB writes |
| Có thể thay thế hai cột khác? | **Không** | **Không** | **Không** |

## 3. RabbitMQ lưu những loại dữ liệu nào?

Không thể thiết kế backup đúng nếu chưa trả lời **đang sao lưu cái gì**.

### 3.1. Definitions: metadata, không phải payload

**Definitions** gồm các thông tin như:

- Virtual hosts.
- Users, tags, permissions.
- Exchanges và loại exchange.
- Queues, queue type và thuộc tính.
- Bindings và routing keys.
- Policies, runtime parameters và một phần cấu hình liên quan.

Definitions được lưu trong **metadata store**. Trong cluster RabbitMQ, definitions được đồng bộ giữa các node.

Khi import một file definitions, bạn có thể dựng lại một topology giống như:

```text
vhost: /orders-prod
exchange: orders.events (topic, durable)
queue: billing.orders.q (quorum, durable)
binding: orders.events --orders.created--> billing.orders.q
policy: billing.dlx
permissions: publisher/consumer/provisioner
```

Nhưng nếu queue `billing.orders.q` ban đầu có 8.000 message đang chờ, **import definitions không tái tạo 8.000 message đó**.

### 3.2. Message store: nội dung và trạng thái queue/stream

Message được giữ trong data directory của những node có thành viên queue/stream. Trong tài liệu RabbitMQ, các thư mục tương ứng gồm:

| Nhóm dữ liệu | Vị trí con điển hình trong node data directory | Ý nghĩa |
| --- | --- | --- |
| Classic queue messages | `msg_stores` và cấu trúc lưu trữ liên quan | Dữ liệu của classic queues trên node |
| Quorum queue messages | `quorum` | Dữ liệu log/trạng thái replication của quorum queues |
| Stream messages | `stream` | Dữ liệu stream log và metadata liên quan |
| Definitions | Metadata store trong data directory | Topology/vhost/permissions/policy |

**Không dùng tên thư mục làm API backup tổng quát.** Cấu trúc thực tế thay đổi theo phiên bản và hệ điều hành; thao tác copy/restore dữ liệu broker phải dựa trên hướng dẫn đúng phiên bản, trạng thái node đã dừng và tính nhất quán của toàn cluster.

### 3.3. Trạng thái nghiệp vụ thường nằm ngoài broker

Một hệ thống Order → Billing có thể có thêm:

- Database Order: đơn hàng đã tạo, trạng thái payment, outbox event.
- Database Billing: hóa đơn đã ghi và bảng processed event IDs.
- Audit/event store: lịch sử cần replay, retention độc lập.
- Object storage: backup database và các file đính kèm.
- Broker: topology và những message **chưa ACK** hoặc stream trong retention.

Nếu yêu cầu “khôi phục lại mọi order event trong 90 ngày”, **queue RabbitMQ thông thường không phải kho lịch sử đầy đủ**. Message đã được consumer ACK thường được loại khỏi queue. Cần event store/CDC/audit database hoặc stream được thiết kế retention/replay phù hợp.

## 4. Sao lưu definitions: làm được gì và còn thiếu gì?

RabbitMQ hỗ trợ export/import definitions JSON. Đây là lựa chọn phổ biến để bảo vệ và tái cấp phát topology.

### 4.1. Export topology

Trên node/container quản trị, sau khi xác nhận đúng môi trường và cấp quyền lưu file:

```bash
# Chạy khi broker đang hoạt động.
# Đường dẫn là ví dụ; dùng thư mục backup đã phân quyền phù hợp.
rabbitmqctl export_definitions /secure/backup/definitions.json
```

Tương đương có thể dùng HTTP Management API hoặc `rabbitmqadmin` khi plugin và credential phù hợp. Ưu điểm của `rabbitmqctl export_definitions` là không yêu cầu management plugin.

**Tệp JSON xuất ra có thể chứa password hashes và thông tin quyền truy cập.** Phải mã hóa, giới hạn quyền xem, phân quyền đọc/ghi backup và không tự đưa bản export đầy đủ lên Git công khai hay gửi vào logs.

### 4.2. Import vào một broker đã chuẩn bị

```bash
# Chỉ sử dụng tại môi trường khôi phục / thử nghiệm được phê duyệt.
rabbitmqctl import_definitions /secure/backup/definitions.json
```

Kết quả kỳ vọng là topology và metadata liên quan được khai báo lại theo thông tin trong file, nhưng:

- **Không có message history** được khôi phục từ definitions.
- Nếu backup cũ, exchange/binding/policy cũng có thể là bản **cũ**.
- Nếu target đã có tài nguyên khác cấu hình, cần xử lý incompatibility/ownership; import không phải công cụ ép overwrite mọi thuộc tính.
- Nếu file có users/permissions cũ, có rủi ro **khôi phục lại quyền hoặc tài khoản không còn được phép dùng**.

Một quy trình IaC được review có thể là nguồn sự thật tốt hơn việc phục hồi một JSON export nhiều tháng tuổi.

### 4.3. Vì sao definitions backup vẫn rất quan trọng?

Mặc dù không chứa message, nó giúp:

1. Tạo lại vhost/exchange/bindings/queue definitions sau khi rebuild broker.
2. Khôi phục topology trước khi replay message từ outbox.
3. So sánh actual state với desired state để phát hiện cấu hình drift.
4. Giảm sai sót của việc cấu hình thủ công trong lúc sự cố.
5. Diễn tập khôi phục trên cluster mới mà không cần copy message store.

**Ghi nhớ:** “Đã có definitions.json” = “có một phần bản thiết kế broker”, **không phải** “đã backup toàn bộ RabbitMQ”.

## 5. Sao lưu message store: khó hơn export definitions rất nhiều

### 5.1. Không copy thư mục đang ghi một cách tùy tiện

RabbitMQ message stores liên tục thay đổi khi publisher enqueue, consumer ACK và queue leader/replica ghi log. Nếu chỉ chạy:

```bash
# KHÔNG LÀM VẬY khi broker còn hoạt động:
cp -a /var/lib/rabbitmq/mnesia /backup/rabbitmq-live-copy
```

bản copy có thể thiếu file, chụp các file ở những thời điểm khác nhau hoặc chứa trạng thái metadata và message không khớp nhau.

**Tài liệu RabbitMQ cảnh báo việc sao lưu message store từ node đang chạy có thể tạo snapshot không nhất quán.** Để **backup message-store bằng file copy**, node phải được dừng. Với replicated queues trong cluster, việc dừng và chụp phải được lên kế hoạch ở quy mô cluster, không tùy tiện copy từng node đang chạy ở các thời điểm chênh lệch.

### 5.2. Cold backup — mô tả quy trình, không phải lệnh áp dụng ngay production

Một runbook có thể chứa những bước:

1. Xác định **scope**: definitions-only hay cần khôi phục message contents.
2. Ghi lại **RabbitMQ version, plugin versions, Erlang, node names, cluster members, vhost, queue types**.
3. Quyết định **cửa sổ dừng** và cách ngăn publish/consume không đồng bộ trong lúc chụp.
4. Backup definitions khi node đang hoạt động, lưu trong kho bảo mật.
5. **Dừng node/cluster theo kế hoạch chính thức của phiên bản đang dùng**, bảo đảm thông tin trên đĩa nhất quán.
6. Sao chép node data directories theo hướng dẫn backup RabbitMQ và hệ thống storage.
7. Ghi manifest, timestamp, checksums, encryption, phiên bản và bộ file/node tương ứng.
8. Khởi động lại đúng quy trình; kiểm tra cluster health, queue members và message counts.
9. Định kỳ **restore thử trên môi trường biệt lập**.

**Không tự động dừng 2/3 node quorum chỉ để backup** nếu bạn không có quy trình outage được phê duyệt. Khi mất đa số thành viên, quorum queue có thể tạm ngừng nhận/xử lý publish; điều này làm ảnh hưởng trực tiếp SLO và độ an toàn.

### 5.3. Restore message store phụ thuộc node identity

Tài liệu RabbitMQ hiện đại lưu ý việc khôi phục dữ liệu từ disk cần dùng **cùng node name** của bản backup. Việc đổi tên node không được hỗ trợ cho dữ liệu quorum queues/streams theo cơ chế backup/restore node directory.

Trước restore cần trả lời:

- Node name của bản backup là gì? (Ví dụ `rabbit@mq-1`.)
- Broker version, Erlang version, plugin và data directory layout có tương thích không?
- Toàn bộ cluster được restore như một bộ dữ liệu nhất quán hay chỉ một node?
- Definitions tương ứng đã có chưa?
- Môi trường restore có **tách khỏi cluster đang phục vụ** để tránh ghép trạng thái cũ với cluster mới không?
- Có bài test thực tế xác nhận quorum queue members/leader và counts không?

Đừng lấy bản backup data directory của `rabbit@mq-1` rồi giả định cứ copy vào `rabbit@mq-new` là broker chắc chắn tự nhận dữ liệu.

### 5.4. Bản backup cũ có thể làm sống lại message đã ACK

Giả sử:

```text
T0: Cold backup chứa message A và B trong queue.
T1: Broker tiếp tục chạy.
T2: Consumer đã xử lý và ACK message A.
T3: Broker mất toàn bộ storage.
T4: Restore từ bản backup T0.
```

Bản khôi phục có thể chứa lại **message A** dù nó đã được ACK sau T0 và đã tạo tác động nghiệp vụ.

Đây là **rủi ro replay/duplicate sau restore**. Bảo vệ đúng là **consumer idempotency và đối soát database**, không phải “restore xong thì không có duplicate”.

### 5.5. Tại sao backup message stores không phải giải pháp realtime duy nhất?

- Không có bản mới hoàn toàn sau mỗi publish.
- Quá trình backup nhất quán đòi kế hoạch dừng/điều phối, đặc biệt với cluster.
- Restore khó nếu node identity/versions/topology thay đổi.
- Dữ liệu có thể đã được consumer ACK giữa hai mốc backup.
- Một snapshot cũ có thể mất những message mới nhất chưa nằm trong bản chụp.
- Backup không khắc phục việc publisher chưa từng phát event vì app crash trước publish.

Nếu dữ liệu nghiệp vụ quan trọng, nên giữ **nguồn event bền vững (outbox/event log)** để replay có kiểm soát. Backup broker vẫn có giá trị cho DR, nhưng không thay toàn bộ cơ chế delivery.

## 6. Sao chép (replication): cluster, classic queue và quorum queue

### 6.1. Cluster có ba node không đồng nghĩa ba bản message

Giả sử một cluster:

```mermaid
flowchart LR
    P["Publisher"] --> A["Node A"]
    A <-->|"metadata / routing"| B["Node B"]
    B <-->|"metadata / routing"| C["Node C"]
    A <-->|"metadata / routing"| C
    B --> Q["Classic queue<br/>message store trên B"]
```

Tài nguyên như exchange/binding/vhost **được chia sẻ/replicated trong metadata**, nhưng một **classic queue trong RabbitMQ 4.x là non-replicated**. Nếu queue dữ liệu nằm ở node B và storage của B mất vĩnh viễn, việc node A/C còn definitions không tạo lại được những message đó.

**Bài học:** Chọn **queue type** đúng, không chỉ chọn số node broker. Việc producer kết nối node A nhưng queue leader nằm ở B không làm publish được “cất vào tất cả node” một cách tự động.

### 6.2. Quorum queue sao chép trạng thái tới các thành viên

```mermaid
flowchart LR
    P["Publisher"] --> L["Quorum leader<br/>Node A"]
    L --> F1["Follower<br/>Node B"]
    L --> F2["Follower<br/>Node C"]
    L -. "quorum commit (2/3)" .-> ACK["Publisher confirm ACK"]
    F1 -. "đa số" .-> ACK
    ACK --> P
```

Quorum queue sử dụng cơ chế đồng thuận kiểu **Raft**:

- Mỗi queue có **leader** và các **member replicas** (follower).
- Các thay đổi trạng thái queue được ghi/replicated theo quy tắc của queue.
- Publisher confirm được phát khi message đạt mức chấp nhận bởi **đa số thành viên** theo ngữ nghĩa quorum.
- Nếu leader thất bại nhưng còn đa số thành viên online có thể liên lạc, queue có thể bầu leader mới.
- Trong thời gian bầu leader, hoạt động có thể bị tạm dừng hoặc tăng latency; **replication không có nghĩa zero downtime tuyệt đối**.

### 6.3. Bảng chịu lỗi của quorum queue

| Số thành viên quorum queue | Majority cần thiết | Số thành viên có thể mất đồng thời mà vẫn còn majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |

Tính toán trên là **mức chịu mất thành viên** khi các thành viên còn lại có thể liên lạc và storage không bị hỏng ngoài mô hình. Nó **không** nghĩa mất 1/3 node luôn được bảo đảm “không mất một message nào” nếu publisher chưa nhận confirm, mọi replica cùng hỏng hoặc message bị xóa đúng theo logic.

**Vì sao ba thành viên thường hợp lý hơn hai?** Với hai thành viên, majority cần cả hai; mất một thành viên thì queue không có majority. Ba thành viên chịu được một lỗi node mà không đòi số node lớn bất thường.

### 6.4. Quorum queue chịu lỗi node, không chịu mọi dạng lỗi

| Sự cố | Quorum queue giúp gì? | Điều vẫn phải xử lý |
| --- | --- | --- |
| Leader node crash | Có thể bầu leader mới khi còn majority | Publisher reconnect/timeout, in-flight UNKNOWN |
| Một node mất storage, 3-member quorum còn 2 thành viên | Có thể tiếp tục và phục hồi thành viên | Kiểm tra replica/member health, thay node đúng quy trình |
| 2/3 thành viên mất liên lạc | Không còn majority, queue không khả dụng | Dừng retry nóng; phục hồi quorum/network |
| Toàn bộ storage/region bị hủy | Replicas cùng hư hại | Backup/DR ở failure domain khác |
| Operator xóa queue hoặc purge | Các replica phản ánh trạng thái mới | Backup/event replay, RBAC/approvals |
| Consumer ACK trước DB commit | Broker có thể loại message hợp lệ | Sửa consumer ACK timing, outbox/idempotency |
| Sai routing key, không queue nhận | Quorum queue không nhận message | `mandatory`/returns, kiểm tra binding |
| Message TTL hết hạn hoặc max-length loại message | Không giữ mãi | Chính sách retention, DLX và monitoring |

### 6.5. Classic queue và stream là lựa chọn khác nhau

- **Classic queue (RabbitMQ 4.x):** queue kiểu truyền thống, không replicate nội dung; có thể phù hợp workload chịu được mất dữ liệu hoặc có thể tái tạo.
- **Quorum queue:** replicated durable queue, phù hợp event/command nghiệp vụ cần chịu lỗi node và nhận delivery theo queue.
- **Streams:** log bất biến theo mô hình append-only, có replication và retention để đọc lại trong phạm vi lưu giữ; phù hợp workload cần replay/throughput lớn. **Retention không phải backup vô thời hạn.**
- **Exclusive/auto-delete queue:** gắn với vòng đời connection/consumer và có thể biến mất; không dùng làm kho lưu dữ liệu quan trọng dài hạn.

Không chọn classic queue vì thấy từ `durable` rồi kết luận nó đã được replicate. Không chọn stream chỉ vì muốn “backup” mà chưa hiểu semantics retention, protocol và consumer offset.

## 7. Vì sao replication không thay thế backup?

### 7.1. Sự cố vật lý và sự cố logic là hai trục khác nhau

Replication giải quyết một nhóm vấn đề như:

```text
Node B hỏng phần cứng
    → leader/replica khác còn quorum
    → queue vẫn có thể phục vụ sau failover
```

Backup và nguồn replay giải quyết những vấn đề khác:

```text
Admin lỡ xóa queue lúc 14:00
    → mọi replica đều ghi nhận queue bị xóa
    → cần bản backup trước 14:00 hoặc replay từ event store
```

**Một bản sao đồng bộ tốt thường sao chép cả lỗi logic đã được chấp nhận**. Khi thiết kế kiểm soát rủi ro, hãy hỏi: “Nếu người dùng vô tình purge queue, cơ chế nào giữ được nội dung trước khi purge?”

### 7.2. Ma trận kết hợp

| Có backup? | Có replication? | Điều có thể kỳ vọng | Điểm còn yếu |
| --- | --- | --- | --- |
| Không | Không | Vận hành đơn giản nhất | Mất node/storage có thể mất dữ liệu |
| Có | Không | Có thể restore bản ở mốc trước | Downtime và mất dữ liệu sau mốc backup |
| Không | Có | Chịu một số lỗi node khi có majority | Xóa nhầm, lỗi logic và thiên tai cùng failure domain |
| Có | Có | Có HA và khả năng phục hồi từ mốc backup | Vẫn cần publisher/consumer correctness và restore drill |

**Cả backup + replication vẫn không đảm bảo một order event từng được phát.** Nếu ứng dụng commit Order DB nhưng crash trước khi gọi publish, không bản sao queue hoặc broker backup nào chứa event đó. Cần outbox hoặc cơ chế tương đương.

## 8. Đường đi dữ liệu: chỗ nào có thể mất message?

### 8.1. Sơ đồ end-to-end

```mermaid
flowchart TD
    API["Order API"] --> DB["DB transaction:<br/>Order + Outbox event"]
    DB --> PUB["Outbox publisher"]
    PUB --> X["Exchange<br/>orders.events"]
    X -->|"binding orders.created"| Q["Quorum queue<br/>billing.orders.q"]
    Q --> C["Billing consumer<br/>manual ACK"]
    C --> BILL["DB transaction:<br/>Invoice + processed_event"]
    BILL --> CA["Consumer ACK"]
    X -. "NO_ROUTE" .-> RET["Publisher basic.return<br/>mandatory=true"]
    Q -. "broker confirm ACK" .-> PUB
    PUB -. "NACK/UNKNOWN" .-> DB
    C -. "lỗi vĩnh viễn" .-> DLX["DLX → DLQ"]
```

Có thể chia hành trình thành năm ranh giới:

1. **Order DB commit → publisher bắt đầu gửi:** transactional outbox giữ event chưa được phát.
2. **Publisher → RabbitMQ exchange:** publisher confirm nhận trách nhiệm ở broker.
3. **Exchange → queue:** binding, routing key và `mandatory`/returns xác định có đích nhận.
4. **Queue → consumer:** durable/quorum semantics, delivery state và manual ACK.
5. **Consumer → Billing DB:** transaction idempotent, commit trước ACK.

Nếu chỉ triển khai bước 4 nhưng bỏ bước 1/2/3/5, **không thể khẳng định end-to-end không mất đơn hàng**.

### 8.2. Bảng lỗi theo từng ranh giới

| Thời điểm lỗi | Điều có thể xảy ra | Cơ chế khắc phục |
| --- | --- | --- |
| Order DB commit, ứng dụng crash trước publish | Không có message trên broker | Transactional outbox lưu event cùng transaction |
| Publisher gửi bytes nhưng connection đứt | Publish có thể chưa đến hoặc đã đến broker | Publisher confirms, UNKNOWN + replay theo ID |
| Exchange không có binding | Broker có thể xác nhận ACK nhưng drop unroutable | `mandatory=true` + return handler |
| Node giữ classic queue bị hỏng vĩnh viễn | Message chưa ACK có thể mất | Quorum queue/replication + storage/DR |
| Quorum mất đa số | Queue có thể không khả dụng; confirms chậm/timeout | Backpressure/outbox, phục hồi quorum |
| Consumer nhận nhưng chưa ACK và crash | Broker thường requeue delivery | Manual ACK + reconnect + idempotency |
| Consumer ACK trước khi ghi DB | Message bị loại dù business thất bại | Chỉ ACK sau khi commit |
| Consumer commit DB rồi ACK thất lạc | Có thể redelivery và xử lý trùng | Unique event ID + idempotency |
| Consumer NACK `requeue=false` nhưng thiếu DLX | Message có thể bị discard | Cấu hình DLX/DLQ và kiểm thử |
| TTL/max-length policy loại message | Message không còn ở queue | Retention/limits đúng SLA, dead-letter monitoring |
| Admin xóa queue | Replica không giữ bản “trước xóa” | RBAC, change approval, backup/event replay |

### 8.3. Rủi ro do client API

Không nên dựa vào:

```java
channel.basicPublish("orders.events", "orders.created",
        null, body);
System.out.println("Đã gửi thành công");
```

Việc method trả về chỉ phản ánh **thao tác API chưa báo exception ngay**, không chứng minh đã nhận confirm. Một mẫu tốt phải bật confirm mode và xử lý ACK/NACK/timeout; nếu routing quan trọng thì bật `mandatory`, nhận `basic.return`.

## 9. Độ bền khi publisher gửi: durable, persistent và confirms

### 9.1. Ba cài đặt bổ sung nhau

**Durable exchange:** metadata exchange vẫn tồn tại qua broker restart.

**Durable queue:** queue definition tồn tại qua restart theo queue type. Classic durable queue **không đồng nghĩa replicated**.

**Persistent message:** publisher đặt `deliveryMode=2` để yêu cầu persistence (đặc biệt quan trọng với classic queue). Quorum queue có ngữ nghĩa luôn lưu bền của queue type.

**Publisher confirm:** broker gửi tín hiệu đã xử lý publish; với persistent message vào durable queue, confirm liên quan đến persistence theo ngữ nghĩa RabbitMQ; quorum queue yêu cầu quorum replicas chấp nhận.

Ví dụ Java:

```java
AMQP.BasicProperties properties =
        new AMQP.BasicProperties.Builder()
                .deliveryMode(2)       // persistent
                .contentType("application/json")
                .messageId("evt-1001") // stable business event ID
                .build();

channel.confirmSelect();
channel.basicPublish(
        "orders.events",
        "orders.created",
        true,  // mandatory
        properties,
        jsonBytes);
channel.waitForConfirmsOrDie(5_000);
```

**Nhưng vẫn chưa đủ:** Nếu broker trả `basic.return` vì không có queue nhận, publisher có thể nhận confirm ACK; phải kiểm tra return. Nếu publisher mất connection trước confirm, trạng thái UNKNOWN; cần outbox.

### 9.2. NACK không phải NO_ROUTE và timeout không phải NACK

| Tín hiệu | Kết luận đúng |
| --- | --- |
| `basic.ack` publisher confirm | Broker đã xử lý publish theo hợp đồng confirm |
| `basic.nack` publisher confirm | Broker báo xử lý publish không thành công |
| `basic.return(NO_ROUTE)` | Mandatory publish không route được theo đường xử lý tương ứng |
| Timeout/chưa thấy confirm | **UNKNOWN**: có thể broker đã nhận rồi ACK bị mất |
| Consumer `basic.ack` | Consumer xác nhận một delivery; không liên quan ACK publisher |
| Consumer `basic.nack(requeue=true)` | Yêu cầu trả lại queue nguồn; không tự tạo retry delay |

Không được đánh dấu outbox là `FAILED` chỉ vì timeout rồi gửi lại với event ID mới. Giữ event ID cũ để consumer dedupe khi publish thật ra đã đến broker.

### 9.3. Alternate exchange và DLX không phải bản backup

- **Alternate exchange (AE):** có thể route publish không khớp binding sang queue dự phòng.
- **Dead-letter exchange (DLX):** route message đã vào queue rồi bị reject/expired/max-length/delivery-limit.
- **Retry queue:** dùng TTL/scheduler/backoff theo topology được thiết kế.

Chúng hỗ trợ recovery **trong vận hành message**, nhưng bản thân queue đích cũng có thể lỗi, bị xóa, hết TTL hay thiếu tài nguyên. Không coi AE/DLX là “backup vô thời hạn”.

## 10. Java client — publisher có confirms và mandatory returns

Đoạn code dưới đây minh họa một publisher gửi **một event mỗi lần chờ** để dễ suy luận về mức độ an toàn. Trong workload lớn có thể chuyển sang batch hoặc asynchronous confirms và map theo publish sequence number.

**Điều kiện:** Hạ tầng đã tạo exchange `orders.events` và một queue durable/quorum có binding `orders.created` trong vhost đúng. Ví dụ **không tự khai báo topology sản xuất bằng user runtime**.

### 10.1. Dependency

Trong một dự án Maven dùng RabbitMQ Java client:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Phiên bản này dùng để minh họa API; trong dự án thật sử dụng bản được duyệt và tương thích với broker.

### 10.2. Ví dụ Java đầy đủ

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public class ReliableOrderPublisher {

    public enum PublishResult {
        BROKER_CONFIRMED,
        ROUTING_FAILED,
        BROKER_NACKED,
        UNKNOWN
    }

    public static PublishResult publish(
            Channel channel, String eventId, String json)
            throws Exception {

        // Caller bật confirm mode trên channel này một lần.
        AtomicBoolean returned = new AtomicBoolean(false);

        // Một publisher return listener phải được đăng ký
        // TRƯỚC khi publish. Để code này chỉ có một event
        // outstanding tại một thời điểm, listener có thể dùng
        // flag chung; production thường dùng correlation tracker.
        channel.addReturnListener(
                (replyCode, replyText, exchange, routingKey,
                 properties, body) -> {
                    if (eventId.equals(properties.getMessageId())) {
                        returned.set(true);
                        System.err.println(
                                "NO_ROUTE eventId=" + eventId
                                + ", reply=" + replyText);
                    }
                });

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .deliveryMode(2)
                        .contentType("application/json")
                        .build();

        try {
            channel.basicPublish(
                    "orders.events",
                    "orders.created",
                    true, // mandatory=true
                    props,
                    json.getBytes(StandardCharsets.UTF_8));

            boolean allAcked = channel.waitForConfirms(5_000);

            if (!allAcked) {
                return PublishResult.BROKER_NACKED;
            }
            if (returned.get()) {
                return PublishResult.ROUTING_FAILED;
            }
            return PublishResult.BROKER_CONFIRMED;
        } catch (Exception timeoutOrDisconnect) {
            // Tình trạng có thể UNKNOWN: broker đã nhận,
            // nhưng publisher chưa nhận được confirm.
            System.err.println("Publish uncertain: "
                    + timeoutOrDisconnect);
            return PublishResult.UNKNOWN;
        } finally {
            // Listener này chỉ thuộc một lần gọi.
            channel.clearReturnListeners();
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Production: vhost, credentials, TLS từ secret/config an toàn.

        try (Connection connection =
                    factory.newConnection("order-publisher");
             Channel channel = connection.createChannel()) {

            channel.confirmSelect();

            String eventId = UUID.randomUUID().toString();
            String eventJson = "{\"eventId\":\"" + eventId
                    + "\",\"orderId\":\"ORD-1001\"}";

            PublishResult result =
                    publish(channel, eventId, eventJson);
            System.out.println("Result = " + result);

            // Production:
            // - chỉ mark BROKER_CONFIRMED khi routing đã đúng;
            // - còn lại giữ outbox row để sửa/retry/đối soát.
        }
    }
}
```

**Lưu ý về cách triển khai:**

- Đoạn này **dành cho một channel do một publisher thread sở hữu**, một event outstanding tại một thời điểm. `clearReturnListeners` dọn listener của demo; **không làm vậy trên channel dùng chung callbacks của nhiều component**.
- Với thông lượng lớn, dùng một return listener dài hạn và **`messageId/attemptId` để correlate**, kèm publisher confirm sequence tracker, không thêm/xóa listener sau mỗi message.
- `waitForConfirms` có thể throw timeout/shutdown exception; trả `UNKNOWN` trong ví dụ là lựa chọn **bảo thủ**, bởi kết quả cuối chưa được biết.
- Một kết quả `BROKER_CONFIRMED` ở đây **không bằng** “đã tạo hóa đơn”; consumer cần ACK sau DB commit.
- Nếu exception do exchange không tồn tại hoặc `ACCESS_REFUSED`, phải sửa topology/ACL; không retry nóng cùng cấu hình lỗi.
- Trong hệ thống quan trọng, đừng tạo `UUID` mới khi retry **cùng sự kiện**; đọc `eventId` đã lưu trong outbox.

### 10.3. Tại sao callback phải đặt trước publish?

Nếu đăng ký return callback **sau** `basicPublish`, broker có thể đã gửi `basic.return` trước khi listener tồn tại; ứng dụng sẽ bỏ lỡ tín hiệu NO_ROUTE và đánh dấu thành công sai.

RabbitMQ gửi return trước publisher confirm cho mandatory unroutable publish. Với **một outstanding message**, kiểm tra flag sau khi nhận confirm là cách minh họa dễ theo dõi. Với nhiều message đồng thời, phải correlate theo ID để không đánh dấu nhầm event.

## 11. Java consumer — manual ACK sau nghiệp vụ idempotent

Một publisher an toàn vẫn có thể làm mất hiệu ứng nghiệp vụ nếu consumer ACK quá sớm.

### 11.1. Đường đi đúng

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Billing Consumer
    participant DB as Billing Database
    R-->>C: Deliver(eventId=evt-1001, tag=12)
    C->>DB: Transaction: create invoice + mark processed ID
    DB-->>C: COMMIT OK
    C->>R: basic.ack(tag=12)
    Note over C,R: Nếu ACK thất lạc,<br/>message có thể redeliver
```

### 11.2. Consumer Java minh họa

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class BillingManualAckConsumer {
    // Bắt buộc cung cấp triển khai dùng transaction DB thật.
    // Unique(eventId) phải nằm trong cùng transaction tạo hóa đơn.
    @FunctionalInterface
    public interface BillingBusinessService {
        void processIdempotentlyInTransaction(String eventJson)
                throws Exception;
    }

    public static String register(
            Channel channel, BillingBusinessService service)
            throws IOException {
        channel.basicQos(10); // prefetch cho subscription.

        return channel.basicConsume(
                "billing.orders.q",
                false, // AUTO ACK TẮT: phải ACK/NACK thủ công
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();

                    try {
                        String body = new String(
                                delivery.getBody(),
                                StandardCharsets.UTF_8);

                        // Contract của service:
                        // 1. Parse/validate eventId.
                        // 2. Trong CÙNG DB transaction:
                        //    unique processed_events(eventId);
                        //    nếu mới thì ghi hóa đơn.
                        // 3. Return CHỈ SAU KHI transaction commit.
                        service.processIdempotentlyInTransaction(body);

                        channel.basicAck(tag, false);
                    } catch (IllegalArgumentException permanent) {
                        // Chỉ an toàn nếu đã cấu hình DLX/DLQ phù hợp.
                        channel.basicNack(tag, false, false);
                    } catch (Exception temporary) {
                        // Chỉ minh họa: requeue ngay có thể lặp vô hạn.
                        channel.basicNack(tag, false, true);
                    }
                },
                consumerTag ->
                        System.out.println("Cancelled " + consumerTag));
    }
}
```

**Quan trọng:** Đây là **khung đăng ký consumer**, không phải chương trình có sẵn database. Ứng dụng phải cung cấp một triển khai `BillingBusinessService` bằng transaction nghiệp vụ thật, quản lý connection/channel lifecycle và gọi `register` sau khi thiết lập kết nối. Không thay logic commit bằng `System.out.println` rồi ACK và gọi đó là bảo đảm an toàn.

Đối với lỗi vĩnh viễn, nack `requeue=false` cần DLX đã được kiểm tra; nếu không, message có thể bị discard. Đối với lỗi tạm thời, retry cần delay/giới hạn, không requeue nóng vô hạn.

### 11.3. Idempotency và restore từ backup

Khi restore broker từ một backup cũ, message có thể được giao lại dù Billing đã commit một hóa đơn sau thời điểm snapshot. Nếu Billing có unique event ID được giữ trong DB, xử lý duplicate trở thành thao tác **no-op** an toàn.

Nếu Billing database cũng bị restore về một snapshot **khác mốc thời gian** với broker, phải đối soát trạng thái giữa hai hệ thống. Idempotency một mình không giải quyết mọi xung đột dữ liệu xuyên hệ thống nếu nguồn sự thật của business bị lùi về thời điểm khác.

## 12. Spring AMQP: cấu hình tối thiểu cho độ an toàn

Spring Boot giúp cấu hình publisher confirms/returns và listener ACK mode, nhưng không tự cấp một giao dịch nguyên tử DB↔RabbitMQ.

### 12.1. Ví dụ application.yml

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

**Phân biệt Spring `acknowledge-mode: auto` với AMQP `autoAck=true`:**

- Spring `AUTO`: listener chạy; khi return thành công, container thường **gửi consumer ACK** theo cấu hình.
- AMQP `autoAck=true` / Spring `NONE`: broker coi message đã xác nhận khi giao; app không có cơ hội ACK sau commit.
- Spring `MANUAL`: listener tự gọi `basicAck`/`basicNack` trên đúng channel/tag.

Với `default-requeue-rejected=false`, listener exception thường dẫn đến không requeue, cần DLX nếu muốn giữ message lỗi. Không xem thuộc tính này là “tự có DLQ”.

### 12.2. Publisher dùng CorrelationData

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

import java.util.UUID;
import java.util.concurrent.TimeUnit;

public class SpringOrderPublisher {
    private final RabbitTemplate template;

    public SpringOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public boolean send(String eventId, String json) throws Exception {
        String attemptId = eventId + "-" + UUID.randomUUID();
        CorrelationData correlation = new CorrelationData(attemptId);

        template.convertAndSend(
                "orders.events", "orders.created", json,
                message -> {
                    message.getMessageProperties()
                            .setMessageId(eventId);
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(5, TimeUnit.SECONDS);

        return confirm.isAck()
                && correlation.getReturned() == null;
        // Production: xử lý NACK, timeout, returned,
        // cùng outbox và retry có eventId ổn định.
    }
}
```

Ví dụ dùng Spring AMQP có `CorrelationData.getReturned()` trong các phiên bản hỗ trợ, và giả định cấu hình correlated confirms + returns/mandatory đã bật. Hệ thống production nên kiểm tra API theo đúng dependency version, quản lý correlation state/outbox và phân biệt timeout UNKNOWN.

### 12.3. Listener annotation

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SpringBillingListener {

    @RabbitListener(queues = "billing.orders.q")
    public void onOrderEvent(String eventJson) {
        // Validate + idempotent DB transaction.
        billingServiceCommit(eventJson);
        // Spring AUTO ACK sau khi listener thành công.
    }

    private void billingServiceCommit(String eventJson) {
        // Implement nghiệp vụ thật; exception phải được lan truyền
        // nếu chưa commit thành công.
        throw new UnsupportedOperationException(
                "Replace with transactional Billing service");
    }
}
```

Đây là mảnh khung. Trong production listener nên gọi một service thực thi transaction và xử lý lỗi. Không nuốt exception rồi return thành công, vì container có thể ACK message dù nghiệp vụ đã thất bại.

## 13. RPO và RTO: đưa yêu cầu “không mất dữ liệu” thành con số

### 13.1. RPO — chấp nhận mất dữ liệu tối đa đến mốc nào?

**Recovery Point Objective (RPO)** là **mức dữ liệu có thể mất sau một sự cố nghiêm trọng**, thường biểu diễn bằng thời gian.

Ví dụ, nếu chỉ có một **backup snapshot mỗi 24 giờ**, một sự cố ngay trước lần snapshot tiếp theo có thể buộc bạn quay lại bản gần 24 giờ trước. Khi đó **RPO mục tiêu có thể tới 24 giờ**, không phải RPO=0.

Một thiết kế có **outbox durable và database backup/replication riêng**, có thể tái phát các sự kiện Order không nằm trong bản broker backup, nên mức RPO **nghiệp vụ** có thể tốt hơn RPO của message store RabbitMQ.

**Cần tránh nhầm:** Một hệ thống có quorum queue 3 thành viên không mặc định có “RPO=0 cho mọi lỗi”. Nếu tất cả thành viên cùng mất storage, bị xóa nhầm hoặc publisher chưa nhận ACK mà đã xóa event nguồn, bảo đảm thay đổi hoàn toàn.

### 13.2. RTO — khôi phục vận hành trong bao lâu?

**Recovery Time Objective (RTO)** là khoảng thời gian mục tiêu để hệ thống trở lại hoạt động chấp nhận được.

Ví dụ:

```text
Detect incident               : 5 phút
Dựng broker / restore metadata: 20 phút
Kiểm tra cluster/quorum       : 10 phút
Replay outbox & verify        : 25 phút
---------------------------------------
RTO mô phỏng                 : 60 phút
```

Đây là số **giả định để thực hành**, không phải cam kết RabbitMQ. RTO thực tế còn phụ thuộc storage restore speed, node identities, số queue, backlog, quy trình approvals và hạ tầng DR.

### 13.3. RPO/RTO theo loại lỗi

| Loại sự cố | Cơ chế chính | Điều phải đo |
| --- | --- | --- |
| Một node quorum queue chết | Majority replication/failover | Leader election time, publish pause, confirm latency |
| Cluster mất toàn bộ data directory | Backup/cold restore + event replay | Snapshot age, restore time, backlog replay |
| Publisher crash | Outbox, confirms và retry | Outbox age, unconfirmed rows, duplicates |
| Consumer crash | Manual ACK, broker redelivery, idempotency | Unacked recovery, business commit consistency |
| Xóa queue | Backup definitions + replay nguồn dữ liệu | Thời gian cấp phát topology, số event cần replay |
| Mất cả site/region | DR site, offsite backup hoặc thiết kế cross-cluster | Network/failover dependencies, DNS, secrets, cutover |
| Sai routing key | `mandatory` returns và topology review | Tỷ lệ unroutable, thời gian khắc phục và replay |

## 14. Tình huống thực tế: Order Service, Billing Service và DR

Giả sử hệ thống có:

- Order database: PostgreSQL, ghi `orders` và `outbox_events` trong một transaction.
- Order publisher: dùng RabbitMQ Java client hoặc Spring AMQP với correlated confirms.
- RabbitMQ: cluster 3 node; `billing.orders.q` là quorum queue với 3 members.
- Billing consumer: manual ACK/ Spring AUTO sau khi DB transaction hoàn tất.
- Billing database: lưu `invoices` và `processed_events(eventId)`.
- Backup: definitions JSON bảo mật hằng ngày, backup databases theo mục tiêu RPO, có DR runbook.

### 14.1. Khi một node RabbitMQ chết

1. Quorum queue còn 2/3 members online.
2. Có thể bầu leader mới sau một khoảng gián đoạn.
3. Publisher có thể thấy confirm delay/timeout; các event chưa confirm là UNKNOWN.
4. Outbox publisher retry với **cùng eventId**.
5. Billing consumer dedupe các event bị gửi lại.
6. Platform thay node/điều chỉnh queue membership theo runbook; xác nhận queue quay về trạng thái đủ members.

**Không vội xóa queue để “sửa queue không có leader”.** Hành động xóa có thể làm mất metadata/message và khiến cứu dữ liệu khó hơn.

### 14.2. Khi một queue bị xóa nhầm

1. Quorum replication không tự trả queue về trạng thái trước khi xóa.
2. Platform khôi phục **definitions/topology** từ IaC/backup.
3. Những message cũ **không tự quay lại** chỉ từ definitions.
4. Order Service xác định event cần replay từ outbox/event store/audit database.
5. Phát lại có cùng eventId, Billing idempotent và đối soát số invoice.
6. Điều tra nguyên nhân quyền `configure`/delete quá rộng, bổ sung approval và alert.

**Điều kiện để replay:** Một số hệ thống xóa outbox rows ngay sau khi broker xác nhận ACK. Khi đó **outbox không còn là kho lịch sử** để phục hồi những event đã được confirm trước khi queue bị xóa. Nếu SLA yêu cầu phục hồi hàng ngày/tuần các event đã gửi, phải có retention đủ dài, archive event, CDC log hoặc nguồn nghiệp vụ có thể tái dựng chính xác những event cần phát lại; việc chỉ giữ outbox *chưa gửi* không giải quyết trường hợp này.

### 14.3. Khi mất toàn bộ cụm

1. Kích hoạt DR theo mục tiêu RTO.
2. Quyết định **restore data directories** (nếu có cold backup tương thích) hay **dựng broker mới rồi import definitions + replay từ nguồn**.
3. Nếu restore data directories: kiểm tra node names/versions, nhất quán giữa các node và isolation; **không ghép snapshot cũ vào cluster production còn chạy**.
4. Nếu dựng mới: provision vhost, exchange, queue, binding, policies, users/permissions bằng IaC/definitions.
5. Kiểm tra queue type/members, publisher/consumer connectivity và quyền trước khi mở traffic.
6. Cho outbox publisher replay với rate limit, dùng idempotency để chống trùng.
7. Đối soát business counts và thiếu event; quan sát DLQ, returns, confirm timeout.
8. Chỉ kết thúc DR khi kiểm chứng nghiệp vụ, không chỉ khi UI báo cluster màu xanh.

## 15. Backup/restore drill — kiểm tra để tin vào backup

**Bản backup chưa từng restore thử là một giả định, không phải bằng chứng.**

Một cuộc diễn tập an toàn được làm trên **môi trường biệt lập**, không sử dụng credential production cho phép truy cập sai mục tiêu.

### 15.1. Diễn tập definitions-only

1. Export definitions từ môi trường lab có topology thử nghiệm.
2. Kiểm tra file JSON tồn tại, đúng size và lưu có mã hóa/quyền.
3. Provision một broker lab **trống** với phiên bản tương thích.
4. Import definitions.
5. Kiểm tra các vhost, exchange, queue, binding và policy được tái tạo.
6. **Xác minh queue message count không tự khôi phục** từ JSON; đây là kết quả mong đợi.
7. Publish một test event có eventId, xác nhận routing/returns/consumer ACK.

Có thể kiểm tra bằng:

```bash
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_queues -p / name type durable messages_ready messages_unacknowledged
rabbitmqctl list_bindings -p / source_name destination_name routing_key
rabbitmqctl list_policies -p /
```

Lệnh/field có thể thay đổi giữa các phiên bản; dùng help của CLI thực tế khi cần.

### 15.2. Diễn tập quorum replication

Trên **cluster lab ba node** với một quorum queue ba thành viên:

1. Tạo 100 event có `eventId` duy nhất; publish persistent với confirms.
2. Kiểm chứng chúng đã được broker confirm và có route.
3. Kiểm tra queue membership trước sự cố.
4. Mô phỏng **mất một node** có kế hoạch.
5. Xác minh queue có thể tiếp tục sau failover khi còn majority, theo dõi confirm latency.
6. Khôi phục node; xác minh membership/health.
7. Kiểm tra xử lý phía consumer và số eventId đã commit.

Ví dụ lệnh kiểm tra quorum status khi có quyền:

```bash
rabbitmq-queues quorum_status --vhost "/" "billing.orders.q"
```

Lệnh này giúp xem trạng thái quorum queue; **không phải lệnh backup**. Không gộp bài kiểm tra này với thao tác phá hủy dữ liệu production.

### 15.3. Diễn tập khôi phục dữ liệu từ backup

Với cold backups đã chuẩn bị đúng quy trình:

- Restore vào môi trường **không kết nối** tới cụm production.
- Xác minh đúng node name, broker version, metadata và message stores.
- Kiểm tra quorum/queue state, message counts và tính đúng đắn nghiệp vụ.
- Dùng idempotent consumer xử lý những message có thể đã được ACK sau snapshot.
- Ghi nhận thời gian từng bước, kích thước backup, checksum và các bước thủ công.
- Đối chiếu số sự kiện tồn tại trong Order DB/outbox và số đã xử lý tại Billing DB.
- Kết luận RPO/RTO **đo được**, không chỉ “restore command chạy exit code 0”.

## 16. Quan sát thực tế: sao lưu, replication và reliability

### 16.1. Ba nhóm chỉ số độc lập

| Nhóm | Chỉ số nên có | Câu hỏi |
| --- | --- | --- |
| **Backup** | Last successful backup, age, size, checksum, last restore test, storage location | Có bản khôi phục dùng được và còn trong RPO không? |
| **Replication** | Queue type, member count, online members, leader, quorum availability, sync lag/status | Queue còn đa số và đủ dữ liệu xác nhận không? |
| **Delivery** | Publisher ACK/NACK/return/UNKNOWN, outbox age, Ready, Unacked, consumer ACK, redelivery, DLQ | Sự kiện có thật sự đi từ nguồn đến business commit không? |
| **Tài nguyên** | Broker disk/memory alarms, file descriptors, CPU, network, channel/connection counts | Có nghẽn khiến confirms/consumers bị chậm không? |
| **Nghiệp vụ** | Số order đã tạo, số invoice tương ứng, event ID chưa xử lý, duplicate count | Có bỏ sót hoặc xử lý trùng nghiệp vụ không? |

**Một dashboard “queue healthy” không đủ để chứng minh không mất order.** RabbitMQ chỉ quan sát dữ liệu mà nó nhận được; event chưa từng publish do ứng dụng crash có thể chỉ lộ ra khi so outbox và DB.

### 16.2. Lệnh hỗ trợ điều tra

```bash
# Metadata và queue trạng thái hiện tại.
rabbitmqctl list_queues -p / \
  name type durable messages_ready messages_unacknowledged consumers

# Cluster membership và trạng thái node.
rabbitmqctl cluster_status

# Chi tiết quorum queue cụ thể.
rabbitmq-queues quorum_status --vhost "/" "billing.orders.q"

# Kiểm tra đường routing và chính sách.
rabbitmqctl list_bindings -p / source_name destination_name routing_key
rabbitmqctl list_policies -p /

# Tham khảo node data directory (để lập kế hoạch, không copy live).
rabbitmq-diagnostics status
```

Tùy RabbitMQ version, CLI/columns có thể thay đổi. Các lệnh chỉ đọc không thay thế kiểm thử restore. Đặc biệt, một queue có `messages_ready=0` có thể do consumer đã ACK, message đang Unacked hoặc queue thật sự trống.

### 16.3. Resource alarms có liên quan đến data safety

Khi broker thiếu free disk hoặc dùng quá nhiều memory, RabbitMQ có thể **chặn publisher** qua cơ chế backpressure. Publisher thấy publish chậm, confirm timeout hoặc connection blocked.

Ứng dụng phải:

- Không coi timeout là “message chắc chắn thất bại”; trạng thái có thể UNKNOWN.
- Giữ outbox và retry với backoff.
- Hạn chế inflight/bytes để không làm sự cố broker lan sang heap JVM.
- Giám sát disk/memory alarms trước khi đánh giá queue type “không đáng tin cậy”.

Replication tiêu thụ disk/network; backup cũng cần storage/IO. Ba yếu tố phải được capacity plan cùng nhau.

## 17. Các nhầm lẫn rất dễ gây mất dữ liệu

| Ngộ nhận | Điều đúng |
| --- | --- |
| “Export definitions là backup toàn bộ RabbitMQ.” | **Không:** definitions không chứa message payload/backlog. |
| “Có 3 broker nodes thì classic queue có 3 bản message.” | **Không:** classic queue RabbitMQ 4.x không replicate nội dung. |
| “Quorum queue có 3 members thì dữ liệu miễn nhiễm mọi mất mát.” | **Không:** cần majority, publisher confirms, đúng routing và còn failure-domain/logic risks. |
| “Replication là backup.” | **Không:** xóa nhầm/purge có thể tác động tới mọi replica. |
| “Persistent message nghĩa là broker đã lưu thành công.” | **Không đủ:** publisher cần confirm để biết broker nhận trách nhiệm. |
| “Durable queue nghĩa là message không thể bị mất.” | **Không:** cần persistence/confirm và hiểu queue type/policies. |
| “ACK publisher nghĩa consumer đã ghi DB.” | **Không:** ACK publisher độc lập với consumer ACK. |
| “Consumer ACK trước commit giúp tăng throughput mà vẫn an toàn.” | **Không:** crash sau ACK có thể mất nghiệp vụ. |
| “Timeout confirm = message chưa tới broker.” | **Không:** UNKNOWN; retry có thể tạo duplicate. |
| “Sao lưu mỗi đêm có RPO=0.” | **Không:** snapshot có thể cũ gần 24 giờ. |
| “Copy /var/lib/rabbitmq khi node đang chạy là backup an toàn.” | **Không:** có nguy cơ snapshot không nhất quán. |
| “Restore node với tên mới vẫn luôn nhận toàn bộ quorum data.” | **Không:** RabbitMQ disk restore có ràng buộc node identity. |
| “Import definitions sẽ khôi phục các message đã ACK.” | **Không:** không có message trong definitions. |
| “Backup broker là đủ dù Order không có outbox.” | **Không:** event chưa publish không tồn tại trong broker. |
| “Có DLQ rồi thì message không thể mất.” | **Không:** phải có DLX/route, retention, capacity và vận hành đúng. |
| “Không cần consumer idempotent khi queue đã replicated.” | **Sai:** mất ACK hoặc restore cũ có thể gây redelivery/duplicate. |
| “Cluster bị mất majority, cứ tăng batch publish để chờ cho nhanh.” | **Sai:** cần phục hồi quorum, kiểm soát inflight và retry. |

## 18. Bài tập tình huống có đáp án

**Câu 1.** Platform mỗi đêm chạy `rabbitmqctl export_definitions`. Queue Billing có 5.000 message Ready. Sau khi mất cluster, import JSON sang broker trống. Có nhận lại 5.000 message không?

**Đáp án:** Không. JSON definitions dựng metadata/topology, không sao lưu message stores.

**Câu 2.** Cluster gồm 3 node nhưng queue Billing là classic queue RabbitMQ 4.x. Khi node giữ queue mất vĩnh viễn, hai node còn lại có đủ 2 bản message để failover không?

**Đáp án:** Không. Classic queue không replicate message. Muốn queue replicated cần quorum queue hoặc cấu trúc dữ liệu khác phù hợp.

**Câu 3.** Quorum queue có 3 members. Nếu một node ngừng hoạt động nhưng hai node còn lại thông suốt và giữ dữ liệu, quorum còn không?

**Đáp án:** Có, majority cần 2/3. Có thể bầu leader mới; availability có thể bị gián đoạn tạm thời.

**Câu 4.** Quorum queue 3 members mất kết nối hai node, chỉ một node còn hoạt động. Có thể tiếp tục xác nhận an toàn mọi publish không?

**Đáp án:** Không. Không còn majority, queue có thể không khả dụng/không confirm. Publisher phải giữ outbox và chờ phục hồi quorum.

**Câu 5.** Publisher gửi persistent event vào durable queue nhưng không bật publisher confirms. Connection mất ngay sau `basicPublish`. Có biết chắc event đã được lưu chưa?

**Đáp án:** Không. Việc method không ném exception không chứng minh broker đã nhận và persist; cần confirms và trạng thái UNKNOWN.

**Câu 6.** Publisher dùng confirms và nhận ACK khi routing key sai, không queue nào bind. Vì sao?

**Đáp án:** ACK cho biết broker đã xử lý publish, không bảo đảm route đến queue. Cần mandatory returns hoặc thiết kế AE và giám sát.

**Câu 7.** Consumer ACK ngay khi nhận rồi mới ghi hóa đơn. DB lỗi. Quorum queue có giữ lại event không?

**Đáp án:** Thường không: consumer đã ACK, broker có thể loại delivery. Quorum replication không sửa thứ tự ACK sai ở ứng dụng.

**Câu 8.** Consumer ghi hóa đơn thành công, sau đó mất connection trước ACK. Event được giao lại và tạo hóa đơn trùng. Bảo vệ gì?

**Đáp án:** Idempotent consumer: event ID ổn định, unique constraint trong cùng DB transaction với hóa đơn, ACK delivery mới sau khi phát hiện duplicate.

**Câu 9.** Backup message store tại T0. T1 consumer xử lý và ACK event A. T2 restore T0. Có thể thấy A lại không?

**Đáp án:** Có thể. Restore bản cũ làm sống lại message tồn tại tại T0. Cần đối soát và idempotency.

**Câu 10.** Có backup message store hằng 24 giờ, không có outbox và chưa có DR replica. RPO “0 phút” có đúng không?

**Đáp án:** Không. Tùy thời điểm sự cố, backup có thể lùi gần 24 giờ; còn event chưa publish vào broker thì bản backup không giúp được.

**Câu 11.** Vì sao không nên copy node data directory khi RabbitMQ vẫn đang chạy và message liên tục thay đổi?

**Đáp án:** Các file có thể không cùng một thời điểm nhất quán, dẫn đến snapshot không đáng tin cậy/khó restore. Dùng cold backup theo hướng dẫn phiên bản hoặc một giải pháp DR thiết kế riêng.

**Câu 12.** Một queue quorum được replication tốt, nhưng operator purge toàn bộ message. Có thể yêu cầu replica khác “đưa lại dữ liệu trước purge” không?

**Đáp án:** Không dựa vào replication như version history. Cần nguồn replay, backup trước khi purge và quy trình bảo vệ quyền thao tác.

**Câu 13.** Order API đã commit đơn hàng vào DB nhưng crash trước publish. Publisher confirms hay quorum queue có tự tạo event không?

**Đáp án:** Không. Dùng transactional outbox để event và Order được commit atomically trong cùng database.

**Câu 14.** DR restore đúng topology nhưng không có message store backup. Order DB giữ 40.000 outbox events chưa được gửi. Có cách nào tái tạo delivery không?

**Đáp án:** Có thể republish từ outbox sau khi kiểm tra topology và readiness, dùng stable eventId, confirms, returns và idempotent consumer.

**Câu 15.** Nếu một replica quorum sống trong cùng rack/ổ điện với hai replica còn lại, bài toán fault tolerance có thay đổi không?

**Đáp án:** Có. Các member có thể cùng hỏng vì một failure domain chung, nên bố trí node/storage/AZ độc lập theo điều kiện hạ tầng.

**Câu 16.** Platform có backup definitions nhưng chưa từng restore thử. Có thể khẳng định RTO 20 phút không?

**Đáp án:** Không. RTO phải được diễn tập và đo, kể cả provisioning, node identity, permissions, kiểm tra queue và replay dữ liệu.

**Câu 17.** RabbitMQ broker memory/disk alarm khiến confirms chậm. Việc retry nóng 10.000 publish/s có giúp đảm bảo không mất message không?

**Đáp án:** Không. Tăng tải và UNKNOWN. Cần outbox, rate limit, exponential backoff, quan sát resource alarms và xử lý nghẽn hạ tầng.

**Câu 18.** Vì sao backup RabbitMQ và backup Billing DB tại hai thời điểm khác nhau có thể gây rủi ro sau DR?

**Đáp án:** Trạng thái message và trạng thái invoice/processed-events không cùng mốc. Có thể duplicate hoặc thiếu business side effects; cần đối soát, source of truth và idempotency/replay phù hợp.

## 19. Checklist thiết kế và vận hành

- **Đã phân biệt backup definitions với message stores**, biết rõ cái gì có/không trong bản backup?
- **Đã chọn queue type** theo mục tiêu dữ liệu, không suy rằng cluster tự replicate classic queue?
- **Đã tính quorum majority và failure domains**, có kế hoạch phục hồi member/node?
- **Đã đặt durable topology/persistent message/publisher confirms** theo hợp đồng phát?
- **Đã bật mandatory returns** khi nghiệp vụ yêu cầu route tới queue nhất định?
- **Có transactional outbox/event store** cho event quan trọng chưa publish hoặc UNKNOWN?
- **Consumer ACK sau business commit** và có dedupe theo event ID ổn định?
- **Có retry/DLX/DLQ** với routing, TTL, delivery-limit, capacity và owner rõ ràng?
- **Đã lập RPO/RTO** cho từng tình huống node loss, cluster loss, xóa nhầm và mất site?
- **Backups được mã hóa và phân quyền**, đặc biệt file definitions chứa password hashes?
- **Có diễn tập restore** đúng node identities, phiên bản và cluster metadata?
- **Đã thử replay sau restore** và chứng minh consumer không tạo side effects trùng?
- **Đã đối soát Order DB/outbox với Billing DB**, không chỉ xem queue messages Ready?
- **Có giám sát quorum membership, confirms/returns, Unacked, DLQ và resource alarms?**
- **Có chính sách quản trị quyền xóa/purge**, approval và lưu change log?
- **Có bản backup/offsite/failure-domain độc lập** phù hợp với mức thiệt hại cho phép?
- **Có tài liệu chỉ rõ giới hạn bảo đảm**, không tuyên bố tuyệt đối “zero loss” dưới mọi lỗi?
- **Có diễn tập mất một node, mất majority, mất kết nối publisher và xóa queue trên lab?**

## 20. Tổng kết

**Sao lưu, sao chép và bảo đảm không mất dữ liệu là ba lớp khác nhau:**

- **Backup** giúp trở về một bản đã lưu. Export definitions chỉ giữ topology/metadata, **không giữ message**. Message-store backup cần quy trình nhất quán, thường là cold backup; restore đòi xét node identity, phiên bản và khả năng replay.
- **Replication** giữ nhiều bản dữ liệu gần thời gian thực để chịu lỗi node. Trong RabbitMQ 4.x, **classic queue không replicate messages**; **quorum queue** dùng Raft/majority, nhưng không bảo vệ khỏi xóa nhầm, mất toàn bộ failure domain, sai ACK hoặc event chưa từng publish.
- **Delivery safety** cần nguồn sự kiện bền vững, publisher confirms, routing returns, durable/replicated queue, manual consumer ACK sau commit, retry/DLX và idempotency. Đây là tầng bảo vệ message **trong từng bước của luồng nghiệp vụ**.

**Không có một tính năng riêng lẻ nào đủ để bảo đảm “không mất order”.** Hãy định nghĩa rõ RPO/RTO, điều kiện lỗi, điểm chuyển trách nhiệm, thiết kế cả backup + replication + end-to-end delivery, rồi kiểm thử bằng **restore drill và đối soát dữ liệu nghiệp vụ**.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup)
- [RabbitMQ — Schema Definition Export and Import](https://www.rabbitmq.com/docs/definitions)
- [RabbitMQ — Reliability and Data Safety Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues, Majority, Data Safety](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Streams and Retention](https://www.rabbitmq.com/docs/streams)
- [RabbitMQ — Publishers and Routing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — CLI rabbitmq-queues Reference](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template-confirms.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
