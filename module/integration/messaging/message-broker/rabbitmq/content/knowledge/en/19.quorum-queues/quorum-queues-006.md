# Xác nhận publish trong quan hệ với việc sao chép dữ liệu ở RabbitMQ Quorum Queue

Trong một hệ thống nhắn tin bất đồng bộ, publisher gọi `basicPublish` thành công **không đồng nghĩa** dữ liệu đã được RabbitMQ lưu an toàn. Byte được ghi vào TCP socket có thể chưa tới broker; một leader có thể đã nhận message nhưng chưa kịp sao chép tới các replica; hoặc message đã an toàn trong queue nhưng **publisher không nhận được confirm** do kết nối bị mất. Những khác biệt này đặc biệt quan trọng với **quorum queue**, loại queue sử dụng cơ chế đồng thuận để sao chép và duy trì trạng thái qua các RabbitMQ nodes.

Bài thuộc chương **Quorum queue** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ bằng exchange, queue, binding, routing và Java/Spring AMQP; kết hợp publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cluster. Chủ đề trực tiếp là **“Xác nhận publish trong quan hệ với việc sao chép dữ liệu”**: message được confirm vào lúc nào, quorum đồng thuận ra sao, chuyện gì xảy ra khi leader/follower chết hoặc mạng bị chia cắt, và ứng dụng phải xử lý confirm `ACK`, `NACK` hoặc `UNKNOWN` thế nào.

> **Ý chính:** Đối với message được route tới một **quorum queue**, RabbitMQ chỉ phát publisher confirm thành công khi message đã được **sao chép và xác nhận bởi quorum (đa số) các thành viên** của queue, trở thành dữ liệu an toàn theo mô hình lỗi của quorum queue. Confirm **không** có nghĩa mọi replica đã bắt kịp, consumer đã xử lý nghiệp vụ hay mọi điều kiện thiên tai/phá hủy toàn bộ dữ liệu đều đã được bảo vệ. Khi publisher không nhận được confirm, kết quả có thể **chưa rõ**, tuyệt đối không tự kết luận message chưa vào queue.

## 1. Mục tiêu và thuật ngữ cần thống nhất

Sau bài học, người đọc có thể:

1. Giải thích **leader, follower, Raft log, commit, majority/quorum** ở cấp từng quorum queue.
2. Mô tả mốc **publisher confirm ACK** so với **leader nhận message, các replica ghi log và đa số xác nhận**.
3. Phân biệt publisher `basic.ack`/`basic.nack`, consumer `basic.ack`/`basic.nack`, `basic.return` và ACK ứng dụng.
4. Tính quorum cho nhóm 3/5/7 thành viên; giải thích sự đánh đổi **an toàn dữ liệu và khả dụng khi mất đa số**.
5. Phân tích failure windows: leader chết **trước/sau** khi commit, mất confirm trên đường mạng, follower trễ hoặc partition.
6. Dùng Java client/Spring AMQP publish có **confirm**, nhận biết **unroutable**, giữ **stable event ID** và tiếp tục với outbox/idempotency khi outcome chưa rõ.
7. Theo dõi confirm latency, replication/quorum health, flow control, và thực hiện chaos test **chỉ trong lab cô lập**.

### Bảng thuật ngữ

| Khái niệm | Ý nghĩa trong bài |
| --- | --- |
| **Quorum queue** | RabbitMQ queue sao chép bằng thuật toán đồng thuận dựa trên Raft, có leader và các members |
| **Member/replica** | Một bản sao của queue trên một RabbitMQ node; **không** phải một consumer |
| **Leader** | Thành viên điều phối thao tác trên queue và replication/commit |
| **Follower** | Thành viên nhận các bản ghi Raft và tham gia quorum |
| **Group size** | Số thành viên đã cấu hình cho **queue đó** (ví dụ 3), không nhất thiết bằng tổng số cluster nodes |
| **Majority/quorum** | Số phiếu/replicas tối thiểu để queue đồng thuận: \(\lfloor n/2\rfloor+1\) |
| **Commit** | Thao tác log được xác nhận qua majority theo cơ chế đồng thuận; có thể được bảo toàn qua failover theo giả định của Raft |
| **Publisher confirm** | Phản hồi broker gửi **về publishing channel** cho một hoặc nhiều publish sequence numbers |
| **Consumer acknowledgement** | Consumer xác nhận **delivery trên consuming channel**, độc lập publisher confirms |
| **Unknown publish outcome** | Client không nhận được kết luận ACK/NACK chắc chắn do timeout, disconnect hoặc failover |

**Giới hạn:** các ngữ nghĩa ở đây áp dụng cho **RabbitMQ AMQP 0-9-1 publisher confirms** và quorum queues. Một số chính sách, field CLI, tính năng retry/delivery limit và cách đo metrics thay đổi theo RabbitMQ version; khi triển khai phải kiểm phiên bản đang chạy.

## 2. Quorum queue sao chép qua những nút nào?

Giả sử cluster có ba RabbitMQ nodes: `rabbit@a`, `rabbit@b`, `rabbit@c`. Queue `orders.critical` được khai báo là **quorum queue** và có ba members, một member trên mỗi node:

```mermaid
flowchart TB
    P["Order Publisher"] -->|"AMQP basic.publish"| EX["orders.events<br/>direct exchange"]
    EX -->|"order.created"| L["rabbit@a<br/>orders.critical LEADER<br/>Raft log"]
    L -->|"replicate log entry"| F1["rabbit@b<br/>FOLLOWER"]
    L -->|"replicate log entry"| F2["rabbit@c<br/>FOLLOWER"]
    F1 -->|"replication ACK"| L
    F2 -->|"replication ACK"| L
    L -->|"quorum committed → publisher confirm"| P
```

**Một quorum queue không phải ba queues độc lập.** Nó là **một logical queue** được lưu tại nhiều members để chịu lỗi node. Exchange quyết định route tới logical queue; RabbitMQ tự xử lý leader, replication và follower membership. Publisher không cần phát message ba lần và cũng **không nên** tự publish một bản tới từng node để “tăng độ bền”.

### 2.1. Queue members khác với cluster members

Một RabbitMQ cluster có **5 nodes**, nhưng queue `orders.critical` có thể chỉ có **3 members**. Khi ấy quorum của queue vẫn là **2/3**, **không phải 3/5**. Hai cluster nodes không chứa replica của queue đó không được tính vào majority của queue.

Ngược lại, một queue có 5 members trên cluster có ít nhất 5 nodes cần **3/5** để đạt majority. Mất một node nằm ngoài queue membership thường không làm giảm quorum của queue ấy, dù có thể ảnh hưởng connections hoặc các queue khác.

### 2.2. Thành viên không tự tăng chỉ vì thêm node

Việc thêm RabbitMQ node mới vào cluster **không tự bảo đảm** các quorum queues cũ có thêm member ở node đó. Quản trị viên phải quản lý membership bằng quy trình hỗ trợ của phiên bản triển khai (ví dụ các công cụ `rabbitmq-queues add_member`, `grow`, `shrink`) hoặc cơ chế membership reconciliation được cấu hình. **Đây là thao tác vận hành thay đổi dữ liệu cluster, không phải bài thực hành trên production.**

### 2.3. Quorum queue yêu cầu tính bền vững

Quorum queue là durable, không hỗ trợ exclusive/temporary queue theo mô hình thông thường. Khi khai báo qua AMQP 0-9-1, `x-queue-type=quorum` là queue argument xác định loại queue lúc tạo, không thể đổi một classic queue có sẵn thành quorum chỉ bằng redeclare hoặc cập nhật policy.

RabbitMQ lưu message vào quorum queue trên disk theo semantics của loại queue này, kể cả khi AMQP message được gắn non-persistent. Tuy nhiên, trong hệ thống nghiệp vụ nên **chủ động publish persistent (`deliveryMode=2`)** để nhất quán khi message được route tới các queue types khác, dead-lettered sang destination queues, hoặc tham gia đường xử lý khác.

## 3. Majority là bao nhiêu và chịu được mấy lỗi?

Với \(n\) members:

\[
q=\left\lfloor \frac{n}{2} \right\rfloor+1
\]

Trong đó \(q\) là số members tối thiểu cần tham gia majority. Số members có thể mất mà vẫn còn đủ majority (khi các members còn lại liên lạc và hoạt động bình thường) là \(n-q\).

| Members của **một queue** | Majority cần có | Số member failures có thể chịu | Mô hình |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Không có khả năng chịu mất node chứa member |
| 2 | 2 | 0 | Một node mất làm queue mất majority |
| 3 | 2 | 1 | Cấu hình HA phổ biến |
| 4 | 3 | 1 | Không tăng số lỗi chịu được so với 3 |
| 5 | 3 | 2 | Phù hợp khi cần chịu mất hai members |
| 6 | 4 | 2 | Không tăng lỗi chịu được so với 5 |
| 7 | 4 | 3 | Đổi lại chi phí replication lớn hơn |

**Tại sao hay chọn số lẻ?** Thêm member từ 3 lên 4 vẫn chịu được tối đa **1 lỗi member**, nhưng tăng replication/storage overhead. Lên 5 có thể chịu **2 member failures**, với chi phí lớn hơn. Số lẻ không phải “bùa bảo đảm HA”; độ an toàn thực tế còn phụ thuộc failure domains, disk, network latency, khả năng quorum và vận hành.

### 3.1. Majority không đồng nghĩa “mọi replica”

Trong queue ba members A/B/C, A leader và B đã xác nhận, C đang lag. Khi **A+B đủ majority**, broker có thể xác nhận publish; **không phải chờ C** bắt kịp mới confirm. C vẫn được đồng bộ theo cơ chế replication khi phục hồi/tiến triển.

Điều này giữ được throughput tốt hơn yêu cầu **100% replicas ACK trước mỗi publish**, đồng thời một leader mới có thể được bầu từ nhóm có committed entries theo Raft safety rules.

### 3.2. Khi mất đa số

Nếu queue ba members chỉ còn A hoạt động/được kết nối trong một partition, A **không thể đơn phương commit một bản ghi mới** theo majority consensus, dù nó vẫn nhận được traffic TCP qua một RabbitMQ node. Publisher sẽ không nhận confirm thành công cho một message chưa đạt quorum commit; việc publish có thể **chờ, gặp timeout hoặc thất bại** tùy chặng, phiên bản và trạng thái cluster.

Quorum queue ưu tiên **không xác nhận dữ liệu chưa đạt majority** hơn là tiếp tục chấp nhận writes với rủi ro chia não (*split brain*). Đây là đánh đổi **consistency/data safety vs availability** quan trọng.

## 4. Luồng publish từ TCP đến quorum publisher confirm

Một bản vẽ đường đi chi tiết cho queue 3 members:

```mermaid
sequenceDiagram
    participant P as Java publisher
    participant E as RabbitMQ exchange
    participant L as Leader A
    participant F1 as Follower B
    participant F2 as Follower C
    P->>P: channel.confirmSelect()
    P->>E: basic.publish(eventId=evt-42, persistent)
    E->>L: Route to orders.critical
    L->>L: Append/persist Raft log entry
    par Replicate to B
        L->>F1: Append log entry
        F1-->>L: Accepted/confirmed
    and Replicate to C
        L->>F2: Append log entry
        Note over F2: C có thể lag/không phản hồi ngay
    end
    Note over L: Leader + B = 2/3 → commit theo quorum
    L-->>P: Publisher basic.ack(seqNo)
    Note over P: BROKER_CONFIRMED; chưa phải business completed
    L-->>P: Không có consumer ACK tại bước này
```

Đường minh họa **không khẳng định một chuỗi RPC cố định trong mọi phiên bản**; leader có thể batch/pipe Raft entries, log writes/fsync và confirms. Ngữ nghĩa quan trọng là **quorum đã chấp nhận/xác nhận message trước khi broker đưa publisher ACK về client**.

### 4.1. Các mốc không được đánh đồng

| Mốc | Sự kiện | Publisher có thể kết luận gì? |
| --- | --- | --- |
| A | Code gọi `basicPublish` và hàm trả về | Đã đưa publish vào client/network path; **chưa có broker guarantee** |
| B | Broker nhận protocol frames | Broker nhìn thấy request; **chưa chắc route thành công** |
| C | Exchange chọn một/many queues | Có đích route; **chưa chắc queue an toàn** |
| D | Leader ghi/nhận log entry | Có một bản tại leader; **chưa đủ quorum** |
| E | Majority replicas chấp nhận/xác nhận Raft entry | Quorum commit/data-safe theo queue semantics |
| F | Broker phát `basic.ack` publisher confirm | Broker xác nhận publish sequence thành công |
| G | Client **thật sự nhận** confirm ACK | App có bằng chứng `BROKER_CONFIRMED` cho publish đó |
| H | Consumer nhận, xử lý, commit business và `basicAck` delivery | Nghiệp vụ tiến triển; **độc lập với publisher confirm** |

**Một message có thể đạt E/F nhưng không đạt G** nếu đường kết nối tới publisher chết sau commit; đó là **`UNKNOWN` phía publisher**. Nếu producer tự phát lại mà không giữ `eventId`, duplicate business effects có thể xảy ra.

### 4.2. Disk và fsync có liên quan như thế nào?

Quorum queues dùng log trên disk và cơ chế đồng thuận; tài liệu kỹ thuật RabbitMQ mô tả message được publisher-confirmed sau khi đã được **ghi và fsync trên một quorum các nodes**. Tuy nhiên, người viết ứng dụng không nên đoán thời gian riêng của từng lời gọi `fsync` hoặc suy từ một dòng log WAL rằng publish cụ thể đã được confirm. API contract mà publisher quan sát là **`basic.ack` confirm sau quorum acceptance**, còn thành viên lag, batching, segment compaction và WAL flushing là phần broker đảm nhiệm.

Điều này khác yêu cầu “ghi vào disk của **tất cả** replicas”: majority đủ cho confirm. Nó cũng khác “ghi vào RAM của leader” hoặc “TCP `send()` thành công”.

### 4.3. Confirmed rồi message vẫn có thể biến mất khỏi queue vì các lý do hợp lệ

Một `BROKER_CONFIRMED` không hứa message sẽ **nằm trong queue vĩnh viễn**. Message có thể:

- Được consumer nhận, **ACK** và broker loại bỏ sau xử lý.
- Hết **message TTL**, bị dead-letter hoặc loại theo policy.
- Bị loại theo queue length/overflow/delivery-limit semantics đã cấu hình.
- Được operator purge hoặc queue bị xóa.
- Chịu một **sự cố vượt giả định fault tolerance** (ví dụ hỏng/mất vĩnh viễn mọi bản replica cần thiết, hủy toàn bộ disk/backup).

Publisher confirm nói về **accepted/safe tại mốc publish**, không bảo đảm retention/business completion bất chấp policy và hành động về sau.

## 5. Publisher ACK khác consumer ACK và các ACK khác ra sao?

Chữ **ACK** xuất hiện nhiều nơi nhưng không có một ý nghĩa chung:

