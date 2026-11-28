# Bầu leader, chuyển leader và ảnh hưởng khi một node dừng

Giả sử dịch vụ Đơn hàng gửi sự kiện `OrderCreated` vào RabbitMQ. Queue `orders.events.qq` được khai báo là **quorum queue** với ba thành viên (replicas) nằm trên ba node A, B, C. A đang là **leader**; B và C là **followers**. Người vận hành dừng node A để cập nhật hệ điều hành. Điều gì xảy ra với các message đã được publisher confirm, những message consumer đang xử lý và các lần publish mới?

Câu trả lời không đơn thuần là “RabbitMQ có ba node nên không mất message”. Quorum queue dùng **Raft** để sao chép trạng thái và bầu leader. Khi A dừng, B và C phải còn tạo được **đa số thành viên** thì mới bầu leader mới và tiếp tục hoạt động. Trong lúc chuyển quyền, publisher có thể thấy độ trễ, timeout hoặc kết quả gửi **UNKNOWN**; consumer connection có thể bị đóng và những delivery chưa ACK có thể được giao lại. Nếu chỉ còn một thành viên trên tổng ba thành viên, queue không thể tiếp tục chấp nhận các thay đổi trạng thái an toàn.

Bài thuộc chương **Quorum queue** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, phục vụ việc xây hệ thống nhắn tin bất đồng bộ với RabbitMQ, exchange, queue, binding, routing, Java Client/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm. Trọng tâm là **leader election, leader transfer, node failure và cách ứng dụng phục hồi an toàn**, không nhầm RabbitMQ clustering với bảo đảm “không bao giờ gián đoạn/không bao giờ trùng”.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **RabbitMQ cluster node**, **quorum queue member**, **leader**, **follower**, **Raft term**, **quorum** và **committed log entry**.
2. Tính số thành viên tối thiểu cần hoạt động cho nhóm 1/3/5/7 và giải thích vì sao **đa số dựa trên membership của queue**, không phải tổng node toàn cluster.
3. Mô tả quá trình **bầu leader khi queue được tạo**, **bầu lại khi leader mất**, và việc follower **bắt kịp log** sau khi quay lại.
4. Phân biệt node chứa **follower** dừng với node chứa **leader** dừng và tình huống **network partition** chia nhóm có/không có majority.
5. Dự đoán các tác động tới **producer confirms, mandatory returns, consumer delivery, manual ACK, redelivery, ordering và business idempotency**.
6. Phân biệt **leader placement/rebalance**, **membership add/remove**, **maintenance drain** và **thay node vĩnh viễn**.
7. Dùng CLI/Management để xem leader, members, online quorum, backlog, resource alarms và kiểm tra an toàn trước khi dừng node.
8. Viết ví dụ RabbitMQ Java Client và Spring AMQP cho kết nối nhiều node, queue declaration, confirms và consumer idempotent.
9. Thực hiện lab giả lập follower failure, leader failure, minority partition và rolling maintenance **chỉ trên cluster thử nghiệm**.

## 2. Một quorum queue không phải “cả cluster”

Để có thể HA, quorum queue có một **nhóm thành viên Raft** riêng. Một cluster RabbitMQ có 5 node không có nghĩa **mọi quorum queue đều có 5 replicas**. Theo cấu hình thường gặp, một quorum queue mới có **3 thành viên**; các thành viên được phân bố trên những node khác nhau.

```mermaid
flowchart TB
    subgraph CLUSTER["RabbitMQ cluster 5 nodes"]
        A["Node A"]
        B["Node B"]
        C["Node C"]
        D["Node D"]
        E["Node E"]
    end
    subgraph Q["Quorum queue: orders.events.qq / 3 members"]
        L["Leader (A)"]
        F1["Follower (B)"]
        F2["Follower (C)"]
    end
    A --- L
    B --- F1
    C --- F2
    D -.->|"Không là member của queue này"| Q
    E -.->|"Không là member của queue này"| Q
    L <-->|"Raft log replication"| F1
    L <-->|"Raft log replication"| F2
```

Trong hình, D và E là **RabbitMQ cluster members**, nhưng **không có bản sao của `orders.events.qq`**. Khi A và B đều down, **không thể giả định D/E tự tiếp quản queue**. Muốn D/E trở thành members của queue phải có **membership management** hợp lệ, khi queue còn quorum. Một số RabbitMQ releases hỗ trợ *Continuous Membership Reconciliation* (CMR) khi cấu hình; đừng nhầm nó với tự động sao chép mọi queue lên mọi node mới.

### Ba khái niệm nhất thiết phải phân biệt

| Khái niệm | Phạm vi | Câu hỏi cần trả lời |
| --- | --- | --- |
| **RabbitMQ cluster membership** | Những RabbitMQ nodes tham gia cluster | Node nào online và nhìn thấy nhau? |
| **Quorum queue membership** | Danh sách Raft members của *một queue* | Queue Q có bản sao trên những node nào? |
| **Quorum queue leader** | Một member được bầu làm leader của *một queue* | Node nào đang điều phối thay đổi trạng thái Q? |

Một node RabbitMQ có thể đồng thời là leader của queue A, follower của queue B và **không là member** của queue C. Không có một “global queue leader” duy nhất điều phối mọi quorum queues trong cluster.

### Queue operations đi tới leader thế nào?

Producer có thể mở TCP connection đến Node C trong khi leader nằm ở A. RabbitMQ **định tuyến operations đến queue leader** bên trong cluster theo cách client không cần tự chọn địa chỉ leader để publish/consume. Consumer cũng có thể kết nối tới một node không chứa leader. Tuy vậy:

- Node nơi client đang kết nối **vẫn là một điểm lỗi của TCP connection đó**.
- Nếu node C dừng, producer/consumer kết nối tới C phải **reconnect/recover**, ngay cả khi queue leader trên A không thay đổi.
- Nếu leader A dừng nhưng client vẫn kết nối B, operations có thể bị gián đoạn trong lúc bầu leader rồi tiếp tục qua leader mới.
- Vì vậy **cluster routing minh bạch không đồng nghĩa client connection tự miễn nhiễm với node failure**.

## 3. Raft leader và follower làm gì?

Raft là thuật toán đồng thuận dùng trong quorum queue để đồng bộ trạng thái. Các khái niệm:

- **Leader:** member nhận và điều phối các thay đổi trạng thái queue, ghi log và sao chép sang followers.
- **Follower:** duy trì bản sao log/trạng thái; phản hồi các bản ghi và thông tin bầu cử.
- **Raft term:** giai đoạn bầu cử/leader logic; khi bầu cử mới có thể tăng term. Term không phải số thứ tự message business.
- **Committed entry:** thay đổi đã đạt điều kiện đồng thuận theo Raft; dữ liệu được sao chép an toàn theo yêu cầu đa số.
- **Majority/quorum:** số member tối thiểu cùng tham gia để tiếp tục xử lý an toàn.
- **Membership configuration:** thành viên nào có quyền tham gia bầu cử/replication cho queue.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant L as Node A / leader
    participant B as Node B / follower
    participant C as Node C / follower
    P->>L: basic.publish(Event E)
    L->>L: Append Raft log entry
    L->>B: Replicate entry E
    L->>C: Replicate entry E
    B-->>L: Follower acknowledgement
    Note over L,B: Leader + B = majority 2/3
    L->>L: Commit entry theo Raft semantics
    L-->>P: Publisher confirm ACK
    C-->>L: Catch up / acknowledgement sau
```

Sơ đồ đơn giản hóa nhiều chi tiết storage/consensus, nhưng cho thấy **không đòi mọi follower phải phản hồi trước khi queue có thể commit**. Với nhóm 3 thành viên, **leader + một follower** có thể tạo majority. Nếu C chậm/down, queue vẫn có thể tiếp tục khi A và B khỏe.

**Publisher confirm ACK** chứng minh broker đã xác nhận lần publish theo queue semantics; nó **không** chứng minh subscriber đã chạy nghiệp vụ, cũng không có nghĩa message sẽ tồn tại vĩnh viễn (TTL, ACK, delete/purge, giới hạn và hỏng vượt khả năng chịu lỗi vẫn có thể thay đổi lifecycle).

### Vì sao cần majority?

Đa số giúp ngăn hai nhóm rời nhau **cùng commit những lịch sử xung đột**. Hai tập con đều có **quá nửa của cùng cấu hình thành viên** không thể hoàn toàn rời nhau: chúng phải có ít nhất một member chung. Đây là nền tảng cho safety khi leader chuyển quyền.

## 4. Công thức quorum và số node chịu lỗi

Với `N` thành viên của **một quorum queue**:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Số members có thể không khả dụng mà queue vẫn còn majority:

\[
\operatorname{toleratedUnavailable}(N)
=N-\operatorname{majority}(N)
=\left\lfloor\frac{N-1}{2}\right\rfloor
\]

| Số members của queue | Majority cần online | Có thể chịu tối đa | Nhận xét |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Không có HA |
| 2 | 2 | 0 | Hai thành viên **không chịu được một node down** |
| 3 | 2 | 1 | Cấu hình HA thường dùng |
| 4 | 3 | 1 | Không tăng số lỗi chịu được so với nhóm 3 |
| 5 | 3 | 2 | Chịu được hai members không khả dụng, chi phí cao hơn |
| 7 | 4 | 3 | Tốn thêm storage/network/consensus, cần capacity planning |

Trong thực tế quorum queues được thiết kế chủ yếu với nhóm lẻ như **3 hoặc 5** để tránh chi phí member chẵn không tăng ngưỡng chịu lỗi. Một RabbitMQ cluster có 5 node, nhưng queue Q chỉ có 3 members thì **Q vẫn chịu tối đa một member down** khi không có membership change.

### Ví dụ quan trọng: ba node nhưng chỉ còn một

```text
Queue Q members: A, B, C (majority=2)

