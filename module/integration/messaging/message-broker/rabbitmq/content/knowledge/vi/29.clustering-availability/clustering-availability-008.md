# Network partition và đánh đổi giữa nhất quán, khả dụng

## Mục tiêu học tập

Một RabbitMQ cluster có nhiều node không đương nhiên xử lý mọi yêu cầu liên tục khi mạng giữa các node bị gián đoạn. **Network partition** xảy ra khi những node còn đang chạy nhưng không liên lạc được với một số node khác. Trường hợp này đặc biệt nguy hiểm vì từng phía có thể vẫn tiếp nhận kết nối AMQP từ publisher/consumer, trong khi không còn đủ thành viên để xác nhận trạng thái phân tán.

Bài thuộc chương **Cụm và tính sẵn sàng** của module RabbitMQ, tiếp nối kiến thức exchange, queue, binding, routing, publisher confirms, consumer acknowledgements và quorum queues. Sau bài này, bạn có thể:

1. Phân biệt lỗi mạng giữa **các broker node**, lỗi kết nối **client → broker**, node chết và cả cluster ngừng hoạt động.
2. Giải thích đánh đổi giữa **tính nhất quán (consistency)** và **khả dụng (availability)** trong một partition theo mô hình CAP.
3. Tính **đa số (quorum/majority)** cho Raft, phân biệt quorum của **metadata Khepri** với quorum của **từng quorum queue/stream**.
4. Dự đoán hành vi khi leader hoặc follower bị cô lập: leader election, publish, confirms, consumer delivery và redelivery.
5. Nhận biết thay đổi quan trọng từ **RabbitMQ 4.3+: Khepri bắt buộc, các chế độ xử lý partition thời Mnesia đã bị loại bỏ**.
6. Thiết kế producer/consumer có reconnect, deadline, outbox, publisher confirms và idempotency.
7. Phát hiện, giám sát, thử nghiệm phân vùng mạng bằng cụm lab ít nhất 3 node và phục hồi an toàn.
8. Lựa chọn topology, replica placement, failure-domain và SLO phù hợp thay vì đánh đổi độ an toàn dữ liệu một cách vô thức.

> **Phạm vi:** RabbitMQ cluster AMQP 0-9-1 với quorum queues và các thành phần Raft; các ghi chú cho classic queues/Streams được nêu để so sánh. Cơ chế và lệnh quản trị phụ thuộc **phiên bản RabbitMQ**. Bài phân biệt rõ RabbitMQ **4.3 trở lên** với những cụm **Mnesia ở 4.2 trở xuống**, không áp hướng dẫn recovery legacy vào Khepri.

## 1. Network partition là gì?

Giả sử cụm có 3 broker:

```text
          Trước sự cố:
       rabbit@node-a
           /   \
          /     \
 rabbit@node-b -- rabbit@node-c

          Sau sự cố:
 rabbit@node-a       rabbit@node-b -- rabbit@node-c
   (1 node)                   (2 node)
      |                           |
 publisher A                publisher B
   vẫn TCP được              vẫn TCP được
      X ------ inter-node link ------ X
```

Ở trạng thái sau sự cố, **node-a không giao tiếp được với node-b/node-c**. Các ứng dụng kết nối trực tiếp tới node-a vẫn có thể mở TCP socket và đôi khi nhìn thấy process RabbitMQ đang chạy. Nhưng nếu node-a không có **đa số thành viên Raft** cho thành phần cần truy cập, thao tác phụ thuộc đồng thuận không thể hoàn tất trên node-a.

Điều này khác hoàn toàn với một consumer mất mạng tới broker nhưng **các broker vẫn liên lạc bình thường**.

| Tình huống | Đường liên lạc bị hỏng | Hậu quả chính | Cách kiểm tra |
| --- | --- | --- | --- |
| Client mất TCP | Ứng dụng ↔ broker | Client timeout/reconnect, có thể mất confirm hoặc ACK | App logs, connection metrics, client heartbeat |
| Broker network partition | Broker A ↔ broker B/C | Raft leader election, mất quorum ở một số phân nhóm | `cluster_status` từ nhiều node, Raft logs và queue members |
| Broker process chết | Một node ngừng chạy | Phần còn lại có thể giữ majority | Node readiness, cluster_status, queue quorum |
| Broker bị suspend / VM pause | Node tạm không tham gia liên lạc | Có thể được phát hiện như một partition | Host/hypervisor events, Raft election logs |
| Toàn bộ cluster mất điện | Mọi node ngừng hoạt động | Không phục vụ giao dịch đến khi đủ node khởi động | Recovery runbook, disk/metadata health |
| Kết nối một chiều/chậm nhiều | Liên lạc không đối xứng hoặc quá trễ | Timeouts, false suspicion, election churn | TCP/network telemetry, packet loss, latency |

Một client có thể kết nối tới **node không chứa leader của queue**; broker sẽ chuyển tiếp các thao tác đến leader nếu đường liên lạc và Raft state cho phép. Vì thế việc `isOpen()` của AMQP connection trả `true` **không bảo đảm** một queue cụ thể đang sẵn sàng.

## 2. Đánh đổi CAP: không thể duy trì mọi thao tác khả dụng ở cả hai phía

CAP phát biểu rằng khi tồn tại một **network partition** thực sự, hệ thống phân tán không thể đồng thời bảo đảm:

- **Consistency (C):** các thao tác được quan sát theo một lịch sử nhất quán (trong ngữ cảnh Raft/Khepri/quorum queue, các cập nhật cần đồng thuận để giữ một lịch sử được chấp nhận).
- **Availability (A):** mọi yêu cầu phù hợp nhận được phản hồi thành công cuối cùng từ một node còn sống, kể cả node ở phía bị cô lập.
- **Partition tolerance (P):** hệ thống phải đối diện tình trạng node không liên lạc được với nhau.

Trong thực tế, không thể “tắt P” chỉ bằng một cấu hình broker. Nếu đường mạng đã chia cắt, RabbitMQ phải lựa chọn cách hành xử với những thao tác không thể xác nhận bằng quorum.

**Raft ưu tiên không cho hai phía cùng commit những lịch sử mâu thuẫn**, chấp nhận rằng phía không đủ majority có thể tạm ngừng khả năng publish/ack hoặc cập nhật metadata. Đây là đánh đổi **giảm availability của một số thao tác để giữ consistency/data safety**, không có nghĩa toàn bộ process RabbitMQ lập tức tắt.

```mermaid
flowchart TD
    A["Network partition xuất hiện"] --> B{"Thành phần Raft có<br/>majority reachable?"}
    B -->|"Có"| C["Leader có thể được bầu / duy trì"]
    C --> D["Publish/ACK/metadata updates<br/>có thể tiếp tục theo điều kiện queue"]
    B -->|"Không"| E["Không đủ phiếu để commit"]
    E --> F["Chờ, timeout, NACK hoặc lỗi<br/>tùy loại thao tác và client"]
    F --> G["Không giả vờ ghi thành công"]
```