| ACK/response | Hướng đi | Ý nghĩa |
| --- | --- | --- |
| AMQP publisher `basic.ack` trong confirm mode | Broker → publishing channel | Publish sequence đã được broker xử lý thành công theo semantics của các queues đích |
| AMQP publisher `basic.nack` trong confirm mode | Broker → publishing channel | Broker không thể xác nhận thành công publish đó |
| AMQP `basic.return` | Broker → publishing channel | Một message `mandatory=true` **không route tới queue nào** |
| AMQP consumer `basic.ack` | Consuming channel → broker | Consumer xác nhận delivery tương ứng đã được xử lý/trách nhiệm đã chuyển an toàn |
| AMQP consumer `basic.nack`/`basic.reject` | Consuming channel → broker | Delivery bị từ chối; requeue hoặc dead-letter tùy flags/policy |
| HTTP 200/202 từ business API | Application/service → caller | Chỉ có semantics do API contract quy định; có thể mới accepted |
| DB COMMIT | Database → application | Transaction nội bộ đã commit; **không** bao gồm broker/external gateway tự động |

**Không gọi consumer `basicAck` là “publisher confirm của người nhận”**. Publisher confirm và consumer acknowledgement **độc lập**; việc một bên dùng `basic.ack` không chứng minh bên kia đã hoạt động.

### 5.1. Consumer có thể nhận khi publisher chưa nhìn thấy confirm?

Có thể có những cuộc đua/độ trễ đường mạng: broker đã commit và phát delivery, nhưng publisher ACK chưa tới hoặc bị mất. Vì vậy publisher cần **stable logical event IDs**, còn consumer cần **idempotency**. Không dựa vào thứ tự wall-clock của logs từ publisher và consumer ở hai máy khác nhau để xác định dữ liệu đã an toàn.

### 5.2. Confirm là theo publishing channel, không theo consumer channel

Publisher bật:

```java
channel.confirmSelect();
```

Sau đó broker xác nhận các publish sequence numbers trên **channel này**. Khi channel/connection bị đóng và tạo channel mới, số thứ tự, outstanding map và confirm mode phải được quản lý **theo generation mới**. Không mang sequence number cũ gắn vào confirm của channel mới.

## 6. Exchange routing: quorum confirm không thay thế `mandatory` và topology check

Một điểm dễ bỏ sót: RabbitMQ có thể **phát publisher confirm ACK cho message không route tới queue nào**. Nếu publisher không bật `mandatory`, exchange có thể drop unroutable message theo semantics thông thường mà publisher vẫn nhận `basic.ack` vì broker đã xử lý request.

```mermaid
flowchart TD
    P["Publisher confirm mode"] --> EX["orders.events exchange"]
    EX --> MATCH{"Có matching binding?"}
    MATCH -->|Không| NR["Không có queue nhận"]
    NR -->|"mandatory=true"| RET["basic.return rồi basic.ack"]
    NR -->|"mandatory=false"| ACK["basic.ack<br/>có thể đã drop"]
    MATCH -->|Có| Q["Quorum queue"]
    Q --> MAJ["Majority accepted/committed"]
    MAJ --> OK["basic.ack publisher confirm"]
```

### 6.1. `mandatory=true` + ReturnCallback

Với AMQP 0-9-1, `mandatory=true` yêu cầu broker trả về message nếu **không thể route tới bất kỳ queue nào**. Thông thường, `basic.return` tới trước publisher `basic.ack` của cùng publish. Vì vậy success condition cần gồm:

```text
PUBLISH_SUCCESS = broker_confirm_ACK
                  AND no_basic_return_for_this_publish
                  AND expected_topology_contract_satisfied
```

Điều kiện cuối quan trọng: `mandatory` chỉ phát hiện **hoàn toàn unroutable**; nếu exchange route tới **một queue sai** nhưng không tới queue bắt buộc, không có `basic.return`. Cần **topology contract tests**, binding verification và app-level completion metrics.

### 6.2. Một exchange route tới nhiều queues

Giả sử `OrderPaid` route cùng lúc tới:

```text
orders.events (topic)
   ├── billing.work (quorum, 3 members)
   └── audit.events (quorum, 5 members)
```

Theo semantics publisher confirms, với một message được route tới nhiều queues, broker chỉ confirm khi **các queues đích đều chấp nhận** message theo yêu cầu tương ứng. Billing cần **2/3**, Audit cần **3/5**, nhưng đây là **hai consensus groups khác nhau**.

**Không có một Raft majority chung 5/8** cho hai queues. Cũng không nên hiểu một confirm là **distributed atomic transaction** khiến tất cả queues commit/rollback cùng nhau. Nếu một queue đã nhận/commit nhưng queue khác chậm hoặc failure và publisher không có confirm, retry có thể tạo duplicate ở queue đã nhận; consumer groups phải idempotent.

### 6.3. `mandatory` không đảm bảo giao tới đúng mọi consumer group

Nếu event cần **Billing + Audit**, nhưng binding Audit bị thiếu còn Billing vẫn nhận được, `mandatory=true` **không bắt lỗi thiếu Audit**. Hãy có checklist/topology verification trước rollout và metrics nghiệp vụ cho từng consumer group.

## 7. Quorum confirm bảo vệ điều gì và không bảo vệ điều gì?

| Nhận định | Đúng/sai | Giải thích |
| --- | --- | --- |
| “`basicPublish` trả về là đã nhân bản xong” | **Sai** | Chỉ có confirm mới quan sát được điều kiện xác nhận |
| “Publisher ACK quorum nghĩa là mọi replica đã nhận” | **Sai** | Majority, không phải tất cả members |
| “Queue 3 members cần ít nhất 2 members đồng thuận” | **Đúng** | Quorum `2/3` |
| “Queue 5 members cần 3/5” | **Đúng** | Quorum `3/5` |
| “Cluster 5 nodes nghĩa mọi quorum queue cần 3 nodes” | **Sai** | Majority tính theo **queue membership** |
| “Follower C lag nhưng leader + B đã commit thì có thể confirm” | **Đúng** | Majority đủ |
| “Mất quorum, leader một mình vẫn có thể confirm write an toàn” | **Sai** | Không được commit write mới thiếu majority |
| “ACK quorum là consumer đã xử lý thành công” | **Sai** | Consumer ACK là cơ chế khác |
| “ACK quorum có nghĩa message không bao giờ bị TTL/purge” | **Sai** | Retention/queue lifecycle vẫn áp dụng |
| “Publisher timeout nghĩa message chắc chắn chưa vào queue” | **Sai** | Confirm có thể đã bị thất lạc |
| “Không có `basic.return` nghĩa route tới tất cả queues mong muốn” | **Sai** | `mandatory` chỉ kiểm hoàn toàn unroutable |
| “Quorum queue tự chống trùng theo `messageId`” | **Sai** | Cần dedup/idempotent consumer ở tầng ứng dụng |
| “Hai queues cùng nhận event được commit atomic bởi một confirm” | **Sai** | Confirm phản ánh acceptance, không phải multi-queue distributed transaction |
| “Quorum confirmed giúp chịu lỗi một minority members theo fault model” | **Đúng có điều kiện** | Phải còn majority, không mất vĩnh viễn tất cả dữ liệu/vi phạm giả định hệ thống |

**Mô hình đúng:** publisher confirm là **ranh giới broker data safety**; business consistency cần thêm **outbox, retry có kiểm soát, consumer acknowledgements và idempotency**.

## 8. Kịch bản leader hỏng trước, trong và sau khi replication

Để suy luận đúng khi leader failover, hãy chia quá trình publish theo **ranh giới quorum commit** và **ranh giới publisher nhận confirm**.

```mermaid
flowchart TD
    A["Publisher basic.publish(evt-42)"] --> B["Leader nhận entry"]
    B --> C{"Entry đã commit<br/>qua majority?"}
    C -->|Chưa| D["Leader mất / partition"]
    D --> E["Uncommitted entry có thể không tồn tại<br/>sau leader election"]
    E --> U["Publisher outcome UNKNOWN<br/>nếu chưa nhận ACK/NACK"]
    C -->|Rồi| F["Quorum committed"]
    F --> G{"Publisher đã nhận confirm ACK?"}
    G -->|Có| H["BROKER_CONFIRMED"]
    G -->|Chưa, connection mất| I["Publisher UNKNOWN<br/>nhưng message có thể đã safe"]
    U --> R["Outbox replay cùng eventId<br/>consumer idempotent"]
    I --> R
```

### 8.1. Leader chết trước majority commit

1. Publisher gửi `evt-42`; RabbitMQ leader A ghi/nhận log entry.
2. Chưa có quorum xác nhận (ví dụ chỉ A có entry, B/C chưa nhận).
3. A crash; B/C bầu leader mới.
4. Entry chưa committed **có thể không được giữ** trên leader mới, theo Raft log reconciliation.
5. Publisher không có **positive confirm** chắc chắn cho lần publish ấy.

Nếu publisher nhận một channel/connection error hoặc timeout, điều cần làm là **quản lý outcome chưa rõ và thử lại với stable `eventId`**. Không tuyên bố “message chắc chắn mất”, bởi network/leader timing có thể khác điều ứng dụng nhìn thấy.

### 8.2. Leader chết sau majority commit nhưng trước khi publisher nhận confirm

1. Leader A và follower B xác nhận entry, đạt **2/3**.
2. Message đã committed trong consensus group.
3. Leader A chết trước khi `basic.ack` tới publisher, hoặc ACK đã gửi nhưng bị mất trong TCP.
4. B/C bầu leader mới, committed entry được bảo toàn theo giả định Raft/quorum.
5. Publisher thấy **timeout/disconnect**, dù message đã được queue tiếp nhận an toàn.
6. Khi outbox relay phát lại, **có thể xuất hiện duplicate message**, không phải lỗi dữ liệu được commit mất.

**Hệ quả:** “không thấy confirm” **khác** “broker không commit”. Nếu producer randomize `messageId` ở mỗi lần publish lại, consumer event dedup có thể không phát hiện replay.

### 8.3. Leader chết sau khi publisher đã nhận confirm

Khi publisher đã nhận confirm ACK sau quorum commit, việc mất **một member** của nhóm 3 vẫn để lại 2 members, đủ quorum để hệ thống bầu leader mới và tiếp tục xử lý, theo fault model. Message có thể còn trong queue hoặc đã được consumer ACK/delete đúng nghiệp vụ.

**Không suy ra:** “mọi lúc cứ còn hai cluster nodes thì queue sống”. Hai nodes còn lại phải là **queue members có thể liên lạc**, không bị mất disk/corrupted storage, không bị ngắt mạng tạo minority partition, và cluster/queue phải còn đáp ứng những điều kiện Raft đang sử dụng.

### 8.4. Thời gian bầu lại leader

Khi leader thất bại, có thể có một khoảng thời gian:

- Routing/publishing bị chậm trong lúc xác định leader mới.
- Confirms của messages in-flight tới muộn hoặc publish bị `basic.nack` trong một số tình huống.
- Client gặp timeout hoặc connection/channel recovery.
- Consumer registration/delivery bị gián đoạn.

Không đặt SLA cụ thể “failover chắc chắn hoàn tất trong N mili giây” chỉ dựa vào tài liệu kiến trúc. Đo trên topology, network, phiên bản và workload thực tế.

## 9. Network partition: bảo vệ safety bằng cách ngừng xác nhận trên minority

Xét quorum queue ba members A/B/C:

```text
Trước partition:
  A (leader)  <--> B (follower) <--> C (follower)

Sau partition:
  [A]               [B --- C]
  minority          majority 2/3
```

Nếu A bị cô lập và B/C còn kết nối, A **không có quyền tạo một committed write mới chỉ bằng chính nó**. B/C có thể bầu leader mới khi đủ điều kiện. Publisher đang kết nối vào A hoặc qua node chuyển tiếp tới A có thể thấy in-flight confirms bị treo/trễ/timeout trong giai đoạn chuyển tiếp.

### 9.1. Cần phân biệt hai loại “quorum”

1. **Cluster membership**: danh sách RabbitMQ nodes cùng cluster.
2. **Queue Raft membership**: danh sách members thực tế của **logical quorum queue**.

Quy tắc majority phục vụ xác nhận publish ở đây **dựa trên queue Raft membership**. Một cluster có thể còn nhiều nodes nhưng một queue cụ thể vẫn mất majority nếu các nodes giữ members của queue đó bị ảnh hưởng.

### 9.2. Lỗi không đối xứng

Với queue A/B/C, mất **A leader** khác mất **C follower** về độ gián đoạn:

- Mất C follower, A+B vẫn majority → publish có thể tiếp tục được confirm, dù replication backlog/độ dự phòng giảm.
- Mất A leader, B+C còn majority → cần leader election, có thể có một khoảng dừng/ngắt confirm.
- Mất B và C, chỉ còn A → **không còn majority**, không thể confirm writes an toàn.
- A còn mạng với B nhưng C tách ra → A+B có majority; C lag sẽ phải bắt kịp khi trở lại.

**Kết luận:** sự cố một follower không nhất thiết chặn confirmations; mất đa số thì không còn điều kiện confirm cho writes mới.

### 9.3. Không sửa lỗi minority bằng cách “đổi cluster strategy” tùy tiện

Không được xóa/định nghĩa lại quorum queue, force-reset replica, đổi queue type, thêm node vào topology mà bỏ qua consistency rules hoặc dùng scripts phá dữ liệu để lấy lại throughput. Các thao tác membership/downtime/failover cần runbook và backup, đặc biệt nếu chứa event không thể mất.

## 10. Khi publisher thấy ACK, NACK, RETURN hoặc không thấy gì

Đây là **bảng quyết định cốt lõi** cho publisher của một ứng dụng nghiệp vụ:

| Quan sát ở client | Ý nghĩa trực tiếp | Xử lý an toàn |
| --- | --- | --- |
| `basic.ack` publisher confirm, không return, topology đúng | Broker đã xử lý publish thành công tới queues đích; quorum queues đã được majority chấp nhận | Mark outbox `BROKER_CONFIRMED`; tiếp tục theo dõi business completion độc lập |
| `basic.ack` **và** `basic.return` | Không route tới bất cứ queue nào với `mandatory=true` | **Không** mark delivered; sửa binding/topology, retry có kiểm soát |
| `basic.nack` publisher confirm | Broker không xác nhận thành công publish | Retry theo policy, stable event ID, xem lại channel/broker |
| Connection/channel mất trước confirm | Không có kết luận từ broker mà client tin cậy | `PUBLISH_UNKNOWN`, giữ outbox và replay idempotent |
| Confirm wait timeout | Broker có thể đã commit nhưng confirm chưa tới | `PUBLISH_UNKNOWN`, không xóa outbox, không mặc định publish fail |
| `basicPublish` throw trước khi ghi frames hoàn chỉnh | Publish thất bại ở phía client; broker outcome có thể vẫn bất định tùy điểm lỗi | Giữ record, recovery theo new channel/generation và idempotency |
| Broker phát `connection.blocked` | Resource alarm đang gây chậm/chặn publisher | Pause/rate-limit publishing, bounded in-flight, không mở connections vô hạn |
| Confirm ACK nhưng downstream báo chưa xử lý | Broker accepted ≠ consumer completed | Điều tra consumer/inbox/DLQ/business state, không phát duplicate tùy tiện |

