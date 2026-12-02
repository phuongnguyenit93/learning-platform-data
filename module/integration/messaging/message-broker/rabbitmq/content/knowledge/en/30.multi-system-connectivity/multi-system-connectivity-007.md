# Acknowledgement, reconnect và khả năng trùng khi chuyển liên cụm

> **Chương:** Kết nối nhiều hệ thống  
> **Phạm vi:** RabbitMQ khi chuyển message giữa hai virtual host, hai broker hoặc hai cluster độc lập, đặc biệt với **Shovel**, **Federation** và bridge viết bằng Java/Spring AMQP. Bài tập trung vào thứ tự **consumer acknowledgement ở nguồn**, **publisher confirm ở đích**, hành vi **reconnect**, ranh giới mất/trùng message, idempotency, giám sát và thực hành fault injection.

## 1. Bài toán: message đi từ cluster A sang cluster B an toàn đến đâu?

Một doanh nghiệp có hai trung tâm dữ liệu:

- **Cluster A (nguồn):** ứng dụng đặt hàng publish `order.created` vào `orders.outbox.q`.
- **Cluster B (đích):** ứng dụng đối soát đơn hàng xử lý dữ liệu từ `orders.incoming.q`.
- Một thành phần trung chuyển nhận message ở A và gửi sang B qua kết nối AMQP.

```mermaid
flowchart LR
    P[Order Service] --> EA{Cluster A exchange}
    EA --> QA[(orders.outbox.q)]
    QA -->|consume + manual ACK| SH[Shovel / bridge]
    SH -->|republish + confirm| QB[(Cluster B orders.incoming.q)]
    QB --> C[Reconciliation consumer]
    C --> DB[(Business database)]
```

Đường đi tưởng như đơn giản: *đọc ở A → ghi sang B → xóa ở A*. Nhưng khi network bị ngắt **ở bất kỳ điểm nào**, thành phần trung chuyển phải trả lời:

1. Đã đọc message từ A nhưng chưa gửi sang B: có nên ACK A không?
2. Đã gọi API publish sang B nhưng chưa nhận confirm: có biết B đã lưu message không?
3. B đã confirm, nhưng ACK nguồn A bị mất: A có phát lại cùng message không?
4. Khi bridge reconnect, nó có tự động làm lại các message đang dở không?
5. Nếu consumer ở B đã commit database rồi mất ACK, cùng event có được xử lý lại không?
6. Nếu A và B đều tồn tại một bản sao cùng logical event trong giai đoạn chuyển đổi, có thể kết luận hệ thống bị “mất dữ liệu” không?

**Kết luận quan trọng từ đầu:** với hai broker/cluster độc lập, việc sử dụng consumer ACK và publisher confirm theo đúng thứ tự giúp xây dựng đường truyền **ít mất dữ liệu hơn, thường theo mục tiêu at-least-once**, nhưng **không tự tạo giao dịch nguyên tử exactly-once end-to-end**. Duplicate là một kết quả có thể xảy ra và phải được dự kiến.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **ACK nguồn**, **publisher confirm đích**, **mandatory return** và **ACK nghiệp vụ của consumer ở đích**.
2. Giải thích chính xác ba chế độ Shovel `on-confirm`, `on-publish` và `no-ack`.
3. Phân tích các cửa sổ crash/reconnect gây mất hoặc trùng message.
4. Nêu khác biệt giữa Shovel, exchange federation và queue federation khi truyền message qua WAN.
5. Cấu hình Dynamic Shovel có reconnect, giới hạn in-flight và topology đích phù hợp.
6. Thiết kế consumer Java/Spring AMQP idempotent với event ID ổn định qua các lần gửi lại.
7. Lập kế hoạch cutover/dual-write, backpressure, giám sát và đối soát khi chuyển liên cụm.
8. Viết kịch bản kiểm thử lỗi mạng, broker restart, mất confirm, mất ACK và queue đích không route được.

## 2. Bốn mốc xác nhận phải tách rời

Trong đường truyền hai cluster, ít nhất có bốn mốc độc lập:

| Mốc | Ai gửi? | Đang xác nhận điều gì? | Không chứng minh được |
| --- | --- | --- | --- |
| **ACK producer → A** | Cluster A về publisher ban đầu | A đã nhận trách nhiệm với publish theo cơ chế queue | Message đã sang B |
| **ACK nguồn của bridge** | Bridge → A | Delivery ở A được broker coi là đã xử lý | B đã xử lý nghiệp vụ |
| **Publisher confirm đích** | Cluster B → bridge | B đã chấp nhận publish ở đích | Consumer B đã commit DB |
| **Consumer ACK tại B** | Consumer nghiệp vụ → B | Delivery tại B đã được ACK | Thao tác ngoài broker exactly-once |

Một **publisher confirm ACK** của B cũng không tự bảo đảm message đã vào **queue dự định**. Nếu publish tới exchange không có binding phù hợp, broker có thể confirm publish nhưng message không route. Phải tính cả `mandatory=true`/`basic.return` hoặc dùng topology đích được xác minh.

```mermaid
sequenceDiagram
    participant P as Producer
    participant A as Cluster A / source queue
    participant S as Shovel
    participant B as Cluster B / destination queue
    participant C as Destination consumer
    participant DB as Business DB
    P->>A: basic.publish eventId=evt-42
    A-->>P: publisher confirm ACK (A)
    A->>S: basic.deliver evt-42
    S->>B: basic.publish evt-42
    B-->>S: publisher confirm ACK (B)
    S-->>A: basic.ack source delivery
    B->>C: basic.deliver evt-42
    C->>DB: applyOnce(evt-42)
    DB-->>C: COMMIT
    C-->>B: basic.ack destination delivery
```

Mốc ACK ở A chỉ nên xuất hiện **sau** confirm của B nếu mục tiêu là không xóa message khỏi nguồn trước khi đích chấp nhận nó. Nhưng thứ tự này vẫn có một cửa sổ duplicate quan trọng: giữa `confirm(B)` và `ack(A)`.

### Correlation ID, message ID và delivery tag

- **`eventId` / idempotency key:** định danh **sự kiện nghiệp vụ logic**, do producer tạo, giữ nguyên qua retry và qua cluster.
- **AMQP `messageId`:** thuộc tính message có thể dùng để mang event ID nếu contract thống nhất.
- **`CorrelationData` hoặc confirm sequence number:** theo dõi **một lần publish attempt**; không phải business ID.
- **AMQP `correlationId`:** thường dành cho request/reply; không tự chứng minh chuyển message an toàn.
- **`deliveryTag`:** chỉ có ý nghĩa trên **channel consumer phát sinh delivery**; không được sao chép tag từ A sang B hoặc dùng làm ID dedup.
- **`redelivered`:** dấu hiệu broker có thể giao lại delivery, không phải bộ nhận dạng duy nhất và không bắt được mọi duplicate do bridge publish lại.

## 3. Tại sao không có ACK nguyên tử giữa hai cluster?

Để đúng nghĩa *move exactly once* ở mức broker, bridge cần một giao dịch phân tán nguyên tử:

```text
COMMIT(
    broker B accepts message
    AND
    broker A removes source delivery
)
```

Shovel/Federation sử dụng các **kết nối AMQP độc lập**. Thông thường không có một transaction coordinator bao trùm cả commit ở B và ACK ở A. Vì thế chỉ có thể chọn **thứ tự thực hiện** và **phương án phục hồi**:

- **ACK A trước rồi gửi sang B:** ít duplicate hơn trong happy path, nhưng nguy cơ mất message cao khi bridge chết sau ACK.
- **Gửi tới B, chờ B confirm, sau đó ACK A:** bảo vệ trước lỗi khi gửi sang B, nhưng bridge có thể chết **sau confirm B và trước ACK A** → A phát lại → B có hai bản.
- **Không chờ ACK/confirm:** throughput có thể cao hơn nhưng không có bằng chứng đủ để bảo vệ message.

```mermaid
flowchart TD
    D[Receive from source A] --> PB[Publish to destination B]
    PB --> CF{Destination confirm?}
    CF -->|ACK| R{Routed and accepted?}
    R -->|Yes| AA[ACK source A]
    R -->|No/returned| RS[Do not ACK source; investigate route]
    CF -->|NACK / timeout / disconnect| RE[Source remains unacked or requeued]
    AA --> DONE[Logical transfer attempt complete]
    RE --> DUP[Reconnect + retry may duplicate]
    AA -.->|ACK lost after B confirm| DUP
```

**Không có thứ tự nào tự loại được cả mất và trùng** nếu không có một giao thức giao dịch bổ sung và nguồn sự thật để đối soát. Vì vậy mô hình thực tế thường là **at-least-once transfer + idempotent processing**.

## 4. Shovel là gì, Federation là gì và khác cluster như thế nào?

RabbitMQ cung cấp nhiều công cụ kết nối:

| Cơ chế | Dòng message | Đặc tính | Cần lưu ý |
| --- | --- | --- | --- |
| **RabbitMQ cluster** | Nodes cùng một cluster, chia sẻ metadata | Dùng Erlang distribution, queue replication tùy queue type | Không coi các WAN sites độc lập chỉ vì cần đồng bộ message |
| **Shovel** | Consume từ nguồn, republish đến đích | Truyền có chủ đích, thường một chiều, có ACK/confirm rõ | Xử lý duplicate ở cửa sổ confirm/ACK |
| **Exchange Federation** | Dòng message từ exchange upstream theo nhu cầu routing/binding downstream | Lan truyền event/pub-sub giữa sites | Có thể có nhiều bản sao/đường đi; không phải “move queue” |
| **Queue Federation** | Chuyển message giữa các queue federated dựa trên nhu cầu consumer | Tạo logical distributed work queue; chuyển khi phía upstream không có local consumers thích hợp | Không đồng nghĩa replicate message; thứ tự và nhiều đường đi cần xem xét |
| **Custom Java bridge** | Tự consume/republish bằng AMQP clients | Chủ động transform, validate, audit, định tuyến | Tự chịu trách nhiệm ACK/confirm/reconnect và fault recovery |
| **Application dual-publish** | Producer gửi trực tiếp tới A và B | Cutover/active-active theo thiết kế | Hai publish độc lập, partial success và duplicate phải giải quyết |