### CAP không phải bảng công tắc cho mọi RabbitMQ operation

Đừng gộp tất cả thành một nhãn “cluster là CP” rồi suy ra **mọi API** đều ngừng ở phía thiểu số. Trong RabbitMQ 4.3+, **Khepri metadata**, **quorum queue** và **stream coordinators** đều dùng Raft nhưng có **nhóm thành viên và luồng đọc/ghi khác nhau**:

- Một số đọc metadata Khepri có thể được phục vụ từ **cache cục bộ** (không nhất thiết là đọc tuyến tính/latest), trong khi metadata updates cần majority.
- Quorum queue delivery đi qua **leader**; khi không có leader reachable, consumer không nhận delivery mới.
- Stream có thể cho consumer đọc dữ liệu **đã nhân bản tại replica reachable** trong những điều kiện nhất định ngay cả khi leader đang được bầu.
- Các **classic queue** không có cơ chế majority replication như quorum queue; không dùng trạng thái của Khepri để suy ra tất cả message classic được replicated.

Khi thiết kế SLO, phải hỏi **API nào**, **queue type nào**, **tập thành viên nào**, và **định nghĩa “thành công” là broker confirm hay nghiệp vụ consumer đã commit**.

## 3. Majority và tại sao 3 thành viên phổ biến hơn 2

Raft chỉ có thể commit tiến độ khi đạt **đa số tuyệt đối** thành viên của nhóm:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

| Số Raft members `N` | Majority cần có | Số member có thể mất mà nhóm vẫn còn majority | Ví dụ partition |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Một node hỏng → không có service |
| 2 | 2 | 0 | 1–1 → **cả hai phía không commit** |
| 3 | 2 | 1 | 2–1 → phía 2 có thể tiếp tục |
| 4 | 3 | 1 | 2–2 → cả hai phía thiếu majority |
| 5 | 3 | 2 | 3–2 → phía 3 có thể tiếp tục |
| 7 | 4 | 3 | 4–3 → phía 4 có thể tiếp tục |

Số thành viên **lẻ** thường tối ưu hơn số chẵn sát bên cạnh: thêm từ 3 lên 4 không tăng số member có thể hỏng mà vẫn đạt majority; thêm từ 3 lên 5 tăng mức chịu lỗi từ 1 lên 2 nhưng tăng lưu lượng replication và chi phí lưu trữ.

**Quan trọng:** một RabbitMQ cluster có 5 node **không có nghĩa mọi quorum queue có 5 replicas**. Quorum queue có **member set** riêng; ví dụ cluster A–E nhưng queue `orders.critical.q` chỉ có các members A/C/E, majority của queue vẫn là **2/3**, không phải **3/5**.

### Hai cấp Raft quorum độc lập

Trong RabbitMQ 4.3+:

1. **Khepri metadata store:** sao chép metadata về users, vhosts, queues, exchanges, bindings, policies và cluster membership; dựa trên majority của **RabbitMQ cluster members**.
2. **Mỗi quorum queue:** lưu các message/state của chính queue trên một tập **quorum queue members**; majority tính theo nhóm đó, có thể chỉ là một tập con của cluster.

Ví dụ cluster có 5 node:

```text
Cluster: A B C D E
Khepri members: A B C D E        -> majority = 3

Queue orders.critical.q members:
          A       D E            -> majority = 2

Network split:
  side 1 = A B C (3 nodes)
  side 2 = D E   (2 nodes)

Khepri: side 1 đạt majority (3/5).
Queue: side 1 chỉ thấy A (1/3);
       side 2 thấy D E (2/3).

=> Metadata updates có thể thực hiện ở side 1.
=> Quorum queue có thể tiếp tục ở side 2
   nếu đường truy cập, leader và các điều kiện khác cho phép.
=> Không suy rằng "cluster majority" = "queue majority".
```

Do vậy dashboard “3/5 cluster nodes còn sống” chưa đủ để nói tất cả queue quan trọng đều sẵn sàng. Phải đo **member availability và leader của từng quorum queue**.

## 4. Phân biệt RabbitMQ 4.3+ và cụm Mnesia cũ

Đây là khác biệt phiên bản đặc biệt quan trọng. Nhiều bài viết RabbitMQ cũ còn hướng dẫn:

```ini
# CHỈ LÀ CẤU HÌNH LEGACY, KHÔNG DÙNG ĐỂ BẢO VỆ RABBITMQ 4.3+.
cluster_partition_handling = pause_minority
# hoặc:
cluster_partition_handling = autoheal
# hoặc:
cluster_partition_handling = pause_if_all_down
```

Từ **RabbitMQ 4.3.0**, Mnesia **đã bị loại bỏ**, Khepri là metadata store duy nhất, và các partition handling strategies trên **đã bị loại bỏ**. Những khóa `cluster_partition_handling` cũ có thể vẫn được parser chấp nhận vì tương thích cấu hình, nhưng **không còn tác dụng** trên RabbitMQ 4.3+. Không thêm chúng vào runbook mới rồi tuyên bố đã cấu hình an toàn partition.

| Đặc điểm | RabbitMQ 4.2 trở xuống khi còn Mnesia | RabbitMQ 4.3+ |
| --- | --- | --- |
| Metadata store | Mnesia; ở một số bản còn có Khepri tùy cluster/version | **Khepri duy nhất** |
| Xử lý phân vùng metadata | Mnesia có các chiến lược `ignore`, `pause_minority`, `autoheal`, `pause_if_all_down` | Khepri dùng **Raft majority** và tự đồng bộ log sau recovery |
| `cluster_partition_handling` | Có ý nghĩa **nếu thực sự dùng Mnesia** | **Không có hiệu lực**; nên loại khỏi cấu hình |
| Metadata conflict recovery | Có thể cần xác định “trusted partition” và recovery thủ công theo hướng dẫn Mnesia | Raft không cho hai minority/majority cùng commit lịch sử xung đột |
| Quorum queue | Đã dùng Raft từ trước, bất kể Mnesia | Tiếp tục dùng Raft |
| Khuyến nghị tra cứu | Tài liệu **đúng nhánh RabbitMQ đang chạy** | Tài liệu `/docs/partitions` và Khepri hiện hành |

### Những chiến lược legacy từng giải quyết gì?

- `ignore`: Mnesia cluster không tự dừng node khi phân vùng; rủi ro metadata split-brain và đối soát khó.
- `pause_minority`: dừng phía thiểu số nhằm giảm split-brain khi network chia đôi; giảm availability tại phía đó.
- `autoheal`: chọn một partition “thắng” khi mạng hồi phục rồi restart phía khác; đánh đổi, có thể mất các thay đổi trên partition không được chọn.
- `pause_if_all_down`: tạm dừng khi không tới được nhóm node chỉ định; phụ thuộc thiết kế topology và config danh sách node.

