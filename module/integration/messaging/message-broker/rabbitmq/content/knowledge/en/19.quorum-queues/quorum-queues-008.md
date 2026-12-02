# Mất đa số và khác biệt giữa còn dữ liệu với còn khả năng phục vụ

> **Chương:** Quorum queue  
> **Bài học:** Mất đa số và khác biệt giữa còn dữ liệu với còn khả năng phục vụ  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, hiểu exchange, queue, binding, routing và cơ chế gửi nhận qua Java hoặc Spring AMQP; thực hành publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Câu hỏi xuất phát: dữ liệu vẫn ở đó, tại sao queue không nhận và phát message?

Một cụm RabbitMQ có ba node `rabbit@qq1`, `rabbit@qq2` và `rabbit@qq3`. Quorum queue `lab.quorum.008.orders.q` có một **Raft member** trên mỗi node. Người vận hành gặp sự cố: hai node bị ngắt điện, node `qq1` vẫn bật và thư mục dữ liệu RabbitMQ trên đĩa vẫn tồn tại. Tuy nhiên publisher không nhận được confirm như bình thường, consumer không lấy được message mới, và một số lệnh truy vấn queue không phản hồi hoặc báo unavailable.

**Lỗi suy luận thường gặp:** “Còn một bản sao của queue trên đĩa nghĩa là vẫn có thể phục vụ mọi message.” Với quorum queue, đây là **hai thuộc tính khác nhau**:

- **Dữ liệu còn tồn tại (data existence/persistence):** một hoặc nhiều member còn file Raft log, snapshot hoặc các phần trạng thái queue trên disk.
- **Dữ liệu an toàn và queue còn phục vụ được (data safety/availability):** hệ thống có thể xác lập **một leader hợp lệ được đa số replica đồng ý**, tiếp tục các thao tác cần consensus và trả xác nhận đáng tin cậy.

Một bản sao có thể chứa dữ liệu nhưng **không đủ thẩm quyền** để tiếp tục xử lý. Đó là chủ đích thiết kế: thay vì cho hai phía phân vùng mạng cùng tiếp nhận writes trái ngược, quorum queue ưu tiên **tính nhất quán và an toàn dữ liệu** khi phải chọn giữa tiếp tục phục vụ và từ chối xử lý.

### 1.1 Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Raft group/member, leader, follower, quorum, committed log** và thư mục dữ liệu replica.
2. Tính đa số cho nhóm 1, 2, 3, 5, 7 thành viên; hiểu vì sao nhóm lẻ 3 hoặc 5 thường hợp lý.
3. Giải thích **quorum tính theo membership của từng queue**, không theo tổng số node đang online trong cluster.
4. Đọc ba kịch bản: mất một follower, mất leader nhưng vẫn còn đa số, và mất đa số.
5. Giải thích vì sao một member thiểu số còn dữ liệu **không được tự elect làm leader và tiếp tục serve**.
6. Phân biệt tính an toàn của message đã **publisher-confirmed** với message publish timeout/NACK/chưa confirm.
7. Phân biệt Ready, Unacked, disk persistence, leader election và consumer redelivery khi cluster phân vùng.
8. Dùng Management UI, `rabbitmqctl`, `rabbitmq-diagnostics`, `rabbitmq-queues quorum_status` để xác định trạng thái **theo từng queue**.
9. Thiết kế lab ba node an toàn để quan sát gián đoạn một member và mất quorum, không làm thao tác phá dữ liệu production.
10. Thực hiện runbook khôi phục đúng thứ tự: bảo vệ dữ liệu, xác minh quorum, phục hồi member/network, rồi đối soát publish/consume/outbox.
11. Xây dựng ứng dụng Java hoặc Spring AMQP chịu lỗi: publisher confirm, consumer manual ACK, retry với stable event ID và consumer idempotency.
12. Giải thích giới hạn của backup, force recovery, partition handling và tại sao **còn file không đồng nghĩa có thể tự merge dữ liệu**.

**Tiêu chí nghiệm thu:** Với queue ba member, khi mất **một** member, queue còn cơ hội hoạt động nhờ hai member và leader election nếu cần; khi chỉ còn **một** member, queue không thể thực hiện bình thường các thao tác cần quorum **dù file trên đĩa còn**. Khi member quay lại và đa số được khôi phục, queue có thể tiếp tục mà không cần xóa/redeclare. Người học biết không coi một publish timeout là bằng chứng message chắc chắn chưa tồn tại và không ACK message chưa commit nghiệp vụ.

## 2. Raft group của một quorum queue

Một **quorum queue** là một queue được triển khai bằng một nhóm replica sử dụng thuật toán **Raft consensus**. Có một member làm **leader**, những member còn lại là **followers**. Leader xử lý/điều phối thay đổi trạng thái của queue, sao chép log sang followers và chỉ xác nhận những thao tác cần quorum theo những cam kết của Raft.

```mermaid
flowchart LR
    P["Publisher\nbasic.publish"] --> L["Leader member\nrabbit@qq1"]
    L <-->|"Raft replication"| F2["Follower member\nrabbit@qq2"]
    L <-->|"Raft replication"| F3["Follower member\nrabbit@qq3"]
    L --> C["Consumer\nDelivery + ACK"]
    F2 -.-> V["Committed operation\nquorum acknowledgement"]
    L -.-> V
```

**Phân biệt các khái niệm:**

| Khái niệm | Ý nghĩa | Điều không nên suy |
|---|---|---|
| **RabbitMQ node** | Một tiến trình Erlang/RabbitMQ trong cluster. | Mỗi queue đều có replica trên node này. |
| **Quorum queue** | Queue có **tập thành viên Raft riêng**. | Tất cả queue trong cluster chia sẻ cùng một quorum. |
| **Member / replica** | Một thành viên Raft của queue, gắn với một RabbitMQ node. | Một file trên đĩa có thể một mình làm leader. |
| **Leader** | Member hiện được Raft bầu để điều phối queue. | Leader luôn là node cố định hoặc bất kỳ follower nào cũng có thể tự promote. |
| **Follower** | Member theo dõi leader, nhận log/commit state. | Có thể tự serve quorum queue deliveries độc lập lúc leader mất. |
| **Quorum / majority** | Hơn nửa **số voting members trong cấu hình của queue**. | Hơn nửa tổng số node của cluster theo `cluster_status`. |
| **Raft log** | Chuỗi operations/state changes được replicated. | Có entry trên disk là entry đã được commit. |
| **Commit index / committed prefix** | Phần log đã đạt điều kiện consensus theo Raft. | Một follower chậm chắc chắn đã có toàn bộ committed state. |
| **Snapshot/segment files** | Dạng lưu bền vững một phần trạng thái replica. | Chỉ cần copy file riêng của một minority member là phục hồi an toàn. |

### 2.1 Công thức đa số

Với `N` voting members của một quorum queue:

\[
\operatorname{quorum}(N)=\left\lfloor \frac{N}{2}\right\rfloor+1
\]

Nếu không thay đổi membership và giả sử mọi member còn lại kết nối được với nhau, số member tối đa có thể không sẵn sàng mà vẫn còn quorum là:

\[
\operatorname{toleratedFailures}(N)=N-\operatorname{quorum}(N)
\]

| N (member của queue) | Cần online **và liên lạc được** | Số failures chịu được tối đa | Nhận xét |
|---:|---:|---:|---|
| 1 | 1 | 0 | Có quorum khi node sống, **không HA**. |
| 2 | 2 | 0 | Mất một member là mất quorum; không lợi hơn 1 về tính sẵn sàng chịu lỗi. |
| 3 | 2 | 1 | Thông dụng, chịu một member/node failure. |
| 4 | 3 | 1 | Cùng số failures với 3, tốn thêm replica. |
| 5 | 3 | 2 | Chịu hai member failures; tăng chi phí write/replication. |
| 6 | 4 | 2 | Cùng số failures với 5. |
| 7 | 4 | 3 | Chi phí/quorum latency cao hơn; chỉ dùng khi có lý do rõ. |

**Tính theo membership thật:** cụm 7 node có một queue ba member chỉ cần **2/3 member của queue đó**. Nếu 4 node ngoài membership chết, quorum queue có thể vẫn phục vụ; nếu hai trong ba members chết thì nó không còn quorum, dù năm node cluster khác vẫn đang online.

### 2.2 Tập member không tự nhiên lớn lên khi thêm node

Thêm node vào RabbitMQ cluster **không nhất thiết** tự thêm member vào mọi quorum queue. Một queue đã khai báo `x-quorum-initial-group-size=3` vẫn có thể chỉ nằm trên ba node ban đầu của cluster năm hoặc bảy node; membership cần được quản lý theo cách phù hợp với phiên bản và cấu hình (lệnh add/grow hoặc continuous membership reconciliation nếu đã bật).

**Không nhầm số cluster nodes với queue replicas** trên Management UI. Để xác định chính xác leader/followers/online members, dùng `rabbitmq-queues quorum_status` hoặc giao diện tương ứng.

### 2.3 “Còn disk” không đồng nghĩa “có committed log đầy đủ”

Một follower bị ngắt mạng có thể giữ log đến offset 200, trong khi leader và follower khác tiếp tục commit đến offset 250. Hai member có log khác nhau nhưng cùng chứa dữ liệu trên đĩa. Nếu tự khởi động follower cô lập làm leader mới, nó không biết 50 entries đã commit sau đó; việc cho nó nhận writes độc lập sẽ phá tính nhất quán hoặc gây mất acknowledged data.

**Raft không cho phép** một thành viên thiểu số tự xác nhận thay đổi cần majority. Khi nó kết nối lại, member này cần nhận trạng thái/log hợp lệ từ leader mới và theo quy tắc Raft, thay vì “merge thủ công” hai lịch sử writes.

## 3. Data safety, durability và availability: ba thước đo khác nhau

- **Durability/persistence cục bộ:** dữ liệu đã được ghi bền vững trên disk của một member theo cơ chế lưu trữ của RabbitMQ.
- **Data safety ở nhóm Raft:** operations được confirm/commit theo Raft không bị một leader hợp lệ tiếp theo tùy ý bỏ qua, khi điều kiện đa số có thể khôi phục và không phá hủy committed replicas.
- **Availability:** queue có leader/quorum và các đường kết nối, tài nguyên cần thiết để **phục vụ các thao tác RabbitMQ** tại thời điểm đó.

Một queue có thể có **durability nhưng không availability**. Nó cũng có thể **available** trong lúc một follower đang offline, nhưng độ dự phòng giảm và rủi ro outage tiếp theo cao hơn.

| Tình huống | Dữ liệu trên disk? | Có đa số member? | Có thể phục vụ bình thường? | Hướng xử lý |
|---|---|---|---|---|
| Cả 3/3 members khỏe, leader có quorum | Có | Có | Có | Quan sát latency, backups/metrics. |
| Mất 1 follower trong 3; 2 member còn liên lạc | Có trên hai hoặc cả ba disk | Có | Thông thường có | Khôi phục follower, không dừng thêm member. |
| Mất leader trong 3; hai followers liên lạc được | Có | Có | **Tạm gián đoạn** khi election rồi có thể tiếp tục | Đợi leader election, clients retry idempotently. |
| Chỉ 1/3 member reachable nhưng disk còn | Có thể có | **Không** | **Không** đối với queue Raft | Phục hồi network/nodes; không force-promote minority. |
| 5 members chia 3+2 | Cả hai phía có thể có disk | Phía 3 có | Phía 3 có thể serve, phía 2 không | Phục hồi partition, đối soát in-flight. |
| 3 members chia 1+1+1 | Cả ba có thể còn data | **Không phía nào** | Không | Khôi phục connectivity để có ≥2 member cùng nhìn thấy nhau. |
| 2/3 members bị hỏng disk **vĩnh viễn** | Một member có thể còn files | **Không thể khôi phục quorum hiện tại** | Queue có thể vĩnh viễn unavailable | Recovery theo tài liệu, backups/outbox; destructive replacement chỉ sau đánh giá mất dữ liệu. |
| 3/3 online nhưng disk alarm/flow control | Có | Có | Có thể bị block/throttle | Sửa disk/RAM/flow control; quorum không chữa resource failure. |

**Quan trọng:** “Có majority” là điều kiện chính cho consensus, **chưa đủ** để hứa mọi lệnh có latency bình thường. Node disk alarms, partition handling strategy, connection errors, CPU/disk pressure, network routing và client timeouts cũng tác động tới khả năng phục vụ thực tế.

### 3.1 Safe message đã publisher-confirmed

RabbitMQ mô tả an toàn dữ liệu của quorum queue như sau: một message đã **được broker publisher-confirm ACK** theo quorum semantics được bảo vệ trước failures/partitions trong phạm vi điều kiện không mất vĩnh viễn đa số các member cần thiết.

Điểm mấu chốt:

- **Publisher-confirmed ≠ consumer processed:** message có thể vẫn Ready hoặc Unacked, chưa có business transaction COMMIT.
- **Publisher confirm timeout ≠ chưa enqueue:** publisher mất kết nối sau khi broker commit nhưng trước khi confirm tới client → outcome **UNKNOWN**, retry có thể tạo duplicate.
- **Message chưa confirm không có cùng safety guarantee:** message có thể chỉ ở in-flight buffer, chưa commit trên Raft majority.
- **Mất vĩnh viễn đa số** hoặc thao tác destructive với member/log có thể vượt khỏi điều kiện dữ liệu an toàn.
- **Replication không thay backup:** queue bị purge/xóa theo quyền, ứng dụng ACK sai hoặc retention/TTL làm mất message logic thì ba bản sao cũng không phục hồi được theo yêu cầu nghiệp vụ.

