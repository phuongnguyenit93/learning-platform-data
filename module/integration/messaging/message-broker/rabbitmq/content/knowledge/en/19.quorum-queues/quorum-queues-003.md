# Đa số thành viên và điều kiện tiếp tục phục vụ của RabbitMQ quorum queue

## 1. Bài toán: một node hỏng, đơn hàng vẫn cần được xử lý

Một nền tảng thương mại điện tử dùng RabbitMQ để chuyển sự kiện `OrderPaid` từ **Order Service** sang **Billing Service**. Queue `orders.paid.qq` được cấu hình dạng **quorum queue**, có ba thành viên lưu bản sao dữ liệu trên ba RabbitMQ nodes:

- `rabbit@a` — đang giữ vai trò **leader**.
- `rabbit@b` — **follower**.
- `rabbit@c` — **follower**.

Khi máy A ngừng hoạt động, hệ thống có thể tiếp tục publish và consume được không? Nếu B cũng mất kết nối thì sao? Nếu một client vẫn kết nối TCP thành công đến C, liệu điều đó chứng minh queue còn hoạt động không?

Để trả lời, cần hiểu **quorum (đa số thành viên)**, cơ chế đồng thuận **Raft** và phân biệt tình trạng của **RabbitMQ cluster**, **replica group của một queue** và **client connection**.

Bài thuộc chương **Quorum queue**, chủ đề **“Đa số thành viên và điều kiện tiếp tục phục vụ”** trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module hướng tới xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing, Java và Spring AMQP, publisher confirms, consumer acknowledgements, retry/DLX, quorum queue, flow control, bảo mật và vận hành cụm.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Tính số thành viên tối thiểu cần online cho group 1, 3, 5, 7.
2. Phân biệt **quorum queue members** với tổng số RabbitMQ cluster nodes.
3. Giải thích leader, followers, Raft log, commit và publisher confirm.
4. Dự đoán kết quả **mất follower**, **mất leader**, **network partition** và **mất đa số**.
5. Nêu những điều kiện ngoài majority cần để phục vụ thật: leader election, storage, network, permissions, metadata, client recovery.
6. Lựa chọn replica group size, placement qua failure domains, kế hoạch bảo trì rolling.
7. Viết publisher Java dùng confirms và consumer manual ACK an toàn khi failover.
8. Khai báo quorum queue bằng Java/Spring AMQP, kiểm tra trạng thái qua CLI và Management UI.
9. Thiết kế thí nghiệm failover có giới hạn, đo publisher confirm latency, message loss, duplicate và recovery time.
10. Không đánh đồng quorum durability với business exactly-once hoặc service availability tuyệt đối.

> **Ngữ cảnh phiên bản:** Khái niệm majority/Raft áp dụng cho quorum queues qua nhiều phiên bản. RabbitMQ 4.3+ dùng Khepri cho metadata cluster; RabbitMQ 4.4 bổ sung cơ chế đặt quorum members theo availability zone có cấu hình. Cần đối chiếu broker version thực tế trước khi áp các tham số hoặc cách vận hành phụ thuộc phiên bản.

## 2. Mô hình tư duy: một queue là một nhóm Raft riêng

### 2.1. Ba lớp phải tách biệt

```mermaid
flowchart TB
    C["RabbitMQ cluster: 5 nodes<br/>rabbit@a, @b, @c, @d, @e"]
    C --> Q1["orders.paid.qq<br/>3 members: A, B, C"]
    C --> Q2["billing.retry.qq<br/>3 members: C, D, E"]
    C --> Q3["audit.events.qq<br/>5 members: A, B, C, D, E"]
    Q1 --> L1["Leader A<br/>Followers B,C"]
    Q2 --> L2["Leader D<br/>Followers C,E"]
    Q3 --> L3["Leader B<br/>Followers A,C,D,E"]
```

Một RabbitMQ **cluster có năm nodes** không có nghĩa **mọi quorum queue có năm replicas**. Mỗi queue có **nhóm thành viên được cấu hình riêng**, một leader và các followers. Có queue chỉ trải trên 3 nodes, queue khác trải trên 5 nodes.

Khi node A chết:

- `orders.paid.qq` mất leader và cần bầu leader mới từ B/C.
- `billing.retry.qq` không mất thành viên nào vì group của nó là C/D/E.
- `audit.events.qq` mất một follower; nếu B vẫn leader và còn bốn members liên lạc được, tiếp tục phục vụ.

Vì vậy, tính toán “cluster còn 4/5 nodes” là **không đủ** để biết một queue có tiếp tục hoạt động không.

### 2.2. Một quorum queue có một leader tại một thời điểm

Các thao tác thay đổi queue state được xử lý qua **leader**, rồi nhân bản log đến followers. Những thay đổi đó bao gồm:

- Message được enqueue sau publish và routing.
- Trạng thái delivery, consumer acknowledgement/requeue.
- Các cập nhật trạng thái của queue cần đồng thuận.

Followers không phải các bản queue độc lập để publisher tự ghi tùy ý. Chúng tham gia Raft log replication và có thể trở thành leader nếu election đáp ứng điều kiện.

### 2.3. “Client kết nối node bất kỳ” không có nghĩa queue thuộc node đó

AMQP 0-9-1 client có thể kết nối tới `rabbit@e`, dù `orders.paid.qq` có members trên A/B/C. RabbitMQ sẽ route các thao tác tới queue leader thích hợp.

Do đó:

- **Không bắt buộc client kết nối thẳng leader**.
- **Không bắt buộc queue có member tại node client kết nối**.
- Nhưng node client đang kết nối phải có khả năng giao tiếp với leader/cluster phù hợp.
- Khi leader đổi hoặc node gateway chết, client cần xử lý reconnection, channel recovery và những publish chưa confirmed.

```text
Publisher TCP connection → RabbitMQ node E
                           → queue leader A
                              ↘ follower B
                              ↘ follower C

Consumer TCP connection  → RabbitMQ node D
                           → leader A
                           → consumer deliveries
```

**Client connection up ≠ queue quorum healthy.** Load balancer cũng không thể chữa việc queue mất majority.

## 3. Công thức đa số: bao nhiêu thành viên mới đủ?

Gọi:

- `N` = **số thành viên được cấu hình** của một quorum queue.
- `Q` = số phiếu đa số cần có.
- `F` = số thành viên tối đa có thể hỏng mà vẫn còn đa số, giả định các thành viên còn lại liên lạc được.

Công thức:

\[
Q=\left\lfloor \frac{N}{2}\right\rfloor+1
\]

\[
F=N-Q
\]

**Không** sử dụng `N/2` làm threshold trong trường hợp N chẵn mà bỏ dấu làm tròn xuống. Đa số nghĩa là **hơn một nửa**.

### 3.1. Bảng tính

| Queue members N | Đa số Q cần | Có thể mất F | Ví dụ trạng thái |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Một node chết → queue không có member online |
| 2 | 2 | 0 | Một node chết → chỉ 1/2, không đạt |
| 3 | 2 | 1 | Còn 2/3 → tiếp tục nếu có leader |
| 4 | 3 | 1 | Còn 2/4 → không đạt |
| 5 | 3 | 2 | Còn 3/5 → tiếp tục nếu có leader |
| 6 | 4 | 2 | Còn 3/6 → không đạt |
| 7 | 4 | 3 | Còn 4/7 → tiếp tục nếu có leader |

**Lưu ý:** Những con số trên là khả năng chịu lỗi của *replica group*, không cam kết performance hay network availability. Một thành viên “online” nhưng bị cô lập hoặc không đáp ứng Raft replication thực tế có thể không đóng góp được vào đa số có khả năng hoạt động.

### 3.2. Vì sao thường chọn 3 hoặc 5 members?

- **3 members:** cần 2, chịu mất 1. Thường là điểm cân bằng giữa chi phí và HA.
- **5 members:** cần 3, chịu mất 2. Phù hợp nếu yêu cầu availability cao hơn và hạ tầng phân tán failure domains đủ tốt.
- **2 members:** cần cả 2, nên **không chịu được mất một node**; không phải phương án HA tốt.
- **4 members:** cần 3, chỉ chịu mất 1 như 3 members nhưng tốn thêm replica.
- **7 members:** chịu mất 3 nhưng tăng số bản sao, I/O và chi phí vận hành; cần benchmark thực tế.

RabbitMQ khuyến nghị **số thành viên lẻ**, kích thước mặc định thường là **3**, và không nên tăng số members vô hạn chỉ vì “càng nhiều càng an toàn”: replication/consensus có chi phí.

### 3.3. Không nhầm “bốn nodes còn sống trong cluster” với “hai members còn sống”

Giả sử cluster 5 nodes: A/B/C/D/E. Queue Q chỉ có 3 members A/B/C.

- A và B offline; C/D/E online.
- Cluster có **3/5 nodes đang chạy**.
- Nhưng queue Q chỉ có **1/3 members online**.
- Q **mất quorum**, dù số node cluster còn online trông như “đa số”.

Ngược lại, một node D không host Q bị ngắt thì Q có thể tiếp tục không cần election, dù client đang kết nối D phải reconnect.

### 3.4. Replica placement và failure domain

Đặt ba replicas trên ba nodes khác nhau nhưng cả ba nodes trong **một availability zone** vẫn dễ chết cùng lúc khi AZ mất điện.

```text
Không tốt:
  Member A → VM-1, AZ-1
  Member B → VM-2, AZ-1
  Member C → VM-3, AZ-1

Tốt hơn:
  Member A → AZ-1
  Member B → AZ-2
  Member C → AZ-3
```

Từ RabbitMQ 4.4, có thể cấu hình **AZ-aware member placement** qua node tags và placement tag; các bản cũ cần kiểm tra/điều phối placement bằng công cụ và quy trình riêng. Không dựa vào tên node là đủ để kết luận members thực sự nằm ở các AZ khác nhau.

## 4. Raft leader/follower và tính nhất quán

### 4.1. Từ publisher đến log được majority commit

```mermaid
sequenceDiagram
    participant P as Publisher
    participant GW as Broker gateway
    participant A as Leader A
    participant B as Follower B
    participant C as Follower C
    P->>GW: basic.publish(OrderPaid)
    GW->>A: Route publish
    A->>A: Append Raft log entry
    A->>B: Replicate entry
    B-->>A: Replica ACK
    Note over A,B: 2/3 member majority
    A->>A: Entry committed
    A-->>GW: Publisher confirm outcome
    GW-->>P: basic.ack confirm
    A-->>C: Catch-up khi C sẵn sàng
```

Hình minh họa một đường hợp lệ khi A và B tạo majority. Trình tự lưu/đồng bộ trên đĩa và các bước protocol cụ thể được RabbitMQ quản lý; đừng xây logic nghiệp vụ dựa vào chính xác số packet trong sơ đồ.

**Publisher confirms** là cơ chế giúp client biết publish đã được quorum queue xác nhận an toàn theo semantics của queue; chỉ gọi `basicPublish` mà không chờ confirm không tạo bảo đảm tương đương.

### 4.2. Majority giúp ngăn hai phía phân hoạch cùng ghi “sự thật” mâu thuẫn

Trong một queue có 3 members:

- Phía A chỉ có **1 member**.
- Phía B+C có **2 members**.
- Chỉ B+C đạt majority; khi có leader hợp lệ, bên đó mới có thể tiếp tục state changes.
- A bị cô lập **không** tự đóng vai queue leader độc lập chỉ vì nó từng là leader.

Đây là tính chất giúp bảo vệ **safety** trước split-brain: giao thức không cho hai nhóm không giao nhau cùng có đa số để commit hai lịch sử mâu thuẫn.

### 4.3. Majority có thể tồn tại nhưng phục vụ vẫn tạm dừng

Khi leader A bị mất:

1. B/C phát hiện leader không khả dụng.
2. Có một khoảng **election** không có leader được công nhận.
3. Trong lúc này publisher confirms có thể trễ/NACK/UNKNOWN; consumer deliveries mới có thể tạm dừng.
4. B hoặc C được bầu leader (đáp ứng Raft conditions).
5. Queue tiếp tục phát/nhận và followers catch up.

**Hai members online không có nghĩa không bao giờ có gián đoạn**. Majority là điều kiện cần để khôi phục/tiếp tục consensus, nhưng election, network, disk và client recovery làm xuất hiện một khoảng ngưng phục vụ.

### 4.4. Một follower lag không đồng nghĩa mất dữ liệu đã confirm

Nếu C offline ngắn hạn, A+B vẫn commit được; khi C quay lại, nó đồng bộ những log entries còn thiếu từ leader. Nếu C trở lại nhưng chưa catch up, chưa nên coi nó đã sẵn sàng làm leader theo mọi tình huống.

Không tự reset/destroy dữ liệu của C để “đồng bộ nhanh”; RabbitMQ/Raft quản lý log recovery. Nếu một node bị mất vĩnh viễn, cần quy trình membership replacement riêng.

## 5. Điều kiện để quorum queue tiếp tục phục vụ

**“Có đa số” là điều kiện cần của consensus, chưa phải checklist đầy đủ để ứng dụng publish/consume đạt SLA.**

Để queue tiếp tục phục vụ hữu ích, cần đồng thời:

1. **Majority của queue members online và kết nối được với nhau.**
2. Có **leader hợp lệ** hoặc có thể bầu leader mới từ các members còn đủ điều kiện.
3. Leader và members có **storage, CPU, memory, mạng inter-node** đủ để ghi/replicate các log entries cần thiết.
4. RabbitMQ node gateway và client có thể **route request** đến leader.
5. **Broker cluster metadata** và routing definitions sẵn sàng theo semantics phiên bản (RabbitMQ 4.3+ có Khepri Raft metadata store).
6. Publisher có **write permission**, exchange tồn tại, binding phù hợp, queue không bị deleted.
7. Không bị **resource alarms**, disk failure, flow control hoặc quota khiến publish bị blocked/rejected.
8. Consumer đã đăng ký hợp lệ, có credit/prefetch, handler làm việc, ACK đúng semantics.
9. Client biết xử lý **leader election, disconnects, publisher confirms trễ/UNKNOWN và consumer redelivery**.
10. Hệ thống giám sát được queue-level majority, không chỉ pod readiness hay HTTP 200 của Management UI.

### 5.1. “Queue có majority” và “application hoạt động” là hai điều khác nhau

Ví dụ majority 2/3 vẫn có nhưng:

- Producer bị sai password/vhost permissions → không publish.
- Exchange tồn tại nhưng routing key không match → message unroutable.
- Quorum queue tràn giới hạn `max-length` với `reject-publish` → publish có thể bị từ chối.
- Billing consumer không còn active → queue vẫn nhận nhưng chưa xử lý business.
- Node đang chịu disk alarm → publisher bị block.
- Load balancer vẫn đưa client đến node không reachable → client reconnect thất bại.

Điều kiện **để queue còn quorum** khác điều kiện **để toàn luồng nghiệp vụ đạt SLA**.

### 5.2. “Read” cũng cần leader đối với quorum queue deliveries

Không nên giả định minority follower có thể “đọc các message cũ” rồi tự ACK độc lập như một read replica database. Theo RabbitMQ, **quorum queue deliveries đi qua leader**. Khi leader chưa được bầu hoặc mất majority, consumer không có đường processing bình thường như phía đa số.

Đọc dữ liệu log hoặc backup phục vụ khôi phục là bài toán khác, không phải API `basic.consume` hoạt động bình thường trên minority.

## 6. Kịch bản A: mất một follower của queue 3 members

Ban đầu:

```text
Q = orders.paid.qq
A = leader (online)
B = follower (online)
C = follower (offline)

Configured members = 3
Online reachable members = 2
Quorum threshold = 2
```

### 6.1. Hành vi mong đợi

- A+B vẫn đạt majority; queue tiếp tục enqueue, publisher confirms và delivery.
- Không cần đổi leader nếu A vẫn khỏe.
- Dữ liệu log mới được replicated/committed với majority A+B.
- Khi C trở lại, nó bắt kịp các entries còn thiếu.
- Hệ thống **đã mất khả năng chịu thêm một member failure**: nếu A hoặc B hỏng tiếp trước khi C phục hồi, queue mất majority.

### 6.2. Rủi ro bị che bởi dashboard xanh

Cluster 3 nodes vẫn có thể hiển thị hai nodes up, publisher ACKs tiếp tục. Nhưng resilience đã xuống mức **không còn headroom**. Nên alert về số members online so với quorum threshold, không chỉ khi queue hoàn toàn unavailable.

### 6.3. Không nhầm “follower offline” với “message bị xóa”

Một member offline không tự khiến các messages đã confirmed biến mất khỏi queue. Khi majority vẫn còn và broker được vận hành đúng, Raft tiếp tục bảo vệ committed state; follower quay lại đồng bộ phần thiếu.

## 7. Kịch bản B: leader hỏng nhưng vẫn còn 2/3 members

Ban đầu A leader, B/C followers, cả ba hoạt động. A hỏng:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant A as Leader A
    participant B as Follower B
    participant C as Follower C
    P->>A: publish đang inflight
    Note over A: A mất kết nối
    B->>C: Raft election
    C-->>B: Vote
    Note over B,C: 2/3 majority, B được bầu leader
    P->>B: Publish tiếp sau recovery
    B->>C: Replicate
    C-->>B: ACK log entry
    B-->>P: Publisher confirm
```

### 7.1. Điều được đảm bảo theo thiết kế

Nếu B+C có thể liên lạc và đáp ứng điều kiện election:

- Có thể bầu leader mới.
- Các entries đã **quorum committed** trước khi A hỏng tiếp tục được bảo vệ.
- Client có thể publish/consume sau khi election ổn định.
- Message đã deliver nhưng chưa consumer ACK có thể được **redeliver**.

### 7.2. Điều **không** được giả định

- Election luôn không có downtime.
- Publisher luôn nhận confirm ACK cho publish đang inflight.
- Consumer không bao giờ nhận lại event.
- Mọi client socket cũ tự khôi phục tốt mà không cấu hình.
- Leader mới nhất thiết là follower nhận packet cuối cùng từ A; Raft chọn theo tính hợp lệ của log/election.

### 7.3. Publisher timeout có thể là UNKNOWN

Trong khoảng leader failover:

```text
Publisher basicPublish(E-10)
Broker leader A nhận nhưng mất kết nối
Publisher đợi confirm → timeout

Trạng thái:
  UNKNOWN — message có thể được commit hoặc chưa.

Cách xử lý:
  lưu E-10 trong outbox với stable eventId
  retry publish sau reconnect/lease/backoff
  downstream consumer phải idempotent
```

Không mark outbox SENT chỉ vì publish call đã trả về, và không gán event ID mới mỗi lần thử.

## 8. Kịch bản C: network partition 2–1

Giả sử members A/B/C, leader A trước sự cố. Network bị chia:

```text
Partition P1: A (1 member)
Partition P2: B, C (2 members)

P1: 1/3 < quorum 2/3
P2: 2/3 >= quorum 2/3
```

### 8.1. Nếu leader A nằm ở minority

- A không thể tiếp tục commit các queue state changes như một leader có majority.
- B/C có thể bầu leader mới và tiếp tục sau election.
- Client đang nối A có thể vẫn có TCP session, nhưng không có quyền lực để thực hiện queue consensus bình thường.
- Client nên reconnect tới node reachable ở phía majority, retry publish **sau khi xử lý confirm UNKNOWN**.

### 8.2. Nếu leader A nằm ở majority

```text
P1: A, B (2 members)
P2: C (1 member)
```

- A+B tiếp tục phục vụ queue; follower C tạm tụt hậu.
- Client trên node C minority có thể nhìn thấy connection tồn tại nhưng deliveries sẽ pause hoặc operations chờ/fail theo timeout.
- Khi mạng phục hồi, C lấy lại những Raft log entries thiếu.

### 8.3. Vì sao đây không phải “cứ một node online là read-only”?

Đối với quorum queue, các deliveries/acknowledgements gắn với leader/consensus. Minority không phục vụ như một queue độc lập chỉ đọc theo API RabbitMQ thông thường.

**Ứng dụng không nên chuyển sang nhánh xử lý riêng ở minority** để cố “duy trì availability” bằng cách nhân đôi logic ngoài broker; việc đó dễ gây split business state.

## 9. Kịch bản D: mất đa số 2/3

```text
Configured members: A, B, C
A: online
B: offline
C: offline