Các chế độ này liên quan **Mnesia-era metadata partition recovery**. Chúng **không biến classic queues thành replicated queues** và không thay thế Raft majority của quorum queues. Với cụm RabbitMQ 4.3+ hoặc 4.4, hướng đúng là hiểu **Khepri + quorum queue Raft**, không chọn `autoheal` như một “chế độ ưu tiên availability” mới.

**Chú ý khi nâng cấp:** tài liệu upgrade RabbitMQ nêu rõ đường nâng cấp hợp lệ theo nhánh; với 4.3, cần đi từ **4.2** và chuẩn bị metadata/Khepri đúng quy trình. Đừng thay mỗi image version ở môi trường đang dùng Mnesia rồi tự xử lý bằng `reset` khi gặp lỗi startup.

## 5. Khi leader của một quorum queue bị cô lập

Giả sử quorum queue `orders.critical.q` có members A, B, C, leader ban đầu ở A. Mạng chia A và (B,C):

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant A as Node A / old leader
    participant B as Node B
    participant C as Node C
    participant U as Consumer
    Note over A,C: Network split A | B,C
    P->>A: Publish eventId=E42
    Note over A: Không đạt quorum, không thể confirm thành công
    B->>C: B/C phát hiện leader cũ mất
    B->>C: Raft leader election
    Note over B,C: New leader trên phía 2/3
    P->>B: Reconnect / publish có kiểm soát
    B->>C: Replicate Raft log
    C-->>B: Majority ACK
    B-->>P: Publisher confirm ACK
    B-->>U: Deliver / redeliver khi cần
```

### Điều cần biết

1. Trong thời gian chưa có leader mới, publish/delivery/ack có thể **chờ, timeout hoặc NACK**. Tài liệu RabbitMQ 4.3+ nêu nhiều publish trong giai đoạn chuyển leader có thể được giữ và chuyển cho leader mới, nhưng không bảo đảm mọi trường hợp đều thành công.
2. Phía **B,C** có majority của queue, có thể bầu leader và tiếp tục theo các điều kiện vận hành.
3. Phía **A** không đủ majority, **không được commit một lịch sử mới mâu thuẫn** cho cùng quorum queue.
4. Khi A nối lại, Raft follower nhận các log entries còn thiếu từ leader; không phải hai “queue độc lập” được ghép thủ công bằng cách chọn dữ liệu tùy ý.
5. Những delivery đã gửi nhưng consumer chưa ACK khi leader thay đổi có thể **redeliver**. Vì vậy một nghiệp vụ có thể chạy lại dù broker đã xử lý partition đúng.

**Không giả định:** publisher nhận exception/timeout nghĩa là event E42 chắc chắn chưa tồn tại. Broker có thể đã commit nhưng confirm bị mất trên mạng. Đây là lý do producer cần **outbox + event ID ổn định** và consumer cần **idempotency**.

## 6. Khi follower bị cô lập hoặc node không phải queue member bị mất

### Follower bị cô lập

Giả sử leader A và follower B còn liên lạc, follower C bị cô lập:

```text
A (leader) <----> B (follower)      C (isolated follower)
    \________ 2/3 quorum ________/
```

- A/B vẫn đủ majority để **replicate và confirm** các publish.
- C không thể phục vụ những thao tác cần leader reachable; khi liên lạc trở lại, C **catch up** các log còn thiếu.
- Trạng thái của queue trên C có thể chậm hơn A/B trong partition; **không dùng dữ liệu ở follower bị cô lập làm nguồn sự thật để ghi đè leader**.
- Trong khoảng C chưa catch up, leader thường chưa nên chuyển sang C cho đến khi đồng bộ đầy đủ.

### Node không chứa member của queue

Nếu cụm có 5 node nhưng queue chỉ có member A/B/C, node E bị cô lập thì availability của **queue đó** có thể không đổi nếu A/B/C vẫn khỏe. Tuy nhiên:

- Client đang kết nối E có thể phải **reconnect** đến node khác.
- Tổng công suất cluster giảm và metadata store Khepri vẫn cần xét **majority toàn cluster**.
- Nếu node E đang chứa member của **queue khác**, những queue đó có thể bị ảnh hưởng.

Đừng áp cùng một kết luận “cluster UP/DOWN” cho tất cả queues.

## 7. Khepri metadata và sự khác nhau giữa đọc, ghi

Từ RabbitMQ 4.3+, **Khepri** lưu và replicate metadata gồm vhosts, exchange, queue definitions, bindings, users, policies và thông tin cluster. Khepri dùng Raft trên **cluster nodes**.

Khi chỉ còn minority:

- Tạo/xóa exchange hoặc queue, khai báo binding, đổi policies và membership **có thể bị treo đến timeout hoặc thất bại**, vì metadata update cần majority.
- Một số API đọc metadata được trả từ **local cache** và có thể chưa phản ánh thay đổi mới nhất.
- Client handshake/authentication và các thao tác phụ thuộc metadata có thể bị ảnh hưởng khác nhau theo cache/path/version.
- Một queue có majority riêng vẫn không nên được vận hành với giả định mọi thao tác liên quan **topology metadata** đều sẽ thành công khi Khepri thiếu majority.

```mermaid
flowchart TD
    A["RPC tới RabbitMQ node"] --> B{"Loại thao tác"}
    B -->|"Khai báo exchange / binding / policy"| K["Khepri Raft<br/>majority của cluster"]
    B -->|"Publish / consume quorum queue"| Q["Queue Raft<br/>majority của queue members"]
    B -->|"Đọc metadata cache"| R["Có thể phục vụ local cached read<br/>theo consistency path"]
    K --> O["Commit hoặc timeout"]
    Q --> P["Confirm / delivery / ACK hoặc chờ lỗi"]