### 3.2 Các cấp độ “còn dữ liệu” cần phân biệt

```text
Cấp A: một node còn thư mục dữ liệu / file Raft log
    -> chứng minh có local artifacts, KHÔNG chứng minh queue available

Cấp B: một node có một vài log entries, chưa biết commit index
    -> có thể chứa uncommitted entries, KHÔNG tự promote được

Cấp C: quorum đã commit message và publisher nhận confirm
    -> safety theo Raft nếu không mất vĩnh viễn majority/đập bỏ members

Cấp D: leader + majority reachable và tài nguyên/route hoạt động
    -> queue có thể tiếp tục phục vụ các operations hợp lệ

Cấp E: consumer transaction thành công và ACK được broker settle
    -> nghiệp vụ đã xử lý theo contract ứng dụng; không suy chỉ từ disk
```

**Cấp D và E không được suy từ C:** có thể dữ liệu được xác nhận an toàn nhưng queue **tạm không phục vụ** do mất đa số, và business DB còn chưa được cập nhật.

## 4. Phân vùng mạng 2+1 trong nhóm ba member

```mermaid
flowchart LR
    subgraph MAJ["Phía đa số: 2/3"]
        A["qq1\nFollower hoặc Leader"]
        B["qq2\nFollower hoặc Leader"]
        A <--> B
    end
    subgraph MIN["Phía thiểu số: 1/3"]
        C["qq3\nReplica có disk"]
    end
    A -.-|"Network partition"| C
    B -.-|"Network partition"| C
```

Khi mạng chia 2+1:

1. **Phía hai member** có thể bầu hoặc giữ leader hợp lệ, tiếp tục Raft operations sau khi election/định tuyến ổn định.
2. **Phía một member** vẫn có thể có data/log trên disk nhưng **không đủ phiếu bầu**, nên không được nhận writes/serve queue deliveries một cách độc lập.
3. Nếu **leader cũ nằm ở phía một member**, phía hai member sẽ cần bầu leader mới; có **khoảng ngừng phục vụ ngắn**.
4. Publisher đang kết nối vào node bị cô lập có thể gặp delay, channel/connection closure, NACK hoặc timeout tùy trạng thái router/client/broker.
5. Consumer của quorum queue không được tiếp tục nhận **delivery mới** từ minority chỉ vì minority còn copy. Các deliveries đang Unacked/in-flight cần đối soát khi leader thay đổi.
6. Sau khi mạng hồi phục, member phía minority **catch up** với leader/quorum được công nhận; những log entries không được commit trước đó không được dùng để “đi đường tắt” vượt safety.

### 4.1 Phía majority không phải luôn là nơi publisher đang kết nối

Publisher có thể giữ TCP connection tới `qq3` trong minority. `qq3` có thể vẫn chấp nhận kết nối AMQP hoặc broker node vẫn hiện Running trong một số kiểu partition handling, nhưng **các thao tác đối với queue cần leader/quorum** không thể hoàn tất như bình thường. **TCP up ≠ queue healthy**.

Để tiếp tục publish, client cần được kết nối/định tuyến tới node có thể reach leader/quorum; dùng nhiều addresses, recovery/backoff, publisher confirms. Nhưng **chuyển TCP connection không tự giải quyết mất quorum của chính queue**.

### 4.2 Nếu chia 1+1+1

Mỗi node có replica trên disk, tất cả đều Running/healthy theo local process, nhưng **không có hai member liên lạc được với nhau**. Không thể elect leader hợp lệ hoặc commit writes theo Raft. Thay vì tự nhận ba leaders để “tăng availability”, hệ thống chấp nhận **tạm unavailable** để bảo vệ consistency.

### 4.3 Partition của toàn cluster và quorum queue là hai lớp khác nhau

**Phải phân biệt phiên bản:** ở **RabbitMQ 4.2 trở về trước**, tài liệu clustering có các network partition handling strategies cấp node như `ignore`, `pause_minority`, `pause_if_all_down` và `autoheal` (tùy version/cấu hình). **Từ RabbitMQ 4.3**, RabbitMQ dùng Khepri làm metadata store và **đã loại bỏ các partition handling strategies kiểu cũ**; các thành phần replicated chính dựa trên Raft. Dù dùng phiên bản nào, **mỗi quorum queue vẫn có majority requirement của Raft group riêng**.

Ví dụ, một queue ba member trong cluster năm node vẫn có thể mất quorum nếu hai trong ba **queue members** không reach nhau, dù đa số node cluster (ba hoặc bốn) Running. Ngược lại một non-member node mất mạng có thể ảnh hưởng clients kết nối node đó nhưng không trực tiếp mất queue quorum.

**Không dùng cấu hình/CLI partition handling của phiên bản cũ cho RabbitMQ 4.3+.** Với broker cũ, cũng không tự bật/đổi chiến lược trong production khi đang incident mà chưa đánh giá tác động đến cluster metadata, classic queues, replicated queues/streams và client routing. Xem [Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions) theo version thực tế.

## 5. Mất leader, mất follower và mất quorum: so sánh dòng thời gian

### 5.1 Mất follower nhưng còn đa số

```mermaid
sequenceDiagram
    participant P as Publisher
    participant L as Leader qq1
    participant F2 as Follower qq2
    participant F3 as Follower qq3 (down)
    P->>L: publish E1
    L->>F2: replicate E1
    F2-->>L: accepted
    Note over L,F2: quorum 2/3 achieved
    L-->>P: publisher confirm ACK
    Note over F3: remains offline, disk artifacts retained
    F3-->>L: rejoins and catches up later
```

Queue có thể vẫn xác nhận writes với hai member còn lại. Nhưng **chỉ còn tối thiểu quorum**, nếu thêm một member mất kết nối thì queue sẽ unavailable. Cần alert quorum-critical và ngừng rolling restarts tiếp theo cho tới khi member cũ phục hồi.

### 5.2 Mất leader nhưng vẫn còn hai followers

```mermaid
sequenceDiagram
    participant P as Publisher
    participant L as Old Leader qq1 (down)
    participant F2 as Follower qq2
    participant F3 as Follower qq3
    P->>L: publish E2 (in flight)
    Note over P,L: Connection lost / confirm UNKNOWN
    F2->>F3: elect new leader with majority
    F3-->>F2: votes/leader elected
    Note over F2,F3: Resume queue operations
    P->>F2: reconnect and publish retry E2
    Note over P,F2: Use stable eventId; may duplicate
```

Publisher có thể nhận confirm trễ hoặc NACK, thậm chí client thấy timeout khi queue đang elect leader. **Không biết** E2 đã được commit trước khi mất kết nối nên phải giữ event ID khi retry. Consumer có thể nhận lại delivery chưa ACK sau failover.

### 5.3 Chỉ còn một member online

```text
qq1: running, quorum member, disk data exists
qq2: stopped/unreachable
qq3: stopped/unreachable

Expected:
  quorum(3) = 2
  reachable members = 1
  quorum queue unavailable
  no valid leader elected from one vote
  no normal publisher confirm/delivery progress for this queue

Operator:
  DO NOT force-promote qq1 blindly
  DO NOT delete/reset other member data
  Restore qq2 or qq3/network to regain 2/3
```

**Đừng thử giải quyết bằng cách chỉ tăng AMQP timeout vô hạn.** Timeout lớn hơn giúp vượt qua election ngắn, nhưng không tạo ra member thứ hai. Cần phục hồi điều kiện quorum trước khi luồng publish/consume có thể tiếp tục bình thường.

## 6. Bảng tình huống: cluster có nhiều node nhưng mỗi queue một Raft group

Giả sử cluster gồm năm RabbitMQ nodes A, B, C, D, E:

| Queue | Members | Online/reachable | Quorum cần | Kết luận |
|---|---|---|---:|---|
| `orders.q` | A,B,C | A,B | 2 | Có thể phục vụ sau election nếu cần. |
| `payments.q` | A,D,E | A,E | 2 | Có thể phục vụ nếu A↔E reachable. |
| `reports.q` | B,C,D | B | 2 | **Không quorum**, dù A và E vẫn online trong cluster. |
| `audit.q` | A,B,C,D,E | A,B,C | 3 | Có majority, có thể phục vụ. |
| `alerts.q` | D | D | 1 | Có quorum khi D sống, **không HA**. |

**Điều kiện giả định:** các member đang “Online/reachable” kết nối được với nhau trong network partition của chúng, không bị disk/memory alarms và leader election thành công.

**Bài học:** không thể quan sát `rabbitmq-diagnostics cluster_status` thấy 4/5 nodes Running rồi kết luận **mọi** quorum queue healthy. Phải biết **member placement** của từng queue và connectivity giữa chúng.

### 6.1 Quorum queue ba member trong cluster bảy node

Nếu queue chỉ có members A,B,C, khi A và B cùng gặp sự cố, queue unavailable — mặc dù còn năm node D,E,F,G,C hoạt động. Cluster không tự chuyển file Raft log sang D/E rồi tạo leader mới; membership changes phải tuân Raft và thường yêu cầu current quorum.

### 6.2 Cần thiết kế failure domains

Để chịu hỏng một availability zone:

- Các member cần đặt trên **failure domains khác nhau** khi hạ tầng/phiên bản hỗ trợ placement phù hợp.
- Không đặt ba RabbitMQ nodes lên cùng VM/host/disk failure domain rồi coi là ba independent copies.
- Với 3 members trên 3 zones, mất một zone còn 2/3 có thể phục vụ nếu network và các điều kiện khác ổn.
- Với 5 members, phân bố theo AZ cần tính **một zone hỏng có thể lấy đi mấy members**, không chỉ tổng thành viên.
- Quorum size lớn hơn làm tăng chi phí network/disk/synchronization; không mặc định 7 tốt hơn 3 cho mọi queue.

## 7. “Còn dữ liệu” là gì trong Raft log và snapshot?

Quorum queue duy trì log/state trên đĩa của từng member. Những khác biệt kỹ thuật quan trọng:

1. Một member có thể đã ghi **log entry chưa được majority commit**. Sự hiện diện của entry không biến nó thành acknowledged state bền vững theo Raft.
2. Một follower có thể **chậm** so với leader, thiếu committed entries mới. Nó không được trở thành leader mới nếu điều kiện Raft không cho phép.
3. Leader mới hợp lệ phải đạt quy trình election theo **term, log freshness và majority**; không phải file nào mốc thời gian mới nhất cũng đúng.
4. Khi follower tái kết nối, nó **bổ sung các log entries còn thiếu** và đồng bộ state với leader; nhiều tình huống không cần full copy lại như cơ chế mirrored classic queues cũ.
5. Một file backup **copy khi process đang chạy** thiếu snapshot/metadata consistency có thể không restore được; dùng backup/recovery procedure được RabbitMQ hỗ trợ và kiểm thử riêng.
6. Logs và committed state có thể bị ảnh hưởng bởi retention, queue length limits, consumer ACKs, compaction/snapshots. “File tồn tại” không đồng nghĩa “một message cụ thể còn Ready”.
7. Nếu publisher đã nhận confirm ACK cho E1 nhưng consumer đã xử lý và ACK, không thể kỳ vọng E1 còn ở queue chỉ vì Raft logs/snapshot còn lưu traces.

### 7.1 An toàn dữ liệu không bảo đảm mọi message vĩnh viễn ở queue

Quorum queue không phải append-only archive giữ mọi event mãi mãi. Message có thể bị ACK, expired theo TTL, dead-letter theo cấu hình, bị purge/delete theo quyền, hoặc chịu length/overflow policies. Replication bảo vệ **state transitions hợp lệ** của queue, không vô hiệu hóa các lệnh xóa hợp lệ hoặc logic ứng dụng.

### 7.2 Recovery từ một minority replica có thể gây mất dữ liệu

Nếu mất vĩnh viễn 2/3 members của một queue và chỉ còn file của member thứ ba, bạn **không thể suy** member đó có mọi message đã confirmed hoặc mọi ACK state mới nhất. Một attempt “force recover/force new leader” ngoài quy trình được hỗ trợ có nguy cơ mất committed operations/đi ngược Raft safety. Nếu mất đa số vĩnh viễn, cần quy trình DR dựa trên backup/outbox/source of truth, không dùng file còn sót như bằng chứng phục hồi đầy đủ.

## 8. Publisher confirms và consumer acknowledgements khi mất đa số

### 8.1 Publisher confirm xác nhận Raft replication, không xác nhận nghiệp vụ

Với quorum queue, publisher confirm ACK phản ánh một lần publish đã được broker xác nhận theo semantics replication/commit của queue. RabbitMQ khuyến nghị **luôn bật publisher confirms** để caller có căn cứ phân biệt thao tác đã confirmed với thao tác chưa rõ.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant L as Leader
    participant F as Follower
    P->>L: basic.publish E1
    L->>F: replicate E1
    F-->>L: acknowledge entry
    Note over L,F: majority commit 2/3
    L--xP: confirm ACK thất lạc
    Note over P: UNKNOWN: không phải "chưa được ghi"
    P->>L: retry E1 với cùng eventId
    Note over L: Có thể có duplicate