### 10.1. Tại sao cần trạng thái `PUBLISH_UNKNOWN`?

Trong mạng phân tán, client có thể gửi bytes rồi mất socket trước khi nhận response. Không có cách dùng chính timeout của publisher để phân biệt hoàn toàn hai thế giới:

```text
World A: Broker chưa commit → replay cần thiết.
World B: Broker đã commit → replay có thể tạo duplicate.
```

Mẫu xử lý đúng là **at-least-once publishing với stable ID và idempotent consumption**. Nếu business không chấp nhận trùng side effects, cần operation-key uniqueness/transaction và trạng thái kết quả riêng, không chỉ nỗ lực “chọn world A hay B”.

### 10.2. `basic.nack` không giống “queue thiếu quorum nên sẽ NACK ngay”

Publisher `basic.nack` thường biểu hiện broker không thể xử lý publish. Nhưng khi queue mất quorum, publisher có thể **đợi**, thấy **latency tăng**, gặp **client timeout**, hoặc bị **channel/connection failure** trong quá trình leader failover; không có cam kết cứ thiếu majority sẽ luôn có NACK tức thì. Hệ thống phải có **deadline/timeout và in-flight budget**.

### 10.3. Khi confirm ACK tới muộn

Nếu client timeout ở giây thứ 10 và coi publish là `UNKNOWN`, một confirm ACK có thể tới sau ở cùng channel/generation. Trạng thái outbox cần **idempotent transition**:

```text
PENDING -> IN_FLIGHT -> CONFIRMED
                   \-> UNKNOWN
UNKNOWN -> CONFIRMED  (nếu nhận confirm tin cậy cho attempt đó)
UNKNOWN -> RETRY_READY (nếu còn cần replay)
```

Không để stale callback của channel generation cũ **đánh dấu thành công** một publish attempt mới với cùng sequence number trên channel khác. Correlation cần thêm **attempt ID + channel generation + publish sequence number**.

## 11. Độ bền trong cluster không thay thế backup, retention và idempotency

Một quorum queue tăng độ an toàn khi minority members thất bại, nhưng không loại bỏ mọi rủi ro:

- **Xóa queue/purge** có chủ đích hoặc sai sót vẫn làm mất message tương ứng.
- **TTL, overflow, delivery limit, DLX policy** có thể khiến message rời queue; chúng không bị “vô hiệu hóa vì quorum”.
- **Consumer ACK** có thể khiến message được loại đúng semantics; nếu consumer ACK trước business commit, công việc nghiệp vụ vẫn có thể mất.
- **Mất đa số vĩnh viễn**, nhiều disk cùng hỏng hoặc sự cố vượt mô hình chịu lỗi có thể gây gián đoạn nghiêm trọng/mất dữ liệu.
- **Mất cả failure domain** nếu mọi members cùng AZ/rack/storage bị ảnh hưởng; replica count cao không thay thế placement độc lập.
- **Lỗi nghiệp vụ** như xử lý thanh toán trùng, invoice sai vẫn xảy ra dù mọi messages được confirmed.
- **DR/backup/site loss** là bài toán riêng; replication trong một cluster không phải bảo đảm phục hồi sau phá hủy toàn cluster.

**Cách diễn đạt chuẩn:** `publisher confirm ACK` cho quorum queue là **bằng chứng broker đã ghi nhận publish ở cấp quorum data safety**, trong các giả định hệ thống được hỗ trợ. Nó **không phải** bằng chứng phục hồi được sau mọi thiên tai hoặc `BUSINESS_COMPLETED`.

## 12. Cấu hình đúng quorum queue trước khi benchmark confirms

Ví dụ một vhost dành cho lab: `/quorum-lab` với queue `orders.critical` và exchange `orders.events`.

```text
RabbitMQ cluster (lab):
  rabbit@a
  rabbit@b
  rabbit@c

Logical queue:
  vhost = /quorum-lab
  name  = orders.critical
  type  = quorum
  durable=true
  exclusive=false
  autoDelete=false
  members: 3 (khởi tạo trên 3 nodes)
  majority: 2/3

Routing:
  orders.events (direct)
  binding "order.created" -> orders.critical
```

**Không chạy các thử nghiệm mất quorum trên cluster production.** Cần ít nhất môi trường test đủ ba RabbitMQ nodes thực sự độc lập để mô phỏng 3-member quorum chịu mất một member. Một quorum queue được khai báo trên **single-node broker** vẫn là quorum queue về type nhưng không có khả năng chịu mất node đó.

### 12.1. Java: tạo exchange và queue

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class DeclareQuorumLab {
    public static void main(String[] args) throws Exception {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost("localhost"); // trỏ một node/endpoint của cluster lab
        cf.setVirtualHost("/quorum-lab");
        cf.setUsername(System.getenv("RABBITMQ_USER"));
        cf.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection conn = cf.newConnection("qq-declaration-lab");
             Channel ch = conn.createChannel()) {
            ch.exchangeDeclare(
                    "orders.events", BuiltinExchangeType.DIRECT, true);

            ch.queueDeclare(
                    "orders.critical",
                    true,  // durable
                    false, // not exclusive
                    false, // not auto-delete
                    Map.of(
                            "x-queue-type", "quorum",
                            "x-quorum-initial-group-size", 3));

            ch.queueBind(
                    "orders.critical", "orders.events", "order.created");
        }
    }
}
```

`x-queue-type=quorum` và initial group size được áp dụng **lúc khai báo queue mới**, không phải một API để đổi loại/membership của queue đã tồn tại. Trên một cluster chưa đủ nodes để host 3 members theo điều kiện phiên bản, declaration có thể không có topology mong muốn; **đọc quorum status** để xác minh members thực tế, đừng suy từ Java arguments đã gửi.

### 12.2. Vì sao không redeclare cùng tên queue với type khác?

Nếu queue `orders.critical` hiện tại là classic, việc gọi `queueDeclare` với cùng tên nhưng `x-queue-type=quorum` có thể gây **PRECONDITION_FAILED/406**, đóng channel. RabbitMQ không tự chuyển hàng triệu messages classic thành quorum vì một client thay arguments. Migration cần:

1. Thiết kế queue mới hoặc migration workflow theo hỗ trợ phiên bản.
2. Provision exchange/bindings, consumers và publisher routing có kiểm soát.
3. Đối soát backlog, confirms và duplicate/idempotency.
4. Có phương án rollback và owner duyệt cutover.

Không dùng `queueDelete` trên production để “dọn lỗi 406” mà chưa xử lý dữ liệu cũ.

### 12.3. Type và replication group size không tự bảo đảm route

Một quorum queue có 3 healthy replicas nhưng **không có binding** với exchange `orders.events` sẽ không nhận `order.created`. `mandatory=true` và topology contract tests là hai thành phần độc lập với Raft replication.

## 13. Java client: publish persistent, đợi confirm và xử lý `basic.return`

Trước tiên dùng cách đơn giản nhất: **mỗi lần chỉ có một publish outstanding** trên một publishing channel. Cách này không có throughput tối ưu, nhưng giúp phân biệt ba outcome `ACK`, `RETURN` và `UNKNOWN` đúng logic.

### 13.1. Code Java 17+ cho bài lab

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ReturnListener;
import java.io.IOException;
import java.time.Instant;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class SingleConfirmedQuorumPublish {
    private static final String EXCHANGE = "orders.events";
    private static final String ROUTING_KEY = "order.created";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("/quorum-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection conn = factory.newConnection("qq-confirm-demo");
             Channel channel = conn.createChannel()) {

            // Bật một lần trên publishing channel.
            channel.confirmSelect();

            publishOne(channel, "evt-42", """
                {"eventId":"evt-42","type":"OrderCreated","orderId":"42"}
                """);
        }
    }

    private static void publishOne(
            Channel channel, String eventId, String payload)
            throws IOException, InterruptedException, TimeoutException {

        // LAB: một publish outstanding trên một channel owner thread.
        AtomicBoolean returned = new AtomicBoolean(false);

        ReturnListener onReturn = (
                replyCode, replyText, exchange, routingKey,
                properties, body) -> {
            returned.set(true);
            System.err.printf(
                    "RETURN eventId=%s replyCode=%d reason=%s%n",
                    eventId, replyCode, replyText);
        };

        channel.addReturnListener(onReturn);
        try {
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(eventId)
                            .deliveryMode(2) // persistent
                            .contentType("application/json")
                            .timestamp(java.util.Date.from(Instant.now()))
                            .build();

            channel.basicPublish(
                    EXCHANGE,
                    ROUTING_KEY,
                    true, // mandatory: return nếu không có queue nào nhận
                    properties,
                    payload.getBytes(StandardCharsets.UTF_8));

            // Chờ broker publisher confirm; với quorum queue,
            // ACK thành công đòi hỏi quorum đã chấp nhận message.
            channel.waitForConfirmsOrDie(10_000);

            if (returned.get()) {
                throw new IOException(
                        "Publisher ACK but message unroutable: " + eventId);
            }
            System.out.println(
                    "BROKER_CONFIRMED eventId=" + eventId);
        } finally {
            channel.removeReturnListener(onReturn);
        }
    }
}
```

**Mã dành cho lab, không phải publisher throughput cao:**

- Queue/exchange/binding phải được provision trước (mục 12); `confirmSelect()` **không tự tạo** queue.
- `waitForConfirmsOrDie(10_000)` đợi tới 10 giây, có thể ném exception nếu NACK hoặc timeout; **timeout không có nghĩa chắc chắn message bị mất**.
- Return callback có thể được gọi trên thread khác; `AtomicBoolean` giúp nhìn thấy `returned=true` khi return đến. RabbitMQ gửi `basic.return` trước publisher confirm cho publish unroutable. Ví dụ chỉ có **một message outstanding**, không áp dụng callback này trực tiếp cho nhiều messages song song.
- Trong `catch` ở tầng gọi, nên ghi `PUBLISH_UNKNOWN` hoặc kết luận tách biệt nếu biết rõ NACK/RETURN; **giữ outbox event** để retry/reconcile, không xóa record ngay khi exception.
- Nếu connection bị đóng trước confirm, channel mới phải được đưa vào confirm mode lại, và publishing sequence numbers được quản lý lại.
- `mandatory=true` chỉ kiểm hoàn toàn unroutable; không thay topology contract test hoặc bằng chứng business completion.

### 13.2. Kết quả quan sát dự kiến

```text
CASE 1: exchange + queue + binding hợp lệ, quorum còn majority
  -> BROKER_CONFIRMED eventId=evt-42

CASE 2: exchange có nhưng binding không match, mandatory=true
  -> RETURN eventId=evt-42 replyCode=312 reason=NO_ROUTE
  -> broker vẫn có thể phát publisher ACK
  -> Ứng dụng coi là UNROUTABLE, không phải success

CASE 3: quá trình leader election/mất quorum
  -> confirm trễ, timeout hoặc exception tùy tình huống
  -> outcome UNKNOWN, không đoán là message chưa tới broker
```

**Không dùng ví dụ trên để đo throughput production**: mỗi publish chờ một lần confirm sẽ chịu ít nhất một lượt latency đường mạng/quorum. Khi số lượng messages cao, cần batch hoặc async confirms.

## 14. Java: asynchronous publisher confirms để giữ throughput

Publisher confirms do broker gửi **bất đồng bộ**. Client có thể publish nhiều messages trong flight rồi nhận `basic.ack`/`basic.nack` cho từng sequence hoặc theo `multiple=true`.

```mermaid
sequenceDiagram
    participant P as Java publisher
    participant Q as Quorum queue
    P->>Q: publish seq=101 event=evt-A
    P->>Q: publish seq=102 event=evt-B
    P->>Q: publish seq=103 event=evt-C
    Q-->>P: basic.ack(tag=102,multiple=true)
    Note over P: Mark 101 và 102 confirmed
    Q-->>P: basic.ack(tag=103,multiple=false)
    Note over P: Mark 103 confirmed
```

### 14.1. Tại sao cần `publishSeqNo → outbox event`?

Một `basic.ack(deliveryTag=102,multiple=true)` **không** xác nhận consumer delivery tag 102. Nó xác nhận **publisher sequence number 102 và tất cả outstanding sequence numbers nhỏ hơn/equal trên publishing channel**. Client cần mapping chính xác:

```text
channel generation=14:
  seq 101 -> outbox event evt-A, publishAttemptId=att-1001
  seq 102 -> outbox event evt-B, publishAttemptId=att-1002
  seq 103 -> outbox event evt-C, publishAttemptId=att-1003
```

Với `multiple=true`, phải xử lý **mọi outstanding entries <= deliveryTag**. Nếu chỉ xóa entry có cùng tag, outbox còn các records đã được confirm; relay sẽ phát lại không cần thiết. Ngược lại, nếu xóa tất cả entries khi chỉ `multiple=false`, có thể mark sai các message chưa confirm.

### 14.2. Mã Java minh họa ACK/NACK tracking

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConfirmCallback;
import java.io.IOException;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

record PendingPublish(
        String eventId, String publishAttemptId, long generation) {}

final class AsyncConfirmTracker {
    private final Channel channel; // publishing do một thread sở hữu
    private final long generation;
    private final ConcurrentNavigableMap<Long, PendingPublish> pending =
            new ConcurrentSkipListMap<>();

    AsyncConfirmTracker(Channel channel, long generation)
            throws IOException {
        this.channel = channel;
        this.generation = generation;
        channel.confirmSelect();

        ConfirmCallback ack = (deliveryTag, multiple) ->
                takeAndDispatch(deliveryTag, multiple, true);
        ConfirmCallback nack = (deliveryTag, multiple) ->
                takeAndDispatch(deliveryTag, multiple, false);
        channel.addConfirmListener(ack, nack);
    }

    long registerBeforePublish(String eventId, String attemptId) {
        // Gọi từ duy nhất publishing owner thread.
        long seq = channel.getNextPublishSeqNo();
        pending.put(seq,
                new PendingPublish(eventId, attemptId, generation));
        return seq;
    }

    void failLocalBeforeConfirmed(long seq) {
        PendingPublish record = pending.remove(seq);
        if (record != null) {
            // Ghi PUBLISH_UNKNOWN hoặc điều tra lỗi cụ thể vào
            // bounded work queue; không nhận định không có publish.
            enqueueResult(record, false, "LOCAL_ERROR_UNKNOWN");
        }
    }

    private void takeAndDispatch(
            long deliveryTag, boolean multiple, boolean acked) {
        if (!multiple) {
            PendingPublish item = pending.remove(deliveryTag);
            if (item != null) {
                enqueueResult(item, acked,
                        acked ? "BROKER_ACK" : "BROKER_NACK");
            }
            return;
        }
        for (var entry : pending.headMap(deliveryTag, true).entrySet()) {
            PendingPublish item = entry.getValue();
            // remove(key, expected): chỉ callback thắng race mới xử lý.
            if (pending.remove(entry.getKey(), item)) {
                enqueueResult(item, acked,
                        acked ? "BROKER_ACK" : "BROKER_NACK");
            }
        }
    }