```

**Ghi nhớ:** “Quorum của queue có đủ” và “Khepri majority đủ” là **hai điều kiện khác nhau**. Thiết kế production phải kiểm tra cả hai khi workflow có thêm declare/redeclare, create consumer dynamic queue, change binding hoặc add/remove cluster member.

## 8. Classic queues, quorum queues và Streams khác nhau ra sao?

| Kiểu dữ liệu | Khả năng replication | Hành vi dưới network partition | Phù hợp với |
| --- | --- | --- | --- |
| **Classic queue** (RabbitMQ 4.x) | Không còn **classic mirrored queue**; queue classic không được replicate như quorum | Queue tồn tại trên node chủ; nếu node không reachable, không thể mặc định failover sang replica khác | Queue tạm hoặc workload không cần replicated data safety |
| **Quorum queue** | Raft trên tập queue members | Phía có majority tiếp tục sau leader election; minority không commit state mới | Đơn hàng, thanh toán, task quan trọng cần durability |
| **Streams** | Dữ liệu replicated trong stream, phối hợp với Raft/stream coordinators | Producer và consumer có mô hình leader/replica riêng; consumer có thể đọc dữ liệu đã replicated từ một số replica reachable | Event log, replay, retention dài, throughput |
| **Khepri metadata** | Raft trên cluster nodes | Metadata updates cần majority; một số cached reads có thể tiếp tục | Quản lý queue/exchange/binding/permissions |

**RabbitMQ 4.0 đã loại bỏ classic queue mirroring.** Nếu còn tài liệu cũ hướng dẫn `ha-mode` / mirror classic queue để “chữa” network partition, đó là cơ chế legacy, không phải phương án replicated queue hiện đại.

Đối với dữ liệu nghiệp vụ quan trọng, RabbitMQ khuyến nghị dùng quorum queue. Tuy nhiên quorum queue tăng chi phí disk/network/latency và không phù hợp cho mọi queue tạm hoặc backlog cực lớn. Chọn queue type dựa trên dữ liệu, throughput, retention và mục tiêu khôi phục.

## 9. Publisher: thông báo thành công chỉ khi có confirms phù hợp

Mất kết nối trong lúc publish có ít nhất ba tình huống:

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant N as Broker node
    participant Q as Quorum queue
    P->>N: basic.publish(E1001)
    N->>Q: Forward to leader / replicate
    alt Confirm ACK đến publisher
        Q-->>N: Raft quorum accepted
        N-->>P: basic.ack
        Note over P: CONFIRMED
    else Broker NACK
        N-->>P: basic.nack
        Note over P: NACKED / retry policy
    else ACK bị mất vì partition hoặc timeout
        Q-->>N: Có thể đã commit hoặc chưa
        N--xP: confirm response không tới
        Note over P: UNKNOWN, không xóa outbox
    end
```

Đối với **quorum queue**, publisher confirm ACK chỉ được phát khi publish đã được replicate tới majority của queue và được xem là an toàn theo semantics queue, với điều kiện không mất vĩnh viễn majority cần thiết. Điều đó **không** bảo đảm consumer xử lý xong, và khi một message route tới nhiều queue, phải xét phạm vi của các queue đích và returns.

**Publisher returns** vẫn cần thiết nếu producer đặt `mandatory=true`: một publish không route được tới queue có thể nhận `basic.return` và sau đó `basic.ack`. ACK không có nghĩa route đúng queue nghiệp vụ.

### Trạng thái producer nên lưu

| Confirm | Return | Quyết định | Hành động |
| --- | --- | --- | --- |
| ACK | Không return | `CONFIRMED` theo routing contract | Đánh dấu outbox hoàn tất |
| ACK | Có return | `UNROUTABLE` | Sửa routing/binding, giữ event để điều tra |
| NACK | Bất kỳ | `NACKED` | Retry với backoff nếu nguyên nhân tạm thời |
| Timeout / connection loss trước confirm | Chưa chắc | `UNKNOWN` | Giữ outbox, đối soát và retry cùng `eventId` |
| Exchange không tồn tại / permission failure | Không phải return thông thường | `CONFIG_ERROR` hoặc không chắc tùy lỗi | Dừng retry nóng, điều tra topology/ACL |

**Độ bền của confirmed messages có giả thiết:** queue type/replication được cấu hình đúng, majority không bị mất vĩnh viễn và cluster có thể phục hồi. Đừng hứa “zero loss trong mọi sự cố” hoặc xem publisher ACK là bằng chứng xử lý exactly-once.

### Spring Boot publisher: confirmed, returned và timeout

Với Spring Boot **3.x/4.0–4.1**, dùng starter `spring-boot-starter-amqp`; với Spring Boot **4.2+**, dùng `spring-boot-starter-rabbitmq` cho RabbitMQ AMQP 0-9-1.

```yaml
spring:
  rabbitmq:
    addresses: ${RABBITMQ_ADDRESSES:rabbit1:5672,rabbit2:5672,rabbit3:5672}
    username: ${RABBITMQ_USERNAME:orders_pub}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /orders
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`addresses` là các địa chỉ client có thể kết nối; vẫn cần hostname/TLS/credentials đúng môi trường. Với URI AMQPS hoặc cấu hình HTTPS/TLS khác, xem tài liệu Spring Boot về precedence `addresses`, username/password, TLS và những property tương ứng. Không đưa password thật vào YAML hoặc log.

Ví dụ xử lý từng publish attempt:

```java
package com.example.orders;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PartitionAwarePublisher {
    private final RabbitTemplate rabbit;

    public PartitionAwarePublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public enum Result { CONFIRMED, UNROUTABLE, NACKED, UNKNOWN }

    public Result publishOnce(String eventId, String json) {
        String attemptId = eventId + ":" + UUID.randomUUID();
        var correlation = new CorrelationData(attemptId);
        var properties = new MessageProperties();
        properties.setMessageId(eventId);
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        var message = new Message(
                json.getBytes(StandardCharsets.UTF_8), properties);

        try {
            rabbit.send(
                    "orders.events",
                    "orders.created",
                    message,
                    correlation);

            var confirm = correlation.getFuture()
                    .get(5, TimeUnit.SECONDS);
            if (!confirm.isAck()) {
                return Result.NACKED;
            }
            if (correlation.getReturn() != null) {
                return Result.UNROUTABLE;
            }
            return Result.CONFIRMED;
        }
        catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return Result.UNKNOWN;
        }
        catch (TimeoutException e) {
            return Result.UNKNOWN;
        }
        catch (Exception e) {
            // Network/channel exception có thể xảy ra sau khi
            // broker đã ghi message. Phân loại bảo thủ.
            return Result.UNKNOWN;
        }
    }
}
```

Đây là ví dụ **đồng bộ để học cơ chế**, không phải publisher worker thông lượng cao. Code cần được bao trong **transactional outbox**, ghi state attempt và xử lý callback đến muộn; không cập nhật database trong luồng callback chặn dài. Retry cùng **business event ID**, nhưng dùng `CorrelationData` mới cho mỗi attempt.

Nếu timeout trước confirm, broker vẫn có thể đã ghi message. Retry có thể tạo duplicate vật lý; consumer phải dùng **inbox/idempotency**. Đặc biệt khi network partition làm thay leader, producer không được coi “chưa thấy ACK” là “chắc chắn thất bại”.

## 10. Consumer: leader failover và redelivery không đồng nghĩa exactly-once

Quorum queue có thể redeliver message chưa được ACK khi leader thay đổi hoặc channel kết nối bị mất. Ví dụ:

```mermaid
sequenceDiagram
    autonumber
    participant Q as Quorum queue
    participant C as Billing consumer
    participant DB as Billing DB
    Q->>C: OrderCreated(eventId=E1001)
    C->>DB: Commit invoice + inbox(E1001)
    C--xQ: ACK mất vì network partition
    Note over Q: Leader election / redelivery
    Q->>C: E1001 lần nữa
    C->>DB: Inbox đã có E1001 -> không ghi trùng
    C->>Q: ACK delivery mới