T0: A=LEADER, B=FOLLOWER, C=FOLLOWER
T1: A down       -> B+C tạo majority, bầu leader mới
T2: B down nữa   -> chỉ C online, KHÔNG có quorum
T3: A trở lại    -> A+C tạo majority, queue có thể phục hồi
```

Ở T2, C có thể vẫn chạy RabbitMQ service và các queues khác trên node C vẫn hoạt động. **Nhưng queue Q không thể tiếp tục xử lý an toàn** vì thiếu majority. **Không được chạy force-reset/force-boot/delete/redeclare để “lấy lại queue” khi chưa có kế hoạch khôi phục và đánh giá nguy cơ mất dữ liệu**.

## 5. Bầu leader lúc tạo queue khác bầu lại khi lỗi

### 5.1. Vị trí leader ban đầu

Khi một quorum queue mới được khai báo, RabbitMQ chọn nhóm members trên các nodes có thể dùng và chọn **initial leader** theo leader locator. Cấu hình phổ biến:

- `queue-leader-locator=client-local`: ưu tiên node nơi client khai báo queue đang kết nối (mặc định theo tài liệu hiện hành, khi node đó là member).
- `queue-leader-locator=balanced`: cân bằng leader placement theo cluster/queue workload dựa trên chiến lược của release.

Có thể thiết lập qua **policy** `queue-leader-locator` hoặc cấu hình `queue_leader_locator`; queue argument `x-queue-leader-locator` cũng được hỗ trợ nhưng policy linh hoạt hơn. Đây là **quy tắc chọn initial leader**, **không phải lệnh luôn ép leader nằm ở node đó suốt đời queue**.

### 5.2. Bầu lại khi leader mất

Khi leader hiện tại không còn liên lạc/hoạt động:

1. Followers quan sát việc leader không còn khả dụng theo cơ chế Raft failure detection.
2. Một member đủ điều kiện tìm cách trở thành leader cho một term mới.
3. Các members trao đổi votes, kiểm tra log và trạng thái term để tránh bầu thành viên không đủ điều kiện.
4. Candidate giành được **majority** mới có thể trở thành leader.
5. Leader mới tiếp tục điều phối queue operations từ log/trạng thái đã được Raft chấp thuận.
6. Followers quay lại sau lỗi sẽ **bắt kịp phần log thiếu**, không cần diễn giải đây là copy lại toàn bộ queue mọi lần.

**Không cố định “B luôn là leader mới”**. Ai thắng bầu cử phụ thuộc Raft election, tình trạng log, timing và việc các members còn liên lạc được không.

```mermaid
sequenceDiagram
    participant P as Publisher connected B
    participant A as A / old leader
    participant B as B / follower
    participant C as C / follower
    Note over A,C: Queue có 3 members; majority=2
    A--xB: Node A down / không phản hồi
    B->>C: Request vote for new term
    C-->>B: Grant vote (eligible log/term)
    Note over B,C: B đạt 2/3 votes và làm leader
    P->>B: Retry publish attempt (same eventId)
    B->>C: Replicate new entry
    C-->>B: Acknowledge
    B-->>P: Confirm ACK
    Note over P,C: Old in-flight publish outcome có thể UNKNOWN
```

### Không hứa leader election hoàn tất tức thì

Các hệ thống có failure detector, network latency, scheduler, disk I/O và election timeouts. Sự cố có thể tạo **một khoảng không khả dụng ngắn hoặc dài** trước khi leader mới nhận operations. Tài liệu không đưa ra một SLA cứng “luôn bầu xong trong 1 giây” cho mọi hạ tầng. Cần đo bằng lab có cùng storage/network/queue load và có timeout/retry budgets phía client.

### Raft election không phải failover của process ứng dụng

RabbitMQ bầu leader mới cho queue Q **không tự dời TCP connection** của một Java/Spring publisher đang kết nối tới node vừa dừng. Client library/container cần **automatic connection recovery, address list, heartbeat, reconnect/backoff**; ứng dụng còn cần xử lý publisher confirms chưa biết kết quả và consumer redeliveries.

## 6. Bốn tình huống khi một node dừng

Giả sử queue có members `A, B, C`; A là leader.

| Tình huống | Số members của queue còn liên lạc | Có majority? | Leader election? | Mức tác động |
| --- | --- | --- | --- | --- |
| **C (follower) dừng** | A+B = 2/3 | Có | Thường **không cần**, A vẫn là leader | Queue có thể tiếp tục; mất dự phòng tạm thời |
| **A (leader) dừng** | B+C = 2/3 | Có | **Có**, B hoặc C trở thành leader | Gián đoạn trong khi bầu; client recovery/UNKNOWN |
| **A và B cùng dừng** | C = 1/3 | Không | **Không thể bầu leader hợp lệ** | Queue không sẵn sàng cho state changes |
| **B (follower) dừng, sau đó A dừng** | C = 1/3 | Không | Không đủ votes | Maintenance thứ hai vượt failure budget |

Điều quan trọng: **mất follower khác với mất leader**, nhưng dù queue còn leader A sau khi B dừng, **failure budget đã tiêu hết**. Cần khôi phục B hoặc bổ sung member hợp lệ trước khi thực hiện maintenance tiếp theo.

### Khi follower dừng

```text
T0: A leader, B/C followers, quorum=2/3.
T1: C down.
T2: A gửi entry tới B, A+B=majority.
T3: Publisher vẫn có thể nhận confirm; throughput/latency
    phụ thuộc tài nguyên A/B và tình trạng replication.
T4: C lên lại, log C bắt kịp leader theo Raft.
```

Không nhất thiết có visible failover cho queue **vì leader chưa hề rời đi**. Nhưng nếu publisher/consumer **đang mở connection tới node C**, client vẫn bị mất connection và phải reconnect qua node còn sống. Đây là hai loại tác động khác nhau: **queue leadership** và **client connection endpoint**.

### Khi leader dừng

```text
T0: A leader, B/C followers.
T1: A down, những operations đang in flight có thể timeout.
T2: B/C phát hiện leader không khả dụng; election diễn ra.
T3: Giả sử B được bầu, B+C đạt quorum.
T4: Producers retry theo chính sách, consumers reconnect/recover.
T5: A trở lại: A không tự giành lại leader;
    A là member có thể trở thành follower và catch up.
```

**Đừng giả định leader cũ trở lại sẽ lập tức “failback”**. Raft term/leader hiện hành quyết định vai trò; tự chuyển qua lại chỉ để trả leader về A có thể tạo thêm một lần gián đoạn không cần thiết.

## 7. Network partition: cluster còn chạy nhưng một queue vẫn có thể không dùng được

Giả sử A không liên lạc được B/C do một network partition:

```mermaid
flowchart TB
    subgraph MIN["Partition nhỏ: 1/3 member"]
        A["A / leader cũ mất kết nối"]
    end
    subgraph MAJ["Partition lớn: 2/3 members"]
        B["B"]
        C["C"]
        B <-->|"Raft votes & replication"| C
    end
    A -.->|"Partition: không liên lạc"| B
    A -.->|"Partition: không liên lạc"| C
    MAJ --> NEW["B hoặc C được bầu leader"]
    MIN --> NO["Không thể commit state changes an toàn"]
```

Với queue Q=`A,B,C`:

- Phía **B+C** có majority và có thể bầu leader.
- Phía **A** không đạt majority. A có thể vẫn sống, còn disk và phục vụ những chức năng khác, nhưng **không thể tiếp tục commit queue Q an toàn chỉ vì trước đó là leader**.
- Publisher nối tới A có thể tiếp tục giữ TCP connection mà không nhận được queue confirms/operations hoàn tất như kỳ vọng, hoặc gặp lỗi khi broker phát hiện partition. **Không coi TCP connected là bằng chứng quorum queue healthy**.
- Khi partition được sửa, các members có thể đồng bộ log theo Raft; bản ghi **chưa committed** ở phía minority không phải là message đã được broker xác nhận an toàn.

### Vì sao không có split-brain commit?

Raft yêu cầu majority của cùng membership để commit. Không thể vừa có A (1/3) và B+C (2/3) **cùng là majority**. Vì vậy hai phía không được độc lập xác nhận những lịch sử message xung đột là committed như hai leader hợp lệ.

**Safety được ưu tiên hơn availability ở phía minority.** Đây là hành vi thiết kế, không phải lỗi RabbitMQ cần chữa bằng cách ép node minority nhận publish.

### 5 thành viên, partition 3+2

Nếu queue có members A–E, majority=3:

- Nhóm 3 có thể bầu leader/tiếp tục khi đủ kết nối và tài nguyên.
- Nhóm 2 không đủ majority để commit.
- Nếu hạ thêm một member trong nhóm 3 mà không phục hồi connectivity, không còn majority.

Không suy rằng có 5 RabbitMQ **cluster** nodes thì mỗi queue chịu được partition 3+2; phải xác nhận queue ấy **thật sự có 5 quorum members**, không phải mặc định 3.

## 8. Publisher gửi message đúng lúc leader thay đổi

Một message E có thể ở những trạng thái khác nhau khi A dừng:

| Trạng thái producer quan sát được | Ý nghĩa | Phản ứng |
| --- | --- | --- |
| **Confirm ACK đã đến producer** | Broker đã xác nhận lần publish theo quorum queue semantics | Giữ bằng chứng; không suy subscriber đã xử lý |
| **Confirm NACK** | Broker không chấp nhận trách nhiệm publish attempt | Retry có backoff/điều tra error; giữ event ID |
| **`basic.return` vì `mandatory=true`** | Publish gốc không route tới queue nào | Sửa topology, không đánh dấu thành công chỉ vì confirm ACK |
| **Timeout chờ confirm** | Có thể broker đã nhận và commit nhưng ACK mất | **UNKNOWN**, không đánh dấu “chắc chắn chưa gửi” |
| **Connection/channel đóng** | Những outstanding publishes có thể có kết quả không rõ | Reconnect, phát lại từ outbox với cùng event ID |
| **Publisher blocked** | Broker bị resource alarm/backpressure | Giảm rate, xử lý blocked connection và retry phù hợp |

### Cửa sổ UNKNOWN

```mermaid
sequenceDiagram
    participant P as Producer + Outbox
    participant A as A / Old leader
    participant C as C / Follower
    participant B as B / New leader
    participant S as Subscriber
    P->>A: publish(eventId=evt-1001)
    A->>C: Replicate & commit possible
    A--xP: Confirm ACK lost / TCP down
    Note over P: Outcome UNKNOWN
    B->>B: Được bầu khi đủ quorum
    P->>B: Retry SAME eventId (new attemptId)
    B->>C: Replicate retry attempt
    B-->>P: Confirm ACK
    B->>S: evt-1001 (có thể trùng)
    S->>S: Idempotent commit/dedup
```

Nếu lần đầu thực ra đã committed, lần retry có thể đưa thêm một **bản message cùng event nghiệp vụ** vào queue. Quorum queue không tự xóa business duplicate được tạo bởi hai publish attempts khác nhau.

**Không sinh event ID mới chỉ để retry publish**. Dùng stable `eventId`/`idempotencyKey`, thay `attemptId` nếu cần audit. Consumer phải chống trùng bằng `(subscriber,eventId)` hoặc business operation key và chỉ ACK sau business transaction.

### Confirm ACK cũng có phạm vi

Publisher confirm ACK cho quorum queue có ý nghĩa về việc RabbitMQ đã **nhận và sao chép bền vững theo consensus** theo semantics của queue. Nó không có nghĩa:

- Email/HTTP/DB của consumer đã xử lý.
- Message sẽ không bị TTL expire, quorum delivery limit, policy drop/delete/purge.
- Toàn bộ cluster có thể mất **bất kỳ số node nào** mà dữ liệu vẫn an toàn.
- Mọi subscriber queue trong fanout đã xử lý event.
- Producer không thể nhận duplicate do trước đó kết quả UNKNOWN.

Tách các chỉ số **publisher confirmed**, **consumer committed** và **business completed** để không gắn kết quả RabbitMQ quá phạm vi.

## 9. Consumer ACK khi leader thay đổi

Consumer có thể đã nhận E, commit DB rồi gửi `basic.ack`, đúng lúc connection qua node A bị ngắt. Có ít nhất hai kết quả:

1. ACK đã được broker xử lý → message được loại khỏi trạng thái cần giao.
2. ACK không tới broker → message có thể được **redeliver** cho consumer sau recovery.

Trong cả hai tình huống, business DB đã commit. Nếu consumer chạy side effect lần nữa mà không kiểm tra event ID, **đơn hàng có thể được ghi hai lần, gửi hai email hoặc tính hai khoản phí**.

### Phòng thủ đúng: ACK sau commit idempotent

```mermaid
flowchart TD
    DELIVER["basic.deliver(eventId)"] --> DB["Begin subscriber DB transaction"]
    DB --> KNOWN{"eventId đã xử lý?"}
    KNOWN -->|"Đúng, cùng payload/version"| DUP["Commit no-op"]
    KNOWN -->|"Chưa"| APPLY["Apply business changes + insert processed_event"]
    APPLY --> COMMIT["Commit DB transaction"]
    DUP --> ACK["basic.ack"]
    COMMIT --> ACK
    ACK -.->|"Connection/leader fail; ACK UNKNOWN"| REDELIVER["Message có thể redeliver"]
    REDELIVER --> DELIVER