**Shovel** thường dễ kiểm soát nhất cho bài toán *move messages từ queue A sang queue B*. **Exchange Federation** phù hợp phân phối event giữa sites, còn **Queue Federation** tối ưu khai thác nguồn message khi consumer ở các site khác nhau. Không tự động coi federation là copy y hệt dữ liệu hoặc cơ chế dự phòng đồng bộ cho một queue.

### Federation cũng có kết nối và reconnect

Federation links sử dụng các kết nối AMQP giữa các cluster. Khi link mất, cơ chế thường thử kết nối lại theo `reconnect-delay` cấu hình của upstream. Với nhiều link thất bại liên tiếp hoặc topology thay đổi, link có thể dừng và cần quan sát trạng thái.

Với queue federation, việc chuyển message phụ thuộc **consumer demand**, không phải cứ có message ở A là B sẽ nhận ngay. Vì vậy không được dùng “queue B chưa có message” làm bằng chứng “message mất” nếu không chứng minh điều kiện federation transfer đã được kích hoạt.

## 5. Ba chế độ Shovel ACK và hệ quả

Dynamic Shovel AMQP 0-9-1 có cấu hình `ack-mode`. Các giá trị được RabbitMQ hỗ trợ:

| `ack-mode` | Khi nào ACK nguồn A? | An toàn khi B lỗi? | Duplicate có thể xảy ra? | Dùng khi |
| --- | --- | --- | --- | --- |
| **`on-confirm`** (mặc định) | Sau publisher confirm của đích B | Tốt nhất trong ba lựa chọn trước network/broker failure | **Có**; confirm B thành công nhưng ACK A thất lạc | Dữ liệu quan trọng, di chuyển message liên cụm |
| **`on-publish`** | Sau khi đã publish sang B, **chưa chờ confirm** | Có thể mất message khi publish chưa được B chấp nhận | Có thể | Chỉ khi chấp nhận rõ rủi ro mất |
| **`no-ack`** | Source consumer dùng auto acknowledgements khi nhận | Có thể mất message ngay khi bridge chết trước khi chuyển | Có thể | Luồng không quan trọng/chấp nhận mất |

Với `on-confirm`, RabbitMQ mô tả rằng Shovel ACK nguồn **sau khi đích xác nhận**. Nó xử lý các lỗi mạng/broker tốt hơn hai lựa chọn còn lại, đổi lại thường có thêm latency và số message pending.

**Chọn `on-confirm` không có nghĩa exactly-once**. Source ACK và destination confirm không phải một transaction xuyên hai cluster. Ngoài ra, kết quả còn phụ thuộc topology, policy TTL/overflow, queue persistence/replication và tính đúng của consumer tại B.

### ACK ở nguồn là consumer acknowledgement

Trong ngữ cảnh Shovel, `ack-mode` **không phải cấu hình ACK của ứng dụng consumer ở B**. Source ACK chỉ làm broker A loại hoặc hoàn tất **delivery mà Shovel đang nhận**. Sau khi B nhận message, consumer B vẫn có thể xử lý lỗi, NACK/requeue, dead-letter hoặc ACK độc lập.

### Không dùng `no-ack` để che tình trạng slow destination

Khi WAN chậm, chuyển `on-confirm` sang `no-ack` có thể làm source ready giảm rất nhanh và dashboard có vẻ “đã xong”. Nhưng message đã bị ACK ở A **có thể đang chưa xuất hiện an toàn tại B**. Không đánh đổi khả năng phục hồi dữ liệu chỉ để làm ngắn queue depth.

## 6. Cửa sổ duplicate: confirm B thành công nhưng ACK A mất

Đây là trường hợp nền tảng của *at-least-once*.

```mermaid
sequenceDiagram
    participant A as Cluster A
    participant S as Shovel
    participant B as Cluster B
    A->>S: Deliver evt-900 (unacked)
    S->>B: Republish evt-900
    B-->>S: Confirm ACK
    Note over S,A: Shovel crashes before ACK A
    S-xA: Source basic.ack never arrives
    Note over A: Delivery remains unacked until channel closes
    A->>S: Redeliver evt-900 after reconnect
    S->>B: Republish evt-900 again
    B-->>S: Confirm ACK
    S-->>A: ACK source
    Note over B: Two physical messages, one logical eventId
```

**Thứ tự quan sát:**

1. A giao `evt-900` và đặt nó vào trạng thái `unacked` đối với consumer Shovel.
2. Shovel publish `evt-900` sang B.
3. B xử lý publish và gửi publisher confirm ACK.
4. Shovel mất process, mất connection hoặc ACK tới A bị mất.
5. A không có ACK cuối cùng. Khi channel/connection cũ đóng, A có thể đưa message trở lại để giao.
6. Shovel kết nối lại, đọc `evt-900` và publish lần nữa.
7. B có thể chứa **hai physical messages cùng event ID**, hoặc consumer B đã xử lý bản thứ nhất rồi tiếp tục nhận bản thứ hai.

Không thể sửa bằng việc tăng `reconnect-delay` hay bật publisher confirms mạnh hơn: confirm chính là bằng chứng đích thành công, nhưng ACK nguồn vẫn là một thao tác riêng. Phương án bảo vệ nghiệp vụ là **idempotency**, không phải hứa “không trùng”.

### Duplicate không đồng nghĩa eventId bị đổi

Một **logical event ID** nên được giữ nguyên qua:

- Retry của producer ban đầu.
- Republish của Shovel/bridge.
- Nhiều lần kết nối lại.
- Retry của consumer B.
- Chuyển đổi version/schema, nếu vẫn đại diện cho cùng một event logic.

Không dùng `deliveryTag`, channel number, session ID hay mỗi lần publish một UUID mới làm khóa dedup. Những ID đó thay đổi đúng lúc ta cần nhận ra message trùng.

## 7. Cửa sổ mất dữ liệu khi ACK quá sớm

Đối chiếu với trường hợp trên:

```text
T0 A delivers evt-901 to Shovel.
T1 Shovel uses on-publish; sends basic.publish towards B.
T2 Shovel ACKs A (B has not confirmed).
T3 WAN connection breaks before B accepts/persists publish.
T4 A has deleted/acked source delivery.
T5 B never had a durable copy of evt-901.
=> evt-901 can be lost.
```

Với `no-ack`, khoảng rủi ro còn mở rộng: A có thể coi delivery đã xong **ngay khi Shovel nhận**, trước cả khi Shovel publish đến B.

Không nên khẳng định `on-confirm` “bảo đảm không mất trong mọi tình huống”. Nếu B nhận publish nhưng destination queue có TTL/overflow làm loại message, hoặc publish không route tới queue mong muốn, hoặc B mất vượt quá bảo đảm replica, message vẫn có thể không tồn tại ở đích theo yêu cầu nghiệp vụ. Phải **định nghĩa fault model và retention contract**.

## 8. Reconnect thay đổi điều gì?

Shovel sử dụng connection tới cả nguồn và đích. Khi một đầu mất kết nối, nó có cơ chế reconnect; cấu hình `reconnect-delay` là thời gian chờ (giây) trước lần kết nối lại, mặc định khoảng 1 giây trong tài liệu Shovel hiện hành.

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Running: Source + destination connections ready
    Running --> Reconnecting: Connection / broker fault
    Reconnecting --> Running: Authentication + topology + links recovered
    Reconnecting --> Terminated: Nonrecoverable issue / stopped
    Terminated --> [*]
```

Các tình huống cần phân biệt:

- **Source A disconnect:** những deliveries còn unacked trên channel A có thể được broker giao lại khi connection mất.
- **Destination B disconnect:** attempts đã gửi nhưng chưa confirm là **in-doubt**. Không được coi đã thất bại tuyệt đối; nếu B đã commit nhưng confirm không đến, reconnect có thể tạo duplicate.
- **Shovel process crash:** trạng thái in-memory của bridge mất, nhưng A có thể redeliver unacked message; không nên dựa vào map volatile để ngăn duplicate.
- **Node Shovel đang chạy chết:** trong cluster có thể khởi động lại shovel trên node khác theo cơ chế plugin; cần xác minh thực tế.
- **Topology không còn:** queue/exchange thiếu, permission sai, URI invalid; reconnect liên tục không tự sửa cấu hình nghiệp vụ.
- **Credential hết hạn/certificate sai:** TCP có thể mở, nhưng AMQP/TLS handshake vẫn thất bại.

### Reconnect delay không phải retry nghiệp vụ

`reconnect-delay` điều chỉnh **nhịp tạo lại connection**, không phải TTL, DLQ hay số lần xử lý một event. Một link liên tục thử lại sau 1 giây có thể làm tăng log và áp lực IdP/network khi outage dài. Với nhiều link, cân nhắc delay, retry budget ở các lớp khác và quan sát số lần reconnect; không sửa bằng cách đặt delay bằng 0 vì một số chế độ Shovel hiểu **0 là không reconnect**.

### Nhiều endpoint source/destination

Shovel có thể được cung cấp **danh sách URIs** cho nguồn/đích; khi reconnect nó chọn endpoint theo cơ chế plugin (không nên giả định là round-robin hoặc luôn chọn node khỏe nhất). Một URI tới node của **cluster A** không biến nó thành một cluster mới: các endpoints thuộc cùng cluster cần chia sẻ topology/vhost/permissions tương thích.

Khi broker A mất một node nhưng queue có quorum, reconnect tới node khác có thể thành công; tuy nhiên **không tự bảo đảm queue đang có majority**. Kiểm tra quorum queue membership của đúng queue.

## 9. Dynamic Shovel: cấu hình an toàn cho lab hai cluster

Mô hình kiểm thử có hai cluster độc lập và hai queue đã được tạo trước:

```text
Cluster A:
  virtual host: orders_src
  queue:        it.transfer.source.q
  messageId:    same business eventId across retries