```

**Kết quả đúng** không phải “handler chỉ chạy đúng một lần”, mà là “cùng event ID không gây side effect trùng”. Cần:

1. `eventId` ổn định giữa các lần retry publish.
2. Inbox table có unique constraint trên `eventId` hoặc business idempotency key.
3. Lưu inbox + side effect trong **cùng database transaction**.
4. Chỉ ACK **sau** khi transaction nghiệp vụ hoàn thành.
5. Khi consumer nhận lại event ID đã xử lý, trả thành công/idempotent rồi ACK delivery mới.
6. Có retry giới hạn, DLQ và quan sát `redelivered` / `delivery-limit` với poison messages; tránh requeue loop.

Một delivery tag chỉ thuộc **channel AMQP consumer**, không phải event ID. Sau reconnect hoặc leader election, tag mới không đồng nghĩa một sự kiện mới.

### Spring AMQP listener và transaction boundary

```java
package com.example.billing;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    private final BillingService service;

    public BillingListener(BillingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.critical.q")
    public void onOrderCreated(String payload) {
        // service.processOnce() phải dùng DB transaction và
        // idempotency key, rồi mới trả về thành công.
        service.processOnce(payload);
        // Spring container ở ACK mode AUTO (mặc định)
        // sẽ xác nhận sau khi handler hoàn thành.
    }
}
```

`BillingService` là bean nghiệp vụ cần được hiện thực. Nếu dùng `@Transactional` trên service, transaction phải thật sự được kích hoạt qua Spring proxy. Không bắt exception rồi return như thể xử lý thành công khi DB chưa commit. Consumer ACK không chứng minh publisher đã nhận reply hay một API bên ngoài đã chạy exactly-once.

## 11. Phát hiện partition: không dựa chỉ vào “node đang sống”

Các lệnh sau chạy bằng **CLI của một broker node**, theo quyền vận hành phù hợp:

```bash
# Tổng quan cluster và các running nodes reachable.
rabbitmq-diagnostics cluster_status

# Tình trạng leader/follower/replica của quorum queue.
rabbitmq-queues quorum_status -p /orders orders.critical.q

# Kiểm tra trước khi dừng một node quan trọng.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Trạng thái RabbitMQ app và phiên bản node.
rabbitmq-diagnostics status
```

Khi cần truy vấn node cụ thể từ máy có Erlang cookie và quyền hợp lệ, nhiều CLI RabbitMQ hỗ trợ tùy chọn `-n rabbit@node-name`. Không dùng command trên một node đơn rồi kết luận toàn cụm khỏe: phải nhìn **các phía của partition** và so sánh góc nhìn từng node.

**Ý nghĩa của các tín hiệu:**

| Tín hiệu | Điều nó chứng minh | Điều nó chưa chứng minh |
| --- | --- | --- |
| `cluster_status` có 3 running nodes | Node đang nhìn thấy peer nhất định | Mọi quorum queue đều đủ majority |
| `quorum_status` có leader và majority reachable | Queue có khả năng tiến độ theo Raft | Consumer đã xử lý hết backlog |
| `check_if_node_is_quorum_critical` cảnh báo | Dừng node này có thể làm một quorum queue/stream mất majority | Cả cluster sẽ chết hoặc mọi queue cùng mất |
| TCP port 5672 mở | Có listener socket trên node | Quorum queue publish/ACK luôn hoàn tất |
| Management UI mở | Management API có thể trả lời | Metadata writes hoặc Raft commits đang khỏe |
| Publisher confirm latency tăng | Producer đang chờ broker lâu hơn | Tất cả message cuối cùng sẽ thất bại |
| Nhiều `redelivered` | Có repeated deliveries | Producer đã gửi duplicate từ đầu |

### Dashboard nên có

- Node-to-node connectivity; leader elections và Raft timeouts.
- **Từng quorum queue**: leader/member health, online majority, ready/unacked, publish/confirm rates.
- **Khepri**: khả năng metadata updates, cluster membership và Raft errors.
- Client-side connections/reconnects, publish attempt timeout, NACK và returns.
- Outbox `UNKNOWN`/pending backlog, tuổi sự kiện lâu nhất, retry rate.
- Consumer redelivery, DLQ, idempotency hit rate, processing latency và backlog drain time.
- Disk/memory alarms và network saturation, vì chúng cũng gây chậm confirm dù không có partition.

Ưu tiên alert dựa trên **ảnh hưởng đến nghiệp vụ và majority của queue quan trọng**, không chỉ một alert “một node mất ping” hoặc “process vẫn chạy”.

## 12. Runbook khi xảy ra network partition

Mục tiêu xử lý sự cố là **giữ an toàn dữ liệu** trước, xác định **tập majority đang có thể phục vụ**, sau đó phục hồi kết nối và cho các thành viên Raft catch up. Không cố biến phía thiểu số thành một cluster mới chỉ để cho client publish tạm thời.

### Giai đoạn A — Nhận diện và giới hạn tác động

1. Xác định node/availability zone/rack nào mất đường liên lạc; xem network telemetry, logs và `cluster_status` **từ nhiều node**.
2. Kiểm tra phiên bản RabbitMQ: **4.3+ Khepri** hay cụm **Mnesia legacy**. Không dùng runbook cũ nếu metadata store khác.
3. Kiểm tra quorum của Khepri và quorum của **từng queue nghiệp vụ trọng yếu**, không chỉ đếm số node đang chạy.
4. Kiểm tra producer: có confirms NACK/timeout/UNKNOWN hay không; có message `basic.return` do topology không?
5. Kiểm tra consumer: leader election, pause delivery, redelivery và DLQ.
6. Thông báo khả năng degraded; tạm **giảm nhịp publish/retry** để không gây retry storm hoặc tăng backlog vô hạn.

### Giai đoạn B — Ổn định phía majority

- Định tuyến kết nối client tới **reachable nodes** (danh sách hosts, load balancer có health check phù hợp).
- **Không mở song song hai nguồn “master/leader” bằng can thiệp thủ công** để ép phía minority nhận writes.
- Giữ source events trong outbox; đừng xóa record `UNKNOWN`.
- Tránh thay đổi queue type, xóa bindings hoặc tạo topology mới trong khi metadata Raft chưa ổn định.
- Giám sát disk/memory alarms; một cluster còn majority vẫn có thể bị chặn publish vì tài nguyên.

### Giai đoạn C — Khôi phục mạng và kiểm tra dữ liệu

1. Khôi phục inter-node connectivity và DNS/name resolution/port rules.
2. Quan sát Raft members tự nhận leader, catch up logs; theo tài liệu 4.3+, thành viên quay lại sẽ nhận những log entries còn thiếu, không cần chọn “winning Mnesia partition”.
3. Kiểm tra `quorum_status`, publisher confirms và consumer deliveries thật sự hoạt động trở lại.
4. Đối soát **business event IDs** ở outbox/inbox, không suy theo số packet hoặc số confirms nhận được.
5. Nếu producer retry sau timeout, dự liệu **physical duplicate deliveries**; xác nhận side effect idempotent.
6. Xử lý các error queue/DLQ/poison messages theo runbook riêng; kiểm tra queue lag và SLO sau recovery.
7. Ghi nhận root cause, khoảng thời gian partition, leadership changes, số event UNKNOWN và chi phí backlog drain.

### Những thao tác tuyệt đối không làm “cho nhanh”

- Không chạy `rabbitmqctl reset`, `force_reset`, `forget_cluster_node` hoặc xóa queue trong sự cố chưa rõ hậu quả dữ liệu. Các lệnh này có thể làm mất state và đòi hỏi runbook chuyên biệt.
- Không chọn “node có nhiều messages trong UI” làm nguồn sự thật để ghi đè Raft majority.
- Không nâng cấp, thay metadata backend hoặc sửa cookie thủ công giữa lúc đang partition.
- Không thử cấu hình `autoheal`/`pause_minority` để xử lý cluster 4.3+; khóa đó không còn tác dụng.
- Không đồng nhất client reconnect thành công với việc mọi queue đang available hoặc đã hoàn tất xử lý.

Trong một số sự cố hỏng vĩnh viễn nhiều replica làm mất quorum không thể khôi phục, tài liệu RabbitMQ đưa ra các phương án phục hồi đặc biệt. Những thao tác đó có thể mất dữ liệu, cần **quyết định vận hành có trách nhiệm, backup và đối soát**, không tự động hóa chúng như một nhánh xử lý lỗi thường ngày.

## 13. Thiết kế tính sẵn sàng trước khi partition xảy ra

### 13.1. Đặt replicas theo failure domain

Trong môi trường ba availability zone (AZ), một thiết kế thường gặp:

```text
AZ-1: rabbit@node-a (quorum member A)
AZ-2: rabbit@node-b (quorum member B)
AZ-3: rabbit@node-c (quorum member C)