```

| Publisher quan sát được | Điều có thể kết luận | Xử lý đúng |
|---|---|---|
| Publisher `basic.ack` | Broker đã xác nhận publish theo quy tắc của quorum queue. | Ghi nhận confirmed, **không** suy consumer đã commit. |
| Publisher `basic.nack` | Broker không xác nhận publish đó. | Retry có kiểm soát, giữ cùng event ID và consumer idempotency. |
| Confirm timeout | **UNKNOWN** — broker có thể đã commit trước khi reply bị mất. | Giữ event ID, đối soát outbox và retry idempotently. |
| Connection/channel đóng trước confirm | Outcome các outstanding publishes có thể **UNKNOWN**. | Không tái sử dụng publish sequence number của channel cũ; retry bằng IDs cũ. |
| `basic.return(NO_ROUTE)` với `mandatory=true` | Không route được tới queue đích theo topology. | Sửa exchange/binding/route, không xem publisher ACK là delivery thành công. |
| `basicPublish` trả về không exception | Client đã yêu cầu gửi. | Chưa đủ để khẳng định message majority-committed. |

**Chú ý:** khi leader election diễn ra, confirms có thể bị delay, NACK hoặc timeout tùy cửa sổ lỗi. Nếu mất đa số lâu, tăng timeout không tạo thêm votes. Đừng “gửi lại với UUID mới cho chắc”, vì nếu original publish đã commit, mỗi UUID mới có thể làm nghiệp vụ trùng.

### 8.2 Consumer ACK và duplicate sau leader failover

Consumer nhận E1, DB transaction đã COMMIT nhưng ACK chưa được broker xử lý khi leader chết. Leader mới có thể **giao lại E1**. Đây là tình huống hợp lệ của at-least-once delivery, không phải bằng chứng Raft mất dữ liệu.

```text
Leader cũ: deliver E1 (tag=17 trên channel A)
Consumer: INSERT inbox(E1) + UPDATE DB -> COMMIT
Consumer: basicAck(tag=17) -> connection reset / outcome unknown
Leader mới: redeliver E1 (tag mới trên channel mới)
Consumer: INSERT inbox(E1) -> unique conflict, validate same payload
Consumer: SKIP business update, ACK new tag
```

- Delivery tag **chỉ có ý nghĩa trên channel**. Không dùng tag làm idempotency key.
- `redelivered=true` là dấu hiệu broker đã giao lại, không chứng minh event đã xử lý nghiệp vụ.
- Cùng một logical event có thể được publisher **gửi lặp như hai messages mới**, khi đó `redelivered=false` vẫn không chứng minh event mới.
- Dùng stable `eventId` và unique inbox marker trong **cùng DB transaction** với business effect; ACK sau COMMIT.
- Không dùng `autoAck=true` với xử lý quan trọng. Spring `AcknowledgeMode.AUTO` (container ACK sau listener thành công) **khác** RabbitMQ client autoAck no-ack.

### 8.3 Không có leader reachable thì consumer không thể “đọc từ minority”

Quorum queue deliveries đi qua **leader**. Khi leader chưa được elect hoặc minority không reach leader, `basicGet`/consumer registration có thể delay hoặc timeout; không có cơ chế cho follower minority tự xuất dữ liệu queue như một read-only archive. Ngay cả khi Management UI trên minority node còn truy cập được, không nên coi đó là bằng chứng queue deliveries available.

**Ứng dụng cần:** connection recovery tới các nodes có thể reach majority, bounded backoff/jitter, publisher confirms, xử lý `UNKNOWN`, và idempotent consumer. Không tạo hàng nghìn connections/`basicGet` mỗi giây trong sự cố.

### 8.4 Bốn ranh giới vẫn tách biệt

| Ranh giới | Nhận được tín hiệu gì? | Không khẳng định |
|---|---|---|
| Raft quorum/publisher confirm | Broker đã an toàn nhận message theo semantics. | DB ứng dụng đã update. |
| Consumer delivery | Consumer nhận payload. | Tác dụng phụ đã commit. |
| Database COMMIT | Ghi dữ liệu nghiệp vụ hoàn tất trong DB transaction. | RabbitMQ đã xử lý consumer ACK. |
| Consumer ACK | Broker có thể settle delivery. | External HTTP API có effect exactly once. |

Publisher outbox giúp không mất event khi DB COMMIT nhưng chưa publish; consumer inbox giúp redelivery không gây duplicate business effect. **Quorum queue không thay thế hai pattern này.**

## 9. Quan sát: node Running khác queue available

### 9.1 Ba tầng health

```text
NODE:
  RabbitMQ process live, disk/RAM alarms, inter-node connectivity

QUORUM QUEUE:
  leader, voting members, online/reachable quorum,
  Raft election/lag, queue availability

APPLICATION:
  publisher confirm ACK/NACK/UNKNOWN, consumer redelivery,
  DB commit, business SLO và downstream service health
```

**Bẫy dashboard:** TCP health check hoặc Management API trên một RabbitMQ node có thể trả 200 trong lúc `orders.q` đã mất đa số và không phục vụ được. Cần nhìn **theo từng queue** và xác nhận member placement.

### 9.2 CLI read-only: từ cluster tới từng queue

```bash
# Node reachable/cluster membership:
rabbitmq-diagnostics cluster_status

# Danh sách queues, type và backlog theo vhost:
rabbitmqctl list_queues -p / \
  name type state messages_ready \
  messages_unacknowledged messages consumers

# Queue leaders không phản hồi trong timeout:
rabbitmqctl list_unresponsive_queues \
  --queue-timeout 5000 name type state

# Danh sách queues leader đang offline:
rabbitmqctl list_queues -p / --offline name type state

# Leader/followers và quorum health của MỘT queue:
rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q
```

**Đọc kết quả `quorum_status`:** kiểm tra leader, member list, online status, Raft log/term/commit information nếu phiên bản hỗ trợ. Tính majority từ **members của queue**, không dùng số nodes Running ở `cluster_status`. Khi partition, một lệnh CLI có thể timeout; cần kiểm tra từ node/zone khác mà không thực hiện destructive action.

### 9.3 Preflight trước khi tắt node để bảo trì

```bash
# Chạy trên node dự định sẽ stop/restart:
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Một số phiên bản cũng hỗ trợ:
rabbitmq-queues check_if_node_is_quorum_critical
```

Nếu trả cảnh báo quorum-critical hoặc exit code khác 0, **không dừng node** chỉ vì còn hai nodes khác trong cluster. Có thể một queue cụ thể đã mất một follower và cần node này để giữ majority.

Health check là ảnh chụp tại thời điểm thực hiện; kết quả PASS không bảo đảm mạng/nodes sẽ vẫn tốt khi bạn tắt node. Với rolling upgrade, kiểm tra lại **giữa mỗi node** và chờ followers rejoin/catch up.

### 9.4 Management UI và HTTP API

Trong Management UI → **Queues and Streams**, chọn đúng vhost, mở `lab.quorum.008.orders.q`; quan sát type=`quorum`, leader/members (tùy phiên bản UI), Ready, Unacked, consumers, publish/confirm/deliver/ack rates và node alarms.

Vhost `/` encode thành `%2F` trong API:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.quorum.008.orders.q"
```

Ví dụ **dữ liệu minh họa**, không phải kết quả thực:

```json
{
  "name": "lab.quorum.008.orders.q",
  "vhost": "/",
  "type": "quorum",
  "messages_ready": 3,
  "messages_unacknowledged": 0,
  "consumers": 1
}
```

`Ready=0` không chứng minh event đã xử lý: có thể đang Unacked, đã bị reject/DLX, hoặc chưa từng được publisher confirmed. Management node có thể vẫn healthy khi queue unavailable, nên phải kiểm tra leader/members và end-to-end results.

### 9.5 Phân loại logs và sự cố

| Dấu hiệu | Cách diễn giải |
|---|---|
| Raft leader election started/leader changed | Có thể tạm chậm confirms và deliveries, chưa chứng minh data loss. |
| Replica offline/rejoin | Quorum có thể còn, nhưng fault tolerance giảm; cần catch-up. |
| No quorum / unavailable | Queue không tiếp tục operations bình thường; phục hồi member/network. |
| Connection reset / client timeout | Outcome của publish/ACK in-flight chưa chắc chắn. |
| Disk alarm, memory alarm, flow control | Queue có thể còn majority nhưng bị throttle/block. |
| `406 PRECONDITION_FAILED` khi declare queue | X-arguments/type không tương đương, không phải do thiếu majority. |
| DLQ tăng vì delivery limit/expired | Không đồng nghĩa message corrupted, cần đọc `x-death`/logs. |

RabbitMQ 4.3+ đã thay đổi cluster metadata và loại bỏ các partition handling strategies cũ; khi debug phải xem **documentation đúng version**, không áp dụng tùy tiện `pause_minority`/`autoheal` của 4.2.

## 10. Thiết kế HA: đúng membership và failure domains

### 10.1 Số replica ban đầu

RabbitMQ quorum queue thường dùng **ba member** và có thể chỉ định `x-quorum-initial-group-size` khi tạo queue mới:

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "quorum",
    "x-quorum-initial-group-size", 3
);

channel.queueDeclare(
    "lab.quorum.008.orders.q",
    true, false, false, args);
```

Một queue có **hai** members cần đa số 2/2; mất một member là ngừng phục vụ. Nhóm **bốn** member cần 3/4 và cũng chỉ chịu một failure, nên không tự động tốt hơn nhóm ba. Nếu business thật cần chịu hai node failures đồng thời, cân nhắc nhóm năm với majority 3/5 và ngân sách network/disk/CPU phù hợp.

**Đừng redeclare queue đang có bằng `x-quorum-initial-group-size` khác để đổi membership**: x-arguments là thuộc tính khi tạo; dùng công cụ member management và quy trình Raft được hỗ trợ, tránh `406 PRECONDITION_FAILED`.

### 10.2 Đặt replicas lên những failure domains độc lập

Ba members trên ba containers nhưng cùng một physical host, disk hoặc availability zone chưa đủ để chịu mất host/AZ. Hãy xét:

- Node, VM, host, rack, network switch, power domain và AZ.
- Hệ thống lưu trữ: các volumes có độc lập thật không, hay cùng SAN?
- Các thành viên của **mỗi quorum queue** được phân bố ở đâu?
- Một AZ mất sẽ lấy đi mấy voting members?
- Leader concentration có làm một node thành bottleneck không?
- Client load balancer có kiểm tra service thực (publisher confirms) hay chỉ TCP health?
- Nếu có Khepri metadata store (RabbitMQ 4.3+), khả năng hoạt động của metadata quorum là một dependency riêng, không thay thế queue majority.

**Ví dụ:** ba node thuộc cùng một AZ bị mất điện thì dù queue có 3/3 replicas, toàn bộ đều offline. Raft bảo vệ consistency trong mô hình failure cho phép, không thay một kế hoạch DR đa vùng.

### 10.3 Thay member chỉ khi có quorum

Các lệnh có thể dùng khi **đang có majority** và operator đã duyệt:

```bash
# Minh họa cú pháp, KHÔNG thực thi tùy tiện:
# rabbitmq-queues add_member --vhost / orders.q rabbit@new-node
# rabbitmq-queues delete_member --vhost / orders.q rabbit@old-node
# rabbitmq-queues grow rabbit@new-node all
# rabbitmq-queues shrink rabbit@old-node
```

Raft membership change cũng phải được commit theo consensus. **Khi đã mất majority, không thể lấy một node trống rồi add_member để “thay phiếu mất” như một thao tác thông thường.** Ưu tiên phục hồi member gốc hoặc liên lạc giữa members. Continuous membership reconciliation có thể được cấu hình theo phiên bản, nhưng không tự động cứu một Raft group không còn majority.

### 10.4 Rolling maintenance và quorum-critical

Một quorum group 3/3 healthy có thể chịu một node stop. Sau khi stop một node, group còn **2/3**, chính hai nodes còn lại trở thành quorum-critical. Không tiếp tục stop node thứ hai trước khi member đầu quay lại/catch up.

```text
Plan:
  3/3 healthy
  check quorum-critical on qq3 -> safe per current snapshot
  stop qq3 -> group 2/3, degraded but available
  check quorum-critical on qq2 -> FAIL: stopping loses majority
  start qq3 -> wait until 3/3 online + follower caught up
  re-check -> only then plan stop qq2
```

Node-level maintenance còn có các phụ thuộc metadata, connections, consumers, streams và những quorum queues có member placement khác nhau. **Một health check PASS không thay việc xem từng queue/failure domain.**

### 10.5 Đừng đánh đổi safety bằng cách xóa member

Nếu 2/3 members mất vĩnh viễn, một replica còn disk **không đồng nghĩa đầy đủ confirmed log**. Những việc như force boot/reset/force-deleting queue có thể phục hồi một phần service nhưng gây data loss. Cần business owner phê duyệt, bằng chứng dữ liệu, backup/outbox/replay plan và quy trình khôi phục RabbitMQ đúng version.

## 11. Runbook an toàn khi queue mất quorum

### 11.1 Từng bước chẩn đoán

```mermaid
flowchart TD
    A["Publish confirm timeout / consumer stalled"] --> B["Ghi node, vhost, queue, version"]
    B --> C["cluster_status + logs"]
    C --> D["quorum_status THIS queue"]
    D --> E{"Online reachable majority?"}
    E -->|"Yes"| F["Election/disk alarm/network routing\ncheck client timeouts"]
    E -->|"No"| G["Protect replica data\nrestore nodes/inter-node network"]
    G --> H{"Quorum can recover?"}
    H -->|"Yes"| I["Elect leader/catch up\nverify confirms + deliveries"]
    H -->|"Permanent loss"| J["DR/data-loss assessment\nbackup/outbox and owner approval"]
    F --> I
    I --> K["Reconcile UNKNOWN publishes\nidempotent consumer replay"]
