# Quorum queue giải quyết bài toán sao chép và an toàn dữ liệu nào

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tại sao một queue chỉ nằm ở một node không đủ chống mất dữ liệu khi node/ổ đĩa gặp sự cố; phân biệt **durability**, **replication**, **availability** và **business correctness**.
2. Mô tả **RabbitMQ quorum queue** như một queue bền vững có nhiều thành viên (replicas) sử dụng **Raft**, với **leader**, **followers**, **replicated log**, **majority commit** và **leader election**.
3. Tính số thành viên tối thiểu cần hoạt động: với nhóm `N` thành viên, **quorum = floor(N/2) + 1**, dung sai tối đa `floor((N−1)/2)` thành viên lỗi theo mô hình thông thường.
4. Phân biệt **số node trong RabbitMQ cluster** và **số members của một quorum queue**; giải thích vì sao cluster năm node không tự làm mọi queue có năm bản sao.
5. Nêu chính xác ranh giới dữ liệu được bảo vệ khi **producer dùng publisher confirms**, và rủi ro với message **chưa confirm**, consumer ACK mất, redelivery, duplicate.
6. Mô tả hành vi khi **leader down**, **mất minority**, **mất majority**, network partition, disk failure và recovery; không nhầm an toàn dữ liệu với phục vụ liên tục trong mọi tình huống.
7. Khai báo quorum queue bằng **Java AMQP 0-9-1** và **Spring AMQP**, dùng publisher confirms, `mandatory` returns, consumer manual ACK và idempotency.
8. Đánh giá lựa chọn quorum với classic queue và RabbitMQ Stream; nhận diện trade-off hiệu năng, chi phí lưu trữ, số queue, replication topology và ranh giới DLX/DLQ.
9. Lập kế hoạch thực hành, giám sát, thao tác cluster an toàn, và kiểm thử bằng sự cố giả lập **không gây mất dữ liệu production**.

## 1. Vấn đề xuất phát: một đơn hàng đã được nhận nhưng node lưu queue bị hỏng

Order Service publish `order.created.v1`; Billing Service nhận sự kiện để phát hành hóa đơn. Khi dùng một queue đặt trên một node, ứng dụng có thể gặp:

```mermaid
flowchart LR
    O["Order Service"] --> EX{"commerce.events<br/>exchange"}
    EX --> Q[("billing.jobs<br/>node A")]
    Q --> B["Billing Consumer"]
    X["Ổ đĩa / node A lỗi<br/>không khôi phục được"] -.-> Q
```

Nếu message được lưu **duy nhất trên node A**, việc node A bị mất vĩnh viễn có thể khiến dữ liệu trong queue mất theo. Thậm chí khi queue được khai báo **durable** và message có `deliveryMode=2`, điều đó chỉ nói đến cơ chế lưu bền trên **những ổ đĩa đang giữ dữ liệu**; nó **không tạo bản sao ở các node khác**.

Quorum queue được xây để giải quyết bài toán cụ thể: **một replicated work queue có thể tiếp tục giữ lịch sử trạng thái đã commit và thay leader khi một số members gặp lỗi**, miễn là các điều kiện quorum và durability còn thỏa.

### 1.1. Bốn khái niệm cần tách ngay từ đầu

| Thuật ngữ | Câu hỏi nó trả lời | Quorum queue hỗ trợ đến đâu? |
|---|---|---|
| **Durability** | Có ghi dữ liệu vào lưu trữ bền vững để vượt restart không? | Quorum queue là loại durable; lưu trạng thái trong replicated Raft log |
| **Replication** | Có nhiều bản sao ở các thành viên khác nhau không? | Có, theo membership của **từng queue**, không tự động trên mọi cluster node |
| **Availability** | Khi một node lỗi, queue còn nhận/giao message không? | Thường có khi **đa số members** vẫn phục vụ và leader mới được bầu |
| **Business correctness** | Hóa đơn có tạo đúng một lần, DB có commit không? | **Không tự giải quyết**: cần publisher confirms, manual ACK, idempotency/outbox |

**Chú ý:** quorum queue không phải giải pháp backup. Xóa queue, sai chính sách retention, credential bị lộ, lỗi ứng dụng ACK sớm hoặc sự cố phá hủy dữ liệu ở đa số replicas vẫn cần cơ chế bảo vệ khác.

### 1.2. Ví dụ một sự kiện có giá trị kinh doanh

```json
{
  "eventId": "evt-order-9001-created",
  "eventType": "order.created.v1",
  "orderId": "order-9001",
  "schemaVersion": 1,
  "createdAt": "2026-11-28T08:00:00Z"
}
```

**Khi Order nhận publisher confirm ACK**, nó có thể coi lần publish này đã được broker chấp nhận **theo semantics của các queue được route tới**, bao gồm quorum replication nếu đích là quorum queue. Điều đó **không chứng minh Billing đã xử lý event**, không thay cho hóa đơn trong Billing DB, và không loại trừ việc client gửi trùng vì confirm bị mất trước khi đến ứng dụng.

## 2. Quorum queue là gì?

**Quorum queue** là một kiểu queue RabbitMQ bền vững, được nhân bản, dựa trên thuật toán đồng thuận **Raft**. Queue có một tập hợp **members**; mỗi member nằm trên một RabbitMQ node khác nhau. Trong nhóm đó có một **leader** và các **followers**. Thay đổi trạng thái queue (nhận publish, điều phối delivery/ACK và các thao tác liên quan) được dẫn qua leader và đồng bộ tới followers theo cơ chế Raft.

```mermaid
flowchart TB
    P["Publisher"] --> E{"Exchange"}
    E --> L[("Node A<br/>Quorum member<br/>LEADER")]
    L <-->|"Raft log replication"| F1[("Node B<br/>Quorum member<br/>FOLLOWER")]
    L <-->|"Raft log replication"| F2[("Node C<br/>Quorum member<br/>FOLLOWER")]
    L --> C["Billing Consumer"]
    A["Commit khi có đa số members<br/>chấp nhận theo Raft"] -.-> L
```

### 2.1. Một quorum queue không phải một RabbitMQ cluster

**RabbitMQ cluster** gồm các broker nodes kết nối nhau, chia sẻ metadata/topology theo phiên bản/cấu hình. Một **quorum queue** là một queue logic có **membership riêng** (ví dụ chỉ trên node A, B, C), và các quorum queues khác có thể dùng members khác (A, C, D hoặc B, D, E).

Ví dụ cluster năm node:

```text
RabbitMQ cluster:  A  B  C  D  E   (5 nodes)

billing.jobs:     A  B  C         (3 members)
inventory.jobs:      B  C  D      (3 members)
shipping.jobs:    A        D  E   (3 members)

Mỗi queue có leader và majority RIÊNG.
```

Nếu node E lỗi, `billing.jobs` **không mất một member nào**. Nếu node A lỗi, `billing.jobs` còn B,C (2/3) nên có thể tiếp tục. Nếu B và C cùng lỗi, `billing.jobs` còn A (1/3) và **mất quorum**, dù toàn cluster vẫn còn A,D,E.

### 2.2. Vì sao Raft quan trọng?

Raft là cơ chế phân tán nhằm giữ một **thứ tự log được đồng thuận**. Để coi một thay đổi là đã commit, nhóm cần có bằng chứng một **đa số members** chấp nhận thay đổi phù hợp. Các đa số của cùng một nhóm luôn giao nhau ít nhất một thành viên, giúp ngăn hai phía chia cắt mỗi bên tự xác nhận lịch sử độc lập mâu thuẫn.

Trong RabbitMQ:

- **Leader** điều phối queue operations.
- **Followers** tái tạo Raft log và trạng thái.
- **Majority/quorum** là điều kiện then chốt cho commit/election và dữ liệu an toàn.
- **Leader election** cho phép một follower đủ điều kiện trở thành leader mới sau khi leader cũ không khả dụng.
- Một follower quay lại có thể đồng bộ trạng thái còn thiếu từ leader và tham gia nhóm bình thường.

Không cần tự triển khai Raft trong ứng dụng Java/Spring; RabbitMQ làm việc này. Nhưng ứng dụng vẫn phải sử dụng **publisher confirms** và **manual acknowledgements** để kết nối đúng với giới hạn bảo đảm của broker.

## 3. Phép tính majority và khả năng chịu lỗi

Với `N` members:

\[
\operatorname{quorum}(N) = \left\lfloor \frac{N}{2} \right\rfloor+1
\]

Trong điều kiện lỗi dừng (crash/không liên lạc được) và không có phá hủy dữ liệu ở các thành viên còn lại, số members có thể đồng thời không khả dụng nhưng nhóm vẫn còn quorum:

\[
\operatorname{failures\_tolerated}(N) = N-\operatorname{quorum}(N)
\]

| Members mỗi queue | Quorum tối thiểu | Member lỗi tối đa vẫn còn quorum | Nhận xét |
|---:|---:|---:|---|
| 1 | 1 | 0 | Không có khả năng dự phòng node |
| 2 | 2 | 0 | Không chịu được một node lỗi |
| 3 | 2 | 1 | Lựa chọn mặc định phổ biến, cân bằng an toàn/chi phí |
| 4 | 3 | 1 | Không hơn nhóm 3 về số lỗi chịu được |
| 5 | 3 | 2 | Đổi thêm tài nguyên để chịu được hai lỗi |
| 6 | 4 | 2 | Không hơn nhóm 5 về số lỗi chịu được |
| 7 | 4 | 3 | Chi phí/latency cao hơn; chỉ dùng khi có lý do cụ thể |

### 3.1. Vì sao thường dùng số lẻ?

Một nhóm bốn members vẫn cần 3 xác nhận, nên chỉ chịu được 1 lỗi — **không hơn nhóm ba**, trong khi cần lưu thêm một replica. Vì vậy nhóm **3 hoặc 5** thường hợp lý hơn 4 hoặc 6. Đây là **quy tắc lựa chọn topology**, không phải lời hứa mọi workload sẽ chạy nhanh ở số thành viên lớn.

### 3.2. Trong cluster ba node

```text
Queue billing.jobs = [A, B, C]
Quorum = 2

A sống, B sống, C hỏng     → 2/3, CÒN QUORUM
A hỏng, B sống, C sống     → 2/3, CÒN QUORUM (cần election nếu A là leader)
A sống, B hỏng, C hỏng     → 1/3, MẤT QUORUM
```

**Mất quorum chủ yếu ảnh hưởng khả năng tiếp tục vận hành/commit**, không tự chứng minh những message đã được confirm trước đó đã mất. Ngược lại, còn 2/3 nodes không có nghĩa client không thấy gián đoạn: còn thời gian election/reconnect và các publish chưa xác nhận cần xử lý kết quả chưa rõ.

### 3.3. Phân biệt lỗi node, lỗi zone và lỗi cả cụm

Ba members trên ba nodes cùng một rack/availability zone có thể bị hỏng cùng lúc vì mất nguồn/mạng zone. Để chống **common-mode failure**, hãy đánh giá **failure domains**:

- Ba members trên ba nodes thuộc **ba zones độc lập** nếu hạ tầng hỗ trợ và SLO cần.
- Đảm bảo node disks/power/network không cùng một điểm hỏng.
- Đánh giá network partition: majority phải có thể giao tiếp; traffic giữa zones có thể tăng latency.
- Theo RabbitMQ version, member placement không mặc định awareness theo availability zone; tính năng placement theo zone được bổ sung ở một số phiên bản mới (ví dụ từ 4.4).

Không gọi topology “HA đa vùng” chỉ vì nhìn thấy ba containers nằm trên **một host**.

## 4. Đường đi của một publish an toàn

### 4.1. Publish vào quorum queue

```mermaid
sequenceDiagram
    participant P as Order Publisher
    participant X as Exchange
    participant L as Queue leader A
    participant F1 as Follower B
    participant F2 as Follower C
    P->>X: basic.publish(msgId=evt-9001)
    X->>L: Route vào billing.jobs
    L->>F1: Replicate Raft log
    L->>F2: Replicate Raft log
    F1-->>L: Replica accepted
    Note over L,F1: Đã có majority 2/3<br/>theo điều kiện commit
    L-->>P: Publisher confirm ACK
    Note over P: Publish được broker xác nhận,<br/>chưa phải Billing DB commit
```

Trong thực tế có batching, disk operations và nhiều message in flight; sơ đồ là **mô hình khái niệm**, không phải trace chính xác từng packet của RabbitMQ.

### 4.2. Ý nghĩa của publisher confirm ACK

Đối với **quorum queue**, RabbitMQ chỉ xác nhận publish thành công cho client theo confirm semantics khi message đã được **chấp nhận an toàn bởi quorum members** của queue. Nếu cùng một publish được route tới **nhiều queues**, confirm từ broker gắn với điều kiện các queues được route tới chấp nhận message, không phải chỉ một queue ngẫu nhiên.

Nhưng:

- Producer phải **thật sự bật confirm mode** hoặc Spring correlated confirms; gọi `basicPublish` rồi return bình thường **không phải broker ACK**.
- Confirm ACK khi message **không route vào queue nào** không có nghĩa message đã được lưu: kết hợp `mandatory=true` + `basic.return` để phát hiện đường gửi không có đích.
- Nếu message chưa được confirm do timeout/mất kết nối, broker **có thể đã nhận hoặc chưa nhận**. Kết quả là **UNKNOWN**, có thể cần retry cùng event ID và idempotency.
- ACK publish không xác nhận consumer đã nhận, xử lý hay commit dữ liệu nghiệp vụ.
- Không có quorum khi cần commit ⇒ không thể khẳng định message mới được replicate an toàn.

### 4.3. Sự khác biệt với consumer ACK

| Xác nhận | Chiều dữ liệu | Ý nghĩa |
|---|---|---|
| Publisher confirm ACK | RabbitMQ → Order Publisher | Broker đã chấp nhận lần publish theo quy tắc của các queue đích |
| Consumer `basic.ack` | Billing Consumer → RabbitMQ | Consumer xác nhận delivery hoàn tất |
| Consumer `basic.nack`/`basic.reject` | Billing → RabbitMQ | Consumer từ chối/requeue theo flag và policy |
| Business DB commit | Billing DB | Đã lưu tác dụng phụ nghiệp vụ theo transaction/unique constraints |

**Quorum replication không thay cho consumer transaction**. Consumer ACK trước DB commit có thể làm broker xóa trách nhiệm về message ngay cả khi DB sau đó rollback.