Quorum queue N=3, majority=2.
Một AZ bị mất -> hai AZ còn lại có thể tiếp tục.
```

Nếu cả hai replicas trên cùng rack/AZ, việc có 3 replicas danh nghĩa không giúp chịu lỗi mất rack/AZ như mong muốn. Phải kiểm tra **quorum queue member placement**, không chỉ node placement.

Khi chạy **hai AZ** mà cụm 3 node chia thành 2+1, nếu AZ có **2 node** gặp sự cố thì mất majority, dù AZ 1-node vẫn còn sống. Nếu muốn chống mất bất kỳ AZ nào, cần thiết kế thêm failure domain/địa điểm thứ ba hoặc đánh giá kiến trúc khác; không có phép màu từ `load balancer`.

### 13.2. Đừng dùng cluster xuyên WAN để thay thế replication liên vùng

RabbitMQ clustering cần **kết nối inter-node đáng tin và độ trễ đủ thấp**. Đặt một cluster phân tán qua WAN hoặc internet thường làm tăng khả năng partition, leader churn và latency confirms.

Nếu muốn chuyển sự kiện giữa các vùng mạng độc lập, hãy cân nhắc **Federation** hoặc **Shovel**, với queue/outbox, idempotency và eventual consistency giữa các cụm. Federation/Shovel không mang lại một “một Raft quorum xuyên hai region” với mọi guarantees; đó là một pattern tích hợp cần quản lý duplicate và delay riêng.

### 13.3. Client phải biết hơn một endpoint

RabbitMQ cluster không phải một IP ảo được broker tự biến thành highly available cho tất cả client. Client Java/Spring nên có **nhiều broker addresses** hoặc một load balancer với health check thực tế và cấu hình failover phù hợp.

Java Client minh họa:

```java
package com.example.orders;

import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.List;

