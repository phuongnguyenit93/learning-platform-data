# Phân biệt classic queue không sao chép với quorum queue và stream

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích vì sao **ba RabbitMQ nodes trong cùng cluster** không đồng nghĩa mỗi queue có ba bản sao message.
2. Phân biệt **classic queue không sao chép**, **quorum queue sao chép theo đồng thuận đa số** và **stream dạng append-only log** theo mô hình lưu trữ, đọc, xác nhận và phục hồi.
3. Tính số replica cần hoạt động để một quorum queue/stream có thể tiếp tục phục vụ khi mất node hoặc mạng bị chia cắt.
4. Chọn đúng queue type cho tác vụ, giao dịch quan trọng, replay sự kiện, fan-out, RPC reply hoặc hàng đợi tạm.
5. Khai báo ba loại tài nguyên bằng RabbitMQ Java Client hoặc Spring AMQP và hiểu vì sao không thể đổi `x-queue-type` trên queue đang có dữ liệu bằng policy.
6. Kiểm thử broker restart, mất leader, mất majority, publish confirms, consumer ACK và stream replay trong lab cluster ba node.
7. Nhận diện các rủi ro còn lại: duplicate delivery, DLX không được bảo đảm mặc định, stream retention, kết nối vào replica, disk failure và phương án migration.

Đây là bài thuộc chương **Cụm và tính sẵn sàng** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module xây dựng hệ thống nhắn tin bất đồng bộ dùng exchange, queue, binding, routing qua Java/Spring AMQP; đồng thời thực hành publisher confirms, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Khi chuyển từ một RabbitMQ node sang cluster, **loại queue** quyết định phần lớn khả năng giữ message và tiếp tục hoạt động khi node lỗi.

> **Ngữ cảnh phiên bản:** Tài liệu so sánh RabbitMQ **4.x** tại tháng 11/2026. **Classic queue mirroring đã bị loại bỏ từ RabbitMQ 4.0**. Các release cũ 3.x từng có mirrored classic queues, nhưng không nên thiết kế hệ thống mới dựa vào cơ chế cũ. Những tính năng riêng của RabbitMQ 4.3/4.4 được ghi rõ phiên bản.

## 1. Cluster không đồng nghĩa message được sao chép

RabbitMQ cluster cho phép nhiều node cùng cung cấp môi trường nhắn tin chung: metadata về vhost, exchange, queue và binding được chia sẻ theo cơ chế cluster, client có thể kết nối vào một node để thao tác với queue nằm trên node khác.

Tuy nhiên, **metadata được chia sẻ không có nghĩa dữ liệu của từng queue được nhân bản**. Số bản sao tùy thuộc queue type và member placement.

Giả sử cluster gồm ba node A, B, C; exchange `orders.events.x` nhận message `OrderCreated`.

~~~mermaid
flowchart TB
    P["Producer"] --> A["RabbitMQ node A"]
    A --- B["RabbitMQ node B"]
    B --- C["RabbitMQ node C"]
    C --- A
    A --> X{"orders.events.x"}
    X --> CQ[("orders.classic.q<br/>dữ liệu chỉ ở node A")]
    X --> QQ[("orders.quorum.q<br/>replica A + B + C")]
    X --> SQ[("orders.stream<br/>log replica A + B + C")]
~~~

Sơ đồ minh họa **một cách đặt leader/replica có thể xảy ra**, không phải mặc định mọi tài nguyên sẽ có leader trên A hoặc mọi cluster ba node luôn tự chọn đúng ba replica. Phải **xác minh membership thực tế** sau khi khai báo.

Khi node A gặp sự cố:

- **Classic queue đặt dữ liệu trên A:** queue có thể **không phục vụ được** dù node B/C vẫn chạy. Nếu dữ liệu đĩa của A còn nguyên và node A quay lại, queue có thể phục hồi. Nếu mất hẳn storage A, các message chỉ ở A có nguy cơ mất.
- **Quorum queue có thành viên A, B, C:** nếu B và C còn online và liên lạc được, **2/3** là majority; RabbitMQ có thể chọn leader mới và tiếp tục hoạt động sau thời gian failover.
- **Stream có replica A, B, C:** nếu còn majority và các điều kiện replica thích hợp được đáp ứng, stream tiếp tục đọc/ghi qua leader mới; các bản ghi **không tự bị xóa chỉ vì một consumer đã đọc**.

**Kết luận:** cluster là hạ tầng, còn **replication + quorum + client recovery** mới tạo ra mức sẵn sàng của dữ liệu mong muốn.

## 2. Bảng so sánh quyết định nhanh

| Tiêu chí | Classic queue **không sao chép** | Quorum queue | Stream |
| --- | --- | --- | --- |
| Mô hình | Queue FIFO cho workload thông thường | **Replicated queue** với leader và follower theo Raft | **Replicated append-only log** |
| Số replica dữ liệu | **Một** node sở hữu dữ liệu queue | Nhiều thành viên, mặc định tối đa 3 tùy cluster | Nhiều replica, điều chỉnh bằng stream replication configuration |
| Mất node chứa dữ liệu/leader | Classic queue không có follower để tự thay | Có thể elect leader mới khi còn majority | Có thể elect leader mới khi còn majority |
| Cách tiêu thụ | **Destructive consumption:** ACK hoàn tất và loại message khỏi queue | **Destructive consumption:** ACK hoàn tất và loại khỏi hàng đợi logic | **Non-destructive:** đọc theo offset, ACK không xóa log |
| Một event, nhiều consumer đọc độc lập | Thường cần **nhiều queue** và bindings | Thường cần **nhiều queue** và bindings | Nhiều nhóm/consumer đọc lại **cùng stream** |
| Replay các message đã ACK | Không có replay tự nhiên sau khi bị xóa | Không có replay tự nhiên sau khi bị xóa | **Có**, trong phạm vi retention còn giữ |
| Durable / transient | Có thể durable hoặc transient | **Luôn durable**; không exclusive | **Luôn durable**; không exclusive |
| Message TTL | Hỗ trợ | Hỗ trợ | Không dùng message TTL kiểu queue; dùng **retention** |
| DLX / poison handling | DLX; không có broker poison limit kiểu quorum | DLX, delivery limit, có tùy chọn **at-least-once dead-lettering** | Không hỗ trợ DLX truyền thống; cần error stream/ứng dụng |
| Priority | Classic priority queue với `x-max-priority` | Hỗ trợ priority; 4.3+ có **32 mức (0–31)** | Không có message priority |
| Server-named/exclusive temporary queue | **Phù hợp** | Không phù hợp / không hỗ trợ exclusive | Không phù hợp / không hỗ trợ exclusive |
| Backlog rất lớn, fan-out, analytics/replay | Không phải lựa chọn tối ưu khi backlog lớn | Hợp work queue quan trọng; backlog cực lớn có thể bất lợi | Thường phù hợp hơn với **log lớn và replay** |
| Chi phí | Ít overhead sao chép | Replication/consensus và disk I/O | Replication + lưu nhiều sự kiện đến khi retention dọn |
| Use case gợi ý | RPC replies, ephemeral work, dữ liệu có thể tái tạo | Đơn hàng, thanh toán, công việc cần HA và ACK | Event sourcing, audit/replay, nhiều hệ thống cùng đọc |