Cluster B:
  virtual host: orders_dst
  queue:        it.transfer.destination.q
  type:         quorum or durable classic according to contract

Bridge:
  Shovel named: it-orders-cross-cluster
  ack-mode:     on-confirm
  reconnect-delay: 5
  src-prefetch-count: 20
```

Bật các plugin cần thiết trên cluster chạy Shovel (không nhất thiết trên cả hai endpoint clusters nếu chúng chỉ phục vụ AMQP):

```bash
# Chỉ chạy trên RabbitMQ lab với quyền được phê duyệt.
rabbitmq-plugins enable rabbitmq_shovel
rabbitmq-plugins enable rabbitmq_shovel_management

# Kiểm tra trạng thái Shovel khi đã cấu hình.
rabbitmqctl shovel_status --formatter=pretty_table
```

**Dynamic Shovel** được tạo bằng runtime parameter `shovel`; có thể dùng `rabbitmqctl set_parameter`, `rabbitmqadmin` hoặc Management HTTP API. Ví dụ JSON định nghĩa của một dynamic shovel dùng AMQP 0-9-1:

```json
{
  "src-protocol": "amqp091",
  "src-uri": "amqps://source-broker.example.net/orders_src",
  "src-queue": "it.transfer.source.q",
  "src-predeclared": true,

  "dest-protocol": "amqp091",
  "dest-uri": "amqps://target-broker.example.net/orders_dst",
  "dest-queue": "it.transfer.destination.q",
  "dest-predeclared": true,

  "ack-mode": "on-confirm",
  "reconnect-delay": 5,
  "src-prefetch-count": 20,
  "dest-add-forward-headers": true
}
```

**Đây là JSON cấu hình mẫu**, chưa chứa cơ chế auth/TLS hoàn chỉnh; URI ở trên chỉ là host/vhost minh họa. Cần cấp credentials bằng secret manager hoặc runtime parameters được quản lý bảo mật theo hạ tầng. Nếu dùng credentials trong AMQP URIs, những URIs có thể hiển thị trong definitions/management/backup; phải hạn chế truy cập, scrub logs và tránh commit plaintext URI vào Git.

### Tại sao dùng `src-predeclared` và `dest-predeclared`?

Nếu không có queue tại endpoint, Shovel có thể khai báo queue theo mặc định, và nếu không cung cấp arguments, có thể tạo **classic durable queue** thay vì quorum queue mà kiến trúc yêu cầu. Với lab và production có topology sở hữu bởi nền tảng, đặt predeclared và **provision queue trước** giúp tránh khác biệt ngầm. Việc đặt predeclared cũng có thể làm link chờ tới khi topology sẵn sàng.

Kiểm tra queue type, durable, bindings và vhost **trên cả A và B**. Không dựa vào việc Shovel báo `running` để khẳng định queue B có cấu hình replication như thiết kế.

### Cách tạo runtime parameter

Khi sử dụng `rabbitmqctl set_parameter`, đối số thứ tư là JSON object tương ứng. Trong tài liệu này, lệnh dưới dùng file cấu hình được công cụ triển khai sinh an toàn; cần thay đường dẫn và endpoint theo lab:

```bash
# Cú pháp minh họa khi chạy trong vhost quản lý của Shovel.
# Không đưa user/password vào command line hoặc shell history.
rabbitmqctl -p orders_src set_parameter shovel it-orders-cross-cluster \
  '{"src-protocol":"amqp091","src-uri":"amqps://source-broker.example.net/orders_src","src-queue":"it.transfer.source.q","src-predeclared":true,"dest-protocol":"amqp091","dest-uri":"amqps://target-broker.example.net/orders_dst","dest-queue":"it.transfer.destination.q","dest-predeclared":true,"ack-mode":"on-confirm","reconnect-delay":5,"src-prefetch-count":20}'
```

Thực tế phải bảo đảm Shovel được cấp auth/TLS trust cho cả endpoints, ví dụ bằng secret-backed configuration và đúng version RabbitMQ. Lệnh không chứa credential nên **không thể mặc nhiên đăng nhập** được remote brokers có authentication bình thường; đây là **mẫu schema/flags**, không phải deployment hoàn chỉnh có thể chạy mọi môi trường.

Để tránh lỗi shell quoting/cấu hình, production automation thường gọi Management HTTP API:

```text
PUT /api/parameters/shovel/{vhost}/{name}
Content-Type: application/json

{
  "value": {
    "src-protocol": "amqp091",
    "src-uri": "amqps://source-broker.example.net/orders_src",
    "src-queue": "it.transfer.source.q",
    "src-predeclared": true,
    "dest-protocol": "amqp091",
    "dest-uri": "amqps://target-broker.example.net/orders_dst",
    "dest-queue": "it.transfer.destination.q",
    "dest-predeclared": true,
    "ack-mode": "on-confirm",
    "reconnect-delay": 5,
    "src-prefetch-count": 20
  }
}
```

Endpoint API cần credential quản trị đủ quyền, truy cập qua TLS và được kiểm soát/ghi audit. Khi vhost chứa `/`, encode path segment đúng quy tắc URL. Không dùng Management API từ application consumer với tài khoản có quyền quá rộng.

## 10. Tiền đề độ bền: nguồn và đích phải phù hợp với cam kết

`on-confirm` chỉ có ý nghĩa khi cả hai phía đáp ứng giả định về độ bền.

**Ở nguồn A:**

- Queue chứa message đã được tạo đúng type/durable/quorum theo contract.
- Producer ban đầu dùng message persistence và publisher confirms khi cần.
- Message chưa ACK không bị loại do TTL, max-length, overflow hoặc thao tác purge/delete trong lúc chờ mạng hồi phục.
- Nếu quay lại dùng queue classic, phải hiểu khả năng mất node lưu queue tương ứng.
- Khi source consumer bridge disconnect, broker có thể redeliver unacked delivery nếu queue vẫn giữ được nó.

**Ở đích B:**

- Queue/exchange/binding có thật và đúng `vhost`.
- Nếu publish vào exchange, cần xác minh routing (`mandatory`/returns hoặc topology contract), không coi confirm là queue receipt.
- Type/replicas của quorum queue đáp ứng fault model, không chỉ cluster B có ba nodes.
- TTL/overflow/dead-letter policy không âm thầm loại message cần giữ.
- Consumer B không ACK trước khi commit nghiệp vụ.

### Destination confirm không tự giữ message vĩnh viễn

Publisher confirm là tín hiệu B chấp nhận publish theo semantics đang cấu hình; nếu sau đó operator xóa queue, TTL hết hạn, disk bị mất ngoài khả năng chịu lỗi hoặc consumer làm sai, ACK trước đó không phải bảo hiểm. Cần gắn cam kết với **storage/retention/replication và runbook** cụ thể.

## 11. So sánh các cửa sổ lỗi quan trọng

| Thời điểm xảy ra lỗi | Trạng thái nguồn A | Trạng thái đích B | Rủi ro | Hành vi đúng |
| --- | --- | --- | --- | --- |
| Trước khi Shovel nhận message | Ready ở A | Chưa có | Chậm truyền | Reconnect và tiếp tục consume |
| Sau source delivery, trước publish B | Unacked ở A | Chưa có | Redelivery sau connection close | **Không ACK A** |
| Sau publish B, trước confirm | Unacked ở A | **Không rõ** đã nhận hay chưa | Có thể duplicate nếu retry | `IN_DOUBT`, retry cùng ID |
| Sau confirm B, trước ACK A | Unacked ở A | Đã được B xác nhận | **Duplicate khi A redeliver** | Idempotent B |
| Sau ACK A thành công | Đã được A loại khỏi queue | B đã confirm | B trở thành nguồn lưu chính | Bảo vệ B/consumer |
| Sau B deliver, trước DB COMMIT | B đang unacked | DB chưa có effect | Consumer redelivery | Retry và hạn chế poison |
| Sau DB COMMIT, trước ACK B | B đang unacked | DB đã commit | **Duplicate processing** | Unique eventId/transaction |
| Bridge `no-ack` và chết trước publish B | A có thể đã loại message | B chưa nhận | **Loss** | Không dùng cho dữ liệu quan trọng |
| Unroutable publish vào B rồi ACK A | Có thể bị loại ở A | Không queue nhận | **Loss** | Phát hiện return và không ACK A |
| TTL hoặc overflow trên A/B | Phụ thuộc policy | Phụ thuộc policy | Message bị discard theo contract | Tách retention from transfer safety |

Một **cửa sổ lỗi** có thể phát sinh từ nhiều nguyên nhân: process crash, network partition, firewall, TLS renewal, node failover, message persistence latency hoặc channel exception. Cần test theo timeline thay vì chỉ kill broker rồi nhìn queue depth.

## 12. Federation: reconnect và duplicate theo từng mô hình

### 12.1. Exchange Federation

Exchange federation phân phối một luồng message từ upstream exchange tới downstream exchange khi các bindings/routing cho phép. Đích có thể có nhiều consumers hoặc local queues:

```mermaid
flowchart LR
    P[Publisher Site A] --> UA{Upstream exchange A}
    UA --> LA[(Local A queue)]
    UA --> FL[Federation link]
    FL --> DA{Downstream exchange B}
    DA --> LB[(Queue B1)]
    DA --> LC[(Queue B2)]