```

**Business idempotency** phải được đặt tại nơi side effect được commit, ví dụ unique key trong subscriber database:

```sql
CREATE TABLE processed_events (
    subscriber_name TEXT NOT NULL,
    event_id        UUID NOT NULL,
    processed_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscriber_name, event_id)
);
```

Một transaction ví dụ:

```text
BEGIN;
  INSERT processed_events(subscriber,eventId)
  ON CONFLICT DO NOTHING;
  IF inserted:
    UPDATE business_projection ...
COMMIT;

ONLY AFTER COMMIT:
  basic.ack(deliveryTag,false)
```

Nếu transaction rollback, không ACK message như đã hoàn thành. Nếu HTTP side effect nằm **ngoài DB**, unique key trên DB thôi chưa đủ; nên dùng provider idempotency key hoặc consumer outbox/reconciliation.

### Những giới hạn khác ở thời điểm failover

- AMQP `deliveryTag` thuộc **một channel cụ thể**. Sau khi reconnect/recreate channel, không gửi ACK dựa trên tag cũ.
- `redelivered=true` không phải bộ đếm retry đầy đủ hay chứng minh side effect chưa xảy ra.
- Consumer `prefetch` chỉ giới hạn **unacked deliveries**, không ngăn duplicate/redelivery sau failover.
- Consumer đang đọc từ node down phải **được kết nối lại**; SAC hoặc competing consumer failover không cứu những callback đã crash giữa business transaction.
- Requeue/poison message xử lý theo policy/delivery limit của quorum queue có thể ảnh hưởng thứ tự quan sát; nếu nghiệp vụ cần per-aggregate strict ordering, thêm sequence gate ở subscriber.

## 10. Ordering khi leader chuyển đổi

Raft giữ một lịch sử committed queue state nhất quán khi quorum còn, nhưng điều đó **không có nghĩa business effects của nhiều consumers tự commit theo một thứ tự cố định**.

Tình huống:

```text
Producer:
  publish E1 rồi nhận confirm ACK
  publish E2 rồi nhận confirm ACK

Queue:
  E1 rồi E2 theo thứ tự được broker chấp nhận.

Consumers:
  Consumer X nhận E1, xử lý chậm.
  Consumer Y nhận E2, DB commit sớm hơn.

Kết quả:
  Business side effects có thể là E2 trước E1.
```

Nếu có nhiều consumers/prefetch cao, logic async, retries hoặc dead-lettering, thứ tự business commit có thể khác thứ tự enqueue. Khi cần strict order theo aggregate:

- Producer/relay dùng **per-aggregate eventSequence** và publish lần lượt theo key.
- Route cùng aggregate đến cùng **ordering lane/partition**.
- Dùng một active consumer hoặc controlled sequential execution mỗi lane khi phù hợp.
- **Consumer kiểm tra expected sequence và processed_event** trong DB transaction.
- Khi E3 đến trước E2, **không apply E3**; lưu durable gap inbox hoặc pause lane để replay E2.

**Leader election không tự phá bảo đảm Raft consensus**, nhưng các retries/outcomes UNKNOWN và consumer concurrency vẫn làm **ứng dụng** thấy bản trùng hoặc thay đổi thứ tự xử lý. Chỉ đặt queue type `quorum` không đủ cho exactly-once hay strict per-business-key processing.

## 11. Leader rebalance khác thêm/bớt members

Hai thao tác quản trị thường bị nhầm:

| Thao tác | Thay đổi gì? | Không làm gì? |
| --- | --- | --- |
| **Leader rebalance / transfer** | Phân bố lại vai trò **leader** giữa những members hiện có | **Không** thêm node mới vào Raft group, không tăng số replicas |
| **Add member / grow** | Thêm **replica** của queue trên node chưa là member | Không bảo đảm leader sẽ chuyển đến node mới |
| **Delete member / shrink** | Bỏ một member theo quy trình consensus | Không tương đương dừng node mà không chuẩn bị |
| **Node maintenance drain** | Rút client connections, chuyển leader khỏi node khi có thể, ngăn vai trò mới theo cơ chế maintenance | Không tự tăng group size hay chữa thiếu quorum |
| **Continuous Membership Reconciliation (CMR)** | Nếu được bật/cấu hình, có thể phát triển membership tới target size | Không thay cho quản lý member bị mất vĩnh viễn trong mọi tình huống |

Ví dụ queue có members A/B/C và leader A. Rebalance leader sang B → **vẫn chỉ có A/B/C**. Nếu C hỏng, việc chuyển leader từ A sang B **không tạo member mới trên node D**, nên queue vẫn chỉ chịu được một member không khả dụng.

### Vì sao rebalance leader?

Sau rolling restart/upgrade, nhiều queue leaders có thể tập trung trên một node, làm node đó chịu phần lớn công việc:

- Raft coordination và network replication.
- Publisher ingress và confirms.
- Delivery/ACK bookkeeping và queue state operations.
- CPU, RAM, disk I/O và network traffic.

Phân bố leader đều hơn có thể giảm hotspot. Tuy nhiên rebalance có thể khiến một số queues **tạm gián đoạn** khi chuyển quyền; nên làm trong maintenance window có giám sát, không mặc định “không tác động client”.

### Lệnh rebalance trong lab

```bash
# XEM trước trạng thái các quorum queues trong vhost lab.
rabbitmq-queues quorum_status --vhost / "orders.events.qq"

# Chỉ trên CLUSTER LAB hoặc theo change approval:
# Cân bằng leader của các quorum queues, không đổi members.
rabbitmq-queues rebalance quorum

# Một số releases hỗ trợ chọn theo pattern.
rabbitmq-queues rebalance quorum --queue-pattern "orders.*"
```

Các thao tác này có phạm vi theo filter và release; `rebalance quorum` không phải lệnh “bắt buộc chuyển chính queue Q đến node B”. Muốn chọn/khóa chính xác target và khả năng hỗ trợ, hãy xem [Quorum Queues — Rebalancing Leaders](https://www.rabbitmq.com/docs/quorum-queues#rebalancing-members) của RabbitMQ version đang chạy.

### Initial leader locator

```bash
# Ví dụ chính sách CHỈ DÀNH CHO LAB, áp dụng cho những queues
# được khai báo theo pattern tương ứng.
rabbitmqctl set_policy -p / lab_leader_locator \
  '^lab\.orders\.' \
  '{"queue-leader-locator":"balanced"}' \
  --apply-to queues
```

Policy leader locator thường ảnh hưởng việc chọn **initial leader khi tạo queue**, không phải bằng chứng các queues đang tồn tại sẽ tự di chuyển leader ngay. Và **`balanced` nghĩa là cân theo thuật toán placement của RabbitMQ**, không phải bảo đảm mọi node sẽ có số leader bằng nhau mọi thời điểm.

## 12. Membership: khi thêm node mới, queue có tự tạo replica không?

Giả sử cluster có A/B/C và Q có members trên A/B/C. Operator thêm node D:

```text
RabbitMQ cluster: A, B, C, D
Queue Q members: A, B, C
Queue Q leader:  B

Node D được thêm vào cluster
  ≠ Q tự có replica mới ở D
  ≠ Q tự tăng từ 3 lên 4 members
  ≠ Q tự có khả năng chịu 2 node failure
```

Mặc định, việc thêm RabbitMQ cluster node **không tự tạo mọi quorum queue replica trên node đó**. Operator phải dùng **membership commands** hoặc cơ chế CMR được cấu hình chính xác. Nếu node B phải rút vĩnh viễn, quy trình an toàn thường là **thêm một member trên D trước**, xác nhận D đã đồng bộ/online, rồi **bỏ B theo thay đổi membership được hỗ trợ**, khi queue vẫn có quorum.

### CLI tham khảo

```bash
# Thao tác ĐỌC thông tin:
rabbitmq-queues quorum_status --vhost / "orders.events.qq"
rabbitmqctl list_queues -p / name type leader members online

# Các thao tác THAY ĐỔI membership: chỉ thực hiện có kế hoạch,
# khi queue còn quorum và trên môi trường được ủy quyền.
rabbitmq-queues add_member --vhost / "orders.events.qq" rabbit@nodeD
rabbitmq-queues delete_member --vhost / "orders.events.qq" rabbit@nodeB
```

Đây không phải checklist để chạy liên tiếp trong production. Phải xác minh **actual node name, member count, replication health, disk capacity, locality, queue load** trước từng bước. Thêm member có thể làm Raft phải sao chép thêm log và storage; xóa member nhầm có thể giảm failure tolerance.

### Continuous Membership Reconciliation không phải phép màu

Các release hiện đại hỗ trợ CMR nếu bật/configured `target-group-size` hoặc lựa chọn tương ứng. Khi đó leader có thể cố gắng phát triển nhóm member đến target size trên những nodes hợp lệ. Nhưng:

- CMR **không cho phép một queue thiếu majority tự commit membership changes**.
- Node bị mất vĩnh viễn có thể vẫn cần operator xóa/thay membership theo tài liệu.
- Phải kiểm tra effective configuration và kết quả thực tế, không chỉ thấy cluster có thêm node.
- Quá trình catch-up replica mới có chi phí I/O/network và không nên diễn ra đồng thời vô hạn.

### Group size và placement

Khi tạo queue, `x-quorum-initial-group-size` cho phép yêu cầu số member ban đầu. Mặc định thường **3**. Trong cluster 5 node, khai báo một queue với group size=3 thường để **hai node không lưu bản sao của queue ấy**.

Trên RabbitMQ **4.4+**, có tính năng **availability-zone-aware member placement** bằng node tags và `member-placement-tag` theo tài liệu; nó giúp giảm khả năng mọi replicas đặt cùng AZ khi cluster có nhiều nodes/zones. Không nên cho rằng chỉ vì có 3 Kubernetes pods là đã có 3 failure domains độc lập: scheduler có thể đặt chúng cùng worker node, storage zone hoặc rack.

## 13. Maintenance mode: chuyển leader trước khi dừng node

RabbitMQ hỗ trợ chế độ maintenance để giảm gián đoạn khi nâng cấp:

1. Ngăn node nhận **client connections mới**.
2. Đóng những client connections đang có để applications reconnect qua nodes khác.
3. Chuyển các queue leaders khỏi node **khi có thể và an toàn**.
4. Ngăn node được bầu làm leader mới khi đang ở maintenance.
5. Cho phép operator dừng, nâng cấp và khởi động lại node.

### Quy trình khuyến nghị cho rolling restart

**Trước maintenance:**

- Kiểm tra `rabbitmqctl cluster_status`: có members nào đang down/partition không?
- Kiểm tra **từng quorum queue có replica trên node mục tiêu** và số members còn online.
- Chạy phép kiểm tra node sắp dừng có **quorum-critical** không.
- Xác minh cả cluster hiện còn **dư ít nhất một thành viên so với minimum quorum** cho các queues liên quan.
- Kiểm tra disk space, raft log health, lagging followers, resource alarms, broker release upgrade compatibility.
- Đảm bảo client publishers/consumers có danh sách endpoints và auto-recovery, không hardcode một node.
- Có người theo dõi confirms, connection recovery, queue availability và business backlog.

**Trong maintenance:**

```bash
# Trên NODE SẮP DỪNG, kiểm tra xem dừng nó có làm
# bất kỳ quorum queue/stream nào mất majority không.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Chỉ khi đã được ủy quyền và kiểm tra PASS:
# đưa node này vào maintenance mode.
rabbitmq-upgrade drain