**Không có “queue type tốt nhất tuyệt đối”.** Classic tối giản cho dữ liệu có thể tái tạo; quorum ưu tiên an toàn của **work queue**; stream ưu tiên **log và khả năng đọc lại**. Một hệ thống có thể dùng cả ba loại trong cùng vhost.

## 3. Classic queue: durable nhưng không tự có replica

### 3.1. Vòng đời message

Với classic queue durable:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant X as Exchange
    participant Q as Classic queue tại node A
    participant C as Consumer
    P->>X: basic.publish (persistent)
    X->>Q: Route đến queue
    Q-->>P: publisher confirm (nếu bật)
    Q->>C: Deliver
    C->>C: Xử lý nghiệp vụ
    C-->>Q: basic.ack
    Note over Q: Message được loại khỏi queue logic
~~~

**Durable queue** giữ khai báo queue qua restart có kiểm soát, và **persistent message** giúp dữ liệu được broker lưu bền vững theo cơ chế classic queue khi kết hợp publisher confirm. Nhưng **durability không phải replication**: dữ liệu vẫn có thể chỉ nằm trên ổ đĩa của node sở hữu queue.

Với classic queue trên RabbitMQ 4.x:

- Không có mirrored queue replicas.
- Nhiều publisher/consumer có thể kết nối qua node khác; RabbitMQ định tuyến operations nội bộ về node sở hữu queue. Việc client kết nối B **không biến B thành bản sao queue trên A**.
- Node sở hữu queue bị dừng → queue không thể phục vụ bình thường cho tới khi node đó quay lại hoặc có biện pháp phục hồi dữ liệu riêng.
- Mất storage của node sở hữu → message không được bảo vệ nhờ một bản sao quorum trong cluster.
- Có thể sử dụng TTL, queue length, priorities, exclusive/auto-delete queues và DLX cho nhiều trường hợp.

### 3.2. Classic phù hợp khi nào?

Ví dụ:

- Reply queue của RPC, queue độc quyền do broker tự cấp tên, thời gian sống ngắn.
- Đường xử lý mà message có thể **tạo lại từ hệ thống nguồn** và chấp nhận rủi ro mất node.
- Trường hợp độ đơn giản, tài nguyên ít và nhu cầu độc lập client cao hơn khả năng HA.
- Những queue phụ trợ không chứa business event duy nhất, có quy trình rebuild rõ.

**Không chọn classic chỉ vì “cluster đã có ba node”.** Nếu sự kiện thanh toán chỉ có một bản và không thể dựng lại, classic non-replicated là một rủi ro cần được phê duyệt rõ ràng.

### 3.3. Classic version 2 không phải replication version 2

RabbitMQ hiện dùng classic queue storage implementation **version 2**. Đây là **thay đổi cấu trúc lưu dữ liệu trên đĩa**, không phải “hai replica”. Classic queue storage v1 đã bị loại từ RabbitMQ 4.0; nâng version storage không làm queue có follower.

## 4. Quorum queue: work queue có dữ liệu được sao chép

Quorum queue dựa trên **Raft consensus**. Mỗi queue có một **leader** và các **follower members**, trên các RabbitMQ nodes khác nhau. Client publish vào queue sẽ đi qua leader; thay đổi trạng thái được nhân bản và xác nhận bởi majority.

### 4.1. Bao nhiêu member là đủ?

Với `N` queue members, quorum cần:

\[
\operatorname{majority}(N) = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Tổng members của **một queue** | Majority | Có thể mất tối đa bao nhiêu members mà vẫn còn majority? |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Đây là **số thành viên của queue/stream**, không nhất thiết bằng tổng số node của RabbitMQ cluster. Một cluster năm node chứa quorum queue **chỉ ba member** thì queue ấy chịu được **một** member failure, không phải hai.

RabbitMQ mặc định dùng **tối đa ba member** cho quorum queue mới tùy kích thước và node khả dụng khi khai báo. Có thể điều chỉnh `x-quorum-initial-group-size`; số ba là mức tối thiểu có ý nghĩa phổ biến để chịu được một node failure.

~~~mermaid
flowchart TB
    PUB["Publisher"] --> LEAD["Leader A<br/>quorum.orders.q"]
    LEAD --> FB["Follower B"]
    LEAD --> FC["Follower C"]
    FB --> M["Majority: 2/3"]
    FC --> M
    M --> ACK["Publisher confirm ACK"]
    LEAD -. "A mất" .-> FAIL["Leader election giữa B, C"]
    FAIL --> NEW["Leader mới + tiếp tục phục vụ"]
~~~

**Quan trọng:** majority không có nghĩa mọi lỗi đều được che giấu hoàn toàn. Leader election, client reconnect, retries và network partitions có thể tạo một **khoảng gián đoạn**. Khi mất **2/3** members, queue không còn quorum và **không thể tiếp tục xử lý bình thường**, thay vì cố ghi với một member duy nhất.

### 4.2. Publisher confirm và dữ liệu đã commit

Quorum queue phát publisher confirm sau khi thông điệp được chấp nhận/ghi an toàn bởi **majority members** theo bảo đảm của queue. Điều này mạnh hơn một classic queue chỉ có một bản dữ liệu, nhưng có điều kiện:

- Producer **phải bật publisher confirms** và theo dõi ACK/NACK/timeout. Không nhận được confirm **không chứng minh** broker chưa nhận message.
- Queue phải thật sự có member replication tương ứng; quorum queue **một member** trên một node đơn **không có khả năng chịu lỗi node**.
- Broker vẫn có thể từ chối/không phục vụ khi mất majority; không được diễn giải “quorum = luôn sẵn sàng”.
- Sau khi consumer nhận message, cần **manual acknowledgement hoặc Spring `AUTO`** để chỉ đánh dấu hoàn tất sau khi nghiệp vụ commit.
- Khi ACK thất lạc, delivery có thể lặp lại; cần **idempotency theo event ID**.

### 4.3. Một số khả năng riêng

- **Poison message handling:** theo dõi các lần giao thất bại; từ RabbitMQ 4.0, delivery limit mặc định là **20**. Nếu vượt giới hạn, message có thể bị loại hoặc dead-letter khi DLX được cấu hình.
- **RabbitMQ 4.3 thay đổi cách tính delivery failures:** `basic.reject` (và connection loss) được xem là thất bại; `basic.nack` mang ý nghĩa trả lại delivery và **không tự tăng delivery-count** theo cách cũ. Hệ thống dựa vào quorum delivery limit để cắt retry phải kiểm tra ứng xử của phiên bản đang chạy.
- **DLX:** hỗ trợ reject/expired/delivery-limit và tùy chọn at-least-once dead-lettering khi đặt policy/config phù hợp. **Mặc định vẫn at-most-once** cho đường DLX.
- **Quorum strict priority:** từ RabbitMQ 4.3 có **32 mức 0–31**; khác classic queue chọn `x-max-priority` khi declare.
- **Không exclusive hay server-named temporary queue kiểu classic**; quorum queue thường là tài nguyên tồn tại lâu và cần HA.

### 4.4. Cần cấu hình DLX ngay cho poison messages

Thay vì cho rằng quorum tự động “giữ message lỗi vô hạn”, thiết kế:

~~~text
orders.quorum.q -- reject / expired / delivery_limit --> orders.dlx
orders.dlx ---------------------------------------------> orders.parking.q
                                                      (monitor + replay)
~~~

**Không nhầm hai bảo đảm:**

- Message trên quorum queue **đã publisher-confirmed** có bảo đảm replication theo majority.
- Message **đang chuyển sang DLQ** là **một bước publish riêng của broker**. Nếu yêu cầu an toàn hơn, cần bật chiến lược `at-least-once` (quorum source), `overflow=reject-publish` và DLX/target phù hợp; có thể phát sinh duplicate ở đích, nên vẫn phải idempotent.

## 5. Stream: append-only log được nhân bản, đọc theo offset

RabbitMQ stream **không phải “quorum queue đọc nhanh hơn”**. Nó là một log append-only trên disk, được replicate và có **non-destructive read semantics**.

### 5.1. Sự khác nhau căn bản khi ACK

Với classic/quorum queue:

~~~text
Message M1 -> Consumer A -> ACK -> M1 kết thúc vòng đời trong queue.
Consumer B ở cùng queue không thể tự rewind để đọc lại M1 đã ACK.
~~~

Với stream:

~~~text
offset 0: M1
offset 1: M2
offset 2: M3
offset 3: M4

Consumer A đọc offset 0..3 -> xử lý thành công
Consumer B bắt đầu từ offset 0 -> vẫn đọc lại được M1..M4
Consumer A restart từ offset đã lưu -> có thể đọc tiếp hoặc replay
~~~

Các record tồn tại đến khi **retention** loại bỏ những segment cũ; việc consumer đọc hoặc ACK **không xóa record**. Hệ thống thích hợp cho audit, event sourcing, phân tích theo thời gian, fan-out nhiều bộ xử lý và nhu cầu replay.

~~~mermaid
flowchart LR
    P["Producer"] --> S[("RabbitMQ Stream<br/>0, 1, 2, 3, 4, ...")]
    S -->|"offset 0..N"| A["Consumer Group A<br/>Indexing"]
    S -->|"offset 0..N"| B["Consumer Group B<br/>Analytics"]
    S -->|"offset N-2..N"| C["Consumer Group C<br/>Replay"]
    R["Retention max-age/max-length-bytes"] -->|Dọn segments cũ| S
~~~

### 5.2. Stream không dùng queue TTL và DLX truyền thống

| Đặc tính | Stream |
| --- | --- |
| Queue/message TTL kiểu classic | **Không**, dùng retention theo `max-age` hoặc `max-length-bytes` |
| DLX và poison-message delivery limit kiểu quorum | **Không** theo semantics queue |
| ACK từ AMQP 0-9-1 consumer | Cần để quản lý **flow credit**, **không xóa record** |
| Đọc từ đầu hoặc từ offset tùy chọn | Có `x-stream-offset` hoặc Stream Protocol offset APIs |
| Exclusive, auto-delete, non-durable | Không phù hợp / không hỗ trợ |
| Message priority và consumer priority kiểu queue | Không hỗ trợ |
| Disk | Lưu log, retention dọn theo **segments**, không phải mỗi record được ACK |

**Retention không bảo đảm lưu dữ liệu mãi mãi.** Nếu cấu hình `x-max-age=7D` hoặc `x-max-length-bytes`, record cũ sẽ dần bị loại theo segment. Một consumer offline quá lâu có thể mất khả năng replay từ offset cũ do retention đã xóa dữ liệu.

### 5.3. AMQP 0-9-1 và RabbitMQ Stream Protocol

Stream có thể được declare dưới dạng queue với `x-queue-type=stream` bằng RabbitMQ Java Client AMQP 0-9-1, bind vào exchange và consume bằng `basic.consume` với consumer argument `x-stream-offset`.

Tuy nhiên, **RabbitMQ Stream Protocol** và Java Stream Client được khuyến nghị khi cần đầy đủ năng lực stream (throughput cao, tracking offsets, deduplication, topology-aware connection, super streams). Stream protocol dùng **endpoint/plugin riêng**, không phải tự nhiên xuất hiện chỉ vì ứng dụng đã kết nối AMQP 0-9-1 trên port 5672.

Nếu dùng AMQP 0-9-1:

- Cần đặt **per-consumer `basicQos` prefetch** và manual ACK để điều tiết credit.
- Đặt consumer argument `x-stream-offset` bằng `first`, `next`, số offset hoặc thời điểm phù hợp.
- Khởi động consumer mới với `first` để **đọc lại**, nhưng ACK của consumer cũ **không xóa** các record trước đó.
- Không dùng global QoS cho stream AMQP 0-9-1 consumer.
- Khi đọc stream, cần kết nối vào **node có stream replica** (qua đúng topology/routing); với native Stream Client, topology discovery hỗ trợ lựa chọn node thích hợp.

### 5.4. Data safety của stream khác quorum

Cả stream và quorum queue đều dùng replication với majority. Nhưng stream chú trọng throughput/append log: publisher confirm sau khi dữ liệu được **replicate tới quorum**, song stream **không bắt buộc fsync xuống storage vật lý trước confirm** như quorum queue. Với hạ tầng có disk/power failures đồng thời, bảo đảm an toàn dữ liệu khác nhau. Đối với sự kiện giao dịch mà durability xác nhận là yêu cầu cao nhất, nên xem quorum queue trước khi chọn stream.

**Sao chép cũng không thay thế backup.** Cấu hình sai retention, xóa stream, mất toàn bộ majority hoặc disaster ở cùng một region vẫn có thể làm mất dữ liệu. Cần snapshot/backup và kế hoạch phục hồi tùy RPO/RTO.

## 6. Số node, leader và majority: các kịch bản cụ thể

Giả sử cluster A/B/C chạy bình thường. Quorum queue `orders.q` và stream `orders.s` đều đã xác minh có **ba replicas, phân bố một replica mỗi node**.

| Kịch bản | Classic queue chỉ ở A | Quorum 3 members A/B/C | Stream 3 replicas A/B/C |
| --- | --- | --- | --- |
| Cả ba node bình thường | Hoạt động | Hoạt động | Hoạt động |
| Mất B, A vẫn online | Classic trên A vẫn phục vụ | Còn 2/3 → có majority | Còn 2/3 → có majority |
| Mất A, B/C còn online | Classic trên A **không phục vụ được** | B/C elect leader, tạm gián đoạn rồi phục vụ | B/C elect leader, tạm gián đoạn rồi phục vụ |
| Mất A và B, chỉ C còn | Classic trên A không phục vụ | **Không có majority** | **Không có majority** |
| Partition A \| B+C | Classic trên A có thể có trạng thái phụ thuộc partition/cluster metadata; không có follower tự bù | B+C có majority; A không được tiếp tục commit độc lập | B+C có majority; A không được tiếp tục commit độc lập |
| A mất vĩnh viễn cả disk | Classic message chỉ ở A có nguy cơ mất | Có thể còn dữ liệu ở B/C nếu quorum-confirmed | Có thể còn log trên B/C nếu quorum-confirmed, với khác biệt fsync |

**Các điều kiện ẩn cần kiểm tra:** trạng thái metadata store, số replica thực tế, cấu hình mạng/TLS, quyền ứng dụng, server/client versions, chính sách partition và khả năng client reconnect. Majority của **queue members** không đảm bảo toàn bộ ứng dụng luôn hoạt động nếu client chỉ biết một hostname đã chết.

### 6.1. Tính majority không dựa vào số node đang nhìn thấy

Với **3 members cấu hình**, nếu A down và B/C online, majority vẫn là **2**, không phải “2 đang online nên chỉ cần 1”. Khi B cũng down, C không thể tự cho mình majority bằng cách đổi mẫu số.

Tương tự, cluster **hai node** với quorum queue hai member cần majority **2**; mất một node thì không còn quorum. Đây là lý do ba hoặc năm member thường có ý nghĩa hơn hai hoặc bốn.

### 6.2. Leader election không phải duplicate protection

Sau khi leader mới được bầu:

- Producer có thể **không biết** publish cuối cùng đã commit hay chưa nếu confirm bị mất. Retry publish có thể gây duplicate event.
- Consumer có thể đã commit DB nhưng ACK chưa đến broker. Broker redeliver message dù queue đã replicated an toàn.
- Khi stream consumer replay từ offset cũ, duplicate delivery là **hành vi bình thường** của cơ chế replay.

Vì vậy dùng stable event ID, consumer idempotent, outbox/transactional boundaries và state/offset checkpoints; **không tuyên bố exactly-once chỉ vì quorum**.

## 7. Cách khai báo ba loại bằng RabbitMQ Java Client

Ví dụ bên dưới sử dụng AMQP 0-9-1 và một **cluster ba node đã được tạo sẵn**, vhost `ha-lab`, account có quyền configure/write/read. Nó không tự tạo cluster hoặc vhost. Dùng queue names mới trên lab để tránh xung đột thuộc tính.

### 7.1. Một lớp khai báo và publish ba message

Tạo `QueueTypesLab.java` (Java 17+ và dependency `com.rabbitmq:amqp-client`):

~~~java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

public class QueueTypesLab {
    static final String EXCHANGE = "lab.ha.events.x";
    static final String CLASSIC = "lab.ha.classic.q";
    static final String QUORUM = "lab.ha.quorum.q";
    static final String STREAM = "lab.ha.stream";

    static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment: " + key);
        }
        return value;
    }

    public static ConnectionFactory connectionFactory() {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(
            System.getenv().getOrDefault("RMQ_HOST", "localhost"));
        factory.setPort(Integer.parseInt(
            System.getenv().getOrDefault("RMQ_PORT", "5672")));
        factory.setVirtualHost(
            System.getenv().getOrDefault("RMQ_VHOST", "ha-lab"));
        factory.setUsername(required("RMQ_USER"));
        factory.setPassword(required("RMQ_PASSWORD"));
        return factory;
    }

    public static void main(String[] args) throws Exception {
        try (Connection connection = connectionFactory()
                .newConnection("queue-types-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);

            channel.queueDeclare(
                CLASSIC, true, false, false,
                Map.of("x-queue-type", "classic"));

            channel.queueDeclare(
                QUORUM, true, false, false,
                Map.of(
                    "x-queue-type", "quorum",
                    "x-quorum-initial-group-size", 3));

            Map<String, Object> streamArgs = new LinkedHashMap<>();
            streamArgs.put("x-queue-type", "stream");
            streamArgs.put("x-initial-cluster-size", 3);
            streamArgs.put("x-max-age", "1D");
            streamArgs.put("x-max-length-bytes", 268_435_456L);
            channel.queueDeclare(
                STREAM, true, false, false, streamArgs);

            channel.queueBind(CLASSIC, EXCHANGE, "classic");
            channel.queueBind(QUORUM, EXCHANGE, "quorum");
            channel.queueBind(STREAM, EXCHANGE, "stream");

            channel.confirmSelect();
            AtomicReference<String> returned =
                new AtomicReference<>();
            channel.addReturnListener(result ->
                returned.set(result.getRoutingKey()));

            for (String key : new String[]{
                    "classic", "quorum", "stream"}) {
                returned.set(null);
                byte[] body = ("event-" + key)
                    .getBytes(StandardCharsets.UTF_8);
                channel.basicPublish(
                    EXCHANGE, key, true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    body);
                channel.waitForConfirmsOrDie(10_000);
                if (returned.get() != null) {
                    throw new IllegalStateException(
                        "Unroutable publish: " + returned.get());
                }
                System.out.println("Confirmed: " + key);
            }
        }
    }
}
~~~