```

**Điều cần tránh:** gọi đây là “di chuyển một message khỏi queue A tới queue B”. Một event có thể được **phân phối** tới nhiều nơi, phục vụ pub/sub. Nếu có nhiều đường federation hoặc đồng thời dual-publish, **cùng logical event** có thể đến một đích qua nhiều đường.

Federated exchanges có cơ chế kiểm soát forwarding/hop và tránh một số vòng lặp theo thông tin federation, nhưng **không phải deduplication nghiệp vụ** khi producer gửi trùng hoặc topology có đường chồng lặp. Không tự bỏ idempotency vì tin rằng federation “đã chống loop”.

### 12.2. Queue Federation

Federated queue khác Shovel:

- Di chuyển message giữa các queue khi có demand từ local consumers và tình trạng upstream thích hợp, không vô điều kiện.
- Không phải dịch vụ replicate mọi message trên cả hai queue cùng lúc.
- Có thể thay đổi thứ tự: những messages đi các đường khác nhau không nhất thiết được consume theo thứ tự publish ban đầu.
- Với TTL/per-queue policy, mỗi queue có cấu hình riêng; khi message di chuyển, tính toán TTL và retention cần hiểu theo semantics từng queue.
- Nếu kết hợp **federated queues và federated exchanges** không cẩn thận, có thể có nhiều bản sao cùng message tại một site.

Vì vậy **không lấy việc queue B trống** để kết luận link lỗi, nếu consumer demand chưa khiến message được chuyển. Khi test, phải tạo **điều kiện đủ để queue federation kéo message**.

### 12.3. Reconnect Federation

Federation upstream có `reconnect-delay`. Links cố gắng phục hồi khi connectivity gián đoạn, nhưng không phải mọi lỗi đều có thể tự chữa. Nếu upstream queue/exchange mất, policy không còn match hoặc link lỗi quá thường xuyên, cần nhìn logs và trạng thái link, điều chỉnh config hoặc can thiệp vận hành.

Nếu queue federation link chạy trên node giữ downstream queue leader và leader đổi, link có thể được tạo lại ở node phù hợp. Đây là lý do phải quan sát **queue leadership và link state**, không chỉ các TCP ports.

## 13. Custom Java bridge: mô hình ACK an toàn

Khi cần lọc, đổi định dạng, thêm chữ ký hoặc kiểm toán trong khi truyền liên cụm, có thể viết bridge Java riêng. Khi đó logic cốt lõi phải theo thứ tự:

```text
1. Consume message from A, manualAck = false
2. Preserve stable event ID and relevant message properties
3. Publish to B with persistent delivery when required
4. Wait for publisher confirm and validate routing
5. Only then basicAck(source deliveryTag)
6. On error/timeout: do not Ack A; recover connections and retry
```

Dưới đây là **ví dụ Java RabbitMQ client dạng một lần đọc để nghiên cứu**. Nó dùng `basicGet` vì dễ nhìn thứ tự ACK/confirm; **không nên dùng polling basicGet cho một bridge production tốc độ cao**. Hệ thống thật nên dùng `basicConsume`, bounded prefetch, publisher confirms bất đồng bộ và recovery state machine.

```java
package com.example.bridge;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import java.util.concurrent.atomic.AtomicBoolean;

public final class OneMessageBridge {

    public static void transferOne(
            String sourceUri, String sourceQueue,
            String destinationUri, String destinationQueue) throws Exception {

        ConnectionFactory srcFactory = new ConnectionFactory();
        srcFactory.setUri(sourceUri);
        ConnectionFactory dstFactory = new ConnectionFactory();
        dstFactory.setUri(destinationUri);

        // Production: AMQPS, CA/hostname verification và secrets an toàn.
        try (Connection srcConn = srcFactory.newConnection("bridge-source");
             Connection dstConn = dstFactory.newConnection("bridge-dest");
             Channel src = srcConn.createChannel();
             Channel dst = dstConn.createChannel()) {

            // Cả hai queues phải được provision trước và được xác minh.
            GetResponse item = src.basicGet(sourceQueue, false); // manual ACK
            if (item == null) {
                return;
            }

            long tag = item.getEnvelope().getDeliveryTag();
            AMQP.BasicProperties props = item.getProps();
            AtomicBoolean returned = new AtomicBoolean(false);

            // Chỉ một publish in-flight trên channel đích trong ví dụ này.
            dst.addReturnListener(ret -> returned.set(true));
            dst.confirmSelect();

            try {
                // Default exchange: routingKey = tên queue đích.
                dst.basicPublish(
                        "", destinationQueue, true, props, item.getBody());
                dst.waitForConfirmsOrDie(5_000L);

                if (returned.get()) {
                    throw new IllegalStateException(
                            "Destination publish was returned/unroutable");
                }

                // Chỉ ACK nguồn sau khi B đã confirm và routing hợp lệ.
                src.basicAck(tag, false);
            } catch (Exception uncertain) {
                // KHÔNG ACK nguồn. Đóng channel/connection khi thoát try,
                // delivery unacked sẽ đủ điều kiện redelivery ở A.
                // Nếu B đã nhận nhưng confirm/ACK thất lạc, có thể DUPLICATE.
                throw uncertain;
            }
        }
    }
}
```

**Điều kiện quan trọng của snippet:**

- Các biến `sourceUri`/`destinationUri` phải lấy từ secret-backed config, có TLS và hostname verification thật; bản demo không tự cung cấp trust store/cert.
- Một `Channel` chỉ dùng bởi một publisher trong ví dụ, tránh lỗi thread-safety khi mở rộng.
- `basicGet(..., false)` nghĩa là **không auto-ack**. Nếu connection chết trước `basicAck`, A có thể redeliver.
- Default exchange publish vào tên queue đích đã tồn tại, `mandatory=true` để phát hiện unroutable. Cần vẫn kiểm tra `basic.return`.
- `waitForConfirmsOrDie` chỉ áp dụng publisher confirm của B. Nếu timeout, **không có kết luận chắc chắn** về bản publish đã được lưu hay chưa.
- `AMQP.BasicProperties` giúp giữ `messageId` nếu nó đã có ở A; production cần chuẩn hóa `deliveryMode`, `headers`, schema/content type và tracing theo contract.
- Code không tự xử lý reconnect, transactions, metrics, DLQ, backoff, load balancing, graceful shutdown; đây là **mẫu phân tích ranh giới ACK**, không phải production-ready bridge.

### Cẩn trọng với automatic connection recovery

RabbitMQ Java client có thể recovery connection và topology sau một số lỗi. Tuy nhiên **không được giả định các publish chưa confirm được client tự phát lại an toàn** sau recovery. Các in-flight messages thường cần nguồn bền vững (queue A/outbox) và logic ứng dụng xử lý retry.

Khi reconnect, delivery tags của **channel mới** khác trước; đừng dùng tag cũ để ACK sau recovery. Chỉ ACK delivery trên đúng source channel đang sở hữu nó.

## 14. Spring AMQP tại đích: idempotent consumer

Từ góc nhìn consumer B, duplicate có thể do:

1. Shovel confirm B xong nhưng ACK A mất.
2. Producer A đã publish trùng vì thiếu confirm A.
3. Consumer B commit DB rồi mất ACK B.
4. Dual-write hoặc replay trong quá trình migration.
5. Hai federation routes đưa cùng event đến một queue.

Vì vậy consumer phải có **business event ID ổn định**, unique constraint và transaction phù hợp.

### Bảng PostgreSQL minh họa

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Bảng này cần kết hợp với business tables trong **cùng một transaction**, tránh hai workers cùng thực hiện side effect cho một event.

### Ví dụ Spring listener

```java
package com.example.bridge.consumer;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class IncomingOrderListener {

    private final OrderEventService orderEventService;

    public IncomingOrderListener(OrderEventService orderEventService) {
        this.orderEventService = orderEventService;
    }

    // Listener container của app phải được cấu hình MANUAL ack.
    @RabbitListener(queues = "it.transfer.destination.q")
    public void handle(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        if (eventId == null || eventId.isBlank()) {
            // Contract violation: cần chính sách reject/DLQ rõ ràng.
            channel.basicReject(tag, false);
            return;
        }

        // applyOnce commit atomically; duplicate được nhận diện và bỏ qua.
        orderEventService.applyOnce(eventId, message.getBody());

        // Dù đã thấy duplicate, vẫn ACK delivery hợp lệ tại B.
        channel.basicAck(tag, false);
    }
}
```

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
        concurrency: 2
```

Ví dụ này chỉ mô tả **happy path** và contract error `basicReject(false)`. Khi `applyOnce` ném exception, cần recovery policy của listener container (NACK/requeue, bounded retry + DLQ) và quy tắc không tự ACK delivery lỗi. Không ném lỗi sau khi đã basicReject cùng tag để tránh double settlement; cần kiểm soát handler và cấu hình listener tương ứng.

Phác thảo service transaction:

```java
@Transactional
public void applyOnce(String eventId, byte[] payload) {
    int inserted = jdbcTemplate.update(
        "INSERT INTO processed_events (consumer_name, event_id) " +
        "VALUES (?, ?) ON CONFLICT DO NOTHING",
        "orders-destination", eventId);

    if (inserted == 0) {
        // Đã xử lý logical event này ở một delivery trước đó.
        return;
    }

    orderRepository.applyBusinessChange(payload);
    // Cả insert marker và business update phải commit cùng transaction.
}
```

`@Transactional`, `jdbcTemplate`, `orderRepository` là thành phần dự án tự cung cấp; cần cấu hình cùng datasource/transaction manager. Nếu xử lý gọi dịch vụ thanh toán bên ngoài, DB transaction không tự bảo đảm external API exactly-once; cần idempotency key ở đích hoặc outbox/saga.

