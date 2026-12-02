# Thêm, bớt thành viên và tái cân bằng leader của RabbitMQ quorum queue

## 1. Bài toán vận hành: mở rộng cluster có làm queue an toàn hơn?

Một đội vận hành đang chạy RabbitMQ cluster có ba nodes `rabbit@a`, `rabbit@b`, `rabbit@c`. Queue `billing.orders.qq` là **quorum queue**, gồm một **leader** và hai **followers**. Đội DevOps cần thực hiện ba thay đổi:

1. Mở rộng cluster thêm `rabbit@d` và `rabbit@e` để một quorum queue quan trọng có thể chịu mất hai thành viên.
2. Thay node `rabbit@b` bằng `rabbit@d` vì máy B sắp ngừng sử dụng.
3. Sau khi nâng cấp, phần lớn quorum queue leaders tập trung ở A, gây quá tải CPU/disk; cần phân phối vai trò leader đều hơn.

Những yêu cầu này nghe giống nhau, nhưng liên quan đến **ba khái niệm khác nhau**:

- **Thêm node vào RabbitMQ cluster:** node mới tham gia cluster metadata và network.
- **Thêm/bớt thành viên của một quorum queue:** thay đổi danh sách Raft replicas lưu log queue.
- **Tái cân bằng leader:** chuyển vai trò leader giữa **các thành viên hiện có** để chia tải.

Nhầm lẫn ba hoạt động này có thể dẫn đến kết quả nguy hiểm: cluster tăng từ ba lên năm nodes nhưng queue vẫn chỉ có ba thành viên; operator bớt thành viên trước khi thêm bản sao thay thế; hoặc chạy `rebalance quorum` rồi tưởng rằng các replicas đã được chuyển sang availability zone khác.

Bài này thuộc chương **Quorum queue**, chủ đề trực tiếp **“Thêm, bớt thành viên và tái cân bằng leader”** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Phạm vi module là xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, exchange, queue, binding, routing, Java/Spring AMQP, publisher confirm, consumer ACK, retry/dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa `cluster membership`, `quorum queue membership`, `leader` và `follower`.
2. Tính quorum threshold trước, trong và sau khi thay đổi số replicas.
3. Đọc trạng thái thành viên/leader trước khi ra lệnh thay đổi.
4. Phân biệt `add_member` với `grow`, `delete_member` với `shrink`.
5. Thiết kế trình tự thêm/bớt an toàn khi mở rộng 3 → 5 members hoặc thay node A/B/C → A/C/D.
6. Giải thích vì sao thay đổi membership cần **đa số thành viên hiện tại** và vì sao mất quorum không thể được sửa đơn giản bằng thêm thành viên mới.
7. Dùng `rabbitmq-queues rebalance quorum` có phạm vi, hiểu nó **không thay membership**.
8. Phân biệt leader locator với runtime leader rebalancing, và kiểm tra ảnh hưởng của leader transfer.
9. Hiểu Continuous Membership Reconciliation (CMR), giới hạn, triggers, target group size.
10. Chọn placement theo failure domains/AZ phù hợp và tính đến thay đổi RabbitMQ 4.4.
11. Viết ví dụ Java/Spring AMQP định nghĩa quorum queue và giữ publisher confirms/consumer acknowledgements an toàn khi leader di chuyển.
12. Thiết kế lab, checklist phê duyệt, rollback, monitoring, bài tập và runbook xử lý sự cố.

> **Phạm vi phiên bản:** Lệnh trong tài liệu dựa trên hướng dẫn quản lý quorum queue và manual `rabbitmq-queues` hiện hành của RabbitMQ 4.4 (cuối năm 2026). Một số tham số và cách đặt thành viên thay đổi theo phiên bản. Kiểm tra `rabbitmq-diagnostics server_version`, `rabbitmq-queues help`, tài liệu tương ứng với **broker thực chạy** trước khi sửa production.

## 2. Ba đối tượng cần phân biệt tuyệt đối

### 2.1. Cluster nodes không đồng nghĩa quorum queue members

```mermaid
flowchart TB
    CL["RabbitMQ Cluster<br/>A · B · C · D · E"]
    CL --> Q1["billing.orders.qq<br/>members A,B,C<br/>leader A"]
    CL --> Q2["payments.retry.qq<br/>members C,D,E<br/>leader E"]
    CL --> Q3["audit.critical.qq<br/>members A,B,C,D,E<br/>leader C"]
```

Với cùng một cluster năm nodes:

- `billing.orders.qq` có **3 thành viên**: chịu mất tối đa một member nếu hai members còn lại khỏe.
- `payments.retry.qq` có **3 thành viên** khác: cũng chịu mất tối đa một member trong chính group C/D/E.
- `audit.critical.qq` có **5 thành viên**: chịu mất tối đa hai members, nếu ba members còn lại có thể đồng thuận.

Việc cluster còn 3/5 nodes không chứng minh tất cả queues còn quorum; phải xét **danh sách thành viên của từng queue**.

### 2.2. Một leader và những followers của mỗi queue

Quorum queue dùng Raft:

- **Leader:** xử lý các thay đổi trạng thái queue và phối hợp nhân bản log.
- **Follower:** giữ bản sao log Raft và tham gia consensus; có thể được bầu làm leader khi hợp lệ.
- **Member:** một trong các Raft replicas được cấu hình cho queue; mỗi member ở một RabbitMQ node.
- **Quorum/majority:** số members tối thiểu phải cùng tham gia để commit state changes.

```text
billing.orders.qq
  A = leader
  B = follower
  C = follower

Tăng cluster nodes thêm D,E:
  A = leader
  B = follower
  C = follower

Không có members D,E nếu chưa thêm/grow hoặc
cơ chế reconciliation được bật và hoàn tất.
```

### 2.3. Leader rebalancing không phải member placement

| Hoạt động | Thay đổi nodes chứa replica? | Thay đổi leader? | Phục vụ mục tiêu |
| --- | --- | --- | --- |
| `add_member` | **Có**, cho một queue | Không nhất thiết | Tăng nhóm members của queue |
| `delete_member` | **Có**, cho một queue | Có thể nếu xóa current leader | Bớt một member đã được chọn |
| `grow` | **Có**, theo tập queues và target node | Không nhất thiết | Thêm replicas hàng loạt |
| `shrink` | **Có**, xóa members đặt trên target node | Có thể | Decommission node |
| `rebalance quorum` | **Không** | **Có**, trong phạm vi members hiện hữu | Chia đều vai trò leader |
| `queue-leader-locator` | Không trực tiếp | Chọn leader **ban đầu** khi declare | Phân bổ leaders cho queues mới |
| `CMR` | Có, theo target group size khi đủ điều kiện | Không phải mục tiêu chính | Tự cố gắng bổ sung members |

**Bất biến quan trọng:** Sau lệnh `rebalance quorum`, nếu Q có members A/B/C, Q **vẫn** có members A/B/C. Nó không tự di chuyển C sang D và không tự mở rộng số replicas.

### 2.4. Cấu hình khi khai báo khác quản lý một queue đã tồn tại

- `x-queue-type=quorum`: quyết định loại queue tại declaration; không thể đổi classic queue đang tồn tại thành quorum chỉ bằng redeclare cùng tên.
- `x-quorum-initial-group-size=3`: số thành viên ban đầu, **không phải nút điều khiển membership động**.
- `x-quorum-target-group-size`: có thể chỉ định target cho CMR khi cơ chế đó được bật; không tự làm mọi queue phát triển khi chưa đáp ứng điều kiện.
- `queue-leader-locator`: ảnh hưởng lựa chọn leader ban đầu, không thay thế công cụ rebalance existing leaders.

## 3. Công thức đa số và rủi ro ở trạng thái trung gian

Với `N` là **số thành viên thực sự cấu hình của một quorum queue**, đa số cần:

\[
Q(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

Số members có thể mất khi còn đủ quorum (với các members còn lại khỏe và kết nối được):

\[
F(N)=N-Q(N)
\]

| N members | Q cần | Chịu lỗi F | Nhận xét |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Không có dự phòng |
| 2 | 2 | 0 | Cần cả hai online |
| 3 | 2 | 1 | Điểm cân bằng HA phổ biến |
| 4 | 3 | 1 | Thêm từ 3 thành 4 **chưa** tăng chịu lỗi |
| 5 | 3 | 2 | Tăng chịu lỗi lên hai members |
| 6 | 4 | 2 | Thêm replica nhưng không tăng F |
| 7 | 4 | 3 | Chi phí cao hơn, cần benchmark |

### 3.1. Từ 3 → 5 không được “nhảy” qua quorum trung gian

```text
Bước 0: configured A,B,C       N=3, quorum=2
Bước 1: add D → A,B,C,D        N=4, quorum=3
Bước 2: add E → A,B,C,D,E      N=5, quorum=3

Kết thúc: chịu được mất tối đa hai members khỏe mạnh.

Nhưng trong Bước 1:
  group 4 members cần 3
  → không phải "thêm D nghĩa là ngay lập tức tốt hơn".
```

**Không chỉ đếm N:** member mới D phải đồng bộ log đủ để tham gia consensus/election đáng tin cậy. Không dùng việc lệnh add trả success làm bằng chứng đã đạt 4 healthy replicas, nhất là khi storage/network chậm.

### 3.2. Từ 5 → 3 cũng có trạng thái chuyển tiếp

```text
Bước 0: A,B,C,D,E    5 members, quorum=3
Bước 1: bỏ E         4 members, quorum=3
Bước 2: bỏ D         3 members, quorum=2
```

Trong lúc chỉ còn bốn members, nếu một trong ba members đang healthy có vấn đề nữa, queue có thể rơi xuống 2/4 và mất quorum.

Không thực hiện hai lệnh delete liên tiếp mà không **verify healthy members/leader/replication** sau bước đầu.

### 3.3. Thay node một-vào-một

Ban đầu Q trên A/B/C, cần thay B bằng D:

```text
An toàn hơn về trình tự:
  A,B,C → A,B,C,D → A,C,D
    N=3       N=4       N=3
   Q=2        Q=3       Q=2

Không nên:
  A,B,C → A,C → A,C,D
    N=3     N=2    N=3
   Q=2      Q=2    Q=2
```

Cả hai luồng đều có thời điểm không tăng fault tolerance. Nhưng **thêm D trước khi bớt B** tránh chủ động hạ thành nhóm hai members, vốn không chịu được mất một member nào.

**Điều kiện trước khi bỏ B:** D đã có mặt, trạng thái healthy/catch-up phù hợp, còn đủ majority và xác nhận B không chứa thông tin chỉ nó mới có thể phục hồi.

### 3.4. “Thêm thành viên” không phải một nút cứu queue đã mất quorum

Queue A/B/C chỉ còn A có thể truy cập; B/C bị mất:

- N đang cấu hình = 3.
- Quorum cần = 2.
- Chỉ một member hiện hữu khỏe.
- **Không đủ consensus để commit thay đổi membership.**

Không thể chỉ chạy `add_member ... rabbit@d` rồi tuyên bố “nay có A+D là 2 members, đã cứu queue”. Membership change cũng cần quorum. Hãy khôi phục kết nối hoặc dữ liệu của ít nhất một member hiện tại, hoặc đi theo disaster recovery được phê duyệt.

## 4. Các bất biến an toàn khi thay membership

Trước mọi lệnh thay đổi member, kiểm tra:

1. **Đúng queue/vhost:** tên queue giống nhau ở hai vhosts là hai tài nguyên khác nhau.
2. **Đúng kiểu quorum:** lệnh dành cho quorum queue; không áp dụng giả định cho classic queue.
3. **Đúng group hiện tại:** snapshot members, leader, nodes online và placements, không suy từ cluster size.
4. **Đủ majority trước khi reconfigure:** thay đổi membership phải được group chấp nhận.
5. **Không mất majority trong bước kế tiếp:** tính N/Q sau thao tác theo trạng thái thực.
6. **Có member mới healthy/catch-up:** không coi pending replication như bản sao sẵn sàng.
7. **Không thay hai nodes quan trọng cùng lúc:** đặc biệt với queue chỉ có 3 members.
8. **Không xóa/force reset volume:** thay đổi cluster identity hoặc dữ liệu Raft sai cách có thể không phục hồi được.
9. **Publisher confirms và consumer ACK đang theo dõi:** leader election/connection disruptions có thể gây UNKNOWN/redelivery.
10. **Có quy trình dừng/rollback:** nếu thêm member lỗi, không tiếp tục xóa node cũ.
11. **Đã đánh giá failure domain:** ba replicas ở cùng rack/AZ không chống mất rack/AZ.
12. **Phân quyền và phê duyệt:** thao tác quản trị membership khác với quyền publish/consume thông thường.

### 4.1. Phân biệt safety và liveness

- **Safety:** không tạo hai lịch sử queue mâu thuẫn; committed entries được Raft bảo vệ trong giả định majority còn phù hợp.
- **Liveness:** vẫn có leader, vẫn publish/consume, người dùng thấy tiến độ.

Thêm member không đủ ổn định, rebalance leader dồn dập hoặc resource alarm có thể gây **pause tạm thời** dù tính nhất quán dữ liệu được giữ.

### 4.2. Không cố bảo đảm zero downtime bằng cách bỏ publisher confirms

Khi thay leader/member, một publish có thể được broker chấp nhận nhưng confirm không đến publisher. Trạng thái là **UNKNOWN**, không phải chắc chắn failed.

Cách xử lý là:

```text
Business DB transaction → outbox eventId ổn định
  → publish với publisher confirms
  → ACK + đúng routing → mark SENT
  → NACK/timeout/connection lost → retry có backoff cùng eventId
  → downstream consumer idempotent
```

Không đánh dấu outbox `SENT` sớm hoặc sinh logical event ID mới để che các lần gửi lại.

## 5. Preflight: đọc trạng thái trước khi làm thay đổi

Đây là các **lệnh chỉ đọc**; dùng trên cluster lab hoặc production theo quyền truy cập được cấp, không làm thay đổi queue membership.

```bash
# Phiên bản server — kiểm tra cú pháp theo bản thực.
rabbitmq-diagnostics server_version

# Các node trong RabbitMQ cluster.
rabbitmq-diagnostics cluster_status

# Quan trọng nhất: leader + danh sách members của đúng queue.
rabbitmq-queues quorum_status -p / billing.orders.qq

# Có an toàn để bảo trì node hiện tại?
rabbitmq-diagnostics check_if_node_is_quorum_critical

# Queue metadata/Ready/Unacked/consumers.
rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged consumers

# Routing/binding của ứng dụng.
rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key

# Trợ giúp cú pháp từng version.
rabbitmq-queues help
```

### 5.1. Snapshot trước thay đổi

Ghi lại dưới dạng bảng runbook, không cần tạo thêm file cho bài học này:

| Trường | Ví dụ | Vì sao cần |
| --- | --- | --- |
| Broker version | 4.4.x | Biết chính xác capabilities |
| Vhost | `/` | Không sửa nhầm queue cùng tên |
| Queue name | `billing.orders.qq` | Mục tiêu thao tác |
| Queue type | quorum | Validate |
| Configured members | A/B/C | Tính N/Q |
| Online members | A/B/C | Biết degraded không |
| Leader | A | Xác định rủi ro transfer |
| AZ/rack của mỗi member | A:az1 B:az2 C:az3 | Failure domain |
| Queue Ready/Unacked | 20/5 | Baseline traffic |
| Confirm p95/p99 | theo đo thực | Theo dõi biến động |
| Current source of outbox | Order DB | Recovery sau UNKNOWN |
| Số queues leaders/node | theo đo thực | Đánh giá rebalance |

### 5.2. Tại sao kiểm tra `quorum_status` quan trọng hơn chỉ `cluster_status`?

Cluster có thể còn bốn trên năm nodes nhưng queue Q chỉ nằm A/B/C, trong đó A/B bị hỏng. Khi ấy Q chỉ còn 1/3, dù cluster còn 3/5 online.

### 5.3. Công cụ kiểm tra node quorum-critical

`rabbitmq-diagnostics check_if_node_is_quorum_critical` trả trạng thái để giúp nhận biết việc dừng **node được kiểm tra** có thể làm một quorum queue/stream mất majority. Nó là preflight gate hữu ích trước rolling restart, nhưng không thay thế kiểm tra disk, Khepri metadata, node membership hoặc AZ distribution.

### 5.4. Kiểm tra quyền/đích lệnh

Các lệnh `rabbitmq-queues` là lệnh **quản trị**, không được thực thi bởi runtime application user nếu không có trách nhiệm vận hành. Trên Windows dùng `rabbitmq-queues.bat` nếu cài RabbitMQ native; ví dụ bash giả định shell có CLI và network tới node quản trị.

## 6. Khai báo quorum queue mới với group size đúng

### 6.1. Tham số khai báo

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "quorum",
    "x-quorum-initial-group-size", 3
);

channel.queueDeclare(
    "billing.orders.qq",
    true,   // durable
    false,  // exclusive=false
    false,  // autoDelete=false
    args);
```

Đây là **initial group size** tại declaration. Đối với queue đã tồn tại:

- Redelcare với giá trị `x-quorum-initial-group-size=5` không phải cách thêm members.
- Đổi `x-queue-type` từ classic sang quorum trên queue cùng tên có thể gây `PRECONDITION_FAILED`.
- Muốn tăng/bớt replicas phải dùng **member management** hoặc CMR đã cấu hình.
- RabbitMQ default initial group size thường là 3; cluster phải có cấu hình nodes/members thực tế phù hợp.

### 6.2. Số members không thể nhiều hơn số cluster nodes khả dụng để host

Một quorum queue không đặt hai members trên cùng RabbitMQ node. Nếu muốn 5 members, cần **ít nhất 5 cluster nodes** và đủ điều kiện placement. Khi khai báo trong cluster 5 nodes, queue ba members thường chỉ chiếm ba nodes, không tự dùng cả năm.

### 6.3. Policy cấu hình target khác initial

| Thiết lập | Mục đích | Áp dụng khi nào |
| --- | --- | --- |
| `x-queue-type` | Chọn quorum queue | Khi khai báo |
| `x-quorum-initial-group-size` | Số members ban đầu | Khi khai báo |
| `quorum_queue.continuous_membership_reconciliation.enabled` | Bật CMR | Broker config |
| `target-group-size` (policy) | Mục tiêu group size với CMR | Khi CMR hoạt động |
| `x-quorum-target-group-size` | Mục tiêu per-queue cho CMR | Queue argument, không tự động thay active membership |
| `queue-leader-locator` | Quy tắc chọn initial leader | Policy/config |
| `member-placement-tag` (4.4+) | Bố trí member theo node tag/AZ | Placement policy |

## 7. Thêm một member: `rabbitmq-queues add_member`

### 7.1. Cú pháp chính thức

```bash
rabbitmq-queues add_member [-p <vhost>] <queue-name> <node>
```

Ví dụ **chỉ chạy trong cluster lab được phép sửa**:

```bash
rabbitmq-queues add_member \
  -p / billing.orders.qq rabbit@d
```

Mục tiêu: thêm một replica của `billing.orders.qq` vào node D, nếu node thuộc cluster, chưa host member của Q, cluster/queue đủ điều kiện.

### 7.2. Các điều kiện phải đạt

- Queue Q hiện còn **majority** và có leader hoạt động.
- Target node D **đã join cluster**, reachable, đủ disk/memory/network.
- D **chưa là member của Q**, không bị cấu hình/placement conflict.
- ACL/quyền và phiên bản CLI hỗ trợ lệnh.
- Phải có capacity để truyền/catch-up Raft log.
- Đang có đủ redundancy cho bước chuyển tiếp, không đồng thời bảo trì members khác.

### 7.3. Quy trình từng bước cho một queue

```text
Preflight:
  Q members A/B/C, leader A, tất cả khỏe
  D online, không host Q

Action:
  rabbitmq-queues add_member -p / Q rabbit@d

Verify:
  rabbitmq-queues quorum_status -p / Q
  Có members A/B/C/D
  Kiểm tra role, health, catch-up
  Publisher confirms vẫn tiến triển

Decision:
  Không bớt B khi chưa chứng minh D sẵn sàng
```

**Kết quả `add_member` không giống `rebalance leader`.** D thường bắt đầu tham gia như follower; leader có thể vẫn A. Việc thấy D đã nằm trong list chỉ là một bước, cần đánh giá readiness/replication và majority sau thay đổi.

### 7.4. Thêm 3 → 5: hai lệnh, hai điểm kiểm soát

```bash
# Trong lab, sau snapshot và phê duyệt.
rabbitmq-queues add_member -p / billing.orders.qq rabbit@d

# VERIFY quorum_status và member D.
rabbitmq-queues quorum_status -p / billing.orders.qq

# Chỉ sau khi khỏe:
rabbitmq-queues add_member -p / billing.orders.qq rabbit@e

# VERIFY 5 members, leader, health.
rabbitmq-queues quorum_status -p / billing.orders.qq
```

Kết thúc cần **5 members thực**, không chỉ 5 cluster nodes. Nếu D hoặc E không hoàn tất replication, đừng vội tuyên bố queue chịu được hai lỗi.

## 8. Bớt một member: `rabbitmq-queues delete_member`

### 8.1. Cú pháp chính thức

```bash
rabbitmq-queues delete_member [-p <vhost>] <queue-name> <node>
```

Ví dụ **chỉ cho lab/đã duyệt**:

```bash
rabbitmq-queues delete_member \
  -p / billing.orders.qq rabbit@b
```

Mục tiêu: thay đổi **membership của riêng queue** để loại B khỏi Raft group. Lệnh này **không có nghĩa** xóa RabbitMQ node B khỏi toàn bộ cluster.

### 8.2. Các trường hợp cần phân biệt

- **B là follower khỏe:** giảm group size nếu còn majority, nhưng giảm redundancy.
- **B là leader:** thay đổi có thể kéo theo leader election/transfer, ảnh hưởng confirm latency. Lập lịch khi có traffic monitor và headroom.
- **B offline tạm thời:** không tự động xóa membership; thường nên phục hồi B trước.
- **B mất vĩnh viễn:** chỉ xóa theo recovery/decommission được phê duyệt, và vẫn cần majority của Q để commit change.
- **B là member của nhiều queues:** `delete_member` chỉ nhắm một queue; `shrink B` áp nhiều queues, rủi ro rộng hơn.

### 8.3. Lựa chọn thứ tự khi thay node

Với Q ban đầu A/B/C, thay B bằng D:

```text
Bước 1: Q=A,B,C, leader=A, quorum=2
Bước 2: add D → Q=A,B,C,D, quorum=3
Bước 3: verify D healthy/catch-up
Bước 4: delete B → Q=A,C,D, quorum=2
Bước 5: verify Q và publish/consume
```

**Không chạy `delete_member B` trước khi D được thêm**, đặc biệt khi một trong A/C đang degraded.

### 8.4. Nếu lệnh delete fail

Không tự tiếp tục shutdown B vì “đã gửi lệnh”. Kiểm tra:

1. Exit code và thông báo lỗi CLI.
2. `quorum_status` mới nhất.
3. Queue còn leader/majority không?
4. Thao tác có đang in progress/catch-up không?
5. Có worker khác/CMR đồng thời thay membership không?
6. Có outbox confirm UNKNOWN spike không?

Khi lệnh thay đổi membership không có outcome chắc chắn, **đọc lại trạng thái thực tế** trước khi retry, tránh gửi nhiều lệnh mutating liên tiếp theo giả định cũ.


## 9. Thêm replicas hàng loạt: `rabbitmq-queues grow`

### 9.1. Cú pháp và hai selectors quan trọng

Tài liệu RabbitMQ CLI mô tả:

```bash
rabbitmq-queues grow <node> <all | even> \
  [--vhost-pattern <regex>] [--queue-pattern <regex>]
```

Hai selectors:

- `all`: chọn **mọi quorum queue phù hợp bộ lọc** để thử thêm member trên node mục tiêu.
- `even`: chọn các quorum queues **đang có số replicas chẵn**. Không phải “chọn một nửa queues bất kỳ”, cũng không phải “các queue có index chẵn”.

Một ví dụ chính thức về phạm vi có thể dùng:

```bash
# LAB: Thêm replica lên D cho tất cả quorum queues
# tên bắt đầu billing. trong vhost integration-lab.
rabbitmq-queues grow rabbit@d all \
  --vhost-pattern "^integration-lab$" \
  --queue-pattern "^billing[.]"

# LAB: Chỉ chọn quorum queues có member count chẵn.
rabbitmq-queues grow rabbit@d even \
  --vhost-pattern "^integration-lab$" \
  --queue-pattern "^billing[.]"
```

Đây là lệnh **có thay đổi trạng thái**. Không chạy trên production khi chưa inventory đầy đủ queues match regex và được phê duyệt. Kiểm tra cú pháp trên phiên bản RabbitMQ của bạn qua `rabbitmq-queues help`.

### 9.2. Khi nào dùng `grow all`?

Giả sử có 20 queues hiện có 3 members trên A/B/C; node D vừa join. Chạy `grow rabbit@d all` sẽ cố thêm member trên D cho những queues phù hợp, khiến phần lớn chuyển 3→4.

**Điều đó chưa làm queues chịu thêm lỗi** vì 4 members vẫn cần 3. Nếu mục tiêu là 5 members, cần tiếp tục grow lên E sau khi D healthy, hoặc thiết kế target CMR thích hợp.

Một nguy cơ khác: nếu match hàng nghìn queues, lượng dữ liệu cần replicate làm tăng disk/network I/O. Do đó nên chia nhỏ theo vhost/queue-pattern và đo trước khi chạy lượt tiếp theo.

### 9.3. `grow even` có ích như thế nào?

Ví dụ Q1 có 4 members, Q2 có 3, Q3 có 2:

| Queue | Ban đầu | `grow ... even` nếu target node chưa host queue | Hệ quả |
| --- | ---: | --- | --- |
| Q1 | 4 | Thử thêm để thành 5 | Nhóm lẻ, chịu lỗi có thể tăng từ 1 lên 2 |
| Q2 | 3 | **Không chọn** | Giữ 3 |
| Q3 | 2 | Thử thêm để thành 3 | Nhóm lẻ, chịu lỗi có thể tăng từ 0 lên 1 |

Chữ **even** chỉ kích thước nhóm hiện tại, không bảo đảm mọi lựa chọn đều thành công; vẫn cần majority, target node, disk và network khỏe.

### 9.4. Checklist trước grow hàng loạt

1. Xác định chính xác vhost, tên queues, member lists và kích thước dữ liệu của các queues match.
2. Tính quorum threshold trước/sau từng thay đổi.
3. Đảm bảo node target đủ disk để lưu thêm Raft log và xử lý ongoing writes.
4. Đảm bảo inter-node connectivity và bandwidth đủ cho catch-up.
5. Kiểm tra hiện không có rolling upgrade, rebalance hoặc CMR bất ngờ thay đổi cùng nhóm.
6. Chạy theo batches có giới hạn, ghi logs lệnh và exit codes.
7. Verify số members thực sự của từng queue, không chỉ số lượng queues “processed”.
8. Quan sát publisher confirm p99, disk latency, network egress, election counts.
9. Dừng nếu xuất hiện quorum loss hoặc resource alarms.

## 10. Bớt replicas hàng loạt: `rabbitmq-queues shrink`

### 10.1. Cú pháp

```bash
rabbitmq-queues shrink <node> [--errors-only]
```

Ví dụ (lab hoặc maintenance đã phê duyệt):

```bash
rabbitmq-queues shrink rabbit@b
```

`shrink` cố **loại những quorum queue members đặt trên node B**. Nó không chỉ tác động một queue, cũng không có nghĩa xóa máy B hay rời cluster ngay lập tức.

### 10.2. Vì sao `shrink` nguy hiểm hơn `delete_member` đơn lẻ?

| Tiêu chí | `delete_member` | `shrink` |
| --- | --- | --- |
| Phạm vi | Một queue + node | Nhiều queues trên node |
| Dễ preview phạm vi | Có thể liệt kê chính một queue | Phải inventory **mọi queue chứa member tại node** |
| Rủi ro quorum | Một group | Nhiều groups, có thể khác mức degraded |
| Phù hợp | Chỉnh sửa có mục tiêu | Decommission/drain node có kế hoạch |
| Cần xác minh | Một queue | Từng queue bị ảnh hưởng |

Nếu node B host 200 quorum queue members, một lệnh shrink có thể khiến **200 queues giảm nhóm members**, nhiều queues đổi leader và mức chịu lỗi giảm trong giai đoạn chuyển tiếp.

### 10.3. Tình huống thay host an toàn

Giả sử cluster A/B/C có 100 queues, mỗi queue 3 members. Mục tiêu thay B bằng D:

```text
1. Join D vào RabbitMQ cluster.
2. Inventory toàn bộ queues có member B.
3. Grow thêm member D (có scope theo kế hoạch).
4. Verify per-queue D đã đủ khỏe/replicated.
5. Kiểm tra all impacted queues vẫn có majority.
6. Mới shrink B, trong maintenance window.
7. Verify tất cả queues sau shrink và business SLO.
8. Decommission B theo quy trình cluster.
```

Không coi `grow D` thành công ở 95/100 queues là đủ để shrink B đối với cả 100 queues. Năm queues còn lại có thể mất redundancy hoặc quá trình shrink bị lỗi từng phần.

### 10.4. Nếu `shrink` báo thành công một phần

- Không tự chạy `forget_cluster_node` ngay.
- Ghi lại các queues vẫn có member B hoặc đã bị thay.
- Đọc `quorum_status` cho những queues bị lỗi.
- Kiểm tra nguyên nhân: thiếu majority, member chưa catch up, target metadata, permissions, resource alarm.
- Khắc phục rồi thực hiện lại có phạm vi/kiểm soát, hoặc dùng `delete_member` từng queue.
- Đừng xóa persistent volume của B khi chưa hoàn tất kiểm chứng.

### 10.5. `forget_cluster_node` không phải công cụ di chuyển replicas

`forget_cluster_node` quản lý **cluster node membership**, khác với `delete_member`/`shrink` của quorum queues. Khi node bị loại vĩnh viễn, RabbitMQ có thể cố xử lý members tương ứng, nhưng thao tác này không tương đương quy trình **grow replacement → verify → shrink old**. Không dùng nó như cách sửa nhanh queue mất quorum.

## 11. Runbook: thay một RabbitMQ node mà không mất quorum

### 11.1. Mục tiêu

- Ban đầu: Q trên A/B/C, leader A.
- Node B sắp bị thay do vòng đời hạ tầng.
- Node D đã được chuẩn bị.
- Kết thúc: Q trên A/C/D, vẫn có 3 members, chịu mất một member.

### 11.2. Sơ đồ các bước

```mermaid
flowchart TD
    S["Q members A/B/C<br/>3/3 healthy"] --> J["Join D vào cluster"]
    J --> PRE{"D healthy + Q majority?<br/>Storage/network đủ?"}
    PRE -->|"Không"| STOP["DỪNG thay đổi<br/>không shrink B"]
    PRE -->|"Có"| ADD["add_member D<br/>Q=A/B/C/D"]
    ADD --> SYNC{"Quorum status và D catch-up<br/>confirm latency OK?"}
    SYNC -->|"Không"| STOP
    SYNC -->|"Có"| REM["delete_member B<br/>Q=A/C/D"]
    REM --> POST{"A/C/D healthy?<br/>leader+confirms OK?"}
    POST -->|"Có"| DONE["Kết thúc thay node<br/>audit và monitor"]
    POST -->|"Không"| REC["Recover theo trạng thái thật<br/>không xoá dữ liệu vội"]
```

### 11.3. Lệnh minh họa cho Q trong vhost lab

```bash
# B1 — Read-only preflight.
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p integration-lab billing.orders.qq

# B2 — D đã được admin join cluster trước đó.
# Không viết câu lệnh cluster join tự động trong bài này.

# B3 — Add D chỉ khi group đủ majority.
rabbitmq-queues add_member \
  -p integration-lab billing.orders.qq rabbit@d

# B4 — Readback/verify member và health.
rabbitmq-queues quorum_status -p integration-lab billing.orders.qq

# B5 — Chỉ sau khi D healthy, remove B.
rabbitmq-queues delete_member \
  -p integration-lab billing.orders.qq rabbit@b

# B6 — Final verification.
rabbitmq-queues quorum_status -p integration-lab billing.orders.qq
```

**Không paste nguyên block vào production terminal.** Những lệnh mutating phải được thực thi từng bước sau preflight, xét queue data, worker ownership và kế hoạch phê duyệt.

### 11.4. Kết quả kỳ vọng về trạng thái

| Thời điểm | Configured members | Q majority | Leader có thể là | Độ sẵn sàng |
| --- | --- | ---: | --- | --- |
| Trước | A/B/C | 2 | A | Khỏe nếu 3 members reachable |
| Sau add D | A/B/C/D | 3 | A hoặc leader hợp lệ khác | Chỉ tốt nếu ≥3 members thực sự sẵn sàng |
| Sau delete B | A/C/D | 2 | A/C/D | Khỏe nếu ≥2 members reachable |
| Sau restart/rejoin D | A/C/D | 2 | Member hợp lệ | D cần catch-up nếu offline |

Không giả định lệnh add/delete luôn giữ nguyên leader. Nếu B đang là leader, việc remove B có thể kéo theo leader change, pause ngắn và confirm UNKNOWN.

### 11.5. Nếu D không catch up hoặc add bị lỗi

- **Không xóa B**.
- Kiểm tra D disk space, node name, inter-node network, log replication.
- Đối chiếu `quorum_status` và broker logs.
- Nếu cần dừng thay đổi, giữ Q trên trạng thái healthy hiện tại.
- Nếu add đã thay membership nhưng D unhealthy, tính lại N/Q và chọn rollback/recovery có kiểm soát; không gửi delete D mù quáng khi mất majority.

### 11.6. Rollback sau khi đã delete B

Nếu Q hiện trên A/C/D nhưng D phát sinh lỗi, một số phương án cần xem xét sau khi kiểm tra majority:

- Khôi phục D nếu chỉ là sự cố network/disk tạm thời.
- Nếu B còn trong cluster, cân nhắc add B trở lại khi Q còn quorum, rồi verify trước khi bớt node lỗi.
- Nếu đang mất quorum, **không thể kỳ vọng lệnh add/remove hoạt động bình thường**.
- Không đổi node identity hoặc copy volume tùy tiện giữa các hosts.

**Rollback không đơn giản là “chạy lệnh đảo chiều không cần đọc trạng thái”.** Phải dựa trên membership và committed state thực tế.

## 12. Mất quorum: vì sao không thể dùng `add_member` để hồi sinh trực tiếp?

### 12.1. Ví dụ 3 thành viên, chỉ còn một member

```text
Q members: A/B/C
Online reachable: A
Offline/unreachable: B,C
Required majority: 2

Operator thử:
  rabbitmq-queues add_member Q rabbit@d

Kết quả mong đợi:
  Không thể commit bình thường thay đổi membership
  vì current group không có majority.
```

Không thể viết lại quorum threshold tùy tiện thành “A+D đã có hai thành viên” khi D **chưa phải member hợp lệ được consensus thêm vào**.

### 12.2. Quy trình đúng khi lost majority

1. Phân biệt network partition với node/storage mất vĩnh viễn.
2. Dừng thay đổi membership và rolling upgrades.
3. Khôi phục mạng hoặc ít nhất một member bị mất với dữ liệu Raft tương ứng.
4. Kiểm tra leader election và quorum status sau phục hồi.
5. Chỉ sau khi majority có thể hoạt động, mới xét add/grow/delete/shrink.
6. Nếu majority không thể khôi phục do data loss vĩnh viễn, kích hoạt DR/runbook chuyên biệt và xác định RPO/RTO.
7. Đối soát producer outbox và downstream inbox; không giả định các publish không confirmed đã an toàn.

### 12.3. Vì sao không `reset`/xóa volume để “làm mới node”?

Vì có thể phá committed Raft logs, thay cluster identity, khiến messages đã confirmed không phục hồi được. Đây là hành động tác động trực tiếp tới dữ liệu nghiệp vụ; chỉ xử lý theo runbook disaster recovery sau khi đánh giá backups và downstream state.

## 13. Leader locator: lựa chọn leader **ban đầu**

### 13.1. Hai giá trị thường dùng

RabbitMQ hỗ trợ hai chiến lược initial leader:

- `client-local` (mặc định trong tài liệu 4.4): ưu tiên node mà client dùng để declare queue, nếu node đó là member phù hợp.
- `balanced`: chọn member trên node hiện có số quorum leaders ít hơn (trong phạm vi thuật toán/threshold theo phiên bản).

Có thể cấu hình qua:

1. Policy `queue-leader-locator` (khuyến nghị khi được hỗ trợ).
2. `rabbitmq.conf` với `queue_leader_locator`.
3. Queue argument `x-queue-leader-locator` khi khai báo.

### 13.2. Cấu hình minh họa

```ini
# rabbitmq.conf (ví dụ cấu hình khi provision môi trường)
queue_leader_locator = balanced
```

Ví dụ policy cần kiểm tra đúng CLI syntax/version:

```bash
rabbitmqctl set_policy leader-balance \
  "^billing[.]" \
  '{"queue-leader-locator":"balanced"}' \
  --apply-to queues
```

**Không áp policy mẫu vào production trước khi đánh giá các queues match và priority của policies khác.**

### 13.3. Initial leader locator KHÔNG tự chuyển tất cả leaders đã tồn tại

Đổi policy ngày hôm nay không có nghĩa hàng trăm quorum queues đang chạy lập tức chuyển leader sang node nhẹ tải. Chính sách lựa chọn leader mới khác với **tái cân bằng những leaders hiện tại** bằng `rebalance quorum`.

### 13.4. Leader không nhất thiết phải gần ứng dụng nhất

`client-local` có thể giảm một hop trong một topology nhất định nhưng gây **concentration** nếu mọi services declare queues qua một gateway node. `balanced` giúp phân phối số leaders, nhưng không bảo đảm cân bằng **byte traffic/CPU/disk**: một queue nặng có thể tốn tài nguyên hơn hàng trăm queues nhẹ.

Chọn theo measurements, không chỉ count.

## 14. Tái cân bằng leader: `rabbitmq-queues rebalance quorum`

### 14.1. Lệnh hiện hành

```bash
# Chỉ trong lab hoặc maintenance đã phê duyệt.
rabbitmq-queues rebalance quorum

# Giới hạn theo tên queue (regex).
rabbitmq-queues rebalance quorum \
  --queue-pattern "^billing[.]"

# Giới hạn theo vhost (regex).
rabbitmq-queues rebalance quorum \
  --vhost-pattern "^integration-lab$"

# Có thể kết hợp khi CLI version hỗ trợ.
rabbitmq-queues rebalance quorum \
  --vhost-pattern "^integration-lab$" \
  --queue-pattern "^billing[.]"
```

### 14.2. Điều gì sẽ thay đổi?

Ví dụ trước:

```text
Cluster nodes: A/B/C

Q1 members A/B/C — leader A
Q2 members A/B/C — leader A
Q3 members A/B/C — leader A
Q4 members A/B/C — leader B
Q5 members A/B/C — leader A
```

Sau rebalance, mục tiêu là phân bố số leaders cân đối hơn:

```text
Q1 members A/B/C — leader A
Q2 members A/B/C — leader B
Q3 members A/B/C — leader C
Q4 members A/B/C — leader B
Q5 members A/B/C — leader A
```

**Lưu ý:** Bảng chỉ minh họa mục tiêu phân phối, không cam kết RabbitMQ luôn chọn chính xác leader nào cho từng queue.

### 14.3. Điều gì KHÔNG thay đổi?

Sau `rebalance quorum`:

- `Q1` vẫn có members A/B/C.
- Không tự tạo replica Q1 trên node D.
- Không xóa replica của Q1 trên node A.
- Không tăng quorum tolerance từ một lỗi lên hai lỗi.
- Không tự sửa placement cùng AZ.
- Không tự tăng số nodes trong cluster.
- Không giải quyết queue đang **mất majority**.
- Không đồng nghĩa publisher/consumer sẽ có exactly-once business processing.

### 14.4. Rebalance có thể gây tác động tức thời

Leader transfer/election làm thay đổi node xử lý queue state changes. Trong quá trình đó:

- Publisher confirms có thể trễ hoặc UNKNOWN.
- Consumer deliveries có thể tạm pause.
- Một số consumer connections/channels có thể cần recovery theo client behavior.
- Unacked deliveries có thể redeliver trong tình huống connection/leader failover.
- Network/CPU/disk load phân bố lại giữa nodes.
- Nếu chọn quá nhiều queues cùng lúc, spike có thể đáng kể.

Vì thế nên rebalance theo scope (regex vhost/queue), trong maintenance window khi cần, giám sát p99 confirm latency và business queue lag.

### 14.5. Không dùng rebalance như công cụ “move member khỏi node”

Nếu B sắp decommission và Q có A/B/C, chạy rebalance để Q có leader A **không làm member B biến mất**. Khi B tắt, Q vẫn mất một replica. Muốn Q trên A/C/D, phải **add D → verify → delete B**, hoặc grow/shrink có kế hoạch.

## 15. Đánh giá leader distribution bằng workload thay vì đếm đơn thuần

### 15.1. Leader count là chỉ số thô

Giả sử:

| Node | Số quorum leaders | Tổng ingress MB/s (giả định) | CPU (giả định) |
| --- | ---: | ---: | ---: |
| A | 30 | 300 | 90% |
| B | 30 | 20 | 35% |
| C | 30 | 20 | 37% |

Ba nodes có **cùng leader count** nhưng A vẫn quá tải vì nắm các queues nặng. Cần xem:

- Publish ingress bytes/s per queue/leader.
- Confirm latency p95/p99.
- Raft replication/network bandwidth.
- Disk write IOPS/fsync latency.
- Consumer deliveries/ACK rate.
- Queue backlog và message size.
- GC/CPU/memory alarm.

### 15.2. Khi nào nên rebalance?

- Sau khi nhiều queue leaders tập trung trên một node do deploy/upgrade/restart.
- Khi node vừa khôi phục và đã catch up.
- Khi leader distribution không đều rõ rệt và node đang nghẽn.
- Sau khi review workloads/AZ topology để tránh tăng cross-zone traffic không cần thiết.

### 15.3. Khi nào KHÔNG nên rebalance?

- Queue đang mất majority hoặc nhiều members đang catch up.
- Broker đang có disk/memory alarm nghiêm trọng.
- Đang khôi phục sau sự cố lớn hoặc làm DR.
- Có rolling upgrades/membership changes khác chưa hoàn tất.
- Application không có publisher confirm/consumer idempotency an toàn.
- Không có monitoring/rollback threshold.

### 15.4. RabbitMQ 4.4 và plugin tự động chuyển leader theo traffic

Tài liệu phát hành RabbitMQ 4.4 mô tả **leader migration plugin** trong **Tanzu RabbitMQ**, có thể cân nhắc ingress traffic để chuyển leaders về gần nguồn publish. Đây là khả năng **theo phân phối/sản phẩm cụ thể**, không được tự giả định RabbitMQ OSS nào cũng có plugin này hoặc đã bật nó.

`rebalance quorum` cơ bản tập trung vào **phân bố leaders qua nodes**, không mặc nhiên tối ưu đường đi traffic, cost cross-AZ hoặc CPU theo trọng số workload.

## 16. CMR: Continuous Membership Reconciliation

### 16.1. CMR làm gì?

CMR cho phép RabbitMQ **định kỳ/qua triggers cố gắng bổ sung quorum queue members** đến `target_group_size` đã cấu hình, nếu:

- CMR đã bật.
- Queue hiện có ít members **hơn target**.
- Có node phù hợp chưa host member.
- Queue còn leader/majority để commit membership change.
- Hạ tầng đủ khả năng replicate và lưu dữ liệu.

CMR **không thay thế** các thao tác member management thủ công trong tất cả sự cố, đặc biệt với những nodes mất vĩnh viễn.

### 16.2. Cấu hình CMR mẫu

```ini
# rabbitmq.conf: chỉ là ví dụ, cần review trước khi áp dụng.
quorum_queue.continuous_membership_reconciliation.enabled = true
quorum_queue.continuous_membership_reconciliation.target_group_size = 3

# Mặc định: false; không bật tự động nếu chưa có runbook.
quorum_queue.continuous_membership_reconciliation.auto_remove = false

# Mặc định chu kỳ kiểm tra 60 phút.
quorum_queue.continuous_membership_reconciliation.interval = 3600000

# Delay sau trigger event, đơn vị milliseconds.
quorum_queue.continuous_membership_reconciliation.trigger_interval = 10000
```

Các default theo tài liệu hiện hành: `enabled=false`, `auto_remove=false`, interval 60 phút và trigger delay 10 giây. Không nhầm **target size** với việc broker đã thực sự có đủ members; trạng thái phải đọc lại từ `quorum_status`.

### 16.3. Override target bằng policy / queue argument

CMR có thể nhận target size:

- Broker config: `quorum_queue.continuous_membership_reconciliation.target_group_size`.
- RabbitMQ policy key: `target-group-size`.
- Queue argument: `x-quorum-target-group-size`.

`x-quorum-initial-group-size` và `x-quorum-target-group-size` khác nhau: một cái quyết định số member khi **khởi tạo**, cái kia dùng cho reconciliation khi tính năng hoạt động.

Ví dụ policy (chỉ áp lab sau khi kiểm tra JSON/priority/version):

```bash
rabbitmqctl set_policy qq-target-size \
  "^billing[.]" \
  '{"target-group-size":5}' \
  --apply-to quorum_queues
```

### 16.4. Trigger CMR có những giới hạn dễ bỏ qua

Theo tài liệu 4.4:

- CMR kiểm tra mặc định **mỗi 60 phút**.
- Có thể được trigger khi **thêm node mới**, **xóa node vĩnh viễn** hoặc thay policy liên quan.
- **Node/member failure tạm thời không tự trigger membership reconciliation**.
- Rolling upgrades thường **không trigger** vì node được kỳ vọng quay lại.
- Khi node mất vĩnh viễn, cần explicit removal hoặc cân nhắc opt-in `auto_remove`, không mặc định tự xóa.

**Điểm mấu chốt:** Khi CMR đã bật nhưng Q còn A/B/C với B offline, group **vẫn configured 3**, không vì B offline mà tự coi Q chỉ còn 2 configured để lập tức thêm D. Cần phân biệt số configured members và số online/reachable.

### 16.5. CMR không thể cứu mất majority

Nếu Q A/B/C chỉ còn A, CMR không thể tự đưa D/E vào một group thiếu consensus để biến nó thành healthy. Phải phục hồi majority hoặc thực hiện DR theo quy trình được duyệt.

### 16.6. CMR và thao tác thủ công cần phối hợp

Nếu operator đang chuyển Q từ A/B/C sang A/C/D nhưng CMR có target=5, tiến trình reconciliation có thể cố thêm members khác. Do đó:

- Đọc broker/policy target đang có.
- Phối hợp hoặc tạm điều chỉnh automation theo runbook được phê duyệt.
- Không cho nhiều controllers cùng thay membership mà không có coordination.
- Luôn verify membership thực tế sau khi hệ thống ổn định.


## 17. Placement theo availability zone, rack và failure domain

### 17.1. Bố trí thành viên đúng nơi là điều kiện để HA có ý nghĩa

Queue 3 members A/B/C nhưng cả ba nodes cùng một AZ:

```text
AZ-1: A, B, C (3 members của Q)
AZ-2: D, E (không chứa member Q)

Mất AZ-1:
  Cluster vẫn còn D/E online
  Nhưng Q còn 0/3 members
  → NO QUORUM.
```

Tốt hơn nếu ba members trải đều:

```text
AZ-1: A (Q member)
AZ-2: B (Q member)
AZ-3: C (Q member)

Mất một AZ:
  Q còn 2/3 members
  có thể phục vụ sau leader election nếu cần.
```

Đừng nhìn số cluster nodes trên mỗi AZ rồi kết luận per-queue placement đã hợp lệ. **Kiểm tra members thực tế**.

### 17.2. RabbitMQ 4.4: AZ-aware member placement

Từ RabbitMQ 4.4, theo tài liệu chính thức có thể cấu hình node tags và chỉ định tag dùng để rải quorum members:

```ini
# Trên từng node, giá trị az thay đổi theo AZ thực.
node_tags.az = az1

# Bật placement theo node tag "az" khi hỗ trợ.
quorum_queue.member_placement_tag = az
```

Cũng có thể chọn bằng policy `member-placement-tag` hoặc queue argument `x-member-placement-tag`, với thứ tự ưu tiên theo tài liệu 4.4.

**Lưu ý:**

- Node tags là metadata placement, không tự tạo/move replicas của một queue đã tồn tại.
- Nếu không đủ node/tag phù hợp, placement có thể không đạt phân tán mong muốn; đọc warning và verify membership.
- Khi bật placement tag, `quorum_status` có thể hiển thị AZ của từng member.
- Group 5 members trên chỉ 3 AZ cần tính số members mỗi AZ; không được hứa chịu mất bất kỳ AZ nào chỉ vì “dùng năm replicas”.

### 17.3. Thêm D vào group A/B/C không tự cải thiện AZ placement

Nếu A/B/C trên ba AZ khác nhau, nhưng D cùng AZ với A, trạng thái tạm 4-member có hai members ở một AZ. Mất AZ đó có thể làm Q còn 2/4, **không có majority**.

Phân tích phải dựa trên **phân bố members theo AZ và trạng thái group N trung gian**, không chỉ trạng thái cuối. Với 3→5, cần tính nguy cơ mất cả AZ trong từng bước và scheduling hợp lý.

### 17.4. Leader placement khác member placement

- **Member placement:** chọn node host bản sao dữ liệu.
- **Leader locator:** chọn ban đầu leader nằm tại member nào.
- **Leader rebalance:** chuyển leader giữa members đã có.
- **CMR/grow:** cố tăng số members trên nodes mới.

Một lệnh `rebalance quorum` không dời bản sao khỏi AZ1 sang AZ3. Muốn chuyển replica, dùng kế hoạch add/grow → verify → delete/shrink, có hiểu tác động tới majority.

### 17.5. AZ-aware placement không là lời hứa zero downtime

Lãnh đạo ứng dụng cần phân biệt:

- Một AZ offline nhưng group còn majority → Raft có thể bầu/duy trì leader.
- Election có thể mất một khoảng ngắn.
- Publisher confirms đang inflight có thể UNKNOWN.
- Client load balancer và DNS cần reconnect tới healthy nodes.
- Consumer có thể redeliver những deliveries chưa ACK.

Quorum giúp bảo vệ queue, còn **outbox, publisher confirms, idempotent consumer, retry/backoff** bảo vệ toàn bộ luồng nghiệp vụ.

## 18. Java AMQP 0-9-1: khai báo queue, nhưng không tự quản lý Raft membership

### 18.1. Giới hạn của AMQP client

RabbitMQ Java client có thể:

- Khai báo queue với `x-queue-type=quorum`.
- Thiết lập initial group size khi queue được tạo.
- Publish với publisher confirms/mandatory returns.
- Consume và ACK/NACK deliveries.
- Reconnect khi leader/gateway bị đổi.

Nhưng **AMQP 0-9-1 không cung cấp một method tiêu chuẩn để thực hiện `rabbitmq-queues add_member/delete_member/grow/shrink/rebalance`**. Đây là các hoạt động quản trị broker qua CLI/management/automation, không nên làm trong application message handler.

### 18.2. Khai báo quorum queue qua Java

```java
import com.rabbitmq.client.Channel;

import java.io.IOException;
import java.util.Map;

public final class QuorumQueueDeclaration {

    private QuorumQueueDeclaration() {}

    public static void ensureTopology(Channel admin)
            throws IOException {

        // Chỉ khi service có quyền configure và thuộc
        // phạm vi provision topology (thường trong lab).
        admin.exchangeDeclare(
            "billing.events", "topic", true);

        Map<String, Object> arguments = Map.of(
            "x-queue-type", "quorum",
            "x-quorum-initial-group-size", 3
        );

        admin.queueDeclare(
            "billing.orders.qq",
            true,   // durable
            false,  // non-exclusive
            false,  // non-auto-delete
            arguments);

        admin.queueBind(
            "billing.orders.qq",
            "billing.events",
            "order.paid");
    }
}
```

Cần kiểm tra group size thực sự sau declaration. **Queue đã tồn tại** thì redeclare không thay membership. Nếu loại queue/arguments không tương đương, broker có thể đóng channel vì `PRECONDITION_FAILED`.

### 18.3. Java publisher dùng confirms, nhưng không biến UNKNOWN thành success

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeoutException;

public final class QuorumPublishOnce {

    private QuorumPublishOnce() {}

    // Có chủ đích chỉ publish 1 message inflight.
    // Ví dụ KHÔNG tự xử lý basic.return; caller phải
    // kết hợp return correlation trước khi đánh dấu SENT.
    public static void publishAndWaitConfirm(
            Channel channel,
            UUID stableEventId,
            String jsonPayload)
            throws IOException, InterruptedException, TimeoutException {

        channel.confirmSelect();

        AMQP.BasicProperties props =
            new AMQP.BasicProperties.Builder()
                .messageId(stableEventId.toString())
                .contentType("application/json")
                .deliveryMode(2) // persistent
                .build();

        channel.basicPublish(
            "billing.events",
            "order.paid",
            true, // mandatory: cần return listener
            props,
            jsonPayload.getBytes(StandardCharsets.UTF_8));

        channel.waitForConfirmsOrDie(10_000L);

        // Đến đây chỉ biết publisher confirms đều ACK.
        // Phải kiểm tra mandatory/basic.return tương ứng:
        // ACK + returned NO_ROUTE != delivered-to-target.
        //
        // Nếu wait timeout, broker có thể đã commit;
        // không sinh eventId mới trên retry.
    }
}
```

**Lỗi thiết kế phổ biến:** Đổi `stableEventId` trên mỗi publish attempt làm consumer không nhận diện hai physical copies của cùng logical event. Dùng **transactional outbox** để giữ event ID bền.

### 18.4. Java consumer có manual ACK sau business commit

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

public final class QuorumConsumerWorker {

    @FunctionalInterface
    public interface BusinessHandler {
        // Trả về SAU khi transaction DB đã COMMIT.
        // Idempotent theo eventId, không theo delivery tag.
        void processAndCommit(byte[] body) throws Exception;
    }

    public static String register(
            Channel channel, BusinessHandler handler)
            throws IOException {

        channel.basicQos(8); // per-consumer prefetch

        return channel.basicConsume(
            "billing.orders.qq",
            false, // manual consumer ACK
            (consumerTag, delivery) -> {
                long tag =
                    delivery.getEnvelope().getDeliveryTag();

                try {
                    handler.processAndCommit(delivery.getBody());
                } catch (Exception dbOrBusinessFailure) {
                    // Giáo dục: nhánh permanent reject.
                    // BẮT BUỘC DLX/DLQ phù hợp nếu cần giữ.
                    // Transient failure nên retry có delay.
                    channel.basicNack(tag, false, false);
                    return;
                }

                // ACK chỉ sau COMMIT; không catch ACK I/O
                // rồi NACK lại cùng tag nếu ACK result UNKNOWN.
                channel.basicAck(tag, false);
            },
            cancelled ->
                System.out.println("Cancelled " + cancelled));
    }
}
```

**Khi leader chuyển:** Nếu consumer đã commit DB nhưng ACK chưa đến broker, message có thể redeliver. Business handler phải dùng eventId + unique constraint/transactional inbox để tạo **một business effect**.

### 18.5. Không dùng Java client để “chuyển leader đến node mình”

Nếu một app kết nối node D, nó không tự trở thành leader của Q. Broker route operations đến queue leader. Leader choice/transfer thuộc RabbitMQ, không có `channel.setQueueLeader("rabbit@d")` trong API AMQP tiêu chuẩn.

## 19. Spring AMQP: topology và publisher confirms trong khi rebalance

### 19.1. Spring Boot properties tham khảo

```yaml
spring:
  rabbitmq:
    addresses: rabbit-a:5672,rabbit-b:5672,rabbit-c:5672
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
        max-concurrency: 4
        prefetch: 8
        default-requeue-rejected: false
```

Các biến môi trường ở đây phải được inject từ secret manager. Đây là **cấu hình minh họa**: nếu Spring Boot dùng `addresses`/TLS/HA service đặc thù, kiểm tra cách resolve failover hosts, DNS/port và container settings trên phiên bản thực tế.

### 19.2. Định nghĩa quorum queue bằng `QueueBuilder`

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingQuorumTopology {

    @Bean
    public DirectExchange billingExchange() {
        return new DirectExchange(
            "billing.events", true, false);
    }

    @Bean
    public Queue billingOrdersQueue() {
        return QueueBuilder.durable("billing.orders.qq")
                           .quorum()
                           .build();
    }

    @Bean
    public Binding billingOrdersBinding(
            Queue billingOrdersQueue,
            DirectExchange billingExchange) {

        return BindingBuilder
            .bind(billingOrdersQueue)
            .to(billingExchange)
            .with("order.paid");
    }
}
```

`QueueBuilder.quorum()` tạo queue type tương ứng, **không thay members của queue đã tồn tại**. Nên provision topology trước bằng IaC/admin khi quyền runtime consumer được tối thiểu hóa. Không dùng `@Bean` declaration như một cách thay đổi group size.

### 19.3. Publisher Spring dùng correlated confirm/return

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class BillingPublisherWithConfirm {
    private final RabbitTemplate template;

    public BillingPublisherWithConfirm(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(
            UUID stableEventId,
            String payloadJson) throws Exception {

        MessageProperties props = new MessageProperties();
        props.setMessageId(stableEventId.toString());
        props.setContentType(
            MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(
            MessageDeliveryMode.PERSISTENT);

        Message msg = new Message(
            payloadJson.getBytes(StandardCharsets.UTF_8),
            props);

        CorrelationData correlation =
            new CorrelationData(stableEventId.toString());

        template.send(
            "billing.events", "order.paid",
            msg, correlation);

        CorrelationData.Confirm confirm =
            correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "NACK for " + stableEventId);
        }

        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "NO_ROUTE for " + stableEventId);
        }

        // Confirmed + không return (với mandatory) mới
        // là bằng chứng broker đã chấp nhận/routed.
        // Mark outbox SENT trong một DB transaction khác.
    }
}
```

Cần bật đúng `publisher-confirm-type=correlated`, `publisher-returns=true` và `mandatory=true`. Khi `getFuture().get` timeout, đó là **UNKNOWN**, message có thể đã được quorum queue commit; retry cùng eventId, consumer idempotent.

Nếu exchange route tới audit queue nhưng mất Billing binding, `mandatory` có thể không return. Cần topology validation đối với đích nghiệp vụ được yêu cầu.

### 19.4. Spring consumer chỉ return sau commit

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingEventListener {
    private final BillingTransactionalService service;

    public BillingEventListener(
            BillingTransactionalService service) {
        this.service = service;
    }

    @RabbitListener(queues = "billing.orders.qq")
    public void onOrderPaid(String json) {
        service.processAndCommitIdempotently(json);
        // Container Spring AUTO ACK sau khi listener success.
    }
}
```

