# Leader, follower và vai trò của đồng thuận Raft

**Chương:** Quorum queue  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ; liên hệ exchange, queue, binding, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgement, retry, dead-letter, giới hạn tải, bảo mật và vận hành cụm.

Một hệ thống thanh toán nhận sự kiện `PaymentRequested` qua RabbitMQ. Khi một broker node gặp sự cố, ta muốn những message đã được publisher xác nhận vẫn an toàn, và những consumer còn sống tiếp tục xử lý sau failover. Nhưng **cluster RabbitMQ có ba node không tự đồng nghĩa mỗi queue có ba bản sao dữ liệu**. Cần chọn loại **quorum queue**, có các replica ở nhiều nodes và hiểu đúng cơ chế đồng thuận.

Mỗi quorum queue là **một nhóm Raft độc lập**: có một **leader** điều phối thứ tự các thay đổi trạng thái và các **follower** giữ bản sao log. Message publish được xác nhận an toàn trong phạm vi quorum queue khi **đa số các thành viên** chấp nhận theo quy tắc Raft. Nếu leader mất mà nhóm vẫn còn đa số, một follower được bầu làm leader mới. Nếu mất đa số, queue **không được tiếp tục commit** chỉ để giữ vẻ ngoài “available”: nó ưu tiên tránh hai lịch sử xung đột.

> **Ghi nhớ:** Raft của quorum queue giải quyết **một thứ tự log committed thống nhất** và **leader failover**. Nó không biết consumer đã commit database, không tự loại mọi duplicate, và không biến mỗi node trong RabbitMQ cluster thành một member của mọi queue.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `quorum queue`, member/replica, leader, follower, term, Raft log, election, commit index và majority bằng ví dụ RabbitMQ.
2. Phân biệt **queue leader** với **cluster node**, client connection node và **Khepri metadata leader** (RabbitMQ 4.3+).
3. Vẽ đường đi publish → exchange routing → queue leader → replica log → quorum commit → publisher confirm.
4. Tính majority và số lỗi có thể chịu được cho 1, 2, 3, 4, 5, 7 members.
5. Giải thích vì sao phe thiểu số của network partition **không** được tự tạo leader ghi độc lập.
6. Phân biệt message đã confirmed với in-flight/unconfirmed entries khi leader đổi.
7. Xử lý consumer redelivery và idempotency khi ACK mất sau business commit.
8. Khai báo quorum queue đúng `x-queue-type` trong Java AMQP và Spring AMQP.
9. Dùng `rabbitmq-queues quorum_status` và quorum-critical diagnostics trong vận hành.
10. Hiểu leader placement, member placement, AZ-aware placement 4.4, rebalance và continuous membership reconciliation.
11. Thực hiện lab có publisher confirms, manual ACK và failover có kiểm soát trên cluster riêng.
12. Thiết kế ma trận failure injection và cảnh báo quorum loss, election churn, disk/replica pressure.
13. Biết giới hạn về throughput, message ordering, retry, DLQ và queue migration.
14. Chọn mức bảo vệ dữ liệu theo failure model và test evidence, không chỉ nhìn số node.

## 2. Mỗi quorum queue là một nhóm Raft riêng

Trong cluster ba RabbitMQ nodes, các leader có thể phân bố:

```mermaid
flowchart TB
    subgraph Cluster["RabbitMQ cluster — 3 nodes"]
      subgraph A["Node rabbit@a"]
        OLA["orders.qq — Leader"]
        PFA["payments.qq — Follower"]
      end
      subgraph B["Node rabbit@b"]
        OFB["orders.qq — Follower"]
        PLB["payments.qq — Leader"]
      end
      subgraph C["Node rabbit@c"]
        OFC["orders.qq — Follower"]
        PFC["payments.qq — Follower"]
      end
    end
    OLA -. "Raft log" .- OFB
    OLA -. "Raft log" .- OFC
    PLB -. "Raft log" .- PFA
    PLB -. "Raft log" .- PFC
```

`orders.qq` và `payments.qq` là **hai nhóm Raft độc lập**. Node A có thể giữ leader cho `orders.qq` nhưng chỉ là follower của `payments.qq`. Không tồn tại một “RabbitMQ queue leader” duy nhất cho toàn cluster.

### 2.1. Các đối tượng thường bị nhầm

| Khái niệm | Chính xác là gì? | Không phải |
|---|---|---|
| RabbitMQ cluster node | Một broker node trong cluster | Không mặc định là replica của mọi quorum queue |
| Quorum queue member/replica | Bản sao log/trạng thái của **một queue** trên node | Không phải consumer, channel, queue độc lập |
| Raft leader của một queue | Member điều phối thứ tự queue operations và replication | Không phải leader của toàn cluster |
| Raft follower | Member nhận log, theo commit order và tham gia election | Không là client subscriber |
| Client-facing node | Node nhận TCP/AMQP connection của app | Không nhất thiết giữ leader queue được publish |
| Khepri metadata leader | Raft leader của metadata subsystem, trong RabbitMQ 4.3+ | Không đồng nhất leader của `orders.qq` |

Ví dụ:

```text
rabbit@a:
  orders.qq   = leader
  billing.qq  = follower
  emails.qq   = follower

rabbit@b:
  orders.qq   = follower
  billing.qq  = leader
  emails.qq   = follower

rabbit@c:
  orders.qq   = follower
  billing.qq  = follower
  emails.qq   = leader
```

Một RabbitMQ cluster có thể có **rất nhiều quorum queues**, mỗi queue có leader riêng. Cân bằng các leaders giữa nodes giúp chia tải CPU/disk/network; membership và leader placement là hai bài toán khác nhau.

### 2.2. Follower không được ghi độc lập

Follower nhận và lưu log entries theo leader. Nó có thể trở thành leader mới sau election hợp lệ, nhưng **không tự commit một nhánh history khác** trong lúc leader cũ vẫn phục vụ majority. Các thay đổi trạng thái queue đi qua queue leader, theo [RabbitMQ Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues).

### 2.3. Client có thể kết nối non-leader node

```mermaid
flowchart LR
    P["Java publisher"] -->|"AMQP TCP"| C["rabbit@c<br/>client-facing"]
    C -->|"route/forward"| A["rabbit@a<br/>orders.qq leader"]
    A -->|"replicate"| B["rabbit@b<br/>follower"]
    A -->|"replicate"| C
```

Application không cần biết leader đang ở node nào để publish/consume queue. RabbitMQ chuyển các operations liên quan tới queue leader qua các nodes. Kết nối tới non-leader có thể tạo **extra network hop**, do đó cân bằng connection và leader location ảnh hưởng latency.

## 3. Raft làm gì đối với queue?

Raft là thuật toán đồng thuận giúp một nhóm thành viên thống nhất **một chuỗi operations có thứ tự**, bất chấp một số node không phản hồi.

| Chức năng Raft | Áp dụng trong quorum queue |
|---|---|
| **Leader election** | Chọn member có thẩm quyền điều phối queue operations |
| **Replicated log** | Copy thứ tự các operations (enqueue, acknowledgement/state changes, ...) sang followers |
| **Majority commit** | Không coi entry an toàn khi chỉ một member giữ mà chưa đáp ứng quy tắc Raft |
| **State machine replication** | Các members áp dụng committed operations theo thứ tự thống nhất |
| **Term (nhiệm kỳ)** | Phân biệt authority giữa các leader/elections nối tiếp |
| **Recovery/catch-up** | Follower trở lại tiếp tục replication các thay đổi bị lỡ, xử lý snapshot nếu cần |
| **Membership change** | Thay đổi các voting members với điều kiện có đủ quorum hợp lệ |

### 3.1. Replicated log minh họa

```text
Queue orders.qq, term=12, A leader, B/C followers

Index   Operation
-------------------------------
101     enqueue OrderCreated(E1)
102     enqueue OrderPaid(E2)
103     ack E1
104     enqueue OrderCancelled(E3)

A: [101][102][103][104]   leader
B: [101][102][103][104]   follower
C: [101][102][103]        follower (đang chậm)
```

Nếu 104 đã được A+B chấp nhận và được Raft xác định committed, C chậm không ngăn queue tiến lên. Khi C kết nối ổn định, nó bắt kịp theo log replication. **Đây chỉ là sơ đồ khái niệm**, không phải mô tả mỗi AMQP action luôn là một file log entry 1:1.

### 3.2. Term và leader election

```text
Term 7: A là leader
A mất kết nối với B,C
B+C tạo majority → bầu B làm leader term 8
A không có majority, không thể commit mới
A reconnect → nhận term mới và theo leader hợp lệ
```

Một candidate cần đa số phiếu và log đủ cập nhật theo Raft election rules. Không phải mọi follower — nhất là follower thiếu log committed — đều có thể thắng bầu cử bất chấp dữ liệu. Term không tương ứng publisher sequence, delivery tag hay business `aggregateVersion`.

### 3.3. Giao nhau của các majority giữ an toàn lịch sử

Trong nhóm ba members, mọi tập hai members đều giao nhau:

```text
A+B và B+C giao nhau tại B
A+C và B+C giao nhau tại C
A+B và A+C giao nhau tại A
```

Đây là nền tảng để election/log consistency quy định leader tiếp theo không được phủ nhận một lịch sử **đã commit hợp lệ**. Nếu cho cả hai phía của network partition tự ghi độc lập, hệ thống sẽ có split-brain và không thể tự xác định một lịch sử chung mà không hi sinh dữ liệu.

### 3.4. Raft không phải giải thuật khử trùng lặp nghiệp vụ

Cùng một `eventId` có thể được producer publish hai lần khi confirm đầu tiên bị mất. Hai publish attempts có thể tạo **hai queued copies** dù log Raft của từng attempt đều nhất quán. Consumer cần durable dedup/transaction ID riêng; Raft không tự xem `messageId` là unique key.

## 4. Majority và số member chịu lỗi

Với N voting members của **một quorum queue**, majority tối thiểu:

\[
Q(N) = \left\lfloor N/2 \right\rfloor + 1
\]

Số thành viên có thể mất trong khi vẫn còn majority:

\[
F(N) = N - Q(N)
\]

| N members | Q cần có | F chịu được | Ghi chú |
|---:|---:|---:|---|
| 1 | 1 | 0 | Không có HA |
| 2 | 2 | 0 | Mất 1 là không còn majority |
| 3 | 2 | 1 | **Nhóm HA phổ biến** |
| 4 | 3 | 1 | Không hơn 3 về F |
| 5 | 3 | 2 | Dự phòng hơn, tốn replication |
| 6 | 4 | 2 | Không hơn 5 về F |
| 7 | 4 | 3 | Chi phí cao, cần benchmark |

Một nhóm 3 members thường là điểm cân bằng. RabbitMQ mặc định **group size 3 khi đủ cluster nodes**; có thể chọn `x-quorum-initial-group-size` khác lúc khai báo queue. Số members thuộc **queue** không bằng số nodes trong **cluster** nếu không chủ động bố trí.

### 4.1. Nhóm 3, partition 2–1

```mermaid
flowchart LR
    subgraph Side1["Network partition: majority 2/3"]
       B["B — follower/leader mới"]
       C["C — follower"]
       B <-.-> C
    end
    A["A — leader cũ<br/>còn 1/3"] -.-|"không liên lạc"| B
```