### Tại sao chỉ kiểm tra `redelivered` là chưa đủ?

Một duplicate do Shovel publish lại vào B có thể được broker B xem như **message mới**, với `redelivered=false`. Vì vậy chỉ dựa vào `messageProperties.isRedelivered()` để dedup sẽ bỏ sót những duplicate xuyên cluster. Khóa dedup phải dựa vào event ID/operation ID, không dựa vào dấu cờ transport.

## 15. Metadata, headers và tính nhất quán sau chuyển cụm

Bridge/Shovel có thể bảo tồn hoặc điều chỉnh message properties, headers và routing. Cần quy định rõ contract:

| Metadata | Có ý nghĩa gì? | Cách xử lý |
| --- | --- | --- |
| `messageId` | Event/business ID nếu contract định nghĩa | Bảo toàn qua transfer và retry |
| `correlationId` | RPC/request trace, nếu có | Giữ nếu cùng request; không dùng thay event ID |
| `contentType`/`contentEncoding` | Cách giải mã body | Bảo toàn đúng serialization |
| `headers.traceparent` | Distributed tracing | Tạo span bridge riêng, liên kết trace |
| `timestamp` | Thời điểm tạo message | Không coi timestamp chuyển cụm là timestamp business |
| `deliveryMode` | Yêu cầu persistence cho classic queue/AMQP | Duy trì theo contract và queue type |
| `x-death` hoặc redelivery metadata | Lịch sử dead-letter/attempt theo broker | Không dùng làm dedup key toàn hệ thống |
| `x-shovelled` | Metadata Shovel nếu bật forwarding headers | Hữu ích chẩn đoán, không phải chứng thực nguồn |

Có thể bật `dest-add-forward-headers` ở Shovel để bổ sung thông tin đường chuyển. Nhưng không đưa **credential/PII** vào headers; header có thể đi vào DLQ, logs và tracing.

### Schema evolution

Cluster A có thể chạy phiên bản ứng dụng cũ hơn B. Một message JSON đã được B nhận nhưng không giải mã được sẽ gây retry/DLQ. Cần schema version và backward/forward compatibility; **reconnect thành công không đồng nghĩa contract deserialize tương thích**.

Khi chuyển định dạng tại bridge, idempotency key phải đại diện cho **logical event trước/sau transform**. Không dùng hash toàn bộ JSON body một cách mù quáng: thay thứ tự fields, timestamp hoặc headers có thể đổi hash dù cùng event logic.

## 16. Ordering: thứ tự qua WAN không được giả định

Một queue nguồn đơn lẻ có thể đảm bảo một mức thứ tự nhất định trong điều kiện consumer, prefetch và redelivery cụ thể. Qua hai cluster, ordering có thể thay đổi do:

- Nhiều Shovels/bridge instances tiêu thụ cạnh tranh.
- Nhiều connections/channels và confirm callbacks bất đồng bộ.
- Retry message cũ xen với messages mới.
- Queue federation di chuyển messages theo nhu cầu và nhiều đường đi.
- Destination có nhiều consumers, xử lý song song.
- DLQ/retry đưa message quay lại ngoài thứ tự ban đầu.

Ví dụ:

```text
A publishes: order-42.version=1, then order-42.version=2
Bridge publishes v1 to B, confirm is lost; v1 redelivered later
Bridge publishes v2 to B, B consumer applies v2 first
Bridge retries v1, B sees v1 after v2
```

Idempotency **chặn lặp** nhưng **không tự chặn xử lý lùi version**. Nếu nghiệp vụ cần ordering per entity, có thể dùng:

- `aggregateId` và `sequence/version`.
- Conditional update: chỉ áp dụng nếu `newVersion > storedVersion`.
- Partition/routing theo aggregate để giảm cạnh tranh.
- Per-key serialization tại consumer khi cần.
- Định nghĩa xử lý gap/missing version và replay.
- Không hứa global ordering across clusters khi có parallelism/recovery.

### Minh họa SQL chống xử lý lùi version

```sql
UPDATE order_projection
SET status = :new_status,
    version = :new_version
WHERE order_id = :order_id
  AND version < :new_version;
```

Đây chỉ là một dạng compare-and-set; nếu bắt buộc xử lý **mọi intermediate event** chứ không chỉ trạng thái mới nhất, cần thiết kế sequence/gap buffer và transactional state machine.

## 17. Prefetch, backpressure và throughput

Shovel có tham số `src-prefetch-count` để giới hạn **số message nguồn chưa ACK** mà link giữ in-flight. Tài liệu hiện hành nêu giá trị mặc định khoảng 1000 cho AMQP 0-9-1 Shovel, nhưng không phải mọi workload nên sử dụng mặc định đó.

Nếu B chậm hoặc WAN RTT cao:

- `on-confirm` giữ nhiều deliveries unacked ở A trong lúc chờ confirm B.
- `prefetch` quá thấp giới hạn throughput, nhưng dễ kiểm soát memory.
- `prefetch` quá cao khiến backlog unacked lớn, khi Shovel chết có thể redeliver nhiều message và gây duplicate burst.
- Destination queue vẫn chịu memory/disk resource alarms, max-length/overflow và consumer capacity.
- Tăng số bridge instances có thể tăng throughput nhưng cũng tăng số concurrent in-flight, phá thứ tự và áp lực B.

Một ước lượng định tính theo Little’s Law:

```text
in_flight_needed ≈ throughput_target_per_second × average_ack_latency_seconds

Ví dụ:
250 messages/s × 0,2 s = 50 messages in-flight
```

Đây là **ước lượng ban đầu**, không phải tuning chuẩn cho mọi workload. Cần dùng p95/p99, burst size, kích thước message, memory available và confirm batching để xác định prefetch.

### Reconnect storm

Khi kết nối WAN hồi phục sau 30 phút outage, cả trăm links cùng reconnect và đọc backlog có thể làm B quá tải:

1. Shovels mở source/destination connections đồng loạt.
2. Nhiều request TLS/auth tới IdP/broker.
3. Prefetch lớn kéo hàng nghìn message vào trạng thái unacked.
4. B tăng memory/disk I/O, phát flow control.
5. Confirm latency tăng, source messages bị giữ lâu hơn.
6. Link timeout/reconnect thêm một vòng, làm tình hình nặng hơn.

Thiết kế nên có giới hạn concurrency, prefetch, tốc độ chuyển, backlog budget và alert. Nếu hệ thống bridge custom, dùng exponential backoff có jitter và bounded workers. Với Shovel, dùng các knobs được plugin hỗ trợ và traffic management của hạ tầng; không giả định Shovel tự giải quyết toàn bộ admission control ứng dụng.

## 18. TTL, overflow, DLX và data-retention qua hai cụm

Khi message chuyển giữa cluster, **mỗi queue áp dụng cấu hình retention riêng**. Một số tình huống:

- A có message TTL 24 giờ; khi WAN ngừng 26 giờ, messages có thể hết hạn trước khi Shovel chuyển.
- B có max-length với overflow drop-head; Shovel vẫn có thể nhìn thấy confirms hợp lệ cho một số publish nhưng backlog cũ bị loại theo policy.
- B có DLX nhưng exchange/binding đích sai, message reject không nằm ở DLQ mong muốn.
- Quorum queue dead-lettering có các chiến lược với bảo đảm khác nhau tùy version/policy.
- Đường retry của B có thể tạo nhiều physical deliveries của cùng logical event và ảnh hưởng SLA.

**Bảo đảm truyền** không thay **bảo đảm giữ message**. Cần báo cáo rõ **RPO/RTO**, TTL, DLQ retention, max-length, overflow, quorum replication và lịch vận hành.

### Đừng để DLQ thành “bãi chứa vô hạn”

Nếu B không giải mã được 1% events mà Shovel tiếp tục chuyển 100.000 events/phút, DLQ có thể tăng nhanh. Đặt alert theo rate và tuổi message, runbook xử lý/replay có dedup, chính sách retention, tránh bật auto-replay không giới hạn gây retry storm.

## 19. Cutover, migration và dual-write giữa các cluster

Chuyển hệ thống từ A sang B thường cần một chiến lược cutover rõ ràng.

### 19.1. Chỉ một đường di chuyển qua Shovel

```text
T0  Producer chỉ ghi A
T1  Shovel A -> B bật on-confirm
T2  B consumer xử lý và dedup
T3  Đối soát backlog A, in-flight, B/DLQ và business ledger
T4  Tạm dừng ghi mới vào A hoặc chuyển producer có kiểm soát
T5  Chờ toàn bộ dữ liệu cần chuyển được đối soát
T6  Tắt Shovel khi không còn nhu cầu
```

Lưu ý `ready=0` ở A **không đủ** nếu Shovel đang giữ nhiều messages `unacked` hoặc B còn backlog/DLQ. Chỉ tuyên bố hoàn tất khi các event IDs cần chuyển được đối soát theo business contract.

### 19.2. Dual-publish A và B

Nếu một producer gửi cùng event đến cả hai cluster:

```mermaid
flowchart TB
    P[Order Service] -->|publish eventId evt-200| A[(Cluster A)]
    P -->|publish same eventId evt-200| B[(Cluster B)]
    A -->|optional Shovel| B
    B --> C[Idempotent Consumer]
```

B có thể nhận event qua **hai đường**: producer trực tiếp và Shovel. Nếu cả hai đường tồn tại, duplicates không chỉ là “lỗi hiếm do network”; chúng là hệ quả **dự kiến** của topology. Cần cutover window, routing switch và idempotency.