```

1. Ghi chính xác RabbitMQ version, vhost, queue name/type, logical Raft members, host/AZ, mốc phút bắt đầu outage.
2. Chụp publisher confirms latency, NACKs, pending confirms, consumer redelivery và timeouts; **không tự coi timeout là message loss**.
3. Kiểm tra nodes Running/partitions bằng `cluster_status` và logs Raft elections.
4. Kiểm tra `rabbitmq-queues quorum_status` để đếm **voting members reachable**; không đếm số cluster nodes đại trà.
5. Kiểm tra disk/RAM alarms, inter-node network packet loss và leader route.
6. Nếu mất majority, bảo vệ volumes/logs, phục hồi network hoặc nodes **với data gốc**.
7. Khi quorum quay lại, chờ leader election và followers catch-up; xác minh RabbitMQ confirms/deliveries thực tế.
8. Đối soát publisher UNKNOWN events từ outbox theo stable ID; retry an toàn.
9. Consumer phải ACK sau business transaction, xử lý redelivery bằng idempotent inbox/dedupe.
10. Đối soát broker Ready/Unacked, DLQ, producer outbox và business DB để phát hiện messages có thể chưa được xử lý.

### 11.2 Điều KHÔNG được làm khi incident production

- Không chạy `rabbitmqctl reset`/`forget_cluster_node`/xóa Docker volume trên member có dữ liệu chưa đối soát.
- Không `queue.purge`/`queue.delete` chỉ để dashboard “xanh”.
- Không copy thư mục Raft của một minority member vào hai nodes mới rồi tuyên bố majority hợp lệ.
- Không force-promote follower vì file trên disk có timestamp “mới”.
- Không cho automation rolling restart tiếp tục khi group đang 2/3.
- Không sửa trực tiếp Raft commit index/log hoặc đụng thủ công WAL/segment files.
- Không tự deploy partition handling settings cũ lên RabbitMQ 4.3+; những cấu hình đó đã được loại bỏ.
- Không khẳng định publisher confirm ACK của event = consumer DB transaction đã commit.
- Không mở vô hạn connections/retries khi network lỗi.

### 11.3 Khi một follower tạm mất

Nếu còn majority, ưu tiên **phục hồi follower và catch-up**. Không cần xóa/recreate queue chỉ vì một member offline. Sau khi follower trở lại, đo replication/disk IO; bảo đảm queue phục hồi về 3/3 trước lần bảo trì tiếp.

### 11.4 Khi leader mất nhưng quorum còn

Đợi election; clients cần xử lý confirm delays/NACK/UNKNOWN và reconnect tới node có thể reach leader. Consumer deliveries đang Unacked có thể requeue và được giao lại. Đối soát DB/idempotency chứ không tự xử lý cùng business effect hai lần.

### 11.5 Khi majority không thể phục hồi

Nếu hai disk của quorum queue ba member đã bị hỏng không thể phục hồi, queue có thể **vĩnh viễn unavailable**. Lên kế hoạch DR theo tài liệu RabbitMQ, backup restore, publisher outbox/source of truth và reconciliation. **Force delete/recreate** là phương án cuối có khả năng mất messages/ACK state; cần business owner đánh giá, phê duyệt và audit. Không có lệnh cứu thần kỳ bảo đảm giữ đầy đủ confirmed records từ duy nhất một replica còn sót.

### 11.6 Nếu majority đủ nhưng application vẫn timeout

| Khả năng | Cách kiểm tra |
|---|---|
| Leader election chưa hoàn thành | `quorum_status`, Raft election logs và latency. |
| Publisher kết nối node không reach leader | Inter-node networking, LB routing, connection recovery. |
| Disk free/memory alarms | Node health, publish blocked notifications. |
| Exchange/binding không route vào queue | Management topology, mandatory basic.return. |
| Queue length/overflow limit | Queue arguments/policies, confirm outcomes, Ready depth. |
| Consumer bị chặn bởi external DB | Unacked, prefetch, DB connection pool, transaction latency. |
| Queue type mismatch khi redeclare | Channel exception `406 PRECONDITION_FAILED`; không phải quorum outage. |

**Bài học vận hành:** xác định chính xác **tầng nào** mất khả năng phục vụ, không chữa mọi triệu chứng bằng restart cluster hoặc tăng timeout.

## 12. Lab ba node: mô phỏng mất một member và mất majority

### 12.1 Mục tiêu và biện pháp an toàn

Lab này cần **ba RabbitMQ nodes trong một cluster test**, mỗi node có **volume dữ liệu riêng**. Toàn bộ các lệnh `stop/start` chỉ áp dụng cho containers tên `lab-qq008-1`, `lab-qq008-2`, `lab-qq008-3` mà người học tự tạo.

**KHÔNG** chạy `docker stop` hay `rabbitmqctl join_cluster` trên cụm đang phục vụ dữ liệu người khác hoặc production. `join_cluster` trên node có dữ liệu có thể **xóa/reset metadata local** của node đó; chỉ join các nodes **mới và trống** được tạo dành riêng cho lab.

**Chuẩn bị:** Docker Engine/Compose, Java 17, Maven, đủ RAM/disk cho ba containers. Không chạy các công cụ này trên repo author trong bước viết bài; các khối code là hướng dẫn cho môi trường lab của người học.

### 12.2 Docker Compose mẫu cho cluster test

Tạo `compose.yml` **trong thư mục lab riêng** trên máy thực hành, không trong source module:

```yaml
name: quorum008lab
services:
  qq1:
    image: rabbitmq:4.3-management
    container_name: lab-qq008-1
    hostname: qq1
    environment:
      RABBITMQ_NODENAME: rabbit@qq1
      RABBITMQ_ERLANG_COOKIE: "qq008-only-local-training-cookie"
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: labpass
    ports:
      - "127.0.0.1:5678:5672"
      - "127.0.0.1:15682:15672"
    volumes:
      - qq1_data:/var/lib/rabbitmq

  qq2:
    image: rabbitmq:4.3-management
    container_name: lab-qq008-2
    hostname: qq2
    environment:
      RABBITMQ_NODENAME: rabbit@qq2
      RABBITMQ_ERLANG_COOKIE: "qq008-only-local-training-cookie"
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: labpass
    volumes:
      - qq2_data:/var/lib/rabbitmq

  qq3:
    image: rabbitmq:4.3-management
    container_name: lab-qq008-3
    hostname: qq3
    environment:
      RABBITMQ_NODENAME: rabbit@qq3
      RABBITMQ_ERLANG_COOKIE: "qq008-only-local-training-cookie"
      RABBITMQ_DEFAULT_USER: lab
      RABBITMQ_DEFAULT_PASS: labpass
    volumes:
      - qq3_data:/var/lib/rabbitmq

volumes:
  qq1_data:
  qq2_data:
  qq3_data:
```

**Cảnh báo:** credentials/cookie này chỉ dành cho **localhost lab và dữ liệu giả**; không dùng nguyên trong production. Mặc định các containers **chưa phải cluster** chỉ vì chung Compose network. Phải join hai nodes mới vào qq1. Chỉ expose port AMQP/Management trên loopback của máy host.

Nếu không có image tag 4.3 tương ứng trên môi trường, chọn **một phiên bản RabbitMQ được hỗ trợ** và dùng cùng tag cho cả ba nodes; đối chiếu hướng dẫn join và partition handling **theo phiên bản đó**. Với 4.2 và cũ hơn còn có cấu hình partition handling kiểu cũ; với 4.3+ đã loại bỏ.

### 12.3 Khởi động và tạo cluster

```bash
# Chỉ làm trong thư mục có compose.yml của LAB.
docker compose up -d

# Đợi ba RabbitMQ nodes healthy theo logs/diagnostics.
docker exec lab-qq008-1 rabbitmq-diagnostics ping
docker exec lab-qq008-2 rabbitmq-diagnostics ping
docker exec lab-qq008-3 rabbitmq-diagnostics ping

# RabbitMQ 4.1+:
# Chỉ join hai nodes MỚI, CHƯA CÓ BUSINESS DATA.
docker exec lab-qq008-2 \
  rabbitmqctl join_cluster rabbit@qq1

docker exec lab-qq008-3 \
  rabbitmqctl join_cluster rabbit@qq1

# Xác nhận cả ba là members của một cluster:
docker exec lab-qq008-1 \
  rabbitmq-diagnostics cluster_status
```

**Đọc output:** cluster gồm `rabbit@qq1`, `rabbit@qq2`, `rabbit@qq3`; các nodes reachable. Nếu join thất bại do cookie/DNS, sửa cấu hình container test **trước khi tạo queue**. Đừng cứ lặp `join_cluster` trên node đã có data.

**Windows PowerShell:**

```powershell
docker compose up -d

docker exec lab-qq008-1 rabbitmq-diagnostics ping
docker exec lab-qq008-2 rabbitmq-diagnostics ping
docker exec lab-qq008-3 rabbitmq-diagnostics ping

docker exec lab-qq008-2 rabbitmqctl join_cluster rabbit@qq1
docker exec lab-qq008-3 rabbitmqctl join_cluster rabbit@qq1

docker exec lab-qq008-1 rabbitmq-diagnostics cluster_status
```

Giao diện Management UI: `http://127.0.0.1:15682`, user `lab`, password `labpass`. Địa chỉ AMQP Java code: `127.0.0.1:5678`. **Dừng lại nếu ba nodes chưa thực sự cùng cluster**; tạo queue khi mới một node không phải lab 3/3 mong muốn.

### 12.4 Khai báo queue ba members

Dùng Java Client ở mục 13–15 chạy `setup` (**ưu tiên vì có đủ topology DLX/DLQ**), hoặc trong Management UI tạo queue mới với **các thuộc tính tương đương code**:

```text
Queue name: lab.quorum.008.orders.q
Type:       Quorum
Durable:    true
Initial group size: 3
Vhost:      /
DLX argument x-dead-letter-exchange: lab.quorum.008.dead.x
Routing argument x-dead-letter-routing-key: invalid
```

Nếu khai báo qua UI, phải tạo exchange trực tiếp `lab.quorum.008.dead.x`, classic durable queue `lab.quorum.008.dead.q` và binding key `invalid` **trước**; nếu không cần lab DLX, hãy dùng vhost/prefix khác và sửa code một cách nhất quán, không redeclare cùng queue bằng arguments khác nhau. Sau khi tạo, kiểm tra bằng CLI:

```bash
docker exec lab-qq008-1 \
  rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q
```

**Điều kiện:** output cho thấy ba members trên qq1/qq2/qq3, có leader và followers online. Nếu membership không đúng, **không tiếp tục failure injection**.

### 12.5 Scenario A: 3/3 khỏe

1. Chạy Java `publish evt-qq008-A`, đợi publisher confirm.
2. Dùng `quorum_status` xác nhận 3/3 online.
3. Chạy `inspect` để ghi Ready và `consume-once` để ACK sau inbox transaction.
4. Ghi event ID, publisher confirm outcome, business inbox row và timestamp.

**PASS:** publish confirmed và event được xử lý; nhưng cũng giải thích được rằng **publisher confirm xảy ra trước consumer xử lý**.

### 12.6 Scenario B: dừng một follower, còn 2/3

Xác định leader bằng `quorum_status`. Nếu `qq3` là follower, dừng `qq3`. Nếu `qq3` đang làm leader, thử nghiệm vẫn hợp lệ nhưng có thêm cửa sổ leader election; phải ghi nhận việc này.

```bash
# CHỈ dedicated lab container:
docker stop lab-qq008-3

docker exec lab-qq008-1 \
  rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q

# Trên hai nodes còn sống, kiểm tra quorum-critical:
docker exec lab-qq008-1 \
  rabbitmq-diagnostics check_if_node_is_quorum_critical

docker exec lab-qq008-2 \
  rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Hai remaining members vẫn có thể hình thành quorum 2/3, dù queue có thể gián đoạn ngắn nếu leader vừa mất. Thử `publish evt-qq008-B` **sau khi leader hoạt động ổn định** và kiểm tra confirm. **Không hứa zero-downtime hoặc latency không đổi**; cần theo dõi election và disk/net pressure.

**Không dừng node thứ hai trong bất kỳ cụm production** chỉ để xác minh health check; chỉ có thể làm bước kế tiếp ở **lab độc lập**.

### 12.7 Scenario C: dừng thêm một member, chỉ còn 1/3

Trong dedicated test containers, khi `qq3` đã dừng:

```bash
docker stop lab-qq008-2

# qq1 còn process sống và volume riêng vẫn tồn tại.
docker exec lab-qq008-1 rabbitmq-diagnostics ping

# Tùy RabbitMQ version, quorum_status có thể
# trả unavailable/error hoặc timeout; không ép sửa dữ liệu.
docker exec lab-qq008-1 \
  rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q
```

**Quan sát:** `rabbitmq-diagnostics ping` trên qq1 có thể thành công trong khi queue không thể có leader/quorum 2/3. Một số CLI/Management requests cần metadata quorum cũng có thể timeout trong RabbitMQ 4.3+; điều đó không chứng minh data trên disk bị xóa.

**Không liên tục publish vô hạn** để xem hệ thống “có chịu được không”. Nếu có thử publisher một lần, timeout/NACK/connection error/UNKNOWN là kết quả cần ghi; không tự nói message chắc chắn không tồn tại.

### 12.8 Scenario D: khôi phục quorum mà không xóa volume

```bash
# Phục hồi member thứ hai:
docker start lab-qq008-2

# Đợi node join lại, Raft election/metadata và queue catch-up.
docker exec lab-qq008-1 \
  rabbitmq-diagnostics cluster_status

docker exec lab-qq008-1 \
  rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q

# Sau khi majority 2/3 hoạt động và ổn:
docker start lab-qq008-3

# Quan sát 3/3 và catch-up:
docker exec lab-qq008-1 \
  rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q