### 4.4. Trường hợp publisher không nhận được confirm

```text
Publisher publish E
    ↓
Leader và follower commit E
    ↓
Broker phát ACK
    ↓
TCP connection đứt trước khi ACK đến ứng dụng
    ↓
Ứng dụng thấy TIMEOUT/UNKNOWN
    ↓
Retry publish E có thể tạo BẢN SAO
```

Để bảo vệ business:

- Giữ `eventId`/`messageId` ổn định khi retry cùng event.
- Dùng transactional outbox để không mất publish intent khi process crash.
- Consumer đặt unique key `(consumer_group, event_id)` hoặc business identity phù hợp.
- Không tạo eventId mới chỉ vì một attempt bị timeout.

**Kết luận:** quorum queue giúp bảo vệ message đã được xác nhận theo điều kiện majority, nhưng **không biến delivery thành exactly-once**.

## 5. Leader failover: khi node chứa leader bị hỏng

Giả sử `billing.jobs` có members A, B, C; A là leader. Một message E đã được publisher confirm ACK sau khi majority chấp nhận.

### 5.1. Trước sự cố

```text
Member A: LEADER    log chứa E
Member B: FOLLOWER  log chứa E
Member C: FOLLOWER  có thể đang bắt kịp

Quorum = 2/3
Publisher E đã được confirm ACK
```

Ngay cả khi C chưa thấy E vào đúng thời điểm publisher nhận ACK, **quorum-committed history** không phụ thuộc một leader duy nhất. Một leader mới được bầu hợp lệ phải tuân thủ các điều kiện an toàn của Raft, để không tự xác nhận lịch sử mâu thuẫn với phần đã commit.

### 5.2. A mất kết nối hoặc tắt

```mermaid
flowchart LR
    A[("A<br/>leader cũ<br/>DOWN")]
    B[("B<br/>follower → NEW LEADER")]
    C[("C<br/>follower")]
    B <-->|"Raft quorum 2/3 còn"| C
    P["Producer reconnect"] --> B
    R["Consumer recover"] --> B
```

Khi B,C còn liên lạc (2/3), Raft có thể bầu leader mới. Tuy nhiên:

- Client có thể thấy **một khoảng gián đoạn** trong lúc failover.
- TCP connection tới A có thể mất, channels và consumers trên connection đó phải phục hồi.
- Publisher confirm của các publish in-flight có thể **đến trễ, NACK hoặc không tới client**.
- Consumer deliveries chưa được ACK có thể **được giao lại** khi recovered.
- Dữ liệu đã commit và confirmed trước đó được thiết kế để còn an toàn miễn là điều kiện bảo toàn quorum/replicas thỏa.

RabbitMQ không hứa `0 ms downtime` trong leader election. Ứng dụng cần **reconnect/recovery, retry backoff và idempotency**.

### 5.3. Consumer đã xử lý nhưng ACK mất

```mermaid
sequenceDiagram
    participant Q as Queue leader
    participant B as Billing consumer
    participant DB as Billing DB
    Q->>B: basic.deliver(E)
    B->>DB: INSERT invoice / processed_event
    DB-->>B: COMMIT
    B->>Q: basic.ack(tag)
    Note over Q: Leader failover / connection drop<br/>ACK outcome chưa rõ
    Q->>B: Redeliver(E) sau recovery
    B->>DB: INSERT processed_event (unique key)
    DB-->>B: duplicate detected
    B->>Q: basic.ack(newTag)
```

**Consumer ACK không có một confirm packet tương đương publisher confirms**. Nếu consumer đã commit business transaction rồi mất ACK, duplicate delivery là điều phải dự phòng — kể cả với quorum queue.

### 5.4. Follower quay lại

Khi A hồi phục, member có thể đồng bộ Raft log còn thiếu từ leader hiện tại, thay vì ứng dụng phải tự copy messages giữa queues. Nhưng **thời gian bắt kịp phụ thuộc backlog, disk/network, Raft log/snapshot và version**. Một node vừa join lại chưa chắc đã hoàn tất catch-up ngay lập tức.

### 5.5. Không đồng nghĩa mọi lỗi đều có failover

Quorum queue chỉ còn 1/3 members thì **không thể tự bầu một leader ghi an toàn**. Không nên ép một node minority tự phục vụ writes vì làm vậy đánh đổi tính nhất quán dữ liệu.

**Câu hỏi đúng:** queue còn majority của **membership riêng** không? Không phải “RabbitMQ cluster còn chạy 3/5 nodes tổng cộng không?”.

## 6. Network partition và sự đánh đổi Consistency – Availability

### 6.1. Partition 2–1 của queue có ba members

```mermaid
flowchart LR
    subgraph MAJ["Partition A: 2 members"]
       A[("A")] <--> B[("B")]
    end
    subgraph MIN["Partition B: 1 member"]
       C[("C")]
    end
    MAJ -.->|"Liên lạc gián đoạn"| MIN
```

Phía A,B có thể giữ quorum. Phía C thiếu majority không được phép độc lập commit một lịch sử mới. Điều này giảm nguy cơ **split brain của cùng quorum queue**, nhưng nghĩa là client kết nối nhầm node/partition có thể chờ, fail hoặc cần route lại.

### 6.2. Partition chỉ một member còn reachable

Nếu client có thể liên lạc duy nhất với C và C không thể tiếp xúc A,B, queue operations cần quorum **không thể hoàn tất** dù RabbitMQ process trên C vẫn có thể trả TCP connection.

**Lưu ý:** một broker node process “UP” không đồng nghĩa mọi quorum queues trên node đó có leader và quorum. Trạng thái ứng dụng cần đánh giá **queue-level availability và publisher confirms**.

### 6.3. Partition 2–2 trong nhóm bốn

Với 4 members, majority là 3: chia 2–2 khiến cả hai phía đều thiếu quorum. Đây là ví dụ vì sao **tăng số chẵn không tự nâng khả năng chịu lỗi**. Nhóm ba members trong partition 2–1 vẫn có phía majority.

### 6.4. Data safety không phải bảo đảm không bao giờ mất

Nguyên tắc:

> Một message đã được RabbitMQ publisher-confirmed trên quorum queue được thiết kế để còn an toàn nếu **đa số members của queue không bị mất vĩnh viễn**, cùng các giả định của hệ thống lưu trữ và broker.

Những trường hợp ngoài phạm vi của lời hứa đơn giản:

- Xóa queue/vhost có chủ đích hoặc automation sai.
- Tất cả disks/replicas bị hỏng, mất dữ liệu cùng lúc.
- Backup/restore sai, data corruption không thể phục hồi, lỗi vận hành.
- Message chưa confirm trước network failure.
- Consumer ACK trước khi hoàn tất business commit.
- Message bị expired, dropped theo policy/limit, hoặc được consumer xử lý/reject có chủ ý.

**Một queue an toàn hơn trước node failure không đồng nghĩa dữ liệu có retention vô hạn, không thể bị delete, và không cần backup.**

### 6.5. Khi chọn giữa an toàn và khả dụng

Với order event quan trọng, tạm thời **từ chối writes khi mất majority** có thể tốt hơn chấp nhận writes trên minority rồi phát sinh hai lịch sử mâu thuẫn. Với telemetry best-effort, throughput/availability có thể quan trọng hơn replication, và classic/stream cùng kiến trúc phù hợp có thể tốt hơn.

Hãy viết rõ **RPO/RTO/SLO theo failure model**: ví dụ “chịu được một RabbitMQ node lỗi trong nhóm ba members, có leader failover và client recovery” là một yêu cầu cụ thể hơn nhiều so với “RabbitMQ HA tuyệt đối”.

## 7. Classic queue, quorum queue và stream: giải quyết ba bài toán khác nhau

| Tiêu chí | Classic queue | Quorum queue | RabbitMQ Stream |
|---|---|---|---|
| Trọng tâm | Work queue phổ thông | **Durable replicated work queue** | **Replicated append-only log/replay** |
| Message replication | Không tự replication theo kiểu quorum | Raft replication theo members | Stream replicas/leader, stream storage |
| Consumer semantics | ACK/xóa trách nhiệm message | ACK/xóa trách nhiệm message với replicated state | Consumer offset/checkpoint, dữ liệu tồn tại theo retention |
| Thứ tự | Queue order chịu concurrency/requeue | Ordered queue deliveries, vẫn có redelivery/concurrency | Log offset cho repeatable reads |
| Tính bền | Durable queue + persistent message | Queue durable, persisted Raft log | Log và retention policy |
| Qua lỗi node giữ queue | Có thể mất availability/dữ liệu nếu node/đĩa mất | Majority cho phép leader failover | Depends stream replication/offset và quorum |
| Chi phí | Thường thấp hơn cho use case đơn giản | Disk/network/CPU latency vì consensus | Disk/retention/replication, tối ưu cho log patterns |
| Workload phù hợp | Short-lived/simple queues và work ít yêu cầu replication | Orders, payments, jobs cần replication an toàn | Event history, fanout nhiều người đọc, long replay |

### 7.1. Durable classic không giống quorum

Một classic queue có `durable=true` và persistent messages có thể tồn tại qua restart **trên node sở hữu dữ liệu**. Nhưng nếu node/ổ đĩa mất không thể phục hồi, durable không biến nó thành replicated queue.

Với RabbitMQ phiên bản hiện đại, mô hình **classic queue mirroring cũ đã bị loại bỏ**; đừng lấy hướng dẫn policy `ha-mode` thời RabbitMQ 3.x làm cách tăng số bản sao classic queue ở 4.x. Nếu cần replicated work queue, **quorum queue** là lựa chọn chính thức để đánh giá.

### 7.2. Vì sao quorum không thay stream?

Một work queue thường có semantics **message được xử lý và ACK thì biến mất khỏi tập công việc**. Một event log/stream lại muốn **nhiều consumer groups đọc lại cùng lịch sử trong retention**, mỗi nhóm có offset riêng.

Nếu yêu cầu “mười consumer groups mỗi bên có thể replay dữ liệu 30 ngày”, stream có thể phù hợp hơn việc giữ 30 ngày backlog trong một quorum work queue. Nhưng stream không tự thực hiện ACK/xóa message theo từng work delivery như quorum queue.

### 7.3. Khi nào quorum đáng trả giá?

Hợp lý khi:

- Message là công việc có giá trị cao, mất là tốn chi phí lớn hoặc không tái tạo được.
- Queue có tuổi thọ dài, tên/topology ổn định.
- Có 3/5 RabbitMQ nodes và disk/network đủ tốt.
- Producer dùng publisher confirms, consumer manual ACK, business handler idempotent.
- Team có monitoring, backup, capacity planning và runbook failover.

Không nên chọn chỉ vì “quorum nghe an toàn hơn” cho **exclusive reply queues, temporary queue churn, test queues tạo/xóa liên tục, latency cực thấp hoặc backlog nhiều triệu messages** mà không đo tài nguyên. RabbitMQ docs khuyến nghị stream cho một số trường hợp backlog rất lớn/fanout đọc lại.

### 7.4. Đừng lẫn cluster size và queue type

Một RabbitMQ cluster ba node với **classic queue một member** vẫn không phải replicated queue. Ngược lại, một **quorum queue chỉ có một member** trên cluster ba node cũng không chịu được node failure. Giá trị đến từ **member group đủ lớn và phân tán qua failure domains**, không chỉ từ loại queue tên “quorum”.

## 8. Khai báo quorum queue: chọn queue type ngay lúc tạo

### 8.1. Những điều kiện khởi đầu

Để minh họa data safety qua lỗi **một member**, cần một RabbitMQ cluster lab có **ít nhất ba nodes phân biệt**, ví dụ:

```text
rabbit@rmq-a    10.10.10.11
rabbit@rmq-b    10.10.10.12
rabbit@rmq-c    10.10.10.13

Vhost: rabbitmq_lab
Queue: lab.qq.orders
Members mong đợi: 3
```

Đây là **địa chỉ minh họa nội bộ**, không phải cluster đang hoạt động. Nếu chỉ có một RabbitMQ broker local, vẫn có thể thử AMQP API với quorum queue **một member**, nhưng **không được tuyên bố đã kiểm thử failover/replication 3/3**.

### 8.2. AMQP 0-9-1: `x-queue-type=quorum`

```java
Map<String, Object> args = new HashMap<>();
args.put("x-queue-type", "quorum");
args.put("x-quorum-initial-group-size", 3);

channel.queueDeclare(
        "lab.qq.orders",
        true,     // durable: quorum yêu cầu durable
        false,    // exclusive: phải false
        false,    // autoDelete: phải false
        args
);
```

Đây là **fragment** với `channel` đã được khởi tạo. Với nhóm ba members, RabbitMQ chọn các nodes phù hợp trong cluster tại thời điểm declare. Khi cluster thực tế chỉ có một node, `x-quorum-initial-group-size=3` **không tự sinh ba RabbitMQ nodes**; số members thực tế phải kiểm tra lại bằng CLI/Management API.

### 8.3. RabbitMQ Java Client: chương trình khai báo độc lập

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.List;
import java.util.Map;

public class QuorumTopologyLab {
    public static final String EXCHANGE = "lab.qq.events";
    public static final String QUEUE = "lab.qq.orders";
    public static final String ROUTING_KEY = "order.created.v1";

    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Set RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setRequestedHeartbeat(30);
        factory.setAutomaticRecoveryEnabled(true);

        List<Address> endpoints = List.of(
                new Address("10.10.10.11", 5672),
                new Address("10.10.10.12", 5672),
                new Address("10.10.10.13", 5672)
        );