`BillingTransactionalService` là service do dự án cung cấp, cần thực hiện nghiệp vụ và marker dedupe trong **một database transaction**, commit trước khi return. Spring `AcknowledgeMode.AUTO` khác RabbitMQ broker `autoAck=true`.

Với `default-requeue-rejected=false`, ứng dụng cần DLX/DLQ hợp lệ cho lỗi nếu không muốn discard. Transient SQL/HTTP errors nên có retry policy hữu hạn/backoff, không hot requeue.

### 19.5. Spring không tự “rebalance leader” cho queue

Spring `RabbitAdmin`/`QueueBuilder` quản lý declarations qua AMQP; nó không thay thế `rabbitmq-queues rebalance quorum` hoặc CMR. Trộn quyền admin broker vào listener service làm tăng blast radius và vi phạm separation of duties.

## 20. Quy trình thay đổi có kiểm soát: preflight → mutate → verify → rollback

### 20.1. Một change request đủ cụ thể

Ví dụ kế hoạch:

```text
Change ID: QQ-MOVE-2026-001
Target: billing.orders.qq
Vhost: integration-lab
Before members: A, B, C
Before leader: A
After members: A, C, D
Change type: add_member D; delete_member B
Window: staging lab first, production after approval
Dependencies: D ready, disk/network healthy, A/C reachable
Risk: transient confirm UNKNOWN, redelivery, temporary N=4
Abort triggers: quorum lost, broker disk alarm, p99 spike,
                unexpected leader flapping, D not catching up
Rollback: observe real membership, restore healthy majority
Business guard: outbox eventId + idempotent Billing
```