```

Khi majority phục hồi, tiếp tục với **event ID mới** hoặc retry event chưa confirm bằng **cùng ID**; kiểm tra consumer inbox để tránh duplicate effect. Không cần `queueDelete`/redeclare lại queue để “mở khóa”.

### 12.9 Kết quả kỳ vọng theo từng giai đoạn

| Bước | Online members | Quorum 3-member | Publisher/consumer | Dữ liệu trên volume |
|---|---:|---:|---|---|
| Trước failure | 3/3 | Có | Phục vụ bình thường. | Trên ba node theo trạng thái đồng bộ. |
| Dừng qq3 | 2/3 | Có | Có thể tiếp tục sau election nếu cần. | Volume qq3 còn, nhưng follower không cập nhật. |
| Dừng thêm qq2 | 1/3 | **Không** | Không có normal queue progress/confirm. | Volumes vẫn tồn tại; đó **không** là availability. |
| Khởi động lại qq2 | 2/3 | Khôi phục | Election/replication, sau đó phục vụ. | Committed state từ quorum, catch-up. |
| Khởi động lại qq3 | 3/3 | Có | Độ dự phòng hồi phục. | Follower cập nhật thiếu log entries. |

### 12.10 Cleanup chỉ khi chắc chắn đây là tài nguyên của mình

```bash
# Tắt containers lab, GIỮ volumes để có thể thử recovery tiếp:
docker compose down
```

**Không** dùng `docker compose down -v` một cách vô thức; `-v` xóa volumes dữ liệu của cluster test và làm mất bằng chứng state/recovery. Nếu sau này chủ lab muốn xóa hẳn dữ liệu **riêng của lab**, cần chủ động xác nhận project, backup và phạm vi trước khi làm.

## 13. Maven project: producer confirms và durable consumer inbox

### 13.1 Cấu trúc

```text
quorum-majority-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── QuorumMajorityLab.java
```

Chương trình sử dụng RabbitMQ quorum queue **ba member** và H2 file DB để minh họa transaction inbox. H2 **chỉ là business side-effect giả lập** trên máy lab; queue data của RabbitMQ nằm trong các **volumes riêng của ba containers**.

### 13.2 `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>demo</groupId>
  <artifactId>quorum-majority-lab</artifactId>
  <version>1.0-SNAPSHOT</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>com.rabbitmq</groupId>
      <artifactId>amqp-client</artifactId>
      <version>5.25.0</version>
    </dependency>
    <dependency>
      <groupId>com.fasterxml.jackson.core</groupId>
      <artifactId>jackson-databind</artifactId>
      <version>2.19.2</version>
    </dependency>
    <dependency>
      <groupId>com.h2database</groupId>
      <artifactId>h2</artifactId>
      <version>2.3.232</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.1</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Đây là ví dụ dependencies nhằm giúp người học tái hiện API, **không** khẳng định các version luôn mới nhất hay đã qua security scan. Trong production cần pin hỗ trợ, BOM, CVE review và integration testing đúng RabbitMQ release.

## 14. Java 17: tạo topology, publish confirm và ACK sau COMMIT

**Lắp file:** nối theo thứ tự ba khối Java ở `14.1`, `14.2`, `14.3` vào **một file** `src/main/java/demo/QuorumMajorityLab.java`. Khối đầu mở class, khối cuối đóng class. Không lặp `package` giữa các khối.

### 14.1 Imports, cấu hình, topology và publish

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QuorumMajorityLab {

    private static final String WORK =
            "lab.quorum.008.orders.q";
    private static final String DLX =
            "lab.quorum.008.dead.x";
    private static final String DEAD =
            "lab.quorum.008.dead.q";
    private static final String DEAD_KEY = "invalid";
    private static final String DB_URL =
            "jdbc:h2:file:./lab-quorum-008-inbox";

    private static final ObjectMapper JSON =
            new ObjectMapper();

    private static final String HANDLER =
            "lab-quorum-order-worker";

    private record Event(String eventId, String orderId) {}

    private static final class InvalidEvent
            extends RuntimeException {
        InvalidEvent(String errorCode) {
            super(errorCode);
        }
    }

    private static String env(String name, String fallback) {
        String value = System.getenv(name);
        return value == null || value.isBlank()
                ? fallback : value;
    }

    private static ConnectionFactory factory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5678")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "lab"));
        cf.setPassword(env("RABBITMQ_PASS", "labpass"));
        cf.setConnectionTimeout(3_000);
        cf.setHandshakeTimeout(3_000);
        cf.setRequestedHeartbeat(10);
        // Một lệnh/1 process, recovery do người học chủ động.
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static java.sql.Connection database()
            throws SQLException {
        return DriverManager.getConnection(
                DB_URL, "sa", "");
    }

    private static void setup(Channel ch)
            throws Exception {

        // Quarantine topology: hỗ trợ reject(false)
        // với message malformed.
        ch.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);
        ch.queueDeclare(
                DEAD, true, false, false,
                Map.of("x-queue-type", "classic"));
        ch.queueBind(DEAD, DLX, DEAD_KEY);

        // Source QUORUM 3 members, durable, không exclusive.
        ch.queueDeclare(
                WORK, true, false, false,
                Map.of(
                    "x-queue-type", "quorum",
                    "x-quorum-initial-group-size", 3,
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", DEAD_KEY
                ));

        try (java.sql.Connection db = database();
             Statement st = db.createStatement()) {

            st.execute("""
                CREATE TABLE IF NOT EXISTS inbox_events(
                    handler_name VARCHAR(80) NOT NULL,
                    event_id VARCHAR(100) NOT NULL,
                    payload_hash VARCHAR(64) NOT NULL,
                    PRIMARY KEY(handler_name, event_id)
                )
                """);

            st.execute("""
                CREATE TABLE IF NOT EXISTS business_jobs(
                    handler_name VARCHAR(80) NOT NULL,
                    event_id VARCHAR(100) NOT NULL,
                    order_id VARCHAR(100) NOT NULL,
                    PRIMARY KEY(handler_name, event_id)
                )
                """);
        }

        System.out.println(
                "Setup OK; inspect Raft members with quorum_status.");
    }

    private static void validateId(
            String label, String id) {
        if (id == null
                || !id.matches("[A-Za-z0-9._-]{1,100}")) {
            throw new IllegalArgumentException(
                    label + " must be 1..100 safe chars");
        }
    }

    private static String sha256(byte[] bytes)
            throws Exception {
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(bytes));
    }

    private static void publish(
            com.rabbitmq.client.Connection broker,
            String eventId, String orderId)
            throws Exception {

        validateId("eventId", eventId);
        validateId("orderId", orderId);

        String json = """
            {"eventId":"%s","eventType":"order.created",
             "schemaVersion":1,"orderId":"%s"}
            """.formatted(eventId, orderId).trim();

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .type("order.created")
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .build();

        try (Channel ch = broker.createChannel()) {
            ch.confirmSelect();
            AtomicBoolean returned =
                    new AtomicBoolean(false);

            ch.addReturnListener(
                    (code, text, exchange,
                     routingKey, p, body) -> {
                returned.set(true);
                System.err.println(
                        "BASIC.RETURN " + text);
            });

            try {
                ch.basicPublish(
                        "", WORK, true, props,
                        json.getBytes(StandardCharsets.UTF_8));

                boolean allAcked =
                        ch.waitForConfirms(5_000);

                if (!allAcked) {
                    System.err.println(
                            "PUBLISH NACK eventId=" + eventId);
                    return;
                }

                if (returned.get()) {
                    System.err.println(
                            "PUBLISH UNROUTABLE eventId=" + eventId);
                    return;
                }

                System.out.println(
                        "PUBLISH CONFIRMED eventId=" + eventId);

            } catch (TimeoutException timeout) {
                System.err.println(
                        "PUBLISH OUTCOME UNKNOWN (timeout) eventId="
                        + eventId);
                throw timeout;

            } catch (IOException network) {
                System.err.println(
                        "PUBLISH OUTCOME UNKNOWN (connection) eventId="
                        + eventId);
                throw network;

            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                System.err.println(
                        "PUBLISH OUTCOME UNKNOWN (interrupted) eventId="
                        + eventId);
                throw interrupted;
            }
        }
    }
```

**Phân biệt:** NACK là tín hiệu từ broker không confirm, còn timeout/connection loss nghĩa **unknown outcome**, không tự chứng minh broker chưa commit. Khi retry dùng cùng `eventId`; chương trình demo không tự retry vô hạn trong lúc mất quorum.

**Quan trọng:** client được cấu hình qua địa chỉ `127.0.0.1:5678`, là port mapped tới qq1 của Compose. Khi qq1 bị dừng, cần thay host/port hoặc cấu hình nhiều addresses/load balancer trong ứng dụng thực. Lab chủ yếu quan sát quorum membership và không triển khai HA client failover tự động.

### 14.2 Validate event và giao dịch inbox bền vững

```java
    private static Event parse(
            byte[] raw, String messageId) {

        final JsonNode node;

        try {
            node = JSON.readTree(raw);
        } catch (JsonProcessingException malformed) {
            throw new InvalidEvent("INVALID_JSON");
        } catch (Exception other) {
            throw new InvalidEvent("INVALID_PAYLOAD");
        }

        if (node == null || !node.isObject()
                || node.path("schemaVersion").asInt(-1) != 1
                || !"order.created".equals(
                        node.path("eventType").asText())) {
            throw new InvalidEvent("UNSUPPORTED_CONTRACT");
        }

        String eventId =
                node.path("eventId").asText("");
        String orderId =
                node.path("orderId").asText("");

        if (!eventId.matches("[A-Za-z0-9._-]{1,100}")
                || !orderId.matches("[A-Za-z0-9._-]{1,100}")
                || !eventId.equals(messageId)) {
            throw new InvalidEvent(
                    "INVALID_ID_OR_MESSAGE_ID_MISMATCH");
        }

        return new Event(eventId, orderId);
    }

    private static boolean persistOnce(
            Event event, byte[] raw)
            throws Exception {

        String hash = sha256(raw);

        try (java.sql.Connection db = database()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement inbox =
                        db.prepareStatement("""
                        INSERT INTO inbox_events(
                            handler_name,event_id,payload_hash
                        ) VALUES (?,?,?)
                        """)) {
                    inbox.setString(1, HANDLER);
                    inbox.setString(2, event.eventId());
                    inbox.setString(3, hash);
                    inbox.executeUpdate();
                }

                try (PreparedStatement job =
                        db.prepareStatement("""
                        INSERT INTO business_jobs(
                            handler_name,event_id,order_id
                        ) VALUES (?,?,?)
                        """)) {
                    job.setString(1, HANDLER);
                    job.setString(2, event.eventId());
                    job.setString(3, event.orderId());
                    job.executeUpdate();
                }

                db.commit();
                return true;

            } catch (SQLException sql) {
                db.rollback();

                if (!"23505".equals(sql.getSQLState())) {
                    throw sql;
                }

                // Verify BOTH marker and business side effect:
                try (PreparedStatement query =
                        db.prepareStatement("""
                        SELECT i.payload_hash, j.order_id
                        FROM inbox_events i
                        JOIN business_jobs j
                          ON j.handler_name=i.handler_name
                         AND j.event_id=i.event_id
                        WHERE i.handler_name=? AND i.event_id=?
                        """)) {

                    query.setString(1, HANDLER);
                    query.setString(2, event.eventId());

                    try (ResultSet rs = query.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                    "Unique conflict but no committed "
                                    + "inbox/business pair", "40001");
                        }

                        if (!hash.equals(rs.getString(1))
                                || !event.orderId().equals(
                                    rs.getString(2))) {
                            throw new InvalidEvent(
                                    "EVENT_ID_COLLISION");
                        }

                        return false;
                    }
                }

            } catch (RuntimeException runtime) {
                db.rollback();
                throw runtime;
            }
        }
    }