        try (Connection connection = factory.newConnection(endpoints);
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                    QUEUE,
                    true,
                    false,
                    false,
                    Map.of(
                        "x-queue-type", "quorum",
                        "x-quorum-initial-group-size", 3)
            );
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);
            System.out.println(
                    "Declared " + QUEUE
                    + "; verify actual members with broker CLI");
        }
    }
}
```

**Giải thích:**

- Danh sách `Address` là **các điểm broker client có thể kết nối**, **không** phải lệnh trực tiếp tạo đúng replicas trên các IP đó. RabbitMQ tự quản lý members; phải kiểm tra membership thực tế.
- `exchangeDeclare(...,durable=true)` + `queueBind` là routing topology; **exchange không tự replicate message queue thay Raft**.
- `durable=true`, `exclusive=false` và `autoDelete=false` là đặc tính của một quorum work queue tồn tại lâu dài.
- Nếu queue cùng tên đã tồn tại là classic hoặc có properties không tương đương, `queueDeclare` có thể báo `PRECONDITION_FAILED`. **Đừng xóa queue đang có dữ liệu** chỉ để chạy lab.
- Bật automatic connection recovery **không tự làm client gửi lại mọi publish in-flight có outcome chưa rõ**. Publisher vẫn phải quản lý confirms/retry.

### 8.4. Phân biệt queue type với default queue type (DQT)

`x-queue-type` là argument lúc khai báo. RabbitMQ còn có khái niệm **default queue type** ở vhost tùy phiên bản/cấu hình, nhưng để lab không mơ hồ hãy khai báo **tường minh `quorum`**.

Không đổi type của queue đã tồn tại bằng policy hoặc bằng `queueDeclare` với type khác: cần **migration tạo queue mới, chuyển routing/backlog, đối soát và decommission** có kiểm soát.

### 8.5. Kiểm tra membership trên broker

Từ shell có công cụ RabbitMQ:

```bash
rabbitmqctl list_queues -p rabbitmq_lab \
  name type durable messages_ready messages_unacknowledged

rabbitmq-queues quorum_status -p rabbitmq_lab lab.qq.orders
```

`rabbitmq-queues quorum_status` cho biết queue members/leader/trạng thái theo phiên bản RabbitMQ; xem output thật thay vì suy từ `queueDeclare`. Với container hoặc PowerShell, chạy CLI trong môi trường có quyền tương ứng.

## 9. Java Client: publish có confirms và kiểm tra không route

Chỉ publish bằng:

```java
channel.basicPublish(EXCHANGE, ROUTING_KEY, props, payload);
```

**không có nghĩa message đã được replication an toàn.** Cần confirm mode và xử lý returned/unconfirmed publishes.

### 9.1. Ví dụ một publish, một confirm window

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public class QuorumConfirmedPublisher {
    public static void main(String[] args) throws Exception {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setVirtualHost("rabbitmq_lab");
        factory.setUsername("lab_student");
        factory.setPassword(password);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setRequestedHeartbeat(30);

        List<Address> nodes = List.of(
                new Address("10.10.10.11", 5672),
                new Address("10.10.10.12", 5672),
                new Address("10.10.10.13", 5672)
        );

        String eventId = "evt-" + UUID.randomUUID();
        String json = """
                {"eventId":"%s","eventType":"order.created.v1",
                 "orderId":"order-9001","schemaVersion":1}
                """.formatted(eventId);

        AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .deliveryMode(2) // persistent; hữu ích nếu route sang classic
                        .build();

        try (Connection conn = factory.newConnection(nodes);
             Channel channel = conn.createChannel()) {
            // One outstanding publish trên channel này.
            AtomicBoolean wasReturned = new AtomicBoolean(false);
            channel.addReturnListener(
                    (replyCode, replyText, exchange, key, props, body) -> {
                        wasReturned.set(true);
                        System.err.printf(
                                "RETURN: exchange=%s key=%s reason=%s%n",
                                exchange, key, replyText);
                    });
            channel.confirmSelect();

            channel.basicPublish(
                    QuorumTopologyLab.EXCHANGE,
                    QuorumTopologyLab.ROUTING_KEY,
                    true, // mandatory: không route -> basic.return
                    properties,
                    json.getBytes(StandardCharsets.UTF_8));

            try {
                channel.waitForConfirmsOrDie(10_000);
            } catch (TimeoutException timeout) {
                // Publish outcome UNKNOWN: broker có thể đã nhận.
                System.err.println(
                        "UNKNOWN confirm for eventId=" + eventId);
                throw timeout;
            }
            if (wasReturned.get()) {
                throw new IllegalStateException(
                        "Broker confirmed an unroutable publish");
            }

            System.out.println(
                    "CONFIRMED by broker eventId=" + eventId
                    + " (business consumer may not have processed it)");
        }
    }
}
```

### 9.2. Vì sao tạo `eventId` một lần?

Trong code mẫu, ID được tạo một lần cho một logical event. **Nếu cần retry do publisher confirm timeout**, ứng dụng production phải **lưu event ID/payload ra durable outbox** và gửi lại cùng ID. Đừng chạy lại chương trình từ đầu rồi tạo một UUID mới cho cùng đơn hàng như thể là một business event khác.

### 9.3. Confirm ACK có loại trừ mọi lỗi routing không?

Không. `mandatory=true` phát hiện khi exchange **không route tới bất kỳ queue nào**. Nếu exchange route tới Analytics queue nhưng binding Billing queue thiếu, publish có thể vẫn được broker ACK và **không returned**.

Hãy kiểm tra topology theo **những consumer groups cần nhận sự kiện**, không chỉ xem confirm success.

### 9.4. Về thứ tự callback return và ACK

Với publish `mandatory` không route, RabbitMQ phát `basic.return` trước publisher confirm ACK. Ví dụ synchronous **chỉ có một outstanding publish** giúp theo dõi đơn giản; trong publisher đồng thời nhiều messages, một cờ `AtomicBoolean` không đủ để gắn return/confirm vào đúng `messageId`. Cần:

- Quản lý `channel.getNextPublishSeqNo()` trước mỗi publish.
- Dùng confirm/return callbacks kèm correlation.
- Giới hạn số publish in-flight.
- Xử lý `multiple=true` trong async confirm callbacks.
- Không share `Channel` bừa giữa nhiều publisher threads vì Channel không an toàn khi dùng đồng thời không điều phối.

### 9.5. Trường hợp một publish route tới hai quorum queues

```text
Topic exchange
    ├─ billing.jobs  (quorum 3 members)
    └─ audit.jobs    (quorum 3 members)
```

Publisher confirms của publish đến khi broker có kết quả chấp nhận từ các queues được route tới theo semantics; **không thể coi việc Billing quorum nhận là audit quorum đã nhận** nếu Audit đang không có majority. Trong ứng dụng cần quản lý timeout/NACK và availability của **tất cả** các queue đích quan trọng.

### 9.6. Lựa chọn production: transactional outbox

```sql
CREATE TABLE outbox_events (
    event_id VARCHAR(160) PRIMARY KEY,
    exchange_name VARCHAR(160) NOT NULL,
    routing_key VARCHAR(160) NOT NULL,
    payload JSONB NOT NULL,
    state VARCHAR(24) NOT NULL
        CHECK (state IN ('PENDING','IN_FLIGHT','SENT','UNKNOWN')),
    attempts INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    confirmed_at TIMESTAMPTZ
);
```

Thực hiện `INSERT order` và `INSERT outbox_event` trong **cùng database transaction**, sau đó relay publish với confirms và chỉ mark `SENT` khi được broker xác nhận cùng routing check hợp lệ. Nếu relay crash sau confirm nhưng trước mark SENT, có thể publish duplicate; consumer phải idempotent.

## 10. Consumer ACK, requeue và business idempotency

### 10.1. “Message được sao chép” không có nghĩa “công việc đã làm”

Kể cả khi `billing.jobs` có ba members và một event đã được publisher confirm:

```text
Quorum queue: E được commit trên majority
    ↓
Billing consumer nhận E
    ↓
Billing Service bắt đầu DB transaction
    ↓
Service crash hoặc DB timeout
    ↓
Nếu chưa ACK, RabbitMQ có thể redeliver E
```

Điều này là **mục tiêu của at-least-once consumption**: giảm nguy cơ mất cơ hội xử lý nhưng chấp nhận duplicate delivery. Business correctness phải dựa vào DB state/unique keys.

### 10.2. Sai và đúng về thứ tự ACK

| Cách xử lý | Khi consumer crash | Kết quả |
|---|---|---|
| `basicAck` trước DB commit | Queue có thể coi message đã xong dù DB rollback | Có thể mất business work |
| DB commit rồi `basicAck` | ACK có thể mất và event redeliver | Có thể xử lý trùng nếu code không idempotent |
| DB commit với idempotency rồi `basicAck` | Redelivery kiểm tra unique event ID và no-op | Giữ **business effect không trùng** |
| Catch mọi lỗi rồi ACK | Error bị nuốt, không còn retry | Anti-pattern |
| NACK requeue=true liên tục không backoff | Hot redelivery, CPU tăng, poison loop | Anti-pattern; cần retry budget |

### 10.3. Idempotent Billing DB

Ví dụ PostgreSQL:

```sql
CREATE TABLE billing_processed_events (
    consumer_group TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE billing_invoices (
    invoice_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id TEXT NOT NULL UNIQUE,
    event_id TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Với một event `E`:

```sql
BEGIN;

INSERT INTO billing_processed_events (consumer_group, event_id)
VALUES ('billing', :event_id)
ON CONFLICT (consumer_group, event_id) DO NOTHING;

-- Nếu INSERT bị conflict: event này đã xử lý,
-- không INSERT invoice lần hai.

INSERT INTO billing_invoices(order_id,event_id)
VALUES (:order_id,:event_id);

COMMIT;
-- Chỉ sau COMMIT, gửi AMQP basic.ack.
```

Đây là **SQL mô tả flow có branch trong ứng dụng**, không copy chạy nguyên xi mà không kiểm tra affected rows. Nếu cả hai inserts không nằm trong cùng transaction, có thể tạo dấu processed nhưng chưa tạo invoice.

### 10.4. Duplicate từ publisher khác với redelivery

Quorum queue có thể redeliver cùng delivery sau mất ACK, nhưng producer cũng có thể gửi hai **bản message riêng biệt** với cùng eventId do confirm timeout. Khi đó thuộc tính `redelivered` của message **không nhất thiết là true**, vì broker chưa từng giao bản mới trước đó.

Đừng dùng `redelivered=false` làm bằng chứng “event chưa xử lý bao giờ”. Chỉ business unique key/inbox mới giải quyết đúng lớp này.

### 10.5. Khi nào reject không requeue?

Payload JSON hỏng hoặc schema không hợp lệ có thể là **lỗi vĩnh viễn**: cân nhắc `basicReject(tag,false)` để dead-letter nếu source đã có DLX/parking queue, hoặc policy lỗi khác.

Lỗi DB tạm thời nên retry có **delay/backoff/giới hạn**, không NACK `requeue=true` vô hạn. Quorum queue có poison-message/delivery-limit behavior phụ thuộc RabbitMQ version và policy; vượt limit có thể bị dead-letter hoặc bị loại nếu không cấu hình DLX. **Bảo vệ data safety của quorum không tự tạo DLQ.**

## 11. Spring Boot + Spring AMQP: quorum topology, publisher và listener

Ví dụ gồm ba phần độc lập: topology, reliable publish và transaction-aware consumer.

### 11.1. Dependencies và cấu hình

Trong Spring Boot project dùng:

- `spring-boot-starter-amqp` cho `RabbitTemplate`, RabbitMQ listener containers.
- `spring-boot-starter-jdbc` và PostgreSQL JDBC driver cho business transaction.
- Jackson JSON/`ObjectMapper` (thường qua Spring Boot JSON support).

```yaml
spring:
  rabbitmq:
    addresses: 10.10.10.11:5672,10.10.10.12:5672,10.10.10.13:5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
  datasource:
    url: ${BILLING_DB_URL}
    username: ${BILLING_DB_USER}
    password: ${BILLING_DB_PASSWORD}
```

Địa chỉ là **ví dụ cluster lab**. Trong production, có thể dùng load balancer/Service Discovery/addresses list với TLS và topology phù hợp. Không hardcode mật khẩu. Hãy kiểm tra cú pháp `addresses`/TLS theo Spring Boot version đang dùng.

### 11.2. Topology Spring AMQP

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumAmqpTopology {
    public static final String EXCHANGE = "lab.qq.events";
    public static final String QUEUE = "lab.qq.orders";
    public static final String ROUTING_KEY = "order.created.v1";

    @Bean
    public Declarables quorumOrderTopology() {
        DirectExchange exchange =
                new DirectExchange(EXCHANGE, true, false);
        Queue queue = QueueBuilder.durable(QUEUE)
                .quorum() // x-queue-type=quorum
                .withArgument("x-quorum-initial-group-size", 3)
                .build();
        return new Declarables(
                exchange,
                queue,
                BindingBuilder.bind(queue)
                        .to(exchange).with(ROUTING_KEY));
    }
}
```

**Quan trọng:** `QueueBuilder.quorum()` giúp chọn loại queue ngay khi declare; ví dụ còn chỉ định `x-quorum-initial-group-size=3` nhất quán với lab Java. **Không** redeclare một queue classic tồn tại cùng tên thành quorum. Dù cùng queue type, broker/version vẫn có thể kiểm tra property equivalence của các arguments; nên dùng **một chủ sở hữu topology** (IaC/Java/Spring) và giữ declarations tương thích, tránh hai ứng dụng tự tranh quyền configure queue.

### 11.3. Publisher với correlated confirms

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QuorumSpringPublisher {
    private final RabbitTemplate rabbit;

    public QuorumSpringPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publish(String eventId, String json) throws Exception {
        // Giữ eventId ổn định qua các lần retry cùng logical event.
        MessageProperties p = new MessageProperties();
        p.setMessageId(eventId);
        p.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        p.setContentEncoding(StandardCharsets.UTF_8.name());
        p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8), p);
        CorrelationData cd = new CorrelationData(eventId);

        rabbit.send(
                QuorumAmqpTopology.EXCHANGE,
                QuorumAmqpTopology.ROUTING_KEY,
                message,
                cd);

        CorrelationData.Confirm result =
                cd.getFuture().get(10, TimeUnit.SECONDS);
        if (!result.isAck()) {
            throw new IllegalStateException(
                    "Broker NACK: " + result.getReason());
        }
        if (cd.getReturned() != null) {
            throw new IllegalStateException(
                    "Unroutable publish: " + cd.getReturned());
        }

        // Publisher confirmed; business consumer có thể chưa xử lý.
    }
}
```

**Ranh giới:** ví dụ này dùng synchronous wait cho **một event**. Production cần batching/async confirm, timeouts/UNKNOWN handling và transactional outbox. Nếu `getFuture().get` timeout, không coi message chắc chắn chưa nhận; giữ eventId và đối soát trước khi retry.

### 11.4. MANUAL ACK container

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QuorumConsumerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory quorumManualFactory(
            ConnectionFactory factory) {
        SimpleRabbitListenerContainerFactory container =
                new SimpleRabbitListenerContainerFactory();
        container.setConnectionFactory(factory);
        container.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        container.setPrefetchCount(5);
        container.setConcurrentConsumers(2);
        container.setMaxConcurrentConsumers(4);
        return container;
    }
}
```