Không thể biến hai lệnh publish độc lập thành atomic dual-write chỉ bằng việc chờ hai confirms. Khi một nơi confirm, nơi kia timeout, producer phải ghi trạng thái **partial success / in-doubt** và đối soát. Transactional outbox + dispatcher hoặc một nguồn event log bền vững có thể giúp retry đúng logical ID.

### 19.3. Active-active cần tránh vòng lặp

Đặt Shovel A→B và B→A cùng queue có thể tạo **loop**: message được chuyển sang B rồi quay lại A và tiếp tục. Nếu không có điều kiện route/dedup, một event có thể nhân bản vô hạn.

Đối với federation, cần hiểu semantics vòng lặp khác nhau giữa exchange và queue federation; **không** áp dụng quy tắc một chiều của Shovel cho toàn bộ federation. Khi xây hệ thống multi-region active-active, phải xác định event ownership, origin cluster ID, hop/routing rules và chiến lược conflict resolution.

## 20. Từ ACK nguồn đến nghiệp vụ đúng: event ledger và đối soát

Nên có ledger bền vững lưu các ID cần chuyển và trạng thái:

| Trường | Ý nghĩa |
| --- | --- |
| `event_id` | Khóa logic ổn định |
| `origin_cluster` | A hoặc site phát sinh event |
| `source_published_at` | Thời điểm producer gửi A |
| `source_confirmed_at` | A đã confirm publish |
| `destination_observed_at` | B hoặc consumer B nhìn thấy event |
| `destination_processed_at` | B đã commit nghiệp vụ |
| `destination_attempt_count` | Số lần nhìn thấy logical event tại B |
| `schema_version` | Contract mà consumer B đã xử lý |
| `transfer_run_id` | Lần chuyển/cutover phục vụ audit |
| `last_outcome` | ACK, duplicate, DLQ, pending, in-doubt ... |

Cần phân biệt ledger của **producer ban đầu** với ledger của **bridge** và **consumer B**. Shovel plugin không tự tạo một business database ledger; đội tích hợp có thể dùng dữ liệu từ producer outbox, consumer processed_events và metrics/queue state để đối chiếu.

### Định nghĩa tiêu chí “không mất message” hợp lý

Gọi `C` là tập event IDs đã được A confirm và nằm trong phạm vi cần di chuyển (không bị retention policy chủ động loại trước cutover). Sau khi hệ thống ổn định:

```text
Với mỗi id trong C:
  id đã được B consumer commit thành công
  HOẶC còn hiện diện trên một đường lưu hợp lệ để tiếp tục xử lý:
       A source queue / A unacked / B destination queue /
       B retry queue / B DLQ

Không yêu cầu exactly one physical delivery.
Yêu cầu at most one business effect cho cùng id/operation.
```

**Không dùng** `source_ready=0` làm điều kiện duy nhất. Một message có thể đang unacked hoặc đã sang DLQ; một message có thể được ACK ở A nhưng B consumer chưa thành công. Cũng không được tính attempt `IN_DOUBT` là message chắc chắn mất.

### Khả năng audit trong migration

Báo cáo ít nhất cần số logical IDs:

- Source confirmed; source ready/unacked.
- Destination observed và business committed.
- Destination duplicate detections.
- Destination retry/DLQ.
- In-doubt attempts/connection gaps.
- Những IDs chưa đối soát và nguyên nhân.
- Data retention/TTL hoặc policy discard có chủ đích.

## 21. Giám sát link và message flow

### Shovel status

RabbitMQ có thể xuất trạng thái Shovel qua:

```bash
rabbitmqctl shovel_status --formatter=pretty_table

# Với shovel management plugin:
# GET /api/shovels
```

Các trạng thái chính có thể gồm `starting`, `running`, `terminated`, kèm thông tin thời điểm đổi state. **`running` chỉ nghĩa link đang thực hiện công việc transport**, không chứng minh B consumer đã commit hay không có duplicate.

### Federation status

```bash
# Chỉ có khi federation plugin được bật.
rabbitmqctl federation_status

# Trên node đang chứa link, xem trạng thái và lỗi của link.
# Management plugin/federation management plugin hỗ trợ quan sát link.
```

Status federation trên một node có thể không phải cluster-wide; khi có failover, cần kiểm tra nơi link đã được tạo lại. Nếu có policy matching conflict, upstream set hoặc permission sai, status link có thể không phản ánh đúng điều mong muốn.

### Metrics nên có

| Metric/observation | Cần trả lời |
| --- | --- |
| Link state và reconnect count | Có đang flap liên tục không? |
| WAN latency/TLS handshake failure | Vì sao confirm chậm hoặc không connect? |
| Source `ready`/`unacked` | Đang chờ chuyển hay Shovel giữ nhiều deliveries? |
| Destination `ready`/`unacked` | B có đủ consumer capacity không? |
| Publisher confirms/returns | Transfer có được đích xác nhận và route không? |
| Business completion rate | Consumer B có thực sự xử lý được? |
| Duplicate event ID rate | Có ack gap hoặc dual-publish/replay không? |
| Retry/DLQ depth and age | Message lỗi đang tồn tại bao lâu? |
| Oldest unprocessed event age | Có vi phạm SLO cross-site không? |
| Connection/channel exceptions | Auth/TLS/quorum/network có lỗi? |
| Cluster quorum members | Queue ở A/B có đủ majority khi node mất? |
| Shovel/Federation config drift | Có đổi ack-mode/policies/target URI ngoài review? |

Tên metric ở bảng là **mô tả** cần ánh xạ sang RabbitMQ Management/Prometheus, Spring Micrometer và instrumentation riêng. Không giả định mọi tên được exporter cung cấp đúng nguyên văn.

### Cảnh báo có ích

- Shovel `terminated` hoặc không `running` ngoài maintenance window.
- Reconnect lặp nhanh, tần suất exception tăng.
- Source oldest message age vượt cross-region SLO.
- Destination consumer ACK rate giảm nhưng transfer tiếp tục.
- Duplicate rate tăng đột ngột sau reconnect/cutover.
- Queue đích không route được hoặc policy TTL/overflow đang loại message.
- Quorum queue critical mất majority ở A/B.
- Transfer tổng thành công giảm dù TCP ports hai đầu còn mở.

## 22. Security cho kết nối liên cụm

Vì Shovel và Federation là **AMQP clients**, chúng cần được cấp credentials và permissions trên nguồn/đích. Một link giữa hai datacenters mở rộng trust boundary:

1. Dùng **AMQPS/TLS** với CA và hostname verification phù hợp.
2. Cấp **user riêng** cho link, khác với tài khoản producer/consumer thông thường.
3. Giới hạn `read` ở source queue và `write` ở destination exchange/queue theo topology.
4. Chỉ cấp `configure` nếu link thực sự cần tự declare topology; ưu tiên predeclared và provisioning identity riêng.
5. Dùng vhost riêng đúng owner và quotas; không cấp full admin cho link.
6. Lưu URI credentials/token trong secret store và quản lý quyền đọc definitions/runtime parameters.
7. Rotation credentials phải được kiểm thử với reconnect; đừng xoay đúng lúc cutover mà không có plan.
8. Hạn chế nguồn network và Management API; không mở 15672/AMQP ports không kiểm soát.
9. Khi dùng OAuth access tokens ngắn hạn, kiểm tra khả năng renew/reconnect của link trên version cụ thể.
10. Audit thay đổi `ack-mode`: từ `on-confirm` sang `no-ack` là thay đổi **mức độ bảo đảm dữ liệu**, không phải tuning nhỏ.

**Không** đưa password thật vào ví dụ Git, shell history, logs, tracing hoặc ticket. Nếu endpoint có URI chứa credentials, bản export definitions và Management UI có thể trở thành nơi cần bảo vệ như một bí mật.

## 23. Kiểm thử lỗi có kiểm soát: ma trận kết quả

Tất cả các thử nghiệm dưới đây phải chạy trên **hai cluster lab** hoặc hai vhost test được phép, không gây sự cố trên production.

| Kịch bản | Fault injection | Quan sát cần có | Kỳ vọng |
| --- | --- | --- | --- |
| Happy path | Không lỗi | Source ACK sau destination confirm | Mỗi logical ID được B xử lý |
| A disconnect trước source delivery | Stop A trước consume | Source ready tăng | Không kết luận loss; transfer phục hồi |
| Shovel crash trước publish B | Kill bridge sau get | Source unacked/redelivery | Message có thể chuyển sau reconnect |
| B disconnect trước confirm | Kill B/WAN trong lúc publish | Attempt in-doubt | Source không ACK sớm với on-confirm |
| Crash sau confirm B trước ACK A | Fault hook/barrier | Hai deliveries có thể xuất hiện ở B | Idempotency giữ một business effect |
| Dùng `on-publish` rồi kill B | ACK A trước confirm | B có thể chưa lưu message | Chứng minh trade-off nguy cơ mất |
| Dùng `no-ack` rồi kill bridge | Source delivery auto-acked | B có thể thiếu message | Chứng minh không an toàn |
| Destination routing sai | Xóa binding test hoặc queue đích | Returned/unroutable hoặc link fault | Không ACK nguồn nếu transfer chưa an toàn |
| Credential hết hạn/TLS sai | Rotate token/cert lab | Reconnect fail | Alert và recovery khi sửa |
| Source quorum mất majority | Stop majority replicas test | Source delivery dừng | Không coi TCP open là queue healthy |
| Destination quorum mất majority | Stop replicas lab | Confirms chậm/fail | A giữ unacked khi on-confirm |
| B consumer crash sau DB COMMIT | Kill trước ACK | Delivery trùng | Một business effect |
| Dual-publish + Shovel | Publish cùng event A/B | Duplicate tới B qua hai đường | Dedup theo ID |
| WAN outage kéo dài qua TTL A | Ngắt link đủ lâu | A hết TTL theo policy | Phân biệt retention loss với transfer bug |
| Link reconnect storm | Restart broker/link nhiều lần | Connection churn/prefetch | Backpressure và alerts hoạt động |