Điểm quan trọng là thay đổi phải có **đối tượng và trạng thái cuối có thể kiểm chứng**, không phải lời yêu cầu mơ hồ “rebalance broker”.

### 20.2. Pseudocode cho operator gate

```text
READ server_version and cluster_status
READ quorum_status(Q)

ASSERT Q.type == quorum
ASSERT Q.members == expectedBefore
ASSERT Q.leader healthy
ASSERT count(reachable, eligible members) >= majority(Q)
ASSERT targetNode healthy + has disk/network
ASSERT no parallel membership/upgrade operation
ASSERT app outbox/confirm and consumer dedupe ready

EXECUTE exactly one mutation (add D)
READ quorum_status(Q) again
VERIFY new member + health + progress

IF any condition fails:
    STOP; no delete B
ELSE:
    EXECUTE delete B
    READ quorum_status(Q)
    VERIFY target membership, leader, client and business SLO
```

Pseudocode được viết để minh họa **cổng an toàn**, không phải script tự động hóa có đầy đủ API/transactionality. Với nhiều queues, cần orchestration và trạng thái từng queue.

### 20.3. Những thứ nên log trong change ticket

- Exact CLI command/parameters, node/vhost/queue.
- Who approved/executed.
- Before/after members, leader, AZ.
- Operation start/end, exit code, warning/errors.
- Replication/leader election observations.
- Publisher confirm/return p99 và UNKNOWN counts.
- Consumer redelivery/ACK rates.
- Business results (invoice/order counts, DLQ).
- Abort/rollback actions nếu có.

