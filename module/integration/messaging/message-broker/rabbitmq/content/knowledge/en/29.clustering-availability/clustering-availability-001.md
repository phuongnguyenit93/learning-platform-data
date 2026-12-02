# Cluster chia sẻ metadata khác sao chép dữ liệu queue như thế nào

## 1. Mục tiêu của bài học

Bài này thuộc chương **Cụm và tính sẵn sàng** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**: xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ; hiểu exchange, queue, binding, routing; gửi nhận qua Java hoặc Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Một hiểu lầm phổ biến là: **“Đã có ba RabbitMQ nodes trong cùng cluster thì mỗi message tự có ba bản sao.”** Điều này **sai**. Cluster giúp các node chia sẻ **metadata**, như định nghĩa vhost, exchange, queue, binding, policy, users và permissions. **Nội dung message và trạng thái queue** chỉ được sao chép nếu **loại queue/stream được chọn có cơ chế replication riêng**.

Hãy tưởng tượng hệ thống xử lý đơn hàng:

- Ba node: `rabbit@node1`, `rabbit@node2`, `rabbit@node3`.
- Exchange `shop.events` loại `topic`.
- Queue `orders.fast` loại **classic**.
- Queue `orders.critical` loại **quorum** với ba members.
- Stream `orders.audit` có ba replicas để lưu lịch sử sự kiện.

Khi `node2` tắt đột ngột, tất cả queue có tiếp tục phục vụ không? **Không thể trả lời nếu chỉ biết rằng cluster vẫn còn hai node.** Cần xác định **queue nào, leader ở node nào, có bao nhiêu replicas và những replicas nào còn trực tuyến**.

### Sau bài học, bạn có thể

1. Phân biệt chính xác **metadata replication** và **message/queue state replication**.
2. Giải thích ý nghĩa của RabbitMQ **cluster**, **node**, **virtual host**, **queue leader**, **replica/member**, **quorum** và **availability**.
3. Nhận biết **classic queue** không được nhân bản nội dung message trong RabbitMQ 4.x; **quorum queue** và **stream** có cơ chế replica riêng.
4. Mô tả **Khepri** là metadata store dùng Raft từ RabbitMQ 4.3 và vì sao cluster majority khác với queue majority.
5. Phân tích phản ứng khi một node dừng, leader queue hỏng, node bị chia mạng, mất đa số thành viên hoặc kết nối client bị cắt.
6. Khai báo quorum queue qua Java Client hoặc Spring AMQP, quan sát leader/member và kiểm thử failover.
7. Giải thích vì sao **durable**, **persistent message**, **publisher confirm** và **consumer ack** không thay thế cho **replicated queue**.
8. Thiết kế topology, replica placement, client recovery, monitoring và runbook phù hợp với yêu cầu HA và an toàn dữ liệu.

> **Giới hạn:** Ví dụ tập trung vào RabbitMQ 4.3+ (Khepri là metadata store duy nhất). Những cluster chạy 4.2 hoặc cũ hơn có thể còn dùng Mnesia, có semantics partition handling khác. Không sao chép những cấu hình xử lý partition thời Mnesia sang RabbitMQ 4.3+.

## 2. Sơ đồ tổng quát: metadata chia sẻ, message có nơi lưu riêng

```mermaid
flowchart TB
    P["Publisher"] --> A["RabbitMQ node A"]
    C["Consumer"] --> B["RabbitMQ node B"]
    subgraph CL["RabbitMQ cluster 3 nodes"]
        A
        B
        D["RabbitMQ node C"]
        M["Metadata Khepri: vhosts, exchanges, bindings, queue definitions"]
        A <-->|"metadata Raft"| M
        B <-->|"metadata Raft"| M
        D <-->|"metadata Raft"| M
        QC["Classic queue: chỉ một node lưu message data"]
        QQ["Quorum queue: leader + follower + follower"]
        ST["Stream: leader + data replicas"]
        A --> QC
        A <-->|"replicated queue log"| QQ
        B <-->|"replicated queue log"| QQ
        D <-->|"replicated queue log"| QQ
        A <-->|"stream replication"| ST
        B <-->|"stream replication"| ST
        D <-->|"stream replication"| ST
    end
```

Sơ đồ là **mô hình khái niệm**, không đại diện cho cách lưu metadata thành một tiến trình Khepri duy nhất. Trong thực tế, mỗi node tham gia metadata store của cluster. Vị trí leader/replica của từng queue/stream được quyết định riêng, và các node có thể lưu nhiều loại queue khác nhau.

### 2.1. Hai thứ được đồng bộ vì hai lý do khác nhau

| Đối tượng | Cần đồng bộ để làm gì? | Ai quản lý? | Bao nhiêu bản sao? |
| --- | --- | --- | --- |
| **Metadata của cluster** | Mọi node biết vhost, exchange, queue, binding, users, policies và route | Metadata store (Khepri từ 4.3) | Phân phối/replicate trên các cluster nodes |
| **Message trong classic queue** | Duy trì thứ tự/đọc/xử lý tại một queue | Classic queue process và storage trên node chứa queue | **Một bản**, không replica sang node khác trong 4.x |
| **Message và state của quorum queue** | Giữ message, thứ tự, trạng thái xử lý khi một replica hỏng | Nhóm queue members bằng Raft | Theo **membership của queue**, thường 3 khi mặc định và đủ nodes |
| **Stream log/data** | Lưu và đọc lại lịch sử event, replication/retention | Stream leader và replicas | Theo **replication factor**/members của từng stream |
| **Client connection/channel** | Giữ phiên giao tiếp client | Node mà client đang kết nối | Không được replicate như queue data |
| **Delivery chưa ack** | Theo dõi message đang được consumer xử lý | Queue và channel/protocol lifecycle | Không có “bản sao callback đang chạy” ở node khác |

Vì vậy, **replication của metadata** giúp node biết **queue Q tồn tại**, không đồng nghĩa node đó có dữ liệu của **Q** hoặc có thể phục vụ Q khi thành viên đang giữ dữ liệu bị mất.

### 2.2. Tên queue có trên mọi node, nội dung queue không nhất thiết có

Giả sử classic queue `orders.fast` nằm trên node B:

```text
             RabbitMQ cluster /shop
          +-----------------------------+
          | Node A    Node B    Node C  |
          | metadata metadata metadata |
          |                             |
          |           Queue             |
          |        orders.fast          |
          |        [M1, M2, M3]         |
          +-----------------------------+

Publisher --> Node A --> nội bộ định tuyến --> Node B queue
Consumer  --> Node C --> nội bộ truy cập   --> Node B queue
```

Nếu node B mất, A và C vẫn có thể biết rằng `orders.fast` tồn tại trong metadata; **không vì thế mà chúng có bản sao M1–M3 để tự thay B phục vụ**.

Điều này là chìa khóa để giải thích tình huống **“cluster còn sống nhưng queue không sẵn sàng”**.

## 3. Cluster RabbitMQ thực sự cung cấp những gì?

### 3.1. Cluster là tập các broker nodes cùng chia sẻ metadata

Một RabbitMQ node là một Erlang runtime/Broker instance với node name (ví dụ `rabbit@node1`). Khi join cluster, các node trao đổi thông tin thành viên và metadata. Từ góc nhìn AMQP 0-9-1:

- Publisher có thể kết nối node A rồi publish vào exchange được khai báo trong cluster.
- Node A dùng topology để route message tới queue có leader/process ở node B.
- Consumer có thể kết nối node C và nhận message từ queue ở B qua giao tiếp liên node.
- Người dùng quản trị có thể truy vấn definitions/topology qua node bất kỳ còn hoạt động đủ điều kiện.
- **Nhưng** node A/C không tự giữ bản sao của message chỉ vì chúng route traffic đến B.

Đây là **distributed broker**, không phải “ba broker độc lập đồng bộ mọi message với nhau”.

### 3.2. Cluster nodes là peers; leader là theo từng cấu phần

Không có một **cluster-wide message leader** duy nhất phục vụ mọi queue. Cần phân biệt:

- **Khepri metadata leader:** Raft leader phục vụ consensus của metadata store.
- **Quorum queue leader:** leader của **một quorum queue cụ thể**; queue khác có thể có leader khác.
- **Stream leader:** leader/writer của **một stream cụ thể**; stream khác có membership/leader riêng.
- **Classic queue leader:** node lưu bản copy duy nhất của queue đó (không có follower).
- **Client entry node:** node nhận TCP/AMQP connection; không nhất thiết là leader của queue mà client dùng.

Một node có thể vừa phục vụ client connections, vừa là leader cho hàng trăm queues, vừa là follower của nhiều queues khác. Vì thế **cân bằng connection** và **cân bằng queue leaders** là hai bài toán khác nhau.

### 3.3. Peer discovery và network không tự replicate messages

Để hình thành cluster, các node cần hostname/node name phân giải được, Erlang cookie phù hợp, mạng liên node và peer discovery. Các cổng thường gặp gồm:

| Cổng | Vai trò |
| --- | --- |
| `5672` / `5671` | AMQP 0-9-1/1.0 client listener, không TLS/TLS theo cấu hình |
| `4369` | Erlang EPMD giữa các node |
| `25672` | Erlang distribution, cluster/CLI liên node trong cấu hình mặc định |
| `6000–6500` | Stream replication trong cấu hình thông thường |
| `5552` / `5551` | RabbitMQ Stream protocol client, không TLS/TLS theo cấu hình |
| `15672` | Management UI/HTTP API nếu plugin được bật |

Đây là các giá trị thường gặp, có thể thay đổi. Việc mở được cổng `25672` hay chạy thành công `join_cluster` **chỉ đáp ứng điều kiện clustering**, chưa chỉ ra queue nào có replica.