Online reachable: 1
Required quorum: 2
Result: NO QUORUM
```

### 9.1. Điều xảy ra với publish và consume

- Queue không có đa số để commit state changes.
- Publisher có thể bị chờ, timeout hoặc nhận error/NACK theo tình huống client/broker.
- Không được coi dữ liệu publish **chưa confirmed** là đã an toàn.
- Consumer registration/deliveries không diễn ra bình thường khi không có leader có consensus.
- Những ACK/NACK chưa được quorum ghi nhận cần được xem là **outcome chưa chắc chắn**.
- Khôi phục các members cần thiết là ưu tiên để tiếp tục phục vụ.

### 9.2. Tính nhất quán được ưu tiên hơn nhận writes bằng mọi giá

Nếu cho A một mình chấp nhận writes trong khi B/C cũng có thể giữ một lịch sử khác, hệ thống có thể rơi vào split-brain. Raft **chấp nhận ngừng phục vụ** khi mất majority để bảo vệ safety.

**Mất quorum là trạng thái tạm mất availability, không mặc nhiên có nghĩa messages đã confirmed bị xóa.** Nhưng nếu không thể khôi phục majority chứa dữ liệu cần thiết, quá trình recovery trở thành sự cố nghiêm trọng và có thể phải restore/khôi phục theo runbook được phê duyệt.

### 9.3. Không “ép một replica thành leader” bằng thao tác phá metadata

Trong sự cố mất quorum:

- Không vội `reset`/`forget_cluster_node`/force-delete queue.
- Không tự xóa volume trên các members còn dữ liệu.
- Không sửa tay Raft log/metadata hoặc đổi tên node như một “fix” nhanh.
- Đầu tiên đánh giá **những members nào còn dữ liệu và có khả năng khôi phục**, network/host/storage, rồi thực hiện theo quy trình được kiểm chứng.

Force recreation có thể làm mất dữ liệu; nếu đây là hệ thống nhận đơn hàng/thanh toán, cần xác định **RPO/RTO, nguồn outbox và phương án reconciliation** trước mọi hành động phá hủy.


## 10. Kịch bản E: cluster năm node nhưng queue chỉ có ba members

Giả sử cluster có A/B/C/D/E nhưng queue `orders.paid.qq` chứa **đúng A/B/C**.

| Trạng thái cluster | Queue members online | Quorum queue còn phục vụ? | Giải thích |
| --- | --- | --- | --- |
| A/B/C/D/E online | 3/3 | Có | Đủ đa số |
| A/B/D/E online (C offline) | 2/3 | Có | A+B là majority |
| C/D/E online (A/B offline) | 1/3 | **Không** | Cluster 3/5 online nhưng queue thiếu đa số |
| B/C/D/E online (A leader offline) | 2/3 | Có **sau election** | B/C bầu leader mới |
| A/B/C online (D/E offline) | 3/3 | Queue vẫn có majority | Client trên D/E phải reconnect |
| D/E online, A/B/C offline | 0/3 | **Không** | Hai cluster nodes online nhưng không host Q |

Nếu một cluster 5 nodes đang khỏe nhưng muốn một quorum queue có khả năng chịu **hai node failures bất kỳ trong 5 nodes**, phải bảo đảm **queue có 5 members thực sự** được placement hợp lý. Chỉ tăng số nodes của cluster từ 3 lên 5 **không tự thêm replicas vào các queue đã tạo**.

### 10.1. Một queue group và cluster metadata Raft là hai phạm vi

Trong RabbitMQ 4.3+, **Khepri metadata store** cũng dùng Raft. Nó có yêu cầu majority ở phạm vi cluster metadata, khác với majority của một quorum queue cụ thể.

Để một ứng dụng hoạt động end-to-end, có thể cần:

- Metadata cluster sẵn có để route/manage resources.
- Queue member majority để xử lý state changes.
- Client có đường kết nối tới node gateway.
- Business consumers/processors hoạt động.

Một queue có majority nhưng cluster metadata gặp sự cố có thể vẫn gặp giới hạn ở một số hoạt động quản trị/routing. Không gộp “3/5 nodes online” vào một phép tính duy nhất cho mọi Raft group.

## 11. Leader không nhất thiết ở node client kết nối

### 11.1. Client kết nối gateway không phải queue member

```mermaid
flowchart LR
    P["Order Publisher"] --> LB["AMQP endpoints<br/>A/B/C/D/E"]
    LB --> D["RabbitMQ gateway D"]
    D --> A["Queue leader A"]
    A --> B["Follower B"]
    A --> C["Follower C"]
    A --> Q["orders.paid.qq<br/>logical queue"]
    E["Billing Consumer"] --> LB
```

Node D không phải member của queue vẫn nhận connection và forward request tới leader A. Điều này giúp client không cần biết ai đang là leader từng queue, nhưng cũng tạo hai loại failure khác nhau:

1. **Gateway D hỏng:** client connection mất, cần reconnect tới A/B/C/E, dù queue vẫn có majority.
2. **Leader A hỏng:** client TCP tới D có thể còn sống nhưng queue operations chờ election; publisher confirms trễ và consumer deliveries tạm dừng.

### 11.2. Load balancer không sửa được mất quorum

Nếu bạn đặt HAProxy/Kubernetes Service trước RabbitMQ, load balancer có thể chọn một node còn online. Nhưng nếu Q thiếu 2/3 members thì gateway còn sống không làm Raft majority xuất hiện.

Health checks phải bao gồm:

- Node/listener availability.
- Queue/stream member health.
- Thông tin leader/quorum status.
- Application-level confirm/consume/commit progress.
- Phân biệt network path từ client với inter-node connectivity.

### 11.3. Các lỗi giả giống mất quorum

- Publisher không được phép write vào exchange.
- Queue declaration sai `x-queue-type` so với queue tồn tại.
- Routing key sai hoặc binding mất.
- Connection heartbeat/port/firewall từ ứng dụng lỗi.
- Disk alarm, queue overflow hoặc consumer không còn credit.
- Consumer handler lỗi / dead-letter queue đầy.

Trước khi kết luận “Raft hỏng”, kiểm tra những nguyên nhân này.

## 12. Publisher confirms: bằng chứng message đã an toàn khi nào?

### 12.1. Confirm của quorum queue gắn với majority replication

Theo tài liệu RabbitMQ, publisher confirm cho một message được phát sau khi message đã được **replicate thành công tới quorum** và được xem là an toàn trong ngữ nghĩa của queue.

Ví dụ:

```text
Queue 3 members: A leader, B/C followers
Publisher gửi E-10

A append message và B xác nhận replication
→ 2/3 đạt majority
→ RabbitMQ có thể publisher-confirm E-10

C có thể còn offline/lag;
E-10 vẫn đã được quorum committed.
```

Với 5 members, thường cần đa số **3/5**. Không đòi tất cả 5 members xác nhận mới cho publisher confirm, nếu không sẽ mất khả năng chịu lỗi minority.

### 12.2. Ba trạng thái publisher phải phân loại

| Kết quả | Nghĩa | Phản ứng đúng |
| --- | --- | --- |
| Publisher confirm **ACK** + routed hợp lệ | Broker đã chấp nhận theo queue semantics | Có thể mark outbox SENT |
| Publisher confirm **NACK** | Publish không được chấp nhận thành công theo broker | Retry theo budget, giữ ID |
| Timeout/connection lost/leader election | **UNKNOWN**: message có thể hoặc chưa commit | Không mark SENT, retry cùng eventId, consumer idempotent |

**ACK đến muộn** là tình huống thường gặp trong election/flow control. Nếu publisher chủ động timeout mà broker đã commit, gửi lại có thể tạo hai **physical copies**. Đây là lý do không thể tự suy business exactly-once từ queue replication.

### 12.3. Publisher confirm khác consumer ACK

```mermaid
sequenceDiagram
    participant O as Order Publisher
    participant Q as Quorum Queue
    participant B as Billing Consumer
    participant DB as Billing DB
    O->>Q: Publish OrderPaid E-10
    Q->>Q: Majority replication
    Q-->>O: Publisher confirm ACK
    Q-->>B: Deliver E-10
    B->>DB: Idempotent COMMIT invoice
    DB-->>B: COMMIT OK
    B->>Q: Consumer basic.ack
```

Publisher confirm **không có nghĩa Billing đã xử lý xong**. Consumer ACK **không phải** Raft publisher confirm. Dùng stable `eventId` để chống duplicate nếu consumer phải nhận lại E-10 sau failover.

### 12.4. Confirm ACK vẫn có thể là unroutable message

Nếu exchange có publish `mandatory=true` mà không route tới queue nào, broker có thể gửi `basic.return` rồi publisher confirm ACK. **Confirm ACK không thay thế routing verification.**

Ví dụ:

```text
orders.events exchange tồn tại
routing_key=orders.paid
binding orders.paid.qq bị xóa

basic.publish mandatory=true
→ basic.return(NO_ROUTE)
→ basic.ack publisher confirm

Nếu chỉ nghe ACK và mark SENT:
  event có thể không vào queue nào.
```

Khi triển khai outbox, xử lý cả **correlated returns và confirms**; thêm topology validation nếu cần event tới một tập queue cụ thể.

## 13. Consumer acknowledgements, failover và redelivery

### 13.1. Quorum queue không cung cấp exactly-once business effect

Giả sử:

1. Queue deliver `E-10` cho Billing Consumer A.
2. A ghi invoice vào DB và commit.
3. Leader failover/connection mất trước khi ACK của A được ghi nhận.
4. Queue deliver lại E-10 cho Consumer B.

Nếu B tạo invoice mới mà không có dedupe, business effect bị lặp. **Quorum replication bảo vệ queue state, không tự tạo một transaction atomic với Billing DB.**

### 13.2. Transactional inbox

```sql
CREATE TABLE processed_events (
  consumer_name TEXT NOT NULL,
  event_id UUID NOT NULL,
  processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (consumer_name, event_id)
);
```

Xử lý an toàn:

```text
Receive E-10
  BEGIN DB TRANSACTION
    INSERT processed_events(consumer,eventId)
      ON CONFLICT DO NOTHING

    if inserted=1:
      apply invoice/business side effect
    else:
      verify duplicate identity, no-op
  COMMIT

basicAck(deliveryTag,false) on SAME consumer channel
```

Trong cùng DB transaction, marker và business effect phải cùng commit/rollback. ACK chỉ sau COMMIT; nếu ACK thất lạc, lần giao sau no-op.

### 13.3. Prefetch là giới hạn Unacked, không phải quorum size

```java
consumerChannel.basicQos(10);  // per-consumer prefetch
```

- `prefetch=10` không nghĩa quorum cần 10 members.
- Nó là số deliveries Unacked có thể cấp cho consumer.
- Prefetch lớn có thể tăng throughput nhưng giữ nhiều messages trong client khi xử lý chậm.
- Với quorum queue, **global QoS prefetch** ở cấp channel không được hỗ trợ; sử dụng **per-consumer QoS**, tức `global=false`.

### 13.4. Failover có thể gây duplicate delivery ngay cả khi publisher confirm thành công

Không được diễn giải:

```text
Publisher got ACK → RabbitMQ will deliver each message exactly once
```

Đúng hơn:

```text
Publisher got ACK → broker accepted replicated message,
  subject to quorum durability semantics.

Consumer may receive the message again after failure
  if its previous delivery was not ACKed conclusively.

Business effect must be idempotent.
```

## 14. Khai báo quorum queue và lựa chọn group size

### 14.1. Java queue declaration

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "quorum",
    "x-quorum-initial-group-size", 3
);

channel.queueDeclare(
    "orders.paid.qq",
    true,   // durable
    false,  // non-exclusive
    false,  // non-auto-delete
    args);
```

Chú ý:

- `x-queue-type=quorum` được xác định khi khai báo; không thể đổi một queue classic hiện hữu sang quorum chỉ bằng redeclare cùng tên.
- `durable=true` và `exclusive=false` là phù hợp cho quorum queue.
- `x-quorum-initial-group-size=3` chỉ có ý nghĩa tại lúc **khởi tạo membership**; không làm queue đang tồn tại tự thay đổi số members.
- Trên cluster 3 nodes sẵn sàng, thường tạo 3 members.
- Nếu dùng broker một node, không thể học **khả năng chịu mất một node** từ queue chỉ có một member thực.
- Không hardcode group size nếu cluster hoặc topology của môi trường chưa đáp ứng; phải kiểm tra membership sau declaration.

### 14.2. Queue group size khác cluster size

| Cluster nodes | Queue members được khai báo/thiết lập | Khả năng chịu lỗi của queue |
| ---: | ---: | --- |
| 3 | 3 | 1 member down |
| 5 | 3 | 1 member down **trong ba members đó** |
| 5 | 5 | 2 members down |
| 7 | 3 | 1 member down |
| 7 | 5 | 2 members down |
| 3 | 2 | 0 members down |

Không thể quyết định availability chỉ từ cluster size. Bất cứ câu trả lời nào về fault tolerance phải kèm `members configured, members reachable, leader state`.

### 14.3. Vì sao không tăng tất cả quorum queues lên 7 replicas?