**Điểm cần đọc đúng:**

- `x-queue-type` được đặt **khi khai báo**, không phải policy tùy ý đổi loại queue đã tồn tại.
- `durable=true` hợp lệ với cả ba; `exclusive=false`/`autoDelete=false` phù hợp với quorum/stream.
- `x-quorum-initial-group-size=3` và `x-initial-cluster-size=3` trong ví dụ **giả định cluster đã có ba node sẵn sàng**. Nếu chỉ chạy một broker node, tạo một quorum/stream **không kiểm chứng được HA**.
- `x-max-age` và `x-max-length-bytes` là **retention của stream**. Message đã ACK trong queue thường bị xóa; message trong stream vẫn được giữ cho tới retention.
- `waitForConfirmsOrDie` chờ broker confirm từng publish. Bật `mandatory=true` và return listener để không coi một publish **unroutable nhưng được ACK** là delivery thành công.
- Với production, cần reconnect hosts, TLS, secret manager, timeout, backpressure, outbox và theo dõi xác nhận bất đồng bộ; ví dụ cố tình tối giản để minh họa queue types.

### 7.2. Nhận và ACK classic/quorum

Hai queue này có cùng ý nghĩa ACK: message được hoàn tất, không tự replay lại sau ACK.

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.GetResponse;
import java.nio.charset.StandardCharsets;

public class WorkQueueReader {
    public static void main(String[] args) throws Exception {
        try (Connection connection = QueueTypesLab
                 .connectionFactory().newConnection();
             Channel channel = connection.createChannel()) {

            for (String queue : new String[]{
                    QueueTypesLab.CLASSIC, QueueTypesLab.QUORUM}) {
                GetResponse delivery = channel.basicGet(queue, false);
                if (delivery == null) {
                    System.out.println(queue + ": empty");
                    continue;
                }

                String message = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                System.out.println(queue + ": " + message);

                // Trong ứng dụng thật: commit business transaction trước ACK.
                channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
            }
        }
    }
}
~~~