### 3.4. Trạng thái hiện có trên node vẫn phải tách riêng

| Dữ liệu | Có được chia sẻ giống definitions không? |
| --- | --- |
| Users, permissions, vhosts | Có, trong cluster metadata nếu dùng internal backend |
| Exchanges, queues (tên/type/arguments), bindings | Có, trong metadata |
| Policies và runtime parameters | Có, trong metadata theo phạm vi |
| `rabbitmq.conf`, TLS certificates, Erlang cookie | **Không qua definitions replication**; cần provision node |
| Plugins đã enabled trên từng node | **Không tự đồng nhất chỉ nhờ metadata**; phải quản lý deployment |
| TCP connections và AMQP channels | Không; client reconnect khi node lỗi |
| Message data trong classic queue | Không replicate sang peer |
| Message state của quorum/stream | Có replica riêng nếu membership được cấu hình |
| Message ở DLQ classic | Không replicate chỉ vì là DLQ |
| App database/outbox và consumer business state | Không phải dữ liệu RabbitMQ cluster |

## 4. Metadata replication: Khepri, Mnesia và phạm vi đồng thuận

### 4.1. Metadata gồm những gì?

RabbitMQ metadata store giữ dữ liệu về:

- **Virtual hosts** và namespaces.
- **Users, tags, permissions** của internal authentication backend.
- **Exchanges, queue/stream definitions, bindings**, arguments và queue types.
- **Policies**, operator policies.
- **Runtime parameters** và các phần metadata của plugins.
- **Cluster membership** và thông tin cần để nodes phối hợp topology.

Metadata store **không lưu message bodies**, classic queue message store, quorum queue log hoặc stream log như một bản sao nội dung payload.

### 4.2. Sự thay đổi quan trọng theo phiên bản

| RabbitMQ version | Metadata store | Cần lưu ý |
| --- | --- | --- |
| 3.x và một số cluster 4.0/4.1 | Mnesia thường được dùng; Khepri có quá trình đưa vào hệ thống | Partition handling kiểu Mnesia là chủ đề của các release cũ |
| 4.2 | Khepri mặc định cho cluster mới; có thể có cluster được nâng cấp từ Mnesia | Đọc migration guide/feature flags cho release đang dùng |
| **4.3+** | **Khepri là metadata store duy nhất được hỗ trợ** | Dùng Raft consensus; **Mnesia và các cấu hình partition handling cũ đã bị loại bỏ** |

**Không** sao chép cấu hình `cluster_partition_handling = pause_minority`, `autoheal` hoặc `pause_if_all_down` từ runbook Mnesia vào RabbitMQ 4.3+. Quy trình xử lý network partition đã thay đổi theo mô hình Raft.

### 4.3. Khepri đồng thuận metadata bằng Raft

Trong một cluster ba node A, B, C:

```mermaid
flowchart LR
    subgraph KM["Khepri metadata group"]
        A["Node A<br>metadata replica"]
        B["Node B<br>metadata replica"]
        C["Node C<br>metadata replica"]
        A <-->|"Raft"| B
        B <-->|"Raft"| C
        A <-->|"Raft"| C
    end
    U["Declare queue / Add binding / Change user"] --> A
```

Khepri yêu cầu **đa số nodes** để commit các thay đổi metadata hoặc cluster membership. Nếu A chết, B+C còn đa số `2/3`: metadata có thể tiếp tục được cập nhật theo quy tắc Raft, sau election/khôi phục nếu cần. Nếu chỉ còn A, thiếu đa số: **không thể an toàn cam kết những thay đổi metadata mới**.

Tính sẵn sàng của mọi hoạt động client trong trạng thái metadata mất quorum còn phụ thuộc vào luồng truy cập và cache/authentication/topology; **không suy ra** rằng mọi publish đã tồn tại vẫn sẽ hoạt động bình thường khi metadata quorum đã mất.

### 4.4. Metadata majority không phải message majority

Đây là hai cấu phần **Raft độc lập**:

```text
Cluster 5 nodes: A B C D E

Khepri metadata group:
  A B C D E   -> cần ít nhất 3/5 nodes hoạt động.

Quorum queue orders.critical:
  members = A B C   -> cần ít nhất 2/3 queue members.

Giả sử A và B hỏng:
  Metadata group: C D E = 3/5  => vẫn có metadata majority.
  Queue group:    C     = 1/3  => mất queue majority.
=> Cluster metadata có quorum, riêng queue orders.critical không có quorum.
```

Tương tự, thành viên của queue có thể đủ đa số ở một phía network partition nhưng metadata store thiếu đa số nodes toàn cluster; lúc đó không nên tuyên bố cả hệ thống hoàn toàn sẵn sàng.

### 4.5. Replication metadata không thay cho replication payload

Thay đổi `queue.declare` đưa tên/type/arguments vào metadata. Nó **không gửi các message** từ queue có sẵn ở node B sang node A/C. Với classic queue, metadata replica có thể vẫn biết queue tồn tại nhưng leader không thể hoạt động trên node mới không có message store của queue.

**Definitions Export/Import** cũng chỉ lưu metadata/schema. Không dùng file `definitions.json` để khôi phục hàng triệu message cũ, stream segments hoặc trạng thái consumer đang ack.

## 5. Classic queue: chỉ một bản dữ liệu trong RabbitMQ 4.x

### 5.1. “Durable” khác “replicated”

Một classic queue được khai báo:

```java
channel.queueDeclare(
    "orders.fast",
    true,   // durable
    false,  // exclusive
    false,  // autoDelete
    null
);
```

`durable=true` nghĩa là **định nghĩa queue tồn tại qua node restart** theo semantics broker. Nếu publisher gửi message có `deliveryMode=2` (persistent), broker có thể khôi phục message từ disk **trên node lưu dữ liệu đó** sau khi node restart bình thường và disk còn nguyên.

Nhưng:

**Durable classic queue không được replicated sang các node còn lại chỉ vì nằm trong cluster.**

| Tính năng | Classic queue durable, message persistent |
| --- | --- |
| Node chứa queue restart với disk còn nguyên | Có khả năng khôi phục nội dung theo durability semantics |
| Node khác biết queue tồn tại | Có, từ metadata |
| Node khác có bản sao message | **Không** trong RabbitMQ 4.x |
| Leader/node chứa queue hỏng nhưng sẽ quay lại | Queue có thể tạm không sẵn sàng đến khi node phục hồi |
| Node chứa queue mất vĩnh viễn cùng disk | Message còn trong queue đó có nguy cơ mất; cluster peers không có replica để cứu |
| Load balancer trỏ tới node còn sống | **Không giải quyết việc thiếu dữ liệu của classic queue** |
| Classic queue mirroring | Đã bị loại bỏ từ RabbitMQ 4.0; không dùng `ha-mode`/`ha-sync-mode` làm HA |

Lưu ý transient messages, expiry, queue policy và consumer ack có thể ảnh hưởng dữ liệu còn tồn tại sau restart. `durable` không phải cam kết rằng mọi publish chưa confirm đều bền vững.

### 5.2. Minh họa classic queue node failure

```mermaid
sequenceDiagram
    participant P as Publisher (node A)
    participant A as Node A
    participant B as Node B (classic queue)
    participant C as Node C
    P->>A: Publish orders.fast
    A->>B: Route message to queue leader
    B-->>A: Queue operation result
    Note over B: Disk/message store nằm trên B
    Note over B: Node B tắt đột ngột
    P->>A: Publish/consume orders.fast tiếp
    A--xB: Không thể dùng classic queue leader
    Note over A,C: A và C có metadata, không có queue data của B
```

Cách khôi phục phụ thuộc node B và data directory có thể phục hồi hay không. Không giả định “A tự lên leader rồi tiếp tục xử lý như quorum”.

### 5.3. Classic queue phù hợp lúc nào?

Classic queue có thể phù hợp:

- Công việc tạm, tái tạo được hoặc mất một backlog có thể chấp nhận theo SLA.
- Queue cần các tính năng riêng của classic, như một số trường hợp priorities hoặc exclusive/auto-delete.
- Workload tối ưu độ trễ và resource footprint, biết rõ trade-off về failure domain.

Nếu **mất message là vấn đề nghiêm trọng** (đơn hàng, thanh toán, workflow quan trọng), cân nhắc **quorum queue** hoặc stream phù hợp hơn.

## 6. Quorum queue: bản sao dữ liệu và state theo từng queue

### 6.1. Khác biệt cơ bản

Quorum queue là queue durable, replicated dựa trên **Raft**. Mỗi queue có một **nhóm members**: một leader và các followers, đặt trên **những node khác nhau**. Leader nhận thay đổi state (publish, delivery, ack...) và phối hợp replication. Khi leader hỏng, các members còn lại có thể bầu leader mới **nếu vẫn còn đa số members**.

```text
RabbitMQ cluster 3 nodes

            Quorum queue: orders.critical
             ┌───────────────────────┐
Node A        │ LEADER                │   data log [M1,M2,M3]
             ├───────────────────────┤
Node B        │ FOLLOWER              │   replicated log [M1,M2,M3]
             ├───────────────────────┤
Node C        │ FOLLOWER              │   replicated log [M1,M2,M3]
             └───────────────────────┘

Node A lỗi -> B+C còn 2/3 -> election leader -> queue có thể tiếp tục.
Node A và B lỗi -> C còn 1/3 -> không thể cam kết state mới.
```

Không phải lúc nào cả ba bản sao đều có cùng độ tiến triển ở **mọi thời điểm**: follower có thể đang catch-up. Raft dùng majority và commit index để bảo đảm các thay đổi đã được cam kết theo semantics queue.