public final class MultiNodeConnectionExample {
    public static Connection connect(ConnectionFactory factory)
            throws Exception {
        factory.setUsername("orders_pub");
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("/orders");

        return factory.newConnection(List.of(
                new Address("rabbit1.internal", 5672),
                new Address("rabbit2.internal", 5672),
                new Address("rabbit3.internal", 5672)));
    }
}
```

Ví dụ trả về `Connection` và **caller phải đóng nó** khi không còn sử dụng; trong production, connection factory/connection pool và recovery phải được quản lý ở tầng ứng dụng. Khi chạy qua TLS, cần cấu hình truststore/hostname verification phù hợp; không lưu password trong code.

**Reconnect không đồng nghĩa replay message tự động.** Nếu publish chưa được confirm và connection đứt, application phải quyết định retry dựa trên outbox/attempt state; tự động connection recovery không chứng minh những publish in-flight được gửi đúng một lần.

### 13.4. Backpressure và timeout

Nếu majority không sẵn sàng, gửi tiếp với tốc độ tối đa rồi retry nóng sẽ dẫn tới CPU/memory exhaustion. Cần:

- Giới hạn số publish đang chờ confirm và độ dài outbox backlog.
- Deadline có ý nghĩa cho request/publish nhưng **không coi timeout là “chưa gửi”**.
- Exponential backoff có jitter, giới hạn số attempt/số concurrent publishers.
- Circuit breaker theo nhóm queue/operation, không chỉ theo ping broker.
- Cảnh báo khi outbox oldest age hoặc SLO lag vượt ngưỡng.
- Giới hạn consumer prefetch và concurrency để không ôm nhiều delivery unacked trong failover.

## 14. Thực hành: tạo network partition trong cụm 3 node

> **Chỉ chạy trong môi trường lab** có broker/volume riêng, không chạy fault injection trên production. Bài này dùng hướng dẫn kịch bản thay vì lệnh firewall chung áp vào host: một lệnh chặn inter-node sai interface có thể ảnh hưởng ứng dụng hoặc hạ tầng không thuộc bài test.

### 14.1. Chuẩn bị cluster lab

1. Tạo **3 RabbitMQ nodes cùng version, cùng Erlang cookie**, DNS/node names ổn định và network để chúng giao tiếp được.
2. Dùng RabbitMQ 4.3+ cho kịch bản Khepri; với 4.2 legacy, ghi rõ metadata backend và chính sách partition handling thực tế.
3. Hình thành cluster bằng peer discovery hoặc `rabbitmqctl join_cluster` theo hướng dẫn đúng version. Với RabbitMQ mới, không cần `reset` chỉ để join một node theo workflow mặc định.
4. Kiểm tra `rabbitmq-diagnostics cluster_status` từ A/B/C, bảo đảm cả 3 nhìn thấy các peers.
5. Tạo exchange/queue/binding riêng trong **vhost lab**; không dùng vhost của ứng dụng khác.
6. Tạo queue **quorum** với members A/B/C, xác minh bằng `rabbitmq-queues quorum_status`; không suy từ số node trong cluster.
7. Cấu hình publisher confirms, consumer manual/managed acknowledgements và eventId/idempotency.

Ví dụ Spring AMQP khai báo quorum queue:

```java
package com.example.orders;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PartitionLabTopology {
    @Bean
    DirectExchange labOrdersExchange() {
        return new DirectExchange("lab.orders.events", true, false);
    }

    @Bean
    Queue labOrdersQuorumQueue() {
        return QueueBuilder.durable("lab.orders.critical.q")
                .withArgument("x-queue-type", "quorum")
                .withArgument("x-quorum-initial-group-size", 3)
                .build();
    }

    @Bean
    Binding labOrdersBinding(
            Queue labOrdersQuorumQueue,
            DirectExchange labOrdersExchange) {
        return BindingBuilder.bind(labOrdersQuorumQueue)
                .to(labOrdersExchange).with("orders.created");
    }
}
```

**Lưu ý quan trọng:** `x-quorum-initial-group-size=3` chỉ có ý nghĩa tại thời điểm tạo queue, yêu cầu đủ node hợp lệ trong cluster, và **không phải một nút bấm tự bổ sung replica vào queue đã tồn tại**. Nếu queue đã được tạo với số member khác, phải xem quorum membership management và không cố redeclare để đổi loại/replicas.

### 14.2. Mô phỏng phân vùng A | B,C

Sử dụng **Docker network rules / Toxiproxy inter-node / công cụ network emulation trong lab** để chặn traffic **broker ↔ broker** giữa A và B/C, nhưng vẫn để B↔C liên lạc. Cần kiểm tra đúng các đường RabbitMQ inter-node (Erlang distribution và cluster-related ports) và bảo đảm test thực sự phân tách **node-to-node**, không chỉ chặn cổng AMQP 5672 của publisher.

```text
                 FAULT INJECTION
    rabbit@node-a     X      rabbit@node-b -- rabbit@node-c
         |                             |
       client A                     client B/C

Kỳ vọng nếu queue members = A/B/C:
  - B,C có majority (2/3): leader được duy trì/bầu.
  - A thiểu số (1/3): không xác nhận writes mới của queue.
  - Publish nối tới A có thể timeout/NACK/lỗi; không assert
    một loại exception duy nhất cho mọi timing.
  - Publish được gửi tới phía B/C có thể được ACK khi Raft commit.