Đây là chương trình **đọc một message** sau khi publish, không phải consumer production liên tục. Chạy lại ngay thường thấy queue trống vì message đã ACK. Nếu connection mất trước ACK, message có thể trở thành **unacknowledged → redelivery**, tạo duplicate xử lý nghiệp vụ. Dùng `@RabbitListener`/`basicConsume` khi triển khai worker thực tế.

### 7.3. Stream consumer đọc lại cùng dữ liệu hai lần

Ví dụ sử dụng `x-stream-offset=first` để chứng minh **read không xóa log**, dùng `basicQos` và manual ack theo đúng cách stream AMQP 0-9-1 yêu cầu.

Tạo `StreamReplayLab.java`:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class StreamReplayLab {
    private static void replay(String readerName) throws Exception {
        try (Connection connection = QueueTypesLab
                 .connectionFactory().newConnection(readerName);
             Channel channel = connection.createChannel()) {

            channel.basicQos(20); // Per-consumer credit/prefetch.
            CountDownLatch seen = new CountDownLatch(1);

            channel.basicConsume(
                QueueTypesLab.STREAM,
                false,
                Map.of("x-stream-offset", "first"),
                (consumerTag, delivery) -> {
                    System.out.println(readerName + " => "
                        + new String(delivery.getBody(),
                                     StandardCharsets.UTF_8));
                    // ACK quản lý credit, KHÔNG xóa record khỏi log.
                    channel.basicAck(
                        delivery.getEnvelope().getDeliveryTag(), false);
                    seen.countDown();
                },
                consumerTag -> {});

            if (!seen.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    readerName + ": no stream record received");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        replay("stream-reader-A");
        replay("stream-reader-B");
    }
}
~~~

**Kết quả kỳ vọng trên vhost lab mới:** reader A và B đều in được `event-stream`, bởi cả hai subscribe từ `first`. Không phải consumer A đọc trước thì consumer B “không còn message”.

**Chú ý kết nối:** với stream, AMQP 0-9-1 consumption phải đi qua node **đang lưu replica của stream**. Trong cluster đúng ba node và stream có ba replica, mỗi node đều phù hợp; với cluster lớn hơn nhưng stream chỉ có một số replica, cần chọn node dựa trên stream status. Native RabbitMQ Stream Client xử lý topology discovery tốt hơn cho workload lớn.

### 7.4. Spring AMQP dùng thế nào?

Các classic/quorum queues dùng `RabbitTemplate` và `@RabbitListener` với semantics work queue tương tự. Ví dụ cấu hình Spring Boot:

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderQueueConfiguration {
    @Bean
    Queue classicReplyQueue() {
        return QueueBuilder.durable("orders.reply.classic.q")
            .withArgument("x-queue-type", "classic")
            .build();
    }

    @Bean
    Queue importantOrdersQueue() {
        return QueueBuilder.durable("orders.important.quorum.q")
            .withArgument("x-queue-type", "quorum")
            .withArgument("x-quorum-initial-group-size", 3)
            .build();
    }
}
~~~

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderWorker {
    @RabbitListener(queues = "orders.important.quorum.q")
    public void handle(String payload) {
        // Validate, commit idempotent, then return to Spring AUTO ACK.
        System.out.println("Process critical order: " + payload);
    }
}
~~~

Spring `AcknowledgeMode.AUTO` là container ACK sau khi listener thành công, **không** phải AMQP autoAck ngay khi giao. Nếu dùng stream từ Spring, xem **Spring AMQP RabbitMQ Stream integration** / `RabbitStreamTemplate` và stream listener containers; đừng gắn stream với `@RabbitListener` truyền thống rồi giả định có replay và offset tracking giống native Stream Client.

Với Spring Boot 3.x/4.0–4.1 dùng `spring-boot-starter-amqp` cho RabbitMQ AMQP 0-9-1; từ Boot 4.2 dùng `spring-boot-starter-rabbitmq`. Broker version và Spring AMQP version là hai hệ trục khác nhau.

## 8. Broker replicas không giải quyết mọi vấn đề tin cậy

### 8.1. Publisher confirms, mandatory returns và consumer ACK

| Tín hiệu | Ai phát? | Chứng minh điều gì? | **Không** chứng minh |
| --- | --- | --- | --- |
| Publisher confirm ACK | Broker → producer | Publish được broker chấp nhận theo semantics queue/stream đích | Consumer đã xử lý business transaction |
| Mandatory RETURN | Broker → producer | Message không định tuyến tới queue theo mandatory semantics | Publisher nhất thiết nhận NACK; có thể **RETURN + ACK** |
| Consumer ACK | Consumer → broker | Delivery xử lý xong theo quyết định consumer | DB không bao giờ trùng, mọi bước ngoài broker được commit atomically |
| Stream offset checkpoint | Consumer hoặc Stream Client → broker/storage | Vị trí reader muốn resume | Record đã bị xóa khỏi stream hoặc không thể replay |

**Tình huống mất confirm:** broker có thể nhận thành công event nhưng publisher chết trước khi đọc ACK. Producer retry cùng event → duplicate. Dùng stable `eventId`, publisher outbox và consumer idempotency.

**Tình huống mất consumer ACK:** DB đã ghi thành công, connection đứt trước ACK. Broker giao lại → cần kiểm tra `eventId` để tránh ghi trùng.

**Tình huống stream replay:** consumer chủ động chạy lại từ offset cũ. Đây là hành vi hợp lệ, không phải lỗi replication; processor phải idempotent nếu có side effects.

### 8.2. Quorum DLX cần chọn strategy

Với source quorum queue, cấu hình policy minh họa (chỉ dùng trên vhost lab và DLX/binding đã tồn tại):

~~~bash
rabbitmqctl set_policy -p ha-lab \
  orders-quorum-dlx '^orders\.important\.quorum\.q$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-strategy":"at-least-once","overflow":"reject-publish"}' \
  --priority 10 --apply-to quorum_queues
~~~

Các điều kiện chính:

1. `dead-letter-strategy=at-least-once` phải được hỗ trợ và bật đúng.
2. `overflow=reject-publish`; nếu `drop-head`, đường dead-letter có thể rơi về at-most-once.
3. DLX, queue đích và binding phải sẵn sàng; broker có thể retry đến khi target confirm.
4. Cần giám sát message chưa được dead-letter hoàn tất, backlog và giới hạn queue; target không khả dụng có thể khiến source queue đầy.
5. **At-least-once có thể sinh duplicate ở DLQ**; không có exactly-once giữa queue nguồn và đích.

Classic queue **không hỗ trợ** at-least-once dead-lettering theo cơ chế này; stream cũng không hỗ trợ DLX truyền thống. Một error stream tách biệt cần được ứng dụng chủ động publish và xác nhận, giữ event ID để deduplicate.

### 8.3. Availability và latency là hai mục tiêu khác nhau

- Quorum/stream cần network round-trip giữa replicas; tăng số members có thể tăng overhead và thay đổi latency.
- Stream tối ưu throughput/large backlog nhưng tiêu thụ disk nhiều do retention; disk I/O/page cache cần được giám sát.
- Classic tiết kiệm chi phí sao chép nhưng chấp nhận rủi ro mất owner node hoặc storage.
- Cả quorum và stream có thể block khi disk space, memory, disk alarm hoặc thiếu majority; replication **không xóa bỏ** giới hạn vật lý.

**Đánh giá bằng SLO và benchmark thật**: message size, backlog, number of queues/streams, publish rate, consumer rate, disk latency, network RTT, replica count, failure injection. Đừng dựa vào một kết luận “quorum luôn chậm hơn classic” hoặc “stream luôn nhanh nhất” cho mọi workload.

## 9. Kiểm thử failover đúng: cần cluster ba node

Một RabbitMQContainer đơn node, dù có tạo queue `x-queue-type=quorum`, **không chứng minh** khả năng chịu lỗi node. Bài lab failover cần:

1. **Ba RabbitMQ nodes thực sự trong cùng cluster**, network và Erlang cookie phù hợp.
2. Vhost `ha-lab`, user/password thử nghiệm, policy/permission được cấp trước.
3. Quorum queue/stream có **đúng ba members**, phân bố trên A/B/C, đã đồng bộ.
4. Java Client biết nhiều endpoints hoặc dùng load balancer có health checks; không chỉ trỏ vào hostname duy nhất bị tắt.
5. Producer bật confirms; consumer dùng manual ACK/Spring AUTO, event IDs ổn định.
6. Một môi trường **riêng biệt, có quyền dừng node**, không dùng cluster production.

### 9.1. Kiểm tra topology trước khi phá node

Các lệnh kiểm tra sau chạy trên node lab có RabbitMQ CLI:

~~~bash
# Xem cluster membership và trạng thái node:
rabbitmq-diagnostics cluster_status

# Danh sách queue theo vhost và loại:
rabbitmqctl list_queues -p ha-lab name type messages_ready consumers

# Trạng thái leader và followers của một quorum queue:
rabbitmq-queues quorum_status -p ha-lab lab.ha.quorum.q

# Trạng thái leader và replicas của stream:
rabbitmq-streams stream_status -p ha-lab lab.ha.stream

# Cảnh báo node hiện tại là critical đối với quorum:
rabbitmq-diagnostics check_if_node_is_quorum_critical
~~~

**Lưu ý:** tên node có dạng `rabbit@host` không chỉ là hostname OS; leader/replica phải được đọc từ output thực tế. Nếu quorum queue chỉ có **một** member, **dừng lại trước khi thử failover** và sửa topology/membership.

### 9.2. Test khi chỉ một node mất

Gợi ý trình tự:

1. Chạy `QueueTypesLab` và chờ publisher confirms; lưu event IDs, queue status và leader của cả ba resources.
2. Dừng **có chủ đích** node đang sở hữu classic queue, đồng thời là leader quorum hoặc stream nếu có thể trong lab.
3. Kiểm tra classic queue không có follower và có thể không phục vụ; đừng xóa queue để “khắc phục”.
4. Kiểm tra quorum queue còn **2/3** members, có leader mới sau election và tiếp tục publish/consume.
5. Kiểm tra stream còn majority, stream reader resume/replay theo offset trên node có replica.
6. Khởi động lại node, đợi members bắt kịp, kiểm tra message IDs không bị mất đối với các publish được xác nhận theo bảo đảm thích hợp.
7. Đo RTO từ lúc failure đến lúc service nhận confirm/delivery mới; ghi lại publisher timeouts, reconnect và redeliveries.

Không dùng phép thử “đọc thấy một message sau restart” làm bằng chứng đầy đủ của HA: phải đối chiếu **tất cả event IDs đã nhận confirms**, kiểm tra duplicate, cơ chế checkpoint, mất majority và nguồn lỗi.

### 9.3. Test mất majority

Trong cluster ba node với quorum/stream ba replicas, mất đồng thời hai members làm còn **1/3**. Kỳ vọng là các thao tác cần consensus **không thể tiếp tục commit bình thường**. Đây là hành vi bảo vệ tính nhất quán, **không phải lỗi cần buộc RabbitMQ nhận ghi bằng mọi giá**.

Khi khôi phục node, việc phục hồi có thể cần thủ tục vận hành tùy failure mode và phiên bản broker. Không tự chạy `forget_cluster_node` hay force delete queue/stream trên production để “tạo lại majority” mà chưa hiểu dữ liệu và membership.

### 9.4. Bảng kiểm thử

| Case | Test setup | Điều phải đo/quan sát | Điều không được kết luận sai |
| --- | --- | --- | --- |
| F01 | Classic durable trên A, mất A | Queue unavailable; phục hồi khi A trở lại với disk còn nguyên | “Cluster 3 node sẽ tự có classic replica” |
| F02 | Quorum 3 members, mất một member | Bầu leader, producer reconnect, vẫn nhận confirms | “Zero downtime trong mọi trường hợp” |
| F03 | Quorum 3 members, mất hai | Không còn majority, publish/consume bị ảnh hưởng | “Một node còn cũng được ghi tiếp” |
| F04 | Stream 3 replicas, mất leader | Leader mới, reader resume theo offset, retained log còn | “ACK sẽ xóa record” |
| F05 | Stream reader chạy lại từ `first` | Đọc lại cùng event khi vẫn còn retention | “Đó là duplicate do lỗi broker” |
| F06 | Quorum source DLX at-least-once, target tắt | Message chưa confirm DLX vẫn retained theo strategy; backlog có thể tăng | “DLX luôn không mất data mặc định” |
| F07 | Mất confirm của publisher | Retry có thể tạo duplicate event | “Không nhận ACK nghĩa là publish chưa xảy ra” |
| F08 | DB commit nhưng ACK consumer mất | Redelivery, idempotency bảo vệ business effect | “Quorum tự bảo đảm exactly-once” |
| F09 | Cluster 3 node nhưng quorum queue một member | Không HA dù tên queue là quorum | “Quorum type tự sinh 3 replicas sau khi thêm node” |
| F10 | Stream retention hết hạn trước replay | Offset cũ không còn dữ liệu mong muốn | “Stream lưu vĩnh viễn” |

### 9.5. Không giả lập cluster bằng ba container độc lập

Ba Docker containers chạy RabbitMQ **không tự là cluster**. Chúng phải dùng chung Erlang cookie, node discovery/join đúng version, cấu hình Erlang distribution và names ổn định. Với Kubernetes, dùng cơ chế peer discovery/Operator phù hợp. Sau khi cluster join, **kiểm tra `cluster_status`** và membership của **từng queue**; chỉ khi đó mới bắt đầu fault injection.

## 10. Thay đổi topology và migration an toàn

### 10.1. Không đổi x-queue-type của queue đang tồn tại

Nếu queue `orders.work.q` đã được khai báo classic, cố redeclare cùng tên với `x-queue-type=quorum` thường gây **`PRECONDITION_FAILED`** (trừ những ngoại lệ equivalence được broker cấu hình rõ). RabbitMQ không biến đổi classic storage/data thành quorum replication bằng một lần `queueDeclare` hay `set_policy`.

**Không**:

~~~java
// Sai nếu orders.work.q đã tồn tại với type classic:
channel.queueDeclare(
    "orders.work.q", true, false, false,
    Map.of("x-queue-type", "quorum"));
~~~

### 10.2. Quy trình migrate classic → quorum

1. **Khảo sát:** thống kê backlog, producer/consumer, routing keys, DLX, TTL, priorities và ai sở hữu queue cũ.
2. **Tạo queue mới** `orders.work.quorum.q` với type quorum, group size phù hợp và DLX/limits đã kiểm thử.
3. **Binding:** bind queue mới vào đúng exchange/routing key; thiết kế giai đoạn dual-route hoặc chuyển một lần, phân tích duplicate từ hai queue cùng nhận message.
4. **Draining:** cho consumer cũ xử lý backlog, đồng thời điều chỉnh producer/consumer theo kế hoạch không mất event. Nếu cần, dùng Shovel/đường re-publish có publisher confirms và kiểm soát ACK nguồn.
5. **Idempotency:** duy trì event IDs khi chuyển queue; không tạo business effect trùng khi message xuất hiện ở cả cũ và mới.
6. **Canary:** đo confirm latency, quorum member health, consumer ACK, requeue, DLX và backlog.
7. **Cutover:** chuyển toàn bộ consumers, xác minh không còn producer gửi vào đường cũ.
8. **Rollback:** có phương án dựa trên hợp đồng dữ liệu; **không xóa** queue cũ có message chưa xử lý chỉ vì ứng dụng mới chạy được.

### 10.3. Migrate queue → stream không chỉ là đổi loại

Stream có **retention + offset**, không xóa message khi ACK, không DLX truyền thống, không có exclusive queue. Khi chuyển từ work queue sang stream, phải **thiết kế lại mô hình đọc và checkpoint**:

- Mỗi nhóm đọc ở offset nào, lưu progress ở đâu?
- Các record chưa được xử lý khi retention tới hạn sẽ ra sao?
- Cách lưu poison events vào parking/error stream?
- Cách tránh consumer mới xử lý lại toàn bộ log không chủ đích?
- Có cần super streams/partitioning để scale throughput và giữ ordering theo key?

**Không migrate blind** từ quorum queue giao dịch sang stream chỉ vì muốn nhiều replica; phải xác định yêu cầu destructive work queue hay append-only log.

## 11. Membership, leader placement và capacity planning

### 11.1. Thêm node mới không tự thêm replica vào mọi queue

Tạo cluster ba node rồi mở rộng lên node D **không tự biến** quorum queue/stream đang có thành bốn members. Replica membership là cấu hình riêng; tùy RabbitMQ version và policy, operator cần thao tác cân bằng hoặc kích hoạt cơ chế reconciliation.

Ví dụ lệnh quản trị:

~~~bash
# Kiểm tra trước, chỉ chạy trên lab đã backup:
rabbitmq-queues quorum_status -p ha-lab lab.ha.quorum.q
rabbitmq-streams stream_status -p ha-lab lab.ha.stream

# Thêm thành viên quorum queue lên một node mới (chỉ minh họa cú pháp):
# rabbitmq-queues add_member -p ha-lab lab.ha.quorum.q rabbit@nodeD

# Thêm replica stream lên node mới khi đã được phê duyệt:
# rabbitmq-streams add_replica -p ha-lab lab.ha.stream rabbit@nodeD
~~~

**Không tự thêm member thứ tư để “tăng HA”**: số members chẵn có thể tăng chi phí mà không tăng số lỗi tolerated so với ba; cần kế hoạch placement (3/5) và cân nhắc disk/network.

### 11.2. Leader placement và network locality

- Phân bố quá nhiều leaders trên một node có thể tạo CPU/disk hotspot.
- Với quorum/stream, leader xử lý publish và replication; followers cần tài nguyên disk/mạng đủ để bắt kịp.
- Quorum queue clients có thể kết nối vào node bất kỳ và được RabbitMQ route đến leader; stream reader phải có đường tới node chứa replica phù hợp.
- Node không nằm trong replica set của queue/stream **không có bản sao message** của tài nguyên ấy.
- Các node trong cùng cluster nên có network latency đủ thấp, nhất là cho consensus; cross-region replication latency cao thường phù hợp hơn với **Federation/Shovel** hoặc mô hình nhiều cluster độc lập.

RabbitMQ 4.4 hỗ trợ các tùy chọn placement theo availability zone cho quorum queues, nhưng **không mặc định mọi cluster tự trải đều qua các zone**. Luôn xác minh danh sách members và failure domain thực tế; ba replica ở cùng một availability zone không bảo vệ trước mất cả zone.

### 11.3. Sizing theo workload

| Chỉ số | Classic | Quorum | Stream |
| --- | --- | --- | --- |
| Disk per message | Một bản ở owner node | Nhiều replicas và log metadata | Replicated log đến khi retention dọn |
| CPU/network | Ít replication overhead | Consensus, replication, ACK tracking | Replication, batch/chunk I/O |
| Backlog dài | Không phải mục tiêu tối ưu nhất | Dễ ảnh hưởng latency/retention/cost khi backlog rất lớn | Thiết kế cho log lớn và đọc độc lập |
| Queue count rất lớn | Cân nhắc phù hợp | Mỗi queue có Raft members, tốn tài nguyên | Ít streams + super streams có thể giảm queue-churn |
| Scaling consumers | Competing consumers chia việc | Competing consumers chia việc | Nhiều readers/consumer groups theo offsets |
| Data-loss tolerance | Thấp hơn khi mất owner disk | Mạnh khi còn majority + confirms | Replicated log, khác biệt fsync so với quorum |

Không chọn chỉ theo số “messages/second” trong bài benchmark công khai. Benchmark cần đúng message size, confirm mode, delivery mode, số replicas, storage, node CPU, network RTT và số consumer của hệ thống.

## 12. Các lỗi hay bị chẩn đoán sai

| Hiện tượng | Nguyên nhân cần xem | Cách xử lý |
| --- | --- | --- |
| Cluster ba node nhưng classic queue mất khi node A chết | Classic queue 4.x **không sao chép** | Chọn quorum/stream nếu data safety là mục tiêu; không nhầm cluster metadata với data |
| Quorum queue một node vẫn ghi được trước lỗi nhưng không HA | `x-queue-type=quorum` không đồng nghĩa có 3 members | Xem `quorum_status`; tạo ở cluster đúng size/điều chỉnh membership |
| Quorum leader chết gây pause vài giây | Cần leader election, client reconnect | Multi-endpoint, recovery strategy, monitoring RTO |
| Mất hai trong ba replica thì không publish được | Mất majority | Khôi phục quorum, không force single-member writes |
| Stream consumer A ACK mà consumer B vẫn nhận event | Đọc **non-destructive** | Đúng semantics; quản lý offset/retention |
| Stream reader không nhận gì khi subscribe | Không đặt `x-stream-offset`, mặc định bắt đầu `next` | Chọn `first`/offset phù hợp; kiểm tra node chứa replica |
| Stream bị “mất message” khi replay quá muộn | Retention xóa segment cũ | Tăng retention, theo dõi consumer lag, backup nếu cần |
| App dùng `basicGet` cho stream như work queue | Thiết kế sai kiểu consumption | Dùng `basicConsume` + offset và credit; ưu tiên Stream Client |
| Message lỗi trong stream không tới DLX | Stream không hỗ trợ DLX kiểu queue | Tạo explicit error stream/parking flow ở application |
| Quorum poison message không bị cắt sau nhiều `basic.nack` | RabbitMQ 4.3+ thay đổi delivery-count semantics | Phân loại failures, `basic.reject` khi cần và DLX/limit phù hợp |
| Quorum DLX mất message dù đã replicated | DLX mặc định **at-most-once** | Cấu hình at-least-once strategy và kiểm tra caveats |
| RabbitTemplate publish ACK nhưng consumer không thấy | Exchange unroutable, sai binding/vhost; ACK khác consumer ACK | Bật mandatory returns + confirms, xem topology |
| Redeclare classic thành quorum báo `PRECONDITION_FAILED` | Queue type không đổi tại chỗ | Tạo queue mới, migrate có kiểm soát |
| Stream qua load balancer không đọc được | Client trỏ node không host replica | Kiểm tra `stream_status` và topology-aware routing |
| Mất connection sau DB commit tạo duplicate | Consumer ACK thất lạc | Idempotent business handler theo event ID |
| Thêm node mới mà không thấy tăng replicas | Membership không tự thay như kỳ vọng | Kiểm tra grow/add_member hoặc stream add_replica |

## 13. Bài thực hành

### Lab A — Nhận dạng loại queue

1. Khởi tạo RabbitMQ **ba node thật sự trong một cluster lab**, tạo vhost `ha-lab` và tài khoản test.
2. Chạy `QueueTypesLab`, xem `rabbitmqctl list_queues -p ha-lab name type`.
3. Dùng `rabbitmq-queues quorum_status` và `rabbitmq-streams stream_status` để đọc member placements.
4. Vẽ lại ba sơ đồ replication thực tế, đánh dấu **leader**, followers, owner node của classic queue.
5. Giải thích vì sao `durable=true` của classic **không làm message xuất hiện trên cả ba disks**.

**Pass:** nhận ra số replicas thực của từng queue và không nhầm với tổng số node cluster.

### Lab B — ACK và replay

1. Chạy `WorkQueueReader`, xác nhận classic/quorum queue về trạng thái không có message ready sau ACK nếu không có publisher khác.
2. Chạy `StreamReplayLab` hai lần, cả reader A và B đều có thể đọc lại từ `first` khi stream retention còn giữ record.
3. Thử một consumer stream bắt đầu từ `next`, sau đó publish **một record mới**; giải thích vì sao nó không replay dữ liệu trước lúc subscribe.
4. Ghi rõ offset checkpoint nào sẽ được lưu trong production.

**Pass:** nói được “ACK xóa message khỏi work queue logic” và “ACK của stream AMQP quản lý credit, không xóa log”.

### Lab C — Chịu lỗi một node

1. Khi mọi member đều healthy và publisher đã nhận confirms, ghi lại event IDs.
2. Chọn node đang sở hữu classic queue và một leader replicated resource, dừng node **trong lab**.
3. Đo sự khác biệt classic unavailable so với quorum/stream còn majority.
4. Đưa node trở lại, kiểm tra follower catch-up và client recovery.
5. Kiểm tra duplicate publish/redelivery và thời gian chuyển leader.

**Pass:** chứng minh bằng status/confirm/delivery thật, không chỉ ping thấy hai node còn chạy.

### Lab D — Mất majority và phương án migration

1. Dừng hai trong ba nodes lab; quan sát các thao tác cần consensus không thể thành công.
2. Khôi phục đủ majority, không dùng lệnh phá metadata hoặc xóa queue để “chữa” lỗi.
3. Thiết kế chuyển `orders.work.classic.q` sang `orders.work.quorum.q` mà không sửa type in-place.
4. Đề xuất cơ chế dual-route/drain/re-publish, publisher confirms, idempotency và rollback.
5. Nếu workload cần replay, giải thích vì sao nên tạo **stream mới** thay vì chỉ đổi type.

**Pass:** chọn đúng loại tài nguyên, nhận ra điều kiện majority và lập được kế hoạch migration không mất message có thể kiểm chứng.

### Câu hỏi tự đánh giá

1. Tại sao một RabbitMQ cluster ba node không đảm bảo classic queue của nó có ba bản sao?
2. Với một quorum queue có năm members trong cluster bảy node, mất tối đa bao nhiêu members mà vẫn giữ majority?
3. Quorum queue đã nhận publisher confirm có thể được xem là consumer đã xử lý chưa?
4. ACK trong RabbitMQ stream khác ACK trong quorum queue thế nào?
5. Nếu stream consumer offline lâu hơn retention, điều gì xảy ra khi nó muốn replay offset cũ?
6. Quorum queue một member trên broker một node có chịu lỗi node được không?
7. Mặc định quorum dead-lettering có bảo đảm at-least-once không? Cần cấu hình gì?
8. Vì sao không thể redeclare classic queue đang tồn tại thành quorum hoặc stream?
9. RabbitMQ 4.3 thay đổi `basic.nack` tác động như thế nào đến quorum delivery limit?
10. Khi nào dùng stream tốt hơn tạo nhiều quorum queues cho các consumer độc lập?

## 14. Tài liệu tham khảo

- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic v2, non-replicated storage, persistence, TTL và các tính năng.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, majority, membership, publisher confirms, delivery limit, quorum DLX và version-specific behavior.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): append-only log, offset replay, retention, stream replicas, AMQP 0-9-1 consume và Stream Protocol.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): cluster metadata vs queue data, client endpoints, leader placement, node count và replica topology.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): majority, partition behavior, quorum status và cluster recovery.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declarations, type equivalence, routing nội bộ và dữ liệu trong cluster.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ý nghĩa và ranh giới publisher confirm, consumer ACK, mandatory returns.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): routing, `x-death` và bảo đảm dead-letter.
- [RabbitMQ — Classic Queue Mirroring (3.13, Deprecated)](https://www.rabbitmq.com/docs/3.13/ha): bối cảnh cơ chế cũ bị loại bỏ trong 4.0, không còn là hướng thiết kế HA.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): node/connection failure, publisher recovery và duplicate deliveries.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): khai báo queue/exchange, publish confirms, consumer ACK và recovery.
- [Spring AMQP — RabbitMQ Stream Support](https://docs.spring.io/spring-amqp/reference/stream.html): `RabbitStreamTemplate` và stream listener integration khi dùng Spring.

> **Ghi nhớ:** **Classic queue = một bản dữ liệu, không tự HA khi có cluster**; **quorum queue = work queue được replicate, cần majority để commit**; **stream = replicated append-only log, đọc theo offset và replay được đến khi retention dọn**. Chọn theo yêu cầu nghiệp vụ, rồi chứng minh bằng publisher confirms, ACK, replica status và kiểm thử mất node trên **cluster thật**, không chỉ bằng tên `x-queue-type`.