### 20.4. Đặt giới hạn thời gian và phạm vi

Không chạy `grow all` trên hàng nghìn queues mà không limits. Có thể chia thành từng vhost/regex batch nhỏ và kiểm tra sau mỗi lượt. Khi rebalance leader, target subset trước, đo p99 và rollback bằng sự can thiệp dựa trạng thái, **không tự cố chuyển leader về node cũ khi đang mất quorum**.

## 21. Lab thực hành: 3 → 5 members, rồi rebalance leader

### 21.1. Môi trường lab

Cần tối thiểu:

- RabbitMQ cluster **năm nodes A/B/C/D/E**, với disks/volumes riêng.
- Vhost `integration-lab`, queue `billing.orders.qq` khai báo **3 members** A/B/C.
- Publisher có confirms, mandatory returns và stable eventId.
- Consumer có manual ACK hoặc Spring AUTO sau DB commit và dedupe.
- Quyền operator để chạy `rabbitmq-queues`.
- Metrics/logs của leader/member state, publish confirmations và queue/consumer throughput.

Không dùng production queue/dữ liệu thật. Những hành động thay membership và dừng node trong bài này chỉ được chạy trên cluster lab độc lập hoặc theo change request đã được phê duyệt.

### 21.2. Lab A — Snapshot ban đầu

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status \
  -p integration-lab billing.orders.qq

rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Ghi configured members, leader, role, AZ, online state, confirm latency baseline. Đối chiếu hiện Q có **ba members thực**.

### 21.3. Lab B — Thêm D (3 → 4)

```bash
# MUTATING: thực hiện sau preflight.
rabbitmq-queues add_member \
  -p integration-lab billing.orders.qq rabbit@d

# READ-ONLY verification.
rabbitmq-queues quorum_status \
  -p integration-lab billing.orders.qq
```

Học viên trả lời:

- Majority threshold thay đổi từ 2 sang bao nhiêu? **3**.
- Nếu chỉ A/B/C khỏe, Q còn đạt majority? **Có, 3/4**.
- Nếu B offline còn A/C/D nhưng D chưa đủ sẵn sàng, có nên tuyên bố healthy? **Không**.
- Có thể hạ A/B cùng lúc không? **Không, còn 2/4**.

### 21.4. Lab C — Thêm E (4 → 5)

```bash
# Chỉ làm khi D healthy.
rabbitmq-queues add_member \
  -p integration-lab billing.orders.qq rabbit@e

rabbitmq-queues quorum_status \
  -p integration-lab billing.orders.qq
```

Sau khi group năm members có thể hoạt động, threshold **3/5** và chịu tối đa **2 members offline** trong những điều kiện phù hợp. Không coi E “sẵn sàng” chỉ vì node mới đã được add; phải kiểm tra catch-up/leader/member availability.

### 21.5. Lab D — Rebalance leader, không sửa member count

Nếu có thêm nhiều test queues để cân bằng:

```bash
# MUTATING: scope trong vhost lab, tránh queue production.
rabbitmq-queues rebalance quorum \
  --vhost-pattern "^integration-lab$" \
  --queue-pattern "^billing[.]"
```

Readback cho từng queue:

```bash
rabbitmq-queues quorum_status \
  -p integration-lab billing.orders.qq
```

Assertions:

- Set members của Q vẫn bằng A/B/C/D/E.
- Leader có thể đổi sang một member khác.
- Quorum threshold vẫn 3.
- Producer confirmations vẫn phục hồi (có thể pause/UNKNOWN).
- Consumer DB business effects không duplicate dù redeliver.

### 21.6. Lab E — Bớt hai members (5 → 4 → 3)

```bash
# MUTATING: ví dụ quay về A/C/D.
rabbitmq-queues delete_member \
  -p integration-lab billing.orders.qq rabbit@e

rabbitmq-queues quorum_status \
  -p integration-lab billing.orders.qq

# Chỉ tiếp tục khi group 4 còn khỏe.
rabbitmq-queues delete_member \
  -p integration-lab billing.orders.qq rabbit@b

rabbitmq-queues quorum_status \
  -p integration-lab billing.orders.qq
```

Kỳ vọng cuối: members A/C/D, group 3, quorum=2. Không tiếp tục remove nếu đã có member offline hoặc leader không ổn định.

### 21.7. Lab F — Kiểm chứng nhận thức “cluster size != members”

Sau lab E:

```text
Cluster nodes: A, B, C, D, E (5 nodes)
Queue members: A, C, D      (3 members)

Mất B và E:
  Queue không mất member nào.

Mất A và C:
  Queue chỉ còn D (1/3) → NO QUORUM.
```

Mục đích là hiểu tên node trong `cluster_status` không đủ dự đoán availability.

### 21.8. Cleanup và kết thúc lab

- Verify Q healthy và số members đúng thiết kế cuối.
- Stop publisher/consumer demo có kiểm soát.
- Xóa queue test chỉ khi không cần dữ liệu và đã xác nhận đó là tài nguyên lab.
- Ghi kết quả observed khác với expected khi có network/resource variations.
- Không chuyển câu lệnh “cleanup lab” sang production script.


## 22. Ma trận lỗi và cách xác định kết quả membership/leader

| Trường hợp | Biểu hiện | Điều cần kiểm tra | Cách xử lý |
| --- | --- | --- | --- |
| Cluster join D thành công nhưng Q vẫn A/B/C | Q chưa có member D | `quorum_status` riêng Q | `add_member`/CMR nếu đúng kế hoạch |
| `add_member D` thất bại | CLI non-zero/timeout | Majority hiện tại, D health, capacity | Dừng, sửa nguyên nhân, readback |
| `add_member D` thành công nhưng D lag | Replication chưa ổn định | D member role/catch-up, disk/net | Chờ, không xóa B |
| 3→4 với một member cũ offline | Group 4 cần 3, có thể mất majority | Online 3? D đã healthy? | Không tiếp tục nếu thiếu |
| 4→5 thành công, một node offline | Q có thể vẫn còn 4/5 | Actual reachable members | Restore node, kiểm tra durability |
| `delete_member B` khi B leader | Election/confirm pause có thể xảy ra | Leader change, confirm UNKNOWN | Monitor, retry cùng eventId |
| `delete_member` nhầm vhost | Sai tài nguyên | Queue+vhost snapshot | Dừng, audit, phục hồi theo state |
| `shrink B` tác động nhiều queues | Nhiều groups degraded | Inventory B-membership | Stop batch, verify từng queue |
| Grow 95/100 queues, shrink target node cũ | Năm queues thiếu replacement | Per-queue status | Không shrink toàn bộ ngay |
| `grow ... even` không thay queue 3-member | Không match selector | Member count trước lệnh | Dùng selector đúng mục tiêu |
| `rebalance quorum` nhưng B vẫn host Q | Đúng semantics: chỉ leader đổi | Membership list trước/sau | Dùng add/grow/delete/shrink để dời member |
| `rebalance` không thay leader | Đã cân đối hoặc không có target tốt hơn | Current leaders/candidate members | Không coi là lỗi mặc định |
| `rebalance` gây confirm p99 spike | Leader transfer tạm pause | Election + broker latency | Bounded scope, rollback change plan |
| Node D thiếu disk khi grow | Catch-up chậm/failed | Disk alarm, I/O, logs | Dừng additions, sửa storage |
| Member A/B/C mất majority trước change | Add/delete không commit | Members reachable | Khôi phục quorum, không force metadata |
| CMR enabled nhưng Q vẫn 3 members | Target/trigger/placement không đủ | Enabled flag, target, candidates | Điều chỉnh config, đọc logs và status |
| CMR không tự thay B offline | Failure tạm không trigger | Broker config/event triggers | Restore B hoặc explicit recovery |
| CMR auto_remove tùy tiện bật | Member mất vĩnh viễn có thể bị xóa tự động | Auto-remove config/policies | Review DR và failure conditions |
| Policy target=5 nhưng cluster chỉ 3 nodes | Không đủ distinct nodes | Cluster inventory | Không kỳ vọng 5 replicas |
| AZ placement có tag sai | Members tập trung một zone | `quorum_status` AZ, node tags | Sửa tags, quản lý placement cẩn thận |
| Leader locator=balanced nhưng load vẫn lệch | Leader count không đại diện byte traffic | Per-queue ingress bytes | Performance analysis |
| Client gateway D chết, Q vẫn có majority | Client disconnect, queue alive | Q status + network path | Client reconnect/HA endpoint |
| Publisher confirm timeout sau leader change | Publish outcome UNKNOWN | eventId/outbox, confirm logs | Retry cùng eventId, downstream idempotent |
| Consumer ACK thất lạc khi transfer | Message có thể redeliver | DB processed_events | Dedupe, ACK bản mới |
| Disk/memory alarm cùng lúc rebalance | Block publisher | Broker alarms/monitor | Ngừng changes, xử lý tài nguyên |
| Node name thay khi VM replace | Member cũ vẫn ở metadata | Actual node identity | Quy trình thay node, không copy volume |
| Leader rebalance vào AZ xa producer | RTT/cross-AZ traffic tăng | Latency/network cost | Chọn theo metrics, scope/tuning |
| Operator vội `forget_cluster_node` | Nguy cơ xóa membership/data sai | Queue Raft state/backups | Dùng DR/decommission runbook |
| Rejoin node bị lặp restart | Election/catch-up kéo dài | Pod probes/logs/disk | Sửa readiness/liveness strategy |
| Q có members 4, mất hai nodes | Còn 2/4 < quorum 3 | Configured vs healthy | Restore ít nhất một member |
| Queue đã classic nhưng declaration quorum | PRECONDITION_FAILED | `x-queue-type`/queue existence | Migration strategy khác, không redeclare |
| Hàng trăm queues có many leaders trên một node | CPU/disk hotspot | Leader per-node, traffic/size | Scoped leader rebalance |

### 22.1. Mỗi lỗi phải được phân loại theo phạm vi

**Lỗi cấp queue:** thiếu majority của nhóm thành viên cụ thể, leader election, log replication/catch-up.

**Lỗi cấp cluster:** node join/leave, cluster metadata, DNS/Erlang distribution, disk/memory alarm.

**Lỗi cấp application:** sai routing key, publisher NACK/UNKNOWN, consumer ACK lỗi, DB transaction, idempotency.

Nhiều triệu chứng là giống nhau (timeout, tăng Ready, consumer chậm), nhưng **cách khắc phục hoàn toàn khác**. Đừng dùng lệnh thay membership để sửa lỗi sai binding.

## 23. Monitoring và runbook vận hành

### 23.1. Theo dõi bốn cấp

| Cấp | Metric hoặc kiểm tra | Tác dụng |
| --- | --- | --- |
| Cluster | Node online, network partitions, disk/memory alarms | Phát hiện hạ tầng |
| Per quorum queue | Members configured/healthy, leader, Raft state | Đánh giá majority |
| Publisher/consumer | Confirm ACK/NACK/UNKNOWN, return NO_ROUTE, redelivery, Unacked | Tác động đến AMQP traffic |
| Business | Outbox oldest pending, inbox dedupe, DB commit, DLQ age | Chứng minh dữ liệu nghiệp vụ |

Không chỉ đo **number of nodes up** hoặc **number of leaders per node** rồi suy ra dữ liệu an toàn.

### 23.2. Gợi ý metrics do ứng dụng/operator tự thiết kế

Các tên dưới đây là gợi ý cho dashboard hoặc exporter riêng, **không mặc định là metric RabbitMQ built-in**.

| Metric gợi ý | Nội dung | Khi nào cảnh báo |
| --- | --- | --- |
| `quorum_configured_members` | N members của Q | Thay đổi không nằm trong change plan |
| `quorum_healthy_members` | Members currently healthy/reachable | Thấp hơn majority |
| `quorum_majority_required` | floor(N/2)+1 | Dùng làm mốc |
| `quorum_margin` | healthy - required | =0: degraded, thêm một lỗi sẽ mất quorum |
| `quorum_member_changes_total` | Lệnh add/delete thực sự completed | Tăng ngoài maintenance |
| `quorum_replica_catchup_lag` | Replica lag | D kéo dài bất thường |
| `quorum_leader_transfers_total` | Số leader changes | Flapping sau rebalance |
| `quorum_leaders_per_node` | Count leaders/node | Concentration |
| `quorum_ingress_bytes_per_leader` | Load theo leaders | Lệch dù count cân bằng |
| `publisher_confirm_latency_p99` | Publish tới confirm | Bất thường trong change |
| `publisher_confirm_unknown_total` | Timeout/connection loss | Duplicate/resend risk |
| `publisher_return_no_route_total` | Routing failure | Bindings cần sửa |
| `consumer_redelivery_total` | Broker redeliver | Dedupe kiểm tra |
| `queue_messages_ready` | Chờ deliver | Worker/backlog |
| `queue_messages_unacked` | Đã deliver chưa ACK | Consumer stuck |
| `business_duplicate_suppressed_total` | Duplicate được no-op | Confirm/recovery spike |
| `outbox_oldest_pending_seconds` | Age của event chưa SENT | Publish pipeline vi phạm SLO |
| `dlq_oldest_age_seconds` | Tuổi message lỗi | Retention/replay |

### 23.3. Quorum margin: ví dụ

```text
Queue Q, N=3:
  healthy=3, required=2 → margin=1
  healthy=2, required=2 → margin=0, ĐANG DEGRADED
  healthy=1, required=2 → margin=-1, NO QUORUM

Queue Q, N=5:
  healthy=5, required=3 → margin=2
  healthy=3, required=3 → margin=0, ĐANG DEGRADED
  healthy=2, required=3 → margin=-1, NO QUORUM
```