```

**Ý nghĩa:** `inbox_events` và `business_jobs` cùng một transaction nên redelivery sau failover **không tạo thêm job** cho cùng event ID/payload. Nếu cùng event ID nhưng nội dung khác, không silently dedupe — ghi mã lỗi/cách ly để điều tra producer. H2 file lưu giữa các process; khi chạy lại Java không mất marker.

### 14.3 Consumer manual ACK, kiểm tra trạng thái và main

```java
    private static void consumeOnce(
            Channel ch, boolean holdBeforeAck)
            throws Exception {

        // Chỉ chạy khi queue có majority/leader phục vụ.
        GetResponse delivery =
                ch.basicGet(WORK, false);

        if (delivery == null) {
            System.out.println(
                    "No Ready message. Check Unacked separately.");
            return;
        }

        long tag = delivery.getEnvelope().getDeliveryTag();
        String messageId =
                delivery.getProps().getMessageId();

        System.out.println(
                "DELIVERY messageId=" + messageId
                + " redelivered="
                + delivery.getEnvelope().isRedeliver());

        try {
            Event event = parse(
                    delivery.getBody(), messageId);

            boolean newEffect = persistOnce(
                    event, delivery.getBody());

            System.out.println(
                    "DB COMMIT/dedupe OK, business effect new="
                    + newEffect);

            if (holdBeforeAck) {
                System.out.println(
                    "AFTER DB COMMIT, BEFORE RabbitMQ ACK.");
                System.out.println(
                    "Ctrl+C now for crash simulation; "
                    + "or press Enter to ACK.");

                int input = System.in.read();

                if (input < 0) {
                    throw new IOException(
                            "No interactive stdin; leave unacked");
                }
            }

            ch.basicAck(tag, false);
            System.out.println("CONSUMER ACK after DB commit.");

        } catch (InvalidEvent bad) {
            System.err.println(
                    "PERMANENT messageId=" + messageId
                    + " errorCode=" + bad.getMessage());

            // Broker DLX routes to lab classic DLQ.
            ch.basicReject(tag, false);

        } catch (SQLException dbFailure) {
            System.err.println(
                    "DB error/outcome UNKNOWN sqlState="
                    + dbFailure.getSQLState());

            // Lab chỉ thực hiện MỘT lần nhận, không retry nóng.
            ch.basicNack(tag, false, true);
            System.err.println(
                    "NACK requeue=true once; "
                    + "production needs backoff/budget.");
        }
    }

    private static void inspect(Channel ch)
            throws Exception {

        for (String q : new String[] {WORK, DEAD}) {
            AMQP.Queue.DeclareOk info =
                    ch.queueDeclarePassive(q);

            System.out.printf(
                    "%s Ready=%d consumers=%d%n",
                    q,
                    info.getMessageCount(),
                    info.getConsumerCount());
        }

        try (java.sql.Connection db = database();
             Statement st = db.createStatement();
             ResultSet rs = st.executeQuery("""
                    SELECT i.event_id, i.payload_hash,
                           j.order_id
                    FROM inbox_events i
                    JOIN business_jobs j
                      ON j.handler_name=i.handler_name
                     AND j.event_id=i.event_id
                    ORDER BY i.event_id
                    """)) {

            while (rs.next()) {
                System.out.printf(
                        "BUSINESS eventId=%s orderId=%s hash=%s%n",
                        rs.getString(1),
                        rs.getString(3),
                        rs.getString(2));
            }
        }

        System.out.println(
                "Passive queueDeclare count is READY, not TOTAL. "
                + "Use Management UI/CLI for Unacked.");
    }

    private static void usage() {
        System.out.println("""
          Usage:
            QuorumMajorityLab setup
            QuorumMajorityLab publish <eventId> <orderId>
            QuorumMajorityLab consume-once
            QuorumMajorityLab consume-hold
            QuorumMajorityLab inspect
          """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length == 0 || args.length > 3) {
            usage();
            return;
        }

        String mode = args[0];

        if ((mode.equals("publish") && args.length != 3)
                || (!mode.equals("publish")
                    && args.length != 1)) {
            usage();
            return;
        }

        try (com.rabbitmq.client.Connection broker =
                     factory().newConnection();
             Channel ch = broker.createChannel()) {

            switch (mode) {
                case "setup" -> setup(ch);
                case "publish" ->
                    publish(broker, args[1], args[2]);
                case "consume-once" ->
                    consumeOnce(ch, false);
                case "consume-hold" ->
                    consumeOnce(ch, true);
                case "inspect" -> inspect(ch);
                default -> usage();
            }
        }
    }
}
```

### 14.4 Điều lab **không** tự bảo đảm

- **Không phải load test/HA client đầy đủ:** Java app mặc định kết nối qq1 qua host-mapped port, không tự chuyển tới qq2/qq3 khi qq1 chết.
- **Không tự chứng minh data safety của every in-flight message:** chỉ publisher-confirmed events có điều kiện safety phù hợp; unknown publish phải đối soát/retry cùng event ID.
- **Không có producer transactional outbox:** mẫu publish một message đã có event ID, chưa atomic với DB nghiệp vụ của publisher.
- **H2 local trên laptop** chỉ minh họa dedupe, không phải multi-node production database.
- **Không dùng retry scheduler/backoff thực:** code xử lý một delivery mỗi lần chạy, NACK requeue một lần khi DB lỗi.
- **Không có quorum at-least-once DLX**: source quorum queue chuyển dead letter sang classic DLQ theo cơ chế thông thường; nếu DLX/binding/target lỗi, có rủi ro mất dead letter. Production cần xem `dead-letter-strategy=at-least-once` và điều kiện `overflow=reject-publish` nếu muốn tăng an toàn.
- **Không có proof chạy Maven/Java trên máy tác giả**; người học cần biên dịch, chạy và quan sát trong test environment của chính mình.
- **Không sử dụng source queue làm archive**: after consumer ACK, Ready=0 là hợp lý dù replica files còn.

## 15. Các bước Java lab, kỳ vọng và cách đối soát

### 15.1 Setup sau khi cluster có 3 nodes

Chạy từ thư mục Maven `quorum-majority-lab`:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=setup

docker exec lab-qq008-1 \
  rabbitmq-queues quorum_status --vhost / \
  lab.quorum.008.orders.q
```

Nếu queue đã tồn tại với x-arguments khác (ví dụ từ UI tạo mà **quên DLX arguments**), chương trình có thể nhận `406 PRECONDITION_FAILED`. Không xóa queue production; dùng vhost/name test mới hoặc đảm bảo khai báo topology tương đương trước khi chạy.

### 15.2 Publish confirmed trong 3/3 khỏe

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args="publish evt-qq008-001 order-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=inspect
```

Kỳ vọng:

```text
PUBLISH CONFIRMED eventId=evt-qq008-001
lab.quorum.008.orders.q Ready=1
```

Nếu còn backlog khác hoặc consumer khác đang chạy, Ready không nhất thiết bằng 1. Confirm ACK nghĩa broker nhận message theo quorum semantics, **chưa** nghĩa business job đã tạo.

### 15.3 Dedupe sau DB COMMIT

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=consume-once
```

Kỳ vọng:

```text
DELIVERY messageId=evt-qq008-001 redelivered=false
DB COMMIT/dedupe OK, business effect new=true
CONSUMER ACK after DB commit.
```

Lặp publish **cùng event ID/order ID** rồi nhận tiếp:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args="publish evt-qq008-001 order-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=consume-once
```

Kỳ vọng `business effect new=false`; H2 vẫn có **một** business job cho `evt-qq008-001`.

### 15.4 Crash sau COMMIT nhưng trước ACK

Để minh họa redelivery do consumer crash (không cần phá broker):

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args="publish evt-qq008-hold-001 order-hold-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=consume-hold
```

Khi console in:

```text
DB COMMIT/dedupe OK, business effect new=true
AFTER DB COMMIT, BEFORE RabbitMQ ACK.
Ctrl+C now for crash simulation; or press Enter to ACK.
```

**Nhấn Ctrl+C** khi chương trình đang chờ, không nhấn Enter. Khi broker nhận ra connection/channel đã đóng, delivery chưa ACK được đưa lại Ready, rồi nhận tiếp:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=consume-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args=inspect
```

Kỳ vọng `redelivered=true` và `business effect new=false`; không có job thứ hai. Nếu terminal không tương tác, `System.in.read()` có thể ném exception trước ACK — điều đó tạo redelivery theo ý nghĩa tương tự, nhưng cần xem Ready/Unacked để chắc chắn.

### 15.5 Cùng một confirmed message tồn tại qua một failure

Tạo event khác và **không consume ngay**:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.QuorumMajorityLab \
  -Dexec.args="publish evt-qq008-survive-001 order-survive-001"
```

Ghi lại `PUBLISH CONFIRMED`. Sau đó thực hiện `docker stop lab-qq008-3` khi hai nodes khác còn khỏe, xem `quorum_status`; khi ổn định, chạy `consume-once` và xác nhận event được xử lý. **Không** tuyên bố một kết quả cụ thể khi toàn cluster đang thiếu quorum; chỉ thực hành nhận sau majority được xác minh.

### 15.6 Khi mất 2/3, không coi publish timeout là “không có message”

Nếu sau khi stop qq3 và qq2 mà bạn cố publish một event `evt-qq008-uncertain-001`:

- Java có thể không nhận confirm đúng hạn, nhận NACK, hoặc connection/channel error.
- Đó là **bằng chứng không thể xác nhận** lần publish, **không** là bằng chứng queue chưa từng commit event.
- Không tự động tạo `evt-qq008-uncertain-002` cho **cùng logical event** khi retry sau recovery.
- Chỉ khi majority phục hồi, kiểm tra eventId trong inbox/broker/producer outbox và retry eventId **ổn định**; consumer idempotency chặn side effects trùng.

**Để giữ lab an toàn và không bị treo:** việc publish trong lúc quorum unavailable là tùy chọn. Dừng ở `quorum_status`/node logs cũng đủ để chứng minh sự khác nhau giữa node alive và queue unavailable.

### 15.7 Windows PowerShell commands

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.QuorumMajorityLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.QuorumMajorityLab" "-Dexec.args=publish evt-qq008-001 order-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.QuorumMajorityLab" "-Dexec.args=consume-once"

mvn -q compile exec:java "-Dexec.mainClass=demo.QuorumMajorityLab" "-Dexec.args=inspect"

docker exec lab-qq008-1 rabbitmq-queues quorum_status --vhost / lab.quorum.008.orders.q
```

Không dùng dấu `\` nối dòng Bash trong PowerShell; chạy mỗi command trên một dòng. Tài khoản AMQP lab mặc định là `lab/labpass` qua `127.0.0.1:5678`; production phải truyền credentials qua environment/secret store, không dùng mật khẩu mẫu.

### 15.8 Bảng nghiệm thu

| Kịch bản | Raft majority | Publisher outcome | Consumer/DB outcome | Điều chứng minh |
|---|---|---|---|---|
| 3/3 healthy | Có | CONFIRMED | Chưa consume | Broker đã nhận, không tự nói nghiệp vụ xong. |
| Stop 1 member | 2/3 còn | Có thể confirmed sau election | Có thể tiếp tục | Một failure được chịu đựng khi hai members còn liên lạc. |
| Stop 2 members | **1/3 không đủ** | Không thể đảm bảo normal confirms | Deliveries có thể dừng | Node/disk tồn tại nhưng queue unavailable. |
| Start lại 1 member | 2/3 | Phục hồi sau election | Có thể tiếp tục | Không cần tự xóa queue để có majority. |
| Start lại đủ 3 | Có | Bình thường | Business effects tiếp tục | Replicas bắt kịp leader. |
| Crash consumer sau COMMIT | Raft vẫn khỏe | Event đã confirmed | Redelivery dedupe → ACK | At-least-once không có nghĩa double business effect. |
| Publish timeout | Có thể thay đổi theo failure window | UNKNOWN | Chỉ đối soát sau recovery | Không suy message chắc chắn mất. |

## 16. Spring AMQP: khai báo quorum queue và xử lý failover

Spring AMQP cung cấp `QueueBuilder`, `RabbitTemplate` và listener containers. Nhưng **quorum majority không làm việc cho publisher/consumer thay ứng dụng**: cần confirms, manual ACK đúng thời điểm và idempotent DB writes.

### 16.1 Topology và listener factory

Ví dụ dùng **queue tên riêng** `lab.quorum.008.spring.q` để không redeclare nguồn Java lab với x-arguments khác:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QuorumSpringConfiguration {

    @Bean
    Queue springQuorumQueue() {
        return QueueBuilder
                .durable("lab.quorum.008.spring.q")
                .quorum()
                .build();
    }

    @Bean("quorumManualFactory")
    SimpleRabbitListenerContainerFactory consumerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();

        f.setConnectionFactory(connectionFactory);
        f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        f.setPrefetchCount(10);
        f.setConcurrentConsumers(2);
        return f;
    }
}
```

**Lưu ý:** mặc định quorum queue group size thường 3 nếu cluster đủ điều kiện; có thể thêm queue arguments phù hợp khi **tạo mới**, nhưng phải xác minh actual member placement. `prefetch=10` và concurrency=2 chỉ là số lab, cần sizing theo DB/CPU/memory và failure recovery. Không cấu hình **global QoS prefetch** cho quorum queue; dùng per-consumer prefetch.

### 16.2 Listener dùng service transaction và manual ACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Component
class QuorumOrderListener {

    private final OrderEventDecoder decoder;
    private final OrderInboxService service;

    QuorumOrderListener(
            OrderEventDecoder decoder,
            OrderInboxService service) {

        this.decoder = decoder;
        this.service = service;
    }

    @RabbitListener(
        queues="lab.quorum.008.spring.q",
        containerFactory="quorumManualFactory")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag =
                message.getMessageProperties().getDeliveryTag();

        try {
            OrderEvent event = decoder.validate(
                    message.getBody(),
                    message.getMessageProperties().getMessageId());

            // @Transactional ở BEAN khác:
            // insert inbox + update business cùng DB transaction.
            service.processOnce(event);

            // DB COMMIT thành công trước basicAck.
            channel.basicAck(tag, false);

        } catch (PermanentOrderException bad) {
            // Cần DLX/quarantine topology nếu muốn giữ message.
            channel.basicReject(tag, false);

        } catch (DataAccessException transientDb) {
            // DEMO: một lần requeue; production cần
            // bounded retry/backoff/circuit breaker.
            channel.basicNack(tag, false, true);
        }
    }
}
```

`OrderEventDecoder`, `OrderEvent`, `OrderInboxService` và `PermanentOrderException` là **types ứng dụng cần định nghĩa**. Đây là skeleton, chưa phải project Spring Boot standalone. Đặc biệt, vì queue Spring demo **chưa khai báo DLX**, `basicReject(tag,false)` có thể **drop message**; phải provision DLX/DLQ qua policy hoặc queue arguments trước khi bật permanent rejection trong production.

**Không dùng `@Transactional` trên method tự gọi `this.processOnce()` rồi nghĩ Spring proxy đã quản lý transaction.** Gọi một **bean service riêng** có transaction manager đúng để COMMIT trước khi listener ACK. Consumer DB commit/ACK outcome có thể ambiguous sau network reset; dedupe vẫn bắt buộc.

### 16.3 Publisher confirms với `CorrelationData`

```java
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

CachingConnectionFactory cf = new CachingConnectionFactory(
        "127.0.0.1", 5678);
cf.setUsername("lab");
cf.setPassword("labpass");
cf.setPublisherConfirmType(
        CachingConnectionFactory.ConfirmType.CORRELATED);