    private void enqueueResult(
            PendingPublish item, boolean acked, String reason) {
        // Hook ứng dụng: chuyển kết quả sang queue executor BOUNDED,
        // sau đó DB transition theo (eventId,attemptId,generation).
        // KHÔNG thực hiện basicPublish/DB blocking từ callback ở đây.
    }
}
```

**Giới hạn cố ý của snippet:** phần `registerBeforePublish` và `channel.basicPublish` phải được gọi **theo cùng một publishing owner thread**, không được chen ngang bởi publisher khác; `failLocalBeforeConfirmed` chỉ nên dùng để chuyển trạng thái `UNKNOWN`/recovery khi có lỗi và correlation đúng. Mã chưa cài đặt actual `basicPublish`, mandatory returns correlation, channel close reconciliation, semaphore/bytes budget hoặc durable outbox; nó minh họa **mapping của confirm sequence**.

**Điểm tinh vi:** `remove(seq, expected)` chỉ để callback thắng một race xử lý một entry; nó **không** tự bảo đảm event kết quả được lưu bền vững, callback executor có capacity, hay shutdown xử lý hết outstanding entries. Nếu một callback bị bỏ, quá trình phục hồi phải đưa các records chưa xác minh về `PUBLISH_UNKNOWN` để outbox relay xử lý tiếp. Không đem snippet rút gọn này trực tiếp vào hệ thống tài chính mà không có test confirm ranges, channel close và concurrent callbacks.

### 14.3. `basic.return` không có publisher sequence number đơn giản

Khi nhiều publishes outstanding, `basic.return` cung cấp thông tin về **returned message**, không phải một `deliveryTag` confirm theo cùng dạng. Cần correlation bằng **messageId/publishAttemptId**, ví dụ lưu một header `x-app-publish-attempt-id` theo từng attempt, hoặc sử dụng Spring `CorrelationData`. Không được dùng **một `AtomicBoolean returned` toàn channel** cho nhiều messages, vì return của A có thể làm B bị coi là unroutable.

### 14.4. Callback không phải nơi retry publish/blocking I/O

Trong RabbitMQ Java client, confirm callback thường chạy trên **client I/O thread/executor**. Không gọi blocking channel RPC, DB transaction dài hoặc re-publish trực tiếp trong callback vì có nguy cơ deadlock/throttle/giữ đường nhận confirms. Hãy enqueue kết quả vào **bounded work queue**, chuyển state trong outbox repository, rồi publisher worker riêng xử lý những publish attempts cần retry.

### 14.5. In-flight budget để tránh cạn RAM

Mỗi outstanding publish cần metadata correlation, payload/reference và timeout tracking. Nếu leader mất quorum và confirms đứng lại, pending map có thể tăng vô hạn nếu publisher vẫn đẩy message vào socket. Đặt:

```text
maxOutstandingMessages = 2000   (ví dụ lab, không phải RabbitMQ default)
maxOutstandingBytes    = 32 MiB (ví dụ lab)
publishConfirmTimeout  = 10 s   (phụ thuộc RTT/quorum SLO)
```

Khi chạm budget, publisher **ngừng nhận thêm work mới** hoặc giữ trong durable outbox; không tự drop các events đã được commit. Confirm batching và correlation map giúp throughput nhưng không thay capacity planning.

## 15. Spring AMQP: correlated confirms + returns

Spring AMQP `RabbitTemplate` giúp gắn một `CorrelationData` với mỗi publish và cung cấp `CompletableFuture<CorrelationData.Confirm>` để đọc ACK/NACK. Cần cấu hình **correlated publisher confirms** và **returns**, đồng thời bật `mandatory`.

### 15.1. Cấu hình `CachingConnectionFactory`

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumPublishConfig {
    @Bean
    CachingConnectionFactory quorumConnectionFactory() {
        CachingConnectionFactory cf =
                new CachingConnectionFactory("localhost");
        cf.setVirtualHost("/quorum-lab");
        cf.setUsername(System.getenv("RABBITMQ_USER"));
        cf.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        cf.setPublisherConfirmType(
                CachingConnectionFactory.ConfirmType.CORRELATED);
        cf.setPublisherReturns(true);
        return cf;
    }

    @Bean
    RabbitTemplate quorumRabbitTemplate(
            CachingConnectionFactory quorumConnectionFactory) {
        RabbitTemplate template =
                new RabbitTemplate(quorumConnectionFactory);
        template.setMandatory(true);
        return template;
    }
}
```

Trong một Spring Boot project, có thể dùng các **configuration properties** của Spring Boot thay vì tự tạo factory nếu không muốn override auto-configuration. Chỉ cần giữ các điều kiện: confirm type `CORRELATED`, `publisherReturns=true` và `RabbitTemplate.mandatory=true`. Phải kiểm phiên bản Spring AMQP được ứng dụng sử dụng.

### 15.2. Gửi message có stable ID, đọc cả confirm lẫn return

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.UUID;

public final class ConfirmedOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ConfirmedOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(OutboxEvent event) throws Exception {
        MessageProperties props = new MessageProperties();
        props.setMessageId(event.eventId());
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        // Correlation ID cho từng publish attempt (khác event ID ổn định).
        CorrelationData correlation = new CorrelationData(
                event.eventId() + ":" + UUID.randomUUID());

        rabbitTemplate.send(
                "orders.events",
                "order.created",
                new Message(event.payload(), props),
                correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Publisher NACK for " + event.eventId()
                    + " cause=" + confirm.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                    "Unroutable eventId=" + event.eventId()
                    + " reply=" + correlation.getReturned().getReplyText());
        }

        // Được phép chuyển outbox row sang BROKER_CONFIRMED
        // sau khi xác thực đúng attempt/generation trong repository.
    }

    public record OutboxEvent(String eventId, byte[] payload) {}
}
```

Ở đây `event.eventId()` lấy từ **transactional outbox đã lưu trước**, còn `UUID.randomUUID()` chỉ tạo **publish attempt correlation ID**, không thay đổi logical event ID. `CorrelationData.getReturned()` dùng API Spring AMQP 2.3.3+; với versions khác cần đối chiếu API/Javadoc thực tế.

**Hợp đồng xử lý exception:** `get(10, TimeUnit.SECONDS)` timeout hoặc `send()` gặp connection failure có thể để trạng thái `PUBLISH_UNKNOWN`. Không update outbox thành failed-final rồi xóa; giữ event, kiểm retry policy/backoff, và phát lại cùng `eventId` nếu cần. `Confirm.isAck()` không kiểm consumer completion.

### 15.3. Bảo đảm `getReturned()` được nhìn thấy đúng lúc

Khi correlated confirms và returns được cấu hình, Spring AMQP cung cấp cơ chế liên kết returned message với `CorrelationData`; theo tài liệu hiện hành, returned message được thiết lập **trước khi future confirm được hoàn tất**. Điều này giúp code đọc:

```text
confirm.isAck() == true
correlation.getReturned() != null
```

và kết luận **broker ACK nhưng message unroutable**. Nếu quên `setPublisherReturns(true)` hoặc `setMandatory(true)`, `getReturned()` có thể `null` dù routing key không match queue nào; code sẽ báo success sai.

### 15.4. `RabbitAdmin`/topology ownership

`RabbitTemplate.send` không tự chứng minh queue tồn tại và có quorum đủ. Platform/`RabbitAdmin` cần khai báo và kiểm đúng exchange, quorum queue arguments, binding và vhost **trước khi publisher chạy**. Thay đổi từ classic sang quorum phải qua migration; Spring bean `Queue` tạo tên/type mới không thể chuyển đổi queue cũ tại chỗ.

### 15.5. Không đồng nhất `CorrelationData` và business ID

Một domain event ổn định:

```text
eventId = evt-42
publish attempt 1 correlationId = evt-42:att-1
publish attempt 2 correlationId = evt-42:att-2
```

**Business idempotency dùng `eventId` hoặc operation ID**, không dùng correlation ID thay đổi mỗi attempt. Cần record attempt ID/generation để tránh callback muộn cập nhật sai status.

## 16. Transactional outbox: bảo vệ khoảng trống giữa DB commit và quorum confirm

Một hệ thống Order API thường có **hai hành động độc lập**:

1. Ghi `order.status=CREATED` vào PostgreSQL.
2. Publish `OrderCreated` vào RabbitMQ quorum queue để Billing/Inventory xử lý.

Nếu thực hiện:

```text
BEGIN database transaction
INSERT order
COMMIT
basicPublish(OrderCreated)
```

và process chết **sau DB commit nhưng trước publish**, Order đã tồn tại nhưng consumer không bao giờ nhận event. Ngược lại, nếu publish trước DB commit rồi transaction rollback, downstream có thể nhận một event về một Order không tồn tại.

**Transactional outbox** xử lý bằng cách lưu business state và **ý định publish** trong **cùng một DB transaction**, rồi relay riêng dùng publisher confirms.

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as PostgreSQL
    participant R as Outbox relay
    participant MQ as RabbitMQ quorum queue
    API->>DB: BEGIN
    API->>DB: INSERT order + outbox(evt-42)
    API->>DB: COMMIT
    R->>DB: Claim outbox evt-42, generation=17
    DB-->>R: Stable eventId + payload
    R->>MQ: publish(messageId=evt-42)
    MQ->>MQ: Leader + quorum members accept
    MQ-->>R: publisher confirm ACK
    R->>DB: Mark BROKER_CONFIRMED if generation=17
```

### 16.1. Outbox schema minh họa

```sql
CREATE TABLE order_outbox (
    event_id          UUID PRIMARY KEY,
    event_type        VARCHAR(120) NOT NULL,
    aggregate_id      VARCHAR(120) NOT NULL,
    payload_json      JSONB NOT NULL,
    status            VARCHAR(32) NOT NULL DEFAULT 'PENDING',
    publish_attempts  INTEGER NOT NULL DEFAULT 0,
    next_retry_at     TIMESTAMPTZ,
    lease_owner       VARCHAR(100),
    lease_until       TIMESTAMPTZ,
    generation        BIGINT NOT NULL DEFAULT 0,
    confirmed_at      TIMESTAMPTZ,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Lược đồ minh họa PostgreSQL, cần thêm retention, schema migration, indexes, payload size policies và quyền truy cập. Điều quan trọng là **`event_id` được tạo một lần trong transaction nghiệp vụ**, không sinh lại trong mỗi publish attempt.

### 16.2. Outbox state machine

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> PUBLISHING: Lease/claim + generation
    PUBLISHING --> BROKER_CONFIRMED: ACK + no RETURN
    PUBLISHING --> RETRY_READY: Definitive NACK / unroutable (sau sửa)
    PUBLISHING --> PUBLISH_UNKNOWN: Timeout/disconnect
    PUBLISH_UNKNOWN --> BROKER_CONFIRMED: Late valid confirm
    PUBLISH_UNKNOWN --> RETRY_READY: Recovery/replay policy
    RETRY_READY --> PUBLISHING: Backoff, còn budget
    BROKER_CONFIRMED --> [*]
```

`PUBLISH_UNKNOWN` là **trạng thái của publisher**, không phải trạng thái message chắc chắn đã mất. Retry từ đó có thể tạo duplicate, nên **consumer phải idempotent**.

### 16.3. Quorum confirm chưa tạo exactly-once giữa DB và broker

Cửa sổ còn tồn tại:

```text
T0  Relay publish evt-42.
T1  Quorum queue commit evt-42.
T2  Broker phát confirm ACK.
T3  Relay crash trước khi mark outbox CONFIRMED.
T4  Relay mới thấy outbox chưa xác nhận → publish evt-42 lần nữa.
```

**Outbox + quorum publisher confirms** cung cấp một lối đi tốt để **không bỏ sót publish đã cam kết**, nhưng **không ngăn publisher retry đưa cùng event vào broker hai lần**. Consumer phải dùng unique `(consumerGroup,eventId)` hoặc business operation key trong transaction.

### 16.4. Claim generation ngăn callback cũ cập nhật attempt mới

Nếu worker A claim `evt-42,generation=17`, lease hết và worker B claim `generation=18`, callback confirm tới muộn từ A **không được tự sửa state của B** nếu các điều kiện đã thay đổi. Trong DB:

```sql
UPDATE order_outbox
SET status = 'BROKER_CONFIRMED',
    confirmed_at = now(),
    updated_at = now()
WHERE event_id = :event_id
  AND generation = :generation
  AND status IN ('PUBLISHING', 'PUBLISH_UNKNOWN');
```

Kết quả `UPDATE 0 rows` nghĩa callback không còn sở hữu state tương ứng; cần reconciliation/correlation thay vì ghi đè. Một publish đã được confirm ở generation cũ vẫn có thể là bằng chứng broker accepted, nhưng **quy tắc chuyển trạng thái giữa generations** phải do repository đảm nhiệm, không phải callback tùy tiện.

### 16.5. Consumer vẫn cần idempotency

Ví dụ consumer Invoice:

```sql
BEGIN;

INSERT INTO processed_events(consumer_group, event_id)
VALUES ('invoice-service', :event_id)
ON CONFLICT (consumer_group, event_id) DO NOTHING;

-- Chỉ nếu marker được thêm:
--   kiểm invoice business key;
--   INSERT/UPDATE invoice trong CÙNG transaction.

COMMIT;
-- Consumer ACK RabbitMQ delivery sau COMMIT.
```

Nếu invoice effect nằm ở gateway/database khác, cần outbox/inbox/idempotency **theo operation** nữa. **Không dùng quorum replication để thay thế tính lũy đẳng của tác dụng phụ.**

## 17. Độ trễ confirm: chi phí của majority replication

Nếu publisher chờ leader và majority replicas ghi/confirm Raft log, đường xử lý có thêm **network hops, disk I/O, quorum negotiation và khả năng batching** so với gửi vào một queue không sao chép. Không thể lấy con số latency của TCP local rồi giả định đó là thời gian confirm.

### 17.1. Các thành phần độ trễ

```text
publisher → broker TCP
  + exchange routing
  + leader log append/WAL
  + replication tới followers đủ majority
  + disk persistence/fsync/batching theo RabbitMQ
  + Raft commit/confirm generation
  + broker → publisher TCP
```

Đây là sơ đồ **logic ảnh hưởng latency**, không phải phép cộng đơn giản của các bước tuần tự trong code RabbitMQ. Các bước có thể chạy song song/pipelined; thời gian bị ảnh hưởng bởi throughput, queue depth, disk, network RTT, batch sizes, resource alarms và network partition.

### 17.2. Follower chậm có luôn làm confirm chậm?

**Không nhất thiết.** Với 3 members, nếu leader A và follower B đủ majority, C lag có thể **không nằm trong critical path** của confirm cho những messages đó. Nhưng nếu B mất, leader có thể cần C để tạo majority; khi C chậm hoặc unavailable, confirm latency có thể tăng hoặc progress dừng.

Với 5 members, cần leader + **hai** members khác, không cần cả bốn followers. Tối ưu placement/network phải tính **độ trễ tới majority khả dụng**, không chỉ tốc độ replica nhanh nhất.

### 17.3. Confirm throughput và bandwidth

Nếu publisher publish **đồng bộ từng message**:

```text
publish #1 → đợi confirm
publish #2 → đợi confirm
publish #3 → đợi confirm
```