Hãy đo **eligible/healthy, communicating members**, không chỉ pod `Running`. Một node bị network partition có thể online ở Kubernetes nhưng không tham gia Raft majority.

### 23.4. Trước lệnh thay đổi: runbook preflight

1. Kiểm tra version của CLI/broker và node mục tiêu.
2. Lưu danh sách queues/vhosts được tác động.
3. Ghi leader/member/online status của mỗi queue.
4. Tính majority trong trạng thái trước/sau.
5. Xác minh AZ/failure domains và disk capacity.
6. Kiểm tra không có queue đã quorum-critical hoặc election bất ổn.
7. Kiểm tra current alerts, resource alarms, outbox backlog.
8. Thống nhất abort triggers/rollback.
9. Chạy lệnh **một lần có scope**.
10. Readback và đợi replicated state/catch-up trước khi tiếp tục.
11. Quan sát app publisher confirms và business completion.
12. Ghi change ticket/report.

### 23.5. Khi `add_member` bị treo hoặc trả lỗi

```bash
rabbitmq-diagnostics cluster_status
rabbitmq-queues quorum_status -p integration-lab billing.orders.qq
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Điều tra:

- Có majority trước khi thao tác không?
- D đã join cluster chưa?
- D có disk/network ổn định?
- D đã host member Q từ trước?
- Có concurrency với CMR/operator khác?
- Có leader election đúng lúc thao tác?
- Có resource alarm trên target/source nodes?

**Không chạy tiếp `delete_member`** khi add chưa được xác nhận thành công và member mới chưa khỏe.

### 23.6. Khi rebalance leader xong nhưng app timeout

Cần phân biệt:

- **Publish confirm UNKNOWN:** broker có thể đã commit. Outbox resend cùng eventId.
- **NO_ROUTE:** missing binding/topology, không liên quan leader placement.
- **DB outage:** consumer không commit, ACK không được gửi đúng lúc.
- **Disk/memory alarms:** queue vẫn có quorum nhưng publisher bị blocked.
- **Connection reset:** client đang nối node bị maintenance, cần reconnect.

Không tắt confirms và không tăng retry rate vô hạn. Giữ bounded in-flight và backoff, kiểm tra broker logs/health.

### 23.7. Khi shrink một node rồi queue mất majority

1. **Dừng tất cả further mutations** và các rolling restarts.
2. Đọc status của từng queue bị ảnh hưởng; xác định còn members nào chứa log và khả năng phục hồi.
3. Khôi phục node/member/network nếu có thể.
4. Kiểm tra committed member set; không giả định lệnh shrink đã hoàn tất mọi queue.
5. Chỉ khi majority hiện hành khỏe mới thực hiện membership corrections.
6. Nếu không khôi phục được, kích hoạt DR có kiểm soát, đối soát publisher confirms/outbox và consumer DB.
7. Viết postmortem về thiếu preflight/batch scope và đưa vào checklist.

### 23.8. Sau khi thay đổi: chứng minh thành công bằng observable state

Một change được xem hoàn tất chỉ khi:

- Configured members = mục tiêu.
- Member/node placements = mục tiêu (nếu yêu cầu).
- Leader hiện hành khỏe, không flapping.
- Quorum margin không thấp hơn mức đã phê duyệt.
- Queue Ready/Unacked trở lại vùng chấp nhận được.
- Publisher confirm p99/UNKNOWN không tiếp tục xấu đi.
- Consumer ACK/business commit có tiến triển.
- Không có duplicate business effects ngoài hợp đồng.
- Các retry/DLQ và outbox pending không tăng bất thường.
- Maintenance ticket ghi rõ before/after và vấn đề còn tồn.

## 24. Các anti-pattern quan trọng

| Anti-pattern | Hậu quả | Hướng đúng |
| --- | --- | --- |
| “Cluster có 5 nodes ⇒ queue có 5 members” | Fault tolerance bị tính sai | `quorum_status` từng queue |
| “Join node D là tự grow mọi queues” | Queue vẫn chỉ A/B/C | Explicit add/grow hoặc CMR đúng điều kiện |
| “Rebalance leaders sẽ chuyển replica sang AZ khác” | Group membership không thay | Member placement + add/grow/shrink |
| “Add D thành công ⇒ D đã catch up” | Có thể còn lag và không đủ healthy | Verify state và replication |
| “3→4 đã chịu được hai member failures” | 4 members cần 3, chỉ chịu 1 | Đạt 5 healthy members mới chịu 2 |
| “Bớt B trước, thêm D sau để nhanh” | Tạm 2-member group không chịu được lỗi | Add D, verify, delete B |
| “Hai nodes online trong group 4 là đủ” | 2/4 không có majority | Cần 3/4 |
| “Mất quorum thì add D cứu được” | Membership change không commit được | Khôi phục majority/DR |
| “Chạy shrink B trên tất cả queues không cần inventory” | Có thể làm nhiều queues degraded | Audit từng affected queue |
| “grow ... even chọn một nửa queues bất kỳ” | Scope sai | even = queues có even number of members |
| “Leader count đều ⇒ CPU đều” | Queue workloads không đồng nhất | Theo dõi traffic/disk/CPU |
| “Policy balanced tự rebalance tất cả existing leaders” | Existing leaders vẫn lệch | Scoped `rebalance quorum` |
| “Rebalance trong lúc quorum degraded” | Dễ gây thêm pause/loss of availability | Recover quorum trước |
| “CMR tự thay member khi node reboot” | Failure tạm không trigger | Restore node hoặc planned management |
| “Bật CMR auto_remove ở mọi cluster” | Risk trong DR/maintenance | Kiểm tra tác động trước khi opt-in |
| “AZ tag nghĩa là mọi existing queue đã được dời” | Placement cũ vẫn tồn tại | Verify members thực tế |
| “Leader locator = member placement tag” | Chọn leader khác với nơi lưu replicas | Phân biệt hai cấu hình |
| “Quorum protects exactly-once invoice” | Consumer redelivery vẫn có thể trùng | Transactional inbox/idempotency |
| “Publisher confirm ACK = consumer đã xong” | Business SLO không đo được | Measure downstream commit |
| “Confirm timeout = chắc chắn broker chưa nhận” | Gửi trùng mà không dedupe | UNKNOWN, stable eventId |
| “ACK trước DB commit để nhanh” | Event mất business effect sau crash | Commit rồi ACK |
| “Client socket alive nghĩa queue healthy” | Gateway có thể sống ở minority | Check per-queue majority |
| “Quorum queue có leader trên node nhẹ CPU là tối ưu” | Disk/network/AZ may differ | End-to-end load/latency analysis |
| “Xóa persistent volume để sửa Raft membership” | Phá dữ liệu đã commit | Managed membership/DR |
| “Một script chạy add/delete/shrink không kiểm outputs” | Các bước sau dựa trạng thái sai | Readback gates và abort conditions |
| “Đặt tất cả replicas cùng rack” | Một rack failure xóa đa số | Placement theo failure domains |
| “Tăng replicas càng nhiều càng tốt” | Replication cost/perf tail tăng | Capacity planning 3/5 theo nhu cầu |
| “Đổi `x-quorum-initial-group-size` để resize queue” | Không thay existing membership | CLI hoặc CMR |
| “Dùng `forget_cluster_node` như shrink có kiểm soát” | Blast radius lớn, recovery rủi ro | Grow replacement → verify → shrink |
| “Không ghi change ticket vì thao tác nhỏ” | Khó truy vết partial success | Audit trạng thái và metrics |


## 25. Bài tập tình huống có đáp án

**Câu 1.** Một RabbitMQ cluster có năm nodes A/B/C/D/E. Queue Q chỉ có members A/B/C. Nếu D và E chết, Q có mất quorum không?

**Đáp án:** Không chỉ vì D/E chết: hai nodes đó không host members Q. Nếu A/B/C vẫn khỏe, Q còn 3/3 members.

**Câu 2.** Vẫn trong cluster năm nodes, A và B chết nhưng C/D/E online. Q có quorum không?

**Đáp án:** Không. Q còn 1/3, cần 2/3. Cluster còn 3/5 nodes không cứu được Q.

**Câu 3.** Group 3 members cần bao nhiêu phiếu? Group 5 members cần bao nhiêu?

**Đáp án:** Tương ứng **2/3** và **3/5**, theo `floor(N/2)+1`.

**Câu 4.** Queue 3 members A/B/C. Thêm D thành nhóm 4 làm mức chịu lỗi tăng từ một lên hai không?

**Đáp án:** Không. Group 4 cần đa số 3, vẫn chỉ chịu tối đa một member unavailable.

**Câu 5.** Khi nào group 3 → 5 đạt khả năng chịu mất hai members?

**Đáp án:** Khi membership thực sự là 5 và đủ các members healthy/replicated; majority 3/5. Không suy từ lệnh add thứ hai đã được gửi mà chưa verify.

**Câu 6.** Vì sao nên thêm member D trước khi bớt member B khi thay host?

**Đáp án:** Tránh hạ Q A/B/C thành group A/C hai members không còn fault tolerance. Quy trình tốt là add D → verify D → delete B.

**Câu 7.** Sau add D, group A/B/C/D có quorum bao nhiêu?

**Đáp án:** **3/4**. Cần có ba members tham gia consensus.

**Câu 8.** D đã được add nhưng catch-up chậm, operator có nên shutdown B ngay không?

**Đáp án:** Không. Phải verify D healthy và số members còn lại bảo đảm majority; nếu không, dừng quy trình.

**Câu 9.** Lệnh nào dùng để thêm một replica của một queue lên node D?

**Đáp án:** `rabbitmq-queues add_member -p <vhost> <queue> rabbit@d`, sau khi kiểm tra queue còn majority và D là cluster node hợp lệ.

**Câu 10.** Lệnh nào dùng để bỏ một replica của một queue trên node B?

**Đáp án:** `rabbitmq-queues delete_member -p <vhost> <queue> rabbit@b`. Nó không loại node B khỏi toàn bộ cluster.

**Câu 11.** Lệnh `rabbitmq-queues grow rabbit@d all` khác `add_member` như thế nào?

**Đáp án:** Grow áp dụng theo tập quorum queues được chọn/bộ lọc, còn add_member nhắm một queue cụ thể; cả hai đều thay membership.

**Câu 12.** Trong `grow rabbit@d even`, từ “even” nghĩa là gì?

**Đáp án:** Chọn quorum queues đang có **số replicas chẵn**, không phải một nửa queues được chọn ngẫu nhiên.

**Câu 13.** Q1 có 3 members, Q2 có 4, Q3 có 2. `grow ... even` sẽ chọn nhóm nào nếu các điều kiện khác phù hợp?

**Đáp án:** Q2 và Q3; Q1 không được chọn vì member count là số lẻ.

**Câu 14.** Vì sao `shrink rabbit@b` cần đánh giá blast radius lớn?

**Đáp án:** Nó có thể xóa members của **nhiều quorum queues** trên B, không chỉ một queue. Phải inventory trước và verify từng queue.

**Câu 15.** `shrink B` xử lý 97/100 queues thành công, ba queues lỗi. Có nên xóa B khỏi cluster ngay?

**Đáp án:** Không. Ba queues có thể còn phụ thuộc B; cần xem trạng thái và xử lý lỗi trước decommission.

**Câu 16.** Q còn một trong ba members, operator muốn thêm D. Có thể dùng `add_member` để cứu Q không?

**Đáp án:** Không theo membership change bình thường: group hiện tại thiếu majority để commit thay đổi. Phải khôi phục quorum hoặc DR.

**Câu 17.** `rabbitmq-queues rebalance quorum` có di chuyển replicas từ A sang D không?

**Đáp án:** Không. Nó tái phân phối **leader roles** giữa members hiện tại, không sửa danh sách nodes lưu replicas.

**Câu 18.** Trước rebalance, Q có A/B/C và leader A. Sau rebalance, leader thành C. Node B có còn member của Q không?

**Đáp án:** Có. Membership Q vẫn A/B/C.

**Câu 19.** Lệnh nào giới hạn rebalance chỉ cho queues tên bắt đầu bằng `billing.`?

**Đáp án:** Dùng `rabbitmq-queues rebalance quorum --queue-pattern "^billing[.]"`, kèm `--vhost-pattern` phù hợp để giảm phạm vi.

**Câu 20.** Vì sao chạy rebalance hàng nghìn queues trong giờ cao điểm có thể rủi ro?

**Đáp án:** Leader transfers có thể gây pause/confirm latency spikes, thay đổi resource distribution, tăng UNKNOWN và ảnh hưởng consumer; nên giới hạn scope và monitor.

**Câu 21.** Thay policy `queue-leader-locator=balanced` có tự chuyển leaders của mọi existing queues ngay không?

**Đáp án:** Không. Locator định hướng **initial leader** cho queue lúc tạo, còn existing leaders cần một cơ chế rebalance riêng.

**Câu 22.** Nếu A và B có cùng số leaders nhưng A có ingress lớn gấp mười, leader count đã cân bằng tài nguyên chưa?

**Đáp án:** Chưa. Phải đo ingress bytes, CPU, disk I/O, confirm p99, network và queue activity.

**Câu 23.** Mục đích của `x-quorum-initial-group-size` và `x-quorum-target-group-size` khác nhau thế nào?

**Đáp án:** Initial size tác động khi khai báo queue; target size hướng dẫn CMR khi đã bật, không tự thay membership của một queue đang tồn tại nếu điều kiện CMR không đáp ứng.

**Câu 24.** CMR mặc định có bật không theo tài liệu 4.4?

**Đáp án:** `quorum_queue.continuous_membership_reconciliation.enabled=false` theo mặc định; cần bật có chủ đích và cung cấp target phù hợp.

**Câu 25.** CMR có tự khởi phát chỉ vì một follower bị restart trong rolling upgrade không?

**Đáp án:** Không theo triggers mặc định; lỗi/restart member tạm thời không được coi là permanent removal, node dự kiến sẽ quay lại.

**Câu 26.** CMR có thể đưa queue A/B/C đang mất 2 members thành group A/D/E khỏe mạnh ngay không?

**Đáp án:** Không, vì membership change cần majority hiện hành; không coi CMR là giải pháp vượt Raft quorum.

**Câu 27.** AZ-aware member placement được giới thiệu từ RabbitMQ phiên bản nào trong tài liệu hiện hành?

**Đáp án:** RabbitMQ **4.4**, dùng node tags và placement tag để phân phối quorum members theo failure domains.

**Câu 28.** Bật `quorum_queue.member_placement_tag=az` có tự chuyển existing members sang các AZ mới không?

**Đáp án:** Không được tự giả định như vậy. Cần kiểm tra per-queue membership thực, thiết kế migration bằng add/remove khi cần.

**Câu 29.** Queue ba members trên ba nodes khác nhau nhưng chung AZ có chịu được mất AZ không?

**Đáp án:** Không. Một AZ outage có thể làm mất cả ba members; cần placement trải các AZ.

**Câu 30.** Đang có Q 2/3, node B là quorum-critical. Có nên restart B để bảo trì không?

**Đáp án:** Không khi chưa khôi phục redundancy hoặc có kế hoạch chấp nhận outage; B mất sẽ khiến Q còn 1/3.

**Câu 31.** Sau leader rebalance, publisher confirm timeout nhưng broker đã ghi E-500. Có nên publish lại với eventId mới?

**Đáp án:** Không. Kết quả là UNKNOWN; retry cùng stable eventId/outbox record và consumer idempotent.

**Câu 32.** Publisher confirm ACK chứng minh consumer đã commit Billing DB chưa?

**Đáp án:** Không. Publisher confirm xác nhận broker accept/routing theo contract, còn consumer phải commit DB và ACK delivery riêng.

**Câu 33.** Khi consumer commit DB xong nhưng ACK thất lạc trong leader transfer, cần làm gì?

**Đáp án:** Message có thể redeliver. Consumer phải có dedupe unique key theo eventId, no-op duplicate, ACK delivery mới.

**Câu 34.** Tại sao `prefetch=8` không có nghĩa queue cần 8 members?

**Đáp án:** Prefetch giới hạn deliveries Unacked của consumer; quorum group size là số Raft replicas lưu queue.

**Câu 35.** Nếu leader rebalance làm CPU A giảm nhưng cross-AZ egress tăng mạnh, có phải tối ưu chắc chắn thành công không?

**Đáp án:** Chưa chắc. Cần đo end-to-end latency, network cost, disk write, business SLA; cân bằng leader count không đồng nghĩa cân bằng mọi tài nguyên.

**Câu 36.** Một lệnh delete trả timeout, bạn có được tự gửi lại cùng lệnh ngay không?

**Đáp án:** Phải **đọc lại quorum_status trước** để biết membership thay đổi chưa và tránh đẩy nhiều mutations dựa vào snapshot cũ.

**Câu 37.** Thêm node D vào cluster nhưng không có queue nào host D; đó có phải bug RabbitMQ không?

**Đáp án:** Không mặc định. Quorum queue members được quản lý rõ ràng, không tự động expand khi cluster join nếu không có add/grow/CMR phù hợp.

**Câu 38.** Vì sao không dùng `forget_cluster_node` thay hoàn toàn kế hoạch grow → shrink?

**Đáp án:** Nó ảnh hưởng node membership cấp cluster và có thể tác động nhiều queue groups/data; không bảo đảm replacement replica đã sẵn sàng như quy trình có preflight/catch-up.

**Câu 39.** Một queue 4 members có ba members online nhưng một member mới đang lag. Có nên tuyên bố “healthy 3/4” chỉ vì process chạy không?

**Đáp án:** Không. Cần xác minh khả năng tham gia consensus, trạng thái log/catch-up và leader, không chỉ node Running.

**Câu 40.** Điều gì chứng minh một change membership/rebalance đã hoàn tất an toàn?

**Đáp án:** Member set/leader đúng mục tiêu, majority healthy, không alarm/leader flap, publisher confirms/consumer ACK phục hồi, business effects đúng, runbook/logs được ghi nhận.

## 26. Checklist production và tiêu chí chấp nhận

### 26.1. Trước khi thay membership

- [ ] Đã xác định exact queue/vhost, type=quorum và broker version?
- [ ] Đã đọc `quorum_status` và danh sách members/leader thực tế?
- [ ] Đã hiểu cluster nodes khác queue members?
- [ ] Đã tính majority trước/sau và ở **mọi trạng thái trung gian**?
- [ ] Đã đảm bảo Q còn majority trước membership mutation?
- [ ] Đã đánh giá tình trạng replica lag, disk/network, flow control?
- [ ] Target node đã join cluster, đủ storage/CPU/permissions?
- [ ] Members trải đúng AZ/rack/failure domains, kể cả trong bước trung gian?
- [ ] Có queue nào degraded/quorum-critical trước thay đổi?
- [ ] Có CMR/automation khác có thể chạm cùng queue không?
- [ ] Đã xác định scope của lệnh, nhất là `grow/shrink`?
- [ ] Có backup/DR/outbox/idempotency cho các failure windows?
- [ ] Change ticket đã có expectedBefore/expectedAfter và người phê duyệt?
- [ ] Đã có abort triggers và rollback dựa trên trạng thái thực?

### 26.2. Trong khi thực hiện

- [ ] Chỉ chạy một membership mutation sau mỗi preflight?
- [ ] Sau `add_member` đã đọc lại trạng thái và xác nhận member mới healthy/catch-up?
- [ ] Không `delete_member` member cũ trước khi replacement đủ điều kiện?
- [ ] Không tự thao tác với nhóm đang mất majority?
- [ ] Không chạy `shrink` hoặc `rebalance` toàn cluster khi chưa khoanh vùng?
- [ ] Đã kiểm tra exit code, warnings và state sau từng lệnh?
- [ ] Nếu có confirm timeout, đã ghi UNKNOWN chứ không mark SENT sớm?
- [ ] Có bounded publisher inflight/retry/backoff, không tạo retry storm?
- [ ] Có đo leader distribution, CPU, disk, network, confirm p99?
- [ ] Có giám sát consumer redelivery/ACK và business duplicate suppression?
- [ ] Nếu thấy mất quorum, dừng mutations ngay và kích hoạt runbook?
- [ ] Không xóa data volume, reset Raft hoặc đổi node identity tùy tiện?

### 26.3. Sau khi thay đổi

- [ ] Member set của mọi affected queue đúng kế hoạch?
- [ ] Nếu mục tiêu là 5 members, đã đạt 5 healthy replicas, không chỉ 5 cluster nodes?
- [ ] Nếu mục tiêu là thay B→D, B đã không còn Q member và D đã hiện hữu?
- [ ] Quorum margin phù hợp fault tolerance mục tiêu?
- [ ] Leader hiện tại hợp lệ và không flapping?
- [ ] `rebalance quorum` không bị hiểu nhầm thành di chuyển replicas?
- [ ] Các queue không thuộc scope vẫn khỏe?
- [ ] Publisher confirm p95/p99 trở lại baseline/SLO?
- [ ] Consumer ACK/Business DB commits và DLQ/outbox backlog bình thường?
- [ ] CMR không lập tức thay lại membership ngoài kế hoạch?
- [ ] AZ placement/leader distribution phù hợp với topology?
- [ ] Change record có snapshots before/after, errors, recovery notes?
- [ ] Đã chuẩn bị tiếp các bước decommission node/retire volume riêng?

## 27. Tổng kết: ba loại thay đổi, ba mục tiêu khác nhau

**Thêm/bớt members** là quản lý dữ liệu replicated của một quorum queue. **Rebalance leader** là phân phối vai trò điều phối giữa các members đã tồn tại. **Join/leave RabbitMQ cluster** là quản lý node ở lớp hạ tầng, không tự thay tất cả queue groups.

Các nguyên tắc cần nhớ:

1. **Luôn tính đa số trên queue members.** Group 3 cần 2, group 4 cần 3, group 5 cần 3. Các trạng thái trung gian có thể không tăng mức chịu lỗi.
2. **Thay một node: add replacement → verify → remove old.** Không chủ động hạ group 3 xuống 2 nếu có thể tránh.
3. **`add_member/delete_member` là theo queue; `grow/shrink` có thể tác động nhiều queues.** Hiểu đúng `grow ... even`.
4. **`rebalance quorum` chỉ đổi leader distribution, không đổi danh sách replicas.** Leader locator chỉ định lựa chọn ban đầu.
5. **Membership changes cần majority.** Khi mất quorum, khôi phục members/network hoặc DR, không “add để cứu” một group không thể commit.
6. **CMR có điều kiện và mặc định không bật.** Temporary member failure không tự trigger; CMR không thay hết mọi thao tác thủ công.
7. **AZ-aware placement 4.4 cần kiểm tra actual membership.** Node tags không thay thế data migration đã được thiết kế.
8. **Leader transfer có thể gây confirm UNKNOWN/redelivery.** Outbox giữ stable eventId, consumer idempotent/ACK sau commit.
9. **Đánh giá workload, không chỉ leader count.** Leader distribution tốt phải đi cùng p99 confirm latency, disk/network, business SLA.
10. **Preflight và readback là bắt buộc.** Không coi một CLI command return là bằng chứng mọi queue ổn định.

### Sơ đồ lựa chọn thao tác

```mermaid
flowchart TD
    GOAL{"Mục tiêu thay đổi?"}
    GOAL -->|"Thêm replica cho một queue"| ADD["add_member<br/>verify catch-up"]
    GOAL -->|"Bớt replica một queue"| DEL["delete_member<br/>verify majority"]
    GOAL -->|"Mở rộng nhiều queues"| GROW["grow all/even<br/>scope + verify"]
    GOAL -->|"Decommission node"| SHRINK["grow replacement trước<br/>shrink old sau"]
    GOAL -->|"Phân phối leaders"| REB["rebalance quorum<br/>không đổi members"]
    GOAL -->|"Tăng members tự động"| CMR["CMR: enabled+target<br/>cần majority"]
    ADD --> SAFE["Quorum status + confirms<br/>consumer business SLO"]
    DEL --> SAFE
    GROW --> SAFE
    SHRINK --> SAFE
    REB --> SAFE
    CMR --> SAFE