cf.setPublisherReturns(true);

RabbitTemplate template = new RabbitTemplate(cf);
template.setMandatory(true);

String eventId = "evt-spring-008-001";
CorrelationData correlation = new CorrelationData(eventId);

template.convertAndSend(
        "",
        "lab.quorum.008.spring.q",
        "{\"eventId\":\"evt-spring-008-001\"}",
        message -> {
            message.getMessageProperties()
                    .setMessageId(eventId);
            message.getMessageProperties()
                    .setDeliveryMode(
                        MessageDeliveryMode.PERSISTENT);
            return message;
        },
        correlation);

try {
    CorrelationData.Confirm confirm =
            correlation.getFuture().get(
                5, TimeUnit.SECONDS);

    if (confirm.isAck()
            && correlation.getReturned() == null) {
        System.out.println("BROKER CONFIRMED " + eventId);
    } else {
        System.err.println(
                "NACK or unroutable: " + eventId);
    }

} catch (Exception timeoutOrDisconnected) {
    // Không chắc broker chưa commit: UNKNOWN.
    System.err.println(
            "UNKNOWN publish outcome: " + eventId);
}
```

Đây là **đoạn API minh họa** trong Spring configuration/application code, không phải class hoàn chỉnh. Production cần timeout, error classification, bounded outstanding confirmations, connection recovery, TLS/secrets và publisher outbox nếu event phát sinh từ DB transaction. `CorrelationData.getReturned()` giúp nhận biết mandatory return, không dùng confirm ACK đơn lẻ để khẳng định routing thành công.

### 16.4 Connection recovery không khôi phục sự thật về outstanding publish

Nếu connection đứt lúc đang đợi confirm, Spring/RabbitMQ client có thể thiết lập connection/channel mới, nhưng nó **không thể xác định chắc** publish cũ đã majority-committed hay chưa chỉ từ việc reconnect thành công. Giữ stable event ID/payload, ghi outcome UNKNOWN và cho retry idempotent.

**Không nhầm Spring `AcknowledgeMode.AUTO` với RabbitMQ `autoAck=true`:** Spring AUTO thường settle sau listener trả về thành công, còn Java Client autoAck=true cho broker settle ngay khi delivery, không đợi DB COMMIT.

## 17. Monitoring, SLO và cảnh báo khi gần mất quorum

### 17.1 Metric khuyến nghị

| Metric / tín hiệu | Dùng để theo dõi |
|---|---|
| `queue_quorum_member_count` | Tổng voting members cấu hình của **mỗi queue**. |
| `queue_quorum_online_members` | Số members available/reachable hiện tại. |
| `queue_has_quorum` / `queue_leader_known` | Khả năng phục vụ operations cần consensus. |
| `queue_leader_elections_total` | Mức độ leader churn. |
| `queue_replica_lag` | Follower chậm, catch-up backlog, disk/net pressure. |
| `publisher_confirm_ack_total` / `nack_total` | Tỷ lệ broker xác nhận hoặc từ chối publish. |
| `publisher_confirm_unknown_total` | Timeouts/outstanding publishes chưa biết outcome. |
| `publisher_confirm_latency_seconds` | Độ trễ replication/quorum confirmation. |
| `consumer_redelivery_total` | Failover/crash/requeue và duplicate risk. |
| `consumer_ack_latency_seconds` | Thời gian từ delivery tới DB commit+ACK. |
| `business_inbox_duplicate_suppressed_total` | Consumer đã chống tác dụng phụ trùng. |
| `queue_messages_ready` / `unacked` | Backlog, không thay cho quorum health. |
| `node_disk_alarm` / `node_memory_alarm` | Quorum còn nhưng publisher bị flow control/block. |
| `queue_quorum_critical_nodes` | Node dừng thêm sẽ làm queue mất majority. |
| `quorum_dlx_pending_total` | Nếu dùng at-least-once dead-letter, pending transfer giữ ở source. |

**Các tên metric trên là khuyến nghị cho dashboard/application exporters**, không khẳng định RabbitMQ phát sẵn toàn bộ series với đúng tên. Xác minh metric names thực từ plugin Prometheus/Management theo RabbitMQ version và tạo derived health metrics từ quorum_status khi cần. Đừng đặt event ID làm label Prometheus vì cardinality cao.

### 17.2 Alert nên phân hai mức

- **Degraded / quorum-critical:** queue 3 members còn 2 online; đang phục vụ nhưng **không còn chịu thêm một failure**. Alert cảnh báo và chặn rolling restart tiếp.
- **Unavailable / quorum lost:** online/reachable members nhỏ hơn quorum hoặc leader không thể phục vụ kéo dài. Alert sự cố quan trọng và khởi động runbook phục hồi member/network.
- **Confirm UNKNOWN tăng** mà queue có quorum: có thể do network/client routing/disk pressure; không chỉ nhắm vào Raft consensus.
- **Consumer redelivery tăng sau election:** chưa chắc business duplicate nếu inbox đúng, nhưng cần đối soát và capacity.
- **Disk/free alarm:** có thể làm queue không serve dù đủ majority; monitor song song.

### 17.3 SLO: đo từ ứng dụng, không chỉ từ queue metrics

SLO cho `order.created` nên bao:

1. Producer DB event commit → publisher confirm ACK latency.
2. Publisher UNKNOWN/NACK fraction theo thời gian.
3. Queue delivery/consumer ACK latency sau election/failover.
4. Consumer DB transaction success và duplicate suppression.
5. Tổng end-to-end **business order accepted/processed** latency.
6. Alert theo độ tuổi Oldest Ready/Unacked và outbox pending.

**Còn dữ liệu không có nghĩa SLO đạt.** Một queue bảo vệ message rất tốt nhưng unavailable 30 phút vẫn làm workflow bị gián đoạn; cần đo cả **safety** lẫn **availability/recovery time**.

### 17.4 Readiness gates cho automation

Một deployment controller không nên thấy **cluster 3/3 Running** rồi stop hai nodes cùng lúc vì chỉ so node health. Một readiness gate tốt kiểm tra:

- Mỗi critical quorum queue có healthy majority.
- Node định stop **không quorum-critical** ở thời điểm preflight.
- Member placement và AZ đang đủ dự phòng.
- Các queues leader/online members ổn sau lần restart trước.
- Disk/RAM alarms không làm cluster fragile.
- Khepri metadata/cluster operations theo đúng phiên bản.
- Producer confirms và consumer delivery metrics đã phục hồi.

**Không có check nào loại bỏ hoàn toàn race**: tình trạng có thể đổi sau preflight, nên bảo trì cần health monitoring liên tục và rollback plan.

## 18. Bảng tình huống và chẩn đoán nhanh

| Triệu chứng | Có thể vì sao? | Hướng điều tra/hành động |
|---|---|---|
| `rabbitmq-diagnostics ping` thành công nhưng queue không publish | Node alive nhưng queue mất leader/majority, hoặc bị disk alarm. | `quorum_status`, cluster partition logs, disk alarms, không coi TCP health là queue health. |
| Quorum queue 3 members còn 1 online nhưng file WAL vẫn có | Data persistence trên minority không đủ quorum 2/3. | Khôi phục member gốc/network, không force-promote. |
| Cluster năm node còn bốn Running nhưng queue unavailable | Queue chỉ có ba members; hai members của nó offline. | Đọc member placement từng queue, không đếm cluster nodes. |
| Queue 3 members mất một follower nhưng vẫn confirmed publishes | Majority 2/3 còn hoạt động. | Giám sát quorum-critical, phục hồi follower trước maintenance tiếp. |
| Stop leader, client confirm latency tăng một lúc | Raft leader election + routing tới leader mới. | Retry/backoff, publisher confirms, đo election duration. |
| Publisher confirm timeout, nhưng consumer sau đó nhận event | Confirm response thất lạc sau majority commit. | Outcome UNKNOWN, stable event ID/inbox dedupe. |
| Publisher retry với ID mới gây double side effect | Không giữ logical event ID qua retry. | Producer outbox/ID ổn định, consumer unique inbox. |
| Consumer ACK gửi rồi vẫn redeliver sau failover | ACK lost hoặc chưa settle trước leader change. | ACK sau DB COMMIT, idempotent consumer, không dùng delivery tag làm ID. |
| Minority node còn Management UI hoạt động | Management process node vẫn sống, Raft queue unavailable. | Kiểm tra quorum_status từ nhiều nodes và application confirmation. |
| Network phân vùng 1+1+1, không bên nào phục vụ | Không bên nào có majority=2 trong group 3. | Khôi phục inter-node connectivity, không tạo ba leaders. |
| 3/3 Running nhưng publisher blocked | Disk/memory alarms, flow control, queue limit, latency. | Resource metrics, alarms, confirms, bindings. |
| Queue Ready=0 mà nghiệp vụ chưa xong | Unacked, dead-letter, publisher chưa confirm hoặc consumer ACK quá sớm. | Đối soát DB/outbox/Unacked/DLQ, không chỉ Ready. |
| `rabbitmq-queues quorum_status` timeout | Partition, metadata unavailability, node load, CLI connectivity. | Node logs/cluster_status, thử từ member khác, không xóa queue. |
| Dừng node thứ hai gây outage dù cluster có nhiều nodes | Quorum-critical member bị dừng khi group chỉ còn 2/3. | Readiness gate và tuần tự hóa rolling maintenance. |
| Thêm node thứ sáu vào cluster, queue vẫn ba members | Membership không tự động grow. | Dùng member management/CMR được hỗ trợ **khi có quorum**. |
| `add_member` không cứu được queue đã mất majority | Membership change cũng cần consensus. | Phục hồi voting member gốc hoặc DR được hỗ trợ. |
| Queue đã có `x-queue-type=classic`, redeclare quorum lỗi `406` | Queue type immutable/equivalence check. | Tạo queue mới/migration, không sửa bằng cách xóa production. |
| Quorum default group size=3 nhưng lab chỉ có một node | Queue không thực sự có ba members, hoặc declare không đủ nodes. | Tạo cluster đủ nodes trước, kiểm tra quorum_status. |
| Docker restart xong dữ liệu biến mất | Volume không persist, `down -v`/remove volume, hoặc sai hostname/node name. | Kiểm tra persistent volumes và node identity, tránh xóa. |
| Queue deleted rồi file segment vẫn còn trên disk | Compaction/cleanup không tức thì; metadata khác Ready. | Không suy “message còn phục hồi được”, theo docs backup/retention. |
| Dead letters biến mất khi DLX target down | Source DLX at-most-once, target/binding sai hoặc không có policy. | Kiểm tra DLX, quorum at-least-once prerequisites, target capacity. |
| `delivery_limit` tăng sau consumer crashes | Quorum poison handling có giới hạn failed deliveries. | Kiểm tra RabbitMQ version, prefetch và `x-death`; chưa chắc payload hỏng. |
| 4.3 NACK requeue liên tục nhưng delivery-limit không tăng | 4.3 thay đổi failed-delivery counting của `basic.nack(requeue=true)`. | Bounded app retry; phân biệt `basic.reject` và native delayed retry. |
| Force recovery từ 1/3 replica có thể mất confirmed messages | Replica lẻ có thể thiếu committed log/new ACK state. | Không force, ưu tiên phục hồi quorum và đánh giá DR/data loss. |
| Confirm ACK nhưng consumer không nhận được do outage | Message safe chưa đồng nghĩa queue currently available. | Khôi phục quorum; sau đó delivery/consumer health. |
| Quorum status khỏe nhưng external API fail | Queue không kiểm soát DB/API bên ngoài. | Circuit breaker, inbox/outbox, downstream SLO. |

### 18.1 Sơ đồ phân loại “còn dữ liệu” hay “còn phục vụ?”

```mermaid
flowchart TD
    A["Có file replica trên disk"] --> B{"Raft queue majority reachable?"}
    B -->|"Không"| C["Data fragments vẫn có\nnhưng queue UNAVAILABLE"]
    C --> D["Khôi phục member/network\nhoặc DR nếu mất vĩnh viễn"]
    B -->|"Có"| E{"Leader elected và resources đủ?"}
    E -->|"Không"| F["Tạm delay election\nhoặc disk/memory/route issue"]
    E -->|"Có"| G["Queue có thể SERVE operations"]
    G --> H{"Publisher confirm ACK?"}
    H -->|"Không / timeout"| I["Outcome UNKNOWN\nstable ID + reconciliation"]
    H -->|"Có"| J["Broker đã confirmed\nconsumer vẫn phải xử lý"]
    J --> K["DB COMMIT, consumer ACK\nidempotent redelivery"]