# Xem trạng thái node/cluster sau drain:
rabbitmqctl cluster_status

# Operator mới dừng/upgrade/restart node theo runbook môi trường.
# Không tự stop toàn bộ cluster.
```

Một số release cung cấp `rabbitmq-upgrade await_online_quorum_plus_one` để chặn quá trình dừng node cho tới khi cluster đủ an toàn, phù hợp quy trình automation/Operator. Cần xác minh phiên bản và ý nghĩa exit code; **không bỏ qua health check non-zero**.

**Sau maintenance:**

1. Node khởi động lại, reconnect cluster, ra khỏi maintenance theo semantics release.
2. Members cũ của quorum queues bắt kịp Raft log.
3. Xác nhận queue còn majority, leader và followers online; kiểm tra publisher confirms, delivery, consumer ACK.
4. Nếu quá trình drain bị hủy **mà không restart**, `rabbitmq-upgrade revive` có thể đưa node về trạng thái thường theo tài liệu; không chạy vô điều kiện nếu đang trong giữa maintenance.
5. Chỉ tiếp tục dừng node tiếp theo sau khi queue health và replication đã phục hồi.
6. Có thể cân nhắc rebalance leader **sau** rolling maintenance khi cluster ổn định, không bắt buộc phải làm ngay trong thời điểm nhạy cảm.

### Vì sao dừng một node thứ hai có thể gây outage?

Nếu Q có A/B/C, C đang down vì disk error, majority hiện chỉ còn A+B. Operator dừng B để upgrade:

\[
\operatorname{onlineMembers}(Q)=1 < \operatorname{majority}(3)=2
\]

Queue Q sẽ **không còn khả năng xử lý an toàn**. Đối với một đơn hàng quan trọng, publish attempts có thể timeout/UNKNOWN, subscriber bị gián đoạn. Health check quorum-critical tồn tại để cảnh báo loại rủi ro này trước khi operator dừng node.

**Dừng từng node là cần thiết nhưng chưa đủ**: phải xác minh hệ thống đã thật sự **phục hồi online quorum** giữa hai lần dừng, không chỉ thấy container cũ đã “Running”.

## 14. Khi node quay lại: có tự trở thành leader cũ không?

Không. Nếu B đã được bầu leader sau khi A down, A trở lại sẽ tiếp tục tham gia với vai trò follower nếu election/term hiện hành quyết định như vậy. Raft cho phép bản sao phục hồi log bằng cách **tiếp tục từ trạng thái đã lưu**, không nhất thiết copy toàn bộ queue mỗi lần restart.

Nếu node A bị mất disk hoàn toàn hoặc được thay bằng node mới:

- **Không coi A “đã trở lại”** chỉ vì một RabbitMQ process dùng cùng hostname khởi động.
- Cần phân biệt mất member data và mất process tạm thời; việc restore/rejoin/membership change phụ thuộc release và backup strategy.
- Các thành viên còn majority sẽ điều phối việc khôi phục/đổi membership theo consensus.
- Nếu **không còn majority**, không có leader hợp lệ để tự thay membership; đây là incident nghiêm trọng cần quy trình phục hồi chính thức.

Không tự chạy `force_boot`, `reset`, `forget_cluster_node`, delete queue hoặc copy Raft data directories bằng tay chỉ để “thấy leader”. Các thao tác đó có thể bỏ qua consensus, gây mất dữ liệu đã từng được confirm hoặc tạo trạng thái cluster không nhất quán. Phải xem hướng dẫn disaster recovery đúng phiên bản, lưu chứng cứ và có phê duyệt rủi ro.

## 15. Vì sao leader placement không đồng nghĩa availability-zone safety?

Xét cluster 6 nodes thuộc 2 AZ:

```text
AZ-1: node A, B, C
AZ-2: node D, E, F

Queue Q group size = 3

Trường hợp không chọn member placement:
  Q members = A, B, C (cùng AZ-1)
  Nếu AZ-1 outage -> Q mất cả 3 members.

Trường hợp thiết kế phân bố:
  Q members = A, D, E (1 ở AZ-1, 2 ở AZ-2)
  Nếu AZ-1 outage -> D+E còn majority.
  Nếu AZ-2 outage -> chỉ A, Q mất quorum.
```

Số 3 replicas **không tự tạo độ bền đa AZ theo mọi hướng**. Muốn chịu được toàn bộ mất một AZ một cách đối xứng, phải đánh giá số AZ/failure domains, group size, member placement, quorum majority và latency network; không có lựa chọn miễn phí vừa bảo đảm latency thấp vừa chịu mọi partition.

Với RabbitMQ 4.4+, có thể cấu hình node tags AZ và chính sách placement phù hợp. Trên những phiên bản cũ, cần thiết kế và kiểm chứng node-to-member mapping bằng công cụ vận hành. **Không dùng một node trong mỗi AZ rồi kết luận cluster có HA**, nhất là khi chỉ có hai AZ và quorum majority có thể nằm lệch một bên.

### Leader có thể được đặt xa producer không?

Được. Producer kết nối node gần mình nhưng queue leader nằm ở AZ khác → RabbitMQ chuyển operations tới leader; network latency và Raft replication tới majority ảnh hưởng publish confirm latency. `queue-leader-locator=client-local` có thể tối ưu một số workload lúc tạo queue, nhưng không đảm bảo leader mãi nằm cùng AZ/client và không thay thế latency/capacity benchmarking.

## 16. Java Client: khai báo quorum queue và kết nối tới nhiều nodes

Đây là ví dụ dành cho **cluster lab đã có ba node A/B/C** và vhost/permissions được cấu hình. Nó **không tự tạo RabbitMQ cluster**, mà chỉ khai báo queue type quorum rồi publish một message synthetic.

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QuorumFailoverPublisherLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setRequestedHeartbeat(20);
        factory.setConnectionTimeout(10_000);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        // Lab DNS: thay bằng endpoints thật của cluster thử nghiệm.
        List<Address> addresses = List.of(
                new Address("rmq-a", 5672),
                new Address("rmq-b", 5672),
                new Address("rmq-c", 5672));

        String exchange = "orders.failover.lab.ex";
        String queue = "orders.failover.lab.qq";
        String key = "orders.created";
        String dlx = "orders.failover.lab.dlx";
        String failedQueue = "orders.failover.lab.failed";
        String eventId = "evt-" + UUID.randomUUID();

        try (Connection connection =
                     factory.newConnection(addresses);
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare(
                    dlx, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    failedQueue, true, false, false, null);
            channel.queueBind(failedQueue, dlx, "failed");

            channel.queueDeclare(
                    queue,
                    true,  // durable
                    false, // non-exclusive
                    false, // non-auto-delete
                    Map.of(
                            "x-queue-type", "quorum",
                            "x-quorum-initial-group-size", 3,
                            "x-dead-letter-exchange", dlx,
                            "x-dead-letter-routing-key", "failed"));
            channel.queueBind(queue, exchange, key);

            channel.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(
                    (replyCode, replyText, ex, routingKey, props, body) ->
                            returned.set(true));

            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2)
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .build();

            byte[] body = ("{\"eventId\":\"" + eventId + "\"}")
                    .getBytes(StandardCharsets.UTF_8);

            try {
                // Chỉ một publish outstanding trên channel trong lab.
                channel.basicPublish(
                        exchange, key, true, properties, body);
                boolean ack = channel.waitForConfirms(10_000L);

                if (!ack) {
                    System.err.println("Publisher confirm NACK");
                } else if (returned.get()) {
                    System.err.println("Unroutable original publish");
                } else {
                    System.out.println(
                            "Confirmed by broker: " + eventId);
                }
            } catch (Exception publishFailure) {
                // QUAN TRỌNG: timeout/connection failure chưa đủ
                // bằng chứng rằng broker không nhận message.
                System.err.println(
                        "Publish outcome UNKNOWN for " + eventId);
                // Production: giữ event trong outbox, reconnect và
                // retry CÙNG eventId theo backoff khi phù hợp.
            }
        }
    }
}
```

### Đọc ví dụ đúng phạm vi

- `x-queue-type=quorum` phải được chọn **khi queue được khai báo**. Không thể redeclare một queue classic đã tồn tại thành quorum bằng cách thay argument; cần tạo queue mới/migration.
- `x-quorum-initial-group-size=3` yêu cầu nhóm ban đầu; kết quả thực tế phụ thuộc cluster members/số nodes khả dụng ở lúc declaration. **Kiểm tra `quorum_status`**, không suy “3” chỉ từ code.
- DLX và failed queue ở đây là **topology lab** dành cho consumer error path; **dead-letter mặc định chưa là at-least-once**, nên không được tuyên bố failure path đã an toàn tuyệt đối. Với dữ liệu quan trọng, đánh giá quorum source + at-least-once DLX, overflow policy, target và nguồn replay.
- Java Client có automatic recovery nhưng **không bảo đảm mọi publish attempt được tự động replay** sau connection loss. Một application outbox/retry policy vẫn cần thiết.
- `List<Address>` cho phép client thử các endpoints khi tạo/khôi phục connection. **Không liên quan leader placement**: client kết nối tới node A không chứng minh A là leader của queue.
- `mandatory=true` và return listener kiểm tra **routing ban đầu**, không chứng minh mọi business consumer đã xử lý.
- Đoạn code dùng Java 11+ (`List.of`, `Map.of`), một channel một event nên dùng một `AtomicBoolean` cho return. **Không copy biến cờ này làm correlation chung cho hàng trăm publish outstanding**.
- Tắt node leader **trong lúc publish** để tái hiện UNKNOWN chỉ ở lab; ứng dụng production cần xử lý exception từ cả connection/channel recovery và confirm callback đúng cách.
- Khi dùng TLS, phải cấu hình hostname verification, certificates và credentials qua secret management. Không nhúng password production vào code.