Thông lượng bị giới hạn bởi round-trip/confirm latency, kể cả khi broker có khả năng xử lý nhiều messages song song. Với async confirm:

```text
publish #1, #2, #3, ... #N
wait/correlate batch confirmations
```

Có thể tận dụng batching và pipeline replication, nhưng phải hạn chế **outstanding message count/bytes** và áp backpressure.

### 17.4. Dùng Little’s Law để ước lượng pending

Ở trạng thái tương đối ổn định:

\[
L \approx \lambda \times W
\]

- \(L\): số publish đang chờ confirm trung bình.
- \(\lambda\): tốc độ publish thành công (messages/giây).
- \(W\): confirm latency trung bình (giây).

Ví dụ minh họa nếu \(\lambda=1\,000\) msg/s và \(W=0.1\) s:

```text
Average outstanding ≈ 100 messages.
```

Đừng chỉ cấp semaphore `100` vì p99 latency có thể cao hơn rất nhiều khi failover. Dùng **count/bytes quotas**, quan sát percentiles và áp admission/backpressure, không hứa giữ throughput vô hạn khi quorum mất.

### 17.5. Batch vs async vs individual

| Chiến lược | Ưu điểm | Rủi ro/đánh đổi |
| --- | --- | --- |
| Wait confirm sau **mỗi message** | Dễ code, đơn giản để học | Throughput thấp, mỗi publish chờ round-trip/quorum |
| Publish **theo batch**, chờ batch confirm | Ít round-trips hơn | Khi timeout khó biết chính xác những entries đã confirm |
| **Async confirms**, correlate từng sequence | Tối ưu pipelining/throughput và observability | Phức tạp hơn; phải xử lý `multiple`, NACK, RETURN, disconnect, bounded pending |

Số lượng publishing channels/threads không nên tăng vô hạn: broker và disk/replication có giới hạn. Benchmark với workloads thực, message size, topology, network/AZ placement và failover.

## 18. Flow control: phản ứng khi mất quorum và confirms ùn lại

Một quorum queue có majority khỏe mạnh có thể confirm đều; khi leader mất hoặc disk lag, **confirm latency kéo dài** làm pending map của publisher phình to. Nếu publisher vẫn nhận requests mới vô hạn, ứng dụng có thể hết RAM dù messages chưa được broker xác nhận.

### 18.1. Bounded in-flight + durable outbox

```mermaid
flowchart TD
    I["API/Business transaction"] --> DB["DB outbox durable"]
    DB --> G{"In-flight budget<br/>còn capacity?"}
    G -->|Có| PUB["Publisher channel"]
    PUB --> Q["Quorum queue"]
    Q -->|"ACK"| DONE["Mark confirmed + release permit"]
    Q -->|"NACK / timeout / blocked"| BACK["Pending/unknown + backoff<br/>release/reconcile permit"]
    G -->|Không| HOLD["Giữ outbox backlog<br/>giảm admission"]
    HOLD --> G
```

Số publish in-flight nên bị giới hạn theo cả **count và bytes**, vì hai nghìn messages 1 KiB khác hoàn toàn hai nghìn messages 5 MiB. Với messages lớn, ưu tiên **đưa payload lớn vào object storage**, chỉ gửi reference/checksum qua RabbitMQ khi kiến trúc cho phép.

### 18.2. Broker `connection.blocked`

RabbitMQ có thể block publishing connections khi chạm memory/disk alarm. Đây **không phải** tín hiệu “mở thêm connection để né hạn mức”. Hãy tạm dừng admission, giữ outbox bền vững, tránh tạo futures/threads vô hạn và resume với ramp-up/jitter khi broker unblocked.

**Nếu cùng connection vừa publish vừa consume**, blocked publisher và ACK consumer có thể gây những tình huống khó xử khi chờ lẫn nhau. Cân nhắc tách **publishing connection** khỏi **consuming connection** cho service có cả hai vai trò, cùng shutdown/recovery policy rõ ràng.

### 18.3. Timeout chính là circuit breaker signal, không phải kết luận mất message

Nếu confirm chậm:

- Tăng `PUBLISH_UNKNOWN`/SLO breach counters.
- Tạm dừng/giảm tốc publisher khi số UNKNOWN/in-flight vượt budget.
- Không xóa outbox hoặc tự tạo eventId mới.
- Giữ error reason `leader_election`, `quorum_unavailable`, `return`, `nack`, `connection_blocked` riêng khi có evidence.
- Khi recover, replay with stable ID và consumer dedupe.

### 18.4. Retry storm còn gây áp lực lên replication

Khi outbox relay của nhiều services cùng timeout trong một cluster outage, chúng có thể phát lại cùng lúc ngay khi quorum phục hồi. Dùng **exponential backoff có trần và jitter**, giới hạn aggregate publish rate và ưu tiên workload theo nghiệp vụ. Một quorum queue an toàn dữ liệu không thể hấp thụ vô hạn traffic trong thời gian recovery.

## 19. Consumer manual ACK và sự tồn tại của message sau confirm

Publisher confirms và consumer acknowledgements cần được sử dụng **cùng nhau nhưng không nhầm lẫn**:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Quorum queue
    participant C as Consumer
    participant DB as Business database
    P->>Q: publish persistent(evt-42)
    Q->>Q: quorum replication + commit
    Q-->>P: publisher confirm ACK
    Q-->>C: basic.deliver evt-42
    C->>DB: Transaction + idempotent business effect
    DB-->>C: COMMIT OK
    C->>Q: consumer basic.ack deliveryTag
```

### 19.1. Vì sao vẫn phải dùng manual consumer ACK?

Nếu consumer dùng automatic acknowledgement (broker coi delivery được chấp nhận ngay khi gửi) rồi process chết trước DB commit, message có thể **không được giao lại**, dù nó trước đó đã được publisher confirmed và nhân bản an toàn. Quorum không sửa được lỗi **ACK quá sớm**.

Với manual acknowledgements, unacked deliveries có thể được **redeliver** khi consumer/channel mất. Đổi lại, consumer có thể thấy một message hai lần khi **commit xong nhưng ACK bị mất**. Vì thế:

```text
Business DB transaction + unique(eventId) → COMMIT
Consumer basicAck → có thể bị mất
Redelivery → unique marker phát hiện đã xử lý
```

### 19.2. Quorum delivery limit không phải số lần business thực hiện

Quorum queues có safeguards liên quan tới repeated delivery failures/poison messages. Nhưng **delivery/acquired counters của broker** và `x-death` **không tương đương** số lần handler tạo tác dụng phụ. Ở RabbitMQ 4.3+, semantics `basic.nack`/`basic.reject` đối với delivery-limit khác một số phiên bản trước, nên **không dựa vào một giả định cũ** để thiết kế retry budget.

Ứng dụng cần `maxBusinessAttempts`, deadline, idempotency và DLQ/quarantine owner riêng. **Không dùng `nack(requeue=true)` nóng vô hạn**; không coi publisher confirms là biện pháp xử lý poison consumers.

### 19.3. Quorum publisher confirm khác quorum at-least-once dead-lettering

Đây là hai cơ chế **khác nhau**:

1. **Publisher confirm đầu vào:** producer gửi message đến quorum queue; broker xác nhận khi message được quorum chấp nhận.
2. **At-least-once dead-lettering:** source quorum queue đã dead-letter một message; một **internal dead-letter consumer/republisher** có thể giữ lại message ở source cho tới khi target queue(s) xác nhận nội bộ, nếu cấu hình/phiên bản đáp ứng điều kiện.

Đừng nhận một publisher ACK đầu vào rồi tuyên bố message sau đó chắc chắn đi thành công qua một DLX do source xử lý. Internal dead-lettering có topology, policy, routing và target availability riêng.

### 19.4. Những điều kiện khi dùng at-least-once DLX

Quorum at-least-once dead-lettering có điều kiện như source quorum, strategy `at-least-once`, overflow `reject-publish` và DLX được cấu hình phù hợp theo phiên bản. Khi DLX hoặc target không route/không confirm, nguồn có thể giữ các dead letters ở trạng thái pending, tăng memory/storage pressure; internal retry có thể tạo **duplicates tại target**. Không thay đổi policy sang `at-most-once` tùy tiện vì có thể làm mất pending dead letters chưa được target confirmed.

Đây là **chặng bảo toàn dữ liệu khác** với publisher confirm của producer ban đầu; phải giám sát cả hai nếu yêu cầu end-to-end recovery.

## 20. Kiểm tra leader, followers và replication status

Đừng suy “queue có 3 members” chỉ từ tên cluster hoặc queue argument trong source code. **Phải kiểm trạng thái thực** qua RabbitMQ Management, CLI/HTTP API. Một node đang lên không chứng minh queue member trên node ấy đang theo kịp leader.

### 20.1. RabbitMQ Management UI

Trong Management UI, chọn đúng vhost và queue `orders.critical`:

1. Kiểm **Type** là `quorum`, không phải `classic`.
2. Xem members/leader/online trạng thái (các field hiển thị thay đổi theo version).
3. Kiểm `messages_ready`, `messages_unacknowledged`, consumers, total message count.
4. Quan sát publish ingress, consumer deliver/ack rates và resource alarm.
5. Đối chiếu with application metrics về confirm `ACK`/`NACK`/timeout; queue depth **không thay thế** confirm statistics.
6. Nếu cluster có nhiều nodes/AZ, ghi chú members phân bố ra sao; tránh cả ba members cùng failure domain.
7. Khi queue có target DLX, kiểm target queues separately; publisher ACK đầu vào không cho biết internal DLX transfer sau đó.

Một queue có `messages_ready=0` có thể do đã được consumer ACK, TTL expire, bị drop theo policy, hoặc broker chưa nhận đúng binding; **không suy từ ready=0 rằng publisher confirm đã thành công hay thất bại**.

### 20.2. CLI read-only phục vụ incident

Các lệnh sau chỉ quan sát, không đổi topology:

```bash
# Tổng quan cluster membership/running nodes.
rabbitmq-diagnostics cluster_status

# Cảnh báo node có thể là member quan trọng đối với quorum.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Thành viên/leader/follower trạng thái của đúng queue.
rabbitmq-queues quorum_status --vhost /quorum-lab orders.critical

# Queue types và message counts.
rabbitmqctl list_queues -p /quorum-lab \
  name type messages_ready messages_unacknowledged consumers

# Exchanges và bindings thực tế.
rabbitmqctl list_exchanges -p /quorum-lab name type durable
rabbitmqctl list_bindings -p /quorum-lab \
  source_name destination_name destination_kind routing_key

# Resource alarms.
rabbitmq-diagnostics alarms
```

Các ví dụ dùng cú pháp nối dòng `\` trong POSIX shell; trên Windows PowerShell nhập cả lệnh trên một dòng hoặc dùng backtick phù hợp. Một số output/field flags thay đổi theo RabbitMQ version, nên xem `rabbitmq-queues help`, `rabbitmqctl help` khi cần.

**Không chạy** `rabbitmqctl stop_app`, `rabbitmq-queues delete_member`, `grow`, `shrink`, `rebalance`, `queueDelete`, `purge` trên production chỉ để “test xem confirm dừng không”. Đó là các thao tác có ảnh hưởng hoạt động/dữ liệu; cần kế hoạch bảo trì/chaos lab và phê duyệt.

### 20.3. HTTP Management API

Vhost `/quorum-lab` phải được URL-encode:

```http
GET /api/queues/%2Fquorum-lab/orders.critical
GET /api/exchanges/%2Fquorum-lab/orders.events
GET /api/bindings/%2Fquorum-lab
GET /api/nodes
GET /api/overview
```

Các endpoint Management API có thể trả metadata queue/replica/node và metrics tương ứng với phiên bản. Dùng HTTPS, identity có quyền tối thiểu và không public credential. API metadata không cung cấp **xác nhận end-to-end từng event** như application outbox/correlation logs.

### 20.4. `quorum_status` không thay được publisher confirm tracking

Ngay cả nếu `quorum_status` hiện tất cả members healthy, một publish cụ thể có thể:

- Gửi sai exchange hoặc routing key.
- Bị `basic.return` vì không route tới queue.
- Bị publish timeout trên connection cụ thể.
- Chưa có publisher confirm vì publish đang in-flight.
- Được confirm rồi nhưng consumer đã ACK và queue depth bằng 0.

Muốn chứng minh `eventId=evt-42` được broker accepted, phải có **correlated confirm record của publisher** (và không return) hoặc nguồn tương đương, không chỉ một ảnh chụp trạng thái cluster.

## 21. Metrics và SLO: đo quorum replication qua publisher confirms

RabbitMQ có broker metrics cho queues, nodes và replication, còn ứng dụng nên có **publisher-level metrics** vì RabbitMQ không biết identity của **business outbox event** trong hệ thống của bạn.

### 21.1. Publisher metrics đề xuất

| Metric | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `publish_confirm_ack_total` | Số publish attempts nhận ACK | Theo dõi broker confirmations |
| `publish_confirm_nack_total` | Số publishes NACKed | Cảnh báo lỗi broker/queue |
| `publish_return_total` | Số mandatory returns | Phát hiện unroutable/topology drift |
| `publish_confirm_latency_seconds` | Khoảng thời gian publish → confirm | Quan sát p50/p95/p99 khi follower lag/failover |
| `publish_confirm_timeout_total` | Số attempts quá timeout | UNKNOWN, không đồng nhất broker lost |
| `publish_confirm_inflight` | Số publish attempts còn chờ | Backpressure/in-flight cap |
| `publish_confirm_inflight_bytes` | Tổng bytes đã publish, chưa xác nhận | Bảo vệ RAM/network |
| `outbox_pending_count` | Events chưa được broker confirmed | Độ bền ý định publish |
| `outbox_oldest_pending_seconds` | Tuổi event chưa được confirmed lâu nhất | End-to-end publish SLO |
| `outbox_publish_unknown_count` | Attempts outcome không rõ | Replay/duplicate risk |
| `publisher_connection_blocked_seconds` | Thời gian publisher bị block | Capacity/resource alarms |
| `publisher_channel_recovery_total` | Số lần thay channel/generation | Correlation safety |

Các tên metric ở đây là **đề xuất của ứng dụng**, không phải RabbitMQ có sẵn tất cả cùng tên. Hạn chế labels ở `exchange`, `consumer/workload`, `reason` và queue contract với tập giá trị nhỏ; **không đưa `eventId` vào metric label** để tránh high cardinality.

### 21.2. Broker/cluster metrics đề xuất

| Nhóm | Chỉ số hoặc trạng thái cần quan sát | Vì sao quan trọng |
| --- | --- | --- |
| Quorum availability | Members online, majority available, leader state | Có thể commit writes mới không? |
| Raft replication | Follower lag, log/snapshot/replica health theo metric hỗ trợ | Follower chậm có thể ảnh hưởng majority sau node failure |
| Broker resource | Disk free, memory alarm, file descriptors, socket counts | Alarm chặn/throttle publishing |
| Storage/WAL | Disk IO latency, WAL/segments growth, compaction | Latency/fsync và disk capacity |
| Network | Inter-node RTT, loss, partitions, TCP reconnect | Quorum confirmation/election latency |
| Queue | Ready/unacked, ingress/delivery rates | Backlog và consumer health |
| Internal DLX | Pending dead letters, target unavailable khi được hỗ trợ | Internal replication không tương đương publisher confirm ban đầu |
| Consumers | Ack/reject rates, redeliveries, processing latency | Business completion/lỗi retry |

Đừng bịa tên metric broker cho mọi phiên bản; dùng Management/Prometheus exporter đúng version và bổ sung application instrumentation nếu không có chỉ số per-message.

### 21.3. Một câu chuyện SLO đúng

```text
API accepted + order/outbox DB COMMIT     → "ACCEPTED"
Publisher confirm ACK from quorum queue  → "BROKER_CONFIRMED"
Consumer business effect DB COMMIT       → "BUSINESS_COMPLETED"
```

Nếu có downstream payment gateway, có thể cần `PROVIDER_ACCEPTED`, `CAPTURED`, `SETTLED` riêng. Không gắn cùng một status `SUCCESS` cho cả ba mốc.

### 21.4. Alerts có giá trị

- Confirm p99 tăng mạnh khi node follower lag/leader election.
- `publish_confirm_inflight` sát budget trong nhiều phút.
- `publish_confirm_timeout_total` tăng và outbox pending age quá SLO.
- Mandatory returns > 0 sau deploy topology.
- Một quorum queue critical mất majority/leader unavailable.
- Inter-node partition hoặc member placement tập trung trong một AZ.
- Disk/memory alarm hoặc WAL/disk latency tăng.
- Có broker ACK nhiều nhưng business completion giảm (vấn đề downstream, không phải broker quorum).

**Không tự động force-delete/redeclare queue** theo alert; phản ứng đầu là giảm admission, giữ durable outbox và điều tra root cause.

## 22. Runbook: publisher không nhận confirm từ quorum queue

Khi một ứng dụng báo `waitForConfirmsOrDie` timeout hoặc correlated confirm future quá hạn, **đừng vội gửi trùng cùng event với ID mới**. Dùng trình tự từ application ra broker và quay về.

### Bước 1 — Ghi lại correlation của publish attempt

Tìm `eventId`, outbox row, `publishAttemptId`, channel generation, publisher sequence number, exchange, routing key, vhost, message size, timestamp send, timeout, mandatory return và confirm outcome. Tránh log payload nhạy cảm.

```text
eventId          = evt-order-42
publishAttemptId = pub-019
generation       = 7
publishSeqNo     = 1042
exchange         = orders.events
routingKey       = order.created
vhost            = /quorum-lab
confirmOutcome   = UNKNOWN_TIMEOUT
```

### Bước 2 — Kiểm topology trước khi nghi mất quorum

- Exchange tồn tại và đúng type/vhost?
- Queue `orders.critical` là **quorum**, có binding `order.created`?
- `mandatory=true` và returns có hoạt động không?
- Có một queue sai vẫn match nên `mandatory` không phát hiện thiếu queue bắt buộc?
- Queue type/args có bị đổi sau rollout gây 406 channel error không?

Nếu `basic.return` xuất hiện, sự cố có thể là **routing**, không phải quorum replication.

### Bước 3 — Kiểm queue membership và majority

Chạy read-only:

```bash
rabbitmq-queues quorum_status --vhost /quorum-lab orders.critical
rabbitmq-diagnostics cluster_status
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Từ output, xác định **đúng queue members** và majority cần có. Nếu queue 3 members chỉ có một member online hoặc không liên lạc được với hai members còn lại, queue mất điều kiện commit mới. Một queue 3 members trong cluster 5 nodes **không** cần 3/5 của toàn cluster.