B+C có thể bầu leader nếu Raft log/vote conditions hợp lệ; A không đủ majority nên **không thể xác nhận ghi mới**. Client vẫn có thể mở TCP tới A nhưng publish/consume operation trên queue không thể hoàn tất hợp lệ ở phe minority.

### 4.2. Nhóm 3, mất 2 members

```text
A online, B down, C down
Online queue members = 1
Majority required = 2
=> queue không thể commit / phục vụ tiến trình bình thường
```

Không được tự force-delete/recreate một quorum queue production để “bỏ qua Raft” khi còn khả năng phục hồi dữ liệu của B/C. Nếu 2/3 members **mất vĩnh viễn**, cần quy trình disaster recovery/restore dựa trên tình trạng log/backup đã xác minh, không hứa tự khôi phục.

### 4.3. Số nodes cluster không thay thế members của queue

Một cluster có 7 nodes D/E/F/G khỏe mạnh nhưng queue `orders.qq` chỉ có members A/B/C. Nếu B,C chết, **D/E/F/G không tự thành members** của `orders.qq`. Operator phải quản lý membership, hoặc chủ động cấu hình continuous membership reconciliation khi được hỗ trợ.

### 4.4. Vì sao số lẻ thường được khuyến nghị?

4 members cần 3 để commit, chịu được 1 lỗi — giống 3 members (2 cần). 6 members cần 4, chịu được 2 lỗi — giống 5 (3 cần). Member thứ tư/thứ sáu thêm chi phí disk/network nhưng chưa tăng F; không có nghĩa số chẵn luôn sai, chỉ thường không tối ưu.

## 5. Đường đi của một publish tới quorum queue

```mermaid
sequenceDiagram
    participant P as Publisher
    participant X as Exchange routing
    participant A as Leader A
    participant B as Follower B
    participant C as Follower C
    P->>X: basic.publish(E-101)
    X->>A: Route to orders.qq
    A->>A: Append log entry
    A->>B: Replicate entry
    A->>C: Replicate entry
    B-->>A: Accepted
    Note over A,B: A+B đủ majority 2/3
    A-->>P: Publisher confirm ACK
    C-->>A: Catch up later (nếu chậm)
```