Nhiều replicas làm tăng:

- Disk I/O và storage replication.
- Network traffic giữa nodes.
- Đồng bộ Raft log.
- Chi phí khi membership thay đổi/catch-up.
- Số failure domains cần quản lý.
- Độ trễ tail khi network/storage biến động.

Chọn group size theo **RTO/RPO, mức chịu lỗi mong muốn, topology AZ, throughput, độ trễ và ngân sách**, không chỉ theo công thức quorum.

## 15. Membership management: thêm node vào cluster chưa thêm replica cho queue

### 15.1. Membership là trạng thái cần được quản lý

Giả sử queue Q có members A/B/C, cluster mở rộng thêm D/E:

```text
Trước:
  Cluster nodes: A,B,C
  Queue Q:       A,B,C

Sau khi join D,E:
  Cluster nodes: A,B,C,D,E
  Queue Q:       A,B,C   ← CHƯA TỰ ĐỘNG thành 5 members
```

Muốn Q có thêm replicas, operator phải dùng các thao tác **add_member/grow** hoặc cơ chế Continuous Membership Reconciliation (CMR) đã bật/cấu hình.

### 15.2. Lệnh quản trị minh họa (không tự chạy trên production)

```bash
# Kiểm tra member roles và trạng thái queue cụ thể.
rabbitmq-queues quorum_status -p / orders.paid.qq

# Thêm một member cụ thể vào queue.
rabbitmq-queues add_member -p / orders.paid.qq rabbit@d

# Gỡ một member (sau khi đánh giá majority và data).
rabbitmq-queues delete_member -p / orders.paid.qq rabbit@c

# Grow các quorum queues trên node mới, theo bộ lọc.
rabbitmq-queues grow rabbit@d all

# Shrink các quorum queues trên node cũ.
rabbitmq-queues shrink rabbit@c
```

Các câu lệnh `add_member/delete_member/grow/shrink` làm thay đổi hệ thống, chỉ dùng sau kế hoạch/phê duyệt và kiểm tra trạng thái. Cú pháp/flag phụ thuộc phiên bản; chạy `rabbitmq-queues help` trên broker thật.

### 15.3. Thêm/gỡ members cũng cần majority

Thay đổi membership là một thay đổi state cần đồng thuận. Theo RabbitMQ, **add/remove quorum members yêu cầu quorum của queue đang hoạt động**.

Nếu queue đã mất 2/3 và không còn majority:

- Không thể đơn giản `add_member rabbit@new` từ node duy nhất để “cứu” queue.
- Cần khôi phục quorum trước, hoặc một quy trình disaster recovery đặc biệt được duyệt.
- Không dùng `delete_member` như lệnh xóa dữ liệu tùy tiện trên node đã hỏng khi chưa đánh giá quorum.

### 15.4. Bảo trì node: add/grow trước, remove/shrink sau

Khi thay một host:

1. Kiểm tra node chuẩn bị dừng có phải **quorum-critical** cho bất kỳ queue nào.
2. Chuẩn bị host mới, network và storage.
3. Khi cần, add/grow replicas vào host mới **trong lúc old majority còn sẵn**.
4. Chờ member mới bắt kịp và kiểm tra quorum_status.
5. Sau đó mới decommission/shrink node cũ có kiểm soát.
6. Không dừng nhiều nodes cùng lúc khi group size chỉ chịu được một failure.

Thay host cần đảm bảo **data/identity** của member được quản lý đúng; không đổi tên node hoặc xoá persistent volumes như một biện pháp đơn giản.

### 15.5. Continuous Membership Reconciliation (CMR)

RabbitMQ có CMR hỗ trợ đưa số members của quorum queue đến **target group size** đã cấu hình. Nhưng:

- Không đồng nghĩa “join node là tất cả queue tự có member mới” trong mọi cấu hình.
- Tùy phiên bản, tính năng có thể **không bật mặc định**.
- CMR không thay thế hoàn toàn quản lý membership thủ công, đặc biệt khi một node bị mất vĩnh viễn.
- Những thay đổi vẫn cần majority/nguồn lực để đồng bộ dữ liệu.
- Không bật auto-remove mà chưa đánh giá tác động lên dữ liệu và bảo trì rolling.

Đọc và kiểm tra `rabbitmq.conf`, policies và version đang chạy trước khi kết luận CMR có phục hồi membership cho queue cụ thể.

## 16. Placement qua availability zones và tác động tới điều kiện majority

### 16.1. Ba replicas trong cùng một AZ không thực sự chịu được AZ outage

```text
AZ-1: A, B, C (cả 3 replicas)
AZ-2: D, E (không member của Q)

Mất AZ-1:
  Cluster vẫn có D/E
  Queue Q còn 0/3 members
  → NO QUORUM
```

### 16.2. Phân phối tốt qua ba AZ

```text
AZ-1: A (member)
AZ-2: B (member)
AZ-3: C (member)

Mất một AZ:
  Online members = 2/3
  Có thể tiếp tục sau leader election nếu cần
```

Nếu cluster có 5 nodes trong 3 AZ, vẫn cần biết queue members thực sự được đặt ở đâu. Phân bố cluster nodes đều **không đồng nghĩa** queue members được phân bố đều.

### 16.3. RabbitMQ 4.4: AZ-aware member placement

Theo tài liệu RabbitMQ 4.4, có thể gắn node tag:

```ini
# rabbitmq.conf trên từng node, ví dụ:
node_tags.az = az1
quorum_queue.member_placement_tag = az
```

Node khác có tag `az2`, `az3`. Khi cấu hình chính xác, RabbitMQ có thể lựa chọn members trải đều các giá trị zone tag.

**Giới hạn:**

- Đây là khả năng phụ thuộc phiên bản; không tự giả định RabbitMQ 4.2/4.3 hỗ trợ cùng option.
- Nếu node tags thiếu/sai, placement có thể quay về mặc định.
- Cần kiểm tra membership qua `rabbitmq-queues quorum_status` hoặc Management UI.
- Zone placement không thay thế kiểm tra network latency/cross-AZ bandwidth/disk/quota.
- Nếu tất cả AZ đều dùng chung một dependency hỏng, queue vẫn có thể không đạt SLA.

### 16.4. AZ placement khác leader locator

- `member placement` quyết định **node nào chứa replicas**.
- `queue-leader-locator` quyết định **ưu tiên node nào làm leader ban đầu**.
- `rabbitmq-queues rebalance quorum` giúp tái cân bằng leaders, **không tự chuyển membership** sang các nodes khác.

Đừng chạy rebalance rồi tuyên bố replica group giờ trải qua các AZ khác.

## 17. Bảo trì rolling và cảnh báo “quorum-critical”

### 17.1. Một thay đổi nhỏ cũng có thể vô tình làm mất đa số

Giả sử 3-member queue trên A/B/C; C đang offline do sự cố disk. Lúc đó A+B là 2/3 và vẫn chạy. Nếu operator restart B để nâng cấp:

```text
Trước:
  A online
  B online
  C offline
  Q = 2/3 → Available

Sau restart B:
  A online
  B offline
  C offline
  Q = 1/3 → NO QUORUM
```

**Rolling update đúng không chỉ là “restart từng node một”; còn phải kiểm tra member health của mọi quorum queues trước mỗi bước.**

### 17.2. Lệnh đọc trạng thái trước bảo trì

```bash
# Tổng quan cluster members và trạng thái nodes.
rabbitmq-diagnostics cluster_status

# Queue members, roles và tình trạng leader của queue.
rabbitmq-queues quorum_status -p / orders.paid.qq

# Cảnh báo nếu dừng node đang kiểm tra sẽ làm mất majority
# của một hoặc nhiều quorum queues/streams.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Queue type và tổng counts.
rabbitmqctl list_queues -p / name type messages_ready \
  messages_unacknowledged consumers
```

Lệnh `check_if_node_is_quorum_critical` được chạy **trên node định bảo trì** hoặc thông qua CLI target tương ứng; nó giúp phát hiện node đó đang là thành viên quan trọng cho majority của ít nhất một quorum queue/stream.

Không hiểu return code một mình là kế hoạch bảo trì: phải xét thêm Khepri metadata, replica lag, disk I/O, client connection distribution và node readiness.

### 17.3. Quy trình rolling an toàn

1. Inventory queue groups và members hiện tại.
2. Kiểm tra tất cả quorum queues mục tiêu đều có margin chịu lỗi.
3. Kiểm tra node có quorum-critical không.
4. Drain/remove node khỏi load balancer nếu quy trình cần.
5. Stop một node (không stop nhiều nodes cùng quorum group).
6. Chờ leader election, majority health và publish confirms phục hồi.
7. Restart node, kiểm tra rejoin/catch-up.
8. Chờ queue members ổn định trước khi stop node tiếp theo.
9. Theo dõi consumer redelivery/duplicate và backpressure.
10. Có rollback/RTO threshold nếu election quá lâu, quorum degrade hoặc business backlog tăng.

### 17.4. Dùng pod readiness không đúng có thể gây cascade

Trong Kubernetes, một pod được khởi động lại quá sớm bởi readiness/liveness policy có thể liên tục làm leader election và replication bất ổn. Cần tách **liveness (pod cần restart)** và **readiness (có thể nhận client traffic)**, cấu hình grace và probes theo RabbitMQ recommendations.

Không dùng chỉ số queue backlog cao làm lý do tự động kill broker pod; backlog thường là hậu quả của consumer/downstream chậm.


## 18. Java AMQP 0-9-1: khai báo quorum queue và publish có confirms

Mục tiêu code là minh họa **khai báo đúng kiểu quorum** và **không coi publish thành công trước khi nhận confirm**. Mã giả định bạn đã có **cluster ba nodes hoạt động** và một vhost/user cho phép configure/write.

### 18.1. Chuẩn bị

Ví dụ Maven dependency (kiểm tra bản thư viện được tổ chức phê duyệt):

```xml
<dependency>
  <groupId>com.rabbitmq</groupId>
  <artifactId>amqp-client</artifactId>
  <version>5.25.0</version>
</dependency>
```

Không hardcode credential trong source. Môi trường lab đặt `RMQ_USER`, `RMQ_PASSWORD`; hostname `rabbit-a`/`rabbit-b`/`rabbit-c` phải trỏ đến nodes thật của cluster lab. Trong môi trường khác, điều chỉnh `Address` theo network topology.

### 18.2. Java publisher đầy đủ

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicReference;

public final class QuorumPublisherConfirmLab {
    private static final String EXCHANGE = "orders.events";
    private static final String QUEUE = "orders.paid.qq";
    private static final String ROUTING_KEY = "orders.paid";