### Bước 4 — Kiểm resource và network

- Disk free, memory/disk alarms và publisher `connection.blocked`?
- Network giữa queue members có partition, RTT tăng hoặc packet loss?
- CPU, scheduler/IO latency, disk writes/fsync bị chậm?
- Có leader election/follower catch-up trong broker logs?
- Có quá nhiều outstanding publishes hoặc payload quá lớn?

Không tăng connection pool hoặc prefetch một cách mù quáng khi disk/network/majority mới là bottleneck.

### Bước 5 — Bảo vệ dữ liệu khi confirm outcome chưa rõ

1. Không đánh dấu outbox `BROKER_CONFIRMED` chỉ vì `basicPublish()` đã trả về.
2. Không đánh dấu outbox `FAILED_FINAL` hay xóa message do confirm timeout.
3. Đặt `PUBLISH_UNKNOWN` và có owner/retry deadline.
4. Giảm/pause publish rate khi vượt in-flight/quota.
5. Khi cluster khỏe lại, **replay cùng eventId** từ outbox (có backoff+jitter).
6. Giữ consumer idempotent vì publish đầu **có thể đã được commit**.
7. Nếu nhiều queues cùng nhận event, xem xét duplicate effects ở những consumer groups đã có dữ liệu.

### Bước 6 — Xác nhận phục hồi

Kiểm lại publisher confirms, returns, outbox oldest pending, quorum status, broker resource alarms, consumer processing và business state. **Queue depth thấp hoặc application hết exceptions không đủ**, vì outbox có thể còn UNKNOWN hoặc consumer chưa hoàn tất nghiệp vụ.

### Bước 7 — Postmortem

Ghi rõ:

- Nguyên nhân: leader failure, minority partition, disk alarm, slow follower, topology mismatch, client callback bug hay in-flight overflow?
- Mốc nào của event đạt được: sent, broker confirmed, business completed?
- Có duplicate publishes/effects không, idempotency có hoạt động không?
- Quorum size/member placement đúng SLA và failure domains không?
- Timeout/in-flight budget/backoff có phù hợp p99 và failover duration không?
- Regression test nào sẽ ngăn tái diễn?

## 23. Runbook: leader failover sau khi publisher đã nhận ACK

Nếu business owner báo “message được xác nhận rồi mất sau khi RabbitMQ node A chết”, phân tích phải phân biệt **message broker mất** với **message đã được ACK/expired/dead-lettered**.

1. Lấy bằng chứng publisher confirm ACK đúng publish attempt và **không có return**.
2. Xác minh publish route tới **queue cần thiết**; `mandatory` không chứng minh đúng mọi binding.
3. Xác minh queue đang là quorum type, members và replica availability tại thời điểm sự cố.
4. Kiểm consumer ACKs, unacked/redelivered counts và business processed markers.
5. Kiểm message TTL, queue overflow, delivery limit, DLX target, purge/delete/config changes.
6. Kiểm Raft leader-election/partition logs, disk corruption, snapshot/compaction health nếu phù hợp.
7. Đối soát event IDs từ transactional outbox và downstream inbox/business DB.
8. Nếu event đã **được consumer xử lý thành công**, không xem ready=0 là data loss.
9. Nếu chưa được xử lý và broker không còn message, lập incident theo **mức độ bảo toàn dữ liệu**; chỉ replay theo quy trình idempotent từ source of truth, không đoán về mất dữ liệu.
10. Không tự phá quorum membership hoặc restore một replica cũ trái runbook vì có thể làm sự cố nặng thêm.

### Hai câu hỏi để đóng incident

**Broker đã đưa ra bảo đảm nào?** Có ACK publisher confirm của đúng event/routing đích, và quorum có còn nằm trong fault model sau đó không?

**Nghiệp vụ đã hoàn tất chưa?** Có unique inbox marker/business effect commit, hay event đang trong outbox/DLQ/UNKNOWN cần xử lý tiếp?

Hai câu hỏi phải được trả lời **bằng chứng độc lập**, không chỉ dựa trên một con số queue messages.

## 24. Ma trận tình huống và kết quả publisher confirm

| Tình huống | Trạng thái replication/routing | Publisher quan sát | Quyết định ứng dụng |
| --- | --- | --- | --- |
| 3 members, A leader + B follower committed | Đạt 2/3 majority | ACK có thể đến | `BROKER_CONFIRMED` |
| 3 members, A+B committed, C lag | Đã đạt majority | ACK **không cần chờ C** | Theo dõi C lag, không xem là failed publish |
| 3 members, C follower bị mất, A+B khỏe | Vẫn 2/3 | Confirms tiếp tục có thể thành công | HA giảm, ưu tiên phục hồi C |
| A leader chết, B+C còn majority | Election rồi tiếp tục | Confirm trễ/NACK/timeout tùy chặng | Bảo toàn outbox, xử lý unknown |
| A leader chết trước quorum commit | Entry chưa safe | Không có ACK tin cậy | Replay same event ID sau recovery |
| A leader chết sau commit trước ACK về client | Entry safe, response mất | Client UNKNOWN | Replay idempotent có thể duplicate |
| 3 members chỉ một member online | Không có majority | Wait/timeout/fail | Pause admission, không hứa thành công |
| Partition A vs B+C | Minority không thể commit | Publish đang qua A có thể timeout | Chuyển connection/leader theo recovery được hỗ trợ |
| Follower disk chậm nhưng không nằm trong majority bắt buộc | Majority khác còn khỏe | ACK vẫn có thể tới | Monitor lag/capacity |
| Disk/IO trên majority chậm | Replication/commit chậm | Confirm latency tăng | Rate-limit, kiểm disk/network |
| Disk/memory alarm | Publishing blocked/throttled | In-flight tăng, timeout | Durable outbox, backpressure |
| Exchange không có matching queue, `mandatory=false` | Không có replication vào queue nào | ACK vẫn có thể tới | Không coi ACK là delivered |
| Exchange không có matching queue, `mandatory=true` | Unroutable | RETURN rồi ACK | Báo `UNROUTABLE`, sửa topology |
| Exchange route tới Billing nhưng thiếu Audit | Billing có thể confirm, Audit không nhận | ACK có thể tới, **không return** | Topology contract test, không tự suy “đủ groups” |
| Exchange route tới hai quorum queues, một queue chưa đạt majority | Chỉ một đích committed | Confirm có thể chậm/unknown | Replay có thể duplicate ở đích đã commit |
| Consumer ACK sớm trước DB commit | Broker có thể xóa message | Publisher trước đó đã ACK | Fix consumer transaction/ACK |
| Consumer DB commit rồi ACK mất | Broker có thể redeliver | Publisher trước đó đã ACK | Consumer dedup theo eventId |
| TTL expire sau khi confirmed | Message rời queue hợp lệ | Publisher đã ACK | Không gọi là replication mất dữ liệu |
| Queue bị purge/delete sau ACK | Dữ liệu bị xóa bởi thao tác operator | Publisher đã ACK | Audit và ownership, không đổ lỗi quorum commit |
| DLX thiếu target sau consumer reject | Internal DLX có thể làm mất dead letter theo strategy | Publish ban đầu ACK | Điều tra DLX strategy/target |
| Publish ACK bị thất lạc nhưng record safe | Message có thể còn và được xử lý | Client UNKNOWN | Same event ID, outbox + idempotency |

### Quy tắc ba trạng thái ở publisher

```text
BROKER_CONFIRMED:
  positive confirm + no mandatory return + expected route contract

PUBLISH_FAILED_TO_ROUTE / DEFINITIVE_NACK:
  return hoặc nack có evidence; sửa nguyên nhân và retry hữu hạn

PUBLISH_UNKNOWN:
  timeout, connection close, ambiguous write
  → giữ outbox; retry stable eventId; chống duplicate ở consumer
```

Đừng gộp `PUBLISH_UNKNOWN` và `DEFINITIVE_NACK`: **nếu outcome chưa rõ thì dữ liệu có thể đã được replicate**, còn NACK là broker đã báo không thể xác nhận publish thành công. Trong cả hai trường hợp, replay phải chịu được duplicate ở các chặng có thể đã nhận.

## 25. Bộ thực hành: quorum publisher confirms và replication

**Môi trường bắt buộc:** cluster RabbitMQ development/test **ba nodes thực sự**, vhost `/quorum-lab`, queue/quorum messages đều là dữ liệu giả, quyền operator được phê duyệt. Các bài cố ý làm leader/follower unavailable, chia network hoặc trả lỗi **chỉ thực hiện trên cluster test cô lập**, tuyệt đối không gây sự cố trên production/shared cluster. Ghi `eventId`, publish attempt, membership, confirm outcome và queue/business result cho từng bài.

### Bài 1 — Kiểm tra quorum membership thật sau declaration

1. Tạo cluster test A/B/C và vhost `/quorum-lab`.
2. Chạy Java `DeclareQuorumLab` của mục 12.
3. Dùng `rabbitmq-queues quorum_status --vhost /quorum-lab orders.critical`.
4. Ghi lại leader, followers và members thực tế.
5. Kiểm `x-queue-type=quorum`, durable và binding `order.created`.
6. Tính quorum cần có.

**PASS:** membership thực tế là 3 members theo môi trường, majority=2, không suy từ tên cluster.

### Bài 2 — Publisher ACK thành công với đủ quorum

1. Dùng Java `SingleConfirmedQuorumPublish` publish event `lab-02`.
2. Gắn `deliveryMode=2`, `mandatory=true`, bật `confirmSelect`.
3. Quan sát `BROKER_CONFIRMED`.
4. Kiểm message có tới queue (đặt consumer tạm dừng trước bài hoặc ghi processed ID).
5. Tách log publisher confirm ACK và consumer business ACK.

**PASS:** broker confirmed trước khi ứng dụng coi publish an toàn; không tuyên bố business completed nếu consumer chưa commit.

### Bài 3 — `basicPublish()` trả về nhưng chưa confirm

1. Tạo một publisher đơn giản chỉ gọi `basicPublish()` rồi return mà **không bật confirm**.
2. So sánh với publisher có `confirmSelect()` và wait.
3. Mô phỏng connection lỗi trước confirm trong cluster lab.
4. Ghi trạng thái `PUBLISH_UNKNOWN`, không tự gọi `BROKER_CONFIRMED`.
5. Xác minh readiness/business status không được nâng lên chỉ dựa vào hàm publish return.

**PASS:** hiểu Java call success không chứng minh majority replication.

### Bài 4 — `mandatory=true` phát hiện không có binding

1. Trên exchange/queue **lab riêng** chưa có binding `test.unknown`, publish một message `lab-04`.
2. Bật confirm mode, `mandatory=true` và return listener.
3. Quan sát `basic.return` rồi publisher confirm ACK theo broker protocol.
4. Kiểm app **không** mark event as delivered.
5. Thêm binding trên lab rồi publish event khác, verify route và ACK.

**PASS:** ACK không bị hiểu thành “đã vào quorum queue” nếu exchange chưa route tới queue nào.

### Bài 5 — `mandatory` không phát hiện thiếu một trong hai queues

1. Tạo `billing.lab` và `audit.lab` quorum queues với fanout/topic exchange.
2. Chỉ bind Billing, **cố ý thiếu Audit**.
3. Publish event `lab-05` với `mandatory=true`.
4. Kiểm publisher ACK mà không có `basic.return` vì Billing nhận.
5. Đối chiếu Audit queue chưa nhận event.
6. Bổ sung binding và chạy topology contract test.

**PASS:** hiểu mandatory kiểm “không queue nào nhận”, không kiểm “mọi group mong muốn đều nhận”.

### Bài 6 — Một follower dừng, majority vẫn đủ