RabbitMQ docs nêu rõ publisher confirms chỉ phát khi message vào quorum queue được **quorum replicas chấp nhận và xác nhận với leader**. Đây là *transport/data safety milestone* của queue, **không phải consumer business result**. Đọc [Publisher Confirms](https://www.rabbitmq.com/docs/confirms).

### 5.1. Ba loại ACK không được nhầm

| Tín hiệu | Hướng truyền | Ý nghĩa |
|---|---|---|
| Follower Raft replication acknowledgement | Follower → queue leader | Replica đã chấp nhận log theo Raft |
| Publisher confirm ACK | RabbitMQ → publisher | Publish attempt được broker xác nhận theo queue(s)/routing semantics |
| Consumer `basicAck` | Consumer → RabbitMQ | Delivery đã được xử lý theo contract consumer |

Dù đều gọi “ACK”, **không có phép suy “publisher ACK ⇒ consumer đã commit DB”**.

### 5.2. Publisher confirm chưa chắc có queue đích

Nếu exchange tồn tại nhưng **không có binding** match routing key, publisher dùng `mandatory=true` có thể nhận:

```text
basic.return(NO_ROUTE)
publisher confirm basic.ack
```

ACK này xác nhận broker đã xử lý attempt ở exchange; nó không có nghĩa một quorum queue nhận message. Khi có alternate exchange, message có thể được route vào backup queue và không return, nhưng queue nghiệp vụ dự định lại trống. Dùng returns, topology tests và audit của destinations.

### 5.3. Confirm timeout: trạng thái UNKNOWN

```mermaid
sequenceDiagram
    participant P as Publisher
    participant A as Leader
    participant B as Follower
    P->>A: Publish E-201
    A->>B: Replicate E-201
    B-->>A: Accepted
    Note over A,B: E-201 có thể đã committed
    A--xP: Confirm mất do connection lỗi
    P->>A: Retry E-201, giữ eventId
    Note over A: Hai queued copies có thể tồn tại
```

Sau timeout/connection loss, ứng dụng **không biết chắc** RabbitMQ đã chấp nhận message chưa. Dùng transactional outbox hoặc nguồn publish bền để retry **cùng eventId**, chấp nhận duplicate và consumer idempotency.

### 5.4. Message unconfirmed chưa được Raft bảo vệ theo mức như confirmed

Nếu A leader chỉ append E-202 cục bộ rồi chết trước khi entry đạt quorum, một leader mới có thể không có E-202; uncommitted entries của leader cũ có thể bị thay thế. **Raft không cam kết giữ nội dung publish chưa confirmed**.

Vì vậy phải tách:

- **Confirmed:** message được bảo vệ theo data safety contract nếu đa số replicas liên quan không mất vĩnh viễn và các giả định lưu trữ còn đúng.
- **Unconfirmed/UNKNOWN:** có thể đã commit hoặc chưa; không tự xem là FAILED, cần retry/dedup.
- **Unroutable:** có thể có publisher confirm ACK nhưng queue chưa nhận.
- **Consumed:** là giai đoạn sau publish; phải có consumer ACK/DB contract riêng.

## 6. Consumer ACK và failover: vẫn có redelivery

### 6.1. Quorum queue không biết DB đã COMMIT

```java
// Sai: RabbitMQ bỏ delivery trước khi business commit.
channel.basicAck(deliveryTag, false);
paymentService.recordPayment(orderId, amount);
```

Nếu consumer crash ở giữa, message đã bị broker coi xử lý xong nhưng payment chưa được ghi. Đúng hơn:

```java
paymentService.processOnce(eventId, orderId, amount);
// Hàm này phải commit idempotency marker + business effect.
channel.basicAck(deliveryTag, false);
```

### 6.2. Consumer ACK mất sau business COMMIT

```text
Consumer C:
  DB COMMIT processed_events(E-301) + update inventory
  send basicAck
  leader dies/connection closes before ACK observed

New leader:
  E-301 delivery may be considered Unacked
  message redelivered

Consumer C2:
  processed_events(E-301) already exists
  skip duplicate business effect
  basicAck
```

Redelivery/duplicate sau election là một phần của at-least-once semantics. Dùng unique key `(subscription,eventId)` trong cùng DB transaction với business effect; không coi quorum queue sẽ tự loại queued copies có cùng messageId.

### 6.3. Prefetch và concurrent deliveries

`basicQos(20)` giới hạn số deliveries Unacked cho consumer, **không** tự tạo 20 business threads. Khi failover, nhóm in-flight deliveries có thể được redeliver, khiến duplicate burst nếu ACK outcomes chưa rõ.

Quorum queue **không hỗ trợ global QoS prefetch** theo channel. Dùng per-consumer prefetch, không dùng `basicQos(prefetch, true)` cho quorum queue.

### 6.4. Ordering của Raft không phải business ordering mọi tình huống

Raft giữ một thứ tự các log operations đã commit trong mỗi queue. Nó **không** bảo đảm:

- Các publisher độc lập tạo global logical order theo timestamp.
- Hai competing consumers commit DB theo thứ tự delivery.
- Retry/redelivery không khiến message cũ xuất hiện sau message mới.
- Multi-queue routing hoặc dead-letter quay lại không đảo thứ tự.
- Event `aggregateVersion=2` không thể được publish trước version 1 từ application bug.

Nếu business yêu cầu strict order theo orderId/accountId, dùng sequence/version gate, phân vùng và idempotency độc lập với Raft.


## 7. Ba loại sự cố cần phân biệt: follower, leader và đa số

### 7.1. Mất một follower trong nhóm ba

```text
Trước lỗi:
  A=leader, B=follower, C=follower
Sau lỗi:
  C down
  A+B = 2/3 majority

Kỳ vọng:
  - queue tiếp tục có khả năng publish/confirm
  - consumer vẫn nhận message qua leader A
  - giảm redundancy, cần sửa C trước khi thêm lỗi khác
```

Không nên chỉ nhìn “queue vẫn chạy” rồi coi sự cố không đáng kể. Nếu B chết khi C chưa khôi phục, queue **mất quorum**.

### 7.2. Mất leader trong nhóm ba

```text
A leader mất kết nối
B,C healthy = 2/3 majority
→ election: B hoặc C trở thành leader hợp lệ
→ tạm ngưng một số operations trong election window
→ broker tiếp tục xác nhận publish và giao deliveries
```

Các biến cố quan sát được:

- Consumer có thể tạm ngừng nhận messages mới.
- Publisher confirms đến trễ, NACK hoặc UNKNOWN tùy từng publish attempt.
- Clients kết nối vào A có thể cần reconnect; clients ở B/C có thể được broker phục hồi hoạt động qua leader mới.
- Deliveries đang Unacked có thể được redeliver.
- Follower A sau khi trở lại nhận log thiếu từ leader mới, không tự trở lại làm leader chỉ vì trước đó từng giữ vai trò ấy.

RabbitMQ 4.3+ network partition docs mô tả các operation có thể được giữ/forward sau election hoặc thất bại bằng timeout; vì thế đừng nói “mọi publish trong election đều lập tức NACK”. <https://www.rabbitmq.com/docs/partitions>

### 7.3. Mất hai members trong nhóm ba

```text
A leader online
B,C disconnected
Only 1 of 3 members reachable
No majority
→ queue không thể commit changes an toàn
```

Broker không có chế độ đúng đắn “tiếp tục ghi ở A rồi ghép log với B/C sau”. Đó sẽ làm mất safety của Raft. Nếu B/C chỉ tạm lỗi mạng, cần khôi phục kết nối để quorum trở lại. Nếu cả hai có data mất vĩnh viễn, đó là tình huống DR chuyên biệt, không tự force-delete queue.

### 7.4. Node nằm ngoài membership mất

Cluster có năm nodes A–E; `orders.qq` chỉ có members A,B,C. Nếu D chết:

- Không giảm số members online của `orders.qq`.
- Không trực tiếp làm queue mất quorum.
- Clients kết nối D vẫn phải reconnect sang node còn sống.
- Metadata store (Khepri) và các quorum queues khác có phạm vi sự cố riêng cần đánh giá.

**Vì vậy:** đánh giá sự cố ở **từng queue membership**, không chỉ đếm cluster pods đã restart.

### 7.5. Follower catch-up

Khi C trở lại sau khi B/A đã xử lý thêm messages:

```text
A leader: [log 100 ... 150]
B online: [log 100 ... 150]
C rejoin: [log 100 ... 107]
  → nhận missing entries/snapshot theo protocol
  → eventual catch-up
```

Follower chưa bắt kịp có thể bị giới hạn khả năng được bầu làm leader theo Raft safety. Không coi “node đã running” là “member đã fully caught up”. Tránh bảo trì thêm một member ngay khi member cũ mới khởi động, chưa có log sync thích hợp.

### 7.6. Process crash khác network partition

| Sự kiện | Node còn tồn tại trên máy? | Log disk còn? | Cần chẩn đoán |
|---|---|---|---|
| RabbitMQ process restart | Tùy runtime | Thường còn nếu volume/data không bị xóa | Recovery duration, leader reelection |
| TCP partition | Có | Có | Majority reachability, election churn |
| VM pause/hypervisor migration | Có, nhưng bị treo tạm | Có | Failure detector, clock/latency spikes |
| Disk/volume lost | Có thể | **Có thể mất** | Durable replica count, DR |
| Node added to cluster | Có | Chưa có queue replica | Membership placement/reconciliation |
| Node outside queue membership down | Không ảnh hưởng queue replica count | Không liên quan queue đó | Client reconnect, metadata/other queues |

RabbitMQ 4.3+ dùng failure detection thích nghi cho các replicated components; không xây runbook dựa vào một con số heartbeat cố định như thể đó là thời gian bầu leader được bảo đảm.

## 8. Queue Raft group khác metadata Raft group

Từ RabbitMQ **4.3**, cluster metadata được quản lý bằng **Khepri**, một Raft-based metadata store; Mnesia và các partition strategies cũ đã bị loại bỏ trong bản hiện đại này. Một RabbitMQ cluster có thể gồm nhiều nhóm Raft:

```mermaid
flowchart TD
    C["RabbitMQ cluster nodes"] --> K["Khepri metadata Raft group<br/>exchange/queue definitions, bindings"]
    C --> Q1["Raft group orders.qq<br/>leader + followers"]
    C --> Q2["Raft group billing.qq<br/>leader + followers"]
    C --> Q3["Raft group notifications.qq<br/>leader + followers"]
```

Leader của Khepri **không** phải “RabbitMQ cluster master” điều phối mọi message. Một queue có thể đã bầu leader hợp lệ nhưng thao tác khai báo/binding mới cần metadata quorum; hoặc metadata healthy nhưng một quorum queue mất hai trong ba members.

### 8.1. Bốn lớp khi debug timeout

```text
Layer 1 — Client:
  TCP/TLS/authentication, DNS, retries, blocked connection

Layer 2 — Routing/metadata:
  exchange exists, binding key, alternate exchange,
  Khepri metadata quorum

Layer 3 — Queue Raft:
  orders.qq membership, queue leader, majority,
  follower lag, Raft log and disk availability

Layer 4 — Consumer/business:
  Ready vs Unacked, prefetch, consumer ACK,
  DB transaction, idempotency, DLQ/retry
```

Không kết luận layer 3 healthy chỉ vì `rabbitmq-diagnostics cluster_status` hiển thị đủ cluster nodes. Cần `rabbitmq-queues quorum_status` cho chính queue đang bị ảnh hưởng.

### 8.2. Khác biệt phiên bản quan trọng

Các cấu hình partition-handling `pause_minority`/`autoheal` trong tài liệu RabbitMQ/Mnesia đời cũ **không** phải cách quản lý partitions của RabbitMQ 4.3+ Khepri. Khi viết runbook, gắn rõ version server và dùng tài liệu chính thức phù hợp. <https://www.rabbitmq.com/docs/partitions>

## 9. Khai báo quorum queue và hiểu group size

### 9.1. Java AMQP 0.9.1

```java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-quorum-initial-group-size", 3);

channel.queueDeclare(
        "orders.qq",
        true,   // durable
        false,  // exclusive
        false,  // autoDelete
        args);
```

Đây là queue 3 members **chỉ khi cluster có đủ eligible nodes theo điều kiện khai báo**. Cần kiểm thực tế bằng `quorum_status`; không suy từ value config rằng ba replicas luôn healthy.

### 9.2. Những thuộc tính không giống classic

| Thuộc tính | Quorum queue | Hệ quả |
|---|---|---|
| `x-queue-type` | `quorum` | Chọn tại declare, không đổi bằng policy |
| Durable | **Bắt buộc** | Không dùng transient queue |
| Exclusive | **Không hỗ trợ** | Không dùng cho reply-to exclusive |
| Server-named queue | Không hỗ trợ theo docs | Dùng tên xác định, long-lived |
| Replication | Theo Raft members | Cần majority |
| Consumer ACK | Có manual ACK | Không tự bảo vệ DB transaction |
| Publisher confirms | Được hỗ trợ | Cần bật ở producer |
| Prefetch global | Không hỗ trợ | Dùng per-consumer |
| Poison delivery limit | Có | Không thay retry classifier |
| DLX/dead-letter strategy | Có | Default vs at-least-once cần thiết kế |
| Single Active Consumer | Có | Không bảo đảm exactly-once effects |

Đừng cố redeclare một queue classic có sẵn thành quorum cùng tên:

```java
// Có thể PRECONDITION_FAILED nếu orders.work
// đã tồn tại dưới queue type khác.
args.put("x-queue-type", "quorum");
channel.queueDeclare("orders.work", true, false, false, args);
```

Chuyển từ classic sang quorum cần **migrate topology/consumers/messages có kiểm soát**, không chỉ thay một argument.

### 9.3. Group size lúc tạo so với thực tế sau đó

RabbitMQ mặc định group size **3**, với tối đa ba members trên ba cluster nodes khác nhau khi có đủ. 3 members là mức tối thiểu thiết thực để chịu một member failure. Có thể chọn `x-quorum-initial-group-size=5` khi có năm nodes và workload thực sự yêu cầu chịu hai lỗi.

**Không có hai replicas của cùng quorum queue trên một RabbitMQ node**. Chạy ba containers trên cùng một host/disk chỉ chứng minh xử lý process failure, **không** chứng minh chống mất cả host/availability zone.

### 9.4. Thêm node cluster không tự tăng queue membership

```text
Ngày 1: Cluster A,B,C
orders.qq members = {A,B,C}

Ngày 2: Thêm node D,E
Cluster nodes = {A,B,C,D,E}
orders.qq members vẫn = {A,B,C}
```

Nếu muốn thêm D/E làm members, cần thao tác membership được Raft quorum chấp thuận hoặc cấu hình reconciliation phù hợp. **Không** viết alert “cluster 5 nodes, quorum queue 5 replicas” nếu chưa xem `quorum_status`.

## 10. Quản lý replicas và leader placement

### 10.1. CLI membership

Các lệnh bên dưới **thay đổi topology** và chỉ nên chạy trên cluster lab hoặc production theo change approval:

```bash
# Thêm replica của orders.qq trên node mới:
rabbitmq-queues add_member --vhost "/" \
  "orders.qq" "rabbit@node-d"

# Bỏ replica khỏi membership:
rabbitmq-queues delete_member --vhost "/" \
  "orders.qq" "rabbit@node-c"

# Mở rộng hàng loạt (cần đọc --help cho version):
rabbitmq-queues grow "rabbit@node-d" all

# Thu hẹp replicas trên node dự định nghỉ:
rabbitmq-queues shrink "rabbit@node-c"
```

Membership change cần một majority của queue để commit. Khi thay node, ưu tiên **bổ sung node mới và member mới → đợi đồng bộ → mới decommission node cũ**. Không đưa queue từ ba members khỏe về một member chỉ để tối ưu chi phí rồi tiếp tục gọi đó là HA.

### 10.2. Leader placement và membership placement khác nhau

**Membership placement:** queue có replicas nằm ở các nodes nào.

**Leader placement:** trong tập members đó, node nào đang giữ leader. Chuyển leader không nhất thiết di chuyển hay thêm replica.

RabbitMQ hỗ trợ `queue-leader-locator`:

- `client-local`: ưu tiên node mà client khai báo queue đang kết nối (mặc định khi phù hợp).
- `balanced`: ưu tiên phân bố leaders để giảm tập trung tải, theo thuật toán/giới hạn hiện hành.

Ví dụ policy minh họa:

```bash
rabbitmqctl set_policy --vhost "/" \
  qq-leader-balance '^orders\.' \
  '{"queue-leader-locator":"balanced"}' \
  --apply-to queues --priority 10
```

Lựa chọn leader locator chủ yếu hữu ích khi **khai báo queue**, không là lời hứa leaders sẽ tự động được chuyển sau mọi election/load spike.

### 10.3. Rebalance leader không thay membership

```bash
# Cân bằng leaders của quorum queues.
# CÓ TÁC ĐỘNG: lên lịch sau khi đánh giá criticality.
rabbitmq-queues rebalance quorum

# Giới hạn tập queue nếu hỗ trợ trong version hiện tại:
rabbitmq-queues rebalance quorum \
  --queue-pattern '^orders\.'
```

Rebalance có thể dẫn đến chuyển vai trò leadership, tạm tăng latency/gián đoạn ngắn. Nó **không** biến cluster nodes chưa host member thành members mới; đó là việc `add_member/grow`.

### 10.4. RabbitMQ 4.4: AZ-aware member placement

Từ RabbitMQ **4.4**, có thể bố trí quorum queue members theo **availability-zone tag**. Trên mỗi RabbitMQ node, khai báo tag (giá trị khác nhau tùy vị trí thật):

```ini
# Ví dụ node ở AZ-1
node_tags.az = az1

# Sử dụng trường tag "az" để phân bổ queue members:
quorum_queue.member_placement_tag = az
```

Hoặc policy:

```bash
rabbitmqctl set_policy --vhost "/" qq-az-aware \
  '^orders\.' \
  '{"member-placement-tag":"az"}' \
  --apply-to queues --priority 20
```

Ví dụ cluster có ba AZ, mỗi AZ đủ node khỏe; một 3-member quorum queue nên có một replica mỗi AZ theo AZ-aware placement. Nếu dùng placement mặc định không biết AZ, có thể đặt **hai replicas trong cùng AZ**; mất AZ đó ⇒ chỉ còn 1/3 ⇒ mất quorum dù cluster còn nodes ở vùng khác.

**Những lưu ý:**

- Node tag phản ánh **failure domain thật** (rack/AZ/DC), không phải random label.
- Nếu topology thiếu tag hoặc giá trị sai, placement có thể fallback và không đạt mục tiêu phân tán.
- `quorum_status` có thể hiển thị AZ khi placement tag bật; kiểm thực tế từng queue.
- “3 replicas trên 3 pods trong cùng host” không đồng nghĩa 3 AZ độc lập.
- Đừng tự trải replicas qua khoảng cách địa lý quá lớn mà không đo RTT/latency/election; HA và hiệu năng có trade-off.

### 10.5. Continuous Membership Reconciliation (CMR)

RabbitMQ có cơ chế **continuous membership reconciliation** để tăng số queue members đến target khi được bật/cấu hình.

Một cấu hình minh họa (chỉ áp sau khi đánh giá):

```ini
quorum_queue.continuous_membership_reconciliation.enabled = true
quorum_queue.continuous_membership_reconciliation.target_group_size = 3
```

Theo tài liệu hiện hành:

- CMR **mặc định disabled**; không tự giả định đã bật.
- Nó kiểm nhóm hiện tại và tìm nodes mới đủ điều kiện để thêm members khi dưới target.
- Việc một node/member **tạm lỗi** không tự kích hoạt reconciliation thay thế replica ngay; cần điều kiện permanent removal hoặc cấu hình auto-remove có chủ đích.
- CMR **không thay** member management trong các tình huống node bị mất vĩnh viễn.
- Một node mới vào cluster không bảo đảm mọi queue sẽ tự có member tại đó nếu CMR chưa bật/không đủ điều kiện.

Đọc [Quorum Queues — Membership Management](https://www.rabbitmq.com/docs/quorum-queues) và kiểm thông số phù hợp version trước thay đổi production.

## 11. Chẩn đoán leader, followers và quorum health

### 11.1. Các lệnh đọc trạng thái không phá dữ liệu

```bash
# Trạng thái cluster và các nodes đang reachable:
rabbitmq-diagnostics cluster_status

# Lãnh đạo/member state của MỘT queue:
rabbitmq-queues quorum_status --vhost "/" "orders.qq"

# Trạng thái các queue trong vhost:
rabbitmqctl list_queues --vhost "/" \
  name type durable messages_ready messages_unacknowledged

# Kiểm tra node hiện tại có critical cho đa số hay không,
# hữu ích trước khi stop/rolling upgrade:
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Cú pháp flag thay đổi giữa CLI tool/versions; ví dụ ở đây theo các trang hiện hành. Chạy `--help` khi cluster đang dùng phiên bản khác. Mọi lệnh cần quyền hợp lệ trên môi trường được phép.

### 11.2. Quorum status là bằng chứng quan trọng nhất

Output có thể mô tả (mang tính sơ đồ):

```text
Queue: orders.qq
Leader: rabbit@a
Members:
  rabbit@a  leader    online
  rabbit@b  follower  online
  rabbit@c  follower  online

Majority required = 2 / total members = 3
```

**Đây là output minh họa, không phải output nguyên văn của một CLI version cụ thể.** Giá trị thực có thể có commit/index/raft state hoặc AZ columns, tùy RabbitMQ release.

### 11.3. Chẩn đoán cluster_status chưa đủ

`rabbitmq-diagnostics cluster_status` cho biết nodes/cluster connectivity, nhưng quorum membership là tập con của cluster nodes. Cần kết hợp:

1. Danh sách nodes reachable.
2. `quorum_status` của queue có vấn đề.
3. Queue leader và số members healthy/caught-up.
4. Publisher confirms/returns/unknown outcomes.
5. Consumer Ready/Unacked và DB/downstream latency.
6. Resource alarms disk/memory/network.
7. Khepri metadata issues khi declare/bind/policy operations.

### 11.4. Kiểm tra quorum-critical trước bảo trì

Một node có thể đang là **member cuối cùng cần thiết** để hàng loạt quorum queues còn majority. Trước khi stop/rolling upgrade, chạy `rabbitmq-diagnostics check_if_node_is_quorum_critical` trên node dự định dừng, và kiểm broker/queue health.

**Không** có chuyện “cứ mỗi lần chỉ stop một node là luôn an toàn”: nếu một member khác đã down, việc stop thêm một node có thể làm nhiều queues mất majority.

### 11.5. Lưu lại bằng chứng trước failover lab

```text
queue: orders.qq
RabbitMQ version: 4.4.x
members: A, B, C
leader before: A
online members before: 3
publisher confirmed eventIds: E-01..E-20
consumer applied eventIds: E-01..E-10
inflight/unacked eventIds: E-11..E-12
planned fault: stop A (ONLY dedicated lab)
leader after: B/C
eventual remaining logical events: E-11..E-20
duplicates tolerated: yes, but effectCount per eventId == 1
```

Không thể xác nhận reliability chỉ bằng ảnh giao diện với queue Ready=0: nó có thể nghĩa consumers đã ACK, message chưa vào queue, message Unacked hoặc message đã bị xóa theo TTL/policy.

## 12. Safety khác availability, durability và exactly-once

| Mệnh đề | Có thể phát biểu thế nào? | Cần điều kiện |
|---|---|---|
| Queue vẫn hoạt động khi mất 1/3 members | Có, nếu 2/3 còn kết nối và đủ quorum | Healthy group of 3 |
| Message publisher-confirmed được bảo vệ khỏi một member failure | Có theo quorum data safety contract | Majority persisted/available, không xóa data/queue |
| Queue sẵn sàng khi mất 2/3 members | **Không** | Không còn majority |
| Publisher basicPublish return nghĩa committed | **Không** | Phải dùng confirms |
| Publisher confirm ACK nghĩa consumer xử lý xong | **Không** | Đó là transport receipt |
| RabbitMQ loại duplicate có cùng messageId | **Không mặc định** | Consumer idempotency |
| Cùng queue giữ thứ tự xử lý side effects | Không với nhiều consumers/retry | Aggregate version gate/serial processing |
| 3-node cluster ⇒ mọi queues 3 replicas | **Không** | Kiểm từng queue membership |
| 3 replicas trong một host ⇒ chịu được host crash | **Không** | Cần failure domains độc lập |
| WAL/replication ⇒ không cần backup | **Không** | DR/retention, accidental deletes vẫn có thể |
| Quorum Raft ⇒ zero-latency failover | **Không** | Election window có thể làm ngưng operations |
| Đặt `durable=true` cho classic thành quorum | **Không** | Cần queue type `quorum` tại declaration |

### 12.1. Không đồng nhất thuật ngữ consistency và delivery guarantee

Raft cung cấp **đồng thuận về queue state** trong failure model cho phép. At-least-once delivery phụ thuộc **consumer ACK** và **publisher retry**. Exactly-once business effect cần **application idempotency/transactions**.

Một hệ thống có quorum queue nhưng consumer ACK trước DB COMMIT vẫn có thể mất business effect. Một hệ thống có consumer dedup tốt nhưng publisher không dùng confirms/outbox vẫn có thể không publish một event đã commit ở DB.

### 12.2. Kiểm network partition không phải chaos tùy ý trên production

Mô phỏng network partition hoặc stop leader là **fault injection có tác động**. Chỉ làm trên dedicated cluster lab với tài nguyên thuộc quyền, không kill node production, không block inter-node network hay xóa volumes đang chạy việc thật.

## 13. Hiệu năng và chi phí của consensus

Raft không miễn phí:

- Leader cần CPU/network để điều phối operations.
- Followers dùng disk và network để replicate.
- Quorum commit phụ thuộc đủ members, RTT và storage latency.
- Publisher confirm throughput chịu ảnh hưởng batching/in-flight window.
- Leader chuyển node có thể tạo connection forwarding hop mới.
- Queue lớn/backlog/Unacked có thể gây WAL, segment, compaction pressure.
- Nhiều quorum queues sinh nhiều nhóm Raft, scheduler/metadata overhead.
- Chạy replicas trên AZ xa có thể tăng confirm latency và election sensitivity.

### 13.1. Không hứa throughput tuyến tính theo số replicas

Với một queue:

```text
N=3, Q=2: ghi log replicated và majority confirm.
N=5, Q=3: nhiều replicas/acks hơn, tăng fault tolerance.
```

N=5 không giúp một queue có năm leaders xử lý song song; **vẫn có một leader** tại một thời điểm. Nếu workload cần throughput cao, cân nhắc partition thành nhiều queues theo business key và cân bằng leaders; hoặc RabbitMQ Streams cho append-only/replay workloads.

### 13.2. Quorum vs classic/stream theo use case

| Use case | Gợi ý |
|---|---|
| Work queue quan trọng, nhiều consumers, cần HA/data safety | Quorum queue |
| Queue tạm, exclusive/reply-to ngắn hạn | Classic queue phù hợp hơn |
| Cực thấp latency, không cần replicated queue safety | Đánh giá classic |
| Log lớn, replay nhiều consumers, backlog hàng triệu messages | Xem RabbitMQ Streams |
| Strict business ordering xuyên nhiều consumer groups | Thêm version gate/partitioning, không chỉ queue type |
| Command cần exactly-once external payment | Idempotency/outbox/reconciliation; quorum không đủ |

RabbitMQ 4.4 đã tối ưu quorum queue qua các phiên bản, nên không kết luận mọi quorum queue luôn chậm hơn classic trong mọi benchmark. Nhưng **consensus, disk/network và majority** vẫn tạo trade-off không thể bỏ qua.

### 13.3. Không tuning Raft internals khi thiếu số liệu

Các tham số `quorum_queue.wal_*`, segment size và replication batch trong RabbitMQ 4.3+ là advanced configuration, có thể ảnh hưởng memory/disk/latency. Trước khi thay:

1. Ghi baseline p50/p95/p99 publish confirm latency.
2. Ghi queue depth, Unacked, disk write latency, WAL/segment sizes.
3. Load test failure modes, không chỉ happy path.
4. Tham khảo tài liệu/support đúng version.
5. Thử trên staging, giữ rollback plan.

Việc giảm fsync/batch chỉ để benchmark đẹp có thể thay data safety profile hoặc tăng storage overhead; không khuyến nghị làm trong bài nhập môn.


## 14. Lab ba node: quan sát leader/follower và publisher confirm

Lab này dùng **ba RabbitMQ containers độc lập trên một máy** để học election/quorum. Nó có thể chứng minh broker process failover, **không** chứng minh khả năng sống sót khi mất cả host, ổ đĩa, rack hay AZ.

**Mục tiêu:** tạo một quorum queue đúng ba members, publish 12 events có confirm, quan sát leader/member status, dừng leader của **lab riêng**, rồi consume các messages đã confirmed và kiểm redelivery với message Unacked.

### 14.1. Điều kiện và giới hạn an toàn

- Có Docker/Compose và tài nguyên đủ chạy ba RabbitMQ nodes.
- Dùng RabbitMQ 4.4.x, Java 17+ và RabbitMQ Java AMQP 0.9.1 client 5.x.
- Cổng local `5672`, `5673`, `5674` và `15672` phải trống. Nếu đang dùng, đổi port trong Compose và biến môi trường Java.
- **Không chạy Docker stop, join_cluster hoặc thay đổi member trên production.**
- Lab dùng user/pass mẫu, chỉ bind ports vào `127.0.0.1`, không lộ ra mạng.
- Mỗi container có Docker volume **riêng**; ba containers cùng host không bằng ba failure domains.

### 14.2. Compose mô phỏng ba RabbitMQ nodes

Lưu đoạn sau thành `compose.yaml` **trong một thư mục lab do người học sở hữu**; không lưu vào module nguồn đang được tạo bởi Worker:

```yaml
name: quorum-raft-training

services:
  qq1:
    image: rabbitmq:4.4.1-management
    container_name: qq-raft-1
    hostname: qq1
    environment:
      RABBITMQ_ERLANG_COOKIE: "local-lab-cookie-change-me"
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - qq1data:/var/lib/rabbitmq

  qq2:
    image: rabbitmq:4.4.1-management
    container_name: qq-raft-2
    hostname: qq2
    environment:
      RABBITMQ_ERLANG_COOKIE: "local-lab-cookie-change-me"
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass
    ports:
      - "127.0.0.1:5673:5672"
    volumes:
      - qq2data:/var/lib/rabbitmq

  qq3:
    image: rabbitmq:4.4.1-management
    container_name: qq-raft-3
    hostname: qq3
    environment:
      RABBITMQ_ERLANG_COOKIE: "local-lab-cookie-change-me"
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: labpass
    ports:
      - "127.0.0.1:5674:5672"
    volumes:
      - qq3data:/var/lib/rabbitmq

volumes:
  qq1data:
  qq2data:
  qq3data:
```

Khởi chạy các containers **lần đầu trên môi trường lab rỗng**:

```bash
docker compose up -d

docker exec qq-raft-1 rabbitmq-diagnostics ping
docker exec qq-raft-2 rabbitmq-diagnostics ping
docker exec qq-raft-3 rabbitmq-diagnostics ping
```

Ba containers **ban đầu là ba RabbitMQ nodes độc lập**, không tự là một cluster. Kết nối chúng qua CLI khi đang chạy:

```bash
# RabbitMQ 4.1+ join_cluster tự thực hiện bước chuẩn bị,
# không cần stop_app/reset thủ công trước.
# Chỉ dùng với node lab vừa tạo, không có dữ liệu cần giữ.
docker exec qq-raft-2 rabbitmqctl join_cluster rabbit@qq1
docker exec qq-raft-3 rabbitmqctl join_cluster rabbit@qq1

# Chỉ khi hiển thị đủ rabbit@qq1, rabbit@qq2, rabbit@qq3
# thì mới thử queue group size=3.
docker exec qq-raft-1 rabbitmq-diagnostics cluster_status
```

Theo RabbitMQ 4.1+, `join_cluster` thực hiện các thao tác chuẩn bị/reset membership cần thiết; **không cần chạy `rabbitmqctl reset` thêm**. Việc join một cluster là hành động quản trị có thể mất dữ liệu trên node đích; chỉ làm trên hai lab nodes **chưa chứa dữ liệu cần giữ**. [RabbitMQ — Clustering and Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering).

### 14.3. Kiểm tra trước publish

Chỉ khi đủ cluster nodes online:

```bash
docker exec qq-raft-1 rabbitmq-diagnostics cluster_status

# Sau khi queue được tạo bởi Java:
docker exec qq-raft-1 rabbitmq-queues \
  quorum_status --vhost "/" "lab.qq.orders.<runId>"
```

Nếu cluster chỉ có một node hoặc các nodes chưa join, **đừng lấy lab declare group size=3 để suy rằng có ba replicas**.

### 14.4. Maven dependency và chế độ chạy

```xml
<dependency>
  <groupId>com.rabbitmq</groupId>
  <artifactId>amqp-client</artifactId>
  <version>5.36.0</version>
</dependency>
```

Java program dưới đây có ba chế độ:

- `publish`: declare exchange + 3-member quorum queue, bind và publish 12 messages có confirms.
- `leave-unacked`: nhận một delivery nhưng **cố ý đóng channel khi chưa ACK** để thấy redelivery (chỉ lab).
- `drain`: nhận các messages còn lại, log `redelivered` và ACK sau xử lý mô phỏng.

Cùng một `LAB_RUN_ID` qua các lần chạy để truy cập **cùng queue**. Khi chuyển kết nối sang node còn sống sau failover, thay `LAB_PORT`; consumer application production nên có **client address rotation/reconnect** thay vì chỉ cấu hình một host chết.

### 14.5. Mã Java hoàn chỉnh

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.TimeUnit;

public final class QuorumLeaderFollowerLab {

    private static final int NUMBER_OF_EVENTS = 12;

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: publish | leave-unacked | drain");
        }

        String mode = args[0];
        if (!Set.of("publish", "leave-unacked", "drain")
                .contains(mode)) {
            throw new IllegalArgumentException(
                    "Unsupported mode=" + mode);
        }

        String runId = env("LAB_RUN_ID", "raftdemo1");
        if (!runId.matches("[A-Za-z0-9_-]{1,20}")) {
            throw new IllegalArgumentException(
                    "LAB_RUN_ID must be 1..20 safe characters");
        }

        String queue = "lab.qq.orders." + runId;
        String exchange = "lab.qq.events." + runId;
        String key = "orders.created";

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(env("LAB_HOST", "localhost"));
        factory.setPort(Integer.parseInt(
                env("LAB_PORT", "5672")));
        factory.setUsername(env("LAB_USER", "labuser"));
        factory.setPassword(env("LAB_PASS", "labpass"));
        factory.setRequestedHeartbeat(15);
        factory.setAutomaticRecoveryEnabled(true);

        try (Connection connection =
                     factory.newConnection("qq-raft-" + mode + "-" + runId);
             Channel ch = connection.createChannel()) {

            switch (mode) {
                case "publish" ->
                        publishAll(ch, queue, exchange, key, runId);
                case "leave-unacked" ->
                        leaveOneUnacked(ch, queue);
                case "drain" ->
                        consumeAndAck(ch, queue);
                default ->
                        throw new IllegalStateException("Unreachable");
            }
        }
    }

    private static void publishAll(
            Channel ch, String queue, String exchange,
            String key, String runId) throws Exception {

        ch.exchangeDeclare(
                exchange, BuiltinExchangeType.DIRECT, true);

        Map<String, Object> args = new HashMap<>();
        args.put("x-queue-type", "quorum");
        args.put("x-quorum-initial-group-size", 3);

        // Phải có 3 cluster members eligible, không chỉ
        // ba containers chưa join.
        ch.queueDeclare(
                queue, true, false, false, args);
        ch.queueBind(queue, exchange, key);

        ch.confirmSelect();
        Set<String> returned = new HashSet<>();

        ch.addReturnListener(response -> {
            synchronized (returned) {
                returned.add(
                        response.getProperties().getMessageId());
            }
        });

        for (int i = 1; i <= NUMBER_OF_EVENTS; i++) {
            String eventId =
                    "E-" + runId + "-" + String.format("%03d", i);

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2) // Persistent
                            .contentType("text/plain")
                            .contentEncoding("UTF-8")
                            .timestamp(
                                    java.util.Date.from(Instant.now()))
                            .build();

            long start = System.nanoTime();

            ch.basicPublish(
                    exchange, key, true, props,
                    ("OrderCreated " + eventId)
                            .getBytes(StandardCharsets.UTF_8));

            // Đồng bộ từng message cho dễ giải thích
            // (không phải tối ưu throughput production).
            ch.waitForConfirmsOrDie(10_000);

            synchronized (returned) {
                require(!returned.contains(eventId),
                        "Unroutable event " + eventId);
            }

            double elapsedMs =
                    (System.nanoTime() - start) / 1_000_000.0;

            System.out.printf(
                    "CONFIRMED id=%s latencyMs=%.2f%n",
                    eventId, elapsedMs);
        }

        System.out.println(
                "PASS: " + NUMBER_OF_EVENTS
                + " publisher confirms, queue=" + queue);
        System.out.println(
                "NOW INSPECT: rabbitmq-queues quorum_status");
    }

    private static void leaveOneUnacked(
            Channel ch, String queue) throws Exception {

        ch.queueDeclarePassive(queue);

        // manualAck = false ở basicGet nghĩa là
        // broker CHƯA tự ACK delivery.
        GetResponse delivery = ch.basicGet(queue, false);
        require(delivery != null,
                "No message ready for leave-unacked test");

        String eventId =
                delivery.getProps().getMessageId();

        System.out.println("RECEIVED_BUT_NOT_ACKED "
                + eventId
                + " tag=" + delivery.getEnvelope().getDeliveryTag());

        // Quay về caller: try-with-resources đóng channel.
        // Broker có thể đưa delivery Unacked trở lại queue.
        // Chỉ làm kiểu này trên queue lab, không production.
    }

    private static void consumeAndAck(
            Channel ch, String queue) throws Exception {

        ch.queueDeclarePassive(queue);
        ch.basicQos(8); // Per-consumer prefetch

        Set<String> seenInThisProcess = new HashSet<>();
        int deliveries = 0;
        int idlePolls = 0;

        while (idlePolls < 25) {
            GetResponse delivery = ch.basicGet(queue, false);

            if (delivery == null) {
                idlePolls++;
                Thread.sleep(100);
                continue;
            }

            idlePolls = 0;
            deliveries++;

            String eventId = delivery.getProps().getMessageId();
            require(eventId != null && !eventId.isBlank(),
                    "Missing eventId");

            // Chỉ là mô phỏng xử lý business.
            // Production cần DB unique marker và COMMIT
            // trước khi ACK.
            boolean firstInThisProcess =
                    seenInThisProcess.add(eventId);

            System.out.printf(
                    "DELIVERY id=%s redelivered=%s firstSeen=%s%n",
                    eventId,
                    delivery.getEnvelope().isRedeliver(),
                    firstInThisProcess);

            ch.basicAck(
                    delivery.getEnvelope().getDeliveryTag(),
                    false);
        }

        System.out.printf(
                "DRAIN FINISHED deliveries=%d uniqueInProcess=%d%n",
                deliveries, seenInThisProcess.size());
        System.out.println(
                "In-memory dedup is NOT durable across restart.");
    }

    private static String env(
            String name, String fallback) {
        String v = System.getenv(name);
        return v == null || v.isBlank() ? fallback : v;
    }

    private static void require(boolean ok, String detail) {
        if (!ok) {
            throw new IllegalStateException(detail);
        }
    }
}
```

### 14.6. Chạy bài lab theo pha

Trên Linux/macOS/Git Bash, ví dụ sau cần chương trình đã được build cùng Java client dependency:

```bash
# Dùng một run ID riêng, không trùng học viên khác.
export LAB_RUN_ID=raftdemo1
export LAB_HOST=127.0.0.1
export LAB_PORT=5672

# Pha 1: broker 3 node đang khỏe.
java QuorumLeaderFollowerLab publish

# Pha 2: inspect leader và 3 members.
docker exec qq-raft-1 rabbitmq-queues \
  quorum_status --vhost "/" "lab.qq.orders.raftdemo1"

# Pha 3: nhận một delivery, cố ý chưa ACK, rồi đóng channel.
java QuorumLeaderFollowerLab leave-unacked
```

Lệnh `java QuorumLeaderFollowerLab` giả định classpath/dependency đã được thiết lập (ví dụ chạy qua Maven exec plugin hoặc IDE). Nếu đứng trong project Maven bình thường, chỉ gọi `java` với thư mục classpath đúng mới chạy được; không có client JAR sẵn trong JDK.

### 14.7. Dừng leader của cluster LAB rồi consume

Đọc `quorum_status` để biết leader hiện tại:

- Nếu leader là `rabbit@qq1`, **chỉ trong lab này** chạy `docker stop qq-raft-1`.
- Nếu leader là `rabbit@qq2`, chỉ trong lab chạy `docker stop qq-raft-2`.
- Nếu leader là `rabbit@qq3`, chỉ trong lab chạy `docker stop qq-raft-3`.

**Không tự động stop qq-raft-1 nếu đó không phải leader**, vì sẽ kiểm một follower failure khác. Ví dụ khi leader là qq1:

```bash
# CHỈ DÙNG trên lab riêng, sau khi xác nhận qq1 là leader.
docker stop qq-raft-1

# Còn qq2/qq3 giữ 2/3 majority, kiểm leader mới:
docker exec qq-raft-2 rabbitmq-queues \
  quorum_status --vhost "/" "lab.qq.orders.raftdemo1"

# Kết nối vào node còn sống để consume:
export LAB_PORT=5673
java QuorumLeaderFollowerLab drain

# Khôi phục node lab đã dừng:
docker start qq-raft-1

# Kiểm tra follower đã bắt kịp:
docker exec qq-raft-2 rabbitmq-queues \
  quorum_status --vhost "/" "lab.qq.orders.raftdemo1"
```

**Trong PowerShell**, đặt biến môi trường bằng `$env:LAB_RUN_ID = "raftdemo1"`, `$env:LAB_PORT = "5673"`; không copy `export` nguyên văn. Các lệnh stop/start chỉ là thí nghiệm thủ công, không được tự chạy bởi worker soạn bài.

### 14.8. Oracle cần ghi lại

| Mốc | Bằng chứng |
|---|---|
| Cluster healthy | Ba nodes reachable trong cluster_status |
| Queue created | quorum_status hiển thị ba members trên ba nodes |
| Publisher safety | Mỗi eventId có publisher confirm ACK, không basic.return |
| Delivery Unacked | `leave-unacked` đọc đúng một eventId và không ACK |
| Leader fail | quorum_status thay leader sau election, vẫn 2/3 online |
| Data safety | 12 confirmed eventIds eventual available/consumed; không thiếu logical event |
| Redelivery | Event từng chưa ACK có thể xuất hiện với redelivered indication |
| Recovery | Leader cũ trở lại như member, follower catch-up |
| Business correctness | Trong production chỉ 1 DB side effect / logical eventId nhờ idempotency |

**Cảnh báo:** chương trình lab không có DB idempotency và không assert message count = 12 sau failover; kết luận data-safety mạnh cần test harness bền lưu eventIds/acks và fault injection đúng thời điểm. Quan sát local có thể thất bại vì cài đặt, load, routing hoặc queue không thật sự có 3 members.

### 14.9. Vì sao không thử loss majority trên cùng code này?

Dừng **hai nodes trong nhóm ba** có thể khiến cluster metadata Khepri mất đa số và queue không hoạt động, gây timeout/hang cho client. Chỉ thực hiện trên lab tách biệt, với thời gian phục hồi và logs đầy đủ. **Không dùng reset/delete volume khi mất quorum để ép bài test PASS**; hãy khởi động lại nodes còn data, xác minh log và health.

## 15. Spring AMQP: khai báo quorum queue, confirms và manual ACK

### 15.1. Khai báo Spring queue rõ queue type

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumOrderTopology {

    @Bean
    Declarables quorumOrderResources() {
        DirectExchange events =
                new DirectExchange("orders.events", true, false);

        Queue quorum = QueueBuilder.durable("orders.qq")
                .quorum()
                .withArgument("x-quorum-initial-group-size", 3)
                .build();

        Binding binding = BindingBuilder
                .bind(quorum)
                .to(events)
                .with("order.created");

        return new Declarables(events, quorum, binding);
    }
}
```

**Điểm cần kiểm:** `QueueBuilder.quorum()` và fluent `withArgument` phụ thuộc Spring AMQP version; nếu không có API `quorum()`, dùng `.withArgument("x-queue-type","quorum")` trong bản hỗ trợ. Đây là ví dụ khai báo **queue mới**, không dùng lại tên queue classic đã tồn tại.

### 15.2. Publisher confirms và returns

Spring Boot:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # Password đọc từ secret/environment
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Publisher minh họa:

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderQuorumPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderQuorumPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOnce(String eventId, String payload)
            throws Exception {

        MessageProperties properties = new MessageProperties();
        properties.setMessageId(eventId);
        properties.setContentType("application/json");
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                payload.getBytes(StandardCharsets.UTF_8),
                properties);

        CorrelationData correlation =
                new CorrelationData(eventId);

        rabbitTemplate.send(
                "orders.events", "order.created",
                message, correlation);

        CorrelationData.Confirm result =
                correlation.getFuture()
                        .get(10, TimeUnit.SECONDS);

        if (!result.isAck()) {
            throw new IllegalStateException(
                    "Publish NACK: " + result.getReason());
        }

        // Chỉ có ý nghĩa khi publisher returns và
        // mandatory routing đã thực sự enabled.
        if (correlation.getReturn() != null) {
            throw new IllegalStateException(
                    "Unroutable publish, eventId=" + eventId);
        }

        // Đã confirm transport, CHƯA có consumer result.
        // Caller phải lưu outbox trước khi gọi nếu cần
        // recovery khi confirm outcome UNKNOWN.
    }
}
```

Nếu `getFuture().get` timeout hoặc connection loss, không kết luận chắc publish thất bại; retry với **cùng eventId** từ nguồn bền. `getReturn()==null` không chứng minh intended business queue nếu route qua alternate exchange/queue khác hoặc returns không bật.

### 15.3. Consumer manual ACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderQuorumConsumer {

    private final OrderEventProcessor processor;

    public OrderQuorumConsumer(OrderEventProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
            queues = "orders.qq",
            ackMode = "MANUAL")
    public void handle(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties()
                .getDeliveryTag();

        try {
            // Bên trong: schema validation, idempotency
            // marker + business effect trong cùng DB TX.
            processor.processOnce(message);

            channel.basicAck(tag, false);
        } catch (PermanentPayloadException fatal) {
            // Chỉ chuyển vào DLQ nếu source queue có
            // DLX + binding/target đã được kiểm chứng.
            channel.basicReject(tag, false);
        } catch (TemporaryDependencyException transientFailure) {
            // CẢNH BÁO: requeue=true có thể hot-loop.
            // Chỉ dùng nếu policy quorum 4.3+ delayed retry
            // hoặc kiến trúc backoff bền đã cấu hình đúng.
            channel.basicReject(tag, true);
        }
    }
}
```

`OrderEventProcessor` và hai exception trong snippet là **application classes** do người học tự triển khai, không phải thư viện RabbitMQ.

**Không coi `catch Exception → basicNack(true)` là chính sách retry.** Lỗi data/permanent phải được phân loại; lỗi 503 có bounded retry/delay; unknown external side effect phải reconcile trước retry.

### 15.4. Spring AUTO khác broker autoAck

Trong Spring `AcknowledgeMode.AUTO`, container ACK khi listener trả thành công và có error handler xử lý lỗi. Nó **không** đồng nghĩa broker `autoAck=true`. Một listener dùng `@Async`/executor RAM rồi return có thể khiến container ACK **trước** business commit; cần durable inbox hoặc completion contract nếu xử lý bất đồng bộ.

### 15.5. Producer/consumer kết nối nhiều nodes

Một app production nên có danh sách node endpoints/load balancer với health checks và retry semantics, ví dụ Spring Boot có thuộc tính `spring.rabbitmq.addresses` theo version/config. Client reconnect tới node khỏe khi node đang giữ TCP chết; queue leader sẽ được RabbitMQ route nội bộ.

**Không** thiết kế mọi producer nối thẳng vào leader hostname được hardcode; leader có thể đổi sau election. Việc chọn node và tự khôi phục application transport khác với Raft leader election bên trong broker.

## 16. Quan sát failover trong ứng dụng Java/Spring

### 16.1. Vì sao một publisher connection sống không chứng minh queue hoạt động?

Client kết nối node C còn TCP healthy, nhưng `orders.qq` chỉ có A online trong nhóm A/B/C sau partition. TCP connection vẫn sống, RabbitMQ cluster_status có thể liệt kê local node, nhưng **quorum queue không có majority** nên publish confirmations không thể tiến lên theo kỳ vọng.

Có ba health checks khác nhau:

- **Node live:** socket/management health.
- **Queue available:** queue leader + majority reachable.
- **Application ready:** publisher confirms ổn và consumer/DB đáp ứng SLO.

Một `/health` chỉ ping RabbitMQ port không bảo đảm mức 2/3.

### 16.2. Bảo vệ publisher khi election kéo dài

- Bounded in-flight publish window, không giữ vô hạn hàng chục nghìn messages RAM.
- Correlated confirms; phân biệt ACK, NACK, RETURN, UNKNOWN.
- Timeout có backoff/jitter; không retry liên tục khi mất majority.
- Transactional outbox cho events đã commit business state.
- Circuit breaker/flow control khi queue, disk hoặc cluster unavailable.
- EventId ổn định để consumer khử trùng lặp.
- Metrics riêng cho confirm latency và số attempts chưa có kết luận.

### 16.3. Bảo vệ consumer khi redelivery

- Manual ACK sau DB commit/inbox handoff.
- Idempotency unique key `(subscription,eventId)` cùng business effect.
- Đừng suy `redelivered=false` nghĩa logical event mới; publisher retry có thể tạo queued copy mới chưa được redeliver.
- Bound prefetch/concurrency, tránh storm sau failover.
- Với external payment API cần provider idempotency và reconciliation.
- Không dựa vào number-of-deliveries như thứ tự nghiệp vụ.

### 16.4. Ví dụ consumer inbox transaction

```sql
CREATE TABLE processed_events (
    subscription VARCHAR(100) NOT NULL,
    event_id VARCHAR(150) NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (subscription, event_id)
);

-- Bên trong cùng transaction với business update:
BEGIN;

INSERT INTO processed_events(
    subscription, event_id, payload_hash
) VALUES (
    'order-consumer',
    :event_id,
    :payload_hash
)
ON CONFLICT DO NOTHING
RETURNING event_id;

-- CHỈ NẾU INSERT thành công:
-- UPDATE domain_table ...;

COMMIT;

-- CHỈ SAU COMMIT:
-- channel.basicAck(tag, false);
```

Nếu insert conflict, kiểm payload hash/aggregate identity để phân biệt **duplicate lành tính** với **eventId collision**; không bỏ qua một message có same eventId nhưng payload khác. Khi business effect ở API ngoài DB, transaction local không làm cho API call exactly-once.


## 17. Ma trận fault injection cho Raft, publisher và consumer

Bảng này là **kịch bản kiểm thử**, không phải kết quả đã thực thi. Mỗi case chỉ nên chạy trên cluster lab riêng, với eventIds duy nhất và bằng chứng được lưu ngoài broker.

| ID | Tình huống | Hành vi mong đợi | Oracle |
|---|---|---|---|
| **R-00** | 3/3 members khỏe | Leader + followers bình thường | `quorum_status` có 3 members |
| **R-01** | Mất một follower | 2/3 majority vẫn xử lý được | Publish/consume eventually tiến lên |
| **R-02** | Follower quay lại | Bắt kịp log | Member healthy/caught-up |
| **R-03** | Mất queue leader, followers còn healthy | Bầu leader mới | Leader name đổi, resume operations |
| **R-04** | Publish trong election | Confirm có thể trễ/NACK/UNKNOWN | Outbox retry same eventId |
| **R-05** | Confirmed trước khi leader mất | Không mất trong supported failure model | Tập confirmed IDs còn đủ |
| **R-06** | Entry chỉ trên leader, chưa majority | Không hứa an toàn | Có thể biến mất sau election |
| **R-07** | Mất 2/3 members | Không còn quorum | Tạm dừng/timeout, không split-brain |
| **R-08** | Partition 1–2 | Minority không thể commit | Không có hai committed histories |
| **R-09** | Network bình phục | Old member catch up | Log/queue state hội tụ |
| **R-10** | Client ở node non-leader | RabbitMQ route tới queue leader | Publish được confirm |
| **R-11** | Client ở node đã chết | Cần reconnect | Reconnect tới live endpoint |
| **R-12** | Consumer DB COMMIT, ACK mất | Redelivery có thể xảy ra | Unique marker, effectCount=1 |
| **R-13** | Consumer ACK trước DB COMMIT, crash | Business effect có thể mất | **FAIL design** |
| **R-14** | Publisher retry sau confirm UNKNOWN | Duplicate logical copies | Dedup stable eventId |
| **R-15** | Mandatory publish không có binding | basic.return rồi confirm ACK | Không coi business queue đã nhận |
| **R-16** | Alternate exchange route vào backup | Có thể không return | Kiểm intended destination |
| **R-17** | Cluster 5 nodes nhưng queue chỉ 3 members | Hai nodes còn lại không vote cho queue | Đếm đúng 3-member quorum |
| **R-18** | Thêm cluster node | Queue membership không tự tăng | So sánh members before/after |
| **R-19** | Add member khi quorum healthy | New replica nhận log | Member/catch-up status |
| **R-20** | Rebalance leader | Leader có thể đổi | Membership không đổi |
| **R-21** | Mất AZ chứa 2/3 replicas | Queue mất quorum | Failure-domain audit |
| **R-22** | 4.4 AZ-aware 3 AZ | 1 member mỗi AZ nếu điều kiện đủ | Quorum status AZ |
| **R-23** | CMR disabled | Không auto-grow | Config/status khớp |
| **R-24** | CMR enabled, follower tạm down | Không nhất thiết auto-replace | Hiểu trigger/auto_remove |
| **R-25** | Khepri metadata election | Metadata ops có thể bị trì hoãn | Metadata ≠ queue Raft |
| **R-26** | Disk alarm/slow WAL | Confirm latency tăng | Backpressure, bounded retries |
| **R-27** | Three containers cùng một physical host | Process failover OK nhưng host failure không được bảo vệ | Không tự gọi đó là multi-AZ HA |
| **R-28** | Classic queue redeclare thành quorum | Property equivalence failure | Migration required |
| **R-29** | Bật channel global QoS | Quorum queue channel error | Per-consumer QoS |
| **R-30** | Poison message redelivery liên tục | Policy/delivery-limit ảnh hưởng | Bounded retry + DLQ |
| **R-31** | Quorum dead-letter at-least-once, target unavailable | Pending/backpressure | Monitor dead-letter backlog |
| **R-32** | Publisher ACK, consumer offline | Queued message chờ xử lý | Không kết luận business success |
| **R-33** | Operator purge/delete queue | Replication không cứu accidental deletion | Backup/ACL/change process |

### 17.1. Đặt fault đúng cửa sổ thời gian

Muốn kiểm R-03:

```text
1. Quorum queue thực có 3 healthy members.
2. Publisher gửi 20 eventIds, nhận confirms, lưu ID ở file/log ngoài broker.
3. Dừng đúng node đang giữ leader (chỉ LAB).
4. Kiểm hai members còn lại elect leader mới.
5. Consume/đối chiếu tập 20 confirmed eventIds.
6. Khôi phục node đã dừng, đợi follower catch-up.
```

Muốn kiểm R-04, cần chặn **sau khi publish attempt được gửi nhưng trước khi client nhận confirm**. Sau đó retry same eventId từ outbox và xác nhận consumer side effects không bị lặp. Không lấy việc kill process ngẫu nhiên làm bằng chứng xác thực đúng failure window.

### 17.2. Các oracle cần tách biệt

```text
Logical event count:        1
Publisher attempts:         >= 1, có thể 2
Queue copies/deliveries:    >= 1, có thể nhiều
Business effect count:      <= 1
```

Raft không cam kết mỗi eventId chỉ có một queued copy. Với test leader fail, điều cần bảo vệ là **không mất message đã confirmed trong điều kiện data safety hỗ trợ** và không có committed log xung đột; với business, cần durable dedup để không lặp effect.

### 17.3. Ready=0 không chứng minh data safety

Queue `messages_ready=0` có thể vì:

- Consumer đã ACK thành công.
- Delivery đang Unacked.
- Publisher chưa route message tới queue.
- Message đã TTL expire/overflow/đi DLX.
- Queue chưa có healthy leader để nhận thêm.
- Message bị consume và đã archived ở nơi khác.

Test phải giữ danh sách eventIds, publisher confirms, observed deliveries, DB committed effects và trạng thái retention/DLQ. Trong test Raft, tắt những policy có thể xóa message theo nghiệp vụ để không nhầm TTL expiration với mất log.

## 18. Quan sát và cảnh báo production

### 18.1. Những tín hiệu cần theo dõi

| Tín hiệu | Câu hỏi |
|---|---|
| Queue leader node | Leader đang ở đâu, có thay đổi bất thường? |
| Members online/total | Queue còn đa số không? |
| Follower lag | Có replica chậm cần catch-up? |
| Election frequency | Network/disk có gây leader churn? |
| Publisher confirm rate | Broker xác nhận được bao nhiêu publish/s? |
| Publisher confirm p95/p99 | Quorum commit latency tăng? |
| Publisher NACK/UNKNOWN | Failover/connection issues? |
| Basic.return/unroutable | Exchange binding thiếu hoặc sai? |
| Ready/Unacked | Backlog và consumer in-flight? |
| Consumer redelivery rate | Crash/ACK loss/poison loops? |
| Quorum storage/WAL/segment pressure | Disk/compaction có nghẽn? |
| Disk/memory alarms | Broker có block publishers? |
| Client reconnect count | Client networking ổn? |
| Per-node queue leaders count | Leader bị dồn vào một node? |
| Per-AZ member distribution | Một AZ lỗi có làm mất đa số? |
| DLQ oldest age/delivery-limit | Error processing có được triage? |
| Business duplicate suppressed | Idempotency có hoạt động? |

Tên trong bảng là **các tín hiệu cần instrument**, không khẳng định RabbitMQ Prometheus exporter cung cấp sẵn tên metric chính xác như trên. Phối hợp UI, exporter metrics, read-only CLI, log và tracing. Không dùng `eventId` làm metric label cardinality cao.

### 18.2. Cảnh báo thiết thực

1. **Mất quorum:** online members dưới majority, báo khẩn.
2. **Degraded quorum:** online đúng majority, không stop member khác.
3. **Leaderless kéo dài:** election không hoàn thành theo SLO.
4. **Confirm latency p99 tăng:** kiểm Raft log/storage/network RTT.
5. **Election churn:** xem packet loss, overload, disk stalls.
6. **Follower lag tăng:** kiểm I/O, inter-node link, node recovery.
7. **Publisher UNKNOWN tăng:** outbox lag và duplicate attempts có thể tăng.
8. **Redelivery sau failover tăng:** kiểm consumer idempotency/ACK.
9. **Topology change trả NO_ROUTE:** không coi confirm ACK là route vào queue.
10. **Một AZ chứa hai members:** cảnh báo architecture risk trước outage.

### 18.3. Dashboard nên tách bốn tầng

```text
[Cluster & Khepri]
  reachable nodes, metadata operations, resource alarms

[Queue Raft]
  per-queue leader, online/total members, election changes, lag

[Publisher transport]
  confirms, returns, unknown outcome, outbox pending age

[Consumer/business]
  Ready, Unacked, redelivery, DLQ, processed_events, DB latency
```

Một dashboard chỉ hiển thị cluster CPU/RAM hoặc queue Ready không đủ để đánh giá Raft availability hay business correctness.

### 18.4. Structured log minh họa

```json
{
  "eventId": "E-201",
  "queue": "orders.qq",
  "queueType": "quorum",
  "leader": "rabbit@qq2",
  "membersTotal": 3,
  "membersOnline": 2,
  "publisherConfirm": "ACK",
  "publisherReturn": false,
  "consumerRedelivered": true,
  "idempotencyResult": "DUPLICATE_SUPPRESSED",
  "traceId": "tr-72c9"
}
```

Đây là bản ghi ứng dụng tổng hợp, **không phải** RabbitMQ tự cung cấp toàn bộ JSON đó. Không đưa payload chứa token/thông tin thanh toán vào log thiếu bảo vệ.

## 19. Runbook khi queue mất leader hoặc majority

### Bước 1 — Ghi rõ ngữ cảnh và giới hạn sự cố

```text
RabbitMQ version:
Vhost/queue:
Queue type:
Declared members:
Online/healthy members:
Leader before/after:
Publisher confirmed / unknown eventIds:
Unacked consumer deliveries:
Node/network/disk alarms:
```

Không giả định mọi quorum queues cùng hỏng; các nhóm Raft có thể có members khác nhau.

### Bước 2 — Chạy chẩn đoán read-only

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status --vhost "/" "orders.qq"
rabbitmq-diagnostics check_if_node_is_quorum_critical
rabbitmqctl list_queues --vhost "/" \
  name type messages_ready messages_unacknowledged
```

Kiểm logs election, connectivity, disk, network và client returns. Phân biệt Khepri metadata vs queue Raft issues.

### Bước 3 — Nếu mất follower nhưng vẫn còn đa số

Bảo toàn majority còn hoạt động, không tiếp tục rolling restart node khác. Kiểm disk/volume, nodename/DNS/Erlang cookie, inter-node networking và logs. Phục hồi follower với data gốc, đợi catch-up trước khi bảo trì tiếp.

### Bước 4 — Nếu mất leader nhưng còn đa số

Quan sát election; cho clients ở node lỗi reconnect sang endpoint còn sống. Publisher giữ outbox và xử lý confirmations UNKNOWN bằng same eventId; consumers chuẩn bị redelivery. Không thay membership chỉ vì queue cần vài giây bầu leader.

### Bước 5 — Nếu mất đa số

Dừng thay đổi có thể làm mất thêm data. Ưu tiên phục hồi các members/volumes gốc. Không xóa queue, reset broker hoặc forget_cluster_node để ép availability khi chưa phân tích data state và DR. Nếu data của đa số mất vĩnh viễn, báo tình trạng **không thể tự khôi phục bằng Raft bình thường**, chuyển quy trình disaster recovery có phê duyệt.

### Bước 6 — Sau khi phục hồi

- Xác nhận leader và số members healthy.
- Đợi follower catch-up, kiểm alerts/confirm latency ổn định.
- Đối chiếu confirmed eventIds với consumer effects, backlog và DLQ.
- Reconcile publisher UNKNOWN; retry same eventId nếu cần.
- Xác minh redelivery không gây double business effect.
- Cập nhật failure matrix/regression test, xem lại AZ placement/maintenance guard.

## 20. Anti-pattern dễ mắc khi dùng quorum queues

| Nhận định/hành vi sai | Nguyên nhân | Sửa thế nào |
|---|---|---|
| “Cluster ba node ⇒ mọi queue ba replicas” | Queue membership riêng | Xem quorum_status từng queue |
| “Một cluster chỉ có một Raft leader” | Mỗi queue có Raft group riêng, Khepri nhóm khác | Phân biệt roles |
| “Leader mất ⇒ follower bất kỳ tự ghi” | Cần election/quorum/log safety | Đợi leader hợp lệ |
| “Không đủ majority vẫn nhận ghi để không downtime” | Split-brain risk | Phục hồi quorum |
| “N=4 chắc chắn hơn N=3” | Cùng chịu một member failure | Chọn group size theo F |
| “Publisher ACK là consumer ACK” | Hai milestones | Dùng confirm và manual consumer ACK |
| “BasicPublish return nghĩa replicated” | Không có confirm | Bật publisher confirms |
| “Confirm timeout nghĩa chắc mất message” | Outcome UNKNOWN | Outbox retry same eventId |
| “RabbitMQ tự khử trùng theo messageId” | Không mặc định | Consumer unique marker |
| “ACK trước DB COMMIT vẫn an toàn nhờ Raft” | Raft không biết DB | ACK sau commit |
| “Rebalance leader làm queue có nhiều replicas hơn” | Membership độc lập | Add_member/CMR nếu cần |
| “Thêm node là mọi queue tự tăng members” | CMR opt-in, explicit membership | Kiểm queue membership |
| “Ba pods cùng host là ba AZ” | Cùng failure domain | AZ-aware placement đúng |
| “Đổi classic→quorum bằng redeclare” | Queue type immutable | Migration plan |
| “Raft tạo exactly-once business effect” | Redelivery/duplicate publish | Idempotency |
| “Dừng từng node lúc upgrade luôn an toàn” | Có thể đã degraded | Quorum-critical check |
| “Khepri leader là leader của orders.qq” | Hai Raft groups khác nhau | Chẩn đoán từng layer |
| “Có quorum nên không cần backup” | Operator deletion/catastrophic loss | Retention/DR |
| “Test chaos bằng cách stop production” | Rủi ro dịch vụ/dữ liệu | Dedicated cluster lab |

## 21. Bài tập tự kiểm tra

### Bài A — Nhận diện roles

Cluster A/B/C có `orders.qq` leader A, followers B,C và `payments.qq` leader B, followers A,C.

1. Có bao nhiêu leaders trong cluster? Node A có thể vừa leader vừa follower không?
2. Nếu A chết, queue nào cần election, queue nào chỉ mất follower?
3. Publisher kết nối C có gửi `orders.qq` được không?

**Đáp án:** Hai queue leaders riêng; A giữ roles khác nhau; orders cần election từ B+C, payments chỉ mất follower nếu B+C vẫn đủ quorum; client có thể kết nối C và RabbitMQ route tới leader.

### Bài B — Majority

Tính Q, F cho N=1,2,3,4,5,7 và giải thích vì sao N=4 thường không hơn N=3 về số lỗi chịu được.

### Bài C — Network partition 1–2

A từng leader, tách mạng khỏi B+C. Bên nào có quyền elect? A đang chạy có thể confirm messages mới không? Nếu A append một entry chưa majority thì message ấy có chắc còn sau reconnect không?

### Bài D — Confirmed và UNKNOWN

E1 có publisher ACK, E2 mất connection trước confirm. Leader sau đó chết.

- Safety của E1 khác E2 thế nào?
- Có được nói E2 chắc chắn mất không?
- Nếu retry E2, cần dùng ID và dedup ra sao?

### Bài E — Mandatory return

Exchange có thật nhưng thiếu binding. Publisher `mandatory=true` nhận `basic.return(NO_ROUTE)` rồi publisher confirm ACK. Có thể đánh dấu outbox event đã tới intended queue không? Tại sao?

### Bài F — Consumer redelivery

Consumer COMMIT inventory reservation rồi ACK bị mất. New leader redeliver E-001. Viết schema processed_events unique và logic commit → ACK để không reserve hai lần. Tại sao `redelivered=false` không chứng minh eventId chưa từng xử lý?

### Bài G — Năm node, queue ba members

Cluster A–E nhưng queue chỉ A/B/C. B,C chết, D,E vẫn khỏe: vì sao queue không available? Có thể thêm D/E ngay khi quorum đã mất không?

### Bài H — AZ-aware placement

Cluster có A,B cùng AZ1; C AZ2; D,E AZ3. Một queue ba members được đặt A,B,C. Nếu AZ1 mất thì sao? Đề xuất placement một member mỗi AZ và cách kiểm `quorum_status` sau khai báo trên RabbitMQ 4.4.

### Bài I — Bảo trì rolling

Queue A/B/C có A down, B leader, C follower. Nếu stop B để upgrade thì điều gì xảy ra? Lệnh kiểm quorum-critical nào nên chạy trước?

### Bài J — Java lab

Chạy `publish` 12 events, `leave-unacked` một delivery, stop queue leader **chỉ trên lab**, rồi `drain` từ member khỏe. Lưu leader before/after, confirmed IDs và redelivery flag. Tại sao HashSet trong Java lab chưa là consumer idempotency bền?

### Bài K — Leader rebalance

Một cluster có 20 quorum queues, leaders đều dồn node A; members phân bố A/B/C. Rebalance có thể giúp gì, có thay membership không, có cần window bảo trì? Thêm D có tự tạo replicas ở D không?

### Bài L — Phân lớp timeout

Publisher bị timeout nhưng cluster_status thấy ba nodes; quorum_status của queue báo chỉ 1/3 healthy. Hãy phân biệt node live, metadata quorum, queue leader/majority và consumer business health.

### Bài M — Quorum ordering và DLX

E1 bị retry qua DLX rồi quay lại sau E2. Raft log consistency có bị phá không? Để giữ `aggregateVersion=1` trước `2` ở business handler, cần cơ chế nào ngoài Raft?

### Bài N — Chọn replication factor

Service đặt SLO publisher confirm p99 ≤ 50 ms, cần chịu một AZ outage với ba AZ. Khi nào chọn N=3/N=5? RTT và I/O quyết định ra sao? Vì sao không tăng N=7 chỉ vì muốn nhiều bản sao?

## 22. Checklist triển khai

- [ ] Hiểu quorum queue là Raft group độc lập; leader/follower tính theo từng queue.
- [ ] Queue type khai báo `quorum` ngay từ đầu; không redeclare classic cùng tên.
- [ ] Durable=true, exclusive=false, autoDelete=false phù hợp queue dài hạn.
- [ ] Group size thực tế xác nhận qua quorum_status, không suy từ args.
- [ ] Majority Q và số lỗi F được tính cho từng queue.
- [ ] Members phân bố trên failure domains/AZ thật.
- [ ] RabbitMQ 4.4 AZ-aware placement được cấu hình nếu phù hợp.
- [ ] Leader placement và membership placement được quản lý riêng.
- [ ] Không giả định thêm cluster node tự tạo queue replica.
- [ ] CMR target/auto-remove/enablement được hiểu trước khi bật.
- [ ] Membership change chỉ thực hiện khi healthy quorum còn hoạt động.
- [ ] Trước stop node, kiểm quorum-critical và các queues degraded.
- [ ] Publisher dùng confirms; xử lý ACK/NACK/RETURN/UNKNOWN.
- [ ] Mandatory routing/alternate exchange được xác minh.
- [ ] Có durable outbox/source để retry unknown với same eventId.
- [ ] Consumer manual ACK sau DB commit/durable inbox handoff.
- [ ] Consumer idempotent để xử lý redelivery, duplicate publish.
- [ ] Không dùng broker autoAck cho business effect quan trọng.
- [ ] Dùng per-consumer prefetch, không channel global QoS.
- [ ] Retry bounded, poison DLQ và error classification được test.
- [ ] Không hứa global FIFO hay exactly-once business từ Raft.
- [ ] Có circuit breaker/backpressure khi mất majority/flow control.
- [ ] Monitor leader changes, members health, lag, confirms, storage alarms.
- [ ] Có benchmark p50/p99 confirm latency và inter-node RTT.
- [ ] Không tuning Raft internal WAL/segments thiếu benchmark/support.
- [ ] Có DR/backup/retention và runbook khi majority mất vĩnh viễn.
- [ ] Không purge/reset/delete production queues hoặc volumes khi lỗi Raft.
- [ ] Chaos tests chỉ chạy trên dedicated lab được sở hữu.
- [ ] Đã thử confirmed vs unconfirmed và DB COMMIT vs consumer ACK loss.
- [ ] Xác minh version RabbitMQ/Spring/Java client trước dùng features mới.

## 23. Tổng kết và tài liệu tham khảo

**Bảy kết luận quan trọng:**

1. **Mỗi quorum queue có một leader và các followers thuộc một Raft group riêng.** Leader quyết định thứ tự operations, followers sao chép và bỏ phiếu khi election.
2. **Majority tính theo queue members, không phải số cluster nodes.** Ba members cần hai, năm members cần ba; mất majority thì queue không thể commit bình thường.
3. **Publisher confirm ACK được gắn với sự chấp nhận của quorum** đối với messages được route vào quorum queue. Message chưa confirmed có thể bị mất hoặc vẫn đã commit; khi UNKNOWN phải retry và dedup.
4. **Failover không có nghĩa zero pause/zero duplicate.** Deliveries Unacked có thể được redeliver; consumer cần manual ACK sau business COMMIT.
5. **Member placement khác leader placement.** Thêm node không tự tăng replicas; RabbitMQ 4.4 hỗ trợ AZ-aware placement và rebalance leaders có phạm vi riêng.
6. **Khepri metadata Raft khác queue Raft.** Từ RabbitMQ 4.3, chẩn đoán network partitions cần tách metadata leader và từng queue leader.
7. **Raft không thay application consistency.** Publisher outbox, confirm/return, consumer inbox/idempotency và business version checks mới hoàn thiện độ tin cậy end-to-end.

Tài liệu chính thức và nền tảng:

1. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, majority, leader/follower, group size, placement, operations và data safety.
2. [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): election, minority/majority, redelivery và Khepri từ 4.3.
3. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): quorum confirmations, returns, consumer ACK và unknown results.
4. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): replication/failover, clients và recovery.
5. [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering): manual cluster formation, node membership và maintenance.
6. [RabbitMQ — Clustering and Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering): metadata Raft store và `join_cluster` từ 4.1.
7. [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): quorum_status, add_member, delete_member, grow, shrink, rebalance.
8. [RabbitMQ — rabbitmq-diagnostics CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): cluster_status, check_if_node_is_quorum_critical.
9. [RabbitMQ 4.4 Release Highlights](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release): AZ-aware member placement.
10. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): confirms, manual ACK và connection recovery.
11. [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): queue declarations, bindings và QueueBuilder.
12. [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated confirms và returns.
13. [Spring AMQP — Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): acknowledgements, prefetch và container behavior.
14. [Raft Consensus](https://raft.github.io/): mô hình consensus, log replication, leader election và safety.

**Kết luận:** Raft giúp quorum queue thống nhất thứ tự log, giữ message state đã được xác nhận và bầu leader mới khi thiểu số members gặp sự cố. Nhưng một event chỉ hoàn tất công việc thực sự khi **publisher đã có kết quả publish đáng tin, message được route đúng queue, consumer commit an toàn và ACK sau commit**, với idempotency bảo vệ mọi lần thử lại. Đó là lý do leader/follower và Raft phải được hiểu song song với confirms, ACK và thiết kế nghiệp vụ — không chỉ nhìn ba RabbitMQ containers đang chạy.