```

**Câu hỏi tổng hợp:** Bạn có thể chứng minh một queue sau khi thay node từ A/B/C thành A/C/D có **đúng các members, quorum margin, placement và leader hợp lệ**, đồng thời không làm mất `OrderPaid` và không tạo hai hóa đơn khi publisher confirm hoặc consumer ACK bị thất lạc không? Nếu chưa, kế hoạch thay membership chưa đủ điều kiện đưa vào production.

### Tài liệu tham khảo chính thức

- [RabbitMQ 4.4 — Quorum Queues: Group Size, Membership, Leader Location, Rebalancing, CMR](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — rabbitmq-queues Manual: add_member, delete_member, grow, shrink, rebalance](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8)
- [RabbitMQ — Clustering Guide](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions)
- [RabbitMQ — Cluster Upgrade and Maintenance](https://www.rabbitmq.com/docs/upgrade)
- [RabbitMQ — Quorum Queue Data Safety and Reliability](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Publisher Routing and Mandatory Returns](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Queue Leader Location](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — RabbitMQ 4.4 Release Highlights: AZ-aware Placement](https://www.rabbitmq.com/blog/2026/10/20/rabbitmq-4.4-release)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Production Checklist](https://www.rabbitmq.com/docs/production-checklist)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — RabbitTemplate Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Resilience and Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