### 6.2. Công thức quorum

Với `N` thành viên của một queue:

\[
\mathrm{majority}(N) = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

| Số members của queue | Majority cần | Số member failures tối đa vẫn có majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

**Đây là bảng cho một quorum group, không phải số node toàn cluster.** Một cluster năm node nhưng quorum queue chỉ có ba members vẫn cần `2/3` cho queue đó, không cần `3/5` của cả cluster cho replication payload.

Thường chọn **3 hoặc 5 queue members**, vì nhóm có số lượng chẵn không tăng khả năng chịu lỗi so với số lẻ liền trước.

### 6.3. Mặc định có bao nhiêu members?

Khi khai báo một quorum queue trong cluster đủ lớn, RabbitMQ thường mặc định **group size tối đa ba members**. Ví dụ:

- Cluster 3 nodes → quorum queue mới thường có 3 members, mỗi node một member.
- Cluster 5 nodes → quorum queue mới thường chỉ có 3 members; **2 node còn lại không giữ bản sao dữ liệu queue đó**.
- Cluster có 1 node → có thể tạo quorum queue một member, nhưng **không có HA**.
- Group size có thể cấu hình khi khai báo bằng `x-quorum-initial-group-size`; topology và số node đang hoạt động giới hạn placement thực tế.

**Tạo thêm một RabbitMQ node không tự thêm replica cho các quorum queues hiện có.** Replica membership phải được quản lý theo cơ chế broker/version, ví dụ `rabbitmq-queues add_member` hoặc reconciliation nếu được cấu hình.

### 6.4. Publisher confirms và consensus

Với quorum queue, publisher confirms được phát khi message đã được replicate và commit tới **quorum members** theo bảo đảm của queue. Đây là lý do producer quan trọng nên bật **publisher confirms**; chỉ gọi `basicPublish` không ném lỗi không đủ chứng minh an toàn.

**Chuỗi ngữ nghĩa cần phân biệt:**

```text
Publisher gửi basic.publish
     |
Exchange route tới quorum queue
     |
Queue leader append và replicate
     |
Raft majority đồng thuận/commit
     |
Broker gửi publisher confirm
     |
Consumer nhận delivery
     |
DB transaction commit
     |
Consumer basicAck / Spring AUTO ack
```

- **Publisher confirm:** xác nhận ở phía broker; với quorum queue thể hiện cam kết theo majority. Không chứng minh consumer đã xử lý nghiệp vụ.
- **Consumer ack:** xác nhận delivery đã được xử lý; không thay publisher confirm.
- **Manual ack / AUTO ack sau thành công:** cho phép unacked delivery redeliver nếu connection hỏng.
- **Idempotency:** bảo vệ database/side effect khi consumer commit rồi ack bị mất.
- **Returns + mandatory:** vẫn cần nếu exchange có thể không route tới queue nào; confirm `ack=true` không tự chứng minh đã có queue phù hợp.

### 6.5. Khi quorum queue không có đa số

Nếu quorum group ba members chỉ còn một:

- Không thể bầu/cam kết state mới đúng semantics majority.
- Publish/consume liên quan có thể tạm dừng, lỗi hoặc timeout tùy tình huống và phía client.
- **Không** ép minority replica làm leader rồi chấp nhận writes chỉ để đạt `100% availability`; điều đó đánh đổi tính nhất quán.
- Cần phục hồi đủ members, sửa partition hoặc thực hiện quy trình disaster recovery được tài liệu RabbitMQ hướng dẫn.
- Khi restart nodes, followers có thể catch up từ leader mới.

**Raft mang đến an toàn khi có đa số, không mang đến phép màu nếu mất đa số.**

## 7. Streams và super streams: cũng replicate data, nhưng semantics khác queues

RabbitMQ streams lưu **append-only log** với retention và replay bằng offsets thay vì xóa message sau consumer ack theo kiểu work queue. Một stream có **leader** và một nhóm **replicas** trên các nodes khác nhau.

```text
Classic queue:      message được tiêu thụ/ack → không còn trong queue.
Quorum queue:       replicated state machine → ack ảnh hưởng queue state.
RabbitMQ stream:    append-only log → reader giữ offset, data theo retention.
Super stream:       nhiều stream partitions → mỗi partition có replica set riêng.
```

### 7.1. Stream replication có những gì?

- Stream có leader chịu trách nhiệm ghi, replicas nhận data và catch up.
- Cần đa số members để giữ consensus/availability theo cơ chế stream.
- Publisher confirms chỉ phát sau khi dữ liệu được replicate tới quorum stream replicas theo tài liệu RabbitMQ.
- Stream dùng disk và retention; một message thường còn đọc lại được cho tới khi retention loại bỏ, không biến mất vì một consumer đã đọc.
- **Khác biệt về fsync:** Tài liệu RabbitMQ nêu stream không chủ động fsync dữ liệu vào thiết bị lưu trữ trước confirm theo cùng cách quorum queue. Vì vậy **không tuyên bố stream confirm có độ bền disk giống hệt quorum queue confirm** dưới mọi kịch bản crash/power loss.
- Super stream có nhiều partitions; **mỗi partition** có leader và replica group, không phải toàn super stream chỉ có một leader chung.

### 7.2. Bổ sung node không tự bổ sung stream replicas

Tương tự quorum queues, stream membership được quản lý theo từng stream. Các công cụ hỗ trợ gồm:

```bash
# Ví dụ quan sát, không sửa dữ liệu:
rabbitmq-streams stream_status -p /shop orders.audit

# Thao tác thay đổi membership CHỈ trên môi trường có phê duyệt:
# rabbitmq-streams add_replica -p /shop orders.audit rabbit@node4
# rabbitmq-streams delete_replica -p /shop orders.audit rabbit@node1
```

Một stream có thể được khai báo với `x-queue-type=stream` và `x-initial-cluster-size` để chỉ định replication factor lúc ban đầu; không suy từ số nodes trong cluster ra số replicas của stream.

### 7.3. Lưu ý định tuyến đến stream

Với queue AMQP thông thường, client kết nối **node bất kỳ** và broker route nội bộ tới queue leader. RabbitMQ streams là ngoại lệ về locality: **stream client/protocol có yêu cầu kết nối tới node đang host leader/follower của stream** (các thư viện thường có topology discovery). Không thay một load balancer ngẫu nhiên bằng bảo đảm stream-client có thể truy cập mọi stream từ mọi node.

## 8. So sánh toàn diện classic queue, quorum queue và stream

| Thuộc tính | Classic queue (RabbitMQ 4.x) | Quorum queue | Stream |
| --- | --- | --- | --- |
| Metadata được chia sẻ trong cluster | Có | Có | Có |
| Message data được replicate | **Không** | **Có**, Raft per queue | **Có**, stream replicas |
| Leader và followers | 1 leader, không follower | 1 leader + followers | 1 leader/writer + followers |
| Số replicas mới sau `join_cluster` | Không thay | **Không tự tăng** | **Không tự tăng** |
| Tolerate mất queue leader khi còn majority | Không có follower tự takeover | Có, leader election | Có, leader election |
| Đọc lại cùng event nhiều lần | Không còn sau ack | Không còn sau ack | Có, trong retention window |
| Consumer progress | Delivery tags + ack/nack | Delivery tags + ack/nack | Offsets/checkpoints |
| Độ bền khi một node disk mất vĩnh viễn | Không có bản sao queue để phục hồi | Tùy còn quorum members/disk | Tùy replica/retention và commit semantics |
| Phù hợp | Tạm thời, mất backlog có thể chấp nhận | Work queue quan trọng, cần HA/data safety | Audit/replay, event history, high-throughput log |
| Đổi type tại chỗ | **Không** | **Không** | **Không** |
| QoS/feature differences | Classic priority, exclusive... | Delivery limit, quorum-specific DLX/retry... | Stream retention/offsets và protocol khác |

**Lưu ý:** `durable=true` và `deliveryMode=2` hữu ích nhưng không biến classic queue thành replicated. `x-queue-type` là thuộc tính định danh queue khi khai báo; không thể đổi classic ↔ quorum ↔ stream bằng policy/import rồi mong backlog tự chuyển.

## 9. Hai quorum độc lập: phân tích sự cố bằng bảng cụ thể

### 9.1. Cluster ba node, queue ba members

Giả sử metadata Khepri và quorum queue `orders.critical` cùng trải trên A/B/C:

| Tình huống | Metadata majority | Queue majority | Kết quả |
| --- | --- | --- | --- |
| Cả A, B, C hoạt động | 3/3 | 3/3 | Bình thường |
| A ngừng, B và C còn | 2/3 | 2/3 | Có thể tiếp tục sau failover/election, client kết nối A phải reconnect |
| A, B ngừng, C còn | 1/3 | 1/3 | Không đủ quorum cho metadata lẫn queue |
| Network split A / (B,C) | B+C là majority | B+C là majority | Majority side có thể tiếp tục; minority không được commit tùy chức năng |
| Queue đó chỉ có member A | Khepri vẫn có 2/3 nếu A mất | Queue 0/1 | Queue mất availability dù metadata majority còn |

Cần phân biệt **node shutdown** và **mất kết nối client tới node**. Khi client nối A chết, TCP connection A không được copy sang B; Java/Spring cần **tạo connection/channel mới** hoặc automatic recovery trên broker còn chạy.

### 9.2. Cluster năm node, queue ba members

Giả sử A/B/C chứa queue, D/E chỉ là peers của cluster không giữ message queue này.

| Node còn hoạt động | Khepri majority 3/5 | Queue majority 2/3 | Diễn giải |
| --- | --- | --- | --- |
| B,C,D,E | Có | Có | A mất; queue còn B,C |
| C,D,E | Có | **Không** | A+B mất; metadata vẫn hoạt động, queue không có quorum |
| A,B,D | Có | Có | Queue còn A+B, metadata còn 3 nodes |
| A,B (C,D,E mất) | Không | Có | Queue membership có majority nhưng metadata thiếu majority; cluster không thể được coi là hoàn toàn sẵn sàng |
| D,E | Không | Không | Không thể phục vụ queue bằng hai nodes không chứa replicas |

**Bài học:** HA của một queue được tính theo **membership của queue**, không phải chỉ đếm số nodes xanh trên dashboard.

### 9.3. Cụm hai node không phù hợp cho fault tolerance bằng Raft

Metadata Khepri trên hai nodes cần `2/2`. Một node mất → không còn majority để ghi metadata. Một quorum queue hai members cũng cần `2/2`; không chịu được lỗi một member. **Ba nodes** là lựa chọn tối thiểu phổ biến để chịu lỗi một node bằng majority.

Không đặt ba replicas trên cùng một máy vật lý rồi kết luận chịu được mất máy: replicas phải nằm trên các nodes và failure domains phù hợp.

## 10. Từ topology metadata đến đường đi thật của message

### 10.1. Exchange và binding được biết ở toàn cluster

Giả sử vhost `/shop` có topic exchange `shop.events`, hai bindings:

```text
Exchange shop.events
  |
  +-- orders.fast      --> classic queue trên Node A
  |
  +-- orders.critical  --> quorum queue, members A/B/C
```

Với routing key phù hợp, exchange có thể gửi một message đến cả hai queue. Những định nghĩa exchange/binding được chia sẻ trong metadata, nhưng:

- Bản message trong `orders.fast` nằm trên **node chứa classic queue**, không được tự gửi sang mọi node khác.
- Bản message của `orders.critical` được replicate **theo các members của chính quorum queue**.
- Publisher nối tới node C vẫn có thể gửi, do broker chuyển operation đến nơi thích hợp trong cluster.
- Nếu classic queue mất availability, khả năng publish/trả confirms cho event định tuyến tới cả hai queue còn phụ thuộc ngữ nghĩa publish, target queues và phản hồi lỗi: **không nên giả định quorum queue còn khỏe là mọi publish đều thành công như cũ**.

Cần quan sát từng queue đích và kết quả publisher confirm/returns chứ không chỉ nhìn dashboard có bao nhiêu nodes đang chạy.

### 10.2. Một publish có thể route tới nhiều queue với mức an toàn khác nhau

Với exchange fanout:

```text
                  fanout exchange notifications
                         |
                 +-------+-------+
                 |               |
         classic queue     quorum queue
         marketing.mail    billing.audit
         (1 copy)          (3 members)
```

Publisher có thể nhận confirm theo ngữ nghĩa broker cho các queues được route đến, nhưng **độ chịu lỗi lâu dài của mỗi queue vẫn khác nhau**. Đừng nghĩ confirm đã biến classic queue thành replicated.

Nếu cần bảo đảm mỗi sự kiện quan trọng được lưu bền vững ở một nơi có HA, hãy thiết kế **queue type của chính nơi nhận**; không chỉ cấu hình publisher confirms hoặc chọn nhiều client endpoints.

### 10.3. Queue metadata tồn tại nhưng node leader không sẵn sàng

Khi một classic queue leader mất, thao tác queue có thể timeout/bị từ chối dù cluster metadata còn thấy queue. Khi quorum queue mất leader nhưng majority còn, một leader mới có thể được bầu và việc gửi/nhận được phục hồi; trong khoảng election, các delivery/publish có thể tạm dừng hoặc cần client recover.

Điều vận hành cần đo không chỉ là **queue tồn tại**, mà còn:

- Leader của queue có đang online?
- Số members và số in-sync/online của quorum/stream?
- Queue có majority không?
- Publisher confirm latency có tăng không?
- Consumer có đang nhận message và ack không?
- Có message redelivery hoặc outbox backlog tăng không?

## 11. Java Client: khai báo classic và quorum queue đúng mục tiêu

### 11.1. Chuẩn bị

Các ví dụ Java dưới đây giả định:

- Cluster **test riêng** đã có ba RabbitMQ nodes và vhost `/shop`.
- Có user được cấp quyền khai báo queue và binding trong `/shop`.
- AMQP listener bật trên những host giả định `rabbit1`, `rabbit2`, `rabbit3`.
- Java 17+ và thư viện `com.rabbitmq:amqp-client` phù hợp broker.
- Không có queue cùng tên nhưng queue type khác, vì `x-queue-type` là immutable.

**Không chạy các lệnh tạo/xóa queue trên production chỉ để thử nghiệm.**

### 11.2. Tạo classic và quorum với Java Client

```java
package example.cluster;

import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.List;
import java.util.Map;

public class QueueTypeDemo {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setVirtualHost("/shop");
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        // Demo không dùng TLS. Production nên bật TLS, hostname verification
        // và các thông số mạng bảo mật cho từng endpoint.
        List<Address> nodes = List.of(
            new Address("rabbit1", 5672),
            new Address("rabbit2", 5672),
            new Address("rabbit3", 5672)
        );

        try (Connection connection =
                 factory.newConnection(nodes, "cluster-queue-type-demo");
             Channel channel = connection.createChannel()) {

            // Hai queue đều durable, nhưng mức data replication khác nhau.
            channel.queueDeclare(
                "lab.orders.classic", true, false, false, null
            );

            channel.queueDeclare(
                "lab.orders.quorum", true, false, false,
                Map.of(
                    "x-queue-type", "quorum",
                    "x-quorum-initial-group-size", 3
                )
            );

            // Metadata exchanges/bindings được chia sẻ trong cluster.
            channel.exchangeDeclare("lab.orders.exchange", "direct", true);

            channel.queueBind(
                "lab.orders.classic", "lab.orders.exchange", "classic"
            );

            channel.queueBind(
                "lab.orders.quorum", "lab.orders.exchange", "quorum"
            );

            System.out.println("Topology declared; inspect queue members");
        }
    }
}
```

Lưu ý:

1. Mỗi queue có tên riêng để tránh xung đột; **không đổi type của queue hiện hữu bằng redeclare**.
2. `x-quorum-initial-group-size=3` yêu cầu có đủ nodes/điều kiện để có ba members như dự kiến; sau declare phải **đọc quorum status**, không chỉ tin vào cấu hình mong muốn.
3. Tạo quorum queue trong cluster ba node chưa chứng minh được failover đã được thử. Cần dừng một replica có kiểm soát rồi xác minh tiếp tục hoạt động.
4. `ConnectionFactory.newConnection(List<Address>)` cho Java Client lựa chọn endpoint khi tạo connection. Điều đó **không biến classic queue thành replicated**.
5. Nếu client đang nối node bị mất, TCP connection cũ bị cắt. Khi reconnect, vẫn phải khôi phục channel, consumer registration và publisher state theo driver/library hoặc application code.

### 11.3. Publish persistent và đợi confirm

```java
package example.cluster;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;

import java.nio.charset.StandardCharsets;

public class ConfirmedPublishExample {

    public void send(
            Connection connection, String eventId, String json)
            throws Exception {

        try (Channel channel = connection.createChannel()) {
            channel.confirmSelect();

            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .deliveryMode(2) // Persistent message (AMQP 0-9-1)
                    .contentType("application/json")
                    .messageId(eventId)
                    .build();

            channel.basicPublish(
                "lab.orders.exchange",
                "quorum",
                true, // mandatory, dùng returns để phát hiện unroutable
                properties,
                json.getBytes(StandardCharsets.UTF_8)
            );

            // Scoped publisher confirm của channel dùng trong ví dụ.
            channel.waitForConfirmsOrDie(10_000);
            System.out.println("Broker confirmed eventId=" + eventId);
        }
    }
}
```

**Quan trọng:** `waitForConfirmsOrDie` kiểm tra publisher confirms, nhưng nếu `mandatory=true` mà exchange không có binding khớp, broker có thể **return message rồi vẫn ack publish**. Production cần đăng ký `ReturnListener`/correlation tracking và **kiểm tra return**, không coi confirm một mình là bằng chứng message đã vào queue nghiệp vụ.

Nếu connection chết trước confirm, trạng thái có thể **UNKNOWN** (broker đã lưu nhưng confirm mất). Dùng outbox để retry an toàn và idempotency ở consumer. Không cố đọc lại message từ `definitions.json` như cơ chế phục hồi.

### 11.4. Manual ack sau DB commit

```java
// Trích đoạn trong consumer callback, dùng đúng channel nhận delivery.
// long tag = envelope.getDeliveryTag();
try {
    orderService.commitIdempotently(eventId, body);
    channel.basicAck(tag, false);
} catch (PermanentValidationException invalid) {
    // Phải có DLX/DLQ đúng topology để giữ dữ liệu lỗi.
    channel.basicReject(tag, false);
} catch (RuntimeException transientFailure) {
    // Demo: requeue có thể gây hot loop; production cần retry/backoff.
    channel.basicNack(tag, false, true);
}
```

`orderService` và `PermanentValidationException` là thành phần nghiệp vụ minh họa. Mẫu này chỉ nhằm khẳng định: quorum queue replication bảo vệ broker data, còn **ack/idempotency** bảo vệ ranh giới xử lý nghiệp vụ.

Một crash sau DB commit nhưng trước `basicAck` có thể tạo **redelivery hợp lệ**. Không có exactly-once side effect chỉ nhờ quorum queue.

## 12. Spring AMQP: khai báo quorum queue và giới hạn của auto-declare

### 12.1. Spring Boot và `QueueBuilder.quorum()`

```java
package example.cluster;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ClusterTopology {

    @Bean
    DirectExchange orderExchange() {
        return new DirectExchange("lab.orders.exchange", true, false);
    }

    @Bean
    Queue durableClassicQueue() {
        return QueueBuilder
            .durable("lab.orders.classic")
            .build();
    }

    @Bean
    Queue replicatedQuorumQueue() {
        return QueueBuilder
            .durable("lab.orders.quorum")
            .quorum()
            .withArgument("x-quorum-initial-group-size", 3)
            .build();
    }

    @Bean
    Binding quorumBinding(Queue replicatedQuorumQueue,
                          DirectExchange orderExchange) {
        return BindingBuilder
            .bind(replicatedQuorumQueue)
            .to(orderExchange)
            .with("quorum");
    }
}
```

Bean definitions cho RabbitAdmin khai báo **metadata** ở broker. `.quorum()` khiến queue type là quorum, để RabbitMQ tạo **replica group** theo điều kiện lúc khai báo. Spring Boot không tự sao chép message bằng ứng dụng; broker thực hiện replication.

### 12.2. Cấu hình kết nối runtime

```yaml
spring:
  rabbitmq:
    addresses: rabbit1:5672,rabbit2:5672,rabbit3:5672
    virtual-host: /shop
    username: lab-worker
    # password: secret injected qua SPRING_RABBITMQ_PASSWORD

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
```

- `addresses` chỉ là danh sách các AMQP endpoints; **không bảo đảm HA cho mọi queue**.
- `publisher-confirm-type=correlated` giúp track kết quả theo từng `CorrelationData`; `publisher-returns + mandatory` kiểm tra unroutable messages.
- `AcknowledgeMode.AUTO` của Spring AMQP có nghĩa container ack sau listener xử lý thành công (theo cấu hình), không phải broker autoAck.
- Production nên dùng TLS, secret manager và hạn chế quyền runtime. Nếu topology đã provision bởi IaC, có thể tắt Boot auto-AmqpAdmin qua `spring.rabbitmq.dynamic=false` và không tạo Bean RabbitAdmin riêng.
- Đăng ký listener với queue đã sẵn sàng; khi failover leader, listener có thể bị gián đoạn ngắn và cần xử lý redelivery.

### 12.3. Tách quyền topology và runtime

Khi ứng dụng tự tạo queue/binding, identity runtime có thể cần `configure`, `write` và `read` trên resources liên quan. Với hệ thống nghiêm ngặt:

1. Provision vhost/exchange/classic/quorum/stream và bindings bằng CI/IaC identity riêng.
2. Xác nhận quorum queue có members thực tế ở những nodes mong muốn.
3. Chạy runtime publisher chỉ có write exchange và consumer chỉ có read queue.
4. Test failover và quyền trên **từng node entrypoint**.
5. Không cấp `administrator` chỉ để giải quyết lỗi `RabbitAdmin` redeclare queue sai type.

### 12.4. Spring container recovery không phải queue replication

`@RabbitListener`, `SimpleMessageListenerContainer` và `DirectMessageListenerContainer` có cơ chế khôi phục consumer khi kết nối bị gián đoạn. Cơ chế này **khác** việc queue có replicas:

```text
Client recovery:
  - Tái tạo TCP connection/channel/consumer subscription.
  - Không thể cứu classic queue payload nếu node chứa disk mất vĩnh viễn.

Queue replication:
  - Dữ liệu nằm trên nhiều members; leader election nếu có majority.
  - Không thể tự chuyển TCP connection của client đang nối node hỏng.
```

Muốn HA end-to-end cần **cả** broker data replication phù hợp **và** client reconnection/recovery, cộng xác nhận và idempotency.

## 13. Dùng CLI phân biệt trạng thái cluster và replica

Các lệnh dưới đây dành cho **lab hoặc kiểm tra chỉ đọc trên môi trường được cấp quyền**. Một cluster có health tốt trên metadata chưa đủ chứng minh mọi queue khỏe.

### 13.1. Xem cluster nodes

```bash
# Tình trạng cluster và running nodes
rabbitmq-diagnostics cluster_status

# Hoặc:
rabbitmqctl cluster_status

# Kiểm tra một node trước bảo trì có phải là điểm quorum-critical không
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

`check_if_node_is_quorum_critical` cảnh báo nếu việc dừng node có thể khiến **quorum queue/stream** mất majority theo tài liệu. Kết quả kiểm tra này không thay thế kế hoạch giám sát leader, metadata quorum và tải dịch vụ.

### 13.2. Xem từng queue theo vhost

```bash
# Tên, loại queue, độ bền, số Ready/Unacked (không tự chứng minh replication)
rabbitmqctl list_queues -p /shop \
  name type durable messages_ready messages_unacknowledged

# Trạng thái leader, followers/members và replication của một quorum queue
rabbitmq-queues quorum_status --vhost /shop lab.orders.quorum

# Tình trạng stream members/replication
rabbitmq-streams stream_status -p /shop orders.audit
```

**Điểm phân biệt:** `list_queues` có thể hiển thị tên và type khi cluster metadata còn, nhưng `quorum_status`/`stream_status` mới giúp kiểm tra thành viên replica và trạng thái của **đúng đối tượng**. Cũng không dùng `messages_ready=0` để suy “không có message”: có thể message đang `Unacked`.

### 13.3. Thêm node không tự thêm queue member

Trong một cluster đã có thêm node `rabbit@node4`:

```bash
# Thao tác thay đổi membership, KHÔNG chạy production nếu chưa review:
rabbitmq-queues add_member --vhost /shop \
  lab.orders.quorum rabbit@node4

# Đọc lại trạng thái queue sau membership change:
rabbitmq-queues quorum_status --vhost /shop lab.orders.quorum
```

Chỉ được thêm member khi đủ quorum hiện tại và không vi phạm ràng buộc đặt replica. Sau khi thêm, follower mới cần đồng bộ dữ liệu. Nếu mục tiêu chuyển từ ba members sang bốn members thì **không tăng số lỗi node chịu được** (4 cần 3); cân nhắc group size 3/5 phù hợp hơn.

`rabbitmq-queues rebalance quorum` chỉ cân bằng **queue leaders**, **không tự thay đổi danh sách members**. Để chuyển replicas sang node mới, dùng `add_member`/`delete_member`, `grow`/`shrink` hoặc reconciliation theo chính sách vận hành.

### 13.4. Metadata changes cũng cần quorum

Trên RabbitMQ 4.3+, thao tác tạo binding/vhost hoặc thêm node liên quan đến Khepri; phải có metadata majority.

```bash
# Chỉ minh họa trong LAB; không chạy tùy tiện trên cluster có dữ liệu.
# Từ RabbitMQ 4.1+, join_cluster không yêu cầu stop/reset node trước như các guide cũ:
rabbitmqctl join_cluster rabbit@node1

# Sau join, phải kiểm tra cluster status và từng queue membership.
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status --vhost /shop lab.orders.quorum
```

**Không** dùng `reset`/`force_reset`/`forget_cluster_node` như lệnh “thử nhanh” trên cluster production. Chúng có thể xóa/ảnh hưởng state hoặc membership; recovery của Khepri phải theo runbook chính thức đúng release.

## 14. Thử nghiệm failover: kiểm tra điều gì, không chỉ nhìn node xanh

### 14.1. Chuẩn bị phòng lab ba node

Tạo **cluster test hoàn toàn tách khỏi production**, có dữ liệu không nhạy cảm. Yêu cầu:

- Node A/B/C đã join thành một cluster và đều hiển thị Running.
- Mỗi node có disk/data directory riêng, Erlang cookie đồng nhất và network liên node.
- Vhost `/shop`, exchange `lab.orders.exchange`, queue classic `lab.orders.classic` và quorum `lab.orders.quorum`.
- Quorum queue có **đủ ba members** và leader/followers healthy theo `quorum_status`.
- Client có danh sách endpoints, publisher confirms/returns, consumer manual ack hoặc Spring AUTO ack.
- Mỗi message có `eventId` riêng, để kiểm tra số lần xử lý và duplicate.
- Không có consumer thứ hai ngoài ý muốn trong test đo Ready/Unacked.

### 14.2. Lab A — Metadata vẫn tồn tại trên node khác

1. Trên node A, tạo exchange, queue và binding bằng provisioning user.
2. Kết nối node B, chạy `list_queues` hoặc Management API để xác nhận nhìn thấy cùng topology.
3. Kết nối node C và publish vào exchange; consume từ queue theo giao thức.
4. Xác nhận client không cần connect đúng node đang giữ queue leader để thao tác AMQP 0-9-1 với classic/quorum queue.
5. Không kết luận “message đã được replicate” chỉ từ việc tên queue xuất hiện trên node B và C.

**Tiêu chí đạt:** giải thích được sự hiện diện của metadata khác với sự hiện diện của message data.

### 14.3. Lab B — Classic queue và node chứa queue ngừng hoạt động

1. Xác định node chứa `lab.orders.classic` (queue leader).
2. Publish một nhóm message **persistent** và đợi broker confirms (nếu có chính sách test tương ứng).
3. Đảm bảo chưa ack/consume hết message, ghi danh sách event IDs.
4. Tắt **đúng node leader của classic queue** theo runbook lab (không tác động node khác).
5. Kết nối broker qua node còn sống, quan sát queue có thể còn **metadata nhưng không phục vụ được như trước**.
6. Khởi động lại node classic queue với data directory còn nguyên, xác minh message còn theo durability semantics.
7. Ghi rõ **không thử phá hủy disk production**; nếu disk mất vĩnh viễn thì metadata cluster không tạo lại các payload đã mất.

**Tiêu chí đạt:** vẫn thấy queue definition không có nghĩa peer node sở hữu message của classic queue.

### 14.4. Lab C — Quorum queue failover sau khi leader hỏng

1. Đọc `rabbitmq-queues quorum_status` và xác nhận queue có 3 members/healthy.
2. Publish các sự kiện `E-001..E-100` vào quorum queue, chờ publisher confirms; lưu danh sách IDs đã confirmed.
3. Chọn node đang là **leader** của quorum queue để ngừng trong lab, bảo đảm hai followers khác còn online.
4. Quan sát election và thay đổi leader; trong khoảng election, publisher/consumer có thể bị gián đoạn hoặc timeout.
5. Reconnect nếu client entry node bị mất; không giả định TCP socket tự migrate.
6. Consume những message đã được confirm, ack **sau** khi business-side idempotency/DB commit; có thể có redelivery nhưng không mất event IDs đã committed theo guarantees.
7. Khởi động lại node cũ, quan sát follower catch-up.
8. Đối chiếu danh sách `eventIds`, số duplicate deliveries và tính đúng đắn của DB.

**Tiêu chí đạt:** HA được chứng minh bằng **message safety + khả năng tiếp tục xử lý sau election**, không chỉ bằng việc leader có tên mới.

### 14.5. Lab D — Mất majority của một queue

**Chỉ làm trên cluster test.**

1. Với quorum queue 3 members, chủ động ngắt hai members của queue theo kịch bản an toàn của lab.
2. Dùng endpoint còn hoạt động thử publish/consume/declare phù hợp.
3. Ghi nhận queue không thể cam kết state mới do thiếu majority (timeout/unavailable tùy operation và client).
4. Kiểm tra cluster metadata quorum cũng có thể mất khi chính cluster chỉ có 3 nodes.
5. Khôi phục đủ members, đợi leader election/catch-up, đối soát message IDs.
6. Không cưỡng ép một minority replica “thành leader” để tiếp tục nhận writes mà không có hướng dẫn recovery chính thức.

**Tiêu chí đạt:** hiểu quorum là điều kiện an toàn, không phải nút bật HA tuyệt đối.

### 14.6. Lab E — Metadata vẫn có majority, riêng queue mất majority

Trên cluster **5 nodes**, tạo quorum queue **3 members trên A/B/C** (kiểm chứng placement thực tế trước khi test), D/E không chứa queue replicas.

1. Giữ C/D/E online, ngắt A/B trong lab.
2. Khepri có thể còn majority `3/5`.
3. Queue chỉ còn C `1/3` nên **không thể cam kết queue writes**.
4. Thử tạo một metadata object nhỏ trong lab và kiểm tra queue `orders.critical` vẫn unavailable.
5. Khôi phục A/B, xác minh queue tiếp tục sau khi majority phục hồi.

**Tiêu chí đạt:** phân biệt được **metadata quorum độc lập với queue quorum** bằng sự cố cụ thể.

### 14.7. Lab F — Stream replication và offset

1. Tạo stream `orders.audit` với replication factor thích hợp trên cluster test.
2. Publish các event IDs và lưu offset/confirm.
3. Kiểm tra `rabbitmq-streams stream_status`.
4. Dừng leader stream khi vẫn còn đa số members.
5. Kiểm tra election, publisher recovery và reader reconnect/topology discovery.
6. Đọc lại từ offset đã lưu và đối chiếu thứ tự trong stream/partition.
7. Ghi nhận semantics stream retention/offset **khác** consumer ack của classic/quorum queue.

**Tiêu chí đạt:** biết stream replication không đồng nghĩa “work queue ack”, và client routing cho stream khác AMQP queue thông thường.

## 15. Test matrix theo failure domain

| Test | Thay đổi / sự cố | Metadata Khepri | Classic queue | Quorum queue | Stream |
| --- | --- | --- | --- | --- | --- |
| F01 | Một client TCP bị cắt | Không liên quan trực tiếp | Data vẫn ở node queue nếu khỏe | Data ở replica group | Stream data ở replica group |
| F02 | Node chỉ làm client entrypoint hỏng | Cluster có thể còn majority | Queue trên node khác có thể còn | Queue có thể còn nếu majority | Stream còn nếu replica majority |
| F03 | Node chứa classic queue leader hỏng | Cluster metadata có thể còn | **Queue unavailable** đến khi node phục hồi | Queue khác có thể tiếp tục | Stream khác tùy membership |
| F04 | Một quorum queue leader hỏng trong nhóm 3 | Có thể còn majority | Không liên quan | **Election với 2/3** | Không liên quan nếu stream khác |
| F05 | Mất 2/3 quorum members | Phụ thuộc cluster size | Không liên quan | **Không có majority** | Không liên quan |
| F06 | Cluster 5 nodes còn 3 nhưng queue còn 1/3 | Metadata majority có thể còn | Tùy node chứa classic data | **Queue unavailable** | Tùy stream group |
| F07 | Thêm node thứ tư | Metadata membership có thể cập nhật | Không tự thêm classic copy | **Không tự thêm member** | **Không tự thêm replica** |
| F08 | Rolling restart từng node | Raft metadata cần majority | Queue leader có downtime khi restart | Có thể phục hồi/elect | Có thể phục hồi/elect |
| F09 | Consumer commit DB rồi disconnect trước ack | Metadata không giải quyết | Có thể redelivery | Có thể redelivery | Stream reader có thể replay theo offset |
| F10 | Publisher mất connection trước confirm | Metadata không quyết định thành công publish | Outcome UNKNOWN | Outcome UNKNOWN | Outcome UNKNOWN |
| F11 | Export rồi import definitions vào cluster mới | Schema/topology được tái tạo | **Không khôi phục message** | **Không khôi phục queue log** | **Không khôi phục stream segments** |
| F12 | Network partition chia 1/2 trong cluster 3 | Majority side có quorum | Classic queue phụ thuộc node chứa data | Majority replica side có thể tiếp tục | Majority replica side có thể tiếp tục |
| F13 | Disk của node classic queue mất vĩnh viễn | Metadata không chứa message body | **Không có queue replica cứu data** | Tùy members/quorum còn lại | Tùy replicas còn lại |
| F14 | Cluster báo healthy, một queue chỉ 1 member | Metadata healthy | Single-copy classic bình thường | **Không có HA thực sự** nếu quorum member=1 | Một replica không HA |
| F15 | Rebalance leader giữa các nodes | Metadata cập nhật state | Không tự thêm copy | Chỉ leader placement đổi | Leader placement theo stream tools |

**Không khẳng định “pass/fail” giống nhau cho mọi operation**. Publish, consume, declare, authentication và status API có thể có hành vi khác nhau khi partition hoặc recovery diễn ra.

## 16. Vận hành: HA cần placement theo failure domains

### 16.1. Ba nodes trên cùng một host không phải chịu được host failure

Giả sử A/B/C đều chạy trên một physical host và dùng cùng ổ disk hoặc power supply. RabbitMQ thấy ba nodes, quorum queue thấy ba members, nhưng **một lỗi host** có thể làm hỏng cả ba cùng lúc.

Để có fault tolerance thực tế:

- Đặt replicas trên hosts/VMs có failure domain khác nhau.
- Phân tán qua các Availability Zones nếu mạng latency/ổn định cho phép và chính sách nền tảng đáp ứng.
- Không đặt tất cả replica data directories trên cùng một shared storage failure point.
- Tránh network connectivity liên node quá chậm khiến Raft election/consensus thường xuyên timeout.
- Đo độ trễ fsync/storage/network để ước lượng publisher confirms p95/p99.
- Có kế hoạch cho AZ failure, node replacement và anti-affinity khi dùng Kubernetes.

### 16.2. Replica placement không luôn tự hiểu AZ

Trong nhiều phiên bản RabbitMQ, mặc định chọn replica nodes **không nhận biết** topology của infrastructure. RabbitMQ 4.4 đưa vào cơ chế **AZ-aware member placement** cho quorum queues dựa trên node tags và cấu hình phù hợp. Nếu không cấu hình tính năng được hỗ trợ, **đừng giả định** broker sẽ tự đặt mỗi member ở một AZ.

Bài học này không thay thế hướng dẫn phiên bản về `member-placement-tag`; cần kiểm tra thực tế với `quorum_status`, node tags và Kubernetes scheduler/affinity.

### 16.3. Leader balancing khác replica balancing

| Thao tác | Nó thay đổi gì? | Không nên hiểu là |
| --- | --- | --- |
| `rabbitmq-queues rebalance quorum` | Cân bằng leader locations giữa các members hiện có | Tự thêm members hoặc sao lưu message lên nodes mới |
| `rabbitmq-queues add_member` | Thêm replica vào queue cụ thể | Chỉ đổi tên leader |
| `rabbitmq-queues delete_member` | Gỡ replica đã chọn theo điều kiện quorum | Xóa node khỏi cluster ngay |
| `rabbitmq-queues grow/shrink` | Quản lý members cho một tập queues | Thêm nodes mới vào cluster |
| `rabbitmqctl join_cluster` | Cho node tham gia cluster metadata | Sao chép tất cả queue data sang node mới |
| `rabbitmq-streams add_replica` | Thêm member cho một stream | Thêm tất cả streams/superstreams trên cluster |
| `rabbitmqctl forget_cluster_node` | Loại bỏ node khỏi cluster metadata/membership theo quy trình | Lệnh “sửa nhanh” vô hại |

Mọi thay đổi membership cần lên kế hoạch giữ quorum trong quá trình chuyển, backup phù hợp và theo dõi in-sync status.

## 17. Quan sát cluster và queue data replication

### 17.1. Metric quan trọng

| Metric / nguồn | Mục đích | Tín hiệu bất thường |
| --- | --- | --- |
| Cluster running/known nodes | Theo dõi peer membership | Node expected không trong running nodes |
| Khepri metadata quorum/leader health | Bảo vệ khả năng cập nhật metadata | Update/declare timeout, majority thiếu |
| Quorum queue online member count | Kiểm tra thành viên thực sự online | Online < majority |
| Queue/stream leader state | Biết leader có sẵn sàng không | Leader election kéo dài, queue unavailable |
| In-sync replica lag / catch-up status | Bảo vệ message availability | Follower không bắt kịp, replica bị lag |
| Publisher confirm latency, nack, timeout | Chất lượng publish end-to-end | Confirm time tăng, UNKNOWN outcomes |
| Consumer unacked/redelivery rate | Đo tác động node crash/ack thất lạc | Redeliver tăng đột biến sau failover |
| Ready/Unacked/DLQ depth | Backlog và xử lý lỗi | Queue tồn đọng dù cluster nodes healthy |
| Disk space/memory alarms | Broker resource safety | Publishers bị backpressure/block |
| Connection/channel reconnects | Client resilience | Reconnect liên tục, sai endpoint |
| Placement per node/AZ | Tránh single failure domain | Cả ba members trong một AZ |

Không dùng **chỉ một số “cluster nodes up = 3”** làm SLO availability. Cần biết **queue nào đang có leader/majority**, bởi chính queue là đối tượng phục vụ business workload.

### 17.2. Log minh họa

```text
cluster.member.down node=rabbit@node1
queue.leader.changed queue=orders.critical old=node1 new=node2
queue.replica.state queue=orders.critical members=3 online=2
publisher.confirm eventId=E-150 ack=true elapsedMs=42
consumer.redelivered eventId=E-140 redelivered=true
consumer.idempotency_skipped eventId=E-140
cluster.member.up node=rabbit@node1
queue.replica.caught_up queue=orders.critical node=node1
```

Đây là **log ứng dụng/vận hành minh họa**, không phải nguyên văn output của RabbitMQ. Không in password, Erlang cookie, message bodies nhạy cảm hoặc dữ liệu PII trong log.

### 17.3. Health checks cần nhiều tầng

- **Liveness**: broker process có chạy hay không?
- **Readiness**: node có đủ điều kiện phục vụ **loại client traffic** được route đến?
- **Cluster membership**: peers kỳ vọng có đang online?
- **Queue/stream health**: leaders/members đang có majority?
- **Application end-to-end**: publish có confirm, consume có ack và nghiệp vụ đã commit?

Một node có thể pass liveness nhưng một quorum queue vẫn thiếu majority. Một queue có majority nhưng application producer đang dùng hostname chết cũng không phục vụ được user.

## 18. Dừng node, rolling upgrade và disaster recovery

### 18.1. Trước khi bảo trì một node

1. Xác định RabbitMQ version, Khepri/Mnesia metadata backend và quorum/stream memberships.
2. Kiểm tra `rabbitmq-diagnostics cluster_status` và `check_if_node_is_quorum_critical`.
3. Kiểm tra mọi quorum queues/streams có replicas đủ majority và không đang catch-up quá chậm.
4. Cân nhắc **classic queues** có leader trên node định dừng: queue đó có thể bị downtime ngay cả khi cluster còn đủ peers.
5. Đảm bảo ứng dụng có nhiều endpoints/recovery và không chỉ kết nối đúng node định bảo trì.
6. Bật/kiểm tra publisher confirms, mandatory returns, ack, idempotency và outbox.
7. Phân chia ngân sách thời gian dừng, xác định impact với consumer in-flight.
8. Bảo đảm có rollback/data safety plan, không reset node trong quá trình bình thường.

### 18.2. Sau khi node khởi động lại

- Xác minh node rejoin metadata cluster đúng, không vô tình tạo cluster độc lập.
- Quan sát queues/streams còn leader và majority.
- Đợi followers catch-up trước khi bảo trì node tiếp theo.
- Đối soát publisher UNKNOWN events và outbox.
- Quan sát consumer redelivery/duplicate effects.
- Theo dõi queue readiness, DLQ, disk alarms, memory alarms.
- Chỉ công bố khôi phục xong khi bài test publish/consume nghiệp vụ đã pass.

### 18.3. Không lạm dụng reset/force boot để chữa thiếu quorum

RabbitMQ 4.3+ dùng Khepri, có quy trình recovery riêng. Những thao tác `force_boot`/`force_reset` trong tài liệu Mnesia đời cũ **không áp dụng** hoặc không được hỗ trợ như trước. Không thay thế sự mất đa số bằng cách ép minority nhận writes mà không hiểu nguy cơ an toàn dữ liệu.

Nếu cluster mất nhiều nodes và không thể tạo majority:

- Dùng **runbook Khepri metadata recovery** chính thức đúng release.
- Bảo tồn data directories và bằng chứng hệ thống.
- Xác định node nào thật sự còn message logs/quorum members.
- Không tạo lại queue trùng tên rồi coi đó là khôi phục backlog.
- Ưu tiên phục hồi nodes gốc và members có dữ liệu, nếu an toàn và khả thi.
- Nếu phải tái xây, dùng outbox/DR/backups phù hợp và đối soát message IDs.

### 18.4. Cluster replication vẫn không phải backup

Replication bảo vệ một số **lỗi node hoặc disk** trong phạm vi majority còn hoạt động. Nó không tự cứu:

- Xóa nhầm queue hoặc purge trên toàn cluster.
- TTL/retention policy xóa message theo thiết kế.
- Event nghiệp vụ sai đã được publish hợp lệ.
- Một tài khoản admin có quyền xóa resources.
- Toàn bộ cluster/AZ bị phá hủy cùng lúc.
- Producer publish sai exchange/routing hoặc consumer ack quá sớm.
- Mất application database/outbox nằm ngoài RabbitMQ.

Để làm disaster recovery cần quản lý definitions, node data/stream log theo khả năng backup được hỗ trợ, snapshots/DR plan, outbox/inbox, data consistency và kiểm thử khôi phục toàn bộ pipeline. **Không** xem definitions export như backup của message payload.

## 19. Các ngộ nhận cần bỏ

| Phát biểu sai | Sự thật |
| --- | --- |
| “Có 3 RabbitMQ nodes nên mọi queue đều có 3 bản sao” | Metadata được replicate; chỉ quorum/stream có cơ chế data replicas riêng |
| “Cluster còn 2/3 node thì mọi queue đều healthy” | Classic leader có thể nằm trên node chết; quorum queue có membership riêng |
| “Durable queue nghĩa là high availability” | Durable bảo vệ khởi động lại trên storage của node, không tạo bản sao khác |
| “Persistent message luôn không mất kể cả disk/node bị phá hủy” | Classic queue single-copy không có replica; durability không chống mất disk |
| “Publisher confirm nghĩa consumer đã xử lý” | Confirm do broker phát; consumer ack/DB commit là giai đoạn riêng |
| “Quorum queue không thể giao trùng message” | Ack thất lạc hoặc retry có thể gây redelivery; cần idempotent consumer |
| “Khepri đã replicate metadata thì quorum queue không cần Raft nữa” | Metadata Raft và quorum queue Raft là hai consensus groups khác nhau |
| “Queue type chọn bằng policy bất cứ lúc nào cũng được” | Type là thuộc tính khi khai báo, không thể đổi tại chỗ bằng policy |
| “Thêm node mới sẽ sao chép hết queue data sang nó” | Replica membership phải được quản lý riêng |
| “Rebalance quorum tự tạo follower trên node mới” | Rebalance chỉ chuyển vai trò leader giữa members đã có |
| “Mất một leader thì client TCP tự chuyển node” | Client phải reconnect/recover; broker chỉ xử lý leader election của queue |
| “Stream reader dùng consumer ack giống quorum queue” | Streams dùng offsets/retention, không xóa ngay khi read |
| “Stream confirms có fsync guarantee y hệt quorum” | Độ bền disk/flush semantics khác nhau |
| “Cluster 2 node có thể chịu 1 node hỏng khi dùng Raft” | Majority của 2 là 2, không chịu được một member failure |
| “Ba replicas trong một VM là HA” | Một lỗi host có thể làm mất cả ba replicas |
| “Mnesia pause_minority dùng được trên RabbitMQ 4.3+” | Mnesia/partition handling strategies cũ đã bị loại bỏ |
| “Quorum queues thay thế luôn backup” | Replication không phục hồi mọi sự cố logic hoặc mất toàn cluster |
| “Monitor thấy queue name là đã có message data trên node đó” | Metadata visibility khác với location/replication của message payload |

## 20. Bài tập đánh giá kiến trúc

### 20.1. Case study — Đơn hàng tài chính

Một ứng dụng nhận payment events, cần:

- Không mất event đã được broker xác nhận khi một node hỏng.
- Consumer có thể được giao lại nhưng side effect DB không được trùng.
- Có thể bảo trì từng node mà không dừng xử lý mọi payment messages.
- Có DLQ và khả năng xác định event thất bại.

**Thiết kế đề xuất để phân tích:** Cluster ít nhất ba nodes ở failure domains độc lập, payment work queue loại quorum với đủ members, publisher confirms/returns, manual/Spring AUTO acknowledgements sau DB commit, transactional outbox, inbox/idempotency và DLX/DLQ được cấu hình phù hợp.

Nhiệm vụ của người học:

1. Giải thích vì sao dùng classic durable queue trong cluster ba node **chưa đáp ứng** mục tiêu mất một node.
2. Chứng minh quorum queue có `2/3` available trước/sau khi tắt một node.
3. Thử kill consumer sau DB commit trước ack và xác nhận payment không được áp dụng hai lần.
4. Kiểm tra DLQ cũng có queue type/replication policy phù hợp với độ quan trọng của dữ liệu lỗi.
5. Trình bày hậu quả nếu 2/3 quorum members cùng nằm trên một AZ bị mất.

### 20.2. Case study — Audit streaming

Ứng dụng cần giữ sự kiện audit để nhiều consumer replay sau vài ngày, với throughput lớn. So sánh:

- Một classic queue: không có replication trên 4.x, event bị xóa theo ack.
- Một quorum queue: replicated nhưng dùng như work queue, không phải append-only log cho nhiều nhóm đọc lại tùy ý.
- Một stream/super stream: retention, replay theo offsets, replica sets cho mỗi stream/partition; cân nhắc latency, fsync semantics và storage/retention plan.

Nhiệm vụ: viết bảng yêu cầu về replay window, số consumer groups, replication factor, disk budget, AZ placement và backup/DR rồi chọn queue type phù hợp.

### 20.3. Bài kiểm tra tính toán

1. Một quorum queue có 3 members: A/B/C. A chết. Còn mấy members cần để queue tiếp tục? **2/3; B và C đủ**.
2. Cluster có 5 nodes A/B/C/D/E, queue có members A/B/C. A+B chết. Khepri còn đa số không? **Có thể có 3/5 (C,D,E)**. Queue còn đa số không? **Không, còn 1/3**.
3. Quorum queue có 5 members, cần tối thiểu bao nhiêu để commit? **3**.
4. Cluster hai nodes dùng Khepri, ngừng một node. Có thể cập nhật metadata an toàn theo majority không? **Không, chỉ còn 1/2**.
5. Thêm node D vào cluster 3 nodes có tự tạo replica queue ở D không? **Không**.
6. `durable=true` trên classic queue tạo mấy bản dữ liệu? **Một bản dữ liệu queue ở node leader** trong 4.x.
7. Hai stream partitions, mỗi partition có ba replicas. Có bao nhiêu independent stream leaders? **Mỗi partition có leader riêng**, tổng hai leaders phân biệt theo partition (không nhất thiết trên hai nodes khác nhau).

## 21. Câu hỏi tự kiểm tra

1. **Điểm khác nhau cốt lõi giữa metadata replication và queue data replication?** Metadata mô tả topology/auth; data replication nhân bản message/state của queue/stream.
2. **Trong RabbitMQ 4.3+, metadata store nào được hỗ trợ?** Khepri.
3. **Metadata store Khepri có chứa message bodies không?** Không.
4. **Classic queue trong RabbitMQ 4.x có bao nhiêu dữ liệu replicas?** Một; classic queue mirroring đã bị loại bỏ.
5. **Một queue `durable=true` có bảo đảm chống mất node không?** Không; durable và replicated là hai trục khác nhau.
6. **Quorum queue với 3 members chịu được mấy member failures?** Một member.
7. **Có phải tất cả quorum queues dùng cùng một leader?** Không, mỗi queue có leader và membership riêng.
8. **Một node join cluster có tự giữ bản sao của mọi quorum/stream không?** Không.
9. **Khepri 5 nodes còn đa số nhưng queue 3 members mất 2, queue còn phục vụ được không?** Không, queue thiếu majority.
10. **Publisher confirm giúp gì với quorum queue?** Cho publisher biết broker đã cam kết message theo quorum replication semantics.
11. **Consumer ack có bảo đảm DB transaction và queue ack nguyên tử không?** Không.
12. **Tại sao consumer có thể thấy duplicate sau failover?** Ack hoặc confirm có thể thất lạc; redelivery/retry là hợp lệ.
13. **Streams khác quorum work queues ở consumer progress?** Stream reader dùng offsets/retention thay vì loại bỏ message khi ack delivery.
14. **Có nên dùng `pause_minority` trên RabbitMQ 4.3+?** Không, thuộc Mnesia/partition handling đời cũ.
15. **`rabbitmq-queues rebalance quorum` có chuyển replicas sang node mới không?** Không, chỉ rebalance leaders.
16. **Ba nodes cùng một host có đủ chống lỗi host không?** Không.
17. **Cần monitor thông tin nào ngoài cluster_status?** Queue/stream leaders, members, majority, replica lag, confirms, redeliveries và backlog.
18. **Tại sao client nối node A chết dù quorum queue vẫn phục vụ được qua B/C?** TCP connection không được replicated; client phải reconnect.
19. **Definitions export có chứa quorum log hoặc stream segments không?** Không.
20. **Khi node leader classic queue mất vĩnh viễn cùng disk, peers có copy message không?** Không.
21. **Một quorum queue membership 2 có chịu một node failure không?** Không, majority của 2 là 2.
22. **Khi dùng quorum/stream có còn cần outbox và idempotency không?** Có, broker replication không bao trùm commit DB/consumer side effects.

## 22. Checklist trước khi đưa cluster vào production

- [ ] Biết broker release; RabbitMQ 4.3+ dùng Khepri, không dùng cấu hình partition handling Mnesia cũ.
- [ ] Phân biệt metadata topology với actual message data trên từng loại queue.
- [ ] Kiểm kê tất cả classic, quorum và stream queues, vhost, owners, SLAs.
- [ ] Queue quan trọng cần HA được khai báo đúng loại/quorum membership thay vì chỉ durable.
- [ ] Replica groups có 3/5 members khi yêu cầu chịu lỗi tương ứng; kiểm tra members thực tế.
- [ ] Replicas phân tán trên hosts/AZ/failure domains phù hợp, không cùng disk/host.
- [ ] Không giả định thêm node sẽ tự thêm replicas; có runbook member reconciliation.
- [ ] Leader placement/balancing được giám sát riêng với replica placement.
- [ ] Cluster inter-node DNS, Erlang cookie, TLS, network ports và storage hoạt động đáng tin.
- [ ] Có alerts Khepri quorum loss, quorum queue/stream majority loss và disk alarms.
- [ ] Java/Spring clients có nhiều endpoints, retry/reconnect, timeout và quan sát recovery.
- [ ] Publisher confirms và mandatory returns giúp phân biệt publish/route; có outbox xử lý UNKNOWN.
- [ ] Consumer ack sau transaction; có idempotency khi redelivery.
- [ ] Quorum/stream membership và status được kiểm tra trước rolling node maintenance.
- [ ] DLQ của dữ liệu quan trọng cũng được chọn queue type/replication phù hợp.
- [ ] Đã test mất một node, mất leader, mất majority, restart, follower catch-up.
- [ ] Không dùng force/reset/forget node tùy tiện để sửa partition.
- [ ] Có kế hoạch backup/DR độc lập với replication và definitions export.
- [ ] Có báo cáo end-to-end: message IDs, confirmations, consumer ack, DB state và duplicate count.

## 23. Tóm tắt

**RabbitMQ cluster không đồng nghĩa với mọi message được nhân bản lên tất cả nodes.** Cluster chia sẻ **metadata** (vhosts, exchanges, queue definitions, bindings, users và policies) nhờ metadata store; trong RabbitMQ 4.3+ đó là **Khepri dựa trên Raft**.

**Dữ liệu queue là câu chuyện riêng:**

- **Classic queue (4.x):** một bản dữ liệu ở node chứa queue; durable chỉ hỗ trợ phục hồi từ storage của chính node ấy, không tạo replica.
- **Quorum queue:** leader và followers cùng duy trì replicated queue state bằng Raft, đòi majority của **những members của queue**.
- **Stream/super stream:** log dữ liệu có replicas/retention/offset riêng; mỗi stream hoặc partition có membership/leader và cơ chế xác nhận khác queue work model.

Muốn hệ thống sẵn sàng và tin cậy cần tính **hai quorum độc lập** (metadata vs queue), hiểu **node entrypoint vs queue leader**, xác minh **replica placement thực tế**, dùng **publisher confirms, consumer acknowledgements, outbox, idempotency** và kiểm thử failover. Đừng dùng số nodes đang xanh hoặc file definitions làm bằng chứng đã có message replication.

## Tài liệu tham khảo

- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): phạm vi cluster, leader placement, clients và sự khác nhau giữa metadata và data.
- [RabbitMQ — Metadata Store](https://www.rabbitmq.com/docs/metadata-store): những gì Khepri lưu và không lưu, Raft metadata.
- [RabbitMQ — Clustering and Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering): thành viên metadata, majority, restart và cluster formation.
- [RabbitMQ — Khepri Everyday Operations](https://www.rabbitmq.com/docs/metadata-store/everyday-operations): yêu cầu quorum khi sửa metadata và giới hạn trong runtime.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): Khepri 4.3+, majority và công cụ nhận biết partition.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic không replicate, durability/storage.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft replication, publisher confirms, members, leader failover.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): stream leaders, replicas, data retention, stream client routing.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, leader routing, durability và visibility.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): cluster queue content replication, confirms, acknowledgements và recovery.
- [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status`, `add_member`, `rebalance`, members.
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup): definitions vs message data và nguyên tắc phục hồi.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `QueueBuilder.quorum()`, container recovery, publisher confirms và RabbitAdmin.
- [Spring Boot — RabbitMQ Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): RabbitMQ addresses, credentials, confirms/returns, listener config.