    public static void main(String[] args) throws Exception {
        String username = System.getenv("RMQ_USER");
        String password = System.getenv("RMQ_PASSWORD");
        if (username == null || password == null) {
            throw new IllegalStateException(
                "Set RMQ_USER and RMQ_PASSWORD for lab");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUsername(username);
        factory.setPassword(password);
        factory.setAutomaticRecoveryEnabled(true);

        List<Address> endpoints = List.of(
            new Address("rabbit-a", 5672),
            new Address("rabbit-b", 5672),
            new Address("rabbit-c", 5672)
        );

        try (Connection connection = factory.newConnection(
                 endpoints, "quorum-publisher-lab");
             Channel channel = connection.createChannel()) {

            // Provision topology chỉ trong lab, không trên
            // production runtime user nếu không có configure.
            channel.exchangeDeclare(EXCHANGE, "direct", true);

            Map<String, Object> quorumArgs = Map.of(
                "x-queue-type", "quorum",
                "x-quorum-initial-group-size", 3
            );
            channel.queueDeclare(
                QUEUE, true, false, false, quorumArgs);
            channel.queueBind(QUEUE, EXCHANGE, ROUTING_KEY);

            channel.confirmSelect();

            // Vì demo chỉ có MỘT outstanding publish trên
            // channel, AtomicReference chung ở đây an toàn
            // cho correlation. KHÔNG copy y nguyên cho batch.
            AtomicReference<String> returned =
                new AtomicReference<>();

            channel.addReturnListener(
                (replyCode, replyText, exchange, routingKey,
                 properties, body) -> returned.set(
                    replyCode + " " + replyText
                    + " exchange=" + exchange
                    + " routingKey=" + routingKey));

            String stableEventId = UUID.randomUUID().toString();
            String json = """
                {"eventId":"%s","eventType":"order.paid.v1","orderId":"ORD-LAB-1001"}
                """.formatted(stableEventId);

            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId(stableEventId)
                    .contentType("application/json")
                    .deliveryMode(2) // persistent
                    .build();

            channel.basicPublish(
                EXCHANGE, ROUTING_KEY,
                true, // mandatory, cần return listener
                properties,
                json.getBytes(StandardCharsets.UTF_8));

            try {
                channel.waitForConfirmsOrDie(10_000L);

                if (returned.get() != null) {
                    // Có confirm ACK nhưng routing không đạt.
                    throw new IllegalStateException(
                        "Unroutable eventId=" + stableEventId
                        + " reason=" + returned.get());
                }

                System.out.println(
                    "CONFIRMED_AND_ROUTED eventId="
                    + stableEventId);

            } catch (TimeoutException timeout) {
                // Broker có thể đã commit, chỉ confirm bị trễ.
                // Không tạo eventId mới khi retry.
                System.err.println(
                    "CONFIRM_TIMEOUT_UNKNOWN eventId="
                    + stableEventId);
                throw timeout;
            }
        }
    }
}
```

### 18.3. Những điều code không chứng minh

- Publisher kết nối được một endpoint **không** chứng minh queue có majority; phải kiểm tra member status và actual confirms.
- `waitForConfirmsOrDie` timeout không chứng minh event chắc chắn chưa được broker nhận.
- `returned` là một biến chung chỉ an toàn khi **một** outstanding publish; batch/async phải map seqNo hoặc `CorrelationData` per event.
- Trong lúc channel/connection tự recovery, những publishes chưa confirmed **không được Java client tự phát lại như business outbox**. Application vẫn cần lưu event ID và retry policy.
- `mandatory=true` phát hiện không route tới **bất kỳ queue nào**, không bảo đảm message đến **tất cả queues nghiệp vụ** trong topology phức tạp.
- Queue type, group size, exchange/bindings cần provision bằng IaC khi triển khai production. Nếu queue đã tồn tại với arguments khác, redeclare có thể đóng channel với `PRECONDITION_FAILED`.

### 18.4. Vì sao không dùng chương trình này để tạo cluster?

`factory.newConnection(List<Address>)` nhận các **địa chỉ của RabbitMQ nodes đã được cluster hóa**. Nó không tự join nodes, thiết lập Raft members, AZ placements hoặc sửa storage. Trước khi chạy lab phải có hạ tầng cluster từ tài liệu triển khai RabbitMQ.

### 18.5. Điều kiện để đánh dấu outbox SENT

Trong production Order Service:

```text
Business DB transaction:
  commit order + outbox event with stable eventId

Relay:
  publish on confirm-enabled channel
  wait for correlated confirm ACK
  verify mandatory return / topology contract
  mark outbox SENT in a NEW DB transaction

If confirm UNKNOWN:
  keep outbox pending, retry with same eventId
  require idempotent consumer
```

RabbitMQ quorum queue + publisher confirms **không** tạo một distributed atomic transaction với Order DB.

## 19. Java consumer: manual ACK sau khi nghiệp vụ commit

Một consumer muốn tận dụng quorum reliability phải **không dùng AMQP autoAck=true** cho các nghiệp vụ cần commit.

### 19.1. Interface cho business handler

```java
@FunctionalInterface
public interface BusinessHandler {
    // Phải return SAU KHI DB effect và dedupe marker
    // được commit trong cùng transaction.
    void processAndCommitIdempotently(byte[] body) throws Exception;
}
```

Dùng eventId từ payload/AMQP `messageId` ổn định để idempotent. Delivery tag chỉ gắn với channel, không phải business ID.

### 19.2. Register consumer với manual ACK

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

public final class QuorumConsumerRegistration {

    public static String start(
            Channel consumerChannel,
            BusinessHandler handler) throws IOException {

        // Per-consumer QoS, không dùng global=true.
        consumerChannel.basicQos(8);

        return consumerChannel.basicConsume(
            "orders.paid.qq",
            false, // autoAck=false
            (consumerTag, delivery) -> {
                long tag =
                    delivery.getEnvelope().getDeliveryTag();

                try {
                    handler.processAndCommitIdempotently(
                        delivery.getBody());
                } catch (Exception failure) {
                    // Demo: đưa message lỗi sang đường reject.
                    // BẮT BUỘC có DLX/DLQ đúng topology;
                    // nếu không message có thể bị discard.
                    // Transient failures cần delayed retry/
                    // backoff thay vì NACK/requeue storm.
                    consumerChannel.basicNack(
                        tag, false, false);
                    return;
                }

                // ACK chỉ sau business COMMIT.
                // Không ACK bằng channel khác sau recovery.
                consumerChannel.basicAck(tag, false);
            },
            consumerTag ->
                System.out.println(
                    "Consumer cancelled: " + consumerTag));
    }
}
```

Đây là **component minh họa**, không phải consumer chạy độc lập. `BusinessHandler` phải được implement và injected; topology `orders.paid.qq`/DLX phải có sẵn. Khi có lỗi kết nối/channel sau DB commit, ACK có thể không đến broker; cần idempotency để xử lý redelivery.

### 19.3. Failure matrix khi leader đổi trong lúc consume

| Thời điểm leader failover | DB commit | Consumer ACK | Ứng dụng nên |
| --- | --- | --- | --- |
| Trước khi consumer nhận delivery | Chưa | Chưa | Chờ/reconnect/consume lại |
| Sau delivery, trước DB commit | Chưa | Chưa | Rollback, redelivery sau recovery |
| Sau DB commit, trước ACK | Đã | Chưa chắc | Dedupe lần giao sau, ACK |
| Sau ACK đã được broker ghi nhận | Đã | Broker settled | Không xử lý lại physical delivery đó |
| ACK I/O timeout | Có thể đã | UNKNOWN | Không ACK tag trên channel khác; idempotency |
| Delivery bị reject permanent | Không commit | NACK no-requeue | DLX/DLQ (nếu cấu hình) và alerts |

### 19.4. Không NACK requeue liên tục khi quorum/DB đang lỗi

```java
// Anti-pattern khi mọi consumers đều thấy DB outage:
channel.basicNack(tag, false, true);
```

Lệnh này không tạo backoff; nó có thể gây requeue/redelivery loop, tăng disk/network load và đổi thứ tự xử lý. Chọn retry có giới hạn và delay/DLX/scheduler. Quorum queue có delivery-limit/poison-message protection theo version, nhưng **không phải** thay thế retry policy nghiệp vụ.


## 20. Spring Boot/Spring AMQP: cấu hình quorum và publisher confirms

### 20.1. Application properties

```yaml
spring:
  rabbitmq:
    host: rabbit-gateway.internal
    port: 5672
    username: ${RMQ_USER}
    password: ${RMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 2
        prefetch: 8
        default-requeue-rejected: false
```

Đây là ví dụ cấu hình; với nhiều nodes, connection factory phải dùng **failover addresses/HA endpoint** phù hợp. Các biến môi trường `RMQ_USER`/`RMQ_PASSWORD` do secret management cung cấp, không ghi secrets vào Git.

### 20.2. Khai báo topology bằng Spring AMQP

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumTopologyConfig {

    @Bean
    public DirectExchange orderEvents() {
        return new DirectExchange(
            "orders.events", true, false);
    }

    @Bean
    public Queue orderPaidQueue() {
        // Quorum queue durable/non-exclusive.
        // Group size mặc định thường là 3, cần verify
        // actual membership trên cluster thật.
        return QueueBuilder.durable("orders.paid.qq")
                           .quorum()
                           .build();
    }

    @Bean
    public Binding orderPaidBinding(
            Queue orderPaidQueue,
            DirectExchange orderEvents) {
        return BindingBuilder.bind(orderPaidQueue)
                             .to(orderEvents)
                             .with("orders.paid");
    }
}
```

**Không để ứng dụng tự redeclare queue đang tồn tại với type khác.** Trong môi trường production, có thể ưu tiên IaC/admin provisioning hơn auto-declaration từ runtime service. Spring container/recovery cũng không tự điều chỉnh quorum members cho bạn.

### 20.3. Spring publisher gửi và kiểm tra confirms/returns

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class SpringQuorumPublisher {

    private final RabbitTemplate rabbitTemplate;

    public SpringQuorumPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishConfirmed(
            UUID stableEventId,
            String jsonPayload) throws Exception {

        MessageProperties props = new MessageProperties();
        props.setMessageId(stableEventId.toString());
        props.setContentType(
            MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(
            MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            jsonPayload.getBytes(StandardCharsets.UTF_8),
            props);

        CorrelationData correlation =
            new CorrelationData(stableEventId.toString());

        rabbitTemplate.send(
            "orders.events", "orders.paid",
            message, correlation);

        CorrelationData.Confirm confirm =
            correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Publisher NACK for eventId=" + stableEventId);
        }

        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable eventId=" + stableEventId);
        }

        // Chỉ lúc này mới có bằng chứng confirmed+routed.
        // Outbox DB mark SENT là transaction riêng;
        // crash trước mark có thể khiến event gửi trùng.
    }
}
```

Khi `getFuture().get` timeout, **outcome UNKNOWN**, message có thể đã được quorum commit. Outbox relay phải giữ eventId và retry có backoff, Billing idempotent.

Spring `CorrelationData.getReturned()` phụ thuộc cấu hình **correlated confirms, publisher returns và mandatory** phù hợp. Không dựa vào confirm ACK mà bỏ qua return.

### 20.4. Spring listener ACK sau service transaction

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    private final BillingService service;