1. Cluster test 3 members A/B/C đều healthy.
2. Xác định leader qua `quorum_status`.
3. Chỉ trong **cluster test cô lập**, tạm làm unavailable **một follower** (không xóa data/disk).
4. Đảm bảo leader và follower khác vẫn liên lạc (2/3).
5. Publish events với confirms, ghi latency/outcome.
6. Phục hồi follower, quan sát bắt kịp replication theo metrics.

**PASS:** có thể tiếp tục nhận publisher confirms khi còn majority; latency/độ dự phòng có thể đổi.

### Bài 7 — Dừng leader, để B/C bầu lại

1. Với cluster test A/B/C, xác định leader hiện tại.
2. Publish chuỗi events `lab-07-*` bằng async confirms, lưu seq map.
3. Ngắt leader test theo chaos harness được cấp phép, không làm mất B/C.
4. Quan sát leader election, confirm ACK/NACK/timeout và channel recovery.
5. Phục hồi leader cũ, kiểm business event IDs, quorum status.
6. Replay những outbox events chưa có kết luận bằng **cùng eventId**.

**PASS:** không giả định mọi in-flight publish đều failed; có xử lý `UNKNOWN` và duplicate.

### Bài 8 — Mất majority

1. Cluster test 3 members, ghi count/leader/quorum status.
2. Trong môi trường test cách ly, cho **hai members không còn tham gia majority**.
3. Publisher tiếp tục gửi **số lượng rất nhỏ** messages giả, dùng confirm timeout hữu hạn.
4. Quan sát không thể đảm bảo ACK cho writes mới thiếu majority, application chuyển `PUBLISH_UNKNOWN` hoặc lỗi theo kết quả.
5. Đảm bảo **không có unbounded in-flight**, outbox lưu bền vững.
6. Phục hồi hai members và xác minh re-election/replication, replay idempotent.

**PASS:** thiếu majority không còn khả năng confirm write an toàn; không thử force reconfigure dữ liệu.

### Bài 9 — ACK tới muộn sau publisher timeout

1. Trên broker test, tạo latency artificial ở network path hoặc confirm consumer của mock để mô phỏng **ứng dụng không nhận phản hồi đúng timeout**.
2. Relay mark `UNKNOWN` sau timeout, giữ outbox row.
3. Nếu ACK tới muộn đúng channel generation, repository có thể reconcile attempt.
4. Nếu đã tạo generation mới, stale callback không được ghi đè.
5. Replay same ID và xác nhận consumer dedup nếu có duplicate.

**PASS:** timeout không tạo false negative “broker chắc chắn chưa commit”.

### Bài 10 — `multiple=true` xác nhận nhiều publish seqs

1. Bật `channel.confirmSelect()` và async listeners.
2. Publish chuỗi `evt-10a`, `evt-10b`, `evt-10c` trên một channel owner thread.
3. Ghi mỗi `getNextPublishSeqNo()` trước publish.
4. Test unit `ACK(seq=2,multiple=true)` bằng mock tracker.
5. Kiểm hai entries đầu resolved, entry thứ ba còn pending.
6. Test `NACK(seq=3,multiple=false)` và generation khác.

**PASS:** không bỏ sót entries hoặc mark nhầm trên channel mới.

### Bài 11 — Publish tới nhiều quorum queues

1. Tạo hai quorum queues `billing.lab` (3 members) và `audit.lab` (3 members) trên test cluster.
2. Bind cùng event tới cả hai.
3. Publish với confirm và ghi event ID.
4. Mô phỏng một queue thiếu majority **chỉ nếu lab có topology đủ độc lập để làm điều đó an toàn**; nếu không dùng mock.
5. Quan sát confirm bị ảnh hưởng khi một queue chưa chấp nhận message.
6. Replay same event ID; kiểm consumer đã nhận lần trước không tạo duplicate effect.

**PASS:** confirm multi-queue không phải atomic distributed commit giữa hai queues.

### Bài 12 — Sự khác biệt giữa publisher confirm và consumer ACK

1. Publish `lab-12` vào quorum queue, nhận publisher ACK.
2. Cho consumer nhận với manual acknowledgement.
3. Ghi business effect vào DB, sau commit **đóng connection trước consumer ACK**.
4. Để broker redeliver event trên consumer mới.
5. Kiểm processed marker/unique business key tránh effect trùng.
6. ACK delivery mới trên correct channel.

**PASS:** publisher ACK vẫn đúng, consumer redelivery vẫn có thể xảy ra.

### Bài 13 — Consumer ACK quá sớm

1. Trên queue lab, consumer gọi ACK **trước khi commit** DB.
2. Mô phỏng crash sau ACK.
3. Quan sát message có thể không được broker redeliver dù publisher đã nhận confirm.
4. Sửa code **commit trước ACK**.
5. Lặp chaos test để chứng minh không mất business effect.

**PASS:** hiểu quorum replication không sửa được sai lầm ACK sớm.

### Bài 14 — Disk/resource alarm và bounded publisher

1. Dùng mock điều khiển `connection.blocked` hoặc test cluster được cấu hình alarm **an toàn** (không làm đầy disk production).
2. Giới hạn 100 in-flight publish attempts và outbox backlog có quota.
3. Khi blocked/confirm chậm, ngừng nhận thêm vào RAM queue, giữ durable outbox.
4. Kiểm timeout được ghi `UNKNOWN`, không drop events.
5. Khi recover, ramp up với backoff/jitter và kiểm queue/broker metrics.

**PASS:** không tăng connections/futures vô hạn để né alarm.

### Bài 15 — Spring AMQP CorrelationData và returns

1. Bật `publisherConfirmType=CORRELATED`, `publisherReturns=true`.
2. `RabbitTemplate.mandatory=true`.
3. Gửi event qua binding hợp lệ, kiểm future `isAck()==true`, returned `null`.
4. Gửi qua routing key không match, kiểm returned metadata và confirm behavior.
5. Gây timeout mock/lab, kiểm outbox chuyển UNKNOWN.
6. Giữ `messageId=eventId` ổn định, chỉ đổi per-attempt `CorrelationData` ID.

**PASS:** không báo success khi unroutable hoặc khi future chưa có kết luận.

### Bài 16 — Outbox relay crash sau broker commit trước DB status update

1. Tạo order + outbox `evt-16` trong một PostgreSQL transaction.
2. Relay publish và nhận publisher confirm ACK.
3. **Cố ý crash relay trước khi update outbox status**.
4. Relay mới claim row sau lease timeout và publish lại cùng ID.
5. Consumer dùng `(consumerGroup,eventId)` marker trong transaction.
6. Xác minh chỉ một business effect, outbox cuối cùng thành `BROKER_CONFIRMED`.

**PASS:** quorum confirms + outbox đảm bảo đường publish phục hồi, nhưng consumer vẫn phải idempotent.

### Bài 17 — TTL/DLX sau publisher ACK

1. Tạo source quorum queue test có TTL/DLX phù hợp.
2. Publish một message persistent, nhận publisher ACK.
3. Cho TTL hết trong điều kiện lab, quan sát message được dead-letter/điều hướng theo policy.
4. Kiểm source ready=0 không phải bằng chứng initial replication thất bại.
5. So sánh at-most-once và at-least-once DLX semantics trên test version khi được hỗ trợ.

**PASS:** publisher confirm ban đầu **khác** việc internal DLX target xác nhận thành công về sau.

### Bài 18 — Kiểm failover theo failure domains

1. Liệt kê các node/AZ/rack/disk hosting queue members trong lab.
2. Tạo mô hình 3 members trải trên 3 failure domains (nếu lab cho phép).
3. So sánh giả định “một node failure” với “một AZ failure”.
4. Đánh giá quorum còn sống nếu các members cùng AZ bị mất.
5. Ghi lại placement checklist và cơ chế quản lý membership thực tế.
6. Không chạy chaos phá network AZ production.

**PASS:** hiểu 3 replicas trong một failure domain **không** tương đương 3 độc lập.

### Bảng nghiệm thu cuối lab

| Nhóm | Bằng chứng đạt |
| --- | --- |
| Quorum arithmetic | Phân biệt 2/3, 3/5, queue members vs cluster nodes |
| Publish ACK | Chỉ sau quorum accepted; không đợi mọi followers |
| Routing | Mandatory returns và binding contract đều được kiểm |
| Leader failure | Trước/sau commit được xử lý đúng với UNKNOWN |
| Minority partition | Không có false positive “quorum confirmed” |
| Async mapping | ACK/NACK/multiple đúng seq/generation |
| Java/Spring | Confirm/return/timeout phân biệt đúng |
| Outbox | Stable IDs, retry duplicate-safe |
| Consumer | Commit business trước manual ACK |
| TTL/DLX | Không nhầm publisher confirm với dead-letter confirm |
| Backpressure | In-flight/bytes bounded, circuit/retry budgets |
| Operations | Không có destructive production commands |

## 26. Case study: “Publisher timeout nên chúng tôi gửi lại” và hệ quả duplicate

Một hệ thống Order Processing có ba RabbitMQ nodes A/B/C, queue `orders.critical` kiểu quorum với ba members, route từ `orders.events` theo key `order.created`. Publisher Order API đã bật `confirmSelect`, nhưng **nếu quá 3 giây không thấy ACK** thì tạo một `eventId` mới và publish lại. Consumer Inventory chỉ chống trùng bằng `eventId`, không có unique reservation operation key.

### 26.1. Timeline sự cố minh họa

```text
10:00:00.000  Order DB commit order-42 + outbox event evt-A.
10:00:00.010  Publisher gửi evt-A qua orders.events.
10:00:00.020  Leader A nhận, replicate cho B và C.
10:00:00.050  A+B đạt 2/3; message evt-A được committed.
10:00:00.060  A chết trước khi publisher nhận confirm ACK.
10:00:03.010  Publisher timeout 3 s → kết luận sai "evt-A đã mất".
10:00:03.015  Publisher tạo eventId=evt-B cho cùng OrderCreated.
10:00:03.030  B/C đã bầu leader mới, evt-B được committed.
10:00:04.000  Inventory xử lý evt-A, tạo reservation RES-1.
10:00:04.100  Inventory xử lý evt-B, tưởng là event khác, tạo RES-2.
10:01:00.000  Order API thấy queue healthy, nhưng tồn kho đã bị giữ hai lần.
```

Timeline là **mô phỏng**, không phải cam kết thời gian election/confirm trong RabbitMQ. Sự kiện quan trọng là **evt-A đã được quorum commit** nhưng publisher **không nhìn thấy confirm**, dẫn tới lần publish lại không bảo toàn logical identity.

### 26.2. Phân tích theo từng lớp

| Lớp | Cái gì thực sự xảy ra? | Kết luận đúng |
| --- | --- | --- |
| Publisher | Không thấy confirm sau 3 giây | `PUBLISH_UNKNOWN`, không phải confirmed lost |
| Broker quorum | A+B đã commit evt-A | Raft quorum giữ dữ liệu qua leader failover theo fault model |
| Recovery | B/C có majority và bầu leader | Tiếp tục xử lý committed entries |
| Publisher retry | Tạo evt-B cho cùng logical event | Sai identity; có thể tạo duplicate business request |
| Inventory consumer | Dedupe theo eventId, evt-A khác evt-B | Không chặn được hai lần reservation |
| Business invariants | Không có unique `(orderId, RESERVE, reservationRequestId)` | Có thể tạo hai reservations |

**Đừng quy kết sự cố thành “quorum queue gửi trùng message”.** RabbitMQ đã tiếp nhận **hai publishes** với hai event IDs khác nhau theo ý publisher. Quorum replication không có nghĩa broker tự nhận biết chúng đại diện cho **cùng một yêu cầu giữ tồn kho**.

### 26.3. Thiết kế đúng

```mermaid
flowchart TB
    API["CreateOrder(order-42)"] --> T["DB transaction<br/>order + outbox(evt-42)"]
    T --> RELAY["Outbox relay"]
    RELAY -->|"publish(evt-42)"| Q["orders.critical<br/>3-member quorum"]
    Q --> MAJ["Majority commit"]
    MAJ -. "Confirm ACK bị mất" .-> RELAY
    RELAY -->|"UNKNOWN -> retry SAME evt-42"| Q
    Q --> CON["Inventory consumer"]
    CON --> DEDUP["Unique consumerGroup+evt-42"]
    DEDUP --> OP["Unique reservation business key"]
    OP --> ONCE["Only one reservation effect"]
```

**Cách sửa:**

1. **Outbox tạo event ID một lần trong transaction**: `evt-42` không đổi qua leader failover hay publisher retry.
2. Confirm timeout chuyển `PUBLISH_UNKNOWN` và giữ outbox record, không đổi ID.
3. Khi broker phục hồi, relay phát lại **cùng messageId/eventId**.
4. Inventory consumer dùng **event dedup unique key** trong cùng transaction với business effect.
5. Thêm **reservation operation ID** và business uniqueness để phòng hai logical events khác ID cùng giữ hàng.
6. Xem `mandatory`/returns và topology contract để đảm bảo confirm không đến từ một route sai.
7. Giới hạn concurrent publishes và retry rate; tránh tạo storm sau election.
8. Giám sát `confirm_latency`, `PUBLISH_UNKNOWN`, outbox age và number of duplicated business requests.

### 26.4. Kiểm chứng sau sửa

| Injection | Kỳ vọng |
| --- | --- |
| Leader chết sau quorum commit trước confirm delivery | Outbox UNKNOWN, retry same ID, một reservation |
| Leader chết trước quorum commit | Relay replay same ID, cuối cùng một reservation |
| Confirm tới muộn từ channel cũ | Stale generation không ghi đè state hiện tại |
| Một follower lag, hai members còn majority | Confirm vẫn có thể thành công |
| Thiếu binding, `mandatory=true` | Return → không mark delivered |
| Hai queues route cùng event, một target chậm | Không hiểu timeout là rollback mọi queues |
| Consumer DB commit rồi ACK lost | Redelivery được dedup, effect không lặp |
| DLQ replay sau failover | Stable eventId và reservation key bảo vệ nghiệp vụ |

### 26.5. Bài học rút ra

**Quorum confirms và idempotency giải quyết hai bài toán bổ sung.** Quorum confirm cho publisher biết broker đã nhận message **an toàn trong consensus group**; idempotency bảo vệ doanh nghiệp khi producer hoặc broker **gửi/nhận lại** cùng logical event. Không có confirmed response thì **trạng thái không chắc chắn**, không phải quyền tạo một thao tác nghiệp vụ mới.

## 27. Câu hỏi ôn tập và bài tập suy luận