**`AcknowledgeMode.AUTO` của Spring không giống AMQP `autoAck=true`**; Spring AUTO container có thể ACK sau khi listener return. Trong ví dụ dưới đây dùng MANUAL để nhìn rõ điểm commit/ACK. Prefetch chỉ giới hạn outstanding deliveries, không phải Raft quorum size và không tạo đúng-once business effect.

### 11.5. Billing service: commit transaction idempotently

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderEvent(String eventId, String orderId, int schemaVersion) {}

@Service
class BillingOrderService {
    private final JdbcTemplate jdbc;

    BillingOrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean process(OrderEvent event) {
        int first = jdbc.update(
                """
                INSERT INTO billing_processed_events(
                    consumer_group, event_id)
                VALUES ('billing', ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                event.eventId());

        if (first == 0) {
            return false; // Duplicate event; không tạo invoice lần nữa
        }

        jdbc.update(
                """
                INSERT INTO billing_invoices(order_id, event_id)
                VALUES (?, ?)
                """,
                event.orderId(), event.eventId());

        // Nếu insert invoice lỗi, transaction rollback cả dấu processed.
        return true;
    }
}
```

**Không tự gọi service method qua `this.process(...)`** nếu dựa vào Spring proxy cho `@Transactional`; tách service thành bean riêng và gọi qua dependency injection như listener bên dưới.

### 11.6. Listener: parse, commit rồi ACK

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Component
class QuorumBillingListener {
    private final ObjectMapper mapper;
    private final BillingOrderService service;

    QuorumBillingListener(
            ObjectMapper mapper, BillingOrderService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.qq.orders",
            containerFactory = "quorumManualFactory")
    public void consume(Message m, Channel channel) throws Exception {
        long tag = m.getMessageProperties().getDeliveryTag();
        OrderEvent event;

        try {
            event = parse(m);
        } catch (IllegalArgumentException invalid) {
            // Lỗi hợp đồng vĩnh viễn: cần DLX/parking nếu muốn giữ.
            channel.basicReject(tag, false);
            return;
        }

        try {
            boolean applied = service.process(event);
            System.out.printf(
                    "Billing %s eventId=%s%n",
                    applied ? "APPLIED" : "DUPLICATE",
                    event.eventId());
        } catch (DataAccessException transientOrConflict) {
            // Lab: không ACK; production cần phân loại DB transient
            // vs permanent, delay/backoff và retry budget.
            // Reject false chỉ an toàn nếu DLX/parking đã cấu hình.
            channel.basicReject(tag, false);
            return;
        }

        // Transaction đã commit hoặc duplicate đã xác nhận:
        channel.basicAck(tag, false);
    }

    private OrderEvent parse(Message message) {
        if (!MessageProperties.CONTENT_TYPE_JSON.equals(
                message.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException("Expected JSON");
        }
        byte[] bytes = message.getBody();
        if (bytes.length == 0 || bytes.length > 64 * 1024) {
            throw new IllegalArgumentException("Body size invalid");
        }

        JsonNode json;
        try {
            json = mapper.readTree(bytes);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException("Invalid JSON", ex);
        }

        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || json.path("eventId").asText().isBlank()
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1) {
            throw new IllegalArgumentException("Contract mismatch");
        }
        String eventId = json.path("eventId").asText();
        if (!eventId.equals(
                message.getMessageProperties().getMessageId())) {
            throw new IllegalArgumentException(
                    "AMQP messageId and body eventId mismatch");
        }
        return new OrderEvent(
                eventId,
                json.path("orderId").asText(),
                json.path("schemaVersion").intValue());
    }
}
```

**Quan trọng về lab:** ở phần 8, queue `lab.qq.orders` chưa có DLX. Nếu chạy code listener này rồi reject `requeue=false`, message có thể bị **loại khỏi queue** thay vì vào parking. Phần 13 sẽ bổ sung DLX policy/queue đích trước khi mô phỏng dữ liệu sai. Với dữ liệu có giá trị, **không chạy nhánh reject false trước khi có đường lỗi phù hợp**.

### 11.7. Một nhánh lỗi DB cần xử lý chính xác hơn trong production

`DataAccessException` có thể đại diện nhiều lỗi: mất kết nối DB, deadlock, unique constraint conflict do order đã có invoice từ event khác, schema mismatch. Không nên gọi mọi DB exception là transient rồi requeue nóng.

Production nên:

1. Phân loại theo SQLState/error code và business invariant.
2. Lỗi transient: retry với delay/backoff, cap và deadline.
3. Lỗi permanent/contract: reject không requeue **nếu có DLQ an toàn**.
4. Nếu DB commit đã hoàn tất nhưng consumer ACK mất: unique constraint/idempotency.
5. Nếu có tác dụng phụ ngoài DB (gửi email, gọi payment): dùng outbox/side-effect idempotency, không trông đợi một `@Transactional` tự rollback HTTP.

## 12. Thực hành failover ba members — điều cần quan sát

**Lab chỉ chạy trên một RabbitMQ cluster test được cấp quyền**, không dùng broker production. Nếu không có cluster ba node, người học vẫn làm được phần publish/consume để hiểu API, nhưng **không thể xác minh fault tolerance của ba replicas**.

### 12.1. Giả định của lab

```text
RabbitMQ version: 4.x hoặc phiên bản có quorum queues
Vhost: rabbitmq_lab
Node names: rabbit@rmq-a, rabbit@rmq-b, rabbit@rmq-c
Queue name: lab.qq.orders
Queue type: quorum
Group size thực tế: 3
Consumer: trước tiên tắt để giữ các messages đang ở ready
Publisher: bật confirms + mandatory
```

**Thứ tự:** trước khi dừng node, phải **xác minh quorum status có đủ ba members** và không có data/connection của ứng dụng khác dùng chung cluster.

### 12.2. Bước A — tạo queue và xác minh

1. Tạo cluster ba nodes theo hạ tầng lab (Docker Compose/Kubernetes/VM đã được chuẩn bị).
2. Tạo vhost `rabbitmq_lab` và principal `lab_student`, cấp permission đúng queues/exchanges trong lab.
3. Chạy `QuorumTopologyLab` (hoặc Spring topology, **không cần cả hai cùng provision**).
4. Kiểm tra:

```bash
rabbitmqctl list_queues -p rabbitmq_lab \
  name type durable messages_ready messages_unacknowledged

rabbitmq-queues quorum_status -p rabbitmq_lab lab.qq.orders
```

**PASS khi:** type là quorum, membership gồm **ba distinct RabbitMQ nodes**, có leader rõ và đủ members online. Nếu chỉ có một member, **dừng lab failover**; không coi một queue type quorum một member là 3-replica HA.

### 12.3. Bước B — publish E1 và ghi receipt

Với consumer chưa chạy, publish một message `E1`:

```text
Publisher:
  eventId = evt-qq-e1-001
  mandatory = true
  confirmSelect() hoặc correlated confirms
  wait ACK + ensure no basic.return

Broker:
  billing.jobs có message E1
  confirmed after quorum conditions
```

Ghi lại `eventId`, timestamp publish, publisher confirm result, queue member list và `messages_ready`.

**Kỳ vọng:** một event đã được xác nhận theo quorum semantics có thể được phục hồi sau leader node lỗi, miễn là phần còn lại giữ được majority và dữ liệu không bị phá hủy ngoài giả định.

### 12.4. Bước C — dừng một member, nhất là leader

Xác định node đang là leader từ `rabbitmq-queues quorum_status`. Trên lab Docker nơi container name đã xác minh, một ví dụ có thể dùng:

```bash
# CHỈ TRÊN LAB; không chạy khi chưa biết container nào đang là leader.
docker exec rmq-a rabbitmqctl stop_app
```

Nếu leader không ở `rmq-a`, thay đúng container đã xác minh. Một số môi trường không dùng containers hoặc có cơ chế operator khác; phải theo runbook riêng. Dùng `stop_app` là thao tác **đưa RabbitMQ application trên node đó xuống**, không phải cách “an toàn tuyệt đối” để thử trên production.

Sau đó:

1. Kiểm tra leader mới được bầu trên B/C.
2. Quan sát gián đoạn ngắn của publisher/consumer, recovery logs.
3. Publish `E2` bằng **publisher mới/connection đã phục hồi**; không suy từ một `basicPublish` trả về rằng broker đã ACK.
4. Đảm bảo publish `E2` được confirm ACK khi còn 2/3 members healthy.
5. Khởi động Billing consumer đọc E1/E2 và đối chiếu business IDs.

**Kỳ vọng:** 2/3 members còn quorum, queue có thể phục hồi phục vụ; event đã confirm E1 không mất chỉ vì A down. E2 cần một confirm ACK mới trước khi producer đánh dấu SENT.

### 12.5. Bước D — phục hồi node A

```bash
# CHỈ TRÊN LAB đã xác minh container/node.
docker exec rmq-a rabbitmqctl start_app
```

Chờ trạng thái member catching up/healthy theo broker. Không coi “container RUNNING” là “queue member đã bắt kịp”. Kiểm tra `quorum_status`, storage warnings và broker logs.

### 12.6. Bước E — mất majority (phần nâng cao, lab cô lập)

Chỉ khi có môi trường hoàn toàn riêng biệt và có snapshot/recovery plan:

```text
Quorum queue A,B,C
A và B không khả dụng
C còn đơn lẻ
⇒ 1/3: KHÔNG CÒN QUORUM
```

Trong trạng thái này, **không được ghi “publish E3 đã an toàn” chỉ vì TCP socket mở**. Publisher có thể timeout, NACK hoặc chờ không có confirm, tùy phiên bản/network/client. Kết quả E3 là **UNKNOWN**, không bảo đảm replicated commit. Sau khi phục hồi quorum, cần **đối soát publisher/outbox và consumer idempotency** trước khi retry.

**Không đưa hai node production xuống để chứng minh lý thuyết.** Có thể dùng mô phỏng/ngắt mạng có kiểm soát trong lab hoặc phân tích log/kịch bản nếu không có cluster chuyên dùng.

### 12.7. Dữ liệu quan sát mẫu

| Giai đoạn | Members healthy | Quorum? | Điều quan sát kỳ vọng |
|---|---:|---|---|
| Trước lỗi | 3/3 | Có | E1 đã confirm |
| Leader A lỗi | 2/3 | Có | Election/recovery; E1 an toàn |
| Publish mới sau election | 2/3 | Có | E2 có thể được confirm |
| A hồi phục | 3/3 | Có | Member catch-up và health |
| A,B đều lỗi | 1/3 | Không | Không thể commit an toàn publish mới |
| Majority hồi phục | 2+/3 | Có | Queue phục vụ lại, reconcile UNKNOWN |

**Đây là kết quả cần kiểm chứng trên lab, không phải số đo đã chạy.** Log thực tế có thể khác về thời gian election, client reconnect, in-flight messages, cluster version và failure mode.

### 12.8. Lab mở rộng — consumer redelivery khi failover

Một biến thể:

1. Bật consumer manual ACK nhận E1.
2. Trong transaction, commit một row `billing_processed_events(eventId=E1)`.
3. Mô phỏng mất consumer connection **trước khi ACK** trong môi trường test.
4. Quan sát E1 có thể redeliver sau recovery.
5. Verify `billing_invoices` chỉ có **một invoice** nhờ unique keys.

**Bài học:** đo business invariant thay vì chỉ đếm delivery. Dữ liệu replicated ở broker không thay thế DB transaction.

## 13. Quorum queues, poison messages và dead lettering

Quorum queue bảo vệ các messages đang còn là trách nhiệm của nó, nhưng **không tự chữa mọi lỗi consumer**. Một JSON sai hợp đồng có thể bị giao lại liên tục; nếu không có retry budget, hệ thống lãng phí tài nguyên hoặc starve công việc hợp lệ.

### 13.1. Những nguyên nhân một message ra khỏi source queue

- Consumer `basicAck`: hoàn tất delivery theo application decision.
- Consumer `basicReject(tag,false)` hoặc `basicNack(tag,false,false)`: reject không requeue, có thể dead-letter nếu cấu hình DLX.
- Message TTL expired hoặc queue length policy loại message.
- Quorum queue vượt delivery limit/poison handling policy.
- Operator purge/delete queue hoặc thay đổi policy làm message bị loại.

**Không xem tất cả việc “message không còn ready” là mất dữ liệu Raft**. Nó có thể đã được ACK, dead-letter, expired hoặc đang unacked.

### 13.2. Cấu hình DLX bằng policy (khuyến nghị quản trị)

Trong lab:

```bash
# Exchange DLX và target parking phải được tạo/bind riêng.
rabbitmqctl set_policy -p rabbitmq_lab lab-qq-dlx \
  '^lab[.]qq[.]orders$' \
  '{"dead-letter-exchange":"lab.qq.dlx","dead-letter-routing-key":"dead.order"}' \
  --apply-to queues
```

Đây là **chính sách dead-letter thông thường**, **chưa bật at-least-once dead-letter strategy**. Exchange `lab.qq.dlx` và queue đích/binding `dead.order` phải tồn tại trước khi dựa vào DLX. Không tạo policy quá rộng bằng regex `.*` trên vhost có nhiều ứng dụng.

Ví dụ Spring topology bổ sung:

```java
DirectExchange dlx =
        new DirectExchange("lab.qq.dlx", true, false);
Queue parking = QueueBuilder
        .durable("lab.qq.parking")
        .build();
Binding parkingBinding =
        BindingBuilder.bind(parking).to(dlx).with("dead.order");
```

Đây là **fragment**; khi dùng, khai báo các beans/declarables cùng topology đã có và import `Binding`, `BindingBuilder`, `DirectExchange`, `Queue`, `QueueBuilder`. **Không cấu hình TTL tự động chuyển parking quay lại work** nếu chưa có retry limits/ownership.

### 13.3. Quorum dead-lettering mặc định vẫn at-most-once

Một điểm dễ nhầm:

> Quorum source queue đã được Raft replication **không có nghĩa** publish nội bộ qua DLX tới DLQ đã được confirmed ở target.

Default dead-letter strategy của quorum queue là **`at-most-once`**. Nếu DLX missing, binding sai hoặc target unavailable, message dead-letter có thể bị mất trên chặng chuyển. Quorum không tự biến DLX thành một transaction phân tán.

### 13.4. Opt-in quorum at-least-once DLX (mở rộng)

Khi yêu cầu giữ dead letters an toàn hơn, RabbitMQ hỗ trợ một chiến lược **chỉ dành cho source quorum queue**, với những prerequisites (đối chiếu broker version):

- Source queue type là `quorum`.
- `dead-letter-strategy=at-least-once`.
- `overflow=reject-publish`, không phải `drop-head`.
- Có `dead-letter-exchange`, route target phù hợp.
- `stream_queue` feature flag có sẵn nếu phiên bản yêu cầu.
- Đảm bảo capacity vì source **giữ pending dead letters** cho tới khi các target queues xác nhận.

```bash
# CHỈ TRÊN LAB; policy được thử khi DLX/binding/target đã sẵn sàng.
rabbitmqctl set_policy -p rabbitmq_lab lab-qq-safe-dlx \
  '^lab[.]qq[.]orders$' \
  '{"dead-letter-exchange":"lab.qq.dlx","dead-letter-routing-key":"dead.order","dead-letter-strategy":"at-least-once","overflow":"reject-publish","max-length":10000}' \
  --apply-to queues
```

**Đây là ví dụ thay thế policy ở trên**, không để hai policies trùng regex cùng priority rồi đoán cái nào thắng. Nếu queue có `x-arguments` hardcode tương ứng, policy có thể **không override**; phải kiểm tra effective config.

**Cảnh báo vận hành:** hạ chiến lược từ at-least-once về at-most-once, hoặc đổi overflow sang `drop-head` khi source còn dead letters chưa target-confirmed, có thể làm **xóa những pending dead letters đó**. Không dùng như cách “dọn đầy queue” production.

### 13.5. Mặc định delivery limit theo phiên bản

Ở các phiên bản RabbitMQ hiện đại, quorum queues có **poison-message delivery limit**, trong đó RabbitMQ 4.0 thay đổi default thành **20**. Nếu một message chạm limit:

- Nếu DLX/target hợp lệ, có thể dead-letter với reason `delivery_limit`.
- Nếu không có DLX, message có thể bị loại — không phải queue giữ vô hạn.
- Chính xác thế nào được tính là failed delivery/requeue phụ thuộc RabbitMQ version và behavior; không lấy một header count làm business retry budget.

**Luôn kiểm tra version/policy của cluster**. Đừng viết tài liệu “quorum queue retry vĩnh viễn” vì đó không còn đúng cho cấu hình mặc định từ RabbitMQ 4.0.

### 13.6. Một DLQ rỗng có thể là tín hiệu xấu

DLQ rỗng không tự đồng nghĩa không có message lỗi: DLX có thể thiếu exchange/binding, target không nhận, hoặc app ACK lỗi. Monitor cả source queue, dead-letter metrics/errors, destination health và business status.

### 13.7. Message transient ở nguồn vẫn cần nghĩ tới đích

Theo RabbitMQ quorum-queue documentation, các message publish vào **quorum source queue** được lưu trên disk theo cơ chế của quorum bất kể original delivery mode là `1` (transient) hay `2` (persistent). Tuy nhiên khi broker **dead-letter** message, **original delivery mode được giữ**.

```text
Source = quorum queue
Original deliveryMode = 1 (transient)
DLX target = classic durable queue

⇒ Raft source persistence KHÔNG tự biến message
  đã dead-letter sang classic target thành persistent.
```

Nếu yêu cầu một message ở classic DLQ sống qua restart, target phải durable và original message cần persistent delivery mode; đồng thời đánh giá **an toàn chặng dead-letter** riêng, vì source quorum **mặc định at-most-once DLX transfer**. Durable target không khắc phục được dead-letter publish chưa tới đích.

## 14. Member management: tăng node cluster không tự tăng replicas

Quorum queue có **tập members được quản lý riêng**. Khi thêm RabbitMQ node D vào một cluster đã có A,B,C, queue `billing.jobs` không tự biến từ ba thành bốn members chỉ vì node D đã join cluster.

### 14.1. Ba thao tác khác nhau

| Thao tác | Thay đổi gì? | Không thay đổi gì? |
|---|---|---|
| Thêm RabbitMQ node vào cluster | Cluster có thêm broker node | Không mặc nhiên thêm member vào mọi existing quorum queues |
| Thêm **queue member** | Membership/replication set của queue đổi | Không tự thay business consumer semantics |
| **Rebalance leader** | Phân bổ queue leaders sang những members khác | **Không** đổi số lượng/vị trí các queue replicas |

### 14.2. Kiểm tra trước khi quản trị

```bash
rabbitmq-diagnostics cluster_status

rabbitmq-queues quorum_status -p rabbitmq_lab lab.qq.orders
```

Kiểm tra:

- Node nào đang online/offline?
- Leader hiện tại nằm ở đâu?
- Members của queue là những node nào?
- Queue có còn majority không?
- Node muốn remove có đang chứa member quan trọng của nhiều queues không?
- Disk pressure/catch-up lag có nguy cơ gây mất majority khi maintenance không?

### 14.3. Các lệnh member management

**Đây là lệnh tham khảo, không tự chạy trên production nếu chưa có change plan**:

```bash
# Đọc trước và chọn vhost/queue/node chính xác.
rabbitmq-queues add_member -p rabbitmq_lab lab.qq.orders rabbit@rmq-d

# Khi thật sự cần loại member cũ (đã xác minh majority còn đủ).
rabbitmq-queues delete_member -p rabbitmq_lab lab.qq.orders rabbit@rmq-a

# Rebalance queue LEADERS (không làm tăng/di chuyển replicas).
rabbitmq-queues rebalance quorum
```

**Điều kiện:** membership changes là các Raft state changes, cần còn quorum hoạt động. Khi thay một node cũ, an toàn hơn là **chuẩn bị node mới, thêm member/catch-up, rồi mới decommission node cũ**, theo đúng quy trình/version hỗ trợ.

### 14.4. Không nhầm tăng group size với tăng fault tolerance ngay lập tức

Nếu đang có group A,B,C và thêm D, nhóm thành bốn members có majority **3**, vẫn chỉ chịu được một member lỗi. Thêm E để thành **5 members** nâng khả năng chịu lỗi đa số lên **2**, nhưng chỉ sau khi membership change/catch-up hoàn tất và topology thực tế được xác minh.

```text
3 members: quorum=2, tolerated=1
4 members: quorum=3, tolerated=1
5 members: quorum=3, tolerated=2
```

Không tăng thành viên bừa bãi: mỗi member thêm tăng chi phí replication, storage, recovery và operational complexity.

### 14.5. Leader locator và leader balance

Leader có thể trở thành điểm nóng khi quá nhiều queues cùng đặt leader trên một node. RabbitMQ có `queue-leader-locator` policy/config để điều chỉnh nơi chọn initial leader và có công cụ rebalance.

Chú ý:

- **Leader placement** không phải **membership placement**.
- Cân bằng leader không đảm bảo các members được phân tán đúng availability zones.
- Một RabbitMQ node có thể là leader của queue A, follower của queue B, và không chứa member queue C.
- Rebalance có thể gây biến động/gián đoạn ngắn, cần đo trên staging và theo change window.

### 14.6. Continuous Membership Reconciliation (CMR)

RabbitMQ có hỗ trợ **continuous membership reconciliation** ở những phiên bản/cấu hình tương ứng để các quorum queues có thể điều chỉnh membership tới group size đích.

Nhưng **không dựa vào CMR như một bản vá tức thời cho mọi lỗi node**:

- Không phải mọi tình huống một node tạm down đều tự kích hoạt thay member.
- Thêm/removal members còn phụ thuộc quorum và cluster membership.
- Có các trường hợp operator vẫn phải can thiệp.
- Phải kiểm tra cấu hình/behavior theo version và đo actual membership thay vì suy từ target group size.

### 14.7. Kế hoạch maintenance ba member không phá quorum

Với queue members A,B,C:

1. Xác minh cả ba healthy/majority đủ.
2. Stop **một node** theo kế hoạch.
3. Quan sát 2/3 còn và producer confirms hoạt động lại sau failover.
4. Restart node đó và **đợi catch-up/healthy**.
5. Chỉ sau đó mới bắt đầu maintenance node tiếp theo.

**Không** đồng thời restart A,B chỉ vì “cluster có ba nodes nên chắc vẫn sống”. Khi còn C 1/3, quorum queue có thể không phục vụ.

### 14.8. Đổi availability zone hoặc cluster topology

Ở các phiên bản có placement theo zones, operator có thể dùng node tags/placement policy để hạn chế **cùng một fault domain**. Nhưng việc thiết lập rule mới **không mặc nhiên di chuyển tất cả existing queue members**. Cần member management/migration cụ thể và kiểm chứng trong output.

## 15. Giám sát quorum health và dữ liệu đã confirm

### 15.1. Theo dõi hai lớp: broker + business

Một dashboard HA đúng cần:

| Tín hiệu | Điều nó cho biết | Tránh suy diễn |
|---|---|---|
| Cluster node online/offline | Quá trình broker còn chạy | Không chứng minh mọi quorum queues có majority |
| Quorum queue members online | Queue còn bao nhiêu replicas phục vụ | Không chỉ nhìn tổng số cluster nodes |
| Queue leader status/elections | Có leader / vừa failover | Leader thay không tự có nghĩa mất confirmed data |
| Publisher confirm latency | Chi phí commit/quorum, network/disk | Không phản ánh Billing đã xử lý |
| Publisher NACK/timeout/returns | Publish có lỗi hoặc outcome chưa rõ | Timeout ≠ message chắc chắn mất |
| Ready/unacked/consumers | Backlog/delivery đang in-flight | Ready=0 ≠ saga hoàn tất |
| Consumer redeliveries | ACK/connection/failure loop | Redelivery không đồng nghĩa broker tạo thêm business event |
| Quorum delivery-limit events | Poison messages/quá nhiều unsuccessful deliveries | Cần kiểm tra DLX/parking target |
| Disk/memory alarms, Raft log size | Capacity, write pressure, catch-up | Restart không sửa dữ liệu đầy đĩa |
| Business processed IDs/DB commit | Outcome nghiệp vụ thực tế | Phải có idempotency/trace |

### 15.2. CLI hữu ích trong lab

```bash
rabbitmqctl list_queues -p rabbitmq_lab \
  name type durable consumers messages_ready messages_unacknowledged

rabbitmq-queues quorum_status -p rabbitmq_lab lab.qq.orders

rabbitmq-diagnostics cluster_status
```

Đối với giám sát theo thời gian, ưu tiên RabbitMQ Management API/Prometheus metrics và dashboard dựa theo actual RabbitMQ version. **Tên metrics cụ thể thay đổi theo plugin/version**; không coi ví dụ đề xuất như một metric mặc định luôn có sẵn.

### 15.3. Alert nên gắn với rủi ro

| Alert | Lý do |
|---|---|
| Quorum queue **không còn majority** | Có thể không nhận/giao message, SLO gián đoạn |
| Queue chỉ còn đúng majority và một node nữa sắp maintenance | Không đủ biên an toàn cho lỗi tiếp theo |
| Leader elections tăng liên tục | Network/disk/node instability, risk confirm timeouts |
| Publisher confirms tăng latency/NACK/UNKNOWN | Đường gửi không còn đáp ứng yêu cầu an toàn |
| Ready backlog/oldest message age tăng | Consumer/DB chậm hoặc không hoạt động |
| Redeliveries/delivery-limit tăng | Poison loops, consumer crash/ACK issues |
| Source/DLQ storage gần full | Có nguy cơ publish bị từ chối hoặc message mất do policy |
| Business event “confirmed by broker” nhưng quá deadline chưa applied | Outbox/consumer/DB đang kẹt, cần end-to-end reconcile |

Không nên dùng alert duy nhất “queue có message > 1000”: một order quan trọng stuck cũng có thể vi phạm SLO.

### 15.4. Khi incident xảy ra, tìm đúng queue

Ví dụ báo lỗi “Billing không phát hành hóa đơn cho order-9001”. Điều tra:

```text
1. Order outbox:
   eventId, sent/unknown, publisher confirm/return?

2. Routing:
   exchange đúng, binding billing.jobs còn khớp?

3. Quorum:
   billing.jobs members A,B,C? leader? majority online?

4. Delivery:
   messages_ready/unacknowledged? consumer connected?

5. Billing:
   DB processed_event / invoice row? ACK redelivery logs?

6. DLQ:
   rejected/expired/delivery_limit, DLX target route?

7. Reconcile:
   Business outcome và owner khôi phục, không chỉ broker status.
```

### 15.5. Những gì không nên làm trong incident

- Không `purge` queue quan trọng khi chưa phân loại message.
- Không xóa/redeclare quorum queue để “reset Raft” nếu còn dữ liệu.
- Không ép minority tiếp tục nhận writes bằng thủ thuật không được hỗ trợ.
- Không tắt publisher confirms để “tăng tốc” khi disk/replication chậm.
- Không giảm dead-letter strategy về at-most-once khi còn pending critical dead letters mà không đánh giá mất dữ liệu.
- Không chạy đồng thời rolling restart trên nhiều members chỉ vì cluster còn một vài nodes UP.

## 16. Chi phí và giới hạn của replication

### 16.1. Vì sao quorum có chi phí?

Mỗi publish/state change cần quorum log replication, còn members ghi dữ liệu/log và xử lý Raft consensus. Điều này tạo thêm:

- **Disk writes** trên nhiều nodes, snapshot/log compaction/recovery.
- **Network traffic** giữa leader và followers.
- **CPU và memory** cho Raft state, channels, queues/consumers.
- **Latency** cho publisher confirms, chịu ảnh hưởng node chậm/đĩa/mạng.
- Chi phí operational khi maintain membership, leader distribution, upgrades và incident.

Vì vậy “quorum queue nhanh hơn classic mọi trường hợp” là khẳng định sai. Quorum **ưu tiên an toàn/HA theo majority**, cần benchmark dưới workload thực.

### 16.2. Ước lượng storage để hiểu chứ không sizing mù

Giả sử:

```text
Message body trung bình:    4 KiB
Messages backlog:          100.000
Group size:                3 members

Raw payload:
  100.000 × 4 KiB ≈ 390,6 MiB / logical queue

Nếu tính một bản copy mỗi member:
  ≈ 1.171,9 MiB raw payload across 3 members

CHƯA tính:
  Raft log, metadata, index, segments, overhead, free space,
  disk pressure, snapshots và temporary recovery copies.
```

Đây chỉ là **ước lượng cấp thấp cho body**, không phải cam kết disk utilization của RabbitMQ. Khi cần sizing, đo trên cùng version/disk, message size distribution, producer rate, consumer ACK rate và failure-recovery profiles.

### 16.3. Backlog dài không miễn phí

Một quorum queue chứa nhiều triệu messages có thể tiêu thụ đáng kể disk và ảnh hưởng recovery/latency. Khi cần **fanout + repeatable reading + long retention**, RabbitMQ Stream thường đáng đánh giá hơn. Quorum phù hợp **work items được xử lý và ACK**, không phải data lake lâu dài.

### 16.4. Nhân bản không thay cho giới hạn tải

Nếu producer gửi 5000 msg/s nhưng consumer xử lý 3000 msg/s:

\[
\Delta backlog \approx 5000-3000 = 2000\ \text{msg/s}
\]

Khi backlog tăng, cả ba replicas đều phải giữ thêm trạng thái. Cần:

- Backpressure/limit publish in-flight.
- Consumer prefetch/concurrency đúng DB capacity.
- Queue max-length/max-length-bytes, overflow policy rõ hậu quả.
- Cảnh báo oldest message age và disk alarm.
- Retry backoff; không cho poison messages quấy nhiễu consumer.

**Không coi queue length limit là cơ chế “tự an toàn”**: `drop-head` có thể làm mất message cũ và `reject-publish` có thể từ chối message mới; producer phải xử lý NACK/timeout và outbox.

### 16.5. 3, 5 hay 7 members?

Thông thường:

- **3 members:** mức khởi điểm hợp lý để chịu một member lỗi.
- **5 members:** cân nhắc khi business cần chịu hai thành viên lỗi và có tài nguyên.
- **7 members:** chi phí/latency/catch-up lớn, ít khi cần hơn; chỉ chọn sau khi benchmark/failure analysis.

RabbitMQ docs cảnh báo throughput có thể giảm khi số thành viên vượt một mức vì consensus/replication cost. Không mặc định “càng nhiều replicas càng nhanh hoặc an toàn tuyệt đối”.

### 16.6. Test durability cần theo RPO/RTO thực tế

Đo:

1. ACK publish latency P50/P95/P99 khi 3/3 và 2/3 members.
2. Số publishes có outcome UNKNOWN/NACK trong failover.
3. Thời gian election và reconnect.
4. Số message confirmed có thể đối chiếu lại sau sự cố.
5. Redelivery/duplicate business effects sau reconnect.
6. Disk/log catch-up sau node quay lại.

RPO mục tiêu “không mất confirmed messages khi chịu một node crash trong group ba members” cần được **thử và định nghĩa failure assumptions**. RTO là thời gian queue/clients **thực sự** tiếp tục phục vụ, không chỉ broker báo leader UP.

## 17. Bảo mật và chống thao tác phá dữ liệu

### 17.1. Replication không bảo vệ trước thao tác admin sai

Nếu một người có quyền `configure`/admin xóa queue `billing.jobs` hoặc thay policy gây drop message, Raft sẽ không tự giữ một bản “ngoài lệnh delete” để rollback. Replication bảo vệ trước **lỗi node trong các giả định quorum**, không thay cho:

- Role-based access control cho configure/write/read.
- Approval/change log khi xóa/đổi queue.
- Retention/backup và tập dượt restore.
- Audit cho DLQ replay/compensation.
- Quy trình incident và phân quyền hai người với dữ liệu quan trọng.

### 17.2. Quyền ứng dụng

Đề xuất:

| Thành phần | Quyền tối thiểu |
|---|---|
| Order publisher | Write đúng exchange; không cần admin cluster |
| Billing consumer | Read đúng queue + write result exchange nếu cần |
| Topology/IaC deployer | Configure queues/exchanges/bindings trong phạm vi |
| SRE/cluster operator | Quản lý membership/policies theo change control |
| DLQ reviewer | Read/audit theo business need, không tự purge mọi queue |

### 17.3. Cluster security

- TLS/client authentication khi đi qua mạng không tin cậy.
- Bảo vệ inter-node traffic/Erlang cookie và quyền host/container.
- Tách vhosts/staging/production.
- Không publish credentials hoặc customer PII thẳng vào headers/logs.
- Tránh data exfiltration từ DLQ, raw message dump và management UI.

**Bảo mật và replication giải quyết các lớp rủi ro khác nhau**. Một cluster ba replicas vẫn có thể mất dữ liệu do quyền admin sai hoặc mã ứng dụng ACK nhầm.

## 18. Migrate từ classic queue sang quorum queue như thế nào?

### 18.1. Queue type không phải runtime policy

Nếu đang có:

```text
Queue: billing.jobs
Type: classic
Backlog: 50.000 persistent messages
```

thì thay Java/Spring:

```java
channel.queueDeclare(
        "billing.jobs",
        true, false, false,
        Map.of("x-queue-type", "quorum")
);
```

**không** chuyển queue cũ sang quorum tại chỗ. RabbitMQ có thể từ chối với `PRECONDITION_FAILED` vì queue properties không tương đương. Xóa queue cũ rồi khai báo mới **là xóa backlog**, không phải migration.

### 18.2. Kế hoạch migration có đối soát

Giả sử chuyển `billing.jobs` (classic) sang `billing.jobs.v2` (quorum):

1. Lưu danh sách exchanges/bindings, consumer groups, queue arguments, queue depth và policy của nguồn.
2. Tạo queue quorum **tên mới**, xác minh membership 3/3 và publisher/consumer config tương thích.
3. Khai báo DLX/parking cho queue mới, xác minh overflow/delivery-limit/retention theo version.
4. Thiết kế cách chuyển routing: canary publisher, một sự kiện thử, rồi chuyển traffic mới sang v2 có kiểm soát.
5. Drain hoặc backfill backlog cũ theo cơ chế **confirmed republish + ACK source sau confirm**, tránh dual-write mất dữ liệu.
6. Giữ nguyên `eventId` và bật idempotency trong Billing DB; giai đoạn chuyển có thể nhận trùng.
7. Đối soát số lượng/IDs/DB outcomes trên cả hai queues, DLQ và outbox.
8. Chỉ decommission classic queue khi backlog đã xử lý, không còn unacked và owner phê duyệt.

**Không** đặt target quorum như một “điểm đến di chuyển message nguyên tử” khi làm client republish. Nếu client publish thành công rồi crash trước ACK source classic, message có thể tồn tại cả hai nơi — cần consumer idempotency.

### 18.3. So sánh hai kiến trúc trong giai đoạn chuyển

```mermaid
flowchart TD
    E{"Main exchange"}
    E -->|"old route"| C[("billing.jobs<br/>classic")]
    E -->|"new route"| Q[("billing.jobs.v2<br/>quorum")]
    C --> OLD["Old Billing Consumer"]
    Q --> NEW["New Billing Consumer"]
    OLD --> DB[("Billing DB<br/>eventId unique")]
    NEW --> DB
```

**Không** tự bật đồng thời old/new bindings mà không kiểm soát duplicate và business ordering. Khi exchange route một event tới hai queues, **hai consumers đều có thể xử lý cùng business event**, dẫn đến side effects trùng nếu DB không bảo vệ.

### 18.4. Migrate mirrored classic queues cũ

Nếu hệ cũ chạy RabbitMQ 3.x với classic mirrored queues, kiến trúc đó **không còn là cơ chế replication của classic queues trong RabbitMQ 4.x**. Lộ trình nâng cấp cần dựa vào tài liệu migration chính thức theo version (ví dụ blue–green migration) và kiểm tra feature compatibility.

Không dùng snippets cấu hình `ha-mode` cũ như thể chúng tạo quorum members trên phiên bản mới.

### 18.5. Mức an toàn còn phụ thuộc publisher/consumer

Chỉ thay queue type classic→quorum mà vẫn:

```text
Publisher: basic.publish rồi lập tức xóa outbox row
Consumer: auto-ACK trước khi DB commit
Business: không có unique event ID
```

thì **không** đạt end-to-end data safety. Cần sửa application semantics cùng migration.

## 19. Troubleshooting: tại sao quorum không an toàn như kỳ vọng?

| Triệu chứng | Nguyên nhân khả dĩ | Việc cần kiểm tra |
|---|---|---|
| Queue type hiện là classic | Không khai báo `x-queue-type=quorum` hoặc DQT khác kỳ vọng | Management UI, `list_queues name type` |
| Queue type là quorum nhưng chỉ có 1 member | Cluster có quá ít nodes lúc declare hoặc group size đặt nhỏ | `quorum_status`, initial group size, member management |
| Cluster có 5 nodes nhưng queue mất quorum khi 2 nodes down | Members tập trung ở các nodes bị lỗi; queue chỉ có 3 members | Membership riêng của queue, không lấy cluster size |
| Publish `basicPublish` không exception nhưng message mất | Không dùng publisher confirms/mandatory | `confirmSelect`, returns, outbox |
| Publisher confirm timeout | Leader election, network/disk chậm, partition | Ghi UNKNOWN, không coi chắc chắn failed |
| Producer ACK nhưng Billing không có invoice | Consumer chưa chạy, DB lỗi, binding đúng nhưng chưa applied | Routing, ready/unacked, Billing processed IDs |
| `PRECONDITION_FAILED` khi declare queue | Queue đã có khác type/arguments | Không delete; migration hoặc thống nhất declarations |
| Producer NACK/blocked sau node loss | Mất quorum/disk alarm/queue limits | Quorum health, disk/memory, rejected publishes |
| Consumer redeliver sau restart | Delivery chưa ACK/ACK mất | DB idempotency, manual ACK after commit |
| Cùng order nhận hai bản với `redelivered=false` | Producer retry publish tạo two physical copies | `eventId` stable, inbox unique |
| Queue `messages_ready=0` nhưng app stuck | Delivery unacked hoặc DLQ, DB effect chưa commit | Ready/unacked/DLQ/business state |
| Poison message bị loại sau nhiều attempts | Delivery limit, DLX missing | Broker version/policies, `x-death` reason |
| DLQ rỗng dù nhiều rejects | Không DLX/binding hoặc transfer default at-most-once lỗi | Source policy, target route/availability |
| DLQ giữ message nhưng source đầy | Quorum at-least-once DLX, target không confirm | Pending dead letters, source resource limits |
| Một member đã restart nhưng không bắt kịp | Disk/network/log catch-up; member health | `quorum_status`/logs, không maintenance node khác vội |
| Rebalance leader xong nhưng replicas chưa dàn qua zones | Rebalance chỉ đổi leader, không đổi membership | Member placement/migration theo zones |
| Thêm RabbitMQ node mới mà quorum queue vẫn 3 members | Membership không auto grow theo mặc định | `add_member`/`grow`/CMR config, actual members |
| Quorum writes chậm | Disk fsync/replication, network RTT, majority health | P95/P99 confirms, disk, network, workload |
| Queue full và publisher bị từ chối | `reject-publish`/resource alarms | Capacity/consumer throughput, outbox retry |
| Mất message sau admin purge | Purge xóa work ready theo yêu cầu | Audit/backup/permissions, không phải failure Raft |

### 19.1. Thứ tự chẩn đoán tối thiểu

```text
1. Xác định đúng vhost và queue thực tế.
2. Xem type, members, leader và majority.
3. Đối chiếu publish result: ACK/NACK/timeout/RETURN.
4. Xem queue ready/unacked và consumer connection.
5. Kiểm tra consumer ACK timing & DB processed_event.
6. Xem DLX/parking/delivery-limit/TTL/overflow.
7. Kiểm tra logs, disk/memory/network, election events.
8. Đối soát eventId & business state trước khi retry/replay.
```

### 19.2. Không giả vờ rằng lag là mất confirmed data

Sau node restart, queue có thể cần thời gian khôi phục/synchronize. Trong thời gian đó, một màn hình Management có thể hiển thị queue chưa sẵn sàng hoặc ready count thay đổi. **Đừng vội kết luận đã mất dữ liệu** mà chưa kiểm tra quorum, Raft catch-up, actual publisher receipts và broker logs.

### 19.3. Ngược lại: không giả vờ confirm timeout là ACK

Nếu producer không nhận confirm sau 10 giây, **không thể tự đánh dấu outbox SENT** chỉ vì Management UI cho thấy queue depth tăng. Depth có thể thuộc các messages khác hoặc một bản chưa thể đối chiếu.

Đúng hơn: lưu `UNKNOWN`, giữ eventId, retry/reconcile có policy và receiver idempotent.

## 20. Ma trận kiểm thử quorum replication và data safety

**Đây là kế hoạch kiểm thử**, không phải kết quả đã chạy. Những test chủ động dừng nodes/phân vùng mạng chỉ được phép trên cluster lab cô lập có snapshot/recovery plan.

| ID | Kịch bản | Bằng chứng/kỳ vọng |
|---|---|---|
| T1 | Khai báo quorum queue trên cluster 3 nodes | Type quorum, 3 distinct members khi có đủ nodes |
| T2 | Quorum group size 1 trên cluster 3 nodes | Không chịu được 1 member lỗi; không quảng bá HA |
| T3 | Khai báo queue durable classic | Không tự tạo replicated members |
| T4 | Quorum 3 members, quorum threshold | 2/3 là majority |
| T5 | Quorum 5 members, quorum threshold | 3/5 là majority, chịu 2 member faults |
| T6 | Quorum 4 members, quorum threshold | 3/4, chỉ chịu 1 fault |
| T7 | Cluster 5 nodes, queue chỉ có 3 members | Node không phải member không tự góp quorum |
| T8 | Queue ba members, follower C down | A,B đủ majority, có thể tiếp tục xác nhận writes |
| T9 | Queue ba members, leader A down | B,C elect leader, gián đoạn/reconnect có thể xảy ra |
| T10 | Queue ba members, A,B down | C thiếu majority; không được coi publish mới safe |
| T11 | Partition 2–1, producer ở majority side | Có thể có leader/commit sau ổn định |
| T12 | Partition 2–1, producer chỉ thấy minority | Không có majority; publish có thể timeout/fail |
| T13 | Partition 2–2 của nhóm 4 | Cả hai phía thiếu majority |
| T14 | Publish E1 và nhận broker confirm ACK rồi leader down | E1 không mất vì leader lỗi đơn lẻ khi majority/disk an toàn |
| T15 | Publish E2 nhưng confirm ACK mất trên network | Outcome UNKNOWN, retry có thể duplicate |
| T16 | Publish tới exchange không route queue nào, mandatory=true | Basic.return dù confirm ACK có thể đến |
| T17 | Publish route tới Analytics nhưng không Billing | Basic.return có thể không xảy ra; phải kiểm tra binding |
| T18 | Publish một event tới 2 target queues (quorum+classic) | Confirms không đồng nghĩa chỉ quorum target nhận |
| T19 | Publisher retry dùng eventId mới cho same order | Có nguy cơ business duplicate; phải giữ event ID |
| T20 | Publisher outbox crash trước publish | Row PENDING và relay tiếp tục |
| T21 | Outbox relay crash sau confirm trước SENT | Có thể send duplicate; consumer idempotent |
| T22 | Consumer DB commit rồi ACK mất | Redelivery; unique event ID ngăn invoice trùng |
| T23 | Consumer ACK trước DB commit rồi crash | Có thể mất business work; test phải phát hiện lỗi thiết kế |
| T24 | Consumer autoAck=true, handler lỗi sau delivery | Không có bảo đảm retry phù hợp |
| T25 | Consumer reject false, DLX chưa cấu hình | Message có thể bị loại, không tự tạo DLQ |
| T26 | Quorum source default DLX strategy | At-most-once, không tự confirmed chuyển DLQ |
| T27 | Quorum at-least-once DLX đủ prerequisites, target unavailable | Source giữ pending và có thể bị pressure |
| T28 | Quorum DLX at-least-once nhưng overflow=drop-head | Không có hiệu lực như mong muốn; fallback at-most-once |
| T29 | Hạ strategy at-least-once→at-most-once khi còn pending | Có nguy cơ xóa dead letters chưa target-confirmed |
| T30 | Quorum poison message vượt delivery limit | Dead-letter/drop theo policy/version; không retry mãi |
| T31 | Thêm node D vào cluster 3 nodes | Queue hiện hữu không tự có 4 members |
| T32 | Rebalance leaders | Leader distribution có thể đổi, membership không đổi |
| T33 | Add member rồi stop một node trước catch-up | Chưa thể suy 4-member topology healthy; theo dõi Raft state |
| T34 | Rolling restart mỗi lần một member, đợi catch-up | Không làm mất quorum trong maintenance theo kế hoạch |
| T35 | Restart hai members đồng thời ở group 3 | Có thể mất quorum, gián đoạn queue |
| T36 | Một zone chứa cả 3 members mất | Quorum không chống được common-mode failure |
| T37 | Three zones, mỗi zone một member, một zone lỗi | 2/3 members còn nếu các zones khác healthy |
| T38 | Quorum queue rất dài backlog và disk gần đầy | Cần quota/alerts/backpressure, không coi replication vô hạn |
| T39 | Queue bị purge/delete bởi operator | Replication không phải backup/undelete |
| T40 | Classic queue redeclare cùng tên với type quorum | Property conflict, phải migration |
| T41 | Quorum queue declared với arguments khác giữa Java và Spring | Kiểm tra equivalence, thống nhất owner topology |
| T42 | Có 3 online nodes nhưng queue members ở A,B,C, A,B down | Cluster nodes khác không tự cứu quorum |
| T43 | Queue ready=0, unacked>0 | Consumer còn pending ACK, business chưa chắc hoàn tất |
| T44 | Queue ready=0, consumer đã ACK nhưng DB rollback | Mất business effect có thể xảy ra, không phải Raft bug |
| T45 | Message expired do TTL khi quorum vẫn healthy | Expiration là policy, không phải data loss vì replication |
| T46 | Quorum publish nhanh nhưng consumer chậm | Backlog/disk tăng trên members |
| T47 | 5-member quorum chịu hai node crash | Quorum 3/5 còn, xác minh election/confirm |
| T48 | RabbitMQ node process up nhưng queue không có majority | Queue-level unavailable, không dựa cluster health tổng thể |
| T49 | Consumer redelivered=false với duplicated business event | Publisher duplicate physical messages, check DB ID |
| T50 | Message publisher-confirmed, Billing result chưa thấy | Chỉ broker data safety; cần delivery/DB/outcome investigation |

### 20.1. Bốn invariants cần chứng minh

1. **Data safety trong failure model:** messages đã publisher-confirmed trước khi một thành viên lỗi vẫn có thể được đọc/đối chiếu khi majority còn.
2. **Không split-brain writes:** minority không thể độc lập commit lịch sử mới của cùng quorum queue.
3. **At-least-once handling:** consumer chưa ACK có thể redeliver; business handler không tạo tác dụng phụ trùng.
4. **Không nhầm transport với business:** publisher ACK/queue empty không tự chứng minh Billing invoice committed.

### 20.2. Mẫu ghi nhận testcase

```text
test_id
rabbitmq_version
queue_name / vhost
queue_type
member_nodes / leader / quorum_threshold
publisher_confirm_mode / mandatory
event_id / publish_attempts
fault_injection_point
expected_confirm / return / delivery
observed_member_health / leader_election
observed_message_ids / business_DB_rows
PASS / FAIL / INCONCLUSIVE
```

**Không tuyên bố “50 test PASS” chỉ vì tài liệu có 50 dòng kiểm thử**. Phải chạy, lưu output và kiểm tra invariants trên môi trường thích hợp ở bước QA/lab sau.

## 21. Bài tập thực hành và tình huống có đáp án

### Bài 1 — Phân biệt durability và replication

Một ứng dụng khai báo queue classic `durable=true` và publish persistent message. Toàn bộ đĩa chứa queue ở node A bị mất vĩnh viễn.

**Câu hỏi:** có thể khôi phục message từ node B chỉ vì A,B thuộc cùng RabbitMQ cluster?

**Đáp án:** Không. Classic queue durable không tự nhân bản dữ liệu của mình sang mọi cluster nodes. Đánh giá backup, upstream outbox hoặc quorum queue nếu cần node fault tolerance.

### Bài 2 — Tính majority nhóm ba members

`orders.q` có members A,B,C. B,C còn sống; A là leader cũ đã lỗi.

**Đáp án:** Quorum cần 2, nên B,C có thể bầu leader và phục vụ sau khoảng election/recovery. Một message đã confirmed trước đó được thiết kế còn an toàn theo điều kiện data safety của quorum.

### Bài 3 — Nhóm năm members

Queue có A,B,C,D,E. A,C lỗi.

**Đáp án:** Quorum là 3, B,D,E còn 3/5 ⇒ có thể tiếp tục. Nếu thêm B lỗi ⇒ còn 2/5, mất quorum.

### Bài 4 — Tại sao 4 members thường không hơn 3?

Một nhóm bốn members cần bao nhiêu xác nhận và chịu được bao nhiêu lỗi?

**Đáp án:** Majority = 3, chịu tối đa 1 lỗi, ngang nhóm ba members. Tốn thêm tài nguyên mà không tăng số simultaneous member failures chịu được.

### Bài 5 — Cluster năm node nhưng queue chỉ ba members

Cluster A,B,C,D,E. `billing.jobs` có members A,B,C; A,B down nhưng D,E up.

**Đáp án:** Queue còn 1/3 nên không có majority, dù cluster còn ba nodes online C,D,E. D/E không tự thay thành member của queue.

### Bài 6 — Một cluster local một node

Bạn declare `x-queue-type=quorum` trên RabbitMQ local một node và thấy success.

**Câu hỏi:** đã có 3-replica HA chưa?

**Đáp án:** Chưa. Quorum queue một member có thể hoạt động nhưng không có fault tolerance với node đó. Phải xác minh actual membership/cluster configuration.

### Bài 7 — Publisher thiếu confirm mode

Order Service gọi `basicPublish` và chương trình không ném exception.

**Đáp án:** Chưa biết message đã an toàn theo quorum. Bật publisher confirms, xử lý ACK/NACK/timeout/returns; lưu publish intent trong outbox nếu nghiệp vụ quan trọng.

### Bài 8 — Confirm ACK và Billing không có hóa đơn

Order có confirm ACK từ RabbitMQ cho event E; Billing không thấy invoice.

**Đáp án:** ACK nói broker đã chấp nhận publish, không nói Billing đã commit. Kiểm tra binding, ready/unacked, consumer logs, DLQ, Billing DB processed IDs và crash/retry windows.

### Bài 9 — Mất confirm sau khi broker commit

Producer gửi E, broker đã commit và ACK nhưng TCP connection đứt trước khi producer nhận.

**Đáp án:** Outcome producer là UNKNOWN; retry có thể tạo duplicate. Giữ `eventId` không đổi và dùng consumer idempotent.

### Bài 10 — Mất consumer ACK

Billing tạo invoice và commit DB, ACK delivery mất trong leader failover.

**Đáp án:** Broker có thể redeliver E. Dùng unique `eventId` và order business key để ACK bản trùng mà không tạo invoice thứ hai.

### Bài 11 — Consumer ACK quá sớm

Billing gọi `basicAck` rồi mới bắt đầu DB transaction. DB rollback.

**Đáp án:** Có nguy cơ mất cơ hội xử lý vì RabbitMQ đã được báo work xong. Quorum replication không cứu message đã ACK. Phải commit trước ACK.

### Bài 12 — Minority partition

A,B có thể liên lạc với nhau; C bị tách mạng. Client kết nối tới C.

**Đáp án:** Quorum nằm phía A,B. C đơn lẻ không thể độc lập xác nhận writes cho cùng quorum queue. Client có thể block/timeout/fail hoặc cần kết nối lại tới node có thể phục vụ.

### Bài 13 — Rebalance leaders

Operator chạy `rabbitmq-queues rebalance quorum` và nghĩ mọi queue được sao chép lên node mới.

**Đáp án:** Sai. Rebalance điều chỉnh leader placement; membership placement cần add/grow/shrink/migration hoặc CMR theo version/cấu hình.

### Bài 14 — Thay node trong maintenance

Queue A,B,C. Operator muốn thay node A bằng D.

**Gợi ý đáp án:** Kiểm tra majority/health, chuẩn bị D, thực hiện member migration có kiểm soát/add/catch-up rồi remove A theo công cụ RabbitMQ/version hỗ trợ. Không remove A hoặc stop B,C khi chưa chắc còn quorum.

### Bài 15 — Ba containers trên một host

RabbitMQ có A,B,C trong cùng một máy chủ vật lý. Máy bị mất nguồn.

**Đáp án:** Cả ba members mất cùng lúc. Quorum replication giữa containers **không** bảo vệ trước lỗi chung của host. Muốn chịu lỗi host/zone phải đặt members trên failure domains độc lập.

### Bài 16 — Poison message sau retry limit

Một message JSON hỏng trong quorum queue bị consumer reject/requeue nhiều lần; không có DLX.

**Đáp án:** Tùy version/policy, message có thể bị loại khi vượt delivery limit (RabbitMQ 4.0 default 20). Cần DLX/parking, phân loại permanent/transient và retry budget; không tự giả định data safety giữ mãi message.

### Bài 17 — Quorum DLQ có làm chuyển dead-letter an toàn?

Source là quorum, target DLQ cũng là quorum, nhưng source giữ default dead-letter strategy.

**Đáp án:** Không. Native dead-letter transfer default vẫn at-most-once; at-least-once DLX cần bật ở source quorum với `reject-publish` và các prerequisites.

### Bài 18 — Chọn quorum hay stream cho lịch sử sự kiện

Ứng dụng cần năm nhóm consumer có thể đọc lại `order.created` trong 30 ngày.

**Đáp án:** Cân nhắc RabbitMQ Stream/append-only log, vì mỗi nhóm cần repeatable reads/offset/retention. Quorum work queue phù hợp công việc cần ACK hoàn tất, không phải replay lịch sử dài hạn cho nhiều groups.

### Bài 19 — Quorum queue và dữ liệu pháp lý

Hệ thống dùng quorum 5 members và muốn “không bao giờ mất message”, kể cả admin xóa queue.

**Đáp án:** Không có bảo đảm đó. Replication bảo vệ dữ liệu confirmed trong failure model, không phải backup/undelete. Cần audit permission, backup/restore và chính sách pháp lý/retention riêng.

### Bài 20 — Ước lượng backlog

Producer 2.000 msg/s, consumer 1.500 msg/s, chạy 10 phút. Giả sử không có TTL/drop/reject và tốc độ ổn định.

**Đáp án:** Backlog tăng khoảng `(2000−1500) × 600 = 300.000 messages`. Với quorum ba members, cùng backlog làm tăng disk/log replication pressure trên nhiều nodes. Cần cải thiện throughput hoặc backpressure.

### Bài 21 — Publisher confirm ACK + mandatory return

Publish vào exchange có thật nhưng không có binding. Broker phát `basic.return` rồi confirm ACK.

**Đáp án:** Không đánh dấu đã giao tới queue đích. Confirm ACK không thay cho routing; returned message là unroutable.

### Bài 22 — Kết quả kiểm thử leader failover

Bạn dừng leader A, thấy publisher timeout 2 giây rồi reconnect, E1 vẫn còn nhưng E2 bị thử publish hai lần.

**Đáp án:** Đây không tự chứng minh quorum sai. E1 confirmed còn, E2 có thể có duplicate vì outcome UNKNOWN. Kiểm tra publisher receipts/correlation và consumer idempotency.

### Bài 23 — Lúc nào tăng group size từ 3 lên 5?

Business yêu cầu chịu được hai member node failures đồng thời, đã đo disk/network và có đủ failure domains.

**Đáp án:** Có thể đánh giá group năm members (quorum=3, chịu 2 failures). Cần migration/catch-up, benchmarking, monitoring và change plan, không chỉ tăng số RabbitMQ cluster nodes.

### Bài 24 — DLQ rỗng nhưng client thấy reject

Consumer reject không requeue, queue không có DLX policy.

**Đáp án:** Message có thể bị loại; broker không tự tạo DLQ. Cấu hình DLX/target/binding và kiểm tra actual dead-letter strategy/data safety trước khi dùng cho việc quan trọng.

## 22. Câu hỏi ôn tập nhanh

**Câu 1.** Quorum queue khác classic queue ở điểm chính nào?

**Đáp án:** Quorum queue dùng **Raft replication + majority consensus** để bảo vệ durable work queue trước một số member failures; classic queue không tự replication bằng mô hình này.

**Câu 2.** Raft leader làm gì?

**Đáp án:** Điều phối queue state changes, replicate log tới followers và chỉ hoàn tất commits hợp lệ theo consensus.

**Câu 3.** Mỗi RabbitMQ node trong cluster đều có một bản sao của mọi quorum queue?

**Đáp án:** Không. Mỗi quorum queue có **membership riêng**; số queue members không tự bằng số cluster nodes.

**Câu 4.** Majority của nhóm ba là bao nhiêu?

**Đáp án:** Hai members.

**Câu 5.** Majority của nhóm năm là bao nhiêu?

**Đáp án:** Ba members.

**Câu 6.** Quorum group size 2 có chịu được một member lỗi không?

**Đáp án:** Không. 2/2 cần online để có majority.

**Câu 7.** Quorum group size 4 chịu được mấy member lỗi?

**Đáp án:** Một, vì quorum=3.

**Câu 8.** Vì sao số lẻ thường hợp lý?

**Đáp án:** Thêm member thứ tư không tăng khả năng chịu lỗi so với nhóm ba; năm members chịu được hai faults, còn bốn chỉ một.

**Câu 9.** Nếu leader down nhưng 2/3 members còn online thì điều gì xảy ra?

**Đáp án:** Có thể bầu leader mới và phục vụ lại sau election/recovery; client có thể gián đoạn trong ngắn hạn.

**Câu 10.** Nếu chỉ còn 1/3 members?

**Đáp án:** Mất quorum; queue không thể commit/elect leader an toàn cho writes mới.

**Câu 11.** Publisher confirm ACK có chứng minh Billing đã commit DB không?

**Đáp án:** Không. ACK là broker publish outcome; business commit thuộc consumer/DB.

**Câu 12.** Vì sao message chưa publisher-confirmed không có data safety guarantee tương đương?

**Đáp án:** Có thể còn in flight, buffer, chưa reach leader/majority hoặc ACK chưa rõ; producer phải quản lý UNKNOWN/retry.

**Câu 13.** `basic.publish` không throw exception nghĩa đã replication?

**Đáp án:** Không. Phải bật publisher confirms và đợi kết quả.

**Câu 14.** `mandatory=true` giúp gì?

**Đáp án:** Khi publish không route tới queue nào, broker trả `basic.return`; confirm ACK một publish unroutable không phải lưu thành công.

**Câu 15.** Confirm timeout có nghĩa publish chắc chắn thất bại?

**Đáp án:** Không. Kết quả UNKNOWN; broker có thể đã nhận và client retry tạo duplicate.

**Câu 16.** Quorum queue có đảm bảo exactly-once processing không?

**Đáp án:** Không. Lost ACK, publisher retry và consumer redelivery có thể duplicate; cần idempotent business logic.

**Câu 17.** Consumer nên ACK trước hay sau DB commit?

**Đáp án:** Sau commit hoặc sau khi công việc được ghi bền vững đủ để hồi phục; thường sau local transaction commit.

**Câu 18.** Duplicate physical messages có luôn `redelivered=true` không?

**Đáp án:** Không. Publisher gửi hai bản mới với cùng eventId có thể mỗi bản đều là lần delivery đầu tiên.

**Câu 19.** `durable=true` có tự tạo replicas không?

**Đáp án:** Không. Durable là storage property, replication cần queue type/membership phù hợp.

**Câu 20.** RabbitMQ Stream khác quorum queue ra sao?

**Đáp án:** Stream là log với retention/offset và repeatable reads; quorum queue là replicated work queue có consumer ACK để hoàn tất jobs.

**Câu 21.** Quorum source mặc định dead-letter at-least-once?

**Đáp án:** Không. Default dead-letter strategy là at-most-once; at-least-once DLX phải bật với prerequisites.

**Câu 22.** `overflow=drop-head` có phù hợp với at-least-once quorum DLX không?

**Đáp án:** Không. Cần `reject-publish` và cấu hình đầy đủ, nếu không fallback at-most-once.

**Câu 23.** Một message đã ACK khỏi quorum queue có được giữ để replay mãi không?

**Đáp án:** Không. Work queue không phải event log vô hạn; ACK hoàn tất trách nhiệm delivery theo semantics.

**Câu 24.** Quorum bảo vệ trước admin `purge` không?

**Đáp án:** Không. Purge/delete là các thao tác có chủ ý; cần backup, RBAC và approval.

**Câu 25.** Thêm RabbitMQ node mới có thêm member cho mọi quorum queues?

**Đáp án:** Không mặc định. Cần member management hoặc CMR nếu hỗ trợ/cấu hình, rồi xác minh actual members.

**Câu 26.** `rabbitmq-queues rebalance quorum` tăng replica count?

**Đáp án:** Không. Nó chủ yếu rebalance leader placement, không thay membership.

**Câu 27.** Ba members ở cùng host có chịu được hỏng host không?

**Đáp án:** Không. Phải đánh giá failure domain và placement.

**Câu 28.** Khi nào có thể nói quorum queue còn phục vụ?

**Đáp án:** Khi queue có leader và majority members có thể làm việc theo consensus; process RabbitMQ node UP riêng lẻ chưa đủ.

**Câu 29.** Làm sao biết queue thực tế có ba members?

**Đáp án:** Kiểm tra `rabbitmq-queues quorum_status`/Management API, không chỉ nhìn initial group-size argument.

**Câu 30.** Thay classic queue sang quorum bằng policy có được không?

**Đáp án:** Không đổi queue type tại chỗ. Cần queue mới/migration/backlog reconciliation.

**Câu 31.** Vì sao dùng publish outbox dù đã có quorum?

**Đáp án:** Outbox xử lý dual-write DB + RabbitMQ và publish intent qua crash; quorum chỉ bảo vệ message sau khi broker tiếp nhận/confirm.

**Câu 32.** Tại sao monitor ready/unacked cùng business DB?

**Đáp án:** Vì queue depth/ACK không tự nói nghiệp vụ hoàn tất; phải xem business processed event/invoice state.

## 23. Checklist thiết kế quorum queue trước khi triển khai

### 23.1. Câu hỏi về dữ liệu

- [ ] Đây là **work queue** cần ACK để hoàn tất jobs, hay **log** cần đọc lại theo offset?
- [ ] Nếu mất một event, business consequence là gì? Có thể rebuild từ upstream event store/outbox không?
- [ ] Đã định nghĩa failure model: node crash, disk loss, network partition, zone loss, admin delete?
- [ ] Đã định nghĩa SLO/RPO/RTO và điều kiện “publish an toàn” là **publisher confirm ACK**?
- [ ] Producer dùng confirms, returns, outbox/UNKNOWN retry với stable event IDs?
- [ ] Consumer ACK sau DB commit, có unique idempotency/business keys?
- [ ] Có policy TTL, overflow, poison delivery-limit và DLX phù hợp?

### 23.2. Câu hỏi về quorum và topology

- [ ] Cluster có đủ **distinct nodes**, disks và failure domains?
- [ ] Mỗi critical quorum queue thật sự có **3/5 members** như thiết kế?
- [ ] Membership của queue nằm trên những nodes nào? Đã kiểm tra `quorum_status`?
- [ ] Leader placement có cân bằng không?
- [ ] Có phân tán members qua racks/AZs khi cần chịu lỗi common-mode?
- [ ] Rolling upgrade/decommission đảm bảo không mất majority?
- [ ] Có runbook add/remove/grow/shrink và catch-up?
- [ ] Có cảnh báo minority/leader election/confirm timeout/disk?

### 23.3. Câu hỏi về ứng dụng

- [ ] Java/Spring sử dụng queue type rõ ràng, một nguồn sở hữu topology, không redeclare mâu thuẫn?
- [ ] Không share AMQP Channel nguy hiểm giữa publisher threads?
- [ ] Có reconnect/recovery nhưng vẫn tự quản lý in-flight publisher outcomes?
- [ ] Manual ACK, prefetch và concurrency phù hợp DB/API downstream?
- [ ] Không dùng `redelivered`/delivery tag làm unique business identity?
- [ ] Có DLQ ownership, replay có phê duyệt/idempotency khi cần?
- [ ] Có end-to-end trace từ `eventId` tới DB business effect?

### 23.4. Câu hỏi về vận hành

- [ ] Storage budget tính cả queue members, logs, snapshots, catch-up và free space?
- [ ] Có dashboard source queue health riêng, không chỉ cluster status?
- [ ] Có tối thiểu một test dừng leader và một test publisher UNKNOWN trên staging?
- [ ] Có alert khi lost majority hoặc khi chỉ còn majority mỏng?
- [ ] Quyền configure/purge/delete bị giới hạn, có audit và backup?
- [ ] Mọi thay đổi DLX/overflow/membership đã đánh giá các message còn pending?
- [ ] Có quy trình migration thay vì xóa queue classic có backlog?

### 23.5. Tiêu chuẩn chấp nhận một event quan trọng

Ví dụ Order Service cần bảo đảm không bỏ qua sự kiện tạo đơn:

```text
1. Order DB commit business state + outbox event E.
2. Relay publish E (same eventId) với mandatory + confirms.
3. RabbitMQ quorum queue ACK sau khi quorum chấp nhận.
4. Outbox relay mark SENT, hoặc UNKNOWN nếu chưa nhận confirm.
5. Billing consumer manual-ACK sau idempotent DB transaction.
6. Nếu crash/lost ACK → retry cùng eventId, DB chống trùng.
7. Nếu Billing không xử lý → DLQ/alert/reconciliation theo deadline.
8. Business owner xác minh invoice state thay vì chỉ queue depth.
```

**Chỉ khi liên kết các ranh giới này**, quorum data safety mới có tác dụng đối với **business correctness end-to-end**.

## 24. Tài liệu tham khảo chính thức

Các hành vi về queue types, Raft leader/member placement, delivery limits, DLX strategy và recovery **phụ thuộc RabbitMQ version**. Tài liệu RabbitMQ tại thời điểm bài này được biên soạn dùng trang [Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) của nhánh tài liệu hiện hành (trang có thể cập nhật về sau). Khi triển khai một version cố định, hãy mở **versioned docs** tương ứng và không áp nguyên các tham số của một phiên bản khác.

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): kiến trúc Raft/replication, group size, fault tolerance, data safety, leader election, declaration, membership management và điều kiện dead-lettering an toàn.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirm semantics với quorum queues, ACK/NACK, return ordering, consumer ACK và in-flight outcomes.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): quorum failover trong network partitions, leader election, client disconnect/recovery và redelivery.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue types, durability, declaration/property equivalence, queue lifecycle và ordering.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): giới hạn durability/availability của classic queue, bối cảnh chuyển đổi từ classic replication cũ.
- [RabbitMQ — Persistence Configuration](https://www.rabbitmq.com/docs/persistence-conf): cơ chế lưu Raft log/quorum disk footprint và tác động kích thước message tới throughput.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher retries, consumer redelivery, failure handling và data safety assumptions.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`, `basic.return`, routing và publisher flow control.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter causes/metadata, at-most-once transfer mặc định và at-least-once cho quorum source khi đủ điều kiện.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, overflow `drop-head`/`reject-publish` và hậu quả cho producer.
- [RabbitMQ — RabbitMQ Streams](https://www.rabbitmq.com/docs/streams): append-only log, retention/offset, khác biệt với work queues.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `queueDeclare`, `confirmSelect`, `basicPublish`, manual ACK, recovery và Channel usage.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): health/metrics, alarms, Prometheus/Management API.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, publisher confirms/returns và template behavior.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): MANUAL/AUTO/NONE ACK modes, prefetch và concurrency.
- [Spring AMQP — Configuring Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): quản lý declarations, QueueBuilder, declarables và policies.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): local transaction/commit/rollback, hỗ trợ idempotency.

### 24.1. Kiểm chứng version trước khi dùng code trong production

| Vấn đề | Điều phải kiểm tra |
|---|---|
| RabbitMQ version/feature flags | Quorum queue support, dead-letter strategy, delivery-limit default |
| Java Client version | API callbacks, recover behavior, confirm/return ordering |
| Spring AMQP version | `QueueBuilder.quorum()`, correlated confirms/returned message, listener container options |
| Group size/membership | Actual member list, leader and quorum available sau declaration |
| Queue arguments/policies | Type, default queue type, DLX/overflow/limit priority |
| Cluster topology | Nodes/AZs/disk durability, network partition policy, upgrades |
| Workload | Confirm latency under 3/3 vs 2/3, recovery/catch-up, disk, backlog |

**Các Java/Spring snippets, lệnh CLI và kết quả lab trong bài là tài liệu minh họa/kịch bản kiểm thử, không phải bằng chứng đã biên dịch hoặc thực thi trên cluster của người học**. Chỉ sử dụng với dữ liệu mô phỏng và xác minh CLI/version trước khi chạm production.

## 25. Tổng kết

**Quorum queue giải quyết bài toán lưu trữ/sao chép một work queue trên nhiều RabbitMQ nodes bằng Raft, nhằm bảo vệ dữ liệu đã được xác nhận và duy trì khả năng phục vụ qua một số member failures.** Với ba members, đa số là hai; một member lỗi vẫn có thể bầu leader mới. Với năm members, đa số là ba; có thể chịu hai lỗi. Điều kiện cần luôn là **majority của các members thuộc chính queue đó**, không phải số nodes còn chạy trong toàn cluster.

Với publisher confirms, RabbitMQ chỉ ACK những lần publish được broker chấp nhận theo quorum replication semantics. **Chưa confirm không có nghĩa chưa tới broker, và confirm ACK không có nghĩa consumer đã commit nghiệp vụ.** Khi leader failover, consumer ACK thất lạc hoặc publisher retry sau timeout, **redelivery/duplicate** là điều có thể xảy ra. Do vậy producer cần **outbox + stable event ID + confirms/returns**, consumer cần **manual ACK sau DB commit + idempotency**.

Quorum không tự chống mất dữ liệu khi **mất majority vĩnh viễn, xóa/purge queue, sai policy/TTL, hoặc business handler ACK quá sớm**; cũng không mặc định có at-least-once dead-letter transfer tới DLQ. Giá trị thực tế của quorum chỉ phát huy khi có **member placement đúng failure domains, capacity planning, monitoring và quy trình maintenance/recovery giữ quorum**, phối hợp cùng data model và vận hành ứng dụng. Mục tiêu là **an toàn với những message đã được xác nhận trong failure model rõ ràng**, không phải lời hứa “không bao giờ mất hoặc xử lý trùng bất kỳ message nào”.