**Không áp đặt “mọi publish phải được confirm ngay trong fault”**: lúc thiếu quorum hoặc mất kết nối, timeout là kết quả có thể xảy ra. Bài test phải phân loại `IN_DOUBT` và đối soát sau phục hồi.

## 24. Thiết kế fault injection xác định được ACK gap

Để tái tạo duplicate một cách đáng tin, không nên chỉ `Thread.sleep` ngẫu nhiên rồi kill. Phải có test hook/barrier hoặc môi trường điều khiển có thể dừng bridge tại đúng thời điểm:

```mermaid
sequenceDiagram
    participant T as Test Orchestrator
    participant A as Source A
    participant X as Controlled Bridge
    participant B as Destination B
    participant DB as Dedup DB
    A->>X: Deliver evt-777
    X->>B: Publish evt-777
    B-->>X: Confirm ACK
    X-->>T: Barrier: dest confirmed, src not ACKed
    T->>X: Kill/close connection now
    A->>X: Redeliver evt-777 on reconnect
    X->>B: Publish evt-777 again
    B->>DB: applyOnce(evt-777)
    DB-->>B: Only one business effect
```

Nếu dùng Shovel plugin thuần, chèn một barrier nội bộ đúng tại confirm/ACK không phải API chính thức. Có thể dùng một **custom bridge test-only** có hook trên đường ACK hoặc mô phỏng channel/connection loss có kiểm soát. Không khẳng định bài test đã tái tạo đúng ACK gap nếu chỉ đoán từ log timing.

### Test pseudocode với ledger

```java
@Test
void duplicateAfterAckGapDoesNotDuplicateBusinessEffect() {
    String eventId = "evt-777";

    source.publishAndAwaitConfirm(eventId);
    bridge.waitUntilDestinationConfirmed(eventId);

    // Test-only control: close source connection BEFORE source ACK.
    bridge.killBeforeSourceAck(eventId);
    bridge.restartAndAwaitRedelivery(eventId);

    destination.awaitBusinessProcessed(eventId);

    assertEquals(1, database.countBusinessEffects(eventId));
    assertTrue(destination.deliveryAttempts(eventId) >= 1);
    // Nếu test hook bảo đảm ACK gap thật, assert duplicate attempts.
}
```

Các thành phần `source`, `bridge`, `destination`, `database` thuộc **test infrastructure tự triển khai**; đây là pseudocode nhằm diễn giải assertion, không phải test có thể compile độc lập. Bài test phải lưu log/barrier evidence chứng minh B confirm đã đến trước khi A ACK.

### Kết quả pass/fail đúng

- **PASS (safety):** B confirmed, A không ACK sớm, mọi logical IDs được đối soát sau phục hồi.
- **PASS (idempotency):** dù có duplicate delivery, DB chỉ có một effect cho event.
- **INCONCLUSIVE:** fault không trúng thời điểm mong muốn, không quan sát được destination confirm hoặc ACK source.
- **FAIL:** confirmed logical ID bị mất ngoài retention contract; source ACK sớm khiến đích không nhận; duplicate gây double business side effect.

## 25. Kết nối khi chuyển từ cluster cũ sang mới

Một kế hoạch migration có thể kết hợp Shovel, parallel consumers và rollback window:

| Giai đoạn | Hành động | Điều kiện chuyển tiếp |
| --- | --- | --- |
| Chuẩn bị | Provision B topology, users, TLS, consumers | Quorum/permissions/schema validated |
| Bật Shovel | `on-confirm`, bounded prefetch | Link running, route đúng, confirms quan sát |
| Đồng bộ dữ liệu | Di chuyển backlog A → B | Ledger IDs được đối soát |
| Shadow/validation | B xử lý test/validation path | Không duplicate side effects |
| Cutover producer | Dừng/đổi nơi ghi có kiểm soát | Không mở hai đường chồng lặp ngoài kế hoạch |
| Drain source | Chờ ready/unacked cùng backlog/TTL/ DLQ | Không còn IDs chưa được giải quyết |
| Giữ rollback window | Đánh giá cutover, giữ bản sao/backup theo policy | Đạt SLO/health và audit |
| Decommission | Tắt link, thu hồi rights, dọn tài nguyên đã duyệt | Không xóa queues còn messages |

### Nếu cần rollback về A

Không tự động bật Shovel B→A trên toàn bộ queue mà không có định nghĩa ownership/loop prevention. Khi B đã xử lý một phần events, replay ngược có thể đưa duplicate tới A. Cần xác định source of truth và reconciliation strategy, giữ idempotency key, và tránh khởi tạo hai Shovel đối xứng đi vòng vô hạn.

### “Chuyển xong” phải dựa trên event IDs

Hai queue cùng có `messages_ready=0` nhưng có thể:

- Bridge đang giữ `unacked`.
- Message đã vào DLQ/retry.
- Consumer B đã ACK sớm nhưng database chưa commit.
- A chưa có publisher confirm cho một số events.
- Đã có duplicates được xử lý nhờ idempotency.

Vì vậy chỉ chốt chuyển đổi khi **toàn bộ logical events cần di chuyển đã được đối soát**.

## 26. Runbook khi link liên cụm bị lỗi

### Bước 1 — Xác định phạm vi

- Link Shovel/Federation nào, source/destination URIs và vhost nào?
- Link báo `running`, `starting` hay `terminated`?
- Có một link bị lỗi hay toàn bộ WAN/site?
- Có release, TLS cert/credential rotation, policy/queue migration gần đây không?
- Những producer confirms ở A/B và consumer ACK ở B đang ra sao?

### Bước 2 — Quan sát hai đầu

```bash
# Ở môi trường RabbitMQ đã cấp quyền quản trị.
rabbitmqctl shovel_status --formatter=pretty_table
rabbitmqctl federation_status

# Với queue quorum quan trọng:
rabbitmq-queues quorum_status -p orders_src it.transfer.source.q
# Thực hiện lệnh tương ứng trên cluster B/vhost orders_dst:
rabbitmq-queues quorum_status -p orders_dst it.transfer.destination.q
```

Đừng chạy `quorum_status` trên cluster sai rồi kết luận queue đích khỏe. Kiểm tra DNS, AMQPS TLS, auth, permission, source consumer count, source unacked, destination routing và Management plugin status.

### Bước 3 — Đánh giá ACK gap

1. Xác định link đang dùng `ack-mode` gì.
2. Nếu `on-confirm`, source unacked tăng khi WAN lỗi có thể là hành vi bảo vệ dữ liệu.
3. Nếu `on-publish`/`no-ack`, kiểm tra nguy cơ message được xóa khỏi A trước khi B xác nhận.
4. Nếu nhận nhiều duplicate sau reconnect, **không purge** queue để sửa số lượng; xác minh consumer B idempotent.
5. Nếu B không có binding, xem publisher returns/route và không đánh dấu transfer thành công chỉ dựa vào publish API call.

### Bước 4 — Khôi phục

- Sửa network/DNS/TLS/permissions/topology, tránh thay nhiều biến cùng lúc.
- Đảm bảo source và destination queues đúng type/retention.
- Khôi phục link theo cơ chế plugin; giám sát reconnect, flow control và latency.
- Cho backlog được xử lý với bounded rate/prefetch.
- Không restart nhiều quorum nodes cùng lúc để chữa link nếu cluster vẫn đang giữ majority.
- Dùng idempotency và outbox/ledger để replay `IN_DOUBT` hoặc xử lý orphaned events.

### Bước 5 — Đối soát và kết thúc

- Đếm logical IDs cần chuyển và IDs đã commit B.
- Kiểm tra source ready/unacked, destination ready/unacked/retry/DLQ.
- Phân loại duplicates đã được chặn và event thiếu kết quả.
- Báo cáo downtime, throughput, confirm p95/p99, reconnect counts.
- Ghi nhận thay đổi cấu hình, incident ID, khuyến nghị prevention.
- Chỉ đóng incident khi business SLO phục hồi, không chỉ khi TCP hai đầu mở.

## 27. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi `on-confirm` là exactly-once | Duplicate sau confirm B nhưng ACK A thất lạc | Idempotency theo event ID |
| Chọn `no-ack` vì queue A giảm nhanh | Mất message khi bridge chưa gửi tới B | Dùng `on-confirm` cho dữ liệu quan trọng |
| Chọn `on-publish` để tăng throughput mà không đánh giá risk | ACK A trước confirm B | Chấp nhận có chủ đích hoặc thay thiết kế |
| Coi confirm B là consumer B đã xử lý | Chốt migration quá sớm | Kiểm tra business commit, ACK và DLQ |
| Coi `RabbitTemplate.convertAndSend` return là publish success | Không biết broker B nhận hay chưa | Correlated publisher confirms |
| Chỉ theo dõi ready queue A | Bỏ sót unacked, DLQ, destination backlog | Đo nhiều trạng thái và event ledger |
| Retry với message ID/event ID mới | Không thể dedup | Giữ business ID ổn định |
| Dùng deliveryTag hay redelivered để dedup | Không bắt duplicate do republish | Unique event ID |
| Bridge tự reconnect và giả định mọi publish được tự replay | Có in-flight in-doubt | Recovery policy/ledger/outbox rõ |
| Tăng prefetch không giới hạn | Unacked burst và memory pressure | Tuning dựa vào throughput/latency |
| Dùng Shovel mặc định tự declare queue đích | Có thể tạo classic queue sai type | Predeclare topology, validate |
| Tin Shovel `running` là an toàn dữ liệu | Routing sai hoặc consumer B kẹt | Confirm/return + E2E metrics |
| Coi Federation queue là đồng bộ mirror liên cụm | Queue B có thể trống dù link hoạt động | Hiểu demand-driven transfer |
| Trộn federation exchange với queue federation | Có thể tạo nhiều copies | Kiểm soát topology/ownership |
| Đặt Shovel hai chiều cùng queue | Loop và nhân bản message | Thiết kế hướng/cutover riêng |
| Dùng TTL ngắn hơn WAN outage budget | Message hết hạn trước khi chuyển | Retention capacity planning |
| Không xử lý `mandatory`/unroutable | Source ACK dù B không có queue phù hợp | Verify routing and returns |
| Đưa credentials vào URI Git/log | Lộ secret | Secret injection và scrub definitions |
| Bỏ qua TLS hostname verification | Dễ bị giả mạo broker | AMQPS với CA/hostname verification |
| Xóa/purge queue A khi chuyển đổi chưa đối soát | Mất khả năng retry/reconcile | Drain theo logical IDs |
| Không kiểm tra queue quorum cả hai sites | “cluster còn chạy” nhưng queue không writable | Check membership từng queue |
| Đánh đồng duplicate delivery với duplicate business effect | Báo cáo sai hoặc thiếu dedup | Đo cả attempts và DB side effects |
| Reconnect bão sau outage | Làm B quá tải, flap liên tục | Giới hạn links, prefetch, load và retry |
| Không test fault giữa confirm B và ACK A | Bỏ sót cửa sổ duplicate chính | Test hook / kill có barrier xác định |