1. Một `basicPublish` trả về không exception có chứng minh leader đã commit message vào quorum queue không?
2. Tại sao publisher confirm quan trọng hơn chỉ gắn `deliveryMode=2` và `durable=true`?
3. Với quorum queue 3 members, cần mấy members để tạo majority?
4. Với 5 members, cần mấy? Chịu mất tối đa mấy members khi phần còn lại liên lạc?
5. Cluster có 7 nodes, queue chỉ có 3 members. Quorum của queue là bao nhiêu?
6. Leader A và follower B đã xác nhận entry, C lag. Publisher có thể được ACK không?
7. Khi chỉ còn một member online của queue ba members, nó có thể tự commit write mới an toàn không?
8. Nếu leader chết trước khi message được majority commit, thông điệp có chắc chắn tồn tại trên leader mới không?
9. Nếu leader chết **sau** quorum commit nhưng trước publisher nhận ACK, publisher nhìn thấy trạng thái gì?
10. Vì sao `PUBLISH_UNKNOWN` cần retry với **cùng eventId**?
11. `basic.nack` publisher trong confirm mode khác `basic.nack(requeue=true)` của consumer ở đâu?
12. `basic.return` giải quyết vấn đề gì? Vì sao `basic.ack` vẫn có thể xuất hiện sau `basic.return`?
13. `mandatory=true` có chứng minh một message đã tới **mọi** queues nghiệp vụ mong muốn không?
14. Một exchange route tới một quorum queue 3 members và một quorum queue 5 members. Có một Raft majority 5/8 chung cho hai queues không?
15. Nếu target Billing đã commit nhưng Audit chưa confirm, publisher timeout rồi replay. Billing có cần idempotency không?
16. `deliveryTag` publisher confirm thuộc phạm vi nào? Nó có là ID nghiệp vụ không?
17. `multiple=true` với tag 102 có ý nghĩa gì nếu outstanding seqs 100, 101, 102, 103?
18. Khi publisher channel được tạo mới sau reconnect, có thể reuse sequence IDs của channel cũ để correlate không?
19. Tại sao không re-publish trực tiếp trong Java confirm callback thread?
20. Vì sao không dùng một `AtomicBoolean returned` chung cho nhiều outstanding publishes?
21. `getReturned()` của Spring AMQP cần cấu hình những gì để đáng tin?
22. `RabbitTemplate` future ACK + returned non-null có được coi publish success không?
23. Quorum queue có thể confirm sau khi **đa số**, hay nhất thiết tất cả replicas phải ghi?
24. Vì sao một follower lag có thể ít ảnh hưởng confirm khi một follower khác vẫn khỏe?
25. Điều gì xảy ra khi minority partition cố nhận publish writes?
26. Quorum member count và cluster node count khác nhau thế nào?
27. Thêm một RabbitMQ node mới vào cluster có tự tăng số members cho mọi quorum queues không?
28. Vì sao 4 members không tăng số lỗi chịu được so với 3?
29. Tại sao publisher confirm latency phụ thuộc network RTT, disk và replication?
30. Little’s Law giúp ước lượng số outstanding confirms ra sao?
31. Nếu `publish_confirm_inflight` tăng mãi khi mất majority, publisher nên phản ứng thế nào?
32. `connection.blocked` có nên khắc phục bằng mở thêm connections không?
33. Outbox transaction và broker confirm bảo vệ hai failure windows nào?
34. Outbox relay crash **sau ACK** nhưng **trước DB status update** có thể tạo duplicate không?
35. Consumer manual ACK nên gửi trước hay sau business transaction commit?
36. Publisher ACK có chứng minh consumer đã ACK và business completed không?
37. Quorum publisher confirm khác at-least-once dead-lettering của quorum queue ở đâu?
38. Message đã publisher-confirmed nhưng source ready=0: nêu ít nhất ba nguyên nhân không phải mất dữ liệu quorum.
39. Khi leader election xảy ra, một publish không có confirm nên được coi là chắc chắn failed, hay unknown?
40. Trong postmortem, cần những dữ liệu nào để phân biệt broker loss, route mismatch, consumer ACK và business duplicate?

### Gợi ý trả lời trọng tâm

1. **Không**, chỉ có xác nhận ở client path.
2. Confirms mới là bằng chứng broker đã xử lý/persist theo queue semantics.
3. **2/3**.
4. **3/5**, chịu tối đa hai member failures khi còn kết nối.
5. **2/3**, không phải 4/7.
6. **Có thể**, vì majority.
7. **Không**, thiếu majority.
8. **Không**, uncommitted entry có thể bị loại khi log reconciliation.
9. **UNKNOWN**, message vẫn có thể safe.
10. Để consumer nhận diện replay/duplicate đúng logical event.
11. Publisher phản hồi publish; consumer phản hồi delivery/requeue.
12. Trả unroutable mandatory message; broker vẫn ACK vì đã xử lý publish.
13. Không, chỉ kiểm hoàn toàn không queue nào match.
14. Không, mỗi queue có quorum group riêng.
15. Có, vì replay có thể tạo duplicate ở Billing.
16. Publishing channel sequence, không phải business ID.
17. Xác nhận các outstanding `<=102`; 103 vẫn pending.
18. Không, phải correlation theo channel generation mới.
19. Tránh block I/O callback/deadlock.
20. Return correlation phải per-message/attempt.
21. Confirm CORRELATED, publisher returns, mandatory.
22. Không, **UNROUTABLE**.
23. Majority đủ.
24. Leader + follower khỏe đủ quorum.
25. Không commit writes mới an toàn; client có thể timeout/fail.
26. Majority tính theo queue members.
27. Không; cần membership management.
28. Quorum 3/4 nên chỉ chịu 1 failure.
29. Commit cần leader, replication và disk/network.
30. Outstanding ≈ throughput × average confirm latency.
31. Bounded pending, pause admission, durable outbox/recovery.
32. Không; broker resource alarm không được né bằng mở connections.
33. DB commit trước publish; broker outcome trước DB mark confirmed.
34. Có, vì relay replay.
35. **Sau** commit/durable handoff.
36. Không.
37. Một cái là inbound publisher → queue; cái còn lại là source DLX → target queue(s).
38. Consumer ACK, TTL expire, DLX/drop theo policy, purge/delete.
39. Unknown nếu không có kết luận chắc chắn.
40. Event ID, attempt ID, confirms/returns, quorum status, routing, policy, consumer ACK và business DB.

## 28. Checklist triển khai production

| Câu hỏi | Tiêu chí nghiệm thu |
| --- | --- |
| Queue type đã được xác nhận là quorum? | `x-queue-type=quorum`, kiểm thực trên broker |
| Quorum queue được khai báo durable/non-exclusive đúng không? | Có, phù hợp loại queue |
| Có kiểm **group size/members thực tế** thay vì đếm cluster nodes? | Có, leader/followers được quan sát |
| Group size 3/5 đáp ứng failure tolerance? | Có bài tính majority và test failover |
| Members trải trên failure domains độc lập? | Có node/AZ/storage placement review |
| Có biết thêm cluster node không tự tăng queue members? | Có membership ownership/quy trình |
| Publisher bật `confirmSelect` trên mọi publishing channel? | Có, tự bật lại sau channel recovery |
| Spring AMQP dùng `CORRELATED` confirms đúng? | Có, publisher confirm future/callback |
| Message durable/persistent theo hợp đồng? | Có, cân nhắc DLX/queue type khác |
| Publisher có `mandatory=true` và xử lý returns? | Có, không mark success khi unroutable |
| Binding/topology contract được test tự động? | Có, phát hiện thiếu consumer group/queue |
| Có phân biệt ACK, NACK, RETURN, UNKNOWN? | Có outcome model rõ và state transitions |
| `BROKER_CONFIRMED` chỉ ghi khi positive confirm đúng attempt? | Có correlation + generation |
| Timeout không bị coi là chắc chắn không commit? | Có `PUBLISH_UNKNOWN` state |
| Cùng logical event có stable eventId/messageId qua retries? | Có transactional outbox |
| Outbox event được tạo trong business DB transaction? | Có, không có DB-commit-before-publish gap |
| Callback cũ không ghi đè worker mới? | Có generation/fencing và unique attempt ID |
| Java async confirms xử lý `multiple=true` đúng? | Có unit tests cho ACK/NACK ranges |
| Return callback được correlate đúng per-message? | Có, không dùng global bool khi nhiều in-flight |
| Không publish/DB block trong client I/O callbacks? | Có bounded executor/worker chuyển giao |
| Có giới hạn in-flight count và bytes? | Có, test khi quorum mất/latency tăng |
| Có confirm timeout, retry budget và backoff+jitter? | Có, phù hợp SLO/failover |
| Có backpressure khi `connection.blocked` hoặc resource alarm? | Có, không mở connections vô hạn |
| Có giám sát confirm p50/p95/p99 và NACK/RETURN/UNKNOWN? | Có ứng dụng metrics và alerts |
| Có giám sát quorum members/leader/majority? | Có Management/CLI/API metrics |
| Có kiểm disk/WAL/fsync/network RTT/AZ placement? | Có dashboard capacity |
| Có lab kiểm một follower failure? | Có, majority còn 2/3, publishes vẫn confirm nếu điều kiện đủ |
| Có lab kiểm leader election? | Có, xử lý in-flight unknown và duplicate |
| Có lab mất majority? | Có, chỉ trong test, không force-reconfigure |
| Có hiểu confirm không đợi tất cả replicas? | Có bài kiểm follower lag |
| Có hiểu publisher confirms chờ acceptance của mọi queue đích? | Có, nhưng không giả định distributed atomic commit |
| Có phân biệt publisher confirm và consumer ACK? | Có, các trạng thái riêng |
| Consumer dùng manual ACK sau business commit? | Có DB transaction + idempotency marker |
| Consumer chịu duplicate sau outbox relay crash? | Có unique event/business operation key |
| DLX/retry/TTL/delivery-limit được phân tích sau publisher ACK? | Có, không nhầm initial confirm với retention |
| Có kiểm tính đúng khi DLQ re-drive lâu sau confirm? | Có retention và business invariants |
| Có runbook publish stuck/leader failover/missing binding? | Có operator ownership và escalation |
| Có backup/DR strategy ngoài queue replication? | Có, không coi quorum là backup toàn cluster |
| Có bảo mật vhost/TLS/cert/RBAC và không log body nhạy cảm? | Có quyền tối thiểu, audit cluster operations |
| Có regression test “confirm ACK mất rồi producer retry”? | Có, vẫn một business effect |
| SLO có tách `ACCEPTED`, `BROKER_CONFIRMED`, `BUSINESS_COMPLETED`? | Có API/business monitoring đúng semantics |

### Checklist code review cho publisher

Trước khi approve thay đổi quan trọng, reviewer nên hỏi:

1. Đường **producer → exchange → queues** có được kiểm bằng binding test không?
2. Lúc nào hệ thống đánh dấu **broker confirmed** — `basicPublish` return hay confirm ACK?
3. Nếu **confirm timeout sau quorum commit**, message có được retry **với cùng event ID** không?
4. Nếu source exchange route tới **nhiều queues**, tiêu chí thành công theo publisher confirm và tiêu chí business completion đã phân biệt chưa?
5. Nếu leader failover, pending correlation có bị gắn nhầm sang **channel generation mới** không?
6. Nếu quorum mất trong 5 phút, pending map/threads/bytes có bị giới hạn không?
7. Nếu **ACK publisher bị mất** nhưng consumer đã xử lý, business unique constraint có ngăn double side effect không?
8. Có kiểm `mandatory` returns **và** topology contract để không báo success sai route không?
9. Có dashboard/alert cho `PUBLISH_UNKNOWN` và outbox oldest age không?
10. Chaos tests trên **cluster riêng** đã chứng minh hồi phục mà không xóa dữ liệu chưa xử lý chưa?

Không trả lời được một trong các câu hỏi trên nghĩa ứng dụng chưa có bằng chứng end-to-end data safety đủ để triển khai workload quan trọng.

## 29. Tổng kết

**Publisher confirms là giao diện ứng dụng nhìn thấy cho sự an toàn dữ liệu ở tầng RabbitMQ.** Với quorum queue, một publish chỉ được confirm thành công khi message đã được **majority (quorum) các queue members** chấp nhận/xác nhận theo cơ chế đồng thuận. Queue 3 members cần **2/3**, queue 5 members cần **3/5**; không phải tất cả followers đều bắt kịp, cũng không phải đếm toàn bộ nodes của cluster.

Khi leader mất **trước** quorum commit, entry có thể không được bảo toàn. Khi leader mất **sau** commit nhưng publisher ACK bị thất lạc, dữ liệu có thể vẫn an toàn mà client nhìn thấy **`PUBLISH_UNKNOWN`**. Vì thế không thể dùng timeout để chứng minh message mất; cần **transactional outbox, stable event ID và idempotent consumer**. Nếu mất đa số, quorum queue ưu tiên **không xác nhận writes chưa an toàn**, chấp nhận giảm availability để giữ safety theo fault model.

Để triển khai đúng, publisher cần `confirmSelect` hoặc Spring correlated confirms, xử lý **ACK/NACK/RETURN/UNKNOWN**, `mandatory=true` và topology verification, correlation theo channel generation, bounded in-flight và backpressure. **Consumer ACK, DB commit, dead-letter transfer và business completion là những ranh giới khác** — không thể thay thế nhau bằng một publisher ACK.

**Bằng chứng hệ thống vận hành đúng** là kết hợp: queue majority khỏe mạnh; publisher confirm được liên kết chính xác với outbox event; không mất ý định publish khi crash; mọi replay được consumer xử lý lũy đẳng; và business state hoàn tất hoặc có error/reconciliation case bền vững. Quorum replication bảo vệ broker trước một số lỗi node, nhưng không tự sửa routing sai, ACK sớm, side effect trùng hay thiếu backup/DR.

### Tài liệu tham khảo

- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft-based replication, majority, confirm semantics, group size, durability, membership, dead-lettering.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): thời điểm confirm theo queue type, mandatory return, multiple flags, consumer ACK độc lập.
- [RabbitMQ – Publishers](https://www.rabbitmq.com/docs/publishers): publisher data safety, confirm strategies, backpressure và client responsibilities.
- [RabbitMQ – Reliable Publishing with Publisher Confirms (Java Tutorial 7)](https://www.rabbitmq.com/tutorials/tutorial-seven-java): sync/batch/async confirms, sequence map và callback pitfalls.
- [RabbitMQ – Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): Raft leader election, minority/majority behavior, diagnostics.
- [RabbitMQ – How Are the Messages Stored? Not in Memory!](https://www.rabbitmq.com/blog/2025/01/17/how-are-the-messages-stored): quorum message persistence và fsync theo majority.
- [RabbitMQ – Reliability Guide](https://www.rabbitmq.com/docs/reliability): recovery, lost confirms, client responsibilities.
- [RabbitMQ – Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): resource alarms và connection blocking.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): durability, queue types, message lifecycle.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing và những giới hạn internal republish.
- [RabbitMQ – Monitoring](https://www.rabbitmq.com/docs/monitoring): broker/queue/node monitoring and health.
- [RabbitMQ – `rabbitmq-queues` Manual](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status` và quorum membership operations.
- [RabbitMQ Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channel confirm APIs, connections, consumer acknowledgements.
- [Spring AMQP – RabbitTemplate and Publisher Confirms](https://docs.spring.io/spring-amqp/reference/amqp/template.html): correlated publisher confirms, returns, correlation futures.
- [Spring AMQP – CorrelationData Javadoc](https://docs.spring.io/spring-amqp/docs/4.0.0-M1/api/org/springframework/amqp/rabbit/connection/CorrelationData.html): `getFuture()`, `getReturned()` và confirm correlation.
- [PostgreSQL – INSERT/ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): transaction-safe dedup marker cho consumer.