### Vì sao failover không giải phóng ứng dụng khỏi retry?

Nếu A dừng sau khi đã ghi và commit E nhưng trước khi confirm tới client, Java client có thể gặp `IOException` hoặc timeout. Automatic recovery dựng lại connection/channel, **không thể làm ứng dụng biết chắc E trước đó có được committed hay không**. Không được:

```java
// Anti-pattern:
try {
    publish(orderCreated);
} catch (IOException e) {
    // Tạo eventId mới rồi gửi lại => có thể sinh 2 business events.
    publish(new OrderCreated(UUID.randomUUID(), orderId));
}
```

Thay bằng **producer outbox** lưu event ID cố định, publisher confirm correlation, trạng thái `PENDING/CONFIRMED/UNKNOWN` và consumer idempotent.

## 17. Java Client: consumer manual ACK và chống duplicate

Ví dụ contract của business store:

```java
public interface IdempotentOrderStore {
    /**
     * Atomic transaction:
     * 1) Nếu eventId đã xử lý và payload hợp lệ: no-op.
     * 2) Nếu chưa: insert processed_event + update order projection.
     * Return chỉ khi DB transaction đã COMMIT.
     */
    void applyCommitted(String eventId, byte[] payload)
            throws Exception;
}
```

Kết nối consumer:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;

public final class AckAfterCommitConsumer {
    public static void subscribe(
            Channel channel,
            IdempotentOrderStore store) throws java.io.IOException {

        channel.basicQos(10);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProperties().getMessageId();
            if (eventId == null || eventId.isBlank()) {
                // Poison message: không ACK bừa; đã xác minh
                // source queue có DLX/quarantine an toàn trong lab.
                channel.basicNack(tag, false, false);
                return;
            }

            try {
                store.applyCommitted(eventId, delivery.getBody());
            } catch (Exception processingFailure) {
                // Ví dụ: cấu hình DLX của source đã kiểm chứng.
                // Không requeue nóng vô hạn. Với production,
                // classify permanent/transient, delay, retry budget.
                channel.basicNack(tag, false, false);
                return;
            }
            // Không đặt basicAck trong try/catch business; nếu ACK
            // lỗi sau DB commit, không NACK mù lần nữa.
            channel.basicAck(tag, false);
        };

        channel.basicConsume(
                "orders.failover.lab.qq",
                false, // manual ack
                callback,
                consumerTag -> {});
    }
}
```

**Đây là ví dụ ranh giới ACK, chưa phải consumer production hoàn chỉnh.** `basicNack(...,requeue=false)` chỉ an toàn cho message quan trọng nếu **DLX được cấu hình/route đúng và transfer semantics được chấp nhận**. Với quorum source, có thể dùng at-least-once dead-lettering khi đủ điều kiện; mặc định dead-letter transfer vẫn có cửa sổ mất. Khi DB lỗi toàn cục, không nên NACK toàn bộ traffic vào DLQ vô hạn; cần pause/alert/circuit breaker. Không gắn mọi lỗi vào một nhánh retry.

### Sau recovery, ACK tag cũ có hợp lệ không?

Không. Delivery tag là định danh của **một delivery trên một channel**. Sau khi connection/channel bị thay thế trong recovery, delivery tag cũ không còn có nghĩa. Java Client có thể thực hiện một số xử lý delivery-tag/recovery nội bộ, nhưng ứng dụng **không lưu tag ở DB để ACK trên channel mới**. Khi được giao lại, nhận tag mới rồi đối chiếu **event ID**/business state.

### Điều gì xảy ra nếu consumer đang chạy khi node chết?

| Vị trí client connection | Queue leader | Node dừng | Tác động |
| --- | --- | --- | --- |
| Consumer connect A | Leader A | A | TCP mất; consumer reconnect; queue cần bầu leader mới |
| Consumer connect C | Leader A | A | TCP tới C có thể còn; queue leadership chuyển; có delivery interruption |
| Consumer connect C | Leader A | C | TCP mất; queue leader A vẫn có thể chạy; consumer reconnect |
| Consumer connect B | Leader A | C | TCP vẫn còn; queue có majority A+B; không nhất thiết bầu lại |

Ngay cả khi client tự reconnect, **callback xử lý business đang chạy trên process cũ** có thể vẫn đang gọi HTTP/DB. Phải kiểm soát stale work/idempotency, không coi queue leader failover như một distributed lock cho side effects.

## 18. Spring AMQP: topology quorum và publisher confirm

Spring AMQP có `QueueBuilder.quorum()` để khai báo queue với `x-queue-type=quorum`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderQuorumTopology {

    @Bean
    DirectExchange orderEventsExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue orderEventsQuorumQueue() {
        return QueueBuilder.durable("orders.events.qq")
                .quorum()
                .deadLetterExchange("orders.events.dlx")
                .deadLetterRoutingKey("failed")
                .build();
    }

    @Bean
    DirectExchange orderEventsDlx() {
        return new DirectExchange("orders.events.dlx", true, false);
    }

    @Bean
    Queue orderEventsFailed() {
        return QueueBuilder.durable("orders.events.failed")
                .quorum()
                .build();
    }

    @Bean
    Binding failedBinding(
            @Qualifier("orderEventsFailed") Queue queue,
            @Qualifier("orderEventsDlx") DirectExchange dlx) {
        return BindingBuilder.bind(queue)
                .to(dlx)
                .with("failed");
    }

    @Bean
    Binding orderEventsBinding(
            @Qualifier("orderEventsQuorumQueue") Queue queue,
            @Qualifier("orderEventsExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("orders.created");
    }
}
```

Đây là **topology dành cho môi trường mới/lab**. Nó có DLX và failed queue để demo consumer NACK không requeue, nhưng **DLX tồn tại chưa đồng nghĩa dead-letter transfer an toàn at-least-once**: đánh giá source quorum strategy/overflow và target quorum availability trước production. Nếu `orders.events` đã là topic exchange, khai báo lại `direct` có thể gây `PRECONDITION_FAILED`. Nếu queue `orders.events.qq` đã tồn tại classic, `.quorum()` không tự chuyển loại queue. Production nên provision topology nhất quán qua IaC/operator trước khi services khởi động.

Spring Boot kết nối nhiều endpoints (mẫu, tùy release):

```yaml
spring:
  rabbitmq:
    addresses: rmq-a:5672,rmq-b:5672,rmq-c:5672
    connection-timeout: 10s
    requested-heartbeat: 20s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 10
```

Trong production, cấu hình **TLS/secret/vhost** qua environment/secret store, không dùng anonymous/default credentials. Các thuộc tính được hỗ trợ và units có thể khác theo Spring Boot version; kiểm tra effective `ConnectionFactory` và logs ở runtime. Một địa chỉ DNS/load balancer đa node cũng có thể là lựa chọn nếu broker service được cấu hình failover, nhưng cần test endpoint health.

### Publisher Spring correlated confirms

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

@Service
public final class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public boolean publishOne(String eventId, String json)
            throws Exception {
        CorrelationData correlation = new CorrelationData(eventId);

        template.convertAndSend(
                "orders.events",
                "orders.created",
                json.getBytes(StandardCharsets.UTF_8),
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setContentType(
                            "application/json");
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

        // Confirm ACK + không returned => passed publisher checks.
        // Không chứng minh business processing.
        return confirm.isAck() && correlation.getReturned() == null;
    }
}
```

Nếu `getFuture().get(...)` timeout hoặc thread bị interrupt do failover, **không mark outbox CONFIRMED hoặc xóa event**; trạng thái gửi là UNKNOWN. Khi result `false` vì NACK/RETURNED, cũng không advance source outbox như thành công. `CorrelationData.getReturned()` cần được hỗ trợ bởi Spring AMQP release và publisher returns/madatory config; luôn test đầy đủ bằng một binding sai trên lab.

### Spring listener idempotent

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public final class OrderEventListener {
    private final IdempotentOrderStore store;

    public OrderEventListener(IdempotentOrderStore store) {
        this.store = store;
    }

    @RabbitListener(
            queues = "orders.events.qq",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String eventId = message.getMessageProperties().getMessageId();

        try {
            store.applyCommitted(eventId, message.getBody());
        } catch (Exception failure) {
            // Chỉ phù hợp nếu DLX/parking/retry đã được provision
            // và error classification cho phép; không hot requeue.
            channel.basicNack(tag, false, false);
            return;
        }
        // ACK lỗi sau commit -> outcome UNKNOWN, không NACK mù.
        channel.basicAck(tag, false); // AFTER DB COMMIT.
    }
}
```

Như Java Client, listener này chỉ minh họa **ACK sau commit**. Với Spring container `AcknowledgeMode.AUTO`, container có thể tự ACK khi method thành công hoặc reject/requeue sau exception theo error handler, nên không giống AMQP `autoAck=true`. Dùng manual mode để minh họa delivery tags ở đây, nhưng production cần xử lý **lỗi database/quarantine, retry budgets, dead-letter strategy và shutdown đúng semantics**; không dùng `catch(Exception) -> nack(false)` như policy duy nhất.

## 19. Quan sát leader/followers và tình trạng quorum thực tế

Khi một node dừng, điều quan trọng không chỉ là `rabbitmqctl cluster_status` có bao nhiêu node, mà là **mỗi queue quan trọng còn bao nhiêu member online và leader nằm ở đâu**.

### Lệnh đọc trạng thái