## 28. Bài thực hành tổng hợp

**Bối cảnh:** chuyển 5.000 events `orders.created` từ Cluster A tới Cluster B qua Shovel. Mục tiêu: thử `on-confirm`, kiểm chứng duplicate window, tránh double processing và viết báo cáo reconciliation.

### Phần A — Chuẩn bị

1. Provision hai RabbitMQ clusters test riêng (hoặc hai vhost trên cùng broker để học cơ chế, nhưng **không** coi đó là test WAN/failover).
2. Khai báo `it.transfer.source.q` ở A và `it.transfer.destination.q` ở B; ghi rõ queue type, durable/quorum, TTL/DLX.
3. Tạo user/vhost riêng, bật TLS và giới hạn permissions.
4. Viết producer có `messageId=eventId` và publisher confirms ở A.
5. Tạo consumer B lưu `processed_events` unique(eventId) cùng business effect trong transaction.

### Phần B — Shovel happy path

1. Bật `rabbitmq_shovel` và `rabbitmq_shovel_management`.
2. Tạo dynamic Shovel với `ack-mode=on-confirm`, `reconnect-delay=5` và `src-prefetch-count=20`.
3. Publish batch 5.000 logical IDs vào A, lưu tập ID đã confirm.
4. Theo dõi source `ready/unacked`, destination `ready/unacked`, link status và business commit.
5. Chờ bounded deadline; đối soát các ID được B xử lý và DLQ nếu có.

### Phần C — WAN disconnect

1. Tắt liên lạc A↔B trong môi trường lab, giữ broker storage intact.
2. Quan sát Shovel reconnect và source unacked/ready.
3. Trong thời gian lỗi, tiếp tục publish lượng tải nhỏ có kiểm soát.
4. Khôi phục WAN; đo thời gian reconnect và tốc độ drain backlog.
5. Đối soát các logical IDs đã confirm và duplicates.

### Phần D — Cửa sổ duplicate

1. Dùng bridge test-only hoặc fault injection cho phép dừng **sau confirm B, trước ACK A**.
2. Gửi `evt-777`, xác minh B đã confirm bản thứ nhất.
3. Kill bridge/source connection trước source ACK.
4. Khôi phục bridge để A redeliver.
5. Assert **duplicate delivery/republish có thể có**, nhưng DB chỉ một business effect.
6. Không dùng `redelivered` ở B làm khóa dedup.

### Phần E — So sánh ACK modes

1. Trên dataset test riêng, thử `on-publish` hoặc `no-ack`.
2. Inject crash trước destination confirm/acceptance.
3. Quan sát tình huống A đã ACK mà B chưa có message.
4. Ghi rõ đây là **rủi ro mất** trong fault model; không dùng mode này trên pipeline quan trọng mà chưa đánh giá.
5. Quay lại `on-confirm` và xác minh settings qua Management/CLI.

### Phần F — Cutover và báo cáo

1. Di chuyển producer từ A sang B theo plan có freeze/dual-write window minh bạch.
2. Đo source ready/unacked, destination backlog, confirmed IDs, processed IDs, DLQ và duplicate counts.
3. Dừng Shovel chỉ sau reconciliation; không purge A tùy tiện.
4. Viết bảng kết luận safety, availability, data retention, business correctness.
5. Ghi runbook reconnect, credential rotation và alerting.

### Tiêu chí đạt

- Giải thích đúng **ACK A sau confirm B** trong `on-confirm`.
- Chỉ ra được cửa sổ duplicate không thể loại bằng confirm đơn thuần.
- Consumer B dùng ID ổn định và transaction để chỉ commit business effect một lần.
- Tình huống destination unroutable không được đánh dấu chuyển thành công.
- Reconnect có bounded load, monitoring/alerts hoạt động.
- Reconciliation bao phủ ready, unacked, retry/DLQ và business state.
- Không gọi mọi tình huống timeout là “message mất”.
- Không đồng nhất Shovel, exchange federation, queue federation và replication nội cụm.

## 29. Câu hỏi tự kiểm tra

1. Trong transfer liên cụm, source consumer ACK và destination publisher confirm khác nhau thế nào?
2. Tại sao `on-confirm` tốt hơn `on-publish` khi ưu tiên giữ message?
3. Vì sao `on-confirm` vẫn có duplicate?
4. Tại thời điểm B đã confirm nhưng A chưa nhận ACK, nếu Shovel chết thì điều gì xảy ra?
5. `no-ack` có thể làm mất dữ liệu ở điểm nào?
6. Source queue `messages_ready=0` có đủ chứng minh transfer hoàn tất không?
7. Vì sao publisher confirm ACK không tự chứng minh có binding vào queue đúng?
8. Khi B publish attempt timeout, trạng thái đúng là mất hay in-doubt?
9. `reconnect-delay` điều chỉnh gì và điều gì nó **không** giải quyết?
10. Tại sao URI list source/dest không bảo đảm quorum queue còn majority?
11. Khi nào Shovel phù hợp hơn exchange federation?
12. Queue federation có chuyển mọi message ngay cả khi site đích không có consumer demand không?
13. Có thể sử dụng `redelivered` ở B để phát hiện mọi duplicate không?
14. Vai trò của `eventId`, `messageId` và `deliveryTag` trong dedup là gì?
15. Vì sao client Java automatic recovery không đồng nghĩa retry publish an toàn tuyệt đối?
16. Prefetch quá lớn khi WAN chậm có tác động gì đến source `unacked`?
17. Khi chuyển cluster, việc giữ đồng thời dual-publish và Shovel có thể gây điều gì?
18. Vì sao đặt Shovel hai chiều có thể tạo message loop?
19. Idempotency có bảo đảm thứ tự xử lý update v1/v2 của một đơn không?
20. Khi TTL ở A hết trước khi WAN hồi phục, đó là lỗi replication hay retention?
21. Chọn những metric/alert nào để phát hiện Shovel reconnect liên tục?
22. Khi nào cần test bằng hook/barrier thay vì sleep ngẫu nhiên?
23. Làm sao chứng minh B chỉ có một **business effect**, dù hai physical messages tới?
24. Một transfer được gọi là hoàn thành dựa trên tiêu chí reconciliation nào?

## 30. Ghi nhớ

Khi RabbitMQ chuyển message **giữa hai cluster độc lập**, hãy tách **publisher confirm ở đích**, **consumer ACK ở nguồn** và **ACK nghiệp vụ ở consumer đích**. Chọn `Shovel ack-mode=on-confirm` cho luồng cần độ tin cậy: ACK A chỉ sau khi B confirm. Tuy nhiên **confirm B và ACK A không nguyên tử**, nên nếu kết nối chết ở giữa, A có thể redeliver và B nhận duplicate.

`on-publish` và đặc biệt `no-ack` chấp nhận rủi ro mất message. Reconnect giúp phục hồi kết nối nhưng không biết chắc mọi attempt đã được broker commit hay chưa; phải phân loại `IN_DOUBT`, giữ logical event ID ổn định và dùng consumer **idempotent**. Federation cũng sử dụng các kết nối và có semantics khác Shovel: exchange federation có thể phân phối event, queue federation chuyển theo nhu cầu consumer, không phải mirror queue đồng bộ.

Một pipeline liên cụm an toàn trong phạm vi đã định cần **topology đúng, queue persistence/quorum phù hợp, TLS, giới hạn prefetch, monitoring, retry/DLQ, idempotency và ledger đối soát**. Đừng coi một đường TCP mở, một Shovel `running` hoặc queue A `ready=0` là bằng chứng workflow đã xử lý xong. Chỉ kết luận theo tập event IDs, trạng thái message và business SLO thực tế.

## Tài liệu tham khảo chính thức

- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel)
- [RabbitMQ — Configuring Dynamic Shovels](https://www.rabbitmq.com/docs/shovel-dynamic)
- [RabbitMQ — Configuring Static Shovels](https://www.rabbitmq.com/docs/shovel-static)
- [RabbitMQ — Exchange and Queue Federation](https://www.rabbitmq.com/docs/federation)
- [RabbitMQ — Federated Queues](https://www.rabbitmq.com/docs/federated-queues)
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges)
- [RabbitMQ — Distributed RabbitMQ](https://www.rabbitmq.com/docs/distributed)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [RabbitMQ Java Client Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [Spring Boot — AMQP (RabbitMQ)](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