```

### 14.3. Bộ test có điều kiện và kết quả mong đợi

| Test | Fault injection | Điều cần assert | Không nên assert |
| --- | --- | --- | --- |
| A | Không có partition | Publisher confirm ACK, consumer nhận E1 | Việc cả ba replica trả lời như một |
| B | Mất follower C | A/B còn quorum, confirmed message E2 có thể tiếp tục | Confirm latency không thay đổi |
| C | Cô lập leader A | B/C bầu leader, E3 được publish sau failover | Election diễn ra đúng một thời điểm cố định |
| D | Publish trên phía A minority | Không có **successful quorum confirmation** mới cho queue | `basicPublish` bắt buộc ném exception ngay |
| E | Mất kết nối sau publish | Outbox giữ E4 `UNKNOWN` nếu thiếu confirm | E4 chắc chắn chưa vào broker |
| F | Consumer đã DB commit nhưng ACK mất | Redelivery có thể xảy ra; không tạo duplicate side effect | Consumer handler không bao giờ chạy lại |
| G | Khôi phục network | A catch up Raft logs, quorum_status lành mạnh | Có thể sửa thủ công log trên A |
| H | Partition 1–1–1 | Không phía nào có 2/3 majority cho queue | Bất kỳ node riêng lẻ vẫn commit được |
| I | Cụm 5 node, queue 3 replicas | Kiểm tra độc lập quorum metadata và queue | Đếm 3/5 là đủ cho mọi queue |
| J | Quorum critical node check | CLI cảnh báo chính xác node không nên dừng | Lệnh này dự đoán mọi loại sự cố mạng |

### 14.4. Một ví dụ đánh giá outcome bằng state machine

Sử dụng JUnit để kiểm tra logic **không làm mất event khi confirm chưa đến**, thay vì ép network fault phải xảy ra đúng mili giây:

```java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class PublishDecisionTest {
    enum Outcome { ACK_NO_RETURN, ACK_RETURN, NACK, TIMEOUT }
    enum State { SENT, UNROUTABLE, RETRY, UNKNOWN }

    static State decide(Outcome outcome) {
        return switch (outcome) {
            case ACK_NO_RETURN -> State.SENT;
            case ACK_RETURN -> State.UNROUTABLE;
            case NACK -> State.RETRY;
            case TIMEOUT -> State.UNKNOWN;
        };
    }

    @Test
    void timeoutDoesNotMeanBrokerRejectedTheMessage() {
        assertEquals(State.UNKNOWN, decide(Outcome.TIMEOUT));
        assertEquals(State.UNROUTABLE, decide(Outcome.ACK_RETURN));
        assertEquals(State.SENT, decide(Outcome.ACK_NO_RETURN));
    }
}
```

Test **unit** ở trên xác minh decision logic có tính quyết định. Để kiểm thử **broker behavior**, cần một **cluster thật nhiều node** với fault injection và quan sát quorum, không được coi ba container đơn độc chưa join cluster là một RabbitMQ cluster 3 node.

### 14.5. Khôi phục lab an toàn

1. Gỡ toàn bộ fault injection inter-node, kiểm tra ping/DNS và reachability.
2. Chờ leader/member catch up bằng polling có deadline và `quorum_status`.
3. Dừng phát tải test hoặc giới hạn backoff khi hệ thống chưa ổn định.
4. Kiểm tra số event IDs **distinct** đã được xử lý, số retry và duplicate phát sinh; không chỉ kiểm đếm số delivered messages.
5. Xác minh application vẫn publish/consume được một **event mới** sau recovery.
6. Dọn tài nguyên test và lưu log/duration để phân tích; không reset dữ liệu thật.

## 15. Bảng sự cố thường gặp

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra / xử lý |
| --- | --- | --- |
| Node nhận TCP nhưng publish treo | Node ở minority của quorum queue, không tới leader | `quorum_status`, reconnect sang reachable node, không tăng retry nóng |
| Mất metadata write dù “3 node còn sống” | Khepri leader/majority không reachable theo góc nhìn caller | `cluster_status` nhiều node, Khepri logs, network path |
| Cụm có 5 node healthy nhưng một queue unavailable | Queue chỉ có 3 members, 2 đang mất | Kiểm tra **queue member set**, không dùng cluster size |
| Publisher timeout ngay lúc failover | Confirm trễ hoặc response bị mất | Giữ outbox `UNKNOWN`, retry có idempotency |
| Consumer xử lý lại message sau leader change | Unacked delivery được requeue/redeliver | Inbox unique eventId, ACK sau DB commit |
| Có lỗi routing nhưng producer nhận ACK | Mandatory return xảy ra cùng confirm ACK | Kiểm tra `CorrelationData.getReturn()` / routing contract |
| Có log “split brain” từ bài cũ | Dùng cách đọc metadata Mnesia cho 4.3 Khepri | Kiểm tra version và nguồn tài liệu đúng nhánh |
| `cluster_partition_handling=pause_minority` không có tác dụng | RabbitMQ 4.3+ đã loại bỏ legacy modes | Xóa key cũ, theo Raft/Khepri docs |
| 2-node queue không chịu được lỗi 1 node | Majority của 2 là 2 | Chuyển thiết kế 3 members ở failure domains phù hợp |
| Queue cũ không replica sau thêm node | Thêm cluster member không tự tăng quorum queue members theo mọi tình huống | Quorum membership management, xác minh danh sách members |
| Nhiều NACK khi queue đầy | Overflow/reject-publish, disk/memory alarms | Kiểm tra queue policies/alerts, backpressure/outbox |
| Đang partition mà chạy `reset` gây mất dữ liệu | Thao tác phá hủy state để ép node rejoin | Dừng can thiệp, khôi phục theo runbook/backup có thẩm quyền |
| Broker qua WAN chập chờn, leader thay liên tục | RTT cao, packet loss, unstable inter-node links | Cải thiện mạng hoặc tách cluster + Federation/Shovel |
| Kết nối mới tốt nhưng requests vẫn timeout | Client reconnect sang node không reach leader hoặc Khepri quorum thiếu | Queue availability và metadata checks, không chỉ AMQP connection state |

## 16. Checklist triển khai production

- [ ] Xác định đúng nhánh RabbitMQ: **4.3+ Khepri**, hoặc legacy 4.2/Mnesia; không trộn runbook.
- [ ] Không dựa vào `cluster_partition_handling` trên RabbitMQ 4.3+.
- [ ] Các queue quan trọng dùng quorum queue với **member count và placement** chịu được failure domains đã định nghĩa.
- [ ] Không đánh đồng majority của cluster/Khepri với majority của **từng quorum queue**.
- [ ] Kiểm tra independent leader/member health của từng queue quan trọng.
- [ ] Producer dùng correlated publisher confirms, mandatory returns và outbox bền vững.
- [ ] Timeout mất confirm là **UNKNOWN**; retry giữ eventId nhưng tạo attemptId mới.
- [ ] Consumer ACK sau xử lý; inbox/idempotency tránh duplicate side effect khi redelivery.
- [ ] Client có nhiều endpoint hoặc LB đúng health check; SSL, credentials và vhost an toàn.
- [ ] Có exponential backoff/jitter, bounded in-flight, circuit breaker và cảnh báo outbox lag.
- [ ] Theo dõi Khepri Raft logs, leader election, quorum queue status, disk/memory alarm.
- [ ] Không tự động reset/force_reset/delete queue trong sự cố thiếu quorum.
- [ ] Có runbook network recovery theo version và process đối soát sau partition.
- [ ] Test thật A | B,C, mất leader, thiếu quorum, reconnect và redelivery trên cluster lab.
- [ ] Phân biệt test một broker đơn node với test network partition trên nhiều broker đã join cluster.
- [ ] Ghi nhận RTO/RPO, thời gian failover, thời gian drain backlog, duplicate rate và SLO nghiệp vụ.

## Câu hỏi tự kiểm tra

1. Network partition giữa các broker khác gì việc một publisher mất TCP tới broker?
2. Vì sao client AMQP kết nối được tới node-a không chứng minh nó có thể publish thành công tới quorum queue?
3. Với ba Raft members A/B/C, khi A bị cô lập, phía nào có thể tiến hành commit và tại sao?
4. Majority của queue có 2, 3, 4, 5 members lần lượt là bao nhiêu?
5. Trong cluster 5 node có queue replicas A/D/E, partition ABC | DE khiến Khepri và queue quorum khác nhau thế nào?
6. CAP nói điều gì về consistency và availability trong partition? Vì sao không có tùy chọn để “bật cả C và A” cho mọi thao tác?
7. RabbitMQ 4.3 đã thay đổi gì về metadata store và `cluster_partition_handling`?
8. Vì sao không dùng `autoheal`/`pause_minority` của Mnesia để “sửa” cluster RabbitMQ 4.3+?
9. Chuyện gì xảy ra với publish trong thời gian Raft leader election? Publisher timeout có nghĩa broker chưa nhận message không?
10. Quorum queue publisher confirms chứng minh điều gì? Có chứng minh consumer đã hoàn tất nghiệp vụ không?
11. Vì sao consumer có thể nhận lại event sau khi leader failover dù nó đã commit database?
12. Vì sao một cluster có 5 node “healthy” vẫn có thể có một quorum queue unavailable?
13. Câu lệnh nào dùng để xem cluster nodes, quorum status và quorum-critical node?
14. Việc kết nối inter-node bị chặn khác gì việc chỉ chặn cổng TCP 5672 của client trong bài test?
15. Vì sao `rabbitmqctl reset`/`force_reset` không phải bước chữa partition an toàn mặc định?
16. Khi nào nên dùng nhiều cluster và Federation/Shovel thay vì trải một RabbitMQ cluster qua WAN?

## Tài liệu tham khảo

- [RabbitMQ — Clustering and Network Partitions (4.3+)](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Network Partitions (4.2 legacy Mnesia scenarios)](https://www.rabbitmq.com/docs/4.2/partitions)
- [RabbitMQ — RabbitMQ 4.3 Highlights: Khepri and partition handling removal](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release)
- [RabbitMQ — Metadata Store (Khepri)](https://www.rabbitmq.com/docs/metadata-store)
- [RabbitMQ — How Khepri Approaches Failure Recovery](https://www.rabbitmq.com/docs/metadata-store/failure-recovery)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — RabbitMQ Queues CLI: quorum_status](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8)
- [RabbitMQ — rabbitmq-diagnostics CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation)
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel)
- [Spring Boot — AMQP 0-9-1 RabbitMQ Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