```bash
# Tình trạng toàn cluster và những node còn liên lạc:
rabbitmqctl cluster_status

# Trạng thái chi tiết của một quorum queue trong vhost:
rabbitmq-queues quorum_status --vhost / "orders.events.qq"

# Tổng quan các queues, type, leader và membership:
rabbitmqctl list_queues -p / \
  name type leader members online \
  messages_ready messages_unacknowledged

# Tình trạng node hiện tại:
rabbitmq-diagnostics status

# Bắt lỗi node sắp dừng sẽ làm thiếu majority:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Lệnh `quorum_status` thường cung cấp leader, members và tình trạng từng replica, giúp phân biệt **leader còn sống nhưng thiếu follower** với **leader vừa chuyển**. Tên cột/cú pháp của `list_queues` có thể thay đổi theo release, plugin management và quyền tài khoản; dùng help của phiên bản đang triển khai nếu gặp “unsupported info key”.

### Bảng tín hiệu điều tra

| Chỉ số/tín hiệu | Câu hỏi cần trả lời | Nguy cơ nếu bất thường |
| --- | --- | --- |
| **Queue leader** | Queue hiện do node nào điều phối? | Leader flapping/hotspot |
| **Queue members / online members** | Có đủ majority không? | Không thể tiếp tục publish/consume an toàn |
| **Leader changes / elections** | Có nhiều lần bầu leader trong một cửa sổ ngắn? | Network chập chờn, timeout, overload |
| **Follower lag / Raft log replication** | Replica quay lại đã bắt kịp chưa? | Chưa đủ dự phòng cho lần maintenance tiếp |
| **Node and cluster partitions** | Nodes nào thấy được nhau? | Minority mất availability |
| **Publisher confirms NACK/UNKNOWN** | Producer có biết kết quả gửi không? | Cần outbox/retry/dedup |
| **Publisher confirm p95/p99 latency** | Replication/election có chậm không? | SLO publish tăng, timeout |
| **Unconfirmed outstanding** | Có backlog publishes chưa xác nhận? | Giới hạn bộ nhớ client, tránh retry storm |
| **Connections/reconnects** | Client bị mất endpoint nào? | Consumer/publisher có bị kẹt vào node down |
| **Messages ready/unacknowledged** | Backlog/deliveries đang chờ? | Work không tiến triển hoặc ACK lost |
| **Redelivery rate** | Consumer nhận lại cùng delivery/event nhiều không? | Business duplicates nếu thiếu idempotency |
| **Consumer count/SAC state** | Có active consumer đúng partition không? | Không có handler hoặc concurrent business commits |
| **Disk/memory alarm** | Broker đang block publisher? | Failover kèm resource overload |
| **Queue leader distribution** | Có node giữ quá nhiều queue leaders? | CPU/network hotspot, failover nhiều queues cùng lúc |
| **Dead-letter forwarding errors** | Message bị reject/expire có đến DLQ không? | Default DLX at-most-once có nguy cơ mất |

**Không phải mọi tên metric có cùng API/Prometheus label trên tất cả RabbitMQ releases.** Kết hợp Management UI, Prometheus exporter, logs và CLI chính thức; ứng dụng cần thêm metrics theo `eventId`/outbox (không đưa ID vào time-series labels có cardinality lớn).

### Hai sức khỏe khác nhau

```text
Cluster health:
  3/5 RabbitMQ nodes online (A, B, C; D/E down)

Queue Q1:
  members A,B,D; online A,B -> majority 2/3 -> vẫn có thể chạy

Queue Q2:
  members C,D,E; online C -> 1/3 -> KHÔNG có quorum

=> "Cluster có 3/5 node online" không đủ để kết luận
   "mọi queue đều healthy".
```

Vì chỉ A/B/C còn online, Q1 có A+B là majority, trong khi Q2 chỉ còn C. Để hiểu đúng một tình huống cụ thể, phải **lấy mapping node online và members của từng queue thật**. Nguyên tắc bất biến là kiểm tra tập giao giữa queue members và những nodes có thể liên lạc, không chỉ đếm số node toàn cluster.

## 20. Runbook: mất leader hoặc queue không có quorum

### Trường hợp A — Leader A down, B+C còn healthy

1. Ghi nhận thời điểm outage, queue/vhost bị ảnh hưởng và nodes online.
2. Dùng `rabbitmq-queues quorum_status` để xem **leader mới** và online members.
3. Kiểm tra application reconnection/heartbeat/TCP endpoints, không chỉ RabbitMQ cluster health.
4. Kiểm tra publisher confirm latency/UNKNOWN và outbox backlog; **không xóa UNKNOWN events**.
5. Kiểm tra consumer reconnect, redelivery và business idempotency.
6. Khôi phục A, theo dõi follower catch-up; không nhất thiết chuyển leader ngược về A.
7. Khi queue ổn định, xem có cần rebalance leader nếu load nghiêng mạnh.
8. Đóng incident sau khi business completion và queue health đạt baseline.

### Trường hợp B — Mất một follower B, leader A vẫn sống

1. Queue vẫn có A+C=2/3, có thể tiếp tục operations nhưng **không còn failure budget**.
2. **Đóng băng những kế hoạch dừng A hoặc C**, kể cả rolling upgrades.
3. Kiểm tra B bị mất process, disk, network hay bị drain nhầm.
4. Nếu B quay lại với dữ liệu nguyên vẹn, theo dõi Raft log catch-up.
5. Nếu B mất vĩnh viễn, lập kế hoạch thay member khi A+C vẫn có majority; kiểm tra node thay thế có đủ storage và failure domain khác.
6. Sau khi membership được cập nhật/catch up, kiểm tra `quorum_status` mới tiếp tục bảo trì.

### Trường hợp C — Chỉ còn một member trong nhóm ba

1. Xác nhận **quorum queue membership** và mạng giữa các nodes (không đoán dựa trên lỗi TCP của một client).
2. Tạm dừng các thao tác gây thêm biến động: rolling upgrade, rebalance, delete/redeclare queue, forced membership change.
3. Giữ producer events trong **outbox/đường durable source**, bật backoff và đặt cảnh báo.
4. Ưu tiên khôi phục **một member cũ còn dữ liệu hợp lệ** hoặc network partition, theo runbook đúng release.
5. Khi hai members liên lạc được, Raft có thể tái lập majority, bầu leader và resume.
6. Đối soát publishers có outcome UNKNOWN; không gán “mất chắc” hay “đã gửi chắc” cho các attempts đó.
7. Nếu không thể khôi phục majority, cần **disaster recovery plan** với backup và đánh giá rủi ro dữ liệu đã confirm; không tự ép quorum hoặc reset.

### Trường hợp D — Network partition 2+1

1. Dùng broker logs và `rabbitmqctl cluster_status` để xác định các nhóm mạng.
2. Xác minh phía nào có majority **cho từng queue**.
3. Đảm bảo LB/DNS hướng publishers/consumers tới nodes có đường kết nối hợp lệ; tránh loop reconnect liên tục vào minority.
4. Khôi phục network, theo dõi election/replication/log catch-up.
5. Đối soát message IDs và business effects để xử lý retries/duplicates.
6. Không coi nodes bên minority “sai và có thể xóa dữ liệu” trước khi có đủ bằng chứng/đánh giá recovery.

### Trường hợp E — Leader thay đổi liên tục (flapping)

1. Xem log Raft leader election/term changes theo thời gian.
2. Kiểm tra network RTT, packet loss, latency giữa AZs, CPU scheduling, disk saturation và resource alarms.
3. Kiểm tra cluster maintenance tasks, automation drain/revive và node restarts lặp.
4. Xác minh quorum group size không quá lớn so với nhu cầu và members có phân bố failure domains phù hợp.
5. Đặt connection/network retry backoff phía client, tránh mỗi lần election tạo publish storm.
6. Fix root cause rồi theo dõi tần suất leader changes và p99 confirms trở lại baseline.

## 21. Kiểm tra dữ liệu sau failover: confirmed, UNKNOWN và consumer completion

Một incident cần đối soát **ba số liệu độc lập**:

| Cohort | Nguồn chứng cứ | Ý nghĩa |
| --- | --- | --- |
| **Business events committed** | Producer DB/outbox | Bao nhiêu business events đáng lẽ phải phát |
| **Publish attempts confirmed** | Correlated confirms + returns | Những attempts broker xác nhận hợp lệ |
| **Business events applied** | Consumer processed-event ledger/DB | Bao nhiêu effects đã commit, không trùng |

Nếu producer DB có 1.000 events, RabbitMQ nhận 990 confirmed, còn 10 UNKNOWN trong lúc leader election, **không kết luận 10 events đã mất**. Chúng có thể đã được committed nhưng confirm bị mất; relay retry cùng IDs và consumers dedup. Ngược lại, 1.000 publisher ACK **không tự chứng minh 1.000 business effects** đã hoàn thành.

### State machine producer tham khảo

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PUBLISHING: Publish eventId
    PUBLISHING --> CONFIRMED: Ack and not returned
    PUBLISHING --> NACKED: Broker NACK
    PUBLISHING --> RETURNED: Mandatory return
    PUBLISHING --> UNKNOWN: Timeout / lost connection / election
    UNKNOWN --> PUBLISHING: Retry same eventId, new attemptId
    NACKED --> PUBLISHING: Backoff then retry
    RETURNED --> PENDING: Repair topology, retry
    CONFIRMED --> [*]
```

Trong state machine, `CONFIRMED` chỉ là **điểm kết thúc của nghĩa vụ publish relay**, không phải nghiệp vụ đã hoàn tất. Subscriber cần state/applied ledger riêng; source outbox retention phải cho phép replay nếu consumer mất message do retention/dead-letter/queue operations.

## 22. Failure mode còn lại dù đã dùng quorum queue

| Sai lầm | Vì sao nguy hiểm | Phòng ngừa |
| --- | --- | --- |
| “Cluster ba node là queue nào cũng có ba replicas” | Group size/members của từng queue khác nhau | `quorum_status` trước mọi maintenance |
| “Node down thì RabbitMQ tự bầu trên node bất kỳ” | Chỉ **members của Raft group** được bầu | Quản lý membership; majority thực |
| “Follower down thì phải bầu leader mới” | Leader vẫn có thể sống | Phân biệt follower failure và leader failure |
| “Leader down thì còn follower là đủ” | 1/3 không đạt majority | Cần quá nửa members |
| “Chỉ node online là queue available” | Online node có thể nằm minority partition | Quan sát Raft quorum per queue |
| “Mất leader = mất dữ liệu đã confirmed” | Quorum replication bảo vệ confirmed messages trong điều kiện majority | Phân loại confirmed vs UNKNOWN |
| “Publisher confirm ACK = consumer đã xử lý” | Confirm là broker-side | Consumer ACK sau transaction, business audit |
| “Client auto-recovery tự retry mọi publish” | Outstanding messages có outcome UNKNOWN | Transactional outbox và publisher retry |
| “ACK từ channel cũ dùng lại sau reconnect được” | Delivery tags scoped per channel | Không lưu/ACK old tags |
| “Single Active Consumer = exactly-once business” | Failover/side effects có duplicate windows | Idempotency/sequence gate |
| “Rebalance leader sẽ tăng replication factor” | Rebalance không đổi membership | Add member/grow đúng quy trình |
| “Scale cluster từ 3 lên 5 = mỗi queue chịu hai node lỗi” | Queue nhóm 3 vẫn majority 2/3 | Kiểm tra group size và CMR |
| “Leader locator balanced luôn cân sau failover” | Leader locator chủ yếu áp khi tạo queue | Quan sát, rebalance khi an toàn |
| “Có 3 members ở 3 pods thì chịu được 1 AZ outage” | Pods có thể cùng AZ/rack/storage | Placement theo failure domains |
| “Dừng từng node là an toàn” | Node trước có thể chưa catch up | Health check online quorum trước mỗi lần |
| “NACK requeue=true dùng để chờ election” | Có thể tạo hot loop và duplicate callbacks | Backoff, pause, retry bounded |
| “DLX luôn chuyển message an toàn” | Default dead-letter transfer có thể at-most-once | Review at-least-once DLX/source quorum và target |
| “Quorum queue không cần capacity planning” | Replication/disk/log/majority có chi phí | Benchmark publish confirms, leader load, storage |
| “Force boot/reset là thao tác chữa thiếu quorum thường ngày” | Có thể phá đồng thuận/đánh mất dữ liệu | DR runbook, backup, phê duyệt |