```

## 19. Bài tập vận dụng và tiêu chí PASS

### Bài tập A — Majority math

Tính quorum và tối đa member failures mà vẫn giữ queue available cho `N=1,2,3,4,5,7`. Giải thích vì sao nhóm 4 không chịu được hai failures.

**PASS:** công thức `floor(N/2)+1` và bảng 3/5/7 phù hợp, không chỉ nói “càng nhiều replicas càng tốt”.

### Bài tập B — Cụm năm node, queue ba members

Cluster nodes A,B,C,D,E đều Running. `orders.q` có members A,B,C; B,C mất mạng, còn A,D,E Running. `reports.q` có members A,D,E và cả ba reach nhau.

1. Queue nào available?
2. Vì sao cluster `Running=3/5` không đủ kết luận?
3. Nếu member C quay lại và connect được A, điều gì thay đổi?
4. Những CLI nào cần dùng?

**PASS:** `orders.q` mất majority, `reports.q` còn 3/3; xác nhận theo per-queue membership.

### Bài tập C — Partition 2+1

Queue ba members, leader ban đầu ở phía một member, hai followers liên lạc được với nhau.

1. Side nào có thể bầu leader mới?
2. Có gap availability nào trong lúc election?
3. Minority side có thể tiếp tục deliver vì còn disk không?
4. Publish in-flight timeout có được coi chắc chắn mất không?
5. Khi network heal, minority member phải làm gì?

**PASS:** majority side bầu leader, gap tạm thời, minority không tự serve, retry idempotent và catch-up.

### Bài tập D — 1+1+1: còn cả ba ổ đĩa

Tất cả node processes Running, mỗi node có Raft files nhưng không peer nào reach node khác.

1. Có quorum không?
2. Vì sao không để ba nodes đều làm leader?
3. Đường khôi phục an toàn là gì?
4. Health check process/TCP nói điều gì và không nói điều gì?

**PASS:** không có majority, không tự promote, khôi phục networking và xác minh quorum_status.

### Bài tập E — Publisher confirm ACK nhưng consumer chưa xử lý

Publisher nhận `basic.ack` cho E1, sau đó hai members chết trước consumer nhận.

1. E1 có thể còn được bảo vệ nhưng chưa phục vụ được không?
2. Khi đủ members quay lại, consumer sẽ làm gì?
3. Vì sao publisher confirm ACK không cho phép ghi business status PROCESSED?
4. Khi mất vĩnh viễn đa số thì guarantee giới hạn thế nào?

**PASS:** tách data safety/availability/business processing, nêu failure-model condition.

### Bài tập F — Lost confirm và duplicate

Publisher publish E2, broker majority-commits nhưng TCP reset trước khi publisher nhìn thấy confirm. Producer retry E2 với ID mới, consumer tạo hai business jobs.

1. Lỗi chính nằm ở đâu?
2. Sửa producer event ID contract như thế nào?
3. Consumer inbox nên có PK gì?
4. Làm sao phát hiện duplicate nếu `redelivered=false` ở lần publish thứ hai?

**PASS:** giữ cùng logical event ID khi retry và dedupe ở DB, không dùng delivery tag/redelivered làm business identity.

### Bài tập G — Consumer ACK lost

Consumer đã DB COMMIT E3 rồi bị kill trước ACK, message redeliver sau election.

1. Có nghĩa RabbitMQ đã đánh mất E3 không?
2. Tại sao consumer phải ACK sau COMMIT?
3. Redelivery có thể có tag giống lần đầu không?
4. Viết pseudocode inbox transaction theo event ID.

**PASS:** đúng at-least-once; unique inbox+effect transaction, ACK delivery mới sau dedupe.

### Bài tập H — Stop node thứ hai khi group 2/3

Một rolling upgrade pipeline nhìn thấy cluster status tốt và chuẩn bị stop qq2, nhưng qq3 vẫn offline sau lần upgrade trước.

1. Bước guardrail còn thiếu là gì?
2. Health check command nào có thể cảnh báo quorum-critical?
3. Sau khi qq3 quay lại, cần quan sát gì trước khi tiếp tục?
4. Tại sao không bật hai deploy jobs chạy song song?

**PASS:** chờ 3/3 healthy và follower catch-up; preflight per queue + quorum-critical.

### Bài tập I — Data còn nhưng không thể khôi phục quorum

Hai trong ba members bị phá hủy disk vĩnh viễn; node còn lại có volume local.

1. Có thể chứng minh nó giữ toàn bộ confirmed data không?
2. Có thể `add_member` hai nodes trống để phục hồi an toàn ngay không?
3. Những nguồn cần dùng để DR/reconcile?
4. Khi nào force delete/recreate queue có thể được xem xét?
5. Viết kế hoạch approvals, audit và replay từ outbox.

**PASS:** không hứa zero-loss từ minority replica, xem destructive operations là last resort.

### Bài tập J — Build lab an toàn

Tạo cluster Compose ba nodes **mới**, quorum queue 3 members, thực hiện:

- 3/3: publisher confirm và nhận một message.
- 2/3: stop một follower, xem quorum_status và confirm khi ổn định.
- 1/3: stop member thứ hai **chỉ trong lab**, ghi node ping vs queue unavailability.
- Restore: start member thứ hai rồi member cuối, kiểm tra catch-up.
- So sánh trạng thái H2 inbox và broker Ready/Unacked.

**PASS:** phục hồi hoạt động mà **không purge/delete/reset node**; diễn giải data existence vs availability chính xác.

### Bài tập K — Disaster recovery trên business-critical queue

Một payment event publisher-confirmed nhưng queue mất majority và provider payment API có status UNKNOWN.

Hãy thiết kế thứ tự xử lý:

1. Phục hồi quorum/network/broker metadata.
2. Không gửi payment event với ID mới vì RabbitMQ unavailable.
3. Đối soát publisher outbox/confirmed events và consumer inbox.
4. Query provider status bằng idempotency key.
5. Quyết định retry/compensation/manual escalation theo contract.

**PASS:** kết hợp an toàn Raft với **idempotency/reconciliation nghiệp vụ**, không xem broker quorum là đủ để tránh double-charge.

### Mẫu biên bản nghiệm thu

```text
Thời gian:
RabbitMQ version (4.2 / 4.3 / 4.4 / khác):
Cluster nodes / running nodes:
Vhost và quorum queue:
Configured queue members + leader:
Members reachable trước / sau:
Majority required:
Raft leader election/logs:
Publisher eventId / messageId:
Publisher confirm ACK / NACK / UNKNOWN:
Consumer delivery/ACK/redelivered:
Business DB COMMIT / inbox marker:
Ready / Unacked / DLQ:
Disk/RAM alarms:
Quorum-critical check:
Node/network failure được mô phỏng:
Nơi còn local Raft files:
Queue actually available? evidence:
Khi phục hồi: catch-up/election time:
Replay/duplicate reconciliation:
Mọi destructive action? (phải là không trong lab):
PASS / FAIL / uncertainty:
```

## 20. Tự kiểm tra kiến thức

1. Majority của một quorum queue có ba members là bao nhiêu?
2. Majority của năm members là bao nhiêu?
3. Hai members có chịu được lỗi một node mà vẫn serve không?
4. Bốn members có thể chịu hai failures không?
5. Bảy members cần bao nhiêu votes để hoạt động?
6. Majority tính theo cluster nodes hay voting members của chính queue?
7. Một cluster 7 node có bảo đảm mỗi quorum queue 7 replicas không?
8. Vì sao queue có file Raft log trên disk vẫn unavailable?
9. Còn WAL/snapshot có chứng minh message đã committed không?
10. Một follower chậm có được tự thành leader khi không có majority không?
11. Tại sao Raft không cho minority branch tiếp tục writes?
12. Phân vùng 2+1 của nhóm 3: phía nào có thể elect leader?
13. Phân vùng 1+1+1 của nhóm 3: có bên nào có quorum không?
14. Mất follower nhưng còn 2/3 có luôn zero latency impact không?
15. Mất leader nhưng còn 2 followers, chuyện gì xảy ra?
16. Publisher confirm ACK xác nhận điều gì?
17. Publisher confirm timeout có chứng minh message chưa enqueue không?
18. NACK và UNKNOWN publish có khác nhau không?
19. Vì sao retry publish phải giữ event ID?
20. Consumer đang Unacked khi leader failover có thể redeliver không?
21. Delivery tag có thể dùng làm idempotency key xuyên channels không?
22. `redelivered=false` có chứng minh producer chưa từng gửi trùng không?
23. DB COMMIT rồi mất consumer ACK gây hậu quả gì?
24. Consumer inbox cần nằm transaction như thế nào với business effect?
25. RabbitMQ TCP connection up có bảo đảm queue có quorum không?
26. Management UI node healthy có chứng minh quorum queue serve không?
27. `cluster_status` đủ để biết majority của mọi queue không?
28. CLI nào cho leader và members của một quorum queue?
29. CLI nào cảnh báo node sắp stop là quorum-critical?
30. Vì sao không stop node thứ hai khi queue ba members còn 2/3?
31. Thêm node cluster có tự tăng member count của mọi queue không?
32. `add_member` có thể dùng khi đã mất majority mà không cần recovery không?
33. Có nên dùng `rabbitmqctl reset` để sửa một member còn dữ liệu khi outage không?
34. Quorum queue có phải backup/immutable archive không?
35. Vì sao force recovery từ một minority replica có thể gây data loss?
36. Disk alarms có thể làm queue không phục vụ dù có majority không?
37. RabbitMQ 4.3 còn các partition handling strategies kiểu Mnesia trước đây không?
38. RabbitMQ 4.3 cluster metadata có dựa trên Khepri không?
39. Quorum default group size phổ biến là bao nhiêu?
40. Thêm một member thứ tư vào nhóm ba có tăng tolerated failures lên hai không?
41. Vì sao placement qua AZ/host quan trọng?
42. Publisher confirm có chứng minh consumer DB COMMIT không?
43. Consumer ACK có atomic với database COMMIT không?
44. Quorum queue mặc định có đảm bảo dead letter tới DLQ at-least-once không?
45. Khi nào quorum at-least-once DLX giúp tăng safety, và có thể duplicate không?
46. Quorum mất majority có thể tự “sửa” bằng tăng client timeout mãi không?
47. Ready=0 có chứng minh mọi business effects hoàn tất không?
48. Nếu leader thay đổi, followers quay lại phải làm gì?
49. Khi nào chỉ còn data nhưng không còn khả năng phục vụ?
50. Nguyên tắc an toàn quan trọng nhất khi mất majority là gì?

**Đáp án gợi ý:** (1) 2. (2) 3. (3) Không. (4) Không, majority 3/4. (5) 4. (6) Queue members. (7) Không. (8) Thiếu majority/leader hoặc resource issues. (9) Không, có thể uncommitted entry. (10) Không. (11) Để tránh lịch sử committed writes mâu thuẫn. (12) Phía hai members. (13) Không. (14) Không, replication/network/leader election có thể delay. (15) Election leader mới trên majority, gián đoạn ngắn. (16) Broker Raft đã confirm publish theo semantics. (17) Không, UNKNOWN. (18) Có. (19) Dedupe same logical event. (20) Có. (21) Không, tag per channel. (22) Không. (23) Redelivery, cần idempotency. (24) Cùng transaction. (25) Không. (26) Không. (27) Không. (28) `rabbitmq-queues quorum_status`. (29) `rabbitmq-diagnostics check_if_node_is_quorum_critical` hoặc `rabbitmq-queues check_if_node_is_quorum_critical` theo version. (30) Sẽ còn 1/3, mất quorum. (31) Không, trừ member management/reconciliation được bật. (32) Không, membership change cần quorum. (33) Không. (34) Không. (35) Có thể thiếu committed state mới. (36) Có. (37) Không, loại bỏ từ 4.3. (38) Có. (39) 3. (40) Không. (41) Tránh một failure domain lấy đi nhiều members. (42) Không. (43) Không. (44) Không mặc định. (45) Quorum source + strategy/overflow prerequisites, vẫn có thể duplicate. (46) Không. (47) Không. (48) Catch up theo leader/committed log. (49) Khi còn local disk nhưng không có reachable majority/leader. (50) Phục hồi member/network và bảo vệ data, không tự force-promote/delete/reset minority replica.

## 21. Tài liệu tham khảo

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — Raft, majority, safety/availability, leader election, membership, replica placement, publisher confirms, poison/delayed retry.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions) — partition effects, minority/majority, thay đổi Khepri và partition handling từ RabbitMQ 4.3.
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering) — node identities, inter-node connectivity, Erlang cookie, join cluster và caveats.
- [RabbitMQ — Clustering and Khepri](https://www.rabbitmq.com/docs/metadata-store/clustering) — metadata Raft store và manual cluster joining từ RabbitMQ 4.1.
- [RabbitMQ — Reliability and Data Safety](https://www.rabbitmq.com/docs/reliability) — message loss/failure model và queue replication.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — publish confirm vs consumer ack, redelivery và unknown outcomes.
- [RabbitMQ — Rabbitmq-Queues CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8) — `quorum_status`, `add_member`/`delete_member`, quorum-critical health check.
- [RabbitMQ — Rabbitmqctl CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8) — `list_queues`, `list_unresponsive_queues`, cluster/node commands.
- [RabbitMQ — Rabbitmq-Diagnostics CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8) — cluster_status và health checks.
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade) — rolling upgrades, node sequencing và safety checks.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring) — broker metrics, alarms, operational visibility.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — at-most-once vs quorum at-least-once dead letter safety.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — publish, confirms, manual ACK/NACK, channel recovery.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — Quorum QueueBuilder, listener modes, correlated publisher confirms.
- [Raft — The Raft Consensus Algorithm](https://raft.github.io/) — replicated log, election và consensus model.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — bảo vệ DB effect trước redelivery.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox) — giữ logical event khi publish outcome UNKNOWN.

> **Ghi nhớ:** **Quorum queue có thể còn dữ liệu trên disk nhưng không còn khả năng phục vụ khi mất đa số voting members của chính queue đó.** Ba replicas cần **hai** member reachable để elect leader/commit; một member minority không được tự phục vụ vì có thể phá consistency. Publisher confirms giúp phân biệt operations broker đã xác nhận, nhưng timeout vẫn là **UNKNOWN**; consumer có thể redeliver sau failover nên cần ACK sau DB COMMIT và idempotency. Khi mất majority, **khôi phục member/network và bảo vệ disk/log gốc** trước — không reset/delete/copy minority data để ép leader. Chỉ đánh giá DR/destructive recovery khi đa số **không thể** phục hồi và có phê duyệt về rủi ro mất dữ liệu.