    public BillingListener(BillingService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.paid.qq")
    public void onOrderPaid(String json) {
        // Một Spring @Transactional method ở bean khác:
        // inbox dedupe marker + invoice cùng DB transaction.
        service.processAndCommitIdempotently(json);
        // Container AUTO ACK sau khi listener return OK.
    }
}
```

`BillingService` do ứng dụng định nghĩa; `processAndCommitIdempotently` cần validate, dùng stable event ID và commit DB trước khi return. Spring `AUTO` (container ACK sau listener) **không phải RabbitMQ broker autoAck=true**.

Với `default-requeue-rejected=false`, exception thường bị reject không requeue; **phải có DLX/DLQ đúng topology**, nếu không message có thể bị discard. Transient errors cần retry/backoff và recovery policy riêng.

## 21. Lab an toàn: đo tiếp tục phục vụ của queue ba members

### 21.1. Tài nguyên cần chuẩn bị

- RabbitMQ cluster lab có **ba nodes thật sự cùng cluster**, mỗi node có hostname/node name và persistent volume riêng.
- Queue `orders.paid.qq` có **3 members thực**, verify bằng `rabbitmq-queues quorum_status`.
- Một producer có publisher confirms, stable event IDs, lưu kết quả Confirm ACK/NACK/UNKNOWN.
- Một consumer manual ACK sau khi ghi database/inbox test hoặc counters có dedupe.
- Dashboard/logs để đo queue Ready/Unacked, leader, quorum online, confirm p95/p99 và redelivery.
- Không chạy trên production, không dùng dữ liệu nhạy cảm, có giới hạn số message và thời gian.

### 21.2. Bảng test

| Test | Thao tác trong lab | Kỳ vọng | Bằng chứng cần thu |
| --- | --- | --- | --- |
| **A — Baseline** | Ba nodes khỏe, publish/consume 100 events | Confirm, DB commit, ACK bình thường | 3/3 members, event counts |
| **B — Follower down** | Dừng một follower | Queue 2/3 vẫn có thể tiếp tục | Confirm p99, unchanged leader |
| **C — Follower rejoins** | Khởi động lại follower | Catch-up log, 3/3 members | Member/lag status |
| **D — Leader down** | Dừng leader hiện tại | Election, brief pause, service resumes 2/3 | Leader identity, recovery time |
| **E — Publisher inflight** | Publish gần thời điểm leader hỏng | Confirm UNKNOWN/NACK có thể có | Event IDs, confirmations và dedupe |
| **F — Consumer unacked** | Crash consumer sau DB commit trước ACK | Redelivery; business effect chỉ một lần | Inbox marker, duplicate count |
| **G — Lose second member** | Trong 3-member lab dừng thêm member khi C vẫn down | Queue 1/3 không phục vụ bình thường | Quorum status, confirm timeout |
| **H — Restore majority** | Khởi động lại một member, rejoin | Khi 2/3 và leader trở lại, phục vụ tiếp | RTO, messages confirmed |
| **I — Non-member down** | Trên cluster 5 nodes, dừng một node không chứa Q | Q có thể vẫn chạy, client gateway có thể mất | Client reconnect vs quorum |
| **J — Network partition** | Tách A khỏi B/C trong mạng lab | Majority B/C thắng, A không tự tiếp tục | Split brain absent, leader change |
| **K — Disk/flow alarm** | Inject resource limit có kiểm soát | Queue có quorum nhưng publish vẫn có thể block | Alarm state, confirm latency |
| **L — Quorum AZ loss** | Simulate một AZ chứa một replica | 2/3 còn hoạt động nếu placement đúng | Member placement, queue status |

### 21.3. Cách thực hành không giả mạo kết quả

Bắt đầu bằng các lệnh **chỉ đọc**:

```bash
rabbitmq-diagnostics cluster_status

rabbitmq-queues quorum_status -p / orders.paid.qq

rabbitmq-diagnostics check_if_node_is_quorum_critical

rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers
```

Sau đó trong **môi trường lab riêng**, dùng cơ chế điều khiển đã được nhóm quản lý cluster chuẩn bị (container runtime, VM admin, Chaos Mesh, firewall test) để **dừng có kiểm soát một node**. Ghi rõ:

- Node nào là leader/follower **trước** mỗi lần inject.
- Members configured/online **sau** inject.
- Publisher confirm ACK/NACK/UNKNOWN theo eventId.
- Consumer duplicates và DB business counts.
- Thời gian dừng phục vụ và recovery khi majority/leader trở lại.

Không đưa vào bài một lệnh phá hủy node cụ thể như `force_reset` hoặc xóa volume: bước đó có thể gây mất dữ liệu ngay cả khi dùng sai ở staging chung.

### 21.4. Thí nghiệm phải có deadline và dừng rõ ràng

Ví dụ giới hạn:

```text
max events / scenario: 200
max duration:         60 seconds
publisher confirms:   timeout 10 seconds
health checks:        every 2 seconds
test-only stop node:  at most 1 (scenario follower/leader)
loss-of-majority:     only isolated disposable cluster
after test:           restore all members and verify quorum
```

Số chỉ minh họa cho lab, không phải RabbitMQ defaults. Với node down và majority mất, không xây vòng lặp publish vô hạn cho đến khi broker tự phục hồi; điều đó có thể làm tràn client buffers/outbox.

### 21.5. Kết quả lab phải chứng minh *safety lẫn liveness*

- **Safety:** Các event đã quorum-confirmed không mất do một member failure trong điều kiện hệ thống hỗ trợ; business inbox không tạo invoice trùng sau redelivery.
- **Liveness:** Khi đa số và leader hoạt động trở lại, publish/consume tiếp tục trong thời gian phục hồi quan sát được.
- **No silent success:** Publish không confirmed không được ghi thành accepted/sent.
- **No split-brain:** Minority không tự xử lý state changes như một queue độc lập.
- **Maintenance readiness:** Không hạ node đang quorum-critical khi chưa xử lý.


## 22. Giám sát quorum thực sự: node, queue member, leader và kết quả business

### 22.1. Bốn lớp quan sát

| Lớp | Cần theo dõi | Nếu thiếu dữ liệu |
| --- | --- | --- |
| **Cluster node** | Node up/down, peer connectivity, disk/memory alarms, inter-node network | Không biết nguyên nhân hạ tầng |
| **Per-queue Raft** | Configured members, online members, leader, election, membership changes | Không tính được majority của từng queue |
| **AMQP client** | Publisher confirm latency/timeout, NACK/returned; consumer reconnect/ACK/redelivery | Không biết app chịu tác động thế nào |
| **Business** | EventId applied, duplicate, invoice committed, outbox lag, DLQ age | Không chứng minh được nghiệp vụ đúng |

Một dashboard “3/5 cluster nodes up” **không** thay thế việc xem quorum của từng queue.

### 22.2. Các lệnh đọc cấu hình và trạng thái

```bash
# Những nodes đang thuộc cluster và reachable.
rabbitmq-diagnostics cluster_status

# Roles, leader, members của một quorum queue.
rabbitmq-queues quorum_status -p / orders.paid.qq

# Xem node hiện tại có quorum-critical trước maintenance.
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Queue type, message Ready/Unacked, consumer subscriptions.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

# Liệt kê consumers, xem các subscriptions hiện tồn tại.
rabbitmqctl list_consumers -p /

# Xem channels, Unacked và kết nối ở tầng client.
rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged

# Xem bindings/routing.
rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key
```

Các field và output phụ thuộc RabbitMQ version/permissions; dùng `rabbitmqctl help` và `rabbitmq-queues help` của broker đang chạy. Với quorum_status, ghi lại **role, node name, trạng thái member, leader** qua nhiều thời điểm thay vì chỉ copy một snapshot.

### 22.3. Số liệu ứng dụng cần tự ghi

Tên metric dưới đây là **gợi ý instrumentation**, không cam kết RabbitMQ exporter có nguyên tên:

| Metric | Ý nghĩa | Dấu hiệu cần cảnh báo |
| --- | --- | --- |
| `quorum_members_configured` | N của một queue | Thay đổi không dự tính |
| `quorum_members_online` | Members reachable và eligible | Nhỏ hơn quorum threshold |
| `quorum_margin` | Online - quorum required | Bằng 0: mất thêm 1 member sẽ ngừng |
| `quorum_leader_changes_total` | Số lần leader đổi | Tăng liên tục: instability |
| `quorum_election_pause_seconds` | Khoảng không có leader phục vụ | Vượt SLO |
| `quorum_replica_catchup_lag` | Replica chậm log | Member không kịp hồi phục |
| `publisher_confirm_latency_p99` | Từ basicPublish tới confirm | Tăng khi disk/network chậm |
| `publisher_confirm_unknown_total` | Timeout/connection loss | Outbox có nguy cơ resend duplicates |
| `publisher_nack_total` | Broker NACK publish | Cần xử lý kết quả publish |
| `publisher_return_no_route_total` | Unroutable messages | Binding/routing sai |
| `consumer_redelivery_total` | Message được giao lại | Failover/requeue hoặc crash |
| `consumer_unacked_age_seconds` | Delivery đang giữ quá lâu | Handler/ACK timeout |
| `queue_messages_ready` | Backlog chờ delivery | Consumer/downstream chậm |
| `queue_messages_unacked` | Backlog đã giao nhưng chưa ACK | Prefetch/slow handling |
| `outbox_oldest_pending_age_seconds` | Event chưa confirmed publish | Broker/relay outage |
| `billing_business_duplicate_total` | EventId trùng được dedupe | Recovery/republish rates |
| `billing_invoice_commit_total` | Số invoice thực sự commit | Business completion SLO |
| `dlq_oldest_age_seconds` | Lỗi tồn chưa xử lý | Retention/replay risk |

### 22.4. Quorum margin là một chỉ số rất trực quan

Ví dụ:

```text
Queue orders.paid.qq:
  Configured members = 3
  Online members     = 2
  Required majority  = 2

quorum_margin = 2 - 2 = 0

Meaning:
  Queue có thể đang nhận messages,
  nhưng bất kỳ member nào trong hai member khỏe bị mất
  cũng làm queue mất quorum.
```

Đừng chỉ alert khi online nhỏ hơn threshold. Cần cảnh báo **degraded quorum, margin=0** để đội vận hành không vô tình restart một node còn quan trọng.

### 22.5. Readiness vs majority

Một node trả HTTP `/api/overview` hoặc management UI vẫn hiện không đủ chứng minh:

- Queue member đã catch up.
- Leader có thể commit messages.
- Publisher confirms đạt latency mục tiêu.
- Consumer không bị mất ACK.
- Billing đã commit business transaction.

Nên có synthetic publish/consume test **với queue và vhost test riêng**, bounded rate, cộng metrics production chính thức; không gửi message thử vào queue đơn hàng thật nếu không có hợp đồng loại bỏ test events.

## 23. Runbook: chẩn đoán lỗi “queue không phục vụ”

### 23.1. Triage trong vài phút đầu

Khi producer báo confirm timeouts hoặc consumer ngừng nhận:

1. Kiểm tra connection/endpoints và broker logs: client có thực sự kết nối được không?
2. Chạy `cluster_status`: có node/partition bất thường?
3. Chạy `quorum_status` cho **queue bị ảnh hưởng**: member list, leader, members online?
4. Tính `Q = floor(N/2)+1` theo **N configured của queue**.
5. Kiểm tra leader election đang diễn ra hay majority bị mất kéo dài.
6. Kiểm tra disk/memory alarms, storage saturation, network inter-node.
7. Kiểm tra publisher returns, channel exceptions và permissions/routing.
8. Đối chiếu consumer ACKs/Unacked/DLQ và business commits.
9. Bảo vệ event chưa confirmed bằng outbox/retry cùng ID, không mark SENT sớm.
10. Nếu thiếu majority, ưu tiên **phục hồi members/network/storage**, không thao tác phá dữ liệu.

### 23.2. Phân biệt các triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm chứng | Hành động |
| --- | --- | --- | --- |
| 2/3 members khỏe, leader vẫn A, confirms bình thường | Một follower offline | Quorum status | Khôi phục follower; cảnh báo margin=0 |
| 2/3 khỏe nhưng tạm không có leader | Leader vừa hỏng/election | Leader changes, logs | Chờ election bounded, app retry |
| 1/3 members online | **Mất majority** | Queue member online vs threshold | Phục hồi node/network, hạn chế writes |
| Cluster 3/5 online nhưng queue 1/3 | Queue group chỉ A/B/C | Membership list | Không dựa cluster count |
| TCP client tới node D thành công nhưng confirm timeout | Queue leader unreachable/quorum lost | Quorum status, routed op | Chẩn đoán queue, không chỉ LB |
| Client disconnect khi node gateway D down | Gateway hỏng, queue vẫn khỏe | Queue members vẫn 3/3 | Reconnect client tới healthy endpoints |
| Queue có majority nhưng publisher blocked | Disk/memory alarm | Broker alarms/logs | Xử lý storage/resource, backpressure |
| Queue có majority nhưng message unroutable | Missing exchange/binding | Basic.return, bindings | Fix topology, retry same eventId |
| Queue Ready tăng, consumer ACK/s=0 | Consumer lỗi/chậm | Consumer count, Unacked, DB health | Fix application/downstream |
| Queue Unacked cao, redelivery spike | Consumer crash/ACK lost | Logs, delivery tags | Idempotent processing, retry budget |
| Leader flaps nhiều lần | Network jitter/disk/CPU overload | Election logs, node metrics | Fix infrastructure, placement |
| Replica catch-up quá lâu | Storage/network backlog | Quorum status, disk throughput | Theo dõi sync, không restart thêm node |
| Không add_member khi majority lost | Membership change cần consensus | Quorum status | Khôi phục majority trước |
| Confirm ACK nhưng Billing invoice thiếu | ACK khác business commit | Inbox/DLQ/routing/outbox | Reconciliation, audit |
| Upgrade chỉ một node nhưng queue ngừng | Queue đã degraded trước maintenance | Quorum critical, preflight | Khôi phục replica, rollback upgrade |
| AZ outage làm queue mất toàn bộ | Members cùng AZ | Placement mapping | Design AZ-aware membership |

### 23.3. Khi majority vẫn còn: bảo vệ năng lực còn lại

- Tạm dừng những thay đổi topology/membership không cấp thiết.
- Không restart node còn quorum-critical.
- Tập trung khôi phục follower mất kết nối và quan sát catch-up.
- Giảm publisher burst nếu broker disk/network đang căng, giữ outbox pending.
- Kiểm tra publisher confirms và consumer commit vẫn diễn ra.
- Có kế hoạch bảo trì sau khi redundancy phục hồi.

### 23.4. Khi majority mất: ưu tiên phục hồi, không giả vờ “đã publish”

- Dừng/reduce producer retry storms bằng backoff, bounded inflight và outbox.
- Giữ nguyên **stable eventId** để resend sau khi queue phục hồi.
- Điều tra các members còn data, network partition, VM/storage health.
- Khôi phục đủ members để có majority hợp lệ nếu có thể.
- **Không force-delete/reset/wipe queue data** chỉ để “service xanh”.
- Nếu phần lớn members mất vĩnh viễn, chuyển quy trình disaster recovery, xác minh backups/RPO/RTO và reconciliation với nguồn business events.
- Sau recovery, so số outbox events với publisher confirms/inbox business records; kiểm tra lost/duplicate và DLQ.

### 23.5. Khi leader election lặp lại

Leader flapping có thể do:

- Inter-node connectivity thay đổi nhanh.
- Node CPU scheduler bị starved, VM pause hoặc disk I/O latency cao.
- Thời gian suspend/resume dài.
- Node bị probes/automation restart quá thường xuyên.
- Unbalanced leader placement và tài nguyên quá tải.

Không tăng timeout vô hạn như một giải pháp duy nhất. Đo p95/p99 network/disk, node logs và quyết định resource/placement phù hợp.

### 23.6. Khi operator muốn xóa một member “đang hỏng”

Trước hết hỏi:

1. Nó là **mất kết nối tạm thời** hay **mất node vĩnh viễn**?
2. Có quorum để commit membership change không?
3. Member còn chứa dữ liệu Raft quan trọng nào?
4. Có node mới đủ tài nguyên, vị trí AZ thích hợp để thay thế?
5. Sau thao tác sẽ còn bao nhiêu members/đa số?
6. Có runbook rollback và ý kiến team sở hữu dữ liệu chưa?

Không dùng `forget_cluster_node` hay `delete_member` tùy tiện; thay đổi membership có thể tác động nhiều queue groups.

## 24. Tác động của resource alarms, flow control và disk I/O

Ngay cả khi quorum 2/3 còn khỏe, broker có thể từ chối/chặn một phần traffic vì:

- Disk free-space alarm.
- Memory high watermark.
- Network congestion/partition và inter-node latency.
- Fsync/storage throughput không đủ.
- Queue length/max-length policy.
- CPU saturation hoặc nhiều queue leaders dồn một node.
- Consumer prefetch/credit hoặc downstream xử lý chậm.

### 24.1. Publisher confirms phản ánh áp lực hệ thống

Ví dụ:

```text
Queue 3 members có 3/3 online.
Broker đĩa chậm → commit Raft log chậm.
Publisher confirm p99: 20ms → 2500ms.
Application confirm timeout=1000ms.

Application thấy UNKNOWN tăng dù queue vẫn có majority.
Nếu retry liên tục cùng tốc độ, tạo thêm load và duplicates.
```

Giải pháp nên tập trung:

- Quan sát disk I/O, network giữa members, Raft/confirm latency.
- Điều chỉnh producer rate và bounded in-flight.
- Timeout phù hợp p99 thực tế, có jitter/backoff và outbox.
- Không tăng publisher concurrency vô hạn để “vượt” slow disk.
- Duy trì metrics queue Ready/Unacked và business SLO.

### 24.2. Quorum queue không phải cache dữ liệu trong RAM

Quorum queue định hướng **durable replicated storage**. Disk/volume là thành phần quyết định độ tin cậy và throughput; không dùng ephemeral storage cho replicas có ý nghĩa HA nếu yêu cầu chịu node restart.

### 24.3. Quorum queue khác replicated database transaction

Raft đảm bảo đồng thuận cho **trạng thái của queue**, không thực hiện transaction đồng bộ với business DB hoặc external payment API. Nếu publisher confirm thành công rồi Billing DB transaction thất bại, cần retry/DLX/compensation chứ không thể “rollback Raft commit theo SQL transaction”.


## 25. Bài tập tình huống và đáp án

**Câu 1.** Quorum queue có 3 members. Cần bao nhiêu member online và liên lạc được để tiếp tục consensus?

**Đáp án:** **2/3**. Công thức `floor(N/2)+1`.

**Câu 2.** Queue có 5 members, hai members offline. Queue còn đủ majority không?

**Đáp án:** Có, nếu ba members còn lại có thể liên lạc và có leader hợp lệ: `3/5`.

**Câu 3.** Queue có 4 members, hai members offline. Queue có majority không?

**Đáp án:** Không. Cần 3/4, còn 2/4 không phải hơn một nửa.

**Câu 4.** Vì sao group size lẻ thường hiệu quả hơn chẵn?

**Đáp án:** Ví dụ 3 và 4 members đều chịu mất tối đa một member, nhưng group 4 tốn thêm replica. Nhóm lẻ thường cân bằng fault tolerance và chi phí.

**Câu 5.** Cluster có 5 nodes online 3 nodes, vậy mọi queue 3-member còn hoạt động đúng không?

**Đáp án:** Không. Một queue có thể chỉ chứa members trên hai nodes đã chết và một node sống, tức còn 1/3; phải xem membership riêng của queue.

**Câu 6.** Mất một follower trong queue ba members, leader còn khỏe. Queue có bắt buộc bầu leader mới không?

**Đáp án:** Không. Leader cũ vẫn có thể hoạt động với follower còn lại, đạt 2/3.

**Câu 7.** Khi queue còn 2/3, nếu thêm một member bị mất thì điều gì xảy ra?

**Đáp án:** Chỉ còn 1/3, mất majority. Vì vậy trạng thái 2/3 là **degraded** và cần cảnh báo, dù queue vẫn chạy.

**Câu 8.** Nếu leader hỏng nhưng hai followers còn khỏe, chuyện gì xảy ra?

**Đáp án:** Hai followers có thể bầu leader mới, có khoảng dừng trong election rồi phục vụ trở lại. Publisher confirms có thể trễ/NACK/UNKNOWN.

**Câu 9.** Nếu leader vẫn online nhưng bị cô lập khỏi cả hai followers, leader có được tự nhận writes tiếp vô hạn không?

**Đáp án:** Không. Nó chỉ có 1/3, thiếu majority, không thể commit queue state changes theo Raft.

**Câu 10.** Partition A | B,C của queue 3 members: phía nào có thể phục vụ queue?

**Đáp án:** Phía **B,C** có 2/3, khi bầu/duy trì leader hợp lệ. A là minority không thể commit state changes độc lập.

**Câu 11.** Hai phía partition đều có thể đạt majority trong một group ba members không?

**Đáp án:** Không nếu chúng không chia sẻ members và giao thức bảo đảm đúng. Hai tập đa số bất kỳ phải có phần giao, nên ngăn hai nhóm độc lập commit hai lịch sử xung đột.

**Câu 12.** Client vẫn TCP connected tới A minority. Điều đó có nghĩa publish sẽ thành công không?

**Đáp án:** Không. Gateway connection up không thay thế quorum; operations có thể bị chờ, timeout hoặc lỗi.

**Câu 13.** Trong một cluster 5 nodes, node D không host queue Q nhưng mọi clients đang nối D. D chết thì Q có mất majority không?

**Đáp án:** Không vì D không phải member của Q. Nhưng client connections có thể đứt và cần reconnect.

**Câu 14.** Một message đã publisher-confirmed trên quorum 3 members. Một follower bị hỏng vĩnh viễn; còn leader + follower online. Message có an toàn trong giả định quorum không?

**Đáp án:** Đã quorum-confirmed, message nằm trong state đã commit và majority còn có thể hoạt động. Vẫn phải duy trì storage, không phá hủy các members còn lại.

**Câu 15.** Publisher chưa nhận confirm rồi leader failover. Có thể khẳng định message chưa tới broker không?

**Đáp án:** Không. Outcome là **UNKNOWN**. Retry cùng eventId và consumer idempotent.

**Câu 16.** Vì sao `basicPublish` return không thay `publisher confirm ACK`?

**Đáp án:** Return từ Java API không chứng minh broker đã replicate tới quorum. Publisher confirms mới cung cấp kết quả chấp nhận publish.

**Câu 17.** Confirm ACK có tự chứng minh Billing đã tạo invoice không?

**Đáp án:** Không. Billing còn phải consume, commit DB và ACK delivery. Cần quan sát business outcome.

**Câu 18.** Sau leader election, một message đã deliver nhưng consumer ACK thất lạc. Có thể được giao lại không?

**Đáp án:** Có. Consumer phải idempotent theo eventId, ACK sau DB commit.

**Câu 19.** `prefetch=20` có nghĩa queue cần 20 Raft members không?

**Đáp án:** Không. Prefetch là hạn mức Unacked deliveries của consumer; quorum group size là số replicas.

**Câu 20.** Có thể bật global QoS trên consumer channel của quorum queue không?

**Đáp án:** Quorum queues không hỗ trợ global QoS prefetch; dùng per-consumer prefetch.

**Câu 21.** Thêm D/E vào cluster đang có quorum queue members A/B/C, Q tự thành 5 members không?

**Đáp án:** Không mặc định. Cần add_member/grow hoặc cơ chế reconciliation được bật/cấu hình phù hợp, rồi kiểm tra membership.

**Câu 22.** Khi Q chỉ còn 1/3, có thể dùng add_member D để tự nâng Q lên 2/4 rồi phục vụ không?

**Đáp án:** Không đơn giản như vậy. Membership change cũng cần quorum hiện hành; phải khôi phục majority hoặc dùng disaster recovery được hỗ trợ.

**Câu 23.** `rabbitmq-queues rebalance quorum` có đổi membership Q từ A/B/C sang C/D/E không?

**Đáp án:** Không. Rebalance leader placement; muốn thay replica hosting nodes phải quản lý membership.

**Câu 24.** Ba replicas trên ba nodes nhưng cùng AZ có chịu được mất AZ đó không?

**Đáp án:** Không. Cùng failure domain khiến mất 3/3; cần placement qua nhiều AZ và verify thật.

**Câu 25.** Trong RabbitMQ 4.4, cơ chế nào hỗ trợ phân phối members qua AZ?

**Đáp án:** AZ-aware member placement sử dụng node tags và cấu hình/policy placement tag; phải xác minh broker version và member status.

**Câu 26.** C đang offline, A/B online 2/3. Có nên restart B ngay để nâng cấp không?

**Đáp án:** Không khi chưa khôi phục redundancy hoặc có kế hoạch an toàn. Restart B còn 1/3, queue mất majority. Kiểm tra `check_if_node_is_quorum_critical`.

**Câu 27.** Quorum còn 3/3 nhưng publisher confirms p99 tăng mạnh. Chỉ có thể do Raft mất majority không?

**Đáp án:** Không. Disk I/O, network, memory/disk alarm, flow control, queue policy hoặc client bottlenecks đều có thể gây chậm.

**Câu 28.** Queue có majority nhưng consumer ngừng ACK và Unacked tăng. Đó là lỗi majority không?

**Đáp án:** Chưa chắc. Consumer handler/downstream DB có thể chậm hoặc lỗi, prefetch giữ deliveries. Cần kiểm tra application và broker cùng lúc.

**Câu 29.** Quorum queue có bảo đảm một invoice cho mỗi OrderPaid dù publisher/consumer retry nhiều lần không?

**Đáp án:** Không tự động. Cần stable eventId, transactional inbox/unique constraints, ACK sau commit, outbox để bảo vệ publish.

**Câu 30.** Vì sao khi mất majority không nên vội reset node hoặc xóa queue rồi tạo mới?

**Đáp án:** Có thể phá dữ liệu Raft đã commit, làm mất messages quan trọng hoặc làm recovery khó hơn. Cần khôi phục nodes/network, kiểm tra RPO/RTO và có phương án DR/reconciliation được duyệt.

**Câu 31.** Một queue 5 members mất leader và một follower. Nó còn đủ quorum không?

**Đáp án:** Có thể, nếu ba members còn lại online, liên lạc được và bầu leader hợp lệ: 3/5 là majority.

**Câu 32.** Quorum có 2/3, thêm node mới D và chuyển membership với mục tiêu 5 có được coi tự động là 4/5 ngay không?

**Đáp án:** Không. Membership thay đổi phải được commit và replica mới cần đồng bộ; không tự giả định mọi bước đã hoàn tất. Trạng thái cụ thể phải đọc qua quorum_status.

## 26. Checklist thiết kế và vận hành

### 26.1. Trước khi tạo queue

- [ ] Đã xác định queue thực sự cần replicated durability/HA, không phải temporary RPC reply queue?
- [ ] Đã hiểu quorum queue có leader/followers, consensus và cost replication?
- [ ] Đã tính `Q=floor(N/2)+1` theo **members của queue**?
- [ ] Đã chọn group size 3/5 theo yêu cầu chịu lỗi và chi phí?
- [ ] Đã bảo đảm cluster đủ nodes để host members trên nodes riêng biệt?
- [ ] Đã xác định failure domains (AZ/rack/power/network)?
- [ ] Nếu dùng RabbitMQ 4.4, AZ-aware placement đã cấu hình và kiểm chứng?
- [ ] Đã chọn quorum type khi declare, không redeclare classic queue hiện hữu thành quorum?
- [ ] Có durable queue, durable exchange/binding và persistent messages theo contract?
- [ ] Có TLS, vhost permissions, user và secret quản lý đúng?
- [ ] Broker nodes dùng storage bền vững và có backup/DR plan?
- [ ] Đã benchmark quorum throughput/latency theo message size và số members?

### 26.2. Trước khi deploy publisher và consumer

- [ ] Publisher bật confirms và xử lý ACK/NACK/UNKNOWN?
- [ ] Với `mandatory=true` có xử lý `basic.return`/unroutable?
- [ ] Publisher giữ stable `eventId` qua retry/outbox?
- [ ] Không mark outbox SENT chỉ từ `basicPublish` return?
- [ ] Client có failover endpoints/reconnect/backoff, không chỉ một hostname chết là ngừng vĩnh viễn?
- [ ] Có bounded outstanding publishes/bytes, không retry storm khi quorum lost?
- [ ] Consumer dùng manual ACK hoặc Spring AUTO **sau business commit**?
- [ ] Consumer idempotent theo eventId và có DB unique constraint?
- [ ] Đã phân biệt deliveryTag/confirm sequence number và business eventId?
- [ ] Prefetch per consumer hữu hạn; không bật global QoS cho quorum queue?
- [ ] Có DLX/DLQ và retry/backoff, không NACK requeue nóng vô hạn?
- [ ] Có monitoring publisher confirms/returns và business commits?

### 26.3. Trước khi dừng hoặc thay thế node

- [ ] Đã chạy `cluster_status` và `quorum_status` cho các queue liên quan?
- [ ] Đã kiểm tra node là quorum-critical chưa?
- [ ] Có queue nào đã degraded 2/3 hoặc 3/5 sát threshold không?
- [ ] Đã kiểm tra Raft leader placement và member catch-up?
- [ ] Chỉ một member có nguy cơ offline trên mỗi group 3-member tại một thời điểm?
- [ ] Nếu thay node, đã grow/add member mới và chờ sync trước shrink/remove cũ khi cần?
- [ ] Có kế hoạch rollback nếu leader election/confirm latency vượt ngưỡng?
- [ ] Kubernetes probes và graceful shutdown được kiểm tra?
- [ ] CMR (nếu dùng) đã bật/config đúng và hiểu giới hạn?
- [ ] Có dashboard theo dõi majority health, consumer redelivery và business outcomes?

### 26.4. Khi đang xảy ra sự cố

- [ ] Phân biệt gateway connectivity với queue majority?
- [ ] Phân biệt leader election tạm thời với mất majority kéo dài?
- [ ] Ghi nhận tất cả publish confirms UNKNOWN, không coi là chắc chắn thất bại?
- [ ] Giữ outbox/retry cùng eventId, không sinh business event mới?
- [ ] Dừng thao tác bảo trì trên các nodes còn quorum-critical?
- [ ] Ưu tiên khôi phục member/network/disk thay vì xóa Raft state?
- [ ] Không force-delete queue/reset volume trước đánh giá RPO/RTO?
- [ ] Sau recovery đối soát publisher confirms, DLQ và business effects?
- [ ] Có postmortem/chaos test cải thiện quy trình?

## 27. Tổng kết

**Một quorum queue tiếp tục phục vụ khi nhóm replicas của chính queue đó có đa số thành viên có thể liên lạc và duy trì leader hợp lệ — đồng thời hạ tầng, client và các phụ thuộc cần thiết vẫn đủ khỏe để thực hiện công việc.**

Ghi nhớ:

1. **Đa số tính trên queue members, không phải cluster node count.** Group 3 cần 2, group 5 cần 3. Một cluster 5 nodes còn 3 nodes online vẫn có thể chứa một queue chỉ còn 1/3 members.
2. **Raft bảo vệ safety qua majority.** Minority không tự commit log độc lập; khi leader mất mà còn majority, followers có thể bầu leader mới.
3. **Có majority không đồng nghĩa zero downtime.** Election, inter-node network, disk, flow control và client recovery vẫn làm publish/consume tạm gián đoạn.
4. **Publisher confirms gắn với replicated commit.** Timeout có thể là UNKNOWN, đòi retry cùng event ID và idempotent consumers.
5. **Consumer ACK khác publisher confirm.** Quorum queue không tự đảm bảo exactly-once invoice/payment; business transaction và duplicate guard vẫn cần.
6. **Membership được quản lý rõ ràng.** Thêm cluster nodes không tự thêm quorum replicas; CMR có điều kiện, membership changes cần quorum.
7. **Placement qua AZ và maintenance preflight là điều kiện sống còn.** Không restart node quorum-critical hoặc đặt mọi members cùng failure domain.
8. **Mất majority không phải lý do xóa data.** Khôi phục quorum có kiểm soát và thực hiện DR/reconciliation nếu cần.
9. **Đo cả safety, liveness và business outcome.** Không chỉ đo số nodes up hoặc queue length.

### Tóm tắt hình ảnh

```mermaid
flowchart TB
    P["Publisher<br/>stable eventId + confirms"] --> L["Quorum Queue Leader"]
    L --> R1["Follower 1"]
    L --> R2["Follower 2"]
    R1 --> M{"Majority online<br/>và leader hợp lệ?"}
    R2 --> M
    L --> M
    M -->|"Có"| OK["Raft commit<br/>publisher confirm<br/>deliver + consumer ACK"]
    M -->|"Không"| HOLD["Consensus không tiến triển<br/>timeout / wait / recovery"]
    OK --> C["Idempotent consumer<br/>business DB commit"]
    HOLD --> REC["Khôi phục member/network<br/>retry same eventId, backoff"]
```

**Câu hỏi cuối:** Nếu một queue 3-member của hệ thống đặt hàng còn 2/3 healthy, bạn có đủ thông tin và quy trình để biết **node nào không được phép restart**, publisher nào đang có confirm UNKNOWN và business event nào cần reconcile sau failover không?

### Tài liệu tham khảo chính thức

- [RabbitMQ — Quorum Queues: Leader Election, Fault Tolerance, Data Safety, Availability, Membership](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Clustering and Network Partitions (4.3+)](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Queues and Routing](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Disk and Memory Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Kubernetes Deployment Guide](https://www.rabbitmq.com/docs/kubernetes)
- [Spring AMQP — RabbitTemplate Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Resilience and Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