## 23. Health checks và SLO

Một hệ thống HA nên theo dõi:

- **Availability của queue**: tỷ lệ thời gian có majority và operations hoàn tất.
- **Leader failover recovery time**: thời điểm leader cũ không còn hoạt động → đến lúc publish/consume của queue bình thường trở lại.
- **Publisher confirm latency** p50/p95/p99; NACK/RETURNED/UNKNOWN rates.
- **Outbox oldest pending age** và tỷ lệ business events chưa được confirm.
- **Consumer redelivery ratio** và số business duplicate effects (kỳ vọng 0 nếu idempotency đúng).
- **Online member count** và số queues ở **minimum quorum** (quorum-critical).
- **Leader distribution**: số leaders và tải trên mỗi node.
- **Disk/network/CPU budget** cho WAL/replication, especially khi followers catch up.
- **RPO theo publisher confirms** và **RTO theo business completion**; không dùng một con số election time làm đại diện toàn bộ recovery.

### Không hứa RTO chỉ dựa trên Raft

Thời gian khôi phục người dùng quan sát được là tổng nhiều thành phần:

\[
T_{\text{business recovery}}
\approx T_{\text{detect}}
+T_{\text{elect}}
+T_{\text{reconnect}}
+T_{\text{retry}}
+T_{\text{consumer backlog}}
+T_{\text{business commit}}
\]

Đây là mô hình phân rã mang tính ước lượng, **không phải phương trình đảm bảo thời gian**; các bước có thể chồng lấn và retry/backpressure làm thời gian kéo dài. Một Raft election rất nhanh vẫn có thể đi kèm consumer đang reconnect chậm hoặc downstream DB lỗi nhiều phút.

## 24. Khi nào cần quan tâm throughput và placement hơn failover time?

Quorum queue lưu metadata/log/replication; số replicas, leader placement và vùng mạng ảnh hưởng latency:

- Nhóm 5 members có thể chịu hai failures nhưng cần nhiều replica storage/traffic hơn nhóm 3.
- Cluster đa AZ có network RTT lớn khiến publisher confirm latency tăng; không nên chỉ chọn group size tối đa.
- Nhiều queues cùng có leaders trên một node khiến CPU/network/disk hotspot; khi node này down sẽ xảy ra **nhiều elections đồng thời**.
- Follower đang catch-up dùng I/O và network, cần theo dõi load để không làm cluster mất ổn định.
- Có thể chia workloads ra nhiều queues/partition theo aggregate để phân tán leader load; cần duy trì routing/order contract.
- Một queue có nhiều consumers **không tự tăng Raft write throughput vô hạn** nếu leader/replication là bottleneck.

**Không thay `x-quorum-initial-group-size` trên queue đang tồn tại để đổi member count.** Đó là tham số dùng tại lúc khai báo ban đầu; thay membership bằng API/CLI được hỗ trợ sau khi đánh giá quorum và sức chịu tải.

## 25. Phòng thực hành: kiểm chứng election và failure recovery

**Yêu cầu chung:** sử dụng cluster RabbitMQ thử nghiệm với 3 nodes độc lập trên mạng riêng, vhost lab, credentials riêng, management/CLI và một producer/consumer synthetic dùng event IDs. Không chạy các thao tác stop, partition, drain, membership change, delete queue hay disk loss trên cluster production. Nếu container/node lab chứa message của người khác, không coi đó là môi trường an toàn để fault-inject.

Để mỗi bài lab có thể đo được:

1. Ghi `queueName`, `queueType`, `members` và `leader` trước khi can thiệp.
2. Ghi `eventId`, `publishAttemptId`, publisher confirm result và thời điểm.
3. Ghi `consumerReceivedAt`, `redelivered`, `consumerAckAt` và `businessCommitAt`.
4. Ghi số node/queue members online sau can thiệp.
5. Luôn có cách khôi phục node và dữ liệu synthetic.

### Lab A — Tạo quorum queue 3 members

1. Dựng cluster lab với nodes A/B/C đã join và kết nối đúng.
2. Khai báo một queue mới `orders.failover.lab.qq` với `x-queue-type=quorum`, `x-quorum-initial-group-size=3`; dùng mã `QuorumFailoverPublisherLab` hoặc IaC tương đương.
3. Dùng `rabbitmq-queues quorum_status --vhost / "orders.failover.lab.qq"`.
4. Xác minh ba members nằm trên **ba RabbitMQ nodes khác nhau** và xác định leader.
5. Publish 10 synthetic events với publisher confirms; consumer manual ACK sau commit thử nghiệm.

**Điểm kiểm tra:** có đủ group size và leader thật, không chỉ `type=quorum`.

### Lab B — Dừng follower nhưng không dừng leader

1. Ghi leader A và followers B/C của queue lab; nếu leader đang nằm ở node khác, **điều chỉnh tên theo thực tế**.
2. Trên môi trường lab, dừng đúng **một follower C**.
3. Xác minh A+B còn majority 2/3.
4. Publish thêm synthetic events, ghi p99 confirms và consumer completion.
5. Khởi động C lại, quan sát C catch-up.

**Điểm kiểm tra:** queue có thể tiếp tục mà **không cần leader election**, nhưng clients kết nối trực tiếp C vẫn có thể phải reconnect.

### Lab C — Dừng node đang giữ leader

1. Xem `quorum_status` để xác nhận node leader hiện hành.
2. Giữ hai followers khỏe; trong cluster lab mới dừng leader.
3. Theo dõi leader mới được bầu, term/logs, thời gian không nhận confirms/operations và số client reconnects.
4. Publish liên tục với một event registry/outbox để đo ACK/NACK/UNKNOWN.
5. Khôi phục leader cũ, xác minh vai trò sau khi quay lại.

**Điểm kiểm tra:** **không mặc định leader cũ tự trở lại làm leader**, không có hardcoded election duration.

### Lab D — Mất quorum khi hai trong ba members down

1. Khi còn 3 members khỏe, ghi các event đã confirm.
2. Dừng một member trên lab, quan sát queue còn 2/3.
3. Chạy `rabbitmq-diagnostics check_if_node_is_quorum_critical` trước kế hoạch dừng node thứ hai; xác minh lệnh cảnh báo không an toàn.
4. **Chỉ trong cluster được phép cố ý gây lỗi**, dừng thêm member; quan sát queue không còn majority và publish/consume timeout hoặc không hoàn tất an toàn.
5. Khôi phục member để đạt 2/3 trở lại; đối soát confirmed/UNKNOWN events.

**Điểm kiểm tra:** một RabbitMQ node còn chạy **không có nghĩa quorum queue của nhóm ba còn dùng được**.

### Lab E — Partition mạng 2+1

1. Dựng một lab có công cụ kiểm soát network namespace/firewall cô lập.
2. Tạo partition giữa node A và B+C (không trên production).
3. Quan sát B/C có majority và bầu leader; A không thể commit queue state.
4. Publish qua connection tới mỗi phía; so sánh confirms/UNKNOWN/latency.
5. Phục hồi network; xác minh members đồng bộ và không có hai lịch sử committed xung đột.

**Điểm kiểm tra:** TCP connection tới node minority **không chứng minh publish được commit**.

### Lab F — Five-node RabbitMQ cluster, queue chỉ có 3 replicas

1. Dựng cluster 5 nodes nhưng khai báo queue Q với group size 3.
2. Ghi 3 members và 2 nodes **không** chứa Q.
3. Dừng 2 members của Q trên lab (dù 3 nodes cluster vẫn còn).
4. Quan sát Q thiếu majority, trong khi các queues khác có thể vẫn hoạt động.
5. Khôi phục Q rồi so sánh với một queue khác có group size 5.

**Điểm kiểm tra:** đếm số node cluster **không đủ** để kết luận fault tolerance của mỗi queue.

### Lab G — Rebalance leader không đổi members

1. Ghi mapping leader/members cho nhiều quorum queues lab.
2. Chỉ trong lab, chạy `rabbitmq-queues rebalance quorum`.
3. Ghi mapping sau rebalance.
4. So sánh distribution của queue leaders.
5. Xác minh **membership của từng queue không tự tăng hay đổi** chỉ vì leader rebalance.

**Điểm kiểm tra:** hiểu khác biệt **leader placement** và **replica placement**.

### Lab H — Maintenance drain an toàn

1. Đảm bảo mọi queue có members trên node mục tiêu còn **online quorum + one** theo phép kiểm tra của release.
2. Chạy quorum-critical check.
3. Trong lab, `rabbitmq-upgrade drain` trên đúng node, quan sát client connections và leaders chuyển đi khi có thể.
4. Dừng/restart node theo lab orchestration.
5. Quan sát followers catch up, clients reconnect và leader distribution; chỉ chuyển node kế tiếp khi đã khỏe.

**Điểm kiểm tra:** drain giảm gián đoạn nhưng **không thay thế quorum check**.

### Lab I — Member mới khác leader mới

1. Cluster có thêm node D, queue Q vẫn chỉ có A/B/C.
2. Dùng thao tác membership đã được duyệt trên lab để thêm D thành replica của Q (xem `rabbitmq-queues add_member`).
3. Theo dõi quá trình catch-up và member status.
4. Quan sát leader **có thể vẫn ở A/B/C**.
5. Sau khi nhóm ổn định, lập kế hoạch remove một member cũ nếu đó là mục tiêu; không coi add member là tự động rebalance leader.

**Điểm kiểm tra:** thêm cluster node không mặc nhiên là thêm quorum queue member.

### Lab J — Publisher confirm UNKNOWN khi leader mất

1. Producer có durable event registry/outbox và gửi event ID cố định.
2. Fault-inject đúng thời điểm publish leader failover trên cluster lab.
3. Ghi những attempts có confirm ACK, NACK, RETURNED, TIMEOUT/UNKNOWN.
4. Retry UNKNOWN **cùng eventId** sau recovery.
5. Chứng minh consumer idempotency chỉ tạo **một business effect** dù broker có thể chứa duplicate message instances.

**Điểm kiểm tra:** automatic recovery **không loại bỏ cửa sổ UNKNOWN**.

### Lab K — Consumer ACK mất sau khi DB đã commit

1. Consumer ghi `processed_events(eventId)` và cập nhật projection trong một DB transaction.
2. Sau khi commit, mô phỏng connection bị đóng trước hoặc đúng lúc `basicAck`.
3. RabbitMQ có thể redeliver event.
4. Consumer kiểm tra unique event ID, không lặp side effect và ACK delivery mới.
5. So sánh với implementation không có idempotency ledger.

**Điểm kiểm tra:** publisher confirmation và consumer ACK là hai trách nhiệm độc lập.

### Lab L — Chạy hai consumers nhưng cần thứ tự theo aggregate

1. Publish E1, E2, E3 cho cùng `orderId`.
2. Cho nhiều competing consumers xử lý ở tốc độ khác nhau.
3. Đo thứ tự **business DB commits**, không chỉ delivery.
4. Thử một lane/Single Active Consumer và `prefetch=1`.
5. Thêm `expectedSequence` gate trong DB để chặn commit khi thiếu E trước.

**Điểm kiểm tra:** quorum leader không phải cơ chế exactly-once/strict aggregate ordering.

### Lab M — Kiểm thử sau restore follower

1. Tạo backlog synthetic khi ba members khỏe.
2. Dừng follower C trong lúc A/B còn majority và publish thêm events.
3. Khởi động C lại, theo dõi log synchronization/catch-up.
4. Trong lúc C còn lagging, **không dừng A hoặc B** cho đến khi health check đảm bảo an toàn.
5. Sau khi C đã online/caught up, kiểm chứng các events confirmed còn có thể consume.

**Điểm kiểm tra:** container `Running` **không đồng nghĩa replica đã sẵn sàng bảo vệ queue**.

### Lab N — AZ-aware member placement

1. Dùng RabbitMQ 4.4+ lab có nhiều AZ/failure domains và node tags thích hợp.
2. Đặt chính sách `member-placement-tag` theo tài liệu.
3. Tạo queue mới rồi quan sát member AZ mapping qua `quorum_status`.
4. So sánh với cluster lab không có AZ-aware placement.
5. Không thử tắt cả AZ production; có thể mô phỏng failure domains trong lab.

**Điểm kiểm tra:** số replicas và **vị trí replicas** quyết định những lỗi hạ tầng queue chịu được.

### Lab O — Leader hotspot và rebalance sau rolling restart

1. Tạo nhiều quorum queues với synthetic traffic trên cluster lab.
2. Ghi số leaders mỗi node, CPU/disk/network, publisher confirms p95/p99.
3. Rolling restart từng node **có health check**.
4. Đo phân phối leaders sau restart, xem có node hotspot không.
5. Cân nhắc rebalance khi an toàn, so sánh hiệu suất và gián đoạn.

**Điểm kiểm tra:** leader rebalance là công cụ capacity/placement, không phải bằng chứng tăng data safety.

### Lab P — Runbook khôi phục khi queue thiếu majority

1. Trong lab, làm queue thiếu quorum bằng tình huống được phép.
2. Không sử dụng lệnh reset/force/delete để “chữa” ngay.
3. Liệt kê members online, nodes có log/volume còn nguyên và vấn đề network.
4. Phục hồi member cũ để tạo majority theo hướng dẫn.
5. Đối soát published-confirmed, UNKNOWN và subscriber-applied IDs.

**Điểm kiểm tra:** restore được data safety quan trọng hơn việc dashboard lập tức hiện màu xanh.

## 26. Câu hỏi tự kiểm tra

1. Một RabbitMQ cluster có năm nodes có nghĩa mỗi quorum queue đều có năm members không?
2. Một queue quorum có leader và followers riêng; một node có thể làm leader cho nhiều queues khác nhau không?
3. Node nơi publisher mở TCP connection có bắt buộc là leader của queue đích không?
4. Raft term khác publisher sequence number, consumer delivery tag và business event ID ở đâu?
5. Khi nào một thay đổi trạng thái queue có thể được coi là committed theo mô hình majority?
6. Nhóm ba members cần bao nhiêu votes/acknowledgements để có majority?
7. Nhóm năm members còn hoạt động khi mất hai thành viên không?
8. Nhóm hai members có thể chịu được một node down và vẫn có majority không?
9. Vì sao nhóm bốn members không tăng failure budget so với nhóm ba?
10. Khi **follower** dừng mà leader còn sống và còn majority, có bắt buộc bầu leader mới không?
11. Nếu client kết nối tới follower C rồi C down, client có bị ảnh hưởng dù leader A còn sống không?
12. Khi leader A dừng trong nhóm A/B/C, điều kiện nào cho phép B/C bầu leader mới?
13. Có thể khẳng định B chắc chắn thắng bầu cử và luôn trong 1 giây không?
14. Khi leader A quay trở lại sau khi B được bầu, A có tự động lấy lại leadership không?
15. Nếu hai trong ba members không còn liên lạc, member còn lại có thể tự commit message không?
16. Network partition 2+1 của group ba bảo vệ split-brain commit bằng cơ chế gì?
17. Vì sao TCP connected tới node minority không chứng minh producer publish đã được confirm?
18. Một publish timeout đúng khi leader failover có chắc đã mất hay chắc đã thành công không?
19. Khi gửi lại event có trạng thái UNKNOWN, vì sao giữ nguyên `eventId` và idempotency key?
20. Publisher confirm ACK chứng minh điều gì và **không** chứng minh điều gì về consumer?
21. Consumer commit DB trước ACK, leader down rồi event redeliver: thiết kế nào ngăn side effect trùng?
22. Tại sao delivery tag cũ không thể ACK trên một channel mới sau reconnect?
23. `prefetch=1` có tự bảo đảm exactly-once business processing hay không?
24. Single Active Consumer có thể loại bỏ duplicate do publisher resend không?
25. Nếu E2 được consumer khác commit trước E1, quorum queue leader có tự sửa thứ tự nghiệp vụ không?
26. `x-queue-type` có thể đổi từ `classic` sang `quorum` bằng redeclare không?
27. `x-quorum-initial-group-size` có tự thay đổi membership của queue đã tồn tại khi sửa code không?
28. `queue-leader-locator=balanced` chọn initial leader hay ép leader luôn cân bằng trong suốt vòng đời queue?
29. `rabbitmq-queues rebalance quorum` thay leader hay thêm/bớt replicas?
30. Thêm một RabbitMQ cluster node D có tự tạo replica mới của queue Q trên D không?
31. Vì sao add/delete member cần queue còn quorum và có kế hoạch capacity?
32. Continuous Membership Reconciliation có tự khôi phục một group đang mất majority không?
33. Vì sao ba quorum members ở ba pods không đủ để chứng minh chịu được mất cả một availability zone?
34. RabbitMQ 4.4 hỗ trợ tùy chọn placement theo node tags nào để phân bố members giữa AZs?
35. `rabbitmq-diagnostics check_if_node_is_quorum_critical` giúp tránh tai nạn maintenance nào?
36. `rabbitmq-upgrade drain` khác lệnh stop node ngay lập tức ở điểm gì?
37. Vì sao không dừng node thứ hai ngay khi node đầu tiên vừa khởi động mà chưa catch up?
38. Khi nào nên cân nhắc rebalance leaders sau rolling restart?
39. Một quorum queue có thể tiếp tục hoạt động trong khi cluster có một số node down nhưng queue khác thì không không?
40. Trong runbook, tại sao phải đối soát **producer outbox, broker confirms và consumer business DB** riêng?
41. Nếu quorum target còn majority nhưng source dead-letter exchange route sai, replication có tự cứu được message không?
42. Quorum group size 5 có luôn tối ưu hơn group size 3 về latency/network/availability không?
43. Nếu client auto-recovery thành công, outstanding publish attempts trước đó có tự trở thành CONFIRMED không?
44. Khi mất quorum, vì sao không nên vội chạy force reset hoặc xóa queue để lập tức nhìn thấy node healthy?

## 27. Tài liệu tham khảo chính thức

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft leader/followers, membership, quorum majority, initial leader locator, leader rebalance, failure handling, data safety và resource usage.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): network partition, quorum status, leader election logs và phân biệt availability của các nhóm replicated features.
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade): rolling upgrades, quorum-critical checks, maintenance mode, `rabbitmq-upgrade drain/revive` và rebalance sau upgrade.
- [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status`, `add_member`, `delete_member`, `rebalance`, `grow`/`shrink` và membership management.
- [RabbitMQ — rabbitmq-upgrade CLI](https://www.rabbitmq.com/docs/man/rabbitmq-upgrade.8): `drain`, `revive`, `await_online_quorum_plus_one`.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): quorum vs classic, queue declaration, leader routing, durability và quan hệ giữa client node/queue node.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, consumer delivery ACK/NACK và scope của delivery tags.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection/queue failures, publisher confirms, recovery, redelivery và idempotency.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): confirms, returned/unroutable messages, channels và publishing strategies.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): automatic connection recovery, address list, publishers, consumers và channel recovery caveats.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): Management/Prometheus, queue health, resource alarms, cluster signals.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering, default at-most-once transfer và quorum at-least-once strategy khi đủ điều kiện.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, publisher confirms/returns và send semantics.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): ACK mode, consumer concurrency, recovery và callback lifecycle.

## 28. Ghi nhớ

**Quorum queue dùng Raft: một leader và những followers trên một tập members riêng của từng queue.** Khi follower dừng, queue vẫn có thể tiếp tục nếu còn majority; khi **leader dừng**, các members còn lại cần bầu leader mới **với đa số votes**. Với nhóm ba, hai members đủ để tiếp tục, một member không đủ. Một cluster còn nhiều node sống **không chứng minh mọi queue còn quorum**, vì có node không chứa member của queue ấy và một network partition có thể chia majority/minority.

**Leader chuyển quyền không có nghĩa message đã confirm tự mất, nhưng cũng không có nghĩa client không thấy gián đoạn.** Trong lúc election, producer có thể nhận timeout hoặc publisher confirm **UNKNOWN**; client connection có thể mất; consumer ACK có thể thất lạc và tạo redelivery. Dùng **publisher confirms + mandatory returns + durable outbox**, kết nối có recovery qua nhiều endpoints, **consumer ACK sau business commit và idempotency** để bảo vệ nghiệp vụ khi failover. Không tự retry với event ID mới, không dùng delivery tag của channel cũ.

**Quản trị phải phân biệt ba việc:** bầu leader tự động sau failure, **rebalance/chuyển leader** để phân bố tải và **thêm/bớt quorum members** để thay đổi replica placement/failure budget. Trước khi dừng node cho maintenance, kiểm tra `quorum_status` và **quorum-critical**, cân nhắc `rabbitmq-upgrade drain`, sau đó theo dõi node quay lại, follower catch-up và phục hồi client/business. Không dừng tiếp một node chỉ vì container trước đã khởi động, không ép reset khi thiếu majority.

Đánh giá HA bằng **availability của từng queue, số members online, publisher confirmed/UNKNOWN, consumer business completion và khả năng khôi phục event IDs**, không chỉ bằng số node cluster còn “green”. Sự an toàn của Raft là cơ sở mạnh cho data replication, nhưng **thiết kế ứng dụng quyết định việc xử lý đúng nghiệp vụ khi có duplicate, retry và sự cố thực tế**.
